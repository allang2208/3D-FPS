"""Place the original Red Ridge illustration skins on the longer game exterior."""

import math
from pathlib import Path
import runpy

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


AKM = Path(__file__).resolve().parents[1]
ART = runpy.run_path(str(AKM / "IronSturgeonR7/build_exterior.py"))
SWATCH = runpy.run_path(str(AKM / "IronSturgeonR14/stock_trim.py"))["_swatch"]
FRONT_SKIN = ("Inlaid longitudinal fascia L", "Inlaid longitudinal fascia R",
              "Continuous crown", "Continuous undercut")
ILLUSTRATION_GROUPS = {"01", "02", "03", "04", "05", "06"}
SCUTES = {"01 Nose leaf", "02 Long swept leaf", "03 Mid swept leaf",
          "04 Back crest and ruby arch"}
DONOR_PREFIXES = ("Ember reveal ", "Rolled wine fold ", "Swept carbon underleaf ",
                  "Polished arch lip ", "Front garnet return ", "Ruby crest ",
                  "Ruby satellite ", "Pewter satellite ")
JOINT = -.645
OVERLAP = .0006


def smooth(a, b, value):
    f = min(1., max(0., (value - a) / (b - a)))
    return f * f * (3. - 2. * f)


def lerp(a, b, amount):
    return a + (b - a) * amount


def station(y):
    # Move the illustration nose forward into the R15 cap. Ease the strain
    # out before the hexagon arch; the entire jewellery group stays rigid.
    distance = max(0., -.085 - y)
    ease = .055
    run = distance * distance / (2 * ease) if distance < ease else distance - ease / 2
    return y - .417 * run


class SkinFit:
    def __init__(self, crown, sole, flanks):
        graph = bpy.context.evaluated_depsgraph_get()
        self.roof = BVHTree.FromObject(crown, graph)
        self.top = max(p.co.z for p in crown.data.vertices)
        self.bottom = min(p.co.z for p in sole.data.vertices)
        # The R13 fascia has a locally raised arris. Use its plain forward
        # shoulder for the outside measurement, then reserve room for the lips.
        self.half = max(abs(p.co.x) for obj in flanks for p in obj.data.vertices
                        if -.635 < p.co.y < -.54)

    def vertex(self, coordinate):
        x, old_y, old_z = coordinate
        if old_y >= -.085:
            return x, old_y, old_z
        y = station(old_y)
        px = 39. + (old_y + .515) * 2092. / .665
        sample = ART["sample"]
        top_px = sample(ART["TOP"], px)
        bottom_px = sample(ART["BOTTOM"], px)
        old_top = ART["yz"](px, top_px)[1]
        old_bottom = ART["yz"](px, bottom_px)[1]
        t = min(1., max(0., (old_z - old_bottom) / (old_top - old_bottom)))
        py = lerp(bottom_px, top_px, t)
        old_base = ART["radius"](px, py)
        old_width = sample(ART["WIDTH"], px)
        fit = 1. - smooth(-.19, -.085, old_y)

        # Transport the underlying curvature and the *signed* physical offset
        # from that surface separately. Thus a thin lip remains a thin lip
        # even where the original tip is much narrower than the new body.
        base = lerp(old_base, (self.half - .0049) * old_base / old_width, fit)
        fraction = min(1., abs(x) / old_base)
        side = math.copysign(base * fraction + max(0., abs(x) - old_base), x)
        bottom = lerp(old_bottom, self.bottom, fit)
        top = lerp(old_top, self.top - .00365, fit)
        z = lerp(bottom, top, t) + max(0., old_z - old_top) + min(0., old_z - old_bottom)

        # Seat the crown only inside the R11 rear foot pocket. Both the
        # existing feet and the little graphite cover farther forward survive.
        seat = (smooth(-.206, -.187, y) * (1. - smooth(-.103, -.087, y))
                * (1. - smooth(.024, .029, abs(side))) * smooth(.65, .98, t))
        if seat > 0.:
            hit, _, _, _ = self.roof.ray_cast((side, y, .18), (0., 0., -1.))
            if hit is not None:
                q = abs(x) / ART["radius"](px, top_px)
                dome = .0027 * max(0., 1. - q*q)
                scute_rise = .00095 * min(1., max(0., (1.08-q)/.33))
                z += seat * (hit.z - top - dome - scute_rise)
        return side, y, z


