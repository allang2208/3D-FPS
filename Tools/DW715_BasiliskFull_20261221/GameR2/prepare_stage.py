"""Populate isolated read-only UE 5.8 stage dependency closure for DW715_BasiliskFull_20261221 GameR2."""
from pathlib import Path
import os
import re
import shutil

here = Path(__file__).resolve().parent
project = here.parents[2]
production = Path(os.getenv('FPS_ART_PRODUCTION', 'F:/FPSGAMEData/ArtProduction'))
batch = production / here.parent.name / here.name
stage = batch / 'Stage' / 'Content'
content = project / 'Content'

queue = [
    content / (n + '.uasset')
    for n in [
        'Weapons/M4InfimaRigV4/BC_M4Viewmodel',
        'Weapons/DanWesson715/Chrome20260914/SK_DW715_Manny',
        'Weapons/DanWesson715/Integrated20260913/SK_DW715_Manny_Skeleton',
    ]
]
seen = set()
while queue:
    p = queue.pop()
    if p in seen or not p.is_file():
        continue
    seen.add(p)
    to = stage / p.relative_to(content)
    to.parent.mkdir(exist_ok=True, parents=True)
    for suffix in ('.uasset', '.uexp', '.ubulk'):
        if p.with_suffix(suffix).exists() and not to.with_suffix(suffix).exists():
            shutil.copy2(p.with_suffix(suffix), to.with_suffix(suffix))
    for n in set(re.findall(rb'/Game/[-a-zA-Z_0-9/]+', p.read_bytes())):
        name = n.decode()[6:]
        if name.startswith(('Weapons/DanWesson715/', 'Weapons/M4InfimaRigV4/')) and '/Animations/' not in name and '/Audio/' not in name and '/Attachments/' not in name:
            queue.append(content / (name + '.uasset'))

print(f'STAGE_PREPARED deps={len(seen)} stage={stage}', flush=True)
