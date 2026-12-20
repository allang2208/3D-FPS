"""Assemble the mesh and action data. F-curve construction follows the project's R8 Blender 5.1 library."""
from pathlib import Path
import bpy,os,sys,json,math
from mathutils import Vector,Matrix
import numpy as np
TOOL=Path(__file__).resolve().parent;PRJ=TOOL.parents[1];JOB=PRJ/'Work'/TOOL.name
sys.path.insert(0,str(TOOL))
import hardware as hw
v=sys.argv[-1]
OUT=JOB/'Animation'/v
plan=json.loads((OUT/'Timeline.json').read_text('utf8'))
skin=np.load(PRJ/'Work/M4A1_MW19_GMod_20261217/skin.npz')
bones=plan['bones'];parents=plan['parents'];rest=np.array(plan['rest']);segments=plan['segments']
ch=np.load(OUT/'local.npy',mmap_mode='r')
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
sc=bpy.context.scene
sc.name='M16A2 • '+v+' / MW19 / V9'
sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=.01;sc.unit_settings.length_unit='CENTIMETERS'
sc.frame_start=1;sc.frame_end=len(ch)
sc.render.fps=60;sc.render.fps_base=1.;sc.render.resolution_x=1920;sc.render.resolution_y=1080
sc.render.resolution_percentage=100
data=np.load(JOB/'surfaces.npz')
mats={}
def paint(coat):
    if coat in mats:return mats[coat]
    ma=bpy.data.materials.new('M16_'+coat)
    ma.use_nodes=True
    nd=ma.node_tree.nodes;li=ma.node_tree.links;bs=nd.get('Principled BSDF')
    tex=[]
    for slot in range(3):
        a=nd.new('ShaderNodeTexImage');a.location=(-850,300-slot*320)
        a.image=bpy.data.images.load(str(JOB/'Maps'/f'{coat}_{slot}.png'))
        a.image.colorspace_settings.name='sRGB' if not slot else 'Non-Color'
        a.image.pack();tex.append(a)
    li.new(tex[0].outputs[0],bs.inputs['Base Color'])
    nrm=nd.new('ShaderNodeNormalMap');nrm.location=(-395,-20)
    li.new(tex[1].outputs[0],nrm.inputs[1]);li.new(nrm.outputs[0],bs.inputs['Normal'])
    sep=nd.new('ShaderNodeSeparateColor');sep.location=(-395,-240)
    li.new(tex[2].outputs[0],sep.inputs[0]);li.new(sep.outputs[1],bs.inputs['Roughness']);li.new(sep.outputs[2],bs.inputs['Metallic'])
    if coat in hw.emission:
        bs.inputs['Emission Color'].default_value=(*hw.emission[coat],1.)
        bs.inputs['Emission Strength'].default_value=.85
    nd.active=tex[0];mats[coat]=ma;return ma
parts=[]
for i,coat,actor,mag,grip in hw.iterparts(v):
    x=data[str(i)]
    uniq,idx=np.unique(x[:,:3],return_inverse=True,axis=0)
    key=hw.rows[i][1]+('_B' if actor==6 else '')
    me=bpy.data.meshes.new(key)
    me.from_pydata(uniq.tolist(),[],idx.reshape(-1,3).tolist());me.update()
    me.uv_layers.new(name='UVMap').data.foreach_set('uv',np.ascontiguousarray(x[:,6:8]).ravel())
    me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),bool))
    me.normals_split_custom_set(x[:,3:6].tolist())
    ob=bpy.data.objects.new(key,me);sc.collection.objects.link(ob)
    me.materials.append(paint(coat));ob['bind']=bones[54+actor];ob['mag']=mag or '';ob['grip']=grip or ''
    parts.append(ob)

sk = bpy.data.armatures.new('V9 | M16A2 hand and mechanism rig')
rig = bpy.data.objects.new('M16A2_V9', sk)
sc.collection.objects.link(rig)
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode='EDIT')
edit = []
for k, name in enumerate(bones):
    b = sk.edit_bones.new(name)
    b.head = (0, 0, 0)
    b.tail = (0, 1, 0)
    b.matrix = Matrix(rest[k])
    b.length = 2.0 if k >= 54 else 2.2
    if parents[k] >= 0:
        b.parent = edit[parents[k]]
    edit.append(b)
bpy.ops.object.mode_set(mode='OBJECT')
rig.data.display_type = 'STICK'
rig.show_in_front = False
for p in rig.pose.bones:
    p.rotation_mode = 'QUATERNION'

def attach(o):
    o.parent = rig
    o.matrix_parent_inverse = Matrix.Identity(4)
    o.matrix_basis = Matrix.Identity(4)
    mod = o.modifiers.new('V9 • M16A2 pose', 'ARMATURE')
    mod.object = rig

