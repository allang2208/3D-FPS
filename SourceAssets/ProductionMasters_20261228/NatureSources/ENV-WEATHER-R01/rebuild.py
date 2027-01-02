"""Offline UE 5.8 authoring reconstruction, limited to these pinned weather DataAssets."""
import ast
import hashlib
import json
from pathlib import Path
import struct
import sys


def require(flag, reason):
    if not flag:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def semantic(data):
    return digest(json.dumps(data, sort_keys=True, separators=(',', ':')).encode())


def mappings(blob):
    """Read the saved WetMaterials FString -> package import pairs.
    WetMaterialPaths in the published DA instead uses FName -> soft object pairs.
    Reject unfamiliar summary/layout or namemap variants, never guess at paths.
    """
    def integer(offset):
        return struct.unpack_from('<i', blob, offset)[0]

    def string(pos):
        n = integer(pos)
        size = n if n >= 0 else -2 * n
        require(0 < size < 32768, 'bad FString size')
        raw = blob[pos+4:pos+4+size]
        text = raw.decode('latin1' if n > 0 else 'utf-16-le')
        require(text.endswith('\0'), 'bad FString terminator')
        return text[:-1], pos+4+size

    require(blob[:4] == b'\xc1\x83\x2a\x9e' and integer(4) == -9, 'unsupported package')
    header = integer(44)
    _, flags = string(52 + integer(48)*20)
    off = flags+4
    count, start = integer(off), integer(off+4)
    require(0 < count < 10000 and off < start < header < len(blob), 'name table')
    names = []
    pos = start
    for _ in range(count):
        value, pos = string(pos)
        names.append(value)
        pos += 4

    def name(j):
        index, suffix = integer(j), integer(j+4)
        require(0 <= index < len(names) and suffix >= 0, 'bad FName')
        return names[index] + ('' if suffix == 0 else '_' + str(suffix-1))

    _, after_namespace = string(off+16)
    nimports = integer(after_namespace+16)
    imports = integer(after_namespace+20)

    def imported(n):
        require(-nimports <= n < 0, 'bad package import')
        return imports+(-1-n)*40

    field = name(header+1)
    require(field in ('WetMaterials', 'WetMaterialPaths') and name(header+9) == 'MapProperty', 'map layout')
    require(integer(header+50) == 0, 'map removals require rescan')
    pos = header+58
    result = {}
    for _ in range(integer(header+54)):
        if field == 'WetMaterials':
            key, pos = string(pos)
            ref = imported(integer(pos))
            pos += 4
            wet = name(imported(integer(ref+16))+20) + '.' + name(ref+20)
        else:
            n = integer(pos+8)
            require(0 <= n < integer(off+8), 'bad soft path')
            soft = integer(off+12)+n*20
            key = name(pos)
            pos += 12
            wet = name(soft) + '.' + name(soft+8)
        require(key.startswith('/Game/') and wet.startswith('/Game/') and key not in result, key)
        result[key] = wet
    require(pos == header+50+integer(header+45) and result, 'map size')
    return result


def route(entries, spec):
    """Keep later per-family additions separate until adopted by the runtime owner."""
    extra = spec['authorOnly']
    require(all(entries.get(k) == v for k, v in extra.items()), 'changed family-only entries')
    approved = {k: v for k, v in entries.items() if k not in extra}
    approved.update(spec['direct'])
    require(semantic(approved) == spec['routeDigest'], 'mapping drift, reconcile before publishing')
    return approved


def masters(graphs, spec):
    def bead(node):
        pins, label, code = set(node['inputs']), node['description'], node['code']
        return ({'UV', 'Wet'} <= pins and 'MeleeRain' not in label and
                ('Bead' in label or 'beads' in code) and 'slope' in code)

    found = {}
    for path, graph in graphs.items():
        beads = [c['name'] for c in graph['customs'] if bead(c)]
        if beads:
            opaque = 'BLEND_OPAQUE' in graph['blend']
            found[path] = {'beads': beads, 'opaque': opaque,
                           'film': [c['name'] for c in graph['customs'] if c['description'] == 'WS_Wet']}
    first = spec['first']
    plan = first + [p for p in found if p not in first]
    require(semantic(plan) == spec['planDigest'], 'master plan drift')
    return plan, found


def rebuild(destination):
    home = Path(__file__).resolve().parent
    index = json.loads((home/'index.json').read_bytes())
    spec = json.loads((home/'recipe.json').read_bytes())
    project = home.parents[3]
    content = (project/'Content').resolve()
    inputs = {}

    def read(key):
        root = content if key.startswith('Content/') else project
        path = root / (key[8:] if root == content else key)
        require(path.resolve() == path and path.is_relative_to(root) and '..' not in path.parts, key)
        data = path.read_bytes()
        inputs[key] = digest(data)
        require(inputs[key] == index['inputs'][key], 'updated input, refresh recipe: '+key)
        return data

    source = 'SourceAssets/WeatherUpgrade20261017/'
    merged = {}
    for path in json.loads(read(source+'author-catalogs.json')):
        entries = mappings(read('Content/'+path.removeprefix('/Game/')+'.uasset'))
        merged.update(entries)
    approved = route(merged, spec)
    plan, instructions = masters(json.loads(read(source+'material-inputs.json')), spec)
    outputs = {'wet-paths.json': approved, 'material-plan.json': plan,
               'dry-and-wet.json': {'masters': instructions, 'presets': spec['presets']},
               'author-only.json': spec['authorOnly']}
    shader_sources = {}
    for target, src in spec['shaderBindings'].items():
        body = read(src).decode('utf-8-sig').replace('\r\n', '\n').strip()
        shader_sources[target] = {'source': src, 'code': body}
    native = spec['nativeWeapon']
    source_ast = ast.parse(read(native).decode('utf-8-sig'))
    hlsl, = [ast.literal_eval(n.value.func.value).strip() for n in source_ast.body
             if isinstance(n, ast.Assign) and any(getattr(t, 'id', '') == 'WEAPON_BEADS_HLSL' for t in n.targets)
             and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Attribute)
             and n.value.func.attr == 'strip' and not n.value.args and not n.value.keywords]
    require('w <= 0.0001' in hlsl, 'dry branch missing')
    shader_sources['WeaponWetnessCoverage_20261227'] = {'source': native, 'code': hlsl}
    outputs['shader-inputs.json'] = shader_sources
    require(inputs == index['inputs'], 'input closure')
    destination = Path(destination)
    require(not destination.exists(), 'choose a fresh destination')
    destination.mkdir(parents=True, exist_ok=False)
    for name, data in outputs.items():
        with (destination/name).open('x', encoding='utf-8', newline='\n') as out:
            json.dump(data, out, indent=2)
    print(json.dumps({'inputs': inputs, 'approved': len(approved), 'authorOnly': len(spec['authorOnly']),
                      'opaque': sum(1 for item in instructions.values() if item['opaque']),
                      'masters': len(plan), 'presets': len(spec['presets']), 'shaders': len(shader_sources),
                      'outputs': {name:digest((destination/name).read_bytes()) for name in outputs}}))


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Usage: python -I -B rebuild.py <fresh directory>')
    rebuild(sys.argv[1])
