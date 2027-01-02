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


import io
from PIL import Image
summaries = []
for item in cfg['icons']:
    with Image.open(io.BytesIO(raw(item['author']))) as image:
        if image.size != (1254, 1254) or image.mode != 'RGBA':
            raise ValueError(item['skill'])
        resized = image.resize((256, 256), Image.Resampling.LANCZOS)
        png = io.BytesIO()
        resized.save(png, format='PNG', optimize=True)
    if digest(png.getvalue()) != item['outputSHA256']:
        raise ValueError('Different PNG encoding. Rebuild with the approved Pillow environment.')
    emit('Skills/'+item['name'], png.getvalue())
    summaries.append(dict(skill=item['skill'], texture=item['asset'], dimensions=[256,256], sha256=item['outputSHA256']))
emit('icons.json', summaries)