for o in parts:
    key = o['bind']
    if key not in bones:
        raise ValueError(f'Unknown bind bone {key} on {o.name}')
    o.vertex_groups.new(name=key).add(list(range(len(o.data.vertices))), 1.0, 'REPLACE')
    attach(o)
    o.hide_set(False)
    o.hide_render = False

# Build V9 bare arms/hands mesh with exact weights and packed PBR skin textures
me = bpy.data.meshes.new('V9 hands and arms')
me.from_pydata(skin['verts'].tolist(), [], skin['faces'].tolist())
me.update()
me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.ascontiguousarray(skin['uv'], 'f').ravel())
me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool))
hands = bpy.data.objects.new('V9_Hands_M16A2', me)
sc.collection.objects.link(hands)
for j, a in enumerate(skin['weights'].T):
    grp = hands.vertex_groups.new(name=bones[j])
    for i in np.where(a > 1e-5)[0]:
        grp.add([int(i)], float(a[i]), 'REPLACE')
attach(hands)

mat = bpy.data.materials.new('M_V9_Hands')
mat.use_nodes = True
tree = mat.node_tree; nodes = tree.nodes; links = tree.links
bs = next((n for n in nodes if n.type == 'BSDF_PRINCIPLED'), None)
if bs is None:
    bs = nodes.new('ShaderNodeBsdfPrincipled')
skin_dir = PRJ / 'SourceAssets/BareSkinV9M4_20261017/Work'
def load_tex(name, y, srgb=False):
    n = nodes.new('ShaderNodeTexImage')
    n.location = (-800, y)
    n.image = bpy.data.images.load(str(skin_dir / name))
    n.image.colorspace_settings.name = 'sRGB' if srgb else 'Non-Color'
    n.image.pack()
    return n

t_col = load_tex('T_M4SkinV9_Colour.png', 390, True)
mix = nodes.new('ShaderNodeMix')
mix.data_type = 'RGBA'
mix.blend_type = 'MULTIPLY'
mix.location = (-345, 330)
mix.inputs['Factor'].default_value = 1.0
mix.inputs['B'].default_value = (0.57, 0.525, 0.501, 1.0)
links.new(t_col.outputs[0], mix.inputs['A'])
links.new(mix.outputs['Result'], bs.inputs['Base Color'])
t_nrm = load_tex('normal_gl16.png', -190)
nmap = nodes.new('ShaderNodeNormalMap')
nmap.location = (-345, -220)
links.new(t_nrm.outputs[0], nmap.inputs['Color'])
links.new(nmap.outputs[0], bs.inputs['Normal'])
t_orm = load_tex('T_M4SkinV9_Masks.png', 100)
sep = nodes.new('ShaderNodeSeparateColor')
sep.location = (-325, 70)
links.new(t_orm.outputs[0], sep.inputs[0])
links.new(sep.outputs[1], bs.inputs['Roughness'])

# GPT R5 4K local index finger relief / knuckle blush / crease shadow layer (packed, non-destructive)
detail_png = OUT / 'T_R10_IndexDetail.png'
if detail_png.exists():
    base_sock = bs.inputs['Base Color'].links[0].from_socket
    norm_sock = bs.inputs['Normal'].links[0].from_socket
    rough_sock = bs.inputs['Roughness'].links[0].from_socket
    t_det = nodes.new('ShaderNodeTexImage')
    t_det.location = (-1320, -900)
    t_det.label = 'Index • joint relief / creases / tint'
    t_det.image = bpy.data.images.load(str(detail_png), check_existing=False)
    t_det.image.colorspace_settings.name = 'Non-Color'
    t_det.image.pack()
    t_det.image.filepath = '//T_R10_IndexDetail.png'
    t_det.extension = 'EXTEND'
    sep_det = nodes.new('ShaderNodeSeparateColor')
    sep_det.location = (-1000, -900)
    links.new(t_det.outputs['Color'], sep_det.inputs[0])
    bump = nodes.new('ShaderNodeBump')
    bump.location = (-280, -900)
    bump.inputs['Strength'].default_value = 0.75
    bump.inputs['Distance'].default_value = 0.033
    links.new(sep_det.outputs[0], bump.inputs['Height'])
    links.new(norm_sock, bump.inputs['Normal'])
    links.new(bump.outputs['Normal'], bs.inputs['Normal'])
    # Knuckle blush & crease shadow (Blender 5.1 ShaderNodeMix RGBA)
    def tint_rgba(src_sock, fac_sock, col3, x_pos, lbl):
        mx = nodes.new('ShaderNodeMix')
        mx.data_type = 'RGBA'
        mx.blend_type = 'MULTIPLY'
        mx.location = (x_pos, -620)
        mx.label = lbl
        mx.inputs['B'].default_value = (*col3, 1.0)
        links.new(fac_sock, mx.inputs['Factor'])
        links.new(src_sock, mx.inputs['A'])
        return mx.outputs['Result']
    c_blush = tint_rgba(base_sock, sep_det.outputs[2], (1.027, 0.939, 0.916), -700, 'Knuckle blush')
    c_crease = tint_rgba(c_blush, sep_det.outputs[1], (0.83, 0.78, 0.75), -440, 'Crease shadow')
    links.new(c_crease, bs.inputs['Base Color'])
    m_add = nodes.new('ShaderNodeMath')
    m_add.operation = 'MULTIPLY_ADD'
    m_add.location = (-360, -1160)
    m_add.inputs[1].default_value = 0.04
    links.new(sep_det.outputs[1], m_add.inputs[0])
    links.new(rough_sock, m_add.inputs[2])
    links.new(m_add.outputs[0], bs.inputs['Roughness'])

