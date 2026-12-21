r"""Build Upgraded QJB-201 Auxiliary StaticMeshes (6 Parts) + Shared 4K Aux Atlas UV0:
  1. SM_LMG201_FrontSight : Authentic QJB-201 hooded protective front sight ears + elevation post (tip dead-on Z=5.00cm!)
                            + solid hinged gas-block clamping base (exact Z=0 hinge pivot!).
  2. SM_LMG201_RearSight  : Authentic QJB-201 folding ghost-ring peep aperture (aperture dead-centered at X=0, Z=2.93cm!)
                            + stout beveled protective ears + right-side knurled windage drum + 1913 rail base clamp.
  3. SM_LMG201_BipodBase  : Upgraded matte parkerized steel pivot yoke + twin spring boss collars (preserves exact BipodHingeCm!).
  4. SM_LMG201_BipodLegA  : Upgraded bipod leg A with concentric machined telescoping lock notches + knurled collar + serrated foot.
  5. SM_LMG201_BipodLegB  : Exact mirrored bipod leg B.
  6. SM_LMG201_LargeDrum  : Preserved 75-rd drum geometry + flush rear hex fasteners & winding dial detail + clean non-overlapping UV0.

Outputs:
  - F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201Upgrade_20261221\LMG201_AuxParts_R1.blend
  - F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201Upgrade_20261221\AuxFBX\SM_LMG201_*.fbx (all 6!)
"""
import json, math
from pathlib import Path
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix, Euler

INSPECT = Path(r"D:\FPS3D\FPSGAME\Work\LMG201Upgrade_20261221\Inspect")
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201Upgrade_20261221")
AUX_FBX_DIR = PROD_DIR / "AuxFBX"
AUX_FBX_DIR.mkdir(parents=True, exist_ok=True)
WORK_DIR = Path(r"D:\FPS3D\FPSGAME\Work\LMG201Upgrade_20261221\MeshQA")
WORK_DIR.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)

# Material ID codes stored in face int attribute 'aux_mat_id' for Cycles RegionID baking:
#   1 = Phosphated Matte Steel (FrontSight, RearSight, BipodBase, BipodLegs)
#   2 = Brighter Machined Steel / Knurled Drums / Pins / Springs / Fasteners
#   3 = Matte Charcoal Glass-Filled Polymer (LargeDrum shell, rubber foot pads)
#   4 = Dark Interior Cavity / Sight Bore


def make_beveled_box(bm, center, size, bevel=0.0007, segs=2, mat_id=1, rot_euler=(0, 0, 0)):
    sx, sy, sz = size
    M = Matrix.Translation(center) @ Euler(rot_euler, "XYZ").to_matrix().to_4x4() @ Matrix.Diagonal((sx, sy, sz, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=M)
    vs = ret["verts"]
    edges = list({e for v in vs for e in v.link_edges})
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=segs, affect="EDGES", clamp_overlap=True, profile=0.55)
    faces = list({f for v in bm.verts for f in v.link_faces})
    return ret


def tag_new_faces(bm, before_faces, attr_layer, code):
    for f in bm.faces:
        if f not in before_faces:
            f[attr_layer] = code
            f.smooth = True


