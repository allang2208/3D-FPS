from motion import *
def measure(a,k,fam,h,rate=1):
 p,r,_,_=chain(a);v=h.skin(p,r)
 def mm(n,pts):return np.min(field(n)(pts),axis=1)*10.
 d={'wood':mm('fore',v),'body':mm('body',v)}
 if fam!='base':d['grip']=mm(fam,v)
 if 'drum' in k:
  q,w=local(p,r,mag);localv=(v-q[:,None])@w
  d['drum']=mm('drum',localv)
  if 'empty' in k:
   j=np.arange(24*rate,45*rate);x,y=local(p,r,hh)
   handv=(v[j]-x[j,None])@y[j]
   mount=inv(y[45*rate])@w[45*rate]
   point=inv(y[45*rate])@(q[45*rate]-x[45*rate])
   d['incoming']=np.ones(len(v))*50.;d['incoming'][j]=mm('drum',(handv-point)@mount)
   d['drum'][44*rate+1:45*rate]=50.
 else:d['drum']=mm('drum',v-np.array([.0082858,14.28387165,-5.2658572]))
 report={}
 for n,t in d.items():
  bad=np.where(t<-.5)[0]
  report[n]=[round(-float(t.min()),2),len(bad),int(np.argmin(t))]
  if len(bad):print(n+':%gmm '%report[n][0],','.join(str(x[0])+'-'+str(x[-1]) for x in np.split(bad,np.where(np.diff(bad)>1)[0]+1))[:66],end='; ')
 for n in [hh,'lowerarm_l','upperarm_l','lowerarm_twist_01_l']:
  delta=R.from_matrix(inv(r[n][:-1])@r[n][1:]).magnitude()*57.29578*rate
  report[n]=[round(float(delta.max()),1),int(delta.argmax())]
  if delta.max()>24.:print(n,report[n],end='; ')
 print('',flush=True)
 return report
if __name__=='__main__':
 hand=Skin(4,True)
 for fam in sys.argv[1:] or families:
  for k in ('super_sprint_in','super_sprint_out','reload_drum','reload_empty_drum'):
   print(fam,k,end=' ');measure(make(fam,k),k,fam,hand)
