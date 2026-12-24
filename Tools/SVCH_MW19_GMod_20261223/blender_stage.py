"""Shared Blender 5.1 EEVEE PBR Studio Scene Builder for FPSGAME SVCh (`SK_SVCH_RealFoldingSights`) + V9 Bare Hands.
Loads SVCH_Body_Master.blend (7 articulated parts: WPN_root, SVCH_Bolt, SVCH_Trigger, SVCH_MagA/B, SVCH_ExtMagA/B),
supports toggling factory stock (`KVInhibitor_stock`) vs upgraded `SM_TacticalStock_SVCH.fbx` for modular-stock melee
previews, and builds the true UE5 V9 open-hand bare-arm mesh with textured skin PBR shader."""
from pathlib import Path
import math
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
WORK = BASE / 'Work' / HERE.name

BODY_BLEND = WORK / 'Model/SVCH_Body_Master.blend'
V9_NPZ_PATH = BASE / 'Work/DE50XReview_R51_20261217/V9.npz'
SKIN_DIR = BASE / 'SourceAssets/BareSkinV9M4_20261017/Work'
MOD_STOCK_FBX = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LegendaryStockV5Upgrade_20261222\SM_TacticalStock_SVCH.fbx')

PART_NAMES = [
    'WPN_root',
    'SVCH_Bolt',
    'SVCH_Trigger',
    'SVCH_MagA',
    'SVCH_MagB',
    'SVCH_ExtMagA',
    'SVCH_ExtMagB',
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

    world = bpy.data.worlds.new('SVCH_StudioWorld')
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
        ld.energy = energy; ld.size = size; ld.color = color
        lo = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()


def _make_v9_skin_material():
    m = bpy.data.materials.new('M_V9_BareSkin')
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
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
    tint.location = (-120, 260); tint.inputs['Factor'].default_value = 1.0
    tint.inputs[7].default_value = (1.0, 0.93, 0.89, 1.0)
    nt.links.new(hsv.outputs[0], tint.inputs[6])
    nt.links.new(tint.outputs[2], bs.inputs['Base Color'])

    t_ms = nt.nodes.new('ShaderNodeTexImage'); t_ms.location = (-680, -20)
    t_ms.image = bpy.data.images.load(str(SKIN_DIR / 'T_M4SkinV9_Masks.png'), check_existing=False)
    t_ms.image.colorspace_settings.name = 'Non-Color'
    sep = nt.nodes.new('ShaderNodeSeparateColor'); sep.location = (-360, -20)
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.location = (-120, -20)
    mr.inputs['From Min'].default_value = 0.0; mr.inputs['From Max'].default_value = 1.0
    mr.inputs['To Min'].default_value = 0.46; mr.inputs['To Max'].default_value = 0.74
    nt.links.new(t_ms.outputs[0], sep.inputs[0]); nt.links.new(sep.outputs[1], mr.inputs[0])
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
    nt.links.new(t_nm.outputs[0], nm.inputs['Color']); nt.links.new(nm.outputs[0], bs.inputs['Normal'])
    return m


def _build_v9_hands_mesh():
    me_npz = np.load(V9_NPZ_PATH)
    co = me_npz['co'].astype('f'); vi = me_npz['vi'].astype('i')
    tri = me_npz['tri'].astype('i'); uv = me_npz['uv'].astype('f')
    mesh = bpy.data.meshes.new('V9_BareArms_Mesh')
    mesh.from_pydata(co.tolist(), [], vi[tri].tolist())
    mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))
    uv_layer = mesh.uv_layers.new(name='UVMap')
    uv_layer.data.foreach_set('uv', uv[tri.ravel()].ravel())
    mesh.update()
    mesh.materials.append(_make_v9_skin_material())
    obj = bpy.data.objects.new('V9_BareArms', mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _vis_group(bname):
    return {'SVCH_MagA': 0, 'SVCH_MagB': 1, 'SVCH_ExtMagA': 2, 'SVCH_ExtMagB': 3}.get(bname, -1)


def build_svch_scene(res_x=1152, res_y=648, samples=16, model_scale=1.0):
    bpy.ops.wm.open_mainfile(filepath=str(BODY_BLEND), load_ui=False)
    sc = bpy.context.scene
    sc.unit_settings.scale_length = 0.01
    sc.unit_settings.length_unit = 'CENTIMETERS'

    _configure_world_and_lights(sc)
    sc.render.resolution_x = res_x; sc.render.resolution_y = res_y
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

    # Separate KVInhibitor_stock polygons from WPN_root so modular-stock melee previews can toggle cleanly!
    fac_stock_obj = None
    mod_stock_obj = None
    wpn_obj = part_objs.get(0)
    if wpn_obj is not None:
        fac_si = next((i for i, m in enumerate(wpn_obj.data.materials) if m and 'stock' in m.name.lower()), None)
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
                fac_stock_obj.name = 'SVCH_FactoryStock_Part'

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
            mod_stock_obj.name = 'SVCH_ModStock_LegendaryTac'
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            # SM_TacticalStock_SVCH is authored in UE WPN_root cm (which has 5 deg roll & 180Z vs dead-level cm!)
            # Convert UE WPN_root cm -> dead-level Blender cm via exact M_wpn_loc rotation!
            R_ue_to_dead = np.array([
                [-0.9961947,  0.0, -0.0871558],
                [ 0.0,        1.0,  0.0      ],
                [-0.0871558,  0.0,  0.9961947],
            ], dtype='d')
            co = np.array([tuple(v.co) for v in mod_stock_obj.data.vertices], dtype='d')
            s_unit = 100.0 if np.abs(co).max() < 2.0 else 1.0
            co_cm = co * s_unit
            co_ue = np.stack([co_cm[:, 0], -co_cm[:, 1], co_cm[:, 2]], axis=-1) if co_cm[:, 1].mean() > 0.0 else co_cm
            co_dead = (co_ue @ R_ue_to_dead.T) * model_scale
            for i, v in enumerate(mod_stock_obj.data.vertices):
                v.co = tuple(co_dead[i])
            mod_stock_obj.data.flip_normals()
            mod_stock_obj.data.update()
            mm = bpy.data.materials.new('M_SVCH_ModStock_Preview')
            mm.use_nodes = True
            nt = mm.node_tree; nt.nodes.clear()
            out_n = nt.nodes.new('ShaderNodeOutputMaterial')
            bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
            bs.inputs['Base Color'].default_value = (0.026, 0.029, 0.034, 1.0)
            bs.inputs['Metallic'].default_value = 0.22
            bs.inputs['Roughness'].default_value = 0.48
            nt.links.new(bs.outputs[0], out_n.inputs['Surface'])
            mod_stock_obj.data.materials.clear()
            mod_stock_obj.data.materials.append(mm)
            mod_stock_obj.hide_render = True; mod_stock_obj.hide_viewport = True

    hands_obj = _build_v9_hands_mesh()

    cam_d = bpy.data.cameras.new('Cam_1P')
    cam_d.sensor_width = 36.0; cam_d.sensor_fit = 'HORIZONTAL'
    cam_d.clip_start = 1.2; cam_d.clip_end = 400.0
    cam = bpy.data.objects.new('Cam_1P', cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam

    return dict(
        scene=sc, cam=cam, hands=hands_obj, parts=part_objs,
        vis_groups=vis_groups, fac_stock=fac_stock_obj, mod_stock=mod_stock_obj,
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
    cam.matrix_world = Matrix((custom_cam if custom_cam is not None else actors[CAM_IDX]).tolist())
    set_fov_4x3(cam.data, fov)
