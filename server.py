#!/usr/bin/env python3
"""Hubdeck: one window with a side bar that holds your local web apps (standard library only).

Address: HOST and PORT from the environment, else [server] of the instance's config.toml, else 127.0.0.1:8530.
"""
import http.server
import json
import mimetypes
import os
import pathlib
import subprocess
import sys
import threading
import traceback

import config
from harness import scan, uses
from overview import state as overview_state

ROOT = config.ENGINE
FILES = {"index.html", "hub.css", "hub.js", "bar.js", "inhub.js", "ui.css", "manifest.webmanifest", "icon.svg",
         "icon-192.png", "icon-512.png", "fonts/Inter.woff2", "fonts/Geist.woff2", "fonts/GeistMono.woff2"}
HARNESS_FILES = {"index.html", "harness.css", "harness.js"}
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".webmanifest": "application/manifest+json", ".svg": "image/svg+xml", ".png": "image/png", ".woff2": "font/woff2",
         ".json": "application/json; charset=utf-8", ".glb": "model/gltf-binary", ".gltf": "model/gltf+json",
         ".bin": "application/octet-stream"}
TEXT = "text/plain; charset=utf-8"
LOCK = threading.Lock()


def reorder(order):
    """Rewrites the instance's apps.json in the given order (same ids, nothing else changes). True if it changed."""
    target = config.apps_file()
    apps = config.apps()
    by_id = {a["id"]: a for a in apps}
    if sorted(order) != sorted(by_id) or len(set(order)) != len(order):
        raise ValueError("the ids do not match the app list")
    if config.DEMO or (order == [a["id"] for a in apps] and target.is_file()):
        return False
    if target.resolve().is_relative_to(ROOT) and not target.resolve().is_relative_to(ROOT / "instance"):
        raise ValueError("the instance is inside the engine: use its gitignored instance/ folder or set HUBDECK_HOME outside it")
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".tmp")
    tmp.write_text(config.dumps_apps([by_id[i] for i in order]))
    os.replace(tmp, target)
    return True


def _git(folder, *args):
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    return subprocess.run(["git", "-C", str(folder), *args], env=env, capture_output=True, text=True, timeout=60)


def publish():
    """[reorder] commit / push: commits apps.json alone in the instance's repository, never in the engine's.
    Other files of the tree are left as they are."""
    opts = config.section("reorder")
    if not (opts.get("commit") or opts.get("push")):
        return "saved"
    target = config.apps_file()
    top = _git(target.parent, "rev-parse", "--show-toplevel")
    if top.returncode:
        return "saved (not a git repo)"
    engine = _git(ROOT, "rev-parse", "--show-toplevel")
    if not engine.returncode and pathlib.Path(top.stdout.strip()).resolve() == pathlib.Path(engine.stdout.strip()).resolve():
        return "saved (the instance is in the engine repository: nothing committed)"
    git = lambda *a: _git(target.parent, *a)
    git("add", "--", target.name)
    message = opts.get("message") or "Hub: sidebar order changed"
    r = git("commit", "-q", "-m", message, "--", target.name)
    if r.returncode and "nothing" not in r.stdout + r.stderr:
        return "commit failed: " + (r.stderr or r.stdout).strip()[-200:]
    if not opts.get("push"):
        return "committed"
    if git("push", "-q").returncode == 0:
        return "pushed"
    # remote ahead: rebase only on a clean tree (never stash someone else's changes), then push again
    if git("status", "--porcelain", "--untracked-files=no").stdout.strip():
        return "committed, push refused (remote ahead, tree not clean)"
    if git("pull", "-q", "--rebase").returncode or git("push", "-q").returncode:
        return "committed, push failed"
    return "pushed"


def apps_js():
    groups = config.section("hub").get("groups") or config.CONFIG.get("groups") or []
    start = config.section("hub").get("start") or "overview"
    return "".join(f"export const {k} = {json.dumps(v)};\n" for k, v in (("APPS", config.apps()), ("GROUPS", groups), ("START", start)))


def inside(folder, name):
    """folder/name when it is a file that stays inside folder, else None."""
    if folder is None:
        return None
    f = (folder / name).resolve()
    return f if f.is_relative_to(folder.resolve()) and f.is_file() else None


def icon(name):
    """icons/<id>.png: the instance's, else the engine's, else a letter tile."""
    f = inside(config.HOME_DIR / "icons", name) or inside(ROOT / "icons", name)
    if f:
        return f.read_bytes(), "image/png"
    letter = (name[:1] or "?").upper()
    letter = letter if letter.isalnum() else "?"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96"><rect width="96" height="96" rx="22" fill="#6e6e73"/>'
            f'<text x="48" y="64" font-family="system-ui,sans-serif" font-size="46" fill="#fff" text-anchor="middle">{letter}</text></svg>').encode(), "image/svg+xml"


