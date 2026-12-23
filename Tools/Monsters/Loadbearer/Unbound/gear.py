"""Build the release collar, captive eye, one instanced link and the fitted chain grip in cm."""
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
stone=Part()
# The forged bands seat on the tapered foot. The lower lip clears the break surface.
stone.flange([(3,46,31,8),(3,55,40,9),(4.5,57,42,10),(7,57,42,10),
              (8,55.5,40.5,10),(16,55,40,10),(17,56.5,41.5,10),
              (19,56.5,41.5,10),(20,54.5,39.5,10),(20,44,28,6)])
for sign in [-1,1]:
    for x in [-39,-16,16,39]:
        stone.lathe([(0,3.6),(1.6,3.6),(2.7,2.75),(3.15,1.9)],(x,sign*39.8,12),(-90*sign,0,0),8)
    for y in [-26,26]:
        stone.lathe([(0,3.5),(1.3,3.5),(2.7,2.6)],(sign*54.8,y,12),(0,sign*90,0),8)
stone.lathe([(0,13),(10,13),(12,11),(16,9.5)],(-48,0,14),(0,-90,0))
stone.lathe([(0,10),(4,10),(5,8)],(53,0,12),(0,90,0),10)
stone.ring(11,0,3.65,(-69,0,14),n=16)
stone.save('SM_LB_OathStone','stele')
link=Part()
link.ring(7.,5.,2.3,n=8,m=8)
link.save('SM_LB_FetterLink')
grip=Part()
# Match the V18 rear hand's shaft. Subtract the -9 cm hand offset only once.
grip.lathe([(-34,6),(-32,9.4),(-30,9.4),(-29,8.2),(-26,8.2),(-25,6.7),
            (-18,6.9),(-15,7.7),(-10,7.3),(0,6.9),(9,6.8),(18,7.5),(23,7.4),
            (24,9),(27,9),(28,10.3),(30,10.3),(32,8),(34,6.8)],n=20,metal=black)
for z,r in [(-30,9.7),(-26,8.6),(25,9.4),(30,10.6)]:
    grip.lathe([(-1.8,r-.7),(-1.1,r),(1.1,r),(1.8,r-.7)],(0,0,z),n=16)
grip.ring(9.,0.,3.,(0,0,40),n=12)
grip.save('SM_LB_FetterGrip')
# UE X forward, Y right, Z up. The eye is at Y=0 in the local stone frame.
info=dict(eye=[-69.,0.,14.],grip_eye=[0.,0.,40.],link_pitch=19.4,links=8,
          link_radius=2.3,stone_mass_kg=89.,link_mass_kg=2.3,grip_mass_kg=9.,
          stone_linear_damping=.64,stone_angular_damping=3.15,link_angular_damping=4.1,
          pivot_cm=pivot.tolist(),axes=axis.tolist())
(base/'mount.json').write_text(json.dumps(info,indent=2))
