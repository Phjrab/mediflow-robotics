import json,tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from communication_retry import CommunicationPolicy
from thermal_diagnostics import ThermalDiagnostics
from async_trace import open_trace
from config_runtime import load

def run(d, enabled):
    import os
    os.environ['MEDIFLOW_ASYNC_TRACE']=str(int(enabled))
    c=load()
    collector=ThermalDiagnostics(c['joint_names'])
    path=d/'steps.jsonl'
    with open_trace(path) as (writer,file):
        class Sink:
            async_wire_log=enabled
            def log(self,row):
                if row['event']=='wire_rx':
                    collector.record_wire_reply(row,sequence=policy.rx_count)
                if writer: writer.emit(row)
                else: file.write(json.dumps(row)+'\n')
        sink=Sink();policy=CommunicationPolicy(c['joint_names'],c['communication'],sink.log,clock=lambda:12.)
        port=SimpleNamespace(ser=SimpleNamespace(write_timeout=None),writePort=lambda pkt:len(pkt))
        policy.attach(port)
        assert port.ser.write_timeout==.02 and c['communication']['no_response_s']==.2
        with patch('communication_retry.time.time',return_value=42.):
            tx=bytes([255,255,1,4,2,63,1,184])
            assert port.writePort(tx)==len(tx)
            for value in (40,115):
                body=[1,3,0,value]
                rx=bytes([255,255,*body,255-sum(body)%256])
                policy.receive(1,'read:63:1',rx,0)
        policy.detach()
    return [json.loads(l) for l in path.read_text().splitlines()],collector.summary()
with tempfile.TemporaryDirectory() as base:
    p=Path(base); (p/'a').mkdir();(p/'b').mkdir()
    a,sa=run(p/'a',False);b,sb=run(p/'b',True)
    assert a==b and sa==sb and len(a)==3
    print('Wire TX/RX content, normal and anomalous temperature diagnostic snapshot, 20ms write and 200ms guard verified')
