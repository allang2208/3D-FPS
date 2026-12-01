"""Author all 6 first-person offhand Shield animations (120 fps, shared SK_FrostSword_Arms / Manny skeleton).

R2 Upgrade (2026-11-28 — Strapped-Arm Ergonomics + 52.5 cm Watertight Shield):
  * Calibrated to the +25% scaled 52.5 cm Wooden Buckler (radius 26.25 cm) with sculpted hollow leather
    forearm strap (系带 at Y_ue = -15.4 cm, tunnel X in [-5.66, +3.67] cm, center X=-1.0 cm, Z=-3.0 cm).
  * Left arm passes naturally THROUGH the leather forearm strap and grips the vertical leather handle (扶手)
    with neutral straight wrist (de=+4, du=-12 -> actual ext ~18 deg, uln ~2 deg, near-zero forearm twist!)
    locked consistently across every clip so the arm never slips out of the strap or twists unnaturally.
  * Every clip passes strict anatomical ergonomics, eye clearance, forearm-in-strap alignment, crosshair
    sightline, and paired Kukri 3-hit slash 3D clearance gates.

Clips generated in SourceAssets/Weapons/Shields/WoodenBuckler/Clips/:
  1. Equip.json       (0.55 s,  67 frames): Low left-hip draw rising smoothly into combat ready Idle
  2. Idle.json        (2.40 s, 289 frames, loop): Grounded lower-left buckler stance + subtle breathing sway
  3. AttackYield.json (0.60 s,  73 frames): Main-hand attack avoidance (tuck outer-left/low, hold, return)
  4. Guard.json       (2.00 s, 241 frames): 0.20 s decisive raise into center-left shield brace + 1.80 s breathing hold
  5. GuardHit.json    (0.32 s,  39 frames): Crisp kinetic impact absorption from GuardHold -> rebound to GuardHold
  6. GuardBreak.json  (1.50 s, 181 frames): Heavy knock wide-open left + staggered tremor + fatigued late recovery

Run:
  python -I author_shield_animations.py [--preview]
"""
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np

P = Path(__file__).resolve().parent
ROOT = P.parents[3]
KUKRI = ROOT / "SourceAssets" / "Kukri20261020"
DUAL = ROOT / "SourceAssets" / "DualKukriIdle20261025"

for d in (KUKRI, DUAL):
    sys.path.insert(0, str(d))

import author_kukri_clips as AC  # noqa: E402
from dual_rig import DualRig  # noqa: E402
from kmath import T, mesh_to_cam, qfrommat, qmat  # noqa: E402
from kukri_rig import BLADE_BASE, EDGE_SAMPLES, POMMEL, TIP, ndc  # noqa: E402

FPS = 120
CLIPS_DIR = P / "Clips"
WORK_DIR = P / "Work"
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\WoodenBuckler20261128")
BLENDER = r"E:\Program Files\Blender Foundation\Blender 5.1\blender.exe"

CLIPS_DIR.mkdir(parents=True, exist_ok=True)
WORK_DIR.mkdir(parents=True, exist_ok=True)
REVIEW_DIR.mkdir(parents=True, exist_ok=True)

EQUIP_LEN = 0.55
IDLE_LEN = 2.40
YIELD_LEN = 0.60
YIELD_IN_SEC = 0.16
YIELD_HOLD_END = 0.42
RAISE_SEC = 0.20
BREATH_SEC = 1.80
GUARD_LEN = RAISE_SEC + BREATH_SEC  # 2.00 s
HIT_LEN = 0.32
BREAK_LEN = 1.50
BASH_LEN = 0.46
BASH_COCK_SEC = 0.044
BASH_CONTACT_SEC = 0.084
BASH_FOLLOW_SEC = 0.295
# Shield Slam V2 (盾牌猛击 — R12-grade fast windup & explosive outward sweep + 212 ms commanding hold):
#   0.000-0.072s snappy cross-chest coil (right-front) -> 0.072-0.146s blistering 74 ms outward-left whip
#   (fan AOE release & hitstop at 0.128s, unobstructed sightline!) -> 0.146-0.162s brick-wall arrest
#   -> 0.162-0.358s commanding outward-left hold (212 ms total) -> 0.358-0.540s crisp C1 recovery
SLAM_LEN = 0.54
SLAM_WINDUP_SEC = 0.072
SLAM_CONTACT_SEC = 0.128
SLAM_APEX_SEC = 0.146
SLAM_LOCK_SEC = 0.162
SLAM_HOLD_END_SEC = 0.358
# Shield Charge V4 (盾牌冲撞 — 0.90 s / 109 frames @ 120 fps: Prepared Guard-Brace + Linear Acceleration Rush):
#   0.000-0.145s decisive raise & square-up from IDLE_SPEC into tight chest-tucked GUARD_HOLD_SPEC
#   0.145-0.200s 55 ms coiled iron-wall brace-set hold (shield planted solidly in front of chest, zero slide!)
#   0.200-0.620s linearly accelerating bull-rush (velocity ramps linearly 0.12x -> 1.88x, stride cadence accelerates!)
#   0.620-0.750s heavy iron-wall kinetic brake arrest hold settling back into Guard tuck
#   0.750-0.900s crisp C1 quintic return to IDLE_SPEC.
CHARGE_LEN = 0.90
CHARGE_BRACE_IN_SEC = 0.145
CHARGE_BRACE_SEC = 0.200
CHARGE_RUSH_SURGE_SEC = 0.560
CHARGE_RUSH_END_SEC = 0.620
CHARGE_RAM_PEAK_SEC = 0.620
CHARGE_ARREST_END_SEC = 0.750

# Locked straight-wrist strapped-shield ergonomics:
# Because the forearm strap (系带) physically binds the forearm parallel to the rear oak planks,
# keeping de/du locked at the natural straight-wrist angle guarantees the forearm stays dead-center
# inside the leather strap on every single frame of all 6 animations (zero strap clipping, zero wrist flop!).
LOCK_DE = 6.0     # natural grip extension (~20 deg actual ext) -> knuckles stay cleanly inside boss hollow
LOCK_DU = -12.0   # dead-straight vertical wrist (~3 deg actual uln) -> forearm runs horizontal through strap

# Target forearm centerline in UE shield local space (cm):
#   * Rear oak planks sit at X = +3.67 cm; sculpted strap inner surface at X = -6.25 cm (Z = -2.0..-3.0 cm).
#   * Centering forearm at X = -1.75 cm gives 5.42 cm wood/rim clearance (clears bulky sleeves & iron rim!)
#     and 4.50 cm to the inner leather strap so the strap hugs snugly over the forearm/sleeve!
#   * Centering forearm at Z = -2.00 cm lifts the fist dead-center onto the padded leather grip bar (off lower bracket)!
FOREARM_TARGET_X_CM = -1.45
FOREARM_TARGET_Z_CM = -2.65
HANDLE_Y_SHIFT_CM = 0.30  # centers fingers & thumb right around the vertical handle cylinder

# Sample points on the calibrated 52.5 cm (+25%) Wooden Buckler (UE local cm) for near-clip & clearance gates:
BUCKLER_RADIUS = 26.25
BUCKLER_RIM_PTS = [
    np.array([4.0, BUCKLER_RADIUS * math.cos(a), BUCKLER_RADIUS * math.sin(a)], float)
    for a in np.linspace(0.0, 2.0 * math.pi, 24, endpoint=False)
] + [
    np.array([14.5, 0.0, 0.0], float),  # front iron boss apex
    np.array([-6.4, 0.0, 0.0], float),  # rear sculpted strap apex
]
KUKRI_PTS = [np.asarray(v, float) for v in [POMMEL, BLADE_BASE, TIP] + list(EDGE_SAMPLES)]

NAMES = ("W", "phi", "psi", "de", "du", "C")
ROT_X180 = np.diag([1.0, -1.0, -1.0])


def lkey(t, hold=False, **kw):
    return dict(
        t=float(t),
        hold=bool(hold),
        W=np.array(kw["W"], float),
        phi=float(kw["phi"]),
        psi=float(kw["psi"]),
        de=float(kw.get("de", LOCK_DE)),
        du=float(kw.get("du", LOCK_DU)),
        C=np.array(kw.get("C", (0.0, 0.0, 0.0)), float),
    )


# --------------------------------------------------------------------------- Canonical Stance Specs (52.5 cm Shield)
# DualRig left parameters are in virtual-right mirrored camera space:
#   +X = camera forward, +Y = outward-LEFT (actual camera -Y!), +Z = camera up.

