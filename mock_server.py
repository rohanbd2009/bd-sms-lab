#!/usr/bin/env python3
"""
mock_server — লোকাল fake OTP provider (কয়েকটি endpoint সহ)।

শুধু 127.0.0.1-এ bind হয় এবং কোনো আসল কোম্পানির endpoint ছোঁয় না। কাজ হলো আপনার
নিজের ক্লায়েন্ট কোড / OTP flow টেস্ট করা — body, header, retry আর rate-limit লগ
ঠিকআছে কিনা দেখা।
"""

from __future__ import annotations

import json
import random
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# সিমুলেশনের জন্য নকল provider endpoint-গুলো
ENDPOINTS = [
    "/otp/send",
    "/otp/verify",
    "/api/register",
    "/api/login",
    "/auth/otp",
]

RECEIVED = []
_COUNTS = {ep: {"ok": 0, "fail": 0} for ep in ENDPOINTS}
_LOCK = threading.Lock()

# সিমুলেশনে random failure এর হার। ডিফল্ট 0 যাতে টেস্ট deterministic থাকে;
# simulator.run_flood() চালু করলে নিজে 5% বসায়।
FAILURE_RATE = 0.0


def set_failure_rate(rate: float) -> float:
    """FAILURE_RATE বদলায় এবং আগের মান ফেরত দেয়।"""
    global FAILURE_RATE
    previous = FAILURE_RATE
    FAILURE_RATE = max(0.0, min(float(rate), 1.0))
    return previous


class _Handler(BaseHTTPRequestHandler):
    server_version = "MockOTP/1.0"

    def _send(self, code: int, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length).decode(errors="replace") if length else ""
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            data = {"_raw": raw}

        # ছোটখাটো random failure — ড্যাশবোর্ডে fail counter সত্যিকারের মতো দেখানোর জন্য
        failed = random.random() < FAILURE_RATE
        with _LOCK:
            RECEIVED.append({"path": self.path, "data": data})
            if self.path in _COUNTS:
                _COUNTS[self.path]["fail" if failed else "ok"] += 1

        if failed:
            self._send(500, {"status": "error", "message": "simulated upstream failure"})
            return
        if self.path not in _COUNTS:
            self._send(404, {"status": "not_found", "path": self.path})
            return
        if self.path.endswith("/verify"):
            self._send(200, {"status": "verified"})
        elif self.path.endswith("/register"):
            self._send(200, {"status": "registered", "seq": len(RECEIVED)})
        elif self.path.endswith("/login"):
            self._send(200, {"status": "login_pending", "seq": len(RECEIVED)})
        else:
            self._send(200, {"status": "sent", "otp": "000000", "seq": len(RECEIVED)})

    def do_GET(self):  # noqa: N802
        if self.path.endswith("/stats"):
            with _LOCK:
                self._send(200, {"count": len(RECEIVED),
                                 "per_endpoint": {k: dict(v) for k, v in _COUNTS.items()}})
        else:
            self._send(200, {"status": "ok", "received": len(RECEIVED)})

    def log_message(self, *args):
        return


def reset() -> None:
    """টেস্টের জন্য কাউন্টার রিসেট।"""
    with _LOCK:
        RECEIVED.clear()
        for ep in ENDPOINTS:
            _COUNTS[ep] = {"ok": 0, "fail": 0}


def snapshot() -> dict:
    with _LOCK:
        return {"count": len(RECEIVED),
                "per_endpoint": {k: dict(v) for k, v in _COUNTS.items()}}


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
