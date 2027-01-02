"""Re-author ordinary bread and refit baguette off-line. Never invoke the publishers."""
from pathlib import Path
import datetime, hashlib, json, os, re, runpy, shutil, subprocess, sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
BLENDER = Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
WORK = ROOT/'Work/BreadGrip-01a2cd38'
IDS = ('bread', 'baguette_bread')


def read(p):
    return json.loads(p.read_bytes())


def put(p, d):
    with p.open('x', encoding='utf8') as f:
        json.dump(d, f, ensure_ascii=False, indent=2)


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def author(stage, label):
    require(stage in ('trial', 'official') and re.fullmatch('[a-zA-Z0-9_-]{1,40}', label), 'stage or label')
    dest = WORK/label
    require(not dest.exists() and dest.resolve() == dest, dest)
    dest.mkdir(parents=True)
    private = dest/'isolated'
    source = read(HERE/'sources.json')
    for name, expected in source['authors'].items():
        f = ROOT/name
        require(f.resolve() == f and sha(f) == expected, f)
        target = private/name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, target)
        require(sha(target) == expected, target)

    grip = private/'SourceAssets/FoodGrip20261003'
    support = private/'SourceAssets/Consume20261006'
    solver = support/'fit_baguette.py'
    script = solver.read_text(encoding='utf-8-sig')
    old = "ROOT = Path('D:/FPS3D/FPSGAME')"
    require(script.count(old) == 1, 'Unknown solver')
    script = script.replace(old, 'ROOT = Path(__file__).resolve().parents[2]')
    require(not re.search(r'[A-Za-z]:[/\\]', script), 'Unexpected absolute input')
    solver.write_text(script, encoding='utf8')
    seed = HERE/source['seed']['file']
    require(sha(seed) == source['seed']['sha256'], seed)
    motion = runpy.run_path(str(grip/'natural_food_motion.py'))['food_motion']
    # Only the optimizer's initial conditions and author timing are supplied.
    # A sentinel in the private shared file detects replacement or truncation.
    initial = dict(read(seed), grip_in_object=[0.,0.,15.], opens_container=False,
                   **motion('baguette_bread'))
    shared = grip/'grip_profiles.json'
    put(shared, dict(baguette_bread=initial, unrelated={'protected': True}))
    shared_hash = sha(shared)
    shared_stat = shared.stat()
    tmp = private/'scratch'
    tmp.mkdir()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1')
    for k in ('TMP', 'TEMP', 'TMPDIR', 'BLENDER_USER_CONFIG', 'BLENDER_USER_SCRIPTS'):
        env[k] = str(tmp)
    def execute(entry):
        with (dest/(entry.stem+'.log')).open('xb') as log:
            subprocess.run([str(BLENDER), '-b', '--factory-startup', '--offline-mode',
                            '--disable-autoexec', '-t', '2', '--python-exit-code', '2',
                            '-P', str(entry)], check=True, cwd=private, env=env,
                           stdout=log, stderr=subprocess.STDOUT)
        require(sha(shared) == shared_hash and shared.stat().st_ino == shared_stat.st_ino and
                shared.stat().st_mtime_ns == shared_stat.st_mtime_ns, 'shared grip changed')
    execute(grip/'author_grips.py')
    bread, = (private/'Work/FoodGripCandidates').glob('Bread-*/bread.json')
    execute(solver)
    profiles = {'bread': read(bread), 'baguette_bread': read(support/'baguette-grip.json')}
    require(profiles['baguette_bread']['digits'] != initial['digits'], 'optimizer seed was reused')
    convert = runpy.run_path(str(grip/'publish_food_motion.py'))['runtime_family']
    curves = {k: convert(k, v) for k,v in profiles.items()}
    put(private/'seeds.json', curves)
    m4 = private/'SourceAssets/BareSkinV9M4_20261017/m4data.py'
    raw = m4.read_text(encoding='utf-8-sig')
    fixed_root = "Path('D:/FPS3D/FPSGAME')"
    require(raw.count(fixed_root) == 1, 'M4 path')
    m4.write_text(raw.replace(fixed_root, 'Path(__file__).resolve().parents[2]'), encoding='utf8')
    shutil.copyfile(HERE/'v9.py', private/'v9.py')
    with (dest/'hand.log').open('xb') as log:
        subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', str(private/'v9.py'), 'hand'],
                       cwd=private, stdout=log, stderr=subprocess.STDOUT, env=env, check=True)
    execute(private/'v9.py')
    curves = read(private/'v9.json')
    put(dest/'profiles.json', profiles)
    put(dest/'trajectories.json', curves)
    result = dict(sharedBefore=shared_hash, sharedAfter=sha(shared), sameFileAndMtime=True,
                  phase=stage, stagedSolver=sha(solver), solver=read(support/'grip-authoring.json'))
    put(dest/'generation.json', result)
    return dest

