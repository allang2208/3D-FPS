"""Runtime planner for the four reviewed domains. Never changes source assets."""
import collections
import hashlib
from pathlib import Path
import re

from embedded_paths import scan

# Only known private owners are eligible. All other in-edges veto.
WEATHER='/Game/Weather/NaturalV2/'
OLD_TABLE=WEATHER+'DA_WeatherPresentation'
OLD_INSTANCES={WEATHER+name for name in (
    'MI_Atmospheric_MI_HDR_Night_Sky_02430b3e',
    'MI_Atmospheric_MI_Overcast_Sky_384be5f3',
    'MI_Atmospheric_MI_Sky_Sunrise_fbeff943',
    'MI_Atmospheric_MI_Sky_Sunset_02_2aa2527e',
    'MI_Atmospheric_MI_Sky_Sunset_9ed988a9',
    'MI_Atmospheric_MI_Sky_Sunshine_01951044',
    'MI_Atmospheric_MI_Sky_Sunshine_02_499567d3',
)}
OLD_SKY=WEATHER+'M_Atmospheric_M_Cubemap_Sky_Material_c3b1beab'
SKY_KINDS={OLD_TABLE:'WeatherPresentationAssets', OLD_SKY:'Material',
           **dict.fromkeys(OLD_INSTANCES,'MaterialInstanceConstant')}
UDS='/Game/UltraDynamicSky/Blueprints/Ultra_Dynamic_Sky'
WET='/Game/Weather/WeaponWetIndex20261017/DA_WeaponWetIndex'
SKY_PINS={UDS,WET,'/Game/UltraDynamicSky/Blueprints/Ultra_Dynamic_Weather',
          WEATHER+'NS_Natural_RoofDrips', WEATHER+'NS_Natural_SurfaceSplashes',
          '/Game/Weather/RainVisibility/M_SparsePuddles'}


def sky_anchor(name):
    return WET if name == OLD_TABLE else UDS

M14='/Game/Monsters/SpiralPillarM14/'
CLAYMORE='/Game/Weapons/HighlandClaymore20260922/'
FEATHER=CLAYMORE+'GaleFeather20261107/'
LEGACY_WING={
    CLAYMORE+'GaleWing20261107/Materials/M_GaleWing_Broadblade_Steel':FEATHER+'Materials/M_GaleFeather_Atelier',
    CLAYMORE+'GaleWing20261107/Materials/M_GaleWing_Broadblade_Polish':FEATHER+'Materials/M_GaleFeather_BladeSeat',
}
FEATHER_PINS=set(LEGACY_WING.values()) | {
    FEATHER+'Meshes/SM_GaleFeather_'+variant for variant in ('Native','Ridge','Broadblade')}
PAIRS={
    M14+'SK_M14_HardwareSeams_v13': M14+'Animations/A_M14_TrunkSlam_v13',
    M14+'SK_M14_XPBDCorpse_v17': M14+'DA_M14_XPBDCorpse_v17',
    M14+'SK_M14_XPBDCorpse_v18': M14+'DA_M14_XPBDCorpse_v18',
}


def owners(name):
    if name in OLD_INSTANCES: return {OLD_TABLE}
    if name == OLD_SKY: return OLD_INSTANCES | {OLD_TABLE}
    return {PAIRS[name]} if name in PAIRS else set()


def review_order(name):
    return (2 if name==OLD_SKY else int(bool(owners(name))),name)
SCENE=('WorldGeneration','ForestPathStudy','Building','Props','EasyBuildingSystem','Clearwater',
       'RuralAustralia','EasyBiomes','Weather','Fluids','SoulCity','UltraDynamicSky','NiagaraExamples',
       'Realistic_Starter_VFX_Pack_Vol2')
TUNNEL='/Game/ForestPathStudy/VillageRegion/QuarryCavern/'
TOKEN=re.compile(r'/Game/[A-Za-z0-9_/-]+')
# These consumers implement the live composite paths for each reviewed branch.
# Edited loaders must be reviewed again before we drop their predecessors.
WATCH={
    'OldSky':('FPSUDSBridgeComponent.cpp','WeatherViewEffectsComponent.cpp','Water/GardenWeather.cpp'),
    'Saiga':('Weapons/Saiga12KAttachments.h','Weapons/Saiga12KWeaponAssets.h'),
    'G18':('Weapons/G18WeaponAssets.h','Weapons/LonePistolTwoHandAssets.h'),
    'A762':('Weapons/A762WeaponAssets.h','Weapons/A762Attachments.h'),
    'Grip':('Weapons/ResonanceGripAssets.h',),
    'GaleWing':('Weapons/GaleWingGuard.h',),
    'Hammer':('Weapons/ModularSwordVisual.cpp',),
    'Staff':('Dungeons/AuthoredDungeonGenerator.cpp','Monsters/MonsterPreloadRegistry.cpp'),
    'Rootseer':('Monsters/RootseerLordMonster.cpp','Monsters/MonsterPreloadRegistry.cpp'),
    'M14':('Monsters/SpiralPillarM14.cpp','Monsters/M14SoftBodyDeath.cpp'),
    'Maze':('Dungeons/HedgeMazeDungeonGenerator.cpp','Dungeons/HedgeMazeTransitionTemplates.cpp'),
    'Mine':('Dungeons/MineCavernDungeonGenerator.cpp',),
    'Wall':('WorldGeneration/VillageMasonry.h','WorldGeneration/HighVillageDefense.cpp',
            'WorldGeneration/HighVillageCollapse.cpp','WorldGeneration/TemperateVillagePerimeter.cpp'),
    'Resident':('WorldGeneration/WitchHutOutpostSubsystem.cpp',),
    'Forge':('Building/CastingToolRackComponent.cpp',),
}


