"""Independent upstream, current revision and published output baselines. No asset writes."""
from r12 import *
import zlib
UE=F.parents[1]/'Content'
W=F/'Weapons'
rig=load(D/LIB/'Editions/GripsCollection_20261229.json')['shared']
SOURCES={
 'Viper':'PitViper2011Integration20261002 PitViper2011CommonLongitudinalGrips20261003 PitViper2011ViperLongitudinalGrip20261003',
 'Eclipse':'ASH12RightEdgeCharge20260919 ASH12ExtendedMagazine20260919',
 'HK416':('HK416Inspect20261001 HK416QuickMelee20261008 HK416SlapSights20261001 HK416InventoryIcon20261001/ue_hk416.png '
          'G18IconsFinal20260930/author_icons.py M16UniversalAttachments20260920 M4QuickMeleeReplica20260919 M4TacticalSprint20260915 '
          'M4SlapImpact20260910/M4_Hand_MAT_Editable.blend M4TacticalToss20260910/M4_Hand_MAT_Editable.blend M4WrapGrip20260910/M4_Hand_MAT_Editable.blend '
          'MannyGraspDonor20260912/Final/m4/vertical/M4_Vertical_VRE_Editable.blend ModularOutfit20260925/BarePalmV7/Editable/M4_BareArmsV7.blend'),
 'Spellbook':'DarkBow20260925/GripV5/grasp_native.json ModularOutfit20260924/OriginalShapeBareM4/BareUpperArmsV6/M4_bare_shape.json ModularOutfit20260925/BarePalmV7/Authored/M4.json ModularOutfit20260925/BarePalmV7/M4_original.json'}
EXTERNAL={
 'Viper':'PitViperPenumbra_20261229 PitViperVenomBite_20261228 PitViperZFightFix_20261227 ViperInspectRound_20261229 ViperAndGloves_20261219 MixedPistol_20261218 MixedSprintFlow_20261218 WeaponModStandardAndPitViperCloseout_20261227',
 'Eclipse':'ASH12_Oden_20261218 ASH12SignatureParts_20261217 PlanA_M16QBZASH12SlapFix_20261226',
 'HK416':'M4A1_MW19_20261217 HK416MagTopSealFix_20261230 M4FamilyReloadAndTossFix_20261229 M4HK416ReloadFix_20261214',
 'Spellbook':'MixedPistol_20261218 MixedSprintFlow_20261218 ApprenticeStaff20260927/LeftGaitV16/Staff_FreeLeftGait_V16.blend ApprenticeStaff20260927/LeftGaitV16/left-gait.json ApprenticeStaff20260927/ReleaseAnatomy20261001/full-pose.json'}
TOOLS={
 'Viper':'PitViperV2_20261218 PistolBlade_20261218 ViperSlideRear_20261218 ViperAndGloves_20261219 Weapons/PitViperZFightFix_20261227 Weapons/ViperInspectRound_20261229 Weapons/PitViperPenumbra_20261229 Weapons/PitViperVenomBite_20261228',
 'Eclipse':'ASH12EclipseX_20261215 ASH12_Oden_Game_20261218 ASH12_Oden_GMod_20261218 ASH12SignatureParts_20261217 ASH12Closeout_20261217 Weapons/ASH12DirectFit_20261219 Weapons/PlanA_M16QBZASH12SlapFix_20261226 Weapons/S12K_ASH12_ViewLOD_20261220',
 'HK416':'Weapons/HK416MagTopSealFix_20261230 Weapons/M4FamilyReloadAndTossFix_20261229 Weapons/M4HK416ReloadFix_20261214 Weapons/HK416TacticalSeat_20261219 HK416HeavyHydraulic_20261214 HK416SilentHunter_20261214',
 'Spellbook':'Items/AlchemyBinding MixedPistol_20261218 MixedSprintFlow_20261218'}
LIVE={
 'Viper':'PitViper2011 DualAkimboMW19_20261220/PitViper2011',
 'Eclipse':'ASH12/EclipseX_R3 ASH12/Oden_R1/EX ASH12/Signature_20261217',
 'HK416':'HK416 CommonHK41620260930 M4A1_MW19_R8/HK416 DroppedMagazines_20261218/SM_DropMag_hk416.uasset',
 'Spellbook':'SpellbookEvildeer20261009'}
CODE={'Viper':['PitViper2011','PitViperVenomBite'],'Eclipse':['ASH12Eclipse','ASH12Oden'],'Spellbook':['Spellbook'],'HK416':['HK416','CommonHK416','M4HK416BoltSlap']}
def links(g):
    result={}
    if g=='Spellbook':
        x=D/'ApprenticeStaff20260927';require(x.lstat().st_file_attributes&1024 and x.resolve(strict=True)==W/x.name,x)
        result[str(x)]=str(os.readlink(x))
    return result
def extras(g):
    out={}
    def add(root,rel,code=False):
        for p in files(root/rel):
            if '__pycache__' in p.parts or p.suffix=='.pyc':continue
            if code and p.suffix.lower() not in ('.py','.ps1','.md','.txt','.cpp','.h','.inl','.json','.ush','.hlsl','.csv'):continue
            n={D:'SourceAssets/',F:'External/',UE:'Content/',ROOT:''}[root]+p.relative_to(root).as_posix()
            out[n]=p
    for s in SOURCES[g].split():add(D,s)
    for s in EXTERNAL[g].split():add(F,'Weapons/'+s)
    for s in TOOLS[g].split():add(ROOT,'Tools/'+s,True)
    for s in LIVE[g].split():add(UE,'Weapons/'+s)
    for p in (ROOT/'Source/FPSGAME/Weapons').iterdir():
        if any(p.name.startswith(s)for s in CODE[g]):add(ROOT,p.relative_to(ROOT),True)
    if g=='Spellbook':
        add(F,'Items/SpellbookEvildeer/20261212-Binding')
        add(UE,'ColdSteelData/Icons/AlchemyBinding')
    if g in ('Eclipse','HK416'):
        for rel,row in rig.items():
            require(sha(D/row['source'])==row['sha256'],rel)
            for s in {rel,row['source']}:add(D,s)
        add(D,LIB+'/Editions/GripsCollection_20261229.json')
        add(UE,'Weapons/M4HK416Replica/SK_M4_HK416_Skeleton.uasset')
    for root,prefix in ((D,'SourceAssets/'),(F,'External/')):
        for path in (root/LIB/'Editions').glob('*.json'):
            if path==base(g)/indexfile(g):continue
            plan=load(path)
            for name,row in plan.get('sources',{}).items():
                if prefix+name not in out or not row.get('recipe'):continue
                add(root,path.relative_to(root));add(root,row['recipe'])
                old=json.loads(zlib.decompress((root/row['recipe']).read_bytes()))
                for _,im,_,_ in old['images']:add(root,im)
                for dep in row['dependencies']:add(root,plan['shared'][dep]['source'])
    require(not {base(g)/n for n in TARGETS[g]}.intersection(out.values()),g)
    return out
if __name__=='__main__':
    for g in sys.argv[2:]:
        batch=extras(g);size=sum(p.stat().st_size for p in batch.values())
        print(now(),g,len(batch),size,flush=True)
        if sys.argv[1]=='backup':
            require(shutil.disk_usage(NAS.parent).free>size+2**30,g)
            dump(REC/g/'junctions.json',links(g))
            archive(g,'Inputs',batch)
