"""UE 5.8 headless. Native world/owner pieces and native 1P plate rigs."""
import os,sys
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here),str(here.parent/'Stage2R9')]
from common import *
import import_pg as pg
import unreal as u

if pg.base!=PROJECT.resolve():raise RuntimeError('Expected FPSGAME')
pg.REV_TAG='PriestessGuard_PlayerR1'
E,A,L,S=pg.E,pg.A,pg.L,pg.S
m=read(DATA/'modular_outfits.json')
female=m['body_variants']['kaitlin']['items']
src=OUT/'Kaitlin'
receipt=BATCH/'wear.json'
saved=read(receipt) if receipt.is_file() else {}
def emit(key,row):
    saved[key]=row
    write(receipt,saved)
    u.log('PG_PLAYER '+key)
def owned(ref):
    if not E.does_asset_exist(ref):return False
    obj=E.load_asset(ref)
    if not obj or E.get_metadata_tag(obj,'PGRevision')!=pg.REV_TAG:raise RuntimeError('Unowned '+ref)
    return True

policy=u.load_asset(pg.POLICY_PATH)
for part,mode,donor in [('Cuirass','_world','ue_modern_kevlar_vest'),('Cuirass','_owner','ue_modern_kevlar_vest'),
    ('Legs','_boot','ue_modern_tactical_pants'),('Legs','','ue_modern_tactical_pants'),
    ('Gauntlets','','ue_modern_tactical_gloves'),('Boots','','ue_modern_tactical_boots')]:
    name='SK_PG_'+part+'_Kaitlin'+mode
    folder=BASE+'/'+part+'/Wear/Kaitlin'
    if owned(folder+'/'+name) and name in saved:continue
    ref=female[donor]['owner_body_meshes' if mode=='_owner' else 'rig_meshes']['Kaitlin']
    source='LegsStandard' if part=='Legs' and not mode else part
    row=pg.save_skeletal_mesh(src/(source+'.json.gz'),ref,folder,name,policy)
    if part=='Cuirass':
        obj=E.load_asset(row['asset'])
        if not u.FPSModularOutfitComponent.build_mage_robe_drape_for_body(obj,str(src/'pg_robe_collision_kaitlin.json')):
            raise RuntimeError('Drape '+name)
        if not E.save_loaded_asset(obj,False):raise RuntimeError(name)
        row['chaos_bound']=True
    emit(name,row)
name='SM_PG_Helmet_Kaitlin'
if not owned(BASE+'/Helmet/Wear/'+name):
    emit(name,pg.save_static_mesh(src/'Helmet_Socket.json.gz',BASE+'/Helmet/Wear',name,PIECES[0]))
def commit(obj,info):
    E.set_metadata_tag(obj,'PGRevision',pg.REV_TAG)
    if not E.save_loaded_asset(obj,False):raise RuntimeError(obj.get_name())
    emit(obj.get_name(),dict(asset=obj.get_path_name(),**info))
visor='MI_HelmetVisor_PriestessGuard'
if not owned(BASE+'/Player/'+visor):
    parent=E.load_asset('/Game/Characters/ModularOutfit20260924/HelmetVisor20261203/MI_HelmetVisor_KnightPlate')
    mi=A.duplicate_asset(visor,BASE+'/Player',parent)
    for k,v in dict(OpeningHalfHeight=.216,OpeningHalfWidth=.446,BrowDip=.018,
        GoldRimStrength=.29,OpeningCornerRadius=.033,SidePinch=.023,VentStrength=.62).items():
        L.set_material_instance_scalar_parameter_value(mi,k,v)
    L.set_material_instance_vector_parameter_value(mi,'GoldRimTint',u.LinearColor(.14,.076,.028,1))
    L.update_material_instance(mi)
    commit(mi,dict(template=parent.get_path_name()))

# The close-up plate family has surface-locked joints and thumb plates on each native weapon rig.
# Keep their skin weights and LOD sections. Rebind only the material interfaces, retaining slot IDs.
palette=dict(PlatinumSteel='Plate',BluedSteel='Iron',AntiqueGold='Bronze',QuiltedSleeve='Cloth',
             EbonyLeather='Leather',DarkMaille='Mail')
mats={k:u.load_asset(pg.path_for(v)) for k,v in palette.items()}
for piece in ('cuirass','gauntlets'):
    for rig,donor in m['items'][AT+piece]['rig_meshes'].items():
        if rig=='Jason':continue
        dest=first_person(donor).split('.')[0]
        folder,name=dest.rsplit('/',1)
        if owned(dest):continue
        mesh=A.duplicate_asset(name,folder,E.load_asset(donor))
        slots=list(mesh.get_editor_property('materials'))
        for slot in slots:
            key=str(slot.get_editor_property('material_slot_name')).removeprefix('AT_')
            if key not in mats or not mats[key]:raise RuntimeError(name+' unknown slot '+key)
            slot.set_editor_property('material_interface',mats[key])
        mesh.set_editor_property('materials',slots)
        commit(mesh,dict(template=donor,rig=rig,lods=S.get_lod_count(mesh)))
