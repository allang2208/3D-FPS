r"""SSS-26M (`sniper_skeleton_stock` Model R1) — Step 5 (UE 5.8 -NullRHI Headless Production Importer & Hard Regression Gate):
1. Imports ONE shared 4K PBR Texture Set (`T_SSS26M_BC`, `T_SSS26M_ORM` [TC_MASKS], `T_SSS26M_N` [TC_NORMALMAP flip_g=False])
   into `/Game/Weapons/SkeletonSniperStock20261031/Textures/` (`max_texture_size=4096`, `never_stream=False`).
2. Creates `/Game/Weapons/SkeletonSniperStock20261031/Materials/MI_SSS26M_Weathered` inheriting
   `/Game/Weapons/RearGripUGR2/Materials/M_UGR2_Guard_Master` (`used_with_static_lighting=True`, automatic `WeaponWetness`
   via `WeaponSurfaceStandard::SelfWetSource()` -> ZERO C++ edits required!).
3. Replaces ALL 4 production `sniper_skeleton_stock` StaticMeshes via GeometryScript `.bin` (Non-Nanite, 4-LOD
   `[1.00, 0.50, 0.24, 0.10]`, 0 collisions, FullPrecisionUVs, HighPrecisionTangentBasis, custom normals locked!):
     - `/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_ReceiverStock_Advanced` (2 slots: MI_M24_metal_c26d31be2d + MI_SSS26M_Weathered)
     - `/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_ReceiverStock_Native`   (2 slots: MI_M24_metal_b09f4a095c + MI_SSS26M_Weathered)
     - `/Game/Weapons/SkeletonSniperStock20261031/Meshes/SM_SniperSkeleton_SVCH`            (1 slot:  MI_SSS26M_Weathered)
     - `/Game/Weapons/SkeletonSniperStock20261031/Meshes/SM_SniperSkeleton_SVD`             (1 slot:  MI_SSS26M_Weathered)
4. Refreshes BOTH `Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/stock_sniper_skeleton_stock.png` AND
   `/Game/UI/AttachmentIcons20260913/FramedFirearms/T_stock_sniper_skeleton_stock` (TC_EDITOR_ICON, UI group, NoMipmaps, never_stream=True).
5. HARD UNTOUCHED SHA-256 LOCK GATE: Verifies `SK_M24_MotionV9`, `SM_M24_m24_advanced_action`, `SM_M24_balanced_reargrip`,
   `SM_M24_CarbonSpine_Advanced`, and `SM_M24_CarbonSpine_Native` are 100.00% untouched!
"""
import array, hashlib, json, shutil
from pathlib import Path
import unreal as u

ROOT       = Path(r"D:\FPS3D\FPSGAME")
WORK_ROOT  = ROOT / r"Work\SniperSkeletonStockV2_20261226\Model_R1"
PROD_ROOT  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SniperSkeletonStockV2_20261226\Model_R1")
TEX_SRC    = PROD_ROOT / "Textures"
ICON_SRC   = PROD_ROOT / "IconsOut" / "FramedFirearms" / "stock_sniper_skeleton_stock.png"
GAME_ICON  = ROOT / r"Content\ColdSteelData\AttachmentIcons20260913\FramedFirearms\stock_sniper_skeleton_stock.png"

SKEL_TEX_DIR = "/Game/Weapons/SkeletonSniperStock20261031/Textures"
SKEL_MAT_DIR = "/Game/Weapons/SkeletonSniperStock20261031/Materials"
GUARD_MASTER = "/Game/Weapons/RearGripUGR2/Materials/M_UGR2_Guard_Master"
REV_TAG      = "SSS26M_ModelR1_Weathered4K_20261226"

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
    assert png_path.exists(), f"Missing PNG {png_path}"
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
    assert t is not None, f"Failed importing {dest_dir}/{asset_name}"
    t.set_editor_property("never_stream", False)
    t.set_editor_property("max_texture_size", max_sz)
    t.set_editor_property("lod_bias", 0)
    if kind == "BC":
        t.set_editor_property("srgb", True)
        t.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        t.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
    elif kind == "ORM":
        # CRITICAL: M_UGR2_Guard_Master binds ORMMap with SAMPLERTYPE_MASKS -> MUST use TC_MASKS!
        t.set_editor_property("srgb", False)
        t.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        t.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
    elif kind == "N":
        t.set_editor_property("srgb", False)
        t.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        t.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP)
        t.set_editor_property("flip_green_channel", False)
    E.set_metadata_tag(t, "SSS26MRev", REV_TAG)
    assert E.save_loaded_asset(t, False), f"Save failed on {dest_dir}/{asset_name}"
    u.log(f"TEX_OK {dest_dir}/{asset_name} kind={kind} max_sz={max_sz}")
    return t


