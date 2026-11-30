"""Headless UE 5.8 Authoring Pipeline for SK_FemaleResearcher Work Animations (4x 120f @ 30fps = 4.00 s loops):
  1. A_FemaleResearcher_BrewCauldron   — Outdoor Herbal Cauldron (swirling/pouring AlchemyFlask reagent & checking steam)
  2. A_FemaleResearcher_SortSpecimens  — Dais Specimen Table (examining HerbBundle in right hand & sorting specimens with left)
  3. A_FemaleResearcher_StudyScroll    — Interior Apothecary Desk / Wagon Wait / Off-Duty (reading & annotating FieldScroll)
  4. A_FemaleResearcher_CheckHerbRack  — Outdoor Drying Stand (reaching gracefully up to check hanging dried herbs at Z~148 cm)

All clips target SK_FemaleResearcher_Skeleton (342-bone MetaHuman female rig) with:
  - Grounded asymmetric standing boots (Z_ankle = 7.81 cm => 0.00 mm sole-to-floor contact)
  - Periodic C1 monotonic PCHIP splines (seamless 4.00 s loops, organic velocity, zero overshoot)
  - Smooth 3-bone neck/head distribution (neck_01/neck_02/head — zero standing-collar kink)
  - Anatomical 2:1 clavicle follow-through & sibling lowerarm_twist_01/02 forearm pronation sharing (zero sleeve pinch)
"""
import json
import math
import sys
from pathlib import Path
import unreal as ue

CHAR_DIR = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageMagicShop/Characters")
sys.path.insert(0, str(CHAR_DIR))

from author_female_researcher_sit import (
    DEST_DIR, SK_FR, FRRigSession,
    v_add, v_sub, v_scale, v_dot, v_len, v_norm,
    eval_channels,
)

RECEIPT_PATH = Path(
    "F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/"
    "WitchHutOutpost/FemaleResearcher/authored_work_receipt.json"
)
RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)


def init_standing_base(rig: FRRigSession, shift_r, shift_f, drop_z, pel_pitch, pel_yaw, pel_lean):
    """Build clean grounded standing base from A_FemaleResearcher_Idle with soft pelvic weight shift."""
    loc = dict(rig.idle_local)
    base_p, base_r, base_s = rig.idle_local["pelvis"]
    # Center around X=0 with subtle organic contrapposto offset (idle_local had +1.28 cm X, +2.36 cm Y, 90.93 cm Z)
    loc["pelvis"] = (
        (shift_r * rig.right_sign, 1.5 + shift_f, 90.4 - drop_z),
        base_r,
        base_s,
    )
    rig.turn_pitch_fwd(loc, "pelvis", pel_pitch)
    rig.turn_yaw_right(loc, "pelvis", pel_yaw)
    rig.turn_lean_right(loc, "pelvis", pel_lean)
    return loc


def apply_spine_and_head(rig: FRRigSession, loc, lean_f, yaw_r, lean_r, head_yaw, head_pitch, head_roll):
    """Natural organic spine curve (dissolving standing chest rigidity) + silky 3-bone neck/head gaze."""
    for bn, wf, wy, wr in (
        ("spine_01", 0.10, 0.14, 0.15),
        ("spine_02", 0.18, 0.20, 0.20),
        ("spine_03", 0.28, 0.25, 0.24),
        ("spine_04", 0.25, 0.22, 0.22),
        ("spine_05", 0.19, 0.19, 0.19),
    ):
        rig.turn_pitch_fwd(loc, bn, lean_f * wf)
        rig.turn_yaw_right(loc, bn, yaw_r * wy)
        rig.turn_lean_right(loc, bn, lean_r * wr)

    for bn, wy, wp, wr in (
        ("neck_01", 0.28, 0.30, 0.20),
        ("neck_02", 0.27, 0.28, 0.25),
        ("head",    0.45, 0.42, 0.55),
    ):
        if bn in loc:
            rig.turn_yaw_right(loc, bn, head_yaw * wy)
            rig.turn_pitch_fwd(loc, bn, head_pitch * wp)
            rig.turn_lean_right(loc, bn, head_roll * wr)


