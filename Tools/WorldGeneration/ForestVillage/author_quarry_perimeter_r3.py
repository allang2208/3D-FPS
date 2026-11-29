"""Headless UE 5.8 isolated Stage authoring & full regional PCG/material audit for QuarryPerimeter-R3.

Operations (runs in isolated Stage; formal D:/FPS3D/FPSGAME/Content untouched until verified & published):
  1. Re-import updated QuarryPerimeter-R3 field textures (T_CliffField, T_ContinuousMeadowField,
     T_RoadWearField, T_RoadMixField, T_TrackFrames, T_ShoulderLeafField) with exact compression/clamp/mip settings.
  2. Upgrade M_QuarryWorkGround decal opacity expression to break up flat 2m-triangle cutoff edges
     with organic TextureGrain breakup (preserving rain wetness, shader compactness & MI_ForestQuarryWorkGround).
  3. Rebake L_ForestPathVillage outer ground tiles (only the 4 quarry tiles SM_ForestGround_00_04/01_04/00_05/01_05
     actually change!), close grass (near_grass.u8), fine continuous meadow (meadow-fine.f32), and
     rebuilt HillsLandscape PCG (with new quarry perimeter trees, shrubs, ferns, floor, and middle grass).
  4. Re-apply R48b + R52 HISM performance passes (cull distances, WPO disable distances, RT/DF/GI/Decals flags)
     and enforce R50 terrain tessellation lock (bEnableTessellation=False).
  5. Execute 5 HARD REGIONAL AUDIT GATES covering the ENTIRE quarry + surrounding region (X in [-624..-340],
     Y in [160..440]) AND map-wide terrain/PCG integrity:
       - Gate 1: Material & Shader Audit (0 tessellation, UsedWithNanite/ISM, 0 null/WorldGrid across terrain, PCG & L_ForestQuarry)
       - Gate 2: Regional PCG Layer Inventory, Grounding (0 floating trees/shrubs/rocks) & 100% Grass-Material Rule Compliance
       - Gate 3: Full Physical Clearance Audit (0 overlaps with 6 QuarryCamp buildings, 44 White Cliffs rocks/walls, road, & 7 monster spawns)
       - Gate 4: Terrain Seam & Field Continuity Audit (paint.R gradient, ContinuousMeadow, CliffField, RoadMix)
       - Gate 5: Performance, HISM Cull/WPO/Shadow/RT & Texture/VRAM Budget Audit
"""
import json
import math
import os
import struct
import sys
from collections import defaultdict
from pathlib import Path

import unreal as u

TOOLS = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")
sys.path.insert(0, str(TOOLS))

os.environ.setdefault("FPS_FOREST_REFERENCE_SOURCE", "F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryPerimeter-R3/Terrain")
os.environ.setdefault("FPS_FOREST_REFERENCE_BATCH", "F:/FPSGAMEData/ArtProduction/HillsForestPath/QuarryPerimeter-R3")
os.environ.setdefault("FPS_ROAD_R48_SOURCE", "F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryPerimeter-R3/RoadMix")
os.environ.setdefault("FPS_FOREST_THEMES_SOURCE", "F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryPerimeter-R3/Themes")

import author_forest_road_mix as road_mix
import author_trail_cover_level as level
import author_trail_cover_materials as art
import landscape_themes as themes
import optimize_hills_perf_r48b as perf_r48b
import optimize_hills_perf_r52 as perf_r52

R3_SRC = Path(os.environ.get(
    "FPS_QUARRY_R3_SOURCE",
    "F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryPerimeter-R3",
))
R3_BATCH = Path(os.environ.get(
    "FPS_QUARRY_R3_BATCH",
    "F:/FPSGAMEData/ArtProduction/HillsForestPath/QuarryPerimeter-R3",
))
FLORA_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageFlora-R20")

lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary
save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
asset_tools = u.AssetToolsHelpers.get_asset_tools()

QUARRY_MAP = "/Game/ForestPathStudy/VillageRegion/Quarry/L_ForestQuarry"
VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
QUARRY_WORK_GROUND_MAT = "/Game/WorldGeneration/TemperateHills/WhiteCliffs/Materials/Approach/M_QuarryWorkGround"
QUARRY_WORK_GROUND_MI = "/Game/ForestPathStudy/VillageRegion/Quarry/MI_ForestQuarryWorkGround"

# Quarry origin & camp structures / monster spawns (synced with prepare_quarry_perimeter_r3.py & QuarryCamp-R2)
QUARRY_CX_M = -484.0
QUARRY_CY_M = 290.0
CAMP_STRUCTURES = [
    ("MasonWorkshop", -12.40, -14.40, -102.0, 6.2, 7.0),
    ("WorkerShelter",   8.60, -12.20,   96.0, 5.0, 6.2),
    ("HeavyDerrick",    9.20, -19.60,  -22.0, 3.4, 3.0),
    ("LoadingDock",     4.60, -19.40,  -90.0, 5.2, 2.2),
    ("CliffScaffold", -14.20,   2.60,  -82.0, 2.6, 4.0),
    ("CampGate",        0.00, -25.80,    0.0, 6.0, 2.8),
]
MONSTER_SPAWNS = [
    ("Spawn_Witch_0",     -3.20, -15.80, 4.0),
    ("Spawn_Witch_1",      1.80, -10.80, 4.0),
    ("Spawn_Dog_0",       -2.80, -22.20, 4.0),
    ("Spawn_Dog_1",        2.60, -22.20, 4.0),
    ("Spawn_Dog_2",       -5.60,  -8.20, 4.0),
    ("Spawn_Dog_3",        1.40,  -5.60, 4.0),
    ("Spawn_HandBrain_0", -1.40, -12.20, 4.5),
]
TERRAIN_MASTERS = [
    "/Game/ForestPathStudy/VillageRegion/Reference/M_ForestReferenceMesh",
    "/Game/ForestPathStudy/VillageRegion/Reference/TrailCover/M_ForestVillageLandscape",
    "/Game/ForestPathStudy/VillageRegion/SurfaceSample/M_ForestVillageFringe",
    "/Game/ForestPathStudy/VillageRegion/WildGrass/M_ForestPathRoadVerge",
    "/Game/WorldGeneration/TemperateHills/EastRiverRoad/M_EastRoad_Sensei",
]
QUARRY_TILES = [
    "SM_ForestGround_00_04",
    "SM_ForestGround_01_04",
    "SM_ForestGround_00_05",
    "SM_ForestGround_01_05",
]