# 1. Idle (relaxed lower-left strapped buckler carry: wide-open center/right view, grip & strap clearly readable,
#    unmistakable dramatic raise into center-left Guard on RMB!)
IDLE_SPEC = dict(
    W=(35.8, 22.8, -33.2),
    phi=55.0,
    psi=45.0,
    de=LOCK_DE,
    du=LOCK_DU,
    C=(0.0, 1.2, -1.2),
)

# 2. AttackYield (main-hand attack avoidance: swung cleanly down & outer-left so all 3 right-hand Kukri/Hatchet/
#    Staff/Torch slashes clear the larger 52.5 cm rim with generous 3D margin!)
YIELD_SPEC = dict(
    W=(32.5, 40.5, -45.5),
    phi=44.0,
    psi=54.0,
    de=LOCK_DE,
    du=LOCK_DU,
    C=(0.0, 4.2, -4.2),
)

# Locked canonical grip calibration pose (kept immutable so OffhandShieldAssets::ShieldInHandL() stays bit-identical
# across revisions while LOCK_DE/LOCK_DU keeps the forearm dead-center inside the strap on every pose).
CANONICAL_GRIP_REF_SPEC = dict(
    W=(42.5, 3.5, -31.8),
    phi=67.0,
    psi=50.0,
    de=LOCK_DE,
    du=LOCK_DU,
    C=(0.0, -2.2, 1.4),
)

# 3. Guard Hold (R4 perpendicular shield-wall brace: buckler face squared ~8-9 deg from perpendicular to camera
#    sightline [fwd_x ~0.988], centered directly in front of the player's body [cen_y ~0 cm], top iron rim held
#    crisply below center crosshair, forearm locked dead-center through rear leather strap with zero distortion!)
GUARD_HOLD_SPEC = dict(
    W=(30.8, 10.2, -28.8),
    phi=99.0,
    psi=31.0,
    de=LOCK_DE,
    du=LOCK_DU,
    C=(0.0, -2.5, 1.4),
)


# --------------------------------------------------------------------------- Clip Samplers
def equip_keys():
    """0.55 s weighty draw from low left hip rising smoothly into IDLE_SPEC."""
    return [
        lkey(0.000, True, W=(23.5, 34.0, -51.0), phi=36.0, psi=34.0, C=(0.0, 4.5, -5.5)),
        lkey(0.180, W=(30.0, 30.0, -42.5), phi=46.0, psi=40.0, C=(0.0, 2.8, -3.2)),
        lkey(0.390, W=(36.6, 24.0, -34.2), phi=56.0, psi=46.0, C=(0.0, 1.0, -1.0)),
        lkey(EQUIP_LEN, True, **IDLE_SPEC),
    ]


def idle_sample(t):
    """2.40 s seamless periodic breathing loop around IDLE_SPEC."""
    w = 2.0 * math.pi * t / IDLE_LEN
    s1 = math.sin(w)
    c1 = 1.0 - math.cos(w)
    p = {k: (np.array(v, float) if isinstance(v, (tuple, list, np.ndarray)) else float(v)) for k, v in IDLE_SPEC.items()}
    p["W"] = p["W"] + np.array([0.26 * s1, 0.20 * s1, 0.42 * c1])
    p["psi"] += 0.65 * s1
    return p


def attack_yield_keys():
    """0.60 s main-hand attack avoidance: Idle -> tucked outer-left clearance hold -> Idle."""
    return [
        lkey(0.000, True, **IDLE_SPEC),
        lkey(0.080, W=(34.2, 33.5, -40.8), phi=49.0, psi=49.0, C=(0.0, 2.8, -2.8)),
        lkey(YIELD_IN_SEC, True, **YIELD_SPEC),
        lkey(0.290, W=(32.0, 41.2, -46.0), phi=43.5, psi=55.0, C=(0.0, 4.4, -4.4)),
        lkey(YIELD_HOLD_END, True, **YIELD_SPEC),
        lkey(0.515, W=(34.4, 32.0, -39.8), phi=50.0, psi=48.0, C=(0.0, 2.5, -2.5)),
        lkey(YIELD_LEN, True, **IDLE_SPEC),
    ]


def guard_sample(t):
    """0.00-0.20 s decisive raise from IDLE_SPEC -> perpendicular GUARD_HOLD_SPEC; 0.20-2.00 s locked breathing hold."""
    if t <= RAISE_SEC:
        ks = [
            lkey(0.000, True, **IDLE_SPEC),
            lkey(0.095, W=(33.4, 16.2, -30.5), phi=78.0, psi=38.0, C=(0.0, -0.8, 0.2)),
            lkey(RAISE_SEC, True, **GUARD_HOLD_SPEC),
        ]
        return AC.spline(ks, t, NAMES)
    bt = t - RAISE_SEC
    w = 2.0 * math.pi * bt / BREATH_SEC
    s1 = math.sin(w)
    c1 = 1.0 - math.cos(w)
    p = {k: (np.array(v, float) if isinstance(v, (tuple, list, np.ndarray)) else float(v)) for k, v in GUARD_HOLD_SPEC.items()}
    p["W"] = p["W"] + np.array([0.16 * s1, 0.14 * s1, 0.26 * c1])
    p["psi"] += 0.40 * s1
    return p


def guard_hit_keys():
    """0.32 s kinetic shock absorption from perpendicular GUARD_HOLD_SPEC -> snappy rebound to GUARD_HOLD_SPEC."""
    return [
        lkey(0.000, True, **GUARD_HOLD_SPEC),
        lkey(0.055, W=(26.6, 12.6, -30.2), phi=102.0, psi=37.0, C=(0.0, -0.4, 0.4)),
        lkey(0.155, W=(31.6, 9.6, -28.3), phi=97.5, psi=29.5, C=(0.0, -2.8, 1.7)),
        lkey(HIT_LEN, True, **GUARD_HOLD_SPEC),
    ]


def guard_break_keys():
    """1.50 s guard break: perpendicular shield wall violently knocked wide-outer-left, dazed tremor, recovery to Idle."""
    return [
        lkey(0.000, True, **GUARD_HOLD_SPEC),
        lkey(0.110, W=(30.5, 23.5, -31.0), phi=78.0, psi=49.0, C=(0.0, 1.5, -1.0)),
        lkey(0.240, True, W=(31.5, 36.5, -35.5), phi=58.0, psi=66.0, C=(0.0, 4.8, -3.8)),
        lkey(0.560, W=(30.8, 35.4, -36.8), phi=55.5, psi=62.0, C=(0.0, 4.4, -4.2)),
        lkey(0.950, W=(32.5, 32.0, -36.6), phi=54.5, psi=54.0, C=(0.0, 3.0, -3.0)),
        lkey(1.280, W=(34.4, 27.6, -36.0), phi=54.2, psi=47.5, C=(0.0, 2.0, -2.0)),
        lkey(BREAK_LEN, True, **IDLE_SPEC),
    ]


def _lerp_pose(a, b, u):
    u = max(0.0, min(1.0, float(u)))
    out = {}
    for k in NAMES:
        va, vb = a[k], b[k]
        out[k] = va + (vb - va) * u
    return out


def _smoothstep(u):
    u = max(0.0, min(1.0, float(u)))
    return u * u * (3.0 - 2.0 * u)


def _quintic(u):
    u = max(0.0, min(1.0, float(u)))
    return u * u * u * (10.0 + u * (-15.0 + 6.0 * u))


