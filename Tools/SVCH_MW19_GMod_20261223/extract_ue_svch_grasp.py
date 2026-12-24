"""Extract the EXACT user-approved UE SVCh left-hand magazine grasp (and left-bolt grasp) from
`SourceAssets/SVCHReplacement20261018/LeftBolt20261019/SVCH_LeftBolt_ReloadGrip_Editable.blend`
directly into SVCh dead-level unified cm space (`SVCH_MagA` local frame) so our MW19 SCAR-17
reloads reuse the EXACT UE SVCh magazine hand pose with zero wrist twist and zero air gaps!"""
from pathlib import Path
import json
import bpy
import numpy as np
from mathutils import Matrix, Vector

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name
SRC_BLEND = PRJ / 'SourceAssets/SVCHReplacement20261018/LeftBolt20261019/SVCH_LeftBolt_ReloadGrip_Editable.blend'

LEFT_HAND_BONES = [
    'hand_l',
    'thumb_01_l', 'thumb_02_l', 'thumb_03_l',
    'index_metacarpal_l', 'index_01_l', 'index_02_l', 'index_03_l',
    'middle_metacarpal_l', 'middle_01_l', 'middle_02_l', 'middle_03_l',
    'ring_metacarpal_l', 'ring_01_l', 'ring_02_l', 'ring_03_l',
    'pinky_metacarpal_l', 'pinky_01_l', 'pinky_02_l', 'pinky_03_l',
]


