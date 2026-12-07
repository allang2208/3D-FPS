"""Re-render Apprentice Staff equipment-bar / inventory icon (ue_apprentice_staff.png)
strictly matching ColdSteelMeleeIcon.cpp + ColdSteelWeaponIcons.cpp official studio standard:
  - Canvas: 256 x 1024 (1:4 vertical portrait matching grid_w=1, grid_h=4)
  - Angle:  0 deg straight vertical upright (ColdSteelMeleePreview::Rotation(Local, true))
            so backpack 1x4 renders upright and equipment bar Lay=true (-90 deg) lies dead-horizontal!
  - Camera: Orthographic from -X looking +X, OrthoWidth = max(Size.Y, Size.Z * Aspect) / 0.91
  - Studio: T_StudioEnvironment cubemap (Sky=1.0), Key (-35,-35) I=6.0, Fill (-15,150) I=3.0 (0.82,0.91,1.0)
  - Mats:   SM_Staff_Body + SM_Staff_head_crystal_false (M_StaffQuartzPreviewV23) + SM_Staff_grip_lining_false
"""
from __future__ import annotations

import time
from pathlib import Path
import unreal as u

BASE = "/Game/Weapons/ApprenticeStaff20260927"
PREVIEW_QUARTZ = "/Game/UI/GunsmithWorkbench/M_StaffQuartzPreviewV23"
WORLD_QUARTZ = BASE + "/QuartzAimV22/Materials/M_Staff_QuartzDenseV22"
STUDIO_CUBE = "/Game/UI/GunsmithWorkbench/T_StudioEnvironment"

OUT_RAW = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaff20261204\Export\EquipIconRaw")
OUT_RAW.mkdir(parents=True, exist_ok=True)

actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()

for cmd in ("r.Streaming.FullyLoadUsedTextures 1", "r.MipMapLODBias 0", "r.ForceLOD 0"):
    u.SystemLibrary.execute_console_command(world, cmd)

for a in list(actor_sub.get_all_level_actors()):
    if a.get_class().get_name() not in ("WorldSettings", "Brush"):
        try:
            actor_sub.destroy_actor(a)
        except Exception:
            pass


def spawn(cls, loc=u.Vector(0, 0, 0), rot=u.Rotator(0, 0, 0)):
    return actor_sub.spawn_actor_from_class(cls, loc, rot)


# Exact ColdSteelWeaponIcons.cpp Studio Lighting:
#   Key:  FRotator(-35, -35, 0), Intensity=6.0
#   Fill: FRotator(-15, 150, 0), Intensity=3.0, Color=(0.82, 0.91, 1.0), CastShadows=False
#   Sky:  T_StudioEnvironment cubemap, Intensity=1.0
key_actor = spawn(u.DirectionalLight, u.Vector(0, 0, 400), u.Rotator(0.0, -35.0, -35.0))
key_lc = key_actor.get_component_by_class(u.DirectionalLightComponent)
key_lc.set_mobility(u.ComponentMobility.MOVABLE)
key_lc.set_editor_property("intensity", 6.0)
key_lc.set_editor_property("light_color", u.Color(255, 255, 255, 255))
key_lc.set_editor_property("cast_shadows", True)

fill_actor = spawn(u.DirectionalLight, u.Vector(0, 0, 400), u.Rotator(0.0, -15.0, 150.0))
fill_lc = fill_actor.get_component_by_class(u.DirectionalLightComponent)
fill_lc.set_mobility(u.ComponentMobility.MOVABLE)
fill_lc.set_editor_property("intensity", 3.0)
fill_lc.set_editor_property("light_color", u.Color(int(0.82 * 255), int(0.91 * 255), 255, 255))
fill_lc.set_editor_property("cast_shadows", False)

sky_actor = spawn(u.SkyLight, u.Vector(0, 0, 420))
sky_sc = sky_actor.get_component_by_class(u.SkyLightComponent)
sky_sc.set_mobility(u.ComponentMobility.MOVABLE)
sky_sc.set_editor_property("intensity", 1.0)
cube = u.load_asset(STUDIO_CUBE)
if cube:
    sky_sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky_sc.set_editor_property("cubemap", cube)
    print("LOADED_STUDIO_CUBEMAP", cube.get_path_name(), flush=True)
else:
    print("WARNING_NO_STUDIO_CUBEMAP_FALLBACK", flush=True)
sky_sc.recapture_sky()

# Spawn exact factory staff assembly (Body + White Quartz with M_StaffQuartzPreviewV23 + Default Grip)
preview_mat = u.load_asset(PREVIEW_QUARTZ)
world_mat = u.load_asset(WORLD_QUARTZ)
parts = []
for mesh_name in ("SM_Staff_Body", "SM_Staff_head_crystal_false", "SM_Staff_grip_lining_false"):
    sm = u.load_asset(f"{BASE}/Meshes/{mesh_name}")
    if not sm:
        raise RuntimeError(f"Missing mesh {mesh_name}")
    a = spawn(u.StaticMeshActor, u.Vector(500.0, 0.0, 0.0), u.Rotator(0.0, 0.0, 0.0))
    c = a.static_mesh_component
    c.set_static_mesh(sm)
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_editor_property("forced_lod_model", 1)
    # Apply ColdSteelStaffPreview::ApplyMaterials (swap M_Staff_QuartzDenseV22 -> M_StaffQuartzPreviewV23)
    if preview_mat and world_mat:
        for si in range(c.get_num_materials()):
            if c.get_material(si) == world_mat:
                c.set_material(si, preview_mat)
    # Default factory CPD tint (white quartz, charge=0, crown_active=0, elem=0)
    c.set_custom_primitive_data_float(0, 0.76)
    c.set_custom_primitive_data_float(1, 0.88)
    c.set_custom_primitive_data_float(2, 1.00)
    c.set_custom_primitive_data_float(3, 0.0)
    c.set_custom_primitive_data_float(4, 0.0)
    c.set_custom_primitive_data_float(5, 0.0)
    parts.append(a)

