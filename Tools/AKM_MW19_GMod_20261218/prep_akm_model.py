"""Extract the project's official SovietFab AKM editable model (AKMSoviet20260911),
movable mechanisms (Bolt Carrier, Trigger, Fire Selector, Mag Release, 30rd Mags),
and fitted 4K DrumV2_MW19 (SM_AKM_drum.fbx) into a clean standalone master blend
(+ ModernGL review cache) in unified cm (+X right, +Y forward, +Z up)."""
from pathlib import Path
import bpy, bmesh, json, math, shutil
import numpy as np
from mathutils import Matrix, Vector

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name
MODEL_DIR = WORK / 'Model'
MAPS_DIR = MODEL_DIR / 'Maps'
MAPS_DIR.mkdir(parents=True, exist_ok=True)

SRC_DIR = PRJ / 'SourceAssets/AKMSoviet20260911'
SRC_INSPECT = SRC_DIR / 'SourceInspect.blend'
SRC_TEX = SRC_DIR / 'Source/ak47fbx_extracted/textures'
DRUM_V2_DIR = PRJ / 'Work/M4A1_MW19_Game_20261218/DrumV2_MW19'
DRUM_FBX = DRUM_V2_DIR / 'Export/SM_AKM_drum.fbx'
DRUM_TEX = DRUM_V2_DIR / 'Textures4K'

# Official SovietFab AKM transform into WPN_root meters (from AKMSoviet20260911/build.py:24)
# then to unified cm space (+X right, +Y forward, +Z up; det = +1, pure 180 deg Z rot * 100)
XF_SOVIET_M = Matrix.Translation((0.0008, -0.066, 0.014)) @ Matrix.Scale(0.985, 4)
TO_CM = Matrix.Diagonal((-100.0, -100.0, 100.0, 1.0))

# Exact WPN_SOCKET_Magazine in WPN_root meters from AKM_Soviet_Editable.blend AKM_Native_idle f0
MAG_REL_IN_WPN_ROOT_M = Matrix((
    (1.0, 0.0, 0.0, 8.3e-05),
    (0.0, 1.0, 0.0, -0.142839),
    (0.0, 0.0, 1.0, -0.052659),
    (0.0, 0.0, 0.0, 1.0),
))

# 1. Prepare 4K Master PBR maps (BaseColor, NormalGL, ORM) via bpy.data.images
def _load_gray(path, target_wh=None):
    im = bpy.data.images.load(str(path), check_existing=False)
    if target_wh is not None and tuple(im.size) != target_wh:
        im.scale(target_wh[0], target_wh[1])
    w, h = im.size
    buf = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(buf)
    bpy.data.images.remove(im)
    return buf.reshape(h, w, 4)[:, :, 0], (w, h)

def _save_rgb_png(arr_f32_rgb, dst_path):
    h, w, _ = arr_f32_rgb.shape
    im = bpy.data.images.new(dst_path.stem, width=w, height=h, alpha=False)
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(arr_f32_rgb, 0.0, 1.0)
    im.pixels.foreach_set(rgba.ravel())
    im.filepath_raw = str(dst_path)
    im.file_format = 'PNG'
    im.save()
    bpy.data.images.remove(im)

