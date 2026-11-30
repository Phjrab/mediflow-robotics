import json,os,sys
import numpy as np
from pathlib import Path
from PIL import Image
root=Path.home()/'so101_vla'
d=Path(__file__).resolve().parent
stage=next(d.glob('session-*/B_blue/live'))
if os.environ.get('ORIGINAL')=='1': stage=sorted((Path.home()/'mediflow-B-blue-040-bjoc2l7j').glob('session-*/B_blue/live'))[-1]
sys.path[:0]=list(map(str,[stage,stage/'deps',root/'sim',root/'analysis',root/'tools']))
os.environ['SO101_CONFIG']=str(stage/'config.yaml')
from startup_simulation import run_case,CONFIG,CAMERAS
r=root/'runs/20261127_152859'
actions={}; durations=[]
for line in (r/'steps.jsonl').open():
    row=json.loads(line)
    if row.get('event')=='inference' and not row.get('discarded'):
        for k,v in enumerate(row['incoming_actions']): actions.setdefault(k+row['origin'],v)
        durations.append(row['seconds'])
    if row.get('event')=='goal_transmitted' and row.get('raw_upper_index') is not None:
        actions[row['raw_upper_index']]=row['raw_upper']
frames={name:{'pixels':np.asarray(Image.open(sorted((r/'grasp_1'/name).glob('*.jpg'))[0]).convert('RGB'))} for name in CAMERAS}
def policy(frames,state,origin,delay):
    return [actions[origin+k] for k in range(50)],float(np.median(durations))
import hashlib
mode='off';os.environ['MEDIFLOW_ARM_SHAPE']='off'
digest=hashlib.sha256()
def log(row):
    if row['event']=='goal_transmitted':
        digest.update(json.dumps(row['wire_raw'],sort_keys=True).encode())
r=run_case('all_off',60,.4,CONFIG['home']['state'],frames,policy,goal_log=log)
assert r['passed']
print('WIRE_HASH',digest.hexdigest(),r['steps'])
