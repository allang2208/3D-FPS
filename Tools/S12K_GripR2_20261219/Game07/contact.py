from pathlib import Path
import os,sys,json,numpy as np,runpy
Z=Path(__file__).resolve().parent;O=Path(os.environ['S12K_WORK']);A=Path(os.environ['S12K_ART'])
sys.path.insert(0,str(Z.parent))
import field as sdf
sdf.O=O
from hand import *

from scipy.spatial.transform import Rotation
import time
keys=['idle','aim_idle','sprint_loop','super_sprint_in','super_sprint_loop','super_sprint_out','reload_drum','reload_empty_drum','reload','reload_empty','reload_ext','reload_empty_ext']
allkeys=[d['key']for d in read(O/'catalog.json')['base']['clips']]
def scan(f,k,a,h):
 p,r,_,lr=chain(a);counts={};wrist,rr=local(p,r);q,w=local(p,r,mag)
 v=h.skin(p,r)
 def record(n,d):
  ii=int(d.argmin());i,j=np.unravel_index(ii,d.shape)
  counts[n]=[round(float(d.min()*10),3),int((d.min(1)<-.05).sum()),int(i),str(h.group[j]),int((abs(d[0])<.15).sum())]
 record('fore',field('fore')(v))
 if f!='base':record('grip',field(f)(v))
 record('body',field('body')(v))
 if k in ('reload_drum','reload_empty_drum','reload','reload_empty') or k in keys[:6]:
  localv=(v-q[:,None])@w
  if not k.startswith('reload') or 'drum' in k:
   d=field('drum')(localv)
   if k=='reload_empty_drum':
    mount=Rotation.from_quat([.67276653,.73836164,.02469298,-.03996935]).as_matrix()
    x=(v[48:91]-wrist[48:91,None])@rr[48:91]
    record('incoming',field('drum')((x-[11.100711,-11.448446,-8.963085])@mount))
    d[89]=50
   record('drum',d)
  if 'drum' not in k:record('factory',field('factory')(localv))
 if len(a)>1:
  for bn in [hh,'lowerarm_l','upperarm_l','lowerarm_twist_01_l','thumb_01_l','index_01_l']:
   a0=Rotation.from_matrix(inv(lr[bn][:-1])@lr[bn][1:]).magnitude()*180/np.pi
   counts[bn]=[round(float(a0.max()),3),int(a0.argmax())]
 return counts
if __name__=='__main__':
 hs={s:Skin(s,True) for s in [1,5,12]}
 print('vertices',hs[1].count)
 report={}
 for f in sys.argv[1:] or families:
  report[f]={}
  for k in keys+[z for z in allkeys if z not in keys]:
   a=source(k,'R2/'+f)
   st=1 if k in keys[:8] else 5 if k in keys else 12
   c=scan(f,k,a,hs[st]);report[f][k]=c
   bad={n:d for n,d in c.items() if len(d)>=4 and d[0]<-.02}
   if k=='idle':print(f,k,c)
   if bad:print(f,k,bad)
   (O/'fit_live.json').write_text(json.dumps(report,indent=1),'utf8')
  print('DONE',f,flush=True)
