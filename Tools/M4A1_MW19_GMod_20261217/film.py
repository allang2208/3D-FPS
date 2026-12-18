"""Render synchronized 30 fps review videos (per-group + combined M4A1_All.mp4),
0.25x slow-mo from 60 Hz tracks (M4A1_Quarter.mp4), and high-res Hero/Closeup stills."""
from library import *
from stage import Stage
import cv2, subprocess, imageio_ffmpeg as ff, soundfile as sf
from PIL import Image, ImageFont, ImageDraw

W, H = 1152, 648
FOOTER = 72
RATE = 30
SR = 48000
FF = ff.get_ffmpeg_exe()

zh = ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc', 24)
sm = ImageFont.truetype('C:/Windows/Fonts/msyh.ttc', 16)
mono = ImageFont.truetype('C:/Windows/Fonts/consola.ttf', 16)
caps = ImageFont.truetype('C:/Windows/Fonts/bahnschrift.ttf', 21)

CHAPTERS = {
    '01_Standard': '标准基础套装',
    '02_Movement': '移动、冲刺与腾空',
    '03_Tactical': '快慢机与枪托近战',
    '04_Drum': '大弹鼓专属装填',
}

cal = load_cal()
mscale = float(cal['model_scale'])
rows = {r['name']: r for r in json.loads((OUT / 'Library.json').read_text(encoding='utf8'))['library']}

_v9_idx_file = OUT / 'V9_Index.npz'
if _v9_idx_file.exists():
    _vd = np.load(_v9_idx_file)
    IDX_ZONE, IDX_DELTA = _vd['zone'], _vd['delta'].astype('d')
else:
    IDX_ZONE, IDX_DELTA = None, None

def deform_clip(npz_data, samp):
    iw = npz_data['index_weight'][samp] if ('index_weight' in npz_data.files and IDX_ZONE is not None) else None
    return deform(npz_data['bones'][samp].astype('d'), index_weight=iw, index_zone=IDX_ZONE, index_delta=IDX_DELTA)

# Cap very long 25.67s breathing idle previews to 4.0s in video review (full 25.67s preserved in Blend/FBX)
PREVIEW_MAX_SEC = {'idle': 4.0, 'idle_empty': 4.0}

def make_banner(sec_num, sec_key, k, idx_in_sec, total_in_sec):
    im = Image.new('RGB', (W, FOOTER), (13, 20, 28))
    d = ImageDraw.Draw(im)
    d.rectangle((24, 16, 27, 55), fill='#DBB279')
    d.text((45, 12), 'M4A1  •  MW19 R6 · R8', font=caps, fill='#f4f1e9')
    d.text((45, 37), f'{sec_num:02d}   {CHAPTERS[sec_key]}', font=sm, fill='#a8b6c3')
    d.line((255, 14, 255, 57), fill='#3b444c')
    d.text((278, 5), title(k), font=zh, fill='#f2f5f9')
    d.text((279, 39), k.upper(), font=mono, fill='#a2c0d6')
    d.text((W - 110, 20), f'{idx_in_sec:02d} / {total_in_sec:02d}', font=caps, fill='#dbb279')
    return np.asarray(im)

def add_muzzle_flash(image, m, phase, fov):
    if phase > 0.055:
        return
    # M4 FlashHider tip at (0, +45.0, +7.2) * mscale in WPN_root local cm
    pt = inv(m[7]) @ m[0] @ np.array([0.0, 45.0 * mscale, 7.2 * mscale, 1.0])
    F = H * 2.0 / (3.0 * np.tan(np.radians(fov * 0.5)))
    if pt[2] > -2.0:
        return
    x = int(W * 0.5 - F * pt[0] / pt[2])
    y = int(H * 0.5 + F * pt[1] / pt[2])
    r = 128
    x0, x1 = max(0, x - r), min(W, x + r)
    y0, y1 = max(0, y - r), min(H, y + r)
    if x1 <= x0 or y1 <= y0:
        return
    a, b = np.meshgrid(np.arange(x0, x1) - x, np.arange(y0, y1) - y)
    ang = np.arctan2(b, a)
    rad = np.sqrt(a * a + b * b)
    u = rad / (26.0 + 8.0 * np.sin(6.0 * ang) + 5.0 * np.sin(11.0 * ang))
    alpha = (np.exp(-u * u * 1.15) + 0.24 * np.exp(-rad * rad / 5200.0)) * (0.78 if phase < 0.018 else 0.40)
    shade = image[y0:y1, x0:x1].astype('f')
    image[y0:y1, x0:x1] = np.minimum(255, shade + alpha[:, :, None] * [255, 178, 78]).astype('u1')

