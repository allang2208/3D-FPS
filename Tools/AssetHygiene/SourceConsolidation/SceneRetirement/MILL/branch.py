"""Build either outpost's current publication set from formal game packages.

The recipe is a list of release keys, not a reference to the old Release tree.
The package index, two-state building graph, and layout tables are produced
offline.  The result is for authoring and recovery, not an automatic UE import.
"""
from pathlib import Path
import hashlib
import json
import math
import os
import struct
import subprocess
import sys
import zipfile
from collections import Counter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
CONTENT = Path(os.environ.get('FPSGAME_DATA_ROOT', 'F:/FPSGAMEData')).absolute() / 'Content'
THEMES = 'SourceAssets/HillsForestPathThemes/'
CAMPS = {
    'MILL': ('LumberMill', 'L_ForestLumberMill', 243),
    'QUARRY': ('Quarry', 'L_ForestQuarry', 161),
}
INDEX = 'Index/catalog.json'
BUNDLE = 'Publication.zip'


def need(ok, message):
    if not ok:
        raise ValueError(message)


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf8')


def store(path, value):
    with path.open('xb') as out:
        out.write(encoded(value))


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def source_path(group, key):
    parts = Path(key).parts
    need('..' not in parts and Path(key).as_posix() == key and not Path(key).drive, key)
    if key.startswith('Content/'):
        allowed = [CAMPS[group][0]]
        if group == 'MILL':
            allowed += ['Reference', 'Themes', 'Ecology', 'WoodlandDressing']
        zone = 'Content/ForestPathStudy/VillageRegion/'
        need(any(key.startswith(zone + k + '/') for k in allowed)
             or (group == 'MILL' and key == 'Content/GameMaps/L_ForestPathVillage.umap'), key)
        physical = CONTENT / key[8:]
    else:
        need(group == 'MILL' and key.startswith(THEMES), key)
        # This registered project source is one junction. Resolve only its
        # declared target and do not admit any nested redirect.
        local = ROOT / THEMES
        theme_root = CONTENT.parent / 'ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/LandscapeThemes-R31'
        need(local.resolve(strict=True) == theme_root, local)
        physical = theme_root / key[len(THEMES):]
    need(physical.resolve(strict=True) == physical and physical.is_file(), physical)
    return physical


def package_info(blob, key):
    """Decode the local UE5.8 package summary, FName table, and object imports.

    A numbered FName stores its numeric suffix separately. Looking for text only
    would silently drop many of the log piles, tools and quarry stone props.
    """
    def i(at):
        return struct.unpack_from('<i', blob, at)[0]

    def string(at):
        n = i(at)
        at += 4
        size = n if n >= 0 else -2*n
        need(0 <= size <= min(262144, header-at), (key, 'string bounds', at, n))
        s = blob[at:at+size].decode('latin1' if n >= 0 else 'utf-16-le')
        return s.rstrip('\0'), at + size

    need(blob[:4] == b'\xc1\x83\x2a\x9e' and i(4) == -9 and i(16) == 1018, ('UE format', key))
    header = i(44)
    need(64 < header <= len(blob) and 0 <= i(48) <= 2048, ('summary', key))
    package, at = string(52 + i(48)*20)
    need(package == '/Game/' + Path(key[8:]).with_suffix('').as_posix(), (key, package))
    count, start = i(at+4), i(at+8)
    need(0 < count < 2000000 and 0 < start < header, ('names', key))
    names = []
    for _ in range(count):
        text, start = string(start)
        names.append(text)
        start += 4
    _, origin = string(at + 20)
    exported, dst, imported, src = struct.unpack_from('<4i', blob, origin + 8)
    need(0 < src < dst <= header and src + imported * 40 == dst and exported > 0, ('import map', key))

    def fname(offset):
        idx, suffix = i(offset), i(offset + 4)
        need(0 <= idx < count and suffix >= 0, ('bad name', key))
        return names[idx] + ('_'+str(suffix-1) if suffix else '')

    deps = []
    for pos in range(src, dst, 40):
        if fname(pos + 8) != 'Package':
            continue
        target = fname(pos + 20)
        if target.startswith('/Game/') and target != package:
            deps.append(target)
    return dict(package=package, names=count, exports=exported, imports=sorted(set(deps)),
                map=key.endswith('.umap'), name_paths=sorted(t for t in names if t.startswith('/Game/')) if key.endswith('.umap') else [])