# ==============================================================================
# Clip 1: A_FemaleResearcher_BrewCauldron (120f @ 30fps = 4.00 s)
# ==============================================================================
def author_brew_cauldron(rig: FRRigSession):
    fps, n = 30, 120
    ch = {
        "breath":    [(0.00, 0.0), (0.28, 1.0), (0.55, 0.1), (0.80, 0.9), (0.94, 0.2)],
        # Gentle forward brew lean (overcomes -9.5 deg standing arch into warm attentive +10 deg curve!)
        "lean_f":    [(0.00, 18.0), (0.25, 20.5), (0.52, 22.5), (0.76, 17.5)],
        "yaw_r":     [(0.00, -4.0), (0.28,  2.5), (0.56,  5.5), (0.82, -2.5)],
        "lean_r":    [(0.00,  1.5), (0.30,  3.2), (0.60,  2.0), (0.85,  0.8)],
        "shift_f":   [(0.00,  1.0), (0.32,  3.2), (0.60,  3.8), (0.85,  0.8)],
        "shift_r":   [(0.00, -1.5), (0.35,  1.8), (0.68,  0.5), (0.90, -1.2)],
        # Head looks attentively down into the simmering golden-amber cauldron
        "head_yaw":  [(0.00,  2.0), (0.28, -5.0), (0.58,  4.0), (0.84,  5.5)],
        "head_pitch":[(0.00, 10.0), (0.26, 14.0), (0.54, 15.5), (0.80,  7.5)],
        "head_roll": [(0.00, -1.5), (0.32,  3.2), (0.64,  2.0), (0.88, -2.2)],
        # Right hand holding AlchemyFlask: swirl -> lean in & pour gently -> lift & examine vial
        "rh_r":      [(0.00, 14.5), (0.22, 18.5), (0.45, 11.0), (0.65,  8.5), (0.84, 15.5)],
        "rh_f":      [(0.00, 30.0), (0.22, 34.5), (0.45, 37.5), (0.65, 35.0), (0.84, 29.0)],
        "rh_z":      [(0.00,111.0), (0.22,115.5), (0.45,107.5), (0.65,105.0), (0.84,116.5)],
        "pour_tilt": [(0.00,  0.0), (0.24,  0.1), (0.46,  1.0), (0.64,  0.85),(0.82,  0.0)],
        # Left hand: steadies near waist then gently wafts/checks steam above cauldron
        "lh_l":      [(0.00, 18.5), (0.30, 17.0), (0.58, 13.5), (0.80, 17.5)],
        "lh_f":      [(0.00, 16.0), (0.30, 22.0), (0.58, 29.5), (0.80, 19.0)],
        "lh_z":      [(0.00, 96.0), (0.30,101.0), (0.58,109.0), (0.80, 98.5)],
    }

    foot_l_tgt = rig.pt(-14.0, 10.0, rig.ankle_to_sole)
    foot_r_tgt = rig.pt( 14.5, -8.5, rig.ankle_to_sole)
    knee_l_pole = rig.pt(-17.0, 46.0, 48.0)
    knee_r_pole = rig.pt( 18.0, 36.0, 48.0)

    frames = []
    max_err = 0.0
    for fi in range(n):
        c = eval_channels(ch, fi / float(n))
        loc = init_standing_base(rig, c["shift_r"], c["shift_f"], 2.0 + 0.35 * c["breath"], 2.5, c["yaw_r"] * 0.25, c["lean_r"] * 0.2)
        apply_spine_and_head(rig, loc, c["lean_f"] - 1.0 * c["breath"], c["yaw_r"] * 0.75, c["lean_r"] * 0.8,
                             c["head_yaw"], c["head_pitch"], c["head_roll"])
        rig.solve_leg_grounded(loc, "l", foot_l_tgt, knee_l_pole, toe_out_deg=11.0)
        rig.solve_leg_grounded(loc, "r", foot_r_tgt, knee_r_pole, toe_out_deg=18.0)

        # Right hand holds upright/tilting AlchemyFlask (palm inward-left, fingers gently wrapped!)
        ptilt = c["pour_tilt"]
        r_pos = rig.pt(c["rh_r"], c["rh_f"], c["rh_z"])
        r_fwd = rig.vec(-0.22 - 0.18 * ptilt, 0.94 - 0.10 * ptilt, 0.16 - 0.42 * ptilt)
        r_palm = rig.vec(-0.88 + 0.22 * ptilt, -0.18, -0.35 - 0.45 * ptilt)
        r_rot = rig.solve_hand_relaxed_rot("r", r_fwd, r_palm)
        pole_r = rig.pt(28.0, 8.0, 96.0)

        # Left hand relaxed palm-down/inward checking steam
        l_pos = rig.pt(-c["lh_l"], c["lh_f"], c["lh_z"])
        l_fwd = rig.vec(0.32, 0.90, -0.20)
        l_palm = rig.vec(0.45, -0.22, -0.86)
        l_rot = rig.solve_hand_relaxed_rot("l", l_fwd, l_palm)
        pole_l = rig.pt(-27.0, 4.0, 94.0)

        mr = rig.solve_arm_relaxed(loc, "r", r_pos, r_rot, pole_r, clav_drop_deg=0.5, clav_prot_deg=5.0)
        ml = rig.solve_arm_relaxed(loc, "l", l_pos, l_rot, pole_l, clav_drop_deg=2.2, clav_prot_deg=3.0)
        rig.apply_relaxed_finger_curl(loc, "r", curl_scale=0.92)  # Holds potion flask snugly
        rig.apply_relaxed_finger_curl(loc, "l", curl_scale=0.38)
        max_err = max(max_err, mr["reach_err"], ml["reach_err"])
        frames.append(loc)

    clip = rig.bake_sequence(
        "A_FemaleResearcher_BrewCauldron", fps, n, frames,
        "Female Researcher outdoor herbal cauldron brewing loop (swirling & pouring AlchemyFlask, checking steam)"
    )
    return dict(path=clip.get_path_name(), frames=n, fps=fps, duration=4.0, max_reach_err=round(max_err, 3))


