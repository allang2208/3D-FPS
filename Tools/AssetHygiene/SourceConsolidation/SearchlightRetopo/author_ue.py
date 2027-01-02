"""Candidate-only, V4.2 queued Unreal import. Use readback.py for installed packages."""
from pathlib import Path
import hashlib,json,os,sys
import unreal as u

TOOLS=Path(__file__).resolve().parent
PROJECT=TOOLS.parents[3]
sys.path.insert(0,str(PROJECT/'Tools/Build'))
from ue_python_queue import require_ue_ticket
readonly=bool(globals().get('READBACK',False))
require_ue_ticket(__file__,writes=not readonly)
ticket=os.environ['FPSGAME_QUEUE_BATCH']
data=(PROJECT/'Content').resolve().parent
art=data/'ArtProduction'
proof=art/'StorageLayout/SlingStationLight-20270102-01a2cd38/VM-DEFENSE-SL12-R03'
load=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def ensure(ok,reason):
    if not ok: raise RuntimeError(str(reason))
def record(key,doc):
    with (proof/(key+'-'+ticket+'.json')).open('x',encoding='utf8')as f:json.dump(doc,f,ensure_ascii=False,indent=2)
spec=load(TOOLS/'recipe.json')
source=art/'SourceAssets/Items'/spec['edition']
edition=load(source/'edition.json')
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
content=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve()
base='/Game/WorldGeneration/TemperateHills/HighVillageDefense/Searchlight12'
where=content/base[6:]
roles=('Head','Preview')
ensure('-run=pythonscript' in u.SystemLibrary.get_command_line().lower(),'Headless authoring only')
check=load(proof/'Rebuilt.json')
if readonly:
    ensure(root==PROJECT and content==data/'Content','Read the installed release only')
    approved=load(proof/'Switched.json')
else:
    ensure(root==PROJECT/'Work'/spec['edition']/('Host-'+ticket)and content==root/'Content','Isolated host required')
    ensure(load(root/'Input.json')['ticket']==ticket,'Host is not current')
    ensure(sha(TOOLS/'author.py')==edition['author'] and sha(TOOLS/'recipe.json')==edition['settings'],'Unregistered geometry')
    ensure(not (proof/'Switched.json').exists(),'Already published')
    ensure(load(proof/'Baseline.json')['verified'],'Required recovery evidence missing')
original={Path(r['path']):r['sha256']for r in load(proof/'prior.json')}
def meshfile(role):return where/('SM_SL12_'+role+'.uasset')
def donorfile(role):return source/('SM_SL12_'+role+'.fbx')

def guard():
    for role in roles:
        f=donorfile(role)
        ensure(f.resolve()==f and sha(f)==check[f.name]['sha256']==edition['models'][role]['fbx'],('Changed donor',role))
        p=meshfile(role)
        ensure(p.resolve()==p and p.stat().st_nlink==1,p)
        live=data/'Content'/base[6:]/p.name
        ensure(sha(p)==(approved['files'][role]['candidate']if readonly else original[live]),p)
    for dep in where.glob('M_SL12_*.uasset'):
        ensure(sha(dep)==original[data/'Content'/base[6:]/dep.name],dep)
guard()
u.AssetRegistryHelpers.get_asset_registry().wait_for_completion()
u.load_module('StaticMeshEditor')
sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
tools=u.AssetToolsHelpers.get_asset_tools()
lib=u.EditorAssetLibrary

def vec(a):return [float(a.x),float(a.y),float(a.z)]
def inspect(obj):
    n=sm.get_lod_count(obj)
    c=u.new_object(u.StaticMeshComponent);c.set_static_mesh(obj)
    sockets=sorted(str(s)for s in c.get_all_socket_names());c.set_static_mesh(None)
    body=obj.get_editor_property('body_setup')
    boxes=[]
    for b in body.get_editor_property('agg_geom').get_editor_property('box_elems'):
        rot=b.get_editor_property('rotation')
        boxes.append(vec(b.get_editor_property('center'))+[float(b.get_editor_property(axis))for axis in 'xyz']+[rot.pitch,rot.roll,rot.yaw])
    return dict(package=obj.get_path_name(),sockets=sockets,materials=[[str(s.material_slot_name),s.material_interface.get_path_name()]for s in obj.static_materials],
        triangles=[obj.get_num_triangles(i)for i in range(n)],vertices=[sm.get_number_verts(obj,i)for i in range(n)],
        sections=[obj.get_num_sections(i)for i in range(n)],uvs=[sm.get_num_uv_channels(obj,i)for i in range(n)],
        screens=list(sm.get_lod_screen_sizes(obj)),simple=sm.get_simple_collision_count(obj),boxes=boxes,
        convex=sm.get_convex_collision_count(obj),trace=str(body.get_editor_property('collision_trace_flag')),
        origin=vec(obj.get_bounds().origin),extent=vec(obj.get_bounds().box_extent),
        nanite=obj.get_editor_property('nanite_settings').enabled,rt=obj.get_editor_property('support_ray_tracing'),
        source=obj.get_editor_property('asset_import_data').get_first_filename())
