#!/usr/bin/env python3
"""Latitude A-Shapps Store: apps that need no sideloading.

    python3 store.py

Reads AltStore-style JSON sources. What it can install:
    .py    a script for a-Shell (or any Python 3)
    .zip   a web app with an index.html, served by the store
.ipa apps are listed but cannot be installed: iOS needs them signed.
"""

import hashlib
import io
import json
import os
import re
import runpy
import secrets
import shutil
import sys
import threading
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote, urljoin, urlparse
from urllib.request import Request, urlopen

RAW = "https://raw.githubusercontent.com/DaniellowJar/latitude-a-shapps-store/main/"
ASHELL = os.environ.get("TERM_PROGRAM") == "a-Shell"
HOME = os.environ.get("A_SHAPPS_HOME") or os.path.expanduser(
    "~/Documents/.a-shapps" if ASHELL else "~/.latitude-a-shapps")
APPS = os.path.join(HOME, "apps")
STATE = os.path.join(HOME, "state.json")
PORT = int(os.environ.get("PORT", 8095))
LOCK = threading.Lock()


def fetch(url, limit=200_000_000):
    if urlparse(url).scheme not in ("http", "https"):
        raise ValueError("Only http and https addresses work")
    with urlopen(Request(url, headers={"User-Agent": "a-shapps-store"}), timeout=60) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Download is too big")
    return data


def load_state():
    try:
        with open(STATE) as file:
            return json.load(file)
    except (OSError, ValueError):
        return {"sources": [], "installed": {}}


def save_state(state):
    os.makedirs(HOME, exist_ok=True)
    with open(STATE + ".new", "w") as file:
        json.dump(state, file)
    os.replace(STATE + ".new", STATE)


def kind_of(url):
    path = urlparse(url).path.lower()
    return next((kind for kind in ("py", "zip", "ipa") if path.endswith("." + kind)), "other")


def parse_source(data, source):
    """AltStore format, both the current `versions` list and the older flat fields."""
    apps = []
    for entry in data.get("apps", []):
        try:
            latest = (entry.get("versions") or [entry])[0]
            url = urljoin(source, latest["downloadURL"])
            if urlparse(url).scheme not in ("http", "https"):
                continue
            bundle = str(entry["bundleIdentifier"])
            # The source is part of the key, so one source cannot replace another's app.
            digest = hashlib.sha256(source.encode()).hexdigest()[:8]
            key = re.sub(r"[^A-Za-z0-9.-]", "-", bundle).strip(".-")[:80] + "-" + digest
            icon = urljoin(source, entry.get("iconURL") or "")
            apps.append({
                "key": key,
                "name": str(entry["name"]),
                "developer": str(entry.get("developerName", "")),
                "subtitle": str(entry.get("subtitle", "")),
                "description": str(entry.get("localizedDescription", ""))[:600],
                "version": str(latest.get("version", "")),
                "sha256": str(latest.get("sha256", "")).lower(),
                "icon": icon if entry.get("iconURL") and icon.startswith("https://") else "",
                "url": url,
                "kind": kind_of(url),
                "source": str(data.get("name") or source),
            })
        except (KeyError, TypeError, IndexError, AttributeError, ValueError):
            continue
    return apps


def builtin():
    here = os.path.dirname(os.path.abspath(__file__))
    local = os.path.join(here, "repository.json")
    if os.path.isdir(os.path.join(here, ".git")) and os.path.exists(local):
        with open(local) as file:
            return json.load(file)
    cache = os.path.join(HOME, "repository.json")
    try:
        text = fetch(RAW + "repository.json", 2_000_000)
        os.makedirs(HOME, exist_ok=True)
        with open(cache, "wb") as file:
            file.write(text)
    except OSError:
        with open(cache, "rb") as file:
            text = file.read()
    return json.loads(text)


def catalog():
    apps, failed = [], []
    state = load_state()
    for source in [RAW + "repository.json", *state["sources"]]:
        try:
            data = builtin() if source.startswith(RAW) else json.loads(fetch(source, 5_000_000))
            apps += parse_source(data, source)
        except Exception as error:
            failed.append("%s (%s)" % (source, error))
    for app in apps:
        app["installed"] = state["installed"].get(app["key"], {}).get("version")
    return {"apps": apps, "sources": state["sources"], "failed": failed}


