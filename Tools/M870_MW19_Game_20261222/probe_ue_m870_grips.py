"""Extract exact evaluated t=0 bone poses for all 4 M870 foregrip profiles (angled, vertical, canted, prism)
from DA_M870_* UWeaponGripProfile sparse/retained tracks applied onto A_M870_idle."""
from pathlib import Path
import json
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
OUT_DIR = ROOT / 'Work' / 'M870_MW19_Game_20261222'
sk = u.load_asset('/Game/Weapons/M870/Tactical20261015/SK_M870_V7')
probe = json.loads((OUT_DIR / 'ue_m870_probe.json').read_text(encoding='utf8'))
all_b = probe['meshes']['M870']['all_bones']
bidx = {bn: i for i, bn in enumerate(all_b)}
pars = [bidx[probe['meshes']['M870']['bones'][bn]['parent']] if probe['meshes']['M870']['bones'][bn]['parent'] in bidx else -1 for bn in all_b]


def dump_profile_idle0(prof_path):
    prof = u.load_asset(prof_path)
    if not prof:
        return None
    clips = prof.get_editor_property('clips')
    target_clip = None
    for c in clips:
        b = c.get_editor_property('base')
        if b and b.get_name() == 'A_M870_idle':
            target_clip = c
            break
    if target_clip is None:
        return {'error': 'no A_M870_idle', 'bases': [c.get_editor_property('base').get_name() for c in clips if c.get_editor_property('base')]}
    ret = target_clip.get_editor_property('retained')
    if ret:
        l_poses = u.AnimationLibrary.get_bone_poses_for_time(ret, all_b, 0.0, False, sk)
        g_poses = []
        for i, lx in enumerate(l_poses):
            p = pars[i]
            g_poses.append(lx if p < 0 else u.MathLibrary.compose_transforms(lx, g_poses[p]))
        out = {}
        for bn, lx, gx in zip(all_b, l_poses, g_poses):
            out[bn] = {
                'l_pos': [lx.translation.x, lx.translation.y, lx.translation.z],
                'l_rot': [lx.rotation.x, lx.rotation.y, lx.rotation.z, lx.rotation.w],
                'g_pos': [gx.translation.x, gx.translation.y, gx.translation.z],
                'g_rot': [gx.rotation.x, gx.rotation.y, gx.rotation.z, gx.rotation.w],
            }
        return {'type': 'retained', 'bones': out}
    tracks = target_clip.get_editor_property('tracks')
    raw_tracks = {}
    for tr in tracks:
        bn = str(tr.get_editor_property('bone'))
        times = list(tr.get_editor_property('times'))
        vals = list(tr.get_editor_property('values'))
        if len(vals) >= 10:
            raw_tracks[bn] = {'t0': times[0] if times else 0.0, 'v0': vals[:10]}
    return {'type': 'sparse', 'raw_tracks': raw_tracks}


res = {}
for fam in ('angled', 'vertical', 'canted', 'prism'):
    pp = f'/Game/Weapons/M870/CommonFurniture20261016/Profiles/DA_M870_{fam}'
    res[fam] = dump_profile_idle0(pp)
    n_tr = len(res[fam].get('raw_tracks', {})) if res[fam] and res[fam].get('type') == 'sparse' else (len(res[fam].get('bones', {})) if res[fam] else 0)
    print(f'M870_GRIP_PROFILE {fam:10s} -> {res[fam].get("type") if res[fam] else None} count={n_tr}', flush=True)

(OUT_DIR / 'ue_m870_grips.json').write_text(json.dumps(res, indent=2), encoding='utf8')
print('M870_GRIPS_PROBED_OK', flush=True)
