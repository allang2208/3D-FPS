"""Bake a periodic 144 cm leaf field, in linear space, from individual ridges of the 17 scanned profiles.
Blender background tool. The two outputs are GPU material buffers, not colour-graded review frames.
"""
import bpy, math, numpy as np, random,json,os,struct,zlib
from pathlib import Path
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
out=base/"PlanA27"
out.mkdir(exist_ok=True,parents=True)
rng=random.Random(713927)
scan=json.loads((base/"PlanA19/scan.json").read_text())["Litter"]["textures"]
pal=json.loads((base/"PlanA23/palette.json").read_text())
n=2048
cm=144.
ppu=n/cm
def texture(name,colorspace):
    tex=bpy.data.images.load(str(base/scan[name]),check_existing=False)
    tex.colorspace_settings.name=colorspace
    w,h=tex.size
    px=np.empty(w*h*4,np.float32)
    tex.pixels.foreach_get(px)
    return px.reshape((h,w,4))[::-1,:,:3].copy()
atlas=texture('BaseColor','sRGB')
rough=texture('Roughness','Non-Color')[:,:,0].copy()
def packed_png(path,channels):
    def chunk(tag,data):
        return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data)&0xffffffff)
    buf=np.rint(np.clip(channels,0,1)*255).astype('uint8')
    raw=b''.join(b'\0'+row.tobytes() for row in buf)
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',n,n,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(raw,5))+chunk(b'IEND',b''))
def blur(x,span):
    # Periodic, separable low pass. No seam at the UV repeat.
    for axis in (0,1):
        x=(np.roll(x,span,axis)+np.roll(x,-span,axis)+x*2.)*.25
    return x
H=np.zeros((n,n),np.float32)
A=np.zeros((n,n,3),np.float32)+np.array([.042,.025,.012],np.float32)
R=np.full_like(H,.82)
profiles=[]
for item in pal["leaves"]:
    cx,cy=item['center']
    vec=np.array(item["border"],np.float32)-[cx,cy]
    rays=np.linalg.norm(vec,axis=1)
    longest=int(np.argmax(rays+np.roll(rays,16)))
    a=math.atan2(*vec[longest,::-1])
    profiles.append((cx,cy,rays,a,longest))
total=0
def emit(cx,cy,L,angle,layer):
    # Z-test each creased blade against all lower leaves on a torus.
    global total
    total+=1
    rad=math.ceil(.59*L*ppu)
    dy,dx=np.ogrid[-rad:rad+1,-rad:rad+1]
    S=math.sin(angle);C=math.cos(angle)
    t=2*(C*dx+S*dy)/(L*ppu)
    w=2*(-S*dx+C*dy)/(L*ppu*rng.uniform(.43,.79))
    w=w+rng.uniform(-.2,.2)*(1.-t*t)
    outline=np.maximum(.00001,1.-np.abs(t)**rng.uniform(1.28,1.82))**rng.uniform(.62,.96)
    outline*=1.-.16*t+.04*np.sin(t*32.+angle)+.021*np.sin(t*59.-angle)
    iy,ix=np.nonzero((abs(t)<1.) & (abs(w)<outline))
    t=t[iy,ix];w=w[iy,ix]
    yy=(iy+cy-rad)%n;xx=(ix+cx-rad)%n
    x0,y0,d,a,i=rng.choice(profiles)
    p=t*np.where(t<0,d[(i+16)%32],d[i])*.9
    q=w*np.where(w<0,d[(i+8)%32],d[(i+24)%32])*.86
    u=p*math.cos(a)+q*math.sin(a);v=p*math.sin(a)-q*math.cos(a)
    j=np.floor((math.pi*.5-np.arctan2(v,u))*16/math.pi).astype(int)%32
    safe=np.minimum(1.,.94*np.minimum(d[j],d[(j+1)%32])/np.maximum(.01,np.hypot(u,v)))
    uu=np.rint(x0+u*safe).astype(int);vv=np.rint(y0+v*safe).astype(int)
    grain=atlas[vv,uu]
    lum=np.maximum(.004,grain@np.array([.2126,.7152,.0722],np.float32))
    rel=lum/.10856
    tone=rng.random()
    dye=np.array([.061,.029,.013])*(1-tone)+np.array([.188,.109,.049])*tone
    midrib=np.exp(-np.square(w*36.))
    height=layer+rng.uniform(-.12,.14)+.16*t*t+rng.uniform(.18,.37)*abs(w)+.043*midrib+.04*np.clip(rel,0.,1.7)
    take=height>H[yy,xx]
    shade=np.clip((2.32*rel)/(1.32+rel),.32,1.61)*(.88+.12*abs(w)+.085*midrib)
    bc=dye[None,:]*shade[:,None]*(.82+.18*np.clip(grain/lum[:,None],.32,1.6))
    a=yy[take];b=xx[take]
    H[a,b]=height[take];A[a,b]=bc[take];R[a,b]=.52+.31*rough[vv[take],uu[take]]
for row,col,z in [(24,26,.25),(22,20,.59),(18,17,.95),(12,13,1.27)]:
    for y in range(row):
        for x in range(col):
            emit(round((x+rng.random())*n/col),round((y+rng.random())*n/row),rng.triangular(6.,13.,10.),rng.uniform(0.,math.tau),z)
smooth=blur(blur(H,1),1)
nx=(np.roll(smooth,1,1)-np.roll(smooth,-1,1))*.42*ppu
ny=(np.roll(smooth,1,0)-np.roll(smooth,-1,0))*.42*ppu
inv=1./np.sqrt(1.+nx*nx+ny*ny)
ao=np.ones_like(H)
for size,weight in [(2,.32),(6,.29),(14,.16),(29,.10)]:
    z=blur(H,size)
    ao-=weight*np.maximum(0.,z-H)
ao=np.clip(ao,.3,1.)
col=A*(.57+.43*ao[:,:,None])
srgb=np.where(col<=.0031308,col*12.92,1.055*np.power(col,1/2.4)-.055)
packed_png(out/'T_HM_A27_BankCH.png',np.dstack((srgb,H/1.98)))
packed_png(out/'T_HM_A27_BankNRA.png',np.dstack((.5+.5*nx*inv,.5+.5*ny*inv,R,ao)))
(out/'bake.json').write_text(json.dumps(dict(seed=713927,width=n,pitch_cm=cm,blades=total,profiles=len(profiles),channels=["sRGB + height","normal XY + roughness + ambient occlusion"]),indent=2))
print("HM27 BAKED",total,"blades,",n,"square",flush=True)
