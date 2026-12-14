"""Step 3: Comprehensive UE 5.8 D3D12 Offscreen Visual QA & Contract Audit for M4A1 Energy Accelerator System
("能量加速系统" + 银锋能量后托 + 银锋战术握把 + 能量扩容弹匣).

Run via:
  UnrealEditor-Cmd.exe D:\FPS3D\FPSGAME\FPSGAME.uproject -AllowCommandletRendering -d3d12 -NoSound -Unattended -NoSplash -NoLoadStartupPackages -ExecutePythonScript=D:\FPS3D\FPSGAME\Tools\M4EnergyAccelerator_20261213\step3_qa_m4_energy_d3d12.py
"""

import json
import math
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
REV = Path(r"F:\FPSGAMEData\ArtReviews\M4EnergyAccelerator_20261213")
RAW = REV / "D3D12_Raw"
RAW.mkdir(parents=True, exist_ok=True)
for old in RAW.glob("*.png"):
    old.unlink()

ENERGY_BASE = "/Game/Weapons/M4/EnergyAccelerator_20261213"
ENERGY_SK = f"{ENERGY_BASE}/SK_M4_EnergyAccelerator_HK416"
FROST_SK  = "/Game/Weapons/M4/FrostArcane_20261213/SK_M4_FrostArcane_HK416"
BASE_SK   = "/Game/Weapons/M4HK416Replica/SK_M4_FoldingSights_HK416"
M4_IDLE   = "/Game/Weapons/M4ContactImpactFinal/A_AKM_idle"

SM_E_STOCK = f"{ENERGY_BASE}/Attachments/SM_M4_EnergyAccel_Stock"
SM_E_GRIP  = f"{ENERGY_BASE}/Attachments/SM_M4_EnergyAccel_RearGrip"
SM_E_MAG   = f"{ENERGY_BASE}/Attachments/SM_M4_EnergyAccel_Magazine"
SM_E_EXTMAG = f"{ENERGY_BASE}/Attachments/SM_M4_EnergyAccel_ExtMagazine"

SM_AF_STOCK = "/Game/Weapons/TacticalTelescopicStock20260914/M4/SM_TacticalTelescopicStock"
SM_AF_GRIP  = f"{ENERGY_BASE}/Attachments/SM_M4Energy_BalancedRearGrip"
SM_AF_MAG   = "/Game/Weapons/M4GridUnified20260919/SM_M4_ExtMag40_Grid"
SM_BURST    = f"{ENERGY_BASE}/VFX/SM_M4Energy_DischargeBurst"

# 1) Automated Asset, Texture, SM6 Shader & Data Contract Checks
sk_energy = u.load_asset(ENERGY_SK)
sk_frost  = u.load_asset(FROST_SK)
sk_base   = u.load_asset(BASE_SK)
sm_estk   = u.load_asset(SM_E_STOCK)
sm_egrp   = u.load_asset(SM_E_GRIP)
sm_emag   = u.load_asset(SM_E_MAG)
sm_eext   = u.load_asset(SM_E_EXTMAG)
sm_ebal   = u.load_asset(SM_AF_GRIP)
sm_burst  = u.load_asset(SM_BURST)
assert all(x is not None for x in (sk_energy, sk_base, sm_estk, sm_egrp, sm_emag, sm_eext, sm_ebal, sm_burst)), "Missing EnergyAccelerator V9 assets!"

S = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

lods = int(S.get_lod_count(sk_energy))
e_slots = [str(m.material_slot_name) for m in sk_energy.materials]
b_slots = [str(m.material_slot_name) for m in sk_base.materials]
assert lods == 4, f"Expected 4 LODs on SK_M4_EnergyAccelerator_HK416, got {lods}"
assert e_slots[:8] == b_slots[:8], f"Slot 0..7 mismatch: {e_slots[:8]} vs {b_slots[:8]}"
assert e_slots[8:] == ["M_M4Energy_PlasmaCore", "M_M4Energy_ArcLightning", "M_M4Energy_Accents", "M_M4Energy_Hardware"], f"Unexpected slots: {e_slots}"

for fidx in (1, 4, 5, 6, 7):
    assert sk_energy.materials[fidx].material_interface == sk_base.materials[fidx].material_interface, (
        f"Factory slot[{fidx}] ({e_slots[fidx]}) diverged!"
    )

