"""Headless UE 5.8 probe for SVCh (ue_svch) - pure Python stdlib (zero numpy dependency).
Dumps:
1. SK_SVCH_RealFoldingSights skeleton, bone hierarchy, L_ref / G_ref, sockets, materials, LOD count.
2. Frame 0 of current SVCh idle (DA_SVCH_ElbowFitGrip override or A_SVD_idle), plus ALL 4 SVCh
   foregrip profiles (DA_SVCH_Grip_{angled,vertical,canted,prism}) and their exact idle override clips!
3. Exact bounds of SM_SVCH_Magazine10, SM_SVCH_Magazine20, drop mag, and all SVCh modular stocks.
4. Verification of existing /Game/Weapons/SVCH/Audio/S_SVCH_Fire_01..04 (to keep project gunfire sounds!).
"""
from pathlib import Path
import json
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
OUT_DIR = ROOT / 'Work' / 'SVCH_MW19_Game_20261223'
OUT_DIR.mkdir(parents=True, exist_ok=True)

SVCH_MESH = '/Game/Weapons/SVCH/Replacement20261018/RealSights20261019/SK_SVCH_RealFoldingSights'
SVD_MESH = '/Game/Weapons/SVDDragunov20260922/StockAdapter20260923/SK_SVD_ModularStock'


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
    out = {'asset': da.get_path_name(), 'clips': []}
    for pname in ('family', 'Clips', 'clips', 'Overrides', 'overrides', 'ClipOverrides', 'Entries'):
        try:
            val = da.get_editor_property(pname)
            if pname == 'family':
                out['family'] = str(val)
            elif val is not None:
                for item in val:
                    rec = {}
                    for k in ('base', 'Base', 'BaseAnimation', 'override', 'Override', 'OverrideAnimation', 'Clip', 'clip'):
                        try:
                            v = item.get_editor_property(k)
                            if v is not None:
                                rec[k] = v.get_path_name() if hasattr(v, 'get_path_name') else str(v)
                        except Exception:
                            pass
                    if rec:
                        out['clips'].append(rec)
        except Exception:
            pass
    # Fallback: inspect asset export text for clip references
    try:
        deps = u.EditorAssetLibrary.find_package_referencers_for_asset(da_path)
    except Exception:
        deps = []
    # Also try AssetRegistry dependencies!
    try:
        ar = u.AssetRegistryHelpers.get_asset_registry()
        pkg = da_path.split('.')[0]
        opts = u.AssetRegistryDependencyOptions()
        d_pkgs = ar.get_dependencies(pkg, opts)
        out['dependencies'] = [str(x) for x in d_pkgs]
    except Exception as ex:
        out['dep_err'] = str(ex)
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
    svch_info = dump_skeleton(SVCH_MESH)
    sk = u.load_asset(SVCH_MESH)
    all_b = svch_info['all_bones']
    bidx = {bn: i for i, bn in enumerate(all_b)}
    pars = [bidx[svch_info['bones'][bn]['parent']] if svch_info['bones'][bn]['parent'] in bidx else -1 for bn in all_b]

    profiles = {}
    profiles['base_elbowfit'] = probe_grip_profile('/Game/Weapons/SVCH/Replacement20261018/SightsR2/ElbowFit/DA_SVCH_ElbowFitGrip')
    for fam in ('angled', 'vertical', 'canted', 'prism'):
        profiles[fam] = probe_grip_profile(f'/Game/Weapons/SVCH/Replacement20261018/ForegripFit20261019/DA_SVCH_Grip_{fam}')

    # Sample legacy idle + any idle clip referenced in each profile's dependencies!
    anims = {
        'SVD_idle': sample_anim_frame0(sk, '/Game/Weapons/SVDDragunov20260922/Complete20260923/Animations/A_SVD_idle', all_b, pars),
    }
    for key, pdata in profiles.items():
        if not pdata:
            continue
        for dep in pdata.get('dependencies', []):
            if 'idle' in dep.lower() and ('/Game/Weapons/' in dep):
                anims[f'SVCH_{key}_idle'] = sample_anim_frame0(sk, dep, all_b, pars)
                break

    # Check SVCh fire sounds & any existing drop mag / mag / stock meshes
    eal = u.EditorAssetLibrary
    fire_sounds = []
    for i in range(1, 5):
        sp = f'/Game/Weapons/SVCH/Audio/S_SVCH_Fire_{i:02d}'
        sw = u.load_asset(sp)
        if sw:
            fire_sounds.append({
                'path': sw.get_path_name(),
                'duration': float(sw.get_editor_property('duration')),
                'sr': int(sw.get_editor_property('sample_rate')),
                'ch': int(sw.get_editor_property('num_channels')),
            })

    static_meshes = {}
    for tag, mp in [
        ('mag10', '/Game/Weapons/SVCH/Replacement20261018/MagazineSeat20261019/SM_SVCH_Magazine10'),
        ('mag20', '/Game/Weapons/SVCH/Replacement20261018/MagazineSeat20261019/SM_SVCH_Magazine20'),
        ('drop_mag', '/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_svch'),
    ]:
        static_meshes[tag] = probe_static_mesh(mp)

    # List any SVCH assets under DroppedMagazines or Foregrips or Stocks
    extra_svch = []
    for root in ('/Game/Weapons/DroppedMagazines_20261218', '/Game/Weapons/SVCH', '/Game/Weapons/ModularAttachments'):
        if eal.does_directory_exist(root):
            for a in eal.list_assets(root, recursive=True):
                if 'svch' in a.lower():
                    extra_svch.append(a)

    data = {
        'meshes': {'SVCH': svch_info},
        'svd_skeleton': u.load_asset(SVD_MESH).skeleton.get_path_name(),
        'anims': anims,
        'profiles': profiles,
        'fire_sounds': fire_sounds,
        'static_meshes': static_meshes,
        'extra_svch_assets': extra_svch[:100],
    }
    out_json = OUT_DIR / 'ue_svch_probe.json'
    out_json.write_text(json.dumps(data, indent=2), encoding='utf8')
    print(f'SVCH_PROBE_DONE bones={svch_info["num_bones"]} lods={svch_info["num_lods"]} skel={svch_info["skeleton"]}', flush=True)
    print(f'SVCH_MATS={svch_info["materials"]}', flush=True)
    print(f'SVCH_ANIMS_LOADED={[k for k, v in anims.items() if v is not None]}', flush=True)
    print(f'SVCH_FIRE_SOUNDS={len(fire_sounds)}', flush=True)
    print(f'SVCH_STATIC_MESHES={[k for k, v in static_meshes.items() if v is not None]}', flush=True)


if __name__ == '__main__':
    main()
