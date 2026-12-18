"""Loopback-only preview and optional, non-activating Windows pet."""
import argparse
import queue, json, logging
from listener import listener
from core.mochi_chat import SmallTalk
from core.mochi_local_chat import LocalChat
from core.mochi_assistant import Assistant
from core.mochi_desktop import WALLPAPERS

# The full assistant config enables debug logging. Avoid logging every UIA object in the companion.
logging.getLogger().setLevel(logging.WARNING)
logging.getLogger("comtypes").setLevel(logging.WARNING)
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PyQt6.QtWidgets import QApplication
from companion import Companion

ROOT = Path(__file__).resolve().parent
FILES = {"/": "index.html", **{"/" + f: f for f in ("style.css", "app.js", "cat.js", *WALLPAPERS,"detective.png","chess-practice.mjs","preview-replies.mjs","mochi-router.mjs","vendor/chess.mjs")}}
TIMES = {"sleepCarry":0,"climb":0,"scratch":1.8,"idle": 0, "nap": 0, "wave": 2.2, "love": 2, "run": 2, "land": .24, "fall": 0, "point": 2, "dance": 4,
         "jump": .85, "wake": 1.1, "hide": 1.1, "portal": 2.1, "hang": 6,
         "listen": 8, "speak": 2.4, "carry": 0, "inspect": 2.6}
events = queue.Queue(maxsize=64)
chat = SmallTalk()
reasoner = LocalChat()
assistant = Assistant()


def dispatch(path, value):
    if path == "approve":
        try:
            return {"text": assistant.approve(value)}
        except Exception:
            logging.exception("Reviewed command failed")
            return {"text": "I couldn't verify that action. Check the Mochi log."}
    if path == "assistant":
        return assistant.handle(value)
    if path == "chat":
        reply = chat.reply(value)
        if reply:
            reasoner.remember(value, reply)
        return {"text": reply}
    if path == "reason":
        return {"text": reasoner.answer(value)}
    raise ValueError("Unknown command route")


class Preview(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def valid_host(self):
        port = self.server.server_port
        return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def do_GET(self):
        if not self.valid_host() or self.path not in FILES:
            return self.send_error(404)
        file = ROOT / FILES[self.path]
        body = file.read_bytes()
        self.send_response(200)
        mime = {".png":"image/png",".html": "text/html", ".css": "text/css", ".js": "text/javascript",".mjs":"text/javascript"}
        self.send_header("Content-Type", mime[file.suffix] + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if (not self.valid_host() or self.headers.get("Origin") != "http://" + self.headers["Host"]
                or self.headers.get("X-Mochi") != "1"):
            return self.send_error(403)
        try:
            size = int(self.headers.get("Content-Length", "-1"))
            if not 0 <= size <= 250000:
                return self.send_error(413)
            body = self.rfile.read(size)
            if self.path.startswith("/sprite/") and self.path[8:] in (*TIMES,"gate"):
                if body[:8] != b"\x89PNG\r\n\x1a\n" or body[16:24] != b"\x00\x00\x0a\x80\x00\x00\x00\x64":
                    return self.send_error(400)
                events.put_nowait(("sprite", self.path[8:], body))
            else:
                value = body.decode("utf8")
                if self.path in ("/chat","/reason","/assistant","/approve") and 0 < len(value) <= 240:
                    result = dispatch(self.path[1:], value)
                    data = json.dumps(result).encode()
                    self.send_response(200)
                    self.send_header("Content-Type","application/json")
                    self.send_header("Content-Length",str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                if self.path == "/status" or (self.path == "/mic" and value in ("on","off","poll")):
                    if self.path == "/status":
                        result = {"mic": listener.status, "overlay": self.server.pet.enabled,
                                  "state": self.server.pet.state}
                    else:
                        result = listener.poll(value)
                    data = json.dumps(result).encode()
                    self.send_response(200)
                    self.send_header("Content-Type","application/json")
                    self.send_header("Content-Length",str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                if self.path == "/say" and 0 < len(value) <= 500:
                    events.put_nowait(("/say", value, None))
                    self.send_response(204)
                    self.end_headers()
                    return
                allowed = {"/action": (*TIMES,"search","message","preview","channel","video","icon"), "/voice": ("on", "off", "male", "female"), "/overlay": ("on", "off"),
                           "/delay": ("0", "15", "120", "150", "180")}
                if value not in allowed.get(self.path, ()):
                    return self.send_error(400)
                events.put_nowait((self.path, value, None))
        except (ValueError, queue.Full):
            return self.send_error(400)
        self.send_response(204)
        self.end_headers()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--desktop", action="store_true")
    parser.add_argument("--web", action="store_true", help="Run the optional browser preview")
    args = parser.parse_args()
    if args.port is not None and not 0 <= args.port <= 65535:
        parser.error("Port must be between 0 and 65535")
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    import signal
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    standalone = not args.web and not args.quiet and args.port is None
    if standalone:
        from PyQt6.QtCore import QLockFile, QDir
        from desktop_session import DesktopSession
        lock = QLockFile(QDir.tempPath()+"/mochi-companion.lock")
        lock.setStaleLockTime(0)
        if not lock.tryLock():
            sys.exit(0)
    pet = Companion(events, TIMES)
    threading.Thread(target=assistant.handle, args=("prepare companion",), daemon=True).start()
    if standalone:
        session = DesktopSession(pet, dispatch)
    else:
        server = ThreadingHTTPServer(("127.0.0.1", 8765 if args.port is None else args.port), Preview)
        server.pet = pet
        threading.Thread(target=server.serve_forever, daemon=True).start()
        if not args.quiet:
            url = f"http://127.0.0.1:{server.server_port}/"
            webbrowser.open(url + ("#desktop" if args.desktop else ""))
    sys.exit(app.exec())