def layout(theme_name, files, packages):
    folder = THEMES + theme_name + '/'
    cfg = json.loads(files[folder + 'theme.json'])
    need(cfg['id'] == theme_name and cfg['graph'] in packages, theme_name)
    refs = files[folder + 'reference-meshes.txt'].decode('utf-8-sig').splitlines()
    need(all(s.startswith('/Game/') for s in refs), theme_name)
    cells = {}
    tables = {}
    for basename, fmt in [('planting.bin', '<4fi'), ('harvest-trees.f32', '<3f')]:
        if basename == 'harvest-trees.f32' and theme_name != 'HillsLandscape':
            continue
        raw = files[folder + basename]
        record = struct.Struct(fmt)
        n, tail = divmod(len(raw), record.size)
        need(n > 0 and tail == 0, (theme_name, basename))
        # Store a spatial index per original record, preserving exact coordinates,
        # source order and mesh keys (the latter are not palette line numbers).
        by_cell = {}
        histogram = Counter()
        for index, vals in enumerate(record.iter_unpack(raw)):
            need(all(math.isfinite(v) for v in vals), ('nonfinite', theme_name, basename))
            where = (math.floor(vals[0]/10000), math.floor(vals[1]/10000))
            by_cell.setdefault(where, []).append(index)
            if basename == 'planting.bin':
                histogram[vals[-1]] += 1
        data = bytearray()
        for (x, y), ids in sorted(by_cell.items()):
            data.extend(struct.pack('<iiI', x, y, len(ids)))
            for idx in ids:
                data.extend(struct.pack('<I', idx))
                data.extend(raw[idx*record.size:(idx+1)*record.size])
        # Reconstruct the exact production stream using only the generated cells.
        u = 0
        restored = bytearray(len(raw))
        visited = bytearray(n)
        for _ in by_cell:
            x, y, length = struct.unpack_from('<iiI', data, u)
            u += 12
            for _ in range(length):
                idx = struct.unpack_from('<I', data, u)[0]
                u += 4
                need(idx < n and not visited[idx], (theme_name, idx))
                visited[idx] = 1
                restored[idx*record.size:(idx+1)*record.size] = data[u:u+record.size]
                u += record.size
        need(all(visited) and u == len(data) and raw == restored, theme_name)
        name = 'Index/' + theme_name + '/' + basename + '.cells'
        cells[name] = bytes(data)
        tables[basename] = dict(count=n, stride=record.size, tiles=len(by_cell), cells=name,
                                sha256=digest(data), source=digest(restored),
                                keys={str(k):v for k,v in histogram.items()})
    reports = dict(graph=cfg['graph'], component=cfg['component'], palette=refs,
                   declared_points=cfg.get('points'), tables=tables)
    if theme_name == 'RoadLandscape':
        spans = json.loads(files[folder + 'fence-spans.json'])
        records = []
        for s in spans:
            x0, y0 = s['p0_cm']
            x1, y1 = s['p1_cm']
            width = math.hypot(x1-x0, y1-y0)
            need(width > 0 and s['scale'] > 0, s)
            records.append(dict(mesh=s['mesh'], center_cm=[(x0+x1)*0.5, (y0+y1)*0.5],
                                length_cm=width, angle_radians=math.atan2(y1-y0, x1-x0), scale=s['scale']))
        reports['fences'] = records
        reports['historical_dressing'] = json.loads(files[folder + 'dressing-r49.json'])
    return reports, cells


def assemble(recipe, fetch, emit):
    g = recipe['branch']
    site, map_id, expected = CAMPS[g]
    parent = 'ForestPathStudy/VillageRegion/' + site
    need(parent == recipe['root'] and len(recipe['covered']) == expected, g)
    keys = sorted(list(recipe['covered']) + recipe['expanded'])
    need(len(keys) == len(set(keys)), g)
    packages = {}
    contents = {}
    themes = {}
    for key in keys:
        raw = fetch(key)
        legacy = recipe['covered'].get(key)
        current = digest(raw)
        row = dict(sha256=current, bytes=len(raw),
                   disposition=('same' if current == legacy else 'superseded') if legacy else 'current-addition')
        if legacy:
            row['original_snapshot'] = legacy
        if key.startswith('Content/'):
            tag = package_info(raw, key)
            package = tag['package']
            need(package not in packages, package)
            packages[package] = tag
            row['package'] = package
        else:
            themes[key] = raw
        contents[key] = row
        emit(key, raw)
        del raw
    prefix = '/Game/' + parent + '/'
    level = prefix + map_id
    need(level in packages and packages[level]['map'], level)
    refs = set(packages[level]['imports'])
    pairs, rubble = {}, []
    for name in sorted(packages):
        if name.startswith(prefix + 'Ruined/'):
            need(name in refs, ('ruin not in level', name))
            if name.endswith('_Ruined'):
                original = name.replace('/Ruined/', '/Arch/').removesuffix('_Ruined')
                need(original in packages and original in refs, ('counterpart', original))
                pairs[original] = name
            else:
                need('RubblePile' in name, ('unknown ruin', name))
                rubble.append(name)
    need(len(pairs) == 6 and len(rubble) == 2, (site, pairs, rubble))
    # Record only hard package imports as edges. Name-table links (e.g. the
    # streamed level in the main world) are recorded separately.
    external = set()
    graph = {}
    for package, tag in packages.items():
        outside = [x for x in tag['imports'] if x not in packages]
        need(not any(x.startswith(prefix) for x in outside), (package, outside))
        external.update(outside)
        graph[package] = dict(exports=tag['exports'], names=tag['names'], kind='map' if tag['map'] else 'asset',
                              local=[x for x in tag['imports'] if x in packages], other=outside)
    links = dict(level=level, intact_to_ruin=pairs, rubble_only=rubble,
                 level_architecture=sorted(k for k in refs if k.startswith(prefix+'Arch/')))
    if g == 'MILL':
        main = '/Game/GameMaps/L_ForestPathVillage'
        need(main in packages and level in packages[main]['name_paths'], ('streaming link', main))
        links['world'] = main
        links['assignment'] = 'World name table and separate level, not a hard import'
        links['themes'] = {}
        for key in ('HillsLandscape', 'RoadLandscape'):
            table, cells = layout(key, themes, packages)
            need(table['graph'] in packages[main]['imports'], ('missing graph', key))
            links['themes'][key] = table
            for label, payload in cells.items():
                emit(label, payload)
    else:
        links['assignment'] = 'Published quarry level only. Shared world and external references remain in the project.'
    report = dict(format=1, branch=g, basis=recipe['baseline'], files=contents,
                  disposition=dict(Counter(v['disposition'] for v in contents.values())),
                  site=links, packages=graph, project_references=sorted(external))
    emit(INDEX, encoded(report))
    return report


