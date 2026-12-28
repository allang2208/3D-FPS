"""Step 11d (M1911SplitBolt_20261227 — Read-Only UE 5.8 D3D12 SM6 6-Shot QA Capture for 90-deg .45 ACP Rounds):
Must run under UnrealEditor.exe -ExecutePythonScript=... -RenderOffScreen -d3d12 via V3.3 Review queue.
Captures fresh 1280x800 True-ACES D3D12 screenshots of the already-imported 90-deg perpendicular .45 ACP rounds
across Split-Bolt 7/7, 4/7 live counter, full left, Polymer 7-rd, Polymer 10-rd, and SB2+Polymer 10-rd.
"""
import json
from pathlib import Path
import unreal as u

PROD_UPG = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\MagRoundsUpgrade_20261228")
SHOT_DIR = PROD_UPG / "D3D12_Raw"
SHOT_DIR.mkdir(parents=True, exist_ok=True)

PKG_POLY  = "/Game/Weapons/M1911/PolymerMag_20261227"
PKG_PTEX  = f"{PKG_POLY}/Textures"
PKG_PMESH = f"{PKG_POLY}/Meshes"
PKG_SB2   = "/Game/Weapons/M1911/SplitBolt_20261227"

ACT_SUB = u.get_editor_subsystem(u.EditorActorSubsystem)
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
for cmd in ("r.TextureStreaming 0", "r.Streaming.FullyLoadUsedTextures 1", "r.ForceLOD 0", "r.Streaming.Boost 10"):
    u.SystemLibrary.execute_console_command(world, cmd)

for tp in (
    f"{PKG_PTEX}/T_M1911_PolyCounter_BC", f"{PKG_PTEX}/T_M1911_PolyCounter_ORM", f"{PKG_PTEX}/T_M1911_PolyCounter_N",
    f"{PKG_PTEX}/T_M1911_PolyShell_BC", f"{PKG_PTEX}/T_M1911_PolyShell_ORM", f"{PKG_PTEX}/T_M1911_PolyShell_N",
    f"{PKG_SB2}/Textures/T_SB2_MainBody_BC_4K", f"{PKG_SB2}/Textures/T_SB2_GripPanels_BC_2K",
):
    tx = u.load_asset(tp)
    if isinstance(tx, u.Texture2D) and hasattr(tx, "set_force_mip_levels_to_be_resident"):
        tx.set_force_mip_levels_to_be_resident(180.0)

origin = u.Vector(0.0, 0.0, 58000.0)
studio_actors = []
def spawn_a(cls, loc, rot=None):
    a = ACT_SUB.spawn_actor_from_class(cls, loc, rot or u.Rotator(), transient=True)
    studio_actors.append(a); return a

cube = u.load_asset("/Engine/MapTemplates/Sky/SunsetAmbientCubemap")
for rot, power, col in [
    (u.Rotator(-28, -35, 0), 4.6, u.LinearColor(1.00, 0.98, 0.95, 1.0)),
    (u.Rotator(-20, 145, 0), 3.6, u.LinearColor(0.88, 0.95, 1.00, 1.0)),
    (u.Rotator(-60,  55, 0), 2.4, u.LinearColor(0.96, 0.98, 1.00, 1.0)),
]:
    dl = spawn_a(u.DirectionalLight, origin + u.Vector(0, 0, 300), rot)
    dl.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    dl.light_component.set_intensity(power); dl.light_component.set_light_color(col); dl.light_component.set_cast_shadows(False)

pt_lights = []
for pt_off, pt_int in [((-50, 18, 30), 340.0), ((50, 18, 30), 340.0), ((-42, -26, -6), 240.0), ((42, -26, -6), 240.0), ((0, 6, 56), 260.0)]:
    pl = spawn_a(u.PointLight, origin + u.Vector(*pt_off))
    pl.point_light_component.set_mobility(u.ComponentMobility.MOVABLE)
    pl.point_light_component.set_intensity_units(u.LightUnits.LUMENS)
    pl.point_light_component.set_intensity(pt_int); pl.point_light_component.set_attenuation_radius(450.0)
    pl.point_light_component.set_light_color(u.LinearColor(0.96, 0.98, 1.00, 1.0)); pl.point_light_component.set_cast_shadows(False)
    pt_lights.append((pl, pt_off))

