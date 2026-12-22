"""Headless UE 5.8 Importer for FPSGAME Potions V2 (Waist-Band + Progressive 3D Hardware).

Run via:
  UnrealEditor-Cmd.exe D:/FPS3D/FPSGAME/FPSGAME.uproject -NullRHI -unattended -nop4 -nosplash
    -run=pythonscript -script=D:/FPS3D/FPSGAME/Tools/AlchemyWorkbench/import_potion_waistband_v2_ue5.py
"""
import json
from pathlib import Path
import unreal as u

SRC_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/PotionTiersV2_20261220")
RECEIPT_PATH = Path(r"F:/FPSGAMEData/ArtProduction/PotionModelUpgrade20261220/ue_import_receipt.json")
RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)

MANIFEST = json.loads((SRC_ROOT / "manifest_v2.json").read_text(encoding="utf-8"))
TEX_MANIFEST = json.loads((SRC_ROOT / "textures_manifest.json").read_text(encoding="utf-8"))

DEST = "/Game/Items/Consumables/PotionTiersV1"
DEST_MAT = DEST + "/Materials"
DEST_TEX = DEST + "/Textures"

TOOLS = u.AssetToolsHelpers.get_asset_tools()
LIB = u.MaterialEditingLibrary
EAL = u.EditorAssetLibrary

RECEIPT = {
    "revision": "V2_WaistBand_20261220",
    "textures": {},
    "materials": {},
    "meshes": {},
    "saved": False,
}


def save_asset(asset):
    if not EAL.save_loaded_asset(asset):
        raise RuntimeError("Save failed: " + asset.get_path_name())


def import_tex(src_file: str, name: str, kind: str):
    path = f"{DEST_TEX}/{name}"
    task = u.AssetImportTask()
    task.filename = src_file
    task.destination_path = DEST_TEX
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    TOOLS.import_asset_tasks([task])
    tex = u.load_asset(path)
    if not isinstance(tex, u.Texture2D):
        raise RuntimeError(f"Texture import failed: {path}")
    if kind == "BC":
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
    elif kind == "ORM":
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
    elif kind == "N":
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("flip_green_channel", False)
    tex.set_editor_property("max_texture_size", 1024)
    save_asset(tex)
    RECEIPT["textures"][name] = tex.get_path_name()
    return tex


def create_or_rebuild_master(name: str):
    path = f"{DEST_MAT}/{name}"
    mat = u.load_asset(path)
    if not mat:
        mat = TOOLS.create_asset(name, DEST_MAT, u.Material, u.MaterialFactoryNew())
    LIB.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    return mat


def build_label_master(default_bc, default_orm, default_nrm):
    mat = create_or_rebuild_master("M_Potion_Label")

    p_bc = LIB.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -420, -240)
    p_bc.set_editor_property("parameter_name", "BaseColorTex")
    p_bc.set_editor_property("texture", default_bc)
    p_bc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    LIB.connect_material_property(p_bc, "RGB", u.MaterialProperty.MP_BASE_COLOR)

    p_orm = LIB.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -420, 40)
    p_orm.set_editor_property("parameter_name", "OrmTex")
    p_orm.set_editor_property("texture", default_orm)
    p_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    LIB.connect_material_property(p_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    LIB.connect_material_property(p_orm, "G", u.MaterialProperty.MP_ROUGHNESS)
    LIB.connect_material_property(p_orm, "B", u.MaterialProperty.MP_METALLIC)

    p_nrm = LIB.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -420, 320)
    p_nrm.set_editor_property("parameter_name", "NormalTex")
    p_nrm.set_editor_property("texture", default_nrm)
    p_nrm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    LIB.connect_material_property(p_nrm, "RGB", u.MaterialProperty.MP_NORMAL)

    LIB.recompile_material(mat)
    save_asset(mat)
    RECEIPT["materials"][mat.get_name()] = mat.get_path_name()
    return mat


