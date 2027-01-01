"""Resolve the village and outpost Slate artwork by the same IDs used by the game.

The two physical representations serve different loads. A raw file inside the
UFS pak never satisfies LoadObject<Texture2D> for a /Game package.
"""
from __future__ import annotations

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

VILLAGE = 'UI/VillageConstruction/'
CAMPS = 'ColdSteelUI/OutpostUpgrades/'
CRYSTAL = 'ColdSteelUI/SiegeWorkshop/TownEnergyCrystal.jpg'
# Only these known source-only PNGs may create NEW assets during a real full build.
# Missing authored assets elsewhere should be recovered, not silently recreated.
IMPORTABLE = frozenset(VILLAGE + stem + '.png' for stem in
                       ('wall', 'blacksmith', 'carpenter', 'tailor_shop', 'village'))
SHARED = {
    'lumber_mill': 'lumber_scale', 'quarry': 'quarry_scale',
    'iron_mine': 'ironmine_scale', 'observatory': 'observatory_souls',
    'steam_workshop': 'steamworkshop_scale', 'fishing_cabin': 'fishingcabin_scale',
    'hunter_lodge': 'hunterlodge_scale',
}


def require(condition, message):
    if not condition:
        raise ValueError('Village UI: ' + str(message))


def read(path):
    return path.read_text(encoding='utf-8-sig')


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def package(image):
    require(re.fullmatch(r'(?:[A-Za-z0-9_]+/)+[A-Za-z0-9_]+\.(?:png|jpg)', image),
            'invalid asset path ' + image)
    return '/Game/' + image.rsplit('.', 1)[0]


def member(root, relative):
    package(relative)  # validate the original, including path separators
    content = (root/'Content').resolve(strict=True)
    path = content/relative
    require(path.resolve() == path, 'redirected source: ' + relative)
    return path


def body(text, name):
    # Match the closing brace at the declaration's indentation, not a nested switch.
    exp = (r'(?m)^([ \t]*)(?:inline\s+)?(?:const\s+)?(?:TCHAR\s*\*|TArray<FProject>&|void)\s+'
           + re.escape(name) + r'\s*\([^)\n]*\)\s*\{([\s\S]*?)^\1\}')
    found = re.search(exp, text)
    require(found, 'review changed C++ binding ' + name)
    return re.sub(r'//[^\n]*', '', found.group(2))


def number(text, name):
    m = re.search(r'\b' + re.escape(name) + r'\s*=\s*(\d+)\s*;', text)
    require(m, 'missing count: ' + name)
    return int(m.group(1))


def ammo_icons(data):
    """SteamAmmoCatalog uses recipe outputs, item ue_icon, then AmmoType.Icon."""
    items = json.loads(read(data/'items.json'))
    recipes = json.loads(read(data/'ammo-crafting-recipes.json'))['recipes']
    types = {t['id']: t for t in json.loads(read(data/'ammo_types.json'))['types']}
    found = {}
    for row in recipes:
        output = row['output']
        ident = output['item']
        ammo = types.get(ident)
        if ammo is None:
            if row.get('steam_tier') not in (0, 1, 2):
                continue
        elif not ammo.get('enabled', True):
            continue
        if not 1 <= output.get('count', 1) <= 2147483647 or ident in found:
            continue
        icon = items.get(ident, {}).get('ue_icon') or (ammo or {}).get('icon')
        require(icon and icon.startswith('Icons/'), 'missing workshop art for ' + ident)
        found[ident] = icon
    require(found, 'empty workshop inventory')
    return found


