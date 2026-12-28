r"""Step 4 — UE 5.8 Headless Importer (-NullRHI) & Hard Rollback-Safety Verification Gate for `SniperHeavySuppressor_20261227`.

Creates brand-new rollback-safe formal package root `/Game/Weapons/SniperHeavySuppressor_20261227/`:
  1. 3 x 4K Streaming PBR Textures under `/Game/Weapons/SniperHeavySuppressor_20261227/Textures/`:
     - T_SHS338_BC  (TC_DEFAULT, sRGB=True, NeverStream=False, MaxSize=4096)
     - T_SHS338_ORM (TC_MASKS, sRGB=False, NeverStream=False, MaxSize=4096)
     - T_SHS338_N   (TC_NORMALMAP, flip_green_channel=False, sRGB=False, NeverStream=False, MaxSize=4096)
  2. 1 Single-Slot SM6 MaterialInstance `/Game/Weapons/SniperHeavySuppressor_20261227/Materials/MI_SniperHeavySuppressor`
     inheriting `/Game/Weapons/RearGripUGR2/Materials/M_UGR2_Guard_Master` (auto `WeaponWetness` rain + static lighting!).
  3. 1 Explicit 4-LOD Non-Nanite NoCollision StaticMesh `/Game/Weapons/SniperHeavySuppressor_20261227/Meshes/SM_SniperHeavySuppressor`
     (1 material slot = 1 DrawCall, FullPrecisionUVs=True, HighPrecisionTangentBasis=True, exact MountFace/Muzzle/AimGuide sockets).
  4. Copies & imports BOTH dual-form icons (1024 transparent + 1254 FramedFirearms medallion) as PNG + UE Texture2D `.uasset`.
  5. HARD SHA-256 UNTOUCHED GATE asserting ALL 14 legacy assets in `/Game/Weapons/SniperSuppressor20261019/` remain 100% byte-identical!
"""
import array, hashlib, json, shutil
from pathlib import Path
import unreal as u

ROOT        = Path(r"D:\FPS3D\FPSGAME")
PROD_ROOT   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SniperHeavySuppressor_20261227")
MODEL_DIR   = PROD_ROOT / "Model_R1"
LOCK_FILE   = PROD_ROOT / "Before" / "legacy_untouched_lock.json"
TEX_SRC     = MODEL_DIR / "Textures"
MESH_SRC    = MODEL_DIR / "Meshes"
ICON_SRC    = MODEL_DIR / "IconsOut"

GAME_ICON_ROOT = ROOT / r"Content\ColdSteelData\AttachmentIcons20260913"
PKG_ROOT        = "/Game/Weapons/SniperHeavySuppressor_20261227"
TEX_UE_DIR      = f"{PKG_ROOT}/Textures"
MAT_UE_DIR      = f"{PKG_ROOT}/Materials"
MESH_UE_DIR     = f"{PKG_ROOT}/Meshes"
MASTER_MAT_PATH = "/Game/Weapons/RearGripUGR2/Materials/M_UGR2_Guard_Master"
REV_TAG         = "SniperHeavySuppressor_20261227_R1"
ICON_STEM       = "muzzle_sniper_heavy_suppressor"

E      = u.EditorAssetLibrary
AT     = u.AssetToolsHelpers.get_asset_tools()
MEL    = u.MaterialEditingLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
AU     = u.GeometryScript_AssetUtils
ED     = u.GeometryScript_MeshEdits
NRM    = u.GeometryScript_Normals
UVS    = u.GeometryScript_UVs
MATS   = u.GeometryScript_Materials
LU     = u.GeometryScript_List


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pick(r, cls):
    if isinstance(r, tuple):
        for x in r:
            if isinstance(x, cls):
                return x
    return r


def ids(fn, *args):
    return list(LU.convert_index_list_to_array(pick(fn(*args), u.GeometryScriptIndexList)))


