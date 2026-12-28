"""Bake material-specific microsurface normals and linear ORM. UV chart ownership follows the actual panels."""
import sys,os,json,shutil
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter,gaussian_filter1d,map_coordinates
kit=Path(__file__).resolve().parent.parent
sys.path[:0]=[str(kit),str(kit/'Atelier')]
from weave import extras,patches,hashnoise,bake_panel,put
from loom import root,a,g,unit,charts,swatches,mm,output
rng=np.random.default_rng(627)
def bell(f):return np.exp(-f*f)
def smooth(t):
    t=np.clip(t,0,1);return t*t*(3.-2*t)
def noise(dims,k=1.,d=1.):return hashnoise(dims,rng,k,d).astype('f')
def grid(size):
    y,x=np.meshgrid(np.linspace(0,1,size[0],dtype='f'),np.linspace(0,1,size[1],dtype='f'),indexing='ij')
    return y,x
def normal(z):
    dy,dx=np.gradient(z)
    return unit(np.stack([-dx,-dy,np.ones_like(dx)],2))
def pbr(albedo,z,occlusion,rough,metal):
    return np.clip(np.dstack((albedo,normal(z)*127.5+127.5,occlusion,rough,metal)),0,255).astype('B')
def bias(key,block):
    h,w=block.shape[:2]
    out=block.astype('f')
    H,S=grid((h,w));angle=2*np.pi*S
    dye=noise(H.shape,64,.53);tease=noise(H.shape,3,.27);nap=noise(H.shape,1.35,1.7)
    # Preserve soft, directional fibers. Avoid coating the entire piece with white grazing sheen.
    wool=key in ('Mantle','Shawl','Crown','Gorget')
    linen=key in ('Coat','Patch','Pocket','Welt') or key.startswith(('Sleeve_','Turn_'))
    fade=.027*dye+.031*tease+.019*nap
    if wool:
        fade+=.075*nap+.036*noise(H.shape,7.,.54)
    # Contact darkening is attached to the overlap in panel coordinates.
    recess=np.zeros_like(H)
    if key=='Mantle':
        t=np.sin(angle);c=np.cos(angle)
        pin=bell(np.arctan2(np.sin(angle+.325),np.cos(angle+.325))/.26)
        drop=np.clip(.635+.185*t-.105*np.cos(2*angle)+.22*pin+.124*np.maximum(-c,0)**4+.061*np.sin(3*angle+.4),.4,.973)
        recess=.33*bell((H-drop)/.044)+.30*(1.-smooth((H-drop+.2)/.23))
    elif key=='Shawl':
        phase=11.8*H+2.*np.sin(angle+.325)+.78*np.sin(4*angle)
        recess=.10*(.5-.5*np.cos(phase))+.30*bell(H/.126)
    elif key=='Coat':
        margin=np.minimum(S,1.-S)
        recess=.18*bell((H-.05)/.097)+.15*bell((margin-.009)/.009)
        recess+=.072*bell((margin-.097)/.009)
        fade-=.09*smooth((H-.87)/.13)
    elif key.startswith('Sleeve'):
        recess=.23*bell((H-.16)/.12)+.26*bell((H-.821)/.029)
    elif key.startswith('Leg'):recess=.15+.15*bell((H-.832)/.046)
    elif key=='Tunic':recess=.126+.13*bell(H/.11)
    elif key=='Scarf':recess=.085+.089*np.sin(17*H+np.sin(angle*2.35))**2
    elif key=='Gorget':recess=.15+.15*bell(H/.28)
    wear=(.6+.16*tease+.12*nap)*bell((1-H)/.044)
    out[:,:,:3]*=(1.+fade-.63*recess)[...,None]
    out[:,:,:3]+=wear[...,None]*np.array([21.,17.,11.] if wool else [8.,6.,3.])
    n=out[:,:,3:6]/127.5-1.
    # Yarn at two physical scales, plus the sculpt normal already transferred from the high surface.
    f=normal(.109*nap+.103*tease+.052*noise(H.shape))
    n[:,:,:2]+=.73*f[:,:,:2];n[:,:,2]=np.maximum(n[:,:,2],.45)
    out[:,:,3:6]=unit(n)*127.5+127.5
    out[:,:,6]=np.clip((.47*out[:,:,6]+132)*(1-recess),78,255)
    R=231. if wool else 213. if linen else 220.
    out[:,:,7]=np.clip(R+(out[:,:,7]-192)*.30+6.4*dye+5.3*nap+6.9*tease-6.*wear,188. if wool else 171.,250.)
    out[:,:,8]=0.
    return np.clip(out,0,255).astype('B')
def textiles():
    for i,(table,size,label)in enumerate([(charts,4096,'Cloth'),(extras,2048,'Trims')]):
        atlas=np.empty((size,size,9),dtype='B');atlas[:]=[40,40,40,128,128,255,255,224,0]
        for j,(key,rect)in enumerate(table.items()):
            field=bake_panel(key,*rect[2:],10*i+j)
            put(atlas,rect,bias(key,field))
            print('Warp transfer',key,flush=True)
        if i:
            for j,(key,rect) in enumerate(patches.items()):
                h,w=rect[3],rect[2];y,x=grid((h,w))
                m=noise(x.shape,24);fine=noise(x.shape)
                block=mm('Linen')[(y*950).astype(int),(x*910).astype(int)].astype('f')
                d=np.minimum.reduce([x,y,1-x,1-y]);seam=bell((d-.048)/.008)+bell((d-.077)/.005)
                stitch=seam*(np.mod((x+y)*23.,1.)<.56)
                block[:,:,:3]*=(1+.051*m+.031*fine-.25*seam+.114*stitch-.14*bell(d/.018))[:,:,None]*np.array([[.89,.86,.83],[.97,.945,.904],[.92,.901,.862]][j])
                nx=normal(.45*stitch-.35*seam)
                block[:,:,3:6]=unit(block[:,:,3:6]/127.5-1+nx*[1,1,0])*127.5+127.5
                put(atlas,rect,bias(key,block))
        output(atlas,label)
