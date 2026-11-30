#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
session=mediflow-teleop-video-web
if ! tmux has-session -t "=$session" 2>/dev/null; then
    tmux new-session -d -s "$session" -c "$PWD" 'exec "$HOME/venvs/lelab-jetson-py310/bin/python" -B server.py'
fi
