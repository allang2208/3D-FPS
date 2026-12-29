"""Offline form of the project's PKM left sleeve-clearance pass, around fixed hand_l."""
from skin import *
import re
I=idx
def retreat(skin,world_ue,drive,vfov=75.,aspect=16./9.,seconds=None):
    table=(base/'Source/FPSGAME/Weapons/PKMArmOpeningControls.inl').read_text()
    a=np.array([[float(x) for x in re.findall(r'(?<![a-zA-Z0-9_])(-?[\d.]+)f\b',line)] for line in table.splitlines() if '{FVector3f(' in line][:62])
    if a.shape!=(62,12):raise ValueError("Expected 3 xyz vectors + 3 weights for each shoulder point")
    ctl=[I(n) for n in ['clavicle_l','upperarm_twist_01_l','upperarm_twist_02_l']]
    parts=[j for j,n in enumerate(names) if n.endswith('_l') and n.startswith(('upperarm','lowerarm','clavicle'))]
    m=drive.copy();m[:,:3,3]*=100
    reflect=np.diag([1.,-1.,1.,1.])
    q=m@reflect
    cloud=sum(((q@world_ue[:,i])[:,None,:,:]@np.column_stack([a[:,u*3:u*3+3],np.ones(len(a))])[None,:,:,None])[:,:,:3,0]*a[None,:,9+u:10+u] for u,i in enumerate(ctl))
    wrist=(q@world_ue[:,I('hand_l')])[:,:3,3]
    bot=np.array([0.,np.tan(np.radians(.5*vfov)),1.]);bot/=np.linalg.norm(bot)
    left=np.array([1.,np.tan(np.radians(.5*vfov))*aspect,0.]);left/=np.linalg.norm(left)
    def depth(v):
        z=np.clip((v[:,1]+2)/6,0,1);fade=z*z*(3-2*z)
        eb=np.maximum(0,v@bot+1.5)*fade;el=np.maximum(0,v@left+1.2)*fade
        return eb*el/np.sqrt(eb*eb+el*el+1.e-8),eb,el
    prev=np.zeros(3);angles=[]
    for i,(pts,piv) in enumerate(zip(cloud,wrist)):
        d,b,l=depth(pts);dmax=max(d)
        target=np.zeros(3)
        if dmax>1.e-6:
            weights=np.where(d>1.e-6,(d/dmax)**4+1.e-6,0.)
            w=weights/(b*b+l*l+1.e-8)**1.5
            escape=bot*sum(w*l**3)+left*sum(w*b**3)
            axis=np.cross(escape,np.average(pts,axis=0,weights=weights)-piv)
            axis/=max(np.linalg.norm(axis),1.e-10)
            goal=dmax*.75/(dmax+.75);peak=dmax;best=0.
            def distance(angle):return max(depth((pts-piv)@R.from_rotvec(axis*angle).as_matrix().T+piv)[0])
            for ang in np.deg2rad(np.arange(2,25,2)):
                val=distance(ang)
                if val<=goal:
                    lo=best;hi=ang
                    for _ in range(7):
                        mid=(lo+hi)*.5
                        if distance(mid)<=goal:hi=mid
                        else:lo=mid
                    best=hi;break
                if val>peak+1.e-4:break
                if val<peak:best=ang;peak=val
            target=axis*best
        if np.linalg.norm(target)<np.linalg.norm(prev)-1.e-4:
            dt=1./60. if seconds is None else max(0.,seconds[i]-seconds[i-1])
            a0=R.from_rotvec(prev)
            step=(R.from_rotvec(target)*a0.inv()).as_rotvec()*(1.-np.exp(-14.*dt))
            target=(R.from_rotvec(step)*a0).as_rotvec()
        prev=target;angles.append(target)
    rot=R.from_rotvec(np.array(angles)).as_matrix()
    m[:,:3,3]*=.01;wrist*=.01
    f=np.tile(np.eye(4),(len(m),1,1));f[:,:3,:3]=rot
    f[:,:3,3]=wrist-(rot@wrist[...,None])[...,0]
    skin[:,parts]=(np.linalg.inv(m)@f@m)[:,None]@skin[:,parts]
    return np.max(np.linalg.norm(angles,axis=1))*180/np.pi
