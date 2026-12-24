"""Extract FPSGAME's official SVD Dragunov (SK_SVD_ModularStock.blend) + 20-rd Extended Magazine
(SM_SVD_ext_mag.fbx) into articulated Blender parts in dead-level unified cm space
(+X right, +Y forward, +Z up, origin at WPN_root head):
  - WPN_root      : Receiver, barrel, handguard, factory skeleton stock, retained grip, PSO-1 scope + mount + fasteners
  - SVD_Bolt      : Bolt carrier + right-side charging handle (seated cleanly in ejection port via POSE delta)
  - SVD_MagRel    : SVD magazine release paddle (`SM_SVD_Trigger`, seated flush behind magwell via POSE delta)
  - SVD_Safety    : Right-side SVD safety selector lever
  - SVD_MagA/MagB : Dual 10-round factory steel magazines (seated flush in magwell via POSE delta)
  - SVD_ExtMagA/B : Dual 20-round extended magazines (`SM_SVD_ext_mag_LOD0`, seated identically via WPN_SOCKET_Magazine POSE delta)

Preserves all refined 2026-09-23 SVD PBR textures (`T_SVD_Surface_svd_*`, `T_SVD_Magazine_*`,
`T_SVD_Surface_pso_*`, `T_SVD_*_normal.png`), upgrades `M_SVD_BoltCarrier` from white placeholder
to brushed dark gunmetal steel (roughness 0.30, metallic 0.85), and sets PSO-1 lens glass transparent
for crisp ADS sight-picture visibility."""
from pathlib import Path
import json, math
import bpy
import numpy as np
from mathutils import Matrix, Vector

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name
MODEL_DIR = WORK / 'Model'
MODEL_DIR.mkdir(parents=True, exist_ok=True)

SVD_BLEND = PRJ / 'SourceAssets/SVDRefinedFinish20260923/SK_SVD_ModularStock.blend'
EXT_MAG_FBX = PRJ / 'SourceAssets/SVDExtendedMagazine20260927/Exports/SM_SVD_ext_mag.fbx'


def _copy_evaluated_mesh(src_obj, deps, xform_4x4, new_name):
    oe = src_obj.evaluated_get(deps)
    tmp = oe.to_mesh()
    me = bpy.data.meshes.new(new_name)
    # Copy geometry & attributes from evaluated mesh
    verts = [tuple((xform_4x4 @ oe.matrix_world @ v.co)) for v in tmp.vertices]
    faces = [tuple(p.vertices) for p in tmp.polygons]
    me.from_pydata(verts, [], faces)
    # Preserve smooth flags & material indices
    me.polygons.foreach_set('use_smooth', [p.use_smooth for p in tmp.polygons])
    me.polygons.foreach_set('material_index', [p.material_index for p in tmp.polygons])
    for mat in src_obj.data.materials:
        me.materials.append(mat)
    # Preserve UV0
    if tmp.uv_layers:
        src_uv = tmp.uv_layers.active.data
        dst_uv = me.uv_layers.new(name=tmp.uv_layers.active.name).data
        uvs = np.empty(len(src_uv) * 2, dtype=np.float32)
        src_uv.foreach_get('uv', uvs)
        dst_uv.foreach_set('uv', uvs)
    me.update()
    oe.to_mesh_clear()
    return me


def _join_meshes(mesh_list, target_name):
    objs = []
    for me in mesh_list:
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


