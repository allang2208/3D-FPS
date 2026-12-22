"""Atomically publish ONLY newly imported /Game/Weapons/DanWesson715/BasiliskFullR1 packages from Stage to Content."""
from pathlib import Path
import hashlib
import json
import os
import shutil

here = Path(__file__).resolve().parent
proj = here.parents[2]
work = proj / 'Work' / here.parent.name / here.name
production = Path(os.getenv('FPS_ART_PRODUCTION', 'F:/FPSGAMEData/ArtProduction'))
batch = production / here.parent.name / here.name
stage_content = batch / 'Stage' / 'Content'
dst_content = proj / 'Content'
pkg_prefix = '/Game/Weapons/DanWesson715/BasiliskFullR1/'

receipt = json.loads((work / 'ue_import.json').read_text(encoding='utf8'))
if not receipt.get('complete'):
    raise RuntimeError('Stage import is not marked complete!')

published = []
for pkg in sorted(receipt['saved'].keys()):
    if not pkg.startswith(pkg_prefix):
        raise RuntimeError(f'Refusing to publish unexpected package outside BasiliskFullR1: {pkg}')
    rel = Path(pkg[len('/Game/'):])
    for suffix in ('.uasset', '.uexp', '.ubulk'):
        src = (stage_content / rel).with_suffix(suffix)
        if not src.is_file():
            continue
        dst = (dst_content / rel).with_suffix(suffix)
        dst.parent.mkdir(exist_ok=True, parents=True)
        shutil.copy2(src, dst)
        published.append(dict(
            package=pkg,
            file=str(rel.with_suffix(suffix)).replace('\\', '/'),
            bytes=dst.stat().st_size,
            sha256=hashlib.sha256(dst.read_bytes()).hexdigest(),
        ))

out = dict(
    package_root=pkg_prefix,
    clips=receipt['clips'],
    sounds=receipt['sounds'],
    published_files=len(published),
    files=published,
)
batch.mkdir(exist_ok=True, parents=True)
(batch / 'published.json').write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding='utf8')
shutil.copy2(work / 'ue_import.json', batch / 'ue_import.json')
print(f'PUBLISHED_OK clips={len(receipt["clips"])} sounds={len(receipt["sounds"])} files={len(published)}', flush=True)
