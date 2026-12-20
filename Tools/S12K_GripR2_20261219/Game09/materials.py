"""Compile the shared SM6 gun surface and author only V9 component instances."""
import unreal as u,json,os
from pathlib import Path
O=Path(os.environ['S12K_WORK']);B=Path(os.environ['S12K_BATCH'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(B/'Native').resolve():raise RuntimeError('Private project required')
E=u.EditorAssetLibrary;AT=u.AssetToolsHelpers.get_asset_tools();L=u.MaterialEditingLibrary
parent=u.load_asset('/Game/Weapons/Saiga12K/Photo07/M_S12K_Stamped07')
if not parent:raise RuntimeError('Missing S12K material parent')
folder='/Game/Weapons/Saiga12K/Photo09'
profiles={
 'Body':((.028,.031,.035),.702,.382),
 'ReceiverCover':((.027,.032,.039),.79,.349),
 'Handguard':((.013,.014,.016),.05,.441),
 'RearGrip':((.013,.014,.015),.056,.454),
 'Stock':((.013,.014,.015),.056,.454),
 'StockPad':((.0105,.0115,.012),.002,.68),
 'GasTube':((.025,.029,.033),.74,.355),
 'Barrel':((.021,.025,.029),.775,.348),
 'Fasteners':((.021,.024,.027),.77,.334),
 'LaserMark':((.024,.028,.032),.74,.47),
 'Safety':((.031,.035,.039),.72,.402)}
result={}
# This shared parent is read-only. Do not change its graph or persist it.
L.get_statistics(parent)
for k,(tint,metal,rough) in profiles.items():
 name='MI_Saiga12K_'+k;key=folder+'/'+name
 mi=u.load_asset(key) if E.does_asset_exist(key) else AT.create_asset(name,folder,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
 L.set_material_instance_parent(mi,parent)
 L.set_material_instance_vector_parameter_value(mi,'FinishColor',u.LinearColor(*tint,1.))
 for field,value in [('Metallic',metal),('Roughness',rough)]:
  L.set_material_instance_scalar_parameter_value(mi,field,value)
 L.update_material_instance(mi)
 L.get_statistics(mi)
 if not E.save_loaded_asset(mi,False):raise RuntimeError(key)
 result[k]=dict(path=key,tint=tint,metal=metal,roughness=rough,parent=parent.get_path_name())
 print('V9_COMPILE',key,flush=True)
(O/'materials.json').write_text(json.dumps(result,indent=2),'utf8')
