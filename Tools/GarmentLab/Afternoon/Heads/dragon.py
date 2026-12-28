"""Bind the supplied textured Meshy head without changing its face, horns, UVs or source images."""
from surface import *
import struct,hashlib
f=root/'Source/WhiteDragon_Meshy.glb'
payload=f.read_bytes();ln=struct.unpack_from('<I',payload,12)[0];doc=json.loads(payload[20:20+ln])
def raw(k):
    view=doc['bufferViews'][k];start=28+ln+view.get('byteOffset',0)
    return payload[start:start+view['byteLength']]
def arr(idx):
    acc=doc['accessors'][idx]
    return np.frombuffer(raw(acc['bufferView']),{5126:'<f4',5125:'<u4',5123:'<u2'}[acc['componentType']],
        offset=acc.get('byteOffset',0)).reshape(acc['count'],-1)
prim=doc['meshes'][0]['primitives'][0];attrs=prim['attributes'];mat=doc['materials'][prim['material']]
p=arr(attrs['POSITION']).astype('d');n=arr(attrs['NORMAL']).astype('d')[:,[0,2,1]]
tex=arr(attrs['TEXCOORD_0'])
tris=arr(prim['indices']).reshape(-1,3)[:,::-1].astype('i')
# Skin around the native nose and chin landmarks. The delivered glTF is a single Y-up primitive.
scale=18.85
centre=np.array([.056,0,0]);offset=np.array([-.05,.35,156.99])
P=(p-centre)[:,[0,2,1]]*scale+offset
z=P[:,2]
# Follow the wool seam and splay only the lower rear locks across the back of the scarf.
scarf=form['scarf']
def radial(v):
    q=v[:,:2]-[0,-.5]
    return np.arctan2(q[:,0],q[:,1]),np.linalg.norm(q,axis=1)
angle,r=radial(P)
radii=[]
for ring0 in scarf:
    phi,dist=radial(ring0)
    radii.append(np.interp(angle,phi,dist,period=2*np.pi))
outer=np.max(np.array(radii),axis=0)
back=fade((-.54-P[:,1])/4.95)
tips=fade((151.3-z)/6.4)*back
locks=fade((r-5.55)/2.2)
reach=tips*locks*np.maximum(0,outer+.32-r)
P[:,:2]+=(reach[:,None]/np.maximum(r[:,None],1.e-7))*(P[:,:2]-[0,-.5])
P[:,2]+=tips*locks*1.05
# Preserve the delivered normals at the face; refresh the moved clumps only.
def revised(positions,tri):
    q=positions[tri];face=np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0])
    normals=np.zeros_like(positions)
    for i in range(3):np.add.at(normals,tri[:,i],face)
    return unit(normals)
changed=tips*locks
n=unit((1-changed[:,None])*n+changed[:,None]*revised(P,tris))
q=fade((z-140.5)/6.45);b=fade((z-144.)/4.8)
wt=np.stack([np.zeros_like(q),1-q,q*(1-b),q*b],1)
# Keep silver tips out of the shoulder weights and prevent expression-bone bleed.
wt=wt*(1-locks[:,None]*.63)+rigid*locks[:,None]*.63
wt[z>=149]=rigid
# Retain splits and original indexing on the imported image islands. Only split
# the offending triangles when a source edge would be non-manifold in UE.
from collections import Counter
edge_count=Counter();seen=set();extra=[]
for j,row in enumerate(tris):
    x,y,z0=map(int,row);face=tuple(sorted([x,y,z0]))
    edges=[tuple(sorted((a0,b0))) for a0,b0 in ((x,y),(y,z0),(z0,x))]
    if face in seen or any(edge_count[e]>=2 for e in edges):
        k=len(P)+len(extra);extra.extend([x,y,z0]);tris[j]=[k,k+1,k+2]
    else:
        seen.add(face)
        for edge in edges:edge_count[edge]+=1
if extra:
    P,n,tex,wt=[np.vstack([q,q[extra]]) for q in (P,n,tex,wt)]
s=Parts();s.add('WhiteDragon_Meshy',P,n,tex,tris,wt,0)
s.export('WhiteDragonHead',dict(source=f.name,source_sha256=hashlib.sha256(payload).hexdigest(),axis='glTF XZY to UE',scale_cm=scale,origin=offset.tolist(),horizontal_alignment=centre.tolist(),edge_splits=len(extra)//3))
for key,item in [('BaseColor',mat['pbrMetallicRoughness']['baseColorTexture']),('NormalGL',mat['normalTexture']),('MR',mat['pbrMetallicRoughness']['metallicRoughnessTexture'])]:
    img=doc['images'][doc['textures'][item['index']]['source']]
    if img['mimeType']!='image/png':raise RuntimeError('Unsupported map format')
    (g/('WhiteDragon_'+key+'.png')).write_bytes(raw(img['bufferView']))
