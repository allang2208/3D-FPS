"""Step 4: Comprehensive UE 5.8 D3D12 Multi-Angle, 1P/ADS, Loadout, Night Exposure, Barrel VFX
& Gunsmith Medallion Icon QA Suite for A762 Legendary Electromagnetic Accelerator Rail System.
"""
import json
import math
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
WORK = ROOT / "Work/A762EMRail_20261209"
RAW = WORK / "D3D12_QA"
RAW.mkdir(parents=True, exist_ok=True)
for old in RAW.glob("*.png"):
    old.unlink()

EM_MESH = "/Game/Weapons/A762/V2_20261209/EMRail/SK_A762_EMRail_Manny"
BASE_MESH = "/Game/Weapons/A762/Integrated20260920/SK_A762_Manny"
A762_IDLE = "/Game/Weapons/A762/Integrated20260920/Animations/A_A762_idle"
REAR_SIGHT = "/Game/Weapons/A762/Accessories05/Meshes/SM_A762_RearSight"
FRONT_SIGHT = "/Game/Weapons/A762/Accessories05/Meshes/SM_A762_FrontSight"
ORBIT_MESH = "/Game/Weapons/ElectrifiedMelee/OrbitV2/SM_ElectrifiedOrbit"
ORBIT_MAT = "/Game/Weapons/ElectrifiedMelee/OrbitV2/M_ElectrifiedOrbit"

# 1) Automated Asset & Contract Gate Checks
sk_em = u.load_asset(EM_MESH)
sk_base = u.load_asset(BASE_MESH)
if not sk_em or not sk_base:
    raise RuntimeError(f"Missing SK assets: em={sk_em} base={sk_base}")

S = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
em_lods = int(S.get_lod_count(sk_em))
em_slots = [str(m.material_slot_name) for m in sk_em.materials]
base_slots = [str(m.material_slot_name) for m in sk_base.materials]
assert em_lods == 4, f"Expected 4 LODs, got {em_lods}"
assert em_slots[:9] == base_slots[:9], f"Slot 0..8 mismatch: {em_slots[:9]} vs {base_slots[:9]}"
assert em_slots[9] == "M_A762_EMRail_Emissive" and em_slots[10] == "M_A762_EMRail_Copper", f"Unexpected EM slots: {em_slots}"

# Check textures NeverStream=False & materials TwoSided=False
tex_pkgs = [
    f"/Game/Weapons/A762/V2_20261209/EMRail/Textures/T_A762EM_{p}"
    for p in (
        "Body_BC", "Body_R", "Body_N", "Body_Mask",
        "Handguard_BC", "Handguard_R", "Handguard_N", "Handguard_Mask",
        "Emissive_RGB", "Emissive_PulseMask",
        "FactoryRearGrip_BC", "FactoryStock_Metal_BC", "FactoryStock_Rubber_BC",
        "Magazine_BC", "Flash_Hider_BC",
    )
]
for tp in tex_pkgs:
    tx = u.load_asset(tp)
    assert tx is not None, f"Missing texture {tp}"
    assert not bool(tx.get_editor_property("never_stream")), f"NeverStream must be False on {tp}"

for mp in (
    "/Game/Weapons/A762/V2_20261209/EMRail/Materials/MI_A762EM_Body",
    "/Game/Weapons/A762/V2_20261209/EMRail/Materials/MI_A762EM_Handguard",
    "/Game/Weapons/A762/V2_20261209/EMRail/Materials/MI_A762EM_Copper",
    "/Game/Weapons/A762/V2_20261209/EMRail/Materials/MI_A762EM_FactoryRearGrip",
    "/Game/Weapons/A762/V2_20261209/EMRail/Materials/MI_A762EM_FactoryStock_Metal",
    "/Game/Weapons/A762/V2_20261209/EMRail/Materials/MI_A762EM_FactoryStock_Rubber",
    "/Game/Weapons/A762/V2_20261209/EMRail/Materials/MI_A762EM_Magazine",
    "/Game/Weapons/A762/V2_20261209/EMRail/Materials/MI_A762EM_Flash_Hider",
):
    mi = u.load_asset(mp)
    assert mi is not None, f"Missing material {mp}"
    bpo = mi.get_editor_property("base_property_overrides")
    assert not bool(bpo.get_editor_property("two_sided")), f"TwoSided must be False on {mp}"

