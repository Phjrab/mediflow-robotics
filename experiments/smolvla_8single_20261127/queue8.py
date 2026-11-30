from pathlib import Path
import csv, hashlib,json,msvcrt,os,shutil,subprocess,sys,time
from datetime import datetime
from data8 import cases,work,write
py=work.parent/"venv/Scripts/python.exe"
os.environ.update(PYTHONUTF8="1",PYTHONUNBUFFERED="1",WANDB_MODE="disabled")
def checkpoints(case):
    base=work/case/"training/checkpoints"
    return sorted(p for p in base.glob("[0-9]*") if p.name.isdigit() and (p/"training_state/queue_complete").is_file())
def rotate(case):
    # This series retains the latest verified restart point and the final model per case.
    base=(work/case/"training/checkpoints").resolve()
    expected=Path.home()/"MediFlowCompare"/work.name/case/"training/checkpoints"
    assert case in cases and base==expected and base.is_relative_to(work.resolve())
    pts=checkpoints(case)
    for p in pts[:-1]:
        if p.resolve().parent!=base or p.is_symlink() or p.is_junction() or not p.name.isdigit():
            raise ValueError("Unexpected checkpoint path")
        if (pts[-1]/"pretrained_model/model.safetensors").stat().st_size>0:
            shutil.rmtree(p.resolve())
def tailstep(f):
    if not f.is_file():return 0
    with f.open("rb") as s:
        s.seek(max(0,f.stat().st_size-1200)); lines=s.read().splitlines()
    for l in reversed(lines):
        fields=l.split(b",")
        if len(fields)==7 and fields[0].isdigit():return int(fields[0])
    return 0
def status(case,phase,**v):
    write(work/"queue_status.json",dict(case=case,phase=phase,updated=datetime.now().astimezone().isoformat(),**v))
def plot(case):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    job=work/case;metrics=job/"metrics"
    fig,axes=plt.subplots(1,2,figsize=(10,3.6))
    for a,filename,key,label in zip(axes,("train_metrics.csv","validation_metrics.csv"),("loss","val_loss"),("Train loss","Validation loss")):
        f=metrics/filename
        if f.exists():
            with f.open() as s:rows=list(csv.DictReader(s))
            valid=[(int(r["step"]),float(r[key])) for r in rows if r.get(key) and r.get("step","").isdigit()]
            if valid:a.plot(*zip(*valid),linewidth=.7,marker="." if key=="val_loss" else None)
        a.set(xlabel="Optimizer step",ylabel=label);a.grid(alpha=.25)
    fig.suptitle(case+" | SmolVLA");fig.tight_layout()
    tmp=job/"loss-updating.png";fig.savefig(tmp,dpi=300);plt.close(fig);os.replace(tmp,job/"loss.png")
def done(case):
    c=work/case;ck=c/"training/checkpoints/020000"
    return (ck/"training_state/queue_complete").exists() and (c/"metrics/closing_020000.json").exists() and (c/"metrics/validation_metrics.csv").is_file() and any(r["step"]=="20000" for r in csv.DictReader((c/"metrics/validation_metrics.csv").read_text().splitlines()))
def launch(case,mode):
    job=work/case;metrics=job/"metrics/train_metrics.csv"
    with (job/(mode+".log")).open("ab") as log:
        proc=subprocess.Popen([py,"-u",work/"run_case.py",case,mode],cwd=work,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
        prev=-1
        while proc.poll() is None:
            step=tailstep(metrics)
            status(case,mode,step=step,worker_pid=proc.pid)
            if mode=="train":
                rotate(case)
                if step//1000!=prev and step>=25:
                    plot(case);prev=step//1000
            time.sleep(6)
        return proc.returncode
def main():
    lock=(work/"queue.lock").open("a+b");lock.seek(0)
    msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
    for case in cases:
        job=work/case
        for mode in ("probe","train"):
            if mode=="probe" and (job/"probe.json").is_file():continue
            if mode=="train" and done(case):continue
            for attempt in range(3):
                rc=launch(case,mode)
                if rc==0:break
                status(case,"retry",exit_code=rc,attempt=attempt+1);time.sleep(10)
            else:raise RuntimeError(case+" "+mode+" failed after 3 attempts")
        assert done(case)
        rotate(case);plot(case)
        model=checkpoints(case)[-1]/"pretrained_model/model.safetensors"
        with model.open("rb") as f:digest=hashlib.file_digest(f,"sha256").hexdigest()
        write(job/"result.json",dict(step=20000,checkpoint=str(model.parent),sha256=digest,closing="metrics/closing_020000.json"))
    status("all","complete",step=160000)
if __name__=="__main__":
    try:main()
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise
