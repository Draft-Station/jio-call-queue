#!/usr/bin/env python3
"""Local bridge between jio-call-queue.html and the SIP phone on this PC.

The page cannot see or control a phone call. This little server sits on
127.0.0.1 and does two jobs:

  1. the page POSTs /call?n=98765...  -> this launches the dialer
  2. the dialer reports call events   -> the page learns the call ended and
     (RusTone hooks / your own app)      opens the remark box by itself

Run:  python jio-call-bridge.py                     (dials through the Windows tel: handler)
      python jio-call-bridge.py --dial "C:\\Program Files\\rustone\\rustone.exe sip:{n}"

Endpoints (loopback only, CORS open):
  GET  /health                       {"ok":true,"dialer":...}
  GET  /state                        {"seq":n,"active":bool,"number":"...","event":"...","duration":s}
  POST /call?n=98765...              start a call
  GET  /event?e=end&n=98765...&d=42  reported by the dialer (see [hooks] below)

RusTone settings.toml:
  [hooks]
  call_end  = 'curl "http://127.0.0.1:8765/event?e=end&n={number}&d={duration}"'
  call_busy = 'curl "http://127.0.0.1:8765/event?e=busy&n={number}"'
"""
import argparse
import json
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

STATE = {"seq": 0, "active": False, "number": "", "event": "", "duration": 0, "started": 0.0}
LOCK = threading.RLock()
DIAL = "tel:{n}"
PORT = 8765


def bump(**kw):
    with LOCK:
        STATE.update(kw)
        STATE["seq"] += 1
        return STATE["seq"]


def default_dial():
    """RusTone installed for this user -> dial it directly (Windows may route
    tel: links to Phone Link instead, which cannot make a landline call)."""
    local = os.environ.get("LOCALAPPDATA")
    if local:
        exe = os.path.join(local, "RusTone", "rustone.exe")
        if os.path.exists(exe):
            return '"' + exe + '" {n}'
    return "tel:{n}"


def launch(number):
    line = DIAL.replace("{n}", number)
    head = line.split(":", 1)[0].lower()
    if line.startswith('"') or "://" in line or head in ("tel", "sip", "callto"):
        if line.startswith('"'):
            exe, _, rest = line[1:].partition('"')
            argv = [exe] + rest.split()
            subprocess.Popen(argv)             # a program with arguments
        else:
            startfile = getattr(os, "startfile", None)
            if startfile is None:
                raise RuntimeError("os.startfile is Windows-only; use --dial with a command")
            startfile(line)                    # Windows shell -> registered handler
    else:
        subprocess.Popen(line.split())         # a plain command line
    return bump(active=True, number=number, event="dial", started=time.time(), duration=0)


class Handler(BaseHTTPRequestHandler):
    server_version = "jio-call-bridge"

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_OPTIONS(self):
        self._send(204, {})

    def do_GET(self):
        self.route()

    def do_POST(self):
        self.route()

    def route(self):
        url = urlparse(self.path)
        q = parse_qs(url.query)
        path = url.path.rstrip("/") or "/"

        if path == "/health":
            return self._send(200, {"ok": True, "dialer": DIAL, "port": PORT})

        if path == "/state":
            with LOCK:
                return self._send(200, dict(STATE))

        if path == "/call":
            digits = "".join(c for c in q.get("n", [""])[0] if c.isdigit())
            if not digits:
                return self._send(400, {"ok": False, "error": "missing n"})
            try:
                seq = launch(digits)
            except Exception as e:
                return self._send(500, {"ok": False, "error": str(e)})
            return self._send(200, {"ok": True, "seq": seq})

        if path == "/event":
            event = (q.get("e", [""])[0] or "start").lower()
            number = q.get("n", [""])[0].strip()   # "+91..." arrives as " 91..." ('+' = space in a query)
            try:
                duration = int(float(q.get("d", ["0"])[0] or 0))
            except ValueError:
                duration = 0
            with LOCK:
                started = STATE["started"]
                current = STATE["number"]
            if event in ("end", "busy", "declined"):
                if duration <= 0 and started:
                    duration = int(time.time() - started)
                seq = bump(active=False, event=event, duration=duration,
                           number=number or current)
            else:
                seq = bump(active=True, event=event,
                           number=number or current, started=started or time.time())
            return self._send(200, {"ok": True, "seq": seq})

        self._send(404, {"ok": False, "error": "unknown path"})


def main():
    global DIAL, PORT
    p = argparse.ArgumentParser(description="Bridge between the call queue page and a SIP phone.")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--dial", default=None,
                   help='launch template; {n} is the number, e.g. "tel:{n}" or "C:\\...\\rustone.exe {n}"')
    a = p.parse_args()
    PORT, DIAL = a.port, (a.dial or default_dial())

    try:
        srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError as e:
        print(f"Cannot listen on 127.0.0.1:{PORT} - {e}")
        print("Something else is already using that port. Close it or pass --port 8766.")
        return 1

    print(f"jio-call-bridge on http://127.0.0.1:{PORT}")
    print(f"dialer: {DIAL}")
    print("keep this window open; Ctrl+C to stop")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
