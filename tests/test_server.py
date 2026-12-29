import json
import os
import subprocess
import sys
import threading
import urllib.error
import urllib.request

import pytest

ENGINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APPS = [{"id": "a", "name": "A", "url": "/overview/"}, {"id": "b", "name": "B", "url": "http://localhost:9/"}]


def git(folder, *args):
    return subprocess.run(["git", "-C", str(folder), *args], capture_output=True, text=True, check=True).stdout


@pytest.fixture
def hub(tmp_path, monkeypatch):
    import config
    import server
    home = tmp_path / "instance"
    home.mkdir()
    (home / "apps.json").write_text(config.dumps_apps(APPS))
    monkeypatch.setattr(config, "HOME_DIR", home)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(config, "CONFIG", {})
    srv = server.make_server("127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    yield config, server, home, base
    srv.shutdown()
    srv.server_close()


def get(url):
    with urllib.request.urlopen(url, timeout=10) as r:
        return r.status, r.headers, r.read()


def test_pages_and_the_app_list(hub):
    *_, base = hub
    assert get(base + "/healthz")[2] == b"ok"
    for page in ("/", "/hub", "/overview/", "/harness/"):
        assert get(base + page)[0] == 200
    _, headers, body = get(base + "/apps.js")
    assert b'"id": "b"' in body
    assert "http://localhost:9" in headers["Content-Security-Policy"]
    assert get(base + "/icons/nothing.png")[1]["Content-Type"] == "image/svg+xml"


def test_an_external_app_is_listed_but_needs_no_frame_allowance(hub):
    config, _, home, base = hub
    (home / "apps.json").write_text(config.dumps_apps([
        {"id": "a", "name": "A", "url": "/overview/"},
        {"id": "ext", "name": "Ext", "url": "http://localhost:99/", "external": True},
        {"id": "b", "name": "B", "url": "http://localhost:9/"},
    ]))
    _, headers, body = get(base + "/apps.js")
    assert b'"id": "ext"' in body and b'"external": true' in body   # the flag reaches the hub page
    csp = headers["Content-Security-Policy"]
    assert "http://localhost:9" in csp and "http://localhost:99" not in csp   # only framed origins are allowed


def test_no_file_outside_the_served_folders(hub):
    config, *_, base = hub
    config.CONFIG["static"] = {"/x/": os.path.join(ENGINE, "demo")}
    assert get(base + "/x/pages/notes.html")[0] == 200
    for bad in ("/x/../server.py", "/overview/../server.py", "/icons/..png", "/config.toml", "/server.py"):
        try:
            _, headers, body = get(base + bad)
        except urllib.error.HTTPError as e:
            assert e.code == 404
        else:
            assert headers["Content-Type"] == "image/svg+xml" and b"import" not in body


def test_overview_page_exposes_the_loading_error_and_dialog_hooks(hub):
    *_, base = hub
    html = get(base + "/overview/")[2].decode()
    js = get(base + "/overview/format.js")
    assert js[0] == 200 and b"export const tone" in js[2]
    assert 'id="retry"' in html and 'id="loading"' in html and 'aria-labelledby="detailTitle"' in html
    assert "<select" not in html and "overview.css" in html


def test_everything_off_reports_nothing_unread(hub):
    from overview import state
    d = state._compute()
    assert d["places"] == [] and d["unread"] == [] and d["reading"] == [] and d["loading"] == []
    assert d["backups"] is None and d["machines"] == [] and d["ui"]["sources"] == []
    from harness import scan
    assert scan.scan() == {"off": True}


def post(base, order, origin=None):
    req = urllib.request.Request(base + "/apps/order", data=json.dumps({"order": order}).encode(), method="POST",
                                 headers={"Origin": origin or base})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)["status"]


def test_reorder_saves_the_instance_file_only(hub):
    config, _, home, base = hub
    assert post(base, ["b", "a"]) == "saved"
    assert [a["id"] for a in config.apps()] == ["b", "a"]
    assert post(base, ["b", "a"]) == "unchanged"
    with pytest.raises(urllib.error.HTTPError) as e:
        post(base, ["a", "b"], origin="http://elsewhere")
    assert e.value.code == 403
    with pytest.raises(urllib.error.HTTPError) as e:
        post(base, ["a", "a"])
    assert e.value.code == 400