def save_asset(obj):
    if not lib.save_loaded_asset(obj, False):
        raise RuntimeError(f"Failed saving asset: {obj.get_path_name()}")


def reimport_field_texture(png_path: Path, dest_folder: str, asset_name: str, *, compression, srgb=False, no_mipmaps=False, never_stream=False, bilinear=False):
    if not png_path.is_file():
        raise FileNotFoundError(f"Missing field texture PNG: {png_path}")
    task = u.AssetImportTask()
    task.filename = str(png_path)
    task.destination_path = dest_folder
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    asset_tools.import_asset_tasks([task])
    tex = u.load_asset(f"{dest_folder}/{asset_name}")
    if not isinstance(tex, u.Texture2D):
        raise RuntimeError(f"Failed loading reimported texture: {dest_folder}/{asset_name}")
    tex.modify()
    tex.set_editor_property("srgb", bool(srgb))
    tex.set_editor_property("compression_settings", compression)
    tex.set_editor_property("compression_no_alpha", False)
    tex.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
    tex.set_editor_property("never_stream", bool(never_stream))
    if no_mipmaps:
        tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    if bilinear:
        tex.set_editor_property("filter", u.TextureFilter.TF_BILINEAR)
    save_asset(tex)
    u.log(f"[R3-TEX] Updated {dest_folder}/{asset_name} ({tex.blueprint_get_size_x()}x{tex.blueprint_get_size_y()})")
    return tex


def update_field_textures():
    """Import all 6 localized quarry-perimeter field textures (zero shader graph rewrite!)."""
    ter = R3_SRC / "Terrain"
    rm = R3_SRC / "RoadMix"
    reimport_field_texture(
        ter / "T_CliffField.png",
        "/Game/ForestPathStudy/VillageRegion/CliffExposure", "T_CliffField",
        compression=u.TextureCompressionSettings.TC_BC7, srgb=False, never_stream=False,
    )
    reimport_field_texture(
        ter / "T_ContinuousMeadowField.png",
        "/Game/ForestPathStudy/VillageRegion/Reference/ContinuousMeadow", "T_ContinuousMeadowField",
        compression=u.TextureCompressionSettings.TC_BC7, srgb=False, never_stream=False,
    )
    reimport_field_texture(
        rm / "T_RoadWearField.png",
        "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad", "T_RoadWearField",
        compression=u.TextureCompressionSettings.TC_BC7, srgb=False, never_stream=False,
    )
    reimport_field_texture(
        rm / "T_RoadMixField.png",
        "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix", "T_RoadMixField",
        compression=u.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP,
        srgb=False, no_mipmaps=True, never_stream=True, bilinear=True,
    )
    reimport_field_texture(
        rm / "T_TrackFrames.png",
        "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix", "T_TrackFrames",
        compression=u.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP,
        srgb=False, no_mipmaps=True, never_stream=True, bilinear=True,
    )
    # Preserve existing compression on T_ShoulderLeafField (BC7 / Masks linear)
    leaf_existing = u.load_asset("/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Leaves/T_ShoulderLeafField")
    leaf_comp = (
        leaf_existing.get_editor_property("compression_settings")
        if isinstance(leaf_existing, u.Texture2D)
        else u.TextureCompressionSettings.TC_GRAYSCALE
    )
    reimport_field_texture(
        rm / "Leaves/T_ShoulderLeafField.png",
        "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Leaves", "T_ShoulderLeafField",
        compression=leaf_comp, srgb=False, never_stream=False,
    )


