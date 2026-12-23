"""Single-session Blender 5.1 EEVEE GPU Renderer for QJB-201 Wave 2 Review (R1):
Supports `--stills-only` for fast 20-second contact audit inspection BEFORE full 1x & 0.5x video rendering!
Renders:
  1. High-res Hero, Closeups (6), 3-Feed Reloads Showcase (9: Cloth Pouch + 40-rd Mag + 75-rd Drum + Right-Lower BoltCatch!),
     and Keyframes Audit (12) PNG plates!
  2. All 28 clips at 30 fps (1152x648, 12 EEVEE samples) into Work/LMG201_MW19_GMod_20261222/_frames_1x/
  3. True 60 Hz 0.5x slow-motion highlights (all 3 reloads + draw_first + fire + bipod + super_sprint + inspect + melee)
     into Work/LMG201_MW19_GMod_20261222/_frames_slow/!
"""
from pathlib import Path
import sys, json, time
import bpy
import numpy as np

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / "Work" / TOOL.name
OUT = WORK / "Animation"
CLIPS_DIR = OUT / "Poses"

F1X_DIR = WORK / "_frames_1x"
FSL_DIR = WORK / "_frames_slow"
FST_DIR = WORK / "_frames_stills"
for d in (F1X_DIR, FSL_DIR, FST_DIR):
    d.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(TOOL))
import blender_stage as BS

RATE = 30
W, H = 1152, 648

SLOW_PICKS = [
    ("draw_first",         0.50, 78.0),
    ("draw",               0.50, 78.0),
    ("holster",            0.50, 78.0),
    ("fire",               0.25, 78.0),
    ("reload_cloth",       0.50, 80.0),
    ("reload_cloth_empty", 0.50, 80.0),
    ("reload",             0.50, 80.0),
    ("reload_empty",       0.50, 80.0),
    ("reload_drum",        0.50, 80.0),
    ("reload_empty_drum",  0.50, 80.0),
    ("inspect",            0.50, 82.0),
    ("super_sprint_loop",  0.50, 82.0),
    ("bipod_in",           0.50, 80.0),
    ("melee",              0.50, 80.0),
]


def deform_batch(dst_arr, ref_v, wts, bind_inv):
    skin = dst_arr @ bind_inv
    N = len(dst_arr)
    y = np.empty((N, len(ref_v), 3), dtype=np.float32)
    for f in range(N):
        mix = (wts @ skin[f, :, :3, :].reshape(-1, 12)).reshape(-1, 3, 4)
        y[f] = np.einsum("nij,nj->ni", mix[:, :, :3], ref_v) + mix[:, :, 3]
    return y


