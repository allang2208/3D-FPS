"""Step 4: Comprehensive UE 5.8 D3D12 Multi-Angle, v3.2 Micro-POM, Overload/Mist/Reload/Muzzle VFX,
1P/ADS, Night Exposure, Full Loadout & Gunsmith Medallion Icon QA Suite for A762 Amethyst Energy System.
"""
import json
import math
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
WORK = ROOT / "Work/A762Amethyst_20261209"
RAW = WORK / "D3D12_QA"
RAW.mkdir(parents=True, exist_ok=True)
for old in RAW.glob("*.png"):
    old.unlink()

AM_BASE = "/Game/Weapons/A762/V2_20261209/Amethyst"
AM_MESH = f"{AM_BASE}/SK_A762_Amethyst_Manny"
BASE_MESH = "/Game/Weapons/A762/Integrated20260920/SK_A762_Manny"
A762_IDLE = "/Game/Weapons/A762/Integrated20260920/Animations/A_A762_idle"
REAR_SIGHT = "/Game/Weapons/A762/Accessories05/Meshes/SM_A762_RearSight"
FRONT_SIGHT = "/Game/Weapons/A762/Accessories05/Meshes/SM_A762_FrontSight"
MUZZLE_FLASH_SM = f"{AM_BASE}/VFX/SM_A762Amethyst_MuzzleFlash"
MUZZLE_FLASH_MAT = f"{AM_BASE}/VFX/M_A762Amethyst_MuzzleFlash"
VENT_MIST_MAT = f"{AM_BASE}/VFX/M_A762Amethyst_VentMist"
RELOAD_CHIME = f"{AM_BASE}/Audio/S_A762Amethyst_ReloadChime"

# 1) Automated Asset, v3.2 Texture & Contract Gate Checks
sk_am = u.load_asset(AM_MESH)
sk_base = u.load_asset(BASE_MESH)
if not sk_am or not sk_base:
    raise RuntimeError(f"Missing SK assets: am={sk_am} base={sk_base}")

S = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
am_lods = int(S.get_lod_count(sk_am))
am_slots = [str(m.material_slot_name) for m in sk_am.materials]
base_slots = [str(m.material_slot_name) for m in sk_base.materials]
assert am_lods == 4, f"Expected 4 LODs, got {am_lods}"
assert am_slots[:9] == base_slots[:9], f"Slot 0..8 mismatch: {am_slots[:9]} vs {base_slots[:9]}"
assert am_slots[9] == "M_A762_Amethyst_Gold" and am_slots[10] == "M_A762_Amethyst_Crystal", f"Unexpected slots: {am_slots}"

# Check V4.3 focused 15 textures: NeverStream=False + v3.2 linear H uses TC_DEFAULT & TCQ_HIGHEST (never TC_Grayscale!)
tex_count = 0
for short in ("Body", "Handguard", "Flash_Hider"):
    for suf in ("BC", "R", "N", "Mask"):
        tp = f"{AM_BASE}/Textures/T_A762Amethyst_{short}_{suf}"
        tx = u.load_asset(tp)
        assert tx is not None, f"Missing texture {tp}"
        assert not bool(tx.get_editor_property("never_stream")), f"NeverStream must be False on {tp}"
        tex_count += 1
for short in ("Body", "Handguard"):
    tp = f"{AM_BASE}/Textures/T_A762Amethyst_{short}_H"
    tx = u.load_asset(tp)
    assert tx is not None, f"Missing v3.2 height texture {tp}"
    assert not bool(tx.get_editor_property("never_stream")), f"NeverStream must be False on {tp}"
    assert not bool(tx.get_editor_property("srgb")), f"sRGB must be False on {tp}"
    assert tx.get_editor_property("compression_settings") == u.TextureCompressionSettings.TC_DEFAULT, f"v3.2 H must use TC_DEFAULT: {tp}"
    assert tx.get_editor_property("compression_quality") == u.TextureCompressionQuality.TCQ_HIGHEST, f"v3.2 H must use TCQ_HIGHEST: {tp}"
    tex_count += 1
