"""Production material pass. Only the approved EX R3 packages are saved."""
from pathlib import Path
import unreal as u,json,os,hashlib
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
run=root/'Work/ASH12EclipseX_UE_20261215'
src=Path(os.environ['EX_R3_SOURCE'])/'Textures'
dest='/Game/Weapons/ASH12/EclipseX_R3'
E=u.EditorAssetLibrary
A=u.AssetToolsHelpers.get_asset_tools()
L=u.MaterialEditingLibrary
saved=[]
def save(a):
 a.modify()
 if not E.save_loaded_asset(a,False):raise RuntimeError('Save failed: '+a.get_path_name())
 saved.append(a.get_path_name())
def texture(pack,kind):
 p=src/pack/('T_EX_'+pack+'_'+kind+'.png')
 name=p.stem;directory=dest+'/Textures';path=directory+'/'+name
 stamp=hashlib.sha256(p.read_bytes()).hexdigest()
 if E.does_asset_exist(path):
  old=u.load_asset(path)
  if E.get_metadata_tag(old,'EclipseSource')==stamp:return old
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
 E.set_metadata_tag(a,'EclipseSource',stamp);save(a)
 return a
def connect(mat,n,pin,prop):
 if not L.connect_material_property(n,pin,getattr(u.MaterialProperty,'MP_'+prop)):raise RuntimeError(prop)
def node(mat,klass,x,y):return L.create_material_expression(mat,klass,x,y)
def material(pack,strength=0):
 name='M_EX_'+pack;directory=dest+'/Materials'
 a=u.load_asset(directory+'/'+name) if E.does_asset_exist(directory+'/'+name) else A.create_asset(name,directory,u.Material,u.MaterialFactoryNew())
 L.delete_all_material_expressions(a)
 a.set_editor_property('used_with_skeletal_mesh',True)
 a.set_editor_property('used_with_morph_targets',True)
 if pack in ('Letter','TrimSide'):
  c=node(a,u.MaterialExpressionConstant3Vector,-440,0)
  c.set_editor_property('constant',u.LinearColor(.68,.66,.59,1) if pack=='Letter' else u.LinearColor(.046,.05,.06,1))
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
    g=node(a,u.MaterialExpressionScalarParameter,-471,866);g.set_editor_property('parameter_name','EclipseGlow');g.set_editor_property('default_value',strength)
    m=node(a,u.MaterialExpressionMultiply,-178,704)
    L.connect_material_expressions(n,'RGB',m,'A');L.connect_material_expressions(g,'',m,'B')
    connect(a,m,'','EMISSIVE_COLOR')
   else:connect(a,n,'RGB','NORMAL' if kind=='NormalDX' else 'BASE_COLOR')
 L.recompile_material(a);save(a)
factory=u.load_asset('/Game/Weapons/ASH12/Surface20260919/SK_ASH12_Surface')
(run/'base_slots.json').write_text(json.dumps([dict(slot=str(m.material_slot_name),material=m.material_interface.get_path_name() if m.material_interface else '') for m in factory.materials],indent=2))
for p,k in [('A_Armor',4.25),('B_Corona',4.75),('C_Trim',2.3),('D_Frame',3.3),('Letter',0),('TrimSide',0)]:
 material(p,k)
(run/'materials.json').write_text(json.dumps(saved,indent=2))
u.log('ECLIPSE_X_FINISHES_SAVED')
