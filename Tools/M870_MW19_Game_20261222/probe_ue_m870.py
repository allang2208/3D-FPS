"""Headless UE 5.8 read-only probe for M870 Tactical (ue_m870) — pure Python stdlib.
Dumps:
1. SK_M870_V7 / SK_M870_V7_Skeleton + SK_Super90_LoaderProps + SK_M870_BareArmsV7 ref poses, sockets, materials.
2. Frame 0 + motion range of every WPN_* bone across A_M870_idle, A_M870_fire, A_M870_cycle,
   A_M870_reload_continuous, A_M870_reload_full, A_M870_loader_normal_7, A_M870_loader_empty_7.
3. Exact local bone offsets of DA_M870_{angled,vertical,canted,prism} WeaponGripProfiles (for FGripPoseLayer refs)."""
from pathlib import Path
import json
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
OUT_DIR = ROOT / 'Work' / 'M870_MW19_Game_20261222'
OUT_DIR.mkdir(parents=True, exist_ok=True)

M870_MESH = '/Game/Weapons/M870/Tactical20261015/SK_M870_V7'
LOADER_PROPS_MESH = '/Game/Weapons/Super90/Speedloader20261007/SK_Super90_LoaderProps'
BARE_ARMS_MESH = '/Game/Weapons/M870/Arms20261016/SK_M870_BareArmsV7'


def dump_skeleton(mesh_path):
    sk = u.load_asset(mesh_path)
    if not sk:
        return None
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
    sockets = [str(sk.get_socket_by_index(k).socket_name) for k in range(sk.num_sockets())]
    actors_sub.destroy_actor(a)
    return {
        'mesh': sk.get_path_name(),
        'skeleton': skel.get_path_name() if skel else None,
        'num_bones': n,
        'all_bones': names,
        'bones': bones,
        'materials': mats,
        'sockets': sockets,
    }


def sample_anim(sk, anim_path, all_bones, parents, sample_times=(0.0,)):
    seq = u.load_asset(anim_path)
    if not seq:
        return None
    dmi = seq.get_editor_property('data_model_interface')
    fr = dmi.get_frame_rate()
    dur = float(seq.get_play_length())
    out = {
        'anim': seq.get_path_name(),
        'len': dur,
        'keys': int(dmi.get_number_of_keys()),
        'fps': float(fr.numerator) / max(1.0, float(fr.denominator)),
        'samples': {},
    }
    for ts in sample_times:
        t_clamped = min(dur, max(0.0, float(ts)))
        l_poses = u.AnimationLibrary.get_bone_poses_for_time(seq, all_bones, t_clamped, False, sk)
        g_poses = []
        for i, l_xf in enumerate(l_poses):
            p = parents[i]
            g_poses.append(l_xf if p < 0 else u.MathLibrary.compose_transforms(l_xf, g_poses[p]))
        s_dict = {}
        for bn, l_xf, g_xf in zip(all_bones, l_poses, g_poses):
            s_dict[bn] = {
                'g_pos': [g_xf.translation.x, g_xf.translation.y, g_xf.translation.z],
                'g_rot': [g_xf.rotation.x, g_xf.rotation.y, g_xf.rotation.z, g_xf.rotation.w],
                'l_pos': [l_xf.translation.x, l_xf.translation.y, l_xf.translation.z],
                'l_rot': [l_xf.rotation.x, l_xf.rotation.y, l_xf.rotation.z, l_xf.rotation.w],
                'l_scl': [l_xf.scale3d.x, l_xf.scale3d.y, l_xf.scale3d.z],
            }
        out['samples'][f'{t_clamped:.4f}'] = s_dict
    return out


def dump_wpn_motion_ranges(sk, anim_path, all_bones, parents):
    seq = u.load_asset(anim_path)
    if not seq:
        return None
    dur = float(seq.get_play_length())
    wpn_bones = [bn for bn in all_bones if bn.startswith('WPN_')]
    n_s = max(2, min(120, round(dur * 30.0) + 1))
    p0 = None
    max_dp = {bn: [0.0, 0.0, 0.0] for bn in wpn_bones}
    min_dp = {bn: [0.0, 0.0, 0.0] for bn in wpn_bones}
    max_ang = {bn: 0.0 for bn in wpn_bones}
    q0_map = {}
    for k in range(n_s):
        t = dur * k / float(n_s - 1)
        poses = u.AnimationLibrary.get_bone_poses_for_time(seq, wpn_bones, t, False, sk)
        if k == 0:
            p0 = {bn: [xf.translation.x, xf.translation.y, xf.translation.z] for bn, xf in zip(wpn_bones, poses)}
            q0_map = {bn: xf.rotation for bn, xf in zip(wpn_bones, poses)}
        for bn, xf in zip(wpn_bones, poses):
            dp = [xf.translation.x - p0[bn][0], xf.translation.y - p0[bn][1], xf.translation.z - p0[bn][2]]
            for c in range(3):
                if dp[c] > max_dp[bn][c]: max_dp[bn][c] = dp[c]
                if dp[c] < min_dp[bn][c]: min_dp[bn][c] = dp[c]
            ang = float(xf.rotation.angular_distance(q0_map[bn])) * 57.2957795
            if ang > max_ang[bn]: max_ang[bn] = ang
    return {
        'dur': dur,
        'wpn_deltas': {
            bn: {
                'min_dp': [round(x, 5) for x in min_dp[bn]],
                'max_dp': [round(x, 5) for x in max_dp[bn]],
                'max_rot_deg': round(max_ang[bn], 2),
            }
            for bn in wpn_bones
        },
    }


