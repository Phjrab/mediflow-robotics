#!/bin/bash
set -euo pipefail
work=$(cd -- "$(dirname -- "$0")" && pwd)
cd "$work"
export PYTHONPATH="$HOME/so101_vla/live:$HOME/so101_vla/live/deps:$HOME/so101_vla/sim:$HOME/so101_vla/analysis:$HOME/so101_vla/tools"
export LD_LIBRARY_PATH="$HOME/smolvla-cusparselt-W9m8A2/libcusparse_lt-linux-aarch64-0.6.3.2-archive/lib"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONUNBUFFERED=1
svc=lelab-jetson-py310.service
if systemctl --user is-active --quiet "$svc"; then
    python3 - <<'PY'
import json,urllib.request
for name in ('recording','teleoperation','inference'):
    with urllib.request.urlopen('http://127.0.0.1:8022/'+name+'-status',timeout=4) as r:
        assert json.load(r).get(name+'_active') is False, name+' busy'
PY
    trap 'systemctl --user start lelab-jetson-py310.service' EXIT
    systemctl --user stop "$svc"
fi
"$HOME/venvs/smolvla-py310/bin/python" -B test_nine.py