def render_group(st, sec_num, sec_key, items):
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
            x = np.load(CLIPS_DIR / f'{k}.npz')
            poses = x['bones']
            actors = x['actors']
            full_dur = r['duration']
            show_dur = min(full_dur, PREVIEW_MAX_SEC.get(k, full_dur))
            fov = 65.0 if k in ('aim_idle', 'fire_ads') else 84.0 if (k == 'inspect' or sec_num != 1) else 78.0
            count = max(2, round(show_dur * RATE))
            max_idx = min(len(poses) - 1, round(show_dur * 60.0))
            ids = np.minimum(max_idx, np.round(np.linspace(0, max_idx, count)).astype(int))
            tag = make_banner(sec_num, sec_key, k, i, len(items))
            start = cursor
            stamps.append(dict(
                key=k, title=r['title'], section=sec_key, chapter=CHAPTERS[sec_key],
                startFrame=start, frames=count, fps=RATE, fov4x3=fov,
                fullDuration=full_dur, previewDuration=round(show_dur, 3),
            ))
            wav = sf.read(str(OUT / 'Audio' / f'{k}.wav'), dtype='float32', always_2d=True)[0]
            pieces.append((start, wav[:round((show_dur + 0.35) * SR)]))

            for j0 in range(0, count, 64):
                samp = ids[j0:j0 + 64]
                pts = deform_clip(x, samp)
                for loc_i, t_idx in enumerate(samp):
                    j = j0 + loc_i
                    buf[:H] = st.frame(pts[loc_i], actors[t_idx], fov=fov, use_drum=k.endswith('_drum'))
                    if k.startswith('fire'):
                        add_muzzle_flash(buf[:H], actors[t_idx], j / RATE, fov)
                    buf[H:] = tag
                    cv2.rectangle(buf, (675, H + 44), (1005, H + 46), (52, 68, 83), -1)
                    cv2.rectangle(buf, (675, H + 44), (675 + int(330 * (j + 1) / count), H + 46), (91, 192, 177), -1)
                    cv2.putText(buf, f'1x     {j / RATE:05.2f} s   /   {show_dur:05.2f} s',
                                (676, H + 31), cv2.FONT_HERSHEY_SIMPLEX, 0.54, (202, 214, 222), 1, cv2.LINE_AA)
                    pipe.stdin.write(buf.tobytes())
                    cursor += 1
            print(f'RENDER {sec_key} {k:20s} frames={count:3d} cursor={cursor}', flush=True)
    finally:
        pipe.stdin.close()
        err = pipe.wait()
    if err:
        raise RuntimeError(f'ffmpeg encoding failed for {sec_key}')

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
    wave_path = WORK / f'{sec_key}.wav'
    sf.write(wave_path, mix, SR, subtype='PCM_24')
    out_mp4 = REVIEWS_DIR / f'{sec_key}.mp4'
    subprocess.run([
        FF, '-loglevel', 'error', '-y', '-i', str(raw_mp4), '-i', str(wave_path),
        '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', str(out_mp4),
    ], check=True)
    (REVIEWS_DIR / f'{sec_key}.json').write_text(json.dumps(stamps, ensure_ascii=False, indent=2), encoding='utf8')
    return stamps, cursor

