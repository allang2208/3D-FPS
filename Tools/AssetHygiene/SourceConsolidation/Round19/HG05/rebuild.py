"""Rebuild the shipping DW715 R2 motion from common source takes and camera calibration."""
import argparse, hashlib, json, sys, types
from pathlib import Path
import numpy as np
import scipy.ndimage
import scipy.spatial.transform

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def run():
    args = argparse.ArgumentParser()
    args.add_argument("destination", type=Path)
    args.add_argument("--takes", type=Path, required=True, help="Common input with Actions, Timeline.json, Calibration")
    args.add_argument("--approved", type=Path, required=True, help="R2 camera metadata + comparison arrays")
    args.add_argument("--recipe", type=Path, required=True, help="Directory of R2 fit.py and rig715.py")
    a = args.parse_args()
    base = a.destination.resolve()
    base.mkdir(parents=True, exist_ok=False)
    takes = a.takes.resolve(strict=True)
    approved = a.approved.resolve(strict=True)
    recipe = a.recipe.resolve(strict=True)
    takeplan = takes/'Timeline.json'
    keys = [row['key'] for row in json.loads(takeplan.read_text())['clips']]
    if len(set(keys)) != 11 or any(not k.replace('_','').isalnum() for k in keys):
        raise ValueError(keys)
    inputs = [takeplan, takes/'Calibration/target.npz', takes/'Calibration/Contact.npz',
              approved/'Timeline.json', recipe/'fit.py', recipe/'rig715.py']
    inputs.extend(takes/'Actions'/(k+'.npz') for k in keys)
    allow = {p.resolve(strict=True) for p in inputs}
    seen = set()
    def audit(event, fields):
        if event != 'open' or isinstance(fields[0],int):
            return
        p = Path(fields[0]).resolve()
        if p.is_relative_to(base):
            return
        if fields[1] and any(c in fields[1] for c in 'wax+'):
            raise PermissionError(p)
        if p in allow:
            seen.add(p)
        elif not p.is_relative_to(Path(sys.base_prefix).resolve()):
            raise PermissionError(p)
    sys.addaudithook(audit)
    # Resolve only the published camera settings. No generated action is read until comparison.
    plan = json.loads((approved/'Timeline.json').read_text())
    paths = sys.modules['paths715'] = types.ModuleType('paths715')
    paths.previous = takes
    paths.job = base
    paths.assets = base/'TakeLibrary'
    camera = sys.modules['game_camera'] = types.ModuleType('game_camera')
    camera.cameras = lambda rig: plan['game_camera']
    rig = sys.modules['rig715'] = types.ModuleType('rig715')
    exec(compile((recipe/'rig715.py').read_bytes(),'rig715.py','exec'),vars(rig))
    code = (recipe/'fit.py').read_text(encoding='utf8')
    # Audio is an unchanged, separate input, outside the scope of the motion export.
    skip = "shutil.copytree(previous/'Audio',assets/'Audio',dirs_exist_ok=True)"
    if code.count(skip) != 1:
        raise ValueError('Review changed solver before adapting')
    exec(compile(code.replace(skip,'pass'),'fit.py','exec'),{'__name__':'__main__'})
    reads = {str(p):digest(p) for p in sorted(seen)}
    rows = []
    allow.update(approved/'Actions'/(k+'.npz') for k in keys)
    for k in keys:
        out = base/'Actions'/(k+'.npz')
        ref = approved/'Actions'/out.name
        with np.load(out) as x, np.load(ref) as y:
            same = set(x)==set(y) and all(np.array_equal(x[n],y[n]) for n in x)
            rows.append(dict(key=k,frames=len(x['channels']),shape=x['channels'].shape,
                            arrays_exact=same,sha256=digest(out),reference_sha256=digest(ref),
                            max_error=float(np.max(np.abs(x['channels']-y['channels'])))))
    proof = dict(input_reads=reads,clips=rows,total_frames=sum(r['frames'] for r in rows),
                 timeline_exact=json.loads((base/'Timeline.json').read_text())==plan)
    (base/'proof.json').write_text(json.dumps(proof,indent=2))
    if not proof['timeline_exact'] or not all(r['arrays_exact'] for r in rows):
        raise RuntimeError('See proof.json')
if __name__=='__main__':
    run()
