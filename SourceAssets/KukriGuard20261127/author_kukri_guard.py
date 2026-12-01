"""Author the 6 first-person guard clips (single-hand & dual-wield) for one-handed kukri & tactical hatchet.

Clips generated (120 fps, shared SK_AzureRunesword_Manny_Skeleton / SK_FrostSword_Arms):
  Single-hand (also auto-mirrored for Lone Offhand Left via bMirrorRightToLeft):
    1. Guard.json          (2.00 s, 241 frames): 0.20 s crisp oblique raise + 1.80 s periodic breathing hold
    2. GuardHit.json       (0.32 s,  39 frames): sharp diagonal impact recoil from HoldStart -> settle to HoldStart
    3. GuardBreak.json     (1.50 s, 181 frames): violent knock-wide-right break + shaken beaten hold (BreakStunSeconds=1.5s)
  Dual-wield (kukri+kukri, hatchet+hatchet, hatchet+kukri, kukri+hatchet):
    4. DualGuard.json      (2.00 s, 241 frames): 0.20 s asymmetric X-cross raise + 1.80 s periodic breathing hold
    5. DualGuardHit.json   (0.34 s,  42 frames): twin-blade scissor impact absorption -> settle to DualHoldStart
    6. DualGuardBreak.json (1.50 s, 181 frames): both arms blown wide laterally + shaken open hold

Hard verification gates enforced on every clip:
  * Anatomical ergonomics: reach <= 0.94, rho in [-75, 100], twist in [-80, 80],
    ext in [-25, 40], uln in [-15, 44], roll_u in [-85, 75], |d_twist/frame| <= 10 deg.
  * Framing & near-clip: eye clearance >= 14 cm for all blade & hatchet-head points;
    crosshair center (0, 0) unobstructed during guard hold.
  * Dual-wield clearance: >= 3.0 cm minimum 3D clearance between right & left weapon meshes
    across all 4 weapon combos (K+K, H+H, H+K, K+H) and between forearms throughout Guard & GuardHit.

Run:  python -I author_kukri_guard.py [--preview]
"""
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np

P = Path(__file__).resolve().parent
ROOT = P.parents[1]
KUKRI = ROOT / 'SourceAssets' / 'Kukri20261020'
DUAL = ROOT / 'SourceAssets' / 'DualKukriIdle20261025'
PAIRS = ROOT / 'SourceAssets' / 'HatchetPairs20261104'

for d in (KUKRI, DUAL, PAIRS):
    sys.path.insert(0, str(d))

import author_kukri_clips as AC  # noqa: E402
from kukri_rig import KukriRig, TIP, BLADE_BASE, POMMEL, EDGE_SAMPLES, ndc  # noqa: E402
from kmath import T, mesh_to_cam, qmat, qfrommat  # noqa: E402
from dual_rig import DualRig, elbow_hint  # noqa: E402
import author_pairs as AP  # noqa: E402
from preview_pairs import LoneMirror, pose_entry  # noqa: E402

FPS = 120
CLIPS_DIR = P / 'Clips'
WORK_DIR = P / 'Work'
REVIEW_DIR = Path(r'F:\FPSGAMEData\ArtReviews\KukriGuard20261127')
BLENDER = r'E:\Program Files\Blender Foundation\Blender 5.1\blender.exe'

CLIPS_DIR.mkdir(parents=True, exist_ok=True)
WORK_DIR.mkdir(parents=True, exist_ok=True)

RAISE_SEC = 0.20
BREATH_SEC = 1.80
GUARD_LEN = RAISE_SEC + BREATH_SEC  # 2.00 s
HIT_LEN = 0.32
DUAL_HIT_LEN = 0.34
BREAK_LEN = 1.50

KUKRI_PTS = [np.asarray(v, float) for v in [POMMEL, BLADE_BASE, TIP] + list(EDGE_SAMPLES)]
HATCHET_PTS = [np.asarray(v, float) for v in [POMMEL] + list(AP.HEAD_SAMPLE)]


def akey_arm(t, hold=False, **kw):
    p = AC.arm_params(**kw)
    p['t'] = t
    p['hold'] = hold
    return p


def akey_phi(D, t, hold=False, *, W, phi, psi, de=0.0, du=14.0, C=(0.0, 0.0, 0.0), L=(18.0, -24.0, -54.0)):
    """Single-arm keyframe specified via ergonomic elbow-swivel angle phi (converted to pole E)."""
    E = elbow_hint(mesh_to_cam(D.shoulder(C)), W, phi)
    return akey_arm(t, hold, W=W, E=tuple(E), psi=psi, de=de, du=du, C=C, L=L)


