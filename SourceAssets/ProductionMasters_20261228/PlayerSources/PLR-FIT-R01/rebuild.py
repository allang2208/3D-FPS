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


import zlib
# Snapshot matches the seven producer outputs and deliberately has no hard links.
payload = zlib.decompress((here/'shirt-source.z').read_bytes())
if hashlib.sha256(payload).hexdigest() != idx['commonHash']:
    raise ValueError('Changed shirt source')
source = data('SourceAssets/PantsCompatibility20261022/authored.json')
for signature in idx['branches']:
    group = [r for r in source['records'] if r['signature']==signature]
    if sorted(r['profile']for r in group)!=['Jason','Owner_Jason']:
        raise ValueError(signature)
    write('Fits/'+signature+'/inputs.json',payload)
    write('Fits/'+signature+'/bindings.json',[{'body':r['profile'],'item':r['item'],'sha256':r['author_sha256']}for r in group])
write('routes.json',source['routes'])
