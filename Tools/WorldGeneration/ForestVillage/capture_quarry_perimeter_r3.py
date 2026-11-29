"""Read-only GPU offscreen screenshot capture for QuarryPerimeter-R3 visual QA (FULL in-game scene).

Loads published /Game/GameMaps/L_ForestPathVillage AND temporarily attaches
/Game/ForestPathStudy/VillageRegion/Quarry/L_ForestQuarry at exact AForestVillageRegion::QuarryOrigin
(-48400, 29000, 1358.3344, Yaw=+90 deg) in memory (NEVER saves any map or asset!), so White Cliffs
limestone faces, QuarryCamp_Compound buildings, and MI_ForestQuarryWorkGround decal render together
with the newly unified outer terrain, cliff exposure, continuous meadow, grass, and forest PCG!

Outputs 8 PNGs into: F:/FPSGAMEData/ArtReviews/HillsForestPath/QuarryPerimeter-R3/
"""
import json
import math
import os
import struct
from pathlib import Path

import unreal as u

OUT_DIR = Path(os.environ.get(
    "FPS_QUARRY_R3_REVIEW_DIR",
    "F:/FPSGAMEData/ArtReviews/HillsForestPath/QuarryPerimeter-R3",
))
TER_I16 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryPerimeter-R3/Terrain/region.i16")
VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
QUARRY_MAP = "/Game/ForestPathStudy/VillageRegion/Quarry/L_ForestQuarry"
SCRATCH_PKG = "/Game/ForestPathStudy/VillageRegion/Quarry/ReviewScratch_TmpWarm"

save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
lib = u.EditorAssetLibrary


