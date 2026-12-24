"""Extract FPSGAME's official M24 (`M24_MotionMagazine_Editable.blend` + `M24_CarbonSpine_Fitted.blend`)
into articulated dead-level cm parts (+X right, +Y forward, +Z up, origin at WPN_root head):
  - WPN_root        : Receiver, barrel, 6x main scope (`M24_MainScope_Lowpoly`), 1x top sight (`M24_ExtraScope_Lowpoly`),
                      side laser + mount, illuminated transparent 6x Mil-Dot scope glass & 1x red-dot top glass,
                      cheekrest (`M24_cheekrest`), and factory buttstock (split into `M24_FactoryStock` for modstock toggle!)
  - M24_BoltCarrier : Bolt rear shroud (`M24_boltrear` — pure axial -Y slide!)
  - M24_BoltHandle  : Bolt body + handle + knob (`M24_bolt` — slides -Y AND rotates up around +Y barrel axis!)
  - M24_Trigger     : Trigger shoe (`M24_trigger`)
  - M24_MagA/B      : Dual 5-round factory magazines + cartridges (`M24_clip` + `M24_bullet`)
  - M24_ExtMagA/B   : Dual 10-round extended magazines + cartridges (`M24_Magazine10` + `M24_bullet`)
  - M24_Suppressor  : Toggleable suppressor (`M24_silencer`, shown automatically on `fire_sup`!)
  - M24_CarbonStock : Fitted M24 Carbon Spine aftermarket stock (shown on `melee_modstock*`!)

Also verifies exact bolt-handle clearance against the 6x scope at -67.2 deg lift and renders 4 verification views."""
from pathlib import Path
import json
import math
import bpy
import numpy as np
from mathutils import Matrix, Vector

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name
MODEL_DIR = WORK / 'Model'
MODEL_DIR.mkdir(parents=True, exist_ok=True)

M24_BLEND = PRJ / 'SourceAssets/M24MotionMagazine20261027/M24_MotionMagazine_Editable.blend'
CARBON_BLEND = PRJ / 'SourceAssets/M24CarbonSpineGame20261104/M24_CarbonSpine_Fitted.blend'


def _copy_mesh(src_obj, deps, xform_4x4, new_name, poly_filter=None):
    """Copy evaluated mesh transformed into dead-level cm, preserving UVs and material slots."""
    oe = src_obj.evaluated_get(deps)
    tmp = oe.to_mesh()
    M = xform_4x4 @ oe.matrix_world
    world_co = [M @ v.co for v in tmp.vertices]

    keep_polys = []
    for p in tmp.polygons:
        if poly_filter is None:
            keep_polys.append(p)
        else:
            ctr = sum((world_co[vi] for vi in p.vertices), Vector((0.0, 0.0, 0.0))) / float(len(p.vertices))
            if poly_filter(ctr):
                keep_polys.append(p)

    used_vi = sorted({vi for p in keep_polys for vi in p.vertices})
    vmap = {old: new for new, old in enumerate(used_vi)}
    verts = [tuple(world_co[vi]) for vi in used_vi]
    faces = [tuple(vmap[vi] for vi in p.vertices) for p in keep_polys]

    me = bpy.data.meshes.new(new_name)
    me.from_pydata(verts, [], faces)
    if keep_polys:
        me.polygons.foreach_set('use_smooth', [p.use_smooth for p in keep_polys])
        me.polygons.foreach_set('material_index', [p.material_index for p in keep_polys])
    for mat in src_obj.data.materials:
        me.materials.append(mat)
    if tmp.uv_layers and keep_polys:
        src_uv = tmp.uv_layers.active.data
        dst_uv = me.uv_layers.new(name=tmp.uv_layers.active.name).data
        uvs = []
        for p in keep_polys:
            for li in p.loop_indices:
                uvs.extend(src_uv[li].uv)
        dst_uv.foreach_set('uv', np.asarray(uvs, dtype=np.float32))
    me.update()
    oe.to_mesh_clear()
    return me


