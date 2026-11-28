import hashlib
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HOME = Path.home()
BASE = HOME / 'so101_vla'
LIVE = BASE / 'live'
MOTION = HOME / 'mediflow-motion-review-nekhXslU'
PY = HOME / 'venvs/smolvla-py310/bin/python'
CASES = json.loads((ROOT / 'cases.json').read_text())
SOURCE = BASE / 'runs/20261127_165254/grasp_1/event.json'
# Local settings stay on the operator's computer.
site_file = ROOT / 'site.local.json'
site = json.loads(site_file.read_text()) if site_file.exists() else {}
HOST = site.get('jetson_address', '127.0.0.1')
CLIENT = site.get('operator_address', '127.0.0.1')
PORT = 8769

def model(case):
    return HOME/'smolvla_model/pretrained_model' if case == 'A_blue' else ROOT/'models'/case

def digest(file):
    h = hashlib.sha256()
    with file.open('rb') as stream:
        for block in iter(lambda: stream.read(4 << 20), b''):
            h.update(block)
    return h.hexdigest()

def verify(case):
    if case=='A_blue':
        expected=json.loads((LIVE/'config.yaml').read_bytes())['model_sha256']
    else:
        report=(ROOT/'STATUS.md').read_text(encoding='utf-8-sig')
        match=re.search(r'^- '+re.escape(case)+r' · .*?SHA-256 `([a-f0-9]{64})`',report,re.MULTILINE)
        expected=match.group(1) if match else None
    if expected!=CASES[case]['sha']: raise ValueError('학습 STATUS 또는 운영 설정의 SHA와 불일치')
    weight = model(case)/'model.safetensors'
    if digest(weight) != CASES[case]['sha']:
        raise ValueError(f'{case} SHA-256 불일치')
    return weight.stat().st_mtime_ns

def stage(job, case):
    folder = job/'stage'
    live = folder/'live'
    live.mkdir(parents=True)
    for key in ('runs','sim','tools','analysis'):
        (folder/key).symlink_to(BASE/key)
    for file in LIVE.iterdir():
        if file.name not in ('entry.py','stream_live.py','command_shape.py','config.yaml','__pycache__'):
            (live/file.name).symlink_to(file)
    for name in ('stream_live.py','command_shape.py'):
        (live/name).symlink_to(MOTION/name)
    (live/'entry.py').symlink_to(ROOT/'worker.py')
    cfg = json.loads((LIVE/'config.yaml').read_bytes())
    cfg.update(checkpoint=str(model(case)), model_sha256=CASES[case]['sha'],task=CASES[case]['task'])
    (live/'config.yaml').write_text(json.dumps(cfg))
    return live

def environment(live, case, job):
    dirs = [live,live/'deps',BASE/'sim',BASE/'analysis',BASE/'tools',ROOT]
    return dict(os.environ, PYTHONPATH=os.pathsep.join(map(str,dirs)), SO101_CONFIG=str(live/'config.yaml'),
                MEDIFLOW_CASE=case, MEDIFLOW_JOB=str(job), MEDIFLOW_ARM_SHAPE='lowpass',
                SO101_RUN_RECEIPT=str(job), HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',
                LD_LIBRARY_PATH=str(HOME/'smolvla-cusparselt-W9m8A2/libcusparse_lt-linux-aarch64-0.6.3.2-archive/lib')+':'+os.environ.get('LD_LIBRARY_PATH',''))
