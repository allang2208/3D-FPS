"""Rebuild terrain source snapshots. Never writes to project or Content."""
from pathlib import Path
import argparse
import io
import json
import runpy
import zipfile


def produce(revision, *, source=None, dest=None):
    root = Path(__file__).resolve().parent
    if source is not None:
        reader = source.read
        module = root / 'common.py'
    else:
        project = root.parents[3]
        roots = {'Project':project, 'FData':(project / 'Content').resolve().parent}
        if dest:
            dest = Path(dest).absolute()
            if dest.resolve() != dest or any(dest.is_relative_to(p.resolve()) for p in roots.values()):
                raise ValueError('Choose an offline folder outside the project')
            dest.mkdir(exist_ok=False)
        def reader(key):
            top, rel = key.split('/', 1)
            path = roots[top] / rel
            if '..' in path.parts or path.resolve() != path or not path.is_relative_to(roots[top]):
                raise ValueError(key)
            return path.read_bytes()
        module = root.parent / 'ENV-TERRAIN-R01' / 'rebuild.py'
    table = json.loads((root / 'index.json').read_bytes())
    codec = runpy.run_path(str(module))
    if codec['digest'](module.read_bytes()) != table['readerHash']:
        raise ValueError('Reader changed')
    revisions = (root / 'branches.zip').read_bytes()
    if codec['digest'](revisions) != table['revisionsHash']:
        raise ValueError('Metadata changed')
    with zipfile.ZipFile(io.BytesIO(revisions)) as z:
        def fetch(name):
            if name in table['vary']:
                return z.read(revision + '/' + name)
            return reader(name)
        return codec['assemble']({'files':table['versions'][revision]}, fetch, dest)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', choices=['R9','R10'], default='R10')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    print(json.dumps(produce(args.revision, dest=args.output)))
