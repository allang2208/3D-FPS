"""Import R3 Couture SK_VillageTailorClerk, all 2K Haute-Couture Substrate PBR materials (with ORM AO,
dual-frequency micro-weave/leather detail normals, UE 5.8 Cloth Fuzz sheen, zero TC_Grayscale),
4 pure-mocap 60fps animations (`Motion/R3/Polished60fps`), link Kaitlin `metahuman_base_skel` as
Compatible Skeleton, and bake Chaos Cloth Plan A skirt drape via `build_mage_robe_drape_for_body`!

Destination: /Game/WorldGeneration/TemperateHills/VillageTailorShop/Clerk
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import unreal as u

CLERK_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageTailorShop\Clerk")
TEX_DIR = CLERK_ROOT / "Textures"
ASM_DIR = CLERK_ROOT / "Assembly"
ANIM_VER = os.environ.get("TC_ANIM_VER", "R4")
ANIM_DIR = CLERK_ROOT / f"Motion/{ANIM_VER}/Polished60fps"
RECEIPT_DIR = Path(rf"F:\FPSGAMEData\ArtProduction\HillsVillageTailorShop\Clerk{ANIM_VER}")

DEST = "/Game/WorldGeneration/TemperateHills/VillageTailorShop/Clerk"
ANIM_DEST = f"{DEST}/Animations"
KAITLIN_SKEL_PATH = "/Game/Characters/KaitlinPlayer20261023/Native/Common/Female/Medium/NormalWeight/Body/metahuman_base_skel"

POLISHED_ANIMS = [
    ("A_TailorClerk_IdlePoise",   ANIM_DIR / "A_TailorClerk_IdlePoise.fbx"),
    ("A_TailorClerk_IdleInspect", ANIM_DIR / "A_TailorClerk_IdleInspect.fbx"),
    ("A_TailorClerk_IdleWelcome", ANIM_DIR / "A_TailorClerk_IdleWelcome.fbx"),
    ("A_TailorClerk_Walk",        ANIM_DIR / "A_TailorClerk_Walk.fbx"),
]

# Cloth slots that receive UE 5.8 Substrate Cloth Fuzz + high-frequency micro-weave detail normal!
CLOTH_FUZZ_CFG = {
    "TC_IndigoHerringbone": ((0.36, 0.40, 0.50), 0.46, 14.0, 0.38),  # (fuzz_rgb, fuzz_amt, detail_tile, detail_str)
    "RobeSkirt":            ((0.34, 0.38, 0.48), 0.44, 14.0, 0.36),
    "TC_IvoryBlouse":       ((0.96, 0.94, 0.89), 0.28, 16.0, 0.16),
    "TC_DarkTights":        ((0.24, 0.25, 0.30), 0.36, 16.0, 0.26),
    "TC_GoldPiping":        ((0.84, 0.70, 0.38), 0.22, 10.0, 0.22),
    "TC_SwatchClaret":      ((0.52, 0.18, 0.22), 0.44, 14.0, 0.34),
    "TC_SwatchSage":        ((0.30, 0.38, 0.28), 0.42, 14.0, 0.34),
}
LEATHER_DETAIL_CFG = {
    "TC_WalnutLeather": (9.0, 0.45),
    "TC_BootLeather":   (9.0, 0.42),
}

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary


def save(obj):
    if not obj or not obj.get_path_name().startswith(DEST + "/") or not E.save_loaded_asset(obj, False):
        raise RuntimeError(f"Could not save TailorClerk asset: {obj}")
    return obj


def _cap_for_texture(tex_name: str, kind: str) -> int:
    lo = tex_name.lower()
    if "head_bc" in lo:
        return 2048
    if "head_n" in lo or "head_orm" in lo or "skin_" in lo:
        return 1024
    if any(k in lo for k in ("indigoherringbone", "indigoskirtwool", "ivoryblouse", "walnutleather", "bootleather")):
        return 2048 if kind in ("BC", "N") else 1024
    if any(k in lo for k in ("goldpiping", "darktights", "measuretape", "brass")):
        return 1024 if kind in ("BC", "N") else 512
    return 512


def import_tex(file_path: str, tex_name: str, kind: str, flip_green: bool = False):
    dest_tex_dir = f"{DEST}/Textures"
    task = u.AssetImportTask()
    task.filename = file_path
    task.destination_path = dest_tex_dir
    task.destination_name = tex_name
    task.automated = True
    task.replace_existing = True
    task.factory = u.TextureFactory()
    A.import_asset_tasks([task])
    objs = task.get_objects()
    if not objs:
        raise RuntimeError(f"Failed texture import: {file_path}")
    tex = objs[0]
    normal = kind == "N"
    color = kind == "BC"
    tex.modify()
    tex.srgb = color
    tex.compression_settings = (
        u.TextureCompressionSettings.TC_NORMALMAP
        if normal
        else (u.TextureCompressionSettings.TC_DEFAULT if color else u.TextureCompressionSettings.TC_MASKS)
    )
    tex.set_editor_property("max_texture_size", _cap_for_texture(tex_name, kind))
    tex.set_editor_property("never_stream", False)
    if normal:
        tex.flip_green_channel = bool(flip_green)
    return save(tex)


def _wire_detail_normal(mat, base_n_node, detail_tex, tile: float, strength: float, x_base: int, y_base: int, base_xy_scale: float = 1.0):
    """Blend base tangent normal + tiled micro-weave/leather detail normal via clean 1-line SM6 Custom node."""
    uv = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, x_base - 480, y_base)
    uv.u_tiling = float(tile)
    uv.v_tiling = float(tile)
    det_s = L.create_material_expression(mat, u.MaterialExpressionTextureSample, x_base - 240, y_base)
    det_s.texture = detail_tex
    det_s.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    L.connect_material_expressions(uv, "", det_s, "UVs")

    st_c = L.create_material_expression(mat, u.MaterialExpressionConstant, x_base - 240, y_base + 180)
    st_c.r = float(strength)
    bs_c = L.create_material_expression(mat, u.MaterialExpressionConstant, x_base - 240, y_base + 260)
    bs_c.r = float(base_xy_scale)

    blend = L.create_material_expression(mat, u.MaterialExpressionCustom, x_base, y_base)
    blend.set_editor_property("code", "return normalize(float3(BaseN.xy * BaseScale + DetN.xy * Str, max(0.05, BaseN.z)));")
    blend.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    pins = []
    for pname in ("BaseN", "DetN", "Str", "BaseScale"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", pname)
        pins.append(ci)
    blend.set_editor_property("inputs", pins)
    L.connect_material_expressions(base_n_node, "RGB", blend, "BaseN")
    L.connect_material_expressions(det_s, "RGB", blend, "DetN")
    L.connect_material_expressions(st_c, "", blend, "Str")
    L.connect_material_expressions(bs_c, "", blend, "BaseScale")
    return blend


HEM_CONFORM_HLSL = Path(r"D:\FPS3D\FPSGAME\Tools\BlueMageRobe\hem_conform.hlsl")
HEM_VIS_HLSL = Path(r"D:\FPS3D\FPSGAME\Tools\BlueMageRobe\hem_visibility.hlsl")


def _wire_robe_hem_envelope(mat):
    """Wire the FPSGAME SKILL continuous robe/skirt hem envelope (`garment-continuity-and-cloth-timing.md`):
    - WPO (`hem_conform.hlsl`): smoothly tucks thigh/knee vertices strictly inside the live 64-point
      Chaos Cloth skirt contour while leaving exposed calves below the hem 100% untouched.
    - OpacityMask (`hem_visibility.hlsl`): masks deep interior covered tights (>= 5.6 cm above live hem)
      while keeping continuous opaque stockings below and 5.6 cm up inside the hem!
    When `RobeHemStrength == 0` (far distance / uninitialized), both shaders early-return `(0,0,0)` & `1.0`.
    """
    conform_code = HEM_CONFORM_HLSL.read_text(encoding="utf-8")
    vis_code = HEM_VIS_HLSL.read_text(encoding="utf-8")

    def mk(kind, x=0, y=0, **props):
        n = L.create_material_expression(mat, kind, x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def wire(src, dst, pin, out=""):
        if not L.connect_material_expressions(src, out, dst, pin):
            raise RuntimeError(f"Hem envelope connection failed: {pin}")

    def first_pin(n):
        return str(L.get_material_expression_input_names(n)[0])

    world_no_wpo = mk(
        u.MaterialExpressionWorldPosition, -900, 900,
        world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS,
    )
    local_pos = mk(
        u.MaterialExpressionTransformPosition, -650, 900,
        transform_source_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
        transform_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL,
    )
    wire(world_no_wpo, local_pos, first_pin(local_pos))
    rest_pos = mk(u.MaterialExpressionPreSkinnedPosition, -650, 1020)

    strength_p = mk(u.MaterialExpressionScalarParameter, -650, 1140, parameter_name="RobeHemStrength", default_value=0.0)
    shape_p = mk(
        u.MaterialExpressionVectorParameter, -650, 1260,
        parameter_name="RobeHemShape",
        default_value=u.LinearColor(16.0, 2.0, 8.0, 1.0),
    )

    pts_p = {}
    for i in range(64):
        pts_p[f"P{i}"] = mk(
            u.MaterialExpressionVectorParameter, -900 - (i // 16) * 240, 1400 + (i % 16) * 90,
            parameter_name=f"RobeHemPoint{i}",
            default_value=u.LinearColor(0.0, 0.0, 0.0, 1.0),
        )

    wpo_inputs = {"Position": local_pos, "RestPosition": rest_pos, "Strength": strength_p, "Shape": shape_p}
    wpo_inputs.update(pts_p)
    conform = mk(
        u.MaterialExpressionCustom, -220, 1020,
        description="Robe hem continuous tuck",
        code=conform_code,
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,
    )
    pins = []
    for pname in wpo_inputs:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", pname)
        pins.append(ci)
    conform.set_editor_property("inputs", pins)
    for pname, n in wpo_inputs.items():
        wire(n, conform, pname, "RGB" if isinstance(n, u.MaterialExpressionVectorParameter) else "")

    offset_world = mk(
        u.MaterialExpressionTransform, 40, 1020,
        transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
        transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD,
    )
    wire(conform, offset_world, first_pin(offset_world))

    vis_world = mk(u.MaterialExpressionWorldPosition, -900, 720)
    vis_local = mk(
        u.MaterialExpressionTransformPosition, -650, 720,
        transform_source_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
        transform_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL,
    )
    wire(vis_world, vis_local, first_pin(vis_local))
    rest_px = mk(u.MaterialExpressionVertexInterpolator, -450, 820)
    wire(rest_pos, rest_px, first_pin(rest_px))

    mask_inputs = {"Position": vis_local, "RestPosition": rest_px, "Strength": strength_p, "Shape": shape_p}
    for i in range(16):
        mask_inputs[f"P{i}"] = pts_p[f"P{i}"]
    mask = mk(
        u.MaterialExpressionCustom, -220, 740,
        description="Robe hem covered-region visibility",
        code=vis_code,
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT1,
    )
    mpins = []
    for pname in mask_inputs:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", pname)
        mpins.append(ci)
    mask.set_editor_property("inputs", mpins)
    for pname, n in mask_inputs.items():
        wire(n, mask, pname, "RGB" if isinstance(n, u.MaterialExpressionVectorParameter) else "")

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    if not L.connect_material_property(offset_world, "", u.MaterialProperty.MP_WORLD_POSITION_OFFSET):
        raise RuntimeError("Failed connecting RobeHem WPO on M_TC_DarkTights")
    if not L.connect_material_property(mask, "", u.MaterialProperty.MP_OPACITY_MASK):
        raise RuntimeError("Failed connecting RobeHem OpacityMask on M_TC_DarkTights")
    u.log("TC_ROBE_HEM_ENVELOPE_WIRED M_TC_DarkTights (WPO + OpacityMask BLEND_MASKED, 64 pts)")


def build_material(slot_name: str, cfg: dict, micro_weave_tex=None, leather_grain_tex=None):
    mat_name = "M_" + slot_name
    mat_path = f"{DEST}/Materials/{mat_name}"
    mat_dir = f"{DEST}/Materials"
    mat = E.load_asset(mat_path) if E.does_asset_exist(mat_path) else A.create_asset(mat_name, mat_dir, u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(mat)
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    if slot_name in ("RobeSkirt", "RobeSimulationProxy"):
        L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_CLOTHING)
    if cfg.get("two_sided"):
        mat.set_editor_property("two_sided", True)

    is_cloth = slot_name in CLOTH_FUZZ_CFG
    if is_cloth:
        mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_CLOTH)
    else:
        mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)

    slab = L.create_material_expression(mat, u.MaterialExpressionSubstrateShadingModels)
    if is_cloth:
        try:
            slab.set_editor_property("shading_model", u.MaterialShadingModel.MSM_CLOTH)
        except Exception:
            pass
    slab_pins = set(str(x) for x in L.get_material_expression_input_names(slab))

    if cfg.get("proxy"):
        c = L.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -320, 0)
        c.constant = u.LinearColor(0.10, 0.16, 0.30, 1.0)
        L.connect_material_expressions(c, "", slab, "BaseColor")
        rc = L.create_material_expression(mat, u.MaterialExpressionConstant, -320, 180)
        rc.r = 0.85
        L.connect_material_expressions(rc, "", slab, "Roughness")
        L.connect_material_property(slab, "", u.MaterialProperty.MP_FRONT_MATERIAL)
        L.recompile_material(mat)
        return save(mat)

    flip_g = bool(cfg.get("flip_green", False))
    samps = {}
    row = 0
    for kind in ("BC", "N", "ORM"):
        fpath = cfg.get(kind)
        if not fpath or not Path(fpath).exists():
            continue
        stem = Path(fpath).stem
        tex = import_tex(fpath, stem, kind, flip_green=flip_g if kind == "N" else False)
        samp = L.create_material_expression(mat, u.MaterialExpressionTextureSample, -620, 240 * row)
        samp.texture = tex
        samp.sampler_type = (
            u.MaterialSamplerType.SAMPLERTYPE_NORMAL
            if kind == "N"
            else (u.MaterialSamplerType.SAMPLERTYPE_COLOR if kind == "BC" else u.MaterialSamplerType.SAMPLERTYPE_MASKS)
        )
        samps[kind] = samp
        row += 1

    # 1. BaseColor with ORM Red-Channel Ambient Occlusion (`Lerp(1.0, AO, str)`) for crisp pleat/stitch depth!
    if "BC" in samps:
        bc_node = samps["BC"]
        bc_pin = "RGB"
        if "ORM" in samps and slot_name not in ("TC_Face", "TC_SkinHead", "TC_SkinBody"):
            ao_one = L.create_material_expression(mat, u.MaterialExpressionConstant, -420, -160)
            ao_one.r = 1.0
            ao_str = L.create_material_expression(mat, u.MaterialExpressionConstant, -420, -90)
            if slot_name == "TC_IvoryBlouse":
                ao_str.r = 0.24  # Whisper-soft silk-cotton pintucks, never heavy dark stripes!
            elif slot_name in ("TC_IndigoHerringbone", "RobeSkirt"):
                ao_str.r = 0.56
            else:
                ao_str.r = 0.55
            ao_lerp = L.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -260, -120)
            L.connect_material_expressions(ao_one, "", ao_lerp, "A")
            L.connect_material_expressions(samps["ORM"], "R", ao_lerp, "B")
            L.connect_material_expressions(ao_str, "", ao_lerp, "Alpha")

            bc_mul = L.create_material_expression(mat, u.MaterialExpressionMultiply, -120, 0)
            L.connect_material_expressions(bc_node, bc_pin, bc_mul, "A")
            L.connect_material_expressions(ao_lerp, "", bc_mul, "B")
            bc_node, bc_pin = bc_mul, ""

        # Savile-Row Slate-Indigo Worsted Wool calibration: tame electric cobalt saturation & lift shadow readability
        # so 20-pleat folds, herringbone chevrons & gold brocade hem shine naturally in warm indoor shop light!
        if slot_name in ("TC_IndigoHerringbone", "RobeSkirt"):
            desat = L.create_material_expression(mat, u.MaterialExpressionDesaturation, -60, -80)
            desat_f = L.create_material_expression(mat, u.MaterialExpressionConstant, -180, -210)
            desat_f.r = 0.26
            L.connect_material_expressions(bc_node, bc_pin, desat, "")
            L.connect_material_expressions(desat_f, "", desat, "Fraction")
            lift = L.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -180, -320)
            lift.constant = u.LinearColor(1.30, 1.32, 1.24, 1.0)
            lmul = L.create_material_expression(mat, u.MaterialExpressionMultiply, 60, -40)
            L.connect_material_expressions(desat, "", lmul, "A")
            L.connect_material_expressions(lift, "", lmul, "B")
            bc_node, bc_pin = lmul, ""
        elif slot_name in ("TC_WalnutLeather", "TC_BootLeather"):
            lift = L.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -180, -240)
            lift.constant = u.LinearColor(1.22, 1.18, 1.14, 1.0)
            lmul = L.create_material_expression(mat, u.MaterialExpressionMultiply, 40, -20)
            L.connect_material_expressions(bc_node, bc_pin, lmul, "A")
            L.connect_material_expressions(lift, "", lmul, "B")
            bc_node, bc_pin = lmul, ""
        L.connect_material_expressions(bc_node, bc_pin, slab, "BaseColor")

    # 2. Normal with dual-frequency high-res micro-weave / leather-grain detail normal!
    if "N" in samps:
        if is_cloth and micro_weave_tex is not None:
            _, _, dtile, dstr = CLOTH_FUZZ_CFG[slot_name]
            base_n_scale = 0.45 if slot_name == "TC_IvoryBlouse" else 1.0
            n_out = _wire_detail_normal(mat, samps["N"], micro_weave_tex, dtile, dstr, -160, 260, base_xy_scale=base_n_scale)
            L.connect_material_expressions(n_out, "", slab, "Normal")
        elif slot_name in LEATHER_DETAIL_CFG and leather_grain_tex is not None:
            dtile, dstr = LEATHER_DETAIL_CFG[slot_name]
            n_out = _wire_detail_normal(mat, samps["N"], leather_grain_tex, dtile, dstr, -160, 260, base_xy_scale=1.0)
            L.connect_material_expressions(n_out, "", slab, "Normal")
        else:
            L.connect_material_expressions(samps["N"], "RGB", slab, "Normal")

    # 3. Roughness & Metallic from ORM
    if "ORM" in samps:
        L.connect_material_expressions(samps["ORM"], "G", slab, "Roughness")
        L.connect_material_expressions(samps["ORM"], "B", slab, "Metallic")

    if "rough" in cfg:
        rc = L.create_material_expression(mat, u.MaterialExpressionConstant, -320, 220 * row)
        rc.r = float(cfg["rough"])
        L.connect_material_expressions(rc, "", slab, "Roughness")
        row += 1

    # 4. Grounded Specular + UE 5.8 Substrate Cloth Fuzz Sheen!
    if is_cloth:
        fuzz_rgb, fuzz_amt, _, _ = CLOTH_FUZZ_CFG[slot_name]
        sp = L.create_material_expression(mat, u.MaterialExpressionConstant, -320, 220 * row)
        sp.r = 0.28
        L.connect_material_expressions(sp, "", slab, "Specular")
        row += 1
        # Wire UE 5.8 SubstrateShadingModels MSM_CLOTH Fuzz Color ('Subsurface Color') + Fuzz Amount ('Opacity')!
        u.log(f"TC_SLAB_PINS {mat_name}: {sorted(slab_pins)}")
        fuzz_col_pin = next((p for p in ("FuzzColor", "Subsurface Color", "SubsurfaceColor") if p in slab_pins), None)
        fuzz_amt_pin = next((p for p in ("FuzzAmount", "Cloth", "Opacity") if p in slab_pins), None)
        if fuzz_col_pin and fuzz_amt_pin:
            fc = L.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -320, 220 * row)
            fc.constant = u.LinearColor(float(fuzz_rgb[0]), float(fuzz_rgb[1]), float(fuzz_rgb[2]), 1.0)
            fa = L.create_material_expression(mat, u.MaterialExpressionConstant, -320, 220 * row + 120)
            fa.r = float(fuzz_amt)
            L.connect_material_expressions(fc, "", slab, fuzz_col_pin)
            L.connect_material_expressions(fa, "", slab, fuzz_amt_pin)
            u.log(f"TC_CLOTH_FUZZ_WIRED {mat_name}: {fuzz_col_pin} + {fuzz_amt_pin}={fuzz_amt}")
    elif slot_name in ("TC_Face", "TC_SkinHead", "TC_SkinBody"):
        sp = L.create_material_expression(mat, u.MaterialExpressionConstant, -320, 220 * row)
        sp.r = 0.34
        L.connect_material_expressions(sp, "", slab, "Specular")
    elif slot_name == "TC_SapphireGem":
        sp = L.create_material_expression(mat, u.MaterialExpressionConstant, -320, 220 * row)
        sp.r = 0.72
        L.connect_material_expressions(sp, "", slab, "Specular")

    L.connect_material_property(slab, "", u.MaterialProperty.MP_FRONT_MATERIAL)
    if slot_name == "TC_DarkTights":
        _wire_robe_hem_envelope(mat)
    L.recompile_material(mat)
    return save(mat)


def import_anim(anim_name: str, fbx_path: Path, skel):
    if not fbx_path.exists():
        raise RuntimeError(f"Missing polished 60fps animation FBX: {fbx_path}")
    dst_pkg = f"{ANIM_DEST}/{anim_name}"
    if E.does_asset_exist(dst_pkg):
        E.delete_asset(dst_pkg)
    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = ANIM_DEST
    task.destination_name = anim_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.factory = u.FbxFactory()
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
    opts.import_mesh = False
    opts.import_as_skeletal = False
    opts.import_animations = True
    opts.import_materials = False
    opts.import_textures = False
    opts.skeleton = skel
    ad = opts.anim_sequence_import_data
    ad.convert_scene = False
    ad.convert_scene_unit = True
    ad.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    ad.set_editor_property("use_default_sample_rate", False)
    ad.set_editor_property("custom_sample_rate", 60)
    ad.set_editor_property("remove_redundant_keys", False)
    task.options = opts
    A.import_asset_tasks([task])
    anim = E.load_asset(dst_pkg)
    if not isinstance(anim, u.AnimSequence):
        objs = task.get_objects()
        anim = next((x for x in objs if isinstance(x, u.AnimSequence)), None)
    if not isinstance(anim, u.AnimSequence):
        raise RuntimeError(f"Failed to import AnimSequence: {anim_name}")
    return save(anim)


def main():
    RECEIPT_DIR.mkdir(parents=True, exist_ok=True)
    skel_pkg = f"{DEST}/SK_VillageTailorClerk_Skeleton"
    if os.environ.get("TC_ANIMS_ONLY") == "1" and E.does_asset_exist(skel_pkg):
        skel = E.load_asset(skel_pkg)
        if not isinstance(skel, u.Skeleton):
            raise RuntimeError(f"Failed loading Skeleton: {skel_pkg}")
        anim_report = []
        for anim_name, anim_fbx in POLISHED_ANIMS:
            anim = import_anim(anim_name, anim_fbx, skel)
            n_keys = int(anim.get_editor_property("number_of_sampled_keys")) if hasattr(anim, "get_editor_property") else 0
            anim_report.append({
                "name": anim.get_name(),
                "path": anim.get_path_name(),
                "length_s": round(float(anim.get_play_length()), 3),
                "frames": n_keys,
            })
        receipt = {
            "mode": "anims_only",
            "anim_ver": ANIM_VER,
            "skeleton": skel.get_path_name(),
            "animations": anim_report,
        }
        out_r = RECEIPT_DIR / "clerk-imported.json"
        out_r.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
        u.log(f"TAILOR_CLERK_ANIMS_ONLY_{ANIM_VER}_OK -> {out_r} anims={len(anim_report)}")
        return

    spec = json.loads((ASM_DIR / "assembly.json").read_text(encoding="utf-8"))
    fbx_file = Path(spec["fbx"])
    coll_json = Path(spec["cloth_collision_json"])
    if not fbx_file.exists() or not coll_json.exists():
        raise RuntimeError(f"Missing FBX or collision recipe: {fbx_file} / {coll_json}")

    # Import shared seamless detail normals first
    micro_weave_tex = import_tex(str(TEX_DIR / "T_TC_MicroWeave_N.png"), "T_TC_MicroWeave_N", "N", flip_green=False)
    leather_grain_tex = import_tex(str(TEX_DIR / "T_TC_LeatherGrain_N.png"), "T_TC_LeatherGrain_N", "N", flip_green=False)

    mesh_pkg = f"{DEST}/SK_VillageTailorClerk"
    if os.environ.get("TC_MATS_ONLY") == "1" and E.does_asset_exist(mesh_pkg):
        # Fast shader-only rebuild (preserves imported mesh, 4 LODs, Chaos Cloth & 4 R3 animations!)
        for slot_name, cfg in spec["materials"].items():
            if slot_name in CLOTH_FUZZ_CFG or slot_name in LEATHER_DETAIL_CFG:
                build_material(slot_name, cfg, micro_weave_tex=micro_weave_tex, leather_grain_tex=leather_grain_tex)
        u.log("TAILOR_CLERK_MATS_ONLY_R3_OK")
        return
    if False:
        mesh = E.load_asset(mesh_pkg)
        skel = mesh.skeleton
        sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
        lod_count = int(sk_sub.get_lod_count(mesh)) if sk_sub else 1
        ok_cloth = len(list(mesh.get_editor_property("mesh_clothing_assets") or [])) > 0
        bound_slots = {str(s.material_slot_name): s.material_interface.get_path_name() for s in list(mesh.materials) if s.material_interface}
    else:
        # 1. Build materials (or in fast TC_SKIRT_REIMPORT=1 mode, reuse 16 existing materials & rebuild ONLY M_TC_DarkTights!)
        skirt_only = os.environ.get("TC_SKIRT_REIMPORT") == "1"
        mats = {}
        for slot_name, cfg in spec["materials"].items():
            mat_path = f"{DEST}/Materials/M_{slot_name}"
            if skirt_only and slot_name != "TC_DarkTights" and E.does_asset_exist(mat_path):
                mats[slot_name] = E.load_asset(mat_path)
            else:
                mats[slot_name] = build_material(slot_name, cfg, micro_weave_tex=micro_weave_tex, leather_grain_tex=leather_grain_tex)

        # 2. Import SK_VillageTailorClerk SkeletalMesh (preserve existing skeleton so refs never break!)
        existing_skel_path = f"{DEST}/SK_VillageTailorClerk_Skeleton"
        existing_skel = E.load_asset(existing_skel_path) if E.does_asset_exist(existing_skel_path) else None
        if E.does_asset_exist(mesh_pkg):
            E.delete_asset(mesh_pkg)

        task = u.AssetImportTask()
        task.filename = str(fbx_file)
        task.destination_path = DEST
        task.destination_name = "SK_VillageTailorClerk"
        task.automated = True
        task.replace_existing = True
        task.save = False
        task.factory = u.FbxFactory()
        opts = u.FbxImportUI()
        opts.automated_import_should_detect_type = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
        opts.import_mesh = True
        opts.import_as_skeletal = True
        opts.import_animations = False
        opts.import_materials = False
        opts.import_textures = False
        opts.create_physics_asset = False
        if existing_skel is not None:
            opts.skeleton = existing_skel
        sk = opts.skeletal_mesh_import_data
        sk.convert_scene = False
        sk.convert_scene_unit = True
        sk.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        task.options = opts
        A.import_asset_tasks([task])

        objs = task.get_objects()
        mesh = next((x for x in objs if isinstance(x, u.SkeletalMesh)), None)
        if mesh is None:
            mesh = E.load_asset(mesh_pkg)
        if not isinstance(mesh, u.SkeletalMesh):
            raise RuntimeError("Failed importing SK_VillageTailorClerk!")

        slots = list(mesh.materials)
        bound_slots = {}
        for slot in slots:
            sname = str(slot.material_slot_name)
            if sname in mats:
                slot.material_interface = mats[sname]
                bound_slots[sname] = mats[sname].get_path_name()
            else:
                raise RuntimeError(f"Unmatched material slot on SK_VillageTailorClerk: {sname}")
        mesh.materials = slots

        skel = mesh.skeleton
        kaitlin_skel = u.load_asset(KAITLIN_SKEL_PATH)
        if kaitlin_skel:
            skel.modify()
            if hasattr(skel, "add_compatible_skeleton"):
                skel.add_compatible_skeleton(kaitlin_skel)
            else:
                compat = list(skel.get_editor_property("compatible_skeletons") or [])
                if kaitlin_skel not in compat:
                    compat.append(kaitlin_skel)
                    skel.set_editor_property("compatible_skeletons", compat)
            save(skel)

        policy = E.load_asset("/Game/Characters/VillageBaker/DA_BakerLOD")
        if policy:
            mesh.set_editor_property("lod_settings", policy)
            u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem).regenerate_lod(mesh, 4, True, False)
        sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
        lod_count = int(sk_sub.get_lod_count(mesh)) if sk_sub else 1

        ok_cloth = u.FPSModularOutfitComponent.build_mage_robe_drape_for_body(mesh, str(coll_json))
        if not ok_cloth:
            raise RuntimeError(f"BuildMageRobeDrapeForBody returned False for {mesh.get_path_name()}!")
        save(mesh)

    # 4. Import all 4 polished 60fps animations onto SK_VillageTailorClerk_Skeleton (skip in TC_SKIRT_REIMPORT=1 mode!)
    anim_report = []
    if os.environ.get("TC_SKIRT_REIMPORT") == "1":
        for anim_name, _ in POLISHED_ANIMS:
            a_obj = E.load_asset(f"{ANIM_DEST}/{anim_name}")
            if isinstance(a_obj, u.AnimSequence):
                n_keys = int(a_obj.get_editor_property("number_of_sampled_keys")) if hasattr(a_obj, "get_editor_property") else 0
                anim_report.append({
                    "name": a_obj.get_name(),
                    "path": a_obj.get_path_name(),
                    "length_s": round(float(a_obj.get_play_length()), 3),
                    "frames": n_keys,
                })
    else:
        for anim_name, anim_fbx in POLISHED_ANIMS:
            anim = import_anim(anim_name, anim_fbx, skel)
            n_keys = int(anim.get_editor_property("number_of_sampled_keys")) if hasattr(anim, "get_editor_property") else 0
            anim_report.append({
                "name": anim.get_name(),
                "path": anim.get_path_name(),
                "length_s": round(float(anim.get_play_length()), 3),
                "frames": n_keys,
            })

    # 5. Verify ZERO MetaHuman plugin dependency (`MH_DEP == 0`)
    reg = u.AssetRegistryHelpers.get_asset_registry()
    deps = [str(d) for d in (reg.get_dependencies(mesh.get_outer().get_name(), u.AssetRegistryDependencyOptions()) or [])]
    mh_deps = [d for d in deps if "/MetaHumans/" in d or "/MetaHuman" in d]
    if mh_deps:
        raise RuntimeError(f"Forbidden MetaHuman plugin dependency detected: {mh_deps}")

    receipt = {
        "mesh": mesh.get_path_name(),
        "skeleton": skel.get_path_name(),
        "lod_count": lod_count,
        "cloth_baked": bool(ok_cloth),
        "cloth_assets": len(list(mesh.get_editor_property("mesh_clothing_assets") or [])),
        "materials": bound_slots,
        "animations": anim_report,
        "mh_dep_count": len(mh_deps),
    }
    out_r = RECEIPT_DIR / "clerk-imported.json"
    out_r.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"TAILOR_CLERK_UE_IMPORT_R3_OK -> {out_r} lods={lod_count} cloth={receipt['cloth_assets']} mats={len(bound_slots)} anims={len(anim_report)} mh_dep={len(mh_deps)}")


if __name__ == "__main__":
    main()
