"""Import unified Mountain Observatory Scientist — Option A Deep Indigo Astronomer Long Robe
(Meshy 7.1 Multi-View Long Robe + Verified 2K Hi-Res Candidate A Head + Bespoke Antique-Brass
Spectacles + 60fps A_Obs_Scientist_StandingIdle) headlessly into
/Game/ForestPathStudy/VillageRegion/MountainObservatory/Scientist/ AND capture live UE 5.8 D3D12
Substrate verification renders (Full Turnaround + Head 3-View + Collar/Belt/Skirt Anti-Clipping QA).

Zero Bard dependency, zero MetaHuman plugin dependency (MH_DEP == 0), 4 clean Substrate PBR materials, 4 LODs.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

SCI_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Scientist")
ASM_DIR = SCI_SRC / "RobeAAssembly"
OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/MountainObservatory/Scientist_RobeA_UE5")

DEST = "/Game/ForestPathStudy/VillageRegion/MountainObservatory/Scientist"
ENV_CUBE_PATH = "/Engine/MapTemplates/Sky/SunsetAmbientCubemap"

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
AR = u.AssetRegistryHelpers.get_asset_registry()


def save(obj):
    if not obj or not obj.get_path_name().startswith(DEST + "/") or not E.save_loaded_asset(obj, False):
        raise RuntimeError(f"Could not save Scientist package: {obj}")
    return obj


def import_tex(file_path: str, tex_name: str, kind: str, max_size: int):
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


def build_robe_a_material(robe_tex: dict):
    bc_ue = ASM_DIR / "Textures" / "T_Obs_Sci_RobeA_BC_UE.png"
    n_ue = ASM_DIR / "Textures" / "T_Obs_Sci_RobeA_N_UE.png"
    orm_ue = ASM_DIR / "Textures" / "T_Obs_Sci_RobeA_ORM_UE.png"
    if bc_ue.exists():
        robe_tex = dict(robe_tex, BC=str(bc_ue))
    if n_ue.exists():
        robe_tex = dict(robe_tex, N=str(n_ue))
    if orm_ue.exists():
        robe_tex = dict(robe_tex, ORM=str(orm_ue))

    mat_dir = DEST + "/Materials"
    mat_name = "M_Obs_Sci_RobeA"
    mat_path = f"{mat_dir}/{mat_name}"
    mat = E.load_asset(mat_path) if E.does_asset_exist(mat_path) else A.create_asset(mat_name, mat_dir, u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(mat)
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    # Two-sided strictly ensures the open front robe lapel hem & inner collar edges NEVER show hollow backfaces!
    mat.set_editor_property("two_sided", True)
    slab = L.create_material_expression(mat, u.MaterialExpressionSubstrateShadingModels)

    # Normal map pre-flipped to DirectX -Y in Python -> zero UE post-import async recompile error!
    t_bc = import_tex(robe_tex["BC"], "T_Obs_Sci_RobeA_BC", "BC", 2048)
    t_n = import_tex(robe_tex["N"], "T_Obs_Sci_RobeA_N", "N", 2048)
    t_orm = import_tex(robe_tex["ORM"], "T_Obs_Sci_RobeA_ORM", "ORM", 1024)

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


def build_head_material(head_tex: dict):
    bc_ue = ASM_DIR / "Textures" / "T_Obs_Sci_Head_BC_UE.png"
    n_ue = ASM_DIR / "Textures" / "T_Obs_Sci_Head_N_UE.png"
    orm_ue = ASM_DIR / "Textures" / "T_Obs_Sci_Head_ORM_UE.png"
    if bc_ue.exists():
        head_tex = dict(head_tex, BC=str(bc_ue))
    if n_ue.exists():
        head_tex = dict(head_tex, N=str(n_ue))
    if orm_ue.exists():
        head_tex = dict(head_tex, ORM=str(orm_ue))

    mat_dir = DEST + "/Materials"
    mat_name = "M_Obs_Sci_Head"
    mat_path = f"{mat_dir}/{mat_name}"
    mat = E.load_asset(mat_path) if E.does_asset_exist(mat_path) else A.create_asset(mat_name, mat_dir, u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(mat)
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    slab = L.create_material_expression(mat, u.MaterialExpressionSubstrateShadingModels)

    t_bc = import_tex(head_tex["BC"], "T_Obs_Sci_Head_BC", "BC", 2048)
    t_n = import_tex(head_tex["N"], "T_Obs_Sci_Head_N", "N", 1024)
    t_orm = import_tex(head_tex["ORM"], "T_Obs_Sci_Head_ORM", "ORM", 1024)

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
    c_spec.set_editor_property("r", 0.34)
    L.connect_material_expressions(c_spec, "", slab, "Specular")

    L.connect_material_property(slab, "", u.MaterialProperty.MP_FRONT_MATERIAL)
    L.recompile_material(mat)
    return save(mat)


def build_glasses_brass_material():
    mat_dir = DEST + "/Materials"
    mat_name = "M_Obs_Sci_Glasses"
    mat_path = f"{mat_dir}/{mat_name}"
    mat = E.load_asset(mat_path) if E.does_asset_exist(mat_path) else A.create_asset(mat_name, mat_dir, u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(mat)
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    slab = L.create_material_expression(mat, u.MaterialExpressionSubstrateShadingModels)

    c_col = L.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -300, 0)
    c_col.set_editor_property("constant", u.LinearColor(0.64, 0.49, 0.28, 1.0))
    L.connect_material_expressions(c_col, "", slab, "BaseColor")

    c_m = L.create_material_expression(mat, u.MaterialExpressionConstant, -300, 160)
    c_m.set_editor_property("r", 0.82)
    L.connect_material_expressions(c_m, "", slab, "Metallic")

    c_r = L.create_material_expression(mat, u.MaterialExpressionConstant, -300, 260)
    c_r.set_editor_property("r", 0.34)
    L.connect_material_expressions(c_r, "", slab, "Roughness")

    L.connect_material_property(slab, "", u.MaterialProperty.MP_FRONT_MATERIAL)
    L.recompile_material(mat)
    return save(mat)


def build_glasses_lens_material():
    mat_dir = DEST + "/Materials"
    mat_name = "M_Obs_Sci_Lens"
    mat_path = f"{mat_dir}/{mat_name}"
    mat = E.load_asset(mat_path) if E.does_asset_exist(mat_path) else A.create_asset(mat_name, mat_dir, u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(mat)
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("two_sided", True)
    try:
        mat.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE)
    except Exception:
        pass
    slab = L.create_material_expression(mat, u.MaterialExpressionSubstrateShadingModels)

    c_col = L.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -300, 0)
    c_col.set_editor_property("constant", u.LinearColor(0.95, 0.98, 1.0, 1.0))
    L.connect_material_expressions(c_col, "", slab, "BaseColor")

    c_r = L.create_material_expression(mat, u.MaterialExpressionConstant, -300, 160)
    c_r.set_editor_property("r", 0.03)
    L.connect_material_expressions(c_r, "", slab, "Roughness")

    c_s = L.create_material_expression(mat, u.MaterialExpressionConstant, -300, 240)
    c_s.set_editor_property("r", 0.85)
    L.connect_material_expressions(c_s, "", slab, "Specular")

    c_op = L.create_material_expression(mat, u.MaterialExpressionConstant, -300, 320)
    c_op.set_editor_property("r", 0.04)
    L.connect_material_expressions(c_op, "", slab, "Opacity")

    L.connect_material_property(slab, "", u.MaterialProperty.MP_FRONT_MATERIAL)
    L.recompile_material(mat)
    return save(mat)


def render_ue5_d3d12_qa(mesh: u.SkeletalMesh, anim: u.AnimSequence):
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

    # Neutral museum softbox studio lighting matching Option A studio gray backdrop!
    spawn_dir_light(-24.0, -122.0, 2.35, (1.00, 0.99, 0.97), True, 28.0)
    spawn_dir_light(-14.0, -56.0, 1.60, (0.96, 0.98, 1.00), False, 32.0)
    spawn_dir_light(-18.0, 14.0, 1.55, (0.98, 0.99, 1.00), False, 32.0)
    spawn_dir_light(-22.0, 88.0, 2.20, (0.98, 0.99, 1.00), False, 32.0)
    spawn_dir_light(-16.0, 148.0, 1.55, (0.96, 0.98, 1.00), False, 34.0)

    sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 380), u.Rotator(0, 0, 0))
    sc = sky.get_component_by_class(u.SkyLightComponent)
    sc.set_mobility(u.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", 1.32)
    env_cube = u.load_asset(ENV_CUBE_PATH)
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

    sci_actor = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    sci_comp = sci_actor.skeletal_mesh_component
    sci_comp.set_skeletal_mesh_asset(mesh)
    sci_comp.set_forced_lod(1)
    sci_comp.set_update_animation_in_editor(True)
    sci_comp.set_editor_property(
        "visibility_based_anim_tick_option",
        u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES,
    )
    sci_comp.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
    sci_comp.set_animation(anim)
    sci_comp.set_position(1.5, False)
    u.log(
        f"[SCI-ROBEA-ANIM] len={anim.get_play_length():.3f}s "
        f"hand_l={sci_comp.get_socket_location('hand_l')} foot_l={sci_comp.get_socket_location('foot_l')}"
    )

    bb = mesh.get_imported_bounds().box_extent
    bb_orig = mesh.get_imported_bounds().origin
    u.log(
        f"[SCI-ROBEA-BOUNDS] origin=({bb_orig.x:.2f},{bb_orig.y:.2f},{bb_orig.z:.2f}) "
        f"extent=({bb.x:.2f},{bb.y:.2f},{bb.z:.2f}) top_z={bb_orig.z + bb.z:.2f}cm"
    )

    rt_head = u.RenderingLibrary.create_render_target2d(world, 680, 760, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    rt_sq = u.RenderingLibrary.create_render_target2d(world, 720, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    rt_full = u.RenderingLibrary.create_render_target2d(world, 680, 1020, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)

    cap_actor = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 118, 166), u.Rotator(0, 0, 0))
    cap = cap_actor.capture_component2d
    cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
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

    # SK_Obs_Scientist faces +Y in UE!
    shots = [
        ("_warmup",         rt_head, u.Vector(   0.0, 108.0, 165.0), u.Vector(0.0, 2.0, 164.8), 20.0),
        ("bust_front",      rt_head, u.Vector(   0.0, 108.0, 165.0), u.Vector(0.0, 2.0, 164.8), 20.0),
        ("bust_34",         rt_head, u.Vector(  46.0,  98.0, 165.0), u.Vector(0.0, 2.0, 164.8), 20.0),
        ("bust_side",       rt_head, u.Vector(-108.0,   2.5, 165.0), u.Vector(0.0, 1.5, 164.8), 20.0),
        ("collar_front_cu", rt_sq,   u.Vector(  36.0,  90.0, 159.5), u.Vector(0.0, 2.0, 157.5), 25.0),
        ("collar_back_cu",  rt_sq,   u.Vector( -52.0, -84.0, 162.0), u.Vector(0.0, 0.0, 158.0), 25.0),
        ("belt_arms_cu",    rt_sq,   u.Vector(  36.0, 138.0, 102.0), u.Vector(0.0, 0.0, 100.0), 31.0),
        ("skirt_boots_cu",  rt_sq,   u.Vector(  46.0, 148.0,  44.0), u.Vector(0.0, 0.0,  42.0), 33.0),
        ("full_front",      rt_full, u.Vector(   0.0, 280.0,  94.0), u.Vector(0.0, 0.0,  90.0), 31.5),
        ("full_34",         rt_full, u.Vector( 138.0, 244.0,  94.0), u.Vector(0.0, 0.0,  90.0), 31.5),
        ("full_side",       rt_full, u.Vector(-278.0,   5.0,  94.0), u.Vector(0.0, 0.0,  90.0), 31.5),
        ("full_back",       rt_full, u.Vector(   0.0,-280.0,  94.0), u.Vector(0.0, 0.0,  90.0), 31.5),
    ]
    for sid, rt_use, cam_loc, cam_aim, fov in shots:
        cap.set_editor_property("texture_target", rt_use)
        cap_actor.set_actor_location_and_rotation(
            cam_loc, u.MathLibrary.find_look_at_rotation(cam_loc, cam_aim), False, True
        )
        cap.set_editor_property("fov_angle", fov)
        u.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(8):
            cap.capture_scene()
            time.sleep(0.025)
        if sid != "_warmup":
            u.RenderingLibrary.export_render_target(world, rt_use, str(OUT_DIR), f"{sid}.png")
            u.log(f"[SCI-ROBEA-UE5-QA] Rendered {sid}.png")


def main():
    asm_meta = json.loads((ASM_DIR / "scientist_robe_a_assembly.json").read_text(encoding="utf-8"))

    # 1. Clean stale SK_Obs_Scientist packages before fresh import
    for stale in ("A_Obs_Scientist_StandingIdle", "SK_Obs_Scientist", "SK_Obs_Scientist_Skeleton"):
        sp = f"{DEST}/{stale}"
        if E.does_asset_exist(sp):
            E.delete_asset(sp)

    # 2. Build 4 clean Substrate PBR materials (ZERO Bard material dependency!)
    mat_map: dict[str, u.MaterialInterface] = {
        "Obs_Sci_RobeA": build_robe_a_material(asm_meta["robe_textures"]),
        "Obs_Sci_Head": build_head_material(asm_meta["head_textures"]),
        "Obs_Sci_Glasses": build_glasses_brass_material(),
        "Obs_Sci_Lens": build_glasses_lens_material(),
    }

    # Pre-load UE5 default animation compression assets BEFORE FBX import (critical under -AssetGatherAll=false!)
    for engine_path in (
        "/Engine/Animation/DefaultAnimBoneCompressionSettings",
        "/Engine/Animation/DefaultAnimCurveCompressionSettings",
        "/Engine/Animation/DefaultVariableFrameStrippingSettings",
    ):
        u.load_asset(engine_path)

    # 3. Import unified SK_Obs_Scientist + 60fps A_Obs_Scientist_StandingIdle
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
    anim = E.load_asset(f"{DEST}/A_Obs_Scientist_StandingIdle")
    if not isinstance(mesh, u.SkeletalMesh) or not isinstance(anim, u.AnimSequence):
        raise RuntimeError(f"Failed importing SK_Obs_Scientist or anim: mesh={mesh} anim={anim}")

    slots = list(mesh.materials)
    assigned = 0
    for slot in slots:
        sname = str(slot.material_slot_name)
        if sname in mat_map:
            slot.material_interface = mat_map[sname]
            assigned += 1
        else:
            u.log_warning(f"[SCI-ROBEA-IMPORT] Unmatched material slot: {sname}")
    mesh.materials = slots
    u.log(f"[SCI-ROBEA-IMPORT] Assigned {assigned}/{len(slots)} material slots cleanly")

    for prop_name, engine_path in (
        ("bone_compression_settings", "/Engine/Animation/DefaultAnimBoneCompressionSettings"),
        ("curve_compression_settings", "/Engine/Animation/DefaultAnimCurveCompressionSettings"),
        ("variable_frame_stripping_settings", "/Engine/Animation/DefaultVariableFrameStrippingSettings"),
    ):
        asset_cfg = u.load_asset(engine_path)
        if asset_cfg:
            try:
                anim.set_editor_property(prop_name, asset_cfg)
            except Exception as exc:
                u.log_warning(f"[SCI-ANIM] Could not set {prop_name}: {exc}")

    # Generate 4 SkeletalMesh LODs via existing Baker LOD policy
    policy = E.load_asset("/Game/Characters/VillageBaker/DA_BakerLOD")
    sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
    if policy and sk_sub:
        mesh.set_editor_property("lod_settings", policy)
        sk_sub.regenerate_lod(mesh, 4, True, False)
    lod_count = int(sk_sub.get_lod_count(mesh)) if sk_sub else 1

    for x in (mesh.skeleton, mesh, anim):
        save(x)
    anim = E.load_asset(f"{DEST}/A_Obs_Scientist_StandingIdle") or anim

    # 4. Strict zero /MetaHumanCharacter dependency audit!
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
    ]
    bad_deps = []
    for pkg in check_pkgs:
        deps = AR.get_dependencies(u.Name(pkg), dep_opts) or []
        for d in deps:
            ds = str(d)
            if ds.startswith("/MetaHumanCharacter") or ds.startswith("/MetaHumanCoreTech"):
                bad_deps.append((pkg, ds))
    if bad_deps:
        raise RuntimeError(f"Forbidden MetaHuman plugin dependencies found: {bad_deps}")

    # 5. Live UE 5.8 D3D12 Studio Verification Capture!
    render_ue5_d3d12_qa(mesh, anim)

    receipt = {
        "skeletal_mesh": mesh.get_path_name(),
        "skeleton": mesh.skeleton.get_path_name(),
        "anim": anim.get_path_name(),
        "anim_len_sec": round(float(anim.get_play_length()), 4),
        "lods": lod_count,
        "material_slots_assigned": assigned,
        "mh_dep_count": len(bad_deps),
    }
    (ASM_DIR / "ue_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log("SCIENTIST_ROBEA_UE5_IMPORT_AND_QA_DONE " + json.dumps(receipt))


if __name__ == "__main__":
    main()
