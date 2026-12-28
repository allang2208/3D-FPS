r"""Step 0 — Ground-Truth Interface Extraction & Full SHA-256 Backup for PistolExclusiveMuzzles_20261226.

Pure stdlib UE 5.8 -NullRHI Python (no numpy dependency):
1. Full SHA-256 backup of all 6 existing StaticMesh .uassets, all existing icon .png/.uasset files,
   and gunsmith.json -> F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PistolExclusiveMuzzles_20261226/Before/
   with backup_manifest.json & one-click restore_before.ps1!
2. Exports ALL 6 existing muzzle StaticMeshes into local UE-mm binary `.bin` meshes + socket tables.
3. Exports ALL 3 host pistol SkeletalMeshes (SK_PitViper2011_Manny, SK_DW715_Manny, SK_RSH12_Manny)
   excluding arm skin slots, transformed by the EXACT INVERSE of each weapon's live C++ Mount transform:
     - Pit Viper 2011: M1911AttachmentVisual.cpp::SetM1911Muzzle (SI MountOffsetCM = -1.72186285 cm)
     - Dan-Wesson 715: DanWesson715FittedParts.cpp::Configure (WPN_SOCKET_Muzzle + Front-RearSight frame)
     - RSH-12:         M4MuzzleVisual.cpp + RSH12MuzzleAssets::Mount() (attached to WPN_root, Scale 0.01)
4. Computes exact per-material-section interface cross-sections (slide, dust cover, barrel, shroud,
   front sight, factory compensator) in each muzzle's exact local millimeter space -> truth_metrics.json!
5. Audits /Game/Weapons/RSH12/HeavySuppressor20261004/ for any external references.
"""
import array, hashlib, json, math, shutil
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PistolExclusiveMuzzles_20261226")
BEFORE_DIR = PROD_ROOT / "Before"
TRUTH_DIR = PROD_ROOT / "RefTruth"
WORK_DIR = ROOT / r"Work\PistolExclusiveMuzzles_20261226"
for d in (BEFORE_DIR, TRUTH_DIR, WORK_DIR):
    d.mkdir(parents=True, exist_ok=True)

EAL = u.EditorAssetLibrary
AU  = u.GeometryScript_AssetUtils
MQ  = u.GeometryScript_MeshQueries
MT  = u.GeometryScript_Materials
LU  = u.GeometryScript_List
ACTOR_SUB = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)

MUZZLE_SPECS = [
    ("si2011c", "ue_pit_viper2011", "pit_viper_si_compensator",
     "/Game/Weapons/PitViper2011/SICompensator20261003/SM_PitViper2011_SICompensator"),
    ("dw357b",  "ue_dan_wesson715", "dw715_muzzle_brake",
     "/Game/Weapons/DanWesson715/GripBrake20260927/Meshes/SM_dw715_muzzle_brake"),
    ("dw357c",  "ue_dan_wesson715", "dw715_compact_compensator",
     "/Game/Weapons/DanWesson715/MuzzleModels20260927/Meshes/SM_dw715_compact_compensator"),
    ("dw357w",  "ue_dan_wesson715", "dw715_target_muzzle_weight",
     "/Game/Weapons/DanWesson715/MuzzleModels20260927/Meshes/SM_dw715_target_muzzle_weight"),
    ("rshb12",  "ue_rsh12",         "rsh12_large_caliber_brake",
     "/Game/Weapons/RSH12/MuzzleBrake20261005/SM_RSH12_MuzzleBrake"),
    ("rshs12",  "ue_rsh12",         "rsh12_heavy_suppressor",
     "/Game/Weapons/RSH12/CubeSuppressor20261004/SM_RSH12_CubeSuppressor_Long"),
]

HOST_SPECS = {
    "ue_pit_viper2011": "/Game/Weapons/PitViper2011/Integrated20261002/Single/SK_PitViper2011_Manny",
    "ue_dan_wesson715": "/Game/Weapons/DanWesson715/Chrome20260914/SK_DW715_Manny",
    "ue_rsh12":         "/Game/Weapons/RSH12/Native71520261003/single/SK_RSH12_Manny",
}

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def pkg_to_disk(pkg: str) -> Path:
    assert pkg.startswith("/Game/")
    return ROOT / "Content" / (pkg[len("/Game/"):] + ".uasset")

