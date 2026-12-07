"""FPSGAME Apprentice Staff Upgrade (2026-12-04) — Headless UE 5.8 Asset, Material, VFX & 4-LOD Installer.

Runs inside an isolated UE 5.8 Host (no Game DLL needed) so it executes fast, compiles all materials to
SM6 cleanly, generates 4-level LODs on high-poly static staff parts, upgrades crowns/runes/tails/grips/heads/
mana-lines/GPU-VFX, and preserves every existing runtime package path under:
  /Game/Weapons/ApprenticeStaff20260927/...
  /Game/UI/GunsmithWorkbench/M_StaffQuartzPreviewV23
"""
from __future__ import annotations

import json
import traceback
from pathlib import Path
import unreal as u

MANIFEST_PATH = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaff20261204\Export\manifest.json")
BATCH_DIR = Path(r"F:\FPSGAMEData\ArtProduction\ApprenticeStaff\Upgrade20261204")
BATCH_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = BATCH_DIR / "install_receipt.json"

LEGACY_V38_DIR = Path(r"D:\FPS3D\FPSGAME\SourceAssets\ApprenticeStaff20260927\ElementHeadsV38")
LEGACY_RUNE_DIR = Path(r"D:\FPS3D\FPSGAME\SourceAssets\ApprenticeStaff20260927\RuneRefinement20261009")
LEGACY_TAIL_JSON = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\staff-tail-dynamics.json")

BASE = "/Game/Weapons/ApprenticeStaff20260927"
UPG = BASE + "/Upgrade20261204"
QUARTZ_WORLD = BASE + "/QuartzAimV22/Materials/M_Staff_QuartzDenseV22"
QUARTZ_PREVIEW = "/Game/UI/GunsmithWorkbench/M_StaffQuartzPreviewV23"
VFX_NOISE = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_01"
VFX_SMOKE = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Smoke_01"

EAL = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
MEL = u.MaterialEditingLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

LOD_SPEC = (
    (1.00, 1.00),
    (0.35, 0.30),
    (0.12, 0.12),
    (0.04, 0.04),
)

receipt = {
    "batch": "ApprenticeStaffUpgrade20261204",
    "complete": False,
    "textures": [],
    "materials": {},
    "meshes": {},
    "lods": {},
    "errors": [],
}


def flush_receipt():
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")


def save_asset(obj) -> str:
    if not obj or not EAL.save_loaded_asset(obj, False):
        raise RuntimeError(f"Failed to save asset: {obj}")
    return obj.get_path_name()


def ensure_mat(asset_path: str) -> u.Material:
    folder, name = asset_path.rsplit("/", 1)
    EAL.make_directory(folder)
    mat = u.load_asset(asset_path) if EAL.does_asset_exist(asset_path) else None
    if not mat:
        mat = AT.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Cannot create/load material: {asset_path}")
    # Safe reset from any prior ThinTranslucent / Substrate mode before clearing expressions
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("tangent_space_normal", True)
    mat.set_editor_property("refraction_method", u.RefractionMode.RM_NONE)
    for expr in list(MEL.get_material_expressions(mat)):
        MEL.delete_material_expression(mat, expr)
    return mat


