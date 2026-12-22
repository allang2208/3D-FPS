"""Atomically publish GameR3 packages (21 A_DW715_single_cod_* + 10 S_DW715_SingleCOD_*) from Stage to Content with Before/ backup."""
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
before_content = batch / 'Before' / 'Content'
dst_content = proj / 'Content'

allowed_prefixes = (
    '/Game/Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_single_cod_',
    '/Game/Weapons/DanWesson715/BasiliskFullR1/Audio/S_DW715_SingleCOD_',
)

receipt = json.loads((work / 'ue_import.json').read_text(encoding='utf8'))
if not receipt.get('complete'):
    raise RuntimeError('Stage import is not marked complete!')

backed_up = []
published = []
for pkg in sorted(receipt['saved'].keys()):
    if not pkg.startswith(allowed_prefixes):
        raise RuntimeError(f'Refusing to publish unexpected package outside GameR3 allowlist: {pkg}')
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
    clips=receipt['clips'],
    sounds=receipt['sounds'],
    backed_up_files=len(backed_up),
    published_files=len(published),
    backed_up=backed_up,
    files=published,
)
batch.mkdir(exist_ok=True, parents=True)
(batch / 'published.json').write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding='utf8')
shutil.copy2(work / 'ue_import.json', batch / 'ue_import.json')
print(f'PUBLISHED_R3_OK clips={len(receipt["clips"])} sounds={len(receipt["sounds"])} files={len(published)} backed_up={len(backed_up)}', flush=True)