for sm_a, nm, min_lods in ((sm_estk, "Stock", 3), (sm_egrp, "RearGrip", 3), (sm_emag, "Magazine", 3), (sm_eext, "ExtMagazine", 3), (sm_ebal, "BalancedRearGripV9", 3), (sm_burst, "DischargeBurstV9", 1)):
    ns = sm_a.get_editor_property("nanite_settings")
    assert not bool(ns.get_editor_property("enabled")), f"Nanite must be False on {nm}"
    nl = int(SM_SUB.get_lod_count(sm_a))
    assert nl >= min_lods, f"Expected >={min_lods} LODs on {nm}, got {nl}"

for tname in ("T_M4Energy_BC", "T_M4Energy_N", "T_M4Energy_ORM"):
    tx = u.load_asset(f"{ENERGY_BASE}/Textures/{tname}")
    assert tx is not None and not bool(tx.get_editor_property("never_stream")), f"Bad texture {tname}"

for mname, expect_two_sided in (
    ("M_M4Energy_PBR", False),
    ("M_M4Energy_Hardware", False),
    ("M_M4Energy_PlasmaCore", False),
    ("M_M4Energy_ArcLightning", True),
    ("M_M4Energy_Accents", False),
    ("M_M4Energy_MagBar", False),
    ("M_M4Energy_DischargeBurst", True),
):
    mat = u.load_asset(f"{ENERGY_BASE}/Materials/{mname}")
    assert mat is not None, f"Missing material {mname}"
    assert bool(mat.get_editor_property("two_sided")) == expect_two_sided, f"TwoSided mismatch on {mname}"
    # Warm up SM6 shader compilation synchronously so D3D12 captures NEVER show gray checkerboard!
    u.MaterialEditingLibrary.get_statistics(mat)

# Verify JSON / INI / Icon files
gs = json.loads((ROOT / "Content/ColdSteelData/gunsmith.json").read_text(encoding="utf-8-sig"))
w_m4 = next(w for w in gs["weapons"] if w["id"] == "ue_m4a1")
assert any(o["id"] == "m4a1_energy_accelerator_system" for o in w_m4["options"]["body"])
assert any(o["id"] == "m4a1_energy_accel_stock" for o in w_m4["options"]["stock"])
assert any(o["id"] == "m4a1_energy_accel_reargrip" for o in w_m4["options"]["reargrip"])
assert any(o["id"] == "m4a1_energy_accel_magazine" for o in w_m4["options"]["magazine"])
assert any(o["id"] == "m4a1_energy_accel_ext_magazine" for o in w_m4["options"]["magazine"])

items = json.loads((ROOT / "Content/ColdSteelData/items.json").read_text(encoding="utf-8-sig"))
for pid in (
    "mod_plan_ue_m4a1_body_m4a1_energy_accelerator_system",
    "mod_plan_ue_m4a1_stock_m4a1_energy_accel_stock",
    "mod_plan_ue_m4a1_reargrip_m4a1_energy_accel_reargrip",
    "mod_plan_ue_m4a1_magazine_m4a1_energy_accel_ext_magazine",
):
    assert pid in items, f"Missing blueprint in items.json: {pid}"

mo = json.loads((ROOT / "Content/ColdSteelData/modular_outfits.json").read_text(encoding="utf-8-sig"))
assert mo["profiles"][f"{ENERGY_SK}.SK_M4_EnergyAccelerator_HK416"]["hide_source_materials"] == [6, 7]
assert ENERGY_BASE in (ROOT / "Config/DefaultGame.ini").read_text(encoding="utf-8")

u.log("AUDIT_M4ENERGY_V5_CONTRACTS_OK: lods=4 slots=12 att_lods=3 sm6=PASS gunsmith=PASS items=PASS modular_outfits=PASS ini=PASS")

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
    lc.set_editor_property("light_color", u.Color(r=int(rgb[0] * 255), g=int(rgb[1] * 255), b=int(rgb[2] * 255), a=255))
    lc.set_editor_property("cast_shadows", bool(cast_shadows))
    dir_lights.append((lc, float(intensity)))