def import_pbr_tex(png_path: Path, dest_dir: str, asset_name: str, kind: str, max_sz: int = 4096):
    assert png_path.exists(), f"Missing PNG: {png_path}"
    task = u.AssetImportTask()
    task.set_editor_property("filename", str(png_path))
    task.set_editor_property("destination_path", dest_dir)
    task.set_editor_property("destination_name", asset_name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    AT.import_asset_tasks([task])
    t = u.load_asset(f"{dest_dir}/{asset_name}")
    assert t is not None, f"Failed importing texture {dest_dir}/{asset_name}"
    t.set_editor_property("never_stream", False)
    t.set_editor_property("max_texture_size", max_sz)
    t.set_editor_property("lod_bias", 0)
    if kind == "BC":
        t.set_editor_property("srgb", True)
        t.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        t.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
    elif kind == "ORM":
        t.set_editor_property("srgb", False)
        t.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        t.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
    elif kind == "N":
        t.set_editor_property("srgb", False)
        t.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        t.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP)
        t.set_editor_property("flip_green_channel", False)
    elif kind == "UI":
        t.set_editor_property("srgb", True)
        t.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
        t.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
        t.set_editor_property("never_stream", True)
        t.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    E.set_metadata_tag(t, "SniperHeavySuppressorRev", REV_TAG)
    assert E.save_loaded_asset(t, False), f"Save failed on {dest_dir}/{asset_name}"
    u.log(f"TEX_OK {dest_dir}/{asset_name} kind={kind} max_sz={max_sz}")
    return t


