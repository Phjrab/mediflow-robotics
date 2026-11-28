#!/usr/bin/env bash
set -euo pipefail
here=$(cd -- "$(dirname -- "$0")" && pwd)
cd "$HOME/so101_vla"
[[ $(git rev-parse HEAD) == 39464292b11fec62f67cc0f4d8067599be9d3c13 ]] || { echo '배포 버전 확인 필요'; exit 1; }
git diff --quiet HEAD -- live tools/bulk_transport_readonly.py
exec 8>"${XDG_RUNTIME_DIR:-/tmp}/so101-vla-live.lock"
flock -n 8 || { echo '다른 실행 중'; exit 1; }
sudo -v
export PYTHONPATH="$PWD/live:$PWD/live/deps:$PWD/tools:$PWD/sim:$PWD/analysis"
export LD_LIBRARY_PATH="$HOME/smolvla-cusparselt-W9m8A2/libcusparse_lt-linux-aarch64-0.6.3.2-archive/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
py="$HOME/venvs/smolvla-py310/bin/python"
"$py" -B - <<'PY'
from urllib.request import urlopen
import json
for mode in ('teleoperation','recording','inference'):
    try:
        endpoint=urlopen('http://127.0.0.1:8022/'+mode+'-status',timeout=3)
    except OSError as exc:
        if isinstance(getattr(exc,'reason',None), ConnectionRefusedError): break
        raise
    with endpoint as f:
        if json.load(f).get(mode+'_active') is not False:
            raise SystemExit('LeLab busy: '+mode)
PY
out=$(mktemp -d "$here/check-XXXXXXXX")
echo "결과 폴더: $out"
code=0
"$py" -B "$HOME/mediflow-read100-VK9o0dV5/read100.py" --layout split --order id5_last --duration 10 --out "$out/read" > "$out/run.log" 2>&1 || code=$?
if [[ -f "$out/read/summary.json" ]]; then
    jq -c '{status,cycles,motor_register_writes,port_closed,error,axis_errors:.communication.by_joint,max_cycle_ms:(if .max_work_s then .max_work_s*1000 else null end)}' "$out/read/summary.json"
else
    tail -n 6 "$out/run.log"
fi
exit "$code"
