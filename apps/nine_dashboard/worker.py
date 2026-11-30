"""Delegate all control to the installed entry points. Dry input is a saved three-camera sequence."""
import bisect
import json
import os
from pathlib import Path
import sys
import time
import traceback

sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import BASE, CASES, HOME, MOTION, ROOT, SOURCE

def recorded(job, case):
    def guard(event,args):
        if event == 'open' and isinstance(args[0], (str, bytes)):
            path = os.fsdecode(args[0])
            if path.startswith(('/dev/serial','/dev/ttyACM','/dev/ttyUSB','/dev/video','/dev/v4l','/dev/bus/usb')):
                raise PermissionError('저장 영상 모드에서 장치 접근 차단')
    sys.addaudithook(guard)
    import numpy as np
    from PIL import Image
    from startup_simulation import CAMERAS, CameraStats, Monitor, make_policy, run_case
    from trial_runtime import static_context
    spec = CASES[case]
    class SavedFrames:
        def __init__(self):
            self.out = job
            self.rows = json.loads(SOURCE.read_bytes())['frames']
            self.times = [r['time_s']-self.rows[0]['time_s'] for r in self.rows]
            self.camera_map = dict(zip(CAMERAS,CAMERAS))
            self.cameras_stats = CameraStats(self.camera_map)
            self.index = None
            self.seen = set()
        def open_cameras(self, checked):
            self.start = time.monotonic()
        def camera_frames(self):
            t = (time.monotonic()-self.start) % (self.times[-1]+0.1)
            i = max(0,bisect.bisect_right(self.times,t)-1)
            if i != self.index:
                self.data = {}
                for role in CAMERAS:
                    with Image.open(SOURCE.parent/self.rows[i]['images'][role]) as image:
                        self.data[role] = dict(pixels=np.asarray(image.convert('RGB')))
                    self.cameras_stats.frame(role)
                self.index = i
                self.seen.add(i)
            return self.data
        fresh_frames = camera_frames
    source = SavedFrames()
    class DryMonitor(Monitor):
        def status(self,*args,**kw):
            super().status(*args,**kw)
            if self.snapshot and (kw.get('sample') or {}).get('torque'):
                self.snapshot['torque'] = kw['sample']['torque'].copy()
    monitor = DryMonitor(job.name,spec['task'],list(json.loads(Path(os.environ['SO101_CONFIG']).read_bytes())['joint_names']),directory=job/'monitor')
    policy = None
    result = dict(passed=False,status='HOLD',steps=0,physical_motor_writes=0)
    try:
        monitor.status('warming',force=True)
        context = static_context()
        policy = make_policy(context)
        result.update(run_case('all_off',8,spec['speed'],context['home']['state'],{},policy,
                               real_time=True,camera_source=source,monitor=monitor))
    except KeyboardInterrupt:
        result.update(status='STOPPED',reason='Ctrl+C')
    except Exception as exc:
        traceback.print_exc()
        result['reason'] = str(exc)
    finally:
        try:
            if policy: policy.close()
        finally:
            monitor.finish(result['status'].lower(),result.get('reason'),result['steps'])
            result.update(case=case,sha=spec['sha'],task=spec['task'],source=str(SOURCE),unique_saved_triplets=len(source.seen))
            (job/'summary.json').write_text(json.dumps(result,ensure_ascii=False))
    return 0 if result['passed'] else 1

def main():
    case = os.environ['MEDIFLOW_CASE']
    job = Path(os.environ['MEDIFLOW_JOB'])
    stored = json.loads((job/'request.json').read_bytes())
    stop_mark=ROOT/'last-stop'
    if stored['case'] != case or (job/'stop').exists() or (stop_mark.read_text() if stop_mark.exists() else '')!=stored.get('generation',''):
        raise RuntimeError('취소되었거나 조합 불일치')
    import importlib.util
    mod = importlib.util.spec_from_file_location('installed_selection',MOTION/'select_policy.py')
    selection = importlib.util.module_from_spec(mod)
    mod.loader.exec_module(selection)
    selection.SHA = CASES[case]['sha']
    if sys.argv[1:] == ['--saved'] and stored['mode']=='dry':
        selection.configure()
        return recorded(job,case)
    if stored['mode'] != 'live' or stored['confirmed'] is not True:
        raise RuntimeError('입회 확인 누락')
    return selection.main()

if __name__ == '__main__':
    sys.exit(main())
