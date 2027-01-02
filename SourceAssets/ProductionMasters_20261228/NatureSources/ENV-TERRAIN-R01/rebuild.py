"""Build the pinned landscape inputs offline, without touching a UE package."""
from pathlib import Path
from collections import Counter
import argparse
import hashlib
import io
import json
import struct
import sys
import zipfile
import zlib


def digest(b):
    return hashlib.sha256(b).hexdigest()


def assemble(idx, fetch, output=None):
    report = dict(points={}, heights={}, rebuilt={}, canopy={}, grass={}, files=0)
    for key, info in idx['files'].items():
        raw = fetch(key)
        if digest(raw) != info['sha256']:
            raise ValueError('Source version changed: ' + key)
        name = Path(key).name
        section = info['section']
        # Split the exact original lanes, including float bits, without any resampling.
        if name in ('planting.bin', 'ForestStrip-R2.bin'):
            if len(raw) % 20:
                raise ValueError(key)
            lanes = [zlib.compress(raw[i::20], 1) for i in range(20)]
            data = bytearray(len(raw))
            for i, lane in enumerate(lanes):
                data[i::20] = zlib.decompress(lane)
            slots = Counter(p[-1] for p in struct.iter_unpack('<ffffi', data))
            dest = report['canopy'] if name.startswith('Forest') else report['points']
            dest[section] = dict(count=sum(slots.values()), bySlot=slots)
        elif name == 'region.i16':
            if len(raw) != 1025 * 1025 * 2:
                raise ValueError(key)
            # Encode row differences and restore each signed elevation as 16 raw bits.
            data = bytearray()
            for off in range(0, len(raw), 2050):
                heights = struct.unpack_from('<1025H', raw, off)
                deltas = [heights[0]] + [b - a for a, b in zip(heights, heights[1:])]
                total = 0
                for delta in deltas:
                    total = (total + delta) & 65535
                    data.extend(struct.pack('<H', total))
            report['heights'][key] = dict(width=1025, height=1025)
        elif name == 'plains_grass.u8':
            data = zlib.decompress(zlib.compress(raw))
            report['grass'][key] = dict(length=len(data), nonzero=len(data)-data.count(0))
        else:
            data = raw
        if digest(data) != info['sha256']:
            raise ValueError('Reconstruction mismatch: ' + key)
        if output:
            out = output / key
            if '..' in Path(key).parts or not out.is_relative_to(output) or out.resolve() != out:
                raise ValueError(key)
            out.parent.mkdir(exist_ok=True, parents=True)
            with out.open('xb') as stream:
                stream.write(data)
            if digest(out.read_bytes()) != info['sha256']:
                raise IOError(out)
        report['rebuilt'][key] = digest(data)
        report['files'] += 1
    if len(report['points']) != 4:
        raise ValueError('Missing theme')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path)
    parser.add_argument('--fdata', type=Path)
    parser.add_argument('--output', type=Path, help='New empty folder outside the project')
    parser.add_argument('--offline', action='store_true', help='Read isolated source bundle on stdin')
    args = parser.parse_args()
    if args.offline:
        with zipfile.ZipFile(io.BytesIO(sys.stdin.buffer.read())) as z:
            result = assemble(json.loads(z.read('index.json')), z.read)
    else:
        here = Path(__file__).resolve()
        idx = json.loads(here.with_name('index.json').read_bytes())
        project = args.project or here.parents[4]
        roots = {'Project': project, 'FData': args.fdata or (project / 'Content').resolve().parent}
        output = None
        if args.output:
            output = args.output.absolute()
            if output.resolve() != output or any(output.is_relative_to(p.resolve()) for p in roots.values()):
                raise ValueError('Select a new offline directory')
            output.mkdir(exist_ok=False)
        def fetch(key):
            top, relative = key.split('/', 1)
            p = roots[top] / relative
            if '..' in p.parts or not p.is_relative_to(roots[top]) or p.resolve() != p:
                raise ValueError(p)
            return p.read_bytes()
        result = assemble(idx, fetch, output)
    print(json.dumps(result))


if __name__ == '__main__':
    main()
