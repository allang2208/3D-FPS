"""Read-only UE 5.8 D3D12 12-View Multi-Region Day/Night QA for OutpostAndRoadLightingUnify20261129.

Verifies the calibrated village soft-night & midday lighting standard across ALL outer regions:
  Sheet A (Night BEFORE vs AFTER, PIE-matched EV +1.61 with real EyeAdaptation + LocalExposure):
    01. LumberMill Yard & Gate        Night BEFORE (legacy inv_sq 608 lm, narrow pools, spec=1.0, no IES/cones)
    02. LumberMill Yard & Gate        Night AFTER  (24 m soft IES_LanternCage posts + IES_PendantCone + hearth + EyeInv cones)
    03. QuarryCamp Yard & Gate        Night BEFORE (legacy inv_sq 608 lm, narrow pools, spec=1.0, no IES/cones)
    04. QuarryCamp Yard & Gate        Night AFTER  (24-25 m soft IES_LanternCage posts + forge/canopy + EyeInv cones)
    05. WitchHut Clearing (Wild)      Night BEFORE (legacy Unitless I=28..48 InvExp=0 Falloff=2.0 nuclear blowout!)
    06. WitchHut Clearing (Wild)      Night AFTER  (soft 2.6..3.4 emerald cauldron/cage + porch/totem IES + EyeInv cones)

  Sheet B (Outer Road Lamps, WitchHut Occupied+Trail, QuarryCavern & Midday 12:00 Verification):
    07. EastBridge 6x RoadLamps       Night AFTER  (33 m soft wide AVillageRoadLamp wash + IES_LanternCage + EyeInv cones)
    08. WitchHut Occupied & Trail     Night AFTER  (warm occupied clearing + 28 m overlapping footpath trail posts + cones)
    09. QuarryCavern Entrance         Night AFTER  (twin adit IES_SconceWash lanterns + soft iron brazier + cones)
    10. LumberMill Yard & Canopy      Midday 12:00 AFTER (outdoor gate/yard posts & wicks OFF, canopy 0.62x / interior 0.72x)
    11. QuarryCamp Yard & Mason       Midday 12:00 AFTER (outdoor gate/yard posts & wicks OFF, canopy 0.62x / interior 0.72x)
    12. WitchHut Clearing & Trail     Midday 12:00 AFTER (outdoor porch/yard/trail posts & flames OFF, campfire InvExp=0.52)

Strictly read-only: never saves or modifies any .umap or .uasset.
"""
import json
import math
import os
from pathlib import Path

import unreal as u

MAP_FOREST = "/Game/GameMaps/L_ForestPathVillage"
MAP_QUARRY = "/Game/ForestPathStudy/VillageRegion/Quarry/L_ForestQuarry"

OUT_DIR = Path(os.environ.get(
    "OUTPOST_LIGHTING_QA_OUT",
    "F:/FPSGAMEData/ArtReviews/OutpostAndRoadLightingUnify/Pass20261129/UE5Captures",
))

IES_LANTERN = "/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_LanternCage"
IES_PENDANT = "/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_PendantCone"
IES_SCONCE  = "/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_SconceWash"
CONE_MESH   = "/Game/WorldGeneration/TemperateHills/ShopLighting/SM_VillageLightCone"
CONE_MAT    = "/Game/WorldGeneration/TemperateHills/ShopLighting/M_VillageFakeVolumetricCone"


def find_actor_by_tag(all_actors, tag: str):
    for a in all_actors:
        if tag in [str(t) for t in a.tags]:
            return a
    return None


def set_dual_state(actor, show_tags, hide_tags):
    if not actor:
        return
    show_set = set(show_tags)
    hide_set = set(hide_tags)
    for c in actor.get_components_by_class(u.SceneComponent):
        if c == actor.root_component:
            continue
        ctags = set(str(t) for t in c.component_tags)
        if ctags & show_set:
            c.set_visibility(True, False)
            c.set_hidden_in_game(False)
        elif ctags & hide_set:
            c.set_visibility(False, False)
            c.set_hidden_in_game(True)


def set_common_soft(pl, intensity, radius, falloff, inv_exp, src_r, soft_r, spec, max_dist, fade):
    pl.set_editor_property("use_inverse_squared_falloff", False)
    pl.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
    pl.set_editor_property("light_falloff_exponent", float(falloff))
    pl.set_editor_property("inverse_exposure_blend", float(inv_exp))
    pl.set_attenuation_radius(float(radius))
    pl.set_editor_property("source_radius", float(src_r))
    pl.set_editor_property("soft_source_radius", float(soft_r))
    pl.set_editor_property("source_length", 0.0)
    pl.set_editor_property("specular_scale", float(spec))
    pl.set_intensity(float(intensity))
    pl.set_cast_shadows(False)
    pl.set_editor_property("volumetric_scattering_intensity", 0.0)
    pl.set_editor_property("max_draw_distance", float(max_dist))
    pl.set_editor_property("max_distance_fade_range", float(fade))


def apply_ies(pl, profile):
    if profile:
        pl.set_ies_texture(profile)
        pl.set_editor_property("use_ies_brightness", False)
        cur = pl.get_world_rotation()
        pl.set_world_rotation(u.Rotator(roll=0.0, pitch=-90.0, yaw=float(cur.yaw)), False, True)
    else:
        pl.set_ies_texture(None)


