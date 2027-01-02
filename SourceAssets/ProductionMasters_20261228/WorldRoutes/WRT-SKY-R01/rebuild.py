"""Recover the current read-only source layout into a new physical directory."""
import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def physical(root, name):
    part = Path(name)
    path = root / part
    if part.is_absolute() or '..' in part.parts or not path.is_relative_to(root) or path.resolve() != path:
        raise ValueError('Invalid or redirected path: ' + name)
    return path


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False, ensure_ascii=False).encode('utf8')


def decode(name):
    return json.loads(load(name))


def load(name):
    kind, sub = name.split('/', 1)
    path = physical(roots[kind], sub)
    data = path.read_bytes()
    if digest(data) != recipe['sources'][name]:
        raise ValueError('Different input revision: ' + name)
    return data


def output(name, value):
    target = physical(out, name)
    target.parent.mkdir(parents=True, exist_ok=True)
    blob = encode(value)
    with target.open('xb') as f:
        f.write(blob)
    if digest(target.read_bytes()) != digest(blob):
        raise OSError(target)


def components(raw, scene):
    """Decode only supported scalar and flag properties from saved light and mesh components."""
    names, position = package_names(raw)
    _, offset = string(raw, position + 16)
    table = u32(raw, offset + 12)
    rows = []
    for row in scene['entities']:
        if not ('LightComponent' in row['class'] or 'MeshComponent' in row['class']):
            continue
        nbytes, start = struct.unpack_from('<qq', raw, table+(row['export']-1)*112+28)
        b = raw[start:start+nbytes]
        params = {}
        for field in ('Intensity', 'AttenuationRadius', 'InnerConeAngle', 'OuterConeAngle',
                      'SourceWidth', 'SourceHeight', 'SourceRadius', 'Temperature', 'ForcedLodModel',
                      'CastShadow', 'bCastDynamicShadow', 'bVisible', 'bAffectWorld'):
            if field not in names:
                continue
            tag = struct.pack('<ii', names.index(field), 0)
            pos = b.find(tag)
            if pos < 0 or pos+29 > len(b):
                continue
            prop = u32(b, pos+8)
            if not 0 <= prop < len(names):
                continue
            field_type = names[prop]
            size = u32(b, pos+20)
            flags = b[pos+24]
            if field_type == 'BoolProperty' and size == 0 and flags in (0, 16):
                params[field] = bool(flags & 16)
            elif flags == 0 and field_type in ('IntProperty','FloatProperty') and size == 4:
                params[field] = struct.unpack_from('<i' if field_type=='IntProperty' else '<f', b, pos+25)[0]
        if params:
            rows.append(dict(export=row['export'], className=row['class'], label=row.get('ownerLabel',row['name']), properties=params))
    return rows


def name_table(raw):
    if raw[:4] != b'\xc1\x83\x2a\x9e':
        raise ValueError('Not a UE package')
    ver = u32(raw, 4)
    if ver == -9:
        return package_names(raw)[0]
    if ver != -8:
        raise ValueError('Other package version')
    _, head = string(raw, 32 + 20*u32(raw,24))
    count, pos = struct.unpack_from('<ii', raw, head+4)
    names = []
    for _ in range(count):
        value, pos = string(raw, pos)
        names.append(value)
        pos += 4
    return names


def extract_sky(paths, entities):
    nodes = [row for row in entities if row['class'] in ('Ultra_Dynamic_Sky_C','Ultra_Dynamic_Weather_C')]
    if sorted(row['class'] for row in nodes) != ['Ultra_Dynamic_Sky_C','Ultra_Dynamic_Weather_C']:
        raise ValueError('Different sky/weather routing')
    children = [r for r in entities if r['outer'] in {row['export'] for row in nodes}]
    source = load(paths['bridge']).decode('utf-8-sig')
    lines = [ln.strip() for ln in source.splitlines() if 'UDSBridge' in ln or 'IsMainGodSpaceMap(' in ln]
    if not lines:
        raise ValueError('No approved weather bridge')
    output('weather-routing.json', dict(owners=nodes, components=children, bridge=lines))
    for kind in ('weather','sky'):
        raw = load(paths[kind])
        names = name_table(raw)
        routing = sorted(set(n for n in names if n.startswith('/Game/') or n.startswith('/Script/')))
        output(kind+'-bindings.json', dict(sha256=digest(raw), references=routing, queries=[n for n in names if 'Query Project Settings' in n]))
        if kind != 'sky':
            continue
        # Compare GUID pairs against the historical editor graph. This is not runtime evidence.
        guids = [struct.pack('<4I', *(int(h[x:x+8],16) for x in range(0,32,8))) for h in recipe['pins']]
        refs = []
        for guid, partner in (guids, guids[::-1]):
            pairs = []
            for m in re.finditer(re.escape(guid), raw):
                off = m.start()
                if raw[off+20:off+36] != guid or off+180 > len(raw):
                    continue
                pin = fname(raw, off+36, names)
                partner_pos = off+164
                if raw[partner_pos:partner_pos+16] == partner and u32(raw,partner_pos-12)==1:
                    pairs.append(dict(pin=pin, owner=u32(raw,off-4), peer=u32(raw,partner_pos-4),
                                      memberOffset=off, referenceOffset=partner_pos))
            refs.append(pairs)
        reciprocal = bool(all(len(g)==1 for g in refs) and refs[0][0]['owner']==refs[1][0]['peer']
                          and refs[0][0]['peer']==refs[1][0]['owner'])
        output('prompt-graph.json', dict(originalPins=recipe['pins'], observations=refs,
              reciprocal=reciprocal, promptInGameOrEditorTested=False, editorActivationAllowed=False))


