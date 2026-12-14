"""
Step 0c: Inspect exact per-material-slot bounds on existing rear grips & export exact
native interface collar meshes (.obj in UE cm) + check UE asset referencers for cleanup targets.
"""
import json
from pathlib import Path
import unreal as u

OUT_DIR = Path(r"D:\FPS3D\FPSGAME\Work\StableRearGripReplace_20261214\probe\interfaces")
OUT_DIR.mkdir(parents=True, exist_ok=True)

E = u.EditorAssetLibrary
AU = u.GeometryScript_AssetUtils
Q = u.GeometryScript_MeshQueries
LU = u.GeometryScript_List
MATS = u.GeometryScript_Materials


def pick(res, cls):
    return next(x for x in res if isinstance(x, cls)) if isinstance(res, tuple) else res


def export_slot_obj(sm_path: str, slot_indices: list, out_obj: Path):
    sm = u.load_asset(sm_path)
    if not sm:
        return None
    dm = u.DynamicMesh()
    AU.copy_mesh_from_static_mesh(
        sm, dm,
        u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
    )
    vpos = LU.convert_vector_list_to_array(pick(Q.get_all_vertex_positions(dm, True), u.GeometryScriptVectorList))
    tids = LU.convert_index_list_to_array(pick(Q.get_all_triangle_i_ds(dm), u.GeometryScriptIndexList))

    slot_set = set(slot_indices)
    kept_tris = []
    used_verts = {}
    new_verts = []
    slot_stats = {}

    for tid in tids:
        mid_r = MATS.get_triangle_material_id(dm, tid)
        mid = int(mid_r[0]) if isinstance(mid_r, tuple) else int(mid_r)
        tv_r = Q.get_triangle_indices(dm, tid)
        iv = tv_r[0] if isinstance(tv_r, tuple) else tv_r
        a, b, c = int(iv.x), int(iv.y), int(iv.z)
        if mid not in slot_stats:
            slot_stats[mid] = [0, [1e9, 1e9, 1e9], [-1e9, -1e9, -1e9]]
        st = slot_stats[mid]
        st[0] += 1
        for vi in (a, b, c):
            p = vpos[vi]
            for k, val in enumerate((float(p.x), float(p.y), float(p.z))):
                if val < st[1][k]: st[1][k] = val
                if val > st[2][k]: st[2][k] = val
        if mid in slot_set:
            tri_new = []
            for vi in (a, b, c):
                if vi not in used_verts:
                    used_verts[vi] = len(new_verts) + 1
                    p = vpos[vi]
                    new_verts.append((float(p.x), float(p.y), float(p.z)))
                tri_new.append(used_verts[vi])
            kept_tris.append((mid, tri_new))

    if out_obj and kept_tris:
        lines = [f"# Exported from {sm_path} slots={slot_indices} (UE cm)"]
        for x, y, z in new_verts:
            lines.append(f"v {x:.5f} {y:.5f} {z:.5f}")
        cur_mid = -1
        for mid, (i0, i1, i2) in kept_tris:
            if mid != cur_mid:
                lines.append(f"g slot_{mid}")
                cur_mid = mid
            lines.append(f"f {i0} {i1} {i2}")
        out_obj.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Format stats
    names = [str(m.material_slot_name) for m in sm.static_materials]
    out_stats = {}
    for mid, (cnt, mn, mx) in sorted(slot_stats.items()):
        sname = names[mid] if mid < len(names) else f"slot_{mid}"
        out_stats[f"{mid}:{sname}"] = {
            "tris": cnt,
            "min": [round(x, 3) for x in mn],
            "max": [round(x, 3) for x in mx],
        }
    return out_stats


TARGETS = [
    ("hk416", "/Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_stable_antislip_reargrip", [2]),
    ("m16a2", "/Game/Weapons/M16A2/UniversalAttachments20260920/Meshes/SM_M16_stable_antislip_reargrip", [0]),
    ("a762", "/Game/Weapons/A762/Accessories05/Meshes/SM_A762_stable_antislip_reargrip", [0]),
    ("pkm", "/Game/Weapons/PKMLowpoly20260922/Accessories14/Meshes/SM_PKM_stable_antislip_reargrip", [0]),
    ("lmg201", "/Game/Weapons/LMG201/Accessories22/Meshes/SM_LMG201_stable_antislip_reargrip", [0]),
    ("m249", "/Game/Weapons/M249/CommonParts20261108/Meshes/SM_M249_stable_antislip_reargrip", [0]),
    ("super90", "/Game/Weapons/Super90/RearGrips20261012/Meshes/SM_Super90_stable_antislip_reargrip", [1, 2]),
    ("saiga12k", "/Game/Weapons/Saiga12K/Detail20261018/Attachments/SM_Saiga12K_stable_antislip_reargrip", [2]),
    ("akm", "/Game/Weapons/StableAntiSlipRearGrip/Selected91727/AKM/SM_StableAntiSlipRearGrip", [1]),
    ("qbz191", "/Game/Weapons/StableAntiSlipRearGrip/Selected91727/QBZ191/SM_StableAntiSlipRearGrip", [1]),
]

summary = {}
for w, path, slots in TARGETS:
    obj_path = OUT_DIR / f"{w}_interface.obj"
    st = export_slot_obj(path, slots, obj_path)
    summary[w] = {"asset": path, "exported_slots": slots, "slots": st}
    u.log(f"INTERFACE_PROBE {w}: {json.dumps(st)}")

# Also check referencers for deletion candidates!
cleanup_roots = [
    "/Game/Weapons/StableAntiSlipRearGrip",
    "/Game/Weapons/M4/EnergyAccelerator_20261213/Attachments/SM_M4_EnergyAccel_RearGrip",
    "/Game/Weapons/M4/EnergyAccelerator_20261213/Attachments/SM_M4Energy_GripExt_Stable",
    "/Game/ColdSteelData/AttachmentIcons20260913/ue_m4a1_reargrip_m4a1_energy_accel_reargrip",
    "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_m4a1_reargrip_m4a1_energy_accel_reargrip",
]
refs_report = {}
for r in cleanup_roots:
    if E.does_directory_exist(r):
        assets = list(E.list_assets(r, recursive=True, include_folder=False))
        for a in assets:
            pkg = a.split(".")[0]
            refs = list(E.find_package_referencers_for_asset(pkg, load_assets_to_confirm=False))
            refs_report[pkg] = refs
    elif E.does_asset_exist(r):
        refs = list(E.find_package_referencers_for_asset(r, load_assets_to_confirm=False))
        refs_report[r] = refs

(OUT_DIR / "interface_and_refs_summary.json").write_text(
    json.dumps({"interfaces": summary, "cleanup_refs": refs_report}, indent=2),
    encoding="utf-8",
)
u.log("STEP0C_INTERFACE_AND_REFS_DONE")
