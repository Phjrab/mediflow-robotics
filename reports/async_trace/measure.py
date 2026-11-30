import json,csv,collections,statistics,sys
from pathlib import Path
root=Path(sys.argv[1]); dest=Path(__file__).parent
s=json.loads((root/'summary.json').read_bytes())
def distribution(values):
    if not values:return None
    values=sorted(values)
    return dict(n=len(values),mean=statistics.mean(values),p95=values[round(.95*(len(values)-1))],maximum=values[-1],
                over50=sum(v>50 for v in values),over200=sum(v>200 for v in values))
counts=collections.Counter()
seconds_by_section=collections.defaultdict(list)
periods=[]; elapsed=[]; work=[]; ready=None; origins={}; inference=[]; flags=collections.Counter();all_rows=0
with (dest/'loops.csv').open('w') as f:
    w=csv.writer(f);w.writerow(['READY_relative_s','start_to_start_ms','elapsed_ms','work_ms','starved','pending_inference'])
    for line in (root/'dry_steps.jsonl').open():
        row=json.loads(line);event=row['event'];counts[event]+=1;all_rows+=1
        if event=='ready':ready=row['monotonic_s']
        if event=='inference_requested':origins[row['origin']]=row['time_s']
        elif event=='inference' and row['origin'] in origins:inference.append([row['origin'],origins.pop(row['origin']),row['time_s']])
        if event=='goal_transmitted':flags[row.get('command_shape','off')]+=1
        if event!='loop_timing':continue
        if row['loop_period_ms'] is not None:periods.append(row['loop_period_ms'])
        elapsed.append(row['loop_elapsed_ms']);work.append(row['loop_work_ms'])
        w.writerow([row['loop_start_s'],row['loop_period_ms'],row['loop_elapsed_ms'],row['loop_work_ms'],row['action_starved'],row['inference_pending']])
        for name,a,b in row['sections_monotonic_s']:seconds_by_section[name].append((b-a)*1000)
enq=collections.Counter();enq_ms=[]
for line in (root/'enqueue_spans.jsonl').open():
    a,b,event=json.loads(line);enq[event]+=1;enq_ms.append((b-a)/1e6)
assert counts==enq
stats=dict(run=root.name,status=s.get('status'),passed=s.get('passed'),duration_s=s.get('elapsed_s'),speed=s.get('speed'),physical_motor_writes=s.get('physical_motor_writes'),
           chunk_wait=s.get('chunk_wait_s'),model_chunks=s.get('model_chunks'),shapes=flags,mode=s.get('mode'),cameras=s.get('camera'),camera_cleanup=s.get('camera_cleanup_errors'),
           period_ms=distribution(periods),elapsed_ms=distribution(elapsed),work_ms=distribution(work),enqueue_ms=distribution(enq_ms),
           sections_ms={k:distribution(v) for k,v in seconds_by_section.items()},events=counts,enqueued_and_written=all_rows,
           inference_ready_relative_intervals=inference)
stats['pass_200ms']=bool(s.get('passed') and s.get('status')=='RUN_COMPLETE' and s.get('elapsed_s',0)>=179.95 and s.get('speed')==.4 and s.get('physical_motor_writes')==0
 and flags.get('lowpass')==s.get('steps') and s.get('model_chunks',0)>0 and len(periods)>0 and max(periods)<=200 and max(elapsed)<=200 and not s['camera_cleanup_errors'] and counts['wire_rx']>0)
(dest/'verified_dry.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2))
print(json.dumps({k:stats[k] for k in ('run','passed','duration_s','period_ms','elapsed_ms','work_ms','enqueue_ms','cameras','camera_cleanup','chunk_wait','pass_200ms','model_chunks','shapes','enqueued_and_written')},ensure_ascii=False))
