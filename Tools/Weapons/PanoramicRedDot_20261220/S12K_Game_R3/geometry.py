"""S12K only. Use Model_R2's pre-FBX streams in its exact Saiga12K frame."""
from seed import *
import numpy as np
stage=Z/'Source'
def get(name):
    return stage/name if (stage/name).is_file() else Y.parent/'Model_R2'/name
def binary(name,p,f,n,uv,ids):
    meta=dict(vertices=len(p),triangles=len(f),uv_sets=1,per_tri_mat=True)
    with (Y/(name+'.bin')).open('wb') as h:
        h.write((json.dumps(meta)+'\n').encode())
        for d,k in [(p,'f'),(f,'i'),(n,'f'),(uv,'f'),(ids,'i')]:np.ascontiguousarray(d,dtype=k).tofile(h)
    return len(f)
def sight(lod):
    a=np.load(get('stock_picatinny_%d.npz'%min(lod,2)))
    # R2 first rotates 180 degrees around Z, then changes handedness (Y).
    # Geometry Script uses clockwise winding in the reflected UE frame.
    p=a['p']*[-.1,.1,.1]
    k=a['s']==0 if lod==3 else a['s']!=3
    used,inverse=np.unique(a['f'][k].ravel(),return_inverse=True)
    p=p[used]; f=inverse.reshape(-1,3); n=a['n'][k]*[-1,1,1]
    uv=a['uv'][k].copy(); uv[:,:,1]=1.-uv[:,:,1]
    slots=a['s'][k].astype(int)
    if lod!=3:
        # A single, eye-facing analytic patch replaces the closed luminous disk.
        # This keeps the center at the socket and avoids two additive layers.
        c=np.array(spec['sockets_ue_cm']['AimCenter'])
        q=np.array([[0,-1,-1],[0,1,-1],[0,1,1],[0,-1,1]])
        t=np.array([[0,1,2],[0,2,3]])
        f=np.vstack([f,t+len(p)]);p=np.vstack([p,c+q*.24])
        n=np.concatenate([n,np.tile([-1,0,0],(2,3,1))])
        uv=np.concatenate([uv,np.asarray([[0,1],[1,1],[1,0],[0,0]])[t]])
        slots=np.r_[slots,3,3]
    return binary('optic%d'%lod,p,f,n,uv,slots)

def foot_frame():
    h=stage/'seat.raw'
    if not h.exists():h=Y/'seat.raw'
    b=h.read_bytes()
    nv,ni=np.frombuffer(b,dtype='i',count=2)
    p=np.frombuffer(b,dtype='f',count=nv*3,offset=8).reshape(-1,3)
    f=np.frombuffer(b,dtype='i',count=ni,offset=8+12*nv).reshape(-1,3)
    ids=np.frombuffer(b,dtype='i',offset=8+12*nv+4*ni)
    r=p[np.unique(f[ids==1])]
    feet=r[r[:,2]<-5]
    return [feet[feet[:,0]*sign>0] for sign in (-1,1)],float(r[:,0].max()),float(r[np.abs(r[:,0])>44,2].min())

def adapter(lod):
    feet,limit,base_z=foot_frame()
    pts=[];tris=[];ns=[];uv=[]
    # Flat faces in UE millimetres. Each surface supplies its own outward normal.
    def face(corners,out):
        q=np.asarray(corners,dtype=float)
        g=np.cross(q[1]-q[0],q[2]-q[0]);g/=np.linalg.norm(g)
        if np.dot(g,out)>0:q=q[::-1];g=-g
        off=len(pts);pts.extend(q*.1)
        axis=np.argsort(np.abs(g))[:2]
        for j in range(1,len(q)-1):
            t=np.array([0,j,j+1]);tris.append(off+t);ns.append(np.tile(-g,(3,1)))
            uv.append(q[t][:,axis]/32.)
    def beam(lo,hi,yz,open_top=False,open_bottom=False):
        q=np.asarray([[lo,y,z] for y,z in yz])
        r=q+[hi-lo,0,0]
        face(q,[-1,0,0]);face(r,[1,0,0])
        for j in range(len(q)):
            k=(j+1)%len(q);_,dy,dz=q[k]-q[j]
            if (open_top and dz==0 and dy<0) or (open_bottom and dz==0 and dy>0):continue
            face([q[j],q[k],r[k],r[j]],[0,dz,-dy])
    # The receiver support positions come from the two original Saiga feet.
    # Upper surfaces are expressed in the RailMount frame, not the optic's.
    for ft in feet:
        x0,y0,z0=ft.min(0);x1,y1,_=ft.max(0)
        beam(x0,x1,[(y0,z0),(y1,z0),(y1,base_z),(y0,base_z)],open_top=True)
    crown=1.5
    if lod==2:
        for left,right in [(-limit,-2.68),(2.68,limit)]:
            beam(left,right,[(-8.4,base_z),(8.4,base_z),(10.45,-1.05),(7.8,crown),(-7.8,crown),(-10.45,-1.05)])
        beam(-2.68,2.68,[(-8.4,base_z),(8.4,base_z),(10.45,-1.05),(-10.45,-1.05)])
    else:
        band=-.91
        beam(-limit,limit,[(-8.3,base_z),(8.3,base_z),(10.46,-1.25),(10.46,band),(-10.46,band),(-10.46,-1.25)],open_top=True)
        # Central recess clears the RD-01 lug. Teeth are also visible either side of the hood.
        edges=[-limit]
        for x in np.arange(-4,5)*9.9:edges.extend([x-2.68,x+2.68])
        edges.append(limit)
        for j,(lo,hi) in enumerate(zip(edges,edges[1:])):
            if j%2:
                face([(lo,-10.46,band),(hi,-10.46,band),(hi,10.46,band),(lo,10.46,band)],[0,0,1])
            else:
                cross=[(-10.46,band),(10.46,band),(7.93,crown),(-7.93,crown)]
                if lod==0:cross=[(-10.46,band),(10.46,band),(8.1,1.39),(7.85,crown),(-7.85,crown),(-8.1,1.39)]
                beam(lo,hi,cross,open_bottom=True)
    return binary('seat%d'%lod,pts,tris,ns,uv,np.zeros(len(tris)))
if __name__=='__main__':
    data=dict(optic=[sight(i) for i in range(4)],seat=[adapter(i) for i in range(3)])
    print(data);save(Y/'geometry.json',data)
