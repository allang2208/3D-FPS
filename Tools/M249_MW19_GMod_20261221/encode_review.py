"""Composite HUD banners, muzzle flashes, and synced 48kHz AAC audio into review MP4s +
stitch high-res audit PNG sheets + publish Index.html into ArtReviews, then clean raw frame JPGs."""
from pathlib import Path
import sys, json, shutil, subprocess
import numpy as np
import cv2
import soundfile as sf
import imageio_ffmpeg as ff
from PIL import Image, ImageFont, ImageDraw

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name
OUT = WORK / 'Animation'
CLIPS_DIR = OUT / 'Poses'
F1X_DIR = WORK / '_frames_1x'
FSL_DIR = WORK / '_frames_slow'
FST_DIR = WORK / '_frames_stills'

REVIEW_OUT = Path(r'F:\FPSGAMEData\ArtReviews\Weapons\M249_MW19_GMod_20261221\R1')
REVIEW_OUT.mkdir(parents=True, exist_ok=True)

W, H = 1152, 648
FOOTER = 72
RATE = 30
SR = 48000
FF = ff.get_ffmpeg_exe()

zh = ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc', 22)
sm = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 15)
mono = ImageFont.truetype('C:/Windows/Fonts/consola.ttf', 15)
caps = ImageFont.truetype('C:/Windows/Fonts/bahnschrift.ttf', 20)

CHAPTERS = {
    '01_Standard': '标准基础套装',
    '02_ReloadFast': '弹箱快手换弹',
    '03_SideMag': '侧插弹匣套装',
    '04_Movement': '移动与战术冲刺',
    '05_Tactical': '脚架、近战与排障',
}

SLOW_PICKS = [
    ('draw_first',        0.50, 78.0, 1, '01_Standard'),
    ('draw',              0.50, 78.0, 1, '01_Standard'),
    ('holster',           0.50, 78.0, 1, '01_Standard'),
    ('fire',              0.25, 78.0, 1, '01_Standard'),
    ('reload_fast',       0.50, 80.0, 2, '02_ReloadFast'),
    ('reload_fast_empty', 0.50, 80.0, 2, '02_ReloadFast'),
    ('reload_smag',       0.50, 80.0, 3, '03_SideMag'),
    ('reload_smag_empty', 0.50, 80.0, 3, '03_SideMag'),
    ('inspect',           0.50, 82.0, 1, '01_Standard'),
    ('super_sprint_in',   0.50, 82.0, 4, '04_Movement'),
    ('super_sprint_loop', 0.50, 82.0, 4, '04_Movement'),
    ('super_sprint_out',  0.50, 82.0, 4, '04_Movement'),
    ('bipod_in',          0.50, 80.0, 5, '05_Tactical'),
    ('melee',             0.50, 80.0, 5, '05_Tactical'),
]

sys.path.insert(0, str(TOOL))
import motion

lib = json.loads((OUT / 'Library.json').read_text(encoding='utf8'))
rows = {r['name']: r for r in lib['library']}
groups = lib['groups']
mscale = float(lib['calibration']['model_scale'])
MUZZLE_CM = np.array([0.0, 64.5, 8.35], dtype='d') * mscale


def make_banner(sec_num, sec_key, k, idx_in_sec, total_in_sec):
    im = Image.new('RGB', (W, FOOTER), (13, 20, 28))
    d = ImageDraw.Draw(im)
    d.rectangle((24, 16, 27, 55), fill='#DBB279')
    d.text((42, 12), 'M249 • MW19 R6 · R1', font=caps, fill='#f4f1e9')
    d.text((42, 38), f'{sec_num:02d}   {CHAPTERS[sec_key]}', font=sm, fill='#a8b6c3')
    d.line((258, 14, 258, 57), fill='#3b444c')
    d.text((278, 7), rows[k]['title'], font=zh, fill='#f2f5f9')
    d.text((279, 40), k.upper(), font=mono, fill='#a2c0d6')
    d.text((W - 108, 21), f'{idx_in_sec:02d} / {total_in_sec:02d}', font=caps, fill='#dbb279')
    return np.asarray(im)