def main():
    bpy.ops.wm.open_mainfile(filepath=str(SRC_BLEND), load_ui=False)
    sc = bpy.context.scene
    arm_wpn = bpy.data.objects['SK_M4_Infima']
    arm_v9  = bpy.data.objects['SVCH_NativeV9_EditableRig']
    obj_mag = bpy.data.objects['SVCH_New_mag']

    # Compute exact static transform from WPN_SOCKET_Magazine rest pose -> SVCH_Body_Master dead-level cm!
    arm_wpn.data.pose_position = 'REST'
    bpy.context.view_layer.update()
    w0_rest = arm_wpn.matrix_world @ arm_wpn.data.bones['WPN_root'].head_local
    T_WORLD_TO_DEAD_CM = Matrix.Scale(100.0, 4) @ Matrix.Translation(-w0_rest)

    # In REST, SVCH_New_mag vertices in dead-level cm = T_WORLD_TO_DEAD_CM @ obj_mag.matrix_world @ v.co
    # And WPN_SOCKET_Magazine world matrix in REST is:
    M_mag_bone_rest_w = arm_wpn.matrix_world @ arm_wpn.data.bones['WPN_SOCKET_Magazine'].matrix_local
    M_wpn_bone_rest_w = arm_wpn.matrix_world @ arm_wpn.data.bones['WPN_root'].matrix_local

    # Switch back to POSE mode on SVCH_LeftBolt_NativeV9_reload_empty
    arm_wpn.data.pose_position = 'POSE'
    arm_v9.data.pose_position = 'POSE'
    arm_wpn.animation_data.action = bpy.data.actions['SVCH_LeftBolt_Weapon_reload_empty']
    arm_v9.animation_data.action  = bpy.data.actions['SVCH_LeftBolt_NativeV9_reload_empty']

    # Load pure-numpy V9 bind from Animation/Bind.npz + Library.json (zero scipy needed inside Blender!)
    lib = json.loads((WORK / 'Animation/Library.json').read_text(encoding='utf8'))
    bind_npz = np.load(WORK / 'Animation/Bind.npz')
    v9_bones = lib['tracks']
    bidx = {n: i for i, n in enumerate(v9_bones)}
    v9_bind = bind_npz['bind'].astype('d')
    v9_ref = bind_npz['vertices'].astype('d')
    v9_wts = bind_npz['weights'].astype('d')
    # Parent indices from V9_Retarget_Base_A Target.json
    tmeta = json.loads(Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DesertEagleArt20261216\V9_Retarget_Base_A\Target.json').read_text(encoding='utf8'))
    bind_parents = [bidx[p] if p in bidx else -1 for p in tmeta['parents']]
    V9_PAR_LOCAL = {n: np.linalg.inv(v9_bind[bind_parents[bidx[n]]]) @ v9_bind[bidx[n]]
                    for n in v9_bones if bind_parents[bidx[n]] >= 0}

    arm_v9.data.pose_position = 'REST'
    bpy.context.view_layer.update()
    rig_rest = {}
    for bn in LEFT_HAND_BONES + ['lowerarm_l', 'upperarm_l']:
        b = arm_v9.data.bones[bn]
        Mw = arm_v9.matrix_world @ b.matrix_local
        M_cm = np.array(Mw, dtype='d')
        M_cm[:3, 3] *= 100.0
        rig_rest[bn] = M_cm

    p_h_rig = rig_rest['hand_l'][:3, 3]
    p_m_rig = rig_rest['middle_01_l'][:3, 3]
    p_h_m   = v9_bind[bidx['hand_l'], :3, 3]
    p_m_m   = v9_bind[bidx['middle_01_l'], :3, 3]
    print('LEN hand->mid01: rig=', round(float(np.linalg.norm(p_m_rig - p_h_rig)), 3),
          'motion.bind=', round(float(np.linalg.norm(p_m_m - p_h_m)), 3), flush=True)

    def build_hand_frame(d_dict, is_motion=False):
        def gp(bn):
            return v9_bind[bidx[bn], :3, 3] if is_motion else d_dict[bn][:3, 3]
        vf = gp('middle_01_l') - gp('hand_l'); vf /= np.linalg.norm(vf)
        vl = gp('index_01_l') - gp('ring_01_l'); vl /= np.linalg.norm(vl)
        vn = np.cross(vf, vl); vn /= np.linalg.norm(vn)
        vl = np.cross(vn, vf)
        return np.stack([vf, vl, vn], axis=-1)

    F_rig_h = build_hand_frame(rig_rest, False)
    F_mot_h = build_hand_frame(None, True)
    R_off = {}
    R_off['hand_l'] = (rig_rest['hand_l'][:3, :3].T @ F_rig_h) @ (v9_bind[bidx['hand_l'], :3, :3].T @ F_mot_h).T

    def child_dir(bn, use_mot):
        if bn.endswith('_03_l'):
            if use_mot:
                return v9_bind[bidx[bn], :3, 1].copy()
            b = arm_v9.data.bones[bn]
            v = np.array((arm_v9.matrix_world.to_3x3() @ (b.tail_local - b.head_local)), dtype='d')
            return v / np.linalg.norm(v)
        nxt = bn.replace('_metacarpal_', '_01_').replace('_01_', '_02_').replace('_02_', '_03_')
        if bn == 'hand_l': nxt = 'middle_01_l'
        if use_mot:
            v = v9_bind[bidx[nxt], :3, 3] - v9_bind[bidx[bn], :3, 3]
        else:
            v = rig_rest[nxt][:3, 3] - rig_rest[bn][:3, 3]
        return v / np.linalg.norm(v)

    for bn in LEFT_HAND_BONES:
        if bn == 'hand_l':
            continue
        f_r = child_dir(bn, False); n_r = F_rig_h[:, 2]
        n_r = n_r - np.dot(n_r, f_r) * f_r; n_r /= np.linalg.norm(n_r)
        F_r = np.stack([np.cross(f_r, n_r), f_r, n_r], axis=-1)

        f_m = child_dir(bn, True); n_m = F_mot_h[:, 2]
        n_m = n_m - np.dot(n_m, f_m) * f_m; n_m /= np.linalg.norm(n_m)
        F_m = np.stack([np.cross(f_m, n_m), f_m, n_m], axis=-1)

        R_off[bn] = (rig_rest[bn][:3, :3].T @ F_r) @ (v9_bind[bidx[bn], :3, :3].T @ F_m).T

    arm_v9.data.pose_position = 'POSE'
    arm_wpn.data.pose_position = 'POSE'

    def extract_at(frame_num, ref_bone_name):
        sc.frame_set(frame_num)
        bpy.context.view_layer.update()
        M_ref_pose_w = arm_wpn.matrix_world @ arm_wpn.pose.bones[ref_bone_name].matrix
        M_ref_rest_w = arm_wpn.matrix_world @ arm_wpn.data.bones[ref_bone_name].matrix_local
        T_w_to_ref_dead_cm = T_WORLD_TO_DEAD_CM @ M_ref_rest_w @ M_ref_pose_w.inverted()
        T_np = np.array(T_w_to_ref_dead_cm, dtype='d')
        R_T = T_np[:3, :3] / 100.0

        hd = {}
        for bn in LEFT_HAND_BONES:
            pb = arm_v9.pose.bones[bn]
            Mw = np.array(arm_v9.matrix_world @ pb.matrix, dtype='d')
            p_dead = (T_np @ np.append(Mw[:3, 3], 1.0))[:3]
            R_dead = R_T @ Mw[:3, :3] @ R_off[bn]
            M_dead = np.eye(4, dtype='d'); M_dead[:3, :3] = R_dead; M_dead[:3, 3] = p_dead
            hd[bn] = M_dead

        floc = {}
        hd_fixed = {'hand_l': hd['hand_l'].copy()}
        for bn in LEFT_HAND_BONES[1:]:
            fj = bidx[bn]; pn = v9_bones[bind_parents[fj]]
            Rl = hd[pn][:3, :3].T @ hd[bn][:3, :3]
            floc[bn] = Rl
            pm = hd_fixed[pn]
            m = np.eye(4, dtype='d')
            m[:3, 3] = pm[:3, 3] + pm[:3, :3] @ V9_PAR_LOCAL[bn][:3, 3]
            m[:3, :3] = pm[:3, :3] @ Rl
            hd_fixed[bn] = m

        return hd_fixed, floc

    out = {}
    for fnum in (180, 200, 220, 235):
        hd, fl = extract_at(fnum, 'WPN_SOCKET_Magazine')
        print(f'UE_MAG f{fnum:3d}: hand_l={np.round(hd["hand_l"][:3,3],2).tolist()} '
              f'idx3={np.round(hd["index_03_l"][:3,3],2).tolist()} mid3={np.round(hd["middle_03_l"][:3,3],2).tolist()} '
              f'th3={np.round(hd["thumb_03_l"][:3,3],2).tolist()}', flush=True)
        out[f'ue_svch_mag10_f{fnum}'] = dict(
            hand_in_ref=hd['hand_l'].tolist(),
            finger_locals={k: v.tolist() for k, v in fl.items()},
        )

    for fnum in (285, 305, 315):
        hd, fl = extract_at(fnum, 'WPN_bolt')
        print(f'UE_BOLT f{fnum:3d}: hand_l={np.round(hd["hand_l"][:3,3],2).tolist()} '
              f'idx2={np.round(hd["index_02_l"][:3,3],2).tolist()} idx3={np.round(hd["index_03_l"][:3,3],2).tolist()} '
              f'th3={np.round(hd["thumb_03_l"][:3,3],2).tolist()}', flush=True)
        out[f'ue_svch_bolt_f{fnum}'] = dict(
            hand_in_ref=hd['hand_l'].tolist(),
            finger_locals={k: v.tolist() for k, v in fl.items()},
        )

    out_p = WORK / 'ue_svch_reference_grasps.json'
    out_p.write_text(json.dumps(out, indent=2), encoding='utf8')
    print(f'SAVED_UE_REF_GRASPS -> {out_p}', flush=True)


if __name__ == '__main__':
    main()
