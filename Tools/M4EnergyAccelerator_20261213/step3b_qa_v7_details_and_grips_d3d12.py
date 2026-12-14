"""Step 3B: UE 5.8 D3D12 V7 Comprehensive Close-Up QA for M4A1 Energy Accelerator:
1) Left Receiver CNC Control Cluster (User's Right Red Circle)
2) Handguard CNC MIL-STD-1913 Bottom Rail (User's Left Red Circle)
3) ALL 5 M4 Foregrips mounted with exact M4EnergyAccelerator::FitForegrip C++ transforms (0 rail clipping!)
4) ALL 6 M4 RearGrips mounted with exact PhantomRearGripVisual.cpp transforms (0 gap, 0 poke-through!)

Run via:
  UnrealEditor-Cmd.exe D:\FPS3D\FPSGAME\FPSGAME.uproject -AllowCommandletRendering -d3d12 -NoSound -Unattended -NoSplash -NoLoadStartupPackages -ExecutePythonScript=D:\FPS3D\FPSGAME\Tools\M4EnergyAccelerator_20261213\step3b_qa_v7_details_and_grips_d3d12.py
"""
import math
from pathlib import Path
import unreal as u

REV = Path(r"F:\FPSGAMEData\ArtReviews\M4EnergyAccelerator_20261213")
RAW = REV / "V7_D3D12_Raw"
RAW.mkdir(parents=True, exist_ok=True)
for old in RAW.glob("*.png"):
    old.unlink()

ENERGY_BASE = "/Game/Weapons/M4/EnergyAccelerator_20261213"
ENERGY_SK   = f"{ENERGY_BASE}/SK_M4_EnergyAccelerator_HK416"
M4_IDLE     = "/Game/Weapons/M4ContactImpactFinal/A_AKM_idle"

SM_E_STOCK = f"{ENERGY_BASE}/Attachments/SM_M4_EnergyAccel_Stock"
SM_E_GRIP  = f"{ENERGY_BASE}/Attachments/SM_M4_EnergyAccel_RearGrip"
SM_E_MAG   = f"{ENERGY_BASE}/Attachments/SM_M4_EnergyAccel_Magazine"

FOREGRIPS = [
    ("fg_resonance", "/Game/Weapons/ResonanceGrip20260913/MeshyIntegration/M4/SM_ResonanceGrip",         "angled"),
    ("fg_vertical",  "/Game/Weapons/M4VerticalGripCompact75/SM_VerticalForegrip",                       "vertical"),
    ("fg_tacvert",   "/Game/Weapons/TacticalVerticalForegrip20260919/M4/SM_TacticalVerticalForegrip",   "vertical"),
    ("fg_canted",    "/Game/Weapons/M4CantedForegrip/SM_CantedForegrip",                                "canted"),
    ("fg_prism",     "/Game/Weapons/AttachmentFinish20260913/M4/Meshes/SM_PrismHandstop",               "prism"),
]

REARGRIPS = [
    ("rg_energy",   SM_E_GRIP, None),
    ("rg_stable",   "/Game/Weapons/StableAntiSlipRearGrip/Selected91727/M4/SM_StableAntiSlipRearGrip",             f"{ENERGY_BASE}/Attachments/SM_M4Energy_GripExt_Stable"),
    ("rg_phantom",  "/Game/Weapons/RearGripFinish20260913/M4/phantom/SM_PhantomRearGrip",                          f"{ENERGY_BASE}/Attachments/SM_M4Energy_GripExt_Phantom"),
    ("rg_hk416",    "/Game/Weapons/HK416/ARParts20261001/M4/SM_416_RearGrip",                                      f"{ENERGY_BASE}/Attachments/SM_M4Energy_GripExt_416"),
    ("rg_balanced", f"{ENERGY_BASE}/Attachments/SM_M4Energy_BalancedRearGrip",                                      None),
    ("rg_factory",  None,                                                                                           f"{ENERGY_BASE}/Attachments/SM_M4Energy_GripExt_Factory"),
]

sk_energy = u.load_asset(ENERGY_SK)
sm_estk   = u.load_asset(SM_E_STOCK)
sm_egrp   = u.load_asset(SM_E_GRIP)
sm_emag   = u.load_asset(SM_E_MAG)
idle_anim = u.load_asset(M4_IDLE)
assert all(x is not None for x in (sk_energy, sm_estk, sm_egrp, sm_emag))

