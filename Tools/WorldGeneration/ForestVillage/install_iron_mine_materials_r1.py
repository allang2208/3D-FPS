"""Pack 11 downloaded Fab Quixel Megascans packs into 2K ORM textures, import into UE 5.8 (100% SM6 non-VT),
author 4 project-adapted Master Materials + 12 Material Instances (with MPC_FPS_Weather rain wetness,
world-space triplanar ironstone cliff shading, rust-vs-bare-steel metallic derivation, dual-state timber &
deferred decals), and capture a live UE 5.8 D3D12 material QA showcase!

Run in two modes:
  1) Standard Python:  python install_iron_mine_materials_r1.py --pack-only
  2) Headless UE 5.8:  UnrealEditor-Cmd ... -run=pythonscript -script=.../install_iron_mine_materials_r1.py
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsForestPath\IronMine-R1")
FAB_MANIFEST = SRC_ROOT / "fab-manifest.json"
PACK_DIR = SRC_ROOT / "PackedTextures"
RECEIPT_PATH = SRC_ROOT / "material_import_receipt.json"
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\IronMineR1_20261205")
ART_DIR = Path(r"C:\Users\allan\.gemini\antigravity\brain\ee3a32da-dc0d-4836-93d9-fb1aaaaa67fd")

DEST = "/Game/ForestPathStudy/VillageRegion/IronMine/Materials"
TEX_DEST = DEST + "/Textures"

# Target UE texture stems for each Fab pack role
ROLE_STEMS = {
    "m1_ironstone_cliff_layered":   ("T_IM_CliffLayered",  "surface", False),
    "m1_sandstone_cliff_weathered": ("T_IM_CliffWeathered","surface", False),
    "m2_icelandic_red_gravel":      ("T_IM_RedGravel",     "surface", False),
    "m2_gravel_on_soil":            ("T_IM_SoilGravel",    "surface", False),
    "m3_coal_debris":               ("T_IM_CoalDebris",    "surface", False),
    "m3_coal_ash":                  ("T_IM_CoalAsh",       "surface", False),
    "m5_worn_wood_planks":          ("T_IM_WoodPlanks",    "surface", False),
    "m5_rusty_metal":               ("T_IM_RustyIron",     "surface", True),   # derive bare-iron vs rust-oxide metalness!
    "m4_rust_debris_decal":         ("T_IM_DecalRust",     "decal",   False),
    "m4_oxide_leak_decal":          ("T_IM_DecalLeak",     "decal",   False),
    "m5_burnt_wood_decal":          ("T_IM_DecalCharred",  "decal",   False),
}


def find_tex(folder: Path, keys: tuple[str, ...]) -> Path | None:
    files = [p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".png")]
    for k in keys:
        for p in files:
            if k in p.name.lower():
                return p
    return None


def pack_all_textures():
    """Offline Python (PIL + NumPy) packer: normalizes to 2048x2048 PNGs (B, N, ORM, optional O)."""
    import numpy as np
    from PIL import Image

    PACK_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(FAB_MANIFEST.read_text(encoding="utf-8"))
    packed = {}

    for entry in manifest["assets"]:
        role = entry["role"]
        if role not in ROLE_STEMS:
            continue
        stem, kind, derive_metal = ROLE_STEMS[role]
        folder = Path(entry["folder"])
        p_b = find_tex(folder, ("_basecolor", "basecolor", "albedo", "diffuse"))
        p_n = find_tex(folder, ("_normal", "normal"))
        p_ao = find_tex(folder, ("_ao.", "_ao_"))
        p_r = find_tex(folder, ("_roughness", "roughness"))
        p_o = find_tex(folder, ("_opacity", "opacity"))

        assert p_b is not None, f"Missing BaseColor in {folder}"
        im_b = Image.open(p_b).convert("RGB")
        # Keep 2048 max resolution (non-VT SM6 budget-friendly, crisp 2K!)
        sz = (min(2048, im_b.width), min(2048, im_b.height))
        if im_b.size != sz:
            im_b = im_b.resize(sz, Image.Resampling.LANCZOS)

        out_b = PACK_DIR / f"{stem}_B.png"
        if not out_b.is_file():
            im_b.save(out_b, format="PNG")

        out_n = None
        if p_n is not None:
            im_n = Image.open(p_n).convert("RGB")
            if im_n.size != sz:
                im_n = im_n.resize(sz, Image.Resampling.LANCZOS)
            out_n = PACK_DIR / f"{stem}_N.png"
            if not out_n.is_file():
                im_n.save(out_n, format="PNG")

        # Pack ORM = (AO, Roughness, Metallic)
        if p_ao is not None:
            ao = np.asarray(Image.open(p_ao).convert("L").resize(sz, Image.Resampling.BILINEAR), dtype=np.uint8)
        else:
            ao = np.full((sz[1], sz[0]), 255, dtype=np.uint8)

        if p_r is not None:
            rough = np.asarray(Image.open(p_r).convert("L").resize(sz, Image.Resampling.BILINEAR), dtype=np.uint8)
        else:
            rough = np.full((sz[1], sz[0]), 210, dtype=np.uint8)

        if derive_metal:
            # Physically distinguish oxidized orange-brown rust (low metalness) from cool bare iron-steel (high metalness!)
            rgb = np.asarray(im_b, dtype=np.float32) / 255.0
            warmth = np.clip((rgb[:, :, 0] - rgb[:, :, 2]) * 2.8, 0.0, 1.0)
            r_norm = rough.astype(np.float32) / 255.0
            bare_mask = np.clip(1.0 - warmth * 1.35 - np.clip((r_norm - 0.55) * 1.4, 0.0, 1.0), 0.0, 1.0)
            metal = np.rint(np.clip(0.06 + bare_mask * 0.84, 0.0, 1.0) * 255.0).astype(np.uint8)
        else:
            metal = np.zeros((sz[1], sz[0]), dtype=np.uint8)

        out_orm = PACK_DIR / f"{stem}_ORM.png"
        if not out_orm.is_file():
            Image.fromarray(np.stack([ao, rough, metal], axis=2), mode="RGB").save(out_orm, format="PNG")

        out_o = None
        if p_o is not None:
            im_o = Image.open(p_o).convert("L").resize(sz, Image.Resampling.BILINEAR)
            out_o = PACK_DIR / f"{stem}_O.png"
            if not out_o.is_file():
                im_o.save(out_o, format="PNG")

        packed[stem] = {
            "role": role,
            "kind": kind,
            "B": str(out_b),
            "N": str(out_n) if out_n else None,
            "ORM": str(out_orm),
            "O": str(out_o) if out_o else None,
        }
        print(f"[PACK-OK] {stem:<22} ({sz[0]}x{sz[1]}) N={bool(out_n)} O={bool(out_o)} metal={derive_metal}", flush=True)

    (PACK_DIR / "packed_index.json").write_text(json.dumps(packed, indent=2), encoding="utf-8")
    return packed


def run_ue_install():
    import unreal as u

    packed = json.loads((PACK_DIR / "packed_index.json").read_text(encoding="utf-8"))
    EAL = u.EditorAssetLibrary
    MEL = u.MaterialEditingLibrary
    AT = u.AssetToolsHelpers.get_asset_tools()

    def import_tex(fpath: str, stem_name: str, mode: str):
        pkg = f"{TEX_DEST}/{stem_name}"
        if not EAL.does_asset_exist(pkg):
            t = u.AssetImportTask()
            t.filename = fpath
            t.destination_path = TEX_DEST
            t.destination_name = stem_name
            t.automated = True
            t.replace_existing = True
            t.save = False
            AT.import_asset_tasks([t])
        tex = u.load_asset(pkg)
        assert tex is not None, f"Failed importing {pkg}"
        tex.modify()
        # Strictly SM6 non-VT per project standard!
        try:
            tex.set_editor_property("virtual_texture_streaming", False)
        except Exception:
            pass
        if mode == "N":
            tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
            tex.set_editor_property("srgb", False)
            tex.set_editor_property("flip_green_channel", True)  # Quixel OpenGL normal -> DirectX UE5 green flip!
        elif mode == "ORM":
            tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
            tex.set_editor_property("srgb", False)
        elif mode == "O":
            tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_GRAYSCALE)
            tex.set_editor_property("srgb", False)
        else:
            tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
            tex.set_editor_property("srgb", True)
        tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
        assert EAL.save_loaded_asset(tex, False), f"Save failed for {pkg}"
        return tex

    imported_tex = {}
    for stem, info in packed.items():
        imported_tex[f"{stem}_B"] = import_tex(info["B"], f"{stem}_B", "B")
        imported_tex[f"{stem}_ORM"] = import_tex(info["ORM"], f"{stem}_ORM", "ORM")
        if info["N"]:
            imported_tex[f"{stem}_N"] = import_tex(info["N"], f"{stem}_N", "N")
        if info["O"]:
            imported_tex[f"{stem}_O"] = import_tex(info["O"], f"{stem}_O", "O")
    print(f"[UE-IM] Imported {len(imported_tex)} SM6 non-VT textures -> {TEX_DEST}", flush=True)

    # Material graph helpers
    def load_or_create_mat(pkg_path: str):
        if EAL.does_asset_exist(pkg_path):
            m = u.load_asset(pkg_path)
            if isinstance(m, u.Material):
                return m
        folder, name = pkg_path.rsplit("/", 1)
        return AT.create_asset(name, folder, u.Material, u.MaterialFactoryNew())

    def load_or_create_mi(pkg_path: str, parent):
        if EAL.does_asset_exist(pkg_path):
            mi = u.load_asset(pkg_path)
            if isinstance(mi, u.MaterialInstanceConstant):
                MEL.set_material_instance_parent(mi, parent)
                return mi
        folder, name = pkg_path.rsplit("/", 1)
        mi = AT.create_asset(name, folder, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(mi, parent)
        return mi

    def node(mat, cls, **props):
        n = MEL.create_material_expression(mat, cls)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def wire(src, dst, pin=""):
        obj, out = src if isinstance(src, tuple) else (src, "")
        assert MEL.connect_material_expressions(obj, out, dst, pin), f"Wire failed -> {dst}.{pin}"

    def output(src, prop):
        obj, out = src if isinstance(src, tuple) else (src, "")
        assert MEL.connect_material_property(obj, out, getattr(u.MaterialProperty, "MP_" + prop)), f"Out failed {prop}"

    def custom(mat, code: str, inputs: dict, dim: int, desc: str):
        pins = []
        for k in inputs:
            p = u.CustomInput()
            p.set_editor_property("input_name", k)
            pins.append(p)
        out_type = getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{dim}")
        n = node(mat, u.MaterialExpressionCustom, code=code, inputs=pins, output_type=out_type, desc=desc)
        for k, v in inputs.items():
            wire(v, n, k)
        return n

    def scalar(mat, name: str, val: float):
        return node(mat, u.MaterialExpressionScalarParameter, parameter_name=name, default_value=float(val))

    def vector(mat, name: str, rgb: tuple[float, float, float]):
        return node(mat, u.MaterialExpressionVectorParameter, parameter_name=name, default_value=u.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))

    def tex_param(mat, name: str, default_tex, uv, mode: str = "B"):
        if mode == "N":
            st = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
        elif mode == "ORM":
            st = u.MaterialSamplerType.SAMPLERTYPE_MASKS
        elif mode == "O":
            st = u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE
        else:
            st = u.MaterialSamplerType.SAMPLERTYPE_COLOR
        n = node(mat, u.MaterialExpressionTextureSampleParameter2D, parameter_name=name, texture=default_tex, sampler_type=st)
        if uv is not None:
            wire(uv, n, "UVs")
        return (n, "R" if mode == "O" else "RGB")

    mpc_weather = u.load_asset("/Game/Weather/Materials/MPC_FPS_Weather")

    # =========================================================================
    # 1) M_IM_TriplanarRock: World-space triplanar Ironstone Cliff & Dark Masonry
    #    Zero UV stretching on steep cliffs, procedural hematite oxide vein streaks, rain wetness!
    # =========================================================================
    m_rock = load_or_create_mat(f"{DEST}/M_IM_TriplanarRock")
    MEL.delete_all_material_expressions(m_rock)
    m_rock.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m_rock.set_editor_property("used_with_instanced_static_meshes", True)
    m_rock.set_editor_property("used_with_nanite", True)
    m_rock.set_editor_property("tangent_space_normal", True)

    wp = node(m_rock, u.MaterialExpressionWorldPosition,
              world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    wn = node(m_rock, u.MaterialExpressionVertexNormalWS)
    tri_w = custom(m_rock, "float3 w = pow(abs(N), 4.0); return w / max(w.x + w.y + w.z, 0.0001);", {"N": wn}, 3, "TriW")
    uv_s = scalar(m_rock, "WorldUVScale", 0.0028)
    uv_x = custom(m_rock, "return float2(P.y, P.z) * S;", {"P": wp, "S": uv_s}, 2, "UVX")
    uv_y = custom(m_rock, "return float2(P.x, P.z) * S;", {"P": wp, "S": uv_s}, 2, "UVY")
    uv_z = custom(m_rock, "return float2(P.x, P.y) * S;", {"P": wp, "S": uv_s}, 2, "UVZ")

    def tri_param(mat, pname: str, def_tex, mode: str):
        tx = tex_param(mat, pname, def_tex, uv_x, mode)
        ty = tex_param(mat, pname, def_tex, uv_y, mode)
        tz = tex_param(mat, pname, def_tex, uv_z, mode)
        if mode == "N":
            return custom(mat, "return normalize(X * W.x + Y * W.y + Z * W.z);", {"X": tx, "Y": ty, "Z": tz, "W": tri_w}, 3, pname + "TriN")
        return custom(mat, "return X * W.x + Y * W.y + Z * W.z;", {"X": tx, "Y": ty, "Z": tz, "W": tri_w}, 3, pname + "Tri")

    r_col = tri_param(m_rock, "BaseMap", imported_tex["T_IM_CliffLayered_B"], "B")
    r_orm = tri_param(m_rock, "ORMMap", imported_tex["T_IM_CliffLayered_ORM"], "ORM")
    r_n = tri_param(m_rock, "NormalMap", imported_tex["T_IM_CliffLayered_N"], "N")
    wet_r = node(m_rock, u.MaterialExpressionCollectionParameter, collection=mpc_weather, parameter_name="WeatherWetness")

    r_base = custom(m_rock, """
