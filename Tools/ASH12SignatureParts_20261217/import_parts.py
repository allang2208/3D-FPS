"""UE 5.8, dedicated isolated project. Mount source materials read-only; author only the dedicated packages."""
from pathlib import Path
import unreal as u,json,shutil,hashlib
root=Path(__file__).resolve().parents[2]
work=root/'Work/ASH12SignatureParts_20261217'
art=work/'Art'
host=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
if host!=Path('F:/FPSGAMEData/ArtProduction/ASH12SignatureParts_20261217/Stage').resolve():raise RuntimeError('Signature studio only')
D='/Game/Weapons/ASH12/Signature_20261217'
A=u.AssetToolsHelpers.get_asset_tools();E=u.EditorAssetLibrary
L=u.MaterialEditingLibrary
S=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
record={}
def save(asset):
 asset.modify()
 if not E.save_loaded_asset(asset,False):raise RuntimeError(asset.get_path_name())
 record[asset.get_path_name()]=dict(type=asset.get_class().get_name())
 u.log('ASH_SIG_SAVED '+asset.get_path_name())
def load(path):
 obj=u.load_asset(path)
 if not obj:raise RuntimeError(path)
 return obj
def node(mat,kind,**values):
 obj=L.create_material_expression(mat,kind)
 for k,v in values.items():obj.set_editor_property(k,v)
 return obj
def output(mat,source,key):
 if not L.connect_material_property(source,'',getattr(u.MaterialProperty,'MP_'+key)):raise RuntimeError(key)
def finish(code,srgb,metal,rough):
 name='M_AS_'+code;loc=D+'/'+name
 mat=load(loc) if E.does_asset_exist(loc) else A.create_asset(name,D,u.Material,u.MaterialFactoryNew())
 for obj in list(L.get_material_expressions(mat)):L.delete_material_expression(mat,obj)
 color=u.LinearColor(*[float(x/255.)**2.2 for x in bytes.fromhex(srgb)],1.)
 base=node(mat,u.MaterialExpressionConstant3Vector,constant=color)
 if code=='EclipseWeave':
  uv=node(mat,u.MaterialExpressionTextureCoordinate)
  expr=node(mat,u.MaterialExpressionCustom,description='Graphite twill / sealed satin warp',code="""
float2 t=float2(UV.x+UV.y, UV.x-UV.y)*12.0;
float2 d=frac(t)-.5;
float select=step(2.0,fmod(abs(floor(t.x)+floor(t.y)+2048.),4.0));
float wave=cos(6.283185*lerp(d.x,d.y,select));
float grain=saturate(1.-max(fwidth(t.x),fwidth(t.y))*1.35);
float light=lerp(1.,.58+.42*wave+.76*select,grain);
return float3(.0205,.023,.031)*light;
""",output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
  pin=u.CustomInput();pin.set_editor_property('input_name','UV');expr.set_editor_property('inputs',[pin])
  if not L.connect_material_expressions(uv,'',expr,'UV'):raise RuntimeError('Weave UV')
  base=expr
 output(mat,base,'BASE_COLOR')
 for prop,val in (('METALLIC',metal),('ROUGHNESS',rough)):
  output(mat,node(mat,u.MaterialExpressionConstant,r=val),prop)
 L.layout_material_expressions(mat)
 err=L.recompile_material(mat)
 if err:raise RuntimeError(str(err))
 L.get_statistics(mat)
 save(mat)
 return mat
mats={'EclipseTrim':load('/Game/Weapons/ASH12/EclipseX_R3/Materials/M_EX_C_Trim'),
      'RoseMedal':load('/Game/Weapons/ASH12/RoseLine_R3/Materials/M_RL_C_Medallion'),
      'RoseSilk':load('/Game/Weapons/ASH12/RoseLine_R3/Materials/M_RL_D_Silk')}
for name in ('SoftPad','Shell','Steel'):
 mats['ASH12Cheek_'+name]=load('/Game/Weapons/ASH12/CheekRest20260919/Materials/M_ASH12_Cheek_'+name)
for recipe in [('EclipseScarlet','be293b',.49,.29),('EclipseTitanium','646572',.86,.26),('EclipseWeave','282934',.18,.48),('EclipseGasket','1b1b21',.1,.63)]:
 mats[recipe[0]]=finish(*recipe)
for row in json.loads((work/'pads.json').read_text())+json.loads((work/'cells.json').read_text()):
 name=row['mesh']
 opts=u.FbxImportUI();opts.automated_import_should_detect_type=False;opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
 opts.import_as_skeletal=False;opts.import_materials=False;opts.import_textures=False;opts.import_animations=False
 imp=opts.static_mesh_import_data
 imp.combine_meshes=True;imp.convert_scene_unit=False
 imp.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
 imp.generate_lightmap_u_vs=False;imp.auto_generate_collision=False
 task=u.AssetImportTask();task.automated=True;task.replace_existing=True;task.save=False
 task.filename=str(art/(name+'.fbx'));task.destination_path=D;task.destination_name=name
 task.options=opts;task.factory=u.FbxFactory();A.import_asset_tasks([task])
 mesh=load(D+'/'+name);mesh.modify()
 slots=mesh.static_materials
 for i,slot in enumerate(slots):
  key=str(slot.material_slot_name)
  if key not in mats:
   key=str(slot.get_editor_property('imported_material_slot_name'))
  if key not in mats:
   if len(slots)!=len(row['materials']):raise RuntimeError('Slot mismatch '+name+' '+key)
   key=row['materials'][i]
  slot.material_interface=mats[key];slots[i]=slot
 mesh.set_editor_property('static_materials',slots)
 ns=mesh.get_editor_property('nanite_settings');ns.set_editor_property('enabled',False);mesh.set_editor_property('nanite_settings',ns)
 red=u.StaticMeshReductionOptions();red.auto_compute_lod_screen_size=False
 red.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=f,screen_size=s) for f,s in [(1.,1.),(.55,.075),(.24,.032)]]
 S.set_lods(mesh,red)
 for i in range(S.get_lod_count(mesh)):
  b=S.get_lod_build_settings(mesh,i);b.set_editor_property('use_full_precision_u_vs',True);S.set_lod_build_settings(mesh,i,b)
 save(mesh)
 record[mesh.get_path_name()].update(materials=[a.material_interface.get_path_name() for a in mesh.static_materials],lods=S.get_lod_count(mesh))
for filename in json.loads((work/'icon_keys.json').read_text()):
 for suffix in ('','FramedFirearms'):
  folder=Path('ColdSteelData/AttachmentIcons20260913')/suffix
  path=host/'Content'/folder/filename;shutil.copy2(work/'Icons'/suffix/filename,path)
  dest='/Game/'+folder.as_posix();name=path.stem
  task=u.AssetImportTask();task.automated=True;task.replace_existing=True;task.save=False
  task.filename=str(path);task.destination_path=dest;task.destination_name=name;A.import_asset_tasks([task])
  tx=load(dest+'/'+name);tx.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_UI)
  tx.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_EDITOR_ICON)
  tx.set_editor_property('never_stream',True);tx.set_editor_property('srgb',True)
  save(tx)
(work/'Records/import.json').write_text(json.dumps(record,indent=2))
u.log('ASH_SIG_FINISHED '+str(len(record)))
