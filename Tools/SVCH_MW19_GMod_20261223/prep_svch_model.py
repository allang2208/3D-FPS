"""Extract FPSGAME's official SVCh (`SK_SVCH_RealFoldingSights` + `SM_SVCH_Magazine10` + `SM_SVCH_Magazine20`)
from `SVCH_MagazineSeat_Editable.blend` into 7 articulated parts in dead-level unified cm space
(+X right, +Y forward, +Z up, origin at WPN_root head):
  - WPN_root     : Receiver, barrel/handguard, real folding front/rear iron sights, factory folding stock (`KVInhibitor_stock`)
  - SVCH_Bolt    : Bolt carrier + LEFT-side straight-pull charging handle (857 verts from `WPN_bolt` VG)
  - SVCH_Trigger : Trigger shoe (448 verts from `WPN_Trigger` VG)
  - SVCH_MagA/B  : Dual 10-round factory magazines + cartridges (`SVCH_New_mag` + `SVCH_New_bullets`)
  - SVCH_ExtMagA/B: Dual 20-round extended magazines + cartridges (`SVCH_SourceExtendedMagazine` + `SVCH_New_bullets`)

Preserves all native KVInhibitor + RealFoldingSights PBR textures (color + normal maps) and verifies
dead-level iron-sight optical axis, left-side charging handle coordinates, and magazine seating."""
from pathlib import Path
import json
import math
import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name
MODEL_DIR = WORK / 'Model'
MODEL_DIR.mkdir(parents=True, exist_ok=True)

SVCH_BLEND = PRJ / 'SourceAssets/SVCHReplacement20261018/MagazineSeat20261019/SVCH_MagazineSeat_Editable.blend'


def _copy_mesh_subset(src_obj, deps, xform_4x4, new_name, vg_filter=None):
    """Copy evaluated mesh (or a vertex-group polygon subset) transformed into dead-level cm."""
    oe = src_obj.evaluated_get(deps)
    tmp = oe.to_mesh()
    dom_vg = None
    if vg_filter is not None:
        vgs = src_obj.vertex_groups
        dom_vg = []
        for v in src_obj.data.vertices:
            if v.groups:
                g = max(v.groups, key=lambda x: x.weight)
                dom_vg.append(vgs[g.group].name)
            else:
                dom_vg.append('WPN_root')

    keep_polys = []
    for p in tmp.polygons:
        if vg_filter is None:
            keep_polys.append(p)
        else:
            # Assign polygon by majority dominant VG of its vertices
            votes = {}
            for vi in p.vertices:
                gn = dom_vg[vi]
                votes[gn] = votes.get(gn, 0) + 1
            best_g = max(votes.items(), key=lambda kv: kv[1])[0]
            if best_g in vg_filter:
                keep_polys.append(p)

    # Remap vertices compactly
    used_vi = sorted({vi for p in keep_polys for vi in p.vertices})
    vmap = {old: new for new, old in enumerate(used_vi)}
    M = xform_4x4 @ oe.matrix_world
    verts = [tuple(M @ tmp.vertices[vi].co) for vi in used_vi]
    faces = [tuple(vmap[vi] for vi in p.vertices) for p in keep_polys]

    me = bpy.data.meshes.new(new_name)
    me.from_pydata(verts, [], faces)
    me.polygons.foreach_set('use_smooth', [p.use_smooth for p in keep_polys])
    me.polygons.foreach_set('material_index', [p.material_index for p in keep_polys])
    for mat in src_obj.data.materials:
        me.materials.append(mat)
    if tmp.uv_layers:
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


