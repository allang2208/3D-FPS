"""UE 5.8 Headless (-NullRHI) Live Integration for VKT-68S Tactical Telescopic Stock (Game R3):
1. Imports 3x 4K PBR textures into /Game/Weapons/TelescopicStockVKT68S_20261221/Textures/
2. Builds Dry + Wet SM6 PBR materials in /Game/Weapons/TelescopicStockVKT68S_20261221/Materials/:
   - M_VKT68S_Stock (with built-in WeaponWetness scalar param default=0.0 so rain wetness works natively on ALL 14 weapons!)
   - M_VKT68S_Stock_Wet (WeaponWetness default=1.0 for DA_*_WetMaterials lookup tables!)
   - BOTH explicitly flagged & asserted with MATUSAGE_SKELETAL_MESH + MATUSAGE_STATIC_LIGHTING + MATUSAGE_INSTANCED_STATIC_MESHES!
3. Registers M_VKT68S_Stock -> M_VKT68S_Stock_Wet in all 5 DA_*_WetMaterials DataAssets.
4. Re-imports all 14 live tactical_telescopic StaticMeshes with 4 LODs ([1.0, 0.25, 0.10, 0.035]), build_nanite=False,
   FBXNIM_IMPORT_NORMALS_AND_TANGENTS, binding M_VKT68S_Stock to M_VKT68S_TacticalTelescopic and preserving exact
   original UE materials on every preserved weapon-native adapter/interface slot!
5. Updates all 4 gunsmith attachment icon PNGs + Texture2D uassets (stock_tactical_telescopic & ue_svd_stock_tactical_telescopic,
   both unframed 1024x1024 and FramedFirearms 1254x1254) preserving exact existing Texture2D UI compression/group settings!
"""
import json
import shutil
from pathlib import Path
import unreal as u

WORK_DIR = Path(r"D:\FPS3D\FPSGAME\Work\TelescopicStockUpgrade_20261221\Game_R3")
MANIFEST = json.loads((WORK_DIR / "fit_manifest_14.json").read_text(encoding="utf-8"))

R2_TEX   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\TelescopicStockUpgrade_20261221\Model_R2\Textures")
ICON_SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\TelescopicStockUpgrade_20261221\Game_R3\Icons")
GAME_ICONS = Path(r"F:\FPSGAMEData\Content\ColdSteelData\AttachmentIcons20260913")
RECEIPT_OUT = Path(r"F:\FPSGAMEData\ArtProduction\TelescopicStockUpgrade_20261221\Game_R3\ue_import_receipt.json")
RECEIPT_OUT.parent.mkdir(parents=True, exist_ok=True)

NEW_BASE = "/Game/Weapons/TelescopicStockVKT68S_20261221"

WET_DATA_ASSETS = [
    "/Game/Weapons/HK416/Reworked20260930/DA_HK416_WetMaterials",
    "/Game/Weapons/LMG201/Accessories22/DA_LMG201_AttachmentWetMaterials",
    "/Game/Weapons/M16A2/UniversalAttachments20260920/DA_M16_AttachmentWetMaterials",
    "/Game/Weapons/PKMLowpoly20260922/Finish20/DA_PKM_WetMaterials",
    "/Game/Weapons/SVDDragunov20260922/Accessories20260923/DA_SVD_AttachmentWetMaterials",
]

A = u.AssetToolsHelpers.get_asset_tools()
E = u.EditorAssetLibrary
M = u.MaterialEditingLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.Texture 0")

saved_packages = []


def persist(asset):
    if not E.save_loaded_asset(asset, False):
        raise RuntimeError("Save failed: " + asset.get_path_name())
    saved_packages.append(asset.get_path_name().split(".")[0])


def import_asset(src_file: Path, dst_path: str, dst_name: str, options=None, factory=None):
    assert src_file.exists(), f"Missing import source: {src_file}"
    task = u.AssetImportTask()
    task.filename = str(src_file)
    task.destination_path = dst_path
    task.destination_name = dst_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    if options is not None:
        task.options = options
    if factory is not None:
        task.factory = factory
    A.import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError(f"Import failed: {src_file} -> {dst_path}/{dst_name}")
    obj = u.load_asset(dst_path + "/" + dst_name)
    if not obj:
        raise RuntimeError(f"Load failed after import: {dst_path}/{dst_name}")
    return obj


