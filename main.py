#!/usr/bin/env python3
"""
bd-sms-lab — Bangladesh SMS testing toolkit (Termux-friendly, stdlib only).

    python main.py                # ইন্টারঅ্যাক্টিভ মোড — সরাসরি চালু হয়
    python main.py check 01712345678
    python main.py lookup
    python main.py simulate --count 50
    python main.py send --to 017... --provider fast2sms --api-key KEY --live
    python main.py selftest
"""

from __future__ import annotations

import argparse
import json
import os
import sys

import bd_ops
import mock_server
import simulator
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
# main.py-এর পাশে থাকলে এই ফাইলটি সরাসরি চালানো হবে (python main.py লিখলেই)।
LOCAL_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "payload.py")

# টুলকিটের নিজস্ব মডিউল — এগুলো কখনোই "পেলোড" হিসেবে চলানো হবে না।
TOOLKIT_MODULES = {"main.py", "bd_ops.py", "providers.py",
                   "simulator.py", "mock_server.py", "setup.py"}


def find_local_script(root: str = None):
    """
    প্রজেক্ট ফোল্ডারে থাকা টুলকিট-বহির্ভূত .py ফাইল খুঁজে বের করে।

    ফেরত দেয় (নির্বাচিত_পাথ, সব_ক্যান্ডিডেট)। নির্বাচিত_পাথ None হলে কোনো
    ফাইল নেই অথবা একাধিক ফাইল আছে (তখন ব্যবহারকারীকে বেছে নিতে হবে)।
    """
    root = root or os.path.dirname(os.path.abspath(__file__))
    payload = os.path.join(root, "payload.py")
    if os.path.isfile(payload):
        return payload, [payload]
    candidates = []
    try:
        names = sorted(os.listdir(root))
    except OSError:
        names = []
    for name in names:
        if not name.endswith(".py") or name in TOOLKIT_MODULES:
            continue
        if name.startswith("_") or name.startswith("setup"):
            continue
        path = os.path.join(root, name)
        if os.path.isfile(path):
            candidates.append(path)
    if len(candidates) == 1:
        return candidates[0], candidates
    return None, candidates

BANNER = r"""
 ____  ____  _____  __  __    ____    _  _____ _____
|  _ \|  _ \| ____| \ \/ /   / ___|  | |_   _| ____|
| |_) | |_) |  _|    \  /    \___ \  |   | | |  _|
|  _ <|  _ <| |___   /  \     ___) | |   | | | |___
|_| \_|\_| \_|____| /_/\\_\____/  |_|   |_| |_____|
             B D   S M S   L A B   ·   v""" + VERSION + """
"""


_EOF_SEEN = False


def safe_input(prompt: str, default: str) -> str:
    """ইনপুট নেওয়া; EOF হলে ডিফল্ট ফেরত দেয় (নন-ইন্টারঅ্যাক্টিভ সেশনেও চলে)।"""
    global _EOF_SEEN
    try:
        value = input(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        print()
        _EOF_SEEN = True
        return default
    return value or default


def cmd_interactive(args) -> int:
    """python main.py — কোনো আর্গুমেন্ট ছাড়াই চালু হয়।"""
    print(BANNER)
    print("  Bangladesh SMS testing toolkit · local simulation mode")
    print("  " + "-" * 52)
    print("  ⚠  এটি সম্পূর্ণ লোকাল সিমুলেশন — সব request যায় 127.0.0.1-এ চলা")
    print("      mock server-এ। কোনো বাস্তব নম্বরে কিছুই পাঠানো হয় না।")
    print()
    target = safe_input("  target number (simulation) [01700000000]: ",
                        simulator.SIM_TARGET)
    digits = "".join(ch for ch in target if ch.isdigit())
    if digits.startswith("880") and len(digits) == 13:
        digits = digits[3:]
    target = digits[-10:] if len(digits) >= 10 else simulator.SIM_TARGET
    amount = safe_input("  spam amount [50]: ", "20" if _EOF_SEEN else "50")
    interval = safe_input("  interval seconds [0.3]: ", "0.2" if _EOF_SEEN else "0.3")
    workers = safe_input("  parallel workers [5]: ", "5")
    print()
    try:
        count = max(1, min(int(amount), 5000))
        gap = max(0.0, float(interval))
        concurrency = max(1, min(int(workers), 16))
    except ValueError:
        count, gap, concurrency = 50, 0.3, 5
    return cmd_simulate(argparse.Namespace(count=count, interval=gap,
                                            concurrency=concurrency, target=target))


def cmd_simulate(args) -> int:
    count = getattr(args, "count", 50)
    interval = getattr(args, "interval", 0.3)
    concurrency = getattr(args, "concurrency", 5)
    target = getattr(args, "target", simulator.SIM_TARGET)
    summary = simulator.run_flood(count=count, interval=interval,
                                  concurrency=concurrency, target=target,
                                  show_panel=True)
    allow = load_allowlist(ALLOW_FILE)
    if is_allowed(target, allow):
        print(f"  নোট: {target} আপনার allow-list-এ আছে — সত্যিকারের বার্তা পাঠাতে")
        print(f"        ./run.sh send --to {target} --message \"hi\" "
              f"--provider fast2sms --api-key YOUR_KEY --live")
        print()
    return 0 if summary["sent"] >= 0 else 1


def cmd_run(args) -> int:
    """নিজের লোকাল .py স্ক্রিপ্ট চালায় (repo-তে কোড ছাড়া, ফোন/কম্পিউটারে থাকা ফাইল)।"""
    path = getattr(args, "file", "")
    if not path:
        print("একটি .py ফাইলের পথ দিন, যেমন:  python main.py run my_script.py")
        return 1
    if not os.path.isfile(path):
        print(f"ফাইল পাওয়া যায়নি: {path}")
        return 1
    import runpy

    extra = list(getattr(args, "rest", []) or [])
    sys.argv = [path] + extra
    print(f"==> চালাচ্ছি: {path} {' '.join(extra)}".rstrip())
    print()
    try:
        runpy.run_path(path, run_name="__main__")
    except SystemExit as exc:
        code = exc.code
        return int(code) if isinstance(code, int) else (0 if code is None else 1)
    except KeyboardInterrupt:
        print("\nবন্ধ করা হলো।")
        return 130
    except BrokenPipeError:
        try:
            sys.stdout.close()
        except Exception:
            pass
        return 0
    return 0


def cmd_check(args) -> int:
    number = getattr(args, "number", None)
    if not number:
        print("একটি নম্বর দিন, যেমন:  python main.py check 01712345678")
        return 1
    info = bd_ops.describe(number)
    if getattr(args, "json", False):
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


def cmd_send(args) -> int:
    allowlist = load_allowlist(getattr(args, "allow_file", ALLOW_FILE))
    try:
        result = send_test_message(
            provider=getattr(args, "provider", "fast2sms"),
            target=getattr(args, "to", ""),
            message=getattr(args, "message", "bd-sms-lab test message"),
            api_key=getattr(args, "api_key", ""),
            allowlist=allowlist,
            live=getattr(args, "live", False),
            count=getattr(args, "count", 1),
            interval=getattr(args, "interval", MIN_INTERVAL_SECONDS),
        )
    except SendBlocked as exc:
        print(f"বন্ধ করা হলো: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 1


def cmd_selftest(args) -> int:
    checks = []

    checks.append(("normalize() ঠিক আছে",
                   bd_ops.normalize("01712345678") == "+8801712345678"))
    checks.append(("E.164 ইনপুট ঠিক আছে",
                   bd_ops.normalize("+8801712345678") == "+8801712345678"))
    checks.append(("ভ্যালিড নম্বর শনাক্ত হচ্ছে",
                   bd_ops.is_valid_bd_mobile("01712345678")))
    checks.append(("অবৈধ নম্বর বাদ পড়ছে",
                   not bd_ops.is_valid_bd_mobile("12345")))
    checks.append(("operator শনাক্ত হচ্ছে",
                   bd_ops.operator_for("01712345678") == "Grameenphone"))
    checks.append(("Robi শনাক্ত হচ্ছে",
                   bd_ops.operator_for("01612345678") == "Robi"))
    checks.append(("mock server ঠিক আছে", _mock_ok()))
    checks.append(("allow-list ফাইল পড়া যায়",
                   isinstance(load_allowlist(ALLOW_FILE), set)))
    checks.append(("নিজের নম্বর ছাড়া পাঠানো বন্ধ",
                   not is_allowed("01700000000", set())))
    checks.append(("simulator চলছে", _sim_ok()))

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


def _mock_ok() -> bool:
    import urllib.request

    server, port = mock_server.start()
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}/otp/send",
                                     data=json.dumps({"phone": "01700000000"}).encode(),
                                     headers={"Content-Type": "application/json"},
                                     method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode()).get("status") == "sent"
    except Exception:
        return False
    finally:
        mock_server.stop(server)


