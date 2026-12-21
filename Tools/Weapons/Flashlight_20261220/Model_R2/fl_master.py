"""FL-01 Model R2 | Step 4: Assemble FL01_Master.blend (Editable 4K PBR parts + 3 Multi-Slot LODs + High Archive)
and save authored gun-space stock0/1/2.npz for 20-weapon rail fitting.
Run in Blender 5.1 background:
  blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
    --python Tools/Weapons/Flashlight_20261220/Model_R2/fl_master.py -- <dst-dir> <work-dir>
"""
from pathlib import Path
import sys, bpy, json, numpy as np
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
from fl_tangents import new_mesh

args = sys.argv[sys.argv.index('--') + 1:]
dst, work = Path(args[0]).resolve(), Path(args[1]).resolve()
TEX = dst / 'Textures'

low = dict(np.load(work / 'low.npz'))
low['uv'] = np.load(work / 'uv.npy')
tags = json.loads((work / 'low.json').read_text(encoding='utf-8'))
dens = json.loads((work / 'density.json').read_text(encoding='utf-8'))
high_tris = int(len(np.load(work / 'high.npz')['f']))

CX = 60.50  # Canonical Emitter offset in presentation frame (-60.50 mm)

def reset_scene():
    global scene
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = 'MILLIMETERS'
    scene.render.engine = 'CYCLES'
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene['Artwork'] = 'FPSGAME   •   FL-01 Tactical Light   /   Model R2'
    scene['Textures'] = '3-Slot Multi-UV 4K PBR: Housing 4K + Optics 4K (+Emissive) + Lens AR Glass. MikkTSpace GL (+Y) in Blender; DX (-Y) supplied for UE5.'
    scene['Status'] = 'Blender Master & FBX Production. No UE import.'

def group(label, parent=None, hide=False):
    col = bpy.data.collections.new(label)
    (parent or scene.collection).children.link(col)
    col.hide_render = hide
    col.hide_viewport = hide
    return col

def add_obj(label, me, col, mats=None):
    ob = bpy.data.objects.new(label, me)
    col.objects.link(ob)
    if mats:
        for m in (mats if isinstance(mats, (list, tuple)) else [mats]):
            me.materials.append(m)
    return ob

def marker(label, pos_mm, col, owner=None):
    ob = add_obj(label, None, col)
    ob.parent = owner
    ob.location = Vector(pos_mm) * 0.001
    ob.empty_display_type = 'PLAIN_AXES'
    ob.empty_display_size = 0.0025
    return ob

