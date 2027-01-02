"""Reauthor the six village lightning spire PBR sets from the approved Python source.
The worker receives only a staged recipe. It never reads PNGs, packages or previous outputs.
"""
from pathlib import Path
import hashlib, json, os, sys, subprocess, runpy, platform


def check(ok, what):
    if not ok:
        raise RuntimeError(str(what))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def record(path, obj):
    with path.open('x', encoding='utf8') as fp:
        json.dump(obj, fp, indent=1, ensure_ascii=False)


def generate():
    import numpy, scipy, scipy.ndimage, PIL
    from PIL import Image
    Image.init()
    out = Path.cwd().resolve()
    recipe = out / 'author_spire_textures.py'
    loaded = set()

    def guard(name, args):
        if name in ('socket.connect', 'socket.getaddrinfo', 'subprocess.Popen', 'os.system', 'os.startfile', 'os.chdir'):
            raise PermissionError(name)
        if name != 'open' or isinstance(args[0], int):
            return
        p = Path(os.fsdecode(args[0])).resolve()
        mode = args[1] or ''
        writing = any(c in mode for c in 'wax+') or (args[2] or 0) & (os.O_CREAT | os.O_WRONLY | os.O_RDWR | os.O_TRUNC)
        if writing:
            check(p.parent == out / 'PropTextures' and p.suffix == '.png', ('write', p))
        elif p == recipe:
            loaded.add(p.name)
        else:
            check(p.is_relative_to(Path(sys.base_prefix).resolve()), ('input', p))

    sys.addaudithook(guard)
    runpy.run_path(str(recipe), run_name='__main__')
    print(json.dumps(dict(read=sorted(loaded), python=platform.python_version(), numpy=numpy.__version__,
                          scipy=scipy.__version__, pillow=PIL.__version__)))


def checkout(path):
    from PIL import Image
    repo = Path(__file__).resolve().parents[5]
    source = repo / 'SourceAssets/ProductionMasters_20261228/BoundaryCloseout/SC-SPIRE-R01/index.json'
    project = repo / 'FPSGAME.uproject'
    check(project.is_file(), project)
    directory = (repo / path).absolute()
    check(directory.resolve() == directory and directory.is_relative_to(repo / 'Work') and not directory.exists(), directory)
    index = json.loads(source.read_bytes())
    tool = repo / index['recipe']
    raw = tool.read_bytes()
    check(sha(raw) == index['sha256'], tool)
    directory.mkdir(parents=True, exist_ok=False)
    with (directory / 'author_spire_textures.py').open('xb') as fp:
        fp.write(raw)
    env = {k: os.environ[k] for k in ('SystemRoot', 'WINDIR', 'PATH', 'COMSPEC') if k in os.environ}
    env.update(TEMP=str(directory), TMP=str(directory), OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1')
    result = subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', Path(__file__).resolve(), '--worker'],
                            cwd=directory, env=env, text=True, encoding='utf8', stdout=subprocess.PIPE, check=True)
    worker = json.loads(result.stdout.splitlines()[-1])
    check(worker['read'] == [tool.name], worker)
    output = directory / 'PropTextures'
    check({q.stem for q in output.iterdir()} == {d['key'] for d in index['channels']}, output)
    rows = {}
    for d in index['channels']:
        image = output / (d['key'] + '.png')
        with Image.open(image) as im:
            digest = sha(im.tobytes())
            check(im.size == (1024, 1024) and im.mode == d['mode'] and digest == d['pixels'], image)
        current = repo / 'Content' / (d['package'][6:] + '.uasset')
        package = current.read_bytes()
        png = repo / d['png']
        check(sha(png.read_bytes()) == d['sha256'], png)
        check(sha(package) == d['currentHash'] and d['sha256'].encode() in package, current)
        material = repo / 'Content' / (d['material'].split('.')[0][6:] + '.uasset')
        check(current.stem.encode() in material.read_bytes(), material)
        consumers = {}
        for role in d['roles']:
            f = material.parent.parent / (role + '.uasset')
            b = f.read_bytes()
            check(material.stem.encode() in b, f)
            consumers[role] = sha(b)
        digest_png = sha(image.read_bytes())
        rows[d['key']] = dict(sha256=digest_png, pixels=digest, byteEqual=digest_png == d['sha256'],
                              package=sha(package), material=sha(material.read_bytes()), consumers=consumers)
    proof = dict(id=index['id'], worker=worker, recipe=index['sha256'], index=sha(source.read_bytes()),
                 result=rows, digest=sha(json.dumps(rows, sort_keys=True).encode()),
                 scope='Published PNG and package metadata checked after worker exited. No package resave or game session.')
    record(directory / 'result.json', proof)
    print('Regenerated:', len(rows), 'PNG byte matches:', sum(x['byteEqual'] for x in rows.values()), proof['digest'])


if __name__ == '__main__':
    if sys.argv[1:] == ['--worker']:
        generate()
    else:
        check(len(sys.argv) == 2, 'python -I -B rebuild.py Work/Spire-Unique')
        checkout(sys.argv[1])
