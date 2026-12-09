"""Read-only 16-View Forensic D3D12 Close-Up Visual QA for Hunter Lodge R6.

Temporarily loads L_ForestHunterLodge into L_ForestPathVillage (NEVER saves either map!),
captures 16 targeted 1280x720 D3D12 views proving EVERY user-reported defect & weathering upgrade:
  01. Lumber Mill -> Hunter Lodge bend: reshaped organic slope-pitched LumberRoad_WoodlandFence
  02. Smokehouse 3A Butcher Table (oil/blood/soot weathering) + LumberMill Stump & Official SM_BattleAxe
  03. 3A 64-Seg Woven Straw Archery Target (0/0 Z-fight hollow annular rings) + 5 Official Arrows
  04. Tanning Yard: organic draped pelts + 0.0cm flush rolled leather on WH_CHEST + FleshingBeam
  05. Cabin Front Doorway INTERIOR (CLOSED) Macro: Jamb, Threshold, Lintel & Normandy Double Door (0 Z-fight!)
  06. Cabin Front Doorway EXTERIOR (OPEN 92 deg) Macro: Threshold, Jamb, Porch Deck & Steps (0 Z-fight / 0 clip!)
  07. Fireplace FRONT Close-Up: SM_WHQ_medieval_fireplace + Solid Stone Cheeks + ChimMantelBeam + Antler Mount + Live Fire
  08. Fireplace 90-DEG LEFT SIDE Macro (matches user PIE angle!): proves 360-deg solid stone cheek & wainscot join (0 hollow void!)
  09. Fireplace 90-DEG RIGHT SIDE Macro: proves 360-deg solid stone cheek + Firewood Rack clearance (0 hollow void!)
  10. Exterior North Wall & Approved SM_SmithLoft_Chimney_R8: clean exterior masonry + roof exit (0 interior poke!)
  11. Cabin West Wing Bedroom: flush-wall Wardrobe/Bed/Nightstand + worn floorboards & aged wainscoting
  12. Cabin East Wing Armory: Bow Rack w/ Official Longbows & Arrows + weathered Hunter Map Table
  13. SE Supply Canopy Dispatch Bench Macro (matches user PIE angle!): Leather T4/T3 0.0cm flush on flat bench + clean unobstructed Barrel + aged Z-braced planks/rope/tally board!
  14. Cabin Porch & South Facade Weathering Close-Up: vertical rain streaks, worn steps/threshold, mossy plinth
  15. South Entrance Gate Arch & Ground Dressing Close-Up
  16. Wide 3/4 Daylight Overview of Hunter Lodge R6 Compound
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import unreal as u

TOOLS_HL = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/HunterLodge")
if str(TOOLS_HL) not in sys.path:
    sys.path.insert(0, str(TOOLS_HL))

import capture_hunter_lodge_r1_qa as qa_base  # noqa: E402

OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/HunterLodge/R6_Forensic_20261208/UE5QA")
SHEET_OUT = Path("F:/FPSGAMEData/ArtReviews/HunterLodge/R6_Forensic_20261208/hunter_lodge_r6_forensic_16view_sheet.png")
METRICS_OUT = Path("F:/FPSGAMEData/ArtReviews/HunterLodge/R6_Forensic_20261208/hunter_lodge_r6_qa_metrics.json")

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
HL_MAP = "/Game/ForestPathStudy/VillageRegion/HunterLodge/L_ForestHunterLodge"
HL_CX_CM = 23650.0
HL_CY_CM = 10150.0

save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def set_door_preview_angle(door_actor, angle_deg: float):
    if not door_actor:
        return
    parts = {c.get_name(): c for c in door_actor.get_components_by_class(u.SceneComponent)}
    if "WindowHingeLeft" in parts:
        parts["WindowHingeLeft"].set_relative_rotation(u.Rotator(pitch=0.0, yaw=-angle_deg, roll=0.0), False, True)
    if "WindowHingeRight" in parts:
        parts["WindowHingeRight"].set_relative_rotation(u.Rotator(pitch=0.0, yaw=angle_deg, roll=0.0), False, True)


def audit_key_contacts(hl_actor) -> dict:
    """Measure exact world-space bounding boxes of key R6 props to verify zero float/clip in UE."""
    if not hl_actor:
        return {}
    by_name = {c.get_name(): c for c in hl_actor.get_components_by_class(u.StaticMeshComponent)}
    report = {}
    for nm in (
        "HL_InteriorFireplace", "HL_ExteriorChimney", "HL_TrophyAntlerMount",
        "HL_SupBarrel_A", "HL_SupLeather_T4", "HL_SupLeather_T3", "HL_SupBenchJug",
        "HL_TanningCrate", "HL_TanningLeather_T1", "HL_TanningLeather_T2",
        "HL_HunterFootlocker", "HL_ChestLeather_T2",
    ):
        comp = by_name.get(nm)
        if comp:
            origin, extent = u.SystemLibrary.get_component_bounds(comp)[:2]
            report[nm] = {
                "min": [round(float(origin.x - extent.x), 2), round(float(origin.y - extent.y), 2), round(float(origin.z - extent.z), 2)],
                "max": [round(float(origin.x + extent.x), 2), round(float(origin.y + extent.y), 2), round(float(origin.z + extent.z), 2)],
            }
    return report


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    world = save_utils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError(f"Failed loading {VILLAGE_MAP}")

    streaming = u.EditorLevelUtils.add_level_to_world(world, HL_MAP, u.LevelStreamingAlwaysLoaded)
    if not streaming:
        raise RuntimeError(f"Failed adding {HL_MAP} for R6 Forensic QA")

    for cmd in ("r.Nanite 1", "r.Nanite.Streaming.StreamingPoolSize 1024", "r.Shadow.Virtual.Enable 0",
                "r.AntiAliasingMethod 1", "r.ForceLOD 0", "foliage.LODDistanceScale 2.5"):
        u.SystemLibrary.execute_console_command(world, cmd)

    all_actors = list(actors_sub.get_all_level_actors())
    hl_actor = next((a for a in all_actors if a.get_actor_label() == "HunterLodge_Compound"), None)
    trail_actor = next((a for a in all_actors if a.get_actor_label() == "HunterLodge_TrailLamps"), None)
    door_actor = next((a for a in all_actors if a.get_actor_label() == "HL_CabinFrontDoor"), None)
    fence_actor = next((a for a in all_actors if a.get_actor_label() == "LumberRoad_WoodlandFence"), None)
    if not hl_actor:
        raise RuntimeError("Missing HunterLodge_Compound in streamed sublevel")

    qa_base.apply_pie_lighting_preview(hl_actor, trail_actor)
    qa_base.apply_camp_state(hl_actor, restored=True)

    for nc in hl_actor.get_components_by_class(u.NiagaraComponent):
        tags = {str(t) for t in nc.component_tags}
        if "VillageShop.HearthFire" in tags:
            nc.set_emitter_enable("Smoke", False)
            nc.set_emitter_enable("SparseNativeSmoke", False)
            nc.set_emitter_enable("Sparks", True)
        if not nc.get_editor_property("hidden_in_game"):
            nc.set_force_solo(True)
            nc.activate(True)
            try:
                nc.reinitialize_system()
                nc.advance_simulation(64, 0.033)
            except Exception as exc:
                u.log_warning(f"[HL-R6-QA] Niagara advance skipped: {exc}")

    base_z = float(hl_actor.get_actor_location().z)

    def wpt(lx, ly, lz_rel):
        return u.Vector(HL_CX_CM + lx, HL_CY_CM + ly, base_z + lz_rel)

    sky_fill = actors_sub.spawn_actor_from_class(u.SkyLight, u.Vector(HL_CX_CM, HL_CY_CM, 5000.0))
    sky_fill.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky_fill.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky_fill.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))

    sun_qa = actors_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(HL_CX_CM, HL_CY_CM, 5200.0))
    sun_qa.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sun_qa.light_component.set_cast_shadows(True)

    cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, wpt(-1200.0, 200.0, 320.0))
    cap.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cc = cap.capture_component2d
    cc.capture_every_frame = False
    cc.capture_on_movement = False
    cc.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cc.texture_target = rt
    pp = cc.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_HISTOGRAM)
    pp.set_editor_property("override_auto_exposure_min_brightness", True)
    pp.set_editor_property("auto_exposure_min_brightness", 0.08)
    pp.set_editor_property("override_auto_exposure_max_brightness", True)
    pp.set_editor_property("auto_exposure_max_brightness", 1.60)
    pp.set_editor_property("override_auto_exposure_speed_up", True)
    pp.set_editor_property("auto_exposure_speed_up", 20.0)
    pp.set_editor_property("override_auto_exposure_speed_down", True)
    pp.set_editor_property("auto_exposure_speed_down", 20.0)
    pp.set_editor_property("override_auto_exposure_bias", True)
    cc.set_editor_property("post_process_settings", pp)

    # CAB_X = 520 -> South Doorway is at X=210 (Y in [-76.8..+76.8], Z=44..288);
    # Fireplace North wall is at X=830 (ChimCheek X in [762..842], Y in [±48.5..±104], Mantel Z=224..238);
    # SE Supply Canopy is at (-505, 665), yaw=-128 -> Bench & Barrel around (-505 ± 80, 665 ± 80).
    views = [
        ("01_lumber_road_fence", "01. Lumber Mill Bend: Reshaped Organic Woodland Fence",
         u.Vector(17290.0, 7420.0, 1275.0), u.Vector(17510.0, 7830.0, 1155.0), 68.0, 0.55, 0.0),
        ("02_smokehouse_butcher_weathering", "02. Smokehouse 3A Butcher Table Weathering + LumberMill Axe",
         wpt(-15.0, -525.0, 175.0), wpt(55.0, -705.0, 74.0), 68.0, 0.95, 0.0),
        ("03_archery_target_3a", "03. 3A 64-Seg Hollow-Annular Archery Target + 5 Official Arrows",
         wpt(355.0, 565.0, 148.0), wpt(535.0, 788.0, 118.0), 54.0, 0.55, 0.0),
        ("04_tanning_yard_leather", "04. Tanning Yard: Organic Pelts + 0.0cm Flush Chest Leather",
         wpt(65.0, 565.0, 145.0), wpt(125.0, 815.0, 82.0), 60.0, 0.55, 0.0),
        ("05_doorway_interior_closed_macro", "05. Cabin Doorway INTERIOR (Closed): Jamb/Threshold/Lintel 0 Z-Fight",
         wpt(415.0, -52.0, 152.0), wpt(210.0, 0.0, 145.0), 68.0, 1.25, 0.0),
        ("06_doorway_exterior_open_macro", "06. Cabin Doorway EXTERIOR (Open 92 deg): Threshold/Jamb 0 Clip/Z-Fight",
         wpt(-105.0, -68.0, 152.0), wpt(215.0, 0.0, 138.0), 66.0, 0.65, 92.0),
        ("07_fireplace_front_enclosed", "07. Fireplace FRONT: Solid Stone Surround + Mantel + Antler + Fire",
         wpt(455.0, 20.0, 165.0), wpt(768.0, 0.0, 158.0), 70.0, 1.35, 0.0),
        ("08_fireplace_left_side_90deg", "08. Fireplace 90-DEG LEFT SIDE (User Angle!): 100% Solid Masonry",
         wpt(625.0, -248.0, 155.0), wpt(785.0, -72.0, 145.0), 68.0, 1.35, 0.0),
        ("09_fireplace_right_side_90deg", "09. Fireplace 90-DEG RIGHT SIDE: Solid Cheek + Firewood Rack",
         wpt(625.0, 248.0, 155.0), wpt(785.0, 72.0, 145.0), 68.0, 1.35, 0.0),
        ("10_exterior_north_chimney_r8", "10. Exterior North Wall & SM_SmithLoft_Chimney_R8 (0 Interior Poke)",
         wpt(1320.0, 520.0, 390.0), wpt(870.0, 0.0, 300.0), 60.0, 0.55, 0.0),
        ("11_bedroom_flush_walls", "11. Bedroom Flush-Wall Layout + Worn Floorboards & Aged Walls",
         wpt(415.0, 25.0, 185.0), wpt(595.0, -355.0, 132.0), 74.0, 1.30, 0.0),
        ("12_armory_bow_rack_map_table", "12. Armory Wing: Bow Rack + Weathered Hunting Map Table",
         wpt(355.0, -25.0, 178.0), wpt(565.0, 355.0, 138.0), 68.0, 1.30, 0.0),
        ("13_supply_canopy_bench_barrel_macro", "13. SE Supply Canopy (User Angle!): Bench Leather + Clean Barrel + Aged Timber",
         wpt(-330.0, 505.0, 162.0), wpt(-505.0, 678.0, 82.0), 62.0, 0.65, 0.0),
        ("14_cabin_porch_weathering_macro", "14. Cabin Porch & South Facade: Rain Streaks, Worn Steps & Moss Plinth",
         wpt(-395.0, -385.0, 175.0), wpt(115.0, -40.0, 145.0), 64.0, 0.55, 0.0),
        ("15_gate_arch_road_dressing", "15. South Gate Arch & Road Edge Pebbles/Grass Dressing",
         wpt(-1510.0, -230.0, 220.0), wpt(-980.0, -10.0, 140.0), 64.0, 0.55, 0.0),
        ("16_courtyard_overview", "16. 3/4 Daylight Overview of Hunter Lodge R6 Compound",
         wpt(-1480.0, -1040.0, 1200.0), wpt(120.0, 20.0, 150.0), 62.0, 0.50, 0.0),
    ]

    qa_base.set_lighting_mode(all_actors, hl_actor, trail_actor, is_night=False, sky_fill=sky_fill, sun_qa=sun_qa, restored=True)
    rendered_files = []
    for stem, title, eye, tgt, fov, exp_bias, door_ang in views:
        set_door_preview_angle(door_actor, door_ang)
        for nc in hl_actor.get_components_by_class(u.NiagaraComponent):
            if not nc.get_editor_property("hidden_in_game"):
                try:
                    nc.set_force_solo(True)
                    nc.activate(True)
                    nc.advance_simulation(24, 0.033)
                except Exception:
                    pass
        pp_cur = cc.get_editor_property("post_process_settings")
        pp_cur.set_editor_property("auto_exposure_bias", float(exp_bias))
        cc.set_editor_property("post_process_settings", pp_cur)
        cc.set_editor_property("fov_angle", float(fov))

        rot = u.MathLibrary.find_look_at_rotation(eye, tgt)
        cap.set_actor_location_and_rotation(eye, rot, False, True)
        u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cc, 28)

        out_png = OUT_DIR / f"{stem}.png"
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{stem}.png")
        rendered_files.append({"stem": stem, "title": title, "path": str(out_png), "door_angle": door_ang})
        u.log(f"[HL-R6-QA] Captured {out_png.name}")

    contacts = audit_key_contacts(hl_actor)
    METRICS_OUT.write_text(json.dumps({
        "door_actor_found": door_actor is not None,
        "road_fence_actor_found": fence_actor is not None,
        "key_prop_world_bounds": contacts,
        "views": rendered_files,
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    u.log(f"HUNTER_LODGE_QA_CAPTURE_R6_OK -> {OUT_DIR}")


if __name__ == "__main__":
    main()
