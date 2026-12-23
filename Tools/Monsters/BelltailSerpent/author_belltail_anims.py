"""FPSGAME — Belltail Thorn Serpent (T4 ThornBell Lord) 60fps Biomechanical Animation Authoring Suite.

Reuses proven biomechanical primitives from `Tools/Monsters/ChestSerpentMimic/`:
  - Roll-free `(tangent, dorsal)` chain solver (`solve_chain_world_targets`) adapted for our
    36-bone bi-directional split-spine rig (`pelvis` -> Forward 8-bone chain + Backward 21-bone chain).
  - Fritsch-Carlson monotone cubic `interp()` + 480 Hz 2nd-order inertial `follower(hz, damping)`
    for authentic weighted anticipation -> explosive strike -> physical overshoot/recoil rhythm
    (strictly non-linear, per WORKFLOW.md §3).
  - Arc-length-preserving Serpenoid traveling wave (`slither_v6.py`) with anti-drift head gaze lock.
  - Continuous-quaternion spin guard (`attacks_v14.py`) and zero-floor-clipping death roll-lift (`dust3d`).
  - Per-clip Action `pose_markers` + `belltail_anim_contract.json` timing contract for UE5 C++ sync.

Produces 10 complete 60fps clips:
  01. A_Belltail_Idle               (2.40s, loop)  — Coiled cobra combat stance, breathing, tongue flick
  02. A_Belltail_Slither            (1.50s, loop)  — Serpenoid biomechanical pursuit slither, low grounded
  03. A_Belltail_Awaken             (2.20s, once)  — Dormant flat coil -> rear-up roar + tail ground thud
  04. A_Belltail_FangBite           (1.25s, once)  — Loaded S-coil -> explosive lunge snap-bite + tear
  05. A_Belltail_TailHammerSweep    (1.45s, once)  — Counter-torqued 240 deg heavy bronze mace sweep
  06. A_Belltail_BellStrike_Whip    (1.80s, once)  — Signature rattle-windup -> Z~395cm sky-whip bell strike!
  07. A_Belltail_ResonanceCharge    (1.40s, loop)  — Coiled resonance chant + vibrating high tail tuning-fork
  08. A_Belltail_Stun_WeakpointOpen (3.60s, once)  — Reverse-bell collapse + -42 deg wide gape exposing throat_core
  09. A_Belltail_HitReact           (0.62s, once)  — Sharp flinch recoil with damped dorsal wave settle
  10. A_Belltail_Death              (2.40s, once)  — Agonized roar -> sequential spine roll-collapse -> hammer thud
"""
import json
import math
from math import sin, cos, atan2, sqrt, pi, tau, radians, degrees
from pathlib import Path
import bpy
from mathutils import Vector, Quaternion, Matrix, Euler

RIG_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BelltailSerpent\Rig\BelltailSerpent_Rig_V1.blend")
ANIM_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BelltailSerpent\Rig\BelltailSerpent_Anims_V1.blend")
OUT_FBX_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BelltailSerpent\FBX\Animations")
OUT_FBX_DIR.mkdir(parents=True, exist_ok=True)

FPS = 60
SUB = 480  # 480 Hz internal second-order physical inertia sampling (matching ChestSerpent V14/Bite_R2)
UP = Vector((0.0, 0.0, 1.0))

FWD_CHAIN = [f"spine_{i:02d}" for i in range(1, 7)] + ["neck_collar", "head"]  # 8 bones (pelvis -> snout)
BWD_CHAIN = (
    [f"abdomen_{i:02d}" for i in range(1, 11)]
    + [f"tail_{i:02d}" for i in range(1, 10)]
    + ["tail_hammer_neck", "tail_hammer"]
)  # 21 bones (pelvis -> hammer tip)


# =============================================================================
# 1) Biomechanical Math & Solver Primitives (Reused from ChestSerpentMimic)
# =============================================================================

