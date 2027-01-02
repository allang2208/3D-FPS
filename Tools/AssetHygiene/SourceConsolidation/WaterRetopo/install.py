"""Single-lease, fail-closed import of five approved mineral-water mesh packages."""
from pathlib import Path
import json, os, sys, hashlib
import unreal as u

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(ROOT/'Tools/Build'))
from ue_python_queue import require_ue_ticket
readback=bool(globals().get('READBACK_ONLY'))
require_ue_ticket(__file__,writes=not readback)
TICKET=os.environ['FPSGAME_QUEUE_BATCH']
SPEC=json.loads((HERE/'production.json').read_bytes())
DATA=Path('F:/FPSGAMEData')
ASSETS=DATA/'ArtProduction/SourceAssets/Items'/SPEC['edition']
LIVE=DATA/'Content/Items/Consumables/MineralWater20261003'
BASE='/Game/Items/Consumables/MineralWater20261003'
OUT=DATA/'ArtProduction/StorageLayout/WaterRetopo-20270102-01a2d566'
JOB=OUT/TICKET
JOB.mkdir(exist_ok=False)
def require(flag,reason):
    if not flag:raise RuntimeError(str(reason))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_bytes())
def receipt(key,data):
    with (JOB/(key+'.json')).open('x',encoding='utf8')as f:json.dump(data,f,ensure_ascii=False,indent=2)
def vec(v):return [v.x,v.y,v.z]
def slots(obj):return [[str(s.material_slot_name),s.material_interface.get_path_name() if s.material_interface else None]for s in obj.static_materials]
def require_live():
    require(Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()==ROOT,'Managed project only')
    require(Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve()==DATA/'Content','Content redirected')
    require('-run=pythonscript' in u.SystemLibrary.get_command_line().lower(),'Queued commandlet required')

def inspect(obj):
    n=sm.get_lod_count(obj);box=obj.get_bounds()
    c=u.new_object(u.StaticMeshComponent);c.set_static_mesh(obj)
    sockets=sorted(str(s)for s in c.get_all_socket_names());c.set_static_mesh(None)
    return dict(package=obj.get_path_name().split('.')[0],triangles=[int(obj.get_num_triangles(i))for i in range(n)],
                sections=[obj.get_num_sections(i) for i in range(n)],vertices=[sm.get_number_verts(obj,i)for i in range(n)],
                uv=[sm.get_num_uv_channels(obj,i)for i in range(n)],materials=slots(obj),extent=vec(box.box_extent),
                origin=vec(box.origin),sockets=sockets,screens=list(sm.get_lod_screen_sizes(obj)),simple=sm.get_simple_collision_count(obj),
                convex=sm.get_convex_collision_count(obj),trace=str(obj.get_editor_property('body_setup').get_editor_property('collision_trace_flag')),
                nanite=obj.get_editor_property('nanite_settings').enabled,rayTracing=obj.get_editor_property('support_ray_tracing'),
                reimport=obj.get_editor_property('asset_import_data').get_first_filename())

def import_section(source,folder):
    task=u.AssetImportTask()
    task.automated=True
    task.save=False
    task.replace_existing=False
    task.destination_path=folder
    task.destination_name=source.stem
    task.filename=str(source)
    task.factory=u.FbxFactory()
    opts=u.FbxImportUI()
    opts.automated_import_should_detect_type=False
    opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_mesh=True
    opts.import_as_skeletal=False
    opts.import_materials=False
    opts.import_textures=False
    opts.import_animations=False
    opts.create_physics_asset=False
    opts.override_full_name=True
    info=opts.static_mesh_import_data
    info.combine_meshes=True
    info.auto_generate_collision=False
    info.generate_lightmap_u_vs=False
    info.build_nanite=False
    info.remove_degenerates=False
    info.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    task.options=opts
    tools.import_asset_tasks([task])
    paths=list(task.imported_object_paths)
    require(len(paths)==1 and str(paths[0]).startswith(folder+'/'),('temp import',source,paths))
    obj=u.load_asset(paths[0]);require(isinstance(obj,u.StaticMesh),source)
    return obj

def pack(role):return LIVE/('SM_MineralWater_'+role+'.uasset')
def data(role):return manifest['models'][role]
def source(role,i):return ASSETS/'FBX'/(data(role)[i]['name']+'.fbx')
def guard():
    require(sha(HERE/'author.py')==manifest['producer'],'Changed author')
    require(sha(ASSETS/'MineralWater_Game.blend')==manifest['blendSHA'],'Changed master')
    for role in roles:
        for i in range(4):
            p=source(role,i)
            require(p.resolve()==p and sha(p)==data(role)[i]['sha256']==proof[p.name]['hash'],('changed source',p))
    if not readback:
        require(not (OUT/'saved.json').exists() and not (OUT/'saving.json').exists(),'No replay')
        for role in roles:
            p=pack(role)
            require(p.resolve()==p and sha(p)==previous[p.as_posix()] and p.stat().st_nlink==1,('concurrent asset',role))
            require(not p.with_suffix('.uexp').exists() and not p.with_suffix('.ubulk').exists(),role)
    for p in sorted(LIVE.rglob('*.uasset')):
        if p.parent==LIVE:continue
        require(sha(p)==previous[p.as_posix()],('shared dependency changed',p))
