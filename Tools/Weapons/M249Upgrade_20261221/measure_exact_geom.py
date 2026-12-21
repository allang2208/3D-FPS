"""Measure exact sub-millimeter geometry on SK_M249_V7.fbx:
1. Exact barrel bore centerline (cylinder fit on M249_Factory_Barrel & M249_Factory_Muzzle)
2. Exact front sight hood & post tip coordinates
3. Exact flat Picatinny rail top plane & connected components of M249_Factory_Cover (verify riser split = 0 stray polys!)
4. Exact charging handle (M249_Factory_Tray) slot travel clearance when pulled back 11.55 cm along barrel/-Y
5. Exact WPN_root local coordinates & SightUp vector!
"""
import json, math
from pathlib import Path
from collections import defaultdict, deque
import bpy, bmesh
import numpy as np
from mathutils import Vector

FBX = Path(r"D:\FPS3D\FPSGAME\SourceAssets\M249Orpind20261107\Exports\SK_M249_V7.fbx")
OUT = Path(r"D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\Audit\m249_exact_geom_measure.json")

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(FBX), use_custom_normals=True)
arm = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"][0]
mesh = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
me = mesh.data
slots = [m.name if m else "" for m in me.materials]
M_w = mesh.matrix_world

# 1. Exact WPN_root bone matrix in world space (Blender meters)
# NOTE: In Blender FBX import, check bone matrix_local vs UE transform!
wpn_b = arm.data.bones["WPN_root"]
cov_b = arm.data.bones["PKM_Cover"]
chg_b = arm.data.bones["PKM_Charge"]
rs_b  = arm.data.bones["WPN_RearSight"]
fs_b  = arm.data.bones["WPN_FrontSight"]
mz_b  = arm.data.bones["WPN_SOCKET_Muzzle"]

def bone_world_cm(b):
    m = arm.matrix_world @ b.matrix_local
    return {
        "pos_cm": [round(x * 100.0, 4) for x in m.translation],
        "x_axis": [round(x, 6) for x in m.col[0][:3]],
        "y_axis": [round(x, 6) for x in m.col[1][:3]],
        "z_axis": [round(x, 6) for x in m.col[2][:3]],
    }

# 2. Measure barrel centerline (M249_Factory_Muzzle & M249_Factory_Barrel front tube)
bar_si = slots.index("M249_Factory_Barrel")
muz_si = slots.index("M249_Factory_Muzzle")
cov_si = slots.index("M249_Factory_Cover")
tray_si = slots.index("M249_Factory_Tray")
rec_si = slots.index("M249_Factory_Receiver")

def slot_world_verts_cm(si):
    vis = set()
    for p in me.polygons:
        if p.material_index == si:
            for vi in p.vertices:
                vis.add(vi)
    return np.array([(M_w @ me.vertices[vi].co)[:] for vi in vis]) * 100.0

muz_v = slot_world_verts_cm(muz_si)
bar_v = slot_world_verts_cm(bar_si)

# Muzzle flash hider center slices along Y
slices = {}
for y0, y1, lbl in [(45.0, 52.0, "barrel_mid"), (55.0, 59.0, "barrel_pre_fs"), (62.0, 64.2, "barrel_tip"), (65.0, 72.0, "muzzle_rear"), (74.0, 78.5, "muzzle_tip")]:
    pts = bar_v if "barrel" in lbl else muz_v
    m = (pts[:, 1] >= y0) & (pts[:, 1] <= y1)
    # exclude upper gas/sight/heatshield by filtering Z around bore [-3.5, +0.5]
    m2 = m & (pts[:, 2] >= -3.2) & (pts[:, 2] <= 0.3)
    sub = pts[m2]
    if len(sub):
        slices[lbl] = {
            "n": int(len(sub)),
            "x_mid": round(float(0.5 * (sub[:, 0].min() + sub[:, 0].max())), 4),
            "y_mid": round(float(sub[:, 1].mean()), 4),
            "z_mid": round(float(0.5 * (sub[:, 2].min() + sub[:, 2].max())), 4),
            "x_span": [round(float(sub[:, 0].min()), 3), round(float(sub[:, 0].max()), 3)],
            "z_span": [round(float(sub[:, 2].min()), 3), round(float(sub[:, 2].max()), 3)],
        }

