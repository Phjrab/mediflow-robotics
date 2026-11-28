import json
from pathlib import Path

work = Path(__file__).resolve().parent
rows = []
for row in json.loads((work/'results.json').read_bytes()):
    result = json.loads((Path(row['output'])/'summary.json').read_bytes())
    assert row['confirmed_task']==f"Put medicine bottle {row['case'][0]} into the {row['case'][2:]} basket"
    assert row['protocol_ok'] and result['physical_motor_writes']==0
    assert set(result['camera'])=={'end_effector','ceiling_vertical','ceiling_oblique'}
    rows.append(dict(**row,control_hz=result['transmission_hz'],model_chunks=result['model_chunks'],
                     camera_metrics=result['camera'],cleanup=result['camera_cleanup_errors']))
assert len(rows)==9 and len({r['case'] for r in rows})==9
info=dict(model_sha256=json.loads((work/'checkpoint_hashes.json').read_bytes())['model.safetensors'],
          mode='legacy',speed=0.5,motor='simulated',cameras='live',trace_directory=str(work),results=rows)
(work/'verified.json').write_text(json.dumps(info,indent=2),encoding='utf8')
for r in rows:
    print(r['case'],r['model_chunks'],round(r['control_hz'],2),r['chunk_wait_s'],
          [m['read_failures'] for m in r['camera_metrics'].values()])
