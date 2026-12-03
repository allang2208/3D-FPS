"""Original game prop: 可调式战术后托 (V5 — Spec-Ops Skeleton Quick-Cam).

100% precision hard-surface authoring from approved Design/concept-v5-B.jpg:
- Front angular quick-release adapter with side S-cam lever, serrated dark-crimson lock tab,
  stainless pivot pin, spanner-notched castle nut & 5-pitch receiver extension threads
- Velvet bead-blasted hard-anodized buffer spine with milled side flats, deep pill adjustment
  window and recessed brushed-steel 6-tooth locking rack
- 5-axis CNC brushed titanium-bronze skeletal lower truss with stepped pocket ribs, twin lower
  beam pill slots, rear vertical slot, rear relief ring, recessed stainless QD sling cup,
  sculpted support-hand hook, 3 countersunk hex bolts & serrated internal quick-release paddle
- Monolithic fine-pebbled matte-black adjustable cheek riser with vertical height slot,
  twin countersunk hex bolts & micro-engraved dark-crimson height index tick
- Sculpted rear transition housing with ribbed slide-lock switch, upper micro-slot & steel pin
- Substantial gently contoured ribbed rubber recoil pad on dark alloy backing plate
- Preserves exact 6 UE/HK416 material slots & fit_models.py receiver interface contract

Blender metres, +X forward, +Z up; the stock extends towards -X.
"""
import json
import math
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector

P = Path(__file__).resolve().parents[3]
O = P / 'SourceAssets/LegendaryStock20261006'
attachment_definition = json.loads((O / 'attachment-definition.json').read_text(encoding='utf-8'))
for folder in ('Model', 'Exports', 'Textures'):
    (O / folder).mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
S = bpy.context.scene
S.unit_settings.system = 'METRIC'
S.unit_settings.scale_length = 1.0

groups = {key: [] for key in ('Body', 'Mount', 'CheekRest', 'ButtPad', 'Controls')}
collections = {}
for key in groups:
    coll = bpy.data.collections.new(key)
    S.collection.children.link(coll)
    collections[key] = coll
current = 'Body'

# ---------------------------------------------------------------------------
# Procedural surface maps (1024x1024, OpenGL normal + ORM)
# ---------------------------------------------------------------------------
texture_specs = {}
images = {}
rng = np.random.default_rng(61202)
size = 1024
yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)


def blur_periodic(a, passes):
    for _ in range(passes):
        a = (a * 4 + np.roll(a, 1, 0) + np.roll(a, -1, 0)
             + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 8
    return a


def pebbled_tactical_grain(cells=68):
    # Tactile Magpul-grade molded polymer / rubber pebble texture (~0.52 mm cells) matching Concept B.
    gx, gy = xx / size * cells, yy / size * cells
    ix, iy = gx.astype(np.int32), gy.astype(np.int32)
    jitter = rng.uniform(.18, .82, (cells, cells, 2)).astype(np.float32)
    nearest = np.full((size, size), 10., dtype=np.float32)
    second = nearest.copy()
    for ox in (-1, 0, 1):
        for oy in (-1, 0, 1):
            sx, sy = ix + ox, iy + oy
            delta = jitter[sy % cells, sx % cells]
            distance = np.sqrt((gx - sx - delta[:, :, 0])**2 + (gy - sy - delta[:, :, 1])**2)
            second = np.minimum(second, np.maximum(nearest, distance))
            nearest = np.minimum(nearest, distance)
    valley = np.exp(-np.maximum(second - nearest, 0) * 18.)
    micro = blur_periodic(rng.normal(0, 1, (size, size)).astype(np.float32), 1)
    return .82 - .54 * valley - .24 * np.clip(nearest, 0, 1) + .028 * micro


for family, amplitude, smoothing in [('Coating', .014, 1), ('Rubber', 1.35, 5), ('Metal', .19, 1)]:
    h = blur_periodic(rng.normal(0, 1, (size, size)).astype(np.float32), smoothing)
    h /= max(float(h.std()), .001)
    if family == 'Rubber':
        h = pebbled_tactical_grain(68)
    elif family == 'Metal':
        # Strong directional horizontal CNC brushed grain for smoky titanium-bronze truss & steel rack.
        streak = rng.normal(0, 1, (size, size)).astype(np.float32)
        for _ in range(18):
            streak = (streak * 2 + np.roll(streak, 1, 1) + np.roll(streak, -1, 1)) / 4
        streak /= max(float(streak.std()), .001)
        h = .08 * h + .32 * np.sin(yy * math.tau * 320 / size) + .60 * streak
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * amplitude
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * amplitude
    normal = np.stack((-dx, -dy, np.ones_like(h)), axis=-1)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    rgba_n = np.ones((size, size, 4), dtype=np.float32)
    rgba_n[:, :, :3] = normal * .5 + .5
    rgba_orm = np.ones((size, size, 4), dtype=np.float32)
    if family == 'Rubber':
        rgba_orm[:, :, 1] = np.clip(.90 + (h - .45) * .18, .72, 1.0)
        rgba_orm[:, :, 2] = np.clip(.80 + h * .24, .78, 1.0)
    elif family == 'Metal':
        rgba_orm[:, :, 1] = np.clip(.90 + h * .085, .74, 1.0)
        rgba_orm[:, :, 2] = 1.0
    else:
        rgba_orm[:, :, 1] = np.clip(.90 + h * .018, .86, 1.0)
        rgba_orm[:, :, 2] = 1.0
    for suffix, pixels in [('N', rgba_n), ('ORM', rgba_orm)]:
        name = 'T_TacticalStock_' + family + '_' + suffix
        image = bpy.data.images.new(name, width=size, height=size, alpha=True)
        image.colorspace_settings.name = 'Non-Color'
        image.pixels.foreach_set(pixels.ravel())
        image.filepath_raw = str(O / 'Textures' / (name + '.png'))
        image.file_format = 'PNG'
        image.save()
        image.pack()
        images[(family, suffix)] = image
        texture_specs[name] = {'file': image.filepath_raw, 'kind': suffix, 'size': size,
                               'normal_convention': 'OpenGL' if suffix == 'N' else None}

# Exact 6 material slots preserved for UE5 & HK416 bindings, tuned to Concept B studio PBR values:
settings = [
    ('Stock_Graphite', (.044, .047, .050, 1), .68, .35, 'Coating'),
    ('Stock_Polymer', (.008, .009, .010, 1), .0, .42, 'Coating'),
    ('Stock_Rubber', (.012, .013, .014, 1), .0, .54, 'Rubber'),
    ('Stock_Champagne', (.17, .142, .110, 1), 1., .32, 'Metal'),
    ('Stock_Steel', (.44, .46, .48, 1), 1., .26, 'Metal'),
    ('Stock_RedInset', (.072, .005, .008, 1), .38, .34, 'Coating'),
]
M = {}
for name, color, metal, roughness, family in settings:
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = color
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bs = nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = color
    bs.inputs['Metallic'].default_value = metal
    bs.inputs['Specular IOR Level'].default_value = .28 if family == 'Rubber' else .55
    normal_tex = nodes.new('ShaderNodeTexImage')
    normal_tex.image = images[(family, 'N')]
    normal_map = nodes.new('ShaderNodeNormalMap')
    links.new(normal_tex.outputs['Color'], normal_map.inputs['Color'])
    links.new(normal_map.outputs['Normal'], bs.inputs['Normal'])
    orm = nodes.new('ShaderNodeTexImage')
    orm.image = images[(family, 'ORM')]
    sep = nodes.new('ShaderNodeSeparateColor')
    links.new(orm.outputs['Color'], sep.inputs['Color'])
    if family == 'Rubber':
        grain_color = nodes.new('ShaderNodeVectorMath')
        grain_color.operation = 'SCALE'
        grain_color.inputs[0].default_value = color[:3]
        links.new(sep.outputs['Blue'], grain_color.inputs['Scale'])
        links.new(grain_color.outputs['Vector'], bs.inputs['Base Color'])
    mul = nodes.new('ShaderNodeMath')
    mul.operation = 'MULTIPLY'
    mul.inputs[1].default_value = roughness / .9
    links.new(sep.outputs['Green'], mul.inputs[0])
    links.new(mul.outputs[0], bs.inputs['Roughness'])
    M[name] = mat

# ---------------------------------------------------------------------------
# Calibrated Concept B blueprint coordinate space (1:1 real mm; Z_SHIFT = -2.0)
# Final uniform in-game scale factor applied about receiver datum core center
# (0, 0, -3.0 mm) so Mount stays at x=0 and all 9 guns stay axis-aligned.
# ---------------------------------------------------------------------------
Z_SHIFT = -2.0
STOCK_UNIFORM_SCALE = 1.20
SCALE_PIVOT_M = Vector((0.0, 0.0, -0.003))


def gz(z_g):
    return z_g + Z_SHIFT


def gp(d_g, z_g):
    return (float(d_g), gz(z_g))


def smoothstep(low, high, value):
    t = max(0., min(1., (value - low) / (high - low)))
    return t * t * (3. - 2. * t)


def butt_front_d(z_g):
    """Subtle ergonomic rear contour matching Concept B's clean shoulder profile (~3.0 mm pocket)."""
    u = max(0., min(1., (17.5 - z_g) / 110.0))
    scoop = 3.0 * (math.sin(math.pi * (u ** 0.88)) ** 1.6)
    return 248.5 - 5.2 * u - scoop


# ---------------------------------------------------------------------------
# Hard-surface mesh builders (strictly manifold & non-self-intersecting!)
# ---------------------------------------------------------------------------
def select(ob):
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def register(ob, mat):
    for coll in list(ob.users_collection):
        coll.objects.unlink(ob)
    collections[current].objects.link(ob)
    groups[current].append(ob)
    ob.data.materials.append(M[mat])
    return ob


def finish_bevel(ob, amount, segments=4, angle_deg=26.):
    if amount:
        select(ob)
        mod = ob.modifiers.new('CNC bevel', 'BEVEL')
        mod.width = amount / 1000
        mod.segments = segments
        mod.limit_method = 'ANGLE'
        mod.angle_limit = math.radians(angle_deg)
        mod.use_clamp_overlap = True
        bpy.ops.object.modifier_apply(modifier=mod.name)
    return ob


def solid(name, verts_mm, faces, mat='Stock_Graphite', bevel=0, segments=4):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v / 1000 for v in pt) for pt in verts_mm], [], faces)
    mesh.update()
    ob = bpy.data.objects.new(name, mesh)
    collections[current].objects.link(ob)
    register(ob, mat)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    return finish_bevel(ob, bevel, segments)