def render_quarter_slowmo(st):
    """Render 0.25x slow-motion showcase directly from 60 Hz baked bones for key handling clips."""
    picks = ['draw_first', 'fire', 'fire_last', 'reload', 'reload_empty', 'reload_drum', 'reload_empty_drum', 'inspect', 'super_sprint_loop', 'semi_on']
    raw_mp4 = REVIEWS_DIR / 'M4A1_Quarter.mp4'
    pipe = subprocess.Popen([
        FF, '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
        '-s:v', f'{W}x{H + FOOTER}', '-r', str(RATE), '-i', '-',
        '-c:v', 'libx264', '-threads', '4', '-preset', 'veryfast', '-crf', '16',
        '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(raw_mp4),
    ], stdin=subprocess.PIPE)
    buf = np.zeros((H + FOOTER, W, 3), dtype='uint8')
    total_frames = 0
    try:
        for i, k in enumerate(picks, 1):
            r = rows[k]
            x = np.load(CLIPS_DIR / f'{k}.npz')
            poses = x['bones']; actors = x['actors']
            fov = 82.0 if k == 'inspect' else 78.0
            # Play every 60 Hz sample at 15 source samples/sec (0.25x @ 30fps -> step 0.5 sample per video frame)
            # For crisp 60Hz detail without excessive length, show every 60Hz frame at 30fps (=0.5x) or 0.25x for fire/slap:
            # Let's sample 0.25x for fire/fire_last/semi_on and 0.5x for long reload/inspect (labeled clearly!)
            speed_factor = 0.25 if k in ('fire', 'fire_last', 'semi_on') else 0.5
            count = max(2, round(r['duration'] / speed_factor * RATE))
            ids = np.minimum(len(poses) - 1, np.round(np.linspace(0, len(poses) - 1, count)).astype(int))
            sec_id = 4 if k.endswith('_drum') else 1
            sec_k = '04_Drum' if k.endswith('_drum') else '01_Standard'
            tag = make_banner(sec_id, sec_k, k, i, len(picks))
            for j0 in range(0, count, 64):
                samp = ids[j0:j0 + 64]
                pts = deform_clip(x, samp)
                for loc_i, t_idx in enumerate(samp):
                    j = j0 + loc_i
                    buf[:H] = st.frame(pts[loc_i], actors[t_idx], fov=fov, use_drum=k.endswith('_drum'))
                    if k.startswith('fire'):
                        add_muzzle_flash(buf[:H], actors[t_idx], (t_idx / 60.0), fov)
                    buf[H:] = tag
                    cv2.rectangle(buf, (675, H + 44), (1005, H + 46), (52, 68, 83), -1)
                    cv2.rectangle(buf, (675, H + 44), (675 + int(330 * (j + 1) / count), H + 46), (219, 178, 121), -1)
                    lbl = '0.25x' if speed_factor == 0.25 else '0.50x'
                    cv2.putText(buf, f'{lbl}   {t_idx / 60.0:05.2f} s   /   {r["duration"]:05.2f} s',
                                (676, H + 31), cv2.FONT_HERSHEY_SIMPLEX, 0.54, (235, 210, 165), 1, cv2.LINE_AA)
                    pipe.stdin.write(buf.tobytes())
                    total_frames += 1
            print(f'SLOWMO {k:16s} {speed_factor}x frames={count}', flush=True)
    finally:
        pipe.stdin.close()
        err = pipe.wait()
    if err:
        raise RuntimeError('ffmpeg slowmo failed')
    print('SLOWMO_DONE', total_frames, flush=True)

