"""Real-engine (UE 5.8, D3D12, offscreen) render check of the Black Falcon R5 exterior.

Spawns the published shell and the Black Falcon factory-irons AKM in an empty map, places the AKM
so its WPN_root matches the shell's art frame, hides the viewmodel arms, and captures studio shots.
Nothing is saved. Run:
  UnrealEditor-Cmd.exe FPSGAME.uproject /Engine/Maps/Entry -ExecutePythonScript=<this> -RenderOffscreen
      -AllowCommandletRendering -d3d12 -unattended -nosplash -Multiprocess
"""
import json
import time
from pathlib import Path
import unreal as u

OUT = Path(r"F:\FPSGAMEData\ArtReviews\AKMBlackFalcon\R5_PhotoMatch\ue5_d3d12_r53")
OUT.mkdir(parents=True, exist_ok=True)
SHELL = "/Game/Weapons/AKMBlackFalcon/R3/SM_AKM_BlackFalcon_Exterior"
DONOR = "/Game/Weapons/AKMBlackFalcon/R2/SK_AKM_BlackFalcon_FactoryIrons"
ENV = "/Game/UI/GunsmithWorkbench/T_StudioEnvironment"
LOD = json.loads(Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMIronSturgeon\R19_RailFit"
                      r"\NativeSightCheck\native_lod.json").read_text(encoding="utf8"))["bones"]["WPN_root"]
report = {"shots": []}
try:
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    for a in list(actors.get_all_level_actors()):
        try:
            actors.destroy_actor(a)
        except Exception:
            pass

    def light(pitch, yaw, intensity, shadows=False):
        a = actors.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 300), u.Rotator(roll=0, pitch=pitch, yaw=yaw))
        c = a.get_component_by_class(u.DirectionalLightComponent)
        c.set_mobility(u.ComponentMobility.MOVABLE)
        c.set_editor_property("intensity", intensity)
        c.set_editor_property("cast_shadows", shadows)
        c.set_editor_property("light_source_angle", 10.0)

    light(-55, 70, 3.0, True)      # overhead key from the photographed (right, -X) side
    light(-15, 160, 1.2)
    light(-10, -20, 0.8)
    sky = actors.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 200), u.Rotator(0, 0, 0))
    sc = sky.get_component_by_class(u.SkyLightComponent)
    sc.set_mobility(u.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", 1.2)
    cube = u.load_asset(ENV)
    if cube:
        sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        sc.set_editor_property("cubemap", cube)
    sc.recapture_sky()

    shell = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    shell.static_mesh_component.set_static_mesh(u.load_asset(SHELL))
    report["shell_materials"] = [shell.static_mesh_component.get_material(i).get_path_name()
                                 for i in range(shell.static_mesh_component.get_num_materials())]

    # world = q* (v - t): actor rotation q*, translation -(q* t)
    x, y, z, w = LOD["rotation"]
    qinv = u.Quat(-x, -y, -z, w)
    t = u.Vector(*LOD["translation"])
    loc = qinv.rotate_vector(t) * -1.0
    donor = actors.spawn_actor_from_class(u.SkeletalMeshActor, loc, qinv.rotator())
    skc = donor.skeletal_mesh_component
    skc.set_skinned_asset_and_update(u.load_asset(DONOR))
    hidden = []
    for bone in ("clavicle_l", "clavicle_r", "upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r", "hand_l", "hand_r"):
        if skc.get_bone_index(bone) >= 0:
            skc.hide_bone_by_name(bone, u.PhysBodyOp.PBO_NONE)
            hidden.append(bone)
    report["hidden_bones"] = hidden

    rt = u.RenderingLibrary.create_render_target2d(world, 1800, 900, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_actor = actors.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    cap = cap_actor.capture_component2d
    cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cap.set_editor_property("capture_every_frame", False)
    cap.set_editor_property("always_persist_rendering_state", True)
    cap.set_editor_property("texture_target", rt)
    pp = cap.get_editor_property("post_process_settings")
    for k, v in {"auto_exposure_method": u.AutoExposureMethod.AEM_MANUAL,
                 "auto_exposure_apply_physical_camera_exposure": False, "auto_exposure_bias": 1.1,
                 "bloom_intensity": 0.05, "vignette_intensity": 0.0}.items():
        pp.set_editor_property("override_" + k, True)
        pp.set_editor_property(k, v)
    cap.set_editor_property("post_process_settings", pp)

    def shot(name, cam, aim, fov):
        cap.set_editor_property("fov_angle", fov)
        cap_actor.set_actor_location_and_rotation(cam, u.MathLibrary.find_look_at_rotation(cam, aim), False, True)
        u.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(10):
            cap.capture_scene()
            time.sleep(0.03)
        u.RenderingLibrary.export_render_target(world, rt, str(OUT), name)
        report["shots"].append(name)

    mid = u.Vector(0, 18, 5)
    shot("warmup.png", u.Vector(-120, 18, 6), mid, 30)
    shot("ue5_right_side.png", u.Vector(-140, 18, 6), mid, 28)          # photographed side
    shot("ue5_left_side.png", u.Vector(140, 18, 6), mid, 28)
    shot("ue5_right_field_view.png", u.Vector(-70, 48, 3), u.Vector(0, 22, 6), 34)
    shot("ue5_port_closeup.png", u.Vector(-34, 22, 9), u.Vector(0, 10, 6.5), 34)
    shot("ue5_top_rear_three_quarter.png", u.Vector(-45, -45, 40), u.Vector(0, 12, 6), 34)
    shot("ue5_vent_closeup.png", u.Vector(-22, 26, 8), u.Vector(0, 36, 4.5), 40)
    shot("ue5_vent_closeup_left.png", u.Vector(22, 30, 7), u.Vector(0, 38, 4.5), 40)
    shot("ue5_handguard_top.png", u.Vector(-20, 14, 22), u.Vector(0, 34, 8), 45)
    shot("ue5_handguard_nose.png", u.Vector(-14, 64, 16), u.Vector(0, 40, 8), 45)
    report["ok"] = True
except Exception as e:  # keep the report even on failure
    report["error"] = repr(e)
finally:
    (OUT / "report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    u.log("BF_R5_D3D12_REPORT=" + json.dumps(report))
    u.SystemLibrary.quit_editor()