m_em = u.load_asset("/Game/Weapons/A762/V2_20261209/EMRail/Materials/M_A762EM_Emissive")
assert m_em is not None and not bool(m_em.get_editor_property("two_sided")), "M_A762EM_Emissive TwoSided check failed"

# Check gunsmith.json & modular_outfits.json contracts
gs = json.loads((ROOT / "Content/ColdSteelData/gunsmith.json").read_text(encoding="utf-8-sig"))
w_a762 = next(w for w in gs["weapons"] if w["id"] == "ue_a762")
assert "body" in w_a762["allowed"], "ue_a762 missing body in allowed"
opt_em = next(o for o in w_a762["options"]["body"] if o["id"] == "a762_em_rail_system")
assert abs(opt_em["stats"]["bullet_speed_mult"] - 1.45) < 1e-6
assert abs(opt_em["stats"]["range_mult"] - 1.30) < 1e-6
assert abs(opt_em["stats"]["physical_armor_penetration"] - 0.20) < 1e-6
assert abs(opt_em["stats"]["recoil_mult"] - 0.85) < 1e-6

mo = json.loads((ROOT / "Content/ColdSteelData/modular_outfits.json").read_text(encoding="utf-8-sig"))
em_mo_key = "/Game/Weapons/A762/V2_20261209/EMRail/SK_A762_EMRail_Manny.SK_A762_EMRail_Manny"
assert mo["profiles"][em_mo_key]["hide_source_materials"] == [7, 8], "modular_outfits hide_source_materials mismatch"

u.log(f"AUDIT_EM_CONTRACTS_OK: lods={em_lods} slots={len(em_slots)} textures={len(tex_pkgs)} gunsmith=PASS modular_outfits=PASS")

# 2) Build D3D12 Studio Scene
actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
u.SystemLibrary.execute_console_command(world, "r.Streaming.PoolSize 2048")
u.SystemLibrary.execute_console_command(world, "r.Streaming.FullyLoadUsedTextures 1")
u.SystemLibrary.execute_console_command(world, "r.ScreenPercentage 100")

for a in list(actor_sub.get_all_level_actors()):
    try:
        actor_sub.destroy_actor(a)
    except Exception:
        pass

dir_lights = []


def spawn_dir_light(pitch, yaw, intensity, rgb, cast_shadows=False):
    a = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 350), u.Rotator(0, float(pitch), float(yaw)))
    lc = a.get_component_by_class(u.DirectionalLightComponent)
    lc.set_mobility(u.ComponentMobility.MOVABLE)
    lc.set_editor_property("intensity", float(intensity))
    lc.set_editor_property("light_color", u.Color(int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255), 255))
    lc.set_editor_property("cast_shadows", bool(cast_shadows))
    dir_lights.append((lc, float(intensity)))


spawn_dir_light(-32.0, -135.0, 4.4, (1.00, 0.98, 0.94), True)
spawn_dir_light(-18.0,  -40.0, 3.2, (0.88, 0.94, 1.00), False)
spawn_dir_light(-22.0,   45.0, 3.6, (0.94, 0.97, 1.00), False)
spawn_dir_light(-20.0,  140.0, 3.2, (0.99, 0.96, 0.92), False)
spawn_dir_light(-70.0,  -90.0, 2.4, (0.98, 0.99, 1.00), False)
spawn_dir_light( 25.0,  -90.0, 1.6, (0.92, 0.94, 0.98), False)

sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 300), u.Rotator(0, 0, 0))
sc = sky.get_component_by_class(u.SkyLightComponent)
sc.set_mobility(u.ComponentMobility.MOVABLE)
sc.set_editor_property("intensity", 2.8)
env_cube = u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment")
if env_cube:
    sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sc.set_editor_property("cubemap", env_cube)
sc.recapture_sky()