def sample(profile, bounds, functions):
    import numpy as np
    from scipy.spatial.transform import Rotation as Q
    keys, t = profile['keys'], profile['times']
    require(not profile['opens_container'] and 'object_rotation' not in profile and
            'grip_in_object' not in profile and 'bite_in_object' not in profile, 'Unexpected bread format')
    stamps = np.array([k['time'] for k in keys])
    pts = np.array([k['grip'] for k in keys], dtype=float)
    rs = Q.concatenate([functions['rot'](k['rotation']) for k in keys])
    grid = np.unique(np.round(np.r_[np.arange(round(t['duration']*60)+1)/60, stamps, list(t.values())],9))
    release = int(np.argmin(abs(grid-t['release'])))
    contact = int(np.argmin(abs(grid-t['contact'])))
    height = bounds['origin'][2]
    grip_local = np.array([0,0,height])
    tip = np.array(bounds['origin']) + [0,0,bounds['extent'][2]]
    delta = tip-grip_local
    th = functions['evaluate']
    ease = functions['ease']
    raw, rot = th(stamps, pts, rs, grid, False)
    before = raw + rot.apply(delta)
    p = pts + rs.apply(delta)
    if before[release,0] > before[contact,0]+1:
        after = stamps > t['contact']
        p[after,0] = before[contact,0]
        p[after,2] = np.minimum(p[after,2], before[contact,2])
        rr = rs.as_quat()
        rr[after] = rot[contact].as_quat()
        rs = Q.from_quat(rr)
    bite, q = th(stamps, p, rs, grid, True)
    grip = bite - q.apply(delta)
    palm = q * Q.from_euler('x', -90., degrees=True)
    palm_cm = grip - palm.apply(profile['grip_in_palm'])
    closure = ease((grid-t['grab']*.42)/(t['grab']*.58))*(1-ease((grid-t['release'])/.08))
    layer = ease(grid/t['grab'])*(1-ease((grid-t['recover'])/(t['duration']-t['recover'])))
    return dict(seconds=grid, grip_cm=grip, object_cm=grip-q.apply(grip_local),
                object_xyzw=q.as_quat(), bite_cm=bite, palm_cm=palm_cm, palm_xyzw=palm.as_quat(),
                closure=closure, arm_layer=layer)