# ==============================================================================
# Clip 2: A_FemaleResearcher_SortSpecimens (120f @ 30fps = 4.00 s)
# ==============================================================================
def author_sort_specimens(rig: FRRigSession):
    fps, n = 30, 120
    ch = {
        "breath":    [(0.00, 0.0), (0.25, 1.0), (0.50, 0.1), (0.76, 0.9), (0.92, 0.2)],
        "lean_f":    [(0.00, 21.0), (0.30, 23.0), (0.60, 19.0), (0.85, 20.5)],
        "yaw_r":     [(0.00, -5.0), (0.32,  4.0), (0.64,  6.5), (0.88, -3.5)],
        "lean_r":    [(0.00, -1.8), (0.35,  2.2), (0.68,  1.2), (0.90, -1.5)],
        "shift_r":   [(0.00, -2.0), (0.36,  2.0), (0.70,  0.8), (0.92, -1.8)],
        # Head alternates looking at herb bundle in right hand -> sorted specimens & open book on table
        "head_yaw":  [(0.00,  7.0), (0.28, -9.0), (0.55, -5.0), (0.80,  8.5)],
        "head_pitch":[(0.00, 13.0), (0.28, 17.5), (0.56, 11.0), (0.82, 13.5)],
        "head_roll": [(0.00,  2.8), (0.30, -3.2), (0.62,  1.5), (0.86,  2.5)],
        # Right hand holding HerbBundle: lifts to inspect leaves -> turns wrist -> lowers to table to sort
        "rh_r":      [(0.00, 13.5), (0.26, 10.0), (0.52, 15.5), (0.78, 12.5)],
        "rh_f":      [(0.00, 28.5), (0.26, 33.5), (0.52, 27.0), (0.78, 30.0)],
        "rh_z":      [(0.00,109.0), (0.26, 97.5), (0.52,114.5), (0.78,108.0)],
        "rh_turn":   [(0.00,  0.0), (0.30, -0.6), (0.62,  0.8), (0.88,  0.1)],
        # Left hand sorting herbs & steadying manual atop ~82 cm specimen table (Z=92..100 cm -> 0 table clip!)
        "lh_l":      [(0.00, 14.0), (0.25, 19.5), (0.54, 11.5), (0.80, 16.5)],
        "lh_f":      [(0.00, 31.0), (0.25, 34.5), (0.54, 29.0), (0.80, 32.5)],
        "lh_z":      [(0.00, 94.5), (0.25, 92.5), (0.54, 98.5), (0.80, 93.5)],
    }

    foot_l_tgt = rig.pt(-13.5, 7.0, rig.ankle_to_sole)
    foot_r_tgt = rig.pt( 13.5, -5.5, rig.ankle_to_sole)
    knee_l_pole = rig.pt(-16.0, 44.0, 48.0)
    knee_r_pole = rig.pt( 16.5, 38.0, 48.0)

    frames = []
    max_err = 0.0
    for fi in range(n):
        c = eval_channels(ch, fi / float(n))
        loc = init_standing_base(rig, c["shift_r"], 1.5, 2.2 + 0.3 * c["breath"], 3.0, c["yaw_r"] * 0.22, c["lean_r"] * 0.2)
        apply_spine_and_head(rig, loc, c["lean_f"] - 1.0 * c["breath"], c["yaw_r"] * 0.78, c["lean_r"] * 0.8,
                             c["head_yaw"], c["head_pitch"], c["head_roll"])
        rig.solve_leg_grounded(loc, "l", foot_l_tgt, knee_l_pole, toe_out_deg=12.0)
        rig.solve_leg_grounded(loc, "r", foot_r_tgt, knee_r_pole, toe_out_deg=16.0)

        rt = c["rh_turn"]
        r_pos = rig.pt(c["rh_r"], c["rh_f"], c["rh_z"])
        r_fwd = rig.vec(-0.34, 0.88, 0.22 + 0.14 * rt)
        r_palm = rig.vec(-0.74 - 0.16 * rt, -0.25, 0.28 + 0.35 * rt)
        r_rot = rig.solve_hand_relaxed_rot("r", r_fwd, r_palm)
        pole_r = rig.pt(26.5, 6.0, 94.0)

        l_pos = rig.pt(-c["lh_l"], c["lh_f"], c["lh_z"])
        l_fwd = rig.vec(0.28, 0.92, -0.22)
        l_palm = rig.vec(0.18, -0.22, -0.96)
        l_rot = rig.solve_hand_relaxed_rot("l", l_fwd, l_palm)
        pole_l = rig.pt(-26.5, 6.0, 92.0)

        mr = rig.solve_arm_relaxed(loc, "r", r_pos, r_rot, pole_r, clav_drop_deg=1.2, clav_prot_deg=4.5)
        ml = rig.solve_arm_relaxed(loc, "l", l_pos, l_rot, pole_l, clav_drop_deg=1.8, clav_prot_deg=4.2)
        rig.apply_relaxed_finger_curl(loc, "r", curl_scale=0.88)  # Holds HerbBundle cleanly
        rig.apply_relaxed_finger_curl(loc, "l", curl_scale=0.44)
        max_err = max(max_err, mr["reach_err"], ml["reach_err"])
        frames.append(loc)

    clip = rig.bake_sequence(
        "A_FemaleResearcher_SortSpecimens", fps, n, frames,
        "Female Researcher botanical specimen table sorting loop (inspecting HerbBundle & sorting specimens)"
    )
    return dict(path=clip.get_path_name(), frames=n, fps=fps, duration=4.0, max_reach_err=round(max_err, 3))