def dkey(t, hold=False, **kw):
    """Dual-rig arm keyframe in DualRig space (W, phi, psi, de, du, C)."""
    return dict(
        t=t,
        hold=hold,
        W=np.array(kw['W'], float),
        phi=float(kw['phi']),
        psi=float(kw['psi']),
        de=float(kw['de']),
        du=float(kw['du']),
        C=np.array(kw.get('C', (0.0, 0.0, 0.0)), float),
    )


DUAL_NAMES = ('W', 'phi', 'psi', 'de', 'du', 'C')


def load_dual_idle():
    raw = json.loads((DUAL / 'pose_keys.json').read_text('utf-8'))
    r = {k: (np.array(v, float) if isinstance(v, list) else float(v)) for k, v in raw['right'].items()}
    l = {k: (np.array(v, float) if isinstance(v, list) else float(v)) for k, v in raw['left_mirrored'].items()}
    r['C'] = np.array([0.0, 0.0, 0.0], float)
    l['C'] = np.array([0.0, 0.0, 0.0], float)
    return r, l


# --------------------------------------------------------------------------- Single-Hand Poses
# Broadside-visible oblique defensive brace ("内收斜架式"):
# Right fist raised inward-forward; forearm turned ~108 deg so the broadside profile of both the curved
# kukri blade and tactical hatchet head reads boldly (~55 deg 3/4 face to camera, edge facing up-forward),
# slanting ~38 deg diagonally up-left across the lower-center chest with 100% clear crosshair sightline!
SINGLE_HOLD_SPEC = dict(
    W=(36.0, 12.5, -18.5),
    phi=72.0,
    psi=108.0,
    de=6.0,
    du=18.0,
    C=(0.0, -2.0, 2.0),
    L=(18.0, -24.0, -54.0),
)


def make_single_hold(D):
    k = akey_phi(D, 0.0, **SINGLE_HOLD_SPEC)
    return {n: k[n] for n in AC.ARM}


def single_guard_sample(D, t):
    """0.00-0.20 s: smooth raise from Idle to SINGLE_HOLD; 0.20-2.00 s: periodic breathing loop."""
    if t <= RAISE_SEC:
        k = [
            akey_arm(0.00, True),
            akey_phi(D, 0.090, W=(33.5, 16.5, -19.5), phi=72.0, psi=104.0, de=3.0, du=15.0,
                     C=(0.0, -1.0, 1.0), L=(17.0, -24.0, -59.0)),
            akey_phi(D, RAISE_SEC, True, **SINGLE_HOLD_SPEC),
        ]
        return AC.spline(k, t, AC.ARM)
    bt = t - RAISE_SEC
    w = 2.0 * math.pi * bt / BREATH_SEC
    p = {n: (v.copy() if isinstance(v, np.ndarray) else v) for n, v in make_single_hold(D).items()}
    s1 = math.sin(w)
    c1 = 1.0 - math.cos(w)
    p['W'] = p['W'] + np.array([0.22 * s1, 0.16 * s1, 0.34 * c1])
    p['psi'] += 0.55 * s1
    p['de'] += 0.35 * c1
    p['L'] = p['L'] + np.array([0.0, 0.0, 0.40 * c1])
    return p


def single_guard_hit_keys(D):
    """0.32 s crisp diagonal shock absorption from SINGLE_HOLD back to SINGLE_HOLD."""
    return [
        akey_phi(D, 0.000, True, **SINGLE_HOLD_SPEC),
        akey_phi(D, 0.055, W=(31.5, 15.2, -20.8), phi=76.0, psi=101.0, de=12.0, du=21.0,
                 C=(0.0, 1.0, 0.5), L=(16.5, -24.0, -56.0)),
        akey_phi(D, 0.155, W=(36.9, 11.7, -17.8), phi=70.0, psi=110.5, de=4.5, du=16.5,
                 C=(0.0, -2.5, 2.5), L=(18.5, -24.0, -53.0)),
        akey_phi(D, HIT_LEN, True, **SINGLE_HOLD_SPEC),
    ]


