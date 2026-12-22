"""Audit geometry, bone symmetry, delta layers, slide lock, and reload mechanics of c_akimbo_m1911.mdl."""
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
        p = np.repeat(p, n, 0)
        r = np.repeat(r, n, 0)
    if len(dp) == 1 and n > 1:
        dp = np.repeat(dp, n, 0)
        dr = np.repeat(dr, n, 0)
    if w is None:
        w = np.ones(nb)
    rv = Rotation.from_matrix(dr.reshape(-1, 3, 3)).as_rotvec().reshape(n, nb, 3)
    dr_w = Rotation.from_rotvec((rv * w[None, :, None]).reshape(-1, 3)).as_matrix().reshape(n, nb, 3, 3)
    return p + dp * w[None, :, None], r @ dr_w


# 1. Inspect idle pose (anim 42)
p_idle, r_idle = load_anim(42)
w_idle = fk(p_idle[:1], r_idle[:1])[0]

print("=== 1. IDLE WORLD POSITIONS (Source inches) ===")
check_bones = [
    "tag_view", "tag_camera",
    "j_shoulder_ri", "j_elbow_ri", "j_wrist_ri",
    "j_shoulder_le", "j_elbow_le", "j_wrist_le",
    "tag_pistol_offset", "j_slide", "j_hammer", "j_trigger", "j_mag1", "j_mag2", "tag_flash", "tag_brass",
    "tag_pistol_offset_l", "j_slide_l", "j_hammer_l", "j_trigger_l", "j_mag1_l", "j_mag2_l", "tag_flash_l", "tag_brass_l",
]
for bn in check_bones:
    m = w_idle[idsrc[bn]]
    pos = m[:3, 3]
    xax, yax, zax = m[:3, 0], m[:3, 1], m[:3, 2]
    print(f"  {bn:22s} pos=({pos[0]:7.2f},{pos[1]:7.2f},{pos[2]:7.2f}) X=({xax[0]:5.2f},{xax[1]:5.2f},{xax[2]:5.2f}) Z=({zax[0]:5.2f},{zax[1]:5.2f},{zax[2]:5.2f}) det={np.linalg.det(m[:3,:3]):+.2f}")

# Check wrist relative to pistol_offset for both hands
C = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
S = 2.685
print("\n=== 2. WRIST & ARM SEGMENT LENGTHS (Source inches * 2.685 -> cm) ===")
for side in ("ri", "le"):
    sh = w_idle[idsrc["j_shoulder_" + side], :3, 3]
    el = w_idle[idsrc["j_elbow_" + side], :3, 3]
    wr = w_idle[idsrc["j_wrist_" + side], :3, 3]
    m1 = w_idle[idsrc["j_mid_" + side + "_1"], :3, 3]
    m2 = w_idle[idsrc["j_mid_" + side + "_2"], :3, 3]
    m3 = w_idle[idsrc["j_mid_" + side + "_3"], :3, 3]
    print(f"  Source {side}: upper={np.linalg.norm(el-sh)*S:.2f}cm, lower={np.linalg.norm(wr-el)*S:.2f}cm, palm={np.linalg.norm(m1-wr)*S:.2f}cm, mid12={np.linalg.norm(m2-m1)*S:.2f}cm, mid23={np.linalg.norm(m3-m2)*S:.2f}cm")

# Compare with Nightjar 1911 + V9 target rig
nj_rig = np.load(PROJECT / "Work/Nightjar_Game_20261217/rig.npz")
nj_names = nj_rig["names"].tolist()
nj_rest = nj_rig["rest"]
for side in ("r", "l"):
    sh = nj_rest[nj_names.index("upperarm_" + side), :3, 3]
    el = nj_rest[nj_names.index("lowerarm_" + side), :3, 3]
    wr = nj_rest[nj_names.index("hand_" + side), :3, 3]
    m1 = nj_rest[nj_names.index("middle_01_" + side), :3, 3]
    m2 = nj_rest[nj_names.index("middle_02_" + side), :3, 3]
    m3 = nj_rest[nj_names.index("middle_03_" + side), :3, 3]
    print(f"  Target {side}: upper={np.linalg.norm(el-sh):.2f}cm, lower={np.linalg.norm(wr-el):.2f}cm, palm={np.linalg.norm(m1-wr):.2f}cm, mid12={np.linalg.norm(m2-m1):.2f}cm, mid23={np.linalg.norm(m3-m2):.2f}cm")