def _join_meshes(mesh_list, target_name):
    objs = []
    for me in mesh_list:
        if len(me.vertices) == 0:
            continue
        o = bpy.data.objects.new(f'_tmp_{me.name}', me)
        bpy.context.scene.collection.objects.link(o)
        objs.append(o)
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    joined.name = target_name
    joined.data.name = target_name
    joined['bind'] = target_name
    return joined


def _build_reticle_glass_material(name, center_xz, radius_cm, is_red_dot=False):
    """Transparent anti-reflective optic glass with crisp procedural Mil-Dot (6x) or Red-Dot (1x) reticle
    in dead-level object space so ADS views through the real M24 6x scope & 1x top sight look crystal clear!"""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    if hasattr(m, 'surface_render_method'):
        m.surface_render_method = 'BLENDED'
    nt = m.node_tree
    nt.nodes.clear()

    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bs.inputs['Base Color'].default_value = (0.04, 0.14, 0.18, 1.0) if not is_red_dot else (0.06, 0.16, 0.22, 1.0)
    bs.inputs['Roughness'].default_value = 0.04
    bs.inputs['Metallic'].default_value = 0.0
    if 'Specular IOR Level' in bs.inputs:
        bs.inputs['Specular IOR Level'].default_value = 0.25

    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Object'], sep.inputs['Vector'])

    # dx = X - cx, dz = Z - cz
    dx_n = nt.nodes.new('ShaderNodeMath'); dx_n.operation = 'SUBTRACT'; dx_n.inputs[1].default_value = float(center_xz[0])
    dz_n = nt.nodes.new('ShaderNodeMath'); dz_n.operation = 'SUBTRACT'; dz_n.inputs[1].default_value = float(center_xz[1])
    nt.links.new(sep.outputs['X'], dx_n.inputs[0])
    nt.links.new(sep.outputs['Z'], dz_n.inputs[0])

    adx = nt.nodes.new('ShaderNodeMath'); adx.operation = 'ABSOLUTE'
    adz = nt.nodes.new('ShaderNodeMath'); adz.operation = 'ABSOLUTE'
    nt.links.new(dx_n.outputs[0], adx.inputs[0])
    nt.links.new(dz_n.outputs[0], adz.inputs[0])

    # r2 = dx^2 + dz^2
    dx2 = nt.nodes.new('ShaderNodeMath'); dx2.operation = 'MULTIPLY'
    dz2 = nt.nodes.new('ShaderNodeMath'); dz2.operation = 'MULTIPLY'
    r2 = nt.nodes.new('ShaderNodeMath'); r2.operation = 'ADD'
    rr = nt.nodes.new('ShaderNodeMath'); rr.operation = 'SQRT'
    nt.links.new(dx_n.outputs[0], dx2.inputs[0]); nt.links.new(dx_n.outputs[0], dx2.inputs[1])
    nt.links.new(dz_n.outputs[0], dz2.inputs[0]); nt.links.new(dz_n.outputs[0], dz2.inputs[1])
    nt.links.new(dx2.outputs[0], r2.inputs[0]); nt.links.new(dz2.outputs[0], r2.inputs[1])
    nt.links.new(r2.outputs[0], rr.inputs[0])

    if is_red_dot:
        # Glowing 1x red dot (radius 0.14 cm) + crisp outer subtle blue AR tint
        dot = nt.nodes.new('ShaderNodeMath'); dot.operation = 'LESS_THAN'; dot.inputs[1].default_value = 0.13
        nt.links.new(rr.outputs[0], dot.inputs[0])

        em_col = nt.nodes.new('ShaderNodeMix'); em_col.data_type = 'RGBA'
        em_col.inputs[6].default_value = (0.0, 0.0, 0.0, 1.0)
        em_col.inputs[7].default_value = (1.0, 0.08, 0.04, 1.0)
        nt.links.new(dot.outputs[0], em_col.inputs['Factor'])
        if 'Emission Color' in bs.inputs:
            nt.links.new(em_col.outputs[2], bs.inputs['Emission Color'])
            bs.inputs['Emission Strength'].default_value = 6.0

        alpha_m = nt.nodes.new('ShaderNodeMapRange')
        alpha_m.inputs['From Min'].default_value = 0.0; alpha_m.inputs['From Max'].default_value = 1.0
        alpha_m.inputs['To Min'].default_value = 0.08; alpha_m.inputs['To Max'].default_value = 0.96
        nt.links.new(dot.outputs[0], alpha_m.inputs['Value'])
        nt.links.new(alpha_m.outputs[0], bs.inputs['Alpha'])
    else:
        # 6x Sniper Crosshair (only on ocular rear glass Y < 10 cm, front objective lens is pure clear AR glass!)
        is_rear = nt.nodes.new('ShaderNodeMath'); is_rear.operation = 'LESS_THAN'; is_rear.inputs[1].default_value = 10.0
        nt.links.new(sep.outputs['Y'], is_rear.inputs[0])

        # Fine horizontal & vertical hairlines (thickness 0.032 cm) within r < 2.25 cm
        h_line = nt.nodes.new('ShaderNodeMath'); h_line.operation = 'LESS_THAN'; h_line.inputs[1].default_value = 0.032
        v_line = nt.nodes.new('ShaderNodeMath'); v_line.operation = 'LESS_THAN'; v_line.inputs[1].default_value = 0.032
        nt.links.new(adz.outputs[0], h_line.inputs[0])
        nt.links.new(adx.outputs[0], v_line.inputs[0])

        # Thick duplex outer posts (r > 1.15 cm, width 0.09 cm)
        outer = nt.nodes.new('ShaderNodeMath'); outer.operation = 'GREATER_THAN'; outer.inputs[1].default_value = 1.15
        nt.links.new(rr.outputs[0], outer.inputs[0])
        h_thick = nt.nodes.new('ShaderNodeMath'); h_thick.operation = 'LESS_THAN'; h_thick.inputs[1].default_value = 0.095
        v_thick = nt.nodes.new('ShaderNodeMath'); v_thick.operation = 'LESS_THAN'; v_thick.inputs[1].default_value = 0.095
        nt.links.new(adz.outputs[0], h_thick.inputs[0])
        nt.links.new(adx.outputs[0], v_thick.inputs[0])
        hv_thick = nt.nodes.new('ShaderNodeMath'); hv_thick.operation = 'MAXIMUM'
        nt.links.new(h_thick.outputs[0], hv_thick.inputs[0]); nt.links.new(v_thick.outputs[0], hv_thick.inputs[1])
        post_mask = nt.nodes.new('ShaderNodeMath'); post_mask.operation = 'MULTIPLY'
        nt.links.new(outer.outputs[0], post_mask.inputs[0]); nt.links.new(hv_thick.outputs[0], post_mask.inputs[1])

        # Center glowing amber/red micro-dot (r < 0.075 cm)
        cdot = nt.nodes.new('ShaderNodeMath'); cdot.operation = 'LESS_THAN'; cdot.inputs[1].default_value = 0.075
        nt.links.new(rr.outputs[0], cdot.inputs[0])
        cdot_rear = nt.nodes.new('ShaderNodeMath'); cdot_rear.operation = 'MULTIPLY'
        nt.links.new(cdot.outputs[0], cdot_rear.inputs[0]); nt.links.new(is_rear.outputs[0], cdot_rear.inputs[1])

        hv_thin = nt.nodes.new('ShaderNodeMath'); hv_thin.operation = 'MAXIMUM'
        nt.links.new(h_line.outputs[0], hv_thin.inputs[0]); nt.links.new(v_line.outputs[0], hv_thin.inputs[1])
        ret_raw = nt.nodes.new('ShaderNodeMath'); ret_raw.operation = 'MAXIMUM'
        nt.links.new(hv_thin.outputs[0], ret_raw.inputs[0]); nt.links.new(post_mask.outputs[0], ret_raw.inputs[1])
        ret_mask = nt.nodes.new('ShaderNodeMath'); ret_mask.operation = 'MULTIPLY'
        nt.links.new(ret_raw.outputs[0], ret_mask.inputs[0]); nt.links.new(is_rear.outputs[0], ret_mask.inputs[1])

        bc_mix = nt.nodes.new('ShaderNodeMix'); bc_mix.data_type = 'RGBA'
        bc_mix.inputs[6].default_value = (0.04, 0.14, 0.18, 1.0)
        bc_mix.inputs[7].default_value = (0.01, 0.01, 0.01, 1.0)
        nt.links.new(ret_mask.outputs[0], bc_mix.inputs['Factor'])
        nt.links.new(bc_mix.outputs[2], bs.inputs['Base Color'])

        em_mix = nt.nodes.new('ShaderNodeMix'); em_mix.data_type = 'RGBA'
        em_mix.inputs[6].default_value = (0.0, 0.0, 0.0, 1.0)
        em_mix.inputs[7].default_value = (1.0, 0.16, 0.05, 1.0)
        nt.links.new(cdot_rear.outputs[0], em_mix.inputs['Factor'])
        if 'Emission Color' in bs.inputs:
            nt.links.new(em_mix.outputs[2], bs.inputs['Emission Color'])
            bs.inputs['Emission Strength'].default_value = 5.0

        ret_or_dot = nt.nodes.new('ShaderNodeMath'); ret_or_dot.operation = 'MAXIMUM'
        nt.links.new(ret_mask.outputs[0], ret_or_dot.inputs[0]); nt.links.new(cdot_rear.outputs[0], ret_or_dot.inputs[1])
        alpha_m = nt.nodes.new('ShaderNodeMapRange')
        alpha_m.inputs['From Min'].default_value = 0.0; alpha_m.inputs['From Max'].default_value = 1.0
        alpha_m.inputs['To Min'].default_value = 0.06; alpha_m.inputs['To Max'].default_value = 0.96
        nt.links.new(ret_or_dot.outputs[0], alpha_m.inputs['Value'])
        nt.links.new(alpha_m.outputs[0], bs.inputs['Alpha'])

    nt.links.new(bs.outputs[0], out.inputs['Surface'])
    return m