def guard(writable, readable):
    seen = set()
    def hook(event, args):
        if event in ('socket.connect', 'subprocess.Popen', 'os.system'):
            raise RuntimeError(event)
        if event != 'open' or not isinstance(args[0], (str, bytes, os.PathLike)):
            return
        p = Path(os.fsdecode(args[0])).resolve()
        if p in readable:
            seen.add(p)
            need(not (args[2] & (os.O_WRONLY | os.O_RDWR)), ('read-only', p))
        elif p not in writable and not p.is_relative_to(Path(sys.base_prefix)):
            raise PermissionError(p)
    sys.addaudithook(hook)
    return seen


def deploy(g, out, mode):
    recipe_path = HERE / (g + '.json')
    recipe = read(recipe_path)
    need(recipe['branch'] == g, g)
    target = out / BUNDLE
    if mode == '--build':
        inputs = {n:source_path(g, n) for n in list(recipe['covered']) + recipe['expanded']}
        seen = guard({target, out/'inputs.json', out/'build-reads.json'}, set(inputs.values()))
        def fetch(n):
            return inputs[n].read_bytes()
        with zipfile.ZipFile(target, 'x', allowZip64=True) as z:
            def emit(n, raw):
                entry = zipfile.ZipInfo(n, date_time=(1980,1,1,0,0,0))
                entry.compress_type = zipfile.ZIP_DEFLATED
                entry._compresslevel = 1
                entry.external_attr = 0o100644 << 16
                z.writestr(entry, raw)
            report = assemble(recipe, fetch, emit)
        need(seen == set(inputs.values()), 'missing formal input')
        store(out/'inputs.json', {inputs[n].as_posix():v['sha256'] for n,v in report['files'].items()})
        store(out/'build-reads.json', dict(recipe=recipe_path.as_posix(), reads=sorted(p.as_posix() for p in seen)))
    elif mode == '--read':
        seen = guard({out/'result.json', out/'readback.json'}, {target})
        with zipfile.ZipFile(target, 'r') as z:
            names = set()
            def fetch(n):
                names.add(n)
                return z.read(n)
            def emit(n, raw):
                if n.startswith('Index/'):
                    need(fetch(n) == raw, ('archive differs', n))
            report = assemble(recipe, fetch, emit)
            need(names == set(z.namelist()) and len(names) == len(z.infolist()), 'membership')
        need(seen == {target}, 'unexpected source during readback')
        report['bundle_sha256'] = sha(target)
        report['bundle_bytes'] = target.stat().st_size
        report['recipe_sha256'] = digest(encoded(recipe))
        store(out/'result.json', report)
        store(out/'readback.json', dict(reads=[target.as_posix()], members=len(names)))
    else:
        raise ValueError(mode)


def main():
    g, folder, *internal = sys.argv[1:]
    d = Path(folder)
    need(g in CAMPS and d.is_absolute() and d == d.resolve() and d.is_relative_to(ROOT/'Work'), folder)
    if internal:
        need(len(internal) == 1 and d.is_dir(), folder)
        deploy(g, d, internal[0])
        return
    need(not d.exists() or (d.is_dir() and not any(d.iterdir())), 'choose an empty Work folder')
    d.mkdir(parents=True, exist_ok=True)
    for stage in ('--build', '--read'):
        subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', str(HERE/'branch.py'), g, str(d), stage],
                       cwd=d, env={**os.environ, 'TMP':str(d), 'TEMP':str(d)}, check=True)
    src = read(d/'inputs.json')
    result = read(d/'result.json')
    need(len(src) == len(result['files']), g)
    for n,item in result['files'].items():
        p = source_path(g,n)
        need(sha(p) == item['sha256'] == src[p.as_posix()], ('changed input', n))
    print(g, len(src), result['disposition'], len(result['site']['intact_to_ruin']), result['bundle_sha256'], flush=True)


if __name__ == '__main__':
    main()
