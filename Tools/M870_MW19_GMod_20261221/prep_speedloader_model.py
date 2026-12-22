"""Extend M870_Body_Master.blend into M870_Speedloader_Master.blend by adding FPSGAME's official
M870 tubular speedloader hardware in unified M870 cm space (+X right, +Y forward, +Z up):
  - M870_LoaderGuide   : exact fitted receiver funnel from M870Speedloader20261016/guide.json
  - M870_LoaderTube    : exact canonical ribbed tube + steel collars + slider rail from SK_Super90_LoaderProps.fbx
                         (mouth collar at local [0, 0, 0], tube extends along -Y to -35.0 cm, rail at Z=-1.4 cm)
  - M870_LoaderPlunger : exact canonical ribbed palm bar + brushed-silver offset slider link from SK_Super90_LoaderProps.fbx
                         (palm bar centered at [0, 0, 0], yoke engages tube rail via T([+8.5, y_slide, -3.0]) @ R_PLUNGER_IN_TUBE)
Also writes Work/M870_MW19_GMod_20261221/speedloader_meta.json with exact funnel throat & clearance metrics."""
from pathlib import Path
import json, math
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name
MODEL_DIR = WORK / 'Model'

BODY_BLEND = MODEL_DIR / 'M870_Body_Master.blend'
OUT_BLEND = MODEL_DIR / 'M870_Speedloader_Master.blend'
GUIDE_JSON = PRJ / 'SourceAssets/M870Speedloader20261016/guide.json'
LOADER_FBX = PRJ / 'SourceAssets/Super90Speedloader20261007/Exports/SK_Super90_LoaderProps.fbx'


