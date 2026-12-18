"""Bake all 30 M4A1 base animations at 60 Hz (R3):
- MW19 mg_mike4 R6 retargeting + R2 tight-grip Keymod/Grip calibration
- Project V9 authored tactical mag-toss reloads (reload 2.100s & reload_empty 2.700s w/ f116 whip slap)
- GPT R5 IndexFit (common flexion plane + V9_Index Shape Key + 4K local joint relief) for inspect."""
from motion import *
import index_fit, reload_toss, reload_drum, super_sprint_arm
import sys, json, shutil

OUT = WORK / 'Animation'
CLIPS_DIR = OUT / 'Poses'
CLIPS_DIR.mkdir(parents=True, exist_ok=True)
REVIEWS_DIR = WORK / 'Review'
REVIEWS_DIR.mkdir(parents=True, exist_ok=True)

GROUPS = {
    '01_Standard': [
        'draw_first', 'idle', 'ads_in', 'aim_idle', 'fire_ads', 'ads_out',
        'fire', 'reload', 'fire_last', 'idle_empty', 'reload_empty',
        'inspect', 'draw', 'holster',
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
    'draw_first': '首次装备 · 拉机柄上膛',
    'idle': '动态待机',
    'ads_in': '进入瞄准',
    'aim_idle': '瞄准保持',
    'fire_ads': '瞄准开火',
    'ads_out': '退出瞄准',
    'fire': '腰射开火',
    'reload': '战术换弹 · 项目甩匣 + MW19 装弹',
    'fire_last': '末发空仓挂机',
    'idle_empty': '空仓待机',
    'reload_empty': '空仓换弹 · 项目甩匣 + MW19 装弹闭栓',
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
    'semi_on': '快慢机 · 切全自动',
    'semi_off': '快慢机 · 切半自动',
    'melee_miss_01': '枪托近战 · 挥空',
    'melee_hit_01': '枪托近战 · 命中',
    'reload_drum': '大弹鼓战术换弹 · 保留抓握 × MW19 节奏力量',
    'reload_empty_drum': '大弹鼓空仓换弹 · 保留抓握 × MW19 拍栓闭锁',
}

def title(k):
    return TITLES.get(k, k)

def bake_one(k):
    fps = 60
    extra_save = {}
    if k in ('reload', 'reload_empty'):
        bones_arr, actors_arr, t, dur, src_fps = reload_toss.build_toss_reload(k, fps_out=float(fps))
        bones_arr = bones_arr.astype('f')
        actors_arr = actors_arr.astype('f')
        grips_arr = np.zeros((len(t), 2), dtype='f')
        src_label = 'project_m4_toss_empty' if k == 'reload_empty' else 'project_m4_toss'
        src_num = -2 if k == 'reload_empty' else -1
        src_layers = []
        aliases = [f'M4HK416ReloadFix_20261214/m4_base_{k}']
    elif k in ('reload_drum', 'reload_empty_drum'):
        bones_arr, actors_arr, t, dur, src_fps = reload_drum.build_drum_reload(k, fps_out=float(fps))
        bones_arr = bones_arr.astype('f')
        actors_arr = actors_arr.astype('f')
        grips_arr = np.zeros((len(t), 2), dtype='f')
        src_label = 'mw19_drum_empty' if k == 'reload_empty_drum' else 'mw19_drum'
        src_num = -4 if k == 'reload_empty_drum' else -3
        src_layers = []
        aliases = [f'M4DrumContact20260910/approved_grasp + MW19_rhythm/{k}']
    else:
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
            bones_f64, u_idx, delta_idx = index_fit.solve_m4_inspect(bones_arr, actors_arr, t)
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

    # Visibility masks for Magazine A (idx 5) and Reserve Magazine B (idx 6)
    dist_a = norm(actors_arr[:, 5, :3, 3] - actors_arr[:, 0, :3, 3])
    dist_b = norm(actors_arr[:, 6, :3, 3] - actors_arr[:, 0, :3, 3])
    vis_mag = np.stack([dist_a <= 105.0, dist_b <= 105.0], axis=-1)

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
            model='FPSGAME M4A1 (MW19 mg_mike4 R6 · R8 · Game_R4)',
            source=sdata['source'],
            sha256=sdata['sha256'],
            package=sdata['package'],
            base_package=sdata['base_package'],
            hand_rig_basis='True UE5 V9 open-hand rest (bind.npz + open_bind) + NightjarN9/Thumb_R12 distal pad calibration + idle/fire/locomotion rigid hand-gun sync + Game_R4 athletic 1P super_sprint left-arm counter-swing',
            reload_source='Hybrid: Stage 1 M4HK416ReloadFix_20261214 mag-flick eject + Stage 2 MW19 v_mike4 insert & bolt-slap',
            drum_reload_source='Game_R4: Original 140-deg heavy drum whip-toss + deliberate 0.20-0.23s pouch-grab interval + approved 1.00x drum grasp x MW19 non-linear power curves (reload_drum 2.95s / reload_empty_drum 3.35s) + unified 6-DOF camera shake/offset/FOV',
            index_fit_source='R6 Anatomical IndexFit (compact 77mm human length, fuller 1.13x/1.12x cross-section, 18/14 deg natural curve + T_R10_IndexDetail)',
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
    elif (OUT / 'Library.json').exists():
        data = json.loads((OUT / 'Library.json').read_text(encoding='utf8'))
        rec_map = {r['name']: r for r in records}
        data['model'] = 'FPSGAME M4A1 (MW19 mg_mike4 R6 · R8 · Game_R4)'
        data['hand_rig_basis'] = 'True UE5 V9 open-hand rest (bind.npz + open_bind) + NightjarN9/Thumb_R12 distal pad calibration + idle/fire/locomotion rigid hand-gun sync + Game_R4 athletic 1P super_sprint left-arm counter-swing'
        data['drum_reload_source'] = 'Game_R4: Original 140-deg heavy drum whip-toss + deliberate 0.20-0.23s pouch-grab interval + approved 1.00x drum grasp x MW19 non-linear power curves (reload_drum 2.95s / reload_empty_drum 3.35s) + unified 6-DOF camera shake/offset/FOV'
        data['library'] = [rec_map.get(r['name'], r) for r in data['library']]
        (OUT / 'Library.json').write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf8')
        print(f'LIBRARY_PATCHED clips={len(records)} names={list(rec_map.keys())}', flush=True)
