"""Fit a prehensile glove to the actual turned leather grip by phalange rotations."""
from binding import *

def finger_pose(bones,s,k,angles):
    out={}
    for i,finger in enumerate(FINGERS+['thumb']):
        rot=np.eye(3);tr=np.zeros(3)
        for j in range(3):
            name=finger+'_0'+str(j+1)+k
            a=bones[name][1]
            angle=angles[3*i+j]
            d=Z(s*angle)
            if i==4:d=d@X([12,16,6][j])
            tr=rot@(a-d@a)+tr
            rot=rot@d
            out[name]=(rot,tr)
    return out

def glove_axis(s,k):
    return unit(V(-.212*s,.015,1))

def fit(bones,model,joints,weights,s,k):
    names=list(bones)
    off=0 if s==1 else -2
    mask=(model[0][:,0]*s>34)&(model[0][:,1]<-9)&(model[0][:,1]>-32)
    verts=model[0][mask];ji=joints[mask];we=weights[mask]
    ids=[names.index(n) for n in finger_pose(bones,s,k,[0]*15)]
    influence=np.array([np.sum((ji==i)*we,axis=1) for i in ids])
    samples=[np.flatnonzero(a>.32) for a in influence]
    active=[(np.flatnonzero(a>0),a[a>0]) for a in influence]
    initial=np.array([-12,-25,-22,-16,-28,-19,-17,-25,-20,-19,-29,-18,-28,3,25.],float)
    center=V((40.46+off)*s,-20.25,9.5)
    axis=glove_axis(s,k)
    def solve(t):
        pts=verts.copy()
        ct=center+V(s*t[-2],t[-1],0)
        pose=finger_pose(bones,s,k,t)
        for (ix,w),(rot,tr) in zip(active,pose.values()):
            pts[ix]+=(verts[ix]@(rot-np.eye(3)).T+tr)*w[:,None]
        rel=pts-ct
        projection=rel@axis
        d=np.linalg.norm(rel-projection[:,None]*axis,axis=1)-3.13
        touches=np.array([d[a].min() if len(a)>0 else 0. for a in samples])
        return np.r_[np.minimum(d,0)*1.65,touches*np.tile([.55,.95,1.15],5),
                     (t[:15]-initial)*.034,t[15:]*.68,np.diff(t[:12].reshape(4,3),axis=0).ravel()*.026]
    t=least_squares(solve,np.r_[initial,0,0],max_nfev=30,
        bounds=(np.r_[np.tile([-39,-52,-55],4),-54,-30,-8,-1.75,-1.3],np.r_[np.tile([8,5,5],4),-3,36,52,.95,1.3])).x
    return center+V(s*t[-2],t[-1],0),t[:15]

def prepare(src,cache):
    bones=skeleton()
    model=load(src/'Inputs/BriarHood.glb')
    tool,labels=blade_halves(load(src/'Inputs/Shears.glb'))
    joints,weights=bind(model,bones)
    centers=[];digits=[]
    for s,k in SIDES:
        center,angles=fit(bones,model,joints,weights,s,k)
        centers.append(center);digits.append(angles)
    ids=np.array([list(bones).index(n) for n in np.unique(labels)])[np.unique(labels,return_inverse=True)[1]]
    print('grips',np.round(centers,2),np.round(digits,1),flush=True)
    np.savez(cache,body=model[0],tri=model[1],uv=model[2],shears=tool[0],tooltri=tool[1],tooluv=tool[2],
             joint=joints,weight=weights,lever=ids,centers=centers,digits=digits)

if __name__=='__main__':
    import sys
    prepare(Path(sys.argv[1]),Path(sys.argv[2]))
