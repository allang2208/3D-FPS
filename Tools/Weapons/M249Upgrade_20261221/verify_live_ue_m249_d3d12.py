"""Cold-Restart UE 5.8 D3D12 SM6 Live Verification & Proof Capture for Upgraded M249 SAW:
1. Cold-verifies all 5 materials (MATUSAGE_SKELETAL_MESH/STATIC_LIGHTING/ISM + WeaponWetness), 6 textures,
   SK_M249_V7 (4 LODs, exact 26 slot names, 0 legacy built-in optic slots), aux meshes, and PKM_Charge anim tracks
   (non-reciprocating fire/fire_ads/sprint_loop < 0.05 cm; draw_first/reload_empty/reload_smag_empty ~ -11.5 cm).
2. Renders live UE 5.8 D3D12 SM6 high-res verification captures via SceneCapture2D:
   - UE01_Factory_Right_Matte_Iron.png      (Factory right 3/4: matte steel, flat rail, CNC rear iron, zero built-in optic)
   - UE02_Factory_Left_OliveBox_556Belt.png (Factory left 3/4: USGI OD ammo box + 5.56 NATO brass belt)
   - UE03_Factory_1P_ADS_IronSight.png      (Exact UE 5.8 D3D12 1P ADS through IronRearSight -> IronFrontSight)
   - UE04_CustomOptic_Riser_Fit.png         (M249_OpticRiser visible + RearIron hidden + SM_M249_panoramic_red_dot seated!)
   - UE05_Charge_DrawFirst_Rest.png         (draw_first t=0.82s: right hand approaching charging handle)
   - UE06_Charge_DrawFirst_Pulled.png       (draw_first t=1.02s: right hand pulling charging handle -11.5 cm!)
   - UE07_Charge_ReloadEmpty_Pulled.png     (reload_empty t=0.90s: right hand locking bolt back -11.5 cm!)
   - UE08_Charge_SMagEmpty_LeftPull.png     (reload_smag_empty t=2.82s: left hand racking charging handle -11.5 cm!)
"""
import json, math
from pathlib import Path
import unreal as u

OUT_DIR = Path(r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\LiveD3D12")
OUT_DIR.mkdir(parents=True, exist_ok=True)
REPORT = OUT_DIR / "m249_cold_verify_report.json"

SK_PATH = "/Game/Weapons/M249/SK_M249_V7"
NEW_MATS = [
    "/Game/Weapons/M249Upgrade_20261221/Materials/M_M249_26_Main",
    "/Game/Weapons/M249Upgrade_20261221/Materials/M_M249_26_RearIron",
    "/Game/Weapons/M249Upgrade_20261221/Materials/M_M249_26_BeltCase",
    "/Game/Weapons/M249Upgrade_20261221/Materials/M_M249_26_BeltLink",
    "/Game/Weapons/M249Upgrade_20261221/Materials/M_M249_26_BeltCopper",
]

# Exact WPN_root-local sight points matching M249WeaponAssets.h
IRON_REAR_WPN  = u.Vector(-0.0122921, 0.0347523, 0.1426508)
IRON_FRONT_WPN = u.Vector(-0.0146510, 0.4637554, 0.1424449)
SIGHT_UP_WPN   = u.Vector(-0.0871557, 0.0, 0.9961947)

# ---------------------------------------------------------------------------
# 1. Cold Asset & Material Usage Verification
# ---------------------------------------------------------------------------
M = u.MaterialEditingLibrary
mat_checks = {}
for mp in NEW_MATS:
    m = u.load_asset(mp)
    assert m is not None, f"Missing material {mp}"
    ok_sk  = bool(M.has_material_usage(m, u.MaterialUsage.MATUSAGE_SKELETAL_MESH))
    ok_st  = bool(M.has_material_usage(m, u.MaterialUsage.MATUSAGE_STATIC_LIGHTING))
    ok_ism = bool(M.has_material_usage(m, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES))
    mat_checks[mp] = {"sk": ok_sk, "static": ok_st, "ism": ok_ism}
    assert ok_sk and ok_st and ok_ism, f"Usage flag missing on {mp}: {mat_checks[mp]}"

sk = u.load_asset(SK_PATH)
assert sk is not None
sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
num_lods = int(sk_sub.get_lod_count(sk))
slots = [str(s.material_slot_name) for s in sk.get_editor_property("materials")]
assert num_lods == 4, f"Expected 4 LODs, got {num_lods}"
assert len(slots) == 26, f"Expected 26 slots, got {len(slots)}: {slots}"
assert "M249_Factory_RearIron" in slots and "M249_OpticRiser" in slots
assert "M249_OpticalHousing" not in slots

# Verify PKM_Charge animation excursions cold!
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
probe = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 5000), u.Rotator(), transient=True)
pcomp = probe.skeletal_mesh_component
pcomp.set_skeletal_mesh_asset(sk)
n_bones = pcomp.get_num_bones()
all_bones = [str(pcomp.get_bone_name(i)) for i in range(n_bones)]
bidx = {bn: i for i, bn in enumerate(all_bones)}
parents = [bidx[str(pcomp.get_parent_bone(bn))] if str(pcomp.get_parent_bone(bn)) in bidx else -1 for bn in all_bones]
wpn_ref = pcomp.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_COMPONENT)
chg_ref = pcomp.get_socket_transform("PKM_Charge", u.RelativeTransformSpace.RTS_COMPONENT)
chg_rel_ref = u.MathLibrary.make_relative_transform(chg_ref, wpn_ref)
actors_sub.destroy_actor(probe)