def make_housing_material(polymer=False):
    name = 'M_FL01_Housing_Polymer715_4K' if polymer else 'M_FL01_Housing_4K'
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.diffuse_color = (0.032, 0.037, 0.042, 1.0)
    m.use_nodes = True
    t = m.node_tree; t.nodes.clear()
    def nd(ty, lb, x, y):
        a = t.nodes.new(ty); a.name = lb; a.label = lb; a.location = (x, y); return a
    wire = t.links.new
    p = nd('ShaderNodeBsdfPrincipled', 'FL-01 Housing 4K PBR', 460, 520); p.width = 270
    out = nd('ShaderNodeOutputMaterial', 'Surface', 860, 520); wire(p.outputs[0], out.inputs[0])
    uv = nd('ShaderNodeUVMap', 'UV0_PBR', -1320, 220); uv.uv_map = 'UV0_PBR'

    def img(tag, x, y, is_srgb=False):
        a = nd('ShaderNodeTexImage', tag, x, y); a.width = 230
        a.image = bpy.data.images.load(str(TEX / f'T_FL01_Housing_{tag}_4K.png'), check_existing=True)
        a.image.colorspace_settings.name = 'sRGB' if is_srgb else 'Non-Color'
        a.extension = 'EXTEND'; a.interpolation = 'Linear'
        wire(uv.outputs[0], a.inputs[0])
        return a.outputs[0]

    bc = img('BaseColor', -950, 820, True)
    orm = img('ORM', -950, 480, False)
    sep = nd('ShaderNodeSeparateColor', 'AO / Roughness / Metallic', -620, 490)
    wire(orm, sep.inputs[0])

    ao_mix = nd('ShaderNodeMix', 'AO Cavity Multiply', -80, 790)
    ao_mix.data_type = 'RGBA'; ao_mix.blend_type = 'MULTIPLY'
    ao_mix.inputs['Factor'].default_value = 0.22
    wire(bc, ao_mix.inputs['A']); wire(sep.outputs[0], ao_mix.inputs['B'])
    wire(ao_mix.outputs['Result'], p.inputs['Base Color'])

    r_out, m_out = sep.outputs[1], sep.outputs[2]
    if polymer:
        sm = img('ShellMask', -950, -340, False)
        def mix_val(lb, orig, tgt, y):
            mx = nd('ShaderNodeMix', lb, -80, y); mx.data_type = 'FLOAT'
            wire(sm, mx.inputs['Factor']); wire(orig, mx.inputs['A']); mx.inputs['B'].default_value = tgt
            return mx.outputs['Result']
        m_out = mix_val('715 Polymer Metal', m_out, 0.0, 520)
        r_out = mix_val('715 Polymer Rough', r_out, 0.56, 300)

    wire(r_out, p.inputs['Roughness'])
    wire(m_out, p.inputs['Metallic'])

    nrm = nd('ShaderNodeNormalMap', 'MikkTSpace +Y', -80, 40)
    nrm.uv_map = 'UV0_PBR'
    wire(img('NormalGL', -950, 120, False), nrm.inputs['Color'])
    wire(nrm.outputs[0], p.inputs['Normal'])
    p.inputs['Coat Weight'].default_value = 0.06
    p.inputs['Coat Roughness'].default_value = 0.14
    return m

def make_optics_material():
    name = 'M_FL01_Optics_4K'
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.diffuse_color = (0.78, 0.82, 0.86, 1.0)
    m.use_nodes = True
    t = m.node_tree; t.nodes.clear()
    def nd(ty, lb, x, y):
        a = t.nodes.new(ty); a.name = lb; a.label = lb; a.location = (x, y); return a
    wire = t.links.new
    p = nd('ShaderNodeBsdfPrincipled', 'FL-01 Optics 4K PBR', 460, 520); p.width = 270
    out = nd('ShaderNodeOutputMaterial', 'Surface', 860, 520); wire(p.outputs[0], out.inputs[0])
    uv = nd('ShaderNodeUVMap', 'UV0_PBR', -1320, 220); uv.uv_map = 'UV0_PBR'

    def img(tag, x, y, is_srgb=False):
        a = nd('ShaderNodeTexImage', tag, x, y); a.width = 230
        a.image = bpy.data.images.load(str(TEX / f'T_FL01_Optics_{tag}_4K.png'), check_existing=True)
        a.image.colorspace_settings.name = 'sRGB' if is_srgb else 'Non-Color'
        a.extension = 'EXTEND'; a.interpolation = 'Linear'
        wire(uv.outputs[0], a.inputs[0])
        return a.outputs[0]

    bc = img('BaseColor', -950, 820, True)
    orm = img('ORM', -950, 480, False)
    sep = nd('ShaderNodeSeparateColor', 'AO / Roughness / Metallic', -620, 490)
    wire(orm, sep.inputs[0])

    ao_mix = nd('ShaderNodeMix', 'AO Cavity Multiply', -80, 790)
    ao_mix.data_type = 'RGBA'; ao_mix.blend_type = 'MULTIPLY'
    ao_mix.inputs['Factor'].default_value = 0.14
    wire(bc, ao_mix.inputs['A']); wire(sep.outputs[0], ao_mix.inputs['B'])
    wire(ao_mix.outputs['Result'], p.inputs['Base Color'])
    wire(sep.outputs[1], p.inputs['Roughness'])
    wire(sep.outputs[2], p.inputs['Metallic'])

    nrm = nd('ShaderNodeNormalMap', 'MikkTSpace +Y', -80, 120)
    nrm.uv_map = 'UV0_PBR'
    wire(img('NormalGL', -950, 120, False), nrm.inputs['Color'])
    wire(nrm.outputs[0], p.inputs['Normal'])

    wire(img('Emissive', -950, -220, True), p.inputs['Emission Color'])
    p.inputs['Emission Strength'].default_value = 12.0

    # Mirror clearcoat on smooth reflector (<0.12 roughness)
    is_mir = nd('ShaderNodeMath', 'Mirror Mask', -260, -180); is_mir.operation = 'LESS_THAN'; is_mir.inputs[1].default_value = 0.12
    wire(sep.outputs[1], is_mir.inputs[0])
    coat_w = nd('ShaderNodeMath', 'Mirror Coat', 80, -180); coat_w.operation = 'MULTIPLY'; coat_w.inputs[1].default_value = 0.35
    wire(is_mir.outputs[0], coat_w.inputs[0]); wire(coat_w.outputs[0], p.inputs['Coat Weight'])
    p.inputs['Coat Roughness'].default_value = 0.06
    return m

