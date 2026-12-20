"""Rebuild the four shared grenade loops from the preserved V15/V16 120 Hz tracks.

Use --input-clips <batch>/Before/SourceAssets/Weapons/Throwables/Clips.
The six one-shots keep their original keys and event times. Run the scoped
UE importer afterwards for all ten sequences, including the one-shots.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "Kukri20261020"))
from kmath import Rig, load_dump
from kukri_rig import ndc

REVISION = "GripV17_20261218"
LOOPS = ("HeldIdle", "CookIdle", "HeldWalk", "HeldSprint")


def world(frames, rig, cache, bone):
    if bone in cache:
        return cache[bone]
    p, q, s = map(np.array, zip(*(frame[bone] for frame in frames)))
    r = Rotation.from_quat(q, scalar_first=True)
    parent = rig.parents[rig.index[bone]]
    if parent:
        base, rot, scale = world(frames, rig, cache, parent)
        p, r, s = base + rot.apply(p * scale), rot * r, s * scale
    cache[bone] = p, r, s
    return cache[bone]


def write_track(frames, bone, pos, rot):
    q = rot.as_quat(scalar_first=True)
    if np.dot(q[0], frames[0][bone][1]) < 0:
        q *= -1
    for i, frame in enumerate(frames):
        if i and np.dot(q[i], q[i-1]) < 0:
            q[i] *= -1
        frame[bone][:2] = [pos[i].tolist(), q[i].tolist()]


def condition(clip, rig, key):
    frames = clip["frames"]
    n = len(frames) - 1
    fps = clip["fps"]
    period = clip["events"]["loop_period"]
    if not clip["loop"] or fps != 120 or clip.get("grip_revision") or round(period * fps) != n:
        raise ValueError("Expected original loop: " + key)
    moving = key in ("HeldWalk", "HeldSprint")
    phase = np.arange(n) / n

    def curve(values, right):
        if moving:
            # V15 used seconds instead of integral frame intervals. Sample
            # both arms on the same normalized stride before closing the seam.
            a = CubicSpline(np.arange(n + 1), values)(phase * period * fps)
            if right:
                # Retain arm swing and footfalls, suppress the extra wrist
                # flick at four times stride frequency.
                gain = (0.81, 0.69) if key == "HeldWalk" else (0.78, 0.66)
                spectrum = np.fft.rfft(a, axis=0)
                spectrum[1] *= gain[0]
                spectrum[2] *= gain[1]
                spectrum[3:] *= 0.18
                a = np.fft.irfft(spectrum, n=n, axis=0)
        else:
            # Zero-phase circular smoothing of the original idle layer.
            # Anchor the shared draw/idle/holster or pull/cook/release pose.
            sigma = 0.105 if key == "HeldIdle" else 0.085
            a = gaussian_filter1d(values[:-1], sigma * fps, axis=0, mode="wrap")
            mean = a.mean(axis=0)
            a = mean + (a - mean) * (0.80 if key == "HeldIdle" else 0.86)
            anchor = np.exp(-20 * np.sin(np.pi * phase)**2)
            a += anchor[:, None] * (values[0] - a[0])
        return np.vstack((a, a[0]))

    def orient(r, right):
        # These loops stay in one hemisphere around their first pose.
        return r[0] * Rotation.from_rotvec(curve((r[0].inv() * r).as_rotvec(), right))

    sides = "rl" if moving else "r"
    original = {}
    for side in sides:
        for bone in ["hand_" + side, "ik_hand_" + side, "WPN_root"]:
            world(frames, rig, original, bone)

    for side in sides:
        right = side == "r"
        hand, clav = "hand_" + side, "clavicle_" + side
        wrist, rotation, _ = original[hand]
        target_p = curve(wrist, right)
        target_q = orient(rotation, right)
        # Filter the driving joints as well as the wrist. No finger edits,
        # bone stretching or scale keys. Twist is rebuilt below from the wrist.
        for stem in ("upperarm", "lowerarm"):
            bone = stem + "_" + side
            p, q, _ = map(np.array, zip(*(f[bone] for f in frames)))
            write_track(frames, bone, p, orient(Rotation.from_quat(q, scalar_first=True), right))
        current = {}
        actual_p, _, _ = world(frames, rig, current, hand)
        _, spine, scale = current["spine_05"]
        clav_p, clav_q, _ = map(np.array, zip(*(f[clav] for f in frames)))
        delta = spine.inv().apply(target_p - actual_p) / scale
        write_track(frames, clav, clav_p + delta, Rotation.from_quat(clav_q, scalar_first=True))
        forearm = current["lowerarm_" + side][1]
        write_track(frames, hand, np.array([f[hand][0] for f in frames]), forearm.inv() * target_q)

        # Independent IK and prop tracks must retain their original rigid
        # relationship even when the runtime grip override is not active.
        parent_p, parent_q, parent_s = original["ik_hand_gun"]
        for bone in (["ik_hand_r", "WPN_root"] if right else ["ik_hand_l"]):
            bp, bq, _ = original[bone]
            rel_p = rotation[0].inv().apply(bp[0] - wrist[0])
            rel_q = rotation[0].inv() * bq[0]
            local_p = parent_q.inv().apply(target_p + target_q.apply(rel_p) - parent_p) / parent_s
            write_track(frames, bone, local_p, parent_q.inv() * target_q * rel_q)

    frames[-1] = frames[0]
    clip["grip_revision"] = REVISION
    clip["length"] = clip["events"]["loop_period"] = round(n / fps, 7)
    pose = {}
    prop = world(frames, rig, pose, "WPN_root")[0]
    diag = clip["diagnostics"]
    for i, (x, y, z) in enumerate(prop):
        diag[i]["eye_cm"] = round(float(np.linalg.norm(prop[i])), 2)
        diag[i]["prop_ndc"] = [round(float(v), 3) for v in ndc((-y, x, z))]
    for side in sides:
        hand = "hand_" + side
        ref = Rotation.from_quat(rig.ref_local[hand].q, scalar_first=True)
        local = Rotation.from_quat([f[hand][1] for f in frames], scalar_first=True)
        rel = ref.inv() * local
        axis = np.array([-1., 0., 0.] if side == "r" else [1., 0., 0.])
        bend = np.degrees(np.arccos(np.clip(rel.apply(axis) @ axis, -1., 1.)))
        q = rel.as_quat()
        twist = (np.degrees(2 * np.arctan2(q[:, :3] @ axis, q[:, 3])) + 180) % 360 - 180
        for j, fraction in (("01", 1.), ("02", 0.5)):
            bone = f"lowerarm_twist_{j}_{side}"
            bind = Rotation.from_quat(rig.ref_local[bone].q, scalar_first=True)
            follow = Rotation.from_rotvec(np.radians(twist[:, None]) * fraction * ref.apply(axis)) * bind
            write_track(frames, bone, np.array([f[bone][0] for f in frames]), follow)
        for i, row in enumerate(diag):
            row[side + "_twist"] = round(float(twist[i]), 1)
            row[side + "_bend"] = round(float(bend[i]), 1)
            # Source-vector error belongs to the original retarget pass.
            row.pop(side + "_fa_err", None)
            row.pop(side + "_t1_err", None)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-clips", type=Path, required=True)
    args = parser.parse_args()
    rig = Rig(load_dump())
    contract = HERE / "throwable_motion_contract.json"
    table = json.loads(contract.read_text(encoding="utf-8"))
    table["grip_revision"] = REVISION
    table["grip_compression"] = table["ue_anim_package_root"] + "/BC_ThrowableArms"
    # The legacy throw export rewrote this table without the five held clips.
    entries = {c["name"]: c for c in table["clips"]}
    for key in (*LOOPS, "HeldDraw", "HeldHolster"):
        name = "A_Throw_Frag_" + key
        file = name + ".json"
        original = args.input_clips / file
        out = HERE / "Clips" / file
        if original.resolve() == out.resolve():
            raise ValueError("Use a separate, unfiltered source directory")
        clip = json.loads(original.read_text(encoding="utf-8"))
        if key in LOOPS:
            condition(clip, rig, key)
            out.write_text(json.dumps(clip, separators=(",", ":"), allow_nan=False), encoding="utf-8")
        d = clip["diagnostics"]
        entries[name] = dict(name=name, archetype="Frag", length_s=clip["length"],
                             frames=len(clip["frames"]), loop=clip["loop"], events=clip["events"],
                             r_bend_med_deg=float(np.median([row["r_bend"] for row in d])),
                             r_max_twist_deg=max(abs(row["r_twist"]) for row in d),
                             min_eye_cm=min(row["eye_cm"] for row in d))
        print(key, entries[name]["r_bend_med_deg"], entries[name]["r_max_twist_deg"])
    table["clips"] = list(entries.values())
    contract.write_text(json.dumps(table, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
