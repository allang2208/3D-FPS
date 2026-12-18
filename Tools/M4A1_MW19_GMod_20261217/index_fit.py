"""Ported from GPT IndexFit_20261217/anatomy.py (R5) for M4A1 V9 right index finger.
Recovers V9 open-hand cross-sections along a parabolic-fillet swept centerline, aligns the
3 index phalanges in a single anatomical flexion plane (pip=14 deg, dip=5 deg), and solves
the exact rest-space Shape Key (V9_Index) delta that removes LBS pinching/twisting."""
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
import motion

CHAIN = np.array([motion.bidx[f'index_0{k}_r'] for k in (1, 2, 3)], dtype=int)
WEIGHT = motion.wts[:, CHAIN].sum(1)
ZONE = np.flatnonzero(WEIGHT > 0.002)

_RAW_OPEN = np.load(motion.BASE / 'Work/DE50XViewStudy_R4_20261216/bind.npz')
P0 = _RAW_OPEN['positions'].astype('d') * np.array([1.0, -1.0, 1.0])
ORIGINS = np.array(motion.meta['v9_bind_origins'], dtype='d')
ORIENT = np.array(motion.meta['v9_bind_orientation'], dtype='d')
RAW_JOINTS = ORIGINS[CHAIN]
AXES = -ORIENT[CHAIN, :, 0]
L_OPEN = motion.norm(np.diff(RAW_JOINTS, axis=0))

INDEX_DETAIL_DIR = motion.DE50X_ART / 'Thumb_R12'

def xform(p, M):
    return motion.mv(M[:3, :3], p) + M[:3, 3]

def sweep(s, d, z, l=L_OPEN):
    """Parabolic fillet around PIP/DIP hinges keeps neighbouring cross-sections disjoint."""
    p = s[:, None] * d[0]
    tangent = np.tile(d[0], (len(s), 1))
    for joint, span, delta in zip(l.cumsum(), [0.69, 0.53], np.diff(d, axis=0)):
        y = s - joint
        a = np.clip((y + span) / (2.0 * span), 0.0, 1.0)
        p += (span * a * a + np.maximum(y - span, 0.0))[:, None] * delta
        tangent += a[:, None] * delta
    y = motion.unit(tangent)
    x = motion.unit(np.cross(y, z))
    return p, x, np.cross(x, y)

# Precompute V9 open-hand cross-section coordinates (s, xd, zd) for every vertex in ZONE
_orig = P0[ZONE] - RAW_JOINTS[0]
S_COORD = _orig @ AXES[0]
for _ in range(8):
    _base, _dx, _dz = sweep(S_COORD, AXES, ORIENT[CHAIN[0], :, 2])
    S_COORD += ((_orig - _base) * np.cross(_dz, _dx)).sum(1)
XD_COORD = ((_orig - _base) * _dx).sum(1)
ZD_COORD = ((_orig - _base) * _dz).sum(1)

def blend3(a, b, u):
    return a + (b - a) * np.asarray(u)[..., None]

def skin_matrix(b_frame):
    return (motion.wts[ZONE] @ (b_frame @ motion.inv(motion.bind))[:, :3].reshape(-1, 12)).reshape(-1, 3, 4)

def skin_zone(j_mat, p_zone):
    return motion.mv(j_mat[:, :, :3], p_zone) + j_mat[:, :, 3]

def unskin_zone(j_mat, dp_zone):
    return np.linalg.solve(j_mat[:, :, :3], dp_zone[..., None])[:, :, 0]

def frames(d, z):
    x = motion.unit(np.cross(d, z))
    return np.stack([x, d, np.cross(x, d)], axis=-1)

def dirs(heading, axis, pip=14.0, dip=5.0):
    d = motion.unit(np.array(heading, dtype='d'))
    a = motion.unit(np.cross(np.cross(d, np.array(axis, dtype='d')), d))
    return Rotation.from_rotvec(np.radians([0.0, pip, pip + dip])[:, None] * a).apply(d), a