def make_lens_material():
    name = 'M_FL01_Lens_AR'
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.diffuse_color = (0.45, 0.78, 1.0, 0.25)
    m.use_nodes = True
    t = m.node_tree; t.nodes.clear()
    def nd(ty, lb, x, y):
        a = t.nodes.new(ty); a.name = lb; a.label = lb; a.location = (x, y); return a
    wire = t.links.new
    out = nd('ShaderNodeOutputMaterial', 'Surface', 640, 0)
    mix = nd('ShaderNodeMixShader', 'AR Glass Mix', 360, 0)
    trn = nd('ShaderNodeBsdfTransparent', 'Crystal Transmission', 40, 140)
    trn.inputs['Color'].default_value = (0.96, 0.98, 1.0, 1.0)
    gls = nd('ShaderNodeBsdfGlossy', 'AR Cyan Reflection', 40, -120)
    gls.inputs['Color'].default_value = (0.42, 0.78, 1.0, 1.0)

    uv = nd('ShaderNodeUVMap', 'UV0_PBR', -960, -140); uv.uv_map = 'UV0_PBR'
    r_tex = nd('ShaderNodeTexImage', 'Lens Roughness', -620, -40)
    r_tex.image = bpy.data.images.load(str(TEX / 'T_FL01_Lens_Roughness_4K.png'), check_existing=True)
    r_tex.image.colorspace_settings.name = 'Non-Color'
    wire(uv.outputs[0], r_tex.inputs[0]); wire(r_tex.outputs[0], gls.inputs['Roughness'])

    n_tex = nd('ShaderNodeTexImage', 'Lens NormalGL', -620, -320)
    n_tex.image = bpy.data.images.load(str(TEX / 'T_FL01_Lens_NormalGL_4K.png'), check_existing=True)
    n_tex.image.colorspace_settings.name = 'Non-Color'
    nrm = nd('ShaderNodeNormalMap', 'Lens Normal', -260, -280); nrm.uv_map = 'UV0_PBR'
    wire(uv.outputs[0], n_tex.inputs[0]); wire(n_tex.outputs[0], nrm.inputs['Color']); wire(nrm.outputs[0], gls.inputs['Normal'])

    lw = nd('ShaderNodeLayerWeight', 'AR Fresnel', -260, 260); lw.inputs['Blend'].default_value = 0.14
    mr = nd('ShaderNodeMapRange', 'AR Strength', 40, 280)
    mr.inputs['To Min'].default_value = 0.04; mr.inputs['To Max'].default_value = 0.28
    wire(lw.outputs['Facing'], mr.inputs['Value'])
    wire(mr.outputs[0], mix.inputs['Fac'])
    wire(trn.outputs[0], mix.inputs[1])
    wire(gls.outputs[0], mix.inputs[2])
    wire(mix.outputs[0], out.inputs['Surface'])
    return m

def pack_geo(p, f, n, uv, s):
    return {'p': p, 'f': f, 'n': n, 'uv': uv, 's': s}

def fragment(data, mask):
    ids, inv = np.unique(data['f'][mask].flatten(), return_inverse=True)
    return pack_geo(data['p'][ids], inv.reshape(-1, 3), data['n'][mask], data['uv'][mask], data['s'][mask])

