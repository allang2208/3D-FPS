"""Step 0 (Read-Only Probe): Inspect exact UE 5.8 SK_M4_FoldingSights_HK416 slot order,
material paths, bone indices, LODs, UV count, and exact DynamicMesh vertex bounds per slot & bone.

Outputs: F:/FPSGAMEData/ArtProduction/M4FrostArcane_20261213/Contracts/ue_m4_contracts.json
Zero assets modified!
"""
import json
from pathlib import Path
import unreal as u

OUT = Path(r"F:/FPSGAMEData/ArtProduction/M4FrostArcane_20261213/Contracts/ue_m4_contracts.json")
OUT.parent.mkdir(parents=True, exist_ok=True)

SK_PATH = "/Game/Weapons/M4HK416Replica/SK_M4_FoldingSights_HK416"
sk = u.load_asset(SK_PATH)
if not sk:
    raise RuntimeError(f"Failed to load {SK_PATH}")

AU = u.GeometryScript_AssetUtils
Q = u.GeometryScript_MeshQueries
LU = u.GeometryScript_List
MATS = u.GeometryScript_Materials
BW = u.GeometryScript_BoneWeights
UVS = u.GeometryScript_UVs
S = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)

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
        "min_ue_cm": [1e9, 1e9, 1e9],
        "max_ue_cm": [-1e9, -1e9, -1e9],
    })

bi_ret = BW.get_all_bones_info(dm)
bones_arr = bi_ret[1] if isinstance(bi_ret, tuple) else bi_ret
bone_idx_to_name = {int(b.index): str(b.name) for b in bones_arr}
bone_info = {}
for b in bones_arr:
    bn = str(b.name)
    if any(k in bn.lower() for k in ("wpn", "root", "ik_hand")):
        bone_info[bn] = {"index": int(b.index), "parent_index": int(b.parent_index)}

# Read all triangles & vertices to get exact slot bounds and per-bone bounds in UE DynamicMesh cm!
def pick(res, cls):
    return next(x for x in res if isinstance(x, cls)) if isinstance(res, tuple) else res

all_tids = LU.convert_index_list_to_array(pick(Q.get_all_triangle_i_ds(dm), u.GeometryScriptIndexList))
slot_verts = {i: set() for i in range(len(slots))}
for tid in all_tids:
    ret = MATS.get_triangle_material_id(dm, tid)
    mid = next(int(x) for x in ret if isinstance(x, int)) if isinstance(ret, tuple) else int(ret)
    if 0 <= mid < len(slots):
        slots[mid]["tris"] += 1
        tv = Q.get_triangle_indices(dm, tid)
        iv = pick(tv, u.IntVector)
        slot_verts[mid].add(int(iv.x))
        slot_verts[mid].add(int(iv.y))
        slot_verts[mid].add(int(iv.z))

bone_bounds = {}
for mid, vset in slot_verts.items():
    st = slots[mid]
    mn = [1e9, 1e9, 1e9]
    mx = [-1e9, -1e9, -1e9]
    slot_bones = {}
    for vid in vset:
        vp = Q.get_vertex_position(dm, vid)
        p = pick(vp, u.Vector)
        coords = (float(p.x), float(p.y), float(p.z))
        for k in range(3):
            if coords[k] < mn[k]: mn[k] = coords[k]
            if coords[k] > mx[k]: mx[k] = coords[k]
        # Check bone weights for non-arm slots
        if mid not in (6, 7):
            bw_ret = BW.get_vertex_bone_weights(dm, vid)
            bws = bw_ret[1] if isinstance(bw_ret, tuple) and len(bw_ret) > 1 else bw_ret
            if bws and not isinstance(bws, u.DynamicMesh):
                top = max(bws, key=lambda w: float(w.weight))
                bn = bone_idx_to_name.get(int(top.bone_index), "?")
                slot_bones[bn] = slot_bones.get(bn, 0) + 1
                bb = bone_bounds.setdefault(bn, {"count": 0, "min_ue_cm": [1e9,1e9,1e9], "max_ue_cm": [-1e9,-1e9,-1e9]})
                bb["count"] += 1
                for k in range(3):
                    if coords[k] < bb["min_ue_cm"][k]: bb["min_ue_cm"][k] = coords[k]
                    if coords[k] > bb["max_ue_cm"][k]: bb["max_ue_cm"][k] = coords[k]
    if vset:
        st["verts"] = len(vset)
        st["min_ue_cm"] = [round(x, 4) for x in mn]
        st["max_ue_cm"] = [round(x, 4) for x in mx]
        st["bones"] = slot_bones

for bn, bb in bone_bounds.items():
    bb["min_ue_cm"] = [round(x, 4) for x in bb["min_ue_cm"]]
    bb["max_ue_cm"] = [round(x, 4) for x in bb["max_ue_cm"]]

try:
    uv_cnt = int(Q.get_num_uv_sets(dm))
except Exception:
    uv_cnt = -1
lod_cnt = int(S.get_lod_count(sk))

report = {
    "asset": SK_PATH,
    "skeleton": sk.skeleton.get_path_name() if sk.skeleton else None,
    "lod_count": lod_cnt,
    "uv_sets": uv_cnt,
    "slot_count": len(slots),
    "slots": slots,
    "wpn_bones": bone_info,
    "weapon_bone_bounds_ue_cm": bone_bounds,
}
OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
u.log(f"M4_UE_PROBE_OK: slots={len(slots)} lods={lod_cnt} uvs={uv_cnt}")