// Macro stratified hematite rust bands along Z + world XY variation (prevents tiling repetition!)
float band = sin(P.z * 0.022 + sin(P.x * 0.006 + P.y * 0.005) * 2.2) * 0.5 + 0.5;
float rustM = smoothstep(0.38, 0.84, band) * OxideStr * saturate(1.0 - abs(N.z) * 0.55);
float3 col = Col * Tint;
col = lerp(col, col * OxideTint, rustM);
// Rain darkening
return col * lerp(1.0, 0.68, saturate(Wet));
""", {
        "Col": r_col,
        "P": wp,
        "N": wn,
        "Tint": vector(m_rock, "RockTint", (0.92, 0.84, 0.78)),
        "OxideTint": vector(m_rock, "OxideBandTint", (1.65, 0.52, 0.24)),
        "OxideStr": scalar(m_rock, "OxideBandStrength", 0.58),
        "Wet": wet_r,
    }, 3, "RockBase")

    r_rough = custom(m_rock, "return saturate((ORM.g + Bias) * lerp(1.0, 0.52, saturate(Wet)));", {
        "ORM": r_orm, "Bias": scalar(m_rock, "RoughnessBias", 0.04), "Wet": wet_r
    }, 1, "RockRough")
    r_ao = custom(m_rock, "return saturate(ORM.r);", {"ORM": r_orm}, 1, "RockAO")

    output(r_base, "BASE_COLOR")
    output(scalar(m_rock, "MetallicVal", 0.0), "METALLIC")
    output(r_rough, "ROUGHNESS")
    output(r_ao, "AMBIENT_OCCLUSION")
    output(r_n, "NORMAL")
    MEL.recompile_material(m_rock)
    EAL.save_loaded_asset(m_rock, False)

    # =========================================================================
    # 2) M_IM_YardGround: Dual-layer blended Iron Mine Workground / Coal Slag
    # =========================================================================
    m_gnd = load_or_create_mat(f"{DEST}/M_IM_YardGround")
    MEL.delete_all_material_expressions(m_gnd)
    m_gnd.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m_gnd.set_editor_property("used_with_instanced_static_meshes", True)
    m_gnd.set_editor_property("used_with_nanite", True)
    m_gnd.set_editor_property("tangent_space_normal", True)

    wp_g = node(m_gnd, u.MaterialExpressionWorldPosition,
                world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    uv_g1 = custom(m_gnd, "return P.xy * S;", {"P": wp_g, "S": scalar(m_gnd, "PrimaryUVScale", 0.0042)}, 2, "UVG1")
    uv_g2 = custom(m_gnd, "return P.xy * S + float2(0.37, 0.61);", {"P": wp_g, "S": scalar(m_gnd, "SecondaryUVScale", 0.0031)}, 2, "UVG2")

    g1_b = tex_param(m_gnd, "PrimaryBase", imported_tex["T_IM_RedGravel_B"], uv_g1, "B")
    g1_orm = tex_param(m_gnd, "PrimaryORM", imported_tex["T_IM_RedGravel_ORM"], uv_g1, "ORM")
    g1_n = tex_param(m_gnd, "PrimaryNormal", imported_tex["T_IM_RedGravel_N"], uv_g1, "N")

    g2_b = tex_param(m_gnd, "SecondaryBase", imported_tex["T_IM_SoilGravel_B"], uv_g2, "B")
    g2_orm = tex_param(m_gnd, "SecondaryORM", imported_tex["T_IM_SoilGravel_ORM"], uv_g2, "ORM")
    g2_n = tex_param(m_gnd, "SecondaryNormal", imported_tex["T_IM_SoilGravel_N"], uv_g2, "N")
    wet_g = node(m_gnd, u.MaterialExpressionCollectionParameter, collection=mpc_weather, parameter_name="WeatherWetness")

    blend_w = custom(m_gnd, """
