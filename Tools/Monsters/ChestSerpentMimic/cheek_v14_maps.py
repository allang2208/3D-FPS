"""Centimetre-space procedural oral PBR bake. Retain the V11 tongue island pixel-for-pixel."""
from pathlib import Path
from PIL import Image
from scipy.ndimage import map_coordinates,gaussian_filter
import numpy as np
from make_chest_serpent_textures import TEX_DIR
from oral_v10_field import smooth as ss

root=TEX_DIR.parent
dest=root/'V14_20261219'/'Textures'
dest.mkdir(exist_ok=True)
model=np.load(dest.parent/'mouth_cm.npz')
prefix='T_ChestSerpent_OralFlesh_'
images={k:np.array(Image.open(root/'V11_20261219'/'Textures'/(prefix+k+'.png')).convert('RGB')) for k in ('BC','N','ORM')}
N=images['BC'].shape[0]
nx=round(.669*N)

def dot(a,b):
    return np.sum(a*b,axis=-1)
def norm(v):
    return np.maximum(np.sqrt(dot(v,v)),.0001)
def clamp(v):
    return np.clip(v,0,1)
def lift(c):
    return np.asarray(c,dtype='f')[...,None]
def mix(a,b,w):
    return np.asarray(a,dtype='f')*(1-lift(w))+np.asarray(b,dtype='f')*lift(w)

def vessels(points,du,dv,seed):
    # Advance in millimetres on the actual mesh. Local metric ellipses stamp the same
    # vessel diameter regardless of chart skew and perspective foreshortening.
    rng=np.random.default_rng(seed)
    h,w=points.shape[:2]
    pigment=np.zeros((h,w),dtype='f')
    def trace(where,angle,length,radius,gen,flow):
        xy=np.array(where,dtype=float)
        heading=angle
        total=0
        fork_at=rng.uniform(.23,.44)*length
        direction=rng.choice([-1,1])
        velocity=0.
        while total<length:
            x,y=np.round(xy).astype(int)
            if not(24<x<w-24 and 28<y<h-28):break
            t=total/length
            velocity=.81*velocity+.19*rng.normal(0,.32)
            heading+=velocity*.48+(angle-heading)*.036
            vec=np.array([np.cos(heading),np.sin(heading)])
            delta=du[y,x]*vec[0]+dv[y,x]*vec[1]
            step=np.clip(.057/max(.012,float(np.linalg.norm(delta))),.22,1.7)
            # Subpixel centre and tapered branching rather than painted uniform red lines.
            p=points[y,x]+du[y,x]*(xy[0]-x)+dv[y,x]*(xy[1]-y)
            r=max(.032,radius*(1-.71*t))
            box=np.s_[y-12:y+13,x-12:x+13]
            v=points[box]-p
            a=np.exp(-dot(v,v)/(r*r))*(1-t**3)*flow*min(1,total/.47+.24)
            np.maximum(pigment[box],a,out=pigment[box])
            if gen and total>fork_at:
                trace(xy,heading+direction*rng.uniform(.45,1.08),length*rng.uniform(.20,.42),
                      radius*rng.uniform(.43,.69),gen-1,flow*.86)
                fork_at+=rng.uniform(.21,.38)*length
                direction=-direction
            xy+=vec*step
            total+=max(.018,step*np.linalg.norm(delta))
    for i in range(28):
        x=rng.uniform(.05,.95)*w
        y=rng.uniform(.16,.89)*h
        trace((x,y),rng.uniform(-2.9,2.9),rng.uniform(6.4,19.5),rng.uniform(.069,.151),2,rng.uniform(.65,1))
    return gaussian_filter(pigment,.57)

