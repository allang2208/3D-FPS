"""Render V8 vs V9 side-by-side 1P Blender Workbench GIFs (1x real-time + 0.25x slow-mo)
and key-frame filmstrips for M4A1 & HK416 Empty Reloads (f104..f162).

Outputs to F:/FPSGAMEData/ArtReviews/M4HK416ReloadFix_20261214/V9_FastSlapExtendedRock/
"""
import gzip
import json
import math
import sys
from pathlib import Path
import numpy as np

DIAG = Path(r"F:\FPSGAMEData\ArtProduction\M4HK416ReloadFix_20261214\Diag")
MESH_DIR = DIAG / "Meshes"
SRC_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M4HK416ReloadFix_20261214")
V8_DIR = SRC_DIR / "AuthoredTracks240Hz_V8"
V9_DIR = SRC_DIR / "AuthoredTracks240Hz_V9"
OUT_DIR = Path(r"F:\FPSGAMEData\ArtReviews\M4HK416ReloadFix_20261214\V9_FastSlapExtendedRock")
FRAMES_DIR = OUT_DIR / "frames"
HIER = json.loads((DIAG / "hierarchies.json").read_text(encoding="utf-8"))

FRAMES_60 = list(range(106, 163, 1))  # 57 frames @ 60fps: pre-slap -> blistering f116 slap -> 0.52s rock -> idle


def q_to_mat(q):
    x, y, z, w = q
    n = math.sqrt(x * x + y * y + z * z + w * w)
    if n < 1e-12:
        return np.eye(3)
    x, y, z, w = x / n, y / n, z / n, w / n
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w),     2 * (x * z + y * w)],
        [2 * (x * y + z * w),     1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w),     2 * (y * z + x * w),     1 - 2 * (x * x + y * y)],
    ], float)


def pack10_to_mat(p):
    M = np.eye(4)
    M[:3, :3] = q_to_mat(p[3:7]) * np.asarray(p[7:10], float)[None, :]
    M[:3, 3] = p[:3]
    return M


def fk_frame(loc, parents):
    B = len(loc)
    W = np.zeros((B, 4, 4))
    for b in range(B):
        L = pack10_to_mat(loc[b])
        p = parents[b]
        W[b] = L if p < 0 else W[p] @ L
    return W


