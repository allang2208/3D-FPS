"""3-stage M24 (MW19 SP-R 208) Calibration & Contact Diagnostic (--compute -> --render -> --compose).
Renders 3x3 diagnostic closeup sheet:
  0: 1P Idle (78 deg)              1: 1P 6x Scope ADS (48 deg)      2: Right Hand Grip (+X)
  3: Right Hand Grip (-X)          4: Left Hand Forend (-X)         5: Left Hand Forend (+X)
  6: Bolt Cycle Peak Pull (+X)     7: 5-rd Reload Mag Grasp (RH)    8: Fast Dual-Mag Swap (LH)"""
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

    # Find peak bolt open+pull frame on `cycle`
    c_cy = motion.make_clip('cycle')
    ts_cy = np.linspace(0.0, c_cy.duration, 46)
    d_cy_all, a_cy_all, _, _, v_cy_all = motion.get_clip(c_cy, ts_cy)
    inv_b_cy = np.linalg.inv(a_cy_all[:, 0])
    bolt_y_cy = (inv_b_cy @ a_cy_all[:, 1])[:, 1, 3]
    pk_cy = int(np.argmin(bolt_y_cy))
    print(f'CYCLE PEAK BOLT PULL: f={pk_cy} t={ts_cy[pk_cy]:.3f}s bolt_y={bolt_y_cy[pk_cy]:.2f}cm')
    dst_cy, act_cy, vis_cy, pt_cy = d_cy_all[pk_cy], a_cy_all[pk_cy], v_cy_all[pk_cy], motion.deform(d_cy_all[pk_cy:pk_cy+1])[0]

    # Sample standard tactical reload (RH mag grasp at 0.65s) and fast dual-mag swap (LH dual-mag at 0.72s)
    dst_r5, act_r5, vis_r5, pt_r5 = eval_at('reload', 0.65)
    dst_rf, act_rf, vis_rf, pt_rf = eval_at('reload_fast', 0.72)

    inv_b0 = np.linalg.inv(act0[0])
    print('=== IDLE BONE POSITIONS IN M24 GUN-LOCAL CM ===')
    for bn in ['hand_r', 'index_02_r', 'index_03_r', 'middle_02_r', 'thumb_02_r', 'thumb_03_r',
               'hand_l', 'index_02_l', 'index_03_l', 'middle_02_l', 'thumb_02_l', 'thumb_03_l']:
        p_g = (inv_b0 @ np.append(dst0[motion.bidx[bn], :3, 3], 1.0))[:3] / mscale
        print(f'  {bn:16s}: {[round(float(x), 2) for x in p_g]}')

    lm = motion.parts_meta['landmarks_cm']
    print('  M24 landmarks:')
    print('    grip_ctr      :', lm['grip_ctr'], 'min/max:', lm['grip_min'], lm['grip_max'])
    print('    trigger_ctr   :', lm['trigger_ctr'])
    print('    forend_ctr    :', lm['forend_ctr'], 'min/max:', lm['forend_min'], lm['forend_max'])
    print('    bolt_knob_ctr :', lm['bolt_knob_ctr'])
    print('    mag5_min/max  :', lm['mag5_min'], lm['mag5_max'])

    # Measure cycle right hand distance to lifted+retracted M24 bolt knob!
    ib_cy = np.linalg.inv(act_cy[0])
    knob_cy = (ib_cy @ act_cy[2] @ np.append(np.array(lm['bolt_knob_ctr']) * mscale, 1.0))[:3] / mscale
    rh_idx2 = (ib_cy @ np.append(dst_cy[motion.bidx['index_02_r'], :3, 3], 1.0))[:3] / mscale
    rh_mid2 = (ib_cy @ np.append(dst_cy[motion.bidx['middle_02_r'], :3, 3], 1.0))[:3] / mscale
    rh_th2  = (ib_cy @ np.append(dst_cy[motion.bidx['thumb_02_r'], :3, 3], 1.0))[:3] / mscale
    print(f'  CYCLE@f{pk_cy}: knob={np.round(knob_cy,2).tolist()} R_idx2={np.round(rh_idx2,2).tolist()} (d={np.linalg.norm(rh_idx2-knob_cy):.2f}cm) R_mid2={np.round(rh_mid2,2).tolist()} (d={np.linalg.norm(rh_mid2-knob_cy):.2f}cm) R_th2={np.round(rh_th2,2).tolist()} (d={np.linalg.norm(rh_th2-knob_cy):.2f}cm)')

    # Measure reload RH distance to 5rd mag!
    ib_r5 = np.linalg.inv(act_r5[0])
    m5_ctr = np.array(lm['mag5_min']) * 0.5 + np.array(lm['mag5_max']) * 0.5
    m5_pos = (ib_r5 @ act_r5[4] @ np.append(m5_ctr * mscale, 1.0))[:3] / mscale
    rh_r5 = (ib_r5 @ np.append(dst_r5[motion.bidx['middle_02_r'], :3, 3], 1.0))[:3] / mscale
    print(f'  RELOAD@0.65s: mag5={np.round(m5_pos,2).tolist()} R_mid2={np.round(rh_r5,2).tolist()} (d={np.linalg.norm(rh_r5-m5_pos):.2f}cm)')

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
        ('00_idle_1p',     '1P Idle (78 deg)',               pt0,    act0,    vis0,    78.0, None),
        ('01_ads_scope',   '1P 6x Scope ADS (48 deg)',       pt_ads, act_ads, vis_ads, 48.0, None),
        ('02_rh_right',    'Right Hand Grip (+X)',           pt0,    act0,    vis0,    42.0, look_at(g_pt(body0, [18.0, 4.0, 2.0]),   g_pt(body0, [0.0, 3.0, 0.5]))),
        ('03_rh_left',     'Right Hand Grip (-X)',           pt0,    act0,    vis0,    42.0, look_at(g_pt(body0, [-18.0, 4.0, 2.0]),  g_pt(body0, [0.0, 3.0, 0.5]))),
        ('04_lh_left',     'Left Hand Forend (-X)',          pt0,    act0,    vis0,    42.0, look_at(g_pt(body0, [-20.0, 36.0, 5.0]), g_pt(body0, [0.0, 36.0, 4.5]))),
        ('05_lh_right',    'Left Hand Forend (+X)',          pt0,    act0,    vis0,    42.0, look_at(g_pt(body0, [20.0, 36.0, 5.0]),  g_pt(body0, [0.0, 36.0, 4.5]))),
        ('06_bolt_cycle',  f'Bolt Cycle Peak Pull f{pk_cy}', pt_cy,  act_cy,  vis_cy,  50.0, look_at(g_pt(act_cy[0], [22.0, -5.0, 14.0]), g_pt(act_cy[0], [5.0, 1.0, 9.0]))),
        ('07_rel_5rd_rh',  '5rd Tactical Mag Pull (0.65s)',  pt_r5,  act_r5,  vis_r5,  80.0, None),
        ('08_rel_fast_lh', '5rd Fast Dual-Mag Swap (0.72s)', pt_rf,  act_rf,  vis_rf,  80.0, None),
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
    ctx = BS.build_m24_scene(res_x=640, res_y=360, samples=12, model_scale=float(meta['model_scale']))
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
        dr.rectangle([0, 0, 340, 26], fill=(15, 18, 24))
        dr.text((8, 6), s['lbl'], fill=(245, 220, 120))
        r, c = divmod(i, 3)
        grid.paste(im, (c * 640, r * 360))
    out_sheet = WORK / 'cal_m24_sheet.png'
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
        print('Usage: calibrate_m24.py --compute | --render | --compose')
