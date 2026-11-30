"""Interactive operator launcher. With no arguments, test B then C in three colors."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
from select_policy import COLORS, FLAGS, LIVE, SHA

HERE = Path(__file__).resolve().parent
TESTED = Path.home()/'mediflow-nine-dryrun-NnR0GgbR'
PY = Path.home()/'venvs/smolvla-py310/bin/python'
LABELS = dict(blue='파랑',green='초록',red='빨강')

def verify_files():
    expected = json.loads((TESTED/'checkpoint_hashes.json').read_bytes())
    if expected['model.safetensors'] != SHA:
        raise ValueError('체크포인트 식별값 불일치')
    for name, want in expected.items():
        h = hashlib.sha256()
        with (TESTED/'pretrained_model'/name).open('rb') as stream:
            for chunk in iter(lambda:stream.read(4*1024*1024),b''):
                h.update(chunk)
        if h.hexdigest()!=want:
            raise ValueError('모델 파일 해시 불일치 '+name)

def setup(root, medicine, color):
    case = medicine+'_'+color
    dried = json.loads((TESTED/'verified.json').read_bytes())
    task = f'Put medicine bottle {medicine} into the {color} basket'
    if dried['model_sha256'] != SHA or not any(r['case']==case and r['confirmed_task']==task and r['protocol_ok'] and r['chunk_wait_s']==0 and r['motor_writes']==0 for r in dried['results']):
        raise ValueError('해당 조합의 dry-run 통과 기록 없음')
    cfg = json.loads((LIVE/'config.yaml').read_bytes())
    cfg.update(checkpoint=str(TESTED/'pretrained_model'),task=task,model_sha256=SHA)
    if cfg != json.loads((TESTED/(case+'.json')).read_bytes()):
        raise ValueError('dry-run 이후 실행 설정이 변경됨')
    stage=root/case
    live=stage/'live'
    live.mkdir(parents=True)
    for k in ('runs','sim','tools','analysis'):
        (stage/k).symlink_to(LIVE.parent/k)
    for file in LIVE.iterdir():
        if file.name not in ('entry.py','stream_live.py','loop_timing.py','thermal_diagnostics.py','communication_retry.py','config.yaml','__pycache__'):
            (live/file.name).symlink_to(file)
    for name in ('stream_live.py','command_shape.py','async_trace.py','loop_timing.py','startup_simulation.py','thermal_diagnostics.py','communication_retry.py'):
        (live/name).symlink_to(HERE/name)
    (live/'entry.py').symlink_to(HERE/'select_policy.py')
    (live/'config.yaml').write_text(json.dumps(cfg,indent=2))
    return stage

def complete(receipt):
    try:
        if (receipt/'exit_code').read_text().strip()!='0': return False
        run=Path((receipt/'run_path').read_text().strip()).resolve()
        if run.parent!=(LIVE.parent/'runs').resolve(): return False
        selected=json.loads((run/'selection.json').read_bytes())
        s=json.loads((run/'summary.json').read_bytes())
        return (selected==json.loads((receipt/'selection.json').read_bytes()) and
                s['status']=='RUN_COMPLETE' and s['port_closed'] and
                not any(s.get(k) for k in ('cleanup_errors','cleanup_exception','policy_cleanup_exception')))
    except (OSError,ValueError,KeyError): return False

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('medicine',nargs='?',choices=list('ABC'))
    ap.add_argument('color',nargs='?',choices=COLORS)
    ap.add_argument('--check',action='store_true')
    ap.add_argument('--command-shape', choices=('off','lowpass','slew','boundary'), default='off')
    ap.add_argument('--async-log', action='store_true')
    a=ap.parse_args()
    if bool(a.medicine)!=bool(a.color): ap.error('약통과 바구니를 함께 지정하세요')
    if not a.check and not sys.stdin.isatty(): ap.error('Jetson 입회 터미널에서 실행하세요')
    cases=[(a.medicine,a.color)] if a.medicine else [(m,c) for m in ('ABC' if a.check else 'BC') for c in COLORS]
    verify_files()
    folder=Path(tempfile.mkdtemp(prefix='session-',dir=HERE))
    for i,(m,c) in enumerate(cases,1):
        stage=setup(folder,m,c)
        if a.check:
            live=stage/'live'
            paths=[live,live/'deps',LIVE.parent/'sim',LIVE.parent/'analysis',LIVE.parent/'tools']
            env=dict(os.environ,MEDIFLOW_ASYNC_TRACE=str(int(a.async_log)),MEDIFLOW_ARM_SHAPE=a.command_shape,SO101_CONFIG=str(live/'config.yaml'),PYTHONPATH=os.pathsep.join(map(str,paths)))
            subprocess.run([PY,'-B',live/'entry.py','--check-selection'],env=env,check=True)
            continue
        answer=input(f'[{i}/{len(cases)}] 약통 {m} → {LABELS[c]}. 세 약통을 놓고 손을 뺀 뒤 Enter로 시작 (q 종료): ').strip()
        if answer: return 0
        receipt=stage/'receipt'
        receipt.mkdir()
        command=shlex.join(['env','MEDIFLOW_ASYNC_TRACE='+str(int(a.async_log)),'MEDIFLOW_ARM_SHAPE='+a.command_shape,'SO101_IN_TMUX=1','SO101_RUN_RECEIPT='+str(receipt),'bash',str(stage/'live/run.sh'),*FLAGS])
        rc=subprocess.run(['tmux','new-session','-s',folder.name+'-'+m+'-'+c,'-c',str(stage),command]).returncode
        subprocess.run([PY,'-B',LIVE/'run_exit_report.py',receipt])
        if rc or not complete(receipt):
            print('시퀀스 중단. 해당 회차의 종료·HOLD 상태를 확인하세요.')
            return 1
    return 0

if __name__=='__main__':
    try: sys.exit(main())
    except (KeyboardInterrupt,EOFError): sys.exit(130)

