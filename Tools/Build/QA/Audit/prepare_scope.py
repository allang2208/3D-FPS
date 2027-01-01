"""Read-only asset inventory and fail-open, per-package QA cook planning (no UE imports)."""
import argparse
import bisect
import collections
import hashlib
import json
import os
from pathlib import Path
import re

PROJECT = Path(__file__).resolve().parents[4]
CONTENT = PROJECT / 'Content'
POLICY = PROJECT / 'Config/Packaging'
WEAR = '/Game/Characters/ModularOutfit20260924/'
PACK = '/Game/Characters/BackpackFit20261024/'
# Current and dynamic families stay intact, including the two active D:/ links.
PROTECTED = tuple(p.lower() for p in (
    PACK+'Carry20261226/', PACK+'Contact27/', PACK+'Hand27/', PACK+'InventoryFront20261025/',
    WEAR+'BeltAtelier20261216/Carry20261226/', WEAR+'BeltAtelier20261216/Contact27/',
    WEAR+'Wardrobe20261226/', WEAR+'MaleFaceCustomizer', WEAR+'FemaleFaceCustomizer',
    WEAR+'Bare', WEAR+'NativeSkin/', WEAR+'PriestessGuardSet20261222/Guard/',
))
GAME = re.compile(r'/(?:Game|CitySamplePCG)/[\w/-]+', re.I)
STEM = re.compile(r'\b(?:sk|sm|skm|a|da)_[\w-]+', re.I)
SUFFIXES = {'.cpp','.h','.hpp','.inl','.inc','.cs','.ini','.json','.csv','.txt','.uplugin','.layout','.dressing'}
IGNORED = {'Binaries','Saved','Intermediate','DerivedDataCache','.git','ThirdParty','__pycache__'}


def rules(text, key):
    return re.findall(r'^\s*\+'+key+r'\s*=\s*\((?:File)?Path="([^"]+)"\)', text, re.M | re.I)


def ancestors(path):
    while '/' in path:
        path = path.rsplit('/', 1)[0]
        if path:
            yield path


def inside(path, roots):
    return any(p in roots for p in ancestors(path.lower()))


def inventory():
    sizes, paths, aux, junctions = {}, {}, [], {}
    # Only known in-project targets may be traversed. A new external dependency
    # needs explicit mapping; never silently ignore a linked content subtree.
    def walk(folder, package):
        for item in os.scandir(folder):
            st = item.stat(follow_symlinks=False)
            name = package + '/' + item.name
            if getattr(st, 'st_file_attributes', 0) & 0x400:
                target = Path(item.path).resolve(strict=True)
                expected = PROJECT.parent/'FPSGAMEData/Content'/name[6:]
                if target != expected or not target.is_dir():
                    raise ValueError('Review new content link before applying QA scope: '+name)
                junctions[name]=str(target)
                walk(target, name)
            elif item.is_dir(follow_symlinks=False):
                walk(item.path, name)
            elif item.name.lower().endswith(('.umap','.uasset')):
                key = name.rsplit('.',1)[0]
                if key.lower() in paths:
                    raise ValueError('Duplicate on-disk package: '+key)
                paths[key.lower()] = key
                sizes[key] = st.st_size
            elif os.path.splitext(name)[1].lower() in SUFFIXES:
                aux.append(Path(item.path))
    walk(CONTENT, '/Game')
    return sizes, paths, aux, junctions


def text_inputs(aux):
    for base in ('Source','Config','Plugins','Shaders'):
        for folder, dirs, filenames in os.walk(PROJECT/base):
            dirs[:] = [d for d in dirs if d not in IGNORED]
            for filename in filenames:
                if filename in ('QADynamicPackages.txt','QAFieldPins.txt','RuntimeMaps.json','FPSQACookScope.cpp'):
                    continue  # output of review_scope, not evidence for itself
                if Path(filename).suffix.lower() in SUFFIXES | {'.usf','.ush'}:
                    yield Path(folder)/filename
    yield from aux


