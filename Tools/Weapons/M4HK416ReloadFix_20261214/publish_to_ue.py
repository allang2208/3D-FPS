"""Headless UE 5.8 publication script for M4A1 & HK416 high-FPS reload fixes.

1. Backs up every target AnimSequence and UWeaponGripProfile .uasset to
   F:/FPSGAMEData/ArtProduction/M4HK416ReloadFix_20261214/Before/ with SHA-256 manifest.
2. Writes all 24 M4A1 & HK416 reload AnimSequences at true 240 Hz C2 continuous keys via
   IAnimationDataController, applies BC_M4Viewmodel compression, and calls
   UWeaponAnimationAuthoring.finalize_authored_animation() to sync PlatformTargetFrameRate=240Hz.
3. Rebakes ue_m4a1 and ue_hk416 UWeaponGripProfiles (DA_{angled,vertical,canted,prism}),
   including A_M4_ExtContact_reload[_empty] entries on ue_m4a1 so foregrips never snap on reload.
4. Performs post-save readback verification (duration, key count, FPS, bone pose error) and
   writes publish_receipt.json to F:/FPSGAMEData/ArtProduction/M4HK416ReloadFix_20261214/.
"""
import gc
import gzip
import hashlib
import json
import math
import shutil
from datetime import datetime
from pathlib import Path
import unreal as u

PROJ = Path(r"D:\FPS3D\FPSGAME")
PROD_F = Path(r"F:\FPSGAMEData\ArtProduction\M4HK416ReloadFix_20261214")
SRC_TRACKS = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M4HK416ReloadFix_20261214\AuthoredTracks240Hz_V9")
BEFORE_DIR = PROD_F / "Before"
BEFORE_DIR.mkdir(parents=True, exist_ok=True)

EAL = u.EditorAssetLibrary
BC_PATH = "/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel"
M4_MESH_PATH = "/Game/Weapons/M4HK416Replica/SK_M4_FoldingSights_HK416"
HK_MESH_PATH = "/Game/Weapons/HK416/Reworked20260930/SK_HK416_Manny"

