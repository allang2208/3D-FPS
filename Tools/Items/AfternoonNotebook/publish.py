"""Prepare all selected spreads before publishing. Keep other books and later pages intact."""
from pathlib import Path
import argparse
import ctypes
from datetime import datetime
from hashlib import sha256
import json
import os
import re
import struct
import uuid

ROOT = Path(__file__).resolve().parents[3]
COLD = (ROOT / "Content/ColdSteelData").resolve()
OUT = COLD / "AfternoonNotebook"
R1 = ROOT / "SourceAssets/AfternoonNotebook/20261226-R1"
# Content is normally a drive junction. Keep staging and rollback files off the
# packaged content tree on the same physical volume as their destinations.
WORK = COLD.parents[1] / "Work/AfternoonNotebook"
PLATES = {
    "20261226-01-choice": "Coffee",
    "20261226-02-blue": "Afternoon",
    "20261226-03-dragon": "WhiteDragon",
    "20261226-04-binding": None,
}


def picture(path):
    data = path.read_bytes()
    if (not data.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
            or not data.endswith(b"\x00\x00\x00\x00IEND\xaeB\x60\x82")
            or len(data) > 16 * 1024 * 1024
            or not all(0 < n <= 2048 for n in struct.unpack_from(">II", data, 16))):
        raise ValueError(f"Invalid or oversized illustration: {path}")
    return data


def page(source, art=None):
    if not re.fullmatch(r"[0-9]{8}-[0-9]{2}-[a-z0-9-]+[.]json", source.name):
        raise ValueError("Expected YYYYMMDD-NN-slug.json")
    data = source.read_bytes()
    entry = json.loads(data.decode("utf-8-sig"))
    title = entry["title"]
    if (datetime.strptime(entry["date"], "%Y.%m.%d").strftime("%Y%m%d") != source.name[:8]
            or len(entry["date"]) != 10 or not isinstance(title, str) or not title.strip()
            or len(title.encode("utf-16-le")) > 20 or "\n" in title or "\r" in title):
        raise ValueError("Use matching YYYY.MM.DD and a short heading")
    for field, lo, hi in (("lines", 1, 14), ("margin", 0, 6)):
        lines = entry[field]
        if (not isinstance(lines, list) or not lo <= len(lines) <= hi or
                any(not isinstance(line, str) or len(line.encode("utf-16-le")) > 30 or
                    "\n" in line or "\r" in line for line in lines)):
            raise ValueError(f"Typeset {field} as {lo}..{hi} lines of at most 15 characters")
    result = {}
    if art is not None:
        result[OUT / (source.stem + ".png")] = picture(art)
    result[OUT / source.name] = data
    return result


def add_item(previous):
    catalog = json.loads(previous.decode("utf-8-sig"))
    if "afternoon_notebook" in catalog:
        return previous
    obj = json.loads((R1 / "item.json").read_text(encoding="utf-8-sig"))
    anchor = b'  "cooking_manual": {'
    if obj["id"] != "afternoon_notebook" or previous.count(anchor) != 1:
        raise RuntimeError("Wrong book or missing unique book insertion point")
    newline = b"\r\n" if b"\r\n" in previous else b"\n"
    block = json.dumps({obj["id"]: obj}, ensure_ascii=False, indent=2).splitlines()[1:-1]
    insert = newline.join(line.encode("utf-8") for line in block) + b"," + newline
    current = previous.replace(anchor, insert + anchor, 1)
    if json.loads(current.decode("utf-8-sig")) != {**catalog, obj["id"]: obj}:
        raise RuntimeError("Catalog changed outside the new entry")
    return current


def existing(path):
    if path.resolve() != path:
        raise RuntimeError(f"Refusing redirected output: {path}")
    if not os.path.lexists(path):
        return None
    if not path.is_file() or path.stat().st_nlink != 1:
        raise RuntimeError(f"Refusing a non-exclusive destination: {path}")
    return path.read_bytes()


