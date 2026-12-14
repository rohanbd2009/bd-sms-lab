#!/usr/bin/env python3
"""
bd_ops — Bangladesh mobile number helpers.

Normalise, validate and identify Bangladeshi mobile numbers. Pure stdlib,
no network access, no third-party dependency.
"""

from __future__ import annotations

from typing import Optional

# Operator prefix table. Since the 2018 re-allocation a few 3-digit codes are
# shared between operators, so those entries list every plausible holder.
PREFIX_TABLE: dict[str, str] = {
    "010": "Banglalink",
    "011": "Airtel",
    "012": "Teletalk",
    "013": "Grameenphone",
    "014": "Airtel / Banglalink",
    "015": "Robi / Teletalk / Symphony",
    "016": "Robi",
    "017": "Grameenphone",
    "018": "Grameenphone",
    "019": "Robi / Banglalink",
}

SHARED = ("/",)


def normalize(raw: str) -> Optional[str]:
    """'01712345678' / '+8801712345678' -> '+8801712345678'. Invalid হলে None।"""
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    digits = "".join(ch for ch in text if ch.isdigit())
    if not digits:
        return None
    if digits.startswith("880"):
        digits = digits[3:]
    if digits.startswith("0"):
        digits = digits[1:]
    if len(digits) != 10 or not digits.startswith("1"):
        return None
    return "+880" + digits


def operator_prefix(e164: str) -> Optional[str]:
    """'+8801712345678' -> '017'"""
    if not e164 or not e164.startswith("+880"):
        return None
    return e164[3:6]


def operator_for(number: str) -> Optional[str]:
    n = normalize(number)
    if not n:
        return None
    return PREFIX_TABLE.get(operator_prefix(n))


def is_valid_bd_mobile(number: str) -> bool:
    return operator_for(number) is not None


def has_shared_prefix(number: str) -> bool:
    op = operator_for(number)
    return bool(op) and any(ch in op for ch in SHARED)


def to_national(e164: str) -> str:
    """'+8801712345678' -> '01712345678'"""
    return e164[3:] if e164.startswith("+880") else e164


def describe(number: str) -> dict:
    """একটি নম্বরের সম্পূর্ণ বিবরণ একটি dict-এ।"""
    raw = str(number)
    n = normalize(raw)
    if not n:
        return {
            "input": raw,
            "valid": False,
            "reason": "১১-সংখ্যার BD মোবাইল নম্বর হতে হবে (যেমন 01712345678)",
        }
    prefix = operator_prefix(n)
    operator = PREFIX_TABLE.get(prefix)
    return {
        "input": raw,
        "valid": operator is not None,
        "e164": n,
        "national": to_national(n),
        "subscriber": n[6:],
        "prefix": prefix,
        "operator": operator or "unknown prefix",
        "shared_prefix": bool(operator) and any(ch in operator for ch in SHARED),
        "reason": None if operator else f"'{prefix}' কোনো পরিচিত operator prefix নয়",
    }


def operator_table() -> list[tuple[str, str]]:
    return sorted(PREFIX_TABLE.items())
