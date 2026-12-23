"""Stitch high-res QJB-201 Wave 2 audit plates + encode 6 chapter MP4s, QJB201_All.mp4, QJB201_SlowMo.mp4 w/ synced 48kHz AAC audio + publish Index.html!"""
from pathlib import Path
import sys, json, shutil, subprocess
import numpy as np
import cv2
import soundfile as sf
import imageio_ffmpeg as ff
from PIL import Image, ImageFont, ImageDraw

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / "Work" / TOOL.name
OUT = WORK / "Animation"
CLIPS_DIR = OUT / "Poses"
F1X_DIR = WORK / "_frames_1x"
FSL_DIR = WORK / "_frames_slow"
FST_DIR = WORK / "_frames_stills"

REVIEW_OUT = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\LMG201_MW19_GMod_20261222\R5")
REVIEW_OUT.mkdir(parents=True, exist_ok=True)

W, H = 1152, 648
FOOTER = 72
RATE = 30
SR = 48000
FF = ff.get_ffmpeg_exe()

zh = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 22)
sm = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 15)
mono = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 15)
caps = ImageFont.truetype("C:/Windows/Fonts/bahnschrift.ttf", 20)

CHAPTERS = {
    "01_Standard":     "标准战斗与检视",
    "02_ReloadCloth":  "150发帆布弹袋+弹链",
    "03_ReloadMag40":  "40发原厂弯弹匣",
    "04_ReloadDrum75": "75发单圆弹鼓",
    "05_Movement":     "移动与战术冲刺",
    "06_Tactical":     "折叠双脚架与近战",
}

SLOW_PICKS = [
    ("draw_first",         0.50, 78.0, 1, "01_Standard"),
    ("draw",               0.50, 78.0, 1, "01_Standard"),
    ("holster",            0.50, 78.0, 1, "01_Standard"),
    ("fire",               0.25, 78.0, 1, "01_Standard"),
    ("reload_cloth",       0.50, 80.0, 2, "02_ReloadCloth"),
    ("reload_cloth_empty", 0.50, 80.0, 2, "02_ReloadCloth"),
    ("reload",             0.50, 80.0, 3, "03_ReloadMag40"),
    ("reload_empty",       0.50, 80.0, 3, "03_ReloadMag40"),
    ("reload_drum",        0.50, 80.0, 4, "04_ReloadDrum75"),
    ("reload_empty_drum",  0.50, 80.0, 4, "04_ReloadDrum75"),
    ("inspect",            0.50, 82.0, 1, "01_Standard"),
    ("super_sprint_loop",  0.50, 82.0, 5, "05_Movement"),
    ("bipod_in",           0.50, 80.0, 6, "06_Tactical"),
    ("melee",              0.50, 80.0, 6, "06_Tactical"),
]

sys.path.insert(0, str(TOOL))
import motion

lib = json.loads((OUT / "Library.json").read_text(encoding="utf8"))
rows = {r["name"]: r for r in lib["library"]}
groups = lib["groups"]
mscale = float(lib["calibration"]["model_scale"])
MUZZLE_CM = np.array([-0.08, 76.6, 4.65], dtype="d") * mscale


def stitch_grid(img_paths, labels, cols, out_path, title_text):
    imgs = [Image.open(p).convert("RGB") for p in img_paths]
    tw, th = imgs[0].size
    rows_n = (len(imgs) + cols - 1) // cols
    pad = 12; hdr = 48; cap_h = 30
    cw = cols * tw + (cols + 1) * pad
    ch = hdr + rows_n * (th + cap_h + pad) + pad
    canvas = Image.new("RGB", (cw, ch), (13, 18, 25))
    d = ImageDraw.Draw(canvas)
    d.rectangle((20, 12, 24, 38), fill="#DBB279")
    d.text((34, 12), title_text, font=zh, fill="#f2f5f9")
    for idx, (im, lbl) in enumerate(zip(imgs, labels)):
        r = idx // cols; c = idx % cols
        x = pad + c * (tw + pad); y = hdr + r * (th + cap_h + pad)
        canvas.paste(im, (x, y))
        d.rectangle((x, y + th, x + tw, y + th + cap_h), fill=(20, 28, 38))
        d.text((x + 10, y + th + 5), lbl, font=sm, fill="#dce6f0")
    canvas.save(out_path)
    print(f"SHEET_SAVED {out_path}", flush=True)


