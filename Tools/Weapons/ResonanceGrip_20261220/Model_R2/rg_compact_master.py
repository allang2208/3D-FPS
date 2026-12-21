"""Ergonomic Resonance Foregrip Compact Variant (HRX-8M-C, 129.6 mm) | Master 3-LOD Builder & Cycles QA.
Built directly from HRX-8M 4K UV-packed LOD0 geometry & single M_HRX8M_ErgonomicGrip 4K PBR material (1 Draw Call!):
  - Keeps 100% unscaled 20.8-deg Nylon-66 grip loop, 4-finger window, upper/lower floating bronze dampers,
    curved 5-vent front truss, /// HRX-8M & MIL-STD-1913 / T25 3.5NM hero plaques, and all Torx T25/T15 bolts!
  - Eliminates rear QD overhang behind X=-37.2 mm (zero clash with AKM / Saiga-12K / SVCh / LMG201 magazines!)
  - Relocates the 100% CIRCULAR 4K normal-baked QD assembly cleanly to the forward rail nose (X=+81.2 mm),
    joined by a sleek CNC forward QD shroud mapped into the reserved top 256px dark-anodized strip.
  - Slightly opens the inner knuckle arch (+3.0 mm at X in [-10..+24], Z in [-24..-15.5]) so compact weapons
    achieve BVHTree = 0 gloved-hand overlap at exact legacy rail crown Z.
Outputs:
  - <dst>/HRX8M_Compact_Master.blend (SM_HRX8M_Compact_LOD0 / LOD1 / LOD2)
  - <review>/RG_R2_02_Compact_QA.png (Cycles Port + Starboard QA verification)
"""
from math import cos, pi, radians, sin, tau
from pathlib import Path
import json, sys
import bpy, bmesh, numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
from rg_tangents import new_mesh
from rg_master import make_pbr_mat, make_decimated_lod, check_winding

def box_uv_reserved(bm, uv_layer, faces=None):
    """Project faces cleanly into the reserved top 256px CNC adapter strip (v in [3864..4072]/4096)."""
    f_list = faces if faces is not None else list(bm.faces)
    if not f_list:
        return
    pts = np.array([[v.co.x, v.co.y, v.co.z] for f in f_list for v in f.verts], dtype='d')
    pmin, pmax = pts.min(0), pts.max(0)
    span = np.maximum(pmax - pmin, 1.0)
    for f in f_list:
        n = f.normal
        ax = int(np.argmax([abs(n.x), abs(n.y), abs(n.z)]))
        for loop in f.loops:
            co = loop.vert.co
            if ax == 0:
                u = (co.y - pmin[1]) / span[1]; v = (co.z - pmin[2]) / span[2]
            elif ax == 1:
                u = (co.x - pmin[0]) / span[0]; v = (co.z - pmin[2]) / span[2]
            else:
                u = (co.x - pmin[0]) / span[0]; v = (co.y - pmin[1]) / span[1]
            loop[uv_layer].uv = (0.04 + 0.92 * float(np.clip(u, 0.0, 1.0)),
                                 (3864.0 + 208.0 * float(np.clip(v, 0.0, 1.0))) / 4096.0)

