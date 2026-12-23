"""Headless UE 5.8 Importer for Hunter & Highland 1x Factory Iron Sights + 2K PBR Materials + All 3 FramedBows Icons.
Follows FPSGAME Attachment 2K/4K PBR & UE 5.8 Non-Nanite 3-LOD Delivery Contracts:
  - Isolated packages:
      /Game/Weapons/BowFactorySights_20261223/Dark/       (SM_DarkBow_HunterIronSight + 3 mats + 3 2K PBR textures)
      /Game/Weapons/BowFactorySights_20261223/WoodSteel/  (SM_WoodSteel_HighlandIronSight + 4 mats + 3 2K PBR textures)
  - All opaque body materials: used_with_static_lighting=True, 2K BaseColor(sRGB) + NormalDX(TC_NORMALMAP) + ORM(TC_MASKS)
  - Both StaticMeshes: Non-Nanite (nanite_settings.enabled=False), 3 explicit LODs [100%/48%/20%], NoCollision, MikkTSpace tangents
  - FramedBows workbench icons for ALL 3 bows (Dark, WoodSteel, Frontier):
      Copies PNGs into Content/ColdSteelData/AttachmentIcons20260913/FramedBows/ (with backup of previous PNGs)
      and imports UE Texture2D assets (TEXTUREGROUP_UI, TC_EDITOR_ICON, TMGS_NO_MIPMAPS, sRGB=True).
  - Writes full readback receipt to F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BowFactorySights_20261223/ue_import_receipt.json
"""
import json
import shutil
from datetime import datetime
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
SRC_BASE = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\BowFactorySights_20261223")
WORK_DIR = ROOT / r"Work\BowFactorySights_20261223"
FRAMED_DST_FS = ROOT / r"Content\ColdSteelData\AttachmentIcons20260913\FramedBows"
FRAMED_DST_UE = "/Game/ColdSteelData/AttachmentIcons20260913/FramedBows"
BACKUP_DIR = WORK_DIR / "Before"
BACKUP_DIR.mkdir(parents=True, exist_ok=True)

PKG_ROOT = "/Game/Weapons/BowFactorySights_20261223"

AT = u.AssetToolsHelpers.get_asset_tools()
EAL = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.Texture 0")


def persist(obj):
    assert EAL.save_loaded_asset(obj, False), f"Failed to save asset: {obj.get_path_name()}"
    return obj


def load_or_create_mat(folder: str, name: str) -> u.Material:
    path = f"{folder}/{name}"
    if EAL.does_asset_exist(path):
        m = u.load_asset(path)
        if m:
            return m
    m = AT.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    assert m is not None, f"Failed to create material {path}"
    return m


def import_pbr_texture(src_png: Path, dst_pkg_dir: str, asset_name: str, kind: str) -> u.Texture2D:
    assert src_png.exists(), f"Missing PBR PNG: {src_png}"
    task = u.AssetImportTask()
    task.filename = str(src_png)
    task.destination_path = dst_pkg_dir
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    AT.import_asset_tasks([task])
    tex = u.load_asset(f"{dst_pkg_dir}/{asset_name}")
    assert tex is not None, f"Failed to load imported texture {dst_pkg_dir}/{asset_name}"

    comp = {
        "BaseColor": u.TextureCompressionSettings.TC_DEFAULT,
        "NormalDX": u.TextureCompressionSettings.TC_NORMALMAP,
        "ORM": u.TextureCompressionSettings.TC_MASKS,
    }[kind]
    tex.set_editor_property("compression_settings", comp)
    tex.set_editor_property("srgb", kind == "BaseColor")
    tex.set_editor_property(
        "lod_group",
        u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP if kind == "NormalDX" else u.TextureGroup.TEXTUREGROUP_WEAPON,
    )
    tex.set_editor_property("max_texture_size", 2048)
    tex.set_editor_property("never_stream", False)
    if kind == "NormalDX":
        tex.set_editor_property("flip_green_channel", False)
    return persist(tex)


