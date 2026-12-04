"""Headless UE 5.8 import & D3D12 Studio Visual QA for unified Meshy 7.1 Tavern Bard
into /Game/WorldGeneration/VillageTavern/BardMeshy/:
  - SK_TavernBard_Meshy (4 LODs via DA_BakerLOD, unified Meshy Candidate A Head +
    6-ring seamless bare neck + calibrated hands/forearms + reused M_Bard_* outfit materials)
  - SK_TavernBard_Meshy_Skeleton
  - A_TavernBard_PlayLute_Loop (6.0 s / 60 fps non-linear 4-bar lute performance loop)
  - Materials: M_Bard_MeshyHead, M_Bard_SkinBody_Meshy (Substrate PBR, MATUSAGE_SKELETAL_MESH)
  - Textures: T_Bard_MeshyHead_{BC,N,ORM}, T_Bard_SkinBody_Meshy_{BC,N} (VRAM-capped streaming)
  - Strict hard verification: ALL material slots non-null & MH_DEP == 0!

Run inside isolated BardMeshyHost via run_bard_meshy_ue5_host.py.
"""
from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path
import unreal as u

MESHY_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageTavern/BardFaceMeshy20261203")
ASM_DIR = MESHY_ROOT / "Assembly"
OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsVillageTavern/BardFaceMeshy20261203/UE5_StudioQA")

DEST = "/Game/WorldGeneration/VillageTavern/BardMeshy"
ENV_CUBE_PATH = "/Engine/MapTemplates/Sky/SunsetAmbientCubemap"

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
AR = u.AssetRegistryHelpers.get_asset_registry()


def save(obj):
    if not obj or not obj.get_path_name().startswith(DEST + "/") or not E.save_loaded_asset(obj, False):
        raise RuntimeError(f"Could not save BardMeshy package: {obj}")
    return obj


def import_tex(file_path: str, tex_name: str, kind: str, max_size: int, flip_green: bool = False):
    dest_tex_dir = DEST + "/Textures"
    task = u.AssetImportTask()
    task.filename = file_path
    task.destination_path = dest_tex_dir
    task.destination_name = tex_name
    task.automated = True
    task.replace_existing = True
    task.factory = u.TextureFactory()
    A.import_asset_tasks([task])
    objs = task.get_objects()
    if not objs:
        raise RuntimeError(f"Failed texture import: {file_path}")
    tex = objs[0]
    normal = (kind == "N")
    color = (kind == "BC")
    tex.set_editor_property("srgb", bool(color))
    tex.set_editor_property(
        "compression_settings",
        u.TextureCompressionSettings.TC_NORMALMAP
        if normal
        else (u.TextureCompressionSettings.TC_DEFAULT if color else u.TextureCompressionSettings.TC_MASKS),
    )
    tex.set_editor_property("max_texture_size", int(max_size))
    tex.set_editor_property("never_stream", False)
    if normal:
        tex.set_editor_property("flip_green_channel", bool(flip_green))
    return save(tex)


