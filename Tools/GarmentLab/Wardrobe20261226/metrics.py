"""Read every render LOD. Length in cm and triangle area in square cm."""
from inventory import *
import struct,numpy as np
def unpack(k,first=False,folder=None):
    raw=np.memmap((folder or work/'Mesh')/(k+'.bin'),mode='r',dtype='u1')
    at=0
    def pull(fmt):
        nonlocal at
        out=struct.unpack_from('<'+fmt,raw,at)
        at+=struct.calcsize('<'+fmt)
        return out
    def vec(dtype,n,dim):
        nonlocal at
        a=np.frombuffer(raw,dtype,n*dim,at).reshape(n,dim)
        at+=a.nbytes
        return a
    magic,n=pull('2i')
    if magic!=2601:raise ValueError(k)
    bones=[]
    for _ in range(n):
        name=pull(str(pull('i')[0])+'s')[0].decode()
        p,*tf=pull('i10f')
        bones.append(dict(name=name,parent=p,tf=tf))
    levels=[]
    for i in range(pull('i')[0]):
        size,actual,uv,nv,ni,ns=pull('f5i')
        sec=vec('i',ns,6)
        v=vec('f',nv,8)
        t=vec('i',ni//3,3)
        wt=vec([('v','i'),('b','i'),('w','f')],pull('i')[0],1).ravel()
        levels.append(dict(size=size,tris=actual,uv=uv,sec=sec,v=v[:,:3],normal=v[:,3:6],tex=v[:,6:8],t=t,w=wt))
        if first:return bones,levels[0]
    if at!=len(raw):raise ValueError(k)
    return bones,levels
def meta(k):return read(work/'Mesh'/(k+'.json'))
def weights(a):
    w=a['w']
    return np.column_stack((w['v'],w['b'],w['w'])).astype('f')
def slots(a):
    ids=np.full(len(a['t']),-1)
    for i,start,n,_,_,disabled in a['sec']:
        if not disabled:ids[start//3:start//3+n]=i
    return ids
def metrics(k):
    b,lods=unpack(k)
    m=meta(k)
    rows=[]
    for a in lods:
        v,t,n,uv,w=a['v'],a['t'],a['normal'],a['tex'],a['w']
        ia,ib,ic=t.T
        e1,e2=v[ib]-v[ia],v[ic]-v[ia]
        cross=np.cross(e1,e2)
        dbl=np.sqrt((cross**2).sum(1))
        u1,u2=uv[ib]-uv[ia],uv[ic]-uv[ia]
        uvd=np.abs(u1[:,0]*u2[:,1]-u1[:,1]*u2[:,0])
        used=np.bincount(t.ravel(),minlength=len(v))>0
        sums=np.bincount(w['v'],weights=w['w'],minlength=len(v))
        selected=sorted(set(map(int,a['sec'][a['sec'][:,5]==0,0])))
        tri=len(t)
        rows.append(dict(screen=round(a['size'],5),render=a['tris'],triangles=tri,vertices=len(v),sections=len(a['sec']),uv_sets=a['uv'],area_cm2=round(float(dbl.sum())*.5,1),
            degenerate=int((dbl<1e-7).sum()),tiny=int((dbl<2.e-4).sum()),thin=int((dbl<.001*np.maximum((e1**2).sum(1),(e2**2).sum(1))).sum()),
            flat_uv=int((uvd<1e-12).sum()),invalid_normals=int(((n**2).sum(1)<.8).sum()),unbound=int((used&(abs(sums-1)>.001)).sum()) if b else 0,
            max_weights=int(np.bincount(w['v']).max(initial=0)),unused=int((~used).sum()),null_slots=[i for i in selected if i>=len(m['materials']) or not m['materials'][i]['asset']],
            finite=bool(np.isfinite(v).all() and np.isfinite(n).all() and np.isfinite(uv).all()),invalid_bones=int(((w['b']<0)|(w['b']>=len(b))).sum())))
    return dict(**m,lods=rows,bones=len(b))
def main(ver):
    inv=read(batch/ver/'inventory.json')
    root=review/ver
    d=(read(root/'metrics.json') if (root/'metrics.json').exists() else {})
    for i,(k,r) in enumerate(inv['assets'].items()):
        if k in d and d[k].get('sha256')==r['sha256']:continue
        if not (work/'Mesh'/(k+'.json')).exists():continue
        row=metrics(k)
        if r['sha256']!=row['sha256']:raise ValueError(k)
        d[k]=row
        if i%150==0:print(i,r['ref'],flush=True)
    save(root/'metrics.json',d)
    print('Read',len(d),'of',len(inv['assets']))
    for sex,groups in inv['wear'].items():
        for title,g in groups.items():
            print(sex,title,*(part+':'+('/'.join(str(v['render']) for v in d[key(ref)]['lods']) if key(ref) in d else '?') for part,ref in g.items()))
if __name__=='__main__':main(sys.argv[1])
