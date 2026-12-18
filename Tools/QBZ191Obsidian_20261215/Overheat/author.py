"""Create only new VFX packages in the isolated UE authoring project."""
from pathlib import Path
import unreal as u,json,os
src=Path(os.environ['QBZ_HEAT_ART'])
dest='/Game/Weapons/QBZ191/Obsidian20261216/Heat'
E=u.EditorAssetLibrary;A=u.AssetToolsHelpers.get_asset_tools();L=u.MaterialEditingLibrary
record=[]
def save(obj):
 obj.modify()
 if not E.save_loaded_asset(obj,False):raise RuntimeError('Save failed '+obj.get_name())
 record.append(obj.get_path_name())
texName='T_QBZ191_HeatMask'
i=u.AssetImportTask();i.automated=True;i.replace_existing=True;i.destination_name=texName;i.destination_path=dest;i.filename=str(src/(texName+'.png'));i.save=False
A.import_asset_tasks([i]);tx=u.load_asset(dest+'/'+texName)
if not tx:raise RuntimeError(texName)
tx.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_MASKS)
tx.set_editor_property('srgb',False)
tx.set_editor_property('virtual_texture_streaming',False)
tx.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_WEAPON)
save(tx)
def surface(name,cap):
 path=dest+'/'+name
 mat=u.load_asset(path) if E.does_asset_exist(path) else A.create_asset(name,dest,u.Material,u.MaterialFactoryNew())
 L.delete_all_material_expressions(mat)
 mat.set_editor_property('blend_mode',u.BlendMode.BLEND_ADDITIVE)
 mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
 mat.set_editor_property('disable_depth_test',False)
 L.set_material_usage(mat,u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
 def node(cls,x,y,**kwargs):
  obj=L.create_material_expression(mat,cls,x,y)
  for k,v in kwargs.items():obj.set_editor_property(k,v)
  return obj
 heat=node(u.MaterialExpressionScalarParameter,-1090,-310,parameter_name='Heat01',default_value=0.)
 clock=node(u.MaterialExpressionTime,-1090,-150)
 edge=node(u.MaterialExpressionFresnel,-1090,32)
 uv=node(u.MaterialExpressionTextureCoordinate,-1090,305,coordinate_index=0)
 params=[('HeatAmount',heat,''),('ClockSeconds',clock,''),('RimLight',edge,''),('ArtUV',uv,'')]
 if not cap:
  sample=node(u.MaterialExpressionTextureSample,-840,435,texture=tx,sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
  params.append(('HeatMask',sample,'RGB'))
 custom=node(u.MaterialExpressionCustom,-389,-148,description='Spiral heat / gold flow',output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
 pins=[]
 for key,_,_ in params:
  p=u.CustomInput();p.set_editor_property('input_name',key);pins.append(p)
 custom.set_editor_property('inputs',pins)
 custom.set_editor_property('code',(src/('Crown.ush' if cap else 'Spiral.ush')).read_text(encoding='utf-8-sig'))
 for key,n,out in params:
  if not L.connect_material_expressions(n,out,custom,key):raise RuntimeError('Unbound '+key)
 if not L.connect_material_property(custom,'',u.MaterialProperty.MP_EMISSIVE_COLOR):raise RuntimeError('emission')
 alpha=node(u.MaterialExpressionConstant,-334,261,r=1.)
 if not L.connect_material_property(alpha,'',u.MaterialProperty.MP_OPACITY):raise RuntimeError('opacity')
 L.recompile_material(mat);save(mat)
surface('M_SpiralHeat',False);surface('M_MoltenCrown',True)
Path(os.environ['QBZ_HEAT_OUTPUT']).write_text(json.dumps(record,indent=2),encoding='utf-8')
u.log('SPIRAL_HEAT_SAVED '+str(record))