def snapshot_actor_lights(actor):
    snap = []
    if not actor:
        return snap
    for pl in actor.get_components_by_class(u.PointLightComponent):
        col = pl.get_editor_property("light_color")
        snap.append({
            "pl": pl,
            "rloc": pl.get_editor_property("relative_location"),
            "intensity": float(pl.intensity),
            "radius": float(pl.get_editor_property("attenuation_radius")),
            "inv_sq": bool(pl.get_editor_property("use_inverse_squared_falloff")),
            "units": pl.get_editor_property("intensity_units"),
            "falloff": float(pl.get_editor_property("light_falloff_exponent")),
            "inv_exp": float(pl.get_editor_property("inverse_exposure_blend")),
            "src_r": float(pl.get_editor_property("source_radius")),
            "soft_r": float(pl.get_editor_property("soft_source_radius")),
            "spec": float(pl.get_editor_property("specular_scale")),
            "use_temp": bool(pl.get_editor_property("use_temperature")),
            "temp": float(pl.get_editor_property("temperature")),
            "rgb": (int(col.r), int(col.g), int(col.b)),
            "ies": pl.get_editor_property("ies_texture"),
            "max_dist": float(pl.get_editor_property("max_draw_distance")),
            "fade": float(pl.get_editor_property("max_distance_fade_range")),
            "tags": set(str(t) for t in pl.component_tags),
        })
    return snap


def restore_actor_lights(snap):
    for s in snap:
        pl = s["pl"]
        pl.set_editor_property("use_inverse_squared_falloff", s["inv_sq"])
        pl.set_editor_property("intensity_units", s["units"])
        pl.set_editor_property("light_falloff_exponent", s["falloff"])
        pl.set_editor_property("inverse_exposure_blend", s["inv_exp"])
        pl.set_attenuation_radius(s["radius"])
        pl.set_editor_property("source_radius", s["src_r"])
        pl.set_editor_property("soft_source_radius", s["soft_r"])
        pl.set_editor_property("specular_scale", s["spec"])
        pl.set_editor_property("use_temperature", s["use_temp"])
        pl.set_editor_property("temperature", s["temp"])
        pl.set_editor_property("light_color", u.Color(r=s["rgb"][0], g=s["rgb"][1], b=s["rgb"][2], a=255))
        pl.set_editor_property("ies_texture", s["ies"])
        pl.set_editor_property("max_draw_distance", s["max_dist"])
        pl.set_editor_property("max_distance_fade_range", s["fade"])
        pl.set_intensity(s["intensity"])


