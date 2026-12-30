"""Preserve the chosen Stele Cantor R1 game-time samples exactly, including pre-roll and loop wraps."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil

BATCH = "AudioR1_20261229"
AUDITION = "Audition_R1_20261229"
DEST = "/Game/Monsters/SteleCantor/Audio/R1"
CHOICES = {
    "A": "Idle Windup Down",
    "B": "Walk1 Walk2 Walk3 Walk4 Run1 Run2 Run3 Run4 Right RingHit Backstep Knockdown GetUp RingFall",
    "C": "WideSpray Pin Hurt1 Hurt2 Stun",
    "D": "Alert Combo Left ClawHit Flight Land Whiff Catch Death",
}


def freeze(base):
    audio = base / "ArtProduction/SourceAssets/Monsters/SteleCantor/Audio"
    source, output = audio / AUDITION, audio / BATCH
    masters = output / "FinalMasters"
    masters.mkdir(parents=True, exist_ok=True)
    (base / "ArtProduction/SteleCantor" / BATCH).mkdir(parents=True, exist_ok=True)
    prior = json.loads((source / "provenance.json").read_text(encoding="utf-8"))
    metrics = {x["file"]:x for x in json.loads((source / "manifest.json").read_text(encoding="utf-8"))}
    imported, selected = [], []
    for group, names in CHOICES.items():
        for role in names.split():
            key = group + "_" + role
            name = "SW_SC_" + role
            src = source / "Candidates" / group / (key + ".wav")
            dest = masters / (name + ".wav")
            # Candidates are already mono PCM24, 48 kHz, high-passed and peak limited.
            # No second normalisation, silence removal or crossfade across attack phases.
            shutil.copyfile(src, dest)
            record = dict(role=role, source=key, master=dest.name, metrics=metrics[src.name],
                          sha256=hashlib.sha256(src.read_bytes()).hexdigest(), edit=prior["edits"][key],
                          applied_gain_db=0, trimmed_lead_ms=0)
            selected.append(record)
            imported.append(dict(asset_name=name, destination_path=DEST, wav_path=dest.as_posix(),
                                 looping=role in prior["loops"], compression_type="PCM",
                                 loading_behavior="FORCE_INLINE", source_provenance=AUDITION + "/" + key))
    report = {k:prior[k] for k in ("rate","format","model","seed","method","sources","layer_fields",
                                    "loops","times")}
    report.update(batch=BATCH, source_batch=AUDITION, assets=selected, package=DEST)
    for filename, obj in [("provenance.json",report), ("import_spec.json",dict(sounds=imported))]:
        (output / filename).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(imported)} selected PCM masters in {masters}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--data-root", type=Path, required=True)
    freeze(cli.parse_args().data_root.resolve())
