"""Rebake only the two allocated atlas charts, leaving the rest of the weapon's PBR texels untouched."""
from paths import *
import paths,pickle,numpy as np,cv2
from scipy.ndimage import distance_transform_edt
paths.SOURCE=STATIC/'01_Images'
sys.path.extend([str(HERE.parent),str(HERE.parent/'R4')])
from material import metal
from finish import codes,metal as metallic
from occlusion import unit,raster,make_embree_scene,vec,mix3

def patch(piece,scene):
    f=piece['f'];v=piece['v']
    pts=v[f]
    normals=np.zeros_like(v)
    fn=unit(np.cross(pts[:,1]-pts[:,0],pts[:,2]-pts[:,0]))
    for j in range(3):np.add.at(normals,f[:,j],fn)
    normals=unit(normals)
    coords=piece['uv']*4096
    x0,y0=np.floor(coords.min((0,1))).astype(int)-4
    x1,y1=np.ceil(coords.max((0,1))).astype(int)+4
    ids,weight,_=raster(coords-.5-[x0,y0])
    ids=ids[:y1-y0,:x1-x0].copy()
    mask=ids>=0
    u,w=weight[:y1-y0,:x1-x0][mask].T;k=ids[mask]
    p=mix3(pts,k,u,w);n=unit(mix3(normals[f],k,u,w))
    x=unit(np.cross(n,np.where(abs(n[:,2:])>.91,[0.,1.,0.],[0.,0.,1.])))
    y=np.cross(n,x);rng=np.random.default_rng(225)
    phases=rng.uniform(0.,2*np.pi,len(p))
    occ=np.zeros(len(p))
    for s in range(32):
        theta=phases+2.399963*s
        r=np.sqrt((s+.5)/32)
        direction=vec(n*np.sqrt(1-r*r)+x*(r*np.cos(theta))[:,None]+y*(r*np.sin(theta))[:,None])
        hit=scene.run(vec(p+.015*n),direction,output=1)
        occ+=np.where(hit['primID']<0,0.,np.maximum(0.,1-hit['tfar']/6.5))
    ao=np.maximum(.035,1-occ/32)
    mid=np.full(len(p),piece['mat'],dtype='i')
    col,h,rough,coat=metal(*p.T,mid)
    def field(values):
        buf=np.zeros((*mask.shape,*values.shape[1:]),'f')
        buf[mask]=values
        buf[~mask]=buf[tuple(idx[:,~mask])]
        return buf
    dist,idx=distance_transform_edt(~mask,return_indices=True)
    height=field(h)
    dx=cv2.Sobel(height,cv2.CV_32F,1,0)/8
    dy=cv2.Sobel(height,cv2.CV_32F,0,1)/8
    gl=unit(np.dstack([-dx*2.3,-dy*2.3,np.ones_like(dx)]))
    gl[dist>2]=[0,0,1]
    norm=field(n);oc=cv2.bilateralFilter(field(ao),5,.12,1.25)
    curv=.5+1.6*(height-cv2.GaussianBlur(height,(0,0),1.35))+.35*np.linalg.norm(norm-cv2.GaussianBlur(norm,(0,0),2.1),axis=2)-.46*(1-oc)
    sub=dict(BaseColor=field(col)/255.,Height16=height,Curvature=curv,MaterialID=field(codes[mid])/255.,
             Metallic=field(metallic[mid]),Roughness=field(rough),Coat=field(coat),AO=oc,
             ORM=np.dstack([oc,field(rough),field(metallic[mid])]),NormalGL=.5+.5*gl,NormalDX=.5+.5*gl*[1,-1,1])
    return (slice(y0,y1),slice(x0,x1)),sub

if __name__=='__main__':
    pieces=pickle.load((WORK/'seated.pkl').open('rb'))
    geo=np.vstack([p['v'][p['f']] for p in pieces])
    sc,keep=make_embree_scene(geo.reshape(-1,3),np.arange(geo.size//3,dtype='i').reshape(-1,3),np.arange(len(geo)))
    patches=[patch(piece,sc) for piece in pieces if piece['name'].startswith('17 ')]
    for name in patches[0][1]:
        fn='AP_Bluing_'+name+'_4K.png'
        atlas=cv2.imread(str(STATIC/'Textures/Bluing'/fn),-1)
        for region,maps in patches:
            data=np.clip(maps[name],0,1)
            if data.ndim==3:data=data[:,:,::-1]
            atlas[::-1][region]=(data*np.iinfo(atlas.dtype).max+.5).astype(atlas.dtype)
        if not cv2.imwrite(str(MASTER/'Textures/Bluing'/fn),atlas,[cv2.IMWRITE_PNG_COMPRESSION,3]):raise IOError(fn)
    print('Rebaked both inserts in',len(patches[0][1]),'maps.')