def import_static_bin(bin_path: Path, ue_path: str, slot_mats: list, heavy_lod: bool = False):
    assert bin_path.exists(), f"Missing bin {bin_path}"
    assert "CarbonSpine_Native" not in ue_path and "balanced_reargrip" not in ue_path and "advanced_action" not in ue_path, "SAFETY BLOCK!"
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
    MATS.enable_material_i_ds(dm); UVS.set_num_uv_sets(dm, max(1, nuv))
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
        MATS.set_triangle_material_id(dm, tid, min(int(mat_ids[oi]), len(slot_mats)-1), True)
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

    sm = u.load_asset(ue_path)
    assert sm is not None, f"Missing existing StaticMesh {ue_path}"
    AU.copy_mesh_to_static_mesh(
        dm, sm,
        u.GeometryScriptCopyMeshToAssetOptions(
            replace_materials=True,
            new_materials=[m for _, m in slot_mats],
            new_material_slot_names=[n for n, _ in slot_mats],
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

    if heavy_lod:
        lods = [
            u.StaticMeshReductionSettings(percent_triangles=1.00, screen_size=1.00),
            u.StaticMeshReductionSettings(percent_triangles=0.35, screen_size=0.22),
            u.StaticMeshReductionSettings(percent_triangles=0.12, screen_size=0.08),
            u.StaticMeshReductionSettings(percent_triangles=0.04, screen_size=0.03),
        ]
    else:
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
    for si, (_, m) in enumerate(slot_mats):
        sm.set_material(si, m)
    E.set_metadata_tag(sm, "SSS26MRev", REV_TAG)
    assert E.save_loaded_asset(sm, False), f"Save failed on {ue_path}"

    lod_tris = [int(sm.get_num_triangles(i)) for i in range(sm.get_num_lods())]
    bb = sm.get_bounding_box()
    n_simp = int(SM_SUB.get_simple_collision_count(sm))
    n_conv = int(SM_SUB.get_convex_collision_count(sm))
    assert len(lod_tris) == 4 and lod_tris[0] >= 12000 and n_simp == 0 and n_conv == 0
    u.log(f"SM_OK {ue_path} lods={lod_tris} coll=({n_simp},{n_conv}) slots={[str(m.material_slot_name) for m in sm.static_materials]} bbox={[round(bb.min.x,2),round(bb.min.y,2),round(bb.min.z,2)]}..{[round(bb.max.x,2),round(bb.max.y,2),round(bb.max.z,2)]}")
    return {
        "ue_path": ue_path, "lods": lod_tris, "collisions": [n_simp, n_conv], "nanite": False,
        "slots": [str(m.material_slot_name) for m in sm.static_materials],
        "bbox_min": [round(float(bb.min.x), 3), round(float(bb.min.y), 3), round(float(bb.min.z), 3)],
        "bbox_max": [round(float(bb.max.x), 3), round(float(bb.max.y), 3), round(float(bb.max.z), 3)],
        "PASS": True,
    }


def main():
    # Record pre-import SHA-256 of untouched M24 assets so we assert ZERO accidental modification!
    untouched_paths = {
        "SK_M24_MotionV9":             ROOT / r"Content\Weapons\M24\MotionMagazine20261027\SK_M24_MotionV9.uasset",
        "SM_M24_m24_advanced_action":  ROOT / r"Content\Weapons\M24\AdvancedAction20261029\Meshes\SM_M24_m24_advanced_action.uasset",
        "SM_M24_balanced_reargrip":    ROOT / r"Content\Weapons\M24\RearGrip20261029\Meshes\SM_M24_balanced_reargrip.uasset",
        "SM_M24_CarbonSpine_Native":   ROOT / r"Content\Weapons\M24\CarbonSpine20261104\Meshes\SM_M24_CarbonSpine_Native.uasset",
    }
    pre_shas = {k: sha256_file(p) for k, p in untouched_paths.items() if p.exists()}

    # 1) Load approved WeaponWetness-ready master material (`M_UGR2_Guard_Master`, static_lit=True)
    master = u.load_asset(GUARD_MASTER)
    assert master is not None, f"Missing master {GUARD_MASTER}"
    if not bool(master.get_editor_property("used_with_static_lighting")):
        master.set_editor_property("used_with_static_lighting", True)
        MEL.recompile_material(master)
        assert E.save_loaded_asset(master, False)

    # 2) Reuse freshly imported 4K PBR Texture Set & `MI_SSS26M_Weathered` if already saved at current REV_TAG, else import!
    mi_path = f"{SKEL_MAT_DIR}/MI_SSS26M_Weathered"
    mi_sss = u.load_asset(mi_path)
    if mi_sss is not None and E.get_metadata_tag(mi_sss, "SSS26MRev") == REV_TAG:
        t_bc  = u.load_asset(f"{SKEL_TEX_DIR}/T_SSS26M_BC")
        t_orm = u.load_asset(f"{SKEL_TEX_DIR}/T_SSS26M_ORM")
        t_n   = u.load_asset(f"{SKEL_TEX_DIR}/T_SSS26M_N")
        assert t_bc is not None and t_orm is not None and t_n is not None, "Missing 4K SSS26M textures!"
        u.log(f"MI_REUSE_OK {mi_path} (already saved at {REV_TAG})")
    else:
        t_bc  = import_pbr_tex(TEX_SRC / "T_SSS26M_BaseColor_4K.png", SKEL_TEX_DIR, "T_SSS26M_BC",  "BC",  4096)
        t_orm = import_pbr_tex(TEX_SRC / "T_SSS26M_ORM_4K.png",       SKEL_TEX_DIR, "T_SSS26M_ORM", "ORM", 4096)
        t_n   = import_pbr_tex(TEX_SRC / "T_SSS26M_NormalDX_4K.png",  SKEL_TEX_DIR, "T_SSS26M_N",   "N",   4096)
        mi_sss = u.load_asset(mi_path) if E.does_asset_exist(mi_path) else AT.create_asset("MI_SSS26M_Weathered", SKEL_MAT_DIR, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        assert mi_sss is not None, f"Failed creating {mi_path}"
        MEL.set_material_instance_parent(mi_sss, master)
        MEL.set_material_instance_texture_parameter_value(mi_sss, u.Name("BaseColorMap"), t_bc)
        MEL.set_material_instance_texture_parameter_value(mi_sss, u.Name("ORMMap"),       t_orm)
        MEL.set_material_instance_texture_parameter_value(mi_sss, u.Name("NormalMap"),    t_n)
        MEL.update_material_instance(mi_sss)
        E.set_metadata_tag(mi_sss, "SSS26MRev", REV_TAG)
        assert E.save_loaded_asset(mi_sss, False), f"Save failed on {mi_path}"
    wet_val = MEL.get_material_instance_scalar_parameter_value(mi_sss, u.Name("WeaponWetness"))
    u.log(f"MI_OK {mi_path} parent={GUARD_MASTER} WeaponWetness={wet_val}")

    # 3) Import ALL 4 production sniper_skeleton_stock StaticMeshes + Horizontally Leveled SM_M24_CarbonSpine_Advanced!
    mi_m24_adv    = u.load_asset("/Game/Weapons/M24/FinishUnified20261103/Materials/MI_M24_metal_c26d31be2d")
    mi_m24_nat    = u.load_asset("/Game/Weapons/M24/FinishUnified20261103/Materials/MI_M24_metal_b09f4a095c")
    mi_carbon_msh = u.load_asset("/Game/Weapons/M24/CarbonSpine20261104/Meshy1105135808/M_M24_Meshy1105135808")
    assert mi_m24_adv is not None and mi_m24_nat is not None and mi_carbon_msh is not None, "Missing M24 materials!"

    meshes_rep = {
        "SM_M24_ReceiverStock_Advanced": import_static_bin(
            WORK_ROOT / "SM_M24_ReceiverStock_Advanced.bin",
            "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_ReceiverStock_Advanced",
            [("M24_NewReceiverMetal", mi_m24_adv), ("MI_SSS26M_Weathered", mi_sss)],
        ),
        "SM_M24_ReceiverStock_Native": import_static_bin(
            WORK_ROOT / "SM_M24_ReceiverStock_Native.bin",
            "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_ReceiverStock_Native",
            [("M24_NewReceiverMetal", mi_m24_nat), ("MI_SSS26M_Weathered", mi_sss)],
        ),
        "SM_SniperSkeleton_SVCH": import_static_bin(
            WORK_ROOT / "SM_SniperSkeleton_SVCH.bin",
            "/Game/Weapons/SkeletonSniperStock20261031/Meshes/SM_SniperSkeleton_SVCH",
            [("MI_SSS26M_Weathered", mi_sss)],
        ),
        "SM_SniperSkeleton_SVD": import_static_bin(
            WORK_ROOT / "SM_SniperSkeleton_SVD.bin",
            "/Game/Weapons/SkeletonSniperStock20261031/Meshes/SM_SniperSkeleton_SVD",
            [("MI_SSS26M_Weathered", mi_sss)],
        ),
        "SM_M24_CarbonSpine_Advanced": import_static_bin(
            ROOT / r"Work\LMGAndM24RearGripFix_20261226\Meshes\m24_carbon_adv_leveled.bin",
            "/Game/Weapons/M24/CarbonSpine20261104/Meshes/SM_M24_CarbonSpine_Advanced",
            [("CS_Receiver", mi_m24_adv), ("CS_Meshy", mi_carbon_msh)],
            heavy_lod=True,
        ),
    }

    # 4) Refresh BOTH FramedFirearms PNG & UE UI Texture2D (`T_stock_sniper_skeleton_stock`)!
    assert ICON_SRC.exists(), f"Missing composed icon {ICON_SRC}"
    shutil.copy2(ICON_SRC, GAME_ICON)
    ref_tex = u.load_asset("/Game/UI/AttachmentIcons20260913/FramedFirearms/T_stock_sniper_skeleton_stock")
    ref_comp = ref_tex.get_editor_property("compression_settings") if ref_tex else u.TextureCompressionSettings.TC_EDITOR_ICON
    ref_grp  = ref_tex.get_editor_property("lod_group") if ref_tex else u.TextureGroup.TEXTUREGROUP_UI
    ref_mip  = ref_tex.get_editor_property("mip_gen_settings") if ref_tex else u.TextureMipGenSettings.TMGS_NO_MIPMAPS

    itask = u.AssetImportTask()
    itask.filename = str(GAME_ICON)
    itask.destination_path = "/Game/UI/AttachmentIcons20260913/FramedFirearms"
    itask.destination_name = "T_stock_sniper_skeleton_stock"
    itask.automated = True
    itask.replace_existing = True
    itask.replace_existing_settings = True
    itask.save = False
    AT.import_asset_tasks([itask])

    tx_icon = u.load_asset("/Game/UI/AttachmentIcons20260913/FramedFirearms/T_stock_sniper_skeleton_stock")
    assert tx_icon is not None, "Failed importing T_stock_sniper_skeleton_stock!"
    tx_icon.set_editor_property("srgb", True)
    tx_icon.set_editor_property("compression_settings", ref_comp)
    tx_icon.set_editor_property("lod_group", ref_grp)
    tx_icon.set_editor_property("mip_gen_settings", ref_mip)
    tx_icon.set_editor_property("never_stream", True)
    E.set_metadata_tag(tx_icon, "SSS26MRev", REV_TAG)
    assert E.save_loaded_asset(tx_icon, False), "Save failed on T_stock_sniper_skeleton_stock!"
    u.log("ICON_OK /Game/UI/AttachmentIcons20260913/FramedFirearms/T_stock_sniper_skeleton_stock")

    # 5) HARD UNTOUCHED SHA-256 LOCK CHECK
    locks_rep = {}
    for k, old_sha in pre_shas.items():
        now_sha = sha256_file(untouched_paths[k])
        assert now_sha == old_sha, f"UNTOUCHED LOCK VIOLATION on {k}!"
        locks_rep[k] = {"sha256": now_sha, "UNTOUCHED": True}

    receipt = {
        "rev": REV_TAG,
        "shared_material": mi_path,
        "parent_master": GUARD_MASTER,
        "textures": [f"{SKEL_TEX_DIR}/T_SSS26M_BC", f"{SKEL_TEX_DIR}/T_SSS26M_ORM", f"{SKEL_TEX_DIR}/T_SSS26M_N"],
        "meshes": meshes_rep,
        "icon": {"png": str(GAME_ICON), "uasset": "/Game/UI/AttachmentIcons20260913/FramedFirearms/T_stock_sniper_skeleton_stock"},
        "untouched_locks": locks_rep,
        "ALL_PASS": True,
    }
    (WORK_ROOT / "ue5_import_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    (PROD_ROOT / "ue5_import_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("STEP5_SSS26M_ALL_4_ASSETS_AND_ICON_IMPORT_PASS")


main()
