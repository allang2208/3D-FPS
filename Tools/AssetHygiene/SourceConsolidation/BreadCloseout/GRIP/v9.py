"""Derive just the V9 skin data used by Hand; never install assets or publish tables."""
import json
from pathlib import Path
import runpy
import sys

import numpy as np
ROOT = Path(__file__).resolve().parent
BASE = ROOT/'SourceAssets/BareSkinV9M4_20261017'
OUT = BASE/'Work'


def load(p):
    return json.loads(p.read_bytes())


def build_hand():
    sys.path.insert(0, str(BASE))
    runpy.run_path(str(BASE/'geometry.py'))
    runpy.run_path(str(BASE/'weights.py'))
    from m4data import M4
    # See BareSkinV9M4_20261017/payload.py. Only the welded positions, vertex
    # identifiers and sparse changes are used by the grip solver.
    m = M4()
    pos = np.load(OUT/'geometry.npz', allow_pickle=False)['welded'][m.weld]
    changes = {int(k):v for k,v in load(OUT/'weights.json')['changed'].items()}
    weights = {str(m.vertex_ids[v]): changes[w] for v,w in enumerate(m.weld) if w in changes}
    with (OUT/'install_payload.json').open('x', encoding='utf8') as f:
        json.dump(dict(vertex_ids=[int(v) for v in m.vertex_ids],
                       positions=pos.round(6).tolist(), weights=weights), f)


def refit():
    solver = runpy.run_path(str(ROOT/'Tools/CampfireUpgrade/fit_eating_grips.py'))
    hand = solver['Hand']()
    meshes = load(ROOT/'SourceAssets/FoodThirdPerson20261017/food_geometries.json')
    curves = load(ROOT/'seeds.json')
    differences = {}
    for name, profile in curves.items():
        surface = solver['food_surface'](name, meshes, profile)
        before, after = solver['fit'](hand, surface, profile, True)
        if before != after:
            profile['authoring'] = 'V9 palm/finger fit to '+name+' mesh; authored grip-to-bite trajectory retained.'
        differences[name] = dict(before=before, after=after)
    for name, data in [('v9.json', curves), ('contact.json', differences)]:
        with (ROOT/name).open('x', encoding='utf8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)


if __name__ == '__main__':
    if 'hand' in sys.argv:
        build_hand()
    else:
        refit()
