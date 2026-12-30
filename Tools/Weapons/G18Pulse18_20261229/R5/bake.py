"""Single atlas with separate DirectX/OpenGL normals, masking, emissive and geometry AO."""
import sys,os,math,time,json
from pathlib import Path
from paths import WORK,ROOT,out,TOOL
sys.dont_write_bytecode=True
os.environ['NUMBA_CACHE_DIR']=str(WORK/'Numba')
os.environ['MPLCONFIGDIR']=str(WORK/'Matplotlib')
sys.path[:0]=[str(TOOL.parents[1]/'LMG201Upgrade_V3_20261221'),
    str(Path(os.environ.get('FPS_ART_CACHE','F:/FPSGAMEData/Caches/Authoring'))/'Weapons/RedLaser_20261219/py')]
import numpy as np,cv2,shapely
from lmg201_v3_baker import raster_uv,make_embree_scene,unit,vec,mix3
from design import MAT,PARTS,FINISH
from paint import graphic
from surface import finish,weight
cv2.setNumThreads(5)
dst=out('PBR')
n=4096
rng=np.random.default_rng(181218)
source=np.load(WORK/'bake.npz')
v=source['co'];tri=source['tri'];ns=source['no'];uv=source['uv'];pos=v[tri]
tag=source['part'];idx=source['mat'];keys=list(MAT)
pal=np.array([list(bytes.fromhex(h))+[r*255,m*255,a] for h,r,m,a in MAT.values()],dtype='f')
special=np.array([1 if p['group'] in ['01_Slide','02_Nose'] else 2 if p['group']=='07_Frame' else 0 for p in PARTS])
special[[i for i,p in enumerate(PARTS) if p['name'].startswith('OLED glass')]]=3
special[[i for i,p in enumerate(PARTS) if p['name'].startswith(('OLED rim','OLED seal','OLED cavity','Polarizer','Glass rebate','Glass upper','Display reveal','RH ','Extractor'))]]=0
def stencil(side):
    # artwork is sampled in the model frame. Local bands have no floating polygons.
    a=np.zeros((3,1800,9000),np.uint8)
    for g,m,s in graphic(side):
        plane=a[{'slide':0,'rail':1,'display':2}[s]]
        for geom in shapely.get_parts(g):
            if geom.geom_type!='Polygon':continue
            contours=[np.round((np.array(r.coords)-[200,100])*10).astype('i') for r in [geom.exterior,*geom.interiors]]
            cv2.fillPoly(plane,contours,1+keys.index(m))
    return a
paint=np.concatenate([stencil(1),stencil(-1)],axis=0)
def grain():
    H=rng.normal(0,1,(n,n)).astype('f')
    fleck=cv2.GaussianBlur(H,(0,0),.82)*2
    pebble=cv2.GaussianBlur(H,(0,0),1.85)*6
    return H,fleck,pebble
def dilate(img,r):
    return cv2.dilate(img,np.ones((3,3),np.uint8),iterations=r)
print('Rasterising UV islands',flush=True)
ids,ab=raster_uv(vec(uv*n-.5),n)
valid=ids>=0
yy,xx=np.where(valid);yy=yy.astype('i');xx=xx.astype('i')
bc=np.zeros((n,n,3),np.uint8);orm=np.zeros_like(bc);emit=np.zeros_like(bc)
height=np.zeros((n,n),'f');mid=np.zeros((n,n),np.uint8);wear=np.zeros_like(mid)
flatcoat=np.zeros_like(mid)
H,F,B=grain()
sc,scene_ref=make_embree_scene(v,tri,np.arange(len(tri)))
total=len(yy)
for i in range(0,total,180000):
    sl=slice(i,i+180000);y,x=yy[sl],xx[sl]
    t=ids[y,x];u,w=ab[y,x].T
    xyz=mix3(pos,t,u,w);norm=unit(mix3(ns,t,u,w))
    X,D,Y=(xyz/.218).T
    X=X+823.5;Y=300-Y
    base=idx[t].copy();reg=special[tag[t]].copy()
    reg[(reg==1)&(abs(D)<48)&(Y>145)]=0
    reg[(reg==2)&((Y>281)|(X>460)|(X<354)|(Y<220.65))]=0
    reg[(reg==3)&(abs(D)<53.85)]=0
    validpaint=(reg>0)&(X>200)&(X<1099.7)&(Y>100)&(Y<279.7)
    mk=np.zeros(len(y),np.int32)
    mk[validpaint]=paint[(reg[validpaint]-1+3*(D[validpaint]>0)),np.rint((Y[validpaint]-100)*10).astype(int),np.rint((X[validpaint]-200)*10).astype(int)]
    base[mk>0]=mk[mk>0]-1
    for x0,x1,m in [(360,423,'white'),(428,444,'signal')]:
        base[(X>x0)&(X<x1)&(Y<145)&(reg==1)&(Y>116)]=keys.index(m)
    col=pal[base]
    # Contact AO, cosine-weighted stratification with finite support in model space.
    N=norm;ortho=np.zeros_like(N);ortho[:,2]=1;ortho[abs(N[:,2])>.91]=[1,0,0]
    U=unit(np.cross(ortho,N));V=np.cross(N,U)
    ori=vec(xyz+N*.032);shift=rng.random(len(y),dtype='f')*6.283185
    ao=np.zeros(len(y),dtype='f')
    samples=20
    for j in range(samples):
        rad=np.sqrt((j+rng.random(len(y),dtype='f'))/samples)
        ang=shift+j*2.399963
        dirs=U*(rad*np.cos(ang))[:,None]+V*(rad*np.sin(ang))[:,None]+N*np.sqrt(1-rad*rad)[:,None]
        hits=sc.run(ori,vec(dirs),output=1)
        ao+=np.where(hits['primID']>=0,np.maximum(0,1-hits['tfar']/10),0)
    ao=np.clip(1-.88*ao/samples,.23,1.)
    rgb,r,m,h,polish=finish(X,Y,D,N,base,col,keys,idx[t],reg,mk,tag[t],ao,H[y,x],F[y,x],B[y,x])
    flatcoat[y,x]=np.rint(255*weight(tag[t],Y))
    bc[y,x]=np.clip(rgb,0,255)
    orm[y,x,0]=np.rint(ao*255);orm[y,x,1]=np.clip(r,10,249);orm[y,x,2]=m
    height[y,x]=h;mid[y,x]=base+1;wear[y,x]=np.rint(polish*255)
    for desc,glow in [('light','53b7bc'),('lensdot','43a1aa'),('ruby','ed5142')]:
        mask=(base==keys.index(desc))
        emit[y[mask],x[mask]]=list(bytes.fromhex(glow))
        if desc=='light':
            bc[y[mask],x[mask]]=[42,103,110]
    if i%1800000==0:print('Embree 4',i,'/',total,flush=True)
