"""Render synchronized 30 fps review videos (per-group + combined AKM_All.mp4),
slow-motion showcase from 60 Hz tracks (AKM_Quarter.mp4), and high-res Hero/Closeup/Drum/Keyframe stills
using EXCLUSIVELY existing project AKM audio."""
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
MUZZLE_CM = np.array(parts_meta['pivots_cm']['WPN_SOCKET_Muzzle'], dtype='d') * mscale

_v9_idx_file = OUT / 'V9_Index.npz'
if _v9_idx_file.exists():
    _vd = np.load(_v9_idx_file)
    IDX_ZONE, IDX_DELTA = _vd['zone'], _vd['delta'].astype('d')
else:
    IDX_ZONE, IDX_DELTA = None, None

def deform_clip(npz_data, samp):
    iw = npz_data['index_weight'][samp] if ('index_weight' in npz_data.files and IDX_ZONE is not None) else None
    return deform(npz_data['bones'][samp].astype('d'), index_weight=iw, index_zone=IDX_ZONE, index_delta=IDX_DELTA)

# Cap 25.67s breathing idle preview to 4.0s in video review (full 25.67s preserved in Blend/FBX)
PREVIEW_MAX_SEC = {'idle': 4.0}

def make_banner(sec_num, sec_key, k, idx_in_sec, total_in_sec):
    im = Image.new('RGB', (W, FOOTER), (13, 20, 28))
    d = ImageDraw.Draw(im)
    d.rectangle((24, 16, 27, 55), fill='#DBB279')
    d.text((45, 12), 'AKM  •  MW19 R6 · R1', font=caps, fill='#f4f1e9')
    d.text((45, 37), f'{sec_num:02d}   {CHAPTERS[sec_key]}', font=sm, fill='#a8b6c3')
    d.line((255, 14, 255, 57), fill='#3b444c')
    d.text((278, 5), title(k), font=zh, fill='#f2f5f9')
    d.text((279, 39), k.upper(), font=mono, fill='#a2c0d6')
    d.text((W - 110, 20), f'{idx_in_sec:02d} / {total_in_sec:02d}', font=caps, fill='#dbb279')
    return np.asarray(im)

