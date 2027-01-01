import csv,sys
from collections import Counter,defaultdict
from prepare_scope import *

wd=PROJECT/'Work/QACookScope'/sys.argv[1]
snapshot=json.loads((wd/'registry.json').read_text(encoding='utf-8'))
sizes,paths,aux,links=inventory()
explicit,prefixes,stems=references(paths,aux)
reg=snapshot['packages']
for name in reg:
    paths.setdefault(name.lower(),name)
graph={paths[k.lower()]:{paths[t.lower()] for t in deps if t.lower() in paths and t.lower()!=k.lower()}
       for k,(kind,deps) in reg.items()}
types={paths[k.lower()]:kind for k,(kind,deps) in reg.items()}
incoming=set().union(*graph.values())
ini=(wd/'DefaultGame.before.ini').read_text(encoding='utf-8-sig')
ac=rules(ini,'DirectoriesToAlwaysCook')
maps=set(rules(ini,'MapsToCook'))
nc={k.lower() for k in rules(ini,'DirectoriesToNeverCook')}
roots={k.lower() for k in ac}
byfolder=defaultdict(set)
for name in sizes:
    for parent in ancestors(name.lower()):
        if parent in roots:
            byfolder[parent].add(name)
blocked={p for p in sizes if inside(p,nc)}
forced=set().union(*byfolder.values())-blocked
if not forced or not maps: raise ValueError('Empty directory or map scope')
missing=forced-graph.keys()
if missing: raise ValueError(('Missing registry rows, refresh snapshot',len(missing),sorted(missing)[:3]))
def reach(start):
    seen=set(start)
    queue=list(start)
    while queue:
        for n in graph.get(queue.pop(),()):
            if n not in seen:
                seen.add(n)
                queue.append(n)
    return seen
def size(names):
    return sum(sizes.get(k,0) for k in names)
