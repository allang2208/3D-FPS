"""Production material pass. Only the approved ROSELINE R3 packages are saved."""
from pathlib import Path
import unreal as u,json,os,hashlib
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
run=root/'Work/ASH12RoseLine_UE_20261215'
src=Path(os.environ.get('ROSELINE_SOURCE','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ASH12RoseLine_20261215/R3'))/'Textures'
if root.resolve()!=Path(os.environ.get('ROSELINE_HOST','D:/FPS3D/FPSGAME')).resolve():raise RuntimeError('Not the production project')
if not os.environ.get('ROSELINE_SOURCE'):
 level=u.get_editor_subsystem(u.LevelEditorSubsystem)
 if level and level.is_in_play_in_editor():raise RuntimeError('PIE_ACTIVE_NO_WRITE')
 if any(p.get_path_name().startswith('/Game/Weapons/ASH12/RoseLine_R3/') for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()):raise RuntimeError('Unsaved RoseLine content')
dest='/Game/Weapons/ASH12/RoseLine_R3'
E=u.EditorAssetLibrary
A=u.AssetToolsHelpers.get_asset_tools()
L=u.MaterialEditingLibrary
saved=[]
def save(a):
 a.modify()
 if not E.save_loaded_asset(a,False):raise RuntimeError('Save failed: '+a.get_path_name())
 saved.append(a.get_path_name())
def texture(pack,kind):
 p=src/pack/('T_RL_'+pack+'_'+kind+'.png')
 name=p.stem;directory=dest+'/Textures';path=directory+'/'+name
 stamp=hashlib.sha256(p.read_bytes()).hexdigest()
 if E.does_asset_exist(path):
  old=u.load_asset(path)
  if E.get_metadata_tag(old,'RoseLineSource')==stamp:return old
 t=u.AssetImportTask()
 t.automated=True;t.filename=str(p);t.destination_path=directory;t.destination_name=name
 t.replace_existing=True;t.save=False;A.import_asset_tasks([t])
 a=u.load_asset(path)
 if not a:raise RuntimeError('No texture '+path)
 n=kind=='NormalDX';mask=kind=='ORM'
 a.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_NORMALMAP if n else u.TextureCompressionSettings.TC_MASKS if mask else u.TextureCompressionSettings.TC_DEFAULT)
 a.set_editor_property('srgb',not (n or mask))
 a.set_editor_property('never_stream',False);a.set_editor_property('virtual_texture_streaming',False)
 a.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP if n else u.TextureGroup.TEXTUREGROUP_WEAPON_SPECULAR if mask else u.TextureGroup.TEXTUREGROUP_WEAPON)
 if n:a.set_editor_property('flip_green_channel',False)
 E.set_metadata_tag(a,'RoseLineSource',stamp);save(a)
 return a
def connect(mat,n,pin,prop):
 if not L.connect_material_property(n,pin,getattr(u.MaterialProperty,'MP_'+prop)):raise RuntimeError(prop)
def node(mat,klass,x,y):return L.create_material_expression(mat,klass,x,y)
def material(pack,strength=0):
 name='M_RL_'+pack;directory=dest+'/Materials'
 a=u.load_asset(directory+'/'+name) if E.does_asset_exist(directory+'/'+name) else A.create_asset(name,directory,u.Material,u.MaterialFactoryNew())
 L.delete_all_material_expressions(a)
 a.set_editor_property('used_with_skeletal_mesh',True)
 a.set_editor_property('used_with_morph_targets',True)
 if pack=='Resin':
  a.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
  a.set_editor_property('translucency_lighting_mode',u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
  a.set_editor_property('two_sided',False)
  tint=node(a,u.MaterialExpressionConstant3Vector,-630,-200)
  tint.set_editor_property('constant',u.LinearColor(.14,.13,.16,1));connect(a,tint,'','BASE_COLOR')
  fres=node(a,u.MaterialExpressionFresnel,-850,370)
  fres.set_editor_property('base_reflect_fraction',.145);fres.set_editor_property('exponent',3.7)
  connect(a,fres,'','OPACITY')
  for j,(prop,val) in enumerate([('ROUGHNESS',.135),('SPECULAR',.57),('METALLIC',.18)]):
   q=node(a,u.MaterialExpressionConstant,-320,-150+j*138);q.set_editor_property('r',val);connect(a,q,'',prop)
 elif pack in ('Letter','TrimSide','Ink'):
  c=node(a,u.MaterialExpressionConstant3Vector,-440,0)
  c.set_editor_property('constant',u.LinearColor(.35,.33,.36,1) if pack=='Letter' else u.LinearColor(.036,.029,.039,1) if pack=='Ink' else u.LinearColor(.046,.05,.06,1))
  connect(a,c,'','BASE_COLOR')
  for i,(prop,value) in enumerate([('METALLIC',.24 if pack=='Letter' else .68),('ROUGHNESS',.47 if pack=='Letter' else .41)]):
   f=node(a,u.MaterialExpressionConstant,-320,175+i*155);f.set_editor_property('r',value);connect(a,f,'',prop)
 else:
  for i,kind in enumerate(('BaseColor','ORM','NormalDX','Emissive')):
   tx=texture(pack,kind)
   n=node(a,u.MaterialExpressionTextureSample,-770,i*306-230)
   n.set_editor_property('texture',tx)
   n.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_NORMAL if kind=='NormalDX' else u.MaterialSamplerType.SAMPLERTYPE_MASKS if kind=='ORM' else u.MaterialSamplerType.SAMPLERTYPE_COLOR)
   if kind=='ORM':
    for ch,prop in zip('RGB',['AMBIENT_OCCLUSION','ROUGHNESS','METALLIC']):connect(a,n,ch,prop)
   elif kind=='Emissive':
    g=node(a,u.MaterialExpressionScalarParameter,-471,866);g.set_editor_property('parameter_name','RoseLineGlow');g.set_editor_property('default_value',strength)
    m=node(a,u.MaterialExpressionMultiply,-178,704)
    L.connect_material_expressions(n,'RGB',m,'A');L.connect_material_expressions(g,'',m,'B')
    connect(a,m,'','EMISSIVE_COLOR')
   else:connect(a,n,'RGB','NORMAL' if kind=='NormalDX' else 'BASE_COLOR')
 L.recompile_material(a);save(a)
if u.EditorAssetLibrary.does_asset_exist('/Game/Weapons/ASH12/Surface20260919/SK_ASH12_Surface'):
 factory=u.load_asset('/Game/Weapons/ASH12/Surface20260919/SK_ASH12_Surface')
 (run/'base_slots.json').write_text(json.dumps([dict(slot=str(m.material_slot_name),material=m.material_interface.get_path_name() if m.material_interface else '') for m in factory.materials],indent=2))
for p,k in [('A_Veil',1.25),('B_Shell',1.1),('C_Medallion',1.04),('D_Silk',1.),('Ink',0),('Letter',0),('TrimSide',0),('Resin',0)]:
 material(p,k)
(run/'materials.json').write_text(json.dumps(saved,indent=2))
u.log('ROSELINE_FINISHES_SAVED')
