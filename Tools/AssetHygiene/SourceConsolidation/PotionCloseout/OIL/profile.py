"""Read back an editable oil bottle and all numeric FBX arrays in Blender 5.1."""
from pathlib import Path
from array import array
from collections import Counter
import bpy
import json
import hashlib
import numpy as np
from io_scene_fbx import parse_fbx


def digest(value):
    if not isinstance(value, bytes):
        value = json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf8")
    return hashlib.sha256(value).hexdigest()


def fbx_profile(path):
    """Retain every FBX array exactly. Ignore volatile object IDs and date stamps."""
    tree, ver = parse_fbx.parse(str(path))
    values, structure = {}, {}

    def visit(group, base):
        counts = Counter()
        for child in group.elems:
            name = child.id.decode("ascii")
            key = f"{base}/{name}[{counts[name]}]"
            counts[name] += 1
            for i, attr in enumerate(child.props):
                if isinstance(attr, array):
                    values[f"{key}/{i}"] = [attr.typecode, len(attr), digest(attr.tobytes())]
            if name in ("Geometry", "Model", "Material", "NodeAttribute"):
                structure[key] = [v.decode("utf8", errors="replace") for v in child.props[1:] if isinstance(v, bytes)]
            if name == "P" and child.props and child.props[0] in (
                b"Lcl Translation", b"Lcl Rotation", b"Lcl Scaling", b"UnitScaleFactor",
                b"UpAxis", b"FrontAxis", b"CoordAxis", b"GeometricTranslation", b"GeometricScaling",
            ):
                structure[key] = repr(child.props)
            visit(child, key)
    visit(tree, "")
    if not values or sum(k.endswith("/Vertices[0]/0") for k in values) < 3:
        raise RuntimeError(f"Invalid three-LOD file {path.name}")
    return {"version": ver, "arrays": values, "structure": structure}


def socket_value(socket):
    v = getattr(socket, "default_value", None)
    if isinstance(v, (str, int, float, bool)) or v is None:
        return v
    return list(v)


def mesh_profile(ob):
    mesh = ob.data
    def array_sha(seq, prop, n, dtype="f4"):
        result = np.empty(len(seq)*n, dtype=dtype)
        seq.foreach_get(prop, result)
        return digest(result.tobytes())
    mesh.calc_loop_triangles()
    return {
        "part": ob.get("part", "Shell"),
        "world": [list(row) for row in ob.matrix_world],
        "slots": [s.name for s in ob.material_slots],
        "points": len(mesh.vertices), "tris": len(mesh.loop_triangles),
        "verts": array_sha(mesh.vertices, "co", 3),
        "edges": array_sha(mesh.edges, "vertices", 2, "i4"),
        "loops": array_sha(mesh.loops, "vertex_index", 1, "i4"),
        "faces": array_sha(mesh.polygons, "loop_start", 1, "i4"),
        "materials": array_sha(mesh.polygons, "material_index", 1, "i4"),
        "smooth": array_sha(mesh.polygons, "use_smooth", 1, "?"),
        "triangles": array_sha(mesh.loop_triangles, "vertices", 3, "i4"),
        "uv": {layer.name: array_sha(layer.data, "uv", 2) for layer in mesh.uv_layers},
        "modifiers": [(mod.name, mod.type, mod.show_viewport, mod.show_render) for mod in ob.modifiers],
    }


def inspect_master(base):
    path = base / "Potion_CalmingIncense_V2_editable.blend"
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    if bpy.data.libraries:
        raise RuntimeError("External blend library found")
    images = {}
    for im in bpy.data.images:
        if im.source == "FILE":
            full = Path(bpy.path.abspath(im.filepath)).resolve()
            target = base / "TexturesUE/T_PotionLabel_CalmingIncense_BC.png"
            if full != target.resolve() or not target.is_file():
                raise RuntimeError("Unexpected external image " + str(full))
            images[im.name] = [im.colorspace_settings.name, digest(full.read_bytes())]
    groups = {}
    for col in bpy.data.collections:
        groups[col.name] = {
            "visible": [not col.hide_viewport, not col.hide_render],
            "members": {ob.name: mesh_profile(ob) for ob in col.objects},
        }
    if set(groups) != {"Authoring_High", "Game_LOD0", "Game_LOD1", "Game_LOD2"} or not images:
        raise RuntimeError("Incomplete authoring master")
    materials = {}
    for mat in bpy.data.materials:
        graph = mat.node_tree
        if not graph:
            continue
        materials[mat.name] = {
            "nodes": {node.name: [node.bl_idname, getattr(getattr(node, "image", None), "name", None),
                      [(s.identifier, socket_value(s)) for s in node.inputs]] for node in graph.nodes},
            "links": sorted([(l.from_node.name, l.from_socket.identifier, l.to_node.name, l.to_socket.identifier)
                            for l in graph.links]),
        }
    return {"meshes": groups, "images": images, "materials": materials,
            "units": [bpy.context.scene.unit_settings.system, bpy.context.scene.unit_settings.scale_length]}


def capture(base):
    profile = {"version": bpy.app.version_string,
               "blend": inspect_master(base),
               "fbx": {p.name: fbx_profile(p) for p in sorted((base / "Export").glob("*.fbx"))}}
    if len(profile["fbx"]) != 4:
        raise RuntimeError("Expected four parts")
    with (base / "profile.json").open("x", encoding="utf8") as f:
        json.dump(profile, f, ensure_ascii=False, sort_keys=True, indent=1)
