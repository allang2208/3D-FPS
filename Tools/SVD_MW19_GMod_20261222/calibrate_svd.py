"""3-stage SVD Calibration Diagnostic (--compute in system Python -> --render in Blender -> --compose in system Python).
Renders 3x3 contact & mechanism sheet:
  0: 1P Idle (78°)           1: 1P PSO-1 ADS (56°)       2: Right Hand Grip (+X)
  3: Right Hand Grip (-X)    4: Left Hand Handguard (-X) 5: Left Hand Handguard (+X)
  6: Draw First Charge       7: Fast Dual-Mag 10rd       8: XMag Fast Dual-Mag 20rd"""
from pathlib import Path
import sys, json
import numpy as np

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name
CAL_DIR = WORK / '_cal_diag'
CAL_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(TOOL))


def do_compute():
    import motion
    cal = motion.load_cal()
    mscale = float(cal['model_scale'])

    def eval_at(ck, t_sec):
        c = motion.make_clip(ck)
        t_cl = float(np.clip(t_sec, 0.0, max(c.duration, 0.0)))
        dst, act, _, gw, vis = motion.get_clip(c, np.array([t_cl]))
        pt = motion.deform(dst)[0]
        return dst[0], act[0], vis[0], pt

    dst0, act0, vis0, pt0 = eval_at('idle', 0.0)
    _, act_ads, vis_ads, pt_ads = eval_at('aim_idle', 0.0)
    dst_df, act_df, vis_df, pt_df = eval_at('draw_first', 0.60)
    _, act_rf, vis_rf, pt_rf = eval_at('reload_fast', 0.80)
    _, act_rx, vis_rx, pt_rx = eval_at('reload_xmag_fast', 0.80)
    dst_re, act_re, vis_re, pt_re = eval_at('reload_empty', 3.40)

    inv_b0 = np.linalg.inv(act0[0])
    print('=== IDLE BONE POSITIONS IN SVD GUN-LOCAL CM (unscaled) ===')
    for bn in ['hand_r', 'index_01_r', 'index_02_r', 'index_03_r', 'middle_02_r', 'middle_03_r', 'ring_02_r', 'pinky_02_r', 'thumb_02_r', 'thumb_03_r',
               'hand_l', 'index_01_l', 'index_02_l', 'index_03_l', 'middle_02_l', 'middle_03_l', 'ring_02_l', 'pinky_02_l', 'thumb_02_l', 'thumb_03_l']:
        p_w = dst0[motion.bidx[bn], :3, 3]
        p_g = (inv_b0 @ np.append(p_w, 1.0))[:3] / mscale
        print(f'  {bn:16s}: {[round(float(x), 2) for x in p_g]}')
    lm = motion.parts_meta['landmarks_cm']
    print('  SVD landmarks:')
    print('    grip_min/max/ctr:', lm['grip_min'], lm['grip_max'], lm['grip_ctr'])
    print('    trigger_ctr     :', lm['trigger_ctr'])
    print('    handguard_min/mx:', lm['handguard_min'], lm['handguard_max'])
    print('    charging_knob   :', lm['charging_knob_ctr'])

    for lbl, d_k, a_k in [('draw_first@0.60', dst_df, act_df), ('reload_empty@3.40', dst_re, act_re)]:
        ib = np.linalg.inv(a_k[0])
        knob_pos = (ib @ a_k[1] @ np.append(np.array(lm['charging_knob_ctr']) * mscale, 1.0))[:3] / mscale
        hl = (ib @ np.append(d_k[motion.bidx['index_02_l'], :3, 3], 1.0))[:3] / mscale
        hr = (ib @ np.append(d_k[motion.bidx['index_02_r'], :3, 3], 1.0))[:3] / mscale
        print(f'  {lbl}: knob={np.round(knob_pos,2).tolist()} dist_L={np.linalg.norm(hl-knob_pos):.2f}cm dist_R={np.linalg.norm(hr-knob_pos):.2f}cm')

    body0 = act0[0]
    def g_pt(M_b, v):
        return (M_b @ np.append(np.array(v, dtype='d') * mscale, 1.0))[:3]

    def look_at(eye, tgt, up=(0.0, 0.0, 1.0)):
        eye = np.asarray(eye, dtype='d'); tgt = np.asarray(tgt, dtype='d'); up = np.asarray(up, dtype='d')
        z = eye - tgt; z /= max(np.linalg.norm(z), 1e-9)
        x = np.cross(up, z); x /= max(np.linalg.norm(x), 1e-9)
        y = np.cross(z, x); y /= max(np.linalg.norm(y), 1e-9)
        M = np.eye(4, dtype='d'); M[:3, 0] = x; M[:3, 1] = y; M[:3, 2] = z; M[:3, 3] = eye
        return M

    shots = [
        ('00_idle_1p',      '1P Idle (78 deg)',           pt0,    act0,    vis0,    78.0, None),
        ('01_ads_pso1',     '1P PSO-1 ADS (56 deg)',      pt_ads, act_ads, vis_ads, 56.0, None),
        ('02_rh_right',     'Right Hand Grip (+X)',       pt0,    act0,    vis0,    42.0, look_at(g_pt(body0, [16.5, -6.5, -2.0]),  g_pt(body0, [0.2, -5.0, -2.5]))),
        ('03_rh_left',      'Right Hand Grip (-X)',       pt0,    act0,    vis0,    42.0, look_at(g_pt(body0, [-16.5, -6.5, -2.0]), g_pt(body0, [0.2, -5.0, -2.5]))),
        ('04_lh_left',      'Left Hand Handguard (-X)',   pt0,    act0,    vis0,    42.0, look_at(g_pt(body0, [-19.0, 26.0, 4.0]),  g_pt(body0, [-0.2, 30.0, 2.5]))),
        ('05_lh_right',     'Left Hand Handguard (+X)',   pt0,    act0,    vis0,    42.0, look_at(g_pt(body0, [19.0, 26.0, 4.0]),   g_pt(body0, [-0.2, 30.0, 2.5]))),
        ('06_draw_charge',  'Draw First Charge (0.60s)',  pt_df,  act_df,  vis_df,  78.0, None),
        ('07_rel_fast',     'Fast Dual-Mag 10rd (0.80s)', pt_rf,  act_rf,  vis_rf,  80.0, None),
        ('08_rel_xmag',     'XMag Fast 20rd (0.80s)',     pt_rx,  act_rx,  vis_rx,  80.0, None),
    ]
    pts_all = np.stack([s[2] for s in shots], axis=0).astype('f4')
    act_all = np.stack([s[3] for s in shots], axis=0).astype('f4')
    vis_all = np.stack([s[4] for s in shots], axis=0)
    fov_all = np.array([s[5] for s in shots], dtype='f4')
    has_cc = np.array([s[6] is not None for s in shots], dtype=bool)
    cc_all = np.stack([s[6] if s[6] is not None else np.eye(4) for s in shots], axis=0).astype('f4')
    np.savez_compressed(CAL_DIR / 'cal_frames.npz', pts=pts_all, actors=act_all, vis=vis_all, fov=fov_all, has_cc=has_cc, cc=cc_all)
    (CAL_DIR / 'cal_meta.json').write_text(json.dumps(dict(
        model_scale=mscale,
        shots=[dict(fn=s[0], lbl=s[1]) for s in shots],
    ), indent=2), encoding='utf8')
    print('CAL_COMPUTE_OK')


