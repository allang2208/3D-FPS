"""Read-only inventory for HUD, item/shop art, dynamic workbenches and native UI dependencies.

Raw images, loadable packages and optional live captures are different contracts.
Do not add whole directories to Cook to make a PNG lookup succeed.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
import json
import re

from village_icons import digest, member, package, read

DATA = 'ColdSteelData/'
ICONS = DATA + 'Icons/'
PARTS = DATA + 'AttachmentIcons20260913/'
HUD = 'ColdSteelUI/Icons/'
IMAGE = re.compile(r'\.(?:png|jpe?g)$', re.I)
# Only active game UI families, excluding mockups, provenance and external work folders.
FAMILIES = {
    'inventory': ICONS, 'attachments': PARTS, 'skills': DATA+'Skills/',
    'production': DATA+'ProductionTools/', 'notebook': DATA+'AfternoonNotebook/',
    'currency': DATA+'Currency/', 'hud': HUD, 'artisans': 'ColdSteelUI/ArtisanRefit/',
    'siege': 'ColdSteelUI/SiegeWorkshop/', 'horses': 'ColdSteelUI/HorseMarket/',
    'magicBench': 'ColdSteelUI/ArcaneWorkbench/', 'expedition': 'ColdSteelUI/Expedition/',
    'menu': 'UI/MainMenu/', 'transit': 'UI/TransitLoading/',
    'outposts': 'ColdSteelUI/OutpostUpgrades/', 'village': 'UI/VillageConstruction/',
}
SPELL_IMPORTS = frozenset(DATA+'Skills/'+name+'_cold_steel.png' for name in
                          ('sanctuary_domain', 'shield_mastery', 'shield_slam'))
TABLES = ('items', 'skills', 'skill-tree', 'ammo_types', 'production_tools', 'bows', 'staffs',
          'player_body', 'forging-recipes', 'gunsmith', 'bow-gunsmith', 'staff-gunsmith',
          'melee-gunsmith', 'tool-gunsmith', 'shield-gunsmith', 'kukri-gunsmith',
          'crystal-dagger-gunsmith', 'tactical-hatchet-gunsmith', 'runebound-warhammer-gunsmith',
          'warhammer-gunsmith', 'thunder-god-hammer-gunsmith')


def require(ok, error):
    if not ok:
        raise ValueError('Interface artwork: ' + str(error))


def fields(obj, key=''):
    if isinstance(obj, dict):
        for k, value in obj.items():
            yield from fields(value, k)
    elif isinstance(obj, list):
        for value in obj:
            yield from fields(value, key)
    elif isinstance(obj, str) and obj:
        yield key, obj


def spell_inventory(root, *, allow_new=False):
    # The staff readout and magic wheel accept native texture paths. Specialization
    # nodes in skill-tree.json use the raw image cache and need no new native copies.
    skills = json.loads(read(root/'Content/ColdSteelData/skills.json'))
    images = {DATA+s for key, s in fields(skills) if key == 'icon' and IMAGE.search(s)}
    require(images, 'no primary skill icons')
    result, pending = {}, []
    for raw in sorted(images):
        require(raw.startswith(DATA+'Skills/'), raw)
        file = member(root, raw)
        native = file.with_suffix('.uasset')
        require(file.is_file() and file.stat().st_size > 0, raw)
        require(native.resolve() == native, 'redirected ' + raw)
        item = {'raw': raw, 'imageHash': digest(file)}
        if native.is_file():
            item['assetHash'] = digest(native)
        else:
            require(allow_new and raw in SPELL_IMPORTS, 'recover missing skill texture ' + raw)
            pending.append(raw)
        result[package(raw)] = item
    return dict(packages=result, pending=pending)


def checked_relative(value):
    name = value.replace('\\', '/')
    require(name and not name.startswith('/') and ':' not in name and
            all(s not in ('', '.', '..') for s in name.split('/')), 'invalid path ' + value)
    return name


def current_images(root):
    content = (root/'Content').resolve(strict=True)
    paths = {}
    groups = Counter()
    for family, relative in FAMILIES.items():
        folder = content/relative
        require(folder.is_dir() and folder.resolve() == folder, 'invalid UI folder ' + relative)
        for path in folder.rglob('*'):
            if not IMAGE.search(path.name) or not path.is_file():
                continue
            key = path.relative_to(content).as_posix()
            require(path.resolve() == path and path.stat().st_size > 0, 'missing or linked ' + key)
            require(key.casefold() not in paths, 'ambiguous image ' + key)
            paths[key.casefold()] = key
            groups[family] += 1
        require(groups[family], 'empty UI image family ' + family)
    return paths, dict(groups)


def gun_routes(guns, images, source_native):
    # Cover both ordinary and framed art. Runtime can choose a slot icon when
    # no option-specific image was authored. This is not a missing package.
    categories, fallback, variants = {}, [], {}
    for gun in guns['weapons']:
        definition = gun['id']
        for slot in gun['allowed']:
            key = 'tactical' if slot == 'tactical_secondary' else slot
            stems = (definition + '_category_' + key, 'category_' + key)
            possible = [PARTS+prefix+stem+'.png' for prefix in ('FramedFirearms/', '') for stem in stems]
            native = '/Game/UI/GunsmithWorkbench/ColdGlass/T_Category_' + key
            files = [images[p.casefold()] for p in possible if p.casefold() in images]
            if native.casefold() in source_native:
                files.append(source_native[native.casefold()])
            categories[definition+'/'+slot] = files
            options = list(gun['options'].get(slot, gun['options'].get(key, [])))
            if slot == 'reargrip' and not options:
                options = guns.get('pistol_grip_surface_options', [])
            for option in options:
                part = option['id']
                if key == 'body' and part != 'false' and definition != 'ue_m24':
                    variants[definition+'/'+part] = ICONS+definition+'_'+part+'.png'
                short = part
                if definition == 'ue_rsh12' and key == 'optic':
                    short = {'rsh12_square_sight':'holographic',
                             'rsh12_tactical_square_sight':'eoth_holographic'}.get(part,part)
                if key == 'bipod' and part != 'false':
                    short = 'tactical_bipod'
                if definition == 'ue_m870' and part == 'm870_tube_extension':
                    short = 'super90_extended_tube'
                common = key+'_'+short
                if definition == 'ue_m24' and part == 'none':
                    common = 'optic_m24_palma_iron' if slot == 'optic' else 'tactical_false'
                if key == 'trigger' and part in ('pit_viper_lightweight_fast','m870_lightweight_trigger_kit'):
                    common = 'trigger_m1911_lightweight_fast'
                names = [definition+'_'+key+'_'+short, common]
                if key == 'body':
                    names += [definition+'_receiver_'+part, 'category_body' if part == 'false' else common]
                if not any((PARTS+prefix+n+'.png').casefold() in images
                           for prefix in ('FramedFirearms/', '') for n in names):
                    fallback.append(definition+'/'+slot+'/'+part)
    variants['ue_725/short_barrel'] = ICONS+'ue_725_short_barrel.png'
    return categories, fallback, variants


def collect(root, *, diagnostic=False):
    images, families = current_images(root)
    content = root/'Content'
    data = content/'ColdSteelData'
    src = root/'Source/FPSGAME'
    names = sorted(set(TABLES) | {p.stem for p in data.glob('*-gunsmith.json')})
    tables = {name:json.loads(read(data/(name+'.json'))) for name in names}
    items = tables['items']
    roles = defaultdict(set)
    native = defaultdict(set)
    glyphs = []
    problems = []
    def image(role, rel):
        name = checked_relative(rel)
        if name.casefold() not in images:
            problems.append(role + ': ' + name)
        else:
            roles[role].add(images[name.casefold()])
    def asset(role, value):
        path = value.split('.',1)[0]
        require(re.fullmatch(r'/Game/[\w/-]+',path), 'invalid native path ' + value)
        native[role].add(path)

    for name, doc in tables.items():
        for key, s in fields(doc):
            if s.startswith('/Game/'):
                if key in ('icon','ue_equipment_icon_mesh','inventory_static_mesh','world_static_mesh'):
                    asset(name+'/'+key, s)
                elif key in ('world_mesh','world_material','tool_mesh','offhand_melee_mesh') and name in (
                        'items','bows','production_tools','staffs'):
                    asset('pickupAndPreview',s)
                continue
            if key in ('ue_icon','craft_icon','half_icon','icon','mold') and IMAGE.search(s):
                if s.startswith(('res://','assets/')) and key == 'icon':
                    continue  # old authoring key, never the UE catalog binding
                image(name+'/'+key,DATA+s)

    for name, item in items.items():
        role = 'itemsByCategory/'+item.get('category','other')
        rel = item.get('ue_icon')
        if rel:
            image(role,DATA+rel)
        elif (ICONS+name+'.png').casefold() in images:
            image('definitionFallback',ICONS+name+'.png')
        elif item.get('icon_fallback'):
            glyphs.append(name)
        else:
            problems.append('no UI image or glyph for '+name)

    # All authored name-based variants are checked against the actual Pak.
    # No generated render target or missing optional PNG is turned into a Cook root.
    for name in names:
        if 'gunsmith' not in name:
            continue
        table = tables[name]
        ids = [r['id'] for r in table.get('weapons', [])]
        if table.get('weapon'):
            ids.append(table['weapon'])
        for ident in ids:
            raw = ICONS+ident+'.png'
            if raw.casefold() not in images:
                definition = items.get(ident) or tables['production_tools'].get(ident, {})
                raw = DATA+definition.get('ue_icon','')
            image('shopAndWorkbench',raw)
    for k, row in tables['player_body'].get('outfits',{}).items():
        if row.get('inventory_static_mesh') or row.get('world_static_mesh'):
            image('outfitCatalog', ICONS+k+'.png')

    # UI assets referenced by explicit object paths, including shared preview
    # materials, world map and dynamic category brush fallbacks.
    categories = {}
    for path in (content/'UI/GunsmithWorkbench/ColdGlass').glob('T_Category_*.uasset'):
        pkg = '/Game/'+path.relative_to(content).with_suffix('').as_posix()
        asset('nativeCategory',pkg)
        categories[pkg.casefold()] = pkg
    guns, category_fallbacks, variants = gun_routes(tables['gunsmith'],images,categories)
    problems.extend('missing gun category '+slot for slot, candidates in guns.items() if not candidates)
    for family, ident in [('kukri','ue_kukri'), ('tactical-hatchet','ue_tactical_hatchet')]:
        for col in tables[family+'-gunsmith']['columns']:
            if col['key'] == 'blade_1':
                for option in col.get('options',[]):
                    if option['id'] not in ('false','factory'):
                        variants[ident+'/'+option['id']] = ICONS+ident+'_'+option['id']+'.png'
    base_fallbacks = {}
    for key, rel in variants.items():
        if rel.casefold() in images:
            image('wholeWeaponVariant',rel)
        else:
            base = ICONS+key.split('/')[0]+'.png'
            image('wholeWeaponFallback',base)
            base_fallbacks[key]=base

    for rel in ('UI','Fishing','Building','Multiplayer','Movement','Production','Items','WorldGeneration'):
        for f in (src/rel).rglob('*'):
            if (f.suffix not in ('.cpp','.h','.inl') or
                re.search('Commandlet|Audit|Capture|Validation|Review|PreviewTest', f.name)):
                continue
            text=read(f)
            for path in re.findall(r'"((?:ColdSteelUI|ColdSteelData|UI|Icons|Skills|Currency|ProductionTools|AttachmentIcons20260913)/[\w./-]+\.(?:png|jpg|jpeg))"',text,re.I):
                if not path.startswith(('ColdSteelUI/','ColdSteelData/','UI/')):
                    path=DATA+path
                image('code/'+f.name,path)
            if rel!='UI':
                continue
            for p in re.findall(r'"(/Game/[\w./-]+)"',text):
                pkg=p.split('.')[0]
                if pkg.endswith(('/','_')) or pkg.startswith('/Game/UI/VillageConstruction/'):
                    continue
                if pkg.startswith(('/Game/UI/','/Game/ColdSteelUI/')) or f.name=='ColdSteelIconResources.cpp':
                    if (content/(pkg[6:]+'.uasset')).is_file():
                        asset('nativeUI',pkg)
                    elif pkg.startswith(('/Game/UI/','/Game/ColdSteelUI/')):
                        problems.append('unresolved UI binding '+pkg)
    for k in ('T_StudioEnvironment','M_WeaponPreviewResolved','ColdGlass/M_CategoryIcon'):
        asset('studio','/Game/UI/GunsmithWorkbench/'+k)
    for n in ('health_potion','mana_potion','gold','rain-light','rain-moderate','rain-storm'):
        image('hud', HUD+n+'.png')
    image('hud', ICONS+'ue_m4a1.png')
    for name in re.findall(r'TEXT\("([a-z_0-9]+)"\)', read(src/'Movement/StableHorseAffixes.h')):
        image('horseAffix',ICONS+'HorseAffixes/'+name+'.png')
    for name,item in items.items():
        if item.get('category')=='horse_equipment':
            image('horseGear',ICONS+'HorseTack/'+name+'.png')
    spells=spell_inventory(root,allow_new=diagnostic)
    for pkg in spells['packages']:
        asset('spellTextures',pkg)
    packages = sorted({p for group in native.values() for p in group})
    extra = {package(raw) for raw in spells['pending']}
    for pkg in packages:
        if pkg not in extra and not (content/(pkg[6:]+'.uasset')).is_file():
            problems.append('missing native source '+pkg)
    require(diagnostic or not problems, problems[:16])
    return dict(schema=1, images=sorted(images.values()), families=families,
                roles={k:sorted(v) for k,v in sorted(roles.items())},
                nativeRoles={k:sorted(v) for k,v in sorted(native.items())}, packages=packages,
                tables=[n+'.json' for n in names], items=len(items), glyphs=sorted(glyphs),
                gunCategories=guns, optionCandidatesUsingCategory=sorted(set(category_fallbacks)),
                variantsUsingBase=base_fallbacks, missingSources=problems, pending=spells['pending'])


def inspect(release, spec, exports):
    """Resolve a frozen UI scope against the actual container directory and UFS manifest."""
    from village_icon_check import pak_files
    win = release/'Windows'
    ev = release/'Evidence'
    paks = win/'FPSGAME/Content/Paks'
    interface = pak_files(paks/'pakchunk2-Windows.pak')
    tables = pak_files(paks/'pakchunk1-Windows.pak', mount_root='../../../FPSGAME/Content/ColdSteelData/')
    staged = {x.split('\t',1)[0].replace('\\','/').casefold() for x in read(win/'Manifest_UFSFiles_Win64.txt').splitlines()}
    cooked = {s.strip().casefold() for s in read(ev/'ReferencedSet.txt').splitlines()}
    plan = {s[1:].casefold() for s in read(ev/'plan.txt').splitlines() if s.startswith('+')}
    raw = {}
    for image in spec['images']:
        key = image.casefold()
        raw[image] = dict(staged='fpsgame/content/'+key in staged, pak=key in interface)
    catalogs = {name: dict(staged='fpsgame/content/coldsteeldata/'+name.casefold() in staged,
                           pak=name.casefold() in tables) for name in spec['tables']}
    native = {}
    for name in spec['packages']:
        key = name.casefold()
        native[name] = dict(protected=key in plan, cooked=key in cooked,
                            staged='fpsgame/content/'+key[6:]+'.uasset' in staged,
                            ioStore=key+'.uasset' in exports)
    return dict(raw=raw, tables=catalogs, native=native)


def verify(release, spec, exports):
    require(spec['schema']==1 and not spec['pending'] and not spec['missingSources'],
            'incomplete interface plan')
    require(spec['images'] and spec['packages'] and set(TABLES) <= set(spec['tables']), 'empty or incomplete UI contract')
    require(set(FAMILIES)==set(spec['families']) and sum(spec['families'].values())==len(spec['images']),
            'family counts disagree')
    require({p for group in spec['nativeRoles'].values() for p in group}==set(spec['packages']),
            'unbound native entries')
    require({p for group in spec['roles'].values() for p in group}<=set(spec['images']),
            'unbound image names')
    checked = inspect(release, spec, exports)
    missing = [(group, path, [k for k,v in row.items() if not v])
               for group, members in checked.items() for path,row in members.items() if not all(row.values())]
    require(not missing, 'missing from plan, Cook, Stage or container: '+str(missing[:15]))
    report = dict(schema=1, raw=len(checked['raw']), native=len(checked['native']), tables=len(checked['tables']),
                  families=spec['families'], items=spec['items'], gunCategories=len(spec['gunCategories']),
                  variantsUsingBase=spec['variantsUsingBase'], glyphs=spec['glyphs'], missing=[],
                  scopeInputs=digest(release/'Evidence/inputs.json'))
    print('QA interface: {raw} images, {native} native dependencies, {tables} catalogs'.format(**report))
    return report


def inspect_existing(root, release):
    from verify_iostore_maps import entries
    spec=collect(root,diagnostic=True)
    exports={path.casefold() for toc in (release/'Windows/FPSGAME/Content/Paks').glob('*.utoc')
             for path,size in entries(toc) if size>0}
    return dict(scope=spec, existing=inspect(release,spec,exports))


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description='Compare a local Windows release to the current UI inputs without UE.')
    parser.add_argument('--inspect-existing',required=True,type=Path)
    args=parser.parse_args()
    print(json.dumps(inspect_existing(Path(__file__).resolve().parents[4],args.inspect_existing),indent=2))