def build_gz_cm():
    heights = struct.unpack("<" + str(1025 * 1025) + "h", TER_I16.read_bytes())

    def gz(x_cm: float, y_cm: float) -> float:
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

    return gz


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    gz = build_gz_cm()

    world = save_utils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError("Failed loading L_ForestPathVillage")

    # Render exact 100% fallback mesh during offline SceneCapture2D (eliminates offline Nanite coarse-cluster open-border artifacts!)
    u.SystemLibrary.execute_console_command(world, "r.Nanite 0")
    u.SystemLibrary.execute_console_command(world, "r.ForceLOD 0")
    u.SystemLibrary.execute_console_command(world, "foliage.LODDistanceScale 2.0")

    all_actors = actors_sub.get_all_level_actors()
    region = next((a for a in all_actors if isinstance(a, u.ForestVillageRegion)), None)

    # Temporarily stream L_ForestQuarry into the world at exact QuarryOrigin with Yaw=+90 deg (in memory ONLY!)
    q_origin = region.get_editor_property("quarry_origin") if region else u.Vector(-48400.0, 29000.0, 1358.334438)
    q_tf = u.Transform(
        location=u.Vector(float(q_origin.x), float(q_origin.y), float(q_origin.z)),
        rotation=u.Rotator(roll=0.0, pitch=0.0, yaw=90.0),
        scale=u.Vector(1.0, 1.0, 1.0),
    )
    q_stream = u.EditorLevelUtils.add_level_to_world_with_transform(
        world, QUARRY_MAP, u.LevelStreamingAlwaysLoaded, q_tf,
    )
    if not q_stream:
        raise RuntimeError("Could not attach L_ForestQuarry sublevel for capture!")
    u.log(f"[R3-CAPTURE] Attached L_ForestQuarry at {q_origin} Yaw=+90")

    # Bright natural daylight (softened sky fill so shadows aren't pitch black — never saved!)
    helpers = []
    for a in actors_sub.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-48.0, yaw=-130.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(5.5)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_intensity(2.2)

    sky_fill = actors_sub.spawn_actor_from_class(u.SkyLight, u.Vector(-48400, 29000, 5000))
    sky_fill.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky_fill.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky_fill.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sky_fill.light_component.set_intensity(1.8)
    helpers.append(sky_fill)

    cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(-45000, 29000, 1800))
    cap.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    helpers.append(cap)
    cc = cap.capture_component2d
    cc.capture_every_frame = False
    cc.capture_on_movement = False
    cc.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cc.fov_angle = 82.0
    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cc.texture_target = rt

    pp = cc.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", 0.5)
    cc.set_editor_property("post_process_settings", pp)

    def pt(xm, ym, dz_cm=185.0):
        return u.Vector(xm * 100.0, ym * 100.0, gz(xm * 100.0, ym * 100.0) + dz_cm)

    # 8 Comprehensive Full-Scene QA Views (with White Cliffs + QuarryCamp + MI_ForestQuarryWorkGround!)
    views = [
        # 1) South-east bank right beside EastLifts rock wall end (matches user's screenshot media_1795798792602_0deec269.jpg!)
        ("01_full_south_bank_seam",     pt(-452.0, 297.0, 185.0), pt(-451.0, 315.0, 110.0)),
        # 2) North-east bank right beside WestWorkingFace rock wall end!
        ("02_full_north_bank_seam",     pt(-453.0, 281.0, 185.0), pt(-450.0, 261.0, 130.0)),
        # 3) East quarry haul road approach looking into Quarry Gate, Camp & both forested grass flanks!
        ("03_full_east_entrance_road",  pt(-428.0, 290.0, 230.0), pt(-466.0, 290.0, 160.0)),
        # 4) High 3/4 aerial overview of entire Quarry + White Cliffs + Camp + Perimeter Forest!
        ("04_full_quarry_overview",     u.Vector(-41200.0, 34800.0, 6000.0), pt(-482.0, 290.0, 120.0)),
        # 5) Inside Quarry Camp courtyard looking NW at MasonWorkshop, CliffScaffold & floor material unity!
        ("05_full_camp_courtyard_nw",   pt(-463.0, 292.0, 195.0), pt(-474.0, 279.0, 180.0)),
        # 6) Inside Quarry Camp courtyard looking SW at WorkerShelter, HeavyDerrick & south bank!
        ("06_full_camp_courtyard_sw",   pt(-460.0, 285.0, 195.0), pt(-473.0, 300.0, 180.0)),
        # 7) West deep quarry floor looking west at back cove, rock walls, floor & rear forest rim!
        ("07_full_west_rear_cove",      pt(-502.0, 296.0, 220.0), pt(-534.0, 298.0, 200.0)),
        # 8) North-west aerial looking SE across north forest rim, cliff top lip & quarry entrance (well above tree canopy!)
        ("08_full_nw_rim_overview",     pt(-534.0, 238.0, 3400.0), pt(-480.0, 290.0, 120.0)),
        # 9) East quarry haul road continuity check outside quarry window (verifies zero world-UV shift after -544m expansion!)
        ("09_roadmix_continuity_check", pt(-368.0, 292.0, 240.0), pt(-412.0, 290.0, 140.0)),
    ]

    exported = []
    try:
        # Warm full scene + Nanite streaming from quarry center first!
        if region and hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [region], SCRATCH_PKG, pt(-475.0, 290.0, 800.0), 128)
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [region], SCRATCH_PKG, pt(-496.0, 290.0, 600.0), 128)
        for name, eye, target in views:
            cap.set_actor_location(eye, False, True)
            rot = u.MathLibrary.find_look_at_rotation(eye, target)
            cap.set_actor_rotation(rot, False)
            if region and hasattr(u, "ApartmentExteriorAuthoringTools"):
                u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [region], SCRATCH_PKG, eye, 64)
            for _ in range(6):
                cc.capture_scene()
            u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), name + ".png")
            exported.append({
                "name": name,
                "file": str(OUT_DIR / (name + ".png")),
                "eye_cm": [round(float(eye.x), 1), round(float(eye.y), 1), round(float(eye.z), 1)],
                "target_cm": [round(float(target.x), 1), round(float(target.y), 1), round(float(target.z), 1)],
            })
            u.log(f"[R3-CAPTURE] Exported {name}.png")
    finally:
        for h in reversed(helpers):
            actors_sub.destroy_actor(h)
        if lib.does_asset_exist(SCRATCH_PKG):
            lib.delete_asset(SCRATCH_PKG)

    (OUT_DIR / "capture-manifest.json").write_text(json.dumps(exported, indent=2), encoding="utf-8")
    print("QUARRY_R3_FULL_CAPTURE_OK", len(exported), flush=True)


if __name__ == "__main__":
    main()
