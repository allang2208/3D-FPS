"""Generate visual & contact audit grids for DW715_BasiliskFull_20261221 before final video rendering."""
from pathlib import Path
import shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from film_stage_full import D, Stage, draw, review

review.mkdir(exist_ok=True, parents=True)
artifact_dir = Path('C:/Users/allan/.gemini/antigravity/brain/65818ede-1f12-47eb-b7d7-455af64197dc')

TW, TH = 480, 270
st = Stage(TW, TH, 1.35)
font = ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc', 18)
font_s = ImageFont.truetype('C:/Windows/Fonts/bahnschrift.ttf', 15)

cache = {}


def load_clip(key):
    if key not in cache:
        cache[key] = dict(np.load(D / (key + '.npz')))
    return cache[key]


def idx_at(d, sec):
    step = int(d['frames'][1] - d['frames'][0]) if len(d['frames']) > 1 else 3
    hz = 180.0 / step
    return int(np.clip(round(sec * hz), 0, len(d['frames']) - 1))


def tile(key, sec, mode, label):
    d = load_clip(key)
    i = idx_at(d, sec)
    rgb = draw(st, d, i, mode)
    im = Image.fromarray(rgb)
    dr = ImageDraw.Draw(im)
    dr.rectangle((0, 0, TW, 32), fill=(8, 12, 18))
    dr.text((10, 6), label, font=font, fill=(245, 247, 250))
    dr.text((TW - 10, 8), f't={sec:.2f}s  [{mode}]', font=font_s, fill=(245, 184, 100), anchor='ra')
    return im


def make_grid(rows, out_name):
    canvas = Image.new('RGB', (TW * 4, TH * len(rows)), (12, 16, 22))
    for r_i, row in enumerate(rows):
        for c_i, (k, s, m, lbl) in enumerate(row):
            canvas.paste(tile(k, s, m, lbl), (c_i * TW, r_i * TH))
    p_rev = review / out_name
    canvas.save(p_rev)
    if artifact_dir.is_dir():
        shutil.copy2(p_rev, artifact_dir / out_name)
    print('SAVED_AUDIT', p_rev, flush=True)


# Sheet 1: Spin & Inspect close-up audit
make_grid([
    [
        ('inspect', 0.55, 'fp', 'inspect: 倒转起手'),
        ('inspect', 1.35, 'fp', 'inspect: 倒转翻腕'),
        ('inspect', 3.05, 'fp', 'inspect: 正转回旋'),
        ('inspect', 5.20, 'fp', 'inspect: -78°甩仓检查'),
    ],
    [
        ('inspect', 0.55, 'spin_side', 'inspect 侧面: 食指/护圈'),
        ('inspect', 1.35, 'spin_side', 'inspect 侧面: 枪柄净空'),
        ('inspect', 3.05, 'spin_top', 'inspect 俯侧: 掌心/枪身'),
        ('inspect', 5.20, 'barrel', 'inspect 特写: 转轮外摆'),
    ],
    [
        ('inspect_empty', 0.65, 'fp', 'inspect_empty: 首次转枪'),
        ('inspect_empty', 2.85, 'fp', 'inspect_empty: 侧转1'),
        ('inspect_empty', 4.35, 'spin_side', 'inspect_empty 侧面: 侧转2'),
        ('inspect_empty', 6.10, 'fp', 'inspect_empty: 持枪端详'),
    ],
], 'DW715_Full_Spin_Inspect_Audit.png')

# Sheet 2: Core Stance, ADS, Recoil, Reload Seam & Locomotion audit
make_grid([
    [
        ('idle', 1.50, 'fp', 'idle: 25.67s呼吸待机'),
        ('ads_in', 0.17, 'fp', 'ads_in: 抬枪弧线中段'),
        ('aim_idle', 1.50, 'fp', 'aim_idle: 机械瞄具对准'),
        ('fire_ads', 0.06, 'fp', 'fire_ads: 瞄准开火峰值'),
    ],
    [
        ('charge_hip', 0.083, 'thumb', 'charge_hip 末帧: 击锤全扣'),
        ('fire', 0.05, 'fp', 'fire: 击锤释放+上跳'),
        ('fire', 0.03, 'thumb', 'fire 机构: 击锤撞击+扳机'),
        ('existing_reload_demo', 2.25, 'fp', '现有快装器换弹(保留衔接)'),
    ],
    [
        ('walk_loop', 0.90, 'fp', 'walk_loop: 步行摆动'),
        ('jog_loop', 0.60, 'fp', 'jog_loop: 慢跑摆动'),
        ('sprint_loop', 0.55, 'fp', 'sprint_loop: 奔跑姿态'),
        ('super_sprint_loop', 0.50, 'fp', 'super_sprint_loop: 战术冲刺'),
    ],
], 'DW715_Full_KeyStates_Audit.png')

# Sheet 3: ADS Level Sight Alignment & Forearm Continuity Strip (0..100% ads_in -> aim_idle -> fire_ads -> ads_out)
make_grid([
    [
        ('ads_in', 0.00, 'fp', 'ads_in 0% (f=0 hip)'),
        ('ads_in', 0.06, 'fp', 'ads_in 18% (无抽动)'),
        ('ads_in', 0.17, 'fp', 'ads_in 50% (弧线中段)'),
        ('ads_in', 0.28, 'fp', 'ads_in 85% (收拢准星)'),
    ],
    [
        ('ads_in', 0.333, 'fp', 'ads_in 100% (末帧回正)'),
        ('aim_idle', 0.50, 'fp', 'aim_idle: 0° 水平居中准星'),
        ('charge_ads', 0.083, 'fp', 'charge_ads: 瞄准扣击锤'),
        ('ads_out', 0.17, 'fp', 'ads_out 50% (平滑退镜)'),
    ],
], 'DW715_ADS_Transition_Strip.png')
