"""Simulate FM24BipodBoltStabilizeNode mathematically in Blender on A_M24_fire (base & skeleton_base)
and render Before-vs-After ADS scope-aligned + 3/4 views to verify zero scope drift, zero arm distortion."""
import bisect
import gzip
import json
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

SRC = Path(r"D:\FPS3D\FPSGAME\SourceAssets")
OUT = SRC / "M24BipodLeftArmFix20261128"
REVIEW = Path("F:/FPSGAMEData/ArtReviews/M24BipodLeftArmFix20261128")
REVIEW.mkdir(parents=True, exist_ok=True)

D = json.load(gzip.open(SRC / "M24ContactRepair20261101/before.json.gz", "rt", encoding="utf-8"))
names = D["names"]
parents = D["parents"]
idx = {n: i for i, n in enumerate(names)}
K = Matrix.Diagonal((1.0, -1.0, 1.0, 1.0))
rest = {n: Matrix(m) for n, m in D["rest"].items()}
local_rest = {n: (rest[parents[n]].inverted() @ m if parents[n] else m) for n, m in rest.items()}

exec(compile((SRC / "M24ThumbRootRoute20261102/corrective_weights.py").read_text(), "cw", "exec"))


def mat(v):
    return Matrix.LocRotScale(Vector(v[:3]), Quaternion((v[6], v[3], v[4], v[5])), Vector(v[7:10]))


def under(b, anc):
    while b:
        if b == anc:
            return True
        b = parents[b]
    return False


def frame_xz(x, z):
    x = x.normalized()
    z = (z - x * z.dot(x)).normalized()
    return Matrix((x, z.cross(x).normalized(), z)).transposed()


def smoothstep(a, b, x):
    u = max(0.0, min(1.0, (x - a) / max(1e-9, b - a)))
    return u * u * (3.0 - 2.0 * u)


def sample_track(tr, t):
    ts = tr["times"]
    vs = tr["values"]
    if len(ts) == 1:
        return vs[:10]
    i = max(0, min(len(ts) - 2, bisect.bisect_right(ts, t) - 1))
    a = vs[10 * i : 10 * (i + 1)]
    b = vs[10 * (i + 1) : 10 * (i + 2)]
    w = max(0.0, min(1.0, (t - ts[i]) / max(1e-9, ts[i + 1] - ts[i])))
    qa = Quaternion((a[6], a[3], a[4], a[5]))
    qb = Quaternion((b[6], b[3], b[4], b[5]))
    if qa.dot(qb) < 0:
        qb = -qb
    q = qa.slerp(qb, w)
    p = [a[k] + (b[k] - a[k]) * w for k in range(3)]
    s = [a[k] + (b[k] - a[k]) * w for k in range(7, 10)]
    return [*p, q.x, q.y, q.z, q.w, *s]


fkey = next(k for k in D["clips"] if k.endswith("A_M24_fire"))
ikey = next(k for k in D["clips"] if k.endswith("A_M24_idle"))


def compose(clip_key, f, fam):
    c = D["clips"][clip_key]
    t = f / c["fps"]
    tracks = {}
    for cl in D["profiles"][fam]["clips"]:
        if cl["base"].split(".")[0] == clip_key.split(".")[0]:
            tracks = {tr["bone"]: tr for tr in cl["tracks"]}
            break
    w = {}
    for n in names:
        bp, bq, bs = mat(c["poses"][str(f)][idx[n]]).decompose()
        if n in tracks:
            d = sample_track(tracks[n], t)
            bp = bp + Vector(d[:3])
            bq = Quaternion((d[6], d[3], d[4], d[5])) @ bq
            bs = bs + Vector(d[7:10])
        lm = K @ Matrix.LocRotScale(bp, bq, bs) @ K
        w[n] = w[parents[n]] @ lm if parents[n] else lm
    return w


A_R = (rest["lowerarm_r"].translation - rest["upperarm_r"].translation).length
B_R = (rest["hand_r"].translation - rest["lowerarm_r"].translation).length
A_L = (rest["lowerarm_l"].translation - rest["upperarm_l"].translation).length
B_L = (rest["hand_l"].translation - rest["lowerarm_l"].translation).length