# Map UE AnimSequence asset path -> (authored_track_name, mesh_key)
ANIM_TARGETS = [
    # M4A1 Unified Base (both ExtContact AND base M4_HK416 carry the exact same fixed high-FPS wrap & slap!)
    ("/Game/Weapons/ExtMagContact20260919/A_M4_ExtContact_reload", "m4_base_reload", "M4"),
    ("/Game/Weapons/ExtMagContact20260919/A_M4_ExtContact_reload_empty", "m4_base_reload_empty", "M4"),
    ("/Game/Weapons/M4TacticalTossFinal/A_M4_HK416_reload", "m4_base_reload", "M4"),
    ("/Game/Weapons/M4SlapImpactFinal/A_M4_HK416_reload_empty", "m4_base_reload_empty", "M4"),
    # M4A1 Foregrips
    ("/Game/Weapons/M4ForegripWristNatural/A_M4_Foregrip_reload", "m4_angled_reload", "M4"),
    ("/Game/Weapons/M4ForegripWristNatural/A_M4_Foregrip_reload_empty", "m4_angled_reload_empty", "M4"),
    ("/Game/Weapons/M4VerticalGripVRENatural/Vertical/A_M4_Vertical_reload", "m4_vertical_reload", "M4"),
    ("/Game/Weapons/M4VerticalGripVRENatural/Vertical/A_M4_Vertical_reload_empty", "m4_vertical_reload_empty", "M4"),
    ("/Game/Weapons/M4VREGripExtensions/Canted/A_M4_Canted_reload", "m4_canted_reload", "M4"),
    ("/Game/Weapons/M4VREGripExtensions/Canted/A_M4_Canted_reload_empty", "m4_canted_reload_empty", "M4"),
    ("/Game/Weapons/M4VREGripExtensions/Prism/A_M4_Prism_reload", "m4_prism_reload", "M4"),
    ("/Game/Weapons/M4VREGripExtensions/Prism/A_M4_Prism_reload_empty", "m4_prism_reload_empty", "M4"),
    # M4A1 Drum Empty (base + 4 foregrips, smooth 240Hz slap & return)
    ("/Game/Weapons/M4DrumDrop/Contact/A_M4_DrumContact_reload_empty", "m4_drum_reload_empty", "M4"),
    ("/Game/Weapons/M4ForegripWristNatural/A_M4_Foregrip_drum_reload_empty", "m4_angled_drum_reload_empty", "M4"),
    ("/Game/Weapons/M4VerticalGripVRENatural/Vertical/A_M4_Vertical_drum_reload_empty", "m4_vertical_drum_reload_empty", "M4"),
    ("/Game/Weapons/M4VREGripExtensions/Canted/A_M4_Canted_drum_reload_empty", "m4_canted_drum_reload_empty", "M4"),
    ("/Game/Weapons/M4VREGripExtensions/Prism/A_M4_Prism_drum_reload_empty", "m4_prism_drum_reload_empty", "M4"),
    # HK416 Base
    ("/Game/Weapons/HK416/Reworked20260930/Animations/base/A_HK416_base_reload", "hk416_base_reload", "HK416"),
    ("/Game/Weapons/HK416/Reworked20260930/Animations/base/A_HK416_base_reload_empty", "hk416_base_reload_empty", "HK416"),
    ("/Game/Weapons/HK416/Reworked20260930/Animations/base/A_HK416_base_drum_reload_empty", "hk416_drum_reload_empty", "HK416"),
    # HK416 Foregrips (standard + drum empty)
    ("/Game/Weapons/HK416/Reworked20260930/Animations/angled/A_HK416_angled_reload", "hk416_angled_reload", "HK416"),
    ("/Game/Weapons/HK416/Reworked20260930/Animations/angled/A_HK416_angled_reload_empty", "hk416_angled_reload_empty", "HK416"),
    ("/Game/Weapons/HK416/Reworked20260930/Animations/angled/A_HK416_angled_drum_reload_empty", "hk416_angled_drum_reload_empty", "HK416"),
    ("/Game/Weapons/HK416/Reworked20260930/Animations/vertical/A_HK416_vertical_reload", "hk416_vertical_reload", "HK416"),
    ("/Game/Weapons/HK416/Reworked20260930/Animations/vertical/A_HK416_vertical_reload_empty", "hk416_vertical_reload_empty", "HK416"),
    ("/Game/Weapons/HK416/Reworked20260930/Animations/vertical/A_HK416_vertical_drum_reload_empty", "hk416_vertical_drum_reload_empty", "HK416"),
    ("/Game/Weapons/HK416/Reworked20260930/Animations/canted/A_HK416_canted_reload", "hk416_canted_reload", "HK416"),
    ("/Game/Weapons/HK416/Reworked20260930/Animations/canted/A_HK416_canted_reload_empty", "hk416_canted_reload_empty", "HK416"),
    ("/Game/Weapons/HK416/Reworked20260930/Animations/canted/A_HK416_canted_drum_reload_empty", "hk416_canted_drum_reload_empty", "HK416"),
    ("/Game/Weapons/HK416/Reworked20260930/Animations/prism/A_HK416_prism_reload", "hk416_prism_reload", "HK416"),
    ("/Game/Weapons/HK416/Reworked20260930/Animations/prism/A_HK416_prism_reload_empty", "hk416_prism_reload_empty", "HK416"),
    ("/Game/Weapons/HK416/Reworked20260930/Animations/prism/A_HK416_prism_drum_reload_empty", "hk416_prism_drum_reload_empty", "HK416"),
]

