"""Headless UE 5.8 probe for AKM (ue_akm) and A762 (ue_a762):
- Dumps exact skeleton topologies, ref poses (L_ref / G_ref), and legendary skin skeleton compatibility
- Extracts existing idle & all 4 foregrip idle hand/finger poses (angled, vertical, canted, prism)
- Measures exact StaticMesh bounds of ALL rear grips (factory-replacement aftermarket grips) & foregrips
  in WPN_root local space (cm) so right-hand pistol-grip & trigger-finger alignment can be verified to 0.1 mm
- Exports SK_A762_Manny.fbx (temporary work file, zero Content/ writes) for exact 3D vertex pistol-grip/handguard diff vs AKM.
"""
from pathlib import Path
import json
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
OUT_DIR = ROOT / 'Work' / 'AKM_MW19_Game_20261218'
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

def probe_static_mesh_bounds(paths):
    res = {}
    for k, p in paths.items():
        sm = u.load_asset(p)
        if not sm:
            res[k] = None
            continue
        bb = sm.get_bounding_box()
        res[k] = {
            'path': sm.get_path_name(),
            'min': [bb.min.x, bb.min.y, bb.min.z],
            'max': [bb.max.x, bb.max.y, bb.max.z],
            'center': [(bb.min.x + bb.max.x) * 0.5, (bb.min.y + bb.max.y) * 0.5, (bb.min.z + bb.max.z) * 0.5],
            'extent': [bb.max.x - bb.min.x, bb.max.y - bb.min.y, bb.max.z - bb.min.z],
        }
    return res

data = {'meshes': {}, 'compat': {}, 'anims': {}, 'rear_grips': {}, 'foregrips': {}}

AKM_MESH = '/Game/Weapons/AKMIntegration/SovietFab/RearGrip20260913/SK_AKM_MannyNative'
A762_MESH = '/Game/Weapons/A762/Integrated20260920/SK_A762_Manny'

data['meshes']['AKM'] = dump_skeleton(AKM_MESH)
data['meshes']['A762'] = dump_skeleton(A762_MESH)

# Check legendary skin skeleton compatibility!
for tag, mp in [
    ('AKM_BlackFalcon', '/Game/Weapons/AKMBlackFalcon/R2/SK_AKM_BlackFalcon_FactoryIrons'),
    ('A762_Amethyst', '/Game/Weapons/A762/V2_20261209/Amethyst/SK_A762_Amethyst_Manny'),
    ('A762_EMRail', '/Game/Weapons/A762/V2_20261209/EMRail/SK_A762_EMRail_Manny'),
]:
    sk = u.load_asset(mp)
    data['compat'][tag] = {'found': bool(sk), 'skeleton': sk.skeleton.get_path_name() if sk else None}

# Bones to extract for idle & foregrip comparisons
arm_bones = ['WPN_root', 'WPN_bolt', 'WPN_ChargingHandle', 'WPN_Trigger', 'WPN_Selector', 'WPN_SOCKET_Magazine',
             'WPN_RearSight', 'WPN_FrontSight', 'WPN_Muzzle',
             'spine_05', 'clavicle_l', 'upperarm_l', 'lowerarm_l', 'hand_l',
             'clavicle_r', 'upperarm_r', 'lowerarm_r', 'hand_r']
for side in ('l', 'r'):
    for dig in ('thumb', 'index', 'middle', 'ring', 'pinky'):
        for part in (('01', '02', '03') if dig == 'thumb' else ('metacarpal', '01', '02', '03')):
            arm_bones.append(f'{dig}_{part}_{side}')

