"""Project the free strap runs around the moving coat and invert the pose blend into the bind cut."""
import numpy as np, json,sys
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
from contact import Outfit,root,poses,read,sections
def unit(x):return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1.e-12)
def step(x):
    t=np.clip(x,0.,1.)
    return t*t*(3.-2.*t)
def bell(x):return np.exp(-x*x)
base=root/'Game/Traveler.json'
d=read(base)
M=Outfit(d)
seq=[M.matrix(file)for file in sorted(poses.glob('pose_*.csv'))]
if not seq:raise RuntimeError('Missing measured pose sequence')
# Include the neutral booth views and both extremes of the wave.
subset=seq[::3]+seq[-3:]
shells=[M.shell(P)for P in subset]
new=M.p.copy()
nn=M.n.copy()
def transport(key,ids):
    front=key=='Strap_front';q=ids.reshape(-1,8)
    cols=26 if front else 19
    ix=q[cols:,3]
    packed=np.array([M.posed(ix,P,affine=True)[1]for P in subset])
    mid=np.array([M.posed(ix,P)for P in subset])
    original=mid.mean(0)
    count=len(original)
    s=np.linspace(0.,1.,count)
    # Tension favours a straight descending path. The corner of the hip
    # instead constrains a taut belt to follow the outside of the coat.
    ang=np.radians(np.linspace(2.,130.,74) if front else np.linspace(-130.,21.,85))
    normals=np.stack([np.cos(ang),np.sin(ang)],axis=1)
    goal=original[0]+s[:,None]*(original[-1]-original[0])
    # Take a support envelope at each station in real pose space. Measure a
    # movable offset from the worn strip rather than pretending the torso is static.
    supports=[]
    for body,station in zip(shells,mid):
        vis=body[(body[:,2]>84)&(body[:,2]<116)&(body[:,0]>-8.)]
        z=goal[:,2]+station[:,2]-original[:,2]
        limit=[]
        for height in z:
            layer=vis[abs(vis[:,2]-height)<.63,:2]
            limit.append((layer@normals.T).max(axis=0))
        supports.append(np.array(limit)-(station[:,:2]-original[:,:2])@normals.T)
    envelope=np.percentile(supports,85.,axis=0)
    clearance=.80 if front else .77
    # Discrete elastic string with unilateral normal constraints. Pick the
    # separating direction again after each pass so it can slide on the coat.
    result=original.copy()
    def project(rows):
        dist=rows[:,:2]@normals.T-envelope
        j=dist.argmax(1)
        gap=dist.max(1)
        return normals[j],gap
    for sweep in range(590):
        result[1:-1]=.25*result[:-2]+.5*result[1:-1]+.25*result[2:]
        side,gap=project(result)
        result[1:-1,:2]+=side[1:-1]*np.maximum(0.,clearance-gap[1:-1,None])*.74
    # Preserve the load point, including the end under the buckle and the
    # tab through the D-ring. Soften only the tiny turn at the ring.
    result=gaussian_filter1d(result,.89,axis=0,mode='nearest')
    fall=step(s/.195)*step((1.-s)/.14)
    result=original+(result-original)*fall[:,None]
    side,gap=project(result)
    # Re-orient each cross-section in the transported frame. The painted
    # seam cylinders and the small hardware must rotate with the same section.
    bind=M.p[q[cols:]]
    target=bind[:,3]+np.linalg.solve(packed.mean(0)[:,:,:3],(result-original)[...,None])[:,:,0]
    def frame(x,w):
        d=unit(np.gradient(x,axis=0))
        side=unit(w-(w*d).sum(1)[:,None]*d)
        return np.stack([d,side,np.cross(d,side)],2)
    W=unit(bind[:,0]-bind[:,6])
    Q0=frame(bind[:,3],W)
    Q1=frame(target,W)
    rotation=Q1@Q0.transpose(0,2,1)
    rotation=Rotation.from_rotvec(Rotation.from_matrix(rotation).as_rotvec()*step(s/.1)[:,None]*step((1.-s)/.15)[:,None]).as_matrix()
    new[q[cols:]]=np.einsum('kij,klj->kli',rotation,bind-bind[:,3:4])+target[:,None]
    nn[q[cols:]]=np.einsum('kij,klj->kli',rotation,M.n[q[cols:]])
    def detail(label,points):
        if label.startswith('Sling_adjuster'):return
        group=10 if label=='Sling_thread' else len(points)//(2 if label=='Sling_rivet' else 3)
        path=M.p[q[:,3]]
        for obj in points.reshape(-1,group):
            a=M.p[obj].mean(0)
            j=int(np.argmin(np.linalg.norm(path-a,axis=1)))-cols
            if j<0:continue
            new[obj]=(M.p[obj]-bind[j,3])@rotation[j].T+target[j]
            nn[obj]=M.n[obj]@rotation[j].T
    a,b=int(count*.18),int(count*.88)
    print(key,'worn length (cm)',round(np.linalg.norm(np.diff(original,axis=0),axis=1).sum(),2),round(np.linalg.norm(np.diff(result,axis=0),axis=1).sum(),2),
          'mid clearance',round(float(np.median(project(original)[1][a:b])),2),round(float(np.median(gap[a:b])),2))
    return detail
detail=None
for k,ids,F in sections(d):
    if k.startswith('Strap_'):detail=transport(k,ids)
    elif detail is not None and k.startswith('Sling_'):detail(k,ids)
    if k in ('Mantle','Mantle_fold','Shawl','Shawl_return','Wool_selvage','Fraying_wool','Sleeve_l'):
        x,y,z=M.p[ids].T
        active=step((x-17.)/7.)*bell((z-124.4)/5.3)*bell((y+3.8)/8.4)
        coeff=-.76 if k=='Sleeve_l' else 1.51
        new[ids,0]+=active*coeff
        nn[ids,1]+=nn[ids,0]*active*coeff*2.*(y+3.8)/8.4**2
        nn[ids,2]+=nn[ids,0]*active*coeff*2.*(z-124.4)/5.3**2
d['positions']=new.round(6).tolist();d['normals']=unit(nn).round(7).tolist()
file=base if 'release' in sys.argv else root/'Author/Contour.json'
file.write_text(json.dumps(d,separators=(',',':')))