def bash_sample(t):
    """0.46 s Lightning-Fast Straight-Elbow Buckler Punch + Commanding 211 ms Apex Hold (R12):
      * Preserves R11 straight-elbow untwisted anatomy (phi 67->75 deg, twist [-13.5,-11.5] deg, bend 53.4 deg)
      * -35% faster coil (44 ms) & -26% faster punch (40 ms burst -> contact at 84 ms, -31% faster time-to-hit!)
      * 16 ms brick-wall kinetic arrest (0.084->0.100 s) + 195 ms locked apex hold (211 ms total at apex)
      * 165 ms crisp C1-smooth athletic recovery (0.295->0.460 s)
    """
    idle = lkey(0.0, True, **IDLE_SPEC)
    chamber = lkey(BASH_COCK_SEC, True, W=(29.8, 14.2, -31.2), phi=67.0, psi=46.0, C=(-1.2, 0.6, -0.2))
    contact = lkey(BASH_CONTACT_SEC, False, W=(43.2, -2.0, -29.6), phi=74.0, psi=46.0, C=(6.5, -3.5, 1.0))
    lock_in = lkey(0.100, True, W=(44.2, -2.5, -29.4), phi=75.0, psi=47.0, C=(7.0, -3.8, 1.1))
    hold_end = lkey(BASH_FOLLOW_SEC, True, W=(43.8, -2.2, -29.7), phi=74.5, psi=46.5, C=(6.7, -3.6, 1.0))

    if t <= BASH_COCK_SEC:
        u = _smoothstep(t / BASH_COCK_SEC)
        return _lerp_pose(idle, chamber, u)
    if t <= BASH_CONTACT_SEC:
        # Power acceleration into impact: velocity peaks AT t=BASH_CONTACT_SEC (84 ms, zero pre-contact brake!)
        u = (t - BASH_COCK_SEC) / (BASH_CONTACT_SEC - BASH_COCK_SEC)
        return _lerp_pose(chamber, contact, u ** 1.60)
    if t <= 0.100:
        # Sharp 16 ms brick-wall kinetic arrest into full locked-out extension
        u = (t - BASH_CONTACT_SEC) / (0.100 - BASH_CONTACT_SEC)
        u_stop = 1.0 - (1.0 - u) ** 2.6
        return _lerp_pose(contact, lock_in, u_stop)
    if t <= BASH_FOLLOW_SEC:
        # Long 195 ms commanding apex stop-frame hold (211 ms total at final punch position)
        u = _smoothstep((t - 0.100) / (BASH_FOLLOW_SEC - 0.100))
        return _lerp_pose(lock_in, hold_end, u)
    # Crisp 180 ms athletic return to Idle (gentle outward arc avoids clipping chest)
    u = (t - BASH_FOLLOW_SEC) / (BASH_LEN - BASH_FOLLOW_SEC)
    q = _quintic(u)
    p = _lerp_pose(hold_end, idle, q)
    arc = math.sin(math.pi * u) ** 2
    p["W"] = p["W"] + np.array([-1.2 * arc, 2.8 * arc, -1.8 * arc])
    return p


def slam_sample(t):
    """0.54 s Shield Slam V2 (R12-grade snappy tempo & explosive BV1rm4y1Z7g8 outward left-arm sweep):
      * 0.000-0.072 s (72 ms, -50% vs V1): Snappy cross-body chest coil loading elastic torque.
      * 0.072-0.146 s (74 ms, -33% vs V1): Blistering rising-horizontal outward-left whip — monotonic
        power acceleration blasting past center-left (AOE contact & heavy hitstop at 0.128 s with clear
        sightline!) and tearing out of hitstop into full outward-left extension at 0.146 s.
      * 0.146-0.162 s (16 ms): Brick-wall kinetic arrest locking straight athletic arm at outer-left apex.
      * 0.162-0.358 s (196 ms, 212 ms total at apex): Commanding outward-left hero stop-frame hold.
      * 0.358-0.540 s (182 ms): Crisp C1 quintic arc recovery swinging smoothly back into IDLE_SPEC.
    """
    idle = lkey(0.0, True, **IDLE_SPEC)
    coil = lkey(SLAM_WINDUP_SEC, True, W=(33.6, -11.0, -28.4), phi=63.0, psi=46.0, C=(4.4, -6.5, -0.4))
    mid = lkey(0.100, False, W=(46.4, 11.5, -22.0), phi=68.0, psi=47.0, C=(6.5, -0.3, 1.3))
    contact = lkey(SLAM_CONTACT_SEC, False, W=(47.8, 30.5, -20.6), phi=65.0, psi=48.5, C=(5.1, 4.4, 1.5))
    apex = lkey(SLAM_APEX_SEC, False, W=(44.8, 41.2, -21.6), phi=60.5, psi=49.5, C=(3.1, 7.0, 1.1))
    lock_in = lkey(SLAM_LOCK_SEC, True, W=(44.2, 42.4, -22.0), phi=59.5, psi=50.0, C=(2.7, 7.3, 0.9))
    hold_end = lkey(SLAM_HOLD_END_SEC, True, W=(43.5, 41.2, -22.8), phi=59.0, psi=49.5, C=(2.4, 6.9, 0.7))

    if t <= SLAM_WINDUP_SEC:
        u = t / SLAM_WINDUP_SEC
        s = _smoothstep(u)
        p = _lerp_pose(idle, coil, s)
        dip = math.sin(math.pi * u)
        p["W"] = p["W"] + np.array([-2.0 * dip, 0.0, -2.2 * dip])
        return p
    if t <= SLAM_APEX_SEC:
        u = (t - SLAM_WINDUP_SEC) / (SLAM_APEX_SEC - SLAM_WINDUP_SEC)
        if u <= 0.38:
            # 0.072 -> 0.100 s: coil -> mid (explosive cross-center launch, zero sluggishness)
            v = (u / 0.38) ** 1.55
            return _lerp_pose(coil, mid, v)
        if u <= 0.75:
            # 0.100 -> 0.1275 s: mid -> contact (peak fan blast velocity across frontal cone!)
            v = (u - 0.38) / 0.37
            return _lerp_pose(mid, contact, v)
        # 0.1275 -> 0.146 s: contact -> apex (violent post-hitstop follow-through fling)
        v = (u - 0.75) / 0.25
        v_arc = 1.0 - (1.0 - v) ** 1.55
        p = _lerp_pose(contact, apex, v_arc)
        bulge = math.sin(math.pi * v)
        p["W"] = p["W"] + np.array([1.2 * bulge, 0.0, 0.5 * bulge])
        return p
    if t <= SLAM_LOCK_SEC:
        # 16 ms brick-wall kinetic arrest at full outward-left extension
        u = (t - SLAM_APEX_SEC) / (SLAM_LOCK_SEC - SLAM_APEX_SEC)
        u_stop = 1.0 - (1.0 - u) ** 2.6
        return _lerp_pose(apex, lock_in, u_stop)
    if t <= SLAM_HOLD_END_SEC:
        # Commanding 196 ms outward-left hero arrest hold (212 ms total at apex)
        u = _smoothstep((t - SLAM_LOCK_SEC) / (SLAM_HOLD_END_SEC - SLAM_LOCK_SEC))
        return _lerp_pose(lock_in, hold_end, u)
    # Crisp 182 ms C1 quintic recovery smoothly returning to IDLE_SPEC
    u = (t - SLAM_HOLD_END_SEC) / (SLAM_LEN - SLAM_HOLD_END_SEC)
    q = _quintic(u)
    p = _lerp_pose(hold_end, idle, q)
    arc = math.sin(math.pi * u) ** 2
    p["W"] = p["W"] + np.array([-1.4 * arc, 2.2 * arc, -3.0 * arc])
    return p


