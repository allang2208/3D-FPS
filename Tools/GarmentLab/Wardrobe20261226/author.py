"""Stage isolated packages. No game config writes here. Transactions use explicit key lists after readback."""
from pathlib import Path
import sys,os,gc,json,gzip,traceback,copy
import unreal as u
sys.path.insert(0,str(Path(__file__).resolve().parent))
from inventory import *
version=os.environ['PG_REVIEW_PASS']
dest='/Game/Characters/ModularOutfit20260924/Wardrobe20261226/'+version
if version in ('Before','Draft'):raise ValueError(version)
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(batch/'NativeHost').resolve():raise RuntimeError('Expected private host')
root=batch/version
root.mkdir(exist_ok=True,parents=True)
E=u.EditorAssetLibrary;A=u.AssetToolsHelpers.get_asset_tools()
L=u.MaterialEditingLibrary
G=u.GeometryScript_AssetUtils
B=u.GeometryScript_BoneWeights
S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
before=read(batch/'Before/inventory.json')
manifest=root/'saved.json'
saved=read(manifest) if manifest.exists() else {}
def load(ref):
    a=u.load_asset(ref)
    if not a:raise RuntimeError(ref)
    return a
def completed(path,stamp):
    if not E.does_asset_exist(path):return None
    obj=load(path)
    if path not in saved or E.get_metadata_tag(obj,'WardrobeBatch')!=version or saved[path]['stamp']!=stamp:
        raise RuntimeError('Conflicting package '+path)
    return obj
def persist(a,stamp,**kw):
    ref=a.get_path_name()
    if not ref.startswith(dest+'/'):raise RuntimeError(ref)
    E.set_metadata_tag(a,'WardrobeBatch',version)
    if not E.save_loaded_asset(a,False):raise RuntimeError('Package '+ref)
    saved[ref.split('.')[0]]=dict(path=ref,stamp=stamp,sha256=sha(disk(ref)),**kw)
    save(manifest,saved)
    u.log('WARD_SAVE '+ref)
def policy(kind,ratios,screens=(1.,.31,.115)):
    folder=dest+'/Policies';name='DA_Wear_'+kind
    tag=str((ratios,screens))
    old=completed(folder+'/'+name,tag)
    if old:return old
    factory=u.DataAssetFactory();factory.set_editor_property('data_asset_class',u.SkeletalMeshLODSettings)
    pol=A.create_asset(name,folder,u.SkeletalMeshLODSettings,factory)
    groups=[]
    for j,(ratio,screen) in enumerate(zip(ratios,screens)):
        g=u.SkeletalMeshLODGroupSettings()
        red=g.get_editor_property('reduction_settings')
        for k,v in dict(base_lod=0,num_of_triangles_percentage=ratio,num_of_vert_percentage=ratio,max_bones_per_vertex=8,
            enforce_bone_boundaries=True,merge_coincident_vert_bones=False,welding_threshold=0.,recalc_normals=False,lock_edges=True).items():
            red.set_editor_property(k,v)
        g.set_editor_property('screen_size',u.PerPlatformFloat(default=screen))
        g.set_editor_property('reduction_settings',red);groups.append(g)
    pol.set_editor_property('lod_groups',groups)
    persist(pol,tag,levels=ratios)
    return pol
