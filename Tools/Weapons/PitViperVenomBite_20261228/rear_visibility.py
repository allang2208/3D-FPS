"""Restore one-sided R5 housing visibility and the two detached factory sight heels.
Work in the existing slide coordinates. No position edits to the approved R5 vertices.
"""
import sys,json,hashlib,shutil
from pathlib import Path
from collections import defaultdict
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
import numpy as np
base=Path(sys.argv[1])
prev=base/'SlideRepair_R1/Finish'
out=base/'SlideRepair_R2'
out.mkdir(exist_ok=True)
content=Path(__file__).resolve().parents[3]/'Content'
prior=json.loads((prev/'published.json').read_text())
rigs=json.loads((prev/'Rigs/hosts.json').read_text())
archive={}
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
for key,r in rigs.items():
    package=content/(r['target'][6:]+'.uasset')
    record=prior[r['target']+'.'+package.stem]
    if sha(package)!=record['sha256']:raise ValueError('Live receiver changed '+key)
    for suffix in ('.uasset','.uexp','.ubulk','.uptnl'):
        file=package.with_suffix(suffix)
        if not file.is_file():continue
        dst=out/'Before'/file.relative_to(content)
        dst.parent.mkdir(exist_ok=True,parents=True)
        if not dst.exists():shutil.copy2(file,dst)
        if sha(dst)!=sha(file):raise ValueError('Backup differs '+key)
        archive[str(file.relative_to(content).as_posix())]=sha(dst)
(out/'backup.json').write_text(json.dumps(archive,indent=2))
def edges(t):
    e=defaultdict(list)
    for i,f in enumerate(t.tolist()):
        for x,y in zip(f,f[1:]+f[:1]):e[min(x,y),max(x,y)].append(i)
    return e
def split(e,n):
    adj=[(a,b) for ff in e.values() for a,b in zip(ff,ff[1:])]
    m=coo_matrix((np.ones(len(adj)),np.array(adj).T),shape=(n,n))
    return connected_components(m,directed=False)[1]

def parity(T):
    ed=edges(T); graph=[[] for f in T]
    def ori(i,k):return (np.where(T[i]==k[0])[0][0]+1)%3==np.where(T[i]==k[1])[0][0]
    for k,ff in ed.items():
        if len(ff)==2:
            i,j=ff;flip=ori(i,k)==ori(j,k)
            graph[i].append((j,flip)); graph[j].append((i,flip))
    seen={};bad=0
    for start in range(len(T)-1,-1,-1):
        if start in seen:continue
        seen[start]=False;stack=[start];group=[]
        while stack:
            i=stack.pop();group.append(i)
            for j,b in graph[i]:
                flip=seen[i]^b
                if j in seen and seen[j]!=flip:bad+=1
                if j not in seen:seen[j]=flip;stack.append(j)
    if bad:raise RuntimeError('Cannot orient a non-orientable component')
    return np.array([seen[i] for i in range(len(T))])

def consistent(pts,tri):
    # The parity solve leaves one free choice per connected shell.
    # Select the outward choice by signed volume about a local origin.
    reverse=parity(tri)
    q=pts[tri].astype(np.float64)
    q[reverse]=q[reverse,::-1]
    a,b,c=(q-pts.mean(0)).transpose(1,0,2)
    if np.einsum('ij,ij->',a,np.cross(b,c))<0:reverse=~reverse
    return reverse
q=np.load(prev/'repair.npz')
V=q['v'];T=q['t'];N=q['n'];M=q['mat']
group=split(edges(T),len(T))
shell=group==np.bincount(group).argmax()
# Never touch the sight picture, blade, liquid decoration, separate moving pieces or carrier bones.
if shell.sum()!=13160:raise RuntimeError('Different slide source')
flips=np.zeros(len(T),dtype=bool)
flips[shell]=consistent(V,T[shell])
fixed=T.copy();fixed[flips]=T[flips,::-1]
shading=N.copy();shading[flips]=-N[flips,::-1]
if np.any(parity(fixed)):raise RuntimeError('Inconsistent slide normals')
# The first R5 seam transplant took the sight shell but omitted the factory under-wing panels.
# They were authored as separate islands with clearance in the centre. Reuse them unchanged.
seat=np.load(base/'SlideRepair_R1/seat.npz')
v=seat['v'];t=seat['t'];sections=split(edges(t),len(t))
def heel(i):
    p=v[t[sections==i]]
    return p[:,:,1].min()>52 and p[:,:,2].min()>29 and p[:,:,2].max()<33 and np.abs(p[:,:,0]).min()>4
ids=[k for k in np.unique(sections) if heel(k)]
if len(ids)!=2:raise ValueError('Expected two separate heels')
insert=np.isin(sections,ids)
used,local=np.unique(t[insert],return_inverse=True)
V2=np.vstack([V,v[used]])
T2=np.vstack([fixed,local.reshape(-1,3)+len(V)]).astype(np.int32)
N2=np.vstack([shading,seat['n'][insert]])
M2=np.r_[M,np.full(insert.sum(),3,dtype=np.int32)]
def over(t):return sum(len(f)>2 for f in edges(t).values())
if over(T2) or over(np.unique(V2,axis=0,return_inverse=True)[1].flatten()[T2]):raise RuntimeError('Invalid edges')
if np.any(parity(T2)):raise RuntimeError('Inconsistent facing')
from rear_coverage import depth,YY,ZZ

def relative_to_factory(pts,faces,ray):
    full,visible=depth(pts.astype(float),faces,ray,YY,ZZ)
    _,factory=depth(v.astype(float),t,ray,YY,ZZ)
    return dict(culled_first_hit=int((full-visible>.05).sum()),missing_wall=int(((factory>0)&(visible<0)).sum()),
        visible_background=int((visible<-1e4).sum()))
audit=dict(source='SlideRepair_R1/Finish',component='PV2 / Slide and sights',housing_flips=int(flips.sum()),
    corrected_corner_normals=int(3*flips.sum()),added_heel_faces=int(insert.sum()),original_vertex_motion=0,
    triangles=[len(T),len(T2)],rays_per_direction=int(len(YY)*len(ZZ)),coverage=[])
for ray in [(1,0,0),(1,.55,.28),(1,1.,.52),(-1,.55,.28)]:
    old=relative_to_factory(V,T,ray)
    new=relative_to_factory(V2,T2,ray)
    if new['culled_first_hit'] or new['missing_wall']:raise ValueError('Unresolved rear wall '+str((ray,new)))
    audit['coverage'].append(dict(direction=ray,before=old,after=new))
np.savez_compressed(out/'repair.npz',v=V2,t=T2,n=N2,mat=M2)
(out/'repair.json').write_text(json.dumps(audit,indent=2))
print('VB05',audit)
