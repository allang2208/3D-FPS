import unreal as u,os,json
from pathlib import Path
h=Path(os.environ['SW_HOST'])
folder='/Game/Monsters/MineZombies/ShadowWidow/Materials/'
original=json.loads((h/'Receipts/expressions.json').read_text())
mats=[u.load_asset(folder+k) for k,seq in original.items() if sum(x['type']=='TextureSample' for x in seq)==3]
assert len(mats)==6
nodes=[n for n in u.ObjectIterator(u.MaterialExpressionTextureSample) if n.get_outer() in mats]
assert len(nodes)==18
shared=u.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS
summary=[]
for n in nodes:
 t=n.get_editor_property('texture')
 q={k:str(t.get_editor_property(k)) for k in ('address_x','address_y','filter','lod_group','never_stream','lod_bias','compression_settings','srgb')}
 q.update(name=t.get_name(),material=n.get_outer().get_name(),old=str(n.get_editor_property('sampler_source')))
 summary.append(q)
(h/'Receipts/samplers-input.json').write_text(json.dumps(summary,indent=1))
assert all('TA_WRAP' in q['address_x'] and 'TA_WRAP' in q['address_y'] and 'TF_DEFAULT' in q['filter'] and 'TEXTUREGROUP_WORLD' in q['lod_group'] for q in summary),summary[0]
for n in nodes:n.set_editor_property('sampler_source',shared)
for m in mats:
 u.MaterialEditingLibrary.recompile_material(m)
 if not u.EditorAssetLibrary.save_loaded_asset(m,False): raise ValueError(m)
print('SHARED_WRAP',len(nodes))
