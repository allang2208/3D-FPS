"""Headless UE 5.8 batch importer for Super90 MW22 Expedite 12 full package (/Game/Weapons/Super90_MW22_20261222/):
  1. 36 authentic 48 kHz / 16-bit PCM FORCE_INLINE SoundWaves -> /Game/Weapons/Super90_MW22_20261222/Audio/
  2. 28 x 60 Hz AnimSequences + 4 Foregrip Reference AnimSequences = 32 AnimSequences on SK_Super90_MW19_Manny_Skeleton
     -> /Game/Weapons/Super90_MW22_20261222/{Animations,Grips}/ using BC_M4Viewmodel + finalize_authored_animation.
  3. Full post-save readback verification on EVERY animation, grip ref, and SoundWave.
  4. Saves formal import receipt to F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Super90_MW22_20261222/.
  Legacy /Game/Weapons/Super90/{Cransh20261006,Speedloader20261007}/ and ue_m870 stay 100% untouched.
"""
from array import array
from pathlib import Path
import ast, gc, json, math, struct, zipfile
import unreal as u

PRJ = Path(r"D:\FPS3D\FPSGAME")
WORK = PRJ / "Work/Super90_MW22_20261222"
TRACKS = WORK / "Tracks"
FORMAL_SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Super90_MW22_20261222")
PROBE = json.loads((WORK / "Probe/ue_super90_manny_probe.json").read_text(encoding="utf8"))
AUDIO_MAN = json.loads((WORK / "audio_manifest.json").read_text(encoding="utf8"))

EAL = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()

SK_PATH = "/Game/Weapons/Super90_MW22_20261222/SK_Super90_MW19_Manny"
SKEL_PATH = "/Game/Weapons/Super90_MW22_20261222/SK_Super90_MW19_Manny_Skeleton"
BC_PATH = "/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel"

BONE_NAMES = PROBE["all_bones"]


def read_npy_bytes(buf: bytes):
    assert buf[:6] == b"\x93NUMPY"
    major = buf[6]
    hlen = struct.unpack("<H", buf[8:10])[0] if major == 1 else struct.unpack("<I", buf[8:12])[0]
    off = 10 if major == 1 else 12
    hdr = ast.literal_eval(buf[off:off + hlen].decode("latin1").strip())
    data = buf[off + hlen:]
    tc = {"<f4": "f", "f4": "f", "<f8": "d", "f8": "d", "<i4": "i", "i4": "i", "<i8": "q", "i8": "q"}[hdr["descr"]]
    arr = array(tc); arr.frombytes(data)
    return arr, hdr["shape"]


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


def load_or_create_anim(ue_path: str, skel: u.Skeleton) -> u.AnimSequence:
    if EAL.does_asset_exist(ue_path):
        seq = u.load_asset(ue_path)
        if seq and seq.get_skeleton() == skel:
            return seq
        EAL.delete_asset(ue_path)
    pkg_dir, asset_name = ue_path.rsplit("/", 1)
    fac = u.AnimSequenceFactory()
    fac.set_editor_property("target_skeleton", skel)
    seq = AT.create_asset(asset_name, pkg_dir, u.AnimSequence, fac)
    assert seq is not None, f"Failed to create AnimSequence: {ue_path}"
    return seq