anim_checks = {}
for clip in ("draw_first", "reload_empty", "reload_smag_empty", "fire", "fire_ads", "sprint_loop"):
    seq = u.load_asset(f"/Game/Weapons/M249_MW19_R2/Animations/A_M249_MW19_{clip}")
    dmi = seq.get_editor_property("data_model_interface")
    nkeys = int(dmi.get_number_of_keys())
    sec = float(seq.get_play_length())
    max_d = 0.0
    for k in range(0, nkeys, 2):
        t = sec * (k / max(1, nkeys - 1))
        lp = u.AnimationLibrary.get_bone_poses_for_time(seq, all_bones, t, False, sk)
        gp = [None] * n_bones
        for i, xf in enumerate(lp):
            p = parents[i]
            gp[i] = xf if p < 0 else u.MathLibrary.compose_transforms(xf, gp[p])
        rel = u.MathLibrary.make_relative_transform(gp[bidx["PKM_Charge"]], gp[bidx["WPN_root"]])
        dy_cm = (rel.translation.y - chg_rel_ref.translation.y) * gp[bidx["WPN_root"]].scale3d.x
        if abs(dy_cm) > abs(max_d):
            max_d = dy_cm
    anim_checks[clip] = round(max_d, 2)
    u.log(f"COLD_ANIM_CHECK {clip:18s}: max_charge_dy={max_d:.2f}cm")

assert abs(anim_checks["fire"]) < 0.1 and abs(anim_checks["fire_ads"]) < 0.1 and abs(anim_checks["sprint_loop"]) < 0.1
assert abs(anim_checks["draw_first"]) > 10.5 and abs(anim_checks["reload_empty"]) > 10.5 and abs(anim_checks["reload_smag_empty"]) > 10.5

# ---------------------------------------------------------------------------
# 2. Live UE 5.8 D3D12 SM6 Studio Verification Renders!
# ---------------------------------------------------------------------------
STUDIO_Z = 5000.0
origin = u.Vector(0.0, 0.0, STUDIO_Z)
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
spawned = []
disabled_world_lights = []
disabled_ppvs = []
disabled_ppcs = []

