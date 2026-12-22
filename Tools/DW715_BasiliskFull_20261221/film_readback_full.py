"""Read back DW715_BasiliskFull_R1.blend for GPU offline review + read-only existing DW715_PalmClearance_speed_0 reload demo.

Never writes to any .blend file.
"""
from pathlib import Path
import json
import sys
import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths_full import *

D = job / 'Film'
D.mkdir(exist_ok=True, parents=True)
plan = json.loads((assets / 'Timeline.json').read_text(encoding='utf8'))

bpy.ops.wm.open_mainfile(filepath=str(assets / 'DW715_BasiliskFull_R1.blend'), load_ui=False)
sc = bpy.context.scene
sc.frame_set(plan['clips'][0]['start'])
dg = bpy.context.evaluated_depsgraph_get()
rig = sc.objects[model]
skin = sc.objects[arms]

mats = []
gun = {}
names = []


def points(geo):
    x = np.empty(len(geo.vertices) * 3, 'f')
    geo.vertices.foreach_get('co', x)
    return x.reshape(-1, 3)


def cm(m):
    a = np.array(m, dtype='f')
    a[:3, 3] *= 100.0
    return a


def topology(g):
    g.calc_loop_triangles()
    tri = np.array([v.loops[:] for v in g.loop_triangles], dtype='i')
    idx = np.empty(len(g.loops), 'i')
    g.loops.foreach_get('vertex_index', idx)
    uv = np.zeros((len(idx), 2), 'f')
    if g.uv_layers.active:
        g.uv_layers.active.data.foreach_get('uv', uv.ravel())
    no = np.empty((len(idx), 3), 'f')
    g.corner_normals.foreach_get('vector', no.ravel())
    return tri, idx, uv, no


for mat in skin.data.materials:
    if mat and mat.node_tree:
        for nd in mat.node_tree.nodes:
            if nd.type == 'TEX_IMAGE' and nd.image and nd.image.packed_file:
                fname = nd.image.filepath.replace('\\', '/').split('/')[-1]
                (D / fname).write_bytes(nd.image.packed_file.data)

me = skin.data
t, idx, uv, no = topology(me)
sides = np.array([
    int(skin.vertex_groups[max(v.groups, key=lambda a: a.weight).group].name.endswith('_l')) if v.groups else -1
    for v in me.vertices
])
mi = np.array([v.material_index for v in me.loop_triangles])
np.savez(
    D / 'hands.npz',
    tri=t,
    vi=idx,
    uv=uv,
    mid=mi,
    ma=np.array([m.name for m in me.materials]),
    side=sides,
)

for ob in sc.objects:
    if ob.type != 'MESH' or ob == skin or ob.hide_render or not len(ob.data.vertices):
        continue
    group = max(ob.data.vertices[0].groups, key=lambda x: x.weight)
    bone = ob.vertex_groups[group.group].name
    if bone not in names:
        names.append(bone)
    g = ob.data
    tr = cm(rig.data.bones[bone].matrix_local.inverted() @ rig.matrix_world.inverted() @ ob.matrix_world)
    tri, vi, uv, no = topology(g)
    vs = points(g) * 100.0 @ tr[:3, :3].T + tr[:3, 3]
    ns = no @ np.linalg.inv(tr[:3, :3])
    buf = np.column_stack((vs[vi], ns, uv)).astype('f')
    slots = np.array([a.material_index for a in g.loop_triangles])
    for j in np.unique(slots):
        atlas = g.materials[j].name.split('_')[-1]
        if atlas not in mats:
            mats.append(atlas)
        key = '%d_%s' % (names.index(bone), atlas)
        gun.setdefault(key, []).append(buf[tri[slots == j].ravel()])

np.savez(D / 'metal.npz', **{k: np.vstack(v) for k, v in gun.items()})
print('GUN_BONES', names, 'MATS', mats, flush=True)

cams = [sc.camera, next(x for x in sc.objects if x.type == 'CAMERA' and x != sc.camera)]
(D / 'scene.json').write_text(
    json.dumps(
        dict(
            names=names,
            mats=mats,
            lens=[c.data.lens for c in cams],
            sensor=[c.data.sensor_width for c in cams],
            n=len(me.vertices),
        ),
        indent=2,
    ),
    encoding='utf8',
)