def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def smooth(e0: float, e1: float, x: float) -> float:
    if e1 == e0:
        return 1.0 if x >= e1 else 0.0
    t = clamp((x - e0) / (e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def smoother(e0: float, e1: float, x: float) -> float:
    if e1 == e0:
        return 1.0 if x >= e1 else 0.0
    t = clamp((x - e0) / (e1 - e0))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def pulse(t: float, left: float, top: float, release: float, end: float) -> float:
    return smooth(left, top, t) * (1.0 - smooth(release, end, t))


def interp(t: float, keys: list[tuple[float, float]]) -> float:
    """Fritsch-Carlson monotone cubic Hermite interpolation (sharp terminal accents, zero overshoot)."""
    if t <= keys[0][0]:
        return keys[0][1]
    if t >= keys[-1][0]:
        return keys[-1][1]

    def slope(i: int) -> float:
        if i == 0 or i == len(keys) - 1:
            return 0.0
        a, b, c = keys[i - 1], keys[i], keys[i + 1]
        d0 = (b[1] - a[1]) / max(1e-9, b[0] - a[0])
        d1 = (c[1] - b[1]) / max(1e-9, c[0] - b[0])
        return 0.0 if d0 * d1 <= 0.0 else 2.0 * d0 * d1 / (d0 + d1)

    i = next(k for k in range(len(keys) - 1) if t <= keys[k + 1][0])
    a, b = keys[i], keys[i + 1]
    dt = max(1e-9, b[0] - a[0])
    x = (t - a[0]) / dt
    return (
        a[1]
        + (b[1] - a[1]) * x * x * (3.0 - 2.0 * x)
        + dt * x * (1.0 - x) * ((1.0 - x) * slope(i) - x * slope(i + 1))
    )


def follower(values: list[float], hz: float, damping: float) -> list[float]:
    """Second-order spring-damper inertia sampled at 480 Hz (reused from ChestSerpent attacks_v14)."""
    y, v = values[0], 0.0
    w = tau * hz
    out = []
    for target in values:
        v += (w * w * (target - y) - 2.0 * w * damping * v) / SUB
        y += v / SUB
        out.append(y)
    return out


def step_dynamics(duration: float, impulses: list[tuple[float, tuple[float, float, float, float]]], hz: float, damping: float):
    n = round(SUB * duration) + 1
    samples = [sum(c * pulse(i / SUB, *p) for c, p in impulses) for i in range(n)]
    curve = follower(samples, hz, damping)

    def eval_at(t: float) -> float:
        idx = min(len(curve) - 1, max(0, round(SUB * t)))
        return curve[idx]

    return eval_at


def reset_pose(arm):
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.scale = Vector((1.0, 1.0, 1.0))


def seg_frame_mat(v_dir: Vector, up_hint: Vector) -> Matrix:
    """Zero-roll orthonormal basis: +Y = bone tangent, +Z = dorsal up, +X = Y x Z."""
    y_ax = v_dir.normalized()
    uh = up_hint.normalized()
    # Guard parallel pole near vertical segments
    x_ax = y_ax.cross(uh)
    if x_ax.length < 1e-4:
        alt = Vector((1.0, 0.0, 0.0)) if abs(y_ax.x) < 0.8 else Vector((0.0, 1.0, 0.0))
        x_ax = y_ax.cross(alt).normalized()
    else:
        x_ax.normalize()
    z_ax = x_ax.cross(y_ax).normalized()
    return Matrix((x_ax, y_ax, z_ax)).transposed().to_4x4()


def solve_chain_world_targets(arm, bone_names: list[str], target_pts: list[Vector],
                              dorsal_dirs: list[Vector], parent_world_delta: Matrix | None = None) -> Matrix:
    """Convert world-space joint positions & dorsal vectors into exact roll-free local pose quaternions."""
    bones = arm.data.bones
    pwd = parent_world_delta.copy() if parent_world_delta is not None else Matrix.Identity(4)
    for i, bn in enumerate(bone_names):
        b = bones[bn]
        rest_dir = (b.tail_local - b.head_local).normalized()
        targ_dir = (target_pts[i + 1] - target_pts[i]).normalized()
        up_rest = UP if abs(rest_dir.z) < 0.85 else Vector((0.0, 1.0, 0.0))
        m_from = seg_frame_mat(rest_dir, up_rest)
        m_to = seg_frame_mat(targ_dir, dorsal_dirs[i])
        world_delta = m_to @ m_from.inverted()
        b_rest = b.matrix_local.to_3x3().to_4x4()
        local_m = b_rest.inverted() @ pwd.inverted() @ world_delta @ b_rest
        arm.pose.bones[bn].rotation_quaternion = local_m.to_quaternion()
        pwd = world_delta
    return pwd


def set_bone_world_offset(arm, bname: str, world_delta: Vector):
    r_inv = arm.data.bones[bname].matrix_local.to_3x3().inverted()
    arm.pose.bones[bname].location = r_inv @ world_delta


def set_bone_world_rot(arm, bname: str, world_q: Quaternion):
    bind = arm.data.bones[bname].matrix_local.to_quaternion()
    arm.pose.bones[bname].rotation_quaternion = bind.inverted() @ world_q @ bind


def set_jaw_and_tongue(arm, jaw_deg: float, t1_pitch: float = 0.0, t1_yaw: float = 0.0,
                       t2_pitch: float = 0.0, t2_yaw: float = 0.0):
    """Unified jaw/tongue control. Local +X closes jaw (+18° shut), -X opens jaw (-42° max roar)."""
    arm.pose.bones["jaw"].rotation_quaternion = Euler((radians(jaw_deg), 0.0, 0.0), "XYZ").to_quaternion()
    arm.pose.bones["tongue_01"].rotation_quaternion = Euler((radians(t1_pitch), 0.0, radians(t1_yaw)), "XYZ").to_quaternion()
    arm.pose.bones["tongue_02"].rotation_quaternion = Euler((radians(t2_pitch), 0.0, radians(t2_yaw)), "XYZ").to_quaternion()


# =============================================================================
# 2) Shared Bi-Directional Pose Builder & Combat Stance Grounding
# =============================================================================

class SerpentRigMetrics:
    def __init__(self, arm):
        bones = arm.data.bones
        self.pelvis_rest = bones["pelvis"].head_local.copy()
        self.fwd_lens = [bones[bn].length for bn in FWD_CHAIN]
        self.bwd_lens = [bones[bn].length for bn in BWD_CHAIN]
        self.fwd_rest_z = [bones[bn].tail_local.z for bn in FWD_CHAIN]
        self.bwd_rest_z = [bones[bn].tail_local.z for bn in BWD_CHAIN]
        # Minimum safe joint centerline Z so belly/rings/hammer rest flush on Z=0 floor (zero hover, zero clip!)
        self.fwd_min_z = [z for z in self.fwd_rest_z]
        self.bwd_min_z = [z for z in self.bwd_rest_z]
        self.fwd_total = sum(self.fwd_lens)
        self.bwd_total = sum(self.bwd_lens)


def build_chain_from_angles(start_pt: Vector, lengths: list[float], yaws: list[float],
                            pitches: list[float], forward_sign: float, min_zs: list[float] | None = None,
                            rolls: list[float] | None = None) -> tuple[list[Vector], list[Vector]]:
    """Integrate 3D chain points & rolled dorsal up vectors from per-bone absolute yaw/pitch angles.
    forward_sign = -1.0 for Forward chain (rest dir -Y), +1.0 for Backward chain (rest dir +Y).
    yaw = 0 points along forward_sign * Y; +yaw turns toward +X.
    pitch > 0 lifts the segment UP (+Z).
    """
    pts = [start_pt.copy()]
    dorsals = []
    for i, L in enumerate(lengths):
        p = pitches[i]
        y = yaws[i]
        cp = cos(p)
        sp = sin(p)
        dx = L * cp * sin(y)
        dy = L * cp * forward_sign * cos(y)
        dz = L * sp
        nxt = pts[-1] + Vector((dx, dy, dz))
        if min_zs is not None and nxt.z < min_zs[i]:
            # Softly redirect remaining length horizontally so bone length stays 100% rigid (zero stretch!)
            dz_clamped = min_zs[i] - pts[-1].z
            dz_clamped = clamp(dz_clamped, -L * 0.99, L * 0.99)
            horiz = sqrt(max(1e-4, L * L - dz_clamped * dz_clamped))
            nxt = pts[-1] + Vector((horiz * sin(y), horiz * forward_sign * cos(y), dz_clamped))
        pts.append(nxt)

        # Exact analytical continuous dorsal normal: d(tang)/dp = (-sin(p)*sin(y), -s*sin(p)*cos(y), cos(p))
        # Guaranteed unit-length, strictly orthogonal to tang, and 100% FREE of 180° gimbal flip for ANY pitch (-180°..+360°)!
        tang = (nxt - pts[-2]).normalized()
        p_eff = math.asin(clamp(tang.z, -1.0, 1.0))
        # Preserve continuous sign of cos(p) from input pitch p so back-arching past 90° NEVER flips!
        cp_eff = (1.0 if cos(p) >= 0.0 else -1.0) * sqrt(max(0.0, 1.0 - tang.z * tang.z))
        sp_eff = tang.z
        up_v = Vector((-sp_eff * sin(y), -forward_sign * sp_eff * cos(y), cp_eff))
        # Re-orthogonalize cleanly against exact tang (handles floor-clamped segments seamlessly)
        up_v = (up_v - tang * up_v.dot(tang))
        if up_v.length < 1e-5:
            up_v = Vector((0.0, -forward_sign, 0.0))
        else:
            up_v.normalize()
        if rolls is not None and abs(rolls[i]) > 1e-5:
            up_v = Quaternion(tang, rolls[i]) @ up_v
        dorsals.append(up_v)
    return pts, dorsals


def apply_serpent_pose(arm, M: SerpentRigMetrics, pelvis_offset: Vector,
                       fwd_yaws: list[float], fwd_pitches: list[float],
                       bwd_yaws: list[float], bwd_pitches: list[float],
                       jaw_deg: float, tongue: tuple[float, float, float, float] = (0, 0, 0, 0),
                       fwd_rolls: list[float] | None = None, bwd_rolls: list[float] | None = None,
                       root_yaw: float = 0.0, root_offset: Vector | None = None,
                       clamp_floor: bool = True):
    """Unified pose applier driving root, pelvis, bi-directional chains, jaw, and tongue."""
    reset_pose(arm)
    root_q = Quaternion(UP, root_yaw)
    if abs(root_yaw) > 1e-6:
        set_bone_world_rot(arm, "root", root_q)
    if root_offset is not None and root_offset.length > 1e-6:
        set_bone_world_offset(arm, "root", root_offset)

    # Pelvis position in armature local space (relative to root)
    pelvis_pos = M.pelvis_rest + pelvis_offset
    set_bone_world_offset(arm, "pelvis", pelvis_offset)

    # Solve Forward chain (pelvis -> spine_01..06 -> neck_collar -> head)
    f_pts, f_ups = build_chain_from_angles(
        pelvis_pos, M.fwd_lens, fwd_yaws, fwd_pitches, forward_sign=-1.0,
        min_zs=M.fwd_min_z if clamp_floor else None, rolls=fwd_rolls,
    )
    solve_chain_world_targets(arm, FWD_CHAIN, f_pts, f_ups)

    # Solve Backward chain (pelvis -> abdomen_01..10 -> tail_01..09 -> tail_hammer_neck -> tail_hammer)
    b_pts, b_ups = build_chain_from_angles(
        pelvis_pos, M.bwd_lens, bwd_yaws, bwd_pitches, forward_sign=+1.0,
        min_zs=M.bwd_min_z if clamp_floor else None, rolls=bwd_rolls,
    )
    solve_chain_world_targets(arm, BWD_CHAIN, b_pts, b_ups)

    set_jaw_and_tongue(arm, jaw_deg, *tongue)
    return f_pts, b_pts


# =============================================================================
# 3) Shared Predatory Combat Stance Baseline (Every attack enters & exits here!)
# =============================================================================

def combat_stance_params(phase: float = 0.0):
    """V2 Grounded Cobra Combat Stance (1:1 migrated from approved ChestSerpent V15 upright posture!):
      - Upper body: Towering authentic cobra S-neck arch (+34° -> +78° -> +98° slight back-arch -> +86° -> +52° -> +16° -> -2° -> -6°),
        putting the blind split-crest bronze head horizontally forward at Z ~ 195 cm (eye-level towering menace!).
      - Lower body & tail: ALL 10 armored plates + ALL 9 bronze tail rings + heavy bronze bell-hammer
        rest 100.0% FLUSH ON THE GROUND (Z = 0.0 cm, ZERO hovering tail!) in a heavy, stately S-coil!
    """
    # Forward 8 bones: [spine_01..06, neck_collar, head] — true vertical cobra chest & horizontal striking head!
    fwd_p = [radians(a) for a in [34.0, 76.0, 98.0, 86.0, 52.0, 16.0, -2.0, -6.0]]
    fwd_y = [radians(a) for a in [-10.0, -12.0, -8.0, -3.0, 2.0, 4.0, 2.0, 0.0]]

    # Backward 21 bones: graceful wide S-coil 100% FLAT on the flagstones (pitch = 0.0 everywhere!)
    # Matches ChestSerpent's measured ground S-wave (sweeps right -> gracefully coils left -> heavy bronze mace rests firmly on floor!)
    bwd_y_deg = [
        # abdomen_01..10 (10 plates) — wide grounded S-belly
        -16, -34, -48, -54, -46, -28, -4, 22, 44, 56,
        # tail_01..09 (9 rings) — natural tapering floor curve resting solidly on ground
        58, 52, 40, 24, 8, -6, -16, -22, -24,
        # hammer_neck, hammer — heavy solid bronze mace planted stably on the stones!
        -24, -22,
    ]
    bwd_p_deg = [0.0] * 21  # STRICTLY 0° pitch: 100% grounded from abdomen_01 to tail_hammer!
    bwd_y = [radians(a) for a in bwd_y_deg]
    bwd_p = [radians(a) for a in bwd_p_deg]
    pelvis_off = Vector((0.0, 28.0, 0.0))
    jaw_deg = -9.0  # Menacing slightly parted fangs
    return pelvis_off, fwd_y, fwd_p, bwd_y, bwd_p, jaw_deg


# =============================================================================
# 4) All 10 Production 60fps Animations
# =============================================================================

class ClipBase:
    name: str = ""
    duration: float = 1.0
    loop: bool = False
    events: dict[str, float] = {}

    def __init__(self, arm, metrics: SerpentRigMetrics):
        self.arm = arm
        self.M = metrics

    def pose(self, u: float):
        raise NotImplementedError


# --- 01. A_Belltail_Idle (V2 · 3.00s seamless loop): ChestSerpent-Grade Towering Cobra + Heavy Grounded Tail ---
class ClipIdle(ClipBase):
    name = "A_Belltail_Idle"
    duration = 3.00
    loop = True
    events = {"inhale_peak": 0.75, "tongue_flick": 1.65, "exhale_low": 2.25}

    def pose(self, u: float):
        pelvis_off, fy0, fp0, by0, bp0, jaw0 = combat_stance_params()
        t = u * self.duration
        w = tau * u
        # Organic figure-8 cobra sway (slow 1x lateral wave + subtle 2x chest breathing heave, matching ChestSerpent pose_idle!)
        sway1 = sin(w)
        sway2 = sin(2.0 * w - 0.35)
        breath = sin(w - 0.4)

        # Pelvis stays heavily anchored on flagstones (only 1.5 cm subtle breathing shift)
        pelvis = pelvis_off + Vector((2.2 * sway1, 1.8 * breath, 0.0))

        # Forward cobra neck: slow hypnotic figure-8 weave while head counter-stabilizes menacingly toward player!
        # Lower chest sways slowly left/right, upper neck counter-sways, blind head tilts subtly listening for sound!
        yaw_prof = [5.5, 6.0, 3.0, -2.5, -5.5, -5.0, -2.5, 0.0]
        pit_prof = [2.2, 3.0, 1.5, -1.2, -2.4, -2.2, -1.4, -1.8]
        fy, fp, frolls = [], [], []
        for i in range(8):
            k = i / 7.0
            # Phase-lagged breathing wave climbs smoothly up the raised cobra chest!
            b_lag = sin(w - 0.4 - 0.45 * k)
            s_lag = sin(w - 0.35 * k)
            fy.append(fy0[i] + radians(yaw_prof[i] * s_lag))
            fp.append(fp0[i] + radians(pit_prof[i] * b_lag + 1.1 * sway2 * (1.0 - 0.5 * k)))
            # Subtle head listening roll (blind acoustic predator scanning the courtyard!)
            frolls.append(radians(3.8 * sin(w + 0.8) * (k * k)))
        # Keep blind head locked steadily on prey with slight predatory tracking tilt
        fy[-1] = radians(2.2 * sin(w - 0.9))

        # Backward body & heavy tail: 100% GROUNDED (pitch = 0.0!), ZERO cheap twitching!
        # Only a slow, weighty living breath ripple gently shifts the mid-coils on the stones while the heavy mace rests firm!
        by = list(by0)
        bp = [0.0] * 21
        for i in range(21):
            s = i / 20.0
            # Slow traveling breath ripple fades smoothly toward the heavy planted bronze bell-hammer!
            weight_anchor = (1.0 - smooth(0.65, 0.98, s))
            amp_deg = (1.4 + 2.0 * sin(pi * min(1.0, s * 1.1))) * weight_anchor
            by[i] += radians(amp_deg * sin(w - s * 2.4))

        # Calm predatory jaw breath (-7°..-13°) + one clean natural acoustic tongue flick at t=1.40..2.00s
        flick = pulse(t, 1.38, 1.58, 1.78, 2.05)
        jaw = jaw0 - 2.6 * breath - 7.5 * flick
        t_osc = sin(tau * 4.5 * t) * flick
        tongue = (11.0 * flick, 14.0 * t_osc, -20.0 * flick, -18.0 * t_osc)
        apply_serpent_pose(self.arm, self.M, pelvis, fy, fp, by, bp, jaw, tongue, fwd_rolls=frolls)


# --- 02. A_Belltail_Slither (1.50s loop): Biomechanical Serpenoid Pursuit Locomotion ---
class ClipSlither(ClipBase):
    name = "A_Belltail_Slither"
    duration = 1.50
    loop = True
    events = {"wave_left": 0.375, "wave_right": 1.125}

    def pose(self, u: float):
        # Continuous traveling Serpenoid wave across ALL 29 segments (head -> hammer)!
        # Reuses ChestSerpent slither_v6.py arc-length phase + anti-drift head gaze stabilization!
        w = tau * u
        wavelength = 385.0  # cm (~2.18 waves along 840cm giant bronze serpent -> powerful python glide!)

        # Pelvis translates smoothly side-to-side in exact wave phase with zero vertical bob
        pelvis_x = 18.0 * sin(-w)
        pelvis = Vector((pelvis_x, 0.0, 0.0))

        # Forward chain (pelvis -> snout): rises smoothly from floor to low aggressive stalking head (Z ~ 95 cm)
        fy, fp = [], []
        arc = 0.0
        for i, L in enumerate(self.M.fwd_lens):
            arc += L * 0.5
            s = arc / self.M.fwd_total
            # Wave travels backward (+Y) -> negative arc ahead of pelvis has negative phase offset
            phase = -tau * (arc / wavelength) - w
            amp = radians(30.0 * (1.0 - 0.55 * smooth(0.45, 0.95, s)))
            yaw = amp * cos(phase)
            # Low sleek stalking arch: raises neck gently up then levels head straight at prey!
            pitch_deg = [8.0, 16.0, 22.0, 20.0, 12.0, 2.0, -8.0, -14.0][i]
            pitch_deg += 2.2 * sin(w - s * 1.4)
            fy.append(yaw)
            fp.append(radians(pitch_deg))
            arc += L * 0.5
        # Head counter-steers gaze steadily forward toward prey!
        fy[-1] *= 0.35
        fy[-2] *= 0.60

        # Backward chain (pelvis -> abdomen_01..10 -> tail_01..09 -> hammer): full grounded traveling wave!
        by, bp, brolls = [], [], []
        arc = 0.0
        for i, L in enumerate(self.M.bwd_lens):
            arc += L * 0.5
            s = arc / self.M.bwd_total
            phase = tau * (arc / wavelength) - w
            # Traveling wave builds smoothly into muscular mid-body and whips naturally at the tail rings
            amp_deg = 32.0 + 14.0 * smooth(0.15, 0.65, s) + 10.0 * smooth(0.65, 0.95, s)
            # Heavy bronze hammer resists extreme over-bending (mass inertia!)
            if i >= 19:
                amp_deg *= 0.72
            yaw = radians(amp_deg) * cos(phase)
            # Belly flat on floor Z=0 through abdomen; tail rings hover slightly off ground to avoid hammer drag!
            if i < 12:
                pitch_deg = 0.0
            elif i < 19:
                k = (i - 12) / 6.0
                pitch_deg = 4.5 * sin(pi * k) + 2.5 * sin(phase + 0.4)
            else:
                pitch_deg = 2.0
            by.append(yaw)
            bp.append(radians(pitch_deg))
            brolls.append(radians(6.0 * sin(phase)) if i < 19 else 0.0)
            arc += L * 0.5

        jaw = -11.0 - 3.5 * sin(w)
        flick = pulse(u * self.duration, 0.40, 0.55, 0.85, 1.05)
        tongue = (9.0 * flick, 15.0 * sin(tau * 5.0 * u) * flick, -18.0 * flick, -22.0 * sin(tau * 5.0 * u) * flick)
        apply_serpent_pose(self.arm, self.M, pelvis, fy, fp, by, bp, jaw, tongue, bwd_rolls=brolls)


# --- 03. A_Belltail_Awaken (V5 · 2.50s once): Dormant Flat Coil -> Head-First Acoustic Stir -> Staged Cobra Roar -> Tail Ground Slam ---
class ClipAwaken(ClipBase):
    name = "A_Belltail_Awaken"
    duration = 2.50
    loop = False
    events = {
        "head_stir": 0.22,
        "tongue_taste": 0.36,
        "rear_up_surge": 0.68,
        "roar_peak": 1.08,
        "tail_peak": 1.54,
        "tail_thud": 1.82,
        "settled": 2.42,
    }

    def __init__(self, arm, M):
        super().__init__(arm, M)
        # Heavy damped ground-slam impact shockwave running from bronze hammer forward to cobra head!
        self.thud_shock = step_dynamics(self.duration, [(1.0, (1.79, 1.82, 1.85, 1.98))], 6.8, 0.38)
        # Initial muscular chest surge inertia
        self.rear_surge = step_dynamics(self.duration, [(1.0, (0.56, 0.84, 1.08, 1.44))], 4.8, 0.72)

    def pose(self, u: float):
        t = u * self.duration
        pelvis0, fy0, fp0, by0, bp0, jaw0 = combat_stance_params()

        # Beat 1 (0.00-0.58s): Tight dormant floor-hugging coil; ONLY head & neck stir first to taste the air!
        head_stir = pulse(t, 0.14, 0.34, 0.56, 0.82)
        head_scan = sin(tau * 1.4 * max(0.0, t - 0.16)) * head_stir

        # Beat 2 (0.50-1.45s): Muscular base-to-tip cobra unfurl into towering skyward roar (over-arches past Idle!)
        def eval_wake(tau_t: float) -> float:
            return interp(tau_t, [
                (0.00, 0.00), (0.48, 0.00), (0.64, 0.16), (0.86, 0.72),
                (1.04, 1.08), (1.16, 1.06), (1.36, 0.96), (1.58, 1.00), (2.50, 1.00),
            ])

        roar = pulse(t, 0.72, 1.04, 1.24, 1.62)
        rs = self.rear_surge(t)
        sh_head = self.thud_shock(t - 0.14)  # Ground slam vibration reaches front chest 140ms after hammer hits!
        end_fade = 1.0 - smooth(2.26, 2.48, t)

        # Beat 3 (1.10-2.18s): Intimidating high-arc bronze tail lift (Z ~ 170cm) -> brief apex rattle -> accelerating ground SLAM @ 1.82s!
        def eval_tail_slam(tau_t: float) -> float:
            return interp(tau_t, [
                (0.00, 0.00), (1.06, 0.00), (1.28, 0.52), (1.48, 0.96),
                (1.56, 1.00), (1.64, 0.94), (1.73, 0.54), (1.79, 0.14),
                (1.82, 0.00), (1.91, 0.19), (2.01, 0.02), (2.09, 0.00), (2.50, 0.00),
            ])
        tail_rattle = pulse(t, 1.44, 1.52, 1.62, 1.72) * sin(tau * 14.0 * t)
        tail_arc_yaw = pulse(t, 1.08, 1.48, 1.68, 1.98)

        # Tight sleeping bronze relic coil (100% flat on stones!)
        dorm_fy = [radians(a) for a in [26, 44, 58, 62, 52, 34, 16, 2]]
        dorm_fp = [0.0] * 8
        dorm_by = [radians(a) for a in [
            -32, -62, -88, -104, -106, -88, -56, -18, 22, 56,
            80, 92, 88, 72, 50, 26, 8, -4, -10, -12, -12,
        ]]

        w_pelvis = eval_wake(t)
        pelvis = pelvis0 * w_pelvis + Vector((-10.0 * (1.0 - w_pelvis), -16.0 * roar + 8.0 * sh_head * end_fade, 0.0))

        # Forward 8-bone cobra chain:
        #   - Head & upper neck wake up FIRST (lifting 14° & scanning left/right listening to footsteps);
        #   - Then lower chest (spine_01) surges upward FIRST (+28ms/seg base-to-tip wave!) into grand skyward roar;
        #   - Ground slam at 1.82s sends sharp predatory dip & gaze lock straight onto player!
        roar_pitch = [4.0, 10.0, 14.0, 16.0, 18.0, 22.0, 26.0, 30.0]
        fy, fp, frolls = [], [], []
        for i in range(8):
            k = i / 7.0
            # Base-to-tip surge wave (spine_01 lifts 0.19s ahead of head!)
            w_i = eval_wake(t - 0.027 * i)
            p_base = dorm_fp[i] * (1.0 - w_i) + fp0[i] * w_i
            y_base = dorm_fy[i] * (1.0 - w_i) + fy0[i] * w_i
            # Head-first acoustic stir while chest is still dormant!
            stir_p = (14.0 * head_stir * (k * k)) * (1.0 - w_i)
            stir_y = (18.0 * head_scan * (k * k)) * (1.0 - w_i)
            stir_r = (14.0 * head_scan * (k * k)) * (1.0 - w_i)
            # Roar arch + acoustic tremble + tail-thud gaze snap!
            sh_i = self.thud_shock(t - 0.12 - 0.015 * i) * end_fade
            p_cur = degrees(p_base) + stir_p + roar_pitch[i] * roar - 7.5 * sh_i * (0.3 + 0.7 * k)
            y_cur = degrees(y_base) + stir_y + (5.0 * sin(tau * 6.5 * t) * roar + 8.0 * sh_i * (0.2 + 0.8 * k)) * k
            r_cur = stir_r + (10.0 * sin(tau * 1.8 * t) * roar - 6.0 * sh_i) * k
            fp.append(radians(p_cur))
            fy.append(radians(y_cur))
            frolls.append(radians(r_cur))

        # Rear body & heavy bronze hammer:
        #   - Uncoils smoothly from tight spiral into wide V2 S-brace on flagstones;
        #   - Tail rings whip diagonally high (Z ~ 170cm), rattle at apex, then SLAM hard onto stones @ 1.82s!
        by, bp, brolls = [], [], []
        for i in range(21):
            s = i / 20.0
            w_b = smoother(0.46 + 0.34 * s, 1.32 + 0.32 * s, t)
            y_val = dorm_by[i] * (1.0 - w_b) + by0[i] * w_b
            if i < 9:
                bp.append(0.0)
                brolls.append(radians(8.0 * rs * sin(pi * s) * (1.0 - smooth(1.65, 2.25, t))))
            else:
                rk = (i - 9) / 11.0
                # Slight base-to-tip whip lag on tail slam so bronze hammer cracks down last!
                tl_i = eval_tail_slam(t - 0.030 * rk)
                th_i = self.thud_shock(t - 0.07 * (1.0 - rk)) * end_fade
                arch_p = (24.0 + 30.0 * sin(pi * min(1.0, rk * 0.88))) * tl_i
                p_deg = max(0.0, arch_p + 7.0 * max(0.0, th_i) * (0.3 + 0.7 * rk))
                bp.append(radians(p_deg))
                y_val += radians((-24.0 * tail_arc_yaw * rk + 9.0 * tail_rattle * rk) * end_fade)
                brolls.append(radians(-14.0 * tail_arc_yaw * rk * end_fade))
            by.append(y_val)

        # Jaw: sealed dormant (+15°) -> cracks open testing air (-14°) -> ROARS wide (-41°) -> snaps fierce on tail thud -> settles into Idle!
        jaw = interp(t, [
            (0.00, 15.0), (0.20, 14.0), (0.38, -14.0), (0.58, -8.0),
            (0.84, -30.0), (1.08, -41.0), (1.30, -37.0),
            (1.64, -18.0), (1.84, +6.0), (2.06, -16.0), (2.50, jaw0),
        ])
        taste = pulse(t, 0.24, 0.34, 0.48, 0.62)
        post_hiss = pulse(t, 1.94, 2.06, 2.22, 2.40)
        t_osc = sin(tau * 7.5 * t) * (taste + roar + post_hiss)
        tongue = (
            12.0 * taste + 16.0 * roar + 11.0 * post_hiss,
            16.0 * t_osc,
            -20.0 * taste - 24.0 * roar - 18.0 * post_hiss,
            -20.0 * t_osc,
        )
        apply_serpent_pose(self.arm, self.M, pelvis, fy, fp, by, bp, jaw, tongue, fwd_rolls=frolls, bwd_rolls=brolls)


# --- 04. A_Belltail_FangBite (V2 · 1.45s once): Organic 4-Beat Cobra Spring-Coil -> Whip Strike -> Clamp & Double Wrench Tear ---
class ClipFangBite(ClipBase):
    name = "A_Belltail_FangBite"
    duration = 1.45
    loop = False
    events = {
        "coil_load": 0.34,
        "whip_launch": 0.42,
        "audio_snap": 0.52,
        "contact": 0.55,
        "wrench_right": 0.72,
        "wrench_left": 0.90,
        "release": 1.02,
        "recover": 1.38,
    }

    def __init__(self, arm, M):
        super().__init__(arm, M)
        # Multi-stage 480Hz inertial channels with staggered wave conduction (zero rigid-stick feel!)
        self.load = step_dynamics(self.duration, [(1.0, (0.02, 0.30, 0.39, 0.49))], 5.8, 0.86)
        self.kick = step_dynamics(self.duration, [(1.0, (0.51, 0.55, 0.57, 0.65))], 11.2, 0.44)
        self.wrench_r = step_dynamics(self.duration, [(1.0, (0.57, 0.68, 0.74, 0.88))], 7.2, 0.62)
        self.wrench_l = step_dynamics(self.duration, [(1.0, (0.76, 0.87, 0.92, 1.08))], 6.8, 0.66)
        self.brace = step_dynamics(self.duration, [(1.0, (0.04, 0.32, 0.54, 0.88))], 4.6, 0.82)

    def pose(self, u: float):
        t = u * self.duration
        pelvis0, fy0, fp0, by0, bp0, jaw0 = combat_stance_params()

        # Non-linear strike thrust (slow tension load -> 120ms whip snap -> clamped hold -> sequential uncurl)
        def eval_throw(tau_t: float) -> float:
            return interp(tau_t, [
                (0.00, 0.00), (0.39, 0.00), (0.44, 0.16), (0.50, 0.78),
                (0.542, 1.00), (0.568, 1.00), (0.68, 0.92), (0.86, 0.80),
                (1.00, 0.54), (1.16, 0.14), (1.30, -0.04), (1.45, 0.00),
            ])

        wind = self.load(t)
        wr = self.wrench_r(t)
        wl = self.wrench_l(t)
        th_base = eval_throw(t)

        # Pelvis pulls back firmly on the ground during load, surges forward +46cm on strike, counter-pulls during tear!
        pelvis = pelvis0 + Vector((
            -12.0 * wind + 16.0 * wr - 11.0 * wl,
            30.0 * wind - 48.0 * th_base + 22.0 * (0.6 * wr + 0.4 * wl),
            0.0,
        ))

        # Forward 8-bone cobra chain:
        # 1) COIL LOAD: Pulls S-neck HARD backward & lower (spine_02..03 fold past 112° like a cocked steel bow!),
        #    head cocks slightly sideways (-14° yaw, -11° roll) aiming fangs!
        # 2) WHIP STRIKE: Base-to-tip 16ms/segment wave lag (spine_01 fires FIRST, head cracks LAST!) -> zero wooden-rod feel!
        # 3) CLAMP & DOUBLE WRENCH: Clenches prey, violently wrenches right (+32° yaw / +24° roll) then jerks left (-18° yaw / -15° roll)!
        # 4) SEQUENTIAL RECOVERY: Lower chest lifts FIRST, neck unfurls smoothly, head settles last with damped overshoot!
        coil_target_p   = [44.0, 96.0, 118.0, 98.0, 42.0, -8.0, -14.0, -10.0]   # Tightly cocked cobra S-spring!
        strike_target_p = [26.0, 42.0, 38.0,  20.0,  6.0, -4.0,  -8.0,  -4.0]   # Forward chest-height lunge (Z ~ 130cm)!
        wrench_dp       = [ 0.0,  4.0,  6.0,   4.0, -2.0, -8.0, -12.0, -10.0]

        fy, fp, frolls = [], [], []
        for i in range(8):
            k = i / 7.0
            # CRITICAL FOR ORGANIC MOTION:
            # - During launch (0.40..0.56s): base (i=0) leads tip (i=7) by ~0.075s (true whip propulsion!)
            # - During recovery (0.98..1.45s): base (i=0) also lifts back into cobra stance before head settles!
            seg_lag = 0.011 * i
            th_i = eval_throw(t - seg_lag)
            w_i = self.load(t + 0.016 * (1.0 - k)) * (1.0 - smooth(0.41, 0.53, t))
            wr_i = self.wrench_r(t - 0.012 * (7 - i))  # Head initiates wrench tear, torso follows!
            wl_i = self.wrench_l(t - 0.012 * (7 - i))
            kick_i = self.kick(t - 0.012 * (7 - i))    # Impact shockwave travels from snout backward to chest!
            rest_fade = 1.0 - smooth(1.32, 1.45, t)

            # Smooth blend: idle cobra -> coiled S-spring -> whip lunge -> wrench -> sequential cobra recover
            p_base = degrees(fp0[i])
            p_cur = p_base * (1.0 - w_i) + coil_target_p[i] * w_i
            p_cur = p_cur * (1.0 - th_i) + strike_target_p[i] * th_i
            p_cur += (wrench_dp[i] * (wr_i + 0.7 * wl_i) + (2.5 + 5.5 * k) * kick_i) * rest_fade

            # Organic predatory head cocking, violent side wrenching, and follow-through roll!
            y_base = degrees(fy0[i])
            y_cur = y_base * (1.0 - 0.85 * th_i)
            y_cur += ((-16.0 * w_i) + (34.0 * wr_i - 22.0 * wl_i)) * (0.20 + 0.80 * k) * rest_fade
            roll_deg = ((-12.0 * w_i) + (26.0 * wr_i - 18.0 * wl_i) + 6.0 * kick_i) * (0.15 + 0.85 * k) * rest_fade

            fp.append(radians(p_cur))
            fy.append(radians(y_cur))
            frolls.append(radians(roll_deg))

        # Grounded muscular rear body (100% FLAT on floor Z=0!):
        # Coils tighter to brace forward thrust, pulls backward in tug-of-war during tear, absorbs damped impact ripple!
        by, bp = list(by0), [0.0] * 21
        for i in range(21):
            s = i / 20.0
            br_i = self.brace(t - 0.09 * s)
            sh_i = self.kick(t - 0.24 * s)
            pull_i = (wr - 0.7 * wl) * (1.0 - smooth(1.15, 1.42, t))
            anchor = 1.0 - smooth(0.75, 1.0, s) * 0.65  # Heavy tail hammer drags firmly on stones
            by[i] += radians(
                (16.0 * br_i * cos(tau * s) - 10.0 * th_base * sin(pi * s)
                 - 14.0 * pull_i * sin(pi * s) + 9.0 * sh_i * sin(tau * s)) * anchor
            )

        # Signature Multi-Stage Jaw & Tongue:
        # Slight clench at start -> wide menacing gape (-39°) through whip launch -> VIOLENT STEEL-TRAP SNAP (+17.5°) @ 0.55s
        # -> locked clenched through BOTH wrench tears -> opens on release @ 1.02s with predatory rebound flick!
        jaw = interp(t, [
            (0.00, jaw0), (0.10, -4.0), (0.26, -24.0), (0.40, -39.0),
            (0.49, -37.0), (0.52, -16.0), (0.543, +17.5), (0.575, +17.5),
            (0.66, +16.5), (0.76, +17.5), (0.91, +16.5),
            (0.99, -4.0), (1.08, -22.0), (1.24, -6.0), (1.36, -11.0), (1.45, jaw0),
        ])
        tuck = pulse(t, 0.22, 0.40, 0.94, 1.12)
        post_flick = pulse(t, 1.04, 1.14, 1.24, 1.38)
        t_w = sin(tau * 7.0 * t) * post_flick
        tongue = (-14.0 * tuck + 12.0 * post_flick, 16.0 * t_w, 10.0 * tuck - 20.0 * post_flick, -22.0 * t_w)
        apply_serpent_pose(self.arm, self.M, pelvis, fy, fp, by, bp, jaw, tongue, fwd_rolls=frolls)


# --- 05. A_Belltail_TailHammerSweep (V5 · 1.60s once): Counter-Torqued Cobra Pivot + Whip-Lag Centrifugal Bronze Mace Cleave + Skid Brake ---
class ClipTailHammerSweep(ClipBase):
    name = "A_Belltail_TailHammerSweep"
    duration = 1.60
    loop = False
    events = {
        "windup_coil": 0.34,
        "whip_launch": 0.48,
        "whip_whoosh": 0.62,
        "contact": 0.72,
        "follow_through": 0.92,
        "hammer_ground_skid": 1.08,
        "recover": 1.48,
    }

    def __init__(self, arm, M):
        super().__init__(arm, M)
        # True centrifugal whip inertia: tail lags far behind base acceleration, then snaps past centerline!
        self.centrifugal_drag = step_dynamics(self.duration, [
            (1.0,  (0.38, 0.50, 0.60, 0.72)),
            (-1.15, (0.64, 0.74, 0.86, 1.06)),
        ], 5.6, 0.56)
        self.ground_skid = step_dynamics(self.duration, [(1.0, (1.04, 1.08, 1.12, 1.26))], 6.8, 0.44)

    def pose(self, u: float):
        t = u * self.duration
        pelvis0, fy0, fp0, by0, bp0, jaw0 = combat_stance_params()

        wind = pulse(t, 0.02, 0.34, 0.42, 0.60)
        drive = pulse(t, 0.44, 0.62, 0.86, 1.12)
        brake = pulse(t, 0.88, 1.06, 1.18, 1.46)
        active = pulse(t, 0.04, 0.28, 1.04, 1.54)
        end_fade = 1.0 - smooth(1.42, 1.60, t)

        # Whole-body counter-torque spin around root: slow heavy windup (-54°) -> violent 360° whip -> centrifugal overshoot (+380°) -> heavy skid brake (+360°)!
        bearing = interp(t, [
            (0.00, 0.0), (0.16, -24.0), (0.36, -54.0), (0.45, -42.0),
            (0.56, +44.0), (0.66, +158.0), (0.74, +254.0), (0.84, +328.0),
            (0.96, +374.0), (1.08, +382.0), (1.26, +354.0), (1.42, +362.0), (1.60, +360.0),
        ])
        root_yaw = radians(bearing)

        # Pelvis plants low and counter-shifts strongly against the 2-ton bronze hammer centrifuge!
        pelvis = pelvis0 + Vector((
            (-24.0 * wind + 26.0 * drive - 14.0 * brake) * end_fade,
            (22.0 * wind - 26.0 * drive + 14.0 * brake) * end_fade,
            0.0,
        ))

        # Front Cobra Torso ("Head-Spotting" Martial Pivot!):
        #   - Drops from towering 195cm down into a fierce low-crouched pivot anchor (Z ~ 115cm) to counterbalance the mace;
        #   - Twists HARD counter to the spin on windup, then spots/snaps its head cleanly back onto the player AHEAD of the tail brake;
        #   - Surges powerfully back up base-to-tip into V2 towering cobra Idle during 1.08->1.58s!
        crouch_fp = [18.0, 40.0, 52.0, 44.0, 24.0, 4.0, -8.0, -10.0]
        fy, fp, frolls = [], [], []
        for i in range(8):
            k = i / 7.0
            # Base rises back into cobra stance ahead of head during recovery!
            crouch_i = pulse(t - 0.016 * i, 0.04, 0.30, 0.94, 1.44)
            sk_i = self.ground_skid(t - 0.08 - 0.014 * i) * end_fade
            p_cur = degrees(fp0[i]) * (1.0 - crouch_i) + crouch_fp[i] * crouch_i
            p_cur += (8.0 * wind * k - 5.0 * sk_i * k) * end_fade
            # Head counter-twists aggressively during windup (+48°), drags slightly then whips to spot target (-52°), rebounds on brake (+34°)!
            y_cur = degrees(fy0[i]) * (1.0 - 0.7 * crouch_i)
            y_cur += (48.0 * wind - 52.0 * drive + 34.0 * brake) * (0.25 + 0.75 * k) * end_fade
            r_cur = (-24.0 * wind + 28.0 * drive - 18.0 * brake) * (0.20 + 0.80 * k) * end_fade
            fp.append(radians(p_cur))
            fy.append(radians(y_cur))
            frolls.append(radians(r_cur))

        # Backward 21-bone Bronze Mace Whip Chain (ZERO plastic turntable stick!):
        #   - Windup (0.00-0.44s): Coils behind flank (+64° bend) dragging heavy mace low on stones until 0.32s;
        #   - Launch & Cleave (0.44-0.88s): Massive progressive whip-lag along tail_01..09 (-56° drag bend) ->
        #     cracks forward through horizontal player-chest cleave plane (Z ~ 105-125cm) @ 0.72s!
        #   - Follow-through & Ground Skid (0.88-1.56s): Drops heavily onto flagstones @ 1.08s with weighted bounce & coiled brake!
        hammer_lift = interp(t, [
            (0.00, 0.00), (0.28, 0.00), (0.44, 0.62), (0.58, 1.00),
            (0.84, 1.00), (0.98, 0.56), (1.06, 0.08), (1.09, 0.00),
            (1.17, 0.14), (1.26, 0.00), (1.60, 0.00),
        ])
        by, bp, brolls = [], [], []
        for i in range(21):
            s = i / 20.0
            # Progressive traveling centrifugal whip wave from pelvis (s=0) -> heavy mace (s=1)!
            drag_i = self.centrifugal_drag(t - 0.16 * s) * end_fade
            sk_b = self.ground_skid(t - 0.07 * (1.0 - s)) * end_fade
            # Uncoil out of idle S-coil only while actively sweeping, then recoil firmly back into V2 S-coil!
            uncoil_i = pulse(t - 0.08 * s, 0.06, 0.34, 1.02, 1.48)
            base_y = by0[i] * (1.0 - 0.88 * uncoil_i)
            # True whip curve: coiled back on windup -> deep backward bow during launch -> forward snap through contact -> heavy brake wrap!
            whip_deg = (
                58.0 * wind * (s ** 1.15)
                - 54.0 * drag_i * sin(pi * min(1.0, s * 0.92))
                - 32.0 * drag_i * (s * s)
                + 28.0 * brake * (s ** 1.2)
            ) * end_fade
            by.append(base_y + radians(whip_deg))

            # Vertical cleave height: stays 100% grounded during early windup & after 1.09s ground skid;
            # during 0.44..0.96s sweeps deadly level through player chest height (Z ~ 105-125cm)!
            if i < 4:
                bp.append(0.0)
            elif i < 10:
                ak = (i - 4) / 5.0
                p_deg = (13.0 + 14.0 * sin(pi * ak)) * hammer_lift
                bp.append(radians(max(0.0, p_deg)))
            elif i < 18:
                p_deg = (6.0 - 0.85 * (i - 10)) * hammer_lift + 4.5 * max(0.0, sk_b) * ((i - 10) / 8.0)
                bp.append(radians(max(0.0, p_deg)))
            else:
                p_deg = 2.0 * hammer_lift + 5.5 * max(0.0, sk_b)
                bp.append(radians(max(0.0, p_deg)))

            # Dynamic banking roll into the centrifugal cleave!
            brolls.append(radians((-22.0 * drive + 14.0 * wind) * sin(pi * s) * end_fade))

        jaw = interp(t, [
            (0.00, jaw0), (0.28, -22.0), (0.56, -34.0), (0.74, -36.0),
            (1.04, -14.0), (1.22, +6.0), (1.42, -14.0), (1.60, jaw0),
        ])
        hiss = pulse(t, 0.50, 0.68, 0.86, 1.06)
        tongue = (12.0 * hiss, 12.0 * sin(tau * 6.0 * t) * hiss, -18.0 * hiss, -16.0 * sin(tau * 6.0 * t) * hiss)
        apply_serpent_pose(self.arm, self.M, pelvis, fy, fp, by, bp, jaw, tongue,
                           fwd_rolls=frolls, bwd_rolls=brolls, root_yaw=root_yaw)


# --- 06. A_Belltail_BellStrike_Whip (V5 · 1.95s once): SIGNATURE THORNBELL SKY-WHIP STRIKE (Real Trebuchet Whip + Elastic Bell Recoil!) ---
class ClipBellStrikeWhip(ClipBase):
    name = "A_Belltail_BellStrike_Whip"
    duration = 1.95
    loop = False
    # Exact gameplay sync contract:
    #   rattle_telegraph @ 0.24s (player hears rapid metallic tail-ring rattle warning!)
    #   column_launch    @ 0.60s
    #   bell_contact     @ 0.88s -> C++ calls AHedgeThornBell::Strike() & emits ground bronze ripple wave!
    #   recoil_peak      @ 1.06s (sharp elastic rebound off the multi-ton bronze bell!)
    #   hammer_drop_slap @ 1.56s (heavy bronze mace slams back onto flagstones!)
    events = {
        "rattle_telegraph": 0.24,
        "column_launch": 0.60,
        "bell_contact": 0.88,
        "recoil_peak": 1.06,
        "hammer_drop_slap": 1.56,
        "recover": 1.88,
    }

    def __init__(self, arm, M):
        super().__init__(arm, M)
        # Sharp elastic metallic rebound off the multi-ton bronze bell @ 0.88s!
        self.bell_rebound = step_dynamics(self.duration, [(1.0, (0.872, 0.892, 0.925, 1.04))], 8.2, 0.34)
        # Weighty ground slap bounce when bronze hammer drops back to flagstones @ 1.56s!
        self.floor_slap = step_dynamics(self.duration, [(1.0, (1.52, 1.56, 1.59, 1.72))], 6.6, 0.42)

    def pose(self, u: float):
        t = u * self.duration
        pelvis0, fy0, fp0, by0, bp0, jaw0 = combat_stance_params()

        # Beat 1 (0.00-0.58s): Fierce low-anchor cobra brace + 15Hz bronze tail-ring rattle telegraph!
        anchor_brace = pulse(t, 0.04, 0.30, 1.24, 1.78)
        wind = interp(t, [
            (0.00, 0.00), (0.18, 0.48), (0.44, 0.96), (0.58, 1.00),
            (0.68, 0.24), (0.76, 0.00), (1.95, 0.00),
        ])
        rattle_env = pulse(t, 0.16, 0.26, 0.52, 0.64)
        rattle = rattle_env * sin(tau * 15.0 * t)

        # Beat 2 (0.54-0.96s): True two-stage trebuchet/scorpion sky-whip!
        #   - Abdomen column surges vertical FIRST (0.56->0.82s), then accelerates down on diagonal drop (1.16->1.56s)!
        col_rise = interp(t, [
            (0.00, 0.00), (0.34, 0.06), (0.54, 0.26), (0.72, 0.86),
            (0.84, 1.00), (0.96, 0.94), (1.14, 0.82),
            (1.32, 0.56), (1.46, 0.20), (1.55, 0.00), (1.64, 0.09), (1.74, 0.00), (1.95, 0.00),
        ])
        #   - Tail rings & heavy bronze mace COCK HARD BACKWARD (-0.75 @ 0.70s) while column rises,
        #     then CRACK explosively FORWARD OVERHEAD into the bell shell @ 0.88s (+1.00),
        #     recoil sharply backward (+0.38 @ 1.02s), then plummet diagonally onto flagstones @ 1.56s!
        whip_crack = interp(t, [
            (0.00, 0.00), (0.54, 0.00), (0.68, -0.78), (0.76, -0.22),
            (0.83, +0.76), (0.875, +1.00), (0.892, +1.00),
            (0.98, +0.34), (1.10, +0.58), (1.28, +0.26), (1.54, 0.00), (1.95, 0.00),
        ])
        # Diagonal right-side uncurl on the gravity drop (1.10->1.65s) so return NEVER looks like rewinding the lift!
        drop_sway = pulse(t, 1.06, 1.32, 1.54, 1.84)
        end_fade = 1.0 - smooth(1.78, 1.95, t)

        # Pelvis anchors heavily back during rattle windup, surges forward on the overhead whip-crack, cushions on ground slap!
        pelvis = pelvis0 + Vector((
            (12.0 * drop_sway - 8.0 * wind) * end_fade,
            (-30.0 * wind + 44.0 * max(0.0, whip_crack) * 0.55 - 12.0 * drop_sway) * end_fade,
            0.0,
        ))

        # Front Armored Cobra Torso (ALIVE & COUNTER-BALANCING, zero frozen mannequin!):
        #   - Drops into muscular ground-braced crouch during rattle telegraph while tilting blind head UP toward the bell;
        #   - Surges chest forward & ROARS SKYWARD right on the 0.88s whip-crack, absorbs elastic bell-impact shockwave @ 0.98s;
        #   - Uses the 1.56s tail ground-slap recoil to surge back up base-to-tip into V2 towering cobra Idle!
        brace_fp = [16.0, 38.0, 56.0, 50.0, 30.0, 12.0, 8.0, 18.0]  # Low braced chest, snout tilted UP listening to bell!
        crack_dp = [2.0, 8.0, 14.0, 16.0, 14.0, 12.0, 14.0, 18.0]
        fy, fp, frolls = [], [], []
        for i in range(8):
            k = i / 7.0
            br_i = pulse(t - 0.018 * i, 0.04, 0.30, 1.24, 1.76)
            reb_f = self.bell_rebound(t - 0.14 - 0.014 * i) * end_fade
            slp_f = self.floor_slap(t - 0.12 - 0.014 * i) * end_fade
            p_cur = degrees(fp0[i]) * (1.0 - br_i) + brace_fp[i] * br_i
            p_cur += (crack_dp[i] * max(0.0, whip_crack) - 9.0 * wind * (1.0 - 0.5 * k) + 7.5 * reb_f * k - 5.5 * slp_f * k) * end_fade
            y_cur = degrees(fy0[i]) * (1.0 - 0.65 * br_i)
            y_cur += (6.5 * rattle * (1.0 - 0.5 * k) - 10.0 * drop_sway * k + 8.0 * reb_f * k) * end_fade
            r_cur = (-8.0 * wind * k + 12.0 * drop_sway * k + 10.0 * reb_f * k) * end_fade
            fp.append(radians(p_cur))
            fy.append(radians(y_cur))
            frolls.append(radians(r_cur))

        # Backward 21-bone Scorpion Sky-Whip Chain:
        #   Target hammer tip at t=0.88s: Z ~ 385-415 cm (DEAD-CENTER on AHedgeThornBell's bronze shell!)
        arch_pitch_deg = [
            # abdomen_01..10 (10 plates: grounded anchor -> steep vertical launch column!)
            2, 8, 18, 34, 52, 68, 80, 88, 92, 95,
            # tail_01..09 (9 ribbed rings: sweep cleanly forward overhead into bell!)
            98, 102, 108, 116, 126, 136, 146, 155, 162,
            # hammer_neck, hammer (rigid bronze striker drives forward into bell shell!)
            167, 170,
        ]
        cock_back_deg = [
            0, 0, 0, -2, -4, -6, -8, -10, -12, -14,
            -20, -26, -32, -38, -42, -46, -48, -48, -46,
            -42, -38,
        ]
        # Low menacing rattle hover during telegraph (tail_01..09 lift ~20° off stones to rattle freely!)
        rattle_lift_deg = [0]*10 + [6, 12, 18, 22, 24, 22, 18, 14, 10, 6, 4]

        uncoil = smooth(0.08, 0.52, t) * (1.0 - smooth(1.52, 1.90, t))
        by, bp, brolls = [], [], []
        for i in range(21):
            s = i / 20.0
            # Elastic bell-impact rebound travels from bronze hammer (s=1) down into abdomen (s=0)!
            reb = self.bell_rebound(t - 0.14 * (1.0 - s)) * end_fade
            slp = self.floor_slap(t - 0.08 * (1.0 - s)) * end_fade
            yaw_val = by0[i] * (1.0 - 0.94 * uncoil)
            if i >= 10:
                rk = (i - 10) / 10.0
                # High-freq bronze ring rattle during telegraph + diagonal right-side drop sweep!
                yaw_val += radians((15.0 * rattle * rk + 32.0 * drop_sway * (0.35 + 0.65 * rk)) * end_fade)
            else:
                yaw_val += radians(10.0 * drop_sway * (i / 10.0) * end_fade)
            by.append(yaw_val)

            base_p = degrees(bp0[i])
            if i < 10:
                p_deg = base_p * (1.0 - col_rise) + arch_pitch_deg[i] * col_rise
                p_deg += cock_back_deg[i] * max(0.0, -whip_crack) - 10.0 * reb * s
            else:
                rk = (i - 10) / 10.0
                # Progressive whip-crack wave lag along the 9 bronze tail rings (base accelerates first, hammer cracks last!)
                wh_i = interp(t - 0.012 * (i - 10), [
                    (0.00, 0.00), (0.54, 0.00), (0.68, -0.78), (0.76, -0.22),
                    (0.83, +0.76), (0.875, +1.00), (0.892, +1.00),
                    (0.98, +0.34), (1.10, +0.58), (1.28, +0.26), (1.54, 0.00), (1.95, 0.00),
                ])
                # Gravity drop lag so proximal rings land slightly before heavy bronze mace slaps stones @ 1.56s!
                rise_i = interp(t - 0.024 * rk if t > 1.15 else t, [
                    (0.00, 0.00), (0.34, 0.06), (0.54, 0.26), (0.72, 0.86),
                    (0.84, 1.00), (0.96, 0.94), (1.14, 0.82),
                    (1.32, 0.56), (1.46, 0.20), (1.55, 0.00), (1.64, 0.09), (1.74, 0.00), (1.95, 0.00),
                ])
                ring_rise = arch_pitch_deg[i] * (0.64 * rise_i + 0.36 * max(0.0, wh_i))
                p_deg = base_p * (1.0 - rise_i) + ring_rise + rattle_lift_deg[i] * rattle_env * (1.0 - rise_i)
                p_deg += cock_back_deg[i] * max(0.0, -wh_i)
                # Real metallic rebound kick backward off the bell + heavy ground-slap bounce!
                p_deg += -28.0 * reb * (0.35 + 0.65 * rk) + 8.5 * max(0.0, slp) * (0.3 + 0.7 * rk)
            bp.append(radians(max(0.0, p_deg)))
            brolls.append(radians((-18.0 * drop_sway * s + 10.0 * rattle * max(0.0, s - 0.45)) * end_fade))

        jaw = interp(t, [
            (0.00, jaw0), (0.28, -24.0), (0.64, -20.0), (0.86, -39.0),
            (1.04, -34.0), (1.36, -16.0), (1.60, +4.0), (1.78, -14.0), (1.95, jaw0),
        ])
        roar_w = pulse(t, 0.72, 0.86, 1.04, 1.24)
        tongue = (
            15.0 * roar_w + 8.0 * rattle_env,
            14.0 * sin(tau * 8.0 * t) * roar_w,
            -22.0 * roar_w - 12.0 * rattle_env,
            -18.0 * sin(tau * 8.0 * t) * roar_w,
        )
        apply_serpent_pose(self.arm, self.M, pelvis, fy, fp, by, bp, jaw, tongue, fwd_rolls=frolls, bwd_rolls=brolls)


# --- 07. A_Belltail_ResonanceCharge (V5 · 1.60s SEAMLESS LOOP): Living Hypnotic Cobra Chant + Curved Bronze Tuning-Fork Harmonic Pulse! ---
class ClipResonanceCharge(ClipBase):
    name = "A_Belltail_ResonanceCharge"
    duration = 1.60
    loop = True
    events = {"pulse_1": 0.40, "pulse_2": 1.20}

    def pose(self, u: float):
        pelvis0, fy0, fp0, by0, bp0, _ = combat_stance_params()
        w = tau * u  # 1 cycle = 1.60s; exact integer harmonics (1w, 2w, 8w) guarantee 0.000° seamless loop!

        # 2x per loop (1.25 Hz) deep bell-knell acoustic swell + 1x hypnotic figure-8 chant weave + 8x (5 Hz) metallic ring tremor!
        sway1 = sin(w)
        csway1 = cos(w)
        swell2 = sin(2.0 * w)
        hum8 = sin(8.0 * w)

        # Pelvis shifts rhythmically on flagstones with the hypnotic channeling weave!
        pelvis = pelvis0 + Vector((10.0 * sway1, 14.0 + 7.5 * swell2, 0.0))

        # Front Chanting Cobra S-Crest:
        #   - Grand proud skyward S-arch toward the hanging giant bell (mouth open resonating -26°..-40°);
        #   - Traveling 1.25 Hz acoustic swell climbs base -> head (+14° pitch heave!) + unmistakable figure-8 trance sway!
        fp_chant = [30.0, 68.0, 92.0, 86.0, 64.0, 36.0, 18.0, 26.0]
        fy_chant = [-10.0, -14.0, -8.0, 0.0, 8.0, 10.0, 5.0, 0.0]
        fy, fp, frolls = [], [], []
        for i in range(8):
            k = i / 7.0
            # Wave rises smoothly from pelvis -> throat -> skull!
            sw_i = sin(2.0 * w - 0.85 * k)
            lat_i = sin(w - 0.65 * k)
            rol_i = cos(w - 0.65 * k)
            hm_i = sin(8.0 * w - 1.1 * k)
            p_deg = fp_chant[i] + (4.0 + 10.5 * sin(pi * (0.2 + 0.7 * k))) * sw_i + 2.4 * hm_i * k
            y_deg = fy_chant[i] + (8.0 + 14.0 * k) * lat_i + 3.2 * hm_i * k
            r_deg = (12.0 * rol_i + 4.0 * hm_i) * (0.2 + 0.8 * k)
            fp.append(radians(p_deg))
            fy.append(radians(y_deg))
            frolls.append(radians(r_deg))

        # Arched Curved Bronze Tuning-Fork Tail (Z ~ 305-325cm — stays cleanly BELOW the 355cm bell lip with dramatic acoustic gap!):
        #   - Graceful curved scorpion arch lifting tail_01..09 & bronze hammer high in sympathy with the bell;
        #   - Sweeps hypnotically in counter-phase (±24° lateral figure-8 tuning-fork wave!) + traveling 1.25Hz acoustic pulse + 5Hz ring shimmer!
        bp_fork = [
            # abdomen_01..10: grounded base sweeping up into stately curved arch
            0, 0, 4, 10, 20, 32, 44, 54, 62, 68,
            # tail_01..09: graceful scorpion tuning-fork crest curving gently toward overhead bell!
            72, 76, 82, 88, 94, 100, 106, 110, 114,
            # hammer_neck, hammer: bronze striker poised ~40cm below bell lip vibrating in resonance!
            118, 122,
        ]
        by_fork = [
            -12, -22, -28, -26, -18, -6, 6, 14, 18, 18,
            14, 8, 0, -8, -14, -16, -14, -10, -6,
            -4, -2,
        ]
        by, bp, brolls = [], [], []
        for i in range(21):
            s = i / 20.0
            # Acoustic pulse travels from pelvis (s=0) all the way up the bronze rings to the striker mace (s=1)!
            sw_b = sin(2.0 * w - 1.4 * s)
            lat_b = sin(w + pi - 1.3 * s)  # Counter-phase weave against the chanting front cobra!
            hm_b = sin(8.0 * w - 2.2 * s)

            # Grounded abdomen_01..04 shift gently on flagstones; elevated tail rings sway & vibrate intensely!
            air_fac = smooth(0.12, 0.55, s)
            p_deg = bp_fork[i] + (10.5 * sw_b + 3.8 * hm_b) * air_fac
            y_deg = by_fork[i] + (7.0 + 21.0 * air_fac) * lat_b + 5.8 * hm_b * smooth(0.40, 1.0, s)
            r_deg = (16.0 * cos(w + pi - 1.3 * s) + 4.5 * hm_b) * air_fac
            bp.append(radians(max(0.0, p_deg)))
            by.append(radians(y_deg))
            brolls.append(radians(r_deg))

        # Resonant chanting jaw pumps visibly (-26° <-> -40°) with each acoustic surge + fluttering tongue!
        jaw = -33.0 - 7.0 * sin(2.0 * w - 0.7) - 2.2 * hum8
        tongue = (
            12.0 + 5.0 * sin(2.0 * w - 0.7) + 3.0 * hum8,
            14.0 * sin(4.0 * w),
            -20.0 - 5.0 * sin(2.0 * w - 0.7),
            -18.0 * cos(4.0 * w),
        )
        apply_serpent_pose(self.arm, self.M, pelvis, fy, fp, by, bp, jaw, tongue, fwd_rolls=frolls, bwd_rolls=brolls)


# --- 08A. A_Belltail_Stun (V2 · 2.00s SEAMLESS LOOP): Generic CC / Stun-Grenade / Toughness-Break Dizzy Loop ---
class ClipStunLoop(ClipBase):
    name = "A_Belltail_Stun"
    duration = 2.00
    loop = True
    events = {"sway_left": 0.50, "sway_right": 1.50}

    def pose(self, u: float):
        pelvis0, fy0, fp0, by0, bp0, _ = combat_stance_params()
        w = tau * u
        # Blind acoustic predator loses equilibrium: towering cobra chest collapses low & droops heavily (Z ~ 110cm),
        # weaving in a groggy asymmetric figure-8 dizzy sway with slack open jaw & limp tongue!
        s1 = sin(w)
        c1 = cos(w)
        s2 = sin(2.0 * w - 0.5)

        pelvis = pelvis0 + Vector((7.5 * s1, 14.0 + 3.0 * s2, 0.0))

        # Collapsed heavy drooping neck (far lower than towering 195cm Idle -> instant silhouette readability!)
        dizzy_fp = [16.0, 34.0, 38.0, 26.0, 10.0, -6.0, -16.0, -22.0]
        fy, fp, frolls = [], [], []
        for i in range(8):
            k = i / 7.0
            # Soft progressive phase lag from base to head makes the dizzy sway feel heavy & boneless, not robotic!
            sw = sin(w - 0.55 * k)
            cw = cos(w - 0.45 * k)
            bob = sin(2.0 * w - 0.6 * k)
            fp.append(radians(dizzy_fp[i] + (5.0 + 4.5 * k) * bob))
            fy.append(fy0[i] * 0.4 + radians((12.0 + 22.0 * k) * sw))
            # Heavy disoriented head roll lagging behind yaw!
            frolls.append(radians((10.0 + 22.0 * k) * cw))

        # Grounded heavy rear body & tail (100% FLAT on Z=0, zero cheap twitching!)
        by = list(by0)
        bp = [0.0] * 21
        for i in range(21):
            s = i / 20.0
            anchor = 1.0 - smooth(0.65, 0.96, s)
            by[i] += radians(3.8 * anchor * sin(w - 2.2 * s))

        # Slack groggy half-open jaw (-24° +/- 5°) + limp swaying tongue
        jaw = -24.0 - 5.0 * s2
        tongue = (15.0 + 4.0 * c1, 18.0 * sin(w - 0.9), -22.0 - 4.0 * s2, -24.0 * cos(w - 0.9))
        apply_serpent_pose(self.arm, self.M, pelvis, fy, fp, by, bp, jaw, tongue, fwd_rolls=frolls)


# --- 08B. A_Belltail_Stun_WeakpointOpen (V4 · 3.60s once): Dissonant Shock -> Broken S-Slump -> Alive Heaving Weakpoint -> Coiled Shake Push-Up ---
class ClipStunWeakpointOpen(ClipBase):
    name = "A_Belltail_Stun_WeakpointOpen"
    duration = 3.60
    loop = False
    events = {
        "dissonance_hit": 0.08,
        "chest_floor_catch": 0.46,
        "weakpoint_start": 0.45,
        "spasm_1": 1.22,
        "spasm_2": 2.15,
        "weakpoint_end": 2.98,
        "jaw_clench": 3.04,
        "recover_shake": 3.22,
    }

    def __init__(self, arm, M):
        super().__init__(arm, M)
        # 1) Immediate high-freq sonic whiplash hitting head FIRST on reverse-bell dissonance
        self.shock = step_dynamics(self.duration, [(1.0, (0.00, 0.055, 0.11, 0.24))], 9.5, 0.50)
        # 2) Heavy damped floor-catch rebound when collapsed ribcage drops low at 0.46s
        self.catch_bounce = step_dynamics(self.duration, [(1.0, (0.42, 0.46, 0.49, 0.62))], 6.2, 0.44)
        # 3) Spasm 1 (1.22s): head-to-tail left-flank acoustic convulsion
        self.spasm1 = step_dynamics(self.duration, [(1.0, (1.10, 1.19, 1.27, 1.46))], 7.0, 0.44)
        # 4) Spasm 2 (2.15s): belly-to-throat upward gagging resonance heave
        self.spasm2 = step_dynamics(self.duration, [(1.0, (2.00, 2.11, 2.20, 2.42))], 6.2, 0.46)
        # 5) Recovery bracing surge (abdomen & chest push off flagstones)
        self.push_up = step_dynamics(self.duration, [(1.0, (2.94, 3.08, 3.22, 3.44))], 5.8, 0.72)

    def pose(self, u: float):
        t = u * self.duration
        pelvis0, fy0, fp0, by0, bp0, jaw0 = combat_stance_params()

        # Non-linear collapse & muscular push-up master envelope (evaluated per-segment with wave lag!)
        # Note: finishes cleanly by 3.46s so even tip segment (lag +0.126s) settles 100% onto Idle at 3.60s!
        def eval_slump(tau_t: float) -> float:
            return interp(tau_t, [
                (0.00, 0.00), (0.11, 0.00), (0.24, 0.36), (0.38, 0.88),
                (0.45, 1.07), (0.50, 1.09), (0.59, 0.96), (0.70, 1.00),
                (2.84, 1.00), (2.93, 1.06),  # organic downward brace dip BEFORE coiled push-up!
                (3.08, 0.62), (3.28, 0.12), (3.39, -0.05), (3.46, 0.00), (3.60, 0.00),
            ])

        slump_base = eval_slump(t)
        alive_win = pulse(t, 0.42, 0.66, 2.74, 2.94)
        # Asymmetric labored dry-heave breathing (~0.94s cycle: slow straining inhale -> heavier defeated drop!)
        h_phase = (t - 0.46) / 0.94
        heave_raw = (0.5 - 0.5 * cos(tau * h_phase)) ** 1.75 - 0.36
        heave = heave_raw * alive_win

        sp1_0 = self.spasm1(t)
        sp2_0 = self.spasm2(t)
        cb_0 = self.catch_bounce(t)
        sh_0 = self.shock(t)
        pu_0 = self.push_up(t)
        end_fade = 1.0 - smooth(3.42, 3.58, t)

        # Two-beat fierce tinnitus head-shake on recovery (3.00 -> 3.46s)
        shake_env = pulse(t, 2.98, 3.09, 3.30, 3.48)
        shake = shake_env * (sin(tau * 3.8 * (t - 2.98)) - 0.30 * sin(tau * 7.6 * (t - 2.98)))

        # Pelvis shifts weight organically on flagstones: kicks back on shock, heaves & braces visibly during panting, surges on push-up!
        pelvis = pelvis0 + Vector((
            -22.0 * slump_base + 14.0 * sp1_0 - 11.0 * heave,
            14.0 * slump_base + 18.0 * sh_0 + 13.0 * sp2_0 - 20.0 * pu_0 + 11.0 * heave,
            0.0,
        ))

        # Deeply crumpled, grounded sideways S-coil slump silhouette (ZERO stretched-out flat garden-hose look!):
        #   spine_01..02 bow hard right & stay grounded-heavy;
        #   spine_03..05 fold back across left in an agonized muscular S-hunch;
        #   spine_06..neck..head crane forward-center so the wide glowing amber throat sits squarely at Z ~ 115cm!
        stun_fp = [12.0, 24.0, 42.0, 40.0, 24.0, 10.0, 8.0, 18.0]
        stun_fy = [-46.0, -56.0, -34.0, 6.0, 32.0, 24.0, 10.0, 0.0]
        stun_r  = [16.0, 28.0, 30.0, 22.0, 14.0, 10.0, 8.0, 6.0]
        # Bold, unmistakable labored panting/choking chest-heave profile (torso visibly pumps while head stays shootable!)
        heave_dp = [4.0, 11.0, 18.0, 17.0, 11.0, 2.0, -5.0, +6.0]
        heave_dy = [-9.0, -12.0, -7.0, 3.0, 9.0, 7.0, 3.0, 0.0]

        fy, fp, frolls = [], [], []
        for i in range(8):
            k = i / 7.0
            # Base-to-tip 20ms/seg wave: chest buckles FIRST on collapse AND pushes up FIRST on recovery!
            s_i = eval_slump(t - 0.020 * i)
            # Head-to-chest sonic whiplash (i=7 struck first!)
            sh_i = self.shock(t - 0.016 * (7 - i))
            # Floor-catch damped bounce ripples upward from chest to head!
            cb_i = self.catch_bounce(t - 0.018 * i)
            # Spasm 1 travels HEAD -> CHEST (acoustic earshock flinch)
            sp1_i = self.spasm1(t - 0.017 * (7 - i))
            # Spasm 2 travels BELLY -> THROAT (retching resonance surge!)
            sp2_i = self.spasm2(t - 0.020 * i)
            # Breathing heave lags visibly up the armored ribcage
            h_lag = ((0.5 - 0.5 * cos(tau * (h_phase - 0.09 * k))) ** 1.75 - 0.36) * alive_win
            # Restless agonized figure-8 sway (alive & tormented, while aim_guard keeps throat centered!)
            wob_y = sin(tau * (t - 0.45) / 1.32 - 0.55 * k) * alive_win
            wob_r = cos(tau * (t - 0.45) / 1.32 - 0.65 * k) * alive_win
            # Head-shake whip lag concentrated on upper neck & head during recovery
            shk_i = (
                pulse(t - 0.015 * (7 - i), 2.98, 3.09, 3.30, 3.48)
                * sin(tau * 3.8 * (t - 0.015 * (7 - i) - 2.98))
            )

            p_deg = degrees(fp0[i]) * (1.0 - s_i) + stun_fp[i] * s_i
            p_deg += (
                (26.0 * sh_i * (0.25 + 0.75 * k))
                + (-9.5 * cb_i * (0.4 + 0.6 * k))
                + (heave_dp[i] * h_lag)
                + (12.0 * sp1_i * (0.3 + 0.7 * k))
                + (17.0 * sp2_i * (0.35 + 0.65 * sin(pi * (0.15 + 0.75 * k))))
            ) * end_fade

            # Keep throat_core inside compact FPS aiming cone while torso & neck writhe vigorously!
            aim_guard = 1.0 - 0.62 * (k * k) * alive_win
            y_deg = degrees(fy0[i]) * (1.0 - s_i) + stun_fy[i] * s_i
            y_deg += (
                (-28.0 * sh_i * (0.2 + 0.8 * k))
                + (heave_dy[i] * h_lag)
                + (-18.0 * sp1_i * (0.4 + 0.6 * k) * aim_guard)
                + (12.0 * sp2_i * sin(pi * k))
                + (13.0 * wob_y * (0.3 + 0.7 * k) * aim_guard)
                + (34.0 * shk_i * (0.15 + 0.85 * k * k))
            ) * end_fade

            r_deg = stun_r[i] * clamp(s_i)
            r_deg += (
                (-28.0 * sh_i * (0.2 + 0.8 * k))
                + (14.0 * h_lag * (0.4 + 0.6 * k))
                + (-24.0 * sp1_i * (0.3 + 0.7 * k))
                + (16.0 * sp2_i * (0.3 + 0.7 * k))
                + (15.5 * wob_r * (0.25 + 0.75 * k))
                + (28.0 * shk_i * (0.15 + 0.85 * k * k))
            ) * end_fade

            fp.append(radians(p_deg))
            fy.append(radians(y_deg))
            frolls.append(radians(r_deg))

        # Continuously Alive, Restless Grounded Rear Body & Bronze Tail (ZERO dead/static tail!):
        #   - Flanks tighten into a bold grounded S-brace on collapse;
        #   - Continuous agonized ground-scraping writhe (0.75Hz traveling coil wave) + breathing shift;
        #   - Spasm 1 & 2 whip-scrape the 9 ribbed tail rings & heavy bronze mace ~45cm sideways on the stones!
        by, bp, brolls = [], [], []
        for i in range(21):
            s = i / 20.0
            sl_lag = eval_slump(t - 0.24 * s)
            sh_lag = self.shock(t - 0.30 * s)
            sp1_lag = self.spasm1(t - 0.34 * s)
            sp2_lag = self.spasm2(t - 0.26 * (1.0 - s))
            pu_lag = self.push_up(t - 0.18 * s)
            h_bwd = ((0.5 - 0.5 * cos(tau * (h_phase - 0.28 * s))) ** 1.75 - 0.36) * alive_win
            # Continuous slow tormented serpentine ground-writhe during stunned window!
            writhe_bwd = sin(tau * (t - 0.45) / 1.38 - 3.6 * s) * alive_win

            mass_damp = 1.0 - 0.42 * smooth(0.72, 1.0, s)
            yaw_add = (
                32.0 * sl_lag * sin(tau * s + 0.25)
                + 18.0 * sh_lag * cos(tau * s)
                + 18.0 * h_bwd * sin(tau * s)
                + 17.0 * writhe_bwd * (0.45 + 0.55 * sin(pi * s))
                + 30.0 * sp1_lag * sin(tau * s * 1.15 - 0.3)
                - 20.0 * sp2_lag * sin(pi * s)
                - 20.0 * pu_lag * sin(pi * s)
            ) * mass_damp * end_fade
            by.append(by0[i] + radians(yaw_add))

            # Strictly grounded on flagstones; subtle strained dorsal tension ripple on mid-tail rings during spasms
            if 10 <= i <= 17:
                rk = (i - 10) / 7.0
                tension = max(0.0, sp1_lag) * 8.5 + max(0.0, sp2_lag) * 6.5 + max(0.0, sh_lag) * 7.0
                bp.append(radians(tension * sin(pi * rk) * end_fade))
            else:
                bp.append(0.0)

            brolls.append(radians(
                (24.0 * sl_lag * sin(pi * s) + 16.0 * h_bwd * sin(pi * s)
                 + 12.0 * writhe_bwd * sin(pi * s) + 18.0 * sp1_lag * sin(pi * s))
                * (1.0 - 0.45 * s) * end_fade
            ))

        # Alive choking/gasping jaw: ripped wide on shock -> pumps visibly (-33° <-> -45°) with each dry heave ->
        # SNAPS SHUT (+15° fierce clench!) at 3.04s during tinnitus head-shake -> predatory hiss into Idle!
        jaw_base = interp(t, [
            (0.00, jaw0), (0.10, -44.0), (0.36, -42.0), (0.50, -37.0),
            (2.90, -38.0), (3.04, +15.0), (3.15, +13.0),
            (3.29, -22.0), (3.44, -12.0), (3.60, jaw0),
        ])
        jaw = clamp(jaw_base - (8.0 * heave + 6.0 * sp1_0 + 7.5 * sp2_0) * alive_win, -45.0, +16.0)
        tongue = (
            (18.0 * slump_base + 6.0 * heave + 7.0 * sp2_0) * end_fade,
            (16.0 * sin(tau * 2.4 * t) * alive_win + 20.0 * shake) * end_fade,
            (-26.0 * slump_base - 8.0 * heave - 8.0 * sp1_0) * end_fade,
            (-22.0 * cos(tau * 2.4 * t) * alive_win - 22.0 * shake) * end_fade,
        )
        apply_serpent_pose(self.arm, self.M, pelvis, fy, fp, by, bp, jaw, tongue, fwd_rolls=frolls, bwd_rolls=brolls)


# --- 09A. A_Belltail_HitReact (V2 · 0.68s once): Organic Sharp Flinch + Chest Compression + Staggered Gaze Recovery ---
class ClipHitReact(ClipBase):
    name = "A_Belltail_HitReact"
    duration = 0.68
    loop = False
    events = {"impact_peak": 0.13, "chest_absorb": 0.20, "gaze_reacquire": 0.56}

    def __init__(self, arm, M):
        super().__init__(arm, M)
        # Fast sharp head jolt (high freq) + heavier delayed chest/body compression (lower freq!)
        self.head_jolt = step_dynamics(self.duration, [(1.0, (0.00, 0.075, 0.125, 0.26))], 9.0, 0.54)
        self.chest_dip = step_dynamics(self.duration, [(1.0, (0.03, 0.14, 0.21, 0.42))], 5.8, 0.72)

    def pose(self, u: float):
        t = u * self.duration
        pelvis0, fy0, fp0, by0, bp0, jaw0 = combat_stance_params()
        hj = self.head_jolt(t)
        cd = self.chest_dip(t)
        fade = 1.0 - smooth(0.52, 0.68, t)

        # Heavy pelvis absorbs backward impulse strictly on floor Z=0
        pelvis = pelvis0 + Vector((-7.0 * cd * fade, 16.0 * cd * fade, 0.0))

        # Head jerks sharply up-left-back first; towering cobra chest compresses downward 20ms later to absorb shock;
        # then chest rebounds first and blind head snaps back onto target!
        dp_chest = [-8.0, -14.0, -10.0, -4.0, +8.0, +14.0, +16.0, +18.0]
        fy, fp, frolls = [], [], []
        for i in range(8):
            k = i / 7.0
            j_i = self.head_jolt(t - 0.012 * (7 - i)) * fade
            c_i = self.chest_dip(t - 0.015 * i) * fade
            p = fp0[i] + radians(dp_chest[i] * (0.55 * j_i + 0.45 * c_i))
            y = fy0[i] + radians((-28.0 * j_i + 6.0 * c_i) * (0.25 + 0.75 * k))
            r = radians((-22.0 * j_i + 5.0 * c_i) * (0.20 + 0.80 * k))
            fp.append(p)
            fy.append(y)
            frolls.append(r)

        # Grounded rear plates absorb traveling damped ripple; heavy tail hammer stays planted on stones!
        by, bp = list(by0), [0.0] * 21
        for i in range(21):
            s = i / 20.0
            w_lag = self.chest_dip(t - 0.22 * s) * fade
            anchor = 1.0 - smooth(0.65, 0.96, s) * 0.80
            by[i] += radians(8.5 * w_lag * sin(tau * s) * anchor)

        # Pain gasp on impact -> angry clench on recovery
        jaw = interp(t, [
            (0.00, jaw0), (0.09, -28.0), (0.17, -25.0),
            (0.36, +4.0), (0.52, -13.0), (0.68, jaw0),
        ])
        tongue = (8.0 * hj * fade, -14.0 * hj * fade, -14.0 * hj * fade, 0.0)
        apply_serpent_pose(self.arm, self.M, pelvis, fy, fp, by, bp, jaw, tongue, fwd_rolls=frolls)


# --- 09B. A_Belltail_Pushback (V2 · 1.10s once): Knockdown-Immune Grounded Pushback & Heavy Brake Recovery! ---
# Matches ADrownedNunLord::GroundedPush / ALoadbearerLord::GroundedPush (TryStartMonsterKnockdown -> ReceiveDirectedKnockback).
# Actor's real world horizontal slide is owned by UMonsterCombatComponent::ReceiveDirectedKnockback; clip authors
# heavy backward stagger recoil, grounded Z-coil brake anchoring on flagstones, and defiant cobra re-rise!
class ClipPushback(ClipBase):
    name = "A_Belltail_Pushback"
    duration = 1.10
    loop = False
    events = {"push_impact": 0.06, "brake_anchor": 0.32, "brake_stop": 0.62, "re_rise": 0.82, "settled": 1.06}

    def __init__(self, arm, M):
        super().__init__(arm, M)
        self.shove = step_dynamics(self.duration, [(1.0, (0.00, 0.12, 0.26, 0.56))], 5.4, 0.72)
        self.brake = step_dynamics(self.duration, [(1.0, (0.18, 0.36, 0.58, 0.84))], 4.8, 0.80)
        self.head_whip = step_dynamics(self.duration, [(1.0, (0.00, 0.09, 0.16, 0.34))], 8.2, 0.52)

    def pose(self, u: float):
        t = u * self.duration
        pelvis0, fy0, fp0, by0, bp0, jaw0 = combat_stance_params()

        sh = self.shove(t)
        br = self.brake(t)
        hw = self.head_whip(t)
        fade = 1.0 - smooth(0.92, 1.10, t)
        # Defiant head-shake on recovery (0.76 -> 1.05s)
        shake = pulse(t, 0.72, 0.84, 0.94, 1.08) * sin(tau * 3.8 * (t - 0.72))

        # Local body recoil compression (34cm back during shove -> pulls forward on brake stop; real world slide owned by C++!)
        pelvis = pelvis0 + Vector((10.0 * sh * fade, 36.0 * sh * fade - 8.0 * br * fade, 0.0))

        # Forward cobra chest gets blasted BACK & DOWN (spine_01..03 forced back past 105° while upper neck curls defensively),
        # then during brake (0.35..0.65s) drops low & forward to dig bronze chest plates against momentum, then surges back upright!
        shove_target_p = [18.0, 52.0, 96.0, 114.0, 96.0, 56.0, 28.0, 18.0]  # Blasted backward!
        brake_target_p = [22.0, 48.0, 62.0,  54.0, 32.0,  6.0, -8.0, -10.0] # Low braced stance fighting slide!

        fy, fp, frolls = [], [], []
        for i in range(8):
            k = i / 7.0
            sh_i = self.shove(t - 0.014 * i) * fade
            br_i = self.brake(t - 0.016 * (7 - i)) * fade
            hw_i = self.head_whip(t - 0.010 * (7 - i)) * fade
            p_idle = degrees(fp0[i])
            # Blend idle -> blasted backward -> braced low brake -> staggered re-rise
            w_s = clamp(sh_i * 0.95)
            w_b = clamp(br_i * 0.85) * (1.0 - 0.65 * w_s)
            p_cur = p_idle * (1.0 - w_s - w_b) + shove_target_p[i] * w_s + brake_target_p[i] * w_b
            p_cur += (10.0 * hw_i * k)
            y_cur = degrees(fy0[i]) + ((24.0 * hw_i - 16.0 * br_i + 20.0 * shake) * (0.25 + 0.75 * k)) * fade
            r_cur = ((22.0 * hw_i - 12.0 * br_i + 15.0 * shake) * (0.20 + 0.80 * k)) * fade
            fp.append(radians(p_cur))
            fy.append(radians(y_cur))
            frolls.append(radians(r_cur))

        # Grounded Z-Coil Brake: Rear 10 plates + 9 tail rings & heavy bronze hammer widen into a dramatic grounded
        # serpentine brake brace on the flagstones (100% FLAT Z=0, NEVER lifted or knocked off feet!)
        by, bp, brolls = [], [0.0] * 21, []
        for i in range(21):
            s = i / 20.0
            b_lag = self.brake(t - 0.16 * s) * fade
            s_lag = self.shove(t - 0.20 * s) * fade
            # Widen S-curve amplitude sharply on stones to visually sell heavy friction braking!
            z_brace = 26.0 * b_lag * sin(tau * s + 0.35) + 12.0 * s_lag * cos(tau * s)
            by.append(by0[i] + radians(z_brace * (1.0 - 0.35 * s)))
            brolls.append(radians(12.0 * b_lag * sin(pi * s)))

        jaw = interp(t, [
            (0.00, jaw0), (0.08, -34.0), (0.24, -32.0), (0.48, -14.0),
            (0.68, +10.0), (0.86, -18.0), (1.10, jaw0),
        ])
        tongue = (12.0 * hw * fade, 14.0 * shake, -18.0 * hw * fade, -18.0 * shake)
        apply_serpent_pose(self.arm, self.M, pelvis, fy, fp, by, bp, jaw, tongue, fwd_rolls=frolls, bwd_rolls=brolls)


# --- 10. A_Belltail_Death (V4 · 2.80s once): Mortal S-Thrash -> Staggered Coiled Buckling Collapse -> High Tail-Hammer Crash -> Final Exhale ---
class ClipDeath(ClipBase):
    name = "A_Belltail_Death"
    duration = 2.80
    loop = False
    events = {
        "mortal_snap": 0.14,
        "death_thrash": 0.52,
        "chest_slam": 1.24,
        "head_slam": 1.48,
        "tail_nerve_snap": 1.38,
        "hammer_crash": 1.92,
        "final_exhale": 2.28,
        "rest": 2.72,
    }

    def __init__(self, arm, M):
        super().__init__(arm, M)
        # 1) Lethal initial strike recoil
        self.lethal_snap = step_dynamics(self.duration, [(1.0, (0.00, 0.08, 0.16, 0.34))], 8.4, 0.52)
        # 2) Heavy armored ribcage crash at 1.24s
        self.chest_thud = step_dynamics(self.duration, [(1.0, (1.20, 1.24, 1.27, 1.40))], 6.6, 0.40)
        # 3) Lagging heavy bronze skull whip-slam at 1.48s (with realistic damped floor bounce!)
        self.head_thud = step_dynamics(self.duration, [(1.0, (1.44, 1.48, 1.51, 1.64))], 7.4, 0.38)
        # 4) Heavy solid bronze bell-hammer freefall crash at 1.92s (with metallic rebound & shockwave!)
        self.hammer_thud = step_dynamics(self.duration, [(1.0, (1.88, 1.92, 1.95, 2.10))], 6.2, 0.36)
        # 5) Faint dying terminal nerve twitch on tail rings at 2.30s
        self.end_twitch = step_dynamics(self.duration, [(1.0, (2.24, 2.30, 2.34, 2.48))], 8.0, 0.56)

    def pose(self, u: float):
        t = u * self.duration
        pelvis0, fy0, fp0, by0, bp0, jaw0 = combat_stance_params()

        # Beat 1 (0.00 -> 0.86s): Violent mortal impact snap + sweeping left-to-right skyward death-thrash!
        snap = self.lethal_snap(t)
        # Sweeps sharply LEFT (-1.0 @ 0.24s) then whips hard RIGHT (+1.0 @ 0.68s) before power snaps off!
        thrash_dir = interp(t, [
            (0.00,  0.00), (0.14, -0.82), (0.28, -1.00), (0.44, -0.15),
            (0.62, +0.92), (0.76, +1.00), (0.98, +0.42), (1.26,  0.00), (2.80, 0.00),
        ])
        agony_arch = pulse(t, 0.02, 0.22, 0.58, 0.96)
        shiver = pulse(t, 0.14, 0.34, 0.72, 1.05) * sin(tau * 8.5 * t)

        # Beat 2 (0.78 -> 1.64s): Staggered two-stage gravity collapse (ribcage buckles 0.24s BEFORE skull!)
        # Evaluated with progressive base-to-tip inertia lag so spine bends & curls organically (ZERO flagpole fall!)
        def eval_fall(tau_t: float) -> float:
            return interp(tau_t, [
                (0.00, 0.00), (0.74, 0.00), (0.92, 0.14), (1.06, 0.44),
                (1.18, 0.84), (1.24, 1.00), (1.32, 0.93), (1.42, 1.00), (2.80, 1.00),
            ])

        # Beat 4 (2.05 -> 2.62s): Final slow dying exhale & corpse settle (alive until final breath!)
        exhale = smoother(2.04, 2.58, t)
        side_roll_pelvis = smoother(0.76, 1.48, t)
        ct = self.chest_thud(t)
        ht = self.head_thud(t)
        hmt = self.hammer_thud(t)
        tw = self.end_twitch(t)

        # Pelvis bucks back-left on mortal snap, then shifts heavily right & slightly up (+6.5cm flank thickness) as body topples!
        pelvis = pelvis0 + Vector((
            -16.0 * snap + 14.0 * thrash_dir + 42.0 * side_roll_pelvis + 3.0 * exhale,
            24.0 * snap + 16.0 * side_roll_pelvis - 6.0 * thrash_dir,
            6.5 * side_roll_pelvis + 0.8 * exhale,
        ))

        # Forward cobra chain:
        #   - Beat 1: Rears & whips violently left -> right across the sky in real serpentine agony;
        #   - Beat 2: Ribcage (spine_01..04) folds sideways and slams stones @ 1.24s while neck & heavy skull
        #             lag 0.24s behind, curling into an organic dead-snake S-hook (dead_fy_deg) and whipping
        #             hard onto the flagstones @ 1.48s with a crisp damped skull rebound!
        #   - Beat 4: Slowly deflates +8° deeper onto its right flank during final dying exhale!
        roar_add_p  = [4.0, 10.0, 16.0, 20.0, 24.0, 28.0, 30.0, 34.0]
        # Natural curled dead-snake S-loop resting in forward-right (+X, -Y) quadrant (ZERO straight pipe!)
        dead_fy_deg = [26.0, 52.0, 74.0, 82.0, 64.0, 32.0, -4.0, -28.0]
        fy, fp, frolls = [], [], []
        for i in range(8):
            k = i / 7.0
            # TRUE TWO-STAGE INERTIA LAG (0.24s from spine_01 to head -> organic buckling & skull whip-slam!):
            lag_fall = 0.034 * i
            f_i = eval_fall(t - lag_fall)
            # Whip lag during left-to-right skyward death-thrash (chest leads head by 0.10s!)
            th_i = interp(t - 0.015 * i, [
                (0.00,  0.00), (0.14, -0.82), (0.28, -1.00), (0.44, -0.15),
                (0.62, +0.92), (0.76, +1.00), (0.98, +0.42), (1.26,  0.00), (2.80, 0.00),
            ])
            sn_i = self.lethal_snap(t - 0.014 * (7 - i))

            # Pitch: towering cobra -> agonized skyward back-arch -> staggered gravity drop to floor (0°) + bounce!
            p_idle = degrees(fp0[i])
            # Mid-fall neck bow: neck briefly arches slightly upward as chest drops under it (authentic limp arc!)
            limp_bow = 16.0 * sin(pi * clamp(f_i)) * (k * k) * (1.0 - smooth(1.36, 1.54, t))
            bounce_z = (
                4.5 * max(0.0, ct) * (1.0 - k) * sin(pi * (0.2 + 0.6 * k))
                + 8.0 * max(0.0, ht) * (k * k)
                + 1.8 * max(0.0, hmt) * (1.0 - 0.6 * k)  # faint floor vibration from hammer crash!
            )
            p_cur = p_idle * (1.0 - f_i) + (roar_add_p[i] * agony_arch + 12.0 * sn_i * k) * (1.0 - 0.85 * f_i)
            p_cur += limp_bow + bounce_z

            # Yaw: violent left-to-right death-thrash -> curls deeply into organic dead S-hook on stones!
            y_cur = degrees(fy0[i]) * (1.0 - f_i) + (dead_fy_deg[i] + 3.5 * exhale * (0.4 + 0.6 * k)) * f_i
            y_cur += (48.0 * th_i * (0.25 + 0.75 * k) - 18.0 * sn_i * k + 3.5 * shiver * k) * (1.0 - 0.88 * f_i)
            # Subtle head skid outward right after skull impact (1.48 -> 1.72s)
            y_cur += (-5.5 * smooth(1.46, 1.74, t) * (k * k))

            # Roll: twists wildly during thrash -> topples onto right bronze flank (+86° -> +94° on final exhale!)
            r_fall = smoother(0.72 + 0.045 * i, 1.30 + 0.048 * i, t)
            r_cur = (
                (86.0 + 8.0 * exhale) * r_fall
                + (42.0 * th_i * (0.25 + 0.75 * k) - 24.0 * sn_i * k) * (1.0 - r_fall)
                + 6.0 * ht * (k * k)
            )
            fp.append(radians(p_cur))
            fy.append(radians(y_cur))
            frolls.append(radians(r_cur))

        # Rear Body & Massive Bronze Tail:
        #   - Beat 1 (0.20 -> 1.38s): Mid-body coils & writhes dramatically across the flagstones while the 9 ribbed
        #     bronze tail rings + heavy hammer WHIP HIGH UP into a dramatic scorpion death-curl (Z ~ 180 cm!),
        #     quivering with dying tension + one sharp nerve-snap kink at 1.36s!
        #   - Beat 3 (1.42 -> 1.92s): Nerves fail! Accelerating gravity t^2 FREEFALL while uncurling diagonally
        #     outward across the stones -> HEAVY BRONZE HAMMER FLOOR CRASH @ 1.92s with weighty dead-metal bounce!
        #   - Beat 4 (2.24 -> 2.48s): Faint terminal nerve-twitch shudder in tail rings before complete silence!
        tail_spasm_lift = interp(t, [
            (0.00, 0.00), (0.18, 0.00), (0.42, 0.44), (0.72, 0.86),
            (1.02, 0.96), (1.28, 0.94), (1.37, 1.05),  # final sharp nerve-snap kink at apex!
            (1.50, 0.96), (1.66, 0.72), (1.79, 0.30), (1.88, 0.04),
            (1.92, 0.00), (2.01, 0.21), (2.11, 0.02), (2.18, 0.00), (2.80, 0.00),
        ])
        # Diagonal sprawl uncurl during freefall (curls LEFT -42° in air -> sprawls OUTWARD +22° onto stones!)
        tail_air_curl = pulse(t, 0.20, 0.68, 1.38, 1.88)
        tail_sprawl   = smoother(1.44, 2.02, t)
        tail_quiver   = pulse(t, 0.78, 0.96, 1.28, 1.46) * sin(tau * 11.0 * t)

        by, bp, brolls = [], [], []
        for i in range(21):
            s = i / 20.0
            # Mid-body writhe during death-thrash -> relaxes outward into heavy sprawled flank coil!
            writhe = (
                26.0 * thrash_dir * sin(tau * s - 0.4) * (1.0 - smoother(1.10, 1.65, t))
                + 12.0 * snap * cos(tau * s)
            )
            relax_i = smoother(0.86 + 0.30 * s, 1.88 + 0.32 * s, t)
            # Final sprawled resting floor curve (noticeably uncurled & heavier than coiled Idle!)
            dead_by = by0[i] * 0.72 + radians(22.0 * sin(pi * s) + 18.0 * smooth(0.45, 1.0, s))
            y_val = by0[i] * (1.0 - relax_i) + dead_by * relax_i + radians(writhe)

            if i < 8:
                # abdomen_01..08 stay heavy on stones, only slight recoil heave from chest slam & hammer crash!
                bp.append(0.0)
            elif i < 10:
                # abdomen_09..10 ramp up slightly as tail base lifts into scorpion death curl
                ak = (i - 7) / 3.0
                p_deg = 16.0 * ak * tail_spasm_lift
                bp.append(radians(p_deg))
            else:
                # 9 ribbed bronze tail rings + rigid bronze mace whip high into scorpion death-curl,
                # then plummet diagonally under true gravity acceleration to CRASH on the stones @ 1.92s!
                rk = (i - 10) / 10.0
                # Slight base-to-tip lag during crash so proximal rings hit slightly before the heavy mace slams!
                lift_i = interp(t - 0.045 * rk, [
                    (0.00, 0.00), (0.18, 0.00), (0.42, 0.44), (0.72, 0.86),
                    (1.02, 0.96), (1.28, 0.94), (1.37, 1.05),
                    (1.50, 0.96), (1.66, 0.72), (1.79, 0.30), (1.88, 0.04),
                    (1.92, 0.00), (2.01, 0.21), (2.11, 0.02), (2.18, 0.00), (2.80, 0.00),
                ])
                # Arched scorpion profile: climbs steep (52° at mid-rings) then curls slightly forward at tip (32°)!
                arch_p = (26.0 + 36.0 * sin(pi * min(1.0, rk * 0.88))) * lift_i
                # Hammer crash shockwave travels backward from mace (rk=1) into mid-tail rings!
                h_reb = self.hammer_thud(t - 0.08 * (1.0 - rk))
                p_deg = arch_p + 10.5 * max(0.0, h_reb) * (0.3 + 0.7 * rk)
                bp.append(radians(max(0.0, p_deg)))

                # Dramatic airborne left-curl -> diagonal outward crash sprawl + faint terminal nerve twitch!
                y_val += radians(
                    (-44.0 * tail_air_curl * (0.35 + 0.65 * rk))
                    + (18.0 * tail_sprawl * rk)
                    + (6.0 * tail_quiver * rk)
                    + (13.0 * tw * sin(pi * rk))
                )
            by.append(y_val)

            # Rear body rolls heavily onto right side behind the collapsed chest (fades toward stable bronze mace)
            r_bwd = smoother(0.84 + 0.44 * s, 1.88 + 0.36 * s, t)
            brolls.append(radians(
                (76.0 + 6.0 * exhale) * r_bwd * (1.0 - 0.55 * smooth(0.45, 1.0, s))
                + 18.0 * tail_air_curl * smooth(0.45, 1.0, s)
            ))

        # Jaw: ripped wide in raw death-shriek (-44°) -> snaps partially shut on skull floor impact @ 1.48s (-14° clack!)
        # -> rebounds slack (-26°) -> slowly drops further open (-35°) during the final dying exhale!
        jaw = interp(t, [
            (0.00, jaw0), (0.14, -44.0), (0.58, -42.0), (1.16, -38.0),
            (1.45, -36.0), (1.50, -14.0), (1.64, -27.0),
            (2.04, -26.0), (2.56, -35.0), (2.80, -35.0),
        ])
        # Limp tongue lolls heavily out across the flagstones during final exhale
        t_out = smoother(1.40, 2.48, t)
        tongue = (
            18.0 * agony_arch + 14.0 * t_out,
            -18.0 * thrash_dir * (1.0 - side_roll_pelvis) + 22.0 * t_out + 6.0 * shiver,
            -26.0 * agony_arch - 18.0 * t_out,
            26.0 * t_out,
        )
        apply_serpent_pose(self.arm, self.M, pelvis, fy, fp, by, bp, jaw, tongue, fwd_rolls=frolls, bwd_rolls=brolls)


# --- 13. A_Belltail_TailGroundSlam (V6.1 · 1.95s once): Overhead Diagonal War-Hammer Chop -> Flush Flagstone Smash (Z=29cm) -> Heavy Flank Drag Return ---
class ClipTailGroundSlam(ClipBase):
    name = "A_Belltail_TailGroundSlam"
    duration = 1.95
    loop = False
    events = {
        "windup_rise": 0.28,
        "apex_rattle": 0.56,
        "chop_drop": 0.68,
        "slam_contact": 0.90,
        "shockwave_emit": 0.91,
        "hammer_stuck_end": 1.28,
        "pry_drag_return": 1.44,
        "recover": 1.88,
    }

    def __init__(self, arm, M):
        super().__init__(arm, M)
        # Massive vertical stone-shattering impact shock @ 0.90s!
        self.slam_shock = step_dynamics(self.duration, [(1.0, (0.885, 0.905, 0.935, 1.06))], 8.0, 0.36)
        # Heavy bronze mace pry-off effort jerk @ 1.32s!
        self.pry_jerk = step_dynamics(self.duration, [(1.0, (1.24, 1.32, 1.40, 1.54))], 6.2, 0.52)
        # Rear ground settle thud when hammer drags back into V2 rest @ 1.72s!
        self.rear_settle = step_dynamics(self.duration, [(1.0, (1.68, 1.72, 1.75, 1.86))], 6.8, 0.44)

    def pose(self, u: float):
        t = u * self.duration
        pelvis0, fy0, fp0, by0, bp0, jaw0 = combat_stance_params()

        # Non-linear timing envelopes:
        # 1) High-tension diagonal skyward hoist (0.04 -> 0.62s) with dramatic 0.10s hang at Z ~ 310cm apex,
        #    then ACCELERATING GRAVITY CHOP straight down to 0.00 (flush on flagstones!) at 0.90s!
        def eval_axe_lift(tau_t: float) -> float:
            return interp(tau_t, [
                (0.00, 0.00), (0.14, 0.14), (0.36, 0.68), (0.52, 0.98),
                (0.62, 1.00), (0.70, 0.90), (0.79, 0.54), (0.86, 0.14),
                (0.895, 0.00), (0.96, 0.11), (1.03, 0.00), (1.26, 0.00),
                # Low heavy pry-up (~22% lift) to drag hammer back around left flank (NEVER shoots back to ceiling!)
                (1.38, 0.24), (1.56, 0.18), (1.69, 0.02), (1.72, 0.00), (1.95, 0.00),
            ])

        # 2) Horizontal flank arc sweep: sweeps rear tail wide LEFT (-95° in air during windup) ->
        #    whips FORWARD right in front of the serpent (-156° @ 0.90s smash!) -> holds embedded on stones ->
        #    drags smoothly back around the left flank into grounded V2 S-coil!
        def eval_flank_arc(tau_t: float) -> float:
            return interp(tau_t, [
                (0.00, 0.00), (0.18, 0.22), (0.48, 0.66), (0.64, 0.74),
                (0.78, 0.92), (0.895, 1.00), (1.28, 1.00),
                (1.46, 0.62), (1.66, 0.18), (1.84, 0.00), (1.95, 0.00),
            ])

        axe_0 = eval_axe_lift(t)
        arc_0 = eval_flank_arc(t)
        crouch_env = pulse(t, 0.04, 0.34, 1.34, 1.84)
        embed_env = pulse(t, 0.88, 0.92, 1.24, 1.38)
        apex_rattle = pulse(t, 0.44, 0.54, 0.64, 0.72) * sin(tau * 15.0 * t)
        end_fade = 1.0 - smooth(1.78, 1.95, t)

        sh = self.slam_shock(t)
        pj = self.pry_jerk(t)

        # Whole-body counter-torque pivot: opens torso slightly RIGHT (+22°) on windup, drives into frontal smash (-18°), recovers cleanly!
        root_yaw = radians(interp(t, [
            (0.00, 0.0), (0.32, +18.0), (0.58, +24.0), (0.76, +4.0),
            (0.90, -16.0), (1.26, -16.0), (1.56, -4.0), (1.84, 0.0), (1.95, 0.0),
        ]))

        # Pelvis shifts firmly right & back to clear the swinging 5m bronze battle-axe cleanly past its left cheek!
        pelvis = pelvis0 + Vector((
            (32.0 * crouch_env + 12.0 * embed_env) * end_fade,
            (18.0 * axe_0 - 34.0 * embed_env + 14.0 * pj) * end_fade,
            0.0,
        ))

        # Front Armored Cobra Torso (Fierce Right-Ducking Anchor — ZERO head/tail overlap!):
        #   - Hunkers low & curves right (+38°..+52° mid-body yaw), head counter-turning left to lock glare straight on target!
        #   - Roars & absorbs seismic stone shock on 0.90s smash, strains during 1.32s pry-out, surges base-to-tip into V2 Idle!
        duck_fp = [18.0, 44.0, 58.0, 48.0, 26.0, 8.0, -2.0, -4.0]
        duck_fy = [32.0, 50.0, 52.0, 36.0, 14.0, 0.0, -6.0, -10.0]
        fy, fp, frolls = [], [], []
        for i in range(8):
            k = i / 7.0
            cr_i = pulse(t - 0.018 * i, 0.04, 0.34, 1.34, 1.82)
            sh_i = self.slam_shock(t - 0.04 - 0.014 * i) * end_fade
            pj_i = self.pry_jerk(t - 0.015 * i) * end_fade
            p_cur = degrees(fp0[i]) * (1.0 - cr_i) + duck_fp[i] * cr_i
            p_cur += (12.0 * axe_0 * k - 12.0 * embed_env * (0.3 + 0.7 * k) + 12.0 * sh_i * k + 9.0 * pj_i * k) * end_fade
            y_cur = degrees(fy0[i]) * (1.0 - cr_i) + duck_fy[i] * cr_i
            y_cur += (-8.0 * embed_env * k + 8.0 * sh_i * k) * end_fade
            r_cur = (22.0 * cr_i * (0.3 + 0.7 * k) - 14.0 * pj_i * k + 10.0 * sh_i * k) * end_fade
            fp.append(radians(p_cur))
            fy.append(radians(y_cur))
            frolls.append(radians(r_cur))

        # Backward 21-Bone Overhead Diagonal Executioner War-Hammer Chain:
        #   - Windup Peak (t=0.58s): Soars high diagonally left (`Z ~ 315cm`, 100% framed & clear of head!)
        #   - Ground Smash (t=0.90s): Chops vertically down to `pitch = 0°` while `yaw` wraps smoothly around the left
        #     flank to `-162°` -> SOLID BRONZE MACE SMASHES FLUSH ON FLAGSTONES (`Z = 29.1cm`) RIGHT IN FRONT OF SNOUT!
        #   - Return (1.30->1.88s): Pries 70cm off floor and drags cleanly back around left flank into V2 rest (ZERO ceiling pop!)
        # Per-segment target floor-flush yaw curve at full frontal smash (curves smoothly around left flank to point dead forward -Y!):
        smash_by_deg = [
            # abdomen_01..10: curves smoothly out LEFT (-38° -> -134°) keeping generous ~1.4m clearance from ducking chest!
            -38, -56, -74, -92, -108, -122, -134, -144, -150, -154,
            # tail_01..09: drives straight forward (-156°..-164° -> aiming directly toward -Y in front of head!)
            -156, -158, -160, -162, -163, -164, -164, -163, -162,
            # hammer_neck, hammer: bronze striker smashes straight forward onto the player's flagstones!
            -162, -162,
        ]
        # Skyward chop arch pitch profile at peak windup (abdomen arches up, tail & hammer soar to Z ~ 315cm!)
        chop_p_deg = [
            0, 4, 12, 24, 38, 50, 60, 66, 70, 72,
            70, 66, 60, 52, 44, 36, 28, 22, 16,
            12, 10,
        ]

        by, bp, brolls = [], [], []
        for i in range(21):
            s = i / 20.0
            # Tiny 30ms base-to-tip whip lag during downward chop ONLY (zero late-landing drift: tip hits right at 0.90s!)
            chop_lag = 0.030 * s if (0.62 <= t <= 0.89) else 0.0
            lift_i = eval_axe_lift(t - chop_lag)
            arc_i = eval_flank_arc(t - 0.04 * s * (1.0 - embed_env))
            sh_b = self.slam_shock(t - 0.08 * (1.0 - s)) * end_fade
            rs_b = self.rear_settle(t - 0.06 * (1.0 - s)) * end_fade
            pj_b = self.pry_jerk(t - 0.06 * s) * end_fade

            # Smooth horizontal wrap around left flank: Idle -> Diagonal Sky Hoist -> Frontal Smash -> Flank Drag -> Idle!
            y_deg = degrees(by0[i]) * (1.0 - arc_i) + smash_by_deg[i] * arc_i
            if i >= 10:
                rk = (i - 10) / 10.0
                # Slight cock-back lag in yaw before chop + apex bronze rattle!
                y_deg += (16.0 * axe_0 * rk + 12.0 * apex_rattle * rk) * end_fade
            by.append(radians(y_deg))

            # Vertical elevation: rises smoothly to Z~315cm -> slams flush to 0° @ 0.90s -> crisp dead-metal bounce -> low pry drag!
            p_deg = chop_p_deg[i] * lift_i
            if i >= 10:
                rk = (i - 10) / 10.0
                p_deg += (7.5 * max(0.0, sh_b) * (0.35 + 0.65 * rk))
                p_deg += (6.0 * max(0.0, rs_b) * rk * (1.0 - embed_env))
                p_deg += (8.0 * max(0.0, pj_b) * rk * smooth(1.22, 1.44, t))
            bp.append(radians(max(0.0, p_deg)))
            # Dynamic axe-swing banking roll!
            brolls.append(radians((-22.0 * lift_i * sin(pi * s) - 16.0 * embed_env * sin(pi * s)) * end_fade))

        # Jaw: opens menacingly on skyward hoist -> roars wide (-40°) on 0.90s stone smash -> clenches straining (+12°) on pry-out -> V2 Idle!
        jaw = interp(t, [
            (0.00, jaw0), (0.34, -24.0), (0.60, -22.0), (0.86, -40.0),
            (1.04, -35.0), (1.34, +12.0), (1.56, -18.0), (1.95, jaw0),
        ])
        roar_s = pulse(t, 0.76, 0.88, 1.06, 1.24)
        tongue = (15.0 * roar_s, 14.0 * sin(tau * 7.0 * t) * roar_s, -22.0 * roar_s, -18.0 * sin(tau * 7.0 * t) * roar_s)
        apply_serpent_pose(self.arm, self.M, pelvis, fy, fp, by, bp, jaw, tongue, fwd_rolls=frolls, bwd_rolls=brolls, root_yaw=root_yaw)


# --- 14. A_Belltail_SonicShriek (V6 · 1.85s once): Deep Coiled Inhale -> Exposed-Throat Forward Burst -> 70° Sweeping Sonic Cone Blast! ---
class ClipSonicShriek(ClipBase):
    name = "A_Belltail_SonicShriek"
    duration = 1.85
    loop = False
    # High-risk/high-reward gameplay contract:
    #   inhale_start  @ 0.12s (deep breath & rib swell telegraph)
    #   shriek_start  @ 0.56s (explosive forward cone sonic wave + throat_core 2.0x interrupt weakpoint opens!)
    #   sweep_left    @ 0.72s -> sweep_right @ 1.06s (70° frontal acoustic cone!)
    #   shriek_end    @ 1.28s (weakpoint closes, satisfied snort settle)
    events = {
        "inhale_start": 0.12,
        "shriek_start": 0.56,
        "sweep_left": 0.72,
        "sweep_right": 1.06,
        "shriek_end": 1.28,
        "tail_settle": 1.54,
        "recover": 1.80,
    }

    def __init__(self, arm, M):
        super().__init__(arm, M)
        # Sharp forward acoustic burst recoil @ 0.56s!
        self.burst_kick = step_dynamics(self.duration, [(1.0, (0.50, 0.56, 0.62, 0.78))], 8.8, 0.48)
        # Dual vocal chest-pressure surges during the sustained shriek!
        self.vocal_surge = step_dynamics(self.duration, [
            (1.0, (0.54, 0.66, 0.74, 0.88)),
            (0.9, (0.90, 1.02, 1.10, 1.24)),
        ], 6.4, 0.54)
        self.tail_drop = step_dynamics(self.duration, [(1.0, (1.50, 1.54, 1.57, 1.68))], 7.0, 0.44)

    def pose(self, u: float):
        t = u * self.duration
        pelvis0, fy0, fp0, by0, bp0, jaw0 = combat_stance_params()

        # Beat 1 (0.04 -> 0.52s): Deep coiled rib-swelling inhale (chest pulled WAY back, jaw clamped building pressure!)
        inhale = interp(t, [
            (0.00, 0.00), (0.14, 0.36), (0.38, 0.96), (0.48, 1.00),
            (0.55, 0.12), (0.62, 0.00), (1.85, 0.00),
        ])
        # Beat 2-3 (0.50 -> 1.32s): Explosive forward neck-thrust + sustained sweeping sonic blast!
        blast = interp(t, [
            (0.00, 0.00), (0.48, 0.00), (0.56, 1.00), (1.22, 1.00),
            (1.36, 0.44), (1.58, 0.06), (1.76, -0.02), (1.85, 0.00),
        ])
        # 70° Frontal Cone Sweep during blast: snaps LEFT (-36° @ 0.72s) -> sweeps hard RIGHT (+38° @ 1.06s) -> center!
        cone_sweep = interp(t, [
            (0.00, 0.00), (0.52, 0.00), (0.64, -0.82), (0.74, -1.00),
            (0.89, +0.05), (1.04, +1.00), (1.16, +0.86), (1.30, +0.18), (1.48, 0.00), (1.85, 0.00),
        ])
        # Intense 14 Hz vocal-cord / bronze-carapace acoustic jet tremor!
        jet_vib = pulse(t, 0.52, 0.58, 1.22, 1.34) * sin(tau * 14.0 * t)
        end_fade = 1.0 - smooth(1.68, 1.85, t)

        bk = self.burst_kick(t)
        vs = self.vocal_surge(t)

        # Pelvis drags sharply BACK (+34cm) during inhale -> thrusts aggressively FORWARD (-30cm) on shriek burst!
        pelvis = pelvis0 + Vector((
            (-10.0 * cone_sweep * blast) * end_fade,
            (34.0 * inhale - 30.0 * blast - 10.0 * bk + 8.0 * vs) * end_fade,
            0.0,
        ))

        # Front Cobra Chest & Exposed Resonance Throat:
        #   - Inhale: Pulls neck tightly BACK past 112° like a pressurized acoustic bellows (chin tucked);
        #   - Burst & Sweep: Thrusts low-forward aiming wide-open glowing amber throat (-43°) directly across player plane (Z ~ 142cm!),
        #     with progressive neck-to-head whip lag across the 70° sweep + violent 14Hz sonic shudder!
        inhale_fp = [42.0, 92.0, 114.0, 102.0, 56.0, 10.0, -14.0, -16.0]
        blast_fp  = [24.0, 48.0, 54.0,  36.0, 18.0,  6.0,   4.0,  10.0]
        fy, fp, frolls = [], [], []
        for i in range(8):
            k = i / 7.0
            # Base drives burst forward 14ms/seg ahead of head -> organic explosive throat-pop!
            bl_i = interp(t - 0.014 * i, [
                (0.00, 0.00), (0.48, 0.00), (0.56, 1.00), (1.22, 1.00),
                (1.36, 0.44), (1.58, 0.06), (1.76, -0.02), (1.85, 0.00),
            ])
            in_i = interp(t - 0.010 * i, [
                (0.00, 0.00), (0.14, 0.36), (0.38, 0.96), (0.48, 1.00),
                (0.55, 0.12), (0.62, 0.00), (1.85, 0.00),
            ])
            # Sweep lags slightly up the neck (0.012s/seg) for authentic muscular head-sweep!
            sw_i = interp(t - 0.012 * i, [
                (0.00, 0.00), (0.52, 0.00), (0.64, -0.82), (0.74, -1.00),
                (0.89, +0.05), (1.04, +1.00), (1.16, +0.86), (1.30, +0.18), (1.48, 0.00), (1.85, 0.00),
            ])
            vs_i = self.vocal_surge(t - 0.016 * i) * end_fade
            vib_i = sin(tau * 14.0 * (t - 0.010 * i)) * pulse(t, 0.52, 0.58, 1.22, 1.34)

            p_idle = degrees(fp0[i])
            w_in = clamp(in_i)
            w_bl = clamp(bl_i) * (1.0 - 0.75 * w_in)
            p_cur = p_idle * (1.0 - w_in - w_bl) + inhale_fp[i] * w_in + blast_fp[i] * w_bl
            p_cur += (7.5 * vs_i * sin(pi * (0.2 + 0.7 * k)) + 3.2 * vib_i * k) * end_fade

            y_cur = degrees(fy0[i]) * (1.0 - 0.85 * w_bl) + (38.0 * sw_i * (0.25 + 0.75 * k) + 3.8 * vib_i * k) * end_fade
            r_cur = (22.0 * sw_i * (0.20 + 0.80 * k) + 4.5 * vib_i * k) * end_fade
            fp.append(radians(p_cur))
            fy.append(radians(y_cur))
            frolls.append(radians(r_cur))

        # Rear Body & Sympathetic Resonator Tail:
        #   - Abdomen tightens heavily on flagstones to anchor against jet recoil;
        #   - 9 ribbed bronze tail rings lift cleanly off stones (~35° arch, Z ~ 135cm) vibrating fiercely in sympathetic
        #     acoustic resonance during the shriek, then drop firmly back to grounded V2 rest @ 1.54s!
        tail_res_lift = interp(t, [
            (0.00, 0.00), (0.14, 0.18), (0.44, 0.78), (0.58, 1.00),
            (1.22, 0.96), (1.40, 0.44), (1.51, 0.06), (1.54, 0.00),
            (1.62, 0.12), (1.72, 0.00), (1.85, 0.00),
        ])
        by, bp, brolls = [], [], []
        for i in range(21):
            s = i / 20.0
            td_b = self.tail_drop(t - 0.06 * (1.0 - s)) * end_fade
            # Muscular coil brace on floor + counter-sway against frontal cone sweep!
            brace_y = (22.0 * inhale * sin(tau * s) - 16.0 * blast * cone_sweep * sin(pi * s)) * (1.0 - 0.4 * s)
            ring_vib = (8.5 * jet_vib * ((i - 9) / 11.0)) if i >= 10 else 0.0
            by.append(by0[i] + radians((brace_y + ring_vib) * end_fade))

            if i < 9:
                bp.append(0.0)
            else:
                rk = (i - 9) / 11.0
                p_deg = (16.0 + 26.0 * sin(pi * min(1.0, rk * 0.90))) * tail_res_lift
                p_deg += (4.5 * jet_vib * rk + 5.5 * max(0.0, td_b) * rk) * end_fade
                bp.append(radians(max(0.0, p_deg)))
            brolls.append(radians((14.0 * inhale * sin(pi * s) - 12.0 * cone_sweep * blast * sin(pi * s)) * end_fade))

        # Jaw: clamps tight (+8°) during pressurized inhale -> RIPS wide open (-43°) with 14Hz sonic flutter across blast ->
        # snaps shut (+12° satisfied snort!) @ 1.38s -> V2 Idle!
        jaw_base = interp(t, [
            (0.00, jaw0), (0.16, +4.0), (0.44, +9.0), (0.50, -8.0),
            (0.56, -43.0), (1.22, -42.0), (1.38, +12.0),
            (1.56, -15.0), (1.85, jaw0),
        ])
        jaw = clamp(jaw_base - 2.8 * jet_vib, -45.0, +16.0)
        tongue = (
            (18.0 * blast + 4.0 * jet_vib) * end_fade,
            (16.0 * sin(tau * 11.0 * t) * blast) * end_fade,
            (-26.0 * blast - 5.0 * jet_vib) * end_fade,
            (-22.0 * cos(tau * 11.0 * t) * blast) * end_fade,
        )
        apply_serpent_pose(self.arm, self.M, pelvis, fy, fp, by, bp, jaw, tongue, fwd_rolls=frolls, bwd_rolls=brolls)


# --- 15. A_Belltail_CoilLunge (V6 · 1.65s once): Grounded Z-Accordion Spring Coil -> Explosive Arrow-Spear Pounce -> Curving Skid Brake! ---
# In UE5 C++, `ABelltailSerpentLord` applies grounded forward velocity impulse (~480-680 cm gap closer across 0.48..0.88s)
# synced to `lunge_launch` / `contact` / `skid_brake`, while this FBX authors the full spring-coil -> sleek spear-leap -> curving skid!
class ClipCoilLunge(ClipBase):
    name = "A_Belltail_CoilLunge"
    duration = 1.65
    loop = False
    events = {
        "spring_coil": 0.34,
        "lunge_launch": 0.48,
        "leap_apex": 0.64,
        "contact": 0.78,
        "chest_touchdown": 0.80,
        "hammer_skid_slap": 0.96,
        "skid_brake_end": 1.24,
        "recover": 1.58,
    }

    def __init__(self, arm, M):
        super().__init__(arm, M)
        # Sharp jaw-clamp + chest touchdown shock @ 0.78-0.80s!
        self.land_shock = step_dynamics(self.duration, [(1.0, (0.76, 0.80, 0.84, 0.96))], 8.6, 0.44)
        # Rear bronze hammer slapping back onto flagstones during curved skid @ 0.96s!
        self.skid_slap = step_dynamics(self.duration, [(1.0, (0.92, 0.96, 1.00, 1.14))], 6.8, 0.42)

    def pose(self, u: float):
        t = u * self.duration
        pelvis0, fy0, fp0, by0, bp0, jaw0 = combat_stance_params()

        # Beat 1 (0.00 -> 0.46s): Full-body low horizontal Z-accordion compression (crouched flat on stones!)
        coil = interp(t, [
            (0.00, 0.00), (0.14, 0.44), (0.34, 0.96), (0.45, 1.00),
            (0.52, 0.24), (0.58, 0.00), (1.65, 0.00),
        ])
        # Beat 2 (0.46 -> 0.86s): Explosive spring release into arrow-straight predator spear pounce!
        leap = interp(t, [
            (0.00, 0.00), (0.45, 0.00), (0.52, 0.66), (0.62, 1.00),
            (0.76, 0.98), (0.86, 0.56), (1.02, 0.14), (1.18, 0.00), (1.65, 0.00),
        ])
        # Low skimming pounce arc (lifts pelvis +24cm off stones mid-pounce 0.50->0.80s, then slams down heavy @ 0.80s!)
        air_arc = interp(t, [
            (0.00, 0.00), (0.46, 0.00), (0.55, 0.72), (0.64, 1.00),
            (0.73, 0.68), (0.80, 0.00), (1.65, 0.00),
        ])
        # Beat 3 (0.78 -> 1.32s): Heavy curving momentum belly-skid & serpentine S-brake!
        skid = pulse(t, 0.76, 0.94, 1.12, 1.44)
        end_fade = 1.0 - smooth(1.48, 1.65, t)

        ls = self.land_shock(t)

        # Pelvis compresses sharply BACK (+52cm Y) in accordion coil -> rockets FORWARD (-70cm Y, +24cm Z skim-arc) -> drifts right on skid!
        pelvis = pelvis0 + Vector((
            (-16.0 * coil + 28.0 * skid) * end_fade,
            (52.0 * coil - 70.0 * leap - 20.0 * skid) * end_fade,
            24.0 * air_arc,
        ))

        # Forward Cobra Chain:
        #   - Coil (0.00-0.46s): Hunches tightly into a coiled spring arch (spine_02..03 cocked back + tight horizontal Z-spring!), head locked dead straight!
        #   - Spear Leap (0.48-0.80s): Fires ARROW-STRAIGHT forward at chest height (Z ~ 125cm!), fangs ripped wide -> CLAMPS SHUT @ 0.78s!
        #   - Skid Brake & Re-Rise (0.80-1.65s): Dips low absorbing touchdown momentum & twists right into skid, then surges up base-to-tip!
        coil_fp  = [28.0, 62.0, 74.0, 44.0, 6.0, -14.0, -12.0, -4.0]   # High-tension compressed cobra spring arch!
        coil_fy  = [-48.0, -68.0, -38.0, 22.0, 56.0, 34.0, 8.0, 0.0]   # Tight horizontal viper Z-spring!
        spear_fp = [12.0, 16.0, 12.0,  6.0, 2.0, -2.0, -4.0, -2.0]     # Arrow-straight predator lunge!
        skid_fp  = [14.0, 32.0, 42.0, 34.0, 16.0, 2.0, -6.0, -6.0]

        fy, fp, frolls = [], [], []
        for i in range(8):
            k = i / 7.0
            # Base-to-tip spring uncoil & recovery wave!
            c_i = interp(t - 0.010 * i, [
                (0.00, 0.00), (0.14, 0.44), (0.34, 0.96), (0.45, 1.00),
                (0.52, 0.24), (0.58, 0.00), (1.65, 0.00),
            ])
            l_i = interp(t - 0.012 * i, [
                (0.00, 0.00), (0.45, 0.00), (0.52, 0.66), (0.62, 1.00),
                (0.76, 0.98), (0.86, 0.56), (1.02, 0.14), (1.18, 0.00), (1.65, 0.00),
            ])
            sk_i = pulse(t - 0.018 * i, 0.76, 0.94, 1.12, 1.44)
            ls_i = self.land_shock(t - 0.012 * (7 - i)) * end_fade

            w_c = clamp(c_i)
            w_l = clamp(l_i) * (1.0 - 0.75 * w_c)
            w_s = clamp(sk_i) * (1.0 - w_c - w_l)
            w_id = max(0.0, 1.0 - w_c - w_l - w_s)

            p_cur = degrees(fp0[i]) * w_id + coil_fp[i] * w_c + spear_fp[i] * w_l + skid_fp[i] * w_s
            p_cur += (-6.0 * ls_i * (0.3 + 0.7 * k)) * end_fade

            # Sleek straight arrow during leap -> sharp right-leaning momentum skid!
            y_cur = degrees(fy0[i]) * w_id + coil_fy[i] * w_c + (0.0) * w_l + (26.0 * (0.25 + 0.75 * k)) * w_s
            y_cur += (12.0 * ls_i * k) * end_fade
            r_cur = (-12.0 * w_c * sin(pi * k) + 22.0 * w_s * (0.2 + 0.8 * k) + 10.0 * ls_i * k) * end_fade
            fp.append(radians(p_cur))
            fy.append(radians(y_cur))
            frolls.append(radians(r_cur))

        # Backward 21-Bone Accordion Spring -> Arrow Trail -> Whipping Curved Skid Brake!
        #   - Coil: Tight horizontal Z-accordion folds (±62°) anchored flat on stones like starting blocks!
        #   - Leap: Snaps ARROW-STRAIGHT trailing smoothly behind the airborne pounce (tail hovers Z ~ 55-75cm sleek behind)!
        #   - Skid Brake: Whips wide LEFT-then-RIGHT across the flagstones, slamming heavy bronze hammer down @ 0.96s!
        tail_trail_lift = interp(t, [
            (0.00, 0.00), (0.48, 0.00), (0.58, 0.78), (0.68, 1.00),
            (0.82, 0.82), (0.92, 0.24), (0.96, 0.00),
            (1.04, 0.14), (1.14, 0.00), (1.65, 0.00),
        ])
        by, bp, brolls = [], [], []
        for i in range(21):
            s = i / 20.0
            # Progressive spring release from pelvis (s=0) back to heavy bronze hammer (s=1)!
            l_b = interp(t - 0.10 * s, [
                (0.00, 0.00), (0.45, 0.00), (0.52, 0.66), (0.62, 1.00),
                (0.76, 0.98), (0.86, 0.56), (1.02, 0.14), (1.18, 0.00), (1.65, 0.00),
            ])
            sl_b = self.skid_slap(t - 0.07 * (1.0 - s)) * end_fade
            sk_b = pulse(t - 0.14 * s, 0.76, 0.94, 1.12, 1.44)

            # High-compression horizontal accordion zigzag on coil -> arrow-straight (8% wave) on leap -> wide whip skid!
            coil_zig = radians(62.0 * sin(tau * 1.45 * s + 0.3) * (1.0 - 0.45 * s))
            y_coil = by0[i] * 0.45 + coil_zig
            y_leap = radians(7.0 * sin(tau * s - 4.0 * t))  # Sleek whipping trailing arrow!
            y_skid = by0[i] + radians(-42.0 * sin(tau * s - 0.3) * (1.0 - 0.25 * s))

            w_c = clamp(coil)
            w_l = clamp(l_b) * (1.0 - 0.75 * w_c)
            w_s = clamp(sk_b) * (1.0 - w_c - w_l)
            w_id = max(0.0, 1.0 - w_c - w_l - w_s)
            by.append(by0[i] * w_id + y_coil * w_c + y_leap * w_l + y_skid * w_s)

            # Grounded during coil & skid; sleek low hover trail during airborne spear leap!
            if i < 6:
                bp.append(0.0)
            else:
                rk = (i - 6) / 14.0
                p_deg = (12.0 * sin(pi * min(1.0, rk * 0.85))) * tail_trail_lift + 5.5 * max(0.0, sl_b) * rk
                bp.append(radians(max(0.0, p_deg)))
            brolls.append(radians((-24.0 * sk_b * sin(pi * s) + 10.0 * coil * sin(tau * s)) * end_fade))

        # Jaw: tense parted (-22°) in spring coil -> RIPS WIDE (-41°) during spear pounce -> STEEL-TRAP CLAMP (+17.5°) @ 0.78s!
        jaw = interp(t, [
            (0.00, jaw0), (0.28, -22.0), (0.48, -34.0), (0.66, -41.0),
            (0.74, -36.0), (0.775, +17.5), (0.94, +17.0),
            (1.12, -16.0), (1.36, -12.0), (1.65, jaw0),
        ])
        post_flick = pulse(t, 1.14, 1.24, 1.38, 1.54)
        t_w = sin(tau * 7.5 * t) * post_flick
        tongue = (11.0 * post_flick, 16.0 * t_w, -18.0 * post_flick, -20.0 * t_w)
        apply_serpent_pose(self.arm, self.M, pelvis, fy, fp, by, bp, jaw, tongue, fwd_rolls=frolls, bwd_rolls=brolls)


# =============================================================================
# 5) Bake 60fps Actions, Audit Grounding/Loop-Closure, & Export UE5 Anim FBXs
# =============================================================================

def bake_and_export_clip(arm, clip: ClipBase) -> dict:
    scene = bpy.context.scene
    scene.render.fps = FPS
    n_frames = round(clip.duration * FPS)
    # Looping clips bake frames 0..n_frames-1 (exact wrap u=f/n_frames so frame n_frames == frame 0 cleanly!)
    # One-shot clips bake frames 0..n_frames (inclusive start and end frame!)
    end_frame = (n_frames - 1) if clip.loop else n_frames

    arm.animation_data_clear()
    arm.animation_data_create()
    action = bpy.data.actions.new(name=clip.name)
    action.use_fake_user = True
    arm.animation_data.action = action

    # Collect metrics during bake
    min_joint_z = 1e9
    max_hammer_z = -1e9
    contact_hammer_pos = None
    first_pose_quats = None
    last_pose_quats = None

    for f in range(0, end_frame + 1):
        scene.frame_set(f)
        u = (f / n_frames) if clip.loop else (f / max(1, end_frame))
        clip.pose(u)
        bpy.context.view_layer.update()

        # Keyframe every bone cleanly
        for pb in arm.pose.bones:
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f)
            if pb.name in ("root", "pelvis"):
                pb.keyframe_insert(data_path="location", frame=f)

        # Telemetry: floor safety & bell strike peak reach
        for bn in FWD_CHAIN + BWD_CHAIN:
            h_w = arm.matrix_world @ arm.pose.bones[bn].head
            t_w = arm.matrix_world @ arm.pose.bones[bn].tail
            min_joint_z = min(min_joint_z, h_w.z, t_w.z)
        htip = arm.matrix_world @ arm.pose.bones["tail_hammer_tip"].head
        if htip.z > max_hammer_z:
            max_hammer_z = htip.z
        if "bell_contact" in clip.events and f == round(clip.events["bell_contact"] * FPS):
            contact_hammer_pos = [round(htip.x, 1), round(htip.y, 1), round(htip.z, 1)]

        if f == 0:
            first_pose_quats = {pb.name: pb.rotation_quaternion.copy() for pb in arm.pose.bones}
        if f == end_frame:
            last_pose_quats = {pb.name: pb.rotation_quaternion.copy() for pb in arm.pose.bones}

    # Add gameplay event markers onto the Blender Action!
    for ev_name, ev_sec in clip.events.items():
        m = action.pose_markers.new(ev_name)
        m.frame = round(ev_sec * FPS)

    # Check loop wrap continuity at u=1.0 vs u=0.0 for looping clips
    loop_err_deg = 0.0
    if clip.loop:
        clip.pose(1.0)
        bpy.context.view_layer.update()
        for pb in arm.pose.bones:
            d = abs(pb.rotation_quaternion.dot(first_pose_quats[pb.name]))
            ang = degrees(2.0 * math.acos(min(1.0, d)))
            loop_err_deg = max(loop_err_deg, ang)

    # Export clean UE5 animation-only FBX (matching AbyssalChoir / ChestSerpent proven flags!)
    scene.frame_start = 0
    scene.frame_end = end_frame
    fbx_path = OUT_FBX_DIR / f"{clip.name}.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        object_types={"ARMATURE"},
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        add_leaf_bones=False,
        armature_nodetype="NULL",
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
        path_mode="STRIP",
    )

    return {
        "name": clip.name,
        "duration_s": clip.duration,
        "fps": FPS,
        "frames": end_frame + 1,
        "loop": clip.loop,
        "events_sec": clip.events,
        "min_joint_z_cm": round(min_joint_z, 1),
        "max_hammer_z_cm": round(max_hammer_z, 1),
        "bell_contact_hammer_cm": contact_hammer_pos,
        "loop_wrap_max_deg": round(loop_err_deg, 4),
        "fbx": str(fbx_path),
        "fbx_kb": round(fbx_path.stat().st_size / 1024.0, 1),
    }


