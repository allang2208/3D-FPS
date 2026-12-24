"""Extract the user-approved SVD left-hand magazine grasp from SVD_base_reload_LeftArm.blend (frame 220)
into unified SVD_MagA local cm coordinates (+X right, +Y fwd, +Z up) so we can inspect and test it directly!"""
from pathlib import Path
import json
import bpy
import numpy as np
from mathutils import Matrix

BLEND_PATH = Path(r'D:/FPS3D/FPSGAME/SourceAssets/SVDReloadLeftArm20260925/Blends/SVD_base_reload_LeftArm.blend')
print('EXISTS:', BLEND_PATH.exists())
if not BLEND_PATH.exists():
    raise SystemExit(0)

bpy.ops.wm.open_mainfile(filepath=str(BLEND_PATH), load_ui=False)
sc = bpy.context.scene
sc.frame_set(220)
bpy.context.view_layer.update()

arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
print('Armature:', arm.name, 'pose_pos:', arm.data.pose_position)
deps = bpy.context.evaluated_depsgraph_get()
arm_e = arm.evaluated_get(deps)

# Compute transform from this blend's WPN_SOCKET_Magazine pose -> our SVD_Body_Master.blend SVD_MagA local cm!
# Recall in SK_SVD_ModularStock.blend: SVD_MagA vertices in our unified cm came from
#   T_POSE_TO_CM @ M_mag_pose_in_stock_blend @ M_mag_rest_inv @ v_rest
# So in ANY animation on SK_M4_Infima, WPN_SOCKET_Magazine bone local space maps identically to SVD_MagA!
# Let's measure SM_SVD_Magazine vertices at frame 220 vs our SVD_MagA to compute exact rigid alignment M_src_to_ours!
mag_obj = bpy.data.objects.get('SM_SVD_Magazine')
if mag_obj is None:
    for o in bpy.data.objects:
        if 'mag' in o.name.lower() and o.type == 'MESH':
            mag_obj = o
            break
print('Mag object:', mag_obj.name if mag_obj else None)

# Also check WPN_SOCKET_Magazine rest & pose
pb_mag = arm_e.pose.bones['WPN_SOCKET_Magazine']
db_mag = arm.data.bones['WPN_SOCKET_Magazine']
M_mag_pose = arm_e.matrix_world @ pb_mag.matrix
M_mag_rest = arm.matrix_world @ db_mag.matrix_local

# Compare evaluated mag mesh bounds in WPN_SOCKET_Magazine rest frame
# In SK_SVD_ModularStock.blend, let's compute the exact rigid transform from M_mag_pose -> our SVD_MagA cm frame!
# First check mag mesh bounds in M_mag_pose.inverted() space (in meters -> x100 cm):
oe = mag_obj.evaluated_get(deps)
me = oe.to_mesh()
pts_w = np.array([tuple(oe.matrix_world @ v.co) for v in me.vertices], dtype='d')
oe.to_mesh_clear()

# Transform pts_w into M_mag_pose local (then x100):
M_inv = M_mag_pose.inverted()
pts_loc = np.array([tuple((M_inv @ Matrix.Translation(p)).translation) for p in pts_w]) * 100.0
print('Frame 220 mag in WPN_SOCKET_Magazine bone space (cm): min=', np.round(pts_loc.min(0),2).tolist(), 'max=', np.round(pts_loc.max(0),2).tolist())

# Now inspect hand_l & finger bone positions in WPN_SOCKET_Magazine bone space (cm)!
LH_BONES = [
    'lowerarm_l', 'hand_l',
    'thumb_01_l', 'thumb_02_l', 'thumb_03_l',
    'index_metacarpal_l', 'index_01_l', 'index_02_l', 'index_03_l',
    'middle_metacarpal_l', 'middle_01_l', 'middle_02_l', 'middle_03_l',
    'ring_metacarpal_l', 'ring_01_l', 'ring_02_l', 'ring_03_l',
    'pinky_metacarpal_l', 'pinky_01_l', 'pinky_02_l', 'pinky_03_l',
]
print('\nLeft hand bones at frame 220 in WPN_SOCKET_Magazine bone space (cm):')
bone_mats_in_magbone = {}
for bn in LH_BONES:
    pb = arm_e.pose.bones[bn]
    M_b = arm_e.matrix_world @ pb.matrix
    M_rel = M_inv @ M_b
    # Scale translation to cm
    M_cm = np.array(M_rel, dtype='d')
    M_cm[:3, 3] *= 100.0
    bone_mats_in_magbone[bn] = M_cm.tolist()
    if bn in ('hand_l', 'thumb_02_l', 'thumb_03_l', 'index_02_l', 'index_03_l', 'middle_02_l', 'middle_03_l', 'ring_02_l', 'ring_03_l', 'pinky_02_l', 'pinky_03_l'):
        print(f'  {bn:18s}: {np.round(M_cm[:3, 3], 2).tolist()}')

