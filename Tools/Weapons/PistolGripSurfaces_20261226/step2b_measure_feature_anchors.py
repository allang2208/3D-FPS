"""Measure exact feature anchors (screws, mag-release, crest, smooth boundary polylines) in each solved grip frame."""
import json, math, struct
from pathlib import Path
import numpy as np

REF = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PistolGripSurfaces_20261226\RefTruth")
frames = json.loads((REF / "grip_3d_frames.json").read_text(encoding="utf-8"))


def load_bin(name: str):
    data = (REF / name).read_bytes()
    nv, nt = struct.unpack_from("<II", data, 0)
    v = np.frombuffer(data, dtype="<f4", count=nv * 3, offset=8).reshape(nv, 3).copy()
    t = np.frombuffer(data, dtype="<u4", count=nt * 3, offset=8 + nv * 12).reshape(nt, 3).copy()
    return v, t


def to_frame(pts_ue_cm, fr):
    orig = np.array(fr["origin_ue_cm"])
    e_s = np.array(fr["e_side_ue"])
    e_f = np.array(fr["e_fwd_ue"])
    e_u = np.array(fr["e_up_ue"])
    d = (pts_ue_cm - orig) * 10.0  # mm
    return np.stack([d @ e_s, d @ e_f, d @ e_u], axis=-1)  # (N, 3) -> [s, v, u]


anchors = {}

# 1) M1911: find exact top/bottom grip screws and mag release button on host_m1911
fr = frames["m1911"]
hv, _ = load_bin("host_m1911.bin")
sv, _ = load_bin("old_m1911_surf.bin")
hp = to_frame(hv, fr)
sp = to_frame(sv, fr)
# Screws on walnut panel are circular vertex clusters near u in [+34,+50] and [-50,-34], s > 13.5mm
for tag, ulo, uhi in [("top_screw", 35.0, 49.0), ("bot_screw", -49.0, -35.0)]:
    m = (hp[:, 0] > 12.0) & (hp[:, 2] > ulo) & (hp[:, 2] < uhi) & (hp[:, 1] > -16.0) & (hp[:, 1] < 0.0)
    sub = hp[m]
    # Screw head sits slightly recessed or protruding -> find dense circular cluster around median
    print(f"M1911 {tag}: n={len(sub)} v_med={np.median(sub[:,1]):.2f} u_med={np.median(sub[:,2]):.2f} s_range=[{sub[:,0].min():.2f},{sub[:,0].max():.2f}]")
# Check which side (+s vs -s) has the mag release button (protruding s > 16mm near upper front u in [25,52], v > 2)
for side_lbl, sgn in [("+s", 1.0), ("-s", -1.0)]:
    m = (hp[:, 0] * sgn > 15.5) & (hp[:, 2] > 20.0) & (hp[:, 2] < 55.0) & (hp[:, 1] > 0.0) & (hp[:, 1] < 25.0)
    sub = hp[m]
    if len(sub):
        print(f"M1911 upper-front protrusion {side_lbl}: n={len(sub)} v=[{sub[:,1].min():.1f},{sub[:,1].max():.1f}] u=[{sub[:,2].min():.1f},{sub[:,2].max():.1f}] s_max={np.max(sub[:,0]*sgn):.2f}")
# M1911 walnut outer panel extent (s > 13.5mm)
wm = (hp[:, 0] > 13.5) & (hp[:, 2] > -55.0) & (hp[:, 2] < 55.0) & (hp[:, 1] > -26.0) & (hp[:, 1] < 10.0)
print(f"M1911 walnut (+s>13.5): v=[{hp[wm,1].min():.2f},{hp[wm,1].max():.2f}] u=[{hp[wm,2].min():.2f},{hp[wm,2].max():.2f}] s_max={hp[wm,0].max():.2f}")

