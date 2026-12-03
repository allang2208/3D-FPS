"""Import the R17 cosmetic shell with the two published surface finishes."""
import json
import os
from pathlib import Path
import runpy

import unreal as ue


BATCH = Path(os.environ["RED_RIDGE_BATCH"])
ART = Path(os.environ["RED_RIDGE_ART"])
READY = ART / "R17_SurfaceReady.json"
PRIOR_TOOLS = Path(__file__).resolve().parents[2] / "IronSturgeonR16/UEImport/reference_layers.py"
LIB = runpy.run_path(str(PRIOR_TOOLS))
ROOT = "/Game/Weapons/AKMIronSturgeon/R6"
MESH = ROOT + "/SM_AKM_RedRidge_Exterior"
MATERIALS = {
    "RR_HexReliefFinish": ROOT + "/ReferenceR14/M_RR_HexReliefFinish_R14",
    "RR_ReferenceLayers": ROOT + "/ReferenceR16/M_RR_ReferenceLayers_R16",
}
TOOLS = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.get_default_object(ue.StaticMeshEditorSubsystem)


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def coords(vector):
    return [vector.x, vector.y, vector.z]


def import_mesh(root_transform):
    ue.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    opts = ue.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal = opts.import_materials = opts.import_textures = opts.import_animations = False
    opts.import_mesh = True
    fbx = opts.static_mesh_import_data
    fbx.combine_meshes = fbx.remove_degenerates = True
    fbx.auto_generate_collision = fbx.generate_lightmap_u_vs = False
    fbx.convert_scene = fbx.convert_scene_unit = True
    fbx.force_front_x_axis = False
    fbx.import_uniform_scale = root_transform["ue_fbx_uniform_scale"]
    fbx.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    mesh = LIB["import_file"](BATCH / root_transform["root_local_fbx"], ROOT, MESH.rsplit("/", 1)[1],
                              ue.FbxFactory(), opts)
    slots = list(mesh.get_editor_property("static_materials"))
    if sorted(str(slot.material_slot_name) for slot in slots) != sorted(MATERIALS):
        raise RuntimeError("The R17 exterior needs both case-sensitive R16 material slot names")
    for slot in slots:
        path = MATERIALS[str(slot.material_slot_name)]
        finish = ue.load_asset(path)
        if not finish:
            raise RuntimeError("Cannot load the existing surface " + path)
        slot.material_interface = finish
    mesh.set_editor_property("static_materials", slots)
    settings = TOOLS.get_lod_build_settings(mesh, 0)
    settings.set_editor_property("build_scale3d", ue.Vector(1, 1, 1))
    for key, value in {"use_full_precision_u_vs": True, "use_high_precision_tangent_basis": True,
                       "remove_degenerates": True, "recompute_normals": False, "recompute_tangents": False}.items():
        settings.set_editor_property(key, value)
    TOOLS.set_lod_build_settings(mesh, 0, settings)
    TOOLS.remove_collisions(mesh)
    mesh.set_editor_property("allow_cpu_access", False)
    return mesh


def place_sockets(mesh, art, previous):
    muzzle = "RR_VisualMuzzleSeat"
    names = [muzzle, "RR_VisualStockSeat", "RR_VisualStockRoof"]
    marker = art["sockets_mesh_local_cm"][muzzle]
    old = previous["socket_transforms"]
    if max(abs(a - b) for a, b in zip(marker, old[muzzle]["translation_cm"])) < 1e-5:
        raise RuntimeError("The R17 source marker still uses the R16 front cosmetic socket position")
    transforms = {}
    for name in names:
        entry = old[name]
        point = marker if name == muzzle else entry["translation_cm"]
        pitch, yaw, roll = entry["rotation_pitch_yaw_roll"]
        socket = mesh.find_socket(name)
        if not socket:
            socket = ue.StaticMeshSocket(outer=mesh)
            socket.set_editor_property("socket_name", name)
            mesh.add_socket(socket)
        socket.set_editor_property("relative_location", ue.Vector(*point))
        socket.set_editor_property("relative_rotation", ue.Rotator(roll=roll, pitch=pitch, yaw=yaw))
        socket.set_editor_property("relative_scale", ue.Vector(*entry["scale"]))
        rotation = socket.get_editor_property("relative_rotation")
        transforms[name] = {
            "translation_cm": coords(socket.get_editor_property("relative_location")),
            "rotation_pitch_yaw_roll": [rotation.pitch, rotation.yaw, rotation.roll],
            "scale": coords(socket.get_editor_property("relative_scale")),
        }
    component = ue.StaticMeshComponent()
    component.set_static_mesh(mesh)
    if sorted(str(name) for name in component.get_all_socket_names()) != sorted(names):
        raise RuntimeError("The exterior must expose exactly the three declared cosmetic sockets")
    return transforms


root_transform = read(BATCH / "root_transform.json")
art = read(READY)
previous = read(BATCH / "Before/R16_receipt.json")
mesh = import_mesh(root_transform)
transforms = place_sockets(mesh, art, previous)
slots = list(mesh.get_editor_property("static_materials"))
sections = [str(slots[TOOLS.get_lod_material_slot(mesh, 0, i)].material_slot_name)
            for i in range(mesh.get_num_sections(0))]
if sorted(sections) != sorted(MATERIALS):
    raise RuntimeError("Expected one rendered section for each R16 finish: " + str(sections))
LIB["save"](mesh)
box = mesh.get_bounding_box()
record = dict(root_transform, revision=art["revision"], source_art=ART.as_posix(), art_receipt=READY.as_posix(),
              saved_mesh=mesh.get_path_name(), sections_lod0=sections, triangles_lod0=mesh.get_num_triangles(0),
              saved_materials={str(slot.material_slot_name): slot.material_interface.get_path_name() for slot in slots},
              local_bounds_cm=[coords(box.min), coords(box.max)],
              sockets_mesh_local_cm={name: item["translation_cm"] for name, item in transforms.items()},
              socket_transforms=transforms, socket_source={"RR_VisualMuzzleSeat": READY.as_posix(),
                  "RR_VisualStockSeat": "Before/R16_receipt.json", "RR_VisualStockRoof": "Before/R16_receipt.json"},
              rendered_by_import=False, stage_id=os.environ["RED_RIDGE_STAGE_ID"])
(BATCH / "import_result.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf8")