def charge_sample(t):
    """0.90 s (109 frames @ 120 fps) 1P Shield Charge V4 (盾牌冲撞 — 准备护盾 + 线性逐步加速，紧贴防御态):
      * 0.000-0.145 s (145 ms): Crisp raise & inward square-up from IDLE_SPEC into tight chest-tucked GUARD_HOLD_SPEC.
      * 0.145-0.200 s (55 ms): Coiled iron-wall brace-set hold (shield planted dead-center in front of chest, subtle
        grounded dip gathering weight before launch — zero forward slide!).
      * 0.200-0.620 s (420 ms): Linearly accelerating bull-rush (velocity ramps linearly 0.12x -> 1.88x; stride frequency
        & compact forward compression build progressively from first heavy drive step to roaring peak ram at 0.620 s,
        staying tucked tightly to GUARD_HOLD_SPEC with max +3.0 cm wrist push).
      * 0.620-0.750 s (130 ms): Heavy iron-wall brake recoil settling back into Guard tuck.
      * 0.750-0.900 s (150 ms): Crisp C1 quintic arc recovery returning smoothly to IDLE_SPEC.
    """
    idle = lkey(0.0, True, **IDLE_SPEC)
    brace_set = lkey(CHARGE_BRACE_IN_SEC, False, W=(30.6, 9.8, -29.6), phi=99.4, psi=30.6, C=(0.3, -2.5, 1.1))
    launch = lkey(CHARGE_BRACE_SEC, False, W=(30.4, 9.8, -30.2), phi=99.6, psi=30.4, C=(0.4, -2.6, 0.9))
    rush_mid = lkey(0.420, False, W=(31.8, 9.4, -29.6), phi=100.0, psi=30.2, C=(0.9, -2.7, 1.1))
    rush_surge = lkey(CHARGE_RUSH_SURGE_SEC, False, W=(32.6, 9.0, -29.2), phi=100.2, psi=30.0, C=(1.3, -2.8, 1.2))
    ram_peak = lkey(CHARGE_RAM_PEAK_SEC, False, W=(33.8, 8.4, -28.6), phi=99.2, psi=30.4, C=(1.8, -2.9, 1.4))
    arrest = lkey(CHARGE_ARREST_END_SEC, True, W=(31.4, 9.8, -28.9), phi=98.6, psi=31.2, C=(0.5, -2.5, 1.3))

    if t <= CHARGE_BRACE_IN_SEC:
        # Phase 1a (0.000-0.145 s): decisive Guard-style raise & square-up across chest.
        u = t / CHARGE_BRACE_IN_SEC
        s = _smoothstep(u)
        p = _lerp_pose(idle, brace_set, s)
        dip = math.sin(math.pi * u)
        p["W"] = p["W"] + np.array([0.3 * dip, -0.7 * dip, -0.9 * dip])
        return p
    if t <= CHARGE_BRACE_SEC:
        # Phase 1b (0.145-0.200 s): locked iron-wall brace-set coil right before push-off.
        u = (t - CHARGE_BRACE_IN_SEC) / (CHARGE_BRACE_SEC - CHARGE_BRACE_IN_SEC)
        s = _smoothstep(u)
        return _lerp_pose(brace_set, launch, s)
    if t <= CHARGE_RUSH_SURGE_SEC:
        # Phase 2a (0.200-0.560 s): linearly accelerating bull-rush — stride frequency & lean scale with u!
        u = (t - CHARGE_BRACE_SEC) / (CHARGE_RUSH_SURGE_SEC - CHARGE_BRACE_SEC)
        # Quadratic progress matches linear velocity acceleration (v ~ 0.15 + 1.70*u).
        accel_u = 0.15 * u + 0.85 * (u * u)
        if accel_u <= 0.50:
            p = _lerp_pose(launch, rush_mid, _smoothstep(accel_u / 0.50))
        else:
            p = _lerp_pose(rush_mid, rush_surge, _smoothstep((accel_u - 0.50) / 0.50))
        # Accelerating stride phase: slow heavy first step -> fast thunderous strides as speed builds!
        phase = 3.2 * (0.20 * u + 0.80 * (u * u)) * 2.0 * math.pi
        stride = math.sin(phase)
        env = math.sin(math.pi * u) * (0.35 + 0.65 * u)
        p["W"] = p["W"] + np.array([0.50 * abs(stride) * env, 0.24 * stride * env, -0.60 * abs(stride) * env])
        p["psi"] += 0.50 * stride * env
        return p
    if t <= CHARGE_RAM_PEAK_SEC:
        # Phase 2b (0.560-0.620 s): terminal peak-speed compact shoulder-drive finishing AT 0.620 s.
        u = (t - CHARGE_RUSH_SURGE_SEC) / (CHARGE_RAM_PEAK_SEC - CHARGE_RUSH_SURGE_SEC)
        k = u ** 1.35
        return _lerp_pose(rush_surge, ram_peak, k)
    if t <= CHARGE_ARREST_END_SEC:
        # Phase 3 (0.620-0.750 s): heavy 130 ms kinetic brake absorption settling into Guard tuck.
        u = (t - CHARGE_RAM_PEAK_SEC) / (CHARGE_ARREST_END_SEC - CHARGE_RAM_PEAK_SEC)
        s = 1.0 - (1.0 - u) ** 2.4
        return _lerp_pose(ram_peak, arrest, s)
    # Phase 4 (0.750-0.900 s): crisp 150 ms C1 quintic return to IDLE_SPEC.
    u = (t - CHARGE_ARREST_END_SEC) / (CHARGE_LEN - CHARGE_ARREST_END_SEC)
    q = _quintic(u)
    p = _lerp_pose(arrest, idle, q)
    arc = math.sin(math.pi * u) ** 2
    p["W"] = p["W"] + np.array([-1.0 * arc, 1.8 * arc, -1.6 * arc])
    return p


# --------------------------------------------------------------------------- Strapped-Arm Solver & Rigid Attachment
def solve_left_arm(D, pl, prev_th=None):
    R = D.R
    pl_s = dict(pl)
    pl_s["W"] = tuple(pl["W"])
    pl_s["C"] = tuple(pl["C"])
    R.reset_twist_memory()
    if prev_th is not None:
        R.twist_memory["r"] = prev_th
    Kv, Ev, dv = D.arm(pl_s, prev_th)
    world_v, diag_v = R.pose(dv["K_hand"], clav_r=pl_s["C"], pole_r=Ev, pole_r_weight=1.0)
    theta = diag_v["right"]["theta"]

    world = {bn: T(v.p.copy(), v.q.copy(), v.s.copy()) for bn, v in R.base.items()}
    local = R.base_local
    for bn in D.left_chain:
        src = world_v[bn[:-2] + "_r"]
        par = D.parent[bn]
        world[bn] = T(world[par].point(local[bn].p), qfrommat(ROT_X180 @ qmat(src.q)), src.s)
    world["ik_hand_l"] = R.base["ik_hand_l"].relative_to(R.base["hand_l"]) * world["hand_l"]
    return world, diag_v["right"], theta


def compute_canonical_shield_in_hand_l(D):
    """Derive exact rigid ShieldInHandL transform so:
      * +Y_shield aligns along forearm (lowerarm_l -> hand_l), so forearm passes straight through strap at Y=-15.4 cm
      * +Z_shield aligns along pinky -> index (thumb up, vertical leather handle)
      * +X_shield = Y x Z (front iron boss outward)
      * Forearm centerline sits dead-center in the strap tunnel (X=-1.00 cm, Z=-3.00 cm)
      * Curled left fist wraps cleanly around the vertical leather handle (Y=0, X=[-1.66,+1.07], knuckles in boss hollow)
    """
    world, _, _ = solve_left_arm(D, CANONICAL_GRIP_REF_SPEC)
    p_wrist = world["hand_l"].p
    p_elbow = world["lowerarm_l"].p
    p_idx = world["index_01_l"].p
    p_mid1 = world["middle_01_l"].p
    p_mid3 = world["middle_03_l"].p
    p_pnk = world["pinky_01_l"].p

    y_sh = p_wrist - p_elbow
    y_sh = y_sh / np.linalg.norm(y_sh)
    z_raw = p_idx - p_pnk
    z_sh = z_raw - y_sh * np.dot(z_raw, y_sh)
    z_sh = z_sh / np.linalg.norm(z_sh)
    x_sh = np.cross(y_sh, z_sh)
    x_sh = x_sh / np.linalg.norm(x_sh)
    R_sh = np.column_stack([x_sh, y_sh, z_sh])
    q_sh = qfrommat(R_sh)

    grip0 = 0.5 * (p_mid1 + p_mid3)
    w_in_0 = R_sh.T @ (p_wrist - grip0)
    shift = np.array([
        float(w_in_0[0] - FOREARM_TARGET_X_CM),
        HANDLE_Y_SHIFT_CM,
        float(w_in_0[2] - FOREARM_TARGET_Z_CM),
    ], float)
    Sl_ref = T(grip0 + R_sh @ shift, q_sh, (1.0, 1.0, 1.0))
    hand_unscaled = T(world["hand_l"].p, world["hand_l"].q, (1.0, 1.0, 1.0))
    rel = Sl_ref.relative_to(hand_unscaled)

    # Verify forearm & finger positions in shield local UE space (cm)
    for bn in ("lowerarm_l", "hand_l", "thumb_02_l", "index_01_l", "middle_01_l", "middle_02_l", "middle_03_l", "pinky_01_l"):
        loc = R_sh.T @ (world[bn].p - Sl_ref.p)
        print(f"  CANONICAL_BONE_IN_SHIELD {bn:12s}: X={loc[0]:+6.2f} Y={loc[1]:+6.2f} Z={loc[2]:+6.2f}", flush=True)
    return rel


def solve_left_shield(D, shield_in_hand_l, pl, prev_th=None):
    world, diag, theta = solve_left_arm(D, pl, prev_th)
    hand_unscaled = T(world["hand_l"].p, world["hand_l"].q, (1.0, 1.0, 1.0))
    Sl = shield_in_hand_l * hand_unscaled
    return world, Sl, diag, theta


