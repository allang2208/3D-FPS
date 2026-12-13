"""Blender 5.1 Builder for M4 Restored Middle Bridge Span (SM_CAV_M4_BridgeRepairSpan.fbx).

Spans X in [796..1224] cm to seamlessly bridge the shattered center chasm of SM_CAV_T_M4_Kit
when the player succeeds at the Crimson Broken Bridge event (cursedBrokenBridge).
Reuses 100% existing M4 material slots (DarkWood, DeckPlank, ScaleIron) -> +0 MB VRAM!
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

import bmesh

TOOLS_DIR = Path(r"D:/FPS3D/FPSGAME/Tools/WorldGeneration/QuarryCavern")
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import sculpt_cavern_r12_kits as K12

OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/BridgeSign")
OUT_DIR.mkdir(parents=True, exist_ok=True)
REPAIR_FBX = OUT_DIR / "SM_CAV_M4_BridgeRepairSpan.fbx"


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def main():
    rng = random.Random(4848)
    bm = bmesh.new()

    # Material slots: 0=DarkWood, 1=DeckPlank, 2=ScaleIron
    # 1) 4 Heavy Oak Longitudinal Stringers bridging X=796..1224
    for sy in (-215.0, -105.0, 105.0, 215.0):
        K12.add_beam_ue(bm, (796.0, sy, -17.5), (1224.0, sy, -17.5), 23.0, 28.0, mat_idx=0, bevel_cm=0.5)
        # Forged iron splice clamps gripping entry & exit deck joints
        for jx in (812.0, 1208.0):
            K12.add_box_ue(bm, (jx, sy, -17.5), (28.0, 27.0, 32.0), mat_idx=2, bevel_cm=0.35)

    # 2) Solid under-deck sheathing (100% watertight walkable floor backing, 0 plank-gap ray drop!)
    K12.add_box_ue(bm, (1010.0, 0.0, -5.0), (418.0, 468.0, 4.8), mat_idx=0, bevel_cm=0.3)

    # 3) 13 Restored Weathered-Oak Deck Planks riding flush (Z=-0.2, top +3.3cm) over broken stubs
    n_planks = 13
    for pi in range(n_planks):
        px = lerp(816.0, 1204.0, (pi + 0.5) / n_planks)
        K12.add_box_ue(
            bm,
            (px, rng.uniform(-3.0, 3.0), -0.2 + rng.uniform(-0.35, 0.35)),
            (28.5, rng.uniform(478.0, 494.0), 7.0),
            rot_pyr=(rng.uniform(-0.4, 0.4), rng.uniform(-0.6, 0.6), 0.0),
            mat_idx=1,
            bevel_cm=0.35,
        )

    # 4) Under-bridge forged iron cross-ties & reinforcement bars
    for bx in (890.0, 1010.0, 1130.0):
        K12.add_beam_ue(bm, (bx, -222.0, -28.0), (bx, 222.0, -28.0), 14.0, 16.0, mat_idx=0, bevel_cm=0.35)
        for sy in (-215.0, 215.0):
            K12.add_box_ue(bm, (bx, sy, -26.0), (22.0, 26.0, 14.0), mat_idx=2, bevel_cm=0.25)

    # 5) Restored Guardrails (sy = +-232, X=772..1248) + Center Posts at X=1010 with iron collars
    for sy in (-232.0, 232.0):
        K12.add_beam_ue(bm, (772.0, sy, 98.0), (1248.0, sy, 98.0), 13.0, 14.0, mat_idx=0, bevel_cm=0.35)
        K12.add_beam_ue(bm, (772.0, sy, 52.0), (1248.0, sy, 52.0),  9.5, 10.5, mat_idx=0, bevel_cm=0.25)
        # Restored center post (removed in broken kit!)
        K12.add_beam_ue(bm, (1010.0, sy, -28.0), (1010.0, sy, 114.0), 16.0, 16.0, mat_idx=0, bevel_cm=0.4)
        K12.add_box_ue(bm, (1010.0, sy, 100.0), (20.5, 20.5, 12.0), mat_idx=2, bevel_cm=0.25)
        K12.add_box_ue(bm, (1010.0, sy, 10.0),  (20.5, 20.5, 12.0), mat_idx=2, bevel_cm=0.25)
        # Iron splice brackets tying restored rails cleanly into intact 772 / 1248 posts
        for jx in (790.0, 1230.0):
            K12.add_box_ue(bm, (jx, sy, 98.0), (18.0, 16.5, 16.5), mat_idx=2, bevel_cm=0.2)

    meta, _ = K12.export_r12_kit(
        bm, "SM_CAV_M4_BridgeRepairSpan", REPAIR_FBX,
        ["DarkWood", "DeckPlank", "ScaleIron"],
        floor_z_fn=lambda x, y: -30.0,
    )
    print("REPAIR_SPAN_BLENDER_OK", json.dumps(meta, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
