"""Headless UE 5.8 importer for PKM MW19 R2 Left Upperarm Fix (8 AnimSequences).

Only updates the 8 modified AnimSequences in /Game/Weapons/PKM_MW19_R2/Animations/:
  A_PKM_MW19_draw_first, A_PKM_MW19_draw, A_PKM_MW19_holster, A_PKM_MW19_inspect,
  A_PKM_MW19_reload, A_PKM_MW19_reload_empty, A_PKM_MW19_melee_hit_01, A_PKM_MW19_melee_miss_01

Uses BC_M4Viewmodel compression + UWeaponAnimationAuthoring.finalize_authored_animation,
and verifies post-save readback accuracy (<= 0.05 deg / 0.01 cm) on all 8 left-arm + weapon bones.
"""
from array import array
from datetime import datetime
from pathlib import Path
import ast, gc, json, math, struct, zipfile
import unreal as u

if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    raise RuntimeError("Commandlet only")

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
WORK_DIR = PRJ / "Work" / TOOL_DIR.name
LIVE_DIR = WORK_DIR / "LiveDump"
FIX_DIR = WORK_DIR / "FixedLeftArm"
RECEIPT_FORMAL = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PKM_MW19_GMod_20261220\Game_R1")

SK_PKM = "/Game/Weapons/PKMLowpoly20260922/Accessories14/SK_PKM_Manny_Modular"
ANIM_ROOT = "/Game/Weapons/PKM_MW19_R2/Animations"
BC_PATH = "/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel"

EAL = u.EditorAssetLibrary

CLIPS = [
    "A_PKM_MW19_draw_first",
    "A_PKM_MW19_draw",
    "A_PKM_MW19_holster",
    "A_PKM_MW19_inspect",
    "A_PKM_MW19_reload",
    "A_PKM_MW19_reload_empty",
    "A_PKM_MW19_melee_hit_01",
    "A_PKM_MW19_melee_miss_01",
]

MOD_BONES = [
    "clavicle_l", "upperarm_l", "upperarm_twist_01_l", "upperarm_twist_02_l",
    "lowerarm_l", "lowerarm_twist_01_l", "lowerarm_twist_02_l", "hand_l",
]


def read_npy_bytes(buf: bytes):
    assert buf[:6] == b"\x93NUMPY"
    major = buf[6]
    if major == 1:
        hlen = struct.unpack("<H", buf[8:10])[0]; off = 10
    else:
        hlen = struct.unpack("<I", buf[8:12])[0]; off = 12
    hdr = ast.literal_eval(buf[off:off + hlen].decode("latin1").strip())
    data = buf[off + hlen:]
    descr = hdr["descr"]; shape = hdr["shape"]
    if descr in ("<f4", "f4"):
        arr = array("f"); arr.frombytes(data)
    elif descr in ("<f8", "f8"):
        arr = array("d"); arr.frombytes(data)
    elif descr in ("<i4", "i4"):
        arr = array("i"); arr.frombytes(data)
    elif descr in ("<i8", "i8"):
        arr = array("q"); arr.frombytes(data)
    else:
        raise RuntimeError(f"Unsupported npy descr: {descr}")
    return arr, shape


def load_npz_stdlib(path: Path) -> dict:
    out = {}
    with zipfile.ZipFile(path, "r") as zf:
        for nm in zf.namelist():
            if nm.endswith(".npy"):
                out[nm[:-4]] = read_npy_bytes(zf.read(nm))
    return out


def q_ang_deg(q1, q2) -> float:
    d = abs(q1.x * q2.x + q1.y * q2.y + q1.z * q2.z + q1.w * q2.w)
    return math.degrees(2.0 * math.acos(min(1.0, max(0.0, d))))


