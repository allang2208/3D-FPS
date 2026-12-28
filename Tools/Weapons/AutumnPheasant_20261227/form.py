"""Autumn pheasant. Art coordinates, unitless length 1000. No source faces or UVs imported."""
import sys,os,pickle,math
from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator
from math import sin,cos,pi
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
WORK=ROOT/'Work'/HERE.name/'R3'
WORK.mkdir(exist_ok=True,parents=True)
BASE=WORK/'Master'
BASE.mkdir(exist_ok=True)
sys.path.insert(0,'F:/FPSGAMEData/Caches/Authoring/Weapons/RedLaser_20261219/py')
import rectpack
from collections import defaultdict

WALNUT,BLUE,SILVER,DARK,GOLD,RUBBER,SATIN,OXIDE,GEM=range(9)
SHEETS=['Walnut','Bluing','Chase']
parts=[]
def unit(v):
    return v/np.maximum(1e-12,np.linalg.norm(v,axis=-1,keepdims=True))
def arc(v):
    ds=np.linalg.norm(np.diff(v,axis=0),axis=-1)
    if ds.ndim>1:ds=ds.mean(1)
    return np.r_[0,np.cumsum(ds)]
def add(name,bone,mat,sheet,grid,priority=1.,caps=True,loop=False):
    v=np.asarray(grid,dtype=float)
    m,n=v.shape[:2]
    xyz=v.reshape(-1,3).tolist()
    a=arc(np.concatenate([v,v[:1]]) if loop else v)
    b=arc(np.concatenate([v,v[:,:1]],axis=1).transpose(1,0,2))
    b=np.maximum.accumulate(b+np.arange(n+1)*1e-5)
    charts=[(a[-1]*priority,b[-1]*priority)]
    faces=[];uv=[];chart=[]
    for i in range(len(a)-1):
        for j in range(n):
            k=(j+1)%n;t=((i+1)%m)*n
            # Fixed diagonal shared with the baker.
            faces.extend(((i*n+j,i*n+k,t+k),(i*n+j,t+k,t+j)))
            l,r=a[i]/a[-1],a[i+1]/a[-1];s,h=b[j]/b[-1],b[j+1]/b[-1]
            uv.extend((((l,s),(l,h),(r,h)),((l,s),(r,h),(r,s))))
            chart.extend([0,0])
    if caps and not loop:
        for row in [0,m-1]:
            rim=v[row];ctr=rim.mean(0)
            xyz.append(ctr.tolist())
            # Monotone fan for planar and swept end plates. No shared texels.
            angle=2*pi*np.arange(n)/n
            radius=max(.02,b[-1]/pi)
            charts.append((radius*priority*.60,radius*priority*.60))
            uvq=np.stack([.5+.5*np.cos(angle),.5+.5*np.sin(angle)],1)
            for j in range(n):
                s,t=(j,(j+1)%n) if row else ((j+1)%n,j)
                faces.append((row*n+s,row*n+t,len(xyz)-1))
                uv.append((uvq[s],uvq[t],[.5,.5]));chart.append(len(charts)-1)
    f=np.asarray(faces,int);xyz=np.asarray(xyz)
    uv=np.asarray(uv)
    p,q,r=xyz[f].transpose(1,0,2)
    if (np.cross(q-p,r-p)*p).sum()<0:f=f[:,::-1];uv=uv[:,::-1]
    parts.append(dict(name=name,bone=bone,mat=mat,sheet=sheet,v=xyz,f=f.copy(),uv=uv.copy(),charts=charts,chart=np.array(chart)))
def signpow(x,k):
    return np.sign(x)*np.abs(x)**k
def loft(name,bone,mat,sh,sections,n=32,expo=.65,axis=0,priority=1.,loop=False):
    rings=[]
    a=np.arange(n)*2*pi/n
    for row in sections:
        x,y,z,w,h=row[:5];e=row[5] if len(row)>5 else expo
        u,v=w*signpow(np.cos(a),e),h*signpow(np.sin(a),e)
        xx=x+v*(row[6] if len(row)>6 else 0)
        rings.append(np.roll(np.stack([xx,y+u,z+v],1),axis,axis=1))
    add(name,bone,mat,sh,rings,priority,loop=loop)
def bezel(name,bone,mat,sh,x0,x1,y,z,w,h,edge=.25,exp=.24,axis=0,n=20,priority=1):
    r=min(edge,(x1-x0)*.48,w*.8,h*.8)
    seq=[]
    for x,sgn,ts in [(x0,1,[0,.293,1]),(x1,-1,[1,.293,0])]:
        for k in ts:
            d=r*(1-(1-(1-k)**2)**.5)
            seq.append((x+sgn*r*k,y,z,w-d,h-d))
    loft(name,bone,mat,sh,seq,n,exp,axis,priority)