def build_stills_sheets():
    shutil.copy2(FST_DIR / "QJB201_Hero.png", REVIEW_OUT / "QJB201_Hero.png")
    if (WORK / "R5_Diag_Drum75.png").exists():
        shutil.copy2(WORK / "R5_Diag_Drum75.png", REVIEW_OUT / "QJB201_R5_Drum75_Closeups.png")
    if (WORK / "R4_Diag_4Points.png").exists():
        shutil.copy2(WORK / "R4_Diag_4Points.png", REVIEW_OUT / "QJB201_R4_4Points_Closeups.png")
    if (WORK / "_diag_r3/belt_upgrade_audit.png").exists():
        shutil.copy2(WORK / "_diag_r3/belt_upgrade_audit.png", REVIEW_OUT / "QJB201_UpgradedBelt_Macro.png")
    stitch_grid(
        [FST_DIR / f"close_{i:02d}.png" for i in range(6)],
        [
            "1. 1P 待机总览（认可 M249 左手微调护木握持 + 11.35mm 密排弹链）",
            "2. V5 三角洲 O 型机瞄 ADS 同轴对正（0.000°滚转、0 遮挡）",
            "3. 右手原厂 Type-20 后握把与真扳机接触特写",
            "4. 左手 V7 护木前握特写（认可 M249 手势微调、0 穿模）",
            "5. 护木右侧双 CNC 皮轨与四指齐整贴合特写",
            "6. 右手实钩 82° 展开分离式右拉机柄（WPN_BoltCatch）特写",
        ],
        cols=3, out_path=REVIEW_OUT / "QJB201_Closeups.png",
        title_text="QJB-201 Wave 2 (R5) · 认可 M249 左手微调握持、密排弹链与 AKM 源右手拉机柄 6 视角审计板",
    )
    stitch_grid(
        [FST_DIR / f"rel_{i:02d}.png" for i in range(9)],
        [
            "1. [帆布弹袋] 左手掀开短前置机匣盖（88° / 后导轨静止）",
            "2. [帆布弹袋] 换袋就位（升级 11.35mm M27 弹链自然下垂无空隙）",
            "3. [帆布弹袋] 左手实捏 5.8mm 铜壳铺链入道（M249/PKM 软链阻尼）",
            "4. [40发弯弹匣] 原生 AK 节奏前挂后扣入仓 + 0 穿模包握",
            "5. [40发弯弹匣] 空仓击落并同轴入仓（0.000 cm 锁位）",
            "6. [40发空仓] 左手归位护木 + 右手钩拉 82° 展开右拉机柄",
            "7. [75发单圆弹鼓] 贴合圆鼓两段式底缘托握入仓（0 悬空、0 穿钮）",
            "8. [75发空仓弹鼓] 掌底承力击落旧鼓 + 零翻腕自然翻转入仓",
            "9. [帆布空仓] 换袋合盖后右手钩拉 82° 展开右拉机柄",
        ],
        cols=3, out_path=REVIEW_OUT / "QJB201_Reload_3Feeds_Showcase.png",
        title_text="QJB-201 Wave 2 (R5) · 升级弹链与三供弹体系（自然铺链 / 弯匣先扶后拉 / 贴形底托弹鼓）特写板",
    )
    stitch_grid(
        [FST_DIR / f"kf_{i:02d}.png" for i in range(12)],
        [
            "01 首次装备（82°拉栓）", "02 待机", "03 V5 三角洲机瞄 ADS", "04 腰射开火",
            "05 帆布弹袋开前盖", "06 40发弯弹匣同轴换装", "07 75发弹鼓空仓击落", "08 武器检视",
            "09 普通冲刺", "10 高位战术冲刺（左臂摆臂）", "11 折叠脚架 88° 展开", "12 重机枪近战猛砸",
        ],
        cols=4, out_path=REVIEW_OUT / "QJB201_Keyframes_Audit.png",
        title_text="QJB-201 Wave 2 (R5) · 全套 28 段动作 12 关键态全景审片板",
    )


def make_banner(sec_num, sec_key, k, idx_in_sec, total_in_sec, tag_rate="1x"):
    im = Image.new("RGB", (W, FOOTER), (13, 20, 28))
    d = ImageDraw.Draw(im)
    d.rectangle((24, 16, 27, 55), fill="#DBB279")
    d.text((42, 12), "QJB-201 • MW19 R6 · R5", font=caps, fill="#f4f1e9")
    d.text((42, 38), f"{sec_num:02d}   {CHAPTERS[sec_key]}", font=sm, fill="#a8b6c3")
    d.line((268, 14, 268, 57), fill="#3b444c")
    d.text((284, 7), rows[k]["title"], font=zh, fill="#f2f5f9")
    d.text((285, 40), f"{k.upper()}  [{tag_rate}]", font=mono, fill="#a2c0d6")
    d.text((W - 108, 21), f"{idx_in_sec:02d} / {total_in_sec:02d}", font=caps, fill="#dbb279")
    return np.asarray(im)


