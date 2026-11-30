import json, os, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace
import async_trace,select_policy

def verify():
    with tempfile.TemporaryDirectory() as folder:
        p=Path(folder)/'steps.jsonl'
        os.environ['MEDIFLOW_ASYNC_TRACE']='1'
        rows=[dict(event='wire_tx',packet_hex='ffff',instruction=131),dict(event='wire_rx',raw_hex='ff00'),
              dict(event='goal_transmitted',wire_raw={'gripper':17})]
        want=json.loads(json.dumps(rows))
        rows[0]['packet_hex']=bytes.fromhex('ffff')
        rows[1]['raw_hex']=bytes.fromhex('ff00')
        with async_trace.open_trace(p) as (writer,_):
            for row in rows: writer.emit(row)
            rows[2]['wire_raw']['gripper']=100
        assert [json.loads(s) for s in p.read_text().splitlines()]==want
        spans=[json.loads(s) for s in p.with_name('enqueue_spans.jsonl').read_text().splitlines()]
        assert len(spans)==3 and all(b>=a for a,b,_ in spans)
    for enabled in (False,True):
        os.environ['MEDIFLOW_ASYNC_TRACE']=str(int(enabled))
        called=[]; tx_calls=[]
        class Serial:
            is_open=True
            @property
            def out_waiting(self):
                called.append(threading.current_thread().name)
                return 7
        class Policy:
            def attach(self,port):self.original_write=port.writePort
            def detach(self):pass
        def write(packet):
            tx_calls.append(bytes(packet))
            if packet[-1]==0: raise TimeoutError('fixture')
            return len(packet)
        port=SimpleNamespace(ser=Serial(),writePort=write)
        rec=[];end=select_policy.capture_write_timings(Policy,rec)
        policy=Policy();policy.attach(port)
        time.sleep(.015)
        for packet in (b'\xff\xff\x01\x03\x03\x28\x01',b'\xff\xff\x01\x03\x03\x28\x00'):
            try: policy.original_write(packet)
            except TimeoutError:pass
        time.sleep(.015);policy.detach();end()
        assert len(tx_calls)==len(rec)==2 and rec[1][8]=='TimeoutError'
        assert all(r[2:4]==(7,7) for r in rec)
        assert called and all((n=='tx-pending-observer')==enabled for n in called)
        assert len(rec[0])==(11 if enabled else 9)
        if enabled: assert all(r[9][1]<=r[0]<=r[1]<=r[10][0] for r in rec)
    print('mutable snapshot, ordered lossless close, enqueue spans, physical write unchanged, exception propagation, pending sampling timestamps, synchronous fallback: PASS')

if __name__=='__main__':verify()
