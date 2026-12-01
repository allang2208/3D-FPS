"""UE (serialized bridge or commandlet): write ReferenceR2 keys into the two installed ChainSlash clips,
verify full frame-by-frame readback, and rebuild SM_ChainSlash_Cut1..4 from the updated Standard clip.

Markers, length (2.70 s), 120 Hz, compression settings and asset paths stay identical, so the runtime
contact windows, first-cut retime and quickbar data need no change.
"""
from pathlib import Path
import json
import math
import unreal as u

HERE = Path(__file__).resolve().parent
DEST = '/Game/Skills/ChainSlash20261107/Animations'
FB_DEST = '/Game/Skills/ChainSlash20261107/Feedback'
RIFT_MAT = '/Game/Weapons/AzureRunesword20260913/WristRiftV3/M_RuneRift'
OWNER = 'ChainSlash20261107'
lib = u.EditorAssetLibrary

# Guard against PIE (EditorAssetLibrary returns False while PIE is active; headless commandlet returns True).
if not lib.does_asset_exist(f'{DEST}/A_ChainSlash_Standard'):
    raise RuntimeError('ASSET_UNAVAILABLE_OR_PIE: /Game/Skills/ChainSlash20261107/Animations/A_ChainSlash_Standard not accessible (exit PIE if Editor is running)')

