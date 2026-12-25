#!/bin/sh
# smoke: CLI demo goal end to end + webdemo GET/POST roundtrip on a throwaway port.
# Mock provider only, no network. Exits nonzero on any failure.
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ROOT=$(CDPATH= cd -- "$HERE/.." && pwd)
OUT=$(mktemp -d)
PID=""
cleanup() {
    if [ -n "$PID" ]; then kill "$PID" 2>/dev/null || true; fi
    rm -rf "$OUT"
}
trap cleanup EXIT INT TERM

# 1) CLI demo goal end to end (per-turn JSON lines + summary + formatted summary)
HOME="$OUT" python3 "$ROOT/agent.py" --hinglish organize the garage > "$OUT/cli.out"
grep -q '"streak"' "$OUT/cli.out" || { echo "smoke: cli produced no summary json" >&2; exit 1; }
echo "cli ok"

# 2) webdemo GET (form page) + POST roundtrip on a throwaway port
PORT=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()')
python3 - "$PORT" "$ROOT" >"$OUT/web.log" 2>&1 <<'PY' &
import sys
from http.server import HTTPServer
sys.path.insert(0, sys.argv[2])
from webdemo import Demo
HTTPServer(("127.0.0.1", int(sys.argv[1])), Demo).serve_forever()
PY
PID=$!
UP=""
for i in 1 2 3 4 5 6 7 8; do
    if python3 -c 'import sys,urllib.request; urllib.request.urlopen("http://127.0.0.1:" + sys.argv[1] + "/", timeout=2)' "$PORT" 2>/dev/null; then
        UP=1
        break
    fi
    sleep 0.5
done
if [ -z "$UP" ]; then
    echo "smoke: webdemo server did not come up" >&2
    cat "$OUT/web.log" >&2
    exit 1
fi
python3 - "$PORT" "$OUT" <<'PY'
import json, sys, urllib.request
port, out = sys.argv[1], sys.argv[2]
base = "http://127.0.0.1:" + port
with urllib.request.urlopen(base + "/") as r:
    form = r.read().decode("utf-8")
assert "stop-procrastinating" in form and "/run" in form, "form page missing"
req = urllib.request.Request(
    base + "/run",
    data="goal=revise chapter 4 for the exam".encode("utf-8"),
    method="POST",
)
with urllib.request.urlopen(req) as r:
    run = json.load(r)
s = run["summary"]
assert s["of"] >= 1 and s["steps_done"] >= 1, s
open(out + "/web.out", "w").write(json.dumps(s, sort_keys=True))
print("webdemo ok")
PY
echo "smoke ok"
