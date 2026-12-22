"""12-panel diagnostic & visual calibration pass for M249 MW19 -> V9 bare arms.
Covers Idle, ADS Magnifier, Right Grip+Trigger, Left Handguard L/R, Carry Handle Grasp (draw_first/draw/holster),
Belt Reload (CoverOpen+BoxOut & BeltDrape), SideMag Reload, Bipod Deployed, and SuperSprint."""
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
    import carry_handle_grasp as chg
    import super_sprint_arm as ssa

    cal = motion.load_cal()
    mscale = float(cal['model_scale'])

    c_idle = motion.make_clip('idle')
    d0, m0, _, _ = motion.get_clip(c_idle, np.array([0.0]))
    pts0 = motion.deform(d0)[0]
    M0 = m0[0]
    body0 = M0[0]

    def gun_pt(M_body, v):
        return (M_body @ np.append(np.array(v, dtype='d') * mscale, 1.0))[:3]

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

    # Carry handle frames (draw_first @ 0.25s, draw @ 0.25s, holster @ 0.62s)
    c_df = motion.make_clip('draw_first')
    t_df = np.linspace(0.0, c_df.duration, round(c_df.duration * 60) + 1)
    ddf, mdf, _, _ = motion.get_clip(c_df, t_df)
    ddf = chg.apply_carry_handle_grasp('draw_first', ddf, mdf, t_df)
    idf = int(round(0.25 * 60))
    pts_df = motion.deform(ddf[idf:idf+1])[0]

    c_hl = motion.make_clip('holster')
    t_hl = np.linspace(0.0, c_hl.duration, round(c_hl.duration * 60) + 1)
    dhl, mhl, _, _ = motion.get_clip(c_hl, t_hl)
    dhl = chg.apply_carry_handle_grasp('holster', dhl, mhl, t_hl)
    ihl = int(round(0.62 * 60))
    pts_hl = motion.deform(dhl[ihl:ihl+1])[0]

    # Belt reload frames
    c_rel = motion.make_clip('reload')
    t_rel = np.array([1.35, 3.65])
    dr, mr, _, _ = motion.get_clip(c_rel, t_rel)
    vis_r = motion.compute_part_visibility('reload', t_rel)
    ptsr = motion.deform(dr)

    # SideMag reload frame
    c_sm = motion.make_clip('reload_smag')
    t_sm = np.array([0.45, 1.50])
    dsm, msm, _, _ = motion.get_clip(c_sm, t_sm)
    vis_sm = motion.compute_part_visibility('reload_smag', t_sm)
    ptssm = motion.deform(dsm)

    # Bipod deployed frame
    c_bp = motion.make_clip('bipod_in')
    t_bp = np.array([c_bp.duration])
    dbp, mbp, _, _ = motion.get_clip(c_bp, t_bp)
    ptsbp = motion.deform(dbp)[0]

    # Super sprint loop frame
    c_ss = motion.make_clip('super_sprint_loop')
    t_ss = np.linspace(0.0, c_ss.duration, round(c_ss.duration * 60) + 1)
    dss, mss, _, _ = motion.get_clip(c_ss, t_ss)
    dss = ssa.apply_super_sprint_left_arm('super_sprint_loop', dss, mss, t_ss)
    iss = 30
    ptss = motion.deform(dss[iss:iss+1])[0]

    v_std = [1, 1, 0, 0, 0, 0, 0]
    specs = [
        ('01 1P Idle (FOV 78)',                 pts0,    M0,       78.0, None, v_std),
        ('02 1P ADS Magnifier (FOV 62)',        ptsa,    ma[0],    62.0, None, v_std),
        ('03 Right Hand Grip + Trigger',        pts0,    M0,       44.0, look_at(gun_pt(body0, [16.5, -4.0, -2.5]), gun_pt(body0, [0.0, 1.5, -2.5])), v_std),
        ('04 Left Hand Handguard (Left 3/4)',   pts0,    M0,       44.0, look_at(gun_pt(body0, [-19.0, 18.0, 2.0]), gun_pt(body0, [0.0, 27.0, 1.5])), v_std),
        ('05 Left Hand Handguard (Right 3/4)',  pts0,    M0,       44.0, look_at(gun_pt(body0, [19.0, 21.0, 2.5]), gun_pt(body0, [0.0, 27.0, 1.5])), v_std),
        ('06 CarryHandle draw_first 0.25s',     pts_df,  mdf[idf], 44.0, look_at(gun_pt(mdf[idf, 0], [4.0, 42.0, 22.0]), gun_pt(mdf[idf, 0], [5.5, 23.0, 15.2])), v_std),
        ('07 CarryHandle holster 0.62s (1P)',   pts_hl,  mhl[ihl], 78.0, None, v_std),
        ('08 Reload CoverOpen + BoxOut 1.35s',  ptsr[0], mr[0],    80.0, None, vis_r[0].astype(int).tolist()),
        ('09 Reload Belt Drape 3.65s',          ptsr[1], mr[1],    80.0, None, vis_r[1].astype(int).tolist()),
        ('10 SideMag Pull 0.45s',               ptssm[0], msm[0],  80.0, None, vis_sm[0].astype(int).tolist()),
        ('11 Bipod Deployed (Side 3/4)',        ptsbp,   mbp[0],   56.0, look_at(gun_pt(mbp[0, 0], [-42.0, 58.0, 8.0]), gun_pt(mbp[0, 0], [0.0, 28.0, -4.0])), v_std),
        ('12 Tactical Super Sprint 0.50s',      ptss,    mss[iss], 82.0, None, v_std),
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

    ctx = BS.build_m249_scene(res_x=640, res_y=360, samples=16, model_scale=mscale)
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


def stitch_diag(out_name='M249_CalDiag.jpg'):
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
        subprocess.run([BLENDER, '-b', '--python-exit-code', '1', '--python', str(HERE / 'calibrate_m249.py'), '--', '--blender'], check=True)
        out_name = sys.argv[1] if len(sys.argv) > 1 else 'M249_CalDiag.jpg'
        stitch_diag(out_name)