# ==============================================================================
# Clip 3: A_FemaleResearcher_StudyScroll (120f @ 30fps = 4.00 s)
# ==============================================================================
def author_study_scroll(rig: FRRigSession):
    fps, n = 30, 120
    ch = {
        "breath":    [(0.00, 0.0), (0.28, 1.0), (0.56, 0.08), (0.82, 0.92)],
        # Relaxed scholarly reading curve (natural soft upper back, zero stiff vertical posture!)
        "lean_f":    [(0.00, 13.5), (0.34, 15.0), (0.66, 12.2), (0.90, 13.8)],
        "yaw_r":     [(0.00,  3.0), (0.35, -3.5), (0.68,  4.5), (0.90,  2.5)],
        "lean_r":    [(0.00,  1.2), (0.40, -1.4), (0.75,  1.8)],
        "shift_r":   [(0.00,  1.2), (0.42, -1.4), (0.78,  1.5)],
        # Head scans lines across scroll, then briefly glances up thoughtfully mid-loop!
        "head_yaw":  [(0.00, -5.5), (0.22,  5.5), (0.46, -2.0), (0.66,  7.5), (0.84, -4.0)],
        "head_pitch":[(0.00, 14.5), (0.24, 16.0), (0.48,  4.0), (0.66,  6.5), (0.84, 15.0)],
        "head_roll": [(0.00,  1.8), (0.30, -2.2), (0.58,  2.8), (0.85,  1.2)],
        # Right hand holding FieldScroll at comfortable chest reading height
        "rh_r":      [(0.00, 10.5), (0.35, 11.8), (0.70,  9.8)],
        "rh_f":      [(0.00, 29.0), (0.35, 30.2), (0.70, 28.5)],
        "rh_z":      [(0.00,111.5), (0.35,113.0), (0.70,110.5)],
        # Left hand softly tracing parchment / steadying opposite edge (>= 18 cm clear of right hand!)
        "lh_l":      [(0.00, 11.0), (0.24,  9.5), (0.52, 13.5), (0.78, 10.0)],
        "lh_f":      [(0.00, 27.5), (0.24, 29.5), (0.52, 26.0), (0.78, 28.5)],
        "lh_z":      [(0.00,109.5), (0.24,113.0), (0.52,106.0), (0.78,111.0)],
    }

    foot_l_tgt = rig.pt(-12.5, 8.5, rig.ankle_to_sole)
    foot_r_tgt = rig.pt( 13.0, -7.5, rig.ankle_to_sole)
    knee_l_pole = rig.pt(-15.5, 44.0, 48.0)
    knee_r_pole = rig.pt( 16.0, 36.0, 48.0)

    frames = []
    max_err = 0.0
    for fi in range(n):
        c = eval_channels(ch, fi / float(n))
        loc = init_standing_base(rig, c["shift_r"], 0.8, 1.4 + 0.25 * c["breath"], 1.5, c["yaw_r"] * 0.25, c["lean_r"] * 0.25)
        apply_spine_and_head(rig, loc, c["lean_f"] - 1.0 * c["breath"], c["yaw_r"] * 0.75, c["lean_r"] * 0.75,
                             c["head_yaw"], c["head_pitch"], c["head_roll"])
        rig.solve_leg_grounded(loc, "l", foot_l_tgt, knee_l_pole, toe_out_deg=11.0)
        rig.solve_leg_grounded(loc, "r", foot_r_tgt, knee_r_pole, toe_out_deg=17.0)

        r_pos = rig.pt(c["rh_r"], c["rh_f"], c["rh_z"])
        r_fwd = rig.vec(-0.36, 0.85, 0.36)
        r_palm = rig.vec(-0.62, -0.34, 0.70)
        r_rot = rig.solve_hand_relaxed_rot("r", r_fwd, r_palm)
        pole_r = rig.pt(23.5, 4.0, 95.0)

        l_pos = rig.pt(-c["lh_l"], c["lh_f"], c["lh_z"])
        l_fwd = rig.vec(0.38, 0.84, 0.36)
        l_palm = rig.vec(0.64, -0.34, 0.68)
        l_rot = rig.solve_hand_relaxed_rot("l", l_fwd, l_palm)
        pole_l = rig.pt(-23.5, 4.0, 94.0)

        mr = rig.solve_arm_relaxed(loc, "r", r_pos, r_rot, pole_r, clav_drop_deg=2.0, clav_prot_deg=3.5)
        ml = rig.solve_arm_relaxed(loc, "l", l_pos, l_rot, pole_l, clav_drop_deg=2.2, clav_prot_deg=3.5)
        rig.apply_relaxed_finger_curl(loc, "r", curl_scale=0.82)
        rig.apply_relaxed_finger_curl(loc, "l", curl_scale=0.45)
        max_err = max(max_err, mr["reach_err"], ml["reach_err"])
        frames.append(loc)

    clip = rig.bake_sequence(
        "A_FemaleResearcher_StudyScroll", fps, n, frames,
        "Female Researcher scholarly scroll reading & note review loop (desk / wagon wait / rest)"
    )
    return dict(path=clip.get_path_name(), frames=n, fps=fps, duration=4.0, max_reach_err=round(max_err, 3))


