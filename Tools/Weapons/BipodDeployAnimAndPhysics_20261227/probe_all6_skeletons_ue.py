"""Read-only UE 5.8 probe of all 6 bipod weapons' live skeletons, idle[0] poses,
and QJB-201's reference bipod_in / bipod_out animations for unified 6-weapon rollout."""
import json
from pathlib import Path
import unreal as u

OUT_DIR = Path(r"D:\FPS3D\FPSGAME\Work\BipodDeployAnimAndPhysics_20261227")
OUT_DIR.mkdir(parents=True, exist_ok=True)

WEAPONS = {
    "lmg201": {
        "mesh": "/Game/Weapons/LMG201/Cover10/SK_LMG201_Cover10",
        "idle": "/Game/Weapons/LMG201_MW19_R5/Animations/A_LMG201_MW19_idle",
        "out_dir": "/Game/Weapons/LMG201_MW19_R5/Animations",
        "prefix": "A_LMG201_MW19_",
        "amp": 1.00,
    },
    "pkm": {
        "mesh": "/Game/Weapons/PKMLowpoly20260922/Accessories14/SK_PKM_Manny_Modular",
        "idle": "/Game/Weapons/PKM_MW19_R2/Animations/A_PKM_MW19_idle",
        "out_dir": "/Game/Weapons/PKM_MW19_R2/Animations",
        "prefix": "A_PKM_MW19_",
        "amp": 1.00,
    },
    "m249": {
        "mesh": "/Game/Weapons/M249/SK_M249_V7",
        "idle": "/Game/Weapons/M249_MW19_R2/Animations/A_M249_MW19_idle",
        "out_dir": "/Game/Weapons/M249_MW19_R2/Animations",
        "prefix": "A_M249_MW19_",
        "amp": 1.00,
    },
    "m24": {
        "mesh": "/Game/Weapons/M24/MotionMagazine20261027/SK_M24_MotionV9",
        "idle": "/Game/Weapons/M24_MW19_20261223/Animations/A_M24_MW19_idle",
        "out_dir": "/Game/Weapons/M24_MW19_20261223/Animations",
        "prefix": "A_M24_MW19_",
        "amp": 0.85,
    },
    "svd": {
        "mesh": "/Game/Weapons/SVDDragunov20260922/StockAdapter20260923/SK_SVD_ModularStock",
        "idle": "/Game/Weapons/SVD_MW19_20261223/Animations/A_SVD_MW19_idle",
        "out_dir": "/Game/Weapons/SVD_MW19_20261223/Animations",
        "prefix": "A_SVD_MW19_",
        "amp": 0.85,
    },
    "svch": {
        "mesh": "/Game/Weapons/SVCH/Replacement20261018/RealSights20261019/SK_SVCH_RealFoldingSights",
        "idle": "/Game/Weapons/SVCH_MW19_20261223/Animations/A_SVCH_MW19_idle",
        "out_dir": "/Game/Weapons/SVCH_MW19_20261223/Animations",
        "prefix": "A_SVCH_MW19_",
        "amp": 0.85,
    },
}

def tf_to_dict(tf):
    t = tf.translation
    q = tf.rotation
    s = tf.scale3d
    return {
        "p": [float(t.x), float(t.y), float(t.z)],
        "q": [float(q.x), float(q.y), float(q.z), float(q.w)],
        "s": [float(s.x), float(s.y), float(s.z)],
    }

def dump_skeleton_and_idle(wcfg):
    mesh = u.load_asset(wcfg["mesh"])
    idle = u.load_asset(wcfg["idle"])
    assert mesh is not None, f"Missing mesh {wcfg['mesh']}"
    assert idle is not None, f"Missing idle {wcfg['idle']}"
    skel = mesh.skeleton
    # Use SkeletonModifier to inspect exact bone hierarchy & reference pose
    mod = u.SkeletonModifier()
    mod.set_skeletal_mesh(mesh)
    bone_names = [str(n) for n in mod.get_all_bone_names()]
    bones = {}
    for bn in bone_names:
        par = str(mod.get_parent_name(u.Name(bn)))
        ref_tf = mod.get_bone_transform(u.Name(bn), False)
        bones[bn] = {
            "parent": par if par and par != "None" else "",
            "ref": tf_to_dict(ref_tf),
        }
    # Sample idle frame 0 local pose for every bone present in the sequence (case-insensitive FName match!)
    dmi = idle.get_editor_property("data_model_interface")
    track_names_lo = {str(n).lower() for n in dmi.get_bone_track_names()}
    idle0 = {}
    for bn in bone_names:
        if bn.lower() in track_names_lo:
            tf = u.AnimationLibrary.get_bone_pose_for_frame(idle, bn, 0, False)
            idle0[bn] = tf_to_dict(tf)
        else:
            idle0[bn] = bones[bn]["ref"]
    return {
        "mesh": wcfg["mesh"],
        "skeleton": skel.get_path_name(),
        "idle": wcfg["idle"],
        "out_dir": wcfg["out_dir"],
        "prefix": wcfg["prefix"],
        "amp": wcfg["amp"],
        "bone_names": bone_names,
        "bones": bones,
        "idle0": idle0,
    }

def dump_lmg201_bipod_clips():
    out = {}
    for nm in ("bipod_in", "bipod_out"):
        seq = u.load_asset(f"/Game/Weapons/LMG201_MW19_R5/Animations/A_LMG201_MW19_{nm}")
        assert seq is not None
        nf = int(u.AnimationLibrary.get_num_frames(seq))
        dur = float(seq.get_play_length())
        dmi = seq.get_editor_property("data_model_interface")
        track_names_lo = {str(n).lower() for n in dmi.get_bone_track_names()}
        # Dump full keyframe transforms for WPN_root and arm/hand chain
        want = [
            "SK_M4_Infima", "VM_Root", "root", "pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05",
            "ik_hand_root", "ik_hand_gun", "WPN_root",
            "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l",
            "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r",
        ]
        tracks = {}
        for bn in want:
            if bn.lower() in track_names_lo:
                tracks[bn] = [tf_to_dict(u.AnimationLibrary.get_bone_pose_for_frame(seq, bn, f, False)) for f in range(nf)]
        out[nm] = {"frames": nf, "dur": dur, "tracks": tracks}
    return out

result = {
    "weapons": {k: dump_skeleton_and_idle(v) for k, v in WEAPONS.items()},
    "lmg201_ref": dump_lmg201_bipod_clips(),
}
out_file = OUT_DIR / "all6_probe.json"
out_file.write_text(json.dumps(result), encoding="utf-8")
print(f"ALL6_PROBE_DONE {out_file} weapons={len(result['weapons'])}")
for k, w in result["weapons"].items():
    print(f"  {k:8s} bones={len(w['bone_names'])} skel={w['skeleton']}")