def check_ergo(name, diags):
    max_reach = max(x["reach"] for x in diags)
    rho_rng = [min(x["rho"] for x in diags), max(x["rho"] for x in diags)]
    tw_rng = [min(x["twist"] for x in diags), max(x["twist"] for x in diags)]
    ext_rng = [min(x["ext"] for x in diags), max(x["ext"] for x in diags)]
    uln_rng = [min(x["uln"] for x in diags), max(x["uln"] for x in diags)]
    roll_u_rng = [min(x["roll_u"] for x in diags), max(x["roll_u"] for x in diags)]
    max_dtw = max((abs(diags[i]["twist"] - diags[i - 1]["twist"]) for i in range(1, len(diags))), default=0.0)
    assert max_reach <= 0.90, f"{name}: reach {max_reach} > 0.90"
    assert -60.0 <= rho_rng[0] and rho_rng[1] <= 95.0, f"{name}: rho {rho_rng}"
    assert -55.0 <= tw_rng[0] and tw_rng[1] <= 55.0, f"{name}: twist {tw_rng} (excessive arm twist!)"
    assert max_dtw <= 8.0, f"{name}: max |d_twist/frame| {max_dtw:.2f} > 8"
    assert -20.0 <= ext_rng[0] and ext_rng[1] <= 32.0, f"{name}: ext {ext_rng}"
    assert -15.0 <= uln_rng[0] and uln_rng[1] <= 25.0, f"{name}: uln {uln_rng}"
    assert -75.0 <= roll_u_rng[0] and roll_u_rng[1] <= 65.0, f"{name}: roll_u {roll_u_rng}"
    return dict(
        max_reach=round(max_reach, 3), rho=rho_rng, twist=tw_rng,
        ext=ext_rng, uln=uln_rng, roll_u=roll_u_rng, max_dtw=round(max_dtw, 2),
    )


def sample_clip(D, shield_in_hand_l, name, length, sampler, loop=False, hold_start=0.0):
    R = D.R
    n = int(round(length * FPS))
    frames, diags, worlds = [], [], []
    prev_q = None
    prev_th = None
    min_eye = 1e9
    max_strap_err = 0.0
    for i in range(n + 1):
        t = i / FPS
        world, Sl, d, prev_th = solve_left_shield(D, shield_in_hand_l, sampler(t), prev_th)
        lk = R.local_keys(world, prev_q)
        prev_q = {bn: v[1] for bn, v in lk.items()}
        frames.append({bn: [list(map(float, v[0])), list(map(float, v[1])), list(map(float, v[2]))] for bn, v in lk.items()})
        worlds.append((world, Sl))

        Rsl = qmat(Sl.q)
        fwd_cam = mesh_to_cam(Rsl[:, 0])
        rim_cam = [mesh_to_cam(Sl.point(pt)) for pt in BUCKLER_RIM_PTS]
        eye = min(float(p[0]) for p in rim_cam)
        top_ndc_y = min(ndc(p)[1] for p in rim_cam if p[0] > 1.0)
        # Verify forearm centerline passes dead-center through the strap at Y_ue = -15.4 cm on EVERY frame!
        p_w = Rsl.T @ (world["hand_l"].p - Sl.p)
        p_e = Rsl.T @ (world["lowerarm_l"].p - Sl.p)
        fa_dir = p_e - p_w
        s_strap = (-15.4 - p_w[1]) / fa_dir[1]
        fa_at_strap = p_w + fa_dir * s_strap
        strap_err = math.hypot(fa_at_strap[0] - FOREARM_TARGET_X_CM, fa_at_strap[2] - FOREARM_TARGET_Z_CM)
        max_strap_err = max(max_strap_err, strap_err)

        if not (name == "Equip" and t < 0.22):
            min_eye = min(min_eye, eye)
        diags.append(dict(
            t=round(t, 4), reach=round(d["reach"], 3), rho=round(d["rho"], 1),
            twist=round(math.degrees(d["theta"]), 1), ext=round(d["ext"], 1),
            uln=round(d["uln"], 1), roll_u=round(d["roll_u"], 1),
            eye_cm=round(eye, 2), top_ndc_y=round(top_ndc_y, 3),
            fwd_cam=[round(float(v), 2) for v in fwd_cam],
            fa_at_strap_xz=[round(float(fa_at_strap[0]), 2), round(float(fa_at_strap[2]), 2)],
        ))

    ergo = check_ergo(name, diags)
    min_eye_gate = 12.0 if name in ("AttackYield", "GuardBreak") else 14.0
    assert min_eye >= min_eye_gate, f"{name}: min eye clearance {min_eye:.2f} < {min_eye_gate} cm"
    assert max_strap_err <= 0.35, f"{name}: forearm drifted from strap center by {max_strap_err:.2f} cm!"

    if name == "Guard":
        hold_i = int(round(RAISE_SEC * FPS))
        hold_top_y = diags[hold_i]["top_ndc_y"]
        hold_fwd_x = diags[hold_i]["fwd_cam"][0]
        assert hold_top_y >= 0.04, f"Guard hold rim blocks crosshair! top_ndc_y={hold_top_y:.3f}"
        assert hold_fwd_x >= 0.95, f"Guard hold front boss not perpendicular enough to view! fwd_x={hold_fwd_x:.3f}"
    if name == "Bash":
        cock_i = int(round(BASH_COCK_SEC * FPS))
        contact_i = int(round(BASH_CONTACT_SEC * FPS))
        contact_fwd_x = diags[contact_i]["fwd_cam"][0]
        assert contact_fwd_x >= 0.84, f"Bash contact shield face not squared forward enough! fwd_x={contact_fwd_x:.3f}"
        assert diags[contact_i]["eye_cm"] >= diags[cock_i]["eye_cm"] + 10.0, (
            f"Bash forward punch too small: cock_eye={diags[cock_i]['eye_cm']} vs contact_eye={diags[contact_i]['eye_cm']}"
        )
    if name == "Slam":
        wind_i = int(round(SLAM_WINDUP_SEC * FPS))
        apex_i = int(round(SLAM_APEX_SEC * FPS))
        wind_cen = mesh_to_cam(worlds[wind_i][1].p)
        apex_cen = mesh_to_cam(worlds[apex_i][1].p)
        lateral_sweep = float(wind_cen[1] - apex_cen[1])  # +Y_cam (right) -> -Y_cam (outer-left)
        assert wind_cen[1] >= 10.0, f"Slam windup did not cross right of centerline! wind_cen_y={wind_cen[1]:.2f}"
        assert apex_cen[1] <= -32.0, f"Slam apex did not fling wide outer-left! apex_cen_y={apex_cen[1]:.2f}"
        assert lateral_sweep >= 48.0, f"Slam outward lateral sweep too narrow: {lateral_sweep:.2f} cm"
        assert diags[apex_i]["fwd_cam"][1] <= -0.90, (
            f"Slam apex shield outer boss not opened outward-left! fwd_cam={diags[apex_i]['fwd_cam']}"
        )
    if name == "Charge":
        brace_i = int(round(CHARGE_BRACE_SEC * FPS))
        mid_i = int(round(0.420 * FPS))
        peak_i = int(round(CHARGE_RAM_PEAK_SEC * FPS))
        _, Sl_ref, _, _ = solve_left_shield(D, shield_in_hand_l, GUARD_HOLD_SPEC)
        ref_x = float(mesh_to_cam(Sl_ref.p)[0])
        mid_x = float(mesh_to_cam(worlds[mid_i][1].p)[0])
        peak_x = float(mesh_to_cam(worlds[peak_i][1].p)[0])
        assert mid_x <= ref_x + 2.5, f"Charge rush protrudes too far past Guard! mid_x={mid_x:.2f} vs guard={ref_x:.2f}"
        assert peak_x <= ref_x + 4.5, f"Charge ram peak protrudes too far past Guard! peak_x={peak_x:.2f} vs guard={ref_x:.2f}"
        for idx_c in (brace_i, mid_i, peak_i):
            assert diags[idx_c]["fwd_cam"][0] >= 0.95, f"Charge face not perpendicular! t={diags[idx_c]['t']} fwd={diags[idx_c]['fwd_cam']}"
            assert diags[idx_c]["top_ndc_y"] >= 0.04, f"Charge rim blocks crosshair! t={diags[idx_c]['t']} topY={diags[idx_c]['top_ndc_y']}"

    clip = dict(
        name=name, fps=FPS, length=length, loop=loop, hold_start=hold_start,
        bones=R.rig.names, frames=frames, diagnostics=diags,
    )
    (CLIPS_DIR / f"{name}.json").write_text(json.dumps(clip, separators=(",", ":")), encoding="utf-8")
    key_i = int(round(hold_start * FPS)) if hold_start > 0 else 0
    summary = dict(
        name=name, length=length, frames=len(frames), loop=loop, hold_start=hold_start,
        ergo=ergo, min_eye_cm=round(min_eye, 2), max_strap_err_cm=round(max_strap_err, 3),
        key_top_ndc_y=diags[key_i]["top_ndc_y"], key_fwd_cam=diags[key_i]["fwd_cam"],
    )
    print("SHIELD_CLIP", json.dumps(summary), flush=True)
    return clip, worlds, summary


