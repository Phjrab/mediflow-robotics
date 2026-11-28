"""Read-only checks. Invoked only on an explicit live selection."""
import fcntl
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from common import BASE, HOME, LIVE, PY
sys.path[:0] = [str(LIVE),str(LIVE/'deps'),str(BASE/'tools')]
from device_preflight import inspect
from servo_ping_readonly import scan

def check_feedback(s, names):
    if s['cycles'] != 100:
        raise ValueError(f"읽기 {s['cycles']}/100회 완료")
    for axis, counts in s['communication']['by_joint'].items():
        if any(counts.values()):
            raise ValueError(f'읽기 통신 오류 · {axis} {counts}')
    if set(s['torque']) != set(names):
        raise ValueError('6축 토크 응답 목록 불일치')
    on = [axis for axis in names if s['torque'][axis] != 0]
    if on:
        raise ValueError(f"100회 읽기 통과 · 팔로워 토크 OFF 필요 ({len(on)}/6축) · {', '.join(on)}")

def main(folder):
    c = json.loads((LIVE/'config.yaml').read_bytes())
    if subprocess.run(['sudo','-n','-v']).returncode:
        raise ValueError('Jetson에서 bash ~/mediflow-dashboard-20261128/serve.sh operator 로 입회 터미널을 인증하세요')
    devices = inspect()
    if devices.get('astra')!='active': raise ValueError('천장 수직 카메라 Astra 영상 서비스 비활성')
    for role, value in devices['devices'].items():
        if not value['exists'] or not value['owners_ok']:
            raise ValueError(f'장치 점유 또는 식별 오류 {role} {value}')
    leader = Path('/dev/serial/by-id')/('usb-1a86_USB_Single_Serial_'+c['leader_serial']+'-if00')
    if not leader.exists() or not Path(c['port']).exists() or leader.resolve()==Path(c['port']).resolve():
        raise ValueError('리더·팔로워 시리얼 불일치')
    leader_owner=subprocess.run(['sudo','-n','fuser',str(leader)],capture_output=True,text=True,timeout=8)
    if leader_owner.returncode!=1 or leader_owner.stdout.strip() or leader_owner.stderr.strip():
        raise ValueError('리더 포트 점유 또는 확인 실패 '+(leader_owner.stdout+leader_owner.stderr).strip()[:300])
    camera = Path(c['cameras']['ceiling_vertical']['path']).resolve().name
    if c['cameras']['ceiling_vertical']['expected_loopback_name'].lower() not in (Path('/sys/class/video4linux')/camera/'name').read_text().lower():
        raise ValueError('천장 수직 카메라 장치 이름 불일치')
    with (Path(os.environ.get('XDG_RUNTIME_DIR','/tmp'))/'so101-vla-live.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        ping = scan()
        if not ping['all_normal']:
            raise ValueError('PING 확인 실패 '+str(ping['normal_ids']))
    # The approved READ100 script independently acquires the same controller lock.
    check = HOME/'mediflow-b-blue-readcheck-0zAuxHoe'
    r = subprocess.run(['bash',check/'run.sh'],capture_output=True,text=True,timeout=100,stdin=subprocess.DEVNULL)
    if r.returncode: raise ValueError((r.stdout+r.stderr)[-1000:])
    out = Path(next(line.split(': ',1)[1] for line in r.stdout.splitlines() if line.startswith('결과 폴더: ')))/'read'
    spec = importlib.util.spec_from_file_location('home_read',check/'home_read.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    s = json.loads((out/'summary.json').read_bytes())
    check_feedback(s, c['joint_names'])
    if not mod.assess(out): raise ValueError('홈 범위·6축 토크 OFF 확인 필요')
    temps = s['temperatures']
    if set(temps)!=set(c['joint_names']) or any(not 0 < v < c['temperature']['wait_at_c'] for v in temps.values()):
        raise ValueError('시작 온도 검사 '+str(temps))
    print(json.dumps(dict(scope='실물 읽기',ping=ping['normal_ids'],home=True,temperatures=temps,torque=s['torque'],ticks=s['last_positions_raw'],devices=devices['devices'],leader=str(leader),follower=c['port']),ensure_ascii=False))
if __name__=='__main__':
    try:
        main(Path(sys.argv[1]))
    except ValueError as exc:
        sys.exit(str(exc))
