"""Read-only 14-view D3D12 GPU offscreen room-by-room visual QA capture for QuarryCavern-R2.

Exterior (mounted in memory inside L_ForestPathVillage):
  01_ext_entrance_ruined.png          - Ruined cliff entrance (collapsed boulders & broken timbers)
  02_ext_entrance_restored_close.png  - Restored arched stone portal, spiked portcullis, unlit void, AAA cart & brazier
  03_ext_entrance_restored_wide.png   - Wide White Cliffs context proving natural rock blending & zero camp conflict

Interior (/Game/GameMaps/Design/L_QuarryCavern_Subject — every room wide + hero craft closeups!):
  04_int_start_vestibule_wide.png     - Room 1: Vaulted StartVestibule + trusses + rails + notice board
  05_int_start_workbench_close.png    - Room 1 Closeup: AAA multi-plank foreman's workbench, ledger, tools & supplies
  06_int_shaft_junction_wide.png      - Room 2: Vaulted ShaftJunction headframe, turntable & 4 supply bays
  07_int_shaft_winch_close.png        - Room 2 Closeup: Geared hand-winch drum, spoked bull-wheels & braided cable
  08_int_slope_ramp_540.png           - Left Branch: Vaulted -5.4 m SlopeRamp_540 with real mortised balustrade posts
  09_int_mg1_haulage_wide.png         - Room 3: HaulageDrift raised multi-plank walkway, enclosed stairs & ore chute
  10_int_mg1_chute_cart_close.png     - Room 3 Closeup: Braced A-frame ore chute, spiked gate & AAA flanged-wheel cart
  11_int_mg2_hoist_1f.png             - Room 4: OreHoistShaft 1F looking up at riveted 24-bar iron hoist cage
  12_int_mg2_hoist_2f_guardrail.png   - Room 4: OreHoistShaft 2F catwalk, winch & Traversal.GuardrailDrop railing
  13_int_mg3_smelt_wide.png           - Room 5: CollapsedSmeltBay twin arched brick/masonry furnaces & rockfall
  14_int_mg3_kiln_foundry_close.png   - Room 5 Closeup: Arched kiln firebox grate, conical flue, bellows & coal bunkers
"""
import json
import math
import os
import struct
from pathlib import Path

import unreal as u

OUT_DIR = Path(os.environ.get(
    "FPS_CAVERN_R2_REVIEW_DIR",
    "F:/FPSGAMEData/ArtReviews/QuarryCavernDungeon20261128/R2",
))
TER_I16 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryPerimeter-R3/Terrain/region.i16")
VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
QUARRY_MAP = "/Game/ForestPathStudy/VillageRegion/Quarry/L_ForestQuarry"
SUBJECT_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"

QUARRY_CX_CM = -48400.0
QUARRY_CY_CM = 29000.0
QUARRY_CZ_CM = 1358.3344383239746
ENTRANCE_XY = (-1025.0, 1680.0)

save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def build_gz_local():
    heights = struct.unpack("<" + str(1025 * 1025) + "h", TER_I16.read_bytes())

    def gz_world(x_cm: float, y_cm: float) -> float:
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

    def gz_local(lx_cm: float, ly_cm: float) -> float:
        return gz_world(QUARRY_CX_CM - ly_cm, QUARRY_CY_CM + lx_cm) - QUARRY_CZ_CM

    return gz_local


def q_to_world(lx: float, ly: float, lz: float) -> u.Vector:
    return u.Vector(QUARRY_CX_CM - ly, QUARRY_CY_CM + lx, QUARRY_CZ_CM + lz)


def toggle_actor_state(actor, repaired: bool):
    TAG_RUIN = "QuarryCamp.Ruin"
    TAG_RESTORED = "QuarryCamp.Restored"
    for comp in actor.get_components_by_class(u.SceneComponent):
        ctags = set(map(str, comp.get_editor_property("component_tags")))
        is_ruin = TAG_RUIN in ctags
        is_rest = TAG_RESTORED in ctags
        if not (is_ruin or is_rest):
            continue
        show = (is_rest if repaired else is_ruin)
        comp.set_visibility(show)
        comp.set_hidden_in_game(not show)


def setup_capture_actor(world, exposure_bias=0.35):
    cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 0, 200))
    cap.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cc = cap.capture_component2d
    cc.capture_every_frame = False
    cc.capture_on_movement = False
    cc.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cc.texture_target = rt
    pp = cc.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", float(exposure_bias))
    cc.set_editor_property("post_process_settings", pp)
    return cap, cc, rt, pp


