#!/usr/bin/env python3
"""
bd-sms-lab — Bangladesh SMS testing toolkit (Termux-friendly, stdlib only).

কমান্ড:
    python main.py check 01712345678      # নম্বর যাচাই + operator
    python main.py lookup                  # operator prefix টেবিল
    python main.py mock-flood --count 20   # লোকাল mock OTP সার্ভারে flood (নিরাপদ)
    python main.py selftest                # দ্রুত চেক
    python main.py send --to 017... --message "..." --provider fast2sms --api-key KEY --live
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time

import bd_ops
import mock_server
from providers import (
    MAX_MESSAGES_PER_RUN,
    MIN_INTERVAL_SECONDS,
    SendBlocked,
    is_allowed,
    load_allowlist,
    send_test_message,
)

APP_NAME = "bd-sms-lab"
VERSION = "1.0.0"
ALLOW_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".allowed_numbers")

BANNER = r"""
 ____  ____  _____  __  __    ____    _  _____ _____
|  _ \|  _ \| ____| \ \/ /   / ___|  | |_   _| ____|
| |_) | |_) |  _|    \  /    \___ \  |   | | |  _|
|  _ <|  _ <| |___   /  \     ___) | |   | | | |___
|_| \_|\_| \_|____| /_/\\_\____/  |_|   |_| |_____|
"""


def cmd_check(args) -> int:
    info = bd_ops.describe(args.number)
    if args.json:
        print(json.dumps(info, ensure_ascii=False, indent=2))
        return 0 if info["valid"] else 1
    print(f"input      : {info['input']}")
    if not info["valid"]:
        print(f"result     : INVALID — {info['reason']}")
        return 1
    print(f"E.164      : {info['e164']}")
    print(f"national   : {info['national']}")
    print(f"operator   : {info['operator']}")
    if info["shared_prefix"]:
        print("note       : এই prefix-টি একাধিক operator-এর মধ্যে ভাগ হয়েছে")
    return 0


def cmd_lookup(args) -> int:
    print("Bangladesh mobile operator prefix table")
    print("-" * 46)
    for prefix, operator in bd_ops.operator_table():
        print(f"  {prefix}  ->  {operator}")
    print("-" * 46)
    print("উদাহরণ: 01712345678 (Grameenphone), 01612345678 (Robi)")
    return 0


def cmd_mock_flood(args) -> int:
    """লোকাল mock server-এর দিকে OTP request পাঠায় — কেউ প্রভাবিত হয় না।"""
    server, port = mock_server.start(args.port)
    url = f"http://127.0.0.1:{port}/otp/send"
    spinner = "|/-\\"
    try:
        print(f"Mock OTP flood -> {url}  (local only, কোনো আসল নম্বরে যাচ্ছে না)")
        print(f"requests: {args.count}, interval: {args.interval}s")
        print("-" * 46)
        for index in range(args.count):
            try:
                import urllib.request

                payload = json.dumps({"phone": "01700000000", "otp": "123456",
                                      "seq": index + 1}).encode()
                req = urllib.request.Request(url, data=payload,
                                             headers={"Content-Type": "application/json"},
                                             method="POST")
                urllib.request.urlopen(req, timeout=10).read()
            except Exception as exc:
                print(f"request failed: {type(exc).__name__}: {exc}")
                return 1
            sys.stdout.write("\r" + spinner[index % len(spinner)] +
                             f"  sent {index + 1}/{args.count}")
            sys.stdout.flush()
            time.sleep(args.interval)
        print("\r" + " " * 40 + "\r")
        print(f"✔ সম্পন্ন — mock server-এ {len(mock_server.RECEIVED)}টি request পড়েছে")
        print(f"  পরীক্ষা: curl http://127.0.0.1:{port}/stats")
        return 0
    finally:
        mock_server.stop(server)


def cmd_send(args) -> int:
    allowlist = load_allowlist(args.allow_file)
    try:
        result = send_test_message(
            provider=args.provider,
            target=args.to,
            message=args.message,
            api_key=args.api_key,
            allowlist=allowlist,
            live=args.live,
            count=args.count,
            interval=args.interval,
        )
    except SendBlocked as exc:
        print(f"বন্ধ করা হলো: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 1


def cmd_selftest(args) -> int:
    checks = []

    ok = bd_ops.normalize("01712345678") == "+8801712345678"
    checks.append(("normalize() ঠিক আছে", ok))

    ok = bd_ops.normalize("+8801712345678") == "+8801712345678"
    checks.append(("E.164 ইনপুট ঠিক আছে", ok))

    ok = bd_ops.is_valid_bd_mobile("01712345678")
    checks.append(("ভ্যালিড নম্বর শনাক্ত হচ্ছে", ok))

    ok = not bd_ops.is_valid_bd_mobile("12345")
    checks.append(("অবৈধ নম্বর বাদ পড়ছে", ok))

    ok = bd_ops.operator_for("01712345678") == "Grameenphone"
    checks.append(("operator শনাক্ত হচ্ছে", ok))

    ok = bd_ops.operator_for("01612345678") == "Robi"
    checks.append(("Robi শনাক্ত হচ্ছে", ok))

    server, port = mock_server.start()
    try:
        import urllib.request

        req = urllib.request.Request(f"http://127.0.0.1:{port}/otp/send",
                                     data=json.dumps({"phone": "01700000000"}).encode(),
                                     headers={"Content-Type": "application/json"},
                                     method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            payload = json.loads(resp.read().decode())
        checks.append(("mock server ঠিক আছে", payload.get("status") == "sent"))
    except Exception:
        checks.append(("mock server ঠিক আছে", False))
    finally:
        mock_server.stop(server)

    allowed = load_allowlist(ALLOW_FILE)
    checks.append(("allow-list ফাইল পড়া যায়", isinstance(allowed, set)))
    checks.append(("নিজের নম্বর ছাড়া পাঠানো বন্ধ", not is_allowed("01700000000", set())))

    print(f"self-test: {APP_NAME}")
    print("-" * 46)
    failed = 0
    for name, good in checks:
        print(f"[{'PASS' if good else 'FAIL'}] {name}")
        failed += 0 if good else 1
    print("-" * 46)
    if failed:
        print(f"{failed}টি চেক ব্যর্থ")
        return 1
    print("সব চেক পাস")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=APP_NAME,
                                     description="Bangladesh SMS testing toolkit")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {VERSION}")
    sub = parser.add_subparsers(dest="command")

    p_check = sub.add_parser("check", help="নম্বর যাচাই ও operator দেখুন")
    p_check.add_argument("number")
    p_check.add_argument("--json", action="store_true")

    sub.add_parser("lookup", help="operator prefix টেবিল")

    p_mock = sub.add_parser("mock-flood", help="লোকাল mock server-এ flood (নিরাপদ)")
    p_mock.add_argument("--count", type=int, default=20)
    p_mock.add_argument("--interval", type=float, default=0.2)
    p_mock.add_argument("--port", type=int, default=0, help="0 মানে random port")

    p_send = sub.add_parser("send", help="নিজের নম্বরে test বার্তা পাঠান")
    p_send.add_argument("--to", required=True)
    p_send.add_argument("--message", default="bd-sms-lab test message")
    p_send.add_argument("--provider", default="fast2sms")
    p_send.add_argument("--api-key", default="")
    p_send.add_argument("--allow-file", default=ALLOW_FILE)
    p_send.add_argument("--count", type=int, default=1)
    p_send.add_argument("--interval", type=float, default=MIN_INTERVAL_SECONDS)
    p_send.add_argument("--live", action="store_true",
                        help="ছাড়া শুধু dry-run হবে")

    sub.add_parser("selftest", help="দ্রুত চেক")

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    command = args.command or "check"

    if command == "check":
        return cmd_check(args)
    if command == "lookup":
        return cmd_lookup(args)
    if command == "mock-flood":
        return cmd_mock_flood(args)
    if command == "send":
        return cmd_send(args)
    if command == "selftest":
        return cmd_selftest(args)
    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
