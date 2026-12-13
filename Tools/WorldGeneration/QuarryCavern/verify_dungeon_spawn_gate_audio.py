"""Headless UE 5.8 NullRHI QA audit for Dungeon Monster Spawn SFX & Dungeon Iron Portcullis Gate Audio.

Verifies:
  1. /Game/Audio/DungeonSpawn20261213/S_DungeonMonsterSpawn + ATT + CON properties
  2. /Game/WorldGeneration/TemperateHills/VillageDefenses/GateAudio/S_VillageIronGate + ATT
  3. AMineCavernPortcullisGate & ADungeonRoomGate CDOs bind GateMotionAudio -> S_VillageIronGate
  4. DefaultGame.ini always-cook coverage for both audio directories
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import unreal as ue


def main() -> None:
    spawn_pkg = "/Game/Audio/DungeonSpawn20261213/S_DungeonMonsterSpawn"
    gate_pkg = "/Game/WorldGeneration/TemperateHills/VillageDefenses/GateAudio/S_VillageIronGate"

    spawn_wave = ue.load_asset(spawn_pkg)
    gate_wave = ue.load_asset(gate_pkg)

    problems = []
    if not isinstance(spawn_wave, ue.SoundWave):
        problems.append(f"Missing or invalid USoundWave: {spawn_pkg}")
    if not isinstance(gate_wave, ue.SoundWave):
        problems.append(f"Missing or invalid USoundWave: {gate_pkg}")

    spawn_info = {}
    if isinstance(spawn_wave, ue.SoundWave):
        dur = float(spawn_wave.get_editor_property("duration"))
        looping = bool(spawn_wave.get_editor_property("looping"))
        lb = str(spawn_wave.get_editor_property("loading_behavior"))
        att = spawn_wave.get_editor_property("attenuation_settings")
        con_set = spawn_wave.get_editor_property("concurrency_set")
        con_paths = sorted(c.get_path_name() for c in con_set) if con_set else []
        att_info = {}
        if att:
            s = att.get_editor_property("attenuation")
            ext = s.get_editor_property("attenuation_shape_extents")
            att_info = {
                "path": att.get_path_name(),
                "attenuate": bool(s.get_editor_property("attenuate")),
                "spatialize": bool(s.get_editor_property("spatialize")),
                "inner_radius": float(ext.x),
                "falloff_distance": float(s.get_editor_property("falloff_distance")),
            }
            if not att_info["attenuate"] or att_info["spatialize"] or att_info["inner_radius"] < 1500.0:
                problems.append(f"Unexpected ATT_DungeonMonsterSpawn settings: {att_info}")
        else:
            problems.append("S_DungeonMonsterSpawn missing attenuation_settings")
        if not con_paths:
            problems.append("S_DungeonMonsterSpawn missing concurrency_set")
        if dur < 2.0 or looping:
            problems.append(f"Unexpected S_DungeonMonsterSpawn dur={dur} looping={looping}")
        if "FORCE_INLINE" not in lb:
            problems.append(f"Expected FORCE_INLINE loading_behavior, got {lb}")
        spawn_info = {
            "path": spawn_wave.get_path_name(),
            "duration_sec": round(dur, 4),
            "looping": looping,
            "loading_behavior": lb,
            "attenuation": att_info,
            "concurrencies": con_paths,
        }

    gate_info = {}
    if isinstance(gate_wave, ue.SoundWave):
        dur = float(gate_wave.get_editor_property("duration"))
        att = gate_wave.get_editor_property("attenuation_settings")
        gate_info = {
            "path": gate_wave.get_path_name(),
            "duration_sec": round(dur, 4),
            "attenuation_path": att.get_path_name() if att else None,
        }

    # Verify CDOs of both dungeon iron portcullis gate classes bind S_VillageIronGate
    cdo_checks = {}
    for cls_name in ("MineCavernPortcullisGate", "DungeonRoomGate"):
        cls = getattr(ue, cls_name, None)
        if not cls:
            problems.append(f"Missing UClass ue.{cls_name}")
            continue
        cdo = ue.get_default_object(cls)
        audio_comp = None
        for comp in cdo.get_components_by_class(ue.AudioComponent):
            if "GateMotionAudio" in comp.get_name():
                audio_comp = comp
                break
        if not audio_comp:
            problems.append(f"{cls_name} CDO missing GateMotionAudio UAudioComponent")
            continue
        snd = audio_comp.get_editor_property("sound")
        snd_path = snd.get_path_name() if snd else None
        cdo_checks[cls_name] = {
            "component": audio_comp.get_name(),
            "sound_path": snd_path,
            "matches_town_iron_gate": bool(snd_path and "S_VillageIronGate" in snd_path),
            "auto_activate": bool(audio_comp.get_editor_property("auto_activate")),
        }
        if not cdo_checks[cls_name]["matches_town_iron_gate"]:
            problems.append(f"{cls_name} GateMotionAudio sound mismatch: {snd_path}")
        if cdo_checks[cls_name]["auto_activate"]:
            problems.append(f"{cls_name} GateMotionAudio should have bAutoActivate=False")

    # Verify DefaultGame.ini cook coverage
    proj_dir = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
    ini_text = (proj_dir / "Config" / "DefaultGame.ini").read_text(encoding="utf-8", errors="ignore")
    cook_checks = {
        "dungeon_spawn_audio_cooked": 'Path="/Game/Audio/DungeonSpawn20261213"' in ini_text,
        "village_defenses_cooked": 'Path="/Game/WorldGeneration/TemperateHills/VillageDefenses"' in ini_text,
    }
    for k, ok in cook_checks.items():
        if not ok:
            problems.append(f"DefaultGame.ini missing cook entry: {k}")

    receipt = {
        "schema_version": 1,
        "audited_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "pass": len(problems) == 0,
        "problem_count": len(problems),
        "problems": problems,
        "dungeon_monster_spawn_audio": spawn_info,
        "town_iron_gate_audio": gate_info,
        "gate_cdo_checks": cdo_checks,
        "cook_checks": cook_checks,
        "runtime_tested": False,
    }

    receipt_path = Path(
        os.environ.get(
            "FPSGAME_AUDIO_QA_RECEIPT",
            "F:/FPSGAMEData/ArtProduction/DungeonMonsterSpawn/20261213/audio_qa_receipt.json",
        )
    )
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log(f"DUNGEON_AUDIO_QA_RESULT pass={receipt['pass']} problems={len(problems)} receipt={receipt_path}")
    if problems:
        raise RuntimeError(f"Dungeon audio QA failed with {len(problems)} problem(s): {problems}")


if __name__ == "__main__":
    main()
