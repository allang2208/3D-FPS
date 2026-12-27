"""Extract exact UE component-space WPN_root recoil tracks for single-wield,
left-two-hand, and mixed-offhand DW715 & RSh-12 fire animations (plus a
cross-check against existing DualRevolversMW19Recoil.inl MW19RevolverMotion0).

Run via UE 5.8 -NullRHI:
  UnrealEditor-Cmd.exe D:/FPS3D/FPSGAME/FPSGAME.uproject -run=pythonscript
    -script="D:/FPS3D/FPSGAME/Tools/Weapons/RevolverRecoilCalibration_20261227/extract_revolver_recoil_ue.py"
    -NullRHI -NoSound -Unattended -NoSplash
"""
import json
import math
from pathlib import Path
import unreal as u

OUT_DIR = Path(r"D:\FPS3D\FPSGAME\Work\RevolverRecoilCalibration_20261227")
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_JSON = OUT_DIR / "raw_tracks.json"


def get_chain_to_bone(mesh_path: str, target_bone: str = "WPN_root"):
    sk = u.load_asset(mesh_path)
    if not sk:
        raise RuntimeError(f"Failed to load skeletal mesh: {mesh_path}")
    # Spawn transient SkeletalMeshActor to query exact skeleton bone hierarchy
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    actor = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0))
    comp = actor.skeletal_mesh_component
    comp.set_skeletal_mesh_asset(sk)
    n = comp.get_num_bones()
    names = [str(comp.get_bone_name(i)) for i in range(n)]
    parent_map = {}
    for bn in names:
        p = str(comp.get_parent_bone(bn))
        parent_map[bn] = p if (p and p != "None" and p != bn) else None
    actors_sub.destroy_actor(actor)
    if target_bone not in parent_map:
        raise RuntimeError(f"Bone {target_bone} not found in {mesh_path}")
    chain = []
    cur = target_bone
    while cur is not None:
        chain.append(cur)
        cur = parent_map[cur]
    chain.reverse()
    return sk, chain


def eval_bone_comp(seq, sk, chain, t_sec: float):
    """Evaluate target bone (chain[-1]) in exact UE component space at time t_sec."""
    poses = u.AnimationLibrary.get_bone_poses_for_time(seq, chain, t_sec, False, sk)
    acc = poses[0]
    for xf in poses[1:]:
        acc = u.MathLibrary.compose_transforms(xf, acc)
    return acc


def quat_mul(a, b):
    # Hamilton product a * b (both as [x, y, z, w])
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return [
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
        aw * bw - ax * bx - ay * by - az * bz,
    ]


def quat_inv(q):
    x, y, z, w = q
    n2 = x * x + y * y + z * z + w * w
    return [-x / n2, -y / n2, -z / n2, w / n2]


def quat_to_rotvec(q):
    x, y, z, w = q
    n = math.sqrt(x * x + y * y + z * z + w * w)
    if n < 1e-12:
        return [0.0, 0.0, 0.0]
    x, y, z, w = x / n, y / n, z / n, w / n
    if w < 0.0:
        x, y, z, w = -x, -y, -z, -w
    sin_half = math.sqrt(x * x + y * y + z * z)
    if sin_half < 1e-10:
        return [0.0, 0.0, 0.0]
    angle = 2.0 * math.atan2(sin_half, w)
    s = angle / sin_half
    return [x * s, y * s, z * s]


def extract_clip(tag: str, mesh_path: str, fire_path: str, ref_path: str):
    sk, chain = get_chain_to_bone(mesh_path, "WPN_root")
    fire_seq = u.load_asset(fire_path)
    ref_seq = u.load_asset(ref_path)
    if not fire_seq:
        raise RuntimeError(f"Failed to load fire anim: {fire_path}")
    if not ref_seq:
        raise RuntimeError(f"Failed to load ref anim: {ref_path}")

    play_len = float(fire_seq.get_play_length())
    dmi = getattr(fire_seq, "data_model", None)
    if dmi is not None:
        fr = dmi.get_frame_rate()
        fps = float(fr.numerator) / float(max(1, fr.denominator))
        n_keys = int(dmi.get_number_of_keys())
    else:
        n_keys = int(u.AnimationLibrary.get_num_frames(fire_seq))
        fps = float(max(1, n_keys - 1)) / max(1e-4, play_len)

    # Reference pose at frame 0 of idle/aim_idle
    ref_xf = eval_bone_comp(ref_seq, sk, chain, 0.0)
    ref_p = [ref_xf.translation.x, ref_xf.translation.y, ref_xf.translation.z]
    ref_q = [ref_xf.rotation.x, ref_xf.rotation.y, ref_xf.rotation.z, ref_xf.rotation.w]
    ref_q_inv = quat_inv(ref_q)

    # Sample at exact 60 Hz uniform grid matching FPlayer::Sample(ClipTime / Length * (Count - 1))
    # (If source is 60 Hz, samples align 1:1 with authored keys; if 180 Hz, resample cleanly to 60 Hz!)
    target_hz = 60.0
    n_samples = max(2, int(round(play_len * target_hz)) + 1)
    samples = []
    max_shift = 0.0
    max_rot_deg = 0.0
    for i in range(n_samples):
        t = (play_len * i) / float(n_samples - 1)
        xf = eval_bone_comp(fire_seq, sk, chain, t)
        p = [xf.translation.x - ref_p[0], xf.translation.y - ref_p[1], xf.translation.z - ref_p[2]]
        q = [xf.rotation.x, xf.rotation.y, xf.rotation.z, xf.rotation.w]
        # Left-multiplied component-space delta: Q_rel * Q_ref = Q_fire -> Q_rel = Q_fire * Q_ref^-1
        q_rel = quat_mul(q, ref_q_inv)
        rv = quat_to_rotvec(q_rel)
        samples.append(p + rv)
        sh = math.sqrt(p[0] ** 2 + p[1] ** 2 + p[2] ** 2)
        rd = math.degrees(math.sqrt(rv[0] ** 2 + rv[1] ** 2 + rv[2] ** 2))
        if sh > max_shift:
            max_shift = sh
        if rd > max_rot_deg:
            max_rot_deg = rd

    u.log(
        f"[RevolverRecoil] {tag}: src_fps={fps:.1f} src_keys={n_keys} len={play_len:.4f}s "
        f"out_samples={n_samples}@60Hz maxShift={max_shift:.2f}cm maxTurn={max_rot_deg:.2f}deg"
    )
    return {
        "tag": tag,
        "mesh": mesh_path,
        "fire_path": fire_seq.get_path_name(),
        "ref_path": ref_seq.get_path_name(),
        "chain": chain,
        "src_fps": fps,
        "src_keys": n_keys,
        "play_len": play_len,
        "hz": target_hz,
        "count": n_samples,
        "max_shift_cm": round(max_shift, 4),
        "max_turn_deg": round(max_rot_deg, 4),
        "samples": samples,
    }