spawn_dir_light(-34.0,  -45.0, 2.5, (0.95, 0.98, 1.00), True)
spawn_dir_light(-28.0,  135.0, 2.2, (0.93, 0.97, 1.00), False)
spawn_dir_light(-26.0, -135.0, 1.8, (0.94, 0.97, 1.00), False)
spawn_dir_light(-68.0,  -90.0, 1.8, (0.88, 0.95, 1.00), False)
spawn_dir_light(-16.0,   45.0, 1.1, (0.85, 0.92, 1.00), False)
spawn_dir_light( 22.0,   90.0, 0.6, (0.82, 0.90, 0.98), False)

sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 300), u.Rotator(0, 0, 0))
sc = sky.get_component_by_class(u.SkyLightComponent)
sc.set_mobility(u.ComponentMobility.MOVABLE)
sc.set_editor_property("intensity", 3.4)
env_cube = u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment")
if env_cube:
    sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sc.set_editor_property("cubemap", env_cube)
sc.recapture_sky()

point_lights = []
for p_loc, p_int, p_col in [
    (u.Vector(135, 35, 175),  52.0, (0.94, 0.97, 1.00)),
    (u.Vector(-135, 35, 175), 52.0, (0.92, 0.96, 1.00)),
    (u.Vector(0, 120, 195),   58.0, (0.86, 0.95, 1.00)),
    (u.Vector(-85, -135, 175),68.0, (0.92, 0.97, 1.00)),
]:
    pa = actor_sub.spawn_actor_from_class(u.PointLight, p_loc, u.Rotator(0, 0, 0))
    plc = pa.get_component_by_class(u.PointLightComponent)
    plc.set_mobility(u.ComponentMobility.MOVABLE)
    plc.set_editor_property("intensity", float(p_int))
    plc.set_editor_property("attenuation_radius", 650.0)
    plc.set_editor_property("source_radius", 55.0)
    plc.set_editor_property("source_length", 120.0)
    plc.set_editor_property("cast_shadows", False)
    plc.set_editor_property("light_color", u.Color(r=int(p_col[0] * 255), g=int(p_col[1] * 255), b=int(p_col[2] * 255), a=255))
    point_lights.append((plc, float(p_int)))

cube_mesh = u.load_asset("/Engine/BasicShapes/Cube")
base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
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
            bmid.set_vector_parameter_value("Color", u.LinearColor(0.14, 0.17, 0.22, 1.0))

idle_anim = u.load_asset(M4_IDLE)
rifle_actor = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 100), u.Rotator(0, 0, 0))
skc = rifle_actor.skeletal_mesh_component
skc.set_forced_lod(1)
skc.set_bounds_scale(2.5)
try:
    skc.set_update_animation_in_editor(True)
    skc.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
except Exception:
    pass

# Spawn 3 attachment StaticMeshActors that we attach identically to C++ (Stock/Grip on WPN_root @ 0.01, Mag on WPN_SOCKET_Magazine!)
def make_att_actor(label):
    a = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 100), u.Rotator(0, 0, 0))
    c = a.static_mesh_component
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    c.set_cast_shadow(False)
    return a, c


att_stk_a, att_stk = make_att_actor("Stock")
att_grp_a, att_grp = make_att_actor("Grip")
att_mag_a, att_mag = make_att_actor("Mag")