def crop(obj, y, keep_rear):
    """Retain the intersected UVs. The joint band closes the assembled cut."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.bisect_plane(
        bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces),
        plane_co=(0., y, 0.), plane_no=(0., 1., 0.), dist=1e-8,
        clear_inner=keep_rear, clear_outer=not keep_rear,
    )
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def illustrated(name):
    return (name in SCUTES or name == "Continuous rolled silhouette"
            or name.startswith(DONOR_PREFIXES))


def load_skins(master, collection, fit, material):
    with bpy.data.libraries.load(str(master), link=False) as (source, target):
        target.objects = [name for name in source.objects if illustrated(name)]
    objects = []
    for obj in target.objects:
        mesh = obj.data
        min_y = min(p.co.y for p in mesh.vertices)
        max_y = max(p.co.y for p in mesh.vertices)
        if station(max_y) < JOINT - OVERLAP:
            bpy.data.objects.remove(obj, do_unlink=True)
            continue
        mesh.materials.clear()
        mesh.materials.append(material)
        collection.objects.link(obj)
        for p in mesh.vertices:
            p.co = fit.vertex(p.co)
        mesh.update()
        if station(min_y) < JOINT - OVERLAP:
            crop(obj, JOINT - OVERLAP, keep_rear=True)
        objects.append(obj)
    return objects


def section(objects, y, center_z, directions):
    # Ray samples pick the outermost skin, including a passing raised wine
    # fold. The machined trim can then follow both actual cut sections.
    graph = bpy.context.evaluated_depsgraph_get()
    trees = [BVHTree.FromObject(obj, graph) for obj in objects
             if min(v.co.y for v in obj.data.vertices) < y < max(v.co.y for v in obj.data.vertices)]
    center = Vector((0., y, center_z))
    radii = []
    for direction in directions:
        origin = center + .15 * direction
        distances = [tree.ray_cast(origin, -direction)[3] for tree in trees]
        radii.append(.15 - min(d for d in distances if d is not None))
    return radii


def bind_lead(lead, restored, fit, collection, material):
    count = 120
    dirs = [Vector((math.cos(math.tau*i/count), 0., math.sin(math.tau*i/count)))
            for i in range(count)]
    center_z = (fit.bottom + fit.top) * .5
    lo, hi = JOINT - .0031, JOINT + .0024
    front = section(lead, lo, center_z, dirs)
    rear = section(restored, hi, center_z, dirs)
    # Small returns bury each edge on its own surface. The outermost ring
    # bridges the two without extending the end bezel or its cap plane.
    rows = ((0., -.00030), (0., .00022), (.15, .00063),
            (.41, .00078), (.49, .00030), (.56, .00034),
            (.64, .00068), (.81, .00062), (1., .00020), (1., -.00030))
    verts = []
    for u, rim in rows:
        center = Vector((0., lerp(lo, hi, u), center_z))
        for i, direction in enumerate(dirs):
            verts.append(center + (lerp(front[i], rear[i], u) + rim) * direction)
    faces, corners = [], []
    for j in range(len(rows)-1):
        for i in range(count):
            k = (i+1) % count
            faces.append((j*count+i, (j+1)*count+i, (j+1)*count+k, j*count+k))
            finish = "graphite"
            if j == 4:
                finish = "copper" if abs(dirs[i].x) > .70 and dirs[i].z < .35 else "satin"
            corners.append([SWATCH(finish, .1+.8*u, .5+.38*math.sin(math.tau*v/count))
                            for u, v in ((rows[j][0], i), (rows[j+1][0], i),
                                         (rows[j+1][0], i+1), (rows[j][0], i+1))])
    mesh = bpy.data.meshes.new("R16 | Graphite and copper lead binding")
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(material)
    mesh.update()
    uv = mesh.uv_layers.new(name="ReferenceFinish")
    for polygon, uvs in zip(mesh.polygons, corners, strict=True):
        polygon.use_smooth = True
        for loop, xy in zip(polygon.loop_indices, uvs, strict=True):
            uv.data[loop].uv = xy
    binding = bpy.data.objects.new(mesh.name, mesh)
    collection.objects.link(binding)
    return binding


def restore_body(parts, early_master, r7_material, current_material):
    """Restore the original bilateral scutes, folds and jewellery to the R15 shell."""
    parts = list(parts)
    by_name = {obj.name: obj for obj in parts}
    lead = [by_name[name] for name in FRONT_SKIN]
    fit = SkinFit(by_name["Continuous crown"], by_name["Continuous undercut"], lead[:2])
    collection = bpy.data.collections.new("16 Red Ridge | Reference sculpture")
    bpy.context.scene.collection.children.link(collection)
    removed = [obj for obj in parts if any(group.name[:2] in ILLUSTRATION_GROUPS
                                           for group in obj.users_collection)]
    kept = [obj for obj in parts if obj not in removed]
    replaced = [obj.name for obj in removed]
    for obj in removed:
        bpy.data.objects.remove(obj, do_unlink=True)
    restored = load_skins(early_master, collection, fit, r7_material)
    bpy.context.view_layer.update()
    binding = bind_lead(lead, restored, fit, collection, current_material)
    for obj in lead:
        crop(obj, JOINT + OVERLAP, keep_rear=False)
    details = {
        "early_master": Path(early_master).as_posix(),
        "illustration_objects": [obj.name for obj in restored],
        "replaced_rear_objects": replaced,
        "original_reference_uvs": True,
        "graphite_lead_joint_y": JOINT,
        "binding": binding.name,
        "rigid_illustration_from_y": -.085,
        "retained_current_parts": [obj.name for obj in kept],
    }
    return kept + restored + [binding], details
