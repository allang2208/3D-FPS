from pathfit import *
from scipy.interpolate import PchipInterpolator
lead=PchipInterpolator([0,1,2,3,4,5,6,7,8,9,11,13],[0.,0.,.05,.18,.33,.80,1.33,1.81,2.78,2.57,.44,0.])
tail=PchipInterpolator([178,180,182,184,186,187,188,189,190,191,193,198],[0.,.15,.79,1.27,1.20,.9,.65,.45,.29,.18,.02,0.])
def corrected(f):
 x=path(f);u=data[round(f*2)]
 if f<=12 or f>=179:
  front=f<=12
  a=lead(f) if front else tail(f)
  x[0]+=[a,.32*a,0.]
  g=1.-S(3,8,f) if front else S(185,191,f)
  p=fkf(x,u)
  x[ind(16)]=vec(rz(x[ind(16)])@rz(orient(p,16,[0,0,-4.*g])))
  quiet=(1-S(1,4.5,f)) if front else S(190,193,f)
  blend=(1-S(4.25,7.5,f)) if front else S(186.5,189.,f)
  m=np.zeros_like(X)
  m[0]=[.095-.016*quiet,.025+.016*quiet,-.006*quiet]
  m[1]=[-.15-.26*quiet,.39+.05*quiet,.44-.16*quiet]
  m[12]=[-.92-1.26*quiet,-.27-.65*quiet,-.18+.59*quiet]
  m[13]=[-.055,.07,.15]
  x=relative(u,fkf(m*blend,p))
  x[12,1]+=.56*blend
  x[12,2]+=1.06*blend
  x[13,2]+=(.6+.72*(1.-quiet))*blend
 if 6<f<166:
  grip=S(7,14,f)*(1.-S(117,129,f))
  extra=S(118,132,f)*(1.-S(158,165,f))
  for j,a,b in [(27,1.15,9.45),(28,1.4,2.25),(29,-.95,-5.7),(30,-1.35,-11.)]:
   x[ind(j),1]+=a*grip+b*extra
  x[ind(19),2]+=3.5*grip
  fan=S(150,156,f)*(1-S(158,164,f))
  x[ind(28),1]+=.85*fan
  x[ind(29),1]-=.84*fan
  x[ind(30),1]-=.75*fan
  x[ind(22),2]+=1.3*grip
  for j in (10,13,19,22):
   x[ind(j),2]+=6.*extra
   x[ind(j)+1,2]+=10.*extra
  x[ind(16),1]+=13.*extra
  x[ind(17),1]+=6.*extra
  x[ind(16),2]-=4.*extra
  hand=S(10,15,f)*(1.-S(16,18,f))
  off=S(20.5,25,f)*(1.-S(27,33,f))
  for i,j in enumerate((10,13,19,22)):
   x[ind(j),2]+=(8+i*.4)*hand+19.*off
   x[ind(j)+1,2]+=6.*off
  x[0]+=u[26,:3,:3]@[-.13*grip-2.7*off,-.17*grip,0.]
 return x
if __name__=='__main__':
 keys=np.stack([corrected(i) for i in range(199)])
 np.save(V/'keys.npy',keys)
 evaluate(keys,'fit')