def write_table(name,head,rows):
    with (wd/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(head)
        w.writerows(rows)

# No references from any package, even non-release maps and project plugins.
# A mesh must belong to an explicitly reviewed historical family. No broad exclusion.
families = (
    PACK+'ArcaneTemplar',PACK+'ContactFit',PACK+'PhysicsContactFit',PACK+'ModernTactical',
    PACK+'ST6Tactical',PACK+'CarrierR5',PACK+'KnightPlate',PACK+'HeavyVest',PACK+'SteelChainmail',
    PACK+'PriestessGuard',PACK+'ArchmageRobe',
    *(WEAR+x for x in (
        'BeltAtelier20261216/Arcane/', 'BeltAtelier20261216/Melee/','BeltAtelier20261216/Quiver/',
        'BeltAtelier20261216/Tactical/','BeltOutfitFit20261206/', 'KaitlinPlayer20261023/Backpacks/',
        'ModernTacticalSet20261113/', 'HeavyTacticalSet20261207/', 'WorkwearSet20261024/',
        'RangerLeatherPants20261021/','FieldRangerTop20261020/','GloveCompanionDetail20260928/',
        'ST6LowerDetail20261024/','ST6TacticalSet20261206/','KnightPlateSet20261201/',
        'SteelChainmailSet20261205/','ChainmailInterlace20260929/','ChainmailSharedSway20260929/',
        'FieldSweaterKnit20260929/','GarmentSleeveRepair20261018/')),
)
wear_evidence=set()
for report in ('Close27/meshes.csv','Hand27/models.csv','Hand27/harnesses.csv'):
    data=Path('F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry',report).read_text(encoding='utf-8-sig')
    wear_evidence.update(paths[m[0].lower()] for m in GAME.finditer(data) if m[0].lower() in paths)
protect_live=reach(set(explicit)|wear_evidence|maps)
candidates={k for k in forced-incoming-protect_live if k.startswith(families)
    and types[k] in ('StaticMesh','SkeletalMesh') and not protected(k,explicit,prefixes,stems)}
# Do not auto-select a future mesh or unilaterally modify the project. Outputs are proposals in Work.
wp={k for k in sizes if k.startswith(('/Game/__ExternalActors__/','/Game/__ExternalObjects__/'))
    and any(m[6:].lower()+'/' in k.lower()+'/' for m in maps)}
baseline=reach(forced|maps|wp)
required={k for k in (wd/'RequiredRuntime.before.txt').read_text(encoding='utf-8-sig').splitlines() if k.startswith('/Game/')}
other=set(explicit)-baseline
skip=re.compile(r'Commandlet|Diagnosis|Diagnostic|Capture|Audit|Probe|Development/|Authoring|SceneSpawnValidation|apartment_furniture_rest\.json|/furniture_rest\.json',re.I)
extra={n for n in other-required if types.get(n)!='World' and not n.startswith(('/Game/Tests/','/Game/GameMaps/','/Game/Developers/'))
       and any(not skip.search(f) for f in explicit[n])}
# Explicitly reviewed runtime constructors. Directory comparisons, editor rebake
# destinations and weapon preloader scan roots are not blanket load requests.
templates={
    'LMG201Attachments.h': r'Weapons/LMG201/((Accessories22|Magazine24|ClothReload44|BeltFeed08)/Animations/.+|Accessories22/Meshes/SM_LMG201_.+)',
    'M24Attachments.cpp': r'Weapons/M24/((MotionMagazine20261027|MotionPolish20261027|Surface20261027)/SM_M24_.+|RailSeats20261106/Meshes/SM_M24_.+|(Hold20261027|MotionMagazine20261027)/Animations/A_M24_.+)',
    'PistolDualEquipment.cpp': r'Weapons/DualPistolQuickCombat20260920/SpinRecoveryV5/.+/Animations/A_.+',
    'KukriRhythm.h': r'Weapons/Kukri20261020/Animations/A_.+',
    'CommonHK416Parts.h': r'Weapons/CommonHK41620260930/Meshes/SM_.+',
    'KVScopeAssets.h': r'Weapons/KVScope20261019/SM_KVScope_.+',
    'M4MuzzleVisual.cpp': r'Weapons/M4MuzzlesV1/SM_M4_.+',
    'OwnedAKPreload.cpp': r'Weapons/RifleQuickMelee20260919/AKM/.+',
    'FPSImpactFXSubsystem.cpp': r'Weapons/GunplayFX/Impacts/(Blood/)?[^/]+',
    'HangingBellM09.cpp': r'Monsters/HangingBellM09/Audio/AudioV1/S_M09_.+',
    'NurseZombie.cpp': r'Monsters/Shared/HumanoidAudioV1/S_Humanoid_.+',
    'ColdSteelVillageTree.cpp': r'(ColdSteelUI/OutpostUpgrades|UI/VillageConstruction)/[^/]+',
    'ForestCourtyardShrubs.cpp': r'(UnrealNormandy/StaticMeshes/SM_PlantType[ABC]_0[012]A|WorldGeneration/TemperateHills/EcologyUpgrade/Materials/MI_Leaf_[a-f0-9]+)',
    'StableMarketShowcaseSubsystem.cpp': r'WorldGeneration/TemperateHills/VillageStable/Horses/Animations/.+',
    'VillageHotOil.cpp': r'WorldGeneration/TemperateHills/HotOil/[^/]+',
}
matched={}
for src,expression in templates.items():
    regex=re.compile('/Game/'+expression,re.I)
    for n in sizes.keys()-baseline-blocked-required:
        if not regex.fullmatch(n):continue
        if src=='ForestCourtyardShrubs.cpp' and n.split('/')[-1] not in (PROJECT/'Source/FPSGAME/WorldGeneration'/src).read_text(encoding='utf-8'):continue
        matched[n]=src
extra.update(matched)
write_table('templates.csv',['package','consumer'],sorted(matched.items()))
pins=required|extra
if (pins&blocked or candidates&pins or pins-sizes.keys()): raise ValueError("Scope conflict")
new=reach((forced-candidates)|pins|maps|wp)
assert not (candidates&new)
assert not (protect_live & baseline - new)
write_table('dynamic.csv',['package','state','sources'],
    ((n,'pin' if n in pins else 'manual-review' if n in other else 'covered',' | '.join(sorted(files)))
     for n,files in sorted(explicit.items())))
write_table('prefixes.csv',['prefix','sources'],((p,' | '.join(sorted(f))) for p,f in sorted(prefixes.items())))
write_table('review.csv',['package','class','source_bytes','state'],((n,types[n],sizes[n],
    'reviewed-retired' if n in candidates else 'literal' if n in explicit else 'incoming' if n in incoming
    else 'retained-dynamic-or-unknown') for n in sorted(forced)))
write_table('pinned.csv',['package','source_bytes'],((n,sizes[n]) for n in sorted(pins)))
seen=set()
rows=[]
for idx,d in enumerate(ac):
    name=d.lower()
    parent=next((p for p in ancestors(name) if p in roots),'')
    rule='duplicate' if name in seen else ('covered-by-parent' if parent else 'root')
    seen.add(name)
    group=byfolder[name]-blocked
    rows.append((idx+1,d,rule,parent,len(group),size(group),len(group&explicit.keys()),len(group&incoming),
                 len(group&candidates),size(group&candidates),len(byfolder[name]&blocked),len(group&new)))
write_table('directories.csv',['row','path','rule','parent','packages','source_bytes','literal','incoming','reviewed','reviewed_bytes','never','kept'],rows)
stats=dict(batch=snapshot['batch'],inputRows=len(ac),uniqueRoots=len(roots),top=sum(r[2]=='root' for r in rows),
           nested=sum(r[2]=='covered-by-parent' for r in rows),duplicates=len(ac)-len(roots),
           diskPackages=len(sizes),registryPackages=len(reg),anchors=len(maps),junctions=links,
           forced=len(forced),forcedBytes=size(forced),liveWearEvidence=len(wear_evidence),
           reviewed=len(candidates),reviewedBytes=size(candidates),pins=len(pins),supplement=len(extra),
           fallbackReferences=sorted(other-pins),added=len((new-baseline)&sizes.keys()),addedBytes=size(new-baseline),
           resultingNetSourceDelta=size(baseline)-size(new),protectedLost=sorted((protect_live & baseline)-new),
           excludedLive=sorted(blocked&protect_live),missingRegistry=sorted(sizes.keys()-set(graph)))
(wd/'summary.json').write_text(json.dumps(stats,indent=2,ensure_ascii=False),encoding='utf-8')
(wd/'QADynamicPackages.txt').write_text('# Specific runtime dependencies outside the explicit map and directory graph.\n'+'\n'.join(sorted(extra))+'\n',encoding='utf-8')
print({k:v for k,v in stats.items() if not isinstance(v,(list,dict))},flush=True)
if '--hash' in sys.argv:
    with (wd/'QAReviewedMeshes.tsv').open('w',encoding='utf-8',newline='\n') as f:
        f.write('# sha256\tbytes\tpackage | Frozen historical clothing meshes. Unknown or changed packages stay in scope.\n')
        for n in sorted(candidates):
            path=CONTENT/(n[6:]+'.uasset')
            if path.stat().st_size!=sizes[n]:raise ValueError('Changed during review: '+n)
            f.write(f'{digest(path)}\t{sizes[n]}\t{n}\n')
