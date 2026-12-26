"""UE 5.8 Python commandlet. Build only the three standalone shriek packages."""
import json
import os
from pathlib import Path

import unreal as ue

PROJECT = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
DATA = Path(os.environ.get("FPSGAME_DATA", (PROJECT / "Content").resolve().parent))
BATCH = "Shriek_V4_H_20261224"
SOURCE = DATA / "ArtProduction/SourceAssets/Monsters/BelltailSerpent" / BATCH
OUT = DATA / "ArtProduction/BelltailSerpent" / BATCH
CODE = PROJECT / "Tools/Monsters/BelltailSerpent/V4"
DEST = "/Game/Monsters/BelltailSerpent/Shriek"
MESH = "SM_Belltail_Shriek"
LIB = ue.EditorAssetLibrary
ME = ue.MaterialEditingLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()


def node(mat, cls, x, y, **props):
    obj = ME.create_material_expression(mat, cls, x, y)
    for key, value in props.items():
        obj.set_editor_property(key, value)
    return obj


def connect(source, target, pin=0, output=""):
    if isinstance(pin, int):
        pin = str(ME.get_material_expression_input_names(target)[pin])
    if not ME.connect_material_expressions(source, output, target, pin):
        raise RuntimeError(f"Could not connect {source} to {target}.{pin}")


def bind(source, prop):
    if not ME.connect_material_property(source, "", prop):
        raise RuntimeError(f"Could not bind {prop}")


def material(name, dest=DEST):
    path = dest + "/" + name
    mat = (ue.load_asset(path) if LIB.does_asset_exist(path)
           else TOOLS.create_asset(name, dest, ue.Material, ue.MaterialFactoryNew()))
    if not isinstance(mat, ue.Material):
        raise RuntimeError(path)
    ME.delete_all_material_expressions(mat)
    return mat


def custom(mat, file, kind, inputs):
    pins = []
    for name in inputs:
        pin = ue.CustomInput()
        pin.set_editor_property("input_name", name)
        pins.append(pin)
    effect = node(mat, ue.MaterialExpressionCustom, -850, 0, description=file, inputs=pins,
                  output_type=kind, code=(CODE / file).read_text(encoding="utf8"))
    for key, (src, channel) in inputs.items():
        connect(src, effect, key, channel)
    return effect


def vector(mat, name):
    return node(mat, ue.MaterialExpressionVectorParameter, -1210, 230, parameter_name=name,
                default_value=ue.LinearColor(0, 0, 0, 0))


def wave_material():
    mat = material("M_Belltail_Shriek")
    for k, v in dict(blend_mode=ue.BlendMode.BLEND_TRANSLUCENT,
                     shading_model=ue.MaterialShadingModel.MSM_UNLIT,
                     refraction_method=ue.RefractionMode.RM_INDEX_OF_REFRACTION,
                     refraction_depth_bias=2., two_sided=True,
                     enable_responsive_aa=True, disable_depth_test=False,
                     translucency_pass=ue.MaterialTranslucencyPass.MTP_BEFORE_DOF).items():
        mat.set_editor_property(k, v)
    field = custom(mat, "shriek_wave.hlsl", ue.CustomMaterialOutputType.CMOT_FLOAT4, {
        "Field": (node(mat, ue.MaterialExpressionTextureCoordinate, -1210, -150), ""),
        "EyeDistance": (node(mat, ue.MaterialExpressionPixelDepth, -1210, 30), ""),
        "Pressure": (vector(mat, "Pressure"), "RGBA")})
    rgb = node(mat, ue.MaterialExpressionComponentMask, -600, -90, r=True, g=True, b=True, a=False)
    alpha = node(mat, ue.MaterialExpressionComponentMask, -600, 180, r=False, g=False, b=False, a=True)
    connect(field, rgb)
    connect(field, alpha)
    inverse = node(mat, ue.MaterialExpressionEyeAdaptationInverse, -330, -100)
    connect(rgb, inverse, "LightValueInput")
    bind(inverse, ue.MaterialProperty.MP_EMISSIVE_COLOR)
    fade = node(mat, ue.MaterialExpressionDepthFade, -330, 120, fade_distance_default=16.)
    connect(alpha, fade)
    bind(fade, ue.MaterialProperty.MP_OPACITY)
    strength = node(mat, ue.MaterialExpressionMultiply, -460, 380, const_b=.014)
    ior = node(mat, ue.MaterialExpressionAdd, -230, 380, const_b=1.)
    connect(alpha, strength)
    connect(strength, ior)
    bind(ior, ue.MaterialProperty.MP_REFRACTION)
    return mat