nodes.active = t_col
me.materials.append(mat)

# Camera driven by source tag_camera bone
cam = bpy.data.objects.new('M16A2 CAMERA', bpy.data.cameras.new('Source camera'))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.clip_start = 2.0
cam.data.clip_end = 240.0
cam.data.sensor_width = 36.0
cam.data.sensor_fit = 'HORIZONTAL'
copy_c = cam.constraints.new('COPY_TRANSFORMS')
copy_c.target = rig
copy_c.subtarget = 'Camera'

# Clean studio lighting for Blender preview
sc.world = bpy.data.worlds.new('M16A2 review')
sc.world.use_nodes = True
bg = next((n for n in sc.world.node_tree.nodes if n.type == 'BACKGROUND'), None)
if bg is not None:
    bg.inputs[0].default_value = (0.20, 0.24, 0.31, 1.0)
    bg.inputs[1].default_value = 0.78
for j, (pos, power, color) in enumerate([
    ((-42, -8, 59), 750, (1.0, 0.82, 0.68)),
    ((51, 51, 28), 530, (0.69, 0.81, 1.0)),
    ((0, 58, 9), 320, (1.0, 0.83, 0.64)),
]):
    lamp = bpy.data.lights.new('Panel ' + str(j), 'AREA')
    lamp.energy = power * 12
    lamp.shape = 'RECTANGLE'
    lamp.color = color
    lamp.size = 42
    lamp.size_y = 13
    light = bpy.data.objects.new(lamp.name, lamp)
    sc.collection.objects.link(light)
    light.location = pos
    light.rotation_euler = (Vector((0, 35, -13)) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()

# Blender 5.1 slotted Action + Channelbag builder
def bag_for(o, name):
    a = bpy.data.actions.new(name)
    a.use_fake_user = True
    slot = a.slots.new(id_type=o.id_type, name=o.name)
    bag = a.layers.new('Source').strips.new(type='KEYFRAME').channelbag(slot, ensure=True)
    return a, slot, bag

def curve(bag, path, index, x, y, constant=False):
    f = bag.fcurves.new(path, index=index)
    pts = f.keyframe_points
    pts.add(len(x))
    pts.foreach_set('co', np.stack([x, y], 1).astype('f').ravel())
    interp = 'CONSTANT' if constant else 'LINEAR'
    for pt in pts:
        pt.interpolation = interp
    f.update()

# GPT R5 V9_Index Shape Key + NLA track driving inspect right-index surface compensation
v9_idx_path = OUT / 'V9_Index.npz'
if v9_idx_path.exists():
    delta_d = np.load(v9_idx_path)
    hands.shape_key_add(name='Basis', from_mix=False)
    sk_idx = hands.shape_key_add(name='V9_Index', from_mix=False)
    extra_co = skin['verts'].copy()
    extra_co[delta_d['zone']] += delta_d['delta']
    sk_idx.data.foreach_set('co', np.ascontiguousarray(extra_co, 'f').ravel())
    keyset = hands.data.shape_keys
    sk_track = keyset.animation_data_create().nla_tracks.new()
    sk_track.name = 'V9 • index volume'
    for seg in segments:
        sname = seg['name']
        if sname != 'inspect':
            continue
        p_npz = np.load(JOB/'Clips'/v/'base'/(sname+'.npz'))
        if 'index_weight' not in p_npz.files:
            continue
        vals = p_npz['index_weight']
        sk_act, sk_slot, sk_bag = bag_for(keyset, 'V9_Fit_' + sname)
        curve(sk_bag, sk_idx.path_from_id('value'), 0, np.arange(1, len(vals) + 1), vals)
        sk_st = sk_track.strips.new(sname, seg['start'], sk_act)
        sk_st.action_slot = sk_slot
        sk_st.extrapolation = 'NOTHING'
        sk_st.blend_type = 'REPLACE'
        sk_st.use_auto_blend = False
        sk_st.action_frame_start = 1
        sk_st.action_frame_end = len(vals)
        sk_st.frame_start = seg['start']
        sk_st.frame_end = seg['end']

adt = rig.animation_data_create()
nla = adt.nla_tracks.new()
nla.name = 'M16A2 • V9 + attachments'

for ob in parts:
    if not ob['mag'] and not ob['grip']:continue
    act,slot,bag=bag_for(ob,'Show_'+ob.name)
    ob.animation_data_create();ob.animation_data.action=act;ob.animation_data.action_slot=slot
    xx=[s['start'] for s in segments]
    yy=[float(bool((ob['mag'] and ob['mag']!=s['mag']) or (ob['grip'] and ob['grip']!=s['grip']))) for s in segments]
    for path in ['hide_render','hide_viewport']:curve(bag,path,0,xx,yy,True)
variant=plan['variant']
lens, l_slot, l_bag = bag_for(cam.data, 'M16A2 | view angle')
cam.data.animation_data_create()
cam.data.animation_data.action = lens
cam.data.animation_data.action_slot = l_slot
curve(l_bag, 'lens', 0,
      [x['start'] for x in segments],
      [13.5 / math.tan(math.radians(x['fov'] / 2.0)) for x in segments], True)

sc.timeline_markers.clear()
seq = sc.sequence_editor_create()
registered = {}

for ordinal, seg in enumerate(segments):
    key = seg['name']
    start = seg['start']
    end = seg['end']
    L = end - start + 1
    if key not in registered:
        act, slot, bag = bag_for(rig, 'M16A2_' + key)
        act['Source'] = key
        act['Role'] = seg['title']
        act.asset_mark()
        act.use_frame_range = True
        act.frame_start = 1
        act.frame_end = L
        act.asset_data.description = f'M16A2 MW19 R6 / {seg["title"]} / 60 Hz'
        v = ch[start - 1:end]
        ticks = np.arange(1, L + 1)
        for j, bname in enumerate(bones):
            pb = rig.pose.bones[bname]
            for u, y in enumerate(v[:, j].T):
                if u == 7 and y.min() > 0.99999:
                    continue
                default = 1.0 if u in (3, 7) else 0.0
                if np.max(np.abs(y - default)) < 1e-7:
                    continue
                ix = np.array([0, L - 1]) if np.ptp(y) < 1e-7 else slice(None)
                path = pb.path_from_id('location' if u < 3 else 'rotation_quaternion' if u < 7 else 'scale')
                for axis in (range(3) if u == 7 else [u if u < 3 else u - 3]):
                    curve(bag, path, axis, ticks[ix], y[ix], u == 7)
        registered[key] = (act, slot)

    act, slot = registered[key]
    st = nla.strips.new(key, start, act)
    st.action_slot = slot
    st.blend_type = 'REPLACE'
    st.extrapolation = 'NOTHING'
    st.use_auto_blend = False
    st.blend_in = 0.0
    st.blend_out = 0.0
    st.action_frame_start = 1
    st.action_frame_end = L
    st.frame_start = start
    st.frame_end = end
    st.scale = 1.0
    sc.timeline_markers.new(f'{ordinal + 1:02d}  {seg["title"]}', frame=start)

    wav_path=JOB/'Audio'/variant/(seg['clip']+'.wav')
    if wav_path.exists():
        snd = seq.strips.new_sound(key, str(wav_path), channel=(ordinal % 12) + 1, frame_start=start)
        if not snd.sound.packed_file:
            snd.sound.pack()
        snd.sound.filepath = '//Audio/' + seg['clip'] + '.wav'
    print(f'NLA {ordinal + 1:02d} {key:20s} [{start:4d}..{end:4d}] ({L:4d}f)', flush=True)

sc.frame_set(segments[0]['start'])
bpy.context.view_layer.update()
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == 'VIEW_3D':
            v = area.spaces.active
            v.overlay.show_overlays = False
            v.clip_start = 0.05
            v.clip_end = 2000.0
            v.region_3d.view_perspective = 'CAMERA'
            v.shading.type = 'SOLID'
            v.shading.color_type = 'TEXTURE'


sc['Source']='FPSGAME M4A1 MW19 Game_R6c + R8 camera and calibrated V9 hands'
sc['Notes']='M16A2 '+variant+' / 32 source actions + extended magazine pair + two fire groups + five underbarrel profiles. Check Timeline.json for exact shot times.'
bpy.data.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/('M16A2_'+variant+'.blend')),compress=True,relative_remap=False)
print('MASTER_DONE',variant,len(segments),flush=True)