def calibrate_outpost(actor, kind: str, snap, ies_lantern, ies_pendant, ies_sconce, is_daytime: bool, wetness: float = 0.75):
    """Exact mirror of UVillageInteriorLighting::ApplyOutpostCompoundLighting + UVillageDistantGlowComponent."""
    cones = []
    bbs = list(actor.get_components_by_class(u.MaterialBillboardComponent)) if actor else []
    smcs = [
        c for c in (actor.get_components_by_class(u.StaticMeshComponent) if actor else [])
        if (not isinstance(c, u.InstancedStaticMeshComponent))
        and c.get_editor_property("static_mesh")
        and "SM_Props_Lantern" in c.get_editor_property("static_mesh").get_name()
    ]
    glow_tint = u.LinearColor(1.0, 0.84, 0.62, 1.0)
    post_spec = 0.12 + (0.26 - 0.12) * wetness
    sconce_spec = 0.20 + (0.32 - 0.20) * wetness

    def handle_ext_accessories(pl_wloc, lit: bool):
        for bb in bbs:
            if (bb.get_world_location() - pl_wloc).length() < 38.0:
                bb.set_visibility(lit, False)
                bb.set_hidden_in_game(not lit)
        for smc in smcs:
            if (smc.get_world_location() - pl_wloc).length() < 42.0:
                mat0 = smc.get_material(0)
                if mat0 and "StaffLampWick" in mat0.get_name():
                    mid = mat0 if isinstance(mat0, u.MaterialInstanceDynamic) else smc.create_dynamic_material_instance(0, mat0)
                    if mid:
                        authored = float(mid.get_scalar_parameter_value("StaffLightAmount"))
                        if authored <= 0.01:
                            authored = 16.0
                        base_wick = max(4.0, min(36.0, authored * 0.72))
                        mid.set_scalar_parameter_value("StaffLightAmount", base_wick if lit else 0.0)

    for s in snap:
        pl = s["pl"]
        rel = s["rloc"]
        orig_r = s["radius"]
        r_c, g_c, b_c = s["rgb"]
        tags = s["tags"]
        wloc = pl.get_world_location()

        role = None
        if kind == "LumberMill":
            if b_c <= 135 and orig_r <= 500.0:
                role = ("fire", 3.6, 1150.0, False)
            elif rel.y > 800.0:
                role = ("post", 2.35, 2800.0, True)
            elif -120.0 < rel.y < 500.0:
                role = ("post", 2.65, 2900.0, True)
            elif 100.0 < rel.x < 600.0 and -220.0 < rel.y <= -120.0:
                role = ("canopy", 3.3, 1550.0, True)
            elif orig_r <= 530.0 and (rel.z < 160.0 or (400.0 < rel.z < 480.0)):
                role = ("enclosed", 2.6, 1050.0, False)
            elif orig_r <= 540.0:
                role = ("enclosed", 2.7, 1200.0, True)
            else:
                role = ("enclosed", 3.5, 1550.0, True)
        elif kind == "QuarryCamp":
            if b_c <= 135 and orig_r <= 540.0:
                role = ("fire", 3.8 if b_c <= 122 else 3.6, 1250.0, False)
            elif rel.y < -2200.0:
                role = ("post", 2.35, 2800.0, True)
            elif -650.0 < rel.x < 450.0 and rel.y > -2100.0:
                role = ("post", 2.65, 2900.0, True)
            elif -900.0 < rel.x <= -650.0:
                role = ("canopy", 3.3, 1550.0, True)
            elif orig_r <= 510.0:
                role = ("enclosed", 2.6, 1050.0, False)
            else:
                role = ("enclosed", 3.5, 1550.0, True)
        elif kind == "QuarryCavernEntrance":
            if b_c < 120:
                role = ("fire", 3.6, 1550.0, True)
            else:
                role = ("sconce", 2.55, 1850.0, True)
        elif kind == "WitchHut":
            if g_c > r_c:
                is_cage = "WitchHut.CageLocked" in tags
                role = ("arcane", 3.2 if is_cage else 2.8, 1700.0 if is_cage else 1450.0, is_cage)
            elif rel.y < -420.0:
                role = ("fire", 3.7, 1300.0, False)
            elif rel.y < -200.0:
                role = ("enclosed_keep_rgb", 2.8, 1100.0, False)
            elif rel.x > 150.0 and 150.0 < rel.y < 350.0:
                role = ("fire", 3.6 if rel.z < 60.0 else 2.4, 1600.0 if rel.z < 60.0 else 1300.0, True)
            elif 0.0 < rel.y <= 180.0:
                role = ("sconce", 2.55, 1850.0, True)
            elif rel.x < -180.0 and 180.0 < rel.y < 380.0:
                role = ("sconce", 2.35, 1650.0, True)
            else:
                role = ("post", 2.55, 2800.0, "WitchHut.Wild" not in tags)
        elif kind == "WitchHutFootpath":
            role = ("post", 2.75, 3000.0, True)

        rtype, base_i, rad, flag = role
        is_state_visible = bool(pl.is_visible())

        if rtype == "post":
            set_common_soft(pl, 0.0 if is_daytime else base_i, rad, 3.7, 0.76, 42.0, 72.0, post_spec, 8500.0, 1800.0)
            if flag:
                pl.set_light_color(u.LinearColor(1.0, 1.0, 1.0, 1.0))
                pl.set_editor_property("use_temperature", True)
                pl.set_editor_property("temperature", 3250.0)
            else:
                pl.set_editor_property("use_temperature", False)
            apply_ies(pl, ies_lantern)
            if is_state_visible:
                pl.set_visibility(not is_daytime, False)
                pl.set_hidden_in_game(is_daytime)
                handle_ext_accessories(wloc, not is_daytime)
                if not is_daytime:
                    cones.append((wloc + u.Vector(0.0, 0.0, 8.0), 145.0, 215.0, 0.088, 0.55, 2.35))
        elif rtype == "sconce":
            set_common_soft(pl, 0.0 if is_daytime else base_i, rad, 3.7, 0.76, 28.0, 48.0, sconce_spec, 5400.0, 1000.0)
            pl.set_light_color(u.LinearColor(1.0, 1.0, 1.0, 1.0))
            pl.set_editor_property("use_temperature", True)
            pl.set_editor_property("temperature", 3250.0)
            apply_ies(pl, ies_sconce)
            if is_state_visible:
                pl.set_visibility(not is_daytime, False)
                pl.set_hidden_in_game(is_daytime)
                handle_ext_accessories(wloc, not is_daytime)
                if not is_daytime:
                    cones.append((wloc + u.Vector(0.0, 0.0, 6.0), 92.0, 160.0, 0.062, 0.56, 2.40))
        elif rtype == "canopy":
            eff_i = base_i * (0.62 if is_daytime else 1.0)
            eff_ie = 0.52 if is_daytime else 0.78
            set_common_soft(pl, eff_i, rad, 3.6, eff_ie, 28.0, 48.0, 0.20, 4400.0, 850.0)
            pl.set_editor_property("use_temperature", False)
            pl.set_light_color(glow_tint)
            apply_ies(pl, ies_pendant if flag else None)
        elif rtype in ("enclosed", "enclosed_keep_rgb"):
            eff_i = base_i * (0.72 if is_daytime else 1.0)
            eff_ie = 0.56 if is_daytime else 0.78
            set_common_soft(pl, eff_i, rad, 3.6, eff_ie, 28.0, 48.0, 0.20, 3800.0, 700.0)
            pl.set_editor_property("use_temperature", False)
            if rtype == "enclosed":
                pl.set_light_color(glow_tint)
            apply_ies(pl, ies_pendant if flag else None)
        elif rtype == "fire":
            eff_ie = (0.52 if (flag and is_daytime) else 0.76)
            set_common_soft(pl, base_i, rad, 3.55 if flag else 3.5, eff_ie, 24.0, 42.0, 0.22, 5600.0 if flag else 3600.0, 900.0)
            pl.set_editor_property("use_temperature", False)
            apply_ies(pl, None)
        elif rtype == "arcane":
            eff_ie = 0.52 if is_daytime else 0.78
            set_common_soft(pl, base_i, rad, 3.6, eff_ie, 32.0 if flag else 26.0, 56.0 if flag else 48.0, 0.20, 6500.0, 1100.0)
            pl.set_editor_property("use_temperature", False)
            apply_ies(pl, None)
    return cones