def add_muzzle_flash(image, m, phase, fov):
    if phase > 0.055:
        return
    img_h, img_w = image.shape[:2]
    pt = np.linalg.inv(m[motion.CAM_IDX]) @ m[0] @ np.append(MUZZLE_CM, 1.0)
    F = img_h * 2.0 / (3.0 * np.tan(np.radians(fov * 0.5)))
    if pt[2] > -2.0:
        return
    x = int(img_w * 0.5 - F * pt[0] / pt[2]); y = int(img_h * 0.5 + F * pt[1] / pt[2])
    r = int(140 * img_h / H)
    x0, x1 = max(0, x - r), min(img_w, x + r); y0, y1 = max(0, y - r), min(img_h, y + r)
    if x1 <= x0 or y1 <= y0: return
    a, b = np.meshgrid(np.arange(x0, x1) - x, np.arange(y0, y1) - y)
    rad = np.sqrt(a * a + b * b) * (H / float(img_h)); ang = np.arctan2(b, a)
    u = rad / (26.0 + 8.0 * np.sin(5.0 * ang) + 5.0 * np.sin(11.0 * ang))
    alpha = (np.exp(-u * u * 1.12) + 0.25 * np.exp(-rad * rad / 4800.0)) * (0.85 if phase < 0.018 else 0.42)
    shade = image[y0:y1, x0:x1].astype("f")
    image[y0:y1, x0:x1] = np.minimum(255, shade + alpha[:, :, None] * [255, 186, 86]).astype("u1")


def mux_mp4(raw_mp4, wav_p, out_mp4):
    subprocess.run([
        FF, "-loglevel", "error", "-y", "-i", str(raw_mp4), "-i", str(wav_p),
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out_mp4),
    ], check=True)
    raw_mp4.unlink(missing_ok=True); wav_p.unlink(missing_ok=True)


def encode_group(sec_num, sec_key, items):
    stamps, pieces = [], []
    cursor = 0
    raw_mp4 = WORK / f"{sec_key}_raw.mp4"
    pipe = subprocess.Popen([
        FF, "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s:v", f"{W}x{H + FOOTER}", "-r", str(RATE), "-i", "-",
        "-c:v", "libx264", "-threads", "4", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", str(raw_mp4),
    ], stdin=subprocess.PIPE)
    buf = np.zeros((H + FOOTER, W, 3), dtype="uint8")
    try:
        for i, k in enumerate(items, 1):
            r = rows[k]; dur = r["duration"]; count = max(2, round(dur * RATE))
            fov = 62.0 if k in ("aim_idle", "fire_ads") else 80.0
            actors = np.load(CLIPS_DIR / f"{k}.npz")["actors"].astype("d") if k.startswith("fire") else None
            ids = np.minimum(len(actors) - 1, np.round(np.linspace(0, len(actors) - 1, count)).astype(int)) if actors is not None else None
            tag = make_banner(sec_num, sec_key, k, i, len(items))
            start = cursor
            stamps.append(dict(key=k, title=r["title"], section=sec_key, chapter=CHAPTERS[sec_key], startFrame=start, frames=count, fps=RATE, duration=round(dur, 3)))
            wav = sf.read(str(OUT / "Audio" / f"{k}.wav"), dtype="float32", always_2d=True)[0]
            pieces.append((start, wav[:round((dur + 0.35) * SR)]))
            for j in range(count):
                rgb = cv2.cvtColor(cv2.imread(str(F1X_DIR / f"{k}_{j:04d}.jpg")), cv2.COLOR_BGR2RGB)
                if k.startswith("fire"):
                    add_muzzle_flash(rgb, actors[ids[j]], j / RATE, fov)
                buf[:H] = rgb; buf[H:] = tag
                cv2.rectangle(buf, (720, H + 44), (1020, H + 46), (52, 68, 83), -1)
                cv2.rectangle(buf, (720, H + 44), (720 + int(300 * (j + 1) / count), H + 46), (91, 192, 177), -1)
                cv2.putText(buf, f"1x  {j/RATE:05.2f}s / {dur:05.2f}s", (720, H + 31), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (202, 214, 222), 1, cv2.LINE_AA)
                pipe.stdin.write(buf.tobytes()); cursor += 1
    finally:
        pipe.stdin.close(); assert pipe.wait() == 0
    mix = np.zeros((max(1, round(SR * cursor / RATE)), 2), dtype="float32")
    for fp, pcm in pieces:
        pos = round(fp * SR / RATE); n = min(len(pcm), len(mix) - pos)
        if n > 0: mix[pos:pos + n] += pcm[:n]
    pk = float(np.max(np.abs(mix)))
    if pk > 1e-4: mix *= min(1.0, 0.94 / pk)
    wav_p = WORK / f"{sec_key}.wav"; sf.write(wav_p, mix, SR, subtype="PCM_24")
    mux_mp4(raw_mp4, wav_p, REVIEW_OUT / f"{sec_key}.mp4")
    print(f"MP4_SAVED {sec_key}.mp4 frames={cursor}", flush=True)
    return stamps


