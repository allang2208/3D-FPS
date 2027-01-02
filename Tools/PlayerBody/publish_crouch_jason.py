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
source = root / 'SourceAssets/ThirdPersonCrouch20261005/assets-saved.json'
updates = json.loads(source.read_bytes())['runtime_clips']
if sorted(updates) != ['Crouch.Idle', 'Crouch.Walk.Bwd', 'Crouch.Walk.Bwd_Left', 'Crouch.Walk.Bwd_Right', 'Crouch.Walk.Fwd', 'Crouch.Walk.Fwd_Left', 'Crouch.Walk.Fwd_Right', 'Crouch.Walk.Left', 'Crouch.Walk.Right']:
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
