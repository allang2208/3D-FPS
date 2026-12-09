"""Headless UE 5.8 (-NullRHI) Audit & Map Save for QuarryCavern T2/T4 Spatial Water Ambience."""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
AUDIT_OUT  = Path(r"F:/FPSGAMEData/ArtProduction/QuarryCavern/Audio20261208/audio_attach_audit.json")


def main():
    world = u.EditorLoadingAndSavingUtils.load_map(CAVERN_MAP)
    if not world:
        raise RuntimeError(f"Failed loading {CAVERN_MAP}")
    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    gen = next((a for a in actor_sub.get_all_level_actors() if a.get_class().get_name() == "MineCavernDungeonGenerator"), None)
    if not gen:
        raise RuntimeError("Missing AMineCavernDungeonGenerator")

    if not gen.generate_with_seed(70001):
        raise RuntimeError("generate_with_seed(70001) failed")

    t2_audios = []
    t4_audios = []
    for act in actor_sub.get_all_level_actors():
        lbl = act.get_actor_label()
        for ac in act.get_components_by_class(u.AudioComponent):
            tags = [str(t) for t in ac.get_editor_property("component_tags")]
            if "MineCavern.WaterAmbience" not in tags:
                continue
            snd = ac.get_editor_property("sound")
            loc = ac.get_world_location()
            rec = {
                "actor": lbl,
                "sound": snd.get_path_name() if snd else None,
                "spatialize": bool(ac.get_editor_property("allow_spatialization")),
                "override_att": bool(ac.get_editor_property("override_attenuation")),
                "auto_activate": bool(ac.get_editor_property("auto_activate")),
                "world_loc": [round(loc.x, 1), round(loc.y, 1), round(loc.z, 1)],
                "tags": tags,
            }
            if "MineCavern.WaterAmbience.T2Drips" in tags:
                t2_audios.append(rec)
            elif "MineCavern.WaterAmbience.T4Waterfall" in tags:
                t4_audios.append(rec)

    if len(t2_audios) != 3:
        raise RuntimeError(f"Expected 3 T2 drip audio components, got {len(t2_audios)}: {t2_audios}")
    if len(t4_audios) != 1:
        raise RuntimeError(f"Expected 1 T4 waterfall audio component, got {len(t4_audios)}: {t4_audios}")

    gen.set_editor_property("preview_seed", 70001)
    if not u.EditorLoadingAndSavingUtils.save_dirty_packages(True, True):
        u.EditorLoadingAndSavingUtils.save_map(world, CAVERN_MAP)

    audit = {
        "batch": "QuarryCavernAudio20261208",
        "seed": 70001,
        "t2_drip_audio_count": len(t2_audios),
        "t4_waterfall_audio_count": len(t4_audios),
        "t2_audios": t2_audios,
        "t4_audios": t4_audios,
        "ok": True,
    }
    AUDIT_OUT.parent.mkdir(parents=True, exist_ok=True)
    AUDIT_OUT.write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"WATER_AUDIO_ATTACH_OK | t2={len(t2_audios)} | t4={len(t4_audios)}", flush=True)


if __name__ == "__main__":
    main()