def do_render():
    import bpy
    import blender_stage as BS
    meta = json.loads((CAL_DIR / 'cal_meta.json').read_text(encoding='utf8'))
    d = np.load(CAL_DIR / 'cal_frames.npz')
    ctx = BS.build_svd_scene(res_x=640, res_y=360, samples=12, model_scale=float(meta['model_scale']))
    sc = ctx['scene']
    sc.render.image_settings.file_format = 'PNG'
    for i, s in enumerate(meta['shots']):
        cc = d['cc'][i] if bool(d['has_cc'][i]) else None
        BS.apply_frame(ctx, d['pts'][i], d['actors'][i], fov=float(d['fov'][i]), custom_cam=cc, vis_flags=d['vis'][i])
        sc.render.filepath = str(CAL_DIR / f'{s["fn"]}.png')
        bpy.ops.render.render(write_still=True)
    # Debug PSO-1 lens polygons inside WPN_root
    wpn = bpy.data.objects['WPN_root']
    for si, mat in enumerate(wpn.data.materials):
        if mat and 'ScopeLens' in mat.name:
            ps = [p.center for p in wpn.data.polygons if p.material_index == si]
            print(f'LENS_DEBUG slot={si} mat={mat.name} count={len(ps)} min={[round(min(c[k] for c in ps),3) for k in range(3)]} max={[round(max(c[k] for c in ps),3) for k in range(3)]}')
    # Also check any faces at Y in [-13.5, -8.0] within r<1.0 of (-0.585, 10.575)*mscale
    ms = float(meta['model_scale'])
    hits = {}
    for p in wpn.data.polygons:
        c = p.center
        if -13.5*ms <= c.y <= -7.5*ms and ((c.x + 0.585*ms)**2 + (c.z - 10.575*ms)**2)**0.5 < 0.9*ms:
            mn = wpn.data.materials[p.material_index].name if p.material_index < len(wpn.data.materials) and wpn.data.materials[p.material_index] else 'None'
            hits.setdefault(mn, []).append(round(c.y, 2))
    print('OCULAR_RAY_FACES:', {k: (len(v), min(v), max(v)) for k, v in hits.items()})
    print('CAL_RENDER_OK')


def do_compose():
    from PIL import Image, ImageDraw
    meta = json.loads((CAL_DIR / 'cal_meta.json').read_text(encoding='utf8'))
    grid = Image.new('RGB', (640 * 3, 360 * 3), (12, 14, 18))
    for i, s in enumerate(meta['shots']):
        im = Image.open(CAL_DIR / f'{s["fn"]}.png').convert('RGB')
        dr = ImageDraw.Draw(im)
        dr.rectangle([0, 0, 290, 26], fill=(15, 18, 24))
        dr.text((8, 6), s['lbl'], fill=(245, 220, 120))
        r, c = divmod(i, 3)
        grid.paste(im, (c * 640, r * 360))
    out_sheet = WORK / 'cal_svd_sheet.png'
    grid.save(out_sheet)
    print(f'CAL_COMPOSE_OK sheet={out_sheet}')


if __name__ == '__main__':
    mode = sys.argv[-1]
    if mode == '--compute':
        do_compute()
    elif mode == '--render':
        do_render()
    elif mode == '--compose':
        do_compose()
    else:
        print('Usage: calibrate_svd.py --compute | --render | --compose')