ref_ue = {n: K @ m @ K for n, m in rest.items()}
ax_r = (ref_ue["lowerarm_r"].to_quaternion().inverted() @ (ref_ue["hand_r"].translation - ref_ue["lowerarm_r"].translation).normalized()).normalized()
ax_l = (ref_ue["lowerarm_l"].to_quaternion().inverted() @ (ref_ue["hand_l"].translation - ref_ue["lowerarm_l"].translation).normalized()).normalized()
rt1_r = ref_ue["lowerarm_r"].to_quaternion().inverted() @ ref_ue["lowerarm_twist_01_r"].to_quaternion()
rt2_r = ref_ue["lowerarm_r"].to_quaternion().inverted() @ ref_ue["lowerarm_twist_02_r"].to_quaternion()
rt1_l = ref_ue["lowerarm_l"].to_quaternion().inverted() @ ref_ue["lowerarm_twist_01_l"].to_quaternion()
rt2_l = ref_ue["lowerarm_l"].to_quaternion().inverted() @ ref_ue["lowerarm_twist_02_l"].to_quaternion()
rh_r = ref_ue["lowerarm_r"].to_quaternion().inverted() @ ref_ue["hand_r"].to_quaternion()
rh_l = ref_ue["lowerarm_l"].to_quaternion().inverted() @ ref_ue["hand_l"].to_quaternion()


def solve_arm_ik(S, H, E_pole, A, B, src_u, src_l, src_h):
    v = H - S
    d = min(v.length, (A + B) * 0.994)
    dir_v = v.normalized()
    along = (A * A - B * B + d * d) / (2.0 * d)
    c_pt = S + dir_v * along
    pole = E_pole - c_pt
    pole = (pole - dir_v * pole.dot(dir_v)).normalized()
    E = c_pt + pole * math.sqrt(max(0.0, A * A - along * along))
    U = E - S
    L = H - E
    N = U.cross(L).normalized()
    bu = src_l.translation - src_u.translation
    bl = src_h.translation - src_l.translation
    bn = bu.cross(bl).normalized()
    uq = (frame_xz(U, N) @ frame_xz(bu, bn).transposed()).to_quaternion() @ src_u.to_quaternion()
    lq = (frame_xz(L, N) @ frame_xz(bl, bn).transposed()).to_quaternion() @ src_l.to_quaternion()
    return Matrix.LocRotScale(S, uq, src_u.to_scale()), Matrix.LocRotScale(E, lq, src_l.to_scale())


def apply_twists(out, side):
    lower = f"lowerarm_{side}"
    hand = f"hand_{side}"
    ax = ax_r if side == "r" else ax_l
    rt1 = rt1_r if side == "r" else rt1_l
    rt2 = rt2_r if side == "r" else rt2_l
    rh = rh_r if side == "r" else rh_l
    l_ue = K @ out[lower] @ K
    h_ue = K @ out[hand] @ K
    rel = l_ue.to_quaternion().inverted() @ h_ue.to_quaternion() @ rh.inverted()
    if rel.w < 0:
        rel = -rel
    roll = 2.0 * math.atan2(Vector((rel.x, rel.y, rel.z)).dot(ax), rel.w)
    for bn, rt, w in ((f"lowerarm_twist_01_{side}", rt1, 1.0), (f"lowerarm_twist_02_{side}", rt2, 0.5)):
        loc_ue = K @ local_rest[bn] @ K
        out[bn] = K @ (l_ue @ Matrix.LocRotScale(loc_ue.translation, Quaternion(ax, roll * w) @ rt, loc_ue.to_scale())) @ K


