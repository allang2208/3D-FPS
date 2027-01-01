"""Audit existing QA files in read-only mode, or validate a new icon plan before signing."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import struct

from village_icons import bindings, digest, package, read, require


def pak_files(path, mount_root='../../../FPSGAME/Content/'):
    """Read the small plain full-directory index of the project's UE5.8 v12 interface pak."""
    length = path.stat().st_size
    with path.open('rb') as src:
        def block(pos, size):
            require(0 <= pos < length and 0 < size <= 64*1024*1024 and pos+size <= length,
                    'invalid interface pak range')
            src.seek(pos)
            result = src.read(size)
            require(len(result) == size, 'short interface pak read')
            return result

        def string(buf, i):
            size, = struct.unpack_from('<i', buf, i)
            n = size if size > 0 else -2*size
            require(n <= 16384 and i+4+n <= len(buf), 'invalid pak string')
            return buf[i+4:i+4+n].decode('utf-8' if size >= 0 else 'utf-16-le').rstrip('\0'), i+4+n

        tail = block(length-221, 221)
        magic, version, start, size = struct.unpack_from('<IIQQ', tail, 17)
        require(magic == 0x5A6F12E1 and version == 12 and tail[16] == 0,
                'expected plain UE5.8 version 12 interface pak')
        index = block(start, size)
        mount, i = string(index, 0)
        require(mount.casefold() == mount_root.casefold(), 'unexpected UI or catalog mount ' + mount)
        files, = struct.unpack_from('<i', index, i)
        i += 12  # count and path hash seed
        for kind in ('paths', 'directory'):
            present, = struct.unpack_from('<i', index, i)
            i += 4
            require(present in (0, 1), 'invalid index descriptor')
            if present:
                offset, amount = struct.unpack_from('<QQ', index, i)
                i += 36  # offset, size and FSHAHash
            if kind == 'directory':
                require(present, 'full directory index required for UFS coverage')
                table = block(offset, amount)
        buckets, = struct.unpack_from('<i', table, 0)
        require(0 < buckets <= 1000000 and 0 < files <= 1000000, 'invalid interface index size')
        result = set()
        i = 4
        for _ in range(buckets):
            directory, i = string(table, i)
            count, = struct.unpack_from('<i', table, i)
            i += 4
            require(0 <= count <= files, 'invalid directory count')
            for _ in range(count):
                leaf, i = string(table, i)
                entry, = struct.unpack_from('<i', table, i)
                i += 4
                # Negative indices encode uncompressed records. MIN_int32 is the deletion sentinel.
                if entry != -2147483648:
                    # Top-level files are indexed under "/" in the data pak.
                    relative = ('' if directory == '/' else directory) + leaf
                    result.add(relative.casefold())
        require(i == len(table), 'unrecognized interface directory data')
        return result


def coverage(release, slots, exports):
    win = release/'Windows'
    evidence = release/'Evidence'
    staged = {r.split('\t', 1)[0].replace('\\', '/').casefold()
              for r in read(win/'Manifest_UFSFiles_Win64.txt').splitlines()}
    referenced = {line.strip().casefold() for line in read(evidence/'ReferencedSet.txt').splitlines()}
    planned = {line[1:].casefold() for line in read(evidence/'plan.txt').splitlines() if line.startswith('+')}
    raw_index = pak_files(win/'FPSGAME/Content/Paks/pakchunk2-Windows.pak')
    rows = {}
    for raw in sorted(set(slots.values())):
        pkg = package(raw).casefold()
        prefix = 'fpsgame/content/' + raw.casefold()
        rows[raw] = dict(planned=pkg in planned, cooked=pkg in referenced,
                         stagedTexture=prefix.rsplit('.', 1)[0]+'.uasset' in staged,
                         ioStore=pkg + '.uasset' in exports,
                         stagedSource=prefix in staged, interfacePak=raw.casefold() in raw_index)
    return rows


def verify(release, spec, exports):
    slots = spec['slots']
    require(spec['schema'] == 1 and not spec['pending'], 'unfinished import plan')
    require({package(image) for image in slots.values()} == set(spec['packages']),
            'native packages differ from the widget bindings')
    rows = coverage(release, slots, exports)
    gaps = [(key, [field for field, ok in row.items() if not ok])
            for key, row in rows.items() if not all(row.values())]
    require(not gaps, 'unresolved images in the completed build: ' + str(gaps[:12]))
    print('Village UI:', len(slots), 'bindings,', len(rows), 'native textures and raw images')
    return dict(schema=1, counts=spec['counts'], slots=slots, images=len(rows), missing=[],
                scopeInputs=digest(release/'Evidence/inputs.json'))


def inspect_existing(release):
    # A player build predating the gate is diagnostic evidence, never an approved baseline.
    from verify_iostore_maps import entries
    root = Path(__file__).resolve().parents[4]
    slots = bindings(root)
    exports = {path.casefold() for toc in (release/'Windows/FPSGAME/Content/Paks').glob('*.utoc')
               for path, size in entries(toc) if size > 0}
    rows = coverage(release, slots, exports)
    log = release/'Windows/FPSGAME/Saved/Logs/FPSGAME.log'
    failures = set()
    if log.is_file():
        failures = {v.casefold() for v in re.findall(r"Failed to find object 'Texture2D (/Game/[^.']+)\.",
                    log.read_text(encoding='utf-8-sig', errors='replace'))}
    for raw, row in rows.items():
        row['sourceAsset'] = (root/'Content'/raw).with_suffix('.uasset').is_file()
        row['lookupFailedInLog'] = package(raw).casefold() in failures
    return dict(slots=slots, paths=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--inspect-existing', type=Path, required=True)
    print(json.dumps(inspect_existing(parser.parse_args().inspect_existing), indent=2))
