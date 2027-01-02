"""Guarded UE 5.8 authoring route for the carry pouch and shared drop/studio model."""
from pathlib import Path as P
import ctypes
from ctypes import wintypes as wt
import sys,os,json,hashlib,subprocess
import unreal as u
HERE=P(__file__).resolve().parent
ROOT=HERE.parents[3]
sys.path.insert(0,str(ROOT/'Tools/Build'))
from ue_python_queue import require_ue_ticket
READ=bool(globals().get('READ_ONLY'))
require_ue_ticket(__file__,writes=not READ)
BATCH='SlingRetopo-20270102'
DATA=(ROOT/'Content').resolve()
OUT=DATA.parent/'ArtProduction/StorageLayout'/BATCH
MASTER=DATA.parent/'ArtProduction/SourceAssets/Equipment'/BATCH/'Game'
TICKET=os.environ['FPSGAME_QUEUE_BATCH']
JOB=OUT/TICKET
JOB.mkdir(exist_ok=False)
def load(p):return json.loads(p.read_bytes())
def save(p,obj):
    with p.open('x',encoding='utf8')as f:json.dump(obj,f,indent=2,ensure_ascii=False)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def need(ok,msg):
    if not ok:raise RuntimeError(str(msg))
def vec(p):return [p.x,p.y,p.z]
def package(role):return route['targets'][role]['record']['package']
def physical(role):return P(route['targets'][role]['physical'])
def file(role):return MASTER/groups[role]['file']
def guard_file(p):
    need(p==p.resolve() and p.stat().st_nlink==1 and not p.stat().st_file_attributes & 1025,p)
    api=ctypes.WinDLL('kernel32',use_last_error=True)
    class Stream(ctypes.Structure):_fields_=[('size',ctypes.c_longlong),('name',ctypes.c_wchar*296)]
    fn=api.FindFirstStreamW;fn.restype=wt.HANDLE;stream=Stream()
    h=fn(str(p),0,ctypes.byref(stream),0)
    if h==wt.HANDLE(-1).value:raise ctypes.WinError(ctypes.get_last_error())
    try:
        need(stream.name=='::$DATA'and not api.FindNextStreamW(wt.HANDLE(h),ctypes.byref(stream))and ctypes.get_last_error()==38,p)
    finally:api.FindClose(wt.HANDLE(h))
    op=api.CreateFileW;op.restype=wt.HANDLE
    h=op(str(p),0x80000000,0,None,3,0x80,None)
    if h==wt.HANDLE(-1).value:raise ctypes.WinError(ctypes.get_last_error())
    api.CloseHandle(wt.HANDLE(h))

def inspect(obj):
    n=sm.get_lod_count(obj);box=obj.get_bounds()
    c=u.new_object(u.StaticMeshComponent);c.set_static_mesh(obj)
    sockets=sorted(str(s)for s in c.get_all_socket_names());c.set_static_mesh(None)
    return dict(package=obj.get_path_name().split('.')[0],triangles=[int(obj.get_num_triangles(i)) for i in range(n)],
        sections=[obj.get_num_sections(i)for i in range(n)],vertices=[sm.get_number_verts(obj,i)for i in range(n)],
        uv=[sm.get_num_uv_channels(obj,i)for i in range(n)],
        materials=[[str(s.material_slot_name),s.material_interface.get_path_name() if s.material_interface else None]for s in obj.static_materials],
        extent=vec(box.box_extent),origin=vec(box.origin),sockets=sockets,screens=list(sm.get_lod_screen_sizes(obj)),
        simple=sm.get_simple_collision_count(obj),convex=sm.get_convex_collision_count(obj),
        trace=str(obj.get_editor_property('body_setup').get_editor_property('collision_trace_flag')),
        nanite=obj.get_editor_property('nanite_settings').enabled,rayTracing=obj.get_editor_property('support_ray_tracing'),
        positive=vec(obj.get_editor_property('positive_bounds_extension')),negative=vec(obj.get_editor_property('negative_bounds_extension')),
        reimport=obj.get_editor_property('asset_import_data').get_first_filename())

def bring(path,folder):
    task=u.AssetImportTask();task.automated=True;task.save=False;task.replace_existing=False
    task.destination_path=folder;task.destination_name=path.stem;task.filename=str(path);task.factory=u.FbxFactory()
    opt=u.FbxImportUI();opt.automated_import_should_detect_type=False
    opt.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    opt.import_mesh=True;opt.import_as_skeletal=False;opt.import_materials=False;opt.import_textures=False
    opt.import_animations=False;opt.create_physics_asset=False;opt.override_full_name=True
    info=opt.static_mesh_import_data
    info.combine_meshes=True;info.auto_generate_collision=False;info.generate_lightmap_u_vs=False
    info.build_nanite=False;info.remove_degenerates=False;info.import_mesh_lods=True
    info.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options=opt
    tools.import_asset_tasks([task])
    paths=list(task.imported_object_paths)
    need(len(paths)==1 and str(paths[0]).startswith(folder+'/'),('temp import',path,paths))
    obj=u.load_asset(paths[0]);need(isinstance(obj,u.StaticMesh),path)
    return obj

def bounds(obj,old):
    # Original display-mesh reduction retained a wider envelope than the actual
    # 131k LOD0. Preserve the saved engine box, not an approximation from triangles.
    a=inspect(obj)
    for key,sign in [('positive',1.),('negative',-1.)]:
        correction=[v+(t-s)+sign*(o-c) for v,t,s,o,c in zip(a[key],old['extent'],a['extent'],old['origin'],a['origin'])]
        need(max(abs(t-s)for t,s in zip(a['extent'],old['extent']))<.16,'Unexpected scale/axes')
        need(max(abs(t-s)for t,s in zip(a['origin'],old['origin']))<.16,'Unexpected pivot')
        if max(abs(m-n)for m,n in zip(correction,a[key]))>1.e-8:
            obj.set_editor_property(key+'_bounds_extension',u.Vector(*correction))