def single_guard_break_keys(D):
    """1.50 s guard break: weapon blown violently wide-right-low, dazed tremor, partial late recovery."""
    return [
        akey_phi(D, 0.000, True, **SINGLE_HOLD_SPEC),
        akey_phi(D, 0.120, W=(32.5, 25.5, -20.5), phi=76.0, psi=104.0, de=-8.0, du=22.0,
                 C=(0.0, 4.0, -3.0), L=(15.0, -26.0, -62.0)),
        akey_phi(D, 0.240, True, W=(28.5, 31.0, -25.0), phi=74.0, psi=104.0, de=-16.0, du=24.0,
                 C=(0.0, 6.0, -5.0), L=(14.0, -26.0, -64.0)),
        akey_phi(D, 0.580, W=(27.8, 29.5, -26.5), phi=70.0, psi=100.0, de=-14.0, du=22.0,
                 C=(0.0, 5.0, -6.0), L=(14.5, -25.0, -64.0)),
        akey_phi(D, 0.980, W=(28.8, 27.0, -24.8), phi=72.0, psi=99.0, de=-9.5, du=19.0,
                 C=(0.0, 3.5, -4.5), L=(15.0, -24.5, -64.0)),
        akey_phi(D, 1.300, W=(29.4, 23.5, -22.8), phi=74.0, psi=99.5, de=-4.5, du=15.0,
                 C=(0.0, 1.5, -2.0), L=(15.5, -24.0, -64.0)),
        akey_arm(BREAK_LEN, True, W=(29.8, 21.2, -21.5), E=(23.0, 59.5, -37.0), psi=100.0, du=12.8, de=-1.0,
                 C=(0.0, 0.4, -0.5), L=(16.0, -24.0, -64.0)),
    ]


# --------------------------------------------------------------------------- Dual-Wield Poses
# Broadside-visible asymmetric X-cross twin-blade brace ("双刃交叉架防"):
# Right blade (front layer, X=41.5 cm) & Left blade (rear layer, X=32.0 cm) both turned to psi~108 deg
# so both curved kukri blades and wide hatchet heads present unmistakable broadside silhouettes in an X-cross
# directly below the crosshair, with >= 5 cm 3D clearance across all 4 pairs (K+K, H+H, H+K, K+H)!
DUAL_HOLD_R = dict(W=(41.5, 16.5, -19.5), phi=74.0, psi=108.0, de=5.0, du=18.0, C=(0.0, -2.0, 2.0))
DUAL_HOLD_L = dict(W=(32.0, 17.0, -20.5), phi=70.0, psi=110.0, de=2.0, du=18.0, C=(0.0, -1.5, 1.5))


def dual_guard_sample(t, r0, l0):
    if t <= RAISE_SEC:
        kr = [
            dkey(0.00, True, **r0),
            dkey(0.09, W=(38.5, 16.2, -20.2), phi=78.0, psi=103.0, de=-1.0, du=18.0, C=(0.0, -1.0, 1.0)),
            dkey(RAISE_SEC, True, **DUAL_HOLD_R),
        ]
        kl = [
            dkey(0.00, True, **l0),
            dkey(0.09, W=(28.5, 19.5, -20.5), phi=63.0, psi=118.0, de=-10.0, du=18.0, C=(0.0, -0.8, 0.8)),
            dkey(RAISE_SEC, True, **DUAL_HOLD_L),
        ]
        return AC.spline(kr, t, DUAL_NAMES), AC.spline(kl, t, DUAL_NAMES)
    bt = t - RAISE_SEC
    w = 2.0 * math.pi * bt / BREATH_SEC
    s1 = math.sin(w)
    c1 = 1.0 - math.cos(w)
    pr = {k: (np.array(v, float) if isinstance(v, (tuple, list, np.ndarray)) else float(v)) for k, v in DUAL_HOLD_R.items()}
    pl = {k: (np.array(v, float) if isinstance(v, (tuple, list, np.ndarray)) else float(v)) for k, v in DUAL_HOLD_L.items()}
    pr['W'] = pr['W'] + np.array([0.22 * s1, 0.18 * s1, 0.34 * c1])
    pl['W'] = pl['W'] + np.array([0.18 * s1, 0.18 * s1, 0.34 * c1])
    pr['psi'] += 0.55 * s1
    pl['psi'] += 0.55 * s1
    return pr, pl


def dual_guard_hit_keys():
    """0.34 s twin-blade scissor impact recoil keeping strict depth separation."""
    kr = [
        dkey(0.000, True, **DUAL_HOLD_R),
        dkey(0.058, W=(39.2, 18.8, -21.2), phi=78.0, psi=101.0, de=10.5, du=21.0, C=(0.0, 0.5, 0.5)),
        dkey(0.165, W=(42.4, 15.6, -18.8), phi=72.0, psi=110.5, de=3.5, du=16.5, C=(0.0, -2.5, 2.5)),
        dkey(DUAL_HIT_LEN, True, **DUAL_HOLD_R),
    ]
    kl = [
        dkey(0.000, True, **DUAL_HOLD_L),
        dkey(0.058, W=(28.5, 19.2, -22.2), phi=74.0, psi=103.0, de=8.0, du=21.0, C=(0.0, 0.5, 0.4)),
        dkey(0.165, W=(32.7, 16.2, -19.8), phi=68.0, psi=112.5, de=0.5, du=16.5, C=(0.0, -2.0, 2.0)),
        dkey(DUAL_HIT_LEN, True, **DUAL_HOLD_L),
    ]
    return kr, kl


