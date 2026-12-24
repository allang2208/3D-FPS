"""Bake the complete 47-clip 60 Hz FPSGAME M24 (`M24_MotionMagazine_Editable.blend` + `M24_CarbonSpine_Fitted.blend`,
sourced from COD MW2019 SP-R 208 `arc9_cod2019_mm_spr208` R6 -> V9 bare arms) animation library
into `Work/M24_MW19_GMod_20261223/Animation/Poses/*.npz` + `Library.json` + `Bind.npz`."""
from pathlib import Path
import sys
import json
import time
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
import m24_contacts

GROUPS = {
    '01_Standard': [
        'draw_first',
        'idle',
        'ads_in',
        'aim_idle',
        'fire_ads',
        'fire_ads_light',
        'ads_out',
        'fire',
        'fire_light',
        'fire_sup',
        'fire_project_snd',
        'fire_last',
        'cycle',
        'cycle_light',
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
        'inspect_xmag',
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
        'hybrid_on',
        'hybrid_off',
        'bipod_in',
        'bipod_out',
        'melee',
        'melee_hit',
        'melee2',
        'melee2_hit',
        'melee3_hit',
        'melee_modstock_hit',
        'melee2_modstock_hit',
    ],
}

TITLES = {
    'draw_first':             '首次装备 · 抬枪推送并闭锁旋转后拉枪机（1.43s）',
    'idle':                   '持枪待机 · M24 栓动狙击步枪稳定呼吸循环',
    'ads_in':                 '进入 6× 瞄具 · 3 点同轴零跳变抬镜（0.37s）',
    'aim_idle':               '6× 镜瞄屏息 · 狙击分划板稳态待机',
    'fire_ads':               '6× 镜瞄击发 + 标准拉栓 · 击发退壳闭锁完整循环（1.73s）',
    'fire_ads_light':         '6× 镜瞄击发 + 碳纤快栓 · 轻量化拉栓完整循环（1.57s）',
    'ads_out':                '退出 6× 瞄具 · 平滑回收腰射待机（0.33s）',
    'fire':                   '腰射开火 + 标准拉栓 · MW19 SP-R 208 原声枪响与拉栓（1.77s）',
    'fire_light':             '腰射开火 + 碳纤快栓 · 轻量化快栓原声（1.60s）',
    'fire_sup':               '【音效试听】加装消音器 · MW19 SP-R 208 消音枪响 + 拉栓',
    'fire_project_snd':       '【音效对比】工程现用 S_M24_Fire.wav + MW19 拉栓声',
    'fire_last':              '末发空仓击发 · 仅后坐回收不拉栓（0.93s）',
    'cycle':                  '独立标准拉栓 · -67.2° 抬柄 + -11cm 后拉退壳（1.50s）',
    'cycle_light':            '独立碳纤快栓 · 轻量化高速拉栓上膛（1.33s）',
    'dryfire':                '空仓击发 · 击针空扣清脆机械反馈（0.73s）',
    'reload':                 '标准战术换弹 · 5 发原厂匣右手稳枪换匣（2.97s）',
    'reload_empty':           '标准空仓换弹 · 开栓抛壳 + 5 发换匣 + 闭锁上膛（3.93s）',
    'inspect':                '武器检视 · 5 发左手卸匣查弹 + 右手拉栓验膛（5.27s）',
    'draw':                   '常规切枪 · 快捷举枪就位（1.13s）',
    'holster':                '常规收枪 · 下落收起（0.80s）',
    'reload_fast':            '快手战术换弹 · 5 发左手双匣疾速切换（2.10s）',
    'reload_fast_empty':      '快手空仓换弹 · 5 发左手双匣速换 + 右手拉栓（3.00s）',
    'reload_xmag':            '扩容战术换弹 · 10 发加长弹匣右手换弹（3.13s）',
    'reload_xmag_empty':      '扩容空仓换弹 · 开栓抛壳 + 10 发换匣 + 闭锁（4.07s）',
    'reload_xmag_fast':       '扩容快手战术 · 10 发左手双匣疾速切换（2.27s）',
    'reload_xmag_fast_empty': '扩容快手空仓 · 10 发左手双匣速换 + 右手拉栓（3.23s）',
    'inspect_xmag':           '扩容武器检视 · 10 发卸匣查弹 + 拉栓验膛（5.27s）',
    'walk_loop':              '慢步 / 蹲步稳定行进循环',
    'jog_loop':               '常规步行（W 键）摆枪循环',
    'jog_out':                '常规步行停步收势',
    'sprint_in':              '进入常规奔跑',
    'sprint_loop':            '常规奔跑循环',
    'sprint_out':             '退出常规奔跑',
    'super_sprint_in':        '进入高位战术冲刺 · 枪口抬升 + 左臂单弧自然松手',
    'super_sprint_loop':      '高位战术冲刺循环 · +76° 抬枪 + 左臂同步步频摆臂',
    'super_sprint_out':       '退出高位战术冲刺 · 左臂单弧无缝接枪',
    'hybrid_on':              '双镜切换 · 6× 主瞄具切换至顶部 1× 红点副瞄（1.10s）',
    'hybrid_off':             '双镜切换 · 顶部 1× 红点副瞄切回 6× 主瞄具（1.03s）',
    'bipod_in':               '脚架展开 · 狙击稳姿架枪就位（0.73s）',
    'bipod_out':              '脚架收起 · 脱离架枪回正（0.77s）',
    'melee':                  '近战猛击 1（原厂托 · 空挥）· 枪托横扫重击（1.30s）',
    'melee_hit':              '近战猛击 1（原厂托 · 命中定格）· 击中目标顿帧停滞（1.47s）',
    'melee2':                 '近战猛击 2（原厂托 · 空挥）· 反手重砸（1.30s）',
    'melee2_hit':             '近战猛击 2（原厂托 · 命中定格）· 反手击中顿帧停滞（1.47s）',
    'melee3_hit':             '近战猛击 3（原厂托 · 命中定格）· 横栏撞击顿帧停滞（1.47s）',
    'melee_modstock_hit':     '近战猛击 1（碳纤脊柱改装托 · 命中定格）· 零穿模直腕适配',
    'melee2_modstock_hit':    '近战猛击 2（碳纤脊柱改装托 · 命中定格）· 碳纤改装托反手重砸',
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

    c_sp = motion.make_clip('sprint_loop')
    t_sp = np.linspace(0.0, float(c_sp.duration), max(2, round(float(c_sp.duration) * 60.0) + 1))
    dst_sp_raw, act_sp, _, gw_sp, vis_sp = motion.get_clip(c_sp, t_sp)
    dst_sp = m24_contacts.apply_m24_contacts('sprint_loop', dst_sp_raw, act_sp, t_sp, cycle_offset=c_sp.cycle_offset)
    dst_sp = super_sprint_arm.apply_sprint_right_arm('sprint_loop', dst_sp, t_sp)
    sp_cache = (t_sp, dst_sp, act_sp, gw_sp, vis_sp)

    c_ss = motion.make_clip('super_sprint_loop')
    t_ss = np.linspace(0.0, float(c_ss.duration), max(2, round(float(c_ss.duration) * 60.0) + 1))
    dst_ss_raw, act_ss, _, gw_ss, vis_ss = motion.get_clip(c_ss, t_ss)
    dst_ss = super_sprint_arm.apply_super_sprint_left_arm('super_sprint_loop', dst_ss_raw, act_ss, t_ss)
    dst_ss = super_sprint_arm.apply_sprint_right_arm('super_sprint_loop', dst_ss, t_ss)
    ss_cache = (t_ss, dst_ss, act_ss, gw_ss, vis_ss)

    rows = []
    for sec_key, items in GROUPS.items():
        for key in items:
            c = motion.make_clip(key)
            dur = float(c.duration)
            if key == 'sprint_loop':
                t, dst, actors, gw, vis_parts = sp_cache
                n = len(t)
            elif key == 'super_sprint_loop':
                t, dst, actors, gw, vis_parts = ss_cache
                n = len(t)
            else:
                n = max(2, round(dur * 60.0) + 1)
                t = np.linspace(0.0, dur, n)
                dst, actors, _, gw, vis_parts = motion.get_clip(c, t)
                if key in ('super_sprint_in', 'super_sprint_out'):
                    dst = super_sprint_arm.apply_super_sprint_left_arm(key, dst, actors, t, loop_ref=(act_ss, t_ss))
                dst = m24_contacts.apply_m24_contacts(key, dst, actors, t, cycle_offset=c.cycle_offset)
                if key in ('sprint_in', 'sprint_out'):
                    dst = super_sprint_arm.apply_sprint_right_arm(key, dst, t, loop_dst=dst_sp)
                elif key in ('super_sprint_in', 'super_sprint_out'):
                    dst = super_sprint_arm.apply_sprint_right_arm(key, dst, t, loop_dst=dst_ss)

            np.savez_compressed(
                CLIPS_DIR / f'{key}.npz',
                t=t.astype('f4'),
                bones=dst.astype('f4'),
                actors=actors.astype('f4'),
                grip_weights=gw.astype('f4'),
                vis_parts=vis_parts.astype(bool),
            )
            if key == 'idle':
                prev_dur = 3.2
            elif key == 'aim_idle':
                prev_dur = 2.4
            elif key == 'super_sprint_loop':
                prev_dur = 2.0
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
                cycle_offset=round(float(c.cycle_offset), 4),
                samples=n,
                hz=60,
            ))
            print(f'BAKED {sec_key:14s} {key:24s} dur={dur:6.3f}s frames={n:4d} vis5=({int(vis_parts[:,0].sum())},{int(vis_parts[:,1].sum())}) vis10=({int(vis_parts[:,2].sum())},{int(vis_parts[:,3].sum())})', flush=True)

    lib = dict(
        weapon='M24 (M24_MotionMagazine_Editable + M24_CarbonSpine_Fitted)',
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