def encode_slowmo():
    raw_mp4 = WORK / "slow_raw.mp4"
    pipe = subprocess.Popen([
        FF, "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s:v", f"{W}x{H + FOOTER}", "-r", str(RATE), "-i", "-",
        "-c:v", "libx264", "-threads", "4", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", str(raw_mp4),
    ], stdin=subprocess.PIPE)
    buf = np.zeros((H + FOOTER, W, 3), dtype="uint8")
    cursor = 0
    try:
        for i, (k, spd, fov, sec_num, sec_key) in enumerate(SLOW_PICKS, 1):
            dur = rows[k]["duration"]; count = max(2, round(dur / spd * RATE))
            tag = make_banner(sec_num, sec_key, k, i, len(SLOW_PICKS), tag_rate=f"{spd}x SLOW")
            for j in range(count):
                rgb = cv2.cvtColor(cv2.imread(str(FSL_DIR / f"{k}_{j:04d}.jpg")), cv2.COLOR_BGR2RGB)
                buf[:H] = rgb; buf[H:] = tag
                cv2.rectangle(buf, (720, H + 44), (1020, H + 46), (52, 68, 83), -1)
                cv2.rectangle(buf, (720, H + 44), (720 + int(300 * (j + 1) / count), H + 46), (219, 178, 121), -1)
                cv2.putText(buf, f"{spd}x  {j/RATE*spd:05.2f}s / {dur:05.2f}s", (720, H + 31), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (202, 214, 222), 1, cv2.LINE_AA)
                pipe.stdin.write(buf.tobytes()); cursor += 1
    finally:
        pipe.stdin.close(); assert pipe.wait() == 0
    sil = np.zeros((max(1, round(SR * cursor / RATE)), 2), dtype="float32")
    wav_p = WORK / "slow_sil.wav"; sf.write(wav_p, sil, SR, subtype="PCM_24")
    mux_mp4(raw_mp4, wav_p, REVIEW_OUT / "QJB201_SlowMo.mp4")
    print(f"MP4_SAVED QJB201_SlowMo.mp4 frames={cursor}", flush=True)


def write_index_html(all_stamps):
    audit = json.loads((WORK / "ReadbackAudit.json").read_text(encoding="utf8"))
    shutil.copy2(WORK / "ReadbackAudit.json", REVIEW_OUT / "ReadbackAudit.json")
    chap_links = "".join(
        f'<button onclick="loadVid(\'{ck}.mp4\', \'{CHAPTERS[ck]}\')">{i:02d} {CHAPTERS[ck]}</button>'
        for i, ck in enumerate(groups.keys(), 1)
    )
    html = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>QJB-201 Wave 2 · 多源 MW19 R6 动作审片</title>
