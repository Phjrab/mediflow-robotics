import argparse
import contextlib
import fcntl
import json
import os
from pathlib import Path
import secrets
import shlex
import socket
import subprocess
import sys
import time

from common import BASE, CASES, HOME, LIVE, PY, ROOT, SOURCE, environment, model, stage, verify

JOBS=ROOT/'jobs'
SESSION='mediflow-nine-dashboard-run'
CURRENT=ROOT/'current'
TICKET=ROOT/'check.json'
STOP_MARK=ROOT/'last-stop'

def loadfile(path, fallback=None):
    try: return json.loads(path.read_bytes())
    except (OSError, ValueError): return fallback

def save(path, value):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value,ensure_ascii=False))
    tmp.replace(path)

@contextlib.contextmanager
def lock():
    with (ROOT/'dashboard.lock').open('a') as file:
        try: fcntl.flock(file,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise ValueError('다른 요청이 점검 또는 시작 중입니다')
        yield

def tmux_active():
    return subprocess.run(['tmux','has-session','-t','='+SESSION],capture_output=True).returncode==0

def same_process(record):
    try:
        data=(Path('/proc')/str(record['pid'])/'stat').read_text().rsplit(')',1)[1].split()
        return data[19]==record['born'] and data[0]!='Z'
    except (OSError,KeyError): return False

def identity(pid):
    return dict(pid=pid,born=(Path('/proc')/str(pid)/'stat').read_text().rsplit(')',1)[1].split()[19])

def busy():
    j=current()
    if j and not (j/'done.json').exists() and same_process(loadfile(j/'supervisor.json',{})): return True
    return tmux_active()

def current():
    obj=loadfile(CURRENT,{})
    return JOBS/obj['job'] if obj.get('job') else None

def operating_lock():
    path=Path(os.environ.get('XDG_RUNTIME_DIR','/tmp'))/'so101-vla-live.lock'
    stream=path.open('a')
    try: fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:
        stream.close()
        raise ValueError('운영 실행기가 장치를 사용 중입니다')
    return stream

def source_check():
    frames=loadfile(SOURCE,{})['frames']
    roles={'end_effector','ceiling_vertical','ceiling_oblique'}
    if len(frames)<2 or any(set(f['images'])!=roles or not all((SOURCE.parent/n).is_file() for n in f['images'].values()) for f in frames):
        raise ValueError('저장된 세 카메라 프레임 누락')
    return dict(scope='저장 영상 · 모의 팔',frames=len(frames),cameras=3)

def stop_generation():
    try: return STOP_MARK.read_text()
    except FileNotFoundError: return ''

def check(case,mode):
    if case not in CASES or mode not in ('dry','live'): raise ValueError('조합·모드 오류')
    generation=stop_generation()
    with lock():
        if busy(): raise ValueError('실행 중')
        TICKET.unlink(missing_ok=True)
        stamp=verify(case)
        if mode=='dry':
            with operating_lock(): result=source_check()
        else:
            if not recent_dry(case): raise ValueError('해당 체크포인트 저장 영상 검증 필요')
            env=environment(LIVE,case,ROOT)
            env['SO101_CONFIG']=str(LIVE/'config.yaml')
            r=subprocess.run([PY,'-B',ROOT/'preflight.py',ROOT],env=env,stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=150)
            if r.returncode: raise ValueError((r.stdout+r.stderr)[-1100:])
            result=json.loads(r.stdout.splitlines()[-1])
        if stop_generation()!=generation: raise ValueError('점검 중 STOP 요청')
        token=secrets.token_hex(20)
        save(TICKET,dict(case=case,mode=mode,token=token,expires=time.monotonic()+45,stamp=stamp,details=result,generation=generation))
        return dict(token=token,details=result)

def recent_dry(case):
    r=loadfile(ROOT/(case+'.verified.json'),{})
    return r.get('sha')==CASES[case]['sha'] and r.get('passed') is True

def start(case,mode,token,confirmed):
    with lock():
        t=loadfile(TICKET,{})
        if confirmed is not True or not token or t.get('token')!=token or (t.get('case'),t.get('mode'))!=(case,mode) or t['expires']<time.monotonic():
            raise ValueError('배치 확인 또는 새 사전점검 필요')
        if stop_generation()!=t['generation']: raise ValueError('STOP 이후 다시 점검하세요')
        if busy() or model(case).joinpath('model.safetensors').stat().st_mtime_ns!=t['stamp']: raise ValueError('실행 중이거나 체크포인트 변경됨')
        TICKET.unlink()
        j=JOBS/('D'+str(time.time_ns()))
        j.mkdir(parents=True)
        stage(j,case)
        save(j/'request.json',dict(case=case,mode=mode,confirmed=True,started=time.time(),generation=t['generation'],details=t['details']))
        cmd=shlex.join([sys.executable,str(ROOT/'control.py'),'child',str(j)])
        if mode=='live':
            if not sys.stdin.isatty() or not os.environ.get('TMUX'): raise ValueError('Jetson 터미널에서 bash ~/mediflow-dashboard-20261128/serve.sh operator 로 시작하세요')
            proc=subprocess.Popen([sys.executable,str(ROOT/'control.py'),'child',str(j)])
            save(j/'supervisor.json',identity(proc.pid))
        else: subprocess.run(['tmux','new-session','-d','-s',SESSION,'-c',str(ROOT),cmd],check=True)
        save(CURRENT,dict(job=j.name))
        return dict(job=j.name)

def rundir(job,mode):
    if mode=='dry': return job
    try:
        p=Path((job/'run_path').read_text().strip()).resolve()
        if p.parent==(BASE/'runs').resolve(): return p
    except OSError: pass

def child(job):
    import signal
    # The shell/worker receives terminal SIGINT. The supervisor must wait for its receipt and cleanup.
    signal.signal(signal.SIGINT,lambda *_: None)
    req=loadfile(job/'request.json');case=req['case'];mode=req['mode']; live=job/'stage/live'
    args=([PY,'-B',ROOT/'worker.py','--saved'] if mode=='dry' else
          ['bash',live/'run.sh','--mode','legacy','--live','--execute','--operator-present','--speed',str(CASES[case]['speed']),'--duration','180'])
    env=environment(live,case,job)
    env.update(SO101_IN_TMUX='1',PYTHONUNBUFFERED='1')
    save(job/'command.json',dict(argv=list(map(str,args)),task=CASES[case]['task'],speed=CASES[case]['speed'],
                                 model_sha256=CASES[case]['sha'],config=env['SO101_CONFIG'],command_shape=env['MEDIFLOW_ARM_SHAPE']))
    rc=1
    dry_lock=None
    with (job/'log').open('a',buffering=1) as f:
        try:
            if mode=='dry': dry_lock=operating_lock()
            if (job/'stop').exists(): raise ValueError('시작 전 정지')
            if mode=='live' and subprocess.run(['sudo','-n','-v']).returncode:
                raise ValueError('실행 터미널에서 sudo 인증 필요 (장치 접근 전 중단)')
            p=subprocess.Popen(args,env=env,stdout=f,stderr=subprocess.STDOUT)
            save(job/'process.json',identity(p.pid))
            rc=p.wait()
        except Exception as e: print(str(e),file=f)
        finally:
            run=rundir(job,mode)
            s=loadfile(run/'summary.json',{}) if run else {}
            if mode=='dry' and rc==0 and s.get('passed') and s.get('physical_motor_writes')==0 and s.get('model_chunks',0)>0 and s.get('unique_saved_triplets',0)>1 and s.get('sha')==CASES[case]['sha']:
                save(ROOT/(case+'.verified.json'),dict(sha=s['sha'],passed=True,job=job.name))
            if dry_lock: dry_lock.close()
            save(job/'done.json',dict(exit=rc,ended=time.time()))
    return rc

def stop():
    marker=STOP_MARK.with_name('stop-'+secrets.token_hex(8))
    marker.write_text(marker.name)
    marker.replace(STOP_MARK)
    j=current()
    if not j or not busy(): return dict(message='실행 없음')
    (j/'stop').touch()
    req=loadfile(j/'request.json',{})
    run=rundir(j,req['mode'])
    directory=j/'monitor' if req['mode']=='dry' else HOME/'.cache/so101-vla-monitor'
    snapshot=loadfile(directory/'status.json',{})
    if run and snapshot.get('run')==run.name and snapshot.get('step',0)>0:
        try:
            with socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM) as s: s.sendto(('hold:'+run.name).encode(),str(directory/'control.sock'))
            return dict(message='정상 HOLD 요청 전달')
        except OSError: pass
    if req['mode']=='live':
        import signal
        info=loadfile(j/'process.json',{})
        if same_process(info) and not (run and (run/'summary.json').exists()):
            pid=info['pid']
            childfile=Path(f'/proc/{pid}/task/{pid}/children')
            children=childfile.read_text().split() if childfile.exists() else []
            leaf=None
            for childpid in children:
                try: argv=(Path('/proc')/childpid/'cmdline').read_bytes().split(b'\x00')
                except OSError: continue
                if os.fsencode(str(j/'stage/live/entry.py')) in argv: leaf=int(childpid)
            os.kill(leaf or pid,signal.SIGINT)
        return dict(message='입회 실행기에 정지 요청')
    subprocess.run(['tmux','send-keys','-t','='+SESSION+':','C-c'],check=True)
    return dict(message='실행기 Ctrl+C 전달')