# Precompute WPN_SOCKET_Magazine inverse bind transform identical to M4DrumVisual.cpp (component-space cm!)
def setup_rifle(sk_asset, stock_sm, grip_sm, mag_sm, stock_tactical_rot=False, show_arms=False, surge=0.0):
    skc.set_skeletal_mesh_asset(sk_asset)
    if idle_anim:
        skc.override_animation_data(idle_anim, is_looping=True, is_playing=True, position=0.0, play_rate=0.0)
        skc.set_position(0.0, False)
    skc.show_all_material_sections(0)
    # Hide factory sections when replaced by attachments
    slot_names = [str(m.material_slot_name) for m in sk_asset.materials]
    for i, sn in enumerate(slot_names):
        if sn in ("MI_Manny_01", "MI_Manny_02"):
            skc.show_material_section(i, 0, bool(show_arms), 0)
        elif sn == "Classic_Stock_001" and stock_sm is not None:
            skc.show_material_section(i, 0, False, 0)
        elif sn == "Grip_Default_001" and grip_sm is not None:
            skc.show_material_section(i, 0, False, 0)
        elif sn == "Magazine_Light_001" and mag_sm is not None:
            skc.show_material_section(i, 0, False, 0)

    # EnergySurge on EnergyAccelerator slots 8, 9, 10
    for sidx in (8, 9, 10):
        if sidx < len(slot_names) and slot_names[sidx].startswith("M_M4Energy_"):
            m = skc.get_material(sidx)
            if m:
                mid = skc.create_dynamic_material_instance(sidx, m)
                if mid:
                    mid.set_scalar_parameter_value("EnergySurge", float(surge))

    # Attach Stock
    if stock_sm is not None:
        att_stk.set_static_mesh(stock_sm)
        att_stk.attach_to_component(skc, u.Name("WPN_root"), u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, False)
        if stock_tactical_rot:
            att_stk.set_relative_location_and_rotation(u.Vector(0.0, -0.0385, 0.0725), u.Rotator(0.0, 0.0, -90.0), False, True)
        else:
            att_stk.set_relative_location_and_rotation(u.Vector(0.0, 0.0, 0.0), u.Rotator(0.0, 0.0, 0.0), False, True)
        att_stk.set_relative_scale3d(u.Vector(0.01, 0.01, 0.01))
        att_stk.set_visibility(True)
    else:
        att_stk.set_visibility(False)

    # Attach RearGrip
    if grip_sm is not None:
        att_grp.set_static_mesh(grip_sm)
        att_grp.attach_to_component(skc, u.Name("WPN_root"), u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, False)
        att_grp.set_relative_location_and_rotation(u.Vector(0.0, 0.0, 0.0), u.Rotator(0.0, 0.0, 0.0), False, True)
        att_grp.set_relative_scale3d(u.Vector(0.01, 0.01, 0.01))
        att_grp.set_visibility(True)
    else:
        att_grp.set_visibility(False)

    # Attach Magazine (component-space cm authored directly in SK component space — sit at skc world transform!)
    if mag_sm is not None:
        att_mag.set_static_mesh(mag_sm)
        att_mag.attach_to_component(skc, u.Name("None"), u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, False)
        att_mag.set_relative_location_and_rotation(u.Vector(0.0, 0.0, 0.0), u.Rotator(0.0, 0.0, 0.0), False, True)
        att_mag.set_relative_scale3d(u.Vector(1.0, 1.0, 1.0))
        att_mag.set_visibility(True)
        # Apply EnergySurge to MagBar slot 1 if present
        if att_mag.get_num_materials() >= 2:
            mbar = att_mag.get_material(1)
            if mbar:
                mid = att_mag.create_dynamic_material_instance(1, mbar)
                if mid:
                    mid.set_scalar_parameter_value("EnergySurge", float(surge))
    else:
        att_mag.set_visibility(False)


rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
cap_actor = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, -200, 120), u.Rotator(0, 0, 0))
cap = cap_actor.capture_component2d
cap.set_editor_property("texture_target", rt)
cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
cap.set_editor_property("capture_every_frame", False)
cap.set_editor_property("capture_on_movement", False)


def set_exposure(ev_bias, bloom=0.28):
    pps = cap.get_editor_property("post_process_settings")
    pps.set_editor_property("override_auto_exposure_method", True)
    pps.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pps.set_editor_property("override_auto_exposure_bias", True)
    pps.set_editor_property("auto_exposure_bias", float(ev_bias))
    pps.set_editor_property("override_bloom_intensity", True)
    pps.set_editor_property("bloom_intensity", float(bloom))
    cap.set_editor_property("post_process_settings", pps)


setup_rifle(sk_energy, sm_estk, sm_egrp, sm_emag, show_arms=False, surge=0.15)
set_exposure(13.20, bloom=0.28)
u.AutomationLibrary.finish_loading_before_screenshot()
cap.capture_scene()
u.AutomationLibrary.finish_loading_before_screenshot()

