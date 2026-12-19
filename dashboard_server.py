#!/usr/bin/env python3
"""Serve the Neon Brass league dashboard on the LAN.

Serves system/dashboard/ at / and system/results/ at /results/ so match
traces and drill outputs are reachable from the same address. Stdlib only.
Bind 0.0.0.0:8240 — LAN only by network topology; do not port-forward.
"""
import http.server
import functools
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DASH = ROOT / "dashboard"
RESULTS = ROOT / "results"
PORT = 8240


class Handler(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path):
        path = path.split("?", 1)[0].split("#", 1)[0]
        if path.startswith("/results/"):
            return str(RESULTS / path[len("/results/"):])
        if path in ("/", ""):
            return str(DASH / "index.html")
        return str(DASH / path.lstrip("/"))

    def log_message(self, fmt, *args):  # quiet; journald keeps the rest
        pass


if __name__ == "__main__":
    handler = functools.partial(Handler)
    with http.server.ThreadingHTTPServer(("0.0.0.0", PORT), handler) as srv:
        print(f"neon-brass dashboard on http://0.0.0.0:{PORT}", flush=True)
        srv.serve_forever()