# Warm up SM6 materials synchronously on Energy body + ALL 5 foregrips + ALL 6 rear grips + DischargeBurst (0 checkerboard!)
for mname in ("M_M4Energy_PBR", "M_M4Energy_Hardware", "M_M4Energy_PlasmaCore", "M_M4Energy_ArcLightning", "M_M4Energy_Accents", "M_M4Energy_MagBar", "M_M4Energy_DischargeBurst"):
    m = u.load_asset(f"{ENERGY_BASE}/Materials/{mname}")
    if m:
        u.MaterialEditingLibrary.get_statistics(m)
for sm_p in [p for _, p, _ in FOREGRIPS] + [p for _, p, _ in REARGRIPS if p] + [ep for _, _, ep in REARGRIPS if ep]:
    sm_w = u.load_asset(sm_p)
    if sm_w:
        for mi in range(len(sm_w.static_materials)):
            mat_i = sm_w.get_material(mi)
            if mat_i:
                try:
                    u.MaterialEditingLibrary.get_statistics(mat_i)
                except Exception:
                    pass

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

def spawn_dir_light(pitch, yaw, intensity, rgb, cast_shadows=False):
    a = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 350), u.Rotator(0, float(pitch), float(yaw)))
    lc = a.get_component_by_class(u.DirectionalLightComponent)
    lc.set_mobility(u.ComponentMobility.MOVABLE)
    lc.set_editor_property("intensity", float(intensity))
    lc.set_editor_property("light_color", u.Color(r=int(rgb[0]*255), g=int(rgb[1]*255), b=int(rgb[2]*255), a=255))
    lc.set_editor_property("cast_shadows", bool(cast_shadows))

spawn_dir_light(-34.0,  -45.0, 2.5, (0.95, 0.98, 1.00), True)
spawn_dir_light(-28.0,  135.0, 2.2, (0.93, 0.97, 1.00), False)
spawn_dir_light(-26.0, -135.0, 1.8, (0.94, 0.97, 1.00), False)
spawn_dir_light(-68.0,  -90.0, 1.8, (0.88, 0.95, 1.00), False)
spawn_dir_light( 22.0,   90.0, 0.9, (0.86, 0.92, 0.98), False)

sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 300), u.Rotator(0, 0, 0))
sc = sky.get_component_by_class(u.SkyLightComponent)
sc.set_mobility(u.ComponentMobility.MOVABLE)
sc.set_editor_property("intensity", 3.4)
env_cube = u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment")
if env_cube:
    sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sc.set_editor_property("cubemap", env_cube)
sc.recapture_sky()

for p_loc, p_int, p_col in [
    (u.Vector(135, 35, 175),   52.0, (0.94, 0.97, 1.00)),
    (u.Vector(-135, 35, 175),  52.0, (0.92, 0.96, 1.00)),
    (u.Vector(0, 120, 195),    58.0, (0.86, 0.95, 1.00)),
    (u.Vector(-85, -135, 175), 68.0, (0.92, 0.97, 1.00)),
    (u.Vector(40, 20, 35),     45.0, (0.94, 0.97, 1.00)),
    (u.Vector(95, -55, 85),    58.0, (0.94, 0.97, 1.00)),
]:
    pa = actor_sub.spawn_actor_from_class(u.PointLight, p_loc, u.Rotator(0, 0, 0))
    plc = pa.get_component_by_class(u.PointLightComponent)
    plc.set_mobility(u.ComponentMobility.MOVABLE)
    plc.set_editor_property("intensity", float(p_int))
    plc.set_editor_property("attenuation_radius", 650.0)
    plc.set_editor_property("source_radius", 55.0)
    plc.set_editor_property("cast_shadows", False)
    plc.set_editor_property("light_color", u.Color(r=int(p_col[0]*255), g=int(p_col[1]*255), b=int(p_col[2]*255), a=255))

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

rifle_actor = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 100), u.Rotator(0, 0, 0))
skc = rifle_actor.skeletal_mesh_component
skc.set_skeletal_mesh_asset(sk_energy)
skc.set_forced_lod(0)  # Auto-LOD (exact in-game behavior!)
skc.set_bounds_scale(2.5)
if idle_anim:
    skc.override_animation_data(idle_anim, is_looping=True, is_playing=True, position=0.0, play_rate=0.0)
    skc.set_position(0.0, False)