def build_pbr_body_mat(folder: str, name: str, textures: dict) -> u.Material:
    m = load_or_create_mat(folder, name)
    MEL.delete_all_material_expressions(m)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("two_sided", False)
    m.set_editor_property("used_with_static_lighting", True)

    def make_sample(tex, sampler_type, x, y):
        node = MEL.create_material_expression(m, u.MaterialExpressionTextureSample, x, y)
        node.set_editor_property("texture", tex)
        node.set_editor_property("sampler_type", sampler_type)
        return node

    s_bc = make_sample(textures["BaseColor"], u.MaterialSamplerType.SAMPLERTYPE_COLOR, -420, -220)
    s_orm = make_sample(textures["ORM"], u.MaterialSamplerType.SAMPLERTYPE_MASKS, -420, 20)
    s_nrm = make_sample(textures["NormalDX"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, -420, 260)

    assert MEL.connect_material_property(s_bc, "RGB", u.MaterialProperty.MP_BASE_COLOR)
    assert MEL.connect_material_property(s_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    assert MEL.connect_material_property(s_orm, "G", u.MaterialProperty.MP_ROUGHNESS)
    assert MEL.connect_material_property(s_orm, "B", u.MaterialProperty.MP_METALLIC)
    assert MEL.connect_material_property(s_nrm, "RGB", u.MaterialProperty.MP_NORMAL)

    MEL.layout_material_expressions(m)
    errs = MEL.recompile_material(m)
    assert not errs, f"Material compile errors in {name}: {errs}"
    return persist(m)


def build_emissive_mat(folder: str, name: str, base_rgb, emis_rgb, strength: float, roughness: float = 0.14) -> u.Material:
    m = load_or_create_mat(folder, name)
    MEL.delete_all_material_expressions(m)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("used_with_static_lighting", True)

    c_base = MEL.create_material_expression(m, u.MaterialExpressionConstant3Vector, -360, -120)
    c_base.set_editor_property("constant", u.LinearColor(base_rgb[0], base_rgb[1], base_rgb[2], 1.0))
    c_em = MEL.create_material_expression(m, u.MaterialExpressionConstant3Vector, -360, 60)
    c_em.set_editor_property("constant", u.LinearColor(emis_rgb[0] * strength, emis_rgb[1] * strength, emis_rgb[2] * strength, 1.0))
    rgh = MEL.create_material_expression(m, u.MaterialExpressionConstant, -260, 220)
    rgh.set_editor_property("r", roughness)

    MEL.connect_material_property(c_base, "", u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(c_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    MEL.layout_material_expressions(m)
    errs = MEL.recompile_material(m)
    assert not errs, f"Material compile errors in {name}: {errs}"
    return persist(m)


def import_sight_mesh(fbx_path: Path, pkg_dir: str, asset_name: str, mats_by_name: dict, tag_val: str) -> dict:
    assert fbx_path.exists(), f"Missing FBX: {fbx_path}"
    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH

    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.generate_lightmap_u_vs = True
    sm_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm_data.build_nanite = False
    sm_data.import_uniform_scale = 1.0

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = pkg_dir
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opts
    task.factory = u.FbxFactory()
    AT.import_asset_tasks([task])

    sm = u.load_asset(f"{pkg_dir}/{asset_name}")
    assert sm is not None, f"Failed to load imported mesh: {pkg_dir}/{asset_name}"

    static_mats = list(sm.get_editor_property("static_materials"))
    bound = []
    for idx, smat in enumerate(static_mats):
        sname = str(smat.material_slot_name)
        target = mats_by_name.get(sname)
        if target is None:
            for k, v in mats_by_name.items():
                if k in sname:
                    target = v
                    break
        assert target is not None, f"Unmatched slot {idx}: {sname} in {asset_name}"
        smat.material_interface = target
        bound.append([idx, sname, target.get_path_name()])
    sm.set_editor_property("static_materials", static_mats)

    # Enforce Non-Nanite + 3 explicit LODs + NoCollision
    ns = sm.get_editor_property("nanite_settings")
    ns.enabled = False
    sm.set_editor_property("nanite_settings", ns)

    lod_opts = u.StaticMeshReductionOptions()
    s0 = u.StaticMeshReductionSettings(); s0.percent_triangles = 1.00; s0.screen_size = 1.00
    s1 = u.StaticMeshReductionSettings(); s1.percent_triangles = 0.48; s1.screen_size = 0.25
    s2 = u.StaticMeshReductionSettings(); s2.percent_triangles = 0.20; s2.screen_size = 0.08
    lod_opts.reduction_settings = [s0, s1, s2]
    lod_opts.auto_compute_lod_screen_size = False
    SM_SUB.set_lods(sm, lod_opts)
    SM_SUB.remove_collisions(sm)

    EAL.set_metadata_tag(sm, "BowFactorySights_20261223", tag_val)
    persist(sm)

    num_lods = int(sm.get_num_lods())
    nanite_on = bool(sm.get_editor_property("nanite_settings").enabled)
    assert num_lods == 3, f"Expected 3 LODs on {asset_name}, got {num_lods}"
    assert not nanite_on, f"Expected Non-Nanite on {asset_name}"
    b = sm.get_bounding_box()
    info = {
        "mesh_path": sm.get_path_name(),
        "num_lods": num_lods,
        "nanite_enabled": nanite_on,
        "bounds_min": [round(float(b.min.x), 3), round(float(b.min.y), 3), round(float(b.min.z), 3)],
        "bounds_max": [round(float(b.max.x), 3), round(float(b.max.y), 3), round(float(b.max.z), 3)],
        "materials": bound,
    }
    print(f"MESH_IMPORT_OK {asset_name}: lods={num_lods} nanite={nanite_on} bounds={info['bounds_min']}..{info['bounds_max']} mats={len(bound)}")
    return info


def import_framed_workbench_icons() -> dict:
    """Copy FramedBows PNGs to Content/ColdSteelData/AttachmentIcons20260913/FramedBows/ and save UE UI Texture2Ds."""
    src_dir = WORK_DIR / "Icons" / "Framed"
    icon_names = [
        "bow_dark_sight_false",
        "bow_woodsteel_sight_false",
        "bow_frontier_compound_sight_false_r4",
    ]
    saved = {}
    for name in icon_names:
        src_png = src_dir / f"{name}.png"
        assert src_png.exists(), f"Missing framed icon PNG: {src_png}"
        dst_png = FRAMED_DST_FS / f"{name}.png"
        if dst_png.exists() and not (BACKUP_DIR / f"{name}.before.png").exists():
            shutil.copy2(dst_png, BACKUP_DIR / f"{name}.before.png")
        shutil.copy2(src_png, dst_png)

        task = u.AssetImportTask()
        task.filename = str(dst_png)
        task.destination_path = FRAMED_DST_UE
        task.destination_name = name
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.save = False
        AT.import_asset_tasks([task])

        tex = u.load_asset(f"{FRAMED_DST_UE}/{name}")
        assert tex is not None, f"Failed to load UI icon texture {FRAMED_DST_UE}/{name}"
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
        tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        tex.set_editor_property("srgb", True)
        persist(tex)
        saved[name] = tex.get_path_name()
        print(f"FRAMED_ICON_IMPORT_OK {name} -> {saved[name]}")
    return saved


def main():
    # 1) Dark Bow (Hunter Longbow)
    dark_pkg = f"{PKG_ROOT}/Dark"
    dark_tex_dir = SRC_BASE / "Dark" / "Textures"
    dark_textures = {
        k: import_pbr_texture(dark_tex_dir / f"T_DarkSight_Body_{k}_2K.png", f"{dark_pkg}/Textures", f"T_DarkSight_Body_{k}_2K", k)
        for k in ("BaseColor", "NormalDX", "ORM")
    }
    dark_mats = {
        "M_DarkSight_Body": build_pbr_body_mat(f"{dark_pkg}/Materials", "M_DarkSight_Body", dark_textures),
        "M_DarkSight_PinMain": build_emissive_mat(f"{dark_pkg}/Materials", "M_DarkSight_PinMain", (1.0, 0.72, 0.22), (1.0, 0.66, 0.16), 2.8, 0.14),
        "M_DarkSight_PinSub": build_emissive_mat(f"{dark_pkg}/Materials", "M_DarkSight_PinSub", (0.22, 0.90, 0.56), (0.20, 0.94, 0.52), 2.0, 0.16),
    }
    dark_mesh = import_sight_mesh(
        SRC_BASE / "Dark" / "SM_DarkBow_HunterIronSight.fbx",
        dark_pkg,
        "SM_DarkBow_HunterIronSight",
        dark_mats,
        "HunterLongbow_1x_FactoryIronSight_2KPBR",
    )

    # 2) WoodSteel Longbow (Highland Longbow)
    ws_pkg = f"{PKG_ROOT}/WoodSteel"
    ws_tex_dir = SRC_BASE / "WoodSteel" / "Textures"
    ws_textures = {
        k: import_pbr_texture(ws_tex_dir / f"T_WoodSteelSight_Body_{k}_2K.png", f"{ws_pkg}/Textures", f"T_WoodSteelSight_Body_{k}_2K", k)
        for k in ("BaseColor", "NormalDX", "ORM")
    }
    ws_mats = {
        "M_WoodSteelSight_Body": build_pbr_body_mat(f"{ws_pkg}/Materials", "M_WoodSteelSight_Body", ws_textures),
        "M_WoodSteelSight_PinGreen": build_emissive_mat(f"{ws_pkg}/Materials", "M_WoodSteelSight_PinGreen", (0.16, 0.96, 0.44), (0.16, 0.98, 0.42), 3.0, 0.14),
        "M_WoodSteelSight_PinAmber": build_emissive_mat(f"{ws_pkg}/Materials", "M_WoodSteelSight_PinAmber", (1.0, 0.66, 0.18), (1.0, 0.62, 0.14), 2.4, 0.16),
        "M_WoodSteelSight_Level": build_emissive_mat(f"{ws_pkg}/Materials", "M_WoodSteelSight_Level", (0.24, 0.90, 0.40), (0.24, 0.94, 0.40), 1.5, 0.12),
    }
    ws_mesh = import_sight_mesh(
        SRC_BASE / "WoodSteel" / "SM_WoodSteel_HighlandIronSight.fbx",
        ws_pkg,
        "SM_WoodSteel_HighlandIronSight",
        ws_mats,
        "HighlandLongbow_1x_FactoryIronSight_2KPBR",
    )

    # 3) FramedBows workbench icons for all 3 bows
    framed_icons = import_framed_workbench_icons()

    receipt = {
        "timestamp": datetime.now().isoformat(),
        "package_root": PKG_ROOT,
        "dark": dark_mesh,
        "woodsteel": ws_mesh,
        "framed_icons": framed_icons,
    }
    (SRC_BASE / "ue_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf8")
    (WORK_DIR / "ue_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf8")
    print("UE_SIGHTS_AND_ICONS_IMPORT_COMPLETE")


if __name__ == "__main__":
    main()