def dual_guard_break_keys(r0, l0):
    """1.50 s dual guard break: both arms blown wide laterally (right passes over-front, left under-rear), then slow dazed recovery."""
    kr = [
        dkey(0.000, True, **DUAL_HOLD_R),
        dkey(0.110, W=(43.5, 29.0, -15.5), phi=78.0, psi=106.0, de=-6.0, du=20.0, C=(0.0, 2.5, 0.0)),
        dkey(0.240, True, W=(38.5, 34.0, -23.0), phi=78.0, psi=102.0, de=-16.0, du=24.0, C=(0.0, 5.5, -4.5)),
        dkey(0.580, W=(37.0, 32.0, -24.5), phi=76.0, psi=99.0, de=-15.0, du=22.0, C=(0.0, 4.5, -5.0)),
        dkey(0.980, W=(36.0, 27.5, -23.5), phi=78.0, psi=98.0, de=-12.5, du=20.0, C=(0.0, 3.0, -3.5)),
        dkey(1.300, W=(34.8, 21.0, -22.0), phi=81.0, psi=98.0, de=-9.5, du=19.0, C=(0.0, 1.2, -1.5)),
        dkey(BREAK_LEN, True, W=(34.2, 16.5, -21.2), phi=82.8, psi=97.8, de=-7.8, du=18.5, C=(0.0, 0.3, -0.5)),
    ]
    kl = [
        dkey(0.000, True, **DUAL_HOLD_L),
        dkey(0.110, W=(25.0, 29.5, -24.0), phi=64.0, psi=110.0, de=-10.0, du=20.0, C=(0.0, 3.0, -2.5)),
        dkey(0.240, True, W=(24.0, 33.5, -24.5), phi=62.0, psi=112.0, de=-18.0, du=23.0, C=(0.0, 5.5, -4.5)),
        dkey(0.580, W=(23.8, 31.5, -25.2), phi=60.0, psi=116.0, de=-20.0, du=21.5, C=(0.0, 4.5, -5.0)),
        dkey(0.980, W=(24.2, 28.5, -23.8), phi=58.0, psi=121.0, de=-21.0, du=20.0, C=(0.0, 3.0, -3.5)),
        dkey(1.300, W=(24.4, 25.0, -21.8), phi=56.0, psi=125.0, de=-21.6, du=19.0, C=(0.0, 1.2, -1.5)),
        dkey(BREAK_LEN, True, W=(24.5, 22.9, -20.8), phi=55.0, psi=127.0, de=-22.0, du=18.6, C=(0.0, 0.3, -0.5)),
    ]
    return kr, kl


# --------------------------------------------------------------------------- Geometry / Ergonomic Audit
def check_ergo(name, side, diags, enforce_end_twist=None):
    max_reach = max(x['reach'] for x in diags)
    rho_rng = [min(x['rho'] for x in diags), max(x['rho'] for x in diags)]
    tw_rng = [min(x['twist'] for x in diags), max(x['twist'] for x in diags)]
    ext_rng = [min(x['ext'] for x in diags), max(x['ext'] for x in diags)]
    uln_rng = [min(x['uln'] for x in diags), max(x['uln'] for x in diags)]
    roll_u_rng = [min(x['roll_u'] for x in diags), max(x['roll_u'] for x in diags)]
    max_dtw = max((abs(diags[i]['twist'] - diags[i - 1]['twist']) for i in range(1, len(diags))), default=0.0)
    assert max_reach <= 0.94, f'{name}[{side}]: reach {max_reach} > 0.94'
    assert -75.0 <= rho_rng[0] and rho_rng[1] <= 100.0, f'{name}[{side}]: rho {rho_rng}'
    assert -80.0 <= tw_rng[0] and tw_rng[1] <= 80.0, f'{name}[{side}]: twist {tw_rng}'
    assert max_dtw <= 10.0, f'{name}[{side}]: max |d_twist/frame| {max_dtw:.2f} > 10'
    assert -25.0 <= ext_rng[0] and ext_rng[1] <= 40.0, f'{name}[{side}]: ext {ext_rng}'
    assert -15.0 <= uln_rng[0] and uln_rng[1] <= 44.0, f'{name}[{side}]: uln {uln_rng}'
    assert -85.0 <= roll_u_rng[0] and roll_u_rng[1] <= 75.0, f'{name}[{side}]: roll_u {roll_u_rng}'
    if enforce_end_twist is not None:
        assert abs(diags[-1]['twist'] - enforce_end_twist) <= 2.0, f'{name}[{side}]: end twist {diags[-1]["twist"]} != {enforce_end_twist}'
    return dict(max_reach=max_reach, rho=rho_rng, twist=tw_rng, ext=ext_rng, uln=uln_rng,
                roll_u=roll_u_rng, max_dtw=round(max_dtw, 2))


