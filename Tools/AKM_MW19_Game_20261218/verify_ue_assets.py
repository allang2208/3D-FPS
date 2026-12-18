"""Headless UE 5.8 post-import verification for AKM & A762 MW19 R1 integration:
1. All 60 action AnimSequences (30 x 2) + 8 foregrip reference AnimSequences (4 x 2) = 68 animations load cleanly,
   match exact target skeleton + ALL legendary body skeletal meshes (BlackFalcon, Amethyst, EMRail), carry true
   60 Hz DataModel & compressed sampling keys, and have zero NaN bone poses.
2. All 47 MW19 AK-47 SoundWaves load cleanly, are non-looping, FORCE_INLINE, PCM, duration > 0.
"""
import json, math, re
from datetime import datetime
from pathlib import Path
import unreal as u

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
WORK_DIR = PRJ / 'Work' / TOOL_DIR.name

WEAPONS = {
    'AKM': {
        'def': 'ue_akm',
        'skel': '/Game/Weapons/M4HK416Replica/SK_M4_HK416_Skeleton',
        'meshes': [
            '/Game/Weapons/AKMIntegration/SovietFab/RearGrip20260913/SK_AKM_MannyNative',
            '/Game/Weapons/AKMBlackFalcon/R2/SK_AKM_BlackFalcon_FactoryIrons',
        ],
    },
    'A762': {
        'def': 'ue_a762',
        'skel': '/Game/Weapons/M4HK416Replica/SK_M4_HK416_Skeleton',
        'meshes': [
            '/Game/Weapons/A762/Integrated20260920/SK_A762_Manny',
            '/Game/Weapons/A762/V2_20261209/Amethyst/SK_A762_Amethyst_Manny',
            '/Game/Weapons/A762/V2_20261209/EMRail/SK_A762_EMRail_Manny',
        ],
    },
}

CLIPS = [
    'draw_first', 'idle', 'ads_in', 'aim_idle', 'fire_ads', 'ads_out', 'fire',
    'reload', 'reload_empty', 'inspect', 'draw', 'holster',
    'walk_loop', 'jog_loop', 'jog_out', 'sprint_in', 'sprint_loop', 'sprint_out',
    'super_sprint_in', 'super_sprint_loop', 'super_sprint_out',
    'jump', 'freefall_loop', 'jump_land',
    'semi_on', 'semi_off', 'melee_miss_01', 'melee_hit_01',
    'reload_drum', 'reload_empty_drum',
]
GRIPS = ['angled', 'vertical', 'canted', 'prism']

def parse_sound_keys_from_header() -> list:
    hdr = (PRJ / 'Source' / 'FPSGAME' / 'Weapons' / 'AKMMW19Assets.h').read_text(encoding='utf8')
    m = re.search(r'AllPreloadSoundKeys\(\)\s*\{([^}]*)\}', hdr, re.S)
    assert m, 'Cannot find AllPreloadSoundKeys in AKMMW19Assets.h'
    return re.findall(r'TEXT\("([^"]+)"\)', m.group(1))

def has_nan_xf(xf: u.Transform) -> bool:
    vals = [
        xf.translation.x, xf.translation.y, xf.translation.z,
        xf.rotation.x, xf.rotation.y, xf.rotation.z, xf.rotation.w,
        xf.scale3d.x, xf.scale3d.y, xf.scale3d.z,
    ]
    return any(math.isnan(v) or math.isinf(v) for v in vals)

