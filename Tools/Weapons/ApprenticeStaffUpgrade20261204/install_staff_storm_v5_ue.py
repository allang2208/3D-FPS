"""FPSGAME Apprentice Staff — Storm Core V5 (Option A) UE 5.8 Isolated-Host Importer & Shaders.

Creates/updates in isolated StaffUpgradeHost:
  1. /Game/Weapons/ApprenticeStaff20260927/Upgrade20261204/Materials/M_StaffV5_StormCopper
     (Burnished antique copper electromagnetic coils, bronze clamps, lugs & discharge electrode pins — ClearCoat + readable metallic)
  2. /Game/Weapons/ApprenticeStaff20260927/Upgrade20261204/Materials/M_StaffV5_StormNebula
     (Recessed swirling dark indigo-violet thundercloud mist + incandescent pale blue-white ball-lightning singularity heart!)
  3. /Game/Weapons/ApprenticeStaff20260927/ElementHeadsV38/Materials/M_StaffCraft_Storm_V38
     (Crystal-clear diamond-cut smoky obsidian-indigo outer gem shell — ultra-low Roughness 0.015..0.048, crisp beveled white specular glints,
      strong refraction 1.06..1.24, transparent face centers so the swirling nebula & ball-lightning core shine right through!)
  4. /Game/Weapons/ApprenticeStaff20260927/ElementHeadsV38/Materials/M_StaffCraft_StormInner_V38
     (Endpoint-locked 12 Hz animated high-voltage cold blue-white lightning bolts firing cleanly from core -> all 6 copper electrode pins!)
  5. /Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_head_crystal_storm_core
     (1:1 cm FBX import, VertexColor REPLACE, 4-LOD, non-Nanite translucent safe, exact 5 material slots wired!)
Preserves G-key illumination (StaffLightAmount + EyeAdaptationInverse) and CPD[3]=StaffChargeLevel 100%!
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

BASE = "/Game/Weapons/ApprenticeStaff20260927"
UPG = BASE + "/Upgrade20261204"
MAT_UPG = UPG + "/Materials"
MESH_DST = BASE + "/Meshes"
TEX_V3 = UPG + "/TexturesV3"

FBX_SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaffHeadRedesign20261206\ExportV5Storm\Meshes\SM_Staff_head_crystal_storm_core.fbx")
RECEIPT_PATH = Path(r"F:\FPSGAMEData\ArtProduction\ApprenticeStaff\HeadRedesign20261206\host_import_v5_storm_receipt.json")

VFX_NOISE = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_01"
VFX_SMOKE = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Smoke_01"

EAL = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
MEL = u.MaterialEditingLibrary
SAVED: list[str] = []


def save_asset(asset):
    pkg = asset.get_outer().get_name()
    if not EAL.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed saving {pkg}")
    SAVED.append(pkg)


class MatGraph:
    def __init__(self, path: str):
        self.path = path
        if EAL.does_asset_exist(path):
            self.mat = u.load_asset(path)
        else:
            pkg_dir, name = path.rsplit("/", 1)
            self.mat = AT.create_asset(name, pkg_dir, u.Material, u.MaterialFactoryNew())
        MEL.delete_all_material_expressions(self.mat)
        self.mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
        self.mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
        self.mat.set_editor_property("use_material_attributes", False)
        self.mat.set_editor_property("two_sided", False)
        self._x = -1100
        self._y = -500

    def node(self, cls, **props):
        n = MEL.create_material_expression(self.mat, cls, self._x, self._y)
        self._y += 170
        if self._y > 700:
            self._y = -500
            self._x += 300
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def scalar(self, val: float, name: str | None = None, cpd_index: int | None = None):
        if name:
            n = self.node(u.MaterialExpressionScalarParameter, parameter_name=name, default_value=float(val))
            if cpd_index is not None:
                n.set_editor_property("use_custom_primitive_data", True)
                n.set_editor_property("primitive_data_index", int(cpd_index))
            return n
        return self.node(u.MaterialExpressionConstant, r=float(val))

    def color(self, rgb, name: str | None = None):
        lc = u.LinearColor(float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0)
        if name:
            return self.node(u.MaterialExpressionVectorParameter, parameter_name=name, default_value=lc)
        return self.node(u.MaterialExpressionConstant3Vector, constant=lc)

    def wire(self, src, dst, pin: str, out_ch: str = ""):
        if out_ch == "RGB" and isinstance(src, u.MaterialExpressionVertexColor):
            out_ch = ""
        if MEL.connect_material_expressions(src, out_ch, dst, pin):
            return
        if pin == "Input" and MEL.connect_material_expressions(src, out_ch, dst, ""):
            return
        raise RuntimeError(f"Wire failed in {self.path}: {src}({out_ch}) -> {dst}({pin})")

    def out(self, src, prop, out_ch: str = ""):
        if out_ch == "RGB" and isinstance(src, u.MaterialExpressionVertexColor):
            out_ch = ""
        if not MEL.connect_material_property(src, out_ch, prop):
            raise RuntimeError(f"Output wire failed in {self.path}: {src}({out_ch}) -> {prop}")

    def out_clearcoat(self, **pins):
        self.mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_CLEAR_COAT)
        self.mat.set_editor_property("use_material_attributes", True)
        mma = self.node(u.MaterialExpressionMakeMaterialAttributes)
        alt_names = {
            "BaseColor": ("BaseColor", "Base Color"),
            "Metallic": ("Metallic",),
            "Specular": ("Specular",),
            "Roughness": ("Roughness",),
            "Normal": ("Normal",),
            "EmissiveColor": ("EmissiveColor", "Emissive Color"),
            "ClearCoat": ("ClearCoat", "Clear Coat"),
            "ClearCoatRoughness": ("ClearCoatRoughness", "Clear Coat Roughness"),
        }
        for pin_name, src in pins.items():
            if src is None:
                continue
            src_node, out_ch = (src[0], src[1]) if isinstance(src, tuple) else (src, "")
            if out_ch == "RGB" and isinstance(src_node, u.MaterialExpressionVertexColor):
                out_ch = ""
            ok = False
            for cand in alt_names.get(pin_name, (pin_name,)):
                if MEL.connect_material_expressions(src_node, out_ch, mma, cand):
                    ok = True
                    break
            if not ok:
                raise RuntimeError(f"ClearCoat wire failed in {self.path}: {pin_name}")
        self.out(mma, u.MaterialProperty.MP_MATERIAL_ATTRIBUTES)

    def tex(self, asset, sampler_type, uv=None):
        n = self.node(u.MaterialExpressionTextureSample, texture=asset, sampler_type=sampler_type)
        if uv is not None:
            self.wire(uv, n, "UVs")
        return n

    def tex_obj(self, asset, sampler_type):
        return self.node(u.MaterialExpressionTextureObject, texture=asset, sampler_type=sampler_type)

    def custom(self, desc: str, code: str, inputs: dict, width: int = 3):
        n = self.node(u.MaterialExpressionCustom)
        n.set_editor_property("description", desc)
        n.set_editor_property("code", code)
        otype = {
            1: u.CustomMaterialOutputType.CMOT_FLOAT1,
            2: u.CustomMaterialOutputType.CMOT_FLOAT2,
            3: u.CustomMaterialOutputType.CMOT_FLOAT3,
            4: u.CustomMaterialOutputType.CMOT_FLOAT4,
        }[width]
        n.set_editor_property("output_type", otype)
        arr = []
        for pname in inputs:
            ci = u.CustomInput()
            ci.set_editor_property("input_name", pname)
            arr.append(ci)
        n.set_editor_property("inputs", arr)
        for pname, src in inputs.items():
            if isinstance(src, tuple):
                self.wire(src[0], n, pname, src[1])
            else:
                self.wire(src, n, pname)
        return n

    def local_pos(self):
        wp = self.node(u.MaterialExpressionWorldPosition)
        tr = self.node(
            u.MaterialExpressionTransformPosition,
            transform_source_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
            transform_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL,
        )
        self.wire(wp, tr, "")
        return tr

    def finish(self) -> u.Material:
        MEL.layout_material_expressions(self.mat)
        MEL.recompile_material(self.mat)
        save_asset(self.mat)
        print(f"MAT_STORM_V5_SAVED {self.path}", flush=True)
        return self.mat


def build_storm_steel() -> u.Material:
    """Dedicated hammered blackened cold-steel for Storm Core containment cage & collar (4K scanned T_Metal_Wear_01, ZERO zebra stripes!)."""
    t_n = u.load_asset("/Game/SubstrateMaterials/Textures/03_Metals/T_Metal_Wear_01_N")
    t_r = u.load_asset("/Game/SubstrateMaterials/Textures/03_Metals/T_Metal_Wear_01_R")
    t_d = u.load_asset("/Game/Dungeons/FacilitySurfaceUpgrade20261108/Textures/T_DirtyMetal_MR_4K")
    if not all((t_n, t_r, t_d)):
        raise RuntimeError(f"Missing scanned steel textures in Host: n={t_n} r={t_r} d={t_d}")

    g = MatGraph(MAT_UPG + "/M_StaffV5_StormSteel")
    uv = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
    mul = g.node(u.MaterialExpressionMultiply)
    g.wire(uv, mul, "A")
    g.wire(g.scalar(1.35), mul, "B")
    vc = g.node(u.MaterialExpressionVertexColor)
    nrm = g.tex(t_n, u.MaterialSamplerType.SAMPLERTYPE_NORMAL, mul)
    r_tex = g.tex(t_r, u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, mul)
    dirty = g.tex(t_d, u.MaterialSamplerType.SAMPLERTYPE_MASKS, mul)

    col = g.custom(
        "Hammered blackened cold-steel gunmetal with bright forged chamfer contrast",
        "float pat = saturate(1.0 - Dirty.g);"
        "float3 darkSteel = float3(0.11, 0.125, 0.15);"
        "float3 edgeSteel = float3(0.42, 0.46, 0.54);"
        "float3 c = lerp(darkSteel, edgeSteel, saturate((1.0 - Rgh.r) * 0.65 + VC.b * 0.25));"
        "c *= lerp(0.58, 1.12, saturate(1.0 - pat * 0.55));"
        "return saturate(c);",
        {"Rgh": (r_tex, "RGB"), "Dirty": (dirty, "RGB"), "VC": (vc, "RGB")},
        3,
    )
    rgh = g.custom("Hammered forged cold-steel roughness (0.20-0.42)", "return clamp(lerp(0.20, 0.42, Rgh.r * 0.72 + (1.0 - Dirty.g) * 0.28), 0.18, 0.46);", {"Rgh": (r_tex, "RGB"), "Dirty": (dirty, "RGB")}, 1)
    n_s = g.custom("Authentic hammered cold-steel micro-normal", "return normalize(float3(N.xy * 0.92, max(N.z, 0.15)));", {"N": (nrm, "RGB")}, 3)

    g.out(col, u.MaterialProperty.MP_BASE_COLOR)
    g.out(g.scalar(0.84), u.MaterialProperty.MP_METALLIC)
    g.out(rgh, u.MaterialProperty.MP_ROUGHNESS)
    g.out(g.scalar(0.92), u.MaterialProperty.MP_SPECULAR)
    g.out(n_s, u.MaterialProperty.MP_NORMAL)
    return g.finish()


def build_storm_copper() -> u.Material:
    """Burnished antique copper electromagnetic induction coils, bronze clamps, lugs & discharge electrode pins."""
    t_bc = u.load_asset(f"{TEX_V3}/T_StaffV3_BronzeCalyx_BC")
    t_n = u.load_asset(f"{TEX_V3}/T_StaffV3_BronzeCalyx_N")
    t_orm = u.load_asset(f"{TEX_V3}/T_StaffV3_BronzeCalyx_ORM")
    if not all((t_bc, t_n, t_orm)):
        raise RuntimeError(f"Missing bronze textures in Host: bc={t_bc} n={t_n} orm={t_orm}")

    g = MatGraph(MAT_UPG + "/M_StaffV5_StormCopper")
    uv = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
    mul = g.node(u.MaterialExpressionMultiply)
    g.wire(uv, mul, "A")
    g.wire(g.scalar(2.0), mul, "B")
    vc = g.node(u.MaterialExpressionVertexColor)
    bc = g.tex(t_bc, u.MaterialSamplerType.SAMPLERTYPE_COLOR, mul)
    nrm = g.tex(t_n, u.MaterialSamplerType.SAMPLERTYPE_NORMAL, mul)
    orm = g.tex(t_orm, u.MaterialSamplerType.SAMPLERTYPE_MASKS, mul)
    charge = g.scalar(0.0, "StaffChargeLevel", cpd_index=3)
    fres = g.node(u.MaterialExpressionFresnel, exponent=3.2, base_reflect_fraction=0.06)

    col = g.custom(
        "Rich readable burnished antique copper-bronze coil & electrode pin BaseColor",
        "float bLum = dot(BC, float3(0.299, 0.587, 0.114));"
        "float3 copper = float3(0.74, 0.43, 0.23) * lerp(0.68, 1.24, saturate(pow(max(bLum, 0.001), 0.45)));"
        "copper *= lerp(0.55, 1.15, saturate(ORM.r * lerp(0.60, 1.0, VC.g)));"
        "return saturate(copper);",
        {"BC": (bc, "RGB"), "ORM": (orm, "RGB"), "VC": (vc, "RGB")},
        3,
    )
    rgh = g.custom("Burnished copper coil roughness (0.16-0.32)", "return clamp(ORM.g * 0.52 + 0.04, 0.16, 0.32);", {"ORM": (orm, "RGB")}, 1)
    n_c = g.custom("Fine coiled copper micro-normal", "return normalize(float3(N.xy * 1.12, max(N.z, 0.1)));", {"N": (nrm, "RGB")}, 3)
    em = g.custom(
        "Subtle static-charge blue glint on copper coils & electrode tips during spell cast",
        "float tipRim = pow(saturate(Fres), 2.8) * (0.04 + Charge * 0.65) * (0.4 + 0.6 * VC.b);"
        "return float3(0.55, 0.80, 1.25) * tipRim;",
        {"Fres": fres, "Charge": charge, "VC": (vc, "RGB")},
        3,
    )
    g.out_clearcoat(
        BaseColor=col,
        Metallic=g.scalar(0.84),
        Roughness=rgh,
        Specular=g.scalar(0.95),
        ClearCoat=g.scalar(0.45),
        ClearCoatRoughness=g.scalar(0.14),
        Normal=n_c,
        EmissiveColor=em,
    )
    return g.finish()


def build_storm_nebula_core() -> u.Material:
    """Recessed swirling indigo-violet thundercloud mist + blazing pale blue-white ball-lightning singularity center!"""
    t_smoke = u.load_asset(VFX_SMOKE)
    t_noise = u.load_asset(VFX_NOISE)
    if not t_smoke or not t_noise:
        raise RuntimeError(f"Missing VFX textures in Host: smoke={t_smoke} noise={t_noise}")

    g = MatGraph(MAT_UPG + "/M_StaffV5_StormNebula")
    g.mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    g.mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)

    uv = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
    t_node = g.node(u.MaterialExpressionTime)
    # Exponent=1.0 so (1.0 - Fres) == exact dot(N, V) for true pinpoint ball-lightning singularity + wide dark thundercloud volume!
    fres = g.node(u.MaterialExpressionFresnel, exponent=1.0, base_reflect_fraction=0.0)
    amount = g.scalar(0.0, "StaffLightAmount")
    charge = g.scalar(0.0, "StaffChargeLevel", cpd_index=3)
    exp_inv = g.node(u.MaterialExpressionEyeAdaptationInverse, desc="StaffLightExposureV32")
    smoke_o = g.tex_obj(t_smoke, u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)
    noise_o = g.tex_obj(t_noise, u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)

    em = g.custom(
        "Deep turbulent indigo-violet thundercloud billows surrounding a tight pinpoint blazing ball-lightning star heart!",
        "float2 uv1 = UV * float2(3.6, 2.4) + float2(T * 0.09, -T * 0.05);"
        "float2 uv2 = UV * float2(6.2, 4.2) + float2(-T * 0.16, T * 0.08);"
        "float s1 = Texture2DSample(SmokeTex, SmokeTexSampler, uv1).r;"
        "float s2 = Texture2DSample(SmokeTex, SmokeTexSampler, uv2).r;"
        "float n1 = Texture2DSample(NoiseTex, NoiseTexSampler, UV * 5.2 + float2(T * 0.25, T * 0.13)).r;"
        "float cloudRaw = saturate(s1 * 0.62 + s2 * 0.52);"
        "float billows = pow(smoothstep(0.24, 0.90, cloudRaw), 2.1);"
        "float ndotv = saturate(1.0 - Fres);"
        "float rimFade = smoothstep(0.12, 0.78, ndotv);"
        # Tight pinpoint ball-lightning heart (pow 34 -> ~20% diameter star!) + dramatic rolling thundercloud tendrils around it!
        "float pinpoint = pow(ndotv, 34.0) * (1.65 + 0.55 * sin(T * 13.0));"
        "float corona   = pow(ndotv, 11.0) * (0.28 + 0.82 * billows) * (0.85 + 0.25 * sin(T * 7.5 + n1 * 4.0));"
        "float veins    = pow(smoothstep(0.42, 0.92, cloudRaw * n1 * 1.55), 1.6) * rimFade;"
        "float3 deepAbyss  = float3(0.004, 0.007, 0.022);"
        "float3 darkCloud  = float3(0.045, 0.105, 0.30) * billows * rimFade * 1.35;"
        "float3 elecBillow = float3(0.18, 0.44, 0.98) * (veins * 0.65 + corona * 1.35);"
        "float3 whiteStar  = float3(1.25, 1.40, 1.90) * pinpoint * 2.40;"
        "float3 base = deepAbyss + darkCloud + elecBillow + whiteStar;"
        "float boost = 1.0 + Charge * 1.15;"
        "float lamp = Amount * ExpInv * (0.22 + 0.78 * pow(ndotv, 3.0) * (0.45 + 0.55 * billows));"
        "return base * boost + float3(0.68, 0.84, 1.15) * lamp;",
        {
            "UV": uv,
            "T": t_node,
            "Fres": fres,
            "Amount": amount,
            "ExpInv": exp_inv,
            "Charge": charge,
            "SmokeTex": smoke_o,
            "NoiseTex": noise_o,
        },
        3,
    )
    g.out(em, u.MaterialProperty.MP_EMISSIVE_COLOR)
    return g.finish()


def build_storm_crystal_shell_v5() -> u.Material:
    """Diamond-cut smoky obsidian-indigo crystal shell — razor mirror gem facets, crystal-clear center window into storm nebula!"""
    t_mask = u.load_asset(f"{UPG}/Textures/T_StaffUpg_Crystal_Mask")
    t_nrm = u.load_asset(f"{UPG}/Textures/T_StaffUpg_Crystal_Normal")
    if not t_mask or not t_nrm:
        raise RuntimeError(f"Missing crystal textures in Host: mask={t_mask} nrm={t_nrm}")

    g = MatGraph(f"{BASE}/ElementHeadsV38/Materials/M_StaffCraft_Storm_V38")
    g.mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    g.mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    g.mat.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    g.mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)
    g.mat.set_editor_property("screen_space_reflections", True)
    g.mat.set_editor_property("forward_blends_sky_light_cubemaps", True)
    g.mat.set_editor_property("allow_front_layer_translucency", True)
    g.mat.set_editor_property("refraction_method", u.RefractionMode.RM_PIXEL_NORMAL_OFFSET)

    uv = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
    vc = g.node(u.MaterialExpressionVertexColor)
    refl = g.node(u.MaterialExpressionReflectionVectorWS)
    mask = g.tex(t_mask, u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv)
    nrm = g.tex(t_nrm, u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv)
    fres = g.node(u.MaterialExpressionFresnel, exponent=3.4, base_reflect_fraction=0.08)
    amount = g.scalar(0.0, "StaffLightAmount")
    charge = g.scalar(0.0, "StaffChargeLevel", cpd_index=3)
    exp_inv = g.node(u.MaterialExpressionEyeAdaptationInverse, desc="StaffLightExposureV32")

    col = g.custom(
        "Smoky dark diamond-faceted obsidian-indigo rock crystal with crisp silver-white cut bevel edges",
        "float bev = saturate(VC.g);"
        "float3 glassTint = float3(0.08, 0.11, 0.22);"
        "float3 rimSilver = float3(0.86, 0.92, 1.00);"
        "float3 c = lerp(glassTint, rimSilver, saturate(pow(saturate(Fres), 1.30) * 0.82 + bev * 0.65));"
        "return saturate(c);",
        {"VC": (vc, "RGB"), "Fres": fres},
        3,
    )
    op = g.custom(
        "Crystal-clear diamond faces (0.24-0.34) showing dark storm clouds inside, snapping to razor mirror bevels & rim (0.95)!",
        "float bev = saturate(VC.g);"
        "float baseOp = 0.24 + 0.09 * Mask.r + bev * 0.40;"
        "return clamp(baseOp + pow(saturate(Fres), 1.40) * 0.72, 0.22, 0.95);",
        {"Mask": (mask, "RGB"), "VC": (vc, "RGB"), "Fres": fres},
        1,
    )
    rgh = g.custom("Diamond-mirror crystal glass roughness (0.015-0.048)", "return clamp(lerp(0.016, 0.046, Mask.r * 0.55), 0.015, 0.05);", {"Mask": (mask, "RGB")}, 1)
    n_s = g.custom("Ultra-clean faceted crystal surface with micro cleavage glint", "return normalize(float3(N.xy * 0.18, max(N.z, 0.50)));", {"N": (nrm, "RGB")}, 3)
    em = g.custom(
        "Sharp ReflectionVectorWS diamond mirror facet glints + bevel gleam + G-key lamp + cast surge",
        "float bev = saturate(VC.g);"
        "float3 rn = normalize(Refl);"
        "float sp = pow(saturate(dot(rn, normalize(float3(0.55, 0.42, 0.72)))), 46.0) * 1.25"
        "         + pow(saturate(dot(rn, normalize(float3(-0.65, -0.30, 0.68)))), 30.0) * 0.68"
        "         + pow(saturate(dot(rn, normalize(float3(0.08, -0.62, 0.78)))), 36.0) * 0.55;"
        "float edgeGleam = pow(saturate(Fres), 2.4) * 0.26 + bev * 0.22;"
        "float lamp = Amount * ExpInv * (0.22 + 0.48 * Fres + 0.25 * bev);"
        "float surge = Charge * (0.25 + 0.55 * Fres + 0.35 * bev);"
        "return float3(0.76, 0.88, 1.05) * (sp + edgeGleam + surge) + float3(0.84, 0.92, 1.05) * lamp;",
        {"Refl": refl, "VC": (vc, "RGB"), "Fres": fres, "Amount": amount, "ExpInv": exp_inv, "Charge": charge},
        3,
    )
    refr = g.custom("Diamond-cut crystal refraction (IOR 1.56 feel)", "return lerp(1.06, 1.24, saturate(Fres));", {"Fres": fres}, 1)

    g.out(col, u.MaterialProperty.MP_BASE_COLOR)
    g.out(op, u.MaterialProperty.MP_OPACITY)
    g.out(g.scalar(0.0), u.MaterialProperty.MP_METALLIC)
    g.out(rgh, u.MaterialProperty.MP_ROUGHNESS)
    g.out(g.scalar(1.0), u.MaterialProperty.MP_SPECULAR)
    g.out(n_s, u.MaterialProperty.MP_NORMAL)
    g.out(em, u.MaterialProperty.MP_EMISSIVE_COLOR)
    g.out(refr, u.MaterialProperty.MP_REFRACTION)
    return g.finish()


def build_storm_inner_arcs_v5() -> u.Material:
    """Endpoint-locked 12 Hz high-voltage cold blue-white lightning bolts striking all 6 bronze electrode pins!"""
    g = MatGraph(f"{BASE}/ElementHeadsV38/Materials/M_StaffCraft_StormInner_V38")
    g.mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    g.mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    g.mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)
    g.mat.set_editor_property("two_sided", True)

    uv = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
    t_node = g.node(u.MaterialExpressionTime)
    vc = g.node(u.MaterialExpressionVertexColor)
    amt = g.scalar(0.0, "StaffLightAmount")
    chg = g.scalar(0.0, "StaffChargeLevel", cpd_index=3)
    exp_inv = g.node(u.MaterialExpressionEyeAdaptationInverse, desc="StaffLightExposureV32")

    # Endpoint-locked displacement: sin(t * PI) == 0 at BOTH t=0 (core) and t=1 (electrode pin tip!)
    disp = g.custom(
        "Endpoint-locked 12Hz high-voltage electrode lightning WPO",
        "float branch = floor((1.0 - UV.y) * 16.0 + 0.5);"
        "float t = saturate(UV.x);"
        "float stepIndex = floor(t * 10.0 + 0.5);"
        "float freq = 12.0 + Chg * 8.0;"
        "float clock = Clock * freq + branch * 0.193;"
        "float tick = floor(clock);"
        "float mixTime = smoothstep(0.78, 1.0, frac(clock));"
        "float3 n0 = frac(sin(float3(17.13, 53.27, 91.91) * (tick + branch * 8.31 + stepIndex * 3.77 + 1.0)) * 43758.5453) * 2.0 - 1.0;"
        "float3 n1 = frac(sin(float3(17.13, 53.27, 91.91) * (tick + branch * 8.31 + stepIndex * 3.77 + 2.0)) * 43758.5453) * 2.0 - 1.0;"
        "float3 jitter = lerp(n0, n1, mixTime);"
        "float env = pow(sin(t * 3.14159265), 1.15);"
        "return jitter * env * (0.42 + Chg * 0.22);",
        {"UV": uv, "Clock": t_node, "Chg": chg},
        3,
    )
    w_disp = g.node(
        u.MaterialExpressionTransform,
        transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
        transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD,
    )
    g.wire(disp, w_disp, "Input")
    g.out(w_disp, u.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    em = g.custom(
        "Realistic cold electric blue-white lightning arcs (hot white core + icy cobalt sheath)",
        "float branch = floor((1.0 - UV.y) * 16.0 + 0.5);"
        "float clock = Clock * (7.2 + branch * 0.23 + Chg * 5.0) + branch * 0.317;"
        "float ev = floor(clock);"
        "float ph = frac(clock);"
        "float gate = step(0.18 - Chg * 0.14, frac(sin((ev + branch * 19.31) * 37.71) * 43123.12));"
        "float flash = exp(-ph * 7.5) + 0.55 * exp(-pow((ph - 0.42) / 0.08, 2.0));"
        "float run = pow(saturate(1.0 - abs(frac(UV.x * 1.5 - Clock * (3.2 + Chg * 2.5) + branch * 0.21) - 0.5) * 2.0), 6.0);"
        "float3 cobaltHalo = float3(0.24, 0.58, 1.38);"
        "float3 whiteCore  = float3(1.10, 1.24, 1.55);"
        "float pwr = (0.32 + gate * flash * 1.55 + run * 0.55) * lerp(0.55, 4.8, Core);"
        "float3 c = lerp(cobaltHalo, whiteCore, Core) * pwr;"
        "return c * ExpInv * (0.45 + Amt * 0.25 + Chg * 1.25);",
        {"UV": uv, "Clock": t_node, "Core": (vc, "R"), "ExpInv": exp_inv, "Amt": amt, "Chg": chg},
        3,
    )
    g.out(em, u.MaterialProperty.MP_EMISSIVE_COLOR)
    g.out(g.scalar(1.0), u.MaterialProperty.MP_OPACITY)
    return g.finish()


def import_storm_mesh(mat_map: dict[str, u.MaterialInterface]):
    if not FBX_SRC.is_file():
        raise FileNotFoundError(f"Missing Storm V5 FBX: {FBX_SRC}")
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    u.SystemLibrary.execute_console_command(world, "Interchange.FeatureFlags.Import.FBX 0")
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)

    name = "SM_Staff_head_crystal_storm_core"
    pkg = f"{MESH_DST}/{name}"
    if EAL.does_asset_exist(pkg):
        EAL.delete_asset(pkg)

    ui = u.FbxImportUI()
    ui.set_editor_property("import_mesh", True)
    ui.set_editor_property("import_as_skeletal", False)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_textures", False)
    ui.set_editor_property("automated_import_should_detect_type", False)
    ui.set_editor_property("mesh_type_to_import", u.FBXImportType.FBXIT_STATIC_MESH)
    smd = ui.static_mesh_import_data
    smd.set_editor_property("combine_meshes", True)
    smd.set_editor_property("auto_generate_collision", False)
    smd.set_editor_property("generate_lightmap_u_vs", False)
    smd.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    smd.set_editor_property("vertex_color_import_option", u.VertexColorImportOption.REPLACE)
    smd.set_editor_property("build_nanite", False)

    task = u.AssetImportTask()
    task.set_editor_property("filename", str(FBX_SRC))
    task.set_editor_property("destination_path", MESH_DST)
    task.set_editor_property("destination_name", name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", False)
    task.set_editor_property("options", ui)
    AT.import_asset_tasks([task])

    mesh = u.load_asset(pkg)
    if not mesh:
        raise RuntimeError(f"Failed importing {pkg}")

    slots = list(mesh.get_editor_property("static_materials"))
    for idx, sm in enumerate(slots):
        sname = str(sm.material_slot_name)
        base_key = sname.split(".")[0]
        mat = mat_map.get(sname) or mat_map.get(base_key)
        if mat is None:
            raise RuntimeError(f"Unmapped slot '{sname}' on {name}; known={sorted(mat_map.keys())}")
        sm.material_interface = mat
        slots[idx] = sm
    mesh.set_editor_property("static_materials", slots)

    # Disable Nanite (translucent + additive lightning WPO) and build 4 LODs
    ns = mesh.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", False)
    mesh.set_editor_property("nanite_settings", ns)

    opts = u.StaticMeshReductionOptions()
    opts.auto_compute_lod_screen_size = False
    settings = []
    for pct, ss in ((1.0, 1.0), (0.45, 0.36), (0.18, 0.14), (0.07, 0.04)):
        s = u.StaticMeshReductionSettings()
        s.percent_triangles = pct
        s.screen_size = ss
        settings.append(s)
    opts.reduction_settings = settings
    sm_sub.set_lods(mesh, opts)

    b = mesh.get_bounding_box()
    if abs(b.max.z) > 120.0 or b.max.z < 75.0:
        raise RuntimeError(f"Unexpected Storm V5 Z bounds: [{b.min.z:.2f}, {b.max.z:.2f}]")

    save_asset(mesh)
    lods = [int(mesh.get_num_triangles(i)) for i in range(mesh.get_num_lods())]
    print(f"STORM_V5_MESH_SAVED {name} lods={lods} Z=[{b.min.z:.2f},{b.max.z:.2f}]", flush=True)
    return {"name": name, "pkg": pkg, "lods": lods, "z_range": [round(float(b.min.z), 2), round(float(b.max.z), 2)]}


def main():
    print("=== Apprentice Staff Storm Core V5 (Option A) UE 5.8 Isolated-Host Import START ===", flush=True)
    m_steel = build_storm_steel()
    m_copper = build_storm_copper()
    m_nebula = build_storm_nebula_core()
    m_shell = build_storm_crystal_shell_v5()
    m_arcs = build_storm_inner_arcs_v5()

    mat_map = {
        "M_StaffV5_StormSteel": m_steel,
        "M_StaffV5_StormCopper": m_copper,
        "M_StaffCraft_Storm_V38": m_shell,
        "M_StaffV5_StormNebula": m_nebula,
        "M_StaffCraft_StormInner_V38": m_arcs,
    }
    mesh_rec = import_storm_mesh(mat_map)

    receipt = {
        "batch": "ApprenticeStaffStormCoreV5_OptionA_20261206",
        "saved_uassets": sorted(set(SAVED)),
        "saved_count": len(set(SAVED)),
        "mesh": mesh_rec,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"STORM_V5_UE_HOST_DONE saved={len(set(SAVED))}", flush=True)


if __name__ == "__main__":
    main()
