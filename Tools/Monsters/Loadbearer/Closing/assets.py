"""Readback of all saved packages. Run mutations only in the isolated authoring host."""
from pathlib import Path
import os,json
import unreal as u
out=Path(os.environ['LB_BATCH'])/'Receipts'
phase=os.environ.get('LB_PHASE','Before')
base='/Game/Monsters/Loadbearer'
lib=u.EditorAssetLibrary
S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
T=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
def get(o,k,d=None):
    try:return o.get_editor_property(k)
    except Exception:return d
def name(o):return o.get_path_name().split('.')[0] if o else None
def call(obj,f,*args):
    try:return getattr(obj,f)(*args)
    except Exception:return None
def finish():u.SystemLibrary.execute_console_command(None,"Editor.AsyncAssetCompilationFinishAll")
u.AssetRegistryHelpers.get_asset_registry().wait_for_completion()
if phase=='Author':
    assert Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()==out.parent/'Author'
    recipe=Path(os.environ['LB_TOOLS'])/'fit.py'
    exec(compile(recipe.read_text(encoding='utf8'),str(recipe),'exec'))
    finish()
result=dict(mesh={},textures={},materials={},anims={},sounds={},failed=[],classes={})
entries=sorted(lib.list_assets(base, True, False))
if not hasattr(u,'LoadbearerLord'):
    # The cloth assets contain a project class. A content-only host must
    # never deserialize them without /Script/FPSGAME.
    entries=[f for f in entries if Path(f).name.startswith(('SM_','M_','SW_','T_','ATT_','CON_'))]
assets=[]
for f in entries:
    (out/(phase+'.current')).write_text(f,encoding='utf8')
    assets.append((f,u.load_asset(f)))
finish()
for f,a in assets:
    if not a:result['failed'].append(f);continue
    k=name(a)[len(base)+1:]
    cls=a.get_class().get_name()
    result['classes'][cls]=result['classes'].get(cls,0)+1
    if isinstance(a,u.StaticMesh):
        n=T.get_lod_count(a)
        cfg=get(a,'nanite_settings')
        sockets={}
        for socket in ('LB_Hand','LB_GripEye','LB_EyeA','LB_EyeB','LB_Release','LB_StoneEye','LB_StrikeTip','LB_PinA','LB_PinB'):
            found=a.find_socket(socket)
            if found:
                v=get(found,'relative_location')
                sockets[socket]=[round(z,6) for z in (v.x,v.y,v.z)]
        result['mesh'][k]=dict(nanite=get(cfg,'enabled'),tangents=get(cfg,'explicit_tangents'),
            rt=get(a,'support_ray_tracing'),df=get(a,'generate_mesh_distance_field'),lod=n,
            tris=[a.get_num_triangles(i) for i in range(n)],screens=[round(float(x),5) for x in T.get_lod_screen_sizes(a)],
            slots=[name(x.material_interface) for x in a.static_materials],collision=T.get_simple_collision_count(a),
            convex=T.get_convex_collision_count(a),trace=str(get(get(a,'body_setup'),'collision_trace_flag')),sockets=sockets)
    elif isinstance(a,u.SkeletalMesh):
        n=S.get_lod_count(a)
        cc=u.new_object(u.SkeletalMeshComponent)
        cc.set_skeletal_mesh_asset(a)
        info=dict(nanite=get(get(a,'nanite_settings'),'enabled'),lod=n,rt=get(a,'support_ray_tracing'),
            verts=[call(S,'get_num_verts',a,i) for i in range(n)],bones=cc.get_num_bones(),skeleton=name(get(a,'skeleton')),
            physics=name(get(a,'physics_asset')),cloth=len(get(a,'mesh_clothing_assets',[])),
            screens=[str(get(x,'screen_size')) for x in get(a,'lod_info',[])],slots=[name(get(x,'material_interface')) for x in a.materials])
        if hasattr(u,'LoadbearerLord'):
            info['actual']=json.loads(u.LoadbearerLord.inspect_loadbearer(a))
        result['mesh'][k]=info
    elif isinstance(a,u.Texture2D):
        result['textures'][k]=dict(w=a.blueprint_get_size_x(),h=a.blueprint_get_size_y(),max=get(a,'max_texture_size'),
            never=get(a,'never_stream'),srgb=get(a,'srgb'),compression=str(get(a,'compression_settings')),mip=str(get(a,'mip_gen_settings')))
    elif isinstance(a,u.Material):
        result['materials'][k]=dict(blend=str(get(a,'blend_mode')),nanite=get(a,'used_with_nanite'),
            ism=get(a,'used_with_instanced_static_meshes'),sk=get(a,'used_with_skeletal_mesh'))
    elif isinstance(a,u.AnimSequence):
        result['anims'][k]=dict(duration=round(a.get_play_length(),4),skeleton=name(get(a,'skeleton')),root=get(a,'enable_root_motion'))
    elif isinstance(a,u.SoundWave):
        result['sounds'][k]=dict(behavior=str(get(a,'loading_behavior')),looping=get(a,'looping'),
            attenuation=name(get(a,'attenuation_settings')),concurrency=[name(x) for x in get(a,'concurrency_set',[])])
(out/(phase+'.json')).write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf8')
u.log_warning('LB47_ASSETS '+phase+' '+str(result['classes'])+' errors='+str(result['failed']))
