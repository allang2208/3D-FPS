"""HX-10 Model R2 | Step 4: Assemble 4-Slot 4K PBR Master (HX10_Master.blend) & Generate 3-LOD Stock Variants:
  - stock_picatinny_{0,1,2}.npz : Full MIL-STD-1913 Picatinny rail clamp (14 rail configs: 13 rifles/shotguns + HK416)
  - stock_lowplate_{0,1,2}.npz  : Flush Z=0.0 low-profile base for 7 bespoke adapters (AKM, M16A2, ASH12, M1911, G18, PitViper2011, DW715)
Clean 4-slot materials:
  Slot 0: M_HX10_Housing_4K
  Slot 1: M_HX10_Controls_4K
  Slot 2: M_HX10_Lens_AR
  Slot 3: M_HX10_Reticle
"""
import sys, json
from pathlib import Path
import bpy, bmesh, numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
from hx_tangents import new_mesh

args = sys.argv[sys.argv.index('--') + 1:]
dst, work = Path(args[0]).resolve(), Path(args[1]).resolve()
TEX = dst / 'Textures'

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 0.001
scene.unit_settings.length_unit = 'MILLIMETERS'
scene.render.engine = 'CYCLES'
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'

def load_img(fname, colorspace='Non-Color'):
    im = bpy.data.images.load(str(TEX / fname), check_existing=True)
    im.colorspace_settings.name = colorspace
    im.filepath = '//Textures/' + fname
    return im

