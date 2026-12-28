from pathlib import Path
import json, hashlib, sys, os
R=Path(__file__).resolve().parent
P=R.parents[1]
W=P/'Work'/R.name
V9=P/'SourceAssets/BareSkinV9M4_20261017'
ROL=P/'SourceAssets/BareSkinV9Rollout_20261017'
F=Path('F:/FPSGAMEData/ArtProduction/Characters')/R.name
def load(p):return json.loads(p.read_text('utf-8-sig'))
def save(p,x):
    p.parent.mkdir(exist_ok=True,parents=True)
    p.write_text(json.dumps(x,ensure_ascii=False,indent=1),encoding='utf-8')
def key(n):return hashlib.sha256(n.split('.')[0].encode()).hexdigest()[:12]
def disk(n):
    assert n.startswith('/Game/') and '..' not in n
    return P/'Content'/(n.split('.')[0][6:]+'.uasset')
def sha(f):
    with f.open('rb') as h:return hashlib.file_digest(h,'sha256').hexdigest()
def group(name):return dict(l.strip().split(' ',1) for l in (W/(name+'.txt')).read_text().splitlines() if l)
def batch(name,pk):
    (W/(name+'.txt')).write_text(''.join(key(n)+' '+n+'\n' for n in pk))
