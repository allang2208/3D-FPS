"""Calibrate MW19 c_akimbo_m1911 <-> Nightjar 1911 + V9 bare hands registration."""
from pathlib import Path
import json
import numpy as np
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK = PROJECT / "Work" / HERE.name
NATIVE = WORK / "native"

src = json.loads((WORK / "source.json").read_text(encoding="utf8"))
names = src["names"]
idsrc = {n: i for i, n in enumerate(names)}
parents = np.array(src["parents"])
nb = len(names)
S = 2.685
C = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
D = np.diag([-1.0, -1.0, 1.0, 1.0])

depths = np.zeros(nb, int)
for j, k in enumerate(parents):
    if k >= 0:
        depths[j] = depths[k] + 1
levels = [np.where(depths == i)[0] for i in range(1, depths.max() + 1)]


def load_anim(idx):
    d = np.load(NATIVE / f"anim_{idx:02d}.npz")
    return d["p"].astype("d"), Rotation.from_quat(d["q"].astype("d").reshape(-1, 4)).as_matrix().reshape(-1, nb, 3, 3)


def load_weights(seq_name):
    return np.load(NATIVE / f"weights_{src['sequences'][seq_name]['index']:02d}.npy").astype("d")


def fk(p, r):
    m = np.zeros((len(p), nb, 4, 4), dtype="d")
    m[:, :, :3, :3] = r
    m[:, :, :3, 3] = p
    m[:, :, 3, 3] = 1.0
    for lv in levels:
        m[:, lv] = m[:, parents[lv]] @ m[:, lv]
    return m


def apply_delta(p, r, anim_idx, w=None, frame_slice=None):
    dp, dr = load_anim(anim_idx)
    if frame_slice is not None:
        dp, dr = dp[frame_slice], dr[frame_slice]
    n = max(len(p), len(dp))
    if len(p) == 1 and n > 1:
        p, r = np.repeat(p, n, 0), np.repeat(r, n, 0)
    if len(dp) == 1 and n > 1:
        dp, dr = np.repeat(dp, n, 0), np.repeat(dr, n, 0)
    if w is None:
        w = np.ones(nb)
    rv = Rotation.from_matrix(dr.reshape(-1, 3, 3)).as_rotvec().reshape(n, nb, 3)
    dr_w = Rotation.from_rotvec((rv * w[None, :, None]).reshape(-1, 3)).as_matrix().reshape(n, nb, 3, 3)
    return p + dp * w[None, :, None], r @ dr_w


p_idle, r_idle = load_anim(42)
w_idle = fk(p_idle[:1], r_idle[:1])[0]

# 1. Check anim 8, 9, 10, 11 for idle breathing
print("=== IDLE BREATHING ANIMS (8, 9, 10, 11) ===")
ri, le = idsrc["tag_pistol_offset"], idsrc["tag_pistol_offset_l"]
for idx in (8, 9, 10, 11):
    pa, ra = load_anim(idx)
    if src["animdescs"][idx]["additive"]:
        p2, r2 = apply_delta(p_idle[:1], r_idle[:1], idx, load_weights("blend_idle"))
        w = fk(p2, r2)
    else:
        w = fk(pa, ra)
    dr = np.linalg.norm((w[:, ri, :3, 3] - w[0, ri, :3, 3]) * S, axis=-1)
    dl = np.linalg.norm((w[:, le, :3, 3] - w[0, le, :3, 3]) * S, axis=-1)
    print(f"  anim {idx:2d} ({src['animdescs'][idx]['name']:22s}, add={src['animdescs'][idx]['additive']}): R max={dr.max():.2f}cm, L max={dl.max():.2f}cm, endDiff=({dr[-1]:.2f},{dl[-1]:.2f})")

# 2. Check VVD gun vertices transformed into gun_frame (+X right, +Y fwd, +Z up)
# Note: VVD verts are in bind pose (rest_pos/rest_quat from MDL header).
# Let's compute bind-pose FK of c_akimbo_m1911.mdl!
import struct
from ingest import gma_index, read_member, GMA_MAIN, MDL_PATH
_, entries, base = gma_index(GMA_MAIN)
b = read_member(GMA_MAIN, entries, base, MDL_PATH)
boneidx = struct.unpack_from("<i", b, 160)[0]
rp = np.array([struct.unpack_from("<3f", b, boneidx + j * 216 + 32) for j in range(nb)], dtype="d")
rq = np.array([struct.unpack_from("<4f", b, boneidx + j * 216 + 44) for j in range(nb)], dtype="d")
rr = Rotation.from_quat(rq).as_matrix()
w_bind = fk(rp[None], rr[None])[0]

vvd = np.load(WORK / "source_vvd.npz")
vp, vb = vvd["pos"].astype("d"), vvd["bone0"]

def to_proj_mat(m):
    out = np.eye(4)
    out[:3, :3] = C @ m[:3, :3]
    out[:3, 3] = C @ m[:3, 3] * S
    return out

