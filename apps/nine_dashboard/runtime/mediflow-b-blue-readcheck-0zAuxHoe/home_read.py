import json,sys,subprocess
from pathlib import Path
from zoneinfo import ZoneInfo
from datetime import datetime
here=Path(__file__).resolve().parent
sys.path.insert(0,str(Path.home()/'so101_vla/live'))
from start_position_rules import HomeConvergence

def assess(folder):
    summary=json.loads((folder/'summary.json').read_text())
    if summary['status']!='READ100_PASS' or summary['motor_register_writes']!=0 or not summary['port_closed']:
        raise SystemExit('읽기 검사 실패')
    window=HomeConvergence()
    feedback_time=None
    for line in (folder/'wire.jsonl').read_text().splitlines():
        r=json.loads(line)
        if 'monotonic_s' in r and 'unix' in r:
            feedback_time=r['monotonic_s']
            epoch=r['unix']
        if r.get('event')=='bulk_readonly_cycle':
            state=window.observe(r['positions_raw'],feedback_time)
    print(datetime.fromtimestamp(epoch,ZoneInfo('Asia/Seoul')).isoformat(timespec='seconds'))
    print('torque',summary['torque'])
    for j,v in state['joints'].items():
        print(j, v['present_ticks'], 'target', v['target_ticks'], 'range', v['home_range_ticks'], 'delta_to_target',-v['residual_ticks'], 'OK' if v['converged'] else 'ADJUST')
    ok=state['ready'] and all(v==0 for v in summary['torque'].values())
    print('HOME_READ_PASS' if ok else 'HOME_READ_HOLD')
    return ok

if __name__=='__main__':
    run=subprocess.run(['bash',str(here/'run.sh')],stdout=subprocess.PIPE,text=True)
    print(run.stdout,end='')
    if run.returncode: sys.exit(run.returncode)
    folders=[Path(s.split(': ',1)[1]) for s in run.stdout.splitlines() if s.startswith('결과 폴더: ')]
    if len(folders)!=1 or folders[0].parent!=here: raise SystemExit('검사 결과 경로 확인 실패')
    sys.exit(0 if assess(folders[0]/'read') else 1)