def references(paths, aux):
    explicit = collections.defaultdict(set)
    prefixes = collections.defaultdict(set)
    names = set()
    keys = sorted(paths)
    for file in text_inputs(aux):
        raw = file.read_bytes()
        text = raw.decode('utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig',
                          errors='replace').replace('\\/','/')
        if file.suffix.lower()=='.ini':
            text = '\n'.join(line for line in text.splitlines() if not line.lstrip().startswith(
                (';', '+DirectoriesToAlwaysCook', '+DirectoriesToNeverCook', '+DirectoriesToAlwaysStageAs')))
        origin = file.relative_to(PROJECT).as_posix() if file.is_relative_to(PROJECT) else file.as_posix()
        for match in GAME.finditer(text):
            value = match[0].lower()
            if value in paths:
                explicit[paths[value]].add(origin)
            elif value.count('/') >= 3:
                idx = bisect.bisect_left(keys,value)
                if idx<len(keys) and keys[idx].startswith(value):
                    prefixes[value].add(origin)
        names.update(m[0].lower() for m in STEM.finditer(text))
    return explicit, prefixes, names


def protected(name, explicit, prefixes, stems):
    low = name.lower()
    if name in explicit or low.startswith(PROTECTED) or low.split('/')[-1] in stems:
        return True
    for i in range(low.find('/',len('/game/characters/'))+1,len(low)):
        prefix = low[:i]
        if prefix not in prefixes:
            continue
        # Skip this filter itself and the component's type check. Retopo uses
        # only the protected Wardrobe subtree. An unknown consumer keeps the asset.
        known = {'Source/FPSGAME/Development/FPSQACookScope.cpp'}
        if prefix == WEAR.lower():
            known.update(('Source/FPSGAME/Characters/FPSModularOutfitComponent.cpp',
                          'Source/FPSGAME/Development/KaitlinPanelRetopo.cpp'))
        if prefixes[prefix] - known:
            return True
    return False


def digest(path):
    sha=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(2**20),b''):
            sha.update(block)
    return sha.hexdigest()


def read_pins():
    return {line.strip() for listing in ('RequiredRuntimePackages.txt','QADynamicPackages.txt')
            for line in (POLICY/listing).read_text(encoding='utf-8-sig').splitlines()
            if line.strip() and not line.lstrip().startswith('#')}


