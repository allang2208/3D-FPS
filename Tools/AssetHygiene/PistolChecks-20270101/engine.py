"""No saves. Resolve current assets and sample native source poses in one queued commandlet."""
import sys,json,math,hashlib,traceback
from pathlib import Path
import unreal as u
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
sys.path.insert(0,str(root/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__,writes=False)
work=root/'Work/PistolChecks-20270101'
data=json.loads((work/'bindings.json').read_bytes())
dest=root/'Docs/Production/PistolChecks-20270101/native/Assets.json'
if dest.exists():raise RuntimeError('receipt exists')
paths={p for p in data['pkgs'] if p.startswith('/Game/Weapons/') and ('/SK_' in p or '/A_'in p or p.endswith('_Skeleton'))}
paths.update(p for item in data['options'].values() for p in item['resources'])
extra=['/Game/Weapons/PrismScope2X_20261223/Meshes/SM_PX20_Picatinny']
for family,tag in [('M1911','N9'),('DesertEagle','DE50'),('PitViper2011','PitViper2011')]:
    for suffix in ('','_empty'):
        extra.append('/Game/Weapons/PairSprintV5_20261218/'+family+'/l/A_Dual_'+tag+'_l_sprint'+suffix)
paths.update(extra)
def load(p):
    ref=u.load_asset(p)
    if not ref or ref.get_path_name().split('.')[0]!=p:raise ValueError(p)
    return ref
def rigof(ob):return ob.get_editor_property('skeleton').get_path_name().split('.')[0]
def pose(seq):
    model=seq.get_editor_property('data_model_interface')
    names=[str(x)for x in model.get_bone_track_names()]
    dur=seq.get_play_length()
    if not names or dur<=0:raise ValueError('empty animation')
    # Track-local transforms at endpoints and intermediate phases, not a contact/physics assessment.
    wanted=[x for x in names if x.lower()in ('hand_l','hand_r','wpn_root','wpn_left','wpn_right','root','wpn_mag','wpn_magazine','wpn_slide','wpn_cylinder')]
    if not wanted:wanted=names[:3]
    result=[]
    for t in [0,.25,.5,.75,1]:
        poses=u.AnimationLibrary.get_bone_poses_for_time(seq,wanted,dur*t,False,None)
        if len(poses)!=len(wanted):raise ValueError('tracks missing')
        sample=[]
        for tr in poses:
            q=tr.rotation;v=tr.translation;s=tr.scale3d
            row=[v.x,v.y,v.z,q.x,q.y,q.z,q.w,s.x,s.y,s.z]
            if not all(math.isfinite(x)for x in row)or abs(sum(x*x for x in row[3:7])-1)>.005:raise ValueError('non-finite or invalid quaternion')
            sample.extend(round(x,5)for x in row)
        result.append(hashlib.sha256(str(sample).encode()).hexdigest()[:16])
    return dict(trackCount=len(names),keys=model.get_number_of_keys(),duration=dur,skeleton=rigof(seq),sampled=wanted,poseHashes=result)
seen={};fail={}
for i,p in enumerate(sorted(paths)):
    try:
        a=load(p)
        result={'type':a.get_class().get_name()}
        if isinstance(a,u.AnimSequence):result.update(pose(a))
        if isinstance(a,u.SkeletalMesh):result['skeleton']=rigof(a)
        if isinstance(a,u.Skeleton):
            result['compatible']=[x.get_path_name().split('.')[0] if hasattr(x,'get_path_name') else str(x) for x in a.get_editor_property('compatible_skeletons') if x]
        if isinstance(a,u.StaticMesh):
            result['materials']=len(a.get_editor_property('static_materials'))
            result['sockets']=[str(x.get_editor_property('socket_name'))for x in a.get_editor_property('sockets')if x]
        seen[p]=result
    except Exception:fail[p]=traceback.format_exc()[-580:]
    if i%100==0:u.log('PI coverage %d / %d failures=%d'%(i,len(paths),len(fail)))
dest.write_text(json.dumps(dict(phase=[0,.25,.5,.75,1],total=len(paths),assets=seen,errors=fail),ensure_ascii=False),encoding='utf-8')
u.log('PI coverage done '+str((len(seen),len(fail))))
