"""Production material pass. Only the approved EX R3 packages are saved."""
from pathlib import Path
import unreal as u,json,os,hashlib
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
run=root/'Work/ASH12EclipseX_Solar_20261215'
source=Path(json.loads((run/'source.json').read_text())['solar'])
src=source/'Textures'
dest='/Game/Weapons/ASH12/EclipseX_R3'
E=u.EditorAssetLibrary
A=u.AssetToolsHelpers.get_asset_tools()
L=u.MaterialEditingLibrary
saved=[]
def save(a):
 a.modify()
 if not E.save_loaded_asset(a,False):raise RuntimeError('Save failed: '+a.get_path_name())
 saved.append(a.get_path_name())
level=None if os.environ.get('EX_SOLAR_HEADLESS')=='1' else u.get_editor_subsystem(u.LevelEditorSubsystem)
if level and level.is_in_play_in_editor():
 raise RuntimeError('PIE_ACTIVE_NO_ASSETS_CHANGED')
dirty=[p.get_path_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()
       if p.get_path_name().startswith((dest+'/Solar',dest+'/Materials/M_EX_A_Armor',dest+'/Materials/M_EX_B_Corona')) or '/ue_ash12_magazine_ash12_eclipse_' in p.get_path_name()]
if dirty:raise RuntimeError('Unsaved work '+str(dirty))
def texture(pack,kind):
 if pack in ('A_Armor','B_Corona'):
  path=dest+'/Textures/T_EX_'+pack+'_'+kind
  tx=u.load_asset(path)
  if not tx:raise RuntimeError(path)
  return tx
 p=src/'T_EX_SolarPhase.png' if kind=='Phase' else src/'C_Trim'/('T_EX_C_Trim_'+kind+'.png')
 name=p.stem if kind=='Phase' else 'T_EX_Long_'+kind
 directory=dest+'/Solar';path=directory+'/'+name
 stamp=hashlib.sha256(p.read_bytes()).hexdigest()
 if E.does_asset_exist(path):
  old=u.load_asset(path)
  if E.get_metadata_tag(old,'EclipseSource')==stamp:
   saved.append(old.get_path_name())
   return old
 t=u.AssetImportTask()
 t.automated=True;t.filename=str(p);t.destination_path=directory;t.destination_name=name
 t.replace_existing=True;t.save=False;A.import_asset_tasks([t])
 a=u.load_asset(path)
 if not a:raise RuntimeError('No texture '+path)
 n=kind=='NormalDX';mask=kind in ('ORM','Phase')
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
 name='M_EX_'+pack;directory=dest+('/Solar' if pack=='Long' else '/Materials')
 a=u.load_asset(directory+'/'+name) if E.does_asset_exist(directory+'/'+name) else A.create_asset(name,directory,u.Material,u.MaterialFactoryNew())
 a.modify()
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
    if pack=='Long':connect(a,m,'','EMISSIVE_COLOR')
    else:solar(a,m,pack=='B_Corona')
   else:connect(a,n,'RGB','NORMAL' if kind=='NormalDX' else 'BASE_COLOR')
 L.recompile_material(a);save(a);return a

def solar(a,base,ring):
 charge=node(a,u.MaterialExpressionScalarParameter,-244,1022)
 charge.set_editor_property('parameter_name','SolarCharge')
 charge.set_editor_property('default_value',0.)
 charge.set_editor_property('use_custom_primitive_data',True)
 charge.set_editor_property('primitive_data_index',24)
 args=[('LightRGB',base,''),('Power01',charge,'')]
 code="""float power = saturate(Power01);
 float3 lit = LightRGB * lerp(0.52, 2.02, power);
 """
 if ring:
  tex=node(a,u.MaterialExpressionTextureSample,-466,1300)
  tex.set_editor_property('texture',texture('Long','Phase'))
  tex.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_MASKS)
  time=node(a,u.MaterialExpressionTime,-310,1190)
  args.extend([('PolarRGB',tex,'RGB'),('Seconds',time,'')])
  code+="""
    float s, c;
    sincos(Seconds * 2.45, s, c);
    float2 arc = PolarRGB.rg * 2.0 - 1.0;
    float head = pow(saturate(dot(arc,float2(c,s))), 28.0);
    float wake = pow(saturate(dot(arc,float2(.90*c+.435*s,.90*s-.435*c))), 6.0);
    float spark = (head + wake * .32) * saturate(PolarRGB.b);
    lit += LightRGB * float3(1.,1.58,1.23) * spark * lerp(.85,3.1,power);
  """
 custom=node(a,u.MaterialExpressionCustom,52,817)
 custom.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
 custom.set_editor_property('description','Eclipse X - Corona' if ring else 'Eclipse X - Strip')
 custom.set_editor_property('code',code+'return lit;')
 pins=[]
 for name,n,pin in args:
  p=u.CustomInput();p.set_editor_property('input_name',name);pins.append(p)
 custom.set_editor_property('inputs',pins)
 for name,n,pin in args:
  if not L.connect_material_expressions(n,pin,custom,name):raise RuntimeError('Solar pin '+name)
 connect(a,custom,'','EMISSIVE_COLOR')

def magazine(mat):
 folder=dest+'/Solar';name='SM_ASH12_EclipseX_Long'
 task=u.AssetImportTask()
 task.filename=str(source/(name+'.fbx'));task.destination_path=folder;task.destination_name=name
 task.automated=True;task.replace_existing=True;task.save=False
 opts=u.FbxImportUI();opts.automated_import_should_detect_type=False
 opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
 opts.import_materials=False;opts.import_textures=False;opts.import_animations=False
 imp=opts.static_mesh_import_data
 imp.combine_meshes=True;imp.convert_scene_unit=False
 imp.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
 imp.generate_lightmap_u_vs=False;imp.auto_generate_collision=False
 task.options=opts;task.factory=u.FbxFactory()
 A.import_asset_tasks([task])
 mesh=u.load_asset(folder+'/'+name)
 if not mesh:raise RuntimeError('Long import failed')
 mesh.modify()
 slots=mesh.static_materials
 for i,slot in enumerate(slots):
  slot.material_interface=mat;slots[i]=slot
 mesh.set_editor_property('static_materials',slots)
 ns=mesh.get_editor_property('nanite_settings')
 ns.set_editor_property('enabled',False);mesh.set_editor_property('nanite_settings',ns)
 st=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
 red=u.StaticMeshReductionOptions()
 red.auto_compute_lod_screen_size=False
 red.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=f,screen_size=s) for f,s in [(1.,1.),(.45,.08),(.2,.03)]]
 st.set_lods(mesh,red)
 for ix in range(st.get_lod_count(mesh)):
  build=st.get_lod_build_settings(mesh,ix)
  build.set_editor_property('use_full_precision_u_vs',True)
  st.set_lod_build_settings(mesh,ix,build)
 save(mesh)
import runpy
stage=root/'SourceAssets/ASH12RedEclipse_20261215/EclipseX_Solar'
if not (run/'icons.json').is_file():runpy.run_path(str(stage/'import_icons.py'),run_name='__main__')
magazine(material('Long',2.3))
material('A_Armor',4.25)
material('B_Corona',4.75)
(run/'materials.json').write_text(json.dumps(saved,indent=2))
u.log('ECLIPSE_X_SOLAR_SAVED')