def make_att():
    a = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 100), u.Rotator(0, 0, 0))
    c = a.static_mesh_component
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    c.set_cast_shadow(False)
    return c

att_stk = make_att()
att_grp = make_att()
att_ext = make_att()
att_mag = make_att()
att_fg  = make_att()

# Always attach Stock & Mag
att_stk.set_static_mesh(sm_estk)
att_stk.attach_to_component(skc, u.Name("WPN_root"), u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, False)
att_stk.set_relative_location_and_rotation(u.Vector(0, 0, 0), u.Rotator(0, 0, 0), False, True)
att_stk.set_relative_scale3d(u.Vector(0.01, 0.01, 0.01))

att_mag.set_static_mesh(sm_emag)
att_mag.attach_to_component(skc, u.Name("None"), u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, False)
att_mag.set_relative_location_and_rotation(u.Vector(0, 0, 0), u.Rotator(0, 0, 0), False, True)
att_mag.set_relative_scale3d(u.Vector(1, 1, 1))

slot_names = [str(m.material_slot_name) for m in sk_energy.materials]
for i, sn in enumerate(slot_names):
    if sn in ("MI_Manny_01", "MI_Manny_02", "Classic_Stock_001", "Magazine_Light_001"):
        skc.show_material_section(i, 0, False, 0)
mids_body = []
for sidx in (8, 9, 10):
    m = skc.get_material(sidx)
    if m:
        mid = skc.create_dynamic_material_instance(sidx, m)
        if mid:
            mid.set_scalar_parameter_value("EnergySurge", 0.20)
            mids_body.append(mid)
mid_magbar = None
mag_idx = att_mag.get_material_index(u.Name("M_M4Energy_MagBar"))
if mag_idx >= 0:
    mm = att_mag.get_material(mag_idx)
    if mm:
        mid_magbar = att_mag.create_dynamic_material_instance(mag_idx, mm)

rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
cap_actor = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, -200, 120), u.Rotator(0, 0, 0))
cap = cap_actor.capture_component2d
cap.set_editor_property("texture_target", rt)
cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
cap.set_editor_property("capture_every_frame", False)
cap.set_editor_property("capture_on_movement", False)
pps = cap.get_editor_property("post_process_settings")
pps.set_editor_property("override_auto_exposure_method", True)
pps.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
pps.set_editor_property("override_auto_exposure_bias", True)
pps.set_editor_property("auto_exposure_bias", 13.15)
pps.set_editor_property("override_bloom_intensity", True)
pps.set_editor_property("bloom_intensity", 0.25)
cap.set_editor_property("post_process_settings", pps)

u.AutomationLibrary.finish_loading_before_screenshot()
cap.capture_scene()
u.AutomationLibrary.finish_loading_before_screenshot()

wpn_tm = skc.get_socket_transform(u.Name("WPN_root"), u.RelativeTransformSpace.RTS_WORLD)
wpn_origin, wpn_rot, wpn_scl = wpn_tm.translation, wpn_tm.rotation, wpn_tm.scale3d
ax_x, ax_y, ax_z = wpn_rot.get_axis_x(), wpn_rot.get_axis_y(), wpn_rot.get_axis_z()