def _ensure_clean_pbr():
    for m in bpy.data.materials:
        if not m or not m.use_nodes or not m.node_tree:
            continue
        for n in m.node_tree.nodes:
            if n.type == 'TEX_IMAGE' and n.image:
                fp = bpy.path.abspath(n.image.filepath)
                if fp and not Path(fp).exists():
                    print(f'WARN missing image {n.image.name}: {fp}', flush=True)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(SVCH_BLEND), load_ui=False)
    arm = bpy.data.objects['SK_M4_Infima']
    arm.data.pose_position = 'REST'
    arm.animation_data_clear()
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()

    # In SVCH_RealFoldingSights REST world space, the rifle is ALREADY dead-level (+X right, +Y forward, +Z up),
    # with WPN_root head at arm.data.bones['WPN_root'].head_local!
    w0 = arm.matrix_world @ arm.data.bones['WPN_root'].head_local
    T_WORLD_TO_CM = Matrix.Scale(100.0, 4) @ Matrix.Translation(-w0)

    _ensure_clean_pbr()

    # 1. WPN_root composite (barrel + receiver WPN_root verts + real folding sights + factory stock)
    obj_kv = bpy.data.objects['SVCH_New_KVInhibitor']
    body_meshes = [
        _copy_mesh_subset(bpy.data.objects['SVCH_New_barrel'], deps, T_WORLD_TO_CM, '_m_barrel'),
        _copy_mesh_subset(obj_kv, deps, T_WORLD_TO_CM, '_m_receiver', vg_filter={'WPN_root'}),
        _copy_mesh_subset(bpy.data.objects['SVCH_RealFolding_front'], deps, T_WORLD_TO_CM, '_m_frontsight'),
        _copy_mesh_subset(bpy.data.objects['SVCH_RealFolding_rear'], deps, T_WORLD_TO_CM, '_m_rearsight'),
        _copy_mesh_subset(bpy.data.objects['SVCH_New_stock'], deps, T_WORLD_TO_CM, '_m_stock'),
    ]
    obj_body = _join_meshes(body_meshes, 'WPN_root')

    # 2. SVCH_Bolt (bolt carrier + LEFT-side charging handle!)
    obj_bolt = _join_meshes(
        [_copy_mesh_subset(obj_kv, deps, T_WORLD_TO_CM, '_m_bolt', vg_filter={'WPN_bolt'})],
        'SVCH_Bolt',
    )

    # 3. SVCH_Trigger
    obj_trig = _join_meshes(
        [_copy_mesh_subset(obj_kv, deps, T_WORLD_TO_CM, '_m_trig', vg_filter={'WPN_Trigger'})],
        'SVCH_Trigger',
    )

    # 4. Dual 10-rd factory magazines + cartridges
    m10_meshes = [
        _copy_mesh_subset(bpy.data.objects['SVCH_New_mag'], deps, T_WORLD_TO_CM, '_m_mag10'),
        _copy_mesh_subset(bpy.data.objects['SVCH_New_bullets'], deps, T_WORLD_TO_CM, '_m_bul10'),
    ]
    obj_maga = _join_meshes(m10_meshes, 'SVCH_MagA')
    me_magb = obj_maga.data.copy(); me_magb.name = 'SVCH_MagB'
    obj_magb = bpy.data.objects.new('SVCH_MagB', me_magb)
    bpy.context.scene.collection.objects.link(obj_magb)
    obj_magb['bind'] = 'SVCH_MagB'

    # 5. Dual 20-rd extended magazines + cartridges (from SVCH_SourceExtendedMagazine already seated in blend!)
    ext_src = bpy.data.objects['SVCH_SourceExtendedMagazine']
    ext_src.hide_set(False); ext_src.hide_render = False
    m20_meshes = [
        _copy_mesh_subset(ext_src, deps, T_WORLD_TO_CM, '_m_mag20'),
        _copy_mesh_subset(bpy.data.objects['SVCH_New_bullets'], deps, T_WORLD_TO_CM, '_m_bul20'),
    ]
    obj_exta = _join_meshes(m20_meshes, 'SVCH_ExtMagA')
    me_extb = obj_exta.data.copy(); me_extb.name = 'SVCH_ExtMagB'
    obj_extb = bpy.data.objects.new('SVCH_ExtMagB', me_extb)
    bpy.context.scene.collection.objects.link(obj_extb)
    obj_extb['bind'] = 'SVCH_ExtMagB'

    created = {
        'WPN_root': obj_body,
        'SVCH_Bolt': obj_bolt,
        'SVCH_Trigger': obj_trig,
        'SVCH_MagA': obj_maga,
        'SVCH_MagB': obj_magb,
        'SVCH_ExtMagA': obj_exta,
        'SVCH_ExtMagB': obj_extb,
    }

    def part_pts(pname):
        o = created[pname]
        arr = np.empty(len(o.data.vertices) * 3, dtype=np.float32)
        o.data.vertices.foreach_get('co', arr)
        return arr.reshape(-1, 3).astype('d')

    body_pts = part_pts('WPN_root')
    bolt_pts = part_pts('SVCH_Bolt')
    trig_pts = part_pts('SVCH_Trigger')
    maga_pts = part_pts('SVCH_MagA')
    exta_pts = part_pts('SVCH_ExtMagA')

    # Compute exact SVCh iron-sight pair in dead-level cm from SVCHWeaponAssets.h / calibration.json!
    # In SVCHWeaponAssets.h, RearSight/FrontSight are in WPN_root local meters -> transform via b_wpn.matrix_local!
    M_wpn_loc = arm.matrix_world @ arm.data.bones['WPN_root'].matrix_local
    def wpn_local_m_to_cm(v_m):
        p = T_WORLD_TO_CM @ (M_wpn_loc @ Vector(v_m))
        return [round(float(p.x), 3), round(float(p.y), 3), round(float(p.z), 3)]

    # Wait: SVCHWeaponAssets.h RearSight/FrontSight are in UE WPN_root local (which has Y flipped relative to Blender!)
    # Measure directly from SVCH_RealFolding_rear & SVCH_RealFolding_front meshes in dead-level cm!
    rs_pts = np.array([tuple(T_WORLD_TO_CM @ bpy.data.objects['SVCH_RealFolding_rear'].matrix_world @ v.co)
                       for v in bpy.data.objects['SVCH_RealFolding_rear'].data.vertices], dtype='d')
    fs_pts = np.array([tuple(T_WORLD_TO_CM @ bpy.data.objects['SVCH_RealFolding_front'].matrix_world @ v.co)
                       for v in bpy.data.objects['SVCH_RealFolding_front'].data.vertices], dtype='d')
    # Aperture ring center on rear folding sight (top 1.5 cm of rear sight) & front sight post tip (top 1.5 cm)
    rs_top = rs_pts[rs_pts[:, 2] >= rs_pts[:, 2].max() - 1.6]
    fs_top = fs_pts[fs_pts[:, 2] >= fs_pts[:, 2].max() - 1.6]
    iron_rear = [round(float(rs_top[:, 0].mean()), 3), round(float(rs_top[:, 1].mean()), 3), round(float(rs_pts[:, 2].max() - 0.80), 3)]
    iron_front = [round(float(fs_top[:, 0].mean()), 3), round(float(fs_top[:, 1].mean()), 3), round(float(fs_pts[:, 2].max() - 0.80), 3)]

    # Pistol grip, handguard, left-side charging handle knob, and stock neck landmarks
    grip_pts = body_pts[(body_pts[:, 1] >= -4.0) & (body_pts[:, 1] <= 5.0) & (body_pts[:, 2] <= 1.0)]
    hg_pts = body_pts[(body_pts[:, 1] >= 24.0) & (body_pts[:, 1] <= 48.0) & (body_pts[:, 2] >= 2.0) & (body_pts[:, 2] <= 10.0)]
    # Left-side charging handle knob protrudes strictly to -X (X < -2.2 cm)!
    ch_pts = bolt_pts[bolt_pts[:, 0] <= -2.2]
    stock_pts = body_pts[body_pts[:, 1] <= -3.5]

    assert len(ch_pts) > 10, f'Expected left-side charging handle verts at X <= -2.2, got {bolt_pts[:,0].min():.2f}..{bolt_pts[:,0].max():.2f}'
    assert body_pts[:, 1].max() > 55.0, f'Expected +Y forward muzzle >55cm, got {body_pts[:,1].max():.2f}'

    pivots_cm = {
        'WPN_root': [0.0, 0.0, 0.0],
        'SVCH_Bolt': [round(float(bolt_pts[:, 0].mean()), 3), round(float(bolt_pts[:, 1].mean()), 3), round(float(bolt_pts[:, 2].mean()), 3)],
        'SVCH_Trigger': [round(float(trig_pts[:, 0].mean()), 3), round(float(trig_pts[:, 1].mean()), 3), round(float(trig_pts[:, 2].max()), 3)],
        'SVCH_MagA': [round(float(maga_pts[:, 0].mean()), 3), round(float(maga_pts[:, 1].mean()), 3), round(float(maga_pts[:, 2].max()), 3)],
        'SVCH_MagB': [round(float(maga_pts[:, 0].mean()), 3), round(float(maga_pts[:, 1].mean()), 3), round(float(maga_pts[:, 2].max()), 3)],
        'SVCH_ExtMagA': [round(float(exta_pts[:, 0].mean()), 3), round(float(exta_pts[:, 1].mean()), 3), round(float(exta_pts[:, 2].max()), 3)],
        'SVCH_ExtMagB': [round(float(exta_pts[:, 0].mean()), 3), round(float(exta_pts[:, 1].mean()), 3), round(float(exta_pts[:, 2].max()), 3)],
        'Iron_RearSight': iron_rear,
        'Iron_FrontSight': iron_front,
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
        grip_min=np.round(grip_pts.min(0), 3).tolist() if len(grip_pts) else None,
        grip_max=np.round(grip_pts.max(0), 3).tolist() if len(grip_pts) else None,
        grip_ctr=np.round(grip_pts.mean(0), 3).tolist() if len(grip_pts) else None,
        trigger_ctr=np.round(trig_pts.mean(0), 3).tolist(),
        handguard_min=np.round(hg_pts.min(0), 3).tolist() if len(hg_pts) else None,
        handguard_max=np.round(hg_pts.max(0), 3).tolist() if len(hg_pts) else None,
        handguard_ctr=np.round(hg_pts.mean(0), 3).tolist() if len(hg_pts) else None,
        charging_knob_min=np.round(ch_pts.min(0), 3).tolist(),
        charging_knob_max=np.round(ch_pts.max(0), 3).tolist(),
        charging_knob_ctr=np.round(ch_pts.mean(0), 3).tolist(),
        stock_min=np.round(stock_pts.min(0), 3).tolist() if len(stock_pts) else None,
        stock_max=np.round(stock_pts.max(0), 3).tolist() if len(stock_pts) else None,
        mag10_min=bounds['SVCH_MagA']['min'],
        mag10_max=bounds['SVCH_MagA']['max'],
        mag20_min=bounds['SVCH_ExtMagA']['min'],
        mag20_max=bounds['SVCH_ExtMagA']['max'],
        iron_rear=iron_rear,
        iron_front=iron_front,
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
        source_blend=str(SVCH_BLEND),
        pivots_cm=pivots_cm,
        landmarks_cm=landmarks_cm,
        parts=bounds,
    ), indent=2, ensure_ascii=False), encoding='utf8')

    bpy.ops.file.pack_all()
    out_blend = MODEL_DIR / 'SVCH_Body_Master.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend), compress=True, relative_remap=False)
    print(f'SVCH_MODEL_READY parts={len(created)} total_tris={sum(b["tris"] for b in bounds.values())} blend={out_blend}', flush=True)

    # Quick 3-shot verification render: Left side 10-rd (showing left charging handle!), Left side 20-rd, Rear iron ADS!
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
    for loc_l, en_l in [((-90.0, 20.0, 75.0), 280000.0), ((90.0, 25.0, 60.0), 180000.0)]:
        ld = bpy.data.lights.new('Key', type='AREA'); ld.energy = en_l; ld.size = 80.0
        lo = bpy.data.objects.new('Key', ld); sc.collection.objects.link(lo)
        lo.location = loc_l
        lo.rotation_euler = (Vector((0.0, 20.0, 2.0)) - lo.location).to_track_quat('-Z', 'Y').to_euler()

    cd = bpy.data.cameras.new('Vcam'); cd.type = 'ORTHO'; cd.ortho_scale = 105.0
    co = bpy.data.objects.new('Vcam', cd); sc.collection.objects.link(co); sc.camera = co
    co.location = (-120.0, 22.0, 2.0)
    co.rotation_euler = (Vector((0.0, 22.0, 2.0)) - co.location).to_track_quat('-Z', 'Y').to_euler()

    for k in ('SVCH_MagB', 'SVCH_ExtMagA', 'SVCH_ExtMagB'):
        created[k].hide_render = True
    sc.render.filepath = str(WORK / 'verify_model_10rd_left.png')
    bpy.ops.render.render(write_still=True)

    created['SVCH_MagA'].hide_render = True
    created['SVCH_ExtMagA'].hide_render = False
    cd.ortho_scale = 52.0
    co.location = (-120.0, 14.0, 0.0)
    co.rotation_euler = (Vector((0.0, 14.0, 0.0)) - co.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = str(WORK / 'verify_model_20rd_left.png')
    bpy.ops.render.render(write_still=True)

    cd.type = 'PERSP'; cd.angle_x = math.radians(56.0); cd.clip_start = 1.0
    co.location = (iron_rear[0], iron_rear[1] - 12.0, iron_rear[2])
    co.rotation_euler = (Vector(iron_front) - co.location).to_track_quat('-Z', 'Y').to_euler()
    sc.render.resolution_x = 640; sc.render.resolution_y = 360
    sc.render.filepath = str(WORK / 'verify_model_iron_ads.png')
    bpy.ops.render.render(write_still=True)
    print('VERIFY_RENDERS_DONE', flush=True)


if __name__ == '__main__':
    main()
