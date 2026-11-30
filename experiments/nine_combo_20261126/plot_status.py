import csv
import html
import io
import base64
import json
import sys
from pathlib import Path
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib import rcParams

def read(path):
    if not path.exists(): return []
    with path.open(newline="",encoding="utf8") as stream:
        return list(csv.DictReader(stream))

def refresh(work):
    status=json.loads((work/"status.json").read_bytes()) if (work/"status.json").exists() else {}
    train=read(work/"metrics/train_metrics.csv")
    val=read(work/"metrics/validation_metrics.csv")
    rcParams["font.family"]="Malgun Gothic"
    fig=Figure(figsize=(9,5),layout="constrained")
    FigureCanvasAgg(fig)
    axis=fig.subplots()
    if train:
        import numpy as np
        x=np.array([int(row["step"]) for row in train])
        y=np.array([float(row["loss"]) for row in train])
        axis.plot(x,y,lw=.4,alpha=.3,color="steelblue",label="학습 loss · 원값")
        window=min(100,len(x))
        axis.plot(x[window-1:],np.convolve(y,np.ones(window)/window,mode="valid"),lw=1.5,marker="." if len(x)<3 else None,color="#14539b",label=f"학습 loss · {window}스텝 평균")
    if val:
        axis.plot([int(row["step"]) for row in val],[float(row["val_loss"]) for row in val],"o-",color="#aa4c17",label="평가 63회 · loss")
    axis.set(title="SmolVLA 9조합 · 학습 및 평가 loss",xlabel="학습 스텝",ylabel="Loss")
    if train or val: axis.legend()
    axis.grid(alpha=.15)
    image=io.BytesIO()
    fig.savefig(image,format="png",dpi=125)
    png=image.getvalue()
    tmp=work/"loss.new.png"
    tmp.write_bytes(png)
    tmp.replace(work/"loss.png")
    text={"training":"학습 중","completed":"최종 검증 완료","validated":"검증 완료","loading_model":"모델 준비 중","failed":"실행 중단"}.get(status.get("state"),"준비 중")
    eta=status.get("eta_kst","첫 스텝 대기")
    err=html.escape(str(status.get("error",""))) if status.get("state")=="failed" else ""
    vals="".join("<tr>"+"".join(f"<td>{v}</td>" for v in [row["step"],f'{float(row["val_loss"]):.5f}',f'{float(row["gripper_mae_points"]):.3f}'])+"</tr>" for row in val)
    page=f"""<!doctype html><html lang="ko"><meta charset="utf-8"><meta http-equiv="refresh" content="45">
    <title>SmolVLA 학습 현황</title><style>body{{max-width:920px;margin:3em auto;font:16px/1.65 'Malgun Gothic',sans-serif;color:#18334b}}img{{width:100%}}td,th{{padding:.35em 1em;text-align:left}}</style>
    <h1>약통 9조합 SmolVLA</h1><strong>{text} · {status.get('step',0):,} / 20,000 스텝</strong>
    <p>검증 포함 예상 종료(KST) {html.escape(str(eta))}<br>갱신 {status.get('updated_kst','')}</p><p>{err}</p>
    <img alt="학습 및 검증 loss" src="data:image/png;base64,{base64.b64encode(png).decode()}">
    <h2>검증 기록</h2><table><tr><th>스텝</th><th>평가 loss</th><th>그리퍼 MAE(점)</th></tr>{vals}</table>
    <p>학습 370회 · 검증 63회. A 21회는 기존 동작 유지 평가이며 B·C 42회는 학습에서 제외한 시연입니다.</p></html>"""
    tmp=work/"STATUS.new.html"
    tmp.write_text(page,encoding="utf8")
    tmp.replace(work/"STATUS.html")

if __name__=="__main__":
    refresh(Path(__file__).resolve().parent)
