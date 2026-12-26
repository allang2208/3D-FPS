r"""PHANTOM-SL Model R1 — UE 5.8 Headless Importer (-NullRHI) for ALL 12 Firearms, Shared 4K PBR & Refreshed Icons.

Safety & Engineering Contract:
  1. Disables Interchange FBX/Texture overrides (`Interchange.FeatureFlags.Import.* 0`).
  2. One-time SHA-256 archived backup of ALL 12 live overwritten StaticMeshes + old icons into
     `F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PhantomRearGripV2_20261224\Backup_BeforeUpgrade\`.
  3. HARD GUARD: NEVER modifies M24 traditional bolt-action wood wrap (`/Game/Weapons/M24/RearGrip20261029/Meshes/SM_M24_phantom_reargrip`).
  4. Imports 1 shared 4K PBR texture set (`BC/ORM` TC_BC7 + `NormalDX` TC_NORMALMAP `flip_green=False`) -> `/Game/Weapons/PhantomRearGripV2_20261224/Textures/`.
  5. Authors & compiles 2 SM6 Opaque PBR Materials (`used_with_static_lighting=True`, native `WeaponWetness`, `ps > 0`):
       - `/Game/Weapons/PhantomRearGripV2_20261224/Materials/M_PhantomSL_PBR`
       - `/Game/Weapons/PhantomRearGripV2_20261224/Materials/M_PhantomSL_Hardware`
  6. Writes all 12 fitted StaticMeshes via exact GeometryScript UE-cm `.bin` (Non-Nanite, NoCollision, 4-LOD `[1.00, 0.48, 0.22, 0.09]`,
     FullPrecisionUVs, HighPrecisionTangentBasis, `recompute_normals=False`, preserving `S90_NativeInterface` on Super90).
  7. Refreshes BOTH `1024x1024` transparent & `1254x1254` riveted medallion Gunsmith icon PNGs + UE Texture2D assets.
"""
import array, hashlib, json, shutil
from pathlib import Path
import unreal as u

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.Texture 0")

ROOT         = Path(r"D:\FPS3D\FPSGAME")
CONTENT_F    = Path(r"F:\FPSGAMEData\Content")
PROD_ROOT    = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PhantomRearGripV2_20261224\Model_R1")
BK_DIR       = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PhantomRearGripV2_20261224\Backup_BeforeUpgrade")
TEX_DIR      = PROD_ROOT / "Textures"
MESH_DIR     = PROD_ROOT / "Meshes"
ICON_SRC     = PROD_ROOT / "IconsOut"
WORK_ROOT    = ROOT / "Work" / "PhantomRearGripV2_20261224" / "Model_R1"
BK_DIR.mkdir(parents=True, exist_ok=True)
WORK_ROOT.mkdir(parents=True, exist_ok=True)

GAME_ICON_DIR   = ROOT / r"Content\ColdSteelData\AttachmentIcons20260913"
GAME_FRAMED_DIR = GAME_ICON_DIR / "FramedFirearms"

V2_PKG  = "/Game/Weapons/PhantomRearGripV2_20261224"
REV_TAG = "PhantomSL_ModelR1_20261225"

E      = u.EditorAssetLibrary
A      = u.AssetToolsHelpers.get_asset_tools()
L      = u.MaterialEditingLibrary
AU     = u.GeometryScript_AssetUtils
Q      = u.GeometryScript_MeshQueries
LU     = u.GeometryScript_List
ED     = u.GeometryScript_MeshEdits
UVS    = u.GeometryScript_UVs
NRM    = u.GeometryScript_Normals
MATS   = u.GeometryScript_Materials
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def game_pkg_to_disk(pkg: str) -> Path:
    rel = pkg.replace("/Game/", "", 1) + ".uasset"
    pf = CONTENT_F / rel
    if pf.exists():
        return pf
    return ROOT / "Content" / rel


