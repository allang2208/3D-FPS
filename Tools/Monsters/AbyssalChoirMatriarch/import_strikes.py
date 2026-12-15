"""Import only the two revised attacks. Leave RigV1 clips, skin and physics intact."""
import os, json, math
from pathlib import Path
import unreal as u
src=Path(os.environ['CHOIR_SOURCE'])
batch=Path(os.environ['CHOIR_BATCH'])
root=Path(__file__).resolve().parents[3]
base='/Game/Monsters/MineZombies/AbyssalChoirMatriarch'
dst=base+'/Animations'
ed=u.EditorAssetLibrary
al=u.AnimationLibrary
clock=(root/'Source/FPSGAME/Monsters/AbyssalChoirMatriarch.cpp').read_text(encoding='utf8')
timing=json.loads((batch/'timing.json').read_text())
saved={}
skel=u.load_asset(base+'/Meshes/SK_AbyssalChoirMatriarch').get_editor_property('skeleton')
verify_only=os.environ.get('CHOIR_READBACK')=='1'

def load_or_import(n):
    if ed.does_asset_exist(dst+'/'+n):return u.load_asset(dst+'/'+n)
    if verify_only:raise RuntimeError('Missing saved '+n)
    a=u.FbxImportUI()
    a.automated_import_should_detect_type=False
    a.mesh_type_to_import=u.FBXImportType.FBXIT_ANIMATION
    a.import_as_skeletal=False
    a.import_mesh=False
    a.import_materials=False
    a.import_textures=False
    a.import_animations=True
    a.create_physics_asset=False
    a.skeleton=skel
    d=a.anim_sequence_import_data
    d.set_editor_property('animation_length',u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    d.set_editor_property('import_meshes_in_bone_hierarchy',False)
    d.set_editor_property('use_default_sample_rate',False)
    d.set_editor_property('custom_sample_rate',60)
    d.convert_scene=True
    d.convert_scene_unit=False
    d.import_uniform_scale=1.
    task=u.AssetImportTask()
    task.filename=str(src/'FBX'/(n+'.fbx'))
    task.destination_path=dst
    task.destination_name=n
    task.automated=True
    task.replace_existing=False
    task.save=False
    task.options=a
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    return u.load_asset(dst+'/'+n)

for tag,t in timing['clips'].items():
    name=t['asset']
    if name not in ('A_Choir_Bite_V3','A_Choir_Rake_V4','A_Choir_RakeRight_V4'):
        continue
    clip=name.removeprefix('A_Choir_')
    if tag=='RakeRight' and 'RightRakeClip = TEXT("%s")'%clip not in clock:
        raise RuntimeError('Missing right-side playback mapping '+clip)
    expected='TEXT("%s"), %d, %d, %d'%(clip.replace('RakeRight_', 'Rake_'),t['launch'],t['contact'],t['total'])
    if expected not in clock or timing['fps']!=60:raise RuntimeError('Frame contract mismatch '+tag)
    seq=load_or_import(name)
    if not isinstance(seq,u.AnimSequence) or seq.get_editor_property('skeleton')!=skel:raise RuntimeError(name)
    contact=t['contact']/60.
    if not verify_only:
        seq.set_editor_property('enable_root_motion',False)
        seq.set_editor_property('force_root_lock',True)
        al.remove_all_animation_sync_markers(seq)
        try:al.add_animation_notify_track(seq,'CombatTiming')
        except Exception:pass
        al.add_animation_sync_marker(seq,'Contact',contact,'CombatTiming')
        revision=name.rsplit('_',1)[1].lower()
        prefix='strike_right_' if tag=='RakeRight' else 'strike_'
        ed.set_metadata_tag(seq,'AuthoringScript','Tools/Monsters/AbyssalChoirMatriarch/'+prefix+revision+'.py')
        if not ed.save_loaded_asset(seq,False):raise RuntimeError('Unable to save '+name)
    length=seq.get_play_length()
    markers=al.get_animation_sync_markers(seq)
    times=[m.get_editor_property('time') for m in markers if str(m.get_editor_property('marker_name'))=='Contact']
    frames=al.get_num_frames(seq)
    tracks=[str(b).casefold() for b in al.get_animation_track_names(seq)]
    if not math.isclose(length,t['total']/60.,abs_tol=.001) or len(times)!=1 or abs(times[0]-contact)>.0001:raise RuntimeError('Duration or marker mismatch '+str((name,length,times)))
    if not {'head','jaw','wrist_l','pelvis','chest'}.issubset(tracks):raise RuntimeError('Missing attack track '+str(tracks))
    saved[name]=dict(asset=seq.get_path_name(),length=length,frames=frames,contact=times[0],tracks=len(tracks),skeleton=skel.get_path_name())
    if verify_only:
        # Check the persisted compressed pose at every authored frame against
        # the baked Blender joint paths, allowing for the Y-axis reflection.
        opts=u.AnimPoseEvaluationOptions()
        opts.optional_skeletal_mesh=u.load_asset(base+'/Meshes/SK_AbyssalChoirMatriarch')
        opts.evaluation_type=u.AnimDataEvalType.COMPRESSED
        opts.incorporate_root_motion_into_pose=False
        expected_points=json.loads((batch/'revised.json').read_text())[tag]['points']
        elbow='Elbow_R' if tag=='RakeRight' else 'Elbow_L'
        samples={key:[] for key in ('Wrist_L','Wrist_R','Jaw','Head','Pelvis','Chest',elbow)}
        for i in range(t['total']+1):
            pose=u.AnimPoseExtensions.get_anim_pose_at_time(seq,min(i/60.,length),opts)
            for k,rows in samples.items():
                v=u.AnimPoseExtensions.get_bone_pose(pose,k,u.AnimPoseSpaces.WORLD).translation
                rows.append([v.x,v.y,v.z])
        # V3 bite plants both hands farther forward. Only measure planted
        # intervals, excluding the two intentional steps and their return.
        planted={'Wrist_L' if tag=='RakeRight' else 'Wrist_R':(0,frames)}
        if tag=='Bite':
            planted={'Wrist_L':(22,34),'Wrist_R':(24,45)} if name.endswith('_V3') else {'Wrist_L':(0,frames),'Wrist_R':(0,frames)}
        drift={k:max(math.dist(v,samples[k][a]) for v in samples[k][a:b+1]) for k,(a,b) in planted.items()}
        errors={k:max(math.dist(v,q) for v,q in zip(rows,expected_points[k])) for k,rows in samples.items()}
        saved[name].update(max_error_cm=errors,stance_drift_cm=drift,world_cm=samples)
        print('CHOIR_POSE',tag,'max deviation cm',max(errors.values()),'brace drift cm',drift,'head at contact',samples['Head'][t['contact']],flush=True)
    print('CHOIR_STRIKE',name,length,frames,times[0],len(tracks),flush=True)
(batch/('readback.json' if verify_only else 'import.json')).write_text(json.dumps(saved,indent=2),encoding='utf8')
print('CHOIR_STRIKES_DONE',flush=True)
