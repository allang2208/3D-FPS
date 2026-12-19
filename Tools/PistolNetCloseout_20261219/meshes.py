"""UE 5.8 headless asset readback and isolated LOD build."""
import unreal as u,json,os,traceback,hashlib
from pathlib import Path
job=Path(os.environ['PISTOL_JOB'])
step=os.environ['PISTOL_STEP']
inputs=json.loads((job/'inputs.json').read_text())
out=dict(meshes={},textures={},errors={})
def get(o,p,default=None):
    try:return o.get_editor_property(p)
    except Exception:return default
def path(x):return x.get_path_name() if x else None
def subsystem(cls):return u.get_editor_subsystem(cls) or u.new_object(cls)
sm=subsystem(u.StaticMeshEditorSubsystem)
sk=subsystem(u.SkeletalMeshEditorSubsystem)
def pkg(name):return '/Game/'+name[:-7]
def base(mat):
    for i in range(8):
        parent=get(mat,'parent')
        if not parent:break
        mat=parent
    return str(get(mat,'blend_mode'))
def inspect(mesh):
    skeletal=isinstance(mesh,u.SkeletalMesh)
    ed=sk if skeletal else sm
    count=ed.get_lod_count(mesh)
    props=get(mesh,'nanite_settings')
    mats=[get(x,'material_interface') for x in mesh.materials] if skeletal else [get(x,'material_interface') for x in mesh.static_materials]
    slots=[str(x.material_slot_name) for x in (mesh.materials if skeletal else mesh.static_materials)]
    roots=[]
    for x in mats:
        for _ in range(10):
            if not get(x,'parent'):break
            x=get(x,'parent')
        roots.append([get(x,'used_with_nanite'),get(x,'used_with_skeletal_mesh'),get(x,'used_with_morph_targets')])
    row=dict(usage=roots,skeletal=skeletal,nanite=get(props,'enabled'),materials=[path(m) for m in mats],slots=slots,
        blends=[base(m) for m in mats],lods=count)
    if skeletal:
        row.update(skeleton=path(get(mesh,'skeleton')),lod_policy=path(get(mesh,'lod_settings')),
                   verts=[sk.get_num_verts(mesh,i) for i in range(count)],
                   morphs=len(get(mesh,'morph_targets',[])),physics=path(get(mesh,'physics_asset')))
        row['screen']=[get(get(lo,'screen_size'),'default') for lo in get(mesh,'lod_info',[])]
        if hasattr(sk,'get_num_sections'):row['sections']=[sk.get_num_sections(mesh,i) for i in range(count)]
        if get(mesh,'lod_settings'):
            row['screen']=[get(get(g,'screen_size'),'default') for g in get(get(mesh,'lod_settings'),'lod_groups',[])]
        mod=u.SkeletonModifier()
        if not mod.set_skeletal_mesh(mesh):raise ValueError(name)
        pose=[]
        for n in mod.get_all_bone_names():
            a=mod.get_bone_transform(n,False)
            v=a.translation;r=a.rotation;s=a.scale3d
            pose.append([str(n),str(mod.get_parent_name(n)),v.x,v.y,v.z,r.x,r.y,r.z,r.w,s.x,s.y,s.z])
        row['bones']=len(pose)
        row['ref_sha']=hashlib.sha256(json.dumps(pose).encode()).hexdigest()
    else:
        row.update(tris=[mesh.get_num_triangles(i) for i in range(count)],screen=list(sm.get_lod_screen_sizes(mesh)),
            collision=sm.get_simple_collision_count(mesh),convex=sm.get_convex_collision_count(mesh),
            fallback=str(get(props,'fallback_target')),tangents=get(props,'explicit_tangents'))
    return row
def load(name):
    mesh=u.load_asset(pkg(name))
    if not mesh:raise RuntimeError('cannot load '+name)
    return mesh
def save():
    (job/(step+'.json')).write_text(json.dumps(out,indent=1,default=str))
u.AssetRegistryHelpers.get_asset_registry().wait_for_completion()
def socket_info(mesh):
    socket=mesh.find_socket('MagazineExit') if hasattr(mesh,'find_socket') else next((s for s in get(mesh,'sockets',[]) if str(s.get_editor_property('socket_name'))=='MagazineExit'),None)
    if not socket:raise ValueError('MagazineExit not readable for '+str(mesh))
    return [str(socket.get_editor_property(p)) for p in ['relative_location','relative_rotation','relative_scale']]
def build_drop(obj):
    if '/PistolNetCloseout_20261219/Stage/' not in u.Paths.convert_relative_path_to_full(u.Paths.project_dir()).replace(chr(92),'/'):
        raise RuntimeError('Not the isolated stage')
    settings=u.StaticMeshReductionOptions()
    levels=[]
    for screen,ratio in [(1.,1.),(.17,.48),(.065,.215)]:
        lod=u.StaticMeshReductionSettings()
        lod.screen_size=screen
        lod.percent_triangles=ratio
        levels.append(lod)
    settings.auto_compute_lod_screen_size=False
    settings.reduction_settings=levels
    sm.set_lods(obj,settings)
    sm.set_lod_screen_sizes(obj,[level.screen_size for level in levels])
    if not u.EditorAssetLibrary.save_loaded_asset(obj,False):raise RuntimeError('Saving '+obj.get_path_name())
for name in sorted(inputs['meshes'],key=lambda k:'SK_' not in k):
    try:
        obj=load(name)
        row=inspect(obj)
        if name.startswith('Weapons/DualPistolMagazineDrop20261022/') and step in ('drop_build','drop_cold'):
            row['exit_socket']=socket_info(obj)
            if step=='drop_build' and row['lods']==1:build_drop(obj)
        out['meshes'][name]=row
    except Exception:out['errors'][name]=traceback.format_exc()
    save()
for name in inputs['textures']:
    try:
        obj=load(name)
        if isinstance(obj,u.Texture2D):
            out['textures'][name]=dict(size=[obj.blueprint_get_size_x(),obj.blueprint_get_size_y()],srgb=get(obj,'srgb'),
                no_stream=get(obj,'never_stream'),compression=str(get(obj,'compression_settings')),mips=str(get(obj,'mip_gen_settings')))
    except Exception:out['errors'][name]=traceback.format_exc()
out['clips']={}
for name in inputs['motion']:
    try:
        a=load(name)
        out['clips'][name]=dict(length=a.get_play_length(),skeleton=path(get(a,'skeleton')))
    except Exception:out['errors'][name]=traceback.format_exc()
save()
u.log('PISTOL_MESHES '+str([len(x) for x in out.values()]))