def do_backup():
    entries = []
    targets = []
    for key, wpn, pid, pkg in MUZZLE_SPECS:
        p = pkg_to_disk(pkg)
        if p.exists():
            targets.append((f"mesh_{key}", p))
    icon_root = ROOT / r"Content\ColdSteelData\AttachmentIcons20260913"
    for key, wpn, pid, _ in MUZZLE_SPECS:
        stem = f"{wpn}_muzzle_{pid}"
        for sub in ("", "FramedFirearms"):
            d = (icon_root / sub) if sub else icon_root
            for ext in (".png", ".uasset"):
                f = d / f"{stem}{ext}"
                if f.exists():
                    targets.append((f"icon_{sub or 'raw'}_{key}{ext}", f))
    targets.append(("gunsmith_json", ROOT / r"Content\ColdSteelData\gunsmith.json"))

    restore_lines = [
        "# Auto-generated SHA-256 restore script for PistolExclusiveMuzzles_20261226",
        "$ErrorActionPreference = 'Stop'",
    ]
    for label, src in targets:
        rel = src.relative_to(ROOT)
        dst = BEFORE_DIR / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        h = sha256_file(src)
        assert sha256_file(dst) == h
        entries.append({
            "label": label,
            "orig": str(src),
            "backup": str(dst),
            "bytes": src.stat().st_size,
            "sha256": h,
        })
        restore_lines.append(f"Copy-Item -Force '{dst}' '{src}'")
    restore_lines.append("Write-Host 'RESTORE_COMPLETE: PistolExclusiveMuzzles_20261226'")
    (BEFORE_DIR / "backup_manifest.json").write_text(json.dumps(entries, indent=2, ensure_ascii=False), encoding="utf-8")
    (BEFORE_DIR / "restore_before.ps1").write_text("\n".join(restore_lines) + "\n", encoding="utf-8")
    u.log(f"BACKUP_OK count={len(entries)} dir={BEFORE_DIR}")
    return entries

def pick(res, cls):
    if isinstance(res, tuple):
        for x in res:
            if isinstance(x, cls):
                return x
    return res

def extract_dm_lists(dm):
    v_list = pick(MQ.get_all_vertex_positions(dm, False), u.GeometryScriptVectorList)
    vecs = [(float(v.x), float(v.y), float(v.z)) for v in LU.convert_vector_list_to_array(v_list)]

    t_list = pick(MQ.get_all_triangle_indices(dm, False), u.GeometryScriptTriangleList)
    tris = [(int(t.x), int(t.y), int(t.z)) for t in LU.convert_triangle_list_to_array(t_list)]

    try:
        mid_list = pick(MT.get_all_triangle_material_i_ds(dm), u.GeometryScriptIndexList)
        mids = [int(m) for m in LU.convert_index_list_to_array(mid_list)]
    except Exception:
        mids = [0] * len(tris)
    return vecs, tris, mids

def write_truth_bin(path: Path, pts_ue_mm, tris, mids, slot_names=None):
    head = {
        "vertices": len(pts_ue_mm),
        "triangles": len(tris),
        "slot_names": slot_names or [],
    }
    p_arr = array.array("f")
    for x, y, z in pts_ue_mm:
        p_arr.append(x); p_arr.append(y); p_arr.append(z)
    f_arr = array.array("i")
    for a, b, c in tris:
        f_arr.append(a); f_arr.append(b); f_arr.append(c)
    m_arr = array.array("i", mids)
    with path.open("wb") as fp:
        fp.write((json.dumps(head) + "\n").encode("utf-8"))
        p_arr.tofile(fp)
        f_arr.tofile(fp)
        m_arr.tofile(fp)

def bbox_of(pts):
    if not pts:
        return [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]; zs = [p[2] for p in pts]
    return [round(min(xs), 3), round(min(ys), 3), round(min(zs), 3)], [round(max(xs), 3), round(max(ys), 3), round(max(zs), 3)]

