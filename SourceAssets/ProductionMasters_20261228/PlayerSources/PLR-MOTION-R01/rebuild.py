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


import importlib.util
import gzip
from collections import Counter

lib = idx['decoder']
raw(lib)
spec = importlib.util.spec_from_file_location('saved_channels', project / lib)
decoder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(decoder)
body = data('Content/ColdSteelData/player_body.json')
for actor, section in [('Jason', body), ('Kaitlin', body['body_variants']['kaitlin'])]:
    paths = section['clips']
    write(actor+'/clips.json', paths)
    for role in idx['roles']:
        source = 'Content/'+paths[role].split('.')[0][6:]+'.uasset'
        package = raw(source)
        names, _ = decoder.package_names(package)
        result = decoder.channels(package, names, export=True)
        if result['stream'] != idx['controls'][actor][role]:
            raise ValueError(role)
        encoded = json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(',',':')).encode()
        write(actor+'/'+role+'.json.gz', gzip.compress(encoded, compresslevel=2, mtime=0))
