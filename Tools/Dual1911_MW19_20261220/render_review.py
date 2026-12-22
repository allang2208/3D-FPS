"""Render 1600x996 60fps 1.0x FullSet + 0.5x SlowMo GPU review videos with synced 48kHz audio and ColdSteel HUD bar."""
from pathlib import Path
import json
import os
import subprocess
import sys
import time
import numpy as np
import cv2
import imageio_ffmpeg as ff
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK = PROJECT / "Work" / HERE.name
MASTER = WORK / "Master"
SHOWCASE = MASTER / "Showcase"
REVIEW_OUT = Path(os.environ.get("FPS_WEAPON_REVIEW_ROOT", "F:/FPSGAMEData/ArtReviews/Weapons")) / HERE.name
REVIEW_OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(WORK / "py"))
import moderngl  # noqa: F401
sys.path.insert(0, str(PROJECT / "Tools/DualPistolFit_20261217"))
from rig import weapon, I, inv
from effects import cases
import render as R

FFMPEG = ff.get_ffmpeg_exe()
NJ = weapon("N")
NJ.bind = NJ.raw.copy()  # True clean symmetric UE5 V9 open-hand rest mesh (zero closed-grip sculpt offset!)
NJ_NAMES = NJ.names
NJ_ID = NJ.id

W, H = 1600, 900
BAR_H = 96
FOV = 74.0


def load_font(fname, size):
    return ImageFont.truetype("C:/Windows/Fonts/" + fname, size)


F_HEAVY = load_font("msyhbd.ttc", 26)
F_LABEL = load_font("msyh.ttc", 20)
F_TALL = load_font("bahnschrift.ttf", 25)
F_MINI = load_font("bahnschrift.ttf", 17)

COL_R = "#6bd8cc"
COL_L = "#f2b36f"
COL_WHITE = "#f3f6f7"
COL_MUTED = "#9caebb"
COL_INK = "#0d151f"


def fmt_tc(frame_idx, fps=60):
    s = frame_idx / fps
    return f"{int(s // 60):02d}:{int(s % 60):02d}.{int((s % 1) * 100):02d}"


def side_state(mark, local_f, side_ch, shots_in_mark, is_empty):
    key = mark["key"]
    if key == "draw_first":
        return "交错上膛" if 32 <= local_f <= 56 else ("首次拔枪" if local_f < 92 else "就绪")
    if key == "draw":
        return "常规拔枪" if local_f < 34 else "就绪"
    if key == "holster":
        return "收枪"
    if key == "idle":
        return "待机"
    if key == "walk":
        return "行走"
    if key == "move":
        return "慢跑"
    if key == "sprint_in":
        return "进入冲刺"
    if key == "sprint_loop":
        return "冲刺"
    if key == "sprint_out":
        return "退出冲刺"
    if key == "super_sprint_in":
        return "进入战术冲刺"
    if key == "super_sprint_loop":
        return "战术冲刺"
    if key == "super_sprint_out":
        return "退出战术冲刺"
    if key == "inspect":
        return "双持检视"
    if key == "melee":
        return "右重挥击" if side_ch == "r" else "左护势"
    if key == "melee2":
        return "双枪交错击"
    if key == "melee3":
        return "左反挥击" if side_ch == "l" else "右护势"
    if key == "fire_combo":
        for sh in reversed(shots_in_mark):
            if sh["side"] == side_ch and local_f >= sh["local_f"]:
                dt = local_f - sh["local_f"]
                if dt < 12:
                    return "末发后锁" if sh["last"] else "开火"
                if sh["last"]:
                    return "空仓后锁"
                break
        return "空仓后锁" if is_empty else "待机"
    if key in ("reload", "reload_empty", "reload_fast", "reload_fast_empty"):
        dry = "empty" in key
        fast = "fast" in key
        drop = (16 if side_ch == "r" else 24) if not fast else (16 if side_ch == "r" else 20)
        seat = (110 if side_ch == "r" else 114) if not fast else (82 if side_ch == "r" else 102)
        rel = (152 if side_ch == "r" else 156) if not fast else (120 if side_ch == "r" else 124)
        if local_f < drop:
            return "空仓换弹" if dry else "战术换弹"
        if local_f < drop + 22:
            return "甩落旧匣"
        if local_f < seat:
            return "下沉换匣"
        if dry and local_f < rel:
            return "抬枪待复进"
        if dry and local_f < rel + 16:
            return "解套筒复进"
        return "回握就绪"
    return "待机"