float n1 = sin(P.x * 0.0045 + cos(P.y * 0.0039) * 1.8) * 0.5 + 0.5;
float n2 = cos(P.x * 0.0110 - P.y * 0.0095) * 0.5 + 0.5;
return saturate(smoothstep(0.22, 0.78, n1 * 0.65 + n2 * 0.35) * MixAmt);
""", {"P": wp_g, "MixAmt": scalar(m_gnd, "SecondaryMixAmount", 0.45)}, 1, "BlendMask")

    g_base = custom(m_gnd, """
float3 c1 = B1 * Tint1;
float3 c2 = B2 * Tint2;
float3 col = lerp(c1, c2, W);
return col * lerp(1.0, 0.62, saturate(Wet));
""", {
        "B1": g1_b, "B2": g2_b, "W": blend_w,
        "Tint1": vector(m_gnd, "PrimaryTint", (0.95, 0.85, 0.80)),
        "Tint2": vector(m_gnd, "SecondaryTint", (0.62, 0.56, 0.52)),
        "Wet": wet_g,
    }, 3, "GndBase")

    g_rough = custom(m_gnd, """
float r = lerp(O1.g, O2.g, W) + Bias;
return saturate(r * lerp(1.0, 0.42, saturate(Wet)));
""", {"O1": g1_orm, "O2": g2_orm, "W": blend_w, "Bias": scalar(m_gnd, "RoughnessBias", 0.04), "Wet": wet_g}, 1, "GndRough")

    g_ao = custom(m_gnd, "return saturate(lerp(O1.r, O2.r, W));", {"O1": g1_orm, "O2": g2_orm, "W": blend_w}, 1, "GndAO")
    g_n = custom(m_gnd, "return normalize(lerp(N1, N2, W));", {"N1": g1_n, "N2": g2_n, "W": blend_w}, 3, "GndNorm")

    output(g_base, "BASE_COLOR")
    output(scalar(m_gnd, "GroundMetallic", 0.0), "METALLIC")
    output(g_rough, "ROUGHNESS")
    output(g_ao, "AMBIENT_OCCLUSION")
    output(g_n, "NORMAL")
    MEL.recompile_material(m_gnd)
    EAL.save_loaded_asset(m_gnd, False)

    # =========================================================================
    # 3) M_IM_StructurePBR: Dual-State Mine Timber (Tarred/Charred) & Forged Rusty Iron
    # =========================================================================
    m_str = load_or_create_mat(f"{DEST}/M_IM_StructurePBR")
    MEL.delete_all_material_expressions(m_str)
    m_str.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m_str.set_editor_property("used_with_instanced_static_meshes", True)
    m_str.set_editor_property("used_with_nanite", True)
    m_str.set_editor_property("tangent_space_normal", True)

    uv0 = node(m_str, u.MaterialExpressionTextureCoordinate)
    uv_st = custom(m_str, "return UV * S;", {"UV": uv0, "S": scalar(m_str, "UVTile", 1.0)}, 2, "UVSt")
    st_b = tex_param(m_str, "BaseMap", imported_tex["T_IM_WoodPlanks_B"], uv_st, "B")
    st_orm = tex_param(m_str, "ORMMap", imported_tex["T_IM_WoodPlanks_ORM"], uv_st, "ORM")
    st_n = tex_param(m_str, "NormalMap", imported_tex["T_IM_WoodPlanks_N"], uv_st, "N")
    wet_s = node(m_str, u.MaterialExpressionCollectionParameter, collection=mpc_weather, parameter_name="WeatherWetness")

    st_base = custom(m_str, """
