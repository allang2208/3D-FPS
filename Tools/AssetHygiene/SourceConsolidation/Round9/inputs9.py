"""Independent backups for upstream material, split weapon animation routes and shared baseline."""
from r9 import *
import zlib
UE=F.parents[1]/'Content'
sharedRig=load(D/LIB/'Editions/GripsCollection_20261229.json')['shared']
if len(sharedRig)!=8:raise RuntimeError('Changed library manifest')
SOURCES={
 'Core':"""AKMSoviet20260911 ArmsRepair20260909/Integrated/SK_AKM_HandsRepair_Source.blend M4TacticalToss20260910
 M4SlapImpact20260910 M4ContactImpact20260910 M4DrumContact20260910 M4WrapGrip20260910/M4_Hand_MAT_Editable.blend
 AKMReplacement LargeDrumUpgrade20260920 M4Replacement/SK_M4_Candidate_Source.blend""",
 'Motion':"""RifleMagazineGrip20260922/IndexClearanceV4 ExtMagPattern20260919
 ExtMagContinuity20260919/AKM_ExtMag_Continuous_Editable.blend A762Meshy20260920/Accessories05/A762_AccessoryReady_Editable.blend
 M4TacticalSprint20260915 M4QuickMeleeRefine20260919N M4QuickMeleeRefine20260919K""",
 'Furniture':"""M4HK416Replica20260910/M4_HK416_Adapted_Editable.blend AngledForegrip20260910/WristNatural/A_M4_Foregrip_idle.blend
 MeshyPerformanceStock20260913/M4/PerformanceStock_Editable.blend StableAntiSlipRearGrip20260913/Selected91727/Textures
 QBZ191Hero20260913/export_mesh.py WorkbenchCopy20261101/copy_rules.py""",
 'Lance':"""AKMFireLanceAudio_20261228"""}
FWEAP={
 'Core':'AKM_MW19_20261218',
 'Motion':'ResonanceGrip_20261220/Model_R2/FBX_Fitted/AKM',
 'Lance':'AKMFireLanceKineticV2_20261225 AKMCrystalShield_20261224 AKMBlackFalcon',
 'Furniture':'AKMTacticalDirectR3_20261223'}
TOOLS={
 'Core':'AKM_MW19_Game_20261218 AKM_MW19_GMod_20261218 Weapons/AKMTacticalReview_20261219',
 'Motion':'Weapons/AKMReloadFit_20261229 Weapons/A762TacticalSeat_20261219',
 'Lance':'Weapons/AKMCrystalShield_20261224 Weapons/AKMFireLanceKineticV2_20261225 Weapons/AKMFireLanceR25_20261223',
 'Furniture':'Weapons/RearGripLowerSealAudit_20261229 Weapons/RearGripUGR2_Rifles'}
LIVE={'Core':'AKMIntegration AKM AKMDrumFreeDrop20260920','Motion':'AKM_MW19_R1 A762 M4HK416Replica/SK_M4_HK416_Skeleton.uasset',
      'Furniture':'','Lance':'AKMIronSturgeon AKMBlackFalcon'}
def extras(g):
    result={}
    def add(folder,prefix,relative,scripts=False):
        p=folder/relative
        for t in files(p):
            if '__pycache__' in t.parts or t.suffix=='.pyc' or (scripts and t.suffix.lower() not in ('.py','.md','.ps1','.json','.hlsl','.ush','.txt')):continue
            result[prefix+t.relative_to(folder).as_posix()]=t
    for s in SOURCES[g].split():add(D,'SourceAssets/',s)
    for s in FWEAP[g].split():add(F,'External/','Weapons/'+s)
    for s in TOOLS[g].split():add(ROOT,'','Tools/'+s,True)
    for s in LIVE[g].split():add(UE,'Content/','Weapons/'+s)
    if g in ('Core','Motion','Furniture'):
        for rel,x in sharedRig.items():
            require(sha(D/x['source'])==x['sha256'],rel)
            for name in {rel,x['source']}:add(D,'SourceAssets/',name)
    if g=='Motion':
        for s in ('AKMMW19Assets.h','AKMMW19Camera.inl','GripPoseLayer.cpp'):
            add(ROOT,'','Source/FPSGAME/Weapons/'+s)
        for p in (D/'RifleMagazineGrip20260922').glob('*.py'):add(D,'SourceAssets/',p.relative_to(D))
        for rel in ('RifleMagazineGrip20260922','M4Collection_20261229','GripsCollection_20261229','StocksCollection_20261229'):
            add(D,'SourceAssets/',LIB+'/Editions/'+rel+'.json')
    if g=='Furniture':
        for rel in ('GripsCollection_20261229','StocksCollection_20261229'):
            add(D,'SourceAssets/',LIB+'/Editions/'+rel+'.json')
        for p in (UE/'Weapons').glob('*'):
            if p.is_dir() and any(k in p.name.lower() for k in ('stock','reargrip','resonancegrip')):
                for part in p.rglob('*.uasset'):
                    if 'akm' in str(part).lower():add(UE,'Content/',part.relative_to(UE))
    for idx in (D/LIB/'Editions').glob('*.json'):
        plan=load(idx)
        for rel,row in plan.get('sources',{}).items():
            if 'SourceAssets/'+rel not in result or not row.get('recipe'):continue
            add(D,'SourceAssets/',row['recipe'])
            recipe=json.loads(zlib.decompress((D/row['recipe']).read_bytes()))
            for _,im,_,_ in recipe['images']:add(D,'SourceAssets/',im)
            for dep in row.get('dependencies',[]):add(D,'SourceAssets/',plan['shared'][dep]['source'])
    return result
if __name__=='__main__':
    for g in sys.argv[2:]:
        paths=extras(g)
        print(now(),g,len(paths),sum(p.stat().st_size for p in paths.values()))
        if sys.argv[1]=='backup':archive(g,'Inputs',paths)
