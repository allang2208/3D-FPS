"""Offline source export. No editor, build, game, rendering or publishing."""
import argparse
from pathlib import Path
import json
import hashlib

here = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('output', type=Path)
parser.add_argument('--project', type=Path)
args = parser.parse_args()
project = args.project.absolute() if args.project else here.parents[3]
dest = args.output.absolute()
if dest.resolve() != dest or '..' in dest.parts or dest.is_relative_to(project / 'Content') or (project / 'Content').exists() and dest.is_relative_to((project / 'Content').resolve()):
    raise ValueError('Use a new offline output directory outside Content')
idx = json.loads((here / 'index.json').read_bytes())


def raw(name):
    path = project / name
    if '..' in path.parts or not path.is_relative_to(project):
        raise ValueError(name)
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != idx['inputs'][name]:
        raise ValueError('Unexpected input revision: ' + name)
    return data


def data(name):
    return json.loads(raw(name))


def write(name, value):
    target = dest / name
    if '..' in target.parts or not target.is_relative_to(dest) or target.resolve() != target:
        raise ValueError(name)
    target.parent.mkdir(exist_ok=True, parents=True)
    blob = value if isinstance(value, bytes) else json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False).encode()
    with target.open('xb') as stream:
        stream.write(blob)
    if target.read_bytes() != blob:
        raise IOError(target)


dest.mkdir(exist_ok=False, parents=True)


import struct
old = data(idx['legacy'])
geom = bytearray()
for pos in old['positions']:
    geom.extend(struct.pack('<3d', *pos))
for tri in old['triangles']:
    geom.extend(struct.pack('<3I', *tri))
write('comparison/palm-geometry.bin', bytes(geom))
write('comparison/palm-bindings.json', {k: old[k] for k in ('bones', 'weights', 'vertex_ids', 'slots', 'uv_sets')})
routes = data(idx['corrections'])['by_asset']
files = 0
for row in routes:
    if not row.get('file'):
        if row['outputs'] != 0:
            raise ValueError(row['path'])
        continue
    name = row['file']
    blob = raw(idx['tableRoot'] + '/' + name)
    if hashlib.sha256(blob).hexdigest() != row['sha256']:
        raise ValueError(name)
    write('V10/'+name, blob)
    files += 1
write('routing.json', dict(roles=routes, files=files, noExternalTable=len(routes)-files,
                          comparisonMesh=old['path'], vertices=len(old['positions']),
                          faces=len(old['triangles'])))
