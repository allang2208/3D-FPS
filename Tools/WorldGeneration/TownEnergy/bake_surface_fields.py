"""Author the scalar fields used by the town crystal materials (linear channels).
Works on geometry dimensions, not on a photo. Python 3.11, NumPy, SciPy and OpenCV.
"""
from pathlib import Path
import json
import sys
import math
import cv2
import numpy as np
from scipy.ndimage import map_coordinates, gaussian_filter

out = Path(sys.argv[1]) / 'Surface'
out.mkdir(exist_ok=True, parents=True)
gen = np.random.default_rng(4121226)
fields = {}


def sat(x):
    return np.clip(x, 0., 1.)


def smooth(a, b, x):
    t = sat((x-a)/(b-a))
    return t*t*(3.-2.*t)


def write(name, data):
    arr = np.stack([sat(v) for v in data.values()], axis=-1)
    # Numerical PBR data is linear. Alpha is a fourth scalar, not coverage.
    raw = np.uint8(np.rint(arr*255.))
    suffix = 'T_TE_'+name
    image = raw[..., [2, 1, 0, 3] if raw.shape[2] == 4 else [2, 1, 0]]
    if not cv2.imwrite(str(out / (suffix+'.png')),image,[cv2.IMWRITE_PNG_COMPRESSION,5]):
        raise OSError(suffix)
    fields[suffix] = dict(size=list(raw.shape[:2]), channels=list(data))
    print('Baked',suffix,raw.shape,flush=True)


def coords(n):
    v=(np.arange(n,dtype=np.float32)+.5)/n
    return np.meshgrid(v,v)


def noise(n, width, height=None):
    """Bicubic periodic field. Integer lattice sizes allow mip-safe repetition."""
    small = gen.standard_normal((height or width, width),dtype=np.float32)
    # Periodic overlap instead of duplicating the first row at the end.
    x,y=coords(n)
    return map_coordinates(small,[y*small.shape[0],x*width],order=3,mode='grid-wrap')


def normalize(x):
    return (x-x.mean())/(x.std()+1.e-6)


def masonry():
    # UV1 is authored over the entire plate, width 560 cm. Stains do not repeat by block.
    n=2048
    x,y=coords(n)
    x=(x-.5)*560.
    y=(y-.5)*560.
    r=np.hypot(x,y)
    a=np.arctan2(y,x)
    fine=gen.standard_normal((n,n),dtype=np.float32)
    growth=noise(n,21)*.57+noise(n,62)*.41+noise(n,183)*.25
    grit=noise(n,337)*.50+noise(n,725)*.28+fine*.22
    # Follow the twelve inner blocks and sixteen outer blocks, including their angular offset.
    step=np.where(r<170.91,np.float32(math.tau/12),np.float32(math.tau/16))
    shift=np.where(r<170.91,np.float32(0),np.float32(math.pi/16))
    ray=np.abs((a+shift+.5*step)%step-.5*step)*r
    ring=np.minimum(np.abs(r-102.195),np.minimum(np.abs(r-170.91),np.abs(r-270.)))
    distance=np.where(r<101.,ring,np.minimum(ring,ray))
    irregular=distance+.39*grit+.23*growth
    # Signed distance to each chamfered steel footplate in its own radial frame.
    u=(np.abs(x)+np.abs(y))*.70710678-221.94
    v=(np.abs(x)-np.abs(y))*.70710678
    plate=np.maximum(np.maximum(np.abs(u)-25.875,np.abs(v)-24.6),
                     (np.abs(u)+np.abs(v)-45.075)*.70710678)
    bolt=np.hypot(np.abs(u)-18.75,np.abs(v)-17.4)
    contact=(1.-smooth(-1.,6.8,plate+.36*grit))*.82
    runoff=(1.-smooth(0.,9.,np.abs(np.abs(v)-17.4+1.35*growth)))*smooth(7.,20.,u)*(1.-smooth(25.,46.,u+2.*growth))
    oxide=sat((.63*(1.-smooth(0.,8.,plate))+runoff*.73+(.58*(1.-smooth(5.,18.,bolt))))*
              (.52+growth*.22+grit*.48)) * smooth(-2.,.8,plate)
    dark=sat(.68*(1.-smooth(0.,4.8,irregular))+contact+.23*(1.-smooth(.3,13.,distance)))
    lip=smooth(.43,1.7,irregular)*(1.-smooth(1.95,4.9,irregular))
    # Mineral veins start at real seams and lose width in the centre of each stone.
    scars=np.zeros_like(r)
    def fracture(point, heading, length, width, depth):
        p=point
        tangent=heading
        count=max(4,int(length/1.1))
        for j in range(count):
            tangent+=gen.normal(0,.26)
            angle=tangent+gen.normal(0,.34)
            q=p+np.array([math.cos(angle),math.sin(angle)])*1.1
            cv2.line(scars,tuple(np.int32(n*(p/560.+.5))),tuple(np.int32(n*(q/560.+.5))),
                     float(.78*(1.-.67*j/count)),max(1,round(width*(1.-.65*j/count))))
            if depth and j>1 and gen.uniform()<.075:
                fracture(q,angle+gen.choice([-1,1])*.72,length*.39,width*.67,depth-1)
            p=q
    for i in range(16):
        if i in (1,6,9,14):continue
        ang=(i-.5)*math.pi/8
        rad=gen.uniform(193,262)
        fracture(np.array([math.cos(ang),math.sin(ang)])*rad,ang+gen.choice([-1,1])*1.77,
                 gen.uniform(13,43),gen.uniform(1.,2.7),2)
    scars=gaussian_filter(scars,.62)
    dark=sat(dark+scars*.98)
    lichen=smooth(.52,1.21,growth+grit*.62+.085*fine+.5*dark)*(1.-smooth(1.,16.,distance))
    lichen+=smooth(1.35,1.87,growth+.62*grit)*.38
    wear=sat(.18+.16*grit+.07*growth+lip*(.52+.31*grit)-scars)
    write('Masonry',dict(cavity=dark,edge=wear,lichen=lichen,rust=oxide))