def textile(label):
    folder=dest+'/Surface'
    name='M_Wear_'+label
    tex={}
    maps=source/'SleeveR1/Maps'
    tag=sha(maps/'fabric.json')
    old=completed(folder+'/'+name,tag)
    if old:return old
    for role in ['BaseColor','NormalDX','ORM']:
        f=maps/(label+'_'+role+'.png')
        n='T_Wear_'+label+'_'+role
        stamp=sha(f);ref=folder+'/'+n
        t=completed(ref,stamp)
        if not t:
            task=u.AssetImportTask()
            task.filename=str(f);task.destination_path=folder;task.destination_name=n
            task.automated=True;task.replace_existing=False;task.save=False
            A.import_asset_tasks([task])
            t=load(ref)
            bucket=dict(BaseColor=u.TextureCompressionSettings.TC_DEFAULT,NormalDX=u.TextureCompressionSettings.TC_NORMALMAP,ORM=u.TextureCompressionSettings.TC_MASKS)
            for k,v in dict(srgb=role=='BaseColor',flip_green_channel=False,compression_no_alpha=True,never_stream=False,
                address_x=u.TextureAddress.TA_WRAP,address_y=u.TextureAddress.TA_WRAP,compression_settings=bucket[role]).items():
                t.set_editor_property(k,v)
            persist(t,stamp,source=str(f))
        tex[role]=t
    obj=A.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
    obj.set_editor_property('used_with_skeletal_mesh',True)
    obj.set_editor_property('two_sided',True)
    obj.set_editor_property('use_material_attributes',True)
    attr=L.create_material_expression(obj,u.MaterialExpressionMakeMaterialAttributes,0,0)
    L.connect_material_property(attr,'',u.MaterialProperty.MP_MATERIAL_ATTRIBUTES)
    for j,(key,sampler) in enumerate([('BaseColor','COLOR'),('NormalDX','NORMAL'),('ORM','MASKS')]):
        part=L.create_material_expression(obj,u.MaterialExpressionTextureSampleParameter2D,-560,340*j)
        part.set_editor_property('texture',tex[key])
        part.set_editor_property('sampler_type',getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+sampler))
        part.set_editor_property('sampler_source',u.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
        part.set_editor_property('parameter_name',key)
        pins=[[('RGB','BaseColor')],[('RGB','Normal')],[('R','AmbientOcclusion'),('G','Roughness'),('B','Metallic')]][j]
        for slot,pin in pins:
            if not L.connect_material_expressions(part,slot,attr,pin):raise RuntimeError(pin)
    if L.recompile_material(obj):raise RuntimeError(name)
    persist(obj,tag,textures={k:v.get_path_name()for k,v in tex.items()})
    return obj
def add_shell(mesh,d,material):
    _,bones=B.get_all_bones_info(mesh)
    indices={str(q.name):q.index for q in bones}
    start=mesh.get_vertex_count();first=mesh.get_triangle_count()
    buf=u.GeometryScriptSimpleMeshBuffers(vertices=[u.Vector(*v)for v in d['positions']],normals=[u.Vector(*v)for v in d['normals']],
        uv0=[u.Vector2D(*v)for v in d['uv']],triangles=[u.IntVector(*f)for f in d['triangles']])
    u.GeometryScript_MeshEdits.append_buffers_to_mesh(mesh,buf,0,True)
    if mesh.get_vertex_count()!=start+len(d['positions']) or mesh.get_triangle_count()!=first+len(d['triangles']):raise ValueError('Topological loss')
    for vi,w in enumerate(d['weights']):
        weights=[u.GeometryScriptBoneWeight(bone_index=indices[k],weight=q)for k,q in w]
        _,ok=B.set_vertex_bone_weights(mesh,start+vi,weights)
        if not ok:raise RuntimeError('Weight transfer')
    for i in range(len(d['triangles'])):u.GeometryScript_Materials.set_triangle_material_id(mesh,first+i,material,True)
def arm(info,geo,stamp,materials,levels):
    g,filename=geo.split('/')
    rig=filename.split('.')[0]
    name='SK_WL_'+g+'_'+rig
    folder=dest+'/Sleeves/'+g
    prior=completed(folder+'/'+name,stamp)
    if prior:return prior.get_path_name()
    f=source/'SleeveR1/Retopo'/geo
    d=json.loads(gzip.decompress(f.read_bytes()))
    ref=d['source']
    if sha(f)!=stamp or sha(disk(ref))!=d['digest']:raise RuntimeError('Changed '+ref)
    donor=load(ref)
    slots=list(donor.get_editor_property('materials'))
    names=[str(m.material_slot_name) for m in slots]
    mats=[m.material_interface for m in slots]
    if not all(mats):raise RuntimeError('Null material '+ref)
    dm,status=G.copy_mesh_from_skeletal_mesh(donor,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD())
    if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Missing geometry '+ref)
    add_shell(dm,d,len(mats))
    names.append('Sewn_'+d['style']);mats.append(materials[d['style']])
    options=u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,new_materials=mats,new_material_slot_names=names,enable_recompute_normals=False,
        enable_recompute_tangents=True,bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON)
    obj=A.duplicate_asset(name,folder,donor)
    if not obj:raise RuntimeError('Copy '+ref)
    if g in ('workwear','ranger_field') or rig.startswith('Body'):obj.set_editor_property('lod_settings',levels)
    _,status=G.copy_mesh_to_skeletal_mesh(dm,obj,options,u.GeometryScriptMeshWriteLOD(lod_index=0))
    if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Copy to '+name)
    if not S.regenerate_lod(obj,3,True,False) or S.get_lod_count(obj)!=3:raise RuntimeError('LOD '+ref)
    if obj.skeleton!=donor.skeleton:raise RuntimeError('Reference binding '+ref)
    persist(obj,stamp,group=g,rig=rig,source=ref,style=d['style'],added=len(d['triangles']),slots=names)
    return obj.get_path_name()
def run_arms():
    records=read(source/'SleeveR1/Retopo.json')
    only=os.environ['WARD_FILTER'].split(',')
    mats={k:textile(k) for k in sorted(set(s['style']for s in records.values()))}
    pol=policy('Sleeve',(1.,.48,.22))
    failures={}
    count=0
    for f,v in sorted(records.items(),key=lambda t:(t[0].split('/')[1] not in ('M4.json.gz','Body.json.gz','Body_Kaitlin.json.gz'),t[0])):
        if 'all' not in only and f.split('/')[0] not in only and f.split('/')[1].split('.')[0] not in only:continue
        if any(row.get('stamp')==v['sha256'] for row in saved.values()):continue
        if not hasattr(u.GuardPoseLibrary,'free_batch') and count>=54:
            u.log('WARD_CHECKPOINT Memory batch, restart using the saved manifest')
            break
        try:
            arm(v,f,v['sha256'],mats,pol)
            count+=1
        except Exception:
            failures[f]=traceback.format_exc();save(root/'arm_errors.json',failures);u.log_warning('WARD_ISSUE '+f+' '+failures[f])
            if len(failures)>2:break
        if count%5==0:gc.collect();(u.GuardPoseLibrary.free_batch() if hasattr(u.GuardPoseLibrary,'free_batch') else u.SystemLibrary.collect_garbage())
    if failures:raise RuntimeError(list(failures))
if __name__=='__main__':run_arms()