hi_fps_keys = {
    'charge_hip', 'charge_ads', 'draw_first', 'ads_in', 'ads_out',
    'fire', 'fire_ads', 'inspect', 'inspect_empty',
    'super_sprint_in', 'super_sprint_loop', 'super_sprint_out',
}

for c in plan['clips']:
    key = c['key']
    begin, end = c['start'], c['end']
    step = 1 if key in hi_fps_keys else 3
    frames = np.arange(begin, end + 1, step)
    if frames[-1] != end:
        frames = np.append(frames, end)
    data = np.empty((len(frames), len(me.vertices), 3), 'f')
    m = np.empty((len(frames), len(names) + 2, 4, 4), 'f')
    fl = np.empty(len(frames), 'f')
    tr = cm(skin.matrix_world)
    for i, f in enumerate(frames):
        sc.frame_set(int(f))
        rigged = rig.evaluated_get(dg)
        data[i] = points(skin.evaluated_get(dg).data) * 100.0 @ tr[:3, :3].T + tr[:3, 3]
        m[i] = [cm(rigged.matrix_world @ rigged.pose.bones[n].matrix) for n in names] + [
            cm(v.evaluated_get(dg).matrix_world) for v in cams
        ]
        fl[i] = cams[0].evaluated_get(dg).data.lens
    np.savez(D / (key + '.npz'), p=data, m=m, frames=frames, lens=fl)
    wp_i = names.index('WPN_root')
    print(f"READBACK {key:20s} n={len(frames):4d} step={step} lens={fl[0]:.2f}->{fl[-1]:.2f} wpn0={np.round(m[0, wp_i, :3, 3], 1)}", flush=True)

# Read-only evaluation of existing DW715_PalmClearance_speed_0 reload for live reload transition proof!
sc.frame_set(plan['clips'][4]['start'])
cam_hip = cm(cams[0].evaluated_get(dg).matrix_world)
hip_lens_val = float(cams[0].evaluated_get(dg).data.lens)
cam_mech_rel = np.linalg.inv(cm(rig.evaluated_get(dg).matrix_world @ rig.evaluated_get(dg).pose.bones['WPN_root'].matrix)) @ cm(cams[1].evaluated_get(dg).matrix_world)

bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False)
sc2 = bpy.context.scene
rig2 = bpy.data.objects[model]
skin2 = bpy.data.objects[arms]
act_rel = bpy.data.actions['DW715_PalmClearance_speed_0']
ad2 = rig2.animation_data_create()
ad2.use_nla = False
ad2.action = act_rel
if hasattr(act_rel, 'slots') and len(act_rel.slots):
    ad2.action_slot = act_rel.slots[0]
dg2 = bpy.context.evaluated_depsgraph_get()
f0, f1 = int(act_rel.frame_range[0]), int(act_rel.frame_range[1])
frames_r = np.arange(f0, f1 + 1, 1)
data_r = np.empty((len(frames_r), len(skin2.data.vertices), 3), 'f')
m_r = np.empty((len(frames_r), len(names) + 2, 4, 4), 'f')
tr2 = cm(skin2.matrix_world)
for i, f in enumerate(frames_r):
    sc2.frame_set(int(f))
    rigged2 = rig2.evaluated_get(dg2)
    data_r[i] = points(skin2.evaluated_get(dg2).data) * 100.0 @ tr2[:3, :3].T + tr2[:3, 3]
    wp_m = cm(rigged2.matrix_world @ rigged2.pose.bones['WPN_root'].matrix)
    m_r[i] = [cm(rigged2.matrix_world @ rigged2.pose.bones[n].matrix) for n in names] + [
        cam_hip,
        (wp_m @ cam_mech_rel).astype('f'),
    ]
# Scale frame indices by 3 so film_full.py computes hz = 180 // 3 = 60 Hz automatically!
np.savez(D / 'existing_reload_demo.npz', p=data_r, m=m_r, frames=frames_r * 3, lens=np.full(len(frames_r), hip_lens_val, dtype='f'))
print(f"READBACK existing_reload_demo n={len(frames_r)} (60Hz) wpn0={np.round(m_r[0, names.index('WPN_root'), :3, 3], 2)} wpn1={np.round(m_r[-1, names.index('WPN_root'), :3, 3], 2)}", flush=True)
print('READBACK_ALL_DONE', flush=True)
