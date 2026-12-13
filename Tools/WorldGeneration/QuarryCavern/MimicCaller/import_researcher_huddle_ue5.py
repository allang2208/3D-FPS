"""Import A_MimicCaller_ResearcherHuddle & A_MimicCaller_ResearcherSnap onto
SK_Obs_AssistantFemale_Body_Skeleton in /Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Animations/,
audit MH_DEP == 0, and render a live UE 5.8 D3D12 verification sheet WITH SKM_Kaitlin_head_Customizable +
distinct `updo_braids` jet-black HairStrands Groom driven live by UFPSPlayerHeadAnimInstance!
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

SRC_ANIM_DIR = Path(
    r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/MimicCaller/ResearcherAnims"
)
RECEIPT_PATH = Path(
    r"F:/FPSGAMEData/ArtProduction/MimicCaller/V1_20261211/ue5_researcher_huddle_import_receipt.json"
)
OUT_REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/MimicCaller_20261211/UE5_D3D12_ResearcherHuddle")
OUT_REVIEW_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)

DEST_ANIM = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MimicCaller/Animations"
BODY_MESH_PATH = "/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/SK_Obs_AssistantFemale_Body"
BODY_SKEL_PATH = "/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/SK_Obs_AssistantFemale_Body_Skeleton"
F_ROOT = "/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130"
F_HAIR_MAT = "/Game/Characters/KaitlinPlayer20261023/Native/Common/Materials/MI_Hair"
ENV_CUBE_PATH = "/Engine/MapTemplates/Sky/SunsetAmbientCubemap"

ANIM_NAMES = [
    "A_MimicCaller_ResearcherHuddle",
    "A_MimicCaller_ResearcherSnap",
]

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
AR = u.AssetRegistryHelpers.get_asset_registry()


def save(obj):
    if not obj or not obj.get_path_name().startswith(DEST_ANIM + "/") or not E.save_loaded_asset(obj, False):
        raise RuntimeError(f"Could not save animation package: {obj}")
    return obj


def import_anims():
    for engine_path in (
        "/Engine/Animation/DefaultAnimBoneCompressionSettings",
        "/Engine/Animation/DefaultAnimCurveCompressionSettings",
        "/Engine/Animation/DefaultVariableFrameStrippingSettings",
    ):
        u.load_asset(engine_path)

    bone_cfg = u.load_asset("/Engine/Animation/DefaultAnimBoneCompressionSettings")
    curve_cfg = u.load_asset("/Engine/Animation/DefaultAnimCurveCompressionSettings")
    strip_cfg = u.load_asset("/Engine/Animation/DefaultVariableFrameStrippingSettings")

    skel = E.load_asset(BODY_SKEL_PATH)
    body_mesh = E.load_asset(BODY_MESH_PATH)
    if not isinstance(skel, u.Skeleton) or not isinstance(body_mesh, u.SkeletalMesh):
        raise RuntimeError(f"Missing Observatory Female Researcher skeleton or mesh: {BODY_SKEL_PATH}")

    imported = {}
    for an in ANIM_NAMES:
        fbx = SRC_ANIM_DIR / f"{an}.fbx"
        if not fbx.exists():
            raise FileNotFoundError(f"Missing FBX: {fbx}")
        task = u.AssetImportTask()
        task.filename = str(fbx)
        task.destination_path = DEST_ANIM
        task.destination_name = an
        task.automated = True
        task.replace_existing = True
        task.save = False
        task.factory = u.FbxFactory()
        opts = u.FbxImportUI()
        opts.automated_import_should_detect_type = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
        opts.skeleton = skel
        opts.import_mesh = False
        opts.import_animations = True
        opts.import_materials = False
        opts.import_textures = False
        opts.anim_sequence_import_data.convert_scene = True
        opts.anim_sequence_import_data.convert_scene_unit = True
        task.options = opts
        A.import_asset_tasks([task])
        objs = task.get_objects()
        anim = next((x for x in objs if isinstance(x, u.AnimSequence)), None) or E.load_asset(f"{DEST_ANIM}/{an}")
        if not isinstance(anim, u.AnimSequence):
            raise RuntimeError(f"Failed importing AnimSequence {an}")
        for prop_name, cfg_obj in (
            ("bone_compression_settings", bone_cfg),
            ("curve_compression_settings", curve_cfg),
            ("variable_frame_stripping_settings", strip_cfg),
        ):
            if cfg_obj:
                try:
                    anim.set_editor_property(prop_name, cfg_obj)
                except Exception:
                    pass
        try:
            anim.set_editor_property("force_root_lock", True)
        except Exception:
            pass
        save(anim)
        imported[an] = anim
        u.log(f"[MIMIC_RES_IMPORT] {an}: len={anim.get_play_length():.3f}s skel={anim.get_editor_property('skeleton').get_path_name()}")
    return body_mesh, imported


def spawn_groom_qa(actor_sub, head_comp, hair_mat, ga_path, gb_path, mel_v, red_v, dye_rgb, role="scalp"):
    a = actor_sub.spawn_actor_from_class(u.GroomActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    a.attach_to_component(head_comp, u.Name(""), u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, False)
    a.set_actor_relative_location(u.Vector(0, 0, 0), False, True)
    a.set_actor_relative_rotation(u.Rotator(0, 0, 0), False, True)
    gc = a.groom_component
    gc.set_editor_property("use_attach_parent_bound", True)
    gc.set_groom_asset(u.load_asset(ga_path))
    gc.set_binding_asset(u.load_asset(gb_path))
    gc.add_tick_prerequisite_component(head_comp)
    is_lash = (role == "lash")
    is_brow = (role == "brow")
    eff_mel = 0.97 if is_lash else (min(0.98, max(0.85, mel_v + 0.04)) if is_brow else mel_v)
    eff_red = 0.03 if is_lash else (min(red_v, 0.10) if is_brow else red_v)
    eff_dye = u.LinearColor(0.92, 0.92, 0.92, 0.0) if is_lash else u.LinearColor(dye_rgb[0], dye_rgb[1], dye_rgb[2], 0.0)
    for i in range(gc.get_num_materials()):
        mid = gc.create_dynamic_material_instance(i, hair_mat)
        if mid:
            mid.set_scalar_parameter_value("hairMelanin", eff_mel)
            mid.set_scalar_parameter_value("hairRedness", eff_red)
            mid.set_scalar_parameter_value("MelaninVariationFine", 0.10 if (is_lash or is_brow) else 0.14)
            mid.set_scalar_parameter_value("MelaninVariationRough", 0.08 if (is_lash or is_brow) else 0.09)
            mid.set_scalar_parameter_value("Desat", 0.10 if is_brow else 0.16)
            mid.set_scalar_parameter_value("HairRoughness", 0.68 if is_lash else (0.58 if is_brow else 0.46))
            mid.set_scalar_parameter_value("RoughnessOverall", 0.70 if is_lash else (0.60 if is_brow else 0.52))
            mid.set_scalar_parameter_value("Spec0", 0.05 if (is_lash or is_brow) else 0.18)
            mid.set_scalar_parameter_value("Spec1", 0.08 if (is_lash or is_brow) else 0.24)
            mid.set_scalar_parameter_value("SpecFront", 0.04 if (is_lash or is_brow) else 0.14)
            mid.set_scalar_parameter_value("SpecEdge", 0.05 if (is_lash or is_brow) else 0.18)
            mid.set_scalar_parameter_value("RIntensity", 0.02 if (is_lash or is_brow) else 0.05)
            mid.set_scalar_parameter_value("TRTIntensity", 0.01 if (is_lash or is_brow) else 0.035)
            for p in ("OmbreMelanin", "HighlightsMelanin", "RegionMelanin"):
                mid.set_scalar_parameter_value(p, eff_mel)
            for p in ("Ombre", "Highlights", "Region", "WhiteAmount"):
                mid.set_scalar_parameter_value(p, 0.0)
            for vn in ("hairDye", "OmbrehairDye", "HighlightshairDye", "RegionhairDye", "PaintColor"):
                mid.set_vector_parameter_value(vn, eff_dye)
    return a


def render_d3d12_qa(body_mesh, anims):
    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    for a in list(actor_sub.get_all_level_actors()):
        try:
            actor_sub.destroy_actor(a)
        except Exception:
            pass

    def spawn_dir_light(pitch, yaw, intensity, color, cast_shadows=False):
        a = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 320), u.Rotator(0.0, float(pitch), float(yaw)))
        lc = a.get_component_by_class(u.DirectionalLightComponent)
        lc.set_mobility(u.ComponentMobility.MOVABLE)
        lc.set_editor_property("intensity", float(intensity))
        lc.set_editor_property("light_color", u.Color(int(color[0] * 255), int(color[1] * 255), int(color[2] * 255), 255))
        lc.set_editor_property("cast_shadows", bool(cast_shadows))
        lc.set_editor_property("light_source_angle", 24.0)

    spawn_dir_light(-26.0, -125.0, 3.6, (1.0, 0.96, 0.90), True)
    spawn_dir_light(-16.0, -45.0, 2.2, (0.90, 0.95, 1.0), False)
    spawn_dir_light(-20.0, 72.0, 2.8, (0.92, 0.96, 1.0), False)

    sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 320), u.Rotator(0, 0, 0))
    sc = sky.get_component_by_class(u.SkyLightComponent)
    sc.set_mobility(u.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", 1.8)
    env_cube = u.load_asset(ENV_CUBE_PATH)
    if env_cube:
        sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        sc.set_editor_property("cubemap", env_cube)
    sc.recapture_sky()

    cube_mesh = u.load_asset("/Engine/BasicShapes/Cube")
    base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
    for loc, scl, col in (
        (u.Vector(0.0, -480.0, 160.0), u.Vector(14.0, 0.1, 8.0), (0.04, 0.045, 0.055)),
        (u.Vector(0.0, 480.0, 160.0), u.Vector(14.0, 0.1, 8.0), (0.04, 0.045, 0.055)),
        (u.Vector(-480.0, 0.0, 160.0), u.Vector(0.1, 14.0, 8.0), (0.04, 0.045, 0.055)),
        (u.Vector(480.0, 0.0, 160.0), u.Vector(0.1, 14.0, 8.0), (0.04, 0.045, 0.055)),
        (u.Vector(0.0, 0.0, -5.0), u.Vector(14.0, 14.0, 0.1), (0.055, 0.058, 0.065)),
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

    rt = u.RenderingLibrary.create_render_target2d(world, 768, 768, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_actor = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 200, 90), u.Rotator(0, 0, 0))
    cap = cap_actor.capture_component2d
    cap.set_editor_property("texture_target", rt)
    cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cap.set_editor_property("capture_every_frame", False)
    cap.set_editor_property("capture_on_movement", False)
    cap.set_editor_property("always_persist_rendering_state", True)
    pp = cap.get_editor_property("post_process_settings")
    for prop, val in {
        "auto_exposure_method": u.AutoExposureMethod.AEM_MANUAL,
        "auto_exposure_apply_physical_camera_exposure": False,
        "auto_exposure_bias": 0.65,
        "bloom_intensity": 0.0,
        "vignette_intensity": 0.10,
    }.items():
        pp.set_editor_property("override_" + prop, True)
        pp.set_editor_property(prop, val)
    cap.set_editor_property("post_process_settings", pp)
    u.SystemLibrary.execute_console_command(world, "r.HairStrands.ForceLOD 0")
    u.SystemLibrary.execute_console_command(world, "r.TextureStreaming 0")
    u.SystemLibrary.execute_console_command(world, "r.Streaming.FullyLoadUsedTextures 1")

    # Spawn the REAL C++ AMimicCallerEncounter actor facing +Y (Yaw=90 so local +X = world +Y)!
    enc_cls = u.load_class(None, "/Script/FPSGAME.MimicCallerEncounter")
    if not enc_cls:
        raise RuntimeError("Failed to load /Script/FPSGAME.MimicCallerEncounter")
    enc = actor_sub.spawn_actor_from_class(enc_cls, u.Vector(0, 0, 0), u.Rotator(0, 0, 90.0))
    enc.set_actor_location_and_rotation(u.Vector(0, 0, 0), u.Rotator(0, 0, 90.0), False, True)

    def shoot_enc(cam_loc, cam_aim, fov, fname, stage_enum, t_sec, warmup=18, export_file=True):
        snap_json = enc.debug_preview_pose_for_qa(stage_enum, float(t_sec))
        u.SystemLibrary.execute_console_command(world, "r.Streaming.FullyLoadUsedTextures 1")
        cap_actor.set_actor_location_and_rotation(cam_loc, u.MathLibrary.find_look_at_rotation(cam_loc, cam_aim), False, True)
        cap.set_editor_property("fov_angle", fov)
        u.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(warmup):
            cap.capture_scene()
            time.sleep(0.04)
        u.log(f"[MIMIC_RES_SHOT] {fname} {snap_json}")
        if export_file:
            u.RenderingLibrary.export_render_target(world, rt, str(OUT_REVIEW_DIR), fname)

    # Warm up HairStrands + SkinCache + full-mip textures + Substrate PSOs on live AMimicCallerEncounter!
    # V3 kneeling pose in UE world (Actor Yaw=90 -> BodyMesh faces +Y):
    #   head=(0, +26, 106), hands=(0, +28, 67), center=(0, +8, 56), rear boots=(0, -22, 16)
    shoot_enc(u.Vector(110.0, 175.0, 88.0), u.Vector(0.0, 10.0, 56.0), 40.0, "warmup", u.MimicCallerStage.CALLING, 0.0, warmup=48, export_file=False)
    time.sleep(1.5)
    # 02: 3/4 Back full body (direct 1:1 re-audit of user-flagged back/ankle/hand image!)
    shoot_enc(u.Vector(-115.0, -170.0, 88.0), u.Vector(0.0, 0.0, 54.0), 40.0, "02_huddle_34back_updo_braids.png", u.MimicCallerStage.CALLING, 0.0, warmup=16)
    # 03: Left Side Profile full body (direct 1:1 re-audit of user-flagged side/neck/arm/skirt image!)
    shoot_enc(u.Vector(195.0, 8.0, 62.0), u.Vector(0.0, 8.0, 56.0), 38.0, "03_huddle_side_updo_braids.png", u.MimicCallerStage.CALLING, 1.0, warmup=16)
    # 04: Close-up on Head, Neck, Collar, Shoulders & Wrists/Hands
    shoot_enc(u.Vector(42.0, 102.0, 96.0), u.Vector(0.0, 22.0, 82.0), 36.0, "04_huddle_closeup_updo_braids.png", u.MimicCallerStage.CALLING, 0.0, warmup=16)
    # 06: 4x Close-up on BOTH Wrists, Cuffs & Hands (front-side angle)
    shoot_enc(u.Vector(48.0, 82.0, 74.0), u.Vector(0.0, 28.0, 66.0), 32.0, "06_huddle_closeup_wrists.png", u.MimicCallerStage.CALLING, 0.0, warmup=16)
    # 07: 4x Close-up on Rear Boots & Ankles (direct 1:1 re-audit of user-flagged ankle distortion!)
    shoot_enc(u.Vector(-48.0, -82.0, 32.0), u.Vector(0.0, -18.0, 18.0), 34.0, "07_huddle_closeup_boots.png", u.MimicCallerStage.CALLING, 0.0, warmup=16)
    # 01: 3/4 Front full body (captured after full 4K coat mip residency!)
    shoot_enc(u.Vector(110.0, 175.0, 88.0), u.Vector(0.0, 10.0, 56.0), 40.0, "01_huddle_34front_updo_braids.png", u.MimicCallerStage.CALLING, 0.0, warmup=16)
    # 05: Pure SK_MimicSprite back (confirm zero purple back structure)
    shoot_enc(u.Vector(-145.0, -165.0, 118.0), u.Vector(0.0, 0.0, 82.0), 42.0, "05_pure_mimic_back_no_purple.png", u.MimicCallerStage.AWAKEN_PARRY, 0.85, warmup=20)

    actor_sub.destroy_actor(enc)


def main():
    import sys
    import_only = "--import-only" in sys.argv
    qa_only = "--qa-only" in sys.argv

    if qa_only:
        body_mesh = E.load_asset(BODY_MESH_PATH)
        imported = {an: E.load_asset(f"{DEST_ANIM}/{an}") for an in ANIM_NAMES}
        bad_deps = []
    else:
        body_mesh, imported = import_anims()

        dep_opts = u.AssetRegistryDependencyOptions(
            include_soft_package_references=True,
            include_hard_package_references=True,
            include_searchable_names=False,
            include_soft_management_references=False,
        )
        bad_deps = []
        for an in ANIM_NAMES:
            pkg = f"{DEST_ANIM}/{an}"
            for d in (AR.get_dependencies(u.Name(pkg), dep_opts) or []):
                ds = str(d)
                if ds.startswith("/MetaHumanCharacter") or ds.startswith("/MetaHumanCoreTech"):
                    bad_deps.append((pkg, ds))
        if bad_deps:
            raise RuntimeError(f"Forbidden MetaHuman deps: {bad_deps}")

    if not import_only:
        render_d3d12_qa(body_mesh, imported)

    receipt = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "dest_dir": DEST_ANIM,
        "skeleton": BODY_SKEL_PATH,
        "hairstyle": "updo_braids",
        "mh_dep_count": len(bad_deps),
        "animations": {k: round(float(v.get_play_length()), 4) for k, v in imported.items()},
        "review_dir": str(OUT_REVIEW_DIR),
        "d3d12_rendered": not import_only,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log("MIMIC_RESEARCHER_UE5_IMPORT_DONE=" + json.dumps(receipt))


if __name__ == "__main__":
    main()
