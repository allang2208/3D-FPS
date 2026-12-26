"""Fast headless UE 5.8 probe for AKM skeleton ref pose + A_AKM_MW19_idle WPN_* rest poses
and SK_AKM_FireLance_Base skeleton compatibility verification."""
from pathlib import Path
import json
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
OUT_DIR = ROOT / 'Work' / 'AKMFireLanceKineticV2_20261225'
OUT_DIR.mkdir(parents=True, exist_ok=True)

AKM_MESH = '/Game/Weapons/AKMIntegration/SovietFab/RearGrip20260913/SK_AKM_MannyNative'
FIRELANCE_MESH = '/Game/Weapons/AKMIronSturgeon/R25/SK_AKM_FireLance_Base'
AKM_MW19_IDLE = '/Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_idle'

def dump_skeleton(mesh_path):
    sk = u.load_asset(mesh_path)
    if not sk:
        raise RuntimeError(f'Missing SkeletalMesh: {mesh_path}')
    skel = sk.skeleton
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    a = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 500), u.Rotator(), transient=True)
    comp = a.skeletal_mesh_component
    comp.set_skeletal_mesh_asset(sk)
    n = comp.get_num_bones()
    names = [str(comp.get_bone_name(i)) for i in range(n)]
    bones = {}
    for i, bn in enumerate(names):
        p_name = str(comp.get_parent_bone(bn))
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
    actors_sub.destroy_actor(a)
    return {
        'mesh': sk.get_path_name(),
        'skeleton': skel.get_path_name(),
        'num_bones': n,
        'all_bones': names,
        'bones': bones,
    }

akm_info = dump_skeleton(AKM_MESH)
fl_sk = u.load_asset(FIRELANCE_MESH)
if not fl_sk:
    raise RuntimeError(f'Missing FireLance SkeletalMesh: {FIRELANCE_MESH}')
fl_skel = fl_sk.skeleton.get_path_name()

seq_idle = u.load_asset(AKM_MW19_IDLE)
if not seq_idle:
    raise RuntimeError(f'Missing idle anim: {AKM_MW19_IDLE}')

sk_akm = u.load_asset(AKM_MESH)
all_bones = akm_info['all_bones']
l_poses = u.AnimationLibrary.get_bone_poses_for_time(seq_idle, all_bones, 0.0, False, sk_akm)
idle_bones = {}
for bn, l_xf in zip(all_bones, l_poses):
    idle_bones[bn] = {
        'l_pos': [l_xf.translation.x, l_xf.translation.y, l_xf.translation.z],
        'l_rot': [l_xf.rotation.x, l_xf.rotation.y, l_xf.rotation.z, l_xf.rotation.w],
        'l_scl': [l_xf.scale3d.x, l_xf.scale3d.y, l_xf.scale3d.z],
    }

out = {
    'akm': akm_info,
    'firelance': {
        'mesh': fl_sk.get_path_name(),
        'skeleton': fl_skel,
        'same_skeleton': fl_skel == akm_info['skeleton'],
    },
    'idle_f0': {
        'anim': seq_idle.get_path_name(),
        'len': float(seq_idle.get_play_length()),
        'bones': idle_bones,
    },
}
out_path = OUT_DIR / 'akm_skel_probe.json'
out_path.write_text(json.dumps(out, indent=2), encoding='utf8')
print(f'PROBE_OK bones={akm_info["num_bones"]} same_skeleton={out["firelance"]["same_skeleton"]} skel={fl_skel} -> {out_path}', flush=True)
