import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

work=Path(__file__).resolve().parent
model=work/'pretrained_model'
root=Path.home()/'so101_vla'
colors=('red','green','blue')

def single(medicine,color):
    task=f'Put medicine bottle {medicine} into the {color} basket'
    # Entrypoint and original serial-open guard only ever receive --dry-run.
    import direct_live
    import observation_contract
    import entry
    import stream_policy
    direct_live.TASK=task
    observation_contract.api.COLOR_TASKS={c:f'Put medicine bottle {medicine} into the {c} basket' for c in colors}
    original=stream_policy.StreamingTransport.call
    completed=0
    def checked(self,command,payload=None):
        nonlocal completed
        if command=='predict' and payload['task']!=[task]:
            raise RuntimeError('Wrong policy instruction at IPC boundary')
        result=original(self,command,payload)
        if command=='predict':
            completed+=1
        return result
    stream_policy.StreamingTransport.call=checked
    sys.argv=['entry.py','--mode','legacy','--dry-run','--speed','0.5','--duration','60']
    try:
        return entry.main()
    finally:
        print(json.dumps(dict(confirmed_task=task,completed_chunks=completed)),flush=True)

def run_all():
    lock_dir=Path(os.environ.get('XDG_RUNTIME_DIR') or '/tmp')
    lock=(lock_dir/'so101-vla-live.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    expected=json.loads((work/'checkpoint_hashes.json').read_bytes())
    for name,want in expected.items():
        h=hashlib.sha256()
        with (model/name).open('rb') as f:
            for chunk in iter(lambda:f.read(4*1024*1024),b''): h.update(chunk)
        if h.hexdigest()!=want: raise RuntimeError('Checkpoint hash mismatch: '+name)
    config=json.loads((root/'live/config.yaml').read_bytes())
    result=[]
    for medicine in 'ABC':
        for color in colors:
            case=medicine+'_'+color
            path=work/(case+'.json')
            task=f'Put medicine bottle {medicine} into the {color} basket'
            path.write_text(json.dumps(dict(config,checkpoint=str(model),model_sha256=expected['model.safetensors'],task=task)),encoding='utf8')
            log=work/(case+'.log')
            begin=time.time()
            with log.open('w',encoding='utf8') as fp:
                with subprocess.Popen([sys.executable,'-B',__file__,medicine,color],env=dict(os.environ,SO101_CONFIG=str(path)),cwd=model,stdout=fp,stderr=subprocess.STDOUT) as proc:
                    rc=proc.wait()
            data={}
            checked={}
            for line in log.read_text(errors='replace').splitlines():
                if not line.startswith('{'): continue
                try: value=json.loads(line)
                except ValueError: continue
                if 'camera_cleanup_errors' in value: data=value
                if 'confirmed_task' in value: checked=value
            wait=data.get('chunk_wait_s',{}).get('sum')
            ok=(rc==0 and data.get('case')=='camera_dry' and data.get('passed') is True and data.get('status')=='RUN_COMPLETE' and data.get('mode')=='legacy' and data.get('speed')==.5 and data.get('elapsed_s',0)>=59.95 and data.get('physical_motor_writes')==0 and not data.get('camera_cleanup_errors') and checked.get('confirmed_task')==task and checked.get('completed_chunks',0)>0)
            row=dict(case=case,protocol_ok=ok,chunk_wait_s=wait,steps=data.get('steps'),elapsed_s=data.get('elapsed_s'),reason=data.get('reason'),motor_writes=data.get('physical_motor_writes'),output=data.get('output'),wall_s=round(time.time()-begin,2),**checked)
            result.append(row)
            (work/'results.json').write_text(json.dumps(result,indent=2),encoding='utf8')
            print(json.dumps(row),flush=True)
            if not ok:
                raise RuntimeError('Dry-run incomplete: '+case)
if __name__=='__main__':
    if len(sys.argv)==1:
        run_all()
    else:
        ap=argparse.ArgumentParser()
        ap.add_argument('medicine',choices=list('ABC'));ap.add_argument('color',choices=colors)
        a=ap.parse_args();sys.exit(single(a.medicine,a.color))