def build_akm_orm():
    ao, wh = _load_gray(SRC_TEX / 'AK_Mixed_AO.png')
    ro, _ = _load_gray(SRC_TEX / 'AK_Roughness.png', wh)
    me, _ = _load_gray(SRC_TEX / 'AK_Metallic.png', wh)
    # Authentic SovietFab satin contrast (slight floor on bare-steel roughness to prevent specular blowout)
    ro_adj = np.clip(ro * 0.94 + (14.0 / 255.0), 28.0 / 255.0, 245.0 / 255.0)
    orm = np.stack([ao, ro_adj, me], axis=-1)
    shutil.copy2(SRC_TEX / 'AK_Base_color.png', MAPS_DIR / 'T_AKM_Soviet_BaseColor.png')
    shutil.copy2(SRC_TEX / 'AK_Normal_OpenGL.png', MAPS_DIR / 'T_AKM_Soviet_NormalGL.png')
    _save_rgb_png(orm, MAPS_DIR / 'T_AKM_Soviet_ORM.png')

    # Copy DrumV2_MW19 dual-4K PBR sets (Polymer housing + Steel hardware/brass rounds)
    shutil.copy2(DRUM_TEX / 'T_DrumV2_Set01_Polymer_BC.png', MAPS_DIR / 'T_DrumV2_Polymer_BaseColor.png')
    shutil.copy2(DRUM_TEX / 'T_DrumV2_Set01_Polymer_N_GL.png', MAPS_DIR / 'T_DrumV2_Polymer_NormalGL.png')
    shutil.copy2(DRUM_TEX / 'T_DrumV2_Set01_Polymer_ORM.png', MAPS_DIR / 'T_DrumV2_Polymer_ORM.png')

    shutil.copy2(DRUM_TEX / 'T_DrumV2_Set02_SteelAmmo_BC.png', MAPS_DIR / 'T_DrumV2_Steel_BaseColor.png')
    shutil.copy2(DRUM_TEX / 'T_DrumV2_Set02_SteelAmmo_N_GL.png', MAPS_DIR / 'T_DrumV2_Steel_NormalGL.png')
    shutil.copy2(DRUM_TEX / 'T_DrumV2_Set02_SteelAmmo_ORM.png', MAPS_DIR / 'T_DrumV2_Steel_ORM.png')

    # Smoked dark glossy witness window swatch (64x64) for DrumV2 rear window
    _save_rgb_png(np.full((64, 64, 3), [24/255, 27/255, 30/255], np.float32), MAPS_DIR / 'T_DrumV2_Glass_BaseColor.png')
    _save_rgb_png(np.full((64, 64, 3), [128/255, 128/255, 1.0], np.float32), MAPS_DIR / 'T_DrumV2_Glass_NormalGL.png')
    _save_rgb_png(np.full((64, 64, 3), [240/255, 38/255, 12/255], np.float32), MAPS_DIR / 'T_DrumV2_Glass_ORM.png')

build_akm_orm()

MAT_SPECS = [
    ('M_AKM_Soviet_PBR', 'Soviet', 'T_AKM_Soviet'),
    ('Mat_DrumV2_PolymerHousing', 'DrumPolymer', 'T_DrumV2_Polymer'),
    ('Mat_DrumV2_SteelHardwareAndAmmo', 'DrumSteel', 'T_DrumV2_Steel'),
    ('Mat_DrumV2_SmokedGlass', 'DrumGlass', 'T_DrumV2_Glass'),
]
mat_index = {mname: i for i, (mname, _, _) in enumerate(MAT_SPECS)}
saved_maps = {short: [f'{pref}_BaseColor.png', f'{pref}_NormalGL.png', f'{pref}_ORM.png']
              for _, short, pref in MAT_SPECS}

# 2. Load SourceInspect.blend and extract SovietFab AKM semantic parts
bpy.ops.wm.open_mainfile(filepath=str(SRC_INSPECT), load_ui=False)
src_ak = bpy.data.objects['AK']
groups = json.loads((SRC_DIR / 'components.json').read_text(encoding='utf8'))

# Semantic connected-island assignment (verified against components.json):
MAG_ISLANDS = {0, 44, 83, 92}
BOLT_ISLANDS = {19}
TRIGGER_ISLANDS = {33}
SELECTOR_ISLANDS = {11, 74}
MAGREL_ISLANDS = {37}
HANDGUARD_ISLANDS = {9, 13, 23, 26, 27, 34}
GRIP_ISLANDS = {10}

vert_part = {}
for idx, g in enumerate(groups):
    if idx in MAG_ISLANDS:
        p = 'AKM_MagazineA'
    elif idx in BOLT_ISLANDS:
        p = 'AKM_Bolt'
    elif idx in TRIGGER_ISLANDS:
        p = 'AKM_Trigger'
    elif idx in SELECTOR_ISLANDS:
        p = 'AKM_FireSelector'
    elif idx in MAGREL_ISLANDS:
        p = 'AKM_MagRelease'
    elif idx in HANDGUARD_ISLANDS:
        p = 'AKM_Handguard'
    elif idx in GRIP_ISLANDS:
        p = 'AKM_Grip'
    else:
        p = 'AKM_Receiver'
    for vid in g['ids']:
        vert_part[vid] = p