def ensure_ccw(profile):
    area = sum(profile[i][0] * profile[(i + 1) % len(profile)][1]
               - profile[(i + 1) % len(profile)][0] * profile[i][1]
               for i in range(len(profile)))
    return list(reversed(profile)) if area < 0 else list(profile)


def side_prism(name, profile, y0, y1, mat='Stock_Graphite', bevel=0, segments=4):
    prof = ensure_ccw(profile)
    n = len(prof)
    verts = [(-d, y, z) for y in (y0, y1) for d, z in prof]
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, n * 2))]
    faces += [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    return solid(name, verts, faces, mat, bevel, segments)


def layered_prism(name, layers, mat='Stock_Graphite', bevel=0, segments=3):
    n = len(layers[0][1])
    verts = []
    for y, prof in layers:
        for d, z in prof:
            verts.append((-d, y, z))
    faces = [tuple(range(n - 1, -1, -1)), tuple(range((len(layers) - 1) * n, len(layers) * n))]
    for li in range(len(layers) - 1):
        a0, b0 = li * n, (li + 1) * n
        for i in range(n):
            j = (i + 1) % n
            faces.append((a0 + i, a0 + j, b0 + j, b0 + i))
    return solid(name, verts, faces, mat, bevel, segments)


def offset_polygon(profile, delta):
    prof = ensure_ccw(profile)
    n = len(prof)
    out = []
    for i in range(n):
        p0 = Vector(prof[(i - 1) % n])
        p1 = Vector(prof[i])
        p2 = Vector(prof[(i + 1) % n])
        e0 = (p1 - p0).normalized()
        e1 = (p2 - p1).normalized()
        n0 = Vector((e0.y, -e0.x))
        n1 = Vector((e1.y, -e1.x))
        bis = n0 + n1
        bis = n0 if bis.length < 1e-6 else bis.normalized()
        denom = max(.50, bis.dot(n0))
        q = p1 + bis * (delta / denom)
        out.append((q.x, q.y))
    return out


def rounded_path(points, radius=2.5, steps=5):
    result = []
    n = len(points)
    for i, pt in enumerate(points):
        p = Vector(pt)
        a = Vector(points[(i - 1) % n])
        b = Vector(points[(i + 1) % n])
        da, db = a - p, b - p
        r = radius[i] if isinstance(radius, (list, tuple)) else radius
        if r <= 1e-4 or da.length < 1e-4 or db.length < 1e-4:
            result.append((p.x, p.y))
            continue
        entry = p + da.normalized() * min(r, da.length * .40)
        leave = p + db.normalized() * min(r, db.length * .40)
        for j in range(steps):
            t = j / (steps - 1)
            q = entry * (1 - t)**2 + p * (2 * t * (1 - t)) + leave * t * t
            if not result or (Vector(result[-1]) - q).length > 0.08:
                result.append((q.x, q.y))
    if len(result) > 2 and (Vector(result[0]) - Vector(result[-1])).length < 0.08:
        result.pop()
    return result


def pill_profile(p0, p1, radius, arc_steps=12):
    a, b = Vector(p0), Vector(p1)
    axis = (b - a).normalized()
    perp = Vector((-axis.y, axis.x))
    pts = []
    for i in range(arc_steps):
        ang = -math.pi * .5 + i * math.pi / (arc_steps - 1)
        pts.append(tuple(b + axis * (radius * math.cos(ang)) + perp * (radius * math.sin(ang))))
    for i in range(arc_steps):
        ang = math.pi * .5 + i * math.pi / (arc_steps - 1)
        pts.append(tuple(a + axis * (radius * math.cos(ang)) + perp * (radius * math.sin(ang))))
    return ensure_ccw(pts)


def circle_profile(center, radius, count=32):
    cx, cz = center
    return [(cx + radius * math.cos(i * math.tau / count),
             cz + radius * math.sin(i * math.tau / count)) for i in range(count)]


def ring_loft(name, rings, mat, bevel=0, closed_uv=True):
    n = len(rings[0])
    verts = [v for row in rings for v in row]
    faces = [tuple(range(n - 1, -1, -1)), tuple(range((len(rings) - 1) * n, len(rings) * n))]
    for i in range(len(rings) - 1):
        for j in range(n):
            k = (j + 1) % n
            faces.append((i * n + j, i * n + k, (i + 1) * n + k, (i + 1) * n + j))
    ob = solid(name, verts, faces, mat, bevel)
    if closed_uv and not bevel:
        uv = ob.data.uv_layers.new(name='SurfaceUV')
        centers = [sum((Vector(v) for v in ring), Vector()) / n for ring in rings]
        longitudinal = [0.]
        arcs = []
        for i, row in enumerate(rings):
            if i:
                longitudinal.append(longitudinal[-1] + (centers[i] - centers[i - 1]).length)
            cumulative = [0.]
            for j in range(n):
                cumulative.append(cumulative[-1] + (Vector(row[(j + 1) % n]) - Vector(row[j])).length)
            arcs.append(cumulative)
        for face in ob.data.polygons:
            js = [ob.data.loops[li].vertex_index % n for li in face.loop_indices]
            wraps = 0 in js and n - 1 in js
            for li in face.loop_indices:
                vi = ob.data.loops[li].vertex_index
                row, j = divmod(vi, n)
                if face.index < 2:
                    p = ob.data.vertices[vi].co
                    axes = [a for a in range(3) if a != max(range(3), key=lambda a: abs(face.normal[a]))]
                    uv.data[li].uv = (p[axes[0]] / .034, p[axes[1]] / .034)
                else:
                    uv.data[li].uv = (arcs[row][n if wraps and j == 0 else j] / 34., longitudinal[row] / 34.)
    return ob


def round_rect(a, b, radius, count=7):
    radius = min(radius, a * .85, b * .85)
    points = []
    for ca, cb, theta in [(a - radius, b - radius, 0), (-a + radius, b - radius, 90),
                          (-a + radius, -b + radius, 180), (a - radius, -b + radius, 270)]:
        for j in range(count):
            angle = math.radians(theta + j * 90 / (count - 1))
            points.append((ca + radius * math.cos(angle), cb + radius * math.sin(angle)))
    return points


def bool_op(target, cutter, operation='DIFFERENCE', solver='EXACT'):
    select(target)
    mod = target.modifiers.new('Boolean op', 'BOOLEAN')
    mod.operation = operation
    mod.solver = solver
    mod.object = cutter
    bpy.ops.object.modifier_apply(modifier=mod.name)
    if cutter in groups[current]:
        groups[current].remove(cutter)
    bpy.data.objects.remove(cutter, do_unlink=True)
    if len(target.data.polygons) == 0:
        raise RuntimeError(f'Boolean {operation} emptied mesh: {target.name}')


def bool_subtract(target, cutter):
    bool_op(target, cutter, 'DIFFERENCE', 'EXACT')


def box(name, d, y, z, length, width, height, mat='Stock_Graphite', bevel=.5, segments=3):
    return side_prism(name, [(d - length / 2, z - height / 2), (d + length / 2, z - height / 2),
                             (d + length / 2, z + height / 2), (d - length / 2, z + height / 2)],
                      y - width / 2, y + width / 2, mat, bevel, segments)


def cyl_y(name, d, y, z, radius, depth, mat='Stock_Steel', count=32, bevel=.25):
    bpy.ops.mesh.primitive_cylinder_add(vertices=count, radius=radius / 1000,
                                        depth=depth / 1000, location=(-d / 1000, y / 1000, z / 1000))
    ob = bpy.context.object
    ob.name = name
    ob.rotation_euler.x = math.pi / 2
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    register(ob, mat)
    return finish_bevel(ob, bevel, 3)


def cyl_x(name, d0, d1, z, radius, mat='Stock_Graphite', count=64, bevel=.45):
    length = abs(d1 - d0)
    mid_d = 0.5 * (d0 + d1)
    bpy.ops.mesh.primitive_cylinder_add(vertices=count, radius=radius / 1000,
                                        depth=length / 1000, location=(-mid_d / 1000, 0, z / 1000))
    ob = bpy.context.object
    ob.name = name
    ob.rotation_euler.y = math.pi / 2
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    register(ob, mat)
    return finish_bevel(ob, bevel, 3)


def make_socket_bolt(name, d, y_surface, side, z, head_r=3.0, height=1.1, mat='Stock_Polymer'):
    """Authentic countersunk black Allen socket-head bolt with real recessed hex drive."""
    depth = height + 1.8
    cy = y_surface + side * (height - depth * 0.5)
    bolt = cyl_y(name, d, cy, z, head_r, depth, mat, count=28, bevel=0.35)
    hex_r = head_r * 0.50
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=6, radius=hex_r / 1000, depth=2.6 / 1000,
        location=(-d / 1000, (y_surface + side * (height + 0.1)) / 1000, z / 1000)
    )
    hcut = bpy.context.object
    hcut.rotation_euler.x = math.pi / 2
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    hcut.data.materials.append(M[mat])
    collections[current].objects.link(hcut)
    bool_subtract(bolt, hcut)
    return bolt