# Check pistol-local coordinates of wrist and gun sub-parts in source (in cm, project coords +Y fwd, +X right, +Z up)
def to_proj(m):
    out = np.eye(4)
    out[:3, :3] = C @ m[:3, :3]
    out[:3, 3] = C @ m[:3, 3] * S
    return out

for label, pbone, wbone, sbone, hbone, tbone, mbone, fbone, bbone in [
    ("RIGHT", "tag_pistol_offset", "j_wrist_ri", "j_slide", "j_hammer", "j_trigger", "j_mag1", "tag_flash", "tag_brass"),
    ("LEFT ", "tag_pistol_offset_l", "j_wrist_le", "j_slide_l", "j_hammer_l", "j_trigger_l", "j_mag1_l", "tag_flash_l", "tag_brass_l"),
]:
    # In NightjarN9/motion.py: root = b[:, jid['tag_pistol_offset']] @ mat(C.T)
    # Wait: let's check what C @ m[:3,:3] @ C.T aligns to!
    pm = to_proj(w_idle[idsrc[pbone]])
    # Transform into gun frame where +Y = source +X (forward), +X = source -Y (right), +Z = source +Z (up)
    gun_frame = pm @ np.block([[C.T, np.zeros((3, 1))], [np.zeros((1, 3)), np.ones((1, 1))]])
    inv_g = np.linalg.inv(gun_frame)
    print(f"\n=== 3. {label} GUN-LOCAL POSITIONS (cm, +X right, +Y fwd, +Z up) ===")
    for k in (wbone, sbone, hbone, tbone, mbone, fbone, bbone):
        lp = (inv_g @ to_proj(w_idle[idsrc[k]]))[:3, 3]
        print(f"  {k:18s}: ({lp[0]:7.2f}, {lp[1]:7.2f}, {lp[2]:7.2f})")

# Check Nightjar 1911 target gun-local positions (in WPN_root frame where +Y fwd, +X right, +Z up)
nj_idle_d = np.load(PROJECT / "Work/Nightjar_Game_20261217/Single/idle.npz")
# Actually check Mesh.npz bounding box in WPN_root frame!
nj_mesh = np.load(PROJECT / "Work/Nightjar_Game_20261217/Mesh.npz")
wp_idx = nj_names.index("WPN_root")
# Note in Nightjar_Game_20261217/rig.npz, WPN_root rest pose:
print("\n=== 4. TARGET NIGHTJAR 1911 REST BONES (WPN_root local, cm) ===")
# Check WPN_root orientation in rig.npz
wp_rest = nj_rest[wp_idx]
print("  WPN_root rest:\n", np.round(wp_rest, 3))
D_mat = np.diag([-1.0, -1.0, 1.0, 1.0])
inv_wp = np.linalg.inv(wp_rest @ D_mat)
for bn in nj_names:
    if bn.startswith(("WPN_", "N9_")):
        lp = (inv_wp @ nj_rest[nj_names.index(bn)])[:3, 3]
        print(f"  {bn:22s}: ({lp[0]:7.2f}, {lp[1]:7.2f}, {lp[2]:7.2f})")

# Check VVD bounding box of source MW19 1911 right vs left gun!
vvd = np.load(WORK / "source_vvd.npz")
vp, vb = vvd["pos"], vvd["bone0"]
print("\n=== 5. SOURCE VVD VERTEX BOUNDS (scaled by S=2.685 to cm) ===")
for bn in ("tag_pistol_offset", "j_slide", "j_mag1", "tag_pistol_offset_l", "j_slide_l", "j_mag1_l"):
    idx = idsrc[bn]
    sel = vp[vb == idx]
    if len(sel) == 0:
        print(f"  {bn:22s}: 0 verts")
        continue
    # Transform VVD verts (in MDL bind/rest space) to gun_frame (+X right, +Y fwd, +Z up)
    pbone = "tag_pistol_offset_l" if bn.endswith("_l") else "tag_pistol_offset"
    # Note: VVD verts are in model rest pose! Compute rest FK
    r_rest = Rotation.from_quat(np.array([0, 0, 0, 1])).as_matrix()
    # Actually VVD verts are directly in source model root space (inches); transform by C*S then inv_g_rest!
    # Wait: compute rest pose from idle or check source rest directly
    sel_proj = (sel @ C.T) * S
    print(f"  {bn:22s}: n={len(sel):5d} world_cm min={sel_proj.min(0).round(2)} max={sel_proj.max(0).round(2)} size={(sel_proj.max(0)-sel_proj.min(0)).round(2)}")

