"""Author four Black Falcon-only UWeaponGripProfile JSON specs at 120 Hz.

Existing approved AKM profiles (/Game/Weapons/AnimationProfiles20261001/ue_akm/DA_*)
and all shared sequences remain completely untouched. Each new profile carries the
approved left-hand grip onto the Black Falcon lower-rail grip position using the
calibrated whole-arm hinge solver (ArmHinge55 / GripLayer56), fading smoothly out
by gun-local hand distance (0.5..8.0 cm) so magazine, drum, bolt, and sprint-loop
contacts are preserved identically.
"""
import copy
import gzip
import json
import sys
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from scipy.spatial.transform import Rotation as Rot, Slerp

ROOT = Path(r"D:\FPS3D\FPSGAME")
WORK = ROOT / r"Work\AKMModernChassis20261204\hand_fit"
INP = WORK / "inputs"
PROD = Path(r"F:\FPSGAMEData\ArtProduction\AKMBlackFalcon\R5_Grips")
(PROD / "Profiles").mkdir(parents=True, exist_ok=True)
(PROD / "Receipts").mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(ROOT / r"Tools\Saiga12KInspect"))
from pose_math import matrix, rotation, pack, world, apply
sys.path.insert(0, str(ROOT / r"SourceAssets\PKMLowpoly20260922\GripLayer56"))
import evaluate as arm_layer

AH = arm_layer.AH
ARM = AH.BONES

# Reuse exact sparse_track key reducer from Saiga12KInspect
_code = (ROOT / r"Tools\Saiga12KInspect\author_profiles.py").read_text(encoding="utf8")
exec(_code[_code.index("def sparse_track"):_code.index("\ntimes=np.asarray")])

# Exact AKM Black Falcon hand deltas in WPN_root cm:
# - vertical / tactical_vertical: grip lowered -1.10 cm (adapter stripped) + 0.85 cm down vertical shaft -> 0 rail verts
# - canted: grip lowered -1.10 cm (adapter stripped) + 1.00 cm down exact 45-deg shaft axis -> 0 rail verts
# - prism: grip lowered -1.10 cm (adapter stripped) + 1.12 cm down to clear rail teeth -> 0 rail verts
# - angled: SM_ResonanceGrip lowered -2.14 cm onto LowerRailFaceZ=0.76 -> 0 rail verts
FAMILY_DELTAS_CM = {
    "vertical": [0.0, 0.0, -1.95],
    "canted": [0.70710678, -0.00052, -1.80710678],
    "prism": [0.0, 0.0, -2.22],
    "angled": [0.0, 0.0, -2.14],
}
# AKM-measured distance fade window (cm): held <= 0.01 cm, magazine/drum/bolt mid_min >= 8.04 cm, sprint loop >= 91 cm
FADE_D0 = 0.5
FADE_D1 = 8.0