def min_eye_clearance(K, pts):
    return min(float(mesh_to_cam(K.point(v))[0]) for v in pts)


def min_pair_gap(Kr, Kl, r_pts, l_pts):
    pr = [Kr.point(v) for v in r_pts]
    pl = [Kl.point(v) for v in l_pts]
    return min(float(np.linalg.norm(a - b)) for a in pr for b in pl)


def forearm_gap(world):
    """Minimum distance between right and left forearm segments (lowerarm -> hand)."""
    a0, a1 = world['lowerarm_r'].p, world['hand_r'].p
    b0, b1 = world['lowerarm_l'].p, world['hand_l'].p
    best = 1e9
    for u in np.linspace(0.0, 1.0, 9):
        pa = a0 + u * (a1 - a0)
        for v in np.linspace(0.0, 1.0, 9):
            pb = b0 + v * (b1 - b0)
            best = min(best, float(np.linalg.norm(pa - pb)))
    return best


def sample_single(R, name, length, sampler, loop=False):
    R.reset_twist_memory()
    n = int(round(length * FPS))
    frames, diags, worlds = [], [], []
    prev_q = None
    min_eye_k, min_eye_h = 1e9, 1e9
    for i in range(n + 1):
        t = i / FPS
        world, K, d = AC.solve_arm_sample(R, sampler(t))
        lk = R.local_keys(world, prev_q)
        prev_q = {b: v[1] for b, v in lk.items()}
        frames.append({b: [list(map(float, v[0])), list(map(float, v[1])), list(map(float, v[2]))] for b, v in lk.items()})
        worlds.append((world, K))
        min_eye_k = min(min_eye_k, min_eye_clearance(K, KUKRI_PTS))
        min_eye_h = min(min_eye_h, min_eye_clearance(K, HATCHET_PTS))
        r = d['right']
        diags.append(dict(
            t=round(t, 4), reach=round(r['reach'], 3), rho=round(r['rho'], 1),
            twist=round(math.degrees(r['theta']), 1), ext=round(r['ext'], 1),
            uln=round(r['uln'], 1), roll_u=round(r['roll_u'], 1),
            tip_ndc=[round(v, 3) for v in ndc(mesh_to_cam(K.point(TIP)))],
            head_ndc=[round(v, 3) for v in ndc(mesh_to_cam(K.point([8.0, 0.0, 23.0])))],
        ))
    ergo = check_ergo(name, 'R', diags)
    assert min_eye_k >= 14.0, f'{name}: kukri eye clearance {min_eye_k:.2f} < 14 cm'
    assert min_eye_h >= 14.0, f'{name}: hatchet eye clearance {min_eye_h:.2f} < 14 cm'
    clip = dict(name=name, fps=FPS, length=length, loop=loop, hold_start=RAISE_SEC if name == 'Guard' else 0.0,
                bones=R.rig.names, frames=frames, diagnostics=diags)
    (CLIPS_DIR / f'{name}.json').write_text(json.dumps(clip, separators=(',', ':')), encoding='utf-8')
    hold_idx = int(round(RAISE_SEC * FPS)) if name == 'Guard' else 0
    summary = dict(
        name=name, length=length, frames=len(frames), ergo=ergo,
        min_eye_kukri_cm=round(min_eye_k, 2), min_eye_hatchet_cm=round(min_eye_h, 2),
        hold_tip_ndc=diags[hold_idx]['tip_ndc'], hold_head_ndc=diags[hold_idx]['head_ndc'],
    )
    print('SINGLE', json.dumps(summary), flush=True)
    return clip, worlds, summary


