"""Headless UE 5.8 authoring script for M_ExplosiveWarningZone.

Creates /Game/Monsters/MineZombies/Demolisher/Materials/M_ExplosiveWarningZone:
- Translucent + Unlit zero-sampler SM6 custom HLSL tactical danger zone shader.
- Driven via CustomPrimitiveData (zero runtime MID allocation!):
    CPD[0] = FuseProgress (0..1)
    CPD[1] = UrgencyTier  (0.0 = Bomb, 0.35 = BellowSac, 1.0 = SelfDestruct)
    CPD[2] = RadiusCM     (physical blast radius in cm, e.g. 140 / 300 / 380)
- Renders matching V2 Cold Steel reference sheet:
    1) Subtle translucent radial floor danger tint (keeps PBR ground readable)
    2) Razor-sharp double tactical perimeter ring + 12x 30-deg radial ticks + 4 cardinal accents
    3) Expanding inner luminous countdown wave ring synchronized with FuseProgress -> touches outer edge on detonation!
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

DEST_DIR = "/Game/Monsters/MineZombies/Demolisher/Materials"
MAT_NAME = "M_ExplosiveWarningZone"
MAT_PATH = f"{DEST_DIR}/{MAT_NAME}"
RECEIPT_PATH = Path(r"F:\FPSGAMEData\ArtProduction\DemolisherMiner\V1_20261205\warning_mat_receipt.json")

HLSL_CODE = r"""
float r = saturate(UV.y);
float ang = UV.x;
float p = saturate(Progress);
float urg = saturate(Urgency);
float invR = 1.0 / max(RadiusCM, 80.0);

// Physical-scale razor borders (consistent cm width across 1.4m / 3.0m / 3.8m)
float outerW = clamp(4.8 * invR, 0.011, 0.034);
float outerRim = smoothstep(1.0 - outerW * 1.45, 1.0 - outerW * 0.25, r) * smoothstep(1.004, 0.990, r);

float innerPos = 1.0 - clamp(14.5 * invR, 0.036, 0.095);
float hairW = clamp(2.1 * invR, 0.005, 0.016);
float innerHair = smoothstep(hairW * 1.65, 0.0, abs(r - innerPos)) * 0.68;

// 12x 30-degree Cold Steel perimeter dial notches
float tickPhase = abs(frac(ang * 12.0 + 0.5) - 0.5);
float tickMask = smoothstep(0.042, 0.014, tickPhase)
    * smoothstep(innerPos - 0.010, innerPos + 0.008, r)
    * smoothstep(1.002, 0.986, r) * 0.72;

// 4 Cardinal bracket accents (stronger on lethal Self-Destruct)
float cardPhase = abs(frac(ang * 4.0 + 0.5) - 0.5);
float isSelfDestruct = smoothstep(0.65, 0.95, urg);
float cardSpan = lerp(0.045, 0.095, isSelfDestruct);
float cardMask = smoothstep(cardSpan, cardSpan * 0.55, cardPhase)
    * smoothstep(innerPos - 0.018, innerPos + 0.006, r)
    * smoothstep(1.004, 0.988, r)
    * lerp(0.38, 0.95, isSelfDestruct);

// Soft translucent radial floor fill (subtle inside, gently richer near rim — stone stays 100% visible)
float floorTint = lerp(0.045, 0.185, pow(r, 1.55)) * smoothstep(1.0, 0.965, r) * lerp(0.85, 1.22, urg);

// Expanding inner countdown wave ring (reaches exact outer edge at p = 1.0!)
float waveR = lerp(0.05, 0.985, p);
float waveW = clamp(5.8 * invR, 0.014, 0.040);
float waveCore = smoothstep(waveW, 0.0, abs(r - waveR));
float waveTrail = smoothstep(waveR - 0.16, waveR, r) * step(r, waveR) * 0.24;

// Subtle core marker on Self-Destruct
float corePulse = smoothstep(0.15, 0.0, r) * 0.22 * isSelfDestruct;

// Cold Steel V2 tactical palette: Amber Gold -> Burning Orange -> Lethal Crimson
float3 colAmber = float3(0.94, 0.70, 0.30);
float3 colOrange = float3(1.00, 0.38, 0.12);
float3 colCrimson = float3(1.00, 0.14, 0.11);
float3 colHot = float3(1.00, 0.88, 0.68);

float bombHeat = saturate(p * 1.15);
float3 bombCol = lerp(colAmber, lerp(colOrange, colCrimson, smoothstep(0.45, 0.92, bombHeat)), smoothstep(0.10, 0.80, bombHeat));
float3 baseCol = lerp(bombCol, colCrimson, saturate(urg * 1.15));