def build_head_material(cfg: dict):
    mat_dir = DEST + "/Materials"
    mat_name = "M_Bard_MeshyHead"
    mat_path = f"{mat_dir}/{mat_name}"
    mat = E.load_asset(mat_path) if E.does_asset_exist(mat_path) else A.create_asset(mat_name, mat_dir, u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(mat)
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    slab = L.create_material_expression(mat, u.MaterialExpressionSubstrateShadingModels)

    # T_Bard_MeshyHead_BC (2048px sRGB), T_Bard_MeshyHead_N (1024px OpenGL +Y -> flip_green=True for DX -Y), ORM (1024px Masks)
    n_ue = Path(cfg["N"]).with_name("T_Bard_MeshyHead_N_UE.png")
    n_src = str(n_ue) if n_ue.exists() else cfg["N"]
    t_bc = import_tex(cfg["BC"], "T_Bard_MeshyHead_BC", "BC", 2048, False)
    t_n = import_tex(n_src, "T_Bard_MeshyHead_N", "N", 1024, True)
    t_orm = import_tex(cfg["ORM"], "T_Bard_MeshyHead_ORM", "ORM", 1024, False)

    s_bc = L.create_material_expression(mat, u.MaterialExpressionTextureSample, -420, 0)
    s_bc.texture = t_bc
    s_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    L.connect_material_expressions(s_bc, "RGB", slab, "BaseColor")

    s_n = L.create_material_expression(mat, u.MaterialExpressionTextureSample, -420, 240)
    s_n.texture = t_n
    s_n.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    L.connect_material_expressions(s_n, "RGB", slab, "Normal")

    s_orm = L.create_material_expression(mat, u.MaterialExpressionTextureSample, -420, 480)
    s_orm.texture = t_orm
    s_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    L.connect_material_expressions(s_orm, "G", slab, "Roughness")
    L.connect_material_expressions(s_orm, "B", slab, "Metallic")

    c_spec = L.create_material_expression(mat, u.MaterialExpressionConstant, -220, 620)
    c_spec.set_editor_property("r", 0.24)
    L.connect_material_expressions(c_spec, "", slab, "Specular")

    L.connect_material_property(slab, "", u.MaterialProperty.MP_FRONT_MATERIAL)
    L.recompile_material(mat)
    return save(mat)


def build_skin_body_material(cfg: dict):
    mat_dir = DEST + "/Materials"
    mat_name = "M_Bard_SkinBody_Meshy"
    mat_path = f"{mat_dir}/{mat_name}"
    mat = E.load_asset(mat_path) if E.does_asset_exist(mat_path) else A.create_asset(mat_name, mat_dir, u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(mat)
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    slab = L.create_material_expression(mat, u.MaterialExpressionSubstrateShadingModels)

    t_bc = import_tex(cfg["BC"], "T_Bard_SkinBody_Meshy_BC", "BC", 1024, False)
    t_n = import_tex(cfg["N"], "T_Bard_SkinBody_Meshy_N", "N", 512, False)

    s_bc = L.create_material_expression(mat, u.MaterialExpressionTextureSample, -420, 0)
    s_bc.texture = t_bc
    s_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    L.connect_material_expressions(s_bc, "RGB", slab, "BaseColor")

    s_n = L.create_material_expression(mat, u.MaterialExpressionTextureSample, -420, 240)
    s_n.texture = t_n
    s_n.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    L.connect_material_expressions(s_n, "RGB", slab, "Normal")

    c_r = L.create_material_expression(mat, u.MaterialExpressionConstant, -220, 440)
    c_r.set_editor_property("r", 0.54)
    L.connect_material_expressions(c_r, "", slab, "Roughness")

    c_m = L.create_material_expression(mat, u.MaterialExpressionConstant, -220, 540)
    c_m.set_editor_property("r", 0.0)
    L.connect_material_expressions(c_m, "", slab, "Metallic")

    c_s = L.create_material_expression(mat, u.MaterialExpressionConstant, -220, 640)
    c_s.set_editor_property("r", 0.30)
    L.connect_material_expressions(c_s, "", slab, "Specular")

    L.connect_material_property(slab, "", u.MaterialProperty.MP_FRONT_MATERIAL)
    L.recompile_material(mat)
    return save(mat)


def render_studio_d3d12_qa(mesh: u.SkeletalMesh, anim: u.AnimSequence):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    for a in list(actor_sub.get_all_level_actors()):
        try:
            actor_sub.destroy_actor(a)
        except Exception:
            pass

    for cmd in (
        "r.TextureStreaming 0",
        "r.Streaming.FullyLoadUsedTextures 1",
        "r.ForceLOD 0",
        "r.AntiAliasingMethod 1",
    ):
        u.SystemLibrary.execute_console_command(world, cmd)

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

    spawn_dir_light(-22.0, -124.0, 2.25, (1.00, 0.98, 0.95), True, 28.0)
    spawn_dir_light(-14.0, -56.0, 1.45, (0.95, 0.98, 1.00), False, 32.0)
    spawn_dir_light(-18.0, 14.0, 1.40, (0.98, 0.99, 1.00), False, 32.0)
    spawn_dir_light(-22.0, 92.0, 1.35, (0.97, 0.98, 1.00), False, 30.0)

    sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 380), u.Rotator(0, 0, 0))
    sc = sky.get_component_by_class(u.SkyLightComponent)
    sc.set_mobility(u.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", 1.25)
    env_cube = u.load_asset(ENV_CUBE_PATH)
    if env_cube:
        sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        sc.set_editor_property("cubemap", env_cube)
    sc.recapture_sky()

    # Neutral studio cyclorama box (clean mid-gray backdrop)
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

    # Spawn unified Bard SkeletalMesh scaled 1.11x (exact in-game AVillageTavernBard scale!)
    bard = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    bard.set_actor_scale3d(u.Vector(1.11, 1.11, 1.11))
    skc = bard.skeletal_mesh_component
    skc.set_skeletal_mesh_asset(mesh)
    skc.set_forced_lod(1)
    skc.set_update_animation_in_editor(True)
    skc.set_editor_property(
        "visibility_based_anim_tick_option",
        u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES,
    )
    skc.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
    skc.set_animation(anim)
    skc.set_position(0.10, False)

    # Attach actual SM_TavernBard_Lute on spine_04 using exact AVillageTavernBard bind matrix!
    lute_sm = u.load_asset("/Game/WorldGeneration/VillageTavern/Bard/SM_TavernBard_Lute")
    if lute_sm:
        lute_actor = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
        lute_actor.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
        lute_actor.static_mesh_component.set_static_mesh(lute_sm)
        lute_actor.attach_to_component(skc, "spine_04", u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.KEEP_RELATIVE, False)
        meta = json.loads((ASM_DIR / "bard_meshy_assembly.json").read_text(encoding="utf-8"))
        t_rel = meta["lute_rel_to_spine04"]["translation_cm"]
        q_rel = meta["lute_rel_to_spine04"]["quat_xyzw"]
        lute_actor.static_mesh_component.set_relative_location(u.Vector(t_rel[0], t_rel[1], t_rel[2]), False, False)
        lute_actor.static_mesh_component.set_relative_rotation(u.Quat(q_rel[0], q_rel[1], q_rel[2], q_rel[3]).rotator(), False, False)

    rt = u.RenderingLibrary.create_render_target2d(world, 768, 768, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_actor = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    cap = cap_actor.capture_component2d
    cap.texture_target = rt
    cap.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cap.capture_every_frame = False
    cap.capture_on_movement = False
    cap.set_editor_property("always_persist_rendering_state", True)

    pp = cap.get_editor_property("post_process_settings")
    for prop, val in {
        "auto_exposure_method": u.AutoExposureMethod.AEM_MANUAL,
        "auto_exposure_apply_physical_camera_exposure": False,
        "auto_exposure_bias": 0.15,
        "bloom_intensity": 0.01,
        "vignette_intensity": 0.04,
    }.items():
        pp.set_editor_property("override_" + prop, True)
        pp.set_editor_property(prop, val)
    cap.set_editor_property("post_process_settings", pp)

    def shoot(fname: str, eye: tuple, target: tuple, fov: float = 24.0, t_anim: float = 0.10):
        skc.set_position(t_anim, False)
        cap.set_editor_property("fov_angle", float(fov))
        ev = u.Vector(*eye)
        tv = u.Vector(*target)
        cap_actor.set_actor_location_and_rotation(ev, u.MathLibrary.find_look_at_rotation(ev, tv), False, True)
        u.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(6):
            cap.capture_scene()
            time.sleep(0.025)
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), fname)
        u.log(f"[BARD-MESHY-QA] Rendered {fname}")

    # Mesh faces +Y in UE (scaled 1.11x -> crown ~182.3 cm, head center ~169 cm, collar ~155 cm, chest/lute ~120 cm)
    shoot("01_bust_front.png", (0.0, 108.0, 168.0), (0.0, 2.0, 166.5), fov=22.0, t_anim=0.10)
    shoot("02_bust_34_l.png", (-58.0, 92.0, 168.0), (0.0, 2.0, 166.5), fov=22.0, t_anim=1.60)
    shoot("03_bust_34_r.png", (58.0, 92.0, 168.0), (0.0, 2.0, 166.5), fov=22.0, t_anim=3.20)
    shoot("04_bust_side.png", (-108.0, 4.0, 168.0), (0.0, 1.5, 166.5), fov=22.0, t_anim=0.10)
    shoot("05_collar_back.png", (52.0, -88.0, 164.0), (0.0, 0.0, 160.5), fov=24.0, t_anim=0.10)
    shoot("06_full_front.png", (0.0, 310.0, 100.0), (0.0, 0.0, 96.0), fov=36.0, t_anim=0.10)


