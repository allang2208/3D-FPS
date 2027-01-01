"""Offline policy checks. Synthetic catalogs and fake meshes only; no UE process."""
import json
from pathlib import Path
import sys
import uuid

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'Audit'))
import prepare_scope as policy
from world_scope import route_hashes, M14, PAIRS


def run():
    root=policy.PROJECT/'Work/QACookScope'/('policy-'+uuid.uuid4().hex[:12])
    policy.PROJECT=root
    policy.CONTENT=root/'Content'
    policy.POLICY=root/'Config/Packaging'
    policy.POLICY.mkdir(parents=True)
    (root/'Source').mkdir()
    (root/'Config/DefaultGame.ini').write_text(
        '+DirectoriesToAlwaysCook=(Path="/Game/Characters/BackpackFit20261024")\n'
        '+DirectoriesToAlwaysCook=(Path="/Game/Weapons/Saiga12K")\n'
        '+DirectoriesToAlwaysCook=(Path="/Game/Monsters/SpiralPillarM14")\n'
        '+DirectoriesToAlwaysCook=(Path="/Game/Characters/ModularOutfit20260924")\n')
    names=dict(same=policy.PACK+'Early/SK_Unchanged',edited=policy.PACK+'Early/SK_Edited',
               catalog=policy.PACK+'Early/SK_Catalog',prefix=policy.WEAR+'Early/SM_Belt_new',
               byname=policy.PACK+'Early/SK_SelectByName',cuff=policy.WEAR+'Wardrobe20261226/SoftRobeViewR1/SK_Test',
               pin=policy.PACK+'Early/SK_Pin',new=policy.PACK+'Early/SK_NotReviewed',
               resized=policy.PACK+'Early/SK_Resized')
    rows=[]
    for role,name in names.items():
        file=policy.CONTENT/(name[6:]+'.uasset')
        file.parent.mkdir(parents=True,exist_ok=True)
        file.write_bytes(b'fake')
        if role!='new':
            rows.append(f'{policy.digest(file)}\t4\t{name}')
        if role=='edited':file.write_bytes(b'edit')
        if role=='resized':file.write_bytes(b'longer')
    (policy.POLICY/'QAReviewedMeshes.tsv').write_text('\n'.join(rows))
    (policy.POLICY/'QADynamicPackages.txt').write_text(names['pin'])
    (policy.POLICY/'RequiredRuntimePackages.txt').write_text('')
    (root/'Source/Remote.cpp').write_text('TEXT("'+policy.WEAR+'Early/SM_Belt_%s"); TEXT("SK_SelectByName")')
    data=policy.CONTENT/'ColdSteelData'
    data.mkdir()
    (data/'modular_outfits.json').write_text(json.dumps({'world_mesh_by_shirt':{'robe':names['catalog']}}))
    # Synthetic field policy with an embedded UTF-16 actor catalog, a formerly
    # unused branch, and a pair whose old data asset is referenced again.
    root12='/Game/Weapons/Saiga12K/'
    pin=root12+'Detail20261018/SM_Live'
    dead=root12+'Refined20261017/Attachments/SM_Old'
    room=root12+'Refined20261017/Attachments/SM_Multi'
    child=M14+'SK_M14_XPBDCorpse_v17'
    owner=PAIRS[child]
    approved={dead:('StaticMesh','Saiga'),room:('StaticMesh','Saiga'),child:('SkeletalMesh','M14'),
              owner:('M14SoftBodyData','M14')}
    for name in [pin,*approved]:
        p=policy.CONTENT/(name[6:]+'.uasset')
        p.parent.mkdir(exist_ok=True,parents=True)
        p.write_bytes(b'fake')
    actor=policy.CONTENT/'__ExternalActors__/Map/01.uasset'
    actor.parent.mkdir(exist_ok=True,parents=True)
    actor.write_bytes(b'!'+(room+'.SM_Multi').encode('utf-16le')+b'!'+owner.encode('ascii'))
    watch=route_hashes(root,{},set())
    field=[]
    for name,(kind,group) in approved.items():
        file=policy.CONTENT/(name[6:]+'.uasset')
        field.append('\t'.join([policy.digest(file),'4',name,kind,group,pin,watch(group,name)]))
    (policy.POLICY/'QAFieldPackages.tsv').write_text('\n'.join(field))
    (policy.POLICY/'QAFieldPins.txt').write_text(pin)
    policy.plan(root/'out')
    lines=(root/'out/plan.txt').read_text().splitlines()
    assert [s for s in lines if s.startswith('-')]==['-4\t'+names['same'],'-4\t'+dead]
    assert '+'+pin in lines
    (root/'Source/Remote.cpp').write_text((root/'Source/Remote.cpp').read_text()+' TEXT("'+root12+'Refined20261017/Attachments/SM_%s")')
    policy.plan(root/'new-route')
    assert '-4\t'+dead not in (root/'new-route/plan.txt').read_text().splitlines()
    for key in ('catalog','pin','cuff'):
        assert '+'+names[key] in lines
    assert all(names['new'] not in s for s in lines)
    print('PASS: only reviewed assets without active paths, embedded links or retained owners were proposed.',root)


if __name__=='__main__':
    run()
