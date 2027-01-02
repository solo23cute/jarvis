"""Jarvis for phones and browsers: a small web app served from your PC.

Run:
    python server.py                                   # this computer only: http://127.0.0.1:8765
    python server.py --lan                             # phones on the same Wi-Fi can connect
    python server.py --lan --cert cert.pem --key key.pem   # HTTPS: needed for phone mic and install

Every request needs your token (printed on start, saved in ~/.jarvis_token).
"""
import argparse
import base64
import hmac
import io
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import ssl
import threading
import time
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import apk_builder
import assistant
import desktop_remote
import discord_bot
import pc_call
import phone
import phone_link
import tablet_link
import tools
import desktop_agent
from agent import run_turn
from config import BASE_DIR, DESKTOP_DRY_RUN, TOKEN_FILE, WEB_PORT, WORKSPACE

WEB_DIR = BASE_DIR / "web"
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/hologram.html": ("hologram.html", "text/html; charset=utf-8"),
    "/manifest.json": ("manifest.json", "application/manifest+json"),
    "/sw.js": ("sw.js", "application/javascript"),
    "/core.js": ("core.js", "application/javascript"),
    "/gametemplates.js": ("gametemplates.js", "application/javascript"),
    "/knowledge.js": ("knowledge.js", "application/javascript"),
    "/arcade-data.js": ("arcade-data.js", "application/javascript"),
    "/apk.js": ("apk.js", "application/javascript"),
    "/github.js": ("github.js", "application/javascript"),
    "/ui_styles.js": ("ui_styles.js", "application/javascript"),
    "/ai.js": ("ai.js", "application/javascript"),
    "/agent.js": ("agent.js", "application/javascript"),
    "/craft.js": ("craft.js", "application/javascript"),
    "/icon.png": ("icon.png", "image/png"),
    "/clicker-icon.png": ("clicker-icon.png", "image/png"),
    "/.well-known/assetlinks.json": ("assetlinks.json", "application/json"),  # Android app link (see android/)
}

lock = threading.Lock()   # one chat turn at a time: the tools share state
CHAT_TURN_TIMEOUT = 120.0  # seconds; a turn that outlives this is reported, not waited on forever
history = []
TOKEN = ""
DISCOVERY_PORT = 8766
ANNOUNCE_PORT = 8767
DISCOVERY_MAGIC = b"JARVIS_DISCOVER"
_discovery_web_port = WEB_PORT


def _is_tailscale_ip(ip):
    parts = str(ip).split(".")
    try:
        return len(parts) == 4 and parts[0] == "100" and 64 <= int(parts[1]) <= 127
    except ValueError:
        return False


def tailscale_ip():
    """The PC's Tailscale address (100.64-127.x.x.x) when Tailscale is running, or ""."""
    exes = []
    found = shutil.which("tailscale")
    if found:
        exes.append(found)
    if os.name == "nt":
        exes += [r"C:\Program Files\Tailscale\tailscale.exe", r"C:\Program Files (x86)\Tailscale\tailscale.exe"]
    for exe in exes:
        try:
            out = subprocess.run([exe, "ip", "-4"], capture_output=True, text=True, timeout=2)
            for line in out.stdout.splitlines():
                ip = line.strip()
                if _is_tailscale_ip(ip):
                    return ip
        except Exception:
            pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if _is_tailscale_ip(ip):
                return ip
    except Exception:
        pass
    return ""


def discovery_reply():
    """What Jarvis on the PC tells a phone on the same Wi-Fi that is looking for it."""
    import jarvis_numbers
    try:
        host = socket.gethostname()
    except Exception:
        host = "PC"
    # Never broadcast any token or code: discovery only says "a Jarvis PC
    # is here". Connecting still needs Solo's Allow tap on this PC
    # (phone_link), local WiFi only, no cloud.
    payload = phone_link.discovery_payload(host, _discovery_web_port)
    payload["pcNumber"] = jarvis_numbers.pc_number()
    return payload


def _broadcast_targets():
    targets = {"255.255.255.255", "127.0.0.1"}
    ip = lan_address()
    if ip and ip != "127.0.0.1":
        parts = ip.split(".")
        if len(parts) == 4:
            targets.add(".".join(parts[:3] + ["255"]))
    return targets


