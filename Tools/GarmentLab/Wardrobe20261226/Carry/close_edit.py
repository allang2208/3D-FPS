"""Prepare isolated LOD candidates and repair missing material shader usages."""
from pathlib import Path
import sys,unreal as u,os,gc
sys.path.insert(0,str(Path(__file__).resolve().parent))
from close_stage import *
from close_stage import root as closeRoot
mode=os.environ['WARD_CLOSE_STAGE']
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=host.resolve():raise RuntimeError('Only isolated host')
E=u.EditorAssetLibrary
S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)or u.new_object(u.SkeletalMeshEditorSubsystem)
X=u.get_editor_subsystem(u.StaticMeshEditorSubsystem)or u.new_object(u.StaticMeshEditorSubsystem)
manifest=read(closeRoot/'jobs.json')
saved=closeRoot/'candidatesR2.json'
digests=read(saved)if saved.exists()else {}
out=closeRoot/'Geometry'
out.mkdir(exist_ok=True)
sums={}
def process(k,j):
    ref=j['ref'];f=packfile(ref)
    if not f.resolve().is_relative_to((host/'Content').resolve())or sha(disk(ref))!=j['source']:raise ValueError(ref)
    if mode=='make'and k in digests and sha(f)==digests[k]:return
    if sha(f)!=(j['source']if mode=='make'else digests[k]):raise ValueError('changed '+ref)
    obj=u.load_asset(ref)
    if not obj or obj.get_path_name().split('.')[0]!=ref:raise RuntimeError('load '+ref)
    if mode=='make':
        if j['kind']=='usage':
            assert isinstance(obj,u.Material)
            obj.set_editor_property('used_with_nanite',True)
        elif j['kind']=='web':
            if obj.get_editor_property('mesh_clothing_assets')or obj.get_editor_property('morph_targets'):raise RuntimeError('preserve dynamics')
            policy=u.load_asset('/Game/Characters/ModularOutfit20260924/Wardrobe20261226/WorldR1/Policies/DA_Wear_World_general')
            assert policy
            obj.set_editor_property('lod_settings',policy)
            if not S.regenerate_lod(obj,3,False,False)or S.get_lod_count(obj)!=3:raise ValueError('web reduction')
        elif j['kind']=='pickup':
            opts=u.StaticMeshReductionOptions()
            opts.auto_compute_lod_screen_size=False
            opts.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=x,screen_size=y)for x,y in [(1.,1.),(.48,.32),(.20,.12)]]
            if X.set_lods(obj,opts)!=3:raise ValueError('pickup')
        else:raise ValueError(j)
        if not E.save_loaded_asset(obj,False):raise RuntimeError('save '+ref)
        digests[k]=sha(f);save(saved,digests)
    else:
        if j['kind']=='usage':
            assert obj.get_editor_property('used_with_nanite')
            sums[k]=dict(nanite=True,blend=str(obj.get_editor_property('blend_mode')))
            return
        skin=j['kind']=='web'
        if skin and not u.GuardPoseLibrary.mask(obj,str(out/(k+'.rgba'))):raise RuntimeError(ref)
        if not u.GuardPoseLibrary.dump_wear(obj,str(out/(k+'.bin'))):raise RuntimeError(ref)
        row=dict(nanite=obj.get_editor_property('nanite_settings').get_editor_property('enabled'),slots=[x.material_interface.get_path_name()for x in (obj.materials if skin else obj.static_materials)])
        if skin:row.update(skeleton=obj.skeleton.get_path_name(),physics=obj.physics_asset.get_path_name()if obj.physics_asset else '')
        else:row.update(simple=X.get_simple_collision_count(obj),convex=X.get_convex_collision_count(obj))
        sums[k]=row
for i,(k,j)in enumerate(sorted(manifest.items(),key=lambda x:x[1]['kind'])):
    process(k,j)
    if i%12==0:
        u.log('CARRY_CLOSE_STAGE '+str(i+1)+' '+j['kind'])
        gc.collect();u.GuardPoseLibrary.free_batch()
if mode=='reload':save(closeRoot/'stage_check.json',sums)
u.log('CARRY_CLOSE_PRIVATE '+mode+' '+str(len(digests)))
