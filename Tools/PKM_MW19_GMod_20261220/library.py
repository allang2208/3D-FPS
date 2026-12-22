"""Bake all 25 PKM (MW2019 arc9_cod2019_lm_pkm / c_lmg_pkm.mdl) animations at 60 Hz:
- R6 direct skeletal retargeting onto true UE5 V9 open-hand rest + NightjarN9/Thumb_R12
- 55 articulated PKM mechanisms (Cover, Tray, Latch, Charge, InnerCarrier, Trigger, CarryHandle, Dual Boxes/Lids, Dual 21-station Belts)
- Live PKM_CarryHandle-locked right-hand suitcase carry grasp across draw_first, draw, and holster
- Analytical 3-point iron-sight ADS + biomechanical 1P runner's left-arm tactical sprint swing
- Standard (9.70s) & Fast (6.37s) belt-fed reload pairs for side-by-side pacing review."""
from motion import *
import super_sprint_arm
import carry_handle_grasp
import sys, json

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
    '02_ReloadFast': [
        'reload_fast', 'reload_fast_empty',
    ],
    '03_Movement': [
        'walk_loop', 'jog_loop', 'jog_out',
        'sprint_in', 'sprint_loop', 'sprint_out',
        'super_sprint_in', 'super_sprint_loop', 'super_sprint_out',
    ],
    '04_Tactical': [
        'bipod_in', 'bipod_out', 'melee', 'jam_fix',
    ],
}

ALL_KEYS = list(dict.fromkeys(k for sec in GROUPS.values() for k in sec))

TITLES = {
    'draw_first': '首次装备 · 翻提把 + 右手拉机柄上膛',
    'idle': '动态待机',
    'ads_in': '进入机瞄',
    'aim_idle': '机瞄保持 · 三点一线机械瞄具',
    'fire_ads': '机瞄开火',
    'ads_out': '退出机瞄',
    'fire': '腰射开火 · 枪机往复与弹链微震',
    'reload': '战术换弹（标准 9.7s）· 开盖换箱铺弹链',
    'reload_empty': '空仓换弹（标准 9.7s）· 空盘开盖装新弹链',
    'inspect': '武器检视 · 军绿弹箱与 7.62×54R 弹链',
    'draw': '普通拔枪',
    'holster': '普通收枪',
    'reload_fast': '快手战术换弹（6.37s 对照版）',
    'reload_fast_empty': '快手空仓换弹（6.37s 对照版）',
    'walk_loop': '慢步/蹲步循环',
    'jog_loop': '正常步行循环',
    'jog_out': '步行收势',
    'sprint_in': '进入普通冲刺',
    'sprint_loop': '普通冲刺循环',
    'sprint_out': '退出普通冲刺',
    'super_sprint_in': '进入高位战术冲刺',
    'super_sprint_loop': '高位战术冲刺循环 · 左臂同相摆动',
    'super_sprint_out': '退出高位战术冲刺 · 无缝回抓导气管',
    'bipod_in': '脚架展开稳枪',
    'bipod_out': '脚架收起复位',
    'melee': '重机枪枪托猛砸近战',
    'jam_fix': '卡壳拉栓排障',
}

def title(k):
    return TITLES.get(k, k)

def bake_one(k):
    fps = 60
    c = make_clip(k)
    dur = c.duration
    src_fps = c.playback
    src_label = c.label
    src_num = c.num
    src_layers = c.layers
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

    if k in ('draw_first', 'draw', 'holster'):
        bones_arr = carry_handle_grasp.apply_carry_handle_grasp(
            k, bones_arr.astype('d'), actors_arr.astype('d'), t
        ).astype('f')

    if k in ('super_sprint_loop', 'super_sprint_in', 'super_sprint_out'):
        loop_ref = None
        if k != 'super_sprint_loop':
            c_lp = make_clip('super_sprint_loop')
            t_lp = np.linspace(0.0, c_lp.duration, max(2, round(c_lp.duration * fps) + 1))
            _, a_lp, _, _ = get_clip(c_lp, t_lp)
            loop_ref = (a_lp, t_lp)
        bones_arr = super_sprint_arm.apply_super_sprint_left_arm(
            k, bones_arr.astype('d'), actors_arr.astype('d'), t, loop_ref=loop_ref
        ).astype('f')

    vis_parts = compute_part_visibility(k, t).astype(np.uint8)

    np.savez_compressed(
        CLIPS_DIR / f'{k}.npz',
        bones=bones_arr,
        actors=actors_arr,
        t=t.astype('f'),
        vis_parts=vis_parts,
        grip=grips_arr,
    )
    print(f'BAKED {k:20s} dur={dur:6.3f}s  src_fps={src_fps:5.1f}  frames60={len(t):4d}  layers={src_layers}', flush=True)
    return dict(
        name=k,
        title=title(k),
        source=src_label,
        anim_index=src_num,
        layers=src_layers,
        src_rate=src_fps,
        duration=round(float(dur), 6),
        samples=int(len(t)),
        fps=fps,
    )

if __name__ == '__main__':
    cal = load_cal()
    target_keys = sys.argv[1:] or ALL_KEYS
    records = [bake_one(k) for k in target_keys]
    if len(records) == len(ALL_KEYS):
        data = dict(
            model='FPSGAME PKM (SK_PKM_Manny_Modular + AmmoBox30 OliveBox · MW19 arc9_cod2019_lm_pkm R6 · R2)',
            source=sdata['model'],
            sha256=sdata['model_sha256'],
            lua=sdata['lua'],
            lua_sha256=sdata['lua_sha256'],
            package=sdata['package'],
            shared_package=sdata['shared_package'],
            audio_policy='Hybrid: Project Approved S_PKM_Fire.wav for firing + MW19 c_lmg_pkm original mechanical Foley synced to Lua EventTable (48 kHz / 24-bit)',
            hand_rig_basis='True UE5 V9 open-hand rest (bind.npz + open_bind) + NightjarN9/Thumb_R12 distal pad calibration + rigid hand-gun sync + single-arc C2 Bezier super_sprint left-arm counter-swing',
            calibration=cal,
            parts=PART_NAMES,
            tracks=bones,
            source_map={n: lookup(n) for n in bones},
            groups=GROUPS,
            library=records,
        )
        (OUT / 'Library.json').write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf8')
        np.savez(OUT / 'Bind.npz', vertices=ref.astype('f'), weights=wts.astype('f'),
                 bind=bind.astype('f'), scale=float(cal['model_scale']))
        print(f'LIBRARY_DONE clips={len(records)} total_frames={sum(r["samples"] for r in records)} total_sec={sum(r["duration"] for r in records):.2f}s', flush=True)
