"""Exact armour families and animation assets used for the paired captures."""
import sys, os, json, copy
from pathlib import Path
here=Path(__file__).resolve().parent
previous=here.parent/'PlayerR1'
sys.path.insert(0,str(previous))
from common import *
batch=PROD/KEY/'PlayerR2'
src2=SRC/'PlayerR2'
review=Path(os.environ.get('PG_REVIEW',str(PROD.parent/'ArtReviews'/KEY/'PlayerR2_20261226')))
prefix=BASE+'/PlayerR2'
work2=PROJECT/'Work'/KEY/'PlayerR2'
W='/Game/Weapons/'
paths=dict(
 A762='AKM_MW19_R1/A762/Animations/A_A762_MW19_idle',
 AKM='AKM_MW19_R1/AKM/Animations/A_AKM_MW19_idle',
 ASH12='ASH12/Oden_R1/OT/A_ASH12_OT_idle',
 Axe='/Game/Items/ProductionTools/GripMotion20260913/A_Harvest_Axe_Idle',
 Body='/Game/Characters/Mannequins/Anims/Unarmed/MM_Idle',
 Bow='DarkBow20260925/ContactV9/A_Bow_Idle',
 DW715='DanWesson715/BasiliskFullR1/Animations/A_DW715_idle',
 FrostArms='FrostCrystalSword20260915/Grips20260919/LongGripAnimations/A_RuneSword_Idle',
 FrostSword='FrostCrystalSword20260915/Grips20260919/LongGripAnimations/A_RuneSword_Idle',
 LMG201='LMG201_MW19_R5/Animations/A_LMG201_MW19_idle',
 M16='M16A2/MW19_R1/OT_base/A_M16_OT_base_idle',
 M1911='M1911/Contact20260913/Animations/A_M1911_idle',
 M4='M4A1_MW19_R8/M4A1/Animations/A_M4A1_MW19_idle',
 Pickaxe='/Game/Items/ProductionTools/RusticPickaxe20260919/A_RusticPickaxe_Idle',
 PKM='PKM_MW19_R2/Animations/A_PKM_MW19_idle',
 QBZ191='M4A1_MW19_R8/QBZ191/Animations/A_QBZ191_MW19_idle',
 RuneSword='AzureRunesword20260913/A_RuneSword_Idle',
 Super90='Super90/Cransh20261006/Animations/A_Super90_idle',
 SVD='SVD_MW19_20261223/Animations/A_SVD_MW19_idle',
 Traversal='/Game/Movement/Traversal/Native/A_Traversal_Vault')
for side in ('l','r'):
    paths['M1911_'+side]=f'DualAkimboMW19_20261220/M1911/{side}/Animations/A_Dual_N9_{side}_idle'
    paths['DW715_'+side]=f'DualRevolversMW19_20261220/DW715/{side}/Animations/A_Dual_DW715_{side}_idle'
paths={r:p if p.startswith('/') else W+p for r,p in sorted(paths.items())}
mw22=W+'Super90_MW22_20261222/Animations/A_Super90_MW22_idle'
apex=[W+n for n in ['BowApexRetarget_20261223/Dark/A_DarkApex_LoadedIdle','BowApexRetarget_20261223/WoodSteel/A_WoodSteelApex_LoadedIdle','FrontierBow_Apex_20261222/Animations/A_FrontierApex_LoadedIdle']]
EXTRA={'AKM':['aim_idle','reload_empty'],'M4':['inspect','reload_empty'],'ASH12':['reload_empty'],
 'RuneSword':['Guard','Slash1'],'Super90':['reload_empty']}
def clips(rig):
    p=paths[rig]
    out=[p]+[p.rsplit('_',1)[0]+'_'+s for s in EXTRA.get(rig,())]
    if rig=='M4':out.extend([mw22,mw22.replace('_idle','_reload_empty'),*apex])
    return out
def sides(rig):return (rig[-1],) if rig.endswith(('_l','_r')) else ('l','r')
def source(m,rig,clip=''):
    hints={'ASH12':'SK_ASH12_Surface.', 'Bow':'ContactV9','PKM':'PKMLowpoly','Traversal':'Movement/Traversal','M1911_l':'DualAkimboMW19','M1911_r':'DualAkimboMW19'}
    hint='/Super90_MW22_' if 'Super90_MW22' in clip else '/FrontierBow_Apex_' if clip in apex else hints.get(rig,'')
    return next(k for k,p in m['profiles'].items() if p['rig_profile']==rig and hint in k)
def rigset(m):
    for table,body in [(m,'Jason'),(m['body_variants']['kaitlin'],'Kaitlin')]:
        for item in (PIECES[1],PIECES[3]):
            keys=set(table['items'][item]['rig_meshes'])-{body}
            if set(paths)!=keys:raise ValueError((item,keys^set(paths)))
def base_set():
    m=read(DATA/'modular_outfits.json')
    rigset(m)
    return m
def snapshot():
    orig=batch/'Before'
    if not (orig/'modular_outfits.json').exists():
        orig.mkdir(parents=True,exist_ok=True)
        (orig/'modular_outfits.json').write_bytes((DATA/'modular_outfits.json').read_bytes())
        (orig/'player_body.json').write_bytes((DATA/'player_body.json').read_bytes())
    m=read(orig/'modular_outfits.json')
    rigset(m)
    wear=m['body_variants']['kaitlin']['items'][PIECES[2]]
    inventory={v for key in (PIECES[1],PIECES[3]) for rig,v in m['items'][key]['rig_meshes'].items() if rig in paths}
    inventory.update( [wear['rig_meshes']['Kaitlin'],wear['shoe_fit_meshes'][PIECES[4]]['Kaitlin']])
    if len(inventory)!=50:raise RuntimeError(len(inventory))
    sums={k:digest(path_of(k)) for k in sorted(inventory)}
    record=orig/'packages.json'
    if record.exists() and read(record)!=sums:raise RuntimeError('Input package changed')
    write(record,sums)
    write(orig/'profiles.json',{rig:dict(source=source(m,rig),clip=clip,sha256=digest(path_of(clip)),sides=sides(rig))for rig,clip in paths.items()})
    print('Frozen references',len(sums),'original packages remain in place')
if __name__=='__main__':snapshot()
