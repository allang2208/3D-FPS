"""Shared Blender 5.1 EEVEE PBR Studio Scene Builder for FPSGAME PKM + V9 Bare Hands.
Loads PKM_Body_Master.blend (all 54 articulated PKM parts with 8 packed PBR materials incl. AmmoBox30 OliveBox),
builds the true UE5 V9 open-hand bare-arm mesh with textured skin PBR shader (T_M4SkinV9_*),
and provides ultra-fast per-frame posing + EEVEE GPU rendering."""
from pathlib import Path
import json, math
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
WORK = BASE / 'Work' / HERE.name

BODY_BLEND = WORK / 'Model/PKM_Body_Master.blend'
V9_NPZ_PATH = BASE / 'Work/DE50XReview_R51_20261217/V9.npz'
SKIN_DIR = BASE / 'SourceAssets/BareSkinV9M4_20261017/Work'

BASE_PARTS = [
    'WPN_root',
    'PKM_Cover',
    'PKM_Tray',
    'PKM_Latch',
    'PKM_Charge',
    'PKM_InnerCarrier',
    'PKM_Trigger',
    'PKM_CarryHandle',
    'PKM_Box',
    'PKM_BoxLid',
    'PKM_EmptyLink',
    'New_PKM_Box',
    'New_PKM_BoxLid',
]
OLD_BELT_PARTS = [f'PKM_Belt_{i:02d}' for i in range(21)]
NEW_BELT_PARTS = [f'New_PKM_Belt_{i:02d}' for i in range(21)]
PART_NAMES = BASE_PARTS + OLD_BELT_PARTS + NEW_BELT_PARTS + ['Camera']
CAM_IDX = len(PART_NAMES) - 1


def _configure_world_and_lights(sc):
    sc.render.engine = 'BLENDER_EEVEE'
    sc.view_settings.view_transform = 'AgX'
    try:
        sc.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    sc.view_settings.exposure = 0.15

    world = bpy.data.worlds.new('PKM_StudioWorld')
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld')

    # Clean dark slate studio backdrop for camera rays
    bg_cam = nt.nodes.new('ShaderNodeBackground')
    bg_cam.inputs[0].default_value = (0.042, 0.056, 0.074, 1.0)
    bg_cam.inputs[1].default_value = 1.0

    # Rich studio reflection gradient for non-camera rays (crisp blued-steel & brass speculars!)
    tex_coord = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.06, 0.07, 0.09, 1.0)
    ramp.color_ramp.elements[1].position = 0.50
    ramp.color_ramp.elements[1].color = (0.38, 0.43, 0.50, 1.0)
    e2 = ramp.color_ramp.elements.new(0.80)
    e2.color = (1.30, 1.32, 1.38, 1.0)
    e3 = ramp.color_ramp.elements.new(0.96)
    e3.color = (0.60, 0.65, 0.72, 1.0)
    bg_refl = nt.nodes.new('ShaderNodeBackground')
    bg_refl.inputs[1].default_value = 1.25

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

    # Note: PKM scene is in cm (scale_length=0.01) -> positions are in cm around (+10, +35, -8)
    # 1 Blender unit = 1 cm (scene scale_length=0.01), so use realistic cm coordinates & area light power
    for name, loc, tgt, energy, size, color in [
        ('KeySoftbox',   (-65.0, -45.0, 95.0),  (8.0, 38.0, -8.0),  280000.0, 70.0, (1.00, 0.95, 0.90)),
        ('FillSoftbox',  ( 80.0,  20.0, 55.0),  (8.0, 38.0, -8.0),  160000.0, 85.0, (0.84, 0.92, 1.00)),
        ('RimTop',       ( 15.0, 125.0, 75.0),  (8.0, 35.0, -8.0),  240000.0, 65.0, (0.98, 0.99, 1.00)),
        ('UnderBounce',  (  5.0,  30.0, -65.0), (8.0, 35.0, -8.0),   65000.0, 90.0, (0.82, 0.88, 0.96)),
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

    # Warm balanced natural skin tone calibration matching approved review look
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
            bs.inputs['Subsurface Scale'].default_value = 0.45  # cm scale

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
    faces_vi = vi[tri]  # (F, 3) indices into co!

    mesh = bpy.data.meshes.new('V9_BareArms_Mesh')
    mesh.from_pydata(co.tolist(), [], faces_vi.tolist())
    mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))

    # Assign per-loop UVs matching tri indices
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
    # -1=always, 0=OldBox, 1=OldBelt, 2=NewBox, 3=NewBelt, 4=EmptyLink
    if bname in ('PKM_Box', 'PKM_BoxLid'):
        return 0
    if bname.startswith('PKM_Belt_'):
        return 1
    if bname in ('New_PKM_Box', 'New_PKM_BoxLid'):
        return 2
    if bname.startswith('New_PKM_Belt_'):
        return 3
    if bname == 'PKM_EmptyLink':
        return 4
    return -1


def build_pkm_scene(res_x=1152, res_y=648, samples=16, model_scale=1.0):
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

    # Slightly lift metallic PKM Body roughness floor & ensure crisp specular contrast under AgX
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
    """Match Source/ModernGL 4:3-based vertical FOV formula on 16:9 canvas."""
    # fy = 4 / (3 * tan(fov/2)) -> tan(vfov/2) = 1 / fy = 0.75 * tan(fov/2)
    tan_v_half = 0.75 * math.tan(math.radians(fov_4x3_deg * 0.5))
    tan_h_half = tan_v_half * (16.0 / 9.0)
    cam_data.angle_x = 2.0 * math.atan(tan_h_half)


def apply_frame(ctx, pts_v9, actors_56, fov=78.0, custom_cam=None, vis_flags=(True, True, False, False, True)):
    # 1. Update deformed V9 hand mesh vertices
    me = ctx['hands'].data
    me.vertices.foreach_set('co', np.ascontiguousarray(pts_v9, dtype=np.float32).ravel())
    me.update()

    # 2. Update all 55 PKM articulated objects + visibility flags
    for idx, obj in ctx['parts'].items():
        vg = ctx['vis_groups'][idx]
        if vg < 0:
            vis = True
        elif vg < len(vis_flags):
            vis = bool(vis_flags[vg])
        else:
            vis = bool(vis_flags[1])
        obj.hide_render = not vis
        obj.hide_viewport = not vis
        if vis:
            obj.matrix_world = Matrix(actors_56[idx].tolist())

    # 3. Update camera matrix & FOV
    cam_m = custom_cam if custom_cam is not None else actors_56[CAM_IDX]
    ctx['cam'].matrix_world = Matrix(cam_m.tolist())
    set_fov_4x3(ctx['cam'].data, fov)
    bpy.context.view_layer.update()


def look_at_cam(eye, target, up=np.array([0.0, 0.0, 1.0])):
    eye = np.asarray(eye, dtype='d')
    target = np.asarray(target, dtype='d')
    z_ax = eye - target
    z_ax /= max(np.linalg.norm(z_ax), 1e-9)
    x_ax = np.cross(up, z_ax)
    x_ax /= max(np.linalg.norm(x_ax), 1e-9)
    y_ax = np.cross(z_ax, x_ax)
    y_ax /= max(np.linalg.norm(y_ax), 1e-9)
    M = np.eye(4, dtype='d')
    M[:3, 0] = x_ax; M[:3, 1] = y_ax; M[:3, 2] = z_ax; M[:3, 3] = eye
    return M
