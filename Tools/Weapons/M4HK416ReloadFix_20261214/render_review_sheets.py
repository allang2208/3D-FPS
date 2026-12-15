"""Blender 5.1 multi-angle Workbench review renderer for M4A1 & HK416 reload verification.

Supports two modes:
  --mode grip_preview : renders solved_mag_grips.json on M4A1 (Factory, Ext40, EnergyMag) & HK416 (Factory, ExtMag)
  --mode clip_compare : renders Before vs After contact sheets from authored 240Hz tracks (grip + slap + return)
"""
import argparse
import gzip
import json
import math
import sys
from pathlib import Path
import numpy as np
import bpy
from mathutils import Vector, Matrix

DIAG = Path(r"F:\FPSGAMEData\ArtProduction\M4HK416ReloadFix_20261214\Diag")
MESH_DIR = DIAG / "Meshes"
TRACK_DIR = DIAG / "Tracks"
SRC_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M4HK416ReloadFix_20261214")
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\M4HK416ReloadFix_20261214\After_Review")
REVIEW_DIR.mkdir(parents=True, exist_ok=True)
HIER = json.loads((DIAG / "hierarchies.json").read_text(encoding="utf-8"))


def q_to_mat(q):
    x, y, z, w = q
    n = math.sqrt(x*x + y*y + z*z + w*w)
    if n < 1e-12:
        return np.eye(3)
    x, y, z, w = x/n, y/n, z/n, w/n
    return np.array([
        [1-2*(y*y+z*z), 2*(x*y-z*w),   2*(x*z+y*w)],
        [2*(x*y+z*w),   1-2*(x*x+z*z), 2*(y*z-x*w)],
        [2*(x*z-y*w),   2*(y*z+x*w),   1-2*(x*x+y*y)],
    ], float)


def pack10_to_mat(p):
    M = np.eye(4)
    M[:3, :3] = q_to_mat(p[3:7]) * np.asarray(p[7:10], float)[None, :]
    M[:3, 3] = p[:3]
    return M


def ue_to_bl(pts):
    # UE is left-handed (X right, -Y forward, Z up); flipping X or Y makes right-handed.
    # Actually keeping (x, -y, z) preserves +X right, +Y forward, +Z up in Blender right-handed space!
    out = pts.copy()
    out[:, 1] = -out[:, 1]
    return out