# ===========================================================================
# 1. MOUNT: Angular CNC front adapter, S-cam lever, crimson lock tab, castle nut & threads
# ===========================================================================
current = 'Mount'

# Closed inner receiver datum core (d=0.4..22, y=[-12.6,+12.6], z=[-15.2,+9.2])
# Guarantees 100% seamless zero-gap mating with fit_models.py transition neck on all 9 weapons.
side_prism('Closed front receiver datum core',
           [(0.4, -15.2), (22.0, -15.2), (22.0, 9.2), (0.4, 9.2)],
           -12.6, 12.6, 'Stock_Polymer', .35, 3)

# Front stepped dovetail mounting nose (d=0..22) with crisp sculpted side rails & top step
front_nose = side_prism(
    'Front stepped adapter nose',
    rounded_path([gp(0., -10.5), gp(22., -10.5), gp(22., 8.5), gp(12., 8.5),
                  gp(10.2, 2.5), gp(0., 2.5)], [0.8, 0.5, 0.5, 0.9, 0.9, 0.8], 3),
    -13.5, 13.5, 'Stock_Polymer', 0.85, 3
)
top_u = box('Temporary nose top channel', 10.0, 0, gz(6.5), 22.0, 12.0, 10.0, 'Stock_Polymer', 0)
bool_subtract(front_nose, top_u)
for side in (-1, 1):
    pocket = side_prism('Temporary nose side pocket',
                        pill_profile(gp(10.5, -5.0), gp(18.5, -5.0), 2.8, 8),
                        side * 12.2 if side > 0 else -18.0,
                        18.0 if side > 0 else side * 12.2, 'Stock_Polymer')
    bool_subtract(front_nose, pocket)

# Main angular octagonal front adapter housing block (d=19..43, z_g=-23.2..+14.8)
block_prof = ensure_ccw([
    gp(19.0, -18.5), gp(23.5, -23.2), gp(41.5, -23.2), gp(43.5, -18.0),
    gp(43.5, 12.5), gp(41.0, 14.8), gp(22.5, 14.8), gp(19.0, 11.2),
])
block_chamf = offset_polygon(block_prof, -2.4)
front_block = layered_prism(
    'Front octagonal quick-lock housing',
    [(-17.8, block_chamf), (-15.4, block_prof), (15.4, block_prof), (17.8, block_chamf)],
    'Stock_Polymer', bevel=0
)
finish_bevel(front_block, 0.55, 3)

# Castle nut collar ring (d=41..50, R=15.6) with 4 spanner wrench notches
castle_nut = cyl_x('Front spanner castle nut', 41.0, 50.2, gz(0.0), 15.6, 'Stock_Graphite', 64, 0.55)
for ang_deg in (0, 90, 180, 270):
    rad = math.radians(ang_deg)
    ny = 15.6 * math.cos(rad)
    nz = gz(0.0) + 15.6 * math.sin(rad)
    nc = box('Temporary spanner notch', 47.6, ny, nz, 3.2, 3.6, 3.6, 'Stock_Graphite', 0)
    bool_subtract(castle_nut, nc)

# Receiver extension threaded section (d=49.5..56.5) with 5 crisp concentric V-thread rings
cyl_x('Buffer tube thread root', 49.5, 57.5, gz(0.0), 13.45, 'Stock_Graphite', 64, 0.15)
for idx in range(5):
    td = 50.8 + idx * 1.15
    trings = []
    for dr, rr in [(-0.48, 13.5), (0.0, 14.25), (0.48, 13.5)]:
        row = []
        for j in range(64):
            a = j * math.tau / 64
            row.append((-(td + dr), rr * math.cos(a), gz(0.0) + rr * math.sin(a)))
        trings.append(row)
    ring_loft(f'Buffer tube thread ridge {idx}', trings, 'Stock_Graphite', bevel=0, closed_uv=False)

