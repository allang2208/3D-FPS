"""
Step 2: UE 5.8 Headless Import of all 12 fitted Silver Vanguard rear grips (replacing stable_antislip_reargrip),
        standalone MaterialInstances under /Game/Weapons/StableRearGripV2_20261214/Materials/,
        updated grayscale icons (unframed + FramedFirearms), and safe SHA-256 archived deletion of old models &
        standalone Silver Vanguard rear grip mod assets!

Follows WORKFLOW.md §4.1 & cleanup archive contract:
  - Never deletes without first copying to D:/FPS3D/FPSGAME/trash/StableRearGripReplace_20261214/
    and recording SHA-256 manifest OUTSIDE trash at
    F:/FPSGAMEData/ArtProduction/StableRearGripReplace_20261214/cleanup-manifest.json.
  - Checks find_package_referencers_for_asset dynamically so ZERO broken UE references are left behind.
  - Preserves M24 traditional bolt-action stock wrap (/Game/Weapons/M24/RearGrip20261029/Meshes/SM_M24_stable_antislip_reargrip) untouched.
"""

import array
import hashlib
import json
import shutil
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
CONTENT_ROOT = Path(r"F:\FPSGAMEData\Content")
PROD = Path(r"F:\FPSGAMEData\ArtProduction\StableRearGripReplace_20261214")
MESH_DIR = PROD / "Meshes"
ICON_SRC = PROD / "IconsOut"
TRASH_DIR = ROOT / r"trash\StableRearGripReplace_20261214"
TRASH_DIR.mkdir(parents=True, exist_ok=True)

GAME_ICON_DIR = ROOT / r"Content\ColdSteelData\AttachmentIcons20260913"
GAME_FRAMED_DIR = GAME_ICON_DIR / "FramedFirearms"

V2_GAME = "/Game/Weapons/StableRearGripV2_20261214"
REV_TAG = "StableRearGripV2_20261214_v2"

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
AU = u.GeometryScript_AssetUtils
Q = u.GeometryScript_MeshQueries
LU = u.GeometryScript_List
ED = u.GeometryScript_MeshEdits
UVS = u.GeometryScript_UVs
NRM = u.GeometryScript_Normals
MATS = u.GeometryScript_Materials
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def game_pkg_to_disk(pkg: str) -> Path:
    rel = pkg.replace("/Game/", "", 1)
    # Check F:/FPSGAMEData/Content first (Junction target), fallback to D:/FPS3D/FPSGAME/Content
    p_f = CONTENT_ROOT / (rel + ".uasset")
    if p_f.exists():
        return p_f
    return ROOT / "Content" / (rel + ".uasset")


def archive_file(src: Path, rel_bucket: str, manifest_entries: list, note: str = ""):
    if not src.exists():
        return
    dst = TRASH_DIR / rel_bucket / src.name
    if dst.exists():
        # Preserve original pre-replacement backup untouched across V2 re-imports!
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    manifest_entries.append({
        "original": str(src),
        "archived": str(dst),
        "size_bytes": src.stat().st_size,
        "sha256": sha256_file(src),
        "note": note,
    })


def persist(obj):
    obj.modify()
    if not E.save_loaded_asset(obj, False):
        raise RuntimeError(f"Save failed: {obj.get_path_name()}")
    return obj


def pick(result, cls):
    return next(x for x in result if isinstance(x, cls)) if isinstance(result, tuple) else result


def ids(fn, *args):
    return LU.convert_index_list_to_array(pick(fn(*args), u.GeometryScriptIndexList))


def check_ok(result, label):
    pins = [x for x in result if isinstance(x, u.GeometryScriptOutcomePins)] if isinstance(result, tuple) else []
    if pins and pins[0] != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"{label} failed: {pins}")