cube_mesh = u.load_asset("/Engine/BasicShapes/Cube")
base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
backdrop_mids = []
for loc, scl in (
    (u.Vector(0, 0, -60), u.Vector(16, 16, 0.04)),
    (u.Vector(0, -650, 180), u.Vector(16, 0.1, 12)),
    (u.Vector(0, 650, 180), u.Vector(16, 0.1, 12)),
    (u.Vector(-650, 0, 180), u.Vector(0.1, 16, 12)),
    (u.Vector(650, 0, 180), u.Vector(0.1, 16, 12)),
):
    bd = actor_sub.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0, 0, 0))
    bm = bd.static_mesh_component
    bm.set_static_mesh(cube_mesh)
    bm.set_world_scale3d(scl)
    bm.set_cast_shadow(False)
    if base_mat:
        bmid = bm.create_dynamic_material_instance(0, base_mat)
        if bmid:
            bmid.set_vector_parameter_value("Color", u.LinearColor(0.16, 0.19, 0.24, 1.0))
            backdrop_mids.append(bmid)

point_lights = []
for p_loc, p_int, p_col in [
    (u.Vector(110, -20, 145), 110.0, (1.0, 0.98, 0.95)),
    (u.Vector(-100, -20, 145), 110.0, (0.93, 0.96, 1.0)),
]:
    pa = actor_sub.spawn_actor_from_class(u.PointLight, p_loc, u.Rotator(0, 0, 0))
    plc = pa.get_component_by_class(u.PointLightComponent)
    plc.set_mobility(u.ComponentMobility.MOVABLE)
    plc.set_editor_property("intensity", float(p_int))
    plc.set_editor_property("attenuation_radius", 500.0)
    plc.set_editor_property("source_radius", 40.0)
    plc.set_editor_property("source_length", 80.0)
    plc.set_editor_property("cast_shadows", False)
    plc.set_editor_property("light_color", u.Color(int(p_col[0] * 255), int(p_col[1] * 255), int(p_col[2] * 255), 255))
    point_lights.append((plc, float(p_int)))

idle_anim = u.load_asset(A762_IDLE)
rifle_actor = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 100), u.Rotator(0, 0, 0))
skc = rifle_actor.skeletal_mesh_component
skc.set_skeletal_mesh_asset(sk_em)
skc.set_forced_lod(1)
skc.set_bounds_scale(2.5)
try:
    skc.set_update_animation_in_editor(True)
    skc.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
except Exception:
    pass
skc.override_animation_data(idle_anim, is_looping=True, is_playing=True, position=0.0, play_rate=0.0)
skc.set_position(0.0, False)

# Folding sights (V2.2 slim low-profile!)
sight_hinges = [u.Vector(0.00056, -0.05576, 0.1065), u.Vector(0.00056, 0.49144, 0.0935)]
sight_actors = []
for idx, spath in enumerate([REAR_SIGHT, FRONT_SIGHT]):
    sm = u.load_asset(spath)
    if not sm:
        continue
    sa = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 100), u.Rotator(0, 0, 0))
    smc = sa.static_mesh_component
    smc.set_mobility(u.ComponentMobility.MOVABLE)
    smc.set_static_mesh(sm)
    smc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    smc.attach_to_component(skc, u.Name("WPN_root"), u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.KEEP_RELATIVE, False)
    smc.set_relative_location(sight_hinges[idx], False, False)
    smc.set_relative_rotation(u.Rotator(0, 0, 0), False, False)
    smc.set_relative_scale3d(u.Vector(0.01, 0.01, 0.01))
    sight_actors.append(sa)


def set_slot_visible(slot_idx, vis):
    try:
        skc.show_material_section(slot_idx, 0, bool(vis), 0)
    except Exception:
        pass


def set_arms_visible(vis):
    set_slot_visible(7, vis)
    set_slot_visible(8, vis)


def set_sights_visible(vis):
    for sa in sight_actors:
        sa.static_mesh_component.set_visibility(bool(vis))


