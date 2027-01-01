"""Support, corrected references and live output snapshots for this edition only."""
from r10 import *
import zlib
UE=F.parents[1]/'Content'
ATELIER='Characters/ModularOutfit20260924/BeltAtelier20261216'
CARRY=ATELIER+'/Carry20261226'
CARRYROOT=ROOT.parent/'FPSGAMEData/Content'
TOOLS={
'Dungeon':[],
'Belts':('TacticalMagazineBelt MeleeCombatBelt CombatBeltsIntegration BeltIcons LeatherQuiverBelt ArcaneConduitBelt BeltAtelier20261216 BeltAudit20261206 BeltOutfitFit20261206').split(),
'Lords':['Monsters/AbyssalChoirMatriarch','Monsters/ChestSerpentMimic'],
'Bow':['FrontierBow_ApexBocek_20261222','FrontierBow_Apex_Game_20261222']}
SOURCE={
'Dungeon':'DungeonRoutes20260922 DungeonRoomShells20260922 DungeonRoomInteriors20260921 HospitalContainers20261003 DungeonVentFreight20260922 DungeonFacilityPropPolish20260928 DungeonThemedRoutes20261001',
'Belts':'KaitlinPlayer20261023/FitInputs/captured.json KaitlinPlayer20261023/FitInputs/2509f9e479cf22b0dfaa.json KaitlinPlayer20261023/NativeGeometry/MHC_Kaitlin_Body.json TacticalMagazineBeltDesign20261024',
'Lords':'MuzzleSmokeMantaflow20260923',
'Bow':'DarkBow20260925/ArmsV2/WoodArrow_Editable.blend KukriRefinement20261027/StandardEmptyFrame.png'}
LIVE={
'Dungeon':['Dungeons/'+part for part in ('DataArchive20260930 AnatomyTheatre20261001 FlueGasStation20261001 CargoWarehouse20261001 WallDamage20260923 RouteRepairs20260922 FinalReward20260923 SeamMetal20260923 AtmosphereV2/RoomInteriors FacilityScenes20260927 VentFreight20260922 RoomShells20260922').split()],
'Belts':['Characters/ModularOutfit20260924/'+n for n in ('TacticalMagazineBelt20261024 MeleeCombatBelt20261025 LeatherQuiverBelt20261025 ArcaneConduitBelt20261025 BeltAtelier20261216 BeltOutfitFit20261206').split()]+['Weapons/DarkBow20260925/ArmsV2/SM_Bow_WoodArrow.uasset','ColdSteelData/player_body.json','ColdSteelData/modular_outfits.json'],
'Lords':['Monsters/MineZombies/AbyssalChoirMatriarch','Monsters/MineZombies/ChestSerpent','Monsters/MineZombies/BlueCrystalOreSpider/Materials/MI_BlueCrystalSpider_CrystalShard.uasset','Monsters/ScorchedFireMage/Meshes/SM_Pavel_EnergyLine.uasset'],
'Bow':['Weapons/FrontierCompoundBow','Weapons/FrontierBow_Apex_20261222','Weapons/DarkBow20260925/SingleLensOptics20260927','ColdSteelData/AttachmentIcons20260913/FramedBows']}
def extras(g):
    out={}
    def add(root,rel,scripts=False):
        for p in files(root/rel):
            if scripts and ('__pycache__' in p.parts or p.suffix.lower() in ('.pyc','.pyo')):continue
            n={ROOT:'',UE:'Content/',D:'SourceAssets/',F:'External/',CARRYROOT:'Content/'}[root]+p.relative_to(root).as_posix()
            require('a762' not in n.lower() and 'akm' not in n.lower(),n)
            out[n]=p
    for n in SOURCE[g].split():add(D,n)
    for n in LIVE[g]:
        if n==ATELIER:
            require((UE/CARRY).lstat().st_file_attributes&1024 and (UE/CARRY).resolve(strict=True)==CARRYROOT/CARRY,CARRY)
            for sub in (UE/n).iterdir():
                if sub!=UE/CARRY:add(UE,sub.relative_to(UE))
            add(CARRYROOT,CARRY)
        else:add(UE,n)
    for n in TOOLS[g]:add(ROOT,'Tools/'+n,True)
    if g in ('Dungeon','Belts'):
        for n in LINKS[g].values():add(F,n)
    if g=='Belts':add(F,'Equipment/BackpackFit20261024/ContactFitR3')
    if g=='Bow':add(F,'Weapons/FrontierBow_ApexBocek_20261222')
    if g in ('Bow','Belts'):
        for p in (UE/'ColdSteelData/Icons').iterdir():
            name=p.name.lower()
            if ('belt' in name if g=='Belts' else 'frontier' in name):add(UE,p.relative_to(UE))
    if g=='Lords':
        for p in (UE/'Monsters/MineZombies/BlueCrystalOreSpider/Textures').glob('T_OreSpider_PropShard_*'):add(UE,p.relative_to(UE))
    for root,prefix in ((D,'SourceAssets/'),(F,'External/')):
        for path in (root/LIB/'Editions').glob('*.json'):
            doc=load(path)
            for rel,row in doc.get('sources',{}).items():
                if prefix+rel not in out or not row.get('recipe'):continue
                add(root,path.relative_to(root));add(root,row['recipe'])
                spec=json.loads(zlib.decompress((root/row['recipe']).read_bytes()))
                for _,im,_,_ in spec['images']:add(root,im)
                for dep in row.get('dependencies',[]):add(root,doc['shared'][dep]['source'])
    return out
if __name__=='__main__':
    for g in sys.argv[2:]:
        data=extras(g)
        print(now(),g,len(data),sum(p.stat().st_size for p in data.values()),flush=True)
        if sys.argv[1]=='backup':archive(g,'Inputs',data)