def compare(role,before,after):
    for key in ['package','materials','simple','convex','trace','sockets','nanite','rayTracing']:
        require(after[key]==before[key],(role,key,before[key],after[key]))
    for key in ['extent','origin']:
        require(max(abs(a-b)for a,b in zip(before[key],after[key]))<0.0005,(role,key,before[key],after[key]))
    require(len(after['triangles'])==4 and all(k>v>0 for k,v in zip(after['triangles'],after['triangles'][1:])),role)
    for actual,row in zip(after['triangles'],data(role)):
        require(abs(actual-row['faces'])<=max(5,row['faces']*.003),(role,actual,row['faces']))
    require(all(s==len(SPEC['slots'][role])for s in after['sections']),(role,after['sections']))
    require(min(after['uv'])>=1 and not after['nanite'],(role,'uv/Nanite'))
    require(len(after['screens'])==4 and all(abs(a-b)<1.e-5 for a,b in zip(after['screens'],SPEC['screens'])),(role,after['screens']))
    require(Path(after['reimport']).resolve()==source(role,0).resolve(),(role,'source',after['reimport']))

require_live()
manifest=load(ASSETS/'edition.json')
roles=list(SPEC['slots'])
proof=load(OUT/'Rebuilt.json')
previous={v['path']:v['sha256']for v in load(OUT/'baseline.json')}
require(len(roles)==5 and len(proof)==20 and load(OUT/'archive.json')['verified'],'Missing backup or reconstruction')
guard()
u.AssetRegistryHelpers.get_asset_registry().wait_for_completion()
u.load_module('StaticMeshEditor')
sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)or u.new_object(u.StaticMeshEditorSubsystem)
tools=u.AssetToolsHelpers.get_asset_tools()
library=u.EditorAssetLibrary
targets={}
before={}
for role in roles:
    obj=u.load_asset(BASE+'/SM_MineralWater_'+role)
    require(isinstance(obj,u.StaticMesh),role)
    targets[role]=obj
    before[role]=inspect(obj)
    prior=before[role]
    require(not prior['nanite'] and not prior['sockets'] and [a[0]for a in prior['materials']]==SPEC['slots'][role],(role,prior))
    require(all(a[1]and a[1].startswith(BASE+'/Materials/M_MineralWater_')for a in prior['materials']),role)
if readback:
    original=load(OUT/'saved.json')
    for role in roles:
        require(sha(pack(role))==original['packages'][role],('package changed',role))
        compare(role,original['before'][role],before[role])
        require(before[role]['triangles']==original['after'][role]['triangles'],role)
    receipt('published',dict(ticket=TICKET,previousTicket=original['ticket'],meshes=before))
    u.log('WATER_COLD_READ_COMPLETE')
else:
    receipt('before',before)
    flag='Interchange.FeatureFlags.Import.FBX'
    old=u.SystemLibrary.get_console_variable_int_value(flag)
    folder='/Temp/Water_'+TICKET.replace('-','_')
    donors={}
    try:
        u.SystemLibrary.execute_console_command(None,flag+' 0')
        for role,obj in targets.items():
            oldslots=list(obj.static_materials)
            for i in range(4):
                other=import_section(source(role,i),folder)
                names=[str(x.material_slot_name)for x in other.static_materials]
                require(names==SPEC['slots'][role],(role,i,'material ordering',names))
                other.set_editor_property('static_materials',oldslots)
                donors[role,i]=other
    finally:
        u.SystemLibrary.execute_console_command(None,flag+' '+str(old))
    after={}
    for role,obj in targets.items():
        for i in range(4):
            require(sm.set_lod_from_static_mesh(obj,i,donors[role,i],0,True)==i,(role,i,'LOD transfer'))
        for i in range(4):
            cfg=sm.get_lod_build_settings(obj,i)
            cfg.remove_degenerates=False
            cfg.recompute_normals=False
            cfg.recompute_tangents=True
            sm.set_lod_build_settings(obj,i,cfg)
        sm.set_lod_screen_sizes(obj,SPEC['screens'])
        obj.get_editor_property('asset_import_data').scripted_add_filename(str(source(role,0)),0,'')
        library.set_metadata_tag(obj,'WaterEdition',SPEC['edition'])
        library.set_metadata_tag(obj,'WaterLODFiles',json.dumps([source(role,i).name for i in range(4)]))
        after[role]=inspect(obj)
        receipt(role,after[role])
        compare(role,before[role],after[role])
        print('WATER_CANDIDATE',role,after[role]['triangles'],flush=True)
    guard()
    require_ue_ticket(__file__,writes=True)
    with (OUT/'saving.json').open('x',encoding='utf8')as f:json.dump(dict(ticket=TICKET,scope=roles),f)
    require(library.save_loaded_assets(list(targets.values()),False),'Partial isolated operation: check packages manually and retain evidence')
    published={role:sha(pack(role))for role in roles}
    require(all(published[k]!=previous[pack(k).as_posix()]for k in roles),'Incomplete save')
    with (OUT/'saved.json').open('x',encoding='utf8')as f:
        json.dump(dict(ticket=TICKET,before=before,after=after,packages=published,runtimeTested=False),f,ensure_ascii=False,indent=2)
    u.log('WATER_FIVE_PACKAGES_SAVED')
