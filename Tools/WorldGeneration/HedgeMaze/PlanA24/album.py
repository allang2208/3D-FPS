"""Collect the rendered PNGs without resampling or grading. Isolate from initial streaming drafts."""
from pathlib import Path
import json,shutil,os
root=Path(os.getenv("HM_REVIEW","F:/FPSGAMEData/ArtReviews/HedgeMaze"))
base=root/"20261215-PlanA24-Review-R2"
out=root/"20261215-PlanA24-Selected"
old=root/"20261215-PlanA22-R2"
oldset={f['id']:f for f in json.loads((old/"cameras.json").read_text())['frames']}
out.mkdir(exist_ok=True,parents=True)
(out/"V22").mkdir(exist_ok=True)
sets=[]
def plate(original,dest):
    if dest.exists() and dest.read_bytes()!=original.read_bytes():raise RuntimeError(str(dest))
    if not dest.exists():shutil.copy2(original,dest)
    return dest.relative_to(out).as_posix()
for folder in ('Warm','Day'):
    s=base/folder
    end=json.loads((s/'end.json').read_text())
    if end["error"]:raise RuntimeError(end["error"])
    c=json.loads((s/"cameras.json").read_text(encoding="utf8"))
    dest=out/folder
    dest.mkdir(exist_ok=True)
    group=[]
    for f in c["frames"]:
        k=f['id']
        item=dict(id=k,path=plate(s/(k+".png"),dest/(k+".png")))
        if not c['day'] and k in oldset and all(f[a]==oldset[k][a] for a in ('eye','target','fov','torch')):
            item['old']=plate(old/(k+".png"),out/'V22'/(k+'.png'))
        group.append(item)
        f['photo']=item['path']
    sets.append(group)
    (dest/'cameras.json').write_text(json.dumps(c,indent=1),encoding="utf8")
    print(folder,c["seed"],len(group),"views",sum(1 for x in group if 'old' in x),"matched")
code=Path(__file__).with_name("review.html").read_text(encoding="utf8")
(out/"index.html").write_text(code.replace("__SETS__",json.dumps(sets)),encoding="utf8")
print(out)