# Compare Nightjar 1911 mesh bounding box in WPN_root*D space
nj_co = nj_mesh["co"]
nj_owner = nj_mesh["weight"].argmax(1)
nj_slot = nj_mesh["material"]
print("\n=== 6. NIGHTJAR 1911 MESH BOUNDS (in WPN_root*D space, cm) ===")
gun_mask = np.isin(nj_owner, [i for i, n in enumerate(nj_names) if n.startswith(("WPN_", "N9_"))])
gun_pts = (np.hstack([nj_co[gun_mask], np.ones((gun_mask.sum(), 1))]) @ inv_wp.T)[:, :3]
print(f"  FULL GUN: min={gun_pts.min(0).round(2)} max={gun_pts.max(0).round(2)} size={(gun_pts.max(0)-gun_pts.min(0)).round(2)}")
for bn in ("WPN_root", "WPN_Slide", "WPN_SOCKET_Magazine"):
    bi = nj_names.index(bn)
    pts = nj_co[nj_owner == bi]
    if len(pts):
        lpts = (np.hstack([pts, np.ones((len(pts), 1))]) @ inv_wp.T)[:, :3]
        print(f"  {bn:22s}: n={len(pts):5d} min={lpts.min(0).round(2)} max={lpts.max(0).round(2)} size={(lpts.max(0)-lpts.min(0)).round(2)}")

# 7. Audit empty delta records (26, 27, 28)
print("\n=== 7. EMPTY DELTA RECORDS (26, 27, 28) ===")
w_emp = load_weights("empty")
for idx in (26, 27, 28):
    dp, dr = load_anim(idx)
    ang = np.degrees(Rotation.from_matrix(dr[0]).magnitude())
    pos_n = np.linalg.norm(dp[0], axis=-1)
    moved = [(names[j], round(pos_n[j] * S, 2), round(ang[j], 1), round(w_emp[j], 2)) for j in range(nb) if pos_n[j] > 0.01 or ang[j] > 0.5]
    print(f"  anim {idx} ({src['animdescs'][idx]['name']}): moved={moved[:12]}")

# 8. Audit reload (45 empty 100f) and reload_short (46 tact 84f) and fire_left/right (43/44)
print("\n=== 8. KEY SEQUENCE KINEMATICS ===")
for label, idx in [("fire_left", 43), ("fire_right", 44), ("reload_empty(45)", 45), ("reload_tact(46)", 46), ("reload_fast(47)", 47), ("reload_fast_empty(48)", 48), ("draw_first(49)", 49), ("lookat01(52)", 52), ("melee(53)", 53)]:
    pa, ra = load_anim(idx)
    wa = fk(pa, ra)
    print(f"\n  [{label}] frames={len(pa)} fps={src['animdescs'][idx]['fps']}")
    for side, pbone, sbone, m1bone, m2bone, wbone in [
        ("R", "tag_pistol_offset", "j_slide", "j_mag1", "j_mag2", "j_wrist_ri"),
        ("L", "tag_pistol_offset_l", "j_slide_l", "j_mag1_l", "j_mag2_l", "j_wrist_le"),
    ]:
        pb = wa[:, idsrc[pbone]]
        inv_pb = np.linalg.inv(pb)
        sl = (inv_pb @ wa[:, idsrc[sbone]])[:, :3, 3] * S
        m1 = (inv_pb @ wa[:, idsrc[m1bone]])[:, :3, 3] * S
        m2 = (inv_pb @ wa[:, idsrc[m2bone]])[:, :3, 3] * S
        wr = (inv_pb @ wa[:, idsrc[wbone]])[:, :3, 3] * S
        sl_d = np.linalg.norm(sl - sl[0], axis=-1)
        m1_d = np.linalg.norm(m1 - m1[0], axis=-1)
        m2_d = np.linalg.norm(m2 - m2[0], axis=-1)
        wr_d = np.linalg.norm(wr - wr[0], axis=-1)
        # Also gun travel in world space
        gw_d = np.linalg.norm((pb[:, :3, 3] - pb[0, :3, 3]) * S, axis=-1)
        print(f"    {side}: gun_move_max={gw_d.max():.1f}cm(f{gw_d.argmax()}) | slide_max={sl_d.max():.2f}cm(f{sl_d.argmax()},end={sl_d[-1]:.2f}) | mag1_max={m1_d.max():.1f}cm(f{m1_d.argmax()}) | mag2_max={m2_d.max():.1f}cm(f{m2_d.argmax()}) | wrist_rel_max={wr_d.max():.1f}cm")

