"""UE 5.8. Keep LOD0, material slots and the XPBD skeleton on the production packages."""
import hashlib
import json
import os
import shutil
from pathlib import Path
import unreal as u

base='/Game/Monsters/MineZombies/AbyssalChoirMatriarch'
corpse=base+'/CorpseV2/SK_Choir_Grounded'
policy=base+'/CorpseV2/DA_Choir_GroundedLOD'
sonic=base+'/Sonic/SM_Choir_Sonic'
shard=base+'/Volley/SM_Choir_ShardFlight'
line='/Game/Monsters/ScorchedFireMage/Meshes/SM_Pavel_EnergyLine'
lib=u.EditorAssetLibrary
sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
sk=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)

def save(asset):
    if not lib.save_loaded_asset(asset,False):
        raise RuntimeError('Failed saving '+asset.get_path_name())

def grounded_lods(mesh):
    # Only the *rebound* LOD0 may be used as a source. The living wing
    # skeleton and the 636-node corpse skeleton are not interchangeable.
    if mesh.get_path_name().split('.')[0]!=corpse: raise RuntimeError('Unexpected soft body')
    if lib.does_asset_exist(policy):
        settings=u.load_asset(policy)
    else:
        factory=u.DataAssetFactory()
        factory.set_editor_property('data_asset_class',u.SkeletalMeshLODSettings)
        folder,name=policy.rsplit('/',1)
        settings=u.AssetToolsHelpers.get_asset_tools().create_asset(name,folder,u.SkeletalMeshLODSettings,factory)
    groups=[]
    for fraction,screen in ((1.,1.),(.46,.5),(.18,.22)):
        group=u.SkeletalMeshLODGroupSettings()
        red=group.get_editor_property('reduction_settings')
        for key,value in dict(base_lod=0,num_of_triangles_percentage=fraction,num_of_vert_percentage=fraction,
                max_bones_per_vertex=8,enforce_bone_boundaries=True,merge_coincident_vert_bones=False,
                welding_threshold=0.,recalc_normals=False,lock_edges=True).items():
            red.set_editor_property(key,value)
        group.set_editor_property('screen_size',u.PerPlatformFloat(default=screen))
        group.set_editor_property('reduction_settings',red)
        groups.append(group)
    settings.set_editor_property('lod_groups',groups)
    before=sk.get_num_verts(mesh,0)
    mesh.set_editor_property('lod_settings',settings)
    if not sk.regenerate_lod(mesh,3,True,False): raise RuntimeError('XPBD LOD generation failed')
    verts=[sk.get_num_verts(mesh,i) for i in range(sk.get_lod_count(mesh))]
    if len(verts)!=3 or not before==verts[0]>verts[1]>verts[2]>0: raise RuntimeError(str(verts))
    save(settings)
    return dict(vertices=verts)

def effect_lods(mesh,source=None):
    path=mesh.get_path_name().split('.')[0]
    before=mesh.get_num_triangles(0)
    material=mesh.get_material(0)
    if path==sonic:
        screens=[1.,.37,.15]
        for level in (1,2):
            fbx=source/'FBX'/('SM_Choir_Sonic_LOD%d.fbx'%level)
            if not fbx.is_file() or sm.import_lod(mesh,level,str(fbx))!=level:
                raise RuntimeError('Missing wave LOD '+str(fbx))
    elif path==shard:
        screens=[1.,.055,.022]
        opts=u.StaticMeshReductionOptions()
        opts.auto_compute_lod_screen_size=False
        opts.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=f,screen_size=s)
            for f,s in zip((1.,.52,.23),screens)]
        sm.set_lods(mesh,opts)
    else:
        raise RuntimeError('Unexpected effect '+path)
    if not sm.set_lod_screen_sizes(mesh,screens): raise RuntimeError(path+' screen sizes')
    if sm.get_simple_collision_count(mesh)>0: sm.remove_collisions(mesh)
    tris=[mesh.get_num_triangles(i) for i in range(sm.get_lod_count(mesh))]
    if len(tris)!=3 or not before==tris[0]>tris[1]>tris[2]>0: raise RuntimeError(str(tris))
    if not material or material!=mesh.get_material(0) or len(mesh.get_editor_property('static_materials'))!=1:
        raise RuntimeError(path+' changed slots')
    return dict(triangles=tris,screens=list(sm.get_lod_screen_sizes(mesh)))

def run():
    batch=Path(os.environ['CHOIR_BATCH'])
    batch.mkdir(exist_ok=True,parents=True)
    source=Path(os.environ['CHOIR_SOURCE'])
    root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))/'Content'
    paths=[corpse,policy,sonic,shard,line]
    dirty={p.get_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
    if dirty.intersection(paths): raise RuntimeError('Unsaved edits')
    def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
    for path in paths:
        for ext in ('.uasset','.ubulk','.uexp'):
            rel=path[6:]+ext
            src=root/rel
            dst=batch/'Before'/'Content'/rel
            if src.is_file() and not dst.exists():
                dst.parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(src,dst)
                if digest(src)!=digest(dst): raise RuntimeError('Backup mismatch '+path)
    results={}
    for path in [corpse,sonic,shard,line]:
        mesh=u.load_asset(path)
        if path==corpse:
            row=grounded_lods(mesh)
        elif path==line:
            if sm.get_simple_collision_count(mesh)>0: sm.remove_collisions(mesh)
            row=dict(simple=sm.get_simple_collision_count(mesh))
        else:
            row=effect_lods(mesh,source)
        save(mesh)
        results[path]=row
        u.log('BOSS_LOD '+path+' '+str(row))
        (batch/'lods.json').write_text(json.dumps(results,indent=2),encoding='utf8')
    (batch/'saved.json').write_text(json.dumps({p:digest(root/(p[6:]+'.uasset')) for p in paths},indent=2),encoding='utf8')
    u.log('BOSS_LODS_SAVED')

if __name__=='__main__': run()