def main():
    specs = [
        # Self-verification against DualRevolversMW19Recoil.inl MW19RevolverMotion0!
        (
            "VERIFY_Dual_DW715_r",
            "/Game/Weapons/PistolDualWield20260914/DW715/r/SK_Dual_DW715_r",
            "/Game/Weapons/DualRevolversMW19_20261220/DW715/r/Animations/A_Dual_DW715_r_fire",
            "/Game/Weapons/DualRevolversMW19_20261220/DW715/r/Animations/A_Dual_DW715_r_idle",
        ),
        # 1. Single-wield BasiliskFullR1 hip fire (shared by DW715 & RSH-12)
        (
            "Single_Basilisk_fire",
            "/Game/Weapons/DanWesson715/Chrome20260914/SK_DW715_Manny",
            "/Game/Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_fire",
            "/Game/Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_idle",
        ),
        # 2. Single-wield BasiliskFullR1 ADS fire (DW715)
        (
            "Single_Basilisk_fire_ads",
            "/Game/Weapons/DanWesson715/Chrome20260914/SK_DW715_Manny",
            "/Game/Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_fire_ads",
            "/Game/Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_aim_idle",
        ),
        # 3. Left-Two-Hand lone DW715
        (
            "LeftTwoHand_DW715_fire",
            "/Game/Weapons/DanWesson715/Chrome20260914/SK_DW715_Manny",
            "/Game/Weapons/PistolLeftTwoHand20261020/DW715/A_LeftTwoHand_DW715_fire",
            "/Game/Weapons/PistolLeftTwoHand20261020/DW715/A_LeftTwoHand_DW715_idle",
        ),
        # 4. Left-Two-Hand lone RSH-12
        (
            "LeftTwoHand_RSH12_fire",
            "/Game/Weapons/RSH12/Native71520261003/single/SK_RSH12_Manny",
            "/Game/Weapons/PistolLeftTwoHand20261020/RSH12/A_LeftTwoHand_RSH12_fire",
            "/Game/Weapons/PistolLeftTwoHand20261020/RSH12/A_LeftTwoHand_RSH12_idle",
        ),
        # 5. Mixed-offhand left DW715 / RSH-12 (staff/kukri + offhand revolver)
        (
            "MixedOffhand_DW715_l_fire",
            "/Game/Weapons/PistolDualWield20260914/DW715/l/SK_Dual_DW715_l",
            "/Game/Weapons/PistolDualWield20260914/DW715/l/NaturalAimV3/Animations/A_Dual_DW715_l_fire",
            "/Game/Weapons/PistolDualWield20260914/DW715/l/NaturalAimV3/Animations/A_Dual_DW715_l_idle",
        ),
        # 5b. Check RSH-12 left mesh with same clip to confirm identical WPN_root delta
        (
            "VERIFY_MixedOffhand_RSH12_l_fire",
            "/Game/Weapons/RSH12/Native71520261003/l/SK_Dual_RSH12_l",
            "/Game/Weapons/PistolDualWield20260914/DW715/l/NaturalAimV3/Animations/A_Dual_DW715_l_fire",
            "/Game/Weapons/PistolDualWield20260914/DW715/l/NaturalAimV3/Animations/A_Dual_DW715_l_idle",
        ),
    ]
    results = {}
    for tag, mesh_p, fire_p, ref_p in specs:
        results[tag] = extract_clip(tag, mesh_p, fire_p, ref_p)

    OUT_JSON.write_text(json.dumps(results, indent=2), encoding="utf-8")
    u.log(f"[RevolverRecoil] WROTE {len(results)} tracks -> {OUT_JSON}")


if __name__ == "__main__":
    main()