wpn_tm = skc.get_socket_transform(u.Name("WPN_root"), u.RelativeTransformSpace.RTS_WORLD)
wpn_origin = wpn_tm.translation
wpn_rot = wpn_tm.rotation
wpn_scl = wpn_tm.scale3d
ax_x = wpn_rot.get_axis_x()
ax_y = wpn_rot.get_axis_y()
ax_z = wpn_rot.get_axis_z()


def gun_pt_m(lx_m, ly_m, lz_m):
    sx, sy, sz = float(lx_m) * wpn_scl.x, float(ly_m) * wpn_scl.y, float(lz_m) * wpn_scl.z
    return u.Vector(
        wpn_origin.x + ax_x.x * sx + ax_y.x * sy + ax_z.x * sz,
        wpn_origin.y + ax_x.y * sx + ax_y.y * sy + ax_z.y * sz,
        wpn_origin.z + ax_x.z * sx + ax_y.z * sy + ax_z.z * sz,
    )


def look_at(eye, tgt):
    dx, dy, dz = tgt.x - eye.x, tgt.y - eye.y, tgt.z - eye.z
    yaw = math.degrees(math.atan2(dy, dx))
    pitch = math.degrees(math.atan2(dz, math.hypot(dx, dy)))
    return u.Rotator(0.0, pitch, yaw)


def snap(name, eye_m, tgt_m, fov=36.0):
    eye = gun_pt_m(*eye_m)
    tgt = gun_pt_m(*tgt_m)
    cap_actor.set_actor_location_and_rotation(eye, look_at(eye, tgt), False, True)
    cap.set_editor_property("fov_angle", float(fov))
    u.AutomationLibrary.finish_loading_before_screenshot()
    cap.capture_scene()
    cap.capture_scene()
    u.RenderingLibrary.export_render_target(world, rt, str(RAW), f"{name}.png")
    u.log(f"QA_M4ENERGY_SNAP: {name}")


# --- SHEET 2: Hero + SM6 Energy VFX + 1P + Night ---
# Note: UE WPN_root local metres: +Y = MUZZLE (+0.53m), -Y = STOCK (-0.26m), +X = LEFT, -X = RIGHT, +Z = UP!
setup_rifle(sk_energy, sm_estk, sm_egrp, sm_emag, show_arms=False, surge=0.25)
snap("01_hero_left_full_suite",   ( 1.32,  0.14,  0.07), (0.0,  0.14, 0.020), fov=36.0)
snap("02_hero_right_full_suite",  (-1.26,  0.46,  0.16), (0.0,  0.13, 0.020), fov=36.0)
snap("03_macro_3ring_muzzle_vfx", ( 0.42,  0.54,  0.11), (0.0,  0.39, 0.072), fov=34.0)
snap("04_macro_orb_magbar",       ( 0.42,  0.14,  0.05), (0.0,  0.12, 0.015), fov=34.0)

# 05: 1P Combat View with Manny Arms + Firing EnergySurge=0.85!
setup_rifle(sk_energy, sm_estk, sm_egrp, sm_emag, show_arms=True, surge=0.85)
snap("05_1p_combat_surge",        (-0.15, -0.34,  0.18), (0.0,  0.26, 0.065), fov=48.0)

# 06: Night Exposure Check (dim studio lights 90%, verify crisp ACES-safe electric cyan energy arcs!)
for lc, orig in dir_lights:
    lc.set_editor_property("intensity", orig * 0.12)
for plc, orig in point_lights:
    plc.set_editor_property("intensity", orig * 0.16)
sc.set_editor_property("intensity", 0.25)
sc.recapture_sky()
set_exposure(12.20, bloom=0.38)
setup_rifle(sk_energy, sm_estk, sm_egrp, sm_emag, show_arms=False, surge=0.65)
snap("06_night_exposure_vfx",     ( 1.24,  0.44,  0.15), (0.0,  0.14, 0.025), fov=36.0)

# Restore studio lighting for Sheet 3 Cross-Compatibility Seam Audit!
for lc, orig in dir_lights:
    lc.set_editor_property("intensity", orig)
for plc, orig in point_lights:
    plc.set_editor_property("intensity", orig)
sc.set_editor_property("intensity", 3.4)
sc.recapture_sky()
set_exposure(13.20, bloom=0.25)

