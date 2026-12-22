"""12-panel diagnostic & visual calibration pass for M870 Tactical (MW19 Model 680 -> V9 bare arms).
Covers 1P Idle, 1P Iron-Sight ADS, Right Grip+Trigger (R/L), Left Pump Forend (L/R),
Pump Rack Back (fire 0.56s + spent shell), First-Equip Rack (draw_first 0.43s),
Tube Reload Shell Insertion (1P + bottom closeup), Inspect, and Two-Handed High-Port Super Sprint."""
from pathlib import Path
import sys, json, subprocess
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

    def eval_one(ck, t_sec):
        c = motion.make_clip(ck)
        # Sample whole clip so continuous-memory elbow & spent-shell trigger fire identically to baked clip!
        t_all = np.linspace(0.0, c.duration, max(2, round(c.duration * 60) + 1))
        d, a, _, _, v = motion.get_clip(c, t_all)
        idx = int(np.clip(round(t_sec * 60.0), 0, len(d) - 1))
        pt = motion.deform(d[idx:idx + 1])[0]
        return pt, a[idx], v[idx].astype(int).tolist()

    pt0, a0, v0 = eval_one('idle', 0.0)
    pta, aa, va = eval_one('aim_idle', 0.0)
    ptf, af, vf = eval_one('fire', 0.60)          # pump pulled fully back + crimson spent shell ejecting!
    ptd, ad, vd = eval_one('draw_first', 0.43)    # first-equip rack back!
    ptr1, ar1, vr1 = eval_one('reload_start', 0.54)  # shell entering open loading gate!
    ptr2, ar2, vr2 = eval_one('reload_start', 0.62)  # thumb pushing shell flush into tube!
    pti, ai, vi = eval_one('inspect', 2.40)
    pts, as_, vs = eval_one('super_sprint_loop', 0.40)

    def gun_pt(M_body, v):
        return (M_body @ np.append(np.array(v, dtype='d') * mscale, 1.0))[:3]

    def look_at(eye, tgt):
        eye = np.asarray(eye, dtype='d'); tgt = np.asarray(tgt, dtype='d')
        z = eye - tgt; z /= max(np.linalg.norm(z), 1e-9)
        x = np.cross([0.0, 0.0, 1.0], z); x /= max(np.linalg.norm(x), 1e-9)
        y = np.cross(z, x); y /= max(np.linalg.norm(y), 1e-9)
        M = np.eye(4, dtype='d'); M[:3, 0] = x; M[:3, 1] = y; M[:3, 2] = z; M[:3, 3] = eye
        return M

    body0 = a0[0]
    specs = [
        ('01 1P Idle (FOV 78)',                 pt0,  a0,  78.0, None, v0),
        ('02 1P Iron-Sight ADS (FOV 62)',       pta,  aa,  62.0, None, va),
        ('03 Right Grip + Trigger (Right)',     pt0,  a0,  42.0, look_at(gun_pt(body0, [16.5, -18.5, -2.5]), gun_pt(body0, [0.0, -17.5, -3.5])), v0),
        ('04 Right Grip Wrap (Left)',           pt0,  a0,  42.0, look_at(gun_pt(body0, [-16.5, -18.5, -2.5]), gun_pt(body0, [0.0, -18.0, -3.5])), v0),
        ('05 Left Pump Forend (Left 3/4)',      pt0,  a0,  42.0, look_at(gun_pt(body0, [-19.0, 14.0, 2.0]), gun_pt(body0, [0.0, 21.5, -0.5])), v0),
        ('06 Left Pump Forend (Right 3/4)',     pt0,  a0,  42.0, look_at(gun_pt(body0, [19.0, 16.0, 2.0]), gun_pt(body0, [0.0, 21.5, -0.5])), v0),
        ('07 Left Pump Underside (Bottom)',     pt0,  a0,  42.0, look_at(gun_pt(body0, [7.0, 28.0, -16.0]), gun_pt(body0, [0.0, 21.5, -1.0])), v0),
        ('08 Draw First Pump Rack 0.43s',       ptd,  ad,  78.0, None, vd),
        ('09 Fire Pump Rack + Eject 0.60s',     ptf,  af,  78.0, None, vf),
        ('10 Reload Shell Enter 0.54s (1P)',    ptr1, ar1, 80.0, None, vr1),
        ('11 Inspect Receiver 2.40s (1P)',      pti,  ai,  82.0, None, vi),
        ('12 Super Sprint High-Port 0.40s',     pts,  as_, 82.0, None, vs),
    ]

    np.savez_compressed(
        WORK / 'diag_frames.npz',
        pts=np.stack([s[1] for s in specs], axis=0).astype('f4'),
        actors=np.stack([s[2] for s in specs], axis=0).astype('f4'),
        fovs=np.array([s[3] for s in specs], dtype='f4'),
        has_cc=np.array([s[4] is not None for s in specs], dtype=bool),
        cc=np.stack([s[4] if s[4] is not None else np.eye(4) for s in specs], axis=0).astype('f4'),
        vis=np.array([s[5] for s in specs], dtype=np.int32),
    )
    (WORK / 'diag_labels.json').write_text(json.dumps(dict(labels=[s[0] for s in specs], model_scale=mscale)), encoding='utf8')
    print('DIAG_NPZ_READY panels=', len(specs), flush=True)


def render_diag_blender():
    import bpy
    sys.path.insert(0, str(HERE))
    import blender_stage as BS

    d = np.load(WORK / 'diag_frames.npz')
    meta = json.loads((WORK / 'diag_labels.json').read_text(encoding='utf8'))
    labels = meta['labels']
    mscale = float(meta['model_scale'])

    ctx = BS.build_m870_scene(res_x=640, res_y=360, samples=16, model_scale=mscale)
    sc = ctx['scene']
    sc.render.image_settings.file_format = 'PNG'
    tmp_dir = WORK / '_diag_tmp'
    tmp_dir.mkdir(exist_ok=True)

    for i in range(len(labels)):
        cc = d['cc'][i] if bool(d['has_cc'][i]) else None
        BS.apply_frame(ctx, d['pts'][i], d['actors'][i], fov=float(d['fovs'][i]), custom_cam=cc, vis_flags=d['vis'][i])
        sc.render.filepath = str(tmp_dir / f'p_{i:02d}.png')
        bpy.ops.render.render(write_still=True)
    print('BLENDER_DIAG_RENDERED', len(labels), flush=True)


def stitch_diag(out_name='M870_CalDiag.jpg'):
    from PIL import Image, ImageDraw
    meta = json.loads((WORK / 'diag_labels.json').read_text(encoding='utf8'))
    labels = meta['labels']
    tmp_dir = WORK / '_diag_tmp'
    cols, rows = 3, 4
    sheet = Image.new('RGB', (640 * cols, 360 * rows))
    for i, lbl in enumerate(labels):
        im = Image.open(tmp_dir / f'p_{i:02d}.png').convert('RGB')
        draw = ImageDraw.Draw(im)
        draw.rectangle((6, 6, 390, 30), fill=(12, 18, 26))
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
        subprocess.run([BLENDER, '-b', '--python-exit-code', '1', '--python', str(HERE / 'calibrate_m870.py'), '--', '--blender'], check=True)
        out_name = sys.argv[1] if len(sys.argv) > 1 else 'M870_CalDiag.jpg'
        stitch_diag(out_name)