def add_muzzle_flash(image, m, phase, fov):
    if phase > 0.055:
        return
    img_h, img_w = image.shape[:2]
    pt = np.linalg.inv(m[motion.CAM_IDX]) @ m[0] @ np.append(MUZZLE_CM, 1.0)
    F = img_h * 2.0 / (3.0 * np.tan(np.radians(fov * 0.5)))
    if pt[2] > -2.0:
        return
    x = int(img_w * 0.5 - F * pt[0] / pt[2])
    y = int(img_h * 0.5 + F * pt[1] / pt[2])
    r = int(146 * img_h / H)
    x0, x1 = max(0, x - r), min(img_w, x + r)
    y0, y1 = max(0, y - r), min(img_h, y + r)
    if x1 <= x0 or y1 <= y0:
        return
    a, b = np.meshgrid(np.arange(x0, x1) - x, np.arange(y0, y1) - y)
    ang = np.arctan2(b, a)
    rad = np.sqrt(a * a + b * b) * (H / float(img_h))
    u = rad / (28.0 + 9.0 * np.sin(5.0 * ang) + 6.0 * np.sin(11.0 * ang))
    alpha = (np.exp(-u * u * 1.12) + 0.28 * np.exp(-rad * rad / 5200.0)) * (0.86 if phase < 0.018 else 0.45)
    shade = image[y0:y1, x0:x1].astype('f')
    image[y0:y1, x0:x1] = np.minimum(255, shade + alpha[:, :, None] * [255, 184, 82]).astype('u1')


def clip_fov(k, sec_num):
    if k in ('aim_idle', 'fire_ads'):
        return 62.0
    if k in ('inspect', 'inspect_smag', 'super_sprint_in', 'super_sprint_loop', 'super_sprint_out'):
        return 82.0
    if k.startswith('reload') or sec_num >= 4:
        return 80.0
    return 78.0


def encode_group(sec_num, sec_key, items):
    stamps = []
    cursor = 0
    pieces = []
    raw_mp4 = WORK / f'{sec_key}_raw.mp4'
    pipe = subprocess.Popen([
        FF, '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
        '-s:v', f'{W}x{H + FOOTER}', '-r', str(RATE), '-i', '-',
        '-c:v', 'libx264', '-threads', '4', '-preset', 'veryfast', '-crf', '16',
        '-pix_fmt', 'yuv420p', str(raw_mp4),
    ], stdin=subprocess.PIPE)
    buf = np.zeros((H + FOOTER, W, 3), dtype='uint8')

    try:
        for i, k in enumerate(items, 1):
            r = rows[k]
            dur = r['duration']
            fov = clip_fov(k, sec_num)
            count = max(2, round(dur * RATE))
            actors = np.load(CLIPS_DIR / f'{k}.npz')['actors'].astype('d') if k.startswith('fire') else None
            ids = np.minimum(len(actors) - 1, np.round(np.linspace(0, len(actors) - 1, count)).astype(int)) if actors is not None else None
            tag = make_banner(sec_num, sec_key, k, i, len(items))
            start = cursor
            stamps.append(dict(
                key=k, title=r['title'], section=sec_key, chapter=CHAPTERS[sec_key],
                startFrame=start, frames=count, fps=RATE, fov4x3=fov,
                fullDuration=dur, previewDuration=round(dur, 3),
            ))
            wav = sf.read(str(OUT / 'Audio' / f'{k}.wav'), dtype='float32', always_2d=True)[0]
            pieces.append((start, wav[:round((dur + 0.35) * SR)]))

            for j in range(count):
                bgr = cv2.imread(str(F1X_DIR / f'{k}_{j:04d}.jpg'))
                rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                if k.startswith('fire'):
                    add_muzzle_flash(rgb, actors[ids[j]], j / RATE, fov)
                buf[:H] = rgb
                buf[H:] = tag
                cv2.rectangle(buf, (675, H + 44), (1005, H + 46), (52, 68, 83), -1)
                cv2.rectangle(buf, (675, H + 44), (675 + int(330 * (j + 1) / count), H + 46), (91, 192, 177), -1)
                cv2.putText(buf, f'1x     {j / RATE:05.2f} s   /   {dur:05.2f} s',
                            (676, H + 31), cv2.FONT_HERSHEY_SIMPLEX, 0.54, (202, 214, 222), 1, cv2.LINE_AA)
                pipe.stdin.write(buf.tobytes())
                cursor += 1
            print(f'ENC {sec_key} {k:24s} frames={count:3d} cursor={cursor}', flush=True)
    finally:
        pipe.stdin.close()
        err = pipe.wait()
    if err:
        raise RuntimeError(f'ffmpeg failed for {sec_key}')

    mix = np.zeros((max(1, round(SR * cursor / RATE)), 2), dtype='float32')
    for frame_pos, pcm in pieces:
        pos = round(frame_pos * SR / RATE)
        n = min(len(pcm), len(mix) - pos)
        if n > 0:
            mix[pos:pos + n] += pcm[:n]
    peak = float(np.max(np.abs(mix)))
    if peak > 1e-4:
        mix *= min(1.0, 0.94 / peak)
    fade = min(480, len(mix))
    mix[-fade:] *= np.linspace(1.0, 0.0, fade)[:, None]
    wav_p = WORK / f'{sec_key}.wav'
    sf.write(wav_p, mix, SR, subtype='PCM_24')
    out_mp4 = REVIEW_OUT / f'{sec_key}.mp4'
    subprocess.run([
        FF, '-loglevel', 'error', '-y', '-i', str(raw_mp4), '-i', str(wav_p),
        '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', str(out_mp4),
    ], check=True)
    raw_mp4.unlink(missing_ok=True)
    wav_p.unlink(missing_ok=True)
    return stamps, cursor