# Front Quick-Release S-Cam Lever + Stainless Pivot Pin + Serrated Dark-Crimson Lock Tab
for side in (-1, 1):
    cam_pts = rounded_path([
        gp(28.5, 9.2), gp(34.8, 9.2), gp(35.8, 2.0), gp(34.5, -5.5),
        gp(35.8, -16.5), gp(34.2, -19.5), gp(29.0, -19.5), gp(28.2, -13.0),
        gp(29.8, -5.0), gp(28.2, 2.5),
    ], 1.6, 4)
    cam_ob = side_prism('Front quick-release cam lever', cam_pts,
                        min(side * 16.4, side * 20.6), max(side * 16.4, side * 20.6),
                        'Stock_Graphite', 0.95, 4)
    cyl_y('Cam lever upper pivot boss', 31.6, side * 19.6, gz(6.2), 3.6, 3.8, 'Stock_Graphite', 28, 0.85)
    cyl_y('Front stainless hinge pin', 23.8, side * 17.6, gz(-13.6), 2.55, 3.6, 'Stock_Steel', 28, 0.45)

    # Dark anodized burgundy-crimson serrated safety lock tab tucked behind lower cam lever
    side_prism(
        'Front crimson lock tab',
        rounded_path([gp(35.4, -17.5), gp(40.2, -17.5), gp(40.6, -6.5), gp(35.4, -6.5)], 0.7, 3),
        min(side * 16.0, side * 19.4), max(side * 16.0, side * 19.4), 'Stock_RedInset', 0.35, 3
    )
    for s_idx in range(6):
        sz = gz(-15.8 + s_idx * 1.65)
        box('Crimson lock tab serration', 38.2, side * 19.45, sz, 4.1, 0.7, 0.62, 'Stock_RedInset', 0.14, 2)

# ===========================================================================
# 2. BODY: Cylindrical Buffer Spine + Exposed Steel Ratchet Window + CNC Bronze Truss + Rear Housing
# ===========================================================================
current = 'Body'

# --- A. Main Cylindrical Buffer Tube Spine (d=55..228, R=13.7 mm) ---
tube = cyl_x('Hard-anodized buffer tube spine', 55.0, 228.0, gz(0.0), 13.7, 'Stock_Graphite', 72, 0.35)

for side in (-1, 1):
    # Shallow milled oval flat along mid-tube flank (d=75..210)
    flat_pill = pill_profile(gp(83.0, -1.0), gp(205.0, -1.0), 6.2, 12)
    flat_cut = side_prism('Temporary tube milled flat', flat_pill,
                          side * 12.65 if side > 0 else -20.0,
                          20.0 if side > 0 else side * 12.65, 'Stock_Graphite')
    bool_subtract(tube, flat_cut)

    # Deep pill-shaped locking rack window (d=90..138)
    win_pill = pill_profile(gp(93.5, -0.6), gp(135.0, -0.6), 3.4, 14)
    win_flare = offset_polygon(win_pill, 0.75)
    if side > 0:
        w_layers = [(6.5, win_pill), (12.0, win_pill), (13.2, win_flare), (18.0, win_flare)]
    else:
        w_layers = [(-18.0, win_flare), (-13.2, win_flare), (-12.0, win_pill), (-6.5, win_pill)]
    bool_subtract(tube, layered_prism('Temporary locking window cutter', w_layers, 'Stock_Graphite'))

    side_prism('Locking window dark interior wall', pill_profile(gp(93.5, -0.6), gp(135.0, -0.6), 3.3, 12),
               min(side * 6.0, side * 8.0), max(side * 6.0, side * 8.0), 'Stock_Polymer', 0)

    # Exposed Brushed-Steel 6-Tooth Locking Ratchet Bar seated cleanly inside window recess
    rack_pts = [gp(116.5, -3.4), gp(137.5, -3.4), gp(137.5, 2.2)]
    for t_idx in range(6):
        td_r = 135.5 - t_idx * 2.95
        rack_pts.extend([
            gp(td_r, 2.2), gp(td_r - 0.3, 0.6), gp(td_r - 1.45, 0.6), gp(td_r - 1.75, 2.2)
        ])
    rack_pts.extend([gp(116.5, 2.2), gp(115.0, 0.5), gp(115.0, -2.0)])
    rack_y0, rack_y1 = (8.0, 11.65) if side > 0 else (-11.65, -8.0)
    side_prism('Exposed brushed-steel ratchet rack', rack_pts, rack_y0, rack_y1, 'Stock_Steel', 0.18, 2)

# Integral dark graphite under-lug transitioning smoothly from lower tube into the bronze truss
lug_pts = rounded_path([
    gp(68.0, -10.5), gp(80.0, -14.2), gp(85.0, -22.5), gp(93.0, -24.5),
    gp(125.0, -16.5), gp(204.0, -16.5), gp(204.0, -6.5), gp(68.0, -6.5),
], [2.0, 3.0, 2.5, 2.5, 2.0, 1.0, 1.0, 1.0], 4)
side_prism('Under-tube structural transition spine', lug_pts, -9.8, 9.8, 'Stock_Graphite', 1.1, 3)

# --- B. Sculpted Rear Upper Housing Block (MANIFOLD side_prism tucked smoothly under cylindrical crown!) ---
rear_top_pts = [gp(butt_front_d(z_g) - 1.5, z_g) for z_g in np.linspace(14.0, -19.5, 8)]
rear_housing_prof = rounded_path([
    gp(201.0, -19.5), gp(201.0, -9.8), gp(212.5, 0.5), gp(224.5, 10.5), gp(232.0, 14.2),
] + rear_top_pts + [
    gp(203.0, -19.5),
], [2.2, 2.2, 1.8, 2.8, 2.8] + [0.0] * len(rear_top_pts) + [1.2], 4)

rear_housing = side_prism('Rear transition housing block', rear_housing_prof, -16.6, 16.6, 'Stock_Graphite', 0)

# Carve crisp recessed oval pockets for rear slide-lock switch & upper horizontal micro-slot
for side in (-1, 1):
    sw_pocket = pill_profile(gp(210.5, -13.0), gp(227.5, -13.0), 4.6, 12)
    bool_subtract(rear_housing, side_prism('Temp slide switch pocket', sw_pocket,
                                           side * 13.6 if side > 0 else -22.0,
                                           22.0 if side > 0 else side * 13.6, 'Stock_Graphite'))
    up_slot = pill_profile(gp(235.5, 4.2), gp(241.5, 4.2), 1.35, 8)
    bool_subtract(rear_housing, side_prism('Temp rear upper micro-slot', up_slot,
                                           side * 14.6 if side > 0 else -22.0,
                                           22.0 if side > 0 else side * 14.6, 'Stock_Graphite'))
# Smooth CNC edge chamfers around the rear housing & pocket rims!
finish_bevel(rear_housing, 1.15, 4, 30.)

# Smooth cylindrical upper saddle arch blending rear housing seamlessly over the tube crown (zero flat step!)
cyl_x('Rear housing upper collar arch', 220.0, 246.5, gz(1.8), 15.6, 'Stock_Graphite', 64, 0.95)

