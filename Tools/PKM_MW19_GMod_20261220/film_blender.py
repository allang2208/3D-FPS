"""Single-session Blender 5.1 EEVEE GPU frame renderer for PKM MW19 R1 Review.
Renders:
1) All 25 clips at 30 fps (1152x648, 12 EEVEE samples) into Work/PKM_MW19_GMod_20261220/_frames_1x/
2) True 60 Hz slow-motion highlights into Work/PKM_MW19_GMod_20261220/_frames_slow/
3) High-res Hero, Closeups (6), Reload Showcase (9), and Keyframes Audit (12) PNG panels (24 samples)."""
from pathlib import Path
import sys, json, time
import bpy
import numpy as np

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name
OUT = WORK / 'Animation'
CLIPS_DIR = OUT / 'Poses'

F1X_DIR = WORK / '_frames_1x'
FSL_DIR = WORK / '_frames_slow'
FST_DIR = WORK / '_frames_stills'
for d in (F1X_DIR, FSL_DIR, FST_DIR):
    d.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(TOOL))
import blender_stage as BS

RATE = 30
W, H = 1152, 648

SLOW_PICKS = [
    ('draw_first',        0.50, 78.0),
    ('draw',              0.50, 78.0),
    ('holster',           0.50, 78.0),
    ('fire',              0.25, 78.0),
    ('reload_fast',       0.50, 80.0),
    ('reload_fast_empty', 0.50, 80.0),
    ('inspect',           0.50, 82.0),
    ('super_sprint_in',   0.50, 82.0),
    ('super_sprint_loop', 0.50, 82.0),
    ('super_sprint_out',  0.50, 82.0),
    ('melee',             0.50, 80.0),
]


def deform_batch(dst_arr, ref_v, wts, bind_inv):
    """Pure numpy LBS skinning inside Blender Python 3.13 (0.4 ms/frame)."""
    skin = dst_arr @ bind_inv
    N = len(dst_arr)
    y = np.empty((N, len(ref_v), 3), dtype=np.float32)
    for f in range(N):
        mix = (wts @ skin[f, :, :3, :].reshape(-1, 12)).reshape(-1, 3, 4)
        y[f] = np.einsum('nij,nj->ni', mix[:, :, :3], ref_v) + mix[:, :, 3]
    return y


def clip_fov(k, sec_num):
    if k in ('aim_idle', 'fire_ads'):
        return 62.0
    if k in ('inspect', 'super_sprint_in', 'super_sprint_loop', 'super_sprint_out'):
        return 82.0
    if k.startswith('reload') or sec_num >= 3:
        return 80.0
    return 78.0