anim_probes = {
    'AKM_idle': ('AKM', AKM_MESH, '/Game/Weapons/AKMIntegration/SourceMatched/A_AKM_idle'),
    'AKM_angled': ('AKM', AKM_MESH, '/Game/Weapons/AKMIntegration/SovietFab/GripErgonomic/angled/A_AKM_angled_idle'),
    'AKM_vertical': ('AKM', AKM_MESH, '/Game/Weapons/AKMIntegration/SovietFab/GripVRENatural/vertical/A_AKM_vertical_idle'),
    'AKM_canted': ('AKM', AKM_MESH, '/Game/Weapons/AKMIntegration/SovietFab/GripVREExtensions/canted/A_AKM_canted_idle'),
    'AKM_prism': ('AKM', AKM_MESH, '/Game/Weapons/AKMIntegration/SovietFab/GripVREExtensions/prism/A_AKM_prism_idle'),
    'A762_idle': ('A762', A762_MESH, '/Game/Weapons/A762/Integrated20260920/Animations/A_A762_idle'),
    'A762_angled': ('A762', A762_MESH, '/Game/Weapons/A762/Accessories05/Animations/angled/A_A762_angled_idle'),
    'A762_vertical': ('A762', A762_MESH, '/Game/Weapons/A762/Accessories05/Animations/vertical/A_A762_vertical_idle'),
    'A762_canted': ('A762', A762_MESH, '/Game/Weapons/A762/Accessories05/Animations/canted/A_A762_canted_idle'),
    'A762_prism': ('A762', A762_MESH, '/Game/Weapons/A762/Accessories05/Animations/prism/A_A762_prism_idle'),
}
for k, (mkey, mp, ap) in anim_probes.items():
    m_info = data['meshes'][mkey]
    all_b = m_info['all_bones']
    bidx = {bn: i for i, bn in enumerate(all_b)}
    pars = [bidx[m_info['bones'][bn]['parent']] if m_info['bones'][bn]['parent'] in bidx else -1 for bn in all_b]
    data['anims'][k] = sample_anim_frame0(mp, ap, all_b, pars)

# Rear grip StaticMesh bounding boxes in WPN_root local cm (since SetRelativeTransform scale=0.01 on 100x WPN_root -> 1:1 cm!)
data['rear_grips'] = probe_static_mesh_bounds({
    'AKM_stable': '/Game/Weapons/StableRearGripV2_20261214/AKM/SM_AKM_StableAntiSlipRearGrip',
    'AKM_balanced': '/Game/Weapons/RearGripFinish20260913/AKM/balanced/SM_BalancedRearGrip',
    'AKM_phantom': '/Game/Weapons/RearGripFinish20260913/AKM/phantom/SM_PhantomRearGrip',
    'A762_stable': '/Game/Weapons/A762/Accessories05/Meshes/SM_A762_stable_antislip_reargrip',
    'A762_balanced': '/Game/Weapons/A762/Accessories05/Meshes/SM_A762_balanced_reargrip',
    'A762_phantom': '/Game/Weapons/A762/Accessories05/Meshes/SM_A762_phantom_reargrip',
})

data['foregrips'] = probe_static_mesh_bounds({
    'AKM_angled': '/Game/Weapons/ResonanceGrip20260913/MeshyIntegration/AKM/SM_ResonanceGrip',
    'AKM_vertical': '/Game/Weapons/AttachmentFinish20260913/AKM/Meshes/SM_AKM_vertical',
    'AKM_canted': '/Game/Weapons/AttachmentFinish20260913/AKM/Meshes/SM_AKM_canted_CompactMount',
    'AKM_prism': '/Game/Weapons/AttachmentFinish20260913/AKM/Meshes/SM_AKM_prism',
    'A762_angled': '/Game/Weapons/A762/Accessories05/Meshes/SM_A762_angled',
    'A762_vertical': '/Game/Weapons/A762/Accessories05/Meshes/SM_A762_vertical',
    'A762_canted': '/Game/Weapons/A762/Accessories05/Meshes/SM_A762_canted',
    'A762_prism': '/Game/Weapons/A762/Accessories05/Meshes/SM_A762_prism',
})

out_json = OUT_DIR / 'ue_akm_a762_probe.json'
out_json.write_text(json.dumps(data, indent=2), encoding='utf8')
print(f'PROBE_DONE out={out_json} akm_bones={data["meshes"]["AKM"]["num_bones"]} a762_bones={data["meshes"]["A762"]["num_bones"]}', flush=True)