def impact_material():
    mat = material("M_Belltail_ShriekImpact")
    mat.set_editor_property("material_domain", ue.MaterialDomain.MD_POST_PROCESS)
    mat.set_editor_property("blendable_location", ue.BlendableLocation.BL_SCENE_COLOR_AFTER_TONEMAPPING)
    mat.set_editor_property("blendable_priority", 3)
    scene = node(mat, ue.MaterialExpressionSceneTexture, -1210, -120,
                 scene_texture_id=ue.SceneTextureId.PPI_POST_PROCESS_INPUT0, filtered=True)
    blur = custom(mat, "shriek_impact.hlsl", ue.CustomMaterialOutputType.CMOT_FLOAT3, {
        "InputColor": (scene, "Color"), "Impact": (vector(mat, "Impact"), "RGBA")})
    bind(blur, ue.MaterialProperty.MP_EMISSIVE_COLOR)
    return mat


def import_surface(wave, dest=DEST, name=MESH, source=SOURCE):
    path = dest + "/" + name
    if not LIB.does_asset_exist(path):
        options = ue.FbxImportUI()
        options.automated_import_should_detect_type = False
        options.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
        options.import_as_skeletal = options.import_animations = False
        options.import_materials = options.import_textures = False
        options.import_mesh = True
        static = options.static_mesh_import_data
        static.combine_meshes = static.convert_scene = True
        static.convert_scene_unit = static.auto_generate_collision = False
        static.set_editor_property("generate_lightmap_u_vs", False)
        static.set_editor_property("build_nanite", False)
        static.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        task = ue.AssetImportTask()
        task.filename = str(source / (name + ".fbx"))
        task.destination_path, task.destination_name = dest, name
        task.automated, task.save, task.replace_existing = True, False, False
        task.options, task.factory = options, ue.FbxFactory()
        TOOLS.import_asset_tasks([task])
    mesh = ue.load_asset(path)
    if not isinstance(mesh, ue.StaticMesh):
        raise RuntimeError("Pressure mesh import failed")
    mesh.set_material(0, wave)
    # Commandlets may not initialise editor subsystems at startup.
    sm = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.new_object(ue.StaticMeshEditorSubsystem)
    for lod in (1, 2):
        fbx = source / f"{name}_LOD{lod}.fbx"
        if sm.get_lod_count(mesh) <= lod and sm.import_lod(mesh, lod, str(fbx)) != lod:
            raise RuntimeError("LOD import " + str(fbx))
    if not sm.set_lod_screen_sizes(mesh, [1., .31, .115]):
        raise RuntimeError("Missing pressure LODs")
    return mesh


def install():
    if "-run=pythonscript" not in ue.SystemLibrary.get_command_line().lower():
        raise RuntimeError("Use the background commandlet for synchronous FBX LOD import")
    OUT.mkdir(parents=True, exist_ok=True)
    saved = []
    wave, impact = wave_material(), impact_material()
    for mat in (wave, impact):
        error = ME.recompile_material(mat)
        if error:
            raise RuntimeError(str(error))
    mesh = import_surface(wave)
    for obj in (wave, impact, mesh):
        if not LIB.save_loaded_asset(obj, False):
            raise RuntimeError("Save failed " + obj.get_path_name())
        saved.append(obj.get_path_name())
    result = dict(saved=saved, triangles=[mesh.get_num_triangles(i) for i in range(3)],
                  recompile_requested=True, rendered=False, gameplay_tested=False, multiplayer_tested=False)
    (OUT / "install.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    ue.log("BELLTAIL_SHRIEK_SAVED " + json.dumps(result))


if __name__ == "__main__":
    install()
