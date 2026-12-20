from common import *
import struct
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
    return clip(np.vstack(v0),np.vstack(t0),[-98,-149,-103],[100,243,110])

def load(i):
    return read(art/'SourceAssets/Weapons'/('ASH12EclipseX_20261215/Signal/EclipseSignal.bin' if i==1 else 'ASH12RoseLine_20261215/Slim_20261217/RoseLineR3.bin'),i)
def withgrip(parts,g,amount=1.,spur=1.):
    a=[];F=[];count=0
    for slot,v,t,d in parts:
        if slot in (11,12) or (g and slot==100):continue
        q=v.copy()
        if g:
            for key,s in [('Spur',spur),('vertical' if g=='tactical_vertical' else g,amount)]:
                if key in d:
                    ix,delta=d[key];q[ix]+=s*delta
        a.append(q);F.append(t+count);count+=len(q)
    return clip(np.vstack(a),np.vstack(F),[-100,-160,-140],[100,230,140])
