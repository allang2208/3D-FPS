"""Skin and joint audit for a ChainSlash clip (installed sample or R2 json). Offline geometry only."""
import json
import sys
from pathlib import Path
import numpy as np
from r2_rig import CS, HERE, Grip, Skin, globalize, to_camera, unit, project
from r2_review import load_clip

FOREARM = ('lowerarm', 'lowerarm_twist_01', 'lowerarm_twist_02')
UPPER = ('upperarm', 'upperarm_twist_01', 'upperarm_twist_02')


def side_masks(sk):
    idx = {n: i for i, n in enumerate(sk.names)}
    m = {}
    for side in 'lr':
        fore = sum(sk.w[:, idx[b+'_'+side]] for b in FOREARM)
        up = sum(sk.w[:, idx[b+'_'+side]] for b in UPPER)
        m[side] = dict(fore=fore > .5, upper=up > .5, arm=(fore+up) > .5)
    return m


def joints(pose, side):
    n = lambda b: pose[b+'_'+side][1]
    return n('upperarm'), n('lowerarm'), n('hand')


def seg_point_dist(p, a, b):
    ab = b-a; t = np.clip(((p-a)@ab)/max(ab@ab, 1e-9), 0, 1)
    return np.linalg.norm(p-(a+np.outer(t, ab)), axis=1)


def audit(poses, grip, verts_of=None):
    g = Grip(grip); sk = Skin(grip); masks = side_masks(sk)
    rest = sk.deform(g, g.idle)
    edges = np.load(CS/f'Review/{grip}-rig.npz')['edges']
    arm_edge = masks['l']['arm'][edges[:, 0]] | masks['r']['arm'][edges[:, 0]]
    e_rest = np.linalg.norm(rest[edges[:, 0]]-rest[edges[:, 1]], axis=1)
    # forearm / upper radius measured on the idle skin
    rad = {}
    for side in 'lr':
        s, e, h = joints(g.idle, side)
        rad[side] = dict(fore=np.percentile(seg_point_dist(rest[masks[side]['fore']], e, h), 60),
                         upper=np.percentile(seg_point_dist(rest[masks[side]['upper']], s, e), 60))
    rows = []
    for i, pose in enumerate(poses):
        v = verts_of(i) if verts_of else sk.deform(g, pose)
        rec = dict(frame=i)
        # interpenetration: vertices of one arm inside the other arm's forearm/upper capsule
        pen = 0
        for side, other in (('l', 'r'), ('r', 'l')):
            s, e, h = joints(pose, other)
            h_cut = e+.80*(h-e)     # exclude the palms that meet on the grip
            pts = v[masks[side]['arm']]
            inside = (seg_point_dist(pts, e, h_cut) < rad[other]['fore']*.85) | (seg_point_dist(pts, s, e) < rad[other]['upper']*.85)
            pen += int(inside.sum())
        rec['penetrating_vertices'] = pen
        el = np.linalg.norm(v[edges[:, 0]]-v[edges[:, 1]], axis=1)
        rec['collapsed_arm_edges_pct'] = float(100*np.mean((el/np.maximum(e_rest, 1e-6) < .6)[arm_edge]))
        arm = masks['l']['arm'] | masks['r']['arm']
        pv = v[arm]; px = project(pv)
        infr = (px[:, 0] > 0) & (px[:, 0] < 480) & (px[:, 1] > 0) & (px[:, 1] < 270) & (pv[:, 1] > 1)
        rec['nearest_visible_arm_cm'] = float(pv[infr, 1].min()) if infr.any() else None
        for side in 'lr':
            s, e, h = joints(pose, side)
            rec[f'flex_{side}'] = float(np.degrees(np.arccos(np.clip(unit(e-s)@unit(h-e), -1, 1))))
            rec[f'shoulder_shift_{side}'] = float(np.linalg.norm(s-g.arm[side]['s0']))
        rows.append(rec)
    def rng(k):
        vals = [r[k] for r in rows if r[k] is not None]
        return [round(min(vals), 3), round(max(vals), 3)]
    summary = {k: rng(k) for k in rows[0] if k != 'frame'}
    summary['frames_with_penetration'] = int(sum(r['penetrating_vertices'] > 20 for r in rows))
    return summary, rows


def installed_poses(grip):
    g = Grip(grip)
    rig = np.load(CS/f'RootClearance/Before/{grip}-rig.npz'); names = [str(x) for x in rig['names']]
    v = np.load(CS/f'RootClearance/Before/{grip}-verts.npy', mmap_mode='r')
    poses = []
    for f in range(rig['mats'].shape[0]):
        pose = {}
        for j, n in enumerate(names):
            rel = rig['mats'][f, j]@np.linalg.inv(rig['mats'][0, j])
            r0, p0 = g.idle[n]
            pose[n] = (rel[:3, :3]@r0, rel[:3, :3]@p0+rel[:3, 3]*100)
        poses.append(pose)
    return poses, (lambda i: np.asarray(v[i])*100.)


if __name__ == '__main__':
    out = {}
    for grip in ('Standard', 'LongGrip'):
        p, vf = installed_poses(grip)
        out[f'installed_{grip}'] = audit(p, grip, vf)[0]
        if (HERE/f'{grip}.json').exists():
            poses, data = load_clip(HERE/f'{grip}.json', grip)
            out[f'R2_{grip}'] = audit(poses, grip)[0]
    print(json.dumps(out, indent=1))
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(json.dumps(out, indent=2))
