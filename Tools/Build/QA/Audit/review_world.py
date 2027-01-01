"""Generate proposals in a fresh Work batch only. No asset saves or project edits."""
import argparse
import collections
import csv
import json
from pathlib import Path
import re

import prepare_scope as base
from embedded_paths import scan
from world_scope import domain, route_hashes, M14, PAIRS, TUNNEL, WATCH, LEGACY_WING, FEATHER_PINS
from world_scope import SKY_KINDS, SKY_PINS, sky_anchor, review_order, owners as private_owners

W='/Game/Weapons/'
M='/Game/Monsters/'
H='/Game/Dungeons/HedgeMaze/'
T='/Game/WorldGeneration/TemperateHills/'
B='/Game/Props/CastingStation20260926/'
S12=W+'Saiga12K/'
HAMMER=W+'ThunderGodHammer20261028/'
CASTLE=T+'HighVillageDefense/ChapelGatehouse/'
SQ=CASTLE+'SquareKeep/'
SPRING=W+'ResonanceGrip_20261220/Meshes/SM_HRX8M_'


def replacement(p,kind):
    """Route selected by a live consumer. Existence, links and references are checked separately."""
    leaf=p.rsplit('/',1)[-1]
    if SKY_KINDS.get(p)==kind and p in SKY_KINDS:
        return 'OldSky',sky_anchor(p)
    if kind=='Material' and p in LEGACY_WING:
        return 'GaleWing',LEGACY_WING[p]
    if kind=='AnimSequence':
        if p.startswith(W+'G18/X13_20261218/'):
            return 'G18',p.replace('/X13_20261218/','/X13_R2_20261218/')
        if p.startswith(S12+'AKM_R1/Animations/'):
            return 'Saiga',S12+'AKM_R2/base/'+leaf.replace('A_S12K_AKM_','A_S12K_base_')
    if p in PAIRS or p in PAIRS.values():
        if 'XPBDCorpse' in leaf: return 'M14',p[:-2]+'19'
        if kind=='AnimSequence':return 'M14',M14+'Animations/A_M14_TrunkSlam_v22'
        return 'M14',M14+'SK_M14_SupportSkin_v15'
    if kind not in ('StaticMesh','SkeletalMesh'):
        return
    if p.startswith(S12) and re.fullmatch(r'(Common20261017/Meshes|Refined20261017/Attachments|SurfaceRebuild20261018/Attachments|Closure20261018/Attachments)/SM_Saiga12K_\w+',p[len(S12):]):
        return 'Saiga',S12+'Detail20261018/Attachments/'+leaf
    if p.startswith(S12+'Closure20261018/') and leaf in ('SK_Saiga12K_Manny','SK_Saiga12K_OrientationCandidate'):
        return 'Saiga',S12+'Detail20261018/SK_Saiga12K_Manny'
    if re.fullmatch(r'/Game/Weapons/A762/(Refinement0[1-4]/Before|ReceiverGrip20261001/Meshes|GripClearance20261001)/SK_A762_Manny(_R0[89])?',p):
        return 'A762',W+'A762/Integrated20260920/SK_A762_Manny'
    if p.startswith(W+'ResonanceGrip20260913/FourFingerR2/'):
        gun=leaf.removeprefix('SM_R2_').removesuffix('_angled')
        key,i=gun.rsplit('_',1)
        key={'m4a1':'M4','pkm_lowpoly':'PKM','m16a2':'M16_R3_0','saiga12k':'Saiga12K','super90':'Super90'}.get(key,key.upper())
        if key=='ASH12' and i!='0':key+='_G'+i
        return 'Grip',SPRING+key
    if p.startswith(HAMMER) and leaf.startswith('SM_ThunderGodHammer_head_mount_'):
        sub=p[len(HAMMER):]
        if sub.startswith(('SeatInlaidC6/Meshes/','CommonSeatsStructuralV7/Meshes/')):
            if 'ribbed_light' in leaf:
                return 'Hammer',HAMMER+'LightSeatWindowFixV8/Meshes/SM_ThunderGodHammer_head_mount_ribbed_light_V8'
            if sub.startswith('SeatInlaidC6/Meshes/'):
                return 'Hammer',HAMMER+'CommonSeatsStructuralV7/Meshes/'+leaf+'_V7'
        if sub.startswith(('GuanLeiClosedCrownV12/Meshes/','GuanLeiReturnC8/Meshes/')):
            return 'Hammer',HAMMER+'GuanLeiClosedCrownV12/MeshyV13/Meshes/SM_ThunderGodHammer_head_mount_guan_lei_seat_V13'
        if sub.startswith(('JiLeiSeatV1/Meshes/','JiLeiInlaidLightningV14/Meshes/')):
            return 'Hammer',HAMMER+'JiLeiInlaidLightningV14/MeshyV15/Meshes/SM_ThunderGodHammer_head_mount_ji_lei_seat_V15'
    if p.startswith(M):
        role=p[len(M):].split('/')[0]
        staff={'EcologyGardener':'V02/SK_EcologyGardener_V02','HandBrain':'CombatR2/SK_HandBrain_R2',
               'FacelessSecurity':'SK_FacelessSecurity_V13','FacelessReceptionist':'SK_FacelessReceptionist_V05',
               'FacelessResearcher':'SK_FacelessResearcher_V05','CargoPorter':'SK_CargoPorter_V01',
               'CargoTechnician':'SK_CargoTechnician_V01'}
        if role in staff and kind=='SkeletalMesh' and re.fullmatch(
                r'SK_(EcologyGardener_V01|HandBrain_StyleV1|FacelessSecurity_V0[78]|(FacelessSecurity|FacelessReceptionist|FacelessResearcher|CargoPorter|CargoTechnician)_(Body|Clothing)(_V\d+)?)',leaf):
            return 'Staff',M+role+'/'+staff[role]
        if leaf=='SM_SecurityServiceCap_V11':return 'Staff',p[:-2]+'14'
        if role=='RootseerLord' and re.fullmatch('SK_RootseerLord_RootedV1[123]',leaf):
            return 'Rootseer',M+'RootseerLord/Meshes/SK_RootseerLord'
    if p.startswith(H):
        # Catalog and template membership, not a revision number, decides whether
        # a mesh remains live. The anchor is the current kit, not a redirect.
        sub=p[len(H):].split('/')[0]
        if sub=='BrokenWingCourtR1':return 'Maze',H+'BrokenWingCourtR2/SM_BW_Plinth'
        if sub=='PlanA27':
            return 'Maze',H+'PlanA38/Meshes/SM_HM_A38_CrumbA'
        if sub in ('Meshes','MeshesV6','MeshesV7','MeshesV8','MeshesV9','MeshesV10','MeshesV12','MeshesV18',
                   'PlanA19','PlanA20','PlanA21','PlanA22','PlanA23','PlanA24','PlanA25'):
            return 'Maze',H+'PlanA53/Meshes/SM_HM_A53_Crown0'
    if p.startswith(TUNNEL) and (leaf in ('SM_CAV_R8_CampTerrain','SM_CAV_R10_Mine01Terrain','SM_CAV_R11_Mine02Terrain',
            'SM_CAV_R12_BossArenaTerrain','SM_CAV_VDB_Room1_Camp')):
        return 'Mine',TUNNEL+'TransitionRooms/Meshes/'+leaf+'_Mod'
    if p.startswith(T+'HighVillageDefense/') and p.count('/')==(T+'HighVillageDefense/').count('/'):
        if leaf=='SM_HighWall':return 'Wall',CASTLE+leaf
        for side in ('West','East'):
            if leaf in ('SM_HighPortal'+side,'SM_HighPortalGallery'+side):
                return 'Wall',SQ+'SM_HighPortalGallery'+side
            if leaf=='SM_IronGrille'+side:return 'Wall',SQ+'SM_GateWroughtGrille'+side
    # The ReliefMeshes variants are also the only incoming edges of some
    # original masonry packages. Never retire them as single-file candidates.
    if p in (T+'AbandonedVillage/MillKeeper/SK_MillKeeper_Base',T+'VillageWarehouse/Keeper/SK_WarehouseKeeper_Base'):
        return 'Resident',p.removesuffix('_Base')
    if p==T+'VillageMagicShop/Characters/Researcher/Outfit/SK_Researcher_Outfit':
        return 'Resident',T+'VillageMagicShop/Characters/Researcher/Female/SK_FemaleResearcher'
    if p.startswith((B+'RealismV5/Before/',B+'RealismV5/BeforeWindV7/',B+'RealismV5/BeforeRackV6/')):
        return 'Forge',B+leaf


