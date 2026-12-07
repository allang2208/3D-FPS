"""FPSGAME Apprentice Staff V5 GPU VFX & Storm Core Gloss Upgrade (Isolated StaffUpgradeHost).

Upgrades:
  1. /Game/Weapons/ApprenticeStaff20260927/Upgrade20261204/VFX/M_StaffElementVFX
     - Fixes World-Space vs Local-Space orbit mismatch via TransformVector (Local -> World) so particles
       orbit tightly around tilted/moving/casting staff head while buoyancy (rising embers / sinking mist)
       remains physically aligned with World Z!
     - Switches to clean BLEND_ADDITIVE (zero dark box borders, never muddies glossy V4.3b crystals)
       with CameraDepthFade (16..32 cm 1P near-plane protection) + DepthFade (4.5 cm soft geometry blend).
     - Handcrafted realistic signatures per element:
         0 White Quartz : Delicate 4-point rotated prism star glints + diamond refraction stardust
         1 Frozen Glacier: Soft sinking glacial frost vapor wisps + sharp crystalline ice motes
         2 Magma Core   : Vertically stretched glowing forge-ember streaks + faint heat ash glow
         3 Lotus Head   : Sacred warm-gold & jade-white ascending lotus pollen motes & soft firefly wisps
         4 Storm Core   : Randomly rotated jagged micro-lightning arcs + high-voltage cold blue-white sparks
  2. /Game/Weapons/ApprenticeStaff20260927/Upgrade20261204/VFX/M_StaffCrownResonanceVFX
     - Dedicated tangential crown-ring resonance wisps tightly hugging active matching crown tips (Z~67.8cm),
       spiraling upward to feed energy into the head crystal during spell charge (CPD[3]=StaffChargeLevel)!
  3. /Game/Weapons/ApprenticeStaff20260927/ElementHeadsV38/Materials/M_StaffCraft_Storm_V38
     - Upgrades smoky obsidian-amethyst outer shell to V4.3b glossy hard-surface crystal polish
       (Roughness 0.03..0.11, Specular=1.0, ReflectionVectorWS mirror glints, clearer center window for 12Hz arc)
       while preserving StaffLightAmount + EyeAdaptationInverse + CPD[3] StaffChargeLevel 100%!
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

BASE = "/Game/Weapons/ApprenticeStaff20260927"
UPG = BASE + "/Upgrade20261204"
VFX_NOISE = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_01"
VFX_SMOKE = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Smoke_01"
RECEIPT_PATH = Path(r"F:\FPSGAMEData\ArtProduction\ApprenticeStaff\HeadRedesign20261206\host_import_v5_vfx_receipt.json")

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

    def color(self, rgb, name: str | None = None, cpd_index: int | None = None):
        lc = u.LinearColor(float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0)
        if name:
            n = self.node(u.MaterialExpressionVectorParameter, parameter_name=name, default_value=lc)
            if cpd_index is not None:
                n.set_editor_property("use_custom_primitive_data", True)
                n.set_editor_property("primitive_data_index", int(cpd_index))
            return n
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
        print(f"MAT_V5_VFX_SAVED {self.path}", flush=True)
        return self.mat


def build_v5_gpu_vfx_materials() -> list[u.Material]:
    """V5 Restrained Photoreal Single-DrawCall GPU ISM Micro-VFX (Local-Axis Orbit + World Buoyancy + Additive Clarity)."""
    tex_noise = u.load_asset(VFX_NOISE)
    tex_smoke = u.load_asset(VFX_SMOKE)
    if not tex_noise or not tex_smoke:
        raise RuntimeError(f"Missing shared VFX textures in Host: noise={tex_noise} smoke={tex_smoke}")

    built = []
    for is_crown in (False, True):
        mname = "M_StaffCrownResonanceVFX" if is_crown else "M_StaffElementVFX"
        g = MatGraph(f"{UPG}/VFX/{mname}")
        # BLEND_ADDITIVE: pure crisp optical luminescence with ZERO dark box halo over bright glossy crystals!
        g.mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
        g.mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
        g.mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_AFTER_DOF)
        g.mat.set_editor_property("two_sided", True)
        g.mat.set_editor_property("output_translucent_velocity", False)
        MEL.set_base_material_usage(g.mat, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)

        uv = g.node(u.MaterialExpressionTextureCoordinate, coordinate_index=0)
        t_node = g.node(u.MaterialExpressionTime)
        cd_seed = g.node(u.MaterialExpressionPerInstanceCustomData, data_index=0, const_default_value=0.37)
        cd_phase = g.node(u.MaterialExpressionPerInstanceCustomData, data_index=1, const_default_value=0.25)
        cd_size = g.node(u.MaterialExpressionPerInstanceCustomData, data_index=2, const_default_value=2.0)
        cd_rad = g.node(u.MaterialExpressionPerInstanceCustomData, data_index=3, const_default_value=5.8)

        tint = g.color((0.84, 0.92, 1.0), "StaffElementTint", cpd_index=0)
        charge = g.scalar(0.0, "StaffChargeLevel", cpd_index=3)
        crown_act = g.scalar(1.0, "StaffCrownActive", cpd_index=4)
        elem_id = g.scalar(0.0, "StaffElementId", cpd_index=5)
        noise_o = g.tex_obj(tex_noise, u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)
        smoke_o = g.tex_obj(tex_smoke, u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)

        cam_pos = g.node(u.MaterialExpressionCameraPositionWS)
        world_pos = g.node(
            u.MaterialExpressionWorldPosition,
            world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS,
        )

        # Step 1: Extract scale-invariant orthonormal Staff Local axes in World Space!
        # (ISM instances use Scale=0.001 so raw Transform(LOCAL->WORLD, offset) would shrink by 1000x;
        #  normalizing the 3 transformed unit basis vectors gives exact 1:1 cm world-space orbit following tilted/moving staff!)
        ax_x = g.node(
            u.MaterialExpressionTransform,
            transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
            transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD,
        )
        g.wire(g.color((1.0, 0.0, 0.0)), ax_x, "Input")
        ax_y = g.node(
            u.MaterialExpressionTransform,
            transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
            transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD,
        )
        g.wire(g.color((0.0, 1.0, 0.0)), ax_y, "Input")
        ax_z = g.node(
            u.MaterialExpressionTransform,
            transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL,
            transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD,
        )
        g.wire(g.color((0.0, 0.0, 1.0)), ax_z, "Input")

        # Step 2: Combine Local-axis orbit + World-space buoyancy + camera-facing billboard quad in ONE clean node!
        if not is_crown:
            wpo_code = (
                "int eid = (int)floor(ElemId + 0.5);"
                "float speed = (eid == 4 ? 1.85 : eid == 2 ? 0.68 : eid == 1 ? 0.34 : eid == 3 ? 0.40 : 0.42) * (1.0 + Charge * 1.15);"
                "float life = frac(T * speed + Phase);"
                "float env = sin(life * 3.14159265);"
                "float spinDir = Seed > 0.5 ? 1.0 : -1.0;"
                "float angRate = (eid == 4 ? 2.6 : eid == 3 ? 0.72 : eid == 2 ? 0.55 : eid == 1 ? 0.30 : 0.44) * (1.0 + Charge * 0.85);"
                "float ang = Seed * 6.2831853 + T * angRate * spinDir;"
                "float breathe = 0.90 + 0.20 * sin(life * 3.14159265 + Seed * 4.0);"
                "float chargePull = lerp(1.0, 0.86, saturate(Charge));"
                "float orbit = OrbitCm * breathe * chargePull;"
                "float localZ = 0.0;"
                "float wZ = 0.0;"
                "if (eid == 1) {"
                "  if (Seed > 0.52) { orbit *= 1.08; localZ = (0.35 - life) * 4.5; wZ = -life * 6.5; }"
                "  else { localZ = (0.40 - life) * 5.2; wZ = -life * 3.5; }"
                "} else if (eid == 2) {"
                "  orbit += sin(life * 8.5 + Seed * 19.0) * 0.85;"
                "  localZ = (life - 0.15) * 4.2; wZ = life * (8.5 + Charge * 6.0);"
                "} else if (eid == 3) {"
                "  orbit *= lerp(0.70, 1.14, smoothstep(0.0, 0.85, life));"
                "  localZ = life * 4.4; wZ = life * (5.2 + Charge * 3.2);"
                "} else if (eid == 4) {"
                "  float snap = floor(T * 12.0 + Seed * 37.0);"
                "  ang = frac(sin(snap * 43.17 + Seed * 91.3) * 719.3) * 6.2831853;"
                "  orbit = OrbitCm * (0.94 + 0.24 * frac(sin(snap * 19.7) * 521.1));"
                "  localZ = (frac(sin(snap * 67.3 + Phase * 13.0) * 413.7) - 0.5) * 7.8;"
                "} else {"
                "  localZ = (life - 0.30) * 4.2; wZ = (life - 0.25) * 2.8;"
                "}"
                "float3 ex = normalize(AxX); float3 ey = normalize(AxY); float3 ez = normalize(AxZ);"
                "float3 orbitWS = ex * (cos(ang) * orbit) + ey * (sin(ang) * orbit) + ez * localZ + float3(0.0, 0.0, wZ);"
                "float3 centerPos = WorldPos + orbitWS;"
                "float3 viewDir = normalize(CamPos - centerPos);"
                "float3 upRef = abs(viewDir.z) < 0.92 ? float3(0,0,1) : float3(1,0,0);"
                "float3 camRight = normalize(cross(upRef, viewDir));"
                "float3 camUp = cross(viewDir, camRight);"
                "float szMul = 1.0; float aspectX = 1.0; float aspectY = 1.0;"
                "if (eid == 1 && Seed > 0.52) { szMul = 2.45; }"
                "else if (eid == 2 && Seed > 0.22) { aspectX = 0.62; aspectY = 1.48; }"
                "else if (eid == 4) { szMul = 1.38; }"
                "else if (eid == 0 && Seed < 0.45) { szMul = 1.35; }"
                "float sz = SizeCm * szMul * (0.62 + 0.48 * env) * (1.0 + Charge * 0.32);"
                "float2 quad = (UV - 0.5) * 2.0 * sz;"
                "return orbitWS + camRight * (quad.x * aspectX) + camUp * (quad.y * aspectY);"
            )
        else:
            wpo_code = (
                "int eid = (int)floor(ElemId + 0.5);"
                "float speed = (eid == 4 ? 1.45 : 0.62) * (1.0 + Charge * 1.25);"
                "float life = frac(T * speed + Phase);"
                "float env = sin(life * 3.14159265);"
                "float ang = Seed * 6.2831853 + T * (1.15 + Charge * 1.85);"
                "float orbit = OrbitCm * (0.96 + 0.14 * sin(life * 3.14159265)) * lerp(1.0, 0.92, saturate(Charge));"
                "float localZ = life * (2.6 + Charge * 6.0) - 0.5;"
                "float wZ = life * (1.0 + Charge * 2.2);"
                "float3 ex = normalize(AxX); float3 ey = normalize(AxY); float3 ez = normalize(AxZ);"
                "float3 orbitWS = ex * (cos(ang) * orbit) + ey * (sin(ang) * orbit) + ez * localZ + float3(0.0, 0.0, wZ);"
                "float3 centerPos = WorldPos + orbitWS;"
                "float3 viewDir = normalize(CamPos - centerPos);"
                "float3 upRef = abs(viewDir.z) < 0.92 ? float3(0,0,1) : float3(1,0,0);"
                "float3 camRight = normalize(cross(upRef, viewDir));"
                "float3 camUp = cross(viewDir, camRight);"
                "float sz = SizeCm * 0.92 * (0.60 + 0.50 * env) * (1.0 + Charge * 0.36) * saturate(CrownAct);"
                "float2 quad = (UV - 0.5) * 2.0 * sz;"
                "return orbitWS + camRight * quad.x + camUp * (quad.y * 1.28);"
            )

        wpo_final = g.custom(
            "Scale-invariant local-aligned orbit + world buoyancy + camera-facing billboard",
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
                "AxX": ax_x,
                "AxY": ax_y,
                "AxZ": ax_z,
            },
            3,
        )
        g.out(wpo_final, u.MaterialProperty.MP_WORLD_POSITION_OFFSET)

        # Step 3: Fragment — 5 bespoke photorealistic elemental signatures + CameraDepthFade + DepthFade!
        if not is_crown:
            frag_code = (
                "int eid = (int)floor(ElemId + 0.5);"
                "float speed = (eid == 4 ? 1.85 : eid == 2 ? 0.68 : eid == 1 ? 0.34 : eid == 3 ? 0.40 : 0.42) * (1.0 + Charge * 1.15);"
                "float life = frac(T * speed + Phase);"
                "float env = smoothstep(0.0, 0.20, life) * (1.0 - smoothstep(0.64, 1.0, life));"
                "float camDist = length(CamPos - WorldPos);"
                "float nearFade = smoothstep(16.0, 32.0, camDist);"
                "float2 c = UV * 2.0 - 1.0;"
                "float r = length(c);"
                "float borderClip = 1.0 - smoothstep(0.74, 0.98, r);"
                "float n1 = Texture2DSample(NoiseTex, NoiseTexSampler, UV * 1.45 + float2(Seed * 3.1, -life * 0.65)).r;"
                "float s1 = Texture2DSample(SmokeTex, SmokeTexSampler, UV * 1.15 + float2(-Seed * 2.3, life * 0.40)).r;"
                "float shape = 0.0;"
                "float3 col = Tint.rgb;"
                "float gain = 0.55;"
                "if (eid == 1) {"
                # 1) Frozen Glacier: soft sinking frost mist wisps (Seed>0.52) + razor crystalline ice glints (Seed<=0.52)
                "  if (Seed > 0.52) {"
                "    float wisp = exp(-r * r * 3.8) * smoothstep(0.14, 0.86, s1) * (0.68 + 0.32 * n1);"
                "    shape = wisp; gain = 0.34; col = float3(0.58, 0.80, 0.98);"
                "  } else {"
                "    float rot = Seed * 6.283 + T * 0.45;"
                "    float sr = sin(rot); float cr = cos(rot);"
                "    float2 rc = float2(c.x * cr - c.y * sr, c.x * sr + c.y * cr);"
                "    float core = exp(-r * r * 38.0);"
                "    float crossGlint = 0.55 * exp(-abs(rc.x) * 32.0) * exp(-abs(rc.y) * 6.5) + 0.55 * exp(-abs(rc.y) * 32.0) * exp(-abs(rc.x) * 6.5);"
                "    float twk = 0.62 + 0.38 * sin(T * 5.2 + Seed * 41.0);"
                "    shape = saturate(core + crossGlint) * twk; gain = 0.72;"
                "    col = lerp(float3(0.58, 0.84, 1.05), float3(0.95, 0.99, 1.15), core);"
                "  }"
                "} else if (eid == 2) {"
                # 2) Magma Core: stretched glowing ember streaks (Seed>0.22) + subtle molten heat haze glow (Seed<=0.22)
                "  if (Seed > 0.22) {"
                "    float tail = exp(-(c.x * c.x * 26.0 + pow(c.y + 0.14, 2.0) * 9.5)) * (0.65 + 0.35 * n1);"
                "    float hotTip = exp(-(c.x * c.x * 54.0 + pow(c.y - 0.12, 2.0) * 34.0));"
                "    float flick = 0.72 + 0.28 * sin(T * 11.0 + Seed * 63.0);"
                "    shape = saturate(tail * 0.80 + hotTip * 1.10) * flick; gain = 1.05;"
                "    col = lerp(float3(1.40, 0.18, 0.012), float3(2.30, 0.92, 0.24), saturate(hotTip));"
                "  } else {"
                "    shape = exp(-r * r * 5.8) * smoothstep(0.22, 0.85, s1); gain = 0.20;"
                "    col = float3(0.95, 0.16, 0.015);"
                "  }"
                "} else if (eid == 3) {"
                # 3) Lotus Head (Light/Healing): sacred warm-gold inner pollen core + soft jade-emerald aura fireflies
                "  float core = exp(-r * r * 36.0);"
                "  float halo = exp(-r * r * 8.5) * (0.45 + 0.55 * s1);"
                "  float pulse = 0.58 + 0.42 * sin(T * 3.8 + Seed * 31.0);"
                "  shape = saturate(core * 1.05 + halo * 0.34) * pulse; gain = 0.68;"
                "  col = lerp(float3(0.38, 0.82, 0.58), float3(1.12, 0.98, 0.72), saturate(core * 1.15));"
                "} else if (eid == 4) {"
                # 4) Storm Core: randomly rotated 2-segment jagged micro-lightning arcs (ZERO horizontal scratches!)
                "  float snap = floor(T * 13.0 + Seed * 57.0);"
                "  float flk = step(0.24, frac(sin(snap * 91.7) * 43758.5));"
                "  float rot = frac(sin(snap * 37.3 + Seed * 19.1) * 1931.7) * 6.2831853;"
                "  float sr = sin(rot); float cr = cos(rot);"
                "  float2 rc = float2(c.x * cr - c.y * sr, c.x * sr + c.y * cr);"
                "  float zig = (n1 - 0.5) * 0.34 + sin(rc.x * 9.5 + snap * 2.3) * 0.14;"
                "  float bolt = exp(-abs(rc.y - zig) * 28.0) * (1.0 - smoothstep(0.15, 0.86, abs(rc.x)));"
                "  float node = exp(-r * r * 36.0) * 0.75;"
                "  shape = saturate(bolt * 1.05 + node) * (0.28 + 0.72 * flk); gain = 0.95;"
                "  col = lerp(float3(0.56, 0.68, 1.38), float3(1.22, 1.32, 1.65), saturate(bolt * 0.85 + node));"
                "} else {"
                # 0) White Quartz: ultra-refined 4-point rotated prism star glints + crystal refraction stardust
                "  float rot = Seed * 3.14159 + T * 0.35;"
                "  float sr = sin(rot); float cr = cos(rot);"
                "  float2 rc = float2(c.x * cr - c.y * sr, c.x * sr + c.y * cr);"
                "  float core = exp(-r * r * 42.0);"
                "  float twk = 0.52 + 0.48 * sin(T * 4.6 + Seed * 53.0);"
                "  if (Seed < 0.45) {"
                "    float flare = 0.78 * exp(-abs(rc.x) * 26.0) * exp(-abs(rc.y) * 3.4) + 0.78 * exp(-abs(rc.y) * 26.0) * exp(-abs(rc.x) * 3.4);"
                "    shape = saturate(core * 1.15 + flare) * twk; gain = 0.78;"
                "  } else {"
                "    shape = core * (0.75 + 0.25 * n1) * twk; gain = 0.52;"
                "  }"
                "  col = lerp(float3(0.76, 0.88, 1.04), float3(1.06, 1.08, 1.14), core);"
                "}"
                "float energy = saturate(shape * borderClip * env * nearFade * gain * (1.0 + Charge * 0.95));"
                "return float4(col * energy * (1.0 + Charge * 0.75), energy);"
            )
        else:
            # Crown resonance: sleek tangential crown-tip energy wisp + subtle upward spark
            frag_code = (
                "int eid = (int)floor(ElemId + 0.5);"
                "float speed = (eid == 4 ? 1.45 : 0.62) * (1.0 + Charge * 1.25);"
                "float life = frac(T * speed + Phase);"
                "float env = smoothstep(0.0, 0.22, life) * (1.0 - smoothstep(0.65, 1.0, life));"
                "float camDist = length(CamPos - WorldPos);"
                "float nearFade = smoothstep(16.0, 32.0, camDist);"
                "float2 c = UV * 2.0 - 1.0;"
                "float r = length(c);"
                "float borderClip = 1.0 - smoothstep(0.74, 0.98, r);"
                "float n1 = Texture2DSample(NoiseTex, NoiseTexSampler, UV * 1.5 + float2(Seed * 2.9, -life * 0.8)).r;"
                "float wisp = exp(-(c.x * c.x * 24.0 + c.y * c.y * 10.5)) * (0.70 + 0.30 * n1);"
                "float core = exp(-r * r * 44.0);"
                "float twk = 0.65 + 0.35 * sin(T * 6.5 + Seed * 37.0);"
                "float3 col = Tint.rgb;"
                "if (eid == 1) col = lerp(float3(0.56, 0.82, 1.04), float3(0.95, 0.99, 1.15), core);"
                "else if (eid == 2) col = lerp(float3(1.35, 0.22, 0.02), float3(2.15, 0.82, 0.20), core);"
                "else if (eid == 3) col = lerp(float3(0.38, 0.82, 0.58), float3(1.08, 0.96, 0.72), core);"
                "else if (eid == 4) col = lerp(float3(0.58, 0.70, 1.38), float3(1.20, 1.30, 1.62), core);"
                "float energy = saturate((wisp * 0.75 + core * 0.90) * twk * borderClip * env * nearFade * 0.64 * (1.0 + Charge * 1.05)) * saturate(CrownAct);"
                "return float4(col * energy * (1.0 + Charge * 0.85), energy);"
            )

        frag = g.custom(
            "V5 photoreal elemental GPU VFX fragment",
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
                "CamPos": cam_pos,
                "WorldPos": world_pos,
                "NoiseTex": noise_o,
                "SmokeTex": smoke_o,
            },
            4,
        )
        rgb = g.node(u.MaterialExpressionComponentMask, r=True, g=True, b=True, a=False)
        alp = g.node(u.MaterialExpressionComponentMask, r=False, g=False, b=False, a=True)
        g.wire(frag, rgb, "Input")
        g.wire(frag, alp, "Input")
        # DepthFade multiplies additive emission softly near solid surfaces (4.5cm) -> zero hard clipping!
        df = g.node(u.MaterialExpressionDepthFade, fade_distance_default=4.5)
        g.wire(g.scalar(1.0), df, "Opacity")
        mul_em = g.node(u.MaterialExpressionMultiply)
        g.wire(rgb, mul_em, "A")
        g.wire(df, mul_em, "B")
        g.out(mul_em, u.MaterialProperty.MP_EMISSIVE_COLOR)
        g.out(alp, u.MaterialProperty.MP_OPACITY)
        built.append(g.finish())
    return built


def upgrade_storm_shell_gloss() -> u.Material:
    """Align Storm Core outer smoky-amethyst crystal shell with V4.3b glossy hard-surface crystal brilliance!"""
    t_mask = u.load_asset(f"{UPG}/Textures/T_StaffUpg_Crystal_Mask")
    t_nrm = u.load_asset(f"{UPG}/Textures/T_StaffUpg_Crystal_Normal")
    t_grain = u.load_asset("/Game/Dungeons/FacilitySurfaceUpgrade20261108/Textures/T_Grain_Normal")
    t_wear_r = u.load_asset("/Game/SubstrateMaterials/Textures/03_Metals/T_Metal_Wear_01_R")
    if not all((t_mask, t_nrm, t_grain, t_wear_r)):
        raise RuntimeError(f"Missing Storm shell textures in Host: mask={t_mask} nrm={t_nrm} grain={t_grain} wear_r={t_wear_r}")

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
    uv_g = g.node(u.MaterialExpressionMultiply)
    g.wire(uv, uv_g, "A")
    g.wire(g.scalar(3.0), uv_g, "B")
    vc = g.node(u.MaterialExpressionVertexColor)
    lp = g.local_pos()
    refl = g.node(u.MaterialExpressionReflectionVectorWS)
    mask = g.tex(t_mask, u.MaterialSamplerType.SAMPLERTYPE_MASKS, uv)
    nrm = g.tex(t_nrm, u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv)
    grain_n = g.tex(t_grain, u.MaterialSamplerType.SAMPLERTYPE_NORMAL, uv_g)
    wear_r = g.tex(t_wear_r, u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, uv_g)
    fres = g.node(u.MaterialExpressionFresnel, exponent=3.4, base_reflect_fraction=0.07)
    t_node = g.node(u.MaterialExpressionTime)
    amount = g.scalar(0.0, "StaffLightAmount")
    charge = g.scalar(0.0, "StaffChargeLevel", cpd_index=3)
    exp_inv = g.node(u.MaterialExpressionEyeAdaptationInverse, desc="StaffLightExposureV32")

    col = g.custom(
        "Glossy hard-surface dark obsidian-amethyst crystal shell (V4.3b luster + clear view into 12Hz lightning core)",
        "float3 deepObs = float3(0.055, 0.048, 0.105);"
        "float3 midAme  = float3(0.165, 0.145, 0.290);"
        "float3 edgeSt  = float3(0.62, 0.66, 0.92);"
        "float3 c = lerp(deepObs, midAme, saturate(Mask.r * 0.68 + 0.22));"
        "c *= lerp(0.86, 1.12, WearR.r);"
        "return saturate(lerp(c, edgeSt, saturate(VC.g * 0.56 + pow(saturate(Fres), 1.45) * 0.72)));",
        {"Mask": (mask, "RGB"), "WearR": (wear_r, "RGB"), "VC": (vc, "RGB"), "Fres": fres},
        3,
    )
    opacity = g.custom(
        "Crystal-clear amethyst center window (0.36-0.52) snapping to gleaming mirror Fresnel rim (0.94)",
        "float rootT = 1.0 - smoothstep(65.0, 69.5, LP.z);"
        "float baseOp = lerp(0.36, 0.50, Mask.r) + rootT * 0.22;"
        "return clamp(baseOp + pow(saturate(Fres), 1.40) * 0.58 + VC.g * 0.18, 0.34, 0.94);",
        {"LP": lp, "Mask": (mask, "RGB"), "VC": (vc, "RGB"), "Fres": fres},
        1,
    )
    rough = g.custom(
        "Mirror-polished hard-surface amethyst crystal roughness (0.03-0.11)",
        "return clamp(lerp(0.032, 0.105, Mask.r * 0.65 + (WearR.r - 0.45) * 0.20), 0.025, 0.12);",
        {"Mask": (mask, "RGB"), "WearR": (wear_r, "RGB")},
        1,
    )
    n_st = g.custom(
        "Crisp faceted amethyst cleavage normal",
        "float3 n1 = normalize(float3(N.xy * 0.68, max(N.z, 0.1)));"
        "float3 n2 = normalize(float3(GN.xy * 0.22, max(GN.z, 0.1)));"
        "return normalize(float3(n1.xy + n2.xy, n1.z * n2.z));",
        {"N": (nrm, "RGB"), "GN": (grain_n, "RGB")},
        3,
    )
    em = g.custom(
        "Hard-surface amethyst ReflectionVectorWS specular glint + 12Hz internal arc shimmer + G-key lamp + cast surge",
        "float flick = 0.76 + 0.24 * sin(T * 11.5 + LP.z * 0.8);"
        "float3 rn = normalize(Refl);"
        "float sp = pow(saturate(dot(rn, normalize(float3(0.55, 0.42, 0.72)))), 42.0) * 0.95"
        "         + pow(saturate(dot(rn, normalize(float3(-0.65, -0.32, 0.68)))), 28.0) * 0.50;"
        "float idle = (0.042 + 0.105 * Mask.g + 0.095 * VC.g + 0.12 * pow(saturate(Fres), 2.4)) * flick;"
        "float lamp = Amount * ExpInv * (0.14 + 0.72 * Mask.g);"
        "float surge = Charge * (0.50 + 0.92 * Mask.g + 0.45 * Fres);"
        "return float3(0.46, 0.52, 0.96) * (idle + lamp + surge) + float3(0.84, 0.90, 1.00) * sp;",
        {"T": t_node, "LP": lp, "Refl": refl, "Mask": (mask, "RGB"), "VC": (vc, "RGB"), "Fres": fres, "Amount": amount, "ExpInv": exp_inv, "Charge": charge},
        3,
    )
    refr = g.custom("Polished amethyst crystal refraction", "return lerp(1.04, 1.18, saturate(Fres));", {"Fres": fres}, 1)

    g.out(col, u.MaterialProperty.MP_BASE_COLOR)
    g.out(opacity, u.MaterialProperty.MP_OPACITY)
    g.out(g.scalar(0.0), u.MaterialProperty.MP_METALLIC)
    g.out(rough, u.MaterialProperty.MP_ROUGHNESS)
    g.out(g.scalar(1.0), u.MaterialProperty.MP_SPECULAR)
    g.out(n_st, u.MaterialProperty.MP_NORMAL)
    g.out(em, u.MaterialProperty.MP_EMISSIVE_COLOR)
    g.out(refr, u.MaterialProperty.MP_REFRACTION)
    return g.finish()


def main():
    print("=== Apprentice Staff V5 GPU VFX & Storm Gloss Host Import START ===", flush=True)
    build_v5_gpu_vfx_materials()
    upgrade_storm_shell_gloss()
    RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    receipt = {
        "batch": "ApprenticeStaffVFX_V5_20261206",
        "saved_uassets": sorted(set(SAVED)),
        "saved_count": len(set(SAVED)),
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"STAFF_VFX_V5_HOST_DONE saved={len(set(SAVED))}", flush=True)


if __name__ == "__main__":
    main()