def make_from_xz(fwd, up):
    f = fwd.normal()
    u_orth = (up - f * u.MathLibrary.dot_vector_vector(up, f)).normal()
    r = u.MathLibrary.cross_vector_vector(u_orth, f).normal()
    m = u.Matrix(
        x_plane=u.Plane(f.x, f.y, f.z, 0.0),
        y_plane=u.Plane(r.x, r.y, r.z, 0.0),
        z_plane=u.Plane(u_orth.x, u_orth.y, u_orth.z, 0.0),
        w_plane=u.Plane(0.0, 0.0, 0.0, 1.0),
    )
    return m.rotator().quaternion()

def build_inv_affine(xf: u.Transform):
    inv = u.MathLibrary.invert_transform(xf)
    o = inv.transform_location(u.Vector(0.0, 0.0, 0.0))
    ex = inv.transform_location(u.Vector(1.0, 0.0, 0.0)) - o
    ey = inv.transform_location(u.Vector(0.0, 1.0, 0.0)) - o
    ez = inv.transform_location(u.Vector(0.0, 0.0, 1.0)) - o
    return (
        (float(ex.x), float(ex.y), float(ex.z)),
        (float(ey.x), float(ey.y), float(ey.z)),
        (float(ez.x), float(ez.y), float(ez.z)),
        (float(o.x),  float(o.y),  float(o.z)),
    )

def apply_affine_to_mm(pts_cm, aff):
    (ex0, ex1, ex2), (ey0, ey1, ey2), (ez0, ez1, ez2), (ox, oy, oz) = aff
    out = []
    for x, y, z in pts_cm:
        nx = (x * ex0 + y * ey0 + z * ez0 + ox) * 10.0
        ny = (x * ex1 + y * ey1 + z * ez1 + oy) * 10.0
        nz = (x * ex2 + y * ey2 + z * ez2 + oz) * 10.0
        out.append((nx, ny, nz))
    return out

def compute_mount_xf_in_host(weapon_key: str, sk):
    act = ACTOR_SUB.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
    comp = act.skeletal_mesh_component
    comp.set_skeletal_mesh_asset(sk)
    bones = {}
    for bn in ("WPN_root", "WPN_Barrel", "WPN_Slide", "WPN_SOCKET_Muzzle", "WPN_FrontSight", "WPN_RearSight"):
        if comp.get_bone_index(u.Name(bn)) >= 0:
            bones[bn] = comp.get_socket_transform(u.Name(bn), u.RelativeTransformSpace.RTS_COMPONENT)

    if weapon_key == "ue_pit_viper2011":
        root = bones["WPN_root"]
        up = root.rotation.get_axis_z()
        sight_axis = bones["WPN_FrontSight"].translation - bones["WPN_RearSight"].translation
        fwd = (sight_axis - up * u.MathLibrary.dot_vector_vector(sight_axis, up)).normal()
        origin = bones["WPN_SOCKET_Muzzle"].translation + fwd * (-1.72186285)
        q = make_from_xz(fwd, up)
        mount_comp = u.Transform(location=origin, rotation=q.rotator(), scale=u.Vector(1.0, 1.0, 1.0))
    elif weapon_key == "ue_dan_wesson715":
        root = bones["WPN_root"]
        up = root.rotation.get_axis_z()
        sight_axis = bones["WPN_FrontSight"].translation - bones["WPN_RearSight"].translation
        fwd = (sight_axis - up * u.MathLibrary.dot_vector_vector(sight_axis, up)).normal()
        origin = bones["WPN_SOCKET_Muzzle"].translation
        q = make_from_xz(fwd, up)
        mount_comp = u.Transform(location=origin, rotation=q.rotator(), scale=u.Vector(1.0, 1.0, 1.0))
    elif weapon_key == "ue_rsh12":
        root = bones["WPN_root"]
        q_rel = make_from_xz(u.Vector(0.0, 0.9980492592, -0.0624317825), u.Vector(0.0, 0.0624317825, 0.9980492592))
        rel = u.Transform(
            location=u.Vector(-0.0005591564, 0.2806221929, 0.0070725177),
            rotation=q_rel.rotator(),
            scale=u.Vector(0.01, 0.01, 0.01),
        )
        mount_comp = u.MathLibrary.compose_transforms(rel, root)
    else:
        raise ValueError(weapon_key)

    aff = build_inv_affine(mount_comp)
    bone_dump = {}
    for bn, t in bones.items():
        loc_mm = apply_affine_to_mm([(float(t.translation.x), float(t.translation.y), float(t.translation.z))], aff)[0]
        bone_dump[bn] = {
            "comp_loc_cm": [round(float(t.translation.x), 4), round(float(t.translation.y), 4), round(float(t.translation.z), 4)],
            "comp_scale":  [round(float(t.scale3d.x), 4), round(float(t.scale3d.y), 4), round(float(t.scale3d.z), 4)],
            "in_muzzle_ue_mm": [round(loc_mm[0], 3), round(loc_mm[1], 3), round(loc_mm[2], 3)],
        }
    ACTOR_SUB.destroy_actor(act)
    return mount_comp, aff, bone_dump

