import sys,os,unreal as u
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from close_lining import *
where=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
assert where==private.resolve()
mode=os.environ['WARD_CLOSE_STAGE']
S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)or u.new_object(u.SkeletalMeshEditorSubsystem)
out={}
for k,r in selection.items():
    f=copyof(r)
    assert f.resolve().is_relative_to(where)
    obj=u.load_asset(r['ref'])
    assert obj and obj.get_path_name().split('.')[0]==r['ref'] and not obj.get_editor_property('mesh_clothing_assets')
    if mode=='make':
        assert sha(f)==r['sha256']
        assert u.GuardPoseLibrary.dump_wear(obj,str(root/'LiningOld'/(k+'.bin')))
        pol=u.load_asset('/Game/Characters/ModularOutfit20260924/Wardrobe20261226/WorldR1/Policies/DA_Wear_World_general')
        assert pol
        obj.set_editor_property('lod_settings',None)
        if S.get_lod_count(obj)>1:
            if not S.remove_lods(obj,list(range(S.get_lod_count(obj)-1,0,-1))):raise RuntimeError('LOD removal '+k)
        assert S.get_lod_count(obj)==1
        obj.set_editor_property('lod_settings',pol)
        assert S.regenerate_lod(obj,3,False,False) and S.get_lod_count(obj)==3
        if not u.EditorAssetLibrary.save_loaded_asset(obj,False):raise ValueError(k)
        out[k]=sha(f)
    else:
        assert u.GuardPoseLibrary.dump_wear(obj,str(root/'LiningNew'/(k+'.bin')))
        out[k]=dict(skeleton=obj.skeleton.get_path_name(),slots=[v.material_interface.get_path_name()for v in obj.materials],cloth=len(obj.get_editor_property('mesh_clothing_assets')))
save(root/('lining_saved.json'if mode=='make'else 'lining_checked.json'),out)
u.log('CARRY_LINING '+mode+' '+str(len(out)))