class Handler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path.split("?", 1)[0] != "/apps/order":
            return self.send(404, b"not found", TEXT)
        if self.headers.get("Origin", "").split("://", 1)[-1] != self.headers.get("Host", ""):   # only the hub page itself
            return self.send(403, b"forbidden", TEXT)
        try:
            n = int(self.headers.get("Content-Length") or 0)
            order = json.loads(self.rfile.read(min(n, 10000)))["order"]
            with LOCK:
                status = publish() if reorder(order) else "unchanged"
        except (ValueError, KeyError, TypeError) as e:
            return self.send(400, str(e).encode(), TEXT)
        except Exception:
            traceback.print_exc()
            return self.send(500, b"failed", TEXT)
        self.send(200, json.dumps({"status": status}).encode(), TYPES[".json"])

    def do_GET(self):
        url = self.path.split("?", 1)[0].split("#", 1)[0]
        target = config.section("redirects").get(url)
        if target:
            return self.redirect(target)
        name = url.lstrip("/") or "index.html"
        if name == "hub":   # the address to install as an app: a window class of its own
            name = "index.html"
        if name == "healthz":
            return self.send(200, b"ok", TEXT)
        if name == "apps.js":
            try:
                return self.send(200, apps_js().encode(), TYPES[".js"])
            except (OSError, ValueError):
                traceback.print_exc()
                return self.send(500, b"apps.json cannot be read", TEXT)
        if name.startswith("icons/") and name.count("/") == 1 and name.endswith(".png"):
            return self.send(200, *icon(name[6:-4] + ".png"))
        # [static] "/prefix/" = "folder": other front-end-only apps served by the hub itself
        for prefix, folder in config.section("static").items():
            if url.startswith(prefix):
                f = inside(config.path(folder), url[len(prefix):] or "index.html")
                if not f or any(p.startswith(".") for p in pathlib.PurePosixPath(url[len(prefix):]).parts):
                    return self.send(404, b"not found", TEXT)
                return self.send(200, f.read_bytes(), TYPES.get(f.suffix) or mimetypes.guess_type(f.name)[0] or "application/octet-stream", "'self'")
        if config.DEMO and name.startswith("demo/"):
            f = inside(ROOT / "demo" / "pages", name[5:])
            return self.send(200, f.read_bytes(), TYPES[f.suffix], "'self'") if f else self.send(404, b"not found", TEXT)
        if name in ("harness/data.json", "harness/fresh.json"):   # fresh: counts the new sessions first (a few seconds)
            try:
                if name == "harness/fresh.json" and scan.enabled():
                    uses.update(scan.CLAUDE, scan.socket.gethostname())
                body = json.dumps(scan.scan()).encode()
            except Exception:
                traceback.print_exc()
                return self.send(500, b"scan failed", TEXT)
            return self.send(200, body, TYPES[".json"], "'self'")
        if name == "overview":
            return self.redirect("/overview/")
        if name == "overview/state.json":
            try:
                body = json.dumps(overview_state.state()).encode()
            except Exception:
                traceback.print_exc()
                return self.send(500, b"state failed", TEXT)
            return self.send(200, body, TYPES[".json"], "'self'")
        if name.startswith("overview/"):   # the page, its script and styles
            f = inside(ROOT / "overview", name[9:] or "index.html")
            if not f or f.suffix not in (".html", ".js", ".css"):
                return self.send(404, b"not found", TEXT)
            return self.send(200, f.read_bytes(), TYPES[f.suffix], "'self'")
        if name.startswith("harness/"):
            page = name[8:] or "index.html"
            if page not in HARNESS_FILES:
                return self.send(404, b"not found", TEXT)
            f = ROOT / "harness" / page
            return self.send(200, f.read_bytes(), TYPES[f.suffix], "'self'")
        f = ROOT / name
        if name not in FILES or not f.is_file():
            return self.send(404, b"not found", TEXT)
        self.send(200, f.read_bytes(), TYPES.get(f.suffix, "application/octet-stream"))

    def redirect(self, where):
        self.send_response(301)
        self.send_header("Location", where)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def send(self, code, body, ctype, ancestors="'none'"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        # the hub frames the apps (frame-src), nobody frames the hub
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-inline'; "
                         "style-src 'self'; img-src 'self' data: blob:; connect-src 'self' blob:; font-src 'self'; frame-src "
                         + config.frame_src() + "; frame-ancestors " + ancestors)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def make_server(host, port):
    http.server.ThreadingHTTPServer.request_queue_size = 128   # a burst of icons overflowed the default backlog of 5
    return http.server.ThreadingHTTPServer((host, port), Handler)


def main():
    if "--demo" in sys.argv and not config.DEMO:   # the config is read at import: start again in demo mode
        os.environ["HUBDECK_DEMO"] = "1"
        os.execv(sys.executable, [sys.executable, *sys.argv])
    srv = config.section("server")
    host = os.environ.get("HOST") or srv.get("host") or "127.0.0.1"
    port = int(os.environ.get("PORT") or srv.get("port") or 8530)
    overview_state.keep_warm()
    print(f"hubdeck on http://{host}:{port}/", flush=True)
    make_server(host, port).serve_forever()


if __name__ == "__main__":
    main()