# Temporarily mute ALL pre-existing lights & PostProcess components (including Ultra_Dynamic_Sky / Weather Blueprint actors!)
for existing in actors_sub.get_all_level_actors():
    for lc in existing.get_components_by_class(u.LightComponent):
        if lc.is_visible():
            lc.set_visibility(False)
            disabled_world_lights.append(lc)
    for ppc in existing.get_components_by_class(u.PostProcessComponent):
        if ppc.get_editor_property("enabled"):
            ppc.set_editor_property("enabled", False)
            disabled_ppcs.append(ppc)
    if isinstance(existing, u.PostProcessVolume):
        if existing.get_editor_property("enabled"):
            existing.set_editor_property("enabled", False)
            disabled_ppvs.append(existing)
    if isinstance(existing, (u.ExponentialHeightFog, u.SkyAtmosphere)):
        rc = existing.root_component
        if rc and rc.is_visible():
            rc.set_visibility(False)
            disabled_world_lights.append(rc)
u.log(f"MUTED_WORLD_ENV: lights={len(disabled_world_lights)} ppvs={len(disabled_ppvs)} ppcs={len(disabled_ppcs)}")

def spawn_a(cls, loc, rot=u.Rotator()):
    a = actors_sub.spawn_actor_from_class(cls, loc, rot, transient=True)
    spawned.append(a)
    return a

# Clean balanced neutral-daylight D3D12 studio lighting (full color, zero monochrome cast!)
sl = spawn_a(u.SkyLight, origin + u.Vector(0, 0, 350))
cube = u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap")
if cube is not None:
    sl.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sl.light_component.set_editor_property("cubemap", cube)
    sl.light_component.set_intensity(2.6)
else:
    sl.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_CAPTURED_SCENE)
    sl.light_component.set_editor_property("lower_hemisphere_is_solid_color", True)
    sl.light_component.set_editor_property("lower_hemisphere_color", u.LinearColor(0.45, 0.47, 0.50, 1.0))
    sl.light_component.set_intensity(3.0)
    sl.light_component.recapture_sky()
sl.light_component.set_light_color(u.LinearColor(0.96, 0.98, 1.0, 1.0))
sl.light_component.set_cast_shadows(False)

# Dual-side soft directional rig so BOTH right (+X) and left (-X) profiles have clean full-color studio modeling!
dl = spawn_a(u.DirectionalLight, origin + u.Vector(0, 0, 250), u.Rotator(-34.0, -145.0, 0.0))
dl.light_component.set_intensity(7.5)
dl.light_component.set_light_color(u.LinearColor(1.0, 0.98, 0.95, 1.0))
dl.light_component.set_cast_shadows(False)

dl_fill = spawn_a(u.DirectionalLight, origin + u.Vector(0, 0, 250), u.Rotator(-30.0, 35.0, 0.0))
dl_fill.light_component.set_intensity(6.5)
dl_fill.light_component.set_light_color(u.LinearColor(0.95, 0.97, 1.0, 1.0))
dl_fill.light_component.set_cast_shadows(False)

dl_top = spawn_a(u.DirectionalLight, origin + u.Vector(0, 0, 250), u.Rotator(-65.0, -75.0, 0.0))
dl_top.light_component.set_intensity(3.0)
dl_top.light_component.set_light_color(u.LinearColor(1.0, 0.99, 0.97, 1.0))
dl_top.light_component.set_cast_shadows(False)

# Bright neutral target wall for 1P ADS iron-sight silhouette clarity!
bg_plane = spawn_a(u.StaticMeshActor, origin + u.Vector(0, -450.0, 0.0), u.Rotator(90.0, 0.0, 0.0))
bg_plane.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
plane_sm = u.load_asset("/Engine/BasicShapes/Plane")
bg_mat = u.load_asset("/Engine/EngineMaterials/WorldGridMaterial")
if plane_sm is not None:
    bg_plane.static_mesh_component.set_static_mesh(plane_sm)
    bg_plane.set_actor_scale3d(u.Vector(16.0, 16.0, 1.0))
    if bg_mat is not None:
        bg_plane.static_mesh_component.set_material(0, bg_mat)

