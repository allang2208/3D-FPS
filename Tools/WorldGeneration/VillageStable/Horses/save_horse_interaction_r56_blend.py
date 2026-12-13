"""Build inspectable Blender 5.1 master scene for HorseInteractionR56:
  F:\FPSGAMEData\ArtProduction\HillsVillageStable\HorseInteractionR56\HorseInteractionR56_Master.blend
Includes SK_StableWarhorse + SK_Tack_Saddle_Mounted plus 60fps keyframed RiderR56_MountL joint markers
(using pure Blender mathutils — zero third-party deps).
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import bpy
from mathutils import Euler, Quaternion, Vector

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\HillsVillageStable\HorseInteractionR56")
OUT_BLEND = PROD_DIR / "HorseInteractionR56_Master.blend"

HORSE_FBX = r"D:\FPS3D\FPSGAME\SourceAssets\HillsVillageStable\HorsesR7\Exchange\SK_StableWarhorse.fbx"
SADDLE_FBX = r"D:\FPS3D\FPSGAME\SourceAssets\HillsVillageStable\HorseTackR52\Exchange\SK_Tack_Saddle_Mounted.fbx"

SADDLE_SOCKET = Vector((-8.60, 0.00, 167.36))
SEAT_WORLD = SADDLE_SOCKET + Vector((2.50, 0.00, 11.50))
CAP_R, CAP_H = 42.0, 96.0


def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / max(b - a, 1e-9)))
    return t * t * (3.0 - 2.0 * t)


def rider_mesh_xform(p: float):
    approach = Vector((SADDLE_SOCKET.x, SADDLE_SOCKET.y - (51.0 + CAP_R), CAP_H + 2.5))
    above = SEAT_WORLD + Vector((4.0, -34.0, 13.0))
    load = smoothstep(0.12, 0.26, p) * (1.0 - smoothstep(0.26, 0.44, p))
    loaded = approach - Vector((0.0, 0.0, 5.0 * load))
    stand = loaded.lerp(above, smoothstep(0.28, 0.60, p))
    cap = stand.lerp(SEAT_WORLD, smoothstep(0.54, 0.96, p))
    yaw = 68.0 + (-68.0) * smoothstep(0.30, 0.81, p)
    origin = cap + Vector((0.0, 0.0, -CAP_H))
    rot = Euler((0.0, 0.0, math.radians(yaw - 90.0)), "XYZ").to_quaternion()
    return origin, rot


def q_ue(xyzw):
    return Quaternion((xyzw[3], xyzw[0], xyzw[1], xyzw[2]))


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 60
    scene.frame_start = 0
    scene.frame_end = 102

    bpy.ops.import_scene.fbx(filepath=HORSE_FBX)
    bpy.ops.import_scene.fbx(filepath=SADDLE_FBX)

    col = bpy.data.collections.new("RiderR56_MountL_Ref")
    scene.collection.children.link(col)

    skel = json.loads((PROD_DIR / "Inputs" / "jason_skeleton.json").read_text(encoding="utf-8"))
    bones = skel["bones"]
    names = [b["name"] for b in bones]
    parent = {b["name"]: b["parent"] for b in bones}
    bind_cs_p = {b["name"]: Vector(b["cs_loc"]) for b in bones}
    bind_cs_r = {b["name"]: q_ue(b["cs_quat"]) for b in bones}
    bind_lp, bind_lr = {}, {}
    for bn in names:
        pn = parent[bn]
        if pn in bind_cs_p:
            pr_inv = bind_cs_r[pn].inverted()
            bind_lp[bn] = pr_inv @ (bind_cs_p[bn] - bind_cs_p[pn])
            bind_lr[bn] = pr_inv @ bind_cs_r[bn]
        else:
            bind_lp[bn] = bind_cs_p[bn].copy()
            bind_lr[bn] = bind_cs_r[bn].copy()

    clip = json.loads((PROD_DIR / "Clips" / "A_Jason_Mount_L.json").read_text(encoding="utf-8"))
    n_keys = int(clip["num_frames"])
    tracks = clip["tracks"]

    key_joints = [
        "pelvis", "spine_03", "spine_05", "head",
        "upperarm_l", "lowerarm_l", "hand_l",
        "upperarm_r", "lowerarm_r", "hand_r",
        "thigh_l", "calf_l", "foot_l", "ball_l",
        "thigh_r", "calf_r", "foot_r", "ball_r",
    ]
    empties = {}
    for jn in key_joints:
        em = bpy.data.objects.new(f"R56_{jn}", None)
        em.empty_display_type = "SPHERE"
        em.empty_display_size = 0.035 if ("hand" in jn or "ball" in jn or "pelvis" in jn) else 0.025
        col.objects.link(em)
        empties[jn] = em

    for fi in range(n_keys):
        u = fi / max(n_keys - 1, 1)
        o_m, r_m = rider_mesh_xform(u)
        cs_p, cs_r = {}, {}
        for bn in names:
            tr = tracks.get(bn)
            lp = Vector(tr["pos"][fi]) if tr else bind_lp[bn]
            lr = q_ue(tr["quat"][fi]) if tr else bind_lr[bn]
            pn = parent[bn]
            if pn in cs_p:
                cs_p[bn] = cs_p[pn] + (cs_r[pn] @ lp)
                cs_r[bn] = cs_r[pn] @ lr
            else:
                cs_p[bn] = lp.copy()
                cs_r[bn] = lr.copy()
        for jn in key_joints:
            pw = o_m + (r_m @ cs_p[jn])
            em = empties[jn]
            # UE Horse World (+X fwd, +Y right, +Z up, cm) -> Blender FBX (+Y fwd, -X right, +Z up, m)
            em.location = Vector((-pw.y * 0.01, pw.x * 0.01, pw.z * 0.01))
            em.keyframe_insert(data_path="location", frame=fi)

    OUT_BLEND.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))
    print(f"SAVED_BLENDER_MASTER: {OUT_BLEND} ({OUT_BLEND.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
