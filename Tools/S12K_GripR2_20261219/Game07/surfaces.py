from pathlib import Path
import os,sys,json,numpy as np,runpy
Z=Path(__file__).resolve().parent;O=Path(os.environ['S12K_WORK']);A=Path(os.environ['S12K_ART'])
sys.path.insert(0,str(Z.parent))
import field as sdf
sdf.O=O
from hand import *

raw=read(A/'game.json')
old=read(P/'SourceAssets/Saiga12KClosure20261018/Authoring/active_ue_gun.json')
def part(j,mask):
 t=np.array(j['triangles'])[np.isin(j['parts'],mask)]
 ids,tri=np.unique(t,return_inverse=True)
 return np.array(j['positions'])[ids],tri.reshape(-1,3)
def compose(n,new,retain,h):
 a,b=part(raw,new)
 if retain:
  x,t=part(old,retain)
  b=np.vstack([b,t+len(a)]);a=np.vstack([a,x])
 sdf.build(n,a,b,h)
for f in ['drum']+families[1:]:
 j=read(O/(f+'.json'))
 sdf.build(f,np.array(j['positions']),np.array(j['triangles']),.066 if f=='drum' else .05)
compose('fore',['Handguard'],['GasTube'],.05)
compose('body',['Body','Safety','Fasteners','Bolt','ReceiverInterior'],['ReceiverCover','MagRelease','Trigger','RearGrip'],.11)
v,t=part(raw,['Magazine'])
sdf.build('factory',v-np.array([.0082858,14.28387165,-5.2658572]),t,.06)

j=read(Q/'Saiga12KClosure20261018/Authoring/ext12.json')
x=np.array(j['positions']);print(x.min(0),x.max(0))
sdf.build('ext',x-[.0082858,14.28387165,-5.2658572],np.array(j['triangles']),.061)
