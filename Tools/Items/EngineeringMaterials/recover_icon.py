"""Check the approved V2 pack icon or install one missing copy on Windows."""
from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
from uuid import uuid4

from PIL import Image

ICON = "engineering_materials.png"
DIGEST = "209c2f96ce63c3645af3736689db9329a031a00fb7366ab8ed529db46e3a07dc"
SOURCE = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EngineeringMaterials/20261212-V2/Icons") / ICON
DESTINATION = Path(__file__).resolve().parents[3] / "Content/ColdSteelData/Icons" / ICON


def approved(path):
    data = path.read_bytes()
    if sha256(data).hexdigest() != DIGEST:
        raise ValueError(f"Different V2 icon, preserving existing file: {path}")
    with Image.open(BytesIO(data)) as image:
        if image.format != "PNG" or image.size != (512, 512) or image.mode != "RGBA":
            raise ValueError(f"Expected 512 x 512 RGBA PNG: {path}")
        if image.getchannel("A").getextrema() != (0, 255):
            raise ValueError(f"Expected transparent background: {path}")
    return data


def recover(source, destination, restore_missing):
    data = approved(source)
    if os.path.lexists(destination):
        approved(destination)
        print(f"Already matches: {destination}")
        return
    if not restore_missing:
        raise FileNotFoundError(destination)
    if os.name != "nt" or destination.suffix.lower() != ".png":
        raise ValueError("Recovery requires a PNG target and Windows no-overwrite rename")
    target = destination.resolve()
    if os.path.lexists(target):
        raise FileExistsError(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    # A staging name must neither be a runtime image nor overwrite a racing writer.
    stage = target.with_name(f".{target.name}.{uuid4().hex}.pending")
    with stage.open("xb") as output:
        output.write(data)
    approved(stage)
    stage.rename(target)
    approved(target)
    print(f"Restored: {target}")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--destination", type=Path, default=DESTINATION)
    parser.add_argument("--restore-missing", action="store_true")
    options = parser.parse_args()
    recover(options.source, options.destination, options.restore_missing)
