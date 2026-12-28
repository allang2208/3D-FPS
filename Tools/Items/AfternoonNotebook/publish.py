"""Publish finished spreads atomically. No discovery of personal files or chat data."""
from pathlib import Path
import argparse
import json
import os
import re
import uuid

ROOT = Path(__file__).resolve().parents[3]
COLD = ROOT / "Content/ColdSteelData"
OUT = COLD / "AfternoonNotebook"
R1 = ROOT / "SourceAssets/AfternoonNotebook/20261226-R1"


def publish(path, content, *, update=False, previous=None):
    if path.exists():
        before = path.read_bytes()
        if content == before:
            return
        if not update:
            raise FileExistsError(f"Refusing to replace a different page: {path.name}")
        if previous is not None and before != previous:
            raise RuntimeError(f"Concurrent catalog edit: {path.name}. Retry publication.")
    tmp = path.with_name(path.name + "." + uuid.uuid4().hex + ".part")
    tmp.write_bytes(content)
    try:
        if update:
            if previous is not None and path.read_bytes() != previous:
                raise RuntimeError("Concurrent catalog edit. Retry publication.")
            os.replace(tmp, path)
        else:
            # No-clobber rename on Windows, even if another author just published.
            tmp.rename(path)
        print("PUBLISHED", path)
    finally:
        tmp.unlink(missing_ok=True)


def add_item():
    path = COLD / "items.json"
    previous = path.read_bytes()
    anchor = b'  "cooking_manual": {'
    if b'  "afternoon_notebook": {' in previous:
        return
    if previous.count(anchor) != 1:
        raise RuntimeError("Missing unique book insertion point")
    newline = b"\r\n" if b"\r\n" in previous else b"\n"
    obj = json.loads((R1 / "item.json").read_text(encoding="utf-8-sig"))
    block = json.dumps({obj["id"]: obj}, ensure_ascii=False, indent=2).splitlines()[1:-1]
    insert = newline.join(line.encode("utf-8") for line in block) + b"," + newline
    publish(path, previous.replace(anchor, insert + anchor, 1), update=True, previous=previous)


def page(source, picture=None, update=False):
    if not re.fullmatch(r"[0-9]{8}-[0-9]{2}-[a-z0-9-]+[.]json", source.name):
        raise ValueError("Expected YYYYMMDD-NN-slug.json")
    data = source.read_bytes()
    entry = json.loads(data.decode("utf-8-sig"))
    if len(entry["date"]) != 10 or not 1 <= len(entry["title"]) <= 10:
        raise ValueError("Use YYYY.MM.DD and a short heading")
    for field, lo, hi in (("lines", 1, 14), ("margin", 0, 6)):
        lines = entry[field]
        if (not isinstance(lines, list) or not lo <= len(lines) <= hi or
                any(len(line.encode("utf-16-le")) > 30 or "\n" in line or "\r" in line for line in lines)):
            raise ValueError(f"Typeset {field} as {lo}..{hi} lines of at most 15 characters")
    if picture:
        publish(OUT / (source.stem + ".png"), picture.read_bytes(), update=update)
    publish(OUT / source.name, data, update=update)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--first-edition", action="store_true")
    group.add_argument("--page", type=Path)
    parser.add_argument("--art", type=Path)
    parser.add_argument("--revise", action="store_true")
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    if args.first_edition:
        publish(OUT / "front.png", (R1 / "Artwork/Cover.png").read_bytes())
        plates = {"20261226-01-choice": "Coffee", "20261226-02-blue": "Afternoon",
                  "20261226-03-dragon": "WhiteDragon"}
        for path in sorted((R1 / "Pages").glob("*.json")):
            art = plates.get(path.stem)
            page(path, R1 / "Artwork" / (art + ".png") if art else None)
        add_item()
    else:
        page(args.page, args.art, args.revise)