def rebuild():
    routes = recipe['routes']
    summaries = {}
    for name in routes['maps']:
        raw = load(name)
        scene = parse(raw, 'SITE')
        records = scene['entities']
        props = components(raw, scene)
        stem = Path(name).stem
        ids = {row['export'] for row in records}
        if len(ids) != len(records) or not ids:
            raise ValueError(name)
        summaries[stem] = dict(sha256=scene['mapHash'], exports=len(ids), meshPackages=len(scene['meshUsers']),
                               imports=len(scene['imports']), properties=len(props),
                               instanceCount=sum(len(row.get('localInstanceMatrices',[])) for row in records))
        if recipe['branch']=='SKY':
            extract_sky(routes, records)
            continue
        if recipe['branch']=='BAY':
            accepted = decode(routes['release'])
            if scene['mapHash'] != accepted['sha256']:
                raise ValueError('Apartment map differs from R29')
            partition = {}
            for path, (kind, use, expected) in accepted['packages'].items():
                group = path.split('/')[3]
                partition.setdefault(group, []).append(dict(path=path, type=kind, role=use, sha256=expected,
                                                             users=scene['meshUsers'].get(path,[])))
            output('apartment-layers.json', dict(edition=accepted['release'], bySource=partition))
        if recipe['branch']=='PLAZA':
            default_map = next(x for x in load(routes['config']).decode('utf-8-sig').splitlines() if x.startswith('GameDefaultMap='))
            if default_map.split('=',1)[1] != '/Game/GameMaps/DayNight_Lighting':
                raise ValueError('Different current hub')
            groups = [r for r in records if 'localInstanceMatrices' in r]
            paving = [r for r in records if 'Paving' in r.get('label','')]
            summaries[stem].update(pavingLabels=len(paving), instanceGroups=len(groups))
            output('plaza-placement.json', dict(paving=paving, instanceGroups=groups, entry=default_map))
        output(stem+'.layout.json', scene)
        output(stem+'.components.json', props)
    if recipe['branch']=='OFFICE':
        bank = decode(routes['bank'])
        source = decode(routes['catalog'])
        if bank['contract_sha1'] != source['facility_flow']['layout_bank']['contract_sha1']:
            raise ValueError('Mismatched authoring catalog and layout bank')
        keys = ['MedicalDoctorOffice','FacilityReceptionHall','FacilityTransit']
        lights = {part['id']:dict(lights=part['lights'], revision=part.get('revision'), partCount=len(part['parts']))
                  for part in source['modules'] if part['id'] in keys}
        if len(lights) != len(keys):
            raise ValueError('Different set of lighting modules')
        placements = {key:[{field:row[field] for field in ('module','origin','yaw','scale','route') if field in row}
                            for row in entry['pieces'] if row['module'] in lights] for key,entry in bank['entries'].items()}
        output('office-light-sources.json', dict(modules=lights, contract=bank['contract_sha1']))
        output('office-placements.json', placements)
        summaries['authoring'] = dict(placements=sum(len(items) for items in placements.values()),
                                      layouts=len(placements), lights={key:len(row['lights']) for key,row in lights.items()})
    output('recovery.json', summaries)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--project', type=Path)
    parser.add_argument('--content', type=Path)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    recipe = json.loads((here/'index.json').read_bytes())
    project = args.project.absolute() if args.project else here.parents[3]
    content = args.content.absolute() if args.content else (project/'Content').resolve()
    roots = {'Project':project,'Content':content}
    out = args.output.absolute()
    if any(folder != folder.resolve() for folder in (*roots.values(), out)) or out.is_relative_to(content) or '..' in out.parts:
        raise ValueError('Use real source roots and a fresh offline folder outside Content')
    for module in recipe['readers']:
        load(module)
        sys.path.insert(0, str((project / module.split('/',1)[1]).parent))
    from formats import package_names, u32, string, fname
    from scene_layout import parse
    out.mkdir(exist_ok=False, parents=True)
    rebuild()
