"""Headless UE 5.8 Tavern & Village Performance Recovery Script (PerfR2).

Addresses every shader/HWRT/PSO-stall regression found in live FPSGAME.log & VillageTavern scan:
  1. Verifies the 5 Tavern-interior-shared masters restored from immutable pre-RVT backup
     (M_ChapelTimber, M_VillageR2_Oak, M_CarpenterSawn, M_CarpenterCut, M_CarpenterIron)
     have zero RVT_VillageHeight lookups and proper Nanite/ISM usage flags.
  2. Gates RVT_VillageHeight + Custom HLSL behind MaterialExpressionRayTracingQualitySwitch
     and `#if PIXELSHADER && !RAYHITGROUPSHADER` on ALL remaining 38 outdoor upgraded masters
     (especially the 4 Normandy building masters used on 1,762+ exterior meshes) so Lumen HWRT
     closest-hit shaders do ZERO RVT fetches and ZERO weather/mud trig ALU.
  3. Optimizes M_VillageWall_V32Relief (176 yard walls outside Tavern windows):
     - RayTracingQualitySwitchReplace on RVT_H / RVT_Valid
     - 1-sample fast HWRT path (instead of 5 samples)
     - Tighter POM distance fade (800..1700 cm vs 1200..2800 cm) & 12 coarse steps (vs 16)
  4. Patches missing used_with_instanced_static_meshes / used_with_nanite usage flags caught
     causing live startup recompiles & 100ms PSO stalls in Saved/Logs/FPSGAME.log.
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

RECEIPT_PATH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/VillageLayoutV2-R1/tavern_perf_r2_receipt.json")
WEATHER_TAG = "DivisionWeatherRoot20cm_V1"
RT_TAG = "TavernPerfR2_RTGuard"

LIB = u.EditorAssetLibrary
ED = u.MaterialEditingLibrary

# 5 masters shared by 94+ Tavern interior meshes (restored to clean pre-RVT state prior to script!)
TAVERN_SHARED_MASTERS = [
    "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelTimber",
    "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Materials/M_VillageR2_Oak",
    "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterSawn",
    "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterCut",
    "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterIron",
]

# Remaining 38 outdoor upgraded masters -> add RayTracingQualitySwitchReplace on RVT + HWRT HLSL guard!
OUTDOOR_WEATHER_MASTERS = [
    "/Game/UnrealNormandy/Materials/M_Master_VertexBlend_Base_Triplanar",
    "/Game/UnrealNormandy/Materials/M_Master_VertexBlend_Base",
    "/Game/UnrealNormandy/Materials/M_Master_Base_DFAO_Blend",
    "/Game/UnrealNormandy/Materials/M_Master_Base",
    "/Game/WorldGeneration/TemperateHills/VillageMasonry/Relief/M_VillageRelief_Triplanar",
    "/Game/WorldGeneration/TemperateHills/EcologyUpgrade/Receivers/M_faa339a6c532",
    "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelWall",
    "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelFooting",
    "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelYardCap",
    "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelFlagstone",
    "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelSlate",
    "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelLimewash",
    "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelArtifact",
    "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelYardField",
    "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelYardSlate",
    "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelButtressFinish",
    "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelDoorFinish",
    "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelIron",
    "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Materials/M_VillageR2_Endgrain",
    "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/Workfloor/Materials/M_SmithScaleIron",
    "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/Workfloor/Materials/M_SmithQuenchOak",
    "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/WindowR7/Materials/M_ShutterWeatheredOak",
    "/Game/WorldGeneration/TemperateHills/VillageCarpenter/Props/Surfaces/M_CarpenterBark",
    "/Game/WorldGeneration/TemperateHills/VillageWindmill/Yard/Materials/M_MillYardScan",
    "/Game/WorldGeneration/TemperateHills/VillageWindmill/Materials/M_VillageR2_Oak_Windmill",
    "/Game/WorldGeneration/TemperateHills/VillageWindmill/Materials/M_CarpenterIron_Windmill",
    "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials/M_StableR44_Iron",
    "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials/M_StableR44_ScaleIron",
    "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials/M_StableR44_DarkWood",
    "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials/M_StableR44_Oak",
    "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials/M_StableR44_Endgrain",
    "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials/M_StableR44_Stone",
    "/Game/WorldGeneration/TemperateHills/VillageTradeSigns/M_TradeSignOak",
    "/Game/Props/BlastFurnace20260923/Materials/M_BlastFurnace_WroughtIron",
    "/Game/ForestPathStudy/VillageRegion/Granite/M_Granite",
    "/Game/ForestPathStudy/VillageRegion/RiverLake/M_RiverRockScan",
    "/Game/ForestPathStudy/VillageRegion/MountainObservatory/Materials/M_Obs_WeatheredOak",
    "/Game/ForestPathStudy/VillageRegion/MountainObservatory/Materials/M_Obs_WeatheredDarkWood",
]

WALL_V32_MASTER = "/Game/WorldGeneration/TemperateHills/VillageWallV32/Materials/M_VillageWall_V32Relief"

# Live FPSGAME.log missing usage flags -> caused startup recompiles & 100ms PSO stalls!
PATCH_ISM_ASSETS = [
    "/Game/Building/GunWorkbenchApproved20261006/Materials/M_GWDesign_AmmoMetal",
    "/Game/Dungeons/AtmosphereV2/RoomInteriors/Materials/M_Room_Canvas",
    "/Game/Dungeons/AtmosphereV2/RoomInteriors/Materials/M_Room_RedPaint",
    "/Game/Dungeons/AtmosphereV2/RoomInteriors/Materials/M_Room_YellowPaint",
]

PATCH_NANITE_ASSETS = [
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/M_RoadGravelScan",
    "/Game/ForestPathStudy/VillageRegion/Quarry/Materials/FloorDressing/MI_QuarryFloor_Gravel_gravel_01",
    "/Game/ForestPathStudy/VillageRegion/DistantHorizon/M_Horizon_AlpineAuto",
    "/Game/Building/CookingWorkbench20261207/Materials/M_CookingWorkbench_StoveEmber",
    "/Game/Items/WildlifeLoot20261207/Materials/M_RoastedLargeSteak",
    "/Game/Props/Crops/V3/Materials/M_Crops_Leaf",
    "/Game/Props/Crops/V3/Materials/M_Crops_Stem",
    "/Game/Props/Crops/V3/Materials/M_Crops_CarrotRoot",
]


def save(obj):
    if not LIB.save_loaded_asset(obj, False):
        raise RuntimeError(f"Failed saving asset: {obj.get_path_name()}")


def resolve_master(asset_path: str):
    if not LIB.does_asset_exist(asset_path):
        return None
    obj = u.load_asset(asset_path)
    while isinstance(obj, u.MaterialInstance):
        obj = obj.get_editor_property("parent")
    return obj if isinstance(obj, u.Material) else None


def wire(src, dst, pin: str = ""):
    n, out = src if isinstance(src, tuple) else (src, "")
    if not ED.connect_material_expressions(n, out, dst, pin):
        raise RuntimeError(f"Wire failed: {n.get_name()}.{out} -> {dst.get_name()}.{pin}")


def optimize_outdoor_weather_master(path: str) -> dict:
    """Gate RVT_VillageHeight & Custom HLSL behind RayTracingQualitySwitchReplace + !RAYHITGROUPSHADER."""
    if not LIB.does_asset_exist(path):
        return {"path": path, "status": "missing"}
    mat = u.load_asset(path)
    if not isinstance(mat, u.Material):
        return {"path": path, "status": "not_material"}

    exprs = list(ed_exprs := ED.get_material_expressions(mat))
    if any(str(e.get_editor_property("desc")) == RT_TAG for e in exprs):
        return {"path": path, "status": "already_guarded"}

    tag_exprs = [e for e in exprs if str(e.get_editor_property("desc")) == WEATHER_TAG]
    custs = [e for e in tag_exprs if isinstance(e, u.MaterialExpressionCustom)]
    if not custs:
        return {"path": path, "status": "no_weather_node"}

    cust = custs[0]
    code = str(cust.get_editor_property("code"))
    changed = False
    mat.modify()

    # 1) Wrap Custom HLSL body in #if PIXELSHADER && !RAYHITGROUPSHADER so HWRT compiles out all rain/mud/RVT ALU!
    if "RAYHITGROUPSHADER" not in code:
        guarded = (
            "#if PIXELSHADER && !RAYHITGROUPSHADER\n"
            + code.strip()
            + "\n#else\nOutRough = clamp(InRough, 0.18, 0.98);\nreturn InBC;\n#endif\n"
        )
        cust.set_editor_property("code", guarded)
        changed = True

    # 2) If RVT switches exist, interpose MaterialExpressionRayTracingQualitySwitch (Normal=sw, RayTraced=c0)
    vt_switches = [e for e in tag_exprs if isinstance(e, u.MaterialExpressionVirtualTextureFeatureSwitch)]
    consts = [e for e in tag_exprs if isinstance(e, u.MaterialExpressionConstant)]
    c0_list = [c for c in consts if abs(float(c.get_editor_property("r"))) < 1e-4]
    rvt_gated = False
    if len(vt_switches) >= 2 and c0_list:
        c0 = c0_list[0]
        # Identify sw_h (created at y=-160) vs sw_ok (created at y=-60) by material_expression_editor_y
        vt_sorted = sorted(vt_switches, key=lambda n: int(n.get_editor_property("material_expression_editor_y")))
        sw_h, sw_ok = vt_sorted[0], vt_sorted[1]
        rt_h = ED.create_material_expression(mat, u.MaterialExpressionRayTracingQualitySwitch, 700, -160)
        rt_h.set_editor_property("desc", RT_TAG)
        rt_pins = [str(p) for p in ED.get_material_expression_input_names(rt_h)]
        wire(sw_h, rt_h, rt_pins[0])
        wire(c0, rt_h, rt_pins[1])
        wire(rt_h, cust, "RVT_H")

        rt_ok = ED.create_material_expression(mat, u.MaterialExpressionRayTracingQualitySwitch, 700, -60)
        rt_ok.set_editor_property("desc", RT_TAG)
        wire(sw_ok, rt_ok, rt_pins[0])
        wire(c0, rt_ok, rt_pins[1])
        wire(rt_ok, cust, "RVT_Ok")
        rvt_gated = True
        changed = True
    else:
        # Tag cust so idempotency check passes even on non-RVT masters
        cust.set_editor_property("desc", RT_TAG)

    if changed:
        ED.recompile_material(mat)
        save(mat)
    st = ED.get_statistics(mat)
    res = {
        "path": path,
        "status": "optimized",
        "rvt_gated": rvt_gated,
        "samplers": int(st.get_editor_property("num_samplers")),
        "ps": int(st.get_editor_property("num_pixel_shader_instructions")),
    }
    print(f"[OUTDOOR-RT-GUARD] {path.split('/')[-1]} rvt_gated={rvt_gated} samplers={res['samplers']} ps={res['ps']}", flush=True)
    return res


def optimize_wall_v32_master() -> dict:
    """Optimize M_VillageWall_V32Relief: RVT RayTracingQualitySwitch, 1-sample HWRT fallback, tighter POM fade & 12 steps."""
    if not LIB.does_asset_exist(WALL_V32_MASTER):
        return {"path": WALL_V32_MASTER, "status": "missing"}
    mat = u.load_asset(WALL_V32_MASTER)
    if not isinstance(mat, u.Material):
        return {"path": WALL_V32_MASTER, "status": "not_material"}

    exprs = list(ED.get_material_expressions(mat))
    custs = [e for e in exprs if isinstance(e, u.MaterialExpressionCustom)]
    if not custs:
        return {"path": WALL_V32_MASTER, "status": "no_custom"}
    cust = custs[0]

    mat.modify()
    code = str(cust.get_editor_property("code"))
    patched_hlsl = False

    # 1) Tighten POM fade distance (800..1700 cm instead of 1200..2800 cm) & COARSE_STEPS (12 instead of 16)
    if "smoothstep(1200.0, 2800.0, distCam)" in code:
        code = code.replace("smoothstep(1200.0, 2800.0, distCam)", "smoothstep(800.0, 1700.0, distCam)")
        patched_hlsl = True
    if "const int COARSE_STEPS = 16;" in code:
        code = code.replace("const int COARSE_STEPS = 16;", "const int COARSE_STEPS = 12;")
        patched_hlsl = True

    # 2) Fast 1-sample HWRT fallback in #else branch (was 5 texture fetches -> now 1 mip-2 fetch + immediate return!)
    old_rt_block = """#else
{
    h4Hit = Texture2DSampleLevel(Tex_H4, Tex_H4Sampler, uvBase, 1.0);
    hitH  = R.EvalH(h4Hit, rawW);
    bc0   = Texture2DSampleLevel(Tex_V0_BC, Tex_H4Sampler, uvBase, 1.0).rgb;
    bc1   = Texture2DSampleLevel(Tex_V1_BC, Tex_H4Sampler, uvBase, 1.0).rgb;
    bc2   = Texture2DSampleLevel(Tex_V2_BC, Tex_H4Sampler, uvBase, 1.0).rgb;
    bc3   = Texture2DSampleLevel(Tex_V3_BC, Tex_H4Sampler, uvBase, 1.0).rgb;
}
#endif"""
    new_rt_block = """#else
{
    float3 rtBC = Texture2DSampleLevel(Tex_V0_BC, Tex_H4Sampler, uvBase, 2.0).rgb * Tint.rgb;
    OutNormalWS = N_geom;
    OutRough    = 0.78;
    OutAO       = 0.85;
    return clamp(rtBC, 0.01, 0.85);
}
#endif"""
    if old_rt_block in code:
        code = code.replace(old_rt_block, new_rt_block)
        patched_hlsl = True

    if patched_hlsl:
        cust.set_editor_property("code", code)

    # 3) Gate RVT_H & RVT_Valid behind MaterialExpressionRayTracingQualitySwitch so HWRT does ZERO RVT fetches!
    rvt_gated = False
    if not any(str(e.get_editor_property("desc")) == RT_TAG for e in exprs):
        rvt_nodes = [e for e in exprs if isinstance(e, u.MaterialExpressionRuntimeVirtualTextureSample)]
        vt_switches = [e for e in exprs if isinstance(e, u.MaterialExpressionVirtualTextureFeatureSwitch)]
        consts = [e for e in exprs if isinstance(e, u.MaterialExpressionConstant)]
        c0_list = [c for c in consts if abs(float(c.get_editor_property("r"))) < 1e-4]
        c1_list = [c for c in consts if abs(float(c.get_editor_property("r")) - 1.0) < 1e-4]
        print(f"[WALL-V32-DIAG] rvt={len(rvt_nodes)} vt_sw={len(vt_switches)} c0={len(c0_list)} c1={len(c1_list)}", flush=True)
        if rvt_nodes and len(vt_switches) >= 2 and c0_list and c1_list:
            rvt_n = rvt_nodes[0]
            c0, c1 = c0_list[0], c1_list[0]
            vt_sorted = sorted(vt_switches, key=lambda n: int(n.get_editor_property("material_expression_editor_y")))
            sw_h, sw_v = vt_sorted[0], vt_sorted[1]
            # Explicitly re-assert VirtualTextureFeatureSwitch Yes/No inputs (prevents disconnected Yes pin!)
            wire((rvt_n, "WorldHeight"), sw_h, "Yes")
            wire(c0, sw_h, "No")
            wire(c1, sw_v, "Yes")
            wire(c0, sw_v, "No")

            rt_h = ED.create_material_expression(mat, u.MaterialExpressionRayTracingQualitySwitch, 160, 740)
            rt_h.set_editor_property("desc", RT_TAG)
            rt_pins = [str(p) for p in ED.get_material_expression_input_names(rt_h)]
            wire(sw_h, rt_h, rt_pins[0])
            wire(c0, rt_h, rt_pins[1])
            wire(rt_h, cust, "RVT_H")

            rt_v = ED.create_material_expression(mat, u.MaterialExpressionRayTracingQualitySwitch, 160, 840)
            rt_v.set_editor_property("desc", RT_TAG)
            wire(sw_v, rt_v, rt_pins[0])
            wire(c0, rt_v, rt_pins[1])
            wire(rt_v, cust, "RVT_Valid")
            rvt_gated = True

    ED.recompile_material(mat)
    st = ED.get_statistics(mat)
    samplers = int(st.get_editor_property("num_samplers"))
    ps = int(st.get_editor_property("num_pixel_shader_instructions"))
    if samplers < 0 or ps <= 0:
        raise RuntimeError(f"M_VillageWall_V32Relief failed SM6 compile! samplers={samplers} ps={ps}")
    save(mat)
    res = {
        "path": WALL_V32_MASTER,
        "status": "optimized",
        "patched_hlsl": patched_hlsl,
        "rvt_gated": rvt_gated,
        "samplers": samplers,
        "ps": ps,
    }
    print(f"[WALL-V32-OPT] patched_hlsl={patched_hlsl} rvt_gated={rvt_gated} samplers={res['samplers']} ps={res['ps']}", flush=True)
    return res


