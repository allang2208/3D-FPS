"""Final static triangle contacts. Distances in local model mm, not sight or damage parameters."""
import sys,json,numpy as np
from pathlib import Path
from mathutils.bvhtree import BVHTree
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
src,w,batch,base=map(lambda s:Path(s).resolve(),sys.argv[sys.argv.index('--')+1:][:4])
old=batch/'Inputs'
prior=json.loads((batch/'fit.json').read_text())
w=w/'SavedLOD0'
gripNames=['angled_foregrip1','prism_handstop0','vertical_foregrip3','tactical_vertical_foregrip3','canted_foregrip2']
def bvh(p,f):return BVHTree.FromPolygons(p.tolist(),f.tolist(),all_triangles=True)
def sep(A,v):return min(A.find_nearest(q)[3] for q in v.tolist())
def join(v,t,d):return np.vstack((v,d['p'])),np.vstack((t,d['f']+len(v)))
def snap(a,b,axis,v,f):
    bound=1.3 if axis[2]==0 else 16.
    lo,hi=a.min(0),a.max(0)
    pad=np.abs(axis)*bound+1.3
    pv,pf=clip(v,f,lo-pad,hi+pad)
    obstacle=bvh(pv,pf)
    # March outwards from the overlapping side to the first nonintersecting boundary, then converge.
    q,t=clip(a,b,pv.min(0)-pad,pv.max(0)+pad)
    def hits(d):return bool(obstacle.overlap(bvh(q+d*axis,t)))
    lo=-.22;hi=.22
    if hits(hi):
        while hi<21. and hits(hi):lo=hi;hi+=.5
    elif not hits(lo):
        while lo>-12. and not hits(lo):hi=lo;lo-=.25
    if not hits(lo) or hits(hi):raise RuntimeError(('open bracket',lo,hi))
    for _ in range(16):
        mid=(lo+hi)/2.
        if hits(mid):lo=mid
        else:hi=mid
    return hi+.00009
def clear(device,p,other,q):
    hits=device.overlap(other)
    return [len(hits),0 if hits else round(min(sep(device,q),sep(other,p)),4)]
spec=json.loads((w.parent/'estimates.json').read_text());allout={}
for i,label in enumerate(labels):
    folder=source(base,i,1)
    p,f=raw(folder/'receiver.bin')
    if i:
        rail=np.load(w/f'rail{i}.npz')
        p,f=join(p,f,rail)
    H=bvh(p,f);grips={};result={'grip_seats':{},'devices':{},'dual':{}}
    for g in gripNames:
        v,t=raw(folder/(g+'.bin'))
        axis=np.array([0.,0.,-1.])
        # The long Resonance saddle needs two contact regions, not just the nose or tail.
        along=(-7.5,6.,0.)[i] if g.startswith('angled') else 0.
        v=v-[0.,along,0.]
        amount=-prior[label]['grip_seats'][g]['dz_mm']
        dz=round(-amount,6)
        moved=v+[0.,0.,dz]
        a=bvh(moved,t);inter=len(a.overlap(H))
        tight=bool(bvh(moved+[0.,0.,.00035],t).overlap(H))
        grips[g]=(moved,a)
        np.savez(w/f'{i}_{g}.npz',p=moved,f=t)
        result['grip_seats'][g]=dict(dz_mm=dz,along_mm=along,intersections=inter,contact=tight)
        print(label,g,dz,inter,tight,flush=True)
    dual={}
    for entry in (x for x in spec if x['variant']==i):
        s=entry['side'];kind=entry['kind']
        if kind=='light':
            data=np.load(w/f'lamp{s}.npz');v=data['p'].astype('d');t=data['f']
        else:v,t=device(old,2,1,kind)
        M=np.array([[0,0,1],[0,1,0],[-1,0,0]],'d') if i==2 else np.diag([1.,1.,1.] if s==1 else [-1.,1.,-1.])
        R=v@M.T
        axis=M[:,0];loc=np.array(entry['translate']);a=R+loc
        loc=np.array(prior[label]['devices'][kind+str(s)]['offset'])*[1.,-1.,1.];a=R+loc
        b=bvh(a,t)
        recorded=dict(offset=(loc*[1,-1,1]).round(6).tolist(),intersections=len(b.overlap(H)),contact=bool(bvh(a-axis*.00035,t).overlap(H)),area04=entry['area04'])
        recorded['grips']={g:clear(b,a,h,q) for g,(q,h) in grips.items()}
        name=kind+str(s);dual[name]=b,a
        np.savez(w/f'{i}_{name}.npz',p=a,f=t)
        result['devices'][name]=recorded
        print(label,name,'shift',recorded['offset'],'collisions',recorded['intersections'],'contact',recorded['contact'],'grip',min(x[1] for x in recorded['grips'].values()),flush=True)
    if i!=2:
        for a in types:
            for b in types:result['dual'][a+'_'+b]=clear(*dual[a+'1'],*dual[b+'2'])
    allout[label]=result
    (batch/'saved_contact.json').write_text(json.dumps(allout,indent=2))