def import_static_mesh_bin(bin_path: Path, sm_name: str, mi_name: str, mi_asset):
    assert bin_path.exists(), f"Missing .bin: {bin_path}"
    ue_path = f"{MESH_UE_DIR}/{sm_name}"
    with bin_path.open("rb") as f:
        head = json.loads(f.readline().decode("utf-8"))
        nv, nt, nuv = int(head["vertices"]), int(head["triangles"]), int(head.get("uv_sets", 2))
        pos = array.array("f"); pos.fromfile(f, nv * 3)
        tri = array.array("i"); tri.fromfile(f, nt * 3)
        nrm = array.array("f"); nrm.fromfile(f, nt * 9)
        uvs = []
        for _ in range(nuv):
            a_uv = array.array("f"); a_uv.fromfile(f, nt * 6); uvs.append(a_uv)
        mat_ids = array.array("i"); mat_ids.fromfile(f, nt)

    dm = u.DynamicMesh()
    MATS.enable_material_i_ds(dm); UVS.set_num_uv_sets(dm, 2)
    uv0_arr = uvs[0]
    wedge_map, pos_list, used_dir, tri_list = {}, [], set(), []
    for ti in range(nt):
        oa, ob, oc = tri[ti*3], tri[ti*3+1], tri[ti*3+2]
        b9, b6 = ti*9, ti*6
        wt = []
        for ci, vi in enumerate((oa, ob, oc)):
            nx, ny, nz = nrm[b9+ci*3], nrm[b9+ci*3+1], nrm[b9+ci*3+2]
            u0, v0 = uv0_arr[b6+ci*2], uv0_arr[b6+ci*2+1]
            key = (vi, round(nx,4), round(ny,4), round(nz,4), round(u0,5), round(v0,5))
            wi = wedge_map.get(key)
            if wi is None:
                wi = len(pos_list); wedge_map[key] = wi
                pos_list.append((pos[vi*3], pos[vi*3+1], pos[vi*3+2]))
            wt.append(wi)
        a, b, c = wt
        if a == b or b == c or c == a: continue
        if (a,b) in used_dir or (b,c) in used_dir or (c,a) in used_dir:
            na = len(pos_list); pos_list.append(pos_list[a])
            nb = len(pos_list); pos_list.append(pos_list[b])
            nc = len(pos_list); pos_list.append(pos_list[c])
            a, b, c = na, nb, nc
        used_dir.add((a,b)); used_dir.add((b,c)); used_dir.add((c,a))
        tri_list.append((a, b, c, ti))

    v_ids = ids(ED.add_vertices_to_mesh, dm, LU.convert_array_to_vector_list([u.Vector(*p) for p in pos_list]), True)
    t_ids = ids(ED.add_triangles_to_mesh, dm, LU.convert_array_to_triangle_list([u.IntVector(v_ids[a], v_ids[b], v_ids[c]) for a,b,c,_ in tri_list]), 0, True)
    for tid, (_, _, _, oi) in zip(t_ids, tri_list):
        MATS.set_triangle_material_id(dm, tid, 0, True)
        b9, b6 = oi*9, oi*6
        gn = u.GeometryScriptTriangle()
        gn.vector0 = u.Vector(nrm[b9],   nrm[b9+1], nrm[b9+2])
        gn.vector1 = u.Vector(nrm[b9+3], nrm[b9+4], nrm[b9+5])
        gn.vector2 = u.Vector(nrm[b9+6], nrm[b9+7], nrm[b9+8])
        NRM.set_mesh_triangle_normals(dm, tid, gn, True)
        for ch, ca in enumerate(uvs):
            guv = u.GeometryScriptUVTriangle()
            guv.uv0 = u.Vector2D(ca[b6], ca[b6+1]); guv.uv1 = u.Vector2D(ca[b6+2], ca[b6+3]); guv.uv2 = u.Vector2D(ca[b6+4], ca[b6+5])
            UVS.set_mesh_triangle_u_vs(dm, ch, tid, guv, True)

    if E.does_asset_exist(ue_path):
        sm = u.load_asset(ue_path)
    else:
        c_opts = u.GeometryScriptCreateNewStaticMeshAssetOptions()
        c_opts.set_editor_property("enable_recompute_normals", False)
        c_opts.set_editor_property("enable_recompute_tangents", True)
        c_opts.set_editor_property("enable_nanite", False)
        c_opts.set_editor_property("enable_collision", False)
        res = u.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dm, ue_path, c_opts)
        sm = pick(res, u.StaticMesh) or u.load_asset(ue_path)
    assert sm is not None, f"Failed creating/loading StaticMesh {ue_path}"

    AU.copy_mesh_to_static_mesh(
        dm, sm,
        u.GeometryScriptCopyMeshToAssetOptions(
            replace_materials=True,
            new_materials=[mi_asset],
            new_material_slot_names=[mi_name],
            enable_recompute_normals=False,
            enable_recompute_tangents=True,
            enable_remove_degenerates=False,
            use_original_vertex_order=True,
        ),
        u.GeometryScriptMeshWriteLOD(lod_index=0),
    )

    ns = sm.get_editor_property("nanite_settings"); ns.set_editor_property("enabled", False); sm.set_editor_property("nanite_settings", ns)
    sm.set_editor_property("allow_cpu_access", False)
    SM_SUB.remove_collisions(sm)

    lods = [
        u.StaticMeshReductionSettings(percent_triangles=1.00, screen_size=1.00),
        u.StaticMeshReductionSettings(percent_triangles=0.50, screen_size=0.22),
        u.StaticMeshReductionSettings(percent_triangles=0.24, screen_size=0.08),
        u.StaticMeshReductionSettings(percent_triangles=0.10, screen_size=0.03),
    ]
    SM_SUB.set_lods_with_notification(sm, u.StaticMeshReductionOptions(reduction_settings=lods, auto_compute_lod_screen_size=False), apply_changes=True)
    for li in range(SM_SUB.get_lod_count(sm)):
        cfg = SM_SUB.get_lod_build_settings(sm, li)
        cfg.set_editor_property("remove_degenerates", False)
        cfg.set_editor_property("use_full_precision_u_vs", True)
        cfg.set_editor_property("use_high_precision_tangent_basis", True)
        cfg.set_editor_property("recompute_normals", False)
        cfg.set_editor_property("recompute_tangents", True)
        SM_SUB.set_lod_build_settings(sm, li, cfg)
    sm.set_material(0, mi_asset)

    for sk_name, loc in head["sockets"].items():
        sock = sm.find_socket(sk_name)
        if not sock:
            sock = u.StaticMeshSocket(outer=sm)
            sock.set_editor_property("socket_name", sk_name)
            sm.add_socket(sock)
        sock.set_editor_property("relative_location", u.Vector(*loc))
        sock.set_editor_property("relative_rotation", u.Rotator(0.0, 0.0, 0.0))

    sm.modify()
    E.set_metadata_tag(sm, "SniperHeavySuppressorRev", REV_TAG)
    assert E.save_loaded_asset(sm, False), f"Save failed on SM {ue_path}"
    lod_tris = [int(sm.get_num_triangles(li)) for li in range(sm.get_num_lods())]
    n_simp = int(SM_SUB.get_simple_collision_count(sm))
    n_conv = int(SM_SUB.get_convex_collision_count(sm))
    assert len(lod_tris) == 4 and lod_tris[0] >= 5000 and n_simp == 0 and n_conv == 0 and len(sm.static_materials) == 1
    nanite_en = bool(sm.get_editor_property("nanite_settings").get_editor_property("enabled"))
    assert not nanite_en
    u.log(f"SM_OK  {ue_path} lods={lod_tris} coll=({n_simp},{n_conv}) slots={len(sm.static_materials)} nanite={nanite_en}")
    return {
        "pkg": ue_path,
        "lod_tris": lod_tris,
        "collisions": [n_simp, n_conv],
        "slots": [str(m.material_slot_name) for m in sm.static_materials],
        "nanite": nanite_en,
        "sockets": head["sockets"],
        "bbox_min_cm": head["bbox_min_cm"],
        "bbox_max_cm": head["bbox_max_cm"],
    }


