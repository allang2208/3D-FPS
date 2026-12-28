r"""Step 0 — Ground-Truth Interface Measurement & Full SHA-256 Backup for SniperHeavySuppressor_20261227.

Runs under UE 5.8 -NullRHI Python (-run=pythonscript, pure stdlib):
1. Locks SHA-256 of ALL 14 untouched legacy assets under /Game/Weapons/SniperSuppressor20261019/
   and backs up existing icon files + gunsmith.json to F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/SniperHeavySuppressor_20261227/Before/.
2. Extracts exact local UE-mm geometry, bounds, cross-section radius profile, sockets, and material slots of:
   - Legacy /Game/Weapons/SniperSuppressor20261019/SM_SniperHeavySuppressor
   - Reference /Game/Weapons/SniperZhiming_20261223/Meshes/SM_ZM762S
3. Extracts BOTH host sniper rifles (SK_SVD_ModularStock & SK_SVCH_RealFoldingSights), excluding arm skin slots
   and FactoryMuzzle slots, transformed into the EXACT local millimeter space of MuzzleAttachment as mounted by
   M4MuzzleVisual.cpp (Forward=+Y_root, Up=SVCHWeaponAssets::SightUp, Scale=0.01 on WPN_root).
"""
import array, hashlib, json, math, shutil
from pathlib import Path
import unreal as u

ROOT       = Path(r"D:\FPS3D\FPSGAME")
PROD_ROOT  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SniperHeavySuppressor_20261227")
BEFORE_DIR = PROD_ROOT / "Before"
TRUTH_DIR  = PROD_ROOT / "RefTruth"
WORK_DIR   = ROOT / r"Work\SniperHeavySuppressor_20261227"
for d in (BEFORE_DIR, TRUTH_DIR, WORK_DIR):
    d.mkdir(parents=True, exist_ok=True)

