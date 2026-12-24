"""3-stage SVCh (MW19 SCAR-17) Calibration Diagnostic (--compute -> --render -> --compose).
Renders 3x3 contact & mechanism sheet:
  0: 1P Idle (78 deg)          1: 1P Iron ADS (56 deg)        2: Right Hand Grip (+X)
  3: Right Hand Grip (-X)      4: Left Hand Handguard (-X)    5: Left Hand Handguard (+X)
  6: Draw First Left Charge    7: 10rd DMR Tactical Swap      8: 20rd XMag Empty Bolt Slap"""
from pathlib import Path
import sys
import json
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
    # Find exact peak left charging handle pull frame on draw_first!
    c_df = motion.make_clip('draw_first')
    ts_df = np.linspace(0.0, c_df.duration, 53)
    d_df_all, a_df_all, _, _, v_df_all = motion.get_clip(c_df, ts_df)
    inv_b_df = np.linalg.inv(a_df_all[:, 0])
    bolt_y_df = (inv_b_df @ a_df_all[:, 1])[:, 1, 3]
    pk_df = int(np.argmin(bolt_y_df))
    print(f'DRAW_FIRST PEAK CHARGE: f={pk_df} t={ts_df[pk_df]:.3f}s bolt_y={bolt_y_df[pk_df]:.2f}cm')
    dst_df, act_df, vis_df, pt_df = d_df_all[pk_df], a_df_all[pk_df], v_df_all[pk_df], motion.deform(d_df_all[pk_df:pk_df+1])[0]

    _, act_rd, vis_rd, pt_rd = eval_at('reload', 1.10)        # 10-rd DMR retention dual-mag swap
    _, act_re, vis_re, pt_re = eval_at('reload_xmag_empty', 2.25)  # 20-rd empty bolt slap

    inv_b0 = np.linalg.inv(act0[0])
    print('=== IDLE BONE POSITIONS IN SVCh GUN-LOCAL CM ===')
    for bn in ['hand_r', 'index_02_r', 'index_03_r', 'middle_02_r', 'thumb_02_r', 'thumb_03_r',
               'hand_l', 'index_02_l', 'index_03_l', 'middle_02_l', 'thumb_02_l', 'thumb_03_l']:
        p_g = (inv_b0 @ np.append(dst0[motion.bidx[bn], :3, 3], 1.0))[:3] / mscale
        print(f'  {bn:16s}: {[round(float(x), 2) for x in p_g]}')
    lm = motion.parts_meta['landmarks_cm']
    print('  SVCh landmarks:')
    print('    grip_ctr        :', lm['grip_ctr'], 'min/max:', lm['grip_min'], lm['grip_max'])
    print('    trigger_ctr     :', lm['trigger_ctr'])
    print('    handguard_min/mx:', lm['handguard_min'], lm['handguard_max'])
    print('    charging_knob   :', lm['charging_knob_ctr'])

    # Measure draw_first left hand distance to left charging handle knob
    ib_df = np.linalg.inv(act_df[0])
    knob_pos = (ib_df @ act_df[1] @ np.append(np.array(lm['charging_knob_ctr']) * mscale, 1.0))[:3] / mscale
    hl_idx = (ib_df @ np.append(dst_df[motion.bidx['index_02_l'], :3, 3], 1.0))[:3] / mscale
    hl_th = (ib_df @ np.append(dst_df[motion.bidx['thumb_02_l'], :3, 3], 1.0))[:3] / mscale
    print(f'  DRAW_FIRST@f{pk_df}: knob={np.round(knob_pos,2).tolist()} L_idx2={np.round(hl_idx,2).tolist()} (d={np.linalg.norm(hl_idx-knob_pos):.2f}cm) L_th2={np.round(hl_th,2).tolist()}')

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
        ('00_idle_1p',      '1P Idle (78 deg)',              pt0,    act0,    vis0,    78.0, None),
        ('01_ads_iron',     '1P Folding Iron ADS (56 deg)',  pt_ads, act_ads, vis_ads, 56.0, None),
        ('02_rh_right',     'Right Hand Grip (+X)',          pt0,    act0,    vis0,    42.0, look_at(g_pt(body0, [16.5, 2.0, -1.5]),  g_pt(body0, [0.3, 2.0, -2.0]))),
        ('03_rh_left',      'Right Hand Grip (-X)',          pt0,    act0,    vis0,    42.0, look_at(g_pt(body0, [-16.5, 2.0, -1.5]), g_pt(body0, [0.3, 2.0, -2.0]))),
        ('04_lh_left',      'Left Hand Handguard (-X)',      pt0,    act0,    vis0,    42.0, look_at(g_pt(body0, [-19.0, 32.0, 7.0]), g_pt(body0, [0.3, 35.0, 6.0]))),
        ('05_lh_right',     'Left Hand Handguard (+X)',      pt0,    act0,    vis0,    42.0, look_at(g_pt(body0, [19.0, 32.0, 7.0]),  g_pt(body0, [0.3, 35.0, 6.0]))),
        ('06_draw_charge',  f'Draw First Left Charge f{pk_df}', pt_df, act_df, vis_df, 78.0, None),
        ('07_rel_dmr',      '10rd DMR Retention Swap (1.10s)', pt_rd, act_rd, vis_rd,  80.0, None),
        ('08_rel_xmag_emp', '20rd Empty Bolt Release (2.25s)', pt_re, act_re, vis_re,  80.0, None),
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
    ctx = BS.build_svch_scene(res_x=640, res_y=360, samples=12, model_scale=float(meta['model_scale']))
    sc = ctx['scene']
    sc.render.image_settings.file_format = 'PNG'
    for i, s in enumerate(meta['shots']):
        cc = d['cc'][i] if bool(d['has_cc'][i]) else None
        BS.apply_frame(ctx, d['pts'][i], d['actors'][i], fov=float(d['fov'][i]), custom_cam=cc, vis_flags=d['vis'][i])
        sc.render.filepath = str(CAL_DIR / f'{s["fn"]}.png')
        bpy.ops.render.render(write_still=True)
    print('CAL_RENDER_OK')


def do_compose():
    from PIL import Image, ImageDraw
    meta = json.loads((CAL_DIR / 'cal_meta.json').read_text(encoding='utf8'))
    grid = Image.new('RGB', (640 * 3, 360 * 3), (12, 14, 18))
    for i, s in enumerate(meta['shots']):
        im = Image.open(CAL_DIR / f'{s["fn"]}.png').convert('RGB')
        dr = ImageDraw.Draw(im)
        dr.rectangle([0, 0, 320, 26], fill=(15, 18, 24))
        dr.text((8, 6), s['lbl'], fill=(245, 220, 120))
        r, c = divmod(i, 3)
        grid.paste(im, (c * 640, r * 360))
    out_sheet = WORK / 'cal_svch_sheet.png'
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
        print('Usage: calibrate_svch.py --compute | --render | --compose')
