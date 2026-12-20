"""Read authored clip time and support-hand trajectories from the gameplay asset registry. No level or package writes."""
import unreal as u,math,json,gzip
from pathlib import Path
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
base=root/'Work/ResonancePose_20261220'
area=base/'Game_R2'
def tr(t):
    a,b,c=t.translation,t.rotation,t.scale3d
    return [a.x,a.y,a.z,b.x,b.y,b.z,b.w,c.x,c.y,c.z]
M={'m4a1_0':'M4A1_MW19_R8/M4A1/Animations','hk416_0':'M4A1_MW19_R8/HK416/Animations','qbz191_0':'M4A1_MW19_R8/QBZ191/Animations','akm_0':'AKM_MW19_R1/AKM/Animations','a762_0':'AKM_MW19_R1/A762/Animations','saiga12k_0':'Saiga12K/AKM_R2/angled'}
for i,k in enumerate(['OT','EX','RL']):M[f'ash12_{i}']='ASH12/Oden_R1/'+k
for i,k in enumerate(['OT','DV','AO']):M[f'm16a2_{i}']='M16A2/MW19_R1/'+k+'_angled'
def keep(a):
    a=a.lower()
    return a.endswith('_idle') or any(s in a for s in ('reload','inspect','sprint','equip','melee','draw','holster','insert','load_one','shell'))
api=u.AnimPoseExtensions
def capture(n,seq,layer,opts):
    name=seq.get_name()
    length=seq.get_play_length()
    if length<=0:return
    pose=api.get_anim_pose_at_time(seq,0.,opts)
    allnames={str(i).lower():str(i) for i in api.get_bone_names(pose)}
    hand='hand_l'
    needed=['WPN_root','hand_l']
    if n=='m870_0':needed.append('WPN_bolt')
    chain=[];deltas={}
    if layer is not None:
        for track in layer.get_editor_property('tracks'):
            bone=str(track.get_editor_property('bone')).lower()
            if bone in ['clavicle_l','upperarm_l','lowerarm_l','hand_l']:
                deltas[bone]=[list(track.get_editor_property('times')),list(track.get_editor_property('values'))]
        if deltas:chain=['clavicle_l','upperarm_l','lowerarm_l','hand_l']
    frames=[]
    for i in range(1+math.ceil(length*36)):
        time=min(i/36,length)
        if i:pose=api.get_anim_pose_at_time(seq,time,opts)
        frames.append([time]+[tr(api.get_bone_pose(pose,allnames[k.lower()],u.AnimPoseSpaces.WORLD)) for k in needed+chain]+[tr(api.get_bone_pose(pose,allnames[k.lower()],u.AnimPoseSpaces.LOCAL)) for k in chain])
    return dict(name=name,path=seq.get_path_name(),length=length,tracks=deltas,chain=chain,frames=frames)
for row in (base/'cases.txt').read_text('utf8').splitlines():
    d,b,n,profile,clip=row.split('|')
    if n not in M and not n.endswith('_0'):continue
    fn=area/(n+'_motion.gz')
    if fn.is_file():continue
    meshes=(base/n/'done.txt').read_text('utf8').splitlines()
    opts=u.AnimPoseEvaluationOptions();opts.evaluation_type=u.AnimDataEvalType.COMPRESSED
    opts.optional_skeletal_mesh=u.load_asset(meshes[0]);opts.should_retarget=True
    items=[]
    if n in M:
        folder=root/'Content/Weapons'/M[n]
        for f in sorted(folder.glob('*.uasset')):
            if keep(f.stem):items.append((u.load_asset('/Game/Weapons/'+M[n]+'/'+f.stem),None))
    else:
        prof=u.load_asset(profile)
        for c in prof.get_editor_property('clips'):
            item=c.get_editor_property('retained') or c.get_editor_property('base')
            if item and keep(item.get_name()):items.append((item,c if not c.get_editor_property('retained') else None))
    out=[]
    for item,c in items:
        if not item:continue
        out.append(capture(n,item,c,opts))
    with gzip.open(fn,'wt',encoding='utf-8',compresslevel=2) as h:json.dump(out,h,separators=(',',':'))
    u.log(f'RS_TRAJECTORY {n} {len(out)}')
u.log('RS_MOTION_DONE')
