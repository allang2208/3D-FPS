"""Vertical Foregrips Duo (VGR-90S & SVF-4K) Model R2 | Step 4: Assemble 3-LOD 4K PBR Master Blend & Export Clean UE FBXs.
Outputs:
  - <dst>/VerticalGrips_Master.blend (millimeters: SM_VGR90S_LOD{0,1,2} + M_VGR90S_VerticalGrip, SM_SVF4K_LOD{0,1,2} + M_SVF4K_TacticalGrip)
  - <dst>/FBX/SM_VGR90S_LOD{0,1,2}.fbx (UE 5.8 ready meter-scale FBX + MikkTSpace tangents)
  - <dst>/FBX/SM_SVF4K_LOD{0,1,2}.fbx  (UE 5.8 ready meter-scale FBX + MikkTSpace tangents)
  - <work>/master_summary.json
"""
from pathlib import Path
import json, sys
import bpy, bmesh, numpy as np

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
from vg_tangents import new_mesh

def make_pbr_mat(name, tex_dir, prefix):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    bsdf = t.nodes['Principled BSDF']
    uvn = t.nodes.new('ShaderNodeUVMap'); uvn.uv_map = 'UV0_PBR'

    def tex(tag, colorspace='sRGB'):
        p = tex_dir / f'T_{prefix}_{tag}_4K.png'
        img = bpy.data.images.load(str(p), check_existing=True)
        img.colorspace_settings.name = colorspace
        n = t.nodes.new('ShaderNodeTexImage')
        n.image = img
        t.links.new(uvn.outputs['UV'], n.inputs['Vector'])
        return n

    bc = tex('BaseColor', 'sRGB')
    orm = tex('ORM', 'Non-Color')
    sep = t.nodes.new('ShaderNodeSeparateColor')
    t.links.new(orm.outputs['Color'], sep.inputs['Color'])

    mix = t.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
    mix.inputs['Factor'].default_value = 0.35
    t.links.new(bc.outputs['Color'], mix.inputs[6])
    t.links.new(sep.outputs['Red'], mix.inputs[7])
    t.links.new(mix.outputs[2], bsdf.inputs['Base Color'])

    t.links.new(sep.outputs['Green'], bsdf.inputs['Roughness'])
    t.links.new(sep.outputs['Blue'], bsdf.inputs['Metallic'])

    nrm = tex('NormalGL', 'Non-Color')
    nmap = t.nodes.new('ShaderNodeNormalMap')
    nmap.uv_map = 'UV0_PBR'
    t.links.new(nrm.outputs['Color'], nmap.inputs['Color'])
    t.links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])
    return m

def extract_slot(d, uv, slot_id):
    mask = (d['s'] == slot_id)
    f_sub = d['f'][mask]
    n_sub = d['n'][mask]
    uv_sub = uv[mask]
    uniq, inv = np.unique(f_sub.ravel(), return_inverse=True)
    p_sub = d['p'][uniq]
    f_remapped = inv.reshape(-1, 3).astype(np.int32)
    return p_sub, f_remapped, n_sub, uv_sub

def make_decimated_lod(src_ob, name, ratio, col):
    ob = src_ob.copy()
    ob.data = src_ob.data.copy()
    ob.name = name
    col.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    if ob.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    dec = ob.modifiers.new('Decimate', 'DECIMATE')
    dec.ratio = ratio
    dec.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=dec.name)
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.dissolve_degenerate(bm, edges=list(bm.edges), dist=1e-4)
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > 0.70:
            e.smooth = False
    bm.to_mesh(ob.data); bm.free()
    for poly in ob.data.polygons:
        poly.use_smooth = True
    w = ob.modifiers.new('WN', 'WEIGHTED_NORMAL')
    w.keep_sharp = True
    bpy.ops.object.modifier_apply(modifier=w.name)
    ob.data.update()
    return ob

def check_winding(ob):
    me = ob.data; me.update()
    nv, np_ = len(me.vertices), len(me.polygons)
    p = np.empty(nv * 3, dtype='f'); me.vertices.foreach_get('co', p); p = p.reshape(-1, 3)
    f = np.empty(np_ * 3, dtype='i'); me.polygons.foreach_get('vertices', f); f = f.reshape(-1, 3)
    n = np.empty(np_ * 9, dtype='f'); me.corner_normals.foreach_get('vector', n); n = n.reshape(-1, 3, 3)
    gn = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
    al = float((np.sum(gn * n.mean(axis=1), axis=1) > 0).mean())
    # Also verify NO connected shell has inverted outward normals (e.g. open-cylinder Exact Boolean flip)!
    bm = bmesh.new(); bm.from_mesh(me)
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    vis = set()
    for v in bm.verts:
        if v.index in vis: continue
        st = [v]; comp = []; vis.add(v.index)
        while st:
            cur = st.pop(); comp.append(cur)
            for e in cur.link_edges:
                nb = e.other_vert(cur)
                if nb.index not in vis: vis.add(nb.index); st.append(nb)
        if len(comp) < 20: continue
        cset = {x.index for x in comp}
        xs = [x.co.x for x in comp]; ys = [x.co.y for x in comp]; zs = [x.co.z for x in comp]
        cx, cy, cz = sum(xs)/len(xs), sum(ys)/len(ys), sum(zs)/len(zs)
        out_n = 0; tot_f = 0
        for fc in bm.faces:
            if fc.verts[0].index in cset:
                tot_f += 1; c = fc.calc_center_median()
                if (c.x-cx)*fc.normal.x + (c.y-cy)*fc.normal.y + (c.z-cz)*fc.normal.z > 0: out_n += 1
        if out_n / max(1, tot_f) < 0.45:
            bm.free()
            raise RuntimeError(f'Inside-out shell on {ob.name}: verts={len(comp)} Z=[{min(zs):.1f},{max(zs):.1f}] out={out_n}/{tot_f}')
    bm.free()
    return al

