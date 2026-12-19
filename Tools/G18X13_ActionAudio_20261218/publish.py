"""Publish the new X13 action SoundWaves without replacing any existing package."""
from pathlib import Path
import json,hashlib,shutil,os
tool=Path(__file__).resolve().parent
root=tool.parents[1]
job=root/'Work'/tool.name
stage=Path('F:/FPSGAMEData/ArtProduction')/tool.name/'Stage/Content'
live=root/'Content'
def digest(f):
    with f.open('rb') as h:return hashlib.file_digest(h,'sha256').hexdigest()
def publish():
    state=json.loads((job/'ue_import.json').read_text())
    paths={row['package_path'] for row in state['sounds']}
    spec=json.loads((job/'spec.json').read_text())['sounds']
    if not paths or paths!={'/Game/Weapons/G18/X13Actions_20261218/'+row['asset_name'] for row in spec}:
        raise ValueError('Incomplete X13 audio import')
    files=[]
    for pkg in sorted(paths):
        for ext in ('.uasset','.ubulk','.uexp','.uptnl'):
            rel=Path(pkg[6:]+ext)
            a=stage/rel;b=live/rel
            if ext!='.uasset' and not a.exists():continue
            sha=digest(a)
            if b.exists() and digest(b)!=sha:raise FileExistsError(b)
            files.append(dict(path=rel.as_posix(),bytes=a.stat().st_size,sha256=sha))
    for row in files:
        rel=row['path'];src=stage/rel;dst=live/rel
        if dst.exists():
            if digest(dst)!=row['sha256']:raise FileExistsError(dst)
            continue
        dst.parent.mkdir(parents=True,exist_ok=True)
        tmp=dst.with_name(dst.name+'.x13equip-'+str(os.getpid())+'.tmp')
        with src.open('rb') as s,tmp.open('xb') as t:shutil.copyfileobj(s,t,1024*1024)
        tmp.rename(dst)
    (job/'published.json').write_text(json.dumps(dict(source=str(stage),destination=str(live.resolve()),packages=len(paths),files=files),indent=2))
    print('Published',len(paths),'new packages',sum(x['bytes'] for x in files),'bytes')



if __name__=='__main__':publish()
