from rebuild05 import *
def receipt(p):return {'path':p.resolve().as_posix(),'sha256':digest(p) if p.is_file() else None}
d=root/'Content'
anim=b/'M4A1_MW19_20261217/R8/Animation'
refs={}
for p in (d/'Weapons/M4A1_MW19_R8/QBZ191/Animations').glob('*.uasset'):
 name=p.stem.split('_MW19_')[-1]
 r=anim/'Poses'/(name.removesuffix('_ext')+'.npz')
 refs[name]=dict(donor=receipt(r))
 if name.startswith('reload'):refs[name]['approved']=receipt(v/'Accepted'/('QBZ191_'+name+'.npz'))
archive=json.loads((b/'M4FamilyReloadAndTossFix_20261229/Accepted_Final/accepted_manifest.json').read_text('utf-8-sig'))
indexed=[receipt(P(row['archived'])) for k,row in archive['files'].items() if 'QBZ191' in k]
materials=[receipt(p) for p in (d/'ColdSteelData/Icons').glob('ue_qbz191*.uasset')]
audio=[receipt(p) for p in (d/'Weapons/M4A1_MW19_R8/Audio').glob('*.uasset')]
shared=[receipt(p) for p in [s/'BareSkinV10_20261226/Master/M4_BareArmsV10.blend',b/'M4A1_MW19_20261217/R8/Source/source.json',s/'M4Infima/Original/Blender_Source_Files_FreeFpsTemplate/Rigs/AssaultRifle/RIG_AssaultRifle.blend',s/'M4Infima/Original/Blender_Source_Files_FreeFpsTemplate/Rigs/Manny/RIG_UE5_Manny.blend']]
save('shared.json',dict(motion=refs,archived_paths=indexed,icons=materials,audio_bank=audio,shared=shared))
print(len(refs),sum(1 for x in indexed if x['sha256']),len(materials),len(audio),[x for x in shared if not x['sha256']])
