"""Re-read an independent stone volume, optionally recover its exact members to a new folder."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_archive(archive, out=None):
    if out:
        if out.exists() or out.is_symlink() or out.resolve() != out.absolute():
            raise ValueError('Choose a new, direct recovery directory')
        out.mkdir()
    with zipfile.ZipFile(archive) as z:
        index = json.loads(z.read('manifest.json'))
        names = {'manifest.json'} | {'chunks/'+c for rec in index['rows'] for c in rec['parts']}
        if set(z.namelist()) != names or len(z.namelist()) != len(names):
            raise ValueError('archive member set')
        keys = set()
        for rec in index['rows']:
            key = rec['key']
            rel = Path(key)
            if key.casefold() in keys or rel.anchor or '..' in rel.parts or ':' in key:
                raise ValueError(key)
            keys.add(key.casefold())
            buf = bytearray()
            for part in rec['parts']:
                data = z.read('chunks/'+part)
                if sha(data) != part:
                    raise ValueError(part)
                buf.extend(data)
            if len(buf) != rec['bytes'] or sha(buf) != rec['sha256']:
                raise ValueError(key)
            if out:
                path = out/rel
                path.parent.mkdir(parents=True, exist_ok=True)
                if not path.resolve().is_relative_to(out.resolve()):
                    raise ValueError(path)
                with path.open('xb') as stream:
                    stream.write(buf)
        return index


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('archive', type=Path)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    print('Verified original files', len(check_archive(args.archive, args.out)['rows']))