def combine_geos(geos):
    P_l, F_l, N_l, U_l, S_l = [], [], [], [], []
    off = 0
    for g in geos:
        if len(g['f']) == 0:
            continue
        P_l.append(g['p']); F_l.append(g['f'] + off); N_l.append(g['n']); U_l.append(g['uv']); S_l.append(g['s'])
        off += len(g['p'])
    return pack_geo(np.vstack(P_l), np.vstack(F_l), np.vstack(N_l), np.vstack(U_l), np.concatenate(S_l))

def decimate_slot(g, ratio, slot_id):
    if ratio >= 0.999 or len(g['f']) < 24:
        return g
    me = new_mesh('Dec_tmp', g['p'], g['f'], g['n'], g['uv'])
    ob = add_obj('Dec_tmp', me, scene.collection)
    mod = ob.modifiers.new('LOD', 'DECIMATE')
    mod.ratio = ratio; mod.use_collapse_triangulate = True
    bpy.context.view_layer.update()
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    geo = ev.to_mesh()
    geo.calc_loop_triangles()
    nv = len(geo.vertices); nt = len(geo.loop_triangles)
    p = np.empty(nv * 3, 'f'); geo.vertices.foreach_get('co', p)
    f = np.empty(nt * 3, 'i'); geo.loop_triangles.foreach_get('vertices', f)
    idx = np.empty(nt * 3, 'i'); geo.loop_triangles.foreach_get('loops', idx)
    n = np.empty(len(geo.loops) * 3, 'f'); geo.corner_normals.foreach_get('vector', n)
    uv = np.empty(len(geo.loops) * 2, 'f'); geo.uv_layers.active.data.foreach_get('uv', uv)
    ev.to_mesh_clear()
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me)
    return pack_geo(
        p.reshape(-1, 3),
        f.reshape(-1, 3),
        n.reshape(-1, 3)[idx].reshape(-1, 3, 3),
        uv.reshape(-1, 2)[idx].reshape(-1, 3, 2),
        np.full(nt, slot_id, dtype=np.uint8),
    )

def build_lods(base_low):
    # Preserve rail-clamp silhouette & optical core cleanly while decimating per material slot
    ratios = [
        {0: 1.00, 1: 1.00, 2: 1.00},
        {0: 0.42, 1: 0.50, 2: 0.52},
        {0: 0.19, 1: 0.28, 2: 0.34},
    ]
    out = []
    for r_map in ratios:
        parts = []
        for sid in (0, 1, 2):
            sub = fragment(base_low, base_low['s'] == sid)
            parts.append(decimate_slot(sub, r_map[sid], sid))
        out.append(combine_geos(parts))
    return out

def to_gun_frame(g):
    """Presentation (-X forward, -Z down) -> Authored weapon frame (+X forward, +Z into rail, Emitter at origin)."""
    p = g['p'] * np.array([-1.0, 1.0, -1.0], dtype='f') + np.array([-CX, 0.0, 0.0], dtype='f')
    n = g['n'] * np.array([-1.0, 1.0, -1.0], dtype='f')
    return pack_geo(p, g['f'], n, g['uv'], g['s'])

def setup_viewport(center, distance, direction):
    for area in bpy.context.screen.areas:
        if area.type != 'VIEW_3D':
            continue
        s = area.spaces.active
        s.region_3d.view_rotation = (-Vector(direction)).to_track_quat('-Z', 'Y')
        s.region_3d.view_location = center
        s.region_3d.view_distance = distance
        s.clip_start = 0.00005; s.clip_end = 100.0; s.lens = 68.0
        s.overlay.show_overlays = False
        s.shading.type = 'MATERIAL'
        s.shading.studiolight_rotate_z = 0.61
        s.shading.studiolight_background_alpha = 0.15
        s.shading.studiolight_intensity = 1.4

reset_scene()
lods = build_lods(low)
for j, g in enumerate(lods):
    np.savez(work / f'stock{j}.npz', **to_gun_frame(g))
lod_counts = [int(len(g['f'])) for g in lods]
lod_slots = [{sid: int((g['s'] == sid).sum()) for sid in (0, 1, 2)} for g in lods]
print('FL01 LOD triangles:', lod_counts, 'per_slot:', lod_slots, flush=True)