def set_sights_folded(folded):
    for i, sa in enumerate(sight_actors):
        rot = u.Rotator(0.0, 0.0, 0.0) if not folded else u.Rotator(0.0, -90.0 if i == 0 else 90.0, 0.0)
        sa.static_mesh_component.set_relative_rotation(rot, False, False)


rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
cap_actor = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, -200, 120), u.Rotator(0, 0, 0))
cap = cap_actor.capture_component2d
cap.set_editor_property("texture_target", rt)
cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
cap.set_editor_property("capture_every_frame", False)
cap.set_editor_property("capture_on_movement", False)


def set_exposure(ev_bias, bloom=0.18):
    pps = cap.get_editor_property("post_process_settings")
    pps.set_editor_property("override_auto_exposure_method", True)
    pps.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pps.set_editor_property("override_auto_exposure_bias", True)
    pps.set_editor_property("auto_exposure_bias", float(ev_bias))
    pps.set_editor_property("override_bloom_intensity", True)
    pps.set_editor_property("bloom_intensity", float(bloom))
    cap.set_editor_property("post_process_settings", pps)


set_exposure(12.60, bloom=0.16)
u.AutomationLibrary.finish_loading_before_screenshot()
cap.capture_scene()
u.AutomationLibrary.finish_loading_before_screenshot()

wpn_tm = skc.get_socket_transform(u.Name("WPN_root"), u.RelativeTransformSpace.RTS_WORLD)
wpn_origin = wpn_tm.translation
wpn_rot = wpn_tm.rotation
ax_x = wpn_rot.get_axis_x()
ax_y = wpn_rot.get_axis_y()
ax_z = wpn_rot.get_axis_z()


def gun_pt(lx_cm, ly_cm, lz_cm):
    return u.Vector(
        wpn_origin.x + ax_x.x * lx_cm + ax_y.x * ly_cm + ax_z.x * lz_cm,
        wpn_origin.y + ax_x.y * lx_cm + ax_y.y * ly_cm + ax_z.y * lz_cm,
        wpn_origin.z + ax_x.z * lx_cm + ax_y.z * ly_cm + ax_z.z * lz_cm,
    )


def look_at(eye, tgt):
    dx, dy, dz = tgt.x - eye.x, tgt.y - eye.y, tgt.z - eye.z
    yaw = math.degrees(math.atan2(dy, dx))
    pitch = math.degrees(math.atan2(dz, math.hypot(dx, dy)))
    return u.Rotator(0.0, pitch, yaw)


def snap(name, eye_local, tgt_local, fov=36.0, show_arms=False):
    set_arms_visible(show_arms)
    eye = gun_pt(*eye_local)
    tgt = gun_pt(*tgt_local)
    cap_actor.set_actor_location_and_rotation(eye, look_at(eye, tgt), False, True)
    cap.set_editor_property("fov_angle", float(fov))
    u.AutomationLibrary.finish_loading_before_screenshot()
    cap.capture_scene()
    cap.capture_scene()
    u.RenderingLibrary.export_render_target(world, rt, str(RAW), f"{name}.png")
    u.log(f"QA_EM_SNAP: {name}")


# 01..04: Hero angles & concept-matched 1P macros
snap("01_em_right_full",        (-145.0,  10.0,   2.0), (0.0,  10.0,  2.0), fov=36.0)
snap("02_em_left_full",         ( 145.0,  10.0,   2.0), (0.0,  10.0,  2.0), fov=36.0)
snap("03_em_rear_1p_macro",     ( -32.0, -32.0,  16.5), (0.0,  10.0,  5.5), fov=36.0)
snap("04_em_front_coils_macro", ( -48.0,  62.0,  16.5), (0.0,  34.0,  5.8), fov=34.0)

# 05: 1P bare-hands hip view
snap("05_em_1p_bare_arms",      (  14.0, -38.0,  17.0), (0.0,  22.0,  4.5), fov=46.0, show_arms=True)

# 06: 1P ADS iron-sight alignment (exact V2.2 Z=11.104 cm!)
snap("06_em_1p_ads_irons",      (   0.06, -26.0,  11.11), (0.06, 49.14, 11.10), fov=24.0, show_arms=False)

