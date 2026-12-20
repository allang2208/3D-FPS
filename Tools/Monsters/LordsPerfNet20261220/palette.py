"""Consolidate only the 11 opaque two-sided constant expressions, with exactly their authored floats."""
import unreal as u,os,json
from pathlib import Path
h=Path(os.environ['SW_HOST'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(h/'Host').resolve():raise RuntimeError('private only')
base='/Game/Monsters/MineZombies/ShadowWidow'
a=u.EditorAssetLibrary;e=u.MaterialEditingLibrary;tools=u.AssetToolsHelpers.get_asset_tools()
folder=base+'/Materials'
order=['Tear_WineEdge','Tear_Oxblood','Tear_Ruby','Brass','SpunGold','Oxide','Gold','Recess','Malachite0','Malachite1','Malachite2']
def extract(k):
 m=u.load_asset(folder+'/M_SW_'+k)
 if not m or m.get_editor_property('blend_mode')!=u.BlendMode.BLEND_OPAQUE or not m.get_editor_property('two_sided'):raise ValueError(k)
 arr=[]
 for p in ['BASE_COLOR','ROUGHNESS','METALLIC','EMISSIVE_COLOR']:
  node=e.get_material_property_input_node(m,getattr(u.MaterialProperty,'MP_'+p))
  if not node and p=='EMISSIVE_COLOR':arr+=[0.]*3
  elif isinstance(node,u.MaterialExpressionConstant3Vector):
   c=node.get_editor_property('constant');arr += [c.r,c.g,c.b]
  elif isinstance(node,u.MaterialExpressionConstant):arr.append(node.get_editor_property('r'))
  else:raise RuntimeError(k+' unsupported '+str(node))
 return arr
rows=[extract(key) for key in order]
(h/'Receipts/palette.json').write_text(json.dumps(dict(zip(order,rows)),indent=2))
name='M_SW_Ornaments'
m=u.load_asset(folder+'/'+name) if a.does_asset_exist(folder+'/'+name) else tools.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
e.delete_all_material_expressions(m)
m.set_editor_property('two_sided',True);e.set_base_material_usage(m,u.MaterialUsage.MATUSAGE_SKELETAL_MESH,True)
coord=e.create_material_expression(m,u.MaterialExpressionTextureCoordinate,-850,0)
coord.set_editor_property('coordinate_index',1)
for i,(p,beg,width) in enumerate([('BASE_COLOR',0,3),('ROUGHNESS',3,1),('METALLIC',4,1),('EMISSIVE_COLOR',5,3)]):
 n=e.create_material_expression(m,u.MaterialExpressionCustom,-470,i*185)
 pin=u.CustomInput();pin.set_editor_property('input_name','CodeUV')
 n.set_editor_property('inputs',[pin]);n.set_editor_property('output_type',getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(width)))
 def literal(v):
  f=[format(x,'.10g') for x in v[beg:beg+width]]
  return 'float3('+','.join(f)+')' if len(f)>1 else 'float('+f[0]+')'
 v='int region=(int)clamp(floor(CodeUV.x+0.5),0.0,10.0);\n'
 # Balanced region tests. No texture fetch and no quantisation of the material parameters.
 def func(lo,hi):
  if len(set(literal(x) for x in rows[lo:hi]))==1:return 'return '+literal(rows[lo])+';'
  mid=(hi+lo)//2
  return 'if(region<'+str(mid)+'){'+func(lo,mid)+'}else{'+func(mid,hi)+'}'
 n.set_editor_property('code',v+func(0,len(rows)))
 if not e.connect_material_expressions(coord,'',n,'CodeUV') or not e.connect_material_property(n,'',getattr(u.MaterialProperty,'MP_'+p)):raise RuntimeError('Wiring '+p)
e.recompile_material(m)
if not a.save_loaded_asset(m,False):raise RuntimeError('save material')
dest=h/'Channels';dest.mkdir(exist_ok=True)
for f in (h/'Host/Content/Monsters/MineZombies/ShadowWidow/Textures').glob('*.uasset'):
 obj=u.load_asset(base+'/Textures/'+f.stem)
 task=u.AssetExportTask();task.object=obj;task.filename=str(dest/(f.stem+'.tga'));task.automated=True;task.prompt=False;task.replace_identical=True
 if not u.Exporter.run_asset_export_task(task):raise RuntimeError(str(task.errors))
print('PALETTE_READY',len(rows),flush=True)
