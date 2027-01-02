"""Rebuild the five approved fabric meshes from Blender 5.1 editable masters.

blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P rebuild_meshes.py -- ISOLATED_ROOT EMPTY_OUTPUT
Required folders: Blends, Maps, Export (comparison only after all exports).
The optional five-item authoring_manifest.json is used only for comparison.
"""
from pathlib import Path
import hashlib
import json
import sys

import bpy
import numpy as np
from io_scene_fbx import parse_fbx


KEYS = ("Linen", "Canvas", "Leather", "Runesilk", "Starweave")
CHANNELS = {"BaseColor": "sRGB", "ORM": "Non-Color", "NormalGL": "Non-Color"}
RATIOS = (1.0, 0.36, 0.14)


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inputs(root, folder, filenames):
    paths = {root / folder / name for name in filenames}
    require(paths == set((root / folder).iterdir()), f"Unexpected or missing {folder} members")
    for p in paths:
        require(p.resolve() == p and p.is_file() and p.stat().st_nlink == 1,
                f"Input must be a local, independent file: {p}")


def inspect_scene(root, key):
    sm = f"SM_TailorFabric_{key}"
    path = root / "Blends" / (sm + ".blend")
    # Reject library links before loading any external data.
    with bpy.data.libraries.load(str(path), link=False) as (listing, _):
        require(not getattr(listing, "libraries", []), f"Linked libraries in {sm}")
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    require(not bpy.data.libraries, f"External library in {sm}")
    require(not bpy.utils.blend_paths(absolute=True, packed=False), f"Unpacked file reference in {sm}")
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    require(len(meshes) == 1 and meshes[0].name == sm, f"Unexpected mesh in {sm}")
    ob = meshes[0]
    require(len(ob.material_slots) == 1 and all(p.material_index == 0 for p in ob.data.polygons),
            f"Incorrect face material assignment {sm}")
    mat = ob.material_slots[0].material
    require(mat.name == f"M_TailorFabric_{key}" and mat.node_tree, f"Incorrect material {sm}")
    nt = mat.node_tree

    def upstream(socket, node_type, port=None):
        require(len(socket.links) == 1, f"Missing input {socket.name} in {mat.name}")
        link = socket.links[0]
        require(link.from_node.type == node_type and (not port or link.from_socket.name == port),
                f"Unexpected connection at {socket.name} in {mat.name}")
        return link.from_node

    out, = [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output]
    bs = upstream(out.inputs["Surface"], "BSDF_PRINCIPLED")
    mix = upstream(bs.inputs["Base Color"], "MIX")
    require(mix.blend_type == "MULTIPLY", f"Missing AO multiply on {sm}")
    separate = upstream(bs.inputs["Roughness"], "SEPARATE_COLOR", "Green")
    require(upstream(bs.inputs["Metallic"], "SEPARATE_COLOR", "Blue") == separate and
            upstream(mix.inputs["B"], "SEPARATE_COLOR", "Red") == separate, f"Incorrect ORM binding {sm}")
    normal = upstream(bs.inputs["Normal"], "NORMAL_MAP")
    maps = {}
    for kind, socket in [("BaseColor", mix.inputs["A"]), ("ORM", separate.inputs["Color"]),
                         ("NormalGL", normal.inputs["Color"])]:
        image = upstream(socket, "TEX_IMAGE", "Color").image
        file = root / "Maps" / f"T_TailorFabric_{key}_{kind}.png"
        require(image and len(image.packed_files) == 1 and image.source == "FILE", f"Missing packed {file.name}")
        require(image.filepath.startswith("//") and Path(bpy.path.abspath(image.filepath)).resolve() == file,
                f"External image path {image.filepath}")
        digest = sha(file.read_bytes())
        require(sha(image.packed_file.data) == digest, f"Packed image mismatch {file.name}")
        require(tuple(image.size) == (1024, 1024) and image.colorspace_settings.name == CHANNELS[kind],
                f"Incorrect resolution or color space {file.name}")
        maps[kind] = dict(path=file.relative_to(root).as_posix(), packedSha256=digest,
                          colorSpace=CHANNELS[kind], dimensions=list(image.size))
    require(len([im for im in bpy.data.images if im.source != "VIEWER"]) == 3, f"Unexpected images {sm}")
    return ob, dict(mesh=sm, path=path.relative_to(root).as_posix(), blendSha256=sha(path.read_bytes()),
                    libraries=[], unpackedPaths=[], material=mat.name, packedMaps=maps,
                    dimensionsCm=[round(float(v) * 100, 2) for v in ob.dimensions],
                    uvMaps=[x.name for x in ob.data.uv_layers], lods=[])


def export_lod(ob, dest, ratio):
    # Same decimation and FBX settings as author_tailoring_fabrics.export_lods.
    dup = ob.copy()
    dup.data = ob.data.copy()
    bpy.context.scene.collection.objects.link(dup)
    bpy.ops.object.select_all(action="DESELECT")
    dup.select_set(True)
    bpy.context.view_layer.objects.active = dup
    if ratio < 0.99:
        dec = dup.modifiers.new("Decimate", "DECIMATE")
        dec.ratio = ratio
        dec.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=dec.name)
    count = sum(len(p.vertices) - 2 for p in dup.data.polygons)
    status = bpy.ops.export_scene.fbx(filepath=str(dest), use_selection=True, object_types={"MESH"},
                                      apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL",
                                      axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
                                      add_leaf_bones=False, bake_anim=False)
    require(status == {"FINISHED"} and dest.is_file(), f"Export failed {dest}")
    bpy.data.objects.remove(dup, do_unlink=True)
    return count


