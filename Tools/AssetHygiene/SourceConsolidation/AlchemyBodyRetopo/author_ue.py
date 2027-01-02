"""Only modify the cloned R3 package in this ticket's empty commandlet host."""
from pathlib import Path
import sys,os,hashlib,json
import unreal as u
HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[3]
sys.path.insert(0,str(PROJECT/'Tools/Build'))
from ue_python_queue import require_ue_ticket
readonly=bool(globals().get('READBACK',False))
require_ue_ticket(__file__,writes=not readonly)
ticket=os.environ['FPSGAME_QUEUE_BATCH']
DATA=(PROJECT/'Content').resolve().parent
ART=DATA/'ArtProduction'
proof=ART/'StorageLayout/SlingStationLight-20270102-01a2cd38/FW-POTION-R03'
delivery=ART/'SourceAssets/Building/PotionWorkbench/AlchemyBodyRetopo-20270102'
def load(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def need(v,reason):
    if not v:raise RuntimeError(str(reason))
def save(key,x):
    with (proof/(key+'-'+ticket+'.json')).open('x',encoding='utf8')as f:json.dump(x,f,ensure_ascii=False,indent=2)
def vec(v):return [v.x,v.y,v.z]

root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
content=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve()
rule=load(HERE/'policy.json')
edition=load(delivery/'edition.json')
package=rule['package']
live=DATA/'Content'/(package[6:]+'.uasset')
target=content/(package[6:]+'.uasset')
spec=load(proof/'Produced.json')['files']
def protect():
    require_ue_ticket(__file__,writes=not readonly)
    need('-run=pythonscript' in u.SystemLibrary.get_command_line().lower(),'Queued script only')
    if readonly:
        need(root==PROJECT and content==DATA/'Content' and target==live,'Formal read only')
        need(sha(live)==load(proof/'Release.json')['after'],'Formal hash changed')
    else:
        need(root==PROJECT/'Work/AlchemyBodyRetopo-20270102'/('Host-'+ticket)and root/'Content'==content and target!=live,'Isolation')
        need(target==target.resolve()and sha(live)==rule['legacy']==sha(target),'Changed input')
        need(not (proof/'Release.json').exists(),'Do not replay publication')
    need(edition['id']=='FW-POTION-R03'and len(edition['levels'])==4,'Incomplete geometry')
    for tag,digest in edition['program'].items():need(sha(HERE/tag)==digest,tag)
    for tag,digest in spec.items():need(sha(Path(tag))==digest,tag)
    for r in edition['levels']:
        need(sha(delivery/r['file'])==r['sha256'],r['file'])
protect()
u.AssetRegistryHelpers.get_asset_registry().wait_for_completion()
u.load_module('StaticMeshEditor')
sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)or u.new_object(u.StaticMeshEditorSubsystem)
editor=u.EditorAssetLibrary
mesh=u.load_asset(package)
need(isinstance(mesh,u.StaticMesh)and mesh.get_path_name()==package+'.SM_AlchemyBody','Wrong package')
def inspect(m):
    n=sm.get_lod_count(m);bounds=m.get_bounds()
    c=u.new_object(u.StaticMeshComponent);c.set_static_mesh(m)
    sockets=sorted(str(s)for s in c.get_all_socket_names());c.set_static_mesh(None)
    return dict(package=m.get_path_name(),triangles=[m.get_num_triangles(i)for i in range(n)],vertices=[sm.get_number_verts(m,i)for i in range(n)],
                sections=[[sm.get_lod_material_slot(m,lod,k)for k in range(m.get_num_sections(lod))]for lod in range(n)],
                materials=[[str(s.material_slot_name),s.material_interface.get_path_name() if s.material_interface else None]for s in m.static_materials],
                screens=list(sm.get_lod_screen_sizes(m)),simple=sm.get_simple_collision_count(m),convex=sm.get_convex_collision_count(m),
                trace=str(m.get_editor_property('body_setup').get_editor_property('collision_trace_flag')),
                extent=vec(bounds.box_extent),origin=vec(bounds.origin),nanite=m.get_editor_property('nanite_settings').enabled,
                sockets=sockets,rayTracing=m.get_editor_property('support_ray_tracing'),uv=[sm.get_num_uv_channels(m,i)for i in range(n)],
                reimport=m.get_editor_property('asset_import_data').get_first_filename())
def same(v1,v2,eps=1.e-5):
    return len(v1)==len(v2)and all(abs(a-b)<eps for a,b in zip(v1,v2))
def verify(before,after):
    for key in ('materials','trace','simple','convex','sockets','nanite','package','rayTracing'):
        need(before[key]==after[key],('Changed metadata',key))
    for key in ('extent','origin'):need(same(before[key],after[key],.0005),('Changed bounds',key))
    need(same(after['screens'],rule['screens']),('LOD screens',after['screens']))
    need(len(after['triangles'])==4 and min(after['uv'])>=1,'Levels or UVs')
    for i,z in enumerate(edition['levels']):
        need(after['triangles'][i]==z['triangles'],('Unexpected faces',i,after['triangles'][i],z['triangles']))
        need(sorted(after['sections'][i])==list(range(14)),('Section IDs',i,after['sections'][i]))
    need(Path(after['reimport']).resolve()==(delivery/edition['levels'][0]['file']).resolve(),'Source binding')
