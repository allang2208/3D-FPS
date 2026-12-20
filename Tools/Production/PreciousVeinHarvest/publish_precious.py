"""Atomic, reversible publisher for PreciousVeinHarvest_20261220
(SM_LS_Rock_0{0..3}A_{Copper,Silver,Gold} + M_HillsPreciousOreMV + 12 MIs + 36 2K PBR maps).
Run via mcp_call_codex.ps1 -PythonScript when the main UE editor is open, or with --editor-closed when UE is closed.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time
import uuid


def publish_precious():
    root = Path(r"D:\FPS3D\FPSGAME").resolve()
    if not (root / "FPSGAME.uproject").is_file():
        raise RuntimeError("Not FPSGAME")
    store = (root / "Content").resolve().parent
    if (store / "Content") != (root / "Content").resolve():
        raise RuntimeError("Invalid content junction")

    try:
        import unreal as ue
    except ImportError:
        if "--editor-closed" not in sys.argv:
            raise RuntimeError("Use mcp_call_codex.ps1 -PythonScript while UE is open, or pass --editor-closed.")
        ue = None

    if ue:
        if Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve() != root:
            raise RuntimeError("Connected editor is not FPSGAME")
        if (
            ue.get_editor_subsystem(ue.LevelEditorSubsystem).is_in_play_in_editor()
            or ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_game_world()
        ):
            raise RuntimeError("PIE_ACTIVE: exit Play-in-Editor before publishing precious ore assets.")

    batch = "PreciousVeinHarvest_20261220"
    family = "OreVeinUpgrade20261204"
    info = store / "ArtProduction" / family
    run = info / batch
    source = store / "ArtProduction" / "SourceAssets" / "Production" / family
    author = source / batch
    archive = store / "trash" / family / batch
    rel = Path("WorldGeneration/TemperateHills/OreRocks")
    stage = run / "Host" / "Content" / rel
    dest = store / "Content" / rel

    def read(f: Path):
        return json.loads(f.read_text(encoding="utf-8-sig"))

    def write(f: Path, obj):
        f.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def sha(f: Path):
        return hashlib.sha256(f.read_bytes()).hexdigest()

    def guard(f: Path):
        if not f.resolve().is_relative_to(store) or f.resolve() != f.absolute():
            raise RuntimeError("Path outside store or junction: " + str(f))
        if f.exists() and (not f.is_file() or f.stat().st_nlink != 1):
            raise RuntimeError("Shared hardlinked path: " + str(f))

    if (run / "published.json").exists():
        raise RuntimeError("Already published: " + str(run / "published.json"))

    imported = read(run / "imported.json")
    variants = {v["name"]: v for v in read(author / "variants.json")}
    minerals = ("Copper", "Silver", "Gold")
    slots = (("00A", "A_RidgeLode"), ("01A", "B_BandedSlab"), ("02A", "C_SpireVein"), ("03A", "D_ShearBlock"))
    names = {f"SM_LS_Rock_{shape}_{m}": (m, key) for m in minerals for shape, key in slots}

    receipts = {r["path"].split(".")[-1]: r for r in imported["meshes"]}
    if set(receipts) != set(names) or {k: (v["mineral"], v["variant"]) for k, v in variants.items()} != names:
        raise RuntimeError("Mismatched precious batch or slot map")

    new_files = ["M_HillsPreciousOreMV.uasset"]
    for m in minerals:
        for _, key in slots:
            for tag in ("BC", "N", "ORM"):
                new_files.append(f"Textures/T_Hills{m}VeinMV_{key}_{tag}.uasset")
            new_files.append(f"MI_OreHost_{m}_{key}.uasset")
    replace_files = [f"{n}.uasset" for n in sorted(names)]
    all_files = new_files + replace_files
    packages = {f: "/Game/" + (rel / f).with_suffix("").as_posix() for f in all_files}

    loaded = []
    if ue:
        api = ue.EditorLoadingAndSavingUtils
        dirty = {pkg.get_path_name() for pkg in api.get_dirty_content_packages()}
        if dirty.intersection(packages.values()):
            raise RuntimeError("DIRTY_TARGET_PRECIOUS: save or revert dirty ore packages first.")
        loaded = [v for v in packages.values() if ue.find_package(v)]
        if any(v.split("/")[-1] not in names for v in loaded):
            raise RuntimeError("New precious ore material/texture package unexpectedly loaded.")
        if loaded:
            api.fully_load_packages([ue.find_package(v) for v in loaded])

    def refresh():
        if not ue:
            return
        registry = ue.AssetRegistryHelpers.get_asset_registry()
        registry.scan_modified_asset_files([str(root / "Content" / rel / f) for f in all_files])
        todo = [ue.find_package(v) for v in loaded if ue.find_package(v)]
        if todo:
            ok, reason = api.reload_packages(todo, ue.ReloadPackagesInteractionMode.ASSUME_NEGATIVE)
            if not ok:
                raise RuntimeError("Cannot reload precious ore packages: " + str(reason))

    manifest_path = source / "manifest.json"
    index_path = info / "import_receipt.json"
    anchors = {f: sha(f) for f in (manifest_path, index_path)}
    meta = read(manifest_path)
    data = read(index_path)

    meta["variants"] = [variants.get(x["name"], x) for x in meta["variants"]]
    data["meshes"] = [receipts.get(x["path"].split(".")[-1], x) for x in data["meshes"]]
    data["precious_batch"] = batch
    for m in minerals:
        data[f"{m.lower()}_batch"] = batch
        data[f"{m.lower()}_sources"] = {f"0{i}A": batch for i in range(4)}
    data["master_materials"] = list(dict.fromkeys(data.get("master_materials", []) + [imported["master"]]))
    data["textures"] = list(dict.fromkeys(data.get("textures", []) + list(imported["textures"])))
    data["host_mis"] = list(dict.fromkeys(data.get("host_mis", []) + list(imported["instances"].values())))

    work = run / "Switch"
    work.mkdir(exist_ok=True, parents=True)
    write(work / manifest_path.name, meta)
    write(work / index_path.name, data)

    entries = []

    def add(active: Path, replacement: Path, kind: str):
        guard(active)
        guard(replacement)
        if not replacement.is_file():
            raise FileNotFoundError(str(replacement))
        prior_hash = sha(active) if active.exists() else None
        if kind == "create":
            if active.exists():
                raise FileExistsError("Expected new package already exists: " + str(active))
        elif not prior_hash:
            raise FileNotFoundError("Missing target to replace: " + str(active))

        trash_dst = archive / active.relative_to(store)
        guard(trash_dst)
        if prior_hash and trash_dst.exists() and sha(trash_dst) != prior_hash:
            raise RuntimeError("Conflicting prior backup: " + str(trash_dst))

        entries.append(dict(
            path=str(active),
            prior_sha256=prior_hash,
            prior_bytes=active.stat().st_size if prior_hash else 0,
            archive=str(trash_dst) if prior_hash else None,
            action=kind,
            replacement=str(replacement),
            replacement_sha256=sha(replacement),
            replacement_bytes=replacement.stat().st_size,
        ))

    for f in all_files:
        for suffix in (".ubulk", ".uexp", ".uptnl"):
            if (dest / f).with_suffix(suffix).exists() or (stage / f).with_suffix(suffix).exists():
                raise RuntimeError("Unexpected sidecar file for " + f)
        add(dest / f, stage / f, "replace" if f in replace_files else "create")

    for path in anchors:
        add(path, work / path.name, "metadata")

    record = dict(
        batch=batch,
        minerals=list(minerals),
        slots={k: f"{m}/{v}" for k, (m, v) in names.items()},
        protected="All Stone and IronVeinHarvest_20261220 meshes/materials and legacy Copper/Silver/Gold materials preserved intact",
        files=entries,
        reloaded=loaded,
        mode="bridge" if ue else "closed",
        reason="Upgrade SM_LS_Rock_0{0..3}A_{Copper,Silver,Gold} to Direct3D-V3 1.1 R3 1536 multi-view models (1.25x stone-matched scale, -45cm flared root, segmented UCX, 4 LODs, 2K BC/N/ORM PBR)",
        restore="Preserve newer edits first; restore prior Copper/Silver/Gold meshes and metadata from archive by prior_sha256; quarantine M_HillsPreciousOreMV / MI_OreHost_{Copper,Silver,Gold}_* / T_Hills{Copper,Silver,Gold}VeinMV_* only after removing references.",
    )
    write(run / "planned.json", record)

    nonce = uuid.uuid4().hex
    pending = work / nonce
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
            raise RuntimeError("Staged copy verification failed: " + str(active))

    done = []
    try:
        for i, e in enumerate(entries):
            path = Path(e["path"])
            guard(path)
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
        refresh()
        record["time"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        record["retired_bytes"] = sum(e["prior_bytes"] for e in entries if e["action"] == "replace")
        write(run / "published.json", record)
    except BaseException:
        for i, e in reversed(list(enumerate(done))):
            path = Path(e["path"])
            if path.exists():
                if sha(path) != e["replacement_sha256"]:
                    raise RuntimeError("Concurrent edit during rollback: " + str(path))
                path.rename(pending / ("reverted_" + str(i)))
            if e["archive"]:
                shutil.copy2(e["archive"], path)
        if done:
            refresh()
        raise

    print(
        f"PRECIOUS_PUBLISHED {len(all_files)} packages "
        f"({len(replace_files)} replaced, {len(new_files)} created), "
        f"reloaded={len(loaded)}, retired_bytes={record['retired_bytes']}"
    )


publish_precious()
