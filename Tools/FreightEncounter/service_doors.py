"""Keep the station's service doors; retire its decorative vent and floor hatch."""
import copy
import json
import math
from pathlib import Path

STATION = 'AbandonedTransitStation'
REMOVED = {STATION+'.vent.02', STATION+'.hatch.03'}
SERVICE_WALK = dict(min=[-1582, 1080, -5], max=[-900, 1640, 280])
# Exact closed-fixture reservations authored alongside the two retired outlets.
REMOVED_RESERVATIONS = [([2285, 1275, -4.8], [2585, 1575, 320.2]),
                        ([665, 1325, -4.8], [1045, 1525, 320.2])]

def patch_module(module):
    if module.get('id') != STATION:
        return module
    out = copy.deepcopy(module)
    out['parts'] = [p for p in out.get('parts', []) if p.get('fixture_id') not in REMOVED]
    out['runtime_actors'] = [a for a in out.get('runtime_actors', []) if a.get('id') not in REMOVED]
    if 'scene_keep_clear' in out:
        def retired(box):
            return box.get('owner') == 'room_closed_fixtures_20261009' and any(
                all(abs(a-b)<.1 for k, expected in [('min', lo), ('max', hi)]
                    for a,b in zip(box.get(k, []), expected))
                for lo, hi in REMOVED_RESERVATIONS)
        out['scene_keep_clear'] = [b for b in out['scene_keep_clear'] if not retired(b)]
    walks = out.setdefault('walk_mask', [])
    if SERVICE_WALK not in walks:
        walks.append(copy.deepcopy(SERVICE_WALK))
    return out

def patch_document(data):
    if 'modules' in data:
        out = copy.deepcopy(data)
        out['modules'] = [patch_module(m) for m in out['modules']]
        return out
    return patch_module(data)

def update_sources(project, output):
    raise RuntimeError('Historical publisher BRN-ENCOUNTER-R01 retired. Offline recovery from the project root: python -B SourceAssets/ProductionMasters_20261228/Branches69/BRN-ENCOUNTER-R01/rebuild.py Work/BRN-ENCOUNTER-R01-Export')


if __name__ == "__main__":
    raise SystemExit('Historical publisher BRN-ENCOUNTER-R01 retired. Offline recovery from the project root: python -B SourceAssets/ProductionMasters_20261228/Branches69/BRN-ENCOUNTER-R01/rebuild.py Work/BRN-ENCOUNTER-R01-Export')
