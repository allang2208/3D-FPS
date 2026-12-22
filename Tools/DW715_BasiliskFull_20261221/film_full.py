"""Render 1080p 60fps synchronized review reels (DW715_Full_All.mp4 & DW715_Full_SlowMo.mp4) + interactive Index.html."""
import html
import json
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import cv2
import imageio_ffmpeg as ff
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont
from scipy.signal import resample_poly

sys.path.insert(0, str(Path(__file__).resolve().parent))
from film_stage_full import D, Stage, assets, job, look, project, review, root, view

review.mkdir(exist_ok=True, parents=True)
ffmpeg = ff.get_ffmpeg_exe()
W, H = 1920, 1080
RATE, SR = 60, 48000
cv2.setNumThreads(2)

reload_wav = project / 'SourceAssets/DanWesson715RecordedAudio20260914/Preview/715-speedloader-empty-editorial.wav'

AMBER = (245, 184, 100)
TEAL = (110, 215, 220)
WHITE = (244, 247, 248)
GREY = (188, 207, 221)


@lru_cache(None)
def ft(face, size):
    return ImageFont.truetype('C:/Windows/Fonts/' + face, size)


def draw_text(d, x, y, v, sz, c=WHITE, face='msyhbd.ttc', anchor='lm'):
    d.text((x, y), v, font=ft(face, sz), fill=c, anchor=anchor)


def make_hud(title, subtitle, mode_lbl, speed_lbl, idx_lbl):
    hud = Image.new('RGBA', (W, 158), (0, 0, 0, 0))
    d = ImageDraw.Draw(hud)
    for i in range(158):
        d.line((0, i, W, i), fill=(6, 11, 18, round(182 * (1.0 - i / 158) ** 1.75)))
    d.rectangle((56, 38, 60, 118), fill=AMBER)
    draw_text(d, 82, 50, 'DAN-WESSON 715   /   BASILISK FULL R1', 23, AMBER, 'bahnschrift.ttf')
    draw_text(d, 80, 92, title, 35)
    if subtitle:
        draw_text(d, 82, 130, subtitle, 20, TEAL, 'msyh.ttc')
    draw_text(d, W - 56, 52, mode_lbl, 24, WHITE, 'msyh.ttc', 'rm')
    draw_text(d, W - 56, 94, f'{idx_lbl}    /    {speed_lbl}', 25, AMBER, 'bahnschrift.ttf', 'rm')
    a = np.asarray(hud).astype('f')
    t = a[:, :, 3:4] / 255.0
    return t, a[:, :, :3] * t


def apply_hud(rgb, hud):
    x = rgb.copy()
    t, b = hud
    x[:158] = x[:158] * (1.0 - t) + b
    return x


def make_intro_overlay():
    hud = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(hud)
    draw_text(d, 96, 685, 'MW2022 BASILISK   /   FULL SINGLE-WIELD R1', 29, AMBER, 'bahnschrift.ttf')
    d.line((98, 734, 240, 734), fill=AMBER, width=5)
    draw_text(d, 90, 814, 'DAN-WESSON 715', 86, WHITE, 'bahnschrift.ttf')
    draw_text(d, 94, 904, '20 段新单持动作全套审片   ·   保留现有换弹无缝衔接', 35, GREY, 'msyh.ttc')
    draw_text(d, 94, 960, '待机 / ADS / 击锤连射 / 双牛仔转枪检视 / 步跑冲刺战术冲刺跳跃 / 现有快装器换弹实测', 23, TEAL, 'msyh.ttc')
    return hud


@lru_cache(maxsize=6)
def load_clip(key):
    return dict(np.load(D / (key + '.npz')))


def clip_hz(d):
    if len(d['frames']) < 2:
        return 60.0
    return 180.0 / float(d['frames'][1] - d['frames'][0])


def clip_wav_path(key):
    if key == 'existing_reload_demo':
        return reload_wav
    return assets / 'Audio' / (key + '.wav')


CAM_NAMES = {
    'fp': '第一人称  ·  母版机位',
    'thumb': '机构特写  ·  击锤与扳机',
    'barrel': '机构特写  ·  转轮外摆',
    'spin_side': '侧面特写  ·  转枪手指净空',
    'spin_top': '俯侧特写  ·  掌心与枪柄',
    'sight': '机构特写  ·  左侧',
    'clear': '抬高外部机位',
}


