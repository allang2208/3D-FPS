"""Materialize a pinned offline export in a new directory. No engine or game writes."""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('output', type=Path)
parser.add_argument('--project', type=Path)
args = parser.parse_args()
project = args.project.absolute() if args.project else here.parents[3]
dest = args.output.absolute()
content = (project / 'Content').resolve()
if dest.resolve() != dest or '..' in dest.parts or dest.is_relative_to(content) or dest.is_relative_to(project / 'Source') or dest.is_relative_to(project / 'SourceAssets'):
    raise ValueError('Select a new physical work directory')
idx = json.loads((here / 'index.json').read_bytes())


def raw(name):
    path = content / name[8:] if name.startswith('Content/') else project / name
    if '..' in path.parts or not (path.is_relative_to(project) or path.is_relative_to(content)) or path.resolve() != path:
        raise ValueError(name)
    blob = path.read_bytes()
    if hashlib.sha256(blob).hexdigest() != idx['inputs'][name]:
        raise ValueError('Source version changed: ' + name)
    return blob


def write(name, value):
    out = dest / name
    if out.resolve() != out or not out.is_relative_to(dest) or '..' in out.parts:
        raise ValueError(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    blob = value if isinstance(value, bytes) else json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False).encode()
    with out.open('xb') as stream:
        stream.write(blob)
    if out.read_bytes() != blob:
        raise IOError(out)


dest.mkdir(parents=True, exist_ok=False)


for file in idx['sourceReaders']:
    raw(file)
sys.path.insert(0, str(project / 'Tools/AssetHygiene/SourceConsolidation/SettlementMaps'))
import rebuild_scene as geom

history = []
for item in idx['chain']:
    r = json.loads(raw(item))
    entry = dict(original=r['original'].lower(), saved=r['saved'].lower(), source=item, map=r['map'])
    if history and history[-1]['saved'] != entry['original']:
        raise ValueError('Discontinuous publication chain: ' + item)
    if r['map'] != idx['map']:
        raise ValueError(r['map'])
    history.append(entry)

sceneFile = idx['map'][6:] + '.umap'
subject = geom.exchange(raw('Content/'+sceneFile), sceneFile, write)
owned = sorted(n for n in subject['dependencies'] if n.split('/')[2]=='SceneTests'
               and n.split('/')[3] in idx['groups'])
if owned != idx['branches']:
    raise ValueError('Changed direct dependency set')
entries = []
for name in owned:
    path = name[6:] + '.uasset'
    group = geom.exchange(raw('Content/'+path), path, write)
    entries.append(group)
if len(history)!=7 or subject['sha']==history[-1]['saved']:
    raise ValueError('Review the version boundary')
write('saved-layout.json',subject)
write('branch-packages.json',entries)
write('versions.json',dict(history=history, current=subject['sha'], allowRollBack=False))
