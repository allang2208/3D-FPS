
import unreal as u, json, math
from pathlib import Path

WORK = Path(r"d:\FPS3D\FPSGAME\Work\DroppedMagazines_20261218")
FBX_DIR = WORK / "ExportFBX"
FBX_DIR.mkdir(parents=True, exist_ok=True)

# Every detachable-magazine firearm that has a skinned factory magazine/box needing a clean bone-local StaticMesh
SPECS = [
    ('m4a1',          '/Game/Weapons/M4HK416Replica/SK_M4_FoldingSights_HK416',                         'WPN_SOCKET_Magazine', ['Magazine_Light_001']),
    ('hk416',         '/Game/Weapons/HK416/Reworked20260930/SK_HK416_Manny',                            'WPN_SOCKET_Magazine', ['M_HK416_Mag_Silencer_Magazine']),
    ('qbz191',        '/Game/Weapons/QBZ191/RearGrip20260913/SK_QBZ191_Manny',                          'WPN_SOCKET_Magazine', ['M_QBZ191_Wear_Magazine']),
    ('akm',           '/Game/Weapons/AKMIntegration/SovietFab/RearGrip20260913/SK_AKM_MannyNative',     'WPN_SOCKET_Magazine', ['M_AKM_Soviet_Magazine']),
    ('a762',          '/Game/Weapons/A762/Integrated20260920/SK_A762_Manny',                            'WPN_SOCKET_Magazine', ['M_A762_Magazine']),
    ('m16a2',         '/Game/Weapons/M16A2/Gameplay20260919/SK_M16_Manny',                              'WPN_SOCKET_Magazine', ['M_M16_Magazine']),
    ('ash12',         '/Game/Weapons/ASH12/Surface20260919/SK_ASH12_Surface',                           'WPN_SOCKET_Magazine', ['M_ASH12_Magazine', 'M_ASH12_Magazine_Base']),
    ('svd',           '/Game/Weapons/SVDDragunov20260922/StockAdapter20260923/SK_SVD_ModularStock',      'WPN_SOCKET_Magazine', None),
    ('m24',           '/Game/Weapons/M24/MotionMagazine20261027/SK_M24_MotionV9',                       'WPN_SOCKET_Magazine', ['M24_Magazine5']),
    ('saiga12k',      '/Game/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny',                        'WPN_SOCKET_Magazine', ['M_AKM_Soviet_Magazine', 'Saiga12K_Magazine', 'Saiga12K_ShellBrass', 'Saiga12K_ShellPlastic']),
    ('pkm',           '/Game/Weapons/PKMLowpoly20260922/Accessories14/SK_PKM_Manny_Modular',            'PKM_Box',             ['PKM_QBZ_Body__OldBox']),
    ('m249',          '/Game/Weapons/M249/SK_M249_V7',                                                  'PKM_Box',             ['M249_Surface__OldBox']),
    ('lmg201',        '/Game/Weapons/LMG201/Cover10/SK_LMG201_Cover10',                                 'WPN_SOCKET_Magazine', ['M_LMG201_Magazine', 'M_LMG201_MagazineInside', 'M_LMG201_Magazine_F50']),
    ('lmg201_cloth',  '/Game/Weapons/LMG201/Cover10/SK_LMG201_Cover10',                                 'LMG201_Box',          ['M_LMG201_Cloth33__OldBox_Cloth', 'M_LMG201_Cloth33__OldBox_C45Mount']),
    ('m1911',         '/Game/Weapons/PistolFamily/R3/M1911/Single/SK_N9_Manny',                         'WPN_SOCKET_Magazine', ['M_N9_Magazine']),
    ('pit_viper2011', '/Game/Weapons/PitViper2011/Integrated20261002/Single/SK_PitViper2011_Manny',     'WPN_SOCKET_Magazine', ['M_PitViper2011_Magazine_polymer', 'M_PitViper2011_Magazine_stell']),
    ('g18',           '/Game/Weapons/G18/X13_R2_20261218/Single/SK_G18_Manny',                          'WPN_SOCKET_Magazine', ['M_G18_Magazine']),
    ('desert_eagle',  '/Game/Weapons/DesertEagle/R13/Single/SK_DE50_Manny',                             'WPN_SOCKET_Magazine', ['M_DE50_Magazine']),
]