# 3. Exact Front Sight Hood & Post geometry
fs_v = bar_v[(bar_v[:, 1] >= 59.5) & (bar_v[:, 1] <= 61.6) & (bar_v[:, 2] >= 1.8)]
# The circular hood is outer ring; the central vertical post sits inside X=[5.6, 6.4], Z=[3.0, 4.7]
post_v = fs_v[(fs_v[:, 0] >= 5.65) & (fs_v[:, 0] <= 6.35) & (fs_v[:, 2] >= 3.0) & (fs_v[:, 2] <= 4.7)]
# Find exact top of front sight post (highest Z in central narrow band X=[5.82, 6.16])
post_narrow = fs_v[(fs_v[:, 0] >= 5.82) & (fs_v[:, 0] <= 6.16) & (fs_v[:, 2] >= 3.2) & (fs_v[:, 2] <= 4.75)]
post_top_z = float(post_narrow[:, 2].max())
post_tip_v = post_narrow[post_narrow[:, 2] >= post_top_z - 0.15]
# Hood inner/outer ring center (Z > 2.55, all X)
hood_v = fs_v[fs_v[:, 2] >= 2.55]

fs_info = {
    "hood_x_range": [round(float(hood_v[:, 0].min()), 4), round(float(hood_v[:, 0].max()), 4)],
    "hood_x_mid": round(float(0.5 * (hood_v[:, 0].min() + hood_v[:, 0].max())), 4),
    "hood_y_range": [round(float(hood_v[:, 1].min()), 4), round(float(hood_v[:, 1].max()), 4)],
    "hood_z_range": [round(float(hood_v[:, 2].min()), 4), round(float(hood_v[:, 2].max()), 4)],
    "hood_z_mid": round(float(0.5 * (hood_v[:, 2].min() + hood_v[:, 2].max())), 4),
    "post_tip_x": round(float(post_tip_v[:, 0].mean()), 4),
    "post_tip_y": round(float(post_tip_v[:, 1].mean()), 4),
    "post_tip_z": round(float(post_top_z), 4),
    "post_tip_x_span": [round(float(post_tip_v[:, 0].min()), 4), round(float(post_tip_v[:, 0].max()), 4)],
}

# 4. Connected components of M249_Factory_Cover by welding vertices within 0.25mm!
cov_polys = [p.index for p in me.polygons if p.material_index == cov_si]
# Spatial hash grid at 0.25mm
CELL = 0.00025
grid = defaultdict(list)
v_pos = {}
for pi in cov_polys:
    for vi in me.polygons[pi].vertices:
        if vi not in v_pos:
            co = M_w @ me.vertices[vi].co
            v_pos[vi] = co
            key = (int(round(co.x / CELL)), int(round(co.y / CELL)), int(round(co.z / CELL)))
            grid[key].append(vi)

# Build welded vertex representative ID via union-find across 3x3x3 neighbor cells
parent = {vi: vi for vi in v_pos}
def find(a):
    while parent[a] != a:
        parent[a] = parent[parent[a]]
        a = parent[a]
    return a
def union(a, b):
    ra, rb = find(a), find(b)
    if ra != rb:
        parent[rb] = ra

for key, vis in grid.items():
    kx, ky, kz = key
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                nb = grid.get((kx+dx, ky+dy, kz+dz))
                if not nb: continue
                for a in vis:
                    pa = v_pos[a]
                    for b in nb:
                        if a < b and (pa - v_pos[b]).length <= 0.00025:
                            union(a, b)

# Build polygon adjacency via welded vertex IDs
w2p = defaultdict(list)
for pi in cov_polys:
    for vi in me.polygons[pi].vertices:
        w2p[find(vi)].append(pi)

visited = set()
components = []
for pi in cov_polys:
    if pi in visited:
        continue
    comp = []
    q = deque([pi])
    visited.add(pi)
    while q:
        cur = q.popleft()
        comp.append(cur)
        for vi in me.polygons[cur].vertices:
            for nxt in w2p[find(vi)]:
                if nxt not in visited:
                    visited.add(nxt)
                    q.append(nxt)
    pts = np.array([v_pos[vi][:] for p_i in comp for vi in me.polygons[p_i].vertices]) * 100.0
    components.append({
        "polys": len(comp),
        "min_cm": [round(float(x), 3) for x in pts.min(0)],
        "max_cm": [round(float(x), 3) for x in pts.max(0)],
        "mid_cm": [round(float(0.5*(pts[:,i].min()+pts[:,i].max())), 3) for i in range(3)],
    })
