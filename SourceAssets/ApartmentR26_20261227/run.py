"""A single isolated commandlet processes only explicitly queued, consecutive apartment revisions."""
from pathlib import Path
import sys,os,time,importlib,traceback,gc,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from kit import *
from shoot import record
guard(u)
def unload():
    u.EditorLoadingAndSavingUtils.load_map('/Engine/Maps/Entry')
    gc.collect()
    u.SystemLibrary.collect_garbage()
def apply_pass(name,job):
    folder=base/name;dest=reviews/name
    folder.mkdir(exist_ok=True)
    before=folder/'before.umap'
    prev=job['previous']
    head=sha(host/scene)
    if not before.exists():
        if prev!=head:raise RuntimeError('Stale parent '+prev)
        shutil.copy2(host/scene,before)
    if sha(before)!=prev:raise RuntimeError('Stale backup')
    importlib.invalidate_caches()
    for lib in ('audit','finishes','assembly','readback'):
        if lib in sys.modules:importlib.reload(sys.modules[lib])
    mod=importlib.import_module(name)
    if (folder/'saved.json').is_file():
        if read(folder/'saved.json')['sha']!=head:raise RuntimeError('Stale capture')
    else:
        if head!=prev:raise RuntimeError('Host drift')
        w=get_world()
        snap=mod.apply(w,{a.get_actor_label():a for a in actors(w)})
        save_level(w)
        shutil.copy2(host/scene,folder/'saved.umap')
        write(folder/'saved.json',dict(original=head,sha=sha(host/scene),summary=snap))
        print('AP26 SAVED',name,str(snap)[:400],flush=True)
        del w
        unload()
    w=get_world()
    if hasattr(mod,'after_load'):mod.after_load(w)
    record(w,dest,job['shots'])
    write(folder/'done.json',dict(map=sha(host/scene),shots=read(dest/'shots.json')))
    print('AP26 CAPTURED',name,len(job['shots']),flush=True)
def main():
    n=int(os.environ['AP26_PASS'][4:])
    while n<=12:
        label='pass%02d'%n
        print('AP26 READY',label,flush=True)
        start=time.monotonic()
        while True:
            if time.monotonic()-start>1400:return
            if (r/'rounds.json').exists():
                try:job=read(r/'rounds.json').get(label)
                except ValueError:job=None
                if job:break
            time.sleep(2)
        if job.get('stop'):return
        if not re.fullmatch('pass[0-9]{2}',label) or (base/label/'done.json').exists():raise RuntimeError('Duplicate batch '+label)
        while True:
            try:apply_pass(label,job);break
            except Exception:
                err=traceback.format_exc()
                print('AP26 paused inside isolated host',label,err[-700:],flush=True)
                write(base/label/'issue.json',dict(trace=err))
                token=(base/label/'retry.txt')
                stamp=token.stat().st_mtime if token.exists() else 0
                for wait_index in range(300):
                    if token.exists() and token.stat().st_mtime>stamp:break
                    time.sleep(2)
                else:raise
                unload()
                sys.modules.pop(label,None)
        if job.get('close'):return
        unload()
        n+=1
try:main()
except Exception:
    write(base/'problem.json',dict(trace=traceback.format_exc()))
    raise
