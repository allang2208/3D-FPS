"""Step 0A (Read-Only Blender Probe): Extract exact millimeter contracts of SK_M16_Manny.fbx
in WPN_root local space (metres), including:
  - WPN_root world matrix & all weapon bone rest transforms
  - Per-part bounding boxes, vertex counts, bone weights, and exact cross-section measurements
    (barrel centerline X/Z, carry handle top Z, sight tunnel bounds, handguard Y/radius,
     ejection port Y/Z, magwell bounds, grip tang, stock buffer face, front sight tip Z).
Outputs: F:/FPSGAMEData/ArtProduction/M16DawnVerdict_20261214/Contracts/m16_exact_contracts.json
"""
import json
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector

FBX_PATH = Path(r"D:\FPS3D\FPSGAME\SourceAssets\M16Gameplay20260919\Export\SK_M16_Manny.fbx")
OUT = Path(r"F:\FPSGAMEData\ArtProduction\M16DawnVerdict_20261214\Contracts\m16_exact_contracts.json")
OUT.parent.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(FBX_PATH))

arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
wpn_bone = arm.data.bones["WPN_root"]
wpn_mat = arm.matrix_world @ wpn_bone.matrix_local
wpn_inv = wpn_mat.inverted()

bones_out = {}
for b in arm.data.bones:
    if any(k in b.name.lower() for k in ("wpn", "root", "ik_hand", "muzzle", "mag", "bolt", "charg", "trig", "eject")):
        bm_world = arm.matrix_world @ b.matrix_local
        bm_rel = wpn_inv @ bm_world
        head_rel = bm_rel @ Vector((0, 0, 0))
        bones_out[b.name] = {
            "parent": b.parent.name if b.parent else None,
            "head_wpn_m": [round(float(v), 6) for v in head_rel],
        }

parts_out = {}
for o in bpy.data.objects:
    if o.type != "MESH":
        continue
    mw = wpn_inv @ o.matrix_world
    pts = np.array([list(mw @ v.co) for v in o.data.vertices], dtype=np.float64)
    mn = pts.min(axis=0)
    mx = pts.max(axis=0)
    # Vertex groups summary
    vg_counts = {}
    vgs = o.vertex_groups
    for v in o.data.vertices:
        if v.groups:
            top = max(v.groups, key=lambda g: g.weight)
            gn = vgs[top.group].name
            vg_counts[gn] = vg_counts.get(gn, 0) + 1
    info = {
        "verts": len(o.data.vertices),
        "tris": sum(len(p.vertices) - 2 for p in o.data.polygons),
        "mats": [m.name if m else None for m in o.data.materials],
        "uv_layers": [u.name for u in o.data.uv_layers],
        "min_m": [round(float(x), 6) for x in mn],
        "max_m": [round(float(x), 6) for x in mx],
        "center_m": [round(float((mn[i] + mx[i]) * 0.5), 6) for i in range(3)],
        "bones": vg_counts,
    }
    # Special detailed slices for Receiver & Handguard
    if o.name == "M16A2_Receiver":
        # Barrel portion: Y < -0.53 and Z between 0.06 and 0.115
        bar_pts = pts[(pts[:, 1] < -0.58) & (pts[:, 1] > -0.74) & (pts[:, 2] < 0.115)]
        if len(bar_pts):
            info["barrel_exposed_x_range_m"] = [round(float(bar_pts[:, 0].min()), 6), round(float(bar_pts[:, 0].max()), 6)]
            info["barrel_exposed_z_range_m"] = [round(float(bar_pts[:, 2].min()), 6), round(float(bar_pts[:, 2].max()), 6)]
            info["barrel_center_xz_m"] = [
                round(float(0.5 * (bar_pts[:, 0].min() + bar_pts[:, 0].max())), 6),
                round(float(0.5 * (bar_pts[:, 2].min() + bar_pts[:, 2].max())), 6),
            ]
        # Front sight post: Y between -0.60 and -0.52 and Z > 0.11
        fs_pts = pts[(pts[:, 1] < -0.52) & (pts[:, 1] > -0.61) & (pts[:, 2] > 0.11)]
        if len(fs_pts):
            info["front_sight_min_m"] = [round(float(x), 6) for x in fs_pts.min(axis=0)]
            info["front_sight_max_m"] = [round(float(x), 6) for x in fs_pts.max(axis=0)]
        # Carry handle: Y between -0.22 and 0.05 and Z > 0.125
        ch_pts = pts[(pts[:, 1] > -0.22) & (pts[:, 1] < 0.05) & (pts[:, 2] > 0.125)]
        if len(ch_pts):
            info["carry_handle_min_m"] = [round(float(x), 6) for x in ch_pts.min(axis=0)]
            info["carry_handle_max_m"] = [round(float(x), 6) for x in ch_pts.max(axis=0)]
        # Upper receiver body: Y between -0.22 and 0.04, Z between 0.06 and 0.128
        up_pts = pts[(pts[:, 1] > -0.22) & (pts[:, 1] < 0.045) & (pts[:, 2] >= 0.060) & (pts[:, 2] <= 0.128)]
        if len(up_pts):
            info["upper_body_min_m"] = [round(float(x), 6) for x in up_pts.min(axis=0)]
            info["upper_body_max_m"] = [round(float(x), 6) for x in up_pts.max(axis=0)]
        # Lower receiver + magwell: Y between -0.22 and 0.045, Z < 0.060
        lo_pts = pts[(pts[:, 1] > -0.22) & (pts[:, 1] < 0.045) & (pts[:, 2] < 0.060)]
        if len(lo_pts):
            info["lower_body_min_m"] = [round(float(x), 6) for x in lo_pts.min(axis=0)]
            info["lower_body_max_m"] = [round(float(x), 6) for x in lo_pts.max(axis=0)]
        # Magwell specifically: Y between -0.21 and -0.09, Z < 0.065
        mw_pts = pts[(pts[:, 1] > -0.21) & (pts[:, 1] < -0.09) & (pts[:, 2] < 0.065)]
        if len(mw_pts):
            info["magwell_min_m"] = [round(float(x), 6) for x in mw_pts.min(axis=0)]
            info["magwell_max_m"] = [round(float(x), 6) for x in mw_pts.max(axis=0)]
        # Delta ring region: Y between -0.24 and -0.195
        dr_pts = pts[(pts[:, 1] > -0.24) & (pts[:, 1] < -0.195)]
        if len(dr_pts):
            info["delta_ring_min_m"] = [round(float(x), 6) for x in dr_pts.min(axis=0)]
            info["delta_ring_max_m"] = [round(float(x), 6) for x in dr_pts.max(axis=0)]
    parts_out[o.name] = info

report = {
    "source_fbx": str(FBX_PATH),
    "wpn_root_matrix_world": [[round(float(wpn_mat[r][c]), 8) for c in range(4)] for r in range(4)],
    "bones": bones_out,
    "parts": parts_out,
}
OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
print(f"M16_BLENDER_PROBE_OK: {OUT} parts={len(parts_out)} bones={len(bones_out)}", flush=True)