def draw_footer(tl, frame_idx, slow=False):
    marks = tl["marks"]
    m_idx = 0
    for idx, m in enumerate(marks):
        if m["start"] <= frame_idx:
            m_idx = idx
    mark = marks[m_idx]
    local_f = frame_idx - mark["start"]

    # Shots belonging to current mark
    shots_m = [dict(side=s["side"], last=s["last"], local_f=s["frame"] - mark["start"])
               for s in tl["shots"] if mark["start"] <= s["frame"] < mark["end"]]
    emp_r = any(s["side"] == "r" and s["last"] and local_f >= s["local_f"] for s in shots_m)
    emp_l = any(s["side"] == "l" and s["last"] and local_f >= s["local_f"] for s in shots_m)

    st_r = side_state(mark, local_f, "r", shots_m, emp_r)
    st_l = side_state(mark, local_f, "l", shots_m, emp_l)

    img = Image.new("RGB", (W, BAR_H), COL_INK)
    d = ImageDraw.Draw(img)
    # Top subtle hairline
    d.line([(0, 0), (W, 0)], fill="#2b3a4b", width=2)

    # Left & Right gun badges
    for s_idx, (tag, st_txt, tone, x0) in enumerate([("L", st_l, COL_L, 34), ("R", st_r, COL_R, 1306)]):
        d.rounded_rectangle((x0, 24, x0 + 42, 68), 6, fill=tone)
        d.text((x0 + 21, 46), tag, fill=COL_INK, font=F_TALL, anchor="mm")
        d.text((x0 + 58, 17), "NIGHTJAR 1911", fill=COL_WHITE, font=F_TALL)
        d.text((x0 + 58, 51), st_txt, fill=tone, font=F_LABEL)

    d.line([(298, 20), (298, 76)], fill="#374454", width=1)
    d.line([(1278, 20), (1278, 76)], fill="#374454", width=1)

    d.text((332, 16), mark["zh"], fill=COL_WHITE, font=F_HEAVY)
    d.text((334, 54), f"{m_idx + 1:02d}/{len(marks):02d}  ·  {mark['en']}", fill=COL_MUTED, font=F_MINI)

    # Progress bar + speed badge + timecode
    bx0, bx1, by = 800, 1110, 52
    d.line([(bx0, by), (bx1, by)], fill="#2b3d4e", width=4)
    prog = min(1.0, (frame_idx + 1) / tl["frames"])
    d.line([(bx0, by), (bx0 + int((bx1 - bx0) * prog), by)], fill="#7ac4c5", width=4)

    d.text((1188, 27), "0.5x SLOW" if slow else "1.0x  60FPS", fill="#a9c6df", font=F_MINI, anchor="mm")
    d.text((1188, 56), f"{fmt_tc(frame_idx)}  #{frame_idx:04d}", fill="#dbe3ea", font=F_MINI, anchor="mm")
    return np.array(img)


class ShowcasePlayback:
    def __init__(self, r_arr, l_arr, cam_arr, pr, pl, shots):
        self.r = r_arr
        self.l = l_arr
        self.cam = cam_arr
        self.pr = pr
        self.pl = pl
        self.shots = shots
        self.w = [NJ, NJ]
        self.arms = [R.Arm(NJ, "r"), R.Arm(NJ, "l")]
        self.b = [self.r, self.l]
        ej_r = [s["frame"] + 2 for s in shots if s["side"] == "r"]
        ej_l = [s["frame"] + 2 for s in shots if s["side"] == "l"]
        self.cases = [
            cases(NJ, self.r, dict(eject=ej_r)),
            cases(NJ, self.l, dict(eject=ej_l)),
        ]
        self.brass = R.brass("N")

    def prepare(self, i):
        data, lights, fx = [], [], []
        for side, arm in enumerate(self.arms):
            b = self.b[side][i].astype("d")
            m = b @ inv(NJ.rest)
            arm.update(m)
            data.append((I, arm))
            prop = self.pr if side == 0 else self.pl
            vis_mag = bool(prop["mag_vis"][i])
            dry = bool(prop["empty"][i])
            for j, piece in R.parts("N"):
                k = NJ_NAMES[j]
                if k in ("WPN_SOCKET_Magazine", "WPN_Bullet", "WPN_Follower"):
                    if not vis_mag:
                        continue
                    if k == "WPN_Bullet" and dry:
                        continue
                data.append((m[j], piece))
            for tr in self.cases[side].get(i, []):
                data.append((tr, self.brass))
            thrust = 0.0
            s_ch = "r" if side == 0 else "l"
            for sh in self.shots:
                if sh["side"] != s_ch:
                    continue
                d = i - sh["frame"]
                if 0 <= d < 3:
                    thrust = [1.0, 0.44, 0.10][d] * 0.96
                if 0 <= d < 26:
                    fx.append((side, i, sh["frame"]))
            lights.append((*b[NJ_ID("WPN_SOCKET_Muzzle"), :3, 3], thrust))
        return data, lights, fx


