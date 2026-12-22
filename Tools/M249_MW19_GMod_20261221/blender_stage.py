"""Shared Blender 5.1 EEVEE PBR Studio Scene Builder for FPSGAME M249 + V9 Bare Hands.
Loads M249_Body_Master.blend (all 32 articulated M249 parts incl. Cover+Magnifier, CarryHandle,
Articulated Bipod, Dual Boxes, Dual 9-station 5.56 Belts, SidePort & Dual 30-rd Side STANAG Mags),
builds the true UE5 V9 open-hand bare-arm mesh with textured skin PBR shader (T_M4SkinV9_*),
and provides ultra-fast per-frame posing + EEVEE GPU rendering."""
from pathlib import Path
import math
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
WORK = BASE / 'Work' / HERE.name

BODY_BLEND = WORK / 'Model/M249_Body_Master.blend'
V9_NPZ_PATH = BASE / 'Work/DE50XReview_R51_20261217/V9.npz'
SKIN_DIR = BASE / 'SourceAssets/BareSkinV9M4_20261017/Work'

BASE_PARTS = [
    'WPN_root',
    'M249_Cover',
    'M249_Tray',
    'M249_Charge',
    'M249_Trigger',
    'M249_CarryHandle',
    'M249_BipodBase',
    'M249_BipodLegA',
    'M249_BipodLegB',
    'M249_Box',
    'New_M249_Box',
    'M249_DustCover',
    'M249_SideMag',
    'New_M249_SideMag',
]
OLD_BELT_PARTS = [f'M249_Belt_{i:02d}' for i in range(9)]
NEW_BELT_PARTS = [f'New_M249_Belt_{i:02d}' for i in range(9)]
PART_NAMES = BASE_PARTS + OLD_BELT_PARTS + NEW_BELT_PARTS + ['Camera']
CAM_IDX = len(PART_NAMES) - 1


def _configure_world_and_lights(sc):
    sc.render.engine = 'BLENDER_EEVEE'
    sc.view_settings.view_transform = 'AgX'
    try:
        sc.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    sc.view_settings.exposure = 0.18

    world = bpy.data.worlds.new('M249_StudioWorld')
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
    ramp.color_ramp.elements[0].color = (0.06, 0.07, 0.09, 1.0)
    ramp.color_ramp.elements[1].position = 0.50
    ramp.color_ramp.elements[1].color = (0.40, 0.45, 0.52, 1.0)
    e2 = ramp.color_ramp.elements.new(0.80)
    e2.color = (1.35, 1.38, 1.44, 1.0)
    e3 = ramp.color_ramp.elements.new(0.96)
    e3.color = (0.62, 0.68, 0.75, 1.0)
    bg_refl = nt.nodes.new('ShaderNodeBackground')
    bg_refl.inputs[1].default_value = 1.30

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
        ('KeySoftbox',   (-65.0, -45.0, 95.0),  (8.0, 38.0, -8.0),  290000.0, 70.0, (1.00, 0.95, 0.90)),
        ('FillSoftbox',  ( 80.0,  20.0, 55.0),  (8.0, 38.0, -8.0),  170000.0, 85.0, (0.84, 0.92, 1.00)),
        ('RimTop',       ( 15.0, 125.0, 75.0),  (8.0, 35.0, -8.0),  250000.0, 65.0, (0.98, 0.99, 1.00)),
        ('UnderBounce',  (  5.0,  30.0, -65.0), (8.0, 35.0, -8.0),   70000.0, 90.0, (0.82, 0.88, 0.96)),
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
    # -1=always (incl. native M249_DustCover), 0=OldBox, 1=OldBelt, 2=NewBox, 3=NewBelt, 5=OldSideMag, 6=NewSideMag
    if bname == 'M249_Box':
        return 0
    if bname.startswith('M249_Belt_'):
        return 1
    if bname == 'New_M249_Box':
        return 2
    if bname.startswith('New_M249_Belt_'):
        return 3
    if bname == 'M249_SideMag':
        return 5
    if bname == 'New_M249_SideMag':
        return 6
    return -1


def build_m249_scene(res_x=1152, res_y=648, samples=16, model_scale=1.0):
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

    hands_obj = _build_v9_hands_mesh()

    cam_d = bpy.data.cameras.new('Cam_1P')
    cam_d.sensor_width = 36.0
    cam_d.sensor_fit = 'HORIZONTAL'
    cam_d.clip_start = 1.5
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


def apply_frame(ctx, pts_v9, actors_33, fov=78.0, custom_cam=None, vis_flags=(True, True, False, False, False, False, False)):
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
            obj.matrix_world = Matrix(actors_33[idx].tolist())

    cam = ctx['cam']
    if custom_cam is not None:
        cam.matrix_world = Matrix(custom_cam.tolist())
    else:
        cam.matrix_world = Matrix(actors_33[CAM_IDX].tolist())
    set_fov_4x3(cam.data, fov)
