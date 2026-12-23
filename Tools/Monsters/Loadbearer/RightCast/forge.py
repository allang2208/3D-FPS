"""Chased iron fittings and leather-bound right-hand grip. Keep the 19.4 cm pitch."""
from pathlib import Path
import sys,json
import numpy as np
from scipy.spatial.transform import Rotation
root=Path(sys.argv[1]);base=root/'Master'
cut=json.loads((root/'Receipts/cut.json').read_text())
axis=np.array(cut['axes']);pivot=np.array(cut['pivot_cm'])
steel=cut['uv']['iron'];black=cut['uv']['dark']
def unit(v):return v/np.linalg.norm(v)
def rot(a):return Rotation.from_euler('xyz',a,degrees=True).as_matrix()
class Part:
    def __init__(self):
        self.v=[];self.t=[];self.uv=[]
    def tri(self,a,b,c,uvs,metal):
        u,v,d=metal
        self.t.append([a,b,c])
        self.uv.append(np.array([u,v])+(np.array(uvs)-.5)*d*1.34)
    def grid(self,v,loop=True,metal=steel):
        start=len(self.v);n,m=v.shape[:2];self.v.extend(v.reshape(-1,3))
        for i in range(n if loop else n-1):
            for j in range(m):
                a=start+i*m+j;b=start+i*m+(j+1)%m
                c=start+(i+1)%n*m+(j+1)%m;d=start+(i+1)%n*m+j
                u0,u1=j/m,(j+1)/m
                v0,v1=i/(n if loop else n-1),(i+1)/(n if loop else n-1)
                self.tri(a,b,c,[(u0,v0),(u1,v0),(u1,v1)],metal)
                self.tri(a,c,d,[(u0,v0),(u1,v1),(u0,v1)],metal)
    def lathe(self,profile,at=(0,0,0),angles=(0,0,0),n=16,metal=steel):
        angle=np.arange(n)*np.pi*2/n
        ring=np.c_[np.cos(angle),np.sin(angle),angle*0.]
        v=np.array([ring*r+[0.,0.,z] for z,r in profile])@rot(angles).T+at
        start=len(self.v);self.grid(v,False,metal)
        for j in (0,len(profile)-1):
            center=len(self.v);self.v.append(v[j].mean(0))
            for k in range(n):
                l,r=(k,(k+1)%n) if j else ((k+1)%n,k)
                self.tri(center,start+j*n+l,start+j*n+r,[[.5,.5],ring[l,:2]*.46+.5,ring[r,:2]*.46+.5],metal)
    def ring(self,R,straight,tube,at=(0,0,0),angles=(0,0,0),n=10,m=10):
        # Parallel sides and rounded ends. Ring centreline runs in XZ, major axis Z.
        a=np.arange(n+(1 if straight else 0))*np.pi/n
        t=np.r_[a,a+np.pi]
        dirs=np.c_[np.cos(t),0*t,np.sin(t)]
        path=R*dirs;path[:len(a),2]+=straight;path[len(a):,2]-=straight
        b=np.arange(m)*np.pi*2./m
        x=path[:,None,:]+tube*(dirs[:,None,:]*np.cos(b)[None,:,None]+np.sin(b)[None,:,None]*[0,1,0])
        self.grid(x@rot(angles).T+at)
    def flange(self,layers):
        sectors=[]
        for z,w,d,r in layers:
            pts=[]
            for i,(x,y) in enumerate([(1,1),(-1,1),(-1,-1),(1,-1)]):
                for a in np.linspace(0,np.pi/2,5)+np.pi*.5*i:
                    pts.append([x*(w-r)+r*np.cos(a),y*(d-r)+r*np.sin(a),z])
            sectors.append(pts)
        self.grid(np.array(sectors))
    def save(self,name,append=None):
        v=np.array(self.v);t=np.array(self.t)
        f=v[t];N=np.cross(f[:,1]-f[:,0],f[:,2]-f[:,0])
        N/=np.maximum(1.e-7,np.linalg.norm(N,axis=1)[:,None])
        data=dict(V=v,T=t,uv=np.array(self.uv),norm=np.repeat(N[:,None,:],3,axis=1))
        if append:
            other=np.load(base/(append+'.npz'))
            data['T']+=len(other['V'])
            for k in list(data):data[k]=np.concatenate((other[k],data[k]))
        np.savez_compressed(base/(name+'.npz'),**data)
        print(name,len(data['T']))

def eyelet(part,radius,run,rod,o,angle,n,m):
    t=np.linspace(0,np.pi,n+1)
    t=np.r_[t,t+np.pi]
    d=np.c_[np.cos(t),t*0.,np.sin(t)]
    path=radius*d;path[:n+1,2]+=run;path[n+1:,2]-=run
    phi=np.arange(m)*np.pi*2/m
    # Swaged flats and polished bevels, with a heavier contact patch at each end.
    a=np.sign(np.cos(phi))*abs(np.cos(phi))**.76
    b=np.sign(np.sin(phi))*abs(np.sin(phi))**.76
    wall=rod*(1.+.06*abs(d[:,2])**6)
    tube=path[:,None]+wall[:,None,None]*(d[:,None]*a[None,:,None]+[0,1,0]*b[None,:,None])
    part.grid(tube@rot(angle).T+o)
link=Part()
eyelet(link,7.1,4.9,2.25,(0,0,0),(0,0,0),14,12)
# Forge seam and two stepped lips recessed into one side of each link.
link.lathe([(-2.7,2.18),(-2.4,2.64),(-1.83,2.67),(-1.6,2.49),(1.6,2.49),(1.83,2.67),(2.4,2.64),(2.7,2.18)],(7.1,0,0),n=12,metal=black)
link.save('SM_LB_ForgedLink')
grip=Part()
grip.lathe([(-37,4.5),(-36,7.4),(-34,8.2),(-33,9.6),(-29,9.6),(-27,8.1),(-25,6.72),(-20,6.38),
    (-14,6.70),(0,6.47),(18,6.52),(21.4,6.56),(22.8,8.4),(25,9.8),(28,10.35),(31,10.32),(32.5,8.6),
    (33.2,7.6),(34.7,6.9)],n=28,metal=black)
for z,r,width in [(-34,8.8,.76),(-31,10.05,1.7),(-27.2,8.55,.73),(23.4,9.6,.91),(26.7,10.35,1.18),(31.4,10.69,1.02)]:
    grip.lathe([(-width,r-.8),(-.65*width,r),(.65*width,r),(width,r-.8)],(0,0,z),n=24)
# Real spiral welt with edge stitching, rolled ferrules and eight peened heads per cap.
theta=np.linspace(0,17*np.pi,230);z=np.linspace(-24.9,22.15,len(theta))
def spiral(offset,radius,depth,n,material):
    radial=np.c_[np.cos(theta),np.sin(theta),theta*0.]
    angles=np.arange(n)*2*np.pi/n
    xyz=radial[:,None,:]*(radius+np.cos(angles)*depth)[None,:,None]+(z[:,None]+offset+np.sin(angles)*depth)[...,None]*[0,0,1]
    grip.grid(xyz,False,material)
spiral(0.,6.64,.44,7,steel)
spiral(.69,6.66,.18,5,black)
for a in range(0,360,45):
    for z,r in [(-29,9.12),(29.,9.91)]:
        grip.lathe([(-.2,1.35),(.55,1.42),(1.15,1.04),(1.31,.53)],rot([0,0,a])@[r,0,z],(0,90,a),8)
eyelet(grip,9.,1.5,2.87,(0,0,40.),(0,0,0),18,14)
grip.save('SM_LB_ChainHaft')