# Build clean Blender PBR materials
def make_pbr_mat(name, pref):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nodes = m.node_tree.nodes; links = m.node_tree.links
    nodes.clear()
    bs = nodes.new('ShaderNodeBsdfPrincipled'); bs.location = (100, 0)
    out = nodes.new('ShaderNodeOutputMaterial'); out.location = (420, 0)
    links.new(bs.outputs[0], out.inputs['Surface'])

    def load_img(fn, y, srgb=False):
        t = nodes.new('ShaderNodeTexImage'); t.location = (-680, y)
        t.image = bpy.data.images.load(str(MAPS_DIR / fn), check_existing=False)
        t.image.colorspace_settings.name = 'sRGB' if srgb else 'Non-Color'
        return t

    t_bc = load_img(f'{pref}_BaseColor.png', 280, True)
    t_orm = load_img(f'{pref}_ORM.png', 0, False)
    t_nm = load_img(f'{pref}_NormalGL.png', -280, False)
    sep = nodes.new('ShaderNodeSeparateColor'); sep.location = (-320, 0)
    nmap = nodes.new('ShaderNodeNormalMap'); nmap.location = (-320, -280)
    links.new(t_bc.outputs[0], bs.inputs['Base Color'])
    links.new(t_orm.outputs[0], sep.inputs[0])
    links.new(sep.outputs[1], bs.inputs['Roughness'])
    links.new(sep.outputs[2], bs.inputs['Metallic'])
    links.new(t_nm.outputs[0], nmap.inputs['Color'])
    links.new(nmap.outputs[0], bs.inputs['Normal'])
    return m

mats = {mname: make_pbr_mat(mname, pref) for mname, _, pref in MAT_SPECS}

ak_xform = TO_CM @ XF_SOVIET_M @ src_ak.matrix_world

def extract_by_part(part_name, bind_bone, obj_name=None):
    keep_v = {vid for vid, p in vert_part.items() if p == part_name}
    mesh = src_ak.data.copy()
    obj = bpy.data.objects.new(obj_name or part_name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.matrix_world = Matrix.Identity(4)
    mesh.transform(ak_xform)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    to_del = [v for v in bm.verts if v.index not in keep_v]
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context='VERTS')
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = True
    mesh.update()
    mesh.materials.clear()
    mesh.materials.append(mats['M_AKM_Soviet_PBR'])
    obj['bind'] = bind_bone
    obj['atlas'] = mat_index['M_AKM_Soviet_PBR']
    return obj

extracted = []
AKM_PART_SPECS = [
    ('AKM_Receiver', 'WPN_root', 'AKM_Receiver'),
    ('AKM_Handguard', 'WPN_root', 'AKM_Handguard'),
    ('AKM_Grip', 'WPN_root', 'AKM_Grip'),
    ('AKM_Bolt', 'WPN_bolt', 'AKM_Bolt'),
    ('AKM_Trigger', 'WPN_Trigger', 'AKM_Trigger'),
    ('AKM_FireSelector', 'WPN_FireSelector', 'AKM_FireSelector'),
    ('AKM_MagRelease', 'WPN_MagRelease', 'AKM_MagRelease'),
    ('AKM_MagazineA', 'WPN_SOCKET_Magazine', 'AKM_MagazineA'),
    ('AKM_MagazineA', 'AKM_MagazineB', 'AKM_MagazineB'),
]
for src_part, bind_bone, out_name in AKM_PART_SPECS:
    o = extract_by_part(src_part, bind_bone, out_name)
    extracted.append((o, out_name, bind_bone, mat_index['M_AKM_Soviet_PBR']))

# 3. Import official 4K DrumV2_MW19 SM_AKM_drum.fbx and split by material slot into DrumA & DrumB
before_objs = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=str(DRUM_FBX))
new_objs = [o for o in bpy.data.objects if o not in before_objs and o.type == 'MESH']
drum_src = new_objs[0]
drum_xform = TO_CM @ MAG_REL_IN_WPN_ROOT_M @ drum_src.matrix_world

