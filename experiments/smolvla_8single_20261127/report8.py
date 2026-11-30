import csv,hashlib,json,statistics
from pathlib import Path
from datetime import datetime,timezone,timedelta
here=Path(__file__).resolve().parent
def summaries():
    table=json.loads((here/"inventory.json").read_bytes())
    lines=["# SmolVLA 조합별 독립 학습", "",datetime.now(timezone(timedelta(hours=9))).isoformat(timespec="minutes"),"",
           "목표는 조합별 20,000스텝입니다. 5,000스텝마다 해당 조합의 평가 7회를 사용합니다.","",
           "| 조합 | 학습·평가 회차 | 학습·평가 프레임 | 진행 스텝 | 검증 스텝 | 닫힘 시각 MAE(초) | 예측 닫힘 검출 | 닫힘 자세 5축 MAE(도) |","|---|---:|---:|---:|---:|---:|---:|---:|"]
    models=[]
    for name,n,v,tf,vf in table:
        d=here/name;csvfile=d/"metrics/train_metrics.csv";step=0
        if csvfile.exists():
            with csvfile.open("rb") as f:
                f.seek(max(0,csvfile.stat().st_size-1000))
                for row in f.read().splitlines():
                    x=row.split(b",");step=int(x[0]) if len(x)==7 and x[0].isdigit() else step
        files=sorted((d/"metrics").glob("closing_*.json"))
        val=tim=pose=matched="대기"
        if files:
            vals=json.loads(files[-1].read_bytes());val=int(files[-1].stem.split("_")[-1])
            times=[abs(x["timing_error_s"]) for x in vals if x["timing_error_s"] is not None]
            poses=[statistics.mean(x["pose_error_deg_at_events"]) for x in vals if x["pose_error_deg_at_events"] is not None]
            matched=f"{len(times)}/{v}";tim=f"{statistics.mean(times):.3f}" if times else "해당 없음";pose=f"{statistics.mean(poses):.2f}" if poses else "해당 없음"
        lines.append(f"| {name} | {n} / {v} | {tf:,} / {vf:,} | {step:,} | {val} | {tim} | {matched} | {pose} |")
        model=d/"training/checkpoints/020000/pretrained_model/model.safetensors";m=d/"result.json"
        if model.exists() and val==20000:
            if m.is_file():digest=json.loads(m.read_bytes())["sha256"]
            else:
                with model.open("rb") as f:digest=hashlib.file_digest(f,"sha256").hexdigest()
            models.append(f"- {name} · `{model.relative_to(here).as_posix()}` · SHA-256 `{digest}`")
    lines += ["","## 체크포인트","",*(models or ["최종 체크포인트 대기 중."]),"","각 조합의 loss.png에 학습·검증 곡선이 저장됩니다. 닫힘을 검출하지 못한 회차는 시각·자세 평균의 분모에서 제외하고 검출 수로 표시합니다. 평가 결과는 저장 관측 기반이며 실물 성공률은 별도입니다."]
    dest=here/"STATUS.md";tmp=dest.with_suffix(".report.tmp");tmp.write_text("\n".join(lines)+"\n",encoding="utf8");tmp.replace(dest)
if __name__=="__main__":summaries()