def _sim_ok() -> bool:
    try:
        summary = simulator.run_flood(count=3, interval=0.0, concurrency=2,
                                     show_panel=False)
        return summary["sent"] + summary["failed"] >= 3
    except Exception:
        return False


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=APP_NAME,
                                     description="Bangladesh SMS testing toolkit")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {VERSION}")
    sub = parser.add_subparsers(dest="command")

    p_check = sub.add_parser("check", help="নম্বর যাচাই ও operator দেখুন")
    p_check.add_argument("number")
    p_check.add_argument("--json", action="store_true")

    sub.add_parser("lookup", help="operator prefix টেবিল")

    p_sim = sub.add_parser("simulate", help="লোকাল mock OTP flood সিমুলেশন")
    p_sim.add_argument("--count", type=int, default=50)
    p_sim.add_argument("--interval", type=float, default=0.3)
    p_sim.add_argument("--concurrency", type=int, default=5)
    p_sim.add_argument("--target", default=simulator.SIM_TARGET)

    p_send = sub.add_parser("send", help="নিজের নম্বরে test বার্তা পাঠান")
    p_send.add_argument("--to", required=True)
    p_send.add_argument("--message", default="bd-sms-lab test message")
    p_send.add_argument("--provider", default="fast2sms")
    p_send.add_argument("--api-key", default="")
    p_send.add_argument("--allow-file", default=ALLOW_FILE)
    p_send.add_argument("--count", type=int, default=1)
    p_send.add_argument("--interval", type=float, default=MIN_INTERVAL_SECONDS)
    p_send.add_argument("--live", action="store_true", help="ছাড়া শুধু dry-run হবে")

    p_run = sub.add_parser("run", help="নিজের লোকাল .py স্ক্রিপ্ট চালান")
    p_run.add_argument("file", help=".py ফাইলের পথ")
    p_run.add_argument("rest", nargs=argparse.REMAINDER, help="স্ক্রিপ্টে পাঠানো args")

    sub.add_parser("selftest", help="দ্রুত চেক")

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    command = args.command or "interactive"

    if command == "interactive":
        # পাশে কোনো .py ফাইল থাকলে সেটাই সরাসরি চালাও, না থাকলে বিল্ট-ইন সিমুলেশন
        path, candidates = find_local_script()
        if path:
            print(f"লোকাল স্ক্রিপ্ট পাওয়া গেছে: {os.path.basename(path)} — চালাচ্ছি")
            print()
            return cmd_run(argparse.Namespace(file=path, rest=[]))
        if len(candidates) > 1:
            print("একাধিক .py ফাইল পাওয়া গেছে — কোনটা চালাবে বলুন:")
            for candidate in candidates:
                print("    ", os.path.basename(candidate))
            print("    চালাতে:  python main.py run <file>")
            print()
        return cmd_interactive(args)
    if command == "check":
        return cmd_check(args)
    if command == "lookup":
        return cmd_lookup(args)
    if command == "simulate":
        return cmd_simulate(args)
    if command == "send":
        return cmd_send(args)
    if command == "run":
        return cmd_run(args)
    if command == "selftest":
        return cmd_selftest(args)
    # অজানা কমান্ড হলে help না দেখিয়ে সরাসরি ইন্টারঅ্যাক্টিভ মোডে চলে যাও
    return cmd_interactive(args)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nবন্ধ করা হলো।")
        raise SystemExit(130)
    except AttributeError as exc:
        print(f"\nকোনো তথ্য অনুপস্থিত ({exc})। সাহায্য: python main.py --help",
              file=sys.stderr)
        raise SystemExit(1)
