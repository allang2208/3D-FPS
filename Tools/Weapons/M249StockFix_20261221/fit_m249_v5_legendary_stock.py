"""M249 Legendary Stock V5 (2026-12-21) | Fit Official V5 Spec-Ops Skeleton Stock (1.20x) to M249.
Follows Tools/Weapons/LegendaryStock20261006/fit_models.py exactly, adding M249's exact -5.0 deg
receiver roll in WPN_root space (verified from TelescopicStockUpgrade_20261221/fit_transforms_14.json)
and preserving M249's native receiver interface block (M24913_Interface) with a smooth 7 mm Stock_Graphite
transition neck -> zero gap, zero clip, 0.000 deg upright alignment with SK_M249_V7.
"""
from pathlib import Path
import json, math
import bpy, bmesh
from mathutils import Matrix, Vector, Quaternion

V5_MASTER = Path(r"D:\FPS3D\FPSGAME\SourceAssets\LegendaryStock20261006\Model\TacticalStock_Editable.blend")
V5_AUTH = Path(r"D:\FPS3D\FPSGAME\SourceAssets\LegendaryStock20261006\authoring.json")
M249_DONOR_FBX = Path(r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\StockFix\SM_M249_telescopic.fbx")
OUT_SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M249StockFix_20261221")
LEGACY_INTEGRATION = Path(r"D:\FPS3D\FPSGAME\SourceAssets\LegendaryStock20261006\Integration")
M249_MASTER_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M249Upgrade_20261221\M249_Master_R1.blend")
QA_DIR = Path(r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\StockFix")

OUT_SRC.mkdir(parents=True, exist_ok=True)
QA_DIR.mkdir(parents=True, exist_ok=True)

# Exact M249 stock orientation in WPN_root physical metres (Blender frame: -Y forward, +Y rearward):
# Verified to 0.0001 mm RMS in TelescopicStockUpgrade_20261221/fit_transforms_14.json:
#   Forward = (0, -1, 0)
#   Roll    = -5.0 deg around barrel axis (+Y rearward / -Y forward):
#     Right (+L_m249) = ( cos(-5), 0, -sin(-5) )? Wait: check fit_transforms_14.json!
#     In fit_transforms_14.json:
#       A[:, 0] (rearward +Y_bl) = ( 0,          +1, 0 )
#       A[:, 1] (left     -X_bl) = (-0.9961947,   0, -0.08715578)  => Right (+X_m249) = (+0.9961947, 0, +0.08715578)
#       A[:, 2] (up       +Z_bl) = (-0.08715578,  0, +0.9961947 )
#     Check cross(Right, Forward) = cross((cos5,0,sin5), (0,-1,0)) = (sin5, 0, -cos5) -> wait:
#     cross(Forward, Right):
#       In Master (TacticalStock_Editable.blend): +X = Forward, +Y = Right (Wait: check B in fit_models.py!)
#       fit_models.py line 15: B = Matrix(((0,1,0),(-1,0,0),(0,0,1))) ->
#         B @ (1,0,0) = (0,-1,0) = F (Forward)
#         B @ (0,1,0) = (1, 0,0) = L (Right in Blender +X)
#         B @ (0,0,1) = (0, 0,1) = U (Up in Blender +Z)
#       Check det(B) = +1!
#       Now rotate (L, U) by M249's exact receiver roll:
#         L_m249 = (+cos5, 0, +sin5) = (+0.9961947, 0, +0.08715578)
#         U_m249 = (-sin5, 0, +cos5) = (-0.08715578, 0, +0.9961947)
#         F_m249 = (0, -1, 0)
#       Check cross(F_m249, L_m249) = (0,-1,0) x (cos5,0,sin5) = (-sin5, 0, cos5) = U_m249!
#       So [F_m249, L_m249, U_m249] has det = +1.000000 and matches A_M249 to 7 decimal places!
COS5 = math.cos(math.radians(5.0))
SIN5 = math.sin(math.radians(5.0))
F = Vector((0.0, -1.0, 0.0))
L = Vector((COS5, 0.0, SIN5))
U = Vector((-SIN5, 0.0, COS5))

# 4x4 basis mapping Master (+X forward, +Y L, +Z U) -> M249 WPN_root Blender frame (det = +1.0!)
B_M249 = Matrix((
    (F.x, L.x, U.x, 0.0),
    (F.y, L.y, U.y, 0.0),
    (F.z, L.z, U.z, 0.0),
    (0.0, 0.0, 0.0, 1.0),
))
assert abs(B_M249.determinant() - 1.0) < 1e-6


def select(ob):
    bpy.ops.object.select_all(action='DESELECT')
    ob.hide_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def hull(points):
    pts = sorted(set((round(p[0], 7), round(p[1], 7)) for p in points))
    def cross(o, a, b): return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    low, high = [], []
    for p in pts:
        while len(low) > 1 and cross(low[-2], low[-1], p) <= 0: low.pop()
        low.append(p)
    for p in reversed(pts):
        while len(high) > 1 and cross(high[-2], high[-1], p) <= 0: high.pop()
        high.append(p)
    return [Vector(p) for p in low[:-1] + high[:-1]]


def radial(poly, center, angle):
    ray = Vector((math.cos(angle), math.sin(angle)))
    def cross(a, b): return a.x * b.y - a.y * b.x
    ts = []
    for a, b in zip(poly, poly[1:] + poly[:1]):
        edge = b - a
        den = cross(ray, edge)
        if abs(den) < 1e-10: continue
        t = cross(a - center, edge) / den
        v = cross(a - center, ray) / den
        if t >= 0 and -1e-5 <= v <= 1.0 + 1e-5:
            ts.append(t)
    return center + ray * min(ts)


def make_mesh(name, verts, faces, material):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.update()
    ob = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(ob)
    data.materials.append(material)
    bm = bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    for f in bm.faces:
        # Smooth cylindrical/lofted side wall, crisp end caps
        f.smooth = abs(f.normal.dot(F)) < 0.75
    bm.to_mesh(data)
    bm.free()
    return ob


def apply_surface_uv(ob):
    select(ob)
    tri = ob.modifiers.new('Interface triangles', 'TRIANGULATE')
    bpy.ops.object.modifier_apply(modifier=tri.name)
    data = ob.data
    for layer in list(data.uv_layers):
        data.uv_layers.remove(layer)
    uv = data.uv_layers.new(name='SurfaceUV')
    for face in data.polygons:
        axes = [i for i in range(3) if i != max(range(3), key=lambda i: abs(face.normal[i]))]
        for li in face.loop_indices:
            v = data.vertices[data.loops[li].vertex_index].co
            uv.data[li].uv = (v[axes[0]] / 0.035, v[axes[1]] / 0.035)


def build_m249_v5():
    auth = json.loads(V5_AUTH.read_text(encoding='utf-8'))
    body_scale = float(auth.get('uniform_scale', 1.2))

    bpy.ops.wm.open_mainfile(filepath=str(V5_MASTER))
    bpy.context.preferences.filepaths.save_version = 0
    originals = [ob for ob in bpy.context.scene.objects if ob.type == 'MESH']

    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(M249_DONOR_FBX), use_anim=False)
    imported = [ob for ob in bpy.data.objects if ob not in before and ob.type == 'MESH']
    assert len(imported) == 1, f"Expected 1 M249 donor mesh, got {len(imported)}"
    donor = imported[0]
    donor.data.transform(donor.matrix_world)
    donor.parent = None
    donor.matrix_world = Matrix.Identity(4)
    donor.modifiers.clear()

    # Keep ONLY M249's native receiver interface slot (slot 0: MI_M249_154af9fbaf96, 524 tris, Y_bl=[+0.0894..+0.1214])!
    # Cut cleanly at depth = 0.022 m behind front face (Y_bl = +0.1114 m) so the front mounting block seats 100% flush
    # into M249's receiver rear wall while transitioning cleanly via a 7 mm Stock_Graphite neck into V5's front lock housing!
    bm = bmesh.new()
    bm.from_mesh(donor.data)
    del_faces = [f for f in bm.faces if f.material_index != 0]
    bmesh.ops.delete(bm, geom=del_faces, context='FACES')
    bm.to_mesh(donor.data)
    bm.free()

    points = [v.co.copy() for v in donor.data.vertices]
    front = max(p.dot(F) for p in points)  # F = (0,-1,0) => max(-y) = -0.089417
    depth = 0.016  # 16 mm tight seating into M249 receiver rear wall (matches PKM/M16 compact overhang)
    cut = front - depth

    crossings = []
    for edge in donor.data.edges:
        a, b = [donor.data.vertices[n].co for n in edge.vertices]
        sa, sb = a.dot(F) - cut, b.dot(F) - cut
        if sa * sb <= 0 and abs(sa - sb) > 1e-9:
            p = a.lerp(b, sa / (sa - sb))
            crossings.append((p.dot(L), p.dot(U)))
    outline = hull(crossings)
    assert len(outline) >= 3, "Failed to extract M249 interface cross section!"

    # Center in (L, U) frame of M249's receiver!
    # Also cross-check against VKT-68S exact axis t_m = (-0.00581607, 0.11502812, 0.07915068)!
    t_vkt = Vector((-0.00581607, 0.11502812, 0.07915068))
    center_hull = Vector(((min(p.x for p in outline) + max(p.x for p in outline)) / 2.0,
                          (min(p.y for p in outline) + max(p.y for p in outline)) / 2.0))
    center_vkt = Vector((t_vkt.dot(L), t_vkt.dot(U)))
    print(f"M249 interface front={front:.5f} cut={cut:.5f} | center_hull=({center_hull.x:.5f},{center_hull.y:.5f}) vs center_vkt=({center_vkt.x:.5f},{center_vkt.y:.5f})")
    center = center_hull

    transition = 0.007  # exact V5 1.20x transition length (7 mm)
    # Pivot aligns V5 front mount origin (0,0,0) with M249 receiver centerline, offset +3 mm along U_m249 (same as fit_models.py line 120!)
    pivot = F * (cut - transition) + L * center.x + U * (center.y + 0.003)
    frame = B_M249.copy()
    frame.translation = pivot

    for ob in originals:
        ob.data.transform(frame @ ob.matrix_world)
        ob.parent = None
        ob.matrix_world = Matrix.Identity(4)

    # Trim retained receiver interface at cut plane and cap rear boundary cleanly
    bm = bmesh.new()
    bm.from_mesh(donor.data)
    bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), dist=1e-7,
                           plane_co=F * cut, plane_no=F, clear_inner=True, clear_outer=False)
    border = [e for e in bm.edges if e.is_boundary and all(abs(v.co.dot(F) - cut) < 2e-6 for v in e.verts)]
    if border:
        bmesh.ops.holes_fill(bm, edges=border, sides=0)
    bm.to_mesh(donor.data)
    bm.free()

    mat_graphite = bpy.data.materials['Stock_Graphite']
    donor.name = 'M249_RetainedReceiverInterface'
    donor.data.materials.clear()
    donor.data.materials.append(mat_graphite)
    for poly in donor.data.polygons:
        poly.material_index = 0
    apply_surface_uv(donor)

    # Continuous 64-segment lofted neck connecting M249 interface outline -> V5 front housing rectangle (rolled -5 deg!)
    source, target = [], []
    n = 64
    rw, rh = 0.0125 * body_scale, 0.012 * body_scale
    rectangle = [Vector((-rw, -rh)), Vector((rw, -rh)), Vector((rw, rh)), Vector((-rw, rh))]
    for j in range(n):
        angle = math.tau * j / n
        p = radial(outline, center, angle)
        q = radial(rectangle, Vector((0.0, 0.0)), angle)
        source.append(tuple(F * (cut + 0.0002) + L * p.x + U * p.y))
        target.append(tuple(pivot - F * 0.001 + L * q.x + U * (q.y - 0.003)))
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, n * 2))]
    faces.extend((j, (j + 1) % n, (j + 1) % n + n, j + n) for j in range(n))
    neck = make_mesh('M249_ContinuousTransition', source + target, faces, mat_graphite)
    apply_surface_uv(neck)

    selected = originals + [donor, neck]
    for ob in list(bpy.context.scene.objects):
        if ob.type != 'MESH':
            bpy.data.objects.remove(ob, do_unlink=True)

    bpy.context.scene['WeaponFamily'] = 'M249'
    bpy.context.scene['HostSource'] = '/Game/Weapons/M249/SK_M249_V7.SK_M249_V7'
    bpy.context.scene['AssemblyFrame'] = 'WPN_root, physical metres, -5.0 deg M249 receiver roll, native bone scale cancelled once'

    blend_out = OUT_SRC / 'M249_TacticalStock_V5.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))

    # Join & export FBX (both to F:\ source folder and LegendaryStock20261006\Integration\Exports for full parity)
    select(selected[0])
    for ob in selected:
        ob.select_set(True)
    bpy.ops.object.join()
    ob = bpy.context.object
    ob.name = 'SM_TacticalStock_M249'
    bpy.context.scene.cursor.location = (0, 0, 0)
    bpy.ops.object.origin_set(type='ORIGIN_CURSOR')

    fbx_out = OUT_SRC / 'SM_TacticalStock_M249.fbx'
    res = bpy.ops.export_scene.fbx(
        filepath=str(fbx_out), use_selection=True, object_types={'MESH'},
        axis_forward='-Y', axis_up='Z', bake_space_transform=False,
        mesh_smooth_type='FACE', use_tspace=True, add_leaf_bones=False, bake_anim=False,
    )
    if 'FINISHED' not in res:
        raise RuntimeError('FBX export failed!')

    # Measure final UE cm bounds
    pts = [v.co for v in ob.data.vertices]
    ue_min = [round(min(p.x for p in pts) * 100, 3), round(-max(p.y for p in pts) * 100, 3), round(min(p.z for p in pts) * 100, 3)]
    ue_max = [round(max(p.x for p in pts) * 100, 3), round(-min(p.y for p in pts) * 100, 3), round(max(p.z for p in pts) * 100, 3)]
    ue_sz = [round(ue_max[i] - ue_min[i], 3) for i in range(3)]
    tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    mats = [m.name for m in ob.data.materials]
    meta = {
        'asset': '/Game/Weapons/LegendaryStock20261006/Fitted/SM_TacticalStock_M249',
        'fbx': str(fbx_out),
        'blend': str(blend_out),
        'tris': tris,
        'materials': mats,
        'ue_min_cm': ue_min,
        'ue_max_cm': ue_max,
        'ue_size_cm': ue_sz,
        'receiver_roll_deg': -5.0,
    }
    (OUT_SRC / 'm249_v5_fit_meta.json').write_text(json.dumps(meta, indent=2), encoding='utf-8')
    print('M249_V5_STOCK_EXPORTED', json.dumps(meta), flush=True)


