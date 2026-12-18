"""Decode native MW19 `mg_kilo433` (`v_kilo433.mdl`) 100-round heavy drum reload sequences
(`idle`, `reload_drum`, `reload_empty_drum`, `reload_drum_fast`, `reload_empty_drum_fast`)
from the user's local Workshop 2528829149 GMA in place via `Tools/GModMotion/study.py`.

Saves compact decoded world-space trajectories (in R8 Blender cm camera space matching `motion.py`)
into `Work/M4A1_MW19_GMod_20261217/kilo433_drum/` for `reload_drum.py` Stage 3/4 fusion.
"""
from pathlib import Path
import json, os, runpy, sys
import numpy as np
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
PRJ = HERE.parents[1]
JOB = PRJ / 'Work' / HERE.name
OUT = JOB / 'kilo433_drum'
OUT.mkdir(parents=True, exist_ok=True)

AR_GMA = Path(os.environ.get('FPS_GMOD_MW19_AR',
              'E:/SteamLibrary/steamapps/workshop/content/4000/2528829149/gmpublisher.gma'))
GMOD_TOOLS = HERE.parent / 'GModMotion'
sys.path.insert(0, str(GMOD_TOOLS))
sys.path.insert(0, str(HERE))
import motion

SEQS_WANT = ['idle', 'reload_drum', 'reload_empty_drum', 'reload_drum_fast', 'reload_empty_drum_fast']

def fk_world(p_loc, R_loc, parents):
    """Evaluate (F, B, 4, 4) global matrices in Source inches."""
    F, B = p_loc.shape[:2]
    W = np.zeros((F, B, 4, 4), dtype='d')
    W[:, :, 3, 3] = 1.0
    for b in range(B):
        M = np.zeros((F, 4, 4), dtype='d')
        M[:, :3, :3] = R_loc[:, b]
        M[:, :3, 3] = p_loc[:, b]
        M[:, 3, 3] = 1.0
        par = parents[b]
        W[:, b] = M if par < 0 else (W[:, par] @ M)
    return W