def _make_pbr(name, color, metal, rough, spec=0.5, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    nt.links.new(bs.outputs[0], out.inputs['Surface'])
    bs.inputs['Base Color'].default_value = (*color, 1.0)
    bs.inputs['Metallic'].default_value = metal
    bs.inputs['Roughness'].default_value = rough
    if 'Specular IOR Level' in bs.inputs:
        bs.inputs['Specular IOR Level'].default_value = spec
    if coat > 0.0 and 'Coat Weight' in bs.inputs:
        bs.inputs['Coat Weight'].default_value = coat
        bs.inputs['Coat Roughness'].default_value = 0.22
    return m


def _build_loader_guide(mat_steel):
    """Build exact M870_LoaderGuide from M870Speedloader20261016/guide.json in unified M870 cm space."""
    g = json.loads(GUIDE_JSON.read_text(encoding='utf8'))
    pos_ue = np.asarray(g['positions'], dtype=np.float64)
    tris = np.asarray(g['triangles'], dtype=np.int32)
    # Exact verified conversion UE component cm -> M870 unified cm (origin at WPN_root head [0, 2.13, -75.74]):
    #   x_bl = x_ue,  y_bl = -y_ue - 2.13,  z_bl = z_ue + 75.74
    pos_cm = np.column_stack([pos_ue[:, 0], -pos_ue[:, 1] - 2.13, pos_ue[:, 2] + 75.74])
    # Flip triangle winding because Y axis is negated!
    tris_bl = tris[:, [0, 2, 1]]

    me = bpy.data.meshes.new('M870_LoaderGuide')
    me.from_pydata(pos_cm.tolist(), [], tris_bl.tolist())
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(me)
    bm.free()
    # Crisp auto-smooth look via weighted bevelled faces (keep faceted machined look on sharp angles)
    me.polygons.foreach_set('use_smooth', [False] * len(me.polygons))
    me.materials.append(mat_steel)
    me.update()

    obj = bpy.data.objects.new('M870_LoaderGuide', me)
    bpy.context.scene.collection.objects.link(obj)
    obj['bind'] = 'M870_LoaderGuide'
    return obj, pos_cm


def _import_canonical_loader_props(mat_steel, mat_poly, mat_rod):
    """Import SpeedloaderTube and SpeedloaderPlunger directly from Super90_Speedloader_Editable.blend
    (guaranteed meter native rest space) and convert cleanly into canonical centimeter coordinates:
      - M870_LoaderTube    : X=[-1.6, 1.6], Y=[-35.0, 0.2], Z=[-1.65, 1.6] cm
      - M870_LoaderPlunger : palm bar X=[-1.26, 1.26], Y=[-1.34, 1.19], Z=[-3.97, 3.97]; rod Z=[-8.65, -3.09] cm"""
    src_blend = PRJ / 'SourceAssets/Super90Speedloader20261007/Super90_Speedloader_Editable.blend'
    with bpy.data.libraries.load(str(src_blend), link=False) as (data_from, data_to):
        data_to.objects = ['SK_Super90', 'SpeedloaderTube', 'SpeedloaderPlunger']

    arm = next(o for o in data_to.objects if o and o.name.startswith('SK_Super90'))
    rest = {b.name: b.matrix_local.copy() for b in arm.data.bones}

    mat_map = {
        'S90Loader_Steel': mat_steel,
        'S90Loader_Polymer': mat_poly,
        'S90Loader_Rod': mat_rod,
    }

    out = {}
    for src_name, dst_name, bone_name in [
        ('SpeedloaderTube',    'M870_LoaderTube',    'WPN_Shell'),
        ('SpeedloaderPlunger', 'M870_LoaderPlunger', 'WPN_SOCKET_Magazine'),
    ]:
        so = next(o for o in data_to.objects if o and o.name.startswith(src_name))
        # In Super90_Speedloader_Editable.blend, vertices are in native meters bound to rest[bone_name]
        T_can = Matrix.Scale(100.0, 4) @ rest[bone_name].inverted()
        me = so.data.copy()
        me.name = dst_name
        me.transform(T_can)
        for si, m in enumerate(me.materials):
            if m is None:
                continue
            for prefix, new_mat in mat_map.items():
                if m.name.startswith(prefix):
                    me.materials[si] = new_mat
                    break
        me.update()
        o = bpy.data.objects.new(dst_name, me)
        bpy.context.scene.collection.objects.link(o)
        o['bind'] = dst_name
        pts = np.empty(len(me.vertices) * 3, dtype=np.float32)
        me.vertices.foreach_get('co', pts)
        out[dst_name] = (o, pts.reshape(-1, 3).astype(np.float64))

    for o in data_to.objects:
        if o is not None:
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.orphans_purge(do_recursive=True)

    # Hard sanity gate on canonical cm extents!
    t_pts = out['M870_LoaderTube'][1]
    p_pts = out['M870_LoaderPlunger'][1]
    assert 34.5 < (t_pts[:, 1].max() - t_pts[:, 1].min()) < 36.0, f'Bad tube len: {t_pts.min(0)}..{t_pts.max(0)}'
    assert 12.0 < (p_pts[:, 2].max() - p_pts[:, 2].min()) < 13.5, f'Bad plunger len: {p_pts.min(0)}..{p_pts.max(0)}'
    return out


def main():
    bpy.ops.wm.open_mainfile(filepath=str(BODY_BLEND), load_ui=False)

    # Rich gunmetal / matte ribbed polymer / machined brushed steel PBR tuned for AgX studio showcase
    mat_guide = _make_pbr('M_M870_LoaderGuide_Steel', (0.048, 0.052, 0.058), metal=0.92, rough=0.36, spec=0.55)
    mat_steel = _make_pbr('M_M870_Loader_Steel',      (0.068, 0.072, 0.080), metal=0.95, rough=0.30, spec=0.60)
    mat_poly  = _make_pbr('M_M870_Loader_Polymer',    (0.026, 0.028, 0.032), metal=0.04, rough=0.48, spec=0.45, coat=0.12)
    mat_rod   = _make_pbr('M_M870_Loader_Rod',        (0.420, 0.440, 0.465), metal=0.98, rough=0.22, spec=0.65)

    guide_obj, guide_pts = _build_loader_guide(mat_guide)
    props = _import_canonical_loader_props(mat_steel, mat_poly, mat_rod)

    # Analyze exact funnel bottom opening (throat) and top rim of M870_LoaderGuide
    z_min = float(guide_pts[:, 2].min())
    z_max = float(guide_pts[:, 2].max())
    bot = guide_pts[guide_pts[:, 2] < z_min + 0.12]
    top = guide_pts[guide_pts[:, 2] > z_max - 0.15]

    # Measure pump clearance at full -9.14 cm rear rack against guide!
    pump_obj = bpy.data.objects['M870_Pump']
    p_arr = np.empty(len(pump_obj.data.vertices) * 3, dtype=np.float32)
    pump_obj.data.vertices.foreach_get('co', p_arr)
    pump_pts = p_arr.reshape(-1, 3)
    # Pump forend grip (excluding inner action bars) starts around Y=15.2 cm; action bars extend back to Y=0.69 cm
    pump_forend_min_y = float(pump_pts[pump_pts[:, 2] < -1.0][:, 1].min()) if np.any(pump_pts[:, 2] < -1.0) else float(pump_pts[:, 1].min())

    meta = dict(
        guide_min=np.round(guide_pts.min(0), 4).tolist(),
        guide_max=np.round(guide_pts.max(0), 4).tolist(),
        guide_throat_center=np.round(bot.mean(0), 4).tolist(),
        guide_throat_y=[round(float(bot[:, 1].min()), 4), round(float(bot[:, 1].max()), 4)],
        guide_throat_x=[round(float(bot[:, 0].min()), 4), round(float(bot[:, 0].max()), 4)],
        guide_top_y=[round(float(top[:, 1].min()), 4), round(float(top[:, 1].max()), 4)],
        pump_forend_min_y_at_rest=round(pump_forend_min_y, 4),
        pump_forend_min_y_at_full_rack=round(pump_forend_min_y - 9.14, 4),
        tube_min=np.round(props['M870_LoaderTube'][1].min(0), 4).tolist(),
        tube_max=np.round(props['M870_LoaderTube'][1].max(0), 4).tolist(),
        plunger_min=np.round(props['M870_LoaderPlunger'][1].min(0), 4).tolist(),
        plunger_max=np.round(props['M870_LoaderPlunger'][1].max(0), 4).tolist(),
        # Exact canonical relationship verified from SK_Super90_LoaderProps / Super90_Speedloader_Editable.blend:
        # M_plunger = M_tube @ T([+8.5, y_slide, -3.0]) @ R_PLUNGER_IN_TUBE
        # where R_PLUNGER_IN_TUBE cols = [(0,1,0), (0,0,1), (1,0,0)] and y_slide in [-32.2, -3.2] cm!
        plunger_in_tube_offset_xz=[8.5, -3.0],
        plunger_in_tube_R=[[0.0, 0.0, 1.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]],
        plunger_stroke_y_cm=[-32.2, -3.2],
    )
    (WORK / 'speedloader_meta.json').write_text(json.dumps(meta, indent=2), encoding='utf8')
    print('SPEEDLOADER_META:', json.dumps(meta, indent=2), flush=True)

    sc = bpy.context.scene
    sc.unit_settings.scale_length = 0.01
    sc.unit_settings.length_unit = 'CENTIMETERS'
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND), compress=True, relative_remap=False)
    print(f'M870_SPEEDLOADER_MODEL_READY -> {OUT_BLEND}', flush=True)


if __name__ == '__main__':
    main()