def analyze_host_slices(pts_ue_mm, tris, mids, slot_names):
    per_slot_verts = {}
    per_slot_tris = {}
    for (a, b, c), sid in zip(tris, mids):
        per_slot_tris[sid] = per_slot_tris.get(sid, 0) + 1
        s = per_slot_verts.setdefault(sid, set())
        s.add(a); s.add(b); s.add(c)

    slots_info = {}
    for sid, sname in enumerate(slot_names):
        if sid not in per_slot_verts:
            continue
        pts = [pts_ue_mm[vi] for vi in per_slot_verts[sid]]
        mn, mx = bbox_of(pts)
        near = [p for p in pts if p[0] > -80.0]
        rec = {"tris": per_slot_tris[sid], "all_min_mm": mn, "all_max_mm": mx}
        if near:
            nmn, nmx = bbox_of(near)
            rec["near_x_gt_neg80_min_mm"] = nmn
            rec["near_x_gt_neg80_max_mm"] = nmx
        slots_info[f"{sid}:{sname}"] = rec

    slices = []
    for x0 in range(-55, 25, 5):
        band = [p for p in pts_ue_mm if x0 <= p[0] < x0 + 5.0]
        if band:
            bmn, bmx = bbox_of(band)
            slices.append({
                "x_band_mm": [x0, x0 + 5],
                "count": len(band),
                "y_range_mm": [bmn[1], bmx[1]],
                "z_range_mm": [bmn[2], bmx[2]],
            })
    return slots_info, slices

