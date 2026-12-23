"""Select the signed-off V42 layers without resampling or altering the timing."""
from pathlib import Path
import argparse
import json
import re
import shutil

GROUPS = {
    # Full-level radius, falloff (cm), simultaneous voices across all nearby lords.
    "Movement": (520, 2050, 10),
    "Action": (815, 2850, 12),
    "Contact": (690, 2450, 8),
    "Impact": (1060, 3750, 8),
    "Power": (1100, 3950, 7),
    "Wave": (980, 3150, 8),
}
DEST = "/Game/Monsters/Loadbearer/AudioV43"


def select(source, target):
    root = Path(__file__).resolve().parents[4]
    table = root / "Source/FPSGAME/Monsters/LoadbearerSounds.inl"
    data = json.loads((source / "Receipts/manifest.json").read_text(encoding="utf8"))
    masters = target / "FinalMasters"
    masters.mkdir(parents=True, exist_ok=True)
    plan = dict(sounds=[], attenuations={}, concurrencies={})
    for group, (inner, falloff, count) in GROUPS.items():
        plan["attenuations"][group] = dict(name="ATT_LB_"+group, destination_path=DEST,
            inner_radius=inner, falloff_distance=falloff, spatialize=True, attenuate=True)
        plan["concurrencies"][group] = dict(name="CON_LB_"+group, destination_path=DEST,
            max_count=count, resolution_rule="STOP_OLDEST", limit_to_owner=False)
    metadata = {}
    for line in table.read_text(encoding="utf8").splitlines():
        if not line.startswith("LB_CUE("):
            continue
        role, style, stem, group = re.fullmatch(r"LB_CUE\((\w+), ([AB]), (\w+), (\w+)\)", line).groups()
        name = "SW_LB_"+role
        path = masters / (name+".wav")
        take = source / "Candidates" / style / (stem+".wav")
        if take.is_file():
            shutil.copyfile(take, path)
        elif not path.is_file():
            raise FileNotFoundError(f"Missing selected master {path} and source {take}")
        metadata[role] = dict(version="V42", mix=style, stem=stem, group=group,
            **data[style]["cues"][stem])
        plan["sounds"].append(dict(wav_path=path.as_posix(), destination_path=DEST,
            asset_name=name, volume=1.0, pitch=1.0, looping=False, compression_quality=95,
            loading_behavior="FORCE_INLINE", attenuation=group, concurrency=group,
            source_provenance=f"Loadbearer V42 {style}/{stem} -> V43 {role}"))
    (target/"import.json").write_text(json.dumps(plan, indent=2), encoding="utf8")
    (target/"selection.json").write_text(json.dumps(metadata, indent=2), encoding="utf8")
    print(len(metadata), "masters selected")


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("source", type=Path)
    args.add_argument("target", type=Path)
    options = args.parse_args()
    select(options.source.resolve(), options.target.resolve())
