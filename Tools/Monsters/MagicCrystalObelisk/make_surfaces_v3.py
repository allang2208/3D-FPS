"""Deterministic tileable corundum, accretion disc and spectral flow textures.
Run with project Python (numpy + OpenCV). No concept pixels are sampled.
"""
import cv2
import numpy as np
from pathlib import Path
from math import cos, sin, pi

ROOT = (Path(__file__).resolve().parents[3] / "Content").resolve().parent
OUT = ROOT / "ArtProduction/SourceAssets/Monsters/MagicCrystalObelisk/GhostV3_20261212/Textures"
OUT.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(601212)
cv2.setNumThreads(5)
def sat(x):
    return np.clip(x, 0, 1)

def save(key, *channels):
    ch = [np.uint8(sat(v) * 255 + .5) for v in channels]
    arr = cv2.merge([ch[i] for i in ([2,1,0,3] if len(ch) == 4 else [2,1,0])])
    if not cv2.imwrite(str(OUT/f"T_Obelisk_{key}.png"),arr,[cv2.IMWRITE_PNG_COMPRESSION,4]):
        raise OSError(key)
    print("Wrote", key, arr.shape, flush=True)

def noise(n, size, ny=None):
    step = rng.normal(0,1,(ny or n,n)).astype('f')
    # include periodic guard texels for the interpolation kernel
    axis = np.arange(size,dtype='f')/size
    return cv2.remap(step, np.tile(axis*n,(size,1)), np.tile(axis[:,None]*(ny or n),(1,size)),
                     cv2.INTER_CUBIC,borderMode=cv2.BORDER_WRAP)

def sapphire():
    n = 4096
    cloud = np.zeros((n,n),'f')
    for k,gain in ((5,.45),(9,.3),(18,.20),(39,.13),(78,.085),(176,.05),(353,.03)):
        cloud += noise(k,n)*gain
    mapx = np.arange(n,dtype='f')[None,:] + noise(7,n)*82 + noise(19,n)*23 + noise(60,n)*4
    mapy = np.arange(n,dtype='f')[:,None] + noise(7,n)*68 + noise(14,n)*32 + noise(45,n)*6
    mapy += np.sin(mapx*2*pi/n)*175
    def warped(src):
        return cv2.remap(src,mapx,mapy,cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP)
    cloud=warped(cloud)
    silk=warped(noise(14,n,95)*.54+noise(46,n,320)*.31+noise(169,n,980)*.15)
    # Hierarchic mineral cleavages and capillary branches. Draw to a periodic
    # field, then use the same height signal for fracture relief & edge frost.
    mask=np.zeros((n,n),'f')
    def fork(pos,theta,length,width,power,depth):
        vec=np.array([cos(theta),sin(theta)])
        while length>2:
            step=min(length,rng.uniform(17,88)*max(.45,width*.45))
            theta+=rng.normal(0,.14)
            dest=pos+np.array([cos(theta),sin(theta)])*step
            a=pos%n
            b=a+dest-pos
            for offset in ((0,0),(-n,0),(n,0),(0,-n),(0,n)):
                p,q=a+offset,b+offset
                if min(p[0],q[0])>n or max(p[0],q[0])<0 or min(p[1],q[1])>n or max(p[1],q[1])<0: continue
                cv2.line(mask,tuple(p.astype(int)),tuple(q.astype(int)),float(power),max(1,round(width)))
            if depth and rng.random()<.15:
                fork(dest,theta+rng.choice([-1,1])*rng.uniform(.4,1.28),min(360,length)*rng.uniform(.28,.9),width*.52,power*.62,depth-1)
            pos=dest
            length-=step
            power*=.982
    for _ in range(128):
        fork(rng.random(2)*n,rng.uniform(0,2*pi),rng.uniform(180,1270),rng.uniform(.6,3.3),rng.uniform(.4,1.),2)
    mask=cv2.remap(mask,np.arange(n,dtype='f')[None,:]+noise(105,n)*3.4+noise(520,n)*.89,
                       np.arange(n,dtype='f')[:,None]+noise(151,n)*2.8+noise(672,n)*.91,
                       cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP)
    halo=cv2.GaussianBlur(mask,(0,0),4.0)
    grain=rng.normal(0,1,(n,n)).astype('f')
    pin=sat((grain-2.09)*.76)*sat(cloud+.34)
    fractures=mask*.43+halo*.73+cv2.GaussianBlur(mask,(0,0),13)*.74
    wisps=sat(.48+cloud*.38+silk*.095)
    sheen=sat((np.abs(cloud+.13*silk)-.55)*1.65)
    # Fine internal needles and feathering around conchoidal cleavage.
    dense=warped(noise(47,n)*.57+noise(111,n)*.23+noise(370,n)*.13+noise(1260,n)*.07)
    inclusions=np.exp(-np.square((cloud+.18*silk+.045*dense-.2)/.058))*sat(dense+.26)
    dust=pin*.215+grain*.013+inclusions*.077+.024*dense
    r=.038+wisps*.069+sheen*.068+fractures*.37+dust
    g=.079+wisps*.143+sheen*.117+fractures*.51+dust
    b=.165+wisps*.24+sheen*.144+fractures*.56+dust
    save("Sapphire_BC",r,g,b)
    h=cloud*1.23 + silk*.033+grain*.009+pin*.064-mask*.39+halo*.29
    dx=np.roll(h,1,axis=1)-np.roll(h,-1,axis=1)
    dy=np.roll(h,-1,axis=0)-np.roll(h,1,axis=0)
    iz=(1+dx*dx+dy*dy)**-.5
    save("Sapphire_NormalGL",.5+.5*dx*iz,.5+.5*dy*iz,.5+.5*iz)
    save("Sapphire_ORM",.98-mask*.23-pin*.12,.32+sheen*.123+silk*.043+mask*.27+grain*.019+dense*.037,
         np.full((n,n),.045,'f'))