RT_W, RT_H = 1280, 800
rt = u.RenderingLibrary.create_render_target2d(world, RT_W, RT_H, u.TextureRenderTargetFormat.RTF_RGBA8, u.LinearColor(0.08, 0.10, 0.13, 1.0))
cap_a = spawn_a(u.SceneCapture2D, origin + u.Vector(60, 0, 0))
cap = cap_a.capture_component2d
cap.texture_target = rt; cap.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
cap.primitive_render_mode = u.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST
cap.post_process_blend_weight = 1.0
cap.set_editor_property("capture_every_frame", False); cap.set_editor_property("capture_on_movement", False)
cap.set_editor_property("override_custom_near_clipping_plane", True); cap.set_editor_property("custom_near_clipping_plane", 0.5)
pps = cap.post_process_settings
pps.set_editor_property("override_auto_exposure_method", True); pps.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
pps.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True); pps.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
pps.set_editor_property("override_auto_exposure_bias", True); pps.set_editor_property("auto_exposure_bias", 0.95)
if cube:
    for k, v in [("ambient_cubemap", cube), ("override_ambient_cubemap_intensity", True), ("ambient_cubemap_intensity", 1.05)]:
        try: pps.set_editor_property(k, v)
        except Exception: pass
pps.set_editor_property("override_bloom_intensity", True); pps.set_editor_property("bloom_intensity", 0.12)
pps.set_editor_property("override_vignette_intensity", True); pps.set_editor_property("vignette_intensity", 0.0)
pps.set_editor_property("override_motion_blur_amount", True); pps.set_editor_property("motion_blur_amount", 0.0)
pps.set_editor_property("override_dynamic_global_illumination_method", True); pps.set_editor_property("dynamic_global_illumination_method", u.DynamicGlobalIlluminationMethod.NONE)
cap.post_process_settings = pps

bg_actor = spawn_a(u.StaticMeshActor, origin)
bg_comp = bg_actor.static_mesh_component
bg_comp.set_mobility(u.ComponentMobility.MOVABLE); bg_comp.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube"))
bg_comp.set_world_scale3d(u.Vector(0.1, 40.0, 40.0)); bg_comp.set_cast_shadow(False)
mi_bg = bg_comp.create_dynamic_material_instance(0, u.load_asset("/Engine/BasicShapes/BasicShapeMaterial"))
if mi_bg: mi_bg.set_vector_parameter_value("Color", u.LinearColor(0.075, 0.092, 0.120, 1.0))


def gun_frame_rel(sk_asset):
    tmp = ACT_SUB.spawn_actor_from_class(u.SkeletalMeshActor, origin, u.Rotator(), transient=True)
    c = tmp.skeletal_mesh_component; c.set_skeletal_mesh_asset(sk_asset)
    bind_root = c.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_COMPONENT)
    rel = u.MathLibrary.make_relative_transform(u.Transform(), bind_root)
    ACT_SUB.destroy_actor(tmp)
    return rel


