"""M4 unarmed fist, per plate-gauntlet-articulation-and-skinning.md.
Match the surface labels from the donor to saved PG vertex positions. Use the read-back PG weights."""
from common import *
import numpy as np,sys,gzip
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
sys.path.insert(0,str(PROJECT/'Tools/SteelChainmailSet'))
from sc_audit_gauntlets import parse_unarmed_idle0,UNARMED_H
data=PROJECT/'Work'/KEY/'PlayerR1_Review'
rig='M4'
source=PROJECT/'SourceAssets/ArcaneTemplarSet20261202/Gauntlets/Authored'/('gauntlets_'+rig+'.json.gz')
d=json.loads(gzip.decompress(source.read_bytes()))
parts=np.asarray(d['triangle_materials'])
tri=np.asarray(d['triangles'])
plate=np.unique(tri[parts==d['material_slots'].index('AT_PlatinumSteel')])
wrist=read(data/'M4_gauntlets.json')
v=np.fromfile(data/'M4_gauntlets.v',np.float32).reshape(-1,3)
w=np.fromfile(data/'M4_gauntlets.w',np.float32).reshape(-1,3)
i,bone=w[:,:2].astype(int).T
gap,links=cKDTree(v).query(np.array(d['positions']))
assert gap.max()<.0001
steel=np.unique(links[plate])
leather=np.unique(links[:plate.min()])
bones=wrist['bones']
bind=np.tile(np.eye(4),(len(bones),1,1))
for j,b in enumerate(bones):
    f=b['tf']
    bind[j,:3,:3]=Rotation.from_quat(f[3:7]).as_matrix()*f[7:]
    bind[j,:3,3]=f[:3]
keys=parse_unarmed_idle0(UNARMED_H)
current=[]
for j,b in enumerate(bones):
    k=b['parent']
    parent=bind[k] if k>=0 else np.eye(4)
    m=np.linalg.inv(parent)@bind[j]
    if b['name'] in keys:
        rot,t=keys[b['name']]
        m[:3,:3]=rot*np.linalg.norm(m[:3,:3],axis=0)
        m[:3,3]=t/np.linalg.norm(parent[:3,0])
    current.append(current[k]@m if k>=0 else m)
skin=np.zeros_like(v,dtype=float)
transform=(np.asarray(current)@np.linalg.inv(bind))[bone]
np.add.at(skin,i,(np.einsum('nij,nj->ni',transform[:,:3,:3],v[i])+transform[:,:3,3])*w[:,2,None])
tree=cKDTree(skin[leather])
results={}
for j,b in enumerate(bones):
    if not b['name'].startswith(('thumb_01_','thumb_02_','thumb_03_')):continue
    active=np.intersect1d(steel,i[(bone==j)&(w[:,2]>=.35)])
    if not len(active):continue
    dist=tree.query(skin[active])[0]
    results[b['name']]=dict(vertices=len(active),median_cm=round(float(np.median(dist)),4),max_cm=round(float(dist.max()),4))
print(results)
write(Path(os.environ['PG_REVIEW'])/'thumb_idle0.json',results)
