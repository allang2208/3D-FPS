"""Read the actual Jason forward running source via the configured player character."""
import unreal as u
import json,gzip,hashlib
def capture(src,project):
    cfg=json.loads((project/'Content/ColdSteelData/player_body.json').read_text(encoding='utf-8-sig'))
    key='Unarmed.Jog.Fwd'
    name=cfg['clips'][key];seq=u.load_asset(name)
    sk=u.load_asset(cfg['body_mesh'])
    if not seq or not sk:raise ValueError('Missing Jason data')
    src.mkdir(parents=True,exist_ok=True)
    base=json.loads(gzip.decompress((src.parent/'Stage3GuardR6/Authored/Cuirass.json.gz').read_bytes()))
    keep={'pelvis','root','ik_foot_root','ik_foot_l','ik_foot_r'}
    for b in base['bones']:
        k=b['name'];par=b['parent']
        if k.startswith(('thigh_','calf_','foot_','ball_')) or (par>=0 and base['bones'][par]['name'] in keep-{'root','pelvis'}):keep.add(k)
    names=[b['name'] for b in base['bones'] if b['name'] in keep]
    opt=u.AnimPoseEvaluationOptions()
    opt.optional_skeletal_mesh=sk
    opt.evaluation_type=u.AnimDataEvalType.SOURCE
    dur=seq.get_play_length()
    n=round(dur*60.)
    data=dict(asset=name,key=key,mesh=cfg['body_mesh'],skeleton=seq.get_editor_property('skeleton').get_path_name(),
        mesh_skeleton=sk.skeleton.get_path_name(),duration=dur,intervals=n,names=names,tracks={k:[] for k in names})
    path=project/'Content'/(name.split('.')[0][6:]+'.uasset')
    data['sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
    for f in range(n+1):
        pose=u.AnimPoseExtensions.get_anim_pose_at_time(seq,dur*f/n,opt)
        for k in names:
            t=u.AnimPoseExtensions.get_bone_pose(pose,k,u.AnimPoseSpaces.LOCAL)
            p,r,z=t.translation,t.rotation,t.scale3d
            data['tracks'][k].append([p.x,p.y,p.z,r.x,r.y,r.z,r.w,z.x,z.y,z.z])
    (src/'JasonRun.json').write_text(json.dumps(data,separators=(',',':'),allow_nan=False),encoding='utf8')
    print('PG_HB Jason source',name,'duration',dur,'bones',names,flush=True)