def shoot(world, cap, cc, rt, filename, eye, target, fov=72.0):
    cap.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, target), False, False)
    cc.fov_angle = float(fov)
    cc.capture_scene()
    u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), filename)
    print(f"[CAV-QA-R2] Exported {filename}", flush=True)


def capture_exterior_entrance(exported):
    gz_local = build_gz_local()
    world = save_utils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError("Failed loading L_ForestPathVillage")

    u.SystemLibrary.execute_console_command(world, "r.Nanite 0")
    u.SystemLibrary.execute_console_command(world, "r.ForceLOD 0")

    all_actors = actors_sub.get_all_level_actors()
    region = next((a for a in all_actors if isinstance(a, u.ForestVillageRegion)), None)
    q_origin = region.get_editor_property("quarry_origin") if region else u.Vector(QUARRY_CX_CM, QUARRY_CY_CM, QUARRY_CZ_CM)
    q_tf = u.Transform(
        location=u.Vector(float(q_origin.x), float(q_origin.y), float(q_origin.z)),
        rotation=u.Rotator(roll=0.0, pitch=0.0, yaw=90.0),
        scale=u.Vector(1.0, 1.0, 1.0),
    )
    q_stream = u.EditorLevelUtils.add_level_to_world_with_transform(world, QUARRY_MAP, u.LevelStreamingAlwaysLoaded, q_tf)
    if not q_stream:
        raise RuntimeError("Could not mount L_ForestQuarry!")

    compound = next((a for a in actors_sub.get_all_level_actors() if a.get_actor_label() == "QuarryCamp_Compound"), None)
    entrance = next((a for a in actors_sub.get_all_level_actors() if a.get_actor_label() == "QuarryCavern_Entrance"), None)
    if not entrance:
        raise RuntimeError("QuarryCavern_Entrance not found in mounted L_ForestQuarry!")

    helpers = []
    for a in actors_sub.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-36.0, yaw=-116.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(5.0)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_intensity(2.0)

    sky_fill = actors_sub.spawn_actor_from_class(u.SkyLight, u.Vector(QUARRY_CX_CM, QUARRY_CY_CM, 5000.0))
    sky_fill.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky_fill.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky_fill.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sky_fill.light_component.set_intensity(1.8)
    helpers.append(sky_fill)

    cap, cc, rt, _ = setup_capture_actor(world, exposure_bias=0.42)
    helpers.append(cap)

    ex, ey = ENTRANCE_XY
    ez = gz_local(ex + 290.0, ey) - 1.0

    # Warmup shaders cleanly
    warm_eye = q_to_world(ex + 620.0, ey + 150.0, ez + 185.0)
    cap.set_actor_location_and_rotation(
        warm_eye,
        u.MathLibrary.find_look_at_rotation(warm_eye, q_to_world(ex, ey, ez + 165.0)),
        False, False,
    )
    cc.capture_scene()
    if hasattr(u, "ApartmentExteriorAuthoringTools"):
        u.ApartmentExteriorAuthoringTools.bake_city_reflection(
            world, [entrance], "/Game/ForestPathStudy/VillageRegion/QuarryCavern/_WarmupExt", warm_eye, 64
        )

    # 01: Ruined exterior
    if compound:
        toggle_actor_state(compound, False)
    toggle_actor_state(entrance, False)
    shoot(world, cap, cc, rt, "01_ext_entrance_ruined.png",
          q_to_world(ex + 630.0, ey + 145.0, ez + 185.0), q_to_world(ex + 10.0, ey, ez + 165.0), fov=66.0)
    exported.append("01_ext_entrance_ruined.png")

    # 02: Restored exterior close-up
    if compound:
        toggle_actor_state(compound, True)
    toggle_actor_state(entrance, True)
    shoot(world, cap, cc, rt, "02_ext_entrance_restored_close.png",
          q_to_world(ex + 630.0, ey + 145.0, ez + 185.0), q_to_world(ex + 10.0, ey, ez + 165.0), fov=66.0)
    exported.append("02_ext_entrance_restored_close.png")

    # 03: Restored exterior wide White Cliffs context
    shoot(world, cap, cc, rt, "03_ext_entrance_restored_wide.png",
          q_to_world(ex + 1320.0, ey + 520.0, ez + 430.0), q_to_world(ex + 40.0, ey - 30.0, ez + 175.0), fov=68.0)
    exported.append("03_ext_entrance_restored_wide.png")

    for h in helpers:
        actors_sub.destroy_actor(h)


