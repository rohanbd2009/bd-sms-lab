#!/usr/bin/env python3
"""
mock_server — লোকাল fake OTP provider।

শুধু 127.0.0.1-এ bind হয় এবং কোনো আসল কোম্পানির endpoint ছোঁয় না। কাজ হলো আপনার
নিজের ক্লায়েন্ট কোড / OTP flow টেস্ট করা — request body, header, retry আর rate-limit
লগ ঠিকমতো আসছে কিনা দেখা।
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

RECEIVED = []


class _Handler(BaseHTTPRequestHandler):
    server_version = "MockOTP/1.0"

    def _send(self, code: int, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):  # noqa: N802 - http.server API
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length).decode(errors="replace") if length else ""
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            data = {"_raw": raw}
        RECEIVED.append({"path": self.path, "data": data})
        if self.path.endswith("/otp/send"):
            self._send(200, {"status": "sent", "otp": "000000", "seq": len(RECEIVED)})
        elif self.path.endswith("/otp/verify"):
            self._send(200, {"status": "verified"})
        else:
            self._send(404, {"status": "not_found"})

    def do_GET(self):  # noqa: N802
        if self.path.endswith("/stats"):
            self._send(200, {"count": len(RECEIVED), "requests": RECEIVED[-10:]})
        else:
            self._send(200, {"status": "ok", "received": len(RECEIVED)})

    def log_message(self, *args):  # silence noisy logging
        return


def start(port: int = 0):
    """(server, port) ফেরত দেয় — background thread-এ চলবে।"""
    server = ThreadingHTTPServer(("127.0.0.1", port), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, server.server_address[1]


def stop(server) -> None:
    try:
        server.shutdown()
        server.server_close()
    except Exception:
        pass
