"""Build only loose art in a new Work folder. Never publish into Content."""
import json,sys,os,subprocess,hashlib,shutil
from pathlib import Path
HERE=Path(__file__).resolve().parent
R=HERE.parents[4]
M=R/'SourceAssets/ProductionMasters_20261228/SiteNPCIcons'
def need(v,s):
    if not v:raise ValueError(s)
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def materialize(name):
    node,rel=name.split('/',1)
    root={'Project':R,'FData':Path('F:/FPSGAMEData')}[node]
    p=root/rel;need(p.is_relative_to(root) and p.resolve()==p and 'Content'not in p.parts and 'trash' not in p.parts and 'BeforePackages' not in p.parts,p)
    return p
def build(reg,dest):
    need(dest.is_relative_to(R/'Work')and not dest.exists()and dest.resolve()==dest,dest)
    dest.mkdir(parents=True)
    data=json.loads(reg.read_bytes())
    need(data['id'] in ['IC-INVENTORY-R01','IC-MELEE-R01','IC-ATTACH-R01'],reg)
    src=HERE/'art.py';need(sha(src)==data['author'],src)
    shutil.copyfile(src,dest/'art.py')
    jobs={}
    for k,v in data['art'].items():
        h=v['digest'];name='Sources/'+h+'.png';dst=dest/name
        path=materialize(v['source'])
        need(sha(path)==h,path)
        if not dst.exists():
            dst.parent.mkdir(exist_ok=True)
            with path.open('rb')as a,dst.open('xb')as b:shutil.copyfileobj(a,b,1<<20)
        need(sha(dst)==h,dst)
        jobs[k]=dict(input=name,digest=h,size=v['size'])
    (dest/'tasks.json').write_text(json.dumps(jobs),encoding='utf8')
    subprocess.run([sys.executable,'-I','-B','-X','utf8',str(dest/'art.py')],cwd=dest,check=True)
if __name__=='__main__':build(M/sys.argv[1]/'artwork.json',Path(sys.argv[2]).absolute())
