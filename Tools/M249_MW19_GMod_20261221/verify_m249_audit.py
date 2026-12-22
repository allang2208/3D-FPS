"""Comprehensive quantitative readback audit for M249 MW19 R6 -> V9 bare arms (R1):
- Bone length preservation across all 30 baked 60Hz clips
- State-machine transition seams (idle <-> sprint <-> super_sprint <-> ads <-> holster)
- Mechanism stroke & hinge range verification (Cover, Tray, Charge, CarryHandle, Bipod, Box, SideMag)
- Live Carry-Handle grasp lock drift across draw_first, draw, holster
- Left-arm to left-side Ammo Box clearance across entire super_sprint_loop
- Audio provenance & peak verification."""
from pathlib import Path
import sys, json, subprocess
import numpy as np
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
WORK = BASE / 'Work' / HERE.name
OUT = WORK / 'Animation'
CLIPS_DIR = OUT / 'Poses'
BLENDER = r'E:\Program Files\Blender Foundation\Blender 5.1\blender.exe'


def run_audit():
    sys.path.insert(0, str(HERE))
    import motion
    import carry_handle_grasp as chg

    lib = json.loads((OUT / 'Library.json').read_text(encoding='utf8'))
    audio = json.loads((OUT / 'Audio.json').read_text(encoding='utf8'))

    # Gate 1: Bone length preservation across all 30 clips
    max_len_err = 0.0
    worst_len = ('', '')
    for r in lib['library']:
        d = np.load(CLIPS_DIR / f'{r["name"]}.npz')['bones'].astype('d')
        for n in motion.bones:
            j = motion.bidx[n]; pi = motion.bind_parents[j]
            if pi < 0 or 'twist' in n or 'clavicle' in n or 'upperarm' in n:
                continue
            L0 = motion.L_V9[n]
            if L0 < 0.2:
                continue
            Ls = motion.norm(d[:, j, :3, 3] - d[:, pi, :3, 3])
            e = float(np.max(np.abs(Ls - L0) / L0)) * 100.0
            if e > max_len_err:
                max_len_err = e; worst_len = (r['name'], n)

    # Gate 2: Transition seam errors (0.00 cm target)
    seam_pairs = [
        ('idle', 0, 'sprint_in', 0),
        ('sprint_in', -1, 'sprint_loop', 0),
        ('sprint_loop', -1, 'sprint_loop', 0),
        ('sprint_loop', 0, 'sprint_out', 0),
        ('sprint_out', -1, 'idle', 0),
        ('idle', 0, 'super_sprint_in', 0),
        ('super_sprint_in', -1, 'super_sprint_loop', 0),
        ('super_sprint_loop', -1, 'super_sprint_loop', 0),
        ('super_sprint_loop', 0, 'super_sprint_out', 0),
        ('super_sprint_out', -1, 'idle', 0),
        ('idle', 0, 'ads_in', 0),
        ('ads_in', -1, 'aim_idle', 0),
        ('aim_idle', 0, 'ads_out', 0),
        ('ads_out', -1, 'idle', 0),
        ('idle', 0, 'holster', 0),
    ]
    seams = {}
    max_seam = 0.0
    for a, ia, b, ib in seam_pairs:
        da = np.load(CLIPS_DIR / f'{a}.npz')['bones'][ia].astype('d')
        db = np.load(CLIPS_DIR / f'{b}.npz')['bones'][ib].astype('d')
        ma = np.load(CLIPS_DIR / f'{a}.npz')['actors'][ia, 0].astype('d')
        mb = np.load(CLIPS_DIR / f'{b}.npz')['actors'][ib, 0].astype('d')
        bd = float(np.linalg.norm(da[:, :3, 3] - db[:, :3, 3], axis=-1).max())
        gd = float(np.linalg.norm(ma[:3, 3] - mb[:3, 3]))
        seams[f'{a}[{ia}]<->{b}[{ib}]'] = dict(bone_cm=round(bd, 4), gun_cm=round(gd, 4))
        max_seam = max(max_seam, bd, gd)

    # Gate 3: Mechanism ranges
    rel = np.load(CLIPS_DIR / 'reload_empty.npz')['actors'].astype('d')
    inv_g = motion.inv(rel[:, 0])
    cov_deg = float(Rotation.from_matrix((inv_g @ rel[:, motion.PART_IDX['M249_Cover']])[:, :3, :3]).magnitude().max() * 180.0 / np.pi)
    tray_deg = float(Rotation.from_matrix((inv_g @ rel[:, motion.PART_IDX['M249_Tray']])[:, :3, :3]).magnitude().max() * 180.0 / np.pi)
    chg_cm = float(-(inv_g @ rel[:, motion.PART_IDX['M249_Charge']])[:, 1, 3].min())
    box_cm = float(np.linalg.norm((inv_g @ rel[:, motion.PART_IDX['M249_Box']])[:, :3, 3], axis=-1).max())

    df = np.load(CLIPS_DIR / 'draw_first.npz')['actors'].astype('d')
    df_chg_cm = float(-(motion.inv(df[:, 0]) @ df[:, motion.PART_IDX['M249_Charge']])[:, 1, 3].min())

    sm = np.load(CLIPS_DIR / 'reload_smag.npz')['actors'].astype('d')
    sm_cm = float(np.linalg.norm((motion.inv(sm[:, 0]) @ sm[:, motion.PART_IDX['M249_SideMag']])[:, :3, 3], axis=-1).max())

    bp = np.load(CLIPS_DIR / 'bipod_in.npz')['actors'].astype('d')
    inv_bp = motion.inv(bp[:, 0])
    legA0 = (inv_bp[0] @ bp[0, motion.PART_IDX['M249_BipodLegA']])[:3, :3]
    legA1 = (inv_bp[-1] @ bp[-1, motion.PART_IDX['M249_BipodLegA']])[:3, :3]
    bipod_deg = float(Rotation.from_matrix(legA1 @ legA0.T).magnitude() * 180.0 / np.pi)

    # Gate 3B: Carry Handle articulation & live right-hand grasp lock audit
    ch_audit = {}
    for ck, t0_h, t1_h in [('draw_first', 0.00, 0.38), ('draw', 0.00, 0.38), ('holster', 0.52, 0.85)]:
        npz_c = np.load(CLIPS_DIR / f'{ck}.npz')
        a_c = npz_c['actors'].astype('d'); b_c = npz_c['bones'].astype('d'); t_c = npz_c['t'].astype('d')
        inv_gc = motion.inv(a_c[:, 0])
        ch_rel = inv_gc @ a_c[:, motion.PART_IDX['M249_CarryHandle']]
        ch_deg = float(Rotation.from_matrix(ch_rel[:, :3, :3]).magnitude().max() * 180.0 / np.pi)
        H_live = a_c[:, motion.PART_IDX['M249_CarryHandle']] @ chg.H_REST
        mask = (t_c >= t0_h) & (t_c <= t1_h)
        mid_w = b_c[mask, motion.bidx['middle_01_r'], :3, 3]
        inv_H = motion.inv(H_live[mask])
        mid_in_H = np.einsum('fij,fj->fi', inv_H[:, :3, :3], mid_w) + inv_H[:, :3, 3]
        drift_cm = float(np.linalg.norm(mid_in_H - mid_in_H.mean(0), axis=-1).max())
        dist_bar = float(np.linalg.norm(mid_in_H, axis=-1).mean())
        ch_audit[ck] = dict(
            handle_max_deg=round(ch_deg, 2),
            hold_knuckle_drift_cm=round(drift_cm, 4),
            hold_knuckle_to_bar_cm=round(dist_bar, 2),
        )

    # Gate 4: SuperSprint left-hand clearance from M249 left-side ammo box
    ss = np.load(CLIPS_DIR / 'super_sprint_loop.npz')
    ss_b = ss['bones'].astype('d'); ss_a = ss['actors'].astype('d')
    hl_w = ss_b[:, motion.bidx['hand_l'], :3, 3]
    box_ctr_loc = np.array(motion.parts_meta['parts']['M249_Box']['ctr'] + [1.0])
    box_ctr_w = np.einsum('fij,j->fi', ss_a[:, motion.PART_IDX['M249_Box']], box_ctr_loc)[:, :3]
    ss_hl_to_box_cm = float(np.linalg.norm(hl_w - box_ctr_w, axis=-1).min())

    # Gate 5: Inspect smooth elbow step check (ensure zero PKM-style 22cm pops!)
    insp_checks = {}
    for ik in ('inspect', 'inspect_smag'):
        ib = np.load(CLIPS_DIR / f'{ik}.npz')['bones'].astype('d')
        el_l_step = float(np.linalg.norm(np.diff(ib[:, motion.bidx['lowerarm_l'], :3, 3], axis=0), axis=-1).max())
        hl_step = float(np.linalg.norm(np.diff(ib[:, motion.bidx['hand_l'], :3, 3], axis=0), axis=-1).max())
        insp_checks[ik] = dict(max_hand_l_step_cm=round(hl_step, 3), max_elbow_l_step_cm=round(el_l_step, 3))

    # Gate 6: Audio check
    fire_sources = [a['events'][0]['source'] for a in audio if a['name'].startswith('fire') and a['events']]
    max_peak = max(a['peak'] for a in audio)

    report = dict(
        clips=len(lib['library']),
        total_frames_60hz=sum(r['samples'] for r in lib['library']),
        total_seconds=round(sum(r['duration'] for r in lib['library']), 3),
        max_bone_length_error_pct=round(max_len_err, 5),
        worst_bone_length=list(worst_len),
        max_state_seam_cm=round(max_seam, 4),
        seams=seams,
        mechanisms=dict(
            reload_empty_cover_open_deg=round(cov_deg, 2),
            reload_empty_tray_open_deg=round(tray_deg, 2),
            reload_empty_charge_stroke_cm=round(chg_cm, 2),
            reload_empty_box_drop_cm=round(box_cm, 2),
            draw_first_charge_stroke_cm=round(df_chg_cm, 2),
            reload_smag_pull_cm=round(sm_cm, 2),
            bipod_deploy_deg=round(bipod_deg, 2),
            carry_handle_grasp=ch_audit,
        ),
        inspect_smoothness=insp_checks,
        super_sprint_left_hand_to_box_min_cm=round(ss_hl_to_box_cm, 2),
        audio_tracks=len(audio),
        audio_total_events=sum(len(a['events']) for a in audio),
        audio_max_peak=round(max_peak, 4),
        fire_audio_sources=fire_sources,
    )
    (WORK / 'ReadbackAudit.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf8')
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    run_audit()