class MatGraph:
    def __init__(self, asset_path: str):
        self.path = asset_path
        self.mat = ensure_mat(asset_path)
        self.idx = 0

    def node(self, cls, **props):
        ex = MEL.create_material_expression(self.mat, cls, -1600 + (self.idx % 7) * 220, (self.idx // 7) * 210)
        self.idx += 1
        for k, v in props.items():
            ex.set_editor_property(k, v)
        return ex

    def scalar(self, val: float, name: str | None = None, cpd_index: int | None = None):
        if name:
            props = dict(parameter_name=name, default_value=float(val))
            if cpd_index is not None:
                props["use_custom_primitive_data"] = True
                props["primitive_data_index"] = int(cpd_index)
            return self.node(u.MaterialExpressionScalarParameter, **props)
        return self.node(u.MaterialExpressionConstant, r=float(val))

    def color(self, rgb, name: str | None = None, cpd_index: int | None = None):
        lc = u.LinearColor(float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0)
        if name:
            props = dict(parameter_name=name, default_value=lc)
            if cpd_index is not None:
                props["use_custom_primitive_data"] = True
                props["primitive_data_index"] = int(cpd_index)
            return self.node(u.MaterialExpressionVectorParameter, **props)
        return self.node(u.MaterialExpressionConstant3Vector, constant=lc)

    def wire(self, src, dst, pin: str, out_ch: str = ""):
        names = [str(n) for n in MEL.get_material_expression_input_names(dst)]
        norm = lambda s: s.replace(" ", "").replace("_", "").lower()
        actual = next((n for n in names if norm(n) == norm(pin)), None)
        if actual is None and pin == "Input" and names:
            actual = names[0]
        if actual is None:
            raise RuntimeError(f"Wire pin not found in {self.path}: {src} -> {dst}.{pin} (avail={names})")
        ok = MEL.connect_material_expressions(src, out_ch, dst, actual)
        if not ok and out_ch == "RGB":
            ok = MEL.connect_material_expressions(src, "", dst, actual)
        if not ok:
            raise RuntimeError(f"Wire failed in {self.path}: {src}.{out_ch} -> {dst}.{actual} (avail={names})")

    def out(self, src, prop, out_ch: str = ""):
        if not MEL.connect_material_property(src, out_ch, prop):
            raise RuntimeError(f"Output wire failed in {self.path}: {prop}")

    def tex(self, asset, sampler_type, uv=None):
        t = self.node(u.MaterialExpressionTextureSample, texture=asset, sampler_type=sampler_type)
        if uv is not None:
            self.wire(uv, t, "UVs")
        return t

    def tex_obj(self, asset, sampler_type):
        return self.node(u.MaterialExpressionTextureObject, texture=asset, sampler_type=sampler_type)

    def custom(self, desc: str, code: str, inputs: dict, width: int = 3):
        ex = self.node(
            u.MaterialExpressionCustom,
            description=desc,
            code=code,
            output_type=getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{width}"),
        )
        pins = []
        for nm in inputs:
            ci = u.CustomInput()
            ci.set_editor_property("input_name", nm)
            pins.append(ci)
        ex.set_editor_property("inputs", pins)
        for nm, src in inputs.items():
            if isinstance(src, tuple):
                self.wire(src[0], ex, nm, src[1])
            else:
                self.wire(src, ex, nm)
        return ex

    def local_pos(self):
        wp = self.node(
            u.MaterialExpressionWorldPosition,
            world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS,
        )
        lp = self.node(
            u.MaterialExpressionTransformPosition,
            transform_source_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
            transform_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL,
        )
        self.wire(wp, lp, "Input")
        return lp

    def finish(self) -> u.Material:
        errs = MEL.recompile_material(self.mat)
        err_list = [str(e) for e in errs] if errs else []
        receipt["materials"][self.path] = {"compile_errors": err_list}
        if err_list:
            raise RuntimeError(f"SM6 compile errors in {self.path}: {err_list}")
        save_asset(self.mat)
        print(f"MAT_SAVED {self.path}", flush=True)
        return self.mat


# =============================================================================
# 1. Import 2K PBR Textures
# =============================================================================
def import_2k_textures(tex_manifest: dict[str, str]) -> dict[str, u.Texture2D]:
    dest = UPG + "/Textures"
    EAL.make_directory(dest)
    loaded = {}
    for name, filepath in tex_manifest.items():
        task = u.AssetImportTask()
        task.set_editor_property("filename", filepath)
        task.set_editor_property("destination_path", dest)
        task.set_editor_property("destination_name", name)
        task.set_editor_property("automated", True)
        task.set_editor_property("replace_existing", True)
        task.set_editor_property("save", False)
        AT.import_asset_tasks([task])
        tex = u.load_asset(f"{dest}/{name}")
        if not tex:
            raise RuntimeError(f"Texture import failed: {name} from {filepath}")
        is_norm = name.endswith("_Normal")
        tex.set_editor_property("srgb", False)
        tex.set_editor_property(
            "compression_settings",
            u.TextureCompressionSettings.TC_NORMALMAP if is_norm else u.TextureCompressionSettings.TC_MASKS,
        )
        if is_norm:
            tex.set_editor_property("flip_green_channel", False)
        tex.set_editor_property("max_texture_size", 2048)
        save_asset(tex)
        loaded[name] = tex
        receipt["textures"].append(tex.get_path_name())
        print(f"TEX_IMPORTED {name}", flush=True)
    return loaded


# =============================================================================
# 1B. Load Verified FPSGAME Scanned 4K/2K PBR Library (v3.1 / Weapons Unified!)
# =============================================================================
SCANNED_TEX_PATHS = {
    "wear_n": "/Game/SubstrateMaterials/Textures/03_Metals/T_Metal_Wear_01_N",
    "wear_r": "/Game/SubstrateMaterials/Textures/03_Metals/T_Metal_Wear_01_R",
    "brush_n": "/Game/SubstrateMaterials/Textures/03_Metals/T_Metal_Steel_Brushed_Vertical_N",
    "brush_r": "/Game/SubstrateMaterials/Textures/03_Metals/T_Metal_Steel_Brushed_Vertical_R",
    "dirty_m": "/Game/Dungeons/FacilitySurfaceUpgrade20261108/Textures/T_DirtyMetal_MR_4K",
    "rust_bc": "/Game/Dungeons/FacilitySurfaceUpgrade20261108/Textures/T_Tiling_Rust_Albedo",
    "rust_orm": "/Game/Dungeons/FacilitySurfaceUpgrade20261108/Textures/T_Tiling_Rust_ORM",
    "rust_n": "/Game/Dungeons/FacilitySurfaceUpgrade20261108/Textures/T_Tiling_Rust_Normal",
    "grain_n": "/Game/Dungeons/FacilitySurfaceUpgrade20261108/Textures/T_Grain_Normal",
    "timber_bc": "/Game/Dungeons/AtmosphereV2/RoomInteriors/WorkshopTools/Textures/T_WSTools_Timber_BaseColor",
    "timber_n": "/Game/Dungeons/AtmosphereV2/RoomInteriors/WorkshopTools/Textures/T_WSTools_Timber_Normal",
    "timber_r": "/Game/Dungeons/AtmosphereV2/RoomInteriors/WorkshopTools/Textures/T_WSTools_Timber_Roughness",
    "rock_n": "/Game/UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_Normal",
    "wood_bc": "/Game/UnrealNormandy/Textures/T_WoodSurface_00A_BaseColor",
    "wood_n": "/Game/UnrealNormandy/Textures/T_WoodSurface_00A_Normal",
    "wood_orm": "/Game/UnrealNormandy/Textures/T_WoodSurface_00A_RHAOM",
}


def load_scanned_library() -> dict[str, u.Texture2D]:
    out = {}
    for k, p in SCANNED_TEX_PATHS.items():
        t = u.load_asset(p)
        if not t:
            raise RuntimeError(f"Missing verified scanned PBR texture in isolated Host: {p}")
        out[k] = t
    print(f"SCANNED_PBR_LIB_LOADED count={len(out)}", flush=True)
    return out


def scaled_uv(g: MatGraph, scale: float):
    uv = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
    return g.custom("Scaled UV", f"return UV * {scale:.3f};", {"UV": uv}, 2)


# =============================================================================
# 2. Build Photoreal PBR R2 Staff Materials (Unified with Warhammers, Swords & v3.1 Scenes)
# =============================================================================
def build_forged_metal(path: str, texs: dict, scan: dict, tint, met=0.88, rgh=0.42, edge_gain=0.45, brushed=False, rust_amt=0.22):
    """Photoreal oxidized forged metal using 4K scanned T_Metal_Wear_01 + T_DirtyMetal_MR_4K + T_Tiling_Rust."""
    g = MatGraph(path)
    uv = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
    uv_m = scaled_uv(g, 1.85)
    vc = g.node(u.MaterialExpressionVertexColor)
    orm = g.tex(texs["T_StaffUpg_Metal_ORM"], u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv)
    nrm = g.tex(texs["T_StaffUpg_Metal_Normal"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv)
    wear_n = g.tex(scan["brush_n" if brushed else "wear_n"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv_m)
    wear_r = g.tex(scan["brush_r" if brushed else "wear_r"], u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, uv_m)
    dirty = g.tex(scan["dirty_m"], u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv_m)
    rust_bc = g.tex(scan["rust_bc"], u.MaterialSamplerType.SAMPLERTYPE_COLOR, uv_m)
    rust_n = g.tex(scan["rust_n"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv_m)

    col = g.custom(
        "Photoreal forged weathered metal with soot patina, rust mottling & edge wear",
        "float pat = saturate(ORM.g * 0.55 + (1.0 - Dirty.g) * 0.45);"
        "float3 darkOx = Tint.rgb * 0.24;"
        "float3 baseC = lerp(Tint.rgb, darkOx, pat * 0.68);"
        "float rustM = saturate((ORM.g * 0.70 + (1.0 - Dirty.r) * 0.45 - 0.35) * 1.9) * RustAmt;"
        "baseC = lerp(baseC, RustBC.rgb * 0.42, rustM);"
        "float3 edgeC = min(float3(0.62,0.62,0.62), Tint.rgb * 1.48 + 0.05);"
        "float wearM = saturate(VC.r * EdgeGain + (1.0 - WearR.r) * 0.22);"
        "return lerp(baseC, edgeC, wearM * (1.0 - rustM * 0.7));",
        {
            "Tint": g.color(tint),
            "ORM": (orm, "RGB"),
            "Dirty": (dirty, "RGB"),
            "RustBC": (rust_bc, "RGB"),
            "WearR": (wear_r, "RGB"),
            "VC": (vc, "RGB"),
            "EdgeGain": g.scalar(edge_gain),
            "RustAmt": g.scalar(rust_amt),
        },
        3,
    )
    rough = g.custom(
        "Photoreal forged metal roughness (matte patina vs rubbed edges)",
        "float r = Center + (ORM.r - 0.5) * 0.20 + (WearR.r - 0.5) * 0.22 + (1.0 - Dirty.g) * 0.14 - VC.r * 0.08;"
        "return clamp(r, max(0.24, Center - 0.14), 0.82);",
        {"Center": g.scalar(rgh), "ORM": (orm, "RGB"), "WearR": (wear_r, "RGB"), "Dirty": (dirty, "RGB"), "VC": (vc, "RGB")},
        1,
    )
    metal = g.custom(
        "Photoreal metalness reduced by oxidation/soot",
        "float ox = saturate(ORM.g * 0.55 + (1.0 - Dirty.r) * 0.35) * (0.45 + RustAmt);"
        "return saturate(Met * (1.0 - ox * 0.55));",
        {"Met": g.scalar(met), "ORM": (orm, "RGB"), "Dirty": (dirty, "RGB"), "RustAmt": g.scalar(rust_amt)},
        1,
    )
    n_blend = g.custom(
        "RNM blended 4K hammered/brushed + rust micro-normal",
        "float3 n1 = normalize(float3(N0.xy * 0.75, max(N0.z, 0.1)));"
        "float3 n2 = normalize(float3(NW.xy * 0.52, max(NW.z, 0.1)));"
        "float3 n3 = normalize(float3(NR.xy * (0.28 * RustAmt), max(NR.z, 0.1)));"
        "return normalize(float3(n1.xy + n2.xy + n3.xy, n1.z * n2.z * n3.z));",
        {"N0": (nrm, "RGB"), "NW": (wear_n, "RGB"), "NR": (rust_n, "RGB"), "RustAmt": g.scalar(rust_amt)},
        3,
    )
    ao = g.custom("Metal cavity AO", "return saturate(ORM.b * lerp(0.76, 1.0, Dirty.g));", {"ORM": (orm, "RGB"), "Dirty": (dirty, "RGB")}, 1)
    g.out(col, u.MaterialProperty.MP_BASE_COLOR)
    g.out(metal, u.MaterialProperty.MP_METALLIC)
    g.out(rough, u.MaterialProperty.MP_ROUGHNESS)
    g.out(g.scalar(0.48), u.MaterialProperty.MP_SPECULAR)
    g.out(n_blend, u.MaterialProperty.MP_NORMAL)
    g.out(ao, u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    return g.finish()


def build_quartz_core(texs: dict, scan: dict) -> u.Material:
    """Solid Opaque+Subsurface natural milky quartz mineral core (iron-stained base + cloudy veins)."""
    g = MatGraph(UPG + "/Materials/M_StaffUpg_QuartzCore")
    g.mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_SUBSURFACE)
    uv = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
    uv_g = scaled_uv(g, 3.2)
    lp = g.local_pos()
    mask = g.tex(texs["T_StaffUpg_Crystal_Mask"], u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv)
    nrm = g.tex(texs["T_StaffUpg_Crystal_Normal"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv)
    grain_n = g.tex(scan["grain_n"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv_g)
    amount = g.scalar(0.0, "StaffLightAmount")
    charge = g.scalar(0.0, "StaffChargeLevel", cpd_index=3)
    exp_inv = g.node(u.MaterialExpressionEyeAdaptationInverse, desc="StaffLightExposureV32")
    col = g.custom(
        "Natural milky quartz inner mineral core (iron-ochre root -> cloudy mineral heart)",
        "float rootT = 1.0 - smoothstep(64.5, 69.8, LP.z);"
        "float3 earthRoot = float3(0.24, 0.19, 0.14);"
        "float3 slateMilk = float3(0.42, 0.45, 0.49);"
        "float3 veinBright = float3(0.82, 0.84, 0.86);"
        "float3 c = lerp(slateMilk, veinBright, saturate(Mask.r * 0.42 + Mask.g * 0.62));"
        "return lerp(c, earthRoot, rootT * 0.62);",
        {"LP": lp, "Mask": (mask, "RGB")},
        3,
    )
    rough = g.custom("Natural quartz core roughness", "return lerp(0.24, 0.42, Mask.r);", {"Mask": (mask, "RGB")}, 1)
    n_soft = g.custom(
        "Natural mineral cleavage + micro-grain normal",
        "float3 n1 = normalize(float3(N.xy * 0.38, lerp(1.0, N.z, 0.38)));"
        "float3 n2 = normalize(float3(GN.xy * 0.22, max(GN.z, 0.1)));"
        "return normalize(float3(n1.xy + n2.xy, n1.z * n2.z));",
        {"N": (nrm, "RGB"), "GN": (grain_n, "RGB")},
        3,
    )
    em = g.custom(
        "Milky quartz core G-light + cast charge inner radiance",
        "float lamp = Amount * ExpInv * 0.48 * (0.65 + 0.35 * Mask.g);"
        "float castGlow = Charge * (0.65 + 0.45 * Mask.g);"
        "return float3(1.0, 0.94, 0.84) * lamp + float3(0.68, 0.78, 0.88) * castGlow;",
        {"Amount": amount, "ExpInv": exp_inv, "Charge": charge, "Mask": (mask, "RGB")},
        3,
    )
    g.out(col, u.MaterialProperty.MP_BASE_COLOR)
    g.out(g.color((0.58, 0.62, 0.66)), u.MaterialProperty.MP_SUBSURFACE_COLOR)
    g.out(g.scalar(0.62), u.MaterialProperty.MP_OPACITY)
    g.out(g.scalar(0.0), u.MaterialProperty.MP_METALLIC)
    g.out(rough, u.MaterialProperty.MP_ROUGHNESS)
    g.out(g.scalar(0.54), u.MaterialProperty.MP_SPECULAR)
    g.out(n_soft, u.MaterialProperty.MP_NORMAL)
    g.out(em, u.MaterialProperty.MP_EMISSIVE_COLOR)
    return g.finish()


def build_quartz_shell(path: str, texs: dict, scan: dict, preview: bool = False) -> u.Material:
    """Photoreal natural raw white quartz outer shell: micro-flawed mineral crystal over solid milky core."""
    g = MatGraph(path)
    g.mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    g.mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    g.mat.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    g.mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)
    g.mat.set_editor_property("two_sided", False)
    g.mat.set_editor_property("screen_space_reflections", not preview)
    g.mat.set_editor_property("forward_blends_sky_light_cubemaps", True)
    g.mat.set_editor_property("allow_front_layer_translucency", True)
    if not preview:
        g.mat.set_editor_property("refraction_method", u.RefractionMode.RM_PIXEL_NORMAL_OFFSET)

    uv = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
    uv_g = scaled_uv(g, 3.0)
    vc = g.node(u.MaterialExpressionVertexColor)
    lp = g.local_pos()
    mask = g.tex(texs["T_StaffUpg_Crystal_Mask"], u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv)
    nrm = g.tex(texs["T_StaffUpg_Crystal_Normal"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv)
    grain_n = g.tex(scan["grain_n"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv_g)
    wear_r = g.tex(scan["wear_r"], u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, uv_g)
    fres = g.node(u.MaterialExpressionFresnel, exponent=3.4, base_reflect_fraction=0.048)
    amount = g.scalar(0.0, "StaffLightAmount")
    charge = g.scalar(0.0, "StaffChargeLevel", cpd_index=3)
    exp_inv = g.node(u.MaterialExpressionEyeAdaptationInverse, desc="StaffLightExposureV32")

    col = g.custom(
        "Photoreal raw quartz facet albedo (iron-stained root + cloudy natural mineral striations)",
        "float rootT = 1.0 - smoothstep(64.5, 72.5, LP.z);"
        "float3 bodyTint = float3(0.54, 0.58, 0.62);"
        "float3 milkRoot = float3(0.56, 0.50, 0.43);"
        "float3 bevelTint = float3(0.84, 0.86, 0.88);"
        "float3 c = lerp(bodyTint, milkRoot, saturate(rootT * 0.72 + Mask.g * 0.30));"
        "c *= lerp(0.86, 1.06, WearR.r);"
        "c = lerp(c, bevelTint, saturate(VC.g * 0.56 + Fres * 0.30));"
        "return c;",
        {"LP": lp, "Mask": (mask, "RGB"), "WearR": (wear_r, "RGB"), "VC": (vc, "RGB"), "Fres": fres},
        3,
    )
    opacity = g.custom(
        "Substantial natural quartz opacity (0.50 tip -> 0.88 root, crisp beveled silhouette)",
        "float rootT = 1.0 - smoothstep(64.5, 73.5, LP.z);"
        "float baseOp = lerp(0.50, 0.86, rootT);"
        "float veinAdd = Mask.g * 0.16 + (1.0 - WearR.r) * 0.08;"
        "float edgeAdd = Fres * 0.34 + VC.g * 0.22;"
        "return clamp(baseOp + veinAdd + edgeAdd, 0.48, 0.93);",
        {"LP": lp, "Mask": (mask, "RGB"), "WearR": (wear_r, "RGB"), "VC": (vc, "RGB"), "Fres": fres},
        1,
    )
    rough = g.custom(
        "Natural raw quartz roughness with subtle worn conchoidal scratches",
        "float rootT = 1.0 - smoothstep(64.5, 69.8, LP.z);"
        "float r = lerp(0.095, 0.19, saturate(VC.r)) + (WearR.r - 0.42) * 0.14 + Mask.g * 0.08 + rootT * 0.10;"
        "return clamp(r, 0.085, 0.34);",
        {"LP": lp, "VC": (vc, "RGB"), "Mask": (mask, "RGB"), "WearR": (wear_r, "RGB")},
        1,
    )
    n_micro = g.custom(
        "Natural crystal growth striation + micro-grain normal",
        "float3 n1 = normalize(float3(N.xy * 0.28, lerp(1.0, N.z, 0.28)));"
        "float3 n2 = normalize(float3(GN.xy * 0.22, max(GN.z, 0.1)));"
        "return normalize(float3(n1.xy + n2.xy, n1.z * n2.z));",
        {"N": (nrm, "RGB"), "GN": (grain_n, "RGB")},
        3,
    )
    em = g.custom(
        "Quartz restrained catchlight + G-key lamp + cast surge",
        "float rootT = 1.0 - smoothstep(64.5, 72.0, LP.z);"
        "float idleSheen = (0.010 + 0.022 * Mask.g + 0.018 * VC.g) * (0.6 + 0.4 * Fres);"
        "float lamp = Amount * ExpInv * 0.42 * (1.0 - 0.25 * rootT) * (0.55 + 0.45 * Mask.g + 0.30 * VC.g);"
        "float surge = Charge * (0.42 + 0.60 * Mask.g + 0.40 * Fres);"
        "return float3(0.78, 0.84, 0.92) * (idleSheen + surge) + float3(1.0, 0.94, 0.82) * lamp;",
        {"LP": lp, "Mask": (mask, "RGB"), "VC": (vc, "RGB"), "Fres": fres, "Amount": amount, "ExpInv": exp_inv, "Charge": charge},
        3,
    )
    g.out(col, u.MaterialProperty.MP_BASE_COLOR)
    g.out(opacity, u.MaterialProperty.MP_OPACITY)
    g.out(g.scalar(0.0), u.MaterialProperty.MP_METALLIC)
    g.out(rough, u.MaterialProperty.MP_ROUGHNESS)
    g.out(g.scalar(0.58), u.MaterialProperty.MP_SPECULAR)
    g.out(n_micro, u.MaterialProperty.MP_NORMAL)
    g.out(em, u.MaterialProperty.MP_EMISSIVE_COLOR)
    if not preview:
        refr = g.custom("Restrained crystal micro-refraction", "return lerp(1.015, 1.07, saturate(Fres));", {"Fres": fres}, 1)
        g.out(refr, u.MaterialProperty.MP_REFRACTION)
    return g.finish()


def build_ice_head(texs: dict, scan: dict) -> u.Material:
    """Photoreal glacial ice-quartz (desaturated deep slate-blue core + frosted rime micro-scratches, ZERO neon pastel)."""
    g = MatGraph(BASE + "/ElementHeadsV38/Materials/M_StaffCraft_Ice_V38")
    g.mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_SUBSURFACE)
    uv = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
    uv_g = scaled_uv(g, 3.0)
    vc = g.node(u.MaterialExpressionVertexColor)
    lp = g.local_pos()
    mask = g.tex(texs["T_StaffUpg_Crystal_Mask"], u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv)
    nrm = g.tex(texs["T_StaffUpg_Crystal_Normal"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv)
    grain_n = g.tex(scan["grain_n"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv_g)
    wear_r = g.tex(scan["wear_r"], u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, uv_g)
    fres = g.node(u.MaterialExpressionFresnel, exponent=3.2, base_reflect_fraction=0.04)
    t_node = g.node(u.MaterialExpressionTime)
    amount = g.scalar(0.0, "StaffLightAmount")
    charge = g.scalar(0.0, "StaffChargeLevel", cpd_index=3)
    exp_inv = g.node(u.MaterialExpressionEyeAdaptationInverse, desc="StaffLightExposureV32")

    col = g.custom(
        "Photoreal deep glacial slate-ice mineral with crisp white rime fractures (ZERO flat baby-blue!)",
        "float tipT = smoothstep(65.5, 78.5, LP.z);"
        "float3 deepGlacier = float3(0.022, 0.058, 0.098);"
        "float3 coldSlate   = float3(0.085, 0.175, 0.245);"
        "float3 rimeFrost   = float3(0.42, 0.52, 0.60);"
        "float3 c = lerp(deepGlacier, coldSlate, saturate(0.18 + tipT * 0.52 + Mask.r * 0.25));"
        "c *= lerp(0.80, 1.12, WearR.r);"
        "float frostM = pow(saturate(Mask.g * 0.68 + VC.g * 0.72 + (1.0 - WearR.r) * 0.24 + Fres * 0.24), 1.45);"
        "return lerp(c, rimeFrost, frostM);",
        {"LP": lp, "Mask": (mask, "RGB"), "WearR": (wear_r, "RGB"), "VC": (vc, "RGB"), "Fres": fres},
        3,
    )
    rough = g.custom(
        "Glacial ice roughness (wet cold glass facets vs matte frosted rime scratches)",
        "float r = lerp(0.10, 0.26, Mask.r) + Mask.g * 0.20 + (WearR.r - 0.4) * 0.20 - VC.g * 0.04;"
        "return clamp(r, 0.09, 0.48);",
        {"Mask": (mask, "RGB"), "WearR": (wear_r, "RGB"), "VC": (vc, "RGB")},
        1,
    )
    n_ice = g.custom(
        "Glacial fracture + rime micro-grain normal",
        "float3 n1 = normalize(float3(N.xy * 0.48, max(N.z, 0.1)));"
        "float3 n2 = normalize(float3(GN.xy * 0.30, max(GN.z, 0.1)));"
        "return normalize(float3(n1.xy + n2.xy, n1.z * n2.z));",
        {"N": (nrm, "RGB"), "GN": (grain_n, "RGB")},
        3,
    )
    em = g.custom(
        "Ultra-restrained cold ice core glint + G-key lamp + cast surge",
        "float breath = 0.82 + 0.18 * sin(T * 1.7 + LP.z * 0.25);"
        "float idle = (0.005 + 0.026 * Mask.g + 0.016 * VC.g) * breath;"
        "float lamp = Amount * ExpInv * (0.18 + 0.62 * Mask.g);"
        "float surge = Charge * (0.42 + 0.72 * Mask.g + 0.36 * Fres);"
        "return float3(0.28, 0.56, 0.78) * (idle + lamp + surge);",
        {"T": t_node, "LP": lp, "Mask": (mask, "RGB"), "VC": (vc, "RGB"), "Fres": fres, "Amount": amount, "ExpInv": exp_inv, "Charge": charge},
        3,
    )
    g.out(col, u.MaterialProperty.MP_BASE_COLOR)
    g.out(g.color((0.055, 0.145, 0.225)), u.MaterialProperty.MP_SUBSURFACE_COLOR)
    g.out(g.scalar(0.82), u.MaterialProperty.MP_OPACITY)
    g.out(g.scalar(0.0), u.MaterialProperty.MP_METALLIC)
    g.out(rough, u.MaterialProperty.MP_ROUGHNESS)
    g.out(g.scalar(0.52), u.MaterialProperty.MP_SPECULAR)
    g.out(n_ice, u.MaterialProperty.MP_NORMAL)
    g.out(em, u.MaterialProperty.MP_EMISSIVE_COLOR)
    return g.finish()


def build_magma_head(texs: dict, scan: dict) -> u.Material:
    """Photoreal rough charred volcanic basalt rock with razor-thin smoldering blood-crimson/amber fissures (ZERO yellow polka dots!)."""
    g = MatGraph(BASE + "/ElementHeadsV38/Materials/M_StaffCraft_Magma_V38")
    uv = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
    uv_r = scaled_uv(g, 2.4)
    uv_g = scaled_uv(g, 4.2)
    vc = g.node(u.MaterialExpressionVertexColor)
    lp = g.local_pos()
    mask = g.tex(texs["T_StaffUpg_Magma_Mask"], u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv)
    nrm = g.tex(texs["T_StaffUpg_Magma_Normal"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv)
    rock_n = g.tex(scan["rock_n"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv_r)
    grain_n = g.tex(scan["grain_n"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv_g)
    dirty = g.tex(scan["dirty_m"], u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv_r)
    t_node = g.node(u.MaterialExpressionTime)
    amount = g.scalar(0.0, "StaffLightAmount")
    charge = g.scalar(0.0, "StaffChargeLevel", cpd_index=3)
    exp_inv = g.node(u.MaterialExpressionEyeAdaptationInverse, desc="StaffLightExposureV32")

    # Shared seamless 3D volcanic tectonic fissure mask (carved mesh rifts + 2K branching cracks -> ZERO isolated dots!)
    fissure_m = g.custom(
        "Continuous branching volcanic basalt tectonic fissure network",
        "float3 p = (LP - float3(0.0, 0.0, 71.15)) * 0.58;"
        "float3 w = float3(sin(p.y * 2.1 + p.z * 1.4), sin(p.z * 2.3 - p.x * 1.6), sin(p.x * 1.9 + p.y * 2.2)) * 0.42;"
        "float3 q = p + w;"
        "float r1 = abs(sin(q.x * 1.7 + cos(q.y * 1.9) * 1.3 + q.z * 0.9));"
        "float r2 = abs(sin(q.y * 2.3 - cos(q.z * 2.1) * 1.2 + q.x * 1.1));"
        "float line3d = max(1.0 - smoothstep(0.02, 0.16, r1), (1.0 - smoothstep(0.02, 0.14, r2)) * 0.85);"
        "float meshRift = smoothstep(0.10, 0.72, VC.b);"
        "float fineTex = smoothstep(0.18, 0.78, Mask.b) * (0.45 + 0.55 * meshRift);"
        "float net = saturate(max(meshRift * 0.92, line3d * (0.58 + 0.42 * Mask.r) + fineTex * 0.65));"
        "return saturate(net * (0.55 + 0.45 * smoothstep(65.4, 67.2, LP.z)));",
        {"LP": lp, "VC": (vc, "RGB"), "Mask": (mask, "RGB")},
        1,
    )

    col = g.custom(
        "Sculpted charcoal volcanic basalt rock with weathered ash ridges + glowing molten veins",
        "float ash = saturate(VC.r * 0.55 + Dirty.g * 0.45 + (1.0 - Mask.r) * 0.25);"
        "float3 darkBasalt = float3(0.048, 0.045, 0.044);"
        "float3 ashBasalt  = float3(0.145, 0.138, 0.130);"
        "float3 basalt = lerp(darkBasalt, ashBasalt, ash) * lerp(0.72, 1.12, Mask.g);"
        "float3 ember = lerp(float3(0.28, 0.022, 0.004), float3(0.86, 0.16, 0.014), pow(Heat, 1.5));"
        "return lerp(basalt, ember, smoothstep(0.22, 0.82, Heat));",
        {"VC": (vc, "RGB"), "Mask": (mask, "RGB"), "Dirty": (dirty, "RGB"), "Heat": fissure_m},
        3,
    )
    rough = g.custom(
        "Matte porous volcanic basalt rock (0.72-0.95) vs molten fissure slag (0.36)",
        "float r = lerp(0.84, 0.36, smoothstep(0.28, 0.86, Heat)) + (Mask.r - 0.5) * 0.18 + (1.0 - Dirty.g) * 0.08;"
        "return clamp(r, 0.32, 0.96);",
        {"Mask": (mask, "RGB"), "Dirty": (dirty, "RGB"), "Heat": fissure_m},
        1,
    )
    n_rock = g.custom(
        "Multi-scale jagged volcanic rock + concrete pore + grain RNM normal",
        "float3 n1 = normalize(float3(N0.xy * 1.10, max(N0.z, 0.1)));"
        "float3 n2 = normalize(float3(NR.xy * 0.72, max(NR.z, 0.1)));"
        "float3 n3 = normalize(float3(NG.xy * 0.38, max(NG.z, 0.1)));"
        "return normalize(float3(n1.xy + n2.xy + n3.xy, n1.z * n2.z * n3.z));",
        {"N0": (nrm, "RGB"), "NR": (rock_n, "RGB"), "NG": (grain_n, "RGB")},
        3,
    )
    em = g.custom(
        "Smoldering deep crimson -> tight molten amber volcanic tectonic cracks (ZERO polka dots!)",
        "float crackRim = smoothstep(0.22, 0.88, Heat);"
        "float crackCore = pow(smoothstep(0.45, 0.98, Heat), 1.85);"
        "float pulse = 0.78 + 0.22 * sin(T * 1.65 + LP.z * 0.42 + Mask.r * 3.8);"
        "float3 hotCol = lerp(float3(0.88, 0.045, 0.002), float3(1.0, 0.28, 0.020), saturate(crackCore + Charge * 0.40));"
        "float baseEm = (crackRim * 0.42 + crackCore * 2.10) * pulse;"
        "float lamp = Amount * ExpInv * (0.04 + 0.82 * crackRim);"
        "float surge = Charge * (0.14 + 3.1 * (crackRim * 0.45 + crackCore));"
        "return hotCol * (baseEm + lamp + surge);",
        {"Heat": fissure_m, "Mask": (mask, "RGB"), "T": t_node, "LP": lp, "Amount": amount, "ExpInv": exp_inv, "Charge": charge},
        3,
    )
    g.out(col, u.MaterialProperty.MP_BASE_COLOR)
    g.out(g.scalar(0.03), u.MaterialProperty.MP_METALLIC)
    g.out(rough, u.MaterialProperty.MP_ROUGHNESS)
    g.out(g.scalar(0.42), u.MaterialProperty.MP_SPECULAR)
    g.out(n_rock, u.MaterialProperty.MP_NORMAL)
    g.out(mask, u.MaterialProperty.MP_AMBIENT_OCCLUSION, "G")
    g.out(em, u.MaterialProperty.MP_EMISSIVE_COLOR)
    return g.finish()


def build_jade_head(texs: dict, scan: dict) -> u.Material:
    """Museum-grade ancient dark nephrite jade (desaturated deep moss-emerald, earthy inclusions, waxy stone polish, ZERO mint candy!)."""
    g = MatGraph(BASE + "/ElementHeadsV37/Materials/M_StaffCraft_Jade_V37")
    g.mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_SUBSURFACE)
    uv = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
    uv_g = scaled_uv(g, 3.0)
    vc = g.node(u.MaterialExpressionVertexColor)
    lp = g.local_pos()
    mask = g.tex(texs["T_StaffUpg_Crystal_Mask"], u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv)
    nrm = g.tex(texs["T_StaffUpg_Crystal_Normal"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv)
    grain_n = g.tex(scan["grain_n"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv_g)
    wear_r = g.tex(scan["wear_r"], u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, uv_g)
    fres = g.node(u.MaterialExpressionFresnel, exponent=3.4, base_reflect_fraction=0.04)
    t_node = g.node(u.MaterialExpressionTime)
    amount = g.scalar(0.0, "StaffLightAmount")
    charge = g.scalar(0.0, "StaffChargeLevel", cpd_index=3)
    exp_inv = g.node(u.MaterialExpressionEyeAdaptationInverse, desc="StaffLightExposureV32")

    col = g.custom(
        "Ancient museum dark nephrite jade (muted deep olive-moss stone + ochre-celadon veins, ZERO mint candy!)",
        "float rootT = 1.0 - smoothstep(64.5, 70.5, LP.z);"
        "float3 deepNeph  = float3(0.008, 0.026, 0.016);"
        "float3 midJade   = float3(0.022, 0.068, 0.038);"
        "float3 earthVein = float3(0.105, 0.130, 0.078);"
        "float3 c = lerp(deepNeph, midJade, saturate(Mask.r * 0.75 + 0.12));"
        "c = lerp(c, earthVein, saturate(Mask.g * 0.48 + VC.g * 0.34 + rootT * 0.38));"
        "c *= lerp(0.80, 1.10, WearR.r);"
        "return c;",
        {"LP": lp, "Mask": (mask, "RGB"), "WearR": (wear_r, "RGB"), "VC": (vc, "RGB")},
        3,
    )
    rough = g.custom(
        "Authentic hand-rubbed waxy antique jade stone polish (0.22-0.46)",
        "return clamp(lerp(0.24, 0.40, Mask.r) + (WearR.r - 0.48) * 0.16 - VC.g * 0.04, 0.20, 0.48);",
        {"Mask": (mask, "RGB"), "WearR": (wear_r, "RGB"), "VC": (vc, "RGB")},
        1,
    )
    n_jade = g.custom(
        "Carved jade mineral micro-texture",
        "float3 n1 = normalize(float3(N.xy * 0.36, max(N.z, 0.1)));"
        "float3 n2 = normalize(float3(GN.xy * 0.28, max(GN.z, 0.1)));"
        "return normalize(float3(n1.xy + n2.xy, n1.z * n2.z));",
        {"N": (nrm, "RGB"), "GN": (grain_n, "RGB")},
        3,
    )
    em = g.custom(
        "Whisper-subtle ancient jade internal luster + G-key lamp + cast surge",
        "float breath = 0.82 + 0.18 * sin(T * 1.5 + LP.z * 0.22);"
        "float idle = (0.004 + 0.022 * Mask.g + 0.010 * VC.g) * breath;"
        "float lamp = Amount * ExpInv * (0.14 + 0.68 * Mask.g);"
        "float surge = Charge * (0.36 + 0.74 * Mask.g + 0.28 * Fres);"
        "return lerp(float3(0.06, 0.34, 0.16), float3(0.32, 0.56, 0.26), Charge * 0.45) * (idle + lamp + surge);",
        {"T": t_node, "LP": lp, "Mask": (mask, "RGB"), "VC": (vc, "RGB"), "Fres": fres, "Amount": amount, "ExpInv": exp_inv, "Charge": charge},
        3,
    )
    g.out(col, u.MaterialProperty.MP_BASE_COLOR)
    g.out(g.color((0.032, 0.125, 0.058)), u.MaterialProperty.MP_SUBSURFACE_COLOR)
    g.out(g.scalar(0.84), u.MaterialProperty.MP_OPACITY)
    g.out(g.scalar(0.0), u.MaterialProperty.MP_METALLIC)
    g.out(rough, u.MaterialProperty.MP_ROUGHNESS)
    g.out(g.scalar(0.50), u.MaterialProperty.MP_SPECULAR)
    g.out(n_jade, u.MaterialProperty.MP_NORMAL)
    g.out(em, u.MaterialProperty.MP_EMISSIVE_COLOR)
    return g.finish()


def build_storm_materials(texs: dict, scan: dict) -> tuple[u.Material, u.Material]:
    """Dark smoky obsidian-amethyst quartz shell (desaturated mineral depth) + crisp cold blue-white inner lightning."""
    g = MatGraph(BASE + "/ElementHeadsV38/Materials/M_StaffCraft_Storm_V38")
    g.mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    g.mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    g.mat.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    g.mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)
    g.mat.set_editor_property("screen_space_reflections", True)
    g.mat.set_editor_property("forward_blends_sky_light_cubemaps", True)
    g.mat.set_editor_property("allow_front_layer_translucency", True)
    g.mat.set_editor_property("refraction_method", u.RefractionMode.RM_PIXEL_NORMAL_OFFSET)

    uv = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
    uv_g = scaled_uv(g, 3.0)
    vc = g.node(u.MaterialExpressionVertexColor)
    lp = g.local_pos()
    mask = g.tex(texs["T_StaffUpg_Crystal_Mask"], u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv)
    nrm = g.tex(texs["T_StaffUpg_Crystal_Normal"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv)
    grain_n = g.tex(scan["grain_n"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv_g)
    wear_r = g.tex(scan["wear_r"], u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, uv_g)
    fres = g.node(u.MaterialExpressionFresnel, exponent=2.9, base_reflect_fraction=0.05)
    t_node = g.node(u.MaterialExpressionTime)
    amount = g.scalar(0.0, "StaffLightAmount")
    charge = g.scalar(0.0, "StaffChargeLevel", cpd_index=3)
    exp_inv = g.node(u.MaterialExpressionEyeAdaptationInverse, desc="StaffLightExposureV32")

    col = g.custom(
        "Smoky dark obsidian-amethyst mineral crystal (clear faceted silhouette on dark & bright skies!)",
        "float3 deepObs = float3(0.048, 0.038, 0.082);"
        "float3 midAme  = float3(0.135, 0.108, 0.215);"
        "float3 edgeSt  = float3(0.38, 0.35, 0.50);"
        "float3 c = lerp(deepObs, midAme, saturate(Mask.r * 0.72 + 0.22));"
        "c *= lerp(0.84, 1.10, WearR.r);"
        "return lerp(c, edgeSt, saturate(VC.g * 0.64 + Fres * 0.52));",
        {"Mask": (mask, "RGB"), "WearR": (wear_r, "RGB"), "VC": (vc, "RGB"), "Fres": fres},
        3,
    )
    opacity = g.custom(
        "Substantial smoky obsidian-amethyst opacity (clear center window for lightning, solid mineral rim)",
        "float rootT = 1.0 - smoothstep(65.0, 69.5, LP.z);"
        "float baseOp = lerp(0.54, 0.70, Mask.r) + rootT * 0.16;"
        "return clamp(baseOp + Fres * 0.32 + VC.g * 0.22 + Mask.g * 0.08, 0.52, 0.93);",
        {"LP": lp, "Mask": (mask, "RGB"), "VC": (vc, "RGB"), "Fres": fres},
        1,
    )
    rough = g.custom(
        "Chiseled smoky amethyst mineral roughness (soft crystalline sheen, zero flat mirror glare!)",
        "return clamp(lerp(0.24, 0.38, Mask.r) + (WearR.r - 0.45) * 0.14 - VC.g * 0.04, 0.22, 0.44);",
        {"Mask": (mask, "RGB"), "WearR": (wear_r, "RGB"), "VC": (vc, "RGB")},
        1,
    )
    n_st = g.custom(
        "Amethyst mineral cleavage + grain normal",
        "float3 n1 = normalize(float3(N.xy * 0.56, max(N.z, 0.1)));"
        "float3 n2 = normalize(float3(GN.xy * 0.34, max(GN.z, 0.1)));"
        "return normalize(float3(n1.xy + n2.xy, n1.z * n2.z));",
        {"N": (nrm, "RGB"), "GN": (grain_n, "RGB")},
        3,
    )
    em = g.custom(
        "Subtle internal arc reflection + bevel rim + G-light + cast surge",
        "float flick = 0.76 + 0.24 * sin(T * 11.5 + LP.z * 0.8);"
        "float idle = (0.032 + 0.095 * Mask.g + 0.085 * VC.g + 0.055 * Fres) * flick;"
        "float lamp = Amount * ExpInv * (0.12 + 0.70 * Mask.g);"
        "float surge = Charge * (0.42 + 0.85 * Mask.g + 0.38 * Fres);"
        "return float3(0.36, 0.34, 0.72) * (idle + lamp + surge);",
        {"T": t_node, "LP": lp, "Mask": (mask, "RGB"), "VC": (vc, "RGB"), "Fres": fres, "Amount": amount, "ExpInv": exp_inv, "Charge": charge},
        3,
    )
    refr = g.custom("Smoky crystal subtle refraction", "return lerp(1.01, 1.055, saturate(Fres));", {"Fres": fres}, 1)
    g.out(col, u.MaterialProperty.MP_BASE_COLOR)
    g.out(opacity, u.MaterialProperty.MP_OPACITY)
    g.out(g.scalar(0.0), u.MaterialProperty.MP_METALLIC)
    g.out(rough, u.MaterialProperty.MP_ROUGHNESS)
    g.out(g.scalar(0.42), u.MaterialProperty.MP_SPECULAR)
    g.out(n_st, u.MaterialProperty.MP_NORMAL)
    g.out(em, u.MaterialProperty.MP_EMISSIVE_COLOR)
    g.out(refr, u.MaterialProperty.MP_REFRACTION)
    m_shell = g.finish()

    # Inner 12 Hz dynamic lightning core (cold electric pale blue-white realistic lightning!)
    gi = MatGraph(BASE + "/ElementHeadsV38/Materials/M_StaffCraft_StormInner_V38")
    gi.mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    gi.mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    gi.mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)
    uv_i = gi.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
    t_i = gi.node(u.MaterialExpressionTime)
    vc_i = gi.node(u.MaterialExpressionVertexColor)
    disp = gi.custom("Storm 12Hz WPO", (LEGACY_V38_DIR / "core_displacement.hlsl").read_text(encoding="utf-8"), {"UV": uv_i, "Clock": t_i}, 3)
    w_disp = gi.node(
        u.MaterialExpressionTransform,
        transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
        transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD,
    )
    gi.wire(disp, w_disp, "Input")
    gi.out(w_disp, u.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    rad = gi.custom("Storm core radiance", (LEGACY_V38_DIR / "core_radiance.hlsl").read_text(encoding="utf-8"), {"UV": uv_i, "Clock": t_i, "Core": (vc_i, "R")}, 3)
    amt_i = gi.scalar(0.0, "StaffLightAmount")
    chg_i = gi.scalar(0.0, "StaffChargeLevel", cpd_index=3)
    exp_i = gi.node(u.MaterialExpressionEyeAdaptationInverse, desc="StaffLightExposureV32")
    em_i = gi.custom(
        "Storm inner realistic cold plasma arc boost",
        "float3 elecTint = float3(0.76, 0.88, 1.28);"
        "return Rad * elecTint * ExpInv * (0.42 + Amt * 0.14 + Chg * 1.15);",
        {"Rad": rad, "ExpInv": exp_i, "Amt": amt_i, "Chg": chg_i},
        3,
    )
    gi.out(em_i, u.MaterialProperty.MP_EMISSIVE_COLOR)
    gi.out(gi.scalar(1.0), u.MaterialProperty.MP_OPACITY)
    m_inner = gi.finish()
    return m_shell, m_inner


def build_mana_vein(path: str, scan: dict, is_chain: bool) -> u.Material:
    """Restrained dark etched arcane conduit vein (desaturated realistic pulse, surging on spell cast!)."""
    g = MatGraph(path)
    uv = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
    uv_g = scaled_uv(g, 3.0)
    t_node = g.node(u.MaterialExpressionTime)
    wear_r = g.tex(scan["wear_r"], u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, uv_g)
    grain_n = g.tex(scan["grain_n"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv_g)
    tint = g.color((0.68, 0.85, 1.0), "StaffElementTint", cpd_index=0)
    charge = g.scalar(0.0, "StaffChargeLevel", cpd_index=3)

    if is_chain:
        hlsl = (
            "float along = saturate(UV.y);"
            "float spd = 0.30 + Charge * 1.05;"
            "float p1 = frac(along * 2.5 - T * spd);"
            "float p2 = frac(along * 2.5 - T * spd + 0.5);"
            "float w1 = exp(-pow((p1 - 0.5) / 0.12, 2.0));"
            "float w2 = exp(-pow((p2 - 0.5) / 0.10, 2.0)) * 0.65;"
            "float3 muted = lerp(float3(dot(Tint.rgb, float3(0.3,0.59,0.11)).xxx), Tint.rgb, 0.62);"
            "float pulse = 0.10 + (w1 + w2) * (0.48 + Charge * 1.35);"
            "return muted * pulse * (0.72 + Charge * 1.15) * lerp(0.75, 1.15, WearR.r);"
        )
    else:
        hlsl = (
            "float along = saturate(UV.y);"
            "float spd = 0.54 + Charge * 1.50;"
            "float stream = 0.5 + 0.5 * sin((along * 18.0 - T * spd * 6.28318));"
            "float bolt = pow(saturate(1.0 - abs(frac(along - T * spd * 0.55) - 0.5) * 2.0), 6.0);"
            "float3 muted = lerp(float3(dot(Tint.rgb, float3(0.3,0.59,0.11)).xxx), Tint.rgb, 0.62);"
            "float pulse = 0.12 + stream * 0.16 + bolt * (0.68 + Charge * 1.75);"
            "return muted * pulse * (0.72 + Charge * 1.15) * lerp(0.75, 1.15, WearR.r);"
        )

    base_c = g.custom("Dark smoked mineral conduit base", "return Tint.rgb * 0.12 + float3(0.025, 0.026, 0.028);", {"Tint": tint}, 3)
    em = g.custom("Restrained flowing elemental mana vein pulse", hlsl, {"UV": uv, "T": t_node, "Tint": tint, "Charge": charge, "WearR": (wear_r, "RGB")}, 3)
    g.out(base_c, u.MaterialProperty.MP_BASE_COLOR)
    g.out(g.scalar(0.28), u.MaterialProperty.MP_METALLIC)
    g.out(g.scalar(0.32), u.MaterialProperty.MP_ROUGHNESS)
    g.out(g.scalar(0.48), u.MaterialProperty.MP_SPECULAR)
    g.out(grain_n, u.MaterialProperty.MP_NORMAL, "RGB")
    g.out(em, u.MaterialProperty.MP_EMISSIVE_COLOR)
    return g.finish()


def upgrade_crowns_2k_and_resonance(texs: dict, scan: dict):
    """Photoreal PBR R2 Crowns matching ue_thunder_god_hammer & ue_runebound_warhammer (ZERO neon LED collar bands!)."""
    specs = {
        "Steel":    dict(color=(0.14, 0.15, 0.16), met=0.90, rgh=0.40, em=0.0,  elem=False, brushed=True,  rust=0.18),
        "Silver":   dict(color=(0.38, 0.39, 0.40), met=0.92, rgh=0.34, em=0.0,  elem=False, brushed=True,  rust=0.12),
        "Bronze":   dict(color=(0.24, 0.16, 0.09), met=0.86, rgh=0.42, em=0.0,  elem=False, brushed=False, rust=0.28),
        "Ice":      dict(color=(0.14, 0.26, 0.34), met=0.18, rgh=0.28, em=0.28, elem=True,  brushed=False, rust=0.08),
        "Electric": dict(color=(0.16, 0.15, 0.24), met=0.68, rgh=0.32, em=0.38, elem=True,  brushed=True,  rust=0.14),
        "Leaf":     dict(color=(0.08, 0.18, 0.12), met=0.42, rgh=0.42, em=0.18, elem=True,  brushed=False, rust=0.30),
        "Heat":     dict(color=(0.06, 0.04, 0.035),met=0.72, rgh=0.48, em=0.55, elem=True,  brushed=False, rust=0.32),
    }
    em_tints = {
        "Ice":      (0.38, 0.66, 0.84),
        "Electric": (0.48, 0.46, 0.86),
        "Leaf":     (0.18, 0.52, 0.30),
        "Heat":     (0.95, 0.18, 0.015),
    }
    for key, s in specs.items():
        path = f"{BASE}/CrownRefinement20261009/Materials/M_StaffCrown_{key}"
        if not s["elem"]:
            build_forged_metal(path, texs, scan, s["color"], met=s["met"], rgh=s["rgh"], edge_gain=0.48, brushed=s["brushed"], rust_amt=s["rust"])
            continue

        g = MatGraph(path)
        uv = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
        uv_m = scaled_uv(g, 2.2)
        vc = g.node(u.MaterialExpressionVertexColor)
        orm = g.tex(texs["T_StaffUpg_Metal_ORM"], u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv)
        nrm = g.tex(texs["T_StaffUpg_Metal_Normal"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv)
        wear_n = g.tex(scan["brush_n" if s["brushed"] else "wear_n"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv_m)
        wear_r = g.tex(scan["brush_r" if s["brushed"] else "wear_r"], u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, uv_m)
        dirty = g.tex(scan["dirty_m"], u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv_m)
        rust_bc = g.tex(scan["rust_bc"], u.MaterialSamplerType.SAMPLERTYPE_COLOR, uv_m)
        active = g.scalar(1.0, "StaffCrownActive", cpd_index=4)
        charge = g.scalar(0.0, "StaffChargeLevel", cpd_index=3)
        t_node = g.node(u.MaterialExpressionTime)

        # Photoreal weathered mineral/forged-metal inlays:
        # Dormant (Active=0): darkened soot-patinated antique metal/stone (0 emissive)
        # Active (Active=1): weathered base + restrained etched/crevice elemental sheen (NO flat neon plastic rings!)
        col = g.custom(
            "Photoreal crown inlay dormant vs resonant active color",
            "float pat = saturate(ORM.g * 0.50 + (1.0 - Dirty.g) * 0.50);"
            "float3 darkBase = C.rgb * 0.42;"
            "float3 dormant = lerp(darkBase, float3(0.045, 0.046, 0.048), 0.55) * lerp(0.75, 1.15, WearR.r);"
            "float3 awake = lerp(C.rgb * 0.65, min(float3(0.68,0.68,0.68), C.rgb * 1.35 + 0.03), saturate(VC.r * 0.45 + (1.0 - WearR.r) * 0.35));"
            "awake = lerp(awake, RustBC.rgb * 0.34, pat * RustAmt);"
            "return lerp(dormant, awake, saturate(Active));",
            {
                "C": g.color(s["color"]),
                "RustBC": (rust_bc, "RGB"),
                "RustAmt": g.scalar(s["rust"]),
                "Active": active,
                "VC": (vc, "RGB"),
                "ORM": (orm, "RGB"),
                "WearR": (wear_r, "RGB"),
                "Dirty": (dirty, "RGB"),
            },
            3,
        )
        rgh = g.custom(
            "Photoreal crown inlay roughness",
            "float r = lerp(0.56, R, saturate(Active)) + (WearR.r - 0.5) * 0.22 + (1.0 - Dirty.g) * 0.12;"
            "return clamp(r, 0.20, 0.78);",
            {"R": g.scalar(s["rgh"]), "Active": active, "WearR": (wear_r, "RGB"), "Dirty": (dirty, "RGB")},
            1,
        )
        n_b = g.custom(
            "Crown inlay RNM micro-wear normal",
            "float3 n1 = normalize(float3(N0.xy * 0.75, max(N0.z, 0.1)));"
            "float3 n2 = normalize(float3(NW.xy * 0.55, max(NW.z, 0.1)));"
            "return normalize(float3(n1.xy + n2.xy, n1.z * n2.z));",
            {"N0": (nrm, "RGB"), "NW": (wear_n, "RGB")},
            3,
        )
        em = g.custom(
            "Restrained realistic crown resonance (etched mineral glint, NOT neon LED stripe!)",
            "float breath = 0.78 + 0.22 * sin(T * 2.0 + ORM.r * 3.14);"
            "float vein = smoothstep(0.32, 0.85, saturate((1.0 - WearR.r) * 0.65 + VC.b * 0.85 + ORM.r * 0.30));"
            "return EC.rgb * Strength * (0.18 + 0.82 * vein) * breath * saturate(Active) * (1.0 + Charge * 1.45);",
            {
                "EC": g.color(em_tints[key]),
                "Strength": g.scalar(s["em"]),
                "VC": (vc, "RGB"),
                "ORM": (orm, "RGB"),
                "WearR": (wear_r, "RGB"),
                "T": t_node,
                "Active": active,
                "Charge": charge,
            },
            3,
        )
        g.out(col, u.MaterialProperty.MP_BASE_COLOR)
        g.out(g.scalar(s["met"]), u.MaterialProperty.MP_METALLIC)
        g.out(rgh, u.MaterialProperty.MP_ROUGHNESS)
        g.out(g.scalar(0.48), u.MaterialProperty.MP_SPECULAR)
        g.out(n_b, u.MaterialProperty.MP_NORMAL)
        g.out(em, u.MaterialProperty.MP_EMISSIVE_COLOR)
        g.finish()


def build_grip_materials(texs: dict, scan: dict) -> dict[str, u.Material]:
    """Build 4 photoreal scanned grip materials (Waxed Walnut, Seasoned Pine, Dark Rosewood, Parkerized Gunmetal Steel)."""
    out = {}

    # 1. Waxed Wood (false) + Pine + Sandalwood: Balanced warm-dark LINEAR timber matching M_Staff_BranchWoodV19 & ue_runebound_warhammer!
    wood_specs = {
        "M_StaffUpg_Grip_WaxedWood":  dict(tint=(0.185, 0.105, 0.055), dark=(0.045, 0.024, 0.012), r_min=0.46, r_max=0.74, use_bark=True),
        "M_StaffUpg_Grip_Pine":       dict(tint=(0.300, 0.185, 0.092), dark=(0.085, 0.048, 0.022), r_min=0.48, r_max=0.76, use_bark=False),
        "M_StaffUpg_Grip_Sandalwood": dict(tint=(0.220, 0.078, 0.048), dark=(0.055, 0.018, 0.013), r_min=0.38, r_max=0.64, use_bark=False),
    }
    for mname, ws in wood_specs.items():
        path = f"{UPG}/Materials/{mname}"
        g = MatGraph(path)
        uv = scaled_uv(g, 1.55)
        uv_f = scaled_uv(g, 3.8)
        vc = g.node(u.MaterialExpressionVertexColor)
        if ws["use_bark"]:
            bc = g.tex(scan["wood_bc"], u.MaterialSamplerType.SAMPLERTYPE_COLOR, uv)
            nrm = g.tex(scan["wood_n"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv)
            rmap = g.tex(scan["wood_orm"], u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv)
        else:
            bc = g.tex(scan["timber_bc"], u.MaterialSamplerType.SAMPLERTYPE_COLOR, uv)
            nrm = g.tex(scan["timber_n"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv)
            rmap = g.tex(scan["timber_r"], u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv)
        grain_n = g.tex(scan["grain_n"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv_f)
        wear_r = g.tex(scan["wear_r"], u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, uv_f)

        col = g.custom(
            "Photoreal oiled dark wood grip (warm-dark contrast grain harmonizing seamlessly with shaft wood)",
            "float lum = dot(BC.rgb, float3(0.299, 0.587, 0.114));"
            "float grain = saturate(lum * 1.42);"
            "float3 base = lerp(Dark.rgb, Tint.rgb, grain);"
            "base *= lerp(0.84, 1.08, WearR.r);"
            "return base * lerp(0.84, 1.0, saturate(1.0 - VC.r * 0.40));",
            {"BC": (bc, "RGB"), "Tint": g.color(ws["tint"]), "Dark": g.color(ws["dark"]), "WearR": (wear_r, "RGB"), "VC": (vc, "RGB")},
            3,
        )
        rgh = g.custom(
            "Hand-rubbed matte-satin wood grip roughness (NO plastic lacquer!)",
            "float r = lerp(RMin, RMax, saturate(RM.r * 0.65 + WearR.r * 0.35));"
            "return clamp(r, RMin, RMax);",
            {"RM": (rmap, "RGB"), "WearR": (wear_r, "RGB"), "RMin": g.scalar(ws["r_min"]), "RMax": g.scalar(ws["r_max"])},
            1,
        )
        n_b = g.custom(
            "Scanned wood pore + micro-grain RNM normal",
            "float3 n1 = normalize(float3(N0.xy * 0.95, max(N0.z, 0.1)));"
            "float3 n2 = normalize(float3(GN.xy * 0.32, max(GN.z, 0.1)));"
            "return normalize(float3(n1.xy + n2.xy, n1.z * n2.z));",
            {"N0": (nrm, "RGB"), "GN": (grain_n, "RGB")},
            3,
        )
        g.out(col, u.MaterialProperty.MP_BASE_COLOR)
        g.out(g.scalar(0.0), u.MaterialProperty.MP_METALLIC)
        g.out(rgh, u.MaterialProperty.MP_ROUGHNESS)
        g.out(g.scalar(0.36), u.MaterialProperty.MP_SPECULAR)
        g.out(n_b, u.MaterialProperty.MP_NORMAL)
        out[mname] = g.finish()

    # 2. Machined Alloy Grip: Dark parkerized forged gunmetal steel (ZERO mirror chrome banding!)
    out["M_StaffUpg_Grip_Alloy"] = build_forged_metal(
        f"{UPG}/Materials/M_StaffUpg_Grip_Alloy",
        texs,
        scan,
        (0.088, 0.095, 0.106),
        met=0.84,
        rgh=0.56,
        edge_gain=0.25,
        brushed=True,
        rust_amt=0.18,
    )
    return out


def upgrade_runes_relief_and_charge(scan: dict):
    """Photoreal deeply gouged oxidized-metal inlaid runes matching ue_runebound_warhammer & ue_thunder_god_hammer."""
    art = json.loads((LEGACY_RUNE_DIR / "Export/artwork.json").read_text(encoding="utf-8"))
    field_hlsl = (LEGACY_RUNE_DIR / "rune_field.hlsl").read_text(encoding="utf-8")
    # Desaturated antique inlaid metal & restrained mineral arcane dust palette (ZERO neon tattoos!)
    rune_pal = {
        "eagle_eye_rune": dict(metal=(0.16, 0.22, 0.20), glow=(0.24, 0.62, 0.50)),
        "crit_rune":      dict(metal=(0.20, 0.13, 0.11), glow=(0.76, 0.18, 0.07)),
        "storm_rune":     dict(metal=(0.16, 0.16, 0.22), glow=(0.40, 0.36, 0.76)),
    }
    glow_hlsl = (
        "float time = PreviewTime >= 0 ? PreviewTime : T;"
        "float along = 1.0 - saturate(UV.y);"
        "float spd = 0.12 + Charge * 0.40;"
        "float phase = frac(time * spd);"
        "float endFade = smoothstep(0.0, 0.16, phase) * (1.0 - smoothstep(0.82, 1.0, phase));"
        "float wave = exp2(-pow((along - phase) / 0.16, 2.0) * 2.0) * endFade;"
        "float breath = smoothstep(0.04, 0.96, 0.5 + 0.5 * sin(time * (BreathSpeed + Charge * 2.0) - along * 3.3));"
        "float edgeDetail = smoothstep(0.28, 0.80, Field.a);"
        "float intensity = GlowStrength * (0.20 + 0.36 * breath + 0.38 * wave) * (1.0 + Charge * 1.85) * edgeDetail * lerp(0.72, 1.18, WearR.r);"
        "float3 emission = GlowColor.rgb * intensity;"
        "float peak = max(emission.r, max(emission.g, emission.b));"
        "float cap = EmissionPeak * (1.0 + Charge * 1.25);"
        "return emission * min(1.0, cap / max(peak, 0.0001));"
    )
    speeds = {"eagle_eye_rune": 0.92, "crit_rune": 1.08, "storm_rune": 1.22}
    for key, src in art.items():
        tex = u.load_asset(f"{BASE}/RuneRefinement20261009/Textures/{src['texture']}")
        if not tex:
            print(f"WARN_SKIP_RUNE_MISSING_TEX {key}", flush=True)
            continue
        path = f"{BASE}/RuneRefinement20261009/Materials/M_StaffRuneCraft_{key}"
        g = MatGraph(path)
        g.mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
        g.mat.set_editor_property("opacity_mask_clip_value", 0.333)
        uv = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
        uv_w = scaled_uv(g, 3.0)
        wear_r = g.tex(scan["wear_r"], u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, uv_w)
        grain_n = g.tex(scan["grain_n"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv_w)
        tex_p = g.node(
            u.MaterialExpressionTextureObjectParameter,
            parameter_name="RuneTexture",
            texture=tex,
            sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE,
        )
        rect = src["uv_rect"]
        field = g.custom(
            "Upgraded rune engraved field",
            field_hlsl,
            {
                "UV": uv,
                "RuneTexture": tex_p,
                "ArtOrigin": g.color((rect[0], rect[1], 0.0), "ArtOrigin"),
                "ArtSize": g.color((rect[2], rect[3], 0.0), "ArtSize"),
                "BevelStrength": g.scalar(0.68, "BevelStrength"),
            },
            4,
        )
        metal_c = g.custom(
            "Tarnished oxidized metallic inlaid rune base",
            "return Metal.rgb * (0.42 + Field.a * 0.65) * lerp(0.75, 1.15, WearR.r);",
            {"Metal": g.color(rune_pal[key]["metal"], "MetalColor"), "Field": field, "WearR": (wear_r, "RGB")},
            3,
        )
        rgh = g.custom("Oxidized inlaid rune roughness", "return clamp(0.36 + Field.a * 0.10 + (WearR.r - 0.5) * 0.16, 0.28, 0.62);", {"Field": field, "WearR": (wear_r, "RGB")}, 1)
        nrm = g.custom(
            "Deepened engraved bevel + grain normal",
            "float3 n1 = normalize(float3(Field.g * 1.65, Field.b * 1.65, 1.0));"
            "float3 n2 = normalize(float3(GN.xy * 0.28, max(GN.z, 0.1)));"
            "return normalize(float3(n1.xy + n2.xy, n1.z * n2.z));",
            {"Field": field, "GN": (grain_n, "RGB")},
            3,
        )
        em = g.custom(
            "Restrained etched rune glow with cast surge",
            glow_hlsl,
            {
                "UV": uv,
                "Field": field,
                "WearR": (wear_r, "RGB"),
                "T": g.node(u.MaterialExpressionTime),
                "PreviewTime": g.scalar(-1.0, "PreviewTime"),
                "BreathSpeed": g.scalar(speeds[key], "BreathSpeed"),
                "GlowColor": g.color(rune_pal[key]["glow"], "GlowColor"),
                "GlowStrength": g.scalar(0.38, "GlowStrength"),
                "EmissionPeak": g.scalar(0.65, "EmissionPeak"),
                "Charge": g.scalar(0.0, "StaffChargeLevel", cpd_index=3),
            },
            3,
        )
        g.out(metal_c, u.MaterialProperty.MP_BASE_COLOR)
        g.out(g.scalar(0.78, "Metallic"), u.MaterialProperty.MP_METALLIC)
        g.out(rgh, u.MaterialProperty.MP_ROUGHNESS)
        g.out(g.scalar(0.46), u.MaterialProperty.MP_SPECULAR)
        g.out(nrm, u.MaterialProperty.MP_NORMAL)
        op_mask = g.node(u.MaterialExpressionComponentMask, r=True, g=False, b=False, a=False)
        g.wire(field, op_mask, "Input")
        g.out(op_mask, u.MaterialProperty.MP_OPACITY_MASK)
        g.out(em, u.MaterialProperty.MP_EMISSIVE_COLOR)
        g.finish()


def build_tail_materials(texs: dict, scan: dict) -> dict[str, u.Material]:
    """Photoreal antique artifact tail charms + EXACT 7-segment USwordTasselMeshComponent WPO skinning (ZERO neon candy!)."""
    specs = json.loads(LEGACY_TAIL_JSON.read_text(encoding="utf-8"))
    pal = {
        "ice_soul_pendant":  dict(metal=(0.22, 0.25, 0.28), elem=(0.12, 0.22, 0.30), em_col=(0.30, 0.56, 0.74), em=0.14, rgh_e=0.30, met_e=0.05),
        "thunder_bell":      dict(metal=(0.24, 0.16, 0.080),elem=(0.16, 0.14, 0.22), em_col=(0.44, 0.42, 0.80), em=0.24, rgh_e=0.36, met_e=0.58),
        "purification_vine": dict(metal=(0.22, 0.14, 0.075),elem=(0.024, 0.082, 0.044),em_col=(0.12, 0.38, 0.20), em=0.09, rgh_e=0.38, met_e=0.12),
        "flame_pendant":     dict(metal=(0.10, 0.095, 0.095),elem=(0.07, 0.020, 0.010),em_col=(0.90, 0.16, 0.012),em=0.44, rgh_e=0.52, met_e=0.04),
    }
    out = {}
    for mesh_name, spec in specs.items():
        key = mesh_name.removeprefix("SM_Staff_tail_charm_")
        p = pal[key]
        for is_metal in (True, False):
            mname = f"M_StaffTailCraft_{key}_{'Metal' if is_metal else 'Element'}"
            path = f"{BASE}/GripTailRefinement20261009/Materials/{mname}"
            g = MatGraph(path)
            g.mat.set_editor_property("tangent_space_normal", False)
            uv0 = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
            uv_m = scaled_uv(g, 2.0)
            skin_uv = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=1)
            vc = g.node(u.MaterialExpressionVertexColor)
            lp = g.local_pos()
            active = g.scalar(0.0, "TasselActive")
            charge = g.scalar(0.0, "StaffChargeLevel", cpd_index=3)
            t_node = g.node(u.MaterialExpressionTime)

            if is_metal:
                orm = g.tex(texs["T_StaffUpg_Metal_ORM"], u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv0)
                nrm = g.tex(texs["T_StaffUpg_Metal_Normal"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv0)
                wear_n = g.tex(scan["wear_n"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv_m)
                wear_r = g.tex(scan["wear_r"], u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, uv_m)
                dirty = g.tex(scan["dirty_m"], u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv_m)
                col = g.custom(
                    "Antique oxidized tail metal 4K color",
                    "float pat = saturate(ORM.g * 0.55 + (1.0 - Dirty.g) * 0.45);"
                    "return lerp(C.rgb, C.rgb * 0.26, pat * 0.65) * lerp(0.84, 1.14, WearR.r);",
                    {"C": g.color(p["metal"]), "ORM": (orm, "RGB"), "Dirty": (dirty, "RGB"), "WearR": (wear_r, "RGB")},
                    3,
                )
                rgh = g.custom(
                    "Tail weathered metal roughness",
                    "return clamp(0.40 + (ORM.r - 0.5) * 0.18 + (WearR.r - 0.5) * 0.20 + (1.0 - Dirty.g) * 0.12, 0.26, 0.74);",
                    {"ORM": (orm, "RGB"), "WearR": (wear_r, "RGB"), "Dirty": (dirty, "RGB")},
                    1,
                )
                n_b = g.custom(
                    "Tail metal RNM normal",
                    "float3 n1 = normalize(float3(N0.xy * 0.78, max(N0.z, 0.1)));"
                    "float3 n2 = normalize(float3(NW.xy * 0.50, max(NW.z, 0.1)));"
                    "return normalize(float3(n1.xy + n2.xy, n1.z * n2.z));",
                    {"N0": (nrm, "RGB"), "NW": (wear_n, "RGB")},
                    3,
                )
                g.out(col, u.MaterialProperty.MP_BASE_COLOR)
                g.out(g.scalar(0.88), u.MaterialProperty.MP_METALLIC)
                g.out(rgh, u.MaterialProperty.MP_ROUGHNESS)
                g.out(g.scalar(0.46), u.MaterialProperty.MP_SPECULAR)
                g.out(orm, u.MaterialProperty.MP_AMBIENT_OCCLUSION, "B")
                tan_n = (n_b, "")
            else:
                msk = g.tex(texs["T_StaffUpg_Crystal_Mask"], u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv0)
                nrm = g.tex(texs["T_StaffUpg_Crystal_Normal"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv0)
                grain_n = g.tex(scan["grain_n"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv_m)
                wear_r = g.tex(scan["wear_r"], u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, uv_m)
                col = g.custom(
                    "Photoreal weathered mineral/artifact tail core",
                    "float3 base = lerp(C.rgb * 0.55, C.rgb * 1.25 + 0.02, saturate(M.r * 0.55 + M.g * 0.45));"
                    "return base * lerp(0.80, 1.12, WearR.r);",
                    {"C": g.color(p["elem"]), "M": (msk, "RGB"), "WearR": (wear_r, "RGB")},
                    3,
                )
                rgh = g.custom(
                    "Tail artifact roughness",
                    "return clamp(R + (M.r - 0.5) * 0.14 + (WearR.r - 0.5) * 0.16, 0.16, 0.64);",
                    {"R": g.scalar(p["rgh_e"]), "M": (msk, "RGB"), "WearR": (wear_r, "RGB")},
                    1,
                )
                n_b = g.custom(
                    "Tail artifact RNM normal",
                    "float3 n1 = normalize(float3(N0.xy * 0.55, max(N0.z, 0.1)));"
                    "float3 n2 = normalize(float3(GN.xy * 0.30, max(GN.z, 0.1)));"
                    "return normalize(float3(n1.xy + n2.xy, n1.z * n2.z));",
                    {"N0": (nrm, "RGB"), "GN": (grain_n, "RGB")},
                    3,
                )
                em = g.custom(
                    "Restrained smoldering/mineral tail glint + cast surge",
                    "float b = 0.78 + 0.22 * sin(T * 1.9 + M.r * 3.14);"
                    "float vein = smoothstep(0.22, 0.85, M.g * 0.85 + (1.0 - WearR.r) * 0.35);"
                    "return EC.rgb * Str * (0.20 + 0.80 * vein) * b * (1.0 + Chg * 1.45);",
                    {"EC": g.color(p["em_col"]), "Str": g.scalar(p["em"]), "M": (msk, "RGB"), "WearR": (wear_r, "RGB"), "T": t_node, "Chg": charge},
                    3,
                )
                g.out(col, u.MaterialProperty.MP_BASE_COLOR)
                g.out(g.scalar(p["met_e"]), u.MaterialProperty.MP_METALLIC)
                g.out(rgh, u.MaterialProperty.MP_ROUGHNESS)
                g.out(g.scalar(0.48), u.MaterialProperty.MP_SPECULAR)
                g.out(em, u.MaterialProperty.MP_EMISSIVE_COLOR)
                tan_n = (n_b, "")

            # Exact 7-segment USwordTasselMeshComponent WPO + WorldNormal skinning!
            bindings = {"Skin": skin_uv, "Active": active, "Mask": (vc, "R")}
            for j, rest in enumerate(spec["guides_cm"][:7]):
                q = g.node(u.MaterialExpressionVectorParameter, parameter_name=f"TasselQ{j}", default_value=u.LinearColor(0, 0, 0, 1))
                qa = g.node(u.MaterialExpressionAppendVector)
                g.wire(q, qa, "A", "RGB")
                g.wire(q, qa, "B", "A")
                bindings[f"R{j}"] = g.color(rest)
                bindings[f"P{j}"] = g.color(rest, f"TasselP{j}")
                bindings[f"Q{j}"] = qa
            pre = (
                "float3 R[7]={R0,R1,R2,R3,R4,R5,R6};"
                "float3 P[7]={P0,P1,P2,P3,P4,P5,P6};"
                "float4 Q[7]={Q0,Q1,Q2,Q3,Q4,Q5,Q6};"
                "int a=clamp((int)floor(Skin.x+0.01),0,6); int b=min(a+1,6); float w=saturate(1.0-Skin.y);"
            )
            deform = g.custom(
                "StaffTailSkinPosition",
                pre + "float3 va=V-R[a],vb=V-R[b];"
                "float3 pa=va+2*cross(Q[a].xyz,cross(Q[a].xyz,va)+Q[a].w*va)+P[a];"
                "float3 pb=vb+2*cross(Q[b].xyz,cross(Q[b].xyz,vb)+Q[b].w*vb)+P[b];"
                "return (lerp(pa,pb,w)-V)*(Active*Mask);",
                dict(bindings, V=lp),
                3,
            )
            w_deform = g.node(
                u.MaterialExpressionTransform,
                transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
                transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD,
            )
            g.wire(deform, w_deform, "Input")
            g.out(w_deform, u.MaterialProperty.MP_WORLD_POSITION_OFFSET)

            loc_n = g.node(
                u.MaterialExpressionTransform,
                transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_TANGENT,
                transform_type=u.MaterialVectorCoordTransform.TRANSFORM_LOCAL,
            )
            g.wire(tan_n[0], loc_n, "Input", tan_n[1])
            rot_n = g.custom(
                "StaffTailSkinNormal",
                pre + "float3 na=V+2*cross(Q[a].xyz,cross(Q[a].xyz,V)+Q[a].w*V);"
                "float3 nb=V+2*cross(Q[b].xyz,cross(Q[b].xyz,V)+Q[b].w*V);"
                "return normalize(lerp(V,lerp(na,nb,w),Active*Mask));",
                dict(bindings, V=loc_n),
                3,
            )
            w_nrm = g.node(
                u.MaterialExpressionTransform,
                transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
                transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD,
            )
            g.wire(rot_n, w_nrm, "Input")
            g.out(w_nrm, u.MaterialProperty.MP_NORMAL)
            out[mname] = g.finish()
    return out


def build_gpu_vfx_materials() -> dict[str, u.Material]:
    """Build restrained realistic single-draw-call GPU InstancedStaticMesh particle VFX materials!
    Zero Niagara compile hitch, zero square artifacts (radial clip + T_VFX_Noise/Smoke + DepthFade).
    Reads PerInstanceCustomData [0]=Seed, [1]=Phase, [2]=SizeCm, [3]=OrbitRadiusCm
    and CustomPrimitiveData [0..2]=ElementTint, [3]=ChargeLevel, [4]=CrownActive, [5]=ElementId.
    """
    tex_noise = u.load_asset(VFX_NOISE)
    tex_smoke = u.load_asset(VFX_SMOKE)
    if not tex_noise or not tex_smoke:
        raise RuntimeError(f"Missing shared VFX textures: noise={tex_noise} smoke={tex_smoke}")

    vfx_out = {}
    for is_crown in (False, True):
        mname = "M_StaffCrownResonanceVFX" if is_crown else "M_StaffElementVFX"
        path = f"{UPG}/VFX/{mname}"
        g = MatGraph(path)
        g.mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
        g.mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
        g.mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_AFTER_DOF)
        g.mat.set_editor_property("two_sided", True)
        g.mat.set_editor_property("output_translucent_velocity", False)
        MEL.set_base_material_usage(g.mat, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)

        uv = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
        t_node = g.node(u.MaterialExpressionTime)
        cd_seed = g.node(u.MaterialExpressionPerInstanceCustomData, data_index=0, const_default_value=0.37)
        cd_phase = g.node(u.MaterialExpressionPerInstanceCustomData, data_index=1, const_default_value=0.25)
        cd_size = g.node(u.MaterialExpressionPerInstanceCustomData, data_index=2, const_default_value=2.4)
        cd_rad = g.node(u.MaterialExpressionPerInstanceCustomData, data_index=3, const_default_value=4.5)

        tint = g.color((0.76, 0.88, 1.0), "StaffElementTint", cpd_index=0)
        charge = g.scalar(0.0, "StaffChargeLevel", cpd_index=3)
        crown_act = g.scalar(1.0, "StaffCrownActive", cpd_index=4)
        elem_id = g.scalar(0.0, "StaffElementId", cpd_index=5)
        noise_o = g.tex_obj(tex_noise, u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)
        smoke_o = g.tex_obj(tex_smoke, u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)

        # WPO: Collapse tiny /Engine/BasicShapes/Plane (100x100 scaled 0.001 in C++ -> 0.1 cm)
        # and expand cleanly into a camera-facing billboard moving along restrained elemental trajectories!
        cam_pos = g.node(u.MaterialExpressionCameraPositionWS)
        obj_pos = g.node(u.MaterialExpressionObjectPositionWS)
        world_pos = g.node(
            u.MaterialExpressionWorldPosition,
            world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS,
        )
        wpo_code = (
            "int eid = (int)floor(ElemId + 0.5);"
            "float speed = (eid == 4 ? 1.55 : eid == 2 ? 0.62 : eid == 1 ? 0.38 : 0.46) * (1.0 + Charge * 1.15);"
            "float life = frac(T * speed + Phase);"
            "float ang = Seed * 6.2831853 + T * (eid == 3 ? 0.85 : eid == 4 ? 2.4 : 0.42) * (Seed > 0.5 ? 1.0 : -1.0);"
            "float orbit = OrbitCm * (0.72 + 0.35 * sin(life * 3.14159));"
            "float zDrift = 0.0;"
            "if (eid == 1) zDrift = -life * 9.5;"             # Ice: gently sinking cold mist & frost
            "else if (eid == 2) zDrift = life * 11.5;"        # Magma: gently rising embers
            "else if (eid == 3) zDrift = life * 8.0;"         # Jade: gently ascending firefly motes
            "else if (eid == 4) { orbit *= 0.82 + 0.25 * frac(sin(floor(T * 10.0 + Seed * 31.0) * 43.1) * 719.3); zDrift = (Seed - 0.5) * 6.0; }"
            "else zDrift = (life - 0.35) * 5.5;"              # White quartz: subtle floating star dust
            + ("orbit *= 1.18; zDrift *= 0.45;" if is_crown else "")
            + "float3 localDrift = float3(cos(ang) * orbit, sin(ang) * orbit, zDrift);"
            "float3 viewDir = normalize(CamPos - WorldPos);"
            "float3 upRef = abs(viewDir.z) < 0.92 ? float3(0,0,1) : float3(1,0,0);"
            "float3 camRight = normalize(cross(upRef, viewDir));"
            "float3 camUp = cross(viewDir, camRight);"
            "float env = sin(life * 3.14159265);"
            "float sz = SizeCm * 0.56 * (0.55 + 0.55 * env) * (1.0 + Charge * 0.30)"
            + (" * saturate(CrownAct);" if is_crown else ";")
            + "float2 quad = (UV - 0.5) * 2.0 * sz;"
            "return localDrift + camRight * quad.x + camUp * quad.y;"
        )
        wpo = g.custom(
            "Camera-facing GPU elemental micro-particle motion",
            wpo_code,
            {
                "UV": uv,
                "T": t_node,
                "Seed": cd_seed,
                "Phase": cd_phase,
                "SizeCm": cd_size,
                "OrbitCm": cd_rad,
                "Charge": charge,
                "CrownAct": crown_act,
                "ElemId": elem_id,
                "CamPos": cam_pos,
                "WorldPos": world_pos,
            },
            3,
        )
        g.out(wpo, u.MaterialProperty.MP_WORLD_POSITION_OFFSET)

        # Fragment: Soft radial core + wispy smoke/spark noise (ZERO square borders!)
        frag_code = (
            "int eid = (int)floor(ElemId + 0.5);"
            "float speed = (eid == 4 ? 1.55 : eid == 2 ? 0.62 : eid == 1 ? 0.38 : 0.46) * (1.0 + Charge * 1.15);"
            "float life = frac(T * speed + Phase);"
            "float env = smoothstep(0.0, 0.22, life) * (1.0 - smoothstep(0.62, 1.0, life));"
            "float2 c = UV * 2.0 - 1.0;"
            "float r = length(c);"
            "float borderClip = 1.0 - smoothstep(0.76, 0.98, r);"
            "float n1 = Texture2DSample(NoiseTex, NoiseTexSampler, UV * 1.4 + float2(Seed * 2.7, -life * 0.55)).r;"
            "float s1 = Texture2DSample(SmokeTex, SmokeTexSampler, UV * 1.1 + float2(-Seed * 1.9, -life * 0.35)).r;"
            "float shape = 0.0;"
            "float3 col = Tint.rgb;"
            "float op = 0.48;"
            "if (eid == 1) {"  # Ice: delicate pale frost vapor + razor-sharp cold ice glints
            "  if (Seed > 0.45) { shape = saturate(exp(-r * r * 6.5) * (0.35 + 0.65 * s1)); op = 0.10; col = float3(0.62, 0.74, 0.84); }"
            "  else { float star = exp(-r * r * 42.0) + 0.50 * exp(-abs(c.x) * 34.0) * exp(-abs(c.y) * 8.0) + 0.50 * exp(-abs(c.y) * 34.0) * exp(-abs(c.x) * 8.0); shape = saturate(star); op = 0.54; col = float3(0.84, 0.92, 1.15); }"
            "} else if (eid == 2) {"  # Magma: tiny crisp glowing physical ash embers + wispy dark soot
            "  if (Seed > 0.25) { shape = exp(-r * r * 42.0) * (0.65 + 0.35 * n1); op = 0.78; col = lerp(float3(1.45, 0.18, 0.012), float3(2.05, 0.72, 0.10), saturate(exp(-r * r * 60.0))); }"
            "  else { shape = exp(-r * r * 8.5) * s1 * 0.55; op = 0.10; col = float3(0.12, 0.07, 0.05); }"
            "} else if (eid == 3) {"  # Jade: fine subtle sage-gold pollen motes (NO big fuzzy green blobs!)
            "  shape = exp(-r * r * 44.0) * (0.70 + 0.30 * n1); op = 0.44; col = lerp(float3(0.24, 0.62, 0.32), float3(0.76, 0.84, 0.46), exp(-r * r * 58.0));"
            "} else if (eid == 4) {"  # Storm: razor-sharp cold blue-white static sparks
            "  float flk = step(0.30, frac(sin(floor(T * 14.0 + Seed * 57.0) * 91.7) * 43758.5));"
            "  float arc = exp(-abs(c.y + (n1 - 0.5) * 0.36) * 32.0) * (1.0 - smoothstep(0.06, 0.84, abs(c.x)));"
            "  shape = saturate(arc * 0.95 + exp(-r * r * 44.0) * 0.62) * (0.24 + 0.76 * flk);"
            "  op = 0.66; col = lerp(float3(0.56, 0.64, 1.32), float3(1.16, 1.24, 1.52), exp(-r * r * 52.0));"
            "} else {"  # White Quartz: fine neutral mineral dust specks
            "  shape = exp(-r * r * 46.0) * (0.70 + 0.30 * n1); op = 0.30; col = float3(0.88, 0.92, 1.00);"
            "}"
            "float alpha = saturate(shape * borderClip * env * op * (1.0 + Charge * 0.65))"
            + (" * saturate(CrownAct);" if is_crown else ";")
            + "return float4(col * (1.0 + Charge * 0.85), alpha);"
        )
        frag = g.custom(
            "Soft radial GPU elemental micro-VFX fragment",
            frag_code,
            {
                "UV": uv,
                "T": t_node,
                "Seed": cd_seed,
                "Phase": cd_phase,
                "Tint": tint,
                "Charge": charge,
                "CrownAct": crown_act,
                "ElemId": elem_id,
                "NoiseTex": noise_o,
                "SmokeTex": smoke_o,
            },
            4,
        )
        rgb = g.node(u.MaterialExpressionComponentMask, r=True, g=True, b=True, a=False)
        alp = g.node(u.MaterialExpressionComponentMask, r=False, g=False, b=False, a=True)
        g.wire(frag, rgb, "Input")
        g.wire(frag, alp, "Input")
        df = g.node(u.MaterialExpressionDepthFade, fade_distance_default=5.0)
        g.wire(alp, df, "Opacity")
        g.out(rgb, u.MaterialProperty.MP_EMISSIVE_COLOR)
        g.out(df, u.MaterialProperty.MP_OPACITY)
        vfx_out[mname] = g.finish()
    return vfx_out


# =============================================================================
# 3. Import All 16 Upgraded Meshes + Generate 4-Level LODs Across All Static Parts
# =============================================================================
def apply_4_lods(mesh: u.StaticMesh, label: str):
    before_lods = int(SM_SUB.get_lod_count(mesh))
    red = u.StaticMeshReductionOptions()
    red.auto_compute_lod_screen_size = False
    red.reduction_settings = [u.StaticMeshReductionSettings(percent_triangles=f, screen_size=s) for f, s in LOD_SPEC]
    new_lods = int(SM_SUB.set_lods(mesh, red))
    tris = [int(mesh.get_num_triangles(i)) for i in range(new_lods)]
    receipt["lods"][label] = {"before": before_lods, "after": new_lods, "tris": tris}
    print(f"LOD4_APPLIED {label:42s} {before_lods}->{new_lods} tris={tris}", flush=True)


def import_and_install_meshes(mesh_entries: list[dict], mat_lookup: dict[str, u.MaterialInterface]):
    flag = "Interchange.FeatureFlags.Import.FBX"
    prev_flag = u.SystemLibrary.get_console_variable_int_value(flag)
    u.SystemLibrary.execute_console_command(None, f"{flag} 0")
    try:
        opts = u.FbxImportUI()
        opts.set_editor_property("import_mesh", True)
        opts.set_editor_property("import_as_skeletal", False)
        opts.set_editor_property("mesh_type_to_import", u.FBXImportType.FBXIT_STATIC_MESH)
        opts.set_editor_property("automated_import_should_detect_type", False)
        opts.set_editor_property("import_materials", False)
        opts.set_editor_property("import_textures", False)
        sdata = opts.get_editor_property("static_mesh_import_data")
        for k, v in dict(
            combine_meshes=True,
            auto_generate_collision=False,
            import_uniform_scale=1.0,
            convert_scene=True,
            convert_scene_unit=False,
            normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,
            vertex_color_import_option=u.VertexColorImportOption.REPLACE,
            build_nanite=False,
        ).items():
            sdata.set_editor_property(k, v)

        for entry in mesh_entries:
            name = entry["name"]
            is_tail = bool(entry.get("tail_dynamics", False))
            # Delete any prior staged mesh so UFbxFactory honors VertexColorImportOption.REPLACE
            # instead of inheriting legacy IGNORE from old V21/V38 AssetImportData!
            mesh_pkg = f"{BASE}/Meshes/{name}"
            if EAL.does_asset_exist(mesh_pkg):
                EAL.delete_asset(mesh_pkg)
            sdata.set_editor_property("generate_lightmap_u_vs", not is_tail)
            task = u.AssetImportTask()
            task.set_editor_property("filename", entry["fbx"])
            task.set_editor_property("destination_path", BASE + "/Meshes")
            task.set_editor_property("destination_name", name)
            task.set_editor_property("automated", True)
            task.set_editor_property("replace_existing", True)
            task.set_editor_property("save", False)
            task.set_editor_property("options", opts)
            AT.import_asset_tasks([task])

            mesh = u.load_asset(mesh_pkg)
            if not mesh:
                raise RuntimeError(f"Failed importing mesh {name}")
            aid = mesh.get_editor_property("asset_import_data")
            if aid and hasattr(aid, "get_editor_property"):
                vco = aid.get_editor_property("vertex_color_import_option")
                if vco != u.VertexColorImportOption.REPLACE:
                    raise RuntimeError(f"VertexColorImportOption mismatch on {name}: {vco}")

            # Bind canonical materials matching exact slot names
            slots = list(mesh.get_editor_property("static_materials"))
            bound = []
            for i, slot in enumerate(slots):
                slot_nm = str(slot.get_editor_property("imported_material_slot_name")).split(".")[0]
                if slot_nm not in mat_lookup and i < len(entry["materials"]):
                    slot_nm = entry["materials"][i]
                mat_obj = mat_lookup.get(slot_nm)
                if not mat_obj:
                    raise RuntimeError(f"Missing material '{slot_nm}' for mesh {name} (avail={list(mat_lookup.keys())})")
                mesh.set_material(i, mat_obj)
                bound.append(mat_obj.get_path_name())

            # Full precision UVs + disable lightmap UV & Nanite for soft-rope dynamic tails
            lod0 = SM_SUB.get_lod_build_settings(mesh, 0)
            lod0.use_full_precision_u_vs = True
            lod0.recompute_normals = False
            lod0.recompute_tangents = True
            if is_tail:
                lod0.generate_lightmap_u_vs = False
            SM_SUB.set_lod_build_settings(mesh, 0, lod0)
            if is_tail:
                ns = mesh.get_editor_property("nanite_settings")
                ns.enabled = False
                mesh.set_editor_property("nanite_settings", ns)
            else:
                apply_4_lods(mesh, name)

            save_asset(mesh)
            receipt["meshes"][name] = {
                "path": mesh.get_path_name(),
                "materials": bound,
                "triangles_lod0": int(mesh.get_num_triangles(0)),
                "lod_count": int(SM_SUB.get_lod_count(mesh)),
                "tail_dynamics": is_tail,
            }
            print(f"MESH_INSTALLED {name:42s} lods={SM_SUB.get_lod_count(mesh)} tris0={mesh.get_num_triangles(0)}", flush=True)

        # Also apply 4-level LODs to retained high-poly 4 Crowns (10k-23k)! (SM_Staff_Body is now imported fresh above!)
        for extra in (
            "SM_Staff_crown_spike_crown",
            "SM_Staff_crown_current_crown",
            "SM_Staff_crown_wreath_crown",
            "SM_Staff_crown_heat_crown",
        ):
            em = u.load_asset(f"{BASE}/Meshes/{extra}")
            if em:
                apply_4_lods(em, extra)
                save_asset(em)
    finally:
        u.SystemLibrary.execute_console_command(None, f"{flag} {prev_flag}")


def main():
    print("=== ApprenticeStaffUpgrade20261204 Photoreal PBR R2 UE 5.8 Installer START ===", flush=True)
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    texs = import_2k_textures(manifest["textures"])
    scan = load_scanned_library()

    # Build/upgrade all materials (100% unified with FPSGAME scanned 4K PBR weapons & v3.1 scenes!)
    m_mount = build_forged_metal(UPG + "/Materials/M_StaffUpg_Mount", texs, scan, (0.28, 0.20, 0.12), met=0.86, rgh=0.42, edge_gain=0.48, brushed=False, rust_amt=0.26)
    m_mana_bronze = build_forged_metal(UPG + "/Materials/M_StaffUpg_ManaMetal_Bronze", texs, scan, (0.26, 0.17, 0.095), met=0.86, rgh=0.42, edge_gain=0.46, brushed=False, rust_amt=0.26)
    m_mana_steel = build_forged_metal(UPG + "/Materials/M_StaffUpg_ManaMetal_Steel", texs, scan, (0.20, 0.22, 0.25), met=0.88, rgh=0.38, edge_gain=0.50, brushed=True, rust_amt=0.16)
    m_quartz_core = build_quartz_core(texs, scan)
    m_quartz_world = build_quartz_shell(QUARTZ_WORLD, texs, scan, preview=False)
    build_quartz_shell(QUARTZ_PREVIEW, texs, scan, preview=True)
    m_ice = build_ice_head(texs, scan)
    m_magma = build_magma_head(texs, scan)
    m_jade = build_jade_head(texs, scan)
    m_storm_shell, m_storm_inner = build_storm_materials(texs, scan)
    m_vein_chain = build_mana_vein(UPG + "/Materials/M_StaffUpg_ManaVein_Chain", scan, is_chain=True)
    m_vein_direct = build_mana_vein(UPG + "/Materials/M_StaffUpg_ManaVein_Direct", scan, is_chain=False)

    upgrade_crowns_2k_and_resonance(texs, scan)
    upgrade_runes_relief_and_charge(scan)
    tail_mats = build_tail_materials(texs, scan)
    build_gpu_vfx_materials()

    # Clean retired grip_lining assets from isolated Host so publish stays strictly 5-slot
    for retired in (
        f"{BASE}/Meshes/SM_Staff_grip_lining_false",
        f"{BASE}/Meshes/SM_Staff_grip_lining_alloy_grip",
        f"{BASE}/Meshes/SM_Staff_grip_lining_pine_grip",
        f"{BASE}/Meshes/SM_Staff_grip_lining_sandalwood_grip",
        f"{UPG}/Materials/M_StaffUpg_Grip_WaxedWood",
        f"{UPG}/Materials/M_StaffUpg_Grip_Pine",
        f"{UPG}/Materials/M_StaffUpg_Grip_Sandalwood",
        f"{UPG}/Materials/M_StaffUpg_Grip_Alloy",
    ):
        if EAL.does_asset_exist(retired):
            EAL.delete_asset(retired)

    # Load preserved existing materials (wood, hemp) + all new Photoreal R2 materials
    mat_lookup = {
        "M_Staff_BranchWoodV19": u.load_asset(BASE + "/SolidRepairV19/Materials/M_Staff_BranchWoodV19"),
        "M_Staff_HempV19": u.load_asset(BASE + "/SolidRepairV19/Materials/M_Staff_HempV19"),
        "M_StaffUpg_Mount": m_mount,
        "M_StaffUpg_QuartzCore": m_quartz_core,
        "M_Staff_QuartzDenseV22": m_quartz_world,
        "M_StaffCraft_Ice_V38": m_ice,
        "M_StaffCraft_Magma_V38": m_magma,
        "M_StaffCraft_Jade_V37": m_jade,
        "M_StaffCraft_Storm_V38": m_storm_shell,
        "M_StaffCraft_StormInner_V38": m_storm_inner,
        "M_StaffUpg_ManaMetal_Bronze": m_mana_bronze,
        "M_StaffUpg_ManaMetal_Steel": m_mana_steel,
        "M_StaffUpg_ManaVein_Chain": m_vein_chain,
        "M_StaffUpg_ManaVein_Direct": m_vein_direct,
    }
    mat_lookup.update(tail_mats)
    missing = [k for k, v in mat_lookup.items() if v is None]
    if missing:
        raise RuntimeError(f"Missing preserved materials in isolated host: {missing}")

    import_and_install_meshes(manifest["meshes"], mat_lookup)
    receipt["complete"] = True
    flush_receipt()
    print(f"STAFF_UPGRADE_UE_INSTALL_OK meshes={len(receipt['meshes'])} mats={len(receipt['materials'])} lods={len(receipt['lods'])}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        receipt["errors"].append(traceback.format_exc())
        flush_receipt()
        raise
