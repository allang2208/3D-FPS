"""Declared wildlife production inputs. No game assets are modified here."""
from pathlib import Path
import os,sys,hashlib,json
import re

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
DATA=Path(os.environ.get("FPSGAME_DATA_ROOT","F:/FPSGAMEData")).resolve(strict=True)
CONTENT=DATA/'Content'
WL=CONTENT/'Monsters/Wildlife'
EDITIONS=ROOT/'SourceAssets/ProductionMasters_20261228/FaunaEditions/Wildlife'
TOOLS=ROOT/'Tools/Wildlife'
ARC=HERE.parents[1]/'ArcanaRetirement'
CODEC=Path(os.environ.get('FPSGAME_ENGINE_ROOT','E:/Program Files (x86)/UE_5.8/Engine'))/'Binaries/DotNET/CsvTools/runtimes/win-x64/native/oo2core.dll'
BLENDER=Path(os.environ.get('FPSGAME_BLENDER','E:/Program Files/Blender Foundation/Blender 5.1/blender.exe'))
TAG='FaunaCloseout-20270101-1638'
BRANCHES={
    'WL-SOUND-R01':('audio','Audio',''),
    'WL-TROPHY-R01':('trophies','Trophies',''),
    'WL-DOE-R01':('deer_doe','DeerDoe','DeerStagAndDoe'),
    'WL-STAG-R01':('deer_stag','DeerStag','DeerStagAndDoe'),
    'WL-BOAR-R01':('boar','Pig','Pig'),
    'WL-FOX-R01':('fox','Fox','Fox'),
    'WL-CROW-R01':('crow','Crow','Crow')}
COUNT=dict(Audio=50,Trophies=2,DeerDoe=19,DeerStag=21,Pig=29,Fox=23,Crow=16)


def need(value,reason):
    if not value:raise ValueError(reason)


def load(path):
    return json.loads(path.read_bytes())


def dump(path,data):
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('x',encoding='utf8',newline='\n')as f:
        json.dump(data,f,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)


def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def key(path):
    for base,label in [(DATA,'FData'),(ROOT,'Project')]:
        if path.is_relative_to(base)and path.resolve()==path:return label+'/'+path.relative_to(base).as_posix()
    raise ValueError(path)


def actual(name):
    label,rel=name.split('/',1)
    need('..'not in Path(rel).parts and not Path(rel).drive and not Path(rel).is_absolute(),name)
    path={'Project':ROOT,'FData':DATA}[label]/rel
    need(path.resolve()==path and not path.stat().st_file_attributes&1024,name)
    return path


def common():
    food=ROOT/'Source/FPSGAME/Monsters'
    return {CONTENT/'ColdSteelData/wildlife.json',ROOT/'SourceAssets/Wildlife20261022/authoring_manifest.json',
            *(p for p in food.glob('Wildlife*')if p.is_file()),food/'HillsWildlifeAudio.cpp',food/'HillsWildlifeAudio.h',
            TOOLS/'create_wildlife_assets.py',TOOLS/'author_hit_physics.py',
            food/'HillsWildlifeGroups.cpp',food/'HillsWildlifeGroups.h',food/'HillsWildlifeLoot.cpp',
            ROOT/'SourceAssets/HillsWildlifeGroups20261112/author_actions.py',
            ROOT/'SourceAssets/HillsWildlifeGroups20261112/authoring_manifest.json'}


def inputs(k):
    species,folder,pack=BRANCHES[k]
    active=set((WL/folder).rglob('*.uasset'))
    need(len(active)==COUNT[folder],(k,'new package or missing input',len(active)))
    files=active|common()
    if pack:
        donors=CONTENT/'AnimalVarietyPack'/pack
        for p in donors.rglob('*.uasset'):
            if p.stem.startswith('Overview'):continue
            if folder.startswith('Deer'):
                if folder=='DeerDoe'and 'Stag'in p.name and p.stem!='T_Stag_Specular':continue
                if folder=='DeerStag'and 'Doe'in p.name: continue
            files.add(p)
        if species=='boar':
            files.update((ROOT/'SourceAssets/Wildlife/Boar').glob('*.*'))
            files.update(TOOLS/n for n in ('author_boar_appearance.py','bake_boar_coat.py','boar_materials.py','boar_silhouette.py'))
    elif folder=='Audio':
        files.add(TOOLS/'import_hills_audio.py')
        files.update((ROOT/'SourceAssets/HillsWildlifeAudio/Masters').glob('*.wav'))
        files.add(ROOT/'SourceAssets/HillsWildlifeAudio/edits.json')
    else:
        files.update((ROOT/'SourceAssets/HillsWildlifeLoot').glob('*.*'))
        files.update(TOOLS/n for n in ('import_trophies.py','build_trophy_meshes.py','build_trophy_surfaces.py'))
        files.add(CONTENT/'ColdSteelData/items.json')
        recipe=DATA/'ArtProduction/SourceAssets/Items/WildlifeLoot20261207'
        files.update([ROOT/'SourceAssets/WildlifeLoot20261207/README.md',recipe/'authoring_manifest.json'])
        files.update((ROOT/'Tools/WildlifeLoot20261207').glob('*.py'))
        for name in ('RawLargeSteak','RawMeatChunk','Leather_T1','Leather_T2','Leather_T3'):
            files.add(CONTENT/('Items/WildlifeLoot20261207/Meshes/SM_'+name+'.uasset'))
            files.add(recipe/('Blends/SM_'+name+'.blend'))
            files.update((recipe/'Export').glob('SM_'+name+'*.fbx'))
            files.update((recipe/'Maps').glob('T_'+name+'_*.png'))
    return {key(p):p for p in sorted(files)}


def tools():
    libs={ARC/'Monster'/n for n in ('native.py','formats.py')}
    libs.update(ARC/'MO-RETIRE-C04-R01'/n for n in ('compare.py','engine.py'))
    libs.update(HERE/n for n in ('catalog.py','author.py','legacy_mesh.py','branch.py','isolated.py','README.md'))
    return {key(p):p for p in sorted(libs)}