tx_fr = u.load_asset(f"{AM_BASE}/Textures/T_A762Amethyst_Crystal_Fracture")
assert tx_fr is not None and not bool(tx_fr.get_editor_property("never_stream")), "Missing/invalid Crystal_Fracture"
tex_count += 1

for short in ("Body", "Handguard", "Flash_Hider"):
    mp = f"{AM_BASE}/Materials/MI_A762Amethyst_{short}"
    mi = u.load_asset(mp)
    assert mi is not None, f"Missing MI {mp}"
    bpo = mi.get_editor_property("base_property_overrides")
    assert not bool(bpo.get_editor_property("two_sided")), f"TwoSided must be False on {mp}"

# V4.4 Zero-Orphan Gate: ensure all 21 retired V3 FactoryRearGrip/Stock/Magazine packages are gone!
for short in ("FactoryRearGrip", "FactoryStock_Metal", "FactoryStock_Rubber", "Magazine"):
    assert not u.EditorAssetLibrary.does_asset_exist(f"{AM_BASE}/Materials/MI_A762Amethyst_{short}"), f"Orphan MI still exists: {short}"
    for suf in ("BC", "R", "N", "Mask"):
        assert not u.EditorAssetLibrary.does_asset_exist(f"{AM_BASE}/Textures/T_A762Amethyst_{short}_{suf}"), f"Orphan Tex still exists: {short}_{suf}"
assert not u.EditorAssetLibrary.does_asset_exist(f"{AM_BASE}/Textures/T_A762Amethyst_FactoryRearGrip_H"), "Orphan Grip H still exists"

# V4.3/V4.4 Factory Preservation Gate: slots 2..5 (Grip, Stock Metal/Rubber, Magazine) & 7..8 (Manny Arms) must match SK_A762_Manny verbatim!
for fidx in (2, 3, 4, 5, 7, 8):
    am_mat = sk_am.materials[fidx].material_interface
    base_mat_ref = sk_base.materials[fidx].material_interface
    assert am_mat == base_mat_ref, f"Slot[{fidx}] ({am_slots[fidx]}) diverged from factory SK_A762_Manny: {am_mat} vs {base_mat_ref}"

for mp in (f"{AM_BASE}/Materials/M_A762Amethyst_ArmorPOM", f"{AM_BASE}/Materials/M_A762Amethyst_Gold", f"{AM_BASE}/Materials/M_A762Amethyst_Crystal"):
    mat = u.load_asset(mp)
    assert mat is not None and not bool(mat.get_editor_property("two_sided")), f"TwoSided must be False on {mp}"

assert u.load_asset(MUZZLE_FLASH_SM) is not None, "Missing SM_A762Amethyst_MuzzleFlash"
assert u.load_asset(MUZZLE_FLASH_MAT) is not None, "Missing M_A762Amethyst_MuzzleFlash"
assert u.load_asset(VENT_MIST_MAT) is not None, "Missing M_A762Amethyst_VentMist"
assert u.load_asset(RELOAD_CHIME) is not None, "Missing S_A762Amethyst_ReloadChime"

# Verify JSON contracts
gs = json.loads((ROOT / "Content/ColdSteelData/gunsmith.json").read_text(encoding="utf-8-sig"))
w_a762 = next(w for w in gs["weapons"] if w["id"] == "ue_a762")
opt_am = next(o for o in w_a762["options"]["body"] if o["id"] == "a762_amethyst_energy_system")
assert opt_am["name"] == "魔力紫水晶能量系统"
se = json.loads((ROOT / "Content/ColdSteelData/status_effects.json").read_text(encoding="utf-8-sig"))
assert any(e["type"] == "amethystFocus" for e in se["effects"]), "Missing amethystFocus in status_effects.json"
mo = json.loads((ROOT / "Content/ColdSteelData/modular_outfits.json").read_text(encoding="utf-8-sig"))
am_mo_key = f"{AM_MESH}.SK_A762_Amethyst_Manny"
assert mo["profiles"][am_mo_key]["hide_source_materials"] == [7, 8], "modular_outfits hide_source_materials mismatch"