def setup_scene(res_x=720, res_y=540):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.studio_light = "studio.sl"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_ridge_factor = 0.7
    scene.display.shading.cavity_valley_factor = 0.7
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    world = bpy.data.worlds.new("W")
    scene.world = world
    world.color = (0.14, 0.16, 0.19)

    cam_data = bpy.data.cameras.new("Cam")
    cam_obj = bpy.data.objects.new("Cam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    return scene, cam_obj


def make_mat(name, rgba, rough=0.45, metal=0.1):
    m = bpy.data.materials.new(name)
    m.diffuse_color = rgba
    m.roughness = rough
    m.metallic = metal
    return m


def add_mesh_obj(name, verts_ue, tris, mat):
    # Flip Y for Blender right-handed coords, and reverse triangle winding so normals face outward!
    v_bl = ue_to_bl(np.asarray(verts_ue, np.float32))
    t_arr = np.asarray(tris, np.int32)[:, [0, 2, 1]]
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(v_bl))
    me.vertices.foreach_set("co", v_bl.ravel())
    n_t = len(t_arr)
    me.loops.add(n_t * 3)
    me.loops.foreach_set("vertex_index", t_arr.ravel())
    me.polygons.add(n_t)
    me.polygons.foreach_set("loop_start", np.arange(0, n_t * 3, 3, dtype=np.int32))
    me.polygons.foreach_set("loop_total", np.full(n_t, 3, dtype=np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(n_t, dtype=bool))
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def point_camera(cam_obj, eye_ue, target_ue, vfov_deg=45.0):
    eye = Vector((float(eye_ue[0]), float(-eye_ue[1]), float(eye_ue[2])))
    tgt = Vector((float(target_ue[0]), float(-target_ue[1]), float(target_ue[2])))
    direction = (tgt - eye).normalized()
    rot_quat = direction.to_track_quat("-Z", "Y")
    cam_obj.location = eye
    cam_obj.rotation_euler = rot_quat.to_euler()
    cam_obj.data.sensor_fit = "VERTICAL"
    cam_obj.data.angle_y = math.radians(vfov_deg)
    cam_obj.data.clip_start = 0.5
    cam_obj.data.clip_end = 2000.0


def load_sk(sk_file):
    sk = json.loads((MESH_DIR / sk_file).read_text(encoding="utf-8"))
    pts = np.asarray(sk["positions"], float)
    tris = np.asarray(sk["triangles"], int)
    tm = np.asarray(sk["tri_mats"], int)
    rest_w = np.array([pack10_to_mat(x) for x in sk["rest_world"]], float)
    inv_rest = np.array([np.linalg.inv(m) for m in rest_w], float)
    n_v = len(pts)
    wb = np.zeros((n_v, 4), np.int32)
    wv = np.zeros((n_v, 4), np.float32)
    for vi, ws in enumerate(sk["weights"]):
        if not ws:
            continue
        tot = sum(w[1] for w in ws[:4])
        for j, (bi, w) in enumerate(ws[:4]):
            wb[vi, j] = bi
            wv[vi, j] = w / max(1e-8, tot)
    return sk, pts, tris, tm, rest_w, inv_rest, wb, wv


def skin_verts(pts, wb, wv, W, inv_rest):
    D = np.einsum("bij,bjk->bik", W, inv_rest)
    out = np.zeros_like(pts)
    for j in range(4):
        Dj = D[wb[:, j]]
        pj = np.einsum("nij,nj->ni", Dj[:, :3, :3], pts) + Dj[:, :3, 3]
        out += wv[:, j : j + 1] * pj
    return out


def split_sk_parts(sk, tris, tm, mag_sub, hand_subs):
    slots = sk["slots"]
    mag_sids = {i for i, s in enumerate(slots) if mag_sub.lower() in s.lower()}
    hand_sids = {i for i, s in enumerate(slots) if any(h.lower() in s.lower() for h in hand_subs)}
    mag_mask = np.isin(tm, list(mag_sids))
    hand_mask = np.isin(tm, list(hand_sids))
    gun_mask = ~(mag_mask | hand_mask)
    return tris[hand_mask], tris[mag_mask], tris[gun_mask]


def render_grip_preview(sol_path, out_dir):
    sols = json.loads(Path(sol_path).read_text(encoding="utf-8"))
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    configs = [
        ("M4A1", "SK_M4_V9.json", "M4", "Magazine", ["Manny"], [
            ("Factory", None),
            ("ExtMag40", "SM_M4_ExtMag40.json"),
            ("EnergyMag", "SM_M4_EnergyMag.json"),
        ]),
        ("HK416", "SK_HK416_V9.json", "HK416", "Magazine", ["Skin"], [
            ("Factory", None),
            ("ExtMag", "SM_HK416_ExtMag.json"),
        ]),
    ]
    for wname, sk_file, hkey, mag_sub, hand_subs, mag_variants in configs:
        sol = sols[wname]
        sk, pts, tris, tm, rest_w, inv_rest, wb, wv = load_sk(sk_file)
        ni = {b: i for i, b in enumerate(sk["bones"])}
        parents = sk["parents"]
        rest_local = np.array([pack10_to_mat(x) for x in HIER[hkey]["rest_local"]], float)

        # Build posed W in mag-rest space (gun at rest, left hand in solved wrap!)
        W = rest_w.copy()
        M_hand = pack10_to_mat(sol["hand_in_mag_rest_pack10"])
        hi = ni["hand_l"]
        W[hi] = M_hand
        D_hand = M_hand @ inv_rest[hi]
        for b in ("lowerarm_l", "lowerarm_twist_01_l", "lowerarm_twist_02_l"):
            if b in ni:
                W[ni[b]] = D_hand @ rest_w[ni[b]]
        finger_quats = sol["finger_locals_quat"]
        for bi, bn in enumerate(sk["bones"]):
            if bn in finger_quats:
                L = rest_local[bi].copy()
                L[:3, :3] = q_to_mat(finger_quats[bn])
                W[bi] = W[parents[bi]] @ L

        posed_pts = skin_verts(pts, wb, wv, W, inv_rest)
        hand_tris, mag_tris, gun_tris = split_sk_parts(sk, tris, tm, mag_sub, hand_subs)

        # Keep only left-hand/forearm verts (filter out right arm if desired, or keep both)
        # Compute magazine center for camera framing
        mag_center = posed_pts[np.unique(mag_tris)].mean(axis=0)
        hand_center = M_hand[:3, 3]
        focus = 0.65 * mag_center + 0.35 * hand_center

        for mlabel, sm_file in mag_variants:
            scene, cam = setup_scene(720, 540)
            m_skin = make_mat("Skin", (0.76, 0.58, 0.48, 1.0), rough=0.55, metal=0.0)
            m_mag = make_mat("Mag", (0.85, 0.72, 0.24, 1.0), rough=0.40, metal=0.25)
            m_gun = make_mat("Gun", (0.28, 0.31, 0.36, 1.0), rough=0.35, metal=0.6)

            add_mesh_obj("Hands", posed_pts, hand_tris, m_skin)
            add_mesh_obj("Gun", posed_pts, gun_tris, m_gun)
            if sm_file is None:
                add_mesh_obj("Mag", posed_pts, mag_tris, m_mag)
            else:
                sm = json.loads((MESH_DIR / sm_file).read_text(encoding="utf-8"))
                add_mesh_obj("Mag", sm["positions"], sm["triangles"], m_mag)

            views = [
                ("left",  focus + np.array([-22.0,  6.0,  -2.0]), focus, 40.0),
                ("right", focus + np.array([ 22.0, -5.0,  -2.0]), focus, 40.0),
                ("front", focus + np.array([  3.0,-24.0,  -2.0]), focus, 40.0),
                ("fp",    np.array([0.0, 10.0, 5.0]), focus + np.array([0.0, -4.0, 1.0]), 55.0),
            ]
            for vname, eye, tgt, fov in views:
                point_camera(cam, eye, tgt, fov)
                out_png = out_dir / f"GripPreview_{wname}_{mlabel}_{vname}.png"
                scene.render.filepath = str(out_png)
                bpy.ops.render.render(write_still=True)
            print(f"RENDERED GripPreview {wname}_{mlabel}", flush=True)


def local_to_world_frame(local_frame, parents):
    B = len(local_frame)
    W = np.zeros((B, 4, 4), float)
    for b in range(B):
        L = pack10_to_mat(local_frame[b])
        p = parents[b]
        W[b] = L if p < 0 else (W[p] @ L)
    return W


def render_clip_compare(clip_specs_path, out_dir):
    """Render full animated frame reviews (FP + Left + Right) for authored clips."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    specs = json.loads(Path(clip_specs_path).read_text(encoding="utf-8"))
    sk_cache = {}
    for spec in specs:
        wname = spec["weapon"]
        sk_file = spec["sk_file"]
        hkey = spec["hier_key"]
        if sk_file not in sk_cache:
            sk_cache[sk_file] = load_sk(sk_file)
        sk, pts, tris, tm, rest_w, inv_rest, wb, wv = sk_cache[sk_file]
        hand_tris, mag_tris, gun_tris = split_sk_parts(sk, tris, tm, spec["mag_sub"], spec["hand_subs"])
        parents = HIER[hkey]["parents"]
        ni = {b: i for i, b in enumerate(HIER[hkey]["names"])}
        mag_bi = ni["WPN_SOCKET_Magazine"]
        hl_bi = ni["hand_l"]
        wr_bi = ni["WPN_root"]

        tr = json.load(gzip.open(spec["track_gz"], "rt", encoding="utf-8"))
        fps = tr["fps"]
        sm_data = json.loads((MESH_DIR / spec["static_mag"]).read_text(encoding="utf-8")) if spec.get("static_mag") else None

        for f60 in spec["frames_f60"]:
            k = min(len(tr["local"]) - 1, max(0, int(round(f60 / 60.0 * fps))))
            W = local_to_world_frame(tr["local"][k], parents)
            posed_pts = skin_verts(pts, wb, wv, W, inv_rest)

            scene, cam = setup_scene(720, 540)
            m_skin = make_mat("Skin", (0.76, 0.58, 0.48, 1.0), rough=0.55, metal=0.0)
            m_mag = make_mat("Mag", (0.85, 0.72, 0.24, 1.0), rough=0.40, metal=0.25)
            m_gun = make_mat("Gun", (0.28, 0.31, 0.36, 1.0), rough=0.35, metal=0.6)

            add_mesh_obj("Hands", posed_pts, hand_tris, m_skin)
            add_mesh_obj("Gun", posed_pts, gun_tris, m_gun)
            if sm_data is None:
                add_mesh_obj("Mag", posed_pts, mag_tris, m_mag)
            else:
                D_mag = W[mag_bi] @ inv_rest[mag_bi]
                sm_p = np.asarray(sm_data["positions"], float)
                sm_posed = sm_p @ D_mag[:3, :3].T + D_mag[:3, 3]
                add_mesh_obj("Mag", sm_posed, sm_data["triangles"], m_mag)

            hl_p = W[hl_bi, :3, 3]
            wr_p = W[wr_bi, :3, 3]
            mg_p = W[mag_bi, :3, 3]
            # Focus on hand/mag for grip frames, or hand/receiver for slap frames
            focus = 0.5 * hl_p + 0.5 * (wr_p if f60 >= 105 else mg_p)

            views = [
                ("fp", np.array([0.0, 10.0, 5.0]), np.array([0.0, -90.0, 5.0]), 75.0),
                ("left", focus + np.array([-24.0, 6.0, 2.0]), focus, 42.0),
            ]
            if f60 < 105:
                views.append(("right", focus + np.array([22.0, -4.0, 0.0]), focus, 42.0))
            for vname, eye, tgt, fov in views:
                point_camera(cam, eye, tgt, fov)
                out_png = out_dir / f"{spec['tag']}_f{f60:03d}_{vname}.png"
                scene.render.filepath = str(out_png)
                bpy.ops.render.render(write_still=True)
            print(f"RENDERED {spec['tag']} f60={f60}", flush=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", required=True, choices=("grip_preview", "clip_compare"))
    ap.add_argument("--specs", default="")
    ap.add_argument("--sol", default=str(SRC_DIR / "solved_mag_grips.json"))
    ap.add_argument("--out-dir", default=str(REVIEW_DIR))
    args = ap.parse_args(argv)
    if args.mode == "grip_preview":
        render_grip_preview(args.sol, args.out_dir)
    else:
        render_clip_compare(args.specs, args.out_dir)


if __name__ == "__main__":
    main()
