"""Only produce scoped fresh packages. Never edit a donor or a live table from the host."""
from pathlib import Path
import sys,os,unreal as u,gc
sys.path.insert(0,str(Path(__file__).resolve().parent))
from start27 import *
ver=os.environ['PG_REVIEW_PASS']
root=stage/ver
E=u.EditorAssetLibrary;A=u.AssetToolsHelpers.get_asset_tools()
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(ac/'NativeHost').resolve():raise ValueError('private stage only')
def make(r):
    name=r['id'];s=r['source'];dst=r['dest'];patch=Path(r['file'])
    if sha(disk(s))!=r['sha256'] or r['patch']!=sha(patch):raise ValueError('input change '+name)
    if r.get('weights') and sha(Path(str(patch)+'.skin'))!=r['weights']:raise RuntimeError('skin file')
    if name in done:
        old=done[name]
        if old['dest']!=dst or sha(disk(dst))!=old['saved'] or old['patch']!=r['patch']or old.get('weights')!=r.get('weights'):raise ValueError('asset collision')
        return
    if ver not in dst or not ('/Contact27/'in dst or '/Carry20261226/Contact27'in dst):raise ValueError(dst)
    if disk(dst).exists()or E.does_asset_exist(dst):raise ValueError('preserve package '+dst)
    folder,keyname=dst.split('.')[0].rsplit('/',1)
    src=u.load_asset(s)
    if not src:raise ValueError(s)
    obj=A.duplicate_asset(keyname,folder,src)
    if not obj:raise RuntimeError(dst)
    if r['kind']=='Robe':
        n=u.GuardPoseLibrary.fit_dress(obj,r['file'])
        if n<1:raise RuntimeError(('skirt',dst,n))
        export=temporary/ver/(name+'.saved')
        export.parent.mkdir(exist_ok=True,parents=True)
        count=u.GuardPoseLibrary.contact_source(obj,str(export))
        if count!=1:raise RuntimeError(('cloth',count))
    else:
        n=u.GuardPoseLibrary.carry_skin(src,obj,r['file'])
        if n<0:raise RuntimeError((n,dst))
    if obj.skeleton!=src.skeleton:raise ValueError('skeleton')
    E.set_metadata_tag(obj,'CarryRefit',ver)
    E.set_metadata_tag(obj,'CarryInput',r['sha256'])
    if not E.save_loaded_asset(obj,False):raise RuntimeError('save '+dst)
    done[name]=dict(r,changed=n,saved=sha(disk(dst)))
    save(root/'saved.json',done)
    u.log('CARRY_REPAIR '+str(len(done))+' '+name+' '+str(n))
done=read(root/'saved.json')if (root/'saved.json').exists()else {}
files=read(root/'garments.json')
fil=os.environ.get('WARD_FILTER','all')
for i,r in enumerate(files):
    if fil!='all'and not any(q in r['id'] for q in fil.split(',')):continue
    make(r)
    if i%3==0:gc.collect();u.GuardPoseLibrary.free_batch()
if fil=='all':assert len(done)==len(files)
save(ac/ver/'inventory.json',dict(assets={key(r['dest']):dict(ref=r['dest'],sha256=r['saved'])for r in done.values()}))
