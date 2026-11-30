"""Scoped publication of weight-differentiated 3P backpack physics profiles via config_transaction.py."""
import json
import os
import runpy
from pathlib import Path

P = Path(__file__).resolve().parents[2]
R = Path(os.environ.get("BACKPACK_FIT_RUN_DIR", P / "SourceAssets/BackpackFit20261024/PhysicsContactFitR5"))

PROFILES = {
    "ue_simple_sling_bag": {
        "frequency_hz": 3.10, "damping": 0.46, "max_angle_degrees": 5.5,
        "max_bounce_cm": 1.45, "response_scale": 2.60,
    },
    "ue_portable_backpack": {
        "frequency_hz": 3.25, "damping": 0.46, "max_angle_degrees": 5.2,
        "max_bounce_cm": 1.55, "response_scale": 2.55, "max_displacement_cm": 3.9,
        "gravity_sag_cm": 0.50, "max_separation_cm": 0.85, "pad_compression_cm": 0.26,
    },
    "ue_mountain_backpack": {
        "frequency_hz": 3.00, "damping": 0.45, "max_angle_degrees": 5.5,
        "max_bounce_cm": 1.65, "response_scale": 2.65, "max_displacement_cm": 4.1,
        "gravity_sag_cm": 0.55, "max_separation_cm": 0.90, "pad_compression_cm": 0.28,
    },
    "ue_pathfinder_backpack": {
        "frequency_hz": 2.70, "damping": 0.48, "max_angle_degrees": 4.6,
        "max_bounce_cm": 1.40, "response_scale": 2.40, "max_displacement_cm": 3.7,
        "gravity_sag_cm": 0.60, "max_separation_cm": 0.85, "pad_compression_cm": 0.28,
    },
    "ue_expedition_backpack": {
        "frequency_hz": 2.45, "damping": 0.50, "max_angle_degrees": 4.3,
        "max_bounce_cm": 1.35, "response_scale": 2.35, "max_displacement_cm": 3.6,
        "gravity_sag_cm": 0.68, "max_separation_cm": 0.85, "pad_compression_cm": 0.30,
    },
    "ue_farreach_backpack": {
        "frequency_hz": 2.40, "damping": 0.52, "max_angle_degrees": 4.0,
        "max_bounce_cm": 1.25, "response_scale": 2.25, "max_displacement_cm": 3.5,
        "gravity_sag_cm": 0.65, "max_separation_cm": 0.82, "pad_compression_cm": 0.30,
    },
    "ue_special_duty_backpack": {
        "frequency_hz": 2.28, "damping": 0.54, "max_angle_degrees": 3.8,
        "max_bounce_cm": 1.18, "response_scale": 2.15, "max_displacement_cm": 3.4,
        "gravity_sag_cm": 0.70, "max_separation_cm": 0.80, "pad_compression_cm": 0.30,
    },
}


def main() -> None:
    writer = runpy.run_path(str(P / "Tools/PlayerBody/config_transaction.py"))
    path = P / "Content/ColdSteelData/player_body.json"
    before = path.read_bytes()
    body = json.loads(before.decode("utf-8-sig"))
    owned = []

    for prefix in [(), ("body_variants", "kaitlin")]:
        for item, params in PROFILES.items():
            node = body
            for k in prefix + ("outfits", item, "backpack_motion"):
                node = node.setdefault(k, {})
            for pk, pv in params.items():
                node[pk] = pv
                owned.append(prefix + ("outfits", item, "backpack_motion", pk))

    receipt = writer["commit"](path, before, body, owned_paths=owned, producer=__file__)
    R.mkdir(parents=True, exist_ok=True)
    (R / "motion_profiles_published.json").write_text(
        json.dumps({"profiles": PROFILES, "receipt": receipt}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print("BACKPACK_MOTION_PROFILES_PUBLISHED", len(owned))


if __name__ == "__main__":
    main()