# --- C. Crown Jewel: 5-Axis CNC Brushed Titanium-Bronze Skeletal Lower Truss ---
# Build as 100% manifold side_prism FIRST, carve all CNC stepped pockets & through-holes,
# then apply clamped C++ bevel modifier so EVERY strut & cutout rim gets buttery CNC highlights!
truss_outer_raw = [
    gp(87.0, -14.5),   # Front-top rounded ear
    gp(92.0, -11.6),   # Top edge front
    gp(164.0, -11.6),  # Top edge under cheek riser
    gp(170.5, -10.4),  # Subtle step up
    gp(197.0, -10.4),  # Top edge before rear housing
    gp(201.0, -19.2),  # Step down under rear slide-lock housing
    gp(238.0, -19.2),  # Under rear housing
    gp(245.5, -20.0),  # Rear-top corner joining buttpad carrier
    gp(243.5, -55.0),  # Rear vertical pillar mid
    gp(241.5, -86.5),  # Rear vertical pillar bottom
    gp(234.0, -90.8),  # Rounded bottom toe
    gp(226.0, -88.2),  # Lower diagonal spine start
    gp(164.0, -56.5),  # Lower diagonal spine
    gp(153.5, -51.5),  # Transition into support-hand hook arch
    gp(147.5, -55.5),  # Hook rear concavity
    gp(141.0, -58.5),  # Hook tip bottom
    gp(136.5, -57.2),  # Hook tip front
    gp(138.0, -54.5),  # Hook tip inner curl
    gp(143.5, -49.5),  # Hook inner throat
    gp(142.5, -42.5),  # Hook upper blend
    gp(133.5, -36.5),  # Front-lower diagonal beam
    gp(106.5, -26.5),  # Front neck bottom
    gp(91.5, -26.5),   # Front ear bottom
    gp(86.5, -21.2),   # Front ear nose
]
truss_radii = [
    3.5, 2.0, 1.4, 1.4, 1.8, 2.2, 1.8, 1.2, 0.8, 3.0, 4.5, 3.0,
    2.5, 3.5, 3.2, 2.0, 1.4, 1.5, 4.0, 3.6, 3.0, 3.0, 4.0, 3.8,
]
truss_prof = rounded_path(truss_outer_raw, truss_radii, 4)

# 100% manifold solid CNC billet block (half-width = 10.6 mm -> 21.2 mm total thickness)
truss = side_prism('CNC Titanium-Bronze Skeletal Truss', truss_prof, -10.6, 10.6, 'Stock_Champagne', 0)


def cut_cnc_stepped_opening(target, hole_pts, hole_radii=None, pocket_pts=None, pocket_radii=None, pocket_depth=1.8):
    """Carve stepped 5-axis CNC machined pocket + through-opening cleanly using strictly manifold prisms."""
    if pocket_pts is not None:
        pprof = rounded_path(pocket_pts, pocket_radii, 4) if pocket_radii is not None else pocket_pts
        for s in (-1, 1):
            y0, y1 = (10.6 - pocket_depth, 16.0) if s > 0 else (-16.0, -(10.6 - pocket_depth))
            bool_subtract(target, side_prism('Temp CNC pocket', pprof, y0, y1, 'Stock_Champagne'))
    hprof = rounded_path(hole_pts, hole_radii, 5) if hole_radii is not None else hole_pts
    bool_subtract(target, side_prism('Temp CNC hole', hprof, -18.0, 18.0, 'Stock_Champagne'))


# Cutout 1: Front triangular CNC lightening bay + recessed rim step
cut_cnc_stepped_opening(
    truss,
    hole_pts=[gp(114.5, -21.2), gp(133.5, -21.2), gp(129.2, -29.6)],
    hole_radii=[2.4, 2.2, 2.6],
    pocket_pts=[gp(110.5, -19.2), gp(136.0, -19.2), gp(131.0, -32.2)],
    pocket_radii=[3.0, 2.6, 3.2],
    pocket_depth=1.7
)

# Cutout 2: Signature large sweeping rear skeletal bay + stepped aerospace rib shelf
cut_cnc_stepped_opening(
    truss,
    hole_pts=[gp(155.0, -21.8), gp(168.0, -19.8), gp(205.5, -23.5), gp(220.5, -25.0),
              gp(230.2, -37.0), gp(228.0, -72.5), gp(222.2, -74.8), gp(158.0, -42.2), gp(152.0, -31.8)],
    hole_radii=[4.5, 4.0, 4.0, 5.2, 6.2, 5.8, 4.8, 4.4, 4.8],
    pocket_pts=[gp(152.5, -19.6), gp(167.5, -17.8), gp(206.0, -21.4), gp(222.5, -23.0),
                gp(232.6, -36.5), gp(230.2, -74.8), gp(222.8, -77.5), gp(155.8, -44.0), gp(149.6, -32.0)],
    pocket_radii=[5.0, 4.5, 4.5, 5.8, 6.8, 6.4, 5.4, 4.8, 5.2],
    pocket_depth=1.8
)

# Cutout 3 & 4: Twin elongated CNC pill lightening slots along lower diagonal beam + recessed groove!
cut_cnc_stepped_opening(
    truss,
    hole_pts=pill_profile(gp(156.0, -45.6), gp(183.5, -59.5), 2.25, 10),
    pocket_pts=pill_profile(gp(155.2, -45.2), gp(184.3, -59.9), 3.4, 10),
    pocket_depth=1.5
)
cut_cnc_stepped_opening(
    truss,
    hole_pts=pill_profile(gp(193.5, -64.5), gp(218.5, -77.0), 2.15, 10),
    pocket_pts=pill_profile(gp(192.7, -64.1), gp(219.3, -77.4), 3.3, 10),
    pocket_depth=1.5
)

# Cutout 5: Sleek vertical CNC lightening pill slot inside the rear vertical pillar!
cut_cnc_stepped_opening(
    truss,
    hole_pts=pill_profile(gp(238.2, -40.8), gp(236.2, -71.8), 1.65, 10),
    pocket_pts=pill_profile(gp(238.3, -40.0), gp(236.1, -72.6), 2.7, 10),
    pocket_depth=1.4
)

# Cutout 6: Upper-rear relief hole inside the bronze truss (d=234.5, z_g=-27.2)
bool_subtract(truss, cyl_y('Temp truss rear hole', 234.5, 0, gz(-27.2), 3.8, 28.0, 'Stock_Champagne', 28, 0))
# Cut QD sling socket bore cleanly through the bronze truss (d=143.2, z_g=-33.0)
bool_subtract(truss, cyl_y('Temp truss QD bore', 143.2, 0, gz(-33.0), 6.1, 28.0, 'Stock_Champagne', 36, 0))

# Countersunk bolt seats on the upper bronze rail (d=92.5, 133.5, 179.5)
for side in (-1, 1):
    for bd, bz, br in [(92.5, -19.8, 3.0), (133.5, -14.8, 2.85), (179.5, -14.8, 2.85)]:
        bool_subtract(truss, cyl_y('Temp bolt seat', bd, side * 10.6, gz(bz), br + 0.65, 2.6, 'Stock_Champagne', 24, 0))

# Apply silky-smooth clamped CNC bevel across ALL outer struts, stepped pockets & cutouts of the truss!
finish_bevel(truss, 1.15, 4, 30.)

# Sculpted raised bronze boss rings around the QD cup & rear relief hole (blend organically into the truss!)
qd_boss = cyl_y('Bronze QD socket boss ring', 143.2, 0, gz(-33.0), 8.6, 21.8, 'Stock_Champagne', 36, 0.85)
bool_subtract(qd_boss, cyl_y('Temp QD boss bore', 143.2, 0, gz(-33.0), 6.05, 28.0, 'Stock_Champagne', 36, 0))

