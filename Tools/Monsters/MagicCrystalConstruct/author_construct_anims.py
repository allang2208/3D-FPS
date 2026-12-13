"""Blender 5.1 60fps Non-Linear Animation Suite V2 for Phase 2 「魔晶构造体 (MagicCrystalConstruct)」.

V2 Major Upgrade:
  - Drives ALL 39 bones across every spellcast (full lower-body floating caster stances, SpineCore arch/twist,
    floating BicepShard magnetic recoil, articulated Hand/ClawFingers/Thumb spell gestures, DebrisOrbit surges,
    and per-wing idx-staggered sequential whip waves!).
  - Adds dedicated 10th clip `A_Construct_Eruption` (96f / 1.60s) so GroundEruption no longer reuses Pulse!
  - Dramatically upgrades `A_Construct_Volley` (102f / 1.70s, launch @ 0.86s), `A_Construct_Pulse` (96f / 1.60s,
    detonation @ 0.74s), and `A_Construct_Slam` (78f / 1.30s, impact @ 0.58s) for unmistakable AAA Boss silhouettes!

Clips (10x 60fps):
  1. A_Construct_Idle         (144f / 2.400s loop)  - Majestic levitation, counter-phased 12-wing wave, orbiting debris
  2. A_Construct_Move         ( 96f / 1.600s loop)  - Forward-pitched predatory hover glide, swept wings
  3. A_Construct_Phase2Emerge ( 96f / 1.600s shot)  - Rising emergence out of 50% HP explosion + explosive wing flare
  4. A_Construct_Slam         ( 78f / 1.300s shot)  - Asymmetric looming rise -> blazing twin-claw downward smash @ 0.58s
  5. A_Construct_Volley       (102f / 1.700s shot)  - Regal ascension + cathedral 12-wing halo -> twin-palm barrage snap @ 0.86s
  6. A_Construct_Pulse        ( 96f / 1.600s shot)  - Cocoon gravitational implosion -> 180° supernova blast @ 0.74s
  7. A_Construct_Eruption     ( 96f / 1.600s shot)  - Skyward channel -> crushing ground-lock @ 0.62s -> twin-claw vein-rip pull!
  8. A_Construct_Hit          ( 28f / 0.467s shot)  - Crisp recoil jolt + damped magnetic recovery
  9. A_Construct_Stagger      ( 84f / 1.400s loop)  - Destabilized drooping hover + glitch tremors
 10. A_Construct_Death        ( 66f / 1.100s shot)  - Core overload seizure -> radial destabilization collapse

Run:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python-exit-code 1 ^
      --python D:/FPS3D/FPSGAME/Tools/Monsters/MagicCrystalConstruct/author_construct_anims.py
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

SRC_ROOT     = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MagicCrystalConstruct")
MASTER_BLEND = SRC_ROOT / "BlenderMaster" / "MagicCrystalConstruct_Master.blend"
OUT_ANIM_DIR = SRC_ROOT / "Exports" / "Animations"
PROD_DIR     = Path(r"F:\FPSGAMEData\ArtProduction\MagicCrystalConstruct\V1_20261209")
OUT_ANIM_DIR.mkdir(parents=True, exist_ok=True)
PROD_DIR.mkdir(parents=True, exist_ok=True)

FPS = 60


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if x < lo else (hi if x > hi else x)


def s3(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def s5(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0))
    return t * t * t * (10.0 + t * (-15.0 + 6.0 * t))


def snap_out(e0: float, e1: float, x: float, p: float = 3.2) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0))
    return 1.0 - (1.0 - t) ** p


def snap_in(e0: float, e1: float, x: float, p: float = 3.0) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0))
    return t ** p


def build_bone_rest_info(arm_obj: bpy.types.Object):
    rest_rot = {}
    parent_rot = {}
    for b in arm_obj.data.bones:
        rest_rot[b.name] = b.matrix_local.to_3x3()
        parent_rot[b.name] = b.parent.matrix_local.to_3x3() if b.parent else Matrix.Identity(3)
    return rest_rot, parent_rot


def apply_world_delta(
    pbone: bpy.types.PoseBone,
    dp_world: Vector,
    rot_world_deg: tuple[float, float, float],
    rest_rot: dict[str, Matrix],
):
    R = rest_rot[pbone.name]
    Rt = R.transposed()
    pbone.location = Rt @ dp_world
    rx, ry, rz = (math.radians(rot_world_deg[0]), math.radians(rot_world_deg[1]), math.radians(rot_world_deg[2]))
    Rw = Euler((rx, ry, rz), "XYZ").to_matrix()
    Rloc = Rt @ Rw @ R
    pbone.rotation_mode = "QUATERNION"
    pbone.rotation_quaternion = Rloc.to_quaternion()


def eval_idle(bname: str, u: float) -> tuple[Vector, tuple[float, float, float]]:
    a = u * math.tau
    dp = Vector((0.0, 0.0, 0.0))
    rot = (0.0, 0.0, 0.0)
    if bname == "Body_Pivot":
        dp = Vector((3.2 * math.sin(a), 2.4 * math.sin(a * 2.0), 9.5 * math.sin(a)))
        rot = (2.5 * math.sin(a), 2.2 * math.cos(a), 3.0 * math.sin(a))
    elif bname == "Core_Chest":
        rot = (2.2 * math.cos(a), 0.0, 2.0 * math.sin(a))
    elif bname == "SpineCore_Upper":
        rot = (2.5 * math.sin(a - 0.2), 0.0, 1.5 * math.cos(a))
    elif bname == "Head_Crown":
        dp = Vector((0.0, 0.0, 1.8 * math.sin(a - 0.4)))
        rot = (-3.5 * math.sin(a - 0.3), 2.8 * math.cos(a), 4.5 * math.sin(a))
    elif bname == "ChestVortex":
        rot = (0.0, 360.0 * u, 0.0)
    elif bname == "DebrisOrbit_A":
        dp = Vector((0.0, 0.0, 3.8 * math.sin(a * 2.0)))
        rot = (0.0, 0.0, 360.0 * u)
    elif bname == "DebrisOrbit_B":
        dp = Vector((0.0, 0.0, 3.2 * math.cos(a * 2.0)))
        rot = (0.0, 0.0, -360.0 * u)
    elif bname.startswith("Wing_"):
        side = 1.0 if bname[5] == "L" else -1.0
        idx = int(bname[6])
        ph = a - idx * 0.48
        w = math.sin(ph)
        dp = Vector((side * 2.6 * w, 2.0 * math.cos(ph), 4.0 * w))
        rot = (4.8 * math.cos(ph), side * (-5.8 * w), side * (-6.8 * w))
    elif bname.startswith("Shoulder_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        dp = Vector((side * 1.4 * math.sin(a), 0.0, 2.5 * math.sin(a - 0.3)))
        rot = (3.0 * math.sin(a), side * (-3.5 * math.sin(a)), 0.0)
    elif bname.startswith("BicepShard_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        dp = Vector((side * 2.0 * math.sin(a - 0.5), 1.4 * math.cos(a), 3.0 * math.sin(a - 0.5)))
        rot = (4.5 * math.sin(a), side * 5.5 * math.cos(a), 6.5 * math.sin(a))
    elif bname.startswith("Forearm_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        dp = Vector((0.0, -1.8 * math.sin(a - 0.6), 2.4 * math.sin(a - 0.6)))
        rot = (7.5 * math.sin(a - 0.5), side * (-4.0 * math.sin(a)), 0.0)
    elif bname.startswith("Hand_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        rot = (5.0 * math.sin(a - 0.7), side * -3.0 * math.cos(a), 0.0)
    elif bname.startswith("ClawFingers_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        c = 10.0 + 9.0 * math.sin(a - 0.8)
        rot = (c, side * 3.0, 0.0)
    elif bname.startswith("Thumb_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        rot = (6.0 * math.sin(a - 0.8), side * -5.0, 0.0)
    elif bname.startswith("Thigh_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        ph = a + (0.0 if side > 0 else 0.7)
        rot = (-8.0 + 4.5 * math.sin(ph), side * 3.0, 0.0)
    elif bname.startswith("ShinBlade_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        ph = a + (0.3 if side > 0 else 1.0)
        dp = Vector((0.0, 1.5 * math.sin(ph), 2.0 * math.sin(ph)))
        rot = (14.0 + 5.5 * math.sin(ph), 0.0, 0.0)
    return dp, rot


def eval_move(bname: str, u: float) -> tuple[Vector, tuple[float, float, float]]:
    a = u * math.tau
    dp = Vector((0.0, 0.0, 0.0))
    rot = (0.0, 0.0, 0.0)
    if bname == "Body_Pivot":
        dp = Vector((3.0 * math.sin(a), -8.0, 7.0 * math.sin(a * 2.0) + 8.0))
        rot = (-17.0 + 2.8 * math.sin(a * 2.0), 3.2 * math.sin(a), 0.0)
    elif bname == "SpineCore_Upper":
        rot = (-6.0, 0.0, 2.5 * math.sin(a))
    elif bname == "Head_Crown":
        rot = (13.0 - 2.2 * math.sin(a * 2.0), 0.0, 0.0)
    elif bname == "ChestVortex":
        rot = (0.0, 720.0 * u, 0.0)
    elif bname == "DebrisOrbit_A":
        dp = Vector((0.0, 6.0, 3.0 * math.sin(a * 2.0)))
        rot = (0.0, 0.0, 360.0 * u)
    elif bname == "DebrisOrbit_B":
        dp = Vector((0.0, 9.0, 2.5 * math.cos(a * 2.0)))
        rot = (0.0, 0.0, -360.0 * u)
    elif bname.startswith("Wing_"):
        side = 1.0 if bname[5] == "L" else -1.0
        idx = int(bname[6])
        w = math.sin(a - idx * 0.42)
        dp = Vector((side * (4.0 + 2.0 * w), 10.0 + 3.0 * w, 3.5 * w))
        rot = (-14.0 + 4.5 * w, side * (-12.0), side * (20.0 + 5.5 * w))
    elif bname.startswith("Shoulder_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        rot = (-12.0, side * -8.0, side * 10.0)
    elif bname.startswith("BicepShard_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        dp = Vector((side * 2.0, 4.5, 2.0 * math.sin(a)))
        rot = (-10.0, side * -6.0, side * 8.0)
    elif bname.startswith("Forearm_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        rot = (-20.0 + 6.0 * math.sin(a + (0.0 if side > 0 else math.pi)), side * -6.0, side * 8.0)
    elif bname.startswith("Hand_"):
        rot = (-12.0, 0.0, 0.0)
    elif bname.startswith("ClawFingers_"):
        rot = (22.0 + 6.0 * math.sin(a * 2.0), 0.0, 0.0)
    elif bname.startswith("Thigh_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        rot = (20.0 + (8.0 if side < 0 else -4.0) + 3.8 * math.sin(a), 0.0, 0.0)
    elif bname.startswith("ShinBlade_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        rot = (26.0 + 5.0 * math.sin(a - 0.5), 0.0, 0.0)
    return dp, rot


def eval_phase2_emerge(bname: str, u: float) -> tuple[Vector, tuple[float, float, float]]:
    rise = s5(0.0, 0.36, u)
    flare = snap_out(0.32, 0.56, u, 3.4) * (1.0 - s5(0.66, 1.0, u))
    coil = 1.0 - s5(0.28, 0.44, u)
    trem = math.sin(u * 110.0) * math.exp(-5.0 * max(0.0, u - 0.36)) * (1.0 if 0.32 <= u <= 0.62 else 0.0)

    dp = Vector((0.0, 0.0, 0.0))
    rot = (0.0, 0.0, 0.0)
    if bname == "Body_Pivot":
        dp = Vector((0.0, 0.0, -56.0 * (1.0 - rise) + 22.0 * flare + trem * 1.6))
        rot = (-20.0 * coil + 18.0 * flare, 0.0, 0.0)
    elif bname == "SpineCore_Upper":
        rot = (-12.0 * coil + 14.0 * flare, 0.0, 0.0)
    elif bname == "Head_Crown":
        rot = (-26.0 * coil + 24.0 * flare, 0.0, 0.0)
    elif bname == "ChestVortex":
        rot = (0.0, 1080.0 * u, 0.0)
    elif bname == "DebrisOrbit_A":
        dp = Vector((0.0, 0.0, 18.0 * flare))
        rot = (0.0, 0.0, 720.0 * u)
    elif bname == "DebrisOrbit_B":
        dp = Vector((0.0, 0.0, 14.0 * flare))
        rot = (0.0, 0.0, -540.0 * u)
    elif bname.startswith("Wing_"):
        side = 1.0 if bname[5] == "L" else -1.0
        idx = int(bname[6])
        lag_u = clamp(u - (idx - 1) * 0.022)
        fl_i = snap_out(0.32, 0.56, lag_u, 3.4) * (1.0 - s5(0.66, 1.0, lag_u))
        dp = Vector((side * (-26.0 * coil + 34.0 * fl_i), -16.0 * coil + 16.0 * fl_i, -18.0 * coil + 20.0 * fl_i))
        rot = (18.0 * coil - 16.0 * fl_i, side * (30.0 * coil - 30.0 * fl_i), side * (-36.0 * coil + 28.0 * fl_i))
    elif bname.startswith("Shoulder_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        rot = (20.0 * coil - 18.0 * flare, side * (26.0 * coil - 38.0 * flare), side * (-30.0 * coil + 30.0 * flare))
    elif bname.startswith("BicepShard_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        dp = Vector((side * (-8.0 * coil + 10.0 * flare), 0.0, 6.0 * flare))
    elif bname.startswith("Forearm_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        rot = (46.0 * coil - 24.0 * flare, side * (18.0 * coil - 22.0 * flare), side * (-26.0 * coil + 20.0 * flare))
    elif bname.startswith("Hand_"):
        rot = (20.0 * coil - 26.0 * flare, 0.0, 0.0)
    elif bname.startswith("ClawFingers_"):
        rot = (44.0 * coil - 22.0 * flare, 0.0, 0.0)
    elif bname.startswith("Thumb_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        rot = (24.0 * coil - 18.0 * flare, side * (-14.0 * flare), 0.0)
    elif bname.startswith("Thigh_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        rot = (-38.0 * coil + 12.0 * flare, side * (-12.0 * coil + 14.0 * flare), 0.0)
    elif bname.startswith("ShinBlade_"):
        rot = (46.0 * coil + 12.0 * flare, 0.0, 0.0)
    return dp, rot


def eval_slam(bname: str, u: float) -> tuple[Vector, tuple[float, float, float]]:
    """78f / 1.30s: Looming twisted overhead rise -> blazing 7-frame downward plunge & smash @ t=0.58s (u=0.45)."""
    if u < 0.36:
        w = s5(0.0, 0.36, u)
        slam = 0.0
        shk = 0.0
    elif u < 0.60:
        p = snap_out(0.36, 0.455, u, 3.8)
        w = 1.0 - p
        slam = p
        dt = max(0.0, (u - 0.455) / 0.145)
        shk = math.exp(-5.0 * dt) * math.cos(dt * 30.0) if u >= 0.455 else 0.0
    else:
        r = s5(0.60, 1.0, u)
        w = 0.0
        slam = 1.0 - r
        shk = 0.0

    dp = Vector((0.0, 0.0, 0.0))
    rot = (0.0, 0.0, 0.0)
    if bname == "Body_Pivot":
        dp = Vector((4.0 * w - 4.0 * slam, 22.0 * w - 40.0 * slam, 38.0 * w - 36.0 * slam + shk * 5.0))
        rot = (24.0 * w - 38.0 * slam + shk * 3.5, 0.0, -10.0 * w + 8.0 * slam)
    elif bname == "SpineCore_Upper":
        rot = (14.0 * w - 18.0 * slam, 0.0, -6.0 * w + 6.0 * slam)
    elif bname == "Head_Crown":
        rot = (14.0 * w + 22.0 * slam, 0.0, 6.0 * w)
    elif bname == "ChestVortex":
        rot = (0.0, 720.0 * u, 0.0)
    elif bname == "DebrisOrbit_A":
        dp = Vector((0.0, 0.0, 14.0 * w - 12.0 * slam))
        rot = (0.0, 0.0, 540.0 * u)
    elif bname == "DebrisOrbit_B":
        dp = Vector((0.0, 0.0, 8.0 * w - 10.0 * slam))
        rot = (0.0, 0.0, -480.0 * u)
    elif bname.startswith("Wing_"):
        side = 1.0 if bname[5] == "L" else -1.0
        idx = int(bname[6])
        lu = clamp(u - (idx - 1) * 0.018)
        wi = s5(0.0, 0.36, lu) if lu < 0.36 else ((1.0 - snap_out(0.36, 0.46, lu, 3.6)) if lu < 0.60 else 0.0)
        si = 0.0 if lu < 0.36 else (snap_out(0.36, 0.46, lu, 3.6) if lu < 0.60 else (1.0 - s5(0.60, 1.0, lu)))
        dp = Vector((side * (20.0 * wi - 12.0 * si), 18.0 * wi - 26.0 * si, 26.0 * wi - 20.0 * si))
        rot = (28.0 * wi - 38.0 * si, side * (-26.0 * wi + 22.0 * si), side * (26.0 * wi - 36.0 * si))
    elif bname.startswith("Shoulder_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        asym = 1.08 if side < 0 else 0.94
        rot = (96.0 * w * asym - 64.0 * slam, side * (-30.0 * w + 16.0 * slam), side * (-16.0 * w + 18.0 * slam))
    elif bname.startswith("BicepShard_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        dp = Vector((side * (6.0 * w - 4.0 * slam), -4.0 * slam, 10.0 * w - 8.0 * slam))
    elif bname.startswith("Forearm_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        rot = (62.0 * w - 30.0 * slam, side * (-14.0 * w), side * (-16.0 * w))
    elif bname.startswith("Hand_"):
        rot = (-20.0 * w + 32.0 * slam, 0.0, 0.0)
    elif bname.startswith("ClawFingers_"):
        rot = (-18.0 * w + 44.0 * slam, 0.0, 0.0)
    elif bname.startswith("Thumb_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        rot = (-12.0 * w + 28.0 * slam, side * 10.0 * slam, 0.0)
    elif bname.startswith("Thigh_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        rot = ((-24.0 if side > 0 else -14.0) * w + 28.0 * slam, side * 6.0 * w, 0.0)
    elif bname.startswith("ShinBlade_"):
        rot = (32.0 * w + 20.0 * slam, 0.0, 0.0)
    return dp, rot


def eval_volley(bname: str, u: float) -> tuple[Vector, tuple[float, float, float]]:
    """V2 Upgraded 102f / 1.70s («万晶浮冠·双翼齐发»):
       0.00..0.47: Regal ascension (+38cm), dramatic chest arch, asymmetric mage legs, BOTH arms sweeping high overhead
                   summoning the 10-crystal halo, all 12 wings fanning wide in staggered cathedral wave + arcane tremor!
       0.47..0.55: Explosive 6-frame twin-arm forward command thrust & sequential 12-wing rail-whip @ t=0.86s (u=0.506)!
       0.55..0.72: Crisp firing recoil kickback & open-palm command hold.
       0.72..1.00: Majestic staggered wing-ripple recovery to hover idle."""
    def phase_curves(uu: float):
        if uu < 0.465:
            g = s5(0.0, 0.40, uu)
            fire = 0.0
            recoil = 0.0
            vib = math.sin(uu * 165.0) * s3(0.24, 0.45, uu) * 2.4
        elif uu < 0.72:
            f = snap_out(0.465, 0.535, uu, 3.8)
            g = 1.0 - f
            fire = f
            dt = max(0.0, (uu - 0.506) / 0.214)
            recoil = math.exp(-5.5 * dt) * math.sin(dt * 18.0) if uu >= 0.506 else 0.0
            vib = 0.0
        else:
            r = s5(0.72, 1.0, uu)
            g = 0.0
            fire = 1.0 - r
            recoil = 0.0
            vib = 0.0
        return g, fire, recoil, vib

    g, fire, recoil, vib = phase_curves(u)
    dp = Vector((0.0, 0.0, 0.0))
    rot = (0.0, 0.0, 0.0)

    if bname == "Body_Pivot":
        # Rise regally while leaning back during summon -> snap forward on fire with crisp recoil kickback!
        dp = Vector((0.0, 22.0 * g - 24.0 * fire + 12.0 * recoil, 38.0 * g + 16.0 * fire + vib * 0.65))
        rot = (20.0 * g - 18.0 * fire + 7.0 * recoil, 0.0, 0.0)
    elif bname == "Core_Chest":
        rot = (10.0 * g - 10.0 * fire, 0.0, 0.0)
    elif bname == "SpineCore_Upper":
        rot = (14.0 * g - 12.0 * fire, 0.0, 0.0)
    elif bname == "SpineCore_Lower":
        rot = (8.0 * g - 6.0 * fire, 0.0, 0.0)
    elif bname == "Neck_Collar":
        rot = (-6.0 * g + 6.0 * fire, 0.0, 0.0)
    elif bname == "Head_Crown":
        # Tilts imperiously upward during summon, snaps laser-focused onto target at release!
        rot = (-14.0 * g + 16.0 * fire, 0.0, 0.0)
    elif bname == "ChestVortex":
        # Extreme spin acceleration through launch!
        spin = 1440.0 * (u * u * 0.6 + u * 0.4)
        rot = (0.0, spin, 0.0)
    elif bname == "DebrisOrbit_A":
        dp = Vector((0.0, -6.0 * fire, 24.0 * g + 10.0 * fire))
        rot = (0.0, 0.0, 1080.0 * u)
    elif bname == "DebrisOrbit_B":
        dp = Vector((0.0, -4.0 * fire, 16.0 * g + 6.0 * fire))
        rot = (0.0, 0.0, -900.0 * u)
    elif bname.startswith("Wing_"):
        side = 1.0 if bname[5] == "L" else -1.0
        idx = int(bname[6])
        # Staggered inner-to-outer sequential wave (idx 1 -> 6) so wings fan & fire like crystal rail-cannons!
        lu = clamp(u - (idx - 1) * 0.020)
        gi, fi, reci, vibi = phase_curves(lu)
        spread_w = 1.0 + (idx - 1) * 0.09
        dp = Vector((
            side * (36.0 * spread_w * gi + 16.0 * fi) + vibi * 0.85,
            24.0 * gi - 44.0 * fi + 10.0 * reci,
            26.0 * gi + 12.0 * fi + vibi * 0.45,
        ))
        rot = (
            18.0 * gi - 24.0 * fi,
            side * (-32.0 * gi + 16.0 * fi),
            side * (38.0 * gi - 64.0 * fi),
        )
    elif bname.startswith("Shoulder_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        # Sweep HIGH & WIDE overhead during summon -> snap straight forward in twin-palm command!
        rot = (
            94.0 * g + 68.0 * fire - 8.0 * recoil,
            side * (-52.0 * g + 16.0 * fire),
            side * (38.0 * g - 46.0 * fire),
        )
    elif bname.startswith("BicepShard_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        dp = Vector((side * (12.0 * g + 4.0 * fire), 6.0 * g - 16.0 * fire, 16.0 * g + 6.0 * fire))
        rot = (18.0 * g - 22.0 * fire, side * -18.0 * g, side * (16.0 * g - 24.0 * fire))
    elif bname.startswith("Forearm_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        rot = (
            58.0 * g + 48.0 * fire - 10.0 * recoil,
            side * (-24.0 * g + 8.0 * fire),
            side * (26.0 * g - 34.0 * fire),
        )
    elif bname.startswith("Hand_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        # Wrists flex skyward during summon -> flick sharply open palms forward on firing!
        rot = (-34.0 * g + 48.0 * fire, side * (-14.0 * g + 18.0 * fire), side * -16.0 * fire)
    elif bname.startswith("ClawFingers_"):
        # Tense gripping claw curl during gather -> explosive wide splay on release!
        rot = (46.0 * g - 34.0 * fire, 0.0, 0.0)
    elif bname.startswith("Thumb_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        rot = (30.0 * g - 28.0 * fire, side * (-18.0 * fire), 0.0)
    elif bname == "Pelvis":
        rot = (8.0 * g - 10.0 * fire, 0.0, 0.0)
    elif bname.startswith("Thigh_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        # Asymmetric sovereign floating caster leg stance (left knee tucked high, right trailing gracefully!)
        if side > 0:
            rot = (-30.0 * g + 10.0 * fire, 10.0 * g, 0.0)
        else:
            rot = (-12.0 * g + 22.0 * fire, -8.0 * g, 0.0)
    elif bname.startswith("ShinBlade_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        if side > 0:
            rot = (46.0 * g + 16.0 * fire, 0.0, 0.0)
        else:
            rot = (22.0 * g + 24.0 * fire, 0.0, 0.0)
    return dp, rot


def eval_pulse(bname: str, u: float) -> tuple[Vector, tuple[float, float, float]]:
    """V4 Rebuilt 96f / 1.60s («聚核坍缩·星爆震荡» — anatomically clean, zero joint twisting/clipping!):
       Coordinate contract (Blender: Front=-Y, Left=+X, Up=+Z; +rx pitches torso FORWARD & hanging arms BACKWARD;
       -rx pitches torso BACKWARD/UP & lifts hanging arms FORWARD/UP; child chains keep cumulative sums bounded!):
       0.00..0.42: Controlled core implosion — drops -18cm, subtle forward hunch (+18° total), arms curl cleanly
                   FORWARD in front of the blazing chest core (no inverted elbows!), all 12 wings cup smoothly
                   forward without penetrating the chest, legs tuck compactly with high-frequency charge tremor.
       0.42..0.50: Crisp supernova release @ t=0.74s (u=0.462) — surges +24cm upward, heroic open chest arch (-22°),
                   arms fling wide laterally exposing the core, 12 wings flare radially outward in staggered wave!
       0.50..0.70: Commanding open-wing detonation hold with gentle damped crystal resonance.
       0.70..1.00: Smooth, weightless return to hover idle."""
    def pulse_curves(uu: float):
        if uu < 0.415:
            c = s5(0.0, 0.37, uu)
            exp = 0.0
            ring = 0.0
            vib = math.sin(uu * 155.0) * (s3(0.18, 0.415, uu) ** 1.6) * 2.2
        elif uu < 0.70:
            e = snap_out(0.415, 0.495, uu, 3.6)
            c = 1.0 - e
            exp = e
            dt = max(0.0, (uu - 0.462) / 0.238)
            ring = math.exp(-5.5 * dt) * math.cos(dt * 28.0) if uu >= 0.462 else 0.0
            vib = 0.0
        else:
            r = s5(0.70, 1.0, uu)
            c = 0.0
            exp = 1.0 - r
            ring = 0.0
            vib = 0.0
        return c, exp, ring, vib

    c, exp, ring, vib = pulse_curves(u)
    dp = Vector((0.0, 0.0, 0.0))
    rot = (0.0, 0.0, 0.0)

    if bname == "Body_Pivot":
        # +rx = forward curl during charge, -rx = proud chest arch during blast (bounded to [-14°, +16°] total!)
        dp = Vector((vib * 0.35, -6.0 * c + 6.0 * exp, -16.0 * c + 22.0 * exp + ring * 2.5 + vib * 0.40))
        rot = (10.0 * c - 9.0 * exp - ring * 1.8, 0.0, 0.0)
    elif bname == "Core_Chest":
        rot = (6.0 * c - 5.0 * exp, 0.0, 0.0)
    elif bname == "SpineCore_Upper":
        rot = (2.0 * c - 3.0 * exp, 0.0, 0.0)
    elif bname == "SpineCore_Lower":
        rot = (2.0 * c - 2.0 * exp, 0.0, 0.0)
    elif bname == "Neck_Collar":
        rot = (3.0 * c - 3.0 * exp, 0.0, 0.0)
    elif bname == "Head_Crown":
        # Tucks chin downward during implosion (+10°), lifts imperiously skyward during blast (-10°)
        rot = (10.0 * c - 10.0 * exp - ring * 2.0, 0.0, 0.0)
    elif bname == "ChestVortex":
        rot = (0.0, 1440.0 * u, 0.0)
    elif bname == "DebrisOrbit_A":
        dp = Vector((0.0, 0.0, -8.0 * c + 16.0 * exp))
        rot = (0.0, 0.0, 900.0 * u)
    elif bname == "DebrisOrbit_B":
        dp = Vector((0.0, 0.0, -6.0 * c + 12.0 * exp))
        rot = (0.0, 0.0, -900.0 * u)
    elif bname.startswith("Wing_"):
        side = 1.0 if bname[5] == "L" else -1.0
        idx = int(bname[6])
        lu = clamp(u - (idx - 1) * 0.014)
        ci, ei, ri, vi = pulse_curves(lu)
        # Charge: cup smoothly inward-forward; Blast: explode WIDE outward in X-Z seraph sunburst (stays visible front & 3/4!)
        inward_x = -8.0 if idx == 5 else -12.0
        outward_x = 32.0 + (idx - 1) * 3.0
        dp = Vector((
            side * (inward_x * ci + outward_x * ei + ri * 4.0) + vi * 0.45,
            -12.0 * ci + 4.0 * ei + ri * 1.5,
            -6.0 * ci + 18.0 * ei + ri * 3.0,
        ))
        rot = (
            8.0 * ci - 4.0 * ei,
            side * (14.0 * ci - 10.0 * ei - ri * 3.0),
            side * (-20.0 * ci - 4.0 * ei + ri * 2.5),
        )
    elif bname.startswith("Shoulder_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        # Charge: draw arms forward-inward cradling chest core; Blast: fling wide open in commanding coronal stance!
        rot = (-32.0 * c + 4.0 * exp, side * (16.0 * c - 44.0 * exp - ring * 3.5), side * (-14.0 * c + 10.0 * exp))
    elif bname.startswith("BicepShard_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        # Tight magnetic tether so floating bicep never detaches visually from shoulder!
        dp = Vector((side * (-3.0 * c + 3.0 * exp), -2.0 * c + 0.0 * exp, -1.5 * c + 2.0 * exp))
        rot = (0.0, 0.0, 0.0)
    elif bname.startswith("Forearm_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        # Natural forward elbow curl (-34°) stopping cleanly short of touching hands -> crisp open extension on blast!
        rot = (-34.0 * c + 2.0 * exp, side * (8.0 * c - 8.0 * exp), side * (-12.0 * c + 6.0 * exp))
    elif bname.startswith("Hand_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        rot = (-8.0 * c + 10.0 * exp, side * (5.0 * c - 6.0 * exp), 0.0)
    elif bname.startswith("ClawFingers_"):
        rot = (-28.0 * c + 22.0 * exp, 0.0, 0.0)
    elif bname.startswith("Thumb_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        rot = (-16.0 * c + 14.0 * exp, side * (-8.0 * exp), 0.0)
    elif bname == "Pelvis":
        rot = (5.0 * c - 4.0 * exp, 0.0, 0.0)
    elif bname.startswith("Thigh_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        # -ry*side spreads legs cleanly APART on blast (ZERO shin-blade crossing!)
        rot = (-22.0 * c + 8.0 * exp, side * (6.0 * c - 12.0 * exp), 0.0)
    elif bname.startswith("ShinBlade_"):
        rot = (30.0 * c + 6.0 * exp, 0.0, 0.0)
    return dp, rot


def eval_eruption(bname: str, u: float) -> tuple[Vector, tuple[float, float, float]]:
    """NEW Dedicated 96f / 1.60s («双爪引脉·裂地破晶» for GroundEruption):
       0.00..0.34: Sovereign levitation (+32cm) & asymmetric sky-vein channel (Right arm raised +118° skyward,
                   Left palm channeling cavern floor below, all 12 wings tilted steeply skyward like cathedral spires!).
       0.34..0.41: Crushing downward force-lock slam @ t=0.62s (u=0.388) — Right claw whips violently downward!
       0.41..0.64: Explosive TWIN-CLAW UPWARD VEIN-RIP PULL — Boss surges upward wrenching cascading crystal spires
                   out of the earth with bottom-to-top wing wave ripple (Wing 4 -> 3 -> 2 -> 1)!
       0.64..1.00: Imperious floating hold & smooth recovery."""
    def er_curves(uu: float):
        if uu < 0.335:
            ch = s5(0.0, 0.30, uu)
            lock = 0.0
            rip = 0.0
            vib = math.sin(uu * 155.0) * s3(0.16, 0.335, uu) * 2.2
        elif uu < 0.435:
            lk = snap_out(0.335, 0.395, uu, 3.8)
            ch = 1.0 - lk
            lock = lk
            rip = 0.0
            vib = 0.0
        elif uu < 0.68:
            rp = snap_out(0.435, 0.545, uu, 3.0)
            ch = 0.0
            lock = 1.0 - rp
            rip = rp
            vib = 0.0
        else:
            rec = s5(0.68, 1.0, uu)
            ch = 0.0
            lock = 0.0
            rip = 1.0 - rec
            vib = 0.0
        return ch, lock, rip, vib

    ch, lock, rip, vib = er_curves(u)
    dp = Vector((0.0, 0.0, 0.0))
    rot = (0.0, 0.0, 0.0)

    if bname == "Body_Pivot":
        dp = Vector((6.0 * ch - 4.0 * lock, 14.0 * ch - 26.0 * lock + 8.0 * rip, 32.0 * ch - 18.0 * lock + 38.0 * rip + vib * 0.6))
        rot = (14.0 * ch - 28.0 * lock + 22.0 * rip, 0.0, -16.0 * ch + 14.0 * lock)
    elif bname == "Core_Chest":
        rot = (8.0 * ch - 14.0 * lock + 12.0 * rip, 0.0, -8.0 * ch + 8.0 * lock)
    elif bname == "SpineCore_Upper":
        rot = (10.0 * ch - 16.0 * lock + 16.0 * rip, 0.0, -8.0 * ch + 8.0 * lock)
    elif bname == "Head_Crown":
        rot = (12.0 * ch + 16.0 * lock + 18.0 * rip, 0.0, 12.0 * ch - 10.0 * lock)
    elif bname == "ChestVortex":
        rot = (0.0, 1080.0 * u, 0.0)
    elif bname == "DebrisOrbit_A":
        dp = Vector((0.0, 0.0, 18.0 * ch - 14.0 * lock + 32.0 * rip))
        rot = (0.0, 0.0, 900.0 * u)
    elif bname == "DebrisOrbit_B":
        dp = Vector((0.0, 0.0, 10.0 * ch - 10.0 * lock + 24.0 * rip))
        rot = (0.0, 0.0, -720.0 * u)
    elif bname.startswith("Wing_"):
        side = 1.0 if bname[5] == "L" else -1.0
        idx = int(bname[6])
        # Bottom-to-top staggered ripple (Wing 4/6 first -> Wing 1 last) echoing spires erupting upward!
        order = {4: 0, 3: 1, 2: 2, 6: 2, 1: 3, 5: 3}.get(idx, 1)
        lu = clamp(u - order * 0.022)
        chi, lki, rpi, vi = er_curves(lu)
        dp = Vector((
            side * (16.0 * chi - 10.0 * lki + 34.0 * rpi) + vi * 0.65,
            14.0 * chi - 22.0 * lki + 18.0 * rpi,
            30.0 * chi - 18.0 * lki + 38.0 * rpi,
        ))
        rot = (
            26.0 * chi - 32.0 * lki + 22.0 * rpi,
            side * (-36.0 * chi + 20.0 * lki - 28.0 * rpi),
            side * (24.0 * chi - 34.0 * lki + 30.0 * rpi),
        )
    elif bname == "Shoulder_R":
        # Right arm: skyward spear channel (+118°) -> brutal downward ground-lock (-48°) -> violent upward vein-rip (+78°)!
        rot = (118.0 * ch - 48.0 * lock + 78.0 * rip, 36.0 * ch - 14.0 * lock + 40.0 * rip, -24.0 * ch + 28.0 * lock - 22.0 * rip)
    elif bname == "Shoulder_L":
        # Left arm: low earth-channeling palm -> joins right arm in twin upward claw-rip!
        rot = (30.0 * ch - 36.0 * lock + 74.0 * rip, -22.0 * ch + 12.0 * lock - 38.0 * rip, 20.0 * ch - 22.0 * lock + 20.0 * rip)
    elif bname.startswith("BicepShard_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        dp = Vector((side * (8.0 * ch + 10.0 * rip), -10.0 * lock, 14.0 * ch - 12.0 * lock + 18.0 * rip))
    elif bname == "Forearm_R":
        rot = (32.0 * ch - 28.0 * lock + 62.0 * rip, 16.0 * ch - 10.0 * lock, -14.0 * ch + 18.0 * lock)
    elif bname == "Forearm_L":
        rot = (-18.0 * ch - 24.0 * lock + 58.0 * rip, -14.0 * ch, 14.0 * ch - 16.0 * lock)
    elif bname.startswith("Hand_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        rot = (-28.0 * ch + 44.0 * lock - 32.0 * rip, side * -12.0 * rip, 0.0)
    elif bname.startswith("ClawFingers_"):
        # Splayed earth-sense -> gripping downward slam -> hooked claws wrenching spires from the ground!
        rot = (-16.0 * ch + 42.0 * lock + 54.0 * rip, 0.0, 0.0)
    elif bname.startswith("Thumb_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        rot = (-10.0 * ch + 26.0 * lock + 34.0 * rip, side * 12.0 * rip, 0.0)
    elif bname == "Pelvis":
        rot = (8.0 * ch - 14.0 * lock + 12.0 * rip, 0.0, -8.0 * ch + 6.0 * lock)
    elif bname == "Thigh_R":
        rot = (-34.0 * ch + 20.0 * lock - 24.0 * rip, -10.0 * ch, 0.0)
    elif bname == "Thigh_L":
        rot = (10.0 * ch + 26.0 * lock - 12.0 * rip, 8.0 * ch, 0.0)
    elif bname.startswith("ShinBlade_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        if side < 0:
            rot = (48.0 * ch + 18.0 * lock + 34.0 * rip, 0.0, 0.0)
        else:
            rot = (16.0 * ch + 22.0 * lock + 22.0 * rip, 0.0, 0.0)
    return dp, rot


def eval_hit(bname: str, u: float) -> tuple[Vector, tuple[float, float, float]]:
    h = snap_out(0.0, 0.22, u, 2.5) if u < 0.24 else (1.0 - s5(0.24, 1.0, u))
    dp = Vector((0.0, 0.0, 0.0))
    rot = (0.0, 0.0, 0.0)
    if bname == "Body_Pivot":
        dp = Vector((0.0, 22.0 * h, 8.0 * h))
        rot = (20.0 * h, -8.0 * h, 10.0 * h)
    elif bname == "Head_Crown":
        rot = (22.0 * h, 0.0, -12.0 * h)
    elif bname.startswith("Wing_"):
        side = 1.0 if bname[5] == "L" else -1.0
        dp = Vector((side * 12.0 * h, 14.0 * h, 6.0 * h))
        rot = (14.0 * h, side * -12.0 * h, side * 16.0 * h)
    elif bname.startswith("Shoulder_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        rot = (-14.0 * h, side * -18.0 * h, side * 16.0 * h)
    return dp, rot


def eval_stagger(bname: str, u: float) -> tuple[Vector, tuple[float, float, float]]:
    a = u * math.tau
    glitch = math.sin(a * 6.0) * (0.5 + 0.5 * math.sin(a * 2.0)) * 2.2
    dp = Vector((0.0, 0.0, 0.0))
    rot = (0.0, 0.0, 0.0)
    if bname == "Body_Pivot":
        dp = Vector((7.5 * math.sin(a) + glitch, 4.0 * math.cos(a), -18.0 + 4.5 * math.sin(a * 2.0)))
        rot = (-18.0 + 6.0 * math.cos(a), 14.0 * math.sin(a), 10.0 * math.cos(a))
    elif bname == "Head_Crown":
        rot = (-24.0 + 8.0 * math.sin(a + 0.6), 12.0 * math.cos(a), 0.0)
    elif bname.startswith("Wing_"):
        side = 1.0 if bname[5] == "L" else -1.0
        idx = int(bname[6])
        dp = Vector((side * -8.0 + glitch * 0.4, -4.0, -14.0 + 3.5 * math.sin(a * 2.0 + idx)))
        rot = (-16.0, side * (22.0 + 8.0 * math.sin(a + idx)), side * -12.0)
    elif bname.startswith("Shoulder_"):
        side = 1.0 if bname.endswith("_L") else -1.0
        rot = (-14.0, side * 16.0, 0.0)
    elif bname.startswith("Forearm_"):
        rot = (-20.0 + 6.0 * math.sin(a * 2.0), 0.0, 0.0)
    return dp, rot


def eval_death(bname: str, u: float) -> tuple[Vector, tuple[float, float, float]]:
    dp = Vector((0.0, 0.0, 0.0))
    rot = (0.0, 0.0, 0.0)
    if u < 0.35:
        sp = s5(0.0, 0.35, u)
        seiz = math.sin(u * 135.0) * (3.0 + 4.5 * sp)
        if bname == "Body_Pivot":
            dp = Vector((seiz * 0.7, 12.0 * sp, 16.0 * sp + seiz * 0.4))
            rot = (26.0 * sp, seiz * 1.4, 0.0)
        elif bname == "Head_Crown":
            rot = (32.0 * sp, seiz * 2.2, 0.0)
        elif bname.startswith("Wing_"):
            side = 1.0 if bname[5] == "L" else -1.0
            dp = Vector((side * (16.0 * sp) + seiz, 10.0 * sp, 14.0 * sp))
            rot = (16.0 * sp, side * (-24.0 * sp), side * (22.0 * sp))
        elif bname.startswith("Shoulder_"):
            side = 1.0 if bname.endswith("_L") else -1.0
            rot = (-22.0 * sp, side * -32.0 * sp, side * 26.0 * sp)
    else:
        f = clamp((u - 0.35) / 0.65)
        fall = f * f
        if bname == "Body_Pivot":
            dp = Vector((0.0, 12.0 + 24.0 * f, 16.0 - 155.0 * fall))
            rot = (26.0 + 58.0 * fall, 18.0 * f, -12.0 * f)
        elif bname == "Head_Crown":
            dp = Vector((0.0, 18.0 * f, 28.0 * f - 45.0 * fall))
            rot = (32.0 + 45.0 * f, 28.0 * f, 0.0)
        elif bname.startswith("Wing_"):
            side = 1.0 if bname[5] == "L" else -1.0
            idx = int(bname[6])
            dp = Vector((side * (16.0 + (48.0 + idx * 9.0) * f), 10.0 + 36.0 * f, 14.0 - 80.0 * fall))
            rot = (16.0 + 40.0 * f, side * (-24.0 - 52.0 * f), side * (22.0 + 44.0 * f))
        elif bname.startswith("Shoulder_") or bname.startswith("Forearm_") or bname.startswith("BicepShard_"):
            side = 1.0 if bname.endswith("_L") else -1.0
            dp = Vector((side * 34.0 * f, -12.0 * f, -42.0 * fall))
            rot = (-22.0 - 38.0 * f, side * (-32.0 - 30.0 * f), side * 24.0)
        elif bname.startswith("Thigh_") or bname.startswith("ShinBlade_"):
            side = 1.0 if bname.endswith("_L") else -1.0
            dp = Vector((side * 22.0 * f, -16.0 * f, -20.0 * fall))
            rot = (-30.0 * f, side * 22.0 * f, 0.0)
    return dp, rot


CLIPS = [
    ("A_Construct_Idle",         144, eval_idle,          True),
    ("A_Construct_Move",          96, eval_move,          True),
    ("A_Construct_Phase2Emerge",  96, eval_phase2_emerge, False),
    ("A_Construct_Slam",          78, eval_slam,          False),
    ("A_Construct_Volley",       102, eval_volley,        False),
    ("A_Construct_Pulse",         96, eval_pulse,         False),
    ("A_Construct_Eruption",      96, eval_eruption,      False),
    ("A_Construct_Hit",           28, eval_hit,           False),
    ("A_Construct_Stagger",       84, eval_stagger,       True),
    ("A_Construct_Death",         66, eval_death,         False),
]


def main():
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    scene = bpy.context.scene
    scene.render.fps = FPS
    arm_obj = bpy.data.objects["Armature_MagicCrystalConstruct"]
    bpy.context.view_layer.objects.active = arm_obj
    rest_rot, _ = build_bone_rest_info(arm_obj)

    report = {}
    for clip_name, n_frames, eval_fn, is_loop in CLIPS:
        if arm_obj.animation_data is None:
            arm_obj.animation_data_create()
        act = bpy.data.actions.new(name=clip_name)
        arm_obj.animation_data.action = act
        scene.frame_start = 0
        scene.frame_end = n_frames

        for f in range(n_frames + 1):
            scene.frame_set(f)
            u = (f / float(n_frames)) if not is_loop else ((f % n_frames) / float(n_frames))
            for pb in arm_obj.pose.bones:
                if pb.name == "Root":
                    pb.location = Vector((0.0, 0.0, 0.0))
                    pb.rotation_mode = "QUATERNION"
                    pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
                else:
                    dp, rot = eval_fn(pb.name, u)
                    apply_world_delta(pb, dp, rot, rest_rot)
                pb.keyframe_insert(data_path="location", frame=f)
                pb.keyframe_insert(data_path="rotation_quaternion", frame=f)

        out_fbx = OUT_ANIM_DIR / f"{clip_name}.fbx"
        bpy.ops.object.select_all(action="DESELECT")
        arm_obj.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx),
            use_selection=True,
            object_types={"ARMATURE"},
            global_scale=1.0,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE",
            axis_forward="-Y",
            axis_up="Z",
            add_leaf_bones=False,
            bake_anim=True,
            bake_anim_use_all_bones=True,
            bake_anim_use_nla_strips=False,
            bake_anim_use_all_actions=False,
            bake_anim_force_startend_keying=True,
            bake_anim_step=1.0,
            bake_anim_simplify_factor=0.0,
            armature_nodetype="NULL",
        )
        report[clip_name] = {
            "frames": n_frames,
            "seconds": round(n_frames / float(FPS), 3),
            "loop": is_loop,
            "fbx": str(out_fbx),
        }
        print(f"[ANIM EXPORTED] {clip_name}: {n_frames}f ({n_frames / float(FPS):.3f}s) -> {out_fbx.name}")

    rep_path = PROD_DIR / "blender_animations_manifest.json"
    rep_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[ALL 10 ANIMS COMPLETE]", rep_path)


if __name__ == "__main__":
    main()