# Compute combined world bounding box across all 3 factory pieces
min_x = min_y = min_z = 1e9
max_x = max_y = max_z = -1e9
for a in parts:
    org, ext = a.get_actor_bounds(False)
    min_x = min(min_x, org.x - ext.x)
    min_y = min(min_y, org.y - ext.y)
    min_z = min(min_z, org.z - ext.z)
    max_x = max(max_x, org.x + ext.x)
    max_y = max(max_y, org.y + ext.y)
    max_z = max(max_z, org.z + ext.z)

size_x, size_y, size_z = max_x - min_x, max_y - min_y, max_z - min_z
cen_y, cen_z = 0.5 * (min_y + max_y), 0.5 * (min_z + max_z)

# Exact ColdSteelMeleePreview::Rotation(Local, true):
# Staff Long axis is Z (160 cm -> UpVector), Thin axis faces -X (camera looks +X from Min.X - 200).
# If Size.Y < Size.X, rotate 90 deg yaw so the thin axis faces -X (exact match to MakeFromXZ(Blade, Normal)).
if size_y < size_x:
    for a in parts:
        a.set_actor_rotation(u.Rotator(0.0, 0.0, 90.0), False)
    min_x = min_y = min_z = 1e9
    max_x = max_y = max_z = -1e9
    for a in parts:
        org, ext = a.get_actor_bounds(False)
        min_x = min(min_x, org.x - ext.x)
        min_y = min(min_y, org.y - ext.y)
        min_z = min(min_z, org.z - ext.z)
        max_x = max(max_x, org.x + ext.x)
        max_y = max(max_y, org.y + ext.y)
        max_z = max(max_z, org.z + ext.z)
    size_x, size_y, size_z = max_x - min_x, max_y - min_y, max_z - min_z
    cen_y, cen_z = 0.5 * (min_y + max_y), 0.5 * (min_z + max_z)

WIDTH, HEIGHT = 256, 1024
ASPECT = float(WIDTH) / float(HEIGHT)
ORTHO_WIDTH = max(size_y, size_z * ASPECT) / 0.91
print(f"STAFF_BOUNDS size=({size_x:.2f},{size_y:.2f},{size_z:.2f}) cen=({cen_y:.2f},{cen_z:.2f}) ortho_w={ORTHO_WIDTH:.3f}", flush=True)

rt_ldr = u.RenderingLibrary.create_render_target2d(world, WIDTH, HEIGHT, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
rt_mask = u.RenderingLibrary.create_render_target2d(world, WIDTH, HEIGHT, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)

cap_actor = spawn(u.SceneCapture2D, u.Vector(min_x - 200.0, cen_y, cen_z), u.Rotator(0.0, 0.0, 0.0))
cap = cap_actor.capture_component2d
cap.set_editor_property("capture_every_frame", False)
cap.set_editor_property("capture_on_movement", False)
cap.set_editor_property("always_persist_rendering_state", True)
cap.set_editor_property("projection_type", u.CameraProjectionMode.ORTHOGRAPHIC)
cap.set_editor_property("ortho_width", float(ORTHO_WIDTH))
cap.set_editor_property("primitive_render_mode", u.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST)
cap.set_editor_property("show_only_actors", parts)

pp = cap.get_editor_property("post_process_settings")
for k, v in (
    ("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL),
    ("auto_exposure_apply_physical_camera_exposure", False),
    ("auto_exposure_bias", 0.0),
    ("bloom_intensity", 0.15),
    ("vignette_intensity", 0.0),
):
    pp.set_editor_property("override_" + k, True)
    pp.set_editor_property(k, v)
cap.set_editor_property("post_process_settings", pp)

u.AutomationLibrary.finish_loading_before_screenshot()

# 1. Tone-mapped ACES LDR color pass
cap.set_editor_property("texture_target", rt_ldr)
cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
for _ in range(4):
    cap.capture_scene()
    time.sleep(0.02)
u.RenderingLibrary.export_render_target(world, rt_ldr, str(OUT_RAW), "ue_apprentice_staff_ldr.png")

# 2. Exact geometric inverse-coverage alpha pass (SCS_SCENE_COLOR_HDR)
cap.set_editor_property("texture_target", rt_mask)
cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_SCENE_COLOR_HDR)
for _ in range(3):
    cap.capture_scene()
    time.sleep(0.02)
u.RenderingLibrary.export_render_target(world, rt_mask, str(OUT_RAW), "ue_apprentice_staff_mask.png")

print("EQUIP_BAR_ICON_CAPTURE_OK", flush=True)