def encode_slowmo():
    out_mp4 = REVIEW_OUT / 'M249_Quarter.mp4'
    pipe = subprocess.Popen([
        FF, '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
        '-s:v', f'{W}x{H + FOOTER}', '-r', str(RATE), '-i', '-',
        '-c:v', 'libx264', '-threads', '4', '-preset', 'veryfast', '-crf', '16',
        '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(out_mp4),
    ], stdin=subprocess.PIPE)
    buf = np.zeros((H + FOOTER, W, 3), dtype='uint8')
    total = 0
    try:
        for i, (k, spd, fov, sec_id, sec_k) in enumerate(SLOW_PICKS, 1):
            r = rows[k]
            dur = r['duration']
            count = max(2, round(dur / spd * RATE))
            actors = np.load(CLIPS_DIR / f'{k}.npz')['actors'].astype('d') if k.startswith('fire') else None
            ids = np.minimum(len(actors) - 1, np.round(np.linspace(0, len(actors) - 1, count)).astype(int)) if actors is not None else None
            tag = make_banner(sec_id, sec_k, k, i, len(SLOW_PICKS))
            lbl = '0.25x' if spd == 0.25 else '0.50x'
            for j in range(count):
                bgr = cv2.imread(str(FSL_DIR / f'{k}_{j:04d}.jpg'))
                rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                src_t = (j / max(count - 1, 1)) * dur
                if k.startswith('fire'):
                    add_muzzle_flash(rgb, actors[ids[j]], src_t, fov)
                buf[:H] = rgb
                buf[H:] = tag
                cv2.rectangle(buf, (675, H + 44), (1005, H + 46), (52, 68, 83), -1)
                cv2.rectangle(buf, (675, H + 44), (675 + int(330 * (j + 1) / count), H + 46), (219, 178, 121), -1)
                cv2.putText(buf, f'{lbl}   {src_t:05.2f} s   /   {dur:05.2f} s',
                            (676, H + 31), cv2.FONT_HERSHEY_SIMPLEX, 0.54, (235, 210, 165), 1, cv2.LINE_AA)
                pipe.stdin.write(buf.tobytes())
                total += 1
    finally:
        pipe.stdin.close()
        err = pipe.wait()
    if err:
        raise RuntimeError('ffmpeg failed for M249_Quarter.mp4')
    print(f'ENC_SLOWMO frames={total} -> {out_mp4}', flush=True)


