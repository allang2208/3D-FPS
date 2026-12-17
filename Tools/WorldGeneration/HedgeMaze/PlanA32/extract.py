"""Read the unmodified PNG chunks, original triangles, split vertex normals and UVs from the source collection."""
from pathlib import Path
import os,hashlib
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
dest=base/"PlanA32"
out=dest/"Textures"
out.mkdir(exist_ok=True,parents=True)
import struct,json, pathlib,numpy as np
src=base/"MeshyTheme01"
b=(src/"Meshy_AI_Gothic_Crypt_Ruins_20261214_texture_remesh_quad.glb").read_bytes()
n=struct.unpack_from("<I",b,12)[0]
g=json.loads(b[20:20+n])
data=b[n+28:]
def vals(i):
    a=g["accessors"][i];v=g["bufferViews"][a['bufferView']]
    return np.frombuffer(data,dtype={5126:'<f4',5123:'<u2',5125:'<u4'}[a["componentType"]],count=a["count"]*dict(SCALAR=1,VEC2=2,VEC3=3,VEC4=4)[a['type']],offset=v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(a["count"],-1)
p=g["meshes"][0]["primitives"][0]
a=p["attributes"]; v=vals(a["POSITION"]); tri=vals(p["indices"]).reshape(-1,3)

if set(g['nodes'][0])-{'name','mesh'} or len(g['meshes'])!=1:raise ValueError("Unknown source transform")
mask=(v[:,0]<0)&(v[:,1]>0)
q=v[mask][:,[0,2,1]].copy()
q[:,1]*=-1
lo=q.min(0);hi=q.max(0);scale=580./(hi[0]-lo[0]);q-=[*(.5*(lo+hi))[:2],lo[2]];q*=scale
radius=np.linalg.norm(q[:,:2],axis=1)

# Empty space separates the three objects in this specific sheet. No welding across UV or normal seams.
if np.any(mask[tri].any(1)!=mask[tri].all(1)):raise ValueError('Source is not separable')
remap=np.cumsum(mask)-1
indices=remap[tri[mask[tri].all(1)]].astype(np.int32)
norm=vals(a['NORMAL'])[mask][:,[0,2,1]].copy()
norm[:,1]*=-1
tex=vals(a['TEXCOORD_0'])[mask].copy()
tex[:,1]=1.-tex[:,1]
# Channel 1 isolates the luminaire in both imports, without rebaking the GLB atlas.
tag=np.stack([(radius<62)&(q[:,2]>150)&(q[:,2]<350),np.clip((q[:,2]-160)/160,0,1)],axis=1).astype('float32')
np.savez(dest/"Pavilion.npz",pos=q,normal=norm,uv=tex,tag=tag,index=indices)
meta=dict(source=src.name+"/Meshy_AI_Gothic_Crypt_Ruins_20261214_texture_remesh_quad.glb",sha256=hashlib.sha256(b).hexdigest(),faces=len(indices),vertices=len(q),scale_cm=float(scale),images={})
for im,suffix in zip(g['images'],['N','D','MR']):
    vw=g['bufferViews'][im['bufferView']]
    buf=data[vw['byteOffset']:vw['byteOffset']+vw['byteLength']]
    f=out/("T_HM_A32_Pavilion_"+suffix+".png")
    f.write_bytes(buf)
    meta["images"][f.name]=dict(dimensions=struct.unpack_from('>II',buf,16),sha256=hashlib.sha256(buf).hexdigest())
(dest/"original.json").write_text(json.dumps(meta,indent=2))
print('Extracted',meta['faces'],'triangles,',list(meta['images']))
