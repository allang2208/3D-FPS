"""Rebuild selected live editions from their official project inputs only."""
from pathlib import Path
import json,sys,hashlib,subprocess,re,os,zipfile
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
HOME=ROOT/'SourceAssets/ProductionMasters_20261228/ArcanaEditions'
def need(v,m):
    if not v:raise ValueError(m)
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def live(n):
    need(n.startswith(('Project/','FData/'))and '..'not in Path(n).parts,n)
    root=ROOT if n.startswith('Project/')else Path('F:/FPSGAMEData')
    p=root/n.split('/',1)[1];need(p.resolve(strict=True)==p and p.is_relative_to(root),p)
    return p
def load(p):return json.loads(p.read_bytes())
def build(root,keys):
    need(root.is_absolute()and root.is_relative_to(ROOT/'Work')and root.resolve()==root and not root.exists(),root)
    need(keys and len(set(keys))==len(keys),'keys')
    code=None;baseline={}
    for k in keys:
        need(re.fullmatch('[A-Z0-9-]+',k),k)
        meta=load(HOME/(k+'.json'));need(k==meta['id'],k)
        script=live(meta['producer'])
        need(script.is_relative_to(HERE)and script.name=='branch.py'and (code is None or script==code),k)
        code=script
        for n,h in meta['tools'].items():need(sha(live(n))==h,n)
        baseline[k]=meta
    rc=subprocess.run([sys.executable,'-B','-X','utf8','-u',str(code),str(root),*keys],cwd=ROOT,
        env=dict(os.environ,PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1'),creationflags=subprocess.CREATE_NO_WINDOW)
    need(rc.returncode==0,rc.returncode)
    for k,meta in baseline.items():
        out=root/k
        need(sha(out/'result.json')==meta['payload']and sha(out/'inputs.json')==meta['inputs'],('source revision changed',k))
    print('Published edition matched',len(keys),root,flush=True)
if __name__=='__main__':build(Path(sys.argv[1]),sys.argv[2:])
