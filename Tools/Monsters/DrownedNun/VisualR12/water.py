"""DNW2. Stable vertex pairs and octahedral geometric normals, C++ interpolates by action time."""
import os,numpy as np,struct,math
from pathlib import Path
base=Path(os.environ['DN_BASE']);out=Path(os.environ['DN_ART'])/'Water';out.mkdir(exist_ok=True,parents=True)
r9=base/'Attacks_R9/Author';r10=base/'Attacks_R10/Author'
def ue(v):return v[...,[1,0,2]]*[-100.,-100.,100.]
def reduce(q,start,rows,cols,fac):
    grid=np.arange(rows*cols).reshape(rows,cols)+start
    remap=np.arange(int(q.max())+1)
    ys=np.arange(rows);xs=np.arange(cols)
    remap[grid.ravel()]=grid[np.where(ys==rows-1,ys,ys//fac*fac)][:,np.where(xs==cols-1,xs,xs//fac*fac)].ravel()
    return remap[q]

stream=bytearray();entries=[]
def face_data(p,q):
    a,b,c,d=p[q].transpose((1,0,2));f=np.cross(c-a,d-b);area=np.linalg.norm(f,axis=1)
    return f/np.maximum(1.e-12,area[:,None]),(area>1.e-7)&(np.maximum(a[:,2],c[:,2])>-.003)
def store(p,nxt,quads,m):
    normal,live=face_data(p,quads);future,later=face_data(nxt,quads)
    valid=(live|later)&~((quads[:,0]==quads[:,1])&(quads[:,2]==quads[:,3]))
    q=quads[valid];normal=normal[valid];future=future[valid]
    used,idx=np.unique(q.ravel(),return_inverse=True);idx=idx.ravel()
    def smooth(n):
        data=np.stack([np.bincount(idx,weights=np.repeat(n[:,i],4),minlength=len(used)) for i in range(3)],1)
        data=ue(data)
        return data/np.maximum(1.e-10,np.linalg.norm(data,axis=1)[:,None])
    n=smooth(normal);n1=smooth(future)
    v=p[used];dest=nxt[used]
    n[np.linalg.norm(n,axis=1)<.1]=n1[np.linalg.norm(n,axis=1)<.1]
    n1[np.linalg.norm(n1,axis=1)<.1]=n[np.linalg.norm(n1,axis=1)<.1]
    def oct16(n):
        t=n/np.maximum(1.e-8,np.abs(n).sum(1,keepdims=True))
        a=t[:,:2]
        b=np.where(t[:,2:]>=0.,a,(1.-np.abs(a[:,::-1]))*np.where(a>=0.,1.,-1.))
        return np.ascontiguousarray(np.rint(b*127),dtype='i1').view('<i2').ravel()
    if len(used)>65534:raise ValueError('overflow')
    packed=np.zeros((len(used),10),dtype='<i2')
    packed[:,:3]=np.rint(ue(v)*20).clip(-32765,32765);packed[:,3]=oct16(n)
    packed[:,4:7]=np.rint(ue(dest)*20).clip(-32765,32765);packed[:,7]=oct16(n1)
    # Authoring IDs distinguish transparent films, froth, fast wisps and the spring core.
    packed[:,8]=m[used]
    packed[:,9]=np.rint(np.minimum(1.,np.linalg.norm(dest-v,axis=1)*6.)*255)
    offset=len(stream);stream.extend(struct.pack('<II',len(used),len(q)))
    stream.extend(packed.tobytes());stream.extend(idx.astype('<u2').tobytes())
    return offset
def bake(clip,v,q,m):
    ids=[store(v[i],v[min(i+1,len(v)-1)],q,m) for i in range(len(v))]
    entries.append(ids)
    print(clip,len(ids),len(stream),flush=True)
def unit(v):return v/np.maximum(1.e-9,np.linalg.norm(v,axis=-1,keepdims=True))
for label in ['Idle','Move','Hit','Stun','Push','Death']:
    d=np.load(base/('Chalice_R6' if label in ['Idle','Move'] else 'Reactions_R7')/'Author'/(label+'.npz'))
    cup=d['cup'].copy();cup[:,:,3]*=.001
    frames=[];t=np.linspace(0,.592,64);freq=np.arange(8)*np.pi/4
    ii=np.arange(len(t)-1)[:,None]*8+np.arange(8);jj=ii//8*8+(ii+1)%8
    q0=np.stack([ii,jj,jj+8,ii+8],-1).reshape(-1,4)
    q=np.vstack([q0+k*len(t)*8 for k in range(3)])
    for frame in range(0,len(cup),3):
        xyz=[];born=frame-60*t
        at=np.clip(born,0,len(cup)-1) if label not in ['Idle','Move','Stun'] else born%(len(cup)-1)
        lo=np.floor(at).astype(int);hi=np.minimum(lo+1,len(cup)-1)
        M=cup[lo]+(cup[hi]-cup[lo])*(at-lo)[:,None,None]
        for j,angle in enumerate(np.radians([-36,12,61])):
            radius=.159/np.cos((angle+np.pi/8)%(np.pi/4)-np.pi/8)
            direction=np.array([np.sin(angle),-np.cos(angle),0])
            p=M@np.r_[direction*radius+[0.,0.,.3175],1.]
            ext=(.071*(1-np.exp(-t*47))) if j==0 else .039*(1-np.exp(-t*29))
            p+=np.einsum('ijk,k->ij',M[:,:,:3],direction)*(ext+.061*t)[:,None]
            p[:,2]-=4.905*t*t
            phase=2*np.pi*(frame/60.-t)
            p[:,0]+=.005*t*np.sin(phase*5.+2*j)
            p[:,1]+=.004*t*np.cos(phase*7.+j)
            r=.00274+.0045*np.exp(-t*21.)+.00056*np.sin(phase*6+j)+.00074*np.cos(phase*9-j)**4
            r*=1.-.40*t
            if label=='Death':r*=np.clip((46.-born)/9.,0.,1.)
            if label=='Push':r*=np.clip((np.abs(born-7.)-5)/4.,0.,1.)*np.clip((np.abs(frame-16)-6)/9.,0.,1.)
            tangent=unit(np.gradient(p,axis=0))
            x=unit(np.cross(tangent,[.567,.336,.908]));y=np.cross(tangent,x)
            offsets=x[:,None]*np.cos(freq)[None,:,None]+y[:,None]*np.sin(freq)[None,:,None]
            xyz.append((p[:,None,:]+offsets*r[:,None,None]).reshape(-1,3))
        frames.append(np.concatenate(xyz))
    bake(label,np.array(frames),q,np.full(len(frames[0]),5))
for label in ['Drive','Crescent','Votive','Volley']:
    data=np.load((r10 if label=='Volley' else r9)/('FX_'+label+'.npz'))
    v=data['v'];q=data['f'];m=np.zeros(v.shape[1],dtype='i')
    m[q.ravel()]=np.repeat(data['mat'],4)
    if label=='Votive':
        start=3*(84*5+2*81*4)+3*(3*81*4+3*85*5+80*8)+7*37*5+2*81*4+78*8
        q=reduce(q,start,288,78,2)
        # Optimize the wide base and the spray of the nine overlapping sources.
        q=q[(q[:,0]<start+288*78)|(m[q[:,0]]!=1)|((q[:,0]//8)%2==0)]
    if label=='Volley':
        # The independent bolts use their own authoritative trajectory, not the gallery camera aim.
        # Retain recoil, pressurisation, jets at the lip and foot effects only.
        begin=3204+648+49*8
        stride=(len(m)-begin)//3;body=len(np.load(r10/'Lance.npz')['v'])
        q=q[(q[:,0]<begin)|(((q[:,0]-begin)%stride)>=body+145*8)]
    step=2 if label=='Volley' else 1

    m[:3204]=np.where(m[:3204]==2,2,5)
    bake(label,v[::step],q,m)
header=bytearray(struct.pack('<4s10I',b'DNW2',*[len(l) for l in entries]))
bias=44+4*sum(map(len,entries))
for group in entries:
    for start in group:header.extend(struct.pack('<I',bias+start))
(out/'DNW2.bin').write_bytes(header+stream)
