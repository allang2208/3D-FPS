"""Read the StaffRelease edits from this directory; never write to the source checkout."""
from pathlib import Path
from hashlib import sha256
import argparse
import json

def norm(data):
    return data.decode("utf-8-sig").replace("\r\n", "\n")

def digest(text):
    return sha256(text.encode("utf8")).hexdigest()

def recover(step, source):
    if digest(source) == step['after']:
        return source
    if digest(source) != step['before']:
        raise ValueError("Source revision mismatch: " + step['path'])
    lines = source.splitlines(keepends=True)
    for at, old, new in reversed(step['edits']):
        if lines[at:at + len(old)] != old:
            raise ValueError("Old lines do not match: " + step['path'])
        lines[at:at + len(old)] = new
    output = ''.join(lines)
    if digest(output) != step['after']:
        raise ValueError("Unexpected output: " + step['path'])
    return output

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    root = args.baseline.resolve(strict=True)
    out = args.output.resolve()
    if out.exists() or out.is_relative_to(root):
        parser.error('Use a new output folder outside the input tree.')
    data = Path(__file__).resolve().parent
    steps = json.loads((data / 'changes.json').read_text(encoding='utf8'))
    produced = {}
    for step in steps:
        name = step['path']
        rel = Path(name)
        if rel.is_absolute() or '..' in rel.parts or rel.parts[0] not in ('Source', 'Tools'):
            raise ValueError('Bad input path')
        if step['kind'] == 'new':
            content = norm((data / 'new' / (name + '.in')).read_bytes())
            if digest(content) != step['after']:
                raise ValueError('Changed source ' + name)
        else:
            if name not in produced:
                produced[name] = norm((root / rel).read_bytes())
            content = recover(step, produced[name])
        produced[name] = content
    out.mkdir(parents=True)
    for name, content in produced.items():
        target = out / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content.encode('utf8'))
    print(len(produced), 'files reconstructed. Input checkout unchanged.')

if __name__ == '__main__':
    main()
