"""Headless UE 5.8 probe for M24 (ue_m24) - pure Python stdlib (zero numpy dependency).
Dumps:
1. SK_M24_MotionV9 skeleton, bone hierarchy, L_ref / G_ref, sockets, materials, LOD count.
2. Frame 0 of current M24 idle, aim, fire, reload, reload_empty, equip_ready, plus DA_M24_SupportGrip,
   DA_M24_Mag10, DA_M24_Bipod.
3. Exact bounds of M24 10-rd magazine, drop mag, suppressor, cheekrest, CarbonSpine stock, scope, palma iron.
4. Verification of existing /Game/Weapons/M24/FireAudio20261104/S_M24_Fire & S_M24_Suppressed_Warm.
"""
from pathlib import Path
import json
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
OUT_DIR = ROOT / 'Work' / 'M24_MW19_Game_20261223'
OUT_DIR.mkdir(parents=True, exist_ok=True)

M24_MESH = '/Game/Weapons/M24/MotionMagazine20261027/SK_M24_MotionV9'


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
    mats = [str(m.material_slot_name) for m in sk.materials]
    sockets = []
    for k in range(sk.num_sockets()):
        sock = sk.get_socket_by_index(k)
        sockets.append({
            'name': str(sock.socket_name),
            'bone': str(sock.bone_name),
            'loc': [sock.relative_location.x, sock.relative_location.y, sock.relative_location.z],
            'rot': [sock.relative_rotation.pitch, sock.relative_rotation.yaw, sock.relative_rotation.roll],
            'scl': [sock.relative_scale.x, sock.relative_scale.y, sock.relative_scale.z],
        })
    num_lods = int(sk.get_num_lods()) if hasattr(sk, 'get_num_lods') else -1
    actors_sub.destroy_actor(a)
    return {
        'mesh': sk.get_path_name(),
        'skeleton': skel.get_path_name(),
        'num_bones': n,
        'num_lods': num_lods,
        'all_bones': names,
        'bones': bones,
        'materials': mats,
        'sockets': sockets,
    }


def sample_anim_frames(sk, anim_path, all_bones, parents, sample_times=(0.0,)):
    seq = u.load_asset(anim_path)
    if not seq:
        return None
    dmi = seq.get_editor_property('data_model_interface')
    fr = dmi.get_frame_rate()
    play_len = float(seq.get_play_length())
    out = {
        'anim': seq.get_path_name(),
        'skeleton': seq.get_skeleton().get_path_name() if seq.get_skeleton() else None,
        'len': play_len,
        'keys': int(dmi.get_number_of_keys()),
        'fps': float(fr.numerator) / max(1.0, float(fr.denominator)),
        'frames': {},
    }
    for ts in sample_times:
        tq = min(max(0.0, float(ts)), play_len)
        l_poses = u.AnimationLibrary.get_bone_poses_for_time(seq, all_bones, tq, False, sk)
        g_poses = []
        for i, l_xf in enumerate(l_poses):
            p = parents[i]
            g_poses.append(l_xf if p < 0 else u.MathLibrary.compose_transforms(l_xf, g_poses[p]))
        fdict = {}
        for bn, l_xf, g_xf in zip(all_bones, l_poses, g_poses):
            fdict[bn] = {
                'g_pos': [g_xf.translation.x, g_xf.translation.y, g_xf.translation.z],
                'g_rot': [g_xf.rotation.x, g_xf.rotation.y, g_xf.rotation.z, g_xf.rotation.w],
                'l_pos': [l_xf.translation.x, l_xf.translation.y, l_xf.translation.z],
                'l_rot': [l_xf.rotation.x, l_xf.rotation.y, l_xf.rotation.z, l_xf.rotation.w],
                'l_scl': [l_xf.scale3d.x, l_xf.scale3d.y, l_xf.scale3d.z],
            }
        out['frames'][f'{tq:.4f}'] = fdict
    out['bones'] = out['frames'][f'{min(max(0.0, float(sample_times[0])), play_len):.4f}']
    return out


