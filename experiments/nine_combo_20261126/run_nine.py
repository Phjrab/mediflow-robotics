"""Run the nine-task experiment using the previously instrumented single-GPU trainer."""
import csv
import hashlib
import json
import os
import sys
import time
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from collections import deque
from statistics import median

work = Path(__file__).resolve().parent
parent = work.parent
metrics = work/"metrics"
kst = timezone(timedelta(hours=9))

def record(state, **values):
    status = work/"status.json"
    previous = json.loads(status.read_bytes()) if status.exists() else {}
    previous.update(values, state=state, updated_kst=datetime.now(kst).isoformat(timespec="seconds"))
    temporary=status.with_suffix(".tmp")
    temporary.write_text(json.dumps(previous,indent=2)+"\n",encoding="utf8")
    temporary.replace(status)

def main():
    os.environ.update(HF_HOME=str(parent/"hf"),HF_HUB_OFFLINE="1")
    metrics.mkdir(exist_ok=True)
    if (metrics/"train_metrics.csv").exists():
        raise RuntimeError("A training history already exists; use an explicit checkpoint resume.")
    code=parent/"code/lerobot_training/model_compare"
    sys.path.insert(0,str(code))
    sys.path.insert(0,str(work))
    import torch
    import training_worker as worker
    import nine_validation
    worker.validate=nine_validation.validate
    ckpt=work/"pretrained_model"
    root=work/"data9"
    split=json.loads((root/"split.json").read_bytes())
    assert hashlib.sha256((ckpt/"model.safetensors").read_bytes()).hexdigest()==split["starting_weight_sha256"]
    assert torch.cuda.get_device_name(0).endswith("RTX 3060")
    assert json.loads((root/"train/meta/info.json").read_bytes())["total_frames"]==sum(r["frames"] for r in split["episodes"] if r["fold"]=="train")
    assert json.loads((root/"eval/meta/info.json").read_bytes())["total_frames"]==sum(r["frames"] for r in split["episodes"] if r["fold"]=="eval")
    from plot_status import refresh
    record("loading_model",step=0,target=20000,pid=os.getpid())
    refresh(work)
    append=worker.append_csv
    start=time.monotonic()
    started=datetime.now(kst)
    update_intervals=deque(maxlen=300)
    last_update=None
    def append_metrics(path,fields,row):
        nonlocal last_update
        append(path,fields,row)
        step=row[0]
        if path.name=="train_metrics.csv":
            now=time.monotonic()
            if last_update is not None and (step-1)%5000:
                update_intervals.append(now-last_update)
            last_update=now
        if path.name=="validation_metrics.csv":
            values=dict(zip(fields[1:],row[1:]))
            holdout=work/"validation_groups.json"
            if holdout.exists(): values.update(json.loads(holdout.read_bytes()))
            record("validated",validated_step=step,latest_validation=values)
        elif step==1 or step%25==0:
            val_minutes=13*27815/9842
            speed = median(update_intervals) if len(update_intervals)>=24 else 0.306
            remaining=(20000-step)*speed+((20000//5000)-(step-1)//5000)*60*val_minutes
            record("training",step=step,loss=row[1],started_kst=started.isoformat(timespec="seconds"),
                   eta_kst=(datetime.now(kst)+timedelta(seconds=remaining)).isoformat(timespec="minutes"))
        if path.name=="validation_metrics.csv" or step==1 or step%100==0:
            refresh(work)
    worker.append_csv=append_metrics
    deadline=time.monotonic()+24*3600
    args=SimpleNamespace(base_repo=None,metrics=metrics,dataset=root,initial=0,target=20000,
                         probe_steps=0,checkpoint=None,soft_deadline=deadline-60,hard_deadline=deadline)
    rename=json.loads((ckpt/"policy_preprocessor.json").read_bytes())["steps"][0]["config"]["rename_map"]
    flags=[f"--policy.path={ckpt}",f"--output_dir={work/'training'}",f"--dataset.root={root/'train'}",
           "--dataset.repo_id=local/nine-combinations-train","--dataset.video_backend=pyav","--steps=20000",
           "--batch_size=4","--seed=101","--save_freq=1000","--log_freq=100","--num_workers=2",
           "--eval_steps=0","--env_eval_freq=0","--policy.device=cuda","--policy.push_to_hub=false",
           "--wandb.enable=false","--policy.use_amp=true","--accelerator.mixed_precision=bf16",
           "--policy.optimizer_lr=0.0001","--policy.scheduler_warmup_steps=1000",
           "--policy.scheduler_decay_steps=30000","--policy.scheduler_decay_lr=0.0000025",
           "--policy.n_action_steps=50","--policy.num_steps=10","--rename_map="+json.dumps(rename)]
    try:
        result=worker.run(args,flags)
        if result: raise RuntimeError(f"trainer exit {result}")
        with (metrics/"validation_metrics.csv").open() as stream:
            assert [int(r["step"]) for r in csv.DictReader(stream)]==[5000,10000,15000,20000]
        record("completed",step=20000)
    finally:
        refresh(work)

if __name__=="__main__":
    try:
        main()
    except Exception as error:
        record("failed",error=str(error))
        from plot_status import refresh
        refresh(work)
        traceback.print_exc()
        sys.exit(1)
