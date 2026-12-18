"""Quantitative 3D surface contact & penetration probe for M4A1 + V9 retargeted hands.
Checks hand-to-gun, hand-to-magazine, charging handle pinch, bolt catch slap, and ADS sightline."""
from pathlib import Path
import sys, json
import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import motion

body_data = np.load(motion.WORK / 'body.npz')
mesh_list = json.loads((motion.WORK / 'mesh.json').read_text(encoding='utf8'))
cal = motion.load_cal()
mscale = float(cal['model_scale'])

# Collect gun part triangle vertices & normals per part name
PART_PTS = {}
PART_NRM = {}
for j, (pname, bname, atlas) in enumerate(mesh_list):
    buf = body_data[str(j)].copy()
    pts = buf[:, 0:3] * mscale
    nrm = motion.unit(buf[:, 3:6])
    # Subsample triangle centers + vertices for fast dense surface query
    tri_p = pts.reshape(-1, 3, 3)
    ctrs = tri_p.mean(axis=1)
    tri_n = motion.unit(np.cross(tri_p[:, 1] - tri_p[:, 0], tri_p[:, 2] - tri_p[:, 0]))
    PART_PTS[pname] = np.vstack([pts[::2], ctrs])
    PART_NRM[pname] = np.vstack([nrm[::2], tri_n])

# Hand left/right vertex masks
left_v = motion.wts[:, [i for i, n in enumerate(motion.bones) if n.endswith('_l')]].sum(1) > 0.5
right_v = ~left_v
finger_masks = {}
for side in ('l', 'r'):
    for digit in ('thumb', 'index', 'middle', 'ring', 'pinky'):
        cols = [i for i, n in enumerate(motion.bones) if n.startswith(digit + '_') and n.endswith('_' + side)]
        finger_masks[f'{digit}_{side}'] = motion.wts[:, cols].sum(1) > 0.5

def check_frame(clip_key, frame):
    c = motion.make_clip(clip_key)
    t = np.array([frame / c.playback])
    dst, acts, _, gw = motion.get_clip(c, t)
    v_hand = motion.deform(dst)[0]  # (V, 3)
    m = acts[0]

    # Build transformed gun surface (excluding magazines) and magazine A/B surfaces
    gun_p, gun_n = [], []
    mag_a_p, mag_a_n = [], []
    mag_b_p, mag_b_n = [], []
    for pname, bname, _ in mesh_list:
        idx = motion.PART_NAMES.index(bname)
        M = m[idx]
        p_w = (PART_PTS[pname] @ M[:3, :3].T) + M[:3, 3]
        n_w = PART_NRM[pname] @ M[:3, :3].T
        if bname == 'WPN_SOCKET_Magazine':
            mag_a_p.append(p_w); mag_a_n.append(n_w)
        elif bname == 'M4_MagazineB':
            mag_b_p.append(p_w); mag_b_n.append(n_w)
        else:
            gun_p.append(p_w); gun_n.append(n_w)

    def penetration_stats(hand_pts, surf_pts, surf_nrm):
        tree = cKDTree(surf_pts)
        d, ix = tree.query(hand_pts, k=1)
        near = d < 3.5
        if not near.any():
            return dict(min_dist=round(float(d.min()), 2), pen_verts=0, max_pen=0.0)
        vec = hand_pts[near] - surf_pts[ix[near]]
        sd = np.sum(vec * surf_nrm[ix[near]], axis=-1)
        pen = sd < -0.15  # > 1.5mm behind surface normal
        return dict(
            min_dist=round(float(d.min()), 2),
            pen_verts=int(pen.sum()),
            max_pen=round(float(-sd[pen].min()), 2) if pen.any() else 0.0,
        )

    gp, gn = np.vstack(gun_p), np.vstack(gun_n)
    st_l = penetration_stats(v_hand[left_v], gp, gn)
    st_r = penetration_stats(v_hand[right_v], gp, gn)
    res = dict(clip=clip_key, frame=frame, time=round(frame / c.playback, 2),
               left_gun=st_l, right_gun=st_r)
    if norm_dist := float(motion.norm(m[5, :3, 3] - m[0, :3, 3])) < 100.0:
        res['left_magA'] = penetration_stats(v_hand[left_v], np.vstack(mag_a_p), np.vstack(mag_a_n))
    if float(motion.norm(m[6, :3, 3] - m[0, :3, 3])) < 100.0:
        res['left_magB'] = penetration_stats(v_hand[left_v], np.vstack(mag_b_p), np.vstack(mag_b_n))

    # Specific key landmark distances
    ch_w = (m[2] @ np.array([0.0, -1.0 * mscale, 9.5 * mscale, 1.0]))[:3]
    bc_w = (m[3] @ np.array([-1.52 * mscale, 9.34 * mscale, 5.0 * mscale, 1.0]))[:3]
    tr_w = (m[4] @ np.array([0.0, 4.96 * mscale, 1.2 * mscale, 1.0]))[:3]
    res['d_idxR_trigger'] = round(float(np.linalg.norm(v_hand[finger_masks['index_r']] - tr_w, axis=-1).min()), 2)
    res['d_handL_boltcatch'] = round(float(np.linalg.norm(v_hand[left_v] - bc_w, axis=-1).min()), 2)
    res['d_handR_ch'] = round(float(np.linalg.norm(v_hand[right_v] - ch_w, axis=-1).min()), 2)
    res['d_handL_ch'] = round(float(np.linalg.norm(v_hand[left_v] - ch_w, axis=-1).min()), 2)
    return res

if __name__ == '__main__':
    checks = [
        ('idle', 0), ('aim_idle', 0), ('fire', 2),
        ('draw_first', 14), ('draw_first', 19), ('draw_first', 26),
        ('reload', 20), ('reload', 28), ('reload', 36), ('reload', 42),
        ('reload_empty', 34), ('reload_empty', 44), ('reload_empty', 56), ('reload_empty', 58),
        ('inspect', 35), ('inspect', 78), ('inspect', 118),
        ('semi_on', 9), ('sprint_loop', 16), ('super_sprint_loop', 16),
    ]
    for ck, fr in checks:
        r = check_frame(ck, fr)
        print(f"{ck:18s} f{fr:3d} | L_gun={r['left_gun']} R_gun={r['right_gun']} "
              f"| idxR_tr={r['d_idxR_trigger']} L_bc={r['d_handL_boltcatch']} L_ch={r['d_handL_ch']} R_ch={r['d_handR_ch']}"
              + (f" L_mA={r['left_magA']}" if 'left_magA' in r else '')
              + (f" L_mB={r['left_magB']}" if 'left_magB' in r else ''))