def bake(name,low,high,rows,seed):
    p=model[name][:,:,:3].astype('f')
    h,w=p.shape[:2]
    ix=np.arange(nx,dtype='f')
    iy=np.arange(N,dtype='f')[rows]
    u,v=np.meshgrid(clamp(((ix+.5)/N-.013)/.633),clamp((1-(iy+.5)/N-low)/(high-low)))
    ij=[v*(h-1),u*(w-1)]
    def sample(values):return map_coordinates(values.astype('f'),ij,order=1,mode='nearest')
    points=np.stack([sample(p[:,:,i]) for i in range(3)],axis=-1)
    recess=sample(model[name+'_shadow'])
    dv,du=np.gradient(points,axis=(0,1))
    def noise(cell,key):
        field=np.random.default_rng(key).standard_normal((91,91,91),dtype='f')
        coords=np.moveaxis(points,-1,0)/cell
        a=map_coordinates(field,coords,order=1,mode='grid-wrap')
        return np.tanh(a*.83)
    a=noise(4.7,111)
    b=noise(1.47,222)
    c=noise(.51,333)
    d=noise(.203,444)
    e=noise(.098,555)
    cap=np.exp(-((b+.22*c+.09*d)/.102)**2)*ss(.08,.61,a)
    pad=ss(-.37,.52,c+.33*d)
    pore=ss(.26,.77,e+.23*d)
    vein=vessels(points,du,dv,seed)
    glow=gaussian_filter(vein,3.)
    side=abs(2*u-1)
    core=ss(.60,.99,v+.013*a)
    depth=ss(.05,.89,v+.025*a)
    if name=='lower':
        saddle=np.exp(-((points[:,:,0]-.22)/12.2)**2-((v-.46)/.24)**2)
    else:saddle=0.*a
    # Burgundy shadow, lighter cushions and broken, bluish underskin capillary paths.
    meat=mix([.443,.191,.169],[.241,.068,.074],depth)
    meat=mix(meat,[.458,.16,.147],.62*saddle)
    meat=mix(meat,[.05,.01,.016],core)
    meat*=lift(np.clip(.983+.125*a+.095*b+.05*c+.048*pad+.027*d-.15*recess-.09*cap,.6,1.32))
    meat[:,:,0]*=1-.38*vein-.22*glow
    meat[:,:,1]*=1-.51*vein-.30*glow-.24*cap
    meat[:,:,2]*=1-.15*vein-.22*glow
    meat[:,:,2]+=.013*cap+.017*glow
    # Vary submillimetre relief using isotropic object-space fields. Derive the tangent
    # gradient from the two non-orthogonal texture derivatives (cm per texel).
    height=.057*a+.047*b+.021*c+.008*d+.0034*e+.019*pad+.005*pore+.029*vein+.021*glow+.007*cap
    hy,hx=np.gradient(gaussian_filter(height,.66))
    tangent=du/lift(norm(du))
    skew=dot(dv,tangent)
    gx=hx/norm(du)
    gy=(hy-skew*gx)/norm(dv-lift(skew)*tangent)
    normal=np.stack((-gx,gy,np.ones_like(gx)),axis=-1)
    normal=.5+.5*normal/lift(norm(normal))
    ao=.924-.44*core-.073*depth-.15*recess+.038*b
    wet=.486+.22*core+.044*a+.051*b+.042*c+.021*e-.045*pad-.063*saddle-.036*glow
    # Pull the reflected stripe back into the local gum colour, then feather the roll.
    feather=ss(.70,.96,side)*(1-ss(.03,.365,v))*ss(133,140,points[:,:,2])*(1-ss(155,164,points[:,:,2]))
    meat*=lift(1-.14*feather)
    wet=wet*(1-.81*feather)+(.63+.021*b+.018*e)*.81*feather
    ao*=1-.092*feather
    normal=mix(normal,[.5,.5,1],feather*.67)
    orm=np.stack((ao,np.clip(wet,.30,.85),np.zeros_like(ao)),axis=-1)
    # Expand all charts into their guard bands, including the compressed terminus.
    for key,tex in [('BC',meat),('N',normal),('ORM',orm)]:
        xx=np.clip(np.arange(nx),round(.013*N)+1,round(.646*N)-2)
        yy=np.clip(iy,round((1-high)*N)+1,round((1-low)*N)-2).astype(int)-int(iy[0])
        images[key][rows,:nx]=np.uint8(clamp(tex[yy[:,None],xx])*255+.5)

bake('lower',.016,.477,slice(N//2,N),7285)
bake('upper',.523,.984,slice(0,N//2),9402)
for k,im in images.items():Image.fromarray(im).save(dest/(prefix+k+'.png'))