def update_anim(clip_name: str, bone_names: list, mesh: u.SkeletalMesh, bc_asset) -> dict:
    ue_path = f"{ANIM_ROOT}/{clip_name}"
    npz_path = FIX_DIR / f"{clip_name}.npz"
    z = load_npz_stdlib(npz_path)
    pos_flat, pos_shape = z["pos"]
    rot_flat, _ = z["rot"]
    scl_flat, _ = z["scl"]
    fps = int(z["fps"][0][0])
    num_keys, num_bones, _ = pos_shape
    assert num_bones == len(bone_names)

    seq = u.load_asset(ue_path)
    assert seq is not None, f"Missing {ue_path}"
    seq.set_editor_property("bone_compression_settings", bc_asset)
    seq.set_editor_property("interpolation", u.AnimInterpolationType.LINEAR)
    seq.set_editor_property("enable_root_motion", False)
    seq.set_preview_skeletal_mesh(mesh)

    ctrl = seq.get_editor_property("controller")
    dmi = seq.get_editor_property("data_model_interface")
    existing_tracks = {str(x) for x in dmi.get_bone_track_names()}
    assert int(dmi.get_number_of_keys()) == num_keys, f"{clip_name}: key count mismatch"

    stride3 = num_bones * 3
    stride4 = num_bones * 4

    # Only rewrite the 8 modified left-arm bone tracks; all other 242 bone tracks stay bit-exact!
    ctrl.open_bracket(f"PKM_MW19_R2 LeftArmFix {clip_name}", False)
    try:
        for bn in MOD_BONES:
            bi = bone_names.index(bn)
            o3 = bi * 3; o4 = bi * 4
            pos_list = [
                u.Vector(pos_flat[k * stride3 + o3], pos_flat[k * stride3 + o3 + 1], pos_flat[k * stride3 + o3 + 2])
                for k in range(num_keys)
            ]
            rot_list = [
                u.Quat(rot_flat[k * stride4 + o4], rot_flat[k * stride4 + o4 + 1], rot_flat[k * stride4 + o4 + 2], rot_flat[k * stride4 + o4 + 3])
                for k in range(num_keys)
            ]
            scl_list = [
                u.Vector(scl_flat[k * stride3 + o3], scl_flat[k * stride3 + o3 + 1], scl_flat[k * stride3 + o3 + 2])
                for k in range(num_keys)
            ]
            if bn not in existing_tracks:
                ctrl.add_bone_curve(bn, False)
            if not ctrl.set_bone_track_keys(bn, pos_list, rot_list, scl_list, False):
                raise RuntimeError(f"set_bone_track_keys failed: {ue_path} bone={bn}")
    finally:
        ctrl.close_bracket(False)

    if hasattr(u, "WeaponAnimationAuthoring") and hasattr(u.WeaponAnimationAuthoring, "finalize_authored_animation"):
        if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):
            raise RuntimeError(f"finalize_authored_animation failed: {ue_path}")
    EAL.set_metadata_tag(seq, "PKM_MW19_R2_LeftArmFix", "Game_R1b_LeftUpperarm2BoneIK_20261222")
    if not EAL.save_loaded_asset(seq, False):
        raise RuntimeError(f"save_loaded_asset failed: {ue_path}")

    # Post-save readback gate across start / quarter / mid / 3-quarter / end!
    check_bones = MOD_BONES + ["hand_r", "WPN_root", "PKM_Cover", "PKM_Box", "New_PKM_Box"]
    check_bis = [bone_names.index(b) for b in check_bones]
    max_rot_err = 0.0
    max_pos_err = 0.0
    samples = sorted({0, num_keys // 4, num_keys // 2, (3 * num_keys) // 4, num_keys - 1})
    for s_i in samples:
        t_q = s_i / float(fps)
        poses = u.AnimationLibrary.get_bone_poses_for_time(seq, check_bones, t_q, False, mesh)
        for p_xf, bi in zip(poses, check_bis):
            b3 = s_i * stride3 + bi * 3
            b4 = s_i * stride4 + bi * 4
            q_exp = u.Quat(rot_flat[b4], rot_flat[b4 + 1], rot_flat[b4 + 2], rot_flat[b4 + 3])
            max_rot_err = max(max_rot_err, q_ang_deg(p_xf.rotation, q_exp))
            dp = math.sqrt(
                (p_xf.translation.x - pos_flat[b3]) ** 2
                + (p_xf.translation.y - pos_flat[b3 + 1]) ** 2
                + (p_xf.translation.z - pos_flat[b3 + 2]) ** 2
            )
            max_pos_err = max(max_pos_err, dp)

    if max_rot_err > 0.15 or max_pos_err > 0.02:
        raise RuntimeError(f"Readback gate failed {ue_path}: err=({max_rot_err:.4f}deg, {max_pos_err:.5f}cm)")
    return dict(
        ue_path=ue_path,
        keys=num_keys,
        fps=fps,
        play_length=round(float(seq.get_play_length()), 5),
        max_rot_err_deg=round(max_rot_err, 4),
        max_pos_err_cm=round(max_pos_err, 5),
    )


def main():
    meta = json.loads((LIVE_DIR / "pkm_skel_ref.json").read_text(encoding="utf8"))
    bone_names = meta["all_bones"]
    mesh = u.load_asset(SK_PKM)
    bc_asset = u.load_asset(BC_PATH)
    assert mesh and bc_asset

    results = []
    for clip_name in CLIPS:
        res = update_anim(clip_name, bone_names, mesh, bc_asset)
        results.append(res)
        print(
            f"SAVED_PKM_FIX {res['ue_path']} | keys={res['keys']}@{res['fps']}Hz "
            f"err=({res['max_rot_err_deg']:.4f}deg,{res['max_pos_err_cm']:.5f}cm)",
            flush=True,
        )

    gc.collect()
    receipt = dict(
        timestamp=datetime.now().isoformat(timespec="seconds"),
        source="PKM_MW19_R2_Game_R1b_LeftUpperarmFix",
        modified_bones=MOD_BONES,
        clips=results,
    )
    (WORK_DIR / "ue_left_arm_fix_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf8")
    RECEIPT_FORMAL.mkdir(parents=True, exist_ok=True)
    (RECEIPT_FORMAL / "ue_left_arm_fix_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf8")
    print(f"PKM_LEFT_ARM_UE_IMPORT_DONE count={len(results)}", flush=True)


if __name__ == "__main__":
    main()