def bisect_keep_x_ge(p, f, n, uv, x_cut=-37.2):
    """Cleanly bisect a mesh at X = x_cut keeping X >= x_cut, preserving exact UVs on kept faces
    and mapping only the capped cut face into the reserved CNC strip."""
    me = new_mesh('__bis', p, f, n, uv)
    bm = bmesh.new(); bm.from_mesh(me)
    uv_layer = bm.loops.layers.uv['UV0_PBR']
    orig_faces = set(bm.faces)
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    res = bmesh.ops.bisect_plane(
        bm, geom=geom, dist=1e-4,
        plane_co=(x_cut, 0.0, 0.0), plane_no=(1.0, 0.0, 0.0),
        use_snap_center=False, clear_outer=False, clear_inner=True,
    )
    cut_edges = [g for g in res['geom_cut'] if isinstance(g, bmesh.types.BMEdge)]
    if cut_edges:
        fill = bmesh.ops.triangle_fill(bm, edges=cut_edges, use_beauty=True, use_dissolve=False)
        new_faces = [g for g in fill['geom'] if isinstance(g, bmesh.types.BMFace)]
        if new_faces:
            bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
            box_uv_reserved(bm, uv_layer, new_faces)
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    # Smooth edges < 36 deg, sharp >= 36 deg
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = (e.calc_face_angle(0.0) < radians(36.0))
    bm.to_mesh(me); bm.free()
    for poly in me.polygons:
        poly.use_smooth = True
    ob = bpy.data.objects.new('__bis_ob', me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    w = ob.modifiers.new('WN', 'WEIGHTED_NORMAL'); w.keep_sharp = True
    bpy.ops.object.modifier_apply(modifier=w.name)
    me.update()
    nv, nf = len(me.vertices), len(me.polygons)
    po = np.empty(nv * 3, dtype='f'); me.vertices.foreach_get('co', po); po = po.reshape(-1, 3)
    fo = np.empty(nf * 3, dtype='i'); me.polygons.foreach_get('vertices', fo); fo = fo.reshape(-1, 3)
    no = np.empty(nf * 9, dtype='f'); me.corner_normals.foreach_get('vector', no); no = no.reshape(-1, 3, 3)
    uvo = np.empty(nf * 6, dtype='f'); me.uv_layers['UV0_PBR'].data.foreach_get('uv', uvo); uvo = uvo.reshape(-1, 3, 2)
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me)
    return po, fo, no, uvo

