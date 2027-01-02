"""Author provenance and exact slot coverage for the SW01–SW07 editions. Writes new records only."""
import sys,os,collections,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from sword_sources import *
ADDITIONAL={
    'SW01':['@RuneSwordStarfallGuard20261030/MeshyV2','@RuneSwordStarfallGuard20261030/ImpactRefinementV2',
        '@RuneSwordTwinStarGuard20261030/MeshyV3','@RuneSwordGoldSilver20261030','@RuneSwordFrostMaterial20261101','@TimeSandMaterial20261101','@RuneSword20260913/BackDrawEquipV23'],
    'SW02':['@FrostSwordGrips20260919/long_twohand','@FrostSwordGrips20260919/swift_grip','@FrostSwordGrips20260919/shock_wrap',
        '@StarMarrowBlade20261102','@StarMarrowChargeMotion20261103','@RiftPiercerBlade20261102','@RiftPiercerBlade20261102/InstantThrustV2','@FrostSpiritBurst20260922','@FrostSwordSurfaceFix20260915'],
    'SW03':['GripFinish/Art/ReferenceLeather','RavenQuillGuard','EagleTalonGuard','GuardSeatFinish'],
    'SW04':['@HighlandGaleOathPommel20261106','@HighlandGaleWingFeather20261107','@HighlandBroadbladeGuardFinish20261106','@HighlandOathRune20261106','@HighlandRidgeThrust20261106','ClovenSurface20261002','ClovenSurface20261002/BladeMetal20261002'],
    'SW05':['@ThirdPersonTangDaoWhirlwind20261010'],
    'SW06':['CommonBlades20261005','PanChiFlight20261007','PanChiRelease20261007','PanChiUppercut20261007','SilverCopperFinish','GripFit20261005'],
    'SW07':['ChixiaoShoulderV3/Standard','ChixiaoShoulderV3/LongGrip','@ZhanmadaoDecorationPreservation20261110']}