def main():
    backup = do_backup()
    truth = {"backup_count": len(backup), "muzzles": {}, "hosts": {}, "orphan_check": {}}

    # 1. Export all 6 existing muzzle StaticMeshes
    for key, wpn, pid, pkg in MUZZLE_SPECS:
        sm = EAL.load_asset(pkg)
        assert sm is not None, f"Missing {pkg}"
        dm = u.DynamicMesh()
        AU.copy_mesh_from_static_mesh_v2(
            sm, dm,
            u.GeometryScriptCopyMeshFromAssetOptions(),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA, lod_index=0),
        )
        pts_cm, tris, mids = extract_dm_lists(dm)
        pts_ue_mm = [(x * 10.0, y * 10.0, z * 10.0) for x, y, z in pts_cm]
        slot_names = [str(m.material_slot_name) for m in sm.static_materials]
        write_truth_bin(TRUTH_DIR / f"old_{key}.bin", pts_ue_mm, tris, mids, slot_names)
        mn, mx = bbox_of(pts_ue_mm)
        sockets = []
        for sname in ("MountRear", "MountFace", "Muzzle", "AimGuide"):
            s = sm.find_socket(u.Name(sname))
            if s:
                sockets.append({
                    "name": sname,
                    "loc_cm": [round(float(s.relative_location.x), 5), round(float(s.relative_location.y), 5), round(float(s.relative_location.z), 5)],
                    "rot_deg": [round(float(s.relative_rotation.pitch), 3), round(float(s.relative_rotation.yaw), 3), round(float(s.relative_rotation.roll), 3)],
                })
        truth["muzzles"][key] = {
            "weapon": wpn, "part_id": pid, "pkg": pkg,
            "verts": len(pts_ue_mm), "tris": len(tris),
            "min_ue_mm": mn, "max_ue_mm": mx,
            "sockets": sockets,
        }
        u.log(f"OLD_MUZZLE_OK {key} tris={len(tris)} ue_mm={mn}..{mx}")

    # 2. Export all 3 host pistol SkeletalMeshes in exact C++ muzzle local frame
    for wpn, sk_pkg in HOST_SPECS.items():
        sk = EAL.load_asset(sk_pkg)
        assert sk is not None, f"Missing SK {sk_pkg}"
        mount_comp, aff, bone_dump = compute_mount_xf_in_host(wpn, sk)
        dm = u.DynamicMesh()
        AU.copy_mesh_from_skeletal_mesh(
            sk, dm,
            u.GeometryScriptCopyMeshFromAssetOptions(),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA, lod_index=0),
        )
        pts_cm, tris, mids = extract_dm_lists(dm)
        slot_names = [str(m.material_slot_name) for m in sk.materials]
        arm_ids = {sid for sid, sn in enumerate(slot_names) if any(k in sn.lower() for k in ("manny", "skin", "bareskin"))}

        # Filter out arm triangles and compact vertex indices
        remap = {}
        pts_gun_cm = []
        tris_gun = []
        mids_gun = []
        for (a, b, c), sid in zip(tris, mids):
            if sid in arm_ids:
                continue
            na = remap.get(a)
            if na is None:
                na = len(pts_gun_cm); remap[a] = na; pts_gun_cm.append(pts_cm[a])
            nb = remap.get(b)
            if nb is None:
                nb = len(pts_gun_cm); remap[b] = nb; pts_gun_cm.append(pts_cm[b])
            nc = remap.get(c)
            if nc is None:
                nc = len(pts_gun_cm); remap[c] = nc; pts_gun_cm.append(pts_cm[c])
            tris_gun.append((na, nb, nc))
            mids_gun.append(sid)

        pts_ue_mm = apply_affine_to_mm(pts_gun_cm, aff)
        write_truth_bin(TRUTH_DIR / f"host_{wpn}.bin", pts_ue_mm, tris_gun, mids_gun, slot_names)
        slots_info, slices = analyze_host_slices(pts_ue_mm, tris_gun, mids_gun, slot_names)
        truth["hosts"][wpn] = {
            "pkg": sk_pkg,
            "mount_comp_loc_cm": [round(float(mount_comp.translation.x), 5), round(float(mount_comp.translation.y), 5), round(float(mount_comp.translation.z), 5)],
            "mount_comp_rot_deg": [round(float(mount_comp.rotation.rotator().pitch), 4), round(float(mount_comp.rotation.rotator().yaw), 4), round(float(mount_comp.rotation.rotator().roll), 4)],
            "mount_comp_scale": [round(float(mount_comp.scale3d.x), 5), round(float(mount_comp.scale3d.y), 5), round(float(mount_comp.scale3d.z), 5)],
            "bones": bone_dump,
            "slots_in_muzzle_ue_mm": slots_info,
            "x_slices_ue_mm": slices,
        }
        u.log(f"HOST_TRUTH_OK {wpn} gun_tris={len(tris_gun)} slots={len(slots_info)}")

    # 3. Check orphan /Game/Weapons/RSH12/HeavySuppressor20261004/ references
    orphan_dir = "/Game/Weapons/RSH12/HeavySuppressor20261004"
    orphan_assets = list(EAL.list_assets(orphan_dir, recursive=True))
    ext_refs = {}
    for a in orphan_assets:
        pkg_clean = a.split(".")[0]
        refs = [str(r) for r in EAL.find_package_referencers_for_asset(pkg_clean, False) if not str(r).startswith(orphan_dir)]
        if refs:
            ext_refs[pkg_clean] = refs
    truth["orphan_check"] = {
        "dir": orphan_dir,
        "asset_count": len(orphan_assets),
        "external_referencers": ext_refs,
    }

    (TRUTH_DIR / "truth_metrics.json").write_text(json.dumps(truth, indent=2, ensure_ascii=False), encoding="utf-8")
    (WORK_DIR / "truth_metrics.json").write_text(json.dumps(truth, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("STEP0_TRUTH_AND_BACKUP_DONE")


if __name__ == "__main__":
    main()
