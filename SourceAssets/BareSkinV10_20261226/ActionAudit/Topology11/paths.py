from pathlib import Path
import hashlib,sys,shutil,json,os,struct
from collections import defaultdict,Counter
S=Path(__file__).resolve().parent
P=S.parents[3]
D=P/'Work/BareSkinV10_20261226/ActionAudit'
V=D/'Topology11'
F=V.resolve().parent
R=Path(str(F).replace('ArtProduction','ArtReviews'))
names={'hk':'3384fcb82a9e','silent':'5a03937c05b6','heavy':'21f70fa6e3ff','rose':'cd8346fdfcf1','eclipse':'8c17f38f1f81','pkm':'11ecc66e434e'}
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(p):return json.loads(p.read_text('utf-8-sig'))
def save(p,d):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(d,ensure_ascii=False,indent=1),'utf-8')
def preserve(src,dest):
    dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.exists():shutil.copy2(src,dest)
    assert sha(src)==sha(dest),dest
def plan():
    meta=load(R.parent/'Switch10/meshes.json')['meshes']
    records=load(D/'Closeout7/installed.json')['by_asset']
    out={}
    for n,k in names.items():
        m=meta[k];q=m['path'];rel=q[6:]+'.uasset'
        src=P/'Content'/rel
        assert sha(src)==m['sha256'],q
        it=next((c for c in records if c['key']==k and c['outputs']),None)
        files=[rel]+(['ColdSteelData/FirstPersonArms/V10/'+it['file']]if it else [])
        for p in files:preserve(P/'Content'/p,F/'Before'/p)
        out[n]=dict(id=k,path=q,rel=rel,files={p:sha(F/'Before'/p)for p in files},slots=m['materials'],base=m['levels'])
        print(n,q,files[-1],flush=True)
    save(S/'targets.json',out)
    save(F/'Before.json',out)
    (S/'targets.txt').write_text(''.join(n+' '+t['path']+'\n'for n,t in out.items()),'utf-8')
if __name__=='__main__':plan()
