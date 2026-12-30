"""Freeze the chosen CandleHusk 48 kHz mono PCM24 stems at their audition gain and action time."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil

BATCH = "AudioR1_20261229"
AUDITION = "Audition_R1_20261229"
DEST = "/Game/Monsters/CandleHusk/Audio/R1"
ROLES = {"A": "Step1 Step2 Step3 Step4 Run1 Run2 Run3 Run4 Hurt1 Hurt2",
         "B": "Idle Alert", "C": "Death Drop",
         "D": "Sweep Double Charge Touch HeavyTouch OrbCast OrbFlight OrbBreak"}


def freeze(root):
    audio = root / "ArtProduction/SourceAssets/Monsters/CandleHusk/Audio"
    source, out = audio / AUDITION, audio / BATCH
    receipts = root / "ArtProduction/CandleHusk" / BATCH
    receipts.mkdir(exist_ok=True, parents=True)
    masters = out / "FinalMasters"
    masters.mkdir(exist_ok=True, parents=True)
    info = json.loads((source / "provenance.json").read_text(encoding="utf-8"))
    metrics = {x["file"]:x for x in json.loads((source / "manifest.json").read_text(encoding="utf-8"))}
    spec, selected = [], []
    for group, value in ROLES.items():
        for role in value.split():
            stem = group + "_" + role
            name = "SW_CH_" + role
            original = source / "Candidates" / group / (stem + ".wav")
            final = masters / (name + ".wav")
            # Audition stems already have 46 Hz HP, ceiling, edge fades and loop folds.
            # A second automated trim would shift multi-hit peaks and the orb launch.
            shutil.copyfile(original, final)
            selected.append(dict(role=role, source=stem, master=final.name, metrics=metrics[original.name],
                                 sha256=hashlib.sha256(original.read_bytes()).hexdigest(),
                                 trimmed_lead_ms=0, applied_gain_db=0, edit=info["edits"][stem]))
            spec.append(dict(asset_name=name, destination_path=DEST, wav_path=final.as_posix(),
                             looping=role in ("Idle", "OrbFlight"), loading_behavior="FORCE_INLINE",
                             compression_type="PCM", source_provenance=AUDITION + "/" + stem))
    doc = dict(source_batch=AUDITION, model=None, seed=info["seed"], sources=info["sources"],
               rate=info["rate"], format=info["format"], times=info["times"], layer_fields=info["layer_fields"],
               assets=selected, package=DEST)
    for path, data in [(out/"provenance.json",doc), (out/"import_spec.json",dict(sounds=spec))]:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(spec)} selected PCM masters in {masters}")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--data-root", type=Path, required=True)
    freeze(cli.parse_args().data_root.resolve())