def tail(path,count):
    try:
        with path.open('rb') as f:
            f.seek(0,2);f.seek(max(0,f.tell()-count));return f.read().decode(errors='replace').splitlines()
    except OSError: return []

def status(images=False,job=None):
    j=job or current()
    if not j: return {'busy':False}
    req=loadfile(j/'request.json',{});mode=req['mode'];run=rundir(j,mode)
    d=j/'monitor' if mode=='dry' else HOME/'.cache/so101-vla-monitor'
    snap=loadfile(d/'status.json',{})
    if not run or snap.get('run')!=run.name: snap={}
    if images:
        obs=loadfile(d/'observation.json',{})
        return obs if run and obs.get('run')==run.name else {}
    done=loadfile(j/'done.json',{});summary=loadfile(run/'summary.json',{}) if run else {}
    logs=tail(j/'log',6000)
    torque=snap.get('torque')
    if mode=='live' and run:
        for line in reversed(tail(run/'steps.jsonl',65000)):
            try: feedback=json.loads(line).get('feedback',{})
            except ValueError: continue
            if feedback.get('torque'): torque=feedback['torque'];break
    reason=summary.get('reason') or snap.get('reason')
    state=summary.get('status')
    if done.get('exit',0)!=0 and not reason:
        reason=logs[-1][:500] if logs else '실행기 종료 코드 '+str(done['exit'])
        state=state if state not in (None,'RUN_COMPLETE') else 'ERROR'
    return dict(job=j.name,case=req['case'],mode=mode,busy=(current()==j and busy()),done=done,
                elapsed=round(done.get('ended',time.time())-req['started'],1),monitor=snap,torque=torque,
                status=state,passed=summary.get('passed'),reason=reason,
                hold=(summary.get('hold') or {}).get('status'),torque_end=summary.get('torque_off'),
                steps=summary.get('steps',snap.get('step')),grasps=(summary.get('grasp_recording') or {}).get('event_count'),
                log=[l[:300] for l in logs[-5:]],run=str(run) if run else None)