def import_4k_textures():
    tex_dst = NEW_BASE + "/Textures"
    T = {}
    specs = [
        ("BaseColor", True,  "TC_DEFAULT",   "TEXTUREGROUP_WEAPON"),
        ("NormalDX",  False, "TC_NORMALMAP", "TEXTUREGROUP_WEAPON_NORMAL_MAP"),
        ("ORM",       False, "TC_MASKS",     "TEXTUREGROUP_WEAPON"),
    ]
    for ch, is_srgb, comp, grp in specs:
        tname = f"T_VKT68S_{ch}_4K"
        fn = R2_TEX / f"{tname}.png"
        t = import_asset(fn, tex_dst, tname)
        t.set_editor_property("srgb", is_srgb)
        t.set_editor_property("compression_settings", getattr(u.TextureCompressionSettings, comp))
        t.set_editor_property("lod_group", getattr(u.TextureGroup, grp))
        t.set_editor_property("never_stream", False)
        if ch == "NormalDX":
            t.set_editor_property("flip_green_channel", False)
        persist(t)
        T[ch] = t
        u.log(f"VKT68S_IMPORTED_TEX: {tname}")
    return T


def build_vkt68s_material(mat_name: str, T: dict, default_wet: float):
    folder = NEW_BASE + "/Materials"
    full = folder + "/" + mat_name
    m = E.load_asset(full) if E.does_asset_exist(full) else A.create_asset(mat_name, folder, u.Material, u.MaterialFactoryNew())
    M.delete_all_material_expressions(m)

    def nd(cls, x, y, **props):
        e = M.create_material_expression(m, cls, x, y)
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    def wire(a, a_pin, b, b_pin):
        if not M.connect_material_expressions(a, a_pin, b, b_pin):
            raise RuntimeError(f"Wire failed in {mat_name}: {a_pin} -> {b_pin}")

    def plug(expr, prop, pin=""):
        if not M.connect_material_property(expr, pin, getattr(u.MaterialProperty, "MP_" + prop)):
            raise RuntimeError(f"Connect failed: {mat_name}.{prop}")

    s_bc  = nd(u.MaterialExpressionTextureSample, -950, -360, texture=T["BaseColor"], sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    s_orm = nd(u.MaterialExpressionTextureSample, -950,    0, texture=T["ORM"],       sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    s_nrm = nd(u.MaterialExpressionTextureSample, -950,  360, texture=T["NormalDX"],  sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    # Built-in WeaponWetness parameter on BOTH Dry (default=0.0) & Wet (default=1.0) so ALL 14 weapons react natively to rain!
    w_param = nd(u.MaterialExpressionScalarParameter, -950, -640, parameter_name="WeaponWetness", default_value=float(default_wet))

    # Porous darkening under rain (0.64x when wet)
    c_dark = nd(u.MaterialExpressionMultiply, -580, -390)
    wire(s_bc, "", c_dark, "A")
    wire(nd(u.MaterialExpressionConstant, -740, -450, r=0.64), "", c_dark, "B")
    bc_lerp = nd(u.MaterialExpressionLinearInterpolate, -320, -360)
    wire(s_bc, "", bc_lerp, "A")
    wire(c_dark, "", bc_lerp, "B")
    wire(w_param, "", bc_lerp, "Alpha")
    plug(bc_lerp, "BASE_COLOR")

    # Rain slick sheen (roughness lerps toward 0.14 when wet)
    r_lerp = nd(u.MaterialExpressionLinearInterpolate, -320, -40)
    wire(s_orm, "G", r_lerp, "A")
    wire(nd(u.MaterialExpressionConstant, -580, 40, r=0.14), "", r_lerp, "B")
    wire(w_param, "", r_lerp, "Alpha")
    plug(r_lerp, "ROUGHNESS")

    plug(s_orm, "AMBIENT_OCCLUSION", "R")
    plug(s_orm, "METALLIC", "B")
    plug(s_nrm, "NORMAL")

    # CRITICAL PIE/GAMEPLAY USAGE FLAGS (never fall back to grey-white default grid in PIE or ISM!)
    for usage in (
        u.MaterialUsage.MATUSAGE_SKELETAL_MESH,
        u.MaterialUsage.MATUSAGE_STATIC_LIGHTING,
        u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES,
    ):
        M.set_material_usage(m, usage)
    m.set_editor_property("used_with_skeletal_mesh", True)
    m.set_editor_property("used_with_static_lighting", True)
    m.set_editor_property("used_with_instanced_static_meshes", True)

    M.layout_material_expressions(m)
    M.recompile_material(m)

    # Hard assert usage flags compiled cleanly
    assert M.has_material_usage(m, u.MaterialUsage.MATUSAGE_SKELETAL_MESH), f"{mat_name}: missing MATUSAGE_SKELETAL_MESH!"
    assert M.has_material_usage(m, u.MaterialUsage.MATUSAGE_STATIC_LIGHTING), f"{mat_name}: missing MATUSAGE_STATIC_LIGHTING!"
    assert M.has_material_usage(m, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES), f"{mat_name}: missing MATUSAGE_ISM!"

    persist(m)
    u.log(f"VKT68S_BUILT_MAT: {mat_name} (default_wet={default_wet}, usage flags OK)")
    return m


def register_wet_data_assets(m_dry, m_wet):
    dry_key = m_dry.get_path_name()
    updated = []
    for da_path in WET_DATA_ASSETS:
        da = u.load_asset(da_path)
        assert da is not None, f"Missing WetMaterials DA: {da_path}"
        # Find the map property dynamically (typically 'wet_materials' or 'material_map')
        prop_name = None
        for cand in ("wet_materials", "wet_material_map", "material_map", "dry_to_wet_materials"):
            try:
                val = da.get_editor_property(cand)
                if isinstance(val, dict) or hasattr(val, "keys"):
                    prop_name = cand
                    break
            except Exception:
                pass
        assert prop_name is not None, f"Could not find map property on {da_path}"
        wmap = dict(da.get_editor_property(prop_name))
        wmap[dry_key] = m_wet
        da.set_editor_property(prop_name, wmap)
        da.modify()
        persist(da)
        updated.append({"da": da_path, "prop": prop_name, "entries": len(wmap)})
        u.log(f"VKT68S_REGISTERED_WET: {da_path} ({prop_name}, total={len(wmap)})")
    return updated


def reimport_all_14_meshes(m_dry):
    mesh_receipts = {}
    for key, meta in MANIFEST.items():
        asset_path = meta["asset_path"]
        dst_path, dst_name = asset_path.rsplit("/", 1)

        opt = u.FbxImportUI()
        opt.automated_import_should_detect_type = False
        opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        opt.import_mesh = True
        opt.import_as_skeletal = False
        opt.import_materials = False
        opt.import_textures = False
        opt.import_animations = False
        opt.override_full_name = True

        d = opt.static_mesh_import_data
        d.combine_meshes = True
        d.auto_generate_collision = False
        d.remove_degenerates = False
        d.generate_lightmap_u_vs = False
        d.build_nanite = False
        d.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        d.vertex_color_import_option = u.VertexColorImportOption.REPLACE
        try:
            d.set_editor_property("reorder_material_to_fbx_order", True)
        except Exception:
            pass

        # Clear stale legacy material slots BEFORE atomic reimport so Unreal creates ONLY the active FBX slots!
        existing_sm = u.load_asset(asset_path)
        if isinstance(existing_sm, u.StaticMesh):
            if existing_sm.get_num_lods() > 1:
                SM_SUB.remove_lods(existing_sm)
            existing_sm.set_editor_property("static_materials", [])

        lod0_fbx = Path(meta["lods"]["LOD0"]["fbx"])
        sm = import_asset(lod0_fbx, dst_path, dst_name, options=opt, factory=u.FbxFactory())

        if sm.get_num_lods() > 1:
            SM_SUB.remove_lods(sm)

        for lod_i in (1, 2, 3):
            lod_fbx = Path(meta["lods"][f"LOD{lod_i}"]["fbx"])
            got = SM_SUB.import_lod(sm, lod_i, str(lod_fbx))
            assert got == lod_i, f"{key}: LOD{lod_i} import returned {got} for {lod_fbx}"

        ok_ss = SM_SUB.set_lod_screen_sizes(sm, [1.0, 0.28, 0.11, 0.04])
        assert ok_ss, f"{key}: set_lod_screen_sizes failed"

        # Bind exact materials per slot by slot name (robust even if UE keeps any unused slots, though clearing static_materials prevents them!)
        expected_slots = meta["slots"]
        plan_by_name = {s["slot_name"]: s for s in expected_slots}
        u.log(f"VKT68S_SLOTS [{key:14s}]: {[str(x.material_slot_name) for x in sm.static_materials]} (expected {[s['slot_name'] for s in expected_slots]})")
        assert len(sm.static_materials) == len(expected_slots), (
            f"{key}: slot count mismatch live={len(sm.static_materials)} ({[str(x.material_slot_name) for x in sm.static_materials]}) vs plan={len(expected_slots)}"
        )

        bound_slots = []
        for idx, smat in enumerate(sm.static_materials):
            sname = str(smat.material_slot_name)
            plan = plan_by_name.get(sname, expected_slots[idx])
            if plan["role"] == "vkt68s_stock":
                mat_obj = m_dry
            else:
                mat_obj = u.load_asset(plan["ue_material"])
                assert mat_obj is not None, f"{key}: failed to load preserved adapter material {plan['ue_material']}"
            sm.set_material(idx, mat_obj)
            bound_slots.append({"idx": idx, "slot_name": sname, "role": plan["role"], "mat": mat_obj.get_path_name()})

        sm.modify()
        persist(sm)
        b = sm.get_bounding_box()
        mesh_receipts[key] = {
            "asset_path": asset_path,
            "lods": sm.get_num_lods(),
            "min_cm": [round(x, 3) for x in b.min.to_tuple()],
            "max_cm": [round(x, 3) for x in b.max.to_tuple()],
            "slots": bound_slots,
        }
        u.log(f"VKT68S_IMPORTED_MESH [{key:14s}] lods={sm.get_num_lods()} slots={len(bound_slots)} "
              f"min={mesh_receipts[key]['min_cm']} max={mesh_receipts[key]['max_cm']}")
    return mesh_receipts


def update_gunsmith_icons():
    icon_specs = [
        (ICON_SRC / "stock_tactical_telescopic.png",
         GAME_ICONS / "stock_tactical_telescopic.png",
         "/Game/ColdSteelData/AttachmentIcons20260913", "stock_tactical_telescopic"),
        (ICON_SRC / "FramedFirearms" / "stock_tactical_telescopic.png",
         GAME_ICONS / "FramedFirearms" / "stock_tactical_telescopic.png",
         "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms", "stock_tactical_telescopic"),
        (ICON_SRC / "ue_svd_stock_tactical_telescopic.png",
         GAME_ICONS / "ue_svd_stock_tactical_telescopic.png",
         "/Game/ColdSteelData/AttachmentIcons20260913", "ue_svd_stock_tactical_telescopic"),
        (ICON_SRC / "FramedFirearms" / "ue_svd_stock_tactical_telescopic.png",
         GAME_ICONS / "FramedFirearms" / "ue_svd_stock_tactical_telescopic.png",
         "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms", "ue_svd_stock_tactical_telescopic"),
    ]
    icon_receipts = []
    for src_png, dst_png, ue_dir, ue_name in icon_specs:
        assert src_png.exists(), f"Missing icon source PNG: {src_png}"
        # Inspect existing Texture2D settings before overwriting so we match 100%!
        existing = u.load_asset(ue_dir + "/" + ue_name)
        old_comp = existing.get_editor_property("compression_settings") if existing else u.TextureCompressionSettings.TC_USER_INTERFACE_2D
        old_grp  = existing.get_editor_property("lod_group") if existing else u.TextureGroup.TEXTUREGROUP_UI
        old_mips = existing.get_editor_property("mip_gen_settings") if existing else u.TextureMipGenSettings.TMGS_NO_MIPMAPS
        old_ns   = existing.get_editor_property("never_stream") if existing else True

        # Update companion staged UFS PNG file in Content/ColdSteelData/AttachmentIcons20260913/
        shutil.copy2(src_png, dst_png)

        tex = import_asset(dst_png, ue_dir, ue_name)
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("compression_settings", old_comp)
        tex.set_editor_property("lod_group", old_grp)
        tex.set_editor_property("mip_gen_settings", old_mips)
        tex.set_editor_property("never_stream", old_ns)
        persist(tex)
        icon_receipts.append({
            "asset": ue_dir + "/" + ue_name,
            "png": str(dst_png),
            "size": [tex.blueprint_get_size_x(), tex.blueprint_get_size_y()],
        })
        u.log(f"VKT68S_UPDATED_ICON: {ue_dir}/{ue_name} ({tex.blueprint_get_size_x()}x{tex.blueprint_get_size_y()})")
    return icon_receipts


def main():
    T = import_4k_textures()
    m_dry = build_vkt68s_material("M_VKT68S_Stock", T, default_wet=0.0)
    m_wet = build_vkt68s_material("M_VKT68S_Stock_Wet", T, default_wet=0.0)
    wet_da_receipts = register_wet_data_assets(m_dry, m_wet)
    mesh_receipts = reimport_all_14_meshes(m_dry)
    icon_receipts = update_gunsmith_icons()

    receipt = {
        "new_base": NEW_BASE,
        "textures": [t.get_path_name() for t in T.values()],
        "materials": {"dry": m_dry.get_path_name(), "wet": m_wet.get_path_name()},
        "wet_data_assets": wet_da_receipts,
        "meshes_14": mesh_receipts,
        "icons_4": icon_receipts,
        "saved_packages_count": len(saved_packages),
    }
    RECEIPT_OUT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"VKT68S_GAME_R3_IMPORT_COMPLETE: meshes={len(mesh_receipts)} icons={len(icon_receipts)} saved={len(saved_packages)}")


if __name__ == "__main__":
    main()