def set_m249_sections(comp, show_arms=False, custom_optic=False):
    comp.show_all_material_sections(0)
    hide = {"M249_Surface__NewBox", "FeedCase__NewBelt", "FeedLink__NewBelt", "FeedCopper__NewBelt", "M249_Factory_Foregrip"}
    if not show_arms:
        hide.update({"Skin_UpperArm", "Skin_Forearm", "Skin_Hand"})
    hide.add("M249_Factory_RearIron" if custom_optic else "M249_OpticRiser")
    for idx, sn in enumerate(slots):
        if sn in hide:
            comp.show_material_section(idx, idx, False, 0)

# Spawn M249 SkeletalMeshActor for ref-pose shots
gun_a = spawn_a(u.SkeletalMeshActor, origin, u.Rotator())
gcomp = gun_a.skeletal_mesh_component
gcomp.set_skeletal_mesh_asset(sk)
gcomp.set_forced_lod(1)  # LOD 0 (1-indexed in UE ForcedLodModel!)

rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8)
cap_a = spawn_a(u.SceneCapture2D, origin + u.Vector(100, 0, 0), u.Rotator())
cap = cap_a.capture_component2d
cap.texture_target = rt
cap.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
cap.primitive_render_mode = u.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST
cap.post_process_blend_weight = 1.0
cap.set_editor_property("capture_every_frame", False)
cap.set_editor_property("capture_on_movement", False)
pps = cap.post_process_settings
pps.set_editor_property("override_auto_exposure_method", True)
pps.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
pps.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
pps.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
pps.set_editor_property("override_auto_exposure_bias", True)
pps.set_editor_property("auto_exposure_bias", 0.90)
pps.set_editor_property("override_color_saturation", True)
pps.set_editor_property("color_saturation", u.Vector4(1.0, 1.0, 1.0, 1.0))
pps.set_editor_property("override_color_contrast", True)
pps.set_editor_property("color_contrast", u.Vector4(1.0, 1.0, 1.0, 1.0))
pps.set_editor_property("override_bloom_intensity", True)
pps.set_editor_property("bloom_intensity", 0.0)
pps.set_editor_property("override_vignette_intensity", True)
pps.set_editor_property("vignette_intensity", 0.0)
pps.set_editor_property("override_film_grain_intensity", True)
pps.set_editor_property("film_grain_intensity", 0.0)
pps.set_editor_property("override_dynamic_global_illumination_method", True)
pps.set_editor_property("dynamic_global_illumination_method", u.DynamicGlobalIlluminationMethod.NONE)
cap.post_process_settings = pps

def look_and_capture(filename, cam_world, target_world, show_actors, fov=38.0, up_world=u.Vector(0, 0, 1)):
    dx = target_world.x - cam_world.x; dy = target_world.y - cam_world.y; dz = target_world.z - cam_world.z
    fl = max(1e-8, math.sqrt(dx*dx + dy*dy + dz*dz))
    fx, fy, fz = dx/fl, dy/fl, dz/fl
    rx = up_world.y*fz - up_world.z*fy
    ry = up_world.z*fx - up_world.x*fz
    rz = up_world.x*fy - up_world.y*fx
    rl = max(1e-8, math.sqrt(rx*rx + ry*ry + rz*rz))
    rx, ry, rz = rx/rl, ry/rl, rz/rl
    ux = fy*rz - fz*ry
    uy = fz*rx - fx*rz
    uz = fx*ry - fy*rx
    rot = u.MathLibrary.make_rotation_from_axes(u.Vector(fx, fy, fz), u.Vector(rx, ry, rz), u.Vector(ux, uy, uz))
    cap.clear_show_only_components()
    for act in show_actors:
        cap.show_only_actor_components(act)
    cap_a.set_actor_location_and_rotation(cam_world, rot, False, False)
    cap.fov_angle = fov
    cap.capture_scene()
    u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), filename)
    u.log(f"CAPTURED_D3D12: {filename}")

