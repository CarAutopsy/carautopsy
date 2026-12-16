#!/usr/bin/env bash
# Owner-local demonstration on Linux (for example the Hyper-V Ubuntu VM). Same behaviour as shadow_demo.ps1.
# Usage: scripts/shadow_demo.sh start /path/to/chronos-pin | verify | finance | stop
# Loopback only (127.0.0.1). Shadow data, unverified. Nothing is published or imported.
set -euo pipefail
repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
pin="edab39be54e2eb6d3b26ae64fddb82d298b1e362"
pidfile="$repo/.shadow/demo.pid"; gw="${GATEWAY_PORT:-8800}"; web="${WEB_PORT:-3199}"
action="${1:-start}"
case "$action" in
  start)
    chronos="${2:?pass the path of a clean checkout of CHRONOS commit $pin}"
    [ "$(git -C "$chronos" rev-parse HEAD)" = "$pin" ] || { echo "CHRONOS checkout is not at the pin $pin" >&2; exit 1; }
    [ -z "$(git -C "$chronos" status --porcelain)" ] || { echo "CHRONOS checkout is not clean" >&2; exit 1; }
    python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' || { echo "Python 3.11 or newer is required" >&2; exit 1; }
    [ "$(node -p 'process.versions.node.split(".")[0]')" = "22" ] || { echo "Node.js 22 is required" >&2; exit 1; }
    [ -d "$repo/apps/web/node_modules" ] || { echo "Run once: cd apps/web && npm ci" >&2; exit 1; }
    for port in "$gw" "$web"; do if (exec 3<>"/dev/tcp/127.0.0.1/$port") 2>/dev/null; then echo "Port $port is already in use" >&2; exit 1; fi; done
    mkdir -p "$repo/.shadow"
    cd "$repo"
    nohup setsid python3 scripts/shadow_up.py --chronos-root "$chronos" --web --gateway-port "$gw" --web-port "$web" > .shadow/demo.log 2> .shadow/demo.err.log < /dev/null &
    echo $! > .shadow/demo.pid   # setsid makes this process the leader of its own group: launcher, engine and website
    echo "Starting (the first start builds the site, about 1-2 minutes)."
    for _ in $(seq 1 120); do sleep 3; curl -fs -m3 "http://127.0.0.1:$web/" > /dev/null && break; done
    python3 "$repo/scripts/shadow_verify.py" --gateway "http://127.0.0.1:$gw" --web "http://127.0.0.1:$web" || { echo "Verification failed: do not use this demo." >&2; exit 1; }
    echo "Open http://127.0.0.1:$web/ (from Windows: ssh -L $web:127.0.0.1:$web <user>@<vm>). Stop with: scripts/shadow_demo.sh stop" ;;
  verify) python3 "$repo/scripts/shadow_verify.py" --gateway "http://127.0.0.1:$gw" --web "http://127.0.0.1:$web" ;;
  finance) python3 "$repo/scripts/shadow_finance_matrix.py" --gateway "http://127.0.0.1:$gw" ;;
  stop)
    [ -f "$pidfile" ] || { echo "No demo recorded as started by this script."; exit 0; }
    pid="$(cat "$pidfile")"
    pgid="$(ps -o pgid= -p "$pid" | tr -d ' ' || true)"
    [ -n "$pgid" ] && kill -- "-$pgid" 2>/dev/null || true   # the process group this script started: launcher, engine and website
    rm -f "$pidfile"; echo "Stopped." ;;
  *) echo "usage: $0 start <chronos-pin> | verify | finance | stop" >&2; exit 2 ;;
esac
