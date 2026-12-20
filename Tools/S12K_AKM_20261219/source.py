from pathlib import Path
import json
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
if u.get_editor_subsystem(u.UnrealEditorSubsystem) and u.get_editor_subsystem(u.UnrealEditorSubsystem).get_game_world(): raise RuntimeError("PIE active")
import os
OUT_DIR=Path(os.environ['S12K_WORK'])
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



from array import array
import hashlib
rig=dump_skeleton('/Game/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny')
folder=ROOT/'Content/Weapons/AKM_MW19_R1/AKM/Animations'
bank={}
for f in sorted(folder.glob('A_AKM_MW19_*.uasset')):
    seq=u.load_asset('/Game/Weapons/AKM_MW19_R1/AKM/Animations/'+f.stem)
    key=f.stem.removeprefix('A_AKM_MW19_')
    dm=seq.get_editor_property('data_model_interface')
    n=int(dm.get_number_of_keys())
    names=list(map(str,dm.get_bone_track_names()))
    rate=dm.get_frame_rate()
    dst=array('f')
    names=rig['all_bones']
    opts=u.AnimPoseEvaluationOptions()
    opts.evaluation_type=u.AnimDataEvalType.SOURCE
    opts.optional_skeletal_mesh=u.load_asset(rig['mesh'])
    for i in range(n):
        pose=u.AnimPoseExtensions.get_anim_pose_at_time(seq,min(seq.get_play_length(),i*rate.denominator/rate.numerator),opts)
        for bn in names:
            tf=u.AnimPoseExtensions.get_bone_pose(pose,bn,u.AnimPoseSpaces.LOCAL)
            p,q,s=tf.translation,tf.rotation,tf.scale3d
            dst.extend((p.x,p.y,p.z,q.x,q.y,q.z,q.w,s.x,s.y,s.z))
    (OUT_DIR/(key+'.bin')).write_bytes(dst.tobytes())
    bank[key]=dict(path=seq.get_path_name(),source=hashlib.sha256(f.read_bytes()).hexdigest(),keys=n,bones=names,fps=rate.numerator/rate.denominator)
    print('S12K_SOURCE',key,n,len(names))
(OUT_DIR/'donor.json').write_text(json.dumps(dict(rig=rig,clips=bank),indent=1),'utf8')