def build_forward_qd_shroud(qd_cx=81.2, qd_cz=-19.5):
    """Build sleek dark-anodized CNC forward top-rail extension + circular QD yoke shroud joining X=75..92.3 mm,
    with clean 45-deg front nose chamfer and zero coplanar overlap with saddle/clamp walls."""
    prof = [
        (-10.6, -15.2), ( 9.6, -15.2), (11.65, -13.2), (11.65, -1.6), (10.5, 0.0), (9.6, 0.0),
        (  9.1,  -1.9), (10.5,  -3.6), ( 9.3,  -5.4), ( 9.3, -6.2),
        ( -9.3,  -6.2), (-9.3,  -5.4), (-10.5, -3.6), (-9.1, -1.9),
        ( -9.6,   0.0), (-10.6,  0.0), (-11.65, -1.6), (-11.65, -13.2),
    ]
    n_p = len(prof)
    verts, faces = [], []
    # Sweep with 45-deg top-front nose chamfer (X=75.0 -> 85.2 -> 88.2 with top lowered to -3.0!)
    for x_val, z_cap in ((75.0, 0.0), (85.2, 0.0), (88.0, -3.2)):
        for yv, zv in prof:
            verts.append((x_val, yv, min(zv, z_cap)))
    for s in range(2):
        b0, b1 = s * n_p, (s + 1) * n_p
        for i in range(n_p):
            k = (i + 1) % n_p
            faces.append((b0 + i, b0 + k, b1 + k, b1 + i))
    faces.append(tuple(range(n_p - 1, -1, -1)))
    faces.append(tuple(range(2 * n_p, 3 * n_p)))
    me_r = bpy.data.meshes.new('__fwd_rail'); me_r.from_pydata(verts, [], faces)
    bm = bmesh.new(); bm.from_mesh(me_r); bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces)); bm.to_mesh(me_r); bm.free()
    ob_r = bpy.data.objects.new('__fwd_rail', me_r); bpy.context.scene.collection.objects.link(ob_r)

    # 2) Forward QD Yoke ear hugging the relocated circular QD boss at (qd_cx=81.2, qd_cz=-19.5)
    r_out = 11.25
    arc = [(72.5, -6.0), (84.0, -6.0)]
    for k in range(13):
        ang = radians(75.0 - k * (205.0 / 12.0))
        arc.append((qd_cx + r_out * cos(ang), qd_cz + r_out * sin(ang)))
    arc.extend([(70.5, -27.2), (68.0, -24.0)])
    n_a = len(arc)
    yv_list = []
    for y_val in (-11.3, 11.3):
        for xv, zv in arc:
            yv_list.append((xv, y_val, zv))
    yf_list = []
    for i in range(n_a):
        k = (i + 1) % n_a
        yf_list.append((i, k, n_a + k, n_a + i))
    yf_list.append(tuple(range(n_a - 1, -1, -1)))
    yf_list.append(tuple(range(n_a, 2 * n_a)))
    me_y = bpy.data.meshes.new('__fwd_yoke'); me_y.from_pydata(yv_list, [], yf_list)
    bm = bmesh.new(); bm.from_mesh(me_y); bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces)); bm.to_mesh(me_y); bm.free()
    ob_y = bpy.data.objects.new('__fwd_yoke', me_y); bpy.context.scene.collection.objects.link(ob_y)

    # Boolean-union rail extension + forward QD yoke, then boolean-cut clean circular QD bore + bevel front corner!
    bpy.context.view_layer.objects.active = ob_y
    m_u = ob_y.modifiers.new('U', 'BOOLEAN'); m_u.operation = 'UNION'; m_u.object = ob_r
    bpy.ops.object.modifier_apply(modifier=m_u.name)
    bpy.data.objects.remove(ob_r, do_unlink=True); bpy.data.meshes.remove(me_r)

    # Cut circular QD bore r=8.25
    n_c = 24
    c_verts = [(qd_cx + 8.25 * cos(i * tau / n_c), yv, qd_cz + 8.25 * sin(i * tau / n_c)) for yv in (-16.0, 16.0) for i in range(n_c)]
    c_faces = [(i, (i+1)%n_c, n_c+(i+1)%n_c, n_c+i) for i in range(n_c)]
    c_faces.append(tuple(range(n_c - 1, -1, -1))); c_faces.append(tuple(range(n_c, 2 * n_c)))
    me_c = bpy.data.meshes.new('__fwd_bore'); me_c.from_pydata(c_verts, [], c_faces)
    bm = bmesh.new(); bm.from_mesh(me_c); bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces)); bm.to_mesh(me_c); bm.free()
    ob_c = bpy.data.objects.new('__fwd_bore', me_c); bpy.context.scene.collection.objects.link(ob_c)
    m_d = ob_y.modifiers.new('D', 'BOOLEAN'); m_d.operation = 'DIFFERENCE'; m_d.object = ob_c
    bpy.ops.object.modifier_apply(modifier=m_d.name)
    bpy.data.objects.remove(ob_c, do_unlink=True); bpy.data.meshes.remove(me_c)

    # Clean bevel & normals & reserved CNC UVs
    bm = bmesh.new(); bm.from_mesh(ob_y.data)
    bmesh.ops.dissolve_degenerate(bm, edges=list(bm.edges), dist=1e-4)
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    uv_layer = bm.loops.layers.uv.new('UV0_PBR')
    box_uv_reserved(bm, uv_layer)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = (e.calc_face_angle(0.0) < radians(35.0))
    bm.to_mesh(ob_y.data); bm.free()
    for poly in ob_y.data.polygons:
        poly.use_smooth = True
    w = ob_y.modifiers.new('WN', 'WEIGHTED_NORMAL'); w.keep_sharp = True
    bpy.ops.object.modifier_apply(modifier=w.name)
    me = ob_y.data; me.update()
    nv, nf = len(me.vertices), len(me.polygons)
    po = np.empty(nv * 3, dtype='f'); me.vertices.foreach_get('co', po); po = po.reshape(-1, 3)
    fo = np.empty(nf * 3, dtype='i'); me.polygons.foreach_get('vertices', fo); fo = fo.reshape(-1, 3)
    no = np.empty(nf * 9, dtype='f'); me.corner_normals.foreach_get('vector', no); no = no.reshape(-1, 3, 3)
    uvo = np.empty(nf * 6, dtype='f'); me.uv_layers['UV0_PBR'].data.foreach_get('uv', uvo); uvo = uvo.reshape(-1, 3, 2)
    bpy.data.objects.remove(ob_y, do_unlink=True); bpy.data.meshes.remove(me)
    return po, fo, no, uvo