# Grip profile rebakes: (profile_path, [(base_clip, authored_clip), ...])
PROFILE_REBAKES = [
    (
        "/Game/Weapons/AnimationProfiles20261001/ue_m4a1/DA_angled",
        [
            ("/Game/Weapons/M4TacticalTossFinal/A_M4_HK416_reload", "/Game/Weapons/M4ForegripWristNatural/A_M4_Foregrip_reload"),
            ("/Game/Weapons/M4SlapImpactFinal/A_M4_HK416_reload_empty", "/Game/Weapons/M4ForegripWristNatural/A_M4_Foregrip_reload_empty"),
            ("/Game/Weapons/ExtMagContact20260919/A_M4_ExtContact_reload", "/Game/Weapons/M4ForegripWristNatural/A_M4_Foregrip_reload"),
            ("/Game/Weapons/ExtMagContact20260919/A_M4_ExtContact_reload_empty", "/Game/Weapons/M4ForegripWristNatural/A_M4_Foregrip_reload_empty"),
            ("/Game/Weapons/M4DrumDrop/Contact/A_M4_DrumContact_reload_empty", "/Game/Weapons/M4ForegripWristNatural/A_M4_Foregrip_drum_reload_empty"),
        ],
    ),
    (
        "/Game/Weapons/AnimationProfiles20261001/ue_m4a1/DA_vertical",
        [
            ("/Game/Weapons/M4TacticalTossFinal/A_M4_HK416_reload", "/Game/Weapons/M4VerticalGripVRENatural/Vertical/A_M4_Vertical_reload"),
            ("/Game/Weapons/M4SlapImpactFinal/A_M4_HK416_reload_empty", "/Game/Weapons/M4VerticalGripVRENatural/Vertical/A_M4_Vertical_reload_empty"),
            ("/Game/Weapons/ExtMagContact20260919/A_M4_ExtContact_reload", "/Game/Weapons/M4VerticalGripVRENatural/Vertical/A_M4_Vertical_reload"),
            ("/Game/Weapons/ExtMagContact20260919/A_M4_ExtContact_reload_empty", "/Game/Weapons/M4VerticalGripVRENatural/Vertical/A_M4_Vertical_reload_empty"),
            ("/Game/Weapons/M4DrumDrop/Contact/A_M4_DrumContact_reload_empty", "/Game/Weapons/M4VerticalGripVRENatural/Vertical/A_M4_Vertical_drum_reload_empty"),
        ],
    ),
    (
        "/Game/Weapons/AnimationProfiles20261001/ue_m4a1/DA_canted",
        [
            ("/Game/Weapons/M4TacticalTossFinal/A_M4_HK416_reload", "/Game/Weapons/M4VREGripExtensions/Canted/A_M4_Canted_reload"),
            ("/Game/Weapons/M4SlapImpactFinal/A_M4_HK416_reload_empty", "/Game/Weapons/M4VREGripExtensions/Canted/A_M4_Canted_reload_empty"),
            ("/Game/Weapons/ExtMagContact20260919/A_M4_ExtContact_reload", "/Game/Weapons/M4VREGripExtensions/Canted/A_M4_Canted_reload"),
            ("/Game/Weapons/ExtMagContact20260919/A_M4_ExtContact_reload_empty", "/Game/Weapons/M4VREGripExtensions/Canted/A_M4_Canted_reload_empty"),
            ("/Game/Weapons/M4DrumDrop/Contact/A_M4_DrumContact_reload_empty", "/Game/Weapons/M4VREGripExtensions/Canted/A_M4_Canted_drum_reload_empty"),
        ],
    ),
    (
        "/Game/Weapons/AnimationProfiles20261001/ue_m4a1/DA_prism",
        [
            ("/Game/Weapons/M4TacticalTossFinal/A_M4_HK416_reload", "/Game/Weapons/M4VREGripExtensions/Prism/A_M4_Prism_reload"),
            ("/Game/Weapons/M4SlapImpactFinal/A_M4_HK416_reload_empty", "/Game/Weapons/M4VREGripExtensions/Prism/A_M4_Prism_reload_empty"),
            ("/Game/Weapons/ExtMagContact20260919/A_M4_ExtContact_reload", "/Game/Weapons/M4VREGripExtensions/Prism/A_M4_Prism_reload"),
            ("/Game/Weapons/ExtMagContact20260919/A_M4_ExtContact_reload_empty", "/Game/Weapons/M4VREGripExtensions/Prism/A_M4_Prism_reload_empty"),
            ("/Game/Weapons/M4DrumDrop/Contact/A_M4_DrumContact_reload_empty", "/Game/Weapons/M4VREGripExtensions/Prism/A_M4_Prism_drum_reload_empty"),
        ],
    ),
    (
        "/Game/Weapons/AnimationProfiles20261001/ue_hk416/DA_angled",
        [
            ("/Game/Weapons/HK416/Reworked20260930/Animations/base/A_HK416_base_reload", "/Game/Weapons/HK416/Reworked20260930/Animations/angled/A_HK416_angled_reload"),
            ("/Game/Weapons/HK416/Reworked20260930/Animations/base/A_HK416_base_reload_empty", "/Game/Weapons/HK416/Reworked20260930/Animations/angled/A_HK416_angled_reload_empty"),
            ("/Game/Weapons/HK416/Reworked20260930/Animations/base/A_HK416_base_drum_reload_empty", "/Game/Weapons/HK416/Reworked20260930/Animations/angled/A_HK416_angled_drum_reload_empty"),
        ],
    ),
    (
        "/Game/Weapons/AnimationProfiles20261001/ue_hk416/DA_vertical",
        [
            ("/Game/Weapons/HK416/Reworked20260930/Animations/base/A_HK416_base_reload", "/Game/Weapons/HK416/Reworked20260930/Animations/vertical/A_HK416_vertical_reload"),
            ("/Game/Weapons/HK416/Reworked20260930/Animations/base/A_HK416_base_reload_empty", "/Game/Weapons/HK416/Reworked20260930/Animations/vertical/A_HK416_vertical_reload_empty"),
            ("/Game/Weapons/HK416/Reworked20260930/Animations/base/A_HK416_base_drum_reload_empty", "/Game/Weapons/HK416/Reworked20260930/Animations/vertical/A_HK416_vertical_drum_reload_empty"),
        ],
    ),
    (
        "/Game/Weapons/AnimationProfiles20261001/ue_hk416/DA_canted",
        [
            ("/Game/Weapons/HK416/Reworked20260930/Animations/base/A_HK416_base_reload", "/Game/Weapons/HK416/Reworked20260930/Animations/canted/A_HK416_canted_reload"),
            ("/Game/Weapons/HK416/Reworked20260930/Animations/base/A_HK416_base_reload_empty", "/Game/Weapons/HK416/Reworked20260930/Animations/canted/A_HK416_canted_reload_empty"),
            ("/Game/Weapons/HK416/Reworked20260930/Animations/base/A_HK416_base_drum_reload_empty", "/Game/Weapons/HK416/Reworked20260930/Animations/canted/A_HK416_canted_drum_reload_empty"),
        ],
    ),
    (
        "/Game/Weapons/AnimationProfiles20261001/ue_hk416/DA_prism",
        [
            ("/Game/Weapons/HK416/Reworked20260930/Animations/base/A_HK416_base_reload", "/Game/Weapons/HK416/Reworked20260930/Animations/prism/A_HK416_prism_reload"),
            ("/Game/Weapons/HK416/Reworked20260930/Animations/base/A_HK416_base_reload_empty", "/Game/Weapons/HK416/Reworked20260930/Animations/prism/A_HK416_prism_reload_empty"),
            ("/Game/Weapons/HK416/Reworked20260930/Animations/base/A_HK416_base_drum_reload_empty", "/Game/Weapons/HK416/Reworked20260930/Animations/prism/A_HK416_prism_drum_reload_empty"),
        ],
    ),
]


