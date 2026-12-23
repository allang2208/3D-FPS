"""No game world and no asset writes. Sample the saved platform-compressed animations."""
import json,unreal as u
def evaluate(receipt,src,project):
    d=json.loads((receipt/'import.json').read_bytes())
    info=json.loads((src/'States.json').read_bytes())
    sk=u.load_asset(d['guard']['asset'])
    opt=u.AnimPoseEvaluationOptions()
    opt.optional_skeletal_mesh=sk
    opt.evaluation_type=u.AnimDataEvalType.COMPRESSED
    names=['pelvis','spine_05','head']+[k+'_'+s for s in 'lr' for k in
        ('upperarm','lowerarm','lowerarm_correctiveRoot','hand','thumb_02','index_03','thigh','calf','foot')]
    result={'names':names,'clips':{},'death':d['aliases']['Death']['asset']}
    if d['aliases']['Death']['asset']!=d['animations']['Knockdown']['asset']:raise RuntimeError('Alias mismatch')
    for tag,n in info['frames'].items():
        seq=u.load_asset(d['animations'][tag]['asset'])
        if seq.get_editor_property('skeleton')!=sk.skeleton:raise RuntimeError('Skeleton mismatch '+tag)
        seconds=seq.get_play_length()
        if abs(seconds*60.-n)>.005:raise RuntimeError('Length mismatch '+tag)
        frames=[]
        for f in range(n+1):
            pose=u.AnimPoseExtensions.get_anim_pose_at_time(seq,min(f/60.,seconds),opt)
            row=[]
            for joint in names:
                t=u.AnimPoseExtensions.get_bone_pose(pose,joint,u.AnimPoseSpaces.WORLD)
                v=t.translation;q=t.rotation
                row.append([v.x,v.y,v.z,q.x,q.y,q.z,q.w])
            frames.append(row)
        result['clips'][tag]=frames
        print('PG_HB compressed',tag,len(frames),flush=True)
    file=project/'Work'/receipt.parent.name/receipt.name/'compressed.json'
    file.write_text(json.dumps(result,separators=(',',':'),allow_nan=False),encoding='utf8')