def replace_with_backup(path, candidate, backup):
    # Windows ReplaceFile preserves the exact displaced file. All three paths
    # belong to the same volume. Check displaced bytes again after the swap.
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    if not kernel.ReplaceFileW(str(path), str(candidate), str(backup), 0, None, None):
        raise ctypes.WinError(ctypes.get_last_error())


def commit(plan, originals):
    staged = {p: data for p, data in plan.items() if originals[p] != data}
    if not staged:
        print("All selected notebook files already match")
        return
    job = WORK / uuid.uuid4().hex
    job.mkdir(parents=True)
    prepared = {}
    for target, content in staged.items():
        target.parent.mkdir(parents=True, exist_ok=True)
        temp = job / (target.name + ".new")
        with temp.open("xb") as f:
            f.write(content)
        if temp.read_bytes() != content:
            raise OSError(f"Staging mismatch: {target}")
        prepared[target] = (temp, temp.stat())
    if any(existing(p) != b for p, b in originals.items()):
        raise RuntimeError(f"Publication cancelled after concurrent edit. Review {job}")
    written = []
    try:
        for path, (tmp, _) in prepared.items():
            before = originals[path]
            if existing(path) != before:
                raise RuntimeError(f"Concurrent change: {path}")
            if before is None:
                tmp.rename(path)  # On Windows a competing creation cannot be replaced.
                written.append((path, None))
            else:
                backup = job / (path.name + ".before")
                replace_with_backup(path, tmp, backup)
                written.append((path, backup))
                if backup.read_bytes() != before:
                    raise RuntimeError(f"Concurrent edit displaced: {path}")
        if any(existing(p) != b for p, b in plan.items()):
            raise OSError("Notebook readback did not match")
    except BaseException:
        for path, backup in reversed(written):
            try:
                if (not path.is_file() or not os.path.samestat(path.stat(), prepared[path][1])
                        or existing(path) != staged[path]):
                    print("Concurrent edit retained:", path)
                    continue
                if backup is None:
                    path.rename(prepared[path][0])
                else:
                    replace_with_backup(path, backup, job / (path.name + ".pending"))
            except OSError as error:
                print("Recovery requires review:", path, error)
        print("Review retained batch:", job)
        raise
    for path in written:
        print("PUBLISHED", path[0])


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--first-edition", action="store_true")
    group.add_argument("--page", type=Path)
    parser.add_argument("--art", type=Path)
    parser.add_argument("--revise", action="store_true")
    parser.add_argument("--restore-icon", action="store_true")
    args = parser.parse_args()
    if args.first_edition and (args.revise or args.art):
        parser.error("Use --revise and --art only with --page")
    if args.restore_icon and not args.first_edition:
        parser.error("Use --restore-icon with --first-edition")
    if os.name != "nt":
        raise RuntimeError("Requires Windows no-replace rename and ReplaceFileW")
    import msvcrt
    WORK.mkdir(parents=True, exist_ok=True)
    with (WORK / "publication.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        catalog = COLD / "items.json"
        if args.first_edition:
            previous = existing(catalog)
            if previous is None:
                raise FileNotFoundError(catalog)
            plan = {OUT / "front.png": picture(R1 / "Artwork/Cover.png")}
            for name, plate in PLATES.items():
                art = R1 / "Artwork" / (plate + ".png") if plate else None
                plan.update(page(R1 / "Pages" / (name + ".json"), art))
            if args.restore_icon:
                icon = picture(R1 / "Icons/afternoon_notebook.png")
                if sha256(icon).hexdigest() != "a426f659ec77b933301afa247862349e5512708949421edf51497017b4a5c2c7":
                    raise ValueError("Icon differs from approved R1")
                plan[COLD / "Icons/afternoon_notebook.png"] = icon
            plan[catalog] = add_item(previous)
        else:
            plan = page(args.page, args.art)
        originals = {target: existing(target) for target in plan}
        if args.first_edition and originals[catalog] != previous:
            raise RuntimeError("Catalog changed during preparation")
        for path, before in originals.items():
            if before is not None and before != plan[path] and path != catalog and not args.revise:
                raise FileExistsError(f"Refusing to replace a different page: {path.name}")
        commit(plan, originals)


if __name__ == "__main__":
    main()