rear_ring = cyl_y('Rear bronze relief boss ring', 234.5, 0, gz(-27.2), 6.6, 22.0, 'Stock_Champagne', 36, 0.8)
bool_subtract(rear_ring, cyl_y('Temp rear ring bore', 234.5, 0, gz(-27.2), 3.9, 28.0, 'Stock_Champagne', 36, 0))
rear_liner = cyl_y('Rear relief dark liner', 234.5, 0, gz(-27.2), 4.05, 20.6, 'Stock_Polymer', 32, 0.35)
bool_subtract(rear_liner, cyl_y('Temp rear liner hole', 234.5, 0, gz(-27.2), 3.3, 28.0, 'Stock_Polymer', 32, 0))

# Bright machined stainless steel QD sling swivel cup seated inside the bronze QD boss
qd_ring = cyl_y('Stainless QD sling swivel cup', 143.2, 0, gz(-33.0), 6.15, 22.0, 'Stock_Steel', 36, 0.5)
bool_subtract(qd_ring, cyl_y('Temp QD inner hole', 143.2, 0, gz(-33.0), 4.35, 28.0, 'Stock_Steel', 36, 0))
cyl_y('QD sling dark inner divider', 143.2, 0, gz(-33.0), 4.5, 6.0, 'Stock_Polymer', 28, 0.2)

# 3 authentic countersunk black Allen bolts seated along the bronze top rail
for side in (-1, 1):
    for bd, bz, br in [(92.5, -19.8, 3.0), (133.5, -14.8, 2.85), (179.5, -14.8, 2.85)]:
        make_socket_bolt('Bronze truss Allen bolt', bd, side * 9.8, side, gz(bz), br, 0.85, 'Stock_Polymer')

# ===========================================================================
# 3. CHEEK REST: Monolithic Pebbled-Polymer Saddle + Vertical Slot + Twin Bolts + Crimson Tick
# ===========================================================================
current = 'CheekRest'

# Build ONE seamless, continuous molded polymer cheek riser (zero horizontal top-vs-skirt seam!)
# Strategy: Loft a clean outer cross-section along Y? Even cleaner: loft along D (d=114..218) where
# every cross-section organically sweeps from the wide crowned top deck down around the tube sides!
# Tuple: (d, top_half_w, z_top, skirt_half_w, z_skirt_bot)
cheek_shell_sections = [
    (114.2,  9.5, 22.6,  8.5, 19.6),
    (116.2, 16.2, 24.0, 14.0, 18.2),
    (120.8, 19.8, 24.4, 16.2, 15.4),
    (128.5, 21.4, 24.4, 16.9, 10.6),
    (137.5, 21.8, 24.4, 17.2,  4.8),
    (143.5, 21.8, 24.4, 17.2, -3.5),
    (147.2, 21.8, 24.4, 17.2, -11.4),
    (156.0, 21.8, 24.4, 17.2, -11.4),
    (165.0, 21.8, 24.4, 17.2, -11.4),
    (174.0, 21.8, 24.4, 17.2, -11.4),
    (182.8, 21.8, 24.4, 17.2, -11.4),
    (186.5, 21.8, 24.4, 17.2, -2.5),
    (193.5, 21.4, 24.4, 17.0,  6.2),
    (203.0, 20.4, 24.4, 16.4, 12.6),
    (211.0, 18.6, 24.3, 15.2, 17.0),
    (215.5, 14.5, 23.6, 12.2, 19.2),
    (217.5,  8.2, 22.2,  7.0, 20.0),
]

cheek_rings = []
n_cr = 64
for d_val, wt, zt, wb, zb in cheek_shell_sections:
    zt_m, zb_m = gz(zt), gz(zb)
    mid_z = 0.5 * (zt_m + zb_m)
    hh = 0.5 * (zt_m - zb_m)
    skirt_blend = smoothstep(4.0, -8.0, zb)
    row = []
    for j in range(n_cr):
        t = -math.pi * 0.5 + j * math.tau / n_cr
        ct, st = math.cos(t), math.sin(t)
        # Wide smooth blend from skirt width wb up to broad convex saddle wt (zero side pinch!)
        top_zone = smoothstep(-0.15, 0.72, st)
        w = wb + (wt - wb) * top_zone
        exp_y = 0.58 if st > 0.25 else (0.38 * skirt_blend + 0.65 * (1.0 - skirt_blend))
        exp_z = 0.48 if st > 0.0 else (0.40 * skirt_blend + 0.65 * (1.0 - skirt_blend))
        y = w * math.copysign(abs(ct) ** exp_y, ct)
        z = mid_z + hh * math.copysign(abs(st) ** exp_z, st)
        row.append((-d_val, y, z))
    cheek_rings.append(row)

cheek = ring_loft('Monolithic contoured cheek riser', cheek_rings, 'Stock_Rubber', bevel=0, closed_uv=False)
select(cheek)
sub = cheek.modifiers.new('Smooth cheek riser', 'SUBSURF')
sub.levels = 2
bpy.ops.object.modifier_apply(modifier=sub.name)

# Hollow out the cylindrical buffer tube passage cleanly underneath!
bool_subtract(cheek, cyl_x('Temp cheek tube channel', 105.0, 225.0, gz(0.0), 13.75, 'Stock_Rubber', 64, 0))
# Cleanly slice flat bottom clearance right above the bronze truss top rail (z_g = -11.45)
bool_subtract(cheek, box('Temp cheek bottom trim', 165.0, 0, gz(-21.45), 115.0, 52.0, 20.0, 'Stock_Rubber', 0))

# Carve the signature vertical height-adjustment pill slot + twin bolt counterbores + red index groove!
vslot_pill = pill_profile(gp(164.5, -1.5), gp(164.5, 14.5), 2.35, 12)
vslot_flare = offset_polygon(vslot_pill, 0.7)
for side in (-1, 1):
    if side > 0:
        vl = [(11.5, vslot_pill), (16.5, vslot_pill), (18.0, vslot_flare), (26.0, vslot_flare)]
    else:
        vl = [(-26.0, vslot_flare), (-18.0, vslot_flare), (-16.5, vslot_pill), (-11.5, vslot_pill)]
    bool_subtract(cheek, layered_prism('Temp cheek vertical slot', vl, 'Stock_Rubber'))

    # Internal vertical guide track rib visible deep inside slot
    box('Internal cheek guide bar', 164.5, side * 13.8, gz(6.0), 3.5, 1.2, 16.5, 'Stock_Graphite', 0.25, 2)

    # Twin large countersunk black Allen clamping bolts flanking the vertical slot (d=151.8 & d=177.2)
    for bd in (151.8, 177.2):
        bool_subtract(cheek, cyl_y('Temp cheek bolt recess', bd, side * 17.8, gz(-3.0), 4.6, 3.6, 'Stock_Rubber', 28, 0))
        cyl_y('Cheek bolt flanged collar', bd, side * 16.65, gz(-3.0), 4.25, 1.6, 'Stock_Polymer', 28, 0.35)
        make_socket_bolt('Cheek riser clamping bolt', bd, side * 17.1, side, gz(-3.0), 3.15, 0.85, 'Stock_Polymer')

    # Iconic micro-engraved dark-crimson vertical height index tick centered right below slot
    bool_subtract(cheek, box('Temp red tick groove', 164.5, side * 17.5, gz(-7.8), 1.35, 2.0, 4.4, 'Stock_Rubber', 0))
    box('Crimson height index witness mark', 164.5, side * 17.0, gz(-7.8), 1.05, 0.85, 4.0, 'Stock_RedInset', 0.12, 2)

# ===========================================================================
# 4. CONTROLS: Hinged Serrated Quick-Release Paddle, Rear Slide-Lock Switch & Cross-Pin
# ===========================================================================
current = 'Controls'

