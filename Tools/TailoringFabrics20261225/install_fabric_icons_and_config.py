"""Restore the five approved Scheme B AgX icons without changing gameplay data.

No arguments will only verify. --restore-missing can fill holes, never replace
a different file. The 2026-12-29 22:18 installation receipt predates the accepted
folded stacks and must not be used to select the five image files.
"""
from __future__ import annotations

from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import uuid

from PIL import Image

# SHA-256 of the approved 22:46–22:49 set, matched against both production
# sources and Content. An intentional change requires a new approved edition.
APPROVED = {
    "tailor_fabric_linen": "8e812c72d9e4bff9ca78f6853ec471500397e0cbdbbdf48fd74bcb7af6fbed7b",
    "tailor_fabric_canvas": "fdbd686294c3133bd594c522b5bedaf7db9938c4a281cc00e416c6069ef93c75",
    "tailor_fabric_leather": "75735ad04f3b5231f40d1acc28e81e5634c1f0596a2b3d622479c949c55ef27b",
    "tailor_fabric_runesilk": "e10032779202a75dab6ac162fdbf56969a759766a37955eb3f53bb27940e40c9",
    "tailor_fabric_starweave": "4e965f62ba40925a329da74b5d7efb93af1afe88ae3984c2f127204dfe767462",
}
PROJECT = Path(__file__).resolve().parents[2]
SOURCE = Path(os.getenv("FPS_FABRIC_ICONS", "F:/FPSGAMEData/ArtProduction/SourceAssets/Items/LeatherAndFabric2x1Icons_20261229")) / "Icons"
DEST = PROJECT / "Content/ColdSteelData/Icons"


def approved_png(path: Path, expected: str) -> bytes:
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"Different edition, not overwriting: {path}")
    with Image.open(BytesIO(data)) as image:
        if image.format != "PNG" or image.mode != "RGBA" or image.size != (768, 384):
            raise ValueError(f"Expected 768x384 RGBA PNG: {path}")
        if image.getchannel("A").getextrema() != (0, 255):
            raise ValueError(f"Invalid transparency: {path}")
    return data


def restore(destination: Path, write: bool):
    # Validate the entire set, including occupied destinations, before any write.
    pending = {}
    for item, digest in APPROVED.items():
        target = destination / (item + ".png")
        data = approved_png(SOURCE / target.name, digest)
        if os.path.lexists(target):
            approved_png(target, digest)
        else:
            pending[target] = data
    if pending and not write:
        raise FileNotFoundError(f"Missing approved icons: {list(pending)}")
    if not pending:
        print("All five approved fabric icons already match")
        return

    if os.name != "nt":
        raise RuntimeError("This installer relies on no-overwrite Windows rename semantics")
    # Stage outside Content on the target volume. No copy into a live filename.
    dest = destination.resolve()
    root = dest.parents[2] if dest == DEST.resolve() else dest.parent
    staging = root / "Work" / ("FabricIcons-" + uuid.uuid4().hex)
    staging.mkdir(parents=True, exist_ok=False)
    destination.mkdir(parents=True, exist_ok=True)
    installed = []
    try:
        for target, data in pending.items():
            temp = staging / target.name
            temp.write_bytes(data)
            approved_png(temp, APPROVED[target.stem])
        for target in pending:
            temp = staging / target.name
            ident = temp.stat()
            temp.rename(target)
            installed.append((target, ident))
        for item, digest in APPROVED.items():
            approved_png(destination / (item + ".png"), digest)
    except BaseException:
        for target, ident in reversed(installed):
            if target.is_file() and os.path.samestat(ident, target.stat()) and target.read_bytes() == pending[target]:
                target.rename(staging / target.name)
        print(f"Restore stopped. Staging retained at {staging}")
        raise
    print(f"Restored {len(installed)} missing icons")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--restore-missing", action="store_true")
    parser.add_argument("--destination", type=Path, default=DEST, help="Icon directory for an isolated recovery")
    args = parser.parse_args()
    restore(args.destination, args.restore_missing)
