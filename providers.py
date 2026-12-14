#!/usr/bin/env python3
"""
providers — নিজের নম্বরে test SMS পাঠানোর জন্য (নিজের provider API key ব্যবহার করে)।

গুরুত্বপূর্ণ নিরাপত্তা-বাধা (hard-coded, বন্ধ করা যায় না):
  * default হলো dry-run — বাস্তবে কিছুই পাঠানো হয় না, --live দিলে তবেই হয়
  * target নম্বরটি allow-list ফাইলে থাকতে হবে (নিজের নম্বরই যোগ করুন)
  * এক রানে সর্বোচ্চ MAX_MESSAGES_PER_RUN বার্তা
  * দুইটি বার্তার মাঝে অন্তত MIN_INTERVAL_SECONDS বিরতি
  * কোনো তৃতীয় পক্ষের endpoint অপব্যবহার করা হয় না — শুধু আপনার নিজের key-এর provider

এটা শুধুমাত্র নিজের নম্বর/নিজের সিস্টেম যাচাই করার জন্য।
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Optional

MAX_MESSAGES_PER_RUN = 5
MIN_INTERVAL_SECONDS = 2.0
USER_AGENT = "bd-sms-lab/1.0"


class SendBlocked(Exception):
    """নিরাপত্তা-বাধা কারণে পাঠানো বন্ধ হলে।"""


def load_allowlist(path: str) -> set:
    """ফাইলে থাকা নম্বরগুলো normalize করে একটি set-এ।"""
    allowed = set()
    try:
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.split("#", 1)[0].strip()
                if line:
                    allowed.add(line)
    except FileNotFoundError:
        return set()
    return allowed


def is_allowed(number: str, allowlist) -> bool:
    """নম্বরটি allow-list-এ আছে কিনা (normalize করে মিলিয়ে)।"""
    if not allowlist:
        return False
    from bd_ops import normalize

    target = normalize(number)
    if not target:
        return False
    for raw in allowlist:
        if raw == number or raw == target:
            return True
        if normalize(raw) == target:
            return True
    return False


def _post(url: str, data: dict, headers: dict, timeout: float = 20.0) -> dict:
    body = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("User-Agent", USER_AGENT)
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    for key, value in headers.items():
        req.add_header(key, value)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode(errors="replace")
            try:
                return {"ok": True, "status": resp.status, "body": json.loads(raw)}
            except json.JSONDecodeError:
                return {"ok": True, "status": resp.status, "body": raw[:500]}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode(errors="replace")
        return {"ok": False, "status": exc.code, "error": raw[:300]}
    except Exception as exc:  # network hiccups etc.
        return {"ok": False, "status": 0, "error": f"{type(exc).__name__}: {exc}"}


PROVIDERS = {
    "fast2sms": {
        "label": "Fast2SMS",
        "url": "https://www.fast2sms.com/dev/bulkV2",
        "auth": "header:authorization",
        "fields": {
            "route": "v3",
            "sender_id": "Fast2SMS",
            "language": "english",
        },
        "docs": "https://www.fast2sms.com/dev",
    },
    "twilio": {
        "label": "Twilio",
        "url": "https://api.twilio.com/2010-04-01/Accounts/{account}/Messages.json",
        "auth": "basic",
        "fields": {},
        "docs": "https://www.twilio.com/docs/sms",
    },
}


def build_request(provider: str, target: str, message: str, api_key: str) -> tuple:
    """(url, data, headers) তৈরি করে।"""
    spec = PROVIDERS.get(provider)
    if spec is None:
        raise SendBlocked(f"unknown provider '{provider}' (available: {', '.join(PROVIDERS)})")
    if not api_key:
        raise SendBlocked("provider API key দরকার")

    data = dict(spec["fields"])
    data["message"] = message

    if provider == "fast2sms":
        data["numbers"] = target
        return spec["url"], data, {"authorization": api_key}

    if provider == "twilio":
        account, _, token = api_key.partition(":")
        if not token:
            raise SendBlocked("Twilio-এর key 'ACCOUNT_SID:AUTH_TOKEN' ফরম্যাটে দিন")
        url = spec["url"].format(account=account)
        data["To"] = target
        data["From"] = "BD-SMS-LAB"
        import base64

        basic = base64.b64encode(f"{account}:{token}".encode()).decode()
        return url, data, {"Authorization": f"Basic {basic}"}

    raise SendBlocked("unsupported provider")


def send_test_message(
    provider: str,
    target: str,
    message: str,
    api_key: str,
    allowlist,
    live: bool = False,
    count: int = 1,
    interval: float = MIN_INTERVAL_SECONDS,
) -> dict:
    """
    নিজের নম্বরে test বার্তা পাঠায়। সব নিরাপত্তা-বাধা এখানে প্রয়োগ হয়।
    """
    if not is_allowed(target, allowlist):
        raise SendBlocked(
            "টার্গেট নম্বরটি allow-list-এ নেই। নিজের নম্বরটি .allowed_numbers ফাইলে লিখুন।"
        )
    if count > MAX_MESSAGES_PER_RUN:
        raise SendBlocked(f"এক রানে সর্বোচ্চ {MAX_MESSAGES_PER_RUN}টি বার্তা পাঠানো যাবে")
    if interval < MIN_INTERVAL_SECONDS:
        raise SendBlocked(f"দুইটি বার্তার মাঝে অন্তত {MIN_INTERVAL_SECONDS} সেকেন্ড বিরতি দিন")

    url, data, headers = build_request(provider, target, message, api_key)

    if not live:
        return {
            "ok": True,
            "sent": 0,
            "dry_run": True,
            "message": "dry-run: কিছুই পাঠানো হয়নি। বাস্তবে পাঠাতে --live দিন।",
            "would_post_to": url,
            "would_send": data,
        }

    results = []
    for index in range(count):
        if index:
            time.sleep(interval)
        results.append(_post(url, dict(data), headers))
    return {
        "ok": all(r.get("ok") for r in results),
        "sent": len(results),
        "dry_run": False,
        "results": results,
    }
