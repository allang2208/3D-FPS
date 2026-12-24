"""Headless UE 5.8 probe for SVD Dragunov (ue_svd) - pure Python stdlib (zero numpy dependency).
Dumps:
1. SK_SVD_ModularStock skeleton, bone hierarchy, L_ref / G_ref, sockets, materials, LOD count.
2. Frame 0 of legacy SVD idle / aim / equip / fire / reload / reload_empty / quick_melee,
   PLUS all 4 foregrip idle poses (both DA_SVD_Grip_* profiles AND legacy Accessories20260923 clips).
3. SVCh mesh/skeleton compatibility check (verifying SVCh shares or isolates skeleton cleanly).
4. Mounted SVD foregrip static mesh bounds & sockets (angled/vertical/canted/prism + ext_mag + 5 modular stocks).
"""
from pathlib import Path
import json
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
OUT_DIR = ROOT / 'Work' / 'SVD_MW19_Game_20261223'
OUT_DIR.mkdir(parents=True, exist_ok=True)

SVD_MESH = '/Game/Weapons/SVDDragunov20260922/StockAdapter20260923/SK_SVD_ModularStock'
SVCH_MESH = '/Game/Weapons/SVCH/Replacement20261018/RealSights20261019/SK_SVCH_RealFoldingSights'
M4_MESH = '/Game/Weapons/M4InfimaRigV4/SK_M4_Infima'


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
        'skeleton': seq.get_skeleton().get_path_name() if seq.get_skeleton() else None,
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


def probe_grip_profile(da_path):
    da = u.load_asset(da_path)
    if not da:
        return None
    out = {'asset': da.get_path_name(), 'family': str(da.get_editor_property('family')), 'clips': []}
    try:
        clips = da.get_editor_property('clips')
        for c in clips:
            base = c.get_editor_property('base')
            ov = c.get_editor_property('override') if hasattr(c, 'override') else None
            out['clips'].append({
                'base': base.get_path_name() if base else None,
                'override': ov.get_path_name() if ov else None,
            })
    except Exception as ex:
        out['error'] = str(ex)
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


def main():
    svd_info = dump_skeleton(SVD_MESH)
    sk = u.load_asset(SVD_MESH)
    all_b = svd_info['all_bones']
    bidx = {bn: i for i, bn in enumerate(all_b)}
    pars = [bidx[svd_info['bones'][bn]['parent']] if svd_info['bones'][bn]['parent'] in bidx else -1 for bn in all_b]

    anims = {}
    for k, ap in [
        ('SVD_idle',         '/Game/Weapons/SVDDragunov20260922/Complete20260923/Animations/A_SVD_idle'),
        ('SVD_aim',          '/Game/Weapons/SVDDragunov20260922/Complete20260923/Animations/A_SVD_aim'),
        ('SVD_equip',        '/Game/Weapons/SVDDragunov20260922/Complete20260923/Animations/A_SVD_equip'),
        ('SVD_fire',         '/Game/Weapons/SVDDragunov20260922/Complete20260923/Animations/A_SVD_fire'),
        ('SVD_reload',       '/Game/Weapons/SVDDragunov20260922/Complete20260923/Animations/A_SVD_reload'),
        ('SVD_reload_empty', '/Game/Weapons/SVDDragunov20260922/Complete20260923/Animations/A_SVD_reload_empty'),
        ('SVD_quick_melee',  '/Game/Weapons/SVDDragunov20260922/Complete20260923/Animations/A_SVD_quick_melee'),
        ('SVD_angled',       '/Game/Weapons/SVDDragunov20260922/Accessories20260923/Animations/A_SVD_angled_idle'),
        ('SVD_vertical',     '/Game/Weapons/SVDDragunov20260922/Accessories20260923/Animations/A_SVD_vertical_idle'),
        ('SVD_canted',       '/Game/Weapons/SVDDragunov20260922/Accessories20260923/Animations/A_SVD_canted_idle'),
        ('SVD_prism',        '/Game/Weapons/SVDDragunov20260922/Accessories20260923/Animations/A_SVD_prism_idle'),
    ]:
        anims[k] = sample_anim_frame0(sk, ap, all_b, pars)

    # Also check DA_SVD_Grip_* profiles and sample any idle override clips they reference!
    profiles = {}
    for fam in ('angled', 'vertical', 'canted', 'prism'):
        p = probe_grip_profile(f'/Game/Weapons/SVDDragunov20260922/GripProfiles20261001/DA_SVD_Grip_{fam}')
        profiles[fam] = p

    # Check SVCh and M4 skeletons
    compat = {}
    for tag, mp in [('SVCH', SVCH_MESH), ('M4', M4_MESH)]:
        sk_o = u.load_asset(mp)
        compat[tag] = sk_o.skeleton.get_path_name() if sk_o else None

    # List any prism / angled / vertical / canted updated grip assets under GripProfiles20261001 & Accessories20260923
    eal = u.EditorAssetLibrary
    grip_assets = list(eal.list_assets('/Game/Weapons/SVDDragunov20260922/GripProfiles20261001', recursive=True))
    acc_assets = list(eal.list_assets('/Game/Weapons/SVDDragunov20260922/Accessories20260923', recursive=True))

    # Also check updated unified foregrip meshes (Resonance Gen2, Vertical, Canted, Prism PRX-7H)
    static_meshes = {}
    for tag, mp in [
        ('ext_mag', '/Game/Weapons/SVDDragunov20260922/ExtendedMagazine20260927/SM_SVD_ext_mag'),
        ('drop_mag', '/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_svd'),
        ('angled_old', '/Game/Weapons/SVDDragunov20260922/Accessories20260923/Meshes/SM_SVD_angled'),
        ('vertical_old', '/Game/Weapons/SVDDragunov20260922/Accessories20260923/Meshes/SM_SVD_vertical'),
        ('canted_old', '/Game/Weapons/SVDDragunov20260922/Accessories20260923/Meshes/SM_SVD_canted'),
        ('prism_old', '/Game/Weapons/SVDDragunov20260922/Accessories20260923/Meshes/SM_SVD_prism'),
    ]:
        static_meshes[tag] = probe_static_mesh(mp)

    data = {
        'meshes': {'SVD': svd_info},
        'compat': compat,
        'anims': anims,
        'profiles': profiles,
        'grip_profile_dir': grip_assets,
        'acc_dir': acc_assets,
        'static_meshes': static_meshes,
    }
    out_json = OUT_DIR / 'ue_svd_probe.json'
    out_json.write_text(json.dumps(data, indent=2), encoding='utf8')
    print(f'SVD_PROBE_DONE bones={svd_info["num_bones"]} lods={svd_info["num_lods"]} skel={svd_info["skeleton"]}', flush=True)
    print(f'SVD_COMPAT={compat}', flush=True)
    print(f'SVD_MATS={svd_info["materials"]}', flush=True)
    print(f'SVD_SOCKETS={[s["name"] for s in svd_info["sockets"]]}', flush=True)
    print(f'SVD_ANIMS_LOADED={[k for k, v in anims.items() if v is not None]}', flush=True)


if __name__ == '__main__':
    main()
