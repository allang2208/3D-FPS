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
    def json_data(name):
        return load(inputs['FData/Content/ColdSteelData/'+name+'.json'])
    items = json_data('items')
    check(not set(items).intersection(idx['legacy']), 'Gameplay version changed')
    code = [inputs[x].read_text(encoding='utf-8-sig') for x in idx['readers']]
    def mesh(package):
        key = 'FData/Content/'+package.split('.')[0][6:]+'.uasset'
        check(key in inputs, key)
        return {'package':package, 'sha256':idx['inputs'][key]}
    if idx['branch']=='spade':
        tools = json_data('production_tools')
        options = json_data('tool-gunsmith')['weapons']
        check('tool_shovel' not in tools and all(row['id'] != 'tool_shovel' for row in options), 'Tool inventory changed')
        check(all(all('TEXT("'+token+'")' in source for token in idx['legacy'])for source in code), 'Save compatibility changed')
        write(output/'retired-items.json',dict(retired=idx['legacy'],readers=idx['readers']))
        write(output/'tools.json',[dict(id=key, tool=tool, packages=[mesh(tool[x])for x in ('tool_mesh','tool_viewmodel')if x in tool]) for key,tool in tools.items()])
        # Extract private copies of the *current* axe and pickaxe icons only.
        for key in idx['icons']:
            shutil.copyfile(inputs[key],output/inputs[key].name)
    else:
        recipes = json_data('campfire-recipes')['recipes']
        movements = json_data('potion_use_motion')
        current = []
        check(len(recipes)==6, 'Expected six cooking paths')
        for row in recipes:
            view = row['presentation']
            key = view['motionProfile']
            check(row['input']['item'] in items and row['output']['item'] in items, row['id'])
            current.append(dict(recipe=row, motion=movements[key], raw=mesh(view['rawMesh']), cooked=mesh(view['cookedMesh'])))
        updates = {}
        for name in idx['legacy']:
            canonical = name.split('_')[0]+'_meat_chunk'
            check(canonical in items and all(name in source and canonical in source for source in code), name)
            updates[name] = canonical
        for old in ('roast_venison','roast_fox_meat','roast_boar_meat'):
            check(old in code[2] and 'roast_meat_chunk' in code[2], old)
            updates[old]='roast_meat_chunk'
        write(output/'current-cooking.json',current)
        write(output/'item-migration.json',updates)

if __name__=='__main__':
    export()
