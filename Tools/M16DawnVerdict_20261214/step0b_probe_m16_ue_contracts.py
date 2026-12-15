"""Step 0B (Read-Only UE 5.8 Probe): Inspect exact UE 5.8 SK_M16_Manny material slot order,
material paths, skeleton path, bone indices, LOD count, and UV sets.
Outputs: F:/FPSGAMEData/ArtProduction/M16DawnVerdict_20261214/Contracts/ue_m16_contracts.json
Zero assets modified!
"""
import json
from pathlib import Path
import unreal as u

OUT = Path(r"F:/FPSGAMEData/ArtProduction/M16DawnVerdict_20261214/Contracts/ue_m16_contracts.json")
OUT.parent.mkdir(parents=True, exist_ok=True)

SK_PATH = "/Game/Weapons/M16A2/Gameplay20260919/SK_M16_Manny"
sk = u.load_asset(SK_PATH)
if not sk:
    raise RuntimeError(f"Failed to load {SK_PATH}")

S = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
AU = u.GeometryScript_AssetUtils
Q = u.GeometryScript_MeshQueries
LU = u.GeometryScript_List
MATS = u.GeometryScript_Materials
BW = u.GeometryScript_BoneWeights

dm = u.DynamicMesh()
AU.copy_mesh_from_skeletal_mesh(
    sk, dm,
    u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
    u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
)

slots = []
for i, m in enumerate(sk.materials):
    mi = m.material_interface
    slots.append({
        "index": i,
        "slot_name": str(m.material_slot_name),
        "material_path": mi.get_path_name() if mi else None,
        "tris": 0,
    })

def pick(res, cls):
    return next(x for x in res if isinstance(x, cls)) if isinstance(res, tuple) else res

all_tids = LU.convert_index_list_to_array(pick(Q.get_all_triangle_i_ds(dm), u.GeometryScriptIndexList))
for tid in all_tids:
    ret = MATS.get_triangle_material_id(dm, tid)
    mid = next(int(x) for x in ret if isinstance(x, int)) if isinstance(ret, tuple) else int(ret)
    if 0 <= mid < len(slots):
        slots[mid]["tris"] += 1

bi_ret = BW.get_all_bones_info(dm)
bones_arr = bi_ret[1] if isinstance(bi_ret, tuple) else bi_ret
wpn_bones = {
    str(b.name): {"index": int(b.index), "parent_index": int(b.parent_index)}
    for b in bones_arr
    if any(k in str(b.name).lower() for k in ("wpn", "root", "ik_hand"))
}

report = {
    "asset": SK_PATH,
    "skeleton": sk.skeleton.get_path_name() if sk.skeleton else None,
    "lod_count": int(S.get_lod_count(sk)),
    "uv_sets": int(Q.get_num_uv_sets(dm)),
    "slot_count": len(slots),
    "slots": slots,
    "wpn_bones": wpn_bones,
    "total_bones": len(bones_arr),
}
OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
u.log(f"M16_UE_PROBE_OK: slots={len(slots)} lods={report['lod_count']} uvs={report['uv_sets']} bones={len(bones_arr)}")