def render_blender():
    import bpy
    from mathutils import Vector

    FRAMES_DIR.mkdir(parents=True, exist_ok=True)

    def load_sk(sk_file):
        sk = json.loads((MESH_DIR / sk_file).read_text(encoding="utf-8"))
        pts = np.asarray(sk["positions"], float)
        tris = np.asarray(sk["triangles"], int)
        tm = np.asarray(sk["tri_mats"], int)
        rest_w = np.array([pack10_to_mat(x) for x in sk["rest_world"]], float)
        inv_rest = np.array([np.linalg.inv(m) for m in rest_w], float)
        n_v = len(pts)
        wb = np.zeros((n_v, 4), np.int32)
        wv = np.zeros((n_v, 4), np.float32)
        for vi, ws in enumerate(sk["weights"]):
            if not ws:
                continue
            tot = sum(w[1] for w in ws[:4])
            for j, (bi, w) in enumerate(ws[:4]):
                wb[vi, j] = bi
                wv[vi, j] = w / max(1e-8, tot)
        slots = sk["slots"]
        mag_sids = {i for i, s in enumerate(slots) if "magazine" in s.lower()}
        hand_sids = {i for i, s in enumerate(slots) if ("manny" in s.lower() or "skin" in s.lower())}
        mag_mask = np.isin(tm, list(mag_sids))
        hand_mask = np.isin(tm, list(hand_sids))
        return {
            "pts": pts, "inv_rest": inv_rest, "wb": wb, "wv": wv,
            "hand_tris": tris[hand_mask], "mag_tris": tris[mag_mask], "gun_tris": tris[~(mag_mask | hand_mask)],
        }

    def skin_verts(skd, W):
        D = np.einsum("bij,bjk->bik", W, skd["inv_rest"])
        out = np.zeros_like(skd["pts"])
        for j in range(4):
            Dj = D[skd["wb"][:, j]]
            out += skd["wv"][:, j:j + 1] * (np.einsum("nij,nj->ni", Dj[:, :3, :3], skd["pts"]) + Dj[:, :3, 3])
        return out

    def setup_scene(res_x=440, res_y=300):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        scene.render.engine = "BLENDER_WORKBENCH"
        scene.display.shading.light = "STUDIO"
        scene.display.shading.studio_light = "studio.sl"
        scene.display.shading.color_type = "MATERIAL"
        scene.display.shading.show_cavity = True
        scene.display.shading.cavity_ridge_factor = 0.7
        scene.display.shading.cavity_valley_factor = 0.7
        scene.render.resolution_x = res_x
        scene.render.resolution_y = res_y
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"
        world = bpy.data.worlds.new("W")
        scene.world = world
        world.color = (0.18, 0.20, 0.24)
        cam_data = bpy.data.cameras.new("Cam")
        cam_obj = bpy.data.objects.new("Cam", cam_data)
        scene.collection.objects.link(cam_obj)
        scene.camera = cam_obj
        return scene, cam_obj

    def make_mat(name, rgba, rough=0.45, metal=0.1):
        m = bpy.data.materials.new(name)
        m.diffuse_color = rgba
        m.roughness = rough
        m.metallic = metal
        return m

    def add_mesh_bl(name, verts_ue, tris_ue, mat):
        v_bl = verts_ue.copy().astype(np.float32)
        v_bl[:, 1] = -v_bl[:, 1]
        t_bl = np.asarray(tris_ue, np.int32)[:, [0, 2, 1]]
        me = bpy.data.meshes.new(name)
        me.vertices.add(len(v_bl))
        me.vertices.foreach_set("co", v_bl.ravel())
        n_t = len(t_bl)
        me.loops.add(n_t * 3)
        me.loops.foreach_set("vertex_index", t_bl.ravel())
        me.polygons.add(n_t)
        me.polygons.foreach_set("loop_start", np.arange(0, n_t * 3, 3, dtype=np.int32))
        me.polygons.foreach_set("loop_total", np.full(n_t, 3, dtype=np.int32))
        me.polygons.foreach_set("use_smooth", np.ones(n_t, dtype=bool))
        me.update()
        obj = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(obj)
        obj.data.materials.append(mat)
        return obj

    def render_seq(subdir, gz_path, hkey, skd):
        h = HIER[hkey]
        d = json.load(gzip.open(gz_path, "rt", encoding="utf-8"))
        arr = np.asarray(d["local"], float)
        fps = float(d["fps"])
        scene, cam = setup_scene(440, 300)
        m_hand = make_mat("Hand", (0.78, 0.62, 0.52, 1.0), rough=0.52, metal=0.0)
        m_mag = make_mat("Mag", (0.86, 0.68, 0.22, 1.0), rough=0.35, metal=0.25)
        m_gun = make_mat("Gun", (0.20, 0.21, 0.23, 1.0), rough=0.35, metal=0.75)
        eye = Vector((3.0, -18.0, 10.0))
        tgt = Vector((-2.0, 24.0, -7.0))
        cam.location = eye
        cam.rotation_euler = (tgt - eye).normalized().to_track_quat("-Z", "Y").to_euler()
        cam.data.sensor_fit = "VERTICAL"
        cam.data.angle_y = math.radians(48.0)
        cam.data.clip_start = 0.5
        cam.data.clip_end = 2000.0
        out_d = FRAMES_DIR / subdir
        out_d.mkdir(parents=True, exist_ok=True)
        for f60 in FRAMES_60:
            k = min(len(arr) - 1, int(round(f60 / 60.0 * fps)))
            W = fk_frame(arr[k], h["parents"])
            posed = skin_verts(skd, W)
            for obj in list(bpy.data.objects):
                if obj.type == "MESH":
                    bpy.data.objects.remove(obj, do_unlink=True)
            add_mesh_bl("Hand", posed, skd["hand_tris"], m_hand)
            add_mesh_bl("Mag", posed, skd["mag_tris"], m_mag)
            add_mesh_bl("Gun", posed, skd["gun_tris"], m_gun)
            scene.render.filepath = str(out_d / f"f{f60:03d}.png")
            bpy.ops.render.render(write_still=True)
        print(f"RENDERED_SEQ: {subdir} ({len(FRAMES_60)} frames)", flush=True)

    sk_m4 = load_sk("SK_M4_V9.json")
    sk_hk = load_sk("SK_HK416_V9.json")
    render_seq("V8_M4", V8_DIR / "m4_base_reload_empty.json.gz", "M4", sk_m4)
    render_seq("V9_M4", V9_DIR / "m4_base_reload_empty.json.gz", "M4", sk_m4)
    render_seq("V8_HK", V8_DIR / "hk416_base_reload_empty.json.gz", "HK416", sk_hk)
    render_seq("V9_HK", V9_DIR / "hk416_base_reload_empty.json.gz", "HK416", sk_hk)
    print("RENDER_V8_VS_V9_BLENDER_DONE", flush=True)


