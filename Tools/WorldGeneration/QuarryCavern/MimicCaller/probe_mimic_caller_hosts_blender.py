"""Blender 5.1 probe: rank candidate host rooms / lateral sides / mouth stations for the mimicCaller grotto.
Run: blender --background --factory-startup --python-exit-code 1 --python probe_mimic_caller_hosts_blender.py -- M12,M17,...
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mimic_caller_core as C  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
CODES = argv[0].split(",") if argv else ["M12", "M16", "M17", "M23", "M25", "M3", "M18", "M22", "M24", "M26"]


def load_fbx_verts_ue(path: Path) -> np.ndarray:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path))
    out = []
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH":
            continue
        mw = obj.matrix_world
        for v in obj.data.vertices:
            p = mw @ v.co
            out.append((p.x * 100.0, -p.y * 100.0, p.z * 100.0))
    return np.array(out, dtype=np.float32) if out else np.zeros((0, 3), np.float32)


def bezier_path(exit_pt, exit_yaw):
    ex, ey = exit_pt[0], exit_pt[1]
    yr = math.radians(exit_yaw)
    if abs(math.sin(yr)) < 1e-3:
        ctrl = (ex * 0.5, 0.0)
    else:
        t = ey / math.sin(yr)
        ctrl = (ex - t * math.cos(yr), 0.0)

    def at(t):
        a = (1 - t) ** 2
        b = 2 * (1 - t) * t
        c = t * t
        p = (b * ctrl[0] + c * ex, b * ctrl[1] + c * ey)
        d = (2 * (1 - t) * (ctrl[0]) + 2 * t * (ex - ctrl[0]), 2 * (1 - t) * (ctrl[1]) + 2 * t * (ey - ctrl[1]))
        h = math.atan2(d[1], d[0])
        return p, h
    return at


KIT_BB_PRINTED: set = set()


def main():
    t0 = time.time()
    caps = C.capture_rooms(set(CODES))
    cat = json.loads(C.CATALOG.read_text(encoding="utf-8"))
    rooms = {r["code"]: r for r in cat["small_rooms"]}
    results = []
    for code in CODES:
        cp = caps[code]
        rm = rooms[code]
        sdf, fl, ex_pt, seed = cp["sdf"], cp["fl"], cp["exit_pt"], cp["seed"]
        kit = load_fbx_verts_ue(C.ROOMS_V2 / f"SM_CAV_T_{code}_Kit.fbx")
        his = [(i["loc"], h["mesh"].split("/")[-1]) for h in rm["his_instances"] for i in h["instances"]]
        waters = []
        for m in rm["meshes"]:
            if "water" in m["label"].lower() and "Clearwater" in m["mesh"]:
                hx, hy = m["scale"][0] * 21200.0 * 0.5, m["scale"][1] * 21200.0 * 0.5
                waters.append((m["loc"], m["rot_pyr"][1], hx, hy))
        path = bezier_path(ex_pt, cp["exit_yaw"])
        for side, sgn in (("L", -1.0), ("R", 1.0)):
            best = None
            cands = []
            for tt, yoff in [(a, b) for a in np.arange(0.26, 0.75, 0.02) for b in (-18.0, -9.0, 0.0, 9.0, 18.0)]:
                (px, py), h = path(float(tt))
                h = h + math.radians(yoff) * sgn
                # out_dir = path heading rotated by -90 deg (L, -Y side) / +90 deg (R, +Y side) in UE XY
                od = (-math.sin(h) * sgn, math.cos(h) * sgn)
                fz_est = float(fl(px, py)[0])
                m = C.solve_wall((px, py), od, fz_est + 115.0, sdf, ex_pt, seed)
                if m is None:
                    continue
                fz = float(fl(m[0] - od[0] * 95.0, m[1] - od[1] * 95.0)[0])
                m2 = C.solve_wall((px, py), od, fz + 115.0, sdf, ex_pt, seed)
                if m2 is not None:
                    m = m2
                d_en = math.hypot(m[0], m[1])
                d_ex = math.hypot(m[0] - ex_pt[0], m[1] - ex_pt[1])
                for bs in (1.0, -1.0):
                    g = C.GrottoSpec(m, od, fz, bend_sign=bs, seed=seed)
                    P, _ = g.air_samples()
                    dr = C.eval_disp(P[:, 0], P[:, 1], P[:, 2], sdf, ex_pt, seed)
                    barrier = float(dr.min())
                    # kit conflicts
                    n_kit = 0
                    n_app = 0
                    if len(kit):
                        ku, kv = g.to_local(kit[:, 0], kit[:, 1])
                        dg = g.grotto_sdf_local(ku, kv, kit[:, 2])
                        app = (ku > -95.0) & (ku < 30.0) & (np.abs(kv) < 205.0) & (kit[:, 2] < fz + 340.0)
                        emb = (dg < 12.0) & (ku > -80.0)
                        n_kit = int(emb.sum())
                        n_app = int((app & ~emb).sum())
                    n_his = sum(1 for (loc, nm) in his if math.hypot(loc[0] - m[0], loc[1] - m[1]) < 300.0)
                    his_names = sorted({nm for (loc, nm) in his if math.hypot(loc[0] - m[0], loc[1] - m[1]) < 300.0})
                    w_clear = 9999.0
                    for (wl, wy, hx, hy) in waters:
                        for (au, av) in ((0.0, 0.0), (-150.0, 0.0), (-250.0, 0.0), (-150.0, -130.0), (-150.0, 130.0)):
                            ax, ay = g.to_room(au, av)
                            c, s_ = math.cos(math.radians(-wy)), math.sin(math.radians(-wy))
                            lx = (ax - wl[0]) * c - (ay - wl[1]) * s_
                            ly = (ax - wl[0]) * s_ + (ay - wl[1]) * c
                            dxw, dyw = max(0.0, abs(lx) - hx), max(0.0, abs(ly) - hy)
                            w_clear = min(w_clear, math.hypot(dxw, dyw))
                    app_z = [float(fl(*g.to_room(au, av))[0]) for au in (-250.0, -150.0, -60.0) for av in (-120.0, 0.0, 120.0)]
                    flat = max(abs(z - fz) for z in app_z)
                    ok = (barrier >= 165.0 and d_en >= 650.0 and d_ex >= 650.0 and n_kit == 0 and n_app == 0 and w_clear >= 120.0 and flat <= 45.0)
                    if len(kit) and code not in KIT_BB_PRINTED:
                        KIT_BB_PRINTED.add(code)
                        print(f"[KIT-BB] {code} n={len(kit)} min={kit.min(0).round(0).tolist()} max={kit.max(0).round(0).tolist()}", flush=True)
                    score = min(barrier, 300.0) - 5.0 * n_his - flat - 0.5 * n_app - 4.0 * n_kit - (0 if ok else 1000)
                    rec = {"t": round(float(tt), 2), "mouth": [round(m[0], 1), round(m[1], 1), round(fz, 1)],
                           "out_dir": [round(od[0], 4), round(od[1], 4)], "bend": bs, "barrier_sdf": round(barrier, 1),
                           "d_entry": round(d_en, 1), "d_exit": round(d_ex, 1), "kit_embedded": n_kit, "kit_approach": n_app, "yoff": yoff, "his_300": n_his,
                           "his_names": his_names, "water_clear": round(w_clear, 1), "approach_flat_dz": round(flat, 1),
                           "ok": ok, "score": round(score, 1)}
                    cands.append(rec)
            cands.sort(key=lambda r: -r["score"])
            best = cands[0] if cands else None
            results.append({"room": code, "side": side, "best": best, "top": cands[:6]})
            for r in cands[:3]:
                print(f"[PROBE] {code}{side}: {json.dumps(r)}", flush=True)
    out = C.WORK_DIR / "probe_hosts.json"
    out.write_text(json.dumps(results, indent=1), encoding="utf-8")
    print(f"PROBE_DONE {len(results)} in {time.time() - t0:.1f}s -> {out}", flush=True)


if __name__ == "__main__":
    main()
