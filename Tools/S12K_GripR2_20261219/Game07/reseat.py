from pathlib import Path
import os,sys,json,numpy as np,runpy
Z=Path(__file__).resolve().parent;O=Path(os.environ['S12K_WORK']);A=Path(os.environ['S12K_ART'])
sys.path.insert(0,str(Z.parent))
import field as sdf
sdf.O=O
from hand import *

import motion as m
from motion import blend,ease
import hashlib
def patch(a,k,fam,hz):
 p,r,lp,lr=chain(a)
 orig,ori=local(p,r)
 q,Q=local(p,r,mag)
 f=np.arange(len(a))*60./hz
 ext=k.endswith('_ext')
 kind='ext' if ext else 'factory';hold=np.load(O/('hold_'+kind+'.npz'))
 empty='empty' in k;pickup=int((47 if empty else 55)*hz/60)
 def gate(a,b,c,d):return ramp(f,a,b)*(1-ramp(f,c,d))
 # Follow a separate incoming box, never interpolate its position from the discarded one.
 joint=ori[pickup].T@Q[pickup]
 offset=ori[pickup].T@(q[pickup]-orig[pickup])
 Q[:pickup]=ori[:pickup]@joint
 q[:pickup]=orig[:pickup]+vec(ori[:pickup],offset)
 end=96 if empty else 81
 out=110 if empty else 96
 path=np.load(O/('peel_'+kind+('_angled' if fam=='angled' else '_std')+'.npz'))
 pose={n:m.interp(path[n],np.clip((f-end)/8,0,1))for n in path.files}
 target=q+vec(Q,pose['pos'])
 orient=Q@pose['rot']
 w=gate(4,15,end+7,out)
 hp=blend(orig,target,w);hr=blend(ori,orient,w)
 # Guide the incoming box around the other box until the source handoff.
 safe=gate(17,25,44 if empty else 49,47 if empty else 55)
 hp+=vec(r[root].transpose(0,2,1),vec(r[root],np.array([1.,0.,0.])))*(safe*(4.3 if fam=='angled' else 1.92))[:,None]
 # Peel the fingers and wrist clear before crossing under the well.
 if not empty:
  hp[:,0]+=4.6*gate(86,91,94,99)
 if empty:
  hp[:,2]-=12.6*gate(99,105,111,117)+13.4*gate(135,142,146,152)
  hp[:,0]-=3.56*gate(108,115,131,139)+.91*gate(127.,131.,135.,141.)
 for n in fingers:lr[n]=blend(lr[n],pose[n],gate(5,15,end+7,out))
 wp=p[root]+vec(r[root],hp)
 # Use the same arm lengths, pole, wrist axes and twist chain as the installed donor.
 bias=p['lowerarm_l']-p['upperarm_l'];axis=unit(p[hh]-p['upperarm_l'])
 pole=unit(bias-axis*(bias*axis).sum(1)[:,None])
 m.stable_arm(p,r,lp,lr,'l',wp,r[root]@hr,pole,np.zeros_like(hp))
 result=pack(a,lp,lr)
 for n in left:a[:,names.index(n)]=result[:,names.index(n)]
 return a
def author(fam,k):
 hz=m.rate(k)
 if k in ('semi_on','semi_off','fire','fire_ads','sprint_in','sprint_out','jog_out'):hz=240
 if k=='jog_loop' and fam!='base':hz=120
 a=track(k)
 if hz>=120:a=m.upsample(a)
 if hz>=240:a=m.upsample(a)
 a=m.route(a,k,fam,hz)
 if k.startswith('reload') and 'drum' not in k:a=patch(a,k,fam,hz)
 return a,hz
def run(families,quick=False):
 db=read(O/'catalog.json');done={}
 for f in families:
  bank=db[f];out=[];done[f]=dict(bank,clips=out)
  for c in bank['clips']:
   k=c['key']
   if quick and k not in ['reload','reload_empty','reload_ext','reload_empty_ext']:continue
   if f!='base' and not (k=='jog_loop' and f in ['angled','vertical','canted','tactical_vertical','prism']) and k not in ['reload','reload_empty','reload_ext','reload_empty_ext','semi_on','semi_off','fire','fire_ads','sprint_in','sprint_out','jog_out']:continue
   if k=='super_sprint_loop':continue
   data,hz=author(f,k);file=O/'Tracks'/f/(k+'.npz');file.parent.mkdir(exist_ok=True,parents=True)
   np.savez(file,pos=data[:,:,:3].astype('<f'),rot=data[:,:,3:7].astype('<f'),scl=data[:,:,7:10].astype('<f'),fps=np.array([hz],dtype='<i4'))
   out.append(dict(c,file=file.relative_to(O).as_posix(),keys=len(data),sha256=hashlib.sha256(file.read_bytes()).hexdigest()))
  print('bank',f,len(out),flush=True)
 if not quick:(O/'changes.json').write_text(json.dumps(done,indent=1),'utf8')
if __name__=='__main__':run(families)
