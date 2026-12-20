from pathlib import Path
import json
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
if u.get_editor_subsystem(u.UnrealEditorSubsystem) and u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world(): raise RuntimeError("PIE active")
OUT_DIR = ROOT / 'Work' / 'ASH12_Oden_Game_20261218'
OUT_DIR.mkdir(parents=True, exist_ok=True)

def dump_skeleton(mesh_path):
    sk = u.load_asset(mesh_path)
    if not sk:
        raise RuntimeError(f'Missing SkeletalMesh: {mesh_path}')
    skel = sk.skeleton
    # Use transient SkeletalMeshComponent to read exact ref-pose bone transforms
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    a = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 500), u.Rotator(), transient=True)
    comp = a.skeletal_mesh_component
    comp.set_skeletal_mesh_asset(sk)
    n = comp.get_num_bones()
    names = [str(comp.get_bone_name(i)) for i in range(n)]
    bones = {}
    for i, bn in enumerate(names):
        p_name = str(comp.get_parent_bone(bn))
        # Local ref pose via component socket transform relative to parent
        g_xf = comp.get_socket_transform(bn, u.RelativeTransformSpace.RTS_COMPONENT)
        if p_name and p_name != 'None' and p_name in names:
            pg_xf = comp.get_socket_transform(p_name, u.RelativeTransformSpace.RTS_COMPONENT)
            l_xf = u.MathLibrary.make_relative_transform(g_xf, pg_xf)
        else:
            p_name = None
            l_xf = g_xf
        bones[bn] = {
            'index': i,
            'parent': p_name,
            'l_pos': [l_xf.translation.x, l_xf.translation.y, l_xf.translation.z],
            'l_rot': [l_xf.rotation.x, l_xf.rotation.y, l_xf.rotation.z, l_xf.rotation.w],
            'l_scl': [l_xf.scale3d.x, l_xf.scale3d.y, l_xf.scale3d.z],
            'g_pos': [g_xf.translation.x, g_xf.translation.y, g_xf.translation.z],
            'g_rot': [g_xf.rotation.x, g_xf.rotation.y, g_xf.rotation.z, g_xf.rotation.w],
            'g_scl': [g_xf.scale3d.x, g_xf.scale3d.y, g_xf.scale3d.z],
        }
    mats = [str(m.material_slot_name) for m in sk.materials]
    sockets = [str(sk.get_socket_by_index(k).socket_name) for k in range(sk.num_sockets())]
    actors_sub.destroy_actor(a)
    return {
        'mesh': sk.get_path_name(),
        'skeleton': skel.get_path_name(),
        'num_bones': n,
        'all_bones': names,
        'bones': bones,
        'materials': mats,
        'sockets': sockets,
    }

def sample_anim_frame0(mesh_path, anim_path, all_bones, parents):
    sk = u.load_asset(mesh_path)
    seq = u.load_asset(anim_path)
    if not sk or not seq:
        return None
    l_poses = u.AnimationLibrary.get_bone_poses_for_time(seq, all_bones, 0.0, False, sk)
    g_poses = []
    for i, l_xf in enumerate(l_poses):
        p = parents[i]
        if p < 0:
            g_poses.append(l_xf)
        else:
            g_poses.append(u.MathLibrary.compose_transforms(l_xf, g_poses[p]))
    out = {'anim': seq.get_path_name(), 'len': float(seq.get_play_length()), 'bones': {}}
    for bn, l_xf, g_xf in zip(all_bones, l_poses, g_poses):
        out['bones'][bn] = {
            'g_pos': [g_xf.translation.x, g_xf.translation.y, g_xf.translation.z],
            'g_rot': [g_xf.rotation.x, g_xf.rotation.y, g_xf.rotation.z, g_xf.rotation.w],
            'l_pos': [l_xf.translation.x, l_xf.translation.y, l_xf.translation.z],
            'l_rot': [l_xf.rotation.x, l_xf.rotation.y, l_xf.rotation.z, l_xf.rotation.w],
        }
    return out
paths={'OT':'/Game/Weapons/ASH12/Surface20260919/SK_ASH12_Surface',
       'RL':'/Game/Weapons/ASH12/RoseLine_R3/SK_ASH12_RoseLine_Manny',
       'EX':'/Game/Weapons/ASH12/EclipseX_R3/SK_ASH12_EclipseX_Manny'}
d={'meshes':{},'anims':{},'donors':{}}
for k,p in paths.items():
    m=d['meshes'][k]=dump_skeleton(p)
    u.log('ODEN_REF '+str([k,m['skeleton'],len(m['bones'])]))
    names=m['all_bones']
    parents=[names.index(m['bones'][n]['parent']) if m['bones'][n]['parent'] in names else -1 for n in names]
    d['anims'][k+'_idle']=sample_anim_frame0(p,'/Game/Weapons/ASH12/Integrated20260917/Animations/A_ASH12_idle',names,parents)
    if k=='OT':
        for g in ('angled','canted','vertical','prism'):
            d['anims'][g]=sample_anim_frame0(p,f'/Game/Weapons/ASH12/UniversalAttachments20260919/Animations/{g}/A_ASH12_{g}_idle',names,parents)
for family in ('M4A1','HK416'):
    for key in ('idle','super_sprint_in','super_sprint_loop','super_sprint_out'):
        path=f'/Game/Weapons/M4A1_MW19_R8/{family}/Animations/A_{family}_MW19_{key}'
        seq=u.load_asset(path)
        model=seq.get_editor_property('data_model_interface')
        rate=model.get_frame_rate()
        fps=rate.numerator/rate.denominator
        opts=u.AnimPoseEvaluationOptions()
        opts.evaluation_type=u.AnimDataEvalType.SOURCE
        opts.should_retarget=False
        wanted=[name for name in names if name.endswith('_l') and any(name.startswith(s) for s in ('clavicle','upperarm','lowerarm','hand','index','middle','ring','pinky','thumb'))]+['WPN_root','hand_r']
        samples=[]
        for i in range(model.get_number_of_keys() if key!='idle' else 1):
            pose=u.AnimPoseExtensions.get_anim_pose_at_time(seq,min(i/fps,seq.get_play_length()),opts)
            row=[]
            for n in wanted:
                t=u.AnimPoseExtensions.get_bone_pose(pose,n,u.AnimPoseSpaces.WORLD)
                v,q=t.translation,t.rotation
                row.append([v.x,v.y,v.z,q.x,q.y,q.z,q.w])
            samples.append(row)
        d['donors'][family+'_'+key]=dict(path=path,names=wanted,fps=fps,poses=samples)
        u.log('ODEN_REF '+str([family,key,fps,len(samples)]))
(OUT_DIR/'rigs.json').write_text(json.dumps(d,separators=(',',':')),encoding='utf8')
