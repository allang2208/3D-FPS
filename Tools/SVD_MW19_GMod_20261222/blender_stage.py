"""Shared Blender 5.1 EEVEE PBR Studio Scene Builder for FPSGAME SVD Dragunov + V9 Bare Hands.
Loads SVD_Body_Master.blend (8 articulated parts: WPN_root, SVD_Bolt, SVD_MagRel, SVD_Safety,
SVD_MagA, SVD_MagB, SVD_ExtMagA, SVD_ExtMagB), builds the true UE5 V9 open-hand bare-arm mesh with
textured skin PBR shader (T_M4SkinV9_*), and provides fast per-frame posing + EEVEE GPU rendering."""
from pathlib import Path
import math
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
WORK = BASE / 'Work' / HERE.name

BODY_BLEND = WORK / 'Model/SVD_Body_Master.blend'
V9_NPZ_PATH = BASE / 'Work/DE50XReview_R51_20261217/V9.npz'
SKIN_DIR = BASE / 'SourceAssets/BareSkinV9M4_20261017/Work'
MOD_STOCK_FBX = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\TelescopicStockUpgrade_20261221\Game_R3\FittedExports\SVD\SM_SVD_VKT68S_LOD0.fbx')

PART_NAMES = [
    'WPN_root',
    'SVD_Bolt',
    'SVD_MagRel',
    'SVD_Safety',
    'SVD_MagA',
    'SVD_MagB',
    'SVD_ExtMagA',
    'SVD_ExtMagB',
    'Camera',
]
CAM_IDX = len(PART_NAMES) - 1