def patch_usage_flags() -> list[dict]:
    """Eliminate all live startup usage-flag recompiles & 100ms PSO stalls reported in FPSGAME.log."""
    # Deduplicate by resolved master path -> required flags
    reqs: dict[str, set[str]] = {}
    for p in PATCH_ISM_ASSETS:
        m = resolve_master(p)
        if m:
            reqs.setdefault(m.get_path_name().split(".")[0], set()).add("used_with_instanced_static_meshes")
    for p in PATCH_NANITE_ASSETS:
        m = resolve_master(p)
        if m:
            key = m.get_path_name().split(".")[0]
            reqs.setdefault(key, set()).add("used_with_nanite")
            # VergeR58 / QuarryFloor gravel meshes are also used in InstancedStaticMeshComponent!
            if "VergeR58" in p or "QuarryFloor" in p:
                reqs[key].add("used_with_instanced_static_meshes")
    # Also ensure the 5 restored Tavern-shared masters keep ISM & Nanite flags if used by village ISMs/Nanite!
    for p in TAVERN_SHARED_MASTERS:
        m = resolve_master(p)
        if m:
            key = m.get_path_name().split(".")[0]
            reqs.setdefault(key, set()).update({"used_with_instanced_static_meshes", "used_with_nanite"})

    results = []
    for master_path, flags in sorted(reqs.items()):
        mat = u.load_asset(master_path)
        if not isinstance(mat, u.Material):
            continue
        changed_flags = []
        for fl in sorted(flags):
            if not bool(mat.get_editor_property(fl)):
                mat.modify()
                mat.set_editor_property(fl, True)
                changed_flags.append(fl)
        if changed_flags:
            ED.recompile_material(mat)
            save(mat)
        st = ED.get_statistics(mat)
        rec = {
            "master": master_path,
            "changed_flags": changed_flags,
            "samplers": int(st.get_editor_property("num_samplers")),
            "ps": int(st.get_editor_property("num_pixel_shader_instructions")),
        }
        results.append(rec)
        print(f"[USAGE-FLAG] {master_path.split('/')[-1]} changed={changed_flags} ps={rec['ps']}", flush=True)
    return results


