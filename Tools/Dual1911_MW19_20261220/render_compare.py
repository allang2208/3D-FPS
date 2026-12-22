"""Side-by-side synchronous comparison: Left = original MW2019 c_akimbo_m1911.mdl (VVD/VTX + IW arm rig), Right = Nightjar 1911 + V9 retarget."""
from pathlib import Path
import json
import os
import struct
import subprocess
import sys
import time
import numpy as np
import cv2
import imageio_ffmpeg as ff
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial.transform import Rotation as Rot

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK = PROJECT / "Work" / HERE.name
MASTER = WORK / "Master"
SHOWCASE = MASTER / "Showcase"
CLIPS = WORK / "Clips"
REVIEW_OUT = Path(os.environ.get("FPS_WEAPON_REVIEW_ROOT", "F:/FPSGAMEData/ArtReviews/Weapons")) / HERE.name
REVIEW_OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(WORK / "py"))
import moderngl as gl
sys.path.insert(0, str(PROJECT / "Tools/DualPistolFit_20261217"))
from rig import weapon, I, inv, mv, unit, norm
import render as R

from ingest import gma_index, read_member, GMA_MAIN, MDL_PATH, VVD_PATH
from retarget import build_source_clips, src_fk, to_proj_world, cam_from_source, SRC_NAMES, IDSRC, S, C

FFMPEG = ff.get_ffmpeg_exe()
NJ = weapon("N")
NJ.bind = NJ.raw.copy()  # True clean symmetric UE5 V9 open-hand rest mesh (zero closed-grip sculpt offset!)
NJ_NAMES = NJ.names
NJ_ID = NJ.id

HALF_W, HALF_H = 800, 450
BAR_H = 88
FOV = 74.0


def load_source_vvd_vtx():
    """Load real triangle list and inverse-bind matrices of c_akimbo_m1911.mdl directly from GMA in RAM."""
    _, entries, base = gma_index(GMA_MAIN)
    b = read_member(GMA_MAIN, entries, base, MDL_PATH)
    v = read_member(GMA_MAIN, entries, base, MDL_PATH[:-4] + ".dx90.vtx")
    raw = read_member(GMA_MAIN, entries, base, VVD_PATH)

    def I32(buf, p):
        return struct.unpack_from("<i", buf, p)[0]

    def parts(buf, p, stride):
        return [I32(buf, p + 4) + j * stride for j in range(I32(buf, p))]

    nb = I32(b, 156)
    bidx = I32(b, 160)
    inv_bind = np.broadcast_to(np.eye(4), (nb, 4, 4)).copy()
    for j in range(nb):
        inv_bind[j, :3] = np.frombuffer(b, "<f4", 12, bidx + j * 216 + 96).reshape(3, 4)

    nverts = I32(raw, 16)
    voff = I32(raw, 56)
    stride = 48

    def arr(dx, sz, fmt):
        return np.ndarray((nverts, sz), fmt, raw, voff + dx, (stride, np.dtype(fmt).itemsize)).copy()

    wts = arr(0, 3, "<f4")
    b_ids = arr(12, 3, "u1").astype("i")
    cnt = arr(15, 1, "u1")
    wts[np.arange(3)[None, :] >= cnt] = 0.0
    b_ids[wts == 0] = 0
    xyz = arr(16, 3, "<f4")
    nrm = arr(28, 3, "<f4")

    hide_bones = {IDSRC[k] for k in ("j_mag2", "j_mag2_l") if k in IDSRC}
    all_tris = []
    for body, h in zip(parts(b, 232, 16), parts(v, 28, 8)):
        active = 0
        mode = h + I32(v, h + 4) + 8 * active
        lod = mode + I32(v, mode + 4)
        mdl = body + I32(b, body + 12) + active * 148
        for l in range(I32(v, lod)):
            mesh = lod + I32(v, lod + 4) + l * 9
            md = mdl + I32(b, mdl + 76) + l * 116
            first = I32(b, mdl + 84) // 48 + I32(b, md + 12)
            for gx in range(I32(v, mesh)):
                g = mesh + I32(v, mesh + 4) + gx * 25
                vert = np.ndarray((I32(v, g),), "<u2", v, g + I32(v, g + 4) + 4, (9,)).astype("i")
                strip = np.frombuffer(v, "<u2", I32(v, g + 8), g + I32(v, g + 12))
                for z in range(I32(v, g + 16)):
                    st = g + I32(v, g + 20) + z * 27
                    if v[st + 18] & 1:
                        ids = first + vert[strip[I32(v, st + 4) : I32(v, st + 4) + I32(v, st)]]
                        tri_ids = ids.reshape(-1, 3)
                        # Skip triangles bound to hidden j_mag2 / j_mag2_l
                        keep = ~np.isin(b_ids[tri_ids[:, 0], 0], list(hide_bones))
                        if keep.any():
                            all_tris.append(tri_ids[keep])
    tris = np.vstack(all_tris).astype("i4")
    print(f"Loaded source c_akimbo_m1911 VVD/VTX: {nverts} verts, {len(tris)} tris")
    return xyz, nrm, wts, b_ids, inv_bind, tris


