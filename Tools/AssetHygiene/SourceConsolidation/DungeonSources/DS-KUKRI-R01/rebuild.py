"""Resample only the local, pinned GLBs. Do not launch UE or publish gameplay."""
import sys,hashlib,json,subprocess
from pathlib import Path
import numpy as np
def digest(f):
    with f.open('rb') as s:return hashlib.file_digest(s,'sha256').hexdigest()
def resample(project,entry,out):
    src=project/entry['folder']
    sampler=src/'read_source.py'
    if digest(sampler)!=entry['sampler'] or digest(src/entry['glb'])!=entry['sha256']:
        raise ValueError('Changed sampler or GLB')
    if out.resolve()!=out or out.exists():raise ValueError('Choose an unused, physical output directory')
    out.mkdir(parents=True,exist_ok=False)
    dest=out/'source.json'
    with (out/'sampler.log').open('xb')as log:
        subprocess.run([sys.executable,'-B','-X','utf8',str(sampler),'--output',str(dest)],cwd=out,stdout=log,stderr=subprocess.STDOUT,check=True)
    return dest
def compare(original,derived,entry):
    if digest(original)!=entry['reference']:raise ValueError('Reference changed')
    old=json.loads(original.read_bytes())
    new=json.loads(derived.read_bytes())
    differences={}
    if new['original']!=entry['glb'] or new['sha256']!=entry['sha256'] or new['clip']!=entry['clip']:
        raise ValueError('Source mismatch')
    for name in ('frames','reference_world','forward'):
        a=np.asarray(new.pop(name))
        b=np.asarray(old.pop(name))
        if a.shape!=b.shape or not np.isfinite(a).all() or not np.isfinite(b).all():raise ValueError(name)
        err=float(np.max(np.abs(a-b)))
        if err>1e-10:raise ValueError((name,err))
        differences[name]=dict(dimensions=list(a.shape),maxAbs=err)
    for row in (new,old):row.pop('original')
    if new!=old:raise ValueError('Hierarchy or clip metadata differs')
    return dict(clip=entry['clip'],localSource=entry['sha256'],reference=digest(original),sampled=digest(derived),
                arrays=differences,rate=new['rate'],nodes=len(new['names']),samples=entry['count'])
if __name__=='__main__':
    project=Path(__file__).resolve().parents[5]
    target=Path(sys.argv[1]).absolute()
    if target.parent!=project/'Work' or target.exists() or target.resolve()!=target:raise ValueError('Specify a new project Work subdirectory')
    index=json.loads((project/'SourceAssets/ProductionMasters_20261228/DungeonSources/DS-KUKRI-R01/index.json').read_bytes())
    for item in index['clips']:
        sample=resample(project,item,target/item['clip'])
        print(json.dumps(compare(project/item['folder']/'source.json',sample,item),ensure_ascii=False))
