"""Segmented bind/animated contact tests for belt, harness, shoulder, back plate and suspended bag."""
from carry import *
from metrics import unpack,slots,weights,meta
import numpy as np,math,functools
from numba import njit
from scipy.spatial.transform import Rotation
from scipy.ndimage import map_coordinates,gaussian_filter,gaussian_filter1d,maximum_filter,distance_transform_edt
from scipy.spatial import cKDTree
AN=180
TAU=math.tau
STEP=.35
Z0=78.
NZ=226
angles=np.arange(AN)*TAU/AN
dirs=np.c_[np.cos(angles),np.sin(angles)]
zgrid=Z0+np.arange(NZ)*STEP
def smooth(x):
    q=np.clip(x,0.,1.)
    return q*q*(3-2*q)
def norm(v):
    return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-8)
@njit(cache=True)
def radial(v,t,outside):
    # Intersect actual faces with horizontal planes then cast angular rays in that plane.
    buf=np.zeros((NZ,AN),dtype=np.float32)
    for tri in t:
        p,q,r=v[tri[0]],v[tri[1]],v[tri[2]]
        if p[2]>q[2]:p,q=q,p
        if q[2]>r[2]:q,r=r,q
        if p[2]>q[2]:p,q=q,p
        start=max(0,int(math.ceil((p[2]-Z0)/STEP)))
        last=min(NZ,int(math.ceil((r[2]-Z0)/STEP)))
        for k in range(start,last):
            z=Z0+k*STEP
            a,b=(p,q) if z<q[2] else (q,r)
            if r[2]-p[2]<1.e-9 or b[2]-a[2]<1.e-9:continue
            f=(z-p[2])/(r[2]-p[2]);g=(z-a[2])/(b[2]-a[2])
            x=p[0]+(r[0]-p[0])*f;y=p[1]+(r[1]-p[1])*f
            u=a[0]+(b[0]-a[0])*g;w=a[1]+(b[1]-a[1])*g
            theta=math.atan2(y,x)
            span=math.atan2(x*w-y*u,x*u+y*w)
            sx=u-x;sy=w-y
            for j in range(int(math.ceil((theta+min(0.,span))*AN/TAU-1.e-7)),int(math.floor((theta+max(0.,span))*AN/TAU+1.e-7))+1):
                i=j%AN
                dx,dy=dirs[i,0],dirs[i,1]
                denom=dx*sy-dy*sx
                if abs(denom)<1.e-9:continue
                d=(x*sy-y*sx)/denom
                if d<.01 or d>53:continue
                if (d>buf[k,i] if outside else (not buf[k,i] or d<buf[k,i])):buf[k,i]=d
    return buf
@njit(cache=True)
def surface(v,t,first,second,height,x0,y0,nx,ny,sign):
    # Orthogonal triangle rasterizer. Faces are double-sided, units cm, including face interiors.
    out=np.full((nx,ny),-999.,dtype=np.float32)
    for i,j,k in t:
        a,b,c=v[i],v[j],v[k]
        x,y=a[first],a[second];s,u=b[first]-x,b[second]-y;w,r=c[first]-x,c[second]-y
        det=s*r-u*w
        if abs(det)<1.e-10:continue
        for m in range(max(0,math.ceil((x+min(s,w,0.)-x0)/STEP)),min(nx,math.floor((x+max(s,w,0.)-x0)/STEP)+1)):
            for n in range(max(0,math.ceil((y+min(u,r,0.)-y0)/STEP)),min(ny,math.floor((y+max(u,r,0.)-y0)/STEP)+1)):
                dx=m*STEP+x0-x;dy=n*STEP+y0-y
                g=(dx*r-dy*w)/det;h=(dy*s-dx*u)/det
                if min(g,h,1.-g-h)<-1e-6:continue
                out[m,n]=max(out[m,n],sign*((1.-g-h)*a[height]+g*b[height]+h*c[height]))
    return out
def rear(v,t,sign):return surface(v,t,0,2,1,-25.,Z0,144,NZ,sign)
def shoulder(v,t,sign):return surface(v,t,0,1,2,-22.,-18.,127,110,sign)
def raster(a,x,y,fill=0):
    return map_coordinates(a,[x,y],order=1,mode='constant',cval=fill)
def sample(a,v):return raster(np.c_[a,a[:,0]],(v[:,2]-Z0)/STEP,np.mod(np.arctan2(v[:,1],v[:,0]),TAU)*AN/TAU)
def fill(a):
    ok=a>-998.
    if not ok.any():return a.copy()
    return a[tuple(distance_transform_edt(~ok,return_distances=False,return_indices=True))]
def bones_matrix(b):
    x=np.asarray([q['tf']for q in b]);t=np.tile(np.eye(4),(len(x),1,1))
    t[:,:3,3]=x[:,:3];t[:,:3,:3]=Rotation.from_quat(x[:,3:7]).as_matrix()*x[:,None,7:10]
    return t
def transform(v,T):return v@T[:3,:3].T+T[:3,3]
@functools.lru_cache(12)
def poses(sex,label):
    b=rigged(read(ac/'Before/player_body.json'),sex)
    bones,_=unpack(key(b['body_mesh']),True)
    mats=bones_matrix(bones);idx={x['name']:i for i,x in enumerate(bones)}
    if label=='rest':return {},np.eye(4),np.eye(4)
    raw=read(cache/'Poses'/(sex+'_'+label+'.json'))
    delta={}
    for name,tf in raw.items():
        if name not in idx:continue
        before=mats[idx[name]]
        T=np.eye(4);T[:3,:3]=Rotation.from_quat(tf[3:7]).as_matrix()*np.linalg.norm(before[:3,:3],axis=0);T[:3,3]=tf[:3]
        delta[name]=T@np.linalg.inv(before)
    return delta,delta['pelvis'],delta['spine_03']