def build_twine_master():
    mat = create_or_rebuild_master("M_Potion_Twine")
    col = LIB.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -360, -160)
    col.constant = u.LinearColor(0.24, 0.16, 0.085, 1.0)
    LIB.connect_material_property(col, "", u.MaterialProperty.MP_BASE_COLOR)

    rgh = LIB.create_material_expression(mat, u.MaterialExpressionConstant, -260, 40)
    rgh.r = 0.88
    LIB.connect_material_property(rgh, "", u.MaterialProperty.MP_ROUGHNESS)

    met = LIB.create_material_expression(mat, u.MaterialExpressionConstant, -260, 140)
    met.r = 0.0
    LIB.connect_material_property(met, "", u.MaterialProperty.MP_METALLIC)

    LIB.recompile_material(mat)
    save_asset(mat)
    RECEIPT["materials"][mat.get_name()] = mat.get_path_name()
    return mat


def build_trim_master():
    mat = create_or_rebuild_master("M_Potion_Trim")
    c = LIB.create_material_expression(mat, u.MaterialExpressionVectorParameter, -360, -160)
    c.set_editor_property("parameter_name", "TrimColor")
    c.set_editor_property("default_value", u.LinearColor(0.48, 0.31, 0.14, 1.0))
    LIB.connect_material_property(c, "", u.MaterialProperty.MP_BASE_COLOR)

    r = LIB.create_material_expression(mat, u.MaterialExpressionScalarParameter, -360, 40)
    r.set_editor_property("parameter_name", "TrimRoughness")
    r.set_editor_property("default_value", 0.25)
    LIB.connect_material_property(r, "", u.MaterialProperty.MP_ROUGHNESS)

    m = LIB.create_material_expression(mat, u.MaterialExpressionConstant, -260, 160)
    m.r = 1.0
    LIB.connect_material_property(m, "", u.MaterialProperty.MP_METALLIC)

    LIB.recompile_material(mat)
    save_asset(mat)
    RECEIPT["materials"][mat.get_name()] = mat.get_path_name()
    return mat


def build_wax_master():
    mat = create_or_rebuild_master("M_Potion_Wax")
    c = LIB.create_material_expression(mat, u.MaterialExpressionVectorParameter, -360, -160)
    c.set_editor_property("parameter_name", "WaxColor")
    c.set_editor_property("default_value", u.LinearColor(0.44, 0.032, 0.042, 1.0))
    LIB.connect_material_property(c, "", u.MaterialProperty.MP_BASE_COLOR)

    r = LIB.create_material_expression(mat, u.MaterialExpressionScalarParameter, -360, 40)
    r.set_editor_property("parameter_name", "WaxRoughness")
    r.set_editor_property("default_value", 0.34)
    LIB.connect_material_property(r, "", u.MaterialProperty.MP_ROUGHNESS)

    m = LIB.create_material_expression(mat, u.MaterialExpressionConstant, -260, 140)
    m.r = 0.0
    LIB.connect_material_property(m, "", u.MaterialProperty.MP_METALLIC)

    s = LIB.create_material_expression(mat, u.MaterialExpressionConstant, -260, 220)
    s.r = 0.55
    LIB.connect_material_property(s, "", u.MaterialProperty.MP_SPECULAR)

    LIB.recompile_material(mat)
    save_asset(mat)
    RECEIPT["materials"][mat.get_name()] = mat.get_path_name()
    return mat


