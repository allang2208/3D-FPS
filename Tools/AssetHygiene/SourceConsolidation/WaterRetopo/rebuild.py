"""Rebuild solely from the approved editable master, packed retail label and this recipe."""
from pathlib import Path
import hashlib, json, shutil, subprocess, sys, types, runpy
import numpy as np

here=Path(__file__).resolve().parent
root=here.parents[3]
blend=Path(sys.argv[1]).resolve()
out=Path(sys.argv[2]).absolute()
if out.resolve()!=out or '..' in out.parts or not out.is_relative_to(root/'Work') or out.exists():
    raise ValueError('Expected new directory under Work')
src=root/'SourceAssets/MineralWater20261003'
approved=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Items/MineralWaterRetopo_20270102')
spec=json.loads((here/'production.json').read_bytes())
out.mkdir(parents=True)
inputs=out/'Inputs';inputs.mkdir()
for p in (src/'MineralWater_Authored.blend',src/'Textures/T_MineralWater_Label.png'):
    shutil.copyfile(p,inputs/p.name)
for p in (here/'author.py',here/'production.json'):
    shutil.copyfile(p,out/p.name)
with (out/'Blender.log').open('x',encoding='utf8') as log:
    subprocess.run([blend,'--background','--factory-startup','--disable-autoexec','--python-exit-code','1','--python',out/'author.py','--',out],cwd=out,stdout=log,stderr=subprocess.STDOUT,check=True)
pkg=types.ModuleType('io_scene_fbx')
pkg.__path__=[str(blend.parent/'5.1/scripts/addons_core/io_scene_fbx')]
sys.modules['io_scene_fbx']=pkg
from io_scene_fbx.parse_fbx import parse
profile=runpy.run_path(str(here.parent/'DrinkCloseout/WATER/compare_fbx.py'))['profile']
evidence={}
for target in sorted((approved/'FBX').glob('*.fbx')):
    produced=out/'Built/FBX'/target.name
    _,src=profile(target,parse)
    _,actual=profile(produced,parse)
    if src.keys()!=actual.keys() or not src or any(not np.array_equal(v,actual[k]) for k,v in src.items()):
        raise ValueError('Geometry differs: '+target.name)
    evidence[target.name]=dict(arrays=len(src),hash=hashlib.sha256(target.read_bytes()).hexdigest())
if len(evidence)!=20:raise ValueError('Need all 20 files')
with (out/'Rebuilt.json').open('x',encoding='utf8')as f:
    json.dump(evidence,f,indent=2)
print('FBX inputs',len(evidence),sum(v['arrays'] for v in evidence.values()))