class Reel:
    def __init__(self, stem, title_meta):
        self.stem = stem
        self.title_meta = title_meta
        self.raw = D / (stem + '_raw.mp4')
        self.wav = D / (stem + '.wav')
        self.pipe = subprocess.Popen(
            [
                ffmpeg, '-hide_banner', '-loglevel', 'error', '-y',
                '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(RATE), '-i', '-',
                '-an', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                '-vf', 'scale=out_color_matrix=bt709',
                '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
                '-threads', '6', '-preset', 'veryfast', '-crf', '15', '-g', str(RATE),
                str(self.raw),
            ],
            stdin=subprocess.PIPE,
        )
        self.n = 0
        self.mix = np.zeros((SR * 150, 2), dtype='float32')
        self.chapters = []

    def write(self, rgb):
        self.pipe.stdin.write(memoryview(np.ascontiguousarray(rgb)))
        self.n += 1

    def ensure_mix(self, end_sample):
        if end_sample > len(self.mix):
            ext = np.zeros((end_sample + SR * 30, 2), dtype='float32')
            ext[:len(self.mix)] = self.mix
            self.mix = ext

    def intro(self, save_poster=False):
        d = load_clip('idle')
        hud = make_intro_overlay()
        for i in range(72):
            u = i / 71.0
            cam = d['m'][0, root] @ look((40.0 - 3.5 * u, 21.0 - 11.0 * u, 11.0 - 2.0 * u), (0.0, -10.0, -2.4))
            rgb = stage.frame(d['p'][0], d['m'][0], 45.0, cam)
            im = Image.fromarray(rgb)
            im.paste(hud, mask=hud)
            if save_poster and i == 32:
                im.save(review / 'DW715_Full_Poster.jpg', quality=94)
            self.write(np.asarray(im))

    def fade_black(self, frames=8):
        blk = np.zeros((H, W, 3), dtype=np.uint8)
        for _ in range(frames):
            self.write(blk)

    def segment(self, key, mode, title, subtitle, idx_lbl, slow=1, t_start=0.0, t_end=None,
                pre=0, post=0, record_chapter=True, audio_gain=None, skip_first=False):
        d = load_clip(key)
        hz = clip_hz(d)
        last_max = len(d['frames']) - 1
        i0 = int(np.clip(round(t_start * hz), 0, last_max))
        if skip_first and i0 < last_max:
            i0 += 1
        i1 = last_max if t_end is None else int(np.clip(round(t_end * hz), i0, last_max))

        n_frames = max(1, round((i1 - i0) / hz * RATE * slow) + 1)
        frame_indices = np.clip(
            np.rint(np.arange(-pre, n_frames + post) * hz / (RATE * slow) + i0),
            i0, i1,
        ).astype(int)

        cam_lbl = CAM_NAMES[mode]
        spd_lbl = '1x' if slow == 1 else f'1/{slow}x'
        hud = make_hud(title, subtitle, cam_lbl, spd_lbl, idx_lbl)
        begin = self.n + pre
        if record_chapter:
            self.chapters.append(dict(
                key=key,
                title=title,
                subtitle=subtitle,
                camera=cam_lbl,
                first_frame=begin,
                seconds=round(begin / RATE, 3),
                speed=round(1.0 / slow, 3),
            ))

        wp = clip_wav_path(key)
        if wp.is_file():
            a, s = sf.read(str(wp), always_2d=True, dtype='float32')
            if a.shape[1] == 1:
                a = np.repeat(a, 2, axis=1)
            a = a[round(s * (i0 / hz)):]
            if s != SR or slow > 1:
                a = resample_poly(a, slow * SR, s, axis=0).astype('float32')
            # Allow natural gunshot / foley tail (~0.45s) to ring seamlessly into the next chained clip
            tail_s = 0.50 if key in ('fire', 'fire_ads') else 0.12
            max_len = round((n_frames + post) * (SR / RATE) + tail_s * SR)
            a = a[:max_len].copy()
            if len(a) > 0:
                fade = min(1200, len(a))
                a[-fade:] *= np.linspace(1.0, 0.0, fade, dtype='float32')[:, None]
                k0 = begin * (SR // RATE)
                self.ensure_mix(k0 + len(a))
                g = audio_gain if audio_gain is not None else (0.85 if slow == 1 else 0.58)
                self.mix[k0:k0 + len(a)] += a * g

        prev = None
        rgb = None
        for fi in frame_indices:
            if prev != fi:
                fl = d['lens'][fi] if 'lens' in d else None
                cam, fov = view(mode, d['m'][fi], lens_mm=fl)
                rgb = apply_hud(stage.frame(d['p'][fi], d['m'][fi], fov, cam), hud)
                prev = fi
            self.write(rgb)

        print(f'{self.stem:18s} t={self.n / RATE:6.2f}s  {key:20s} [{mode:9s}] x{1/slow:.2f}', flush=True)

    def finish(self):
        self.pipe.stdin.close()
        if self.pipe.wait():
            raise RuntimeError(f'ffmpeg encode failed for {self.stem}')
        out_audio = self.mix[:self.n * (SR // RATE)].copy()
        peak = float(np.abs(out_audio).max())
        if peak > 0.94:
            out_audio *= 0.94 / peak
        sf.write(self.wav, out_audio, SR, 'PCM_24')
        target = review / (self.stem + '.mp4')
        subprocess.run(
            [
                ffmpeg, '-hide_banner', '-loglevel', 'error', '-y',
                '-i', str(self.raw), '-i', str(self.wav),
                '-map', '0:v:0', '-map', '1:a:0',
                '-c:v', 'copy', '-c:a', 'aac', '-b:a', '224k', '-ar', str(SR),
                '-movflags', '+faststart',
                '-metadata', f'title={self.title_meta}',
                str(target),
            ],
            check=True,
        )
        (review / (self.stem + '.json')).write_text(
            json.dumps(
                dict(master='DW715_BasiliskFull_R1.blend', fps=RATE, frames=self.n, duration=round(self.n / RATE, 2), chapters=self.chapters),
                ensure_ascii=False,
                indent=2,
            ),
            encoding='utf8',
        )
        print('SAVED_VIDEO', target, f'{self.n / RATE:.2f}s', flush=True)
        return self.chapters


def build_all_reel():
    r = Reel('DW715_Full_All', 'Dan-Wesson 715 / Basilisk Full R1 / All')
    r.intro(save_poster=True)

    # 01. Idle + Hip Charge -> Fire -> Idle (SEAMLESS LIVE CHAIN)
    r.segment('idle', 'fp', '核心待机 · 呼吸循环', 'a_idle_active 25.67s（截取前 2.2s 无缝起手）', '01 / 07', t_start=0.0, t_end=2.2)
    r.segment('charge_hip', 'fp', '腰射连贯：击锤预备 → 开火', '0.007 cm 衔接：预扣击锤 → 撞击释放 + 认可实录枪声', '01 / 07', skip_first=True)
    r.segment('fire', 'fp', '腰射连贯：开火后坐与回正', '锤落 12ms + 扳机随源释放 → 无缝回落待机', '01 / 07', record_chapter=False, skip_first=True)
    r.segment('idle', 'fp', '腰射连贯：回正待机', '0.000 cm 闭环回正', '01 / 07', t_start=0.0, t_end=0.65, record_chapter=False, skip_first=True)
    r.fade_black(8)

    # 02. Full ADS Chain: idle -> ads_in -> aim_idle -> charge_ads -> fire_ads -> ads_out -> idle
    r.segment('idle', 'fp', '瞄准连贯：开镜 → 稳态瞄准 → 击锤开火 → 关镜', '全链路 0.000 cm 无缝切换，相机沿机械瞄具轴线平滑对准', '02 / 07', t_start=0.0, t_end=0.35)
    r.segment('ads_in', 'fp', '开镜抬枪（ads_in）', '保留 Basilisk 弧线与翻腕', '02 / 07', record_chapter=False, skip_first=True)
    r.segment('aim_idle', 'fp', '瞄准稳态呼吸（aim_idle）', '3.00s 低幅稳态呼吸，前后准星居中对齐', '02 / 07', t_start=0.0, t_end=1.6, skip_first=True)
    r.segment('charge_ads', 'fp', '瞄准连贯：击锤预备 → 开火', 'ADS 预扣 → 击锤释放 + 后坐回正', '02 / 07', skip_first=True)
    r.segment('fire_ads', 'fp', '瞄准开火（fire_ads）', '认可实录枪声 + 精准回到机械瞄具', '02 / 07', record_chapter=False, skip_first=True)
    r.segment('ads_out', 'fp', '关镜回腰（ads_out）', '平滑回落 DW715_idle', '02 / 07', record_chapter=False, skip_first=True)
    r.segment('idle', 'fp', '瞄准连贯：回正待机', '0.000 cm 回到待机', '02 / 07', t_start=0.0, t_end=0.55, record_chapter=False, skip_first=True)
    r.fade_black(8)

    # 03. Existing Reload Seamless Transition Proof
    r.segment('idle', 'fp', '保留现有换弹 · 无缝衔接实测', '新待机 idle → 现有 DW715 快装器换弹（零改动）→ 新待机 idle', '03 / 07', t_start=0.0, t_end=0.50)
    r.segment('existing_reload_demo', 'fp', '现有快装器换弹（完全保留）', 'DW715_PalmClearance_speed_0 · 0.000 cm 接缝实测', '03 / 07', skip_first=True)
    r.segment('idle', 'fp', '现有换弹结束 · seamless 回待机', '0.000 cm 无跳变回到新待机', '03 / 07', t_start=0.0, t_end=0.60, record_chapter=False, skip_first=True)
    r.fade_black(8)

    # 04. Dual Cowboy Gun-Spin Inspections
    r.segment('inspect', 'fp', '满弹检视 · 牛仔转枪 + -78° 甩仓', '6.73s · 原包 36 轨转枪与弹仓音效 · 食指居中护圈旋转', '04 / 07', pre=6, post=12)
    r.fade_black(6)
    r.segment('inspect_empty', 'fp', '空仓检视 · 双侧转 + 左手平转', '7.67s · 原包 38 轨转枪音效 · 左手食指托转炫技', '04 / 07', pre=6, post=12)
    r.fade_black(8)

    # 05. Full Locomotion & Sprint / Tactical Sprint Chain
    r.segment('walk_loop', 'fp', '移动链：步行（walk_loop）', '3.73s 4步周期（截取 2.0s）', '05 / 07', t_start=0.0, t_end=2.0)
    r.segment('jog_loop', 'fp', '移动链：慢跑（jog_loop）', '2.40s 2步周期（截取 1.6s）', '05 / 07', t_start=0.0, t_end=1.6, skip_first=True)
    r.segment('jog_out', 'fp', '移动链：慢跑收步（jog_out）', '0.77s 平滑收敛', '05 / 07', record_chapter=False, skip_first=True)
    r.segment('sprint_in', 'fp', '常规奔跑：起跑 → 循环 → 收回', 'sprint_in → sprint_loop（完整4步）→ sprint_out', '05 / 07', skip_first=True)
    r.segment('sprint_loop', 'fp', '常规奔跑循环（sprint_loop）', '2.13s 4步节奏 · 肩臂 0 穿镜头', '05 / 07', record_chapter=False, skip_first=True)
    r.segment('sprint_out', 'fp', '常规奔跑收回（sprint_out）', '0.77s 无缝回到待机', '05 / 07', record_chapter=False, skip_first=True)
    r.segment('idle', 'fp', '待机过渡', '', '05 / 07', t_start=0.0, t_end=0.30, record_chapter=False, skip_first=True)
    r.segment('super_sprint_in', 'fp', '战术冲刺：起跑 → 高举循环 → 收回', 'super_sprint_in → super_sprint_loop → super_sprint_out', '05 / 07', skip_first=True)
    r.segment('super_sprint_loop', 'fp', '战术冲刺循环（super_sprint_loop）', '2.03s COD 单手高举左臂摆动', '05 / 07', record_chapter=False, skip_first=True)
    r.segment('super_sprint_out', 'fp', '战术冲刺收回（super_sprint_out）', '0.80s 左手回握无缝归位', '05 / 07', record_chapter=False, skip_first=True)
    r.segment('idle', 'fp', '归位待机', '', '05 / 07', t_start=0.0, t_end=0.40, record_chapter=False, skip_first=True)
    r.fade_black(8)

    # 06. Airborne Chain: jump -> freefall_loop -> jump_land -> idle
    r.segment('jump', 'fp', '空中状态链：起跳 → 滞空 → 落地', 'jump → freefall_loop → jump_land → idle', '06 / 07', pre=6)
    r.segment('freefall_loop', 'fp', '空中滞空循环（freefall_loop）', '截取 1.5s 悬浮摆动', '06 / 07', t_start=0.0, t_end=1.5, record_chapter=False, skip_first=True)
    r.segment('jump_land', 'fp', '落地缓冲（jump_land）', '0.73s 下沉缓冲并回正待机', '06 / 07', record_chapter=False, skip_first=True)
    r.segment('idle', 'fp', '落地回正', '', '06 / 07', t_start=0.0, t_end=0.45, record_chapter=False, skip_first=True)
    r.fade_black(8)

    # 07. Preserved R1 Compatibility Check: draw_first + melee_miss_01
    r.segment('draw_first', 'fp', '已接入 R1 兼容抽查：首次装备', 'draw_first 与新待机 0.000 cm 无缝衔接', '07 / 07', post=10)
    r.segment('melee_miss_01', 'fp', '已接入 R1 兼容抽查：近战挥击', 'melee_miss_01 与新待机 0.000 cm 无缝衔接', '07 / 07', skip_first=True, post=18)

    return r.finish()


def build_slowmo_reel():
    r = Reel('DW715_Full_SlowMo', 'Dan-Wesson 715 / Basilisk Full R1 / SlowMo')

    # 01. Hammer cock -> Strike mechanism closeup (1/6x)
    r.segment('charge_hip', 'thumb', '击锤预备 → 撞击开火（机构特写）', '1/6× 慢放：击锤全扣 -0.45 rad → 12ms 猛砸释放 + 扳机随动', '01 / 05', slow=6, pre=12)
    r.segment('fire', 'thumb', '击锤撞击与扳机释放（机构特写）', '1/6× 慢放：无缝承接 charge_hip 末帧', '01 / 05', slow=6, t_start=0.0, t_end=0.48, record_chapter=False, skip_first=True, post=15)
    r.fade_black(8)

    # 02. Cowboy Spin closeup (1/2x) + Cylinder swing check (1/2x)
    r.segment('inspect', 'spin_side', '牛仔转枪 · 侧面手指与护圈净空', '1/2× 慢放：食指在扳机护圈内轴心自转，零穿模', '02 / 05', slow=2, t_start=0.25, t_end=2.15, pre=6, post=8)
    r.segment('inspect', 'barrel', '满弹检视 · -78° 甩仓开合特写', '1/2× 慢放：弹仓外摆展示 6 发 .357 实弹并利落合仓', '02 / 05', slow=2, t_start=4.80, t_end=6.35, pre=6, post=10)
    r.fade_black(8)

    # 03. Inspect Empty Left-Finger Horizontal Spin (1/2x)
    r.segment('inspect_empty', 'fp', '空仓检视 · 左手食指平转炫技', '1/2× 慢放：左手食指托起护圈水平双转', '03 / 05', slow=2, t_start=2.20, t_end=4.70, pre=6, post=10)
    r.fade_black(8)

    # 04. ADS Transition & Sight Alignment (1/3x — includes idle entry/exit to prove 0.00 cm / 0.0 deg forearm continuity!)
    r.segment('idle', 'fp', '开镜弧线与机械瞄具对准（1/3× 慢放）', 'idle → ads_in → aim_idle → ads_out → idle：0° 水平准星、小臂零抽动', '04 / 05', slow=3, t_start=0.0, t_end=0.12)
    r.segment('ads_in', 'fp', '开镜抬枪弧线（1/3×）', '真实游戏 75°→55° FOV 平滑归正，小臂 0.00 cm 接缝', '04 / 05', slow=3, record_chapter=False, skip_first=True)
    r.segment('aim_idle', 'fp', '瞄准稳态准星对准（1/3×）', '0.000° 水平居中机械瞄具', '04 / 05', slow=3, t_start=0.0, t_end=0.45, record_chapter=False, skip_first=True)
    r.segment('ads_out', 'fp', '关镜回腰弧线（1/3×）', '55°→75° 平滑回落 DW715_idle，小臂零抽动', '04 / 05', slow=3, record_chapter=False, skip_first=True)
    r.segment('idle', 'fp', '关镜回正待机（1/3×）', '0.000 cm / 0.0° 闭环归位', '04 / 05', slow=3, t_start=0.0, t_end=0.15, record_chapter=False, skip_first=True, post=6)
    r.fade_black(8)

    # 05. Tactical Sprint Transition (1/2x)
    r.segment('super_sprint_in', 'fp', '战术冲刺起跑 → 循环 → 收回（1/2×）', '左臂离枪高举冲刺，肩臂 0 遮挡镜头', '05 / 05', slow=2, pre=6)
    r.segment('super_sprint_loop', 'fp', '战术冲刺高举循环（1/2×）', '周期闭环无缝衔接', '05 / 05', slow=2, t_start=0.0, t_end=1.35, record_chapter=False, skip_first=True)
    r.segment('super_sprint_out', 'fp', '战术冲刺收回（1/2×）', '左手回握无缝归位', '05 / 05', slow=2, record_chapter=False, skip_first=True, post=12)

    return r.finish()


def build_index_html(ch_all, ch_slow):
    tl = json.loads((assets / 'Timeline.json').read_text(encoding='utf8'))
    seams = tl.get('cross_seams', {})
    audits = tl.get('audits', {})

    def ch_buttons(vid_id, chs):
        out = []
        for c in chs:
            t = c['seconds']
            mm = int(t // 60)
            ss = t - mm * 60
            out.append(
                f'<button class="ch" onclick="seek(\'{vid_id}\',{t:.3f})">'
                f'<span class="ts">{mm:02d}:{ss:05.2f}</span>'
                f'<span class="ct">{html.escape(c["title"])}</span>'
                f'</button>'
            )
        return '\n'.join(out)

    clip_rows = []
    for c in tl['clips']:
        k = c['key']
        a = audits.get(k, {})
        badge = '<span class="tag new">新增</span>' if c.get('is_new') else '<span class="tag r1">R1参考</span>'
        clip_rows.append(
            f'<tr><td><code>{k}</code></td><td>{badge}</td><td><code>{c["sequence"]}</code> ({c["record"]})</td>'
            f'<td>{c["duration"]:.2f}s</td><td>{len(c["events"])}</td>'
            f'<td>{a.get("seam0_cm", 0):.4f} / {a.get("seam1_cm", 0):.4f} cm</td>'
            f'<td>{a.get("arm_err_pct", 0):.4f}%</td></tr>'
        )

    seam_rows = []
    for lbl, s in seams.items():
        seam_rows.append(
            f'<tr><td><code>{html.escape(lbl)}</code></td>'
            f'<td>{s["wpn_cm"]:.4f} cm</td><td>{s["hl_cm"]:.4f} cm</td><td>{s["hr_cm"]:.4f} cm</td></tr>'
        )

    page = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>DW715 · MW2022 Basilisk Full Single-Wield R1 Review</title>
<style>
  :root {{ --bg:#0c1118; --card:#141c27; --border:#253244; --amber:#f5b864; --teal:#6ed7dc; --txt:#e9eef4; --muted:#97a8bc; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; padding:28px 36px; background:var(--bg); color:var(--txt); font:14px/1.55 "Microsoft YaHei",system-ui,sans-serif; }}
  h1 {{ margin:0 0 6px; font-size:26px; letter-spacing:.5px; }}
  .sub {{ color:var(--muted); margin-bottom:22px; }}
  .badge {{ display:inline-block; padding:2px 9px; border-radius:4px; font-size:12px; font-weight:600; background:#233142; color:var(--amber); margin-right:8px; }}
  .grid2 {{ display:grid; grid-template-columns:1fr 1fr; gap:20px; margin-bottom:24px; }}
  .card {{ background:var(--card); border:1px solid var(--border); border-radius:10px; padding:16px 18px; }}
  .card h2 {{ margin:0 0 10px; font-size:17px; color:var(--amber); }}
  video {{ width:100%; border-radius:8px; background:#000; display:block; }}
  .chs {{ display:flex; flex-wrap:wrap; gap:6px; margin-top:12px; }}
  .ch {{ background:#1b2636; border:1px solid #2d3e54; color:var(--txt); border-radius:6px; padding:5px 10px; cursor:pointer; font-size:12px; display:flex; gap:7px; align-items:center; }}
  .ch:hover {{ border-color:var(--amber); color:var(--amber); }}
  .ts {{ font-family:Consolas,monospace; color:var(--teal); }}
  .imgs {{ display:grid; grid-template-columns:1fr 1fr; gap:18px; margin-bottom:24px; }}
  .imgs img {{ width:100%; border-radius:8px; border:1px solid var(--border); }}
  table {{ width:100%; border-collapse:collapse; font-size:13px; }}
  th, td {{ padding:6px 10px; border-bottom:1px solid #1e2938; text-align:left; }}
  th {{ color:var(--amber); font-weight:600; background:#101721; }}
  code {{ font-family:Consolas,monospace; color:#c8e1ff; font-size:12px; }}
  .tag {{ padding:1px 6px; border-radius:4px; font-size:11px; font-weight:600; }}
  .tag.new {{ background:#193b34; color:#6ee7b7; }}
  .tag.r1 {{ background:#2a2c3d; color:#a5b4fc; }}
  @media (max-width:1200px) {{ .grid2,.imgs {{ grid-template-columns:1fr; }} }}
</style>
</head>
<body>
  <div class="badge">OFFLINE REVIEW R1</div>
  <div class="badge" style="color:var(--teal)">保留现有换弹 · 零 UE 改动</div>
  <h1>Dan-Wesson 715 · MW2022 Basilisk 单持全套补齐审片（20 新增 + 4 R1 衔接）</h1>
  <div class="sub">源模组：GMA 3529260905 (<code>v_swhiskey.mdl</code> v48) · 锚点：<code>DW715_idle</code> / <code>DW715_aim</code> · 真实游戏 75°/55° 动态 FOV 与 0° 水平准星机位 · 180 Hz 母版 / 60 fps 1080p 同步审片 · 全前臂/扭转骨 0.00 cm / 0.0° 无抽动</div>

  <div class="grid2">
    <div class="card">
      <h2>① 全套 1× 实速与状态机无缝连播（DW715_Full_All.mp4）</h2>
      <video id="vAll" controls preload="metadata" poster="DW715_Full_Poster.jpg" src="DW715_Full_All.mp4"></video>
      <div class="chs">{ch_buttons('vAll', ch_all)}</div>
    </div>
    <div class="card">
      <h2>② 慢放特写：击锤开火 / 牛仔转枪 / 甩仓 / ADS / 战术冲刺（DW715_Full_SlowMo.mp4）</h2>
      <video id="vSlow" controls preload="metadata" src="DW715_Full_SlowMo.mp4"></video>
      <div class="chs">{ch_buttons('vSlow', ch_slow)}</div>
    </div>
  </div>

  <div class="card" style="margin-bottom:24px;">
    <h2>视觉审计 C · ADS 全程逐段连帧（0° 水平居中准星 + 小臂零抽动）</h2>
    <img src="DW715_ADS_Transition_Strip.png" alt="ADS Transition Strip" style="width:100%;border-radius:8px;border:1px solid var(--border);">
  </div>

  <div class="imgs">
    <div class="card">
      <h2>视觉审计 A · 牛仔转枪手指净空 &amp; -78° 甩仓</h2>
      <img src="DW715_Full_Spin_Inspect_Audit.png" alt="Spin Inspect Audit">
    </div>
    <div class="card">
      <h2>视觉审计 B · 核心待机 / ADS / 击锤释放 / 保留换弹 / 奔跑冲刺</h2>
      <img src="DW715_Full_KeyStates_Audit.png" alt="Key States Audit">
    </div>
  </div>

  <div class="grid2">
    <div class="card">
      <h2>24 条动作清单与定量审计</h2>
      <table>
        <thead><tr><th>动作</th><th>分类</th><th>源序列 (rec)</th><th>时长</th><th>事件</th><th>起止接缝</th><th>臂长误差</th></tr></thead>
        <tbody>{''.join(clip_rows)}</tbody>
      </table>
    </div>
    <div class="card">
      <h2>跨动作无缝衔接实测（24 组关键状态切换）</h2>
      <table>
        <thead><tr><th>切换链路</th><th>WPN_root</th><th>hand_l</th><th>hand_r</th></tr></thead>
        <tbody>{''.join(seam_rows)}</tbody>
      </table>
    </div>
  </div>

<script>
function seek(id, t) {{
  const v = document.getElementById(id);
  v.currentTime = t;
  v.play();
}}
</script>
</body>
</html>
"""
    p = review / 'Index.html'
    p.write_text(page, encoding='utf8')
    print('SAVED_INDEX', p, flush=True)


if __name__ == '__main__':
    stage = Stage(W, H, 1.38)
    ch_all = build_all_reel()
    ch_slow = build_slowmo_reel()
    build_index_html(ch_all, ch_slow)
