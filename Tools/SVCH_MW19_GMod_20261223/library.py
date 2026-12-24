"""Bake the complete 33-clip 60 Hz FPSGAME SVCh (`SK_SVCH_RealFoldingSights` + `SM_SVCH_Magazine10`
+ `SM_SVCH_Magazine20`, sourced from MW19 FN SCAR 17 `mg_scharlie` R6 -> V9 bare arms) animation library
into `Work/SVCH_MW19_GMod_20261223/Animation/Poses/*.npz` + `Library.json` + `Bind.npz`."""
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
import svch_contacts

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
        'fire_sup',
        'fire_project_snd',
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
        'melee',
        'melee_hit',
        'melee2',
        'melee2_hit',
        'melee_modstock',
        'melee_modstock_hit',
        'melee2_modstock',
        'melee2_modstock_hit',
    ],
}

TITLES = {
    'draw_first':             '首次装备 · 左手直拉左侧拉机柄上膛',
    'idle':                   '持枪待机 · 现代精确射手步枪呼吸循环',
    'ads_in':                 '进入机瞄 · 真实折叠机瞄 3 点同轴对正',
    'aim_idle':               '机瞄屏息 · 折叠觇孔稳态待机',
    'fire_ads':               '机瞄击发 · 7.62×54R 后坐与左侧枪机往复',
    'ads_out':                '退出机瞄 · 回收腰射待机',
    'fire':                   '腰射开火 · MW19 SCAR-17 7.62 原声枪响',
    'fire_last':              '末发空仓挂机 · 左侧拉机柄与枪机后锁',
    'fire_sup':               '【音效试听】MW19 SCAR-17 消音枪响',
    'fire_project_snd':       '【音效对比】工程现用 S_SVCH_Fire_01 枪声',
    'reload':                 '标准战术换弹 · 10 发原厂双匣留匣切换（2.57s）',
    'reload_empty':           '标准空仓换弹 · 10 发抛匣 + 左手拍击空仓释放（2.97s）',
    'inspect':                '武器检视 · 翻转细察左侧拉机柄与机匣细节',
    'draw':                   '常规切枪 · 快捷举枪就位',
    'holster':                '常规收枪 · 下落收起',
    'reload_fast':            '快手战术换弹 · 10 发疾速落匣插装（1.80s）',
    'reload_fast_empty':      '快手空仓换弹 · 10 发疾速插匣 + 左手拍击释放（2.17s）',
    'reload_xmag':            '扩容战术换弹 · 20 发加长双匣留匣切换（2.57s）',
    'reload_xmag_empty':      '扩容空仓换弹 · 20 发抛匣 + 左手拍击释放（2.97s）',
    'reload_xmag_fast':       '扩容快手战术 · 20 发疾速落匣插装（1.80s）',
    'reload_xmag_fast_empty': '扩容快手空仓 · 20 发疾速插匣 + 左手拍击释放（2.17s）',
    'walk_loop':              '慢步 / 蹲步稳定行进循环',
    'jog_loop':               '常规步行（W 键）摆枪循环',
    'jog_out':                '常规步行停步收势',
    'sprint_in':              '进入常规奔跑',
    'sprint_loop':            '常规奔跑循环',
    'sprint_out':             '退出常规奔跑',
    'super_sprint_in':        '进入高位战术冲刺 · 左臂单弧自然松手',
    'super_sprint_loop':      '高位战术冲刺循环 · 左臂自然跑动摆臂',
    'super_sprint_out':       '退出高位战术冲刺 · 左臂单弧无缝接枪',
    'melee':                  '近战猛击 1（原厂折叠托 · 空挥）· 精确步枪横扫重击',
    'melee_hit':              '近战猛击 1（原厂折叠托 · 命中定格）· 击中目标顿帧停滞',
    'melee2':                 '近战猛击 2（原厂折叠托 · 空挥）· 枪托反手砸击',
    'melee2_hit':             '近战猛击 2（原厂折叠托 · 命中定格）· 枪托击中顿帧停滞',
    'melee_modstock':         '近战猛击 1（改装后托 · 空挥）· 兼容传说战术托/狙击镂空托',
    'melee_modstock_hit':     '近战猛击 1（改装后托 · 命中定格）· 击中目标顿帧停滞',
    'melee2_modstock':        '近战猛击 2（改装后托 · 空挥）· 改装后托反手砸击',
    'melee2_modstock_hit':    '近战猛击 2（改装后托 · 命中定格）· 改装后托击中顿帧停滞',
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
    dst_sp = super_sprint_arm.apply_sprint_right_arm('sprint_loop', dst_sp_raw, t_sp)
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
                if key in ('sprint_in', 'sprint_out'):
                    dst = super_sprint_arm.apply_sprint_right_arm(key, dst, t, loop_dst=dst_sp)
                elif key in ('super_sprint_in', 'super_sprint_out'):
                    dst = super_sprint_arm.apply_super_sprint_left_arm(key, dst, actors, t, loop_ref=(act_ss, t_ss))
                    dst = super_sprint_arm.apply_sprint_right_arm(key, dst, t, loop_dst=dst_ss)
                dst = svch_contacts.apply_svch_contacts(key, dst, actors, t)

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
        weapon='SVCh (SK_SVCH_RealFoldingSights + SM_SVCH_Magazine10 + SM_SVCH_Magazine20)',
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
