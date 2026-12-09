"""Import SK_VillageChef_R1 into UE 5.8 via GeometryScript (native Jason StrongTall R4 skeleton,
Substrate skeletal materials, never_stream=False textures, R4_* corrective morphs, ABP_Chef_R4_Correctives,
4 skeletal LODs via DA_ChefLOD) AND immediately render real UE 5.8 D3D12 QA verification views
in the live A_Smith_StandingBreath pose!

Run via isolated UE 5.8 commandlet:
  UnrealEditor-Cmd.exe D:\FPS3D\FPSGAME\FPSGAME.uproject /Engine/Maps/Entry -run=pythonscript ^
    -script=D:\FPS3D\FPSGAME\Tools\VillageChef\import_chef_ue.py ^
    -unattended -nop4 -nosound -nosplash -RenderOffscreen -AllowCommandletRendering -d3d12 ^
    -Multiprocess -NoAssetRegistryCacheWrite -LocalDataCachePath=... -ZenDataPath=... ^
    -ini:Engine:[/Script/Engine.RendererSettings]:r.VirtualTextures=False ^
    -ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False ^
    -ini:Engine:[/Script/UnrealMCP.UnrealMCPSettings]:bAutoStartServer=False
"""
import gzip
import json
from pathlib import Path
import time

import unreal as u

PROJECT = Path("D:/FPS3D/FPSGAME")
SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/NPC/VillageChefNPC20261207")
TEX_DIR = SRC_ROOT / "Textures"
ASM_DIR = SRC_ROOT / "AssemblyR1"
RECEIPT_DIR = Path("F:/FPSGAMEData/ArtProduction/VillageChefNPC20261207")
QA_DIR = Path("F:/FPSGAMEData/ArtReviews/VillageChefNPC20261207/d3d12_frames")
DEST = "/Game/Characters/VillageChefNPC20261207"
BREATH_ANIM = "/Game/Characters/VillageBlacksmithNPC20261118/Animations/A_Smith_StandingBreath"
ENV_CUBE = "/Game/UI/GunsmithWorkbench/T_StudioEnvironment"

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
G = u.GeometryScript_AssetUtils
B = u.GeometryScript_BoneWeights

# Dielectric specular levels tuned for UE 5.8 Substrate (matches VillageBaker surface_response.py)
SPECULAR = {
    "M_VillageChef_FaceHair_0": 0.34,
    "M_VillageChef_Neck": 0.34,
    "M_Chef_Skin": 0.34,
    "M_Chef_NativeNeck": 0.34,
    "M_Chef_Coat": 0.28,
    "M_Chef_Cuff": 0.28,
    "M_Chef_Trim": 0.28,
    "M_Chef_Neckerchief": 0.30,
    "M_Chef_Apron": 0.28,
    "M_Chef_Sash": 0.28,
    "M_Chef_Towel": 0.28,
    "M_Chef_Pants": 0.28,
    "M_Chef_Thread": 0.30,
    "M_Chef_Button": 0.50,
    "M_Chef_Boot": 0.42,
    "M_Chef_Sole": 0.32,
}

owned = []
pngs = {p.stem: p for p in TEX_DIR.glob("*.png")}
textures = {}


def save(obj):
    if not obj or not obj.get_path_name().startswith(DEST + "/") or not E.save_loaded_asset(obj, False):
        raise RuntimeError(f"Could not save chef package {obj}")
    pkg = obj.get_path_name().split(".")[0]
    if pkg not in owned:
        owned.append(pkg)
    return obj