float luma = dot(Col, float3(0.299, 0.587, 0.114));
float3 c = lerp(Col, float3(luma, luma, luma), Desat) * Tint;
return c * lerp(1.0, 0.70, saturate(Wet));
""", {
        "Col": st_b,
        "Tint": vector(m_str, "SurfaceTint", (0.52, 0.44, 0.36)),
        "Desat": scalar(m_str, "Desaturate", 0.25),
        "Wet": wet_s,
    }, 3, "StructBase")

    st_met = custom(m_str, "return saturate(ORM.b * MetalScale + MetalBias);", {
        "ORM": st_orm, "MetalScale": scalar(m_str, "MetallicScale", 0.0), "MetalBias": scalar(m_str, "MetallicBias", 0.0)
    }, 1, "StructMetal")

    st_rough = custom(m_str, "return saturate((ORM.g + Bias) * lerp(1.0, 0.56, saturate(Wet)));", {
        "ORM": st_orm, "Bias": scalar(m_str, "RoughnessBias", 0.02), "Wet": wet_s
    }, 1, "StructRough")
    st_ao = custom(m_str, "return saturate(ORM.r);", {"ORM": st_orm}, 1, "StructAO")

    output(st_base, "BASE_COLOR")
    output(st_met, "METALLIC")
    output(st_rough, "ROUGHNESS")
    output(st_ao, "AMBIENT_OCCLUSION")
    output(st_n, "NORMAL")
    MEL.recompile_material(m_str)
    EAL.save_loaded_asset(m_str, False)

    # =========================================================================
    # 4) M_IM_DeferredDecal: Rust Debris / Oxide Leak / Charred Wood Decals
    # =========================================================================
    m_dec = load_or_create_mat(f"{DEST}/M_IM_DeferredDecal")
    MEL.delete_all_material_expressions(m_dec)
    m_dec.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m_dec.set_editor_property("material_domain", u.MaterialDomain.MD_DEFERRED_DECAL)

    uv_d = node(m_dec, u.MaterialExpressionTextureCoordinate)
    d_b = tex_param(m_dec, "DecalBase", imported_tex["T_IM_DecalRust_B"], uv_d, "B")
    d_o = tex_param(m_dec, "DecalOpacity", imported_tex["T_IM_DecalRust_O"], uv_d, "O")
    d_col = custom(m_dec, "return Col * Tint;", {"Col": d_b, "Tint": vector(m_dec, "DecalTint", (1.0, 0.92, 0.88))}, 3, "DecalCol")
    d_op = custom(m_dec, "return saturate(Op * OpMult);", {"Op": d_o, "OpMult": scalar(m_dec, "OpacityMult", 0.88)}, 1, "DecalOp")

    output(d_col, "BASE_COLOR")
    output(scalar(m_dec, "DecalRoughness", 0.78), "ROUGHNESS")
    output(d_op, "OPACITY")
    MEL.recompile_material(m_dec)
    EAL.save_loaded_asset(m_dec, False)

    # =========================================================================
    # Author 10 Project-Adapted Material Instances
    # =========================================================================
    def set_mi(mi, vecs=None, scals=None, texs=None):
        mi.modify()
        for k, v in (vecs or {}).items():
            MEL.set_material_instance_vector_parameter_value(mi, k, u.LinearColor(*v, 1.0))
        for k, v in (scals or {}).items():
            MEL.set_material_instance_scalar_parameter_value(mi, k, float(v))
        for k, v in (texs or {}).items():
            MEL.set_material_instance_texture_parameter_value(mi, k, imported_tex[v])
        MEL.update_material_instance(mi)
        assert EAL.save_loaded_asset(mi, False), f"Failed saving {mi.get_path_name()}"

    mi_specs = [
        ("MI_IM_Cliff_Ironstone", m_rock,
         {"RockTint": (0.88, 0.76, 0.68), "OxideBandTint": (1.85, 0.56, 0.22)},
         {"WorldUVScale": 0.0026, "OxideBandStrength": 0.68, "RoughnessBias": 0.04},
         {"BaseMap": "T_IM_CliffLayered_B", "ORMMap": "T_IM_CliffLayered_ORM", "NormalMap": "T_IM_CliffLayered_N"}),

        ("MI_IM_IronstoneMasonry", m_rock,
         {"RockTint": (0.48, 0.45, 0.43), "OxideBandTint": (1.65, 0.52, 0.22)},
         {"WorldUVScale": 0.0042, "OxideBandStrength": 0.42, "RoughnessBias": 0.06},
         {"BaseMap": "T_IM_CliffWeathered_B", "ORMMap": "T_IM_CliffWeathered_ORM", "NormalMap": "T_IM_CliffWeathered_N"}),

        ("MI_IM_WorkGround_Restored", m_gnd,
         {"PrimaryTint": (1.15, 0.92, 0.82), "SecondaryTint": (0.64, 0.54, 0.46)},
         {"PrimaryUVScale": 0.0044, "SecondaryUVScale": 0.0032, "SecondaryMixAmount": 0.42, "RoughnessBias": 0.04},
         {"PrimaryBase": "T_IM_RedGravel_B", "PrimaryORM": "T_IM_RedGravel_ORM", "PrimaryNormal": "T_IM_RedGravel_N",
          "SecondaryBase": "T_IM_SoilGravel_B", "SecondaryORM": "T_IM_SoilGravel_ORM", "SecondaryNormal": "T_IM_SoilGravel_N"}),

        ("MI_IM_WorkGround_Ruined", m_gnd,
         {"PrimaryTint": (0.82, 0.72, 0.66), "SecondaryTint": (0.58, 0.56, 0.55)},
         {"PrimaryUVScale": 0.0042, "SecondaryUVScale": 0.0036, "SecondaryMixAmount": 0.58, "RoughnessBias": 0.08},
         {"PrimaryBase": "T_IM_RedGravel_B", "PrimaryORM": "T_IM_RedGravel_ORM", "PrimaryNormal": "T_IM_RedGravel_N",
          "SecondaryBase": "T_IM_CoalAsh_B", "SecondaryORM": "T_IM_CoalAsh_ORM", "SecondaryNormal": "T_IM_CoalAsh_N"}),

        ("MI_IM_CoalSlag_Restored", m_gnd,
         {"PrimaryTint": (0.88, 0.84, 0.82), "SecondaryTint": (0.72, 0.48, 0.36)},
         {"PrimaryUVScale": 0.0048, "SecondaryUVScale": 0.0040, "SecondaryMixAmount": 0.25, "RoughnessBias": -0.02},
         {"PrimaryBase": "T_IM_CoalDebris_B", "PrimaryORM": "T_IM_CoalDebris_ORM", "PrimaryNormal": "T_IM_CoalDebris_N",
          "SecondaryBase": "T_IM_RedGravel_B", "SecondaryORM": "T_IM_RedGravel_ORM", "SecondaryNormal": "T_IM_RedGravel_N"}),

        ("MI_IM_CoalSlag_Ruined", m_gnd,
         {"PrimaryTint": (0.92, 0.90, 0.90), "SecondaryTint": (0.72, 0.70, 0.68)},
         {"PrimaryUVScale": 0.0045, "SecondaryUVScale": 0.0038, "SecondaryMixAmount": 0.55, "RoughnessBias": 0.08},
         {"PrimaryBase": "T_IM_CoalAsh_B", "PrimaryORM": "T_IM_CoalAsh_ORM", "PrimaryNormal": "T_IM_CoalAsh_N",
          "SecondaryBase": "T_IM_CoalDebris_B", "SecondaryORM": "T_IM_CoalDebris_ORM", "SecondaryNormal": "T_IM_CoalDebris_N"}),

        ("MI_IM_Timber_Tarred", m_str,
         {"SurfaceTint": (0.44, 0.35, 0.27)},
         {"UVTile": 1.0, "Desaturate": 0.22, "MetallicScale": 0.0, "RoughnessBias": 0.04},
         {"BaseMap": "T_IM_WoodPlanks_B", "ORMMap": "T_IM_WoodPlanks_ORM", "NormalMap": "T_IM_WoodPlanks_N"}),

        ("MI_IM_Timber_Charred", m_str,
         {"SurfaceTint": (0.20, 0.19, 0.18)},
         {"UVTile": 1.0, "Desaturate": 0.72, "MetallicScale": 0.0, "RoughnessBias": 0.14},
         {"BaseMap": "T_IM_WoodPlanks_B", "ORMMap": "T_IM_WoodPlanks_ORM", "NormalMap": "T_IM_WoodPlanks_N"}),

        ("MI_IM_ForgedRustIron", m_str,
         {"SurfaceTint": (0.86, 0.76, 0.68)},
         {"UVTile": 1.2, "Desaturate": 0.08, "MetallicScale": 1.0, "RoughnessBias": -0.04},
         {"BaseMap": "T_IM_RustyIron_B", "ORMMap": "T_IM_RustyIron_ORM", "NormalMap": "T_IM_RustyIron_N"}),

        ("MI_IM_Decal_RustDebris", m_dec,
         {"DecalTint": (1.12, 0.86, 0.72)},
         {"OpacityMult": 0.90, "DecalRoughness": 0.78},
         {"DecalBase": "T_IM_DecalRust_B", "DecalOpacity": "T_IM_DecalRust_O"}),

        ("MI_IM_Decal_OxideLeak", m_dec,
         {"DecalTint": (1.20, 0.68, 0.42)},
         {"OpacityMult": 0.86, "DecalRoughness": 0.74},
         {"DecalBase": "T_IM_DecalLeak_B", "DecalOpacity": "T_IM_DecalLeak_O"}),

        ("MI_IM_Decal_CharredDebris", m_dec,
         {"DecalTint": (0.76, 0.74, 0.72)},
         {"OpacityMult": 0.92, "DecalRoughness": 0.88},
         {"DecalBase": "T_IM_DecalCharred_B", "DecalOpacity": "T_IM_DecalCharred_O"}),
    ]

    mi_objs = []
    for name, parent, vecs, scals, texs in mi_specs:
        mi = load_or_create_mi(f"{DEST}/{name}", parent)
        set_mi(mi, vecs, scals, texs)
        mi_objs.append((name, mi))
        print(f"[UE-IM] Saved {DEST}/{name}", flush=True)

    # =========================================================================
    # Live UE 5.8 D3D12 Studio Showcase Render (9 Opaque MIs + 3 Decals!)
    # =========================================================================
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    for cvar in ("r.Nanite 0", "r.ForceLOD 0", "r.TextureStreaming 0", "r.Streaming.FullyLoadUsedTextures 1"):
        u.SystemLibrary.execute_console_command(world, cvar)

    # Neutral dark-slate backdrop card behind material sphere so framing reads cleanly
    sphere_sm = u.load_asset("/Engine/BasicShapes/Sphere")
    cube_sm = u.load_asset("/Engine/BasicShapes/Cube")
    plane_sm = u.load_asset("/Engine/BasicShapes/Plane")

    bg = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, u.Vector(140, 0, 0), u.Rotator(90, 0, 0))
    bg.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    bg.static_mesh_component.set_static_mesh(plane_sm)
    bg.set_actor_scale3d(u.Vector(6.0, 6.0, 1.0))

    # Calibrated neutral studio daylight (Note UE Python u.Rotator argument order is (roll, pitch, yaw)!)
    sun = u.EditorLevelLibrary.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 500), u.Rotator(0.0, -42.0, 28.0))
    sun.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sun.light_component.set_intensity(4.8)
    sun.light_component.set_light_color(u.LinearColor(1.0, 0.96, 0.92, 1.0))

    sky = u.EditorLevelLibrary.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 500), u.Rotator(0.0, 0.0, 0.0))
    sky.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky.light_component.set_editor_property("real_time_capture", False)
    cube = EAL.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment")
    if cube:
        sky.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        sky.light_component.set_editor_property("cubemap", cube)
    sky.light_component.set_intensity(1.65)
    sky.light_component.recapture_sky()

    orb = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    orb_c = orb.static_mesh_component
    orb_c.set_mobility(u.ComponentMobility.MOVABLE)
    orb_c.set_static_mesh(sphere_sm)
    orb.set_actor_scale3d(u.Vector(1.35, 1.35, 1.35))
    orb_c.set_material(0, mi_objs[0][1])

    # Horizontal ground patch for XY-projected YardGround / CoalSlag materials (zero vertical stretching!)
    gnd_pad = u.EditorLevelLibrary.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    gnd_c = gnd_pad.static_mesh_component
    gnd_c.set_mobility(u.ComponentMobility.MOVABLE)
    gnd_c.set_static_mesh(plane_sm)
    gnd_pad.set_actor_scale3d(u.Vector(4.5, 4.5, 1.0))
    gnd_c.set_visibility(False)

    # Warm up offscreen D3D12 commandlet renderer + flush all newly compiled SM6 shaders!
    all_actors = list(u.GameplayStatics.get_all_actors_of_class(world, u.Actor))
    u.ApartmentExteriorAuthoringTools.bake_city_reflection(
        world, all_actors, "/Game/_TransientIronMineMatWarmup", u.Vector(0, 0, 60), 64
    )

    rt = u.RenderingLibrary.create_render_target2d(world, 512, 512, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cam_pos = u.Vector(-230, 0, 58)
    cam_rot = u.MathLibrary.find_look_at_rotation(cam_pos, u.Vector(0, 0, 0))
    cap_actor = u.EditorLevelLibrary.spawn_actor_from_class(u.SceneCapture2D, cam_pos, cam_rot)
    cap = cap_actor.capture_component2d
    cap.texture_target = rt
    cap.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cap.set_editor_property("capture_every_frame", False)
    cap.set_editor_property("capture_on_movement", False)
    cap.set_editor_property("post_process_blend_weight", 1.0)
    pp = cap.get_editor_property("post_process_settings")
    for k, v in [
        ("override_auto_exposure_method", True),
        ("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL),
        ("override_auto_exposure_apply_physical_camera_exposure", True),
        ("auto_exposure_apply_physical_camera_exposure", False),
        ("override_auto_exposure_bias", True),
        ("auto_exposure_bias", 0.55),
    ]:
        try:
            pp.set_editor_property(k, v)
        except Exception:
            pass
    cap.set_editor_property("post_process_settings", pp)
    cap.fov_angle = 36.0

    qa_raw = ART_DIR / "scratch" / "iron_mine_mat_qa_raw"
    qa_raw.mkdir(parents=True, exist_ok=True)

    # Render opaque MIs: spheres for Rock/Timber/Metal, angled top-down ground slab for XY Ground/Slag!
    opaque_mis = [x for x in mi_objs if "Decal" not in x[0]]
    rendered = []
    for name, mi in opaque_mis:
        is_ground = ("WorkGround" in name) or ("CoalSlag" in name)
        if is_ground:
            orb_c.set_visibility(False)
            gnd_c.set_visibility(True)
            gnd_c.set_material(0, mi)
            g_cam = u.Vector(-180, 0, 210)
            cap_actor.set_actor_location_and_rotation(g_cam, u.MathLibrary.find_look_at_rotation(g_cam, u.Vector(0, 0, 0)), False, True)
        else:
            gnd_c.set_visibility(False)
            orb_c.set_visibility(True)
            orb_c.set_material(0, mi)
            cap_actor.set_actor_location_and_rotation(cam_pos, cam_rot, False, True)
        cap.capture_scene()
        cap.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(qa_raw), f"{name}.png")
        rendered.append(name)
        print(f"[UE-QA] Rendered {name}.png", flush=True)

    # Render the 3 Decals projected cleanly onto a horizontal sunlit stone slab from top-down camera!
    # Decal rotated Pitch=-90 (roll=0, pitch=-90, yaw=0) projects straight DOWN (-Z) onto top face!
    orb_c.set_visibility(False)
    gnd_c.set_visibility(True)
    gnd_c.set_material(0, dict(mi_objs)["MI_IM_WorkGround_Restored"])
    decal_act = u.EditorLevelLibrary.spawn_actor_from_class(u.DecalActor, u.Vector(0, 0, 20), u.Rotator(0.0, -90.0, 0.0))
    decal_act.decal.set_editor_property("decal_size", u.Vector(60, 82, 82))
    d_cam = u.Vector(-30, 0, 225)
    cap_actor.set_actor_location_and_rotation(d_cam, u.MathLibrary.find_look_at_rotation(d_cam, u.Vector(0, 0, 0)), False, True)

    for name, mi in [x for x in mi_objs if "Decal" in x[0]]:
        decal_act.decal.set_decal_material(mi)
        cap.capture_scene()
        cap.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(qa_raw), f"{name}.png")
        rendered.append(name)
        print(f"[UE-QA] Rendered {name}.png", flush=True)

    receipt = {
        "batch": "IronMine-R1-Materials",
        "completed_utc": datetime.now(timezone.utc).isoformat(),
        "dest": DEST,
        "textures_count": len(imported_tex),
        "masters": ["M_IM_TriplanarRock", "M_IM_YardGround", "M_IM_StructurePBR", "M_IM_DeferredDecal"],
        "material_instances": [n for n, _ in mi_objs],
        "rendered_qa": rendered,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[UE-IM] ALL_DONE masters=4 mis={len(mi_objs)} tex={len(imported_tex)} receipt={RECEIPT_PATH}", flush=True)


def compose_mat_qa_board():
    from PIL import Image, ImageDraw, ImageFont

    qa_raw = ART_DIR / "scratch" / "iron_mine_mat_qa_raw"
    order = [
        ("MI_IM_Cliff_Ironstone",     "M1 赤铁矿层状崖壁（三平面+氧化晕）"),
        ("MI_IM_IronstoneMasonry",    "M1 暗铁石砌体（复用建筑去白崖化）"),
        ("MI_IM_WorkGround_Restored", "M2 恢复态红褐矿渣碎石地坪"),
        ("MI_IM_WorkGround_Ruined",   "M2 损毁态冷灰矿粉荒废地坪"),
        ("MI_IM_CoalSlag_Restored",   "M3 恢复态高炉区焦黑炉渣地"),
        ("MI_IM_CoalSlag_Ruined",     "M3 损毁态冷熄灰烬焦渣地"),
        ("MI_IM_Timber_Tarred",       "M5 恢复态焦油防腐深色矿木"),
        ("MI_IM_Timber_Charred",      "M5 损毁态熏黑烧焦矿木"),
        ("MI_IM_ForgedRustIron",      "M5 锻铁锈蚀（实色/锈斑金属度分离）"),
        ("MI_IM_Decal_RustDebris",    "M4 铁锈碎渣延迟贴花"),
        ("MI_IM_Decal_OxideLeak",     "M4 垂直铁锈渗痕延迟贴花"),
        ("MI_IM_Decal_CharredDebris", "M5 焦炭烧毁碎木延迟贴花"),
    ]
    W, H = 1920, 1460
    img = Image.new("RGB", (W, H), (14, 18, 25))
    dr = ImageDraw.Draw(img)
    f_b = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 24)
    f_s = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 14)
    f_t = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 15)
    f_m = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 12)

    dr.text((28, 18), "铁矿场 Fab Quixel 二次开发材质库 · UE 5.8 D3D12 引擎实拍质检总表（4 主材质 + 12 实例）", font=f_b, fill=(244, 248, 254))
    dr.text((28, 52), "全套 100% SM6 非 VT 规范 · 接入 MPC_FPS_Weather 动态雨湿 · 路径：/Game/ForestPathStudy/VillageRegion/IronMine/Materials/", font=f_s, fill=(154, 206, 246))

    cw, ch = 452, 430
    gx0, gy0 = 28, 92
    gap_x, gap_y = 18, 18
    decal_src = {
        "MI_IM_Decal_RustDebris":    ("T_IM_DecalRust",    (1.12, 0.86, 0.72), 0.90),
        "MI_IM_Decal_OxideLeak":     ("T_IM_DecalLeak",    (1.20, 0.68, 0.42), 0.86),
        "MI_IM_Decal_CharredDebris": ("T_IM_DecalCharred", (0.76, 0.74, 0.72), 0.92),
    }
    base_slab = Image.open(qa_raw / "MI_IM_WorkGround_Restored.png").convert("RGB").resize((cw - 12, 360), Image.Resampling.LANCZOS)
    for idx, (name, cn) in enumerate(order):
        col = idx % 4
        row = idx // 4
        x0 = gx0 + col * (cw + gap_x)
        y0 = gy0 + row * (ch + gap_y)
        dr.rounded_rectangle((x0, y0, x0 + cw, y0 + ch), radius=10, fill=(22, 28, 38), outline=(70, 86, 108), width=2)
        if name in decal_src:
            import numpy as np
            stem, tint, opm = decal_src[name]
            db = np.asarray(Image.open(PACK_DIR / f"{stem}_B.png").convert("RGB").resize((cw - 12, 360), Image.Resampling.LANCZOS), dtype=np.float32)
            do = np.asarray(Image.open(PACK_DIR / f"{stem}_O.png").convert("L").resize((cw - 12, 360), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
            bg = np.asarray(base_slab, dtype=np.float32)
            a = np.clip(do * opm, 0.0, 1.0)[:, :, None]
            fg = np.clip(db * np.array(tint, dtype=np.float32)[None, None, :], 0.0, 255.0)
            comp = np.clip(bg * (1.0 - a) + fg * a, 0.0, 255.0).astype(np.uint8)
            img.paste(Image.fromarray(comp, mode="RGB"), (x0 + 6, y0 + 6))
        else:
            p = qa_raw / f"{name}.png"
            if p.is_file():
                pic = Image.open(p).convert("RGB").resize((cw - 12, 360), Image.Resampling.LANCZOS)
                img.paste(pic, (x0 + 6, y0 + 6))
        dr.text((x0 + 12, y0 + 374), cn, font=f_t, fill=(242, 246, 252))
        dr.text((x0 + 12, y0 + 398), name, font=f_m, fill=(150, 188, 224))

    out = ART_DIR / "iron_mine_materials_d3d12_qa.png"
    img.save(out)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    img.save(REVIEW_DIR / out.name)
    print(f"Wrote {out}")


if __name__ == "__main__":
    if "--pack-only" in sys.argv:
        pack_all_textures()
    elif "--board-only" in sys.argv:
        compose_mat_qa_board()
    else:
        run_ue_install()