def probe_static_mesh(sm_path):
    sm = u.load_asset(sm_path)
    if not sm:
        return None
    b = sm.get_bounds()
    o = b.origin
    e = b.box_extent
    return {
        'asset': sm.get_path_name(),
        'origin': [o.x, o.y, o.z],
        'extent': [e.x, e.y, e.z],
        'min': [o.x - e.x, o.y - e.y, o.z - e.z],
        'max': [o.x + e.x, o.y + e.y, o.z + e.z],
    }


def probe_sound(sp):
    sw = u.load_asset(sp)
    if not sw:
        return None
    return {
        'path': sw.get_path_name(),
        'duration': float(sw.get_editor_property('duration')),
        'sr': int(sw.get_editor_property('sample_rate')),
        'ch': int(sw.get_editor_property('num_channels')),
    }


def main():
    m24_info = dump_skeleton(M24_MESH)
    sk = u.load_asset(M24_MESH)
    all_b = m24_info['all_bones']
    bidx = {bn: i for i, bn in enumerate(all_b)}
    pars = [bidx[m24_info['bones'][bn]['parent']] if m24_info['bones'][bn]['parent'] in bidx else -1 for bn in all_b]

    anims = {
        'M24_idle': sample_anim_frames(sk, '/Game/Weapons/M24/Hold20261027/Animations/A_M24_idle', all_b, pars, (0.0,)),
        'M24_aim': sample_anim_frames(sk, '/Game/Weapons/M24/Hold20261027/Animations/A_M24_aim', all_b, pars, (0.0,)),
        'M24_fire': sample_anim_frames(sk, '/Game/Weapons/M24/MotionMagazine20261027/Animations/A_M24_fire', all_b, pars, (0.0, 25.0 / 30.0, 30.0 / 30.0, 40.0 / 30.0)),
        'M24_reload': sample_anim_frames(sk, '/Game/Weapons/M24/MotionMagazine20261027/Animations/A_M24_reload', all_b, pars, (0.0, 21.0 / 30.0, 40.0 / 30.0)),
        'M24_equip_ready': sample_anim_frames(sk, '/Game/Weapons/M24/EquipConditional20261104/A_M24_equip_ready', all_b, pars, (0.0,)),
    }

    sounds = {
        'S_M24_Fire': probe_sound('/Game/Weapons/M24/FireAudio20261104/S_M24_Fire'),
        'S_M24_Suppressed_Warm': probe_sound('/Game/Weapons/M24/FireAudio20261104/S_M24_Suppressed_Warm'),
    }

    eal = u.EditorAssetLibrary
    m24_assets = []
    for root in ('/Game/Weapons/M24', '/Game/Weapons/DroppedMagazines_20261218'):
        if eal.does_directory_exist(root):
            for a in eal.list_assets(root, recursive=True):
                if 'm24' in a.lower():
                    m24_assets.append(a)

    static_meshes = {}
    for a in m24_assets:
        pkg = a.split('.')[0]
        bn = pkg.rsplit('/', 1)[-1]
        if bn.startswith('SM_'):
            static_meshes[bn] = probe_static_mesh(pkg)

    data = {
        'meshes': {'M24': m24_info},
        'anims': anims,
        'sounds': sounds,
        'static_meshes': static_meshes,
        'm24_assets': m24_assets,
    }
    out_json = OUT_DIR / 'ue_m24_probe.json'
    out_json.write_text(json.dumps(data, indent=2), encoding='utf8')
    wpn_bones = [b for b in all_b if 'wpn' in b.lower() or 'bolt' in b.lower() or 'mag' in b.lower() or 'inter' in b.lower() or 'trig' in b.lower() or 'ik_' in b.lower()]
    print(f'M24_PROBE_DONE bones={m24_info["num_bones"]} lods={m24_info["num_lods"]} skel={m24_info["skeleton"]}', flush=True)
    print(f'M24_WPN_BONES={wpn_bones}', flush=True)
    print(f'M24_MATS={m24_info["materials"]}', flush=True)
    print(f'M24_ANIMS={[k for k, v in anims.items() if v is not None]}', flush=True)
    print(f'M24_SOUNDS={sounds}', flush=True)
    print(f'M24_SM_COUNT={len(static_meshes)}', flush=True)


if __name__ == '__main__':
    main()
