"""Import or reopen the cosmetic shell in the private R16 host."""
import json
import os
import runpy
from pathlib import Path

import unreal as ue


BATCH = Path(os.environ["RED_RIDGE_BATCH"])
ART = Path(os.environ["RED_RIDGE_ART"])
ROOT = "/Game/Weapons/AKMIronSturgeon/R6"
MESH = ROOT + "/SM_AKM_RedRidge_Exterior"
MATERIALS = {
    "RR_HexReliefFinish": ROOT + "/ReferenceR14/M_RR_HexReliefFinish_R14",
    "RR_ReferenceLayers": ROOT + "/ReferenceR16/M_RR_ReferenceLayers_R16",
}
TOOLS = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.get_default_object(ue.StaticMeshEditorSubsystem)


def load_json(path):
    return json.loads(path.read_text(encoding="utf8"))


def components(vector):
    return [vector.x, vector.y, vector.z]


def import_exterior(transform, previous):
    finish = runpy.run_path(str(Path(__file__).with_name("reference_layers.py")))
    for importer in ("FBX", "Texture"):
        ue.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import." + importer + " 0")
    images = {role: finish["atlas"](role) for role in finish["ROLE_INPUTS"]}
    finish["material"](images)
    opts = ue.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal = opts.import_materials = opts.import_textures = opts.import_animations = False
    opts.import_mesh = True
    data = opts.static_mesh_import_data
    data.combine_meshes = data.remove_degenerates = True
    data.auto_generate_collision = data.generate_lightmap_u_vs = False
    data.convert_scene = data.convert_scene_unit = True
    data.force_front_x_axis = False
    data.import_uniform_scale = transform["ue_fbx_uniform_scale"]
    data.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    mesh = finish["import_file"](BATCH / transform["root_local_fbx"], ROOT, MESH.rsplit("/", 1)[1], ue.FbxFactory(), opts)
    slots = list(mesh.get_editor_property("static_materials"))
    if sorted(str(s.material_slot_name) for s in slots) != sorted(MATERIALS):
        raise RuntimeError("Unexpected FBX material slots: " + str([str(s.material_slot_name) for s in slots]))
    for slot in slots:
        mat = ue.load_asset(MATERIALS[str(slot.material_slot_name)])
        if not mat:
            raise RuntimeError("Missing material for " + str(slot.material_slot_name))
        slot.material_interface = mat
    mesh.set_editor_property("static_materials", slots)
    settings = TOOLS.get_lod_build_settings(mesh, 0)
    settings.set_editor_property("build_scale3d", ue.Vector(1, 1, 1))
    for key, value in {"use_full_precision_u_vs": True, "use_high_precision_tangent_basis": True,
                       "remove_degenerates": True, "recompute_normals": False, "recompute_tangents": False}.items():
        settings.set_editor_property(key, value)
    TOOLS.set_lod_build_settings(mesh, 0, settings)
    TOOLS.remove_collisions(mesh)
    mesh.set_editor_property("allow_cpu_access", False)
    for name, point in previous["sockets_mesh_local_cm"].items():
        socket = mesh.find_socket(name)
        if not socket:
            socket = ue.StaticMeshSocket(outer=mesh)
            socket.set_editor_property("socket_name", name)
            mesh.add_socket(socket)
        socket.set_editor_property("relative_location", ue.Vector(*point))
        socket.set_editor_property("relative_rotation", ue.Rotator())
        socket.set_editor_property("relative_scale", ue.Vector(1, 1, 1))
    finish["save"](mesh)


def readback(transform, previous):
    mesh = ue.load_asset(MESH)
    slots = list(mesh.get_editor_property("static_materials"))
    materials = {str(slot.material_slot_name): slot.material_interface.get_path_name() for slot in slots}
    if {name: path.rsplit(".", 1)[0] for name, path in materials.items()} != MATERIALS:
        raise RuntimeError("Reloaded material paths differ: " + str(materials))
    section_names = [str(slots[TOOLS.get_lod_material_slot(mesh, 0, i)].material_slot_name)
                     for i in range(mesh.get_num_sections(0))]
    if set(section_names) != set(MATERIALS):
        raise RuntimeError("A material lacks a rendered section: " + str(section_names))
    local, socket_transforms = {}, {}
    for name, expected in previous["sockets_mesh_local_cm"].items():
        socket = mesh.find_socket(name)
        if not socket:
            raise RuntimeError("Reloaded mesh is missing " + name)
        local[name] = components(socket.get_editor_property("relative_location"))
        if max(abs(a - b) for a, b in zip(local[name], expected)) > 1e-5:
            raise RuntimeError("Reloaded socket mismatch: " + name)
        rotation = socket.get_editor_property("relative_rotation")
        socket_transforms[name] = {"translation_cm": local[name],
                                   "rotation_pitch_yaw_roll": [rotation.pitch, rotation.yaw, rotation.roll],
                                   "scale": components(socket.get_editor_property("relative_scale"))}
    box = mesh.get_bounding_box()
    bounds = [components(box.min), components(box.max)]
    if max(abs(a-b) for measured, source in zip(bounds, transform["expected_ue_mesh_bounds_local"])
           for a, b in zip(measured, source)) > 0.005:
        raise RuntimeError("Reloaded mesh centimetre bounds differ from the transformed source")
    # Read the direct saved package dependencies, including when NullRHI has no shader map.
    registry = ue.AssetRegistryHelpers.get_asset_registry()
    registry.scan_paths_synchronous([ROOT + "/ReferenceR16"], True)
    options = ue.AssetRegistryDependencyOptions(include_hard_package_references=True)
    texture_packages = sorted(str(pkg) for pkg in registry.get_dependencies(MATERIALS["RR_ReferenceLayers"], options)
                              if str(pkg).startswith(ROOT + "/ReferenceR16/T_R16_"))
    textures = [ue.load_asset(pkg).get_path_name() for pkg in texture_packages]
    roles = ["BaseColor", "NormalGL", "ORM", "Coat"]
    expected = [ROOT + "/ReferenceR16/T_R16_" + role for role in roles]
    if {tex.rsplit(".", 1)[0] for tex in textures} != set(expected):
        raise RuntimeError("Reloaded shader dependency mismatch: " + str(textures))
    ready = ART / "R16_SurfaceReady.json"
    art = load_json(ready)
    record = dict(transform, revision=art.get("revision", "R16_LayeredReturn"), source_art=ART.as_posix(),
                  art_receipt=ready.as_posix(), saved_mesh=mesh.get_path_name(), saved_materials=materials,
                  saved_textures=textures, sections_lod0=section_names, triangles_lod0=mesh.get_num_triangles(0),
                  local_bounds_cm=bounds, sockets_mesh_local_cm=local, socket_transforms=socket_transforms,
                  socket_source="R15 published package receipt",
                  published_r14_finish_sha256=previous["reused_finish"], fresh_commandlet_readback=True,
                  rendered_by_import=False)
    return record


transform = load_json(BATCH / "root_transform.json")
previous = load_json(BATCH / "Before/R15_receipt.json")
if os.environ["RED_RIDGE_PHASE"] == "import":
    import_exterior(transform, previous)
    result = {}
else:
    result = readback(transform, previous)
result["stage_id"] = os.environ["RED_RIDGE_STAGE_ID"]
(BATCH / (os.environ["RED_RIDGE_PHASE"] + "_result.json")).write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
