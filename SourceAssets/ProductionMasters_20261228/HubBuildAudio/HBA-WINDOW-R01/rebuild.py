"""Offline source recovery. Does not open UE, mutate assets or change mount points."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def load_reader(project, spec):
    tools = project / 'Tools/AssetHygiene/SourceConsolidation'
    for module, stamp in spec['reader'].items():
        src = tools / module
        if src.resolve() != src or sha(src.read_bytes()) != stamp:
            raise ValueError('Changed recovery module: ' + module)
    sys.path.insert(0, str(tools / 'SettlementMaps'))
    import rebuild_scene
    return rebuild_scene


def entries(g, raw, ids):
    """Decode only the nine approved IDs using the serialized soft paths and property types."""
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

    def prop(field, kind):
        key = tag(field) + tag(kind)
        offset = raw.index(key, start, end)
        return offset + (49 if kind == 'StructProperty' else 25)

    def ref(key):
        index = g.u32(raw, prop(key, 'SoftObjectProperty'))
        if not 0 <= index < len(refs):
            raise ValueError(key)
        return refs[index]

    rows = []
    for item in ids:
        needle = tag(item)
        if raw.count(needle, g.u32(raw, 44)) != 1:
            raise ValueError('Missing or repeated ID: ' + item)
        start = raw.index(needle, g.u32(raw, 44))
        # End at the Material tag and its NameProperty payload, not a null byte sequence.
        end = raw.index(tag('Material') + tag('NameProperty'), start) + 33
        if raw[start-25:start-9] != tag('Id') + tag('NameProperty') or end-start > 1024:
            raise ValueError(item)
        row = dict(id=item, preview=ref('Mesh'), actor=ref('ActorClass'), surface=ref('Surface'),
                   cells=list(struct.unpack_from('<iii', raw, prop('Footprint','StructProperty'))),
                   group=g.fname(raw, prop('Material','NameProperty'), names))
        if not item.endswith('_' + row['group']):
            raise ValueError(item)
        rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--project', type=Path, default=HERE.parents[3])
    parser.add_argument('--content', type=Path)
    args = parser.parse_args()
    project = args.project.absolute()
    content = args.content.absolute() if args.content else (project / 'Content').resolve()
    dest = args.output.absolute()
    if content != content.resolve() or dest != dest.resolve() or '..' in dest.parts or dest.is_relative_to(content):
        raise ValueError('Use a new physical output directory outside Content')
    idx = json.loads((HERE / 'index.json').read_bytes())
    reader = load_reader(project, idx)
    outputs = {}
    data = {}
    for path, stamp in idx['packages'].items():
        p = content / path
        if not p.is_relative_to(content) or '..' in p.parts or p != p.resolve():
            raise ValueError(p)
        blob = p.read_bytes()
        if sha(blob) != stamp:
            raise ValueError('Source revision changed: ' + path)
        data[path] = blob
    meshes = []
    for path in idx['meshes']:
        result = reader.exchange(data[path], path, outputs.__setitem__)
        if not result.get('meshes'):
            raise ValueError(path)
        meshes.append(result)
    outputs['geometry.json'] = reader.serialize(meshes)
    if 'palette' in idx:
        rows = entries(reader, data[idx['palette']], idx['ids'])
        if rows != idx['bindings']:
            raise ValueError('Saved palette bindings changed')
        outputs['palette.json'] = reader.serialize(rows)
    if 'core' in idx:
        # The accepted V4 FBX is already the production-ready geometry. V5 is sphere code only.
        core = idx['core']
        for name, entry in core['sources'].items():
            src = project / entry['relative']
            if not src.is_relative_to(project) or '..' in src.parts or src.resolve() != src:
                raise ValueError(src)
            blob = src.read_bytes()
            if sha(blob) != entry['sha256']:
                raise ValueError(src)
            outputs[name] = blob
        if outputs['Starfield.hlsl'] not in data[core['parent']]:
            raise ValueError('V5 sphere source differs from the saved material')
        outputs['core-binding.json'] = reader.serialize(core['binding'])
    dest.mkdir(parents=True, exist_ok=False)
    for name, blob in outputs.items():
        path = dest / name
        if not path.is_relative_to(dest) or '..' in path.parts or path.resolve() != path:
            raise ValueError(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(blob)
        if sha(path.read_bytes()) != sha(blob):
            raise IOError(path)


if __name__ == '__main__':
    main()