def start_discovery(port=None):
    """Find phones on the local network: answer probes on 8766 and announce this PC on 8767."""
    global _discovery_web_port
    if port:
        _discovery_web_port = int(port)

    def answer():
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("0.0.0.0", DISCOVERY_PORT))
            sock.settimeout(1.0)
        except OSError:
            return
        while True:
            try:
                data, addr = sock.recvfrom(512)
            except socket.timeout:
                continue
            except OSError:
                break
            if data.strip() != DISCOVERY_MAGIC:
                continue
            try:
                sock.sendto(json.dumps(discovery_reply()).encode("utf-8"), addr)
            except Exception:
                pass
        try:
            sock.close()
        except Exception:
            pass

    def announce():
        # The PC calls out every 2 seconds, so the phone finds it even if the PC firewall blocks inbound probes.
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        except OSError:
            return
        while True:
            try:
                payload = json.dumps(discovery_reply()).encode("utf-8")
                for target in _broadcast_targets():
                    try:
                        sock.sendto(payload, (target, ANNOUNCE_PORT))
                    except OSError:
                        pass
            except Exception:
                pass
            time.sleep(2.0)

    t1 = threading.Thread(target=answer, daemon=True)
    t2 = threading.Thread(target=announce, daemon=True)
    t1.start()
    t2.start()
    return t1


def load_token():
    if TOKEN_FILE.exists():
        return TOKEN_FILE.read_text().strip()
    token = secrets.token_urlsafe(24)
    TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(token)
    return token


