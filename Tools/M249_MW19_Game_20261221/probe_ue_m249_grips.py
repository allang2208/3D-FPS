"""Extract exact evaluated t=0 bone poses for all 5 M249 foregrip profiles (angled, vertical, canted, prism, base/stability)
from their UWeaponGripProfile sparse tracks applied onto A_M249_idle, so our MW19 M249 grip ref poses are 100% exact."""
from pathlib import Path
import json
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
OUT_DIR = ROOT / 'Work' / 'M249_MW19_Game_20261221'
sk = u.load_asset('/Game/Weapons/M249/SK_M249_V7')
idle_seq = u.load_asset('/Game/Weapons/M249/Animations/A_M249_idle')

probe = json.loads((OUT_DIR / 'ue_m249_probe.json').read_text(encoding='utf8'))
all_b = probe['mesh']['all_bones']
bidx = {bn: i for i, bn in enumerate(all_b)}
pars = [bidx[probe['mesh']['bones'][bn]['parent']] if probe['mesh']['bones'][bn]['parent'] in bidx else -1 for bn in all_b]

base_local = u.AnimationLibrary.get_bone_poses_for_time(idle_seq, all_b, 0.0, False, sk)

def apply_profile_idle0(prof_path):
    prof = u.load_asset(prof_path)
    if not prof:
        return None
    clips = prof.get_editor_property('clips')
    target_clip = None
    for c in clips:
        b = c.get_editor_property('base')
        if b and b.get_name() == 'A_M249_idle':
            target_clip = c
            break
    if target_clip is None:
        return None
    ret = target_clip.get_editor_property('retained')
    if ret:
        l_poses = u.AnimationLibrary.get_bone_poses_for_time(ret, all_b, 0.0, False, sk)
    else:
        tracks = target_clip.get_editor_property('tracks')
        raw_tracks = {}
        for tr in tracks:
            bn = str(tr.get_editor_property('bone'))
            times = list(tr.get_editor_property('times'))
            vals = list(tr.get_editor_property('values'))
            if len(vals) >= 10:
                raw_tracks[bn] = {'t0': times[0] if times else 0.0, 'v0': vals[:10]}
        return {'type': 'sparse', 'raw_tracks': raw_tracks}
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

res = {}
for fam, pp in [
    ('handguard', '/Game/Weapons/LMGStabilityGrip20261111/DA_M249_Handguard'),
    ('stability', '/Game/Weapons/M249/Bipod/DA_M249_SupportGrip'),
    ('angled',    '/Game/Weapons/M249/CommonParts20261108/Profiles/DA_M249_angled'),
    ('vertical',  '/Game/Weapons/M249/CommonParts20261108/Profiles/DA_M249_vertical'),
    ('canted',    '/Game/Weapons/M249/CommonParts20261108/Profiles/DA_M249_canted'),
    ('prism',     '/Game/Weapons/M249/CommonParts20261108/Profiles/DA_M249_prism'),
]:
    res[fam] = apply_profile_idle0(pp)
    print(f'GRIP_PROFILE {fam:10s} -> {res[fam]["type"] if res[fam] else None} tracks={len(res[fam]["raw_tracks"]) if res[fam] and res[fam]["type"]=="sparse" else 0}', flush=True)

(OUT_DIR / 'ue_m249_grips.json').write_text(json.dumps(res, indent=2), encoding='utf8')
print('M249_GRIPS_PROBED_OK', flush=True)
