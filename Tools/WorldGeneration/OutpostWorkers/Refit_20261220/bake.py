from motion import *
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Slerp
def axes(D,P,s):
 D=nor(D);x=s*D;y=-s*nor(P-D*(D*P).sum(-1,keepdims=True))
 return np.stack([x,y,np.cross(x,y)],axis=2)
flat=np.r_[np.tile([-24,-19,-5],4),np.zeros(9)]
casual=np.r_[np.tile([6,8,4],4),np.zeros(9)]
def work(k,poses,c,T,s):
  def handle(n,grip,rad):
    ts=T[n];A=nor(ts[:,:3,2]);B=nor(ts[:,:3,0])
    if n=='BattleAxeSM':A=nor(A+B*(.039 if s>0 else .093))
    C=ts[:,:3,3]+np.einsum('nij,j->ni',ts[:,:3,:3],vec(grip))
    angle={'BattleAxeSM':(0 if s>0 else 18),'HammerSM':16,'PickaxeSM':(0 if s>0 else 16)}.get(n,0)
    return arms_for_handle(poses,s,C,A,B,rad,deg=angle,low=n=='HammerSM')
  if k in ('ChopTree','SplitLog'):
    return handle('BattleAxeSM',[-4.73,0,-25.25] if s>0 else [-3.95,0,-11.48],2.82 if s>0 else 2.65)
  if k=='PickaxeMine':
    return handle('PickaxeSM',[-1.12,0,-26.5] if s>0 else [-1.16,0,-9.],1.99 if s>0 else 1.55)
  if k=='SawLog':return handle('CrosscutSawSM',[-83,0,24.4 if s>0 else 37.2],2.25)
  if k=='ChiselStone':
    if s>0:return handle('ChiselSM',[0,0,.1],1.23)
    return handle('HammerSM',[0,0,1.6],1.68)
  N=len(poses)
  up=np.tile([0.,0.,1.],(N,1))
  if k=='CarryStone':
    d=T['CarriedStoneSM'][:,:3,3]
    C=d+[s*25,-5,-12.52]
    D=np.tile([-s*.65,.760,0],(N,1))
    return simple(poses,s,C,axes(D,up,s),flat)
  if k=='CarryLog' and s<0:
    d=T['CarriedLogSM'][:,:3,3]
    C=d+[-6.3,20.,-10.94]
    D=np.tile([.62,.78,-.02],(N,1))
    angle=np.r_[np.tile([-16,-11,2],4),[3.,-12.,-11.,5.,-4.,0.,0.,0.,0.]]
    return simple(poses,s,C,axes(D,up+[.26,-.04,0],s),angle)
  return free(k,poses,c,s)
def free(k,poses,c,s):
  N=len(poses);t=np.linspace(0,1,N)
  side='l' if s>0 else 'r'
  tag=I['hand_'+side]
  S=poses[:,I['upperarm_'+side],:3,3];P=poses[:,1,:3,3]
  mids=poses[:,I['lowerarm_'+side],:3,3]
  W=poses[:,tag,:3,3].copy()
  if c is None:grad=np.zeros_like(W)
  else:
    v=c[:,20 if s>0 else 21]
    grad=(v-v.mean(0))*[.35,.38,.32]
  if k in ('Idle','Walk','CarryLog'):
    if k=='Idle':
        W=P+[s*30.8,8,4]+grad
        W[:,2]=S[:,2]-47.5
    else:
        W[:,0]=P[:,0]+s*np.maximum(s*(W[:,0]-P[:,0]),30.8)
        W[:,1:]+=grad[:,1:]
    D=nor(W-S+vec([s*1,12.,4.]))
    orient=axes(D,np.tile([-s,0.,-.1],(N,1)),s)
    angles=casual
  elif k.startswith(('Board','Alight')):
    hold=t if k.startswith('Board') else (1-t)
    end=smooth((hold-.70)/.30)
    lift=smooth(hold/.22)
    speed=np.sin(np.pi*hold)
    W=P+np.stack([s*(30.8+2*speed),8+32*lift,4+27*lift],axis=1)+grad*speed[:,None]
    W[:,2]=S[:,2]-47.5+lift*25+15.*speed+11.*(speed**5)+3.*np.exp(-((hold-.60)/.09)**2)+grad[:,2]*speed
    W=blendv(W,end,P+[s*15.,29.,34.])
    D=nor(W-S+vec([0,11.,3.]))
    D=blendv(D,lift,vec([-s*.22,.93,-.12]))
    orient=axes(D,np.tile([-s,0.,-.20],(N,1)),s)
    angles=casual
  else:
    drive=k=='DriveWagon'
    W=P+([s*15.,29.,34.] if drive else [s*16.,32.,29.])+grad
    D=np.tile([-s*.22,.93,-.12],(N,1))
    orient=axes(D,np.tile([-s,0.,-.2 if drive else -.75],(N,1)),s)
    angles=np.array(G['1.55'][:21]) if drive else casual
  return simple(poses,s,W,orient,angles)