def build_cylinder_mesh(segs=10):
    """Unit cylinder from z=0 to z=1, radius=1 for shaded source IW arm/finger bone rendering."""
    verts, norms, tris = [], [], []
    for k, z in enumerate((0.0, 1.0)):
        for i in range(segs):
            a = 2 * np.pi * i / segs
            c, s = np.cos(a), np.sin(a)
            verts.append([c, s, z])
            norms.append([c, s, 0.0])
    for i in range(segs):
        j = (i + 1) % segs
        tris.append([i, j, segs + j])
        tris.append([i, segs + j, segs + i])
    return np.array(verts, "f4"), np.array(norms, "f4"), np.array(tris, "i4")


# Source arm & finger pairs for clean anatomical shaded reference overlay on left side
SRC_LIMB_PAIRS = []
for _side in ("ri", "le"):
    SRC_LIMB_PAIRS += [
        (f"j_shoulder_{_side}", f"j_elbow_{_side}", 3.9),
        (f"j_elbow_{_side}", f"j_wrist_{_side}", 3.1),
    ]
    for _dig, _r1, _r2, _r3 in [
        ("thumb", 1.15, 0.98, 0.82),
        ("index", 0.92, 0.78, 0.65),
        ("mid", 0.94, 0.80, 0.66),
        ("ring", 0.88, 0.74, 0.62),
        ("pinky", 0.78, 0.66, 0.55),
    ]:
        if _dig != "thumb":
            SRC_LIMB_PAIRS.append((f"j_wrist_{_side}", f"j_{_dig}_{_side}_1", 1.35))
        else:
            SRC_LIMB_PAIRS.append((f"j_wrist_{_side}", f"j_thumb_{_side}_1", 1.65))
        SRC_LIMB_PAIRS.append((f"j_{_dig}_{_side}_1", f"j_{_dig}_{_side}_2", _r1))
        SRC_LIMB_PAIRS.append((f"j_{_dig}_{_side}_2", f"j_{_dig}_{_side}_3", _r2))
SRC_LIMB_IDS = [(IDSRC[a], IDSRC[b], rad) for a, b, rad in SRC_LIMB_PAIRS if a in IDSRC and b in IDSRC]


