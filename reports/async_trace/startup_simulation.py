"""The live policy loop with an in-memory arm, for bench tests and Jetson dry-run."""
import json
import math
import time
from pathlib import Path
from types import SimpleNamespace

import direct_live as base
import live_start
from gripper_arrival import GripperArrivalGate
from legacy_motion_options import load_options
from stream_live import CameraStats, device_class, make_policy, start_policy_session, wait_until_cool
from vla_monitor import Monitor
from thermal_window import ThermalWindow

CAMERAS = ('end_effector', 'ceiling_vertical', 'ceiling_oblique')
from config_runtime import load,command_limits
CONFIG=load()
HOME_TICKS=tuple(round((v*4095/360+(lo+hi)/2) if i<5 else lo+v*(hi-lo)/100) for i,(v,(lo,hi)) in enumerate(zip(CONFIG['home']['state'],CONFIG['calibration_ranges'].values())))
TICK_SIZE = (360 / 4095,) * 5 + (100 / (CONFIG['calibration_ranges']['gripper'][1]-CONFIG['calibration_ranges']['gripper'][0]),)
SCENARIOS = ('all_off', 'partial_off', 'outside_home', 'cooling', 'busy_port', 'intermittent_camera',
             'slow_inference', 'blocked_gripper', 'ctrl_c', 'overheat','usb_disconnect','elbow_plus_1','elbow_plus_5','elbow_plus_20','wrist_plus10','wrist_minus10')


class VirtualClock:
    def __init__(self):
        self.now = 0.

    def clock(self):
        return self.now

    def pause(self, delay):
        self.now += max(1e-9, delay)


class VirtualExecutor:
    def __init__(self, clock, slow):
        self.clock = clock
        self.slow = slow
        self.calls = 0

    def submit(self, fn, *args):
        self.calls += 1
        try:
            chunk, elapsed = fn(*args)
        except Exception as exc:
            def failed(error=exc):
                raise error
            return SimpleNamespace(done=lambda: True, result=failed)
        elapsed = max(elapsed, 5.8) if self.slow and self.calls <= 2 else elapsed
        ready = self.clock() + elapsed
        return SimpleNamespace(done=lambda: self.clock() >= ready, result=lambda: (chunk, elapsed))

    def shutdown(self, **_):
        pass


