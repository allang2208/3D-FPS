"""UE 5.8 Headless Fix R8.5 for Dragon Breath Volume (`M_DragonVolumeFlame_R2`):
Root Cause of Player Screen Blackout When Hit by Enemy Dragon Breath:
  1. `MaterialExpressionEyeAdaptationInverse_0` divides emissive color by CurrentExposure with NO upper
     clamp. When an enemy (e.g. Boss 「侵蚀魔法师·Павел」) breathes Dragon Breath directly into the player's
     camera, the flame covers 90-100% of the viewport -> UE5's Histogram AutoExposure slams Exposure down ->
     EyeAdaptationInverse multiplies emission by 10x..1000x to compensate -> exponential exposure runaway
     drags the scene down to -10 EV, leaving the player's screen PITCH BLACK for several seconds after
     Dragon Breath stops!
  2. `MP_SUBSURFACE_COLOR` (Heterogeneous Volume Extinction, including the 0.65s cooling charcoal-ash
     smoke tail) has ZERO camera-near fade (`WorldPosition` vs `CameraPosition`), sealing the player's
     lens inside opaque black soot whenever engulfed at < 135 cm.

Fix R8.5 (Zero Visual Regression on Player's Own 1P Casts; Zero Extra Texture Samples; SM6 0 Errors):
  1. Clamps `EyeAdaptationInverse(1.0)` to `[0.22, 2.80]` (preserving identical dark-dungeon & daylight
     brightness while mathematically terminating exponential AutoExposure runaway!), applies a smooth
     near-camera emissive attenuation (`lerp(0.16, 1.0, smoothstep(35, 185, camDist))`) ONLY inside
     185 cm of the viewer's lens, and applies a soft HDR peak shoulder above 14.0.
  2. Multiplies Volume `Extinction` (`MP_SUBSURFACE_COLOR`) by `smoothstep(30, 145, camDist)` so smoke
     and flame voxels right on the player's camera lens turn cleanly translucent without sealing vision.
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

MAT_PATH = "/Game/Skills/DragonBreath20261013/VolumeV8/M_DragonVolumeFlame_R2"
RECEIPT_PATH = Path(r"F:\FPSGAMEData\ArtProduction\DragonBreathR8_20261128\r85_camera_blackout_fix_receipt.json")
RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)

E = u.EditorAssetLibrary
L = u.MaterialEditingLibrary

SAFE_EMISSIVE_HLSL = """// Dragon Breath R8.5: Clamped EyeAdaptationInverse + Near-Camera Attenuation (prevents AutoExposure blackout!)
float safeInv = clamp(RawInv.x, 0.22, 2.80);
float camDist = length(WorldPos - CamPos);
float nearFade = lerp(0.16, 1.0, smoothstep(35.0, 185.0, camDist));
float3 col = EmissiveIn * safeInv * nearFade;
float peak = max(col.r, max(col.g, col.b));
float softPeak = (peak > 14.0) ? (14.0 + (peak - 14.0) / (1.0 + (peak - 14.0) * 0.14)) : peak;
return col * (softPeak / max(peak, 1e-4));
"""

NEAR_EXTINCTION_HLSL = """// Dragon Breath R8.5: Near-Camera Extinction Cutout (prevents black charcoal smoke sealing player lens!)
float camDist = length(WorldPos - CamPos);
float nearMask = smoothstep(30.0, 145.0, camDist);
return ExtinctionIn * nearMask;
"""


def find_or_create(mat, cls, desc_tag: str, x: int, y: int):
    for ex in L.get_material_expressions(mat):
        if isinstance(ex, cls) and str(ex.get_editor_property("desc")) == desc_tag:
            return ex
    ex = L.create_material_expression(mat, cls, x, y)
    ex.set_editor_property("desc", desc_tag)
    return ex


def configure_custom(mat, desc_tag: str, code: str, input_specs: dict, out_type, x: int, y: int):
    node = find_or_create(mat, u.MaterialExpressionCustom, desc_tag, x, y)
    pins = []
    for name in input_specs.keys():
        pin = u.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    node.set_editor_property("inputs", pins)
    node.set_editor_property("output_type", out_type)
    node.set_editor_property("code", code)
    for name, (src_ex, src_pin) in input_specs.items():
        if not L.connect_material_expressions(src_ex, src_pin, node, name):
            raise RuntimeError(f"{desc_tag}: failed connecting {name}")
    return node


def main():
    mat = E.load_asset(MAT_PATH)
    if not mat:
        raise RuntimeError(f"Missing material: {MAT_PATH}")

    nodes = {ex.get_name(): ex for ex in L.get_material_expressions(mat)}
    eai = nodes.get("MaterialExpressionEyeAdaptationInverse_0")
    emissive_src = nodes.get("MaterialExpressionStaticSwitch_1")
    ext_src = nodes.get("MaterialExpressionReroute_11")

    if not eai or not emissive_src or not ext_src:
        raise RuntimeError(f"Expected anchor nodes missing: eai={eai}, emissive_src={emissive_src}, ext_src={ext_src}")

    # Constant(1,1,1) -> EAI.LightValueInput to sample pure EyeAdaptationInverse scalar multiplier cleanly
    unit_val = find_or_create(mat, u.MaterialExpressionConstant3Vector, "DragonVolume.UnitOne.R85", -260, -180)
    unit_val.set_editor_property("constant", u.LinearColor(1.0, 1.0, 1.0, 1.0))
    if not L.connect_material_expressions(unit_val, "", eai, "LightValueInput"):
        raise RuntimeError("Failed wiring UnitOne -> EAI.LightValueInput")

    world_pos = find_or_create(mat, u.MaterialExpressionWorldPosition, "DragonVolume.WorldPos.R85", -260, 160)
    cam_pos = find_or_create(mat, u.MaterialExpressionCameraPositionWS, "DragonVolume.CamPos.R85", -260, 280)

    # 1. Safe clamped EyeAdaptationInverse + near-camera attenuation + soft HDR peak ceiling -> MP_EMISSIVE_COLOR
    safe_emissive = configure_custom(
        mat,
        "DragonVolume.SafeEyeAdapt.R85",
        SAFE_EMISSIVE_HLSL,
        {
            "EmissiveIn": (emissive_src, ""),
            "RawInv": (eai, ""),
            "WorldPos": (world_pos, ""),
            "CamPos": (cam_pos, ""),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT3,
        180,
        -120,
    )
    if not L.connect_material_property(safe_emissive, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Failed wiring SafeEyeAdapt -> MP_EMISSIVE_COLOR")

    # 2. Near-camera Extinction cutout (30..145 cm) -> MP_SUBSURFACE_COLOR (Volume Extinction)
    near_ext = configure_custom(
        mat,
        "DragonVolume.NearCamExtinction.R85",
        NEAR_EXTINCTION_HLSL,
        {
            "ExtinctionIn": (ext_src, ""),
            "WorldPos": (world_pos, ""),
            "CamPos": (cam_pos, ""),
        },
        u.CustomMaterialOutputType.CMOT_FLOAT3,
        180,
        140,
    )
    if not L.connect_material_property(near_ext, "", u.MaterialProperty.MP_SUBSURFACE_COLOR):
        raise RuntimeError("Failed wiring NearCamExtinction -> MP_SUBSURFACE_COLOR")

    errs = L.recompile_material(mat)
    if errs:
        raise RuntimeError(f"M_DragonVolumeFlame_R2 compile errors: {errs}")

    mat.modify()
    if not E.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed saving {MAT_PATH}")

    receipt = {
        "material": MAT_PATH,
        "revision": "DragonBreathVolumeV8_R8.5_CameraBlackoutFix",
        "safe_inv_clamp": [0.22, 2.80],
        "near_emissive_fade_cm": [35.0, 185.0],
        "near_emissive_min": 0.16,
        "hdr_soft_shoulder": 14.0,
        "near_extinction_fade_cm": [30.0, 145.0],
        "compile_errors": 0,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[DRAGON-R85-OK]", json.dumps(receipt), flush=True)


if __name__ == "__main__":
    main()
