"""Read-only snapshots of production baselines, tools and upstream authoring inputs."""
from r8 import *
import zlib
content=F.parents[1]/'Content'
UE={
'Dungeon':['Dungeons/'+i for i in ('StaffLiving20261002','Ecology20261004','IncineratorHall20260929','AtmosphereV2','BossHall20260922','IsolationWard20260929')],
'Blades':['Weapons/'+i for i in ('TangDao20261002','XuanChiZhenYue20261004','SharedSwordGrips20260927','SharedSwordPommels20260920','SixSharedSwordPommels20260920')]+['ColdSteelData/'+s+'.json' for s in ('tang-dao-modules','xuanchi-zhenyue-modules','shared-sword-pommels','rune-sword-modules','frost-sword-modules','highland-claymore-modules')],
'Bosses':['Monsters/'+s for s in ('HeQue','HundredEyedSlag','IncineratorBossM66')],
'Staff':['Weapons/ApprenticeStaff20260927','ColdSteelData/staffs.json','ColdSteelData/staff-gunsmith.json','ColdSteelData/staff-tail-dynamics.json']}
donors={
'Dungeon':"""DungeonRoomShells20260922/Scripts DungeonProps20260920/Scripts/reference.py DungeonAnatomyTheatre20261001/Scripts
DungeonRoutes20260922/Config DungeonThemedRoutes20261001/Config DungeonSplitLevels20261001/Config
DungeonStationLine20261002 HospitalBed20260929 HospitalWaitingBench20260929
SceneLootExpansion20261003 IncineratorContainers20261003/Authored IncineratorContainers20261003/Config
StationWorkshop20261003/RefineV2/Authored WarehouseContainers20261002/Authored FluidPolish20260924/BloodStain.hlsl""",
'Blades':"""DaoLongitudinal20261110 FrostSwordModules20260915/FrostSword_Modular_Editable.blend
RuneSwordModules20260919/RuneSword_Modular_Editable.blend HighlandClaymoreMeshy20260922/JunctionBlendV5_20260927/Highland_ContinuousJunctionV5_Editable.blend
RuneSwordPommels20260920/RuneSword_Pommels_PBR.blend WorkbenchCopy20261101/copy_rules.py
FrostSwordPommelsRepair20260915/ballast_hardened/FrostPommel_Editable.blend FrostSwordPommelsRepair20260915/ballast_rune/FrostPommel_Editable.blend FrostSwordPommelsRepair20260915/ballast_magic_orb/FrostPommel_Editable.blend""",
'Bosses':"""BellowSacLobberMeshy20261012/StepsHurtV11/Audio BellowSacLobberMeshy20261012/CreatureAudioV10/Audio
HangingBellM09Meshy20261003/MotionV04/Audio/S_M09_Claw.wav SpiralPillarM14Meshy20261004/ProductionV22/Audio/S_M14_TrunkSlam_v22.wav
M10ChenXia20261003/AudioV1/Wav/S_M10_Gas.wav StaffQuickCombat20261001/FixV2/fist-profile-v2.json""",
'Staff':"""MannyGraspDonor20260912/target_reference.json MannyGraspDonor20260912/Opening/0.8/aligned_fit.json
ModularOutfit20260925/BarePalmV7/M4_original.json ModularOutfit20260925/BarePalmV7/Authored/M4.json
ModularOutfit20260924/OriginalShapeBareM4/BareUpperArmsV6/M4_bare_shape.json DarkBow20260925/GripV5/grasp_native.json
ChainmailCameraClearance20260929/M4 WorkbenchCopy20261101/copy_rules.py"""}
support={'Staff':['Tools/Weapons/ApprenticeStaffUpgrade20261204','skills/ue5-weapon-workflow/scripts/apply_modification_icon_grayscale.py'],
 'Dungeon':['Tools/StaffLivingEmployees','Tools/StaffLivingEncounter','Tools/StaffLivingShoulder'],
 'Blades':['skills/ue5-weapon-workflow/scripts/apply_modification_icon_grayscale.py'],
 'Bosses':['Tools/HeQue','Tools/IncineratorUpgrade','Tools/Skills','Tools/Fluids']}
def inventory(g):
    result={}
    for src,rels in [(content,UE[g]),(D,donors[g].split()),(ROOT,support[g])]:
        for rel in rels:
            for p in files(src/rel):
                if '__pycache__' in p.parts or p.suffix=='.pyc':continue
                name=('Content/'+p.relative_to(content).as_posix()) if src==content else p.relative_to(ROOT).as_posix()
                result[name]=p
    # Include any content-addressed inputs for upstream scenes consolidated in earlier rounds.
    if g=='Blades':
        for index in (D/LIB/'Editions').glob('*.json'):
            plan=load(index)
            for rel,ob in plan.get('sources',{}).items():
                if ('SourceAssets/'+rel) not in result:continue
                result['SourceAssets/'+ob['recipe']]=D/ob['recipe']
                recipe=json.loads(zlib.decompress((D/ob['recipe']).read_bytes()))
                for _,im,_,_ in recipe['images']:result['SourceAssets/'+im]=D/im
                for link in ob['dependencies']:
                    a=plan['shared'][link]['source']
                    result['SourceAssets/'+a]=D/a
    return result
if __name__=='__main__':
    for g in sys.argv[2:]:
        parts=inventory(g)
        print(g,len(parts),sum(p.stat().st_size for p in parts.values()))
        if sys.argv[1]=='backup':archive(g,'Inputs',parts)
