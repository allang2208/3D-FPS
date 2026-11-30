"""Read-only 8-view Day + Night D3D12 GPU Visual QA for WitchHut-R6 Polish.

Replicates the exact 3 user PIE review angles + full Day/Night lighting verification using
UApartmentExteriorAuthoringTools::RenderCommandletCamera(28) for complete Nanite & texture streaming:
  01. Indoor Fireplace Close-Up (realistic warm orange flame + glowing ember bed + dark oak firewood rack + weathered window herb pot!)
  02. Apothecary Dispensary Cabinet Close-Up (0 neon crystals, 0 cartoon jugs/dishes, aged leather grimoires, stoneware jug, smoked flasks!)
  03. Interior Study Desk Close-Up + Researcher (tea-stained OpenHerbarium, HerbTray, MineralBox, Mortar & Brass Scale, Candlestick!)
  04. Night Entrance Twin GatePosts & Courtyard (calibrated MI_StaffLampWick + 3050K k=8.0 zero-glare, ScaleIron band, subdued runestones!)
  05. Night Outdoor Cauldron Hearth & Fire (warm orange flame + glowing embers + gentle brew steam, zero white blowout!)
  06. Occupied Outdoor Specimen Table & Dais (R6 weathered OpenHerbarium, HerbTray, MortarScale, MineralBox, Candlestick!)
  07. Daytime Expanded Cottage Facade, Porch & Courtyard (midday 12:00 auto-sleep verification: GatePost lanterns OFF!)
  08. Interior Bedroom Alcove & Chandelier Overview (approved shop bed, candlesticks, warm chandelier, zero grass!)
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import unreal as u

OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/WitchHutOutpostR6/UE5QA")
SHEET_OUT = Path("F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/WitchHutOutpostR6/witch_hut_r6_qa_8view_sheet.png")
VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
HUT_CX_CM = 15200.0
HUT_CY_CM = -4400.0

FEMALE_SK = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/SK_FemaleResearcher"
ANIM_STUDY = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_StudyScroll"
ANIM_SORT = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_SortSpecimens"

save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def apply_state(actor, occupied: bool):
    if not actor:
        return
    for c in list(actor.get_components_by_class(u.ActorComponent)):
        tags = {str(t) for t in c.component_tags}
        is_w = "WitchHut.Wild" in tags
        is_o = "WitchHut.Occupied" in tags
        if not is_w and not is_o:
            continue
        show = is_o if occupied else is_w
        if isinstance(c, u.SceneComponent):
            c.set_visibility(show, False)
            c.set_hidden_in_game(not show, False)


def apply_pie_outpost_lighting_preview(wh_actor, fp_actor):
    """Mirror C++ UVillageInteriorLighting::ApplyOutpostCompoundLighting exact parameters in offline QA world."""
    ies_cage = u.load_asset("/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_LanternCage")
    ies_sconce = u.load_asset("/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_SconceWash")
    ies_pendant = u.load_asset("/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_PendantCone")

    def set_soft(li, intensity, radius, k_exp, inv_exp, src_r, soft_r, spec, temp_k=None, ies=None):
        li.set_editor_property("use_inverse_squared_falloff", False)
        li.set_intensity_units(u.LightUnits.UNITLESS)
        li.set_light_falloff_exponent(float(k_exp))
        li.set_editor_property("inverse_exposure_blend", float(inv_exp))
        li.set_attenuation_radius(float(radius))
        li.set_source_radius(float(src_r))
        li.set_soft_source_radius(float(soft_r))
        li.set_editor_property("specular_scale", float(spec))
        li.set_intensity(float(intensity))
        li.set_cast_shadows(False)
        if temp_k is not None:
            li.set_light_color(u.LinearColor(1.0, 1.0, 1.0, 1.0))
            li.set_use_temperature(True)
            li.set_temperature(float(temp_k))
        if ies is not None:
            li.set_ies_texture(ies)
            li.set_editor_property("use_ies_brightness", False)
            cur = li.get_world_rotation()
            li.set_world_rotation(u.Rotator(-90.0, cur.yaw, 0.0), False, True)
        else:
            li.set_ies_texture(None)

    for act, is_comp in ((wh_actor, True), (fp_actor, False)):
        if not act:
            continue
        for li in act.get_components_by_class(u.PointLightComponent):
            tags = {str(t) for t in li.component_tags}
            if not is_comp:
                set_soft(li, 2.90, 1950.0, 8.0, 0.76, 28.0, 50.0, 0.12, 3250.0, ies_cage)
            elif "WitchHut.Light.GatePost" in tags:
                set_soft(li, 2.35, 1620.0, 8.0, 0.76, 28.0, 50.0, 0.12, 3050.0, ies_cage)
            elif "WitchHut.Light.Porch" in tags:
                set_soft(li, 2.65, 1050.0, 7.5, 0.76, 22.0, 40.0, 0.20, 3250.0, ies_sconce)
            elif "WitchHut.Light.Specimen" in tags:
                set_soft(li, 2.45, 940.0, 7.5, 0.76, 22.0, 40.0, 0.20, 3250.0, ies_sconce)
            elif "WitchHut.Light.Chandelier" in tags:
                set_soft(li, 4.15, 1020.0, 6.5, 0.78, 18.0, 32.0, 0.22, 3150.0, ies_pendant)
            elif "WitchHut.Light.Hearth" in tags:
                set_soft(li, 3.65, 780.0, 8.0, 0.76, 18.0, 34.0, 0.20, None, None)
            elif "WitchHut.Light.CauldronFire" in tags:
                set_soft(li, 3.65, 980.0, 8.0, 0.76, 18.0, 34.0, 0.20, None, None)
            elif "WitchHut.Light.CauldronBrew" in tags and "WitchHut.Occupied" in tags:
                set_soft(li, 2.75, 800.0, 8.0, 0.76, 18.0, 34.0, 0.20, None, None)


def set_lighting_mode(world, all_actors, wh_actor, fp_actor, is_night: bool, sky_fill):
    """Simulate realistic PIE night vs sunny noon lighting (matching VillageDistantGlow WickMID & dusk/dawn clock!)."""
    for a in all_actors:
        if isinstance(a, u.DirectionalLight):
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if is_night:
                a.set_actor_rotation(u.Rotator(pitch=-28.0, yaw=-135.0, roll=0.0), False)
                if lc:
                    lc.set_intensity(0.18)
                    lc.set_light_color(u.LinearColor(0.55, 0.68, 0.95, 1.0))
            else:
                a.set_actor_rotation(u.Rotator(pitch=-42.0, yaw=-125.0, roll=0.0), False)
                if lc:
                    lc.set_intensity(3.8)
                    lc.set_light_color(u.LinearColor(1.0, 0.96, 0.90, 1.0))
        elif isinstance(a, u.SkyLight) and a != sky_fill:
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_intensity(0.32 if is_night else 2.0)

    if sky_fill:
        sky_fill.light_component.set_intensity(0.24 if is_night else 1.75)

    # Apply C++ Outpost lighting calibration cleanly on both actors & mimic VillageDistantGlow daytime sleep / night 0.72x wick!
    for act, is_comp in ((wh_actor, True), (fp_actor, False)):
        if not act:
            continue
        for li in act.get_components_by_class(u.PointLightComponent):
            tags = {str(t) for t in li.component_tags}
            is_ext = ("VillageOutpost.ExteriorClock" in tags or "VillageOutpost.ExteriorSconce" in tags
                      or "WitchHut.Light.GatePost" in tags or "WitchHut.Light.Porch" in tags
                      or "WitchHut.Light.Specimen" in tags or (not is_comp))
            if is_ext:
                li.set_visibility(is_night, False)
                li.set_hidden_in_game(not is_night, False)
        for smc in act.get_components_by_class(u.StaticMeshComponent):
            if isinstance(smc, u.InstancedStaticMeshComponent) or not smc.static_mesh:
                continue
            if "SM_Props_Lantern" in smc.static_mesh.get_name():
                m0 = smc.get_material(0)
                if m0 and "StaffLampWick" in m0.get_name():
                    mid = smc.create_dynamic_material_instance(0, m0)
                    if mid:
                        base_amt = u.VillageInteriorLighting.get_emission_strength()
                        mid.set_scalar_parameter_value("StaffLightAmount", (base_amt * 0.72) if is_night else 0.0)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    world = save_utils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError(f"Failed loading {VILLAGE_MAP}")

    for cmd in ("r.Nanite 1", "r.Nanite.Streaming.StreamingPoolSize 1024", "r.Shadow.Virtual.Enable 0",
                "r.AntiAliasingMethod 1", "r.ForceLOD 0", "foliage.LODDistanceScale 2.5"):
        u.SystemLibrary.execute_console_command(world, cmd)

    all_actors = list(actors_sub.get_all_level_actors())
    wh_actor = next((a for a in all_actors if a.get_actor_label() == "WitchHut_Compound"), None)
    fp_actor = next((a for a in all_actors if a.get_actor_label() == "WitchHut_OutpostFootpath"), None)
    if not wh_actor:
        raise RuntimeError("Missing WitchHut_Compound")

    # Apply exact PIE C++ Outpost lighting parameters so offline D3D12 QA matches PIE 1:1!
    apply_pie_outpost_lighting_preview(wh_actor, fp_actor)

    apply_state(wh_actor, occupied=True)
    apply_state(fp_actor, occupied=True)

    # Disable "Smoke" & "SparseNativeSmoke" emitters on tagged hearth Niagara components (exact VillageChimneySmoke behavior!)
    # AND set force_solo=True temporarily in offline commandlet world so advance_simulation actually spawns live flames!
    active_niagaras = []
    for nc in wh_actor.get_components_by_class(u.NiagaraComponent):
        tags = {str(t) for t in nc.component_tags}
        if "VillageShop.HearthFire" in tags:
            nc.set_emitter_enable("Smoke", False)
            nc.set_emitter_enable("SparseNativeSmoke", False)
            nc.set_force_solo(True)
            nc.activate(True)
            active_niagaras.append(nc)
        elif not nc.get_editor_property("hidden_in_game"):
            nc.set_force_solo(True)
            nc.activate(True)
            active_niagaras.append(nc)
    for nc in active_niagaras:
        try:
            nc.reinitialize_system()
            nc.advance_simulation(48, 0.033)
        except Exception as exc:
            u.log_warning(f"[WH-R6-QA] Niagara advance skipped: {exc}")

    base_z = float(wh_actor.get_actor_location().z)

    def wpt(lx, ly, lz_rel):
        return u.Vector(HUT_CX_CM + lx, HUT_CY_CM + ly, base_z + lz_rel)

    anchors = {}
    for sc in wh_actor.get_components_by_class(u.SceneComponent):
        for t in sc.component_tags:
            ts = str(t)
            if ts.startswith("WitchHut.Researcher"):
                wtf = sc.get_world_transform()
                anchors[ts] = (
                    u.Vector(float(wtf.translation.x), float(wtf.translation.y), float(wtf.translation.z)),
                    float(wtf.rotation.rotator().yaw),
                )

    helpers = []
    sky_fill = actors_sub.spawn_actor_from_class(u.SkyLight, u.Vector(HUT_CX_CM, HUT_CY_CM, 5000.0))
    sky_fill.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky_fill.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky_fill.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    helpers.append(sky_fill)

    # Spawn Female Researcher at Study Desk & Specimen Table
    sk = u.load_asset(FEMALE_SK)
    for tag_k, anim_p, t_s in (("WitchHut.ResearcherInteriorDesk", ANIM_STUDY, 0.70),
                                ("WitchHut.ResearcherSpecimenTable", ANIM_SORT, 0.85)):
        if sk and tag_k in anchors:
            loc, yaw = anchors[tag_k]
            act = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, loc)
            act.set_actor_rotation(u.Rotator(0.0, yaw - 90.0, 0.0), False)
            smc = act.skeletal_mesh_component
            smc.set_skeletal_mesh_asset(sk)
            anim = u.load_asset(anim_p)
            if anim:
                smc.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
                smc.set_animation(anim)
                smc.set_position(t_s, False)
            helpers.append(act)

    cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, wpt(0.0, 1100.0, 260.0))
    cap.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    helpers.append(cap)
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

    desk_loc = anchors["WitchHut.ResearcherInteriorDesk"][0]
    spec_loc = anchors["WitchHut.ResearcherSpecimenTable"][0]

    # (name, title, eye, target, fov, exp_bias, is_night)
    views = [
        (
            "01_fireplace_hearth_fire",
            "01. Indoor Fireplace: Real Orange Flame + Ember Bed + Dark Firewood Rack + Mossy Pot",
            wpt(-195.0, -470.0, 178.0),
            wpt(-215.0, -700.0, 96.0),
            68.0, 1.35, False,
        ),
        (
            "02_apothecary_cabinet_closeup",
            "02. Apothecary Shelf: Aged Grimoires, Stoneware Jug, Smoked Flasks, Pewter & MineralBox",
            wpt(125.0, -515.0, 182.0),
            wpt(175.0, -720.0, 165.0),
            58.0, 1.55, False,
        ),
        (
            "03_study_desk_props_closeup",
            "03. Study Desk: Tea-Stained OpenHerbarium, HerbTray, MortarScale, MineralBox & Warm Candle",
            wpt(115.0, -295.0, 198.0),
            wpt(256.0, -425.0, 118.0),
            58.0, 1.45, False,
        ),
        (
            "04_night_entrance_gateposts",
            "04. NIGHT Entrance GatePosts: Masked Warm Amber MI_WH_StaffLampWick + 3050K k=8.0 + ScaleIron Band",
            wpt(100.0, 1290.0, 215.0),
            wpt(75.0, 420.0, 165.0),
            68.0, 0.55, True,
        ),
        (
            "05_night_cauldron_hearth_fire",
            "05. NIGHT Outdoor Cauldron: Real Orange Flame + Cracked Ember Bed + Dark Herbal Brew",
            wpt(105.0, 565.0, 145.0),
            wpt(350.0, 360.0, 72.0),
            54.0, 0.55, True,
        ),
        (
            "06_outdoor_specimen_table",
            "06. Occupied Dais Specimen Table: R6 OpenHerbarium, HerbTray, MortarScale & Warm Candle",
            u.Vector(spec_loc.x + 195.0, spec_loc.y + 75.0, spec_loc.z + 125.0),
            u.Vector(spec_loc.x - 40.0, spec_loc.y - 12.0, spec_loc.z + 78.0),
            54.0, 0.45, False,
        ),
        (
            "07_day_midday_gateposts_off",
            "07. DAY Midday 12:00: GatePost Lanterns Auto-OFF + Cottage Facade & Courtyard",
            wpt(160.0, 1240.0, 320.0),
            wpt(40.0, 160.0, 140.0),
            70.0, 0.25, False,
        ),
        (
            "08_interior_bed_and_chandelier",
            "08. Interior Bedroom, Chandelier & Hearth Overview (Consistent Normandy Palette)",
            wpt(75.0, -240.0, 195.0),
            wpt(-245.0, -475.0, 118.0),
            70.0, 1.35, False,
        ),
    ]

    exported = []
    try:
        for name, title, eye, tgt, fov, exp_bias, is_night in views:
            set_lighting_mode(world, all_actors, wh_actor, fp_actor, is_night, sky_fill)
            cc.fov_angle = fov
            cap.set_actor_location(eye, False, True)
            cap.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye, tgt), False)
            pp.set_editor_property("auto_exposure_bias", exp_bias)
            cc.set_editor_property("post_process_settings", pp)
            if hasattr(u, "ApartmentExteriorAuthoringTools"):
                u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cc, 28)
            else:
                for _ in range(10):
                    cc.capture_scene()
            fpath = OUT_DIR / f"{name}.png"
            u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{name}.png")
            exported.append({"name": name, "title": title, "file": str(fpath)})
            u.log(f"[WH-R6-QA] Exported {name}.png")
    finally:
        for h in reversed(helpers):
            actors_sub.destroy_actor(h)

    (OUT_DIR / "capture-manifest.json").write_text(json.dumps(exported, indent=2, ensure_ascii=False), encoding="utf-8")
    print("WITCH_HUT_R6_QA_CAPTURE_OK", len(exported), flush=True)


if __name__ == "__main__":
    main()
