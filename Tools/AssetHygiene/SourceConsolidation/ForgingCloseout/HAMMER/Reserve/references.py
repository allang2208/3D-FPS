"""Read the UE dependency registry offline for the two hammer generations. No package writes."""
import os,sys,json,hashlib,datetime
from pathlib import Path
import unreal as u
ROOT=next(p for p in Path(__file__).resolve().parents if (p/'FPSGAME.uproject').is_file())
sys.path.insert(0,str(ROOT/'Tools/Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__,writes=False)
def digest(f):
    with f.open('rb')as stream:return hashlib.sha256(stream.read()).hexdigest()
def package(p):
    return ROOT/'Content'/(p.removeprefix('/Game/')+'.uasset')
def opts(hard=False):
    return u.AssetRegistryDependencyOptions(include_soft_package_references=not hard,include_hard_package_references=True,include_searchable_names=not hard,include_soft_management_references=not hard,include_hard_management_references=True)
def names(fn,p,o):
    return sorted({str(x)for x in fn(u.Name(p),o)or[] if str(x)!=p})
ar=u.AssetRegistryHelpers.get_asset_registry()
ar.search_all_assets(True)
ar.wait_for_completion()
if hasattr(ar,'is_loading_assets') and ar.is_loading_assets():raise RuntimeError('Incomplete registry')
base='/Game/Props/ForgeInteraction20260927/'
entries={}
allrefs=opts();hard=opts(True)
folder=ROOT/'Content/Props/ForgeInteraction20260927'
for f in sorted(folder.rglob('*.uasset')):
    name=base+f.relative_to(folder).with_suffix('').as_posix()
    data=ar.get_assets_by_package_name(u.Name(name),True)or[]
    if not data:raise RuntimeError('Not indexed '+name)
    entries[name]=dict(hash=digest(f),assets={str(v.asset_name):str(v.asset_class_path.asset_name)for v in data},
        referencers=names(ar.get_referencers,name,allrefs),hardRefs=names(ar.get_referencers,name,hard),
        dependencies=names(ar.get_dependencies,name,allrefs))
old=[base+'BlankVariants20261015/SM_ForgeHammerBlank'+str(i)for i in range(3)]
new=[base+'HammerRefine20261024/SM_ForgeHammerBlank'+str(i)for i in range(3)]
if not all(name in entries for name in new):raise RuntimeError('Missing current workpiece')
result=dict(ticket=os.environ['FPSGAME_QUEUE_BATCH'],at=datetime.datetime.now().astimezone().isoformat(),old=old,current=new,
    entries=entries,oldRefs={k:entries[k]['referencers'] for k in old if k in entries},changedAssets=False,script=digest(Path(__file__)),root=ROOT.as_posix())
work=ROOT/'Work/ForgeClose-01a2cd38'
if work.resolve()!=work:raise RuntimeError(str(work))
work.mkdir(parents=True,exist_ok=True)
with (work/('Registry-'+result['ticket']+'.json')).open('x',encoding='utf8')as out:json.dump(result,out,ensure_ascii=False,indent=2)
u.log('FG_REGISTRY_READ '+str(result['oldRefs']))