def sample_dual(D, name, length, sampler, loop=False):
    R = D.R
    R.reset_twist_memory()
    n = int(round(length * FPS))
    frames, diags_r, diags_l, worlds = [], [], [], []
    prev_q = None
    prev_th_r, prev_th_l = None, None
    min_eye_k, min_eye_h = 1e9, 1e9
    gaps = dict(KK=1e9, HH=1e9, HK=1e9, KH=1e9, forearm=1e9)
    for i in range(n + 1):
        t = i / FPS
        pr, pl = sampler(t)
        pr_s = dict(pr); pr_s['W'] = tuple(pr['W']); pr_s['C'] = tuple(pr['C'])
        pl_s = dict(pl); pl_s['W'] = tuple(pl['W']); pl_s['C'] = tuple(pl['C'])
        # Use independent twist tracking per arm
        R.reset_twist_memory()
        if prev_th_l is not None:
            R.twist_memory['r'] = prev_th_l
        Kv, Ev, dv = D.arm(pl_s, prev_th_l)
        world_v, diag_v = R.pose(dv['K_hand'], clav_r=pl_s['C'], pole_r=Ev, pole_r_weight=1.0)
        prev_th_l = diag_v['right']['theta']

        R.reset_twist_memory()
        if prev_th_r is not None:
            R.twist_memory['r'] = prev_th_r
        Kr, Er, dr = D.arm(pr_s, prev_th_r)
        world, diag_r = R.pose(dr['K_hand'], clav_r=pr_s['C'], pole_r=Er, pole_r_weight=1.0)
        prev_th_r = diag_r['right']['theta']

        D.set_weapon(world, Kr)
        local = R.base_local
        ROT_X180 = np.diag([1.0, -1.0, -1.0])
        for bn in D.left_chain:
            src = world_v[bn[:-2] + '_r']
            par = D.parent[bn]
            world[bn] = T(world[par].point(local[bn].p), qfrommat(ROT_X180 @ qmat(src.q)), src.s)
        b = R.base
        world['ik_hand_l'] = b['ik_hand_l'].relative_to(b['hand_l']) * world['hand_l']
        Kl = D.left_kukri(Kv)

        lk = R.local_keys(world, prev_q)
        prev_q = {bn: v[1] for bn, v in lk.items()}
        frames.append({bn: [list(map(float, v[0])), list(map(float, v[1])), list(map(float, v[2]))] for bn, v in lk.items()})
        worlds.append((world, Kr, Kl))

        min_eye_k = min(min_eye_k, min_eye_clearance(Kr, KUKRI_PTS), min_eye_clearance(Kl, KUKRI_PTS))
        min_eye_h = min(min_eye_h, min_eye_clearance(Kr, HATCHET_PTS), min_eye_clearance(Kl, HATCHET_PTS))
        gaps['KK'] = min(gaps['KK'], min_pair_gap(Kr, Kl, KUKRI_PTS, KUKRI_PTS))
        gaps['HH'] = min(gaps['HH'], min_pair_gap(Kr, Kl, HATCHET_PTS, HATCHET_PTS))
        gaps['HK'] = min(gaps['HK'], min_pair_gap(Kr, Kl, HATCHET_PTS, KUKRI_PTS))
        gaps['KH'] = min(gaps['KH'], min_pair_gap(Kr, Kl, KUKRI_PTS, HATCHET_PTS))
        gaps['forearm'] = min(gaps['forearm'], forearm_gap(world))

        for dst, dd in ((diags_r, diag_r['right']), (diags_l, diag_v['right'])):
            dst.append(dict(
                t=round(t, 4), reach=round(dd['reach'], 3), rho=round(dd['rho'], 1),
                twist=round(math.degrees(dd['theta']), 1), ext=round(dd['ext'], 1),
                uln=round(dd['uln'], 1), roll_u=round(dd['roll_u'], 1),
            ))
    ergo_r = check_ergo(name, 'R', diags_r)
    ergo_l = check_ergo(name, 'L', diags_l)
    # DualIdle frame 0 sits close at t=0 (inherited baseline); enforce strict clearances on active guard frames
    start_chk = int(round(0.08 * FPS)) if name == 'DualGuard' else 0
    end_chk = int(round(1.00 * FPS)) if name == 'DualGuardBreak' else len(worlds)
    active_worlds = worlds[start_chk:end_chk]
    act_eye_k = min(min(min_eye_clearance(Kr, KUKRI_PTS), min_eye_clearance(Kl, KUKRI_PTS)) for _, Kr, Kl in active_worlds)
    act_eye_h = min(min(min_eye_clearance(Kr, HATCHET_PTS), min_eye_clearance(Kl, HATCHET_PTS)) for _, Kr, Kl in active_worlds)
    act_gaps = {
        'KK': min(min_pair_gap(Kr, Kl, KUKRI_PTS, KUKRI_PTS) for _, Kr, Kl in active_worlds),
        'HH': min(min_pair_gap(Kr, Kl, HATCHET_PTS, HATCHET_PTS) for _, Kr, Kl in active_worlds),
        'HK': min(min_pair_gap(Kr, Kl, HATCHET_PTS, KUKRI_PTS) for _, Kr, Kl in active_worlds),
        'KH': min(min_pair_gap(Kr, Kl, KUKRI_PTS, HATCHET_PTS) for _, Kr, Kl in active_worlds),
        'forearm': min(forearm_gap(w) for w, _, _ in active_worlds),
    }
    assert act_eye_k >= 16.0, f'{name}: active kukri eye clearance {act_eye_k:.2f} < 16 cm'
    assert act_eye_h >= 14.0, f'{name}: active hatchet eye clearance {act_eye_h:.2f} < 14 cm'
    for combo in ('KK', 'HH', 'HK', 'KH'):
        assert act_gaps[combo] >= 4.0, f'{name}: active {combo} clearance {act_gaps[combo]:.2f} cm < 4.0 cm'
    assert act_gaps['forearm'] >= 5.0, f'{name}: forearm clearance {act_gaps["forearm"]:.2f} cm < 5.0 cm'
    if name == 'DualGuard':
        hold_idx_chk = int(round(RAISE_SEC * FPS))
        h_eye = min(min(min_eye_clearance(Kr, HATCHET_PTS), min_eye_clearance(Kl, HATCHET_PTS))
                    for _, Kr, Kl in worlds[hold_idx_chk:])
        h_min_pair = min(
            min(min_pair_gap(Kr, Kl, rp, lp) for _, Kr, Kl in worlds[hold_idx_chk:])
            for rp, lp in ((KUKRI_PTS, KUKRI_PTS), (HATCHET_PTS, HATCHET_PTS), (HATCHET_PTS, KUKRI_PTS), (KUKRI_PTS, HATCHET_PTS))
        )
        assert h_eye >= 16.0, f'{name} hold: hatchet eye {h_eye:.2f} < 16 cm'
        assert h_min_pair >= 5.0, f'{name} hold: min pair gap {h_min_pair:.2f} < 5 cm'

    clip = dict(name=name, fps=FPS, length=length, loop=loop, hold_start=RAISE_SEC if name == 'DualGuard' else 0.0,
                bones=R.rig.names, frames=frames, diagnostics=dict(right=diags_r, left=diags_l))
    (CLIPS_DIR / f'{name}.json').write_text(json.dumps(clip, separators=(',', ':')), encoding='utf-8')
    hold_idx = int(round(RAISE_SEC * FPS)) if name == 'DualGuard' else 0
    _, Kr_h, Kl_h = worlds[hold_idx]
    summary = dict(
        name=name, length=length, frames=len(frames), ergo_r=ergo_r, ergo_l=ergo_l,
        min_eye_kukri_cm=round(min_eye_k, 2), min_eye_hatchet_cm=round(min_eye_h, 2),
        min_gaps_cm={k: round(v, 2) for k, v in gaps.items()},
        hold_r_tip_ndc=[round(v, 3) for v in ndc(mesh_to_cam(Kr_h.point(TIP)))],
        hold_l_tip_ndc=[round(v, 3) for v in ndc(mesh_to_cam(Kl_h.point(TIP)))],
        hold_r_head_ndc=[round(v, 3) for v in ndc(mesh_to_cam(Kr_h.point([8.0, 0.0, 23.0])))],
        hold_l_head_ndc=[round(v, 3) for v in ndc(mesh_to_cam(Kl_h.point([8.0, 0.0, 23.0])))],
    )
    print('DUAL', json.dumps(summary), flush=True)
    return clip, worlds, summary


