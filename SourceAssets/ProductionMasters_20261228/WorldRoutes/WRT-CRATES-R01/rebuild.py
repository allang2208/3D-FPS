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


import shutil
import subprocess
import zlib


def fbx_streams(blob):
    """Compare mesh payloads, independent of FBX object IDs, timestamps and compression."""
    if not blob.startswith(b'Kaydara FBX Binary'):
        raise ValueError('Expected FBX binary')
    version = struct.unpack_from('<I', blob, 23)[0]
    layout = struct.Struct('<QQQB' if version >= 7500 else '<IIIB')
    names = {'Vertices','PolygonVertexIndex','Materials','UV','UVIndex','Normals'}
    records = {}

    def visit(pos, limit, active):
        while pos + layout.size <= limit:
            stop, count, size, width = layout.unpack_from(blob, pos)
            if not stop:
                break
            if not pos < stop <= limit:
                raise ValueError('Invalid record')
            start = pos + layout.size
            key = blob[start:start+width].decode('ascii')
            body = start + width
            if active and key in names and count == 1 and blob[body:body+1] in (b'd',b'f',b'i',b'l'):
                n, mode, packed = struct.unpack_from('<III', blob, body+1)
                data = blob[body+13:body+13+packed]
                if mode == 1:
                    data = zlib.decompress(data)
                if mode not in (0,1) or len(data) != n * (8 if blob[body] in (100,108) else 4):
                    raise ValueError(key)
                records.setdefault(key, []).append(dict(count=n, sha256=digest(data)))
            visit(body + size, stop, active or key == 'Geometry')
            pos = stop
    visit(27, len(blob), False)
    if not {'Vertices','PolygonVertexIndex','Materials','UV','UVIndex'} <= set(records):
        raise ValueError('Missing FBX geometry')
    return records


def palette_bindings(raw, ids):
    names, pos = g.package_names(raw)
    count, address = struct.unpack_from('<ii', raw, pos + 8)
    refs = []
    for _ in range(count):
        package = g.fname(raw, address, names)
        obj = g.fname(raw, address + 8, names)
        sub, address = g.string(raw, address + 16)
        refs.append(package + '.' + obj + (':' + sub if sub else ''))

    def tag(label):
        return struct.pack('<ii', names.index(label), 0)

    result = {}
    for key in ids:
        if raw.count(tag(key), g.u32(raw,44)) != 1:
            raise ValueError('Palette ID: '+key)
        start = raw.index(tag(key), g.u32(raw,44))
        end = raw.index(tag('Material')+tag('NameProperty'), start) + 33
        if raw[start-25:start-9] != tag('Id') + tag('NameProperty') or end-start > 1024:
            raise ValueError(key)
        mesh = g.u32(raw,raw.index(tag('Mesh')+tag('SoftObjectProperty'),start,end)+25)
        fp = raw.index(tag('Footprint')+tag('StructProperty'),start,end)+49
        pivot = raw.index(tag('PivotOffsetCm')+tag('StructProperty'),start,end)+49
        sz = list(struct.unpack_from('<iii',raw,fp))
        offset = list(struct.unpack_from('<ddd',raw,pivot))
        if not 0 <= mesh < len(refs) or sz != [8,6,7]:
            raise ValueError('Current placement mismatch')
        result[key]=dict(mesh=refs[mesh], grid=sz, pivot_cm=offset)
    return result


base = cfg['recipe']
bind = palette_bindings(raw(base['palette']), base['ids'])
if bind != base['bindings']:
    raise ValueError('Palette changed')
emit('palette.json',bind)
emit('SourceAssets/ChestRitual20260909/warehouse_chest_ritual_v8.glb',raw(base['ritual']))
author = 'SourceAssets/WarehouseCrateTiers20260924/derive_from_chest.py'
emit(author,raw(base['derive']))
exe = Path(os.getenv('FPS_BLENDER', shutil.which('blender') or 'E:/Program Files/Blender Foundation/Blender 5.1/blender.exe'))
if not exe.is_file():
    raise FileNotFoundError('Set FPS_BLENDER to Blender 5.1')
subprocess.run([str(exe), '-b','--factory-startup','--disable-autoexec','--threads','3','--python-exit-code','1','--python',str(output/author)],
               cwd=output,check=True)
result = {}
for tier in base['tiers']:
    path = (output/author).parent/'Authored'/tier['fbx']
    parts = fbx_streams(path.read_bytes())
    if parts != tier['streams']:
        changed = [name for name in parts if parts[name] != tier['streams'].get(name)]
        raise ValueError('Geometry revision mismatch: '+tier['fbx']+' '+repr(changed))
    result[tier['id']] = dict(streams=parts, skeleton=tier['skeleton'], slots=tier['slots'])
emit('tiers.json',result)