# 2) G18: check host grip extent, finger grooves, and mag release button side
fr = frames["g18"]
hv, _ = load_bin("host_g18.bin")
sv, _ = load_bin("old_g18_surf.bin")
hp = to_frame(hv, fr)
sp = to_frame(sv, fr)
gm = (np.abs(hp[:, 0]) < 20.0) & (hp[:, 2] > -52.0) & (hp[:, 2] < 52.0) & (hp[:, 1] > -35.0) & (hp[:, 1] < 35.0)
gh = hp[gm]
print(f"\nG18 host grip crop: s=[{gh[:,0].min():.2f},{gh[:,0].max():.2f}] v=[{gh[:,1].min():.2f},{gh[:,1].max():.2f}] u=[{gh[:,2].min():.2f},{gh[:,2].max():.2f}]")
# Slice host_g18 in 14 bands along u in [-42,+42] to inspect exact front/rear/thickness
for k in range(14):
    ua = -42.0 + k * 6.0
    ub = ua + 6.0
    m = (gh[:, 2] >= ua) & (gh[:, 2] < ub) & (gh[:, 0] > 8.0)
    if m.sum() >= 3:
        print(f"  G18 u=[{ua:+5.1f},{ub:+5.1f}]: v=[{gh[m,1].min():+6.2f},{gh[m,1].max():+6.2f}] s_max={gh[m,0].max():5.2f} (n={m.sum()})")
for side_lbl, sgn in [("+s", 1.0), ("-s", -1.0)]:
    m = (gh[:, 0] * sgn > 15.2) & (gh[:, 2] > 18.0) & (gh[:, 2] < 50.0)
    if m.sum():
        print(f"  G18 protrusion {side_lbl} (|s|>15.2, u>18): n={m.sum()} v=[{gh[m,1].min():.1f},{gh[m,1].max():.1f}] u=[{gh[m,2].min():.1f},{gh[m,2].max():.1f}] s_max={np.max(gh[m,0]*sgn):.2f}")

# 3) Pit Viper 2011: exact 4-edge trapezoid of old_pv2011_surf + VIP triangle badge center
fr = frames["pv2011_vip"]
sv, _ = load_bin("old_pv2011_vip.bin")
sp = to_frame(sv, fr)
# Find VIP badge vertices (protruding slightly above side panel, s > 15.7mm, u < -10, v < 0)
side_pos = sp[sp[:, 0] > 10.0]
print(f"\nPV2011_VIP side_pos: s_p50={np.median(side_pos[:,0]):.2f} s_p95={np.percentile(side_pos[:,0],95):.2f} s_max={side_pos[:,0].max():.2f}")
# Print v_lo/v_hi & u_lo/u_hi of side panel
for k in range(10):
    ua = -32.0 + k * 6.5
    ub = ua + 6.5
    m = (side_pos[:, 2] >= ua) & (side_pos[:, 2] < ub)
    if m.sum() >= 5:
        print(f"  PV2011 u=[{ua:+5.1f},{ub:+5.1f}]: v=[{side_pos[m,1].min():+6.2f},{side_pos[m,1].max():+6.2f}] s_med={np.median(side_pos[m,0]):5.2f}")

# 4) RSH-12 Heavy & QuickDraw exact bolt ring circle center
for rk in ("rsh12_heavy", "rsh12_qd"):
    fr = frames[rk]
    sv, _ = load_bin(fr["surf_bin"])
    sp = to_frame(sv, fr)
    # In the hole region u in [-32,-12], v in [-6,+8], look for inner boundary ring
    side_pos = sp[(sp[:, 0] > 10.0) & (sp[:, 2] > -35.0) & (sp[:, 2] < -10.0) & (sp[:, 1] > -8.0) & (sp[:, 1] < 10.0)]
    # Check vertices near hole center by finding sparse interior disk
    grid_v = np.linspace(-6, 8, 29)
    grid_u = np.linspace(-32, -12, 41)
    best_r, best_c = 0.0, (0.0, 0.0)
    pts2 = side_pos[:, [1, 2]]
    for gv in grid_v:
        for gu in grid_u:
            d = np.min(np.linalg.norm(pts2 - np.array([gv, gu]), axis=1))
            if d > best_r:
                best_r, best_c = float(d), (float(gv), float(gu))
    print(f"\n{rk} screw-hole center: v={best_c[0]:+.2f}mm u={best_c[1]:+.2f}mm hole_r={best_r:.2f}mm")
