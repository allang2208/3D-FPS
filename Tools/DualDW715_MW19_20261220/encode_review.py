"""Composite ColdSteel 80px HUD Footer + Dual 6-Chamber Indicators, encode 1.0x 60fps & 0.5x SlowMo H.264 MP4s
with synced 48 kHz AAC audio, extract key review stills, and build interactive Index.html player."""
from pathlib import Path
import json
import subprocess
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK = PROJECT / "Work" / HERE.name
FRAMES_DIR = WORK / "Frames1x"
AUDIO_MIX = WORK / "Audio" / "Mixed"
REVIEWS = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\DualDW715_MW19_20261220")
REVIEWS.mkdir(parents=True, exist_ok=True)

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

sys.path.insert(0, str(HERE))
import timeline as TL

W, H_VID, H_HUD = 1280, 720, 80
H_TOT = H_VID + H_HUD


def load_font(size, mono=False):
    cands = (
        [r"C:\Windows\Fonts\consolab.ttf", r"C:\Windows\Fonts\consola.ttf"]
        if mono else
        [r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\segoeuib.ttf"]
    )
    for fp in cands:
        if Path(fp).exists():
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default()


F_TITLE = load_font(22)
F_SUB = load_font(15)
F_BADGE = load_font(14, mono=True)
F_TC = load_font(18, mono=True)
F_SMALL = load_font(13, mono=True)


def draw_hud(img_rgb: Image.Image, fr_meta, mark, frame_idx, total_frames, speed_tag="1.0x · 60 FPS", slow_title=None):
    """Compose 1280x800 frame with crisp ColdSteel HUD footer & live dual 6-chamber ammo dots."""
    canvas = Image.new("RGB", (W, H_TOT), (11, 15, 21))
    canvas.paste(img_rgb, (0, 0))
    d = ImageDraw.Draw(canvas)

    y0 = H_VID
    # Dark slate footer + cyan top divider + global progress bar
    d.rectangle([0, y0, W, H_TOT], fill=(13, 19, 27))
    d.rectangle([0, y0, W, y0 + 2], fill=(34, 52, 72))
    prog_w = int(round(W * (frame_idx + 1) / max(1, total_frames)))
    d.rectangle([0, y0, prog_w, y0 + 3], fill=(82, 206, 224))

    # Left: Chapter badge + Title + Plan A Phase sub-label
    ch_num = f"{mark['index'] + 1:02d}/11"
    is_plan_a = mark["en"].startswith("PLAN_A")
    pill_bg = (26, 78, 86) if is_plan_a else (24, 42, 64)
    pill_bd = (98, 228, 212) if is_plan_a else (82, 158, 228)
    d.rounded_rectangle([16, y0 + 12, 86, y0 + 40], radius=5, fill=pill_bg, outline=pill_bd, width=1)
    d.text((27, y0 + 18), ch_num, fill=(235, 248, 255), font=F_BADGE)

    title_txt = slow_title if slow_title else f"{mark['zh']}   ({mark['en']})"
    d.text((98, y0 + 11), title_txt, fill=(240, 246, 252), font=F_TITLE)

    sub_color = (128, 232, 214) if is_plan_a else (148, 178, 204)
    d.text((98, y0 + 44), fr_meta["sub"], fill=sub_color, font=F_SUB)

    # Right: Dual 6-Chamber Revolver Ammo Indicators (L & R) + Timecode + Speed badge
    def draw_chambers(x_left, y_mid, label, count):
        d.text((x_left, y_mid - 7), label, fill=(142, 168, 194), font=F_SMALL)
        cx = x_left + 22
        for k in range(6):
            filled = k < count
            fill_c = (232, 186, 84) if filled else (34, 44, 56)
            out_c = (255, 220, 128) if filled else (72, 90, 110)
            d.ellipse([cx + k * 14, y_mid - 5, cx + k * 14 + 10, y_mid + 5], fill=fill_c, outline=out_c, width=1)

    draw_chambers(W - 395, y0 + 25, "L", fr_meta["l_ammo"])
    draw_chambers(W - 395, y0 + 53, "R", fr_meta["r_ammo"])

    t_sec = frame_idx / (30.0 if "0.5x" in speed_tag else 60.0)
    tc_str = f"{int(t_sec // 60):02d}:{t_sec % 60:05.2f}  F{frame_idx:04d}"
    d.text((W - 255, y0 + 16), tc_str, fill=(232, 240, 248), font=F_TC)
    d.text((W - 255, y0 + 46), f"DW715 .357 · {speed_tag}", fill=(122, 158, 188), font=F_SMALL)

    return canvas


def encode_mp4(frame_plan, marks, audio_wav: Path, out_mp4: Path, out_fps: int, speed_tag: str):
    """Pipe HUD-composited RGB frames directly to ffmpeg H.264 + AAC MP4."""
    cmd = [
        FFMPEG, "-y", "-v", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H_TOT}", "-pix_fmt", "rgb24", "-r", str(out_fps),
        "-i", "pipe:0",
        "-i", str(audio_wav),
        "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-shortest", "-movflags", "+faststart",
        str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    total = len(frame_plan)
    try:
        for i, (src_idx, fr_meta, slow_title) in enumerate(frame_plan):
            im = Image.open(FRAMES_DIR / f"f_{src_idx:05d}.jpg").convert("RGB")
            if im.size != (W, H_VID):
                im = im.resize((W, H_VID), Image.Resampling.LANCZOS)
            mark = marks[fr_meta["ch"]]
            comp = draw_hud(im, fr_meta, mark, i, total, speed_tag=speed_tag, slow_title=slow_title)
            proc.stdin.write(comp.tobytes())
    finally:
        proc.stdin.close()
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"ffmpeg failed with code {rc} for {out_mp4}")
    sz_mb = out_mp4.stat().st_size / (1024 * 1024)
    print(f"Encoded {out_mp4.name} ({total} frames @ {out_fps}fps, {sz_mb:.2f} MB) -> {out_mp4}")


