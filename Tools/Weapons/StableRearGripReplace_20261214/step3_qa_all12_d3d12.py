"""
Step 3: Real UE 5.8 D3D12 Seam QA across ALL 12 firearms + legendary receivers (17 host combos total)!
Mounts each newly imported Silver Vanguard `stable_antislip_reargrip` using the EXACT runtime C++ mount transform,
hides Manny hands & factory grip material slots identically to runtime, warms up SM6 shaders, and captures
studio-lit macro side-profile seam shots centered on the receiver-to-grip-to-trigger-guard junction.
"""

import json
import math
from pathlib import Path
import unreal as u

REV = Path(r"F:\FPSGAMEData\ArtReviews\StableRearGripReplace_20261214")
RAW = REV / "D3D12_Raw"
RAW.mkdir(parents=True, exist_ok=True)
for old in RAW.glob("*.png"):
    old.unlink()

# Exact 17 host combinations covering ALL 12 supported firearms + all legendary receivers!
CASES = [
    # Sheet 2A: Rifles + M24 Skeleton (8)
    ("01_m4a1_factory",      "sk", "/Game/Weapons/M4HK416Replica/SK_M4_FoldingSights_HK416",
     "/Game/Weapons/StableRearGripV2_20261214/M4/SM_M4_StableAntiSlipRearGrip", "wpn_root_cm",
     ["Grip_Default_001"]),
    ("02_m4a1_frost",        "sk", "/Game/Weapons/M4/FrostArcane_20261213/SK_M4_FrostArcane_HK416",
     "/Game/Weapons/StableRearGripV2_20261214/M4/SM_M4_StableAntiSlipRearGrip", "wpn_root_cm",
     ["Grip_Default_001"]),
    ("03_m4a1_energy",       "sk", "/Game/Weapons/M4/EnergyAccelerator_20261213/SK_M4_EnergyAccelerator_HK416",
     "/Game/Weapons/StableRearGripV2_20261214/M4/SM_M4_StableAntiSlipRearGrip", "wpn_root_cm",
     ["Grip_Default_001"]),
    ("04_hk416_factory",     "sk", "/Game/Weapons/HK416/Reworked20260930/SK_HK416_Manny",
     "/Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_stable_antislip_reargrip", "bind_space_cm",
     ["M_HK416_FactoryRearGrip"]),
    ("05_hk416_silenthunter","sk", "/Game/Weapons/HK416/SilentHunter_20261214/SK_HK416_SilentHunter_Manny",
     "/Game/Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_stable_antislip_reargrip", "bind_space_cm",
     ["M_HK416_FactoryRearGrip"]),
    ("06_m16a2",             "sk", "/Game/Weapons/M16A2/Gameplay20260919/SK_M16_Manny",
     "/Game/Weapons/M16A2/UniversalAttachments20260920/Meshes/SM_M16_stable_antislip_reargrip", "wpn_root_cm",
     ["M_M16_PistolGrip"]),
    ("07_qbz191",            "sk", "/Game/Weapons/QBZ191/RearGrip20260913/SK_QBZ191_Manny",
     "/Game/Weapons/StableRearGripV2_20261214/QBZ191/SM_QBZ191_StableAntiSlipRearGrip", "wpn_root_cm",
     ["M_QBZ191_FactoryRearGrip"]),
    ("08_m24_skeleton",      "sm", "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_ReceiverStock_Native",
     "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_PistolGrip_stable", "m24_skeleton",
     []),

    # Sheet 2B: AK / LMG / Shotguns + Legendary Receivers (9)
    ("09_akm_factory",       "sk", "/Game/Weapons/AKMIntegration/SovietFab/RearGrip20260913/SK_AKM_MannyNative",
     "/Game/Weapons/StableRearGripV2_20261214/AKM/SM_AKM_StableAntiSlipRearGrip", "wpn_root_cm",
     ["M_AKM_FactoryRearGrip"]),
    ("10_akm_blackfalcon",   "sk", "/Game/Weapons/AKMBlackFalcon/R2/SK_AKM_BlackFalcon_FactoryIrons",
     "/Game/Weapons/StableRearGripV2_20261214/AKM/SM_AKM_StableAntiSlipRearGrip", "wpn_root_cm",
     ["M_AKM_FactoryRearGrip"]),
    ("11_a762_factory",      "sk", "/Game/Weapons/A762/Integrated20260920/SK_A762_Manny",
     "/Game/Weapons/A762/Accessories05/Meshes/SM_A762_stable_antislip_reargrip", "wpn_root_cm",
     ["M_A762_FactoryRearGrip"]),
    ("12_a762_emrail",       "sk", "/Game/Weapons/A762/V2_20261209/EMRail/SK_A762_EMRail_Manny",
     "/Game/Weapons/A762/Accessories05/Meshes/SM_A762_stable_antislip_reargrip", "wpn_root_cm",
     ["M_A762_FactoryRearGrip"]),
    ("13_saiga12k",          "sk", "/Game/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny",
     "/Game/Weapons/Saiga12K/Detail20261018/Attachments/SM_Saiga12K_stable_antislip_reargrip", "wpn_root_cm",
     ["M_AKM_FactoryRearGrip", "Saiga12K_RearGrip"]),
    ("14_pkm",               "sk", "/Game/Weapons/PKMLowpoly20260922/Accessories14/SK_PKM_Manny_Modular",
     "/Game/Weapons/PKMLowpoly20260922/Accessories14/Meshes/SM_PKM_stable_antislip_reargrip", "wpn_root_cm",
     ["PKM_WoodGripPanel__FactoryRearGrip"]),
    ("15_lmg201",            "sk", "/Game/Weapons/LMG201/Cover10/SK_LMG201_Cover10",
     "/Game/Weapons/LMG201/Accessories22/Meshes/SM_LMG201_stable_antislip_reargrip", "wpn_root_cm",
     ["M_LMG201_FactoryRearGrip", "M_LMG201_FactoryRearGrip_R30_Surface", "M_LMG201_FactoryRearGrip_R30_Interior",
      "M_LMG201_FactoryRearGrip_G43_Seat", "M_LMG201_FactoryRearGrip_G43", "M_LMG201_FactoryRearGrip_J44"]),
    ("16_m249",              "sk", "/Game/Weapons/M249/SK_M249_V7",
     "/Game/Weapons/M249/CommonParts20261108/Meshes/SM_M249_stable_antislip_reargrip", "wpn_root_cm",
     ["M249_Factory_RearGrip"]),
    ("17_super90",           "sk", "/Game/Weapons/Super90/Cransh20261006/SK_Super90_V7",
     "/Game/Weapons/Super90/RearGrips20261012/Meshes/SM_Super90_stable_antislip_reargrip", "bind_space_cm",
     ["S90_FactoryRearGrip"]),
]