def render_all():
    tl = json.loads((MASTER / "Timeline.json").read_text(encoding="utf8"))
    r_all = np.load(SHOWCASE / "r.npy")
    l_all = np.load(SHOWCASE / "l.npy")
    c_all = np.load(SHOWCASE / "Camera.npy")
    pr = dict(np.load(SHOWCASE / "props_r.npz"))
    pl = dict(np.load(SHOWCASE / "props_l.npz"))
    n_tot = tl["frames"]

    play = ShowcasePlayback(r_all, l_all, c_all, pr, pl, tl["shots"])
    st = R.Stage(W, H, 1.25)

    # 1. Render raw 1600x900 60fps showcase master to Work/ (fast reusable intermediate for both 1x & 0.5x!)
    raw_mp4 = WORK / "Showcase_raw.mp4"
    enc_raw = subprocess.Popen(
        [FFMPEG, "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-video_size", f"{W}x{H}", "-r", "60", "-i", "-",
         "-c:v", "libx264", "-threads", "6", "-preset", "veryfast", "-crf", "12", "-pix_fmt", "yuv420p", str(raw_mp4)],
        stdin=subprocess.PIPE,
    )
    t0 = time.time()
    for i in range(n_tot):
        img = st.draw(play, i, fov=FOV)
        enc_raw.stdin.write(img.tobytes())
        if (i + 1) % 300 == 0 or i == n_tot - 1:
            print(f"  GPU rendered {i+1}/{n_tot} ({time.time()-t0:.1f}s)", flush=True)
    enc_raw.stdin.close()
    if enc_raw.wait():
        raise RuntimeError("raw ffmpeg failed")

    # 2. Compose 1.0x FullSet with ColdSteel HUD bar + synced 48kHz audio + save 6 key review stills
    by_key = {}
    for m in tl["marks"]:
        by_key.setdefault(m["key"], []).append(m)
    still_targets = {
        by_key["draw_first"][0]["start"] + 46: "Still_01_DrawFirst_Rack.jpg",
        by_key["idle"][0]["start"] + 25: "Still_02_Idle.jpg",
        by_key["fire_combo"][0]["start"] + 150: "Still_03_Fire_Salvo.jpg",
        by_key["reload_empty"][0]["start"] + 22: "Still_04_ReloadEmpty_Drop.jpg",
        by_key["super_sprint_loop"][0]["start"] + 10: "Still_05_SuperSprint.jpg",
        by_key["inspect"][0]["start"] + 100: "Still_06_Inspect.jpg",
    }

    wav_1x = SHOWCASE / "Sound.wav"
    out_1x = REVIEW_OUT / "Dual1911_MW19_FullSet_1x.mp4"
    enc_1x = subprocess.Popen(
        [FFMPEG, "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-video_size", f"{W}x{H + BAR_H}", "-r", "60", "-i", "-", "-i", str(wav_1x),
         "-c:v", "libx264", "-threads", "6", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "224k", "-movflags", "+faststart", str(out_1x)],
        stdin=subprocess.PIPE,
    )
    cap = cv2.VideoCapture(str(raw_mp4))
    frame_buf = np.empty((H + BAR_H, W, 3), dtype="u1")
    for i in range(n_tot):
        ok, bgr = cap.read()
        if not ok:
            raise RuntimeError(f"read raw frame {i}")
        cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB, dst=frame_buf[:H])
        frame_buf[H:] = draw_footer(tl, i, slow=False)
        enc_1x.stdin.write(frame_buf.tobytes())
        if i in still_targets:
            Image.fromarray(frame_buf).save(REVIEW_OUT / still_targets[i], quality=95)
    cap.release()
    enc_1x.stdin.close()
    if enc_1x.wait():
        raise RuntimeError("1x ffmpeg failed")
    print(f"Encoded 1.0x FullSet: {out_1x} ({out_1x.stat().st_size / 1048576:.2f} MB)")

    # 3. Compose 0.5x SlowMo inspection reel (exact 60 Hz frames played at 30 fps, zero frame synthesis, synced half-speed audio)
    slow_cuts = [
        ("首次拔枪拉套筒", by_key["draw_first"][0]["start"], by_key["draw_first"][0]["end"]),
        ("开火与空仓后锁", by_key["fire_combo"][0]["start"], by_key["fire_combo"][0]["end"]),
        ("双持空仓换弹", by_key["reload_empty"][0]["start"], by_key["reload_empty"][0]["end"]),
        ("冲刺与战术冲刺", by_key["sprint_in"][0]["start"], by_key["super_sprint_out"][0]["end"] - 120),
        ("双持检视与近战", by_key["inspect"][0]["start"], by_key["melee3"][0]["end"]),
    ]
    # Trim sprint slow cut cleanly to sprint_in + 1 loop + super_sprint_in + 1 loop + out (~320f -> 10.6s @ 0.5x)
    slow_cuts[3] = ("战术冲刺进出循环", by_key["super_sprint_in"][0]["start"], by_key["super_sprint_out"][0]["end"])
    slow_cuts[4] = ("双持检视与近战一", by_key["inspect"][0]["start"], by_key["melee"][0]["end"])

    wave_full, sr = sf.read(wav_1x, dtype="float32", always_2d=True)
    pieces = []
    slow_marks = []
    cursor = 0
    for title_s, lo, hi in slow_cuts:
        lo, hi = max(0, int(lo)), min(n_tot, int(hi))
        seg = wave_full[lo * 800 : hi * 800].copy()
        fade = min(600, len(seg) // 4)
        seg[:fade] *= np.linspace(0, 1, fade)[:, None]
        seg[-fade:] *= np.linspace(1, 0, fade)[:, None]
        pieces.append(seg)
        slow_marks.append(dict(title=title_s, slow_t=round(cursor / 30.0, 3), lo=lo, hi=hi))
        cursor += hi - lo
    wav_slow = WORK / "SlowMo_src.wav"
    sf.write(wav_slow, np.vstack(pieces), sr, subtype="PCM_24")

    out_slow = REVIEW_OUT / "Dual1911_MW19_SlowMo_05x.mp4"
    enc_slow = subprocess.Popen(
        [FFMPEG, "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-video_size", f"{W}x{H + BAR_H}", "-r", "30", "-i", "-", "-i", str(wav_slow),
         "-af", "asetrate=24000,aresample=48000",
         "-c:v", "libx264", "-threads", "6", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "224k", "-movflags", "+faststart", str(out_slow)],
        stdin=subprocess.PIPE,
    )
    cap = cv2.VideoCapture(str(raw_mp4))
    for _, lo, hi in slow_cuts:
        cap.set(cv2.CAP_PROP_POS_FRAMES, lo)
        for i in range(lo, hi):
            ok, bgr = cap.read()
            if not ok:
                raise RuntimeError(f"slow read {i}")
            cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB, dst=frame_buf[:H])
            frame_buf[H:] = draw_footer(tl, i, slow=True)
            enc_slow.stdin.write(frame_buf.tobytes())
    cap.release()
    enc_slow.stdin.close()
    if enc_slow.wait():
        raise RuntimeError("slow ffmpeg failed")
    print(f"Encoded 0.5x SlowMo: {out_slow} ({out_slow.stat().st_size / 1048576:.2f} MB, {cursor/30:.1f}s)")

    # Save review metadata for Index.html
    (REVIEW_OUT / "ReviewMeta.json").write_text(
        json.dumps(dict(timeline=tl, slow_marks=slow_marks), indent=2, ensure_ascii=False), encoding="utf8"
    )


if __name__ == "__main__":
    render_all()
