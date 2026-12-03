"""Save the two R18 cosmetic meshes in the private UE host."""
import json
import os
from pathlib import Path
import runpy

import unreal as ue


RUN = Path(os.environ["RED_RIDGE_BATCH"])
ART = Path(os.environ["RED_RIDGE_ART"])
AKM = Path(__file__).resolve().parents[2]
R17 = AKM / "IronSturgeonR17"
TOOLS = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.get_default_object(ue.StaticMeshEditorSubsystem)
LIB = runpy.run_path(str(AKM / "IronSturgeonR16/UEImport/reference_layers.py"))


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def components(vector):
    return [vector.x, vector.y, vector.z]


def import_exterior(previous):
    root = read(RUN / "root_transform.json")
    ue.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    options = ue.FbxImportUI()
    options.automated_import_should_detect_type = False
    options.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
    options.import_as_skeletal = options.import_materials = options.import_textures = options.import_animations = False
    options.import_mesh = True
    fbx = options.static_mesh_import_data
    fbx.combine_meshes = fbx.convert_scene = fbx.convert_scene_unit = fbx.remove_degenerates = True
    fbx.generate_lightmap_u_vs = fbx.auto_generate_collision = fbx.force_front_x_axis = False
    fbx.import_uniform_scale = root["ue_fbx_uniform_scale"]
    fbx.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    dest, name = root["asset"].rsplit("/", 1)
    mesh = LIB["import_file"](RUN / root["root_local_fbx"], dest, name, ue.FbxFactory(), options)
    slots = list(mesh.get_editor_property("static_materials"))
    for slot in slots:
        path = previous["saved_materials"][str(slot.material_slot_name)]
        slot.material_interface = ue.load_asset(path)
        if not slot.material_interface:
            raise RuntimeError("Could not bind " + path)
    mesh.set_editor_property("static_materials", slots)
    settings = TOOLS.get_lod_build_settings(mesh, 0)
    for key, value in dict(build_scale3d=ue.Vector(1, 1, 1), use_full_precision_u_vs=True,
                           use_high_precision_tangent_basis=True, remove_degenerates=True,
                           recompute_normals=False, recompute_tangents=False).items():
        settings.set_editor_property(key, value)
    TOOLS.set_lod_build_settings(mesh, 0, settings)
    TOOLS.remove_collisions(mesh)
    mesh.set_editor_property("allow_cpu_access", False)
    for socket_name, transform in previous["socket_transforms"].items():
        socket = mesh.find_socket(socket_name)
        if not socket:
            socket = ue.StaticMeshSocket(outer=mesh)
            socket.set_editor_property("socket_name", socket_name)
            mesh.add_socket(socket)
        pitch, yaw, roll = transform["rotation_pitch_yaw_roll"]
        socket.set_editor_property("relative_location", ue.Vector(*transform["translation_cm"]))
        socket.set_editor_property("relative_rotation", ue.Rotator(roll=roll, pitch=pitch, yaw=yaw))
        socket.set_editor_property("relative_scale", ue.Vector(*transform["scale"]))
    LIB["save"](mesh)
    return mesh


def describe(mesh, expected_materials, expected_sockets):
    slots = list(mesh.get_editor_property("static_materials"))
    materials = {str(s.material_slot_name): s.material_interface.get_path_name() for s in slots}
    sections = [str(slots[TOOLS.get_lod_material_slot(mesh, 0, i)].material_slot_name)
                for i in range(mesh.get_num_sections(0))]
    if materials != expected_materials or sorted(sections) != sorted(materials):
        raise RuntimeError("Unexpected surface bindings on " + mesh.get_path_name())
    component = ue.StaticMeshComponent()
    component.set_static_mesh(mesh)
    transforms = {}
    for name in component.get_all_socket_names():
        socket = mesh.find_socket(name)
        rotation = socket.get_editor_property("relative_rotation")
        transforms[str(name)] = {
            "translation_cm": components(socket.get_editor_property("relative_location")),
            "rotation_pitch_yaw_roll": [rotation.pitch, rotation.yaw, rotation.roll],
            "scale": components(socket.get_editor_property("relative_scale")),
        }
    if transforms != expected_sockets:
        raise RuntimeError("Cosmetic socket transforms differ from R17 on " + mesh.get_path_name())
    box = mesh.get_bounding_box()
    return dict(saved_mesh=mesh.get_path_name(), saved_materials=materials, sections_lod0=sections,
                triangles_lod0=mesh.get_num_triangles(0), socket_transforms=transforms,
                local_bounds_cm=[components(box.min), components(box.max)])


before = RUN.parents[1] / "Before"
exterior_prior = read(before / "R17_exterior.json")
stock_prior = read(before / "R17_factory.json")
exterior = import_exterior(exterior_prior)
factory = read(ART / "FactoryStock/factory_ready.json")
if factory["factory_materials"] != stock_prior["factory_materials"] or factory["fbx"] != "SM_AKM_RedRidge_FactoryWoodStock.fbx":
    raise RuntimeError("The factory wood does not use the published R17 surface definitions")
runpy.run_path(str(R17 / "factory_import.py"))
stock = ue.load_asset(stock_prior["saved_mesh"])
stock_materials = {key: path + "." + path.rsplit("/", 1)[1] for key, path in factory["factory_materials"].items()}
record = dict(stage_id=os.environ["RR_FACTORY_STAGE"],
              exterior=describe(exterior, exterior_prior["saved_materials"], exterior_prior["socket_transforms"]),
              factory=describe(stock, stock_materials, {}))
(RUN / "saved_meshes.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf8")
