"""Headless UE 5.8 probe for M249 (ue_m249) — pure Python stdlib.
Dumps:
1. SK_M249_V7 skeleton, bone hierarchy, ref poses (L_ref / G_ref), materials, sockets, LOD count.
2. Frame 0 of existing A_M249_idle, A_M249_aim, A_M249_equip, A_M249_fire, A_M249_reload, A_M249_reload_empty,
   A_M249_side_reload, A_M249_side_reload_empty, and all 5 foregrip profiles (angled, vertical, canted, prism, base/stability, handguard).
3. StaticMesh metadata (bounds, materials, LODs, Nanite, UV channels) for SM_m249_side_mag_30, SM_m249_side_mag_45, SM_M249_SidePort."""
from pathlib import Path
import json
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
OUT_DIR = ROOT / 'Work' / 'M249_MW19_Game_20261221'
OUT_DIR.mkdir(parents=True, exist_ok=True)

M249_MESH = '/Game/Weapons/M249/SK_M249_V7'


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
        so = sk.get_socket_by_index(k)
        sockets.append({
            'name': str(so.socket_name),
            'bone': str(so.bone_name),
            'loc': [so.relative_location.x, so.relative_location.y, so.relative_location.z],
            'rot': [so.relative_rotation.pitch, so.relative_rotation.yaw, so.relative_rotation.roll],
            'scl': [so.relative_scale.x, so.relative_scale.y, so.relative_scale.z],
        })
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


def dump_grip_profile(sk, prof_path, all_bones, parents):
    prof = u.load_asset(prof_path)
    if not prof:
        return None
    clips = prof.get_editor_property('clips')
    idle_seq = None
    clip_list = []
    for c in clips:
        b = c.get_editor_property('base')
        ov = c.get_editor_property('override_clip') if hasattr(c, 'override_clip') else None
        bname = b.get_path_name() if b else None
        # Inspect properties on FWeaponGripClip
        info = {'base': bname}
        for pn in ('authored', 'override', 'playback', 'clip'):
            try:
                v = c.get_editor_property(pn)
                if v:
                    info[pn] = v.get_path_name()
            except Exception:
                pass
        clip_list.append(info)
        if bname and 'idle' in bname.lower() and 'aim' not in bname.lower():
            for pn in ('authored', 'override', 'clip'):
                try:
                    v = c.get_editor_property(pn)
                    if v:
                        idle_seq = v
                        break
                except Exception:
                    pass
    if idle_seq is None:
        # Check if profile has a direct reference or first clip's authored/layered clip
        for c in clips:
            for pn in ('authored', 'override', 'clip'):
                try:
                    v = c.get_editor_property(pn)
                    if v and 'idle' in v.get_name().lower():
                        idle_seq = v
                        break
                except Exception:
                    pass
    res = {
        'profile': prof.get_path_name(),
        'family': str(prof.get_editor_property('family')),
        'clips_count': len(clips),
        'clips': clip_list[:6],
    }
    if idle_seq:
        res['idle_sample'] = sample_anim_frame0(sk, idle_seq.get_path_name().split('.')[0], all_bones, parents)
    return res


def dump_static_mesh(sm_path):
    sm = u.load_asset(sm_path)
    if not sm:
        return None
    b = sm.get_bounds()
    mats = []
    for m in sm.static_materials:
        mi = m.material_interface
        mats.append({'slot': str(m.material_slot_name), 'mat': mi.get_path_name() if mi else None})
    nanite = None
    try:
        ns = sm.get_editor_property('nanite_settings')
        nanite = bool(ns.enabled)
    except Exception:
        pass
    return {
        'path': sm.get_path_name(),
        'origin': [b.origin.x, b.origin.y, b.origin.z],
        'extent': [b.box_extent.x, b.box_extent.y, b.box_extent.z],
        'num_lods': int(sm.get_num_lods()),
        'num_uvs_lod0': int(u.EditorStaticMeshLibrary.get_num_uv_channels(sm, 0)) if hasattr(u, 'EditorStaticMeshLibrary') else -1,
        'nanite': nanite,
        'materials': mats,
    }


