"""Transactionally publish the 12 owned V21_FromBaseline 3P warhammer combo clip keys into player_body.json."""
import json
import runpy
from pathlib import Path

ROOT = Path('D:/FPS3D/FPSGAME')
STAGE = Path('F:/FPSGAMEData/ArtProduction/WarhammerThirdPersonCombo20261128/V21_FromBaseline')
V19_RECEIPT = Path('F:/FPSGAMEData/ArtProduction/WarhammerThirdPersonCombo20261128/V19/publish-receipt.json')

saved = json.loads((STAGE / 'assets-saved.json').read_text(encoding='utf-8'))
if not saved.get('complete'):
    raise RuntimeError('Assets save receipt is incomplete; refusing to publish player_body.json')

cfg_path = ROOT / 'Content/ColdSteelData/player_body.json'
before = cfg_path.read_bytes()
candidate = json.loads(before.decode('utf-8-sig'))
owned = []
previous = {'jason': {}, 'kaitlin': {}}

EXPECTED_ROLES = (
    'Warhammer.FullBody.Slash1',
    'Warhammer.FullBody.Slash2',
    'Warhammer.FullBody.Slash3',
    'Warhammer.FullBody.Slash1Recover',
    'Warhammer.FullBody.Slash2Recover',
    'Warhammer.FullBody.Slash3Recover',
)

for body in ('jason', 'kaitlin'):
    clips = saved['bodies'][body]['clips']
    dest = candidate if body == 'jason' else candidate['body_variants'][body]
    prefix = () if body == 'jason' else ('body_variants', body)
    for role in EXPECTED_ROLES:
        if role not in clips:
            raise RuntimeError(f'Missing saved asset for {body} {role}')
        previous[body][role] = dest['clips'].get(role)
        dest['clips'][role] = clips[role]
        owned.append(prefix + ('clips', role))

baseline_pre_v19 = None
if V19_RECEIPT.exists():
    baseline_pre_v19 = json.loads(V19_RECEIPT.read_text(encoding='utf-8')).get('previous_clips')

commit = runpy.run_path(str(ROOT / 'Tools/PlayerBody/config_transaction.py'))['commit']
tx = commit(cfg_path, before, candidate, owned_paths=owned, producer=__file__)
out_receipt = dict(
    version='V21_FromBaseline',
    local_configuration=True,
    owned_leaf_count=len(owned),
    previous_clips=previous,
    baseline_pre_v19_clips=baseline_pre_v19,
    published_clips={b: saved['bodies'][b]['clips'] for b in ('jason', 'kaitlin')},
    transaction=tx,
    runtime_tested=False,
    git_commit=None,
    git_push=None,
)
(STAGE / 'publish-receipt.json').write_text(json.dumps(out_receipt, indent=2, default=str), encoding='utf-8')
print('WARHAMMER_V21_PUBLISHED', len(owned), tx.get('status'), flush=True)