def compare(role,old,new):
    for key in ['package','materials','simple','convex','trace','sockets','nanite','rayTracing']:
        need(old[key]==new[key],(role,key,old[key],new[key]))
    for key in ['extent','origin']:
        need(max(abs(t-s)for t,s in zip(old[key],new[key]))<.00001,(role,key,old[key],new[key]))
    need(len(new['triangles'])==4 and all(a>b>0 for a,b in zip(new['triangles'],new['triangles'][1:])),new)
    need(new['triangles'][0]<old['triangles'][0]and new['vertices'][0]<old['vertices'][0],(role,'No near improvement',new))
    need(new['triangles'][-1]<old['triangles'][-1]and new['vertices'][-1]<old['vertices'][-1],(role,'No far improvement',new))
    for i,x in enumerate(new['triangles']):
        goal=groups[role]['levels'][i]['triangles']
        need(abs(x-goal)<=max(8,goal*.005),(role,i,x,goal))
    need(all(x==len(slots(role)) for x in new['sections']),new)
    need(min(new['uv'])>=1 and not new['nanite'],new)
    need(all(abs(x-y)<1e-5 for x,y in zip(new['screens'],sizes)),new)
    need(P(new['reimport']).resolve()==file(role).resolve(),new['reimport'])


def slots(role):
    return [[x['slot'],x['material']]for x in route['targets'][role]['record']['slots']]
def ensure_no_editor():
    check=subprocess.check_output(['tasklist.exe','/FI','IMAGENAME eq UnrealEditor.exe','/FO','CSV','/NH'],creationflags=subprocess.CREATE_NO_WINDOW)
    need(b'unrealeditor.exe'not in check.lower(),'Interactive editor active')

sizes=[1.,.295,.116,.044]
route=load(OUT/'Routing.json')
groups=load(MASTER/'groups.json')
proof=load(OUT/'GroupRebuild.json')
need(sha(MASTER/'groups.json')==proof['approved'],'Edited game files')
roles=['Pouch','World']
need('-run=pythonscript' in u.SystemLibrary.get_command_line().lower(),'Use the project queue')
for role in roles:need(sha(file(role))==groups[role]['sha256'],'Changed input')
host=P(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
content=P(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())).resolve()
if READ:
    need(host==ROOT and content==DATA,'Readback must use the production project')
else:
    need(host.is_relative_to(ROOT/'Work'/BATCH) and host!=ROOT and content==host/'Content','New content-only host required')
    meta=load(host/'Job.json')
    need(meta['group']==proof['approved'] and meta['host']==host.as_posix(),'Unexpected host')
    ensure_no_editor()
u.AssetRegistryHelpers.get_asset_registry().wait_for_completion()
u.load_module('StaticMeshEditor')
sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)or u.new_object(u.StaticMeshEditorSubsystem)
tools=u.AssetToolsHelpers.get_asset_tools();library=u.EditorAssetLibrary
before=load(OUT/'0639344791721183161-8d4e87d7d957453eb5c8065e79de0471/Before.json')
if READ:
    record=load(OUT/'Saved.json')
    after={}
    for role in roles:
        need(sha(physical(role))==record['packages'][role],role)
        obj=u.load_asset(package(role))
        need(isinstance(obj,u.StaticMesh),role)
        after[role]=inspect(obj)
        compare(role,before[role],after[role])
        for key in ['triangles','vertices','sections','uv']:
            need(after[role][key]==record['after'][role][key],(role,key))
    save(OUT/'Official.json',dict(ticket=TICKET,previousTicket=record['ticket'],meshes=after))
    u.log('SLING_COLD_READ_COMPLETE')
else:
    flag='Interchange.FeatureFlags.Import.FBX'
    old=u.SystemLibrary.get_console_variable_int_value(flag)
    targets={};after={}
    try:
        u.SystemLibrary.execute_console_command(None,flag+' 0')
        for role in roles:
            packageName=package(role)
            folder=packageName.rsplit('/',1)[0]
            need(not library.does_asset_exist(packageName),packageName)
            obj=bring(file(role),folder)
            need(obj.get_path_name().split('.')[0]==packageName,'Redirected mesh')
            entry=inspect(obj)
            save(JOB/(role+'Import.json'),entry)
            need(entry['sections']==[len(slots(role))]*4,entry)
            need([s[0]for s in entry['materials']]==[s[0]for s in slots(role)],entry)
            for i,slot in enumerate(slots(role)):
                material=u.load_asset(slot[1])
                need(material and material.get_path_name()==slot[1],slot)
                obj.set_material(i,material)
            bounds(obj,before[role])
            # Editing the bounds flushes render data. Assign the final screens last.
            sm.set_lod_screen_sizes(obj,sizes)
            library.set_metadata_tag(obj,'SlingEdition',BATCH)
            library.set_metadata_tag(obj,'SlingSource',groups[role]['sha256'])
            after[role]=inspect(obj)
            save(JOB/(role+'.json'),after[role])
            compare(role,before[role],after[role])
            targets[role]=obj
    finally:
        u.SystemLibrary.execute_console_command(None,flag+' '+str(old))
    ensure_no_editor()
    need(library.save_loaded_assets(list(targets.values()),False),'Incomplete candidate set')
    saved={k:sha(content/(package(k)[6:]+'.uasset'))for k in roles}
    save(JOB/'Staged.json',dict(ticket=TICKET,before=before,after=after,packages=saved,host=host.as_posix(),published=False))
    u.log('SLING_ISOLATED_PACKAGE_GROUP_SAVED')
