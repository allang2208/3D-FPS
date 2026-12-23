"""Publish the approved R9 host packages under their original /Game names."""
from pathlib import Path
import argparse
import json
import shutil
from datetime import datetime, timezone

project = Path(__file__).resolve().parents[3]
key = 'PriestessGuardSet20261222'
parser = argparse.ArgumentParser()
parser.add_argument('production', type=Path, help='ArtProduction root on the production volume')
args = parser.parse_args()
root = args.production / key
relative = Path('Characters/ModularOutfit20260924') / key
host = root / 'Stage4AttacksR9/Host/Content' / relative
game = project / 'Content' / relative
folders = ['Guard/Mesh', 'Guard/Animations', 'Textures', 'Materials']
files = [item for folder in folders for item in sorted((host / folder).glob('*.uasset'))]
files.extend(host / name for name in ['DA_PG_Armor_LOD.uasset',
             'Guard/FX/SM_PG_WhirlwindWake.uasset', 'Guard/FX/M_PG_Whirlwind.uasset'])
# A version already present in the live game belongs to its current owner.
if not (host / 'Guard/Mesh/SK_PG_Guard_Halberd.uasset').is_file() or not all(p.is_file() for p in files):
    raise FileNotFoundError(host)
receipt = root / 'Stage5Lord'
receipt.mkdir(parents=True, exist_ok=True)
manifest = {'source':str(host), 'destination':str(game.resolve()), 'published':[], 'preserved':[]}
for item in files:
    name = item.relative_to(host)
    dest = game / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        manifest['preserved'].append(name.as_posix())
        continue
    with item.open('rb') as source, dest.open('xb') as target:
        shutil.copyfileobj(source, target, 1024 * 1024)
    manifest['published'].append(dict(path=name.as_posix(), size=item.stat().st_size))
stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
out = receipt / ('published.json' if not (receipt / 'published.json').exists() else f'restore-{stamp}.json')
with out.open('x', encoding='utf8') as stream:
    json.dump(manifest, stream, indent=2)
print(out, 'published', len(manifest['published']), 'preserved', manifest['preserved'])