u.log(f"AUDIT_AMETHYST_CONTRACTS_OK: lods={am_lods} slots={len(am_slots)} textures={tex_count} v32_H=TC_DEFAULT+TCQ_HIGHEST gunsmith=PASS status=PASS modular_outfits=PASS")

# Pre-warm SM6 shaders for translucent/additive VFX materials synchronously before any SceneCapture2D snap!
mf_sm = u.load_asset(MUZZLE_FLASH_SM)
mf_mat = u.load_asset(MUZZLE_FLASH_MAT)
vent_mist_mat = u.load_asset(VENT_MIST_MAT)
for _vmat in (mf_mat, vent_mist_mat):
    try:
        u.MaterialEditingLibrary.get_statistics(_vmat)
    except Exception:
        pass

# 2) Build D3D12 Studio Scene (calibrated for dark studio contrast showcasing pearl-white ceramic + violet + gold + amethyst crystal!)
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


# Crisp studio key + cool/warm rim calibrated for realistic porcelain ceramic shading (zero blown-out white!)
spawn_dir_light(-36.0,  -42.0, 3.1, (1.00, 0.97, 0.93), True)
spawn_dir_light(-28.0,  138.0, 2.8, (0.96, 0.95, 1.00), False)
spawn_dir_light(-18.0,   48.0, 1.8, (0.88, 0.92, 1.00), False)
spawn_dir_light(-22.0, -138.0, 1.7, (1.00, 0.94, 0.88), False)
spawn_dir_light(-74.0,  -90.0, 1.6, (0.97, 0.98, 1.00), False)
spawn_dir_light( 22.0,   90.0, 1.1, (0.90, 0.88, 0.96), False)

sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 300), u.Rotator(0, 0, 0))
sc = sky.get_component_by_class(u.SkyLightComponent)
sc.set_mobility(u.ComponentMobility.MOVABLE)
sc.set_editor_property("intensity", 1.75)
env_cube = u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment")
if env_cube:
    sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sc.set_editor_property("cubemap", env_cube)
sc.recapture_sky()

cube_mesh = u.load_asset("/Engine/BasicShapes/Cube")
base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
backdrop_mids = []
STUDIO_BG = u.LinearColor(0.06, 0.07, 0.09, 1.0)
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
            bmid.set_vector_parameter_value("Color", STUDIO_BG)
            backdrop_mids.append(bmid)

