import json,os,sys
import numpy as np
from pathlib import Path
from PIL import Image
root=Path.home()/'so101_vla'
d=Path(__file__).resolve().parent
stage=next(d.glob('session-*/B_blue/live'))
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
results=[]
for mode in ('off','lowpass','slew','boundary'):
    os.environ['MEDIFLOW_ARM_SHAPE']=mode
    rows=[]
    result=run_case('all_off',60,.4,CONFIG['home']['state'],frames,policy,goal_log=lambda row:rows.append(row.get('command_shape','off')) if row['event']=='goal_transmitted' else None)
    assert rows and set(rows)=={mode}
    results.append(dict(mode=mode,**{k:result.get(k) for k in ('status','passed','steps','physical_motor_writes','chunk_wait_s','model_chunks','reason','speed')}))
    (d/'dry_results.json').write_text(json.dumps(results,indent=2))
print(results)