# Hinged Titanium-Bronze Quick-Release Length-Adjustment Paddle (tucked cleanly inside upper main cutout!)
paddle_raw = [
    gp(161.0, -15.5), gp(171.0, -15.5), gp(173.5, -20.0), gp(200.5, -28.0),
    gp(202.0, -31.5), gp(198.5, -32.8), gp(173.0, -24.5), gp(161.0, -23.0),
]
paddle_prof = rounded_path(paddle_raw, [1.0, 1.0, 1.8, 1.4, 1.2, 1.2, 2.0, 1.2], 4)
side_prism('Quick-release length adjustment paddle', paddle_prof, -7.2, 7.2, 'Stock_Champagne', 0.75, 3)

# 6 crisp tactile finger serrations along the underside of the paddle tip
for p_idx in range(6):
    pd = 185.5 + p_idx * 2.5
    pz = gz(-28.4 - p_idx * 0.72)
    box('Paddle finger serration', pd, 0, pz, 1.2, 12.0, 1.15, 'Stock_Champagne', 0.16, 2)

# Rear Recessed Slide-Lock Switch + Stainless Cross-Pin (both sides)
for side in (-1, 1):
    side_prism('Rear slide switch track', pill_profile(gp(210.5, -13.0), gp(227.5, -13.0), 4.4, 12),
               min(side * 13.8, side * 15.6), max(side * 13.8, side * 15.6), 'Stock_Polymer', 0.25, 2)
    side_prism('Rear slide-lock thumb button', pill_profile(gp(211.0, -13.0), gp(220.5, -13.0), 3.45, 12),
               min(side * 15.2, side * 17.8), max(side * 15.2, side * 17.8), 'Stock_Polymer', 0.55, 3)
    for r_idx in range(5):
        rd = 209.0 + r_idx * 1.45
        box('Rear slide switch grip rib', rd, side * 17.85, gz(-13.0), 0.72, 0.72, 5.1, 'Stock_Polymer', 0.14, 2)
    cyl_y('Rear stainless locking pin', 238.5, side * 17.3, gz(-13.6), 2.3, 3.6, 'Stock_Steel', 28, 0.45)

# ===========================================================================
# 5. BUTT PAD: Dark Anodized Alloy Carrier Plate + Shadow Step + Thick Curved Ribbed Rubber Pad
# ===========================================================================
current = 'ButtPad'

pad_width_knots = [
    (-92.5,  6.0),
    (-90.5, 13.5),
    (-86.5, 17.8),
    (-76.0, 19.6),
    (-50.0, 20.6),
    (-15.0, 20.8),
    (  5.0, 20.2),
    ( 12.5, 18.4),
    ( 16.0, 14.5),
    ( 17.8,  8.5),
]


def eval_pad_width(z_g):
    if z_g <= pad_width_knots[0][0]:
        return pad_width_knots[0][1]
    if z_g >= pad_width_knots[-1][0]:
        return pad_width_knots[-1][1]
    for i in range(len(pad_width_knots) - 1):
        a, b = pad_width_knots[i], pad_width_knots[i + 1]
        if a[0] <= z_g <= b[0]:
            prev_k = pad_width_knots[max(0, i - 1)]
            next_k = pad_width_knots[min(len(pad_width_knots) - 1, i + 2)]
            m0 = (b[1] - prev_k[1]) / (b[0] - prev_k[0])
            m1 = (next_k[1] - a[1]) / (next_k[0] - a[0])
            dt = b[0] - a[0]
            t = (z_g - a[0]) / dt
            val = ((2 * t**3 - 3 * t * t + 1) * a[1]
                   + (t**3 - 2 * t * t + t) * dt * m0
                   + (-2 * t**3 + 3 * t * t) * b[1]
                   + (t**3 - t * t) * dt * m1)
            return max(3.5, val)
    return pad_width_knots[-1][1]


def build_butt_plate(name, front_off, depth, w_delta, corner_r, mat, steps=72):
    rings = []
    z_samples = (
        [-92.0, -91.6, -91.0]
        + [-90.2 + i * (106.4 / steps) for i in range(steps + 1)]
        + [16.8, 17.3, 17.6]
    )
    for z_g in z_samples:
        end_dome = min(smoothstep(-92.2, -90.0, z_g), 1. - smoothstep(15.2, 17.7, z_g))
        cap_scale = 0.25 + 0.75 * math.sqrt(max(0.01, end_dome))
        w = max(1.6, (eval_pad_width(z_g) + w_delta) * cap_scale)
        hd = max(0.7, (depth * 0.5) * cap_scale)
        cd = butt_front_d(z_g) + front_off + depth * 0.5
        prof = round_rect(hd, w, min(hd * 0.72, corner_r), 6)
        rings.append([(-(cd + da), y, gz(z_g)) for da, y in prof])
    return ring_loft(name, rings, mat, bevel=0, closed_uv=False)


# Structural dark anodized aluminum rear carrier plate (matches Concept B dark metal carrier!)
build_butt_plate('Rear anodized alloy carrier plate', -4.2, 4.8, -0.5, 1.8, 'Stock_Graphite', steps=72)
# Recessed dark shadow channel right between carrier plate and rubber pad
build_butt_plate('Rear shadow gasket seam', -0.1, 1.8, -1.25, 0.9, 'Stock_Polymer', steps=72)

# Substantial curved matte-black molded rubber recoil pad with plush domed heel/toe & 18 ribs
pad_rings = []
n_pad_c = 64
z_pad_samples = (
    [-92.5, -92.4, -92.15, -91.7, -91.0, -90.0, -88.8, -87.4]
    + list(np.linspace(-86.5, 11.8, 240))
    + [12.6, 13.4, 14.3, 15.2, 16.0, 16.7, 17.25, 17.6, 17.8]
)
for z_g in z_pad_samples:
    z_mm = gz(z_g)
    if z_g > 8.5:
        t_top = min(1., (z_g - 8.5) / 9.3)
        dome = math.sqrt(max(0.008, 1. - t_top * t_top))
    elif z_g < -83.5:
        t_bot = min(1., (-83.5 - z_g) / 9.0)
        dome = math.sqrt(max(0.008, 1. - t_bot * t_bot))
    else:
        dome = 1.0
    w = max(1.8, eval_pad_width(z_g) * (0.16 + 0.84 * dome))
    full_depth = 2.0 + 19.5 * dome
    half_depth = full_depth * 0.5
    front_d = butt_front_d(z_g) + 0.9 + (1.0 - dome) * 3.0
    center_d = front_d + half_depth
    row = []
    for j in range(n_pad_c):
        angle = math.pi + j * math.tau / n_pad_c
        cs, sn = math.cos(angle), math.sin(angle)
        y = w * math.copysign(abs(sn) ** .62, sn)
        depth = half_depth * math.copysign(abs(cs) ** .56, cs)
        facing = smoothstep(.36, .70, cs)
        ynorm = abs(y) / max(w, .01)
        center_mask = 1. - smoothstep(.66, .78, ynorm)
        row_mask = smoothstep(-87.5, -82.5, z_g) * (1. - smoothstep(8.0, 12.5, z_g))
        groove = sum(math.exp(-((z_g - level) / .65) ** 2) for level in np.arange(-83.0, 10.5, 5.2))
        border = math.exp(-((ynorm - .77) / .028) ** 2)
        depth -= facing * row_mask * (1.55 * groove * center_mask + 0.55 * border)
        row.append((-(center_d + depth), y, z_mm))
    pad_rings.append(row)

pad = ring_loft('Ergonomic ribbed rubber recoil pad', pad_rings, 'Stock_Rubber')
pad['SoftSurface'] = True
for face in pad.data.polygons:
    face.use_smooth = True