def add_cylinder(bm, p0, p1, r0, r1=None, segs=28, bevel=0.0004, attr_layer=None, code=1):
    if r1 is None:
        r1 = r0
    v0, v1 = Vector(p0), Vector(p1)
    dv = v1 - v0
    L = dv.length
    if L < 1e-6:
        return
    mid = (v0 + v1) * 0.5
    q = Vector((0, 0, 1)).rotation_difference(dv.normalized())
    M = Matrix.Translation(mid) @ q.to_matrix().to_4x4()
    before = set(bm.faces)
    ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=L, matrix=M)
    if bevel > 0:
        vs = set(ret["verts"])
        cap_edges = [e for e in bm.edges if e.verts[0] in vs and e.verts[1] in vs and abs((e.verts[0].co - e.verts[1].co).dot(dv.normalized())) < 1e-4]
        if cap_edges:
            bmesh.ops.bevel(bm, geom=cap_edges, offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    if attr_layer is not None:
        tag_new_faces(bm, before, attr_layer, code)


def add_knurled_cylinder(bm, p0, p1, r_outer, r_groove, flutes=24, bevel=0.0003, attr_layer=None, code=2):
    """Add crisp CNC knurled/fluted cylindrical drum between p0 and p1."""
    v0, v1 = Vector(p0), Vector(p1)
    dv = v1 - v0
    L = dv.length
    mid = (v0 + v1) * 0.5
    q = Vector((0, 0, 1)).rotation_difference(dv.normalized())
    M = Matrix.Translation(mid) @ q.to_matrix().to_4x4()
    before = set(bm.faces)
    n_ring = flutes * 2
    # Build 4 rings: bottom chamfer, bottom knurl, top knurl, top chamfer
    rings = []
    zs = [-L * 0.5, -L * 0.44, L * 0.44, L * 0.5]
    scales = [0.92, 1.0, 1.0, 0.92]
    for z, sc in zip(zs, scales):
        ring = []
        for i in range(n_ring):
            ang = 2.0 * math.pi * i / n_ring
            rad = (r_outer if (i % 2 == 0) else r_groove) * sc
            co = M @ Vector((math.cos(ang) * rad, math.sin(ang) * rad, z))
            ring.append(bm.verts.new(co))
        rings.append(ring)
    for ri in range(len(rings) - 1):
        rA, rB = rings[ri], rings[ri + 1]
        for i in range(n_ring):
            ni = (i + 1) % n_ring
            bm.faces.new((rA[i], rA[ni], rB[ni], rB[i]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=[f for f in bm.faces if f not in before])
    if attr_layer is not None:
        tag_new_faces(bm, before, attr_layer, code)


def add_extruded_profile_y(bm, pts_xz, y0, y1, bevel=0.0005, attr_layer=None, code=1):
    """Create a solid prism extruded along Y=[y0, y1] from 2D CCW polygon pts_xz in (X, Z) meters."""
    before = set(bm.faces)
    v_front = [bm.verts.new((x, y0, z)) for x, z in pts_xz]
    v_back  = [bm.verts.new((x, y1, z)) for x, z in pts_xz]
    n = len(pts_xz)
    # Side quads
    for i in range(n):
        ni = (i + 1) % n
        bm.faces.new((v_front[i], v_front[ni], v_back[ni], v_back[i]))
    # Caps (triangulate concave polygons cleanly!)
    f_f = bm.faces.new(list(reversed(v_front)))
    f_b = bm.faces.new(v_back)
    new_faces = [f for f in bm.faces if f not in before]
    bmesh.ops.recalc_face_normals(bm, faces=new_faces)
    if bevel > 0:
        edges = list({e for f in new_faces for e in f.edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, affect="EDGES", clamp_overlap=True, profile=0.55)
    if attr_layer is not None:
        tag_new_faces(bm, before, attr_layer, code)


def add_box(bm, center, size, bevel=0.0006, segs=2, rot_euler=(0, 0, 0), attr_layer=None, code=1):
    before = set(bm.faces)
    make_beveled_box(bm, center, size, bevel=bevel, segs=segs, rot_euler=rot_euler)
    if attr_layer is not None:
        tag_new_faces(bm, before, attr_layer, code)


# ===========================================================================
# 1. SM_LMG201_FrontSight (Hooded QJB-201 Folding Front Sight)
#    Exact local cm contract: Hinge pivot Z=0.00, Post tip Z=5.00, Crown Z=6.08!
# ===========================================================================
def build_front_sight():
    bm = bmesh.new()
    id_lay = bm.faces.layers.int.new("aux_mat_id")

    # A. Hinged Gas-Block Clamping Yoke (Z=0.000..0.012m, Y=[-0.0068, +0.0068]) - R2 crisp bevels & side clamp bolts!
    add_box(bm, (0, 0, 0.0048), (0.0154, 0.0120, 0.0098), bevel=0.0012, segs=3, attr_layer=id_lay, code=1)
    # Cross hinge barrel + recessed steel pivot pin at Z=0.0025
    add_cylinder(bm, (-0.0090, 0, 0.0025), (0.0090, 0, 0.0025), 0.0039, bevel=0.0005, attr_layer=id_lay, code=1)
    add_cylinder(bm, (-0.0098, 0, 0.0025), (0.0098, 0, 0.0025), 0.0022, bevel=0.0003, attr_layer=id_lay, code=2)
    # Twin side hex clamping cross-bolts on base collar
    for sy in (-0.0032, 0.0032):
        add_cylinder(bm, (-0.0086, sy, 0.0076), (0.0086, sy, 0.0076), 0.0017, segs=6, bevel=0.00025, attr_layer=id_lay, code=2)
    # Stepped detent collar transition housing
    add_box(bm, (0, 0.000, 0.0112), (0.0130, 0.0102, 0.0072), bevel=0.0010, segs=3, attr_layer=id_lay, code=1)

    # B. Tapered Twin-Strut Tower Base (Z=0.010..0.0415m) with recessed CNC side lightening channels!
    add_box(bm, (0, 0, 0.0255), (0.0102, 0.0082, 0.0285), bevel=0.0009, segs=2, attr_layer=id_lay, code=1)
    for sx in (-1, 1):
        add_box(bm, (sx * 0.0046, 0, 0.0262), (0.0036, 0.0108, 0.0258), bevel=0.0008, segs=2, attr_layer=id_lay, code=1)
    # Upper collar & knurled elevation adjustment drum at Z=0.038..0.044
    add_box(bm, (0, 0, 0.0405), (0.0132, 0.0110, 0.0058), bevel=0.0009, segs=2, attr_layer=id_lay, code=1)
    add_knurled_cylinder(bm, (0, 0, 0.0412), (0, 0, 0.0444), 0.0036, 0.0030, flutes=18, attr_layer=id_lay, code=2)

    # C. Authentic QJB-201 Hooded Protective Sight Ears (Z=0.0405..0.0608m, center Z=0.0508m, Y=[-0.0058,+0.0058]!)
    # Circular semi-open protective hood with top sight-alignment daylight notch (authentic Type-20/QJB-201 hooded ears!)
    zc = 0.0508
    r_in = 0.0076
    r_out = 0.0104
    y_half = 0.0056
    # Build left & right curved protective ears (angles from -68° to +76° on each side, leaving crisp 28° daylight gap at top!)
    for side in (-1, 1):
        n_arc = 16
        # Angle measured from +X (side=+1) or -X (side=-1): -70° (bottom) up to +76° (top ear tip)
        angles = np.linspace(math.radians(-68), math.radians(74), n_arc)
        outer_pts = [(side * r_out * math.cos(a), zc + r_out * math.sin(a)) for a in angles]
        inner_pts = [(side * r_in * math.cos(a), zc + r_in * math.sin(a)) for a in reversed(angles)]
        poly = outer_pts + inner_pts
        if side < 0:
            poly = list(reversed(poly))
        add_extruded_profile_y(bm, poly, -y_half, y_half, bevel=0.0006, attr_layer=id_lay, code=1)
        # Beveled protective ear cheek-flanges along lower outer curve
        add_box(bm, (side * 0.0078, 0, 0.0430), (0.0038, 0.0106, 0.0055), bevel=0.0007, rot_euler=(0, side * -0.35, 0), attr_layer=id_lay, code=1)

    # D. Crisp Square-Topped Front Sight Elevation Post — TIP DEAD-ON Z = 0.0500 m (5.00 cm)!!
    add_cylinder(bm, (0, 0, 0.0432), (0, 0, 0.0462), 0.0018, 0.0013, segs=16, bevel=0.0002, attr_layer=id_lay, code=2)
    add_box(bm, (0, 0, 0.0480), (0.0018, 0.0020, 0.0040), bevel=0.00018, segs=1, attr_layer=id_lay, code=2)

    me = bpy.data.meshes.new("SM_LMG201_FrontSight")
    bm.to_mesh(me); bm.free()
    obj = bpy.data.objects.new("SM_LMG201_FrontSight", me)
    bpy.context.collection.objects.link(obj)
    return obj


# ===========================================================================
# 2. SM_LMG201_RearSight (QJB-201 Folding Ghost-Ring Aperture + Windage Drum)
#    Exact local cm contract: Hinge pivot Z=0.00, Aperture center DEAD-ON (0, 2.93cm), Top Z=3.52cm!
# ===========================================================================
def build_rear_sight():
    bm = bmesh.new()
    id_lay = bm.faces.layers.int.new("aux_mat_id")

    # A. 1913 Rail Clamp Base & Folding Hinge Knuckle (Z=0.000..0.0095m)
    add_box(bm, (0, 0, 0.0038), (0.0226, 0.0114, 0.0078), bevel=0.0009, attr_layer=id_lay, code=1)
    # Cross hinge barrel + pivot bolt at Z=0.0030
    add_cylinder(bm, (-0.0124, 0, 0.0030), (0.0124, 0, 0.0030), 0.0036, bevel=0.0005, attr_layer=id_lay, code=1)
    add_cylinder(bm, (-0.0132, 0, 0.0030), (0.0132, 0, 0.0030), 0.0021, bevel=0.0003, attr_layer=id_lay, code=2)
    # Left-side hex rail clamp screw head
    add_cylinder(bm, (0.0108, -0.0010, 0.0036), (0.0132, -0.0010, 0.0036), 0.0030, segs=6, bevel=0.0003, attr_layer=id_lay, code=2)

    # B. Upright Folding Aperture Pedestal (Z=0.008..0.0235m)
    add_box(bm, (0, 0, 0.0155), (0.0190, 0.0094, 0.0152), bevel=0.0009, attr_layer=id_lay, code=1)
    # Central windage carriage channel cut-in shoulders
    for sx in (-1, 1):
        add_box(bm, (sx * 0.0084, 0, 0.0165), (0.0046, 0.0106, 0.0155), bevel=0.0008, attr_layer=id_lay, code=1)

    # C. Ghost-Ring Aperture Housing — PEEP HOLE DEAD-CENTERED AT (X=0, Z=0.0293 m = 2.93 cm)!!
    zc = 0.0293
    r_hole = 0.0025   # 5.0 mm clear crisp 1P ADS ghost-ring aperture!
    r_ring = 0.0056   # 11.2 mm outer circular bezel (crown Z = 0.0293 + 0.0056 = 0.0349 m <= 3.52 cm!)
    # Build full 360° circular ring around (0, zc) extruded along Y=[-0.0036, +0.0036]
    n_seg = 28
    before = set(bm.faces)
    v_in_f, v_in_b, v_out_f, v_out_b = [], [], [], []
    for i in range(n_seg):
        a = 2.0 * math.pi * i / n_seg
        ca, sa = math.cos(a), math.sin(a)
        v_in_f.append(bm.verts.new((ca * r_hole, -0.0034, zc + sa * r_hole)))
        v_in_b.append(bm.verts.new((ca * r_hole,  0.0034, zc + sa * r_hole)))
        v_out_f.append(bm.verts.new((ca * r_ring, -0.0038, zc + sa * r_ring)))
        v_out_b.append(bm.verts.new((ca * r_ring,  0.0038, zc + sa * r_ring)))
    for i in range(n_seg):
        ni = (i + 1) % n_seg
        bm.faces.new((v_out_f[i], v_out_f[ni], v_in_f[ni], v_in_f[i]))   # front face
        bm.faces.new((v_in_b[i], v_in_b[ni], v_out_b[ni], v_out_b[i]))   # back face
        bm.faces.new((v_out_f[ni], v_out_f[i], v_out_b[i], v_out_b[ni])) # outer rim
        bm.faces.new((v_in_f[i], v_in_f[ni], v_in_b[ni], v_in_b[i]))     # inner bore
    new_f = [f for f in bm.faces if f not in before]
    bmesh.ops.recalc_face_normals(bm, faces=new_f)
    bmesh.ops.bevel(bm, geom=list({e for f in new_f for e in f.edges}), offset=0.00035, segments=1, affect="EDGES", clamp_overlap=True)
    tag_new_faces(bm, before, id_lay, 1)

    # D. Stout Beveled Dual Protective Sight Ears flanking the Ghost-Ring (X=±0.0068..±0.0112, Z=0.020..0.0350)
    for sx in (-1, 1):
        ear_poly = [
            (sx * 0.0058, 0.0210),
            (sx * 0.0114, 0.0210),
            (sx * 0.0110, 0.0322),
            (sx * 0.0086, 0.0352),
            (sx * 0.0062, 0.0352),
            (sx * 0.0056, 0.0315),
        ]
        if sx < 0:
            ear_poly = list(reversed(ear_poly))
        add_extruded_profile_y(bm, ear_poly, -0.0046, 0.0046, bevel=0.0006, attr_layer=id_lay, code=1)

    # E. Knurled Right-Side Windage Adjustment Drum (-X in WPN_root is Right side!) + Cross Windage Screw
    add_cylinder(bm, (-0.0110, 0, 0.0185), (0.0112, 0, 0.0185), 0.0022, bevel=0.0003, attr_layer=id_lay, code=2)
    add_knurled_cylinder(bm, (-0.0156, 0, 0.0185), (-0.0102, 0, 0.0185), 0.0046, 0.0040, flutes=20, attr_layer=id_lay, code=2)
    # Recessed detent cap on left side
    add_cylinder(bm, (0.0102, 0, 0.0185), (0.0124, 0, 0.0185), 0.0032, bevel=0.0004, attr_layer=id_lay, code=2)

    me = bpy.data.meshes.new("SM_LMG201_RearSight")
    bm.to_mesh(me); bm.free()
    obj = bpy.data.objects.new("SM_LMG201_RearSight", me)
    bpy.context.collection.objects.link(obj)
    return obj


# ===========================================================================
# 3-6. Load & Upgrade Existing BipodBase, BipodLegA, BipodLegB, LargeDrum
# ===========================================================================
def import_aux_mesh(fbx_name, clean_name, default_code=1):
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(INSPECT / fbx_name))
    objs = [o for o in (set(bpy.context.scene.objects) - before) if o.type == "MESH"]
    assert len(objs) == 1, f"Expected 1 mesh in {fbx_name}, got {len(objs)}"
    o = objs[0]
    o.name = clean_name
    # Apply object transform cleanly into mesh data (preserving exact origin!)
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    me = o.data
    bm = bmesh.new()
    bm.from_mesh(me)
    id_lay = bm.faces.layers.int.new("aux_mat_id")
    # Tag existing material categories before unifying into single slot!
    mat_names = [m.name.lower() if m else "" for m in me.materials]
    for f in bm.faces:
        mn = mat_names[f.material_index] if f.material_index < len(mat_names) else ""
        if "inside" in mn or "interior" in mn:
            f[id_lay] = 4
        elif "fastener" in mn or "steel" in mn:
            f[id_lay] = 2
        elif "polymer" in mn:
            f[id_lay] = 3
        else:
            f[id_lay] = default_code
        f.material_index = 0
        f.smooth = True
    bm.to_mesh(me); bm.free()
    return o


def upgrade_bipod_base(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    id_lay = bm.faces.layers.int.get("aux_mat_id")
    # Exact BipodBase bounds: X[-0.0169, 0.0186] Y[-0.4778, -0.4520] Z[-0.0198, 0.0137]
    # Add flush pivot yoke cross-pins & side reinforcement flanges (embedded solidly into yoke!)
    add_cylinder(bm, (-0.0192, -0.4650, -0.01398), (0.0208, -0.4650, -0.01398), 0.0028, bevel=0.0004, attr_layer=id_lay, code=2)
    # Add upper gas-tube clamping collar ring bolts
    for sx in (-1, 1):
        add_cylinder(bm, (sx * 0.0135, -0.4650, 0.0055), (sx * 0.0172, -0.4650, 0.0055), 0.0026, segs=6, bevel=0.0003, attr_layer=id_lay, code=2)
    bm.to_mesh(obj.data); bm.free()


def upgrade_bipod_leg(obj, sign_x):
    """Add flush concentric telescoping collar rings, machined notch ribs, and serrated foot tread along exact leg axis."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    id_lay = bm.faces.layers.int.get("aux_mat_id")
    # Measure exact tube centerline at z=-0.025 and z=-0.130 directly from mesh verts!
    pts = np.array([v.co[:] for v in bm.verts])
    s_top = pts[np.abs(pts[:, 2] - (-0.025)) < 0.004]
    s_bot = pts[np.abs(pts[:, 2] - (-0.125)) < 0.004]
    p_top = Vector(s_top.mean(0))
    p_bot = Vector(s_bot.mean(0))
    axis = (p_bot - p_top).normalized()
    # Measure local radius near middle
    s_mid = pts[np.abs(pts[:, 2] - (-0.075)) < 0.005]
    c_mid = Vector(s_mid.mean(0))
    perp_dists = [((Vector(p) - c_mid) - axis * (Vector(p) - c_mid).dot(axis)).length for p in s_mid]
    r_tube = float(np.percentile(perp_dists, 82))

    # 1. Telescoping knurled locking collar sleeve at mid-leg (t=0.42 along p_top -> p_bot) - sleek flush military fit!
    L_span = (p_bot - p_top).length
    c_col = p_top + axis * (L_span * 0.42)
    add_knurled_cylinder(bm, c_col - axis * 0.0065, c_col + axis * 0.0065, r_tube + 0.0009, r_tube + 0.00045, flutes=22, attr_layer=id_lay, code=2)
    # 2. Five machined height-index collar rings along lower telescoping leg (t=0.56..0.88)
    for frac in (0.56, 0.64, 0.72, 0.80, 0.88):
        p_ring = p_top + axis * (L_span * frac)
        add_cylinder(bm, p_ring - axis * 0.0012, p_ring + axis * 0.0012, r_tube + 0.0004, bevel=0.0002, attr_layer=id_lay, code=2)
    # 3. Upper spring-return anchor boss hugging upper leg near hinge (t=0.04)
    c_sp0 = p_top + axis * (L_span * 0.04)
    add_cylinder(bm, c_sp0 - axis * 0.0026, c_sp0 + axis * 0.0026, r_tube + 0.0009, bevel=0.0003, attr_layer=id_lay, code=1)
    # 4. Tag bottom foot pad faces (Z < -0.155m) as matte rubber/serrated steel tread
    for f in bm.faces:
        if f.calc_center_median().z < -0.154:
            f[id_lay] = 3
    bm.to_mesh(obj.data); bm.free()


def upgrade_large_drum(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    id_lay = bm.faces.layers.int.get("aux_mat_id")
    # Measure rear & front flat drum face Y extents cleanly
    pts = np.array([v.co[:] for v in bm.verts])
    # Center of cylindrical drum body (Z < 0.00)
    body = pts[pts[:, 2] < -0.005]
    cx = float(body[:, 0].mean())
    cz = float(0.5 * (body[:, 2].min() + body[:, 2].max()))
    y_min = float(body[:, 1].min())
    y_max = float(body[:, 1].max())
    # Add 6 flush radial Allen fasteners embedded solidly into rear face (y_max) & front face (y_min)
    r_bolt = 0.044
    for i in range(6):
        ang = math.radians(i * 60 + 30)
        bx = cx + math.cos(ang) * r_bolt
        bz = cz + math.sin(ang) * r_bolt
        add_cylinder(bm, (bx, y_min + 0.0025, bz), (bx, y_min - 0.0008, bz), 0.0026, segs=6, bevel=0.0003, attr_layer=id_lay, code=2)
        add_cylinder(bm, (bx, y_max - 0.0025, bz), (bx, y_max + 0.0008, bz), 0.0026, segs=6, bevel=0.0003, attr_layer=id_lay, code=2)
    # Central winding boss cap on front/rear face
    add_knurled_cylinder(bm, (cx, y_min + 0.002, cz), (cx, y_min - 0.0025, cz), 0.0115, 0.0106, flutes=24, attr_layer=id_lay, code=2)
    bm.to_mesh(obj.data); bm.free()


# Build all 6 auxiliary meshes
o_front = build_front_sight()
o_rear  = build_rear_sight()
o_bbase = import_aux_mesh("SM_LMG201_BipodBase.fbx", "SM_LMG201_BipodBase", default_code=1)
o_blega = import_aux_mesh("SM_LMG201_BipodLegA.fbx", "SM_LMG201_BipodLegA", default_code=1)
o_blegb = import_aux_mesh("SM_LMG201_BipodLegB.fbx", "SM_LMG201_BipodLegB", default_code=1)
o_drum  = import_aux_mesh("SM_LMG201_LargeDrum.fbx", "SM_LMG201_LargeDrum", default_code=3)

upgrade_bipod_base(o_bbase)
upgrade_bipod_leg(o_blega, +1)
upgrade_bipod_leg(o_blegb, -1)
upgrade_large_drum(o_drum)

aux_objs = [o_front, o_rear, o_bbase, o_blega, o_blegb, o_drum]

# Assign ONE unified material slot M_LMG201_26_Aux to every aux mesh & clean sharp edges / normals
aux_mat = bpy.data.materials.new("M_LMG201_26_Aux")
aux_mat.use_nodes = True

for o in aux_objs:
    me = o.data
    me.materials.clear()
    me.materials.append(aux_mat)
    # Ensure UVMap exists
    if not me.uv_layers:
        me.uv_layers.new(name="UVMap")
    else:
        me.uv_layers[0].name = "UVMap"
    # Auto-smooth sharp angles cleanly via weighted normals / edge split modifier? Even better: mark sharp > 42 deg!
    bm = bmesh.new()
    bm.from_mesh(me)
    for f in bm.faces:
        f.material_index = 0
        f.smooth = True
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = (e.calc_face_angle(0.0) < math.radians(40.0))
    # Triangulate cleanly so Blender FBX exports full MikkTSpace tangents (zero n-gon tangent warning!)
    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="BEAUTY", ngon_method="BEAUTY")
    bm.to_mesh(me); bm.free()
    me.update()

# Pack ALL 6 aux meshes TOGETHER into ONE shared non-overlapping 4K UV0 Atlas (Set E)!
# Select all 6 -> multi-object Edit Mode -> Smart UV Project + Pack Islands!
bpy.ops.object.select_all(action="DESELECT")
for o in aux_objs:
    o.select_set(True)
bpy.context.view_layer.objects.active = o_drum
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(58.0), island_margin=0.008, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
bpy.ops.uv.average_islands_scale()
bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.006, merge_overlap=False)
bpy.ops.object.mode_set(mode="OBJECT")

# Compute exact UV utilization + per-part triangle & bounding box receipt!
receipt = {}
for o in aux_objs:
    me = o.data
    pts = np.array([v.co[:] for v in me.vertices]) * 100.0
    tris = sum(max(0, len(p.vertices) - 2) for p in me.polygons)
    uv_l = me.uv_layers.active.data
    uvs = np.array([d.uv[:] for d in uv_l])
    receipt[o.name] = {
        "verts": len(me.vertices),
        "tris": tris,
        "bbox_cm_min": [round(float(x), 3) for x in pts.min(0)],
        "bbox_cm_max": [round(float(x), 3) for x in pts.max(0)],
        "uv_min": [round(float(x), 4) for x in uvs.min(0)],
        "uv_max": [round(float(x), 4) for x in uvs.max(0)],
    }
    # Export individual FBX at exact object origin (0,0,0)!
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    fbx_out = AUX_FBX_DIR / f"{o.name}.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out),
        use_selection=True,
        object_types={"MESH"},
        use_mesh_modifiers=True,
        mesh_smooth_type="EDGE",
        use_tspace=True,
        axis_forward="-Y",
        axis_up="Z",
        apply_unit_scale=True,
        global_scale=1.0,
        bake_space_transform=False,
        path_mode="AUTO",
    )
    print(f"EXPORTED_AUX: {o.name:22s} tris={tris:6d} Z[{pts[:,2].min():6.2f},{pts[:,2].max():6.2f}]cm UV[{uvs[:,0].min():.3f}..{uvs[:,0].max():.3f}, {uvs[:,1].min():.3f}..{uvs[:,1].max():.3f}]")

# Save master editable blend for baking!
blend_out = PROD_DIR / "LMG201_AuxParts_R1.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
(WORK_DIR / "lmg201_aux_build_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
print("AUX_BUILD_ALL_OK:", blend_out)
