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
plan=['CarryLog','CarryStone','PickaxeMine']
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


import math
A=u.GeometryScript_AssetUtils;Q=u.GeometryScript_MeshQueries;L=u.GeometryScript_List
for n,coords in json.loads((src/'revised.json').read_text()).items():
 obj=u.load_asset(base+'/Arch/'+n)
 v=json.loads((w/(n+'.json')).read_text())['v']
 dm,ok=A.copy_mesh_from_static_mesh(obj,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD())
 assert ok==u.GeometryScriptOutcomePins.SUCCESS
 _,p,_=Q.get_all_vertex_positions(dm,False)
 vs=L.convert_vector_list_to_array(p)
 assert len(vs)==len(coords) and max(math.dist((a.x,a.y,a.z),b) for a,b in zip(vs,v))<.002
 u.GeometryScript_MeshEdits.set_all_mesh_vertex_positions(dm,L.convert_array_to_vector_list([u.Vector(*a) for a in coords]))
 opts=u.GeometryScriptCopyMeshToAssetOptions(enable_recompute_normals=True,enable_recompute_tangents=True,replace_materials=False)
 _,ok=A.copy_mesh_to_static_mesh(dm,obj,opts,u.GeometryScriptMeshWriteLOD())
 assert ok==u.GeometryScriptOutcomePins.SUCCESS and E.save_loaded_asset(obj,False)
 u.log('WORKFIT saved '+n)
tools=u.AssetToolsHelpers.get_asset_tools()
att_name='ATT_Site_Tools'
att=u.load_asset(dest+'/'+att_name) if E.does_asset_exist(dest+'/'+att_name) else tools.create_asset(att_name,dest,u.SoundAttenuation,u.SoundAttenuationFactory())
cfg=att.get_editor_property('attenuation')
cfg.set_editor_property('attenuate',True);cfg.set_editor_property('spatialize',True)
cfg.set_editor_property('attenuation_shape_extents',u.Vector(175.,0.,0.));cfg.set_editor_property('falloff_distance',2225.)
att.set_editor_property('attenuation',cfg);assert E.save_loaded_asset(att,False)
for k in json.loads((src/'audio.json').read_text()):
 name='SW_Site_'+k
 task=u.AssetImportTask();task.filename=str(src/(name+'.wav'));task.destination_path=dest
 task.destination_name=name;task.automated=True;task.replace_existing=True;task.save=False;task.factory=u.SoundFactory()
 tools.import_asset_tasks([task]);assert task.imported_object_paths
 wave=u.load_asset(dest+'/'+name)
 wave.set_editor_property('attenuation_settings',att);wave.set_editor_property('loading_behavior',u.SoundWaveLoadingBehavior.FORCE_INLINE)
 assert E.save_loaded_asset(wave,False)
 u.log('WORKFIT saved '+name)
