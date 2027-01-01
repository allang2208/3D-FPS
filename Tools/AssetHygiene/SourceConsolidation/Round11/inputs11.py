"""A762-only edit. Inventory physical support and cross-weapon consumers separately."""
from r11 import *
import zlib
UE=F.parents[1]/'Content'
OLD=REC.parent/'Consolidation-20261231-1316'
rig=load(D/LIB/'Editions/GripsCollection_20261229.json')['shared']
joint=D/'RifleMagazineGrip20260922/IndexClearanceV4'
thumb=D/'AKMA762GripTwist20260925'
left,right,model=[D/k for k in GROUPS['A762']]
def extras(g):
    require(g=='A762',g)
    data={}
    def add(root,item,code=False):
        for p in files(root/item):
            if '__pycache__' in p.parts or p.suffix=='.pyc':continue
            if code and p.suffix.lower() not in ('.py','.ps1','.json','.txt','.md','.cpp','.h','.inl'):continue
            if p.is_relative_to(D) and p.relative_to(D).parts[0] in GROUPS[g]:continue
            rel={D:'SourceAssets/',F:'External/',ROOT:'',UE:'Content/'}[root]+p.relative_to(root).as_posix()
            data[rel]=p
    for item in load(OLD/'Donors/inputs-manifest.json').values():
        p=Path(item['path']);require(p.is_relative_to(D),p)
        add(D,p.relative_to(D))
    for p in (OLD/'routes-after.json',OLD/'Donors/inputs-manifest.json',OLD/'Donors/inputs-verified.json'):
        data['Evidence/Round9/'+p.name]=p
    for n,r in rig.items():
        require(sha(D/r['source'])==r['sha256'],n)
        for name in {n,r['source']}:add(D,name)
    for item in ('ASH12RightEdgeCharge20260919 M4WrapGrip20260910/M4_Hand_MAT_Editable.blend M4TacticalToss20260910/M4_Hand_MAT_Editable.blend '
                 'SVDCompletion20260923 SVDHandRepair20260923 SVDDragunov20260922/Authored/SK_SVD_Viewmodel.blend '
                 'A762DrumJoint20260926 A762DrumNeck20260925 A762ReceiverGrip20261001 A762ExtendedMagazine20261001 A762GripClearance20261001 '
                 'RifleMagazineGrip20260922/IndexClearanceV4/A762 AKMA762GripTwist20260925/v4/A762').split():add(D,item)
    for path in (joint.parent,joint,thumb):
        for p in path.iterdir():
            if p.is_file() and p.suffix.lower() in ('.py','.json','.md','.ps1'):add(D,p.relative_to(D))
    for k in load(joint/'sources.json')['animations']:
        if k['gun']=='AKM':
            part=Path(k['magazine'])/k['family']/(Path(k['asset']).name+'.blend')
            for root in (joint/'AKM',thumb/'v4/AKM'):
                for p in (root/part,(root/part).with_suffix('.fbx')):add(D,p.relative_to(D))
    for s in ('A762TacticalSeat_20261219','A762TacticalReview_20261219','ReloadStages20260922','SVDUpgrade_20261225'):
        add(ROOT,'Tools/Weapons/'+s,True)
    for s in ('A762V2_20261209','AKM_MW19_Game_20261218','AKM_MW19_GMod_20261218'):add(ROOT,'Tools/'+s,True)
    for name in ('A762WeaponAssets.h','AKMMW19Assets.h','AKMMW19Camera.inl','SVDMW19Assets.h','SVDMW19Camera.inl','SVDWeaponAssets.h','GripPoseLayer.cpp'):
        add(ROOT,'Source/FPSGAME/Weapons/'+name)
    for branch in ('AKM_MW19_20261218','SVD_MW19_GMod_20261222','SVDUpgrade_20261225'):add(F,'Weapons/'+branch)
    for s in ('A762','AKM_MW19_R1','SVD_MW19_20261223','SVDDragunov20260922','SVDUpgrade_20261225',
              'M4HK416Replica/SK_M4_HK416_Skeleton.uasset','M4InfimaRigV4/BC_M4Viewmodel.uasset',
              'AKMIntegration/SovietFab/RearGrip20260913/SK_AKM_MannyNative.uasset'):
        add(UE,'Weapons/'+s)
    for f in (D/LIB/'Editions').glob('*.json'):
        if f==D/indexfile(g):continue
        plan=load(f)
        for name,row in plan.get('sources',{}).items():
            if 'SourceAssets/'+name not in data or not row.get('recipe'):continue
            add(D,f.relative_to(D));add(D,row['recipe'])
            recipe=json.loads(zlib.decompress((D/row['recipe']).read_bytes()))
            for _,im,_,_ in recipe['images']:add(D,im)
            for lib in row.get('dependencies',[]):add(D,plan['shared'][lib]['source'])
    require(not set(TARGETS[g]).intersection(p.relative_to(D).as_posix()for p in data.values()if p.is_relative_to(D)),g)
    return data
if __name__=='__main__':
    group='A762';sources=extras(group)
    size=sum(p.stat().st_size for p in sources.values())
    print(now(),len(sources),size,flush=True)
    if sys.argv[1]=='backup':
        require(shutil.disk_usage(NAS.parent).free>size+5*2**30,'Y capacity')
        archive(group,'Inputs',sources)