def _configure_world_and_lights(sc):
    sc.render.engine = 'BLENDER_EEVEE'
    sc.view_settings.view_transform = 'AgX'
    try:
        sc.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    sc.view_settings.exposure = 0.24

    world = bpy.data.worlds.new('SVD_StudioWorld')
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld')

    bg_cam = nt.nodes.new('ShaderNodeBackground')
    bg_cam.inputs[0].default_value = (0.042, 0.056, 0.074, 1.0)
    bg_cam.inputs[1].default_value = 1.0

    tex_coord = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.07, 0.08, 0.10, 1.0)
    ramp.color_ramp.elements[1].position = 0.50
    ramp.color_ramp.elements[1].color = (0.44, 0.48, 0.56, 1.0)
    e2 = ramp.color_ramp.elements.new(0.80)
    e2.color = (1.42, 1.45, 1.50, 1.0)
    e3 = ramp.color_ramp.elements.new(0.96)
    e3.color = (0.66, 0.72, 0.80, 1.0)
    bg_refl = nt.nodes.new('ShaderNodeBackground')
    bg_refl.inputs[1].default_value = 1.38

    lp = nt.nodes.new('ShaderNodeLightPath')
    mix_sh = nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(tex_coord.outputs['Generated'], sep.inputs['Vector'])
    nt.links.new(sep.outputs['Z'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bg_refl.inputs['Color'])
    nt.links.new(lp.outputs['Is Camera Ray'], mix_sh.inputs['Fac'])
    nt.links.new(bg_refl.outputs['Background'], mix_sh.inputs[1])
    nt.links.new(bg_cam.outputs['Background'], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs['Shader'], out.inputs['Surface'])

    for o in list(bpy.data.objects):
        if o.type in ('LIGHT', 'CAMERA'):
            bpy.data.objects.remove(o, do_unlink=True)

    for name, loc, tgt, energy, size, color in [
        ('KeySoftbox',   (-65.0, -45.0, 95.0),  (6.0, 36.0, -8.0),  320000.0, 70.0, (1.00, 0.95, 0.90)),
        ('FillSoftbox',  ( 80.0,  20.0, 55.0),  (6.0, 36.0, -8.0),  195000.0, 85.0, (0.85, 0.92, 1.00)),
        ('RimTop',       ( 15.0, 125.0, 75.0),  (6.0, 34.0, -8.0),  260000.0, 65.0, (0.98, 0.99, 1.00)),
        ('UnderBounce',  (  5.0,  30.0, -65.0), (6.0, 34.0, -8.0),   95000.0, 90.0, (0.84, 0.90, 0.98)),
    ]:
        ld = bpy.data.lights.new(name, type='AREA')
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()


def _make_v9_skin_material():
    m = bpy.data.materials.new('M_V9_BareSkin')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    bs = nt.nodes.new('ShaderNodeBsdfPrincipled'); bs.location = (180, 0)
    out = nt.nodes.new('ShaderNodeOutputMaterial'); out.location = (480, 0)
    nt.links.new(bs.outputs[0], out.inputs['Surface'])

    t_bc = nt.nodes.new('ShaderNodeTexImage'); t_bc.location = (-680, 260)
    t_bc.image = bpy.data.images.load(str(SKIN_DIR / 'T_M4SkinV9_Colour.png'), check_existing=False)
    t_bc.image.colorspace_settings.name = 'sRGB'

    hsv = nt.nodes.new('ShaderNodeHueSaturation'); hsv.location = (-360, 260)
    hsv.inputs['Saturation'].default_value = 1.06
    hsv.inputs['Value'].default_value = 0.62
    nt.links.new(t_bc.outputs[0], hsv.inputs['Color'])

    tint = nt.nodes.new('ShaderNodeMix'); tint.data_type = 'RGBA'; tint.blend_type = 'MULTIPLY'
    tint.location = (-120, 260)
    tint.inputs['Factor'].default_value = 1.0
    tint.inputs[7].default_value = (1.0, 0.93, 0.89, 1.0)
    nt.links.new(hsv.outputs[0], tint.inputs[6])
    nt.links.new(tint.outputs[2], bs.inputs['Base Color'])

    t_ms = nt.nodes.new('ShaderNodeTexImage'); t_ms.location = (-680, -20)
    t_ms.image = bpy.data.images.load(str(SKIN_DIR / 'T_M4SkinV9_Masks.png'), check_existing=False)
    t_ms.image.colorspace_settings.name = 'Non-Color'
    sep = nt.nodes.new('ShaderNodeSeparateColor'); sep.location = (-360, -20)
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.location = (-120, -20)
    mr.inputs['From Min'].default_value = 0.0
    mr.inputs['From Max'].default_value = 1.0
    mr.inputs['To Min'].default_value = 0.46
    mr.inputs['To Max'].default_value = 0.74
    nt.links.new(t_ms.outputs[0], sep.inputs[0])
    nt.links.new(sep.outputs[1], mr.inputs[0])
    nt.links.new(mr.outputs[0], bs.inputs['Roughness'])
    bs.inputs['Metallic'].default_value = 0.0
    if 'Specular IOR Level' in bs.inputs:
        bs.inputs['Specular IOR Level'].default_value = 0.32
    if 'Subsurface Weight' in bs.inputs:
        bs.inputs['Subsurface Weight'].default_value = 0.14
        if 'Subsurface Radius' in bs.inputs:
            bs.inputs['Subsurface Radius'].default_value = (1.0, 0.32, 0.18)
        if 'Subsurface Scale' in bs.inputs:
            bs.inputs['Subsurface Scale'].default_value = 0.45

    t_nm = nt.nodes.new('ShaderNodeTexImage'); t_nm.location = (-680, -300)
    t_nm.image = bpy.data.images.load(str(SKIN_DIR / 'normal_gl16.png'), check_existing=False)
    t_nm.image.colorspace_settings.name = 'Non-Color'
    nm = nt.nodes.new('ShaderNodeNormalMap'); nm.location = (-260, -300)
    nm.inputs['Strength'].default_value = 1.05
    nt.links.new(t_nm.outputs[0], nm.inputs['Color'])
    nt.links.new(nm.outputs[0], bs.inputs['Normal'])
    return m


def _upgrade_pso_reticle_shader(model_scale=1.0, wpn_obj=None):
    """Build a crisp illuminated Russian PSO-1 ocular glass disk (chevron + mil stadia) cleanly seated
    inside the PSO-1 rubber eyecup so ADS renders a sharp sniper sight picture."""
    m = bpy.data.materials.get('SM_SVD_ScopeLens.001')
    if m is None:
        m = bpy.data.materials.new('SM_SVD_ScopeLens.001')
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); out.location = (640, 0)
    bs = nt.nodes.new('ShaderNodeBsdfPrincipled'); bs.location = (220, 120)
    bs.inputs['Base Color'].default_value = (0.012, 0.022, 0.026, 1.0)
    bs.inputs['Metallic'].default_value = 0.04
    bs.inputs['Roughness'].default_value = 0.06
    if 'Coat Weight' in bs.inputs:
        bs.inputs['Coat Weight'].default_value = 0.40
        bs.inputs['Coat Roughness'].default_value = 0.04

    # Auto-detect exact frontmost ocular cap Y along the PSO-1 optical axis so our reticle glass sits cleanly in front of it!
    cx = -0.725 * model_scale
    cz = 10.435 * model_scale
    cy = -11.65 * model_scale
    if wpn_obj is not None:
        cap_ys = [p.center.y for p in wpn_obj.data.polygons
                  if -13.5 * model_scale <= p.center.y <= -8.0 * model_scale
                  and math.hypot(p.center.x - cx, p.center.z - cz) < 0.45 * model_scale]
        if cap_ys:
            cy = min(cap_ys) - 0.14 * model_scale
            print(f'PSO_RETICLE_AUTO_Y cap_min={min(cap_ys):.3f} -> disk_y={cy:.3f}', flush=True)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sub = nt.nodes.new('ShaderNodeVectorMath'); sub.operation = 'SUBTRACT'
    sub.inputs[1].default_value = (cx, cy, cz)
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sub.inputs[0])
    nt.links.new(sub.outputs['Vector'], sep.inputs['Vector'])

    ax = nt.nodes.new('ShaderNodeMath'); ax.operation = 'ABSOLUTE'
    az = nt.nodes.new('ShaderNodeMath'); az.operation = 'ABSOLUTE'
    nt.links.new(sep.outputs['X'], ax.inputs[0])
    nt.links.new(sep.outputs['Z'], az.inputs[0])

    # Razor-sharp 0.20mm PSO-1 reticle lines (horizontal mil stadia + lower vertical post + central chevron ^)
    lw = 0.020 * model_scale
    hz1 = nt.nodes.new('ShaderNodeMath'); hz1.operation = 'LESS_THAN'; hz1.inputs[1].default_value = lw
    hx1 = nt.nodes.new('ShaderNodeMath'); hx1.operation = 'GREATER_THAN'; hx1.inputs[1].default_value = 0.14 * model_scale
    hx2 = nt.nodes.new('ShaderNodeMath'); hx2.operation = 'LESS_THAN'; hx2.inputs[1].default_value = 0.78 * model_scale
    ha = nt.nodes.new('ShaderNodeMath'); ha.operation = 'MULTIPLY'
    hb = nt.nodes.new('ShaderNodeMath'); hb.operation = 'MULTIPLY'
    nt.links.new(az.outputs[0], hz1.inputs[0]); nt.links.new(ax.outputs[0], hx1.inputs[0]); nt.links.new(ax.outputs[0], hx2.inputs[0])
    nt.links.new(hz1.outputs[0], ha.inputs[0]); nt.links.new(hx1.outputs[0], ha.inputs[1])
    nt.links.new(ha.outputs[0], hb.inputs[0]); nt.links.new(hx2.outputs[0], hb.inputs[1])

    vx1 = nt.nodes.new('ShaderNodeMath'); vx1.operation = 'LESS_THAN'; vx1.inputs[1].default_value = lw
    vz1 = nt.nodes.new('ShaderNodeMath'); vz1.operation = 'LESS_THAN'; vz1.inputs[1].default_value = -0.14 * model_scale
    vz2 = nt.nodes.new('ShaderNodeMath'); vz2.operation = 'GREATER_THAN'; vz2.inputs[1].default_value = -0.78 * model_scale
    va = nt.nodes.new('ShaderNodeMath'); va.operation = 'MULTIPLY'
    vb = nt.nodes.new('ShaderNodeMath'); vb.operation = 'MULTIPLY'
    nt.links.new(ax.outputs[0], vx1.inputs[0]); nt.links.new(sep.outputs['Z'], vz1.inputs[0]); nt.links.new(sep.outputs['Z'], vz2.inputs[0])
    nt.links.new(vx1.outputs[0], va.inputs[0]); nt.links.new(vz1.outputs[0], va.inputs[1])
    nt.links.new(va.outputs[0], vb.inputs[0]); nt.links.new(vz2.outputs[0], vb.inputs[1])

    ch_add = nt.nodes.new('ShaderNodeMath'); ch_add.operation = 'ADD'
    ch_abs = nt.nodes.new('ShaderNodeMath'); ch_abs.operation = 'ABSOLUTE'
    ch_t = nt.nodes.new('ShaderNodeMath'); ch_t.operation = 'LESS_THAN'; ch_t.inputs[1].default_value = 0.025 * model_scale
    ch_w = nt.nodes.new('ShaderNodeMath'); ch_w.operation = 'LESS_THAN'; ch_w.inputs[1].default_value = 0.11 * model_scale
    ch_m = nt.nodes.new('ShaderNodeMath'); ch_m.operation = 'MULTIPLY'
    nt.links.new(sep.outputs['Z'], ch_add.inputs[0]); nt.links.new(ax.outputs[0], ch_add.inputs[1])
    nt.links.new(ch_add.outputs[0], ch_abs.inputs[0]); nt.links.new(ch_abs.outputs[0], ch_t.inputs[0])
    nt.links.new(ax.outputs[0], ch_w.inputs[0])
    nt.links.new(ch_t.outputs[0], ch_m.inputs[0]); nt.links.new(ch_w.outputs[0], ch_m.inputs[1])

    m1 = nt.nodes.new('ShaderNodeMath'); m1.operation = 'MAXIMUM'
    m2 = nt.nodes.new('ShaderNodeMath'); m2.operation = 'MAXIMUM'
    nt.links.new(hb.outputs[0], m1.inputs[0]); nt.links.new(vb.outputs[0], m1.inputs[1])
    nt.links.new(m1.outputs[0], m2.inputs[0]); nt.links.new(ch_m.outputs[0], m2.inputs[1])

    em = nt.nodes.new('ShaderNodeMath'); em.operation = 'MULTIPLY'; em.inputs[1].default_value = 5.5
    nt.links.new(m2.outputs[0], em.inputs[0])
    bs.inputs['Emission Color'].default_value = (1.0, 0.20, 0.06, 1.0)
    nt.links.new(em.outputs[0], bs.inputs['Emission Strength'])
    nt.links.new(bs.outputs[0], out.inputs['Surface'])

    # Add a crisp 32-segment ocular lens disk inside WPN_root right behind the eyecup opening (Y=-10.25)
    # so the internal scope cap never occludes the illuminated PSO-1 glass!
    if wpn_obj is not None:
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(wpn_obj.data)
        mat_idx = None
        for si, mat in enumerate(wpn_obj.data.materials):
            if mat == m:
                mat_idx = si
                break
        if mat_idx is None:
            wpn_obj.data.materials.append(m)
            mat_idx = len(wpn_obj.data.materials) - 1
        r = 1.06 * model_scale
        n_seg = 36
        ring_v = []
        for k in range(n_seg):
            ang = 2.0 * math.pi * k / n_seg
            ring_v.append(bm.verts.new((cx + r * math.cos(ang), cy, cz + r * math.sin(ang))))
        # Face normal pointing -Y toward the player's eye
        f = bm.faces.new(ring_v)
        f.material_index = mat_idx
        f.smooth = False
        bm.normal_update()
        if f.normal.y > 0.0:
            f.normal_flip()
        bm.to_mesh(wpn_obj.data)
        bm.free()
        wpn_obj.data.update()


