"""Extract the project's official M4A1 editable model, movable parts, and packed PBR textures
into a clean standalone master blend (+ ModernGL review cache) in unified cm (+Y forward, +X right, +Z up)."""
from pathlib import Path
import bpy, json, math, os
import numpy as np
from mathutils import Matrix, Vector

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name
MODEL_DIR = WORK / 'Model'
MAPS_DIR = MODEL_DIR / 'Maps'
MAPS_DIR.mkdir(parents=True, exist_ok=True)

SRC_BLEND = PRJ / 'SourceAssets/M4HK416Replica20260910/M4_HK416_Adapted_Editable.blend'
bpy.ops.wm.open_mainfile(filepath=str(SRC_BLEND), load_ui=False)

arm = bpy.data.objects['SK_M4_Infima']
for pb in arm.pose.bones:
    pb.matrix_basis = Matrix.Identity(4)
bpy.context.view_layer.update()

wpn_root_w = arm.matrix_world @ arm.data.bones['WPN_root'].matrix_local
# Convert from WPN_root local (meters, -Y forward, +X left, +Z up)
# to standard M4 assembly space (centimeters, +Y forward, +X right, +Z up)
to_m4_cm = Matrix.Diagonal((-100.0, -100.0, 100.0, 1.0)) @ wpn_root_w.inverted()

# Inspect front/rear sight orientation & ensure upright (in M4_FoldingSights they are already upright; check Z span)
bone_pivots_cm = {}
for b in arm.data.bones:
    if 'WPN' in b.name:
        pt = to_m4_cm @ (arm.matrix_world @ b.head_local)
        bone_pivots_cm[b.name] = [round(float(pt.x), 4), round(float(pt.y), 4), round(float(pt.z), 4)]

# Export packed textures and build BaseColor, NormalGL, ORM maps for each material
MAT_SPECS = [
    ('Body.001', 'Body'),
    ('Keymod material.001', 'Keymod'),
    ('Flash Hider.001', 'FlashHider'),
    ('Grip Default.001', 'Grip'),
    ('Classic Stock.001', 'Stock'),
    ('Magazine Light.001', 'Magazine'),
    ('M4_LargeDrum_Mat', 'Drum'),
]
mat_index = {mname: i for i, (mname, _) in enumerate(MAT_SPECS)}

def export_image(im, dst_path):
    if im.packed_file:
        dst_path.write_bytes(im.packed_file.data)
    else:
        im.save(filepath=str(dst_path))

saved_maps = {}
for mname, short in MAT_SPECS:
    if short == 'Drum':
        continue
    mat = bpy.data.materials[mname]
    tex_by_role = {}
    for nd in mat.node_tree.nodes:
        if nd.type == 'TEX_IMAGE' and nd.image:
            nm = nd.image.name.lower()
            if 'basecolor' in nm: tex_by_role['base'] = nd.image
            elif 'normal' in nm: tex_by_role['normal'] = nd.image
            elif 'roughness' in nm: tex_by_role['rough'] = nd.image
            elif 'metallic' in nm: tex_by_role['metal'] = nd.image
    export_image(tex_by_role['base'], MAPS_DIR / f'T_M4_{short}_BaseColor.png')
    export_image(tex_by_role['normal'], MAPS_DIR / f'T_M4_{short}_NormalGL.png')
    export_image(tex_by_role['rough'], MAPS_DIR / f'T_M4_{short}_Roughness.png')
    export_image(tex_by_role['metal'], MAPS_DIR / f'T_M4_{short}_Metallic.png')
    saved_maps[short] = [f'T_M4_{short}_BaseColor.png', f'T_M4_{short}_NormalGL.png', f'T_M4_{short}_ORM.png']
    print(f'MAPS {short:12s}: {tuple(tex_by_role["base"].size)} exported', flush=True)

# R8: Export official upgraded M4 Large Drum (LargeDrumUpgrade20260920) 2K PBR textures & material
import shutil
DRUM_DIR = PRJ / 'SourceAssets/LargeDrumUpgrade20260920/M4'
shutil.copy2(DRUM_DIR / 'Textures/T_M4_Drum_BaseColor.png', MAPS_DIR / 'T_M4_Drum_BaseColor.png')
shutil.copy2(DRUM_DIR / 'Textures/T_M4_Drum_Normal.png', MAPS_DIR / 'T_M4_Drum_NormalGL.png')
shutil.copy2(DRUM_DIR / 'Textures/T_M4_Drum_MetalRough.png', MAPS_DIR / 'T_M4_Drum_ORM.png')
saved_maps['Drum'] = ['T_M4_Drum_BaseColor.png', 'T_M4_Drum_NormalGL.png', 'T_M4_Drum_ORM.png']
drum_mat = bpy.data.materials.new('M4_LargeDrum_Mat')
drum_mat.use_nodes = True
dnodes = drum_mat.node_tree.nodes; dlinks = drum_mat.node_tree.links
dbs = next(n for n in dnodes if n.type == 'BSDF_PRINCIPLED')
def _dtex(path, srgb=False, y=0):
    nd = dnodes.new('ShaderNodeTexImage'); nd.location = (-650, y)
    nd.image = bpy.data.images.load(str(path), check_existing=False)
    nd.image.colorspace_settings.name = 'sRGB' if srgb else 'Non-Color'
    return nd