def backup_once(src: Path, bucket: str, entries: list, note: str = ""):
    if not src.exists():
        return
    dst = BK_DIR / bucket / src.name
    if dst.exists():
        return  # Preserve original pre-upgrade asset untouched across re-imports!
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    entries.append({
        "original": str(src),
        "backup": str(dst),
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


def import_tex(fname: str, dst_name: str, comp_key: str, srgb: bool, is_normal: bool = False, max_sz: int = 4096):
    src = TEX_DIR / fname
    if not src.exists():
        raise FileNotFoundError(f"Missing texture: {src}")
    task = u.AssetImportTask()
    task.filename = str(src)
    task.destination_path = f"{V2_PKG}/Textures"
    task.destination_name = dst_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    A.import_asset_tasks([task])
    t = u.load_asset(f"{V2_PKG}/Textures/{dst_name}")
    if not t:
        raise RuntimeError(f"Failed importing texture: {dst_name}")
    t.set_editor_property("compression_settings", getattr(u.TextureCompressionSettings, comp_key))
    t.set_editor_property("srgb", srgb)
    t.set_editor_property("lod_group", getattr(u.TextureGroup, "TEXTUREGROUP_WEAPON_NORMAL_MAP" if is_normal else "TEXTUREGROUP_WEAPON"))
    t.set_editor_property("max_texture_size", max_sz)
    t.set_editor_property("lod_bias", 0)
    t.set_editor_property("never_stream", False)
    if is_normal:
        t.set_editor_property("flip_green_channel", False)
    E.set_metadata_tag(t, "PhantomSLRev", REV_TAG)
    persist(t)
    u.log(f"IMPORTED_TEX: {t.get_path_name()} comp={comp_key} srgb={srgb}")
    return t


def build_phantom_pbr_mat(name: str, t_bc, t_orm, t_nrm):
    folder = f"{V2_PKG}/Materials"
    path = f"{folder}/{name}"
    m = E.load_asset(path) if E.does_asset_exist(path) else A.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(m)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("two_sided", False)
    m.set_editor_property("used_with_nanite", False)
    m.set_editor_property("used_with_static_lighting", True)

    def node(kind, x=-400, y=0, **kw):
        n = L.create_material_expression(m, getattr(u, "MaterialExpression" + kind), x, y)
        for k, v in kw.items():
            n.set_editor_property(k, v)
        return n

    s_bc  = node("TextureSample", -640, -240, texture=t_bc,  sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    s_orm = node("TextureSample", -640,    0, texture=t_orm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    s_nrm = node("TextureSample", -640,  240, texture=t_nrm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    w_param = node("ScalarParameter", -480, -360, parameter_name="WeaponWetness", default_value=0.0)

    bc_dark = node("Multiply", -400, -280)
    L.connect_material_expressions(s_bc, "", bc_dark, "A")
    L.connect_material_expressions(node("Constant", -540, -300, r=0.76), "", bc_dark, "B")
    bc_lerp = node("LinearInterpolate", -220, -240)
    L.connect_material_expressions(s_bc, "", bc_lerp, "A")
    L.connect_material_expressions(bc_dark, "", bc_lerp, "B")
    L.connect_material_expressions(w_param, "", bc_lerp, "Alpha")
    L.connect_material_property(bc_lerp, "", u.MaterialProperty.MP_BASE_COLOR)

    r_wet = node("Multiply", -400, 40)
    L.connect_material_expressions(s_orm, "G", r_wet, "A")
    L.connect_material_expressions(node("Constant", -540, 80, r=0.36), "", r_wet, "B")
    r_lerp = node("LinearInterpolate", -220, 0)
    L.connect_material_expressions(s_orm, "G", r_lerp, "A")
    L.connect_material_expressions(r_wet, "", r_lerp, "B")
    L.connect_material_expressions(w_param, "", r_lerp, "Alpha")
    L.connect_material_property(r_lerp, "", u.MaterialProperty.MP_ROUGHNESS)

    L.connect_material_property(s_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    L.connect_material_property(s_orm, "B", u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(s_nrm, "", u.MaterialProperty.MP_NORMAL)

    L.layout_material_expressions(m)
    errs = L.recompile_material(m)
    if errs:
        raise RuntimeError(f"Material compile error {name}: {errs}")
    st = L.get_statistics(m)
    u.log(f"SM6_MAT {name:24s} ps={st.num_pixel_shader_instructions} vs={st.num_vertex_shader_instructions} staticLit={m.get_editor_property('used_with_static_lighting')}")
    E.set_metadata_tag(m, "PhantomSLRev", REV_TAG)
    return persist(m), int(st.num_pixel_shader_instructions)


def build_phantom_hardware_mat(name: str):
    """Standalone dark matte nitride/anodized gunmetal collar & receiver-interface shader with native WeaponWetness!"""
    folder = f"{V2_PKG}/Materials"
    path = f"{folder}/{name}"
    m = E.load_asset(path) if E.does_asset_exist(path) else A.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(m)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("two_sided", False)
    m.set_editor_property("used_with_nanite", False)
    m.set_editor_property("used_with_static_lighting", True)

    def node(kind, x=-400, y=0, **kw):
        n = L.create_material_expression(m, getattr(u, "MaterialExpression" + kind), x, y)
        for k, v in kw.items():
            n.set_editor_property(k, v)
        return n

    w_param = node("ScalarParameter", -520, -260, parameter_name="WeaponWetness", default_value=0.0)
    # Calibrated dark-matte charcoal anodized/polymer collar (harmonizes with dark receivers, LMG risers & Benelli Super90!)
    c_dry   = node("Constant3Vector", -520, -140, constant=u.LinearColor(0.020, 0.022, 0.025, 1.0))
    c_wet   = node("Constant3Vector", -520,  -40, constant=u.LinearColor(0.014, 0.015, 0.018, 1.0))
    bc_l    = node("LinearInterpolate", -260, -120)
    L.connect_material_expressions(c_dry, "", bc_l, "A")
    L.connect_material_expressions(c_wet, "", bc_l, "B")
    L.connect_material_expressions(w_param, "", bc_l, "Alpha")
    L.connect_material_property(bc_l, "", u.MaterialProperty.MP_BASE_COLOR)

    c_met = node("Constant", -260, 20, r=0.14)
    L.connect_material_property(c_met, "", u.MaterialProperty.MP_METALLIC)

    r_l = node("LinearInterpolate", -260, 140)
    L.connect_material_expressions(node("Constant", -460, 110, r=0.66), "", r_l, "A")
    L.connect_material_expressions(node("Constant", -460, 190, r=0.24), "", r_l, "B")
    L.connect_material_expressions(w_param, "", r_l, "Alpha")
    L.connect_material_property(r_l, "", u.MaterialProperty.MP_ROUGHNESS)

    L.layout_material_expressions(m)
    errs = L.recompile_material(m)
    if errs:
        raise RuntimeError(f"Material compile error {name}: {errs}")
    st = L.get_statistics(m)
    u.log(f"SM6_MAT {name:24s} ps={st.num_pixel_shader_instructions} vs={st.num_vertex_shader_instructions} staticLit={m.get_editor_property('used_with_static_lighting')}")
    E.set_metadata_tag(m, "PhantomSLRev", REV_TAG)
    return persist(m), int(st.num_pixel_shader_instructions)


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

    uv0_arr = uvs[0]
    uv1_arr = uvs[1] if len(uvs) > 1 else None
    wedge_map = {}
    pos_list = []
    used_dir = set()
    tri_list = []

    for ti in range(nt):
        oa, ob, oc = tri[ti * 3], tri[ti * 3 + 1], tri[ti * 3 + 2]
        b9 = ti * 9; b6 = ti * 6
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
        gn.vector0 = u.Vector(nrm[b9],     nrm[b9 + 1], nrm[b9 + 2])
        gn.vector1 = u.Vector(nrm[b9 + 3], nrm[b9 + 4], nrm[b9 + 5])
        gn.vector2 = u.Vector(nrm[b9 + 6], nrm[b9 + 7], nrm[b9 + 8])
        NRM.set_mesh_triangle_normals(dm, tid, gn, True)
        b6 = orig_i * 6
        for ch, ch_arr in enumerate(uvs):
            guv = u.GeometryScriptUVTriangle()
            guv.uv0 = u.Vector2D(ch_arr[b6],     ch_arr[b6 + 1])
            guv.uv1 = u.Vector2D(ch_arr[b6 + 2], ch_arr[b6 + 3])
            guv.uv2 = u.Vector2D(ch_arr[b6 + 4], ch_arr[b6 + 5])
            UVS.set_mesh_triangle_u_vs(dm, ch, tid, guv, True)
    return len(tri_list)


def append_super90_native_interface(dm: u.DynamicMesh, target_mat_id: int) -> int:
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
    all_tids = ids(Q.get_all_triangle_i_ds, dm_src)
    all_pts  = LU.convert_vector_list_to_array(pick(Q.get_all_vertex_positions(dm_src, True), u.GeometryScriptVectorList))
    to_del = []
    kept = 0
    for tid in all_tids:
        mr = MATS.get_triangle_material_id(dm_src, tid)
        mid = int(mr[0]) if isinstance(mr, tuple) else int(mr)
        if mid != 1:
            to_del.append(tid)
            continue
        # Trim the legacy horizontal bottom flange lip below Z = -82.06 (belonging to old balanced grip!)
        iv = pick(Q.get_triangle_indices(dm_src, tid), u.IntVector)
        z_avg = (all_pts[int(iv.x)].z + all_pts[int(iv.y)].z + all_pts[int(iv.z)].z) / 3.0
        if z_avg < -82.06:
            to_del.append(tid)
            continue
        MATS.set_triangle_material_id(dm_src, tid, int(target_mat_id), True)
        kept += 1
    ED.delete_triangles_from_mesh(dm_src, LU.convert_array_to_index_list(to_del), True)
    ED.append_mesh(dm, dm_src, u.Transform(), True)
    u.log(f"SUPER90_NATIVE_IF_MERGED: kept_tris={kept}")
    return kept


def import_one_mesh(item: dict, mats: dict, bk_entries: list) -> dict:
    pkg = item["ue_target"]
    # HARD GUARD: NEVER overwrite M24 traditional bolt-action wood stock wrap!
    if "RearGrip20261029/Meshes/SM_M24_phantom_reargrip" in pkg:
        raise RuntimeError(f"SAFETY GUARD BLOCKED overwriting M24 traditional wood wrap: {pkg}")

    dest_dir, name = pkg.rsplit("/", 1)
    bin_path = MESH_DIR / item["file"]
    assert bin_path.exists(), f"Missing .bin: {bin_path}"

    if E.does_asset_exist(pkg):
        backup_once(game_pkg_to_disk(pkg), f"StaticMeshes/{item['weapon']}", bk_entries, note=f"Pre-PHANTOM-SL backup of {pkg}")

    dm = u.DynamicMesh()
    UVS.set_num_uv_sets(dm, 2)
    nt_body = append_bin_to_dm(dm, bin_path, mat_id_offset=0)

    slot_names = ["M_PhantomSL_PBR", "M_PhantomSL_Hardware"]
    slot_mats  = [mats["M_PhantomSL_PBR"], mats["M_PhantomSL_Hardware"]]
    nt_extra   = 0

    if item.get("preserve_super90_native_interface", False):
        nt_extra = append_super90_native_interface(dm, target_mat_id=2)
        slot_names.append("S90_NativeInterface")
        slot_mats.append(mats["M_PhantomSL_Hardware"])

    sm = u.load_asset(pkg) if E.does_asset_exist(pkg) else A.duplicate_asset(name, dest_dir, u.load_asset("/Engine/BasicShapes/Cube"))
    if not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Failed loading/creating StaticMesh {pkg}")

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

    # Non-Nanite, NoCollision, 4-LOD chain (100% LOD0 in 1P/Gunsmith/near-3P, crisp far-3P savings!)
    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", False)
    sm.set_editor_property("nanite_settings", ns)
    sm.set_editor_property("allow_cpu_access", False)
    SM_SUB.remove_collisions(sm)

    lod_opts = u.StaticMeshReductionOptions()
    lod_opts.set_editor_property("auto_compute_lod_screen_size", False)
    lod_opts.set_editor_property("reduction_settings", [
        u.StaticMeshReductionSettings(percent_triangles=1.00, screen_size=1.00),
        u.StaticMeshReductionSettings(percent_triangles=0.48, screen_size=0.16),
        u.StaticMeshReductionSettings(percent_triangles=0.22, screen_size=0.06),
        u.StaticMeshReductionSettings(percent_triangles=0.09, screen_size=0.025),
    ])
    SM_SUB.set_lods(sm, lod_opts)

    for li in range(SM_SUB.get_lod_count(sm)):
        cfg = SM_SUB.get_lod_build_settings(sm, li)
        cfg.set_editor_property("remove_degenerates", False)
        cfg.set_editor_property("use_full_precision_u_vs", True)
        cfg.set_editor_property("use_high_precision_tangent_basis", True)
        cfg.set_editor_property("recompute_normals", False)
        cfg.set_editor_property("recompute_tangents", True)
        SM_SUB.set_lod_build_settings(sm, li, cfg)

    for mi, mat_i in enumerate(slot_mats):
        if mi < len(sm.static_materials):
            sm.set_material(mi, mat_i)

    E.set_metadata_tag(sm, "PhantomSLRev", REV_TAG)
    persist(sm)

    bb = sm.get_bounding_box()
    lods = [int(sm.get_num_triangles(i)) for i in range(sm.get_num_lods())]
    rec = {
        "weapon": item["weapon"],
        "asset": pkg,
        "lods": lods,
        "slots": slot_names,
        "bbox_min": [round(float(bb.min.x), 3), round(float(bb.min.y), 3), round(float(bb.min.z), 3)],
        "bbox_max": [round(float(bb.max.x), 3), round(float(bb.max.y), 3), round(float(bb.max.z), 3)],
    }
    assert len(lods) == 4 and lods[0] >= 5000, f"Unexpected LOD chain on {pkg}: {lods}"
    u.log(f"IMPORTED_SM: {item['weapon']:13s} -> {pkg} lods={lods} bbox={rec['bbox_min']}..{rec['bbox_max']}")
    return rec


def update_phantom_icons(bk_entries: list) -> list:
    ref_tex = u.load_asset("/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms/reargrip_balanced_reargrip")
    ref_comp = ref_tex.get_editor_property("compression_settings") if ref_tex else u.TextureCompressionSettings.TC_EDITOR_ICON
    ref_grp  = ref_tex.get_editor_property("lod_group") if ref_tex else u.TextureGroup.TEXTUREGROUP_UI
    ref_mip  = ref_tex.get_editor_property("mip_gen_settings") if ref_tex else u.TextureMipGenSettings.TMGS_NO_MIPMAPS

    results = []
    for sub, dest_ue, game_dir in [
        ("",               "/Game/ColdSteelData/AttachmentIcons20260913",                GAME_ICON_DIR),
        ("FramedFirearms", "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms", GAME_FRAMED_DIR),
    ]:
        src_new = (ICON_SRC / sub / "reargrip_phantom_reargrip.png") if sub else (ICON_SRC / "reargrip_phantom_reargrip.png")
        dst_png = game_dir / "reargrip_phantom_reargrip.png"
        backup_once(dst_png, f"Icons/{sub or 'Root'}", bk_entries, note="Pre-PHANTOM-SL icon PNG")
        tex_pkg = f"{dest_ue}/reargrip_phantom_reargrip"
        if E.does_asset_exist(tex_pkg):
            backup_once(game_pkg_to_disk(tex_pkg), f"IconsUE/{sub or 'Root'}", bk_entries, note="Pre-PHANTOM-SL icon Texture2D")
        shutil.copy2(src_new, dst_png)

        task = u.AssetImportTask()
        task.filename = str(dst_png)
        task.destination_path = dest_ue
        task.destination_name = "reargrip_phantom_reargrip"
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.save = False
        A.import_asset_tasks([task])

        tx = u.load_asset(tex_pkg)
        if not tx:
            raise RuntimeError(f"Failed importing icon texture {tex_pkg}")
        tx.set_editor_property("srgb", True)
        tx.set_editor_property("compression_settings", ref_comp)
        tx.set_editor_property("lod_group", ref_grp)
        tx.set_editor_property("mip_gen_settings", ref_mip)
        tx.set_editor_property("never_stream", True)
        E.set_metadata_tag(tx, "PhantomSLRev", REV_TAG)
        persist(tx)
        results.append({"asset": tex_pkg, "png": str(dst_png), "saved": True})
        u.log(f"UPDATED_ICON_TEX: {tex_pkg}")
    return results


def main():
    manifest = json.loads((MESH_DIR / "manifest.json").read_text(encoding="utf-8"))
    bk_entries = []

    # 1) Import shared 4K PBR Textures (+0 MB across all 12 firearms!)
    t_bc  = import_tex("T_PhantomSL_BaseColor_4K.png", "T_PhantomSL_BaseColor_4K", "TC_BC7",       srgb=True,  is_normal=False)
    t_orm = import_tex("T_PhantomSL_ORM_4K.png",       "T_PhantomSL_ORM_4K",       "TC_BC7",       srgb=False, is_normal=False)
    t_nrm = import_tex("T_PhantomSL_NormalDX_4K.png",  "T_PhantomSL_NormalDX_4K",  "TC_NORMALMAP", srgb=False, is_normal=True)

    # 2) Author & compile SM6 PBR & Hardware Materials (WeaponWetness + staticLit=True!)
    m_pbr, ps_pbr = build_phantom_pbr_mat("M_PhantomSL_PBR", t_bc, t_orm, t_nrm)
    m_hw,  ps_hw  = build_phantom_hardware_mat("M_PhantomSL_Hardware")
    mats = {"M_PhantomSL_PBR": m_pbr, "M_PhantomSL_Hardware": m_hw}

    # 3) Import all 12 fitted StaticMeshes (4-LOD Non-Nanite NoCollision)
    mesh_receipts = [import_one_mesh(item, mats, bk_entries) for item in manifest["items"]]

    # 4) Verify M24 traditional bolt-action wood stock wrap remained 100% untouched!
    m24_trad = u.load_asset("/Game/Weapons/M24/RearGrip20261029/Meshes/SM_M24_phantom_reargrip")
    m24_trad_ok = isinstance(m24_trad, u.StaticMesh) and (E.get_metadata_tag(m24_trad, "PhantomSLRev") != REV_TAG)
    assert m24_trad_ok, "M24 traditional bolt-action wood stock wrap integrity check failed!"
    u.log("M24_TRADITIONAL_WOOD_WRAP_UNTOUCHED: VERIFIED=True")

    # 5) Refresh transparent & riveted medallion icons
    icon_receipts = update_phantom_icons(bk_entries)

    receipt = {
        "rev": REV_TAG,
        "textures": [t_bc.get_path_name(), t_orm.get_path_name(), t_nrm.get_path_name()],
        "materials": {
            "M_PhantomSL_PBR": {"path": m_pbr.get_path_name(), "ps": ps_pbr},
            "M_PhantomSL_Hardware": {"path": m_hw.get_path_name(), "ps": ps_hw},
        },
        "meshes": mesh_receipts,
        "m24_traditional_untouched": m24_trad_ok,
        "icons": icon_receipts,
    }
    (PROD_ROOT / "ue_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    (WORK_ROOT / "ue_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    bm_path = BK_DIR / "backup-manifest.json"
    if bk_entries or not bm_path.exists():
        prev = json.loads(bm_path.read_text(encoding="utf-8")).get("entries", []) if bm_path.exists() else []
        bm_path.write_text(json.dumps({"backup_root": str(BK_DIR), "entries": prev + bk_entries}, indent=2), encoding="utf-8")
    u.log("PHANTOM_SL_ALL12_UE_IMPORT_COMPLETE")


if __name__ == "__main__":
    main()
