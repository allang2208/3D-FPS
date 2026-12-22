"""Headless UE 5.8 Importer — 《炼金手记》 V2 Complete Package Set.

Target UE package root: /Game/Building/AlchemyManual20261221/{Textures,Materials,Meshes}
Imports:
  - 15 PBR bookbinding & 3K parchment textures (Cover, Brass, Leather, PageEdges, Ribbon, Paper)
  - 17 lossless hand-drawn Renaissance sepia pen-and-watercolor etchings (T_AlchIllust_*)
  - 11 lossless V2 engraved-waistband potion plates (T_AlchPotion_*)
  - 8 lossless vector architectural decor plates (T_AlchDecor_*)
  - 8 zero-error SM6 materials (Cover, LeatherBinding, Brass, Ribbon, PageEdges, RibbonInteractive, ClaspInteractive, Paper)
  - 3 Non-Nanite static meshes (SM_AlchemyManualV2_Closed [3 LODs + Box Collision], Binding, Bookmarks)
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

SRC_DIR      = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/UI/AlchemyManual20261221")
EXP_DIR      = SRC_DIR / "Export"
TEX_DIR      = Path(r"F:/FPSGAMEData/ArtProduction/AlchemyManual20261221/Textures")
DEST         = "/Game/Building/AlchemyManual20261221"
PAPER_V5_TEX = "/Game/Building/PotionWorkbench20261015/ManualV5/Textures"

A = u.AssetToolsHelpers.get_asset_tools()
E = u.EditorAssetLibrary
L = u.MaterialEditingLibrary

report = {"complete": False, "saved": [], "compile_errors": {}, "meshes": {}}


def save(obj):
    if not E.save_loaded_asset(obj, False):
        raise RuntimeError(f"Save failed: {obj.get_path_name()}")
    report["saved"].append(obj.get_path_name())


def import_tex(name: str, filepath: Path, kind: str, wrap: bool = False, is_ui: bool = False, lossless_mips: bool = False):
    if not filepath.exists():
        raise FileNotFoundError(f"Missing texture source: {filepath}")
    task = u.AssetImportTask()
    task.filename = str(filepath)
    task.destination_path = f"{DEST}/Textures"
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    A.import_asset_tasks([task])
    tex = u.load_asset(f"{DEST}/Textures/{name}")
    if not tex:
        raise RuntimeError(f"Texture import failed: {name} from {filepath}")

    tex.set_editor_property("srgb", kind == "color")
    if kind == "normal":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("flip_green_channel", False)
    elif kind == "mask":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
    elif is_ui or lossless_mips:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
    else:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)

    if lossless_mips:
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD)
        tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN3)
        tex.set_editor_property("filter", u.TextureFilter.TF_TRILINEAR)
        tex.set_editor_property("never_stream", True)
    elif is_ui:
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
        tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        tex.set_editor_property("never_stream", True)
    else:
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD)

    addr = u.TextureAddress.TA_WRAP if wrap else u.TextureAddress.TA_CLAMP
    tex.set_editor_property("address_x", addr)
    tex.set_editor_property("address_y", addr)
    save(tex)
    return tex


def node(mat, kind, **values):
    n = L.create_material_expression(mat, kind)
    for k, v in values.items():
        n.set_editor_property(k, v)
    return n


def wire(a, out_pin, b, in_pin):
    names = [str(x) for x in L.get_material_expression_input_names(b)]
    if in_pin not in names and len(names) == 1:
        in_pin = names[0]
    if not L.connect_material_expressions(a, out_pin, b, in_pin):
        raise RuntimeError(f"Cannot connect {out_pin} -> {in_pin} (avail={names})")


def prop(n, mat_prop, out_pin=""):
    if not L.connect_material_property(n, out_pin, mat_prop):
        raise RuntimeError(f"Cannot connect material property {mat_prop}")


def scalar(mat, val, mat_prop):
    prop(node(mat, u.MaterialExpressionConstant, r=float(val)), mat_prop)


def param(mat, name: str, val: float):
    return node(mat, u.MaterialExpressionScalarParameter, parameter_name=name, default_value=float(val))


def sample_tex(mat, tex, kind: str = "color"):
    mode = {
        "color":  u.MaterialSamplerType.SAMPLERTYPE_COLOR,
        "normal": u.MaterialSamplerType.SAMPLERTYPE_NORMAL,
        "mask":   u.MaterialSamplerType.SAMPLERTYPE_MASKS,
    }[kind]
    return node(mat, u.MaterialExpressionTextureSample, texture=tex, sampler_type=mode)


def custom(mat, code: str, args: list[tuple[str, object]], vector: bool = False):
    inputs = []
    for nm, _ in args:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", nm)
        inputs.append(pin)
    n = node(
        mat, u.MaterialExpressionCustom, code=code, inputs=inputs,
        output_type=(u.CustomMaterialOutputType.CMOT_FLOAT3 if vector else u.CustomMaterialOutputType.CMOT_FLOAT1),
    )
    for nm, expr in args:
        wire(expr, "", n, nm)
    return n


def create_or_clear_mat(name: str):
    path = f"{DEST}/Materials/{name}"
    m = u.load_asset(path) if E.does_asset_exist(path) else A.create_asset(name, f"{DEST}/Materials", u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(m)
    return m


def finish_mat(mat):
    errs = [str(x) for x in L.recompile_material(mat)]
    report["compile_errors"][mat.get_name()] = errs
    if errs:
        raise RuntimeError(f"Material compile errors on {mat.get_name()}: {errs}")
    save(mat)
    return mat


def wire_local_wpo(mat, expr):
    world = node(
        mat, u.MaterialExpressionTransform,
        transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
        transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD,
    )
    wire(expr, "", world, "Input")
    prop(world, u.MaterialProperty.MP_WORLD_POSITION_OFFSET)


def main():
    tex = {}

    # 1. Core PBR & 3K Engraved Parchment Textures
    pbr_specs = [
        ("T_AlchemyManual_Cover_BC",      "color",  False, False),
        ("T_AlchemyManual_Cover_N",       "normal", False, False),
        ("T_AlchemyManual_Cover_ORM",     "mask",   False, False),
        ("T_AlchemyManual_Leather_BC",    "color",  True,  False),
        ("T_AlchemyManual_Leather_N",     "normal", True,  False),
        ("T_AlchemyManual_Leather_ORM",   "mask",   True,  False),
        ("T_AlchemyManual_Brass_BC",      "color",  True,  False),
        ("T_AlchemyManual_Brass_N",       "normal", True,  False),
        ("T_AlchemyManual_Brass_ORM",     "mask",   True,  False),
        ("T_AlchemyManual_PageEdges_BC",  "color",  True,  False),
        ("T_AlchemyManual_PageEdges_N",   "normal", True,  False),
        ("T_AlchemyManual_Ribbon_BC",     "color",  False, True),
        ("T_AlchemyManual_Ribbon_N",      "normal", False, False),
        ("T_AlchemyManual_Ribbon_ORM",    "mask",   False, False),
        ("T_AlchemyManual_Paper",         "color",  False, True),
    ]
    for nm, kind, wrap, is_ui in pbr_specs:
        tex[nm] = import_tex(nm, TEX_DIR / f"{nm}.png", kind, wrap=wrap, is_ui=is_ui)

    # 2. 17 Lossless Renaissance Etchings + 11 V2 Potion Plates + 8 Vector Decor Plates (Power-of-Two -> Sharpen3 Trilinear!)
    lossless_names = [
        "T_AlchIllust_crest",
        "T_AlchIllust_cauldron",
        "T_AlchIllust_alchemy_pure_base_fluid",
        "T_AlchIllust_alchemy_redvein_extract",
        "T_AlchIllust_alchemy_bluemarrow_crystals",
        "T_AlchIllust_alchemy_active_catalyst",
        "T_AlchIllust_alchemy_compound_stabilizer",
        "T_AlchIllust_alchemy_silverleaf_essence",
        "T_AlchIllust_step_pour",
        "T_AlchIllust_step_stir",
        "T_AlchIllust_step_grind",
        "T_AlchIllust_step_heat",
        "T_AlchIllust_step_cool",
        "T_AlchIllust_step_centrifuge",
        "T_AlchIllust_step_bottle",
        "T_AlchIllust_quill",
        "T_AlchIllust_mastery",
        "T_AlchPotion_hp_potion",
        "T_AlchPotion_hp_potion_medium",
        "T_AlchPotion_hp_potion_high",
        "T_AlchPotion_hp_potion_special",
        "T_AlchPotion_mp_potion",
        "T_AlchPotion_mp_potion_medium",
        "T_AlchPotion_mp_potion_high",
        "T_AlchPotion_mp_potion_special",
        "T_AlchPotion_stamina_elixir",
        "T_AlchPotion_purify_elixir",
        "T_AlchPotion_focus_elixir",
        "T_AlchDecor_Alembic",
        "T_AlchDecor_Seal_Emerald",
        "T_AlchDecor_Seal_Crimson",
        "T_AlchDecor_Seal_Cobalt",
        "T_AlchDecor_Astrolabe_HP",
        "T_AlchDecor_Astrolabe_MP",
        "T_AlchDecor_Astrolabe_Elixir",
        "T_AlchDecor_Separator",
    ]
    for nm in lossless_names:
        tex[nm] = import_tex(nm, TEX_DIR / f"{nm}.png", "color", wrap=False, is_ui=False, lossless_mips=True)

    # 3. 8 SM6 Zero-Error Materials
    def build_orm_mat(name: str, bc_k: str, n_k: str, orm_k: str, spec: float = 0.45):
        m = create_or_clear_mat(name)
        prop(sample_tex(m, tex[bc_k], "color"), u.MaterialProperty.MP_BASE_COLOR, "RGB")
        prop(sample_tex(m, tex[n_k], "normal"), u.MaterialProperty.MP_NORMAL, "RGB")
        orm = sample_tex(m, tex[orm_k], "mask")
        prop(orm, u.MaterialProperty.MP_AMBIENT_OCCLUSION, "R")
        prop(orm, u.MaterialProperty.MP_ROUGHNESS, "G")
        prop(orm, u.MaterialProperty.MP_METALLIC, "B")
        scalar(m, spec, u.MaterialProperty.MP_SPECULAR)
        return finish_mat(m)

    m_cover   = build_orm_mat("M_AlchemyManual_Cover",          "T_AlchemyManual_Cover_BC",   "T_AlchemyManual_Cover_N",   "T_AlchemyManual_Cover_ORM",   spec=0.42)
    m_leather = build_orm_mat("M_AlchemyManual_LeatherBinding", "T_AlchemyManual_Leather_BC", "T_AlchemyManual_Leather_N", "T_AlchemyManual_Leather_ORM", spec=0.38)
    m_brass   = build_orm_mat("M_AlchemyManual_Brass",          "T_AlchemyManual_Brass_BC",   "T_AlchemyManual_Brass_N",   "T_AlchemyManual_Brass_ORM",   spec=0.56)
    m_ribbon  = build_orm_mat("M_AlchemyManual_Ribbon",         "T_AlchemyManual_Ribbon_BC",  "T_AlchemyManual_Ribbon_N",  "T_AlchemyManual_Ribbon_ORM",  spec=0.36)

    m_edges = create_or_clear_mat("M_AlchemyManual_PageEdges")
    m_edges.set_editor_property("used_with_skeletal_mesh", True)
    prop(sample_tex(m_edges, tex["T_AlchemyManual_PageEdges_BC"], "color"), u.MaterialProperty.MP_BASE_COLOR, "RGB")
    prop(sample_tex(m_edges, tex["T_AlchemyManual_PageEdges_N"], "normal"), u.MaterialProperty.MP_NORMAL, "RGB")
    scalar(m_edges, 0.84, u.MaterialProperty.MP_ROUGHNESS)
    scalar(m_edges, 0.20, u.MaterialProperty.MP_SPECULAR)
    finish_mat(m_edges)

    for mat_name, is_cloth in [("M_AlchemyManual_RibbonInteractive", True), ("M_AlchemyManual_ClaspInteractive", False)]:
        m = create_or_clear_mat(mat_name)
        pos = node(m, u.MaterialExpressionPreSkinnedPosition)
        lift = custom(
            m, "return float3(0,0,lerp(L,R,step(0,P.x)));",
            [("P", pos), ("L", param(m, "BookmarkLiftLeft", 0.0)), ("R", param(m, "BookmarkLiftRight", 0.0))],
            vector=True,
        )
        wire_local_wpo(m, lift)
        fade = custom(
            m, "return lerp(L,R,step(0,P.x));",
            [("P", pos), ("L", param(m, "BookmarkFadeLeft", 1.0)), ("R", param(m, "BookmarkFadeRight", 1.0))],
            vector=False,
        )
        px_fade = node(m, u.MaterialExpressionVertexInterpolator, desc="Bookmark side fade: vertex to pixel")
        wire(fade, "", px_fade, "Input")

        bc_k  = "T_AlchemyManual_Ribbon_BC"  if is_cloth else "T_AlchemyManual_Brass_BC"
        n_k   = "T_AlchemyManual_Ribbon_N"   if is_cloth else "T_AlchemyManual_Brass_N"
        orm_k = "T_AlchemyManual_Ribbon_ORM" if is_cloth else "T_AlchemyManual_Brass_ORM"

        col = sample_tex(m, tex[bc_k], "color")
        prop(sample_tex(m, tex[n_k], "normal"), u.MaterialProperty.MP_NORMAL, "RGB")
        orm = sample_tex(m, tex[orm_k], "mask")
        prop(orm, u.MaterialProperty.MP_AMBIENT_OCCLUSION, "R")
        prop(orm, u.MaterialProperty.MP_ROUGHNESS, "G")
        prop(orm, u.MaterialProperty.MP_METALLIC, "B")
        scalar(m, 0.36 if is_cloth else 0.56, u.MaterialProperty.MP_SPECULAR)

        tinted = node(m, u.MaterialExpressionMultiply)
        wire(col, "RGB", tinted, "A")
        wire(px_fade, "", tinted, "B")
        prop(tinted, u.MaterialProperty.MP_BASE_COLOR)

        readable = node(m, u.MaterialExpressionMultiply, desc="Bookmark shadow readability fill")
        wire(tinted, "", readable, "A")
        wire(param(m, "BookmarkReadFill", 0.28 if is_cloth else 0.14), "", readable, "B")
        prop(readable, u.MaterialProperty.MP_EMISSIVE_COLOR)
        finish_mat(m)

    # Dynamic Skeletal Leaf Paper Material (M_AlchemyManual_Paper)
    m_paper = create_or_clear_mat("M_AlchemyManual_Paper")
    m_paper.set_editor_property("used_with_skeletal_mesh", True)
    uv = node(m_paper, u.MaterialExpressionTextureCoordinate)
    region = node(m_paper, u.MaterialExpressionVectorParameter, parameter_name="PageOffset", default_value=u.LinearColor(0, 0, 0, 1))
    mask_xy = node(m_paper, u.MaterialExpressionComponentMask, r=True, g=True, b=False, a=False)
    wire(region, "RGB", mask_xy, "Input")
    scale_half = node(m_paper, u.MaterialExpressionConstant2Vector, r=0.5, g=1.0)
    mul_uv = node(m_paper, u.MaterialExpressionMultiply)
    wire(uv, "", mul_uv, "A")
    wire(scale_half, "", mul_uv, "B")
    add_uv = node(m_paper, u.MaterialExpressionAdd)
    wire(mul_uv, "", add_uv, "A")
    wire(mask_xy, "", add_uv, "B")
    page_sample = node(
        m_paper, u.MaterialExpressionTextureSampleParameter2D,
        parameter_name="PageTexture",
        texture=tex["T_AlchemyManual_Paper"],
        sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR,
        mip_value_mode=u.TextureMipValueMode.TMVM_MIP_BIAS,
    )
    wire(add_uv, "", page_sample, "UVs")
    wire(node(m_paper, u.MaterialExpressionConstant, r=-0.5), "", page_sample, "Bias")

    safe_rgb = node(m_paper, u.MaterialExpressionMax, const_b=0.0001)
    wire(page_sample, "RGB", safe_rgb, "A")
    crisp_ink = node(m_paper, u.MaterialExpressionPower, const_exponent=1.08)
    wire(safe_rgb, "", crisp_ink, "Base")
    prop(crisp_ink, u.MaterialProperty.MP_BASE_COLOR)

    p_norm = u.load_asset(f"{PAPER_V5_TEX}/T_ManualPaperNormal")
    p_rgh  = u.load_asset(f"{PAPER_V5_TEX}/T_ManualPaperRoughness")
    if p_norm:
        flat_n = node(m_paper, u.MaterialExpressionConstant3Vector, constant=u.LinearColor(0.0, 0.0, 1.0, 1.0))
        lerp_n = node(m_paper, u.MaterialExpressionLinearInterpolate, const_alpha=0.16)
        wire(flat_n, "", lerp_n, "A")
        wire(sample_tex(m_paper, p_norm, "normal"), "RGB", lerp_n, "B")
        norm_out = node(m_paper, u.MaterialExpressionNormalize)
        wire(lerp_n, "", norm_out, "VectorInput")
        prop(norm_out, u.MaterialProperty.MP_NORMAL)
    if p_rgh:
        lerp_r = node(m_paper, u.MaterialExpressionLinearInterpolate, const_a=0.91, const_b=0.96)
        wire(sample_tex(m_paper, p_rgh, "mask"), "R", lerp_r, "Alpha")
        prop(lerp_r, u.MaterialProperty.MP_ROUGHNESS)
    else:
        scalar(m_paper, 0.94, u.MaterialProperty.MP_ROUGHNESS)
    scalar(m_paper, 0.02, u.MaterialProperty.MP_SPECULAR)

    glow = node(m_paper, u.MaterialExpressionMultiply, const_b=0.22)
    wire(crisp_ink, "", glow, "A")
    prop(glow, u.MaterialProperty.MP_EMISSIVE_COLOR)
    finish_mat(m_paper)

    # 4. Import 3 Static Meshes
    slot_mats = {
        "AlchemyCover":     m_cover,
        "AlchemyPageEdges": m_edges,
        "AlchemyBrass":     m_brass,
        "AlchemyLeather":   m_leather,
        "AlchemyRibbon":    m_ribbon,
        "ManualRibbonV6":   u.load_asset(f"{DEST}/Materials/M_AlchemyManual_RibbonInteractive"),
        "ManualClaspV6":    u.load_asset(f"{DEST}/Materials/M_AlchemyManual_ClaspInteractive"),
    }

    flag = "Interchange.FeatureFlags.Import.FBX"
    prev_flag = u.SystemLibrary.get_console_variable_int_value(flag)
    u.SystemLibrary.execute_console_command(None, f"{flag} 0")
    try:
        opt = u.FbxImportUI()
        opt.automated_import_should_detect_type = False
        opt.import_mesh = True
        opt.import_as_skeletal = False
        opt.import_materials = False
        opt.import_textures = False
        opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        data = opt.static_mesh_import_data
        data.combine_meshes = True
        data.auto_generate_collision = False
        data.convert_scene = True
        data.convert_scene_unit = True
        data.generate_lightmap_u_vs = False
        data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS

        u.load_module("StaticMeshEditor")
        sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)

        for mesh_name in ("SM_AlchemyManualV2_Closed", "SM_AlchemyManualV2_Binding", "SM_AlchemyManualV2_Bookmarks"):
            task = u.AssetImportTask()
            task.filename = str(EXP_DIR / f"{mesh_name}.fbx")
            task.destination_name = mesh_name
            task.destination_path = f"{DEST}/Meshes"
            task.automated = True
            task.replace_existing = True
            task.save = False
            task.options = opt
            A.import_asset_tasks([task])

            mesh = u.load_asset(f"{DEST}/Meshes/{mesh_name}")
            if not mesh:
                raise RuntimeError(f"StaticMesh import failed: {mesh_name}")

            nanite = mesh.get_editor_property("nanite_settings")
            if nanite is not None:
                nanite.enabled = False
                mesh.set_editor_property("nanite_settings", nanite)

            bound = []
            for idx, slot in enumerate(mesh.static_materials):
                key = str(slot.material_slot_name)
                mat = slot_mats.get(key)
                if not mat:
                    raise RuntimeError(f"Unmapped material slot '{key}' on {mesh_name}")
                mesh.set_material(idx, mat)
                bound.append(f"{key}->{mat.get_name()}")

            bld = sm_sub.get_lod_build_settings(mesh, 0)
            bld.use_full_precision_u_vs = True
            bld.generate_lightmap_u_vs = False
            bld.recompute_normals = False
            bld.recompute_tangents = True
            sm_sub.set_lod_build_settings(mesh, 0, bld)

            if mesh_name == "SM_AlchemyManualV2_Closed":
                red_opts = u.StaticMeshReductionOptions()
                red_opts.auto_compute_lod_screen_size = True
                red_opts.reduction_settings = [
                    u.StaticMeshReductionSettings(percent_triangles=1.00, screen_size=1.0),
                    u.StaticMeshReductionSettings(percent_triangles=0.48, screen_size=0.35),
                    u.StaticMeshReductionSettings(percent_triangles=0.22, screen_size=0.14),
                ]
                sm_sub.set_lods(mesh, red_opts)
                sm_sub.remove_collisions(mesh)
                sm_sub.add_simple_collisions(mesh, u.ScriptCollisionShapeType.BOX)
                bs = mesh.get_editor_property("body_setup")
                if bs:
                    bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AND_COMPLEX)
            save(mesh)

            report["meshes"][mesh_name] = {
                "verts": sm_sub.get_number_verts(mesh, 0),
                "slots": bound,
            }

        report["complete"] = True
    finally:
        u.SystemLibrary.execute_console_command(None, f"{flag} {prev_flag}")
        (SRC_DIR / "ue-import-receipt.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    u.log("ALCHEMY_MANUAL_V2_UE_IMPORT_COMPLETE " + json.dumps(report["meshes"], ensure_ascii=False))


if __name__ == "__main__":
    main()
