from pathlib import Path
import os,sys,json,numpy as np,runpy
Z=Path(__file__).resolve().parent;O=Path(os.environ['S12K_WORK']);A=Path(os.environ['S12K_ART'])
sys.path.insert(0,str(Z.parent))
import field as sdf
sdf.O=O
from hand import *

import hand,contact,boxcheck
hand.sk=read(O/'final_skin.json')
def source07(k,bank='R1'):
 return source(k,bank.replace('R2/','Installed/'))
hand.source=source07
if sys.argv[1:]==['sweep']:
 for py in ('handoff','sprint_skin'):runpy.run_path(str(Path(__file__).resolve().parents[1]/(py+'.py')),run_name='__main__')
 sys.exit()
if not (O/'bolt_field.npz').exists():
 data=read(A/'game.json');tri=np.array(data['triangles'])[np.array(data['motion'])=='bolt']
 ids,t=np.unique(tri,return_inverse=True);sdf.build('bolt',np.array(data['positions'])[ids],t.reshape(-1,3),.053)
db={};hs={n:Skin(n,True)for n in [1,5,8]}
print('Skin',hs[1].count)
allkeys=contact.keys+[k for k in contact.allkeys if k not in contact.keys]
for fam in sys.argv[1:] or families:
 bank={};db[fam]=bank
 for k in allkeys:
  a=source07(k,'R2/'+fam)
  h=hs[1 if k in contact.keys or k in ['fire','fire_ads','semi_on','semi_off','jog_out','sprint_in','sprint_out'] else 8]
  if k in ['reload','reload_empty','reload_ext','reload_empty_ext']:
   print(fam,k,end=' ')
   c=boxcheck.quality(a,k,fam,120,h)
   c={n:round(d,4)if isinstance(d,float)else d for n,d in c.items()}
  else:
   c=contact.scan(fam,k,a,h)
   bad={n:r[:4] for n,r in c.items() if len(r)>3 and r[0]<-.03}
   if bad:print('OVERLAP',fam,k,bad)
  if k.startswith('reload_empty') or k in ['draw_first','fire','fire_ads']:
   bidx=names.index('WPN_bolt')
   change=a[:,bidx,:3]-source07('idle','R2/'+fam)[0,bidx,:3]
   v=h.at(a)-change[:,None]*100
   d=field('bolt')(v);i,j=np.unravel_index(d.argmin(),d.shape)
   c['moving_bolt']=[round(float(d.min())*10,3),int((d.min(1)<-.05).sum()),int(i),str(h.group[j])]
   if d.min()<-.05:print('BOLT',fam,k,c['moving_bolt'])
  bank[k]=c
  (O/'contact_final.json').write_text(json.dumps(db,indent=1),'utf8')
 print('DONE',fam,flush=True)
