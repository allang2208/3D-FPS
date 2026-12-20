"""FishingCabin-R82: Headless UE 5.8 -NullRHI Audit for all 17 Realistic Fishing Audio Assets."""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

BASE = "/Game/ForestPathStudy/VillageRegion/FishingCabin/Audio"
EXPECTED_SOUNDS = [
    ("SW_Fishing_CastWhoosh_01", False),
    ("SW_Fishing_CastWhoosh_02", False),
    ("SW_Fishing_CastWhoosh_03", False),
    ("SW_Fishing_BaitPlop_01", False),
    ("SW_Fishing_BaitPlop_02", False),
    ("SW_Fishing_BaitPlop_03", False),
    ("SW_Fishing_BaitPlop_04", False),
    ("SW_Fishing_FishSplash_01", False),
    ("SW_Fishing_FishSplash_02", False),
    ("SW_Fishing_ReelSpin_Loop", True),
    ("SW_Fishing_ReelDrag_Loop", True),
    ("SW_Fishing_ReelClick_01", False),
    ("SW_Fishing_ReelClick_02", False),
    ("SW_Fishing_ReelClick_03", False),
]
EXPECTED_SHARED = [
    "ATT_Fishing_Rod_3D",
    "ATT_Fishing_Water_3D",
    "CON_Fishing_Action",
]

OUT_JSON = Path(r"F:\FPSGAMEData\ArtReviews\HillsForestPath\FishingCabin-R82\r82_ue_audio_audit.json")
OUT_JSON.parent.mkdir(parents=True, exist_ok=True)


def main():
    errors = []
    sound_rows = []
    for name, want_loop in EXPECTED_SOUNDS:
        path = f"{BASE}/{name}.{name}"
        asset = u.load_asset(path)
        if not asset or not isinstance(asset, u.SoundWave):
            errors.append(f"Missing or invalid SoundWave: {path}")
            continue
        is_loop = bool(asset.get_editor_property("looping"))
        dur = float(asset.get_editor_property("duration"))
        att = asset.get_editor_property("attenuation_settings")
        if is_loop != want_loop:
            errors.append(f"Looping mismatch on {name}: got {is_loop}, want {want_loop}")
        if dur <= 0.02:
            errors.append(f"Zero/tiny duration on {name}: {dur}")
        if not att:
            errors.append(f"Missing Attenuation on {name}")
        sound_rows.append({
            "name": name,
            "duration_s": round(dur, 3),
            "looping": is_loop,
            "attenuation": att.get_name() if att else None,
        })

    shared_ok = []
    for name in EXPECTED_SHARED:
        path = f"{BASE}/{name}.{name}"
        asset = u.load_asset(path)
        if not asset:
            errors.append(f"Missing shared audio asset: {path}")
        else:
            shared_ok.append(asset.get_name())

    report = {
        "sounds_verified": len(sound_rows),
        "expected_sounds": len(EXPECTED_SOUNDS),
        "shared_verified": shared_ok,
        "errors": errors,
        "sounds": sound_rows,
    }
    OUT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")
    u.log(f"[R82-AUDIO-AUDIT] sounds={len(sound_rows)}/{len(EXPECTED_SOUNDS)} shared={len(shared_ok)}/{len(EXPECTED_SHARED)} errors={len(errors)}")
    if errors:
        for e in errors:
            u.log_error(f"[R82-AUDIO-ERR] {e}")
        raise RuntimeError(f"R82 audio audit failed with {len(errors)} error(s)")


if __name__ == "__main__":
    main()
