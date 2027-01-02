"""Inputs for seven hand-fitted modular two-handers. Filenames are matched case-sensitively by stem."""
from pathlib import Path
import hashlib,sys,json,re,os
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4];DATA=(ROOT/'Content').resolve().parent
SS=ROOT/'SourceAssets'
WORK=ROOT/'Work/WeaponCloseout-20270101-0252/SW'
V5='FData/ArtProduction/SourceAssets/Weapons/SwordIdleUpgrade_20261224/V5_Master/'
KEYS={f'SW{i+1:02d}':v for i,v in enumerate(['rune-sword','frost-sword','forged-steel-greatsword','highland-claymore','tang-dao','xuanchi-zhenyue','zhanmadao'])}
CAT='FData/Content/ColdSteelData/'
SUBFOLDERS={
'SW01':'RuneSwordModules20260919','SW02':'FrostSwordModules20260915',
'SW03':'ForgedSteelGreatsword20261120','SW04':'HighlandClaymoreMeshy20260922',
'SW05':'TangDaoMeshy20261002','SW06':'XuanChiZhenYue20261004','SW07':'Zhanmadao20261018'}
FOLDERS={
'SW01':['Export']*5,
'SW02':['Export']*4+['@FrostSwordGrips20260919/long_twohand'],
'SW03':['Integration/Export','Integration/Export','GripFinish/Art/ReferenceLeather','Integration/Export','GripFinish/Art/Export'],
'SW04':['JunctionBlendV5_20260927/Export']*2+['Integration/Export']*3,
'SW05':['Export']*5,
'SW06':['BladeV3/Export']*2+['SurfaceV2/Export']*2+['CommonGrips20261005/Export'],
'SW07':['Export']*4+['CommonModsV2/Export','PojunLonghaft']}
PRIMARY={'SW01':['.','@RuneSwordPommels20260920','@RuneSwordStarfallGuard20261030','@RuneSwordTwinStarGuard20261030','@SharedSwordGrips20260927/Rune'],
    'SW02':['.','@FrostSwordGrips20260919','@FrostSwordPommelsRepair20260915','@SharedSwordGrips20260927/Frost'],
    'SW03':['Integration','CommonMods','GripFinish','GripFinish/Art','GripFinish/Art/ReferenceLeather','ExecutionerBlade','ExecutionerBlade/GuardSeats','RavenQuillGuard/Art/NestedV4','EagleTalonGuard/Art','FishtailPommel','RingChainPommel','LegendaryBladeLiebo'],
    'SW04':['Integration','JunctionBlendV5_20260927','WedgeSpineSocketR2_20261105','WedgeSpineJunctionR4_20261106','ThornCrownPommel20260927','@SharedSwordGrips20260927/Highland'],
    'SW05':['.','SurfaceV2','YanlingBlade20261002','TengyunBlade20261002','XuanCloudGuard20261002','PhoenixFeatherGuard20261002','TigerPommel20261002','YanlingPommel20261002'],
    'SW06':['.','ModelV1','SurfaceV2','BladeV3','CommonGrips20261005','DirectPommelTails20261005','PanChiGuard20261006','RuneGuard20261005','ZhenmoRune20261005','JingangRune20261006'],
    'SW07':['.','CommonModsV2','TangDaoBladesV1','PojunLonghaft','ChixiaoShoulderV3','ChixiaoBladeV1','ZhufengBladeV1','@ZhanmadaoDamascus20261111']}
W='Source/FPSGAME/Weapons/'
BL=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
def file(n):
    path=Path(n)
    need(not path.drive and not path.is_absolute()and '..' not in path.parts,n)
    return DATA/n[6:] if n.startswith('FData/')else ROOT/n
def need(test,txt):
    if not test:raise RuntimeError(str(txt))
def rel(path):
    if path.is_relative_to(ROOT):return path.relative_to(ROOT).as_posix()
    return 'FData/'+path.relative_to(DATA).as_posix()
def load(n):return json.loads(Path(n).read_bytes())
def save(path,obj):
    with path.open('x',encoding='utf8')as f:json.dump(obj,f,ensure_ascii=False,indent=1,sort_keys=True)
def sha(path):
    with path.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def folder(g,n):
    return SS/n[1:] if n.startswith('@') else SS/SUBFOLDERS[g]/n
def sources(g):
    mod=CAT+KEYS[g]+'-modules.json'
    state=load(file(mod))
    items=load(file(CAT+'items.json'))
    choices=['blade_1','guard','grip','pommel','long_twohand']+(['pojun_longhaft']if g=='SW07'else[])
    specs={}
    for n,sub in zip(choices,FOLDERS[g],strict=True):
        slot,k=(n,'factory')if n in state['slots']else('grip',n)
        value=state['slots'][slot][k]
        stem=value['mesh'].rsplit('/',1)[1].split('.')[0]
        src=stem.replace('_SurfaceV4','_JunctionV5')if g=='SW04'and slot in ('blade_1','guard')else stem
        p=folder(g,sub)/(src+'.fbx')
        need(p.is_file(),p)
        physical=p.resolve()
        if physical!=p:need(g=='SW03'and physical.is_relative_to(DATA/'ArtProduction/SourceAssets/Weapons/ForgedSteelGreatsword/GripFinish'),p)
        specs[n]=dict(source=rel(physical),mesh=value['mesh'],slot=slot,choice=k,units_cm=1 if g=='SW01' and n!='long_twohand'else 100)
    inputs=[mod,CAT+'items.json',CAT+'melee-gunsmith.json',CAT+state['pommel_profile']['library'],
        V5+'all7_bareskinv9_digit_report.json',V5+'ue_import_receipt_v5.json',
        W+'SwordGripClearance.cpp',W+'ModularSwordVisual.cpp',W+'MeleeGunsmith.cpp',W+'PojunGrip.h',W+'PojunGrip.cpp',
        W+'RuneSwordMeshComponent.cpp',rel(HERE.parent.parent/'Round16/mesh16.py')]
    inputs.extend(x['source']for x in specs.values())
    return state['weapon'],items[state['weapon']]['name'],mod,specs,inputs
if __name__=='__main__':
    sys.path.insert(0,str(HERE.parent.parent/'Round16'))
    from mesh16 import mesh
    import numpy as np
    for g in KEYS:
        key,name,mod,parts,inputs=sources(g)
        print(g,name)
        for n,p in parts.items():
            a,m=mesh(file(p['source']))
            v=a['/Vertices'].reshape(-1,3)*p['units_cm'];ix=a['/PolygonVertexIndex'];count=(ix<0).sum()
            print(n,np.round(np.array([v[:,2].min(),v[:,2].max()]),4),len(v),count,len(ix)-2*count,len(m),[(k.split('/')[-1],len(z))for k,z in a.items() if k.endswith(('Normals','Colors','Materials','UVIndex'))])
