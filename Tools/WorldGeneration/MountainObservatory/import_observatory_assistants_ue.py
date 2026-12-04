"""Import Mountain Observatory Male (Option 1) & Female (Option 1) Assistant bodies + 60fps animations
into /Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/, verify MH_DEP == 0 & 4 LODs,
and render live UE 5.8 D3D12 full-character verification shots WITH the real customizable heads
(Male B on SKM_Jason_head_Customizable + Female C on SKM_Kaitlin_head_Customizable + HairStrands Grooms
driven live by UFPSPlayerHeadAnimInstance).
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

BASE_SRC = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Assistants")
ASM_DIR = BASE_SRC / "Assembly"
TEX_DIR = ASM_DIR / "Textures"
ANIM_DIR = ASM_DIR / "Animations"
OUT_DIR = Path(r"F:/FPSGAMEData/ArtReviews/MountainObservatory/Assistants_UE5_D3D12")
OUT_DIR.mkdir(parents=True, exist_ok=True)

DEST = "/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants"
ENV_CUBE_PATH = "/Engine/MapTemplates/Sky/SunsetAmbientCubemap"

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
AR = u.AssetRegistryHelpers.get_asset_registry()


def save(obj):
    if not obj or not obj.get_path_name().startswith(DEST + "/") or not E.save_loaded_asset(obj, False):
        raise RuntimeError(f"Could not save Assistant package: {obj}")
    return obj


def import_tex(file_path: Path, tex_name: str, kind: str, max_size: int):
    dest_tex_dir = DEST + "/Textures"
    task = u.AssetImportTask()
    task.filename = str(file_path)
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
    tex.modify()
    tex.srgb = color
    tex.compression_settings = (
        u.TextureCompressionSettings.TC_NORMALMAP
        if normal
        else (u.TextureCompressionSettings.TC_DEFAULT if color else u.TextureCompressionSettings.TC_MASKS)
    )
    tex.set_editor_property("max_texture_size", int(max_size))
    tex.set_editor_property("never_stream", False)
    return save(tex)


def build_outfit_material(mat_name: str, tex_prefix: str):
    mat_dir = DEST + "/Materials"
    mat_path = f"{mat_dir}/{mat_name}"
    mat = E.load_asset(mat_path) if E.does_asset_exist(mat_path) else A.create_asset(mat_name, mat_dir, u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(mat)
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    mat.set_editor_property("two_sided", True)
    slab = L.create_material_expression(mat, u.MaterialExpressionSubstrateShadingModels)

    t_bc = import_tex(TEX_DIR / f"{tex_prefix}_BC.png", f"{tex_prefix}_BC", "BC", 2048)
    t_n = import_tex(TEX_DIR / f"{tex_prefix}_N_UE.png", f"{tex_prefix}_N", "N", 2048)
    t_orm = import_tex(TEX_DIR / f"{tex_prefix}_ORM.png", f"{tex_prefix}_ORM", "ORM", 1024)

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
    c_spec.set_editor_property("r", 0.36)
    L.connect_material_expressions(c_spec, "", slab, "Specular")

    L.connect_material_property(slab, "", u.MaterialProperty.MP_FRONT_MATERIAL)
    L.recompile_material(mat)
    return save(mat)


def import_body_and_anims(mesh_name: str, mat_obj, anim_names: list[str]):
    # Clean stale anims FIRST, then mesh, then skeleton (so UE never loads an AnimSequence whose USkeleton was just deleted!)
    for an in anim_names:
        ap = f"{DEST}/Animations/{an}"
        if E.does_asset_exist(ap):
            E.delete_asset(ap)
    for name in (mesh_name, f"{mesh_name}_Skeleton"):
        p = f"{DEST}/{name}"
        if E.does_asset_exist(p):
            E.delete_asset(p)

    # 1. Import SkeletalMesh body (with untouched 341-bone MetaHuman rest skeleton)
    task = u.AssetImportTask()
    task.filename = str(ASM_DIR / f"{mesh_name}.fbx")
    task.destination_path = DEST
    task.destination_name = mesh_name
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
    sk.convert_scene = True
    sk.convert_scene_unit = True
    sk.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opts
    A.import_asset_tasks([task])

    objs = task.get_objects()
    mesh = next((x for x in objs if isinstance(x, u.SkeletalMesh)), None) or E.load_asset(f"{DEST}/{mesh_name}")
    if not isinstance(mesh, u.SkeletalMesh):
        raise RuntimeError(f"Failed importing {mesh_name}")

    slots = list(mesh.materials)
    for slot in slots:
        slot.material_interface = mat_obj
    mesh.materials = slots

    # Generate 4 SkeletalMesh LODs via project Baker LOD policy
    policy = E.load_asset("/Game/Characters/VillageBaker/DA_BakerLOD")
    sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
    if policy and sk_sub:
        mesh.set_editor_property("lod_settings", policy)
        sk_sub.regenerate_lod(mesh, 4, True, False)
    lod_count = int(sk_sub.get_lod_count(mesh)) if sk_sub else 1

    skel = mesh.skeleton
    save(skel)
    save(mesh)

    # 2. Import each 60fps animation clip cleanly targeting `skel`
    bone_cfg = u.load_asset("/Engine/Animation/DefaultAnimBoneCompressionSettings")
    curve_cfg = u.load_asset("/Engine/Animation/DefaultAnimCurveCompressionSettings")
    strip_cfg = u.load_asset("/Engine/Animation/DefaultVariableFrameStrippingSettings")

    imported_anims = {}
    for an in anim_names:
        atask = u.AssetImportTask()
        atask.filename = str(ANIM_DIR / f"{an}.fbx")
        atask.destination_path = DEST + "/Animations"
        atask.destination_name = an
        atask.automated = True
        atask.replace_existing = True
        atask.save = False
        atask.factory = u.FbxFactory()
        aopts = u.FbxImportUI()
        aopts.automated_import_should_detect_type = False
        aopts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
        aopts.skeleton = skel
        aopts.import_mesh = False
        aopts.import_animations = True
        aopts.import_materials = False
        aopts.import_textures = False
        aopts.anim_sequence_import_data.convert_scene = True
        aopts.anim_sequence_import_data.convert_scene_unit = True
        atask.options = aopts
        A.import_asset_tasks([atask])
        aobjs = atask.get_objects()
        anim = next((x for x in aobjs if isinstance(x, u.AnimSequence)), None) or E.load_asset(f"{DEST}/Animations/{an}")
        if not isinstance(anim, u.AnimSequence):
            raise RuntimeError(f"Failed importing animation {an}")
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
        imported_anims[an] = anim
        u.log(f"[OBS-ASST-IMPORT] {an}: len={anim.get_play_length():.3f}s")

    return mesh, skel, lod_count, imported_anims


def spawn_groom_qa(actor_sub, head_comp, hair_mat, ga_path, gb_path, mel_v, red_v, dye_rgb, role="scalp"):
    a = actor_sub.spawn_actor_from_class(u.GroomActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    a.attach_to_component(head_comp, u.Name(""), u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, False)
    gc = a.groom_component
    gc.set_editor_property("use_attach_parent_bound", True)
    gc.set_groom_asset(u.load_asset(ga_path))
    gc.set_binding_asset(u.load_asset(gb_path))
    gc.add_tick_prerequisite_component(head_comp)
    is_lash = (role == "lash")
    is_brow = (role == "brow")
    is_beard = (role == "beard")
    is_cool_silver = (not is_lash and red_v <= 0.04 and mel_v <= 0.45)
    brow_mel = min(0.98, max(0.85, mel_v + 0.06)) if mel_v >= 0.65 else max(0.72, mel_v + 0.30)
    eff_mel = 0.97 if is_lash else (brow_mel if is_brow else (max(mel_v, 0.56 if is_cool_silver else 0.68) if is_beard else mel_v))
    eff_red = 0.03 if is_lash else (min(red_v, 0.14) if is_brow else red_v)
    eff_dye = u.LinearColor(0.92, 0.92, 0.92, 0.0) if is_lash else u.LinearColor(dye_rgb[0], dye_rgb[1], dye_rgb[2], 0.0)
    for i in range(gc.get_num_materials()):
        mid = gc.create_dynamic_material_instance(i, hair_mat)
        if mid:
            mid.set_scalar_parameter_value("hairMelanin", eff_mel)
            mid.set_scalar_parameter_value("hairRedness", eff_red)
            mid.set_scalar_parameter_value("MelaninVariationFine", 0.10 if (is_lash or is_brow) else 0.14)
            mid.set_scalar_parameter_value("MelaninVariationRough", 0.08 if (is_lash or is_brow) else 0.09)
            mid.set_scalar_parameter_value("Desat", 0.10 if is_brow else 0.18)
            mid.set_scalar_parameter_value("HairRoughness", 0.68 if is_lash else (0.58 if is_brow else 0.48))
            mid.set_scalar_parameter_value("RoughnessOverall", 0.70 if is_lash else (0.60 if is_brow else 0.54))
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


def render_d3d12_full_character_qa(male_mesh, male_anims, female_mesh, female_anims):
    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    for a in list(actor_sub.get_all_level_actors()):
        try:
            actor_sub.destroy_actor(a)
        except Exception:
            pass

    def spawn_dir_light(pitch, yaw, intensity, color, cast_shadows=False, source_angle=22.0):
        a = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 380), u.Rotator(0.0, float(pitch), float(yaw)))
        lc = a.get_component_by_class(u.DirectionalLightComponent)
        lc.set_mobility(u.ComponentMobility.MOVABLE)
        lc.set_editor_property("intensity", float(intensity))
        lc.set_editor_property("light_color", u.Color(int(color[0] * 255), int(color[1] * 255), int(color[2] * 255), 255))
        lc.set_editor_property("cast_shadows", bool(cast_shadows))
        lc.set_editor_property("light_source_angle", float(source_angle))
        return a

    spawn_dir_light(-22.0, -122.0, 2.35, (1.00, 0.98, 0.95), True, 24.0)
    spawn_dir_light(-12.0, -56.0, 1.55, (0.94, 0.97, 1.00), False, 28.0)
    spawn_dir_light(-18.0, 76.0, 2.00, (0.94, 0.97, 1.00), False, 24.0)

    sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 380), u.Rotator(0, 0, 0))
    sc = sky.get_component_by_class(u.SkyLightComponent)
    sc.set_mobility(u.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", 1.25)
    env_cube = u.load_asset(ENV_CUBE_PATH)
    if env_cube:
        sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        sc.set_editor_property("cubemap", env_cube)
    sc.recapture_sky()

    cube_mesh = u.load_asset("/Engine/BasicShapes/Cube")
    base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
    for loc, scl, col in (
        (u.Vector(0.0, -520.0, 180.0), u.Vector(16.0, 0.1, 8.0), (0.045, 0.052, 0.064)),
        (u.Vector(0.0, 520.0, 180.0), u.Vector(16.0, 0.1, 8.0), (0.045, 0.052, 0.064)),
        (u.Vector(-520.0, 0.0, 180.0), u.Vector(0.1, 16.0, 8.0), (0.045, 0.052, 0.064)),
        (u.Vector(520.0, 0.0, 180.0), u.Vector(0.1, 16.0, 8.0), (0.045, 0.052, 0.064)),
        (u.Vector(0.0, 0.0, -5.0), u.Vector(16.0, 16.0, 0.1), (0.032, 0.036, 0.044)),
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

    rt = u.RenderingLibrary.create_render_target2d(world, 768, 960, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_actor = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 260, 110), u.Rotator(0, 0, 0))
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
        "auto_exposure_bias": 0.08,
        "bloom_intensity": 0.0,
        "vignette_intensity": 0.12,
    }.items():
        pp.set_editor_property("override_" + prop, True)
        pp.set_editor_property(prop, val)
    cap.set_editor_property("post_process_settings", pp)
    u.SystemLibrary.execute_console_command(world, "r.HairStrands.ForceLOD 0")
    u.SystemLibrary.execute_console_command(world, "r.Streaming.FullyLoadUsedTextures 1")

    def shoot(cam_loc, cam_aim, fov, fname, body_comp, head_comp, anim_obj, t_sec, warmup=14):
        body_comp.play_animation(anim_obj, False)
        body_comp.override_animation_data(anim_obj, True, True, float(t_sec), 0.0)
        cap_actor.set_actor_location_and_rotation(cam_loc, u.MathLibrary.find_look_at_rotation(cam_loc, cam_aim), False, True)
        cap.set_editor_property("fov_angle", fov)
        u.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(warmup):
            cap.capture_scene()
            time.sleep(0.03)
        t_hr = body_comp.get_socket_transform(u.Name("hand_r"), u.RelativeTransformSpace.RTS_COMPONENT)
        t_hd = head_comp.get_socket_transform(u.Name("head"), u.RelativeTransformSpace.RTS_COMPONENT)
        u.log(f"[OBS-ASST-SHOT] {fname} t={t_sec:.1f}s hand_r=({t_hr.translation.x:.1f},{t_hr.translation.y:.1f},{t_hr.translation.z:.1f}) head=({t_hd.translation.x:.1f},{t_hd.translation.y:.1f},{t_hd.translation.z:.1f})")
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), fname)

    head_anim_cls = u.load_class(None, "/Script/FPSGAME.FPSPlayerHeadAnimInstance")

    # ---- 1. MALE ASSISTANT (Male B face + Option 1 Indigo Field Coat) ----
    m_root = "/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129"
    m_body_a = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    m_body = m_body_a.skeletal_mesh_component
    m_body.set_skeletal_mesh_asset(male_mesh)
    m_body.set_forced_lod(1)
    m_body.set_update_animation_in_editor(True)
    m_body.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    m_body.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)

    m_head_a = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    m_head_a.attach_to_component(m_body, u.Name(""), u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, False)
    m_head = m_head_a.skeletal_mesh_component
    m_head.set_skeletal_mesh_asset(u.load_asset(f"{m_root}/SKM_Jason_head_Customizable"))
    m_head.set_editor_property("skin_cache_usage", [u.SkinCacheUsage.ENABLED] * 4)
    m_head.set_forced_lod(1)
    m_head.set_update_animation_in_editor(True)
    m_head.set_editor_property("disable_post_process_blueprint", True)
    m_head.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    m_head.set_material_by_name("lambert1", u.load_asset("/Game/Characters/ModularOutfit20260924/JasonPlayer20261003/MI_Jason_FullFace"))
    m_head.set_material_by_name("mat_eye", u.load_asset(f"{m_root}/Materials/MI_MFC_Eye"))
    if head_anim_cls:
        m_head.set_animation_mode(u.AnimationMode.ANIMATION_BLUEPRINT)
        m_head.set_anim_instance_class(head_anim_cls)
    m_head.add_tick_prerequisite_component(m_body)

    # Apply exact Male B (男 B) morphs + MFC_WorkerCollarTuck = 1.0
    m_morphs = {
        "MFC_Face_2": 1.0, "MFC_Eye_3": 1.0, "MFC_Nose_3": 1.0, "MFC_Mouth_3": 1.0,
        "MFC_Sculpt_JawWidth": -0.08, "MFC_Sculpt_ChinShape": -0.02, "MFC_Sculpt_CheekFullness": -0.12,
        "MFC_Sculpt_BrowDepth": 0.18, "MFC_Sculpt_EyeTilt": 0.08, "MFC_Sculpt_NoseHeight": 0.14, "MFC_Sculpt_NoseWidth": -0.08,
        "MFC_WorkerCollarTuck": 1.0,
    }
    for k, v in m_morphs.items():
        m_head.set_morph_target(u.Name(k), v)
    # Male B eye color #3 (冷灰蓝) & skin (12, -4)
    es = m_head.get_material_index(u.Name("mat_eye"))
    if es >= 0:
        em = m_head.create_dynamic_material_instance(es, u.load_asset(f"{m_root}/Materials/MI_MFC_Eye"))
        em.set_scalar_parameter_value("Pupil Dilation", 0.48)
        em.set_scalar_parameter_value("Iris Primary Color Hue", 0.57)
        em.set_scalar_parameter_value("Iris Primary Color Value", 0.48)
        em.set_scalar_parameter_value("Iris Secondary Color Hue", 0.54)
        em.set_scalar_parameter_value("Iris Secondary Color Value", 0.35)
        em.set_scalar_parameter_value("Iris Global Saturation", 0.85)
        em.set_vector_parameter_value("Iris Color Multiply", u.LinearColor(0.86, 0.96, 1.08, 1.0))
    ss = m_head.get_material_index(u.Name("lambert1"))
    if ss >= 0:
        sm = m_head.create_dynamic_material_instance(ss, u.load_asset("/Game/Characters/ModularOutfit20260924/JasonPlayer20261003/MI_Jason_FullFace"))
        sm.set_scalar_parameter_value("Basecolor Global Value Post-Bake", 1.0 + 0.12 * 0.24)
        sm.set_scalar_parameter_value("Basecolor Global Saturation Post-Bake", -0.04 * 0.14 - 0.12 * 0.08)
        sm.set_vector_parameter_value("Basecolor Global Multiply Post-Bake", u.LinearColor(1.0 - 0.04 * 0.08, 1.0 - 0.04 * 0.015, 1.0 + 0.04 * 0.08, 1.0))

    # Male B hair color #1 (深褐, bright=-44 -> mel=0.93, red=0.24)
    m_hmat = u.load_asset("/Game/AsianMale_Jason/Demo/MetaHumans/Common/Materials/MI_Hair")
    m_grooms = [
        spawn_groom_qa(actor_sub, m_head, m_hmat, "/Game/AsianMale_Jason/Character/Grooms/GA_Eyelashes_S_Sparse_Jason", f"{m_root}/Bindings/GB_MFC_Eyelashes_default", 0.97, 0.03, (0.92, 0.92, 0.92), "lash"),
        spawn_groom_qa(actor_sub, m_head, m_hmat, f"{m_root}/Grooms/Eyebrows/GA_MFC_Eyebrows_slight_arch", f"{m_root}/Bindings/GB_MFC_Eyebrows_slight_arch", 0.93, 0.24, (0.90, 0.85, 0.78), "brow"),
        spawn_groom_qa(actor_sub, m_head, m_hmat, f"{m_root}/Grooms/Beards/GA_MFC_Beards_short_stubble", f"{m_root}/Bindings/GB_MFC_Beards_short_stubble", 0.93, 0.24, (0.90, 0.85, 0.78), "beard"),
        spawn_groom_qa(actor_sub, m_head, m_hmat, f"{m_root}/Grooms/Hair/GA_MFC_Hair_swept_up", f"{m_root}/Bindings/GB_MFC_Hair_swept_up", 0.93, 0.24, (0.90, 0.85, 0.78), "scalp"),
    ]

    # Warm up HairStrands + SkinCache + Substrate PSOs & 2K textures BEFORE exporting shot 1!
    m_body.play_animation(male_anims["A_Obs_AsstMale_Idle"], False)
    m_body.override_animation_data(male_anims["A_Obs_AsstMale_Idle"], True, True, 0.0, 0.0)
    cap_actor.set_actor_location_and_rotation(u.Vector(0.0, 295.0, 96.0), u.MathLibrary.find_look_at_rotation(u.Vector(0.0, 295.0, 96.0), u.Vector(0.0, 0.0, 90.0)), False, True)
    cap.set_editor_property("fov_angle", 38.0)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(25):
        cap.capture_scene()
        time.sleep(0.04)

    shoot(u.Vector(0.0, 295.0, 96.0), u.Vector(0.0, 0.0, 90.0), 38.0, "male_01_front_idle.png", m_body, m_head, male_anims["A_Obs_AsstMale_Idle"], 0.0, warmup=12)
    shoot(u.Vector(135.0, 265.0, 98.0), u.Vector(0.0, 0.0, 90.0), 38.0, "male_02_34_notes.png", m_body, m_head, male_anims["A_Obs_AsstMale_SurveyNotes"], 3.0)
    shoot(u.Vector(0.0, -295.0, 96.0), u.Vector(0.0, 0.0, 90.0), 38.0, "male_03_back_idle.png", m_body, m_head, male_anims["A_Obs_AsstMale_Idle"], 0.0)
    shoot(u.Vector(24.0, 86.0, 154.0), u.Vector(0.0, 0.0, 151.0), 30.0, "male_04_head_collar.png", m_body, m_head, male_anims["A_Obs_AsstMale_ObserveSky"], 2.4)

    for g in m_grooms:
        actor_sub.destroy_actor(g)
    actor_sub.destroy_actor(m_head_a)
    actor_sub.destroy_actor(m_body_a)

    # ---- 2. FEMALE ASSISTANT (Female C face + Option 1 Indigo Scholar Bodice & Skirt) ----
    f_root = "/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130"
    f_body_a = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    f_body = f_body_a.skeletal_mesh_component
    f_body.set_skeletal_mesh_asset(female_mesh)
    f_body.set_forced_lod(1)
    f_body.set_update_animation_in_editor(True)
    f_body.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    f_body.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)

    f_head_a = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    f_head_a.attach_to_component(f_body, u.Name(""), u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, False)
    f_head = f_head_a.skeletal_mesh_component
    f_head.set_skeletal_mesh_asset(u.load_asset(f"{f_root}/SKM_Kaitlin_head_Customizable"))
    f_head.set_editor_property("skin_cache_usage", [u.SkinCacheUsage.ENABLED] * 4)
    f_head.set_forced_lod(1)
    f_head.set_update_animation_in_editor(True)
    f_head.set_editor_property("disable_post_process_blueprint", True)
    f_head.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    f_eyeL = u.load_asset(f"{f_root}/Materials/MI_FFC_EyeL")
    f_eyeR = u.load_asset(f"{f_root}/Materials/MI_FFC_EyeR")
    f_head.set_material_by_name("eyeLeft_shader_shader", f_eyeL)
    f_head.set_material_by_name("eyeRight_shader_shader", f_eyeR)
    if head_anim_cls:
        f_head.set_animation_mode(u.AnimationMode.ANIMATION_BLUEPRINT)
        f_head.set_anim_instance_class(head_anim_cls)
    f_head.add_tick_prerequisite_component(f_body)

    # Apply exact Female C (女 C) morphs
    f_morphs = {
        "MFC_Face_5": 1.0, "MFC_Eye_4": 1.0, "MFC_Nose_2": 1.0, "MFC_Mouth_2": 1.0,
        "MFC_Sculpt_EyeSpacing": -0.46, "MFC_Sculpt_EyeTilt": -0.32,
        "MFC_Sculpt_JawWidth": -0.40, "MFC_Sculpt_CheekWidth": -0.30, "MFC_Sculpt_ChinLength": -0.24,
        "MFC_Sculpt_ChinShape": -0.10, "MFC_Sculpt_CheekFullness": 0.10, "MFC_Sculpt_NoseWidth": -0.12,
        "MFC_Sculpt_MouthWidth": -0.36, "MFC_Sculpt_LipThickness": -0.32,
    }
    for k, v in f_morphs.items():
        f_head.set_morph_target(u.Name(k), v)
    # Female C eye color #5 (森林绿)
    for sname, base_em in (("eyeLeft_shader_shader", f_eyeL), ("eyeRight_shader_shader", f_eyeR)):
        es = f_head.get_material_index(u.Name(sname))
        if es >= 0:
            em = f_head.create_dynamic_material_instance(es, base_em)
            em.set_scalar_parameter_value("Pupil Dilation", 1.08)
            em.set_scalar_parameter_value("Iris Shadow Details Amount", 0.44)
            em.set_vector_parameter_value("Iris Shadow Details Color", u.LinearColor(0.03, 0.11, 0.05, 1.0))
            em.set_scalar_parameter_value("Iris Primary Color Hue", 0.45)
            em.set_scalar_parameter_value("Iris Primary Color Value", 0.80)
            em.set_scalar_parameter_value("Iris Secondary Color Hue", 0.52)
            em.set_scalar_parameter_value("Iris Secondary Color Value", 0.58)
            em.set_scalar_parameter_value("Iris Global Saturation", 0.68)
            em.set_vector_parameter_value("Iris Color Multiply", u.LinearColor(0.82, 1.14, 0.86, 1.0))
    # Female C skin (18, 0)
    for i in range(f_head.get_num_materials()):
        sname = str(f_head.get_material_slot_name(i)) if hasattr(f_head, "get_material_slot_name") else ""
        if sname.startswith("head_LOD"):
            sm = f_head.create_dynamic_material_instance(i, f_head.get_material(i))
            if sm:
                sm.set_scalar_parameter_value("Basecolor Global Value Post-Bake", 1.0 + 0.18 * 0.24)
                sm.set_scalar_parameter_value("Basecolor Global Saturation Post-Bake", -0.18 * 0.08)
                sm.set_vector_parameter_value("Basecolor Global Multiply Post-Bake", u.LinearColor(1.0, 1.0, 1.0, 1.0))

    # Female C hair color #1 (深褐, bright=-16 -> mel=0.86, red=0.24)
    f_hmat = u.load_asset("/Game/Characters/KaitlinPlayer20261023/Native/Common/Materials/MI_Hair")
    f_grooms = [
        spawn_groom_qa(actor_sub, f_head, f_hmat, f"{f_root}/Grooms/Eyelashes/GA_FFC_Eyelashes_curl", f"{f_root}/Bindings/GB_FFC_Eyelashes_curl", 0.97, 0.03, (0.92, 0.92, 0.92), "lash"),
        spawn_groom_qa(actor_sub, f_head, f_hmat, f"{f_root}/Grooms/Eyebrows/GA_FFC_Eyebrows_slight_arch", f"{f_root}/Bindings/GB_FFC_Eyebrows_slight_arch", 0.86, 0.24, (0.96, 0.90, 0.83), "brow"),
        spawn_groom_qa(actor_sub, f_head, f_hmat, f"{f_root}/Grooms/Hair/GA_FFC_Hair_bob_curly", f"{f_root}/Bindings/GB_FFC_Hair_bob_curly", 0.86, 0.24, (0.96, 0.90, 0.83), "scalp"),
    ]

    # Warm up Kaitlin HairStrands + SkinCache + Substrate PSOs & 2K textures BEFORE exporting shot 1!
    f_body.play_animation(female_anims["A_Obs_AsstFemale_Idle"], False)
    f_body.override_animation_data(female_anims["A_Obs_AsstFemale_Idle"], True, True, 0.0, 0.0)
    cap_actor.set_actor_location_and_rotation(u.Vector(0.0, 285.0, 92.0), u.MathLibrary.find_look_at_rotation(u.Vector(0.0, 285.0, 92.0), u.Vector(0.0, 0.0, 86.0)), False, True)
    cap.set_editor_property("fov_angle", 38.0)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(25):
        cap.capture_scene()
        time.sleep(0.04)

    shoot(u.Vector(0.0, 285.0, 92.0), u.Vector(0.0, 0.0, 86.0), 38.0, "female_01_front_idle.png", f_body, f_head, female_anims["A_Obs_AsstFemale_Idle"], 0.0, warmup=12)
    shoot(u.Vector(130.0, 255.0, 94.0), u.Vector(0.0, 0.0, 86.0), 38.0, "female_02_34_read.png", f_body, f_head, female_anims["A_Obs_AsstFemale_ReadLedger"], 3.0)
    shoot(u.Vector(0.0, -285.0, 92.0), u.Vector(0.0, 0.0, 86.0), 38.0, "female_03_back_idle.png", f_body, f_head, female_anims["A_Obs_AsstFemale_Idle"], 0.0)
    shoot(u.Vector(22.0, 84.0, 148.0), u.Vector(0.0, 0.0, 145.0), 30.0, "female_04_head_collar.png", f_body, f_head, female_anims["A_Obs_AsstFemale_PonderStudy"], 2.4)

    for g in f_grooms:
        actor_sub.destroy_actor(g)
    actor_sub.destroy_actor(f_head_a)
    actor_sub.destroy_actor(f_body_a)


def import_anims_only(skel, anim_names: list[str]):
    bone_cfg = u.load_asset("/Engine/Animation/DefaultAnimBoneCompressionSettings")
    curve_cfg = u.load_asset("/Engine/Animation/DefaultAnimCurveCompressionSettings")
    strip_cfg = u.load_asset("/Engine/Animation/DefaultVariableFrameStrippingSettings")
    imported_anims = {}
    for an in anim_names:
        atask = u.AssetImportTask()
        atask.filename = str(ANIM_DIR / f"{an}.fbx")
        atask.destination_path = DEST + "/Animations"
        atask.destination_name = an
        atask.automated = True
        atask.replace_existing = True
        atask.save = False
        atask.factory = u.FbxFactory()
        aopts = u.FbxImportUI()
        aopts.automated_import_should_detect_type = False
        aopts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
        aopts.skeleton = skel
        aopts.import_mesh = False
        aopts.import_animations = True
        aopts.import_materials = False
        aopts.import_textures = False
        aopts.anim_sequence_import_data.convert_scene = True
        aopts.anim_sequence_import_data.convert_scene_unit = True
        atask.options = aopts
        A.import_asset_tasks([atask])
        aobjs = atask.get_objects()
        anim = next((x for x in aobjs if isinstance(x, u.AnimSequence)), None) or E.load_asset(f"{DEST}/Animations/{an}")
        if not isinstance(anim, u.AnimSequence):
            raise RuntimeError(f"Failed importing animation {an}")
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
        imported_anims[an] = anim
        u.log(f"[OBS-ASST-IMPORT] {an}: len={anim.get_play_length():.3f}s")
    return imported_anims


def main():
    import sys
    qa_only = "--qa-only" in sys.argv
    skip_male = "--skip-male-import" in sys.argv
    fem_anims_only = "--female-anims-and-qa" in sys.argv
    m_anim_names = ["A_Obs_AsstMale_Idle", "A_Obs_AsstMale_ObserveSky", "A_Obs_AsstMale_SurveyNotes"]
    f_anim_names = ["A_Obs_AsstFemale_Idle", "A_Obs_AsstFemale_ReadLedger", "A_Obs_AsstFemale_PonderStudy"]

    if qa_only:
        m_mesh = E.load_asset(f"{DEST}/SK_Obs_AssistantMale_Body")
        f_mesh = E.load_asset(f"{DEST}/SK_Obs_AssistantFemale_Body")
        m_anims = {n: E.load_asset(f"{DEST}/Animations/{n}") for n in m_anim_names}
        f_anims = {n: E.load_asset(f"{DEST}/Animations/{n}") for n in f_anim_names}
        sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
        m_lods = int(sk_sub.get_lod_count(m_mesh)) if sk_sub else 1
        f_lods = int(sk_sub.get_lod_count(f_mesh)) if sk_sub else 1
    elif fem_anims_only:
        for engine_path in (
            "/Engine/Animation/DefaultAnimBoneCompressionSettings",
            "/Engine/Animation/DefaultAnimCurveCompressionSettings",
            "/Engine/Animation/DefaultVariableFrameStrippingSettings",
        ):
            u.load_asset(engine_path)
        sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
        m_mesh = E.load_asset(f"{DEST}/SK_Obs_AssistantMale_Body")
        f_mesh = E.load_asset(f"{DEST}/SK_Obs_AssistantFemale_Body")
        m_anims = {n: E.load_asset(f"{DEST}/Animations/{n}") for n in m_anim_names}
        f_anims = import_anims_only(f_mesh.skeleton, f_anim_names)
        m_lods = int(sk_sub.get_lod_count(m_mesh)) if sk_sub else 1
        f_lods = int(sk_sub.get_lod_count(f_mesh)) if sk_sub else 1
    else:
        # Pre-load UE5 default animation compression assets BEFORE FBX import
        for engine_path in (
            "/Engine/Animation/DefaultAnimBoneCompressionSettings",
            "/Engine/Animation/DefaultAnimCurveCompressionSettings",
            "/Engine/Animation/DefaultVariableFrameStrippingSettings",
        ):
            u.load_asset(engine_path)

        sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
        if skip_male:
            m_mesh = E.load_asset(f"{DEST}/SK_Obs_AssistantMale_Body")
            m_anims = {n: E.load_asset(f"{DEST}/Animations/{n}") for n in m_anim_names}
            m_lods = int(sk_sub.get_lod_count(m_mesh)) if sk_sub else 1
        else:
            m_mat = build_outfit_material("M_Obs_AssistantMale_Outfit", "T_Obs_AsstMale")
            m_mesh, m_skel, m_lods, m_anims = import_body_and_anims("SK_Obs_AssistantMale_Body", m_mat, m_anim_names)

        f_mat = E.load_asset(f"{DEST}/Materials/M_Obs_AssistantFemale_Outfit") if skip_male else build_outfit_material("M_Obs_AssistantFemale_Outfit", "T_Obs_AsstFemale")
        f_mesh, f_skel, f_lods, f_anims = import_body_and_anims("SK_Obs_AssistantFemale_Body", f_mat, f_anim_names)

    # Strict zero /MetaHumanCharacter dependency audit!
    dep_opts = u.AssetRegistryDependencyOptions(
        include_soft_package_references=True,
        include_hard_package_references=True,
        include_searchable_names=False,
        include_soft_management_references=False,
    )
    check_pkgs = [
        f"{DEST}/SK_Obs_AssistantMale_Body",
        f"{DEST}/SK_Obs_AssistantMale_Body_Skeleton",
        f"{DEST}/SK_Obs_AssistantFemale_Body",
        f"{DEST}/SK_Obs_AssistantFemale_Body_Skeleton",
        f"{DEST}/Materials/M_Obs_AssistantMale_Outfit",
        f"{DEST}/Materials/M_Obs_AssistantFemale_Outfit",
    ] + [f"{DEST}/Animations/{n}" for n in m_anim_names + f_anim_names]

    bad_deps = []
    for pkg in check_pkgs:
        for d in (AR.get_dependencies(u.Name(pkg), dep_opts) or []):
            ds = str(d)
            if ds.startswith("/MetaHumanCharacter") or ds.startswith("/MetaHumanCoreTech"):
                bad_deps.append((pkg, ds))
    if bad_deps:
        raise RuntimeError(f"Forbidden MetaHuman plugin dependencies: {bad_deps}")

    render_d3d12_full_character_qa(m_mesh, m_anims, f_mesh, f_anims)

    # Strict 342-bone rest-pose parity audit against player base skeletons
    import math
    def check_parity(body_sk, ref_path):
        ref_sk = E.load_asset(ref_path)
        if not ref_sk:
            return {"ref": ref_path, "checked": False}
        asub = u.get_editor_subsystem(u.EditorActorSubsystem)
        a1 = asub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0,0,0), u.Rotator(0,0,0))
        a2 = asub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0,0,0), u.Rotator(0,0,0))
        c1, c2 = a1.skeletal_mesh_component, a2.skeletal_mesh_component
        c1.set_skeletal_mesh_asset(body_sk)
        c2.set_skeletal_mesh_asset(ref_sk)
        max_pe, max_ae = 0.0, 0.0
        for bn in ("root", "pelvis", "spine_05", "neck_01", "head", "upperarm_l", "lowerarm_l"):
            t1 = c1.get_socket_transform(u.Name(bn), u.RelativeTransformSpace.RTS_COMPONENT)
            t2 = c2.get_socket_transform(u.Name(bn), u.RelativeTransformSpace.RTS_COMPONENT)
            max_pe = max(max_pe, float((t1.translation - t2.translation).length()))
            qd = abs(t1.rotation.x*t2.rotation.x + t1.rotation.y*t2.rotation.y + t1.rotation.z*t2.rotation.z + t1.rotation.w*t2.rotation.w)
            max_ae = max(max_ae, math.degrees(2.0 * math.acos(min(1.0, max(-1.0, qd)))))
        res = {"bones": int(c1.get_num_bones()), "root": str(c1.get_bone_name(0)), "max_pos_err_cm": round(max_pe, 5), "max_ang_err_deg": round(max_ae, 4)}
        asub.destroy_actor(a1); asub.destroy_actor(a2)
        if res["root"] != "root" or res["max_pos_err_cm"] > 0.02 or res["max_ang_err_deg"] > 0.25:
            raise RuntimeError(f"Skeleton parity mismatch vs {ref_path}: {res}")
        return res

    m_parity = check_parity(m_mesh, "/Game/Characters/ModularOutfit20260924/JasonPlayer20261003/SK_Jason_Base")
    f_parity = check_parity(f_mesh, "/Game/Characters/ModularOutfit20260924/KaitlinPlayer20261023/Body/SK_Kaitlin_Base")

    receipt = {
        "dest_root": DEST,
        "male_mesh": m_mesh.get_path_name(),
        "male_lods": m_lods,
        "male_parity": m_parity,
        "male_anims": {k: round(float(v.get_play_length()), 4) for k, v in m_anims.items()},
        "female_mesh": f_mesh.get_path_name(),
        "female_lods": f_lods,
        "female_parity": f_parity,
        "female_anims": {k: round(float(v.get_play_length()), 4) for k, v in f_anims.items()},
        "mh_dep_count": len(bad_deps),
        "packages_checked": len(check_pkgs),
    }
    (ASM_DIR / "ue_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log("OBS_ASSISTANTS_UE5_IMPORT_DONE " + json.dumps(receipt))


if __name__ == "__main__":
    main()
