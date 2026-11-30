#!/usr/bin/env bash
set -euo pipefail
root=$(cd "$(dirname "$0")" && pwd)
session=mediflow-dashboard-web
cd "$root"
case "${1:-start}" in
start)
    if ! tmux has-session -t "=$session" 2>/dev/null; then
        tmux new-session -d -s "$session" -c "$root" 'exec python3 -B server.py'
    fi
    python3 -B -c 'from common import HOST, PORT; print(f"http://{HOST}:{PORT}/")'
    ;;
stop|operator)
    python3 -B -c 'from control import busy; raise SystemExit("실행 중입니다. 화면에서 STOP 후 종료를 확인하세요." if busy() else 0)'
    if tmux has-session -t "=$session" 2>/dev/null; then
        tmux send-keys -t "=$session:" C-c
        for i in {1..40}; do
            if ! tmux has-session -t "=$session" 2>/dev/null; then break; fi
            sleep .1
        done
        if tmux has-session -t "=$session" 2>/dev/null; then echo '서버 종료 대기 중'; exit 1; fi
    fi
    if [[ "$1" == operator ]]; then
        tmux new-session -s "$session" -c "$root" 'sudo -v && exec python3 -B server.py'
    fi
    ;;
*) echo 'serve.sh [start|stop|operator]'; exit 2 ;;
esac
