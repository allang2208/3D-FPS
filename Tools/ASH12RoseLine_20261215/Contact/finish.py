from shape import *
tune=np.load(V/'tune.npy')
def polish(f):
 x=corrected(f);p=data[2*f]
 if f>=123:
  weight=S(133,140,f)*(1.-S(154,160,f))
  x[0]+=np.array([.74,1.79,.17])*weight
  return x
 if f<9:return x
 y=fkf(x,p)
 layers=S(12,18,f)*(1.-S(21,25,f))+S(42,51,f)*(1.-S(111,116,f))
 w=tune.copy()*layers
 # Delay the outer fingers and release in reverse. Relax the thumb while the hand is free.
 for j,offset in [(10,0.),(13,.26),(19,.65),(22,1.15),(16,.4)]:
  k=ind(j)
  a=S(12+offset,17.8+.4*offset,f)*(1-S(21.-offset*.6,24.5,f))+S(41+offset,51,f)*(1-S(111.-offset*.6,116,f))
  w[k:k+3]=tune[k:k+3]*a
  if j==16:
   w[k+2,2]+=(8.*S(9,13,f)*(1.-S(13,17,f))+12.*S(23,28,f)*(1.-S(42,48,f))+14.*S(112,116,f)*(1.-S(117,122,f)))
 # The hand approaches in camera space. Translation and palm turn are relative to the moving prop.
 x0=.14*S(53,57,f)*(1.-S(60,64,f))
 w[13,2]-=3.2*S(53,57,f)*(1.-S(60,64,f))
 w[14,2]-=2.6*S(53,57,f)*(1.-S(60,64,f))
 w[0]+=np.array([-x0,-.25*x0-.29*S(20,22,f)*(1-S(22,24,f))-.21*S(10,12,f)*(1-S(13,15,f)),0.])
 w[0]=p[26,:3,:3]@w[0]
 w[1]=p[26,:3,:3]@w[1]
 return relative(p,fkf(w,y))
if __name__=='__main__':
 keys=np.stack([polish(i) for i in range(199)])
 np.save(V/'keys.npy',keys)
 evaluate(keys,'fine')
