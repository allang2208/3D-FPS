"""Restore the licensed local Kaitlin input to a new isolated host. Does not launch UE."""
from pathlib import Path
import argparse
import json
import hashlib

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('new_host', type=Path)
    parser.add_argument('--library', type=Path, help='Offline mirror with paths relative to AuthorHost')
    opts = parser.parse_args()
    out = opts.new_host.absolute()
    if out.resolve()!=out or '..' in out.parts or any(p.lower() in ('content','plugins','trash') for p in out.parts):
        raise ValueError('Choose a fresh physical authoring directory')
    data = json.loads(Path(__file__).with_name('host.json').read_bytes())
    out.mkdir(parents=True, exist_ok=False)
    for item in data['files']:
        path = out / item['name']
        sources = [opts.library/item['name']] if opts.library else [Path(item[key]) for key in ['source','alternative'] if item.get(key)]
        if not path.is_relative_to(out) or path.resolve()!=path or '..' in path.parts:
            raise ValueError(path)
        for source in sources:
            if source.is_file() and source.stat().st_size==item['bytes']:
                blob = source.read_bytes()
                if hashlib.sha256(blob).hexdigest()==item['sha256']:
                    break
        else:
            raise FileNotFoundError('No matching approved input: '+item['name'])
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as f:
            f.write(blob)
        with path.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=item['sha256']:
                raise IOError(path)
    print(out / 'KaitlinAuthor.uproject')

if __name__ == '__main__':
    main()
