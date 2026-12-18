"""Bake all 30 AKM (MW19 mg_akilo47) base + drum animations at 60 Hz:
- MW19 v_akilo47.mdl R6 direct skeletal retargeting (true UE5 V9 open-hand rest + NightjarN9/Thumb_R12)
- SovietFab AKM tight-grip handguard/pistol-grip + ADS three-point sight calibration
- GPT R6 IndexFit (V9_Index Shape Key + 4K local joint relief) on inspect
- Biomechanical 1P runner's left-arm counter-swing + single-arc C2 Bezier catch on super_sprint_in/loop/out
- Approved Game_R6 DrumV2_MW19 left-hand grasp on native MW19 reload_drum & reload_empty_drum."""
from motion import *
import index_fit, super_sprint_arm, drum_grasp
import sys, json, shutil

OUT = WORK / 'Animation'
CLIPS_DIR = OUT / 'Poses'
CLIPS_DIR.mkdir(parents=True, exist_ok=True)
REVIEWS_DIR = WORK / 'Review'
REVIEWS_DIR.mkdir(parents=True, exist_ok=True)

GROUPS = {
    '01_Standard': [
        'draw_first', 'idle', 'ads_in', 'aim_idle', 'fire_ads', 'ads_out',
        'fire', 'reload', 'reload_empty', 'inspect', 'draw', 'holster',
    ],
    '02_Movement': [
        'walk_loop', 'jog_loop', 'jog_out',
        'sprint_in', 'sprint_loop', 'sprint_out',
        'super_sprint_in', 'super_sprint_loop', 'super_sprint_out',
        'jump', 'freefall_loop', 'jump_land',
    ],
    '03_Tactical': [
        'semi_on', 'semi_off', 'melee_miss_01', 'melee_hit_01',
    ],
    '04_Drum': [
        'reload_drum', 'reload_empty_drum',
    ],
}

ALL_KEYS = list(dict.fromkeys(k for sec in GROUPS.values() for k in sec))

TITLES = {
    'draw_first': '首次装备 · 右手拉机柄上膛',
    'idle': '动态待机',
    'ads_in': '进入瞄准',
    'aim_idle': '瞄准保持',
    'fire_ads': '瞄准开火',
    'ads_out': '退出瞄准',
    'fire': '腰射开火',
    'reload': '战术换弹 · 双匣托换',
    'reload_empty': '空仓换弹 · 击匣抛空 + 枪底拉栓',
    'inspect': '武器检视',
    'draw': '普通拔枪',
    'holster': '普通收枪',
    'walk_loop': '步行循环',
    'jog_loop': '慢跑循环',
    'jog_out': '慢跑收步',
    'sprint_in': '进入冲刺',
    'sprint_loop': '冲刺循环',
    'sprint_out': '退出冲刺',
    'super_sprint_in': '进入战术冲刺',
    'super_sprint_loop': '战术冲刺循环',
    'super_sprint_out': '退出战术冲刺',
    'jump': '起跳',
    'freefall_loop': '腾空下落循环',
    'jump_land': '落地缓冲',
    'semi_on': '快慢机 · 切单发',
    'semi_off': '快慢机 · 切全自动',
    'melee_miss_01': '枪托近战 · 挥空',
    'melee_hit_01': '枪托近战 · 命中',
    'reload_drum': '大弹鼓战术换弹 · DrumV2 认可抓握',
    'reload_empty_drum': '大弹鼓空仓换弹 · 击鼓抛空 + 右手拉栓',
}

def title(k):
    return TITLES.get(k, k)

