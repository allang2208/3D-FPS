"""UE5.8 asset authoring. Add only the new AP725 packages and reuse existing donor materials."""
import sys,gc
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths725 import *
sys.path.insert(0,str(ROOT/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
import unreal as u
E=u.EditorAssetLibrary
def save(o):
    if not E.save_loaded_asset(o,False):raise RuntimeError('Save '+o.get_path_name())
    print('AP_REAR_SAVED',o.get_path_name(),flush=True)
def use(path):
    ob=u.load_asset(path)
    if not ob:raise RuntimeError('Missing '+path)
    return ob
def ingest(path,dest,mode='',skeleton=None):
    t=u.AssetImportTask();t.automated=True;t.replace_existing=False;t.save=False
    t.filename=str(path);t.destination_path=dest;t.destination_name=path.stem
    if mode:
        opt=u.FbxImportUI()
        opt.automated_import_should_detect_type=False
        opt.mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH if skeleton else u.FBXImportType.FBXIT_STATIC_MESH
        opt.import_as_skeletal=bool(skeleton)
        opt.import_mesh=True;opt.import_animations=False;opt.import_materials=False;opt.import_textures=False
        opt.create_physics_asset=False
        if skeleton:
            opt.skeleton=skeleton
            data=opt.skeletal_mesh_import_data
            data.set_editor_property('import_morph_targets',True)
            data.set_editor_property('update_skeleton_reference_pose',False)
            data.set_editor_property('normal_import_method',u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
        else:
            opt.override_full_name=True
            data=opt.static_mesh_import_data
            data.combine_meshes=True;data.auto_generate_collision=False;data.remove_degenerates=True
            data.generate_lightmap_u_vs=False;data.build_nanite=False
            data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        t.factory=u.FbxFactory();t.options=opt
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    return use(dest+'/'+path.stem)
def material():
    dest=FOLDER+'/Materials';name='M_725_Furniture';path=dest+'/'+name
    if E.does_asset_exist(path):return use(path)
    lib=u.MaterialEditingLibrary
    mat=u.AssetToolsHelpers.get_asset_tools().create_asset(name,dest,u.Material,u.MaterialFactoryNew())
    mat.set_editor_property('used_with_static_lighting',True)
    for i,(kind,sampler,compress,pins) in enumerate([('BaseColor','COLOR','BC7',[('RGB','BASE_COLOR')]),
            ('NormalDX','NORMAL','NORMALMAP',[('RGB','NORMAL')]),('ORM','MASKS','MASKS',[('R','AMBIENT_OCCLUSION'),('G','ROUGHNESS'),('B','METALLIC')])]):
        path=OUT/'Textures'/('T_725_Furniture_'+kind+'.png')
        pack=FOLDER+'/Textures/'+path.stem
        if E.does_asset_exist(pack):tex=use(pack)
        else:
            tex=ingest(path,FOLDER+'/Textures')
            tex.set_editor_property('srgb',kind=='BaseColor')
            tex.set_editor_property('compression_settings',getattr(u.TextureCompressionSettings,'TC_'+compress))
            tex.set_editor_property('max_texture_size',4096);tex.set_editor_property('never_stream',False)
            save(tex)
        node=lib.create_material_expression(mat,u.MaterialExpressionTextureSample,-510,i*312)
        node.set_editor_property('texture',tex)
        node.set_editor_property('sampler_type',getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+sampler))
        for socket,field in pins:
            if not lib.connect_material_property(node,socket,getattr(u.MaterialProperty,'MP_'+field)):raise RuntimeError(field)
    lib.recompile_material(mat);save(mat)
    return mat

def rear(sm,key,row):
    path=FOLDER+'/'+row['name']
    if E.does_asset_exist(path):return use(path)
    obj=ingest(OUT/'Meshes'/(row['name']+'.fbx'),FOLDER,'static')
    for i,slot in enumerate(obj.static_materials):
        name=str(slot.material_slot_name)
        if name not in row['slots']:name=str(slot.imported_material_slot_name)
        obj.set_material(i,use(row['slots'][name]))
    red=u.StaticMeshReductionOptions()
    red.auto_compute_lod_screen_size=False
    # Keep the highest authored resolution in the source file. Downsample the
    # exceptional dense QR donor for the game, and make three distance levels.
    top=min(1.,240000/row['triangles'])
    red.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=p*top,screen_size=q)
        for p,q in ((1.,1.),(.49,.18),(.195,.065),(.065,.023))]
    sm.set_lods(obj,red);sm.remove_collisions(obj)
    for i in range(sm.get_lod_count(obj)):
        bs=sm.get_lod_build_settings(obj,i)
        bs.set_editor_property('use_full_precision_u_vs',True)
        if not i:bs.set_editor_property('recompute_tangents',False)
        sm.set_lod_build_settings(obj,i,bs)
    obj.modify();save(obj)
    return obj
def host(sub,name,sk,fit):
    pack=FOLDER+'/'+name
    if E.does_asset_exist(pack):return use(pack)
    obj=ingest(OUT/'Meshes'/(name+'.fbx'),FOLDER,'host',sk.get_editor_property('skeleton'))
    obj.set_editor_property('materials',sk.get_editor_property('materials'))
    sub.set_lod_build_settings(obj,0,sub.get_lod_build_settings(sk,0))
    obj.set_editor_property('nanite_settings',sk.get_editor_property('nanite_settings'))
    obj.set_editor_property('lod_settings',sk.get_editor_property('lod_settings'))
    if not sub.regenerate_lod(obj,4,True,False):raise RuntimeError(name+' LODs')
    if name==HOSTS[1] and not fit(obj,read(ART/'Short_R1/Source/variant.json')['shift_ue_cm']):
        raise RuntimeError('Short carrier socket fitting unavailable')
    save(obj)
    return obj
def run():
    u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
    sub=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
    sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    sk=use(PKG+'/SK_725_Manny')
    batch={'bodies':{},'rears':{},'icons':[]}
    for k in HOSTS:
        obj=host(sub,k,sk,u.OverUnderBarrelAuthoring.fit_short_barrel)
        batch['bodies'][k]=obj.get_path_name()
    batch['finish']=material().get_path_name()
    for k,r in read(OUT/'stocks.json').items():
        part=rear(sm,k,r)
        batch['rears'][k]=dict(name=part.get_path_name(),lods=sm.get_lod_count(part))
    icons='/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms'
    for file in sorted((OUT/'FramedFirearms').glob('ue_725_stock_*.png')):
        path=icons+'/'+file.stem
        if E.does_asset_exist(path):texture=use(path)
        else:
            texture=ingest(file,icons)
            texture.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_EDITOR_ICON)
            texture.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_UI)
            texture.set_editor_property('srgb',True);save(texture)
        batch['icons'].append(texture.get_path_name())
    write(OUT/'published_ue.json',batch)
    print('AP_REAR_DONE',len(batch['rears']),flush=True)
run()
gc.collect()
