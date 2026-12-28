"""Bake the occupied metal charts with the prop open so the fixed housing cannot black out the mouth."""
from open_faces import *
import paths,cv2
paths.SOURCE=ART/'R4/01_Images'
sys.path.extend([str(HERE.parent),str(HERE.parent/'R4')])
from material import metal
from finish import codes,metal as metallic
from occlusion import unit,raster,make_embree_scene,vec,mix3
from scipy.ndimage import distance_transform_edt
cv2.setNumThreads(5)
frames=np.load(BASE/'R5/poses.npz')['m']
bones=json.loads((BASE/'R5/Study/joints.json').read_text())
levels,spans=pickle.load((WORK/'patch.pkl').open('rb'))
elements=levels[0]
def mtx(bone):
    return np.linalg.inv(frames[615,bones['tag_barrel_attach']].astype('d'))@frames[615,bones[bone]]
def posed(v,mt):
    return (v-[500,0,0])@mt[:3,:3].T+mt[:3,3]*1000+[500,0,0]
art=[p for p in parts if group(p) not in (12,13,21)]+elements
geo=np.vstack([posed(p['v'],mtx(p['bone']))[p['f']] for p in art])
sc,keep=make_embree_scene(geo.reshape(-1,3),np.arange(geo.size//3,dtype='i').reshape(-1,3),np.arange(len(geo)))
flatverts=[];flatn=[];local=[];mat=[];uv=[];labels=[]
for elem in elements:
    v=elem['v'];f=elem['f'];a,b,c=v[f].transpose(1,0,2)
    normal=np.zeros_like(v);fn=unit(np.cross(b-a,c-a))
    for i in range(3):np.add.at(normal,f[:,i],fn)
    T=mtx(elem['bone'])
    flatverts.extend(posed(v,T)[f])
    ns=unit(normal)[f]
    hard=(fn[:,None,:]*ns).sum(2)<.66
    ns[hard]=np.broadcast_to(fn[:,None,:],ns.shape)[hard]
    flatn.extend(ns@T[:3,:3].T)
    local.extend(v[f]);mat.extend(elem['finish']);uv.extend(elem['uv']);labels.extend([group(elem)]*len(f))
P,N,L=map(vec,(flatverts,flatn,local));M=np.array(mat);labels=np.array(labels)
ids,abar,over=raster(np.array(uv)*4096-.5)
print('Atlas',int((ids>=0).sum()),'overlap',over,flush=True)
assert over==0
rng=np.random.default_rng(331)
out=[]
# The two sides, front face, curved lining and the two extraction tabs occupy disjoint old chart rectangles.
boxes=[rect(parts[37],i) for i in range(3)]+[rect(parts[38],i) for i in range(3)]
for i in (0,1):
    boxes.extend([rect(parts[54+4*i],1),rect(parts[57+4*i],2),rect(parts[52+i],1),rect(parts[52+i],2)])
realt=np.r_[metallic,.985,.82,.72];ids_color=np.vstack([codes,[15,20,24],[218,226,239],[51,58,61]])
for box in boxes:
    x0,y0=np.floor(box[:2]).astype(int)-4;x1,y1=np.ceil(box[2:]).astype(int)+4
    region=(slice(y0,y1),slice(x0,x1));ind=ids[region];mask=ind>=0
    k=ind[mask];u,v=abar[region][mask].T
    if not len(k):raise RuntimeError(box)
    p=mix3(P,k,u,v);n=unit(mix3(N,k,u,v));local=mix3(L,k,u,v)
    x=unit(np.cross(n,np.where(np.abs(n[:,2:])>.93,np.array([[0,1,0]],'f'),np.array([[0,0,1]],'f'))))
    y=np.cross(n,x)
    phases=rng.uniform(0.,2*np.pi,len(p)).astype('f')
    orig=vec(p+n*.019)
    occ=np.zeros(len(p),'f')
    for ray in range(24):
        theta=phases+2.399963*ray;r=np.sqrt((ray+.5)/24)
        hit=sc.run(orig,vec(n*np.sqrt(1-r*r)+x*(r*np.cos(theta))[:,None]+y*(r*np.sin(theta))[:,None]),output=1)
        occ+=np.where(hit['primID']<0,0.,np.maximum(0.,1-hit['tfar']/8.25))
    ao=np.maximum(.035,1-occ/24)
    mt=M[k].copy()
    c,h,r,coat=metal(*local.T,np.where(mt>7,3,mt))
    X,Y,G=local.T
    # Reduce internal specular response rather than letting the studio broad light read as a disc.
    depth=np.clip((608.55-X)/22,0,1)
    inner=(mt==WALL)|(mt==DARK)
    for which,tone,rough in [(EDGE,[184,187,185],.24),(CHARCOAL,[64,68,71],.39),(WALL,[38,42,46],.49),
                             (DARK,[9,11,14],.79),(SEAM,[23,26,28],.64),(BRUSH,[119,123,125],.32)]:
        ok=mt==which
        c[ok]=np.array(tone)*(1.+rng.normal(0,.016,(ok.sum(),1)))
        r[ok]=rough+rng.normal(0,.016,ok.sum())
    c[inner]*=(1-.75*depth[inner,None])
    ao[inner]*=np.exp(-2.6*depth[inner])
    coat[inner]=0;r[inner]+=.17*depth[inner]
    # Interior only. The two exterior cheeks retain the R4 silver finish.
    floor=(labels[k]==13)&(np.abs(Y)<13.6)&(G>28.)&(G<65.)&(X<608.)
    c[floor]*=.42;r[floor]+=.095
    ca=(labels[k]==12)&(mt==1)&(X>608.5)
    c[ca]=c[ca]*1.29
    # Subtle machining/wear rings, plus a shadow at the base of each articulated tab.
    dz=np.minimum(np.abs(G-Z[0]),np.abs(G-Z[1]))
    rho=np.hypot(Y,dz)
    track=np.sign(Y)*np.sign(G-58.02)
    edge_lag=np.exp(-((rho-9.95)/.19)**2)*ca*(1.-np.clip((dz-8.)*.6,0.,1.))
    contact=ca*(track<0)*np.clip((12.65-rho)*2.7,0.,1.)*np.clip((6.78-dz)*2.1,0.,1.)
    c[ca]+=np.array([7.,6.,5.])*np.exp(-((rho[ca]-10.35)/.35)**2)[:,None]
    c*=(1.-.43*edge_lag-.46*contact)[:,None]
    h-=.031*edge_lag+.045*contact
    r+=.07*edge_lag+.075*contact
    sideclip=(labels[k]==21)&(mt==BRUSH)
    c[sideclip]*=.82
    r[sideclip]+=.04
    dist,jump=distance_transform_edt(~mask,return_indices=True)
    def field(src):
        q=np.zeros((*mask.shape,*src.shape[1:]),'f');q[mask]=src
        q[~mask]=q[tuple(jump[:,~mask])];return q
    oc=cv2.bilateralFilter(field(ao),5,.10,1.22);hh=field(h)
    dx=cv2.Sobel(hh,cv2.CV_32F,1,0)/8
    dy=cv2.Sobel(hh,cv2.CV_32F,0,1)/8
    gl=unit(np.dstack([-dx*2.3,-dy*2.3,np.ones_like(dx)]))
    gl[dist>2]=[0.,0.,1.]
    ns=field(n);conv=.5+1.6*(hh-cv2.GaussianBlur(hh,(0,0),1.35))+.35*np.linalg.norm(ns-cv2.GaussianBlur(ns,(0,0),2.1),axis=2)-.46*(1-oc)
    sub=dict(BaseColor=field(c)/255,Height16=hh,Curvature=conv,MaterialID=field(ids_color[mt])/255,
             Metallic=field(realt[mt]),Roughness=field(r),Coat=field(coat),AO=oc,
             ORM=np.dstack([oc,field(r),field(realt[mt])]),NormalGL=.5+.5*gl,NormalDX=.5+.5*gl*np.array([1,-1,1],'f'))
    out.append((region,sub));print('baked',len(out),'/',len(boxes),flush=True)
for name in out[0][1]:
    fn='AP_Bluing_'+name+'_4K.png';atlas=cv2.imread(str(STATIC/'Textures/Bluing'/fn),-1)
    for region,groupmaps in out:
        data=np.clip(groupmaps[name],0,1)
        if data.ndim==3:data=data[:,:,::-1]
        atlas[::-1][region]=(data*np.iinfo(atlas.dtype).max+.5).astype(atlas.dtype)
    if not cv2.imwrite(str(MASTER/'Textures/Bluing'/fn),atlas,[cv2.IMWRITE_PNG_COMPRESSION,3]):raise IOError(fn)
print('PBR complete')