dt_bc = _dtex(MAPS_DIR / 'T_M4_Drum_BaseColor.png', True, 260)
dt_orm = _dtex(MAPS_DIR / 'T_M4_Drum_ORM.png', False, 0)
dt_nm = _dtex(MAPS_DIR / 'T_M4_Drum_NormalGL.png', False, -260)
dsep = dnodes.new('ShaderNodeSeparateColor'); dsep.location = (-320, 0)
dnmap = dnodes.new('ShaderNodeNormalMap'); dnmap.location = (-320, -260)
dlinks.new(dt_bc.outputs[0], dbs.inputs['Base Color'])
dlinks.new(dt_orm.outputs[0], dsep.inputs[0])
dlinks.new(dsep.outputs[1], dbs.inputs['Roughness'])
dlinks.new(dsep.outputs[2], dbs.inputs['Metallic'])
dlinks.new(dt_nm.outputs[0], dnmap.inputs['Color'])
dlinks.new(dnmap.outputs[0], dbs.inputs['Normal'])
print('MAPS Drum        : (2048, 2048) exported from LargeDrumUpgrade20260920', flush=True)

# Helper to duplicate clean mesh part transformed into M4 assembly cm space
def extract_mesh_part(src_obj, new_name, keep_vgs=None, exclude_vgs=None):
    mesh = src_obj.data.copy()
    obj = bpy.data.objects.new(new_name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.matrix_world = Matrix.Identity(4)
    # Transform vertices directly into M4 cm space
    xform = to_m4_cm @ src_obj.matrix_world
    mesh.transform(xform)
    # Copy vertex group filtering if requested
    if keep_vgs is not None or exclude_vgs is not None:
        vg_map = {g.index: g.name for g in src_obj.vertex_groups}
        del_verts = set()
        for v in src_obj.data.vertices:
            dom = None; best = -1.0
            for g in v.groups:
                if g.weight > best:
                    best = g.weight; dom = vg_map.get(g.group)
            if keep_vgs is not None and dom not in keep_vgs:
                del_verts.add(v.index)
            if exclude_vgs is not None and dom in exclude_vgs:
                del_verts.add(v.index)
        if del_verts:
            import bmesh
            bm = bmesh.new()
            bm.from_mesh(mesh)
            bm.verts.ensure_lookup_table()
            to_rm = [bm.verts[i] for i in del_verts if i < len(bm.verts)]
            bmesh.ops.delete(bm, geom=to_rm, context='VERTS')
            bm.to_mesh(mesh)
            bm.free()
    mesh.update()
    return obj

# Extract all clean parts
body_src = bpy.data.objects['M4_M4 Body_Export']
parts_spec = [
    ('M4_Receiver', body_src, 'WPN_root', 'Body.001', None, {'WPN_bolt', 'WPN_ChargingHandle', 'WPN_BoltCatch'}),
    ('M4_Bolt', body_src, 'WPN_bolt', 'Body.001', {'WPN_bolt'}, None),
    ('M4_ChargingHandle', body_src, 'WPN_ChargingHandle', 'Body.001', {'WPN_ChargingHandle'}, None),
    ('M4_BoltCatch', body_src, 'WPN_BoltCatch', 'Body.001', {'WPN_BoltCatch'}, None),
    ('M4_Trigger', bpy.data.objects['M4_Trigger Straight Unreal_Export'], 'WPN_Trigger', 'Body.001', None, None),
    ('M4_Handguard', bpy.data.objects['M4_Handguard Kmode Unreal_Export'], 'WPN_root', 'Keymod material.001', None, None),
    ('M4_FlashHider', bpy.data.objects['M4_Flash Hider Unreal_Export'], 'WPN_root', 'Flash Hider.001', None, None),
    ('M4_Grip', bpy.data.objects['M4_Grip Default Unreal_Export'], 'WPN_root', 'Grip Default.001', None, None),
    ('M4_Stock', bpy.data.objects['M4_Stock Classic Unreal_Export'], 'WPN_root', 'Classic Stock.001', None, None),
    ('M4_FrontSight', bpy.data.objects['SM_M4_FrontSight'], 'WPN_root', 'Keymod material.001', None, None),
    ('M4_RearSight', bpy.data.objects['SM_M4_RearSight'], 'WPN_root', 'Body.001', None, None),
    ('M4_MagazineA', bpy.data.objects['M4_Magazine Light.003_Export'], 'WPN_SOCKET_Magazine', 'Magazine Light.001', None, None),
    ('M4_MagazineB', bpy.data.objects['M4_Magazine Light.003_Export'], 'M4_MagazineB', 'Magazine Light.001', None, None),
]

extracted = []
for name, src, bind_bone, mname, keep_v, excl_v in parts_spec:
    o = extract_mesh_part(src, name, keep_v, excl_v)
    o['bind'] = bind_bone
    o['atlas'] = mat_index[mname]
    o.data.materials.clear()
    o.data.materials.append(bpy.data.materials[mname])
    extracted.append((o, name, bind_bone, mat_index[mname]))

# Append official upgraded M4 Large Drum (SM_M4_LargeDrum_Upgrade) -> M4_DrumA & M4_DrumB
with bpy.data.libraries.load(str(DRUM_DIR / 'Drum_Integrated.blend'), link=False) as (src_lib, dst_lib):
    dst_lib.objects = ['SM_M4_LargeDrum_Upgrade']
drum_src = dst_lib.objects[0]
bpy.context.scene.collection.objects.link(drum_src)
for dname, dbind in [('M4_DrumA', 'WPN_SOCKET_Magazine'), ('M4_DrumB', 'M4_MagazineB')]:
    o = extract_mesh_part(drum_src, dname)
    o['bind'] = dbind
    o['atlas'] = mat_index['M4_LargeDrum_Mat']
    o.data.materials.clear()
    o.data.materials.append(drum_mat)
    extracted.append((o, dname, dbind, mat_index['M4_LargeDrum_Mat']))

# Remove everything else from scene
keep_objs = {o for o, _, _, _ in extracted}
for o in list(bpy.data.objects):
    if o not in keep_objs:
        bpy.data.objects.remove(o, do_unlink=True)
for c in list(bpy.data.collections):
    if c != bpy.context.scene.collection:
        bpy.data.collections.remove(c)
bpy.data.orphans_purge(do_recursive=True)

# Set scene units to cm
sc = bpy.context.scene
sc.unit_settings.scale_length = 0.01
sc.unit_settings.length_unit = 'CENTIMETERS'

# Compute tight bounds and export triangulated vertex buffers (pos3, norm3, uv2) for ModernGL & contact check
mesh_records = []
body_npz = {}
bounds = {}
for j, (o, name, bind_bone, atlas) in enumerate(extracted):
    me = o.data
    me.calc_loop_triangles()
    uv_layer = me.uv_layers.active.data if me.uv_layers.active else None
    tris = me.loop_triangles
    buf = np.zeros((len(tris) * 3, 8), dtype=np.float32)
    pts = np.array([v.co[:] for v in me.vertices], dtype=np.float32)
    bounds[name] = dict(
        bind=bind_bone,
        atlas=atlas,
        verts=len(me.vertices),
        tris=len(tris),
        min=np.round(pts.min(0), 4).tolist(),
        max=np.round(pts.max(0), 4).tolist(),
        ctr=np.round(pts.mean(0), 4).tolist(),
    )
    k = 0
    for lt in tris:
        for li in lt.loops:
            lp = me.loops[li]
            v = me.vertices[lp.vertex_index]
            buf[k, 0:3] = v.co[:]
            buf[k, 3:6] = v.normal[:]
            if uv_layer:
                buf[k, 6:8] = uv_layer[li].uv[:]
            k += 1
    body_npz[str(j)] = buf
    mesh_records.append([name, bind_bone, atlas])
    print(f'PART {name:20s} bind={bind_bone:20s} tris={len(tris):5d} min={bounds[name]["min"]} max={bounds[name]["max"]}', flush=True)

np.savez_compressed(WORK / 'body.npz', **body_npz)
(WORK / 'mesh.json').write_text(json.dumps(mesh_records, indent=2), encoding='utf8')
(WORK / 'parts_meta.json').write_text(json.dumps(dict(
    source_blend=str(SRC_BLEND),
    pivots_cm=bone_pivots_cm,
    parts=bounds,
    maps=saved_maps,
    atlases=[s for _, s in MAT_SPECS],
), indent=2, ensure_ascii=False), encoding='utf8')

# Save clean standalone editable M4 master blend with packed PBR textures
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(MODEL_DIR / 'M4A1_Body_Master.blend'), compress=True, relative_remap=False)
print('M4_MODEL_READY', len(extracted), flush=True)
