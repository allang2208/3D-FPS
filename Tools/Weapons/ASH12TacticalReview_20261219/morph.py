"""Reconstruct WPN_root surfaces using the original packed R3 section and sparse morph arrays."""
from common import *
from scipy.spatial import cKDTree
import struct
lib=art/'SourceAssets/Weapons'
def read(path,i):
    h=path.open('rb')
    def ints(n=1):return struct.unpack('<'+'I'*n,h.read(n*4))
    def string():return h.read(ints()[0]).decode('ascii')
    def arr(n,k):return np.fromfile(h,k,n)
    def points(n):return arr(n*3,'<f4').reshape(-1,3)[:,[1,0,2]]*[-10.,10.,10.]
    magic=h.read(4);parts=[]
    for _ in range(ints()[0]):
        slot,nv,nl,nt=ints(4);bone=string()
        v=points(nv)+[0.,-295.,82.5]
        verts=arr(nl*6,'<u4').reshape(-1,6)[:,0]
        t=verts[arr(nt*3,'<u4').reshape(-1,3)].astype(int)
        keys={}
        for j in range(ints()[0]):
            key=string()[3:];n=ints()[0];idx=arr(n,'<u4');shift=points(n);keys[key]=(idx,shift)
        if bone!='WPN_root' or slot==9 or slot in [13,15]:continue
        if v[:,1].max()<-161:continue
        if slot in (11,12):
            print('side',i,slot,v.min(0).round(3),v.max(0).round(3),list(keys))
            for k,(x,s) in keys.items():
                q=v.copy();q[x]+=s
                print('  ',k,q.min(0).round(2),q.max(0).round(2))
        parts.append((100 if i==1 and slot==10 else slot,v,t,keys))
    return parts
def combine(parts,primary='',secondary='',grip='',clearance=False):
    keys=set()
    if primary:keys.update(['Side',primary])
    if secondary:keys.update(['Opposite','Right_'+secondary])
    if grip:keys.update(['Spur',grip])
    v0=[];t0=[];count=0
    for slot,v,t,d in parts:
        if slot==100 and grip:continue
        if slot==11 and not primary or slot==12 and not secondary:continue
        p=v.copy()
        for k in keys:
            if k in d:
                idx,delta=d[k];p[idx]+=delta
        if slot in (11,12) and clearance:continue
        v0.append(p);t0.append(t+count);count+=len(p)
    return crop(np.vstack(v0),np.vstack(t0),[-98,-149,-103],[100,243,110])
for i,path in enumerate(['ASH12EclipseX_20261215/Signal/EclipseSignal.bin','ASH12RoseLine_20261215/Slim_20261217/RoseLineR3.bin'],1):
    parts=read(lib/path,i)
    for primary in ('','laser','flashlight'):
        for secondary in ('','laser','flashlight'):
            for grip in ('','vertical','prism','canted','angled'):
                if not primary and not secondary and not grip:continue
                p,t=combine(parts,primary,secondary,grip)
                np.savez(w/f"assembly_{i}_{primary}_{secondary}_{grip}.npz",p=p,f=t)
    for sec in ('laser','flashlight',''):
        a,b=combine(parts,'laser',sec,'angled',True)
        np.savez(w/f"cover_{i}_{sec}.npz",p=a,f=b)
    v0,f0=geo(i);native=cKDTree(v0[np.unique(f0.ravel())])
    p,t=combine(parts);e=native.query(p)[0]
    print(names[i],len(t),'native vertex residual, mm',np.percentile(e,[10,50,85,95,99]))
    for k in ['laser','flashlight']:
        p,t=combine(parts,k,k);np.savez(w/f'{i}_{k}.npz',p=p,f=t)
        p,t=combine(parts,k,k,clearance=True);np.savez(w/f'{i}_{k}_skin.npz',p=p,f=t)
        for index,v,t,d in parts:
            if index not in (11,12):continue
            q=v.copy()
            for k1 in [k,'Right_'+k]:
                if k1 in d:
                    ix,delta=d[k1];q[ix]+=delta
            np.savez(w/f'{i}_{k}_side{index-10}.npz',p=q,f=t)
    for g in ['angled','vertical','canted','prism']:
        p,t=combine(parts,'laser','laser',g)
        np.savez(w/f'{i}_grip_{g}.npz',p=p,f=t)
