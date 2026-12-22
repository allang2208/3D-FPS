"""Legacy FBX importer for UE 5.8. Only writes the dedicated DrownedNun packages."""
from pathlib import Path
import os,json
import unreal as u
# The IDE can open the game between an external build ending and this job starting.
if os.environ['DN_STAGE'] in ('Surface','Optics','Cloth'):
    import subprocess
    check=subprocess.run(['tasklist.exe','/FI','IMAGENAME eq UnrealEditor.exe','/NH'],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
    if b'unrealeditor.exe' in check.stdout.lower():raise RuntimeError('Interactive UE running. Defer writes to the live packages.')
src=Path(os.environ['DN_SRC'])
prod=Path(os.environ['DN_BATCH'])
path='/Game/Monsters/DrownedNun'
lib=u.EditorAssetLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
mel=u.MaterialEditingLibrary
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
report={'root':path,'saved':[],'clips':{},'slots':[],'runtime_tested':False}
def save(a):
    if not a or not a.get_path_name().startswith(path+'/') or not lib.save_loaded_asset(a,False):
        raise RuntimeError('Save failed: '+str(a))
    report['saved'].append(a.get_path_name())
    print('DN SAVED',a.get_path_name(),flush=True)
def asset(file,folder,options=None):
    if not file.exists():raise FileNotFoundError(file)
    dest=path+('/'+folder if folder else '')
    name=file.stem
    task=u.AssetImportTask()
    task.filename=str(file);task.destination_path=dest;task.destination_name=name
    task.automated=True;task.save=False;task.replace_existing=True;task.replace_existing_settings=True
    if options:task.options=options
    tools.import_asset_tasks([task])
    print('DN imported',name,list(task.imported_object_paths),flush=True)
    if not task.imported_object_paths:raise RuntimeError('Empty import '+name)
    obj=u.load_asset(dest+'/'+name)
    if not obj:raise RuntimeError('Missing asset '+name)
    return obj
def options(mesh):
    o=u.FbxImportUI();o.automated_import_should_detect_type=False
    o.mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH if mesh else u.FBXImportType.FBXIT_ANIMATION
    o.import_mesh=mesh;o.import_as_skeletal=mesh;o.import_animations=not mesh
    o.import_textures=False;o.import_materials=False
    o.create_physics_asset=mesh
    cfg=o.skeletal_mesh_import_data if mesh else o.anim_sequence_import_data
    for k,v in dict(convert_scene=True,convert_scene_unit=True,import_uniform_scale=1.).items():cfg.set_editor_property(k,v)
    if mesh:
        cfg.set_editor_property('normal_import_method',u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
        cfg.set_editor_property('use_t0_as_ref_pose',False)
    else:
        cfg.set_editor_property('animation_length',u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        cfg.set_editor_property('use_default_sample_rate',False)
        cfg.set_editor_property('custom_sample_rate',60)
        cfg.set_editor_property('remove_redundant_keys',False)
        cfg.set_editor_property('import_bone_tracks',True)
    return o


art=Path(os.environ['DN_ART'])
stage=os.environ['DN_STAGE']
base=Path(os.environ['DN_BASE'])
mp=u.MaterialProperty
def load(pkg):
    a=u.load_asset(pkg)
    if not a:raise RuntimeError('Missing '+pkg)
    return a
def node(mat,typ,x,y,**props):
    n=mel.create_material_expression(mat,getattr(u,'MaterialExpression'+typ),x,y)
    for k,v in props.items():n.set_editor_property(k,v)
    return n
def link(n,socket,dest,output=''):
    if not mel.connect_material_expressions(n,output,dest,socket):raise RuntimeError(str((n,output,socket,dest)))
def prop(n,name,pin=''):
    if not mel.connect_material_property(n,pin,getattr(mp,'MP_'+name)):raise RuntimeError(str((n,name,pin)))
def commit(mat):
    err=mel.recompile_material(mat)
    if err:raise RuntimeError(str(err))
    save(mat)
def tex(mat,tex,kind,x,y):
    return node(mat,'TextureSample',x,y,texture=tex,sampler_type=getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+kind))
def fn(mat,typ,left,right,x,y):
    n=node(mat,typ,x,y)
    for socket,val in (('A',left),('B',right)):
        if isinstance(val,float):n.set_editor_property('const_'+socket.lower(),val)
        elif isinstance(val,tuple):link(val[0],socket,n,val[1])
        else:link(val,socket,n)
    return n
def cloth(part,atlas):
    mat=load(path+'/Materials/M_DN_'+part);mat.modify()
    mat.set_editor_property('used_with_clothing',True)
    mat.set_editor_property('used_with_skeletal_mesh',True)
    mat.set_editor_property('two_sided',True)
    mat.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_CLOTH)
    mat.set_editor_property('use_material_attributes',True)
    mel.delete_all_material_expressions(mat)
    # Keep the R5 authored wet/dry distribution. No new UV placement and no global tint.
    for mask in ['Fabric','WaterFilm']:
        import shutil
        folder=art/'Fabric';folder.mkdir(exist_ok=True)
        source=folder/('T_DN_'+part+'_'+mask+'.png')
        if not source.exists():shutil.copyfile(base/'Garment_R5/Maps'/atlas/(mask+'.png'),source)
        dest=path+'/Textures/'+source.stem
        if not lib.does_asset_exist(dest):
            im=asset(source,'Textures')
            im.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_MASKS)
            im.set_editor_property('srgb',False);im.set_editor_property('never_stream',False)
            im.set_editor_property('virtual_texture_streaming',False);save(im)
    def read(tag,y,sample='MASKS'):
        im=load(path+'/Textures/T_DN_'+part+'_'+tag)
        return tex(mat,im,sample,-1230,y)
    bc=read('BC',-590,'COLOR');normal=read('N',-260,'NORMAL');orm=read('ORM',80)
    fabric=read('Fabric',425);film=read('WaterFilm',774)
    attrs=node(mat,'MakeMaterialAttributes',-275,-270)
    link(bc,'BaseColor',attrs,'RGB')
    link(normal,'Normal',attrs,'RGB')
    link(orm,'AmbientOcclusion',attrs,'R');link(orm,'Roughness',attrs,'G');link(orm,'Metallic',attrs,'B')
    # In the Cloth model CustomData0 ("ClearCoat") is fibre weight and SubsurfaceColor is fibre tint.
    fuzz=fn(mat,'Multiply',(fabric,'B'),.44,-840,376)
    weave=fn(mat,'Multiply',fuzz,fn(mat,'Subtract',1.,(orm,'B'),-971,264),-586,290)
    link(weave,'ClearCoat',attrs)
    link(fn(mat,'Multiply',(bc,'RGB'),.52,-831,-511),'SubsurfaceColor',attrs)
    spec=fn(mat,'Subtract',.5125,fn(mat,'Multiply',(film,'R'),.2375,-881,712),-632,662)
    link(spec,'Specular',attrs)
    prop(attrs,'MATERIAL_ATTRIBUTES');commit(mat)
def bind():
    for part,atlas in [('Habit','02_Habit'),('Fall','01_Fall'),('Mantle','03_Mantle')]:cloth(part,atlas)
    body=load(path+'/SK_DrownedNun')
    o=options(True);o.skeleton=body.get_editor_property('skeleton');o.create_physics_asset=False
    cage=load(path+'/SK_DN_FittedCages') if lib.does_asset_exist(path+'/SK_DN_FittedCages') else asset(art/'Meshes/SK_DN_FittedCages.fbx','',o)
    save(cage)
    if not u.DrownedNunLord.prepare_nun_physics(body,cage):raise RuntimeError('Cage binding failed')
    save(body)
if stage=='Cloth':bind()
else:
    file=Path(os.environ['DN_SCRIPT'])/'optics.py'
    exec(compile(file.read_text(encoding='utf-8'),str(file),'exec'))
(prod/(stage+'.json')).write_text(json.dumps(report,indent=2))
print('DNR12_COMPLETE',stage,flush=True)