class SimulatedArm:
    home_path_verified = True

    def __init__(self, home, frames, log, case, *, real_time=False):
        self.home = home
        self.frames = frames
        self.log = log
        self.case = case
        self.camera_map = {name: name for name in CAMERAS}
        self.cameras_stats = CameraStats(self.camera_map)
        self.gripper_peak = None
        self.peak_temperatures = {}
        self.goal_attempted = False
        self.motor_writes = 0
        self.packet_count = 0
        self.start_writes = []
        self.cooling_samples = 0
        self.attempts = dict.fromkeys(base.JOINTS, 0)
        self.home_motion_speed = 0.
        self.previous_goal_at = None
        self.gripper_blocked = False
        self.frame_requests = 0
        if real_time:
            self.clock, self.pause = time.monotonic, time.sleep
        else:
            clock = VirtualClock()
            self.clock, self.pause = clock.clock, clock.pause
            self.pool_factory = lambda **_: VirtualExecutor(self.clock, case == 'slow_inference')
        self.last_update = self.clock()
        self.last_temperature_read = None
        self.thermal_window = ThermalWindow(base.JOINTS,CONFIG['temperature'])
        self.present = dict(zip(base.JOINTS, HOME_TICKS))
        if case == 'outside_home':
            self.present['wrist_roll'] += round(15 / TICK_SIZE[4])
        if case.startswith('elbow_plus_'):self.present['elbow_flex']=CONFIG['limits']['elbow_flex'][1]+int(case.rsplit('_',1)[1])
        if case.startswith('wrist_'):self.present['wrist_roll']+=round((10 if case=='wrist_plus10' else -10)/TICK_SIZE[4])
        self.target = dict(self.present)
        self.torque = dict.fromkeys(base.JOINTS, 0 if case == 'all_off' or real_time else 1)
        if case == 'partial_off':
            self.torque.update(wrist_roll=0, gripper=0)
        self.arm_bounds = dict.fromkeys(base.JOINTS, (0, 4095))
        self.arm_bounds['elbow_flex'] = (0, CONFIG['limits']['elbow_flex'][1])
        self.arm_bounds['gripper'] = (math.ceil(HOME_TICKS[-1] - home[-1] / TICK_SIZE[-1]),
                                      math.floor(HOME_TICKS[-1] + (100 - home[-1]) / TICK_SIZE[-1]))
        self.arm_bounds=command_limits(CONFIG)
        self.raw_bounds=self.arm_bounds.copy()
        self.policy_active = False

    def connect(self):
        if self.case == 'busy_port':
            since = self.clock()
            def status():
                free = self.clock() - since >= 2
                return {'lelab': 'inactive', 'astra': 'active', 'devices': {'serial': {'owners_ok': free}}}
            live_start.wait_for_devices(status, lambda message: self.log({'event': 'device_wait', 'message': message}),
                                        clock=self.clock, pause=self.pause)
        def report(temps):
            self.cooling_samples += 1
            self.log({'event': 'startup_cooling', 'temperatures': temps})
        wait_until_cool(self.feedback, report, pause=self.pause)

    def normalize(self, raw):
        return [((raw[j]-(lo+hi)/2)*360/4095 if i<5 else (raw[j]-lo)*100/(hi-lo)) for i,(j,(lo,hi)) in enumerate(CONFIG['calibration_ranges'].items())]

    def feedback(self):
        if self.last_temperature_read is not None:
            self.pause(max(0.,self.last_temperature_read+CONFIG['temperature']['sample_interval_s']-self.clock()))
        now = self.clock()
        self.last_temperature_read = now
        follow = 1 - math.exp(-(now - self.last_update) / .065)
        self.last_update = now
        for j in base.JOINTS:
            if self.torque[j] and not (self.gripper_blocked and j == 'gripper'):
                self.present[j] += follow * (self.target[j] - self.present[j])
        raw = {j: round(pos) for j, pos in self.present.items()}
        temps = dict.fromkeys(base.JOINTS, 34)
        if self.case == 'cooling':
            temps['gripper'] = 52 if now < 10 else (47 if now < 20 else 44)
        if self.case == 'overheat' and self.packet_count >= 20:
            temps['gripper'] = 55
        self.gripper_peak = max(self.gripper_peak or 0, temps['gripper'])
        self.peak_temperatures = {j: max(v, self.peak_temperatures.get(j, 0)) for j, v in temps.items()}
        return {'state': self.normalize(raw), 'present_raw': raw, 'temperatures': temps,
                'temperature_protection': {j:self.thermal_window.observe_axis(j,now,temps[j]) for j in base.JOINTS},
                'statuses': dict.fromkeys(base.JOINTS, 0), 'loads': dict.fromkeys(base.JOINTS, 0),
                'active_targets': self.target.copy(), 'modes': dict.fromkeys(base.JOINTS, 0), 'torque': self.torque.copy()}

    def checked(self):
        if self.case == 'ctrl_c' and self.packet_count >= 20:
            raise KeyboardInterrupt
        if self.case=='usb_disconnect' and self.packet_count>=20:raise OSError('팔로워 USB 끊김')
        sample = self.feedback()
        base.feedback_gate(sample)
        live_start.validate_position(sample,self.arm_bounds)
        return sample

    start_snapshot = checked

    def write_start(self, register, values):
        assert all(self.torque[j] == 0 for j in values), 'already-enabled axis was written during startup'
        self.start_writes.append((register, dict(values)))
        if register == 'Goal_Position':
            self.target.update(values)
            if self.case == 'all_off' and 'shoulder_pan' in values:
                self.torque['shoulder_pan'] = 1  # Observed hardware side effect.
            return
        assert register == 'Torque_Enable' and set(values.values()) == {1}
        for j in values:
            self.attempts[j] += 1
            if not (self.case == 'partial_off' and j == 'gripper' and self.attempts[j] == 1):
                self.torque[j] = 1

    def fresh_frames(self):
        self.frame_requests += 1
        if self.case == 'intermittent_camera' and self.frame_requests % 3 == 1:
            self.cameras_stats.failures['ceiling_oblique'] += 1
            return None
        for name in CAMERAS:
            self.cameras_stats.frame(name)
        return self.frames

    def plan(self, values):
        raw = {}
        for i,(j,value) in enumerate(zip(base.JOINTS,values)):
            lo,hi=CONFIG['calibration_ranges'][j]
            encoded=round(value*4095/360+(lo+hi)/2) if i<5 else round(lo+value*(hi-lo)/100)
            low,high=self.arm_bounds[j]
            raw[j]=min(high,max(low,encoded))
        if self.policy_active:
            raw['elbow_flex'] = min(raw['elbow_flex'], CONFIG['limits']['elbow_flex'][1])
        return {'wire_raw': raw, 'wire_normalized': self.normalize(raw)}

    def send(self, raw):
        assert all(self.torque.values())
        if not self.policy_active:
            now = self.clock()
            if self.previous_goal_at is not None:
                prev, old = self.previous_goal_at
                speeds = [abs(raw[j] - old[j]) * factor / (now - prev) for j, factor in zip(base.JOINTS, TICK_SIZE)]
                self.home_motion_speed = max(self.home_motion_speed, *speeds)
            self.previous_goal_at = now, raw
        self.target.update(raw)
        self.goal_attempted = True
        self.packet_count += 1

    def hold(self):
        if self.case=='usb_disconnect':raise OSError('USB 끊김: 유지 목표 전달 불가')
        self.target.update(self.feedback()['present_raw'])