actors = u.get_editor_subsystem(u.EditorActorSubsystem)
meta = {}
exported_meshes = {}

for key, sk_path, bone_name, slots in SPECS:
    sk = u.load_asset(sk_path)
    if not sk:
        meta[key] = {'error': f'Missing {sk_path}'}
        continue
    a = actors.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0,0,0), u.Rotator(), transient=True)
    comp = a.skeletal_mesh_component
    comp.set_skeletal_mesh_asset(sk)
    all_mats = [(str(m.material_slot_name), m.material_interface.get_path_name() if m.material_interface else None) for m in sk.materials]
    if slots is None:
        slots = [nm for nm, _ in all_mats if 'mag' in nm.lower() and 'release' not in nm.lower() and 'reserve' not in nm.lower()]
    slot_mat_paths = {nm: mp for nm, mp in all_mats if nm in slots}
    b_xf = comp.get_socket_transform(bone_name, u.RelativeTransformSpace.RTS_COMPONENT)
    w_xf = comp.get_socket_transform('WPN_root', u.RelativeTransformSpace.RTS_COMPONENT)
    # Also check M24 WPN_Magazine vs WPN_SOCKET_Magazine
    extra_bones = {}
    if key == 'm24':
        m_xf = comp.get_socket_transform('WPN_Magazine', u.RelativeTransformSpace.RTS_COMPONENT)
        extra_bones['WPN_Magazine'] = {
            'pos': [m_xf.translation.x, m_xf.translation.y, m_xf.translation.z],
            'quat': [m_xf.rotation.x, m_xf.rotation.y, m_xf.rotation.z, m_xf.rotation.w],
            'scl': [m_xf.scale3d.x, m_xf.scale3d.y, m_xf.scale3d.z],
        }
    actors.destroy_actor(a)

    # Export SkeletalMesh to temp FBX once per unique sk_path
    if sk_path not in exported_meshes:
        fbx_path = str(FBX_DIR / f'{key}.fbx')
        task = u.AssetExportTask()
        task.object = sk
        task.filename = fbx_path
        task.automated = True
        task.prompt = False
        task.replace_identical = True
        opts = u.FbxExportOption()
        opts.fbx_export_compatibility = u.FbxExportCompatibility.FBX_2013
        opts.ascii = False
        opts.level_of_detail = False
        opts.collision = False
        opts.export_morph_targets = False
        task.options = opts
        ok = u.Exporter.run_asset_export_task(task)
        exported_meshes[sk_path] = fbx_path if ok else None

    meta[key] = {
        'sk_path': sk_path,
        'fbx': exported_meshes[sk_path],
        'bone': bone_name,
        'slots': slots,
        'slot_materials': slot_mat_paths,
        'all_mats': [nm for nm, _ in all_mats],
        'bone_ref': {
            'pos': [b_xf.translation.x, b_xf.translation.y, b_xf.translation.z],
            'quat': [b_xf.rotation.x, b_xf.rotation.y, b_xf.rotation.z, b_xf.rotation.w],
            'scl': [b_xf.scale3d.x, b_xf.scale3d.y, b_xf.scale3d.z],
        },
        'wpn_ref': {
            'pos': [w_xf.translation.x, w_xf.translation.y, w_xf.translation.z],
            'quat': [w_xf.rotation.x, w_xf.rotation.y, w_xf.rotation.z, w_xf.rotation.w],
            'scl': [w_xf.scale3d.x, w_xf.scale3d.y, w_xf.scale3d.z],
        },
        'extra_bones': extra_bones,
    }