def import_texture(name, kind):
    if name in textures:
        return textures[name]
    dest = DEST + "/Textures"
    asset_path = dest + "/" + name
    # Always re-import fresh from disk so edited ear/cloth textures take effect immediately!
    task = u.AssetImportTask()
    task.filename = str(pngs[name])
    task.destination_path = dest
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.factory = u.TextureFactory()
    A.import_asset_tasks([task])
    obj = E.load_asset(asset_path)
    if not obj:
        raise RuntimeError(f"Texture import failed: {name} from {pngs.get(name)}")

    color = kind == "BC"
    normal = kind == "N"
    comp = u.TextureCompressionSettings
    obj.set_editor_property(
        "compression_settings",
        comp.TC_DEFAULT if color else comp.TC_NORMALMAP if normal else comp.TC_MASKS,
    )
    obj.set_editor_property("srgb", color)
    # Hard workflow gate: NEVER pin VRAM with never_stream=True!
    obj.set_editor_property("never_stream", False)
    obj.set_editor_property(
        "lod_group",
        u.TextureGroup.TEXTUREGROUP_CHARACTER_NORMAL_MAP if normal else u.TextureGroup.TEXTUREGROUP_CHARACTER,
    )
    if normal:
        obj.set_editor_property("flip_green_channel", True)
    textures[name] = save(obj)
    return obj