point_lights = []
for p_loc, p_int, p_col in [
    (u.Vector(110, 15, 145), 95.0, (1.0, 0.98, 0.96)),
    (u.Vector(-110, 15, 145), 95.0, (0.95, 0.95, 1.0)),
    (u.Vector(90, 85, 130), 65.0, (1.0, 0.97, 0.94)),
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
skc.set_skeletal_mesh_asset(sk_am)
skc.set_forced_lod(1)
skc.set_bounds_scale(2.5)
try:
    skc.set_update_animation_in_editor(True)
    skc.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
except Exception:
    pass
skc.override_animation_data(idle_anim, is_looping=True, is_playing=True, position=0.0, play_rate=0.0)
skc.set_position(0.0, False)

# Create MIDs on V4.3 Amethyst dynamic slots (Body=0, Handguard=1, Gold=9, Crystal=10) so QA can drive OverloadAlpha/ConductionWave!
mids = {}
for sidx in (0, 1, 9, 10):
    mat = skc.get_material(sidx)
    if mat:
        mids[sidx] = skc.create_dynamic_material_instance(sidx, mat)


def set_amethyst_fx(overload=0.15, mag_energy=1.0, wave=-1.0):
    for sidx, mid in mids.items():
        if sidx in (0, 1, 10):
            mid.set_scalar_parameter_value("OverloadAlpha", float(overload))
        if sidx == 10:
            mid.set_scalar_parameter_value("MagEnergy", float(mag_energy))
        mid.set_scalar_parameter_value("ConductionWave", float(wave))


set_amethyst_fx(0.14, 1.0, -1.0)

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


set_exposure(12.05, bloom=0.18)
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
    u.log(f"QA_AM_SNAP: {name}")


# Note: WPN_root local cm coords: +Y = forward (muzzle +51.7), -X = right side, +X = left side (concept side!)
# 01: Left 3/4 Hero (matching uploaded concept orientation with generous margin from muzzle brake to buttpad!)
snap("01_am_left_hero",          ( 162.0,  -12.0,  18.0), (0.0,  10.0,  1.2), fov=35.0)
# 02: Right Full Profile (charging handle, ejection port, right crystal core — unclipped!)
snap("02_am_right_full",         (-164.0,   10.0,   6.0), (0.0,  10.0,  1.5), fov=36.0)
# 03: V4.3 Receiver Hero Macro (18K gold charging handle + stepped track + full-coverage gold bolt catch + royal amethyst core + selector!)
snap("03_am_rear_1p_macro",      (  46.0,    3.0,   8.5), (0.0,   5.5,  4.8), fov=34.0)
# 04: V4.3 Front Handguard Crystal Lattice + Factory-Style Amethyst 6P68 FSB + Gold Gas Plug + 5-Slot Compensator Macro!
snap("04_am_front_crystal_macro",(  52.0,   44.0,  10.5), (0.0,  40.0,  5.8), fov=34.0)

# 05: 1P Bare-Hands Hip View
snap("05_am_1p_bare_arms",       (  14.0,  -38.0,  17.0), (0.0,  22.0,  4.5), fov=46.0, show_arms=True)

# 06: 1P ADS Iron-Sight Alignment (exact V2.2 Z=11.104 cm!)
snap("06_am_1p_ads_irons",       (   0.06, -26.0,  11.11), (0.06, 49.14, 11.10), fov=24.0, show_arms=False)

# 07: Overload Resonance (OverloadAlpha=1.0 -> crackling violet-white internal veins + slender cold arcane vapor wisps rising from the 5 slanted upper vents!)
set_amethyst_fx(overload=1.0, mag_energy=1.20, wave=-1.0)
plane_mesh = u.load_asset("/Engine/BasicShapes/Plane")
smoke_mat = vent_mist_mat
mist_actors = []
if plane_mesh and smoke_mat:
    eye_ov = gun_pt(44.0, -24.0, 14.5)
    for idx_m, (mx, my, mz, msz, malpha) in enumerate([
        ( 2.0, -6.2,  7.4, 0.032, 0.42),
        ( 2.0, -5.3,  8.6, 0.038, 0.36),
        ( 2.0, -4.5,  9.8, 0.044, 0.30),
        ( 2.0, -3.6,  8.2, 0.036, 0.34),
        ( 2.0, -2.8, 10.6, 0.048, 0.24),
    ]):
        pos_w = gun_pt(mx, my, mz)
        ma = actor_sub.spawn_actor_from_class(u.StaticMeshActor, pos_w, u.Rotator(0, 0, 0))
        mc = ma.static_mesh_component
        mc.set_mobility(u.ComponentMobility.MOVABLE)
        mc.set_static_mesh(plane_mesh)
        mc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        mc.set_cast_shadow(False)
        d = eye_ov - pos_w
        rot_z = u.MathLibrary.make_rot_from_z(d)
        ma.set_actor_location_and_rotation(pos_w, rot_z, False, True)
        mc.set_world_scale3d(u.Vector(msz, msz, msz))
        mc.set_material(0, smoke_mat)
        mmid = mc.create_dynamic_material_instance(0, smoke_mat)
        if mmid:
            mmid.set_vector_parameter_value("Tint", u.LinearColor(0.68, 0.24, 1.0, 1.0))
            mmid.set_scalar_parameter_value("Seed", 1.1 + idx_m * 1.9)
            mmid.set_scalar_parameter_value("Emission", 4.8)
            mmid.set_scalar_parameter_value("Opacity", malpha)
        mist_actors.append(ma)

# Subtle localized violet crystal bounce (does NOT wash white porcelain pink!)
ov_light = actor_sub.spawn_actor_from_class(u.PointLight, gun_pt(4.5, 4.0, 5.5), u.Rotator(0, 0, 0))
ov_light.set_actor_location(gun_pt(4.5, 4.0, 5.5), False, True)
olc = ov_light.get_component_by_class(u.PointLightComponent)
olc.set_mobility(u.ComponentMobility.MOVABLE)
olc.set_editor_property("intensity_units", u.LightUnits.LUMENS)
olc.set_editor_property("intensity", 12.0)
olc.set_editor_property("attenuation_radius", 28.0)
olc.set_editor_property("light_color", u.Color(210, 115, 255, 255))
olc.set_editor_property("cast_shadows", False)
mist_actors.append(ov_light)

snap("07_am_overload_full",      (  44.0,  -24.0,  14.5), (0.0,   4.0,  7.0), fov=38.0)
for ma in mist_actors:
    actor_sub.destroy_actor(ma)

# 08: Reload Conduction Wave (ConductionWave=0.22 climbing sharply up champagne-gold magwell collar & surging inner crystal conduit!)
set_amethyst_fx(overload=0.28, mag_energy=1.45, wave=0.22)
snap("08_am_reload_conduction",  (  44.0,   14.0,  -1.5), (0.0,   7.5,  2.5), fov=34.0)

# 09: Angular Violet + Champagne-Gold Muzzle Flame preview (24 cm hero crystalline burst centered cleanly!)
set_amethyst_fx(overload=0.72, mag_energy=1.08, wave=-1.0)
mf_actors = []
if mf_sm and mf_mat:
    # Exact runtime transform match to FPSWeaponFXComponent::UpdateAmethystMuzzleFlash (world-space +X along barrel ax_y!)
    muzzle_w = gun_pt(0.056, 56.2, 5.44)
    rot_x_fwd = u.MathLibrary.make_rot_from_xz(ax_y, ax_z)
    fa = actor_sub.spawn_actor_from_class(u.StaticMeshActor, muzzle_w, rot_x_fwd)
    fc = fa.static_mesh_component
    fc.set_mobility(u.ComponentMobility.MOVABLE)
    fc.set_static_mesh(mf_sm)
    fc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    fc.set_cast_shadow(False)
    fa.set_actor_location_and_rotation(muzzle_w, rot_x_fwd, False, True)
    fc.set_world_scale3d(u.Vector(1.05, 1.05, 1.05))
    fc.set_material(0, mf_mat)
    fmid = fc.create_dynamic_material_instance(0, mf_mat)
    if fmid:
        fmid.set_scalar_parameter_value("Opacity", 1.0)
        fmid.set_scalar_parameter_value("Intensity", 8.5)
    mf_actors.append(fa)
    fl = actor_sub.spawn_actor_from_class(u.PointLight, gun_pt(6.0, 62.0, 7.0), u.Rotator(0, 0, 0))
    fl.set_actor_location(gun_pt(6.0, 62.0, 7.0), False, True)
    flc = fl.get_component_by_class(u.PointLightComponent)
    flc.set_mobility(u.ComponentMobility.MOVABLE)
    flc.set_editor_property("intensity_units", u.LightUnits.LUMENS)
    flc.set_editor_property("intensity", 85.0)
    flc.set_editor_property("attenuation_radius", 95.0)
    flc.set_editor_property("light_color", u.Color(235, 165, 255, 255))
    flc.set_editor_property("cast_shadows", False)
    mf_actors.append(fl)

snap("09_am_muzzle_flash",       (  88.0,   76.0,  16.0), (0.0,  58.0,  5.4), fov=38.0)
for fa in mf_actors:
    actor_sub.destroy_actor(fa)

# 10: Night / Low-Exposure test (verifying EyeAdaptationInverse avoids blown-out white crystal!)
set_amethyst_fx(overload=0.78, mag_energy=1.0, wave=-1.0)
for lc, orig in dir_lights:
    lc.set_editor_property("intensity", orig * 0.14)
for plc, orig in point_lights:
    plc.set_editor_property("intensity", orig * 0.12)
sc.set_editor_property("intensity", 0.30)
for bm in backdrop_mids:
    bm.set_vector_parameter_value("Color", u.LinearColor(0.025, 0.028, 0.04, 1.0))
set_exposure(11.05, bloom=0.20)
snap("10_am_night_exposure",     (  52.0,  -26.0,  16.0), (0.0,  12.0,  5.0), fov=38.0)

# Restore studio lighting
set_amethyst_fx(overload=0.14, mag_energy=1.0, wave=-1.0)
for lc, orig in dir_lights:
    lc.set_editor_property("intensity", orig)
for plc, orig in point_lights:
    plc.set_editor_property("intensity", orig)
sc.set_editor_property("intensity", 2.2)
for bm in backdrop_mids:
    bm.set_vector_parameter_value("Color", STUDIO_BG)
set_exposure(12.05, bloom=0.18)

# 11: Full Gunsmith Loadout Compatibility (Red dot + Suppressor + Drum + Foregrip + Folded sights!)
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


set_slot_visible(5, False)
set_slot_visible(6, False)
attach_sm("/Game/Weapons/A762/Accessories05/Meshes/SM_A762_panoramic_red_dot", "WPN_root", u.Vector(0.00056, 0.065, 0.0995), u.Rotator(0, 0, 90.0), u.Vector(0.01, 0.01, 0.01))
attach_sm("/Game/Weapons/A762/Accessories05/Meshes/SM_A762_tactical_suppressor", "WPN_root", u.Vector(0.00056, 0.51736, 0.05440), u.Rotator(0, 0, 180.0), u.Vector(0.01, 0.01, 0.01))
attach_sm("/Game/Weapons/A762/Accessories05/Meshes/SM_A762_drum", "WPN_SOCKET_Magazine", u.Vector(0.0, 0.0, 0.0), u.Rotator(0, 0, 0), u.Vector(0.01, 0.01, 0.01))
attach_sm("/Game/Weapons/A762/Accessories05/Meshes/SM_A762_tactical_vertical", "WPN_root", u.Vector(0.0, 0.0, 0.0), u.Rotator(0, 0, 0), u.Vector(0.01, 0.01, 0.01))

snap("11_am_full_loadout",       ( 148.0,   28.0,  18.0), (0.0,  16.0,  1.0), fov=38.0)

for la in loadout_actors:
    actor_sub.destroy_actor(la)
set_slot_visible(5, True)
set_slot_visible(6, True)
set_sights_folded(False)

# 12: Chroma-Key Receiver + Handguard + Gold + Crystal for Gunsmith Medallion Icon!
set_amethyst_fx(overload=0.45, mag_energy=1.0, wave=-1.0)
set_sights_visible(False)
for hidden_slot in (2, 3, 4, 5, 6, 7, 8):
    set_slot_visible(hidden_slot, False)
for bm in backdrop_mids:
    bm.set_vector_parameter_value("Color", u.LinearColor(0.0, 1.0, 0.0, 1.0))
set_exposure(12.25, bloom=0.14)
snap("12_am_receiver_chroma",    (  92.0,   18.5,   6.0), (0.0,  18.5,  5.5), fov=32.0, show_arms=False)

# 13 & 14: Seam Macros (Magwell Gold Collar + Translucent Mag Cage, Grip + Gold Trunnion Hinge + Violet Skeleton Stock)
for restored_slot in (2, 3, 4, 5, 6):
    set_slot_visible(restored_slot, True)
set_sights_visible(True)
set_amethyst_fx(overload=0.14, mag_energy=1.02, wave=-1.0)
for bm in backdrop_mids:
    bm.set_vector_parameter_value("Color", STUDIO_BG)
set_exposure(12.05, bloom=0.18)
snap("13_am_seam_magwell_gold",  (  38.0,   15.0,  -3.5), (0.0,   9.5,  0.2), fov=32.0)
snap("14_am_seam_grip_stock",    (  46.0,  -15.0,   4.5), (0.0, -10.0,  2.8), fov=36.0)

saved_pngs = sorted(p.name for p in RAW.glob("*.png"))
u.log(f"A762_AMETHYST_D3D12_QA_COMPLETE=1 saved_pngs={len(saved_pngs)}")
if len(saved_pngs) < 14:
    raise RuntimeError(f"Expected 14 PNGs in {RAW}, found {len(saved_pngs)}: {saved_pngs}")
u.SystemLibrary.quit_editor()
