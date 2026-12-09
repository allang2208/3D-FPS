"""UE 5.8 Headless Importer — Crystal Steamed Dumplings (SM_Dish_CrystalDumplings & SM_CookingPiece_Dumpling).

Imports into /Game/Building/CookingWorkbench20261207/{Textures,Materials,Props} (already AlwaysCook in DefaultGame.ini)
and /Game/Building/CookingManual20261208/Textures (Cooking Manual sepia etchings):
  - Textures (2K PBR+SSS, NeverStream=False, TMGS_SHARPEN2):
      * T_Cook_CrystalDumpling_BC   (sRGB TC_DEFAULT)
      * T_Cook_CrystalDumpling_N    (Linear DX Normal TC_NORMALMAP, flip_green=False)
      * T_Cook_CrystalDumpling_ORM  (Linear TC_MASKS: R=AO, G=Roughness, B=Subsurface Translucency Mask)
  - Material (SM6, MSM_SUBSURFACE, BLEND_OPAQUE, 0 compile errors, live CookFactor 0->1):
      * M_Cook_CrystalDumpling
  - StaticMeshes (3-LOD Non-Nanite, KBoxElem + CTF_USE_SIMPLE_AND_COMPLEX, 0 tangent warnings):
      * SM_Dish_CrystalDumplings   (Slot 0: existing M_Cook_FoodDish stoneware plate, Slot 1: M_Cook_CrystalDumpling)
      * SM_CookingPiece_Dumpling   (Slot 0: M_Cook_CrystalDumpling for live clay-pot steaming!)
  - Cooking Manual UI Sepia Etchings:
      * /Game/Building/CookingManual20261208/Textures/T_CookIllust_dish_crystal_dumplings
      * /Game/Building/CookingManual20261208/Textures/T_CookIllust_flour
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

SRC_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/CookingWorkbench/CrystalDumplings20261209")
MANIFEST_PATH = SRC_ROOT / "Export" / "crystal_dumplings_manifest.json"
TEX_SRC_DIR = SRC_ROOT / "Textures"
MANUAL_TEX_SRC = Path(r"F:/FPSGAMEData/ArtProduction/CookingManual20261208/Textures")
MANUAL_TEX_UE = "/Game/Building/CookingManual20261208/Textures"
RECEIPT_OUT = Path(r"F:/FPSGAMEData/ArtProduction/CookingWorkbench20261207/ue_import_crystal_dumplings_receipt.json")

PROPS_DIR = base_imp.PROPS_DIR
MAT_DIR = base_imp.MAT_DIR
TEX_UE_DIR = base_imp.TEX_UE_DIR

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
MEL = u.MaterialEditingLibrary


def import_tex(src_path: Path, dest_dir: str, asset_name: str, kind: str):
    pkg = f"{dest_dir}/{asset_name}"
    task = u.AssetImportTask()
    task.filename = str(src_path)
    task.destination_path = dest_dir
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    A.import_asset_tasks([task])

    tx = E.load_asset(pkg)
    if not isinstance(tx, u.Texture2D):
        raise RuntimeError(f"Texture import failed: {pkg}")

    tx.set_editor_property("never_stream", False)
    if kind == "UI":
        tx.set_editor_property("srgb", True)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
    elif kind == "BC":
        tx.set_editor_property("srgb", True)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
    elif kind == "N":
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
        try:
            tx.set_editor_property("flip_green_channel", False)
        except Exception:
            pass
    elif kind == "ORM":
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
    else:
        raise ValueError(kind)

    tx.modify()
    E.save_asset(pkg, only_if_is_dirty=False)
    u.log(f"CRYSTAL_DUMP_TEX_OK: {pkg} ({kind})")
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


def build_crystal_dumpling_material(mat_name: str, t_bc, t_n, t_orm):
    """UE 5.8 SM6 MSM_Subsurface opaque crystal-translucent dumpling shader with live CookFactor (0=raw dough -> 1=crystal jade)."""
    pkg = f"{MAT_DIR}/{mat_name}"
    mat = E.load_asset(pkg) if E.does_asset_exist(pkg) else None
    if not isinstance(mat, u.Material):
        mat = A.create_asset(mat_name, MAT_DIR, u.Material, u.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_SUBSURFACE)
    mat.set_editor_property("use_material_attributes", False)

    uv = _node(mat, u.MaterialExpressionTextureCoordinate, -1100, 0)
    s_bc = _node(mat, u.MaterialExpressionTextureSample, -820, -280, texture=t_bc, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    s_orm = _node(mat, u.MaterialExpressionTextureSample, -820, 40, texture=t_orm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    s_n = _node(mat, u.MaterialExpressionTextureSample, -820, 320, texture=t_n, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    _wire(uv, s_bc, "UVs")
    _wire(uv, s_orm, "UVs")
    _wire(uv, s_n, "UVs")

    # Live CookFactor scalar parameter (default 1.0 for plated hero dish; 0.0 -> 1.0 during steaming!)
    p_cf = _node(mat, u.MaterialExpressionScalarParameter, -820, -520, parameter_name="CookFactor", default_value=1.0)
    cf = _node(mat, u.MaterialExpressionSaturate, -620, -520)
    _wire(p_cf, cf)

    # 1. BaseColor: Raw chalky rice-wheat dough -> steamed translucent crystal skin + delicate pearl moisture rim Fresnel
    raw_col = _node(mat, u.MaterialExpressionConstant3Vector, -620, -380, constant=u.LinearColor(0.68, 0.65, 0.59, 1.0))
    bc_cook = _node(mat, u.MaterialExpressionLinearInterpolate, -420, -300)
    _wire(raw_col, bc_cook, "A")
    _wire(s_bc, bc_cook, "B", "RGB")
    _wire(cf, bc_cook, "Alpha")

    fr = _node(mat, u.MaterialExpressionFresnel, -620, -180, exponent=3.8, base_reflect_fraction=0.0)
    fr_s = _node(mat, u.MaterialExpressionMultiply, -460, -180, const_b=0.09)
    _wire(fr, fr_s, "A")
    fr_sss = _node(mat, u.MaterialExpressionMultiply, -320, -180)
    _wire(fr_s, fr_sss, "A")
    _wire(s_orm, fr_sss, "B", "B")
    fr_cf = _node(mat, u.MaterialExpressionMultiply, -200, -180)
    _wire(fr_sss, fr_cf, "A")
    _wire(cf, fr_cf, "B")

    pearl_rim = _node(mat, u.MaterialExpressionConstant3Vector, -420, -440, constant=u.LinearColor(0.82, 0.80, 0.74, 1.0))
    bc_final = _node(mat, u.MaterialExpressionLinearInterpolate, -60, -280)
    _wire(bc_cook, bc_final, "A")
    _wire(pearl_rim, bc_final, "B")
    _wire(fr_cf, bc_final, "Alpha")

    # 2. Roughness: matte raw dough (0.72) -> moist steamed crystal bounce (ORM.G clamped [0.15, 0.48])
    r_cl = _node(mat, u.MaterialExpressionClamp, -520, 40, min_default=0.15, max_default=0.48)
    _wire(s_orm, r_cl, str(MEL.get_material_expression_input_names(r_cl)[0]), "G")
    r_raw = _node(mat, u.MaterialExpressionConstant, -520, -40, r=0.72)
    r_out = _node(mat, u.MaterialExpressionLinearInterpolate, -240, 20)
    _wire(r_raw, r_out, "A")
    _wire(r_cl, r_out, "B")
    _wire(cf, r_out, "Alpha")

    # 3. Specular: raw matte (0.26) -> steamed moist gelatinous sheen (0.58)
    sp_raw = _node(mat, u.MaterialExpressionConstant, -460, 140, r=0.26)
    sp_cook = _node(mat, u.MaterialExpressionConstant, -460, 200, r=0.58)
    sp_out = _node(mat, u.MaterialExpressionLinearInterpolate, -240, 160)
    _wire(sp_raw, sp_out, "A")
    _wire(sp_cook, sp_out, "B")
    _wire(cf, sp_out, "Alpha")

    # 4. MSM_Subsurface Transmission Color & Thickness Opacity (preserves warm amber pork translucency — ZERO white washout!):
    #    Modulate SubsurfaceColor directly by s_bc.RGB * warm scatter tint so stretched belly transmits warm amber-pork
    #    while thin pearl top flange transmits delicate luminous milky-jade!
    sss_warm = _node(mat, u.MaterialExpressionConstant3Vector, -620, 460, constant=u.LinearColor(0.68, 0.56, 0.42, 1.0))
    sss_bc = _node(mat, u.MaterialExpressionMultiply, -420, 460)
    _wire(s_bc, sss_bc, "A", "RGB")
    _wire(sss_warm, sss_bc, "B")

    sss_mask_gain = _node(mat, u.MaterialExpressionMultiply, -420, 580, const_b=0.42)
    _wire(s_orm, sss_mask_gain, "A", "B")
    sss_cf = _node(mat, u.MaterialExpressionMultiply, -280, 580)
    _wire(sss_mask_gain, sss_cf, "A")
    _wire(cf, sss_cf, "B")

    sss_col = _node(mat, u.MaterialExpressionMultiply, -140, 500)
    _wire(sss_bc, sss_col, "A")
    _wire(sss_cf, sss_col, "B")

    # Opacity in MSM_Subsurface: moderate depth (0.56 on thin flange, 0.94 on meat core) -> rich jewel-like translucency!
    op_solid = _node(mat, u.MaterialExpressionConstant, -620, 740, r=0.94)
    op_thin = _node(mat, u.MaterialExpressionConstant, -620, 810, r=0.56)
    op_cooked = _node(mat, u.MaterialExpressionLinearInterpolate, -400, 760)
    _wire(op_solid, op_cooked, "A")
    _wire(op_thin, op_cooked, "B")
    _wire(s_orm, op_cooked, "Alpha", "B")

    op_raw = _node(mat, u.MaterialExpressionConstant, -400, 860, r=0.96)
    op_out = _node(mat, u.MaterialExpressionLinearInterpolate, -180, 780)
    _wire(op_raw, op_out, "A")
    _wire(op_cooked, op_out, "B")
    _wire(cf, op_out, "Alpha")

    met_c = _node(mat, u.MaterialExpressionConstant, -240, -80, r=0.0)

    MEL.connect_material_property(bc_final, "", u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(sp_out, "", u.MaterialProperty.MP_SPECULAR)
    MEL.connect_material_property(s_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(r_out, "", u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(met_c, "", u.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(s_n, "RGB", u.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(sss_col, "", u.MaterialProperty.MP_SUBSURFACE_COLOR)
    MEL.connect_material_property(op_out, "", u.MaterialProperty.MP_OPACITY)

    errs = MEL.recompile_material(mat)
    if errs:
        raise RuntimeError(f"Material compile failed {mat_name}: {errs}")
    E.save_asset(pkg, only_if_is_dirty=False)
    u.log(f"CRYSTAL_DUMPLING_MAT_OK: {pkg} (SM6 MSM_Subsurface, 0 errors, CookFactor=1.0)")
    return mat


def main():
    for d in (PROPS_DIR, MAT_DIR, TEX_UE_DIR, MANUAL_TEX_UE):
        if not E.does_directory_exist(d):
            E.make_directory(d)

    t_bc = import_tex(TEX_SRC_DIR / "T_Cook_CrystalDumpling_BC.png", TEX_UE_DIR, "T_Cook_CrystalDumpling_BC", "BC")
    t_n = import_tex(TEX_SRC_DIR / "T_Cook_CrystalDumpling_N.png", TEX_UE_DIR, "T_Cook_CrystalDumpling_N", "N")
    t_orm = import_tex(TEX_SRC_DIR / "T_Cook_CrystalDumpling_ORM.png", TEX_UE_DIR, "T_Cook_CrystalDumpling_ORM", "ORM")

    # Import sepia Cooking Manual illustrations for Crystal Dumplings & Flour!
    m_ill_dump = MANUAL_TEX_SRC / "T_CookIllust_dish_crystal_dumplings.png"
    m_ill_flour = MANUAL_TEX_SRC / "T_CookIllust_flour.png"
    if m_ill_dump.exists():
        import_tex(m_ill_dump, MANUAL_TEX_UE, "T_CookIllust_dish_crystal_dumplings", "UI")
    if m_ill_flour.exists():
        import_tex(m_ill_flour, MANUAL_TEX_UE, "T_CookIllust_flour", "UI")

    m_dump = build_crystal_dumpling_material("M_Cook_CrystalDumpling", t_bc, t_n, t_orm)
    m_food = E.load_asset(f"{MAT_DIR}/M_CookingFood_PBR")
    if not isinstance(m_food, u.MaterialInterface):
        raise RuntimeError(f"Missing existing stoneware plate material {MAT_DIR}/M_CookingFood_PBR")

    mat_lib = {
        "CookFood": m_food,
        "CookCrystalDumpling": m_dump,
    }

    man = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    results = []
    for name, spec in man["assets"].items():
        results.append(base_imp.import_one_mesh(PROPS_DIR, name, spec["lods"], spec["colliders"], mat_lib, spec.get("slots")))

    RECEIPT_OUT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT_OUT.write_text(json.dumps({
        "imported": results,
        "textures": [
            f"{TEX_UE_DIR}/T_Cook_CrystalDumpling_BC",
            f"{TEX_UE_DIR}/T_Cook_CrystalDumpling_N",
            f"{TEX_UE_DIR}/T_Cook_CrystalDumpling_ORM",
            f"{MANUAL_TEX_UE}/T_CookIllust_dish_crystal_dumplings",
            f"{MANUAL_TEX_UE}/T_CookIllust_flour",
        ],
        "materials": [
            f"{MAT_DIR}/M_CookingFood_PBR",
            f"{MAT_DIR}/M_Cook_CrystalDumpling",
        ],
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"CRYSTAL_DUMPLINGS_UE_IMPORT_DONE: {RECEIPT_OUT}")


if __name__ == "__main__":
    main()