def normals(name,h,strength):
    dx=(np.roll(h,1,1)-np.roll(h,-1,1))*strength
    dy=(np.roll(h,-1,0)-np.roll(h,1,0))*strength
    inv=(1+dx*dx+dy*dy)**-.5
    save(name+"_NormalGL",.5+.5*dx*inv,.5+.5*dy*inv,.5+.5*inv)

def field(x,y,freq,offset=0.):
    grid=rng.normal(0,1,(256,256)).astype('f')
    return cv2.remap(grid,(x*freq+offset).astype('f'),(y*freq+offset).astype('f'),
                     cv2.INTER_CUBIC,borderMode=cv2.BORDER_WRAP)

def basalt():
    # Layered fracture planes, pale chips, hairline faults, and wet mica.
    n=2048
    y,x=np.mgrid[:n,:n].astype('f')/n
    a=noise(6,n)*.48+noise(20,n)*.26+noise(48,n)*.13+noise(128,n)*.07+noise(400,n)*.035
    b=noise(8,n)*.52+noise(35,n)*.15+noise(80,n)*.085+noise(165,n)*.07
    dust=noise(480,n)*.41+noise(890,n)*.32+noise(1490,n)*.27
    grain=noise(1994,n)
    plies=(y*12.+x*3.+a*1.22+b*.34)
    bed=np.mod(plies,1.)
    v=sat(2.4*(noise(8,n)*.45+noise(31,n)*.18+dust*.23))
    band=np.exp(-np.square((bed-.11)/.091))*v
    groove=np.exp(-np.square((bed-.04)/.04))*v
    chip=sat((np.abs(a+.53*b)-.42)*6.)
    fleck=sat((dust*1.4+grain*.24+a*.32-.81)*2.1)
    pit=sat(-(dust*1.1+grain*.38+1.16)*2.1)
    ridge=np.exp(-np.square((a+.53*b-.38)/.056))*sat(b+.35)
    hair=np.exp(-np.square((b-a*.69+.075)/.022))*sat(a*1.37+.58)
    h=.26*a+.16*b+.07*chip+.047*band-.112*groove-.064*hair+.04*dust+.021*grain-.085*pit
    lum=.214+.066*a+.047*b+.051*chip+.077*band-.11*groove+.037*dust+.018*grain+.093*fleck-.07*pit+.155*ridge-.134*hair
    ochre=sat(b-a-.22)*.023
    save('Shale_BC',lum*.91+ochre,lum*.96,lum*1.025-ochre*.8)
    normals('Shale',h,2.13)
    save('Shale_ORM',.96-.43*groove-.4*pit-.32*hair,.605+.12*chip-.15*band+.11*dust-.24*fleck+.12*pit,.016+.15*fleck)

