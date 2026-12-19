"""Hand-authored view performance, driven by project-space contact poses and timing accents."""
from poses import *
from pulse import motion
from scipy.ndimage import gaussian_filter1d
from scipy.interpolate import CubicSpline
A=np.load(out/'pads.npz');old=A['p'];poses=A['m']
pr=old[0,RI].copy();pl=old[0,LI].copy();pc=old[1,LI].copy()
tip_l=idle['hand_l'][0]
tip_c=transform(closed['hand_l'][0][None],poses[1,4])[0]
tip_r=np.array([1.3,27.,-16.4])
mid=np.array([1.,30.,-14.5])
inv_c=invert(poses[1,4])
def ease(a,b,x):
    t=np.clip((x-a)/(b-a),0,1)
    return t*t*(3-2*t)
def swivel(a,b,v):
    return Rotation.from_rotvec(Rotation.from_matrix(b@a.T).as_rotvec()*v).as_matrix()@a
def make(t):
    def C(*p):
        a=np.asarray(p,'d')
        return Curve(a[:,0],a[:,1:])(np.clip(t,a[0,0],a[-1,0]))
    pv=C((0,0,0,0),(3,.58,-1.18,-.45),(7,1.15,-2.35,-.97),(13,3.72,.23,.07),
         (19,2.96,2.3,2.44),(24,2.26,2.03,2.19),(32,2.68,2.44,1.82),
         (40,2.18,3.75,2.5),(51,1.36,4.72,3.35),(61,1.07,4.64,3.46),
         (66,.85,4.38,3.33),(70,.36,3.38,2.19),(72,1.51,4.54,3.96),
         (75,.87,4.12,3.19),(79,1.12,4.19,3.29),(84,1.53,3.94,2.12),
         (91,2.87,.17,-1.55),(95,1.02,-1.10,-1.14),(99,-.31,.69,.26),
         (104,.23,-.17,-.22),(111,-.022,.08,.057),(119,0.,0.,0.),(126,0.,0.,0.))
    angles=C((0,0,0,0),(3,-2,-2.5,-2),(7,-3.,-2.9,1.64),
         (10,-1.6,6.,7),(16,9,33,32),(20,13.5,41,39),(25,11.1,39.,36.1),
         (32,13,41.8,38.5),(42,17.2,45.,37.),(51,18.8,47.6,37.7),(61,18.1,47.,37.05),
         (67,16.8,45.5,36.3),(70,14.8,43.55,35.1),(72,19.5,48.9,38.7),
         (75,16.2,45.6,36.6),(79,17.5,46.1,37.5),(84,15.3,41.3,39.2),
         (87,12,35.2,34.4),(92,3.4,11.5,10.3),(96,-3.4,-3.2,-4.16),
         (101,1.35,1.15,1.45),(106,-.56,-.38,-.44),(112,.10,.07,.10),(122,0,0,0))
    q=r('xyz',angles);body=M(q,pv+mid-q@mid)
    lens=C((0,0,0,0),(6,-.57,.25,.23),(15,.3,-.34,-.58),(21,-.74,.12,.66),(24,-.52,.17,.42),
           (33,-1.32,.41,.21),(48,-2.23,.82,.49),(55,-2.38,.86,.61),(64,-2.19,.76,.51),
           (70,-2.76,.84,.62),(72,-2.94,.62,.29),(74,-.99,.23,-.17),
           (77,-2.29,.6,.31),(81,-1.81,.48,.53),(87,-1.43,.17,.32),
           (93,-1.94,-.25,-.17),(98,.13,.11,.19),(104,-.22,-.10,-.16),(110,.042,.04,.04),(119,0,0,0))
    cam=cam0[0,5]@M(r('xyz',lens))
    homepose=body@rest
    prv=homepose.copy()
    if t>12:
        anchor=base12
        u=t-12
        prv=anchor@M(r('xyz',[u*2.4,-u*4.2,u*5.7]),[.20*u,.26*u,-1.72*u-.068*u*u])
        if t>=31:prv=M(np.eye(3)*1.e-5,[0,0,-80])
    pos=C((0,-2,-1,-21.2),(26,-2.3,0.3,-21.45),(35,-2.3,.45,-21.1),
          (42,-2.4,-1.85,-16.25),(48,-.54,-.35,-12.3),(54,.06,.12,-11.36),
          (60,-.13,-.02,-10.73),(64,0,0,-10.28),(67,0,0,-8.03),(70,0,0,-3.38),
          (72,0,0,0),(126,0,0,0))
    tilt=C((0,-4,-14,12),(32,-4,-14,12),(42,-10,-8,8.4),(51,-2.25,-2.5,2.2),(56,-.78,.44,.94),(63,0,0,0))
    nxt=homepose@M(r('xyz',tilt),pos)
    if t<29:nxt=M(np.eye(3)*1.e-5,[0,0,-80])
    mx=np.stack([body,body,body,prv,nxt,cam])
    # Carry frame and skin share the exact same matrix until the hand opens.
    u=C((0,-5,-9,-21),(30,-5,-9,-21),(64,0.,0.,-10.28),(67,0.,0.,-8.03),
        (70,-.59,-.30,-6.59),(72,-.68,.12,-6.31),(74,-1.03,.01,-6.63),
        (78,-2.42,-.24,-8.11),(82,-3.12,.75,-8.63),(89,-2.6,1.33,-6.23),(97,0,0,-4.2))
    if t<=67:u=pos
    elif t<=87:
        u=C((67,0,0,-8.03),(69,.0,.025,-7.41),(71,0,.08,-6.84),(72,0,.09,-6.60),
            (74,0,.10,-6.89),(77,.0,.2,-8.06),(80,-.45,.42,-9.23),(84,-2.8,1,-8.66),(87,-2.77,1.2,-7.2))
    holder=homepose@M(r('xyz',tilt),u)
    mat=holder@inv_c
    # Authored intervening arcs keep the free hand clear of the silhouette.
    uL=transform(tip_l[None,:],body)[0]
    uC=transform(tip_c[None,:],mat)[0]
    if t<=42:
        alpha=ease(3,24,t)
        beta=ease(2,23,t)
        wrist=(1-beta)*uL+beta*np.array([-20.5,26.5,-33.4])
        wrist+=np.array([-3.65,.93,-1.55])*np.sin(beta*np.pi)
        wrist=wrist*(1-ease(14,26,t))+uC*ease(14,26,t)
    else:
        alpha=1-ease(83,101,t);beta=ease(86,103,t)
        wrist=uC*(1-beta)+uL*beta+np.sin(beta*np.pi)*np.array([-4.8,4.1,-.84])+np.array([-2.76,-5.35,-6.56])*ease(75,87,t)*(1-ease(90,99,t))
    if t<14:
        wrist+=q@np.array([.00,2.55,.55])*ease(0,4,t)*(1-ease(5,14,t))
    # Rebase both project poses in a common orientation before slerp.
    qid=idle['hand_l'][1];qc=poses[1,4,:3,:3]@closed['hand_l'][1]
    relative=qc@qid.T
    ql=swivel(q,mat[:3,:3]@relative,alpha)
    shaped=((pl-tip_l)*(1-alpha)+(pc-tip_c)@relative*alpha)@ql.T
    l=shaped+wrist
    # A slight splay on the way out, with the hand following through in screen space.
    opening=ease(65,74,t)*(1-ease(83,94,t))
    if opening>0:
        # Soft spread about each metacarpal as the left hand peels off.
        v=transform(l,invert(holder))
        x,y,z=v.T
        factor=ease(64,70,t)*(1-ease(83,95,t))
        v[:,0]+=factor*(.83*ease(-1.,1.65,x)-.67*ease(-.12,-1.9,x))
        v[:,1]+=factor*.36*ease(-1.,2.,y)
        v[:,2]-=opening*(.16*ease(0.,3.,z))
        l=transform(v,holder)
    # Swing each forearm about its actual wrist pivot. Never turn the shoulder with the camera.
    def arm(x,piv,ids,el,direction,amount,proximal):
        axis=unitv(el-piv)
        target=unitv(direction)
        offset=Rotation.from_matrix(ch.between(axis,target)).as_rotvec()
        r0=Rotation.from_rotvec(amount*offset).as_matrix()
        y=x-piv
        d=y@axis
        a=ease(-1.1,7.5,d)*proximal
        return x+a[:,None]*(y@r0.T-y)
    l_el=np.average(l,axis=0,weights=weights[LI,1])
    r0=transform(pr,body)
    rw=q@tip_r+body[:3,3]
    r_el=q@np.array([6,3,-29])+body[:3,3]
    ldir=unitv(np.array([-10.7,-23.,-12.4])*(1-alpha)+np.array([-12,-19,-14.6])*alpha)
    l=arm(l,wrist,LI,l_el,ldir,.51,lp)
    rr=arm(r0,rw,RI,r_el,np.array([7.7,-22.,-15.7]),.86,rp)
    p=np.zeros_like(old[0]);p[LI]=l;p[RI]=rr
    if 0<t<9:
        local=transform(p[LI],invert(body))
        fac=ease(0,1.45,t)*(1.-ease(4,9,t))
        local[:,0]-=.86*fac*ease(.5,-2.6,local[:,0])
        local[:,2]-=fac*(.90+.45*ease(1,3,t))
        p[LI]=transform(local,body)
    return mx,p
def near(s,ids):
    v=weights[:,[s+j for j in [0,1,3,4,5,6]]].sum(1);return spread(v,6)[ids]
lp=near(0,LI);rp=near(26,RI)
if __name__=='__main__':
    base12=make(12)[0][3]
    data=[make(t) for t in range(127)]
    m=np.array([z[0] for z in data],'f');p=np.array([z[1] for z in data],'f')
    np.savez(out/'take.npz',p=p,m=m)
    for j in [0,3,4]:
        hits=report(p,side,invert(m[:,j]),*fields[j])
        print('raw',j,'left',(np.where(hits[:,0,0]<0)[0]),'worst',hits[:,0,0].min(),'right',hits[:,1,0].min())
    print('new gap',hits[38:78,0,0].round(2))
