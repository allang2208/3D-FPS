"""Black Falcon R5: photo-faithful receiver and dust cover, matte black finish.

Changes against R4 (handguard geometry is kept, it was already traced from the photo):
  * Receiver details move to the gun's RIGHT side (-x, the photographed side). R1-R4 had a fake
    selector rib on the left side (+x), mirrored relative to the photo; it is removed.
  * Dust cover rebuilt from the photo profile: full picatinny rail body, 45 deg shoulder chamfer,
    dark side groove, lower wall, stepped seam; on the right side the cover edge rises over the
    ejection port so the factory bolt carrier / charging handle stay visible (photo x 585-678).
  * Factory rivets and the right-side selector lever show through the skin as on the real rifle.
  * Both flanks: magazine-guide oval dimple and magwell band; right side: selector notch.
  * Finish: matte black (see ../Surface/surfaces.py).

Photo mapping (deskewed full photo, ref rotate -19.15 deg, expand):
  Y = -9.54 + (x - 381) * 0.0955      Z = 1.2 + (448 - y) * 0.0955   (flank, y >= 385)
  Upper cover bands above y = 385 are compressed so the rail top stays at the R1-R4 optic seat (9.76).

blender -b --factory-startup -P build.py
"""
import hashlib
import importlib.util
import json
from math import cos, pi, sin
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import delaunay_2d_cdt

HERE = Path(__file__).resolve().parent
AKM = HERE.parents[1]


