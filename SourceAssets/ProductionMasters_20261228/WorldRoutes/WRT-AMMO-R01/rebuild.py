"""Rebuild to a new offline directory. Never edit UE packages, authoring sources or game data."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import sys

here = Path(__file__).resolve().parent
cfg = json.loads((here/'index.json').read_bytes())
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('output', type=Path)
parser.add_argument('--project', type=Path)
parser.add_argument('--data', type=Path)
args = parser.parse_args()
project = args.project.absolute() if args.project else here.parents[3]
fdata = args.data.absolute() if args.data else (project/'Content').resolve().parent
roots = {'Project': project, 'FData': fdata}
output = args.output.absolute()
if (output != output.resolve() or '..' in output.parts or output.is_relative_to(fdata/'Content')
        or output.is_relative_to(project/'SourceAssets') or output.is_relative_to(project/'Content')):
    raise ValueError('Choose an unused physical location outside Content and SourceAssets')


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def raw(key):
    top, name = key.split('/', 1)
    file = roots[top]/name
    if '..' in file.parts or file != file.resolve() or not file.is_relative_to(roots[top]):
        raise ValueError(file)
    blob = file.read_bytes()
    if digest(blob) != cfg['inputs'][key]:
        raise ValueError('Revision changed: ' + key)
    return blob


def data(key):
    return json.loads(raw(key))


def emit(name, value):
    p = output/name
    if '..' in p.parts or p != p.resolve() or not p.is_relative_to(output):
        raise ValueError(p)
    p.parent.mkdir(exist_ok=True, parents=True)
    if not isinstance(value, bytes):
        value = json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False).encode('utf8')
    with p.open('xb') as stream:
        stream.write(value)
    if p.read_bytes() != value:
        raise IOError(name)


output.mkdir(exist_ok=False, parents=True)
for module in cfg.get('modules', []):
    raw(module)
if cfg.get('meshes'):
    sys.path.insert(0, str(project/'Tools/AssetHygiene/SourceConsolidation/SettlementMaps'))
    import rebuild_scene as g
    geometries = []
    for key in cfg['meshes']:
        label = key.split('/Content/', 1)[1]
        mesh = g.exchange(raw(key), label, emit)
        if not mesh.get('meshes'):
            raise ValueError(label)
        geometries.append(mesh)
    emit('geometries.json', geometries)


ammo, items, recipes = data(cfg['types'])['types'], data(cfg['items']), data(cfg['recipes'])['recipes']
bindings = {}
for entry in cfg['branches']:
    key = entry['id']
    selected = [a for a in ammo if a['id'] == key]
    craft = [r for r in recipes if r['output']['item'] == key]
    if len(selected) != 1 or len(craft) != 1:
        raise ValueError(key)
    item = items[key]
    if [item['maxStack'], item['stack_max'], item['grid_w'], item['grid_h']] != [999,999,2,1]:
        raise ValueError('New inventory revision: ' + key)
    if item['world_mesh'] != entry['mesh'] or item['ue_icon'] != entry['icon'] or selected[0]['icon'] != entry['wheel']:
        raise ValueError('Different routing: '+key)
    bindings[key] = dict(ammo=selected[0], item=item, recipe=craft[0])
    emit('Wheel/'+Path(entry['wheel']).name, raw(entry['wheelPNG']))
    emit('Inventory/'+Path(entry['icon']).name, raw(entry['itemPNG']))
    emit('Pickup/'+Path(entry['carton']).name, raw(entry['carton']))
    emit('Shell/'+Path(entry['shell']).name, raw(entry['shell']))
emit('current-12g.json', bindings)
