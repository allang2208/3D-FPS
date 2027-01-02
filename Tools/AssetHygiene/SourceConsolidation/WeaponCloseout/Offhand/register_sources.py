"""Author-side registry. No ledger or source-tree mutations. Use a new edition for changed controls."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from rebuild import *
from active_heads import LEAF,R5,TW,GH,G,BATCH
from heads import AUX,CHOICES
CXX='Source/FPSGAME/Weapons/'
CH='Source/FPSGAME/Characters/'
RAW='FData/Content/ColdSteelData/'
ART='FData/ArtProduction/'
FAL=A+'FalconEdge20261103/SwiftFalconLegendary/'
EDGE=ART+'SourceAssets/Items/SpellbookEvildeer/20261212-Binding/'
SPB=ART+'SpellbookEvildeer/20261212-Binding/'
ARM='FData/ArtProduction/SourceAssets/Weapons/OneHandedMeleeEquipUpgrade_20261225/'
EXTRA=[TOOL+'rebuild.py',TOOL+'local.py','Tools/AssetHygiene/SourceConsolidation/Round16/mesh16.py']
COMMON=[RAW+'items.json','Source/FPSGAME/UI/ColdSteelItemRules.h','Source/FPSGAME/UI/ColdSteelInventoryRules.cpp']
def selected(root,*patterns):
    p=src(root)
    found=set()
    for pattern in patterns:
        for x in p.glob(pattern):
            if x.is_file()and x.resolve()==x:found.add(root+x.relative_to(p).as_posix())
    return sorted(found)
def batch(name):return list(read(WORK/name/'pins.json'))
def report(name):return read(WORK/name/'compared.json')
def path_for(g):return HERE/(g+'.json')
def hardware(tag):
    return selected(CXX+tag+'/', '*.h','*.cpp','*.inl')
def study(g,ident,jobs,controls,replay,**extra):
    sources=sorted(set(COMMON+EXTRA+controls+sum([batch(k)for k in jobs],[])))
    hashes={n:sha(src(n))for n in sources}
    req(not any(n.startswith(F+'Before/')or n.startswith(B+'GripPhotoV2/') for n in sources),g)
    obj=dict(id=g,weapon=ident,inputs=sources,sha256=hashes,
             replay=replay,comparison={k:report(k)for k in jobs},
             runtime_tested=False,scope='Offline production branch. FBX numeric arrays compared independently of container identifiers.',**extra)
    dst=path_for(g)
    if not dst.exists():put(dst,obj)
    else:req(read(dst)==obj,g)
    print(g,len(sources),sum(src(n).stat().st_size for n in sources)>>20,flush=True)
def main():
    fit=report('Seats01')
    blades=[CXX+'ModularSwordVisual.cpp',CXX+'WoodenTorchItem.h',*selected(CXX+'Kukri/','*Draw*','*Equip*','OffhandKukriComponent.cpp','KukriEquipment.cpp'),
        *selected(CH,'*Kukri*.h','FPSPlayerBodyKukri.cpp','FPSBodyOffhandKukriPose.inl'),CXX+'Staff/StaffOffhandMeleeComponent.cpp',
        *selected(K,'Clips/*.json','author_kukri_equip.py','fit_equip.py','fit_reference.py','kukri_rig.py','kmath.py','attack_keys.json','equip_keys.json','model.json','README.md','clips.json','dump_sword_rig.py'),
        ARM+'ue5_import_receipt.json',RAW+'shared-knife-component-options.json']
    names=dict(OH01=('ue_kukri','kukri'),OH02=('ue_tactical_hatchet','tactical-hatchet'),OH03=('ue_crystal_dagger','crystal-dagger'),SH01=('ue_wooden_buckler','wooden-buckler'))
    for g,(uid,base)in names.items():
        inputs=[RAW+base+'-modules.json',RAW+('shield'if g=='SH01'else base)+'-gunsmith.json',TOOL+'assemble.py',TOOL+'seats.py']
        if g!='SH01':inputs+=blades+[RAW+('shared-axe-blade-options.json' if g=='OH02'else 'shared-knife-blade-options.json')]
        if g=='OH01':
            jobs=['Kukri01'];fn='kukri'
            inputs+=selected(K,'Export/*.fbx','import_receipt.json','Textures/*.png','author_kukri_model.py')
            inputs+=selected(KM,'*.blend','*.json','Export/*.fbx','*.md','publish_catalog.py')
            for f in ('KukriGripSurfaceV220261027','KukriBladeSurfaceV220261026','KukriComponentVariants20261026','KukriRuneNatural20261027','KukriDecisivePendant20261030','KukriRelentlessPendant20261030','KukriCanineBlade20261027','KukriHunterBlade20261027'):
                inputs+=selected('SourceAssets/'+f+'/','author*.py','*receipt.json','*.blend','Export/*.fbx','README.md')
        elif g=='OH02':
            jobs=['HeadsLive01'];fn='heads'
            inputs+=[TOOL+'active_heads.py',R5+'geometry_audit.json',R5+'Hatchet_SharedHeads_V2_Editable.blend',R5+'import_receipt.json',BATCH+'installed.json',A+'author_hatchet.py',A+'TacticalHatchet_Editable.blend']
            inputs+=selected(R5,'Export/*.fbx','Textures/*.png')+selected(TW,'design*.py','import*.py')
            inputs+=selected(LEAF,'*.json','*.blend','*.py','Export/*.fbx','Textures/*.png')
            for r in (A+'ModulesV1/',A+'CommonRunes20261104/',G,FAL,A+'AgileGrip20261103/',A+'LongGrip20261103/',A+'ExclusivePendants20261105/'):
                inputs+=selected(r,'*.blend','*.py','*.md','*.json','Source/*.py','Export/*.fbx','Textures/*.png')
        elif g=='OH03':
            jobs=['Dagger01'];fn='dagger'
            inputs+=selected(KD,'*.json','*.blend','Textures/*.png','Export/*.fbx','ModulesV1/*.blend','ModulesV1/modules.json','ModulesV1/Export/*.fbx')
            for r in ['CrystalDagger20261206','CrystalDaggerAstralEclipse_20261208','CrystalDaggerUniversalRelief_20261209']:
                inputs+=selected('Tools/Weapons/'+r+'/','*.py','*.md')
                inputs+=selected(ART+r+'/','*.json','Batch*/import_receipt.json','V4_HybridRelief/*.blend','V4_HybridRelief/*.json')
        else:
            jobs=['Shield01'];fn='shield'
            inputs+=hardware('Shield')+selected(U,'*.blend','*.py','*.md','*.json','Modules/*.blend','Modules/*.fbx','Modules/*.json')
            for r in ['WoodenBucklerSerratedRim20261206','WoodenBucklerForgedSteelGrip20261206','WoodenBucklerWoodBodyClean20261206','WoodenBucklerNotchedRim20261206']:
                inputs+=selected(ART+r+'/','*receipt*.json')
        cmd='active_heads.py JOB'if g=='OH02'else 'rebuild.py JOB '+fn
        study(g,uid,jobs,inputs,[cmd,'seats.py FIT_JOB'],assembly=read(WORK/'Seats01'/(g+'.json')),coverage=fit[g])
    torch_inputs=selected(T,'HearthWrapR7/*.py','HearthWrapR7/*.blend','HearthWrapR7/*.hlsl','HearthWrapR7/Export/*','ReachGaitR5/*.py','ReachGaitR5/Export/Carry.json','StaffGripR6/*.py','StaffGripR6/Export/*.json','WindResponseR10/*.py')
    torch_inputs+=selected(CXX,'WoodenTorch*.h','WoodenTorch*.cpp')+selected(CXX+'Staff/','StaffGripPose.*','StaffPrimaryKeys.h')+[CH+'FPSBodyTorchPose.inl']
    for r in ('HearthWrapR7-20261123','StaffGripR6-20261123','ReachGaitR5-20261123','DualMainStrikeR16-20261123','QuickStrikeR15-20261123','WindResponseR10-20261123'):
        torch_inputs+=selected(ART+'WoodenTorch/'+r+'/','assets-saved.json','published.json','*receipt*.json')
    study('OH04','ue_wooden_torch',['Torch03'],torch_inputs,['rebuild.py JOB torch'])
    b=hardware('Spellbook')+selected(B,'*.md','*.json','*.py','original-source.zip','Spellbook_Alchemy.blend','source-import.blend','GripPhotoV3/*.json','GripPhotoV3/*.blend','Focus/PalmUpPreviewV23/*.blend','Focus/PalmUpPreviewV23/*.py','Focus/PalmUpOpeningV24/*.py','Focus/PalmUpOpeningV24/*.blend')
    b+=selected(EDGE,'*')+selected(SPB,'*.json')+selected('Tools/Items/AlchemyBinding/','*.py')+[CH+'FPSPlayerBodySpellbook.cpp',CH+'FPSPlayerBodyEquipment.cpp',TOOL+'grip-baseline.json',TOOL+'book_state.py']
    study('BK01','ue_alchemy_spellbook',['Book02'],b,['rebuild.py JOB book'])
    for k in ('B11','C03'):
        redirect=read(WORK/'Redirect01'/(k+'.json'))
        inputs=[TOOL+'proof.py',TOOL+'redirects.py',TOOL+'active_heads.py',TOOL+'heads.py',TOOL+'finish.py',TOOL+'heads-baseline.json',TOOL+'neck.py',TOOL+'crescent_form.py']
        if k=='B11':
            jobs=['Book02'];inputs+=b+[LIB];ident='ue_alchemy_spellbook'
        else:
            jobs=['HeadsLive01','Finish01'];ident='ue_tactical_hatchet'
            inputs+=[CHOICES[key][0]for key in CHOICES]+[TOOL+'steel.npz',TOOL+'shape_state.py',TOOL+'bind.py',AUX]+batch('Heads01')
            inputs+=selected(R,'SwiftCrescent.json','Export/*.fbx','Textures/*.png')+selected(F,'*.json','*.py')
            inputs+=selected(H,'*.py','*.json','Export/*.fbx','*.blend','HeavyCleaver/Textures/*.png','FoldedArc/Textures/*.png')
            inputs+=selected(LEAF,'*.json','*.blend','*.py','Export/*.fbx','Textures/*.png')+selected(R5,'*.json','Export/*.fbx','*.blend')+selected(G,'Export/*.fbx','*.json')
            inputs+=selected(H,'Icons/*.png')+[RAW+'tactical-hatchet-modules.json',RAW+'shared-axe-blade-options.json']
        inputs+=list(redirect['redirects'])
        study(k,ident,jobs,inputs,['proof.py '+k+' JOB'],migration=redirect,selected_only=True)
if __name__=='__main__':main()
