"""Offline rebuild of both LOD0 meshes, with no read from old candidates or caches."""
import hashlib, json, subprocess, shutil, sys, types, runpy, argparse
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
ART=(ROOT/'Content').resolve().parent/'ArtProduction'
MOTHER=ART/'SourceAssets/Items/Searchlight12/20261212-V1/Searchlight12_Master.blend'
BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
SPEC=json.loads((HERE/'recipe.json').read_bytes())
FINAL=ART/'SourceAssets/Items'/SPEC['edition']

def produce(out):
    if out.is_absolute()==False or out.resolve()!=out or out.exists() or not out.is_relative_to(ROOT/'Work'):
        raise ValueError("An unused physical path under Work is required")
    out.mkdir(parents=True)
    for f in (MOTHER,HERE/'recipe.json',HERE/'author.py'):
        shutil.copyfile(f,out/f.name)
    with (out/'output.log').open('x',encoding='utf8')as log:
        subprocess.run([BLENDER,'--background','--factory-startup','--disable-autoexec',out/MOTHER.name,
                      '--python-exit-code','1','--python',out/'author.py','--',out/'Built'],
                      cwd=out,stdout=log,stderr=subprocess.STDOUT,check=True)
    return out/'Built'


def recover(out):
    import numpy as np
    trial=produce(out)
    pkg=types.ModuleType('io_scene_fbx')
    pkg.__path__=[str(BLENDER.parent/'5.1/scripts/addons_core/io_scene_fbx')]
    sys.modules['io_scene_fbx']=pkg
    from io_scene_fbx.parse_fbx import parse
    profile=runpy.run_path(str(HERE.parent/'DrinkCloseout/WATER/compare_fbx.py'))['profile']
    evidence={}
    for role in ('Head','Preview'):
        name='SM_SL12_'+role+'.fbx'
        m,src=profile(FINAL/name,parse)
        n,actual=profile(trial/name,parse)
        if (m!=n or src.keys()!=actual.keys() or not src or
                any(not np.array_equal(v,actual[k]) for k,v in src.items())):
            raise ValueError('Geometry, normals, material links or metadata changed: '+name)
        evidence[name]=dict(arrays=len(src),sha256=hashlib.sha256((FINAL/name).read_bytes()).hexdigest())
    with (out/'Rebuilt.json').open('x',encoding='utf8')as f:
        json.dump(evidence,f,indent=2)
    print(evidence,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('destination',type=Path)
    args=p.parse_args()
    recover(args.destination.absolute())