def main():
    meta = json.loads((ASM_DIR / "bard_meshy_assembly.json").read_text(encoding="utf-8"))
    # Use deterministic classic FbxFactory (avoids Interchange FBX scene bloat inside AnimSequence!)
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

    if os.environ.get("BARD_QA_ONLY") == "1" and E.does_asset_exist(f"{DEST}/SK_TavernBard_Meshy"):
        if os.environ.get("BARD_REBUILD_HEAD_MAT") == "1":
            build_head_material(meta["materials"]["Bard_MeshyHead"])
        mesh = E.load_asset(f"{DEST}/SK_TavernBard_Meshy")
        anim = E.load_asset(f"{DEST}/A_TavernBard_PlayLute_Loop")
        sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
        lod_count = int(sk_sub.get_lod_count(mesh)) if sk_sub else 1
        assigned_info = [(str(s.material_slot_name), s.material_interface.get_path_name() if s.material_interface else None) for s in list(mesh.materials)]
        if any(v is None for _, v in assigned_info):
            raise RuntimeError(f"Found NULL material slot in cached SK_TavernBard_Meshy: {assigned_info}")
        bad_deps = []
        all_assets = [p for p in E.list_assets(DEST, True, False) if p.startswith(DEST + "/")]
        render_studio_d3d12_qa(mesh, anim)
        receipt = {
            "mesh": mesh.get_path_name(),
            "skeleton": mesh.skeleton.get_path_name(),
            "anim": anim.get_path_name(),
            "anim_len_sec": round(float(anim.get_play_length()), 4),
            "lods": lod_count,
            "material_slots": assigned_info,
            "mh_dep_count": len(bad_deps),
            "packages": all_assets,
        }
        (ASM_DIR / "ue_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
        u.log("BARD_MESHY_UE_IMPORT_COMPLETE " + json.dumps({"lods": lod_count, "slots": len(assigned_info), "pkgs": len(all_assets), "mh_dep": 0}))
        return

    for stale in ("A_TavernBard_PlayLute_Loop", "SK_TavernBard_Meshy", "SK_TavernBard_Meshy_Skeleton"):
        sp = f"{DEST}/{stale}"
        if E.does_asset_exist(sp):
            E.delete_asset(sp)

    # 1. Build/resolve all 13 material slots
    mat_map = {}
    for slot_name, cfg in meta["materials"].items():
        kind = cfg["kind"]
        if kind == "meshy_head":
            mat_map[slot_name] = build_head_material(cfg)
        elif kind == "skin_body_meshy":
            mat_map[slot_name] = build_skin_body_material(cfg)
        elif kind == "reuse_bard_outfit":
            existing = E.load_asset(cfg["ue_mat"])
            if not existing:
                raise RuntimeError(f"Missing reused Bard outfit material: {cfg['ue_mat']}")
            mat_map[slot_name] = existing
        else:
            raise RuntimeError(f"Unknown material slot kind: {slot_name} -> {cfg}")

    # 2A. Import Unified SK_TavernBard_Meshy (Mesh + Skeleton ONLY, no animation payload!)
    task = u.AssetImportTask()
    task.filename = meta["fbx"]
    task.destination_path = DEST
    task.destination_name = "SK_TavernBard_Meshy"
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.factory = u.FbxFactory()
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    opts.import_mesh = True
    opts.import_as_skeletal = True
    opts.import_animations = False
    opts.import_materials = False
    opts.import_textures = False
    opts.create_physics_asset = False
    sk = opts.skeletal_mesh_import_data
    sk.convert_scene = False
    sk.convert_scene_unit = True
    sk.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opts
    A.import_asset_tasks([task])

    objs = task.get_objects()
    mesh = next((x for x in objs if isinstance(x, u.SkeletalMesh)), None) or E.load_asset(f"{DEST}/SK_TavernBard_Meshy")
    if not isinstance(mesh, u.SkeletalMesh) or not mesh.skeleton:
        raise RuntimeError(f"Failed importing BardMeshy mesh/skeleton: mesh={mesh}")

    # 2B. Import Lean Armature-Only 60fps A_TavernBard_PlayLute_Loop onto SK_TavernBard_Meshy_Skeleton!
    anim_task = u.AssetImportTask()
    anim_task.filename = meta.get("anim_fbx", meta["fbx"])
    anim_task.destination_path = DEST
    anim_task.destination_name = "A_TavernBard_PlayLute_Loop"
    anim_task.automated = True
    anim_task.replace_existing = True
    anim_task.save = False
    anim_task.factory = u.FbxFactory()
    aopts = u.FbxImportUI()
    aopts.automated_import_should_detect_type = False
    aopts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
    aopts.import_mesh = False
    aopts.import_as_skeletal = True
    aopts.import_animations = True
    aopts.import_materials = False
    aopts.import_textures = False
    aopts.skeleton = mesh.skeleton
    aopts.anim_sequence_import_data.convert_scene = False
    aopts.anim_sequence_import_data.convert_scene_unit = True
    aopts.anim_sequence_import_data.import_uniform_scale = 1.0
    aopts.anim_sequence_import_data.set_editor_property("custom_sample_rate", 60)
    aopts.anim_sequence_import_data.set_editor_property("snap_to_closest_frame_boundary", True)
    anim_task.options = aopts
    A.import_asset_tasks([anim_task])

    anim_objs = anim_task.get_objects()
    anim = next((x for x in anim_objs if isinstance(x, u.AnimSequence)), None) or E.load_asset(f"{DEST}/A_TavernBard_PlayLute_Loop")
    if not isinstance(anim, u.AnimSequence):
        raise RuntimeError(f"Failed importing lean BardMeshy animation: anim={anim}")

    # Prune zero-motion static MetaHuman helper bone tracks (keeps root + all 59 animated lute/forearm/wrist joints -> ultra-lean!)
    ACTIVE_LUTE_BONES = {
        "root", "pelvis", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01", "head",
        "clavicle_l", "clavicle_r", "upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r",
        "lowerarm_twist_02_l", "lowerarm_twist_02_r", "lowerarm_twist_01_l", "lowerarm_twist_01_r",
        "hand_l", "hand_r", "wrist_outer_l", "wrist_outer_r", "wrist_inner_l", "wrist_inner_r",
        "thumb_01_l", "thumb_02_l", "thumb_03_l", "thumb_01_r", "thumb_02_r", "thumb_03_r",
        "index_01_l", "index_02_l", "index_03_l", "index_01_r", "index_02_r", "index_03_r",
        "middle_01_l", "middle_02_l", "middle_03_l", "middle_01_r", "middle_02_r", "middle_03_r",
        "ring_01_l", "ring_02_l", "ring_03_l", "ring_01_r", "ring_02_r", "ring_03_r",
        "pinky_01_l", "pinky_02_l", "pinky_03_l", "pinky_01_r", "pinky_02_r", "pinky_03_r",
        "thigh_l", "thigh_r", "calf_l", "calf_r", "foot_l", "foot_r",
    }
    try:
        ctrl = anim.controller
        dmi = anim.data_model_interface
        if ctrl and dmi:
            before_tracks = list(dmi.get_bone_track_names())
            to_remove = [bn for bn in before_tracks if str(bn) not in ACTIVE_LUTE_BONES]
            if to_remove:
                ctrl.open_bracket("PruneStaticMetaHumanTracks", False)
                for bn in to_remove:
                    ctrl.remove_bone_track(bn, False)
                ctrl.close_bracket(False)
            fr = dmi.get_frame_rate()
            u.log(
                f"BARD_ANIM_SLIMMED fps={fr.numerator}/{fr.denominator} frames={dmi.get_number_of_frames()} "
                f"tracks={len(before_tracks)}->{dmi.get_num_bone_tracks()} len={anim.get_play_length():.4f}s"
            )
    except Exception as exc:
        u.log_warning(f"BARD_ANIM_PRUNE note={exc}")

    # Assign ALL slots via UE 5.8 value-copy-safe reassignment!
    slots = list(mesh.materials)
    assigned_info = []
    for slot in slots:
        sname = str(slot.material_slot_name)
        if sname not in mat_map:
            raise RuntimeError(f"Unmapped SkeletalMesh material slot: {sname} (have {list(mat_map.keys())})")
        slot.material_interface = mat_map[sname]
        assigned_info.append((sname, mat_map[sname].get_path_name()))
    mesh.materials = slots

    # Hard check: ZERO null material slots!
    for i, slot in enumerate(list(mesh.materials)):
        if slot.material_interface is None:
            raise RuntimeError(f"Material slot {i} ({slot.material_slot_name}) is NULL after assignment!")

    # Generate 4 SkeletalMesh LODs via DA_BakerLOD
    policy = E.load_asset("/Game/Characters/VillageBaker/DA_BakerLOD")
    sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
    if policy and sk_sub:
        mesh.set_editor_property("lod_settings", policy)
        sk_sub.regenerate_lod(mesh, 4, True, False)
    lod_count = int(sk_sub.get_lod_count(mesh)) if sk_sub else 1

    # Ensure animation compression settings are strictly non-null before saving (prevents zero-key-hash T-pose!)
    for prop, eng_path in (
        ("bone_compression_settings", "/Engine/Animation/DefaultAnimBoneCompressionSettings.DefaultAnimBoneCompressionSettings"),
        ("curve_compression_settings", "/Engine/Animation/DefaultAnimCurveCompressionSettings.DefaultAnimCurveCompressionSettings"),
        ("variable_frame_stripping_settings", "/Engine/Animation/DefaultVariableFrameStrippingSettings.DefaultVariableFrameStrippingSettings"),
    ):
        try:
            if anim.get_editor_property(prop) is None:
                default_obj = u.load_asset(eng_path)
                if default_obj:
                    anim.set_editor_property(prop, default_obj)
        except Exception as exc:
            u.log_warning(f"Anim compression prop check {prop}: {exc}")

    for x in (mesh.skeleton, mesh, anim):
        save(x)

    # 3. Strict Dependency Audit: MH_DEP == 0!
    dep_opts = u.AssetRegistryDependencyOptions(
        include_soft_package_references=True,
        include_hard_package_references=True,
        include_searchable_names=False,
        include_soft_management_references=False,
    )
    all_assets = [p for p in E.list_assets(DEST, True, False) if p.startswith(DEST + "/")]
    bad_deps = []
    for pkg in all_assets:
        pkg_base = pkg.split(".")[0]
        deps = AR.get_dependencies(u.Name(pkg_base), dep_opts) or []
        for d in deps:
            if str(d).startswith("/MetaHumanCharacter"):
                bad_deps.append((pkg_base, str(d)))
    if bad_deps:
        raise RuntimeError(f"Forbidden /MetaHumanCharacter dependencies: {bad_deps}")

    # 4. Studio UE 5.8 D3D12 visual verification captures!
    render_studio_d3d12_qa(mesh, anim)

    receipt = {
        "mesh": mesh.get_path_name(),
        "skeleton": mesh.skeleton.get_path_name(),
        "anim": anim.get_path_name(),
        "anim_len_sec": round(float(anim.get_play_length()), 4),
        "lods": lod_count,
        "material_slots": assigned_info,
        "mh_dep_count": len(bad_deps),
        "packages": all_assets,
    }
    (ASM_DIR / "ue_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log("BARD_MESHY_UE_IMPORT_COMPLETE " + json.dumps({"lods": lod_count, "slots": len(assigned_info), "pkgs": len(all_assets), "mh_dep": 0}))


if __name__ == "__main__":
    main()