// Smooth accelerating urgency pulse
float pulseFreq = lerp(5.5, 19.0, p * p);
float pulse = 0.5 + 0.5 * sin(Clock * pulseFreq);
float urgWave = saturate(smoothstep(0.42, 1.0, p) + isSelfDestruct * 0.45);
float pulseMul = lerp(1.0, 1.0 + 0.55 * pulse, urgWave);

// Combine line structure & soft fill
float lineAlpha = saturate(outerRim * 0.92 + innerHair * 0.58 + tickMask * 0.65 + cardMask * 0.78 + waveCore * 0.92);
float fillAlpha = saturate(floorTint + waveTrail + corePulse);
float alpha = saturate(max(lineAlpha, fillAlpha) * lerp(0.92, 1.0, pulse * urgWave));

// Emissive radiance (crisp high-contrast lines, subtle restrained fill so it never blooms/washes out!)
float3 rimGlow = lerp(baseCol, colHot, 0.32 * outerRim + 0.48 * waveCore) * (1.85 * pulseMul);
float3 fillGlow = baseCol * lerp(0.55, 0.85, isSelfDestruct);
float3 emissive = lerp(fillGlow, rimGlow, saturate(lineAlpha * 1.15));

return float4(emissive, alpha);
"""


def main() -> None:
    lib = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    me = u.MaterialEditingLibrary

    if lib.does_asset_exist(MAT_PATH):
        mat = u.load_asset(MAT_PATH)
    else:
        mat = tools.create_asset(MAT_NAME, DEST_DIR, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed to load/create {MAT_PATH}")

    me.delete_all_material_expressions(mat)
    for prop, val in {
        "blend_mode": u.BlendMode.BLEND_TRANSLUCENT,
        "shading_model": u.MaterialShadingModel.MSM_UNLIT,
        "two_sided": True,
        "disable_depth_test": False,
        "refraction_method": u.RefractionMode.RM_NONE,
    }.items():
        mat.set_editor_property(prop, val)

    def mk(cls, x, y, **props):
        n = me.create_material_expression(mat, cls, x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    inputs = {
        "UV": mk(u.MaterialExpressionTextureCoordinate, -900, -100),
        "Clock": mk(u.MaterialExpressionTime, -900, 40),
        "Progress": mk(
            u.MaterialExpressionScalarParameter,
            -900,
            180,
            parameter_name="FuseProgress",
            default_value=0.35,
            use_custom_primitive_data=True,
            primitive_data_index=0,
        ),
        "Urgency": mk(
            u.MaterialExpressionScalarParameter,
            -900,
            320,
            parameter_name="UrgencyTier",
            default_value=0.0,
            use_custom_primitive_data=True,
            primitive_data_index=1,
        ),
        "RadiusCM": mk(
            u.MaterialExpressionScalarParameter,
            -900,
            460,
            parameter_name="RadiusCM",
            default_value=300.0,
            use_custom_primitive_data=True,
            primitive_data_index=2,
        ),
    }

    custom = mk(
        u.MaterialExpressionCustom,
        -420,
        120,
        description="Cold Steel V2 Translucent Explosive Warning Zone",
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT4,
        code=HLSL_CODE.strip(),
    )
    pins = []
    for name in inputs:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", name)
        pins.append(ci)
    custom.set_editor_property("inputs", pins)
    for name, node in inputs.items():
        if not me.connect_material_expressions(node, "", custom, name):
            raise RuntimeError(f"Failed to connect custom input {name}")

    rgb = mk(u.MaterialExpressionComponentMask, -60, 40, r=True, g=True, b=True, a=False)
    alpha = mk(u.MaterialExpressionComponentMask, -60, 220, r=False, g=False, b=False, a=True)
    for mask in (rgb, alpha):
        if not me.connect_material_expressions(custom, "", mask, ""):
            raise RuntimeError("Failed to connect RGB/Alpha ComponentMask")

    me.connect_material_property(rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    me.connect_material_property(alpha, "", u.MaterialProperty.MP_OPACITY)

    me.recompile_material(mat)
    if not lib.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed to save {MAT_PATH}")

    stats = {}
    try:
        st = me.get_statistics(mat)
        stats = {
            "num_pixel_shader_instructions": int(st.num_pixel_shader_instructions),
            "num_samplers": int(st.num_samplers),
        }
    except Exception as exc:
        stats = {"stats_note": str(exc)}

    RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    receipt = {
        "material": mat.get_path_name(),
        "blend_mode": "BLEND_TRANSLUCENT",
        "shading_model": "MSM_UNLIT",
        "cpd_layout": {
            "0": "FuseProgress (0..1)",
            "1": "UrgencyTier (0.0=Bomb, 0.35=BellowSac, 1.0=SelfDestruct)",
            "2": "RadiusCM (cm)",
        },
        "stats": stats,
        "saved": True,
        "runtime_tested": False,
        "timestamp": time.time(),
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("EXPLOSIVE_WARNING_MAT_OK", json.dumps(receipt, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
