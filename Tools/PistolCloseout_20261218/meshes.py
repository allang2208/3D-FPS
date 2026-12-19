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
    row=dict(skeletal=skeletal,nanite=get(props,'enabled'),materials=[path(m) for m in mats],slots=slots,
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
policy_path='/Game/Weapons/PistolFamily/R3/DA_PistolViewRange_20261218'
def persist(asset):
    if not u.EditorAssetLibrary.save_loaded_asset(asset,False):raise RuntimeError('Saving '+asset.get_path_name())
def make_policy():
    if u.EditorAssetLibrary.does_asset_exist(policy_path):return u.load_asset(policy_path)
    fac=u.DataAssetFactory()
    fac.set_editor_property('data_asset_class',u.SkeletalMeshLODSettings)
    d=u.AssetToolsHelpers.get_asset_tools().create_asset(policy_path.split('/')[-1],policy_path.rsplit('/',1)[0],u.SkeletalMeshLODSettings,fac)
    levels=[]
    for ss,ratio in [(1.,1.),(.22,.54),(.10,.26),(.04,.115)]:
        g=u.SkeletalMeshLODGroupSettings()
        g.set_editor_property('screen_size',u.PerPlatformFloat(default=ss))
        r=get(g,'reduction_settings')
        for k,v in dict(base_lod=0,num_of_triangles_percentage=ratio,num_of_vert_percentage=1.,max_bones_per_vertex=8,
                      enforce_bone_boundaries=True,merge_coincident_vert_bones=False,recalc_normals=False,
                      welding_threshold=0.,remap_morph_targets=True).items():r.set_editor_property(k,v)
        g.set_editor_property('reduction_settings',r)
        levels.append(g)
    d.set_editor_property('lod_groups',levels)
    persist(d)
    return d
def eligible(name,row):
    if row['lods']>1 or row['nanite']!=False:return False
    if name.startswith('Weapons/M1911/'):
        if not any(q in name for q in ['/SculptedMount','/CompactFit','/MuzzleRedDot20260913/Meshes/SM_M1911_brake']):return False
        if 'CompactFit' in name and 'panoramic_red_dot' in name:return False
    return row['skeletal'] or row['tris'][0]>=1000
def optimize(mesh,row):
    if row['skeletal']:
        mesh.set_editor_property('lod_settings',make_policy())
        if not sk.regenerate_lod(mesh,4,False,False):raise RuntimeError('regenerate_lod')
    else:
        conf=u.StaticMeshReductionOptions()
        conf.auto_compute_lod_screen_size=False
        levels=[]
        for size,ratio in [(1.,1.),(.17,.48),(.065,.215)]+([(.025,.095)] if row['tris'][0]>=30000 else []):
            level=u.StaticMeshReductionSettings()
            level.percent_triangles=ratio
            level.screen_size=size
            levels.append(level)
        conf.reduction_settings=levels
        sm.set_lods(mesh,conf)
        sm.set_lod_screen_sizes(mesh,[x.screen_size for x in levels])
    persist(mesh)
for name in sorted(inputs['meshes'],key=lambda k:'SK_' not in k):
    try:
        obj=load(name)
        row=inspect(obj)
        out['meshes'][name]=row
        if step=='build_lods' and eligible(name,row):
            optimize(obj,row)
            out['meshes'][name]['built']=True
    except Exception:out['errors'][name]=traceback.format_exc()
    save()
for name in inputs['textures']:
    try:
        obj=load(name)
        if isinstance(obj,u.Texture2D):
            out['textures'][name]=dict(size=[obj.blueprint_get_size_x(),obj.blueprint_get_size_y()],srgb=get(obj,'srgb'),
                no_stream=get(obj,'never_stream'),compression=str(get(obj,'compression_settings')),mips=str(get(obj,'mip_gen_settings')))
    except Exception:out['errors'][name]=traceback.format_exc()
if step=='cold':
    out['clips']={}
    for tag,stem in (('M1911','N9'),('PitViper2011','PitViper2011')):
        mesh=load('Weapons/PistolFamily/R3/M1911/Left/SK_N9_Manny.uasset' if tag=='M1911' else 'Weapons/PitViper2011/Integrated20261002/Single/SK_PitViper2011_Manny.uasset')
        for suffix in ('inspect','inspect_empty'):
            rel='Weapons/PistolFamily/R3/'+tag+'/Left/Animations/A_'+stem+'_'+suffix+'.uasset'
            a=load(rel)
            duration=float(a.get_play_length())
            expect=(680 if suffix=='inspect_empty' else 554)/60
            if abs(duration-expect)>.002 or path(a.get_editor_property('skeleton'))!=path(mesh.skeleton):raise ValueError('Clip mismatch '+rel)
            out['clips'][rel]=[duration,path(a.get_editor_property('skeleton'))]
save()
u.log('PISTOL_MESHES '+str([len(x) for x in out.values()]))