def make_pbr_mat(name, prefix, has_emissive=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree; t.nodes.clear()
    out = t.nodes.new('ShaderNodeOutputMaterial'); out.location = (520, 0)
    bsdf = t.nodes.new('ShaderNodeBsdfPrincipled'); bsdf.location = (200, 0)
    uv = t.nodes.new('ShaderNodeUVMap'); uv.uv_map = 'UV0_PBR'; uv.location = (-860, 0)

    def tex(tag, cs, loc):
        n = t.nodes.new('ShaderNodeTexImage'); n.location = loc
        n.image = load_img(f'T_HX10_{prefix}_{tag}_4K.png', cs)
        t.links.new(uv.outputs[0], n.inputs[0])
        return n

    bc = tex('BaseColor', 'sRGB', (-460, 320))
    orm = tex('ORM', 'Non-Color', (-460, 40))
    nrm = tex('NormalGL', 'Non-Color', (-460, -260))

    sep = t.nodes.new('ShaderNodeSeparateColor'); sep.location = (-160, 80)
    t.links.new(orm.outputs[0], sep.inputs[0])

    ao_mix = t.nodes.new('ShaderNodeMix'); ao_mix.data_type = 'RGBA'; ao_mix.blend_type = 'MULTIPLY'
    ao_mix.inputs['Factor'].default_value = 0.55; ao_mix.location = (-40, 300)
    t.links.new(bc.outputs[0], ao_mix.inputs['A'])
    t.links.new(sep.outputs[0], ao_mix.inputs['B'])
    t.links.new(ao_mix.outputs['Result'], bsdf.inputs['Base Color'])
    t.links.new(sep.outputs[1], bsdf.inputs['Roughness'])
    t.links.new(sep.outputs[2], bsdf.inputs['Metallic'])

    nmap = t.nodes.new('ShaderNodeNormalMap'); nmap.uv_map = 'UV0_PBR'; nmap.location = (-120, -240)
    t.links.new(nrm.outputs[0], nmap.inputs['Color'])
    t.links.new(nmap.outputs[0], bsdf.inputs['Normal'])

    if has_emissive:
        em = tex('Emissive', 'sRGB', (-460, -540))
        t.links.new(em.outputs[0], bsdf.inputs['Emission Color'])
        bsdf.inputs['Emission Strength'].default_value = 10.0

    t.links.new(bsdf.outputs[0], out.inputs['Surface'])
    return m

def make_lens_mat():
    m = bpy.data.materials.new('M_HX10_Lens_AR')
    m.use_nodes = True
    t = m.node_tree; t.nodes.clear()
    out = t.nodes.new('ShaderNodeOutputMaterial'); out.location = (460, 0)
    mix = t.nodes.new('ShaderNodeMixShader'); mix.location = (220, 0)
    trn = t.nodes.new('ShaderNodeBsdfTransparent'); trn.location = (-120, 120)
    trn.inputs['Color'].default_value = (0.985, 0.997, 0.994, 1.0)
    gls = t.nodes.new('ShaderNodeBsdfGlossy'); gls.location = (-120, -100)
    gls.inputs['Color'].default_value = (0.16, 0.88, 0.78, 1.0)
    gls.inputs['Roughness'].default_value = 0.025
    lw = t.nodes.new('ShaderNodeLayerWeight'); lw.location = (-360, 220)
    lw.inputs['Blend'].default_value = 0.22
    mp = t.nodes.new('ShaderNodeMapRange'); mp.location = (-120, 260)
    mp.inputs['To Min'].default_value = 0.014; mp.inputs['To Max'].default_value = 0.34
    t.links.new(lw.outputs['Facing'], mp.inputs['Value'])
    t.links.new(mp.outputs[0], mix.inputs['Fac'])
    t.links.new(trn.outputs[0], mix.inputs[1])
    t.links.new(gls.outputs[0], mix.inputs[2])
    t.links.new(mix.outputs[0], out.inputs['Surface'])
    return m

def make_reticle_mat():
    """Analytical procedural 65/1 MOA holographic reticle preview in Blender (matches UE M_HX10_Reticle HLSL!)."""
    import math
    S = 512
    yy, xx = np.mgrid[0:S, 0:S].astype('f')
    # Blender image origin is bottom-left: y=0 -> bottom (-1), y=S-1 -> top (+1)!
    px = (xx + 0.5) / S * 2.0 - 1.0
    py = (yy + 0.5) / S * 2.0 - 1.0
    r = np.hypot(px, py)
    ang = np.abs(np.arctan2(np.abs(py), np.abs(px)))

    def smooth(e0, e1, x):
        t = np.clip((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    dot = 1.0 - smooth(0.028, 0.044, r)
    r_ring = 8.8 / 11.5
    ring_band = 1.0 - smooth(0.014, 0.026, np.abs(r - r_ring))
    gap_mask = smooth(math.radians(7.0), math.radians(9.5), ang) * smooth(math.radians(7.0), math.radians(9.5), math.pi * 0.5 - ang)
    ring = ring_band * gap_mask
    hw_t = 0.22 / 11.5
    t_in = (8.8 - 2.2) / 11.5
    t_out = (8.8 + 0.9) / 11.5
    tick_v = (1.0 - smooth(hw_t * 0.7, hw_t * 1.3, np.abs(px))) * smooth(t_in - 0.01, t_in + 0.01, np.abs(py)) * (1.0 - smooth(t_out - 0.01, t_out + 0.01, np.abs(py)))
    tick_h = (1.0 - smooth(hw_t * 0.7, hw_t * 1.3, np.abs(py))) * smooth(t_in - 0.01, t_in + 0.01, np.abs(px)) * (1.0 - smooth(t_out - 0.01, t_out + 0.01, np.abs(px)))
    d_cqb = np.hypot(px, py + (8.8 - 3.3) / 11.5)
    cqb_dot = 1.0 - smooth(0.019, 0.032, d_cqb)

    core = np.clip(np.maximum.reduce([dot, ring, tick_v, tick_h, cqb_dot]), 0.0, 1.0)
    # Soft optical halo via analytical smooth radial falloff
    halo_dot = np.clip(1.0 - smooth(0.03, 0.14, r), 0.0, 1.0) ** 2.6
    halo_ring = (np.clip(1.0 - smooth(0.015, 0.085, np.abs(r - r_ring)), 0.0, 1.0) ** 2.6) * gap_mask
    alpha = np.clip(core + 0.50 * np.maximum(halo_dot, halo_ring), 0.0, 1.0)
    rgba = np.zeros((S, S, 4), dtype='f')
    rgba[:, :, 0] = 1.0
    rgba[:, :, 1] = 0.02 * core
    rgba[:, :, 2] = 0.01 * core
    rgba[:, :, 3] = alpha

    ret_png = TEX / 'T_HX10_ReticlePreview_1K.png'
    im = bpy.data.images.new('T_HX10_ReticlePreview_1K.png', width=S, height=S, alpha=True)
    im.pixels.foreach_set(rgba.ravel())
    im.filepath_raw = str(ret_png)
    im.file_format = 'PNG'
    im.save()
    im.filepath = '//Textures/T_HX10_ReticlePreview_1K.png'

    m = bpy.data.materials.new('M_HX10_Reticle')
    m.use_nodes = True
    t = m.node_tree; t.nodes.clear()
    out = t.nodes.new('ShaderNodeOutputMaterial'); out.location = (620, 0)
    mix_s = t.nodes.new('ShaderNodeMixShader'); mix_s.location = (400, 0)
    trn = t.nodes.new('ShaderNodeBsdfTransparent'); trn.location = (160, 140)
    emi = t.nodes.new('ShaderNodeEmission'); emi.location = (160, -80)
    emi.inputs['Color'].default_value = (1.0, 0.003, 0.002, 1.0)
    emi.inputs['Strength'].default_value = 5.2
    uv = t.nodes.new('ShaderNodeUVMap'); uv.uv_map = 'UV0_PBR'; uv.location = (-460, 0)
    tex = t.nodes.new('ShaderNodeTexImage'); tex.location = (-200, 0)
    tex.image = im
    t.links.new(uv.outputs[0], tex.inputs[0])
    t.links.new(tex.outputs['Alpha'], mix_s.inputs['Fac'])
    t.links.new(trn.outputs[0], mix_s.inputs[1])
    t.links.new(emi.outputs[0], mix_s.inputs[2])
    t.links.new(mix_s.outputs[0], out.inputs['Surface'])
    return m

m_housing  = make_pbr_mat('M_HX10_Housing_4K',  'Housing',  False)
m_controls = make_pbr_mat('M_HX10_Controls_4K', 'Controls', True)
m_lens     = make_lens_mat()
m_reticle  = make_reticle_mat()
MATS_4 = [m_housing, m_controls, m_lens, m_reticle]

L = dict(np.load(work / 'low.npz'))
UV = np.load(work / 'uv.npy')
meta = json.loads((work / 'low.json').read_text(encoding='utf-8'))

def extract_subset(keep_tri_mask):
    f_sub = L['f'][keep_tri_mask]
    n_sub = L['n'][keep_tri_mask]
    uv_sub = UV[keep_tri_mask]
    s_sub = L['s'][keep_tri_mask]
    uniq, inv = np.unique(f_sub.ravel(), return_inverse=True)
    p_sub = L['p'][uniq]
    f_re = inv.reshape(-1, 3).astype('i')
    return p_sub, f_re, n_sub, uv_sub, s_sub

def make_lods(label_prefix, keep_mask, col_parent):
    p0, f0, n0, uv0, s0 = extract_subset(keep_mask)
    np.savez(work / f'stock_{label_prefix}_0.npz', p=p0, f=f0, n=n0, uv=uv0, s=s0)

    me0 = new_mesh(f'HX10_{label_prefix}_LOD0', p0, f0, n0, uv0, s0)
    for m in MATS_4:
        me0.materials.append(m)
    ob0 = bpy.data.objects.new(f'HX10_{label_prefix}_LOD0', me0)
    col_parent.objects.link(ob0)

    lod_tris = [len(f0)]
    for lod_idx, ratio in ((1, 0.45), (2, 0.24)):
        me_copy = me0.copy()
        me_copy.name = f'HX10_{label_prefix}_LOD{lod_idx}'
        ob_c = bpy.data.objects.new(me_copy.name, me_copy)
        col_parent.objects.link(ob_c)
        vg = ob_c.vertex_groups.new(name='DecimateMask')
        prot_verts = set()
        for poly in me_copy.polygons:
            if poly.material_index in (2, 3):
                for vi in poly.vertices:
                    prot_verts.add(vi)
        dec_verts = [v.index for v in me_copy.vertices if v.index not in prot_verts]
        vg.add(dec_verts, 1.0, 'REPLACE')
        mod = ob_c.modifiers.new('Dec', 'DECIMATE')
        mod.decimate_type = 'COLLAPSE'
        mod.ratio = ratio
        mod.vertex_group = 'DecimateMask'
        mod.use_collapse_triangulate = True
        mod.delimit = {'MATERIAL', 'UV', 'SEAM'}
        deps = bpy.context.evaluated_depsgraph_get()
        eo = ob_c.evaluated_get(deps)
        me_eval = eo.to_mesh()
        bm = bmesh.new(); bm.from_mesh(me_eval)
        bmesh.ops.triangulate(bm, faces=list(bm.faces))
        bm.to_mesh(me_eval); bm.free()

        p_e = np.array([v.co for v in me_eval.vertices], dtype='f')
        f_e = np.empty((len(me_eval.polygons), 3), dtype='i')
        me_eval.polygons.foreach_get('vertices', f_e.ravel())
        s_e = np.empty(len(me_eval.polygons), dtype=np.uint8)
        me_eval.polygons.foreach_get('material_index', s_e)
        ln_e = np.empty(len(me_eval.loops) * 3, dtype='f')
        me_eval.corner_normals.foreach_get('vector', ln_e)
        ln_e = ln_e.reshape(-1, 3, 3)
        uv_l = me_eval.uv_layers.active
        uv_e = np.empty(len(me_eval.loops) * 2, dtype='f')
        uv_l.data.foreach_get('uv', uv_e)
        uv_e = uv_e.reshape(-1, 3, 2)
        eo.to_mesh_clear()

        np.savez(work / f'stock_{label_prefix}_{lod_idx}.npz', p=p_e, f=f_e, n=ln_e, uv=uv_e, s=s_e)
        lod_tris.append(len(f_e))

        me_final = new_mesh(f'HX10_{label_prefix}_LOD{lod_idx}', p_e, f_e, ln_e, uv_e, s_e)
        for m in MATS_4:
            me_final.materials.append(m)
        ob_c.modifiers.clear()
        ob_c.data = me_final
        bpy.data.meshes.remove(me_copy)
        ob_c.hide_viewport = ob_c.hide_render = True
    print(f'HX10 STOCK {label_prefix:10s}: LOD0={lod_tris[0]}  LOD1={lod_tris[1]}  LOD2={lod_tris[2]}', flush=True)
    return ob0, lod_tris

c_parts = bpy.data.collections.new('01  HX-10  |  PBR 4K Parts')
scene.collection.children.link(c_parts)
for oi_idx, rec in enumerate(meta):
    mask = (L['i'] == oi_idx)
    if not mask.any():
        continue
    pp, ff, nn, uvv, ss = extract_subset(mask)
    me = new_mesh(rec['name'], pp, ff, nn, uvv, ss)
    for m in MATS_4:
        me.materials.append(m)
    ob = bpy.data.objects.new(rec['name'], me)
    c_parts.objects.link(ob)

for sname, loc in [('SOCKET_SightRear', (6.53782, 0.0, 51.75324)),
                   ('SOCKET_SightFront', (-93.46218, 0.0, 51.75324)),
                   ('SOCKET_SightUp', (6.53782, 0.0, 61.75324)),
                   ('SOCKET_AimCenter', (6.53782, 0.0, 51.75324))]:
    em = bpy.data.objects.new(sname, None)
    c_parts.objects.link(em)
    em.location = Vector(loc)
    em.empty_display_type = 'PLAIN_AXES'
    em.empty_display_size = 3.0

c_pic = bpy.data.collections.new('02  HX-10  |  Picatinny LOD0-2')
scene.collection.children.link(c_pic)
c_low = bpy.data.collections.new('03  HX-10  |  LowPlate LOD0-2')
scene.collection.children.link(c_low)

rail_oids = {idx for idx, rec in enumerate(meta) if rec.get('rail_only', 0) == 1}
keep_all = np.ones(len(L['f']), dtype=bool)
keep_low = np.array([int(oi) not in rail_oids for oi in L['i']], dtype=bool)

ob_pic0, tris_pic = make_lods('picatinny', keep_all, c_pic)
ob_low0, tris_low = make_lods('lowplate',  keep_low, c_low)
c_pic.hide_viewport = c_pic.hide_render = True
c_low.hide_viewport = c_low.hide_render = True

(work / 'master_summary.json').write_text(json.dumps({
    'picatinny_lods': tris_pic,
    'lowplate_lods': tris_low,
    'materials': ['M_HX10_Housing_4K', 'M_HX10_Controls_4K', 'M_HX10_Lens_AR', 'M_HX10_Reticle'],
    'sight_rear_ue_cm': [-0.65378, 0.0, 5.17532],
    'sight_front_ue_cm': [9.34622, 0.0, 5.17532],
}, indent=2), encoding='utf-8')

bpy.ops.wm.save_as_mainfile(filepath=str(dst / 'HX10_Master.blend'), relative_remap=False)
print('HX10_MASTER_DONE', flush=True)