components.sort(key=lambda c: -c["polys"])

# Inspect flat rail top surface (Part with Y=[13.8, 24.7], Z=[0.7, 2.52]):
rail_v = np.array([v_pos[vi][:] for vi in v_pos]) * 100.0
rail_top = rail_v[(rail_v[:, 0] >= 4.2) & (rail_v[:, 0] <= 7.0) & (rail_v[:, 1] >= 13.8) & (rail_v[:, 1] <= 18.2) & (rail_v[:, 2] >= 2.2) & (rail_v[:, 2] <= 2.65)]
# Fit plane / line along the flat rail top!
rail_top_rear = rail_top[rail_top[:, 2] >= rail_top[:, 2].max() - 0.08]
rail_info = {
    "rear_top_x_range": [round(float(rail_top_rear[:, 0].min()), 4), round(float(rail_top_rear[:, 0].max()), 4)],
    "rear_top_x_mid": round(float(0.5*(rail_top_rear[:, 0].min()+rail_top_rear[:, 0].max())), 4),
    "rear_top_y_range": [round(float(rail_top_rear[:, 1].min()), 4), round(float(rail_top_rear[:, 1].max()), 4)],
    "rear_top_z_mean": round(float(rail_top_rear[:, 2].mean()), 4),
    "rear_top_z_max": round(float(rail_top_rear[:, 2].max()), 4),
}

# Check rail tilt vector (right vector across dovetail top: X vs Z slope!)
# Left edge of top rail vs right edge of top rail in Y=[14, 18]
left_rail = rail_top[rail_top[:, 0] <= rail_top[:, 0].min() + 0.35]
right_rail = rail_top[rail_top[:, 0] >= rail_top[:, 0].max() - 0.35]
rail_right_vec = Vector((
    float(right_rail[:, 0].mean() - left_rail[:, 0].mean()),
    0.0,
    float(right_rail[:, 2].mean() - left_rail[:, 2].mean()),
)).normalized()
rail_up_vec = Vector((0.0, 1.0, 0.0)).cross(rail_right_vec).normalized()
if rail_up_vec.z < 0:
    rail_up_vec = -rail_up_vec

# Measure charging handle track on receiver (Y=[10, 32], X=[6.5, 9.0], Z=[-3.5, 0.0])
tray_v = slot_world_verts_cm(tray_si)
rec_v = slot_world_verts_cm(rec_si)
track_v = rec_v[(rec_v[:, 0] >= 6.5) & (rec_v[:, 1] >= 8.0) & (rec_v[:, 1] <= 33.0) & (rec_v[:, 2] >= -4.0) & (rec_v[:, 2] <= 0.5)]

out = {
    "bones": {
        "WPN_root": bone_world_cm(wpn_b),
        "PKM_Cover": bone_world_cm(cov_b),
        "PKM_Charge": bone_world_cm(chg_b),
        "WPN_RearSight": bone_world_cm(rs_b),
        "WPN_FrontSight": bone_world_cm(fs_b),
        "WPN_SOCKET_Muzzle": bone_world_cm(mz_b),
    },
    "barrel_slices": slices,
    "front_sight": fs_info,
    "cover_components": components,
    "flat_rail_rear": rail_info,
    "rail_right_vec": [round(x, 6) for x in rail_right_vec],
    "rail_up_vec": [round(x, 6) for x in rail_up_vec],
    "charge_handle_bbox_cm": {
        "min": [round(float(x), 3) for x in tray_v.min(0)],
        "max": [round(float(x), 3) for x in tray_v.max(0)],
    },
    "receiver_right_track_bbox_cm": {
        "min": [round(float(x), 3) for x in track_v.min(0)],
        "max": [round(float(x), 3) for x in track_v.max(0)],
    },
}
OUT.write_text(json.dumps(out, indent=2), encoding="utf-8")
print("EXACT_GEOM_MEASURE_OK")
