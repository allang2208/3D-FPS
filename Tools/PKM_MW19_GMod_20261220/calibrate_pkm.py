"""Diagnostic & visual calibration pass for PKM MW19 -> V9 bare arms.
Step A (Python): Computes 8 diagnostic pose frames via motion.py and saves Work/PKM_MW19_GMod_20261220/diag_frames.npz.
Step B (Blender 5.1 EEVEE): Renders all 8 panels with real PBR shaders & stitches PKM_CalDiag.jpg."""
from pathlib import Path
import sys, os, json, subprocess
import numpy as np

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
WORK = BASE / 'Work' / HERE.name
BLENDER = r'E:\Program Files\Blender Foundation\Blender 5.1\blender.exe'

def prepare_diag():
    sys.path.insert(0, str(HERE))
    import motion

    cal = motion.load_cal()
    mscale = float(cal['model_scale'])

    c_idle = motion.make_clip('idle')
    d0, m0, _, _ = motion.get_clip(c_idle, np.array([0.0]))
    pts0 = motion.deform(d0)[0]
    M0 = m0[0]
    body0 = M0[0]

    def gun_pt(v):
        return (body0 @ np.append(np.array(v, dtype='d') * mscale, 1.0))[:3]

    def look_at(eye, tgt):
        eye = np.asarray(eye, dtype='d'); tgt = np.asarray(tgt, dtype='d')
        z = eye - tgt; z /= max(np.linalg.norm(z), 1e-9)
        x = np.cross([0.0, 0.0, 1.0], z); x /= max(np.linalg.norm(x), 1e-9)
        y = np.cross(z, x); y /= max(np.linalg.norm(y), 1e-9)
        M = np.eye(4, dtype='d'); M[:3, 0] = x; M[:3, 1] = y; M[:3, 2] = z; M[:3, 3] = eye
        return M

    c_ads = motion.make_clip('aim_idle')
    da, ma, _, _ = motion.get_clip(c_ads, np.array([0.0]))
    ptsa = motion.deform(da)[0]

    c_rel = motion.make_clip('reload')
    t_rel = np.array([3.55, 5.75, 6.20])
    dr, mr, _, _ = motion.get_clip(c_rel, t_rel)
    vis_r = motion.compute_part_visibility('reload', t_rel)
    ptsr = motion.deform(dr)

    c_ss = motion.make_clip('super_sprint_loop')
    ds, ms, _, _ = motion.get_clip(c_ss, np.array([0.50]))
    ptss = motion.deform(ds)[0]

    # 8 panels: (label, pts, actors, fov, custom_cam_or_None, vis_flags)
    specs = [
        ('01 1P Idle (FOV 78)',                 pts0,    M0,    78.0, None,                                                [1, 1, 0, 0]),
        ('02 1P ADS Iron Sights (FOV 62)',      ptsa,    ma[0], 62.0, None,                                                [1, 1, 0, 0]),
        ('03 Right Hand Grip + Trigger',        pts0,    M0,    46.0, look_at(gun_pt([17.0, -5.0, -2.5]), gun_pt([0.0, 0.5, -2.0])), [1, 1, 0, 0]),
        ('04 Left Hand GasTube (Left 3/4)',     pts0,    M0,    46.0, look_at(gun_pt([-18.0, 32.0, 3.0]), gun_pt([0.0, 41.0, 4.8])), [1, 1, 0, 0]),
        ('05 Left Hand Wrap (Right 3/4)',       pts0,    M0,    46.0, look_at(gun_pt([17.0, 35.0, 3.0]), gun_pt([0.0, 41.5, 4.8])),  [1, 1, 0, 0]),
        ('06 Reload CoverOpen + BoxOut 3.55s',  ptsr[0], mr[0], 80.0, None,                                                vis_r[0].astype(int).tolist()),
        ('07 Reload Belt Drape 5.75s',          ptsr[1], mr[1], 80.0, None,                                                vis_r[1].astype(int).tolist()),
        ('08 Tactical Super Sprint 0.50s',      ptss,    ms[0], 82.0, None,                                                [1, 1, 0, 0]),
    ]

    pts_arr = np.stack([s[1] for s in specs], axis=0).astype('f4')
    act_arr = np.stack([s[2] for s in specs], axis=0).astype('f4')
    fov_arr = np.array([s[3] for s in specs], dtype='f4')
    has_cc = np.array([s[4] is not None for s in specs], dtype=bool)
    cc_arr = np.stack([s[4] if s[4] is not None else np.eye(4) for s in specs], axis=0).astype('f4')
    vis_arr = np.array([s[5] for s in specs], dtype=np.int32)
    labels = [s[0] for s in specs]

    np.savez_compressed(
        WORK / 'diag_frames.npz',
        pts=pts_arr, actors=act_arr, fovs=fov_arr, has_cc=has_cc, cc=cc_arr, vis=vis_arr,
    )
    (WORK / 'diag_labels.json').write_text(json.dumps(dict(labels=labels, model_scale=mscale)), encoding='utf8')
    print('DIAG_NPZ_READY panels=', len(specs), flush=True)


def render_diag_blender(out_name='PKM_CalDiag.jpg'):
    import bpy
    sys.path.insert(0, str(HERE))
    import blender_stage as BS

    d = np.load(WORK / 'diag_frames.npz')
    meta = json.loads((WORK / 'diag_labels.json').read_text(encoding='utf8'))
    labels = meta['labels']
    mscale = float(meta['model_scale'])

    ctx = BS.build_pkm_scene(res_x=640, res_y=360, samples=16, model_scale=mscale)
    sc = ctx['scene']
    sc.render.image_settings.file_format = 'PNG'
    tmp_dir = WORK / '_diag_tmp'
    tmp_dir.mkdir(exist_ok=True)

    paths = []
    for i in range(len(labels)):
        cc = d['cc'][i] if bool(d['has_cc'][i]) else None
        BS.apply_frame(ctx, d['pts'][i], d['actors'][i], fov=float(d['fovs'][i]), custom_cam=cc, vis_flags=d['vis'][i])
        p = tmp_dir / f'p_{i:02d}.png'
        sc.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        paths.append(str(p))
    print('BLENDER_DIAG_RENDERED', len(paths), flush=True)


def stitch_diag(out_name='PKM_CalDiag.jpg'):
    from PIL import Image, ImageDraw
    meta = json.loads((WORK / 'diag_labels.json').read_text(encoding='utf8'))
    labels = meta['labels']
    tmp_dir = WORK / '_diag_tmp'
    cols, rows = 2, 4
    sheet = Image.new('RGB', (640 * cols, 360 * rows))
    for i, lbl in enumerate(labels):
        im = Image.open(tmp_dir / f'p_{i:02d}.png').convert('RGB')
        draw = ImageDraw.Draw(im)
        draw.rectangle((6, 6, 360, 30), fill=(12, 18, 26))
        draw.text((12, 11), lbl, fill=(245, 240, 225))
        sheet.paste(im, ((i % cols) * 640, (i // cols) * 360))
    out_path = WORK / out_name
    sheet.save(out_path, quality=93)
    print('WROTE_DIAG:', out_path, flush=True)


if __name__ == '__main__':
    if '--blender' in sys.argv:
        render_diag_blender()
    else:
        prepare_diag()
        subprocess.run([BLENDER, '-b', '--python-exit-code', '1', '--python', str(HERE / 'calibrate_pkm.py'), '--', '--blender'], check=True)
        out_name = sys.argv[1] if len(sys.argv) > 1 else 'PKM_CalDiag.jpg'
        stitch_diag(out_name)