def setup_carry(k,poses,c,T):
 if k=='CarryStone':
    ts=T['CarriedStoneSM']
    d=clip(k);z=d[:,I['pelvis'],:3,3]
    ts[:,:3,3]=z+[0,38,32]+(c[:,[20,21]].mean(1)-c[:,[20,21]].mean((0,1)))*.28
 if k=='CarryLog':
    ts=T['CarriedLogSM']
    S=poses[:,I['upperarm_r'],:3,3]
    dr=(c[:,21]-c[:,21].mean(0))*.24
    for i,a in enumerate(ts):
        a[:]=frame(S[i]+[-8.,6.,19.87]+dr[i],[0.,40.,6.8+dr[i,2]],[1.20,.56,.56])
def apply(k,poses,c,T):
  N=len(poses)
  setup_carry(k,poses,c,T)
  if k in ['ChopTree','SplitLog','PickaxeMine']:
    from scipy.ndimage import maximum_filter1d
    ts=next(iter(T.values()))
    for step in range(3):
        X,E,H,angles,errs=work(k,poses,c,T,-1)
        if errs.max()<.01:break
        d=nor(X-poses[:,I['upperarm_r'],:3,3])
        ts[:,:3,3]-=d*filt(maximum_filter1d(errs,5,mode='wrap'),1.5,mode='wrap')[:,None]*1.15
  for s in [1,-1]:
    X,E,H,angles,errs=work(k,poses,c,T,s)
    # After selecting a continuous pole path, smooth high-frequency elbow jitter.
    side='l' if s>0 else 'r';tag=I['hand_'+side]
    for i,m in enumerate(poses):
        ang=angles
        if k.startswith(('Board','Alight')):
            tf=i/(N-1);hold=tf if k.startswith('Board') else 1-tf
            ang=ang+(np.array(G['1.55'][:21])-ang)*smooth((hold-.72)/.28)
        if k.startswith(('Board','Alight')):
            # The donor shoulder passes the opposite pole while climbing.
            # Use a continuous rest-transport frame around the clavicle pivot.
            a=I['upperarm_'+side]
            ids=below(a)
            rest=b.rest[ids].copy()
            rest[:,:3,3]+=m[a,:3,3]-b.rest[a,:3,3]
            m[ids]=rest
        prep_arm(m,s,X[i],E[i],H[i],ang)
    M=poses[:,tag];L=poses[:,I['lowerarm_'+side]]
    v=nor(M[:,:3,3]-L[:,:3,3])
    w=nor(poses[:,I['middle_01_'+side],:3,3]-M[:,:3,3])
    wrist=np.degrees(np.arccos(np.clip((w*v).sum(1),-1,1)))
    rotstep=np.degrees(R.from_matrix(H[1:]@H[:-1].transpose(0,2,1)).magnitude())
    print(k,side,'reach %.1f wrist %.1f f%d step %.1f f%d'%(np.max(errs),wrist.max(),wrist.argmax(),rotstep.max(),rotstep.argmax()),flush=True)
def process(k):
 poses,c=make_body(k)
 T=prop_anchors(k,poses,c) if k in jobs else {}
 apply(k,poses,c,T)
 if not k.startswith(('Board','Alight')):
    off=poses[-1,0,:3,3]-poses[0,0,:3,3]
    poses[-1]=poses[0];poses[-1,:,:3,3]+=off
    for ts in T.values():ts[-1]=ts[0];ts[-1,:3,3]+=off
 np.savez('pose_'+k+'.npz',pose=poses,**T)
if __name__=='__main__':
 for k in sys.argv[1:] or [*jobs,'Idle','Walk','DriveWagon','SitTavern','BoardWagonL','BoardWagonR','AlightWagonL','AlightWagonR']:
    process(k)