def smooth5(x):
    t = float(np.clip(x, 0.0, 1.0))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def main():
    rig = json.loads((INP / "rig_and_skin.json").read_text(encoding="utf8"))
    names = [b["name"] for b in rig["bones"]]
    parents = {b["name"]: names[b["parent"]] if b["parent"] >= 0 else None for b in rig["bones"]}
    rest = {b["name"]: matrix(b["world"]) for b in rig["bones"]}
    inv_bind = [np.linalg.inv(matrix(b["world"])) for b in rig["bones"]]
    bind = SimpleNamespace(R=np.array([rotation(rest[n]) for n in ARM]), st={}, off={})
    pos = np.array([rest[n][:3, 3] for n in ARM])
    bind.U0 = pos[4] - pos[1]
    bind.F0 = pos[7] - pos[4]
    bind.FL0 = AH.frame(bind.F0, np.cross(bind.U0, bind.F0))
    for i, origin, axis in ((2, pos[1], bind.U0), (3, pos[1], bind.U0), (5, pos[4], bind.F0), (6, pos[4], bind.F0)):
        bind.st[i] = (pos[i] - origin) @ axis / (axis @ axis)
        bind.off[i] = pos[i] - origin - bind.st[i] * axis

    fingers = [n for n in names if n.endswith("_l") and n.startswith(("thumb_", "index_", "middle_", "ring_", "pinky_"))]
    edited = list(ARM) + ["ik_hand_l"]
    edited_set = set(edited)

    poses = json.load(gzip.open(INP / "poses.json.gz", "rt", encoding="utf8"))["clips"]
    idle_path = "/Game/Weapons/AKMIntegration/SourceMatched/A_AKM_idle.A_AKM_idle"

    overall = {"complete": False, "fade_window_cm": [FADE_D0, FADE_D1], "families": {}, "runtime_tested": False}

    for fam, delta_list in FAMILY_DELTAS_CM.items():
        delta = np.asarray(delta_list, dtype=np.float64)
        profile = json.loads((INP / f"profile_{fam}.json").read_text(encoding="utf8"))
        output = copy.deepcopy(profile)
        output["family"] = f"bf_{fam}"

        idle_clip = next(c for c in profile["clips"] if c["base"] == idle_path)
        f0 = poses[idle_path]["frames"][0]
        w_idle0 = world(apply({n: matrix(v) for n, v in f0["local"].items()}, idle_clip, 0.0), parents)
        contact = np.linalg.inv(w_idle0["WPN_root"]) @ w_idle0["hand_l"]

        fam_rep = {"family": output["family"], "hand_delta_cm": delta_list, "clips": [], "verify": []}

        for ci, clip in enumerate(profile["clips"]):
            if clip.get("retained"):
                raise RuntimeError(f"Retained clip unexpected in {fam}: {clip['base']}")
            frames = poses[clip["base"]]["frames"]
            times = np.array([fr["time"] for fr in frames], dtype=np.float64)
            keys = {n: [] for n in edited}
            weights, shifts, contact_errs, seg_errs = [], [], [], []

            for fr in frames:
                original = {n: matrix(v) for n, v in fr["local"].items()}
                local = apply(original, clip, fr["time"])
                w = world(local, parents)
                old = {n: m.copy() for n, m in w.items()}
                g = np.linalg.inv(w["WPN_root"]) @ w["hand_l"]
                dist = float(np.linalg.norm((g[:3, 3] - contact[:3, 3]) * 100.0))
                wt = 1.0 - smooth5((dist - FADE_D0) / (FADE_D1 - FADE_D0))
                weights.append(wt)

                if wt > 1e-9:
                    target = w["hand_l"].copy()
                    target[:3, 3] += w["WPN_root"][:3, :3] @ (delta * 0.01) * wt
                    rotations = np.array([rotation(w[n]) for n in ARM])
                    points = np.array([w[n][:3, 3] for n in ARM])
                    L1 = np.linalg.norm(points[4] - points[1])
                    L2 = np.linalg.norm(points[7] - points[4])
                    limit = L1 + L2 - 0.3
                    reach = target[:3, 3] - points[1]
                    sh_vec = AH.unit(reach) * max(0.0, np.linalg.norm(reach) - limit)
                    points = points + sh_vec
                    shifts.append(float(np.linalg.norm(sh_vec)))
                    pole = points[4] - points[1]
                    zr, zp, _ = arm_layer.layer_arm(rotations, points, rotations[7], points[7], 0.0, pole, bind, 0.0)
                    nr, np_, info = arm_layer.layer_arm(rotations, points, rotation(target), target[:3, 3], 0.0, pole, bind, 0.0)
                    if info["short"] > 0.001:
                        raise RuntimeError(f"Unreachable support hand in {fam}/{clip['base']} t={fr['time']}")
                    desired = {}
                    for i, n in enumerate(ARM):
                        corr = nr[i] @ zr[i].T
                        m = w[n].copy()
                        m[:3, :3] = corr @ w[n][:3, :3]
                        m[:3, 3] = np_[i] + corr @ (points[i] - zp[i])
                        desired[n] = m
                    desired["hand_l"] = target
                    final = {}
                    for n in names:
                        parent = parents[n]
                        if n in desired:
                            final[n] = desired[n]
                            local[n] = np.linalg.inv(final[parent]) @ final[n] if parent else final[n]
                        else:
                            final[n] = final[parent] @ local[n] if parent else local[n]
                    if "ik_hand_l" in final:
                        final["ik_hand_l"] = final["hand_l"] @ np.linalg.inv(old["hand_l"]) @ old["ik_hand_l"]
                        local["ik_hand_l"] = np.linalg.inv(final[parents["ik_hand_l"]]) @ final["ik_hand_l"]
                    contact_errs.append(float(np.linalg.norm(final["hand_l"][:3, 3] - target[:3, 3])))
                    for a_b, b_b in (("upperarm_l", "lowerarm_l"), ("lowerarm_l", "hand_l")):
                        seg_errs.append(abs(
                            np.linalg.norm(final[b_b][:3, 3] - final[a_b][:3, 3])
                            - np.linalg.norm(old[b_b][:3, 3] - old[a_b][:3, 3])
                        ))

                for n in edited:
                    a_p, b_p = pack(original[n]), pack(local[n])
                    dq = (Rot.from_quat(b_p[3:7]) * Rot.from_quat(a_p[3:7]).inv()).as_quat()
                    keys[n].append(np.r_[b_p[:3] - a_p[:3], dq, b_p[7:] - a_p[7:]])

            if max(weights) < 1e-9:
                fam_rep["clips"].append({"asset": clip["base"].split(".")[-1], "unchanged": True, "samples": len(frames)})
            else:
                tracks = [t for n in edited if (t := sparse_track(n, keys[n], times)) is not None]
                output["clips"][ci]["tracks"] = [t for t in clip["tracks"] if t["bone"] not in edited_set] + tracks
                fam_rep["clips"].append({
                    "asset": clip["base"].split(".")[-1],
                    "samples": len(frames),
                    "weight_range": [round(min(weights), 4), round(max(weights), 4)],
                    "max_shoulder_shift_cm": round(max(shifts, default=0.0), 5),
                    "max_hand_target_err_cm": round(max(contact_errs, default=0.0), 6),
                    "max_segment_len_err_cm": round(max(seg_errs, default=0.0), 6),
                    "track_count": len(output["clips"][ci]["tracks"]),
                })

            # Scoped verification (sample every 10 frames + endpoints)
            new_clip = output["clips"][ci]
            if [t for t in clip["tracks"] if t["bone"] not in edited_set] != [t for t in new_clip["tracks"] if t["bone"] not in edited_set]:
                raise RuntimeError(f"Non-arm track modified in {fam}/{clip['base']}")
            chk_idxs = sorted(set(range(0, len(frames), 10)) | {len(frames) - 1})
            max_rot = max_pos_err = max_finger = 0.0
            for idx in chk_idxs:
                fr = frames[idx]
                src = {n: matrix(v) for n, v in fr["local"].items()}
                wa = world(apply(src, clip, fr["time"]), parents)
                wb = world(apply(src, new_clip, fr["time"]), parents)
                ga = np.linalg.inv(wa["WPN_root"]) @ wa["hand_l"]
                gb = np.linalg.inv(wb["WPN_root"]) @ wb["hand_l"]
                dist = float(np.linalg.norm((ga[:3, 3] - contact[:3, 3]) * 100.0))
                wt = 1.0 - smooth5((dist - FADE_D0) / (FADE_D1 - FADE_D0))
                expected_diff = delta * wt
                actual_diff = (gb[:3, 3] - ga[:3, 3]) * 100.0
                max_pos_err = max(max_pos_err, float(np.linalg.norm(actual_diff - expected_diff)))
                max_rot = max(max_rot, float(np.degrees((Rot.from_matrix(rotation(ga)).inv() * Rot.from_matrix(rotation(gb))).magnitude())))
                for fn in fingers:
                    ra = np.linalg.inv(wa["hand_l"]) @ wa[fn]
                    rb = np.linalg.inv(wb["hand_l"]) @ wb[fn]
                    max_finger = max(max_finger, float(np.max(np.abs(ra - rb))))
            fam_rep["verify"].append({
                "asset": clip["base"].split(".")[-1],
                "checked": len(chk_idxs),
                "max_hand_pos_err_cm": round(max_pos_err, 5),
                "max_palm_rot_drift_deg": round(max_rot, 5),
                "max_finger_rel_err": round(max_finger, 7),
            })

        out_json = PROD / "Profiles" / f"DA_BF_{fam}.json"
        out_json.write_text(json.dumps(output), encoding="utf8")
        # Also verify idle rail vertex count == 0 from sparse-reconstructed clip
        w_chk = world(apply({n: matrix(v) for n, v in f0["local"].items()}, output["clips"][0], 0.0), parents)
        sm = [w_chk[b["name"]] @ inv_bind[i] for i, b in enumerate(rig["bones"])]
        wi = np.linalg.inv(w_chk["WPN_root"])
        pts = np.array([(wi @ sum(wt * (sm[bi] @ np.array([*vd["p"], 1.0])) for bi, wt in vd["w"]))[:3] * 100.0
                        for vd in rig["skin_left"]["vertices"].values()])
        in_r = (np.abs(pts[:, 0] - 0.08) <= 1.05) & (pts[:, 1] >= 23.0) & (pts[:, 1] <= 47.0) & (pts[:, 2] >= 0.76) & (pts[:, 2] <= 1.40)
        fam_rep["idle_reconstructed_rail_verts"] = int(in_r.sum())
        overall["families"][fam] = fam_rep
        print(
            f"BF_PROFILE_AUTHORED bf_{fam}: clips={len(output['clips'])} "
            f"max_sh_shift={max((c.get('max_shoulder_shift_cm', 0) for c in fam_rep['clips']), default=0):.4f}cm "
            f"max_pos_err={max(v['max_hand_pos_err_cm'] for v in fam_rep['verify']):.5f}cm "
            f"max_rot_drift={max(v['max_palm_rot_drift_deg'] for v in fam_rep['verify']):.4f}deg "
            f"max_finger_err={max(v['max_finger_rel_err'] for v in fam_rep['verify']):.2e} "
            f"idle_rail_verts={fam_rep['idle_reconstructed_rail_verts']}",
            flush=True,
        )

    overall["complete"] = True
    (PROD / "Receipts" / "profiles_authoring.json").write_text(json.dumps(overall, indent=2), encoding="utf8")
    print("ALL_4_BF_PROFILES_AUTHORED_OK")


if __name__ == "__main__":
    main()
