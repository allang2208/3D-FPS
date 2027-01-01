"""Read the mine and loose-stone catalogue through the same interval resolver used in play."""
from collections import Counter
from pathlib import Path
import json
import sys
import unreal as ue

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root/'Tools/Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__, writes=False)

world = ue.EditorLoadingAndSavingUtils.load_map('/Game/GameMaps/L_ForestPathVillage')
if not world:
    raise RuntimeError('Missing forest world')
table = json.loads(ue.ProductionHarvestSubsystem.export_surface_harvest_table(world))
if 'error' in table:
    raise RuntimeError(table['error'])
mined = [r for r in table['points'] if r.get('pile')]
loose = [r for r in table['points'] if not r.get('pile')]
sulfur = table['sulfur_sites']
tally = Counter(r['pile'] for r in mined)
report = dict(fixed=dict(tally), fixed_rocks=len(mined), sulfur=dict(Counter(r['mesh'] for r in sulfur)),
              loose_stones=len(loose), loose_days=sorted({r['respawn_days'] for r in loose}),
              mine_days=sorted({r['respawn_days'] for r in mined+sulfur}),
              sites=[{k:v for k,v in row.items() if k in ('id','ore','pile','restored_only','respawn_days','mesh')} for row in mined+sulfur])
out = root/'Work/MineHarvest3Days_20261230'
out.mkdir(exist_ok=True, parents=True)
(out/'HarvestReadback.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
if not all(tally[f'{code}{idx:02d}'] for code in ('Q','M') for idx in range(1,5)):
    raise RuntimeError(f'Missing fixed pile in {tally}')
if report['mine_days'] != [3] or report['loose_days'] != [7]:
    raise RuntimeError('Unexpected respawn interval')
if len(sulfur)!=15 or len({r['id'] for r in mined+sulfur})!=len(mined)+len(sulfur):
    raise RuntimeError('Wrong sulfur count or non-unique IDs')
ue.log(f'MINE_CYCLE fixed={dict(tally)} sulfur={len(sulfur)} loose={len(loose)} days={report["mine_days"]}')