def compose():
    from PIL import Image, ImageDraw, ImageFont

    def font(sz):
        for fp in (r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\msyhbd.ttc"):
            if Path(fp).exists():
                return ImageFont.truetype(fp, sz)
        return ImageFont.load_default()

    f14 = font(14)

    def make_gifs(da, db, la, lb, prefix):
        W, H, BAR = 440, 300, 28
        imgs = []
        for f in FRAMES_60:
            ia = Image.open(FRAMES_DIR / da / f"f{f:03d}.png").convert("RGB")
            ib = Image.open(FRAMES_DIR / db / f"f{f:03d}.png").convert("RGB")
            fr = Image.new("RGB", (2 * W + 6, H + BAR), (18, 22, 28))
            dr = ImageDraw.Draw(fr)
            hi_a = (f == 120)
            hi_b = (f == 116)
            dr.rectangle([0, 0, W, BAR], fill=(130, 38, 38) if hi_a else (42, 46, 58))
            dr.text((10, 6), f"{la} f{f:03d}" + (" [HIT]" if hi_a else ""), fill=(255, 240, 175) if hi_a else (225, 230, 242), font=f14)
            dr.rectangle([W + 6, 0, 2 * W + 6, BAR], fill=(150, 34, 34) if hi_b else (24, 64, 42))
            dr.text((W + 16, 6), f"{lb} f{f:03d}" + (" [HIT!]" if hi_b else ""), fill=(255, 240, 175) if hi_b else (170, 255, 200), font=f14)
            fr.paste(ia, (0, BAR))
            fr.paste(ib, (W + 6, BAR))
            imgs.append(fr)
        # 1x real-time @ 60fps (~17ms -> 20ms GIF tick; step=2 for clean 30fps = 33ms/frame!), plus 0.25x slow-mo (67ms @ 60fps!)
        imgs_30 = imgs[::2]
        g1 = OUT_DIR / f"{prefix}_realtime.gif"
        gs = OUT_DIR / f"{prefix}_slowmo.gif"
        imgs_30[0].save(g1, save_all=True, append_images=imgs_30[1:], duration=33, loop=0)
        imgs[0].save(gs, save_all=True, append_images=imgs[1:], duration=67, loop=0)
        print(f"SAVED_GIFS: {g1.name} & {gs.name}")

    def make_sheet(da, db, la, lb, out_name):
        # 18 key frames spanning pre-slap -> f116 V9 hit -> extended rock f118..f142 -> idle f162
        keys = [110, 113, 115, 116, 117, 118, 120, 122, 125, 128, 132, 136, 140, 144, 148, 152, 156, 162]
        cols, W, H, BAR = 6, 300, 205, 22
        rows = (len(keys) // cols) * 2
        sheet = Image.new("RGB", (cols * W, rows * (H + BAR)), (14, 16, 20))
        dr = ImageDraw.Draw(sheet)
        for bi in range(len(keys) // cols):
            chunk = keys[bi * cols : (bi + 1) * cols]
            for r_off, (dn, lb_txt, hit_f, bg_norm, fg_norm) in enumerate([
                (da, la, 120, (42, 46, 58), (225, 230, 242)),
                (db, lb, 116, (24, 64, 42), (170, 255, 200)),
            ]):
                row = bi * 2 + r_off
                y0 = row * (H + BAR)
                for c, f in enumerate(chunk):
                    x0 = c * W
                    im = Image.open(FRAMES_DIR / dn / f"f{f:03d}.png").convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
                    hi = (f == hit_f)
                    dr.rectangle([x0, y0, x0 + W - 1, y0 + BAR - 1], fill=(145, 36, 36) if hi else bg_norm)
                    dr.text((x0 + 6, y0 + 4), f"{lb_txt} f{f:03d}" + (" [HIT]" if hi else ""), fill=(255, 240, 175) if hi else fg_norm, font=f14)
                    sheet.paste(im, (x0, y0 + BAR))
        out_p = OUT_DIR / out_name
        sheet.save(out_p)
        print(f"SAVED_SHEET: {out_p}")

    make_gifs("V8_M4", "V9_M4", "V8 M4 (5f slap, 0.26s)", "V9 M4 (3.2f slap, 0.52s rock)", "M4_EmptySlap_V8_vs_V9")
    make_gifs("V8_HK", "V9_HK", "V8 HK416 (5f slap, 0.26s)", "V9 HK416 (3.2f slap, 0.52s rock)", "HK416_EmptySlap_V8_vs_V9")
    make_sheet("V8_M4", "V9_M4", "V8 M4", "V9 M4", "V8_vs_V9_M4_EmptySlap_KeyStrip.png")
    make_sheet("V8_HK", "V9_HK", "V8 HK416", "V9 HK416", "V8_vs_V9_HK416_EmptySlap_KeyStrip.png")
    print("COMPOSE_V8_VS_V9_DONE")


if __name__ == "__main__":
    if "--compose" in sys.argv:
        compose()
    else:
        render_blender()
