"""One-time preservation of the published 2026-12-09 ink and alpha corrections.
Do not call from production. No code or input can be replaced in place.
"""
import hashlib
import json
import lzma
from pathlib import Path
import re
import sys
import numpy as np
from PIL import Image

HERE=Path(__file__).resolve().parent
REF=Path("F:/FPSGAMEData/ArtProduction/CookingManual20261208/Textures")
UE=Path("Content/Building/CookingManual20261208/Textures")
if not re.fullmatch("[a-zA-Z0-9_-]+",sys.argv[1]):
    raise ValueError("Batch")
BASE=Path("Work/BookCook-01a2cd38")/sys.argv[1]/"Foundation"
if (HERE/"ink.json").exists():
    raise RuntimeError("This revision already has its published corrections. Use a new edition for edits.")
details={}
for label in ("dish_crystal_dumplings","flour"):
    stem="T_CookIllust_"+label
    before=BASE/(stem+".png")
    final=REF/before.name
    ue=UE/(stem+".uasset")
    md5=hashlib.md5(final.read_bytes()).hexdigest()
    refs=set(re.findall(rb'"FileMD5"\s*:\s*"([0-9a-fA-F]+)"',ue.read_bytes()))
    if {s.decode().lower() for s in refs}!={md5}:
        raise RuntimeError("Unmatched source "+stem)
    raw,approved=[np.asarray(Image.open(p),dtype=np.uint8) for p in (before,final)]
    if raw.shape!=approved.shape or raw.shape[2]!=4:
        raise ValueError(stem)
    # Signed 16-bit ink adjustments per channel. Pixels unchanged by the artist need no correction.
    delta=approved.astype('<i2')-raw.astype('<i2')
    if np.abs(delta).mean()>5:
        raise RuntimeError("Unexpected artwork "+stem)
    blob=lzma.compress(delta.transpose(2,0,1).tobytes(),preset=6)
    path=HERE/(label+".ink.xz")
    with path.open("xb") as fh:
        fh.write(blob)
    details[stem]=dict(file=path.name,layerSHA256=hashlib.sha256(blob).hexdigest(),
        layout="Red Green Blue Alpha, signed little-endian int16 planes",basePixelSHA256=hashlib.sha256(raw.tobytes()).hexdigest(),
        rawMeanAbsoluteDelta=[float(np.abs(x).mean()) for x in delta.transpose(2,0,1)],
        countAdjustedPixels=int(np.count_nonzero(np.any(delta,axis=2))),shape=list(raw.shape),
        approvedPNG=hashlib.sha256(final.read_bytes()).hexdigest(),ueMD5=md5,bytes=len(blob))
with (HERE/"ink.json").open("x",encoding="utf8") as fh:
    json.dump(details,fh,indent=2)
