"""Area-weighted barycentric samples of LOD0 surfaces. No camera, render or viewport."""
import bpy, json, numpy as np, os
from pathlib import Path
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
dest=base/"PlanA33"
rng=np.random.default_rng(331215)
def sample(f,n):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(f),use_image_search=False)
    obj=max((m for m in bpy.data.objects if m.type=='MESH' and not m.name.startswith(('UCX','UBX'))),key=lambda m:len(m.data.polygons))
    m=obj.data
    m.calc_loop_triangles()
    tris=m.loop_triangles
    area=np.array([t.area for t in tris])
    sel=rng.choice(len(tris),n,p=area/area.sum())
    idx=np.array([tris[int(k)].loops[:] for k in sel])
    weights=rng.dirichlet([1.,1.,1.],size=n)
    sets=[]
    for layer in list(m.uv_layers)[:3]:
        buf=np.empty(len(m.loops)*2,dtype=np.float32)
        layer.data.foreach_get("uv",buf)
        val=(buf.reshape(-1,2)[idx]*weights[:,:,None]).sum(axis=1)
        val[:,1]=1.-val[:,1]
        sets.append(val)
    return np.hstack(sets).astype('float32')
kit=json.loads((base/'PlanA28/kit.json').read_text())
samples=[sample(base/'PlanA28/Meshes'/entry['lods'][0],6500) for k,entry in kit.items() if k.startswith('leaf_')]
res={'leaf':np.vstack(samples),'wax':sample(base/'PlanA32/Meshes/SM_HM_A32_CourtVotives.fbx',51000),
     'stone':sample(base/'PlanA32/Meshes/SM_HM_A32_MoonCourtPavilion.fbx',140000)}
for key,name in [('crypt','BrokenSarcophagus'),('wall','OssuaryWallNiche'),('cover','OssuaryParapetCover')]:
    res[key]=sample(base/'MeshyTheme01/Repaired'/('SM_HM_T1_'+name+'.fbx'),68000)
np.savez_compressed(dest/'samples.npz',**res)
print("HM33", {k:s.shape for k,s in res.items()})