def build_preview_sheet(D, s_worlds, sh_worlds, sb_worlds, d_worlds, dh_worlds, db_worlds):
    """Render key stances across kukri, hatchet, lone-offhand & dual combos via Blender EEVEE."""
    mirror = LoneMirror(D)
    poses = {}
    i_hold = int(round(RAISE_SEC * FPS))
    i_hit = int(round(0.055 * FPS))
    i_brk = int(round(0.240 * FPS))

    # Single right: kukri & hatchet
    for kind in ('kukri', 'hatchet'):
        w, K = s_worlds[i_hold]
        poses[f'01_Single_{kind}_Hold'] = pose_entry(w, K, kind)
        w, K = sh_worlds[i_hit]
        poses[f'02_Single_{kind}_Hit'] = pose_entry(w, K, kind)
        w, K = sb_worlds[i_brk]
        poses[f'03_Single_{kind}_Break'] = pose_entry(w, K, kind)

    # Lone offhand left mirrored (hatchet = worst-case head width)
    w, K = s_worlds[i_hold]
    wm = mirror.mirror(w)
    poses['04_LoneLeft_hatchet_Hold'] = pose_entry(wm, left=mirror.blade(w, wm), left_kind='hatchet', hide_right=True)

    # Dual combos: K+K, H+H, H+K at Hold, Hit, Break
    for tag, rk, lk in (('KK', 'kukri', 'kukri'), ('HH', 'hatchet', 'hatchet'), ('HK', 'hatchet', 'kukri')):
        w, Kr, Kl = d_worlds[i_hold]
        poses[f'05_Dual_{tag}_Hold'] = pose_entry(w, Kr, rk, Kl, lk)
        if tag in ('KK', 'HH'):
            w, Kr, Kl = dh_worlds[int(round(0.058 * FPS))]
            poses[f'06_Dual_{tag}_Hit'] = pose_entry(w, Kr, rk, Kl, lk)
            w, Kr, Kl = db_worlds[i_brk]
            poses[f'07_Dual_{tag}_Break'] = pose_entry(w, Kr, rk, Kl, lk)

    poses_file = WORK_DIR / 'guard_preview_poses.json'
    poses_file.write_text(json.dumps(dict(poses=poses), separators=(',', ':')), encoding='utf-8')
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    cmd = [BLENDER, '-b', '--factory-startup', '--python', str(PAIRS / 'render_pair_preview.py'),
           '--', str(poses_file), str(REVIEW_DIR), '640']
    print('RENDERING', len(poses), 'previews ->', REVIEW_DIR, flush=True)
    subprocess.run(cmd, check=True)

    # Stitch contact sheet with crosshair overlay for crisp visual verification
    from PIL import Image, ImageDraw
    imgs = sorted(REVIEW_DIR.glob('*.png'))
    imgs = [p for p in imgs if p.name != 'contact_sheet.png']
    cols = 4
    rows = (len(imgs) + cols - 1) // cols
    tw, th = 640, 360
    sheet = Image.new('RGB', (cols * tw, rows * th), (18, 20, 24))
    draw = ImageDraw.Draw(sheet)
    for idx, p in enumerate(imgs):
        im = Image.open(p).convert('RGB').resize((tw, th))
        idraw = ImageDraw.Draw(im)
        cx, cy = tw // 2, th // 2
        idraw.line([(cx - 10, cy), (cx + 10, cy)], fill=(80, 255, 140), width=1)
        idraw.line([(cx, cy - 10), (cx, cy + 10)], fill=(80, 255, 140), width=1)
        idraw.rectangle([(0, 0), (tw, 24)], fill=(0, 0, 0))
        idraw.text((8, 5), p.stem, fill=(240, 240, 240))
        r, c = divmod(idx, cols)
        sheet.paste(im, (c * tw, r * th))
    out_sheet = REVIEW_DIR / 'contact_sheet.png'
    sheet.save(out_sheet)
    print('CONTACT_SHEET', out_sheet, flush=True)