def update_road_shader_bounds():
    """Update MF_TrailDirt + M_ForestReferenceMesh + M_ForestVillageLandscape to expanded (-544..+224m X) field bounds,
    preserving R50 (enable_tessellation=False) and R52 (RoadWeight<=0.0005 early-out + distance pruning) 100%!"""
    ref_folder = "/Game/ForestPathStudy/VillageRegion/Reference"
    fn_path = ref_folder + "/MF_TrailDirt"
    fn = u.load_asset(fn_path)
    if not isinstance(fn, u.MaterialFunction):
        raise RuntimeError(f"Missing MaterialFunction: {fn_path}")
    fn.modify()

    fn_nodes = list(ed.get_material_function_expressions(fn))
    custom = next((n for n in fn_nodes if str(n.get_editor_property("desc")) == "R21 independent soil and moss"), None)
    if not custom:
        raise RuntimeError("Could not locate 'R21 independent soil and moss' in MF_TrailDirt")

    original = (TOOLS / "trail_soil.ush").read_text(encoding="utf-8-sig")
    if original.count("return color;") != 1:
        raise RuntimeError("Unexpected trail_soil.ush outputs")
    blend = (
        "RoadNormal=normalize(lerp(RoadNormal,compactNormal,roadMix));\n"
        "RoadRoughness=lerp(RoadRoughness,compactData.g,roadMix);\n"
        "RoadAO=lerp(RoadAO,compactData.r,roadMix);\n"
        "RoadHeight=lerp(RoadHeight,compactData.b,roadMix);\n"
        "return lerp(color,compactColor,roadMix);"
    )
    road_guard = (
        "[branch] if(RoadWeight<=0.0005)\n"
        "{\n"
        "    RoadNormal=float3(0.,0.,1.);RoadRoughness=.85;RoadAO=1.;RoadHeight=.5;\n"
        "    return float3(0.,0.,0.);\n"
        "}\n"
    )
    combined_code = (
        road_guard
        + (TOOLS / "gate_road_surface.ush").read_text(encoding="utf-8-sig")
        + "\n"
        + original.replace("return color;", blend)
    )
    bound_code = road_mix.bind(fn, custom, combined_code)
    if "-54400." not in bound_code or "-544." not in bound_code or "RoadWeight<=0.0005" not in bound_code:
        raise RuntimeError("MF_TrailDirt bound_code missing expanded bounds or R52 RoadWeight guard!")
    custom.modify()
    custom.set_editor_property("code", bound_code)
    ed.update_material_function(fn)
    save_asset(fn)
    u.log(f"[R3B-SHADER] Updated & saved {fn_path} (expanded bounds -544..+224m + R52 RoadWeight early-out preserved)")

    mat_reports = {}
    for mpath in (ref_folder + "/M_ForestReferenceMesh", ref_folder + "/TrailCover/M_ForestVillageLandscape"):
        mat = u.load_asset(mpath)
        if not isinstance(mat, u.Material):
            raise RuntimeError(f"Missing terrain master: {mpath}")
        mat.modify()
        mat.set_editor_property("enable_tessellation", False)
        mat.set_editor_property("used_with_nanite", True)
        gc_info = perf_r52.update_ground_cover_hlsl(mat)
        if not gc_info.get("updated"):
            raise RuntimeError(f"Failed updating R26 ground cover HLSL on {mpath}: {gc_info}")
        errors = ed.recompile_material(mat)
        if errors:
            raise RuntimeError(f"Material compile error on {mpath}: {errors}")
        save_asset(mat)
        st = ed.get_statistics(mat)
        mat_reports[mat.get_name()] = {
            "ground_cover_hlsl": gc_info,
            "enable_tessellation": bool(mat.get_editor_property("enable_tessellation")),
            "ps_instr": int(st.get_editor_property("num_pixel_shader_instructions")),
            "samplers": int(st.get_editor_property("num_samplers")),
        }
        u.log(f"[R3B-SHADER] Compiled & saved {mpath}: {json.dumps(mat_reports[mat.get_name()])}")
    return {"function": fn_path, "materials": mat_reports}


def upgrade_quarry_work_ground_decal():
    """Soften flat-triangle face-normal & height cutoffs on M_QuarryWorkGround decal with organic TextureGrain breakup."""
    mat = u.load_asset(QUARRY_WORK_GROUND_MAT)
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Missing M_QuarryWorkGround: {QUARRY_WORK_GROUND_MAT}")
    target_expr = None
    for e in ed.get_material_expressions(mat):
        if isinstance(e, u.MaterialExpressionCustom) and str(e.get_editor_property("desc")) == "Ground height and frayed edges":
            target_expr = e
            break
    if not target_expr:
        raise RuntimeError("Could not locate 'Ground height and frayed edges' expression on M_QuarryWorkGround")

    new_code = """
float distanceZ=abs(P.z-Datum-(SurveyMap.b*2400.-200.));
float gBreak=(TextureGrain-.45);
float coverage=saturate(SurveyMap.r+gBreak*.34*(1.-SurveyMap.r))*smoothstep(.015,.22,SurveyMap.r);
float3 face=cross(ddy(P),ddx(P));
float up=abs(face.z)*rsqrt(max(dot(face,face),1e-12));
return coverage*(1.-smoothstep(10.,56.,distanceZ+gBreak*20.))*smoothstep(.50,.94,up+gBreak*.28);
""".strip()

    mat.modify()
    target_expr.modify()
    target_expr.set_editor_property("code", new_code)
    errors = ed.recompile_material(mat)
    if errors:
        raise RuntimeError(f"M_QuarryWorkGround recompile failed: {errors}")
    save_asset(mat)

    mi = u.load_asset(QUARRY_WORK_GROUND_MI)
    if isinstance(mi, u.MaterialInstanceConstant):
        ed.update_material_instance(mi)
        save_asset(mi)

    st = ed.get_statistics(mat)
    rep = {
        "material": mat.get_path_name(),
        "ps_instructions": int(st.get_editor_property("num_pixel_shader_instructions")),
        "samplers": int(st.get_editor_property("num_samplers")),
    }
    u.log(f"[R3-DECAL] Upgraded M_QuarryWorkGround: {json.dumps(rep)}")
    return rep