def make_icon(path):
    """Fallback icon when web/icon.png is missing: a voice orb in red, purple and blue."""
    from PIL import Image, ImageDraw, ImageFilter
    img = Image.new("RGBA", (512, 512), (7, 9, 13, 255))
    for coll, box in (((239, 68, 68), (196, 96, 460, 360)), ((139, 92, 246), (96, 150, 360, 414)), ((59, 130, 246), (52, 210, 316, 474))):
        layer = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
        ImageDraw.Draw(layer).ellipse(box, fill=coll + (120,))
        img = Image.alpha_composite(img, layer.filter(ImageFilter.GaussianBlur(42)))
    draw = ImageDraw.Draw(img)
    draw.ellipse((110, 110, 402, 402), fill=(20, 18, 40, 255), outline=(139, 92, 246, 255), width=9)
    for i, h in enumerate((46, 92, 140, 170, 128, 82, 44)):
        x = 256 - 3 * 26 - 7 + i * 26
        draw.rounded_rectangle((x, 256 - h // 2, x + 14, 256 + h // 2), radius=7, fill=(255, 255, 255, 255))
    img.convert("RGB").save(path)


def project_dir(name):
    """Return the folder of a project, or None. Names are cleaned so paths can't escape the workspace."""
    try:
        base = (WORKSPACE / tools._slug(name)).resolve()
    except ValueError:
        return None
    if WORKSPACE in base.parents and (base / "project.json").exists():
        return base
    return None


def lan_address():
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        probe.connect(("8.8.8.8", 80))  # no data is sent; this only reveals the local address
        address = probe.getsockname()[0]
        probe.close()
        return address
    except OSError:
        return "127.0.0.1"


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype, extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code, data):
        self._send(code, json.dumps(data).encode("utf-8"), "application/json")

    def _authorised(self, query=None):
        supplied = self.headers.get("X-Jarvis-Token") or (query or {}).get("token", [""])[0]
        return hmac.compare_digest(supplied, TOKEN)

    def do_GET(self):
        url = urlparse(self.path)
        path, query = url.path, parse_qs(url.query)
        if path in STATIC:
            name, ctype = STATIC[path]
            target = WEB_DIR / name
            if not target.exists():
                return self._send(404, b"Not found", "text/plain")
            return self._send(200, target.read_bytes(), ctype)
        if path == "/api/phone-link/request-status":
            return self._json(200, phone_link.request_status(
                self.client_address[0], (query.get("id") or [""])[0]))
        if path == "/api/phone-link/pending":
            # PC side only: this computer itself (loopback) with its token.
            if self.client_address[0] not in ("127.0.0.1", "::1") or not self._authorised(query):
                return self._json(401, {"error": "PC only."})
            return self._json(200, {"pending": phone_link.pending_requests(),
                                    "link": phone_link.link_status(
                                        self.client_address[0], "")})
        if path == "/api/tablet/status":
            return self._json(200, tablet_link.status(
                self.client_address[0], self.headers.get("X-Jarvis-Session", "")))
        if path == "/api/tablet/switcher":
            # The phone app's Switch panel (persona / brain / look),
            # checked with the tablet session like /api/tablet/apk —
            # paired devices on the same WiFi only.
            sess = tablet_link._session(self.client_address[0],
                                        self.headers.get("X-Jarvis-Session", ""))
            if not sess:
                return self._json(401, {"error": "Not connected. Tap Connect on your phone and Allow on your computer first."})
            import switcher
            return self._json(200, switcher.panel_state())
        if path == "/api/tablet/computer":
            sess = tablet_link._session(self.client_address[0],
                                        self.headers.get("X-Jarvis-Session", ""))
            if not sess:
                return self._json(401, {"error": "Not connected. Tap Connect on your phone and Allow on your computer first."})
            import computer_check
            return self._json(200, computer_check.status())
        if path == "/api/tablet/calling":
            sess = tablet_link._session(self.client_address[0],
                                        self.headers.get("X-Jarvis-Session", ""))
            if not sess:
                return self._json(401, {"error": "Not connected. Tap Connect on your phone and Allow on your computer first."})
            import call_on_finish
            return self._json(200, {"settings": call_on_finish.settings(),
                                    "history": call_on_finish.history()})
        if path == "/api/tablet/design":
            sess = tablet_link._session(self.client_address[0],
                                        self.headers.get("X-Jarvis-Session", ""))
            if not sess:
                return self._json(401, {"error": "Not connected. Tap Connect on your phone and Allow on your computer first."})
            import level_render
            latest = level_render.latest_design()
            if not latest:
                return self._json(404, {"error": "No level design yet. Ask Jarvis to design a level first."})
            return self._json(200, latest)
        if path == "/api/tablet/engine":
            sess = tablet_link._session(self.client_address[0],
                                        self.headers.get("X-Jarvis-Session", ""))
            if not sess:
                return self._json(401, {"error": "Not connected. Tap Connect on your phone and Allow on your computer first."})
            import engine_view
            return self._json(200, engine_view.status())
        if path == "/api/tablet/apk":
            # Engine delivery: a paired tablet downloads a built game's APK.
            # Checked with the tablet session (not the phone-page token) —
            # same WiFi, paired devices only. Android still shows its own
            # install prompt on the phone; this only serves the file.
            sess = tablet_link._session(self.client_address[0],
                                        self.headers.get("X-Jarvis-Session", ""))
            if not sess:
                return self._json(401, {"error": "Not connected. Tap Connect on your phone and Allow on your computer first."})
            base = project_dir((query.get("project") or [""])[0])
            if base is None:
                return self._send(404, b"No such project.", "text/plain")
            apk = apk_builder.game_info(base) if apk_builder.available() else None
            if apk is None:
                return self._send(404, b"No game APK built yet. Build the game first.", "text/plain")
            return self._send(200, apk.read_bytes(), "application/vnd.android.package-archive",
                              {"Content-Disposition": f'attachment; filename="{apk.name}"'})
        if not self._authorised(query):
            return self._send(401, b"Missing or wrong token. Open the link printed on your PC.", "text/plain")
        if path == "/api/specialist-brains":
            return self._json(200, tools.specialist_brains.list_specialist_brains())
        if path == "/api/switcher":
            import switcher
            return self._json(200, switcher.panel_state())
        if path == "/api/voiceprint":
            import voiceprint
            return self._json(200, voiceprint.status())
        if path == "/api/computer":
            import computer_check
            return self._json(200, computer_check.status())
        if path == "/api/calling":
            import call_on_finish
            return self._json(200, {"settings": call_on_finish.settings(),
                                    "history": call_on_finish.history()})
        if path == "/api/design":
            import level_render
            latest = level_render.latest_design()
            if not latest:
                return self._json(404, {"error": "No level design yet. Ask Jarvis to design a level, or design one in Games."})
            return self._json(200, latest)
        if path == "/api/engine":
            import engine_view
            return self._json(200, engine_view.status())
        if path == "/api/remote/info":
            return self._json(200, desktop_remote.info())
        if path == "/api/github/repos":
            return self._json(200, tools.github_repos_json())
        if path == "/api/github/files":
            return self._json(200, tools.github_files(query.get("repo", [""])[0]))
        if path == "/api/github/read":
            return self._json(200, tools.github_read(query.get("repo", [""])[0], query.get("path", [""])[0]))
        if path == "/api/remote/screen":
            return self._json(200, desktop_remote.screen(query.get("w", ["720"])[0], query.get("q", ["55"])[0]))
        if path == "/api/phone/poll":
            number = query.get("number", [""])[0].strip()
            if number:
                phone.set_number(number)
            return self._json(200, phone.poll(query.get("info", [""])[0]))
        if path == "/api/phone/status":
            return self._json(200, phone.status_dict())
        if path == "/api/discord/status":
            return self._json(200, discord_bot.meta())
        if path.startswith("/apk/") and path.endswith(".apk"):
            base = project_dir(path[len("/apk/"):-len(".apk")])
            if base is None:
                return self._send(404, b"No such project.", "text/plain")
            apk = apk_builder.game_info(base) if apk_builder.available() else None
            if apk is None:
                return self._send(404, b"No game built yet. Ask Jarvis to make a web game first.", "text/plain")
            return self._send(200, apk.read_bytes(), "application/vnd.android.package-archive",
                              {"Content-Disposition": f'attachment; filename="{apk.name}"'})
        if path == "/api/task":
            return self._json(200, {"running": desktop_agent.is_running(), "log": desktop_agent.task_log[-50:]})
        if path == "/api/notifications":
            return self._json(200, {"reminders": assistant.take_due_reminders("web")})
        if path == "/api/memory":
            return self._json(200, assistant.overview())
        if path == "/api/projects":
            items = []
            for p in sorted(WORKSPACE.iterdir()) if WORKSPACE.exists() else []:
                if (p / "project.json").exists():
                    items.append({"name": p.name, "play": (p / "play" / "index.html").exists()})
            return self._json(200, items)
        if path.startswith("/play/"):
            base = project_dir(path[len("/play/"):].strip("/"))
            target = base / "play" / "index.html" if base else None
            if target is None or not target.exists():
                return self._send(404, b"No game built yet.", "text/plain")
            return self._send(200, target.read_bytes(), "text/html; charset=utf-8")
        if path.startswith("/download/") and path.endswith(".zip"):
            base = project_dir(path[len("/download/"):-len(".zip")])
            if base is None:
                return self._send(404, b"No such project.", "text/plain")
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as archive:
                for p in base.rglob("*"):
                    if p.is_file() and ".git" not in p.relative_to(base).parts:
                        archive.write(p, f"{base.name}/{p.relative_to(base)}")
            return self._send(200, buf.getvalue(), "application/zip",
                              {"Content-Disposition": f'attachment; filename="{base.name}.zip"'})
        self._send(404, b"Not found", "text/plain")

    def do_POST(self):
        path = urlparse(self.path).path
        if path in ("/api/phone-link/request", "/api/phone-link/approve", "/api/phone-link/deny"):
            length = int(self.headers.get("Content-Length", 0))
            if length > 8000:
                return self._json(413, {"error": "message too long"})
            try:
                data = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(data, dict):
                    raise ValueError
            except (json.JSONDecodeError, ValueError):
                return self._json(400, {"error": "bad request"})
            ip = self.client_address[0]
            if path == "/api/phone-link/request":
                # Phone tapped Connect after discovering this PC. No code.
                result = phone_link.request_pair(ip, data.get("device", "Solo's phone"))
                return self._json(200 if result.get("ok") else 403, result)
            # Approve / deny happen on the PC itself: loopback + PC token.
            if ip not in ("127.0.0.1", "::1") or not self._authorised():
                return self._json(401, {"error": "Allow taps happen on the computer itself."})
            if path == "/api/phone-link/approve":
                return self._json(200, phone_link.approve(data.get("requestId", "")))
            return self._json(200, phone_link.deny(data.get("requestId", "")))
        if path in ("/api/tablet/pair", "/api/tablet/command", "/api/tablet/disconnect", "/api/tablet/forget",
                    "/api/tablet/switcher", "/api/tablet/calling", "/api/tablet/call-task", "/api/tablet/design", "/api/tablet/engine",
                    "/api/tablet/wingman/start", "/api/tablet/wingman/stop", "/api/tablet/wingman/status"):
            # Fallback link only: same WiFi + pairing code / session token.
            # The normal flow is /api/phone-link/* above (discovery + Allow).
            length = int(self.headers.get("Content-Length", 0))
            if length > 8000:
                return self._json(413, {"error": "message too long"})
            try:
                data = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(data, dict):
                    raise ValueError
            except (json.JSONDecodeError, ValueError):
                return self._json(400, {"error": "bad request"})
            ip = self.client_address[0]
            if path == "/api/tablet/pair":
                result = tablet_link.pair(ip, data.get("code", ""), data.get("device", "Phone"))
                return self._json(200 if result.get("ok") else 401, result)
            token = self.headers.get("X-Jarvis-Session", "") or str(data.get("session", ""))
            if path.startswith("/api/tablet/wingman/"):
                if not tablet_link._session(ip, token):
                    return self._json(401, {"error": "Pair this phone with Jarvis first."})
                import wingman_service
                if path == "/api/tablet/wingman/start":
                    if data.get("confirmed") is not True:
                        return self._json(403, {"ok": False, "needsConfirmation": True,
                                                "error": "Review and approve this exact task on the phone first."})
                    result = wingman_service.start(data.get("task", ""), confirmed=True)
                    return self._json(202 if result.get("ok") else 409, result)
                if path == "/api/tablet/wingman/stop":
                    return self._json(200, wingman_service.stop())
                return self._json(200, wingman_service.status())
            if path == "/api/tablet/disconnect":
                return self._json(200, tablet_link.disconnect(ip, token))
            if path == "/api/tablet/forget":
                return self._json(200, tablet_link.forget(ip, token))
            if path == "/api/tablet/switcher":
                if not tablet_link._session(ip, token):
                    return self._json(401, {"error": "Pair this phone with Jarvis first."})
                import switcher
                if data.get("action"):
                    ok, message = switcher.apply_action(data)
                    return self._json(200 if ok else 400,
                                      {"ok": ok, "message": message,
                                       "state": switcher.panel_state()})
                return self._json(200, switcher.panel_state())
            if path == "/api/tablet/calling":
                if not tablet_link._session(ip, token):
                    return self._json(401, {"error": "Pair this phone with Jarvis first."})
                import call_on_finish
                if "enabled" in data or "min_seconds" in data:
                    cfg = call_on_finish.set_settings(
                        enabled=data.get("enabled"),
                        min_seconds=data.get("min_seconds"))
                    return self._json(200, {"settings": cfg,
                                            "history": call_on_finish.history()})
                return self._json(200, {"settings": call_on_finish.settings(),
                                        "history": call_on_finish.history()})
            if path == "/api/tablet/design":
                if not tablet_link._session(ip, token):
                    return self._json(401, {"error": "Pair this phone with Jarvis first."})
                import level_render
                if data.get("latest"):
                    latest = level_render.latest_design()
                    if not latest:
                        return self._json(404, {"error": "No level design yet. Ask Jarvis to design a level first."})
                    return self._json(200, latest)
                level, description, rendered = level_render.design_and_render(
                    data.get("game") or "Candy Rush", data.get("theme") or "candy",
                    data.get("difficulty") or "normal")
                return self._json(200, {"svg": rendered["svg"], "name": rendered["name"],
                                        "file": rendered["file"],
                                        "description": description,
                                        "theme": level["theme"], "game": level["game"],
                                        "palette": level["palette"]})
            if path == "/api/tablet/engine":
                if not tablet_link._session(ip, token):
                    return self._json(401, {"error": "Pair this phone with Jarvis first."})
                import engine_view
                if data.get("action"):
                    ok, message = engine_view.apply_action(data)
                    return self._json(200 if ok else 400,
                                      {"ok": ok, "message": message,
                                       "state": engine_view.status()})
                return self._json(200, engine_view.status())
            if path == "/api/tablet/call-task":
                # Call-in tasking: she gives Jarvis a task from the phone
                # while away; the PC runs it and calls her phone back with
                # the result when it's done.
                if not tablet_link._session(ip, token):
                    return self._json(401, {"error": "Pair this phone with Jarvis first."})
                import call_on_finish
                text = str(data.get("text", "")).strip()
                if not text:
                    return self._json(400, {"error": "Say or type the task first."})
                call_on_finish.start_agent_task(text, call_me=True, source="mobile")
                return self._json(200, {"ok": True,
                                        "message": "On it — Jarvis will call your phone with the result when it's done."})
            result = tablet_link.execute(ip, token, data.get("text", ""),
                                         confirmed=bool(data.get("confirmed")))
            code = 200 if result.get("ok") or result.get("needsConfirmation") else 401
            return self._json(code, result)
        if path == "/api/phone/result":
            if not self._authorised():
                return self._json(401, {"error": "bad token"})
            length = int(self.headers.get("Content-Length", 0))
            if length > 8000000:
                return self._json(413, {"error": "result too big"})
            try:
                data = json.loads(self.rfile.read(length))
                phone.post_result(int(data.get("id", 0)), data.get("result") or {})
            except (json.JSONDecodeError, ValueError, TypeError):
                return self._json(400, {"error": "bad request"})
            return self._json(200, {"ok": True})
        if path == "/api/phone/notifications":
            # The phone app's notification listener posts each notification
            # here; notifications_aloud queues it under Solo's rules and
            # speaks it when allowed. Same token check as the phone bridge.
            if not self._authorised():
                return self._json(401, {"error": "bad token"})
            length = int(self.headers.get("Content-Length", 0))
            if length > 64000:
                return self._json(413, {"error": "notification too big"})
            try:
                data = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(data, dict):
                    raise ValueError
            except (json.JSONDecodeError, ValueError):
                return self._json(400, {"error": "bad request"})
            import notifications_aloud
            batch = data.get("notifications")
            if isinstance(batch, list):
                results = [notifications_aloud.ingest_phone_notification(item)
                           for item in batch if isinstance(item, dict)]
                return self._json(200, {"ok": True, "results": results})
            return self._json(200, notifications_aloud.ingest_phone_notification(data))
        remote_actions = ("/api/remote/click", "/api/remote/move", "/api/remote/scroll", "/api/remote/type", "/api/remote/key", "/api/remote/drag")
        github_post = ("/api/github/write", "/api/github/create")
        if path in github_post:
            # GitHub work from the phone uses the free git tools on this PC. No key in the app.
            if not self._authorised():
                return self._json(401, {"error": "bad token"})
            length = int(self.headers.get("Content-Length", 0))
            if length > 800000:
                return self._json(413, {"error": "file too big"})
            try:
                data = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(data, dict):
                    raise ValueError
            except (json.JSONDecodeError, ValueError):
                return self._json(400, {"error": "bad request"})
            if path == "/api/github/write":
                result = tools.github_write(data.get("repo", ""), data.get("path", ""), data.get("text", ""), data.get("message", "Update from Jarvis"))
            else:
                result = tools.github_create_repo(data.get("name", ""), bool(data.get("private", False)))
            return self._json(200, result)
        if path == "/api/pc/call":
            # Phone calls the PC: the PC window answers, speaks the reply and calls the phone back.
            if not self._authorised():
                return self._json(401, {"error": "bad token"})
            length = int(self.headers.get("Content-Length", 0))
            if length > 8000:
                return self._json(413, {"error": "message too long"})
            try:
                data = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(data, dict):
                    raise ValueError
            except (json.JSONDecodeError, ValueError):
                return self._json(400, {"error": "bad request"})
            text = str(data.get("text", "")).strip()[:2000]
            taken = pc_call.receive({"text": text, "at": time.time(), "source": "phone"})
            if not taken:
                pc_call.answer_in_background(text)
            return self._json(200, {"ok": True, "ringing": True})
        if path in ("/api/discord/start", "/api/discord/stop"):
            # Discord bot on the PC: the phone sends the Bot Token over the protected PC link.
            if not self._authorised():
                return self._json(401, {"error": "bad token"})
            if path == "/api/discord/stop":
                return self._json(200, discord_bot.stop())
            length = int(self.headers.get("Content-Length", 0))
            if length > 6000:
                return self._json(413, {"error": "request too long"})
            try:
                data = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(data, dict):
                    raise ValueError
            except (json.JSONDecodeError, ValueError):
                return self._json(400, {"error": "bad request"})
            result = discord_bot.start(data.get("token", ""), data.get("clientId", ""))
            return self._json(200 if result.get("ok") else 400, result)
        if path == "/api/specialist-brain/ask":
            if not self._authorised():
                return self._json(401, {"error": "bad token"})
            length = int(self.headers.get("Content-Length", 0))
            if length > 12000:
                return self._json(413, {"error": "message too long"})
            try:
                data = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(data, dict):
                    raise ValueError
            except (json.JSONDecodeError, ValueError):
                return self._json(400, {"error": "bad request"})
            brain_id = str(data.get("brain", "")).strip()
            question = str(data.get("text", "")).strip()
            if not brain_id or not question:
                return self._json(400, {"error": "Choose a brain and enter a question."})
            result = tools.run_tool("ask_specialist_brain", {"name": brain_id, "question": question})
            return self._json(200, {"brain": brain_id, "answer": result})
        if path == "/api/speak":
            # The PC app window's voice: the page's browser speech is
            # silent inside the packaged WebView2 window, so the page
            # asks Jarvis himself to say the line out loud on this PC
            # (voice.py — pyttsx3/SAPI on Windows, Piper/edge when set
            # up). The result is reported honestly: ok=False carries
            # the reason, which the page shows instead of pretending
            # Jarvis spoke.
            if not self._authorised():
                return self._json(401, {"error": "bad token"})
            length = int(self.headers.get("Content-Length", 0))
            if length > 12000:
                return self._json(413, {"error": "message too long"})
            try:
                data = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(data, dict):
                    raise ValueError
            except (json.JSONDecodeError, ValueError):
                return self._json(400, {"error": "bad request"})
            line = str(data.get("text", "")).strip()
            if not line:
                return self._json(400, {"error": "nothing to say"})
            try:
                import voice
                spoken = voice.speak(line[:600])
                error = "" if spoken else (voice.last_speech_error()
                                           or "no speech engine answered")
            except Exception as exc:
                spoken, error = False, str(exc)
            return self._json(200, {"ok": bool(spoken), "error": error})
        if path in ("/api/voiceprint/enroll_pc", "/api/voiceprint/verify_pc",
                    "/api/voiceprint/clear"):
            # Lady Bear's voiceprint (voiceprint.py): enrolment and
            # test clips are recorded on THIS PC's microphone and the
            # profile is stored on this PC only — nothing is uploaded.
            if not self._authorised():
                return self._json(401, {"error": "bad token"})
            try:
                import voiceprint
                if path == "/api/voiceprint/clear":
                    return self._json(200, {"ok": True,
                                            "status": voiceprint.clear()})
                if path == "/api/voiceprint/enroll_pc":
                    return self._json(200, {"ok": True,
                                            "status": voiceprint.enroll_from_pc()})
                result = voiceprint.verify_from_pc()
                return self._json(200, {"ok": True, "result": result})
            except Exception as exc:
                return self._json(200, {"ok": False, "error": str(exc)})
        if path == "/api/switcher":
            if not self._authorised():
                return self._json(401, {"error": "bad token"})
            length = int(self.headers.get("Content-Length", 0))
            if length > 12000:
                return self._json(413, {"error": "message too long"})
            try:
                data = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(data, dict):
                    raise ValueError
            except (json.JSONDecodeError, ValueError):
                return self._json(400, {"error": "bad request"})
            import switcher
            ok, message = switcher.apply_action(data)
            return self._json(200 if ok else 400,
                              {"ok": ok, "message": message,
                               "state": switcher.panel_state()})
        if path == "/api/calling":
            if not self._authorised():
                return self._json(401, {"error": "bad token"})
            length = int(self.headers.get("Content-Length", 0))
            if length > 12000:
                return self._json(413, {"error": "message too long"})
            try:
                data = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(data, dict):
                    raise ValueError
            except (json.JSONDecodeError, ValueError):
                return self._json(400, {"error": "bad request"})
            import call_on_finish
            if data.get("action") == "call_now":
                ok, detail = call_on_finish.call_me_now(
                    data.get("message") or "Hi, it's Jarvis calling from your computer. The calling link works.")
                return self._json(200 if ok else 502,
                                  {"ok": ok, "message": detail,
                                   "settings": call_on_finish.settings(),
                                   "history": call_on_finish.history()})
            cfg = call_on_finish.set_settings(enabled=data.get("enabled"),
                                              min_seconds=data.get("min_seconds"))
            return self._json(200, {"settings": cfg,
                                    "history": call_on_finish.history()})
        if path == "/api/design":
            if not self._authorised():
                return self._json(401, {"error": "bad token"})
            length = int(self.headers.get("Content-Length", 0))
            if length > 12000:
                return self._json(413, {"error": "message too long"})
            try:
                data = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(data, dict):
                    raise ValueError
            except (json.JSONDecodeError, ValueError):
                return self._json(400, {"error": "bad request"})
            import level_render
            level, description, rendered = level_render.design_and_render(
                data.get("game") or "Candy Rush", data.get("theme") or "candy",
                data.get("difficulty") or "normal")
            return self._json(200, {"svg": rendered["svg"], "name": rendered["name"],
                                    "file": rendered["file"],
                                    "description": description,
                                    "theme": level["theme"], "game": level["game"],
                                    "palette": level["palette"]})
        if path == "/api/engine":
            if not self._authorised():
                return self._json(401, {"error": "bad token"})
            length = int(self.headers.get("Content-Length", 0))
            if length > 12000:
                return self._json(413, {"error": "message too long"})
            try:
                data = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(data, dict):
                    raise ValueError
            except (json.JSONDecodeError, ValueError):
                return self._json(400, {"error": "bad request"})
            import engine_view
            ok, message = engine_view.apply_action(data)
            return self._json(200 if ok else 400,
                              {"ok": ok, "message": message,
                               "state": engine_view.status()})
        if path not in ("/api/chat", "/api/task", "/api/task/stop", "/api/share") + remote_actions:
            return self._send(404, b"Not found", "text/plain")
        if not self._authorised():
            return self._json(401, {"error": "bad token"})
        if path in remote_actions:
            # PC clicker: the phone sends taps, keys and text to this computer.
            length = int(self.headers.get("Content-Length", 0))
            if length > 30000:
                return self._json(413, {"error": "message too long"})
            try:
                data = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(data, dict):
                    raise ValueError
            except (json.JSONDecodeError, ValueError):
                return self._json(400, {"error": "bad request"})
            if path == "/api/remote/click":
                result = desktop_remote.click(data.get("x", 0), data.get("y", 0), data.get("button", "left"), data.get("clicks", 1))
            elif path == "/api/remote/move":
                result = desktop_remote.move(data.get("x", 0), data.get("y", 0))
            elif path == "/api/remote/scroll":
                result = desktop_remote.scroll(data.get("dy", 0))
            elif path == "/api/remote/type":
                result = desktop_remote.type_text(data.get("text", ""))
            elif path == "/api/remote/drag":
                result = desktop_remote.drag(data.get("x1", 0), data.get("y1", 0), data.get("x2", 0), data.get("y2", 0))
            else:
                result = desktop_remote.key(data.get("key", ""))
            return self._json(200, result)
        if path == "/api/task/stop":
            desktop_agent.stop_background()
            return self._json(200, {"stopping": True})
        if path == "/api/share":
            # The phone sends its work (a game page, notes, and so on) to the PC shared folder.
            length = int(self.headers.get("Content-Length", 0))
            if length > 20000000:
                return self._json(413, {"error": "file too big"})
            try:
                data = json.loads(self.rfile.read(length))
                name = re.sub(r"[^A-Za-z0-9._-]", "_", str(data.get("name", ""))).lstrip(".")
                if not name:
                    return self._json(400, {"error": "missing file name"})
                payload = base64.b64decode(str(data.get("data", "")))
                folder = WORKSPACE / "shared"
                folder.mkdir(parents=True, exist_ok=True)
                target = folder / name
                target.write_bytes(payload)
            except (json.JSONDecodeError, ValueError, TypeError, OSError):
                return self._json(400, {"error": "bad request"})
            return self._json(200, {"ok": True, "path": str(target), "size": len(payload)})
        length = int(self.headers.get("Content-Length", 0))
        if length > 10000:
            return self._json(413, {"error": "message too long"})
        try:
            body = json.loads(self.rfile.read(length))
            text = str(body.get("text", "")).strip()
        except (json.JSONDecodeError, ValueError):
            return self._json(400, {"error": "bad request"})
        if not text:
            return self._json(400, {"error": "empty message"})
        if path == "/api/task":
            started = desktop_agent.start_background(text, dry_run=DESKTOP_DRY_RUN)
            if started and isinstance(body, dict) and "call_me" in body:
                # Item G: she asked (or declined) to be called when this
                # desktop task finishes — watch for the finish and ring
                # her phone through the Jarvis app if it qualifies.
                import call_on_finish
                call_on_finish.watch_desktop_task(
                    text, call_me=bool(body.get("call_me")))
            return self._json(200, {"started": started, "running": desktop_agent.is_running()})
        events = []
        # Deterministic voice commands answer BEFORE the model, the
        # same quick_commands layer the Tk cockpit already uses
        # (gui.py) — so "switch to Stark", "switch brains to Maya",
        # "talk to Friday", "what time is it" and friends work in the
        # app window exactly as they do by voice in the cockpit, with
        # no model involved. Persona switches land in
        # personas.set_active_persona — the very function the Switch
        # persona button ends at (via switcher.set_persona) — so
        # voice and taps can never disagree. The reply is a normal
        # "say" event, so it is shown in the dialogue and spoken
        # aloud by the page like any other reply.
        try:
            import quick_commands
            quick = quick_commands.handle(text)
        except Exception:
            quick = None
        if quick:
            return self._json(200, {"events": [
                {"kind": "say", "text": quick}]})
        # One chat turn gets a hard time budget. A single brain call
        # used to be able to run for minutes (an in-process model
        # generating with no deadline), which left the app sitting in
        # "Jarvis is thinking…" with every other control starved
        # behind it. The turn now runs on a worker thread; when the
        # budget runs out the app answers with a visible "took too
        # long" line instead of thinking forever. The worker may
        # finish in the background — it still holds the chat lock, so
        # turns stay serialised and history stays consistent — but
        # the window is never held hostage by it.
        done = threading.Event()

        def _run_turn():
            with lock:
                try:
                    run_turn(text, history,
                             lambda kind, t: events.append(
                                 {"kind": kind, "text": t}))
                    del history[:-60]
                except Exception as exc:
                    events.append({
                        "kind": "say",
                        "text": "Something went wrong while I was "
                                "thinking: %s" % exc})
                finally:
                    done.set()

        threading.Thread(target=_run_turn, daemon=True).start()
        if not done.wait(timeout=CHAT_TURN_TIMEOUT):
            events.append({
                "kind": "say",
                "text": "That took too long, so I stopped it. Nothing "
                        "is stuck — ask me again, or ask for something "
                        "smaller."})
        self._json(200, {"events": events})

    def log_message(self, fmt, *args):  # keep the console quiet
        pass


def main():
    global TOKEN
    parser = argparse.ArgumentParser(description="Jarvis web app for phones and browsers")
    parser.add_argument("--lan", action="store_true", help="allow phones on your Wi-Fi to connect")
    parser.add_argument("--cert", help="TLS certificate file (for HTTPS)")
    parser.add_argument("--key", help="TLS key file (for HTTPS)")
    parser.add_argument("--port", type=int, default=WEB_PORT)
    args = parser.parse_args()

    TOKEN = load_token()
    WEB_DIR.mkdir(exist_ok=True)
    if not (WEB_DIR / "icon.png").exists():
        make_icon(WEB_DIR / "icon.png")
    WORKSPACE.mkdir(parents=True, exist_ok=True)

    # Phone requests can't approve commands on the PC, so approvals are refused here.
    tools.confirm_callback = lambda question: False

    host = "0.0.0.0" if args.lan else "127.0.0.1"
    httpd = ThreadingHTTPServer((host, args.port), Handler)
    scheme = "http"
    if args.cert and args.key:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(args.cert, args.key)
        httpd.socket = context.wrap_socket(httpd.socket, server_side=True)
        scheme = "https"

    start_discovery(args.port)
    try:
        discord_bot.auto_start()  # bring back the Discord bot if a token was saved before
    except Exception:
        pass
    shown_host = lan_address() if args.lan else "127.0.0.1"
    print("Jarvis web app is running.")
    print(f"Open on this PC or phone:  {scheme}://{shown_host}:{args.port}/?token={TOKEN}")
    if args.lan and scheme == "http":
        print("Note: phone microphone and 'Add to Home Screen' need HTTPS. See README for Tailscale.")
    print("Keep this token private. Press Ctrl+C to stop.")
    print("Phone link (same WiFi): Jarvis Mobile on your phone finds this computer "
          "by itself — tap Connect on the phone, then Allow here. No codes. "
          "Jarvis remembers your phone after that first Allow.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nJarvis web app stopped.")


if __name__ == "__main__":
    main()
