"""Read Unreal string paths that are not necessarily Asset Registry dependencies."""
from collections import defaultdict
from pathlib import Path
import re

ASCII = re.compile(rb'/game/[\w/-]+')
WIDE = re.compile(rb'/\x00g\x00a\x00m\x00e\x00/\x00(?:[\w/-]\x00)+')


def strings(path):
    # Leave room for a full object path across a block boundary, without decoding a
    # large PCG payload as a single string. False positives conservatively retain.
    tail = b''
    with path.open('rb') as f:
        for block in iter(lambda: f.read(4 * 1024**2), b''):
            data = tail + block.lower()
            for pattern,codec in ((ASCII,'ascii'), (WIDE,'utf-16le')):
                for match in pattern.finditer(data):
                    yield match[0].decode(codec)
            tail = data[-8192:]


def scan(content, packages, paths):
    refs = defaultdict(set)
    count = 0
    total = 0
    for owner in packages:
        if not owner.startswith('/Game/'):
            continue
        name = owner.rsplit('/',1)[-1].lower()
        external = owner.startswith(('/Game/__ExternalActors__/','/Game/__ExternalObjects__/'))
        if not external and not name.startswith(('bp_', 'abp_', 'bpc_', 'da_', 'dt_', 'pcg_', 'pal_', 'pda_', 'ls_', 'wbp_')):
            continue
        file = content/(owner[6:]+'.uasset')
        if not file.is_file():  # maps also scanned below
            continue
        count += 1
        total += file.stat().st_size
        for raw in strings(file):
            dest = paths.get(raw.lower())
            if dest and owner != dest:
                refs[dest].add(owner)
    for top in ('', 'ColdSteelData','WorldGeneration'):
        folder = content/top
        if not folder.is_dir():
            continue
        for path in folder.rglob('*' if top else '*.umap'):
            if top and path.suffix.lower() not in {'.bin','.ebs','.terrain','.dressing','.layout'}:
                continue
            if not path.is_file():
                continue
            owner = '/Game/'+path.relative_to(content).as_posix()
            count += 1
            total += path.stat().st_size
            for raw in strings(path):
                dest = paths.get(raw.lower())
                if dest and owner != dest+'.umap':
                    refs[dest].add(owner)
    return refs,count,total
