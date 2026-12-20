"""Sample the UE compressed animation on each host. No game, rendering, package writes or asset modifications."""
from pathlib import Path
import json,math,unreal as u
tool=Path(__file__).resolve().parent
job=tool.parents[1]/'Work'/tool.name
bank=json.loads((job/'catalog.json').read_text('utf8'))['Animations']
specs={'ue_saiga12k':dict(host=bank['mesh'],clips={c['key']:c['path'] for c in bank['clips'] if c['key'] in ('fire','fire_ads')})}
out=job/'Motion'
out.mkdir(exist_ok=True)
space=u.AnimPoseSpaces.WORLD
def load(path):
    a=u.load_asset(path)
    if not a:raise RuntimeError('Cannot read '+path)
    return a
def pose_at(clip,t,opts):
    pose=u.AnimPoseExtensions.get_anim_pose_at_time(clip,t,opts)
    tr=u.AnimPoseExtensions.get_bone_pose(pose,'WPN_root',space)
    v=tr.translation;q=tr.rotation
    return [v.x,v.y,v.z,q.x,q.y,q.z,q.w]
for name,spec in specs.items():
    host=load(spec['host'])
    options=u.AnimPoseEvaluationOptions()
    options.evaluation_type=u.AnimDataEvalType.COMPRESSED
    options.optional_skeletal_mesh=host
    options.should_retarget=True
    clips={}
    for role,path in spec['clips'].items():
        clip=load(path)
        length=clip.get_play_length()
        if 'fire' in role:
            frames=max(1,int(round(length*120)))
            times=[length*i/frames for i in range(frames+1)]
        else:times=[0.]
        clips[role]=dict(path=clip.get_path_name(),duration=length,rate_scale=clip.get_editor_property('rate_scale'),
                         keys=[pose_at(clip,t,options) for t in times])
    (out/(name+'.json')).write_text(json.dumps(dict(mesh=spec['host'],clips=clips)),encoding='utf8')
    print('LONG_GUN_SAMPLE',name,{k:len(c['keys']) for k,c in clips.items()},flush=True)
