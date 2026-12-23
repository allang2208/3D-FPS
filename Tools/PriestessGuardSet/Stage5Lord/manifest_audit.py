"""Compare the installed UE packages, R9 reference, authored endpoints, and combat tracks."""
import argparse
import gzip
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

parser=argparse.ArgumentParser()
parser.add_argument('production',type=Path)
root=parser.parse_args().production
asset='PriestessGuardSet20261222'
r9=root/'SourceAssets/Characters'/asset/'Stage4AttacksR9'
stage=root/asset/'Stage5Lord'
read=lambda path: json.loads(path.read_text(encoding='utf-8-sig'))
receipt=read(stage/'published.json')
formal=read(stage/'Closeout/Formal.json')
reference=read(stage/'Closeout/R9.json')
assets=formal['assets']
data=dict(issues=list(formal['issues'])+list(reference['issues']),files=[],bytes=0,
          counts=Counter(row['kind'] for row in assets.values()),strikes={},texture_sizes=Counter())
def check(condition,message):
    if not condition:
        data['issues'].append(message)
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
for item in receipt['published']:
    p=item['path']
    path=Path(receipt['destination'])/p
    digest=sha(path)
    size=path.stat().st_size
    check(size==item['size'] and digest==sha(Path(receipt['source'])/p),'hash or size '+p)
    data['files'].append(dict(name=p,bytes=size,sha256=digest))
    data['bytes']+=size
    key=p[:-7]
    check(key in assets and assets[key]==reference['assets'].get(key),'UE settings '+p)
    v=assets[key]
    if v['kind']=='Texture2D':
        suffix=key.split('_')[-1]
        data['texture_sizes'][str(v['size'][0])]+=1
        fmt={'BaseColor':'TC_DEFAULT','NormalDX':'TC_NORMALMAP'}.get(suffix,'TC_MASKS')
        check(v['stream'] and v['srgb']==(suffix=='BaseColor') and fmt in v['compression'] and 'NO_MIPMAPS' not in v['mips'],key)
state=read(r9/'States.json')
mesh=assets['Guard/Mesh/SK_PG_Guard_Halberd']
for key,frames in state['frames'].items():
    v=assets['Guard/Animations/A_PG_'+key]
    check(v['skeleton']==mesh['skeleton'] and abs(v['length']*60-frames)<.001 and v['root_motion']==(key in state['root_motion']), key)
def tracks(name):
    with gzip.open(r9/'Anim60'/(name+'.json.gz')) as f:
        return json.load(f)['tracks']
def endpoint(a,b,i,j):
    keys=(a.keys() & b.keys())-{'root'}
    def diff(k):
        ta,tb=a[k][i],b[k][j]
        x,y=ta[3:7],tb[3:7]
        cos=abs(sum(v*w for v,w in zip(x,y)))/math.sqrt(sum(v*v for v in x)*sum(w*w for w in y))
        return math.dist(ta[:3],tb[:3]),math.degrees(2*math.acos(min(1,cos)))
    return dict(shared=len(keys),max_cm=max(diff(k)[0] for k in keys),max_degrees=max(diff(k)[1] for k in keys))
for key,info in state['attacks'].items():
    a=tracks(key)
    src=read(r9/'Attacks'/(key+'_path.json'))
    t=src['trajectory_y_cm']
    check(len(t)==len(src['points_cm'])==info['frames']+1 and src['fps']==60,key+' samples')
    check(abs(t[-1]-info['distance_cm'])<.01 and all(y>=x-.001 for x,y in zip(t,t[1:])),key+' travel')
    if 'root' in a:
        check(max(abs(x-y[1]) for x,y in zip(t,a['root']))<.01,key+' root curve')
    data['strikes'][key]=dict(start=endpoint(a,tracks(info['entry']),0,info['entry_frame']),
        finish=endpoint(a,tracks(info['exit']),-1,info['exit_frame']),travel_cm=t[-1])
(stage/'Closeout/Manifest.json').write_text(json.dumps(data,indent=2),encoding='utf8')
del data['files']
print(json.dumps(data))
raise SystemExit(bool(data['issues']))
