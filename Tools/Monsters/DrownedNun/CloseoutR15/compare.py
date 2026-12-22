"""Compare fresh package data to baseline and the separate full mesh readback."""
from pathlib import Path
import os,json,hashlib
out=Path(os.environ['DN_LOG'])
def read(tag):return json.loads((out/(tag+'.json')).read_text(encoding='utf-8-sig'))
base,after,saved=read('Read'),read('Final'),read('Published')
checks=[]
def check(label,test):
    checks.append(dict(name=label,ok=bool(test)))
for k in ('BriarHood','DrownedNun'):
    a=base[k];b=after[k];c=saved[k]
    check(k+' all packages',not c['failed'] and c['total']==a['total']+1)
    for key in ('anim','audio','textures','materials'):
        check(k+' '+key,c[key]==a[key])
    n='SK_'+k
    for prop in ('verts','slots','skeleton','bones','rt','nanite','lod','physics'):
        check(n+' '+prop,c['mesh'][n][prop]==b['mesh'][n][prop])
    check(n+' LOD0',a['mesh'][n]['verts'][0]==c['mesh'][n]['verts'][0])
    check(n+' bindings',a['mesh'][n]['slots']==c['mesh'][n]['slots'])
    meta=[list(map(int,step.split())) for step in b['mesh'][n]['actual'].split('|')]
    check(n+' triangle progression',len(meta)==4 and meta[1][0]>meta[2][0]>meta[3][0]>0)
    check(n+' render sections',all(row[2]==len(c['mesh'][n]['slots']) for row in meta[1:]))
    check(n+' cloth and bodies',meta[0]==([19,18,6] if k=='DrownedNun' else [20,18,0]) and meta[1][-2:]==([6,0] if k=='DrownedNun' else [0,0]))
s=saved['DrownedNun']['mesh']['SM_DN_Lance']
check('Lance visual only',s['lod']==3 and not s['rt'] and not s['df'] and not s['nanite'] and not s['collision'] and s['tris']==[8102,3970,1782])
for item in read('installed'):
    path=Path(__file__).resolve().parents[4]/item['file']
    check(path.name,hashlib.sha256(path.read_bytes()).hexdigest()==item['sha256'].lower())
report=dict(passed=sum(x['ok'] for x in checks),total=len(checks),checks=checks)
(out/'proof.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print(report['passed'],report['total'],[x['name'] for x in checks if not x['ok']])