def domain(p):
    if p.startswith('/Game/Weapons/'): return 'weapon'
    if p.startswith('/Game/Monsters/'): return 'monster'
    if p.startswith(('/Game/Dungeons/',TUNNEL)): return 'dungeon'
    if p.split('/')[2] in SCENE: return 'scene'
    return ''


def route_hashes(root, prefixes, names):
    # An audit code path must not keep itself alive. All non-audit path prefixes
    # from the live inventory participate, even when formed by unrelated modules.
    from prepare_scope import digest
    seeds={}
    consumers={}
    for group,files in WATCH.items():
        h=hashlib.sha256()
        for name in files:
            path=root/'Source/FPSGAME'/name
            h.update((name+':'+(digest(path) if path.is_file() else 'absent')+'\n').encode())
        seeds[group]=h
    def fingerprint(group,package):
        low=package.lower()
        h=seeds[group].copy()
        for i in range(6,len(low)+1):
            prefix=low[:i]
            for consumer in sorted(prefixes.get(prefix,())):
                if consumer not in consumers:
                    src=root/consumer
                    consumers[consumer]=digest(src) if src.is_file() else 'absent'
                h.update((prefix+'@'+consumer+':'+consumers[consumer]+'\n').encode())
        h.update(b'1' if low.rsplit('/',1)[-1] in names else b'0')
        return h.hexdigest()
    return fingerprint


def read_rows(policy):
    seen=set()
    for line in (policy/'QAFieldPackages.tsv').read_text(encoding='utf-8-sig').splitlines():
        if not line or line.startswith('#'):continue
        sha,length,name,kind,branch,anchor,guard=line.split('\t')
        if (not TOKEN.fullmatch(name) or not TOKEN.fullmatch(anchor) or name==anchor or
                name.lower() in seen or not domain(name) or branch not in WATCH or
                not re.fullmatch('[0-9a-f]{64}',sha) or not re.fullmatch('[0-9a-f]{64}',guard)):
            raise ValueError('Invalid field review entry: '+line)
        if not (kind in ('StaticMesh','SkeletalMesh') or
                (branch=='OldSky' and SKY_KINDS.get(name)==kind and anchor==sky_anchor(name)) or
                (kind=='Material' and branch=='GaleWing' and LEGACY_WING.get(name)==anchor) or
                (kind=='AnimSequence' and (name.startswith(('/Game/Weapons/G18/X13_20261218/',
                    '/Game/Weapons/Saiga12K/AKM_R1/')) or name==PAIRS[M14+'SK_M14_HardwareSeams_v13'])) or
                (kind=='M14SoftBodyData' and name in PAIRS.values())):
            raise ValueError('Unsupported review type: '+name)
        seen.add(name.lower())
        yield sha,int(length),name,kind,branch,anchor,guard


def field_plan(root, sizes, paths, explicit, prefixes, stems, roots, never, pins, digest, inside):
    policy=root/'Config/Packaging'
    watch=route_hashes(root,prefixes,stems)
    refs,n,total=scan(root/'Content',sizes,paths)
    rows=list(read_rows(policy))
    field_pins={n for n in (policy/'QAFieldPins.txt').read_text(encoding='utf-8-sig').splitlines()
                if n and not n.startswith('#')}
    if not rows or not field_pins: raise ValueError('Empty field exclusion or protection list')
    pins.update(field_pins)
    pins.update(r[5] for r in rows)
    for p in pins:
        if p not in sizes or inside(p,never) or not TOKEN.fullmatch(p):
            raise ValueError('Missing or excluded field dependency: '+p)
    kept={}
    selected=set()
    result=[]
    # Process the referring assets first. The native registry does this again
    # with all package, searchable-name and management dependencies enabled.
    for sha,length,name,kind,branch,anchor,guard in sorted(rows,key=lambda r:review_order(r[2])):
        links=refs.get(name,set())
        parents=owners(name)
        if name in pins or not inside(name,roots) or inside(name,never):
            kept[name]='pinned or outside current scope'
        elif sizes.get(name)!=length:
            kept[name]='missing or resized'
        elif name in explicit or links - parents:
            kept[name]='literal or embedded reference'
        elif not parents.issubset(selected):
            kept[name]='paired owner retained'
        elif watch(branch,name)!=guard:
            kept[name]='loader or prefix changed'
        elif digest(root/'Content'/(name[6:]+'.uasset'))!=sha:
            kept[name]='package changed'
        else:
            selected.add(name)
            result.append(f'-{length}\t{name}')
    report=dict(reviewed=len(rows),selected=len(result),restored=kept,
                embeddedFiles=n,embeddedBytes=total,protected=len(field_pins),
                selectedByDomain=dict(collections.Counter(domain(n) for n in selected)))
    return result,report,refs