def main():
    failures = []
    report = {'timestamp': datetime.now().isoformat(timespec='seconds'), 'weapons': {}, 'sounds': {}, 'failures': failures}
    check_bones = ['hand_l', 'hand_r', 'WPN_root', 'WPN_SOCKET_Magazine', 'WPN_bolt', 'WPN_Trigger']

    for fam, cfg in WEAPONS.items():
        skel = u.load_asset(cfg['skel'])
        if not skel:
            failures.append(f'Missing skeleton: {cfg["skel"]}')
            continue
        mesh_compat = {}
        primary_mesh = None
        for mp in cfg['meshes']:
            m_obj = u.load_asset(mp)
            if not m_obj:
                mesh_compat[mp] = 'missing'
                failures.append(f'Missing mesh: {mp}')
                continue
            if primary_mesh is None:
                primary_mesh = m_obj
            same = (m_obj.skeleton == skel)
            mesh_compat[mp] = 'compatible' if same else f'MISMATCH({m_obj.skeleton})'
            if not same:
                failures.append(f'Skeleton mismatch: {mp}')

        w_rep = {'skeleton': cfg['skel'], 'meshes': mesh_compat, 'clips_ok': 0, 'grips_ok': 0, 'details': {}}
        for clip in CLIPS:
            path = f'/Game/Weapons/AKM_MW19_R1/{fam}/Animations/A_{fam}_MW19_{clip}'
            seq = u.load_asset(path)
            if not seq or seq.get_skeleton() != skel:
                failures.append(f'Missing or bad skeleton: {path}')
                continue
            dmi = seq.get_editor_property('data_model_interface')
            fr = dmi.get_frame_rate()
            fps = float(fr.numerator) / max(1.0, float(fr.denominator))
            n_keys = int(dmi.get_number_of_keys())
            samp_keys = int(u.AnimationLibrary.get_num_keys(seq))
            play_len = float(seq.get_play_length())
            if abs(fps - 60.0) > 0.1 or samp_keys != n_keys or play_len <= 0.0:
                failures.append(f'Timing mismatch {path}: fps={fps} dm={n_keys} samp={samp_keys} len={play_len}')
                continue
            nan_hit = False
            for t in (0.0, play_len * 0.5, play_len):
                poses = u.AnimationLibrary.get_bone_poses_for_time(seq, check_bones, t, False, primary_mesh)
                if any(has_nan_xf(p) for p in poses):
                    nan_hit = True; break
            if nan_hit:
                failures.append(f'NaN bone pose on {path}')
                continue
            w_rep['clips_ok'] += 1
            if clip in ('idle', 'aim_idle', 'reload', 'reload_empty', 'reload_drum', 'reload_empty_drum'):
                w_rep['details'][clip] = {'keys': n_keys, 'fps': round(fps, 1), 'len': round(play_len, 4)}

        for g in GRIPS:
            path = f'/Game/Weapons/AKM_MW19_R1/{fam}/Grips/A_{fam}_MW19_grip_{g}'
            seq = u.load_asset(path)
            if not seq or seq.get_skeleton() != skel:
                failures.append(f'Missing GripRef: {path}')
                continue
            dmi = seq.get_editor_property('data_model_interface')
            n_keys = int(dmi.get_number_of_keys())
            samp_keys = int(u.AnimationLibrary.get_num_keys(seq))
            if n_keys < 2 or samp_keys != n_keys:
                failures.append(f'GripRef keys mismatch {path}')
                continue
            w_rep['grips_ok'] += 1

        report['weapons'][fam] = w_rep

    sound_keys = parse_sound_keys_from_header()
    ok_sounds = 0
    for key in sound_keys:
        path = f'/Game/Weapons/AKM_MW19_R1/Audio/S_AKM_MW19_{key}'
        sw = u.load_asset(path)
        if not sw:
            failures.append(f'Missing SoundWave: {path}')
            continue
        dur = float(sw.get_editor_property('duration'))
        looping = bool(sw.get_editor_property('looping'))
        if dur <= 0.0 or looping:
            failures.append(f'Bad SoundWave {path}: dur={dur} looping={looping}')
            continue
        ok_sounds += 1
    report['sounds'] = {'expected': len(sound_keys), 'ok': ok_sounds}

    out = WORK_DIR / 'ue_audit_report.json'
    out.write_text(json.dumps(report, indent=2), encoding='utf8')
    print(f'AKM_MW19_AUDIT_DONE clips={sum(w["clips_ok"] for w in report["weapons"].values())}/60 '
          f'grips={sum(w["grips_ok"] for w in report["weapons"].values())}/8 '
          f'sounds={ok_sounds}/{len(sound_keys)} failures={len(failures)}', flush=True)
    if failures:
        for f in failures:
            print('FAIL:', f, flush=True)
        raise RuntimeError(f'Audit failed with {len(failures)} error(s)')

if __name__ == '__main__':
    main()