dirty = {p.get_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
saved = {}
readback = {}
std_seq = None

for grip in ('Standard', 'LongGrip'):
    data = json.loads((HERE/f'{grip}.json').read_text())
    frames = data['frames']
    path = f'{DEST}/A_ChainSlash_{grip}'
    seq = u.load_asset(path)
    if not isinstance(seq, u.AnimSequence):
        raise RuntimeError('Missing AnimSequence '+path)
    if path in dirty and lib.get_metadata_tag(seq, 'ChainSlash.Revision') != 'ReferenceR2':
        raise RuntimeError('Preserving unsaved changes '+path)
    if seq.get_editor_property('skeleton').get_path_name() != data['skeleton']:
        raise RuntimeError('Skeleton mismatch '+path)
    ctl = seq.get_editor_property('controller')
    ctl.open_bracket('ChainSlash ReferenceR2', False)
    try:
        ctl.set_frame_rate(u.FrameRate(data['fps'], 1), False)
        ctl.set_number_of_frames(u.FrameNumber(len(frames)-1), False)
        for bone in frames[0]:
            keys = [f[bone] for f in frames]
            if not ctl.set_bone_track_keys(bone, [u.Vector(*k['p']) for k in keys],
                                           [u.Quat(*k['q'][1:], k['q'][0]) for k in keys],
                                           [u.Vector(*k['s']) for k in keys], False):
                raise RuntimeError('Track write failed '+bone)
    finally:
        ctl.close_bracket(False)
    seq.get_editor_property('platform_target_frame_rate').set_editor_property('default', u.FrameRate(data['fps'], 1))
    seq.set_editor_property('bone_compression_settings', u.load_asset('/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel'))
    seq.set_editor_property('enable_root_motion', False)
    u.AnimationLibrary.remove_all_animation_sync_markers(seq)
    for name, time in data['markers']:
        u.AnimationLibrary.add_animation_sync_marker(seq, name, time, 'ChainSlashTiming')
    for key, value in {'Author': OWNER, 'Name': '连斩', 'WeaponRequirement': 'TwoHandedSword',
                       'Stage': 'PlayableSkill', 'Revision': 'ReferenceR2', 'Reference': 'NTrzxPIXer4 37.30-40.00s',
                       'Acceptance': 'PendingUserReview'}.items():
        lib.set_metadata_tag(seq, 'ChainSlash.'+key, value)
    if not lib.save_loaded_asset(seq, False):
        raise RuntimeError('Save failed '+path)
    saved[grip] = dict(asset=seq.get_path_name(), frames=len(frames), fps=data['fps'], seconds=(len(frames)-1)/data['fps'],
                       markers=data['markers'])

    dm = seq.get_editor_property('data_model_interface')
    rate = dm.get_frame_rate()
    keys_n = dm.get_number_of_keys()
    bones = list(frames[0])
    markers = {str(m.marker_name): float(m.time) for m in u.AnimationLibrary.get_animation_sync_markers(seq)}
    expected = dict(data['markers'])
    if keys_n != len(frames) or rate.numerator != 120*rate.denominator:
        raise RuntimeError('Clock mismatch '+grip)
    if set(expected) != set(markers) or any(abs(expected[n]-markers[n]) > .001 for n in expected):
        raise RuntimeError('Markers mismatch '+repr(markers))
    max_p = max_a = max_s = 0.
    for i, frame in enumerate(frames):
        transforms = u.AnimationLibrary.get_bone_poses_for_time(seq, bones, i/120., False)
        for name, tf in zip(bones, transforms):
            k = frame[name]; p = tf.translation; q = tf.rotation; s = tf.scale3d
            max_p = max(max_p, math.dist(k['p'], (p.x, p.y, p.z)))
            a = (q.w, q.x, q.y, q.z); b = k['q']
            dot = abs(sum(x*y for x, y in zip(a, b))) / math.sqrt(sum(x*x for x in a)*sum(y*y for y in b))
            max_a = max(max_a, math.degrees(2*math.acos(min(1., dot))))
            max_s = max(max_s, math.dist(k['s'], (s.x, s.y, s.z)))
    readback[grip] = dict(keys=keys_n, bones=len(bones), seconds=seq.get_play_length(), markers=markers,
                          source_position_error_cm=round(max_p, 6), source_rotation_error_deg=round(max_a, 6),
                          source_scale_error=round(max_s, 6))
    if max_p > .025 or max_a > .12 or max_s > .005:
        raise RuntimeError('Readback differs '+repr(readback[grip]))
    if grip == 'Standard':
        std_seq = seq
    print('CHAIN_SLASH_R2_SAVED', grip, path, readback[grip])

# Rebuild the four blade-refraction ribbons from the updated Standard clip (RAW data model so never stale).
material = u.load_asset(RIFT_MAT)
if not material:
    raise RuntimeError('Missing optical material '+RIFT_MAT)
options = u.AnimPoseEvaluationOptions()
options.evaluation_type = u.AnimDataEvalType.RAW
std_markers = {str(m.marker_name): float(m.time) for m in u.AnimationLibrary.get_animation_sync_markers(std_seq)}
ribbons = []
for cut in range(1, 5):
    mark = std_markers[f'Cut{cut}']
    rows = []
    for i in range(37):
        phase = i/36
        pose = u.AnimPoseExtensions.get_anim_pose_at_time(std_seq, mark-.125+.23*phase, options)
        root = u.AnimPoseExtensions.get_bone_pose(pose, 'WPN_root', u.AnimPoseSpaces.WORLD)
        root.scale3d = u.Vector(1, 1, 1)
        rows.append([root.transform_location(u.Vector(0, 0, 26.+60.*j/4)) for j in range(5)])
    count, lanes = len(rows)-1, len(rows[0])-1
    verts = [v for row in rows for v in row]
    uv = [u.Vector2D(i/count, j/lanes) for i in range(count+1) for j in range(lanes+1)]
    tris = []
    for i in range(count):
        for j in range(lanes):
            a = i*(lanes+1)+j; b = a+lanes+1
            tris.extend([u.IntVector(a, b, a+1), u.IntVector(a+1, b, b+1)])
    mesh = u.DynamicMesh()
    u.GeometryScript_MeshEdits.append_buffers_to_mesh(
        mesh, u.GeometryScriptSimpleMeshBuffers(vertices=verts, uv0=uv, triangles=tris), 0, True)
    rpath = f'{FB_DEST}/SM_ChainSlash_Cut{cut}'
    if rpath in dirty:
        raise RuntimeError('Preserving unsaved changes '+rpath)
    asset = u.load_asset(rpath)
    if not isinstance(asset, u.StaticMesh):
        raise RuntimeError('Missing StaticMesh '+rpath)
    _, status = u.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(
        mesh, asset,
        u.GeometryScriptCopyMeshToAssetOptions(enable_recompute_normals=True, enable_recompute_tangents=True),
        u.GeometryScriptMeshWriteLOD(lod_index=0))
    if status != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError('Could not rebuild '+rpath)
    asset.set_editor_property('static_materials', [u.StaticMaterial(material_interface=material, material_slot_name='Refraction')])
    lib.set_metadata_tag(asset, 'ChainSlashFeedback', '1')
    lib.set_metadata_tag(asset, 'ChainSlash.Revision', 'ReferenceR2')
    if not lib.save_loaded_asset(asset, False):
        raise RuntimeError('Could not save '+rpath)
    ribbons.append(asset.get_path_name())

saved['ribbons'] = ribbons
(HERE/'saved-assets.json').write_text(json.dumps(saved, ensure_ascii=False, indent=2))
(HERE/'ue-readback.json').write_text(json.dumps(readback, ensure_ascii=False, indent=2))
print('CHAIN_SLASH_R2_ALL_DONE', ribbons)
