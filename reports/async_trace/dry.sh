#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
work="$PWD"
exec 8>"${XDG_RUNTIME_DIR:-/tmp}/so101-vla-live.lock"
flock -n 8 || { echo 'runtime busy'; exit 1; }
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 PYTHONUNBUFFERED=1
export LD_LIBRARY_PATH="$HOME/smolvla-cusparselt-W9m8A2/libcusparse_lt-linux-aarch64-0.6.3.2-archive/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
python3 -B test.py B blue --check --command-shape lowpass --async-log
stage=$(ls -dt "$work"/session-*/B_blue/live | head -1)
export SO101_CONFIG="$stage/config.yaml" MEDIFLOW_ASYNC_TRACE=1 MEDIFLOW_ARM_SHAPE=lowpass
export PYTHONPATH="$stage:$stage/deps:$HOME/so101_vla/sim:$HOME/so101_vla/analysis:$HOME/so101_vla/tools"
svc=lelab-jetson-py310.service
if systemctl --user is-active --quiet "$svc"; then
 python3 - <<'PY'
import json,urllib.request
for name in ('teleoperation','inference','recording'):
    with urllib.request.urlopen('http://127.0.0.1:8022/'+name+'-status',timeout=3) as r:
        assert json.load(r).get(name+'_active') is False, name+' busy'
PY
 trap 'systemctl --user start lelab-jetson-py310.service' EXIT
 systemctl --user stop "$svc"
fi
"$HOME/venvs/smolvla-py310/bin/python" -B "$work/dry.py"
