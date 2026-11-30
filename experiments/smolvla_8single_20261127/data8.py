from pathlib import Path
import json, os, re
from collections import Counter
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

work = Path(__file__).resolve().parent
original = work.parent / "nine_combo_20261126/data9"
cases = ("A_red","A_green","B_red","B_green","B_blue","C_red","C_green","C_blue")
def write(path, value):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value,indent=2),encoding="utf8")
    os.replace(tmp,path)

def build():
    all_rows=json.loads((original/"split.json").read_bytes())["episodes"]
    cache={}
    for fold in ("train","eval"):
        src=original/fold
        info=json.loads((src/"meta/info.json").read_bytes())
        ep=pq.read_table(src/"meta/episodes/chunk-000/file-000.parquet").to_pylist()
        data=pq.read_table(src/"data/chunk-000/file-000.parquet")
        rows=[r for r in all_rows if r["fold"]==fold]
        assert len(ep)==len(rows)
        for n,r in enumerate(rows):
            assert ep[n]["length"]==r["frames"] and ep[n]["episode_index"]==n
            r["_origin_fold"],r["_origin_index"]=fold,n
        cache[fold]=src,info,ep,data
    table=[]
    for case in cases:
        med,color=case.split("_")
        rows=[dict(r) for r in all_rows if (r["medicine"],r["color"])==(med,color)]
        if case=="B_red":
            rows=[r for r in rows if re.fullmatch(r"medicine_B_red(_test)?_\d{8}_\d{6}",r["source"])]
            assert {r["source_id"] for r in rows if "_test_" in r["source"]}=={0,3,4,6,7,8,9}
        rows.sort(key=lambda r:(r["source"][-15:],r["source_id"]))
        if med=="A":
            held={r["id"] for r in rows if r["fold"]=="eval"}
        else:
            pool=[r for r in rows if "_test_" not in r["source"]]
            held={pool[round(i*(len(pool)-1)/6)]["id"] for i in range(7)}
        assert len(held)==7
        for r in rows:r["fold"]="eval" if r["id"] in held else "train"
        dest=work/case/"dataset"
        stats={}
        for fold in ("train","eval"):
            path=dest/fold
            selected=[r for r in rows if r["fold"]==fold]
            chunks=[]; episodes=[]; videos={}; start=0
            for idx,r in enumerate(selected):
                src,info,meta,data=cache[r["_origin_fold"]]
                e=dict(meta[r["_origin_index"]]); n=r["frames"]
                assert e["tasks"]==[f"Put medicine bottle {med} into the {color} basket"]
                block=data.slice(e["dataset_from_index"],n)
                assert block["episode_index"].unique().to_pylist()==[r["_origin_index"]]
                for key,values in [("index",range(start,start+n)),("episode_index",[idx]*n),("task_index",[0]*n)]:
                    block=block.set_column(block.schema.get_field_index(key),key,pa.array(values,type=block.schema.field(key).type))
                chunks.append(block)
                for view in ("end_effector","ceiling_vertical","ceiling_oblique"):
                    role="observation.images."+view;prefix="videos/"+role+"/"
                    video=src/info["video_path"].format(video_key=role,chunk_index=e[prefix+"chunk_index"],file_index=e[prefix+"file_index"])
                    if video not in videos:
                        number=sum(k[0]==view for k in videos.values())
                        target=path/info["video_path"].format(video_key=role,chunk_index=0,file_index=number)
                        target.parent.mkdir(parents=True,exist_ok=True)
                        if not target.exists():os.link(video,target)
                        assert os.path.samefile(video,target)
                        videos[video]=(view,number)
                    e[prefix+"chunk_index"]=0;e[prefix+"file_index"]=videos[video][1]
                e.update(episode_index=idx,dataset_from_index=start,dataset_to_index=start+n)
                start+=n;episodes.append(e)
            combined=pa.concat_tables(chunks)
            if fold=="train":
                for key in ("action","observation.state"):
                    x=np.asarray(combined[key].to_pylist()); assert np.isfinite(x).all()
                    stats[key]={k:getattr(x,k)(axis=0).tolist() for k in ("mean","std","min","max")}
                    stats[key].update(count=[len(x)],**{f"q{q:02}":np.percentile(x,q,axis=0).tolist() for q in (1,10,50,90,99)})
            task_template=pq.read_table(original/"train/meta/tasks.parquet")
            task=pa.Table.from_pydict({"task_index":[0],"task":episodes[0]["tasks"]},schema=task_template.schema)
            for rel,val in [("meta/tasks.parquet",task),("meta/episodes/chunk-000/file-000.parquet",pa.Table.from_pylist(episodes)),("data/chunk-000/file-000.parquet",combined)]:
                f=path/rel;f.parent.mkdir(parents=True,exist_ok=True);pq.write_table(val,f)
            write(path/"meta/info.json",dict(info,total_tasks=1,total_frames=start,total_episodes=len(selected),splits={"train":f"0:{len(selected)}"}))
            write(path/"meta/stats.json",stats)
        write(dest/"split.json",{"case":case,"episodes":rows})
        table.append([case,len(rows)-7,len(held),sum(r["frames"] for r in rows if r["fold"]=="train"),sum(r["frames"] for r in rows if r["fold"]=="eval")])
    write(work/"inventory.json",table)
    print(json.dumps(table))
if __name__=="__main__":build()