# 07: Barrel Lightning VFX preview (approved OrbitV2 fragments + cyan EM arc light around coils!)
orbit_sm = u.load_asset(ORBIT_MESH)
orbit_m = u.load_asset(ORBIT_MAT)
vfx_actors = []
if orbit_sm and orbit_m:
    for i, (along_cm, roll_deg, sc_f) in enumerate([(23.5, 18.0, 0.27), (33.5, 142.0, 0.29), (42.5, 265.0, 0.26)]):
        oa = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 100), u.Rotator(0, 0, 0))
        omc = oa.static_mesh_component
        omc.set_mobility(u.ComponentMobility.MOVABLE)
        omc.set_static_mesh(orbit_sm)
        omc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        omc.set_cast_shadow(False)
        omc.attach_to_component(skc, u.Name("WPN_root"), u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.KEEP_RELATIVE, False)
        omc.set_relative_location(u.Vector(0.00056, along_cm / 100.0, 0.064), False, False)
        omc.set_relative_rotation(u.Rotator(roll_deg, 0.0, 90.0), False, False)
        omc.set_relative_scale3d(u.Vector(sc_f * 0.01, sc_f * 0.01, sc_f * 0.01))
        mid = omc.create_dynamic_material_instance(0, orbit_m)
        if mid:
            mid.set_scalar_parameter_value("Phase", i / 3.0)
            mid.set_scalar_parameter_value("Flash", 0.95)
        vfx_actors.append(oa)

arc_light = actor_sub.spawn_actor_from_class(u.PointLight, gun_pt(0.0, 33.5, 7.5), u.Rotator(0, 0, 0))
alc = arc_light.get_component_by_class(u.PointLightComponent)
alc.set_mobility(u.ComponentMobility.MOVABLE)
alc.set_editor_property("intensity_units", u.LightUnits.LUMENS)
alc.set_editor_property("intensity", 52.0)
alc.set_editor_property("attenuation_radius", 95.0)
alc.set_editor_property("light_color", u.Color(255, 200, 46, 255))
alc.set_editor_property("cast_shadows", False)
vfx_actors.append(arc_light)

snap("07_em_barrel_vfx",        ( -62.0,  58.0,  18.0), (0.0,  26.0,  5.5), fov=36.0)

# 08: Night / Low-Exposure test (verifying EyeAdaptationInverse avoids white-out!)
for lc, orig in dir_lights:
    lc.set_editor_property("intensity", orig * 0.14)
for plc, orig in point_lights:
    plc.set_editor_property("intensity", orig * 0.12)
sc.set_editor_property("intensity", 0.35)
for bm in backdrop_mids:
    bm.set_vector_parameter_value("Color", u.LinearColor(0.04, 0.05, 0.07, 1.0))
set_exposure(11.15, bloom=0.22)
snap("08_em_night_exposure",    ( -46.0, -34.0,  18.0), (0.0,  14.0,  5.5), fov=38.0)

# Restore studio lighting & remove temp VFX actors
for va in vfx_actors:
    actor_sub.destroy_actor(va)
for lc, orig in dir_lights:
    lc.set_editor_property("intensity", orig)
for plc, orig in point_lights:
    plc.set_editor_property("intensity", orig)
sc.set_editor_property("intensity", 2.8)
for bm in backdrop_mids:
    bm.set_vector_parameter_value("Color", u.LinearColor(0.16, 0.19, 0.24, 1.0))
set_exposure(12.60, bloom=0.16)

# 09: Full Gunsmith Loadout Compatibility (Red dot + Suppressor + Drum + Foregrip + Folded sights!)
set_sights_folded(True)
loadout_actors = []


def attach_sm(asset_path, bone_name, loc, rot, scale):
    sm = u.load_asset(asset_path)
    if not sm:
        u.log_warning(f"Optional attachment not found: {asset_path}")
        return
    a = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 100), u.Rotator(0, 0, 0))
    c = a.static_mesh_component
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_static_mesh(sm)
    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    c.attach_to_component(skc, u.Name(bone_name), u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.KEEP_RELATIVE, False)
    c.set_relative_location(loc, False, False)
    c.set_relative_rotation(rot, False, False)
    c.set_relative_scale3d(scale)
    loadout_actors.append(a)