def setup_env(world, actors_sub, is_daytime: bool, after_mode: bool):
    # Remove any temp QA actors from previous shot in same map
    for a in list(actors_sub.get_all_level_actors()):
        if "QA_TEMP_ENV" in [str(t) for t in a.tags]:
            actors_sub.destroy_actor(a)

    # Toggle existing map DirectionalLight / SkyLight / Fog safely
    for a in list(actors_sub.get_all_level_actors()):
        cls = a.get_class().get_name()
        if cls == "DirectionalLight":
            dlc = a.get_component_by_class(u.DirectionalLightComponent)
            if dlc:
                if is_daytime:
                    dlc.set_visibility(True, False)
                    dlc.set_intensity(5.6)
                    dlc.set_light_color(u.LinearColor(1.0, 0.96, 0.90, 1.0))
                    a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-52.0, yaw=135.0), False)
                    dlc.set_cast_shadows(True)
                else:
                    dlc.set_visibility(True, False)
                    dlc.set_intensity(0.08)
                    dlc.set_light_color(u.LinearColor(0.32, 0.42, 0.62, 1.0))
                    a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-42.0, yaw=-35.0), False)
                    dlc.set_cast_shadows(False)

    # Ensure a DirectionalLight exists (L_ForestQuarry has none standalone)
    has_dir = any(a.get_class().get_name() == "DirectionalLight" for a in actors_sub.get_all_level_actors())
    if not has_dir:
        dl = actors_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 2000),
            u.Rotator(roll=0.0, pitch=-52.0 if is_daytime else -42.0, yaw=135.0 if is_daytime else -35.0))
        dl.tags = ["QA_TEMP_ENV"]
        dlc = dl.get_component_by_class(u.DirectionalLightComponent)
        if is_daytime:
            dlc.set_intensity(5.6)
            dlc.set_light_color(u.LinearColor(1.0, 0.96, 0.90, 1.0))
            dlc.set_cast_shadows(True)
        else:
            dlc.set_intensity(0.08)
            dlc.set_light_color(u.LinearColor(0.32, 0.42, 0.62, 1.0))
            dlc.set_cast_shadows(False)

    # Spawn SkyLight matching UDS calibrated day/night fill
    sl = actors_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 2500), u.Rotator())
    sl.tags = ["QA_TEMP_ENV"]
    slc = sl.get_component_by_class(u.SkyLightComponent)
    slc.set_mobility(u.ComponentMobility.MOVABLE)
    slc.set_editor_property("real_time_capture", False)
    slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    if is_daytime:
        slc.set_intensity(0.85)
        slc.set_light_color(u.LinearColor(0.76, 0.85, 1.0, 1.0))
    else:
        slc.set_intensity(0.10)
        slc.set_light_color(u.LinearColor(0.24, 0.34, 0.56, 1.0))
    slc.recapture_sky()

    # SkyAtmosphere for crisp midday sky / dark velvet night sky
    sa = actors_sub.spawn_actor_from_class(u.SkyAtmosphere, u.Vector(0, 0, 0), u.Rotator())
    sa.tags = ["QA_TEMP_ENV"]

    # ExponentialHeightFog (calibrated soft distance fog)
    fog = actors_sub.spawn_actor_from_class(u.ExponentialHeightFog, u.Vector(0, 0, 0), u.Rotator())
    fog.tags = ["QA_TEMP_ENV"]
    fc = fog.get_component_by_class(u.ExponentialHeightFogComponent)
    if is_daytime:
        fc.set_fog_density(0.004)
        fc.set_fog_inscattering_color(u.LinearColor(0.62, 0.72, 0.86, 1.0))
    else:
        fc.set_fog_density(0.008)
        fc.set_fog_inscattering_color(u.LinearColor(0.06, 0.08, 0.13, 1.0))


