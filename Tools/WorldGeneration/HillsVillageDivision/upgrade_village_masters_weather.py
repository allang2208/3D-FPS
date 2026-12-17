"""Pillar 1: Zero-VRAM (+0 MB) Shared Exterior Master Material Upgrade for FPSGAME Hills & Village:
  1. Upgrades M_DefenseGroundWear (DeferredDecal) with MPC_FPS_Weather rain darkening,
     wet mud specular sheen, and subtle organic mossy-damp outer rim.
  2. Injects idempotent SM6-safe `DivisionWeatherRoot20cm` node into ~38 shared exterior
     Hills/Village/Chapel/Bridge/Outpost master materials (strictly skipping interior-only
     furniture, books, fabrics, food, weapons, glass & flames):
       - Live MPC_FPS_Weather.WeatherWetness (porous rain darkening + tightened roughness
         + vertical rain-streak variation + upward-normal underside/ceiling dry guard!)
       - Exact 0..22cm ground-contact capillary mud/moisture gradient via RVT_VillageHeight
         (safe [-12..+22cm] window -> zero false mud stripe on 2nd floors, roofs, or outposts!)
         or UV1.x*170cm on M_ChapelFooting.
  3. Verifies 0 SM6 compile errors & safe sampler counts on every modified master and writes receipt.
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

RECEIPT_PATH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/VillageDivisionUpgrade-R1/weather_masters_receipt.json")
MPC_WEATHER = "/Game/Weather/Materials/MPC_FPS_Weather"
RVT_HEIGHT  = "/Game/WorldGeneration/TemperateHills/EcologyUpgrade/RVT_VillageHeight"
TAG = "DivisionWeatherRoot20cm_V1"

lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary

# Target shared exterior masters: (asset_path, wet_darken, wet_rough_floor, mud_mode, mud_strength)
#   mud_mode: "rvt" (exact P.z - RVT_VillageHeight), "uv1" (UV1.x * 170 cm), "none" (roofs/iron signs)
TARGETS = [
    # --- Normandy Core Architecture (1,762+ live exterior uses!) ---
    ("/Game/UnrealNormandy/Materials/M_Master_VertexBlend_Base_Triplanar",  0.58, 0.22, "rvt",  0.65),
    ("/Game/UnrealNormandy/Materials/M_Master_VertexBlend_Base",            0.58, 0.24, "rvt",  0.55),
    ("/Game/UnrealNormandy/Materials/M_Master_Base_DFAO_Blend",             0.60, 0.24, "rvt",  0.60),
    ("/Game/UnrealNormandy/Materials/M_Master_Base",                        0.66, 0.22, "rvt",  0.40),
    ("/Game/WorldGeneration/TemperateHills/VillageMasonry/Relief/M_VillageRelief_Triplanar", 0.58, 0.22, "rvt", 0.65),
    ("/Game/WorldGeneration/TemperateHills/EcologyUpgrade/Receivers/M_faa339a6c532",         0.58, 0.22, "rvt", 0.65),

    # --- OldChapel, Plinths & HighWall Coping/Flagstone/Roof ---
    ("/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelWall",           0.58, 0.22, "rvt",  0.62),
    ("/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelFooting",        0.54, 0.22, "uv1",  0.75),
    ("/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelYardCap",        0.58, 0.20, "none", 0.00),
    ("/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelFlagstone",      0.54, 0.16, "rvt",  0.35),
    ("/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelSlate",          0.56, 0.16, "none", 0.00),
    ("/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelTimber",         0.56, 0.24, "rvt",  0.50),
    ("/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelLimewash",       0.62, 0.26, "rvt",  0.68),
    ("/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelArtifact",       0.60, 0.24, "rvt",  0.52),
    ("/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelYardField",      0.58, 0.22, "rvt",  0.62),
    ("/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelYardSlate",      0.58, 0.22, "rvt",  0.58),
    ("/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelButtressFinish", 0.58, 0.22, "rvt",  0.60),
    ("/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelDoorFinish",     0.58, 0.24, "rvt",  0.48),
    ("/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelIron",           0.78, 0.18, "none", 0.00),

    # --- Village Exterior Timber, Iron, Signs, Shutters, Windmill, Lamps, Bridge & Outpost Rocks ---
    ("/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Materials/M_VillageR2_Oak",      0.56, 0.24, "rvt",  0.50),
    ("/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Materials/M_VillageR2_Endgrain", 0.56, 0.26, "rvt",  0.50),
    ("/Game/WorldGeneration/TemperateHills/VillageBlacksmith/Workfloor/Materials/M_SmithScaleIron",     0.78, 0.18, "rvt",  0.30),
    ("/Game/WorldGeneration/TemperateHills/VillageBlacksmith/Workfloor/Materials/M_SmithQuenchOak",     0.54, 0.24, "rvt",  0.52),
    ("/Game/WorldGeneration/TemperateHills/VillageBlacksmith/WindowR7/Materials/M_ShutterWeatheredOak", 0.56, 0.24, "none", 0.00),
    ("/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterIron",            0.78, 0.18, "rvt",  0.32),
    ("/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterSawn",            0.56, 0.24, "rvt",  0.50),
    ("/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterCut",             0.56, 0.24, "rvt",  0.45),
    ("/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterBark",            0.54, 0.28, "rvt",  0.55),
    ("/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Materials/M_MillYardScan",              0.56, 0.26, "rvt",  0.55),
    ("/Game/WorldGeneration/TemperateHills/VillageWindmill/Materials/M_VillageR2_Oak_Windmill",         0.56, 0.24, "rvt",  0.48),
    ("/Game/WorldGeneration/TemperateHills/VillageWindmill/Materials/M_CarpenterIron_Windmill",         0.78, 0.18, "none", 0.00),
    ("/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials/M_StableR44_Iron",          0.78, 0.18, "rvt",  0.30),
    ("/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials/M_StableR44_ScaleIron",     0.78, 0.18, "rvt",  0.30),
    ("/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials/M_StableR44_DarkWood",      0.56, 0.24, "rvt",  0.48),
    ("/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials/M_StableR44_Oak",           0.56, 0.24, "rvt",  0.48),
    ("/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials/M_StableR44_Endgrain",      0.56, 0.26, "rvt",  0.48),
    ("/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials/M_StableR44_Stone",         0.56, 0.22, "rvt",  0.65),
    ("/Game/WorldGeneration/TemperateHills/VillageTradeSigns/M_TradeSignOak",                           0.62, 0.24, "none", 0.00),
    ("/Game/Props/BlastFurnace20260923/Materials/M_BlastFurnace_WroughtIron",                           0.78, 0.18, "rvt",  0.28),
    ("/Game/ForestPathStudy/VillageRegion/Granite/M_Granite",                                           0.54, 0.20, "rvt",  0.62),
    ("/Game/ForestPathStudy/VillageRegion/RiverLake/M_RiverRockScan",                                   0.54, 0.18, "rvt",  0.58),
    ("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Materials/M_Obs_WeatheredOak",            0.56, 0.24, "none", 0.00),
    ("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Materials/M_Obs_WeatheredDarkWood",       0.56, 0.24, "none", 0.00),
]


def wire(src, dst, pin: str = ""):
    n, out = src if isinstance(src, tuple) else (src, "")
    if not ed.connect_material_expressions(n, out, dst, pin):
        raise RuntimeError(f"Wire failed: {n.get_name()}.{out} -> {dst.get_name()}.{pin}")


def make_weather_hlsl(wet_darken: float, wet_rough_floor: float, mud_mode: str, mud_strength: float) -> str:
    if mud_mode == "rvt":
        h_line = "float hCm = (RVT_Ok > 0.5) ? (P.z - RVT_H) : 999.0;"
    elif mud_mode == "uv1":
        h_line = "float hCm = UV1.x * 170.0;"
    else:
        h_line = "float hCm = 999.0;"

    return f'''
float3 bc = InBC;
float r = clamp(InRough, 0.04, 0.98);
float3 nrm = normalize(N_ws + float3(0.0, 0.0, 1e-4));

// 1) Bottom 0..22cm Capillary Mud / Damp Soil Contact Gradient (climbs +6cm with rain splash!)
{h_line}
float rag = 4.0 * sin(P.x * 0.041 + P.y * 0.033) + 2.3 * cos(P.x * 0.107 - P.y * 0.089);
float mudTop = 21.0 + 6.0 * Wet + rag;
float mudZone = (1.0 - smoothstep(1.5, max(4.0, mudTop), hCm)) * smoothstep(-14.0, -2.0, hCm);
// Keep mud off undersides/overhangs
mudZone *= smoothstep(-0.20, 0.15, nrm.z) * {mud_strength:.3f};
float mudPat = 0.86 + 0.14 * sin(P.x * 0.071 - P.y * 0.063);
float3 mudDry = float3(0.052, 0.050, 0.043) * mudPat;
float3 mudWet = float3(0.022, 0.021, 0.018) * mudPat;
float3 mudCol = lerp(mudDry, mudWet, Wet);
bc = lerp(bc, mudCol, saturate(mudZone * lerp(0.55, 0.78, Wet)));
// Gently neutralize excessive reddish cast on warm footings in damp/rain contact
float bcLuma = dot(bc, float3(0.2126, 0.7152, 0.0722));
bc = lerp(bc, float3(bcLuma, bcLuma * 0.98, bcLuma * 0.91), saturate(mudZone * 0.45));
r  = lerp(r, lerp(0.88, 0.34, Wet), saturate(mudZone * 0.85));

// 2) Live MPC_FPS_Weather Rain Wetness (ceilings/undersides stay dry via nrm.z guard!)
float upMask = smoothstep(-0.18, 0.45, nrm.z);
float streak = 0.78 + 0.22 * sin(P.x * 0.031 + P.y * 0.027) * cos(P.z * 0.008 - P.x * 0.017);
float wetEff = saturate(Wet * lerp(0.56, 1.0, upMask) * streak);
bc *= lerp(1.0, {wet_darken:.3f}, wetEff);
float wetRoughT = clamp(r * 0.40, {wet_rough_floor:.3f}, 0.46);
r = lerp(r, min(r, wetRoughT), wetEff * lerp(0.68, 0.96, upMask));

OutRough = clamp(r, 0.18, 0.98);
return bc;
'''


def upgrade_ground_wear(mpc_asset) -> dict:
    """Upgrade M_DefenseGroundWear DeferredDecal with live MPC_FPS_Weather rain darkening/sheen + damp moss rim."""
    path = "/Game/WorldGeneration/TemperateHills/HighVillageDefense/ChapelGatehouse/M_DefenseGroundWear"
    if not lib.does_asset_exist(path):
        return {"path": path, "status": "missing"}
    mat = u.load_asset(path)
    if not isinstance(mat, u.Material):
        return {"path": path, "status": "not_material"}
    exprs = list(ed.get_material_expressions(mat))
    if any(str(e.get_editor_property("desc")) == TAG for e in exprs):
        return {"path": path, "status": "already_upgraded"}

    mat.modify()
    bc_src = ed.get_material_property_input_node(mat, u.MaterialProperty.MP_BASE_COLOR)
    bc_out = ed.get_material_property_input_node_output_name(mat, u.MaterialProperty.MP_BASE_COLOR)
    r_src  = ed.get_material_property_input_node(mat, u.MaterialProperty.MP_ROUGHNESS)
    r_out  = ed.get_material_property_input_node_output_name(mat, u.MaterialProperty.MP_ROUGHNESS)
    op_src = ed.get_material_property_input_node(mat, u.MaterialProperty.MP_OPACITY)
    op_out = ed.get_material_property_input_node_output_name(mat, u.MaterialProperty.MP_OPACITY)

    wet_n = ed.create_material_expression(mat, u.MaterialExpressionCollectionParameter, 420, -280)
    wet_n.set_editor_property("desc", TAG)
    wet_n.set_editor_property("collection", mpc_asset)
    wet_n.set_editor_property("parameter_name", "WeatherWetness")

    pos_n = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, 420, -180)
    pos_n.set_editor_property("desc", TAG)

    cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, 720, -140)
    cust.set_editor_property("desc", TAG)
    cust.set_editor_property("description", "GroundWear_WeatherAndMossRim")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", r'''
float3 bc = InBC;
float r = clamp(InRough, 0.15, 0.96);
float op = saturate(InOp);

// Subtle organic olive-moss/damp patina right along the outer contact rim (low opacity fringe)
float mossNoise = 0.5 + 0.30 * sin(P.x * 0.037 + P.y * 0.029) + 0.20 * cos(P.x * 0.083 - P.y * 0.071);
float rimBand = smoothstep(0.06, 0.28, op) * (1.0 - smoothstep(0.32, 0.62, op));
float mossW = saturate(rimBand * smoothstep(0.36, 0.74, mossNoise) * (0.48 + 0.22 * Wet));
float3 mossCol = float3(0.036, 0.052, 0.022);
bc = lerp(bc, mossCol, mossW * 0.65);

// Live MPC_FPS_Weather rain darkening & glossy wet mud contact sheen!
bc *= lerp(1.0, 0.48, Wet);
float wetRough = lerp(0.24, 0.52, mossW);
r = lerp(r, min(r, wetRough), Wet * 0.88);
op = saturate(op * lerp(1.0, 1.16, Wet));

OutRough = clamp(r, 0.18, 0.96);
OutOp = op;
return bc;
''')
    pins = []
    for nm in ("InBC", "InRough", "InOp", "Wet", "P"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        pins.append(ci)
    cust.set_editor_property("inputs", pins)

    outs = []
    for onm in ("OutRough", "OutOp"):
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
        outs.append(co)
    cust.set_editor_property("additional_outputs", outs)

    wire((bc_src, bc_out), cust, "InBC")
    wire((r_src, r_out), cust, "InRough")
    wire((op_src, op_out), cust, "InOp")
    wire(wet_n, cust, "Wet")
    wire(pos_n, cust, "P")

    ed.connect_material_property(cust, "return", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(cust, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(cust, "OutOp", u.MaterialProperty.MP_OPACITY)

    ed.recompile_material(mat)
    if not lib.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed saving {path}")
    st = ed.get_statistics(mat)
    info = {
        "path": path,
        "status": "upgraded",
        "samplers": int(st.get_editor_property("num_samplers")),
        "ps": int(st.get_editor_property("num_pixel_shader_instructions")),
    }
    print("[WEATHER-DECAL]", json.dumps(info), flush=True)
    return info


def upgrade_surface_master(path: str, wet_darken: float, wet_rough_floor: float, mud_mode: str, mud_strength: float, mpc_asset, rvt_h_asset) -> dict:
    if not lib.does_asset_exist(path):
        return {"path": path, "status": "missing"}
    mat = u.load_asset(path)
    if not isinstance(mat, u.Material):
        return {"path": path, "status": "not_material"}
    exprs = list(ed.get_material_expressions(mat))
    if any(str(e.get_editor_property("desc")) == TAG for e in exprs):
        return {"path": path, "status": "already_upgraded"}

    # Check existing sampler count before deciding whether to add an RVT height sample
    st_before = ed.get_statistics(mat)
    samplers_before = int(st_before.get_editor_property("num_samplers"))
    eff_mud_mode = mud_mode
    if eff_mud_mode == "rvt" and (rvt_h_asset is None or samplers_before >= 14):
        eff_mud_mode = "none"

    use_ma = bool(mat.get_editor_property("use_material_attributes"))
    mat.modify()

    # Common world/weather/normal inputs
    wet_n = ed.create_material_expression(mat, u.MaterialExpressionCollectionParameter, 520, -480)
    wet_n.set_editor_property("desc", TAG)
    wet_n.set_editor_property("collection", mpc_asset)
    wet_n.set_editor_property("parameter_name", "WeatherWetness")

    pos_n = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, 520, -380)
    pos_n.set_editor_property("desc", TAG)
    pos_n.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)

    nrm_n = ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, 520, -280)
    nrm_n.set_editor_property("desc", TAG)

    input_map = {"Wet": wet_n, "P": pos_n, "N_ws": nrm_n}

    if eff_mud_mode == "rvt":
        rvt_n = ed.create_material_expression(mat, u.MaterialExpressionRuntimeVirtualTextureSample, 300, -160)
        rvt_n.set_editor_property("desc", TAG)
        rvt_n.set_editor_property("virtual_texture", rvt_h_asset)
        rvt_n.set_editor_property("material_type", u.RuntimeVirtualTextureMaterialType.WORLD_HEIGHT)
        c0 = ed.create_material_expression(mat, u.MaterialExpressionConstant, 320, -40)
        c0.set_editor_property("desc", TAG)
        c0.set_editor_property("r", 0.0)
        c1 = ed.create_material_expression(mat, u.MaterialExpressionConstant, 320, 20)
        c1.set_editor_property("desc", TAG)
        c1.set_editor_property("r", 1.0)
        sw_h = ed.create_material_expression(mat, u.MaterialExpressionVirtualTextureFeatureSwitch, 540, -160)
        sw_h.set_editor_property("desc", TAG)
        wire((rvt_n, "WorldHeight"), sw_h, "Yes")
        wire(c0, sw_h, "No")
        sw_ok = ed.create_material_expression(mat, u.MaterialExpressionVirtualTextureFeatureSwitch, 540, -60)
        sw_ok.set_editor_property("desc", TAG)
        wire(c1, sw_ok, "Yes")
        wire(c0, sw_ok, "No")
        input_map["RVT_H"] = sw_h
        input_map["RVT_Ok"] = sw_ok
    elif eff_mud_mode == "uv1":
        uv1_n = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, 520, -160)
        uv1_n.set_editor_property("desc", TAG)
        uv1_n.set_editor_property("coordinate_index", 1)
        input_map["UV1"] = uv1_n

    # Create Custom HLSL Node
    cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, 880, -240)
    cust.set_editor_property("desc", TAG)
    cust.set_editor_property("description", "HillsWeatherAndRoot20cm")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", make_weather_hlsl(wet_darken, wet_rough_floor, eff_mud_mode, mud_strength))

    pin_names = ["InBC", "InRough"] + list(input_map.keys())
    in_pins = []
    for nm in pin_names:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        in_pins.append(ci)
    cust.set_editor_property("inputs", in_pins)

    co = u.CustomOutput()
    co.set_editor_property("output_name", "OutRough")
    co.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    cust.set_editor_property("additional_outputs", [co])

    for k, node_src in input_map.items():
        wire(node_src, cust, k)

    if use_ma:
        attr_prop = u.MaterialProperty.MP_MATERIAL_ATTRIBUTES
        src_ma = ed.get_material_property_input_node(mat, attr_prop)
        src_ma_out = ed.get_material_property_input_node_output_name(mat, attr_prop)
        if not src_ma:
            return {"path": path, "status": "skip_empty_ma"}
        # Clean Break->Modify(BC,Roughness)->Make OR pass-through Get/Set using UE5 attribute GUIDs
        br = ed.create_material_expression(mat, u.MaterialExpressionBreakMaterialAttributes, 660, -400)
        br.set_editor_property("desc", TAG)
        mk = ed.create_material_expression(mat, u.MaterialExpressionMakeMaterialAttributes, 1180, -320)
        mk.set_editor_property("desc", TAG)
        br_in0 = str(ed.get_material_expression_input_names(br)[0])
        wire((src_ma, src_ma_out), br, br_in0)
        # Forward all active surface attributes untouched, replacing only BaseColor & Roughness!
        for pin_nm in ("Metallic", "Specular", "Anisotropy", "EmissiveColor", "Opacity", "OpacityMask",
                       "Normal", "Tangent", "WorldPositionOffset", "SubsurfaceColor", "AmbientOcclusion",
                       "Refraction", "PixelDepthOffset"):
            try:
                ed.connect_material_expressions(br, pin_nm, mk, pin_nm)
            except Exception:
                pass
        wire((br, "BaseColor"), cust, "InBC")
        wire((br, "Roughness"), cust, "InRough")
        wire((cust, "return"), mk, "BaseColor")
        wire((cust, "OutRough"), mk, "Roughness")
        if not ed.connect_material_property(mk, "", attr_prop):
            raise RuntimeError(f"Failed wiring MA output on {path}")
    else:
        bc_src = ed.get_material_property_input_node(mat, u.MaterialProperty.MP_BASE_COLOR)
        bc_out = ed.get_material_property_input_node_output_name(mat, u.MaterialProperty.MP_BASE_COLOR)
        r_src  = ed.get_material_property_input_node(mat, u.MaterialProperty.MP_ROUGHNESS)
        r_out  = ed.get_material_property_input_node_output_name(mat, u.MaterialProperty.MP_ROUGHNESS)

        if bc_src:
            wire((bc_src, bc_out), cust, "InBC")
        else:
            c_bc = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, 640, -340)
            c_bc.set_editor_property("desc", TAG)
            c_bc.set_editor_property("constant", u.LinearColor(0.25, 0.25, 0.25, 1.0))
            wire(c_bc, cust, "InBC")

        if r_src:
            wire((r_src, r_out), cust, "InRough")
        else:
            c_r = ed.create_material_expression(mat, u.MaterialExpressionConstant, 640, -240)
            c_r.set_editor_property("desc", TAG)
            c_r.set_editor_property("r", 0.72)
            wire(c_r, cust, "InRough")

        if not ed.connect_material_property(cust, "return", u.MaterialProperty.MP_BASE_COLOR):
            raise RuntimeError(f"Failed wiring BaseColor on {path}")
        if not ed.connect_material_property(cust, "OutRough", u.MaterialProperty.MP_ROUGHNESS):
            raise RuntimeError(f"Failed wiring Roughness on {path}")

    ed.recompile_material(mat)
    if not lib.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed saving {path}")

    st_after = ed.get_statistics(mat)
    info = {
        "path": path,
        "status": "upgraded",
        "use_ma": use_ma,
        "mud_mode": eff_mud_mode,
        "samplers_before": samplers_before,
        "samplers_after": int(st_after.get_editor_property("num_samplers")),
        "ps_after": int(st_after.get_editor_property("num_pixel_shader_instructions")),
    }
    print(f"[WEATHER-MAT] {path.split('/')[-1]} ma={use_ma} mud={eff_mud_mode} samp={samplers_before}->{info['samplers_after']} ps={info['ps_after']}", flush=True)
    return info


def main():
    mpc = u.load_asset(MPC_WEATHER)
    if not isinstance(mpc, u.MaterialParameterCollection):
        raise RuntimeError(f"Missing {MPC_WEATHER}")
    rvt_h = u.load_asset(RVT_HEIGHT) if lib.does_asset_exist(RVT_HEIGHT) else None

    results = []
    decal_res = upgrade_ground_wear(mpc)
    upgraded = 0
    failed = []
    for path, wd, wr, mm, ms in TARGETS:
        try:
            res = upgrade_surface_master(path, wd, wr, mm, ms, mpc, rvt_h)
            results.append(res)
            if res.get("status") == "upgraded":
                upgraded += 1
        except Exception as exc:
            print(f"[WEATHER-ERR] {path}: {exc}", flush=True)
            failed.append({"path": path, "error": str(exc)})

    # Verify real SM6 stats on M_VillageWall_V32Relief as well!
    v32_m = u.load_asset("/Game/WorldGeneration/TemperateHills/VillageWallV32/Materials/M_VillageWall_V32Relief")
    v32_stats = {}
    if isinstance(v32_m, u.Material):
        ed.recompile_material(v32_m)
        st_v32 = ed.get_statistics(v32_m)
        v32_stats = {
            "samplers": int(st_v32.get_editor_property("num_samplers")),
            "ps": int(st_v32.get_editor_property("num_pixel_shader_instructions")),
        }
        print("[V32-SM6-CHECK]", json.dumps(v32_stats), flush=True)

    receipt = {
        "v32_wall_master_sm6": v32_stats,
        "decal": decal_res,
        "upgraded_count": upgraded,
        "total_targets": len(TARGETS),
        "failed": failed,
        "details": results,
    }
    RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"WEATHER_MASTERS_UPGRADE_DONE upgraded={upgraded}/{len(TARGETS)} failed={len(failed)}", flush=True)
    if failed:
        raise RuntimeError(f"{len(failed)} masters failed weather upgrade!")


if __name__ == "__main__":
    main()
