"""Fit exact 3D symmetry plane (e_side near +X) & grip-rake axis (e_up, e_fwd) for all 7 grip domains!"""
import json, math, struct
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

REF = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PistolGripSurfaces_20261226\RefTruth")


def load_bin(name: str):
    data = (REF / name).read_bytes()
    nv, nt = struct.unpack_from("<II", data, 0)
    v = np.frombuffer(data, dtype="<f4", count=nv * 3, offset=8).reshape(nv, 3).copy()
    t = np.frombuffer(data, dtype="<u4", count=nt * 3, offset=8 + nv * 12).reshape(nt, 3).copy()
    return v, t  # UE-cm


def find_exact_symmetry_plane(pts: np.ndarray):
    """Find unit normal n (near +X) and plane point c minimizing mirror-reflection distance."""
    # Subsample up to 2500 points for blazing fast exact optimization
    if len(pts) > 2500:
        idx = np.linspace(0, len(pts) - 1, 2500, dtype=int)
        sub = pts[idx]
    else:
        sub = pts
    tree = cKDTree(pts)
    xc0 = 0.5 * (float(pts[:, 0].min()) + float(pts[:, 0].max()))
    c0 = np.array([xc0, float(pts[:, 1].mean()), float(pts[:, 2].mean())])

    # Coarse-to-fine grid search over (yaw_deg, roll_deg, dx_mm) around (1, 0, 0)
    best = (1e9, 0.0, 0.0, 0.0)
    for step_ang, step_d, span_ang, span_d in [
        (2.0, 0.05, 10.0, 0.20),
        (0.4, 0.01,  2.4, 0.06),
        (0.08, 0.002, 0.5, 0.015),
    ]:
        _, by, br, bd = best
        ys = np.arange(by - span_ang, by + span_ang + 1e-6, step_ang)
        rs = np.arange(br - span_ang, br + span_ang + 1e-6, step_ang)
        ds = np.arange(bd - span_d, bd + span_d + 1e-6, step_d)
        for ay in ys:
            ry = math.radians(ay)
            for ar in rs:
                rr = math.radians(ar)
                n = np.array([math.cos(rr) * math.cos(ry), math.cos(rr) * math.sin(ry), math.sin(rr)])
                for dd in ds:
                    c = c0 + np.array([dd, 0.0, 0.0])
                    proj = (sub - c) @ n
                    refl = sub - 2.0 * np.outer(proj, n)
                    dists, _ = tree.query(refl, workers=-1)
                    err = float(np.median(dists)) + 0.3 * float(np.percentile(dists, 85))
                    if err < best[0]:
                        best = (err, ay, ar, dd)
    err, ay, ar, bd = best
    ry, rr = math.radians(ay), math.radians(ar)
    n = np.array([math.cos(rr) * math.cos(ry), math.cos(rr) * math.sin(ry), math.sin(rr)])
    n /= np.linalg.norm(n)
    c = c0 + np.array([bd, 0.0, 0.0])
    return n, c, err * 10.0, ay, ar


