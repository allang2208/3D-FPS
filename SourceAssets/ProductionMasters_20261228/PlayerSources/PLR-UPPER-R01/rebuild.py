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


from array import array
import sys
comparison = {}
for variant, source in idx['stages'].items():
    raw_cases = data(source)
    flat = array('d')
    meta = []
    for row in raw_cases['cases']:
        header = {key: value for key, value in row.items() if key != 'samples'}
        header.update(start=len(flat), frames=len(row['samples']))
        for frame in row['samples']:
            if len(frame) != len(raw_cases['bones']):
                raise ValueError('Different joint set')
            for joint in frame:
                flat.extend(joint)
        header['values'] = len(flat) - header['start']
        meta.append(header)
    if sys.byteorder != 'little':
        flat.byteswap()
    comparison[variant] = dict(bones=raw_cases['bones'], cases=meta, encoding='little-endian doubles', fps=60)
    write(variant+'/transforms.f64', flat.tobytes())
write('case-index.json', comparison)