mesh_info = dump_skeleton(M249_MESH)
sk = u.load_asset(M249_MESH)
all_b = mesh_info['all_bones']
bidx = {bn: i for i, bn in enumerate(all_b)}
pars = [bidx[mesh_info['bones'][bn]['parent']] if mesh_info['bones'][bn]['parent'] in bidx else -1 for bn in all_b]

anims = {}
for k, ap in [
    ('M249_idle',              '/Game/Weapons/M249/Animations/A_M249_idle'),
    ('M249_equip',             '/Game/Weapons/M249/Animations/A_M249_equip'),
    ('M249_fire',              '/Game/Weapons/M249/Animations/A_M249_fire'),
    ('M249_reload',            '/Game/Weapons/M249/Animations/A_M249_reload'),
    ('M249_reload_empty',      '/Game/Weapons/M249/Animations/A_M249_reload_empty'),
    ('M249_side_reload',       '/Game/Weapons/M249/SideMagazine20261108/Animations/A_M249_side_reload'),
    ('M249_side_reload_empty', '/Game/Weapons/M249/SideMagazine20261108/Animations/A_M249_side_reload_empty'),
]:
    anims[k] = sample_anim_frame0(sk, ap, all_b, pars)

# Also list all AnimSequence assets under /Game/Weapons/M249 and /Game/Weapons/LMGStabilityGrip20261111
eal = u.EditorAssetLibrary
m249_assets = [str(p) for p in eal.list_assets('/Game/Weapons/M249', recursive=True)]
stab_assets = [str(p) for p in eal.list_assets('/Game/Weapons/LMGStabilityGrip20261111', recursive=True)]

profiles = {}
for fam, pp in [
    ('handguard', '/Game/Weapons/LMGStabilityGrip20261111/DA_M249_Handguard'),
    ('base',      '/Game/Weapons/M249/Bipod/DA_M249_SupportGrip'),
    ('angled',    '/Game/Weapons/M249/CommonParts20261108/Profiles/DA_M249_angled'),
    ('vertical',  '/Game/Weapons/M249/CommonParts20261108/Profiles/DA_M249_vertical'),
    ('canted',    '/Game/Weapons/M249/CommonParts20261108/Profiles/DA_M249_canted'),
    ('prism',     '/Game/Weapons/M249/CommonParts20261108/Profiles/DA_M249_prism'),
]:
    profiles[fam] = dump_grip_profile(sk, pp, all_b, pars)

# Also inspect UWeaponGripProfile exact idle grip poses by sampling every animation matching grip family name
grip_anims = {}
for p in m249_assets + stab_assets:
    lo = p.lower()
    if 'idle' in lo and ('angled' in lo or 'vertical' in lo or 'canted' in lo or 'prism' in lo or 'stability' in lo or 'support' in lo or 'handguard' in lo):
        clean = p.split('.')[0]
        obj = u.load_asset(clean)
        if isinstance(obj, u.AnimSequence):
            grip_anims[clean] = sample_anim_frame0(sk, clean, all_b, pars)

static_meshes = {}
for k, sp in [
    ('SM_m249_side_mag_30', '/Game/Weapons/M249/SideMagazine20261108/Meshes/SM_m249_side_mag_30'),
    ('SM_m249_side_mag_45', '/Game/Weapons/M249/SideMagazine20261108/Meshes/SM_m249_side_mag_45'),
    ('SM_M249_SidePort',    '/Game/Weapons/M249/SideMagazine20261108/Meshes/SM_M249_SidePort'),
]:
    static_meshes[k] = dump_static_mesh(sp)

data = {
    'mesh': mesh_info,
    'anims': anims,
    'profiles': profiles,
    'grip_anims': grip_anims,
    'static_meshes': static_meshes,
    'm249_assets': m249_assets,
    'stab_assets': stab_assets,
}
out_json = OUT_DIR / 'ue_m249_probe.json'
out_json.write_text(json.dumps(data, indent=2), encoding='utf8')
print(f'M249_PROBE_DONE bones={mesh_info["num_bones"]} grip_anims={len(grip_anims)} static_meshes={len(static_meshes)}', flush=True)