def test_reorder_commits_and_pushes_the_instance(hub, tmp_path):
    config, _, home, base = hub
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], check=True)
    git(home, "init", "-q", "-b", "main")
    for k, v in (("user.name", "t"), ("user.email", "t@example.org"), ("commit.gpgsign", "false"), ("core.hooksPath", "/dev/null")):
        git(home, "config", k, v)
    git(home, "add", "apps.json")
    git(home, "commit", "-qm", "init")
    git(home, "remote", "add", "origin", str(remote))
    git(home, "push", "-qu", "origin", "main")
    (home / "other").write_text("someone else's work\n")
    config.CONFIG["reorder"] = {"push": True}
    assert post(base, ["b", "a"]) == "pushed"
    assert git(remote, "show", "--name-only", "--format=", "main").split() == ["apps.json"]


def test_reorder_never_commits_to_the_engine_repository(hub, monkeypatch):
    config, server, home, base = hub
    git(home, "init", "-q", "-b", "main")
    monkeypatch.setattr(server, "ROOT", home / "engine")   # the instance shares the engine's repository
    (home / "engine").mkdir()
    config.CONFIG["reorder"] = {"commit": True}
    assert "engine repository" in post(base, ["b", "a"])
    monkeypatch.setattr(server, "ROOT", home)
    with pytest.raises(urllib.error.HTTPError):   # inside the engine folder: not even written
        post(base, ["a", "b"])


def test_reorder_accepts_the_gitignored_instance_folder(hub, monkeypatch):
    config, server, home, base = hub                 # the fixture's instance folder is named instance/
    monkeypatch.setattr(server, "ROOT", home.parent)   # so it is <engine>/instance: allowed
    assert post(base, ["b", "a"])
    assert [a["id"] for a in config.apps()] == ["b", "a"]


def test_demo_mode_serves_synthetic_data():
    code = ("from overview import state; from harness import scan; d = state.state(); "
            "assert d['places'] and d['at'] > 0 and isinstance(d['agenda'][0]['start'], str); assert scan.scan()['projects']; "
            "assert d['quota']['five_hour']['percent'] == 62 and d['quota']['five_hour']['resets'].endswith('Z')")
    subprocess.run([sys.executable, "-c", code], cwd=ENGINE, env={**os.environ, "HUBDECK_DEMO": "1"}, check=True)


def test_a_broken_app_list_is_reported_not_fatal(hub):
    _, _, home, base = hub
    (home / "apps.json").write_text("[broken")
    assert get(base + "/healthz")[0] == 200
    with pytest.raises(urllib.error.HTTPError) as e:
        get(base + "/apps.js")
    assert e.value.code == 500


def test_places_alone_are_a_source_and_their_units_are_read(monkeypatch):
    from overview import state
    places = [{"id": "p", "name": "P", "units": ["a.service"]}]
    monkeypatch.setattr(state, "PLACES", places)
    monkeypatch.setattr(state, "FALLBACK", "p")
    monkeypatch.setattr(state, "_units", lambda: {"a.service": {"ActiveState": "active"}})
    monkeypatch.setattr(state, "_timers", dict)
    d = state._compute()
    assert d["ui"]["sources"] == ["places"] and d["places"][0]["down"] == []
    monkeypatch.setattr(state, "_units", lambda: {})
    assert state._compute()["places"][0]["status"] == "down"


def test_quota_reports_weekly_and_five_hour(monkeypatch):
    from overview import state
    sample = {"limits": [{"kind": "weekly_all", "percent": 48.5, "resets_at": "2027-01-03T16:53:21Z"}],
              "five_hour": {"percent": 100.0, "resets_at": "2026-12-29T06:45:16Z"}}
    monkeypatch.setattr(state, "cfg", lambda name: {"url": "http://quota.invalid/usage"} if name == "quota" else {})
    monkeypatch.setattr(state, "_get", lambda url, timeout=3: sample)
    assert state._quota() == {"week": 48.5, "resets": "2027-01-03T16:53:21Z",
                              "five_hour": {"percent": 100.0, "resets": "2026-12-29T06:45:16Z"}}
    monkeypatch.setattr(state, "_get", lambda url, timeout=3: {"five_hour": {"percent": 40.0, "resets": None}})
    assert state._quota() == {"week": None, "resets": None, "five_hour": {"percent": 40.0, "resets": None}}