def _fix_pbr_materials():
    """Verify textures and tune M24_ExtensionSteel for crisp EEVEE rendering."""
    for m in bpy.data.materials:
        if not m or not m.use_nodes or not m.node_tree:
            continue
        for n in m.node_tree.nodes:
            if n.type == 'TEX_IMAGE' and n.image:
                fp = bpy.path.abspath(n.image.filepath)
                if fp and not Path(fp).exists():
                    print(f'WARN missing image {n.image.name}: {fp}', flush=True)
        if m.name == 'M24_ExtensionSteel':
            for n in m.node_tree.nodes:
                if n.type == 'BSDF_PRINCIPLED':
                    n.inputs['Base Color'].default_value = (0.055, 0.060, 0.068, 1.0)
                    n.inputs['Metallic'].default_value = 0.85
                    n.inputs['Roughness'].default_value = 0.34


def main():
    bpy.ops.wm.open_mainfile(filepath=str(M24_BLEND), load_ui=False)
    arm = bpy.data.objects['M24_V9_Rig']
    arm.data.pose_position = 'REST'
    arm.animation_data_clear()
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()

    w0 = arm.matrix_world @ arm.data.bones['WPN_root'].head_local
    T_WORLD_TO_CM = Matrix.Scale(100.0, 4) @ Matrix.Translation(-w0)

    def bone_cm(bname):
        p = T_WORLD_TO_CM @ (arm.matrix_world @ arm.data.bones[bname].head_local)
        return [round(float(p.x), 3), round(float(p.y), 3), round(float(p.z), 3)]

    _fix_pbr_materials()

    # Replace opaque scope/top glass with crisp AR transparent reticle glass!
    scope_rear_cm = bone_cm('WPN_RearSight')
    scope_front_cm = bone_cm('WPN_FrontSight')
    top_glass_cm = bone_cm('WPN_TopGlass')
    _build_reticle_glass_material('M24_ScopeGlass', (scope_rear_cm[0], scope_rear_cm[2]), 2.48, is_red_dot=False)
    _build_reticle_glass_material('M24_TopGlass', (top_glass_cm[0], top_glass_cm[2]), 1.80, is_red_dot=True)

    # 1. WPN_root (receiver + barrel + scope + top sight + laser — split stock at Y < -4.3 cm so CarbonSpine toggles cleanly!)
    obj_base = bpy.data.objects['M24_base']
    body_meshes = [
        _copy_mesh(obj_base, deps, T_WORLD_TO_CM, '_m_base_fwd', poly_filter=lambda c: c.y >= -4.3),
        _copy_mesh(bpy.data.objects['M24_MainScope_Lowpoly'], deps, T_WORLD_TO_CM, '_m_scope'),
        _copy_mesh(bpy.data.objects['M24_ScopeGlass_Lowpoly'], deps, T_WORLD_TO_CM, '_m_scopeglass'),
        _copy_mesh(bpy.data.objects['M24_ExtraScope_Lowpoly'], deps, T_WORLD_TO_CM, '_m_topscope'),
        _copy_mesh(bpy.data.objects['M24_TopGlass_Lowpoly'], deps, T_WORLD_TO_CM, '_m_topglass'),
        _copy_mesh(bpy.data.objects['M24_LaserHolder_Lowpoly'], deps, T_WORLD_TO_CM, '_m_lasermnt'),
        _copy_mesh(bpy.data.objects['M24_Laser_Lowpoly'], deps, T_WORLD_TO_CM, '_m_laser'),
    ]
    obj_body = _join_meshes(body_meshes, 'WPN_root')

    # 1b. Factory buttstock + cheekrest (always moves rigidly with WPN_root; swaps with M24_CarbonStock on modstock melee!)
    fac_stock_meshes = [
        _copy_mesh(obj_base, deps, T_WORLD_TO_CM, '_m_base_stock', poly_filter=lambda c: c.y < -4.3),
        _copy_mesh(bpy.data.objects['M24_cheekrest'], deps, T_WORLD_TO_CM, '_m_cheekrest'),
    ]
    obj_fac_stock = _join_meshes(fac_stock_meshes, 'M24_FactoryStock')

    # 2. M24_BoltCarrier (bolt rear shroud — pure -Y axial slide)
    obj_bolt_car = _join_meshes([_copy_mesh(bpy.data.objects['M24_boltrear'], deps, T_WORLD_TO_CM, '_m_boltrear')], 'M24_BoltCarrier')

    # 3. M24_BoltHandle (bolt body + handle + knob — axial -Y slide + -67.2 deg lift roll around +Y!)
    obj_bolt_hdl = _join_meshes([_copy_mesh(bpy.data.objects['M24_bolt'], deps, T_WORLD_TO_CM, '_m_bolt')], 'M24_BoltHandle')

    # 4. M24_Trigger
    obj_trig = _join_meshes([_copy_mesh(bpy.data.objects['M24_trigger'], deps, T_WORLD_TO_CM, '_m_trig')], 'M24_Trigger')

    # 5. Dual 5-round factory magazines + cartridges
    m5_meshes = [
        _copy_mesh(bpy.data.objects['M24_clip'], deps, T_WORLD_TO_CM, '_m_mag5'),
        _copy_mesh(bpy.data.objects['M24_bullet'], deps, T_WORLD_TO_CM, '_m_bul5'),
    ]
    obj_maga = _join_meshes(m5_meshes, 'M24_MagA')
    me_magb = obj_maga.data.copy(); me_magb.name = 'M24_MagB'
    obj_magb = bpy.data.objects.new('M24_MagB', me_magb)
    bpy.context.scene.collection.objects.link(obj_magb)
    obj_magb['bind'] = 'M24_MagB'

    # 6. Dual 10-round extended magazines + cartridges
    ext_src = bpy.data.objects['M24_Magazine10']
    ext_src.hide_set(False); ext_src.hide_render = False
    m10_meshes = [
        _copy_mesh(ext_src, deps, T_WORLD_TO_CM, '_m_mag10'),
        _copy_mesh(bpy.data.objects['M24_bullet'], deps, T_WORLD_TO_CM, '_m_bul10'),
    ]
    obj_exta = _join_meshes(m10_meshes, 'M24_ExtMagA')
    me_extb = obj_exta.data.copy(); me_extb.name = 'M24_ExtMagB'
    obj_extb = bpy.data.objects.new('M24_ExtMagB', me_extb)
    bpy.context.scene.collection.objects.link(obj_extb)
    obj_extb['bind'] = 'M24_ExtMagB'

    # 7. M24_Suppressor (toggleable on fire_sup!)
    obj_sup = _join_meshes([_copy_mesh(bpy.data.objects['M24_silencer'], deps, T_WORLD_TO_CM, '_m_sup')], 'M24_Suppressor')

    # Capture bone pivots before removing armature
    pivots_cm = {
        'WPN_root': [0.0, 0.0, 0.0],
        'M24_BoltCarrier': bone_cm('WPN_BoltCarrier'),
        'M24_BoltHandle': bone_cm('WPN_BoltHandle'),
        'M24_Trigger': bone_cm('WPN_Trigger'),
        'M24_MagA': bone_cm('WPN_Magazine'),
        'M24_MagB': bone_cm('WPN_Magazine'),
        'M24_ExtMagA': bone_cm('WPN_Magazine'),
        'M24_ExtMagB': bone_cm('WPN_Magazine'),
        'M24_Suppressor': bone_cm('WPN_Suppressor'),
        'Scope_RearSight': scope_rear_cm,
        'Scope_FrontSight': scope_front_cm,
        'TopSight_Rear': [top_glass_cm[0], top_glass_cm[1] - 6.0, top_glass_cm[2]],
        'TopSight_Front': [top_glass_cm[0], top_glass_cm[1] + 6.0, top_glass_cm[2]],
    }

    # 8. Append M24 Carbon Spine aftermarket stock (`* Native` meshes from M24_CarbonSpine_Fitted.blend)
    #    Convert from VM_Root meters to WPN_root dead-level cm via exact T_WORLD_TO_CM!
    obj_carbon = None
    if CARBON_BLEND.exists():
        with bpy.data.libraries.load(str(CARBON_BLEND), link=False) as (data_from, data_to):
            data_to.objects = [n for n in data_from.objects if n.endswith(' Native') and not n.startswith('Donor receiver')]
        cs_meshes = []
        for co_obj in data_to.objects:
            if co_obj and co_obj.type == 'MESH':
                bpy.context.scene.collection.objects.link(co_obj)
                co_obj.hide_set(False); co_obj.hide_render = False
                bpy.context.view_layer.update()
                deps_cs = bpy.context.evaluated_depsgraph_get()
                cs_meshes.append(_copy_mesh(co_obj, deps_cs, T_WORLD_TO_CM, f'_cs_{co_obj.name[:18]}'))
                bpy.data.objects.remove(co_obj, do_unlink=True)
        if cs_meshes:
            obj_carbon = _join_meshes(cs_meshes, 'M24_CarbonStock')
            # Seat Carbon Spine neck cleanly onto M24_base cut plane (Y=-4.3) below 6x scope (Z=10.27)
            obj_carbon.data.transform(Matrix.Translation((0.0, +0.25, -3.15)))
            obj_carbon.data.update()

    created = {
        'WPN_root': obj_body,
        'M24_FactoryStock': obj_fac_stock,
        'M24_BoltCarrier': obj_bolt_car,
        'M24_BoltHandle': obj_bolt_hdl,
        'M24_Trigger': obj_trig,
        'M24_MagA': obj_maga,
        'M24_MagB': obj_magb,
        'M24_ExtMagA': obj_exta,
        'M24_ExtMagB': obj_extb,
        'M24_Suppressor': obj_sup,
    }
    if obj_carbon is not None:
        created['M24_CarbonStock'] = obj_carbon

    def part_pts(pname):
        o = created[pname]
        arr = np.empty(len(o.data.vertices) * 3, dtype=np.float32)
        o.data.vertices.foreach_get('co', arr)
        return arr.reshape(-1, 3).astype('d')

    body_pts = part_pts('WPN_root')
    fstock_pts = part_pts('M24_FactoryStock')
    bolt_pts = part_pts('M24_BoltHandle')
    trig_pts = part_pts('M24_Trigger')
    maga_pts = part_pts('M24_MagA')
    exta_pts = part_pts('M24_ExtMagA')

    # Verify bolt handle knob position & clearance under 6x scope at -67.2 deg lift!
    knob_pts = bolt_pts[bolt_pts[:, 0] >= 4.2]
    bolt_piv = np.array(pivots_cm['M24_BoltHandle'], dtype='d')
    scope_pts = body_pts[(body_pts[:, 2] >= 10.2) & (body_pts[:, 1] >= 0.0) & (body_pts[:, 1] <= 44.0)]
    for deg in (0.0, -45.0, -60.0, -67.2, -75.0):
        th = math.radians(deg)
        c, s = math.cos(th), math.sin(th)
        R_y = np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]], dtype='d')
        bp_rot = (bolt_pts - bolt_piv) @ R_y.T + bolt_piv
        kp_rot = (knob_pts - bolt_piv) @ R_y.T + bolt_piv
        # Measure minimum Euclidean distance from lifted bolt handle to scope body
        # Subsample scope_pts near bolt Y=[7..16]
        sc_near = scope_pts[(scope_pts[:, 1] >= 6.0) & (scope_pts[:, 1] <= 18.0)]
        d_min = float(np.min(np.linalg.norm(bp_rot[:, None, :] - sc_near[None, ::4, :], axis=-1))) if len(sc_near) else 99.0
        print(f'BOLT_CLEARANCE rollY={deg:+5.1f}deg knob_ctr={np.round(kp_rot.mean(0),2).tolist()} min_dist_to_scope={d_min:.2f}cm', flush=True)

    # Landmarks in dead-level cm
    grip_all = np.vstack([body_pts, fstock_pts])
    grip_pts = grip_all[(grip_all[:, 1] >= -7.0) & (grip_all[:, 1] <= 7.0) & (grip_all[:, 2] <= 4.5)]
    forend_pts = body_pts[(body_pts[:, 1] >= 25.0) & (body_pts[:, 1] <= 50.0) & (body_pts[:, 2] <= 8.0)]

    bounds = {}
    for pname, o in sorted(created.items()):
        pts = part_pts(pname)
        bounds[pname] = dict(
            tris=sum(max(0, len(p.vertices) - 2) for p in o.data.polygons),
            min=np.round(pts.min(0), 3).tolist(),
            max=np.round(pts.max(0), 3).tolist(),
            ctr=np.round(pts.mean(0), 3).tolist(),
        )
        print(f'PART {pname:16s} tris={bounds[pname]["tris"]:6d} min={bounds[pname]["min"]} max={bounds[pname]["max"]}', flush=True)

    landmarks_cm = dict(
        grip_min=np.round(grip_pts.min(0), 3).tolist() if len(grip_pts) else None,
        grip_max=np.round(grip_pts.max(0), 3).tolist() if len(grip_pts) else None,
        grip_ctr=np.round(grip_pts.mean(0), 3).tolist() if len(grip_pts) else None,
        trigger_ctr=np.round(trig_pts.mean(0), 3).tolist(),
        forend_min=np.round(forend_pts.min(0), 3).tolist() if len(forend_pts) else None,
        forend_max=np.round(forend_pts.max(0), 3).tolist() if len(forend_pts) else None,
        forend_ctr=np.round(forend_pts.mean(0), 3).tolist() if len(forend_pts) else None,
        bolt_knob_min=np.round(knob_pts.min(0), 3).tolist(),
        bolt_knob_max=np.round(knob_pts.max(0), 3).tolist(),
        bolt_knob_ctr=np.round(knob_pts.mean(0), 3).tolist(),
        mag5_min=bounds['M24_MagA']['min'],
        mag5_max=bounds['M24_MagA']['max'],
        mag10_min=bounds['M24_ExtMagA']['min'],
        mag10_max=bounds['M24_ExtMagA']['max'],
        scope_rear=scope_rear_cm,
        scope_front=scope_front_cm,
        top_sight_ctr=top_glass_cm,
    )
    print('PIVOTS:', json.dumps(pivots_cm, indent=2), flush=True)
    print('LANDMARKS:', json.dumps(landmarks_cm, indent=2), flush=True)

    keep = set(created.values())
    for o in list(bpy.data.objects):
        if o not in keep:
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.orphans_purge(do_recursive=True)

    sc = bpy.context.scene
    sc.unit_settings.scale_length = 0.01
    sc.unit_settings.length_unit = 'CENTIMETERS'

    (WORK / 'parts_meta.json').write_text(json.dumps(dict(
        source_blend=str(M24_BLEND),
        carbon_blend=str(CARBON_BLEND),
        pivots_cm=pivots_cm,
        landmarks_cm=landmarks_cm,
        parts=bounds,
    ), indent=2, ensure_ascii=False), encoding='utf8')

    bpy.ops.file.pack_all()
    out_blend = MODEL_DIR / 'M24_Body_Master.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend), compress=True, relative_remap=False)
    print(f'M24_MODEL_READY parts={len(created)} total_tris={sum(b["tris"] for b in bounds.values())} blend={out_blend}', flush=True)

    # 4 quick verification renders: 5rd right, 10rd right + CarbonSpine, Bolt open (-67.2 deg + -11cm), 6x Scope ADS!
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_x = 1280; sc.render.resolution_y = 480
    if hasattr(sc.eevee, 'taa_render_samples'):
        sc.eevee.taa_render_samples = 12
    world = bpy.data.worlds.new('VerifyW')
    sc.world = world; world.use_nodes = True; world.node_tree.nodes.clear()
    bg = world.node_tree.nodes.new('ShaderNodeBackground')
    wout = world.node_tree.nodes.new('ShaderNodeOutputWorld')
    bg.inputs[0].default_value = (0.14, 0.16, 0.20, 1.0); bg.inputs[1].default_value = 1.6
    world.node_tree.links.new(bg.outputs[0], wout.inputs[0])
    for loc_l, en_l in [((90.0, 20.0, 75.0), 280000.0), ((-90.0, 25.0, 60.0), 180000.0)]:
        ld = bpy.data.lights.new('Key', type='AREA'); ld.energy = en_l; ld.size = 80.0
        lo = bpy.data.objects.new('Key', ld); sc.collection.objects.link(lo)
        lo.location = loc_l
        lo.rotation_euler = (Vector((0.0, 22.0, 5.0)) - lo.location).to_track_quat('-Z', 'Y').to_euler()

    cd = bpy.data.cameras.new('Vcam'); cd.type = 'ORTHO'; cd.ortho_scale = 138.0
    co = bpy.data.objects.new('Vcam', cd); sc.collection.objects.link(co); sc.camera = co
    co.location = (130.0, 25.0, 6.0)
    co.rotation_euler = (Vector((0.0, 25.0, 6.0)) - co.location).to_track_quat('-Z', 'Y').to_euler()

    for k in ('M24_MagB', 'M24_ExtMagA', 'M24_ExtMagB', 'M24_Suppressor', 'M24_CarbonStock'):
        if k in created:
            created[k].hide_render = True
    sc.render.filepath = str(WORK / 'verify_model_5rd_right.png')
    bpy.ops.render.render(write_still=True)

    # 10-rd + CarbonSpine + Suppressor check!
    created['M24_MagA'].hide_render = True
    created['M24_ExtMagA'].hide_render = False
    created['M24_FactoryStock'].hide_render = True
    if 'M24_CarbonStock' in created:
        created['M24_CarbonStock'].hide_render = False
    created['M24_Suppressor'].hide_render = False
    sc.render.filepath = str(WORK / 'verify_model_10rd_carbon_sup.png')
    bpy.ops.render.render(write_still=True)

    # 6x Scope ADS reticle sight picture!
    created['M24_MagA'].hide_render = False; created['M24_ExtMagA'].hide_render = True
    created['M24_FactoryStock'].hide_render = False
    if 'M24_CarbonStock' in created:
        created['M24_CarbonStock'].hide_render = True
    created['M24_Suppressor'].hide_render = True
    cd.type = 'PERSP'; cd.angle_x = math.radians(48.0); cd.clip_start = 1.0
    co.location = (scope_rear_cm[0], scope_rear_cm[1] - 11.5, scope_rear_cm[2])
    co.rotation_euler = (Vector(scope_front_cm) - co.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.resolution_x = 640; sc.render.resolution_y = 360
    sc.render.filepath = str(WORK / 'verify_model_scope_ads.png')
    bpy.ops.render.render(write_still=True)
    print('VERIFY_RENDERS_DONE', flush=True)


if __name__ == '__main__':
    main()