def forged():
    n=1024
    brush=noise(n,25,362)
    hammer=noise(n,16)*.8+noise(n,52)*.36+noise(n,147)*.19
    fine=gen.standard_normal((n,n),dtype=np.float32)
    spots=noise(n,115)*.5+noise(n,304)*.34+noise(n,28)*.23
    pits=smooth(.96,1.56,spots+.13*fine)
    scratches=np.zeros_like(brush)
    for _ in range(1360):
        q=gen.uniform(0,n,2)
        phi=gen.normal(0,.098) if gen.uniform()<.85 else gen.normal(1.1,.38)
        end=q+np.array([math.cos(phi),math.sin(phi)])*gen.uniform(2.,104.)
        for a in (0,n,-n):
            for b in (0,n,-n):
                cv2.line(scratches,tuple(np.int32(q+[a,b])),tuple(np.int32(end+[a,b])),float(gen.uniform(.28,.98)),1)
    scratches=gaussian_filter(scratches,.67,mode='wrap')
    height=hammer*.65+brush*.032+fine*.012-pits*.23-scratches*.13
    dx=(np.roll(height,-1,1)-np.roll(height,1,1))*.5
    dy=(np.roll(height,-1,0)-np.roll(height,1,0))*.5
    dx=-dx*1.42
    dy=-dy*1.42
    z=1./np.sqrt(dx*dx+dy*dy+1.)
    scale=sat(.26+spots*.33+.12*brush+.07*fine+.31*pits)
    polish=sat(.41+hammer*.16+brush*.083+scratches*1.29+.066*fine-.36*pits)
    write('Forged',dict(normal_x=.5+.5*dx*z,normal_y=.5+.5*dy*z,oxide=scale,polish=polish))


def pool():
    """Accumulate bent light paths on the central 202 cm receiving stone."""
    n=1024
    u,v=coords(n)
    dx=u-.5
    dy=v-.5
    r=np.hypot(dx,dy)
    a=np.arctan2(dy,dx)
    # Rhombohedral cleavages split the six lobes, which fade before the brass ring.
    lobe=.5+.5*np.cos(a*6.+.19)
    mask=(1.-smooth(.115,.43+.037*lobe,r))*(.70+.3*lobe)
    h=noise(n,6)+.285*noise(n,15)+.057*noise(n,31)+.008*noise(n,71)
    sy,sx=np.gradient(h)
    sy=normalize(sy)*.032
    sx=normalize(sx)*.032
    def focus(depth):
        caustic=np.zeros(n*n,dtype=np.float32)
        for f in np.linspace(depth-.042,depth+.042,10):
            x=np.int32((u+sx*f)*n).clip(0,n-1)
            y=np.int32((v+sy*f)*n).clip(0,n-1)
            caustic+=np.bincount((y*n+x).ravel(),weights=mask.ravel(),minlength=n*n)
        field=gaussian_filter(caustic.reshape(n,n)*.1,1.58)
        return sat((field-.21)*.28)
    warm=focus(.93)
    hot=focus(1.085)
    scatter=gaussian_filter(warm,14)*1.13
    write('Caustic',dict(shallow=warm,deep=hot,scatter=scatter))


def inclusions():
    n=1024
    field=noise(n,6,4)*.48+noise(n,26,11)*.24+noise(n,89,33)*.13
    brushed=noise(n,195,13)*.32+noise(n,503,32)*.26
    flecks=np.zeros_like(field)
    for _ in range(2005):
        x,y=gen.integers(0,n,2)
        d=1 if gen.uniform()<.86 else 2
        cv2.ellipse(flecks,(int(x),int(y)),(d,1),float(gen.uniform(-75,75)),0.,360.,float(gen.uniform(.42,1.)),-1)
    flecks=gaussian_filter(flecks,.66,mode='wrap')
    write('Silk',dict(cloud=.45+field*.34,needle=.48+brushed*.48,spark=flecks))


if __name__=='__main__':
    cv2.setNumThreads(3)
    for job in (masonry,forged,pool,inclusions):job()
    (out/'channels.json').write_text(json.dumps(fields,indent=2),encoding='utf8')
