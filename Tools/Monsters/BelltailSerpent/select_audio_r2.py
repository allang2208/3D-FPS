"""Belltail R2: rebuild from the original pre-limiter buses, never stack the solo audition prints."""
import argparse
from pathlib import Path
import json
import hashlib
import shutil

import numpy as np
import soundfile as sf
import compose_belltail_armor_r2 as armor
from compose_belltail_armor_r2 import RATE, db, tone, active, match, envelope, first

RELEASE = "AudioR2_20261229"
DEST = "/Game/Monsters/BelltailSerpent/Audio/R2"
GROUPS = {
    "A": "Idle Rattle",
    "B": "Sweep SweepDrop TailHit RearDrop SlamDrop Gather Resonate Release Whip Lift Beat1 Beat2 Beat3 TailFall",
    "C": "Shriek ShriekHit Counter1 Counter2 Break Expose Expose6 StunIn Stun Recover",
    "D": "Awake Start Crawl Rush Brake Bite FangHit Lunge Slam Wave Hurt1 Hurt2 Push Death Fall",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def release(base):
    armor.setup(base)
    folder = base / "ArtProduction/SourceAssets/Monsters/BelltailSerpent/Audio"
    one, two, out = folder / first.BATCH, folder / armor.BATCH, folder / RELEASE
    master = out / "FinalMasters"
    master.mkdir(parents=True, exist_ok=True)
    (base / "ArtProduction/BelltailSerpent" / RELEASE).mkdir(parents=True, exist_ok=True)
    old = json.loads((one / "provenance.json").read_text(encoding="utf-8"))
    old["lengths"] = {x["file"]:x["seconds"] for x in json.loads((one/"manifest.json").read_text(encoding="utf-8"))}
    prior = json.loads((two / "provenance.json").read_text(encoding="utf-8"))
    tracks = dict(np.load(two / "armor_motion.npz"))
    group = {role:g for g,roles in GROUPS.items() for role in roles.split()}
    records, spec = [], []
    for role in first.LABELS:
        if role in {"Gather", "Resonate", "Release", "Whip"}:
            continue
        g = group[role]
        name = "SW_BT_" + role
        dest = master / (name + ".wav")
        tag = g + "_" + role
        core_edit = prior["edits"][tag]
        pick = {"role":role, "base":tag, "master":dest.name}
        if role in armor.MOTION_GAIN:
            core,_ = armor.preserve(old, role, "ABCD".index(g))
            drag = prior["edits"]["D_"+role]
            joint = prior["edits"]["B_"+role]
            ground,_,_ = armor.metal(role,3,len(core),drag["seed"],tracks)
            _,chain,_ = armor.metal(role,1,len(core),joint["seed"],tracks)
            edge,_ = armor.accent(role,1,len(core)/RATE)
            # The stored edit gains are BEFORE the R2 limiter, unlike the Components WAVs.
            x = (core * db(core_edit["core_gain_db"]) + ground * drag["friction_scale"]
                 + chain * joint["friction_scale"] + edge * db(joint["accent_gain_db"]))
            if role in first.LOOPS:
                x = tone(np.tile(x,2),46,16900)[len(core):]
            else:
                x = envelope(tone(x,46,16900),.001,.036)
            x = match(3.5*np.tanh(x/(3.5*max(1.e-7,active(x)))),core_edit["rms_target"])
            sf.write(dest,x,RATE,subtype="PCM_24")
            pick.update(ground="D_"+role, joints="B_"+role, ground_seed=drag["seed"], joint_seed=joint["seed"])
        else:
            shutil.copyfile(two / "Candidates" / g / (tag + ".wav"),dest)
        pick.update(sha256=sha(dest),frames=sf.info(dest).frames,loop=role in first.LOOPS)
        records.append(pick)
        if role == "Shriek":  # Donor for ResonantRoar only.
            continue
        spec.append(dict(asset_name=name,destination_path=DEST,wav_path=dest.as_posix(),
                         looping=pick["loop"],loading_behavior="FORCE_INLINE",compression_type="PCM",
                         source_provenance=armor.BATCH+"/"+tag+("+D_ground+B_joints" if "ground" in pick else "")))
    report = dict(batch=RELEASE,format="mono PCM24",rate=RATE,package=DEST,assets=records,
                  parent=armor.BATCH,source_manifest=sha(two/"provenance.json"),
                  timings=prior["timings"],motion=dict(geometry=prior["geometry"],curves=prior["curves"],
                         distance_cm=416,reference_cm_s=[205,420],sweep_rate=1.22),sources=prior["sources"],
                  recipe=sha(Path(__file__)),arena_bell="not imported; remains owned by AHedgeThornBell")
    for path,obj in [(out/"provenance.json",report),(out/"import_spec.json",dict(sounds=spec))]:
        path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf-8")
    print(len(records),"masters,",sum("ground" in item for item in records),"D/B remixes",master)


if __name__ == "__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--data-root",type=Path,required=True)
    release(cli.parse_args().data_root.resolve())