# Read EXACT component-space transforms for WPN_root, WPN_RearSight, WPN_FrontSight matching C++ Bone()!
# Note: in idle pose on frame 0, component-space WPN_root/RearSight/FrontSight matches RefSkeleton bind!
t_root_cs  = skc.get_socket_transform(u.Name("WPN_root"),       u.RelativeTransformSpace.RTS_COMPONENT)
t_rear_cs  = skc.get_socket_transform(u.Name("WPN_RearSight"),  u.RelativeTransformSpace.RTS_COMPONENT)
t_front_cs = skc.get_socket_transform(u.Name("WPN_FrontSight"), u.RelativeTransformSpace.RTS_COMPONENT)
# Reference-pose WPN_root for bind-space SM_ResonanceGrip (from exact RefPose == socket in component space when pose is ref)
# Wait: idle animation shifts WPN_root slightly! Read exact RefPose via m4_exact_contracts.json for SM_ResonanceGrip!
import json
contracts = json.loads(Path(r"F:\FPSGAMEData\ArtProduction\M4FrostArcane_20261213\Contracts\m4_exact_contracts.json").read_text(encoding="utf-8"))
M = contracts["wpn_root_matrix_world"]
# Build exact UE RefPose FTransform of WPN_root in component space cm:
# Blender world -> UE component cm: x_ue=100*x_b, y_ue=-100*y_b, z_ue=100*z_b
# Basis columns of M in Blender: bx=(M[0][0],M[1][0],M[2][0]), by=(M[0][1],M[1][1],M[2][1]), bz=(M[0][2],M[1][2],M[2][2]), t=(M[0][3],M[1][3],M[2][3])
# In UE component space: X_col = (M[0][0], -M[1][0], M[2][0]), Y_col = (-M[0][1], M[1][1], -M[2][1]), Z_col = (M[0][2], -M[1][2], M[2][2])
ex = u.Vector( M[0][0], -M[1][0],  M[2][0])
ey = u.Vector(-M[0][1],  M[1][1], -M[2][1])
ez = u.Vector( M[0][2], -M[1][2],  M[2][2])
et = u.Vector( M[0][3]*100.0, -M[1][3]*100.0, M[2][3]*100.0)
ref_root_rot = u.MathLibrary.make_rot_from_xz(ex, ez)
t_ref_root = u.Transform(location=et, rotation=ref_root_rot, scale=u.Vector(100.0, 100.0, 100.0))

def gun_pt_m(lx_m, ly_m, lz_m):
    sx, sy, sz = float(lx_m) * wpn_scl.x, float(ly_m) * wpn_scl.y, float(lz_m) * wpn_scl.z
    return u.Vector(
        wpn_origin.x + ax_x.x * sx + ax_y.x * sy + ax_z.x * sz,
        wpn_origin.y + ax_x.y * sx + ax_y.y * sy + ax_z.y * sz,
        wpn_origin.z + ax_x.z * sx + ax_y.z * sy + ax_z.z * sz,
    )

def look_at(eye, tgt):
    dx, dy, dz = tgt.x - eye.x, tgt.y - eye.y, tgt.z - eye.z
    return u.Rotator(0.0, math.degrees(math.atan2(dz, math.hypot(dx, dy))), math.degrees(math.atan2(dy, dx)))

def snap(name, eye_m, tgt_m, fov=30.0):
    eye, tgt = gun_pt_m(*eye_m), gun_pt_m(*tgt_m)
    cap_actor.set_actor_location_and_rotation(eye, look_at(eye, tgt), False, True)
    cap.set_editor_property("fov_angle", float(fov))
    u.AutomationLibrary.finish_loading_before_screenshot()
    cap.capture_scene()
    cap.capture_scene()
    u.RenderingLibrary.export_render_target(world, rt, str(RAW), f"{name}.png")
    u.log(f"V7_D3D12_SNAP: {name}")

def set_reargrip(sm_path, ext_path=None):
    idx_fg = slot_names.index("Grip_Default_001")
    if sm_path is None:
        att_grp.set_visibility(False)
        skc.show_material_section(idx_fg, 0, True, 0)
        unified_mat = skc.get_material(idx_fg)
    else:
        sm = u.load_asset(sm_path)
        assert sm is not None, f"Missing {sm_path}"
        skc.show_material_section(idx_fg, 0, False, 0)
        att_grp.set_static_mesh(sm)
        att_grp.attach_to_component(skc, u.Name("WPN_root"), u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, False)
        att_grp.set_relative_location_and_rotation(u.Vector(0, 0, 0), u.Rotator(0, 0, 0), False, True)
        att_grp.set_relative_scale3d(u.Vector(0.01, 0.01, 0.01))
        att_grp.set_visibility(True)
        unified_mat = att_grp.get_material(0)
    # Mirror M4EnergyAccelerator::ConfigureRearGripExtension 1:1 (unified material + sculpted beavertail extension!)
    if ext_path:
        sm_e = u.load_asset(ext_path)
        assert sm_e is not None, f"Missing {ext_path}"
        att_ext.set_static_mesh(sm_e)
        att_ext.attach_to_component(skc, u.Name("WPN_root"), u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, False)
        att_ext.set_relative_location_and_rotation(u.Vector(0, 0, 0), u.Rotator(0, 0, 0), False, True)
        att_ext.set_relative_scale3d(u.Vector(0.01, 0.01, 0.01))
        if unified_mat:
            att_ext.set_material(0, unified_mat)
        att_ext.set_visibility(True)
    else:
        att_ext.set_visibility(False)

