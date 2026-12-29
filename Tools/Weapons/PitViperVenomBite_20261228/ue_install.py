"""Publish only Venom Bite packages. Reuse production skeletons and the neutral wet steel parent."""
import json,os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__)
import unreal as u
base=Path(os.environ['VENOM_PROD'])
root='/Game/Weapons/PitViper2011/VenomBite_R5'
icons='/Game/ColdSteelData/AttachmentIcons20260913'
E=u.EditorAssetLibrary
AT=u.AssetToolsHelpers.get_asset_tools()
L=u.MaterialEditingLibrary
SM=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
rear=os.getenv('VENOM_SLIDE_REPAIR')=='visibility'
finish=os.getenv('VENOM_SLIDE_REPAIR')=='final'
repair=rear or finish or os.getenv('VENOM_SLIDE_REPAIR')=='1'
retopo=repair or os.getenv('VENOM_RETOPO')=='1'
if repair:
    baseline=json.loads((base/'Retopo_R1/after.json').read_text())
    base=base/'SlideRepair_R1'
    if rear:
        current=json.loads((base/'Finish/published.json').read_text())
        base=base.parent/'SlideRepair_R2'
        for pose in baseline:
            stem='SK_VB05_'+pose
            baseline[pose]['sha256']=current[root+'/'+stem+'.'+stem]['sha256']
    if finish:
        # Allow only the same pose from the preceding plate pass or the recorded pre-repair package.
        previous=json.loads((base/'published.json').read_text()) if (base/'published.json').exists() else {}
        base=base/'Finish'
    checked=json.loads((base/'exports.json').read_text())
elif retopo:
    base=base/'Retopo_R1'
    baseline=json.loads((base/'before.json').read_text())
