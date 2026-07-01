#!/usr/bin/env python3
"""Serve the public/ folder locally. Open the printed URL on any device on your wifi.

    python serve.py            # http://localhost:8000
    python serve.py 9000       # custom port
"""
import http.server
import socket
import sys
from pathlib import Path

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
DIR = str(Path(__file__).resolve().parent / "public")


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=DIR, **k)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *a):
        pass


def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "localhost"


if __name__ == "__main__":
    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"LinePulse serving at:")
    print(f"  this machine : http://localhost:{PORT}")
    print(f"  same wifi    : http://{lan_ip()}:{PORT}   (open this on your phone)")
    print("Ctrl-C to stop.")
    httpd.serve_forever()
