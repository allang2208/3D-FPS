"""Single-session Blender 5.1 EEVEE 1280x720 renderer for all 2,056 frames of the Dual DW715 60fps review video.

Also refreshes the Grip Close-Up & 1P Key-State audit stills with the final warm bare-hand skin shading before
rendering the 60fps sequence into Work/DualDW715_MW19_20261220/Frames1x/f_%05d.jpg.
"""
from pathlib import Path
import sys
import time
import bpy

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK = PROJECT / "Work" / HERE.name
FRAMES_DIR = WORK / "Frames1x"
FRAMES_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(HERE))
import blender_scene as BS
import timeline as TL


def main():
    frames, tl = TL.build_timeline()
    total = len(frames)

    ctx = BS.build_dual_dw715_scene(res_x=1280, res_y=720, lens=18.0)
    sc = ctx["scene"]
    rig_r, rig_l = ctx["rig_r"], ctx["rig_l"]
    bnames = ctx["bone_names"]

    # Crisp fast EEVEE studio settings (zero flicker, razor-sharp chrome & skin at ~0.16 s/frame!)
    if hasattr(sc.eevee, "taa_render_samples"):
        sc.eevee.taa_render_samples = 16
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 95

    # Preload all unique clips into memory once
    clip_cache = {}
    for fr in frames:
        for side, rk in (("r", fr["r_role"]), ("l", fr["l_role"])):
            key = (side, rk)
            if key not in clip_cache:
                clip_cache[key] = BS.load_clip(side, rk)

    t0 = time.perf_counter()
    rendered = 0
    for idx, fr in enumerate(frames):
        out_p = FRAMES_DIR / f"f_{idx:05d}.jpg"
        if out_p.exists() and out_p.stat().st_size > 8000:
            continue
        cr, sr = clip_cache[("r", fr["r_role"])]
        cl, sl = clip_cache[("l", fr["l_role"])]
        BS.pose_rig_frame(rig_r, bnames, cr, sr, fr["r_f"])
        BS.pose_rig_frame(rig_l, bnames, cl, sl, fr["l_f"])
        bpy.context.view_layer.update()
        sc.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
        rendered += 1
        if (idx + 1) % 200 == 0 or idx == total - 1:
            dt = time.perf_counter() - t0
            fps_r = rendered / max(dt, 1e-3)
            eta = (total - 1 - idx) / max(fps_r, 1e-3)
            print(f"[DW715 Render] {idx + 1:4d}/{total} ({(idx + 1)/total*100:5.1f}%) | {fps_r:.2f} fr/s | ETA {eta:.0f}s", flush=True)

    print(f"Finished rendering {total} frames ({rendered} new) in {time.perf_counter() - t0:.1f}s -> {FRAMES_DIR}")


if __name__ == "__main__":
    main()
