"""Read-only audit of ALL sockets (SightRear, SightFront, SightUp, AimCenter, TopSightRear)
and legacy M_Panoramic_Reticle shader parameters across all 20 active panoramic_red_dot assets."""
import unreal, json
from pathlib import Path

audit_in = json.loads(Path('D:/FPS3D/FPSGAME/Work/PanoramicRedDot_20261220/Model_R2/LegacyExports/legacy_optic_audit.json').read_text(encoding='utf-8'))
out = {}
probe_names = ['SightRear', 'SightFront', 'SightUp', 'AimCenter', 'TopSightRear', 'TopSightFront', 'Muzzle', 'Rail']

for key, info in audit_in.items():
    sm = unreal.load_asset(info['path'])
    if not sm:
        out[key] = {'error': 'missing'}
        continue
    socks = {}
    for sn in probe_names:
        sk = sm.find_socket(sn)
        if sk:
            l = sk.relative_location
            r = sk.relative_rotation
            s = sk.relative_scale
            socks[sn] = {
                'loc_cm': [round(l.x, 5), round(l.y, 5), round(l.z, 5)],
                'rot_deg': [round(r.roll, 3), round(r.pitch, 3), round(r.yaw, 3)],
                'scale': [round(s.x, 4), round(s.y, 4), round(s.z, 4)],
            }
    out[key] = {'path': info['path'], 'sockets': socks}
    print(f"{key:14s} -> {list(socks.keys())} | " + ' '.join(f"{k}={v['loc_cm']}" for k, v in socks.items()), flush=True)

# Also inspect legacy M_Panoramic_Reticle material properties
ret_mat = unreal.load_asset('/Game/Weapons/AttachmentFinish20260913/M4/Materials/M_Panoramic_Reticle')
if not ret_mat:
    # find from SM_PanoramicRedDot slot 1
    sm0 = unreal.load_asset('/Game/Weapons/AttachmentFinish20260913/M4/Meshes/SM_PanoramicRedDot')
    if sm0:
        for i in range(sm0.get_num_sections(0)):
            mi = sm0.get_material(i)
            if mi and 'reticle' in mi.get_name().lower():
                ret_mat = mi
                break
ret_info = {}
if ret_mat:
    ret_info['path'] = ret_mat.get_path_name()
    ret_info['class'] = ret_mat.get_class().get_name()
    if isinstance(ret_mat, unreal.Material):
        ret_info['blend_mode'] = str(ret_mat.get_editor_property('blend_mode'))
        ret_info['shading_model'] = str(ret_mat.get_editor_property('shading_model'))
        ret_info['two_sided'] = bool(ret_mat.get_editor_property('two_sided'))
    elif isinstance(ret_mat, unreal.MaterialInstance):
        ret_info['parent'] = ret_mat.parent.get_path_name() if ret_mat.parent else None
        ret_info['scalars'] = {str(p.parameter_info.name): p.parameter_value for p in ret_mat.scalar_parameter_values}
        ret_info['vectors'] = {str(p.parameter_info.name): [p.parameter_value.r, p.parameter_value.g, p.parameter_value.b, p.parameter_value.a] for p in ret_mat.vector_parameter_values}
print('LEGACY_RETICLE_MAT:', json.dumps(ret_info, indent=2), flush=True)
Path('D:/FPS3D/FPSGAME/Work/PanoramicRedDot_20261220/Model_R2/LegacyExports/legacy_full_sockets.json').write_text(
    json.dumps({'weapons': out, 'reticle_mat': ret_info}, indent=2), encoding='utf-8')
print('FULL_SOCKET_AUDIT_DONE', flush=True)