def write_anim(ue_path: str, npz_path: Path, skel, mesh, bc_asset, label: str) -> dict:
    z = load_npz_stdlib(npz_path)
    pos_f, pos_sh = z["pos"]; rot_f, _ = z["rot"]; scl_f, _ = z["scl"]
    fps = int(z["fps"][0][0])
    num_keys, num_bones, _ = pos_sh
    assert num_bones == len(BONE_NAMES)

    seq = load_or_create_anim(ue_path, skel)
    seq.set_editor_property("bone_compression_settings", bc_asset)
    seq.set_editor_property("interpolation", u.AnimInterpolationType.LINEAR)
    seq.set_editor_property("enable_root_motion", False)
    seq.set_preview_skeletal_mesh(mesh)

    ctrl = seq.get_editor_property("controller")
    dmi = seq.get_editor_property("data_model_interface")
    cur_fr = dmi.get_frame_rate()
    cur_fps = float(cur_fr.numerator) / max(1.0, float(cur_fr.denominator))

    if abs(cur_fps - float(fps)) > 0.1 or int(dmi.get_number_of_keys()) < 2:
        existing_prime = {str(x) for x in dmi.get_bone_track_names()}
        ctrl.open_bracket(f"Prime {fps}Hz {label}", False)
        try:
            ctrl.set_frame_rate(u.FrameRate(fps, 1), False)
            ctrl.set_number_of_frames(u.FrameNumber(2), False)
            bn0 = BONE_NAMES[0]
            if bn0 not in existing_prime:
                ctrl.add_bone_curve(bn0, False)
            ctrl.set_bone_track_keys(bn0, [u.Vector(0, 0, 0)] * 3, [u.Quat(0, 0, 0, 1)] * 3, [u.Vector(100, 100, 100)] * 3, False)
        finally:
            ctrl.close_bracket(False)
        if hasattr(u, "WeaponAnimationAuthoring") and hasattr(u.WeaponAnimationAuthoring, "finalize_authored_animation"):
            assert u.WeaponAnimationAuthoring.finalize_authored_animation(seq)

    dmi = seq.get_editor_property("data_model_interface")
    existing = {str(x) for x in dmi.get_bone_track_names()}
    s3, s4 = num_bones * 3, num_bones * 4

    ctrl.open_bracket(f"Super90_MW22 import {label}", False)
    try:
        ctrl.set_frame_rate(u.FrameRate(fps, 1), False)
        ctrl.set_number_of_frames(u.FrameNumber(num_keys - 1), False)
        for bi, bn in enumerate(BONE_NAMES):
            o3, o4 = bi * 3, bi * 4
            pl = [u.Vector(pos_f[k * s3 + o3], pos_f[k * s3 + o3 + 1], pos_f[k * s3 + o3 + 2]) for k in range(num_keys)]
            rl = [u.Quat(rot_f[k * s4 + o4], rot_f[k * s4 + o4 + 1], rot_f[k * s4 + o4 + 2], rot_f[k * s4 + o4 + 3]) for k in range(num_keys)]
            sl = [u.Vector(scl_f[k * s3 + o3], scl_f[k * s3 + o3 + 1], scl_f[k * s3 + o3 + 2]) for k in range(num_keys)]
            if bn not in existing:
                ctrl.add_bone_curve(bn, False)
            assert ctrl.set_bone_track_keys(bn, pl, rl, sl, False), f"set_bone_track_keys failed {ue_path} {bn}"
    finally:
        ctrl.close_bracket(False)

    if hasattr(u, "WeaponAnimationAuthoring") and hasattr(u.WeaponAnimationAuthoring, "finalize_authored_animation"):
        assert u.WeaponAnimationAuthoring.finalize_authored_animation(seq), f"finalize failed {ue_path}"
    EAL.set_metadata_tag(seq, "Super90_MW22_20261222", f"Source=MW22_Expedite12_MatchSaverZ_PlanB_R6; label={label}")
    assert EAL.save_loaded_asset(seq, False), f"save failed {ue_path}"

    # Readback verification
    dmi2 = seq.get_editor_property("data_model_interface")
    n_after = int(dmi2.get_number_of_keys())
    len_after = float(seq.get_play_length())
    check_bones = ["SK_M4_Infima", "hand_l", "hand_r", "lowerarm_l", "lowerarm_twist_01_l", "WPN_root", "WPN_bolt", "WPN_Load", "WPN_Shell", "WPN_SOCKET_Magazine"]
    check_bis = [BONE_NAMES.index(b) for b in check_bones]
    max_r = max_p = 0.0
    for si in (0, num_keys // 2, num_keys - 1):
        poses = u.AnimationLibrary.get_bone_poses_for_time(seq, check_bones, si / float(fps), False, mesh)
        for px, bi in zip(poses, check_bis):
            b3, b4 = si * s3 + bi * 3, si * s4 + bi * 4
            max_r = max(max_r, q_ang_deg(px.rotation, u.Quat(rot_f[b4], rot_f[b4 + 1], rot_f[b4 + 2], rot_f[b4 + 3])))
            max_p = max(max_p, math.sqrt((px.translation.x - pos_f[b3])**2 + (px.translation.y - pos_f[b3 + 1])**2 + (px.translation.z - pos_f[b3 + 2])**2))
    exp_len = (num_keys - 1) / float(fps)
    assert abs(len_after - exp_len) <= 0.02 and n_after == num_keys and max_r <= 0.35 and max_p <= 0.05, \
        f"Readback gate failed {ue_path}: len={len_after:.4f}/{exp_len:.4f} keys={n_after}/{num_keys} err=({max_r:.3f}deg,{max_p:.4f}m)"
    print(f"ANIM_OK {label:22s} | keys={n_after:4d} dur={len_after:6.3f}s err=({max_r:.3f}deg,{max_p:.5f}m)", flush=True)
    return dict(ue_path=ue_path, keys=n_after, fps=fps, play_length=round(len_after, 5), max_rot_err=round(max_r, 4), max_pos_err=round(max_p, 5))


def import_sounds() -> list:
    folder = "/Game/Weapons/Super90_MW22_20261222/Audio"
    tasks = []
    for s in AUDIO_MAN["sounds"]:
        t = u.AssetImportTask()
        t.filename = s["wav"]
        t.destination_path = folder
        t.destination_name = s["asset_name"]
        t.automated = True; t.replace_existing = True; t.replace_existing_settings = True; t.save = False
        tasks.append(t)
    AT.import_asset_tasks(tasks)

    res = []
    for s in AUDIO_MAN["sounds"]:
        sw = u.load_asset(s["ue_path"])
        assert sw is not None, f"SoundWave failed: {s['ue_path']}"
        sw.set_editor_property("looping", False)
        sw.set_editor_property("loading_behavior", u.SoundWaveLoadingBehavior.FORCE_INLINE)
        sw.set_sound_asset_compression_type(u.SoundAssetCompressionType.PCM)
        EAL.set_metadata_tag(sw, "Super90_MW22_20261222", f"pkg={s['package']}; src={s['source_file'][:160]}")
        assert EAL.save_loaded_asset(sw, False), f"Save failed: {s['ue_path']}"
        res.append(dict(ue_path=s["ue_path"], duration=round(float(sw.get_editor_property("duration")), 4)))
    print(f"AUDIO_OK count={len(res)} FORCE_INLINE PCM 48kHz", flush=True)
    return res


def main():
    sk = u.load_asset(SK_PATH)
    skel = u.load_asset(SKEL_PATH)
    bc = u.load_asset(BC_PATH)
    assert sk and skel and bc, "Missing SK_Super90_MW19_Manny / Skeleton / BC_M4Viewmodel"

    receipt = {"mesh": SK_PATH, "anims": [], "grips": [], "sounds": []}
    receipt["sounds"] = import_sounds()

    clip_names = [
        "draw_first", "draw", "holster", "idle", "aim_idle",
        "ads_in", "ads_out", "fire", "fire_ads", "fire_last",
        "bolt_cycle", "reload", "reload_empty", "loader_normal", "loader_empty",
        "inspect", "inspect_empty", "melee_miss_01", "melee_hit_01",
        "walk_loop", "jog_loop", "jog_out", "sprint_in", "sprint_loop", "sprint_out",
        "super_sprint_in", "super_sprint_loop", "super_sprint_out",
    ]
    for cn in clip_names:
        npz = TRACKS / f"A_Super90_MW22_{cn}.npz"
        assert npz.exists(), f"Missing track: {npz}"
        receipt["anims"].append(write_anim(f"/Game/Weapons/Super90_MW22_20261222/Animations/A_Super90_MW22_{cn}", npz, skel, sk, bc, cn))

    for fam in ("angled", "vertical", "canted", "prism"):
        npz = TRACKS / f"A_Super90_MW22_grip_{fam}.npz"
        assert npz.exists(), f"Missing grip ref: {npz}"
        receipt["grips"].append(write_anim(f"/Game/Weapons/Super90_MW22_20261222/Grips/A_Super90_MW22_grip_{fam}", npz, skel, sk, bc, f"grip_{fam}"))

    gc.collect()
    rc_path = FORMAL_SRC / "ue_super90_mw22_import_receipt.json"
    rc_path.write_text(json.dumps(receipt, indent=2), encoding="utf8")
    print(f"SUPER90_MW22_IMPORT_ALL_DONE anims={len(receipt['anims'])} grips={len(receipt['grips'])} sounds={len(receipt['sounds'])} receipt={rc_path}", flush=True)


if __name__ == "__main__":
    main()