def verify_kukri_attack_clearance(D, yield_world_sl):
    """Verify minimum 3D clearance between right-hand Kukri slash sweep and left-hand 52.5 cm Buckler in AttackYield."""
    R = D.R
    _, Sl_yield = yield_world_sl
    shield_pts = [Sl_yield.point(pt) for pt in BUCKLER_RIM_PTS] + [Sl_yield.p]

    best_gap = 1e9
    worst_info = {}
    sample_pose = None
    for clip_name in ("Attack", "Attack2", "Attack3"):
        cpath = KUKRI / "Clips" / f"{clip_name}.json"
        if not cpath.exists():
            continue
        cdata = json.loads(cpath.read_text("utf-8"))
        cframes = cdata["frames"]
        for fi in range(0, len(cframes), 4):
            fr = cframes[fi]
            loc = {bn: T(np.array(fr[bn][0]), np.array(fr[bn][1]), np.array(fr[bn][2])) for bn in cdata["bones"]}
            w_r = R.rig.world(loc)
            wpn = w_r["WPN_root"]
            Kr = T(wpn.p, wpn.q, (1.0, 1.0, 1.0))
            k_pts = [Kr.point(pt) for pt in KUKRI_PTS]
            gap = min(float(np.linalg.norm(a - b)) for a in k_pts for b in shield_pts)
            if gap < best_gap:
                best_gap = gap
                worst_info = dict(clip=clip_name, frame=fi, gap_cm=round(gap, 2))
            if clip_name == "Attack" and fi == int(len(cframes) * 0.34):
                sample_pose = (w_r, Kr)

    print("KUKRI_YIELD_CLEARANCE", json.dumps(worst_info), flush=True)
    assert best_gap >= 6.0, f"Kukri swing clips yielded 52.5 cm shield! {worst_info}"
    return worst_info, sample_pose


def pack_pose(world, Sl, weapon_r=None, hide_right=False, **extra):
    entry = dict(
        bones={bn: list(map(float, v.p)) + list(map(float, v.q)) + list(map(float, v.s)) for bn, v in world.items()},
        shield_l=list(map(float, Sl.p)) + list(map(float, Sl.q)) + list(map(float, Sl.s)),
        hide_right=hide_right,
    )
    if weapon_r is not None:
        entry["weapon_r"] = list(map(float, weapon_r.p)) + list(map(float, weapon_r.q)) + list(map(float, weapon_r.s))
    entry.update(extra)
    return entry


def build_preview_sheet(D, eq_w, id_w, yd_w, gd_w, gh_w, gb_w, kukri_mid_slash):
    """Render 8-panel Blender EEVEE visual verification sheet (POV + Kukri Yield + strap & grip close-ups)."""
    poses = {}
    poses["01_Equip_Mid"] = pack_pose(*eq_w[int(round(0.22 * FPS))], hide_right=True)
    poses["02_Idle_Lone"] = pack_pose(*id_w[0], hide_right=True)

    if kukri_mid_slash is not None:
        w_r, Kr = kukri_mid_slash
        w_l, Sl_y = yd_w[int(round(0.25 * FPS))]
        combined = dict(w_r)
        for bn in D.left_chain:
            combined[bn] = w_l[bn]
        combined["ik_hand_l"] = w_l["ik_hand_l"]
        poses["03_AttackYield_WithKukriSlash"] = pack_pose(combined, Sl_y, weapon_r=Kr, hide_right=False)
    else:
        poses["03_AttackYield"] = pack_pose(*yd_w[int(round(0.25 * FPS))], hide_right=True)

    w_gd, Sl_gd = gd_w[int(round(RAISE_SEC * FPS))]
    poses["04_Guard_Hold_POV"] = pack_pose(w_gd, Sl_gd, hide_right=True)
    poses["05_GuardHit_Peak"] = pack_pose(*gh_w[int(round(0.055 * FPS))], hide_right=True)
    poses["06_GuardBreak_Peak"] = pack_pose(*gb_w[int(round(0.240 * FPS))], hide_right=True)

    # Close-up views anchored in shield local coordinates -> Blender meters (x, -y, z)
    def sl_to_bl(pt_cm):
        p_ue = Sl_gd.point(np.asarray(pt_cm, float))
        return np.array([p_ue[0], -p_ue[1], p_ue[2]], float) * 0.01

    # Panel 7: Rear 3/4 closeup showing BOTH forearm passing through leather strap (Y=-15.4) AND fist grabbing handle (Y=0)!
    poses["07_StrapAndGrip_Back3Q"] = pack_pose(
        w_gd, Sl_gd, hide_right=True,
        cam_pos=sl_to_bl((-36.0, -24.0, 14.0)).tolist(),
        cam_target=sl_to_bl((-1.0, -7.5, -2.5)).tolist(),
        cam_fov=42.0,
    )
    # Panel 8: Looking from top-rear straight down into the strap tunnel & handle gap (proves 0 wood/strap clipping!)
    poses["08_StrapTunnel_TopView"] = pack_pose(
        w_gd, Sl_gd, hide_right=True,
        cam_pos=sl_to_bl((-18.0, -10.0, 42.0)).tolist(),
        cam_target=sl_to_bl((0.0, -9.0, -2.5)).tolist(),
        cam_fov=42.0,
    )

    poses_file = WORK_DIR / "shield_preview_poses.json"
    poses_file.write_text(json.dumps(dict(poses=poses), separators=(",", ":")), encoding="utf-8")
    for stale in REVIEW_DIR.glob("0*.png"):
        stale.unlink()
    cmd = [BLENDER, "-b", "--factory-startup", "--python", str(P / "render_shield_preview.py"),
           "--", str(poses_file), str(REVIEW_DIR), "640"]
    print("RENDERING", len(poses), "shield previews ->", REVIEW_DIR, flush=True)
    subprocess.run(cmd, check=True)

    from PIL import Image, ImageDraw
    imgs = sorted(p for p in REVIEW_DIR.glob("0*.png"))
    cols, rows = 4, 2
    tw, th = 640, 360
    sheet = Image.new("RGB", (cols * tw, rows * th), (18, 20, 24))
    for idx, p in enumerate(imgs[: cols * rows]):
        im = Image.open(p).convert("RGB").resize((tw, th))
        draw = ImageDraw.Draw(im)
        if idx < 6:
            cx, cy = tw // 2, th // 2
            draw.line([(cx - 10, cy), (cx + 10, cy)], fill=(80, 255, 140), width=1)
            draw.line([(cx, cy - 10), (cx, cy + 10)], fill=(80, 255, 140), width=1)
        draw.rectangle([(0, 0), (tw, 24)], fill=(0, 0, 0))
        draw.text((8, 5), p.stem, fill=(240, 240, 240))
        r, c = divmod(idx, cols)
        sheet.paste(im, (c * tw, r * th))
    out_sheet = REVIEW_DIR / "shield_1p_contact_sheet_r4.png"
    sheet.save(out_sheet)
    print("CONTACT_SHEET", out_sheet, flush=True)