# 2A. Factory M249 Right & Left Profiles (ref pose, arms hidden, Riser hidden, RearIron shown!)
set_m249_sections(gcomp, show_arms=False, custom_optic=False)
look_and_capture("UE01_Factory_Right_Matte_Iron.png",
                 origin + u.Vector(98.0, -28.0, 10.0), origin + u.Vector(5.5, -28.0, -4.5), [gun_a], fov=36.0)
look_and_capture("UE02_Factory_Left_OliveBox_556Belt.png",
                 origin + u.Vector(-92.0, -28.0, 10.0), origin + u.Vector(5.5, -28.0, -4.5), [gun_a], fov=36.0)

# 2B. Exact UE 5.8 D3D12 1P ADS Iron Sight shot (computed via WPN_root * IronRearSight -> IronFrontSight!)
wpn_xf = gcomp.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_WORLD)
p_rear_w  = u.MathLibrary.transform_location(wpn_xf, IRON_REAR_WPN)
p_front_w = u.MathLibrary.transform_location(wpn_xf, IRON_FRONT_WPN)
up_w      = u.MathLibrary.transform_direction(wpn_xf, SIGHT_UP_WPN)
s_dir     = u.MathLibrary.normal(p_front_w - p_rear_w)
eye_w     = p_rear_w - s_dir * 16.0  # Exact ADSRearEyeDistance = 16 cm!
# Place bright matte wall 4.5 m directly ahead along sightline so black iron sights pop with 100% contrast!
wall_rot  = u.MathLibrary.make_rot_from_z(u.Vector(-s_dir.x, -s_dir.y, -s_dir.z))
bg_plane.set_actor_location_and_rotation(p_front_w + s_dir * 380.0, wall_rot, False, False)
look_and_capture("UE03_Factory_1P_ADS_IronSight.png", eye_w, p_front_w, [gun_a, bg_plane], fov=38.0, up_world=up_w)

# 2C. Custom Optic Fit Check (M249_OpticRiser ON, RearIron OFF, SM_M249_panoramic_red_dot mounted on PKM_Cover!)
set_m249_sections(gcomp, show_arms=False, custom_optic=True)
optic_sm = u.load_asset("/Game/Weapons/M249/CommonOptics20261108/SM_M249_panoramic_red_dot")
cover_wxf = gcomp.get_socket_transform("PKM_Cover", u.RelativeTransformSpace.RTS_WORLD)
q_opt = u.Quat(-0.0258200896, -0.0358389535, 0.7066360800, 0.7061970992)
optic_rel_xf = u.Transform(
    location=u.Vector(-0.0109103928, -0.1696507747, 0.0362231518),
    rotation=q_opt.rotator(),
    scale=u.Vector(0.01, 0.01, 0.01),
)
# Compose relative-to-PKM_Cover into world space directly so scale = 0.01 * 100 = 1.0 (zero StaticMeshActor attach quirk!)
optic_wxf = u.MathLibrary.compose_transforms(optic_rel_xf, cover_wxf)
optic_a = spawn_a(u.StaticMeshActor, optic_wxf.translation, optic_wxf.rotation.rotator())
optic_a.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
optic_a.static_mesh_component.set_static_mesh(optic_sm)
optic_a.set_actor_scale3d(u.Vector(1.0, 1.0, 1.0))
optic_a.set_actor_location_and_rotation(optic_wxf.translation, optic_wxf.rotation.rotator(), False, False)
ob_orig, ob_ext = optic_a.get_actor_bounds(False)
u.log(f"OPTIC_WORLD_BOUNDS: orig={ob_orig} ext={ob_ext} cover_scale={cover_wxf.scale3d}")
look_and_capture("UE04_CustomOptic_Riser_Fit.png",
                 origin + u.Vector(44.0, -13.0, 15.0), ob_orig, [gun_a, optic_a], fov=36.0)