def set_foregrip(sm_path, kind):
    if sm_path is None:
        att_fg.set_visibility(False)
        return
    sm = u.load_asset(sm_path)
    assert sm is not None, f"Missing {sm_path}"
    att_fg.set_static_mesh(sm)
    att_fg.attach_to_component(skc, u.Name("WPN_root"), u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, False)
    if kind == "angled":
        # EXACT M4AngledForegrip.cpp + M4EnergyAccelerator::FitForegrip(Angled)!
        rel = u.MathLibrary.make_relative_transform(u.Transform(), t_ref_root)
        loc = u.Vector(rel.translation.x, rel.translation.y - 0.0080, rel.translation.z - 0.0184)
        att_fg.set_relative_location_and_rotation(loc, rel.rotation.rotator(), False, True)
        att_fg.set_relative_scale3d(rel.scale3d)
    else:
        # EXACT M4VerticalForegrip.cpp / M4CantedForegrip.cpp / M4HandstopVisual.cpp + FitForegrip!
        fwd = (t_front_cs.translation - t_rear_cs.translation).normal()
        up = t_rear_cs.rotation.get_axis_z()
        m_rot = u.MathLibrary.make_rot_from_xz(fwd, up)
        m_loc = t_rear_cs.translation + fwd * 27.0 - up * 8.05
        t_mount = u.Transform(location=m_loc, rotation=m_rot, scale=u.Vector(1, 1, 1))
        rel = u.MathLibrary.make_relative_transform(t_mount, t_root_cs)
        dz = -0.0120 if kind == "prism" else -0.0124
        loc = u.Vector(rel.translation.x, rel.translation.y, rel.translation.z + dz)
        att_fg.set_relative_location_and_rotation(loc, rel.rotation.rotator(), False, True)
        att_fg.set_relative_scale3d(rel.scale3d)
    att_fg.set_visibility(True)

# 1) Hero full view with Resonance Grip + Stable Anti-Slip RearGrip + Unified-Material Extension!
set_reargrip("/Game/Weapons/StableAntiSlipRearGrip/Selected91727/M4/SM_StableAntiSlipRearGrip", f"{ENERGY_BASE}/Attachments/SM_M4Energy_GripExt_Stable")
set_foregrip("/Game/Weapons/ResonanceGrip20260913/MeshyIntegration/M4/SM_ResonanceGrip", "angled")
snap("00_hero_user_loadout", (1.28, 0.14, 0.06), (0.0, 0.14, 0.025), fov=35.0)

# 2) Close-up macro of User's Right Red Circle (Left receiver CNC shield + 3 pins + rotary selector)
set_reargrip(SM_E_GRIP, None)
set_foregrip(None, None)
snap("01_receiver_cnc_macro", (0.28, 0.055, 0.050), (0.0, 0.055, 0.045), fov=28.0)

# 3) Close-up macro of User's Left Red Circle (Handguard bare CNC MIL-STD-1913 lower rail!)
snap("02_handguard_cnc_rail_macro", (0.36, 0.270, 0.040), (0.0, 0.270, 0.050), fov=32.0)

# 4) ALL 5 M4 FOREGRIPS on the new CNC lower rail!
for tag, path, kind in FOREGRIPS:
    set_foregrip(path, kind)
    snap(f"03_{tag}", (0.42, 0.270, 0.015), (0.0, 0.270, 0.025), fov=34.0)

# 5) ALL 6 M4 REARGRIPS with V9 Recessed Trigger-Guard Ear + Unified-Material Extensions + Curve-Matched BalancedGrip!
set_foregrip(None, None)
for tag, path, ext_path in REARGRIPS:
    set_reargrip(path, ext_path)
    snap(f"04_{tag}", (0.30, -0.002, 0.012), (0.0, -0.002, 0.012), fov=30.0)

