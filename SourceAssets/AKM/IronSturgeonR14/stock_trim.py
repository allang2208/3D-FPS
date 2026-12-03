"""Author the single rear ornamental spine of the Red Ridge game exterior."""

from pathlib import Path
import runpy

import bpy
from mathutils import Vector


_LAYOUT = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                             "IronSturgeonR13/receiver_layout.py"))
_STOCK_ART = {
    "skeleton": "ReferenceStock5080_20260912/DetailRefine/akm/SM_SkeletonStock.fbx",
    "core_stock": "CoreStock20260914/Meshy0914005605/AKM/SM_CoreStock.fbx",
    "qr_performance": "MeshyPerformanceStock20260913/AKM/SM_PerformanceStock.fbx",
    "tactical_telescopic": "TelescopicAllGunsRepair20261015/Final/AKM/SM_AKM_Telescopic_Matched.fbx",
    "legendary_adjustable_tactical_stock": "LegendaryStock20261006/Integration/Exports/SM_TacticalStock_AKM.fbx",
}


def _swatch(finish, u, v):
    if finish == "copper":
        return .343 + .112*u, .214 + .013*v
    if finish == "satin":
        return .357 + .156*u, .044 + .018*v
    (u0, u1, v0, v1), (dx, dy) = _LAYOUT["SIGHTS"][finish]
    return (u0 + (u1-u0)*u + dx/_LAYOUT["W"],
            v0 + (v1-v0)*v + dy/_LAYOUT["H"])


def _roof(objects, x, y, above):
    hits = []
    for obj in objects:
        inverse = obj.matrix_world.inverted()
        at = inverse @ Vector((x, y, above))
        down = inverse.to_3x3() @ Vector((0, 0, -1))
        hit, pos, _, _ = obj.ray_cast(at, down)
        if hit:
            hits.append((obj.matrix_world @ pos).z)
    if not hits:
        raise ValueError("Missing art surface under rear trim at " + str((x, y)))
    return max(hits)