def module_at(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


r = module_at("bf_r1_mesh", AKM / "BlackFalconR1/build_exterior.py")
ART = r.ART.parent
SOURCE = ART / "R4/Body/AKM_BlackFalcon_R4_Master.blend"
OUT = ART / "R5/Body"
PROFILE = ART / "R5/Surface/finish-profile.json"
COAT, STEEL, POLY, BAND, LINER = "BF_Coat", "BF_Steel", "BF_Polymer", "BF_ForeBand", "BF_Liner"
RIGHT, LEFT = -1, 1
FLANK = 2.15          # outer face of the receiver flank plates (from C); covers the factory
                      # receiver's upper band (|x| 2.131, Z 5.0-7.0) that showed through at 2.07
W = 2.22              # dust cover half width
TOP = 8.85            # cover shoulder top (rail body sits 8.78-9.50, teeth to 9.76)

REMOVE_PREFIX = ("Upper cover", "Receiver •", "Cover • blued crown edge", "Cover • satin crest")


def PX(x):
    return -9.54 + (x - 381.) * .0955


def PZ(y):
    return 1.2 + (448. - y) * .0955


# ---------------------------------------------------------------- helpers
def smooth(t):
    t = max(0., min(1., t))
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def seam(Y):
    """Receiver top edge / dust-cover lower edge (photo y 404.5 -> 391.5 -> 398).
    Mid section is lifted to 6.80 so the factory selector lever (top edge ~6.75) stays below it."""
    if Y <= .30:
        return 5.35
    if Y <= 1.82:
        return lerp(5.35, 6.80, (Y - .30) / 1.52)
    if Y <= 9.85:
        return 6.80
    if Y <= 10.0:
        return lerp(6.80, 5.98, (Y - 9.85) / .15)
    return 5.98


def port_edge(Y):
    """Right side only: the dust cover lower edge rises over the ejection port (photo x 585-678),
    leaving the animated factory bolt carrier and charging handle exposed below it."""
    if Y <= 9.6:
        return seam(Y)
    if Y <= 10.3:
        return lerp(seam(9.6), 7.80, smooth((Y - 9.6) / .7))
    return 7.80


def cover_top(Y):
    pts = [(-9.45, 6.10), (-9.35, 6.26), (-8.0, 7.95), (-6.75, TOP)]
    if Y >= pts[-1][0]:
        return TOP
    return r.interpolate(Y, pts)


def cover_half(Y, lo):
    # Field photo (2nd reference) shows the side band is a deep continuous channel that steps up
    # 45 deg at the front of the selector cut (photo-1 x 583-590) and runs above the ejection port.
    # Channel floor (W - .28 = 1.94) starts where the factory cover has narrowed below 1.88
    # (Z 7.50 left / 7.45 right), so the factory dust cover never shows through the channel.
    t = smooth((Y - 9.6) / .7)                      # rear profile -> front profile
    a = lerp(7.48, 7.92, t)
    b = lerp(8.15, 8.35, t)
    d1 = .28
    c = lerp(8.20, 8.45, t)
    d3 = 0.
    e = c + .02
    w = W if Y > -9.0 else lerp(2.05, W, (Y + 9.45) / .45)
    half = [(w - .15, lo), (w, lo + .06), (w, a), (w - d1, a + .04), (w - d1, b - .04),
            (w, b), (w, c), (w - d3, c + .03), (w - d3, e), (1.30, TOP), (1.0, TOP)]
    floor = lo
    out = []
    for i, (x, z) in enumerate(half):          # keep a valid stack above a raised lower edge
        floor = max(floor + (.004 if i else 0.), z if i == 0 else max(z, floor + .004))
        out.append((x, floor))
    T = cover_top(Y)
    if T < TOP - 1e-6:                               # rear chamfer: compress the band stack
        k = (T - lo) / (TOP - lo)
        out = [(x, lo + (z - lo) * k) for x, z in out]
    return out


def cover_ring(Y):
    lo_l, lo_r = seam(Y), port_edge(Y)
    left = cover_half(Y, lo_l)                       # +x, unseen side: full cover
    right = cover_half(Y, lo_r)                      # -x, photographed side: open ejection port
    # The underside closes at the port edge height so the bolt group stays visible through the port.
    return left + [(-x, z) for x, z in reversed(right)] + [(1.5, max(lo_l, lo_r))]


def cover_material(seg, n_half):
    k = seg if seg < n_half - 1 else (2 * n_half - 2 - seg)
    if seg == n_half - 1 or seg == 2 * n_half - 1:
        return COAT
    if k == 3:
        return LINER                                 # channel floor: deepest, darkest
    return BAND if k in (2, 4, 7) else COAT


def build_cover():
    stations = [-9.45, -9.35, -9.15, -8.9, -8.45, -8.0, -7.4, -6.75, -5.5, -2.0, .30, .80, 1.30, 1.82,
                5.0, 9.6, 9.85, 10.0, 10.3, 13.5, 16.6]
    rings = [(Y, cover_ring(Y)) for Y in stations]
    n = len(rings[0][1])
    pts = [(r.C + x, Y, z) for Y, ring in rings for x, z in ring]
    faces = [tuple(reversed(range(n))), tuple(range(len(pts) - n, len(pts)))]
    mats = [COAT, COAT]
    half = n // 2
    for s in range(len(rings) - 1):
        for j in range(n):
            faces.append((s * n + j, s * n + (j + 1) % n, (s + 1) * n + (j + 1) % n, (s + 1) * n + j))
            mats.append(cover_material(j, half))
    r.make("R5 Cover • photo profile dust cover", pts, faces, mats, .02)


def build_rail():
    side = [(-6.75, 8.78), (16.25, 8.78), (16.25, 9.50), (-5.80, 9.50)]
    r.prism("R5 Cover • picatinny rail body", [(r.C - 1.05, y, z) for y, z in side],
            [(r.C + 1.05, y, z) for y, z in side], BAND, .03)
    # crisp 1.0 cm pitch teeth; top stays at 9.76 (optic seat)
    pic_teeth("R5 Cover • rail tooth", -5.25, 16.05, lambda y: 9.50, .81, COAT, h=.26)


def build_front_plates():
    """Skirts over the sides of the factory rear-sight block (Y 16.5-24, |x| <= 1.97 below Z 9.5)
    so the photographed rail line runs continuously from the dust cover into the handguard.
    The block top and the sight leaf stay exposed for the iron sights."""
    for side in (RIGHT, LEFT):
        # right side starts behind the factory charging handle (Y 16.5-19.5, |x| <= 2.17)
        y0 = 19.7 if side == RIGHT else 16.45
        poly = [(y0, 5.98), (y0, 8.78), (23.6, 8.78), (24.2, 8.3), (24.2, 7.0), (20.1, 7.0), (20.1, 5.98)]
        if side == RIGHT:
            poly = [(y0, 7.0), (y0, 8.78), (23.6, 8.78), (24.2, 8.3), (24.2, 7.0)]
        band = [(y0, 8.22), (y0, 8.78), (23.6, 8.78), (23.95, 8.5), (23.95, 8.22)]
        r.plate(f"R5 Cover • sight block skirt {side}", poly, side, 2.0, W, COAT, .03)
        r.plate(f"R5 Cover • sight block rail band {side}", band, side, 2.0, W + .008, BAND, 0)


def build_flanks():
    outline = [(-9.27, 1.10), (-9.51, 1.43), (-9.54, 5.0), (-9.40, 5.42), (.30, 5.42), (1.82, 6.86),
               (9.85, 6.86), (10.0, 6.04), (16.9, 6.04), (19.34, 5.85), (20.07, 5.12), (20.08, 2.11),
               (18.97, 1.54), (14.75, 1.42), (13.81, 1.08), (2.05, 1.00), (.88, .91), (-6.92, .93)]
    for side in (RIGHT, LEFT):
        r.plate(f"R5 Receiver • stamped flank {side}", outline, side, 1.81, FLANK, COAT, .065)
        # trigger-pin rivet (photo x491 y441): the factory head (|x| 2.12) is now under the skin
        rivet(f"R5 Receiver • trigger pin rivet {side}", side, PX(491), PZ(441), .29, FLANK - .01)


def circle(y, z, rad, n=28):
    return [(y + rad * cos(2 * pi * i / n), z + rad * sin(2 * pi * i / n)) for i in range(n)]


def rivet(name, side, y, z, rad, face):
    prof = [(1.0, -.03), (1.0, .0), (.96, .045), (.80, .095), (.52, .13)]
    n = 20
    verts = []
    for rr, h in prof:
        verts.extend((r.C + side * (face + h * rad / .3), y + rad * rr * cos(2 * pi * i / n),
                      z + rad * rr * sin(2 * pi * i / n)) for i in range(n))
    verts.append((r.C + side * (face + .14 * rad / .3), y, z))
    faces = [tuple(range(n - 1, -1, -1))]
    for j in range(len(prof) - 1):
        for i in range(n):
            faces.append((j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i))
    top = (len(prof) - 1) * n
    for i in range(n):
        faces.append((top + i, top + (i + 1) % n, len(verts) - 1))
    r.make(name, verts, faces, COAT)


class Surface:
    """Ray-cast the retained (R2/R4) parts to seat details on their actual outer faces."""

    def __init__(self):
        dg = bpy.context.evaluated_depsgraph_get()
        verts, polys = [], []
        for o in bpy.context.scene.objects:
            if o.type != "MESH":
                continue
            m = o.evaluated_get(dg).to_mesh()
            off = len(verts)
            verts.extend(o.matrix_world @ v.co for v in m.vertices)
            polys.extend([off + i for i in p.vertices] for p in m.polygons)
            o.evaluated_get(dg).to_mesh_clear()
        self.tree = BVHTree.FromPolygons(verts, polys)

    def face(self, side, y, z, default):
        origin = Vector(((r.C + side * 6.) * .01, -y * .01, z * .01))
        hit = self.tree.ray_cast(origin, Vector((-side, 0, 0)), .1)
        if hit[0] is None:
            return default
        return abs(hit[0].x * 100 - r.C)


RIVETS = [((401, 409), .32), ((434, 425), .29), ((491, 441), .29), ((540, 432.5), .27),
          ((561, 422), .34), ((636, 428), .31), ((673, 407), .31)]


# The factory receiver's own rivet heads (|x| 2.11-2.23) and the right-side selector lever
# (|x| up to 2.72) stand proud of the flank skin (2.07) and match the photographed rivet and
# selector layout within ~0.6 cm, so they are left visible instead of duplicated in the shell.
# The selector and charging handle are factory parts and may animate.
def build_details():
    for side in (RIGHT, LEFT):
        # magazine-guide oval dimple: raised rim with a dark recessed floor
        r.plate(f"R5 Receiver • oval rim {side}", r.capsule(12.09, 3.21, 2.77, 1.15), side, 2.0, FLANK + .035, COAT, .03)
        r.plate(f"R5 Receiver • oval floor {side}", r.capsule(12.09, 3.21, 2.30, .70), side, 2.0, FLANK + .039, LINER, .015)
        band = [(6.12, 1.30), (6.12, 2.25), (17.7, 2.25), (18.06, 1.85), (18.06, 1.30)]
        r.plate(f"R5 Receiver • magwell band {side}", band, side, 2.0, FLANK + .10, COAT, .025)


def build_tactical_rails():
    """Modern tactical chassis rails (gameplay mounts, see Work/AKMModernChassis20261204):
      lower rail  y 23-47 (covers the angled foregrip crown), x +-1.05 about C, body z 1.32..0.98, teeth down to 0.76
      right rail  y 38-46, -x side, base |x-C| 2.55..2.95, teeth to 3.17 (mount face), z 4.10 +-1.05"""
    side = [(23.0, .98), (47.0, .98), (47.0, 1.32), (23.0, 1.32)]
    r.prism("R5 Tactical • lower rail body", [(r.C - 1.05, y, z) for y, z in side],
            [(r.C + 1.05, y, z) for y, z in side], STEEL, .03)
    pic_teeth("R5 Tactical • lower rail tooth", 23.26, 46.8, lambda y: .98, .80, STEEL, down=True)
    base = [(38.0, 3.05), (46.0, 3.05), (46.0, 5.15), (38.0, 5.15)]
    r.plate("R5 Tactical • right rail body", base, RIGHT, 2.55, 2.95, STEEL, .03)
    y = 38.26
    n = 0
    while y + .48 <= 45.8:
        r.plate(f"R5 Tactical • right rail tooth {n + 1:02}", [(y, 3.30), (y + .48, 3.30), (y + .48, 4.90), (y, 4.90)],
                RIGHT, 2.95, 3.17, STEEL, .03)
        y += 1.0
        n += 1
    for yy in (39.0, 45.0):                                  # M-LOK screw heads
        r.plate(f"R5 Tactical • right rail screw {yy:.0f}", circle(yy, 4.10, .17, 18), RIGHT, 2.94, 3.0, BAND, .01)


def build_right_side(surface):
    s = RIGHT
    # Selector notch in the dust cover edge (photo x 549-579, deep shadow). It sits above the
    # factory lever's stop (|x| 2.39) so it reads as an opening rather than a bump.
    slot = [(6.50, 6.80), (6.50, 7.05), (9.40, 7.05), (9.40, 6.80)]
    r.plate("R5 Receiver • selector notch", slot, s, W - .02, W + .015, LINER, 0)
    # The photographed 'PS-1' knob is an aftermarket charging handle. The game keeps the factory
    # charging handle (animated bolt group), so no static knob is modelled over its path.


def finish_materials(profile):
    for name, surface in profile["slots"].items():
        mat = bpy.data.materials[name]
        loaded = {}
        for tag in ("BaseColor", "NormalGL", "ORM"):
            path = Path(surface[tag])
            image = bpy.data.images.load(str(path), check_existing=False)
            image.name = path.stem
            image.colorspace_settings.name = "sRGB" if tag == "BaseColor" else "Non-Color"
            image.pack()
            loaded[tag] = image
        for node in mat.node_tree.nodes:
            if node.type == "NORMAL_MAP":
                node.inputs["Strength"].default_value = 1.0
            elif node.type == "TEX_IMAGE" and node.image:
                tag = next((k for k in loaded if k in node.image.name), None)
                if tag:
                    node.image = loaded[tag]
        mat.diffuse_color = {COAT: (.034, .037, .043, 1), BAND: (.018, .020, .023, 1),
                             LINER: (.014, .015, .017, 1), STEEL: (.031, .033, .037, 1)}[name]


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


VENT_THICKNESS = {"broad satin flank": .30, "rolled lower edge": .24, "upper folded shoulder": .22,
                  "turned underface": .22, "inset dorsal shadow band": .14}


def vent_panel_factory(m):
    """R4 body_panel with real slot walls.

    Field photo: the M-LOK windows, lower slits and round holes are clean through-cuts in a ~3 mm
    aluminium wall with a small bright edge break. R4 used a 0.15-0.17 cm skin with a 0.03 cm lip;
    R5.3 uses the wall depths above, a 45-degree edge chamfer (~0.6 mm) in the skin finish and
    straight satin walls down to the back face."""
    def body_panel(sign, title, first, last, top, bottom_edge, at_width, holes, face_mat,
                   thickness, detail=(), lip_finish=None, edge_tone=None):
        thickness = VENT_THICKNESS.get(title, thickness)
        grid_u = []
        g = first + 1.6
        while g < last - 1.0:
            grid_u.append(round(g, 3))
            g += 2.6
        # outline vertices at every grid column, so no sliver triangles form along the panel edges
        stations = sorted({first, last, *[u for u in m.STEPS if first < u < last], *grid_u})
        outline = [(u, top(u)) for u in stations] + [(u, bottom_edge(u)) for u in reversed(stations)]
        apertures = [(kind, *m.a.pocket(kind, mark)) for kind, mark in holes]
        loops = [outline, *[x[2] for x in apertures]]
        coords, constraints = [], []
        for loop in loops:
            start = len(coords)
            coords.extend(Vector(uv) for uv in loop)
            constraints.extend((start + j, start + (j + 1) % len(loop)) for j in range(len(loop)))
        for u in stations:
            for v in [f(u) for f in detail]:
                if top(u) + .05 < v < bottom_edge(u) - .05 and not any(m.r.inside((u, v), q) for _, _, q in apertures):
                    coords.append(Vector((u, v)))
        # Even Steiner grid: short, well-shaped triangles across the curved folds. Long fans from the
        # slot rims to the outline produced faceted 'spokes' around the holes in the UE render.
        boxes = [(min(p[0] for p in q) - 1.0, max(p[0] for p in q) + 1.0,
                  min(p[1] for p in q) - 1.0, max(p[1] for p in q) + 1.0) for _, _, q in apertures]
        for u in grid_u:
            span = bottom_edge(u) - top(u)
            for t in (.25, .5, .75):
                v = top(u) + t * span
                if span > .4 and not any(b[0] < u < b[1] and b[2] < v < b[3] for b in boxes):
                    coords.append(Vector((u, v)))
        for _, (cx, cy), q in apertures:               # a halo ring just outside every opening
            wx = max(p[0] for p in q) - min(p[0] for p in q)
            wh = max(p[1] for p in q) - min(p[1] for p in q)
            for i in range(0, len(q), 2):
                pu, pv = q[i]
                hu = cx + (pu - cx) * (1 + 1.6 / wx)
                hv = cy + (pv - cy) * (1 + 1.6 / wh)
                if top(hu) + .1 < hv < bottom_edge(hu) - .1 and \
                        not any(m.r.inside((hu, hv), o) for _, _, o in apertures):
                    coords.append(Vector((hu, hv)))
        xy, _, tris, _, _, _ = delaunay_2d_cdt(coords, constraints, [], 0, 1.e-6)

        def point(u, v, d=0.):
            return (m.r.C + sign * (at_width(u, v) - d), m.Y(u), m.Z(v))
        vertices = [point(*p) for p in xy] + [point(*p, thickness) for p in xy]
        faces, mats = [], []

        def face(idx, mat):
            faces.append(idx)
            mats.append(mat)
        wall = edge_tone or BAND
        for tri in tris:
            uv = sum((xy[i] for i in tri), Vector((0., 0.))) / len(tri)
            if m.r.inside(uv, outline) and not any(m.r.inside(uv, q) for _, _, q in apertures):
                face(tuple(tri), face_mat)
                face(tuple(i + len(xy) for i in reversed(tri)), wall)

        def connect(old, new, size, mat):
            for i in range(size):
                j = (i + 1) % size
                face((old + i, old + j, new + j, new + i), mat)
        start = len(vertices)
        for d in (0., thickness):
            vertices.extend(point(u, v, d) for u, v in outline)
        connect(start, start + len(outline), len(outline), face_mat)
        for kind, (cx, cy), loop in apertures:
            wx = max(u for u, v in loop) - min(u for u, v in loop)
            wh = max(v for u, v in loop) - min(v for u, v in loop)
            ch = .62 if kind == "main" else .45            # photo px (~0.06 / 0.045 cm)
            rings = ((0., 0., None), (ch, .055, lip_finish or face_mat), (ch, thickness - .015, wall),
                     (ch + .25, thickness, wall))
            last = None
            for inset, d, mat in rings:
                ring = len(vertices)
                for u, v in loop:
                    vertices.append(point(cx + (u - cx) * (1 - 2 * inset / wx), cy + (v - cy) * (1 - 2 * inset / wh), d))
                if last is not None:
                    connect(last, ring, len(loop), mat)
                last = ring
        obj = m.r.make("R5 " + title + (" / R" if sign > 0 else " / L"), vertices, faces, mats, weighted=False)
        obj["visible_cells"] = len(apertures)
        mesh = obj.data
        # any skin triangle that recalc_face_normals turned inward is reversed back outward
        import bmesh as _bm
        bm = _bm.new()
        bm.from_mesh(mesh)
        inward = []
        for bf in bm.faces:
            if bf.normal.x * sign < 0:
                co = bf.calc_center_median()
                u_ = 80 + (-co.y * 100 - m.a.BACK) / m.a.FREQ
                v_ = 199 - (co.z * 100 - 1.36) / .098
                if abs(sign * (co.x * 100 - m.r.C) - at_width(u_, v_)) <= .012:
                    inward.append(bf)
        if inward:
            _bm.ops.reverse_faces(bm, faces=inward)
        bm.to_mesh(mesh)
        bm.free()
        obj["reversed_skin_faces"] = len(inward)
        loop_normals = [c.vector.copy() for c in mesh.corner_normals]

        def analytic(co):
            u = 80 + (-co.y * 100 - m.a.BACK) / m.a.FREQ
            v = 199 - (co.z * 100 - 1.36) / .098
            on = abs(sign * (co.x * 100 - m.r.C) - at_width(u, v)) <= .009
            vs = max(top(u) + .06, min(bottom_edge(u) - .06, v))
            du = (at_width(u + .035, vs) - at_width(u - .035, vs)) / (.07 * m.a.FREQ)
            dz = (at_width(u, vs - .035) - at_width(u, vs + .035)) / .00686
            return on, Vector((sign, du, -dz)).normalized()
        # Every triangle lying on the analytic skin gets the analytic normal at all three corners,
        # independent of its own (sliver-prone) facet normal; chamfers and walls stay faceted.
        for f in mesh.polygons:
            corners = [(li, *analytic(mesh.vertices[mesh.loops[li].vertex_index].co)) for li in f.loop_indices]
            if not all(on for _, on, _ in corners) or f.normal.x * sign < .2:
                continue
            f.use_smooth = True
            for li, _, n in corners:
                loop_normals[li] = n
        mesh.normals_split_custom_set(loop_normals)
        return obj
    return body_panel


def liners_factory(m):
    """Slot backing with a rounded tube profile behind the window row (barrel / gas piston read).

    Physically lit (dark steel, roughness ~0.36) instead of R4's painted bounce and satin folds."""
    def liners():
        horizontal = [(60, 2.05), (78, 2.07), (112, 2.015), (153, 1.951), (181, 1.885), (220, 1.82),
                      (233, 1.70), (249, 1.20), (265, 1.28), (277, 1.44), (288, 1.67), (295, 1.81),
                      (300, 1.86), (308, 1.86), (315, 1.80), (324, 1.63), (336, 1.35), (347, 1.15),
                      (371, 1.15), (400, 1.05)]
        stations = sorted(set(m.STEPS) | {u for u, _ in horizontal} |
                          {130, 151, 164, 188, 208, 237, 253, 268, 284, 300, 326, 341, 359})
        # window row v 166.5-176.9: a 0.13 cm round bulge centred on it, falling away to the slits
        prof = [(-.080, 151.5), (-.020, 158.8), (.030, 163.4), (.085, 166.2), (.118, 168.9), (.128, 171.6),
                (.116, 174.3), (.075, 176.6), (-.040, 178.8), (-.275, 181.6), (-.405, 187.2), (-.48, 192.7),
                (-.57, 197.5), (-.69, 198.6)]
        curves = []
        for u in stations:
            w = m.pick(u, horizontal)
            top_v = max(151.5, m.shoulder(u) + 1.3)
            end_v = min(198.6, m.bottom(u) - .42)
            ring = [(w + dx, m.Z(top_v + (v - 151.5) * (end_v - top_v) / (198.6 - 151.5))) for dx, v in prof]
            curves.append((m.Y(u), ring + [(-x, z) for x, z in reversed(ring)]))
        veil = m.r.loft("R5 slot backing tube profile", curves, LINER, .013)
        for f in veil.data.polygons:
            f.use_smooth = True
    return liners


def pic_teeth(prefix, y0, y1, z_of_y, half, mat, pitch=1.0, tooth=.48, h=.22, down=False):
    """Crisp MIL-STD-1913 style teeth: flat top, 45-degree side bevels, sharp cross slots.
    Replaces R1/R4's rounded 'scale' tiles. Units cm, y forward. down=True hangs them below z."""
    sgn = -1. if down else 1.
    y = y0
    n = 0
    while y + tooth <= y1 + 1e-6:
        z = z_of_y(y + tooth / 2)
        b = .055                                   # top edge bevel
        ring = [(half, 0.), (half, h - .06), (half - .06, h), (-half + .06, h), (-half, h - .06), (-half, 0.)]
        ring_in = [(x * (half - b) / half, zz) for x, zz in ring]
        stations = [(y, [(x * .985, z + sgn * zz * .82) for x, zz in ring_in]),
                    (y + b * .8, [(x, z + sgn * zz) for x, zz in ring]),
                    (y + tooth - b * .8, [(x, z + sgn * zz) for x, zz in ring]),
                    (y + tooth, [(x * .985, z + sgn * zz * .82) for x, zz in ring_in])]
        r.loft(f"{prefix} {n + 1:02}", stations, mat, .008)
        y += pitch
        n += 1
    return n


def upper_skin_factory(m):
    """Handguard top (the curved 'flowing' upper structure), R4 recipe with field-photo fixes:
      * straight, parallel upper band and crown (R4 pinched the band to 1.48 between u 240-258 and
        lifted/dipped the roofline where the photo-1 optic and light hid it),
      * one long nose roll-off starting at u 352 instead of u 317,
      * the whole upper skin in the anodised handguard finish (R4 used the darker satin band),
      * crisp 1.0 cm pitch picatinny teeth instead of rounded scale tiles."""
    def crest_v(u):
        return m.pick(u, [(60, 135.6), (66, 135.9), (77, 137.3), (91, 137.5), (100, 135.8), (103, 132),
                          (106, 125.8), (109, 119.1), (113, 115.1), (120, 114.3), (340, 115.4), (352, 117.0),
                          (362, 121.5), (372, 129.0), (382, 139.5), (390, 147.5), (395, 150.6), (400, 151.6)])

    def roofline(u):
        return min(crest_v(u), m.shoulder(u) - 1.55)

    def band_top(u):
        return roofline(u) + (m.shoulder(u) - roofline(u)) * .33

    def band_base(u):
        return m.shoulder(u) - (m.shoulder(u) - roofline(u)) * .116

    def back_width(u):
        return m.pick(u, [(60, 1.58), (103, 1.67), (112, 1.79), (146, 1.88), (340, 1.84), (366, 1.66),
                          (386, 1.38), (400, 1.06)])

    def panel_x(u, v):
        t = max(0., min(1., (v - band_top(u)) / (band_base(u) - band_top(u))))
        return back_width(u) + .084 * t

    def upper_skin():
        skin = STEEL
        for side in (-1, 1):
            slots = [("upper", (174.5, 132.1, 213.2, 137.3)), ("upper", (224.0, 132.45, 262.3, 137.3)),
                     ("upper", (273.0, 132.65, 309.5, 137.4))]
            m.body_panel(side, "inset dorsal shadow band", 60, 400, band_top, band_base, panel_x, slots, skin, .075,
                         edge_tone=BAND)

            def shoulder_lip(u, v):
                amt = (v - band_base(u)) / max(.01, m.shoulder(u) - band_base(u))
                return panel_x(u, band_base(u)) * (1 - amt) + m.surface(u, m.shoulder(u)) * amt
            m.body_panel(side, "swept shoulder ledge", 60, 400, band_base, m.shoulder, shoulder_lip, [], skin, .095)
        sections, backs = [], []
        for u in sorted(set(m.STEPS) | {229.65, 231, 232, 345, 357, 367, 377}):
            top = roofline(u); btop = band_top(u); bbase = band_base(u); w = back_width(u)
            half = [(w + .04, m.Z(btop)), (w + .044, m.Z(btop) - .035), (w + .00, m.Z(btop) - .051),
                    (w - .12, m.Z(top + (btop - top) * .61)), (w - .38, m.Z(top + (btop - top) * .30)),
                    (w - .68, m.Z(top + (btop - top) * .08)), (max(.30, w - .91), m.Z(top))]
            sections.append((m.Y(u), half + [(-x, z) for x, z in reversed(half)]))
            wi = m.pick(u, [(60, 1.52), (108, 1.48), (115, 1.70), (340, 1.64), (372, 1.30), (400, .74)])
            hb = [(wi - .13, m.Z(btop + .4)), (wi, m.Z(btop + 1.45)), (wi + .028, m.Z(bbase - .28)),
                  (wi - .14, m.Z(m.shoulder(u) + 2))]
            backs.append((m.Y(u), hb + [(-x, z) for x, z in reversed(hb)]))
        crown = m.r.loft("R5 straight cambered crown", sections, skin, .008)
        for f in crown.data.polygons:
            f.use_smooth = True
        m.r.loft("R5 dorsal underlay", backs, LINER, .014)
        # picatinny teeth on the crown, 1.0 cm pitch, stopping before the nose roll-off
        y0, y1 = m.Y(118.), m.Y(350.)
        m.r.FINISH = r.FINISH
        old_group = r.GROUP
        r.GROUP = m.r.GROUP
        pic_teeth("R5 handguard rail tooth", y0, y1,
                  lambda yy: m.Z(roofline(80 + (yy - m.a.BACK) / m.a.FREQ)) - .02, .80, skin)
        r.GROUP = old_group
        sections = []
        for u in (396.3, 397.6, 399.05, 400):
            h = m.shoulder(u); b = m.bottom(u); ff = m.flank_foot(u)
            left = [(m.surface(u, b) - .14, m.Z(b) - .018), (m.surface(u, b), m.Z(b)), (m.surface(u, ff), m.Z(ff)),
                    (m.surface(u, m.flank_top(u)), m.Z(m.flank_top(u))), (m.surface(u, h), m.Z(h)),
                    (back_width(u), m.Z(band_base(u))), (back_width(u) - .44, m.Z(roofline(u)))]
            sections.append((m.Y(u), left + [(-x, z) for x, z in reversed(left)]))
        m.r.loft("R5 rolled short terminal face", sections, skin, .020)

        def round_face(radius):
            return [(radius * cos(i * 2 * pi / 48), 5.02 + radius * sin(i * 2 * pi / 48)) for i in range(48)]
        m.r.loft("R5 end bead", [(m.Y(399.0), round_face(1.085)), (m.Y(400.50), round_face(1.055)),
                                 (m.Y(401.20), round_face(1.00))], BAND, .023)
    return upper_skin, roofline


def rebuild_fore():
    """Re-run the R4 handguard recipe with field-photo corrections.

    The 2nd reference (field photo, right side) shows a crisp straight upper bevel and plain dark
    windows. R4 read the rear-sight/optic occlusion in photo 1 as a dip in the shoulder line and the
    window reflections as satin 'veil folds'; both are removed here. Windows, slots and dots keep
    the R3 photo landmarks."""
    r4 = module_at("bf_r4_fore", AKM / "BlackFalconR4/Geometry/build.py")
    old = bpy.data.collections.get("02 Layered Black Falcon fore exterior")
    removed = [o.name for o in old.objects]
    for o in list(old.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.collections.remove(old)
    r4.r.FINISH = r.FINISH
    r4.r.COAT = STEEL                                # handguard skin -> anodised aluminium slot
    r4.body_panel = vent_panel_factory(r4)
    r4.liners = liners_factory(r4)
    r4.upper_skin, r4.roofline = upper_skin_factory(r4)
    r4.shoulder = r4.interp([(60, 137.2), (66, 138.4), (76, 139.8), (90, 140.3), (182, 140.5), (290, 141.1),
                             (330, 141.3), (346, 141.6), (361, 144.7), (378, 149.6), (389, 154.8),
                             (395, 159.0), (400, 162)])
    r4.r.collection("02 R5 fore exterior (R4 recipe, field-photo lines)")
    r4.flanks()
    r4.liners()
    r4.upper_skin()
    for o in list(r4.r.GROUP.objects):
        if o.name.startswith(("R4 descending heel return", "R4 satin veil fold", "R4 veil highlight")):
            bpy.data.objects.remove(o, do_unlink=True)
    for part in r4.r.GROUP.objects:
        uv = part.data.uv_layers.active
        frequency = 3.9 if "veil" in part.name or "underlay" in part.name else 2.6
        for corner in uv.data:
            corner.uv *= frequency
    return removed


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    profile = json.loads(PROFILE.read_text(encoding="utf8"))
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
    removed = []
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o.name.startswith(REMOVE_PREFIX):
            removed.append(o.name)
            bpy.data.objects.remove(o, do_unlink=True)
    r.FINISH = {m.name: m for m in bpy.data.materials if m.name in (COAT, STEEL, POLY, BAND, LINER)}
    finish_materials(profile)
    rebuilt_fore = rebuild_fore()
    print("REVERSED_SKIN_FACES", {o.name: o["reversed_skin_faces"] for o in bpy.data.objects
                                  if "reversed_skin_faces" in o.keys() and o["reversed_skin_faces"]}, flush=True)
    surface = Surface()
    r.collection("04 R5 photo receiver and cover")
    build_cover()
    build_rail()
    build_front_plates()
    build_flanks()
    build_details()
    build_right_side(surface)
    build_tactical_rails()
    for part in r.GROUP.objects:                     # same texel density as the handguard (x2.6)
        for corner in part.data.uv_layers.active.data:
            corner.uv *= 2.6
    bpy.context.preferences.filepaths.save_version = 0
    parts = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    master = OUT / "AKM_BlackFalcon_R5_Master.blend"
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.wm.save_as_mainfile(filepath=str(master), compress=False)
    bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = obj.data.name = r.STEM
    # Keep the R4 slot order (Coat, Steel, Polymer, ForeBand, Liner) for downstream slot lookups.
    order = json.loads((ART / "R4/Body/mesh.json").read_text(encoding="utf-8-sig"))["material_slots"]
    current = [m.name for m in obj.data.materials]
    remap = [order.index(n) for n in current]
    idx = [0] * len(obj.data.polygons)
    obj.data.polygons.foreach_get("material_index", idx)
    mats = {m.name: m for m in obj.data.materials}
    obj.data.materials.clear()
    for n in order:
        obj.data.materials.append(mats[n])
    obj.data.polygons.foreach_set("material_index", [remap[i] for i in idx])
    tri = obj.modifiers.new("Game triangles", "TRIANGULATE")
    tri.keep_custom_normals = True
    bpy.ops.object.modifier_apply(modifier=tri.name)
    bpy.ops.export_scene.fbx(filepath=str(OUT / (r.STEM + ".fbx")), use_selection=True, object_types={"MESH"},
                             axis_forward="-Y", axis_up="Z", apply_unit_scale=True, mesh_smooth_type="FACE",
                             use_tspace=True, bake_anim=False, path_mode="STRIP")
    bpy.ops.export_scene.gltf(filepath=str(OUT / (r.STEM + ".glb")), export_format="GLB", use_selection=True,
                              export_texcoords=True, export_normals=True, export_tangents=True,
                              export_animations=False, export_cameras=False, export_lights=False)
    record = dict(version="R5", source=str(master), master=master.name, fbx=r.STEM + ".fbx", glb=r.STEM + ".glb",
                  import_uniform_scale=1.0, ue_fbx_uniform_scale=1.0, editable_parts=len(parts),
                  triangles=len(obj.data.polygons), root_frame="same WPN_root art frame as R2-R4",
                  material_slots=[m.name for m in obj.data.materials], geometry_source=str(SOURCE),
                  reference=str(ART / "R1/Reference/UserReference.png"),
                  photo_mapping=dict(rotation_degrees=-19.15, Y="-9.54+(x-381)*0.0955", Z="1.2+(448-y)*0.0955",
                                     note="upper cover bands compressed to keep the rail top at 9.76 (optic seat)"),
                  photographed_side="right (-x)", removed_r1_parts=removed, rebuilt_r4_fore_parts=len(rebuilt_fore),
                  references=[str(ART / "R1/Reference/UserReference.png"), str(ART / "R5/Reference/FieldReference.jpg")],
                  finish_revision=profile["finish_revision"], finish_profile=str(PROFILE),
                  finish_profile_sha256=digest(PROFILE), art_only=True)
    record["sha256"] = {k: digest(OUT / record[k]) for k in ("master", "fbx", "glb")}
    record["geometry_source_sha256"] = record["sha256"]["fbx"]
    for fn in ("export.json", "mesh.json"):
        tmp = OUT / (fn + ".pending")
        tmp.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
        tmp.replace(OUT / fn)
    print("BF_R5_READY", record["triangles"], len(removed), flush=True)


if __name__ == "__main__":
    build()
