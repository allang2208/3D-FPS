"""Recover approved layout, geometry and lighting from pinned scene sources.
Python 3.11+, NumPy, UE 5.8 CPU codec. No import, compilation or editor.
Run from the project root with the path of a new physical Work subdirectory.
"""
from pathlib import Path
import argparse
import hashlib
import json
import re
import sys

here = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('output', type=Path)
parser.add_argument('--project', type=Path, default=here.parents[3])
args = parser.parse_args()
project = args.project.absolute()
content = (project / 'Content').resolve()
dest = args.output.absolute()
if project.resolve()!=project or dest.resolve()!=dest or '..' in dest.parts or not dest.is_relative_to(project/'Work') or dest.is_relative_to(content):
    raise ValueError('Use a fresh, physical project Work folder')
recipe = json.loads((here/'index.json').read_bytes())


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def safe(root, label):
    part = Path(label)
    target = root / part
    if part.is_absolute() or '..' in part.parts or target.resolve()!=target or not target.is_relative_to(root):
        raise ValueError(label)
    return target


def data(key):
    return json.loads(sources[key].read_bytes())


def save(key, value):
    blob = value if isinstance(value, bytes) else json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
    file = safe(dest, key)
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.open('xb') as out:
        out.write(blob)
    if file.read_bytes()!=blob:
        raise IOError(file)


def find_values(tree, identity):
    if isinstance(tree, list):
        for child in tree:
            yield from find_values(child, identity)
    elif isinstance(tree, dict):
        if tree.get('identity') == identity:
            yield tree
        for child in tree.values():
            yield from find_values(child, identity)


def station_placements(module):
    key = 'station_upper_platform'
    descriptors = {}
    for path in recipe['descriptors']:
        chests = list(find_values(data(path), key))
        if not chests:
            raise ValueError('No retained chest in '+path)
        descriptors[path] = chests
    live = next(item for item in module['props'] if item.get('identity')==key)
    if any(e['position']!=live['position'] for group in descriptors.values() for e in group):
        raise ValueError('Independent edits to placement')
    if live['role']!='station_ground_tunnel' or live['position']!=[2960,-780,0.5]:
        raise ValueError('Station chest has changed')
    fixtures = data(recipe['fixtures'])[module['id']]
    ids = sorted(x['id'] for x in fixtures)
    if ids != [module['id']+'.service.00',module['id']+'.service.01']:
        raise ValueError('Review door authoring branch')
    save('chest-and-doors.json',dict(saved=live, sources=descriptors, fixturePlacements=fixtures,
                                     walks=module['walk_mask']))
    summary['encounter'] = dict(descriptors=len(descriptors), sourcePlacements=sum(map(len,descriptors.values())),
                                identity=key, position=live['position'], serviceDoors=ids)


def facility():
    sys.path.insert(0, str(sources[recipe['compiler']].parent))
    import layouts
    if Path(layouts.__file__).resolve()!=sources[recipe['compiler']]:
        raise RuntimeError('Unexpected layout compiler')
    rebuild, catalog, instances = layouts.build({k:sources[v] for k,v in recipe['layers'].items()})
    mod = next(x for x in catalog['modules'] if x['id']==recipe['module'])
    sections = {name:[p['placement'] for p in layer['pieces'] if p['placement']['module']==mod['id']]
                for name,layer in instances.items()}
    if len(sections)!=120 or not all(sections.values()):
        raise ValueError('Recheck station variants')
    save('module.json', mod)
    save('placements.json', sections)
    save('layout-delta.json', rebuild)
    refs = sorted(set(re.findall(r'/Game/[a-zA-Z0-9_/]+',json.dumps(mod))))
    save('module-dependencies.json',refs)
    summary['production'] = dict(count=len(sections),placements=sum(map(len,sections.values())),
                                 lights=len(mod['lights']),parts=len(mod['parts']),links=len(refs),
                                 authored=rebuild['authorContract'],saved=rebuild['savedContract'])
    if mod['id']=='AbandonedTransitStation':
        station_placements(mod)
    else:
        lights={m['id']:m['lights'] for m in catalog['modules'] if m.get('lights')}
        save('generator-lights.json',lights)
        summary['production'].update(lightModules=len(lights),totalLights=sum(map(len,lights.values())))


sys.dont_write_bytecode = True
sources = {}
for name, expected in recipe['inputs'].items():
    src = safe(content,name[8:]) if name.startswith('Content/') else safe(project,name)
    if digest(src.read_bytes())!=expected:
        raise ValueError('Reconcile current version: '+name)
    sources[name] = src

sys.path.insert(0,str(sources[recipe['geometry']].parent))
import rebuild_scene as exchange
if Path(exchange.__file__).resolve()!=sources[recipe['geometry']]:
    raise RuntimeError('Unexpected scene reader')
dest.mkdir(parents=True,exist_ok=False)
summary={'id':recipe['id'],'maps':{},'gameplay':False}
for name in recipe['maps']:
    scene = exchange.exchange(sources[name].read_bytes(),name[8:],save)
    if not scene['entities']:
        raise ValueError('Empty scene '+name)
    summary['maps'][name]=scene
if recipe.get('module'):
    facility()
else:
    owned = sorted(item for item in scene['dependencies'] if item.split('/')[2]=='SceneTests'
                   and item.split('/')[3] in recipe['branches'])
    if owned!=recipe['owned']:
        raise ValueError('Direct package use changed')
    recovered=[]
    for package in owned:
        file=package[6:]+'.uasset'
        recovered.append(exchange.exchange(sources['Content/'+file].read_bytes(),file,save))
    save('packages.json',recovered)
    summary['packages']=len(recovered)
    summary['meshes']=sum(x['kind']=='mesh' for x in recovered)
    summary['groups']={group:sum(name.split('/')[3]==group for name in owned) for group in recipe['branches']}
save('recovery.json',summary)
