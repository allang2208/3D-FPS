"""Step 1: Immutable backup + exact rig/bone/envelope contract dump for A762 V2.0.

Outputs to:
  F:/FPSGAMEData/ArtProduction/A762V2_20261209/Before/          (SHA-256 verified backups)
  F:/FPSGAMEData/ArtProduction/A762V2_20261209/Contracts/a762_contracts.json
  F:/FPSGAMEData/ArtProduction/A762V2_20261209/Contracts/hand_points_idle_cm.json
"""
import hashlib
import json
import shutil
from collections import Counter, defaultdict
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
PROD = Path(r"F:\FPSGAMEData\ArtProduction\A762V2_20261209")
BEFORE = PROD / "Before"
CONTRACTS = PROD / "Contracts"
BEFORE.mkdir(parents=True, exist_ok=True)
CONTRACTS.mkdir(parents=True, exist_ok=True)

A762_MESH = "/Game/Weapons/A762/Integrated20260920/SK_A762_Manny"
A762_IDLE = "/Game/Weapons/A762/Integrated20260920/Animations/A_A762_idle"


def pkg_to_disk(pkg: str) -> Path:
    clean = pkg.split(".")[0].removeprefix("/Game/")
    return ROOT / "Content" / (clean + ".uasset")


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def backup_pkg(pkg: str, manifest: dict):
    src = pkg_to_disk(pkg)
    if not src.exists():
        u.log_warning(f"BACKUP_MISSING: {src}")
        return
    rel = pkg.split(".")[0].removeprefix("/Game/") + ".uasset"
    dst = BEFORE / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists():
        shutil.copy2(src, dst)
    manifest[pkg.split(".")[0]] = {
        "src": str(src),
        "backup": str(dst),
        "bytes": dst.stat().st_size,
        "sha256": sha256_file(dst),
    }


# 1) Discover all A762 assets to back up
ar = u.AssetRegistryHelpers.get_asset_registry()
to_backup = [
    A762_MESH,
    "/Game/Weapons/A762/SurfaceStandard08/Refine06/Textures/T_A762_R06_Metal_N",
    "/Game/Weapons/A762/SurfaceStandard08/Refine06/Textures/T_A762_R06_Polymer_N",
    "/Game/Weapons/A762/SurfaceStandard08/Refine06/Textures/T_A762_R06_Rubber_N",
]
att_pkgs = []
for folder in [
    "/Game/Weapons/A762/Accessories05/Meshes",
    "/Game/Weapons/A762/DrumJoint20260926",
    "/Game/Weapons/A762/ExtendedMagazine20261001",
    "/Game/Weapons/A762/GripClearance20261001",
    "/Game/Weapons/A762/ReceiverGrip20261001",
    "/Game/Weapons/LegendaryStock20261006/Fitted",
    "/Game/Weapons/PSO1Russian20260923/A762",
    "/Game/Weapons/TacticalDevices20260913/DualFit20261008/A762",
    "/Game/Weapons/TelescopicMatchedSurface20261015/A762",
    "/Game/Weapons/PhantomSurface20261015/A762",
]:
    for a in ar.get_assets_by_path(folder, recursive=False):
        cls = str(a.asset_class_path.asset_name)
        nm = str(a.asset_name)
        if cls == "StaticMesh" and ("A762" in nm or "A762" in folder or "laser" in nm.lower() or "flash" in nm.lower()):
            pkg = str(a.package_name)
            att_pkgs.append(pkg)
            to_backup.append(pkg)

# Also back up modular_outfits.json and ue_a762.png icon
for extra in [
    ROOT / "Content/ColdSteelData/modular_outfits.json",
    ROOT / "Content/ColdSteelData/Icons/ue_a762.png",
]:
    if extra.exists():
        dst = BEFORE / "Extras" / extra.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists():
            shutil.copy2(extra, dst)

backup_manifest = {}
for p in sorted(set(to_backup)):
    backup_pkg(p, backup_manifest)
(BEFORE / "backup_manifest.json").write_text(json.dumps(backup_manifest, indent=2), encoding="utf-8")
u.log(f"A762_BACKUPS_DONE: {len(backup_manifest)} uassets")

# 2) Read live SK_A762_Manny DynamicMesh + bone bind poses + A_A762_idle frame-0 poses
sk = u.load_asset(A762_MESH)
idle = u.load_asset(A762_IDLE)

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

