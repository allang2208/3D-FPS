"""Export only into a new, private directory. Needs Python 3.11+."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent

def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def load(path):
    return json.loads(path.read_bytes())

def check(value, message):
    if not value:
        raise ValueError(message)

def write(path, obj):
    with path.open('x', encoding='utf8', newline='\n') as stream:
        json.dump(obj, stream, sort_keys=True, ensure_ascii=False, indent=2)
        stream.write('\n')

def export():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--project', type=Path)
    parser.add_argument('--data', type=Path)
    args = parser.parse_args()
    idx = load(HERE/'index.json')
    base = args.project.resolve() if args.project else HERE.parents[3]
    data = args.data.resolve() if args.data else (base/'Content').resolve().parent
    output = Path(os.path.abspath(args.destination))
    check(output == output.resolve() and not output.exists(), 'Choose an unused physical directory')
    check(not any(output.is_relative_to(p) for p in (data/'Content', base/'SourceAssets', base/'Source', base/'Tools')), output)
    def entry(key):
        role, name = key.split('/', 1)
        parent = {'Project':base,'FData':data}[role]
        path = parent / name
        check(path.resolve() == path and path.is_relative_to(parent), key)
        check('..' not in path.parts and path.is_file() and digest(path)==idx['inputs'][key], key)
        return path
    inputs = {name:entry(name) for name in idx['inputs']}
    output.mkdir()
    build(idx, inputs, output)
    print(idx['id'], '->', str(output))

def build(idx, inputs, output):
    current = load(inputs['FData/Content/ColdSteelData/player_body.json'])
    routes = {'jason':current['clips'], 'kaitlin':current['body_variants']['kaitlin']['clips']}
    results = []
    for unit in idx['actions']:
        name = unit['input']
        source = inputs[name]
        body = unit['body']
        proof = load(inputs[unit['proof']])
        row = proof['bodies'][body]
        check(proof['complete'] and row['source_sha256'] == idx['inputs'][name], name)
        action = load(source)
        check(len(action['names']) == len(action['parents']) and action['clips'], name)
        track_summary = {role:len(clip['frames']) for role, clip in action['clips'].items()}
        check(all(n > 0 for n in track_summary.values()), name)
        copied = output / name.split('/', 1)[1]
        copied.parent.mkdir(parents=True, exist_ok=True)
        with source.open('rb') as src, copied.open('xb') as dst:
            shutil.copyfileobj(src, dst)
        check(digest(copied) == row['source_sha256'] and not copied.samefile(source), name)
        original = row['clips']
        live = {key:pkg for key,pkg in original.items() if routes[body].get(key) == pkg}
        check(live == unit['live'], name)
        results.append(dict(action=name, body=body, sourceSHA256=row['source_sha256'],
                            tracks=track_summary, bones=len(action['names']), saved=original, active=live))
    check(len(results) == 64, 'Missing action variant')
    write(output/'clips.json', results)

if __name__=='__main__':
    export()