def donor(path,folder):
    task=u.AssetImportTask()
    task.filename=str(path);task.destination_path=folder;task.destination_name=path.stem
    task.factory=u.FbxFactory();task.automated=True;task.save=False;task.replace_existing=False
    options=u.FbxImportUI()
    options.automated_import_should_detect_type=False
    options.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    options.import_mesh=True;options.import_as_skeletal=False;options.import_animations=False
    options.import_materials=False;options.import_textures=False;options.create_physics_asset=False
    options.override_full_name=True
    shape=options.static_mesh_import_data
    shape.combine_meshes=True;shape.auto_generate_collision=False;shape.generate_lightmap_u_vs=False
    shape.build_nanite=False;shape.remove_degenerates=False;shape.vertex_color_import_option=u.VertexColorImportOption.REPLACE
    shape.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    task.options=options
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    paths=list(task.imported_object_paths)
    need(len(paths)==1 and str(paths[0]).startswith(folder+'/'),('Wrong donor',path,paths))
    obj=u.load_asset(paths[0]);need(isinstance(obj,u.StaticMesh),'Not static')
    return obj
existing=inspect(mesh)
if readonly:
    src=load(proof/'Release.json')
    approved=load(proof/('Candidate-'+src['ticket']+'.json'))
    verify(approved['before'],existing)
    for key in ('triangles','vertices','materials','sections','screens','uv'):
        need(existing[key]==approved['after'][key],('Reload changed',key))
    protect()
    save('Official',dict(ticket=ticket,sha256=sha(live),metrics=existing))
    u.log('ALCHEMY_BODY_FORMAL_READ')
else:
    save('Initial',existing)
    need(not existing['nanite'] and existing['triangles']==[311610,111955,43326],existing)
    need(same(existing['screens'],rule['screens'][:3]),('Changed old LOD thresholds',existing['screens']))
    need([row[0]for row in existing['materials']]==rule['slots'],'Old slot names changed')
    need([row[1].split('.')[0]for row in existing['materials']]==rule['materials'],'Old bindings changed')
    folder='/Temp/Alchemy_'+ticket.replace('-','_')
    flag='Interchange.FeatureFlags.Import.FBX';previous=u.SystemLibrary.get_console_variable_int_value(flag)
    byname={str(s.material_slot_name):s for s in mesh.static_materials}
    donors=[]
    try:
        u.SystemLibrary.execute_console_command(None,flag+' 0')
        for row in edition['levels']:
            obj=donor(delivery/row['file'],folder)
            names=[str(s.material_slot_name)for s in obj.static_materials]
            need(sorted(names)==sorted(rule['slots']),('FBX material slots',names))
            obj.set_editor_property('static_materials',[byname[k]for k in names])
            need(obj.get_num_triangles(0)==row['triangles'],('FBX triangles',row['file'],obj.get_num_triangles(0)))
            donors.append(obj)
    finally:
        u.SystemLibrary.execute_console_command(None,flag+' '+str(previous))
    for i,src in enumerate(donors):
        need(sm.set_lod_from_static_mesh(mesh,i,src,0,True)==i,('LOD transfer',i))
        cfg=sm.get_lod_build_settings(mesh,i)
        cfg.remove_degenerates=False;cfg.recompute_normals=False;cfg.recompute_tangents=True
        cfg.use_full_precision_u_vs=True;cfg.use_high_precision_tangent_basis=True
        cfg.use_mikk_t_space=True;cfg.generate_lightmap_u_vs=False
        sm.set_lod_build_settings(mesh,i,cfg)
    sm.set_lod_screen_sizes(mesh,rule['screens'])
    mesh.get_editor_property('asset_import_data').scripted_add_filename(str(delivery/edition['levels'][0]['file']),0,'')
    editor.set_metadata_tag(mesh,'AlchemyBodyEdition','FW-POTION-R03')
    editor.set_metadata_tag(mesh,'AlchemyBodyLODFiles',json.dumps([z['file']for z in edition['levels']]))
    after=inspect(mesh)
    save('Prepared',dict(ticket=ticket,before=existing,after=after))
    verify(existing,after)
    protect()
    need(editor.save_loaded_assets([mesh],False),'No candidate saved')
    need(sha(target)!=rule['legacy'] and sha(live)==rule['legacy'],'Release modified before publish')
    save('Candidate',dict(ticket=ticket,before=existing,after=after,path=target.as_posix(),sha256=sha(target)))
    u.log('ALCHEMY_BODY_ISOLATED_CANDIDATE')