MANNY_ARM_SLOTS = {
    "MI_Manny_01", "MI_Manny_02", "M_Manny_01", "M_Manny_02",
    "MI_Quinn_01", "MI_Quinn_02", "M_Mannequin_Arms",
}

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

# Warm up StableRearGrip materials synchronously
for mp in (
    "/Game/Weapons/StableRearGripV2_20261214/Materials/MI_StableRearGrip_PBR",
    "/Game/Weapons/StableRearGripV2_20261214/Materials/M_StableRearGrip_Hardware",
    "/Game/Weapons/M4/EnergyAccelerator_20261213/Materials/M_M4Energy_PBR",
):
    m = u.load_asset(mp)
    if m:
        try:
            u.MaterialEditingLibrary.get_statistics(m)
        except Exception:
            pass

# Balanced bright studio lighting (shows seam shadow lines & gunmetal PBR clearly from both sides!)
def spawn_dir_light(pitch, yaw, intensity, rgb, cast_shadows=False):
    a = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 350), u.Rotator(0, float(pitch), float(yaw)))
    lc = a.get_component_by_class(u.DirectionalLightComponent)
    lc.set_mobility(u.ComponentMobility.MOVABLE)
    lc.set_editor_property("intensity", float(intensity))
    lc.set_editor_property("light_color", u.Color(r=int(rgb[0]*255), g=int(rgb[1]*255), b=int(rgb[2]*255), a=255))
    lc.set_editor_property("cast_shadows", bool(cast_shadows))

spawn_dir_light(-32.0,  -42.0, 2.6, (0.96, 0.98, 1.00), True)
spawn_dir_light(-28.0,  138.0, 2.2, (0.94, 0.97, 1.00), False)
spawn_dir_light(-24.0, -135.0, 1.9, (0.94, 0.97, 1.00), False)
spawn_dir_light(-68.0,  -90.0, 1.7, (0.90, 0.95, 1.00), False)
spawn_dir_light( 25.0,   45.0, 1.0, (0.88, 0.92, 0.98), False)

sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 300), u.Rotator(0, 0, 0))
sc = sky.get_component_by_class(u.SkyLightComponent)
sc.set_mobility(u.ComponentMobility.MOVABLE)
sc.set_editor_property("intensity", 3.5)
env_cube = u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment")
if env_cube:
    sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sc.set_editor_property("cubemap", env_cube)
sc.recapture_sky()