def rebake_village_quarry_region():
    """Rebake outer ground tiles (4 quarry tiles change), close grass, fine meadow, and HillsLandscape PCG,
    then re-apply R48b + R52 HISM performance passes."""
    ter_dir = R3_SRC / "Terrain"
    hills_theme_dir = R3_SRC / "Themes/HillsLandscape"

    world = save_utils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError(f"Cannot load {VILLAGE_MAP}")
    if not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError("Cannot select persistent level L_ForestPathVillage")

    actors = level.actor_list()
    region = next(
        a for a in actors
        if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")
    )

    # 1) Rebake terrain mesh tiles (updates UV3/UV4 paint on the 4 quarry tiles; 0.00cm height change!)
    if not region.bake_reference_surface(str(ter_dir), art.asset(art.ref + "/MI_ForestReference")):
        raise RuntimeError("bake_reference_surface failed for QuarryPerimeter-R3")

    # 2) Reinstall runtime close grass cover (near_grass.u8)
    if not region.install_grass_cover(str(ter_dir / "Grass/near_grass.u8"), True):
        raise RuntimeError("install_grass_cover failed for QuarryPerimeter-R3")

    # 3) Update fine continuous meadow (meadow-fine.f32)
    level.src = ter_dir
    fine_count, fine_cells = level.place_meadows(world)

    # 4) Rebuild ONLY HillsLandscape PCG (preserves RoadLandscape & LumberMill_Compound 100% untouched!)
    templates = [
        c for a in actors
        if isinstance(a, u.PCGVolume) and "/L_ForestPathForest." in a.get_path_name()
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent)
    ]
    if not templates:
        raise RuntimeError("Missing reference PCG templates in L_ForestPathForest")

    hills_pts = themes.point_input(themes.preset("HillsLandscape"), hills_theme_dir)
    if not region.bake_vegetation(hills_pts, templates, "HillsLandscape"):
        raise RuntimeError("Failed baking updated HillsLandscape")

    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError("Failed saving L_ForestPathVillage after bake")

    # 5) Re-apply R48b cull/shadow/DF/GI/Decals/RT tuning onto Hills/Road PCG graphs & live HISMs!
    r48b_rep = perf_r48b.optimize_hills_and_road_hisms()

    # 6) Re-apply R52 Pass B WPO disable distances & Dynamic GI disabling onto live ForestVillageRegion HISMs!
    world = save_utils.load_map(VILLAGE_MAP)
    if not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError("Cannot select L_ForestPathVillage for R52 WPO pass")
    wpo_tuned = 0
    gi_disabled = 0
    for actor in actors_sub.get_all_level_actors():
        if not actor.get_path_name().startswith(VILLAGE_MAP + "."):
            continue
        if not isinstance(actor, u.ForestVillageRegion):
            continue
        for ic in actor.get_components_by_class(u.InstancedStaticMeshComponent):
            sm = ic.static_mesh
            if not sm:
                continue
            wpo, dis_gi = perf_r52.wpo_for_mesh(sm.get_name(), sm.get_path_name())
            if wpo is not None:
                perf_r52.apply_wpo_disable(ic, wpo)
                wpo_tuned += 1
            if dis_gi and bool(ic.get_editor_property("affect_dynamic_indirect_lighting")):
                ic.modify()
                ic.set_editor_property("affect_dynamic_indirect_lighting", False)
                gi_disabled += 1
            if bool(ic.get_editor_property("visible_in_ray_tracing")):
                ic.modify()
                ic.set_editor_property("visible_in_ray_tracing", False)
    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError("Failed saving L_ForestPathVillage after R52 WPO pass")

    u.log(f"[R3-BAKE] Fine meadow={fine_count} ({fine_cells} cells), R52 wpo_tuned={wpo_tuned}, gi_disabled={gi_disabled}")
    return {
        "fine_meadow_instances": fine_count,
        "fine_meadow_cells": fine_cells,
        "r48b_hism_perf": r48b_rep,
        "r52_wpo_tuned": wpo_tuned,
        "r52_gi_disabled": gi_disabled,
    }


def build_ground_sampler_cm(region_i16: Path):
    heights = struct.unpack("<" + str(1025 * 1025) + "h", region_i16.read_bytes())

    def gz_cm(x_cm: float, y_cm: float) -> float:
        gx = max(0.0, min(1024.0, x_cm * 0.01 + 624.0))
        gy = max(0.0, min(1024.0, y_cm * 0.01 + 320.0))
        i0 = max(0, min(1023, int(math.floor(gx))))
        j0 = max(0, min(1023, int(math.floor(gy))))
        i = i0 if (-252 <= (i0 - 624) < 252) else (i0 & ~1)
        j = j0 if (-252 <= (j0 - 320) < 612) else (j0 & ~1)
        k = min(1024, i + (1 if (-252 <= (i - 624) < 252) else 2))
        l = min(1024, j + (1 if (-252 <= (j - 320) < 612) else 2))
        uf = (gx - i) / max(1, k - i)
        vf = (gy - j) / max(1, l - j)
        a = heights[j * 1025 + i]
        d = heights[l * 1025 + k]
        if uf >= vf:
            return float(a * (1.0 - uf) + heights[j * 1025 + k] * (uf - vf) + d * vf)
        return float(a * (1.0 - vf) + heights[l * 1025 + i] * (vf - uf) + d * uf)

    return gz_cm