def rebuild(stage, label):
    import ast
    import numpy as np
    from scipy.spatial.transform import Rotation as Q
    index = HERE/'sources.json'
    manifest = read(index)
    files = {}
    tools = {p.relative_to(ROOT).as_posix():sha(p) for p in [index, HERE/'v9.py', HERE/'solver-seed.json', HERE/'rebuild.py']}
    for name,digest in {**manifest['authors'], **manifest['reference']}.items():
        p = ROOT/name
        require(sha(p) == digest, name)
        files[p.resolve().as_posix()] = digest
        if p.suffix == '.py':
            tools[name] = digest
    dest = author(stage, label)
    out = read(dest/'trajectories.json')
    authored = read(dest/'profiles.json')
    generation = read(dest/'generation.json')
    changes = read(dest/'isolated/contact.json')
    source = ROOT/'SourceAssets'
    require(authored == read(source/'FoodGrip20261003/grip_profiles.json'), 'authored profiles differ')
    require(authored['baguette_bread'] == read(source/'Consume20261006/baguette-grip.json'), 'baguette grip differs')
    require(changes['bread']['before'] != changes['bread']['after'], 'missing V9 adjustment')
    require(changes['baguette_bread']['before'] == changes['baguette_bread']['after'], 'unexpected baguette change')

    # Reuse just the numerical interpolation functions. Running the campfire
    # module itself would read unrelated recipes and write their outputs.
    bake = HERE.parents[1]/'CampfireFoodCloseout/GRIP/bake.py'
    defs = [f for f in ast.parse(bake.read_bytes()).body if isinstance(f, ast.FunctionDef)
            and f.name in ('rot','ease','evaluate')]
    functions = {'Q':Q,'np':np}
    exec(compile(ast.Module(body=defs, type_ignores=[]),str(bake),'exec'),functions)
    reference = read(ROOT/'Content/ColdSteelData/potion_use_motion.json')
    catalog = read(ROOT/'Content/ColdSteelData/items.json')
    geometries = read(source/'Consume20261006/food-geometry.json')
    reports = {}
    for k in IDS:
        profile = out[k]
        require(profile == reference[k], (k,'runtime table'))
        require(profile['times']['duration'] == catalog[k]['useDuration'], k)
        mesh = geometries[k]['asset']
        require(mesh == catalog[k]['world_mesh'].split('.')[0], k)
        asset = (ROOT/'Content'/(mesh[6:]+'.uasset')).resolve()
        files[asset.as_posix()] = sha(asset)
        sampled = sample(profile, geometries[k], functions)
        expected = sample(reference[k], geometries[k], functions)
        require(all(np.isfinite(v).all() and np.array_equal(v, expected[n]) for n,v in sampled.items()), k)
        np.savez(dest/(k+'.npz'), **sampled)
        reports[k] = dict(keyCount=len(profile['keys']), timing=profile['times'], palm=profile['grip_in_palm'],
            digits=profile['digits'], source=mesh, frames=len(sampled['seconds']), channels=list(sampled),
            trajectorySHA256=hashlib.sha256(b''.join(v.tobytes() for v in sampled.values())).hexdigest(),
            exactKeysAndTiming=True, exactPalmAndAllDigitAngles=True, sampledMismatch=0,
            authoring=profile['authoring'], contactFit=changes[k])
    require(all(sha(Path(n)) == h for n,h in files.items()), 'input changed')
    script = ROOT/'Source/FPSGAME/Items/FPSPotionUseComponent.cpp'
    lines = script.read_text(encoding='utf-8-sig').splitlines()
    refs = {term:[i for i,s in enumerate(lines,1) if term in s] for term in
            ['FoodMotion.Load(false,TEXT("baguette_bread"))','BreadMotion.Load(false,TEXT("bread"))',
             'Motion.PrepareFirstPersonFood','SolidVisual->GetBounds().Origin.Z']}
    require(all(refs.values()), refs)
    result = dict(id=manifest['id'],stage=stage,passed=True,at=datetime.datetime.now().astimezone().isoformat(),
                  tools=tools, inputs=dict(files=files), foods=reports, generation=generation,
                  consumer=refs, runtimeTested=False, sharedTablesWritten=False,
                  method='V7 plain loaf and UE surface baguette refit, then V9 skin refit. Offline targets at 60 Hz plus authored keys and events. No engine or IK playback.')
    put(dest/'evidence.json', result)
    print('Matched both grip branches:', {k:v['frames'] for k,v in reports.items()}, dest)


if __name__ == '__main__':
    rebuild(*sys.argv[1:])
