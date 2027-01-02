"""Single guarded UE 5.8 edit for the legacy QJB201 grip. Use Tools/Build/Invoke-UEPython.ps1."""
import os,sys,json,hashlib,zipfile,struct
from pathlib import Path
import unreal as u
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[2]
sys.path.insert(0,str(PROJECT/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=True)
def guard(value,why):
    if not value:raise RuntimeError('QJB201: '+str(why))
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def floats(v):return [float(v.x),float(v.y),float(v.z)]
def slots(mesh):
    return [[str(s.material_slot_name),s.material_interface.get_path_name() if s.material_interface else None] for s in mesh.static_materials]
def commit():
    guard(Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()==PROJECT,'project mismatch')
    spec=json.loads((HERE/'edition.json').read_bytes())
    root=(PROJECT/'Content').resolve().parent
    guard(root==Path(spec['dataRoot']),'content junction changed')
    p=spec['target']
    guard(p=='/Game/Weapons/LMG201/Accessories22/Meshes/SM_LMG201_balanced_reargrip',p)
    path=root/'Content'/(p[6:]+'.uasset')
    universal=root/'Content/Weapons/RearGripUGR2/Grips/SM_UGR2_Balanced.uasset'
    folder=root/spec['author']
    def ready():
        guard(path.resolve()==path and path.stat().st_nlink==1 and sha(path)==spec['replaces'],'original changed')
        guard(sha(universal)==spec['universal'],'shared grip changed')
        guard(sha(folder/'model.json')==spec['manifest'],'delivery changed')
        for f,h in meta['files'].items():guard(sha(folder/f)==h,f)
    meta=json.loads((folder/'model.json').read_bytes())
    guard(meta['name']==path.stem and meta['triangles']==spec['triangleCount'] and meta['uvLayers']==5 and meta['materialID']==1,'unexpected delivery')
    ready()
    lib=u.EditorAssetLibrary
    sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.get_default_object(u.StaticMeshEditorSubsystem)
    guard(not any(a.get_name()==p for a in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()),'unsaved target')
    mesh=u.load_asset(p)
    guard(isinstance(mesh,u.StaticMesh)and mesh.get_path_name()==p+'.'+path.stem,'unexpected class')
    saved=[s.copy() for s in mesh.static_materials]
    before=slots(mesh)
    guard([s[0]for s in before]==meta['slotNames'] and [s[1]for s in before]==spec['materials'],'slot mismatch')
    guard(sub.get_lod_count(mesh)==4 and int(mesh.get_num_triangles(0))==131383,'baseline mismatch')
    guard(not mesh.get_editor_property('nanite_settings').enabled,'unexpected Nanite baseline')
    old_coll=sub.get_simple_collision_count(mesh)
    guard(old_coll==0,'unexpected collision')
    box=mesh.get_bounding_box()
    oldbounds=floats(box.min)+floats(box.max)
    guard(max(abs(x-y)for x,y in zip(oldbounds,meta['min']+meta['max']))<.001,'coordinate frame')
    dm=u.DynamicMesh()
    u.GeometryScript_Materials.enable_material_i_ds(dm)
    u.GeometryScript_UVs.set_num_uv_sets(dm,5)
    buf=u.GeometryScriptSimpleMeshBuffers()
    with zipfile.ZipFile(folder/'grip.meshzip')as z:
        def parts(name,fmt,cls):
            return [cls(*row) for row in struct.iter_unpack(fmt,z.read(name))]
        buf.vertices=parts('positions','<3f',u.Vector)
        buf.normals=parts('normals','<3f',u.Vector)
        for j in range(5):
            setattr(buf,'uv'+str(j),parts('uv'+str(j),'<2f',u.Vector2D))
        buf.triangles=parts('triangles','<3i',u.IntVector)
    u.GeometryScript_MeshEdits.append_buffers_to_mesh(dm,buf,1,True)
    del buf
    guard(dm.get_triangle_count()==meta['triangles'],'dynamic mesh triangle loss')
    opts=u.GeometryScriptCopyMeshToAssetOptions(replace_materials=True,new_materials=[x.material_interface for x in saved],new_material_slot_names=[x.material_slot_name for x in saved],enable_recompute_normals=False,enable_recompute_tangents=True,enable_remove_degenerates=False,use_original_vertex_order=True)
    out=u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(dm,mesh,opts,u.GeometryScriptMeshWriteLOD(lod_index=0))
    guard(u.GeometryScriptOutcomePins.SUCCESS in out,'mesh transfer')
    mesh.static_materials=[s.copy()for s in saved]
    guard(sub.get_num_uv_channels(mesh,0)==5,'UV set count')
    settings=[u.StaticMeshReductionSettings(percent_triangles=ratio,screen_size=screen)for ratio,screen in zip([1.,.40,.15,.055],spec['screens'])]
    sub.set_lods_with_notification(mesh,u.StaticMeshReductionOptions(reduction_settings=settings,auto_compute_lod_screen_size=False),apply_changes=True)
    guard(sub.get_lod_count(mesh)==4,'LOD count')
    for j in range(4):
        bs=sub.get_lod_build_settings(mesh,j)
        bs.set_editor_property('use_full_precision_u_vs',True)
        bs.set_editor_property('use_high_precision_tangent_basis',True)
        bs.set_editor_property('recompute_normals',False)
        bs.set_editor_property('recompute_tangents',True)
        bs.set_editor_property('remove_degenerates',False)
        bs.set_editor_property('generate_lightmap_u_vs',False)
        sub.set_lod_build_settings(mesh,j,bs)
    guard(sub.set_lod_screen_sizes(mesh,spec['screens']),'LOD screen sizes')
    guard(slots(mesh)==before,'material changed')
    lods=[int(mesh.get_num_triangles(j))for j in range(4)]
    verts=[int(sub.get_number_verts(mesh,j))for j in range(4)]
    screens=list(sub.get_lod_screen_sizes(mesh))
    uvs=int(sub.get_num_uv_channels(mesh,0))
    box=mesh.get_bounding_box()
    bounds=floats(box.min)+floats(box.max)
    info=dict(triangles=lods,vertices=verts,thresholds=screens,uvCount=uvs,slots=before,nanite=bool(mesh.get_editor_property('nanite_settings').enabled),simpleCollision=sub.get_simple_collision_count(mesh),bounds=bounds)
    print('QJB_GEOMETRY '+json.dumps(info),flush=True)
    guard(lods[0]==meta['triangles'] and all(a>b>0 for a,b in zip(lods,lods[1:])),lods)
    guard(uvs==5 and info['simpleCollision']==old_coll and not info['nanite'],'channel/collision/Nanite')
    guard(max(abs(x-y)for x,y in zip(bounds,oldbounds))<.001,'bounds drift')
    guard(len(screens)==4 and max(abs(x-y) for x,y in zip(screens,spec['screens']))<.001,'screen drift')
    source=folder/(path.stem+'.fbx')
    mesh.get_editor_property('asset_import_data').scripted_add_filename(str(source),0,'QJB-201 dedicated grip | detail LOD0')
    lib.set_metadata_tag(mesh,'GripJunctionVersion','SolidIntegrated-20261007-QJB201-LOD-R01b')
    lib.set_metadata_tag(mesh,'GripJunctionAuthor','Tools/Weapons/QJB201Balanced20270102/edition.json')
    ready()
    guard(lib.save_loaded_asset(mesh,False),'package save')
    info.update(saved=True,before=spec['baseline'],intermediate=spec['replaces'],after=sha(path),package=p,batch=os.environ['FPSGAME_QUEUE_BATCH'],runtimeTested=False)
    (HERE/'saved.json').write_text(json.dumps(info,indent=2),encoding='utf8')
    print('QJB201_ASSET_SAVED',info['after'],flush=True)
commit()