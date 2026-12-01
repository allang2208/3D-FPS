"""Freeze the in-game ChainSlash weapon track (A_ChainSlash_* as installed 2026-11-07 11:11) as the R2 base.

Source sample: RootClearance/Before/<grip>-rig.npz, taken from the exact uasset bytes still installed in
Content (MD5 DB4EE907... Standard, 7C3DE5A3... LongGrip). Output: weapon_base.json, camera-space cm.
"""
import json
import numpy as np
from r2_rig import CS, HERE, Grip

out = {}
for grip in ('Standard', 'LongGrip'):
    g = Grip(grip)
    rig = np.load(CS/f'RootClearance/Before/{grip}-rig.npz')
    names = [str(x) for x in rig['names']]; i = names.index('WPN_root')
    m = rig['mats'][:, i]
    r0, p0 = g.weapon0
    rows = []
    for f in range(len(m)):
        rel = m[f]@np.linalg.inv(m[0])
        r = rel[:3, :3]@r0
        u, _, vt = np.linalg.svd(r); r = u@vt
        p = rel[:3, :3]@p0+rel[:3, 3]*100
        rows.append(dict(r=r.tolist(), p=p.tolist()))
    out[grip] = rows
d = max(np.abs(np.array(a['p'])-b['p']).max() for a, b in zip(out['Standard'], out['LongGrip']))
print('frames', len(out['Standard']), 'Standard/LongGrip weapon max diff cm', d)
(HERE/'weapon_base.json').write_text(json.dumps(out, separators=(',', ':')))