del H,F,B,ab
# R3's original protected swatches, with padded tiles on this reauthored UV layout.
for i,(k,(base,r,m,noise,ec)) in enumerate(FINISH.items()):
    x0=3651+142*(i%3)-19;y0=3840+137*(i//3)-19
    sl=np.s_[y0:y0+123,x0:x0+123]
    bc[sl]=list(bytes.fromhex(base));emit[sl]=list(bytes.fromhex(ec))
    orm[sl]=[255,round(255*r),round(255*m)]
    height[sl]=.5;wear[sl]=0;mid[sl]=keys.index(k)+1
    valid[sl]=True
yy,xx=np.where(valid);yy=yy.astype('i');xx=xx.astype('i')
def write(name,arr):
    fp=dst/('T_P18_'+name+'_4K.png')
    data=arr[::-1,...]
    if data.ndim==3:data=data[:,:,::-1]
    if not cv2.imwrite(str(fp),np.ascontiguousarray(data),[cv2.IMWRITE_PNG_COMPRESSION,3]):raise OSError(fp)
# Edge dilation uses the nearest island texel, preserving black, zero-metal and zero-emission samples.
dist,lbl=cv2.distanceTransformWithLabels((~valid).astype('uint8'),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
y,x=np.where((dist>0)&(dist<=12))
sy,sx=yy[lbl[y,x]-1],xx[lbl[y,x]-1]
for a in (bc,orm,emit,height,wear,mid,flatcoat):a[y,x]=a[sy,sx]
del dist,lbl
flat=mid==0
height[flat]=.5;orm[flat]=[255,140,0]
dx=cv2.Sobel(height,cv2.CV_32F,1,0,ksize=3)*-.64
dy=cv2.Sobel(height,cv2.CV_32F,0,1,ksize=3)*-.64
dx*=1-flatcoat/255.;dy*=1-flatcoat/255.
nn=unit(np.stack([dx,dy,np.ones_like(dx)],axis=2))
normal=np.rint((nn*.5+.5)*255).astype(np.uint8)
normal[flatcoat==255]=(128,128,255)
write('NormalGL',normal);normal[:,:,1]=255-normal[:,:,1];normal[flatcoat==255]=(128,128,255);write('NormalDX',normal)
write('SmoothMask',flatcoat)
write('BC',bc);write('ORM',orm);write('Emission',emit)
write('AO',orm[:,:,0]);write('Roughness',orm[:,:,1]);write('Metallic',orm[:,:,2])
write('Relief16',np.clip(height*65535,0,65535).astype(np.uint16))
write('Edge',wear)
code=np.uint8([[0,0,0]]+[[int((c*j)%251) for c in [53,97,211]] for j in range(1,len(MAT)+1)])
write('ID',code[mid])
(dst/'palette.json').write_text(json.dumps({k:dict(finish=list(MAT[k]),id=code[i+1].tolist())for i,k in enumerate(keys)},indent=2))
print('PBR saved',dst,flush=True)