def stitch_sheet(prefix, labels, cols, rows_n, out_path, flash_specs=None):
    sheet = Image.new('RGB', (640 * cols, 360 * rows_n))
    for i, lbl in enumerate(labels):
        im = Image.open(FST_DIR / f'{prefix}_{i:02d}.png').convert('RGB')
        if flash_specs and i in flash_specs:
            ck, ts, fov = flash_specs[i]
            arr = np.asarray(im).copy()
            act = np.load(CLIPS_DIR / f'{ck}.npz')['actors'].astype('d')
            idx = int(np.clip(round(ts * 60.0), 0, len(act) - 1))
            add_muzzle_flash(arr, act[idx], ts, fov)
            im = Image.fromarray(arr)
        d = ImageDraw.Draw(im)
        d.rectangle((6, 6, min(634, 24 + len(lbl) * 14), 32), fill=(12, 18, 26))
        d.text((12, 10), lbl, font=sm, fill=(245, 240, 225))
        sheet.paste(im, ((i % cols) * 640, (i // cols) * 360))
    sheet.save(out_path, optimize=True)
    print(f'STILL {out_path}', flush=True)


def main():
    all_stamps = []
    global_cursor = 0
    sec_mp4s = []
    for sec_num, (sec_key, items) in enumerate(groups.items(), 1):
        stamps, n_fr = encode_group(sec_num, sec_key, items)
        for s in stamps:
            s['globalFrame'] = global_cursor + s['startFrame']
            all_stamps.append(s)
        global_cursor += n_fr
        sec_mp4s.append(REVIEW_OUT / f'{sec_key}.mp4')

    concat_txt = WORK / '_concat.txt'
    concat_txt.write_text('\n'.join(f"file '{p.as_posix()}'" for p in sec_mp4s), encoding='utf8')
    all_mp4 = REVIEW_OUT / 'M249_All.mp4'
    subprocess.run([
        FF, '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0',
        '-i', str(concat_txt), '-c', 'copy', '-movflags', '+faststart', str(all_mp4),
    ], check=True)
    concat_txt.unlink(missing_ok=True)
    print(f'ENC_ALL total_frames={global_cursor} ({global_cursor/RATE:.2f}s) -> {all_mp4}', flush=True)

    encode_slowmo()

    shutil.copy2(FST_DIR / 'M249_Hero.png', REVIEW_OUT / 'M249_Hero.png')
    stitch_sheet('close', [
        '01 1P 待机（FOV 78）',
        '02 1P 后置倍镜红点对正（FOV 62）',
        '03 右手握把与扳机（右侧）',
        '04 右手握把包握（左侧）',
        '05 左手托握导轨护木（左侧）',
        '06 左手四指贴握导轨护木（右侧）',
    ], 3, 2, REVIEW_OUT / 'M249_Closeups.png')

    stitch_sheet('rel', [
        '01 空仓开膛拉机柄（1.15s）',
        '02 掀开机匣盖+后置倍镜（2.65s）',
        '03 翻开受弹盘清膛（3.20s）',
        '04 拆离空弹箱（3.85s）',
        '05 装入新弹箱（4.65s）',
        '06 左手拉出 5.56 弹链（6.05s）',
        '07 铺平弹链上受弹盘（6.45s）',
        '08 拍合机匣盖（7.35s）',
        '09 侧插 30 发 STANAG 换匣（1.45s）',
    ], 3, 3, REVIEW_OUT / 'M249_Reload_Showcase.png')

    stitch_sheet('ch', [
        '01 首次装备 1P 抓握提把（0.25s）',
        '02 首次装备 · 前视提把包握',
        '03 首次装备 · 右侧提把特写',
        '04 首次装备 · 右手拉机柄上膛（1.07s）',
        '05 普通拔枪 1P 提枪（0.25s）',
        '06 普通拔枪 · 前视提把包握',
        '07 普通拔枪 · 右侧提把特写',
        '08 普通拔枪 · 松手落握把（0.75s）',
        '09 普通收枪 · 前视提把包握（0.55s）',
        '10 普通收枪 · 右侧锁握（0.65s）',
        '11 普通收枪 · 左侧包握（0.65s）',
        '12 普通收枪 · 1P 提把收枪（0.62s）',
    ], 4, 3, REVIEW_OUT / 'M249_CarryHandle_Audit.png')

    stitch_sheet('kf', [
        '01 首次装备 · 拉机柄上膛（1.07s）',
        '02 腰射开火 · 枪口焰与后坐',
        '03 开镜射击 · 倍镜稳态微震',
        '04 武器检视 · 弹箱与 5.56 弹链',
        '05 战术换弹 · 铺 5.56 弹链（3.65s）',
        '06 侧插弹匣 · 抽出旧匣（0.45s）',
        '07 侧插空仓 · 左手下穿拉机柄（2.85s）',
        '08 普通冲刺循环',
        '09 高位战术冲刺 · 左臂摆动',
        '10 折叠脚架展开稳枪',
        '11 机枪猛砸近战',
        '12 卡壳拉机柄排障',
    ], 3, 4, REVIEW_OUT / 'M249_Keyframes_Audit.png', flash_specs={1: ('fire', 0.015, 78.0), 2: ('fire_ads', 0.015, 62.0)})

    tpl = (TOOL / 'player.html').read_text(encoding='utf8')
    html = tpl.replace('__TIMES__', json.dumps(all_stamps, ensure_ascii=False))
    (REVIEW_OUT / 'Index.html').write_text(html, encoding='utf8')
    shutil.copy2(WORK / 'ReadbackAudit.json', REVIEW_OUT / 'ReadbackAudit.json')

    for p in sec_mp4s + [all_mp4, REVIEW_OUT / 'M249_Quarter.mp4']:
        assert p.exists() and p.stat().st_size > 100_000, f'Output MP4 invalid: {p}'
    for tmpd in (F1X_DIR, FSL_DIR, FST_DIR, WORK / '_diag_tmp'):
        if tmpd.exists():
            shutil.rmtree(tmpd)
    print(f'REVIEW_PUBLISHED_AND_SCRATCH_CLEANED -> {REVIEW_OUT}', flush=True)


if __name__ == '__main__':
    main()
