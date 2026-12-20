"""Reconstruct the UE grip-space wrist, finger override and shoulder rebasing on the pressed-in sprint path."""
from hand import *
def tween(a,b,u):
 w=u[:,None,None]
 c=a+(b-a)*w
 c[:,:,3:7]=unit((1-w)*a[:,:,3:7]+w*np.where((a[:,:,3:7]*b[:,:,3:7]).sum(2,keepdims=True)<0,-1.,1.)*b[:,:,3:7])
 return c
def at(key,t):
 x=np.clip(t*120.,0,len(key)-1);i=x.astype(int)
 return tween(key[i],key[np.minimum(i+1,len(key)-1)],x-i)
def fit(a,b,w,release):
 mixpose=tween(a,b,w)
 if release:
  ii=[names.index(k) for k in fingers]
  mixpose[:,ii]=b[:,ii]
 p,r,_,_=chain(mixpose)
 pa,ra,*_=chain(a);pb,rb,*_=chain(b)
 ab,ar=local(pa,ra);bb,br=local(pb,rb)
 x=bb if release else ab+(bb-ab)*w[:,None]
 rot=br if release else mix(ar,br,w)
 # All arm vertices are treated in wrist space, then carried by the exact grip frame.
 return (skin.skin(p,r,hh)@inv(rot))+x[:,None]
def smooth(t):
 t=np.clip(t,0.,1.)
 return t*t*(3-2*t)
summary={}
for fam in families:
 a,b,c=[source(k,'R2/'+fam) for k in ('sprint_loop','super_sprint_in','super_sprint_loop')]
 row={}
 for phase in ('release','lift'):
  release=phase=='release'
  best={};total=0
  skin=Skin(1 if release else 8,True)
  for weight in [.36,.67,1.]:
   t=np.arange(34)/120 if release else np.arange(34,73)/120
   if release:
    v=fit(at(a,(.75+t)*(.70+.12*weight)),at(b,t*1.08),smooth(t/.28),True)
   else:
    pt,tt=np.meshgrid(np.arange(24)/48,t,indexing='ij')
    t=tt.ravel();v=fit(at(b,t*1.08),at(c,pt.ravel()+t*(.62+.1*weight)),smooth((t-.425)/.175),False)
   total+=len(v)
   for n in (['fore','drum','body']+([fam] if fam!='base' else [])):
    d=field(n)(v-[.0082858,14.28387165,-5.2658572] if n=='drum' else v)
    error=float(-d.min()*10)
    if n not in best or error>best[n]['depth_mm']:
     best[n]=dict(depth_mm=round(error,4),stride=weight,index=int(np.argmin(d.min(1))))
  row[phase]=dict(frames=total,peak=best)
  print(fam,phase,round(max(m['depth_mm'] for m in best.values()),2),flush=True)
 summary[fam]=row
 (O/'sprint_skin.json').write_text(json.dumps(summary,indent=1),'utf8')
