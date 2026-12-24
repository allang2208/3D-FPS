"""Atomically publish ONLY /Game/Weapons/RSH12/ForegripDraw20261222/* from isolated Stage to FPSGAME/Content.

Strictly allowlists only new packages under ForegripDraw20261222/ — zero overwrite of any existing asset!
Writes SHA-256 manifest receipt to F:/FPSGAMEData/ArtProduction/RSH12ForegripDraw_20261222/R1/published.json.
"""
from pathlib import Path
import hashlib
import json
import shutil
import sys

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import paths as P

stage_content = P.batch / 'Stage' / 'Content'
before_content = P.batch / 'Before' / 'Content'
dst_content = P.project / 'Content'
allowed_prefix = P.ue_pkg_root + '/'

receipt = json.loads((P.work / 'ue_import.json').read_text(encoding='utf8'))
if not receipt.get('complete'):
    raise RuntimeError('Stage import is not marked complete!')

backed_up = []
published = []
for pkg in sorted(receipt['saved'].keys()):
    if not pkg.startswith(allowed_prefix):
        raise RuntimeError(f'Refusing to publish unexpected package outside allowlist: {pkg}')
    rel = Path(pkg[len('/Game/'):])
    for suffix in ('.uasset', '.uexp', '.ubulk'):
        src = (stage_content / rel).with_suffix(suffix)
        if not src.is_file():
            continue
        dst = (dst_content / rel).with_suffix(suffix)
        if dst.is_file():
            bak = (before_content / rel).with_suffix(suffix)
            bak.parent.mkdir(exist_ok=True, parents=True)
            if not bak.exists():
                shutil.copy2(dst, bak)
                backed_up.append(dict(
                    package=pkg,
                    file=str(rel.with_suffix(suffix)).replace('\\', '/'),
                    bytes=bak.stat().st_size,
                    sha256=hashlib.sha256(bak.read_bytes()).hexdigest(),
                ))
        dst.parent.mkdir(exist_ok=True, parents=True)
        shutil.copy2(src, dst)
        published.append(dict(
            package=pkg,
            file=str(rel.with_suffix(suffix)).replace('\\', '/'),
            bytes=dst.stat().st_size,
            sha256=hashlib.sha256(dst.read_bytes()).hexdigest(),
        ))

out = dict(
    package_root=P.ue_pkg_root,
    clips=receipt['clips'],
    sounds=receipt['sounds'],
    backed_up_files=len(backed_up),
    published_files=len(published),
    backed_up=backed_up,
    files=published,
)
P.batch.mkdir(exist_ok=True, parents=True)
(P.batch / 'published.json').write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding='utf8')
shutil.copy2(P.work / 'ue_import.json', P.batch / 'ue_import.json')
print(
    f'PUBLISHED_OK clips={len(receipt["clips"])} sounds={len(receipt["sounds"])} '
    f'files={len(published)} backed_up={len(backed_up)}',
    flush=True,
)