def clip_fov(k, sec_num):
    if k in ("aim_idle", "fire_ads"): return 62.0
    if k in ("inspect", "super_sprint_in", "super_sprint_loop", "super_sprint_out"): return 82.0
    if k.startswith("reload") or sec_num >= 5: return 80.0
    return 78.0


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    stills_only = "--stills-only" in argv
    t0 = time.time()

    lib = json.loads((OUT / "Library.json").read_text(encoding="utf8"))
    bind_npz = np.load(OUT / "Bind.npz")
    ref_v = bind_npz["vertices"].astype("d")
    wts = bind_npz["weights"].astype("d")
    bind_inv = np.linalg.inv(bind_npz["bind"].astype("d"))
    mscale = float(lib["calibration"]["model_scale"])
    rows = {r["name"]: r for r in lib["library"]}
    groups = lib["groups"]

    ctx = BS.build_qjb201_scene(res_x=W, res_y=H, samples=12, model_scale=mscale)
    sc = ctx["scene"]

    def load_frame(ck, t_sec):
        npz = np.load(CLIPS_DIR / f"{ck}.npz")
        b = npz["bones"].astype("d"); a = npz["actors"].astype("d"); v = npz["vis_parts"]
        idx = int(np.clip(round(t_sec * 60.0), 0, len(b) - 1))
        pt = deform_batch(b[idx:idx + 1], ref_v, wts, bind_inv)[0]
        return pt, a[idx], v[idx]

    # 1. High-res Audit Stills (always rendered first!)
    if hasattr(sc.eevee, "taa_render_samples"):
        sc.eevee.taa_render_samples = 24
    sc.render.image_settings.file_format = "PNG"

    sc.render.resolution_x = 1280; sc.render.resolution_y = 720
    pt0, a0, v0 = load_frame("idle", 0.0)
    BS.apply_frame(ctx, pt0, a0, fov=78.0, vis_flags=v0)
    sc.render.filepath = str(FST_DIR / "QJB201_Hero.png")
    bpy.ops.render.render(write_still=True)

    sc.render.resolution_x = 640; sc.render.resolution_y = 360
    body0 = a0[0]
    def g_pt(v):
        return (body0 @ np.append(np.array(v, dtype="d") * mscale, 1.0))[:3]

    pt_ads, a_ads, v_ads = load_frame("aim_idle", 0.0)
    pt_chg, a_chg, v_chg = load_frame("reload_cloth_empty", 6.38)
    body_chg = a_chg[0]
    def g_chg(v):
        return (body_chg @ np.append(np.array(v, dtype="d") * mscale, 1.0))[:3]

    closeups = [
        ("close_00", pt0,    a0,    78.0, None,                                                            v0),
        ("close_01", pt_ads, a_ads, 62.0, None,                                                            v_ads),
        ("close_02", pt0,    a0,    42.0, BS.look_at_cam(g_pt([17.0, -3.0, -2.5]), g_pt([0.0, 2.0, -3.0])), v0),
        ("close_03", pt0,    a0,    42.0, BS.look_at_cam(g_pt([-19.0, 22.0, 4.5]), g_pt([-1.0, 31.0, 2.5])), v0),
        ("close_04", pt0,    a0,    42.0, BS.look_at_cam(g_pt([ 19.0, 24.0, 2.5]), g_pt([ 0.0, 31.0, 2.5])), v0),
        ("close_05", pt_chg, a_chg, 42.0, BS.look_at_cam(g_chg([ 17.0, 16.0, 20.0]), g_chg([ 4.5, 11.0, 1.0])), v_chg),
    ]
    for fn, pt, act, fov, cc, vis in closeups:
        BS.apply_frame(ctx, pt, act, fov=fov, custom_cam=cc, vis_flags=vis)
        sc.render.filepath = str(FST_DIR / f"{fn}.png")
        bpy.ops.render.render(write_still=True)

    # 3-Feed Reload Showcase 3x3:
    # Row 1: 150-rd Cordura Pouch + 14-Cell Belt (Open Forward Lid / Swap Pouch / Lay Belt)
    # Row 2: 40-rd Curved Mag (Unlatch / Insert Fresh / Right-Lower WPN_BoltCatch Rack)
    # Row 3: 75-rd Single Circular Drum (Tactical Drum Wrap / Empty Knockout Drop / Right-Lower WPN_BoltCatch Rack)
    rel_specs = [
        ("reload_cloth",       1.20, 80.0),
        ("reload_cloth",       2.95, 80.0),
        ("reload_cloth",       4.20, 80.0),
        ("reload",             1.30, 80.0),
        ("reload_empty",       1.40, 80.0),
        ("reload_empty",       2.50, 80.0),
        ("reload_drum",        1.52, 80.0),
        ("reload_empty_drum",  0.72, 80.0),
        ("reload_cloth_empty", 6.38, 80.0),
    ]
    for i, (ck, ts, fov) in enumerate(rel_specs):
        pt, act, vis = load_frame(ck, ts)
        BS.apply_frame(ctx, pt, act, fov=fov, vis_flags=vis)
        sc.render.filepath = str(FST_DIR / f"rel_{i:02d}.png")
        bpy.ops.render.render(write_still=True)

    # 12 Keyframes Audit (4x3)
    kf_specs = [
        ("draw_first",         1.20, 78.0),
        ("idle",               0.00, 78.0),
        ("aim_idle",           0.00, 62.0),
        ("fire",               0.05, 78.0),
        ("reload_cloth",       1.30, 80.0),
        ("reload_empty",       1.65, 80.0),
        ("reload_empty_drum",  0.72, 80.0),
        ("inspect",            2.50, 82.0),
        ("sprint_loop",        0.80, 80.0),
        ("super_sprint_loop",  0.80, 82.0),
        ("bipod_in",           0.55, 80.0),
        ("melee",              0.42, 80.0),
    ]
    for i, (ck, ts, fov) in enumerate(kf_specs):
        pt, act, vis = load_frame(ck, ts)
        BS.apply_frame(ctx, pt, act, fov=fov, vis_flags=vis)
        sc.render.filepath = str(FST_DIR / f"kf_{i:02d}.png")
        bpy.ops.render.render(write_still=True)

    print(f"STILLS_ALL_OK elapsed={time.time()-t0:.1f}s", flush=True)
    if stills_only:
        return

    # 2. Full 28 clips @ 30fps (1x) + 14 slow-mo clips @ 0.5x/0.25x
    sc.render.resolution_x = W; sc.render.resolution_y = H
    if hasattr(sc.eevee, "taa_render_samples"):
        sc.eevee.taa_render_samples = 10
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 94

    for sec_num, (sec_key, items) in enumerate(groups.items(), 1):
        for k in items:
            r = rows[k]
            npz = np.load(CLIPS_DIR / f"{k}.npz")
            b_arr = npz["bones"].astype("d"); a_arr = npz["actors"].astype("d"); v_arr = npz["vis_parts"]
            fov = clip_fov(k, sec_num)
            count = max(2, round(r["duration"] * RATE))
            ids = np.minimum(len(b_arr) - 1, np.round(np.linspace(0, len(b_arr) - 1, count)).astype(int))
            pts = deform_batch(b_arr[ids], ref_v, wts, bind_inv)
            for j, idx in enumerate(ids):
                BS.apply_frame(ctx, pts[j], a_arr[idx], fov=fov, vis_flags=v_arr[idx])
                sc.render.filepath = str(F1X_DIR / f"{k}_{j:04d}.jpg")
                bpy.ops.render.render(write_still=True)
            print(f"1X {sec_key} {k:22s} frames={count:3d} elapsed={time.time()-t0:6.1f}s", flush=True)

    for k, spd, fov in SLOW_PICKS:
        r = rows[k]
        npz = np.load(CLIPS_DIR / f"{k}.npz")
        b_arr = npz["bones"].astype("d"); a_arr = npz["actors"].astype("d"); v_arr = npz["vis_parts"]
        count = max(2, round(r["duration"] / spd * RATE))
        ids = np.minimum(len(b_arr) - 1, np.round(np.linspace(0, len(b_arr) - 1, count)).astype(int))
        pts = deform_batch(b_arr[ids], ref_v, wts, bind_inv)
        for j, idx in enumerate(ids):
            BS.apply_frame(ctx, pts[j], a_arr[idx], fov=fov, vis_flags=v_arr[idx])
            sc.render.filepath = str(FSL_DIR / f"{k}_{j:04d}.jpg")
            bpy.ops.render.render(write_still=True)
        print(f"SLOW {k:22s} {spd}x frames={count:3d} elapsed={time.time()-t0:6.1f}s", flush=True)

    print(f"FILM_ALL_DONE total_elapsed={time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