def child(parent, name):
    node, = [n for n in parent.elems if n.id == name]
    return node


def payload(node, key, dtype):
    values = np.asarray(child(node, key).props[0], dtype=dtype)
    require(len(values) and np.isfinite(values).all(), f"Empty or invalid FBX data {key}")
    return values


def fbx_summary(path):
    # Parse binary fields only, never resolve Video/FileName paths or import the scene.
    tree, version = parse_fbx.parse(str(path))
    objects = child(tree, b"Objects")
    geo = child(objects, b"Geometry")
    model = child(objects, b"Model")
    material = child(objects, b"Material")
    uv = child(geo, b"LayerElementUV")
    norms = child(geo, b"LayerElementNormal")
    slots = child(geo, b"LayerElementMaterial")
    smooth = child(geo, b"LayerElementSmoothing")
    vertices = payload(geo, b"Vertices", "<f8").reshape(-1, 3)
    faces = payload(geo, b"PolygonVertexIndex", "<i4")
    uvs = payload(uv, b"UV", "<f8").reshape(-1, 2)
    uv_idx = payload(uv, b"UVIndex", "<i4")
    require(len(uv_idx) == len(faces) and uv_idx.min() >= 0 and uv_idx.max() < len(uvs), "UV coverage")
    index = np.where(faces < 0, -faces-1, faces)
    require(index.min() >= 0 and index.max() < len(vertices) and faces[-1] < 0, "Polygon coverage")
    transform = [str(x.props) for x in child(model, b"Properties70").elems if x.props[0].startswith(b"Lcl ")]
    axes = [str(x.props) for x in child(child(tree, b"GlobalSettings"), b"Properties70").elems
            if b"Axis" in x.props[0] or b"UnitScaleFactor" in x.props[0]]
    name = material.props[1].split(b"\x00")[0].decode()
    streams = {"vertex": vertices, "polygon": faces, "uvPerCorner": uvs[uv_idx],
               "normals": payload(norms, b"Normals", "<f8"),
               "materialIndices": payload(slots, b"Materials", "<i4"),
               "smoothing": payload(smooth, b"Smoothing", "<i4")}
    return dict(fbxVersion=version, material=name, vertexCount=len(vertices), uvCornerCount=len(uv_idx),
                triangles=len(faces) - 2 * int((faces < 0).sum()), dimensionsCm=(np.ptp(vertices, axis=0)*100).round(5).tolist(),
                transform=transform, axisAndUnits=axes, streamSha256={k:sha(v.tobytes()) for k,v in streams.items()})


def main(source, target):
    root = source.absolute()
    out = target.absolute()
    require(root.resolve() == root and out.resolve() == out and not root.is_relative_to(out)
            and not out.is_relative_to(root), "Provide separate, non-linked input and output roots")
    require(bpy.app.version[:2] == (5, 1) and "--disable-autoexec" in sys.argv, "Use Blender 5.1 with --disable-autoexec")
    out.mkdir(parents=True, exist_ok=True)
    require(not any(out.iterdir()), "Use a fresh output directory")
    (out/"Export").mkdir()
    inputs(root, "Blends", [f"SM_TailorFabric_{key}.blend" for key in KEYS])
    inputs(root, "Maps", [f"T_TailorFabric_{key}_{kind}.png" for key in KEYS for kind in CHANNELS])
    report = dict(passed=False, blender=bpy.app.version_string, scriptSha256=sha(Path(__file__).read_bytes()),
                  inputs=str(root), output=str(out), autoexec=False, items={})
    for key in KEYS:
        ob, row = inspect_scene(root, key)
        report["items"]["tailor_fabric_" + key.lower()] = row
        for i, ratio in enumerate(RATIOS):
            suffix = "" if i == 0 else f"_LOD{i}"
            rel = f"Export/{row['mesh']}{suffix}.fbx"
            tri = export_lod(ob, out / rel, ratio)
            row["lods"].append(dict(index=i, ratio=ratio, file=rel, triangles=tri, sha256=sha((out / rel).read_bytes())))
    # Existing exports and manifest are examined only after generation of all 15 files.
    inputs(root, "Export", [Path(lod["file"]).name for row in report["items"].values() for lod in row["lods"]])
    manifest = root / "authoring_manifest.json"
    if manifest.is_file():
        require(manifest.resolve() == manifest and manifest.stat().st_nlink == 1, "Nonlocal manifest")
        rows = json.loads(manifest.read_bytes())["items"]
        reference = {item["item_id"]:item for item in rows}
        require(len(rows) == 5 and reference.keys() == report["items"].keys(), "Manifest must list exactly five fabrics")
        report["manifestSha256"] = sha(manifest.read_bytes())
    for key, row in report["items"].items():
        if manifest.is_file():
            require(reference[key]["dimensions_cm"] == row["dimensionsCm"], f"Dimension mismatch {key}")
        for lod in row["lods"]:
            src = root / lod["file"]
            expected = fbx_summary(src)
            got = fbx_summary(out / lod["file"])
            require(expected == got, f"FBX geometry mismatch {src.name}: {expected} vs {got}")
            require(row["material"] == got["material"] and got["triangles"] == lod["triangles"],
                    f"Material or face count mismatch {src.name}")
            if manifest.is_file():
                require(reference[key]["lods"][f"LOD{lod['index']}"] == lod["triangles"], f"LOD count mismatch {src.name}")
            lod.update(referenceSha256=sha(src.read_bytes()), equivalent=True, geometry=got)
        print("MATCH", key, [v["triangles"] for v in row["lods"]])
    report.update(passed=True, compared=15)
    (out/"report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main(*map(Path, sys.argv[sys.argv.index("--") + 1:]))
