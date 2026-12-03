"""Replace the Red Ridge game exterior's R14 fin with an inline rear collar."""
import json
from pathlib import Path
import sys

import bpy
import numpy as np


R14 = Path(__file__).resolve().parents[1] / "IronSturgeonR14"
sys.path.insert(0, str(R14))
from build_exterior import coordinates, export_game
from stock_trim import _roof, _swatch


CAP = "Blunt graphite face and rolled bezel"
SPINE = "Continuous rolled silhouette"
CREST = "04 Back crest and ruby arch"
STEM = "AKM_RedRidge_R15"


def cap_center(cap):
    vertices = coordinates(cap)
    end = vertices[:, 1].min()
    bezel = vertices[np.abs(vertices[:, 1] - end) < 1e-6]
    return ((bezel.min(axis=0) + bezel.max(axis=0)) / 2).tolist()


def build_collar(parts, material, collection):
    graph = bpy.context.evaluated_depsgraph_get()
    skin = [parts[name].evaluated_get(graph) for name in (SPINE, CREST)]
    base = coordinates(skin[0])
    center = float(.5 * (base[:, 0].min() + base[:, 0].max()))
    rear = float(base[:, 1].max())
    top = _roof(skin, center, rear - .030, base[:, 2].max() + .08)

    # An embedded broad shoulder fills the original sloping crest. The aft
    # quarter stays level across the short exposed space to the dressed stock.
    # Stations are measured from the last plane of the inherited shell.
    stations = (
        (-.0320, .0135, .0160), (-.0240, .0163, .0200),
        (-.0150, .0190, .0250), (-.0050, .0188, .0290),
        (+.0015, .0179, .0290), (+.0050, .0170, .0265),
        (+.0115, .0168, .0240), (+.0124, .0168, .0240),
        (+.0140, .0169, .0240), (+.0200, .0168, .0230),
        (+.0230, .0162, .0223), (+.0250, .0156, .0215),
    )
    # The broad center of the crown is flat. Wine and copper occupy only
    # chamfer/side strips, preserving a continuous graphite top line.
    profile = ((-.76, 0), (.76, 0), (.95, .13), (1., .23),
               (1., .39), (.98, .46), (.96, .78), (.77, 1.),
               (-.77, 1.), (-.96, .78), (-.98, .46), (-1., .39),
               (-1., .23), (-.95, .13))
    n = len(profile)
    vertices = [(center + x * width, rear + dy, top - drop * height)
                for dy, width, height in stations for x, drop in profile]
    faces, face_uvs = [], []

    def cap(index, reverse):
        order = list(range(n))
        if reverse:
            order.reverse()
        faces.append([index * n + k for k in order])
        face_uvs.append([_swatch("graphite", .5 + .40 * profile[k][0],
                                 .12 + .76 * (1. - profile[k][1])) for k in order])

    cap(0, True)
    length = stations[-1][0] - stations[0][0]
    for i in range(len(stations) - 1):
        u0, u1 = [.04 + .92 * (row[0] - stations[0][0]) / length
                  for row in stations[i:i + 2]]
        for k in range(n):
            h = (k + 1) % n
            faces.append((i*n + k, i*n + h, (i+1)*n + h, (i+1)*n + k))
            finish = "graphite" if k in (0, 1, 2, 3, 11, 12, 13) else "satin"
            if 2 <= i <= 8 and k in (3, 11):
                finish = "wine"
            if i == 6 and k in (1, 2, 3, 4, 10, 11, 12, 13):
                finish = "copper"
            face_uvs.append([_swatch(finish, u, v) for u, v in
                             ((u0, .12), (u0, .86), (u1, .86), (u1, .12))])
    cap(len(stations) - 1, False)

    name = "R15 | Inline graphite stock collar"
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(material)
    mesh.update()
    uv = mesh.uv_layers.new(name="ReferenceFinish")
    for face, corners in zip(mesh.polygons, face_uvs, strict=True):
        for loop, coord in zip(face.loop_indices, corners, strict=True):
            uv.data[loop].uv = coord
    collar = bpy.data.objects.new(name, mesh)
    collection.objects.link(collar)
    dy, width, depth = stations[-1]
    return collar, {
        "collar_end_center": [center, rear + dy, top - depth / 2],
        "collar_end_roof": [center, rear + dy, top],
        "collar_end_bottom": [center, rear + dy, top - depth],
        "rear_body_plane_y": rear,
        "roof_height": top,
        "collar_end_half_width": width,
        "collar_extension_from_rear_body": dy,
    }


def author(source, destination):
    destination.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(source))
    old = bpy.data.objects["R14 | Straight graphite stock spine"]
    collection = old.users_collection[0]
    bpy.data.objects.remove(old, do_unlink=True)
    collection.name = "15 Red Ridge | inline collar"
    parts = {obj.name: obj for obj in bpy.context.scene.objects if obj.type == "MESH"
             and not any(c.name.startswith("90 ") for c in obj.users_collection)}
    collar, donor = build_collar(parts, bpy.data.materials["RR_HexReliefFinish"], collection)
    donor["muzzle_cap_center"] = cap_center(parts[CAP])
    parts[collar.name] = collar
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = collar
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(destination / (STEM + "_Master.blend")), relative_remap=True)
    triangles, slots, _, _ = export_game(list(parts.values()), destination, STEM)
    record = {
        "revision": "R15_InlineMounts",
        "source": source.as_posix(),
        "fbx": STEM + "_Exterior.fbx",
        "glb": STEM + "_Exterior.glb",
        "material": "RR_HexReliefFinish",
        "atlas": (source.parent / "Textures").as_posix(),
        "forward_length_factor": 1.4,
        "source_parts": {"muzzle_cap_center": CAP, "collar": collar.name, "rear_body": [SPINE, CREST]},
        "donor_landmarks": donor,
        "sockets": {"RR_VisualMuzzleSeat": "muzzle_cap_center", "RR_VisualStockSeat": "collar_end_center",
                    "RR_VisualStockRoof": "collar_end_roof"},
        "editable_parts": len(parts), "triangles": triangles, "material_slots": slots,
    }
    marker = destination / "R15_SurfaceReady.json"
    tmp = marker.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, indent=2) + "\n", encoding="utf8")
    tmp.replace(marker)
    print("RED_RIDGE_R15_READY", donor, flush=True)


if __name__ == "__main__":
    source, destination = sys.argv[sys.argv.index("--") + 1:]
    author(Path(source).resolve(), Path(destination).resolve())
