"""Import both exterior poses or read the saved pair in a fresh headless UE host."""
import json
import os
from pathlib import Path
import runpy

import unreal as ue


RUN = Path(os.environ["RED_RIDGE_BATCH"])
AKM = Path(__file__).resolve().parents[2]
LIB = runpy.run_path(str(AKM / "IronSturgeonR16/UEImport/reference_layers.py"))
TOOLS = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.get_default_object(ue.StaticMeshEditorSubsystem)


def xyz(v):
    return [v.x, v.y, v.z]


def import_pose(pose, package, expected):
    root = json.loads((RUN / pose / "root_transform.json").read_text(encoding="utf8"))
    options = ue.FbxImportUI()
    options.automated_import_should_detect_type = False
    options.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
    options.import_as_skeletal = options.import_materials = options.import_textures = options.import_animations = False
    options.import_mesh = True
    options.override_full_name = True
    fbx = options.static_mesh_import_data
    fbx.combine_meshes = fbx.convert_scene = fbx.convert_scene_unit = fbx.remove_degenerates = True
    fbx.generate_lightmap_u_vs = fbx.auto_generate_collision = fbx.force_front_x_axis = False
    fbx.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    fbx.import_uniform_scale = root["ue_fbx_uniform_scale"]
    dest, name = package.rsplit("/", 1)
    mesh = LIB["import_file"](RUN / pose / root["root_local_fbx"], dest, name, ue.FbxFactory(), options)
    slots = list(mesh.get_editor_property("static_materials"))
    for slot in slots:
        key = str(slot.material_slot_name)
        material = ue.load_asset(expected["materials"][key])
        if not material:
            raise RuntimeError("Cannot load cosmetic finish for " + key)
        slot.material_interface = material
    mesh.set_editor_property("static_materials", slots)
    settings = TOOLS.get_lod_build_settings(mesh, 0)
    for key, value in dict(build_scale3d=ue.Vector(1, 1, 1), use_full_precision_u_vs=True,
                           use_high_precision_tangent_basis=True, remove_degenerates=True,
                           recompute_normals=False, recompute_tangents=False).items():
        settings.set_editor_property(key, value)
    TOOLS.set_lod_build_settings(mesh, 0, settings)
    TOOLS.remove_collisions(mesh)
    mesh.set_editor_property("allow_cpu_access", False)
    for name, values in expected["sockets"].items():
        socket = mesh.find_socket(name)
        if not socket:
            socket = ue.StaticMeshSocket(outer=mesh)
            socket.set_editor_property("socket_name", name)
            mesh.add_socket(socket)
        pitch, yaw, roll = values["rotation_pitch_yaw_roll"]
        socket.set_editor_property("relative_location", ue.Vector(*values["translation_cm"]))
        socket.set_editor_property("relative_rotation", ue.Rotator(pitch=pitch, yaw=yaw, roll=roll))
        socket.set_editor_property("relative_scale", ue.Vector(*values["scale"]))
    LIB["save"](mesh)


def describe(pose, package, expected):
    mesh = ue.load_asset(package)
    if not mesh or mesh.get_path_name().split(".")[0] != package:
        raise RuntimeError("Could not read saved pose " + package)
    slots = list(mesh.get_editor_property("static_materials"))
    materials = {str(s.material_slot_name): s.material_interface.get_path_name() for s in slots}
    sections = [str(slots[TOOLS.get_lod_material_slot(mesh, 0, i)].material_slot_name)
                for i in range(mesh.get_num_sections(0))]
    if materials != expected["materials"] or sorted(sections) != sorted(materials):
        raise RuntimeError(f"Unexpected R19 material sections on {package}: {materials}, {sections}")
    component = ue.StaticMeshComponent()
    component.set_static_mesh(mesh)
    sockets = {}
    for name in component.get_all_socket_names():
        socket = mesh.find_socket(name)
        rotation = socket.get_editor_property("relative_rotation")
        sockets[str(name)] = dict(translation_cm=xyz(socket.get_editor_property("relative_location")),
                                  rotation_pitch_yaw_roll=[rotation.pitch, rotation.yaw, rotation.roll],
                                  scale=xyz(socket.get_editor_property("relative_scale")))
    if sockets.keys() != expected["sockets"].keys():
        raise RuntimeError("Unexpected socket set on " + package)
    for name, props in sockets.items():
        for k, vals in props.items():
            if max(abs(a - b) for a, b in zip(vals, expected["sockets"][name][k])) > .0001:
                raise RuntimeError("Changed visual placement on " + package + " " + name)
    box = mesh.get_bounding_box()
    bounds = [xyz(box.min), xyz(box.max)]
    prepared = json.loads((RUN / pose / "root_transform.json").read_text(encoding="utf8"))
    if max(abs(a-b) for row, target in zip(bounds, prepared["expected_ue_mesh_bounds_local"])
            for a, b in zip(row, target)) > .002:
        raise RuntimeError("Saved bounds do not match the artist's pose " + package)
    build = TOOLS.get_lod_build_settings(mesh, 0)
    uv_channels = TOOLS.get_num_uv_channels(mesh, 0)
    finish_settings = {key: bool(build.get_editor_property(key)) for key in
                       ("use_full_precision_u_vs", "use_high_precision_tangent_basis", "recompute_normals", "recompute_tangents")}
    if uv_channels < 1 or not all(finish_settings[key] for key in ("use_full_precision_u_vs", "use_high_precision_tangent_basis")):
        raise RuntimeError("Saved mesh lacks the UV or tangent precision for the layered finish: " + package)
    return dict(saved_mesh=mesh.get_path_name(), saved_materials=materials, sections_lod0=sections,
                triangles_lod0=mesh.get_num_triangles(0), socket_transforms=sockets, local_bounds_cm=bounds,
                uv_channels_lod0=uv_channels, finish_build_settings=finish_settings)


expected = json.loads((RUN / "expected.json").read_text(encoding="utf8"))
readback = os.environ.get("RR_R19_READBACK") == "1"
poses = expected["packages"]
if not readback:
    ue.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    for key, asset_path in poses.items():
        import_pose(key, asset_path, expected)
else:
    result = {key: describe(key, asset_path, expected) for key, asset_path in poses.items()}
    (RUN / "saved_meshes.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
