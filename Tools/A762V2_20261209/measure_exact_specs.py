"""Measure exact cross-sections and axes of A762 parts in WPN_root metres from existing blends."""
import json
import bpy
import numpy as np
from mathutils import Matrix, Vector

out = {}

# 1) Measure seated handguard, barrel, gas tube, magazine curve, sights from Body.bin + frames.json
import sys
sys.path.insert(0, r"D:\FPS3D\FPSGAME\SourceAssets\A762ReceiverGrip20261001")
import geometry as G

h, p_bind, p_seated, t, m, uv, n, bone = G.body()

def slice_info(slot_name, axis, slices):
    sid = h["slots"].index(slot_name)
    sel = m == sid
    pts = p_seated[t[sel]].reshape(-1, 3) * 100.0  # cm
    res = []
    for v in slices:
        mask = np.abs(pts[:, axis] - v) < 0.35
        if mask.any():
            sub = pts[mask]
            res.append({
                "at": v,
                "x": [round(float(sub[:, 0].min()), 3), round(float(sub[:, 0].max()), 3)],
                "y": [round(float(sub[:, 1].min()), 3), round(float(sub[:, 1].max()), 3)],
                "z": [round(float(sub[:, 2].min()), 3), round(float(sub[:, 2].max()), 3)],
            })
    return res

out["barrel_gas_slices_y"] = slice_info("M_A762_FrontAssembly_Rebuilt", 1, [-51.0, -47.0, -42.0, -38.0, -35.0, -25.0, -15.0, -5.0])
out["upper_rec_slices_y"] = slice_info("M_A762_UpperReceiver03", 1, [-35.0, -25.0, -15.0, -5.0, 2.0, 6.0, 9.0, 11.0])
out["handguard_slices_y"] = slice_info("M_A762_Handguard03", 1, [-36.0, -33.0, -28.0, -23.0, -20.0])
out["mag_slices_z"] = slice_info("M_A762_Magazine_Rebuilt", 2, [2.5, 0.5, -2.0, -4.5, -7.0, -9.5, -12.0, -13.2])
out["stock_metal_slices_y"] = slice_info("M_A762_FactoryStock_Metal04", 1, [12.0, 16.0, 22.0, 28.0, 31.0])
out["stock_rubber_slices_z"] = slice_info("M_A762_FactoryStock_Rubber04", 2, [7.5, 5.0, 2.0, -1.0, -4.0])
out["rear_sight_base"] = slice_info("M_A762_RearSight03", 1, [3.0, 4.5, 5.6, 6.4])
out["front_sight_base"] = slice_info("M_A762_FrontSight_Rebuilt", 1, [-49.8, -49.1, -48.5])

# 2) Measure R09 grip & R08 receiver/trigger guard from A762_GripClearance09.blend
bpy.ops.wm.open_mainfile(filepath=r"D:\FPS3D\FPSGAME\SourceAssets\A762GripClearance20261001\A762_GripClearance09.blend")
grip_obj = bpy.data.objects.get("Body_ContinuousGrip08")
if grip_obj:
    gpts = np.array([list(v.co) for v in grip_obj.data.vertices]) * 100.0
    gslices = []
    for z in [0.8, 0.0, -1.2, -2.5, -4.0, -5.5, -7.0, -8.5, -9.5]:
        mask = np.abs(gpts[:, 2] - z) < 0.3
        if mask.any():
            sub = gpts[mask]
            gslices.append({
                "z": z,
                "x": [round(float(sub[:, 0].min()), 3), round(float(sub[:, 0].max()), 3)],
                "y": [round(float(sub[:, 1].min()), 3), round(float(sub[:, 1].max()), 3)],
            })
    out["r09_grip_slices_z"] = gslices

for oname in ["TriggerBlade", "Continuous_TriggerGuard", "Bolt_CleanCarrier", "Bolt_ChargingHandle", "Receiver_Left_ClosedSide", "Receiver_GripSeat", "CatchLever"]:
    ob = bpy.data.objects.get(oname)
    if ob:
        pts = np.array([list(v.co) for v in ob.data.vertices]) * 100.0
        out[f"r09_{oname}"] = {
            "x": [round(float(pts[:, 0].min()), 3), round(float(pts[:, 0].max()), 3)],
            "y": [round(float(pts[:, 1].min()), 3), round(float(pts[:, 1].max()), 3)],
            "z": [round(float(pts[:, 2].min()), 3), round(float(pts[:, 2].max()), 3)],
        }

# 3) Measure folding sights in local cm from Accessories05 blends or FBX
for sname in ["SM_A762_RearSight", "SM_A762_FrontSight"]:
    bp = rf"D:\FPS3D\FPSGAME\SourceAssets\A762Meshy20260920\Accessories05\{sname}.blend"
    try:
        bpy.ops.wm.open_mainfile(filepath=bp)
        for ob in bpy.data.objects:
            if ob.type == "MESH":
                pts = np.array([list(ob.matrix_world @ v.co) for v in ob.data.vertices])
                out[f"sight_{sname}_{ob.name}"] = {
                    "x": [round(float(pts[:, 0].min()), 4), round(float(pts[:, 0].max()), 4)],
                    "y": [round(float(pts[:, 1].min()), 4), round(float(pts[:, 1].max()), 4)],
                    "z": [round(float(pts[:, 2].min()), 4), round(float(pts[:, 2].max()), 4)],
                }
    except Exception as e:
        out[f"sight_{sname}_err"] = str(e)

# 4) Measure hand vertices in A_A762_idle frame 0 relative to WPN_root!
bpy.ops.wm.open_mainfile(filepath=r"D:\FPS3D\FPSGAME\SourceAssets\A762Meshy20260920\Accessories05\A762_AccessoryReady_Editable.blend")
arm = bpy.data.objects.get("SK_M4_Infima")
if arm and "A_A762_idle" in bpy.data.actions:
    arm.animation_data.action = bpy.data.actions["A_A762_idle"]
    try:
        arm.animation_data.action_slot = arm.animation_data.action.slots[0]
    except Exception:
        pass
    arm.data.pose_position = "POSE"
    bpy.context.scene.frame_set(0)
    bpy.context.view_layer.update()
    wpn_root_w = arm.matrix_world @ arm.pose.bones["WPN_root"].matrix
    wpn_inv = wpn_root_w.inverted()
    hand_bones = {}
    for bn in ["hand_l", "index_01_l", "index_03_l", "thumb_02_l", "thumb_03_l", "middle_02_l",
               "hand_r", "index_01_r", "index_02_r", "index_03_r", "thumb_02_r", "middle_02_r", "pinky_02_r"]:
        pb = arm.pose.bones.get(bn)
        if pb:
            p = (wpn_inv @ (arm.matrix_world @ pb.head)) * 100.0
            hand_bones[bn] = [round(p.x, 2), round(p.y, 2), round(p.z, 2)]
    out["idle_hand_bones_wpn_cm"] = hand_bones

with open(r"F:\FPSGAMEData\ArtProduction\A762V2_20261209\Contracts\a762_exact_geometry_specs.json", "w", encoding="utf-8") as f:
    json.dump(out, f, indent=2)
print("SPECS_DONE:", list(out.keys()))