def findings():
    out=np.zeros((2048,2048,9),'B')
    size=(1024,512);h,w=size
    y,x=grid(size);x=(x-.06)/.88;y=(y-.06)/.88
    edge=np.minimum.reduce([abs(x),abs(1.-x),abs(y),abs(1.-y)])
    for k,col in enumerate([(59,38,25),(96,57,34),(173,117,53),(208,197,166),(26,35,54),(49,99,142),(180,152,110),(34,25,19)]):
        grain=noise(size);hide=noise(size,4,1.6);cloud=noise(size,56,.79);m=noise(size,15,.8)
        H=.05*grain;A=245+grain*4;M=np.zeros_like(x);base=np.zeros((h,w,3),'f')+col
        if k in (0,1,7):
            # Dry grain on the field, burnished shoulders only where the leather folds around a welt.
            curl=noise(size,6.,.32)
            pores=bell((hide+.54*curl+.33*m+.16*grain)/.14)
            pull=bell((y+.097*x+.043*m+.012*hide-.61)/.008)
            crack=bell((noise(size,24.,.35)+.18*hide+.085*grain)/.069)
            edgewear=bell(edge/(.032+.017*smooth(m+.3)))
            abrasion=np.clip(.68*edgewear+.58*smooth((1.25*cloud+m-.94)/2.5),0.,1.)
            base+=(5.6*cloud+4.9*m+3.9*hide+2.63*grain-7*pores-6*crack)[:,:,None]*[1.,.86,.67]
            base+=abrasion[:,:,None]*[44.,31.,20.]
            H+=.16*hide+.07*curl-.164*pores-.09*crack-.08*pull
            A-=24*pores+18*crack+12*pull
            R=np.clip((182 if k==0 else 171 if k==1 else 207)+11*hide+11*cloud+8*m-43*edgewear-14*abrasion+14*pores,112,235)
        elif k==2:
            # Oxide is a dielectric layer over conductive metal. Keep scratches directional.
            oxide=smooth((cloud+.73*m-.24)/1.63)
            scuff=bell((noise(size,1.15,51)+.16*grain+.26*m)/.103)
            edgewear=bell(edge/.056)
            base+=(7*hide+5*grain+7*m+12*scuff)[:,:,None]
            base+=(edgewear[:,:,None]*[41.,35.,22.]-oxide[:,:,None]*[100.,60.,14.])
            M=np.clip(248-181*oxide+7*edgewear,0,255)
            R=np.clip(111+55*oxide+10*m+8*grain-30*edgewear+14*scuff,71,200)
            H+=.071*hide+.035*m-.048*scuff;A-=oxide*27.
        elif k==6:
            pages=noise(size,1.2,112)
            base+=(19*pages+3*grain+6*cloud)[:,:,None]
            H=.21*pages;R=207+12*pages
        else:
            base+=(5*grain+4.6*m+4.6*cloud)[:,:,None]
            H+=.12*noise(size,2,.31);R=214+9*m+7*grain
        i,j=divmod(k,4);out[h*i:h*(i+1),w*j:w*(j+1)]=pbr(base,H,A,R,M)
    output(out,'Findings')
def keratin():
    # 16 ivory tiles. UV Y is the growth direction from buried root to exposed point.
    out=np.empty((2048,2048,9),'B')
    for k in range(16):
        size=(512,512);v,u=grid(size);x=(u-.5)/.45;y=(v-.05)/.90
        cloud=noise(size,56);patch=noise(size,14,.65);pore=noise(size,1.36,.83)
        strand=noise(size,22,.102)
        curve=y+.195*x*x+.012*cloud+.005*patch
        lines=bell(np.sin(curve*54+.9*np.sin(curve*21)+.095*strand)/.30)
        veil=.5+.5*np.cos(curve*9.+cloud*.42)
        stripe=bell(x/.099)
        rootshade=1-smooth((y-.025)/.48)
        tip=smooth((curve-.87)/.17)
        polish=smooth((curve-.56)/.46)*(.58+.18*patch)+.1*stripe
        stain=smooth((cloud+.72*patch-1.31)/1.2)
        lum=5*cloud+3.6*patch+2.35*pore+2.85*strand+2.6*lines+6*stripe-46*rootshade-11*stain
        base=np.array([205.,201.,186.])+rng.uniform(-6,6)+lum[...,None]
        base+=veil[...,None]*[2,3,7]+tip[...,None]*[11,7,4]+rootshade[...,None]*[-8,-5,2]
        R=np.clip(172+28*rootshade-43*polish+10*cloud+5.5*pore+5*patch+4.5*strand,107,224)
        A=np.clip(249-76*rootshade-9*stain+2.7*patch,118,255)
        H=.027*pore+.068*strand+.089*lines+.035*patch+.072*cloud+.18*stripe
        y0=k//4*512;x0=k%4*512
        out[y0:y0+512,x0:x0+512]=pbr(base,H,A,R,np.zeros_like(x))
    output(out,'Keratin')
if __name__=='__main__':
    textiles();findings();keratin()
    (a/'shell_surfaces.json').write_text(json.dumps(dict(Cloth=charts,Trims={**extras,**patches},Findings=swatches,Keratin=dict(tiles=16,resolution=2048,metallic=0),seed=627),indent=2))
