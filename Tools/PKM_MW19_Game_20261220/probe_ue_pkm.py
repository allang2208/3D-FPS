"""Headless UE 5.8 probe for PKM (ue_pkm_lowpoly) — pure Python stdlib (zero numpy dependency).
Dumps:
1. SK_PKM_Manny_Modular / SK_PKM_Manny_Skeleton ref poses (L_ref / G_ref), sockets, materials, PKM_CarryHandle.
2. Frame 0 of existing idle / aim / equip / fire / reload / reload_empty / 4 foregrip idles.
3. Full 60 Hz local TRS trajectories of existing A_PKM_reload & A_PKM_reload_empty into existing_reloads.bin."""
from array import array
from pathlib import Path
import json
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
OUT_DIR = ROOT / 'Work' / 'PKM_MW19_Game_20261220'
OUT_DIR.mkdir(parents=True, exist_ok=True)

PKM_MESH = '/Game/Weapons/PKMLowpoly20260922/Accessories14/SK_PKM_Manny_Modular'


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


def sample_anim_frame0(sk, anim_path, all_bones, parents):
    seq = u.load_asset(anim_path)
    if not seq:
        return None
    l_poses = u.AnimationLibrary.get_bone_poses_for_time(seq, all_bones, 0.0, False, sk)
    g_poses = []
    for i, l_xf in enumerate(l_poses):
        p = parents[i]
        g_poses.append(l_xf if p < 0 else u.MathLibrary.compose_transforms(l_xf, g_poses[p]))
    dmi = seq.get_editor_property('data_model_interface')
    fr = dmi.get_frame_rate()
    out = {
        'anim': seq.get_path_name(),
        'len': float(seq.get_play_length()),
        'keys': int(dmi.get_number_of_keys()),
        'fps': float(fr.numerator) / max(1.0, float(fr.denominator)),
        'bones': {},
    }
    for bn, l_xf, g_xf in zip(all_bones, l_poses, g_poses):
        out['bones'][bn] = {
            'g_pos': [g_xf.translation.x, g_xf.translation.y, g_xf.translation.z],
            'g_rot': [g_xf.rotation.x, g_xf.rotation.y, g_xf.rotation.z, g_xf.rotation.w],
            'l_pos': [l_xf.translation.x, l_xf.translation.y, l_xf.translation.z],
            'l_rot': [l_xf.rotation.x, l_xf.rotation.y, l_xf.rotation.z, l_xf.rotation.w],
            'l_scl': [l_xf.scale3d.x, l_xf.scale3d.y, l_xf.scale3d.z],
        }
    return out


def dump_anim_full_bin(sk, anim_path, all_bones, out_bin: Path, fps=60):
    seq = u.load_asset(anim_path)
    if not seq:
        raise RuntimeError(f'Missing anim: {anim_path}')
    dur = float(seq.get_play_length())
    dmi = seq.get_editor_property('data_model_interface')
    fr = dmi.get_frame_rate()
    src_fps = float(fr.numerator) / max(1.0, float(fr.denominator))
    n_keys = max(2, round(dur * fps) + 1)
    B = len(all_bones)
    buf = array('f')
    # Packed per key, per bone: 10 floats (px,py,pz, qx,qy,qz,qw, sx,sy,sz)
    for k in range(n_keys):
        t = min(dur, k / float(fps))
        poses = u.AnimationLibrary.get_bone_poses_for_time(seq, all_bones, t, False, sk)
        for xf in poses:
            buf.extend((
                xf.translation.x, xf.translation.y, xf.translation.z,
                xf.rotation.x, xf.rotation.y, xf.rotation.z, xf.rotation.w,
                xf.scale3d.x, xf.scale3d.y, xf.scale3d.z,
            ))
    out_bin.write_bytes(buf.tobytes())
    return dict(dur=dur, src_fps=src_fps, src_keys=int(dmi.get_number_of_keys()),
                n_keys=n_keys, num_bones=B, bin_file=out_bin.name)


mesh_info = dump_skeleton(PKM_MESH)
sk = u.load_asset(PKM_MESH)
all_b = mesh_info['all_bones']
bidx = {bn: i for i, bn in enumerate(all_b)}
pars = [bidx[mesh_info['bones'][bn]['parent']] if mesh_info['bones'][bn]['parent'] in bidx else -1 for bn in all_b]

anims = {}
for k, ap in [
    ('PKM_idle',         '/Game/Weapons/PKMLowpoly20260922/Animations/A_PKM_idle'),
    ('PKM_aim',          '/Game/Weapons/PKMLowpoly20260922/Animations/A_PKM_aim'),
    ('PKM_equip',        '/Game/Weapons/PKMLowpoly20260922/Animations/A_PKM_equip'),
    ('PKM_fire',         '/Game/Weapons/PKMLowpoly20260922/Animations/A_PKM_fire'),
    ('PKM_reload',       '/Game/Weapons/PKMLowpoly20260922/Animations/A_PKM_reload'),
    ('PKM_reload_empty', '/Game/Weapons/PKMLowpoly20260922/Animations/A_PKM_reload_empty'),
    ('PKM_angled',       '/Game/Weapons/PKMLowpoly20260922/Accessories14/Animations/angled/A_PKM_angled_idle'),
    ('PKM_vertical',     '/Game/Weapons/PKMLowpoly20260922/Accessories14/Animations/vertical/A_PKM_vertical_idle'),
    ('PKM_canted',       '/Game/Weapons/PKMLowpoly20260922/Accessories14/Animations/canted/A_PKM_canted_idle'),
    ('PKM_prism',        '/Game/Weapons/PKMLowpoly20260922/Accessories14/Animations/prism/A_PKM_prism_idle'),
]:
    anims[k] = sample_anim_frame0(sk, ap, all_b, pars)

rel_tac = dump_anim_full_bin(sk, '/Game/Weapons/PKMLowpoly20260922/Animations/A_PKM_reload', all_b, OUT_DIR / 'existing_reload_tac.f32', fps=60)
rel_emp = dump_anim_full_bin(sk, '/Game/Weapons/PKMLowpoly20260922/Animations/A_PKM_reload_empty', all_b, OUT_DIR / 'existing_reload_emp.f32', fps=60)

sk_base = u.load_asset('/Game/Weapons/PKMLowpoly20260922/SK_PKM_Manny')
compat = {'SK_PKM_Manny': sk_base.skeleton.get_path_name() if sk_base else None}

data = {
    'meshes': {'PKM': mesh_info},
    'compat': compat,
    'anims': anims,
    'reload_meta': {'tactical': rel_tac, 'empty': rel_emp},
}
out_json = OUT_DIR / 'ue_pkm_probe.json'
out_json.write_text(json.dumps(data, indent=2), encoding='utf8')
print(f'PKM_PROBE_DONE bones={mesh_info["num_bones"]} has_CH={"PKM_CarryHandle" in bidx} '
      f'tac={rel_tac["dur"]:.3f}s({rel_tac["src_keys"]}f@{rel_tac["src_fps"]:.0f}Hz) '
      f'emp={rel_emp["dur"]:.3f}s({rel_emp["src_keys"]}f@{rel_emp["src_fps"]:.0f}Hz)', flush=True)
