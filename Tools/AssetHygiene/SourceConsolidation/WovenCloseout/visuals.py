"""Resolve the current Woven pickup identities without modifying gameplay data."""
import hashlib
import json
import os
from pathlib import Path
from io import BytesIO
from collections import Counter
import uuid

PROJECT = Path(__file__).resolve().parents[4]
ITEMS = Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Items')
ROOT = '/Game/Items/MagicScroll/Woven/'
MESH = ROOT + 'SM_WovenScroll.SM_WovenScroll'
COUNTS = {'EnchantBlue':59, 'DesignGold':131, 'DesignRed':60, 'CraftIvory':78, 'AlchemyGreen':1}


def read(p):
    return json.loads(p.read_bytes())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def variant(key, item):
    if key.startswith('enchant_scroll_'):
        return 'EnchantBlue'
    if key.startswith('craft_plan_'):
        return 'CraftIvory'
    if key.startswith('alchemy_plan_'):
        return 'AlchemyGreen'
    if key=='mod_blueprint_special':
        return 'DesignGold'
    if key in ('mod_blueprint_legendary','siege_blueprint_insulated_oil_pack'):
        return 'DesignRed'
    if key.startswith('mod_plan_'):
        return {'special':'DesignGold','legendary':'DesignRed'}[item['modification_tier']]
    return None


def collect(catalog,recipe):
    groups={name:[] for name in COUNTS}
    for key,row in catalog.items():
        name=variant(key,row)
        if name is None:
            if '/Items/MagicScroll/' in row.get('world_mesh',''):
                raise ValueError('Unknown scroll identity: '+key)
            continue
        dye=recipe['dyes'][name]
        path=ROOT+'MI_'+name+'.MI_'+name
        if row.get('id',key)!=key or (name!='EnchantBlue' and 'id' not in row):
            raise ValueError('Mismatched item identity: '+key)
        required={'grid_w':1,'grid_h':2,'world_mesh':MESH,
                  'icon':dye['runtime'],'ue_icon':dye['runtime']}
        if any(row.get(k)!=v for k,v in required.items()):
            raise ValueError('Unapproved grid, mesh or icon: '+key)
        if row.get('world_material') and row['world_material']!=path:
            raise ValueError('Unexpected material: '+key)
        groups[name].append(dict(id=key,material=path,icon=dye['runtime'],mesh=MESH,
                                 materialInCatalog=bool(row.get('world_material'))))
    for name,entries in groups.items():
        entries.sort(key=lambda row:row['id'])
        if [entry['id'] for entry in entries]!=recipe['members'][name]:
            raise ValueError('Changed branch membership, update the edition: '+name)
    if {k:len(v) for k,v in groups.items()}!=COUNTS:
        raise ValueError('Changed scroll counts')
    return groups


def publish(data, sources, recipe, restore=False):
    from PIL import Image
    initial=(data/'items.json').read_bytes()
    groups=collect(json.loads(initial),recipe)
    paths={}
    missing=[]
    for name,dye in recipe['dyes'].items():
        picture=(sources/dye['source']).read_bytes()
        if digest(picture)!=dye['sha256']:
            raise ValueError('Use the approved icon edition: '+name)
        with Image.open(BytesIO(picture)) as im:
            if im.mode!='RGBA' or im.size!=(512,1024) or im.format!='PNG':
                raise ValueError(name)
            im.load()
        target=data/dye['runtime']
        if target.resolve()!=target or target.name!=Path(dye['source']).name or not target.is_relative_to(data/'Icons'):
            raise ValueError('Invalid output path: '+str(target))
        paths[target]=picture
        if os.path.lexists(target):
            if target.read_bytes()!=picture:
                raise FileExistsError('Preserving a different icon: '+str(target))
        else:
            missing.append(target)
    if not missing:
        return groups
    if not restore or os.name!='nt':
        raise FileNotFoundError(missing)
    # Stage outside Content on the target volume. Restore only missing paths.
    folder=data.parents[1]/'Work'/'WovenIcons'/uuid.uuid4().hex
    if folder.resolve()!=folder:
        raise ValueError(folder)
    folder.mkdir(parents=True)
    staged={}
    for target in missing:
        target.parent.mkdir(parents=True,exist_ok=True)
        tmp=folder/target.name
        with tmp.open('xb') as f:
            f.write(paths[target])
        if tmp.read_bytes()!=paths[target]:
            raise OSError(tmp)
        staged[target]=(tmp,tmp.stat())
    installed=[]
    try:
        for target,(tmp,_) in staged.items():
            if target.resolve()!=target or (data/'items.json').read_bytes()!=initial:
                raise RuntimeError('Concurrent change during icon restoration')
            tmp.rename(target)
            installed.append(target)
        if any(p.read_bytes()!=b for p,b in paths.items()) or (data/'items.json').read_bytes()!=initial:
            raise RuntimeError('Image or catalog changed during publication')
    except BaseException:
        for target in reversed(installed):
            tmp,identity=staged[target]
            if target.is_file() and os.path.samestat(identity,target.stat()) and target.read_bytes()==paths[target]:
                target.rename(tmp)
        raise
    return groups


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--restore-missing',action='store_true')
    parser.add_argument('--items',type=Path,default=ITEMS)
    args=parser.parse_args()
    groups=publish((PROJECT/'Content/ColdSteelData').resolve(),args.items.resolve(),
                   read(Path(__file__).with_name('import_recipe.json')),args.restore_missing)
    print({k:len(v) for k,v in groups.items()})