def bez(controls,n=16):
    t=np.linspace(0,1,n)[:,None]
    p=list(map(np.array,controls))
    while len(p)>1:p=[p[i]*(1-t)+p[i+1]*t for i in range(len(p)-1)]
    return p[0]
def sweep(name,bone,mat,sh,path,width,depth,n=10,ex=.65,priority=1):
    p=np.array(path)
    t=unit(np.gradient(p,axis=0))
    b=unit(np.cross(t,[0.,1.,0.]))
    up=unit(np.cross(b,t))
    phi=np.arange(n)*2*pi/n
    u=signpow(np.cos(phi),ex);v=signpow(np.sin(phi),ex)
    w=np.broadcast_to(width,len(p));d=np.broadcast_to(depth,len(p))
    rows=p[:,None,:]+(b*w[:,None])[:,None,:]*u[None,:,None]+(up*d[:,None])[:,None,:]*v[None,:,None]
    add(name,bone,mat,sh,rows,priority)
def profile(points):
    a=np.array(points)
    return PchipInterpolator(a[:,0],a[:,1:],extrapolate=True)
def timber(name,bone,curve,xs,expo,tilt=0,mat=WALNUT,sh=0,priority=1):
    def section(x):
        z0,z1,w=curve(x)
        return (x,0,(z0+z1)/2,w,(z1-z0)/2,expo,tilt*np.clip((x-917)/58,0,1))
    loft(name,bone,mat,sh,[section(x) for x in xs],48,priority=priority)
def side_y(curve,x,z,e=.6):
    a,b,w=curve(x)
    q=np.clip(abs((2*z-a-b)/(b-a)),0,.999)
    return w*(1-q**(2/e))**(e/2)
def pack():
    for sh,label in enumerate(SHEETS):
        boxes=[(i,j,w,h) for i,p in enumerate(parts) if p['sheet']==sh for j,(w,h) in enumerate(p['charts'])]
        # Small end faces stay continuous. Side ribbons receive most of the sheet.
        pad=7 if sh==2 else 10
        def dims(a,scale):
            i,j,w,h=a
            if sh==2 and j: w=h=min(.38,(w+h)*.32)
            return max(4,round(w*scale))+pad,max(4,round(h*scale))+pad
        def solve(scale):
            if sh==0:
                # Long split atlas. Exact rectangles for the two timber shells.
                return
            pk=rectpack.newPacker(pack_algo=rectpack.MaxRectsBssf,sort_algo=rectpack.SORT_LSIDE,rotation=True)
            pk.add_bin(4096,4096)
            for a in boxes:pk.add_rect(*dims(a,scale),rid=a)
            pk.pack()
            res=pk.rect_list()
            if len(res)==len(boxes):return [(q[5],q[1:5],dims(q[5],scale)[0]!=q[3]) for q in res]
        if sh==0:
            # Both long seams run parallel. Caps form a dedicated end column.
            row=[(0,0,3420,2290),(0,2290,3420,1806)]
            caps=[(3420,i*1024,676,1024) for i in range(4)]
            layout=[(q,row.pop(0) if q[1]==0 else caps.pop(0),False) for q in boxes]
        else:
            if sh==2:
                # Deterministic guillotine pack for the numerous jewellery strips.
                algo=rectpack.MaxRectsBssf
                rectpack.MaxRectsBssf=rectpack.GuillotineBssfSas
            high=min(4090/max(max(w,h) for i,j,w,h in boxes),4096/math.sqrt(sum(w*h for i,j,w,h in boxes)))
            lo=.0;layout=None
            for _ in range(10):
                s=(lo+high)*.5
                ans=solve(s)
                if ans:layout=ans;lo=s
                else:high=s
            if sh==2:rectpack.MaxRectsBssf=algo
            if not layout:raise RuntimeError(label)
            # Expand entire sheet along an unused margin.
            sx=4096/max(x+w for q,(x,y,w,h),rot in layout)
            sy=4096/max(y+h for q,(x,y,w,h),rot in layout)
            layout=[(q,(x*sx,y*sy,w*sx,h*sy),rot) for q,(x,y,w,h),rot in layout]
        area=0
        for (i,j,_,_),(x,y,w,h),rot in layout:
            p=parts[i];sel=p['chart']==j
            u=p['uv'][sel]
            if rot:u=np.stack([u[:,:,1],1-u[:,:,0]],-1)
            p['uv'][sel]=(u*[w-pad,h-pad]+[x+pad*.5,y+pad*.5])/4096
            area+=(w-pad)*(h-pad)*(1 if j==0 else .77)
        print(label,len(boxes),round(area/4096**2,3),flush=True)
def export():
    with (WORK/'parts.pkl').open('wb') as f:pickle.dump(parts,f,protocol=4)
    print(len(parts),sum(len(p['f']) for p in parts),flush=True)