def main():
    study_py = GMOD_TOOLS / 'study.py'
    sys.argv = [str(study_py), '--gma', str(AR_GMA), '--class-id', 'mg_kilo433', '--out', str(OUT / 'neutral')]
    m = runpy.run_path(str(study_py))
    I, R_read = m['I'], m['read']
    raw = m['b']
    names = [s.lower() for s in m['names']]
    parents = m['parents']
    bmap = {n: i for i, n in enumerate(names)}
    print(f'Kilo433 bones={len(names)} key_bones=' + str([n for n in names if any(k in n for k in ('gun', 'mag', 'cam', 'bolt', 'charge', 'wrist', 'elbow', 'shoulder'))]))

    meta = dict(
        package=str(AR_GMA),
        class_id='mg_kilo433',
        model=m['meta']['model'],
        model_sha256=m['meta']['model_sha256'],
        names=names,
        parents=parents,
        clips={},
    )

    study_js = json.loads((OUT / 'neutral' / 'study.json').read_text(encoding='utf8'))
    seq_rows = {r['name']: r for r in study_js['sequences']}

    for sname in SEQS_WANT:
        if sname not in seq_rows:
            print(f'SKIP missing {sname}')
            continue
        row = seq_rows[sname]
        rec_info = row['records'][0]
        rec_ix = int(rec_info['record'])
        anim_off = I(184) + 100 * rec_ix
        fps = float(rec_info['fps'])
        frames, rots = [], []
        def collect(x, y):
            frames.append(x)
            rots.append(y)
        m['aggregate'](anim_off, observe_local=collect)
        p_loc = np.array(frames, dtype='d')
        R_loc = np.array(rots, dtype='d')
        W_src = fk_world(p_loc, R_loc, parents)

        # Convert into R8 Blender camera space (+X right, +Y fwd, +Z up, cm) using EXACT motion.basis & motion.camframe!
        W_bl = motion.basis(W_src)
        i_cam = bmap.get('tag_camera', bmap.get('camera', -1))
        cam_bl = motion.camframe(W_src[:, i_cam]) if i_cam >= 0 else np.broadcast_to(motion.mat(motion.CAM), (len(W_src), 4, 4)).copy()

        # Find gun & mag bones
        i_gun = bmap['j_gun']
        mag_bones = [n for n in names if 'mag' in n]
        save_dict = dict(
            fps=np.array([fps], dtype='d'),
            dur=np.array([(len(W_src) - 1) / max(fps, 1.0)], dtype='d'),
            t=np.arange(len(W_src), dtype='d') / max(fps, 1.0),
            gun=W_bl[:, i_gun].astype('f'),
            cam=cam_bl.astype('f'),
        )
        for bn in ('j_wrist_le', 'j_elbow_le', 'j_shoulder_le', 'j_clavicle_le', 'j_wrist_ri', 'j_bolt', 'j_boltrel', 'j_ejectionbolt', 'j_mag1', 'j_mag2', 'j_magrel', 'tag_mag_attach'):
            if bn in bmap:
                save_dict[bn] = W_bl[:, bmap[bn]].astype('f')
        for bn in mag_bones:
            if bn not in save_dict:
                save_dict[bn] = W_bl[:, bmap[bn]].astype('f')

        np.savez_compressed(OUT / f'{sname}.npz', **save_dict)
        dur = float(save_dict['dur'][0])
        meta['clips'][sname] = dict(frames=len(W_src), fps=fps, dur=round(dur, 4), rec=rec_ix, saved_keys=list(save_dict.keys()))
        print(f'SAVED {sname:24s} frames={len(W_src):3d} fps={fps:4.1f} dur={dur:5.3f}s keys={list(save_dict.keys())}')

    (OUT / 'kilo433_meta.json').write_text(json.dumps(meta, indent=2), encoding='utf8')

    # Print detailed timeline analysis of reload_drum & reload_empty_drum relative to idle!
    z_id = np.load(OUT / 'idle.npz')
    gun_id = z_id['gun'][0].astype('d')
    cam_id = z_id['cam'][0].astype('d')
    inv_gid = np.linalg.inv(gun_id)
    inv_cid = np.linalg.inv(cam_id)
    for sname in ('reload_drum', 'reload_empty_drum', 'reload_drum_fast', 'reload_empty_drum_fast'):
        p = OUT / f'{sname}.npz'
        if not p.exists(): continue
        z = np.load(p)
        t = z['t'].astype('d')
        gun = z['gun'].astype('d')
        cam = z['cam'].astype('d')
        print(f'\n=== KILO433 {sname} (dur={t[-1]:.3f}s, {len(t)}f @ {z["fps"][0]:.0f}fps) ===')
        mag_keys = [k for k in z.files if 'mag' in k or 'drum' in k or 'bolt' in k or 'charg' in k]
        print('  mech keys:', mag_keys)
        for fi in range(0, len(t), 3):
            dg = inv_gid @ gun[fi]
            ge = Rotation.from_matrix(dg[:3, :3]).as_euler('xyz', degrees=True)
            gp = dg[:3, 3]
            dc = inv_cid @ cam[fi]
            ce = Rotation.from_matrix(dc[:3, :3]).as_euler('xyz', degrees=True)
            m1_str = ''
            if 'j_mag1' in z.files:
                m1 = (np.linalg.inv(gun[fi]) @ z['j_mag1'][fi].astype('d'))[:3, 3]
                m1_0 = (inv_gid @ z_id['j_mag1'][0].astype('d'))[:3, 3]
                m1_str = f' m1_dp={np.round(m1 - m1_0, 1).tolist()}'
            hl_str = ''
            if 'j_wrist_le' in z.files:
                hl = (np.linalg.inv(gun[fi]) @ z['j_wrist_le'][fi].astype('d'))[:3, 3]
                hl_str = f' hl_g={np.round(hl, 1).tolist()}'
            print(f'  f{fi:03d} ({t[fi]:5.2f}s) gun_dp={np.round(gp,1).tolist()} gun_e={np.round(ge,1).tolist()} cam_e={np.round(ce,1).tolist()}{m1_str}{hl_str}')

if __name__ == '__main__':
    main()
