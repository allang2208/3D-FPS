"""Build the 13 textures and 2 source view derivatives in a new empty project sandbox."""
from pathlib import Path
import hashlib, json, os, shutil, subprocess, sys
from PIL import Image, __version__ as pillow
import numpy as np
HERE = Path(__file__).resolve().parent
MASTER = Path('SourceAssets/ProductionMasters_20261228/DungeonSources/DS-WALL-R01')

def sha(f):
    with f.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def stage(src, target, key):
    if src.resolve()!=src or sha(src)!=key:
        raise ValueError(f'Input revision changed: {src}')
    target.parent.mkdir(exist_ok=True,parents=True)
    with src.open('rb') as a, target.open('xb') as b:
        shutil.copyfileobj(a,b)
    if sha(target)!=key:
        raise IOError(str(target))

def compile_wall(project, work, source=HERE, candidate=False):
    index = json.loads((source/'index.json').read_bytes())
    if work.resolve()!=work or not work.is_relative_to(project/'Work') or work.exists():
        raise ValueError('Only an unused ordinary path below Project/Work is supported')
    work.mkdir(parents=True)
    folder = Path(index['source'])
    for rel,sign in index['inputs'].items():
        stage(project/rel,work/rel,sign)
    for rel,sign in index['external'].items():
        stage((project/'Content').resolve().parent/rel,work/rel,sign)
    for file,sign in index['tools'].items():
        rel = (MASTER if file=='scan.py' else folder/'Scripts')/file
        stage(source/file if candidate else project/rel, work/rel,sign)
    for tool in ('author_textures.py','source_views.py'):
        path = work/folder/'Scripts'/tool
        subprocess.run([sys.executable,'-B','-I','-X','utf8',str(path)],cwd=work,check=True,
                       env={**os.environ,'OMP_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'2'})
    records=[]
    for rel,expected in index['outputs'].items():
        live=project/folder/rel
        if sha(live)!=expected:
            raise ValueError(f'Live output changed: {live}')
        built=work/folder/rel
        h=sha(built)
        with Image.open(live) as a, Image.open(built) as b:
            if a.size!=b.size or a.mode!=b.mode:raise ValueError(rel)
            pixels=hashlib.sha256(b.tobytes()).hexdigest()
            equal=hashlib.sha256(a.tobytes()).hexdigest()==pixels
            records.append(dict(output=rel,expected=expected,generated=h,identical=(h==expected),pixels=pixels,
                                samePixels=equal,size=a.size,mode=a.mode))
    return dict(id=index['id'],python=sys.version,numpy=np.__version__,pillow=pillow,index=sha(source/'index.json'),
                live=not candidate,files=records,bytesEqual=sum(r['identical'] for r in records),
                pixelsEqual=sum(r['samePixels'] for r in records),inputs={**index['inputs'],**index['external']})
if __name__=='__main__':
    report=compile_wall(HERE.parents[3],Path(sys.argv[1]).absolute())
    print(json.dumps(report,indent=2))
    if report['pixelsEqual']!=15:raise RuntimeError('Different pixels; do not publish')