def shoot_scene(fname, sk_asset, sm_mag, rounds, cam_off, tgt_off, fov=28.0, warmup=20, hide_gun_mag=False, gun_visible=True):
    out_p = SHOT_DIR / fname
    if out_p.exists():
        out_p.unlink()
    rel_f = gun_frame_rel(sk_asset)
    pa = ACT_SUB.spawn_actor_from_class(u.SkeletalMeshActor, origin, u.Rotator(), transient=True)
    pc = pa.skeletal_mesh_component
    pc.set_mobility(u.ComponentMobility.MOVABLE); pc.set_skeletal_mesh_asset(sk_asset); pc.set_forced_lod(1); pc.set_bounds_scale(5.0)
    pc.set_custom_primitive_data_float(15, float(rounds) / 64.0)
    for i, m in enumerate(sk_asset.materials):
        sn = str(m.material_slot_name)
        mat_name = m.material_interface.get_name() if m.material_interface else ""
        hide = (
            sn == "M_N9_ReserveMagazine"
            or i < 3 or "BareSkin" in mat_name or "Mannequin" in mat_name or "Arm" in sn
            or (hide_gun_mag and sn in ("M_N9_Magazine", "M_N9_MagCounter"))
        )
        if hide:
            pc.show_material_section(i, i, False, 0)

    bone_w = pc.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_WORLD)
    gun_w = u.MathLibrary.compose_transforms(rel_f, bone_w)

    ma = None
    if sm_mag is not None:
        ma = ACT_SUB.spawn_actor_from_class(u.StaticMeshActor, origin, u.Rotator(), transient=True)
        mc = ma.static_mesh_component
        mc.set_mobility(u.ComponentMobility.MOVABLE); mc.set_static_mesh(sm_mag)
        mc.set_editor_property("forced_lod_model", 1); mc.set_cast_shadow(False)
        mc.set_custom_primitive_data_float(15, float(rounds) / 64.0)
        ma.set_actor_transform(gun_w, False, True)

    tgt_w = u.MathLibrary.transform_location(gun_w, u.Vector(*tgt_off))
    eye_w = u.MathLibrary.transform_location(gun_w, u.Vector(*cam_off))
    up_w  = u.MathLibrary.transform_direction(gun_w, u.Vector(0.0, 0.0, 1.0)).normal()
    cam_rot = u.MathLibrary.make_rot_from_xz((tgt_w - eye_w).normal(), up_w)
    for pl, pt_off in pt_lights:
        pl.set_actor_location(u.MathLibrary.transform_location(gun_w, u.Vector(*pt_off)), False, False)

    view_dir = (tgt_w - eye_w).normal()
    bg_pos = tgt_w + view_dir * 120.0
    bg_actor.set_actor_location_and_rotation(bg_pos, u.MathLibrary.find_look_at_rotation(bg_pos, eye_w), False, False)

    cap.clear_show_only_components()
    cap.show_only_component(bg_comp)
    if gun_visible:
        cap.show_only_actor_components(pa)
    if ma is not None:
        cap.show_only_actor_components(ma)
    cap.set_editor_property("fov_angle", float(fov))
    cap_a.set_actor_location_and_rotation(eye_w, cam_rot, False, False)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(int(warmup)):
        cap.capture_scene()
        u.RenderingLibrary.read_render_target_raw_pixel(world, rt, RT_W // 2, RT_H // 2, False)
    u.RenderingLibrary.export_render_target(world, rt, str(SHOT_DIR), fname)
    assert out_p.is_file() and out_p.stat().st_size > 20000, f"D3D12 export failed: {out_p}"
    u.log(f"QA_45ACP_CAPTURED_FRESH {fname} ({out_p.stat().st_size} B)")
    ACT_SUB.destroy_actor(pa)
    if ma is not None:
        ACT_SUB.destroy_actor(ma)
    return str(out_p)


sk_sb2 = u.load_asset(f"{PKG_SB2}/SK_N9_SplitBolt_Manny")
sk_fac = u.load_asset("/Game/Weapons/PistolFamily/R3/M1911/Single/SK_N9_Manny")
sm_p7  = u.load_asset(f"{PKG_PMESH}/SM_M1911_Polymer_Standard")
sm_p10 = u.load_asset(f"{PKG_PMESH}/SM_M1911_Polymer_Long")

shots = {
    "01_sb2_grip_macro_7rd": shoot_scene("01_sb2_grip_macro_7rd.png", sk_sb2, None, 7, (-21.0, -2.8, -3.8), (0.0, -2.8, -4.4), fov=28.0, warmup=80),
    "02_sb2_grip_macro_4rd": shoot_scene("02_sb2_grip_macro_4rd.png", sk_sb2, None, 4, (-21.0, -2.8, -3.8), (0.0, -2.8, -4.4), fov=28.0, warmup=18),
    "03_sb2_full_left":      shoot_scene("03_sb2_full_left.png",      sk_sb2, None, 7, (-50.0,  6.5, -1.5), (0.0,  6.5, -2.2), fov=34.0, warmup=18),
    "04_poly_std_7rd":       shoot_scene("04_poly_std_7rd.png",       sk_fac, sm_p7,  7, (-26.0, -3.4, -4.5), (0.0, -3.4, -4.5), fov=32.0, warmup=18, hide_gun_mag=True, gun_visible=False),
    "05_poly_long_10rd":     shoot_scene("05_poly_long_10rd.png",     sk_fac, sm_p10, 10, (-34.0, -3.8, -5.6), (0.0, -3.8, -5.6), fov=32.0, warmup=18, hide_gun_mag=True, gun_visible=False),
    "06_poly_long_on_sb2":   shoot_scene("06_poly_long_on_sb2.png",   sk_sb2, sm_p10, 10, (-52.0,  5.5, -2.6), (0.0,  5.5, -3.2), fov=34.0, warmup=18, hide_gun_mag=True, gun_visible=True),
}

for a in list(studio_actors):
    ACT_SUB.destroy_actor(a)

rec_p = PROD_UPG / "ue5_45acp_upgrade_receipt.json"
rec = json.loads(rec_p.read_text(encoding="utf-8"))
rec["shots"] = shots
rec_p.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
u.log("STEP11D_D3D12_FRESH_CAPTURE_OK")
u.SystemLibrary.execute_console_command(world, "QUIT_EDITOR")