def plan(destination, village_receipt=None):
    ini=(PROJECT/'Config/DefaultGame.ini').read_text(encoding='utf-8-sig')
    roots={p.lower() for p in rules(ini,'DirectoriesToAlwaysCook')}
    never={p.lower() for p in rules(ini,'DirectoriesToNeverCook')}
    sizes,paths,aux,links=inventory()
    explicit,prefixes,stems=references(paths,aux)
    pins=read_pins() | set(rules(ini,'MapsToCook'))
    # C++ builds these names at runtime. Include exact packages even when the
    # raw PNG/JPG is already staged as UFS. A missing native texture is fatal.
    from village_icons import inventory as village_inventory
    from interface_art import collect as interface_inventory, spell_inventory
    artwork=village_inventory(PROJECT)
    interface=interface_inventory(PROJECT)
    if village_receipt is not None:
        art_receipt=json.loads(village_receipt.read_text(encoding='utf-8-sig'))
        if (art_receipt['scope'] != destination.name or art_receipt['inventory'] != artwork
                or art_receipt['skills'] != spell_inventory(PROJECT)
                or not re.fullmatch(r'\d{19}-[0-9a-f]{32}',art_receipt['batch'])):
            raise ValueError('Village UI assets changed since preparation. Stop before Cook.')
        artwork['preparedBy']=art_receipt['batch']
        artwork['imported']=art_receipt['imported']
        interface['importedSkills']=art_receipt['importedSkills']
    pins.update(artwork['packages'])
    # Prefer disk spelling for case-insensitive object references. Only actual
    # native consumers enter the Cook list; all other images stay UFS-only.
    for name in interface['packages']:
        if name.lower() not in paths:
            raise ValueError('Missing interface package: '+name)
        pins.add(paths[name.lower()])
    # Keep the current player/remote rig table, late join and reconnect variants
    # in the release gate, not just this review's frozen snapshot. Only check
    # roots which already ship and never turn preloader test maps into cook inputs.
    for package,consumers in explicit.items():
        if not inside(package,roots) or inside(package,never):
            continue
        if any(f.endswith(('/modular_outfits.json','/player_body.json','/FPSPreloadAssetRegistry.gen.h'))
               or '/Multiplayer/' in f for f in consumers):
            pins.add(package)
    cuffs=tuple(WEAR+'Wardrobe20261226/'+v for v in
                ('SoftRobeViewR1/','BlueMageCuffR1/','BlueMageCuffR2/','BlueMageCuffR3/'))
    for name in sizes:
        if name.startswith(cuffs) and inside(name,roots) and not inside(name,never):
            pins.add(name)
    for p in pins:
        if p not in sizes or inside(p,never) or not re.fullmatch(r'/Game/[A-Za-z0-9_/-]+',p):
            raise ValueError('Missing or excluded dynamic pin: '+p)
    field_omit=[]
    if (POLICY/'QAFieldPackages.tsv').exists():
        from world_scope import field_plan
        field_omit,field_report,embedded=field_plan(PROJECT, sizes, paths, explicit, prefixes, stems,
            roots, never, pins, digest, inside)
    else:
        # A partial checkout must not publish without the field and network dependencies.
        raise ValueError('QA field package policy is missing')
    maps=set(rules(ini,'MapsToCook'))
    if maps or (PROJECT/'FPSGAME.uproject').exists():
        from runtime_maps import catalog, inventory as map_inventory, validate, require_success, check_embedded
        policy=catalog(PROJECT)
        files=map_inventory(PROJECT)
        require_success(validate(PROJECT,policy,files))
        check_embedded(policy,embedded,roots,files)
        if not maps or not maps.issubset(pins):
            raise ValueError('Runtime map pins missing in QA cook plan')
    output=['+'+p for p in sorted(pins)]
    restored={}
    records=(POLICY/'QAReviewedMeshes.tsv').read_text(encoding='utf-8').splitlines()
    seen=set()
    for row in records:
        if row.startswith('#') or not row: continue
        sha,num,name=row.split('\t')
        if name in seen or not name.startswith((WEAR,PACK)) or not re.fullmatch(r'/Game/[A-Za-z0-9_/-]+',name):
            raise ValueError('Invalid mesh review row: '+row)
        seen.add(name)
        if name in pins or not inside(name,roots) or inside(name,never):
            restored[name]='rule changed'
        elif name not in sizes or sizes[name]!=int(num):
            restored[name]='missing or resized'
        elif name in embedded or protected(name,explicit,prefixes,stems):
            restored[name]='dynamic path or reference'
        elif digest(CONTENT/(name[6:]+'.uasset'))!=sha:
            restored[name]='asset changed'
        else:
            output.append('-'+num+'\t'+name)
    output.extend(field_omit)
    output.extend('@'+p for p in sorted(maps))
    destination.mkdir(exist_ok=False,parents=True)
    (destination/'plan.txt').write_text('\n'.join(output)+'\n',encoding='utf-8')
    (destination/'inputs.json').write_text(json.dumps(dict(pins=len(pins),villageUI=artwork,interfaceArt=interface,reviewed=len(seen)+field_report['reviewed'],field=field_report,
        candidates=len(output)-len(pins)-len(maps),runtimeMaps=len(maps),restored=restored,links=links),indent=2),encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--plan',required=True,type=Path)
    parser.add_argument('--village-receipt',type=Path)
    args=parser.parse_args()
    plan(args.plan,args.village_receipt)