def unpack(data, target):
    """Unzip, dropping a single top folder, and refusing paths that leave the target."""
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        files = [info for info in archive.infolist() if not info.is_dir()]
        if sum(info.file_size for info in files) > 600_000_000:
            raise ValueError("Unpacked app is too big")
        tops = {info.filename.split("/")[0] for info in files}
        strip = len(tops) == 1 and all("/" in info.filename for info in files)
        for info in files:
            parts = info.filename.split("/")[1 if strip else 0:]
            if any(part in ("", ".", "..") or "\\" in part or ":" in part for part in parts):
                raise ValueError("Unsafe path in the zip")
            path = os.path.join(target, *parts)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as file:
                file.write(archive.read(info))
    if not os.path.exists(os.path.join(target, "index.html")):
        raise ValueError("No index.html in the zip")


def install(key):
    app = next((a for a in catalog()["apps"] if a["key"] == key), None)
    if not app or app["kind"] not in ("py", "zip"):
        raise ValueError("This app cannot be installed here")
    data = fetch(app["url"])
    if app["sha256"] and hashlib.sha256(data).hexdigest() != app["sha256"]:
        raise ValueError("Checksum does not match")
    target = os.path.join(APPS, key)
    fresh = target + ".new"
    shutil.rmtree(fresh, ignore_errors=True)
    os.makedirs(fresh)
    try:
        if app["kind"] == "py":
            with open(os.path.join(fresh, "main.py"), "wb") as file:
                file.write(data)
        else:
            unpack(data, fresh)
        shutil.rmtree(target, ignore_errors=True)
        os.rename(fresh, target)
    finally:
        shutil.rmtree(fresh, ignore_errors=True)
    state = load_state()
    state["installed"][key] = {"version": app["version"], "kind": app["kind"]}
    save_state(state)


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Latitude A-Shapps Store</title><link rel="icon" href="data:,">
<style>
:root{color-scheme:light dark;--bg:#f4f4f2;--card:#fff;--text:#16181a;--muted:#62686e;--accent:#0b6bcb;--line:#dcdedf}
@media(prefers-color-scheme:dark){:root{--bg:#111315;--card:#1b1e21;--text:#eceeef;--muted:#9aa1a8;--accent:#5aabf5;--line:#2c3034}}
*{box-sizing:border-box}[hidden]{display:none!important}
body{margin:0 auto;max-width:720px;padding:max(24px,env(safe-area-inset-top)) 14px 40px;background:var(--bg);color:var(--text);font:15px/1.45 system-ui,sans-serif}
h1{font-size:22px;margin:0 0 12px}h2{font-size:16px;margin:0}p{margin:4px 0 0}
button,input,a.primary{font:inherit;color:inherit;border:1px solid var(--line);border-radius:8px;background:var(--card);padding:7px 13px}
nav{display:flex;gap:6px;flex-wrap:wrap}nav [aria-current=page],.primary{background:var(--accent);border-color:var(--accent);color:#fff}
a.primary{text-decoration:none;text-align:center}
#search,#url{width:100%;margin-top:14px}ul{list-style:none;padding:0}
li{display:flex;gap:12px;align-items:flex-start;padding:14px;margin-bottom:10px;background:var(--card);border:1px solid var(--line);border-radius:14px}
.icon{flex:none;width:48px;height:48px;border-radius:11px;display:grid;place-items:center;background:var(--accent);color:#fff;font-size:22px;font-weight:700;object-fit:cover}
.info{flex:1;min-width:0;overflow-wrap:anywhere}.muted,#status{color:var(--muted)}.meta{font-size:12px}
.actions{display:flex;flex-direction:column;gap:6px;max-width:120px}
</style></head><body>
<h1>Latitude A-Shapps Store</h1>
<nav><button data-tab="browse">Browse</button><button data-tab="installed">Installed</button><button data-tab="sources">Sources</button><button id="quit">Quit</button></nav>
<input id="search" type="search" placeholder="Search apps" aria-label="Search apps">
<form id="add" hidden><input id="url" type="url" placeholder="https://example.com/apps.json" aria-label="Source address" required><p><button>Add source</button></p></form>
<ul id="list"></ul><p id="status" role="status"></p>
<script>
const $ = s => document.querySelector(s);
let tab = "browse", data = {apps: [], sources: [], failed: []};
const el = (name, text, cls) => { const n = document.createElement(name); if (text) n.textContent = text; if (cls) n.className = cls; return n; };
const say = text => { $("#status").textContent = text; };
async function api(action, body) {
  const r = await fetch("api/" + action, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body || {})});
  const out = await r.json();
  if (out.error) throw new Error(out.error);
  return out;
}
function button(label, action) {
  const b = el("button", label); b.type = "button";
  b.onclick = async () => { b.disabled = true; try { await action(b); } catch (e) { say(e.message); } b.disabled = false; };
  return b;
}
const refresh = async () => { say("Loading..."); data = await api("catalog"); render(); };
function row(app) {
  const li = el("li"), info = el("div", "", "info"), actions = el("div", "", "actions");
  const icon = app.icon ? el("img", "", "icon") : el("span", app.name[0], "icon");
  if (app.icon) { icon.src = app.icon; icon.alt = ""; icon.referrerPolicy = "no-referrer"; }
  info.append(el("h2", app.name), el("p", app.subtitle), el("p", app.description, "muted"),
    el("p", [app.version, app.developer, app.source].filter(Boolean).join(" | "), "muted meta"));
  if (app.kind === "ipa") info.append(el("p", "iOS app: needs sideloading, so this store cannot install it.", "muted meta"));
  if (app.installed) {
    if (app.kind === "zip") { const a = el("a", "Open", "primary"); a.href = "http://127.0.0.1:APPS_PORT/" + app.key + "/"; actions.append(a); }
    else actions.append(button("Run", async () => { await api("run", {key: app.key}); document.body.replaceChildren(el("p", "Starting " + app.name + "...")); }));
    if (app.installed !== app.version) actions.append(button("Update", () => add(app)));
    actions.append(button("Remove", async () => { await api("remove", {key: app.key}); await refresh(); }));
  } else if (app.kind === "py" || app.kind === "zip") {
    let sure = false;
    actions.append(button("Install", async b => {
      if (!sure) { sure = true; b.textContent = "Confirm"; say("Installing runs code from " + app.source + ". Tap Confirm if you trust it."); return; }
      await add(app);
    }));
  }
  li.append(icon, info, actions);
  return li;
}
async function add(app) { say("Downloading " + app.name + "..."); await api("install", {key: app.key}); await refresh(); }
function render() {
  const q = $("#search").value.trim().toLowerCase(), sources = tab === "sources";
  $("#search").hidden = sources; $("#add").hidden = !sources;
  for (const n of document.querySelectorAll("nav [data-tab]")) n.setAttribute("aria-current", n.dataset.tab === tab ? "page" : "false");
  const rows = sources
    ? data.sources.map(s => { const li = el("li"); li.append(el("div", s, "info"), button("Remove", async () => { await api("unsource", {url: s}); await refresh(); })); return li; })
    : data.apps.filter(a => (tab === "browse" || a.installed) && (a.name + " " + a.subtitle).toLowerCase().includes(q)).map(row);
  $("#list").replaceChildren(...rows);
  say(data.failed.length ? "Could not load: " + data.failed.join(", ") : rows.length ? "" : sources ? "Only the built-in repository so far." : "Nothing here yet.");
}
for (const n of document.querySelectorAll("nav [data-tab]")) n.onclick = () => { tab = n.dataset.tab; render(); };
$("#search").oninput = render;
$("#add").onsubmit = async e => { e.preventDefault(); try { await api("source", {url: $("#url").value}); $("#url").value = ""; await refresh(); } catch (x) { say(x.message); } };
$("#quit").onclick = async () => { await api("quit"); document.body.replaceChildren(el("p", "Store closed.")); };
refresh().catch(e => say(e.message));
</script></body></html>"""


class AppFiles(SimpleHTTPRequestHandler):
    """Installed web apps, on their own port: a different origin, so they cannot call the store."""
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map,
                      ".js": "text/javascript", ".mjs": "text/javascript", ".wasm": "application/wasm"}

    def __init__(self, *args):
        super().__init__(*args, directory=APPS)

    def log_message(self, *args):
        pass

    def list_directory(self, path):
        self.send_error(404)

    def send_head(self):
        if self.headers.get("Host") != "127.0.0.1:%d" % self.server.server_port or "/." in self.path:
            self.send_error(404)
            return None
        return super().send_head()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        # Lets emulators use shared memory, and so threads.
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Embedder-Policy", "require-corp")
        super().end_headers()


class Handler(BaseHTTPRequestHandler):
    """The store page and its API."""

    def log_message(self, *args):
        pass

    def local(self):
        # Refuses other host names, so a web page cannot reach the store by DNS tricks.
        return self.headers.get("Host") == "127.0.0.1:%d" % self.server.server_port

    def reply(self, body, kind):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self.local() or self.path != "/%s/" % self.server.key:
            return self.send_error(404)
        page = PAGE.replace("APPS_PORT", str(self.server.apps_port))
        self.reply(page.encode(), "text/html; charset=utf-8")

    def do_POST(self):
        root = "/%s/api/" % self.server.key
        if (not self.local() or not self.path.startswith(root)
                or self.headers.get("Content-Type") != "application/json"):
            return self.send_error(403)
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            with LOCK:
                out = self.act(self.path[len(root):], body)
        except Exception as error:
            out = {"error": str(error) or type(error).__name__}
        self.reply(json.dumps(out).encode(), "application/json")

    def act(self, action, body):
        state = load_state()
        if action == "catalog":
            return catalog()
        if action == "install":
            install(body["key"])
        elif action == "remove":
            if state["installed"].pop(body["key"], None):
                shutil.rmtree(os.path.join(APPS, body["key"]), ignore_errors=True)
                save_state(state)
        elif action == "source":
            url = body["url"].strip()
            if not parse_source(json.loads(fetch(url, 5_000_000)), url):
                raise ValueError("No apps found at that address")
            if url not in state["sources"]:
                state["sources"].append(url)
                save_state(state)
        elif action == "unsource":
            state["sources"] = [s for s in state["sources"] if s != body["url"]]
            save_state(state)
        elif action == "run":
            if state["installed"].get(body["key"], {}).get("kind") != "py":
                raise ValueError("Not an installed script")
            self.server.next_app = os.path.join(APPS, body["key"], "main.py")
            threading.Timer(0.5, self.server.shutdown).start()
        elif action == "quit":
            threading.Timer(0.5, self.server.shutdown).start()
        else:
            raise ValueError("Unknown action")
        return {"ok": True}


def main():
    os.makedirs(APPS, exist_ok=True)
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
        apps = ThreadingHTTPServer(("127.0.0.1", PORT + 1), AppFiles)
    except OSError:
        print("Port %d or %d is taken: is the store already open?" % (PORT, PORT + 1))
        return
    # Kept between starts, so an emulator's saves stay at the same address.
    state = load_state()
    server.key = state.setdefault("key", secrets.token_urlsafe(12))
    save_state(state)
    server.next_app = None
    server.apps_port = PORT + 1
    apps.daemon_threads = True
    threading.Thread(target=apps.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d/%s/" % (PORT, server.key)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print("Latitude A-Shapps Store: " + url, flush=True)
    if ASHELL:
        os.system("internalbrowser " + url)
    elif not os.environ.get("A_SHAPPS_NO_BROWSER"):
        webbrowser.open(url)
    try:
        while thread.is_alive():
            thread.join(0.5)
    except KeyboardInterrupt:
        server.shutdown()
    server.server_close()
    apps.shutdown()
    apps.server_close()
    if server.next_app:
        sys.argv = [server.next_app]
        runpy.run_path(server.next_app, run_name="__main__")


def bootstrap():
    """Piped from curl there is no file yet: save one, then start it."""
    folder = os.path.expanduser("~/Documents" if ASHELL else "~")
    target = os.path.join(folder, "store.py")
    with open(target, "wb") as file:
        file.write(fetch(RAW + "store.py", 2_000_000))
    print("Saved %s. Next time: python3 %s" % (target, target))
    runpy.run_path(target, run_name="__main__")


if __name__ == "__main__":
    if os.path.isfile(globals().get("__file__", "")):
        main()
    else:
        bootstrap()