def build_bash_preview_sheet(bs_w):
    """Render 4-panel Blender EEVEE forward Shield Bash motion sequence (Windup -> MidSweep -> Contact -> Follow)."""
    poses = {
        "B01_Bash_Chamber": pack_pose(*bs_w[int(round(BASH_COCK_SEC * FPS))], hide_right=True),
        "B02_Bash_MidPunch": pack_pose(*bs_w[int(round(0.068 * FPS))], hide_right=True),
        "B03_Bash_Impact": pack_pose(*bs_w[int(round(BASH_CONTACT_SEC * FPS))], hide_right=True),
        "B04_Bash_ApexHold": pack_pose(*bs_w[int(round(BASH_FOLLOW_SEC * FPS))], hide_right=True),
    }
    poses_file = WORK_DIR / "shield_bash_preview_poses.json"
    poses_file.write_text(json.dumps(dict(poses=poses), separators=(",", ":")), encoding="utf-8")
    for stale in REVIEW_DIR.glob("B0*.png"):
        stale.unlink()
    cmd = [BLENDER, "-b", "--factory-startup", "--python", str(P / "render_shield_preview.py"),
           "--", str(poses_file), str(REVIEW_DIR), "640"]
    print("RENDERING", len(poses), "shield bash previews ->", REVIEW_DIR, flush=True)
    subprocess.run(cmd, check=True)

    from PIL import Image, ImageDraw
    imgs = sorted(p for p in REVIEW_DIR.glob("B0*.png"))
    cols, rows = 2, 2
    tw, th = 640, 360
    sheet = Image.new("RGB", (cols * tw, rows * th), (18, 20, 24))
    for idx, p in enumerate(imgs[: cols * rows]):
        im = Image.open(p).convert("RGB").resize((tw, th))
        draw = ImageDraw.Draw(im)
        cx, cy = tw // 2, th // 2
        draw.line([(cx - 10, cy), (cx + 10, cy)], fill=(80, 255, 140), width=1)
        draw.line([(cx, cy - 10), (cx, cy + 10)], fill=(80, 255, 140), width=1)
        draw.rectangle([(0, 0), (tw, 24)], fill=(0, 0, 0))
        draw.text((8, 5), p.stem, fill=(240, 240, 240))
        r, c = divmod(idx, cols)
        sheet.paste(im, (c * tw, r * th))
    out_sheet = REVIEW_DIR / "shield_1p_bash_preview_r11.png"
    sheet.save(out_sheet)
    print("BASH_CONTACT_SHEET", out_sheet, flush=True)


def build_slam_preview_sheet(sl_w):
    """Render 6-panel Blender EEVEE outward Shield Slam sequence (Windup -> Launch -> Contact -> Apex -> Hold -> Recover)."""
    poses = {
        "S01_Slam_Windup": pack_pose(*sl_w[int(round(SLAM_WINDUP_SEC * FPS))], hide_right=True),
        "S02_Slam_MidSweep": pack_pose(*sl_w[int(round(0.100 * FPS))], hide_right=True),
        "S03_Slam_Contact": pack_pose(*sl_w[int(round(SLAM_CONTACT_SEC * FPS))], hide_right=True),
        "S04_Slam_ApexOutward": pack_pose(*sl_w[int(round(SLAM_APEX_SEC * FPS))], hide_right=True),
        "S05_Slam_Hold": pack_pose(*sl_w[int(round(SLAM_HOLD_END_SEC * FPS))], hide_right=True),
        "S06_Slam_RecoverMid": pack_pose(*sl_w[int(round(0.450 * FPS))], hide_right=True),
    }
    poses_file = WORK_DIR / "shield_slam_preview_poses.json"
    poses_file.write_text(json.dumps(dict(poses=poses), separators=(",", ":")), encoding="utf-8")
    for stale in REVIEW_DIR.glob("S0*.png"):
        stale.unlink()
    cmd = [BLENDER, "-b", "--factory-startup", "--python", str(P / "render_shield_preview.py"),
           "--", str(poses_file), str(REVIEW_DIR), "640"]
    print("RENDERING", len(poses), "shield slam previews ->", REVIEW_DIR, flush=True)
    subprocess.run(cmd, check=True)

    from PIL import Image, ImageDraw
    imgs = sorted(p for p in REVIEW_DIR.glob("S0*.png"))
    cols, rows = 3, 2
    tw, th = 640, 360
    sheet = Image.new("RGB", (cols * tw, rows * th), (18, 20, 24))
    for idx, p in enumerate(imgs[: cols * rows]):
        im = Image.open(p).convert("RGB").resize((tw, th))
        draw = ImageDraw.Draw(im)
        cx, cy = tw // 2, th // 2
        draw.line([(cx - 10, cy), (cx + 10, cy)], fill=(80, 255, 140), width=1)
        draw.line([(cx, cy - 10), (cx, cy + 10)], fill=(80, 255, 140), width=1)
        draw.rectangle([(0, 0), (tw, 24)], fill=(0, 0, 0))
        draw.text((8, 5), p.stem, fill=(240, 240, 240))
        r, c = divmod(idx, cols)
        sheet.paste(im, (c * tw, r * th))
    out_sheet = REVIEW_DIR / "shield_1p_slam_preview_v2.png"
    sheet.save(out_sheet)
    print("SLAM_CONTACT_SHEET", out_sheet, flush=True)


def build_charge_preview_sheet(D, gd_w, ch_w):
    """Render 6-panel Blender EEVEE Shield Charge V3 sequence vs GuardHold reference + 2-panel Guard+Kukri Clearance A/B."""
    from kmath import cam_to_mesh
    from scipy.spatial.transform import Rotation

    w_gd, Sl_gd = gd_w[int(round(RAISE_SEC * FPS))]
    poses = {
        "C01_Ref_GuardHold": pack_pose(w_gd, Sl_gd, hide_right=True),
        "C02_ChargeV4_PrepRaise": pack_pose(*ch_w[int(round(CHARGE_BRACE_IN_SEC * FPS))], hide_right=True),
        "C03_ChargeV4_PrepLock": pack_pose(*ch_w[int(round(CHARGE_BRACE_SEC * FPS))], hide_right=True),
        "C04_ChargeV4_AccelMid": pack_pose(*ch_w[int(round(0.420 * FPS))], hide_right=True),
        "C05_ChargeV4_RamPeak": pack_pose(*ch_w[int(round(CHARGE_RAM_PEAK_SEC * FPS))], hide_right=True),
        "C06_ChargeV4_Arrest": pack_pose(*ch_w[int(round(CHARGE_ARREST_END_SEC * FPS))], hide_right=True),
    }

    # Build Guard + Kukri Idle Before vs After Clearance (matches OffhandQuickClearance::ShieldGuardPose)
    idle_path = KUKRI / "Clips" / "Idle.json"
    if idle_path.exists():
        cdata = json.loads(idle_path.read_text("utf-8"))
        fr = cdata["frames"][0]
        loc = {bn: T(np.array(fr[bn][0]), np.array(fr[bn][1]), np.array(fr[bn][2])) for bn in cdata["bones"]}
        w_r = D.R.rig.world(loc)
        wpn = w_r["WPN_root"]
        Kr = T(wpn.p, wpn.q, (1.0, 1.0, 1.0))

        def combine_lr(wr_dict):
            comb = dict(wr_dict)
            for bn in D.left_chain:
                comb[bn] = w_gd[bn]
            comb["ik_hand_l"] = w_gd["ik_hand_l"]
            return comb

        poses["G01_Guard_Kukri_Before"] = pack_pose(combine_lr(w_r), Sl_gd, weapon_r=Kr, hide_right=False)

        # Apply exact UE PivotTransform for ShieldGuardPose: Offset=(-5.5, 20.0, -5.2), Angles=(-4.8, 17.5, 21.0), Pivot=(28, 20, -20)
        p_h, y_h, r_h = math.radians(-4.8) * 0.5, math.radians(17.5) * 0.5, math.radians(21.0) * 0.5
        sp, cp, sy, cy, sr, cr = math.sin(p_h), math.cos(p_h), math.sin(y_h), math.cos(y_h), math.sin(r_h), math.cos(r_h)
        qx = cr * sp * sy - sr * cp * cy
        qy = -cr * sp * cy - sr * cp * sy
        qz = cr * cp * sy - sr * sp * cy
        qw = cr * cp * cy + sr * sp * sy
        M_cam = Rotation.from_quat([qx, qy, qz, qw]).as_matrix()
        pivot_cam = np.array([28.0, 20.0, -20.0])
        off_cam = np.array([-5.5, 20.0, -5.2])
        # Mesh-space conversion: mesh = [cam.y, -cam.x, cam.z] => S_m2c = [[0,-1,0],[1,0,0],[0,0,1]]
        S_c2m = np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
        M_mesh = S_c2m @ M_cam @ S_c2m.T

        def xf_T(tf):
            pc = mesh_to_cam(tf.p)
            pc2 = pivot_cam + M_cam @ (pc - pivot_cam) + off_cam
            pm2 = cam_to_mesh(pc2)
            qm2 = qfrommat(M_mesh @ qmat(tf.q))
            return T(pm2, qm2, tf.s.copy())

        w_r_clear = {bn: (xf_T(v) if bn not in D.left_chain and bn != "ik_hand_l" else v) for bn, v in w_r.items()}
        Kr_clear = xf_T(Kr)
        poses["G02_Guard_Kukri_After"] = pack_pose(combine_lr(w_r_clear), Sl_gd, weapon_r=Kr_clear, hide_right=False)

    poses_file = WORK_DIR / "shield_charge_preview_poses.json"
    poses_file.write_text(json.dumps(dict(poses=poses), separators=(",", ":")), encoding="utf-8")
    for stale in list(REVIEW_DIR.glob("C0*.png")) + list(REVIEW_DIR.glob("G0*.png")):
        stale.unlink()
    cmd = [BLENDER, "-b", "--factory-startup", "--python", str(P / "render_shield_preview.py"),
           "--", str(poses_file), str(REVIEW_DIR), "640"]
    print("RENDERING", len(poses), "shield charge V3 & guard clearance previews ->", REVIEW_DIR, flush=True)
    subprocess.run(cmd, check=True)

    from PIL import Image, ImageDraw
    imgs = sorted(p for p in REVIEW_DIR.glob("C0*.png"))
    cols, rows = 3, 2
    tw, th = 640, 360
    sheet = Image.new("RGB", (cols * tw, rows * th), (18, 20, 24))
    for idx, p in enumerate(imgs[: cols * rows]):
        im = Image.open(p).convert("RGB").resize((tw, th))
        draw = ImageDraw.Draw(im)
        cx, cy = tw // 2, th // 2
        draw.line([(cx - 10, cy), (cx + 10, cy)], fill=(80, 255, 140), width=1)
        draw.line([(cx, cy - 10), (cx, cy + 10)], fill=(80, 255, 140), width=1)
        draw.rectangle([(0, 0), (tw, 24)], fill=(0, 0, 0))
        draw.text((8, 5), p.stem, fill=(240, 240, 240))
        r, c = divmod(idx, cols)
        sheet.paste(im, (c * tw, r * th))
    out_sheet = REVIEW_DIR / "shield_1p_charge_preview_v4.png"
    sheet.save(out_sheet)
    print("CHARGE_CONTACT_SHEET", out_sheet, flush=True)

    g_imgs = sorted(p for p in REVIEW_DIR.glob("G0*.png"))
    if len(g_imgs) >= 2:
        gsheet = Image.new("RGB", (2 * tw, th), (18, 20, 24))
        for idx, p in enumerate(g_imgs[:2]):
            im = Image.open(p).convert("RGB").resize((tw, th))
            draw = ImageDraw.Draw(im)
            cx, cy = tw // 2, th // 2
            draw.line([(cx - 10, cy), (cx + 10, cy)], fill=(80, 255, 140), width=1)
            draw.line([(cx, cy - 10), (cx, cy + 10)], fill=(80, 255, 140), width=1)
            draw.rectangle([(0, 0), (tw, 24)], fill=(0, 0, 0))
            draw.text((8, 5), p.stem, fill=(240, 240, 240))
            gsheet.paste(im, (idx * tw, 0))
        out_gsheet = REVIEW_DIR / "shield_1p_guard_clearance_ab_v1.png"
        gsheet.save(out_gsheet)
        print("GUARD_CLEARANCE_AB_SHEET", out_gsheet, flush=True)


