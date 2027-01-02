"""Merge only missing Jason routes. Never replace a newer published mapping."""
import json
from pathlib import Path
import sys
root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'Tools/PlayerBody'))
from config_transaction import commit
path = root / 'Content/ColdSteelData/player_body.json'
before = path.read_bytes()
config = json.loads(before)
source = root / 'SourceAssets/ThirdPersonSlide20261005/assets-saved.json'
updates = json.loads(source.read_bytes())['runtime_clips']
if sorted(updates) != ['Slide.Enter.L', 'Slide.Enter.R', 'Slide.Enter.Sprint.L', 'Slide.Enter.Sprint.R', 'Slide.Exit.Crouch', 'Slide.Exit.CrouchMove', 'Slide.Exit.Run', 'Slide.Exit.Sprint', 'Slide.Exit.Stand', 'Slide.Exit.Walk', 'Slide.Loop']:
    raise RuntimeError('The historical scope changed. Keep other motion roles intact.')
for role, ref in updates.items():
    if role in config['clips'] and config['clips'][role] != ref:
        raise RuntimeError('Preserve newer motion: ' + role)
    if not ref.startswith('/Game/') or '..' in ref:
        raise ValueError(ref)
    asset = root / 'Content' / (ref.split('.')[0][6:] + '.uasset')
    if not asset.is_file():
        raise FileNotFoundError(asset)
    config['clips'][role] = ref
result = commit(path, before, config, owned_paths=[('clips', name) for name in updates], producer=__file__)
print('Motion routes:', len(updates), result['status'])
