import unreal as u,json,math
from pathlib import Path
w=Path(__file__).resolve().parent
assert 'FisherShift_20261220/Stage' in u.Paths.convert_relative_path_to_full(u.Paths.project_dir()).replace('\\','/')
A=u.get_editor_subsystem(u.EditorActorSubsystem);L=u.get_editor_subsystem(u.LevelEditorSubsystem)
def x(v):return [v.x,v.y,v.z]
def trans(t):
 r=t.rotation
 return x(t.translation)+[r.x,r.y,r.z,r.w]+x(t.scale3d)
def emit(name,d):
 (w/(name+'.json')).write_text(json.dumps(d,indent=1))
def log(s):u.log('FISHLOOK '+str(s))
assert L.load_level('/Game/ForestPathStudy/VillageRegion/FishingCabin/L_ForestFishingCabin')
out=[]
for a in A.get_all_level_actors():
 for c in a.get_components_by_class(u.StaticMeshComponent):
    sm=c.get_editor_property('static_mesh')
    if not sm: continue
    b=sm.get_bounds()
    boxes=[]
    body=sm.get_editor_property('body_setup')
    if body:
        for k in body.get_editor_property('agg_geom').get_editor_property('box_elems'):
            boxes.append([x(k.get_editor_property('center')),[k.get_editor_property(p) for p in ['x','y','z']],k.get_editor_property('rotation').yaw])
    tfs=[trans(c.get_instance_transform(i,world_space=True)) for i in range(c.get_instance_count())] if isinstance(c,u.InstancedStaticMeshComponent) else [trans(c.get_world_transform())]
    out.append(dict(actor=a.get_actor_label(),name=sm.get_name(),t=tfs,tags=list(map(str,c.get_editor_property('component_tags'))),boxes=boxes,b=x(b.origin)+x(b.box_extent)))
emit("cabin",out);log(len(out))
base='/Game/WorldGeneration/TemperateHills/VillageStable/Horses'
jobs={
'ride':base+'/RiderTransferR18/A_Jason_Mount_L','down':base+'/RiderTransferR18/A_Jason_Dismount_L','rideR':base+'/RiderTransferR18/A_Jason_Mount_R','downR':base+'/RiderTransferR18/A_Jason_Dismount_R',
'walk':base+'/Animations/A_Warhorse_Walk','canter':base+'/Animations/A_Warhorse_Canter','idle':base+'/Animations/A_Warhorse_Idle',
'sit':'/Game/ForestPathStudy/VillageRegion/LumberMill/WorkersR2/A_WF2_SitTavern','npc':'/Game/ForestPathStudy/VillageRegion/LumberMill/WorkersR2/A_WF2_Idle'}
data={}
for k,path in jobs.items():
 a=u.load_asset(path);dur=a.get_play_length()
 horse=k in ('walk','canter','idle')
 names=['root','saddle_socket','pelvis','mouth_socket','neck_02','head'] if horse else ['root','pelvis','spine_04','head','thigh_l','calf_l','foot_l','foot_r','hand_r','hand_l','upperarm_l','lowerarm_l']
 rec=dict(dur=dur,path=path,skel=a.get_editor_property('skeleton').get_path_name(),frames=[])
 for j in range(21):
    pose=u.AnimPoseExtensions.get_anim_pose_at_time(a,dur*j/20.,u.AnimPoseEvaluationOptions())
    rec['frames'].append({b:trans(u.AnimPoseExtensions.get_bone_pose(pose,b,u.AnimPoseSpaces.WORLD)) for b in names})
 data[k]=rec;log((k,dur))
emit('seat',data)