def build_material(name):
    dest = DEST + "/Materials"
    path = dest + "/" + name
    mat = E.load_asset(path) if E.does_asset_exist(path) else None
    mat = mat or A.create_asset(name, dest, u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(mat)
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    slab = L.create_material_expression(mat, u.MaterialExpressionSubstrateShadingModels, 0, 0)

    if name == "M_VillageChef_FaceHair_0":
        maps = {ch: f"T_Chef_Head_0_{ch}" for ch in ("BC", "N", "R", "M") if f"T_Chef_Head_0_{ch}" in pngs}
    elif name == "M_VillageChef_Neck":
        maps = {"BC": "T_Chef_Neck_BC", "N": "T_Chef_NativeNeck_N", "ORM": "T_Chef_NativeNeck_ORM"}
    else:
        slot = name[len("M_Chef_"):]
        maps = {ch: f"T_Chef_{slot}_{ch}" for ch in ("BC", "N", "ORM")}

    for i, (kind, filename) in enumerate(maps.items()):
        sample = L.create_material_expression(mat, u.MaterialExpressionTextureSample, -560, i * 240)
        sample.texture = import_texture(filename, kind)
        st = u.MaterialSamplerType
        sample.sampler_type = (
            st.SAMPLERTYPE_COLOR if kind == "BC" else st.SAMPLERTYPE_NORMAL if kind == "N" else st.SAMPLERTYPE_MASKS
        )
        pins = {
            "BC": [("RGB", "BaseColor")],
            "N": [("RGB", "Normal")],
            "ORM": [("G", "Roughness"), ("B", "Metallic")],
            "M": [("R", "Metallic")],
            "R": [("R", "Roughness")],
        }[kind]
        if kind == "ORM":
            L.connect_material_property(sample, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
        for ch, pin in pins:
            if not L.connect_material_expressions(sample, ch, slab, pin):
                raise RuntimeError(f"Cannot bind {filename}.{ch} -> {pin} on {name}")

    spec_val = SPECULAR.get(name, 0.30)
    cnode = L.create_material_expression(mat, u.MaterialExpressionConstant, -265, -170)
    cnode.set_editor_property("desc", "Chef dielectric specular")
    cnode.set_editor_property("r", float(spec_val))
    if not L.connect_material_expressions(cnode, "", slab, "Specular"):
        raise RuntimeError(f"Cannot set Specular on {name}")

    if not L.connect_material_property(slab, "", u.MaterialProperty.MP_FRONT_MATERIAL):
        raise RuntimeError(f"Cannot bind Substrate front material on {name}")
    L.recompile_material(mat)
    return save(mat)


def build_skeletal_mesh(data, r4, materials):
    lod = u.GeometryScriptMeshReadLOD()
    ref, status = G.copy_mesh_from_skeletal_mesh(r4, u.DynamicMesh(), u.GeometryScriptCopyMeshFromAssetOptions(), lod)
    if status != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError("Failed reading native Jason R4 reference pose")

    dm = u.DynamicMesh()
    points = [u.Vector(*v) for v in data.pop("p")]
    buffers = u.GeometryScriptSimpleMeshBuffers(
        vertices=points,
        normals=[u.Vector(*n) for n in data.pop("n")],
        uv0=[u.Vector2D(*uv) for uv in data.pop("uv")],
        triangles=[u.IntVector(*t) for t in data.pop("tri")],
    )
    u.GeometryScript_MeshEdits.append_buffers_to_mesh(dm, buffers, 0, True)
    B.copy_bones_from_mesh(ref, dm)
    B.mesh_create_bone_weights(dm)

    rigid = {}
    for i, row in enumerate(data.pop("w")):
        if len(row) == 1:
            bone = row[0][0]
            if bone not in rigid:
                rigid[bone] = [u.GeometryScriptBoneWeight(bone_index=bone, weight=1.0)]
            weights = rigid[bone]
        else:
            weights = [u.GeometryScriptBoneWeight(bone_index=b, weight=w) for b, w in row]
        B.set_vertex_bone_weights(dm, i, weights)

    values = u.GeometryScript_List.convert_array_to_index_list(data.pop("m"), u.GeometryScriptIndexType.MATERIAL_ID)
    methods = u.GeometryScript_Materials
    set_ids = next(getattr(methods, n) for n in dir(methods) if n.lower().replace("_", "") == "setalltrianglematerialids")
    set_ids(dm, values, True)

    sk_path = DEST + "/SK_VillageChef_R1"
    if E.does_asset_exist(sk_path):
        E.delete_asset(sk_path)

    opts = u.GeometryScriptCreateNewSkeletalMeshAssetOptions()
    opts.use_mesh_bone_proportions = True
    opts.enable_recompute_normals = False
    opts.enable_recompute_tangents = True
    opts.materials = materials

    mesh, status = u.GeometryScript_NewAssetUtils.create_new_skeletal_mesh_asset_from_mesh(
        dm, r4.skeleton, sk_path, opts
    )
    if status != u.GeometryScriptOutcomePins.SUCCESS or not mesh:
        raise RuntimeError("Failed creating SK_VillageChef_R1 skeletal mesh")

    if data.get("correctives"):
        morph_opts = u.GeometryScriptCopyMorphTargetToAssetOptions(
            overwrite_existing_target=True, emit_transaction=False, copy_normals=False
        )
        for mname, deltas in data["correctives"].items():
            modified = list(points)
            for idx, dx, dy, dz in deltas:
                modified[idx] = points[idx] + u.Vector(dx, dy, dz)
            u.GeometryScript_MeshEdits.set_all_mesh_vertex_positions(
                dm, u.GeometryScript_List.convert_array_to_vector_list(modified)
            )
            _, status = G.copy_morph_target_to_skeletal_mesh(
                dm, mesh, mname, morph_opts, u.GeometryScriptMeshWriteLOD(lod_index=0)
            )
            if status != u.GeometryScriptOutcomePins.SUCCESS:
                raise RuntimeError(f"Could not store chef corrective {mname}")

        src_graph = r4.get_editor_property("post_process_anim_blueprint").get_path_name().split(".")[0]
        graph_path = DEST + "/ABP_Chef_R4_Correctives"
        graph = E.load_asset(graph_path) if E.does_asset_exist(graph_path) else E.duplicate_asset(src_graph, graph_path)
        try:
            graph.set_editor_property("preview_skeletal_mesh", mesh)
        except Exception:
            pass
        save(graph)
        mesh.set_editor_property("post_process_anim_blueprint", E.load_blueprint_class(graph_path))

    # Generate 4 Skeletal LODs (100% / 43% / 17% / 5.5%) matching VillageBaker performance budget
    policy_path = DEST + "/DA_ChefLOD"
    if E.does_asset_exist(policy_path):
        policy = E.load_asset(policy_path)
    else:
        factory = u.DataAssetFactory()
        factory.set_editor_property("data_asset_class", u.SkeletalMeshLODSettings)
        policy = A.create_asset("DA_ChefLOD", DEST, u.SkeletalMeshLODSettings, factory)

    groups = []
    for ratio, screen in ((1.0, 1.0), (0.43, 0.35), (0.17, 0.18), (0.055, 0.065)):
        item = u.SkeletalMeshLODGroupSettings()
        reduction = item.get_editor_property("reduction_settings")
        for key, val in dict(
            num_of_triangles_percentage=ratio,
            num_of_vert_percentage=ratio,
            max_bones_per_vertex=8,
            lock_edges=True,
            enforce_bone_boundaries=True,
            merge_coincident_vert_bones=False,
            welding_threshold=0.0,
            recalc_normals=False,
            remap_morph_targets=True,
        ).items():
            reduction.set_editor_property(key, val)
        item.set_editor_property("reduction_settings", reduction)
        item.set_editor_property("screen_size", u.PerPlatformFloat(default=screen))
        groups.append(item)
    policy.set_editor_property("lod_groups", groups)
    mesh.set_editor_property("lod_settings", save(policy))
    u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem).regenerate_lod(mesh, 4, True, False)
    return save(mesh)


def run_d3d12_qa_capture(mesh):
    """Render 6 real UE 5.8 D3D12 verification frames on the live A_Smith_StandingBreath pose."""
    QA_DIR.mkdir(parents=True, exist_ok=True)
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

    # Warm tavern-studio balanced 3-point + side ear fill lighting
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

    # Neutral dark-slate cyclorama backdrop
    cube_mesh = u.load_asset("/Engine/BasicShapes/Cube")
    base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
    for loc, scl in (
        (u.Vector(0.0, 0.0, -2.0),    u.Vector(14.0, 14.0, 0.04)),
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

    # Spawn Chef SkeletalMeshActor in live A_Smith_StandingBreath pose (arms relaxed naturally!)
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

    # Note: In UE JasonStrong space, character faces +Y (0, +1, 0), anatomical left is +X!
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


def main():
    RECEIPT_DIR.mkdir(parents=True, exist_ok=True)
    with gzip.open(ASM_DIR / "geometry.json.gz", "rt", encoding="utf-8") as stream:
        data = json.load(stream)
    r4_info = json.loads((PROJECT / "SourceAssets/JasonStrong20261117/R4_PoseRefined/variant_saved.json").read_text(encoding="utf-8"))
    r4 = (
        E.load_asset("/Game/Characters/VillageBaker/SK_VillageBaker_R1")
        or E.load_asset(r4_info["asset"])
        or E.load_asset("/Game/Characters/VillageBlacksmithNPC20261118/SK_Smith_Body")
    )
    if not r4:
        raise RuntimeError(f"Could not load R4 donor mesh ({r4_info['asset']} or SK_VillageBaker_R1)")

    materials = {slot: build_material(slot) for slot in data["slots"]}
    mesh = build_skeletal_mesh(data, r4, materials)

    # Verify never_stream=False on every imported texture
    pinned = [t.get_name() for t in textures.values() if t.get_editor_property("never_stream")]
    if pinned:
        raise RuntimeError(f"VRAM pinning gate failed: {pinned}")

    receipt = {
        "mesh": mesh.get_path_name(),
        "skeleton": mesh.skeleton.get_path_name(),
        "lod_count": int(u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem).get_lod_count(mesh)),
        "correctives": list(data.get("correctives", {}).keys()),
        "material_slots": list(materials.keys()),
        "textures_never_stream_false_count": len(textures),
        "packages": owned,
    }
    (RECEIPT_DIR / "import_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"CHEF_UE_IMPORT_SAVED: {mesh.get_path_name()} (packages={len(owned)}, textures={len(textures)})")

    run_d3d12_qa_capture(mesh)
    u.log("CHEF_UE_D3D12_QA_DONE")


if __name__ == "__main__":
    main()