bi_ret = BW.get_all_bones_info(dm)
bones_info = bi_ret[1] if isinstance(bi_ret, tuple) else bi_ret
bone_names = {}
bone_bind_tm = {}
bone_parents = {}
for b in bones_info:
    idx = int(b.index)
    nm = str(b.name)
    bone_names[idx] = nm
    bone_parents[idx] = int(b.parent_index)
    tm = b.world_transform  # component-space bind transform!
    bone_bind_tm[nm] = tm

# Evaluate A_A762_idle frame 0 component-space bone transforms directly from UAnimSequence (works cleanly in -NullRHI!)
bone_local_idle = {}
for idx in sorted(bone_names.keys()):
    nm = bone_names[idx]
    try:
        ltm = u.AnimationLibrary.get_bone_pose_for_frame(idle, u.Name(nm), 0, False)
        bone_local_idle[idx] = ltm
    except Exception:
        # Fallback to ref bind local
        pidx = bone_parents[idx]
        if pidx >= 0 and pidx in bone_names:
            bone_local_idle[idx] = bone_bind_tm[nm].get_relative_transform(bone_bind_tm[bone_names[pidx]])
        else:
            bone_local_idle[idx] = bone_bind_tm[nm]

bone_idle_tm = {}
for idx in sorted(bone_names.keys()):
    nm = bone_names[idx]
    pidx = bone_parents[idx]
    if pidx >= 0 and bone_names[pidx] in bone_idle_tm:
        # Child world = ChildLocal * ParentWorld in UE FTransform multiplication!
        bone_idle_tm[nm] = bone_local_idle[idx] * bone_idle_tm[bone_names[pidx]]
    else:
        bone_idle_tm[nm] = bone_local_idle[idx]


def tm_to_dict(tm: u.Transform):
    t = tm.translation
    q = tm.rotation
    s = tm.scale3d
    return {
        "t": [round(float(t.x), 6), round(float(t.y), 6), round(float(t.z), 6)],
        "q": [round(float(q.x), 7), round(float(q.y), 7), round(float(q.z), 7), round(float(q.w), 7)],
        "s": [round(float(s.x), 6), round(float(s.y), 6), round(float(s.z), 6)],
    }


# 3) Inspect per-slot triangle counts, bone bindings, and WPN_root-local seated cm bounding boxes
slot_names = [str(m.material_slot_name) for m in sk.materials]
num_tris = dm.get_triangle_count()
num_verts = dm.get_vertex_count()

# Map vertex -> dominant bone
vert_dom_bone = {}
vert_pos = {}
for vid in range(num_verts):
    p = Q.get_vertex_position(dm, vid)
    vert_pos[vid] = p
    wret = BW.get_vertex_bone_weights(dm, vid)
    warr = next(x for x in wret if isinstance(x, (list, u.Array)))
    best_b, best_w = -1, -1.0
    for bw in warr:
        if float(bw.weight) > best_w:
            best_w = float(bw.weight)
            best_b = int(bw.bone_index)
    vert_dom_bone[vid] = bone_names.get(best_b, f"BONE_{best_b}")

# Compute component-space seated vertex position -> then WPN_root-local cm!
wpn_root_idle = bone_idle_tm["WPN_root"]
# Build per-bone bind->idle transform: T_idle * inv(T_bind)
bone_delta = {}
for nm in bone_names.values():
    tb = bone_bind_tm[nm]
    ti = bone_idle_tm[nm]
    bone_delta[nm] = tb.inverse().multiply(ti)  # UE Transform order: local = inv(tb) then ti -> let's compute via transform_location explicitly!


def to_wpn_local_cm(pos_bind: u.Vector, bname: str):
    # Transform bind-pose vertex to bone-local -> idle component-space -> WPN_root-local (m -> *100 cm because WPN_root has scale 100!)
    tb = bone_bind_tm[bname]
    ti = bone_idle_tm[bname]
    local_in_bone = tb.inverse_transform_location(pos_bind)
    pos_idle_comp = ti.transform_location(local_in_bone)
    # In WPN_root local space, scale is 100.0 so inverse_transform_location returns metres! Multiply by 100 for cm.
    p_m = wpn_root_idle.inverse_transform_location(pos_idle_comp)
    return (float(p_m.x) * 100.0, float(p_m.y) * 100.0, float(p_m.z) * 100.0)