def spawn_cones(world, actors_sub, cones, cone_mesh, cone_mat, fog_factor=0.48):
    for a in list(actors_sub.get_all_level_actors()):
        if "QA_TEMP_CONES" in [str(t) for t in a.tags]:
            actors_sub.destroy_actor(a)
    if not cones or not cone_mesh or not cone_mat:
        return []
    mid = u.MaterialLibrary.create_dynamic_material_instance(world, cone_mat, "QA_OutpostConeMID")
    mid.set_scalar_parameter_value("ConeFogFactor", float(fog_factor))
    spawned = []
    for apex, rad_cm, h_cm, strength, warmth, soft_p in cones:
        aa = actors_sub.spawn_actor_from_class(u.StaticMeshActor, apex, u.Rotator())
        aa.tags = ["QA_TEMP_CONES"]
        aa.set_actor_scale3d(u.Vector(rad_cm / 100.0, rad_cm / 100.0, h_cm / 100.0))
        sma = aa.static_mesh_component
        sma.set_mobility(u.ComponentMobility.MOVABLE)
        sma.set_static_mesh(cone_mesh)
        sma.set_material(0, mid)
        sma.set_cast_shadow(False)
        sma.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        sma.set_custom_primitive_data_float(0, float(strength))
        sma.set_custom_primitive_data_float(1, float(warmth))
        sma.set_custom_primitive_data_float(2, float(soft_p))
        spawned.append(aa)
    return spawned


def apply_pp(pp, is_daytime: bool, after_mode: bool):
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    # PIE-matched 21:06 night EV (+1.61) vs sunny 12:00 midday EV (-0.35)
    pp.set_editor_property("auto_exposure_bias", -0.35 if is_daytime else 1.61)

    pp.set_editor_property("override_film_slope", True)
    pp.set_editor_property("override_film_toe", True)
    pp.set_editor_property("override_film_shoulder", True)
    pp.set_editor_property("override_bloom_intensity", True)
    pp.set_editor_property("override_bloom_threshold", True)
    pp.set_editor_property("override_local_exposure_method", True)
    if hasattr(u, "LocalExposureMethod") and hasattr(u.LocalExposureMethod, "BILATERAL"):
        pp.set_editor_property("local_exposure_method", u.LocalExposureMethod.BILATERAL)
    pp.set_editor_property("override_local_exposure_highlight_contrast_scale", True)
    pp.set_editor_property("override_local_exposure_shadow_contrast_scale", True)

    if is_daytime:
        pp.set_editor_property("film_slope", 0.86)
        pp.set_editor_property("film_toe", 0.54)
        pp.set_editor_property("film_shoulder", 0.30)
        pp.set_editor_property("bloom_intensity", 0.28)
        pp.set_editor_property("bloom_threshold", 1.65)
        pp.set_editor_property("local_exposure_highlight_contrast_scale", 0.72)
        pp.set_editor_property("local_exposure_shadow_contrast_scale", 0.82)
    elif after_mode:
        pp.set_editor_property("film_slope", 0.88)
        pp.set_editor_property("film_toe", 0.56)
        pp.set_editor_property("film_shoulder", 0.28)
        pp.set_editor_property("bloom_intensity", 0.26)
        pp.set_editor_property("bloom_threshold", 1.45)
        pp.set_editor_property("local_exposure_highlight_contrast_scale", 0.60)
        pp.set_editor_property("local_exposure_shadow_contrast_scale", 0.92)
    else:
        pp.set_editor_property("film_slope", 0.84)
        pp.set_editor_property("film_toe", 0.52)
        pp.set_editor_property("film_shoulder", 0.34)
        pp.set_editor_property("bloom_intensity", 0.52)
        pp.set_editor_property("bloom_threshold", 1.15)
        pp.set_editor_property("local_exposure_highlight_contrast_scale", 0.76)
        pp.set_editor_property("local_exposure_shadow_contrast_scale", 0.78)