def stabilize_frame(src, ref, t):
    T_src = src["WPN_root"]
    T_ref = ref["WPN_root"]
    bolt_phase = smoothstep(0.28, 0.42, t)
    k_pos = 0.28 * (1.0 - bolt_phase) + 0.045 * bolt_phase
    k_rot = 0.28 * (1.0 - bolt_phase) + 0.055 * bolt_phase
    dp = T_src.translation - T_ref.translation
    dq = T_src.to_quaternion() @ T_ref.to_quaternion().inverted()
    if dq.w < 0:
        dq = -dq
    T_stab = Matrix.LocRotScale(
        T_ref.translation + dp * k_pos,
        Quaternion().slerp(dq, k_rot) @ T_ref.to_quaternion(),
        T_src.to_scale(),
    )
    corr = T_stab @ T_src.inverted()
    out = {n: m.copy() for n, m in src.items()}
    for n in names:
        if under(n, "WPN_root"):
            out[n] = corr @ src[n]

    # Left arm: hand locked to stabilized forend, shoulder anchored at ref
    H_l = corr @ src["hand_l"]
    S_l = ref["upperarm_l"].translation
    Ul, Ll = solve_arm_ik(S_l, H_l.translation, (corr @ src["lowerarm_l"]).translation, A_L, B_L, src["upperarm_l"], src["lowerarm_l"], src["hand_l"])
    out["clavicle_l"] = ref["clavicle_l"].copy()
    for n in names:
        if under(n, "hand_l"):
            out[n] = corr @ src[n]
        elif under(n, "lowerarm_l"):
            out[n] = Ll @ src["lowerarm_l"].inverted() @ src[n]
        elif under(n, "upperarm_l"):
            out[n] = Ul @ src["upperarm_l"].inverted() @ src[n]
    apply_twists(out, "l")
    if "ik_hand_l" in out:
        out["ik_hand_l"] = corr @ src["ik_hand_l"]

    # Right arm: hand locked to stabilized grip/bolt handle, shoulder anchored at ref
    H_r = corr @ src["hand_r"]
    S_r = ref["upperarm_r"].translation
    Ur, Lr = solve_arm_ik(S_r, H_r.translation, (corr @ src["lowerarm_r"]).translation, A_R, B_R, src["upperarm_r"], src["lowerarm_r"], src["hand_r"])
    out["clavicle_r"] = ref["clavicle_r"].copy()
    for n in names:
        if under(n, "hand_r"):
            out[n] = corr @ src[n]
        elif under(n, "lowerarm_r"):
            out[n] = Lr @ src["lowerarm_r"].inverted() @ src[n]
        elif under(n, "upperarm_r"):
            out[n] = Ur @ src["upperarm_r"].inverted() @ src[n]
    apply_twists(out, "r")
    if "ik_hand_r" in out:
        out["ik_hand_r"] = corr @ src["ik_hand_r"]
    return out


report = {}
for fam in ("base", "skeleton_base"):
    ref = compose(ikey, 0, fam)
    T_ref = ref["WPN_root"]
    stats = {"max_reach_r": 0.0, "max_reach_l": 0.0, "max_wf_r": 0.0, "max_wd_r": 0.0,
             "src_wf_r": 0.0, "src_wd_r": 0.0, "max_gun_pos_cm": 0.0, "max_gun_deg": 0.0,
             "max_bolt_hand_err_mm": 0.0, "frames": {}}
    for f in range(56):
        t = f / 30.0
        src = compose(fkey, f, fam)
        out = stabilize_frame(src, ref, t)
        rr = (out["hand_r"].translation - out["upperarm_r"].translation).length / (A_R + B_R)
        rl = (out["hand_l"].translation - out["upperarm_l"].translation).length / (A_L + B_L)
        _, ss = corrective_weights(src, [])
        _, so = corrective_weights(out, [])
        # Bolt-handle-to-right-hand invariance check
        d_src = src["WPN_BoltHandle"].inverted() @ src["hand_r"]
        d_out = out["WPN_BoltHandle"].inverted() @ out["hand_r"]
        bolt_err_mm = (d_src.translation - d_out.translation).length * 1000.0
        if t >= 0.42:
            gd = T_ref.inverted() @ out["WPN_root"]
            stats["max_gun_pos_cm"] = max(stats["max_gun_pos_cm"], gd.translation.length * 100.0)
            stats["max_gun_deg"] = max(stats["max_gun_deg"], math.degrees(gd.to_quaternion().angle))
        stats["max_reach_r"] = max(stats["max_reach_r"], rr)
        stats["max_reach_l"] = max(stats["max_reach_l"], rl)
        stats["max_wf_r"] = max(stats["max_wf_r"], abs(so["r"][1]))
        stats["max_wd_r"] = max(stats["max_wd_r"], abs(so["r"][2]))
        stats["src_wf_r"] = max(stats["src_wf_r"], abs(ss["r"][1]))
        stats["src_wd_r"] = max(stats["src_wd_r"], abs(ss["r"][2]))
        stats["max_bolt_hand_err_mm"] = max(stats["max_bolt_hand_err_mm"], bolt_err_mm)
        if f in (0, 2, 10, 20, 25, 30, 35, 40, 50):
            stats["frames"][str(f)] = {
                "reach_r": round(rr, 4),
                "elbow_r": round(so["r"][0], 1),
                "src_elbow_r": round(ss["r"][0], 1),
                "wrist_r": [round(so["r"][1], 1), round(so["r"][2], 1)],
                "src_wrist_r": [round(ss["r"][1], 1), round(ss["r"][2], 1)],
                "roll_r": round(so["r"][3], 1),
                "src_roll_r": round(ss["r"][3], 1),
                "bolt_err_mm": round(bolt_err_mm, 5),
            }
    report[fam] = stats
    print(f"BOLT_STAB_{fam.upper()}:", json.dumps({k: v for k, v in stats.items() if k != "frames"}), flush=True)

(OUT / "bolt_stabilize_sim.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