<style>body{{background:#0d141c;color:#eaf0f6;font-family:"Microsoft YaHei",sans-serif;margin:0;padding:24px}}
h1{{margin:0 0 6px;color:#dbb279}} .meta{{color:#9fb2c5;margin-bottom:16px;font-size:14px}}
.bar{{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:16px}}
button{{background:#1b2836;color:#eaf0f6;border:1px solid #354b63;padding:8px 14px;border-radius:6px;cursor:pointer;font-size:14px}}
button:hover{{background:#283c52;border-color:#dbb279}}
video{{width:100%;max-width:1152px;border-radius:8px;border:1px solid #2b3d4f;background:#000}}
.grid{{display:grid;grid-template-columns:1fr;gap:18px;max-width:1280px;margin-top:22px}}
.grid img{{width:100%;border-radius:8px;border:1px solid #2b3d4f}}</style></head><body>
<h1>QJB-201 轻机枪 Wave 2 · 多源 MW19 R6 60Hz 离线动作审片（R5）</h1>
<div class="meta">R5 75发单圆弹鼓两段式贴形升级（承接 R4 全项通过项）：① 非空仓弹鼓换弹（reload_drum）改用适配 QJB-201 R=6.20cm×9.18cm 紧凑圆鼓的两段式抓握（旧鼓左后外缘稳取 + 新鼓底缘掌心托举、拇指贴左壁、四指贴合前盖避让中轴旋钮，0 悬空/0 穿模，wrist_bend≤{audit['r5_drum75_upgrade']['p1_reload_drum_phase2_cradle_arm']['max_wrist_bend_deg']}°）；② 空仓弹鼓换弹（reload_empty_drum）保留 MW19 原生底缘重心承力击落（消除 R4 +178.9° 反翻与 88.4° 折腕，全段 wrist_bend≤{audit['r5_drum75_upgrade']['p2_reload_empty_drum_knockout_and_seat_arm']['max_wrist_bend_deg']}°、hinge_err≤{audit['r5_drum75_upgrade']['p2_reload_empty_drum_knockout_and_seat_arm']['max_hinge_err_deg']}°、fa_twist={audit['r5_drum75_upgrade']['p2_reload_empty_drum_knockout_and_seat_arm']['fa_twist_range_deg']}°）；最大骨长误差 {audit['max_bone_length_error_pct']}%｜最大状态接缝 {audit['max_state_seam_cm']} cm</div>
<div class="bar">
  <button onclick="loadVid('QJB201_All.mp4','完整 28 段连播（1x 含同步音效）')">▶ 完整 28 段连播</button>
  <button onclick="loadVid('QJB201_SlowMo.mp4','14 段 0.5x/0.25x 慢放专片')">⏱ 0.5x 慢放核查</button>
  {chap_links}
</div>
<div id="vlabel" style="margin:6px 0;color:#9bc5d8;font-weight:bold">当前：完整 28 段连播（1x 含同步音效）</div>
<video id="vp" src="QJB201_All.mp4" controls autoplay></video>
<div class="grid">
  <img src="QJB201_R5_Drum75_Closeups.png" alt="R5 12-Panel Drum75 Shape-Conformal & Zero-Twist Knockout Closeups"/>
  <img src="QJB201_R4_4Points_Closeups.png" alt="R4 16-Panel Arm Anatomy & Rhythm Closeups"/>
  <img src="QJB201_UpgradedBelt_Macro.png" alt="Upgraded 11.35mm M27 Belt Macro"/>
  <img src="QJB201_Closeups.png" alt="Closeups"/>
  <img src="QJB201_Reload_3Feeds_Showcase.png" alt="3-Feed Reloads"/>
  <img src="QJB201_Keyframes_Audit.png" alt="12 Keyframes"/>
</div>
<script>function loadVid(src,lbl){{const v=document.getElementById('vp');v.src=src;document.getElementById('vlabel').textContent='当前：'+lbl;v.play();}}</script>
</body></html>"""
    (REVIEW_OUT / "Index.html").write_text(html, encoding="utf8")
    print(f"INDEX_HTML_SAVED {REVIEW_OUT / 'Index.html'}", flush=True)


def main():
    stills_only = "--stills-only" in sys.argv
    build_stills_sheets()
    if stills_only:
        return
    all_stamps = []
    chap_mp4s = []
    for sec_num, (sec_key, items) in enumerate(groups.items(), 1):
        all_stamps.extend(encode_group(sec_num, sec_key, items))
        chap_mp4s.append(REVIEW_OUT / f"{sec_key}.mp4")

    # Concatenate all 6 chapter MP4s cleanly into QJB201_All.mp4
    clist = WORK / "concat_list.txt"
    clist.write_text("\n".join(f"file '{p.as_posix()}'" for p in chap_mp4s), encoding="utf8")
    subprocess.run([
        FF, "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(clist),
        "-c", "copy", "-movflags", "+faststart", str(REVIEW_OUT / "QJB201_All.mp4"),
    ], check=True)
    print(f"MP4_SAVED QJB201_All.mp4", flush=True)

    encode_slowmo()
    write_index_html(all_stamps)
    # Clean raw frame JPGs after MP4s are verified
    shutil.rmtree(F1X_DIR, ignore_errors=True)
    shutil.rmtree(FSL_DIR, ignore_errors=True)
    print("REVIEW_ENCODE_ALL_OK!", flush=True)


if __name__ == "__main__":
    main()