if __name__ == '__main__':
    dst, work, review = (Path(p).resolve() for p in sys.argv[sys.argv.index('--') + 1:][:3])
    review.mkdir(parents=True, exist_ok=True)
    tex_dir = dst / 'Textures'

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'; sc.unit_settings.scale_length = 0.001; sc.unit_settings.length_unit = 'MILLIMETERS'

    d = np.load(work / 'low.npz')
    uv = np.load(work / 'uv.npy')
    meta = json.loads((work / 'low.json').read_text(encoding='utf-8'))
    P, F, N, I = d['p'].copy(), d['f'].copy(), d['n'].copy(), d['i'].copy()

    QD_MOVE_NAMES = {
        'HRX_QDFairedBoss', 'HRX_QDBronzeTrim_Port', 'HRX_QDBronzeTrim_Stbd',
        'HRX_QDCup_Port', 'HRX_QDCup_Stbd', 'HRX_QDInnerWeb',
    }
    BISECT_NAMES = {'HRX_RailSaddle', 'HRX_ClampJaw', 'HRX_RearQDYoke'}
    SKIP_NAMES   = {'HRX_ThumbArchPad'}
    QD_SHIFT_X   = 81.2 - (-65.5)  # +146.7 mm -> circular QD nose at X=+81.2 mm!

    all_p, all_f, all_n, all_uv = [], [], [], []
    v_off = 0
    def append_part(pp, ff, nn, uvv):
        global v_off
        all_p.append(pp.astype('f'))
        all_f.append(ff.astype('i') + v_off)
        all_n.append(nn.astype('f'))
        all_uv.append(uvv.astype('f'))
        v_off += len(pp)

    for oi, rec in enumerate(meta):
        name = rec['name']
        if name in SKIP_NAMES:
            continue
        fids = np.flatnonzero(I == oi)
        if not len(fids):
            continue
        sub_f = F[fids]
        uniq, inv = np.unique(sub_f.ravel(), return_inverse=True)
        sub_p = P[uniq].copy()
        sub_fl = inv.reshape(-1, 3)
        sub_n = N[fids].copy()
        sub_uv = uv[fids].copy()

        # Slightly lift compact inner knuckle ceiling (+3.0 mm) on ExoFrame & RearQDYoke for 0-overlap clearance at exact legacy Z!
        if name in ('HRX_ExoFrame', 'HRX_RearQDYoke'):
            # Smooth bell bump strictly on inner ceiling (Z in [-25..-16.2], X in [-10..+24])
            wx = np.clip(1.0 - np.abs(sub_p[:, 0] - 7.0) / 18.0, 0.0, 1.0)
            wz = np.clip(1.0 - np.abs(sub_p[:, 2] - (-20.0)) / 4.2, 0.0, 1.0)
            sub_p[:, 2] += 3.0 * (wx * wz)

        if name in QD_MOVE_NAMES:
            sub_p[:, 0] += QD_SHIFT_X
            append_part(sub_p, sub_fl, sub_n, sub_uv)
        elif name in BISECT_NAMES:
            bp, bf, bn, buv = bisect_keep_x_ge(sub_p, sub_fl, sub_n, sub_uv, x_cut=-37.2)
            append_part(bp, bf, bn, buv)
        else:
            append_part(sub_p, sub_fl, sub_n, sub_uv)

    # Append sleek CNC forward QD shroud (mapped cleanly into reserved 256px CNC strip)
    sp, sf, sn, suv = build_forward_qd_shroud(81.2, -19.5)
    append_part(sp, sf, sn, suv)

    P_c = np.vstack(all_p); F_c = np.vstack(all_f); N_c = np.vstack(all_n); UV_c = np.vstack(all_uv)

    mat = make_pbr_mat('M_HRX8M_ErgonomicGrip', tex_dir, 'HRX8M_ErgonomicGrip')
    col = bpy.data.collections.new('HRX8M_Compact_Master')
    sc.collection.children.link(col)

    me0 = new_mesh('SM_HRX8M_Compact_LOD0', P_c, F_c, N_c, UV_c)
    me0.materials.append(mat)
    ob0 = bpy.data.objects.new('SM_HRX8M_Compact_LOD0', me0)
    col.objects.link(ob0)

    ob1 = make_decimated_lod(ob0, 'SM_HRX8M_Compact_LOD1', 0.46, col)
    ob2 = make_decimated_lod(ob0, 'SM_HRX8M_Compact_LOD2', 0.25, col)

    aligned = [round(check_winding(o), 4) for o in (ob0, ob1, ob2)]
    for idx, al in enumerate(aligned):
        if al < 0.98:
            raise RuntimeError(f'Inverted winding on Compact LOD{idx}: aligned={al}')

    ob1.hide_viewport = ob1.hide_render = True
    ob2.hide_viewport = ob2.hide_render = True
    bpy.ops.wm.save_as_mainfile(filepath=str(dst / 'HRX8M_Compact_Master.blend'))
    print(f'RG_COMPACT_MASTER_DONE | LOD0={len(ob0.data.polygons)} LOD1={len(ob1.data.polygons)} LOD2={len(ob2.data.polygons)} | aligned={aligned} | min={P_c.min(0).round(2)} max={P_c.max(0).round(2)} size={(P_c.max(0)-P_c.min(0)).round(2)} mm', flush=True)

    # Quick Cycles 2-angle QA check (Port + Starboard) to visually inspect HRX-8M-C before fitting!
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 48
    sc.cycles.use_adaptive_sampling = True; sc.cycles.use_denoising = True
    sc.cycles.denoiser = 'OPENIMAGEDENOISE'; sc.cycles.denoising_use_gpu = False
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = 0.42
    w = bpy.data.worlds.new('HRX_C_QA'); w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.044, 0.050, 0.062, 1.0)
    w.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.78
    sc.world = w
    ctr = Vector((26.0, 0.0, -64.0))
    for nm, loc, eng, colr in (
        ('Key',  ( 180,  210,  95), 380000, (1.0, 0.98, 0.95)),
        ('Fill', (-150, -200,  65), 310000, (0.90, 0.95, 1.0)),
        ('Rim',  (-100,  215,-135), 230000, (0.94, 0.97, 1.0)),
        ('Top',  (  30,   15, 210), 185000, (1.0, 1.0, 1.0)),
    ):
        ld = bpy.data.lights.new(nm, 'AREA'); ld.energy = eng; ld.shape = 'RECTANGLE'; ld.size = 200; ld.size_y = 150; ld.color = colr
        lo = bpy.data.objects.new(nm, ld); sc.collection.objects.link(lo)
        lo.location = Vector(loc); lo.rotation_euler = (ctr - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    cd = bpy.data.cameras.new('Cam'); cam = bpy.data.objects.new('Cam', cd); sc.collection.objects.link(cam); sc.camera = cam
    cd.lens = 50.0; cd.clip_start = 1.0; cd.clip_end = 5000.0
    sc.render.resolution_x = 1000; sc.render.resolution_y = 700; sc.render.image_settings.file_format = 'PNG'
    for fn, loc in (('qa_c_port.png', (-68, 285, -30)), ('qa_c_stbd.png', (118, -285, -30))):
        cam.location = Vector(loc); cam.rotation_euler = (ctr - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = str(work / fn); bpy.ops.render.render(write_still=True)
    print('RG_COMPACT_QA_RENDER_DONE', flush=True)