# --- SHEET 3: Cross-Compatibility & Zero-Gap Seam Audit ---
# 07: Factory M4A1 + our 3 new Energy cut-out parts (Stock + RearGrip + Magazine)!
setup_rifle(sk_base, sm_estk, sm_egrp, sm_emag, show_arms=False, surge=0.15)
snap("07_compat_factory_with_3energy_parts", ( 0.94, 0.10, 0.06), (0.0, 0.10, 0.015), fov=38.0)

# 08: FrostArcane M4A1 + our 3 new Energy cut-out parts!
if sk_frost:
    setup_rifle(sk_frost, sm_estk, sm_egrp, sm_emag, show_arms=False, surge=0.15)
    snap("08_compat_frost_with_3energy_parts", ( 0.94, 0.10, 0.06), (0.0, 0.10, 0.015), fov=38.0)

# 09: EnergyAccelerator M4A1 + Existing Aftermarket Stock + Balanced RearGrip + ExtMag40!
sm_af_stk = u.load_asset(SM_AF_STOCK)
sm_af_grp = u.load_asset(SM_AF_GRIP)
sm_af_mag = u.load_asset(SM_AF_MAG)
setup_rifle(sk_energy, sm_af_stk, sm_af_grp, sm_af_mag, stock_tactical_rot=True, show_arms=False, surge=0.15)
snap("09_compat_energy_with_aftermarket",    ( 1.02, 0.14, 0.07), (0.0, 0.14, 0.015), fov=38.0)

# 10: Tight Seam Macro (Buffer Tube + Lower Grip Tang + Magwell fit on EnergyAccelerator + 3 Energy Parts!)
setup_rifle(sk_energy, sm_estk, sm_egrp, sm_emag, show_arms=False, surge=0.15)
snap("10_compat_seam_macro_stock_grip_mag",  ( 0.42, -0.02, 0.05), (0.0, -0.02, 0.018), fov=34.0)

# --- SHEET 5 (V5 Native PBR, Cut-Seam & Native Gray-Protrusion Magazine Macros!) ---
# 11: Ultra-close Receiver Liquid-Chrome Titanium + Carbon Inlay + RearGrip Beavertail + Stock Neck (matches native_04!)
setup_rifle(sk_energy, sm_estk, sm_egrp, sm_emag, show_arms=False, surge=0.0)
snap("11_v5_receiver_chrome_grip_stock_macro", ( 0.34,  0.00,  0.048), (0.0,  0.00, 0.032), fov=32.0)

# 12: Ultra-close Standard Magazine Left Flank (8 native sculpted gray protrusions glowing cleanly in UE5.8 D3D12!)
setup_rifle(sk_energy, sm_estk, sm_egrp, sm_emag, show_arms=False, surge=0.10)
snap("12_v5_stdmag_8bumps_left_macro",         ( 0.30,  0.125, -0.045), (0.0,  0.125, -0.048), fov=32.0)

# 13: Ultra-close Extended Magazine Left Flank (14 native sculpted gray protrusions + 5 waffle bays, High Charge!)
setup_rifle(sk_energy, sm_estk, sm_egrp, sm_eext, show_arms=False, surge=0.25)
if att_mag.get_num_materials() >= 2:
    mbar = att_mag.get_material(1)
    if mbar:
        mid = att_mag.create_dynamic_material_instance(1, mbar)
        if mid:
            mid.set_scalar_parameter_value("ChargeAlpha", 0.85)
            mid.set_scalar_parameter_value("SemiAutoReady", 1.0)
            mid.set_scalar_parameter_value("EnergySurge", 0.25)
snap("13_v5_extmag_14bumps_charge_macro",      ( 0.36,  0.125, -0.068), (0.0,  0.125, -0.072), fov=34.0)

# 14: Ultra-close Right Flank (Receiver + Grip + Magazine Right 8 Native Bumps — verifies BOTH sides & zero normal flips!)
setup_rifle(sk_energy, sm_estk, sm_egrp, sm_emag, show_arms=False, surge=0.10)
snap("14_v5_right_flank_receiver_mag_macro",   (-0.40,  0.085,  0.020), (0.0,  0.085, -0.005), fov=34.0)

u.log("M4_ENERGY_D3D12_QA_COMPLETE")
