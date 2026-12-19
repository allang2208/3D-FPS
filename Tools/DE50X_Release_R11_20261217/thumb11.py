"""Grip-local thumb articulation. Preserve original skin corrections before swing and pad compression."""
from common11 import *
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
RAW=np.load(w9.parent/'DE50XViewStudy_R4_20261216'/'bind.npz')['positions']*[1,-1,1]
ORIG=np.asarray(meta['v9_bind_origins'])
def axes(d,r):
    yy=unit(np.array(d));zz=unit(np.cross(r,yy));xx=np.cross(yy,zz)
    return np.stack((xx,yy,zz),axis=1)
END_FRAME=axes([.20,2.04,-2.97],[.93,1.57,-1.38])
END_LOCAL=(RAW-ORIG[51])@END_FRAME
def blend_rot(a,b,t):
    return Rotation.from_rotvec(Rotation.from_matrix(b@a.T).as_rotvec()*t).as_matrix()@a
def swing(a,b):
    return between(a[None],b[None])[0]
def local_curve(g,time):
    d=1.-g
    return smooth(135.,183.,time)*(1.-smooth(222.,251.,time)),d
def thumb(p,b,m,i,travel,adjust=(0.,0.,0.)):
    alpha,press=local_curve(travel,i)
    if alpha<=.00001:return
    # Independent metacarpal sweep, pad orientation and joint centres.
    H=inv(m[0]);q=H@b[THUMB]
    local=xform(p,H)
    contact=smooth(166.,189.,i)*(1.-smooth(214.,233.,i))
    lead=np.sin(np.pi*alpha)
    p1=np.array([-1.6,30.04,-12.77])+[0,.1*press,-.13*press]
    p2=np.array([-3.52,32.54,-9.31])+[-.23*lead,.06*press,-.15*press]
    p3=np.array([-3.38,35.0,-6.79])+[-.52*lead,.065*press,-.62*press]
    extra=np.array(adjust)
    p2+=extra*.45;p3+=extra
    aims=[p2-p1,p3-p2,np.array([.106,.99,.018-.022*press])]
    new=q.copy()
    for j,(end,orient) in enumerate(zip([p1,p2,p3],aims)):
        rot=q[j,:3,:3];goal=swing(rot[:,1],orient)@rot@Rotation.from_euler('y',[-.21,-.66,-1.125][j]).as_matrix()
        if j==2:goal=axes(orient,[-.85,0.,.54])
        new[j,:3,:3]=blend_rot(rot,goal,alpha)
        new[j,:3,3]+=alpha*(end-q[j,:3,3])
        new[j,0,3]-=lead*(.21,.73,1.39)[j]+.18*alpha*(1-contact)
    delta=new@inv(q);w=wts[:,THUMB]
    # Move the thenar web with the base. Diffuse only within the local thumb weights.
    weights=w.copy()
    for _ in range(3):weights+=.45*(W@weights-weights)
    weights=.63*w+.37*weights
    weights[:,0]*=smooth(-.73,-3.4,local[:,0])*.65
    weights[:,1]*=smooth(-.98,-2.77,local[:,0])
    ids=np.flatnonzero(weights.sum(1)>.0001)
    pp=local[ids].copy()
    for j in range(3):local[ids]+=(xform(pp,delta[j])-pp)*weights[ids,j,None]
    # Preserve volume beneath the nail and through the interphalangeal joint during pronation.
    result=xform(local[ids],inv(new[2]))
    radial=weights[ids,2]*alpha
    result[:,0]+=(result[:,0]-.11)*.12*radial
    result[:,2]+=(result[:,2]-.13)*.14*radial
    # Restore the V9 rest thumb in a nail-aligned local frame. The IP junction
    # interpolates at the web, but the pad and nail are one rigid transported surface.
    wt=smooth(.04,.89,wts[ids,51])*smooth(-1.,.73,END_LOCAL[ids,1])*smooth(0.,.95,alpha)
    raw=END_LOCAL[ids]*[.94,.87,.94]
    result+=wt[:,None]*(raw-result)
    original=local[ids].copy()
    yy=unit(ORIG[51]-ORIG[50]);src_mid=swing(END_FRAME[:,1],yy)@END_FRAME
    head=axes(aims[2],[-.85,0.,.54]);mid=swing(head[:,1],unit(aims[1]))@head
    # A continuous rest-space map through the whole proximal segment, including shared loops.
    stations=(RAW[ids]-ORIG[50])@src_mid
    prop=norm(p3-p2)/norm(ORIG[51]-ORIG[50])
    middle=(stations*[.96,prop,.96])@mid.T+p2
    pad=END_LOCAL[ids]*[.91,.91,.92]
    tip=pad@head.T+p3
    wend=smooth(-.69,.86,END_LOCAL[ids,1])
    profile=middle+(tip-middle)*wend[:,None]
    profile[:,0]-=lead*1.36*(.65+.35*wend)
    use=smooth(.218,.85,w[ids].sum(1))*smooth(-3.06,1.61,stations[:,1])
    area=np.zeros(len(p));area[ids]=use
    for _ in range(12):area+=.53*(W@area-area)
    use=smooth(.015,.94,area[ids])
    blend=smooth(.05,.99,alpha)
    local[ids]=original+(profile-original)*(use*blend)[:,None]
    skin=np.zeros(len(p));skin[ids]=smooth(.41,.87,w[ids].sum(1))*smooth(-3.,-.23,stations[:,1])*smooth(2.8,1.,stations[:,1])
    for _ in range(6):skin+=.57*(W@skin-skin)
    for _ in range(13):local+=.43*skin[:,None]*blend*(W@local-local)
    p[ids]=xform(local[ids],m[0])
    b[THUMB]=m[0]@new
def test():
    v=np.load(root11/'lever.npz')
    a=np.load(w9/'empty.npz');p=a['p'];b=a['bones'];m=a['m']
    for i in [138,156,171,184,194,201,207,216]:
        thumb(p[i],b[i],m[i],i,v['track'][i])
        y=xform(p[i,wts[:,51]>.4],inv(m[i,0]))
        target=v['flat']+v['delta']*v['track'][i];dist,k=cKDTree(target).query(y);j=dist.argmin()
        print(i,y.mean(0).round(2),y.min(0).round(2),y.max(0).round(2),'pad',dist[j].round(3),y[j].round(2),target[k[j]].round(2))
if __name__=='__main__':test()
