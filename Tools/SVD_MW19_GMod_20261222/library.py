"""Bake the complete 34-clip 60 Hz FPSGAME SVD Dragunov (MW19 Dragunov R6 -> V9 bare arms)
animation library into Work/SVD_MW19_GMod_20261222/Animation/Poses/*.npz + Library.json + Bind.npz.
Covers Standard, Fast Sleight-of-Hand (dual-mag swap), 20-rd Extended Magazine (SM_SVD_ext_mag),
Movement (with C2 Bezier super-sprint left-arm counter-swing), and Tactical Bipod/Melee."""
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
import super_sprint_arm
import svd_mag_grasp
import svd_r3_contacts

GROUPS = {
    '01_Standard': [
        'draw_first',
        'idle',
        'ads_in',
        'aim_idle',
        'fire_ads',
        'ads_out',
        'fire',
        'fire_sup',
        'fire_project_snd',
        'dryfire',
        'reload',
        'reload_empty',
        'inspect',
        'draw',
        'holster',
    ],
    '02_ReloadFast': [
        'reload_fast',
        'reload_fast_empty',
    ],
    '03_ReloadXMag': [
        'reload_xmag',
        'reload_xmag_empty',
        'reload_xmag_fast',
        'reload_xmag_fast_empty',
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
    '05_Tactical': [
        'bipod_in',
        'bipod_out',
        'melee',
        'melee2',
        'melee_modstock',
        'melee2_modstock',
    ],
}

TITLES = {
    'draw_first':             '首次装备 · 抬枪拉动右侧拉机柄上膛',
    'idle':                   '持枪待机 · 狙击步枪稳定呼吸循环',
    'ads_in':                 '进入开镜 · PSO-1 瞄准镜光轴对正',
    'aim_idle':               '开镜屏息 · PSO-1 稳态待机',
    'fire_ads':               '开镜击发 · PSO-1 后坐与枪机往复',
    'ads_out':                '退出开镜 · 回收腰射待机',
    'fire':                   '腰射开火 · MW19 SVD 原声枪响 + 枪机后坐',
    'fire_sup':               '【音效试听】MW19 SVD 消音枪响',
    'fire_project_snd':       '【音效对比】工程现用 S_SVD_Fire_01 枪声',
    'dryfire':                '空仓击发 · 扣扳机空响',
    'reload':                 '标准战术换弹 · 10 发原厂弹匣（3.57s）',
    'reload_empty':           '标准空仓换弹 · 抛匣 + 空仓挂机拉栓（4.57s）',
    'inspect':                '武器检视 · 翻转细察机匣与 PSO-1 镜身',
    'draw':                   '常规切枪 · 快捷举枪就位',
    'holster':                '常规收枪 · 下落收起',
    'reload_fast':            '快手战术换弹 · 10 发双匣交错速换（2.20s）',
    'reload_fast_empty':      '快手空仓换弹 · 双匣顶退 + 疾速拉栓（2.80s）',
    'reload_xmag':            '扩容战术换弹 · 20 发加长弹匣（3.57s）',
    'reload_xmag_empty':      '扩容空仓换弹 · 20 发抛匣 + 拉栓（4.57s）',
    'reload_xmag_fast':       '扩容快手战术 · 20 发双匣交错速换（2.20s）',
    'reload_xmag_fast_empty': '扩容快手空仓 · 20 发双匣顶退 + 拉栓（2.80s）',
    'walk_loop':              '慢步 / 蹲步稳定行进循环',
    'jog_loop':               '常规步行（W 键）摆枪循环',
    'jog_out':                '常规步行停步收势',
    'sprint_in':              '进入常规奔跑',
    'sprint_loop':            '常规奔跑循环',
    'sprint_out':             '退出常规奔跑',
    'super_sprint_in':        '进入高位战术冲刺 · 左臂单弧自然松手',
    'super_sprint_loop':      '高位战术冲刺循环 · 左臂自然跑动摆臂',
    'super_sprint_out':       '退出高位战术冲刺 · 左臂单弧无缝接枪',
    'bipod_in':               '架枪 / 落地缓冲入位',
    'bipod_out':              '收枪起立复位',
    'melee':                  '近战猛击 1（原厂托）· 狙击枪横扫重击',
    'melee2':                 '近战猛击 2（原厂托）· 枪托反手砸击',
    'melee_modstock':         '近战猛击 1（改装后托适配）· 通用改装后托抓握位',
    'melee2_modstock':        '近战猛击 2（改装后托适配）· 枪托反手砸击抓握位',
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

    # Pre-bake super_sprint_loop first so super_sprint_in & super_sprint_out share exact stride phase & 0.000 cm seams!
    c_ss = motion.make_clip('super_sprint_loop')
    t_ss = np.linspace(0.0, float(c_ss.duration), max(2, round(float(c_ss.duration) * 60.0) + 1))
    dst_ss_raw, act_ss, _, gw_ss, vis_ss = motion.get_clip(c_ss, t_ss)
    dst_ss = super_sprint_arm.apply_super_sprint_left_arm('super_sprint_loop', dst_ss_raw, act_ss, t_ss)
    ss_cache = (t_ss, dst_ss, act_ss, gw_ss, vis_ss)

    rows = []
    for sec_key, items in GROUPS.items():
        for key in items:
            c = motion.make_clip(key)
            dur = float(c.duration)
            if key == 'super_sprint_loop':
                t, dst, actors, gw, vis_parts = ss_cache
                n = len(t)
            else:
                n = max(2, round(dur * 60.0) + 1)
                t = np.linspace(0.0, dur, n)
                dst, actors, _, gw, vis_parts = motion.get_clip(c, t)
                if key in ('super_sprint_in', 'super_sprint_out'):
                    dst = super_sprint_arm.apply_super_sprint_left_arm(key, dst, actors, t, loop_ref=(act_ss, t_ss))
                elif key.startswith('reload'):
                    dst = svd_mag_grasp.apply_svd_mag_grasp(key, dst, actors, t)
                dst = svd_r3_contacts.apply_svd_r3_contacts(key, dst, actors, t)

            np.savez_compressed(
                CLIPS_DIR / f'{key}.npz',
                t=t.astype('f4'),
                bones=dst.astype('f4'),
                actors=actors.astype('f4'),
                grip_weights=gw.astype('f4'),
                vis_parts=vis_parts.astype(bool),
            )
            if key == 'idle':
                prev_dur = 3.5
            elif key == 'super_sprint_loop':
                prev_dur = 3.0
            else:
                prev_dur = round(dur, 4)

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
            print(f'BAKED {sec_key:14s} {key:24s} dur={dur:6.3f}s frames={n:4d} vis10=({int(vis_parts[:,0].sum())},{int(vis_parts[:,1].sum())}) vis20=({int(vis_parts[:,2].sum())},{int(vis_parts[:,3].sum())})', flush=True)

    lib = dict(
        weapon='SVD Dragunov (SK_SVD_ModularStock + SM_SVD_ext_mag)',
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
