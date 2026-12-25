"""The instance: everything that belongs to one installation, outside the engine (see docs/instance.md).

HUBDECK_HOME (default ~/.config/hubdeck) holds config.toml (written by hand, never rewritten), secrets.env, apps.json (the app list,
rewritten when the bar is reordered) and icons/. HUBDECK_DATA (default ~/.local/share/hubdeck) holds caches and the
summaries database. With HUBDECK_DEMO=1 both are ignored and synthetic data from demo/ is served.
"""
import json
import os
import pathlib
import tomllib
import urllib.parse

ENGINE = pathlib.Path(__file__).resolve().parent
DEMO = os.environ.get("HUBDECK_DEMO") == "1"
XDG_CONFIG = pathlib.Path(os.environ.get("XDG_CONFIG_HOME") or "~/.config").expanduser()
HOME_DIR = ENGINE / "demo" if DEMO else pathlib.Path(os.environ.get("HUBDECK_HOME") or XDG_CONFIG / "hubdeck").expanduser()
DATA_DIR = pathlib.Path(os.environ.get("HUBDECK_DATA") or "~/.local/share/hubdeck").expanduser()

# the two pages the engine serves itself, offered when the instance lists no app
BUILTIN_APPS = [{"id": "overview", "name": "Overview", "url": "/overview/"}, {"id": "harness", "name": "Harness", "url": "/harness/"}]


def config_file():
    """config.toml of the instance, else the file HUBDECK_CONFIG names (which wins)."""
    named = None if DEMO else os.environ.get("HUBDECK_CONFIG")
    return pathlib.Path(named).expanduser() if named else HOME_DIR / "config.toml"


def load_secrets():
    """secrets.env of the instance (KEY=value lines) into the environment; a variable already set wins."""
    f = HOME_DIR / "secrets.env"
    if DEMO or not f.is_file():
        return
    for line in f.read_text().splitlines():
        key, eq, value = line.strip().removeprefix("export ").partition("=")
        if eq and not key.startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def _load():
    f = config_file()
    if not f.is_file():
        return {}
    with f.open("rb") as h:
        return tomllib.load(h)


load_secrets()
CONFIG = _load()


def section(*names):
    """The table [a.b] of config.toml, {} when absent."""
    d = CONFIG
    for n in names:
        d = d.get(n) if isinstance(d, dict) else None
    return d if isinstance(d, dict) else {}


def path(value):
    """A path of config.toml: ~ and environment variables expanded, relative paths from the instance."""
    if not value:
        return None
    p = pathlib.Path(os.path.expandvars(str(value))).expanduser()
    return p if p.is_absolute() else HOME_DIR / p


def apps_file():
    return HOME_DIR / "apps.json"


def apps():
    f = apps_file()
    if not f.is_file():
        return [dict(a) for a in BUILTIN_APPS]
    return json.loads(f.read_text())


def dumps_apps(liste):
    """One app per line, so a reorder is a readable diff."""
    return "[\n" + ",\n".join("  " + json.dumps(a, ensure_ascii=False) for a in liste) + "\n]\n"


def frame_src():
    """What the hub may frame: [server] frame_src, else itself, any https origin and the http origins of the apps."""
    explicit = os.environ.get("HUBDECK_FRAME_SRC") or section("server").get("frame_src")
    if explicit:
        return explicit
    http = []
    try:
        for a in apps():
            if a.get("external") is True:   # never framed, its origin needs no frame-src allowance
                continue
            u = urllib.parse.urlsplit(a.get("url", ""))
            if u.scheme == "http" and u.netloc and f"http://{u.netloc}" not in http:
                http.append(f"http://{u.netloc}")
    except (OSError, ValueError, AttributeError, TypeError):   # a broken apps.json is reported by /apps.js
        pass
    return " ".join(["'self'", "https:", *http])