class SourcePreviewStage:
    """Clean GPU studio clay+gunmetal renderer for original c_akimbo_m1911.mdl + source IW arms."""
    def __init__(self, W, H):
        self.W, self.H = W, H
        self.ctx = R.ctx
        self.vs = """#version 430
        in vec3 pos; in vec3 no;
        uniform mat4 vp; uniform mat4 m;
        out vec3 P; out vec3 N;
        void main(){
            vec4 p = m * vec4(pos, 1.0);
            P = p.xyz; N = mat3(m) * no;
            gl_Position = vp * p;
        }"""
        self.fs = """#version 430
        in vec3 P; in vec3 N;
        uniform vec3 eye; uniform vec3 baseCol; uniform float metal;
        out vec4 frag;
        void main(){
            vec3 n = normalize(N);
            vec3 v = normalize(eye - P);
            if (dot(n, v) < 0.0) n = -n;
            vec3 l1 = normalize(vec3(-0.65, -0.65, 1.0));
            vec3 l2 = normalize(vec3(0.45, 0.80, 0.65));
            float d1 = clamp(dot(n, l1) * 0.7 + 0.3, 0.0, 1.0);
            float d2 = clamp(dot(n, l2), 0.0, 1.0);
            vec3 h1 = normalize(l1 + v);
            float sp = pow(clamp(dot(n, h1), 0.0, 1.0), mix(18.0, 48.0, metal)) * mix(0.18, 0.75, metal);
            float rim = pow(1.0 - clamp(dot(n, v), 0.0, 1.0), 3.0) * 0.25;
            vec3 col = baseCol * (0.24 + 0.82 * d1 + 0.32 * d2 * vec3(0.82, 0.90, 1.0)) + vec3(sp + rim);
            col = col / (col + vec3(0.85));
            frag = vec4(pow(max(col, vec3(0.0)), vec3(0.4545)), 1.0);
        }"""
        self.prog = self.ctx.program(vertex_shader=self.vs, fragment_shader=self.fs)
        self.fbo = self.ctx.simple_framebuffer((W, H), components=4)

        self.xyz, self.nrm, self.wts, self.bids, self.inv_bind, self.tris = load_source_vvd_vtx()
        self.vbo = self.ctx.buffer(reserve=len(self.xyz) * 24)
        self.ibo = self.ctx.buffer(self.tris.tobytes())
        self.vao = self.ctx.vertex_array(self.prog, [(self.vbo, "3f 3f", "pos", "no")], index_buffer=self.ibo)

        cv, cn, ct = build_cylinder_mesh(10)
        cbuf = np.hstack([cv, cn]).astype("f4")
        self.cyl_vbo = self.ctx.buffer(cbuf.tobytes())
        self.cyl_ibo = self.ctx.buffer(ct.tobytes())
        self.cyl_vao = self.ctx.vertex_array(self.prog, [(self.cyl_vbo, "3f 3f", "pos", "no")], index_buffer=self.cyl_ibo)

        # Projection matrix identical to R.Stage
        near, far = 2.4, 220.0
        fy = 4.0 / (3.0 * np.tan(np.radians(FOV / 2.0)))
        self.proj = np.array([
            [fy * 9.0 / 16.0, 0, 0, 0],
            [0, fy, 0, 0],
            [0, 0, -(far + near) / (far - near), -2 * far * near / (far - near)],
            [0, 0, -1, 0],
        ], dtype="d")

    def draw(self, w_src_raw, w_proj, cam):
        # Skin VVD vertices with exact source bone matrices, then transform by C * S into project coords!
        pal = w_src_raw @ self.inv_bind  # (nb, 4, 4) in source inches
        skin = (pal[self.bids[:, 0]] * self.wts[:, 0, None, None]
                + pal[self.bids[:, 1]] * self.wts[:, 1, None, None]
                + pal[self.bids[:, 2]] * self.wts[:, 2, None, None])
        p_src = np.einsum("nij,nj->ni", skin[:, :3, :3], self.xyz) + skin[:, :3, 3]
        n_src = np.einsum("nij,nj->ni", skin[:, :3, :3], self.nrm)
        p_proj = (p_src @ C.T) * S
        n_proj = n_src @ C.T
        buf = np.hstack([p_proj, n_proj]).astype("f4")
        self.vbo.write(buf.tobytes())

        self.fbo.use()
        self.fbo.clear(0.06, 0.08, 0.11, 1.0)
        vp = self.proj @ inv(cam)
        R.write(self.prog["vp"], vp)
        self.prog["eye"].value = tuple(cam[:3, 3])

        # Draw shaded source MW19 1911 pistols (gunmetal)
        R.write(self.prog["m"], I)
        self.prog["baseCol"].value = (0.34, 0.37, 0.42)
        self.prog["metal"].value = 0.78
        self.vao.render()

        # Draw source IW skeleton arms & fingers (warm clay reference)
        self.prog["baseCol"].value = (0.68, 0.54, 0.45)
        self.prog["metal"].value = 0.05
        for ia, ib, rad in SRC_LIMB_IDS:
            pa = w_proj[ia, :3, 3]
            pb = w_proj[ib, :3, 3]
            vec = pb - pa
            L = float(np.linalg.norm(vec))
            if L < 0.05:
                continue
            z = vec / L
            ref = np.array([0.0, 0.0, 1.0]) if abs(z[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
            x = np.cross(ref, z); x /= np.linalg.norm(x)
            y = np.cross(z, x)
            m = np.eye(4)
            m[:3, 0] = x * rad
            m[:3, 1] = y * rad
            m[:3, 2] = vec
            m[:3, 3] = pa
            R.write(self.prog["m"], m)
            self.cyl_vao.render()

        img = np.frombuffer(self.fbo.read(components=3), np.uint8).reshape(self.H, self.W, 3)[::-1].copy()
        return img


def render_side_by_side():
    src_clips = build_source_clips()
    st_src = SourcePreviewStage(HALF_W, HALF_H)
    st_dst = R.Stage(HALF_W, HALF_H, 1.25)

    # Select 7 core actions covering the entire dual-1911 set for exact 1:1 original vs retarget comparison
    compare_list = [
        ("draw_first", "首次拔枪 · 双枪交错上膛", "DRAW FIRST (1.83s)"),
        ("fire_right", "右手开火 · 套筒与食指", "FIRE RIGHT (0.62s)"),
        ("fire_left", "左手开火 · 套筒与食指", "FIRE LEFT (0.62s)"),
        ("reload_empty", "双持空仓换弹 · 甩匣与复进", "EMPTY RELOAD (3.30s)"),
        ("reload", "双持战术换弹", "TACTICAL RELOAD (2.77s)"),
        ("super_sprint_loop", "战术冲刺循环", "SUPER SPRINT (1.97s)"),
        ("inspect", "双持检视 · 翻面细节", "INSPECT (4.67s)"),
        ("melee", "双持近战挥击", "MELEE 1 (1.30s)"),
    ]

    # Build synced audio directly from Showcase audio or source events per clip
    tl = json.loads((MASTER / "Timeline.json").read_text(encoding="utf8"))
    wave_all, sr = sf.read(SHOWCASE / "Sound.wav", dtype="float32", always_2d=True)
    by_key = {}
    for m in tl["marks"]:
        by_key.setdefault(m["key"], []).append(m)

    audio_segs = []
    frame_items = []
    for ckey, zh, en in compare_list:
        sc = src_clips[ckey]
        w_raw = src_fk(sc["p"], sc["r"])
        w_proj = to_proj_world(w_raw)
        cam_src = cam_from_source(w_proj)
        d = dict(np.load(CLIPS / f"{ckey}.npz"))
        n = len(d["r"])
        frame_items.append((ckey, zh, en, w_raw, w_proj, cam_src, d, n))

        # Slice matching audio from Showcase (for fire_right/fire_left use shot 0 / shot 1 in fire_combo!)
        if ckey == "fire_right":
            a0 = by_key["fire_combo"][0]["start"] + 12
        elif ckey == "fire_left":
            a0 = by_key["fire_combo"][0]["start"] + 46
        else:
            a0 = by_key[ckey][0]["start"]
        seg = np.zeros((n * 800, 2), dtype="float32")
        avail = min(len(seg), max(0, len(wave_all) - a0 * 800))
        if avail > 0:
            seg[:avail] = wave_all[a0 * 800 : a0 * 800 + avail]
        audio_segs.append(seg)

    cmp_wav = WORK / "Compare.wav"
    sf.write(cmp_wav, np.vstack(audio_segs), sr, subtype="PCM_24")

    f_heavy = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 24)
    f_mini = ImageFont.truetype("C:/Windows/Fonts/bahnschrift.ttf", 17)
    f_lbl = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 18)

    out_cmp = REVIEW_OUT / "Dual1911_MW19_SideBySide_Compare.mp4"
    enc = subprocess.Popen(
        [FFMPEG, "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-video_size", f"{HALF_W * 2}x{HALF_H + BAR_H}", "-r", "60", "-i", "-", "-i", str(cmp_wav),
         "-c:v", "libx264", "-threads", "6", "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "224k", "-movflags", "+faststart", str(out_cmp)],
        stdin=subprocess.PIPE,
    )

    from quick_sheet import Dual1911Playback

    tot_frames = sum(x[-1] for x in frame_items)
    cur_f = 0
    t0 = time.time()
    still_saved = False

    for ckey, zh, en, w_raw, w_proj, cam_src, d, n in frame_items:
        emp_r = np.ones(n, bool) if ckey == "reload_empty" else np.zeros(n, bool)
        emp_l = np.ones(n, bool) if ckey == "reload_empty" else np.zeros(n, bool)
        if ckey == "reload_empty":
            emp_r[112:] = False
            emp_l[116:] = False
        shots = [dict(frame=1, side="r" if ckey == "fire_right" else "l", last=False)] if ckey in ("fire_right", "fire_left") else []
        play = Dual1911Playback(d["r"], d["l"], d["cam"], d["vis_r"], d["vis_l"], emp_r, emp_l, shots)

        for i in range(n):
            left_img = st_src.draw(w_raw[i], w_proj[i], cam_src[i])
            right_img = st_dst.draw(play, i, fov=FOV)

            # Top badges on each viewport
            cv2.rectangle(left_img, (0, 0), (355, 32), (13, 21, 31), -1)
            cv2.putText(left_img, "SOURCE: MW2019 c_akimbo_m1911.mdl", (10, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.54, (242, 179, 111), 1, cv2.LINE_AA)
            cv2.rectangle(right_img, (0, 0), (370, 32), (13, 21, 31), -1)
            cv2.putText(right_img, "TARGET: Nightjar 1911 + V9 (R6 Retarget)", (10, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.54, (107, 216, 204), 1, cv2.LINE_AA)

            frame_top = np.hstack([left_img, right_img])
            # Center 2px divider line
            frame_top[:, HALF_W - 1 : HALF_W + 1] = (55, 72, 90)

            bar = Image.new("RGB", (HALF_W * 2, BAR_H), "#0d151f")
            dr = ImageDraw.Draw(bar)
            dr.line([(0, 0), (HALF_W * 2, 0)], fill="#2b3a4b", width=2)
            dr.text((34, 14), zh, fill="#f3f6f7", font=f_heavy)
            dr.text((36, 48), f"{en}  ·  SAME SOURCE CLOCK / FOV 74 / 60FPS", fill="#9caebb", font=f_mini)
            dr.text((1566, 20), f"Clip {i:03d}/{n:03d}  ({i/60:.2f}s)", fill="#dbe3ea", font=f_mini, anchor="ra")
            dr.text((1566, 48), "左：原版离线网格+IW骨  |  右：项目 1911+V9 重定向", fill="#a9c6df", font=f_lbl, anchor="ra")

            full = np.vstack([frame_top, np.array(bar)])
            enc.stdin.write(full.tobytes())
            if not still_saved and ckey == "draw_first" and i == 46:
                Image.fromarray(full).save(REVIEW_OUT / "Still_00_Compare_Rack.jpg", quality=95)
                still_saved = True
            if ckey == "inspect" and i == 100:
                Image.fromarray(full).save(REVIEW_OUT / "Still_00_Compare_Inspect.jpg", quality=95)
            cur_f += 1
        print(f"  Compare clip {ckey:18s} done ({cur_f}/{tot_frames}, {time.time()-t0:.1f}s)", flush=True)

    enc.stdin.close()
    if enc.wait():
        raise RuntimeError("compare ffmpeg failed")
    print(f"Encoded SideBySide Compare: {out_cmp} ({out_cmp.stat().st_size / 1048576:.2f} MB, {tot_frames/60:.2f}s)")


if __name__ == "__main__":
    render_side_by_side()
