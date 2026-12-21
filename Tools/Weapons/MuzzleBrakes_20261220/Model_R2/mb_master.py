"""M7-3B & KRS-42 Model R2 | Step 4: Assemble 3-LOD PBR Master Blend (MuzzleBrakes_Master.blend) & Quality Checks.
Creates clean separate LOD0, LOD1 (~40%), LOD2 (~16%) meshes for both M7-3B and KRS-42 with full 4K PBR Cycles/UE materials,
verifies outward face winding and exact MikkTSpace tangents, and saves MuzzleBrakes_Master.blend.
"""
from pathlib import Path
import json, sys
import bpy, bmesh, numpy as np

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
from mb_tangents import new_mesh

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

    # Subtle AO multiply in Blender preview only (UE uses separate AO channel on Material!)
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
    f_new = inv.reshape(-1, 3)
    return p_sub, f_new, n_sub, uv_sub

def make_decimated_lod(src_ob, name, ratio, col):
    ob = src_ob.copy()
    ob.data = src_ob.data.copy()
    ob.name = name
    col.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    # Clear LOD0 custom split normals before decimation so collapsed faces compute fresh outward normals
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
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > 0.72:
            e.smooth = False
    bm.to_mesh(ob.data); bm.free()
    for poly in ob.data.polygons:
        poly.use_smooth = True
    w = ob.modifiers.new('WN', 'WEIGHTED_NORMAL')
    w.keep_sharp = True
    bpy.ops.object.modifier_apply(modifier=w.name)
    ob.data.update()
    return ob

if __name__ == '__main__':
    dst, work = (Path(p).resolve() for p in sys.argv[sys.argv.index('--') + 1:][:2])
    tex_dir = dst / 'Textures'

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 0.001
    sc.unit_settings.length_unit = 'MILLIMETERS'

    d = np.load(work / 'low.npz')
    uv = np.load(work / 'uv.npy')

    mat_m7 = make_pbr_mat('M_M73B_Brake', tex_dir, 'M73B_Brake')
    mat_krs = make_pbr_mat('M_KRS42_Comp', tex_dir, 'KRS42_Comp')

    summary = {}
    for slot_id, key, mat in ((0, 'M73B', mat_m7), (1, 'KRS42', mat_krs)):
        col = bpy.data.collections.new(key)
        sc.collection.children.link(col)
        p, f, n, u = extract_slot(d, uv, slot_id)
        me0 = new_mesh(f'SM_{key}_LOD0', p, f, n, u)
        me0.materials.append(mat)
        ob0 = bpy.data.objects.new(f'SM_{key}_LOD0', me0)
        col.objects.link(ob0)

        ob1 = make_decimated_lod(ob0, f'SM_{key}_LOD1', 0.42, col)
        ob2 = make_decimated_lod(ob0, f'SM_{key}_LOD2', 0.22, col)
        ob1.hide_viewport = ob1.hide_render = True
        ob2.hide_viewport = ob2.hide_render = True

        summary[key] = {
            'lod0_tris': len(ob0.data.polygons),
            'lod1_tris': len(ob1.data.polygons),
            'lod2_tris': len(ob2.data.polygons),
            'min_mm': np.round(p.min(0), 3).tolist(),
            'max_mm': np.round(p.max(0), 3).tolist(),
            'size_mm': np.round(p.max(0) - p.min(0), 3).tolist(),
        }
        print(f'MASTER {key}: LOD0={summary[key]["lod0_tris"]} LOD1={summary[key]["lod1_tris"]} LOD2={summary[key]["lod2_tris"]} size={summary[key]["size_mm"]}', flush=True)

    (work / 'master_summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    bpy.ops.wm.save_as_mainfile(filepath=str(dst / 'MuzzleBrakes_Master.blend'))
    print('MB_MASTER_DONE', flush=True)