def fit_grip_frame(surf_bin: str, host_bin: str, fwd_sign: float):
    v, t = load_bin(surf_bin)
    e_side, ctr, sym_med_mm, yaw_deg, roll_deg = find_exact_symmetry_plane(v)

    # Construct initial in-plane axes (up ~ +Z, fwd ~ fwd_sign * +Y) orthogonal to e_side
    z_world = np.array([0.0, 0.0, 1.0])
    e_up0 = z_world - e_side * np.dot(z_world, e_side)
    e_up0 /= np.linalg.norm(e_up0)
    e_fwd0 = np.cross(e_up0, e_side)
    e_fwd0 /= np.linalg.norm(e_fwd0)
    # Orient e_fwd0 so dot(e_fwd0, [0, fwd_sign, 0]) > 0
    if e_fwd0[1] * fwd_sign < 0:
        e_fwd0 = -e_fwd0

    # Project side-face points (|s| > 55% max) into (u0, v0) and fit front/rear slopes!
    s_p = (v - ctr) @ e_side
    u_p = (v - ctr) @ e_up0
    v_p = (v - ctr) @ e_fwd0
    side_m = np.abs(s_p) > 0.55 * float(np.percentile(np.abs(s_p), 96))
    u_lo, u_hi = np.percentile(u_p[side_m], [18, 80])
    us, vf, vr = [], [], []
    for k in range(12):
        ua = u_lo + (u_hi - u_lo) * k / 12.0
        ub = u_lo + (u_hi - u_lo) * (k + 1) / 12.0
        m = side_m & (u_p >= ua) & (u_p <= ub)
        if m.sum() >= 6:
            us.append(0.5 * (ua + ub))
            vf.append(float(np.percentile(v_p[m], 98)))
            vr.append(float(np.percentile(v_p[m], 2)))
    mf = float(np.polyfit(us, vf, 1)[0])
    mr = float(np.polyfit(us, vr, 1)[0])
    mm = 0.5 * (mf + mr)
    rake_deg = math.degrees(math.atan(mm))
    af = math.degrees(math.atan(mf))
    ar = math.degrees(math.atan(mr))

    # Rotate (e_up0, e_fwd0) in symmetry plane by rake_deg so e_up runs STRICTLY ALONG grip centerline!
    e_up = e_up0 + mm * e_fwd0
    e_up /= np.linalg.norm(e_up)
    e_fwd = e_fwd0 - mm * e_up0
    e_fwd -= e_up * np.dot(e_fwd, e_up)
    e_fwd -= e_side * np.dot(e_fwd, e_side)
    e_fwd /= np.linalg.norm(e_fwd)

    # Re-center ctr to midpoint of (u, v) and exact symmetry plane s=0
    s_f = (v - ctr) @ e_side
    u_f = (v - ctr) @ e_up
    v_f = (v - ctr) @ e_fwd
    ctr = ctr + e_up * (0.5 * (float(u_f.min()) + float(u_f.max()))) + e_fwd * (0.5 * (float(v_f.min()) + float(v_f.max())))
    s_f = (v - ctr) @ e_side
    u_f = (v - ctr) @ e_up
    v_f = (v - ctr) @ e_fwd

    print(
        f"[{surf_bin:24s}] roll={roll_deg:+6.2f} yaw={yaw_deg:+6.2f} sym={sym_med_mm:.3f}mm "
        f"| rake(F/M/R)=({af:+5.1f}/{rake_deg:+5.1f}/{ar:+5.1f})deg "
        f"| u=[{u_f.min()*10:+.1f},{u_f.max()*10:+.1f}] v=[{v_f.min()*10:+.1f},{v_f.max()*10:+.1f}] s=[{s_f.min()*10:+.1f},{s_f.max()*10:+.1f}]mm"
    )
    return {
        "surf_bin": surf_bin,
        "host_bin": host_bin,
        "origin_ue_cm": [round(float(x), 5) for x in ctr],
        "e_side_ue": [round(float(x), 6) for x in e_side],
        "e_fwd_ue": [round(float(x), 6) for x in e_fwd],
        "e_up_ue": [round(float(x), 6) for x in e_up],
        "roll_deg": round(roll_deg, 3),
        "yaw_deg": round(yaw_deg, 3),
        "sym_med_mm": round(sym_med_mm, 3),
        "rake_deg_front": round(af, 2),
        "rake_deg_mid": round(rake_deg, 2),
        "rake_deg_rear": round(ar, 2),
        "u_mm": [round(float(u_f.min() * 10), 2), round(float(u_f.max() * 10), 2)],
        "v_mm": [round(float(v_f.min() * 10), 2), round(float(v_f.max() * 10), 2)],
        "s_mm": [round(float(s_f.min() * 10), 2), round(float(s_f.max() * 10), 2)],
    }


frames = {}
# M1911 muzzle points toward -Y (grip tilts +Y going up -> fwd_sign = +1); G18/PV2011/RSH12 muzzle points toward +Y (grip tilts -Y going up -> fwd_sign = +1 means +Y is muzzle/front? Let's keep fwd_sign = +1 = +Y uniformly!)
for k, sb, hb, fs in [
    ("m1911",         "old_m1911_surf.bin",       "host_m1911.bin",       +1.0),
    ("g18",           "old_g18_surf.bin",         "host_g18.bin",         -1.0),
    ("pv2011",        "old_pv2011_surf.bin",      "host_pv2011.bin",      -1.0),
    ("pv2011_vip",    "old_pv2011_vip.bin",       "host_pv2011.bin",      -1.0),
    ("rsh12_factory", "old_rsh12_surf.bin",       "host_rsh12.bin",       -1.0),
    ("rsh12_heavy",   "old_rsh12_heavy_surf.bin", "host_rsh12_heavy.bin", -1.0),
    ("rsh12_qd",      "old_rsh12_qd_surf.bin",    "host_rsh12_qd.bin",    -1.0),
]:
    frames[k] = fit_grip_frame(sb, hb, fs)

(REF / "grip_3d_frames.json").write_text(json.dumps(frames, indent=2), encoding="utf-8")
print("EXACT_FRAMES_SAVED ->", REF / "grip_3d_frames.json")