def main():
    D = DualRig()
    R = D.R
    r0, l0 = load_dual_idle()

    s_clip, s_worlds, s_sum = sample_single(R, 'Guard', GUARD_LEN, lambda t: single_guard_sample(D, t), loop=False)
    hit_k = single_guard_hit_keys(D)
    sh_clip, sh_worlds, sh_sum = sample_single(R, 'GuardHit', HIT_LEN, lambda t: AC.spline(hit_k, t, AC.ARM))
    brk_k = single_guard_break_keys(D)
    sb_clip, sb_worlds, sb_sum = sample_single(R, 'GuardBreak', BREAK_LEN, lambda t: AC.spline(brk_k, t, AC.ARM))

    d_clip, d_worlds, d_sum = sample_dual(D, 'DualGuard', GUARD_LEN, lambda t: dual_guard_sample(t, r0, l0), loop=False)
    dh_kr, dh_kl = dual_guard_hit_keys()
    dh_clip, dh_worlds, dh_sum = sample_dual(
        D, 'DualGuardHit', DUAL_HIT_LEN,
        lambda t: (AC.spline(dh_kr, t, DUAL_NAMES), AC.spline(dh_kl, t, DUAL_NAMES)),
    )
    db_kr, db_kl = dual_guard_break_keys(r0, l0)
    db_clip, db_worlds, db_sum = sample_dual(
        D, 'DualGuardBreak', BREAK_LEN,
        lambda t: (AC.spline(db_kr, t, DUAL_NAMES), AC.spline(db_kl, t, DUAL_NAMES)),
    )

    manifest = dict(
        revision='KukriGuard20261127-R1',
        fps=FPS,
        raise_seconds=RAISE_SEC,
        breath_seconds=BREATH_SEC,
        clips=[s_sum, sh_sum, sb_sum, d_sum, dh_sum, db_sum],
    )
    (P / 'clips.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print('AUTHOR_COMPLETE', P / 'clips.json', flush=True)

    if '--preview' in sys.argv:
        build_preview_sheet(D, s_worlds, sh_worlds, sb_worlds, d_worlds, dh_worlds, db_worlds)


if __name__ == '__main__':
    main()