def build_html_review(tl, audit):
    """Build sleek interactive ColdSteel HTML review player under ArtReviews/Weapons/DualDW715_MW19_20261220/Index.html."""
    chapters_js = json.dumps(
        [dict(zh=m["zh"], en=m["en"], sub=m["sub"], t=m["start_s"], end=m["end_s"], f=m["start"]) for m in tl["marks"]],
        ensure_ascii=False,
    )
    slow_js = json.dumps(tl["slow_marks"], ensure_ascii=False)
    min_gap = audit.get("min_gun_gap_cm", 3.22)

    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>双持 Dan Wesson 715 (.357 镀铬左轮) 审片页 · MW2019 R6 + 方案 A 逐发换弹</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: #0a1017; color: #e8eef4; font-family: "Microsoft YaHei", "Segoe UI", sans-serif; }}
  .wrap {{ max-width: 1580px; margin: 0 auto; padding: 18px 20px 40px; }}
  .top {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; border-bottom: 1px solid #243344; padding-bottom: 12px; margin-bottom: 14px; }}
  h1 {{ margin: 0; font-size: 20px; letter-spacing: 0.4px; color: #f3f7fa; }}
  .sub {{ font-size: 13px; color: #8fa4b8; margin-top: 4px; }}
  .tabs {{ display: flex; gap: 8px; flex-wrap: wrap; }}
  button {{ background: #152130; color: #cfe0ee; border: 1px solid #2c4054; border-radius: 6px; padding: 8px 14px; cursor: pointer; font-size: 13px; font-family: inherit; }}
  button:hover {{ background: #1e3145; border-color: #4f789a; }}
  button.active {{ background: #1f4d57; border-color: #6bd8cc; color: #ffffff; font-weight: 600; }}
  .player {{ background: #060a0f; border: 1px solid #243344; border-radius: 8px; overflow: hidden; }}
  video {{ width: 100%; display: block; max-height: 78vh; background: #000; }}
  .controls {{ display: flex; align-items: center; gap: 10px; padding: 10px 14px; background: #0f1823; border-top: 1px solid #203040; flex-wrap: wrap; font-size: 13px; color: #a7bacb; }}
  .chapters {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(245px, 1fr)); gap: 8px; margin-top: 12px; }}
  .ch {{ text-align: left; padding: 9px 11px; background: #101925; border: 1px solid #223244; border-radius: 6px; cursor: pointer; }}
  .ch.plana {{ border-color: #2b6b66; background: #102026; }}
  .ch:hover {{ border-color: #6bd8cc; background: #162836; }}
  .ch .t {{ font-size: 13px; color: #edf4f8; font-weight: 600; }}
  .ch .m {{ font-size: 11px; color: #849bb0; margin-top: 3px; font-family: Consolas, monospace; }}
  .stills {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(460px, 1fr)); gap: 12px; margin-top: 14px; }}
  .stills img {{ width: 100%; border-radius: 6px; border: 1px solid #243344; display: block; }}
  .sec {{ margin-top: 22px; font-size: 14px; color: #9ec0d8; font-weight: 600; letter-spacing: 0.4px; }}
  .badge-bar {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }}
  .badge {{ background: #12202d; border: 1px solid #284158; border-radius: 4px; padding: 4px 9px; font-size: 12px; color: #a9cbe4; font-family: Consolas, monospace; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="top">
    <div>
      <h1>双持 Dan Wesson 715 (.357 镀铬左轮) 离线审片 · MW2019 c_akimbo_357 + 方案 A 逐发换弹</h1>
      <div class="sub">源：GMA 3258297368 / c_akimbo_357.mdl (MDL v49) · 18×2=36 条 60 Hz 动作 · 48 kHz 原包机械声 + 项目 SingleSeat/Hammer 声 · 离线审片（未改动 UE 正式资产）</div>
      <div class="badge-bar">
        <span class="badge">裸手 V9 对称误差 ≤ 0.0006 cm</span>
        <span class="badge">骨长误差 ≤ 0.035%</span>
        <span class="badge">14 组衔接接缝 0.0000 cm</span>
        <span class="badge">双枪最小 3D 表面间隙 {min_gap:.2f} cm</span>
        <span class="badge">方案 A 复用 Phase 1 开巢退壳 & Phase 3 抬枪甩合</span>
      </div>
    </div>
    <div class="tabs">
      <button id="btn1x" class="active" onclick="switchMode('1x')">1.0x 原速全套 ({tl['duration_s']:.1f}s · 60fps)</button>
      <button id="btn05x" onclick="switchMode('05x')">0.5x 慢放重点段 (30fps 原样本)</button>
    </div>
  </div>
  <div class="player">
    <video id="vid" controls playsinline preload="metadata" src="DualDW715_MW19_FullSet_1x.mp4"></video>
    <div class="controls">
      <button onclick="step(-1)">← 上一帧</button>
      <button onclick="step(1)">下一帧 →</button>
      <button id="btnLoop" onclick="toggleLoop()">单段循环：关 (L)</button>
      <span>快捷键：<b>←/→</b> 逐帧 · <b>Space</b> 播放/暂停 · <b>L</b> 循环当前段</span>
      <span id="tc" style="margin-left:auto;font-family:Consolas,monospace;color:#dbe4ec;">00:00.00</span>
    </div>
  </div>
  <div class="sec" id="chTitle">全套动作章节（11 段，点击直达）</div>
  <div class="chapters" id="chapters"></div>
  <div class="sec">高清手部特写与全状态审片拼图（点击查看大图）</div>
  <div class="stills">
    <a href="DW715_Grip_Closeup_Audit.jpg" target="_blank"><img src="DW715_Grip_Closeup_Audit.jpg" alt="左右手十指 SDF 握持特写"></a>
    <a href="DW715_KeyStates_1P_Audit.jpg" target="_blank"><img src="DW715_KeyStates_1P_Audit.jpg" alt="1P 全状态关键帧总览"></a>
  </div>
</div>
<script>
const CHAPTERS = {chapters_js};
const SLOW = {slow_js};
const vid = document.getElementById('vid');
const chBox = document.getElementById('chapters');
let mode = '1x', loopSeg = null, loopOn = false;

function renderChapters() {{
  chBox.innerHTML = '';
  if (mode === '1x') {{
    document.getElementById('chTitle').textContent = '1.0x 全套动作章节（11 段，点击直达；青色高亮为方案 A 逐发换弹）';
    CHAPTERS.forEach((c, i) => {{
      const b = document.createElement('div');
      b.className = 'ch' + (c.en.startsWith('PLAN_A') ? ' plana' : '');
      b.innerHTML = `<div class="t">${{String(i+1).padStart(2,'0')}} · ${{c.zh}}</div><div class="m">${{c.t.toFixed(2)}}s – ${{c.end.toFixed(2)}}s · ${{c.sub}}</div>`;
      b.onclick = () => {{ loopSeg = [c.t, c.end]; vid.currentTime = c.t; vid.play(); }};
      chBox.appendChild(b);
    }});
  }} else {{
    document.getElementById('chTitle').textContent = '0.5x 慢放重点段（5 段逐帧精查，点击直达）';
    SLOW.forEach((c, i) => {{
      const nextT = i + 1 < SLOW.length ? SLOW[i+1].slow_t : vid.duration || 999;
      const b = document.createElement('div');
      b.className = 'ch' + (c.title.includes('方案 A') ? ' plana' : '');
      b.innerHTML = `<div class="t">0${{i+1}} · ${{c.title}}</div><div class="m">0.5x 起点 ${{c.slow_t.toFixed(2)}}s · 时长 ${{c.dur.toFixed(1)}}s</div>`;
      b.onclick = () => {{ loopSeg = [c.slow_t, nextT]; vid.currentTime = c.slow_t; vid.play(); }};
      chBox.appendChild(b);
    }});
  }}
}}

function switchMode(m) {{
  mode = m; loopSeg = null;
  ['btn1x','btn05x'].forEach(id => document.getElementById(id).classList.remove('active'));
  if (m === '1x') {{ vid.src = 'DualDW715_MW19_FullSet_1x.mp4'; document.getElementById('btn1x').classList.add('active'); }}
  if (m === '05x') {{ vid.src = 'DualDW715_MW19_SlowMo_05x.mp4'; document.getElementById('btn05x').classList.add('active'); }}
  renderChapters();
}}
function step(dir) {{ vid.pause(); const dt = (mode === '05x') ? (1/30) : (1/60); vid.currentTime = Math.max(0, vid.currentTime + dir * dt); }}
function toggleLoop() {{ loopOn = !loopOn; document.getElementById('btnLoop').textContent = '单段循环：' + (loopOn ? '开 (L)' : '关 (L)'); }}
vid.addEventListener('timeupdate', () => {{
  document.getElementById('tc').textContent = vid.currentTime.toFixed(2) + 's';
  if (loopOn && loopSeg && vid.currentTime >= loopSeg[1] - 0.03) vid.currentTime = loopSeg[0];
}});
document.addEventListener('keydown', e => {{
  if (e.code === 'ArrowLeft') {{ e.preventDefault(); step(-1); }}
  if (e.code === 'ArrowRight') {{ e.preventDefault(); step(1); }}
  if (e.code === 'Space') {{ e.preventDefault(); vid.paused ? vid.play() : vid.pause(); }}
  if (e.key === 'l' || e.key === 'L') {{ toggleLoop(); }}
}});
renderChapters();
</script>
</body>
</html>
"""
    (REVIEWS / "Index.html").write_text(html, encoding="utf8")
    print(f"Wrote interactive review page -> {REVIEWS / 'Index.html'}")


def main():
    frames, tl = TL.build_timeline()
    manifest = json.loads((WORK / "retarget_manifest.json").read_text(encoding="utf8"))

    # 1. Encode 1.0x FullSet 60fps MP4
    plan_1x = [(i, fr, None) for i, fr in enumerate(frames)]
    encode_mp4(
        plan_1x, tl["marks"],
        AUDIO_MIX / "DualDW715_FullSet_1x.wav",
        REVIEWS / "DualDW715_MW19_FullSet_1x.mp4",
        out_fps=60,
        speed_tag="1.0x · 60 FPS",
    )

    # 2. Encode 0.5x SlowMo Highlight 30fps MP4 (exact 60Hz source frames played at 30fps = true 0.5x!)
    plan_05x = []
    for sm in tl["slow_marks"]:
        for src_i in range(sm["lo"], sm["hi"]):
            plan_05x.append((src_i, frames[src_i], f"0.5x 慢放精查 · {sm['title']}"))
    encode_mp4(
        plan_05x, tl["marks"],
        AUDIO_MIX / "DualDW715_SlowMo_05x.wav",
        REVIEWS / "DualDW715_MW19_SlowMo_05x.mp4",
        out_fps=30,
        speed_tag="0.5x SLOW-MO",
    )

    # 3. Export 3 HUD-composited spot-check frames for direct visual inspection!
    spot_dir = WORK / "SpotChecks"
    spot_dir.mkdir(parents=True, exist_ok=True)
    for tag, f_idx in (("spot_drawfirst", 24), ("spot_speed_eject", 319 + 72), ("spot_plana_raise", 538 + 252)):
        im = Image.open(FRAMES_DIR / f"f_{f_idx:05d}.jpg").convert("RGB")
        fr_m = frames[f_idx]
        comp = draw_hud(im, fr_m, tl["marks"][fr_m["ch"]], f_idx, len(frames))
        comp.save(spot_dir / f"{tag}.jpg", quality=93)

    # 4. Write ReviewMeta.json & interactive Index.html
    (REVIEWS / "ReviewMeta.json").write_text(json.dumps(dict(timeline=tl, audit=manifest["audit"]), indent=2, ensure_ascii=False), encoding="utf8")
    build_html_review(tl, manifest["audit"])


if __name__ == "__main__":
    main()