EAL = u.EditorAssetLibrary
AU  = u.GeometryScript_AssetUtils
MQ  = u.GeometryScript_MeshQueries
MT  = u.GeometryScript_Materials
LU  = u.GeometryScript_List
ACTOR_SUB = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def do_backup_and_lock():
    legacy_dir = ROOT / r"Content\Weapons\SniperSuppressor20261019"
    locked = []
    for p in sorted(legacy_dir.rglob("*.uasset")):
        locked.append({
            "rel": str(p.relative_to(ROOT)),
            "bytes": p.stat().st_size,
            "sha256": sha256_file(p),
        })
    (BEFORE_DIR / "legacy_untouched_lock.json").write_text(
        json.dumps(locked, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    targets = [
        ("gunsmith_json", ROOT / r"Content\ColdSteelData\gunsmith.json"),
    ]
    icon_root = ROOT / r"Content\ColdSteelData\AttachmentIcons20260913"
    for sub in ("", "FramedFirearms"):
        d = (icon_root / sub) if sub else icon_root
        for ext in (".png", ".uasset"):
            f = d / f"muzzle_sniper_heavy_suppressor{ext}"
            if f.exists():
                targets.append((f"icon_{sub or 'raw'}{ext}", f))

    entries = []
    restore_lines = [
        "# Auto-generated SHA-256 restore script for SniperHeavySuppressor_20261227",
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
    restore_lines.append("Write-Host 'RESTORE_COMPLETE: SniperHeavySuppressor_20261227'")
    (BEFORE_DIR / "backup_manifest.json").write_text(
        json.dumps(entries, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (BEFORE_DIR / "restore_before.ps1").write_text("\n".join(restore_lines) + "\n", encoding="utf-8")
    u.log(f"BACKUP_OK backed_up={len(entries)} legacy_locked={len(locked)}")
    return entries, locked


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
    head = {"vertices": len(pts_ue_mm), "triangles": len(tris), "slot_names": slot_names or []}
    p_arr = array.array("f")
    for x, y, z in pts_ue_mm:
        p_arr.append(x); p_arr.append(y); p_arr.append(z)
    f_arr = array.array("i")
    for a, b, c in tris:
        f_arr.append(a); f_arr.append(b); f_arr.append(c)
    m_arr = array.array("i", mids)
    with path.open("wb") as fp:
        fp.write((json.dumps(head) + "\n").encode("utf-8"))
        p_arr.tofile(fp); f_arr.tofile(fp); m_arr.tofile(fp)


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


def probe_static_mesh(tag: str, pkg: str):
    sm = EAL.load_asset(pkg)
    assert sm is not None, f"Failed loading {pkg}"
    dm = u.DynamicMesh()
    AU.copy_mesh_from_static_mesh_v2(
        sm, dm,
        u.GeometryScriptCopyMeshFromAssetOptions(),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA, lod_index=0),
    )
    vecs_cm, tris, mids = extract_dm_lists(dm)
    pts_mm = [(x * 10.0, y * 10.0, z * 10.0) for x, y, z in vecs_cm]
    slots = [str(m.material_slot_name) for m in sm.static_materials]
    write_truth_bin(TRUTH_DIR / f"{tag}_ue_mm.bin", pts_mm, tris, mids, slots)

    slices = []
    if pts_mm:
        xmin = min(p[0] for p in pts_mm)
        xmax = max(p[0] for p in pts_mm)
        x = math.floor(xmin / 10.0) * 10.0
        while x < xmax:
            band = [math.hypot(p[1], p[2]) for p in pts_mm if x <= p[0] < x + 15.0]
            if band:
                slices.append({
                    "x_mm": [round(x, 1), round(x + 15.0, 1)],
                    "r_min_mm": round(min(band), 2),
                    "r_max_mm": round(max(band), 2),
                    "od_mm": round(max(band) * 2.0, 2),
                })
            x += 15.0

    sockets = {}
    for sk_name in ("Muzzle", "AimGuide", "MountFace", "MountRear"):
        sk = sm.find_socket(u.Name(sk_name))
        if sk:
            loc = sk.relative_location
            rot = sk.relative_rotation
            sockets[sk_name] = {
                "loc_cm": [round(float(loc.x), 4), round(float(loc.y), 4), round(float(loc.z), 4)],
                "rot_deg": [round(float(rot.pitch), 3), round(float(rot.yaw), 3), round(float(rot.roll), 3)],
            }
    bmin, bmax = bbox_of(pts_mm)
    info = {
        "pkg": pkg,
        "vertices": len(pts_mm),
        "triangles": len(tris),
        "slots": slots,
        "bbox_mm_min": bmin,
        "bbox_mm_max": bmax,
        "length_mm": round(bmax[0] - bmin[0], 3),
        "od_max_mm": round(max((math.hypot(p[1], p[2]) for p in pts_mm), default=0.0) * 2.0, 3),
        "sockets": sockets,
        "radial_slices": slices,
    }
    u.log(f"SM_PROBE [{tag}] tris={len(tris)} slots={slots} bbox_mm={bmin}..{bmax} od={info['od_max_mm']}mm sockets={sockets}")
    return info


def probe_host_rifle(tag: str, sk_pkg: str, seat_root: u.Vector, hide_substrings):
    sk = EAL.load_asset(sk_pkg)
    assert sk is not None, f"Failed loading {sk_pkg}"

    act = ACTOR_SUB.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
    comp = act.skeletal_mesh_component
    comp.set_skeletal_mesh_asset(sk)

    root = comp.get_socket_transform(u.Name("WPN_root"), u.RelativeTransformSpace.RTS_COMPONENT)
    sight_up = u.Vector(-0.087155794, -0.000001406, 0.996194694)
    q_rel = make_from_xz(u.Vector(0.0, 1.0, 0.0), sight_up)
    rel = u.Transform(location=seat_root, rotation=q_rel.rotator(), scale=u.Vector(0.01, 0.01, 0.01))
    mount_comp = u.MathLibrary.compose_transforms(rel, root)
    aff = build_inv_affine(mount_comp)

    p0 = mount_comp.transform_location(u.Vector(0, 0, 0))
    px = mount_comp.transform_location(u.Vector(10, 0, 0))
    py = mount_comp.transform_location(u.Vector(0, 10, 0))
    pz = mount_comp.transform_location(u.Vector(0, 0, 10))
    axis_check = {
        "origin_comp_cm": [round(float(p0.x), 4), round(float(p0.y), 4), round(float(p0.z), 4)],
        "plusX_10cm_delta": [round(float(px.x - p0.x), 4), round(float(px.y - p0.y), 4), round(float(px.z - p0.z), 4)],
        "plusY_10cm_delta": [round(float(py.x - p0.x), 4), round(float(py.y - p0.y), 4), round(float(py.z - p0.z), 4)],
        "plusZ_10cm_delta": [round(float(pz.x - p0.x), 4), round(float(pz.y - p0.y), 4), round(float(pz.z - p0.z), 4)],
        "wpn_root_scale": [round(float(root.scale3d.x), 4), round(float(root.scale3d.y), 4), round(float(root.scale3d.z), 4)],
    }
    ACTOR_SUB.destroy_actor(act)

    dm = u.DynamicMesh()
    AU.copy_mesh_from_skeletal_mesh(
        sk, dm,
        u.GeometryScriptCopyMeshFromAssetOptions(),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA, lod_index=0),
    )
    vecs_cm, tris, mids = extract_dm_lists(dm)
    slots = [str(m.material_slot_name) for m in sk.materials]
    pts_mm = apply_affine_to_mm(vecs_cm, aff)

    skip_mids = set()
    factory_muzzle_mids = set()
    for si, sname in enumerate(slots):
        sl = sname.lower()
        if any(k in sl for k in ("skin", "arm", "hand", "sleeve", "glove", "bareskin", "manny")):
            skip_mids.add(si)
        if any(k.lower() in sl for k in hide_substrings):
            factory_muzzle_mids.add(si)

    fm_vidx = set()
    kept_tris = []
    kept_mids = []
    visible_vidx = set()
    for (a, b, c), mi in zip(tris, mids):
        if mi in factory_muzzle_mids:
            fm_vidx.add(a); fm_vidx.add(b); fm_vidx.add(c)
            continue
        if mi in skip_mids:
            continue
        if max(pts_mm[a][0], pts_mm[b][0], pts_mm[c][0]) >= -380.0:
            kept_tris.append((a, b, c))
            kept_mids.append(mi)
            visible_vidx.add(a); visible_vidx.add(b); visible_vidx.add(c)

    old_to_new = {}
    exp_pts = []
    exp_tris = []
    for a, b, c in kept_tris:
        nt = []
        for vi in (a, b, c):
            ni = old_to_new.get(vi)
            if ni is None:
                ni = len(exp_pts)
                old_to_new[vi] = ni
                exp_pts.append(pts_mm[vi])
            nt.append(ni)
        exp_tris.append(tuple(nt))
    write_truth_bin(TRUTH_DIR / f"host_{tag}_front_ue_mm.bin", exp_pts, exp_tris, kept_mids, slots)

    vis_pts = [pts_mm[i] for i in visible_vidx]
    barrel_profile = []
    for x0 in range(-140, 20, 5):
        band = [p for p in vis_pts if x0 <= p[0] < x0 + 5.0]
        if not band:
            continue
        rads = [math.hypot(p[1], p[2]) for p in band]
        z_max = max(p[2] for p in band)
        z_min = min(p[2] for p in band)
        y_abs = max(abs(p[1]) for p in band)
        core = [r for r in rads if r < 18.0]
        barrel_profile.append({
            "x_mm": [x0, x0 + 5],
            "count": len(band),
            "r_max_mm": round(max(rads), 2),
            "core_od_mm": round(max(core) * 2.0, 2) if core else None,
            "y_max_abs_mm": round(y_abs, 2),
            "z_min_mm": round(z_min, 2),
            "z_max_mm": round(z_max, 2),
        })

    obstructions_r14 = [p[0] for p in vis_pts if p[0] <= 10.0 and math.hypot(p[1], p[2]) > 14.0]
    obstructions_r22 = [p[0] for p in vis_pts if p[0] <= 10.0 and math.hypot(p[1], p[2]) > 22.0]
    crown_max_x = max((p[0] for p in vis_pts), default=0.0)
    fm_pts = [pts_mm[i] for i in fm_vidx]

    info = {
        "sk_pkg": sk_pkg,
        "slots": slots,
        "factory_muzzle_slots": [slots[i] for i in sorted(factory_muzzle_mids)],
        "factory_muzzle_bbox_mm": bbox_of(fm_pts),
        "axis_check": axis_check,
        "bare_barrel_max_x_mm": round(crown_max_x, 3),
        "frontmost_r_gt_14mm_x_mm": round(max(obstructions_r14), 3) if obstructions_r14 else None,
        "frontmost_r_gt_22mm_x_mm": round(max(obstructions_r22), 3) if obstructions_r22 else None,
        "barrel_profile_mm": barrel_profile,
    }
    u.log(
        f"HOST_PROBE [{tag}] bare_max_x={info['bare_barrel_max_x_mm']}mm "
        f"frontmost_r>14={info['frontmost_r_gt_14mm_x_mm']}mm frontmost_r>22={info['frontmost_r_gt_22mm_x_mm']}mm "
        f"fm_bbox={info['factory_muzzle_bbox_mm']}"
    )
    return info


def main():
    do_backup_and_lock()
    out = {
        "legacy_shs": probe_static_mesh("legacy_shs", "/Game/Weapons/SniperSuppressor20261019/SM_SniperHeavySuppressor"),
        "ref_zm762s": probe_static_mesh("ref_zm762s", "/Game/Weapons/SniperZhiming_20261223/Meshes/SM_ZM762S"),
        "host_svd": probe_host_rifle(
            "svd",
            "/Game/Weapons/SVDDragunov20260922/StockAdapter20260923/SK_SVD_ModularStock",
            u.Vector(0.0000364133, 0.80120006, 0.0389192775),
            ("FactoryMuzzle",),
        ),
        "host_svch": probe_host_rifle(
            "svch",
            "/Game/Weapons/SVCH/Replacement20261018/RealSights20261019/SK_SVCH_RealFoldingSights",
            u.Vector(-0.008399698, 0.609842476, 0.061431048),
            ("SVCH_FactoryMuzzle",),
        ),
    }
    truth_json = TRUTH_DIR / "truth_metrics.json"
    truth_json.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    (WORK_DIR / "truth_metrics.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"STEP0_TRUTH_AND_BACKUP_DONE -> {truth_json}")


if __name__ == "__main__":
    main()