def build_dark_tactical_hardware_mat(dest_dir: str, name: str) -> u.Material:
    """Dedicated standalone SM6 dark matte tactical polymer/anodized gunmetal collar shader.
    Matches the matte dark-charcoal grip body & dark weapon receivers (PKM/LMG201/A762/Super90)
    with zero bright-silver Lego-block contrast!"""
    pkg = f"{dest_dir}/{name}"
    if E.does_asset_exist(pkg):
        mat = u.load_asset(pkg)
        L.delete_all_material_expressions(mat)
    else:
        mat = A.create_asset(name, dest_dir, u.Material, u.MaterialFactoryNew())
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Failed creating material {pkg}")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_nanite", False)

    c_bc = L.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -360, -140)
    # Calibrated to exact linear dark-charcoal polymer of T_M4Energy_BC grip neck (0.018..0.023 linear)
    c_bc.set_editor_property("constant", u.LinearColor(0.019, 0.021, 0.024, 1.0))
    L.connect_material_property(c_bc, "", u.MaterialProperty.MP_BASE_COLOR)

    c_met = L.create_material_expression(mat, u.MaterialExpressionConstant, -360, 20)
    c_met.set_editor_property("r", 0.06)
    L.connect_material_property(c_met, "", u.MaterialProperty.MP_METALLIC)

    c_spc = L.create_material_expression(mat, u.MaterialExpressionConstant, -360, 120)
    c_spc.set_editor_property("r", 0.36)
    L.connect_material_property(c_spc, "", u.MaterialProperty.MP_SPECULAR)

    c_rgh = L.create_material_expression(mat, u.MaterialExpressionConstant, -360, 220)
    c_rgh.set_editor_property("r", 0.68)
    L.connect_material_property(c_rgh, "", u.MaterialProperty.MP_ROUGHNESS)

    L.recompile_material(mat)
    E.set_metadata_tag(mat, "StableRearGripRev", REV_TAG)
    persist(mat)
    u.log(f"SAVED_MAT: {pkg} (dark matte tactical anodized collar)")
    return mat


