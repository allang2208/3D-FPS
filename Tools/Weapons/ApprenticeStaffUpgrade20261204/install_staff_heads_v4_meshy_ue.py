"""UE 5.8 Isolated-Host Import & Material Wiring for V4 Meshy 7.1 Staff Heads.

Imports:
  - 3x 4096x4096 Meshy PBR maps (T_StaffV4_Meshy_{BC,N,ORM}) into .../Upgrade20261204/TexturesV4/
  - Updates 5 canonical head materials + creates M_StaffV4_MeshyRock (all preserving StaffLightAmount + EyeAdaptationInverse!)
  - Re-imports 4 watertight 4-LOD FBXs (SM_Staff_head_crystal_{false,frozen_crystal,jade_spirit_crystal}, SM_Staff_Base)
    with Interchange FBX disabled + VertexColorImportOption.REPLACE so CraftMask is 100% preserved.
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaffHeadRedesign20261206\ExportV4")
TEX_SRC = SRC_ROOT / "Textures"
MESH_SRC = SRC_ROOT / "Meshes"
RECEIPT_PATH = Path(r"F:\FPSGAMEData\ArtProduction\ApprenticeStaff\HeadRedesign20261206\host_import_v4_receipt.json")

BASE = "/Game/Weapons/ApprenticeStaff20260927"
UPG = BASE + "/Upgrade20261204"
TEX_DST = UPG + "/TexturesV4"
TEX_V3 = UPG + "/TexturesV3"
MAT_UPG = UPG + "/Materials"
MESH_DST = BASE + "/Meshes"

QUARTZ_WORLD = BASE + "/QuartzAimV22/Materials/M_Staff_QuartzDenseV22"
QUARTZ_PREVIEW = "/Game/UI/GunsmithWorkbench/M_StaffQuartzPreviewV23"
ICE_MAT = BASE + "/ElementHeadsV38/Materials/M_StaffCraft_Ice_V38"
JADE_MAT = BASE + "/ElementHeadsV37/Materials/M_StaffCraft_Jade_V37"

EAL = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
SAVED: list[str] = []


def save_asset(obj) -> str:
    pkg = obj.get_outer().get_name()
    if not EAL.save_loaded_asset(obj, False):
        raise RuntimeError(f"Failed saving {pkg}")
    SAVED.append(pkg)
    return pkg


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
        self._x = -900
        self._y = -400

    def node(self, cls, **props):
        n = MEL.create_material_expression(self.mat, cls, self._x, self._y)
        self._y += 180
        if self._y > 600:
            self._y = -400
            self._x += 280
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
        if not MEL.connect_material_expressions(src, out_ch, dst, pin):
            raise RuntimeError(f"Wire failed in {self.path}: {src}({out_ch}) -> {dst}({pin})")

    def out(self, src, prop, out_ch: str = ""):
        if out_ch == "RGB" and isinstance(src, u.MaterialExpressionVertexColor):
            out_ch = ""
        if not MEL.connect_material_property(src, out_ch, prop):
            raise RuntimeError(f"Output wire failed in {self.path}: {src}({out_ch}) -> {prop}")

    def out_clearcoat(self, **pins):
        """Wire ClearCoat material via MaterialExpressionMakeMaterialAttributes -> MP_MATERIAL_ATTRIBUTES (UE 5.8 hides MP_CustomData0/1 from Python)."""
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
                raise RuntimeError(f"ClearCoat wire failed in {self.path}: {src_node}({out_ch}) -> MakeMaterialAttributes.{pin_name}")
        self.out(mma, u.MaterialProperty.MP_MATERIAL_ATTRIBUTES)

    def tex(self, asset, sampler_type, uv=None):
        n = self.node(u.MaterialExpressionTextureSample, texture=asset, sampler_type=sampler_type)
        if uv is not None:
            self.wire(uv, n, "UVs")
        return n

    def custom(self, desc: str, code: str, inputs: dict, width: int = 3):
        n = self.node(u.MaterialExpressionCustom)
        n.set_editor_property("description", desc)
        n.set_editor_property("code", code)
        otype = {1: u.CustomMaterialOutputType.CMOT_FLOAT1, 2: u.CustomMaterialOutputType.CMOT_FLOAT2, 3: u.CustomMaterialOutputType.CMOT_FLOAT3}[width]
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
        print(f"MAT_V4_SAVED {self.path}", flush=True)
        return self.mat


def import_v4_textures() -> dict[str, u.Texture2D]:
    specs = [
        ("T_StaffV4_Meshy_BC", True, u.TextureCompressionSettings.TC_DEFAULT),
        ("T_StaffV4_Meshy_N", False, u.TextureCompressionSettings.TC_NORMALMAP),
        ("T_StaffV4_Meshy_ORM", False, u.TextureCompressionSettings.TC_MASKS),
    ]
    out = {}
    for name, is_srgb, comp in specs:
        src = TEX_SRC / f"{name}.png"
        if not src.is_file():
            raise FileNotFoundError(f"Missing V4 texture: {src}")
        t = u.AssetImportTask()
        t.set_editor_property("filename", str(src))
        t.set_editor_property("destination_path", TEX_DST)
        t.set_editor_property("destination_name", name)
        t.set_editor_property("automated", True)
        t.set_editor_property("replace_existing", True)
        t.set_editor_property("save", False)
        AT.import_asset_tasks([t])
        tex = u.load_asset(f"{TEX_DST}/{name}")
        if not tex:
            raise RuntimeError(f"Failed loading imported texture {TEX_DST}/{name}")
        tex.set_editor_property("srgb", is_srgb)
        tex.set_editor_property("compression_settings", comp)
        tex.set_editor_property("virtual_texture_streaming", False)
        tex.set_editor_property("max_texture_size", 4096)
        save_asset(tex)
        out[name] = tex
        print(f"TEX_V4_IMPORTED {name}", flush=True)
    return out


def build_meshy_rock(texs: dict) -> u.Material:
    """Opaque craggy Meshy 4K granite rock matrix on White Quartz head."""
    g = MatGraph(MAT_UPG + "/M_StaffV4_MeshyRock")
    uv = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
    vc = g.node(u.MaterialExpressionVertexColor)
    bc = g.tex(texs["T_StaffV4_Meshy_BC"], u.MaterialSamplerType.SAMPLERTYPE_COLOR, uv)
    nrm = g.tex(texs["T_StaffV4_Meshy_N"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv)
    orm = g.tex(texs["T_StaffV4_Meshy_ORM"], u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv)

    col = g.custom(
        "Meshy 4K dark craggy granite rock matrix calibrated for UE5 ACES",
        "float3 c = pow(max(BC, 0.0001), 0.86) * float3(1.18, 1.16, 1.12);"
        "c *= lerp(0.62, 1.0, saturate(ORM.r * lerp(0.55, 1.0, VC.g)));"
        "return saturate(c);",
        {"BC": (bc, "RGB"), "ORM": (orm, "RGB"), "VC": (vc, "RGB")},
        3,
    )
    rgh = g.custom("Rough natural granite stone (0.62-0.94)", "return clamp(ORM.g * 1.38 + 0.08, 0.62, 0.94);", {"ORM": (orm, "RGB")}, 1)
    ns = g.custom("Crisp chipped rock normal", "return normalize(float3(N.xy * 1.25, max(N.z, 0.1)));", {"N": (nrm, "RGB")}, 3)

    g.out(col, u.MaterialProperty.MP_BASE_COLOR)
    g.out(g.scalar(0.0), u.MaterialProperty.MP_METALLIC)
    g.out(rgh, u.MaterialProperty.MP_ROUGHNESS)
    g.out(g.scalar(0.45), u.MaterialProperty.MP_SPECULAR)
    g.out(ns, u.MaterialProperty.MP_NORMAL)
    return g.finish()


def build_quartz_core_v42(t_veil, t_striation_n) -> u.Material:
    """Deep faceted internal crystalline cleavage heart (MSM_CLEAR_COAT — crisp refractive internal glints, ZERO opaque chalk pill!)."""
    g = MatGraph(MAT_UPG + "/M_StaffUpg_QuartzCore")
    uv = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
    lp = g.local_pos()
    refl = g.node(u.MaterialExpressionReflectionVectorWS)
    veil = g.tex(t_veil, u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv)
    nrm = g.tex(t_striation_n, u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv)
    fres = g.node(u.MaterialExpressionFresnel, exponent=2.8, base_reflect_fraction=0.08)
    amount = g.scalar(0.0, "StaffLightAmount")
    charge = g.scalar(0.0, "StaffChargeLevel", cpd_index=3)
    exp_inv = g.node(u.MaterialExpressionEyeAdaptationInverse, desc="StaffLightExposureV32")

    col = g.custom(
        "Luminous frosty-silver crystalline quartz root heart (never dark grey on bright sky, subtle facet depth)",
        "float rootT = 1.0 - smoothstep(70.5, 76.5, LP.z);"
        "float3 deepCore = float3(0.54, 0.60, 0.68);"
        "float3 brightCleav = float3(0.90, 0.94, 1.00);"
        "float3 c = lerp(deepCore, brightCleav, saturate(Veil.r * 0.45 + Veil.b * 0.42 + pow(saturate(Fres), 1.5) * 0.55));"
        "c = lerp(c, float3(0.32, 0.30, 0.28), saturate(rootT * 0.35));"
        "return saturate(c);",
        {"LP": lp, "Veil": (veil, "RGB"), "Fres": fres},
        3,
    )
    rgh = g.custom("Sharp internal crystal cleavage roughness", "return lerp(0.035, 0.12, Veil.r);", {"Veil": (veil, "RGB")}, 1)
    n_s = g.custom("Internal facet cleavage striation normal", "return normalize(float3(N.xy * 0.85, max(N.z, 0.1)));", {"N": (nrm, "RGB")}, 3)
    em = g.custom(
        "Crisp view-dependent internal crystal plane reflection sparkle + G-key warm lamp + cast surge",
        "float3 rn = normalize(Refl);"
        "float sp1 = pow(saturate(dot(rn, normalize(float3(0.55, 0.45, 0.70)))), 24.0);"
        "float sp2 = pow(saturate(dot(rn, normalize(float3(-0.62, -0.35, 0.70)))), 18.0);"
        "float spark = (0.04 + 0.14 * Veil.b) * (0.35 + 0.65 * pow(saturate(Fres), 2.0)) + (sp1 * 0.55 + sp2 * 0.32) * (0.5 + 0.5 * Veil.b);"
        "float lamp = Amount * ExpInv * 0.62 * (0.65 + 0.35 * Veil.r);"
        "float surge = Charge * (0.65 + 0.40 * Veil.g);"
        "return float3(0.86, 0.94, 1.00) * (spark + surge) + float3(1.0, 0.94, 0.84) * lamp;",
        {"Refl": refl, "Amount": amount, "ExpInv": exp_inv, "Charge": charge, "Veil": (veil, "RGB"), "Fres": fres},
        3,
    )
    g.out_clearcoat(
        BaseColor=col,
        Metallic=g.scalar(0.0),
        Roughness=rgh,
        Specular=g.scalar(1.0),
        ClearCoat=g.scalar(1.0),
        ClearCoatRoughness=g.scalar(0.025),
        Normal=n_s,
        EmissiveColor=em,
    )
    return g.finish()


def build_quartz_shell_v4(path: str, texs: dict, t_veil, t_striation_n, preview: bool = False) -> u.Material:
    """Crystal-clear glossy hard-surface rock quartz shell (diamond-sharp facet mirror glints, pure clear tip, strong optical refraction!)."""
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
    vc = g.node(u.MaterialExpressionVertexColor)
    lp = g.local_pos()
    refl = g.node(u.MaterialExpressionReflectionVectorWS)
    bc = g.tex(texs["T_StaffV4_Meshy_BC"], u.MaterialSamplerType.SAMPLERTYPE_COLOR, uv)
    n_meshy = g.tex(texs["T_StaffV4_Meshy_N"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv)
    orm = g.tex(texs["T_StaffV4_Meshy_ORM"], u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv)
    veil = g.tex(t_veil, u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv)
    n_str = g.tex(t_striation_n, u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv)
    fres = g.node(u.MaterialExpressionFresnel, exponent=3.8, base_reflect_fraction=0.08)
    amount = g.scalar(0.0, "StaffLightAmount")
    charge = g.scalar(0.0, "StaffChargeLevel", cpd_index=3)
    exp_inv = g.node(u.MaterialExpressionEyeAdaptationInverse, desc="StaffLightExposureV32")

    col = g.custom(
        "Crystal-clear diamond rock quartz (crisp cool refractive glass facets + bright silver-white mirror Fresnel bevel edges)",
        "float rootT = 1.0 - smoothstep(70.5, 76.5, LP.z);"
        "float mMask = saturate(VC.r);"
        "float3 spireQ = lerp(float3(0.62, 0.70, 0.80), pow(max(BC, 0.0001), 0.90) * float3(0.88, 0.94, 1.02), 0.38);"
        "float3 druzyQ = lerp(float3(0.56, 0.65, 0.77), float3(0.92, 0.96, 1.00), saturate(Veil.r * 0.42));"
        "float3 baseQ = lerp(druzyQ, spireQ, mMask);"
        "float3 c = lerp(baseQ, float3(0.98, 0.99, 1.00), saturate(pow(Fres, 1.30) * 0.82 + Veil.b * 0.22));"
        "c = lerp(c, float3(0.32, 0.31, 0.29), rootT * 0.25);"
        "return saturate(c);",
        {"BC": (bc, "RGB"), "VC": (vc, "RGB"), "LP": lp, "Veil": (veil, "RGB"), "Fres": fres},
        3,
    )
    op = g.custom(
        "Crystal-clear transparent quartz faces (0.24-0.36) snapping cleanly to razor-sharp mirror Fresnel bevels (0.96)!",
        f"float rootT = 1.0 - smoothstep(70.5, 76.2, LP.z);"
        f"float baseOp = {'0.32' if preview else '0.24'} + 0.22 * rootT + 0.10 * Veil.r;"
        f"return clamp(baseOp + pow(saturate(Fres), 1.40) * 0.74, 0.22, 0.96);",
        {"LP": lp, "Veil": (veil, "RGB"), "Fres": fres},
        1,
    )
    rgh = g.custom(
        "Mirror-polished hard-surface rock crystal glass faces (0.015-0.055)",
        "float mMask = saturate(VC.r);"
        "return clamp(lerp(0.018, 0.052, Veil.r * 0.45 + ORM.g * 0.12 * mMask), 0.015, 0.06);",
        {"ORM": (orm, "RGB"), "VC": (vc, "RGB"), "Veil": (veil, "RGB")},
        1,
    )
    n_q = g.custom(
        "Crisp faceted crystal normal + delicate horizontal mineral growth striations",
        "float mMask = saturate(VC.r);"
        "float2 xy = NM.xy * (0.42 * mMask) + NS.xy * lerp(0.34, 0.24, mMask);"
        "return normalize(float3(xy, max(lerp(NS.z, NM.z, mMask), 0.35)));",
        {"NM": (n_meshy, "RGB"), "NS": (n_str, "RGB"), "VC": (vc, "RGB")},
        3,
    )
    em = g.custom(
        "Hard-surface diamond-facet specular mirror reflections (ReflectionVectorWS) + grazing prism brilliance + G-key warm lamp + cast surge",
        "float rootT = 1.0 - smoothstep(70.5, 76.2, LP.z);"
        "float3 rn = normalize(Refl);"
        "float specKey = pow(saturate(dot(rn, normalize(float3(0.55, 0.42, 0.72)))), 42.0) * 1.15;"
        "float specRim = pow(saturate(dot(rn, normalize(float3(-0.68, -0.30, 0.66)))), 28.0) * 0.65;"
        "float specTop = pow(saturate(dot(rn, normalize(float3(0.05, -0.60, 0.80)))), 36.0) * 0.55;"
        "float hardGlint = (specKey + specRim + specTop) * (1.0 - 0.35 * rootT);"
        "float edgePrism = pow(saturate(Fres), 2.5) * (0.28 + 0.32 * Veil.b) * (1.0 - 0.25 * rootT);"
        "float lamp = Amount * ExpInv * 0.52 * (1.0 - 0.18 * rootT) * (0.55 + 0.45 * Veil.r + 0.35 * Fres);"
        "float surge = Charge * (0.52 + 0.55 * Veil.g + 0.40 * Fres);"
        "return float3(0.88, 0.95, 1.00) * (hardGlint + edgePrism + surge) + float3(1.0, 0.94, 0.82) * lamp;",
        {"LP": lp, "Refl": refl, "Veil": (veil, "RGB"), "Fres": fres, "Amount": amount, "ExpInv": exp_inv, "Charge": charge},
        3,
    )
    g.out(col, u.MaterialProperty.MP_BASE_COLOR)
    g.out(op, u.MaterialProperty.MP_OPACITY)
    g.out(g.scalar(0.0), u.MaterialProperty.MP_METALLIC)
    g.out(rgh, u.MaterialProperty.MP_ROUGHNESS)
    g.out(g.scalar(1.0), u.MaterialProperty.MP_SPECULAR)
    g.out(n_q, u.MaterialProperty.MP_NORMAL)
    g.out(em, u.MaterialProperty.MP_EMISSIVE_COLOR)
    if not preview:
        refr = g.custom("Strong rock-crystal optical refraction (IOR 1.54)", "return lerp(1.06, 1.24, saturate(Fres));", {"Fres": fres}, 1)
        g.out(refr, u.MaterialProperty.MP_REFRACTION)
    return g.finish()


def build_glacier_ice_v4(texs: dict) -> u.Material:
    """Hard-surface glossy crystal-clear glacial ice monolith (MSM_CLEAR_COAT dual-lobe mirror reflection + razor-sharp facet glints!)."""
    g = MatGraph(ICE_MAT)
    uv = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
    vc = g.node(u.MaterialExpressionVertexColor)
    lp = g.local_pos()
    refl = g.node(u.MaterialExpressionReflectionVectorWS)
    bc = g.tex(texs["T_StaffV4_Meshy_BC"], u.MaterialSamplerType.SAMPLERTYPE_COLOR, uv)
    nrm = g.tex(texs["T_StaffV4_Meshy_N"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv)
    orm = g.tex(texs["T_StaffV4_Meshy_ORM"], u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv)
    fres = g.node(u.MaterialExpressionFresnel, exponent=3.4, base_reflect_fraction=0.08)
    t_node = g.node(u.MaterialExpressionTime)
    amount = g.scalar(0.0, "StaffLightAmount")
    charge = g.scalar(0.0, "StaffChargeLevel", cpd_index=3)
    exp_inv = g.node(u.MaterialExpressionEyeAdaptationInverse, desc="StaffLightExposureV32")

    col = g.custom(
        "Crystal-clear deep glacial ice interior with sparkling frosted fracture veins & bright mirror Fresnel prism edges",
        "float lum = dot(BC, float3(0.299, 0.587, 0.114));"
        "float3 desat = lerp(float3(lum * 0.92, lum * 1.00, lum * 1.12), BC, 0.62);"
        "float frostVein = smoothstep(0.14, 0.44, lum);"
        "float3 deepIce = desat * lerp(0.46, 1.02, VC.g);"
        "float3 crystalEdge = float3(0.78, 0.90, 0.98);"
        "float3 c = lerp(deepIce, crystalEdge, frostVein * 0.66 + pow(saturate(Fres), 1.40) * 0.58);"
        "return saturate(c);",
        {"BC": (bc, "RGB"), "VC": (vc, "RGB"), "Fres": fres},
        3,
    )
    rgh = g.custom(
        "Razor-sharp glossy wet crystal-ice faces (0.03-0.12) with micro-frosted veins (0.22)",
        "float lum = dot(BC, float3(0.299, 0.587, 0.114));"
        "return clamp(lerp(0.032, 0.21, smoothstep(0.26, 0.60, lum)), 0.025, 0.22);",
        {"BC": (bc, "RGB")},
        1,
    )
    cc_rgh = g.custom(
        "Mirror-clear outer ice coat roughness (0.02-0.055) for hard-surface reflections!",
        "float lum = dot(BC, float3(0.299, 0.587, 0.114));"
        "return clamp(lerp(0.020, 0.060, smoothstep(0.30, 0.65, lum)), 0.020, 0.065);",
        {"BC": (bc, "RGB")},
        1,
    )
    n_i = g.custom("Razor-crisp Meshy cleaved glacier crystal normal", "return normalize(float3(N.xy * 1.28, max(N.z, 0.12)));", {"N": (nrm, "RGB")}, 3)
    em = g.custom(
        "Hard-surface mirror ice facet glints + crystalline internal shimmer + G-key lamp + cast surge",
        "float breath = 0.88 + 0.12 * sin(T * 1.6 + LP.z * 0.22);"
        "float lum = dot(BC, float3(0.299, 0.587, 0.114));"
        "float vein = smoothstep(0.16, 0.45, lum);"
        "float3 rn = normalize(Refl);"
        "float specIce = pow(saturate(dot(rn, normalize(float3(0.55, 0.42, 0.72)))), 40.0) * 0.85"
        "              + pow(saturate(dot(rn, normalize(float3(-0.65, -0.32, 0.68)))), 26.0) * 0.45;"
        "float edgeSpark = pow(saturate(Fres), 2.6) * (0.20 + 0.24 * vein) + specIce;"
        "float innerDepth = (0.06 + 0.10 * vein) * (0.65 + 0.35 * VC.b) * breath;"
        "float lamp = Amount * ExpInv * (0.24 + 0.62 * vein + 0.22 * VC.b);"
        "float surge = Charge * (0.45 + 0.68 * vein + 0.35 * Fres);"
        "return float3(0.48, 0.80, 0.98) * (innerDepth + lamp + surge) + float3(0.86, 0.95, 1.0) * edgeSpark;",
        {"T": t_node, "LP": lp, "Refl": refl, "BC": (bc, "RGB"), "VC": (vc, "RGB"), "Fres": fres, "Amount": amount, "ExpInv": exp_inv, "Charge": charge},
        3,
    )
    g.out_clearcoat(
        BaseColor=col,
        Metallic=g.scalar(0.0),
        Roughness=rgh,
        Specular=g.scalar(1.0),
        ClearCoat=g.scalar(1.0),
        ClearCoatRoughness=cc_rgh,
        Normal=n_i,
        EmissiveColor=em,
    )
    return g.finish()


def build_lotus_jade_v4(texs: dict) -> u.Material:
    """High-gloss museum hand-polished crystal-jade lotus (MSM_CLEAR_COAT lacquer luster) + readable burnished antique bronze calyx!"""
    g = MatGraph(JADE_MAT)
    uv = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
    vc = g.node(u.MaterialExpressionVertexColor)
    lp = g.local_pos()
    refl = g.node(u.MaterialExpressionReflectionVectorWS)
    bc = g.tex(texs["T_StaffV4_Meshy_BC"], u.MaterialSamplerType.SAMPLERTYPE_COLOR, uv)
    nrm = g.tex(texs["T_StaffV4_Meshy_N"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv)
    orm = g.tex(texs["T_StaffV4_Meshy_ORM"], u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv)
    fres = g.node(u.MaterialExpressionFresnel, exponent=3.2, base_reflect_fraction=0.07)
    t_node = g.node(u.MaterialExpressionTime)
    amount = g.scalar(0.0, "StaffLightAmount")
    charge = g.scalar(0.0, "StaffChargeLevel", cpd_index=3)
    exp_inv = g.node(u.MaterialExpressionEyeAdaptationInverse, desc="StaffLightExposureV32")

    col = g.custom(
        "High-gloss translucent-feeling Hetian crystal-jade petals (VC.r=1) + readable burnished antique bronze calyx (VC.r=0)",
        "float jM = saturate(VC.r);"
        "float jLum = dot(BC, float3(0.299, 0.587, 0.114));"
        "float3 jadeBase = lerp(float3(jLum, jLum, jLum), BC, 0.80);"
        "float3 jadeC = pow(max(jadeBase, 0.0001), 0.88) * float3(0.92, 1.02, 0.88) * lerp(0.74, 1.08, VC.g);"
        "jadeC = lerp(jadeC, float3(0.50, 0.74, 0.56), saturate(pow(Fres, 1.7) * 0.45 + VC.b * 0.20));"
        "float cav = saturate(ORM.r * 0.85 + 0.15);"
        "float3 bronzeTex = lerp(float3(0.52, 0.39, 0.21), pow(max(BC, 0.0001), 0.55) * float3(2.10, 1.55, 0.92), 0.45);"
        "float3 bronzeC = bronzeTex * lerp(0.42, 1.18, cav);"
        "return saturate(lerp(bronzeC, jadeC, jM));",
        {"BC": (bc, "RGB"), "ORM": (orm, "RGB"), "VC": (vc, "RGB"), "Fres": fres},
        3,
    )
    met = g.custom("Readable patinated antique bronze calyx (0.78) vs glossy crystal-jade (0.0)", "return (1.0 - saturate(VC.r)) * 0.78;", {"VC": (vc, "RGB")}, 1)
    rgh = g.custom(
        "Mirror-polished museum jade (0.055-0.15) vs burnished antique bronze relief (0.20-0.38)",
        "float jM = saturate(VC.r);"
        "float rJade = clamp(ORM.g * 0.30, 0.055, 0.15);"
        "float rBrz = clamp(ORM.g * 0.65 + 0.06, 0.20, 0.38);"
        "return lerp(rBrz, rJade, jM);",
        {"ORM": (orm, "RGB"), "VC": (vc, "RGB")},
        1,
    )
    cc = g.custom("ClearCoat = 1.0 on glossy crystal-jade petals, 0.48 on burnished bronze", "return lerp(0.48, 1.0, saturate(VC.r));", {"VC": (vc, "RGB")}, 1)
    cc_rgh = g.custom("Razor-sharp jade lacquer coat roughness (0.032)", "return lerp(0.16, 0.032, saturate(VC.r));", {"VC": (vc, "RGB")}, 1)
    n_j = g.custom("Crisp Meshy 4K carved jade & engraved bronze normal", "return normalize(float3(N.xy * 1.18, max(N.z, 0.12)));", {"N": (nrm, "RGB")}, 3)
    em = g.custom(
        "Translucent jade luster + hard-surface wet-jade specular glint + bronze relief glint + G-key lamp + cast surge",
        "float jM = saturate(VC.r);"
        "float breath = 0.88 + 0.12 * sin(T * 1.4 + LP.z * 0.20);"
        "float3 rn = normalize(Refl);"
        "float specJade = pow(saturate(dot(rn, normalize(float3(0.55, 0.42, 0.72)))), 44.0) * 0.65"
        "               + pow(saturate(dot(rn, normalize(float3(-0.62, -0.32, 0.70)))), 30.0) * 0.30;"
        "float rimTrans = jM * (0.042 + 0.095 * VC.b + 0.105 * pow(saturate(Fres), 2.3)) * breath;"
        "float brzRim = (1.0 - jM) * (0.028 * ORM.r + pow(saturate(Fres), 3.0) * 0.085) * float3(1.0, 0.78, 0.44).r;"
        "float lamp = jM * Amount * ExpInv * (0.22 + 0.60 * VC.b);"
        "float surge = jM * Charge * (0.38 + 0.66 * VC.b + 0.28 * Fres);"
        "float3 jadeCol = lerp(float3(0.38, 0.68, 0.46), float3(0.78, 0.88, 0.56), Charge * 0.45) * (rimTrans + lamp + surge);"
        "return jadeCol + float3(0.84, 0.96, 0.88) * (specJade * jM) + float3(0.78, 0.58, 0.30) * brzRim;",
        {"T": t_node, "LP": lp, "Refl": refl, "ORM": (orm, "RGB"), "VC": (vc, "RGB"), "Fres": fres, "Amount": amount, "ExpInv": exp_inv, "Charge": charge},
        3,
    )
    g.out_clearcoat(
        BaseColor=col,
        Metallic=met,
        Roughness=rgh,
        Specular=g.scalar(0.95),
        ClearCoat=cc,
        ClearCoatRoughness=cc_rgh,
        Normal=n_j,
        EmissiveColor=em,
    )
    return g.finish()


def build_burnished_metal_v42(path: str, bc_tex, n_tex, orm_tex, tint, frost_top: bool = False) -> u.Material:
    """Hard-surface readable burnished dark cold-steel / frosted-iron / antique-bronze collar material with sharp metallic speculars!"""
    g = MatGraph(path)
    uv = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
    mul = g.node(u.MaterialExpressionMultiply)
    g.wire(uv, mul, "A")
    g.wire(g.scalar(1.5), mul, "B")
    vc = g.node(u.MaterialExpressionVertexColor)
    bc = g.tex(bc_tex, u.MaterialSamplerType.SAMPLERTYPE_COLOR, mul)
    nrm = g.tex(n_tex, u.MaterialSamplerType.SAMPLERTYPE_NORMAL, mul)
    orm = g.tex(orm_tex, u.MaterialSamplerType.SAMPLERTYPE_MASKS, mul)

    col_code = (
        f"float bLum = dot(BC, float3(0.299, 0.587, 0.114));"
        f"float3 c = float3({tint[0]:.4f}, {tint[1]:.4f}, {tint[2]:.4f}) * lerp(0.62, 1.28, saturate(pow(max(bLum, 0.001), 0.45)));"
        f"c *= lerp(0.52, 1.14, saturate(ORM.r * lerp(0.55, 1.0, VC.g)));"
    )
    if frost_top:
        col_code += "float fr = saturate(VC.b * 0.68); c = lerp(c, float3(0.62, 0.74, 0.84), fr);"
    col_code += "return saturate(c);"
    col = g.custom("Readable burnished hard-surface metal BaseColor", col_code, {"BC": (bc, "RGB"), "ORM": (orm, "RGB"), "VC": (vc, "RGB")}, 3)

    rgh_code = "float r = clamp(ORM.g * 0.58 + 0.05, 0.18, 0.38);"
    if frost_top:
        rgh_code += "r = lerp(r, 0.42, saturate(VC.b * 0.55));"
    rgh_code += "return r;"
    rgh = g.custom("Crisp burnished metal roughness (0.18-0.38)", rgh_code, {"ORM": (orm, "RGB"), "VC": (vc, "RGB")}, 1)
    met_code = "float m = 0.82;"
    if frost_top:
        met_code += "m *= (1.0 - saturate(VC.b * 0.65));"
    met_code += "return m;"
    met = g.custom("Readable patinated hard-surface metallic response (0.82)", met_code, {"VC": (vc, "RGB")}, 1)
    ns = g.custom("Forged bevel normal", "return normalize(float3(N.xy * 1.18, max(N.z, 0.1)));", {"N": (nrm, "RGB")}, 3)

    g.out(col, u.MaterialProperty.MP_BASE_COLOR)
    g.out(met, u.MaterialProperty.MP_METALLIC)
    g.out(rgh, u.MaterialProperty.MP_ROUGHNESS)
    g.out(g.scalar(0.92), u.MaterialProperty.MP_SPECULAR)
    g.out(ns, u.MaterialProperty.MP_NORMAL)
    return g.finish()


def apply_4_lods(sm_sub, mesh: u.StaticMesh, disable_nanite: bool):
    ns = mesh.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", not disable_nanite)
    mesh.set_editor_property("nanite_settings", ns)

    opts = u.StaticMeshReductionOptions()
    opts.auto_compute_lod_screen_size = False
    settings = []
    for pct, ss in ((1.0, 1.0), (0.38, 0.36), (0.14, 0.14), (0.05, 0.04)):
        s = u.StaticMeshReductionSettings()
        s.percent_triangles = pct
        s.screen_size = ss
        settings.append(s)
    opts.reduction_settings = settings
    sm_sub.set_lods(mesh, opts)


def import_v4_meshes(mat_map: dict[str, u.MaterialInterface]):
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    u.SystemLibrary.execute_console_command(world, "Interchange.FeatureFlags.Import.FBX 0")
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)

    mesh_specs = [
        ("SM_Staff_head_crystal_false", True),
        ("SM_Staff_head_crystal_frozen_crystal", True),
        ("SM_Staff_head_crystal_jade_spirit_crystal", True),
        ("SM_Staff_Base", True),
    ]
    results = []
    for name, disable_nanite in mesh_specs:
        fbx = MESH_SRC / f"{name}.fbx"
        if not fbx.is_file():
            raise FileNotFoundError(f"Missing V4 FBX: {fbx}")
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
        task.set_editor_property("filename", str(fbx))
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
        aid = mesh.get_editor_property("asset_import_data")
        if aid and hasattr(aid, "get_editor_property"):
            vco = aid.get_editor_property("vertex_color_import_option")
            if vco != u.VertexColorImportOption.REPLACE:
                raise RuntimeError(f"VertexColorImportOption mismatch on {name}: {vco}")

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

        lod0 = sm_sub.get_lod_build_settings(mesh, 0)
        lod0.use_full_precision_u_vs = True
        lod0.recompute_normals = False
        lod0.recompute_tangents = True
        sm_sub.set_lod_build_settings(mesh, 0, lod0)

        apply_4_lods(sm_sub, mesh, disable_nanite=disable_nanite)
        save_asset(mesh)

        b = mesh.get_bounding_box()
        if abs(b.max.z) > 120.0:
            raise RuntimeError(f"Scale bug on {name}: Z=[{b.min.z:.2f},{b.max.z:.2f}] exceeds expected cm bounds!")
        lod_tris = [int(mesh.get_num_triangles(i)) for i in range(int(sm_sub.get_lod_count(mesh)))]
        print(f"MESH_V4_IMPORTED {name} lods={len(lod_tris)} tris={lod_tris} Z=[{b.min.z:.2f},{b.max.z:.2f}] slots={len(slots)}", flush=True)
        results.append({"name": name, "pkg": pkg, "lods": lod_tris, "z_range": [round(b.min.z, 2), round(b.max.z, 2)]})
    return results


def main():
    print("=== Apprentice Staff Heads V4 Meshy UE 5.8 Isolated-Host Import START ===", flush=True)
    texs = import_v4_textures()
    t_veil = u.load_asset(f"{TEX_V3}/T_StaffV3_Quartz_Veil")
    t_str_n = u.load_asset(f"{TEX_V3}/T_StaffV3_Quartz_Striation_N")
    if not t_veil or not t_str_n:
        raise RuntimeError("Missing T_StaffV3_Quartz_Veil or T_StaffV3_Quartz_Striation_N in Host!")

    m_rock = build_meshy_rock(texs)
    m_q_core = build_quartz_core_v42(t_veil, t_str_n)
    m_q_world = build_quartz_shell_v4(QUARTZ_WORLD, texs, t_veil, t_str_n, preview=False)
    m_q_prev = build_quartz_shell_v4(QUARTZ_PREVIEW, texs, t_veil, t_str_n, preview=True)
    m_ice = build_glacier_ice_v4(texs)
    m_jade = build_lotus_jade_v4(texs)

    # Upgrade forged iron, frosted iron, and antique bronze collars to burnished hard-surface glossy metal!
    t_brz_bc = u.load_asset(f"{TEX_V3}/T_StaffV3_BronzeCalyx_BC")
    t_brz_n = u.load_asset(f"{TEX_V3}/T_StaffV3_BronzeCalyx_N")
    t_brz_orm = u.load_asset(f"{TEX_V3}/T_StaffV3_BronzeCalyx_ORM")
    t_wear_c = u.load_asset(f"{UPG}/ScannedPBR/T_Metal_Wear_01_Color") or t_brz_bc
    m_iron = build_burnished_metal_v42(MAT_UPG + "/M_StaffUpg_ForgedIron", t_wear_c, t_brz_n, t_brz_orm, tint=(0.44, 0.47, 0.52), frost_top=False)
    m_frosted = build_burnished_metal_v42(MAT_UPG + "/M_StaffUpg_FrostedIron", t_wear_c, t_brz_n, t_brz_orm, tint=(0.48, 0.54, 0.62), frost_top=True)
    m_bronze = build_burnished_metal_v42(MAT_UPG + "/M_StaffUpg_OxidizedBronze", t_brz_bc, t_brz_n, t_brz_orm, tint=(0.56, 0.42, 0.22), frost_top=False)

    # Auto-inherit SM_Staff_Body slots + remaining hardware materials
    mat_map = {}
    body_sm = u.load_asset(f"{MESH_DST}/SM_Staff_Body")
    if body_sm:
        for sm in body_sm.get_editor_property("static_materials"):
            if sm.material_interface:
                mat_map[str(sm.material_slot_name)] = sm.material_interface
    for m_name, m_path in [
        ("M_Staff_HempV19", BASE + "/SolidRepairV19/Materials/M_Staff_HempV19"),
        ("M_StaffUpg_QuartzLeather", MAT_UPG + "/M_StaffUpg_QuartzLeather"),
        ("M_StaffUpg_QuartzRope", MAT_UPG + "/M_StaffUpg_QuartzRope"),
    ]:
        if m_name not in mat_map:
            a = u.load_asset(m_path)
            if not a:
                raise RuntimeError(f"Missing expected Host material: {m_path}")
            mat_map[m_name] = a

    mat_map.update({
        "M_StaffV4_MeshyRock": m_rock,
        "M_StaffUpg_QuartzCore": m_q_core,
        "M_Staff_QuartzDenseV22": m_q_world,
        "M_StaffCraft_Ice_V38": m_ice,
        "M_StaffCraft_Jade_V37": m_jade,
        "M_StaffUpg_ForgedIron": m_iron,
        "M_StaffUpg_FrostedIron": m_frosted,
        "M_StaffUpg_OxidizedBronze": m_bronze,
    })

    mesh_recs = import_v4_meshes(mat_map)
    receipt = {
        "batch": "ApprenticeStaffHeadRedesign20261206_MeshyV4",
        "saved_uassets": sorted(set(SAVED)),
        "saved_count": len(set(SAVED)),
        "meshes": mesh_recs,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"STAFF_HEADS_V4_MESHY_UE_HOST_DONE saved={len(set(SAVED))}", flush=True)


if __name__ == "__main__":
    main()
