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


body = data('Content/ColdSteelData/player_body.json')
for name in ('packs', 'furniture'):
    selected = {}
    paths = data('SourceAssets/KaitlinCompletion20261024/'+name+'_publication.json')['owned_paths']
    for keys in paths:
        node = selected
        original = body
        for key in keys[:-1]:
            original = original[key]
            node = node.setdefault(key, {})
        node[keys[-1]] = original[keys[-1]]
    write(name+'.json', selected)
contacts = data('SourceAssets/KaitlinWeaponContacts20261024/plan.json')
now = body['body_variants']['kaitlin']['clips']
comparison = {}
for k, r in contacts.items():
    comparison[k] = dict(original=r['target'], current={role:now.get(role) for role in r['roles']},
                         still_used=r['target'] in now.values())
write('contact-routing.json', comparison)
