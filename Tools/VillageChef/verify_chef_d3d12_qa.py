"""Verify the imported /Game/Characters/VillageChefNPC20261207/SK_VillageChef_R1 asset
(LOD count, never_stream=False on all textures, receipt JSON) and capture 6 real UE 5.8 D3D12
verification views in the live A_Smith_StandingBreath pose!"""
import json
from pathlib import Path
import time

import unreal as u

DEST = "/Game/Characters/VillageChefNPC20261207"
SK_PATH = DEST + "/SK_VillageChef_R1"
BREATH_ANIM = "/Game/Characters/VillageBlacksmithNPC20261118/Animations/A_Smith_StandingBreath"
ENV_CUBE = "/Game/UI/GunsmithWorkbench/T_StudioEnvironment"
RECEIPT_DIR = Path("F:/FPSGAMEData/ArtProduction/VillageChefNPC20261207")
QA_DIR = Path("F:/FPSGAMEData/ArtReviews/VillageChefNPC20261207/d3d12_frames")


def main():
    RECEIPT_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)

    E = u.EditorAssetLibrary
    mesh = E.load_asset(SK_PATH)
    if not mesh:
        raise RuntimeError(f"Missing saved skeletal mesh: {SK_PATH}")

    sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    lod_count = int(sk_sub.get_lod_count(mesh))

    # Audit ALL imported textures under DEST/Textures for never_stream=False!
    tex_assets = E.list_assets(DEST + "/Textures", recursive=False)
    pinned = []
    for tp in tex_assets:
        tobj = E.load_asset(tp)
        if tobj and tobj.get_editor_property("never_stream"):
            pinned.append(tobj.get_name())
    if pinned:
        raise RuntimeError(f"VRAM pinning gate failed (never_stream=True): {pinned}")

    all_assets = sorted(E.list_assets(DEST, recursive=True))
    receipt = {
        "mesh": mesh.get_path_name(),
        "skeleton": mesh.skeleton.get_path_name(),
        "lod_count": lod_count,
        "textures_audited_never_stream_false": len(tex_assets),
        "total_packages": len(all_assets),
        "packages": all_assets,
    }
    (RECEIPT_DIR / "import_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"CHEF_UE_RECEIPT_OK: lods={lod_count}, textures={len(tex_assets)}, packages={len(all_assets)}")

    # Real UE 5.8 D3D12 SceneCapture2D verification render on live A_Smith_StandingBreath pose
    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    for act in list(actor_sub.get_all_level_actors()):
        try:
            actor_sub.destroy_actor(act)
        except Exception:
            pass

    def spawn_dir_light(pitch, yaw, intensity, rgb, cast_shadows=False, source_angle=12.0):
        a = actor_sub.spawn_actor_from_class(
            u.DirectionalLight,
            u.Vector(0.0, 0.0, 350.0),
            u.Rotator(roll=0.0, pitch=float(pitch), yaw=float(yaw)),
        )
        lc = a.get_component_by_class(u.DirectionalLightComponent)
        lc.set_mobility(u.ComponentMobility.MOVABLE)
        lc.set_editor_property("intensity", float(intensity))
        lc.set_editor_property("light_color", u.Color(int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255), 255))
        lc.set_editor_property("cast_shadows", bool(cast_shadows))
        lc.set_editor_property("light_source_angle", float(source_angle))

    spawn_dir_light(-22.0, -125.0, 2.8, (1.00, 0.96, 0.90), True, 12.0)
    spawn_dir_light(-10.0, -45.0,  1.5, (0.88, 0.94, 1.00), False, 20.0)
    spawn_dir_light(-18.0,  55.0,  1.9, (0.94, 0.96, 1.00), False, 14.0)
    spawn_dir_light(-14.0, 145.0,  1.5, (0.98, 0.96, 0.92), False, 20.0)

    sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 300), u.Rotator(0, 0, 0))
    sc = sky.get_component_by_class(u.SkyLightComponent)
    sc.set_mobility(u.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", 1.35)
    env_cube = u.load_asset(ENV_CUBE)
    if env_cube:
        sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        sc.set_editor_property("cubemap", env_cube)
    sc.recapture_sky()

    cube_mesh = u.load_asset("/Engine/BasicShapes/Cube")
    base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
    for loc, scl in (
        (u.Vector(0.0, 0.0, -2.0),     u.Vector(14.0, 14.0, 0.04)),
        (u.Vector(0.0, -520.0, 260.0), u.Vector(14.0, 0.1, 10.0)),
        (u.Vector(0.0,  520.0, 260.0), u.Vector(14.0, 0.1, 10.0)),
        (u.Vector(-520.0, 0.0, 260.0), u.Vector(0.1, 14.0, 10.0)),
        (u.Vector( 520.0, 0.0, 260.0), u.Vector(0.1, 14.0, 10.0)),
    ):
        bd = actor_sub.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0, 0, 0))
        bm = bd.static_mesh_component
        bm.set_static_mesh(cube_mesh)
        bm.set_world_scale3d(scl)
        bm.set_cast_shadow(False)
        if base_mat:
            bmid = bm.create_dynamic_material_instance(0, base_mat)
            if bmid:
                bmid.set_vector_parameter_value("Color", u.LinearColor(0.075, 0.08, 0.09, 1.0))

    sk_act = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    comp = sk_act.skeletal_mesh_component
    comp.set_skeletal_mesh_asset(mesh)
    comp.set_forced_lod(1)  # LOD0
    comp.set_update_animation_in_editor(True)
    comp.set_editor_property(
        "visibility_based_anim_tick_option",
        u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES,
    )
    breath = u.load_asset(BREATH_ANIM)
    comp.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
    comp.override_animation_data(breath, False, False, 0.65, 1.0)

    rt = u.RenderingLibrary.create_render_target2d(world, 640, 640, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_act = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 260, 100), u.Rotator(0, 0, 0))
    cap = cap_act.capture_component2d
    cap.set_editor_property("texture_target", rt)
    cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cap.set_editor_property("capture_every_frame", False)
    cap.set_editor_property("capture_on_movement", False)
    cap.set_editor_property("always_persist_rendering_state", True)
    pp = cap.get_editor_property("post_process_settings")
    for prop, val in {
        "auto_exposure_method": u.AutoExposureMethod.AEM_MANUAL,
        "auto_exposure_apply_physical_camera_exposure": False,
        "auto_exposure_bias": 0.12,
        "bloom_intensity": 0.04,
        "vignette_intensity": 0.06,
    }.items():
        pp.set_editor_property("override_" + prop, True)
        pp.set_editor_property(prop, val)
    cap.set_editor_property("post_process_settings", pp)

    shots = [
        ("warmup.png",             u.Vector(0, 260, 100),    u.Vector(0, 0, 94),   38.0, True),
        ("d3d12_1_front.png",      u.Vector(0, 270, 100),    u.Vector(0, 0, 94),   38.0, False),
        ("d3d12_2_back.png",       u.Vector(0, -270, 100),   u.Vector(0, 0, 94),   38.0, False),
        ("d3d12_3_34left.png",     u.Vector(190, 195, 104),  u.Vector(0, 0, 94),   38.0, False),
        ("d3d12_4_upper_coat.png", u.Vector(14, 118, 146),   u.Vector(0, 4, 140),  34.0, False),
        ("d3d12_5_left_ear.png",   u.Vector(52, 8, 167),     u.Vector(0, 1, 166),  26.0, False),
        ("d3d12_6_right_ear.png",  u.Vector(-52, 8, 167),    u.Vector(0, 1, 166),  26.0, False),
    ]
    for fname, loc, aim, fov, is_warmup in shots:
        cap.set_editor_property("fov_angle", float(fov))
        rot = u.MathLibrary.find_look_at_rotation(loc, aim)
        cap_act.set_actor_location_and_rotation(loc, rot, False, True)
        u.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(12 if is_warmup else 8):
            cap.capture_scene()
            time.sleep(0.03)
        if not is_warmup:
            u.RenderingLibrary.export_render_target(world, rt, str(QA_DIR), fname)
            u.log(f"CHEF_D3D12_RENDERED: {fname}")

    u.log("CHEF_UE_D3D12_QA_DONE")


if __name__ == "__main__":
    main()