def render_stills(st_hi):
    def look_at(eye, tgt, up=np.array([0., 0., 1.])):
        z = unit(eye - tgt); x = unit(np.cross(up, z)); y = np.cross(z, x)
        M = np.eye(4); M[:3, 0] = x; M[:3, 1] = y; M[:3, 2] = z; M[:3, 3] = eye
        return M

    # 1. M4A1_Hero.png: crisp 1P hero frame (idle)
    x_idle = np.load(CLIPS_DIR / 'idle.npz')
    hero_img = st_hi.frame(deform(x_idle['bones'][:1].astype('d'))[0], x_idle['actors'][0], fov=78.0)
    Image.fromarray(hero_img).save(REVIEWS_DIR / 'M4A1_Hero.png')

    # 2. M4A1_Closeups.png: 2x3 high-res verification board (ADS, DrawFirst Right Hand, Hybrid Reloads, Tactical Sprint, Inspect GPT-R5)
    cw, ch = 640, 360
    st_c = Stage(cw, ch, 1.4)
    board = Image.new('RGB', (cw * 3, ch * 2))
    panels = [
        ('aim_idle', 0, 'ADS', 62.0, 'R7 ADS 机械瞄具三点一线（零遮挡）'),
        ('draw_first', 52, '1P', 78.0, 'R7 首次装备右手 · 展手人体结构 (f52)'),
        ('idle', 0, 'LTHUMB_TOP', 36.0, 'R7 待机左手拇指 · 护木贴合零穿模'),
        ('reload_empty', 94, '1P', 78.0, 'R7 空仓换弹 · MW19 拍击闭栓 (f94)'),
        ('super_sprint_loop', 60, 'SS_GRIP', 48.0, 'R7 战术冲刺右手握把 0.00cm 贴合'),
        ('inspect', 200, 'INS_DORSAL', 38.0, 'R7 检视食指 · 饱满自然指长与弧度（零穿模）'),
    ]
    for i, (ck, f60, mode, fov, cap_txt) in enumerate(panels):
        xd = np.load(CLIPS_DIR / f'{ck}.npz')
        fi = min(f60, len(xd['bones']) - 1)
        pts = deform_clip(xd, np.array([fi]))[0]
        acts = xd['actors'][fi]
        body = acts[0]
        custom = None
        if mode == 'SS_GRIP':
            custom = look_at((body @ np.array([-22., 0., 2., 1.]))[:3], (body @ np.array([0., 0., -2., 1.]))[:3])
        elif mode == 'LTHUMB_TOP':
            custom = look_at((body @ np.array([-11.0, 14.0, 16.0, 1.]))[:3], (body @ np.array([-1.8, 28.0, 9.0, 1.]))[:3])
        elif mode == 'INS_DORSAL':
            custom = look_at((body @ np.array([15., -2.5, 9.5, 1.]))[:3], (body @ np.array([2.2, 5.8, 0.4, 1.]))[:3])
        im = Image.fromarray(st_c.frame(pts, acts, fov=fov, custom_cam=custom))
        dr = ImageDraw.Draw(im)
        if mode == 'ADS':
            cx, cy = cw // 2, ch // 2
            dr.line((cx - 18, cy, cx + 18, cy), fill=(255, 70, 70), width=1)
            dr.line((cx, cy - 18, cx, cy + 18), fill=(255, 70, 70), width=1)
        dr.rectangle((8, 8, 390, 38), fill=(12, 18, 26))
        dr.text((16, 12), cap_txt, font=sm, fill='#f2f5f9')
        board.paste(im, ((i % 3) * cw, (i // 3) * ch))
    board.save(REVIEWS_DIR / 'M4A1_Closeups.png')

    # 3. M4A1_DrumReload_Showcase.png: 3x3 high-res R8 large drum reload & approved bare-skin grasp QA sheet
    drum_board = Image.new('RGB', (cw * 3, ch * 3))
    drum_panels = [
        ('reload_drum', 26, '1P', 78.0, 'R8 战术换鼓 f26 · 重鼓甩落脱井'),
        ('reload_drum', 77, '1P', 78.0, 'R8 战术换鼓 f77 · 保留抓握直轴对正'),
        ('reload_drum', 100, '1P', 78.0, 'R8 战术换鼓 f100 · 二段上推锁死冲量'),
        ('reload_empty_drum', 85, '1P', 78.0, 'R8 空仓换鼓 f85 · 保留抓握稳步导入'),
        ('reload_empty_drum', 121, '1P', 78.0, 'R8 空仓换鼓 f121 · MW19 挥掌拍栓闭锁'),
        ('reload_empty_drum', 141, '1P', 78.0, 'R8 空仓换鼓 f141 · 负重回握护木'),
        ('reload_drum', 77, 'DRUM_GRASP_L', 42.0, '特写 · 认可大弹鼓抓握姿态（0 穿模）'),
        ('reload_drum', 100, 'DRUM_SEAT_BACK', 42.0, '特写 · 落锁瞬间拇指与扳机护圈净空'),
        ('reload_empty_drum', 110, 'DRUM_PEEL', 48.0, '特写 · 离鼓外摆拍栓路径（0 擦碰弹鼓）'),
    ]
    for i, (ck, f60, mode, fov, cap_txt) in enumerate(drum_panels):
        xd = np.load(CLIPS_DIR / f'{ck}.npz')
        fi = min(f60, len(xd['bones']) - 1)
        pts = deform_clip(xd, np.array([fi]))[0]
        acts = xd['actors'][fi]
        body = acts[0]
        mag = acts[5]
        custom = None
        if mode == 'DRUM_GRASP_L':
            custom = look_at((mag @ np.array([-25.0, -10.0, -10.0, 1.]))[:3], (mag @ np.array([-2.0, 11.5, -5.0, 1.]))[:3])
        elif mode == 'DRUM_SEAT_BACK':
            custom = look_at((body @ np.array([-18.0, -14.0, -2.0, 1.]))[:3], (body @ np.array([-3.0, 9.0, -5.0, 1.]))[:3])
        elif mode == 'DRUM_PEEL':
            custom = look_at((body @ np.array([-32.0, -6.0, 2.0, 1.]))[:3], (body @ np.array([-5.0, 10.0, -3.5, 1.]))[:3])
        im = Image.fromarray(st_c.frame(pts, acts, fov=fov, custom_cam=custom, use_drum=True))
        dr = ImageDraw.Draw(im)
        dr.rectangle((8, 8, 430, 38), fill=(12, 18, 26))
        dr.text((16, 12), cap_txt, font=sm, fill='#8de0c8')
        drum_board.paste(im, ((i % 3) * cw, (i // 3) * ch))
    drum_board.save(REVIEWS_DIR / 'M4A1_DrumReload_Showcase.png')
    for stale in ('M4A1_R1_vs_R2_Compare.png', 'M4A1_R2_vs_R3_Compare.png', 'M4A1_R3_vs_R4_Compare.png', 'M4A1_R4_vs_R5_Compare.png', 'M4A1_R5_vs_R6_Compare.png', 'M4A1_R6_vs_R7_Compare.png'):
        sp = REVIEWS_DIR / stale
        if sp.exists():
            sp.unlink()
    print('STILLS_DONE', flush=True)

if __name__ == '__main__':
    st = Stage(W, H, 1.15)
    all_marks = []
    global_cursor = 0
    concat_files = []
    for n, (sec_key, items) in enumerate(GROUPS.items(), 1):
        stamps, n_fr = render_group(st, n, sec_key, items)
        for s in stamps:
            s_glob = dict(s, globalFrame=global_cursor + s['startFrame'])
            all_marks.append(s_glob)
        global_cursor += n_fr
        concat_files.append(REVIEWS_DIR / f'{sec_key}.mp4')

    # Concatenate all 3 group MP4s cleanly into M4A1_All.mp4
    list_txt = WORK / 'concat_all.txt'
    list_txt.write_text('\n'.join(f"file '{p.as_posix()}'" for p in concat_files) + '\n', encoding='utf8')
    subprocess.run([
        FF, '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(list_txt),
        '-c', 'copy', '-movflags', '+faststart', str(REVIEWS_DIR / 'M4A1_All.mp4'),
    ], check=True)
    (REVIEWS_DIR / 'M4A1_Timeline.json').write_text(json.dumps(all_marks, ensure_ascii=False, indent=2), encoding='utf8')
    print(f'ALL_MP4_DONE clips={len(all_marks)} frames={global_cursor} sec={global_cursor / RATE:.2f}s', flush=True)

    render_quarter_slowmo(st)
    render_stills(st)