def verify_tavern_shared_clean() -> list[dict]:
    """Verify the 5 Tavern-interior-shared masters have ZERO RVT_VillageHeight nodes."""
    out = []
    for p in TAVERN_SHARED_MASTERS:
        mat = u.load_asset(p)
        if not isinstance(mat, u.Material):
            out.append({"path": p, "status": "missing"})
            continue
        exprs = list(ED.get_material_expressions(mat))
        has_rvt = any(isinstance(e, u.MaterialExpressionRuntimeVirtualTextureSample) for e in exprs)
        has_weather = any(str(e.get_editor_property("desc")) == WEATHER_TAG for e in exprs)
        st = ED.get_statistics(mat)
        rec = {
            "path": p,
            "has_rvt": has_rvt,
            "has_weather": has_weather,
            "samplers": int(st.get_editor_property("num_samplers")),
            "ps": int(st.get_editor_property("num_pixel_shader_instructions")),
        }
        out.append(rec)
        print(f"[TAVERN-SHARED-VERIFY] {p.split('/')[-1]} has_rvt={has_rvt} has_weather={has_weather} samplers={rec['samplers']} ps={rec['ps']}", flush=True)
        if has_rvt:
            raise RuntimeError(f"Tavern-shared master still has RVT node: {p}")
    return out


def main():
    tavern_verify = verify_tavern_shared_clean()
    outdoor_results = [optimize_outdoor_weather_master(p) for p in OUTDOOR_WEATHER_MASTERS]
    wall_v32_res = optimize_wall_v32_master()
    usage_results = patch_usage_flags()

    if hasattr(u, "ForestVillageRegion") and hasattr(u.ForestVillageRegion, "flush_all_shader_compilation"):
        u.ForestVillageRegion.flush_all_shader_compilation()

    RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    receipt = {
        "revision": "TavernPerfR2",
        "tavern_shared_restored_verified": tavern_verify,
        "outdoor_masters_rt_guarded": outdoor_results,
        "wall_v32_optimized": wall_v32_res,
        "usage_flags_patched": usage_results,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    n_rvt_g = sum(1 for r in outdoor_results if r.get("rvt_gated"))
    n_flags = sum(1 for r in usage_results if r.get("changed_flags"))
    print(f"TAVERN_PERF_R2_OK tavern_clean={len(tavern_verify)} outdoor_opt={len(outdoor_results)} outdoor_rvt_gated={n_rvt_g} flags_patched={n_flags}", flush=True)


if __name__ == "__main__":
    main()