def main():
    bpy.ops.wm.open_mainfile(filepath=str(RIG_BLEND))
    scene = bpy.context.scene
    scene.render.fps = FPS
    arm = bpy.data.objects["Armature"]
    metrics = SerpentRigMetrics(arm)

    clip_classes = [
        ClipIdle,
        ClipSlither,
        ClipAwaken,
        ClipFangBite,
        ClipTailHammerSweep,
        ClipBellStrikeWhip,
        ClipResonanceCharge,
        ClipStunLoop,
        ClipStunWeakpointOpen,
        ClipHitReact,
        ClipPushback,
        ClipDeath,
        ClipTailGroundSlam,
        ClipSonicShriek,
        ClipCoilLunge,
    ]

    records = []
    for cls in clip_classes:
        clip = cls(arm, metrics)
        rec = bake_and_export_clip(arm, clip)
        records.append(rec)
        print(
            f"[ANIM_OK] {rec['name']:<32} {rec['duration_s']:.2f}s ({rec['frames']:3d}f) "
            f"minZ={rec['min_joint_z_cm']:5.1f}cm maxHammerZ={rec['max_hammer_z_cm']:5.1f}cm "
            f"loopErr={rec['loop_wrap_max_deg']:.3f}° ({rec['fbx_kb']}KB)",
            flush=True,
        )

    # Leave Idle active at frame 0 when user opens BelltailSerpent_Anims_V1.blend in Blender!
    arm.animation_data.action = bpy.data.actions["A_Belltail_Idle"]
    scene.frame_start = 0
    scene.frame_end = 179
    scene.frame_set(0)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(ANIM_BLEND))

    contract = {
        "rig_blend": str(RIG_BLEND),
        "anim_blend": str(ANIM_BLEND),
        "fps": FPS,
        "total_clips": len(records),
        "clips": records,
    }
    contract_path = OUT_FBX_DIR / "belltail_anim_contract.json"
    contract_path.write_text(json.dumps(contract, indent=2, ensure_ascii=False), encoding="utf-8")
    print("ALL_ANIMS_DONE", len(records), "->", str(ANIM_BLEND), flush=True)


if __name__ == "__main__":
    main()
