"""Freeze ten approved LanternHusk stems and keep twelve CandleHusk references."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil

BATCH = "AudioR1_20261229"
AUDITION = "Audition_R1_20261229"
DEST = "/Game/Monsters/LanternHusk/Audio/R1"
ROLES = {"A": ("Rattle", "Hurt1", "Hurt2"), "B": ("Idle", "Alert"),
         "C": ("Hook", "Cast", "Death", "Cage"), "D": ("Axe",)}


def freeze(base):
    audio = base / "ArtProduction/SourceAssets/Monsters/LanternHusk/Audio"
    source, out = audio / AUDITION, audio / BATCH
    masters = out / "FinalMasters"
    masters.mkdir(parents=True, exist_ok=True)
    (base / "ArtProduction/LanternHusk" / BATCH).mkdir(parents=True, exist_ok=True)
    provenance = json.loads((source / "provenance.json").read_text(encoding="utf-8"))
    stats = {x["file"]:x for x in json.loads((source / "manifest.json").read_text(encoding="utf-8"))}
    imports, stems = [], []
    for group, roles in ROLES.items():
        for role in roles:
            stem = group + "_" + role
            original = source / "Candidates" / group / (stem + ".wav")
            name = "SW_LH_" + role
            final = masters / (name + ".wav")
            # The chosen 48 kHz mono PCM24 files already carry gain, HP and seam edits.
            # Preserve all samples including the 0.74s launch and the 7.2s idle fold.
            shutil.copyfile(original, final)
            stems.append(dict(role=role, source=stem, master=final.name, metrics=stats[original.name],
                              sha256=hashlib.sha256(original.read_bytes()).hexdigest(),
                              trimmed_lead_ms=0, applied_gain_db=0, edit=provenance["edits"][stem]))
            imports.append(dict(asset_name=name, destination_path=DEST, wav_path=final.as_posix(),
                                looping=role == "Idle", loading_behavior="FORCE_INLINE",
                                compression_type="PCM", source_provenance=AUDITION + "/" + stem))
    doc = {k:provenance[k] for k in ("rate", "format", "timings", "model", "seed", "layer_fields")}
    used = {i[0] for row in stems for i in row["edit"]["layers"]}
    doc.update(source_batch=AUDITION, assets=stems, package=DEST,
               sources={k:v for k,v in provenance["sources"].items() if k in used or k.startswith("CH_")},
               shared={key:"/Game/Monsters/CandleHusk/Audio/R1/SW_CH_"+key for key in provenance["shared"]})
    for filename, data in [("provenance.json",doc), ("import_spec.json",dict(sounds=imports))]:
        (out / filename).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(stems)} picked masters, {len(doc['shared'])} shared references, {masters}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-root", type=Path, required=True)
    freeze(parser.parse_args().data_root.resolve())