C4 = np.eye(4); C4[:3, :3] = C.T
print("\n=== SOURCE MW19 1911 (VVD) IN GUN-LOCAL SPACE (cm, +X right, +Y fwd, +Z up) ===")
for side, pbone, parts in [
    ("RIGHT", "tag_pistol_offset", ["tag_pistol_offset", "j_slide", "j_mag1", "j_trigger", "j_hammer"]),
    ("LEFT ", "tag_pistol_offset_l", ["tag_pistol_offset_l", "j_slide_l", "j_mag1_l", "j_trigger_l", "j_hammer_l"]),
]:
    g_bind = to_proj_mat(w_bind[idsrc[pbone]]) @ C4
    inv_g = np.linalg.inv(g_bind)
    all_pts = []
    print(f"  [{side}]")
    for pn in parts:
        sel = vp[vb == idsrc[pn]]
        if not len(sel):
            continue
        p_proj = (sel @ C.T) * S
        p_loc = (np.hstack([p_proj, np.ones((len(p_proj), 1))]) @ inv_g.T)[:, :3]
        all_pts.append(p_loc)
        print(f"    {pn:22s} n={len(sel):5d} min={p_loc.min(0).round(2)} max={p_loc.max(0).round(2)} size={(p_loc.max(0)-p_loc.min(0)).round(2)}")
    all_pts = np.vstack(all_pts)
    print(f"    {'FULL':22s} n={len(all_pts):5d} min={all_pts.min(0).round(2)} max={all_pts.max(0).round(2)} size={(all_pts.max(0)-all_pts.min(0)).round(2)}")
    # Also find grip region (z between -8 and -2 cm) center in X, Y!
    grip_pts = all_pts[(all_pts[:, 2] > -8.0) & (all_pts[:, 2] < -2.0) & (all_pts[:, 1] < 2.0)]
    if len(grip_pts):
        print(f"    GRIP slice (-8<z<-2): min={grip_pts.min(0).round(2)} max={grip_pts.max(0).round(2)} center={((grip_pts.min(0)+grip_pts.max(0))/2).round(2)}")

# Compare with Nightjar 1911 grip slice!
nj_rig = np.load(PROJECT / "Work/Nightjar_Game_20261217/rig.npz")
nj_names = nj_rig["names"].tolist()
nj_rest = nj_rig["rest"]
nj_mesh = np.load(PROJECT / "Work/Nightjar_Game_20261217/Mesh.npz")
nj_co = nj_mesh["co"].astype("d")
nj_owner = nj_mesh["weight"].argmax(1)
inv_wp = np.linalg.inv(nj_rest[nj_names.index("WPN_root")] @ D)
gun_ids = [i for i, n in enumerate(nj_names) if n.startswith(("WPN_", "N9_"))]
nj_pts = (np.hstack([nj_co[np.isin(nj_owner, gun_ids)], np.ones((np.isin(nj_owner, gun_ids).sum(), 1))]) @ inv_wp.T)[:, :3]
nj_grip = nj_pts[(nj_pts[:, 2] > -8.0) & (nj_pts[:, 2] < -2.0) & (nj_pts[:, 1] < 0.0)]
print("\n=== TARGET NIGHTJAR 1911 IN GUN-LOCAL SPACE (cm, +X right, +Y fwd, +Z up) ===")
print(f"  FULL: min={nj_pts.min(0).round(2)} max={nj_pts.max(0).round(2)} size={(nj_pts.max(0)-nj_pts.min(0)).round(2)}")
print(f"  GRIP slice (-8<z<-2): min={nj_grip.min(0).round(2)} max={nj_grip.max(0).round(2)} center={((nj_grip.min(0)+nj_grip.max(0))/2).round(2)}")

# Compare Nightjar single-idle hand_r & finger positions relative to WPN_root*D!
import sys
sys.path.insert(0, str(PROJECT / "Tools/DualPistolFit_20261217"))
from rig import weapon
nj = weapon("N")
# nj.grip is inv(idle[WPN_root]) @ idle (note: WPN_root in Nightjar_Game_20261217 has D applied in DualPistolFit!)
# Let's check exact grip frame of nj.grip!
print("\n=== NIGHTJAR APPROVED V9 GRIP (WPN_root*D local, cm) ===")
for side in ("r", "l"):
    # Note: in DualPistolFit/solve.py: p[:, ids] = grip[:, None] @ D @ w.contact(side, ids, w.grip)
    # So relative to gun frame `g` (+X right, +Y fwd, +Z up), bone transform is `D @ w.contact(side, [i], w.grip)[0]`!
    print(f"  Side {side}:")
    for bn in ("hand", "index_01", "index_02", "index_03", "middle_01", "middle_03", "thumb_01", "thumb_02", "thumb_03", "pinky_01", "pinky_03"):
        idx = nj.id(bn + "_" + side)
        m = D @ nj.contact(side, [idx], nj.grip)[0]
        print(f"    {bn+'_'+side:14s}: pos=({m[0,3]:6.2f},{m[1,3]:6.2f},{m[2,3]:6.2f})")

print("\n=== SOURCE MW19 AKIMBO IDLE HANDS (in gun_frame, cm) ===")
for side, pbone, suf in [("r", "tag_pistol_offset", "ri"), ("l", "tag_pistol_offset_l", "le")]:
    gf = to_proj_mat(w_idle[idsrc[pbone]]) @ C4
    igf = np.linalg.inv(gf)
    print(f"  Side {side}:")
    for label, sbn in [
        ("hand", f"j_wrist_{suf}"),
        ("index_01", f"j_index_{suf}_1"),
        ("index_02", f"j_index_{suf}_2"),
        ("index_03", f"j_index_{suf}_3"),
        ("middle_01", f"j_mid_{suf}_1"),
        ("middle_03", f"j_mid_{suf}_3"),
        ("thumb_01", f"j_thumb_{suf}_1"),
        ("thumb_02", f"j_thumb_{suf}_2"),
        ("thumb_03", f"j_thumb_{suf}_3"),
        ("pinky_01", f"j_pinky_{suf}_1"),
        ("pinky_03", f"j_pinky_{suf}_3"),
    ]:
        m = igf @ to_proj_mat(w_idle[idsrc[sbn]])
        print(f"    {label+'_'+side:14s}: pos=({m[0,3]:6.2f},{m[1,3]:6.2f},{m[2,3]:6.2f})")