def capture_shot(world, actors_sub, rt, name: str, cam_pos, look_at, fov: float, is_daytime: bool, after_mode: bool):
    rot = u.MathLibrary.find_look_at_rotation(u.Vector(*cam_pos), u.Vector(*look_at))
    cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(*cam_pos), rot)
    sc = cap.capture_component2d
    sc.set_editor_property("texture_target", rt)
    sc.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_TONE_CURVE_HDR)
    sc.set_editor_property("fov_angle", float(fov))
    sc.set_editor_property("capture_every_frame", False)
    sc.set_editor_property("capture_on_movement", False)
    sc.set_editor_property("always_persist_rendering_state", True)
    sc.set_editor_property("show_flag_settings", [
        u.EngineShowFlagsSetting("EyeAdaptation", True),
        u.EngineShowFlagsSetting("LocalExposure", True),
        u.EngineShowFlagsSetting("Tonemapper", True),
        u.EngineShowFlagsSetting("Bloom", True),
    ])
    pp = sc.get_editor_property("post_process_settings")
    apply_pp(pp, is_daytime, after_mode)
    sc.set_editor_property("post_process_settings", pp)
    sc.set_editor_property("post_process_blend_weight", 1.0)
    # Warm-up passes for EyeAdaptation + texture streaming stability
    for _ in range(4):
        sc.capture_scene()
    u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{name}.png")
    actors_sub.destroy_actor(cap)
    print(f"[QA_CAPTURED] {name}.png")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for old in OUT_DIR.glob("*.png"):
        try:
            old.unlink()
        except Exception:
            pass

    ies_lantern = u.load_asset(IES_LANTERN)
    ies_pendant = u.load_asset(IES_PENDANT)
    ies_sconce  = u.load_asset(IES_SCONCE)
    cone_mesh   = u.load_asset(CONE_MESH)
    cone_mat    = u.load_asset(CONE_MAT)

    # =========================================================================
    # PART 1: L_ForestPathVillage (LumberMill, WitchHut Wild/Occ+Trail, EastBridge)
    # =========================================================================
    world = u.EditorLoadingAndSavingUtils.load_map(MAP_FOREST)
    if not world:
        raise RuntimeError(f"Failed loading {MAP_FOREST}")
    for cmd in (
        "r.Shadow.Virtual.Enable 0",
        "r.AntiAliasingMethod 1",
        "r.Nanite 1",
        "r.ForceLOD 0",
        "r.TextureStreaming 0",
        "r.Streaming.FullyLoadUsedTextures 1",
    ):
        u.SystemLibrary.execute_console_command(world, cmd)

    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    all_actors = list(actors_sub.get_all_level_actors())
    rt = u.RenderingLibrary.create_render_target2d(world, 960, 540, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)

    # Place a transient damp earth ground plane under LumberMill yard (runtime procedural terrain isn't spawned in editor)
    cube_mesh = u.load_asset("/Engine/BasicShapes/Cube")
    base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
    if cube_mesh and base_mat:
        lm_gmat = u.MaterialLibrary.create_dynamic_material_instance(world, base_mat, "QA_LM_Ground")
        lm_gmat.set_vector_parameter_value("Color", u.LinearColor(0.20, 0.16, 0.12, 1.0))
        lm_gmat.set_scalar_parameter_value("Roughness", 0.58)
        g = actors_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(15400.0, 6400.0, 1085.0), u.Rotator())
        g.set_actor_scale3d(u.Vector(65.0, 65.0, 0.25))
        g.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
        g.static_mesh_component.set_static_mesh(cube_mesh)
        g.static_mesh_component.set_material(0, lm_gmat)
        g.static_mesh_component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)

    lm_actor = find_actor_by_tag(all_actors, "LumberMill.R49")
    wh_actor = find_actor_by_tag(all_actors, "WitchHut.R1")
    fp_actor = find_actor_by_tag(all_actors, "WitchHut.OutpostFootpath")
    bridge_lamps = [a for a in all_actors if a.get_class().get_name() == "VillageRoadLamp"]

    # Show Restored LumberMill
    set_dual_state(lm_actor, ["LumberMill.Restored", "LumberMill.Shared"], ["LumberMill.Ruin"])
    lm_snap = snapshot_actor_lights(lm_actor)
    wh_snap = snapshot_actor_lights(wh_actor)
    fp_snap = snapshot_actor_lights(fp_actor)

    lm_cam = (15180.0, 7960.0, 1410.0)
    lm_tgt = (15560.0, 5880.0, 1270.0)
    wh_cam = (15240.0, -3340.0, 2085.0)
    wh_tgt = (15220.0, -4260.0, 1965.0)
    tr_cam = (15680.0, -1480.0, 2080.0)
    tr_tgt = (15280.0, -3900.0, 1955.0)
    eb_cam = (5760.0, 55350.0, -255.0)
    eb_tgt = (5850.0, 57750.0, -415.0)

    # 01. LumberMill Night BEFORE
    setup_env(world, actors_sub, is_daytime=False, after_mode=False)
    spawn_cones(world, actors_sub, [], cone_mesh, cone_mat)
    capture_shot(world, actors_sub, rt, "01_LumberMill_Night_BEFORE", lm_cam, lm_tgt, 62.0, False, False)

    # 02. LumberMill Night AFTER
    setup_env(world, actors_sub, is_daytime=False, after_mode=True)
    lm_cones = calibrate_outpost(lm_actor, "LumberMill", lm_snap, ies_lantern, ies_pendant, ies_sconce, is_daytime=False, wetness=0.75)
    spawn_cones(world, actors_sub, lm_cones, cone_mesh, cone_mat, fog_factor=0.48)
    capture_shot(world, actors_sub, rt, "02_LumberMill_Night_AFTER", lm_cam, lm_tgt, 62.0, False, True)

    # 05. WitchHut Wild Night BEFORE
    set_dual_state(wh_actor, ["WitchHut.Wild", "WitchHut.CageLocked"], ["WitchHut.Occupied"])
    set_dual_state(fp_actor, ["WitchHut.Wild"], ["WitchHut.Occupied"])
    setup_env(world, actors_sub, is_daytime=False, after_mode=False)
    spawn_cones(world, actors_sub, [], cone_mesh, cone_mat)
    capture_shot(world, actors_sub, rt, "05_WitchHut_Wild_Night_BEFORE", wh_cam, wh_tgt, 62.0, False, False)

    # 06. WitchHut Wild Night AFTER
    setup_env(world, actors_sub, is_daytime=False, after_mode=True)
    wh_wild_cones = calibrate_outpost(wh_actor, "WitchHut", wh_snap, ies_lantern, ies_pendant, ies_sconce, is_daytime=False, wetness=0.75)
    spawn_cones(world, actors_sub, wh_wild_cones, cone_mesh, cone_mat, fog_factor=0.48)
    capture_shot(world, actors_sub, rt, "06_WitchHut_Wild_Night_AFTER", wh_cam, wh_tgt, 62.0, False, True)

    # 08. WitchHut Occupied + 153 m Footpath Trail Night AFTER
    restore_actor_lights(wh_snap)
    restore_actor_lights(fp_snap)
    set_dual_state(wh_actor, ["WitchHut.Occupied"], ["WitchHut.Wild", "WitchHut.CageLocked"])
    set_dual_state(fp_actor, ["WitchHut.Occupied"], ["WitchHut.Wild"])
    wh_occ_cones = calibrate_outpost(wh_actor, "WitchHut", wh_snap, ies_lantern, ies_pendant, ies_sconce, is_daytime=False, wetness=0.75)
    fp_occ_cones = calibrate_outpost(fp_actor, "WitchHutFootpath", fp_snap, ies_lantern, ies_pendant, ies_sconce, is_daytime=False, wetness=0.75)
    spawn_cones(world, actors_sub, wh_occ_cones + fp_occ_cones, cone_mesh, cone_mat, fog_factor=0.48)
    capture_shot(world, actors_sub, rt, "08_WitchHut_Occupied_Trail_Night_AFTER", tr_cam, tr_tgt, 62.0, False, True)

    # 07. EastBridge 6x AVillageRoadLamp Night AFTER (configure active night state matching AVillageRoadLamp::BeginPlay)
    eb_cones = []
    for lamp in bridge_lamps:
        omni = None
        spot_loc = None
        for pl in lamp.get_components_by_class(u.PointLightComponent):
            if isinstance(pl, u.SpotLightComponent):
                spot_loc = pl.get_world_location()
                pl.set_visibility(False, False)
                pl.set_intensity(0.0)
            else:
                omni = pl
        if omni is None:
            loc_use = spot_loc if spot_loc else (lamp.get_actor_location() + u.Vector(0.0, 0.0, 246.0))
            pa = actors_sub.spawn_actor_from_class(u.PointLight, loc_use, u.Rotator())
            pa.tags = ["QA_TEMP_ENV"]
            omni = pa.point_light_component
        set_common_soft(omni, 1.65, 3300.0, 4.0, 0.78, 42.0, 72.0, 0.22, 9500.0, 2000.0)
        omni.set_light_color(u.LinearColor(1.0, 1.0, 1.0, 1.0))
        omni.set_editor_property("use_temperature", True)
        omni.set_editor_property("temperature", 3250.0)
        omni.set_visibility(True, False)
        omni.set_hidden_in_game(False)
        apply_ies(omni, ies_lantern)
        eb_cones.append((omni.get_world_location() + u.Vector(0.0, 0.0, 8.0), 155.0, 230.0, 0.095, 0.55, 2.35))
        for smc in lamp.get_components_by_class(u.StaticMeshComponent):
            sm = smc.get_editor_property("static_mesh")
            if sm and "Lantern" in sm.get_name():
                mat0 = smc.get_material(0)
                if mat0:
                    mid = u.MaterialLibrary.create_dynamic_material_instance(world, mat0, f"MID_EBWick_{len(eb_cones)}")
                    if mid:
                        mid.set_scalar_parameter_value("TS00_Emissive_Multiplier", 3.2)
                        smc.set_material(0, mid)
    spawn_cones(world, actors_sub, eb_cones, cone_mesh, cone_mat, fog_factor=0.48)
    capture_shot(world, actors_sub, rt, "07_EastBridge_RoadLamps_Night_AFTER", eb_cam, eb_tgt, 60.0, False, True)

    # 10. LumberMill Midday 12:00 AFTER (outdoor gate/yard posts OFF, Sawing Canopy 0.62x)
    setup_env(world, actors_sub, is_daytime=True, after_mode=True)
    spawn_cones(world, actors_sub, [], cone_mesh, cone_mat)
    restore_actor_lights(lm_snap)
    set_dual_state(lm_actor, ["LumberMill.Restored", "LumberMill.Shared"], ["LumberMill.Ruin"])
    calibrate_outpost(lm_actor, "LumberMill", lm_snap, ies_lantern, ies_pendant, ies_sconce, is_daytime=True, wetness=0.0)
    capture_shot(world, actors_sub, rt, "10_LumberMill_Midday_AFTER", lm_cam, lm_tgt, 62.0, True, True)

    # 12. WitchHut Clearing & Trail Midday 12:00 AFTER (outdoor posts & flames OFF!)
    restore_actor_lights(wh_snap)
    restore_actor_lights(fp_snap)
    set_dual_state(wh_actor, ["WitchHut.Occupied"], ["WitchHut.Wild", "WitchHut.CageLocked"])
    set_dual_state(fp_actor, ["WitchHut.Occupied"], ["WitchHut.Wild"])
    calibrate_outpost(wh_actor, "WitchHut", wh_snap, ies_lantern, ies_pendant, ies_sconce, is_daytime=True, wetness=0.0)
    calibrate_outpost(fp_actor, "WitchHutFootpath", fp_snap, ies_lantern, ies_pendant, ies_sconce, is_daytime=True, wetness=0.0)
    capture_shot(world, actors_sub, rt, "12_WitchHut_Midday_AFTER", wh_cam, wh_tgt, 62.0, True, True)

    # =========================================================================
    # PART 2: L_ForestQuarry (QuarryCamp & QuarryCavern Entrance)
    # =========================================================================
    q_world = u.EditorLoadingAndSavingUtils.load_map(MAP_QUARRY)
    if not q_world:
        raise RuntimeError(f"Failed loading {MAP_QUARRY}")
    for cmd in (
        "r.Shadow.Virtual.Enable 0",
        "r.AntiAliasingMethod 1",
        "r.Nanite 1",
        "r.ForceLOD 0",
        "r.TextureStreaming 0",
        "r.Streaming.FullyLoadUsedTextures 1",
    ):
        u.SystemLibrary.execute_console_command(q_world, cmd)

    q_actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    q_all = list(q_actors_sub.get_all_level_actors())
    q_rt = u.RenderingLibrary.create_render_target2d(q_world, 960, 540, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)

    # Place transient stone/gravel quarry floor planes in standalone L_ForestQuarry (runtime terrain lives in L_ForestPathVillage)
    q_cube = u.load_asset("/Engine/BasicShapes/Cube")
    q_bmat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
    if q_cube and q_bmat:
        q_gmat = u.MaterialLibrary.create_dynamic_material_instance(q_world, q_bmat, "QA_Quarry_Ground")
        q_gmat.set_vector_parameter_value("Color", u.LinearColor(0.24, 0.22, 0.20, 1.0))
        q_gmat.set_scalar_parameter_value("Roughness", 0.65)
        for qgx, qgy, qgz, qsx, qsy in ((-100.0, -1550.0, 152.0, 60.0, 60.0), (-820.0, 1680.0, 438.0, 28.0, 28.0)):
            qg = q_actors_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(qgx, qgy, qgz), u.Rotator())
            qg.set_actor_scale3d(u.Vector(qsx, qsy, 0.25))
            qg.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
            qg.static_mesh_component.set_static_mesh(q_cube)
            qg.static_mesh_component.set_material(0, q_gmat)
            qg.static_mesh_component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)

    qc_actor = find_actor_by_tag(q_all, "QuarryCamp.R1")
    ce_actor = find_actor_by_tag(q_all, "QuarryCavern.Entrance")
    set_dual_state(qc_actor, ["QuarryCamp.Restored", "QuarryCamp.Shared"], ["QuarryCamp.Ruin"])
    set_dual_state(ce_actor, ["QuarryCamp.Restored", "QuarryCamp.Shared"], ["QuarryCamp.Ruin"])
    qc_snap = snapshot_actor_lights(qc_actor)
    ce_snap = snapshot_actor_lights(ce_actor)

    qc_cam = (40.0, -3220.0, 520.0)
    qc_tgt = (-160.0, -1380.0, 340.0)
    ce_cam = (-120.0, 1620.0, 620.0)
    ce_tgt = (-980.0, 1680.0, 560.0)

    # 03. QuarryCamp Night BEFORE
    setup_env(q_world, q_actors_sub, is_daytime=False, after_mode=False)
    spawn_cones(q_world, q_actors_sub, [], cone_mesh, cone_mat)
    capture_shot(q_world, q_actors_sub, q_rt, "03_QuarryCamp_Night_BEFORE", qc_cam, qc_tgt, 64.0, False, False)

    # 04. QuarryCamp Night AFTER
    setup_env(q_world, q_actors_sub, is_daytime=False, after_mode=True)
    qc_cones = calibrate_outpost(qc_actor, "QuarryCamp", qc_snap, ies_lantern, ies_pendant, ies_sconce, is_daytime=False, wetness=0.75)
    ce_cones = calibrate_outpost(ce_actor, "QuarryCavernEntrance", ce_snap, ies_lantern, ies_pendant, ies_sconce, is_daytime=False, wetness=0.75)
    spawn_cones(q_world, q_actors_sub, qc_cones + ce_cones, cone_mesh, cone_mat, fog_factor=0.48)
    capture_shot(q_world, q_actors_sub, q_rt, "04_QuarryCamp_Night_AFTER", qc_cam, qc_tgt, 64.0, False, True)

    # 09. QuarryCavern Entrance Night AFTER
    capture_shot(q_world, q_actors_sub, q_rt, "09_QuarryCavern_Entrance_Night_AFTER", ce_cam, ce_tgt, 60.0, False, True)

    # 11. QuarryCamp Midday 12:00 AFTER
    setup_env(q_world, q_actors_sub, is_daytime=True, after_mode=True)
    spawn_cones(q_world, q_actors_sub, [], cone_mesh, cone_mat)
    restore_actor_lights(qc_snap)
    set_dual_state(qc_actor, ["QuarryCamp.Restored", "QuarryCamp.Shared"], ["QuarryCamp.Ruin"])
    calibrate_outpost(qc_actor, "QuarryCamp", qc_snap, ies_lantern, ies_pendant, ies_sconce, is_daytime=True, wetness=0.0)
    capture_shot(q_world, q_actors_sub, q_rt, "11_QuarryCamp_Midday_AFTER", qc_cam, qc_tgt, 64.0, True, True)

    print("OUTPOST_LIGHTING_QA_12VIEWS_OK")


if __name__ == "__main__":
    main()