def vortex():
    n=2048
    y,x=np.mgrid[:n,:n].astype('f')/n*2-1
    y=-y
    r=np.hypot(x,y)
    a=np.arctan2(y,x)
    # A warped turbulent gas field sampled in a rotating frame; the dark
    # center is genuine geometry and the outer filaments dissolve to zero.
    def twist(scale,k):
        t=k*np.log(r+.073) + scale*(field(x,y,4.6,1)*.080+field(x,y,10)*.024+field(x,y,23)*.009)
        u=x*np.cos(t)-y*np.sin(t);v=x*np.sin(t)+y*np.cos(t)
        q=field(u,v,5)*.42+field(u,v,12)*.27+field(u,v,23)*.145+field(u,v,60)*.080+field(u,v,120)*.045+field(u,v,204)*.015
        return q
    f=twist(.7,2.17)
    g=twist(1.35,3.27)
    phi=a+2.77*np.log(.071+r)+.095*g+.05*f
    turbulence=sat(.39+f*.36+g*.24)
    arms=sat(.53+.29*np.sin(5*phi+g)+.14*np.cos(8*phi+.7)+.15*f)
    white=np.exp(-np.square((r-.172-.014*g)/.05))
    outside=sat((.96-r+f*.145+g*.075)/.79)
    power=(.15+.9*arms**2+1.05*turbulence**1.6+.13*g)*outside**1.77
    glow=(power+.32*white+.36*np.exp(-((r-.166)/.013)**2))*sat((r-.12)*30)
    spark=sat((rng.random((n,n),dtype='f')-.9996)*3333)*sat(1-r)*sat((r-.24)*9)
    alpha=sat((1.04-r+.13*g+.18*f)/.56)**1.45*sat((1-r)*8)
    save("Vortex_EM",glow*.79+spark*.6,glow*1.09+spark,glow*1.40+spark,alpha)

def fog():
    # Four distinct channels of turbulent vapor flow mapped on curved meshes.
    n=1536
    y,x=np.mgrid[:n,:n].astype('f')/n
    for i in range(3):
        xx=2*x-1
        u=xx+.19*field(xx,y*3,1.87)+.064*field(xx,y*4,4.8)+.023*field(xx,y*4,9)
        v=y+.042*field(xx,y,4)+.02*field(xx,y,8)
        flow=field(u,v*2.1,3.0)*.54+field(u,v*2.35,7.2)*.25+field(u,v*3.,14)*.14+field(u,v*3.0,32)*.08+field(u,v*3.25,69)*.041
        filament=np.exp(-np.square((flow-.12)*6))
        d=sat(.49+flow*.52+.14*filament+.055*field(u,v*5,70))
        blur=sat(1.-xx*xx)**2.74*sat(y*6)**1.35*sat((1.-y)*1.57)**1.51
        fade=sat((.62*d**1.7+.16*filament)*blur)
        save('Veil_%d_RGBA'%i,.108+.37*d,.347+.45*d,.59+.39*d,fade)

if __name__=='__main__':
    sapphire()
    basalt()
    vortex()
    fog()