if __name__=='__main__':
    if sys.argv[1:2]==['child']: sys.exit(child(Path(sys.argv[2])))
    parser=argparse.ArgumentParser()
    parser.add_argument('medicine',choices=['A','B','C'])
    parser.add_argument('color',choices=['red','green','blue'])
    parser.add_argument('--live',action='store_true')
    a=parser.parse_args(); c=a.medicine+'_'+a.color; m='live' if a.live else 'dry'
    if a.live and not os.environ.get('TMUX'):
        command='sudo -v && exec '+shlex.join([sys.executable,'-B',str(ROOT/'control.py'),a.medicine,a.color,'--live'])
        sys.exit(subprocess.run(['tmux','new-session','-s','mediflow-operator-'+secrets.token_hex(3),command]).returncode)
    v=check(c,m)
    print(c,m,CASES[c]['speed'],CASES[c]['sha'],v['details'])
    if a.live and input('약통 배치 완료·손 뺌 · 실행하려면 LIVE 입력: ')!='LIVE': sys.exit(2)
    receipt=start(c,m,v['token'],True)
    print(receipt,flush=True)
    job=JOBS/receipt['job']
    try:
        while not (job/'done.json').exists() and current()==job and busy(): time.sleep(.5)
    except KeyboardInterrupt:
        if current()==job and not (job/'done.json').exists(): print(stop())
        while not (job/'done.json').exists() and current()==job and busy(): time.sleep(.3)
    print(json.dumps(status(job=job),ensure_ascii=False))
    sys.exit(loadfile(job/'done.json',{}).get('exit',1))
