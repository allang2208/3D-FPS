"""Blender-only production helpers. Preserve authored face ordering and the evaluated glass UV set."""
import bpy
from pathlib import Path
import json
import hashlib
import numpy as np

BASE = Path(__file__).resolve().parent
GLASS = json.loads((BASE / "glass_uv.json").read_bytes())


def directed_cycle(indices):
    """Use a rotation-invariant face key. Reversed winding remains a distinct face."""
    i = indices.index(min(indices))
    return indices[i:] + indices[:i]


def capture_order(master):
    # The procedural generators create UV spheres with allocation-dependent face order.
    # Keep only ordered indices here. Coordinates, materials, UVs etc. still come from the recipe.
    bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False, use_scripts=False)
    if bpy.data.libraries:
        raise RuntimeError("External libraries are not permitted")
    result = {}
    for ob in bpy.data.objects:
        if ob.name.startswith(("Shoulder_Chains", "Wax_SealBoss")) and ob.name != "Shoulder_Chains_L2":
            me = ob.data
            result[ob.name] = ([tuple(e.vertices) for e in me.edges], [tuple(f.vertices) for f in me.polygons])
    if len(result) != 7:
        raise RuntimeError("Expected seven sphere-based components")
    return result


def restore_order(orders):
    for name, (edges, faces) in orders.items():
        me = bpy.data.objects[name].data
        if len(edges) != len(me.edges) or len(faces) != len(me.polygons) or len(me.uv_layers) != 1:
            raise RuntimeError("Sphere topology changed " + name)
        lookup = {tuple(sorted(e)): i for i, e in enumerate(edges)}
        if set(lookup) != {tuple(sorted(e.vertices)) for e in me.edges}:
            raise RuntimeError("Edge set changed " + name)
        layer = me.uv_layers.active
        original = {}
        for face in me.polygons:
            corners = tuple(face.vertices)
            key = directed_cycle(corners)
            original[key] = (face.use_smooth, face.material_index,
                             {v: tuple(layer.data[i].uv) for i, v in zip(face.loop_indices, corners)})
        if len(original) != len(faces) or set(original) != {directed_cycle(f) for f in faces}:
            raise RuntimeError("Directed face set changed " + name)
        loops, entries = [], []
        for face in faces:
            smooth, material, uv = original[directed_cycle(face)]
            entries.append((len(loops), smooth, material))
            for a, b in zip(face, face[1:] + face[:1]):
                loops.append((a, lookup[tuple(sorted((a, b)))], uv[a]))
        me.edges.foreach_set("vertices", np.asarray(edges, dtype="i4").ravel())
        me.polygons.foreach_set("loop_start", np.asarray([x[0] for x in entries], dtype="i4"))
        me.polygons.foreach_set("use_smooth", np.asarray([x[1] for x in entries], dtype="?"))
        me.polygons.foreach_set("material_index", np.asarray([x[2] for x in entries], dtype="i4"))
        me.loops.foreach_set("vertex_index", np.asarray([x[0] for x in loops], dtype="i4"))
        me.loops.foreach_set("edge_index", np.asarray([x[1] for x in loops], dtype="i4"))
        layer.data.foreach_set("uv", np.asarray([x[2] for x in loops], dtype="f4").ravel())
        me.update()


def apply_glass_uv(mesh):
    if len(mesh.vertices) != GLASS["mapped_vertices"] or len(mesh.polygons) != 504:
        raise RuntimeError("Glass vertex or polygon count changed")
    indices = np.empty(len(mesh.loops), dtype="i4")
    mesh.loops.foreach_get("vertex_index", indices)
    signed = indices.copy()
    for poly in mesh.polygons:
        signed[poly.loop_start + poly.loop_total - 1] ^= -1
    if hashlib.sha256(signed.tobytes()).hexdigest() != GLASS["polygon_sha256"]:
        raise RuntimeError("Glass surface order changed")
    target = np.asarray(GLASS["uv"], dtype="f4")[indices].ravel()
    uv = mesh.uv_layers.active.data
    old = np.empty(2 * len(mesh.loops), dtype="f4")
    uv.foreach_get("uv", old)
    if not np.isfinite(old).all() or np.max(np.abs(old - target)) > 2e-7:
        raise RuntimeError("Glass UVs changed beyond bevel interpolation noise")
    print("Applied glass layer to evaluated mesh", int(np.count_nonzero(old != target)), float(np.max(np.abs(old-target))))
    uv.foreach_set("uv", target)
    mesh.update()