# 9. Audit Sprint & Super Sprint composition continuity
print("\n=== 9. SPRINT & SUPER_SPRINT COMPOSITION CHECK ===")
for mode, in_i, off_i, loop_i, out_i, seq_in, seq_off, seq_loop, seq_out in [
    ("SPRINT", 13, 24, 19, 16, "a_walk_to_sprint", "sprint_offset", "sprint_loop", "a_sprint_to_walk"),
    ("SUPER ", 30, 41, 36, 33, "a_walk_to_super_sprint", "super_sprint_offset", "super_sprint_loop", "a_super_sprint_to_walk"),
]:
    p_in, r_in = apply_delta(p_idle[:1], r_idle[:1], in_i, load_weights(seq_in))
    p_off, r_off = apply_delta(p_idle[:1], r_idle[:1], off_i, load_weights(seq_off), slice(0, 1))
    p_lp, r_lp = apply_delta(p_off, r_off, loop_i, load_weights(seq_loop))
    p_out, r_out = apply_delta(p_idle[:1], r_idle[:1], out_i, load_weights(seq_out))
    # Also try anchoring loop on p_in[-1:]!
    p_lp2, r_lp2 = apply_delta(p_in[-1:], r_in[-1:], loop_i, load_weights(seq_loop))
    w_in, w_off, w_lp, w_lp2, w_out = fk(p_in, r_in), fk(p_off, r_off), fk(p_lp, r_lp), fk(p_lp2, r_lp2), fk(p_out, r_out)
    ri, le = idsrc["tag_pistol_offset"], idsrc["tag_pistol_offset_l"]
    d_in_off = np.linalg.norm((w_in[-1, [ri, le], :3, 3] - w_off[0, [ri, le], :3, 3]) * S, axis=-1)
    d_in_lp0 = np.linalg.norm((w_in[-1, [ri, le], :3, 3] - w_lp[0, [ri, le], :3, 3]) * S, axis=-1)
    d_in_lp20 = np.linalg.norm((w_in[-1, [ri, le], :3, 3] - w_lp2[0, [ri, le], :3, 3]) * S, axis=-1)
    d_lp_out0 = np.linalg.norm((w_lp[-1, [ri, le], :3, 3] - w_out[0, [ri, le], :3, 3]) * S, axis=-1)
    d_out_idle = np.linalg.norm((w_out[-1, [ri, le], :3, 3] - w_idle[[ri, le], :3, 3]) * S, axis=-1)
    d_in0_idle = np.linalg.norm((w_in[0, [ri, le], :3, 3] - w_idle[[ri, le], :3, 3]) * S, axis=-1)
    d_lp_cyc = np.linalg.norm((w_lp[-1, [ri, le], :3, 3] - w_lp[0, [ri, le], :3, 3]) * S, axis=-1)
    print(f"  {mode}: in0->idle={d_in0_idle.round(2)} | inEnd->off={d_in_off.round(2)} | inEnd->lp0(off)={d_in_lp0.round(2)} | inEnd->lp0(inEnd)={d_in_lp20.round(2)} | lpEnd->out0={d_lp_out0.round(2)} | outEnd->idle={d_out_idle.round(2)} | lpCycle={d_lp_cyc.round(2)}")
    print(f"  {mode} gun pos at inEnd (cm): R={(C@w_in[-1,ri,:3,3]*S).round(1)} L={(C@w_in[-1,le,:3,3]*S).round(1)} | at off: R={(C@w_off[0,ri,:3,3]*S).round(1)} L={(C@w_off[0,le,:3,3]*S).round(1)}")
