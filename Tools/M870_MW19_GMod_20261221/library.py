"""Bake the complete 34-clip 60 Hz FPSGAME M870 Tactical (MW19 Model 680 R6 -> V9 bare arms)
animation library into Work/M870_MW19_GMod_20261221/Animation/Poses/*.npz + Library.json + Bind.npz."""
from pathlib import Path
import sys, json, time
import numpy as np

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name
OUT = WORK / 'Animation'
CLIPS_DIR = OUT / 'Poses'
CLIPS_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(TOOL))
import motion

GROUPS = {
    '01_Standard': [
        'draw_first',
        'idle',
        'ads_in',
        'aim_idle',
        'fire_ads',
        'ads_out',
        'fire',
        'fire_last',
        'pump_cycle',
        'inspect',
        'draw',
        'holster',
        'melee',
    ],
    '02_ReloadTube': [
        'reload_start',
        'reload_loop',
        'reload_end',
        'reload_end_empty',
        'reload_demo_tac',
        'reload_demo_empty',
    ],
    '03_ReloadFast': [
        'reload_start_fast',
        'reload_loop_fast',
        'reload_end_fast',
        'reload_end_empty_fast',
        'reload_fast_demo_tac',
        'reload_fast_demo_empty',
    ],
    '04_Movement': [
        'walk_loop',
        'jog_loop',
        'jog_out',
        'sprint_in',
        'sprint_loop',
        'sprint_out',
        'super_sprint_in',
        'super_sprint_loop',
        'super_sprint_out',
    ],
}

TITLES = {
    'draw_first':             '首次装备 · 抬枪拉泵上膛',
    'idle':                   '持枪待机 · 慢呼吸循环',
    'ads_in':                 '进入机瞄 · 鬼环准星对正',
    'aim_idle':               '机瞄稳态 · 鬼环准星待机',
    'fire_ads':               '机瞄开火 · 击发 + 拉泵抛壳',
    'ads_out':                '退出机瞄 · 回收腰射',
    'fire':                   '腰射开火 · 击发 + 拉泵抛壳',
    'fire_last':              '末发空仓击发 · 仅后坐不拉泵',
    'pump_cycle':             '独立拉泵抛壳循环（中断续泵）',
    'inspect':                '武器检视 · 翻转细察机匣与枪管',
    'draw':                   '普通拔枪 · 快捷举枪就位',
    'holster':                '普通收枪 · 下落收起',
    'melee':                  '近战猛击 · 泵动霰弹枪砸击',
    'reload_start':           '单发装填起势 · 翻转装入第 1 发',
    'reload_loop':            '单发装填循环 · 连续单发压入弹仓',
    'reload_end':             '单发装填战术收势 · 翻回待机',
    'reload_end_empty':       '单发装填空仓收势 · 翻回拉泵上膛',
    'reload_demo_tac':        '【连贯演示】战术装填 3 发完整流程',
    'reload_demo_empty':      '【连贯演示】空仓装填 3 发 + 拉泵上膛',
    'reload_start_fast':      '快手装填起势 · 疾速装入第 1 发',
    'reload_loop_fast':       '快手装填循环 · 高速单发压入',
    'reload_end_fast':        '快手装填战术收势 · 疾速归位',
    'reload_end_empty_fast':  '快手装填空仓收势 · 疾速拉泵上膛',
    'reload_fast_demo_tac':   '【连贯演示】快手战术装填 3 发完整流程',
    'reload_fast_demo_empty': '【连贯演示】快手空仓装填 3 发 + 拉泵',
    'walk_loop':              '慢步 / 蹲步稳定行进循环',
    'jog_loop':               '常规步行（W 键）自然摆枪循环',
    'jog_out':                '常规步行停步收势',
    'sprint_in':              '进入常规奔跑',
    'sprint_loop':            '常规奔跑循环',
    'sprint_out':             '退出常规奔跑',
    'super_sprint_in':        '进入双手高位战术冲刺',
    'super_sprint_loop':      '双手高位战术冲刺循环',
    'super_sprint_out':       '退出双手高位战术冲刺',
}


def main():
    t0 = time.time()
    cal = motion.load_cal()

    np.savez_compressed(
        OUT / 'Bind.npz',
        bind=motion.bind.astype('f4'),
        vertices=motion.ref.astype('f4'),
        weights=motion.wts.astype('f4'),
    )

    rows = []
    for sec_key, items in GROUPS.items():
        for key in items:
            c = motion.make_clip(key)
            dur = float(c.duration)
            n = max(2, round(dur * 60.0) + 1)
            t = np.linspace(0.0, dur, n)
            dst, actors, _, gw, vis_parts = motion.get_clip(c, t)
            np.savez_compressed(
                CLIPS_DIR / f'{key}.npz',
                t=t.astype('f4'),
                bones=dst.astype('f4'),
                actors=actors.astype('f4'),
                grip_weights=gw.astype('f4'),
                vis_parts=vis_parts.astype(bool),
            )
            prev_dur = 4.5 if key == 'idle' else round(dur, 4)
            rows.append(dict(
                name=key,
                title=TITLES[key],
                group=sec_key,
                source_sequence=c.label,
                source_anim_index=c.num,
                duration=round(dur, 6),
                preview_duration=prev_dur,
                samples=n,
                hz=60,
            ))
            print(f'BAKED {sec_key:14s} {key:24s} dur={dur:6.3f}s frames={n:4d} vis_live={int(vis_parts[:,0].sum()):3d} vis_spent={int(vis_parts[:,1].sum()):2d}', flush=True)

    lib = dict(
        weapon='M870 Tactical (SK_M870_V7)',
        source=motion.src['model'],
        package=motion.src['package'],
        sha256=motion.src['model_sha256'],
        lua_sha256=motion.src['lua_sha256'],
        hz=60,
        tracks=motion.bones,
        actors=motion.PART_NAMES,
        calibration=cal,
        groups=GROUPS,
        library=rows,
    )
    (OUT / 'Library.json').write_text(json.dumps(lib, indent=2, ensure_ascii=False), encoding='utf8')
    print(f'LIBRARY_DONE clips={len(rows)} total_frames={sum(r["samples"] for r in rows)} elapsed={time.time()-t0:.1f}s', flush=True)


if __name__ == '__main__':
    main()