set_slot_visible(5, False)  # hide factory waffle mag -> attach drum
set_slot_visible(6, False)  # hide factory flash hider -> attach suppressor
attach_sm("/Game/Weapons/AKMIntegration/SovietFab/OpticSteel/SM_PanoramicRedDot", "WPN_root", u.Vector(0.00056, 0.12, 0.0995), u.Rotator(0, 0, 90.0), u.Vector(0.01, 0.01, 0.01))
attach_sm("/Game/Weapons/AKMIntegration/SovietFab/MuzzleSteel/SM_Suppressor", "WPN_root", u.Vector(0.00056, 0.51736, 0.05440), u.Rotator(0, 0, 180.0), u.Vector(0.01, 0.01, 0.01))
attach_sm("/Game/Weapons/A762/Accessories05/Meshes/SM_A762_DrumMag", "WPN_SOCKET_Magazine", u.Vector(0, 0, 0), u.Rotator(0, 0, 0), u.Vector(1.0, 1.0, 1.0))
attach_sm("/Game/Weapons/A762/Accessories05/Meshes/SM_A762_VerticalForegrip", "WPN_root", u.Vector(0, 0, 0), u.Rotator(0, 0, 0), u.Vector(1.0, 1.0, 1.0))

snap("09_em_full_loadout",      ( -88.0,  62.0,  20.0), (0.0,  16.0,  2.5), fov=40.0)

for la in loadout_actors:
    actor_sub.destroy_actor(la)
set_slot_visible(5, True)
set_slot_visible(6, True)
set_sights_folded(False)

# 10: Chroma-Key Receiver + EM Coil Shroud Render (ONLY Body + Handguard + Emissive + Copper for Gunsmith Medallion Icon!)
set_sights_visible(False)
for hidden_slot in (2, 3, 4, 5, 6, 7, 8):
    set_slot_visible(hidden_slot, False)
for bm in backdrop_mids:
    bm.set_vector_parameter_value("Color", u.LinearColor(0.0, 1.0, 0.0, 1.0))
set_exposure(12.55, bloom=0.14)
snap("10_em_receiver_chroma",   ( -92.0,  18.5,   6.0), (0.0,  18.5,  5.5), fov=32.0, show_arms=False)

# 11..14: V2.3 Dedicated Seam & Whole-Rifle Material Unity Macros (Magwell, Grip+Stock Trunnion, Mid-Bridge, Left Rear Unity!)
for restored_slot in (2, 3, 4, 5, 6):
    set_slot_visible(restored_slot, True)
set_sights_visible(True)
for bm in backdrop_mids:
    bm.set_vector_parameter_value("Color", u.LinearColor(0.16, 0.19, 0.24, 1.0))
set_exposure(12.60, bloom=0.16)
# Note: in UE WPN_root cm coords, +Y is FORWARD (muzzle at +51.7 cm, mag at +6..+15 cm, grip at -6..-1 cm, stock at -12..-34 cm)!
snap("11_seam_magwell",         ( -36.0,  14.0,  -3.5), (0.0,  10.5,  1.2), fov=32.0)
snap("12_seam_grip_stock",      ( -42.0, -14.0,   5.5), (0.0,  -7.5,  3.8), fov=34.0)
snap("13_seam_mid_bridge",      ( -34.0,  26.0,  10.5), (0.0,  19.0,  5.5), fov=32.0)
snap("14_seam_left_rear_unity", (  44.0, -15.0,   6.0), (0.0,  -7.0,  4.2), fov=34.0)

saved_pngs = sorted(p.name for p in RAW.glob("*.png"))
u.log(f"A762_EM_RAIL_D3D12_QA_COMPLETE=1 saved_pngs={len(saved_pngs)}")
if len(saved_pngs) < 14:
    raise RuntimeError(f"Expected 14 PNGs in {RAW}, found {len(saved_pngs)}: {saved_pngs}")
u.SystemLibrary.quit_editor()