# ===========================================================================
# UVs, Weighted Normals, Triangulation & Authoring Metadata
# ===========================================================================
def author_uv_and_normals(ob):
    select(ob)
    mesh = ob.data
    # Safety clean: strip any None material slots if a boolean left an unused slot
    for idx in range(len(mesh.materials) - 1, -1, -1):
        if mesh.materials[idx] is None:
            mesh.materials.pop(index=idx)
    if not mesh.uv_layers:
        uv = mesh.uv_layers.new(name='SurfaceUV')
        for face in mesh.polygons:
            axis = max(range(3), key=lambda i: abs(face.normal[i]))
            axes = [i for i in range(3) if i != axis]
            for li in face.loop_indices:
                v = mesh.vertices[mesh.loops[li].vertex_index].co
                # Tile scale 0.032m gives crisp fine pebbled grain on cheek/rubber & subtle brushed metal grain
                uv.data[li].uv = (v[axes[0]] / .032, v[axes[1]] / .032)
    if not ob.get('SoftSurface', False):
        for face in mesh.polygons:
            face.use_smooth = True
        bm = bmesh.new()
        bm.from_mesh(mesh)
        for edge in bm.edges:
            edge.smooth = len(edge.link_faces) == 2 and edge.calc_face_angle(0) < math.radians(46)
        bm.to_mesh(mesh)
        bm.free()
        mod = ob.modifiers.new('Weighted planar normals', 'WEIGHTED_NORMAL')
        mod.keep_sharp = True
        mod.weight = 50
        bpy.ops.object.modifier_apply(modifier=mod.name)
    tri = ob.modifiers.new('Final tangent triangulation', 'TRIANGULATE')
    tri.keep_custom_normals = True
    bpy.ops.object.modifier_apply(modifier=tri.name)


def apply_uniform_scale(ob, scale, pivot):
    if abs(scale - 1.0) < 1e-6:
        return
    mesh = ob.data
    for v in mesh.vertices:
        v.co = pivot + (v.co - pivot) * scale
    # Keep pre-authored curved UV maps (e.g. rubber recoil pad) at real physical grain size.
    for uv_layer in mesh.uv_layers:
        for loop_uv in uv_layer.data:
            loop_uv.uv = (loop_uv.uv[0] * scale, loop_uv.uv[1] * scale)
    mesh.update()


for part in groups.values():
    for ob in part:
        apply_uniform_scale(ob, STOCK_UNIFORM_SCALE, SCALE_PIVOT_M)
        author_uv_and_normals(ob)

shoulder_d_mm = butt_front_d(-35.0) + 22.0


def scale_pt_m(pt):
    v = SCALE_PIVOT_M + (Vector(pt) - SCALE_PIVOT_M) * STOCK_UNIFORM_SCALE
    return (v.x, v.y, v.z)


SOCKETS = {
    'Mount': (0, 0, 0),
    'Forward': (.02, 0, 0),
    'CheekRest': scale_pt_m((-0.165, 0, gz(24.4) / 1000)),
    'ShoulderContact': scale_pt_m((-shoulder_d_mm / 1000, 0, gz(-35.0) / 1000)),
}
for name, location in SOCKETS.items():
    marker = bpy.data.objects.new(name, None)
    S.collection.objects.link(marker)
    marker.location = location
    marker.empty_display_size = .01
    marker['Purpose'] = 'Game asset attachment datum, not a manufactured interface'

S['DisplayName'] = '可调式战术后托'
S['Rarity'] = 'legendary'
S['Stage'] = 'ModelOnly'
S['Reference'] = 'Design/concept-v5-B.jpg (Spec-Ops Skeleton Quick-Cam Tactical Stock)'
S['AxisContract'] = '+X forward; stock extends -X; mount origin 0,0,0'
S['HostFit'] = 'Master geometry; per-weapon adapters are authored separately by fit_models.py'
S['VisualRevision'] = 'V5: Spec-Ops Skeleton Quick-Cam full redesign (Concept B)'
bpy.ops.wm.save_as_mainfile(filepath=str(O / 'Model/TacticalStock_Editable.blend'))


def combine(name, objects):
    copies = []
    for original in objects:
        ob = original.copy()
        ob.data = original.data.copy()
        S.collection.objects.link(ob)
        copies.append(ob)
    bpy.ops.object.select_all(action='DESELECT')
    for ob in copies:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = copies[0]
    if len(copies) > 1:
        bpy.ops.object.join()
    ob = bpy.context.object
    ob.name = name
    S.cursor.location = (0, 0, 0)
    bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
    return ob


def export(ob, sockets):
    select(ob)
    path = O / 'Exports' / (ob.name + '.fbx')
    bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, object_types={'MESH'},
                             axis_forward='-Y', axis_up='Z', add_leaf_bones=False,
                             bake_anim=False, mesh_smooth_type='FACE', use_tspace=True)
    ob.data.calc_loop_triangles()
    return {'fbx': str(path), 'triangles': len(ob.data.loop_triangles),
            'slots': [m.name for m in ob.data.materials if m is not None],
            'sockets_ue_cm': {name: [x * 100, -y * 100, z * 100] for name, (x, y, z) in sockets.items()}}


models = {}
assembly = combine('SM_TacticalStock_Assembly', [ob for group in groups.values() for ob in group])
models[assembly.name] = export(assembly, SOCKETS)
select(assembly)
bpy.ops.export_scene.gltf(filepath=str(O / 'Model/TacticalStock_Assembly.glb'),
                          export_format='GLB', use_selection=True, export_yup=True)
bpy.data.objects.remove(assembly, do_unlink=True)
for name, objects in groups.items():
    ob = combine('SM_TacticalStock_' + name, objects)
    models[ob.name] = export(ob, SOCKETS if name == 'Body' else {})
    bpy.data.objects.remove(ob, do_unlink=True)

integration = attachment_definition.get('integration', {})
report = {
    'display_name': attachment_definition['option']['name'],
    'id': attachment_definition['option']['id'],
    'visual_revision': 'V5_specops_skeleton_conceptB_scale120',
    'uniform_scale': STOCK_UNIFORM_SCALE,
    'shoulder_curve': {
        'profile': '3.0 * sin(pi * clamp((17.5-z_g)/110.0, 0, 1)^0.88)^1.6 mm subtle ergonomic contour',
        'scope': 'Rear anodized alloy carrier, dark gasket & ribbed rubber pad share unified profile',
        'mount_preserved': True,
        'reference': 'Design/concept-v5-B.jpg',
    },
    'rarity': attachment_definition['rarity'],
    'card_color': attachment_definition['card_color'],
    'stage': integration.get('status', 'model_and_stats_defined'),
    'attachment_definition': str(O / 'attachment-definition.json'),
    'stats': attachment_definition['option']['stats'],
    'reference': str(O / 'Design/concept-v5-B.jpg'),
    'source': str(O / 'Model/TacticalStock_Editable.blend'),
    'forward_axis': '+X',
    'units': 'Blender metres; UE centimetres',
    'mount_origin': 'Closed front adapter contact plane, 0,0,0',
    'part_frame': 'All parts share assembly origin; no additional offsets',
    'models': models,
    'textures': texture_specs,
    'materials': [dict(name=n, color=c, metallic=m, roughness=r, family=f)
                  for n, c, m, r, f in settings],
    'provenance': 'Original Blender 5.1 CNC hard-surface geometry and procedural PBR maps authored from approved Concept B (Spec-Ops Skeleton Quick-Cam).',
    'host_fitted': bool(integration.get('supported_definitions')),
    'runtime_integrated': integration.get('runtime_enabled', False),
    'game_tested': False,
    'fitted_models': integration.get('fitted_models'),
    'supported_definitions': integration.get('supported_definitions', []),
    'adjustment_stage': 'Authored mechanical adjustment hardware; no gameplay animation implemented',
    'lod_policy': 'Authored close-up geometry only; no automatic decimation applied',
}
(O / 'authoring.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print('TACTICAL_STOCK_V5_EXPORTED ' + json.dumps({k: v['triangles'] for k, v in models.items()}))