def capture_interior_subject(exported):
    world = save_utils.load_map(SUBJECT_MAP)
    if not world:
        raise RuntimeError("Failed loading L_QuarryCavern_Subject")

    u.SystemLibrary.execute_console_command(world, "r.Nanite 0")
    u.SystemLibrary.execute_console_command(world, "r.ForceLOD 0")
    u.SystemLibrary.execute_console_command(world, "r.ScreenPercentage 100")

    cap, cc, rt, _ = setup_capture_actor(world, exposure_bias=0.32)

    # Shader warmup sweep across the dungeon
    warm_actors = [a for a in actors_sub.get_all_level_actors() if isinstance(a, u.StaticMeshActor)][:4]
    for wx, wy, wz, tx, ty, tz in [
        (-520, -140, 210, 620, 20, 175),
        (1680, -340, 250, 2680, 120, 220),
        (7340, 320, 240, 8420, -60, 340),
        (10380, 360, 240, 11420, -380, 210),
    ]:
        cap.set_actor_location_and_rotation(
            u.Vector(wx, wy, wz),
            u.MathLibrary.find_look_at_rotation(u.Vector(wx, wy, wz), u.Vector(tx, ty, tz)),
            False, False,
        )
        cc.capture_scene()
    if hasattr(u, "ApartmentExteriorAuthoringTools") and warm_actors:
        u.ApartmentExteriorAuthoringTools.bake_city_reflection(
            world, warm_actors, "/Game/ForestPathStudy/VillageRegion/QuarryCavern/_WarmupInt", u.Vector(0, 0, 200), 64
        )

    shots = [
        # Room 1: StartVestibule Wide & AAA Workbench Closeup
        ("04_int_start_vestibule_wide.png",   (-610,  -150, 215), (  620,    40, 165), 76.0),
        ("05_int_start_workbench_close.png",  ( -60,  -185, 165), ( -280,  -505,  95), 62.0),
        # Room 2: ShaftJunction Wide & Geared Hand-Winch Closeup (unobstructed view of winch + cable!)
        ("06_int_shaft_junction_wide.png",    (1610,  -420, 260), ( 2780,   160, 240), 76.0),
        ("07_int_shaft_winch_close.png",      (2080,  -580, 185), ( 1875,  -285, 115), 62.0),
        # Left Branch: -5.4 m Walkable Descending SlopeRamp_540 with real vertical balustrade posts
        ("08_int_slope_ramp_540.png",         (1960, -1520, 178), (  760, -1520, -245), 74.0),
        # Room 3: HaulageDrift Wide & Braced Chute/Cart Closeup
        ("09_int_mg1_haulage_wide.png",       (4280,  -320, 225), ( 5660,   240, 185), 76.0),
        ("10_int_mg1_chute_cart_close.png",   (5200,  -110, 165), ( 5560,   320, 105), 66.0),
        # Room 4: OreHoistShaft 1F (Cage) & 2F (Catwalk + Guardrail + Winch)
        ("11_int_mg2_hoist_1f.png",           (7240,   360, 230), ( 8420,   -80, 355), 76.0),
        ("12_int_mg2_hoist_2f_guardrail.png", (7410,  -815, 430), ( 8360,  -200, 390), 74.0),
        # Room 5: CollapsedSmeltBay Wide & Arched Kiln Foundry Closeup
        ("13_int_mg3_smelt_wide.png",         (10220,  420, 240), (11520,  -460, 230), 76.0),
        ("14_int_mg3_kiln_foundry_close.png", (11120, -180, 165), (10725,  -700, 145), 68.0),
    ]
    for fname, eye, tgt, fov in shots:
        shoot(world, cap, cc, rt, fname, u.Vector(*eye), u.Vector(*tgt), fov=fov)
        exported.append(fname)

    actors_sub.destroy_actor(cap)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    mode = os.environ.get("FPS_CAVERN_CAPTURE_MODE", "all").strip().lower()
    exported = []
    if mode in ("all", "exterior"):
        capture_exterior_entrance(exported)
    if mode in ("all", "interior"):
        capture_interior_subject(exported)
    (OUT_DIR / f"capture-manifest-{mode}.json").write_text(json.dumps({"mode": mode, "shots": exported}, indent=2), encoding="utf-8")
    print(f"QUARRY_CAVERN_R2_QA_CAPTURE_OK mode={mode} count={len(exported)}", flush=True)


if __name__ == "__main__":
    main()