def disk_path(asset_path: str) -> Path:
    return PROJ / "Content" / (asset_path.removeprefix("/Game/") + ".uasset")


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def backup_asset(asset_path: str, manifest: dict) -> str:
    src = disk_path(asset_path)
    if not src.exists():
        raise FileNotFoundError(f"Asset file missing on disk: {src}")
    rel = src.relative_to(PROJ)
    dst = BEFORE_DIR / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists():
        shutil.copy2(src, dst)
    sha_before = sha256_file(dst)  # always hash the immutable Before snapshot
    manifest[asset_path] = {"src": str(src), "backup": str(dst), "sha256_before": sha_before}
    return sha_before


def q_ang_deg(q1, q2) -> float:
    d = abs(q1.x * q2.x + q1.y * q2.y + q1.z * q2.z + q1.w * q2.w)
    return math.degrees(2.0 * math.acos(min(1.0, max(0.0, d))))


def main():
    bc_asset = u.load_asset(BC_PATH)
    if not bc_asset:
        raise RuntimeError(f"Missing compression asset: {BC_PATH}")
    meshes = {
        "M4": u.load_asset(M4_MESH_PATH),
        "HK416": u.load_asset(HK_MESH_PATH),
    }
    if not meshes["M4"] or not meshes["HK416"]:
        raise RuntimeError("Missing M4 or HK416 skeletal mesh")

    backup_manifest = {}
    receipt = {
        "version": "V9_blistering_f116_whipslap_extended_052s_gun_rock_zero_snap_240hz",
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "target_fps": 240,
        "anims": {},
        "profiles": {},
    }

    # Cache loaded JSON.gz tracks (since M4 base is written to both ExtContact & M4_HK416)
    track_cache = {}

    def get_track(tname: str):
        if tname not in track_cache:
            gz = SRC_TRACKS / f"{tname}.json.gz"
            with gzip.open(gz, "rt", encoding="utf-8") as f:
                track_cache[tname] = json.load(f)
        return track_cache[tname]

    # Step 1: Write all 24 AnimSequences
    for asset_path, track_name, mesh_key in ANIM_TARGETS:
        sha_before = backup_asset(asset_path, backup_manifest)
        seq = u.load_asset(asset_path)
        if not seq:
            raise RuntimeError(f"Cannot load AnimSequence: {asset_path}")

        tr = get_track(track_name)
        names = tr["names"]
        num_keys = int(tr["num_keys"])
        fps = int(round(float(tr["fps"])))
        dur = float(tr["play_length"])
        local_frames = tr["local"]  # (num_keys, B, 10)
        assert len(local_frames) == num_keys

        # Prepare per-bone UE arrays
        ctrl = seq.get_editor_property("controller")
        dmi = seq.get_editor_property("data_model_interface")
        existing_tracks = {str(x) for x in dmi.get_bone_track_names()}

        ctrl.open_bracket("M4HK416ReloadFix_20261214 V9 240Hz blistering 3.2f slap + 0.52s extended damped rifle rock", False)
        try:
            ctrl.set_frame_rate(u.FrameRate(fps, 1), False)
            ctrl.set_number_of_frames(u.FrameNumber(num_keys - 1), False)
            for bi, bn in enumerate(names):
                pos = [u.Vector(local_frames[k][bi][0], local_frames[k][bi][1], local_frames[k][bi][2]) for k in range(num_keys)]
                rot = [u.Quat(local_frames[k][bi][3], local_frames[k][bi][4], local_frames[k][bi][5], local_frames[k][bi][6]) for k in range(num_keys)]
                scl = [u.Vector(local_frames[k][bi][7], local_frames[k][bi][8], local_frames[k][bi][9]) for k in range(num_keys)]
                if bn not in existing_tracks:
                    ctrl.add_bone_curve(bn, False)
                if not ctrl.set_bone_track_keys(bn, pos, rot, scl, False):
                    raise RuntimeError(f"set_bone_track_keys failed for {asset_path} bone={bn}")
        finally:
            ctrl.close_bracket(False)

        seq.set_editor_property("bone_compression_settings", bc_asset)
        seq.set_editor_property("interpolation", u.AnimInterpolationType.LINEAR)
        if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):
            raise RuntimeError(f"finalize_authored_animation failed: {asset_path}")
        EAL.set_metadata_tag(
            seq,
            "M4HK416ReloadFix20261214",
            f"V9 240Hz C2 continuous; 3.2f whip-slap + 0.52s extended damped rifle rock + unified zero-snap idle return; src={track_name}",
        )
        if not EAL.save_loaded_asset(seq, False):
            raise RuntimeError(f"save_loaded_asset failed: {asset_path}")

        # Post-save readback verification
        dmi2 = seq.get_editor_property("data_model_interface")
        n_after = int(dmi2.get_number_of_keys())
        fr_after = dmi2.get_frame_rate()
        fps_after = float(fr_after.numerator) / max(1.0, float(fr_after.denominator))
        len_after = float(seq.get_play_length())
        samp_keys = int(u.AnimationLibrary.get_num_keys(seq))

        # Check key bone readback error across 24 evenly spaced timestamps
        mesh = meshes[mesh_key]
        check_bones = ["hand_l", "lowerarm_l", "lowerarm_twist_01_l", "lowerarm_twist_02_l", "index_01_l", "thumb_01_l", "WPN_root", "WPN_SOCKET_Magazine"]
        check_bis = [names.index(b) for b in check_bones]
        max_rot_err = 0.0
        max_pos_err = 0.0
        for s_i in range(25):
            k = min(num_keys - 1, int(round(s_i * (num_keys - 1) / 24.0)))
            t_q = k / float(fps)
            poses = u.AnimationLibrary.get_bone_poses_for_time(seq, check_bones, t_q, False, mesh)
            for p_xf, bi in zip(poses, check_bis):
                exp = local_frames[k][bi]
                q_exp = u.Quat(exp[3], exp[4], exp[5], exp[6])
                max_rot_err = max(max_rot_err, q_ang_deg(p_xf.rotation, q_exp))
                dp = math.sqrt((p_xf.translation.x - exp[0]) ** 2 + (p_xf.translation.y - exp[1]) ** 2 + (p_xf.translation.z - exp[2]) ** 2)
                max_pos_err = max(max_pos_err, dp)

        sha_after = sha256_file(disk_path(asset_path))
        row = {
            "source_track": track_name,
            "play_length": round(len_after, 6),
            "dm_keys": n_after,
            "dm_fps": round(fps_after, 2),
            "sampling_keys": samp_keys,
            "readback_max_rot_deg": round(max_rot_err, 4),
            "readback_max_pos_units": round(max_pos_err, 5),
            "sha256_before": sha_before,
            "sha256_after": sha_after,
        }
        receipt["anims"][asset_path] = row
        print(
            f"PUBLISHED_ANIM {asset_path} | keys={n_after}@{fps_after:.0f}Hz samp={samp_keys} len={len_after:.4f}s err=({max_rot_err:.4f}deg,{max_pos_err:.5f})",
            flush=True,
        )
        if abs(len_after - dur) > 1e-3 or n_after != num_keys or abs(fps_after - fps) > 0.1 or max_rot_err > 0.2:
            raise RuntimeError(f"Readback gate failed for {asset_path}: {row}")

    track_cache.clear()
    gc.collect()

    # Step 2: Rebake all 8 UWeaponGripProfiles (ue_m4a1 & ue_hk416)
    # SAFETY: Never hold a reflected Clips array view across bake_clip() calls!
    for prof_path, pairs in PROFILE_REBAKES:
        sha_before = backup_asset(prof_path, backup_manifest)
        prof = u.load_asset(prof_path)
        if not prof:
            raise RuntimeError(f"Cannot load UWeaponGripProfile: {prof_path}")
        baked_summary = []
        for base_path, auth_path in pairs:
            base_seq = u.load_asset(base_path)
            auth_seq = u.load_asset(auth_path)
            if not base_seq or not auth_seq:
                raise RuntimeError(f"Missing clip for BakeClip: {base_path} / {auth_path}")
            ok = prof.bake_clip(base_seq, auth_seq)
            if not ok:
                raise RuntimeError(f"BakeClip returned False for {prof_path}: {base_path} <- {auth_path}")
            baked_summary.append({"base": base_path, "authored": auth_path})

        if not EAL.save_loaded_asset(prof, False):
            raise RuntimeError(f"save_loaded_asset failed for profile: {prof_path}")

        # Verify saved clip entries AFTER save (fresh property access)
        clips_after = prof.get_editor_property("clips")
        entries = []
        for c in clips_after:
            cb = c.get_editor_property("base")
            trks = c.get_editor_property("tracks")
            entries.append({
                "base": cb.get_path_name() if cb else None,
                "tracks": len(trks),
                "max_keys": max((len(t.get_editor_property("times")) for t in trks), default=0),
            })
        sha_after = sha256_file(disk_path(prof_path))
        receipt["profiles"][prof_path] = {
            "rebaked": baked_summary,
            "total_clips": len(entries),
            "sha256_before": sha_before,
            "sha256_after": sha_after,
            "reload_entries": [e for e in entries if e["base"] and "reload" in e["base"].lower()],
        }
        print(f"REBAKED_PROFILE {prof_path} | rebaked={len(baked_summary)} total_clips={len(entries)}", flush=True)

    (BEFORE_DIR / "manifest.json").write_text(json.dumps(backup_manifest, indent=2), encoding="utf-8")
    (PROD_F / "publish_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print("PUBLISH_TO_UE_COMPLETE", flush=True)


if __name__ == "__main__":
    main()