# ==============================================================================
# Clip 4: A_FemaleResearcher_CheckHerbRack (120f @ 30fps = 4.00 s)
# ==============================================================================
def author_check_herb_rack(rig: FRRigSession):
    fps, n = 30, 120
    ch = {
        "breath":    [(0.00, 0.0), (0.28, 1.0), (0.56, 0.1), (0.82, 0.9)],
        # Gently lifted open posture reaching up toward hanging dried herbs (Z~158 cm)
        "lean_f":    [(0.00,  7.5), (0.32,  5.5), (0.65,  8.5), (0.90,  7.0)],
        "yaw_r":     [(0.00,  5.5), (0.34,  9.0), (0.68,  3.5), (0.90,  6.0)],
        "lean_r":    [(0.00, -1.8), (0.35, -3.0), (0.70, -1.0)],
        "shift_r":   [(0.00, -1.8), (0.35,  1.2), (0.70, -0.5)],
        # Head looks warmly UP toward the hanging herb bundles (negative pitch = tilt chin up!)
        "head_yaw":  [(0.00,  4.0), (0.30, 11.0), (0.62, -5.0), (0.86,  3.0)],
        "head_pitch":[(0.00,-12.0), (0.32,-17.0), (0.64,-10.5), (0.88,-13.0)],
        "head_roll": [(0.00, -2.5), (0.35,  3.2), (0.70, -1.8)],
        # Right hand reaches gracefully up to check 2 adjacent hanging bundles on the drying stand!
        "rh_r":      [(0.00, 13.5), (0.28, 19.5), (0.56,  8.5), (0.82, 14.5)],
        "rh_f":      [(0.00, 31.0), (0.28, 33.5), (0.56, 30.5), (0.82, 29.0)],
        "rh_z":      [(0.00,144.0), (0.28,149.0), (0.56,141.5), (0.82,135.5)],
        # Left hand resting naturally near left hip/pouch (clear of belt & satchel!)
        "lh_l":      [(0.00, 19.5), (0.38, 20.5), (0.75, 19.0)],
        "lh_f":      [(0.00,  9.5), (0.38, 11.5), (0.75,  8.5)],
        "lh_z":      [(0.00, 96.5), (0.38, 98.5), (0.75, 95.5)],
    }

    foot_l_tgt = rig.pt(-13.5, 9.0, rig.ankle_to_sole)
    foot_r_tgt = rig.pt( 13.5, -8.5, rig.ankle_to_sole)
    knee_l_pole = rig.pt(-16.0, 44.0, 48.0)
    knee_r_pole = rig.pt( 16.5, 36.0, 48.0)

    frames = []
    max_err = 0.0
    for fi in range(n):
        c = eval_channels(ch, fi / float(n))
        loc = init_standing_base(rig, c["shift_r"], 1.2, 1.2 + 0.2 * c["breath"], 0.8, c["yaw_r"] * 0.25, c["lean_r"] * 0.25)
        apply_spine_and_head(rig, loc, c["lean_f"] - 0.8 * c["breath"], c["yaw_r"] * 0.75, c["lean_r"] * 0.75,
                             c["head_yaw"], c["head_pitch"], c["head_roll"])
        rig.solve_leg_grounded(loc, "l", foot_l_tgt, knee_l_pole, toe_out_deg=10.0)
        rig.solve_leg_grounded(loc, "r", foot_r_tgt, knee_r_pole, toe_out_deg=19.0)

        # Right hand elevated gracefully to Z~145 cm with negative clav_drop (= clavicle LIFT +8 deg!) for clean shoulder!
        r_pos = rig.pt(c["rh_r"], c["rh_f"], c["rh_z"])
        r_fwd = rig.vec(-0.22, 0.82, 0.52)
        r_palm = rig.vec(-0.68, 0.28, -0.68)
        r_rot = rig.solve_hand_relaxed_rot("r", r_fwd, r_palm)
        pole_r = rig.pt(29.0, 12.0, 114.0)

        l_pos = rig.pt(-c["lh_l"], c["lh_f"], c["lh_z"])
        l_fwd = rig.vec(0.24, 0.76, -0.60)
        l_palm = rig.vec(0.84, -0.25, -0.48)
        l_rot = rig.solve_hand_relaxed_rot("l", l_fwd, l_palm)
        pole_l = rig.pt(-27.0, -4.0, 98.0)

        mr = rig.solve_arm_relaxed(loc, "r", r_pos, r_rot, pole_r, clav_drop_deg=-8.5, clav_prot_deg=4.5)
        ml = rig.solve_arm_relaxed(loc, "l", l_pos, l_rot, pole_l, clav_drop_deg=2.8, clav_prot_deg=1.0)
        rig.apply_relaxed_finger_curl(loc, "r", curl_scale=0.52)
        rig.apply_relaxed_finger_curl(loc, "l", curl_scale=0.36)
        max_err = max(max_err, mr["reach_err"], ml["reach_err"])
        frames.append(loc)

    clip = rig.bake_sequence(
        "A_FemaleResearcher_CheckHerbRack", fps, n, frames,
        "Female Researcher herb drying stand inspection loop (reaching up to check hanging dried herbs)"
    )
    return dict(path=clip.get_path_name(), frames=n, fps=fps, duration=4.0, max_reach_err=round(max_err, 3))


def main():
    body = ue.load_asset(SK_FR)
    if not body:
        raise RuntimeError(f"Cannot load {SK_FR}")
    rig = FRRigSession(body)
    receipt = {
        "mesh": SK_FR,
        "brew_cauldron": author_brew_cauldron(rig),
        "sort_specimens": author_sort_specimens(rig),
        "study_scroll": author_study_scroll(rig),
        "check_herb_rack": author_check_herb_rack(rig),
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    for k in ("brew_cauldron", "sort_specimens", "study_scroll", "check_herb_rack"):
        ue.log(f"[FR-WORK-DONE] {k}={receipt[k]}")


if __name__ == "__main__":
    main()