def create_or_update_mi(name: str, parent):
    path = f"{DEST_MAT}/{name}"
    mi = u.load_asset(path)
    if not mi:
        mi = TOOLS.create_asset(name, DEST_MAT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    LIB.set_material_instance_parent(mi, parent)
    return mi


def main():
    # 1. Import all 33 waist-band PBR textures (11 x BC/ORM/Normal)
    tex_sets = {}
    for ue_key, info in TEX_MANIFEST.items():
        bc = import_tex(info["bc"], f"T_PotionLabel_{ue_key}_BC", "BC")
        orm = import_tex(info["orm"], f"T_PotionLabel_{ue_key}_ORM", "ORM")
        nrm = import_tex(info["normal"], f"T_PotionLabel_{ue_key}_N", "N")
        tex_sets[ue_key] = (bc, orm, nrm)

    # 2. Build 4 clean master materials + lightweight instances
    def_bc, def_orm, def_nrm = tex_sets["HpT1"]
    m_label = build_label_master(def_bc, def_orm, def_nrm)
    m_twine = build_twine_master()
    m_trim = build_trim_master()
    m_wax = build_wax_master()

    label_mis = {}
    for ue_key, (bc, orm, nrm) in tex_sets.items():
        mi = create_or_update_mi(f"MI_Potion_Label_{ue_key}", m_label)
        LIB.set_material_instance_texture_parameter_value(mi, "BaseColorTex", bc)
        LIB.set_material_instance_texture_parameter_value(mi, "OrmTex", orm)
        LIB.set_material_instance_texture_parameter_value(mi, "NormalTex", nrm)
        LIB.update_material_instance(mi)
        save_asset(mi)
        label_mis[ue_key] = mi
        RECEIPT["materials"][mi.get_name()] = mi.get_path_name()

    mi_bronze = create_or_update_mi("MI_Potion_Trim_Bronze", m_trim)
    LIB.set_material_instance_vector_parameter_value(mi_bronze, "TrimColor", u.LinearColor(0.48, 0.31, 0.14, 1.0))
    LIB.set_material_instance_scalar_parameter_value(mi_bronze, "TrimRoughness", 0.25)
    LIB.update_material_instance(mi_bronze)
    save_asset(mi_bronze)
    RECEIPT["materials"][mi_bronze.get_name()] = mi_bronze.get_path_name()

    mi_copper = create_or_update_mi("MI_Potion_Trim_Copper", m_trim)
    LIB.set_material_instance_vector_parameter_value(mi_copper, "TrimColor", u.LinearColor(0.66, 0.35, 0.16, 1.0))
    LIB.set_material_instance_scalar_parameter_value(mi_copper, "TrimRoughness", 0.22)
    LIB.update_material_instance(mi_copper)
    save_asset(mi_copper)
    RECEIPT["materials"][mi_copper.get_name()] = mi_copper.get_path_name()

    mi_wax_crimson = create_or_update_mi("MI_Potion_Wax_Crimson", m_wax)
    LIB.set_material_instance_vector_parameter_value(mi_wax_crimson, "WaxColor", u.LinearColor(0.44, 0.032, 0.042, 1.0))
    LIB.update_material_instance(mi_wax_crimson)
    save_asset(mi_wax_crimson)
    RECEIPT["materials"][mi_wax_crimson.get_name()] = mi_wax_crimson.get_path_name()

    mi_wax_cobalt = create_or_update_mi("MI_Potion_Wax_Cobalt", m_wax)
    LIB.set_material_instance_vector_parameter_value(mi_wax_cobalt, "WaxColor", u.LinearColor(0.032, 0.12, 0.42, 1.0))
    LIB.update_material_instance(mi_wax_cobalt)
    save_asset(mi_wax_cobalt)
    RECEIPT["materials"][mi_wax_cobalt.get_name()] = mi_wax_cobalt.get_path_name()

    # Load existing shared potion materials
    shared_mats = {
        "Glass":  u.load_asset(f"{DEST_MAT}/M_Potion_Glass"),
        "Liquid": u.load_asset(f"{DEST_MAT}/MI_Potion_Health"),
        "Cork":   u.load_asset(f"{DEST_MAT}/M_Potion_Cork"),
        "Pewter": u.load_asset(f"{DEST_MAT}/M_Potion_Pewter"),
        "Silver": u.load_asset(f"{DEST_MAT}/M_Potion_Silver"),
        "Brass":  u.load_asset(f"{DEST_MAT}/M_Potion_Brass"),
        "Twine":  m_twine,
        "Trim":   mi_bronze,
        "Wax":    mi_wax_crimson,
    }
    mi_purify_liq = u.load_asset(f"{DEST_MAT}/MI_Potion_Purify")
    for k, v in shared_mats.items():
        if v is None:
            raise RuntimeError(f"Missing existing material for slot {k}")

    tier_default_label = {
        "Common":  label_mis["HpT1"],
        "Medium":  label_mis["HpT2"],
        "High":    label_mis["HpT3"],
        "Special": label_mis["HpT4"],
        "Purify":  label_mis["Purify"],
    }

    # 3. Re-import upgraded multi-LOD meshes (preserving exact paths, UCX collision, Nanite=False)
    for tier_name, tier_data in MANIFEST["tiers"].items():
        for part_name, pinfo in tier_data["parts"].items():
            mesh_name = pinfo["name"]
            mesh_path = f"{DEST}/{mesh_name}"
            opts = u.FbxImportUI()
            opts.import_mesh = True
            opts.import_as_skeletal = False
            opts.import_materials = False
            opts.import_textures = False
            opts.automated_import_should_detect_type = False
            opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH

            imp = opts.static_mesh_import_data
            imp.combine_meshes = False
            imp.import_mesh_lo_ds = True
            imp.auto_generate_collision = False
            imp.one_convex_hull_per_ucx = True
            imp.generate_lightmap_u_vs = False
            imp.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

            task = u.AssetImportTask()
            task.filename = pinfo["file"]
            task.destination_path = DEST
            task.destination_name = mesh_name
            task.automated = True
            task.replace_existing = True
            task.save = False
            task.options = opts

            TOOLS.import_asset_tasks([task])
            mesh = u.load_asset(mesh_path)
            if not isinstance(mesh, u.StaticMesh):
                raise RuntimeError(f"StaticMesh import failed: {mesh_path}")

            # Assign materials cleanly by slot name
            slot_names = []
            for idx, slot in enumerate(mesh.static_materials):
                sname = str(slot.material_slot_name)
                slot_names.append(sname)
                if sname == "Label":
                    mesh.set_material(idx, tier_default_label[tier_name])
                elif sname == "Liquid" and tier_name == "Purify" and mi_purify_liq:
                    mesh.set_material(idx, mi_purify_liq)
                elif sname in shared_mats:
                    mesh.set_material(idx, shared_mats[sname])
                else:
                    raise RuntimeError(f"Unknown material slot '{sname}' on {mesh_name}")

            # Non-Nanite (translucent glass shell + compact 3-LOD prop)
            nanite = mesh.get_editor_property("nanite_settings")
            nanite.enabled = False
            mesh.set_editor_property("nanite_settings", nanite)

            # Configure explicit LOD screen sizes for smooth handheld/world transitions
            try:
                sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
                if sub and mesh.get_num_lods() >= 3:
                    sub.set_lod_screen_sizes(mesh, [1.0, 0.25, 0.10])
            except Exception as exc:
                u.log_warning(f"LOD screen size note for {mesh_name}: {exc}")

            save_asset(mesh)
            RECEIPT["meshes"][mesh_name] = {
                "asset": mesh.get_path_name(),
                "lods": mesh.get_num_lods(),
                "slots": slot_names,
                "lods_tris": pinfo["lods_tris"],
            }
            u.log(f"IMPORTED_POTION_V2 {mesh_name} lods={mesh.get_num_lods()} slots={slot_names}")

    RECEIPT["saved"] = True
    RECEIPT_PATH.write_text(json.dumps(RECEIPT, indent=2), encoding="utf-8")
    u.log(f"POTION_V2_IMPORT_SUCCESS meshes={len(RECEIPT['meshes'])} mats={len(RECEIPT['materials'])} tex={len(RECEIPT['textures'])}")


main()
