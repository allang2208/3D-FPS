"""Snapshot the five S12K/ASH packages and their read dependencies for isolated authoring."""
from pathlib import Path
import os,hashlib,json,shutil,re,datetime
T=Path(__file__).resolve().parent
P=T.parents[2]; W=P/'Work'/T.name
B=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))/T.name
stage=B/'Stage'
paths={'EOTH':'/Game/Weapons/Saiga12K/Detail20261018/Attachments/SM_Saiga12K_eoth_holographic'}
for key,token in [('EX','EclipseX'),('RL','RoseLine')]:
    dir='/Game/Weapons/ASH12/'+token+'_R3/'
    paths[key]=dir+'SK_ASH12_'+token+'_Manny'
    paths[key+'_LOD']=dir+'DA_ASH12_'+token+'_LODSettings'
def rel(k):return Path(k[6:]+'.uasset')
def digest(file):
    with file.open('rb')as fh:return hashlib.file_digest(fh,'sha256').hexdigest()
def read(file):return json.loads(file.read_text('utf-8-sig'))
def write(file,d):
    tmp=file.with_suffix('.written')
    tmp.write_text(json.dumps(d,indent=2,ensure_ascii=False),'utf8')
    os.replace(tmp,file)
def when():return datetime.datetime.now().astimezone().isoformat()
def main():
    for f in [B/'Before',B/'Release',stage/'Content',W]:f.mkdir(exist_ok=True,parents=True)
    if (B/'published.json').exists():raise RuntimeError('Use fresh revision for another release')
    files={};refs={};queue=list(paths.values())
    while queue:
        name=queue.pop()
        if name in refs or not re.fullmatch(r'/Game/[A-Za-z0-9_/-]+',name):continue
        src=P/'Content'/rel(name)
        if not src.is_file():
            if name in paths.values():raise FileNotFoundError(str(src))
            continue
        if len(refs)>540:raise RuntimeError('Dependency scope overflow')
        dest=stage/'Content'/rel(name)
        dest.parent.mkdir(parents=True,exist_ok=True)
        if name in paths.values():
            old=B/'Before/Content'/rel(name)
            old.parent.mkdir(parents=True,exist_ok=True)
            if not old.exists():shutil.copy2(src,old)
            files[name]=dict(before=digest(old),bytes=src.stat().st_size)
            if digest(src)!=files[name]['before']:raise RuntimeError('Source changed '+name)
        if not dest.exists():shutil.copy2(src,dest)
        refs[name]=dict(size=src.stat().st_size)
        with src.open('rb')as f:
            names=set(re.findall(rb'/Game/[A-Za-z0-9_/-]+',f.read(500000)))
            queue.extend(s.decode()for s in names if s!=name.encode())
    write(B/'seed.json',dict(jobs=paths,source=files,dependencies=refs,time=when()))
    write(W/'targets.json',paths)
    print('Isolated',len(refs),'packages; own',len(files),flush=True)
if __name__=='__main__':main()
