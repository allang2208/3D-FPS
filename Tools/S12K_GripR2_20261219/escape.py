"""Hand-open motion in fore-end space, reversible as a return path."""
from grasp import *
def rotlerp(a,b,w):return a@R.from_rotvec(R.from_matrix(a.T@b).as_rotvec()*float(w)).as_matrix()
def build(f):
 N=48;hold=np.load(O/('contact_'+f+'.npz'));fit=Grasp(f,4)
 a=track('super_sprint_in')[17:18]
 p,r,_,lr=chain(a)
 free={'pos':np.array([18.85,20.4,-10.2]),'rot':local(p,r)[1][0],**{n:lr[n][0] for n in fingers}}
 fit.desired=[];fit.fields=[field(f)] if f=='drum' else [field('fore')]+([] if f=='base' else [field(f)])
 full=Grasp(f,1);full.desired=[]
 path={k:[]for k in hold.files}
 def add(rec):
  for k in path:path[k].append(rec[k])
 add(hold)
 x=np.zeros(3+3*len(fit.names));prev=x.copy()
 for i in range(1,N+1):
  t=i/N
  w=ramp(t,0.,1.)
  if f=='drum':
   target=hold['pos']+np.array([5.,-.4,-.12])*w
   rt=hold['rot']
  else:
   # Slide with the rail first. Open the fingers and pass outside before the shoulder pulls back.
   outward=ramp(t,.17,.97);down=ramp(t,0.,.71)
   tilt=5. if f=='canted' else 0.
   dist=7.65 if f=='base' else 6.25 if f=='angled' else 7.2
   target=hold['pos']+np.array([tilt*down,0.,-dist*down])
   target=target*(1-outward)+free['pos']*outward
   rt=rotlerp(hold['rot'],free['rot'],ramp(t,.3,1.))
  for obj in [fit,full]:
   obj.margin=.075+.23*np.sin(t*np.pi)**1.25
   obj.anchor=target;obj.orient=rt
   obj.lr={n:rotlerp(hold[n],free[n],ramp(t,0.,.92) if f!='drum' else .18*w) for n in fingers}
  def loss(z,model,c):
   reg=np.ones_like(z)*.12;reg[:3]=.78
   value,grad=model.cost(z,c)
   return value+np.dot(reg*(z-prev),z-prev),grad+2*reg*(z-prev)
  if i==N:x[:]=0.
  else:
   for obj,c,steps in [(fit,6.,25),(full,38.,27)]:
    res=minimize(loss,x,args=(obj,c),jac=True,method='L-BFGS-B',bounds=[(-3.6,3.6)]*3+[(-2.2,2.2)]*(len(x)-3),options=dict(maxiter=steps,maxcor=9))
    x=res.x
  prev=x.copy();p,r=fit.pose(x)
  add(dict(pos=p[hh],rot=r[hh],**{n:r[parents[n]].T@r[n] for n in fingers}))
 np.savez(O/('exit_'+f+'.npz'),**{k:np.array(ar) for k,ar in path.items()})
 print(f,'sweep',np.round(np.max(length(np.diff(path['pos'],axis=0))),2),flush=True)
if __name__=='__main__':
 for f in sys.argv[1:] or families+['drum']:build(f)