def export_ue_fbx(ob, mesh_name, mat, fbx_path, main_sc):
    me = ob.data; me.update()
    nv, np_ = len(me.vertices), len(me.polygons)
    pv = np.empty(nv * 3, dtype='f'); me.vertices.foreach_get('co', pv); pv = pv.reshape(-1, 3) * 0.001
    fv = np.empty(np_ * 3, dtype='i'); me.polygons.foreach_get('vertices', fv); fv = fv.reshape(-1, 3)
    nv_n = np.empty(np_ * 9, dtype='f'); me.corner_normals.foreach_get('vector', nv_n); nv_n = nv_n.reshape(-1, 3, 3)
    uvv = np.empty(np_ * 6, dtype='f'); me.uv_layers['UV0_PBR'].data.foreach_get('uv', uvv); uvv = uvv.reshape(-1, 3, 2)

    tmp_sc = bpy.data.scenes.new(f'FBX_{mesh_name}')
    tmp_sc.unit_settings.system = 'METRIC'
    tmp_sc.unit_settings.scale_length = 1.0
    bpy.context.window.scene = tmp_sc
    me_e = new_mesh(mesh_name, pv, fv, nv_n, uvv)
    me_e.materials.append(mat)
    ob_e = bpy.data.objects.new(mesh_name, me_e)
    tmp_sc.collection.objects.link(ob_e)
    bpy.ops.object.select_all(action='DESELECT')
    ob_e.select_set(True)
    bpy.context.view_layer.objects.active = ob_e
    res = bpy.ops.export_scene.fbx(
        filepath=str(fbx_path), use_selection=True, object_types={'MESH'},
        axis_forward='-Y', axis_up='Z', add_leaf_bones=False, bake_anim=False,
        mesh_smooth_type='FACE', use_tspace=True, path_mode='RELATIVE', embed_textures=False,
    )
    if 'FINISHED' not in res:
        raise RuntimeError(f'FBX export failed: {fbx_path}')
    bpy.context.window.scene = main_sc
    bpy.data.scenes.remove(tmp_sc)
    bpy.data.meshes.remove(me_e)

if __name__ == '__main__':
    dst, work = (Path(p).resolve() for p in sys.argv[sys.argv.index('--') + 1:][:2])
    tex_dir = dst / 'Textures'
    fbx_dir = dst / 'FBX'
    fbx_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 0.001
    sc.unit_settings.length_unit = 'MILLIMETERS'

    d = np.load(work / 'low.npz')
    uv = np.load(work / 'uv.npy')

    specs = [
        (0, 'vgr90s', 'SM_VGR90S', 'M_VGR90S_VerticalGrip', 'VGR90S_VerticalGrip', 'VGR90S_Master'),
        (1, 'svf4k',  'SM_SVF4K',  'M_SVF4K_TacticalGrip',  'SVF4K_TacticalGrip',  'SVF4K_Master'),
    ]

    summary = {}
    export_queue = []

    for slot_id, key, sm_prefix, mat_name, tex_prefix, col_name in specs:
        mat = make_pbr_mat(mat_name, tex_dir, tex_prefix)
        col = bpy.data.collections.new(col_name)
        sc.collection.children.link(col)

        p_s, f_s, n_s, uv_s = extract_slot(d, uv, slot_id)
        me0 = new_mesh(f'{sm_prefix}_LOD0', p_s, f_s, n_s, uv_s)
        me0.materials.append(mat)
        ob0 = bpy.data.objects.new(f'{sm_prefix}_LOD0', me0)
        col.objects.link(ob0)

        ob1 = make_decimated_lod(ob0, f'{sm_prefix}_LOD1', 0.45, col)
        ob2 = make_decimated_lod(ob0, f'{sm_prefix}_LOD2', 0.24, col)

        aligned = [round(check_winding(o), 4) for o in (ob0, ob1, ob2)]
        for idx, al in enumerate(aligned):
            if al < 0.98:
                raise RuntimeError(f'Inverted winding on {sm_prefix}_LOD{idx}: aligned={al}')

        ob1.hide_viewport = ob1.hide_render = True
        ob2.hide_viewport = ob2.hide_render = True

        summary[key] = {
            'asset': sm_prefix,
            'material': mat_name,
            'lod0_tris': len(ob0.data.polygons),
            'lod1_tris': len(ob1.data.polygons),
            'lod2_tris': len(ob2.data.polygons),
            'winding_aligned': aligned,
            'min_mm': np.round(p_s.min(0), 3).tolist(),
            'max_mm': np.round(p_s.max(0), 3).tolist(),
            'size_mm': np.round(p_s.max(0) - p_s.min(0), 3).tolist(),
        }
        for j, ob in enumerate((ob0, ob1, ob2)):
            export_queue.append((ob, f'{sm_prefix}_LOD{j}', mat, fbx_dir / f'{sm_prefix}_LOD{j}.fbx'))

    bpy.ops.wm.save_as_mainfile(filepath=str(dst / 'VerticalGrips_Master.blend'))

    for ob, mesh_name, mat, fpath in export_queue:
        export_ue_fbx(ob, mesh_name, mat, fpath, sc)

    (work / 'master_summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    for key, rec in summary.items():
        print(f"VG_MASTER_DONE {rec['asset']} | LOD0={rec['lod0_tris']} LOD1={rec['lod1_tris']} LOD2={rec['lod2_tris']} | aligned={rec['winding_aligned']} | size={rec['size_mm']} mm", flush=True)
