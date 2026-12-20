import json,unreal as u, gc,sys
from pathlib import Path
w=Path(__file__).resolve().parent
stage=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
assert stage.parent.name==w.name and stage.name=='Author'
base='/Game/ForestPathStudy/VillageRegion/LumberMill'
dest=base+'/SiteFit'
src=stage.parents[2]/'SourceAssets/WorldGeneration/OutpostWorkers'/w.name
for folder in ['Arch','SiteFit']:
 path=stage/'Content/ForestPathStudy/VillageRegion/LumberMill'/folder
 assert path.resolve().is_relative_to(stage)
refs=json.loads((w/'newAssets.json').read_text())
E=u.EditorAssetLibrary; A=u.AssetToolsHelpers.get_asset_tools()
body=u.load_asset(refs['BodySK'])
plan=['ChopTree']
for key in plan:
 d=json.loads((src/('new_'+key+'.json')).read_text())
 pp=d['path'].split('.')[0]
 assert pp==dest+'/A_Site_'+key
 folder,name=pp.rsplit('/',1);E.make_directory(folder)
 if any(p.get_path_name()==pp for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()):raise RuntimeError('dirty '+pp)
 if E.does_asset_exist(pp):
    clip=u.load_asset(pp)
 else:
    factory=u.AnimSequenceFactory()
    factory.set_editor_property('target_skeleton',body.skeleton)
    factory.set_editor_property('preview_skeletal_mesh',body)
    clip=A.create_asset(name,folder,u.AnimSequence,factory)
 assert clip and clip.get_editor_property('skeleton')==body.skeleton
 c=clip.get_editor_property("controller");c.open_bracket('Outpost workers R2',False)
 try:
    c.remove_all_bone_tracks(False)
    c.set_frame_rate(u.FrameRate(60,1),False);c.set_number_of_frames(u.FrameNumber(d['frame_count']),False)
    for bone,track in d['tracks'].items():
        c.add_bone_curve(bone,False)
        if len(track)==1:track=track*(d['frame_count']+1)
        if not c.set_bone_track_keys(bone,[u.Vector(*t[:3]) for t in track],[u.Quat(*t[3:7]) for t in track],[u.Vector(*t[7:]) for t in track],False):
            raise RuntimeError(bone)
 finally:c.close_bracket(False)
 if key not in ('Idle','DriveWagon','SitTavern'):
    codec=u.load_asset('/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel')
    assert codec
    clip.set_editor_property('bone_compression_settings',codec)
 clip.set_editor_property("enable_root_motion",False);clip.set_editor_property("force_root_lock",True)
 clip.set_editor_property("root_motion_root_lock",u.RootMotionRootLock.REF_POSE)
 clip.set_editor_property('allow_frame_stripping', False)
 assert u.WeaponAnimationAuthoring.finalize_authored_animation(clip)
 assert E.save_loaded_asset(clip,False)
 u.log('WORKFIT rate '+name+' '+clip.get_editor_property("platform_target_frame_rate").export_text())
 u.log('WORKFIT saved '+name+' '+str(d['frame_count']))
 del d;gc.collect()