def surface(p, ori, d, z, l=L_OPEN, tip=1.90, w_scale=1.13, d_scale=1.12):
    """Reconstruct smooth, fuller anatomical V9 index surface along swept parabolic centerline (R6).
    Eliminates R5 overly-long/thin rod silhouette: compact human length (~76-78 mm MCP->tip),
    fuller muscular shaft & knuckle volume (no pinched MCP waist, no pencil distal taper)."""
    s = S_COORD
    t = (
        s
        + (l[0] - L_OPEN[0]) * np.clip(s / L_OPEN[0], 0.0, 1.0)
        + (l[1] - L_OPEN[1]) * np.clip((s - L_OPEN[0]) / L_OPEN[1], 0.0, 1.0)
        + (tip - (s.max() - sum(L_OPEN))) * np.maximum(s - sum(L_OPEN), 0.0) / (s.max() - sum(L_OPEN))
    )
    center, x, u = sweep(t, d, z, l)
    gain = motion.smooth(0.40, 2.20, s) * motion.smooth(0.06, 0.94, WEIGHT[ZONE])

    def bump(a, r):
        return np.exp(-((s - a) / r) ** 2)

    width = w_scale * (1.00 + 0.042 * bump(4.0, 0.62) + 0.025 * bump(6.65, 0.45) - 0.012 * motion.smooth(5.5, 8.6, s))
    depth = d_scale * (1.00 + 0.042 * bump(4.06, 0.55) + 0.022 * bump(6.65, 0.45) + 0.018 * motion.smooth(6.8, 8.6, s))
    xadj = XD_COORD * depth + 0.042 * bump(4.02, 0.52) * motion.smooth(0.0, 0.8, XD_COORD)
    zadj = ZD_COORD * width
    return blend3(p, ori + center + x * xadj[:, None] + u * zadj[:, None], gain)

def solve_m4_inspect(bones_arr, actors_arr, times_sec,
                     heading=(-0.004, 1.0, 0.115), axis=(0.16, 0.0, 1.0),
                     pip=18.0, dip=14.0, surf_l=(3.74, 2.28), tip=1.90,
                     w_scale=1.13, d_scale=1.12,
                     t_in=(0.14, 0.40), t_out=(4.26, 4.64), ref_frame=200):
    """Apply R6 anatomical IndexFit (compact natural length ~77 mm, fuller human shaft/knuckle
    cross-section, relaxed 18/14 deg curve aligned with M4 receiver) + exact V9_Index Shape Key."""
    g = actors_arr[:, 0].astype('d')
    m = motion.inv(g)[:, None] @ bones_arr[:, CHAIN].astype('d')
    u = motion.smooth(t_in[0], t_in[1], times_sec) * (1.0 - motion.smooth(t_out[0], t_out[1], times_sec))

    d, z = dirs(heading, axis, pip, dip)
    target = frames(d, z)
    lengths = L_OPEN.copy()
    tr = m.copy()
    for j in range(3):
        tr[:, j, :3, :3] = motion.turn(m[:, j, :3, :3], target[j], u)
        if j:
            length = (1.0 - u) * motion.norm(m[:, j, :3, 3] - m[:, j - 1, :3, 3]) + u * lengths[j - 1]
            tr[:, j, :3, 3] = tr[:, j - 1, :3, 3] + tr[:, j - 1, :3, 1] * length[:, None]

    out_bones = bones_arr.copy()
    mask_u = u > 1e-6
    out_bones[np.ix_(mask_u, CHAIN)] = (g[:, None] @ tr)[mask_u]

    # Solve exact rest-space Shape Key delta at primary hero inspect frame ref_frame (f200)
    i = min(ref_frame, len(g) - 1)
    j_mat = skin_matrix(out_bones[i].astype('d'))
    old = skin_zone(j_mat, motion.ref[ZONE])
    local = xform(old, motion.inv(g[i]))
    fixed = surface(local, tr[i, 0, :3, 3], d, z, np.array(surf_l, dtype='d'), tip, w_scale=w_scale, d_scale=d_scale)
    key_delta = unskin_zone(j_mat, xform(fixed, g[i]) - old)
    return out_bones, u.astype('f'), key_delta.astype('d')
