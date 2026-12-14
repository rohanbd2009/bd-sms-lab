#!/usr/bin/env bash
# bd-sms-lab চালানোর সহজ স্ক্রিপ্ট — Termux ও Linux দুটোতেই চলে।
#
#   ./run.sh check 01712345678
#   ./run.sh lookup
#   ./run.sh mock-flood --count 20
#   ./run.sh selftest
set -euo pipefail
cd "$(dirname "$0")"

PY=""
if command -v python >/dev/null 2>&1; then
  PY="python"
elif command -v python3 >/dev/null 2>&1; then
  PY="python3"
else
  echo "Python পাওয়া যায়নি। Termux-এ চালান: pkg install python" >&2
  exit 1
fi

exec "$PY" main.py "$@"