def add_muzzle_flash(image, m, phase, fov):
    if phase > 0.055:
        return
    img_h, img_w = image.shape[:2]
    pt = inv(m[7]) @ m[0] @ np.append(MUZZLE_CM, 1.0)
    F = img_h * 2.0 / (3.0 * np.tan(np.radians(fov * 0.5)))
    if pt[2] > -2.0:
        return
    x = int(img_w * 0.5 - F * pt[0] / pt[2])
    y = int(img_h * 0.5 + F * pt[1] / pt[2])
    r = int(136 * img_h / H)
    x0, x1 = max(0, x - r), min(img_w, x + r)
    y0, y1 = max(0, y - r), min(img_h, y + r)
    if x1 <= x0 or y1 <= y0:
        return
    a, b = np.meshgrid(np.arange(x0, x1) - x, np.arange(y0, y1) - y)
    ang = np.arctan2(b, a)
    rad = np.sqrt(a * a + b * b) * (H / float(img_h))
    u = rad / (28.0 + 9.0 * np.sin(5.0 * ang) + 5.0 * np.sin(11.0 * ang))
    alpha = (np.exp(-u * u * 1.12) + 0.26 * np.exp(-rad * rad / 5400.0)) * (0.82 if phase < 0.018 else 0.42)
    shade = image[y0:y1, x0:x1].astype('f')
    image[y0:y1, x0:x1] = np.minimum(255, shade + alpha[:, :, None] * [255, 174, 72]).astype('u1')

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
            fov = 62.0 if k in ('aim_idle', 'fire_ads') else 82.0 if (k == 'inspect' or sec_num != 1) else 78.0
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
    picks = ['draw_first', 'fire', 'reload', 'reload_empty', 'reload_drum', 'reload_empty_drum', 'inspect', 'super_sprint_loop', 'semi_on']
    raw_mp4 = REVIEWS_DIR / 'AKM_Quarter.mp4'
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
            speed_factor = 0.25 if k in ('fire', 'semi_on') else 0.5
            count = max(2, round(r['duration'] / speed_factor * RATE))
            ids = np.minimum(len(poses) - 1, np.round(np.linspace(0, len(poses) - 1, count)).astype(int))
            sec_id = 4 if k.endswith('_drum') else 3 if k == 'semi_on' else 2 if k.startswith('super_') else 1
            sec_k = {1: '01_Standard', 2: '02_Movement', 3: '03_Tactical', 4: '04_Drum'}[sec_id]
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
            print(f'SLOWMO {k:18s} {speed_factor}x frames={count}', flush=True)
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

    # 1. AKM_Hero.png: crisp 1P hero frame (idle)
    x_idle = np.load(CLIPS_DIR / 'idle.npz')
    hero_img = st_hi.frame(deform(x_idle['bones'][:1].astype('d'))[0], x_idle['actors'][0], fov=78.0)
    Image.fromarray(hero_img).save(REVIEWS_DIR / 'AKM_Hero.png')

    cw, ch = 640, 360
    st_c = Stage(cw, ch, 1.4)

    # 2. AKM_Closeups.png: 2x3 high-res verification board
    board = Image.new('RGB', (cw * 3, ch * 2))
    panels = [
        ('aim_idle', 0, 'ADS', 62.0, 'R1 ADS 机械瞄具三点一线（零遮挡）'),
        ('draw_first', 40, 'BOLT_R', 48.0, 'R1 首次装备 · 右手拉机柄开抛壳窗 (f40)'),
        ('idle', 0, 'LTHUMB_TOP', 38.0, 'R1 待机左手拇指 · 木护木贴合 0 穿模'),
        ('reload_empty', 132, 'BOLT_UNDER', 52.0, 'R1 空仓换弹 · 左手枪底拉栓上膛 (f132)'),
        ('super_sprint_loop', 24, '1P', 78.0, 'R1 战术冲刺 · 左臂摆动 + 右手 0.00cm 锁定'),
        ('inspect', 220, 'INS_DORSAL', 38.0, 'R1 检视食指 · IndexFit R6 饱满自然 (0 穿模)'),
    ]
    for i, (ck, f60, mode, fov, cap_txt) in enumerate(panels):
        xd = np.load(CLIPS_DIR / f'{ck}.npz')
        fi = min(f60, len(xd['bones']) - 1)
        pts = deform_clip(xd, np.array([fi]))[0]
        acts = xd['actors'][fi]
        body = acts[0]
        custom = None
        if mode == 'LTHUMB_TOP':
            custom = look_at((body @ np.array([-13.0, 14.0, 15.0, 1.]))[:3], (body @ np.array([-1.0, 29.0, 5.5, 1.]))[:3])
        elif mode == 'BOLT_R':
            custom = look_at((body @ np.array([22.0, 2.0, 14.0, 1.]))[:3], (body @ np.array([3.5, 8.0, 6.8, 1.]))[:3])
        elif mode == 'BOLT_UNDER':
            custom = look_at((body @ np.array([24.0, 0.0, -4.0, 1.]))[:3], (body @ np.array([3.0, 7.0, 5.5, 1.]))[:3])
        elif mode == 'INS_DORSAL':
            custom = look_at((body @ np.array([16.0, -1.0, 11.0, 1.]))[:3], (body @ np.array([2.2, 4.5, 2.5, 1.]))[:3])
        im = Image.fromarray(st_c.frame(pts, acts, fov=fov, custom_cam=custom))
        dr = ImageDraw.Draw(im)
        if mode == 'ADS':
            cx, cy = cw // 2, ch // 2
            dr.line((cx - 18, cy, cx + 18, cy), fill=(255, 70, 70), width=1)
            dr.line((cx, cy - 18, cx, cy + 18), fill=(255, 70, 70), width=1)
        dr.rectangle((8, 8, 430, 38), fill=(12, 18, 26))
        dr.text((16, 12), cap_txt, font=sm, fill='#f2f5f9')
        board.paste(im, ((i % 3) * cw, (i // 3) * ch))
    board.save(REVIEWS_DIR / 'AKM_Closeups.png')

    # 3. AKM_DrumReload_Showcase.png: 3x3 high-res DrumV2_MW19 reload & approved grasp QA sheet
    drum_board = Image.new('RGB', (cw * 3, ch * 3))
    drum_panels = [
        ('reload_drum', 32, '1P', 78.0, 'R1 战术换鼓 f32 · 解锁下拔大弹鼓'),
        ('reload_drum', 84, '1P', 78.0, 'R1 战术换鼓 f84 · 认可抓握前挂导入'),
        ('reload_drum', 108, '1P', 78.0, 'R1 战术换鼓 f108 · 后扣落锁'),
        ('reload_empty_drum', 52, '1P', 78.0, 'R1 空仓换鼓 f52 · 新鼓击落旧鼓抛空'),
        ('reload_empty_drum', 88, '1P', 78.0, 'R1 空仓换鼓 f88 · 认可抓握稳步扣入'),
        ('reload_empty_drum', 176, '1P', 78.0, 'R1 空仓换鼓 f176 · 右手拉机柄上膛'),
        ('reload_drum', 88, 'DRUM_GRASP_L', 44.0, '特写 · 认可 DrumV2 抓握（0 穿模）'),
        ('reload_drum', 100, 'DRUM_SEAT_BACK', 44.0, '特写 · 落锁瞬间拇指与扳机护圈净空'),
        ('reload_empty_drum', 176, 'BOLT_R', 48.0, '特写 · 空仓换鼓右手拉栓闭锁'),
    ]
    for i, (ck, f60, mode, fov, cap_txt) in enumerate(drum_panels):
        xd = np.load(CLIPS_DIR / f'{ck}.npz')
        fi = min(f60, len(xd['bones']) - 1)
        pts = deform_clip(xd, np.array([fi]))[0]
        acts = xd['actors'][fi]
        body = acts[0]
        custom = None
        if mode == 'DRUM_GRASP_L':
            custom = look_at((body @ np.array([-26.0, 2.0, -6.0, 1.]))[:3], (body @ np.array([-2.0, 12.5, -8.5, 1.]))[:3])
        elif mode == 'DRUM_SEAT_BACK':
            custom = look_at((body @ np.array([-18.0, -14.0, -4.0, 1.]))[:3], (body @ np.array([-2.0, 10.0, -6.5, 1.]))[:3])
        elif mode == 'BOLT_R':
            custom = look_at((body @ np.array([22.0, 2.0, 14.0, 1.]))[:3], (body @ np.array([3.5, 8.0, 6.8, 1.]))[:3])
        im = Image.fromarray(st_c.frame(pts, acts, fov=fov, custom_cam=custom, use_drum=True))
        dr = ImageDraw.Draw(im)
        dr.rectangle((8, 8, 440, 38), fill=(12, 18, 26))
        dr.text((16, 12), cap_txt, font=sm, fill='#8de0c8')
        drum_board.paste(im, ((i % 3) * cw, (i // 3) * ch))
    drum_board.save(REVIEWS_DIR / 'AKM_DrumReload_Showcase.png')

    # 4. AKM_Keyframes_Audit.png: 3x3 extra audit strip (standard reloads, fire, selector, sprint exit, melee)
    kf_board = Image.new('RGB', (cw * 3, ch * 3))
    kf_panels = [
        ('reload', 40, '1P', 78.0, '战术换弹 f40 · 双匣 L 型托换'),
        ('reload', 84, '1P', 78.0, '战术换弹 f84 · 新匣后扣入井'),
        ('reload_empty', 48, '1P', 78.0, '空仓换弹 f48 · 新匣击匣抛空'),
        ('reload_empty', 84, '1P', 78.0, '空仓换弹 f84 · 前挂后扣落锁'),
        ('fire', 2, 'FIRE', 78.0, '腰射开火 f2 · 枪机后座 + 枪口焰'),
        ('semi_on', 18, '1P', 78.0, '快慢机切换 f18 · 右手拨动右侧拨片'),
        ('super_sprint_out', 22, '1P', 78.0, '战术冲刺退出 f22 · 连续弧线回抓'),
        ('super_sprint_out', 44, '1P', 78.0, '战术冲刺退出 f44 · 零跳变回握护木'),
        ('melee_hit_01', 16, '1P', 82.0, '枪托近战命中 f16 · 全幅挥击'),
    ]
    for i, (ck, f60, mode, fov, cap_txt) in enumerate(kf_panels):
        xd = np.load(CLIPS_DIR / f'{ck}.npz')
        fi = min(f60, len(xd['bones']) - 1)
        pts = deform_clip(xd, np.array([fi]))[0]
        acts = xd['actors'][fi]
        arr = st_c.frame(pts, acts, fov=fov, use_drum=False)
        if mode == 'FIRE':
            # Scale flash slightly for 640x360 panel
            add_muzzle_flash(arr, acts, 0.012, fov)
        im = Image.fromarray(arr)
        dr = ImageDraw.Draw(im)
        dr.rectangle((8, 8, 430, 38), fill=(12, 18, 26))
        dr.text((16, 12), cap_txt, font=sm, fill='#f2d29b')
        kf_board.paste(im, ((i % 3) * cw, (i // 3) * ch))
    kf_board.save(REVIEWS_DIR / 'AKM_Keyframes_Audit.png')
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

    list_txt = WORK / 'concat_all.txt'
    list_txt.write_text('\n'.join(f"file '{p.as_posix()}'" for p in concat_files) + '\n', encoding='utf8')
    subprocess.run([
        FF, '-loglevel', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(list_txt),
        '-c', 'copy', '-movflags', '+faststart', str(REVIEWS_DIR / 'AKM_All.mp4'),
    ], check=True)
    (REVIEWS_DIR / 'AKM_Timeline.json').write_text(json.dumps(all_marks, ensure_ascii=False, indent=2), encoding='utf8')
    print(f'ALL_MP4_DONE clips={len(all_marks)} frames={global_cursor} sec={global_cursor / RATE:.2f}s', flush=True)

    render_quarter_slowmo(st)
    render_stills(st)
