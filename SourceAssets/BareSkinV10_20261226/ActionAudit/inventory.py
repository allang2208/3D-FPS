"""Read-only registry scan using original/canonical skeleton packages."""
import unreal as u, json, re
from pathlib import Path
P=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
W=P/'Work/BareSkinV10_20261226'
D=W/'ActionAudit'
reg=u.AssetRegistryHelpers.get_asset_registry()
reg.wait_for_completion()
opt=u.AssetRegistryDependencyOptions(include_soft_package_references=True, include_hard_package_references=True)
cfg=json.loads((W/'settings.json').read_text())['meshes']
sks=sorted(set(d['bones'].split('.')[0] for d in cfg.values()))
out={};others={};models={};refs={}
for sk in sks:
    for entry in reg.get_referencers(sk,opt):
        path=str(entry)
        if not path.startswith('/Game/'):continue
        for a in reg.get_assets_by_package_name(entry):
            kind=str(a.asset_class_path.asset_name)
            if kind=='AnimSequence':
                tag=str(a.get_tag_value('Skeleton'))
                if '/Game/' in tag and sk not in tag:continue
                out[path]=dict(skeleton=sk,frames=str(a.get_tag_value('NumberOfFrames')),length=str(a.get_tag_value('SequenceLength')),rate=str(a.get_tag_value('FrameRate')))
            elif kind=='SkeletalMesh':models[path]=sk
            else:others[path]=kind
for m in ['BareSkinV9/MI_BareSkinV9','BareSkinV9M4/MI_M4SkinV9','KaitlinPlayer20261023/ViewSkin/MI_Kaitlin_V9','BareSkinV10/MI_BareSkinV10','BareSkinV10/MI_Kaitlin_V10']:
    for ref in reg.get_referencers('/Game/Characters/ModularOutfit20260924/'+m,opt):
        for a in reg.get_assets_by_package_name(ref):
            if str(a.asset_class_path.asset_name)=='SkeletalMesh':refs[str(ref)]=m
index=dict(skeletons=sks,sequences=out,others=others,models=models,skins=refs)
(D/'registry.json').write_text(json.dumps(index,indent=1,sort_keys=True))
print('V10AUDIT registry',len(out),len(models),len(others),len(refs),flush=True)
