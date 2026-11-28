import hashlib
import json
import os
from collections import Counter
from pathlib import Path
from functools import lru_cache

import av
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq


work = Path(__file__).resolve().parent
old = work.parent / "dataset/standard"
root = work / "data9"
manifest = json.loads((work / "split.json").read_bytes())
rows = manifest["episodes"]
digest = hashlib.sha256((work / "pretrained_model/model.safetensors").read_bytes()).hexdigest()
assert digest == manifest["starting_weight_sha256"]
a_split = json.loads((old / "split.json").read_bytes())
a_ids = {}
for fold in ("train", "eval"):
    for index, row in enumerate(r for r in a_split["episodes"] if r["fold"] == fold):
        a_ids[row["id"]] = (old / fold, index, row)

tasks = [f"Put medicine bottle {m} into the {c} basket" for m in "ABC" for c in ("red","green","blue")]
for i, row in enumerate(rows):
    row["id"] = i
assert len(rows) == 433 and len({(r["source"],r["source_id"]) for r in rows}) == 433
assert set(Counter((r["medicine"],r["color"]) for r in rows if r["fold"]=="eval").values()) == {7}

@lru_cache(None)
def dataset(path):
    info = json.loads((path/"meta/info.json").read_bytes())
    episodes = {e["episode_index"]: e for f in sorted(path.glob("meta/episodes/*/*.parquet")) for e in pq.read_table(f).to_pylist()}
    return info, episodes

@lru_cache(None)
def read_data(path):
    return pq.read_table(path)

@lru_cache(None)
def video_frames(path):
    with av.open(str(path)) as f:
        stream = f.streams.video[0]
        assert stream.frames > 0 and stream.average_rate == 30, path
        return stream.frames

def save(path, value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2)+"\n",encoding="utf8")

views = ("end_effector","ceiling_vertical","ceiling_oblique")
task_table = pq.read_table(old/"train/meta/tasks.parquet")
template = dataset(old/"train")[0]
base_schema = read_data(old/"train/data/chunk-000/file-000.parquet").schema
for fold in ("train","eval"):
    dest = root/fold
    videos = {}
    pieces, meta = [], []
    offset = 0
    for row in (r for r in rows if r["fold"] == fold):
        if row["medicine"] == "A":
            path, idx, a = a_ids[row["merged_A_id"]]
            assert (a["source"],a["source_id"],a["fold"]) == (row["source"],row["source_id"],fold)
        else:
            path,idx = work/"raw"/row["source"],row["source_id"]
        inf,eps = dataset(path)
        ep = eps[idx]
        task = f"Put medicine bottle {row['medicine']} into the {row['color']} basket"
        n = row["frames"]
        assert ep["length"] == n and [text.strip() for text in ep["tasks"]] == [task] and inf["fps"] == 30
        spans=[round(ep["videos/observation.images."+v+"/to_timestamp"]*30)-round(ep["videos/observation.images."+v+"/from_timestamp"]*30) for v in views]
        usable=min(n,*spans)
        assert 0<=n-usable<=1, (path,idx,n,spans)
        if usable!=n:
            row["original_frames"]=n
            row["trimmed_tail_frames"]=n-usable
            row["frames"]=n=usable
        for k in ("action","observation.state"):
            assert inf["features"][k]["names"] == template["features"][k]["names"]
        assert ep["data/chunk_index"]==ep["data/file_index"]==0
        t = read_data(path/inf["data_path"].format(chunk_index=0,file_index=0)).slice(ep["dataset_from_index"],n)
        assert t["episode_index"].unique().to_pylist()==[idx] and t["frame_index"].to_pylist()==list(range(n))
        for k,arr in (("index",range(offset,offset+n)),("task_index",[tasks.index(task)]*n),("episode_index",[len(meta)]*n)):
            t=t.set_column(t.schema.get_field_index(k),k,pa.array(arr,type=base_schema.field(k).type))
        pieces.append(t.select(base_schema.names).cast(base_schema))
        e = dict(episode_index=len(meta),tasks=[task],length=n,dataset_from_index=offset,dataset_to_index=offset+n)
        for key in ("data","meta/episodes"):
            e[key+"/file_index"]=e[key+"/chunk_index"]=0
        for v in views:
            key="observation.images."+v
            assert inf["features"][key]["shape"]==template["features"][key]["shape"]
            prefix="videos/"+key+"/"
            src=path/inf["video_path"].format(video_key=key,chunk_index=ep[prefix+"chunk_index"],file_index=ep[prefix+"file_index"])
            if src not in videos:
                file_id=sum(other[0]==v for other in videos.values())
                videos[src]=(v,file_id)
                link=dest/template["video_path"].format(video_key=key,chunk_index=0,file_index=file_id)
                link.parent.mkdir(parents=True,exist_ok=True)
                if not link.exists(): os.link(src,link)
                assert os.path.samefile(src,link)
            start=ep[prefix+"from_timestamp"]
            assert 0 <= round(start*30) <= video_frames(src)-n,(src,idx,start,n,video_frames(src))
            e.update({prefix+"chunk_index":0,prefix+"file_index":videos[src][1],prefix+"from_timestamp":start,prefix+"to_timestamp":start+n/30})
        meta.append(e)
        offset+=n
    expected=sum(r["frames"] for r in rows if r["fold"]==fold)
    assert len(meta)==(370 if fold=="train" else 63) and expected==offset
    data=pa.concat_tables(pieces)
    if fold=="train":
        stats={}
        for key in ("action","observation.state"):
            x=np.array(data[key].to_pylist())
            assert np.isfinite(x).all()
            stats[key]={k:getattr(x,k)(axis=0).tolist() for k in ("mean","std","max","min")}
            stats[key].update(count=[len(x)],**{f"q{q:02}":np.percentile(x,q,axis=0).tolist() for q in (1,10,50,90,99)})
    for rel, table in (("data/chunk-000/file-000.parquet",data),("meta/episodes/chunk-000/file-000.parquet",pa.Table.from_pylist(meta)),("meta/tasks.parquet",pa.Table.from_pydict({"task_index":list(range(9)),"task":tasks},schema=task_table.schema))):
        file=dest/rel
        file.parent.mkdir(parents=True,exist_ok=True)
        pq.write_table(table,file)
    info=dict(template,total_tasks=9,total_episodes=len(meta),total_frames=offset,splits={"train":f"0:{len(meta)}"})
    save(dest/"meta/info.json",info)
    save(dest/"meta/stats.json",stats)
    print(fold,len(meta),offset,flush=True)
save(root/"split.json",manifest)
from lerobot.datasets.lerobot_dataset import LeRobotDataset
for fold in ("train","eval"):
    ds=LeRobotDataset("local/nine-combinations-"+fold,root=root/fold,video_backend="pyav")
    seen=set()
    offset=0
    for i,row in enumerate(r for r in rows if r["fold"]==fold):
        key=(row["medicine"],row["color"])
        if key not in seen:
            sample=ds[offset]
            assert sample["task"]==f"Put medicine bottle {key[0]} into the {key[1]} basket"
            assert int(sample["episode_index"])==i and int(sample["frame_index"])==0
            assert tuple(sample["action"].shape)==tuple(sample["observation.state"].shape)==(6,)
            assert all(sample["observation.images."+v].shape[0]==3 for v in views)
            seen.add(key)
        offset+=row["frames"]
    assert len(seen)==9 and len(ds)==offset
    print("DATALOADER_OK",fold,len(ds),len(seen),flush=True)
print("DATA_READY",digest)