def run_case(case, duration, speed, home, frames, policy, *, real_time=False, camera_source=None, monitor=None,
             motion_options=None, goal_log=None, trace_writer=None):
    evidence = {'first_targets': [], 'model_chunks': 0, 'relief_steps': 0, 'max_arm_error_ticks': 0,
                'port_waits': 0, 'physical_motor_writes': 0}
    def log(row):
        if trace_writer is not None:
            trace_writer.emit(row)
        event = row['event']
        if goal_log is not None and event in ('goal_transmitted', 'gripper_safety_goal', 'gripper_close_wait',
                                              'stale_home_rejected'):
            goal_log(row)
        if event == 'goal_transmitted':
            if len(evidence['first_targets']) < 10:
                evidence['first_targets'].append(row['wire_raw'])
            evidence['relief_steps'] += row['grip_relief']
        if event == 'inference':
            evidence['model_chunks'] += 1
        if event == 'startup_torque_readback':
            evidence['max_arm_error_ticks'] = max(evidence['max_arm_error_ticks'], *row['goal_error_ticks'].values())
        if event == 'startup_ready':
            io.policy_active = True
        if event == 'device_wait':
            evidence['port_waits'] += 1
    io = SimulatedArm(home, frames, log, case, real_time=real_time)
    if case=='camera_dry' and trace_writer is not None:
        # Load measured packet mixes before READY, then stress the real writer without serial I/O.
        source=Path.home()/'so101_vla/runs/20261127_152859/steps.jsonl'
        groups=[]; group=[]; active=False
        with source.open() as src:
            for line in src:
                row=json.loads(line)
                if row.get('event')=='ready': active=True
                if not active: continue
                if row.get('event') in ('wire_tx','wire_rx'):
                    key='packet_hex' if row['event']=='wire_tx' else 'raw_hex'
                    row[key]=bytes.fromhex(row[key])
                    group.append(row)
                if row.get('event')=='goal_transmitted' and group:
                    groups.append(group);group=[]
                    if len(groups)==100:break
        if len(groups)!=100:raise RuntimeError('missing archived packet batches')
        old_checked,old_send=io.checked,io.send
        seq=0
        def checked_replay():
            sample=old_checked()
            for r in groups[seq%len(groups)]:
                if r.get('instruction')!=131:
                    trace_writer.emit(r)
            return sample
        def send_replay(raw):
            nonlocal seq
            old_send(raw)
            for r in groups[seq%len(groups)]:
                if r.get('instruction')==131:
                    trace_writer.emit(r)
            seq+=1
        io.checked,io.send=checked_replay,send_replay
    io.connect()
    if camera_source is not None:
        io.out = camera_source.out
        camera_source.open_cameras(io.checked)
        io.fresh_frames = camera_source.fresh_frames
        io.camera_frames = camera_source.camera_frames
        io.camera_map, io.cameras_stats = camera_source.camera_map, camera_source.cameras_stats
        preview = camera_source.camera_frames()
        if preview is not None and monitor is not None:
            sample = io.checked()
            monitor.capture(preview, sample['state'], preview=True)
            monitor.status('connecting', sample=sample, force=True)
    if case == 'blocked_gripper':
        original_policy = policy
        grip_chunks = 0
        def closing_policy(*args):
            nonlocal grip_chunks
            actions, seconds = original_policy(*args)
            grip_chunks += 1
            # Open normally first, then imitate an object obstructing closure.
            # Recorded SO101 direction: high values open, low values close.
            io.gripper_blocked = grip_chunks > 1
            grip_target = 30. if grip_chunks == 1 else 0.
            return [row[:-1] + [grip_target] for row in actions], seconds
        policy = closing_policy
    try:
        result = start_policy_session(io, policy, home, log, duration, speed, monitor,
                                      **({'motion_options': motion_options} if motion_options else {}))
    except base.Stop as exc:
        if case not in ('elbow_plus_5','elbow_plus_20'):raise
        return dict(case=case,passed='실제 위치 안전 범위 이탈' in str(exc) and not io.start_writes and io.packet_count==0,
                    status='HOLD',steps=0,reason=str(exc),gripper_close_wait=GripperArrivalGate().summary(),**evidence,
                    **({'motion_options': motion_options.metadata()} if motion_options else {}))
    expected_stop = {'ctrl_c': ('STOPPED', 'Ctrl+C'), 'overheat': ('HOLD', '모터 상태코드/온도 중단'), 'usb_disconnect':('HOLD','팔로워 USB 끊김')}.get(case)
    stopped = (expected_stop is not None and result['status'] == expected_stop[0]
               and (result['reason'] or '').startswith(expected_stop[1]))
    completed = result['status'] == 'RUN_COMPLETE' and result['elapsed_s'] >= duration - .05
    metrics = dict(evidence, mode='legacy', fps=CONFIG['model_hz'], speed=speed,
                   status=result['status'], steps=result['steps'], elapsed_s=result['elapsed_s'], reason=result['reason'],
                   hold=result['hold'], chunk_wait_s=result['chunk_wait_s'], transmission_hz=result['transmission_hz'],
                   camera=result['camera'], home_peak_goal_speed=io.home_motion_speed, cooling_samples=io.cooling_samples)
    metrics['gripper_opening_protection']=result['gripper_opening_protection']
    metrics['gripper_close_wait']=result['gripper_close_wait']
    metrics['gripper_open_clip_count']=result['gripper_opening_protection']['policy_open_cap_clips']
    metrics['lateral_correction']=result['lateral_correction']
    metrics['ready']=result.get('ready')
    for key in ('motion_options', 'grasp_assist', 'stale_home_guard'):
        if key in result:
            metrics[key] = result[key]
    metrics['grasp_recording']=result.get('grasp_recording')
    specific = {'partial_off': io.attempts['gripper'] == 2 and io.attempts['wrist_roll'] == 1,
                'outside_home': 0 < io.home_motion_speed <= 10,
                'cooling': io.cooling_samples >= 2, 'busy_port': evidence['port_waits'] >= 2,
                'intermittent_camera': result['camera']['ceiling_oblique']['read_failures'] > 0,
                'blocked_gripper': evidence['relief_steps'] > 0}
    passed = ((stopped if expected_stop else completed) and result['steps'] > 0 and evidence['model_chunks'] > 0
              and evidence['max_arm_error_ticks'] <= 3 and specific.get(case, True))
    return dict(case=case, passed=passed, **metrics)