for prefix, bind_bone in [('AKM_DrumA', 'WPN_SOCKET_Magazine'), ('AKM_DrumB', 'AKM_MagazineB')]:
    for slot_idx, mat_slot in enumerate(drum_src.data.materials):
        mname = (mat_slot.name.split('.')[0]) if mat_slot else 'Mat_DrumV2_PolymerHousing'
        if mname not in mat_index:
            mname = 'Mat_DrumV2_PolymerHousing'
        short_tag = 'Polymer' if 'Polymer' in mname else ('Steel' if 'Steel' in mname else 'Glass')
        dname = f'{prefix}_{short_tag}'
        mesh = drum_src.data.copy()
        obj = bpy.data.objects.new(dname, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.matrix_world = Matrix.Identity(4)
        mesh.transform(drum_xform)
        bm = bmesh.new()
        bm.from_mesh(mesh)
        del_faces = [f for f in bm.faces if f.material_index != slot_idx]
        if del_faces:
            bmesh.ops.delete(bm, geom=del_faces, context='FACES')
        loose_v = [v for v in bm.verts if not v.link_faces]
        if loose_v:
            bmesh.ops.delete(bm, geom=loose_v, context='VERTS')
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.clear()
        mesh.materials.append(mats[mname])
        for p in mesh.polygons:
            p.use_smooth = True
        mesh.update()
        obj['bind'] = bind_bone
        obj['atlas'] = mat_index[mname]
        extracted.append((obj, dname, bind_bone, mat_index[mname]))

# Clean scene
keep_objs = {o for o, _, _, _ in extracted}
for o in list(bpy.data.objects):
    if o not in keep_objs:
        bpy.data.objects.remove(o, do_unlink=True)
for c in list(bpy.data.collections):
    if c != bpy.context.scene.collection:
        bpy.data.collections.remove(c)
bpy.data.orphans_purge(do_recursive=True)

sc = bpy.context.scene
sc.unit_settings.scale_length = 0.01
sc.unit_settings.length_unit = 'CENTIMETERS'

# Key AKM mechanical pivots & sight landmarks in cm (+X right, +Y fwd, +Z up)
sights = json.loads((SRC_DIR / 'sight_landmarks.json').read_text(encoding='utf8'))
def root_m_to_cm(v):
    return [round(-v[0] * 100.0, 4), round(-v[1] * 100.0, 4), round(v[2] * 100.0, 4)]

pivots_cm = {
    'WPN_root': [0.0, 0.0, 0.0],
    'WPN_SOCKET_Magazine': [round(-8.3e-05 * 100.0, 4), round(0.142839 * 100.0, 4), round(-0.052659 * 100.0, 4)],
    'WPN_bolt': [1.80, 12.00, 6.80],
    'WPN_Trigger': [-0.08, 1.80, 1.25],
    'WPN_FireSelector': [2.20, -1.78, 4.25],   # AKM selector pivot pin (components 89/93)
    'WPN_MagRelease': [-0.08, 6.32, 0.90],     # AKM paddle hinge pin
    'WPN_FrontSight': root_m_to_cm(sights['front']['root_local']),
    'WPN_RearSight': root_m_to_cm(sights['rear']['root_local']),
    'WPN_SOCKET_Muzzle': root_m_to_cm(sights['muzzle']['root_local']),
}

# Export triangulated vertex buffers (pos3, norm3, uv2) for ModernGL & BVHTree contact calibration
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
    print(f'PART {name:24s} bind={bind_bone:20s} atlas={atlas} tris={len(tris):5d} min={bounds[name]["min"]} max={bounds[name]["max"]}', flush=True)

np.savez_compressed(WORK / 'body.npz', **body_npz)
(WORK / 'mesh.json').write_text(json.dumps(mesh_records, indent=2), encoding='utf8')
(WORK / 'parts_meta.json').write_text(json.dumps(dict(
    source_blend=str(SRC_INSPECT),
    drum_fbx=str(DRUM_FBX),
    pivots_cm=pivots_cm,
    parts=bounds,
    maps=saved_maps,
    atlases=[s for _, s, _ in MAT_SPECS],
), indent=2, ensure_ascii=False), encoding='utf8')

bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(MODEL_DIR / 'AKM_Body_Master.blend'), compress=True, relative_remap=False)
print('AKM_MODEL_READY', len(extracted), flush=True)