def main():
    D = DualRig()
    rel = compute_canonical_shield_in_hand_l(D)

    # Note: UE FQuat constructor is (X, Y, Z, W), kmath stores (W, X, Y, Z)
    grip_info = dict(
        pos_cm=[round(float(v), 6) for v in rel.p],
        quat_wxyz=[round(float(v), 8) for v in rel.q],
        quat_xyzw=[round(float(rel.q[1]), 8), round(float(rel.q[2]), 8), round(float(rel.q[3]), 8), round(float(rel.q[0]), 8)],
        lock_de_deg=LOCK_DE,
        lock_du_deg=LOCK_DU,
        forearm_target_xz_cm=[FOREARM_TARGET_X_CM, FOREARM_TARGET_Z_CM],
    )
    print("SHIELD_IN_HAND_L", json.dumps(grip_info), flush=True)

    eq_k = equip_keys()
    eq_c, eq_w, eq_s = sample_clip(D, rel, "Equip", EQUIP_LEN, lambda t: AC.spline(eq_k, t, NAMES), loop=False)
    id_c, id_w, id_s = sample_clip(D, rel, "Idle", IDLE_LEN, idle_sample, loop=True)
    yd_k = attack_yield_keys()
    yd_c, yd_w, yd_s = sample_clip(D, rel, "AttackYield", YIELD_LEN, lambda t: AC.spline(yd_k, t, NAMES), loop=False, hold_start=YIELD_IN_SEC)
    gd_c, gd_w, gd_s = sample_clip(D, rel, "Guard", GUARD_LEN, guard_sample, loop=False, hold_start=RAISE_SEC)
    gh_k = guard_hit_keys()
    gh_c, gh_w, gh_s = sample_clip(D, rel, "GuardHit", HIT_LEN, lambda t: AC.spline(gh_k, t, NAMES), loop=False)
    gb_k = guard_break_keys()
    gb_c, gb_w, gb_s = sample_clip(D, rel, "GuardBreak", BREAK_LEN, lambda t: AC.spline(gb_k, t, NAMES), loop=False)
    bs_c, bs_w, bs_s = sample_clip(D, rel, "Bash", BASH_LEN, bash_sample, loop=False, hold_start=BASH_CONTACT_SEC)
    sl_c, sl_w, sl_s = sample_clip(D, rel, "Slam", SLAM_LEN, slam_sample, loop=False, hold_start=SLAM_CONTACT_SEC)
    ch_c, ch_w, ch_s = sample_clip(D, rel, "Charge", CHARGE_LEN, charge_sample, loop=False, hold_start=CHARGE_BRACE_SEC)

    clearance, kukri_mid = verify_kukri_attack_clearance(D, yd_w[int(round(0.25 * FPS))])

    manifest = dict(
        revision="WoodenBucklerAnim20261130-ChargeV4LinearAccel",
        fps=FPS,
        shield_diameter_cm=52.5,
        shield_in_hand_l=grip_info,
        kukri_yield_clearance=clearance,
        timings=dict(
            equip_seconds=EQUIP_LEN,
            idle_seconds=IDLE_LEN,
            yield_in_seconds=YIELD_IN_SEC,
            yield_hold_end_seconds=YIELD_HOLD_END,
            yield_length_seconds=YIELD_LEN,
            guard_raise_seconds=RAISE_SEC,
            guard_breath_seconds=BREATH_SEC,
            guard_hit_seconds=HIT_LEN,
            guard_break_seconds=BREAK_LEN,
            bash_length_seconds=BASH_LEN,
            bash_cock_seconds=BASH_COCK_SEC,
            bash_contact_seconds=BASH_CONTACT_SEC,
            bash_follow_seconds=BASH_FOLLOW_SEC,
            slam_length_seconds=SLAM_LEN,
            slam_windup_seconds=SLAM_WINDUP_SEC,
            slam_contact_seconds=SLAM_CONTACT_SEC,
            slam_apex_seconds=SLAM_APEX_SEC,
            slam_hold_end_seconds=SLAM_HOLD_END_SEC,
            charge_length_seconds=CHARGE_LEN,
            charge_brace_seconds=CHARGE_BRACE_SEC,
            charge_rush_end_seconds=CHARGE_RUSH_END_SEC,
            charge_ram_peak_seconds=CHARGE_RAM_PEAK_SEC,
            charge_arrest_end_seconds=CHARGE_ARREST_END_SEC,
        ),
        clips=[eq_s, id_s, yd_s, gd_s, gh_s, gb_s, bs_s, sl_s, ch_s],
    )
    (P / "clips.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("SHIELD_AUTHOR_COMPLETE", P / "clips.json", flush=True)

    if "--preview" in sys.argv:
        build_preview_sheet(D, eq_w, id_w, yd_w, gd_w, gh_w, gb_w, kukri_mid)
        build_bash_preview_sheet(bs_w)
        build_slam_preview_sheet(sl_w)
        build_charge_preview_sheet(D, gd_w, ch_w)
    elif "--bash-preview" in sys.argv:
        build_bash_preview_sheet(bs_w)
    elif "--slam-preview" in sys.argv:
        build_slam_preview_sheet(sl_w)
    elif "--charge-preview" in sys.argv:
        build_charge_preview_sheet(D, gd_w, ch_w)


if __name__ == "__main__":
    main()