mats_3 = [make_housing_material(False), make_optics_material(), make_lens_material()]

# Collection 01: Editable 4K PBR sub-assemblies (default visible!)
main = group('01    FL-01  |  PBR   •   4K')
sub_folders = {
    2: group('A  /  Bezel, head & parabolic optics', main),
    3: group('B  /  CNC finned heatsink neck', main),
    4: group('C  /  Armored battery tube & controls', main),
    5: group('D  /  Shrouded anti-AD tailcap', main),
    6: group('E  /  Symmetrical Direct-Lock rail clamp', main),
}
for oi_idx, rec in enumerate(tags):
    mask = (low['i'] == oi_idx)
    if not mask.any():
        continue
    geo = fragment(low, mask)
    sid = int(rec['slot'])
    me = new_mesh(rec['name'], geo['p'] * 0.001, geo['f'], geo['n'], geo['uv'], np.zeros(len(geo['f']), dtype='i'))
    ob = add_obj(rec['name'], me, sub_folders.get(rec['cat'], sub_folders[2]), mats_3[sid])
    cen = (geo['p'].min(0) + geo['p'].max(0)) * 0.0005
    ob.data.transform(Matrix.Translation(-Vector(cen)))
    ob.location = cen
    ob['source_part'] = rec['name']
    ob['material_slot'] = sid

marker('SOCKET_Emitter', (-CX, 0.0, 0.0), main)
marker('SOCKET_AimGuide', (-CX - 30.0, 0.0, 0.0), main)

# Collections 02-04: Combined 3-slot LOD0 / LOD1 / LOD2
for j, g in enumerate(lods):
    col_l = group(f'0{j+2}    FL-01   |   LOD{j}   •   Combined', hide=True)
    name = f'SM_FL01_LOD{j}'
    me = new_mesh(name, g['p'] * 0.001, g['f'], g['n'], g['uv'], g['s'])
    add_obj(name, me, col_l, mats_3)

# Collection 05: Original High-Poly editable CAD source (hidden archive)
orig = group('05    High   |   Editable CAD Source & Stencil', hide=True)
with bpy.data.libraries.load(str(dst / 'FL01_High.blend'), link=False) as (a, b):
    b.collections = [s for s in a.collections if s[:2] in ('02', '03', '04', '05', '06')]
for c in b.collections:
    orig.children.link(c)
    for ob in c.objects:
        ob.matrix_world = Matrix.Diagonal((0.001, 0.001, 0.001, 1.0)) @ ob.matrix_world

setup_viewport((0.0, 0.0, -0.003), 0.195, (-1.02, -1.00, 0.46))

readme = bpy.data.texts.new('README_FL01')
readme.write('\n'.join([
    'FL-01  /  Model R2   •   Multi-UV 4K PBR Master',
    '01      Editable 4K PBR sub-assemblies in mm (3 Material Slots: Housing 4K, Optics 4K, Lens AR).',
    '02-04   Combined LOD0 / LOD1 / LOD2 meshes (50k / 22k / 10k tris). Enable one collection at a time.',
    '05      Original 270k-tri High-Poly CAD source & industrial cut-stencil lettering.',
    'UV0_PBR: Housing 4K (74.8% fill, 240px bottom strip reserved for rail shims) + Optics 4K (94.9% fill) + Lens AR.',
    'Blender uses NormalGL (+Y); UE5-ready NormalDX (-Y) & ORM are stored alongside in //Textures/.',
]))

for im in bpy.data.images:
    if im.source == 'FILE' and im.name.startswith('T_FL01_'):
        im.filepath = '//Textures/' + im.name

bpy.ops.wm.save_as_mainfile(filepath=str(dst / 'FL01_Master.blend'), relative_remap=False, compress=True)
(work / 'base.json').write_text(json.dumps({
    'high_body_triangles': high_tris,
    'body_triangles': lod_counts,
    'body_triangles_per_slot': lod_slots,
    'bake': dens,
}, indent=2), encoding='utf-8')
print('FL01_MASTER_DONE', flush=True)
