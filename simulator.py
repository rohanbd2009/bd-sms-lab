#!/usr/bin/env python3
"""
simulator — লোকাল mock endpoint-গুলোতে OTP flood সিমুলেশন + লাইভ ড্যাশবোর্ড।

গুরুত্বপূর্ণ: সব request যায় শুধু 127.0.0.1-এ চলা mock server-এ। কোনো বাস্তব নম্বরে,
কোনো আসল কোম্পানির API-তে কিছুই যায় না।
"""

from __future__ import annotations

import json
import sys
import threading
import time
import urllib.error
import urllib.request
from typing import Optional

import mock_server

SIM_TARGET = "01700000000"


def _national(target: str) -> str:
    """01700000000 / +8801700000000 -> 01700000000 (national form)"""
    digits = "".join(ch for ch in str(target) if ch.isdigit())
    if digits.startswith("880") and len(digits) == 13:
        digits = digits[3:]
    if len(digits) == 10:
        digits = "0" + digits
    return digits if len(digits) == 11 else SIM_TARGET


def _e164(target: str) -> str:
    """01700000000 -> +8801700000000"""
    return "+880" + _national(target)[1:]


def _post(url: str, payload: dict, timeout: float = 8.0) -> bool:
    body = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=body,
                                 headers={"Content-Type": "application/json",
                                          "User-Agent": "bd-sms-lab/1.0"},
                                 method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp.read()
            return 200 <= resp.status < 300
    except urllib.error.HTTPError as exc:
        try:
            exc.read()
        except Exception:
            pass
        return False
    except Exception:
        return False


class _Panel:
    """টার্মিনালে লাইভ multi-line ড্যাশবোর্ড।"""

    def __init__(self) -> None:
        self.prev_lines = 0

    def draw(self, lines, first: bool = False) -> None:
        out = ""
        if not first and self.prev_lines:
            out += f"\x1b[{self.prev_lines}A"
        for index, line in enumerate(lines):
            out += "\x1b[2K" + line
            if index < len(lines) - 1:
                out += "\n"
        sys.stdout.write(out)
        sys.stdout.flush()
        self.prev_lines = len(lines)

    def clear(self) -> None:
        if self.prev_lines:
            sys.stdout.write(f"\x1b[{self.prev_lines}A" + "\x1b[0J")
            sys.stdout.flush()
            self.prev_lines = 0


def run_flood(count: int = 50, interval: float = 0.3, concurrency: int = 5,
              target: str = SIM_TARGET, show_panel: bool = True,
              failure_rate: float = 0.05) -> dict:
    """
    লোকাল mock server চালু করে তার বিরুদ্ধে flood সিমুলেশন চালায়।
    শেষে একটি summary dict ফেরত দেয়।
    """
    count = max(1, int(count))
    interval = max(0.0, float(interval))
    concurrency = max(1, min(int(concurrency), 16))

    server, port = mock_server.start()
    prev_rate = mock_server.set_failure_rate(failure_rate)
    base = f"http://127.0.0.1:{port}"
    endpoints = list(mock_server.ENDPOINTS)

    per_ep = {ep: {"ok": 0, "fail": 0} for ep in endpoints}
    totals = {"sent": 0, "fail": 0, "done": 0}
    lock = threading.Lock()
    stop_event = threading.Event()
    started = time.time()

    def worker(index: int) -> None:
        endpoint = endpoints[index % len(endpoints)]
        seq = 0
        while not stop_event.is_set():
            with lock:
                if totals["done"] >= count:
                    stop_event.set()
                    return
            seq += 1
            ok = _post(base + endpoint,
                       {"phone": _national(target), "otp": f"{seq:06d}", "seq": seq,
                        "worker": index, "endpoint": endpoint})
            with lock:
                per_ep[endpoint]["ok" if ok else "fail"] += 1
                totals["sent" if ok else "fail"] += 1
                totals["done"] += 1
                if totals["done"] >= count:
                    stop_event.set()
            if interval:
                time.sleep(interval)

    panel = _Panel()
    try:
        if show_panel:
            panel.draw([
                "  bd-sms-lab · local OTP flood simulator",
                "  " + "-" * 52,
                f"  target   : +880{target}   (simulation only)",
                f"  endpoint : {base}",
                f"  workers  : {concurrency}   interval: {interval}s   amount: {count}",
                "  " + "-" * 52,
            ] + [f"  {ep:<20}  0" for ep in endpoints] + [
                "  " + "-" * 52,
                "  sent 0/0",
            ], first=True)

        threads = [threading.Thread(target=worker, args=(i,), daemon=True)
                   for i in range(concurrency)]
        for thread in threads:
            thread.start()

        while any(t.is_alive() for t in threads):
            elapsed = time.time() - started
            rate = totals["done"] / elapsed if elapsed > 0 else 0.0
            lines = [
                "  bd-sms-lab · local OTP flood simulator",
                "  " + "-" * 52,
                f"  target   : +880{target}   (simulation only)",
                f"  endpoint : {base}",
                f"  workers  : {concurrency}   interval: {interval}s   amount: {count}",
                "  " + "-" * 52,
            ]
            for ep in endpoints:
                ok = per_ep[ep]["ok"]
                fail = per_ep[ep]["fail"]
                lines.append(f"  {ep:<20}  ok {ok:<4} fail {fail}")
            lines += [
                "  " + "-" * 52,
                f"  sent {totals['done']}/{count}   failed {totals['fail']}   "
                f"elapsed {elapsed:.1f}s   rate {rate:.1f}/s",
            ]
            if show_panel:
                panel.draw(lines)
            time.sleep(0.15)

        for thread in threads:
            thread.join(timeout=2)
    finally:
        mock_server.set_failure_rate(prev_rate)
        mock_server.stop(server)

    elapsed = time.time() - started
    summary = {
        "target": _e164(target),
        "mode": "local simulation (127.0.0.1 only)",
        "requested": count,
        "sent": totals["sent"],
        "failed": totals["fail"],
        "per_endpoint": per_ep,
        "elapsed_seconds": round(elapsed, 2),
        "requests_received_by_mock": mock_server.snapshot()["count"],
    }
    if show_panel:
        panel.clear()
        print("  ✔ সিমুলেশন সম্পন্ন")
        print(f"    target   : {summary['target']}  (কোনো বাস্তব নম্বরে যায়নি)")
        print(f"    sent     : {summary['sent']}   failed: {summary['failed']}")
        print(f"    elapsed  : {summary['elapsed_seconds']}s   "
              f"mock-এ পড়েছে: {summary['requests_received_by_mock']}")
        print()
    return summary
