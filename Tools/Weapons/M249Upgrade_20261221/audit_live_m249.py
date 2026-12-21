"""Full live audit & export of /Game/Weapons/M249/SK_M249_V7 + its materials, sockets, bones, and MW19 PKM_Charge tracks."""
import json
from pathlib import Path
import unreal as u

OUT_DIR = Path(r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\Audit")
OUT_DIR.mkdir(parents=True, exist_ok=True)

SK_PATH = "/Game/Weapons/M249/SK_M249_V7"
sk = u.load_asset(SK_PATH)
assert isinstance(sk, u.SkeletalMesh), f"Failed to load {SK_PATH}"

# 1. Dump exact ref-pose bone transforms (no MeshMergeUtilities FBX export needed under NullRHI)
ref_bones = {}
try:
    sm_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    num_lods = sm_sub.get_lod_count(sk)
except Exception:
    num_lods = -1

# 2. Dump material slots + material parameters + textures
mats_info = []
for i, sm in enumerate(sk.get_editor_property("materials")):
    mi = sm.material_interface
    entry = {
        "index": i,
        "slot_name": str(sm.material_slot_name),
        "material_path": mi.get_path_name() if mi else None,
        "material_class": mi.get_class().get_name() if mi else None,
        "parent": None,
        "scalars": {},
        "vectors": {},
        "textures": {},
    }
    if isinstance(mi, u.MaterialInstance):
        p = mi.get_editor_property("parent")
        entry["parent"] = p.get_path_name() if p else None
        for sp in mi.get_editor_property("scalar_parameter_values"):
            entry["scalars"][str(sp.parameter_info.name)] = round(float(sp.parameter_value), 4)
        for vp in mi.get_editor_property("vector_parameter_values"):
            c = vp.parameter_value
            entry["vectors"][str(vp.parameter_info.name)] = [round(c.r, 4), round(c.g, 4), round(c.b, 4), round(c.a, 4)]
        for tp in mi.get_editor_property("texture_parameter_values"):
            t = tp.parameter_value
            entry["textures"][str(tp.parameter_info.name)] = t.get_path_name() if t else None
    elif isinstance(mi, u.Material):
        entry["parent"] = "BaseMaterial"
    mats_info.append(entry)

# 3. Dump all sockets on SK_M249_V7
sockets_info = []
for si in range(sk.num_sockets()):
    sock = sk.get_socket_by_index(si)
    loc = sock.relative_location
    rot = sock.relative_rotation
    scl = sock.relative_scale
    sockets_info.append({
        "source": "mesh",
        "name": str(sock.socket_name),
        "bone": str(sock.bone_name),
        "loc": [round(loc.x, 4), round(loc.y, 4), round(loc.z, 4)],
        "rot": [round(rot.pitch, 4), round(rot.yaw, 4), round(rot.roll, 4)],
        "scale": [round(scl.x, 4), round(scl.y, 4), round(scl.z, 4)],
    })

# 4. Dump weapon bones (non-Manny) + LOD count
skel_info = {"skeleton_path": sk.skeleton.get_path_name(), "num_lods": num_lods, "weapon_bones": []}
# Inspect via AnimationLibrary / Skeleton
bnames = []
try:
    sm_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    skel_info["total_bones"] = sk.skeleton.get_editor_property("bone_tree").__len__() if hasattr(sk.skeleton, "get_editor_property") else -1
except Exception:
    pass

# 5. Check all M249 WetMaterials / Finish assets under /Game/Weapons/M249
ar = u.AssetRegistryHelpers.get_asset_registry()
m249_assets = ar.get_assets_by_path("/Game/Weapons/M249", recursive=True)
wet_or_mat = []
for ad in m249_assets:
    cn = str(ad.asset_class_path.asset_name)
    pn = str(ad.package_name)
    if "Wet" in pn or "Finish" in pn or "Surface" in pn or cn in ("Material", "MaterialInstanceConstant", "DataAsset"):
        if "CommonParts" not in pn and "CommonOptics" not in pn:
            wet_or_mat.append({"pkg": pn, "class": cn})

# 6. Check PKM_Charge & hand_r animation track excursion in M249_MW19_R2 clips!
charge_tracks = {}
probe_bones = ["WPN_root", "PKM_Charge", "PKM_InnerCarrier", "WPN_bolt", "PKM_Cover", "PKM_Tray", "hand_r", "hand_l"]
for clip in ("idle", "draw_first", "reload", "reload_empty", "reload_smag", "reload_smag_empty", "fire", "inspect"):
    ap = f"/Game/Weapons/M249_MW19_R2/Animations/A_M249_MW19_{clip}"
    seq = u.load_asset(ap)
    if not isinstance(seq, u.AnimSequence):
        charge_tracks[clip] = "MISSING"
        continue
    dmi = seq.get_editor_property("data_model_interface")
    nkeys = int(dmi.get_number_of_keys())
    sec = float(seq.get_play_length())
    samples = min(nkeys, 120)
    per_bone = {bn: [] for bn in probe_bones}
    for k in range(samples):
        t = sec * (k / max(1, samples - 1))
        poses = u.AnimationLibrary.get_bone_poses_for_time(seq, probe_bones, t, False, sk)
        for bn, xf in zip(probe_bones, poses):
            per_bone[bn].append([xf.translation.x, xf.translation.y, xf.translation.z])
    info = {"keys": nkeys, "sec": round(sec, 3), "bones": {}}
    for bn in probe_bones:
        arr = per_bone[bn]
        xs = [p[0] for p in arr]; ys = [p[1] for p in arr]; zs = [p[2] for p in arr]
        info["bones"][bn] = {
            "t0": [round(arr[0][0], 4), round(arr[0][1], 4), round(arr[0][2], 4)],
            "span": [round(max(xs)-min(xs), 4), round(max(ys)-min(ys), 4), round(max(zs)-min(zs), 4)],
            "min_xyz": [round(min(xs), 4), round(min(ys), 4), round(min(zs), 4)],
            "max_xyz": [round(max(xs), 4), round(max(ys), 4), round(max(zs), 4)],
        }
    charge_tracks[clip] = info

out = {
    "sk_path": SK_PATH,
    "num_lods": num_lods,
    "materials": mats_info,
    "sockets": sockets_info,
    "m249_mat_and_wet_assets": wet_or_mat,
    "charge_tracks": charge_tracks,
}
(OUT_DIR / "m249_live_audit.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
u.log(f"M249_LIVE_AUDIT_DONE: slots={len(mats_info)} sockets={len(sockets_info)} lods={num_lods}")