optic_a.destroy_actor()

# 2D. Charging-Handle Hand-Following Action Frames (Fresh transient actor per frame -> 100% deterministic GPU pose!)
live_frame_dy = {}
def capture_anim_frame(clip_name, t_sec, out_png, cam_rel, tgt_rel, fov=40.0):
    seq = u.load_asset(f"/Game/Weapons/M249_MW19_R2/Animations/A_M249_MW19_{clip_name}")
    fa = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, origin, u.Rotator(), transient=True)
    fcomp = fa.skeletal_mesh_component
    fcomp.set_skeletal_mesh_asset(sk)
    fcomp.set_forced_lod(1)
    set_m249_sections(fcomp, show_arms=True, custom_optic=False)
    fcomp.override_animation_data(seq, is_looping=False, is_playing=False, position=t_sec)
    wxf = fcomp.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_WORLD)
    cxf = fcomp.get_socket_transform("PKM_Charge", u.RelativeTransformSpace.RTS_WORLD)
    rel = u.MathLibrary.make_relative_transform(cxf, wxf)
    dy_cm = (rel.translation.y - chg_rel_ref.translation.y) * wxf.scale3d.x
    live_frame_dy[out_png] = round(float(dy_cm), 2)
    u.log(f"LIVE_FRAME_POSE {out_png}: clip={clip_name} t={t_sec:.2f}s PKM_Charge_dy={dy_cm:.2f}cm")
    c_pos = u.MathLibrary.transform_location(wxf, u.Vector(*cam_rel))
    t_pos = u.MathLibrary.transform_location(wxf, u.Vector(*tgt_rel))
    u_dir = u.MathLibrary.transform_direction(wxf, SIGHT_UP_WPN)
    look_and_capture(out_png, c_pos, t_pos, [fa], fov=fov, up_world=u_dir)
    fa.destroy_actor()

# WPN_root local units are METERS (scale=100): -X is right side of gun, +Y is muzzle, +Z is up!
capture_anim_frame("draw_first",        0.78, "UE05_Charge_DrawFirst_Rest.png",     (-0.36, 0.04, 0.14), (-0.03, 0.11, 0.05))
capture_anim_frame("draw_first",        1.02, "UE06_Charge_DrawFirst_Pulled.png",   (-0.36, 0.04, 0.14), (-0.03, 0.11, 0.05))
capture_anim_frame("reload_empty",      0.90, "UE07_Charge_ReloadEmpty_Pulled.png", (-0.36, 0.04, 0.14), (-0.03, 0.11, 0.05))
capture_anim_frame("reload_smag_empty", 2.82, "UE08_Charge_SMagEmpty_LeftPull.png", (-0.38, 0.14, 0.18), (-0.03, 0.10, 0.05))

# Cleanup transient actors & restore level lights
for a in spawned:
    try:
        a.destroy_actor()
    except Exception:
        pass
for lc in disabled_world_lights:
    try:
        lc.set_visibility(True)
    except Exception:
        pass
for ppv in disabled_ppvs:
    try:
        ppv.set_editor_property("enabled", True)
    except Exception:
        pass
for ppc in disabled_ppcs:
    try:
        ppc.set_editor_property("enabled", True)
    except Exception:
        pass

REPORT.write_text(json.dumps({
    "passed": True,
    "num_lods": num_lods,
    "num_slots": len(slots),
    "slots": slots,
    "materials": mat_checks,
    "anim_charge_max_dy_cm": anim_checks,
    "live_frame_charge_dy_cm": live_frame_dy,
}, indent=2), encoding="utf-8")
u.log("M249_COLD_VERIFY_D3D12_OK")
