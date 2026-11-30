from pathlib import Path
import json,subprocess,os,sys
h=Path.home();d=Path(__file__).parent;orig=h/'mediflow-motion-review-nekhXslU'
old=max(orig.glob('session-*/B_blue/live'),key=lambda x:x.stat().st_mtime)
stage=max(d.glob('session-*/B_blue/live'),key=lambda x:x.stat().st_mtime)
py=h/'venvs/smolvla-py310/bin/python'
env=dict(os.environ,SO101_CONFIG=str(stage/'config.yaml'),MEDIFLOW_ARM_SHAPE='lowpass',MEDIFLOW_ASYNC_TRACE='1',PYTHONPATH=os.pathsep.join(map(str,[stage,stage/'deps',h/'so101_vla/sim',h/'so101_vla/analysis',h/'so101_vla/tools'])))
def call(args,path,venv,where):
    with (d/path).open('w') as f: proc=subprocess.run([str(py),'-B',*args],env=venv,cwd=where,stdout=f,stderr=subprocess.STDOUT)
    if proc.returncode:
        raise RuntimeError(path+' '+(d/path).read_text(errors='replace')[-1600:])
    return (d/path).read_text(errors='replace')
fixture=call([str(d/'test_async_trace.py')],'fixture.log',env,d)
fixture+=call([str(d/'packet_parity.py')],'parity.log',env,stage)
suites={}
for flag in ('0','1'):
    v=dict(env,MEDIFLOW_ASYNC_TRACE=flag,MEDIFLOW_ARM_SHAPE='off')
    suites[flag]=call(['-m','unittest','stream_live.StreamingTests','test_communication_retry'],'regression_'+flag+'.log',v,stage).split('Ran ')[-1][-130:]
hashes={}
for name,location,flag in [('original',old,'0'),('disabled',stage,'0'),('enabled',stage,'1')]:
    v=dict(env,MEDIFLOW_TEST_STAGE=str(location),MEDIFLOW_ASYNC_TRACE=flag)
    hashes[name]=call([str(d/'compare.py')],'wire_'+name+'.log',v,location).splitlines()[-1]
assert len(set(hashes.values()))==1 and hashes['original'].startswith('WIRE_HASH')
result=dict(fixture=fixture,regression=suites,lowpass_virtual_goals=hashes)
(d/'regression.json').write_text(json.dumps(result,indent=2))
print(result)
