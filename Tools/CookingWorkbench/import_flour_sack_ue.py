"""UE 5.8 Headless Importer — Milled Flour Sack (SM_Ingredient_Flour, V2 Fine Linen Cloth Craftsmanship).

Follows glove-clothing-surface-production.md & BanditMarksmanSet20261209/import_bm_set_ue.py:
  - Imports into /Game/Building/CookingWorkbench20261207/{Textures,Materials,Props} (already AlwaysCook in DefaultGame.ini):
      * T_Cook_FlourSack_BC        (2K sRGB, TC_DEFAULT, TMGS_SHARPEN2, NeverStream=False)
      * T_Cook_FlourSack_N         (2K Linear DX Normal, TC_NORMALMAP, flip_green=False, TMGS_SHARPEN2, NeverStream=False)
      * T_Cook_FlourSack_ORM       (2K Linear Masks, TC_MASKS, TMGS_SHARPEN2, NeverStream=False)
      * T_Cook_FlourWeaveDetail_N  (512^2 seamless flax micro-weave normal, TC_NORMALMAP, TMGS_SHARPEN2, NeverStream=False)
  - Material M_Cook_FlourSack (SM6, MSM_DEFAULT_LIT, 0 compile errors):
      * Grounded matte cloth Specular = 0.14 (zero waxy sheen!)
      * Energy-conserving Fresnel microfiber linen grazing fuzz (Lerp(BC, warm_flax, Fresnel(3.8)*0.115*cloth_mask))
      * Cloth-masked tiled micro-linen detail normal blended via UE5 BlendAngleCorrectedNormals (RNM)
      * Clamped organic matte Roughness [0.76, 0.98] from ORM.G, AO from ORM.R, Metallic = 0.0
  - 3-LOD Non-Nanite StaticMesh (KBoxElem + CTF_USE_SIMPLE_AND_COMPLEX, 0 tangent warnings): SM_Ingredient_Flour
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
import unreal as u

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

import import_cooking_props_ue as base_imp

SRC_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/CookingWorkbench/FlourSack20261209")
MANIFEST_PATH = SRC_ROOT / "Export" / "flour_sack_manifest.json"
TEX_SRC_DIR = SRC_ROOT / "Textures"
RECEIPT_OUT = Path(r"F:/FPSGAMEData/ArtProduction/CookingWorkbench20261207/ue_import_flour_sack_receipt.json")

PROPS_DIR = base_imp.PROPS_DIR
MAT_DIR = base_imp.MAT_DIR
TEX_UE_DIR = base_imp.TEX_UE_DIR

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
MEL = u.MaterialEditingLibrary


def import_cloth_texture(src_path: Path, asset_name: str, kind: str):
    """Import PBR texture with exact clothing-SKILL compression, TMGS_SHARPEN2, and NeverStream=False."""
    pkg = f"{TEX_UE_DIR}/{asset_name}"
    task = u.AssetImportTask()
    task.filename = str(src_path)
    task.destination_path = TEX_UE_DIR
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    A.import_asset_tasks([task])

    tx = E.load_asset(pkg)
    if not isinstance(tx, u.Texture2D):
        raise RuntimeError(f"Texture import failed: {pkg}")

    tx.set_editor_property("never_stream", False)
    tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
    if kind == "BC":
        tx.set_editor_property("srgb", True)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
    elif kind == "N":
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        try:
            tx.set_editor_property("flip_green_channel", False)
        except Exception:
            pass
    elif kind == "ORM":
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
    else:
        raise ValueError(f"Unknown kind: {kind}")

    tx.modify()
    E.save_asset(pkg, only_if_is_dirty=False)
    u.log(f"FLOUR_CLOTH_TEX_OK: {pkg} ({kind}, TC={tx.get_editor_property('compression_settings')}, NeverStream=False)")
    return tx


def _node(mat, cls, x, y, **props):
    n = MEL.create_material_expression(mat, cls, int(x), int(y))
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def _wire(src, dst, dst_pin="", src_pin=""):
    ok = MEL.connect_material_expressions(src, src_pin, dst, dst_pin)
    if not ok:
        raise RuntimeError(f"Pin connect failed: {src.get_name()}.{src_pin} -> {dst.get_name()}.{dst_pin}")


def build_flour_sack_material(mat_name: str, t_bc, t_n, t_orm, t_detail_n):
    """SM6 AAA woven-linen material (M_BM_AshWrap/WaxedLinen cloth standard + RNM micro-weave detail normal)."""
    pkg = f"{MAT_DIR}/{mat_name}"
    mat = E.load_asset(pkg) if E.does_asset_exist(pkg) else None
    if not isinstance(mat, u.Material):
        mat = A.create_asset(mat_name, MAT_DIR, u.Material, u.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("use_material_attributes", False)

    uv = _node(mat, u.MaterialExpressionTextureCoordinate, -1180, 0)

    s_bc = _node(mat, u.MaterialExpressionTextureSample, -820, -280, texture=t_bc, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    s_orm = _node(mat, u.MaterialExpressionTextureSample, -820, 0, texture=t_orm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    s_n = _node(mat, u.MaterialExpressionTextureSample, -820, 260, texture=t_n, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    _wire(uv, s_bc, "UVs")
    _wire(uv, s_orm, "UVs")
    _wire(uv, s_n, "UVs")

    # Cloth-zone mask: 1.0 on linen body/collar (U <= 0.648), smoothly 0.0 on inner flour & rope (U >= 0.656)
    uv_u = _node(mat, u.MaterialExpressionComponentMask, -980, -480, r=True, g=False, b=False, a=False)
    _wire(uv, uv_u)
    c_edge = _node(mat, u.MaterialExpressionConstant, -980, -560, r=0.656)
    u_sub = _node(mat, u.MaterialExpressionSubtract, -820, -520)
    _wire(c_edge, u_sub, "A")
    _wire(uv_u, u_sub, "B")
    u_slope = _node(mat, u.MaterialExpressionMultiply, -680, -520, const_b=125.0)
    _wire(u_sub, u_slope, "A")
    cloth_mask = _node(mat, u.MaterialExpressionSaturate, -540, -520)
    _wire(u_slope, cloth_mask)

    # Energy-conserving Fresnel microfiber linen grazing sheen (exact M_BM_AshWrap/WaxedLinen cloth recipe!)
    fr = _node(mat, u.MaterialExpressionFresnel, -680, -380, exponent=3.8, base_reflect_fraction=0.0)
    fr_s = _node(mat, u.MaterialExpressionMultiply, -520, -380, const_b=0.115)
    _wire(fr, fr_s, "A")
    fr_m = _node(mat, u.MaterialExpressionMultiply, -380, -420)
    _wire(fr_s, fr_m, "A")
    _wire(cloth_mask, fr_m, "B")

    fz_col = _node(mat, u.MaterialExpressionConstant3Vector, -520, -280, constant=u.LinearColor(0.58, 0.54, 0.46, 1.0))
    bc_lerp = _node(mat, u.MaterialExpressionLinearInterpolate, -200, -300)
    _wire(s_bc, bc_lerp, "A", "RGB")
    _wire(fz_col, bc_lerp, "B")
    _wire(fr_m, bc_lerp, "Alpha")

    # Physically square high-frequency micro-linen detail normal (U*14.0, V*8.8), masked strictly to cloth zone!
    det_tile = _node(mat, u.MaterialExpressionConstant2Vector, -1180, 480, r=14.0, g=8.8)
    det_uv = _node(mat, u.MaterialExpressionMultiply, -1000, 460)
    _wire(uv, det_uv, "A")
    _wire(det_tile, det_uv, "B")

    s_det = _node(mat, u.MaterialExpressionTextureSample, -820, 500, texture=t_detail_n, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    _wire(det_uv, s_det, "UVs")

    # Blend detail normal from flat (0,0,1) -> s_det by (0.48 * cloth_mask) so inner flour stays silky smooth!
    det_w = _node(mat, u.MaterialExpressionMultiply, -640, 620, const_b=0.48)
    _wire(cloth_mask, det_w, "A")
    flat_n = _node(mat, u.MaterialExpressionConstant3Vector, -820, 680, constant=u.LinearColor(0.0, 0.0, 1.0, 1.0))
    det_att = _node(mat, u.MaterialExpressionLinearInterpolate, -480, 520)
    _wire(flat_n, det_att, "A")
    _wire(s_det, det_att, "B", "RGB")
    _wire(det_w, det_att, "Alpha")

    # BlendAngleCorrectedNormals (UE5 native RNM normal blend!)
    bacn_fn = u.load_asset("/Engine/Functions/Engine_MaterialFunctions02/Utility/BlendAngleCorrectedNormals.BlendAngleCorrectedNormals")
    if bacn_fn:
        fn_call = _node(mat, u.MaterialExpressionMaterialFunctionCall, -220, 340)
        fn_call.set_material_function(bacn_fn)
        in_names = [str(x) for x in MEL.get_material_expression_input_names(fn_call)]
        u.log(f"BACN_INPUTS: {in_names}")
        _wire(s_n, fn_call, in_names[0], "RGB")
        _wire(det_att, fn_call, in_names[1])
        nrm_out_node, nrm_out_pin = fn_call, ""
    else:
        u.log_warning("BlendAngleCorrectedNormals not found; using s_n directly")
        nrm_out_node, nrm_out_pin = s_n, "RGB"

    # Clamped matte textile Roughness [0.76, 0.98], Specular = 0.14 (zero plastic glare!), Metallic = 0.0
    r_cl = _node(mat, u.MaterialExpressionClamp, -260, 20, min_default=0.76, max_default=0.98)
    r_in_name = str(MEL.get_material_expression_input_names(r_cl)[0])
    _wire(s_orm, r_cl, r_in_name, "G")

    spec_c = _node(mat, u.MaterialExpressionConstant, -260, 140, r=0.14)
    met_c = _node(mat, u.MaterialExpressionConstant, -260, -80, r=0.0)

    MEL.connect_material_property(bc_lerp, "", u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(spec_c, "", u.MaterialProperty.MP_SPECULAR)
    MEL.connect_material_property(s_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(r_cl, "", u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(met_c, "", u.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(nrm_out_node, nrm_out_pin, u.MaterialProperty.MP_NORMAL)

    errs = MEL.recompile_material(mat)
    if errs:
        raise RuntimeError(f"Material compile failed {mat_name}: {errs}")
    E.save_asset(pkg, only_if_is_dirty=False)
    u.log(f"COOK_FLOUR_SACK_MAT_OK: {pkg} (SM6 0 errors, Spec=0.14, RNM DetailN, Cloth Fresnel)")
    return mat


def main():
    for d in (PROPS_DIR, MAT_DIR, TEX_UE_DIR):
        if not E.does_directory_exist(d):
            E.make_directory(d)

    t_bc = import_cloth_texture(TEX_SRC_DIR / "T_Cook_FlourSack_BC.png", "T_Cook_FlourSack_BC", "BC")
    t_n = import_cloth_texture(TEX_SRC_DIR / "T_Cook_FlourSack_N.png", "T_Cook_FlourSack_N", "N")
    t_orm = import_cloth_texture(TEX_SRC_DIR / "T_Cook_FlourSack_ORM.png", "T_Cook_FlourSack_ORM", "ORM")
    t_detail_n = import_cloth_texture(TEX_SRC_DIR / "T_Cook_FlourWeaveDetail_N.png", "T_Cook_FlourWeaveDetail_N", "N")

    m_flour = build_flour_sack_material("M_Cook_FlourSack", t_bc, t_n, t_orm, t_detail_n)
    mat_lib = {"CookFlourSack": m_flour}

    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    results = []
    for name, spec in man["assets"].items():
        results.append(base_imp.import_one_mesh(PROPS_DIR, name, spec["lods"], spec["colliders"], mat_lib, spec.get("slots")))

    RECEIPT_OUT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT_OUT.write_text(json.dumps({
        "version": "V2_FineLinenCloth",
        "imported": results,
        "textures": [
            f"{TEX_UE_DIR}/T_Cook_FlourSack_BC",
            f"{TEX_UE_DIR}/T_Cook_FlourSack_N",
            f"{TEX_UE_DIR}/T_Cook_FlourSack_ORM",
            f"{TEX_UE_DIR}/T_Cook_FlourWeaveDetail_N",
        ],
        "material": f"{MAT_DIR}/M_Cook_FlourSack",
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"FLOUR_SACK_UE_IMPORT_DONE: {RECEIPT_OUT}")


if __name__ == "__main__":
    main()