def _build_v9_hands_mesh():
    me_npz = np.load(V9_NPZ_PATH)
    co = me_npz['co'].astype('f')
    vi = me_npz['vi'].astype('i')
    tri = me_npz['tri'].astype('i')
    uv = me_npz['uv'].astype('f')
    faces_vi = vi[tri]

    mesh = bpy.data.meshes.new('V9_BareArms_Mesh')
    mesh.from_pydata(co.tolist(), [], faces_vi.tolist())
    mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))

    uv_layer = mesh.uv_layers.new(name='UVMap')
    uv_flat = uv[tri.ravel()].ravel()
    uv_layer.data.foreach_set('uv', uv_flat)
    mesh.update()

    skin_mat = _make_v9_skin_material()
    mesh.materials.append(skin_mat)

    obj = bpy.data.objects.new('V9_BareArms', mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _vis_group(bname):
    # -1 = always visible, 0 = MagA (10rd), 1 = MagB (10rd), 2 = ExtMagA (20rd), 3 = ExtMagB (20rd)
    return {'SVD_MagA': 0, 'SVD_MagB': 1, 'SVD_ExtMagA': 2, 'SVD_ExtMagB': 3}.get(bname, -1)


def build_svd_scene(res_x=1152, res_y=648, samples=16, model_scale=0.98):
    bpy.ops.wm.open_mainfile(filepath=str(BODY_BLEND), load_ui=False)
    sc = bpy.context.scene
    sc.unit_settings.scale_length = 0.01
    sc.unit_settings.length_unit = 'CENTIMETERS'

    _configure_world_and_lights(sc)
    sc.render.resolution_x = res_x
    sc.render.resolution_y = res_y
    if hasattr(sc.eevee, 'taa_render_samples'):
        sc.eevee.taa_render_samples = samples
    sc.render.image_settings.file_format = 'PNG'

    part_objs = {}
    vis_groups = {}
    for idx, pname in enumerate(PART_NAMES[:-1]):
        o = bpy.data.objects.get(pname)
        if o is not None:
            part_objs[idx] = o
            vis_groups[idx] = _vis_group(pname)
            if abs(model_scale - 1.0) > 1e-5:
                o.data.transform(Matrix.Scale(model_scale, 4))

    _upgrade_pso_reticle_shader(model_scale, part_objs.get(0))

    # Separate SVD_FactoryStock polygons from WPN_root so modular-stock melee previews can toggle cleanly!
    fac_stock_obj = None
    mod_stock_obj = None
    wpn_obj = part_objs.get(0)
    if wpn_obj is not None:
        fac_si = next((i for i, m in enumerate(wpn_obj.data.materials) if m and m.name == 'SVD_FactoryStock'), None)
        if fac_si is not None:
            bpy.ops.object.select_all(action='DESELECT')
            wpn_obj.select_set(True)
            bpy.context.view_layer.objects.active = wpn_obj
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_all(action='DESELECT')
            bpy.context.object.active_material_index = fac_si
            bpy.ops.object.material_slot_select()
            bpy.ops.mesh.separate(type='SELECTED')
            bpy.ops.object.mode_set(mode='OBJECT')
            sep_objs = [o for o in bpy.context.selected_objects if o != wpn_obj]
            if sep_objs:
                fac_stock_obj = sep_objs[0]
                fac_stock_obj.name = 'SVD_FactoryStock_Part'
    if MOD_STOCK_FBX.exists():
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(MOD_STOCK_FBX))
        added = [o for o in bpy.data.objects if o not in before and o.type == 'MESH']
        if added:
            bpy.ops.object.select_all(action='DESELECT')
            for o in added:
                o.select_set(True)
            bpy.context.view_layer.objects.active = added[0]
            if len(added) > 1:
                bpy.ops.object.join()
            mod_stock_obj = bpy.context.view_layer.objects.active
            mod_stock_obj.name = 'SVD_ModStock_VKT68S'
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            co = np.array([tuple(v.co) for v in mod_stock_obj.data.vertices], dtype='d')
            s_unit = 100.0 if np.abs(co).max() < 2.0 else 1.0
            for v in mod_stock_obj.data.vertices:
                v.co = (-v.co.x * s_unit * model_scale, -v.co.y * s_unit * model_scale, v.co.z * s_unit * model_scale)
            mod_stock_obj.data.update()
            # Give clean tactical gunmetal polymer PBR material (explicit node creation for locale safety!)
            mm = bpy.data.materials.new('M_SVD_ModStock_Preview')
            mm.use_nodes = True
            nt = mm.node_tree
            nt.nodes.clear()
            out_n = nt.nodes.new('ShaderNodeOutputMaterial')
            bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
            bs.inputs['Base Color'].default_value = (0.055, 0.060, 0.068, 1.0)
            bs.inputs['Metallic'].default_value = 0.25
            bs.inputs['Roughness'].default_value = 0.42
            nt.links.new(bs.outputs[0], out_n.inputs['Surface'])
            mod_stock_obj.data.materials.clear()
            mod_stock_obj.data.materials.append(mm)
            mod_stock_obj.hide_render = True
            mod_stock_obj.hide_viewport = True

    hands_obj = _build_v9_hands_mesh()

    cam_d = bpy.data.cameras.new('Cam_1P')
    cam_d.sensor_width = 36.0
    cam_d.sensor_fit = 'HORIZONTAL'
    cam_d.clip_start = 1.2
    cam_d.clip_end = 400.0
    cam = bpy.data.objects.new('Cam_1P', cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam

    return dict(
        scene=sc,
        cam=cam,
        hands=hands_obj,
        parts=part_objs,
        vis_groups=vis_groups,
        fac_stock=fac_stock_obj,
        mod_stock=mod_stock_obj,
    )


def set_fov_4x3(cam_data, fov_4x3_deg):
    tan_v_half = 0.75 * math.tan(math.radians(fov_4x3_deg * 0.5))
    tan_h_half = tan_v_half * (16.0 / 9.0)
    cam_data.angle_x = 2.0 * math.atan(tan_h_half)


def look_at_cam(eye, tgt, up=(0.0, 0.0, 1.0)):
    eye = np.asarray(eye, dtype='d'); tgt = np.asarray(tgt, dtype='d'); up = np.asarray(up, dtype='d')
    z = eye - tgt; z /= max(np.linalg.norm(z), 1e-9)
    x = np.cross(up, z); x /= max(np.linalg.norm(x), 1e-9)
    y = np.cross(z, x); y /= max(np.linalg.norm(y), 1e-9)
    M = np.eye(4, dtype='d'); M[:3, 0] = x; M[:3, 1] = y; M[:3, 2] = z; M[:3, 3] = eye
    return M


def apply_frame(ctx, pts_v9, actors, fov=78.0, custom_cam=None, vis_flags=(True, False, False, False), use_mod_stock=False):
    me = ctx['hands'].data
    me.vertices.foreach_set('co', np.ascontiguousarray(pts_v9, dtype=np.float32).ravel())
    me.update()

    parts = ctx['parts']
    vgrp = ctx['vis_groups']
    for idx, obj in parts.items():
        g = vgrp[idx]
        visible = True if g < 0 else bool(vis_flags[g])
        obj.hide_render = not visible
        obj.hide_viewport = not visible
        if visible:
            obj.matrix_world = Matrix(actors[idx].tolist())

    fac_o = ctx.get('fac_stock')
    mod_o = ctx.get('mod_stock')
    if fac_o is not None:
        fac_o.hide_render = bool(use_mod_stock)
        fac_o.hide_viewport = bool(use_mod_stock)
        if not use_mod_stock:
            fac_o.matrix_world = Matrix(actors[0].tolist())
    if mod_o is not None:
        mod_o.hide_render = not bool(use_mod_stock)
        mod_o.hide_viewport = not bool(use_mod_stock)
        if use_mod_stock:
            mod_o.matrix_world = Matrix(actors[0].tolist())

    cam = ctx['cam']
    if custom_cam is not None:
        cam.matrix_world = Matrix(custom_cam.tolist())
    else:
        cam.matrix_world = Matrix(actors[CAM_IDX].tolist())
    set_fov_4x3(cam.data, fov)
