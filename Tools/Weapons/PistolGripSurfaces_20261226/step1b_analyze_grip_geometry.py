"""Analyze exact 3D host grip profiles, symmetry plane, grip rake angles, front/rear edges, and old-surface envelopes."""
import json, math, struct
from pathlib import Path
import numpy as np

REF = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PistolGripSurfaces_20261226\RefTruth")


def load_bin(name: str):
    data = (REF / name).read_bytes()
    nv, nt = struct.unpack_from("<II", data, 0)
    off = 8
    verts = np.frombuffer(data, dtype="<f4", count=nv * 3, offset=off).reshape(nv, 3).copy()
    off += nv * 12
    tris = np.frombuffer(data, dtype="<u4", count=nt * 3, offset=off).reshape(nt, 3).copy()
    off += nt * 12
    mids = np.frombuffer(data, dtype="<i4", count=nt, offset=off).copy()
    return verts, tris, mids  # UE-cm!


def analyze_surface(name: str, host_name: str, host_mat_filter=None):
    sv, st, sm = load_bin(name)
    hv, ht, hm = load_bin(host_name)
    # Determine symmetry plane X_mid (all 4 pistols point along +Y or -Y in component space, X is thickness!)
    # Verify X span vs Y span vs Z span
    span = sv.max(axis=0) - sv.min(axis=0)
    xc = 0.5 * (sv[:, 0].min() + sv[:, 0].max())
    # Fit grip rake in (Y, Z) plane!
    # Slice Z into 12 bands across middle 60% of Z to find front (max Y) and rear (min Y) edges & centerline!
    zmin, zmax = sv[:, 2].min(), sv[:, 2].max()
    z_lo = zmin + 0.18 * (zmax - zmin)
    z_hi = zmax - 0.18 * (zmax - zmin)
    zs_fit, y_front, y_rear, y_mid = [], [], [], []
    for k in range(12):
        za = z_lo + (z_hi - z_lo) * (k / 12.0)
        zb = z_lo + (z_hi - z_lo) * ((k + 1) / 12.0)
        mask = (sv[:, 2] >= za) & (sv[:, 2] <= zb)
        if mask.sum() < 8:
            continue
        ys = sv[mask, 1]
        yf = float(np.percentile(ys, 98))
        yr = float(np.percentile(ys, 2))
        zs_fit.append(0.5 * (za + zb))
        y_front.append(yf)
        y_rear.append(yr)
        y_mid.append(0.5 * (yf + yr))
    zs_fit = np.array(zs_fit)
    # dy/dz slope for front, rear, and midline:
    slope_f = float(np.polyfit(zs_fit, y_front, 1)[0])
    slope_r = float(np.polyfit(zs_fit, y_rear, 1)[0])
    slope_m = float(np.polyfit(zs_fit, y_mid, 1)[0])
    ang_f = math.degrees(math.atan(slope_f))
    ang_r = math.degrees(math.atan(slope_r))
    ang_m = math.degrees(math.atan(slope_m))

    # Measure in grip-aligned frame (u = along grip UP along slope_m, v = perpendicular FORWARD)
    u_vec = np.array([0.0, slope_m, 1.0])
    u_vec /= np.linalg.norm(u_vec)
    v_vec = np.array([0.0, u_vec[2], -u_vec[1]])  # perpendicular toward +Y (front)
    origin_g = np.array([xc, float(np.mean(sv[:, 1])), float(np.mean(sv[:, 2]))])
    rel = sv - origin_g
    u_s = rel @ u_vec
    v_s = rel @ v_vec
    x_s = rel[:, 0]

    # Also check filtered host mesh in same grip-aligned frame!
    if host_mat_filter is not None:
        tmask = np.isin(hm, host_mat_filter)
        hv_idx = np.unique(ht[tmask])
        hsub = hv[hv_idx]
    else:
        # Take host verts near the surface bbox (+2cm margin)
        bmin = sv.min(axis=0) - 2.0
        bmax = sv.max(axis=0) + 2.0
        hsub = hv[np.all((hv >= bmin) & (hv <= bmax), axis=1)]
    hrel = hsub - origin_g
    hu = hrel @ u_vec
    hv_p = hrel @ v_vec
    hx = hrel[:, 0]

    # Profile slices along u (10 slices from u_min to u_max) showing v_min, v_max, and half-width |x|
    slices = []
    for k in range(9):
        ua = float(u_s.min() + (u_s.max() - u_s.min()) * (k / 9.0))
        ub = float(u_s.min() + (u_s.max() - u_s.min()) * ((k + 1) / 9.0))
        smask = (u_s >= ua) & (u_s <= ub)
        hmask = (hu >= ua) & (hu <= ub)
        if smask.sum() > 2:
            slices.append({
                "u_cm": round(0.5 * (ua + ub), 3),
                "surf_v": [round(float(v_s[smask].min()), 3), round(float(v_s[smask].max()), 3)],
                "surf_x_abs_max": round(float(np.abs(x_s[smask]).max()), 3),
                "host_v": [round(float(hv_p[hmask].min()), 3), round(float(hv_p[hmask].max()), 3)] if hmask.sum() > 2 else None,
                "host_x_abs_max": round(float(np.abs(hx[hmask]).max()), 3) if hmask.sum() > 2 else None,
            })

    out = {
        "surface": name,
        "host": host_name,
        "verts": int(len(sv)),
        "tris": int(len(st)),
        "x_center_cm": round(float(xc), 4),
        "x_half_width_cm": round(float(0.5 * span[0]), 4),
        "origin_cm": [round(float(x), 4) for x in origin_g],
        "rake_deg_front": round(ang_f, 2),
        "rake_deg_rear": round(ang_r, 2),
        "rake_deg_mid": round(ang_m, 2),
        "u_vec_ue": [round(float(x), 5) for x in u_vec],
        "v_vec_ue": [round(float(x), 5) for x in v_vec],
        "surf_u_range_cm": [round(float(u_s.min()), 3), round(float(u_s.max()), 3)],
        "surf_v_range_cm": [round(float(v_s.min()), 3), round(float(v_s.max()), 3)],
        "host_u_range_cm": [round(float(hu.min()), 3), round(float(hu.max()), 3)] if len(hu) else None,
        "host_v_range_cm": [round(float(hv_p.min()), 3), round(float(hv_p.max()), 3)] if len(hv_p) else None,
        "slices": slices,
    }
    print(f"[{name:24s}] x_c={xc:7.3f} hw={0.5*span[0]:5.3f}cm | rake(F/M/R)={ang_f:6.2f}/{ang_m:6.2f}/{ang_r:6.2f} deg | u=[{u_s.min():.2f},{u_s.max():.2f}] v=[{v_s.min():.2f},{v_s.max():.2f}]")
    return out


results = {}
results["m1911"] = analyze_surface("old_m1911_surf.bin", "host_m1911.bin", host_mat_filter=None)
results["g18"] = analyze_surface("old_g18_surf.bin", "host_g18.bin", host_mat_filter=None)
results["pv2011"] = analyze_surface("old_pv2011_surf.bin", "host_pv2011.bin", host_mat_filter=None)
results["pv2011_vip"] = analyze_surface("old_pv2011_vip.bin", "host_pv2011.bin", host_mat_filter=None)
results["rsh12_factory"] = analyze_surface("old_rsh12_surf.bin", "host_rsh12.bin", host_mat_filter=None)
results["rsh12_heavy"] = analyze_surface("old_rsh12_heavy_surf.bin", "host_rsh12_heavy.bin", host_mat_filter=None)
results["rsh12_qd"] = analyze_surface("old_rsh12_qd_surf.bin", "host_rsh12_qd.bin", host_mat_filter=None)

(REF / "grip_geometry_analysis.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
print("ANALYSIS_SAVED ->", REF / "grip_geometry_analysis.json")