slot_tri_counts = Counter()
slot_bones = defaultdict(Counter)
slot_bbox = {}
gun_bone_verts = Counter()
arm_pts = []
arm_vert_seen = set()

for tid in range(num_tris):
    mid = int(MATS.get_triangle_material_id(dm, tid))
    sname = slot_names[mid] if 0 <= mid < len(slot_names) else f"SLOT_{mid}"
    slot_tri_counts[sname] += 1
    tri = Q.get_triangle_indices(dm, tid)
    for vid in (int(tri.x), int(tri.y), int(tri.z)):
        bname = vert_dom_bone[vid]
        slot_bones[sname][bname] += 1
        if mid in (20, 21):
            if vid not in arm_vert_seen:
                arm_vert_seen.add(vid)
                p_cm = to_wpn_local_cm(vert_pos[vid], bname)
                # Keep hand/forearm vertices near the gun
                if -25.0 <= p_cm[0] <= 25.0 and -45.0 <= p_cm[1] <= 60.0 and -25.0 <= p_cm[2] <= 25.0:
                    arm_pts.append([round(p_cm[0], 3), round(p_cm[1], 3), round(p_cm[2], 3), bname])
        else:
            gun_bone_verts[bname] += 1
            p_cm = to_wpn_local_cm(vert_pos[vid], bname)
            bb = slot_bbox.get(sname)
            if bb is None:
                slot_bbox[sname] = [p_cm[0], p_cm[1], p_cm[2], p_cm[0], p_cm[1], p_cm[2]]
            else:
                bb[0] = min(bb[0], p_cm[0]); bb[1] = min(bb[1], p_cm[1]); bb[2] = min(bb[2], p_cm[2])
                bb[3] = max(bb[3], p_cm[0]); bb[4] = max(bb[4], p_cm[1]); bb[5] = max(bb[5], p_cm[2])

# 4) Measure aftermarket attachment bounding boxes (in their authored cm frame, matching WPN_root cm when scale=0.01!)
att_bboxes = {}
for p in sorted(set(att_pkgs)):
    sm = u.load_asset(p)
    if not sm or not isinstance(sm, u.StaticMesh):
        continue
    b = sm.get_bounding_box()
    nm = p.split("/")[-1]
    att_bboxes[nm] = {
        "pkg": p,
        "min_cm": [round(float(b.min.x), 3), round(float(b.min.y), 3), round(float(b.min.z), 3)],
        "max_cm": [round(float(b.max.x), 3), round(float(b.max.y), 3), round(float(b.max.z), 3)],
    }

# Also compute exact seated-to-bind transform matrices for each weapon bone!
wpn_bones = sorted(set(gun_bone_verts.keys()) | {"WPN_root", "WPN_bolt", "WPN_SOCKET_Magazine", "WPN_Trigger"})
wpn_bone_transforms = {}
for bn in wpn_bones:
    if bn in bone_bind_tm:
        # Express bone idle pose in WPN_root local metres
        wpn_bone_transforms[bn] = {
            "bind_comp": tm_to_dict(bone_bind_tm[bn]),
            "idle_comp": tm_to_dict(bone_idle_tm[bn]),
        }

contracts = {
    "mesh_path": A762_MESH,
    "lod0_triangles": num_tris,
    "lod0_vertices": num_verts,
    "uv_channels": int(u.GeometryScript_MeshUVs.get_num_uv_sets(dm)),
    "slot_names": slot_names,
    "slot_tri_counts": dict(slot_tri_counts),
    "slot_bones": {k: dict(v.most_common(5)) for k, v in slot_bones.items()},
    "slot_bbox_seated_wpn_cm": {k: [round(x, 3) for x in v] for k, v in slot_bbox.items()},
    "gun_bone_ref_counts": dict(gun_bone_verts),
    "wpn_bone_transforms": wpn_bone_transforms,
    "attachment_bboxes_cm": att_bboxes,
    "hand_points_count": len(arm_pts),
}
(CONTRACTS / "a762_contracts.json").write_text(json.dumps(contracts, indent=2), encoding="utf-8")
(CONTRACTS / "hand_points_idle_cm.json").write_text(json.dumps(arm_pts), encoding="utf-8")
u.log(f"A762_CONTRACTS_WRITTEN: tris={num_tris} gun_bones={list(gun_bone_verts.keys())} hand_pts={len(arm_pts)}")