def approved_source(g):
    k,name,mod,parts,inputs=sources(g)
    existing=set(inputs)
    for fname in ['assemble.py','rebuild.py','sword_sources.py','idle_calibration.json','idle.py','pose_product.py','IdleV5.json']:
        existing.add(rel(HERE/fname))
    # Shared controls are included once as primary sources, with consumers linked by their actual paths.
    for n in ('RuneSwordPresentation.cpp','RuneSwordInspectFeel.h','RuneSwordActions.cpp','RuneSwordWhirlwindFeel.h',
              'RuneSwordChainSlash.cpp','FrostSwordRunes.h','MeleeRuneVisual.cpp','SwordGripClearance.h','GunsmithSystem.cpp'):
        if file(W+n).is_file():existing.add(W+n)
    for n in ('FPSBodySwordMotion.h','FPSBodyMeleeTiming.h','FPSBodySwordPose.inl','FPSPlayerBodyGrip.cpp','FPSBodyHighlandMotion.h'):
        existing.add('Source/FPSGAME/Characters/'+n)
    existing.update(['Docs/Weapons/sword-grip-layout-20261229.md','SourceAssets/GreatswordThrust3P20261209/README.md'])
    existing.update(('Tools/Weapons/SwordIdleUpgrade_20261224/'+n)for n in ('README.md','author_all_v5_ue_clips.py','solve_all7_idle_digits.py','import_v5_sword_idle_ue5.py'))
    existing.update(('Tools/Weapons/TwoHandedMeleeCombatFix_20261225/'+n)for n in ('extract_ue_tracks.py','fix_sword_combat_clips.py','import_2h_combat_fix_ue5.py'))
    existing.update((V5+n)for n in ('ForgedSteelGreatsword_KuboldIdle_V5.blend','ue5_cold_verify_report.json'))
    existing.update(CAT+stem+'-modules.json' for stem in KEYS.values())
    # Use the actual shared mount and pommel definitions, not a guessed prefix or host material.
    if g=='SW01':
        existing.update(rel(HERE/n)for n in ['B04.json','B04.md','inspect_chain.py','isolated_inspect.py'])
    notes=PRIMARY[g]+ADDITIONAL[g]
    if g=='SW01':notes+=['@SixSharedSwordPommels20260920','@SharedSwordPommels20260920','@SharedSwordGrips20260927']
    chosen={}
    for sub in notes:
        path=folder(g,sub)
        if not path.is_dir():continue
        physical=path.resolve()
        need(physical.is_relative_to(SS)or physical.is_relative_to(DATA/'ArtProduction/SourceAssets/Weapons'),path)
        for candidate in [physical,physical/'Export',physical/'Original']:
            if not candidate.is_dir()or candidate.resolve()!=candidate:continue
            for q in candidate.iterdir():
                if not q.is_file() or q.resolve()!=q:continue
                if q.suffix.lower()not in ('.fbx','.py','.json','.md','.glb','.blend','.txt'):continue
                if q.suffix.lower()=='.txt' and not re.search('license|attribution',q.name,re.I):continue
                if re.search('build-|preview|render|review|concept|capture|temporary|diagnose|probe|comparison|process|check_|verification|\\.001\\.|menuicon|icon_|^icon|_icon|close_for|compile_|audit|save_review',q.name,re.I):continue
                if q.suffix.lower()=='.fbx' and q.stem.startswith('SM_')and q.stem not in exact_stems[g] and 'JunctionV5'not in q.stem and q not in {file(v['source'])for v in parts.values()}:continue
                chosen[rel(q)]=rel(physical)
    existing.update(chosen)
    verified=load(WORK/'Build02'/g/'result.json')
    assembly=load(WORK/'Build02'/g/'assembly.json')
    packages={}
    for s in sorted(set(re.findall('/Game/[A-Za-z0-9_/\\-]+',json.dumps(assembly['slots'])))):
        physical=file('FData/Content/'+s[6:]+'.uasset')
        if physical.with_suffix('').is_dir():continue
        need(physical.is_file()and physical.resolve()==physical,s)
        packages[s]=sha(physical)
    for path in existing:need(file(path).is_file()and file(path).resolve()==file(path),path)
    references=load(HERE/'IdleV5.json')
    selected={n:v for n,v in references['hosts'].items()if n.startswith(g+'_')}
    fields={'code':g,'id':k,'weapon':k,'title':name,'inputs':sorted(existing),'retire':[],
        'recipe':load(WORK/'Build02'/g/'assembly-inputs.json'),'reconstructed':verified,
        'pose_reference':selected,'slots':verified['catalog'],'guards':{n:s['mesh_by_blade']for n,s in assembly['slots']['guard'].items()if s.get('mesh_by_blade')},
        'anchor_cases':assembly['grip_poses'],'grips':assembly['grips'],'blades':assembly['blades'],
        'package_sha256':packages,'catalog_source':mod,'long_grip_profile':load(file(V5+'ue_import_receipt_v5.json'))['long_grip_profile']['asset'],
        'shared_owner':'SW01','interface':assembly['interface'],'tools':{n:sha(file(n))for n in sorted(existing)if n.endswith('.py')},
        'command':'python -I -B -X utf8 '+rel(HERE/'rebuild.py')+' NEW_LABEL '+g,
        'idle_command':'python -I -B -X utf8 '+rel(HERE/'idle.py')+' NEW_IDLE_LABEL',
        'authoring_scope':'Weapon-local source geometry, standard and long grips, Pojun for SW07, modular seat and hand controls, extracted standard V5 pose with per-host IK targets. Current UE poses, LOD and materials remain in their own original packages.',
        'runtime_tested':False}
    return fields
if __name__=='__main__':
    exact_stems={}
    for g in KEYS:
        s=load(WORK/'Build02'/g/'assembly.json')['slots']
        exact_stems[g]={w.split('/')[-1] for w in re.findall('/Game/[A-Za-z0-9_/\\-]+',json.dumps(s))}
    rows=[]
    for g in KEYS:
        x=approved_source(g)
        print(g,len(x['inputs']),sum(file(n).stat().st_size for n in x['inputs'])>>20,len(x['package_sha256']),flush=True)
        rows.append(x)
    if '--write'in sys.argv:
        for g,x in zip(KEYS,rows,strict=True):save(HERE/(g+'.json'),x)