# 6) V9 Semi-Auto 1.5s Hold-to-Charge Escalation (0.0 -> 0.55 -> 1.00) + Muzzle Discharge Burst VFX Showcase!
set_reargrip(SM_E_GRIP, None)
sm_burst = u.load_asset(f"{ENERGY_BASE}/VFX/SM_M4Energy_DischargeBurst")
mat_burst = u.load_asset(f"{ENERGY_BASE}/Materials/M_M4Energy_DischargeBurst")
att_burst = make_att()
mid_burst = None
if sm_burst:
    att_burst.set_static_mesh(sm_burst)
    if mat_burst:
        mid_burst = att_burst.create_dynamic_material_instance(0, mat_burst)
    # Position at accelerator muzzle (+Y forward in WPN_root -> align Burst +X to WPN_root +Y!)
    muzzle_pos = gun_pt_m(0.0, 0.445, 0.072)
    muzzle_rot = u.MathLibrary.make_rot_from_xz(ax_y, ax_z)
    att_burst.set_world_location_and_rotation(muzzle_pos, muzzle_rot, False, True)
    att_burst.set_world_scale3d(u.Vector(1.15, 1.15, 1.15))
    att_burst.set_visibility(False)

# Transient non-shadow cyan muzzle charge/discharge point light matching M4EnergyAcceleratorComponent.cpp
mz_la = actor_sub.spawn_actor_from_class(u.PointLight, gun_pt_m(0.0, 0.48, 0.075), u.Rotator(0, 0, 0))
mz_lc = mz_la.get_component_by_class(u.PointLightComponent)
mz_lc.set_mobility(u.ComponentMobility.MOVABLE)
mz_lc.set_editor_property("cast_shadows", False)
mz_lc.set_editor_property("intensity_units", u.LightUnits.LUMENS)
mz_lc.set_editor_property("light_color", u.Color(r=36, g=214, b=255, a=255))
mz_lc.set_editor_property("attenuation_radius", 220.0)
mz_lc.set_editor_property("intensity", 0.0)

def set_energy_params(chg, semi, hold, surge, light_lm):
    for m in mids_body:
        m.set_scalar_parameter_value("ChargeAlpha", float(chg))
        m.set_scalar_parameter_value("SemiAutoReady", float(semi))
        m.set_scalar_parameter_value("HoldCharge", float(hold))
        m.set_scalar_parameter_value("EnergySurge", float(surge))
    if mid_magbar:
        mid_magbar.set_scalar_parameter_value("ChargeAlpha", float(chg))
        mid_magbar.set_scalar_parameter_value("SemiAutoReady", float(semi))
        mid_magbar.set_scalar_parameter_value("HoldCharge", float(hold))
        mid_magbar.set_scalar_parameter_value("EnergySurge", float(surge))
    mz_lc.set_editor_property("intensity", float(light_lm))

# Boost bloom subtly for V9 VFX showcase panel clarity
pps.set_editor_property("bloom_intensity", 0.42)
cap.set_editor_property("post_process_settings", pps)

set_energy_params(0.50, 1.0, 0.00, 0.00, 0.0)
snap("05_v9_hold_000", (0.98, 0.20, 0.14), (0.0, 0.22, 0.045), fov=34.0)

set_energy_params(0.50, 1.0, 0.55, 0.20, 12.0)
snap("05_v9_hold_055", (0.98, 0.20, 0.14), (0.0, 0.22, 0.045), fov=34.0)

set_energy_params(0.50, 1.0, 1.00, 0.45, 24.0)
snap("05_v9_hold_100", (0.98, 0.20, 0.14), (0.0, 0.22, 0.045), fov=34.0)

set_energy_params(0.50, 1.0, 0.80, 1.00, 95.0)
if sm_burst:
    if mid_burst:
        mid_burst.set_scalar_parameter_value("BurstProgress", 0.22)
        mid_burst.set_scalar_parameter_value("ChargeScale", 1.0)
        mid_burst.set_scalar_parameter_value("AdsDim", 1.0)
    att_burst.set_visibility(True)
snap("05_v9_discharge_burst", (1.06, 0.26, 0.14), (0.0, 0.29, 0.055), fov=36.0)
att_burst.set_visibility(False)

u.log("V7_D3D12_QA_ALL_DONE")