def bindings(root):
    """Map each widget binding to its raw, project-relative Content path."""
    source = root/'Source/FPSGAME'
    tree = read(source/'UI/ColdSteelVillageTree.cpp')
    header = read(source/'WorldGeneration/VillageOutpostUpgrades.h')
    defense = read(source/'Building/VillageBuildDefense.h')
    rows = {}
    def add(key, raw):
        require(key not in rows, 'duplicate binding ' + key)
        package(raw)
        rows[key] = raw

    projects = body(tree, 'Projects')
    mechanics = re.search(r'\bMechanicsPlan\s*\(\s*TEXT\("(\w+)"\)', defense)
    require(mechanics and 'VillageBuildDefense::MechanicsPlan' in projects, 'mechanics alias changed')
    projects = projects.replace('VillageBuildDefense::MechanicsPlan', 'TEXT("' + mechanics[1] + '")')
    ids = re.findall(r'(?m)^\s*\{\s*TEXT\("(\w+)"\)\s*,', projects)
    require(len(ids) == len(re.findall(r'(?m)^[ \t]*\{', projects)) and len(ids) >= 24,
            'unresolved project artwork ID')
    require('village' in ids and set(SHARED) <= set(ids) and CRYSTAL in tree, 'review village aliases')
    for ident in ids:
        if ident in SHARED:
            require(re.search(r'["/]' + re.escape(SHARED[ident]) + r'(?:\.png)?"', tree),
                    'review changed outpost mapping: ' + ident)
            raw = CAMPS + SHARED[ident] + '.png'
        elif ident == 'village':
            raw = CRYSTAL
        else:
            raw = VILLAGE + ident.lower() + '.png'
        add('project/' + ident, raw)
    add('fallback/village', VILLAGE + 'village.png')

    panels = body(tree, 'UColdSteelNpcDialogue::EnsureOutpostArtworkLoaded')
    plates = re.findall(r'TEXT\("([\w]+\.jpg)"\)', body(header, 'OutpostPlateFile'))
    plate_keys = re.findall(r'LoadOne\(\s*TEXT\("(plate_\w+)"\)', panels)
    require(len(set(plates)) == len(set(plate_keys)) == number(header, 'OutpostCount'),
            'missing camp header or panel plate')
    for image in plates:
        add('plate/' + Path(image).stem, CAMPS + image)
    # Track 32 is shared with the casting material. The notification uses
    # ironmine_smelting instead, which is also covered by the normal tracks.
    tracks = re.search(r'enum\s+class\s+ETrack\b[^{]*\{([^}]+)\}', header)
    require(tracks, 'missing track enum')
    values = dict(re.findall(r'(\w+)\s*=\s*(\d+)', tracks[1]))
    require('IronMineCasting' in values, 'casting track changed')
    casting = int(values['IronMineCasting'])
    indexes = {int(v) for v in values.values()}
    require(indexes == set(range(len(values))) and len(indexes) >= 37, 'invalid upgrade track set')
    for i, image in re.findall(r'case\s+(\d+)\s*:\s*return\s+TEXT\("(\w+\.png)"\)', body(header, 'TrackIconFile')):
        if int(i) != casting:
            add('track/' + i, CAMPS + image)
    for key, raw in re.findall(r'LoadDataIcon\(\s*TEXT\("(\w+)"\),\s*TEXT\("([^"]+)"\)', panels):
        slot = 'track/' + str(casting) if key == 'track_' + str(casting) else 'cost/' + key
        add(slot, 'ColdSteelData/' + raw)
    require({int(k[6:]) for k in rows if k.startswith('track/')} == indexes, 'missing upgrade icons')
    for key in ('res_strip', 'res_stone', 'res_wood', 'res_stone_raw'):
        require('cost/' + key in rows, 'missing cost ' + key)

    for kind, func, count in [('crop', 'ForageCropIconRelPath', 'ForageCropCount'),
                              ('elixir', 'WitchElixirIconRelPath', 'WitchElixirCount')]:
        choices = re.findall(r'case\s+(\d+)\s*:\s*return\s+TEXT\("([^"]+)"\)', body(header, func))
        require({int(i) for i, _ in choices} == set(range(number(header, count))), 'incomplete ' + kind)
        for i, raw in choices:
            add(kind + '/' + i, 'ColdSteelData/' + raw)
    for ident, raw in ammo_icons(root/'Content/ColdSteelData').items():
        add('ammo/' + ident, 'ColdSteelData/' + raw)
    return dict(sorted(rows.items()))


def inventory(root, *, allow_new=False):
    slots = bindings(root)
    assets = {}
    pending = []
    for raw in sorted(set(slots.values())):
        image = member(root, raw)
        native = image.with_suffix('.uasset')
        require(image.is_file() and image.stat().st_size > 0, 'missing source ' + raw)
        require(native.resolve() == native, 'redirected package ' + str(native))
        record = {'raw': raw, 'imageHash': digest(image)}
        if not native.is_file():
            require(allow_new and raw in IMPORTABLE, 'missing Texture2D source ' + package(raw))
            pending.append(raw)
        else:
            require(native.stat().st_size > 0, 'empty asset ' + str(native))
            record['assetHash'] = digest(native)
        pkg = package(raw)
        require(pkg not in assets, 'ambiguous source image for ' + pkg)
        assets[pkg] = record
    require(len({k.casefold() for k in assets}) == len(assets), 'case-colliding assets')
    return {'schema': 1, 'slots': slots, 'packages': assets, 'pending': pending,
            'counts': dict(Counter(k.split('/')[0] for k in slots))}
