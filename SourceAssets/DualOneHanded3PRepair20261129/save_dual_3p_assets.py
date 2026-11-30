"""Save all 38 authored third-person dual-wield animations (19 roles x Jason & Kaitlin) into UE5 Content
and atomically register their routes in `Content/ColdSteelData/player_body.json` via `config_transaction.py`.
Uses 100% pure Python stdlib inside UE embedded Python.
"""
from array import array
import json
import os
import runpy
from pathlib import Path
import unreal as u

ROOT = Path('D:/FPS3D/FPSGAME')
AUTHORED_DIR = Path(os.environ.get(
    'DUAL_AUTHORED_DIR',
    'F:/FPSGAMEData/Caches/Authoring/DualOneHanded3PRepair20261129/Authored'
))
PROD_DIR = Path(os.environ.get(
    'DUAL_PROD_DIR',
    'F:/FPSGAMEData/ArtProduction/DualOneHanded3P_20261129'
))
PROD_DIR.mkdir(parents=True, exist_ok=True)
BEFORE_DIR = PROD_DIR / 'Before'
BEFORE_DIR.mkdir(parents=True, exist_ok=True)


def main():
    manifest = json.loads((AUTHORED_DIR / 'authored_manifest.json').read_text(encoding='utf-8'))
    fps = int(manifest['fps'])
    dest_root = manifest['dest_root']

    pb_path = ROOT / 'Content/ColdSteelData/player_body.json'
    pb_before_bytes = pb_path.read_bytes()
    pb_before_cfg = json.loads(pb_before_bytes.decode('utf-8-sig'))

    # Save / extend rollback snapshot of prior routes before any modification
    backup_routes_path = BEFORE_DIR / 'player_body_dual_routes.json'
    prior = {'Jason': {}, 'Kaitlin': {}}
    if backup_routes_path.exists():
        try:
            prior = json.loads(backup_routes_path.read_text(encoding='utf-8'))
        except Exception:
            prior = {'Jason': {}, 'Kaitlin': {}}
    prior.setdefault('Jason', {})
    prior.setdefault('Kaitlin', {})
    updated_backup = False
    for role in manifest['variants']['Jason']['clips']:
        if not prior['Jason'].get(role):
            prior['Jason'][role] = pb_before_cfg['clips'].get(role)
            updated_backup = True
        if not prior['Kaitlin'].get(role):
            prior['Kaitlin'][role] = pb_before_cfg['body_variants']['kaitlin']['clips'].get(role)
            updated_backup = True
    if not backup_routes_path.exists() or updated_backup:
        backup_routes_path.write_text(json.dumps(prior, indent=2, ensure_ascii=False), encoding='utf-8')

    saved_receipt = {}
    receipt_path = PROD_DIR / 'saved-dual-3p-assets.json'
    if receipt_path.exists():
        try:
            saved_receipt = json.loads(receipt_path.read_text(encoding='utf-8'))
        except Exception:
            saved_receipt = {}
    only_roles_env = os.environ.get('DUAL_ONLY_ROLES', '').strip()
    only_roles = {x.strip() for x in only_roles_env.split(',') if x.strip()} if only_roles_env else None

    asset_tools = u.AssetToolsHelpers.get_asset_tools()

    for kind in ('Jason', 'Kaitlin'):
        v_info = manifest['variants'][kind]
        mesh = u.load_asset(v_info['mesh'])
        if not mesh:
            raise RuntimeError(f'Missing body mesh: {v_info["mesh"]}')
        names = v_info['names']
        nb = len(names)

        factory = u.AnimSequenceFactory()
        factory.target_skeleton = mesh.skeleton
        factory.preview_skeletal_mesh = mesh

        saved_receipt.setdefault(kind, {})
        folder = f'{dest_root}/{kind}'

        for role, c_info in v_info['clips'].items():
            if only_roles is not None and role not in only_roles:
                continue
            asset_name = c_info['asset_name']
            pkg_path = f'{folder}/{asset_name}'
            n_frames = int(c_info['frames'])

            raw_buf = array('f')
            raw_buf.frombytes((AUTHORED_DIR / c_info['f32_file']).read_bytes())
            if len(raw_buf) != n_frames * nb * 10:
                raise RuntimeError(f'Frame buffer size mismatch for {pkg_path}: got {len(raw_buf)}, expected {n_frames * nb * 10}')

            clip = u.load_asset(pkg_path) if u.EditorAssetLibrary.does_asset_exist(pkg_path) else asset_tools.create_asset(asset_name, folder, u.AnimSequence, factory)
            if not clip:
                raise RuntimeError(f'Failed to create/load AnimSequence: {pkg_path}')

            clip.set_retarget_source_asset(mesh)
            clip.update_retarget_source_asset_data()
            if not u.WeaponAnimationAuthoring.finalize_authored_animation(clip):
                raise RuntimeError(f'Pre-finalize failed: {pkg_path}')

            clip.get_editor_property('platform_target_frame_rate').set_editor_property('default', u.FrameRate(fps, 1))
            controller = clip.get_editor_property('controller')
            existing_tracks = {str(x).casefold() for x in u.AnimationLibrary.get_animation_track_names(clip)}

            controller.open_bracket('Dual one-handed 3P zero-twist & clearance repair', False)
            try:
                controller.set_frame_rate(u.FrameRate(fps, 1), False)
                controller.set_number_of_frames(u.FrameNumber(n_frames - 1), False)
                stride_f = nb * 10
                for bi, bone_name in enumerate(names):
                    if bone_name.casefold() not in existing_tracks:
                        controller.add_bone_curve(bone_name, False)
                    b_off = bi * 10
                    pos_keys = [None] * n_frames
                    rot_keys = [None] * n_frames
                    scl_keys = [None] * n_frames
                    for fi in range(n_frames):
                        base = fi * stride_f + b_off
                        pos_keys[fi] = u.Vector(raw_buf[base], raw_buf[base + 1], raw_buf[base + 2])
                        rot_keys[fi] = u.Quat(raw_buf[base + 3], raw_buf[base + 4], raw_buf[base + 5], raw_buf[base + 6])
                        scl_keys[fi] = u.Vector(raw_buf[base + 7], raw_buf[base + 8], raw_buf[base + 9])
                    if not controller.set_bone_track_keys(bone_name, pos_keys, rot_keys, scl_keys, False):
                        raise RuntimeError(f'set_bone_track_keys failed: {pkg_path} bone={bone_name}')
            finally:
                controller.close_bracket(False)

            clip.set_preview_skeletal_mesh(mesh)
            clip.set_editor_property('enable_root_motion', False)
            clip.set_editor_property('force_root_lock', True)

            notify_tracks = {str(t) for t in u.AnimationLibrary.get_animation_notify_track_names(clip)}
            if 'ComboContacts' not in notify_tracks:
                u.AnimationLibrary.add_animation_notify_track(clip, 'ComboContacts')
            for m in c_info.get('markers', []):
                mname = m['name']
                mtime = float(m['time'])
                u.AnimationLibrary.remove_animation_sync_markers_by_name(clip, mname)
                u.AnimationLibrary.add_animation_sync_marker(clip, mname, mtime, 'ComboContacts')

            if not u.WeaponAnimationAuthoring.finalize_authored_animation(clip):
                raise RuntimeError(f'Post-finalize failed: {pkg_path}')
            if not u.EditorAssetLibrary.save_loaded_asset(clip, False):
                raise RuntimeError(f'save_loaded_asset failed: {pkg_path}')

            saved_receipt[kind][role] = {
                'asset': clip.get_path_name(),
                'length': round(float(clip.get_play_length()), 5),
                'frames': n_frames,
            }

    (PROD_DIR / 'saved-dual-3p-assets.json').write_text(json.dumps(saved_receipt, indent=2, ensure_ascii=False), encoding='utf-8')

    # Re-read player_body.json right before transaction commit so no parallel edits during asset saving are clobbered!
    fresh_before = pb_path.read_bytes()
    candidate = json.loads(fresh_before.decode('utf-8-sig'))
    prior_routes = json.loads(backup_routes_path.read_text(encoding='utf-8'))
    owned_paths = []
    for role in manifest['variants']['Jason']['clips']:
        candidate['clips'][role] = saved_receipt['Jason'][role]['asset']
        candidate['body_variants']['kaitlin']['clips'][role] = saved_receipt['Kaitlin'][role]['asset']
        owned_paths.append(('clips', role))
        owned_paths.append(('body_variants', 'kaitlin', 'clips', role))

    for rev_role in manifest.get('revert_roles', []):
        if prior_routes['Jason'].get(rev_role):
            candidate['clips'][rev_role] = prior_routes['Jason'][rev_role]
            owned_paths.append(('clips', rev_role))
        if prior_routes['Kaitlin'].get(rev_role):
            candidate['body_variants']['kaitlin']['clips'][rev_role] = prior_routes['Kaitlin'][rev_role]
            owned_paths.append(('body_variants', 'kaitlin', 'clips', rev_role))

    commit = runpy.run_path(str(ROOT / 'Tools/PlayerBody/config_transaction.py'))['commit']
    cfg_receipt = commit(pb_path, fresh_before, candidate, owned_paths=owned_paths, producer=str(Path(__file__).resolve()))
    (PROD_DIR / 'config-receipt.json').write_text(json.dumps(cfg_receipt, indent=2, default=str, ensure_ascii=False), encoding='utf-8')
    u.log(f'DUAL_3P_REPAIR_ASSETS_SAVED count={sum(len(v) for v in saved_receipt.values())} reverted={len(manifest.get("revert_roles", []))}')


if __name__ == '__main__':
    main()