manifest=json.loads((base/'Rigs/hosts.json').read_text())
selection=set(filter(None,os.environ.get('VENOM_ONLY','').split(',')))
if retopo and not selection:selection=set(manifest)
receipt=json.loads((base/'published.json').read_text()) if selection and (base/'published.json').exists() else {}
def save(obj,**properties):
    url=obj.get_path_name()
    if not (url.startswith(root+'/') or url.startswith(icons+'/') and 'pit_viper_venom_bite' in url):
        raise ValueError(url)
    if not E.save_loaded_asset(obj,False):raise RuntimeError('Save failed '+url)
    if retopo:properties['sha256']=hashlib.sha256(package.read_bytes()).hexdigest()
    receipt[url]=properties
    (base/'published.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
    u.log('VB05 SAVED '+url+' '+str(properties))
def load(path):
    obj=u.load_asset(path)
    if not obj:raise RuntimeError('Unresolved '+path)
    return obj
def publish(src,dest,options=None):
    t=u.AssetImportTask()
    t.filename=str(src)
    t.destination_path=dest
    t.destination_name=src.stem
    t.automated=True;t.replace_existing=True;t.replace_existing_settings=True;t.save=False
    if options:t.options=options
    AT.import_asset_tasks([t])
    return load(dest+'/'+src.stem)
def texture(src,dest,kind):
    tx=publish(src,dest)
    comp=u.TextureCompressionSettings
    group=u.TextureGroup
    tx.set_editor_property('srgb',kind in ('BC','Icon'))
    tx.set_editor_property('compression_settings',comp.TC_NORMALMAP if kind=='N' else comp.TC_EDITOR_ICON if kind=='Icon' else comp.TC_BC7)
    tx.set_editor_property('lod_group',group.TEXTUREGROUP_UI if kind=='Icon' else group.TEXTUREGROUP_WEAPON_NORMAL_MAP if kind=='N' else group.TEXTUREGROUP_WEAPON)
    if kind=='Icon':
        tx.set_editor_property('mip_gen_settings',u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    else:tx.set_editor_property('never_stream',False)
    save(tx,kind=kind)
    return tx
if selection:
    mi=load(root+'/Materials/MI_VB05')
else:
    for variant in ('','FramedFirearms'):
        texture(base/'Icons'/variant/'ue_pit_viper2011_receiver_pit_viper_venom_bite.png',icons+('/'+variant if variant else ''),'Icon')
    tex={k:texture(base/'Textures'/('T_VB05_'+k+'.tga'),root+'/Textures',k) for k in ('BC','ORM','N')}
    matpath=root+'/Materials/MI_VB05'
    mi=load(matpath) if E.does_asset_exist(matpath) else AT.create_asset('MI_VB05',root+'/Materials',u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
    L.set_material_instance_parent(mi,load('/Game/Weapons/M1911/DeadeyeBounty_20261227/Materials/M_N9DE_Master'))
    for kind,param in [('BC','BaseColorTex'),('ORM','ORMTex'),('N','NormalTex')]:
        L.set_material_instance_texture_parameter_value(mi,param,tex[kind])
        bound=L.get_material_instance_texture_parameter_value(mi,param)
        if bound!=tex[kind]:raise RuntimeError('Unbound '+param+' '+str(bound))
    L.update_material_instance(mi)
    save(mi,surface='VB05')
lod=load('/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD')
for key,row in manifest.items():
    if selection and key not in selection:continue
    if retopo:
        import hashlib
        package=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))/(row['target'][6:]+'.uasset')
        sha=hashlib.sha256(package.read_bytes()).hexdigest()
        current_done=finish and previous.get(row['target']+'.'+package.stem,{}).get('sha256')==sha
        if sha!=baseline[key]['sha256'] and not current_done:
            if receipt.get(row['target']+'.'+package.stem,{}).get('sha256')==sha:continue
            raise RuntimeError('Production asset changed during authoring: '+key)
    if repair and hashlib.sha256((base/'Rigs'/('SK_VB05_'+key+'.fbx')).read_bytes()).hexdigest()!=checked[key]['sha256']:
        raise RuntimeError('Export changed after slide repair '+key)
    ref=load(row['source'])
    opts=u.FbxImportUI()
    for k,v in dict(import_mesh=True,import_as_skeletal=True,import_animations=False,import_textures=False,import_materials=False,create_physics_asset=False,skeleton=ref.skeleton).items():
        opts.set_editor_property(k,v)
    so=opts.skeletal_mesh_import_data
    so.set_editor_property('import_morph_targets',True)
    so.set_editor_property('update_skeleton_reference_pose',False)
    so.set_editor_property('preserve_smoothing_groups',True)
    so.set_editor_property('normal_import_method',u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
    sk=publish(base/'Rigs'/('SK_VB05_'+key+'.fbx'),root,opts)
    if sk.skeleton!=ref.skeleton:raise ValueError('Not bound to '+row['skeleton'])
    for prop in ('physics_asset','post_process_anim_blueprint','positive_bounds_extension','negative_bounds_extension'):
        value=ref.get_editor_property(prop)
        if value is not None:sk.set_editor_property(prop,value)
    skin={str(m.material_slot_name):m.material_interface for m in ref.materials[:3]}
    materials=list(sk.materials)
    for m in materials:
        name=str(m.material_slot_name)
        if name not in row['slots']:raise ValueError('Slot '+name+' on '+key)
        m.material_interface=skin.get(name,mi)
    sk.materials=materials
    desired=ref.get_editor_property('lod_settings') or lod
    if sk.get_editor_property('lod_settings')!=desired:sk.set_editor_property('lod_settings',desired)
    if SM.get_lod_count(sk)<4:SM.regenerate_lod(sk,4,True)
    E.set_metadata_tag(sk,'VenomBiteSource','R5 / '+key)
    E.set_metadata_tag(sk,'VenomBiteFrame','Shared backstrap')
    if retopo:
        original=baseline[key]
        if (sk.skeleton.get_path_name()!=original['skeleton'] or SM.get_lod_count(sk)!=len(original['lods'])
            or [str(m.material_slot_name) for m in sk.materials]!=original['slots']
            or [m.material_interface.get_path_name() for m in sk.materials]!=original['materials']
            or sorted(str(m) for m in sk.get_all_morph_target_names())!=original['morphs']):
            raise RuntimeError('Incompatible host, do not save: '+key)
        E.set_metadata_tag(sk,'VenomBiteTopology','R5 / SlideRepair_R2' if rear else 'R5 Retopo_R1 / SlideRepair_R1 / Finish' if finish else 'R5 Retopo_R1 / SlideRepair_R1' if repair else 'R5 Retopo_R1')
    if rear:
        # Collect only the opaque body section to localize backface culling in actual UE LODs.
        import array
        dest=base/'RenderData'
        dest.mkdir(exist_ok=True)
        Q=u.GeometryScript_MeshQueries
        Lists=u.GeometryScript_List
        for level in (range(4) if key=='single' else [0]):
            dm,status=u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(sk,u.DynamicMesh(),
                u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False,request_tangents=False),
                u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=level))
            xyz=Lists.convert_vector_list_to_array(Q.get_all_vertex_positions(dm,False)[1])
            triangles=Lists.convert_triangle_list_to_array(Q.get_all_triangle_indices(dm,False)[1])
            ids=Lists.convert_index_list_to_array(u.GeometryScript_Materials.get_all_triangle_material_i_ds(dm)[1])
            body_id=original['slots'].index('M_VB05_Body')
            ids_index=[i for i,slot in enumerate(ids) if slot==body_id]
            if not ids_index:raise ValueError('Missing body section '+key)
            with (dest/(key+'_'+str(level)+'.bin')).open('wb') as fh:
                array.array('i',[len(xyz),len(ids_index)]).tofile(fh)
                array.array('f',(v for p in xyz for v in (p.x,p.y,p.z))).tofile(fh)
                array.array('i',(v for i in ids_index for v in (triangles[i].x,triangles[i].y,triangles[i].z))).tofile(fh)
            u.log('VB05 RENDER '+key+' LOD'+str(level)+' '+str(dm.get_triangle_count())+' body '+str(len(ids_index)))
    save(sk,source=row['source'],skeleton=sk.skeleton.get_path_name(),lods=int(SM.get_lod_count(sk)),morphs=len(sk.get_all_morph_target_names()),slots=[str(m.material_slot_name) for m in sk.materials])
