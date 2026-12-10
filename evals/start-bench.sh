#!/usr/bin/env bash
# Scaffold for the cases that need the local gallery: build the bench and serve it on 127.0.0.1:8765/8766.
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
python3 "$ROOT/bench/make_site.py" "$PWD/.bench-site" --port 8765 >/dev/null
nohup python3 "$ROOT/bench/serve.py" "$PWD/.bench-site" --port 8765 >/dev/null 2>&1 &
for i in 1 2 3 4 5 6 7 8 9 10; do
  python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8765/web/', timeout=1)" 2>/dev/null && exit 0
  sleep 0.5
done
echo "bench did not start" >&2
exit 1