def bake_one(k):
    fps = 60
    extra_save = {}
    c = make_clip(k)
    dur = c.duration
    src_fps = c.playback
    src_label = c.label
    src_num = c.num
    src_layers = c.layers
    aliases = seqs[c.label]['aliases']
    n_samples = max(2, round(dur * fps) + 1)
    t = np.linspace(0.0, dur, n_samples)

    chunks_b, chunks_a, chunks_g = [], [], []
    for z in range(0, len(t), 200):
        d, m, _, g = get_clip(c, t[z:z + 200])
        chunks_b.append(d.astype('f'))
        chunks_a.append(m.astype('f'))
        chunks_g.append(g.astype('f'))
    bones_arr = np.vstack(chunks_b)
    actors_arr = np.vstack(chunks_a)
    grips_arr = np.vstack(chunks_g)

    if k == 'inspect':
        bones_f64, u_idx, delta_idx = index_fit.solve_akm_inspect(bones_arr, actors_arr, t)
        bones_arr = bones_f64.astype('f')
        extra_save['index_weight'] = u_idx.astype('f')
        np.savez(OUT / 'V9_Index.npz', zone=index_fit.ZONE.astype('i'), delta=delta_idx.astype('f'))
        for fn in ('T_R10_IndexDetail.png', 'T_R10_IndexDetail.npz'):
            src_f = index_fit.INDEX_DETAIL_DIR / fn
            if src_f.exists():
                shutil.copy2(src_f, OUT / fn)
    elif k in ('super_sprint_loop', 'super_sprint_in', 'super_sprint_out'):
        loop_ref = None
        if k != 'super_sprint_loop':
            c_lp = make_clip('super_sprint_loop')
            t_lp = np.linspace(0.0, c_lp.duration, max(2, round(c_lp.duration * fps) + 1))
            _, a_lp, _, _ = get_clip(c_lp, t_lp)
            loop_ref = (a_lp, t_lp)
        bones_arr = super_sprint_arm.apply_super_sprint_left_arm(
            k, bones_arr.astype('d'), actors_arr.astype('d'), t, loop_ref=loop_ref
        ).astype('f')
    elif k in ('reload_drum', 'reload_empty_drum'):
        bones_arr = drum_grasp.apply_approved_drum_grasp(
            k, bones_arr.astype('d'), actors_arr.astype('d'), t
        ).astype('f')

    vis_a = mag_is_visible(actors_arr[:, 0].astype('d'), actors_arr[:, 5].astype('d'))
    vis_b = mag_is_visible(actors_arr[:, 0].astype('d'), actors_arr[:, 6].astype('d'))
    vis_mag = np.stack([vis_a, vis_b], axis=-1)

    np.savez_compressed(
        CLIPS_DIR / f'{k}.npz',
        bones=bones_arr,
        actors=actors_arr,
        t=t.astype('f'),
        vis_mag=vis_mag,
        grip=grips_arr,
        **extra_save,
    )
    print(f'BAKED {k:20s} dur={dur:6.3f}s  src_fps={src_fps:5.1f}  frames60={len(t):4d}  layers={src_layers}', flush=True)
    return dict(
        name=k,
        title=title(k),
        source=src_label,
        input=src_num,
        layers=src_layers,
        src_rate=src_fps,
        duration=round(float(dur), 6),
        samples=int(len(t)),
        fps=fps,
        aliases=aliases,
    )

if __name__ == '__main__':
    cal = load_cal()
    target_keys = sys.argv[1:] or ALL_KEYS
    records = [bake_one(k) for k in target_keys]
    if len(records) == len(ALL_KEYS):
        layers_meta = {k: [r['record'] for r in q['records']] for k, q in seqs.items() if q['flags'] & 4}
        data = dict(
            model='FPSGAME AKM SovietFab (MW19 mg_akilo47 R6 · R1)',
            source=sdata['source'],
            sha256=sdata['sha256'],
            package=sdata['package'],
            base_package=sdata['base_package'],
            audio_policy='PRESERVE EXISTING PROJECT AKM AUDIO ONLY (SourceAssets/AKMVideoAudio20260921 + S_AKM_DryClick; zero GMod audio replacement)',
            hand_rig_basis='True UE5 V9 open-hand rest (bind.npz + open_bind) + NightjarN9/Thumb_R12 distal pad calibration + idle/ADS/fire/locomotion rigid hand-gun sync + single-arc C2 Bezier super_sprint left-arm counter-swing',
            drum_grasp_source='Approved Game_R6 DrumV2_MW19 bare-skin left-hand grasp rigidly transferred onto SM_AKM_drum across native MW19 v_akilo47 reload_drum & reload_empty_drum',
            index_fit_source='R6 Anatomical IndexFit (compact ~77mm human length, fuller 1.13x/1.12x cross-section, relaxed 18/14 deg curve clear of AKM receiver/selector + V9_Index Shape Key + T_R10_IndexDetail)',
            calibration=cal,
            parts=PART_NAMES,
            tracks=bones,
            source_map={n: lookup(n) for n in bones},
            groups=GROUPS,
            library=records,
            source_layers=layers_meta,
        )
        (OUT / 'Library.json').write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf8')
        np.savez(OUT / 'Bind.npz', vertices=ref.astype('f'), weights=wts.astype('f'),
                 bind=bind.astype('f'), scale=float(cal['model_scale']))
        print(f'LIBRARY_DONE clips={len(records)} total_frames={sum(r["samples"] for r in records)} total_sec={sum(r["duration"] for r in records):.2f}s', flush=True)
