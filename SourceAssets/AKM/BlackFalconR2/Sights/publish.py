"""Check the reopened game package and publish only the Black Falcon appearance."""
from pathlib import Path
import hashlib
import json
import os
import shutil

from mathutils import Quaternion
from mathutils.bvhtree import BVHTree
import numpy as np

HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[3]
CONTENT=(PROJECT/"Content").resolve()
ART=CONTENT.parent/"ArtProduction/SourceAssets/Weapons"
OUT=ART/"AKMBlackFalcon/R2/Sights"
REF=ART/"AKMIronSturgeon/R19_RailFit/NativeSightCheck"


def read(file):return json.loads(file.read_text(encoding="utf8"))
def sha(file):return hashlib.sha256(file.read_bytes()).hexdigest()
def points(file):return np.fromfile(file,"<f4").reshape(-1,3)
def faces(file):return np.fromfile(file,"<i4").reshape(-1,3)
def bvh(vertices,triangles):return BVHTree.FromPolygons(vertices.tolist(),triangles.tolist(),all_triangles=True)


d=read(OUT/"author.json"); saved=read(OUT/"readback.json")
if not saved.get("skin_weights_sha256"):raise RuntimeError("The reopened skin weight fingerprint is missing")
src=CONTENT/(d["asset"].split(".",1)[0][6:]+".uasset")
if sha(src)!=d["source_hash"]:raise RuntimeError("The native gun changed during authoring")
sv=points(REF/"native.xyz");dv=points(OUT/"derived.xyz");sf=faces(REF/"native.tri")
if not np.array_equal(sf,faces(OUT/"derived.tri")):raise RuntimeError("The factory LOD index buffer changed")
if not np.array_equal(np.fromfile(REF/"native.mat","<i4"),np.fromfile(OUT/"derived.mat","<i4")):raise RuntimeError("The original face/material assignment changed")
changes=read(OUT/"vertices.json")
dz=np.array([changes.get(",".join(str(round(float(a)*1000)) for a in v),0) for v in sv])
expected=sv+dz[:,None]*d["root_space_up"]
errors=np.linalg.norm(dv-expected,axis=1)
if errors.max()>2e-5 or not np.array_equal(dv[dz==0],sv[dz==0]):raise RuntimeError("Unexpected displacement on the native body")
root=read(REF/"native_lod.json")["bones"]["WPN_root"]
x,y,z,w=root["rotation"]
rot=np.array(Quaternion((w,x,y,z)).to_matrix())
sf_changed=sf[(dz[sf]>0).any(axis=1)]
old,new=((v-root["translation"])@rot for v in (sv,dv))
opt=points(OUT/"pso.xyz")
opt=np.column_stack([-opt[:,1],opt[:,0],opt[:,2]])
scope=bvh(opt,faces(OUT/"pso.tri"))
before=len(scope.overlap(bvh(old,sf_changed)));after=len(scope.overlap(bvh(new,sf_changed)))
if after:raise ValueError("Native PSO intersects raised iron geometry: "+str((before,after)))
rel=Path(d["target"][6:]+".uasset")
packed=OUT/"Host/Content"/rel
target=CONTENT/rel;target.parent.mkdir(parents=True,exist_ok=True)
if not target.exists():
    tmp=target.with_name(".BF_Irons_"+str(os.getpid())+".pending")
    shutil.copy2(packed,tmp);tmp.rename(target)
if sha(target)!=sha(packed):raise RuntimeError("The target package already has different content")
receipt={"package":d["target"],"file":str(target),"sha256":sha(target),"factory_package":str(src),"factory_sha256":sha(src),
         "mesh_sockets":saved["sockets"],"screen_target_source":"Native post crown centre and rear notch shoulder inner top midpoint",
         "shifted_art_islands":len(d["groups"]),"unchanged_vertices":int((dz==0).sum()),"modified_vertices":int((dz>0).sum()),
         "maximum_deviation_from_prescribed_surface":float(errors.max()),"renderer_triangles":len(sf),"stable_reference_bones":saved["stable_rest_bones"],
         "same_render_triangle_indices":True,"same_material_per_render_triangle":True,"same_skin_weight_fingerprint":saved["skin_weights_sha256"],
         "native_pso_iron_overlap_before_after":[before,after],"roof_gap_before_after_game_units":[d["old_silhouette_gap"],d["new_silhouette_gap"]],
         "authored_lift_game_units":d["lift_render_units"],"staged_recovery":str(packed)}
(OUT/"published.json").write_text(json.dumps(receipt,indent=2),encoding="utf8")
print("BLACK_FALCON_R2_IRONS_READY",target,flush=True)
