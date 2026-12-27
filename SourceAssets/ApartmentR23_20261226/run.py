from pathlib import Path
import sys,os,importlib,shutil,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from kit import *
from shoot import record
guard(u)
name=os.environ['AP23_PASS']
if not re.fullmatch('pass[0-9]{2}',name):raise ValueError(name)
folder=base/name;dest=reviews/name
folder.mkdir(exist_ok=True)
plan=read(r/'rounds.json')[name]
start=sha(host/scene)
before=folder/'before.umap'
if not before.exists():shutil.copy2(host/scene,before)
if (folder/'saved.json').exists():
    if read(folder/'saved.json')['sha']!=start:raise RuntimeError('stale capture target')
    w=get_world()
else:
    if sha(before)!=start:raise RuntimeError('version changed')
    w=get_world()
    if plan.get('baseline_capture'):record(w,reviews/'reference',plan['shots'])
    mod=importlib.import_module(name)
    snap=mod.apply(w,{a.get_actor_label():a for a in actors(w)})
    save_level(w)
    shutil.copy2(host/scene,folder/'saved.umap')
    write(folder/'saved.json',dict(original=start,sha=sha(host/scene),summary=snap))
    print('AP23 SAVED',name,snap,flush=True)
    w=get_world()
    if hasattr(mod,'after_load'):mod.after_load(w)
record(w,dest,plan['shots'])
write(folder/'done.json',dict(map=sha(host/scene),shots=read(dest/'shots.json')))
print('AP23 CAPTURED',name,len(plan['shots']),flush=True)
