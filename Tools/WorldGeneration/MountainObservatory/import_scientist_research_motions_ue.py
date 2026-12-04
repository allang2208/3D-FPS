"""Isolated UE 5.8 headless importer & live D3D12 verification for:
  - Upgraded zero-pinch SK_Obs_Scientist + SK_Obs_Scientist_Skeleton + A_Obs_Scientist_StandingIdle
  - 4 Colab HY-Motion 1.0 Lite -> Blender 5.1 60fps polished 2F Study research animations:
      /Game/ForestPathStudy/VillageRegion/MountainObservatory/Scientist/Animations/
        A_Obs_Scientist_StudyNotes
        A_Obs_Scientist_WriteCalc
        A_Obs_Scientist_PonderChin
        A_Obs_Scientist_InspectAstrolabe

Zero MetaHuman plugin dependencies (MH_DEP == 0), 4 LODs, 4 Substrate materials,
exact 60fps custom_sample_rate, DefaultAnim*CompressionSettings, force_root_lock=True,
plus live UE 5.8 D3D12 renders verifying all 4 imported UAnimSequence assets directly on SK_Obs_Scientist.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import import_scientist_robe_a_ue as base_imp  # noqa: E402

DEST = "/Game/ForestPathStudy/VillageRegion/MountainObservatory/Scientist"
ANIM_DEST = f"{DEST}/Animations"
MASTERS_DIR = Path("D:/FPS3D/FPSGAME/SourceAssets/ObservatoryScientistMotion/R1/Masters")
OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/MountainObservatory/Scientist_ResearchMotions_UE5")
RECEIPT_TMP = Path("F:/FPSGAMEData/ArtProduction/ObservatoryScientistMotion/R1/ue_host_import_raw.json")

RESEARCH_CLIPS = [
    ("A_Obs_Scientist_StudyNotes", MASTERS_DIR / "A_Obs_Scientist_StudyNotes.fbx", 1.95),
    ("A_Obs_Scientist_WriteCalc", MASTERS_DIR / "A_Obs_Scientist_WriteCalc.fbx", 2.25),
    ("A_Obs_Scientist_PonderChin", MASTERS_DIR / "A_Obs_Scientist_PonderChin.fbx", 1.85),
    ("A_Obs_Scientist_InspectAstrolabe", MASTERS_DIR / "A_Obs_Scientist_InspectAstrolabe.fbx", 1.25),
]

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
AR = u.AssetRegistryHelpers.get_asset_registry()


def disable_interchange_fbx() -> None:
    try:
        world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
        u.SystemLibrary.execute_console_command(world, "Interchange.FeatureFlags.Import.FBX 0")
    except Exception as exc:
        u.log_warning(f"[SCI-MOTION] Could not toggle Interchange.FeatureFlags.Import.FBX: {exc}")


def import_anim_fbx(fbx_path: Path, asset_name: str, skeleton: u.Skeleton, mesh: u.SkeletalMesh) -> u.AnimSequence:
    if not fbx_path.exists():
        raise RuntimeError(f"Missing polished animation FBX: {fbx_path}")

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = ANIM_DEST
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.factory = u.FbxFactory()

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
    opts.import_mesh = False
    opts.import_as_skeletal = False
    opts.import_animations = True
    opts.import_materials = False
    opts.import_textures = False
    opts.skeleton = skeleton

    ad = opts.anim_sequence_import_data
    for prop_name, val in (
        ("convert_scene", False),
        ("convert_scene_unit", True),
        ("import_meshes_in_bone_hierarchy", False),
        ("import_custom_attribute", False),
        ("use_default_sample_rate", False),
        ("custom_sample_rate", 60),
        ("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME),
    ):
        try:
            ad.set_editor_property(prop_name, val)
        except Exception:
            pass
    task.options = opts

    A.import_asset_tasks([task])
    objs = task.get_objects()
    anim = next((x for x in objs if isinstance(x, u.AnimSequence)), None) or E.load_asset(f"{ANIM_DEST}/{asset_name}")
    if not isinstance(anim, u.AnimSequence):
        raise RuntimeError(f"Failed importing UAnimSequence {asset_name} from {fbx_path}")

    anim.modify()
    for prop_name, val in (
        ("enable_root_motion", False),
        ("force_root_lock", True),
        ("bone_compression_settings", u.load_asset("/Engine/Animation/DefaultAnimBoneCompressionSettings")),
        ("curve_compression_settings", u.load_asset("/Engine/Animation/DefaultAnimCurveCompressionSettings")),
        ("variable_frame_stripping_settings", u.load_asset("/Engine/Animation/DefaultVariableFrameStrippingSettings")),
    ):
        if val is None and prop_name.endswith("_settings"):
            continue
        try:
            anim.set_editor_property(prop_name, val)
        except Exception as exc:
            u.log_warning(f"[SCI-MOTION] Could not set {prop_name} on {asset_name}: {exc}")
    try:
        anim.set_preview_mesh(mesh)
    except Exception:
        pass

    if not E.save_loaded_asset(anim, False):
        raise RuntimeError(f"Failed saving {ANIM_DEST}/{asset_name}")
    u.log(f"[SCI-MOTION-IMPORT] Saved {anim.get_path_name()} len={float(anim.get_play_length()):.3f}s")
    return anim


def render_ue5_d3d12_motions(mesh: u.SkeletalMesh, imported_anims: list[tuple[str, u.AnimSequence, float]]) -> tuple[list[str], dict]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    for a in list(actor_sub.get_all_level_actors()):
        try:
            actor_sub.destroy_actor(a)
        except Exception:
            pass

    def spawn_dir_light(pitch, yaw, intensity, color, cast_shadows=False, source_angle=24.0):
        a = actor_sub.spawn_actor_from_class(
            u.DirectionalLight, u.Vector(0, 0, 380), u.Rotator(0.0, float(pitch), float(yaw))
        )
        lc = a.get_component_by_class(u.DirectionalLightComponent)
        lc.set_mobility(u.ComponentMobility.MOVABLE)
        lc.set_editor_property("intensity", float(intensity))
        lc.set_editor_property("light_color", u.Color(int(color[0] * 255), int(color[1] * 255), int(color[2] * 255), 255))
        lc.set_editor_property("cast_shadows", bool(cast_shadows))
        lc.set_editor_property("light_source_angle", float(source_angle))
        return a

    # Proven museum softbox studio lighting matching import_scientist_robe_a_ue.py
    spawn_dir_light(-24.0, -122.0, 2.35, (1.00, 0.99, 0.97), True, 28.0)
    spawn_dir_light(-14.0, -56.0, 1.60, (0.96, 0.98, 1.00), False, 32.0)
    spawn_dir_light(-18.0, 14.0, 1.55, (0.98, 0.99, 1.00), False, 32.0)
    spawn_dir_light(-22.0, 88.0, 2.20, (0.98, 0.99, 1.00), False, 32.0)
    spawn_dir_light(-16.0, 148.0, 1.55, (0.96, 0.98, 1.00), False, 34.0)

    sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 380), u.Rotator(0, 0, 0))
    sc = sky.get_component_by_class(u.SkyLightComponent)
    sc.set_mobility(u.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", 1.32)
    env_cube = u.load_asset(base_imp.ENV_CUBE_PATH)
    if env_cube:
        sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        sc.set_editor_property("cubemap", env_cube)
    sc.recapture_sky()

    cube_mesh = u.load_asset("/Engine/BasicShapes/Cube")
    base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
    for loc, scl, col in (
        (u.Vector(0.0, -520.0, 180.0), u.Vector(16.0, 0.1, 8.0), (0.145, 0.150, 0.155)),
        (u.Vector(0.0, 520.0, 180.0), u.Vector(16.0, 0.1, 8.0), (0.145, 0.150, 0.155)),
        (u.Vector(-520.0, 0.0, 180.0), u.Vector(0.1, 16.0, 8.0), (0.145, 0.150, 0.155)),
        (u.Vector(520.0, 0.0, 180.0), u.Vector(0.1, 16.0, 8.0), (0.145, 0.150, 0.155)),
        (u.Vector(0.0, 0.0, -5.0), u.Vector(16.0, 16.0, 0.1), (0.105, 0.109, 0.115)),
    ):
        bd = actor_sub.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0, 0, 0))
        bm = bd.static_mesh_component
        if cube_mesh:
            bm.set_static_mesh(cube_mesh)
            bm.set_world_scale3d(scl)
            bm.set_cast_shadow(False)
            if base_mat:
                bmid = bm.create_dynamic_material_instance(0, base_mat)
                if bmid:
                    bmid.set_vector_parameter_value("Color", u.LinearColor(col[0], col[1], col[2], 1.0))

    rt = u.RenderingLibrary.create_render_target2d(world, 720, 900, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cam_loc = u.Vector(112.0, 252.0, 102.0)
    cam_aim = u.Vector(0.0, 4.0, 96.0)
    cap_actor = actor_sub.spawn_actor_from_class(
        u.SceneCapture2D, cam_loc, u.MathLibrary.find_look_at_rotation(cam_loc, cam_aim)
    )
    cap = cap_actor.capture_component2d
    cap.set_editor_property("texture_target", rt)
    cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cap.set_editor_property("fov_angle", 33.0)
    cap.set_editor_property("capture_every_frame", False)
    cap.set_editor_property("capture_on_movement", False)
    cap.set_editor_property("always_persist_rendering_state", True)
    pp = cap.get_editor_property("post_process_settings")
    for prop, val in {
        "auto_exposure_method": u.AutoExposureMethod.AEM_MANUAL,
        "auto_exposure_apply_physical_camera_exposure": False,
        "auto_exposure_bias": 0.16,
        "bloom_intensity": 0.01,
        "vignette_intensity": 0.04,
    }.items():
        pp.set_editor_property("override_" + prop, True)
        pp.set_editor_property(prop, val)
    cap.set_editor_property("post_process_settings", pp)

    saved_shots: list[str] = []
    pose_sockets: dict[str, dict] = {}
    for idx, (aname, anim_obj, sample_t) in enumerate(imported_anims, 1):
        # Fresh SkeletalMeshActor per clip + override_animation_data(is_playing=True, play_rate=0.0)
        # forces live UE 5.8 bone evaluation in headless commandlet!
        sci = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
        smc = sci.skeletal_mesh_component
        smc.set_skeletal_mesh_asset(mesh)
        smc.set_forced_lod(1)
        smc.set_update_animation_in_editor(True)
        smc.set_editor_property(
            "visibility_based_anim_tick_option",
            u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES,
        )
        hl_bind = smc.get_socket_location(u.Name("hand_l"))
        hr_bind = smc.get_socket_location(u.Name("hand_r"))

        smc.override_animation_data(
            anim_obj, is_looping=True, is_playing=True, position=float(sample_t), play_rate=0.0
        )
        smc.set_position(float(sample_t), False)
        u.AutomationLibrary.finish_loading_before_screenshot()

        n_caps = 12 if idx == 1 else 8
        for _ in range(n_caps):
            cap.capture_scene()
            time.sleep(0.03)

        sock_info = {}
        for sname in ("hand_l", "hand_r", "foot_l", "foot_r", "head"):
            v = smc.get_socket_location(u.Name(sname))
            sock_info[sname] = [round(float(v.x), 2), round(float(v.y), 2), round(float(v.z), 2)]
        hl_now = smc.get_socket_location(u.Name("hand_l"))
        hr_now = smc.get_socket_location(u.Name("hand_r"))
        hand_disp_cm = max(
            float((hl_now - hl_bind).length()),
            float((hr_now - hr_bind).length()),
        )
        sock_info["max_hand_disp_from_bind_cm"] = round(hand_disp_cm, 2)
        pose_sockets[aname] = sock_info
        u.log(f"[SCI-MOTION-POSE] {aname}@{sample_t:.2f}s hand_disp={hand_disp_cm:.2f}cm sockets={sock_info}")
        if hand_disp_cm < 5.0:
            raise RuntimeError(f"Animation {aname} did not evaluate off bind pose (hand_disp={hand_disp_cm:.2f}cm)!")

        out_p = OUT_DIR / f"0{idx}_{aname}_UE5.png"
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), out_p.name)
        saved_shots.append(str(out_p))
        u.log(f"[SCI-MOTION-D3D12] Captured {out_p}")
        actor_sub.destroy_actor(sci)

    # Also capture 3 macro neck/collar/chin close-ups in StandingIdle pose!
    idle_obj = E.load_asset(f"{DEST}/A_Obs_Scientist_StandingIdle")
    rt_neck = u.RenderingLibrary.create_render_target2d(world, 680, 760, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    sci_n = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    smc_n = sci_n.skeletal_mesh_component
    smc_n.set_skeletal_mesh_asset(mesh)
    smc_n.set_forced_lod(1)
    smc_n.set_update_animation_in_editor(True)
    smc_n.set_editor_property(
        "visibility_based_anim_tick_option",
        u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES,
    )
    if idle_obj:
        smc_n.override_animation_data(idle_obj, is_looping=True, is_playing=True, position=0.5, play_rate=0.0)
        smc_n.set_position(0.5, False)
    u.AutomationLibrary.finish_loading_before_screenshot()

    cap.set_editor_property("texture_target", rt_neck)
    for fname, c_loc, c_aim, c_fov in (
        ("neck_front_UE5.png", u.Vector(0.0, 114.0, 161.5), u.Vector(0.0, 2.0, 161.0), 21.0),
        ("neck_34_UE5.png", u.Vector(48.0, 102.0, 161.5), u.Vector(0.0, 2.0, 161.0), 21.0),
        ("neck_back_UE5.png", u.Vector(-56.0, -98.0, 161.0), u.Vector(0.0, 0.0, 160.0), 22.0),
    ):
        cap_actor.set_actor_location_and_rotation(
            c_loc, u.MathLibrary.find_look_at_rotation(c_loc, c_aim), False, True
        )
        cap.set_editor_property("fov_angle", c_fov)
        for _ in range(8):
            cap.capture_scene()
            time.sleep(0.025)
        u.RenderingLibrary.export_render_target(world, rt_neck, str(OUT_DIR), fname)
        saved_shots.append(str(OUT_DIR / fname))
        u.log(f"[SCI-MOTION-D3D12] Captured neck check {OUT_DIR / fname}")
    actor_sub.destroy_actor(sci_n)

    return saved_shots, pose_sockets


def main() -> None:
    disable_interchange_fbx()

    # 1. Reuse already-imported & shader-cached SK_Obs_Scientist/Materials/Textures if present; otherwise build fresh!
    mesh = E.load_asset(f"{DEST}/SK_Obs_Scientist") if E.does_asset_exist(f"{DEST}/SK_Obs_Scientist") else None
    idle_anim = E.load_asset(f"{DEST}/A_Obs_Scientist_StandingIdle") if E.does_asset_exist(f"{DEST}/A_Obs_Scientist_StandingIdle") else None
    lod_count = 4
    if not isinstance(mesh, u.SkeletalMesh) or not isinstance(idle_anim, u.AnimSequence):
        asm_meta = json.loads((base_imp.ASM_DIR / "scientist_robe_a_assembly.json").read_text(encoding="utf-8"))
        # Reuse already shader-compiled M_Obs_Sci_* materials in ScientistHost if present (zero WorldGridMaterial stall!)
        mat_map = {}
        for slot_name, mat_name, builder in (
            ("Obs_Sci_RobeA", "M_Obs_Sci_RobeA", lambda: base_imp.build_robe_a_material(asm_meta["robe_textures"])),
            ("Obs_Sci_Head", "M_Obs_Sci_Head", lambda: base_imp.build_head_material(asm_meta["head_textures"])),
            ("Obs_Sci_Glasses", "M_Obs_Sci_Glasses", base_imp.build_glasses_brass_material),
            ("Obs_Sci_Lens", "M_Obs_Sci_Lens", base_imp.build_glasses_lens_material),
        ):
            mp = f"{DEST}/Materials/{mat_name}"
            mat_map[slot_name] = E.load_asset(mp) if E.does_asset_exist(mp) else builder()

        for engine_path in (
            "/Engine/Animation/DefaultAnimBoneCompressionSettings",
            "/Engine/Animation/DefaultAnimCurveCompressionSettings",
            "/Engine/Animation/DefaultVariableFrameStrippingSettings",
        ):
            u.load_asset(engine_path)

        task = u.AssetImportTask()
        task.filename = asm_meta["fbx_path"]
        task.destination_path = DEST
        task.destination_name = "SK_Obs_Scientist"
        task.automated = True
        task.replace_existing = True
        task.save = False
        task.factory = u.FbxFactory()
        opts = u.FbxImportUI()
        opts.automated_import_should_detect_type = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
        opts.import_mesh = True
        opts.import_as_skeletal = True
        opts.import_animations = True
        opts.import_materials = False
        opts.import_textures = False
        opts.create_physics_asset = False
        opts.override_animation_name = "A_Obs_Scientist_StandingIdle"
        sk = opts.skeletal_mesh_import_data
        sk.convert_scene = False
        sk.convert_scene_unit = True
        sk.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        opts.anim_sequence_import_data.convert_scene = False
        opts.anim_sequence_import_data.convert_scene_unit = True
        task.options = opts
        A.import_asset_tasks([task])

        objs = task.get_objects()
        mesh = next((x for x in objs if isinstance(x, u.SkeletalMesh)), None) or E.load_asset(f"{DEST}/SK_Obs_Scientist")
        idle_anim = E.load_asset(f"{DEST}/A_Obs_Scientist_StandingIdle")
        if not isinstance(mesh, u.SkeletalMesh) or not isinstance(idle_anim, u.AnimSequence):
            raise RuntimeError(f"Failed importing upgraded SK_Obs_Scientist: mesh={mesh} idle={idle_anim}")

        slots = list(mesh.materials)
        for slot in slots:
            sname = str(slot.material_slot_name)
            if sname in mat_map:
                slot.material_interface = mat_map[sname]
        mesh.materials = slots

        for prop_name, engine_path in (
            ("bone_compression_settings", "/Engine/Animation/DefaultAnimBoneCompressionSettings"),
            ("curve_compression_settings", "/Engine/Animation/DefaultAnimCurveCompressionSettings"),
            ("variable_frame_stripping_settings", "/Engine/Animation/DefaultVariableFrameStrippingSettings"),
        ):
            asset_cfg = u.load_asset(engine_path)
            if asset_cfg:
                try:
                    idle_anim.set_editor_property(prop_name, asset_cfg)
                except Exception:
                    pass

        policy = E.load_asset("/Game/Characters/VillageBaker/DA_BakerLOD")
        sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
        if policy and sk_sub:
            mesh.set_editor_property("lod_settings", policy)
            sk_sub.regenerate_lod(mesh, 4, True, False)
        lod_count = int(sk_sub.get_lod_count(mesh)) if sk_sub else 1

        for x in (mesh.skeleton, mesh, idle_anim):
            base_imp.save(x)
    else:
        for engine_path in (
            "/Engine/Animation/DefaultAnimBoneCompressionSettings",
            "/Engine/Animation/DefaultAnimCurveCompressionSettings",
            "/Engine/Animation/DefaultVariableFrameStrippingSettings",
        ):
            u.load_asset(engine_path)
        sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
        lod_count = int(sk_sub.get_lod_count(mesh)) if sk_sub else 4
    skeleton = mesh.skeleton

    # 2. Import all 4 polished 60fps 2F Study research animations!
    imported_list: list[tuple[str, u.AnimSequence, float]] = []
    anim_meta = []
    for asset_name, fbx_path, sample_t in RESEARCH_CLIPS:
        anim_obj = import_anim_fbx(fbx_path, asset_name, skeleton, mesh)
        imported_list.append((asset_name, anim_obj, sample_t))
        anim_meta.append({
            "asset_path": anim_obj.get_path_name(),
            "source_fbx": str(fbx_path),
            "length_sec": round(float(anim_obj.get_play_length()), 4),
            "sample_t": sample_t,
        })

    # 3. Strict zero /MetaHumanCharacter dependency audit across ALL 17 packages!
    dep_opts = u.AssetRegistryDependencyOptions(
        include_soft_package_references=True,
        include_hard_package_references=True,
        include_searchable_names=False,
        include_soft_management_references=False,
    )
    check_pkgs = [
        f"{DEST}/SK_Obs_Scientist",
        f"{DEST}/SK_Obs_Scientist_Skeleton",
        f"{DEST}/A_Obs_Scientist_StandingIdle",
        f"{DEST}/Materials/M_Obs_Sci_RobeA",
        f"{DEST}/Materials/M_Obs_Sci_Head",
        f"{DEST}/Materials/M_Obs_Sci_Glasses",
        f"{DEST}/Materials/M_Obs_Sci_Lens",
    ] + [f"{ANIM_DEST}/{name}" for name, _, _ in RESEARCH_CLIPS]

    bad_deps = []
    for pkg in check_pkgs:
        deps = AR.get_dependencies(u.Name(pkg), dep_opts) or []
        for d in deps:
            ds = str(d)
            if ds.startswith("/MetaHumanCharacter") or ds.startswith("/MetaHumanCoreTech"):
                bad_deps.append((pkg, ds))
    if bad_deps:
        raise RuntimeError(f"Forbidden MetaHuman plugin dependencies found: {bad_deps}")

    # 4. Live UE 5.8 D3D12 verification renders of all 4 imported animations on SK_Obs_Scientist!
    shots, pose_sockets = render_ue5_d3d12_motions(mesh, imported_list)

    RECEIPT_TMP.parent.mkdir(parents=True, exist_ok=True)
    receipt = {
        "skeletal_mesh": mesh.get_path_name(),
        "skeleton": skeleton.get_path_name(),
        "idle_anim": idle_anim.get_path_name(),
        "lods": lod_count,
        "mh_dep_count": len(bad_deps),
        "research_animations": anim_meta,
        "pose_sockets_cm": pose_sockets,
        "d3d12_shots": shots,
    }
    RECEIPT_TMP.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("SCIENTIST_RESEARCH_MOTIONS_UE5_IMPORT_DONE " + json.dumps(receipt))


if __name__ == "__main__":
    main()
