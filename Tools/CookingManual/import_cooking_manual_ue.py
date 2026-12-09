"""Headless UE 5.8 Importer — Cooking Manual 2K/1K PBR Textures, 16 Culinary Etchings, 8 SM6 Materials & 3 Meshes.

Target UE package root: /Game/Building/CookingManual20261208/{Textures,Materials,Meshes}
Strict SM6 zero-error gate: every material recompiles with 0 errors and saves cleanly.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import unreal as u

SRC_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/UI/CookingManual20261208")
EXP_DIR = SRC_DIR / "Export"
TEX_DIR = Path(r"F:/FPSGAMEData/ArtProduction/CookingManual20261208/Textures")
DEST    = "/Game/Building/CookingManual20261208"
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
        # Our height_to_normal_ue encodes DirectX (+G = bottom, -G = top) directly!
        tex.set_editor_property("flip_green_channel", False)
    elif kind == "mask":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
    elif is_ui or lossless_mips:
        # Uncompressed BGRA8 (TC_EDITOR_ICON): zero DXT block blur on pen-and-ink illustrations & parchment!
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
    else:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)

    if lossless_mips:
        # Power-of-two illustrations (1024 / 512): lossless BGRA8 + Sharpen3 hardware mipmaps so 48-56px icons stay razor-crisp!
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
    clarity_only = os.environ.get("COOK_CLARITY_ONLY", "0") == "1"
    only_filter = [s.strip() for s in os.environ.get("COOK_ONLY_ETCHINGS", "").split(",") if s.strip()]
    # 1. Import Textures (full: 33 total; clarity_only: T_CookingManual_Paper + 18 lossless culinary etchings; only_filter: subset of etchings)
    tex = {}
    if only_filter:
        pass
    elif clarity_only:
        tex["T_CookingManual_Paper"] = import_tex("T_CookingManual_Paper", TEX_DIR / "T_CookingManual_Paper.png", "color", wrap=False, is_ui=True)
    else:
        pbr_specs = [
            ("T_CookingManual_Cover_BC",      "color",  False, False),
            ("T_CookingManual_Cover_N",       "normal", False, False),
            ("T_CookingManual_Cover_ORM",     "mask",   False, False),
            ("T_CookingManual_Leather_BC",    "color",  True,  False),
            ("T_CookingManual_Leather_N",     "normal", True,  False),
            ("T_CookingManual_Leather_ORM",   "mask",   True,  False),
            ("T_CookingManual_Bronze_BC",     "color",  True,  False),
            ("T_CookingManual_Bronze_N",      "normal", True,  False),
            ("T_CookingManual_Bronze_ORM",    "mask",   True,  False),
            ("T_CookingManual_PageEdges_BC",  "color",  True,  False),
            ("T_CookingManual_PageEdges_N",   "normal", True,  False),
            # Equal-density silk bookmarks imported as NoMipmaps UI/Hero for razor-crisp woven gold lettering!
            ("T_CookingManual_Ribbon_BC",     "color",  False, True),
            ("T_CookingManual_Ribbon_N",      "normal", False, False),
            ("T_CookingManual_Ribbon_ORM",    "mask",   False, False),
            ("T_CookingManual_Paper",         "color",  False, True),
        ]
        for nm, kind, wrap, is_ui in pbr_specs:
            tex[nm] = import_tex(nm, TEX_DIR / f"{nm}.png", kind, wrap=wrap, is_ui=is_ui)

    etchings = [
        "T_CookIllust_crest",
        "T_CookIllust_dish_tomato_scrambled_eggs",
        "T_CookIllust_dish_tomato_stir_fry_pork",
        "T_CookIllust_dish_hunter_pot_stew",
        "T_CookIllust_dish_crystal_dumplings",
        "T_CookIllust_flour",
        "T_CookIllust_tomato",
        "T_CookIllust_egg",
        "T_CookIllust_seasoning_oil",
        "T_CookIllust_seasoning_salt",
        "T_CookIllust_raw_meat_chunk",
        "T_CookIllust_potato",
        "T_CookIllust_carrot",
        "T_CookIllust_method_simmer_stew",
        "T_CookIllust_wok",
        "T_CookIllust_cleaver",
        "T_CookIllust_hearth",
        "T_CookIllust_platter",
    ]
    if only_filter:
        etchings = [nm for nm in etchings if nm in only_filter]
    for nm in etchings:
        tex[nm] = import_tex(nm, TEX_DIR / f"{nm}.png", "color", wrap=False, is_ui=False, lossless_mips=True)

    if only_filter:
        report["complete"] = True
        (SRC_DIR / "ue-etchings-import-receipt.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        u.log(f"COOKING_MANUAL_ETCHINGS_IMPORT_COMPLETE saved={len(report['saved'])} items={etchings}")
        return

    # 2. Build SM6 PBR Materials (0 errors!)
    if not clarity_only:
        def build_standard_orm_mat(name: str, bc_k: str, n_k: str, orm_k: str, spec: float = 0.45):
            m = create_or_clear_mat(name)
            prop(sample_tex(m, tex[bc_k], "color"), u.MaterialProperty.MP_BASE_COLOR, "RGB")
            prop(sample_tex(m, tex[n_k], "normal"), u.MaterialProperty.MP_NORMAL, "RGB")
            orm = sample_tex(m, tex[orm_k], "mask")
            prop(orm, u.MaterialProperty.MP_AMBIENT_OCCLUSION, "R")
            prop(orm, u.MaterialProperty.MP_ROUGHNESS, "G")
            prop(orm, u.MaterialProperty.MP_METALLIC, "B")
            scalar(m, spec, u.MaterialProperty.MP_SPECULAR)
            return finish_mat(m)

        m_cover   = build_standard_orm_mat("M_CookingManual_Cover",          "T_CookingManual_Cover_BC",   "T_CookingManual_Cover_N",   "T_CookingManual_Cover_ORM",   spec=0.48)
        m_leather = build_standard_orm_mat("M_CookingManual_LeatherBinding", "T_CookingManual_Leather_BC", "T_CookingManual_Leather_N", "T_CookingManual_Leather_ORM", spec=0.40)
        m_bronze  = build_standard_orm_mat("M_CookingManual_Bronze",         "T_CookingManual_Bronze_BC",  "T_CookingManual_Bronze_N",  "T_CookingManual_Bronze_ORM",  spec=0.55)
        m_ribbon  = build_standard_orm_mat("M_CookingManual_Ribbon",         "T_CookingManual_Ribbon_BC",  "T_CookingManual_Ribbon_N",  "T_CookingManual_Ribbon_ORM",  spec=0.38)

        # Page Edges (Deckled Vellum Stack — ALSO used on skeletal SK_BookLeafTemplate M_BookPages slot!)
        m_edges = create_or_clear_mat("M_CookingManual_PageEdges")
        m_edges.set_editor_property("used_with_skeletal_mesh", True)
        prop(sample_tex(m_edges, tex["T_CookingManual_PageEdges_BC"], "color"), u.MaterialProperty.MP_BASE_COLOR, "RGB")
        prop(sample_tex(m_edges, tex["T_CookingManual_PageEdges_N"], "normal"), u.MaterialProperty.MP_NORMAL, "RGB")
        scalar(m_edges, 0.84, u.MaterialProperty.MP_ROUGHNESS)
        scalar(m_edges, 0.20, u.MaterialProperty.MP_SPECULAR)
        finish_mat(m_edges)

        # Interactive Animated Silk Ribbon & Hammered Bronze Clasp (exact BookmarkLiftLeft/Right & BookmarkFadeLeft/Right!)
        for mat_name, is_cloth in [("M_CookingManual_RibbonInteractive", True), ("M_CookingManual_ClaspInteractive", False)]:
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

            bc_k  = "T_CookingManual_Ribbon_BC"  if is_cloth else "T_CookingManual_Bronze_BC"
            n_k   = "T_CookingManual_Ribbon_N"   if is_cloth else "T_CookingManual_Bronze_N"
            orm_k = "T_CookingManual_Ribbon_ORM" if is_cloth else "T_CookingManual_Bronze_ORM"

            col = sample_tex(m, tex[bc_k], "color")
            prop(sample_tex(m, tex[n_k], "normal"), u.MaterialProperty.MP_NORMAL, "RGB")
            orm = sample_tex(m, tex[orm_k], "mask")
            prop(orm, u.MaterialProperty.MP_AMBIENT_OCCLUSION, "R")
            prop(orm, u.MaterialProperty.MP_ROUGHNESS, "G")
            prop(orm, u.MaterialProperty.MP_METALLIC, "B")
            scalar(m, 0.36 if is_cloth else 0.55, u.MaterialProperty.MP_SPECULAR)

            tinted = node(m, u.MaterialExpressionMultiply)
            wire(col, "RGB", tinted, "A")
            wire(px_fade, "", tinted, "B")
            prop(tinted, u.MaterialProperty.MP_BASE_COLOR)

            readable = node(m, u.MaterialExpressionMultiply, desc="Bookmark shadow readability fill")
            wire(tinted, "", readable, "A")
            wire(param(m, "BookmarkReadFill", 0.28 if is_cloth else 0.14), "", readable, "B")
            prop(readable, u.MaterialProperty.MP_EMISSIVE_COLOR)
            finish_mat(m)

    # Dynamic Page Material (M_CookingManual_Paper: matte archival cotton rag, razor-sharp calligraphy!)
    # CRITICAL: used_with_skeletal_mesh=True required for UPoseableMeshComponent/USkeletalMesh — without it UE5
    # falls back to grey WorldGridMaterial checkerboard! Deliberately NO WPO because native skinning bends leaves.
    m_paper = create_or_clear_mat("M_CookingManual_Paper")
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
        texture=tex["T_CookingManual_Paper"],
        sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR,
        mip_value_mode=u.TextureMipValueMode.TMVM_MIP_BIAS,
    )
    wire(add_uv, "", page_sample, "UVs")
    wire(node(m_paper, u.MaterialExpressionConstant, r=-0.5), "", page_sample, "Bias")

    # Gentle ink-preserving contrast curve (deepens iron-gall ink blacks under ACES Filmic without crushing warm cream!)
    safe_rgb = node(m_paper, u.MaterialExpressionMax, const_b=0.0001)
    wire(page_sample, "RGB", safe_rgb, "A")
    crisp_ink = node(m_paper, u.MaterialExpressionPower, const_exponent=1.08)
    wire(safe_rgb, "", crisp_ink, "Base")
    prop(crisp_ink, u.MaterialProperty.MP_BASE_COLOR)

    # Subtle 16% cotton paper tooth normal (prevents rough bump map from breaking up thin calligraphy & pen lines!)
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
    # Authentic matte cotton paper: Roughness 0.91..0.96, Specular 0.02 (kills milky skybox reflection veil over dark ink!)
    if p_rgh:
        lerp_r = node(m_paper, u.MaterialExpressionLinearInterpolate, const_a=0.91, const_b=0.96)
        wire(sample_tex(m_paper, p_rgh, "mask"), "R", lerp_r, "Alpha")
        prop(lerp_r, u.MaterialProperty.MP_ROUGHNESS)
    else:
        scalar(m_paper, 0.94, u.MaterialProperty.MP_ROUGHNESS)
    scalar(m_paper, 0.02, u.MaterialProperty.MP_SPECULAR)

    # Balanced 0.22 crisp readability fill (pairs with lower studio directional/sky light so 3D page turn shading stays natural
    # while ink & fine watercolor etchings remain print-sharp!)
    glow = node(m_paper, u.MaterialExpressionMultiply, const_b=0.22)
    wire(crisp_ink, "", glow, "A")
    prop(glow, u.MaterialProperty.MP_EMISSIVE_COLOR)
    finish_mat(m_paper)

    if clarity_only:
        report["complete"] = True
        (SRC_DIR / "ue-clarity-import-receipt.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        u.log(f"COOKING_MANUAL_CLARITY_IMPORT_COMPLETE saved={len(report['saved'])} errors={report['compile_errors']}")
        return

    # 3. Import 3 Static Meshes (Non-Nanite, Full-Precision UVs, MikkTSpace Tangents, Explicit Material Bindings!)
    slot_mats = {
        "CookingCover":     m_cover,
        "CookingPageEdges": m_edges,
        "CookingBronze":    m_bronze,
        "CookingLeather":   m_leather,
        "CookingRibbon":    m_ribbon,
        "ManualRibbonV6":   u.load_asset(f"{DEST}/Materials/M_CookingManual_RibbonInteractive"),
        "ManualClaspV6":    u.load_asset(f"{DEST}/Materials/M_CookingManual_ClaspInteractive"),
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

        for mesh_name in ("SM_CookingManual_Closed", "SM_CookingManual_Binding", "SM_CookingManual_Bookmarks"):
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

            # Non-Nanite (clean low-poly <13k tris + skeletal/WPO interactive compatibility)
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

            # World-dropped/tabletop closed manual gets 3 auto LODs + tight KBoxElem simple collision!
            if mesh_name == "SM_CookingManual_Closed":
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

    u.log("COOKING_MANUAL_UE_IMPORT_COMPLETE " + json.dumps(report["meshes"], ensure_ascii=False))


if __name__ == "__main__":
    main()
