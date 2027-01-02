"""Generate one new workbench kit from R3 components without archive or previous-release input."""
from pathlib import Path
import argparse,subprocess,shutil,sys,os
import json
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(HERE))
from assemble import export
from core import register,model,panels,save,load,sha,need,BLENDER
from surface import survey
from make_blend import editable
DATA=Path(os.environ.get('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction')).resolve()
BASE=DATA/'SourceAssets/Building/PotionWorkbench/Upgrade20261204'
MESHOPT=ROOT/'Tools/WorldGeneration/MinerDetailR1_20270101/meshoptimizer_1_3_0'

def stage(work):
    if work.resolve()!=work.absolute() or work.exists() or not work.is_relative_to(ROOT/'Work'):
        raise ValueError("New unlinked Work subdirectory required")
    work.mkdir(parents=True)
    spec=load(HERE/'policy.json')
    for key,root in [('source',BASE),('library',MESHOPT)]:
        for rel,expected in spec[key].items():
            old=root/rel
            if old.resolve()!=old or sha(old)!=expected:raise ValueError('Input changed '+str(old))
            new=work/key/rel;new.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(old,new)
            need(sha(new)==expected,'Staging drift '+rel)
    if sha(BLENDER)!=spec['blender']:raise ValueError('Blender version changed')
    for file in HERE.iterdir():
        if file.suffix not in ['.py','.mjs','.json']:continue
        if file.name not in ('core.py','make_editable.py','make_blend.py','rebuild.py','reduce.mjs','surface.py','fit_surface.py','assemble.py','policy.json'):continue
        shutil.copyfile(file,work/file.name)
    subprocess.run([sys.executable,'-B','-X','utf8',work/'rebuild.py','--staged'],check=True,cwd=work)

def run():
    base=HERE
    source=base/'source/Meshes/SM_AlchemyBody_LOD0.fbx'
    master=base/'source/Meshes/PotionWorkbench_R2_Master.blend'
    slots=load(base/'policy.json')['slots']
    delivery=base/'Delivery'
    delivery.mkdir(exist_ok=False)
    parser,_=register()
    mesh=model(source,parser)
    for variant in ('accurate','balanced','distance'):
        area=base/variant
        area.mkdir(exist_ok=False)
        panels(mesh,area)
        subprocess.run([shutil.which('node')or 'node',base/'reduce.mjs',area,base/'library/meshopt_simplifier.mjs',variant],check=True)
        survey(mesh,area)
    records=export(source,base,delivery,slots)
    master_sha=editable(delivery,base,master,base/'make_editable.py')
    for r in records:
        file=delivery/r['file']
        out=model(file,parser)
        need(out['mats']==slots and len(out['ids'])==r['triangles'],'Invalid FBX')
        need(len(out['cid'])==r['triangles']*3 and len(out['uid'])==r['triangles']*3,'Missing paint or UV')
        r['sha256']=sha(file)
    save(delivery/'geometry.json',records)
    save(delivery/'edition.json',dict(id='FW-POTION-R03',source=sha(source),slots=slots,levels=records,editable=master_sha,
            program={p.name:sha(p)for p in sorted(base.iterdir())if p.suffix in ('.py','.mjs','.json')},
            screens=load(base/'policy.json')['screens']))
    print('Rebuilt',str(delivery))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--destination',type=Path)
    group.add_argument('--staged',action='store_true',help=argparse.SUPPRESS)
    opt=parser.parse_args()
    if opt.staged:run()
    else:stage(opt.destination.absolute())