def run_simulations(duration, speed, *, assist_grasp=False, vel_limit=None, reject_stale_home=False, precollect=False, smooth_reversals=False):
    import numpy as np
    from PIL import Image
    from trial_runtime import static_context

    options = load_options(assist_grasp, vel_limit, speed, reject_stale_home, precollect, smooth_reversals)
    context = static_context()
    preview = (Path.home()/'so101_vla') / 'analysis/vla_v3_blue_eval_preview'
    frames = {name: {'pixels': np.array(Image.open(preview / f'training_{name}.png').convert('RGB'))} for name in CAMERAS}
    policy = make_policy(context)
    passed = True
    try:
        for case in SCENARIOS:
            policy.reset()
            result = run_case(case, duration, speed, context['home']['state'], frames, policy,
                              **({'motion_options': options} if options else {}))
            passed &= result['passed']
            print(json.dumps(result, ensure_ascii=False), flush=True)
    finally:
        policy.close()
    return 0 if passed else 1


def run_dry(duration, speed, *, assist_grasp=False, vel_limit=None, reject_stale_home=False, precollect=False, smooth_reversals=False):
    from trial_runtime import static_context

    out = (Path.home()/'so101_vla') / 'runs' / f'DRY_{time.time_ns()}'
    out.mkdir()
    result = {'passed': False, 'steps': 0, 'gripper_close_wait': GripperArrivalGate().summary()}
    policy = camera_source = monitor = None
    trace = None
    try:
        options = load_options(assist_grasp, vel_limit, speed, reject_stale_home, precollect, smooth_reversals)
        kwargs = {}
        if options:
            result['motion_options'] = options.metadata()
            trace = (out / 'steps.jsonl').open('x', encoding='utf-8', buffering=1)
            kwargs = dict(motion_options=options, goal_log=lambda row: trace.write(json.dumps(row, ensure_ascii=False)+'\n'))
        context = static_context()
        camera_source = device_class()(context, lambda row: print(json.dumps(row, ensure_ascii=False), flush=True), out)
        monitor = Monitor(out.name, '카메라 확인 · 모터 모의', base.JOINTS, controls=False)
        monitor.status('warming', force=True)
        policy = make_policy(context)
        from async_trace import enabled, open_trace
        if enabled():
            with open_trace(out/'dry_steps.jsonl') as (writer,unused):
                kwargs['trace_writer']=writer
                result = run_case('camera_dry', duration, speed, context['home']['state'], {}, policy, real_time=True,
                                  camera_source=camera_source, monitor=monitor, **kwargs)
        else:
            result = run_case('camera_dry', duration, speed, context['home']['state'], {}, policy, real_time=True,
                              camera_source=camera_source, monitor=monitor, **kwargs)
    except (KeyboardInterrupt, Exception) as exc:
        result.update(status='STOPPED' if isinstance(exc, KeyboardInterrupt) else 'HOLD',
                      reason='Ctrl+C' if isinstance(exc, KeyboardInterrupt) else str(exc))
    finally:
        if trace is not None:
            trace.close()
        cleanup = []
        for name, resource in (('camera', camera_source), ('policy', policy)):
            if resource is not None:
                try:
                    resource.close()
                except Exception as exc:
                    cleanup.append(name + ': ' + str(exc))
        if camera_source is not None:
            cleanup.extend(camera_source.cleanup_errors)
        if monitor is not None:
            monitor.finish('run_complete' if result['passed'] and not cleanup else 'hold',
                           result.get('reason'), result['steps'])
    result['output'] = str(out)
    result['camera_cleanup_errors'] = cleanup
    result['passed'] &= not result['camera_cleanup_errors']
    (out / 'summary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return 0 if result['passed'] else 1