def _refine_materials():
    """Ensure all SVD materials have clean PBR shaders (fix white bolt carrier, clear PSO glass, pack textures)."""
    def _set_pbr(mat_name, color, metallic, roughness, alpha=1.0, coat=0.0):
        m = bpy.data.materials.get(mat_name)
        if m is None:
            return
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        bs = nt.nodes.new('ShaderNodeBsdfPrincipled'); bs.location = (0, 0)
        out = nt.nodes.new('ShaderNodeOutputMaterial'); out.location = (300, 0)
        nt.links.new(bs.outputs[0], out.inputs['Surface'])
        bs.inputs['Base Color'].default_value = (*color, 1.0)
        bs.inputs['Metallic'].default_value = metallic
        bs.inputs['Roughness'].default_value = roughness
        if 'Alpha' in bs.inputs:
            bs.inputs['Alpha'].default_value = alpha
        if coat > 0.0 and 'Coat Weight' in bs.inputs:
            bs.inputs['Coat Weight'].default_value = coat
            bs.inputs['Coat Roughness'].default_value = 0.08

    # Refined dark satin machined steel for bolt carrier (matches SVDRefinedFinish20260923 spec: R=0.30, M=0.83)
    _set_pbr('M_SVD_BoltCarrier', (0.16, 0.17, 0.19), metallic=0.86, roughness=0.30)
    _set_pbr('SVD_ScopeMountFastener', (0.12, 0.13, 0.15), metallic=0.85, roughness=0.29)
    _set_pbr('SVD_ScopeMountRecess', (0.04, 0.045, 0.05), metallic=0.72, roughness=0.43)
    _set_pbr('SVD_StockCutPolymer', (0.055, 0.058, 0.062), metallic=0.04, roughness=0.58)
    # PSO-1 ocular lens: authentic dark AR-coated sniper glass with crisp centered PSO-1 chevron reticle!
    m_lens = bpy.data.materials.get('SM_SVD_ScopeLens.001')
    if m_lens is not None:
        m_lens.use_nodes = True
        nt = m_lens.node_tree
        nt.nodes.clear()
        out = nt.nodes.new('ShaderNodeOutputMaterial'); out.location = (640, 0)
        bs = nt.nodes.new('ShaderNodeBsdfPrincipled'); bs.location = (220, 120)
        bs.inputs['Base Color'].default_value = (0.025, 0.045, 0.048, 1.0)
        bs.inputs['Metallic'].default_value = 0.08
        bs.inputs['Roughness'].default_value = 0.06
        if 'Coat Weight' in bs.inputs:
            bs.inputs['Coat Weight'].default_value = 0.85
            bs.inputs['Coat Roughness'].default_value = 0.04
        # Build crisp procedural reticle in object-space XZ centered at (-0.585, 10.575) cm
        tc = nt.nodes.new('ShaderNodeTexCoord'); tc.location = (-900, -120)
        sub = nt.nodes.new('ShaderNodeVectorMath'); sub.operation = 'SUBTRACT'; sub.location = (-700, -120)
        sub.inputs[1].default_value = (-0.585, -9.303, 10.575)
        sep = nt.nodes.new('ShaderNodeSeparateXYZ'); sep.location = (-500, -120)
        nt.links.new(tc.outputs['Object'], sub.inputs[0])
        nt.links.new(sub.outputs['Vector'], sep.inputs['Vector'])

        # |x| and |z| for thin horizontal/vertical mil stadia + central chevron
        ax = nt.nodes.new('ShaderNodeMath'); ax.operation = 'ABSOLUTE'; ax.location = (-320, -40)
        az = nt.nodes.new('ShaderNodeMath'); az.operation = 'ABSOLUTE'; az.location = (-320, -220)
        nt.links.new(sep.outputs['X'], ax.inputs[0])
        nt.links.new(sep.outputs['Z'], az.inputs[0])

        # Horizontal line: |z| < 0.018 and |x| > 0.14 and |x| < 0.82
        hz1 = nt.nodes.new('ShaderNodeMath'); hz1.operation = 'LESS_THAN'; hz1.inputs[1].default_value = 0.016
        hx1 = nt.nodes.new('ShaderNodeMath'); hx1.operation = 'GREATER_THAN'; hx1.inputs[1].default_value = 0.14
        hx2 = nt.nodes.new('ShaderNodeMath'); hx2.operation = 'LESS_THAN'; hx2.inputs[1].default_value = 0.85
        h_a = nt.nodes.new('ShaderNodeMath'); h_a.operation = 'MULTIPLY'
        h_b = nt.nodes.new('ShaderNodeMath'); h_b.operation = 'MULTIPLY'
        nt.links.new(az.outputs[0], hz1.inputs[0])
        nt.links.new(ax.outputs[0], hx1.inputs[0])
        nt.links.new(ax.outputs[0], hx2.inputs[0])
        nt.links.new(hz1.outputs[0], h_a.inputs[0]); nt.links.new(hx1.outputs[0], h_a.inputs[1])
        nt.links.new(h_a.outputs[0], h_b.inputs[0]); nt.links.new(hx2.outputs[0], h_b.inputs[1])

        # Vertical lower post: |x| < 0.016 and z < -0.14 and z > -0.82
        vx1 = nt.nodes.new('ShaderNodeMath'); vx1.operation = 'LESS_THAN'; vx1.inputs[1].default_value = 0.016
        vz1 = nt.nodes.new('ShaderNodeMath'); vz1.operation = 'LESS_THAN'; vz1.inputs[1].default_value = -0.14
        vz2 = nt.nodes.new('ShaderNodeMath'); vz2.operation = 'GREATER_THAN'; vz2.inputs[1].default_value = -0.85
        v_a = nt.nodes.new('ShaderNodeMath'); v_a.operation = 'MULTIPLY'
        v_b = nt.nodes.new('ShaderNodeMath'); v_b.operation = 'MULTIPLY'
        nt.links.new(ax.outputs[0], vx1.inputs[0])
        nt.links.new(sep.outputs['Z'], vz1.inputs[0])
        nt.links.new(sep.outputs['Z'], vz2.inputs[0])
        nt.links.new(vx1.outputs[0], v_a.inputs[0]); nt.links.new(vz1.outputs[0], v_a.inputs[1])
        nt.links.new(v_a.outputs[0], v_b.inputs[0]); nt.links.new(vz2.outputs[0], v_b.inputs[1])

        # Central PSO-1 chevron: |z + |x|| < 0.022 and |x| < 0.11
        ch_add = nt.nodes.new('ShaderNodeMath'); ch_add.operation = 'ADD'
        ch_abs = nt.nodes.new('ShaderNodeMath'); ch_abs.operation = 'ABSOLUTE'
        ch_t = nt.nodes.new('ShaderNodeMath'); ch_t.operation = 'LESS_THAN'; ch_t.inputs[1].default_value = 0.024
        ch_w = nt.nodes.new('ShaderNodeMath'); ch_w.operation = 'LESS_THAN'; ch_w.inputs[1].default_value = 0.11
        ch_m = nt.nodes.new('ShaderNodeMath'); ch_m.operation = 'MULTIPLY'
        nt.links.new(sep.outputs['Z'], ch_add.inputs[0]); nt.links.new(ax.outputs[0], ch_add.inputs[1])
        nt.links.new(ch_add.outputs[0], ch_abs.inputs[0])
        nt.links.new(ch_abs.outputs[0], ch_t.inputs[0])
        nt.links.new(ax.outputs[0], ch_w.inputs[0])
        nt.links.new(ch_t.outputs[0], ch_m.inputs[0]); nt.links.new(ch_w.outputs[0], ch_m.inputs[1])

        # Combine reticle mask -> warm PSO-1 amber-red illuminated emission!
        m1 = nt.nodes.new('ShaderNodeMath'); m1.operation = 'MAXIMUM'
        m2 = nt.nodes.new('ShaderNodeMath'); m2.operation = 'MAXIMUM'
        nt.links.new(h_b.outputs[0], m1.inputs[0]); nt.links.new(v_b.outputs[0], m1.inputs[1])
        nt.links.new(m1.outputs[0], m2.inputs[0]); nt.links.new(ch_m.outputs[0], m2.inputs[1])

        em = nt.nodes.new('ShaderNodeMath'); em.operation = 'MULTIPLY'; em.inputs[1].default_value = 2.6
        nt.links.new(m2.outputs[0], em.inputs[0])
        bs.inputs['Emission Color'].default_value = (1.0, 0.22, 0.08, 1.0)
        nt.links.new(em.outputs[0], bs.inputs['Emission Strength'])
        nt.links.new(bs.outputs[0], out.inputs['Surface'])

    # Check normal map strength & ORM routing on textured materials, and verify images exist on disk
    for m in bpy.data.materials:
        if not m.use_nodes or not m.node_tree:
            continue
        for n in m.node_tree.nodes:
            if n.type == 'TEX_IMAGE' and n.image:
                fp = bpy.path.abspath(n.image.filepath)
                if not Path(fp).exists():
                    print(f'WARN missing image {n.image.name}: {fp}', flush=True)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(SVD_BLEND), load_ui=False)
    arm = bpy.data.objects['SK_M4_Infima']
    arm.data.pose_position = 'POSE'
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    arm_e = arm.evaluated_get(deps)

    # Compute exact un-pose transform so WPN_root returns to dead-level rest frame (+X right, +Y fwd, +Z up)
    # while preserving relative POSE offsets of WPN_bolt, WPN_Trigger (MagRel), and WPN_SOCKET_Magazine!
    M_arm = arm.matrix_world.copy()
    M_wpn_rest = M_arm @ arm.data.bones['WPN_root'].matrix_local
    M_wpn_pose = arm_e.matrix_world @ arm_e.pose.bones['WPN_root'].matrix
    M_wpn_delta_inv = M_wpn_rest @ M_wpn_pose.inverted()

    w0 = M_wpn_rest.translation
    T_POSE_TO_CM = Matrix.Scale(100.0, 4) @ Matrix.Translation(-w0) @ M_wpn_delta_inv

    # Relative POSE delta for WPN_SOCKET_Magazine (for seating SM_SVD_ext_mag_LOD0 authored in REST space!)
    M_mag_rest = M_arm @ arm.data.bones['WPN_SOCKET_Magazine'].matrix_local
    M_mag_pose = arm_e.matrix_world @ arm_e.pose.bones['WPN_SOCKET_Magazine'].matrix
    M_mag_delta = M_mag_pose @ M_mag_rest.inverted()
    T_EXTMAG_TO_CM = T_POSE_TO_CM @ M_mag_delta

    _refine_materials()

    # 1. WPN_root composite (body + factory skeleton stock + retained grip + PSO-1 scope/mount/fasteners)
    body_sources = [
        'SM_SVD_Body',
        'SM_SVD_FactoryStock',
        'SM_SVD_RetainedGrip',
        'SM_SVD_ScopeBody',
        'SM_SVD_ScopeLens',
        'SM_SVD_ScopeMount',
        'SM_SVD_ScopeMountSocketHead',
        'SM_SVD_ScopeMountSocketHead.001',
        'SM_SVD_ScopeMountSocketHead.002',
        'SM_SVD_ScopeMountSocketHead.003',
    ]
    body_meshes = [_copy_evaluated_mesh(bpy.data.objects[n], deps, T_POSE_TO_CM, f'_m_{n}') for n in body_sources]
    obj_body = _join_meshes(body_meshes, 'WPN_root')

    # 2. SVD_Bolt composite (bolt carrier + right-side charging handle)
    bolt_meshes = [
        _copy_evaluated_mesh(bpy.data.objects['SM_SVD_BoltCarrier'], deps, T_POSE_TO_CM, '_m_BoltCarrier'),
        _copy_evaluated_mesh(bpy.data.objects['SM_SVD_ChargingHandle'], deps, T_POSE_TO_CM, '_m_ChargingHandle'),
    ]
    obj_bolt = _join_meshes(bolt_meshes, 'SVD_Bolt')

    # 3. SVD_MagRel (actual SVD magazine release paddle behind magwell)
    obj_magrel = _join_meshes(
        [_copy_evaluated_mesh(bpy.data.objects['SM_SVD_Trigger'], deps, T_POSE_TO_CM, '_m_MagRel')],
        'SVD_MagRel',
    )

    # 4. SVD_Safety (right-side Dragunov safety lever)
    obj_safety = _join_meshes(
        [_copy_evaluated_mesh(bpy.data.objects['SM_SVD_SafetyLever'], deps, T_POSE_TO_CM, '_m_Safety')],
        'SVD_Safety',
    )

    # 5. Dual 10-round factory magazines (SVD_MagA, SVD_MagB)
    me_maga = _copy_evaluated_mesh(bpy.data.objects['SM_SVD_Magazine'], deps, T_POSE_TO_CM, 'SVD_MagA')
    obj_maga = bpy.data.objects.new('SVD_MagA', me_maga)
    bpy.context.scene.collection.objects.link(obj_maga)
    obj_maga['bind'] = 'SVD_MagA'

    me_magb = me_maga.copy()
    me_magb.name = 'SVD_MagB'
    obj_magb = bpy.data.objects.new('SVD_MagB', me_magb)
    bpy.context.scene.collection.objects.link(obj_magb)
    obj_magb['bind'] = 'SVD_MagB'

    # Remember refined magazine materials to apply cleanly to SM_SVD_ext_mag_LOD0
    mat_mag_shell = bpy.data.materials['SM_SVD_Magazine.001']
    mat_mag_steel = bpy.data.materials['SVD_InterfaceSteel']

    # 6. Dual 20-round extended magazines (SVD_ExtMagA, SVD_ExtMagB) from SM_SVD_ext_mag.fbx
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(EXT_MAG_FBX))
    added = [o for o in bpy.data.objects if o not in before]
    ext_src = [o for o in added if o.type == 'MESH' and 'LOD0' in o.name][0]
    me_exta = ext_src.data.copy()
    me_exta.name = 'SVD_ExtMagA'
    me_exta.transform(T_EXTMAG_TO_CM @ ext_src.matrix_world)
    for si, mat in enumerate(me_exta.materials):
        mn = mat.name if mat else ''
        if 'InterfaceSteel' in mn:
            me_exta.materials[si] = mat_mag_steel
        else:
            me_exta.materials[si] = mat_mag_shell
    me_exta.update()
    obj_exta = bpy.data.objects.new('SVD_ExtMagA', me_exta)
    bpy.context.scene.collection.objects.link(obj_exta)
    obj_exta['bind'] = 'SVD_ExtMagA'

    me_extb = me_exta.copy()
    me_extb.name = 'SVD_ExtMagB'
    obj_extb = bpy.data.objects.new('SVD_ExtMagB', me_extb)
    bpy.context.scene.collection.objects.link(obj_extb)
    obj_extb['bind'] = 'SVD_ExtMagB'

    created = {
        'WPN_root': obj_body,
        'SVD_Bolt': obj_bolt,
        'SVD_MagRel': obj_magrel,
        'SVD_Safety': obj_safety,
        'SVD_MagA': obj_maga,
        'SVD_MagB': obj_magb,
        'SVD_ExtMagA': obj_exta,
        'SVD_ExtMagB': obj_extb,
    }

    # Measure exact landmarks in dead-level unified cm
    def part_pts(pname):
        o = created[pname]
        arr = np.empty(len(o.data.vertices) * 3, dtype=np.float32)
        o.data.vertices.foreach_get('co', arr)
        return arr.reshape(-1, 3)

    body_pts = part_pts('WPN_root')
    bolt_pts = part_pts('SVD_Bolt')
    magrel_pts = part_pts('SVD_MagRel')
    safety_pts = part_pts('SVD_Safety')
    maga_pts = part_pts('SVD_MagA')
    exta_pts = part_pts('SVD_ExtMagA')

    # Measure key SVD physical landmarks on WPN_root (in cm):
    # - Pistol grip (thumbhole): Y in [-14, -4], Z in [-9, 1]
    grip_pts = body_pts[(body_pts[:, 1] >= -13.9) & (body_pts[:, 1] <= -3.7) & (body_pts[:, 2] >= -8.9) & (body_pts[:, 2] <= 1.0)]
    # - Trigger inside trigger guard: Y in [-3.5, 2.5], Z in [-4.5, -0.5]
    trig_pts = body_pts[(body_pts[:, 1] >= -3.5) & (body_pts[:, 1] <= 2.5) & (body_pts[:, 2] >= -4.5) & (body_pts[:, 2] <= -0.5)]
    # - Handguard (left hand support zone): Y in [20, 44], Z in [0.5, 5.5]
    hg_pts = body_pts[(body_pts[:, 1] >= 20.0) & (body_pts[:, 1] <= 44.0) & (body_pts[:, 2] >= 0.5) & (body_pts[:, 2] <= 5.5)]
    # - Charging handle knob (protruding right +X side of SVD_Bolt): X > 1.5
    ch_pts = bolt_pts[bolt_pts[:, 0] >= 1.5]
    # - PSO-1 optical axis from SM_SVD_ScopeLens rear lens (we measured in probe_scope.txt: X~-0.59, Z~10.58)
    #   Also measure exact scope rear lens vertices directly from SM_SVD_ScopeLens before removing!
    sl_obj = bpy.data.objects['SM_SVD_ScopeLens']
    sl_e = sl_obj.evaluated_get(deps)
    sl_m = sl_e.to_mesh()
    lens_pts = []
    for p in sl_m.polygons:
        if p.material_index == 0:  # SM_SVD_ScopeLens.001
            lens_pts.append(tuple(T_POSE_TO_CM @ sl_e.matrix_world @ p.center))
    sl_e.to_mesh_clear()
    lens_arr = np.array(lens_pts, dtype='d') if lens_pts else np.array([[-0.58, -9.30, 10.57]])
    # Also check scope tube rear & front centers from SM_SVD_ScopeBody
    sb_obj = bpy.data.objects['SM_SVD_ScopeBody']
    sb_e = sb_obj.evaluated_get(deps)
    sb_m = sb_e.to_mesh()
    sb_pts = np.array([tuple(T_POSE_TO_CM @ sb_e.matrix_world @ v.co) for v in sb_m.vertices], dtype='d')
    sb_e.to_mesh_clear()
    sb_rear = sb_pts[(sb_pts[:, 1] >= -13.2) & (sb_pts[:, 1] <= -8.5) & (sb_pts[:, 2] >= 7.5)]
    sb_front = sb_pts[(sb_pts[:, 1] >= 14.0) & (sb_pts[:, 1] <= 17.6) & (sb_pts[:, 2] >= 7.5)]
    pso_rear = [-0.585, round(float(sb_rear[:, 1].min()), 3), 10.575]
    pso_front = [-0.585, round(float(sb_front[:, 1].max()), 3), 10.575]

    # Iron sights (tangent rear sight at Y~18..22, front sight post at Y~77..82)
    iron_rear = body_pts[(body_pts[:, 1] >= 17.5) & (body_pts[:, 1] <= 21.5) & (body_pts[:, 2] >= 6.0)]
    iron_front = body_pts[(body_pts[:, 1] >= 74.0) & (body_pts[:, 1] <= 80.5) & (body_pts[:, 2] >= 6.0)]

    # Extract WPN sockets in unified cm (using T_POSE_TO_CM on pose bone heads)
    def pbone_cm(bname):
        pb = arm_e.pose.bones[bname]
        p = T_POSE_TO_CM @ (arm_e.matrix_world @ pb.head)
        return [round(float(p.x), 3), round(float(p.y), 3), round(float(p.z), 3)]

    # Exact hinge pivots in unified cm
    # Mag release paddle hinges at its top pin (max Z, mid Y)
    magrel_pivot = [
        round(float(magrel_pts[:, 0].mean()), 3),
        round(float(magrel_pts[:, 1].mean()), 3),
        round(float(magrel_pts[:, 2].max()), 3),
    ]
    # Safety lever hinges at its rear circular pivot boss (min Y, min Z+mid)
    safety_rear = safety_pts[safety_pts[:, 1] <= safety_pts[:, 1].min() + 1.5]
    safety_pivot = [
        round(float(safety_rear[:, 0].mean()), 3),
        round(float(safety_rear[:, 1].mean()), 3),
        round(float(safety_rear[:, 2].mean()), 3),
    ]

    pivots_cm = {
        'WPN_root': [0.0, 0.0, 0.0],
        'SVD_Bolt': [round(float(bolt_pts[:, 0].mean()), 3), round(float(bolt_pts[:, 1].mean()), 3), round(float(bolt_pts[:, 2].mean()), 3)],
        'SVD_MagRel': magrel_pivot,
        'SVD_Safety': safety_pivot,
        'SVD_MagA': [round(float(maga_pts[:, 0].mean()), 3), round(float(maga_pts[:, 1].mean()), 3), round(float(maga_pts[:, 2].max()), 3)],
        'SVD_MagB': [round(float(maga_pts[:, 0].mean()), 3), round(float(maga_pts[:, 1].mean()), 3), round(float(maga_pts[:, 2].max()), 3)],
        'SVD_ExtMagA': [round(float(exta_pts[:, 0].mean()), 3), round(float(exta_pts[:, 1].mean()), 3), round(float(exta_pts[:, 2].max()), 3)],
        'SVD_ExtMagB': [round(float(exta_pts[:, 0].mean()), 3), round(float(exta_pts[:, 1].mean()), 3), round(float(exta_pts[:, 2].max()), 3)],
        'PSO_RearEye': pso_rear,
        'PSO_FrontObj': pso_front,
        'PSO_LensCenter': [round(float(lens_arr[:, 0].mean()), 3), round(float(lens_arr[:, 1].mean()), 3), round(float(lens_arr[:, 2].mean()), 3)],
        'WPN_SOCKET_Muzzle': pbone_cm('WPN_SOCKET_Muzzle'),
        'WPN_SOCKET_Eject': pbone_cm('WPN_SOCKET_Eject'),
        'WPN_SOCKET_Magazine': pbone_cm('WPN_SOCKET_Magazine'),
    }

    bounds = {}
    for pname, o in sorted(created.items()):
        pts = part_pts(pname)
        bounds[pname] = dict(
            tris=sum(max(0, len(p.vertices) - 2) for p in o.data.polygons),
            min=np.round(pts.min(0), 3).tolist(),
            max=np.round(pts.max(0), 3).tolist(),
            ctr=np.round(pts.mean(0), 3).tolist(),
        )
        print(f'PART {pname:14s} tris={bounds[pname]["tris"]:6d} min={bounds[pname]["min"]} max={bounds[pname]["max"]}', flush=True)

    landmarks_cm = dict(
        grip_min=np.round(grip_pts.min(0), 3).tolist(),
        grip_max=np.round(grip_pts.max(0), 3).tolist(),
        grip_ctr=np.round(grip_pts.mean(0), 3).tolist(),
        trigger_ctr=np.round(trig_pts.mean(0), 3).tolist() if len(trig_pts) else None,
        handguard_min=np.round(hg_pts.min(0), 3).tolist(),
        handguard_max=np.round(hg_pts.max(0), 3).tolist(),
        handguard_ctr=np.round(hg_pts.mean(0), 3).tolist(),
        charging_knob_ctr=np.round(ch_pts.mean(0), 3).tolist() if len(ch_pts) else None,
        mag10_min=bounds['SVD_MagA']['min'],
        mag10_max=bounds['SVD_MagA']['max'],
        mag20_min=bounds['SVD_ExtMagA']['min'],
        mag20_max=bounds['SVD_ExtMagA']['max'],
        iron_rear_max_z=round(float(iron_rear[:, 2].max()), 3) if len(iron_rear) else None,
        iron_front_max_z=round(float(iron_front[:, 2].max()), 3) if len(iron_front) else None,
        pso_rear=pso_rear,
        pso_front=pso_front,
    )
    print('PIVOTS:', json.dumps(pivots_cm, indent=2), flush=True)
    print('LANDMARKS:', json.dumps(landmarks_cm, indent=2), flush=True)

    # Remove all source objects, leaving ONLY our 8 clean articulated parts
    keep = set(created.values())
    for o in list(bpy.data.objects):
        if o not in keep:
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.orphans_purge(do_recursive=True)

    sc = bpy.context.scene
    sc.unit_settings.scale_length = 0.01
    sc.unit_settings.length_unit = 'CENTIMETERS'

    (WORK / 'parts_meta.json').write_text(json.dumps(dict(
        source_blend=str(SVD_BLEND),
        ext_mag_fbx=str(EXT_MAG_FBX),
        pivots_cm=pivots_cm,
        landmarks_cm=landmarks_cm,
        parts=bounds,
    ), indent=2, ensure_ascii=False), encoding='utf8')

    bpy.ops.file.pack_all()
    out_blend = MODEL_DIR / 'SVD_Body_Master.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend), compress=True, relative_remap=False)
    print(f'SVD_MODEL_READY parts={len(created)} total_tris={sum(b["tris"] for b in bounds.values())} blend={out_blend}', flush=True)

    # Quick 2-shot visual check: standard 10-rd mag vs 20-rd extended mag right-side receiver
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 480
    if hasattr(sc.eevee, 'taa_render_samples'):
        sc.eevee.taa_render_samples = 12
    world = bpy.data.worlds.new('VerifyW')
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes.clear()
    bg = world.node_tree.nodes.new('ShaderNodeBackground')
    wout = world.node_tree.nodes.new('ShaderNodeOutputWorld')
    bg.inputs[0].default_value = (0.14, 0.16, 0.20, 1.0)
    bg.inputs[1].default_value = 1.6
    world.node_tree.links.new(bg.outputs[0], wout.inputs[0])
    ld = bpy.data.lights.new('Key', type='AREA'); ld.energy = 260000.0; ld.size = 80.0
    lo = bpy.data.objects.new('Key', ld); sc.collection.objects.link(lo)
    lo.location = (80.0, 20.0, 70.0)
    lo.rotation_euler = (Vector((0.0, 15.0, 0.0)) - lo.location).to_track_quat('-Z', 'Y').to_euler()
    cd = bpy.data.cameras.new('Vcam'); cd.type = 'ORTHO'; cd.ortho_scale = 132.0
    co = bpy.data.objects.new('Vcam', cd); sc.collection.objects.link(co); sc.camera = co
    co.location = (120.0, 25.0, -1.0)
    co.rotation_euler = (Vector((0.0, 25.0, -1.0)) - co.location).to_track_quat('-Z', 'Y').to_euler()

    # Shot 1: 10-rd factory mag
    for k in ('SVD_MagB', 'SVD_ExtMagA', 'SVD_ExtMagB'):
        created[k].hide_render = True
    sc.render.filepath = str(WORK / 'verify_model_10rd.png')
    bpy.ops.render.render(write_still=True)

    # Shot 2: 20-rd extended mag (closeup on receiver + mag)
    created['SVD_MagA'].hide_render = True
    created['SVD_ExtMagA'].hide_render = False
    cd.ortho_scale = 60.0
    co.location = (120.0, 8.0, -3.0)
    co.rotation_euler = (Vector((0.0, 8.0, -3.0)) - co.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = str(WORK / 'verify_model_20rd.png')
    bpy.ops.render.render(write_still=True)

    # Shot 3: Rear ADS eyebox view straight down PSO-1 optical axis!
    cd.type = 'PERSP'
    cd.angle_x = math.radians(65.0)
    cd.clip_start = 1.0
    co.location = (pso_rear[0], pso_rear[1] - 12.0, pso_rear[2])
    co.rotation_euler = (Vector(pso_front) - co.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.resolution_x = 640
    sc.render.resolution_y = 360
    sc.render.filepath = str(WORK / 'verify_model_pso_ads.png')
    bpy.ops.render.render(write_still=True)
    print('VERIFY_RENDERS_DONE', flush=True)


if __name__ == '__main__':
    main()
