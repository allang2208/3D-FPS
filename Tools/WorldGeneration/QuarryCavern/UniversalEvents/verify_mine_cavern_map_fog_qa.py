"""Headless UE 5.8 Visual & Functional QA for White Cliffs Quarry Cavern Dungeon Map + War Fog + gamedev Scouting:
  1) Loads /Game/GameMaps/Design/L_QuarryCavern_Subject READ-ONLY & generates Seed 48232.
  2) Invokes UDungeonEventSystemTools.capture_mine_cavern_map_qa(OUT_DIR):
     - Walks R8 Camp -> R9 Split -> Tunnel 0 -> M-room 1 -> Tunnel 1 -> M-room 2
     - Verifies War-Fog Bug #1 fix (wall 35cm behind player still reveals open tiles ahead)
     - Verifies gamedev 3-state fog: Visited rooms, Scouted adjacent room, Boss room still Hidden
     - Captures live 1280x720 Slate GPU PNG #1: 01_MineMap_MidExplore_WarFog.png
     - Invokes RevealNodesByDepth(2) (gamedev F-REVEAL-NODES scouting)
     - Captures live 1280x720 Slate GPU PNG #2: 02_MineMap_AfterScoutRevealDepth2.png
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR = Path(r"F:\FPSGAMEData\ArtReviews\QuarryCavernR8\MineMapWarFog_Pass2_Silhouette")

lvl_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    lvl_sub.load_level(CAVERN_MAP)

    gen = None
    for a in actor_sub.get_all_level_actors():
        if a.get_class().get_name() == "MineCavernDungeonGenerator":
            gen = a
            break
    if not gen or not bool(gen.generate_with_seed(48232)):
        raise RuntimeError("Failed generating Seed 48232 in L_QuarryCavern_Subject")

    raw = str(u.DungeonEventSystemTools.capture_mine_cavern_map_qa(str(OUT_DIR)))
    print(f"[QA-MINEMAP] {raw}", flush=True)
    data = json.loads(raw)
    (OUT_DIR / "mine_map_qa_audit.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    if not data.get("ok"):
        raise RuntimeError(f"CaptureMineCavernMapQA failed: {raw}")
    print("[QA-MINEMAP-PASS] All Mine Cavern War-Fog & gamedev scouting checks passed!", flush=True)


if __name__ == "__main__":
    main()