# Also open SK_SVD_ModularStock.blend to get the EXACT rigid matrix mapping WPN_SOCKET_Magazine bone space -> SVD_Body_Master SVD_MagA cm space!
bpy.ops.wm.open_mainfile(filepath=r'D:/FPS3D/FPSGAME/SourceAssets/SVDRefinedFinish20260923/SK_SVD_ModularStock.blend', load_ui=False)
arm2 = bpy.data.objects['SK_M4_Infima']
arm2.data.pose_position = 'POSE'
bpy.context.view_layer.update()
deps2 = bpy.context.evaluated_depsgraph_get()
arm2_e = arm2.evaluated_get(deps2)
M_arm2 = arm2.matrix_world.copy()
M_wpn_rest2 = M_arm2 @ arm2.data.bones['WPN_root'].matrix_local
M_wpn_pose2 = arm2_e.matrix_world @ arm2_e.pose.bones['WPN_root'].matrix
T_POSE_TO_CM = Matrix.Scale(100.0, 4) @ Matrix.Translation(-M_wpn_rest2.translation) @ (M_wpn_rest2 @ M_wpn_pose2.inverted())
M_mag_pose2 = arm2_e.matrix_world @ arm2_e.pose.bones['WPN_SOCKET_Magazine'].matrix

# A point p_cm in WPN_SOCKET_Magazine bone space (scaled by 100) maps to SVD_Body_Master cm space by:
#   p_m = p_cm / 100
#   p_our_cm = T_POSE_TO_CM @ M_mag_pose2 @ p_m
# Since T_POSE_TO_CM scales by 100, the pure rigid 4x4 in cm is:
M_b2cm = np.array(T_POSE_TO_CM @ M_mag_pose2, dtype='d')
# Wait: T_POSE_TO_CM has scale 100 on upper-left 3x3! Divide rotation part by 100 so it operates directly on cm vectors!
M_rigid_cm = np.eye(4, dtype='d')
M_rigid_cm[:3, :3] = M_b2cm[:3, :3] / 100.0
M_rigid_cm[:3, 3] = M_b2cm[:3, 3]

print('\nM_rigid_cm det=', round(float(np.linalg.det(M_rigid_cm[:3, :3])), 6))
# Verify transformed mag bounds match SVD_MagA!
pts_check = (pts_loc @ M_rigid_cm[:3, :3].T) + M_rigid_cm[:3, 3]
print('Check transformed mag bounds vs SVD_MagA [-1.39,6.75,-9.47]..[1.96,16.82,0.73]:')
print('  min=', np.round(pts_check.min(0), 2).tolist(), 'max=', np.round(pts_check.max(0), 2).tolist())

# Save the transformed user-approved grasp bones in SVD_MagA cm space!
# Also record Manny rest-bone matrices so we can convert Manny bone frame -> UE5 V9 bone frame cleanly!
out_approved = {}
print('\nUser-approved left hand at frame 220 in SVD_MagA unified cm space:')
for bn, M_cm_list in bone_mats_in_magbone.items():
    M_our = M_rigid_cm @ np.array(M_cm_list, dtype='d')
    out_approved[bn] = M_our.tolist()
    if bn in ('hand_l', 'thumb_02_l', 'thumb_03_l', 'index_02_l', 'index_03_l', 'middle_02_l', 'middle_03_l', 'ring_02_l', 'ring_03_l', 'pinky_02_l', 'pinky_03_l'):
        print(f'  {bn:18s}: {np.round(M_our[:3, 3], 2).tolist()}')

# Also extract Manny rest-pose bone matrices in cm (for converting Manny local axes -> V9 bind axes!)
arm2.data.pose_position = 'REST'
bpy.context.view_layer.update()
rest_manny = {}
for bn in LH_BONES:
    db = arm2.data.bones[bn]
    M_r = np.array(arm2.matrix_world @ db.matrix_local, dtype='d')
    M_r[:3, 3] *= 100.0
    rest_manny[bn] = M_r.tolist()

Path(r'D:/FPS3D/FPSGAME/Work/SVD_MW19_GMod_20261222/approved_svd_mag_grasp_raw.json').write_text(
    json.dumps(dict(bones_in_mag_cm=out_approved, manny_rest_cm=rest_manny), indent=2),
    encoding='utf8'
)
print('APPROVED_GRASP_EXTRACTED_OK')