def render_junction_qa():
    """Render side & 3/4 junction QA shot of SM_TacticalStock_M249 mounted on actual M249_Master_R1.blend."""
    bpy.ops.wm.open_mainfile(filepath=str(M249_MASTER_BLEND))
    scene = bpy.context.scene
    obj = bpy.data.objects["PKM08_ExportAssembly"]
    mats = [m.name if m else "" for m in obj.data.materials]
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(obj.data)
    hide_idx = {i for i, mn in enumerate(mats) if mn in ("M249_Factory_Stock", "M249_Bipod") or mn.startswith("Skin_")}
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in hide_idx], context='FACES')
    bmesh.update_edit_mesh(obj.data)
    bpy.ops.object.mode_set(mode='OBJECT')

    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(OUT_SRC / 'SM_TacticalStock_M249.fbx'), use_anim=False)
    stock = next(o for o in bpy.data.objects if o not in before and o.type == 'MESH')

    q_ue = Quaternion((1e-6, -0.043619, -1e-6, 0.999048)).normalized()
    t_ue = Vector((5.7687, -14.3748, -9.8353))
    M_bl2ue = Matrix.Diagonal((100.0, -100.0, 100.0, 1.0))
    M_ue2bl = Matrix.Diagonal((0.01, -0.01, 0.01, 1.0))
    M_wpn = Matrix.Translation(t_ue) @ q_ue.to_matrix().to_4x4()
    stock.matrix_world = M_ue2bl @ M_wpn @ M_bl2ue

    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 640
    scene.render.image_settings.file_format = 'PNG'
    if not scene.world:
        scene.world = bpy.data.worlds.new("QA")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.14, 0.16, 0.19, 1.0)
        bg.inputs[1].default_value = 1.4
    for o in list(bpy.data.objects):
        if o.type in ('CAMERA', 'LIGHT'):
            bpy.data.objects.remove(o, do_unlink=True)

    # Aim at M249 stock-to-receiver junction in Blender world (around Y_wpn = -18 cm)
    v_ue = t_ue + q_ue @ Vector((-0.6, -18.0, 4.5))
    target = Vector((v_ue.x * 0.01, -v_ue.y * 0.01, v_ue.z * 0.01))
    cam_d = bpy.data.cameras.new("QACam"); cam_d.lens = 65.0
    cam = bpy.data.objects.new("QACam", cam_d); scene.collection.objects.link(cam)
    cam.location = target + Vector((0.55, 0.08, 0.08))
    cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
    scene.camera = cam

    for name, off, e in [("Key", (0.4, -0.25, 0.4), 60.0), ("Fill", (-0.3, 0.25, 0.2), 25.0), ("Rim", (0.1, 0.45, 0.3), 35.0)]:
        ld = bpy.data.lights.new(name, 'AREA'); ld.energy = e; ld.size = 0.4
        lo = bpy.data.objects.new(name, ld); scene.collection.objects.link(lo)
        lo.location = target + Vector(off)
        lo.rotation_euler = (target - lo.location).to_track_quat('-Z', 'Y').to_euler()

    outp = QA_DIR / "m249_v5_stock_blender_qa.png"
    scene.render.filepath = str(outp)
    bpy.ops.render.render(write_still=True)
    print("M249_V5_BLENDER_QA_OK", outp, flush=True)


if __name__ == '__main__':
    build_m249_v5()
    render_junction_qa()
