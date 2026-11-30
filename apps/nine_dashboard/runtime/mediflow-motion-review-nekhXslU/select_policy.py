"""Select the candidate in this process, then delegate to the installed legacy entry."""
import json
import os
from pathlib import Path
import runpy
import sys
import time

LIVE = Path.home() / 'so101_vla/live'
SHA = '6d7162b9151ef90e84c4edd9f18acd0ff1bed9ebde79e3f1e5f8f4d8959ffe00'
COLORS = ('blue', 'green', 'red')
FLAGS = ['--mode', 'legacy', '--live', '--execute', '--operator-present', '--speed', '0.4', '--duration', '180']

def flags_for_task(task):
    flags = FLAGS.copy()
    if task == 'Put medicine bottle C into the red basket':
        flags[flags.index('--speed') + 1] = '0.16'
    return flags


def capture_write_timings(policy_type, records):
    attach = policy_type.attach

    def queued(serial):
        try:
            return serial.out_waiting
        except Exception:
            return None

    def attach_with_timing(policy, port):
        result = attach(policy, port)
        send = policy.original_write
        serial = getattr(port, 'ser', None)

        def timed(packet):
            if len(packet) < 7 or packet[4] not in (0x03, 0x04, 0x83):
                return send(packet)
            before = queued(serial)
            start = time.monotonic_ns()
            count = error = None
            try:
                count = send(packet)
                return count
            except BaseException as exc:
                error = type(exc).__name__
                raise
            finally:
                end = time.monotonic_ns()
                after = queued(serial)
                records.append((start, end, before, after, packet[4], packet[5],
                                len(packet), count, error))

        policy.original_write = timed
        return result

    policy_type.attach = attach_with_timing

def configure():
    from config_runtime import load
    import direct_live
    import observation_contract
    import stream_policy
    c = load()
    baseline = json.loads((LIVE / 'config.yaml').read_bytes())
    for key in ('checkpoint','model_sha256','task'):
        baseline[key] = c[key]
    if baseline != c or c['model_sha256'] != SHA:
        raise RuntimeError('운영 안전 설정 또는 모델 식별값 불일치')
    tasks = {f'Put medicine bottle {m} into the {color} basket' for m in 'ABC' for color in COLORS}
    task = c['task']
    if task not in tasks:
        raise ValueError('9조합 외 지시')
    os.chdir(Path(c['checkpoint']).expanduser())
    direct_live.TASK = task
    medicine = task.split()[3]
    observation_contract.api.COLOR_TASKS = {k:f'Put medicine bottle {medicine} into the {k} basket' for k in COLORS}
    previous = stream_policy.StreamingTransport.call
    def checked(self, command, payload=None):
        if command == 'predict' and payload['task'] != [task]:
            raise RuntimeError('선택한 지시와 모델 입력이 다릅니다')
        return previous(self, command, payload)
    stream_policy.StreamingTransport.call = checked
    return task

def main():
    check = sys.argv[1:] == ['--check-selection']
    if not check and (not sys.stdin.isatty() or os.environ.get('SO101_IN_TMUX') != '1'):
        raise ValueError('입회 터미널과 지정 실행 인자가 필요합니다')
    task = configure()
    flags = flags_for_task(task)
    speed = float(flags[flags.index('--speed') + 1])
    if not check and sys.argv[1:] != flags:
        raise ValueError('CLI flags do not match selected task')
    if check:
        import direct_live
        import observation_contract
        if task != direct_live.TASK or task not in observation_contract.api.COLOR_TASKS.values():
            raise ValueError('정책 지시 연결 오류')
        print(task, SHA[:12], f"speed={speed:g}")
        return 0
    print('실물 시험 · '+task+' · '+SHA[:12],flush=True)
    receipt = Path(os.environ['SO101_RUN_RECEIPT'])
    selection = dict(task=task,model_sha256=SHA,mode='legacy',speed=speed,duration=180)
    selection['command_shape']=os.environ.get('MEDIFLOW_ARM_SHAPE','off')
    (receipt/'selection.json').write_text(json.dumps(selection,indent=2))
    from communication_retry import CommunicationPolicy
    samples = []
    capture_write_timings(CommunicationPolicy, samples)
    entry = runpy.run_path(str(LIVE/'entry.py'),run_name='mediflow_installed_entry')
    try:
        return entry['main']()
    finally:
        if (receipt/'run_path').exists():
            run = Path((receipt/'run_path').read_text().strip()).resolve()
            if run.parent == (LIVE.parent/'runs').resolve():
                (run/'selection.json').write_text(json.dumps(selection,indent=2))
                try:
                    (run/'serial_write_timing.json').write_text(json.dumps({
                        'fields': ['before_monotonic_ns','after_monotonic_ns','tx_pending_before_bytes',
                                   'tx_pending_after_bytes','instruction','address','packet_bytes',
                                   'returned_bytes','exception_type'],
                        'samples': samples,
                    }))
                except OSError as exc:
                    print(f'송신 진단 로그 저장 실패: {exc}', file=sys.stderr)

if __name__ == '__main__':
    sys.exit(main())