def closure(roots,graph):
    todo=list(roots)
    visited=set(todo)
    while todo:
        for item in graph.get(todo.pop(),()):
            if item not in visited:
                visited.add(item)
                todo.append(item)
    return visited


def write(work,file,columns,rows):
    with (work/file).open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(rows)


def run(work):
    snapshot=json.loads((work/'registry.json').read_text(encoding='utf8'))
    sizes,paths,aux,links=base.inventory()
    explicit,prefixes,stems=base.references(paths,aux)
    fingerprint=route_hashes(base.PROJECT,prefixes,stems)
    for group,sources in WATCH.items():
        for file in sources:
            assert (base.PROJECT/'Source/FPSGAME'/file).is_file(), (group,file)
    ini=(work/'DefaultGame.before.ini').read_text(encoding='utf-8-sig')
    roots={k.lower() for k in base.rules(ini,'DirectoriesToAlwaysCook')}
    never={k.lower() for k in base.rules(ini,'DirectoriesToNeverCook')}
    maps=set(base.rules(ini,'MapsToCook'))
    force={p for p in sizes if base.inside(p,roots) and not base.inside(p,never)}
    reg=snapshot['packages']
    for p in reg:paths.setdefault(p.lower(),p)
    graph={paths[p.lower()]:{paths[k.lower()] for k in deps if k.lower() in paths and k.lower()!=p.lower()}
           for p,(_,deps) in reg.items()}
    kinds={paths[p.lower()]:kind for p,(kind,_) in reg.items()}
    incoming=collections.defaultdict(set)
    for p,deps in graph.items():
        for k in deps:incoming[k].add(p)
    scope={p for p in force if domain(p)}
    if not scope or scope-graph.keys():raise ValueError('Missing registry entries, refresh snapshot')
    embedded,count,scanned=scan(base.CONTENT,sizes,paths)
    owners={n for n in graph if kinds[n]=='AuthoredDungeonGenerator' and '/L_Dungeon_Randomized/' in n}
    if not owners:raise ValueError('Missing serialized facility generator')
    facility={n for n,origins in embedded.items() if origins&owners}
    if not any('/FacilityBlackoutR9/' in n for n in facility):raise ValueError('No facility catalog path evidence')
    existing=base.read_pins()|maps
    old={r.split('\t')[-1] for r in (work/'QAReviewedMeshes.tsv').read_text().splitlines() if r and r[0]!='#'}
    baseline=closure((force-old)|existing|SKY_PINS,graph)
    serialize={n for n,origins in embedded.items() if origins&baseline and n in sizes}
    missing=serialize-baseline
    critical={n for n in serialize if n in scope and (n not in incoming or n in facility)}
    critical.update(missing)
    critical.update(FEATHER_PINS)
    critical.update(SKY_PINS)
    # The remaining catalogues are replicated as roles/IDs, not object pointers.
    for p,sources in explicit.items():
        if p in scope and any(s.endswith(('hedgemaze_catalog.json','hedgemaze_transition_rooms.json',
                'hedgemaze_theme_anchors.json','mine_cavern_catalog.json','mimic_caller_hosts.json','MonsterPreloadRegistry.cpp',
                'AuthoredDungeonGenerator.cpp')) or '/Multiplayer/' in s for s in sources):
            critical.add(p)
    for p in scope:
        if (p.startswith((S12+'AKM_R2/',W+'G18/X13_R2_20261218/',W+'G18/DualActions_20261218/',
                         W+'TacticalDevices20260913/DirectFit20261219/',W+'M16A2/MW19_R1/',W+'A762/Accessories05/',
                         T+'HighVillageDefense/ChapelGatehouse/',T+'HighVillageDefense/Searchlight12/',T+'OldChapel/Meshes/',
                         M+'RootseerLord/DeathDebris/',M+'RootseerLord/Meshes/SM_',M14+'SK_M14_XPBDCorpse_v19'))
                and kinds[p] in ('AnimSequence','SkeletalMesh','StaticMesh')):
            critical.add(p)
    critical.update(p for p in scope if kinds[p]=='Blueprint' and p.startswith(M))
    critical.add(M14+'DA_M14_XPBDCorpse_v19')
    live=closure(set(explicit)|existing|critical|{p for p in graph if kinds[p]=='World' or '/__External' in p},graph)
    candidates={}
    rows=[]
    counters=collections.defaultdict(collections.Counter)
    for p in sorted(scope,key=review_order):
        parents=private_owners(p)
        kind=kinds[p]
        route=replacement(p,kind)
        anchor=''
        family=''
        if p in existing or p in critical:reason='runtime-pin'
        elif p in explicit:reason='explicit-load'
        elif not parents.issubset(candidates):reason='kept-owner'
        elif embedded.get(p,set())-parents:reason='embedded'
        elif incoming[p]-parents:reason='referenced'
        elif p in live:reason='reachable'
        elif not route:reason='dynamic-or-unconfirmed'
        else:
            family,anchor=route
            if (p==anchor or anchor not in baseline or anchor not in sizes or
                    (family!='OldSky' and kinds.get(anchor)!=kind)):
                reason='unproven-replacement'
            else:
                reason='reviewed'
                candidates[p]=(family,anchor)
        counters[domain(p)][reason]+=1
        rows.append((domain(p),p,kind,sizes[p],reason,family,anchor,len(incoming[p]),len(embedded.get(p,[]))))
    anchors={a for f,a in candidates.values()}
    critical.update(anchors)
    if set(candidates)&critical or critical-sizes.keys():raise ValueError('Invalid branch protection')
    for p in candidates:
        assert not (incoming[p]-candidates.keys())
    final=closure((force-old-candidates.keys())|critical|existing,graph)
    assert not (final&candidates.keys()) and baseline-final==set(candidates)
    assert not ((baseline&live)-final)
    # Per-file current review. No automatic publication, no registration of future siblings.
    with (work/'QAFieldPackages.tsv').open('w',encoding='utf-8',newline='\n') as f:
        f.write('# SHA256\tbytes\tpackage\tclass\tbranch\tlive-anchor\troute-signature\n')
        for p,(family,anchor) in candidates.items():
            src=base.CONTENT/(p[6:]+'.uasset')
            if src.stat().st_size!=sizes[p]:raise ValueError('Modified during audit: '+p)
            f.write('\t'.join((base.digest(src),str(sizes[p]),p,kinds[p],family,anchor,fingerprint(family,p)))+'\n')
    (work/'QAFieldPins.txt').write_text('# Directory staging cannot infer these runtime, observer and serialized roles.\n' +
        '\n'.join(sorted(critical-existing))+'\n',encoding='utf-8')
    write(work,'packages.csv',('domain','package','class','sourceBytes','decision','family','anchor','referrers','embeddedIn'),rows)
    write(work,'embedded.csv',('package','source','alreadyCovered'),
          ((p,' | '.join(sorted(embedded[p])[:6]),p in baseline) for p in sorted(serialize)))
    write(work,'prefixes.csv',('prefix','consumers'),((k,' | '.join(sorted(v))) for k,v in sorted(prefixes.items())))
    def byte_count(names):return sum(sizes.get(p,0) for p in names)
    by_domain={}
    for tag in sorted(counters):
        names={p for p in scope if domain(p)==tag}
        group=names&candidates.keys()
        by_domain[tag]=dict(total=len(names),inputBytes=byte_count(names),decisions=dict(counters[tag]),
            reviewed=len(group),reviewedBytes=byte_count(group))
    result=dict(batch=snapshot['batch'],disk=len(sizes),registry=len(graph),forced=len(force),scope=len(scope),
                domains=by_domain,links=links,scannedFiles=count,scannedBytes=scanned,embeddedPaths=len(embedded),
                facilities=len(facility),facilityR9=len([n for n in facility if '/FacilityBlackoutR9/' in n]),
                supplemental=len(critical-existing),embeddedAdditional=len(missing),reviewed=len(candidates),
                reviewedBytes=byte_count(candidates),restoredDependencies=len(final-baseline),
                restoredBytes=byte_count(final-baseline),netSourceBytes=byte_count(baseline)-byte_count(final),
                outsidePlanLost=sorted((baseline-final)-candidates.keys()),liveLost=sorted((baseline&live)-final),
                originalWearableCount=len(old),realCook=False)
    (work/'review.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('batch')
    batch=parser.parse_args().batch
    if not re.fullmatch(r'[\w-]+',batch): raise ValueError('Invalid Work batch')
    run(base.PROJECT/'Work/QACookScope'/batch)
