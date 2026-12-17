from pathlib import Path
import os, json, hashlib, shutil
here=Path(__file__).resolve().parent
project=here.parents[3]
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA29")
src=base/"PlanA29"

import bpy,numpy as np
# Surface-area quadrature of the actual laid-out V28 four-variant meshes at LOD0.
samples=[]
rng=np.random.default_rng(292025)
for entry in json.loads((base/"PlanA28/kit.json").read_text()).values():
    if "Entry" in entry["name"]:continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(base/"PlanA28/Meshes"/entry["lods"][0]))
    for o in bpy.context.scene.objects:
        if o.type!="MESH": continue
        m=o.data
        weights=np.array([q.area for q in m.polygons])
        ids=rng.choice(len(weights),size=max(2500,int(weights.sum()*18000)),p=weights/weights.sum())
        ls=np.array([q.loop_indices[:] for q in m.polygons])[ids]
        bc=rng.dirichlet([1,1,1],len(ids))
        data=[]
        for layer in list(m.uv_layers)[:3]:
            coords=np.array([list(q.uv) for q in layer.data])
            coords[:,1]=1.-coords[:,1]
            data.append((coords[ls]*bc[:,:,None]).sum(axis=1))
        samples.append(np.column_stack(data))
arr=np.concatenate(samples)
np.save(src/"LeafSamples.npy",arr)
print("HM29 leaf material samples",len(arr),"bank",int((arr[:,2]>1.5).sum()))