def compare(role,old,new):
    for k in ['package','sockets','materials','boxes','simple','convex','trace','nanite','rt','sections']:
        ensure(old[k]==new[k],(role,k,old[k],new[k]))
    for k in ('extent','origin'):
        ensure(max(abs(x-y)for x,y in zip(old[k],new[k]))<.0005,(role,k,old[k],new[k]))
    ensure(len(new['triangles'])==4 and all(a>b>0 for a,b in zip(new['triangles'],new['triangles'][1:])),new)
    ensure(all(0<b<a for b,a in zip(new['triangles'],old['triangles'])),(role,'LOD budget',new['triangles']))
    ensure(new['triangles'][0]==edition['models'][role]['faces'],(new['triangles'][0],edition['models'][role]['faces']))
    ensure(new['uvs'][0]>=1 and not new['nanite'],'Surface channels missing')
    ensure(all(abs(a-b)<1.e-5 for a,b in zip(new['screens'],spec['screens'])),new['screens'])
    ensure(Path(new['source']).resolve()==donorfile(role),new['source'])

def donor(role,folder):
    name='SM_SL12_'+role
    task=u.AssetImportTask()
    task.automated=True; task.save=False; task.replace_existing=False
    task.destination_path=folder;task.destination_name=name;task.filename=str(donorfile(role));task.factory=u.FbxFactory()
    opts=u.FbxImportUI()
    opts.automated_import_should_detect_type=False
    opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_mesh=True;opts.import_as_skeletal=False;opts.import_materials=False
    opts.import_textures=False;opts.import_animations=False;opts.create_physics_asset=False;opts.override_full_name=True
    cfg=opts.static_mesh_import_data
    cfg.combine_meshes=True;cfg.convert_scene=False;cfg.convert_scene_unit=False
    cfg.auto_generate_collision=False;cfg.generate_lightmap_u_vs=False
    cfg.build_nanite=False;cfg.remove_degenerates=False
    cfg.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options=opts
    tools.import_asset_tasks([task])
    paths=list(task.imported_object_paths)
    ensure(len(paths)==1 and str(paths[0]).startswith(folder+'/'),paths)
    asset=u.load_asset(paths[0]);ensure(isinstance(asset,u.StaticMesh),name)
    return asset

targets={};before={}
for role in roles:
    name='SM_SL12_'+role
    mesh=u.load_asset(base+'/'+name)
    ensure(isinstance(mesh,u.StaticMesh),role)
    targets[role]=mesh; info=inspect(mesh)
    before[role]=info
    ensure([a[0].removeprefix('SL12_')for a in info['materials']]==spec['slots'],info['materials'])
    ensure([a[1].split('.')[-1]for a in info['materials']]==['M_SL12_'+key for key in spec['slots']],info)
    if not readonly:ensure(info['triangles']==spec['parts'][name]['levels'],info)
if readonly:
    result=load(proof/('Baked-'+approved['ticket']+'.json'))
    record('Reload',before)
    for role in roles:
        compare(role,result['before'][role],before[role])
        for k in ('triangles','vertices','screens','materials','boxes','sections'):
            ensure(before[role][k]==result['after'][role][k],(role,k))
    guard()
    record('Official',dict(ticket=ticket,production=before,source=result['before']))
    u.log('SL12 confirmed both installed packages')
else:
    record('Before',before)
    flag='Interchange.FeatureFlags.Import.FBX'
    old=u.SystemLibrary.get_console_variable_int_value(flag)
    folder='/Temp/SL12_'+ticket.replace('-','_')
    donors={}
    try:
        u.SystemLibrary.execute_console_command(None,flag+' 0')
        for role,mesh in targets.items():
            obj=donor(role,folder)
            ensure([str(s.material_slot_name).removeprefix('SL12_')for s in obj.static_materials]==spec['slots'],'Surface slot drift')
            obj.set_editor_property('static_materials',list(mesh.static_materials))
            donors[role]=obj
    finally:u.SystemLibrary.execute_console_command(None,flag+' '+str(old))
    after={}
    for role,mesh in targets.items():
        ensure(sm.set_lod_from_static_mesh(mesh,0,donors[role],0,True)==0,'LOD transfer failed')
        levels=u.StaticMeshReductionOptions()
        rules=[]
        for fraction,size in zip([1.,.345,.097,.021],spec['screens']):
            step=u.StaticMeshReductionSettings();step.percent_triangles=fraction;step.screen_size=size;rules.append(step)
        levels.auto_compute_lod_screen_size=False
        levels.reduction_settings=rules
        ensure(sm.set_lods(mesh,levels)>=1,'LOD generation failed')
        cfg=sm.get_lod_build_settings(mesh,0)
        cfg.remove_degenerates=False;cfg.recompute_normals=False;cfg.recompute_tangents=False
        sm.set_lod_build_settings(mesh,0,cfg)
        ensure(sm.set_lod_screen_sizes(mesh,spec['screens']) is not False,'screen assignment')
        mesh.get_editor_property('asset_import_data').scripted_add_filename(str(donorfile(role)),0,'')
        lib.set_metadata_tag(mesh,'AuthoringSource',spec['edition'])
        after[role]=inspect(mesh)
        record('Candidate'+role,after[role])
        compare(role,before[role],after[role])
    ensure(after['Preview']['triangles'][0]-after['Head']['triangles'][0]==56524,'Assembly changed')
    guard();require_ue_ticket(__file__,writes=True)
    ensure(lib.save_loaded_assets(list(targets.values()),False),'No publication. Inspect isolated candidates.')
    record('Baked',dict(ticket=ticket,before=before,after=after,hashes={role:sha(meshfile(role))for role in roles}))
    u.log('SL12 host pair saved')