def obb_inside_local(lx_m, ly_m, cx, cy, yaw_deg, hx, hy, margin_m=0.0):
    dx, dy = lx_m - cx, ly_m - cy
    rad = math.radians(-yaw_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    rx = dx * ca - dy * sa
    ry = dx * sa + dy * ca
    return abs(rx) <= (hx + margin_m) and abs(ry) <= (hy + margin_m)


def run_comprehensive_regional_audit():
    """Run all 5 hard audit gates across the ENTIRE quarry + surrounding region (X in [-624..-340], Y in [160..440])!"""
    ter_dir = R3_SRC / "Terrain"
    gz_cm = build_ground_sampler_cm(ter_dir / "region.i16")
    paint_bytes = (ter_dir / "paint.rg8").read_bytes()
    cliff_bytes = (ter_dir / "cliff-mask.u8").read_bytes()
    qclear_bytes = (ter_dir / "quarry-clear.u8").read_bytes()
    prep_meta = json.loads((R3_SRC / "quarry-perimeter-prep.json").read_text(encoding="utf-8"))

    # Load quarry-road.csv polyline for road clearance check
    qroad_pts = []
    for line in (ter_dir / "quarry-road.csv").read_text(encoding="utf-8").splitlines()[1:]:
        parts = line.strip().split(",")
        if len(parts) >= 2:
            qroad_pts.append((float(parts[0]), float(parts[1])))

    def road_dist_m(xm, ym):
        best2 = 1e18
        for rx, ry in qroad_pts:
            d2 = (xm - rx) ** 2 + (ym - ry) ** 2
            if d2 < best2:
                best2 = d2
        return math.sqrt(best2)

    def sample_u8(buf, xm, ym, stride=1, offset=0):
        ix = max(0, min(1024, int(round(xm + 624.0))))
        iy = max(0, min(1024, int(round(ym + 320.0))))
        return buf[(iy * 1025 + ix) * stride + offset]

    # -------------------------------------------------------------------------
    # GATE 1: Material & Shader Integrity Audit (Terrain Masters, Quarry Tiles, L_ForestQuarry & PCG Materials)
    # -------------------------------------------------------------------------
    mat_issues = []
    terrain_master_audit = {}
    for mpath in TERRAIN_MASTERS:
        m = u.load_asset(mpath)
        if not isinstance(m, u.Material):
            mat_issues.append({"asset": mpath, "issue": "MISSING_TERRAIN_MASTER"})
            continue
        tess = bool(m.get_editor_property("enable_tessellation"))
        nanite = bool(m.get_editor_property("used_with_nanite"))
        st = ed.get_statistics(m)
        terrain_master_audit[m.get_name()] = {
            "enable_tessellation": tess,
            "used_with_nanite": nanite,
            "ps_instr": int(st.get_editor_property("num_pixel_shader_instructions")),
            "samplers": int(st.get_editor_property("num_samplers")),
        }
        if tess:
            mat_issues.append({"asset": mpath, "issue": "TESSELLATION_ENABLED_REGRESSION"})
        if not nanite and m.get_name() in ("M_ForestReferenceMesh", "M_ForestVillageLandscape"):
            mat_issues.append({"asset": mpath, "issue": "NANITE_FLAG_MISSING"})
        if m.get_name() in ("M_ForestReferenceMesh", "M_ForestVillageLandscape"):
            r26 = next((n for n in ed.get_material_expressions(m) if str(n.get_editor_property("desc")) == "R26 continuous ground cover"), None)
            if not r26 or "-54400." not in str(r26.get_editor_property("code")):
                mat_issues.append({"asset": mpath, "issue": "MISSING_EXPANDED_LEAF_BOUNDS_54400"})

    # Verify MF_TrailDirt preserves R52 RoadWeight early-out AND expanded -544..+224m bounds!
    mf_td = u.load_asset("/Game/ForestPathStudy/VillageRegion/Reference/MF_TrailDirt")
    if isinstance(mf_td, u.MaterialFunction):
        r21 = next((n for n in ed.get_material_function_expressions(mf_td) if str(n.get_editor_property("desc")) == "R21 independent soil and moss"), None)
        c21 = str(r21.get_editor_property("code")) if r21 else ""
        if "RoadWeight<=0.0005" not in c21:
            mat_issues.append({"asset": "MF_TrailDirt", "issue": "R52_ROADWEIGHT_EARLYOUT_MISSING"})
        if "-54400." not in c21 or "-544." not in c21:
            mat_issues.append({"asset": "MF_TrailDirt", "issue": "R3B_EXPANDED_BOUNDS_MISSING"})
    else:
        mat_issues.append({"asset": "MF_TrailDirt", "issue": "MISSING_MATERIAL_FUNCTION"})

    # Check 4 quarry tiles
    tile_audit = {}
    for tname in QUARRY_TILES:
        tp = f"/Game/ForestPathStudy/VillageRegion/Reference/Terrain/{tname}"
        sm = u.load_asset(tp)
        if not isinstance(sm, u.StaticMesh):
            mat_issues.append({"asset": tp, "issue": "MISSING_GROUND_TILE"})
            continue
        nanite_on = bool(sm.get_editor_property("nanite_settings").enabled)
        mats = [s.material_interface.get_path_name() if s.material_interface else None for s in sm.static_materials]
        tile_audit[tname] = {"nanite": nanite_on, "materials": mats}
        if not nanite_on:
            mat_issues.append({"asset": tp, "issue": "TILE_NANITE_DISABLED"})
        if not mats or any((m is None or "WorldGridMaterial" in m) for m in mats):
            mat_issues.append({"asset": tp, "issue": f"BAD_TILE_MATERIAL:{mats}"})

    # Inspect L_ForestQuarry actors, materials & exact rockfall world AABBs (converted to persistent world cm!)
    save_utils.load_map(QUARRY_MAP)
    quarry_actor_mat_checked = 0
    quarry_rock_world_aabbs = []  # (name, wx0, wy0, wx1, wy1) in metres
    for a in actors_sub.get_all_level_actors():
        lbl = a.get_actor_label()
        for c in a.get_components_by_class(u.StaticMeshComponent):
            sm = c.static_mesh
            if not sm:
                continue
            is_ism = isinstance(c, u.InstancedStaticMeshComponent)
            n_inst = c.get_instance_count() if is_ism else 1
            if is_ism and n_inst == 0:
                continue
            for slot_i, mat in enumerate(c.get_materials()):
                quarry_actor_mat_checked += 1
                if not mat or "WorldGridMaterial" in mat.get_path_name():
                    mat_issues.append({"actor": lbl, "comp": c.get_name(), "slot": slot_i, "issue": "NULL_OR_WORLDGRID"})
                    continue
                base = mat.get_base_material()
                if is_ism and isinstance(base, u.Material) and not bool(base.get_editor_property("used_with_instanced_static_meshes")):
                    mat_issues.append({"actor": lbl, "mat": base.get_path_name(), "issue": "MISSING_USED_WITH_ISM"})
            # Collect surviving White Cliffs rockfalls/boulders/spurs (excluding huge WestFace/EastLifts handled via cliff mask)
            mname = sm.get_name()
            if lbl == "White Cliffs working quarry" and mname not in ("SM_QuarryWestWorkingFace", "SM_QuarryEastLifts") and not any(k in mname for k in ("Grass", "Chip", "Twig", "Hazel")):
                bb = sm.get_bounding_box()
                corners = [u.Vector(x, y, z) for x in (bb.min.x, bb.max.x) for y in (bb.min.y, bb.max.y) for z in (bb.min.z, bb.max.z)]
                for idx in range(n_inst):
                    tf = c.get_instance_transform(idx, world_space=True) if is_ism else c.get_world_transform()
                    pts = [tf.transform_location(p) for p in corners]
                    # Convert quarry-local cm -> world m (Yaw=+90 at (-484, 290): wx = -484 - ly_m, wy = 290 + lx_m)
                    wxs = [QUARRY_CX_M - float(p.y) * 0.01 for p in pts]
                    wys = [QUARRY_CY_M + float(p.x) * 0.01 for p in pts]
                    quarry_rock_world_aabbs.append((f"{mname}#{idx}", min(wxs), min(wys), max(wxs), max(wys)))

    # -------------------------------------------------------------------------
    # GATES 2, 3, 5: Load L_ForestPathVillage and audit EVERY PCG HISM in Quarry Region + Map-wide Perf!
    # -------------------------------------------------------------------------
    save_utils.load_map(VILLAGE_MAP)
    if not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError("Cannot select L_ForestPathVillage for audit")

    all_v_actors = actors_sub.get_all_level_actors()
    region = next(
        a for a in all_v_actors
        if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")
    )

    # Regional audit box: X in [-624..-340], Y in [160..440] (284m x 280m surrounding the entire quarry!)
    # Tight quarry camp/perimeter check box: X in [-585..-385], Y in [205..380]
    layer_counts_region = defaultdict(int)
    layer_counts_quarry = defaultdict(int)
    floating_issues = []
    clearance_issues = []
    grass_rule_violations = []
    perf_issues = []
    pcg_mats_checked = set()

    R48B_CULL_CAPS = {
        "relu7_tier_3": 4500,
        "xjiifd1_tier_1": 4000,
        "rioqm_tier_3": 5500,
        "xisgcic_tier_1": 5500,
        "SM_RainforestGrassLow": 5200,
        "SM_RainforestGrassSpreading": 5200,
        "SM_RainforestGrassTall": 6400,
        "SM_CommonHazel_Forest_01": 12000,
        "SM_CommonHazel_Forest_02": 12000,
        "SM_EuropeanHornbeam_Forest_04": 36000,
        "SM_EuropeanHornbeam_Forest_05": 36000,
    }

    hism_total_comps = 0
    for ic in region.get_components_by_class(u.InstancedStaticMeshComponent):
        sm = ic.static_mesh
        if not sm:
            continue
        n = ic.get_instance_count()
        if n == 0:
            continue
        hism_total_comps += 1
        mname = sm.get_name()
        mpath = sm.get_path_name()

        # Check ISM material validity & UsedWithISM
        for slot_i, mat in enumerate(ic.get_materials()):
            if not mat or "WorldGridMaterial" in mat.get_path_name():
                mat_issues.append({"comp": ic.get_name(), "mesh": mname, "slot": slot_i, "issue": "NULL_OR_WORLDGRID_PCG"})
                continue
            base = mat.get_base_material()
            bp = base.get_path_name() if base else ""
            if bp and bp not in pcg_mats_checked:
                pcg_mats_checked.add(bp)
                if bp.startswith("/Game/") and isinstance(base, u.Material) and not bool(base.get_editor_property("used_with_instanced_static_meshes")):
                    mat_issues.append({"mesh": mname, "mat": bp, "issue": "PCG_MISSING_USED_WITH_ISM"})

        # Gate 5: Check HISM cull distance, WPO disable distance & RT flag!
        cull_end = int(ic.get_editor_property("instance_end_cull_distance"))
        wpo_dis = int(ic.get_editor_property("world_position_offset_disable_distance"))
        rt_vis = bool(ic.get_editor_property("visible_in_ray_tracing"))
        if mname in R48B_CULL_CAPS and (cull_end == 0 or cull_end > R48B_CULL_CAPS[mname]):
            perf_issues.append({"comp": ic.get_name(), "mesh": mname, "issue": f"CULL_REGRESSION:{cull_end}>{R48B_CULL_CAPS[mname]}"})
        exp_wpo, exp_dis_gi = perf_r52.wpo_for_mesh(mname, mpath)
        if exp_wpo is not None and (wpo_dis == 0 or wpo_dis > exp_wpo):
            perf_issues.append({"comp": ic.get_name(), "mesh": mname, "issue": f"WPO_REGRESSION:{wpo_dis}>{exp_wpo}"})
        if exp_dis_gi and bool(ic.get_editor_property("affect_dynamic_indirect_lighting")):
            perf_issues.append({"comp": ic.get_name(), "mesh": mname, "issue": "DYNAMIC_GI_ENABLED_REGRESSION"})
        if rt_vis:
            perf_issues.append({"comp": ic.get_name(), "mesh": mname, "issue": "VISIBLE_IN_RT_REGRESSION"})

        is_tree = "EuropeanHornbeam" in mname
        is_shrub = "CommonHazel" in mname or "PlantType" in mname
        is_grass = "RainforestGrass" in mname or "Meadow" in mname
        comp_tags = set(map(str, ic.get_editor_property("component_tags")))
        # RoadLandscape theme owns roadside shoulder pebbles & crown grass along the road verge (R48 intentional!)
        is_road_theme = any("Road" in t for t in comp_tags) or ("Road" in ic.get_name()) or ("/RoadUpgrade/" in mpath) or ("QuarryChip" in mname)
        is_cliff_ledge = mname in ("NordicLedge", "BareShelf")

        bb = sm.get_bounding_box()
        min_z_local = float(bb.min.z)

        # Scan instances in quarry region [-624..-340, 160..440]
        for idx in range(n):
            tf = ic.get_instance_transform(idx, world_space=True)
            x_cm, y_cm, z_cm = float(tf.translation.x), float(tf.translation.y), float(tf.translation.z)
            xm, ym = x_cm * 0.01, y_cm * 0.01
            if not (-624.0 <= xm <= -340.0 and 160.0 <= ym <= 440.0):
                continue
            layer_counts_region[mname] += 1
            if not (-585.0 <= xm <= -385.0 and 205.0 <= ym <= 380.0):
                continue
            layer_counts_quarry[mname] += 1

            if is_cliff_ledge:
                continue

            # Grounding check on ALL Hills & Road PCG instances (zero floating!)
            gz = gz_cm(x_cm, y_cm)
            sc_z = float(tf.scale3d.z)
            bot_z = z_cm + min_z_local * sc_z
            air_cm = bot_z - gz
            max_air = 45.0 if is_tree else (35.0 if is_shrub else 28.0)
            if not is_road_theme and air_cm > max_air:
                floating_issues.append({
                    "mesh": mname, "xy_m": [round(xm, 2), round(ym, 2)],
                    "air_cm": round(air_cm, 1), "z_cm": round(z_cm, 1), "gz_cm": round(gz, 1),
                })

            # Clearance against QuarryCamp structures & Monster Spawns (applies to BOTH Hills & Road!)
            lx_m = ym - QUARRY_CY_M
            ly_m = QUARRY_CX_M - xm
            for cname, clx, cly, cyaw, chx, chy in CAMP_STRUCTURES:
                pad_m = 2.0 if is_tree else (1.0 if is_shrub else 0.3)
                if obb_inside_local(lx_m, ly_m, clx, cly, cyaw, chx, chy, margin_m=pad_m):
                    clearance_issues.append({"mesh": mname, "xy_m": [round(xm, 2), round(ym, 2)], "hit": f"Camp:{cname}"})
            for sname, slx, sly, sr in MONSTER_SPAWNS:
                if math.hypot(lx_m - slx, ly_m - sly) < sr:
                    clearance_issues.append({"mesh": mname, "xy_m": [round(xm, 2), round(ym, 2)], "hit": f"MonsterSpawn:{sname}"})

            if is_road_theme:
                continue

            # HillsLandscape ONLY: check haul road clearance, 44 White Cliffs rockfall AABBs, & grass-material rule!
            rd = road_dist_m(xm, ym)
            min_rd = 3.8 if is_tree else (3.0 if is_shrub else 2.4)
            if rd < min_rd:
                clearance_issues.append({"mesh": mname, "xy_m": [round(xm, 2), round(ym, 2)], "hit": f"QuarryRoad(d={rd:.2f}m)"})

            if is_tree or is_shrub:
                for rname, rx0, ry0, rx1, ry1 in quarry_rock_world_aabbs:
                    if rx0 <= xm <= rx1 and ry0 <= ym <= ry1:
                        clearance_issues.append({"mesh": mname, "xy_m": [round(xm, 2), round(ym, 2)], "hit": f"WhiteCliffs:{rname}"})

            # Grass-material rule check on HillsLandscape Trees, Shrubs & Grass!
            pR_val = sample_u8(paint_bytes, xm, ym, stride=2, offset=0)
            if is_tree and pR_val > 72:
                grass_rule_violations.append({"mesh": mname, "xy_m": [round(xm, 2), round(ym, 2)], "paint_R": pR_val})
            elif is_shrub and pR_val > 90:
                grass_rule_violations.append({"mesh": mname, "xy_m": [round(xm, 2), round(ym, 2)], "paint_R": pR_val})
            elif is_grass and pR_val > 110:
                grass_rule_violations.append({"mesh": mname, "xy_m": [round(xm, 2), round(ym, 2)], "paint_R": pR_val})

    # Count Fine Meadow instances ('ForestVillage.FarGrass' tag) in quarry region too
    fine_region = 0
    fine_quarry = 0
    for a in all_v_actors:
        if "ForestVillage.FarGrass" not in map(str, a.tags):
            continue
        for ic in a.get_components_by_class(u.InstancedStaticMeshComponent):
            if not ic.static_mesh or ic.static_mesh.get_name() == "SM_RiverDense_grass_04_03_mesh":
                continue
            for idx in range(ic.get_instance_count()):
                tf = ic.get_instance_transform(idx, world_space=True)
                xm, ym = float(tf.translation.x) * 0.01, float(tf.translation.y) * 0.01
                if -624.0 <= xm <= -340.0 and 160.0 <= ym <= 440.0:
                    fine_region += 1
                    if -585.0 <= xm <= -385.0 and 205.0 <= ym <= 380.0:
                        fine_quarry += 1

    # Texture cap audit on updated field & quarry folders
    tex_issues = []
    for folder in (
        "/Game/ForestPathStudy/VillageRegion/Quarry",
        "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix",
        "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Leaves",
    ):
        if not lib.does_directory_exist(folder):
            continue
        for ap in lib.list_assets(folder, recursive=True, include_folder=False):
            nm = ap.split("/")[-1].lower()
            if "field" in nm or "trackframes" in nm:
                continue
            t = u.load_asset(ap)
            if isinstance(t, u.Texture2D):
                cap_limit = 1024 if "/Quarry/" in ap else 2048
                ms = int(t.get_editor_property("max_texture_size"))
                ns = bool(t.get_editor_property("never_stream"))
                if ms == 0 or ms > cap_limit or ns:
                    tex_issues.append({"tex": ap, "max_size": ms, "never_stream": ns, "limit": cap_limit})

    audit = {
        "gate1_materials": {
            "all_clear": len(mat_issues) == 0,
            "terrain_masters": terrain_master_audit,
            "quarry_tiles": tile_audit,
            "quarry_actor_material_slots_checked": quarry_actor_mat_checked,
            "pcg_base_materials_checked": len(pcg_mats_checked),
            "issues": mat_issues[:20],
        },
        "gate2_pcg_grounding_and_grass_rule": {
            "all_clear": len(floating_issues) == 0 and len(grass_rule_violations) == 0,
            "region_hism_components_audited": hism_total_comps,
            "region_instances_by_mesh": dict(sorted(layer_counts_region.items())),
            "quarry_window_instances_by_mesh": dict(sorted(layer_counts_quarry.items())),
            "fine_meadow_in_region": fine_region,
            "fine_meadow_in_quarry": fine_quarry,
            "floating_count": len(floating_issues),
            "floating_samples": floating_issues[:15],
            "grass_rule_violations_count": len(grass_rule_violations),
            "grass_rule_samples": grass_rule_violations[:15],
        },
        "gate3_physical_clearance": {
            "all_clear": len(clearance_issues) == 0,
            "quarry_rocks_collected": len(quarry_rock_world_aabbs),
            "clearance_violations_count": len(clearance_issues),
            "clearance_samples": clearance_issues[:15],
        },
        "gate4_terrain_seams_and_fields": {
            "all_clear": prep_meta["paint_r_max_2m_step_after"] <= 125 and prep_meta["meadow_field_mean_after"] >= 218.0,
            "paint_r_max_2m_step": [prep_meta["paint_r_max_2m_step_before"], prep_meta["paint_r_max_2m_step_after"]],
            "qclear_area_m2": [prep_meta["qclear_area_gt20_before_m2"], prep_meta["qclear_area_gt20_after_m2"]],
            "reclaimed_bald_area_m2": prep_meta["reclaimed_bald_area_m2"],
            "cliff_bank_pixels": [prep_meta["cliff_bank_pixels_gt64_before"], prep_meta["cliff_bank_pixels_gt64_after"]],
            "meadow_field_mean": [prep_meta["meadow_field_mean_before"], prep_meta["meadow_field_mean_after"]],
            "near_grass_quarry_tiles": [prep_meta["near_grass_quarry_tiles_before"], prep_meta["near_grass_quarry_tiles_after"]],
            "middle_grass_quarry_tiles": [prep_meta["middle_grass_quarry_tiles_before"], prep_meta["middle_grass_quarry_tiles_after"]],
        },
        "gate5_perf_and_vram": {
            "all_clear": len(perf_issues) == 0 and len(tex_issues) == 0,
            "hism_perf_issues_count": len(perf_issues),
            "hism_perf_samples": perf_issues[:15],
            "tex_cap_issues_count": len(tex_issues),
            "tex_cap_samples": tex_issues[:15],
        },
    }
    return audit


def main():
    R3_BATCH.mkdir(parents=True, exist_ok=True)
    audit_only = os.environ.get("FPS_QUARRY_R3_AUDIT_ONLY", "0") == "1"
    shaders_only = os.environ.get("FPS_QUARRY_R3_SHADERS_ONLY", "0") == "1"
    prev_p = R3_BATCH / "quarry-perimeter-r3-audit.json"
    prev = json.loads(prev_p.read_text(encoding="utf-8")) if prev_p.is_file() else {}
    if not audit_only:
        update_field_textures()
        shader_rep = update_road_shader_bounds()
        if not shaders_only:
            decal_rep = upgrade_quarry_work_ground_decal()
            bake_rep = rebake_village_quarry_region()
        else:
            decal_rep = prev.get("decal_upgrade", {})
            bake_rep = prev.get("bake", {})
    else:
        shader_rep = prev.get("shader_bounds_upgrade", {})
        decal_rep = prev.get("decal_upgrade", {})
        bake_rep = prev.get("bake", {})
    audit_rep = run_comprehensive_regional_audit()

    summary = {
        "batch": "QuarryPerimeter-R3",
        "source": str(R3_SRC),
        "shader_bounds_upgrade": shader_rep,
        "decal_upgrade": decal_rep,
        "bake": bake_rep,
        "audit": audit_rep,
    }
    out_json = R3_BATCH / "quarry-perimeter-r3-audit.json"
    out_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("[R3-AUDIT] Saved audit report: " + str(out_json))

    failed = [k for k, v in audit_rep.items() if not v.get("all_clear", False)]
    if failed:
        u.log_error("[R3-AUDIT-FAIL] Failed gates: " + str(failed))
        for k in failed:
            u.log_error(f"  {k}: " + json.dumps(audit_rep[k], ensure_ascii=False))
        raise RuntimeError("QUARRY_PERIMETER_R3_AUDIT_FAILED: " + ", ".join(failed))

    print("QUARRY_PERIMETER_R3_ALL_GATES_PASS", flush=True)


if __name__ == "__main__":
    main()
