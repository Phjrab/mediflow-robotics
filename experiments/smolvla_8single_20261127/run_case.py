from pathlib import Path
import json, os, sys, time
from types import SimpleNamespace
work=Path(__file__).resolve().parent
host=work.parent
code=host/"code/lerobot_training/model_compare"
base=host/"hf/hub/models--lerobot--smolvla_base/snapshots/5e8d12a6e2975b0e5e5fce7c8caf47c371d257b6"
os.environ.update(HF_HOME=str(host/"hf"),HF_HUB_OFFLINE="1",WANDB_MODE="disabled",PYTHONUTF8="1")
sys.path.insert(0,str(code))

def run(case,probe):
    import torch
    import training_worker as worker
    from data8 import cases
    assert case in cases and "RTX 3060" in torch.cuda.get_device_name(0)
    job=work/case
    if not probe:
        from validate8 import validate
        worker.validate=validate
    dataset=job/"dataset"
    out=job/("probe/output" if probe else "training")
    metrics=job/("probe/metrics" if probe else "metrics")
    checkpoints=sorted(p for p in (out/"checkpoints").glob("[0-9]*") if p.name.isdigit() and (p/"training_state/queue_complete").is_file())
    ckpt=checkpoints[-1] if checkpoints else None
    step=int(ckpt.name) if ckpt else 0
    if not ckpt and out.exists():
        # A failed startup may have created a log directory. Do not overwrite it.
        out.rename(out.with_name(out.name+"-interrupted-"+str(time.time_ns())))
    if ckpt:
        flags=[f"--config_path={ckpt/'pretrained_model/train_config.json'}","--resume=true",f"--output_dir={out}",f"--dataset.root={dataset/'train'}"]
    else:
        reference=json.loads((host/"runs/smolvla/checkpoints/020000/pretrained_model/train_config.json").read_bytes())
        flags=[f"--policy.path={base}",f"--output_dir={out}",f"--dataset.root={dataset/'train'}",
               f"--dataset.repo_id=local/{case.lower()}-train","--dataset.video_backend=pyav","--steps=20000","--batch_size=4",
               "--seed=101","--save_freq=1000","--log_freq=100","--num_workers=2","--eval_steps=0","--env_eval_freq=0",
               "--policy.device=cuda","--policy.push_to_hub=false","--wandb.enable=false","--policy.use_amp=true",
               "--accelerator.mixed_precision=bf16","--policy.freeze_vision_encoder=true","--policy.train_expert_only=true",
               "--policy.train_state_proj=true","--policy.chunk_size=50","--policy.n_action_steps=50","--policy.num_steps=10",
               "--policy.optimizer_lr=0.0001","--policy.scheduler_warmup_steps=1000","--policy.scheduler_decay_steps=30000",
               "--policy.scheduler_decay_lr=0.0000025","--rename_map="+json.dumps(reference["rename_map"]),
               "--policy.input_features="+json.dumps(reference["policy"]["input_features"])]
    deadline=time.monotonic()+3*24*3600
    a=SimpleNamespace(base_repo=None,metrics=metrics,dataset=dataset,initial=step,target=20000,
                       probe_steps=2 if probe else 0,probe_result=job/"probe.json",checkpoint=ckpt/"pretrained_model" if ckpt else None,
                       soft_deadline=deadline-60,hard_deadline=deadline)
    result=worker.run(a,flags)
    from report8 import summaries
    summaries()
    return result
if __name__=="__main__":sys.exit(run(sys.argv[1],sys.argv[2]=="probe"))
