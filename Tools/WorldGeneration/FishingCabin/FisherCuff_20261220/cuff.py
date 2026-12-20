# Build a folded return on the existing rolled linen cuff. Units are centimetres, in Jason bind space.
from cuff_data import *
src=Path(os.getenv('FPSGAME_SOURCE_ASSETS','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'WorldGeneration/FishingCabin'
d=json.loads((src/'FisherShift_20261220/tailoring.json').read_text())
dst=src/w.name
assert w.name=='FisherCuff_20261220' and len(q.v)==len(d['positions'])
p=ringpos(q.v)
ss=lambda x:(lambda a:a*a*(3.-2.*a))(np.clip(x,0.,1.))
a=ss((p[:,2]+1.6)/8.)*ss((12.-p[:,3])/2.)*np.isin(ix,[0,8])
ids=np.where(a>.0001)[0]
a=a[ids]
W=q.S[ids].toarray()[:,3::4]
idx=q.idx['lowerarm_twist_02_r']
# Limit transfer to the forearm side of the bend. The sleeve body still uses the elbow correctives.
mix=ss((p[ids,2]-.25)/5.35)*a
W*=1.-mix[:,None]
W[:,idx]+=mix
d['cuff_weights']={int(i):[[int(k),round(float(ww[k]),7)] for k in np.where(ww>1.e-5)[0]] for i,ww in zip(ids,W)}
for variant in ['positions','folded']:
 pos=np.array(d[variant])
 r=(pos[ids]-o)@axes
 r[:,:2]+=(np.array([.42,-.53])-r[:,:2]*.222)*a[:,None]
 r[:,2]+=.61*a
 pos[ids]=r@axes.T+o
 d[variant]=pos.tolist()
# Inner roll has a continuous bevel and turns back under the forearm skin. Blend into the old rolled seam.
prof=[(5.56,6.05),(6.27,6.36),(7.25,6.33),(7.79,6.11),(8.12,5.84),(8.21,5.52),(8.15,5.19),(8.0,4.95),(7.81,4.74),(7.63,4.05),(7.53,3.51),(7.39,2.12),(6.65,1.86)]
N=52
angles=np.arange(N+1)*np.pi*2/N
grid=[]
for z,rad in prof:
    rr=rad+.055*np.sin(angles*5+.31*z)+.053*np.cos(angles*7+.1*z)
    grid.append(np.stack([rr*np.cos(angles)+.24,rr*np.sin(angles)-.52,z+.19*np.sin(angles+.76)+.052*np.sin(angles*4+z*.15)],1)@axes.T+o)
grid=np.asarray(grid)
along=np.gradient(grid,axis=1);along[:,0]=along[:,-1]=grid[:,1]-grid[:,-2]
normal=np.cross(along,np.gradient(grid,axis=0))
normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
d['cuff_start']=len(d['faces'])
start=len(d['vertices'])
for j,(z,rad) in enumerate(prof):
 for i in range(N+1):
    d['vertices'].append(grid[j,i].tolist())
    d['normals'].append(normal[j,i].tolist())
    d['weights'].append([[idx,1.]])
    d['uv0'].append([i/N*.69,.15+j*.012])
    if j<len(prof)-1 and i<N:
        a=start+j*(N+1)+i;c=a+N+1
        d['faces'].extend([[a,c,a+1],[a+1,c,c+1]])
(dst/'tailoring.json').write_text(json.dumps(d,separators=(',',':')))
print(len(ids),len(d['faces'])-d['cuff_start'])