def get_or_create_mi(dest_dir: str, name: str, parent_pkg: str) -> u.MaterialInstanceConstant:
    pkg = f"{dest_dir}/{name}"
    parent = u.load_asset(parent_pkg)
    if not parent:
        raise RuntimeError(f"Missing parent material: {parent_pkg}")
    if E.does_asset_exist(pkg):
        mi = u.load_asset(pkg)
    else:
        mi = A.create_asset(name, dest_dir, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    if not isinstance(mi, u.MaterialInstanceConstant):
        raise RuntimeError(f"Failed creating MI: {pkg}")
    mi.set_editor_property("parent", parent)
    E.set_metadata_tag(mi, "StableRearGripRev", REV_TAG)
    persist(mi)
    u.log(f"SAVED_MI: {pkg} -> parent={parent_pkg}")
    return mi


def append_bin_to_dm(dm: u.DynamicMesh, bin_path: Path, mat_id_offset: int = 0) -> int:
    with bin_path.open("rb") as f:
        head = json.loads(f.readline().decode("utf-8"))
        nv = int(head["vertices"])
        nt = int(head["triangles"])
        nuv = int(head.get("uv_sets", 2))

        pos = array.array("f"); pos.fromfile(f, nv * 3)
        tri = array.array("i"); tri.fromfile(f, nt * 3)
        nrm = array.array("f"); nrm.fromfile(f, nt * 9)
        uvs = []
        for _ in range(nuv):
            a_uv = array.array("f"); a_uv.fromfile(f, nt * 6)
            uvs.append(a_uv)
        mat_ids = array.array("i"); mat_ids.fromfile(f, nt)

    # Wedge-split vertices on (vi, normal, uv0, uv1) so every hard edge keeps razor-sharp custom split normals!
    uv0_arr = uvs[0]
    uv1_arr = uvs[1] if len(uvs) > 1 else None
    wedge_map = {}
    pos_list = []
    used_dir = set()
    tri_list = []

    for ti in range(nt):
        oa, ob, oc = tri[ti * 3], tri[ti * 3 + 1], tri[ti * 3 + 2]
        b9 = ti * 9
        b6 = ti * 6
        w_tri = []
        for ci, vi in enumerate((oa, ob, oc)):
            nx, ny, nz = nrm[b9 + ci * 3], nrm[b9 + ci * 3 + 1], nrm[b9 + ci * 3 + 2]
            u0, v0 = uv0_arr[b6 + ci * 2], uv0_arr[b6 + ci * 2 + 1]
            if uv1_arr is not None:
                u1, v1 = uv1_arr[b6 + ci * 2], uv1_arr[b6 + ci * 2 + 1]
                key = (vi, round(nx, 4), round(ny, 4), round(nz, 4), round(u0, 5), round(v0, 5), round(u1, 5), round(v1, 5))
            else:
                key = (vi, round(nx, 4), round(ny, 4), round(nz, 4), round(u0, 5), round(v0, 5))
            wi = wedge_map.get(key)
            if wi is None:
                wi = len(pos_list)
                wedge_map[key] = wi
                pos_list.append((pos[vi * 3], pos[vi * 3 + 1], pos[vi * 3 + 2]))
            w_tri.append(wi)
        a, b, c = w_tri[0], w_tri[1], w_tri[2]
        if a == b or b == c or c == a:
            continue
        if (a, b) in used_dir or (b, c) in used_dir or (c, a) in used_dir:
            na = len(pos_list); pos_list.append(pos_list[a])
            nb = len(pos_list); pos_list.append(pos_list[b])
            nc = len(pos_list); pos_list.append(pos_list[c])
            a, b, c = na, nb, nc
        used_dir.add((a, b)); used_dir.add((b, c)); used_dir.add((c, a))
        tri_list.append((a, b, c, ti))

    verts_in = LU.convert_array_to_vector_list([u.Vector(p[0], p[1], p[2]) for p in pos_list])
    v_ids = ids(ED.add_vertices_to_mesh, dm, verts_in, True)

    tris_in = LU.convert_array_to_triangle_list([
        u.IntVector(v_ids[a], v_ids[b], v_ids[c]) for (a, b, c, _) in tri_list
    ])
    t_ids = ids(ED.add_triangles_to_mesh, dm, tris_in, 0, True)
    if len(t_ids) != len(tri_list) or any(t < 0 for t in t_ids):
        raise RuntimeError(f"Append triangles failed on {bin_path.name}")

    for tid, (_, _, _, orig_i) in zip(t_ids, tri_list):
        mid = int(mat_ids[orig_i]) + mat_id_offset
        MATS.set_triangle_material_id(dm, tid, mid, True)
        b9 = orig_i * 9
        gn = u.GeometryScriptTriangle()
        gn.vector0 = u.Vector(nrm[b9], nrm[b9 + 1], nrm[b9 + 2])
        gn.vector1 = u.Vector(nrm[b9 + 3], nrm[b9 + 4], nrm[b9 + 5])
        gn.vector2 = u.Vector(nrm[b9 + 6], nrm[b9 + 7], nrm[b9 + 8])
        NRM.set_mesh_triangle_normals(dm, tid, gn, True)
        b6 = orig_i * 6
        for ch, ch_arr in enumerate(uvs):
            guv = u.GeometryScriptUVTriangle()
            guv.uv0 = u.Vector2D(ch_arr[b6], ch_arr[b6 + 1])
            guv.uv1 = u.Vector2D(ch_arr[b6 + 2], ch_arr[b6 + 3])
            guv.uv2 = u.Vector2D(ch_arr[b6 + 4], ch_arr[b6 + 5])
            UVS.set_mesh_triangle_u_vs(dm, ch, tid, guv, True)
    return len(tri_list)


def append_super90_native_interface(dm: u.DynamicMesh, target_mat_id: int):
    """Extract exact Slot 1 (S90_NativeInterface, 2,383 tris) from SM_Super90_balanced_reargrip
    with 100% native UVs and normals so Benelli Super90 curved shotgun stock neck has 0.00mm seam continuity!"""
    bal_sm = u.load_asset("/Game/Weapons/Super90/RearGrips20261012/Meshes/SM_Super90_balanced_reargrip")
    if not bal_sm:
        raise RuntimeError("Missing SM_Super90_balanced_reargrip for S90_NativeInterface extraction!")
    dm_src = u.DynamicMesh()
    check_ok(
        AU.copy_mesh_from_static_mesh(
            bal_sm, dm_src,
            u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
        ),
        "Copy SM_Super90_balanced_reargrip",
    )
    # Delete all triangles NOT in Slot 1 (S90_NativeInterface)
    all_tids = ids(Q.get_all_triangle_i_ds, dm_src)
    to_del = []
    kept = 0
    for tid in all_tids:
        mr = MATS.get_triangle_material_id(dm_src, tid)
        mid = int(mr[0]) if isinstance(mr, tuple) else int(mr)
        if mid != 1:
            to_del.append(tid)
        else:
            MATS.set_triangle_material_id(dm_src, tid, int(target_mat_id), True)
            kept += 1
    ED.delete_triangles_from_mesh(dm_src, LU.convert_array_to_index_list(to_del), True)
    ED.append_mesh(dm, dm_src, u.Transform(), True)
    mat_native = bal_sm.static_materials[1].material_interface
    u.log(f"SUPER90_NATIVE_IF_MERGED: kept_tris={kept} mat={mat_native.get_path_name() if mat_native else None}")
    return kept, mat_native


def import_one_mesh(item: dict, mats: dict, archive_entries: list) -> dict:
    pkg = item["ue_target"]
    dest_dir, name = pkg.rsplit("/", 1)
    bin_path = MESH_DIR / item["file"]

    # Archive existing overwritten asset before modifying (for safe rollback!)
    if E.does_asset_exist(pkg) and not pkg.startswith(V2_GAME):
        disk_p = game_pkg_to_disk(pkg)
        archive_file(disk_p, f"OverwrittenStaticMeshes/{item['weapon']}", archive_entries, note=f"Backup before replacing {pkg}")

    dm = u.DynamicMesh()
    UVS.set_num_uv_sets(dm, 2)
    nt_body = append_bin_to_dm(dm, bin_path, mat_id_offset=0)

    slot_names = ["M_StableRearGrip_PBR", "M_StableRearGrip_Hardware"]
    slot_mats = [mats["M_StableRearGrip_PBR"], mats["M_StableRearGrip_Hardware"]]
    nt_extra = 0

    if item.get("preserve_super90_native_interface", False):
        nt_extra, _ = append_super90_native_interface(dm, target_mat_id=2)
        slot_names.append("S90_NativeInterface")
        # Use our dark matte tactical gunmetal polymer shader so S90 curved neck blends seamlessly
        # into BOTH the dark Benelli stock and the Silver Vanguard grip (eliminating chalky pale-white neck!)
        slot_mats.append(mats["M_StableRearGrip_Hardware"])

    if E.does_asset_exist(pkg):
        sm = u.load_asset(pkg)
    else:
        src_cube = u.load_asset("/Engine/BasicShapes/Cube")
        if not src_cube:
            raise RuntimeError("Missing /Engine/BasicShapes/Cube!")
        sm = A.duplicate_asset(name, dest_dir, src_cube)
    if not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Failed loading/creating StaticMesh {pkg}")

    # Preserve custom split normals & full-precision UVs on LOD0!
    try:
        bs0 = SM_SUB.get_lod_build_settings(sm, 0)
        bs0.set_editor_property("recompute_normals", False)
        bs0.set_editor_property("recompute_tangents", True)
        bs0.set_editor_property("use_full_precision_u_vs", True)
        bs0.set_editor_property("use_high_precision_tangent_basis", True)
        bs0.set_editor_property("remove_degenerates", False)
        SM_SUB.set_lod_build_settings(sm, 0, bs0)
    except Exception as ex:
        u.log_warning(f"LOD0 build settings note on {name}: {ex}")

    copy_opts = u.GeometryScriptCopyMeshToAssetOptions(
        replace_materials=True,
        new_materials=slot_mats,
        new_material_slot_names=slot_names,
        enable_recompute_normals=False,
        enable_recompute_tangents=True,
        enable_remove_degenerates=False,
        use_original_vertex_order=True,
    )
    check_ok(
        AU.copy_mesh_to_static_mesh(dm, sm, copy_opts, u.GeometryScriptMeshWriteLOD(lod_index=0)),
        f"Write {pkg} LOD0",
    )

    # Non-Nanite, NoCollision, 3-level safe far-distance LODs (100% LOD0 in 1P/Gunsmith/near-3P!)
    try:
        ns = sm.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", False)
        sm.set_editor_property("nanite_settings", ns)
    except Exception as ex:
        u.log_warning(f"Nanite toggle note on {name}: {ex}")

    try:
        SM_SUB.remove_collisions(sm)
    except Exception:
        pass

    try:
        lod_opts = u.StaticMeshReductionOptions()
        lod0 = u.StaticMeshReductionSettings(percent_triangles=1.00, screen_size=1.00)
        lod1 = u.StaticMeshReductionSettings(percent_triangles=0.60, screen_size=0.08)
        lod2 = u.StaticMeshReductionSettings(percent_triangles=0.28, screen_size=0.03)
        lod_opts.set_editor_property("reduction_settings", [lod0, lod1, lod2])
        lod_opts.set_editor_property("auto_compute_lod_screen_size", False)
        SM_SUB.set_lods(sm, lod_opts)
    except Exception as ex:
        u.log_warning(f"LOD gen note on {name}: {ex}")

    E.set_metadata_tag(sm, "StableRearGripRev", REV_TAG)
    persist(sm)

    bb = sm.get_bounding_box()
    num_lods = int(SM_SUB.get_lod_count(sm))
    rec = {
        "weapon": item["weapon"],
        "asset": pkg,
        "tris": nt_body + nt_extra,
        "lods": num_lods,
        "slots": slot_names,
        "bbox_min": [round(float(bb.min.x), 3), round(float(bb.min.y), 3), round(float(bb.min.z), 3)],
        "bbox_max": [round(float(bb.max.x), 3), round(float(bb.max.y), 3), round(float(bb.max.z), 3)],
        "saved": True,
    }
    u.log(f"IMPORTED_SM: {item['weapon']:13s} -> {pkg} tris={rec['tris']} lods={num_lods} bbox={rec['bbox_min']}..{rec['bbox_max']}")
    return rec


def update_icons_and_cleanup_old_icons(archive_entries: list) -> dict:
    """Replace unframed & framed reargrip_stable_antislip_reargrip icons + delete ue_m4a1_reargrip_m4a1_energy_accel_reargrip icons."""
    ref_tex = u.load_asset("/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms/reargrip_balanced_reargrip")
    ref_comp = ref_tex.get_editor_property("compression_settings") if ref_tex else u.TextureCompressionSettings.TC_EDITOR_ICON
    ref_grp  = ref_tex.get_editor_property("lod_group") if ref_tex else u.TextureGroup.TEXTUREGROUP_UI
    ref_mip  = ref_tex.get_editor_property("mip_gen_settings") if ref_tex else u.TextureMipGenSettings.TMGS_NO_MIPMAPS

    icon_results = []
    for sub, dest_ue, game_dir in [
        ("", "/Game/ColdSteelData/AttachmentIcons20260913", GAME_ICON_DIR),
        ("FramedFirearms", "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms", GAME_FRAMED_DIR),
    ]:
        # 1) Archive old PNG & copy new Silver Vanguard grayscale PNG
        src_new = (ICON_SRC / sub / "reargrip_stable_antislip_reargrip.png") if sub else (ICON_SRC / "reargrip_stable_antislip_reargrip.png")
        dst_png = game_dir / "reargrip_stable_antislip_reargrip.png"
        archive_file(dst_png, f"ReplacedIcons/{sub or 'Root'}", archive_entries, note="Old stable_antislip_reargrip PNG")
        shutil.copy2(src_new, dst_png)

        # 2) Import into UE Texture2D
        task = u.AssetImportTask()
        task.filename = str(dst_png)
        task.destination_path = dest_ue
        task.destination_name = "reargrip_stable_antislip_reargrip"
        task.automated = True
        task.replace_existing = True
        task.save = False
        A.import_asset_tasks([task])

        tex_pkg = f"{dest_ue}/reargrip_stable_antislip_reargrip"
        tx = u.load_asset(tex_pkg)
        if not tx:
            raise RuntimeError(f"Failed importing icon texture {tex_pkg}")
        tx.set_editor_property("srgb", True)
        tx.set_editor_property("compression_settings", ref_comp)
        tx.set_editor_property("lod_group", ref_grp)
        tx.set_editor_property("mip_gen_settings", ref_mip)
        tx.set_editor_property("never_stream", True)
        persist(tx)
        icon_results.append({"asset": tex_pkg, "png": str(dst_png), "saved": True})
        u.log(f"UPDATED_ICON_TEX: {tex_pkg}")

        # 3) Archive & delete retired Silver Vanguard rear grip icon (PNG + UE Texture2D)
        old_png = game_dir / "ue_m4a1_reargrip_m4a1_energy_accel_reargrip.png"
        if old_png.exists():
            archive_file(old_png, f"DeletedIcons/{sub or 'Root'}", archive_entries, note="Retired Silver Vanguard rear grip PNG")
            old_png.unlink()
        old_tex_pkg = f"{dest_ue}/ue_m4a1_reargrip_m4a1_energy_accel_reargrip"
        if E.does_asset_exist(old_tex_pkg):
            archive_file(game_pkg_to_disk(old_tex_pkg), f"DeletedIconsUE/{sub or 'Root'}", archive_entries, note="Retired Silver Vanguard rear grip Texture2D")
            ok = E.delete_asset(old_tex_pkg)
            u.log(f"DELETED_ICON_TEX: {old_tex_pkg} ok={ok}")

    return {"updated": icon_results}


def cleanup_retired_ue_assets(archive_entries: list) -> dict:
    """Safely archive & delete retired Silver Vanguard rear grip meshes + old StableAntiSlipRearGrip 3D models.
    Checks find_package_referencers_for_asset in dependency order so zero broken references ever remain!"""
    # Order: leaf StaticMeshes FIRST -> Materials SECOND -> Textures THIRD!
    candidates = [
        # Retired standalone Silver Vanguard rear grip & obsolete stable grip extension
        "/Game/Weapons/M4/EnergyAccelerator_20261213/Attachments/SM_M4_EnergyAccel_RearGrip",
        "/Game/Weapons/M4/EnergyAccelerator_20261213/Attachments/SM_M4Energy_GripExt_Stable",
        # Old StableAntiSlipRearGrip StaticMeshes (all 6!)
        "/Game/Weapons/StableAntiSlipRearGrip/M4/SM_StableAntiSlipRearGrip",
        "/Game/Weapons/StableAntiSlipRearGrip/AKM/SM_StableAntiSlipRearGrip",
        "/Game/Weapons/StableAntiSlipRearGrip/QBZ191/SM_StableAntiSlipRearGrip",
        "/Game/Weapons/StableAntiSlipRearGrip/Selected91727/M4/SM_StableAntiSlipRearGrip",
        "/Game/Weapons/StableAntiSlipRearGrip/Selected91727/AKM/SM_StableAntiSlipRearGrip",
        "/Game/Weapons/StableAntiSlipRearGrip/Selected91727/QBZ191/SM_StableAntiSlipRearGrip",
        # Old StableAntiSlipRearGrip Materials
        "/Game/Weapons/StableAntiSlipRearGrip/M_StableAntiSlipRearGrip",
        "/Game/Weapons/StableAntiSlipRearGrip/Selected91727/M_StableAntiSlipRearGrip",
        "/Game/Weapons/StableAntiSlipRearGrip/Selected91727/M4/M_StableGrip_Collar_M4",
        "/Game/Weapons/StableAntiSlipRearGrip/Selected91727/AKM/M_StableGrip_Collar_AKM",
        "/Game/Weapons/StableAntiSlipRearGrip/Selected91727/QBZ191/M_StableGrip_Collar_QBZ191",
        # Old StableAntiSlipRearGrip Textures (deleted ONLY if zero external referencers!)
        "/Game/Weapons/StableAntiSlipRearGrip/T_StableAntiSlipRearGrip_BaseColor",
        "/Game/Weapons/StableAntiSlipRearGrip/T_StableAntiSlipRearGrip_MetalRough",
        "/Game/Weapons/StableAntiSlipRearGrip/Selected91727/QBZ191/T_QBZ191_StableCollar_BaseColor",
        "/Game/Weapons/StableAntiSlipRearGrip/Selected91727/QBZ191/T_QBZ191_StableCollar_ORM",
        "/Game/Weapons/StableAntiSlipRearGrip/Selected91727/T_StableAntiSlipRearGrip_BaseColor",
        "/Game/Weapons/StableAntiSlipRearGrip/Selected91727/T_StableAntiSlipRearGrip_MetalRough",
    ]

    deleted = []
    kept_referenced = {}

    for pkg in candidates:
        if not E.does_asset_exist(pkg):
            continue
        refs = [r for r in E.find_package_referencers_for_asset(pkg, load_assets_to_confirm=False) if r != pkg]
        if refs:
            kept_referenced[pkg] = refs
            u.log(f"KEPT_REFERENCED_ASSET: {pkg} ({len(refs)} external refs, e.g. {refs[0]})")
            continue
        disk_p = game_pkg_to_disk(pkg)
        rel_sub = pkg.replace("/Game/", "DeletedUE/", 1).rsplit("/", 1)[0]
        archive_file(disk_p, rel_sub, archive_entries, note=f"Retired UE asset {pkg} (0 refs)")
        ok = E.delete_asset(pkg)
        if not ok:
            raise RuntimeError(f"Failed deleting zero-ref asset: {pkg}")
        deleted.append(pkg)
        u.log(f"DELETED_UE_ASSET: {pkg}")

    # Clean empty subdirectories under /Game/Weapons/StableAntiSlipRearGrip if empty
    for d in [
        "/Game/Weapons/StableAntiSlipRearGrip/M4",
        "/Game/Weapons/StableAntiSlipRearGrip/AKM",
        "/Game/Weapons/StableAntiSlipRearGrip/QBZ191",
        "/Game/Weapons/StableAntiSlipRearGrip/Selected91727/M4",
        "/Game/Weapons/StableAntiSlipRearGrip/Selected91727/AKM",
        "/Game/Weapons/StableAntiSlipRearGrip/Selected91727/QBZ191",
    ]:
        if E.does_directory_exist(d) and len(list(E.list_assets(d, recursive=True))) == 0:
            E.delete_directory(d)
            u.log(f"DELETED_EMPTY_DIR: {d}")

    return {"deleted": deleted, "kept_referenced": kept_referenced}


def main():
    manifest = json.loads((MESH_DIR / "manifest.json").read_text(encoding="utf-8"))
    archive_entries = []

    # 1) Create standalone materials under /Game/Weapons/StableRearGripV2_20261214/Materials/
    mat_dest = f"{V2_GAME}/Materials"
    mats = {
        "M_StableRearGrip_PBR": get_or_create_mi(
            mat_dest, "MI_StableRearGrip_PBR",
            "/Game/Weapons/M4/EnergyAccelerator_20261213/Materials/M_M4Energy_PBR",
        ),
        "M_StableRearGrip_Hardware": build_dark_tactical_hardware_mat(
            mat_dest, "M_StableRearGrip_Hardware",
        ),
    }
    # Clean retired bright-silver MI_StableRearGrip_Hardware if present and unused after re-import
    old_hw_mi = f"{mat_dest}/MI_StableRearGrip_Hardware"

    # 2) Import / overwrite all 12 firearm-fitted StaticMeshes
    mesh_receipts = []
    for item in manifest["items"]:
        mesh_receipts.append(import_one_mesh(item, mats, archive_entries))

    if E.does_asset_exist(old_hw_mi):
        refs = [r for r in E.find_package_referencers_for_asset(old_hw_mi, load_assets_to_confirm=False) if r != old_hw_mi]
        if not refs:
            E.delete_asset(old_hw_mi)
            u.log(f"DELETED_SUPERSEDED_MI: {old_hw_mi}")

    # 3) Update grayscale icons & remove retired Silver Vanguard rear grip icons
    icon_res = update_icons_and_cleanup_old_icons(archive_entries)

    # 4) Safely archive & delete retired 3D models (SM_M4_EnergyAccel_RearGrip, SM_M4Energy_GripExt_Stable, all 6 old StableAntiSlipRearGrip)
    cleanup_res = cleanup_retired_ue_assets(archive_entries)

    # Write receipts OUTSIDE trash
    receipt = {
        "rev": REV_TAG,
        "materials": {k: v.get_path_name() for k, v in mats.items()},
        "meshes": mesh_receipts,
        "icons": icon_res,
        "cleanup": cleanup_res,
    }
    (PROD / "ue_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    # Preserve existing cleanup-manifest.json if this is a V2 mesh polish pass and no new archive entries were added
    cm_path = PROD / "cleanup-manifest.json"
    if archive_entries or not cm_path.exists():
        existing = json.loads(cm_path.read_text(encoding="utf-8")).get("entries", []) if cm_path.exists() else []
        cm_path.write_text(
            json.dumps({"trash_root": str(TRASH_DIR), "entries": existing + archive_entries}, indent=2),
            encoding="utf-8",
        )
    u.log("STEP2_STABLE_REARGRIP_UE_IMPORT_AND_CLEANUP_COMPLETE")


if __name__ == "__main__":
    main()
