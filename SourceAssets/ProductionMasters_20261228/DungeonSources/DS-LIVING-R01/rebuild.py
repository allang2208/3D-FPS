"""Recreate one installation layer offline from its source plans and signed room inputs."""
from pathlib import Path
import argparse, hashlib, json, runpy, sys


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_file(root, relative):
    path = root / relative
    if path.resolve() != path or not path.is_relative_to(root) or '..' in path.parts:
        raise ValueError('Unexpected source path: ' + str(path))
    return path.read_bytes()


def generate():
    here = Path(__file__).resolve().parent
    src = here.parents[2]
    spec = json.loads(read_file(here, 'index.json'))
    root = src / spec['folder']
    if not root.is_relative_to(src) or root.name != spec['folder']:
        raise ValueError('Not a relative project source')
    for name, expected in spec['sources'].items():
        if digest(read_file(root, name)) != expected:
            raise ValueError('Review changed source first: ' + name)
    rooms = read_file(here, 'room-input.json')
    if digest(rooms) != spec['room_sha256']:
        raise ValueError('Input geometry or lighting context changed')
    context = json.loads(rooms)
    assembly = runpy.run_path(str(root / spec['assembler']))
    recipe = runpy.run_path(str(root / 'recipe.py'))
    result = assembly['assemble'](context)
    if set(result['modules']) != set(recipe['ROOMS']) or result['revision'] != recipe['REVISION']:
        raise ValueError('Wrong source route')
    # This miniature catalog contains just the source-layer fields needed to replay
    # changes, so it deliberately does not compute the full map's layout contract.
    layer, counts = recipe['apply'](context, result, lambda _: None)
    if counts != spec['counts']:
        raise ValueError(('Saved installation counts differ', counts))
    fingerprint = digest(canonical(result))
    if fingerprint != spec['approved_semantics']:
        raise ValueError('Regenerated installation differs: ' + fingerprint)
    return result, dict(layer=result['revision'], room_inputs=digest(rooms), installation=fingerprint,
                        placement=digest(canonical(layer['modules'])), counts=counts)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--emit', help='New subfolder name under project Work for the regenerated JSON')
    args = parser.parse_args()
    result, details = generate()
    if args.emit:
        import re
        if not re.fullmatch('[a-zA-Z0-9_-]{1,70}', args.emit):
            raise ValueError('Name a single, fresh Work subdirectory')
        root = Path(__file__).resolve().parents[4] / 'Work'
        if root.resolve() != root:
            raise ValueError('Work is redirected')
        out = root / args.emit
        out.mkdir(exist_ok=False)
        with (out / 'install-plan.json').open('x', encoding='utf-8', newline='') as output:
            json.dump(result, output, indent=1, ensure_ascii=False)
    print(json.dumps(details, ensure_ascii=False, indent=2))
