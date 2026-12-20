"""Atomic, reversible publisher for PlatinumVeinHarvest_20261220:
  - 4 SM_LS_Rock_0{0..3}A_Platinum (new)
  - 4 MI_OreHost_Platinum_<Key> (new, parented to existing M_HillsPreciousOreMV)
  - 12 T_HillsPlatinumVeinMV_<Key>_{BC,N,ORM} (new)
  - 1 /Game/Items/Smelting/Ore/MI_platinum_ore (new, parented to existing M_Ore_Tinted)
  - 1 Content/ColdSteelData/Icons/platinum_ore.png (new 320x320 transparent RGBA icon)
Backs up modified metadata (manifest.json / import_receipt.json) with SHA-256 verification into trash/.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time
import uuid


def publish_platinum():
    root = Path(r"D:\FPS3D\FPSGAME").resolve()
    store = (root / "Content").resolve().parent
    if (store / "Content") != (root / "Content").resolve():
        raise RuntimeError("Invalid content junction")
    if "--editor-closed" not in sys.argv:
        raise RuntimeError("Pass --editor-closed only after confirming UnrealEditor.exe is closed.")

    batch = "PlatinumVeinHarvest_20261220"
    family = "OreVeinUpgrade20261204"
    info = store / "ArtProduction" / family
    run = info / batch
    source = store / "ArtProduction" / "SourceAssets" / "Production" / family
    author = source / batch
    archive = store / "trash" / family / batch
    rel_ore = Path("WorldGeneration/TemperateHills/OreRocks")
    rel_pick = Path("Items/Smelting/Ore")
    stage_content = run / "Host" / "Content"
    dest_content = store / "Content"

    def read(f: Path):
        return json.loads(f.read_text(encoding="utf-8-sig"))

    def write(f: Path, obj):
        f.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def sha(f: Path):
        return hashlib.sha256(f.read_bytes()).hexdigest()

    if (run / "published.json").exists():
        raise RuntimeError("Already published: " + str(run / "published.json"))

    imported = read(run / "imported.json")
    variants = {v["name"]: v for v in read(author / "variants.json")}
    slots = (("00A", "A_RidgeLode"), ("01A", "B_BandedSlab"), ("02A", "C_SpireVein"), ("03A", "D_ShearBlock"))
    names = {f"SM_LS_Rock_{shape}_Platinum": key for shape, key in slots}
    receipts = {r["path"].split(".")[-1]: r for r in imported["meshes"]}
    if set(receipts) != set(names):
        raise RuntimeError("Mismatched platinum batch mesh set")

    create_pairs = []
    for _, key in slots:
        for tag in ("BC", "N", "ORM"):
            f = rel_ore / f"Textures/T_HillsPlatinumVeinMV_{key}_{tag}.uasset"
            create_pairs.append((dest_content / f, stage_content / f))
        f_mi = rel_ore / f"MI_OreHost_Platinum_{key}.uasset"
        create_pairs.append((dest_content / f_mi, stage_content / f_mi))
    for name in sorted(names):
        f_sm = rel_ore / f"{name}.uasset"
        create_pairs.append((dest_content / f_sm, stage_content / f_sm))
    f_pick = rel_pick / "MI_platinum_ore.uasset"
    create_pairs.append((dest_content / f_pick, stage_content / f_pick))
    create_pairs.append((dest_content / "ColdSteelData/Icons/platinum_ore.png", author / "Icons/platinum_ore.png"))

    manifest_path = source / "manifest.json"
    index_path = info / "import_receipt.json"
    meta = read(manifest_path)
    data = read(index_path)

    existing_v = {x["name"] for x in meta.get("variants", [])}
    for name in sorted(names):
        if name in existing_v:
            meta["variants"] = [variants[name] if x["name"] == name else x for x in meta["variants"]]
        else:
            meta["variants"].append(variants[name])

    existing_m = {x["path"].split(".")[-1] for x in data.get("meshes", [])}
    for name in sorted(names):
        if name in existing_m:
            data["meshes"] = [receipts[name] if x["path"].split(".")[-1] == name else x for x in data["meshes"]]
        else:
            data["meshes"].append(receipts[name])

    data["platinum_batch"] = batch
    data["platinum_sources"] = {f"0{i}A": batch for i in range(4)}
    data["textures"] = list(dict.fromkeys(data.get("textures", []) + list(imported["textures"])))
    data["host_mis"] = list(dict.fromkeys(data.get("host_mis", []) + list(imported["instances"].values())))
    data["platinum_pickup_mi"] = imported["pickup_material"]

    work = run / "Switch"
    work.mkdir(exist_ok=True, parents=True)
    write(work / manifest_path.name, meta)
    write(work / index_path.name, data)

    entries = []
    def add(active: Path, replacement: Path, kind: str):
        if not replacement.is_file():
            raise FileNotFoundError(str(replacement))
        prior_hash = sha(active) if active.exists() else None
        if kind == "create" and active.exists():
            raise FileExistsError("Expected new asset already exists: " + str(active))
        if kind == "metadata" and not prior_hash:
            raise FileNotFoundError("Missing metadata target: " + str(active))
        trash_dst = archive / active.relative_to(store) if prior_hash else None
        entries.append(dict(
            path=str(active),
            prior_sha256=prior_hash,
            prior_bytes=active.stat().st_size if prior_hash else 0,
            archive=str(trash_dst) if trash_dst else None,
            action=kind,
            replacement=str(replacement),
            replacement_sha256=sha(replacement),
            replacement_bytes=replacement.stat().st_size,
        ))

    for dst, src in create_pairs:
        add(dst, src, "create")
    for meta_p in (manifest_path, index_path):
        add(meta_p, work / meta_p.name, "metadata")

    record = dict(
        batch=batch,
        mineral="Platinum",
        slots=names,
        files=entries,
        mode="closed",
        reason="Add V2 Cold Ice-Blue Platinum ore veins (SM_LS_Rock_0{0..3}A_Platinum, Nanite+4LOD+UCX+-45cm root), MI_platinum_ore pickup material, and 320px Icons/platinum_ore.png.",
        restore="Restore manifest.json and import_receipt.json from archive by prior_sha256; remove created Platinum assets only after removing references.",
    )
    write(run / "planned.json", record)

    pending = work / uuid.uuid4().hex
    pending.mkdir()
    for i, e in enumerate(entries):
        active = Path(e["path"])
        if e["archive"]:
            target = Path(e["archive"])
            target.parent.mkdir(exist_ok=True, parents=True)
            if not target.exists():
                shutil.copy2(active, target)
            if sha(target) != e["prior_sha256"]:
                raise RuntimeError("Backup verification failed: " + str(active))
        copy = pending / str(i)
        shutil.copy2(e["replacement"], copy)
        if sha(copy) != e["replacement_sha256"]:
            raise RuntimeError("Stage verification failed: " + str(active))

    done = []
    try:
        for i, e in enumerate(entries):
            path = Path(e["path"])
            cur = sha(path) if path.exists() else None
            if cur != e["prior_sha256"]:
                raise RuntimeError("Concurrent edit detected: " + str(path))
            path.parent.mkdir(exist_ok=True, parents=True)
            if e["action"] == "create":
                (pending / str(i)).rename(path)
            else:
                os.replace(pending / str(i), path)
            done.append(e)
            if sha(path) != e["replacement_sha256"]:
                raise RuntimeError("Publish verification mismatch: " + str(path))
        record["time"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        write(run / "published.json", record)
    except BaseException:
        for i, e in reversed(list(enumerate(done))):
            path = Path(e["path"])
            if path.exists():
                path.rename(pending / ("reverted_" + str(i)))
            if e["archive"]:
                shutil.copy2(e["archive"], path)
        raise

    print(f"PLATINUM_PUBLISHED {len(create_pairs)} new files (21 uassets + 1 icon) + 2 metadata updated")


publish_platinum()