# Dark studio enclosure so zero sky haze leaks behind seams
cube_mesh = u.load_asset("/Engine/BasicShapes/Cube")
base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
for loc, scl in (
    (u.Vector(0, 0, -250), u.Vector(16, 16, 0.1)),
    (u.Vector(0, -650, 100), u.Vector(16, 0.1, 14)),
    (u.Vector(0, 650, 100), u.Vector(16, 0.1, 14)),
    (u.Vector(-650, 0, 100), u.Vector(0.1, 16, 14)),
    (u.Vector(650, 0, 100), u.Vector(0.1, 16, 14)),
):
    bd = actor_sub.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0, 0, 0))
    bm = bd.static_mesh_component
    bm.set_static_mesh(cube_mesh)
    bm.set_world_scale3d(scl)
    bm.set_cast_shadow(False)

rt = u.RenderingLibrary.create_render_target2d(world, 1024, 680, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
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
pps.set_editor_property("auto_exposure_bias", 13.0)
pps.set_editor_property("override_bloom_intensity", True)
pps.set_editor_property("bloom_intensity", 0.18)
cap.set_editor_property("post_process_settings", pps)

# Dynamic studio key/rim/fill point lights that track each weapon's exact seam aim point!
track_lights = []
for rel, p_int in [
    (( -55.0, -35.0,  38.0), 48.0),
    (( -55.0,  35.0,  26.0), 42.0),
    ((  45.0,  25.0,  45.0), 38.0),
    (( -45.0, -10.0, -35.0), 28.0),
]:
    pa = actor_sub.spawn_actor_from_class(u.PointLight, u.Vector(0, 0, 100), u.Rotator(0, 0, 0))
    plc = pa.get_component_by_class(u.PointLightComponent)
    plc.set_mobility(u.ComponentMobility.MOVABLE)
    plc.set_editor_property("intensity", float(p_int))
    plc.set_editor_property("attenuation_radius", 500.0)
    plc.set_editor_property("source_radius", 32.0)
    plc.set_editor_property("cast_shadows", False)
    track_lights.append((pa, rel))


def look_rot(eye: u.Vector, target: u.Vector) -> u.Rotator:
    return u.MathLibrary.find_look_at_rotation(eye, target)


def hide_slots_on_skc(skc, sk_asset, hide_names: set):
    # Hide matching factory grip & Manny arm sections across LOD0..3 (handles both section=0 and section=slot_index!)
    for i, m in enumerate(sk_asset.materials):
        sn = str(m.material_slot_name)
        if sn in hide_names or sn in MANNY_ARM_SLOTS or "manny" in sn.lower() or ("arm" in sn.lower() and "handguard" not in sn.lower()):
            for lod in range(4):
                for sec in range(24):
                    try:
                        skc.show_material_section(i, sec, False, lod)
                    except Exception:
                        pass
            u.log(f"HIDDEN_SLOT: {sk_asset.get_name()}[{i}]={sn}")


results = []
BASE_LOC = u.Vector(0.0, 0.0, 100.0)

for tag, kind, host_path, grip_path, mount_mode, hide_slots in CASES:
    host_asset = u.load_asset(host_path)
    grip_asset = u.load_asset(grip_path)
    if not host_asset or not grip_asset:
        raise RuntimeError(f"Failed loading {tag}: host={host_path} grip={grip_path}")

    # Warm host materials
    if kind == "sk":
        for m in host_asset.materials:
            if m.material_interface:
                try:
                    u.MaterialEditingLibrary.get_statistics(m.material_interface)
                except Exception:
                    pass
    else:
        for m in host_asset.static_materials:
            if m.material_interface:
                try:
                    u.MaterialEditingLibrary.get_statistics(m.material_interface)
                except Exception:
                    pass

    if kind == "sk":
        host_actor = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, BASE_LOC, u.Rotator(0, 0, 0))
        host_comp = host_actor.skeletal_mesh_component
        host_comp.set_skeletal_mesh_asset(host_asset)
        host_comp.set_forced_lod(1)  # LOD0
        hide_slots_on_skc(host_comp, host_asset, set(hide_slots))
    else:
        host_actor = actor_sub.spawn_actor_from_class(u.StaticMeshActor, BASE_LOC, u.Rotator(0, 0, 0))
        host_comp = host_actor.static_mesh_component
        host_comp.set_static_mesh(host_asset)

    # Mount fitted Silver Vanguard grip via a separate StaticMeshActor attached cleanly with exact runtime transform
    grip_actor = actor_sub.spawn_actor_from_class(u.StaticMeshActor, BASE_LOC, u.Rotator(0, 0, 0))
    grip_comp = grip_actor.static_mesh_component
    grip_comp.set_mobility(u.ComponentMobility.MOVABLE)
    grip_comp.set_static_mesh(grip_asset)
    grip_comp.set_forced_lod_model(1)  # LOD0

    if mount_mode == "wpn_root_cm":
        grip_comp.attach_to_component(
            host_comp, u.Name("WPN_root"),
            u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, False
        )
        grip_comp.set_relative_location_and_rotation(u.Vector(0, 0, 0), u.Rotator(0, 0, 0), False, True)
        grip_comp.set_relative_scale3d(u.Vector(0.01, 0.01, 0.01))
    else:
        # bind_space_cm (hk416, super90) or m24_skeleton: exact identity in component space!
        grip_comp.attach_to_component(
            host_comp, u.Name("None"),
            u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, False
        )
        grip_comp.set_relative_location_and_rotation(u.Vector(0, 0, 0), u.Rotator(0, 0, 0), False, True)
        grip_comp.set_relative_scale3d(u.Vector(1.0, 1.0, 1.0))

    # Compute exact world-space grip bounding box & clean side-profile camera direction!
    bb = grip_asset.get_bounding_box()
    local_ctr = u.Vector(0.5 * (bb.min.x + bb.max.x), 0.5 * (bb.min.y + bb.max.y), 0.5 * (bb.min.z + bb.max.z))
    # Aim slightly above grip center (at upper 28% = exact receiver-seam + trigger guard junction!)
    seam_local = u.Vector(local_ctr.x, local_ctr.y, bb.max.z - 0.34 * (bb.max.z - bb.min.z))
    gtm = grip_comp.get_world_transform()
    aim = gtm.transform_location(seam_local)

    # Determine world-space lateral (+X) & up (+Z) axis of the mounted grip so EVERY shot is a crisp left-side macro profile!
    # In UE: M4/AKM/etc. +X in grip local space is Left side of gun; for 180-deg yawed guns (hk416, m24_skeleton, super90) -X is Left side.
    # Even simpler: check world-space X axis of grip_comp; viewing from world -X (standard left side of UE Manny weapons) puts muzzle LEFT!
    # Let's determine side direction directly from grip_comp's world X axis so camera is ALWAYS perpendicular to the grip side wall!
    gx = gtm.rotation.get_axis_x()
    gy = gtm.rotation.get_axis_y()
    gz = gtm.rotation.get_axis_z()
    # Pick the camera side where weapon muzzle is on the LEFT (standard gunsmith profile):
    # Wait: in world space on Manny weapons, WPN_root has vx=[-0.996,0,-0.087], vy=[0,-1,0] (muzzle=-Y_world!).
    # Looking from world -X toward +X: right-hand screen axis is -Y_world? Wait: cam forward=+X_world, cam up=+Z_world -> cam right = -Y_world (wait: cross(Z,X)=+Y_world!).
    # Wait: in UE Left-Handed coords, cam forward = +X, cam up = +Z -> cam RIGHT = cross(Up, Fwd) = cross(Z, X) = +Y!
    # So from world -X looking toward +X: -Y_world (muzzle on Manny weapons!) is on the LEFT, +Y_world (stock) is on the RIGHT!
    side_dir = u.Vector(-1.0, 0.0, 0.0)
    if mount_mode == "m24_skeleton":
        # M24 ReceiverStock has muzzle = -Y, stock = +Y -> viewing from -X puts muzzle LEFT, stock RIGHT!
        side_dir = u.Vector(-1.0, 0.0, 0.0)

    # Reposition tracking studio lights around this exact weapon's grip seam
    for pa, (dx, dy, dz) in track_lights:
        pa.set_actor_location(u.Vector(aim.x + dx, aim.y + dy, aim.z + dz), False, True)

    # Crisp macro side shot (29 cm away, 28 deg FOV -> ~14 cm vertical frame covering full grip + trigger guard + receiver!)
    eye = u.Vector(aim.x + side_dir.x * 29.0, aim.y - 1.0, aim.z + 1.2)
    cap_actor.set_actor_location_and_rotation(eye, look_rot(eye, aim), False, True)
    cap.set_editor_property("fov_angle", 28.0)

    u.AutomationLibrary.finish_loading_before_screenshot()
    cap.capture_scene()
    u.AutomationLibrary.finish_loading_before_screenshot()
    out_fn = f"{tag}.png"
    u.RenderingLibrary.export_render_target(world, rt, str(RAW), out_fn)
    u.log(f"CAPTURED_D3D12: {out_fn} aim=({aim.x:.1f},{aim.y:.1f},{aim.z:.1f})")
    results.append({"tag": tag, "file": out_fn, "host": host_path, "grip": grip_path})

    actor_sub.destroy_actor(grip_actor)
    actor_sub.destroy_actor(host_actor)

(RAW / "captures.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
u.log("STEP3_D3D12_ALL17_QA_DONE")
