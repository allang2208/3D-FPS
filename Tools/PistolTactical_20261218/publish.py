"""Install only new, versioned tactical animations. Keep all previous packages."""
from dependencies import *
import os
def publish():
    state=json.loads((job/'ue_import.json').read_text())
    paths={'/Game/Weapons/PistolTactical20261218/'+tag+'/'+side+'/A_'+stem+'_tactical_sprint'+suffix
        for tag,stem in [('M1911','N9'),('PitViper2011','PitViper2011')]
        for side in ['Single','Left'] for suffix in ['', '_empty']}
    if not state.get('complete') or set(state['saved'])!=paths:raise ValueError('Incomplete tactical take')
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
        tmp=dst.with_name(dst.name+'.tactical-'+str(os.getpid())+'.tmp')
        with src.open('rb') as s,tmp.open('xb') as t:shutil.copyfileobj(s,t,1024*1024)
        tmp.rename(dst)
    (job/'published.json').write_text(json.dumps(dict(source=str(stage),destination=str(live.resolve()),packages=len(paths),files=files),indent=2))
    print('Published',len(paths),'new AnimSequences',sum(x['bytes'] for x in files),'bytes')
if __name__=='__main__':publish()