def add_stock_trim(parts, material):
    """Return the new exterior object and a JSON-compatible art record."""
    by_name = {obj.name: obj for obj in parts}
    graph = bpy.context.evaluated_depsgraph_get()
    spine = by_name["Continuous rolled silhouette"].evaluated_get(graph)
    crest = by_name["04 Back crest and ruby arch"].evaluated_get(graph)
    context = next(obj for obj in bpy.context.scene.objects
                   if obj.type == "MESH" and obj.name.startswith("Existing project AKM"))
    factory = context.evaluated_get(graph)

    corners = [spine.matrix_world @ Vector(point) for point in spine.bound_box]
    x_min, x_max = min(p.x for p in corners), max(p.x for p in corners)
    unit = x_max - x_min
    center = .5*(x_min + x_max)
    rear = max(p.y for p in corners)
    above = max(p.z for p in corners) + unit
    start = rear - .60*unit
    length = 1.49*unit
    deck = _roof((spine, crest), center, start - .10*unit, above)
    rail = .19*unit
    half = .143*unit

    # Upper and lower station tracks form one continuous mesh. The long top
    # facets remain horizontal while the single swept terminal turns down into
    # the overlapping side silhouettes of the installed game-art variants.
    # Each tuple gives upper/lower progress, width, descent and lip drop.
    stations = (
        (0.,    0.,    .80, 0.,   .13),
        (.045,  .045,  .89, 0.,   0.),
        (.165,  .165, 1.04, 0.,   0.),
        (.177,  .177, 1.04, 0.,   0.),
        (.290,  .290, 1.00, 0.,   0.),
        (.390,  .390,  .95, 0.,   0.),
        (.512,  .512,  .91, 0.,   0.),
        (.622,  .532,  .93, .12,  0.),
        (.743,  .581, 1.00, .52,  0.),
        (.816,  .608, 1.06, .80,  0.),
        (.878,  .637, 1.11, 1.,   0.),
        (.905,  .653, 1.12, 1.,   0.),
        (.918,  .666, 1.12, 1.,   0.),
        (.966,  .695, 1.08, 1.,   0.),
        (1.,    .725,  .97, .89, .25),
    )
    vertices, faces, face_uvs = [], [], []
    rings = []
    for top_s, foot_s, breadth, descent, lip in stations:
        top_y = start + top_s*length
        foot_y = start + foot_s*length
        top = deck - lip*rail
        bottom = deck-rail
        if descent:
            # The donor is only a height reference. The narrow underside nests
            # within the wood artwork as well as the five aftermarket profiles.
            foot_half = .40*breadth*half
            skin = min(_roof((factory,), center+offset, foot_y, above)
                       for offset in (-foot_half, 0., foot_half))
            bottom += descent*(skin-.012*unit-bottom)
        width = half*breadth
        # Clockwise in the x/z drawing. The lower facet tapers laterally as
        # well as longitudinally so the descending end reads as a folded fin.
        right = (
            (.68, top_y, top),
            (.91, top_y, top-.13*rail),
            (1., top_y, top-.27*rail),
            (1., top_y, top-.58*rail),
            (.85, top_y, top-.71*rail),
            (.61, foot_y, bottom+.11*rail),
            (.39, foot_y, bottom),
        )
        ring = [(center-width*right[0][0], top_y, top)]
        ring += [(center+width*side, y, z) for side, y, z in right]
        ring += [(center-width*side, y, z) for side, y, z in reversed(right[1:])]
        rings.append(ring)
        vertices.extend(ring)

    n = len(rings[0])

    def cap(index, reverse):
        ring = rings[index]
        floor = min(p[2] for p in ring)
        ceiling = max(p[2] for p in ring)
        # The rear wall first inclines, then drops vertically at its toe.
        # Separate strips preserve those planes through FBX triangulation.
        for row in range(n//2-1):
            order = [(-row) % n, 1+row, 2+row, (-row-1) % n]
            if reverse:
                order.reverse()
            faces.append([index*n+k for k in order])
            face_uvs.append([_swatch("graphite", .50+.33*(ring[k][0]-center)/half,
                                     .08+.82*(ring[k][2]-floor)/(ceiling-floor))
                             for k in order])

    cap(0, True)
    for i in range(len(rings)-1):
        a, b = stations[i][0], stations[i+1][0]
        for k in range(n):
            h = (k+1) % n
            faces.append((i*n+k, i*n+h, (i+1)*n+h, (i+1)*n+k))
            finish = "graphite"
            if k in (1, 2, 12, 13) and i in (3, 4):
                finish = "wine"
            if k in (4, 6, 7, 8, 10):
                finish = "satin"
            if i in (2, 11) and k in (0, 1, 2, 3, 4, 10, 11, 12, 13):
                finish = "copper"
            # Position in the swatch follows the shaft continuously. The
            # diagonal on the descending facets uses the same grain direction.
            v0, v1 = .12, .84
            if k > n//2:
                v0, v1 = v1, v0
            face_uvs.append([_swatch(finish, u, v) for u, v in
                             ((.06+.88*a, v0), (.06+.88*a, v1),
                              (.06+.88*b, v1), (.06+.88*b, v0))])
    cap(len(rings)-1, False)

    name = "R14 | Straight graphite stock spine"
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(material)
    mesh.update()
    uv = mesh.uv_layers.new(name="ReferenceFinish")
    for face, coordinates in zip(mesh.polygons, face_uvs, strict=True):
        for loop, coord in zip(face.loop_indices, coordinates, strict=True):
            uv.data[loop].uv = coord
    obj = bpy.data.objects.new(name, mesh)
    collection = bpy.data.collections.new("14 Red Ridge | rear ornament")
    bpy.context.scene.collection.children.link(collection)
    collection.objects.link(obj)
    return [obj], {
        "art": "one graphite spine with a level crown and a swept terminal",
        "material": material.name,
        "factory_art": context.name,
        "stock_sources_relative_to_SourceAssets": dict(_STOCK_ART),
        "stock_fit": "shared overlapping silhouette at the short terminal across all five replacements and the factory art",
        "mesh_objects": [obj.name],
    }