def dump_grip_profile(path):
    da = u.load_asset(path)
    if not da:
        return None
    out = {'path': da.get_path_name(), 'entries': []}
    # Inspect UWeaponGripProfile properties reflectively
    try:
        clips = da.get_editor_property('clips')
    except Exception:
        clips = None
    if clips is not None:
        for entry in clips:
            try:
                base = entry.get_editor_property('base')
                bname = base.get_name() if base else 'None'
                if 'idle' not in bname.lower():
                    continue
                tracks = entry.get_editor_property('tracks')
                t_map = {}
                for tr in tracks:
                    bn = str(tr.get_editor_property('bone'))
                    pos = tr.get_editor_property('positions')
                    rot = tr.get_editor_property('rotations')
                    t_map[bn] = {
                        'p0': [pos[0].x, pos[0].y, pos[0].z] if len(pos) else None,
                        'q0': [rot[0].x, rot[0].y, rot[0].z, rot[0].w] if len(rot) else None,
                        'n_pos': len(pos), 'n_rot': len(rot),
                    }
                out['entries'].append({'base': bname, 'tracks': t_map})
            except Exception as e:
                out['error'] = str(e)
    return out


m870_info = dump_skeleton(M870_MESH)
props_info = dump_skeleton(LOADER_PROPS_MESH)
arms_info = dump_skeleton(BARE_ARMS_MESH)

sk = u.load_asset(M870_MESH)
all_b = m870_info['all_bones']
bidx = {bn: i for i, bn in enumerate(all_b)}
pars = [bidx[m870_info['bones'][bn]['parent']] if m870_info['bones'][bn]['parent'] in bidx else -1 for bn in all_b]

anims = {}
for k, ap, ts in [
    ('M870_idle',          '/Game/Weapons/M870/Tactical20261015/Animations/A_M870_idle', [0.0]),
    ('M870_fire',          '/Game/Weapons/M870/Tactical20261015/Animations/A_M870_fire', [0.0, 0.35]),
    ('M870_cycle',         '/Game/Weapons/M870/Tactical20261015/Animations/A_M870_cycle', [0.0, 0.35]),
    ('M870_reload_cont',   '/Game/Weapons/M870/Tactical20261015/Animations/A_M870_reload_continuous', [0.0, 0.73]),
    ('M870_loader_norm_7', '/Game/Weapons/M870/Speedloader20261016/Animations/A_M870_loader_normal_7', [0.0, 1.50, 1.83]),
]:
    anims[k] = sample_anim(sk, ap, all_b, pars, ts)

ranges = {}
for k, ap in [
    ('fire',        '/Game/Weapons/M870/Tactical20261015/Animations/A_M870_fire'),
    ('cycle',       '/Game/Weapons/M870/Tactical20261015/Animations/A_M870_cycle'),
    ('reload_cont', '/Game/Weapons/M870/Tactical20261015/Animations/A_M870_reload_continuous'),
    ('reload_full', '/Game/Weapons/M870/Tactical20261015/Animations/A_M870_reload_full'),
    ('loader_n7',   '/Game/Weapons/M870/Speedloader20261016/Animations/A_M870_loader_normal_7'),
    ('loader_e7',   '/Game/Weapons/M870/Speedloader20261016/Animations/A_M870_loader_empty_7'),
]:
    ranges[k] = dump_wpn_motion_ranges(sk, ap, all_b, pars)

profiles = {}
for fam in ('angled', 'vertical', 'canted', 'prism'):
    profiles[fam] = dump_grip_profile(f'/Game/Weapons/M870/CommonFurniture20261016/Profiles/DA_M870_{fam}')

data = {
    'meshes': {'M870': m870_info, 'LoaderProps': props_info, 'BareArms': arms_info},
    'anims': anims,
    'ranges': ranges,
    'profiles': profiles,
}
out_json = OUT_DIR / 'ue_m870_probe.json'
out_json.write_text(json.dumps(data, indent=2), encoding='utf8')
print(f'M870_PROBE_DONE bones={m870_info["num_bones"]} props_bones={props_info["num_bones"] if props_info else 0} '
      f'skel_match={m870_info["skeleton"] == (props_info["skeleton"] if props_info else None)}', flush=True)
