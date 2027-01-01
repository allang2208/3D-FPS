"""Shared visual routes. Record each consumer, never retire the shared supplier."""
from sources17 import *
from mesh16 import mesh
LG='LegendaryIronSightAudit_20261225'
def visual(g):
    a=load(record(g)/'connections.json')
    outfit=RAW/'modular_outfits.json'
    document=load(outfit)
    keep={outfit};paths={};outfits={};parts={};src=ROOT/'Source/FPSGAME'
    def bind(key,n):
        p=package(n);require(n.startswith('/Game/')and plain(p)and p.is_file(),(key,n))
        keep.add(p);paths[key]=public(p)
    def pin(p,*needles):
        s=code(p).splitlines();lst={n:next((i for i,t in enumerate(s,1)if n in t),0)for n in needles}
        require(all(lst.values()),(p,lst))
        keep.add(p);parts[rel(p)]=lst
    v10=set(load(HAND.parent/'source_index.json')['targets'])
    for name,d in {'default':document,**document['body_variants']}.items():
        entry=outfits[name]={}
        for role,s in SK[g].items():
            n='/Game/Weapons/'+s
            t=d['profiles'][n+'.'+Path(s).name]
            require(t['rig_profile']==g and n in v10 and t['base'].split('.')[0]in v10,(name,role,t['rig_profile'],t['base'],n in v10))
            entry[role]={k:t.get(k)for k in ('rig_profile','native_bare_arms','separate_gloves','base','gloves','original_gloved_arms','original_gloved_source')}
            for k,v in entry[role].items():
                if type(v)==str and v.startswith('/Game/'):bind('/'.join([name,role,k]),v)
        entry['gloves']={}
        for key,v in d['items'].items():
            if v.get('slot')!=3:continue
            group={k:v.get(k,{}).get(g)for k in ('rig_meshes','skin_meshes')}
            for k,p in group.items():
                if p:bind('/'.join([name,key,k]),p)
            group.update({k:v.get(k)for k in ('first_person_mode','glove_in_base')})
            entry['gloves'][key]=group
        for key,tag in [('ue_field_gloves_black','BlackLeatherStitchWearV4'),('ue_original_gloves','GloveCompanionDetail20260928/Tactical')]:
            require(tag+'/'+g+'/'in entry['gloves'][key]['rig_meshes'],key)
    pin(src/'Characters/FPSModularOutfitComponent.cpp','GloveSkin','rig_profile','first_person_mode','separate_gloves','PartMesh(Gloves')
    sight='AKMSoviet::' if g=='AKM'else 'A762WeaponAssets::'
    pin(src/'FPSGAMECharacterViewmodel.cpp',sight+('Front' if g=='AKM'else 'IronFrontSight'),'LegendaryIronSights::ResolveADSPoints')
    pin(src/'FPSGAMECharacterFiring.cpp',sight+'Matches','RifleSuppressedVariants','RifleFireVariants','ColdSteelEnchantmentCombat')
    pin(C/'M4FoldingSights.cpp','WPN_root','LegendaryIronSights::FindForHost','A762WeaponAssets::SightPath')
    pin(src/'Characters/FPSBodyGunAim.cpp','A762WeaponAssets::IronFrontSight')
    pin(C/'DealerEnchantmentComponent.cpp','HasAuthority','FShot')
    pin(C/'ColdSteelEnchantmentCombat.cpp','Enchantment')
    irons={}
    if g=='AKM':
        pin(C/'LegendaryIronSightAssets.h','AKMBlackFalcon::InstalledOn','AKMAegisSpec','SM_AKMAegis_FrontSight')
        pin(C/'AKMSovietCalibration.h','AKMBlackFalcon::RaisedMeshPath','AKMRedRidge::TrimmedBaseMeshPath','FVector Front','FVector Rear')
        pin(C/'AKMFireLanceRotorComponent.cpp','NS_AKM_FireLance_LanceTip')
        pin(C/'AKMFireLanceKineticComponent.h','NS_AKM_FireLance_Breakthrough','ImpactSound1PPath')
        for name in ('AKMFireLanceKineticComponent.h','AKMRedRidge.h','AKMBodyExterior.h','AKMBlackFalcon.h','AKMGunShieldComponent.h'):
            p=C/name
            if not p.exists():continue
            keep.add(p)
            for q in re.findall(r'TEXT\("(/Game/[A-Za-z0-9_/.]+)"\)',code(p)):
                if '.'in q:bind(name+'/'+Path(q).stem,q)
        d=W/LG;mf=d/'cnc_irons_manifest.json'
        keep.update([mf,d/'ue_import_receipt.json',d/'Master/LegendaryIronSights_Master.blend',d/'FBX/SK_AKM_Aegis_CleanRail.fbx'])
        keep.update(walk(U/LG))
        themes=load(mf)['themes']
        for theme in ('AKMAegis','AKMFireLance'):
            v=themes[theme];keep.update(map(Path,v['textures'].values()))
            for end in ('Rear','Front'):
                ref='SM_'+theme+'_'+end+'Sight';lods=v[end.lower()+'_lods']
                if theme=='AKMAegis':bind('iron/'+ref,'/Game/Weapons/LegendaryIronSights_20261225/Meshes/'+ref)
                require(len(lods)==4,ref)
                for j,row in enumerate(lods):
                    p=Path(row['fbx']);require(p.name==ref+'_LOD'+str(j)+'.fbx'and p.parent==d/'FBX',p)
                    geo,_=mesh(p);require(len(geo['/PolygonVertexIndex'])==3*row['tris'],(p,row))
                    keep.add(p);irons[rel(p)]=row['tris']
        aim='Soviet calibration wins for all three first-person hosts. Aegis mounts separately. Fire Lance uses integrated V5 sights.'
    else:
        pin(C/'A762WeaponAssets.h','SightPath','IronFrontSight','IronRearSight','SightHinges')
        for end in ('Front','Rear'):bind('iron/'+end,'/Game/Weapons/A762/Accessories05/Meshes/SM_A762_'+end+'Sight')
        aim='A762 hinge meshes and bore calibration belong to A762 even where MW19 animations share upstream AKM actions.'
    more={}
    if g=='A762':
        from current762 import accessories
        more=accessories()
        for path,needle in [('SVDRefinedFinish20260923/read_inputs.py','M_A762_UpperReceiver03'),('LMG20120260927/Material21/finish_recipe.py','T_A762_RebuiltFinish'),('PSO1Russian20260923/read_sources.py','T_A762_RebuiltFinish')]:
            pin(D/path,needle)
        bind('shared/A762_finish','/Game/Weapons/A762/Refinement03/Textures/T_A762_RebuiltFinish')
        bind('shared/A762_surface','/Game/Weapons/A762/Refinement03/Materials/M_A762_UpperReceiver03')
        keep.add(D/'A762Meshy20260920/Refinement03/Textures/T_A762_RebuiltFinish.png')
        for name in ('A762Amethyst.h','A762AmethystComponent.h','A762EMRail.h','A762EMRail.cpp'):
            p=C/name;keep.add(p)
            for q in re.findall(r'TEXT\("(/Game/[A-Za-z0-9_/.]+)"\)',code(p)):
                if '.'in q and q.startswith('/Game/Weapons/A762/'):bind(name+'/'+Path(q).stem,q)
    hashes={rel(p):sha(p)for p in keep}
    require(not set(hashes)&set(load(record(g)/'legacy.json')),g)
    return dict(**more,paths=paths,code=parts,profiles=outfits,irons=irons,aim=aim,hashes=hashes)
if __name__=='__main__':
    g=sys.argv[1];q=visual(g);print(g,len(q['paths']),len(q['hashes']),len(q['irons']),len(set(q['paths'].values())))
    if 'record'in sys.argv:dump(record(g)/'shared.json',q)