@njit(cache=True)
def lbs(v,w,mat):
    p=np.zeros((len(v),3),dtype=np.float64)
    for vi,j,fw in w:
        i,b=int(vi),int(j)
        for g in range(3):
            p[i,g]+=fw*(mat[b,g,0]*v[i,0]+mat[b,g,1]*v[i,1]+mat[b,g,2]*v[i,2]+mat[b,g,3])
    return p
def shape(ref,level=0):
    k=key(ref)
    if level==0:return unpack(k,True)
    b,levels=unpack(k)
    return b,levels[min(level,len(levels)-1)]
def red(ref,lod=0):
    k=key(ref);b,a=unpack(k)
    v=np.memmap(cache/'Masks'/(k+'.rgba'),'u1','r').reshape(-1,4)
    i=min(lod,len(a)-1);ofs=sum(len(l['v'])for l in a[:i])
    return v[ofs:ofs+len(a[i]['v']),2].astype(float)/255.
def dressed(ref,sex,label,axis,lod=0):
    b,a=shape(ref,lod)
    if label=='rest':return a['v'].astype(float),a,b
    delta,hip,sp=poses(sex,label)
    pinv=np.linalg.inv(hip if axis=='waist'else sp)
    transform=np.array([pinv@delta.get(x['name'],np.eye(4))for x in b])
    return lbs(a['v'],weights(a),transform),a,b
def torso(v,a,b,ref,part):
    # Never count hands/forearms or simulation proxy geometry as torso clearance.
    w=a['w'];nb=len(v)
    arms=np.array([float(any(p in q['name']for p in ('upperarm','lowerarm','hand_','thumb','index_','middle_','ring_','pinky_')))for q in b])
    z=np.bincount(w['v'],weights=w['w']*arms[w['b']],minlength=nb)
    mid=(z<.58)&(np.abs(v[:,0])<25.)
    ids=slots(a)
    hidden=[i for i,x in enumerate(meta(key(ref))['materials'])if 'SimulationProxy'in x['slot']or 'StairCap_'in x['slot']]
    keep=(ids>=0)&~np.isin(ids,hidden)
    if part=='head':mid&=v[:,2]<(151 if v[:,2].max()>171 else 144)
    keep&=mid[a['t']].all(1)
    return a['t'][keep]
def build_field(mo,pb,g,sex,label):
    m=rigged(mo,sex);b=rigged(pb,sex)
    h,s,p,a,f=g['pieces']
    choice=outfit(m,b,sex,g)
    shirt=m['items'][s]
    inner=shirt.get('underlayer_meshes',{})
    mesh0=m['profiles'][b['body_mesh']]['native_bare_skin']
    inputs=[('base',mesh0),('shirt',choice['shirt']),('pants',inner.get(choice['pants'],choice['pants']))]
    if not b['head_equipment'][h].get('hide_head_mesh'):inputs.append(('head',b['heads'][b['default_head']]['mesh']))
    upper=[];waist=[];tops=[];backs=[]
    for part,ref in inputs:
        if not ref:continue
        v,a,bones=dressed(ref,sex,label,'spine')
        tri=torso(v,a,bones,ref,part)
        if part=='base':
            idx=slots(a);cover=set(m['profiles'][b['body_mesh']].get('base_hide_materials',[]))
            for item in g['pieces'][1:]:
                q=m['items'][item]
                cover.update(q.get('rig_world_covers',{}).get(sex,q.get('world_covers',q.get('covers',[]))))
            tri=a['t'][~np.isin(idx,list(cover)) & (idx>=0) & (np.max(abs(v[a['t'],0]),axis=1)<18)]
        if not len(tri):continue
        rest=a['v'][tri].mean(1)
        # A bent knee, raised hand or hanging hem may be on the same ray but outside the torso.
        # Restrict each contact field by both rest region and posed separation.
        z_hip=86 if sex=='Jason'else 89
        upper_tri=tri[(rest[:,2]>z_hip+3)&(abs(rest[:,0])<23)]
        low_tri=tri[(rest[:,2]>z_hip-6)&(rest[:,2]<117.)&(abs(rest[:,0])<24)]
        if part in ['base','shirt','head','pants']:
            upper.append(radial(v,upper_tri,True));backs.append(rear(v,upper_tri,-1.))
            if part!='pants':
                top_tri=upper_tri[np.min(v[upper_tri,2],axis=1)>107]
                tops.append(shoulder(v,top_tri,1.))
        if part!='head':
            _,hip,sp=poses(sex,label)
            wv=transform(v,np.linalg.inv(hip)@sp)
            waist.append(radial(wv,low_tri,True))
    return dict(waist=np.maximum.reduce(waist),radial=np.maximum.reduce(upper),back=np.maximum.reduce(backs),top=np.maximum.reduce(tops))
def fields(ver,sex,g,label):
    path=cache/'TorsoR2'/ver/(sex+'_'+g['id']+'_'+label+'.npz')
    if not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        pb,mo,_=read3(ver)
        result=build_field(mo,pb,g,sex,label)
        np.savez_compressed(path,**result)
        return result
    with np.load(path)as npz:return {k:npz[k]for k in npz.files}
if __name__=='__main__':
    for sex in rigs:
        for g in sets:
            for label in sys.argv[1:]:fields('Before',sex,g,label)
            print(sex,g['id'],flush=True)