def main():
    t0 = time.time()
    lib = json.loads((OUT / 'Library.json').read_text(encoding='utf8'))
    bind_npz = np.load(OUT / 'Bind.npz')
    ref_v = bind_npz['vertices'].astype('d')
    wts = bind_npz['weights'].astype('d')
    bind_inv = np.linalg.inv(bind_npz['bind'].astype('d'))
    mscale = float(lib['calibration']['model_scale'])
    rows = {r['name']: r for r in lib['library']}
    groups = lib['groups']

    ctx = BS.build_pkm_scene(res_x=W, res_y=H, samples=12, model_scale=mscale)
    sc = ctx['scene']
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.image_settings.quality = 94

    # ------------------------------------------------------------------
    # 1. Render all 25 clips at 30 fps (1x review videos)
    # ------------------------------------------------------------------
    total_1x = 0
    for sec_num, (sec_key, items) in enumerate(groups.items(), 1):
        for k in items:
            r = rows[k]
            npz = np.load(CLIPS_DIR / f'{k}.npz')
            bones_arr = npz['bones'].astype('d')
            actors_arr = npz['actors'].astype('d')
            vis_arr = npz['vis_parts']
            dur = r['duration']
            fov = clip_fov(k, sec_num)
            count = max(2, round(dur * RATE))
            ids = np.minimum(len(bones_arr) - 1, np.round(np.linspace(0, len(bones_arr) - 1, count)).astype(int))
            pts = deform_batch(bones_arr[ids], ref_v, wts, bind_inv)
            for j, idx in enumerate(ids):
                BS.apply_frame(ctx, pts[j], actors_arr[idx], fov=fov, vis_flags=vis_arr[idx])
                sc.render.filepath = str(F1X_DIR / f'{k}_{j:04d}.jpg')
                bpy.ops.render.render(write_still=True)
                total_1x += 1
            print(f'1X {sec_key} {k:20s} frames={count:3d} elapsed={time.time()-t0:6.1f}s', flush=True)

    # ------------------------------------------------------------------
    # 2. Render true 60 Hz slow-motion highlights (PKM_Quarter.mp4)
    # ------------------------------------------------------------------
    total_sl = 0
    for k, spd, fov in SLOW_PICKS:
        r = rows[k]
        npz = np.load(CLIPS_DIR / f'{k}.npz')
        bones_arr = npz['bones'].astype('d')
        actors_arr = npz['actors'].astype('d')
        vis_arr = npz['vis_parts']
        count = max(2, round(r['duration'] / spd * RATE))
        ids = np.minimum(len(bones_arr) - 1, np.round(np.linspace(0, len(bones_arr) - 1, count)).astype(int))
        pts = deform_batch(bones_arr[ids], ref_v, wts, bind_inv)
        for j, idx in enumerate(ids):
            BS.apply_frame(ctx, pts[j], actors_arr[idx], fov=fov, vis_flags=vis_arr[idx])
            sc.render.filepath = str(FSL_DIR / f'{k}_{j:04d}.jpg')
            bpy.ops.render.render(write_still=True)
            total_sl += 1
        print(f'SLOW {k:20s} {spd}x frames={count:3d} elapsed={time.time()-t0:6.1f}s', flush=True)

    # ------------------------------------------------------------------
    # 3. High-res audit stills (samples=24, PNG)
    # ------------------------------------------------------------------
    if hasattr(sc.eevee, 'taa_render_samples'):
        sc.eevee.taa_render_samples = 24
    sc.render.image_settings.file_format = 'PNG'

    def load_frame(ck, t_sec):
        npz = np.load(CLIPS_DIR / f'{ck}.npz')
        b = npz['bones'].astype('d'); a = npz['actors'].astype('d'); v = npz['vis_parts']
        idx = int(np.clip(round(t_sec * 60.0), 0, len(b) - 1))
        pt = deform_batch(b[idx:idx + 1], ref_v, wts, bind_inv)[0]
        return pt, a[idx], v[idx]

    # 3A. Hero still (1280x720)
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 720
    pt0, a0, v0 = load_frame('idle', 0.0)
    BS.apply_frame(ctx, pt0, a0, fov=78.0, vis_flags=v0)
    sc.render.filepath = str(FST_DIR / 'PKM_Hero.png')
    bpy.ops.render.render(write_still=True)

    # 3B. Closeups (6 panels @ 640x360)
    sc.render.resolution_x = 640
    sc.render.resolution_y = 360
    body0 = a0[0]
    def g_pt(v):
        return (body0 @ np.append(np.array(v, dtype='d') * mscale, 1.0))[:3]

    pt_ads, a_ads, v_ads = load_frame('aim_idle', 0.0)
    pt_ss, a_ss, v_ss = load_frame('super_sprint_loop', 21.0 / 60.0)  # peak left-arm swing!

    closeups = [
        ('close_00', pt0,    a0,    78.0, None,                                                          v0),
        ('close_01', pt_ads, a_ads, 62.0, None,                                                          v_ads),
        ('close_02', pt0,    a0,    42.0, BS.look_at_cam(g_pt([15.5, -4.0, -2.5]), g_pt([0.0, 0.8, -2.0])), v0),
        ('close_03', pt0,    a0,    42.0, BS.look_at_cam(g_pt([-15.5, -3.0, -2.2]), g_pt([0.0, 0.2, -2.2])), v0),
        ('close_04', pt0,    a0,    42.0, BS.look_at_cam(g_pt([-16.5, 29.0, 2.5]), g_pt([0.0, 38.0, 4.5])), v0),
        ('close_05', pt0,    a0,    42.0, BS.look_at_cam(g_pt([16.0, 31.0, 2.5]), g_pt([0.0, 38.5, 4.5])), v0),
    ]
    for fn, pt, act, fov, cc, vis in closeups:
        BS.apply_frame(ctx, pt, act, fov=fov, custom_cam=cc, vis_flags=vis)
        sc.render.filepath = str(FST_DIR / f'{fn}.png')
        bpy.ops.render.render(write_still=True)

    # 3C. Reload Showcase 3x3 (9 chronological steps across standard reload!)
    rel_times = [0.95, 2.45, 3.55, 4.15, 4.95, 5.75, 6.10, 6.95, 7.65]
    for i, ts in enumerate(rel_times):
        pt, act, vis = load_frame('reload', ts)
        BS.apply_frame(ctx, pt, act, fov=80.0, vis_flags=vis)
        sc.render.filepath = str(FST_DIR / f'rel_{i:02d}.png')
        bpy.ops.render.render(write_still=True)

    # 3D. Keyframes Audit 3x4 (12 key states across all 4 chapters)
    kf_specs = [
        ('draw_first',        0.35, 78.0),
        ('fire',              0.03, 78.0),
        ('fire_ads',          0.03, 62.0),
        ('inspect',           2.50, 82.0),
        ('reload_empty',      3.00, 80.0),
        ('reload_fast',       3.95, 80.0),
        ('sprint_loop',       0.55, 80.0),
        ('super_sprint_loop', 21.0 / 60.0, 82.0),
        ('super_sprint_out',  0.16, 82.0),
        ('bipod_in',          0.35, 80.0),
        ('melee',             0.42, 80.0),
        ('jam_fix',           0.55, 80.0),
    ]
    for i, (ck, ts, fov) in enumerate(kf_specs):
        pt, act, vis = load_frame(ck, ts)
        BS.apply_frame(ctx, pt, act, fov=fov, vis_flags=vis)
        sc.render.filepath = str(FST_DIR / f'kf_{i:02d}.png')
        bpy.ops.render.render(write_still=True)

    # 3E. Carry-Handle Grasp Audit 4x3 (12 closeup + 1P proof panels across draw_first, draw, holster)
    ch_idx = BS.PART_NAMES.index('PKM_CarryHandle')
    wood_rest_ctr = np.array([-6.60, 25.37, 13.33], dtype='d') * mscale
    ch_specs = [
        ('draw_first', 0.35, '1p',    78.0),
        ('draw_first', 0.35, 'right', 42.0),
        ('draw_first', 0.35, 'left',  42.0),
        ('draw_first', 0.78, '1p',    78.0),
        ('draw',       0.35, '1p',    78.0),
        ('draw',       0.35, 'right', 42.0),
        ('draw',       0.35, 'left',  42.0),
        ('draw',       0.88, '1p',    78.0),
        ('holster',    0.42, 'left',  42.0),
        ('holster',    0.52, 'front', 42.0),
        ('holster',    0.65, 'right', 42.0),
        ('holster',    0.56, '1p',    78.0),
    ]
    for i, (ck, ts, mode, fov) in enumerate(ch_specs):
        pt, act, vis = load_frame(ck, ts)
        ctr = (act[ch_idx] @ np.append(wood_rest_ctr, 1.0))[:3]
        R_g = act[0, :3, :3]
        gx, gy, gz = R_g[:, 0], R_g[:, 1], R_g[:, 2]
        if mode == '1p':
            cc = None
        elif mode == 'right':
            cc = BS.look_at_cam(ctr + gx * 18.0 - gy * 7.0 + gz * 6.0, ctr, gz)
        elif mode == 'left':
            cc = BS.look_at_cam(ctr - gx * 18.0 + gy * 9.0 + gz * 5.0, ctr, gz)
        else:
            cc = BS.look_at_cam(ctr - gx * 9.0 + gy * 18.0 + gz * 9.0, ctr, gz)
        BS.apply_frame(ctx, pt, act, fov=fov, custom_cam=cc, vis_flags=vis)
        sc.render.filepath = str(FST_DIR / f'ch_{i:02d}.png')
        bpy.ops.render.render(write_still=True)

    print(f'BLENDER_FILM_DONE 1x={total_1x} slow={total_sl} stills=40 elapsed={time.time()-t0:.1f}s', flush=True)


if __name__ == '__main__':
    main()