# Also probe reload mag bone trajectories for key non-MW19 weapons so release times are exact!
RELOAD_PROBES = [
    ('m4a1_rel',     '/Game/Weapons/M4HK416Replica/SK_M4_FoldingSights_HK416', '/Game/Weapons/M4A1_MW19_R8/M4A1/Animations/A_M4A1_MW19_reload', 'WPN_SOCKET_Magazine'),
    ('m4a1_emp',     '/Game/Weapons/M4HK416Replica/SK_M4_FoldingSights_HK416', '/Game/Weapons/M4A1_MW19_R8/M4A1/Animations/A_M4A1_MW19_reload_empty', 'WPN_SOCKET_Magazine'),
    ('m16_rel',      '/Game/Weapons/M16A2/Gameplay20260919/SK_M16_Manny', '/Game/Weapons/M16A2/Gameplay20260919/Animations/A_M16_reload', 'WPN_SOCKET_Magazine'),
    ('m16_emp',      '/Game/Weapons/M16A2/Gameplay20260919/SK_M16_Manny', '/Game/Weapons/M16A2/Gameplay20260919/Animations/A_M16_reload_empty', 'WPN_SOCKET_Magazine'),
    ('ash12_rel',    '/Game/Weapons/ASH12/Surface20260919/SK_ASH12_Surface', '/Game/Weapons/ASH12/Oden_R1/OT/A_ASH12_OT_reload', 'WPN_SOCKET_Magazine'),
    ('ash12_emp',    '/Game/Weapons/ASH12/Surface20260919/SK_ASH12_Surface', '/Game/Weapons/ASH12/Oden_R1/OT/A_ASH12_OT_reload_empty', 'WPN_SOCKET_Magazine'),
    ('svd_rel',      '/Game/Weapons/SVDDragunov20260922/StockAdapter20260923/SK_SVD_ModularStock', '/Game/Weapons/SVDDragunov20260922/Animations/A_SVD_reload', 'WPN_SOCKET_Magazine'),
    ('svd_emp',      '/Game/Weapons/SVDDragunov20260922/StockAdapter20260923/SK_SVD_ModularStock', '/Game/Weapons/SVDDragunov20260922/Animations/A_SVD_reload_empty', 'WPN_SOCKET_Magazine'),
    ('m24_rel',      '/Game/Weapons/M24/MotionMagazine20261027/SK_M24_MotionV9', '/Game/Weapons/M24/MotionMagazine20261027/A_M24_reload', 'WPN_SOCKET_Magazine'),
    ('m24_rel_b2',   '/Game/Weapons/M24/MotionMagazine20261027/SK_M24_MotionV9', '/Game/Weapons/M24/MotionMagazine20261027/A_M24_reload', 'WPN_Magazine'),
    ('saiga_rel',    '/Game/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny', '/Game/Weapons/AKMIntegration/SourceMatched/A_AKM_reload', 'WPN_SOCKET_Magazine'),
    ('lmg201_rel',   '/Game/Weapons/LMG201/Cover10/SK_LMG201_Cover10', '/Game/Weapons/LMG201/Magazine24/Animations/base/A_LMG201_base_reload', 'WPN_SOCKET_Magazine'),
]
rel_info = {}
for tag, skp, ap, bn in RELOAD_PROBES:
    sk = u.load_asset(skp)
    seq = u.load_asset(ap)
    if not sk or not seq:
        rel_info[tag] = {'missing': True, 'anim': ap}
        continue
    L = float(seq.get_play_length())
    p0 = u.AnimationLibrary.get_bone_poses_for_time(seq, [bn], 0.0, False, sk)[0].translation
    max_d = 0.0; t_max = 0.0; t_move = -1.0
    steps = int(L * 30) + 1
    for i in range(steps):
        t = min(L, i / 30.0)
        pt = u.AnimationLibrary.get_bone_poses_for_time(seq, [bn], t, False, sk)[0].translation
        d = math.sqrt((pt.x-p0.x)**2 + (pt.y-p0.y)**2 + (pt.z-p0.z)**2) * 100.0
        if t_move < 0 and d > 1.5:
            t_move = t
        if d > max_d:
            max_d = d; t_max = t
    rel_info[tag] = {'len': round(L, 3), 't_move': round(t_move, 3), 't_max_disp': round(t_max, 3), 'max_disp_cm': round(max_d, 2)}

out = {'specs': meta, 'reloads': rel_info}
(WORK / 'export_and_probe.json').write_text(json.dumps(out, indent=2), encoding='utf8')
print('EXPORT_AND_PROBE_OK')
