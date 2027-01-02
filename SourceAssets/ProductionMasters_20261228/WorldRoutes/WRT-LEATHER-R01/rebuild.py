"""Recover original, independently writable JSON bytes from the active production inputs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import zlib

HERE = Path(__file__).resolve().parent
CHUNK = 1 << 20


def plain(p):
    if not p.is_absolute() or '..' in p.parts or p.resolve() != p:
        raise ValueError(p)
    for part in (p, *p.parents):
        if part.exists() and getattr(part.lstat(), 'st_file_attributes', 0) & 1024:
            raise ValueError('Refuse redirected path: ' + str(part))


def independent(file):
    plain(file)
    s = file.lstat()
    if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1:
        raise ValueError('Expected one regular, unshared file: ' + str(file))
    return int(s.st_dev), int(s.st_ino)


def copy_entry(stream, rec, target):
    digest = hashlib.sha256()
    remaining = rec['bytes']
    with target.open('xb') as out:
        while remaining:
            block = stream.read(min(CHUNK, remaining))
            if not block:
                raise ValueError('Truncated input: ' + rec['relative'])
            # Preserve the original encoding, numeric precision, whitespace and byte order.
            restored = zlib.decompress(zlib.compress(block, level=1))
            digest.update(restored)
            out.write(restored)
            remaining -= len(block)
    if digest.hexdigest() != rec['sha256']:
        raise ValueError('Input identity mismatch: ' + rec['relative'])
    with target.open('rb') as out:
        if hashlib.file_digest(out, 'sha256').hexdigest() != rec['sha256']:
            raise IOError('Output identity mismatch: ' + str(target))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='New physical folder for independent files')
    parser.add_argument('--stream', action='store_true', help='Read pinned inputs in manifest order from stdin')
    parser.add_argument('--project', type=Path, help='Root containing SourceAssets (defaults to this project)')
    args = parser.parse_args()
    if args.stream and args.project:
        parser.error('Use one source only')
    idx = json.loads((HERE / 'index.json').read_bytes())
    output = args.output.absolute()
    plain(output)
    if any(s.casefold() in {'content', 'plugins', 'sourceassets', '.git', 'trash'} for s in output.parts):
        raise ValueError('Select a fresh work folder outside production paths.')
    output.mkdir(parents=True, exist_ok=False)
    seen = set()
    paths = set()
    for rec in idx['members']:
        name = Path(rec['relative'])
        target = output / name
        if name.is_absolute() or '..' in name.parts or name.parts[0] != 'SourceAssets' or name.suffix.casefold() != '.json':
            raise ValueError(name)
        if not target.is_relative_to(output) or str(name).casefold() in paths:
            raise ValueError(name)
        paths.add(str(name).casefold())
        plain(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        if args.stream:
            copy_entry(sys.stdin.buffer, rec, target)
        else:
            project = args.project.absolute() if args.project else HERE.parents[3]
            original = project / name
            independent(original)
            if original.stat().st_size != rec['bytes']:
                raise ValueError('Source length changed: ' + str(original))
            with original.open('rb') as stream:
                copy_entry(stream, rec, target)
                if stream.read(1):
                    raise ValueError('Source changed during recovery: ' + str(original))
        ident = independent(target)
        if ident in seen or not os.access(target, os.W_OK):
            raise IOError('Independent output required: ' + str(target))
        seen.add(ident)
    if len(seen) != idx['count'] or (args.stream and sys.stdin.buffer.read(1)):
        raise ValueError('Check input set')
    print(idx['id'], 'reconstructed', len(seen), 'files')


if __name__ == '__main__':
    main()