def main():
    master = u.load_asset(MASTER_MAT_PATH)
    assert master is not None, f"Missing master material {MASTER_MAT_PATH}"

    # 1. Import 3 x 4K Streaming PBR Textures
    t_bc  = import_pbr_tex(TEX_SRC / "T_SHS338_BaseColor_4K.png", TEX_UE_DIR, "T_SHS338_BC",  "BC",  4096)
    t_orm = import_pbr_tex(TEX_SRC / "T_SHS338_ORM_4K.png",       TEX_UE_DIR, "T_SHS338_ORM", "ORM", 4096)
    t_n   = import_pbr_tex(TEX_SRC / "T_SHS338_NormalDX_4K.png",  TEX_UE_DIR, "T_SHS338_N",   "N",   4096)

    # 2. Create Single-Slot Material Instance inheriting M_UGR2_Guard_Master (auto WeaponWetness!)
    mi_name = "MI_SniperHeavySuppressor"
    mi_path = f"{MAT_UE_DIR}/{mi_name}"
    mi = u.load_asset(mi_path) if E.does_asset_exist(mi_path) else AT.create_asset(mi_name, MAT_UE_DIR, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    assert mi is not None
    MEL.set_material_instance_parent(mi, master)
    MEL.set_material_instance_texture_parameter_value(mi, u.Name("BaseColorMap"), t_bc)
    MEL.set_material_instance_texture_parameter_value(mi, u.Name("ORMMap"),       t_orm)
    MEL.set_material_instance_texture_parameter_value(mi, u.Name("NormalMap"),    t_n)
    MEL.update_material_instance(mi)
    E.set_metadata_tag(mi, "SniperHeavySuppressorRev", REV_TAG)
    assert E.save_loaded_asset(mi, False)
    u.log(f"MI_OK  {mi_path}")

    # 3. Import 4-LOD Non-Nanite NoCollision StaticMesh
    sm_info = import_static_mesh_bin(MESH_SRC / "SM_SniperHeavySuppressor.bin", "SM_SniperHeavySuppressor", mi_name, mi)

    # 4. Copy & Import Dual-Form Icons (Unframed 1024 + FramedFirearms 1254)
    icon_receipt = {}
    for sub, ue_dir, max_sz in [
        ("",               "/Game/ColdSteelData/AttachmentIcons20260913",                1024),
        ("FramedFirearms", "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms", 1254),
    ]:
        src_png = (ICON_SRC / sub / f"{ICON_STEM}.png") if sub else (ICON_SRC / f"{ICON_STEM}.png")
        dst_png = (GAME_ICON_ROOT / sub / f"{ICON_STEM}.png") if sub else (GAME_ICON_ROOT / f"{ICON_STEM}.png")
        assert src_png.exists(), f"Missing composed icon {src_png}"
        shutil.copy2(src_png, dst_png)
        import_pbr_tex(dst_png, ue_dir, ICON_STEM, "UI", max_sz)
        icon_receipt[sub or "unframed"] = {
            "png": str(dst_png),
            "ue_asset": f"{ue_dir}/{ICON_STEM}",
            "png_bytes": dst_png.stat().st_size,
            "sha256": sha256_file(dst_png),
        }

    # 5. HARD SHA-256 UNTOUCHED GATE on all 14 legacy SniperSuppressor20261019 .uasset files
    locked = json.loads(LOCK_FILE.read_text(encoding="utf-8"))
    mismatches = []
    for rec in locked:
        p = ROOT / rec["rel"]
        if not p.exists() or sha256_file(p) != rec["sha256"]:
            mismatches.append(rec["rel"])
    assert not mismatches, f"LEGACY UNTOUCHED GATE FAILED: {mismatches}"
    u.log(f"LEGACY_UNTOUCHED_GATE_PASS count={len(locked)} mismatches=0")

    receipt = {
        "rev": REV_TAG,
        "pkg_root": PKG_ROOT,
        "master_material": MASTER_MAT_PATH,
        "material_instance": mi_path,
        "textures": [f"{TEX_UE_DIR}/T_SHS338_BC", f"{TEX_UE_DIR}/T_SHS338_ORM", f"{TEX_UE_DIR}/T_SHS338_N"],
        "static_mesh": sm_info,
        "icons": icon_receipt,
        "legacy_untouched_verified": len(locked),
    }
    out_rec = MODEL_DIR / "ue5_import_receipt.json"
    out_rec.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"STEP4_IMPORT_DONE -> {out_rec}")


if __name__ == "__main__":
    main()
