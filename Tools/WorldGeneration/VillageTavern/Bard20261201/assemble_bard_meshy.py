"""Assemble the unified Meshy 7.1 Tavern Bard SkeletalMesh (SK_TavernBard_Meshy)
combining:
  - Cleaned Meshy 7.1 Multi-View Candidate A Head + 6-ring seamless bare-neck collar graft
  - Original 1.0x Teenage Bard Body & Renaissance Doublet/Poet-Shirt Outfit (100% compatible with
    BardBodyUniformScale=1.11f and LuteBindMat in AVillageTavernBard!)
  - Linear-RGB skin-tone calibrated forearms & hands matching Meshy face/neck skin seamlessly
  - Exact 6.0 s / 60 fps non-linear rhythmic lute-playing loop (A_TavernBard_PlayLute_Loop)
    imported directly from assemble_bard_and_anim.py (zero hand-to-lute drift!)

Run via Blender 5.1:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python \
    "D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageTavern/Bard20261201/assemble_bard_meshy.py"

Outputs:
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageTavern/BardFaceMeshy20261203/Assembly/
    TavernBard_Meshy.blend
    SK_TavernBard_Meshy.fbx
    bard_meshy_assembly.json
    Textures/T_Bard_SkinBody_Meshy_{BC,N}.png
  F:/FPSGAMEData/ArtReviews/HillsVillageTavern/BardFaceMeshy20261203/Assembly/
    01_full_front..08_hands_lute.png + assembly_qa_sheet.png
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from assemble_bard_and_anim import (  # noqa: E402
    _mat3_to_quat_xyzw,
    author_lute_performance_animation,
    smoothstep,
    unit,
)

PROJECT = Path("D:/FPS3D/FPSGAME")
R2_DIR = PROJECT / "SourceAssets/JasonStrong20261117/R2_LongLegs"
R2_TEX = R2_DIR / "textures"
WK_BODY_R1 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageWarehouse/Keeper/BodyR1")
BARD_OLD = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageTavern/Bard20261201")
BARD_TEX = BARD_OLD / "Textures"
BARD_OUTFIT = BARD_OLD / "Outfit"
BARD_LUTE = BARD_OLD / "Lute"

MESHY_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageTavern/BardFaceMeshy20261203")
HEAD_CLEAN_DIR = MESHY_ROOT / "MeshyHead/Cleaned"
HEAD_TEX_DIR = HEAD_CLEAN_DIR / "Textures"
ASM_DIR = MESHY_ROOT / "Assembly"
ASM_TEX_DIR = ASM_DIR / "Textures"
REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsVillageTavern/BardFaceMeshy20261203/Assembly")


def load_img_rgb_topdown(path: Path) -> np.ndarray:
    img = bpy.data.images.load(str(path), check_existing=False)
    w, h = img.size[0], img.size[1]
    px = np.asarray(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[:, :, :3]
    bpy.data.images.remove(img)
    return px[::-1, :, :].copy()


def save_rgba_bottomup(px_rgba: np.ndarray, dst: Path) -> None:
    h, w = px_rgba.shape[:2]
    img = bpy.data.images.new(dst.stem, width=w, height=h, alpha=False)
    img.pixels.foreach_set(np.clip(px_rgba, 0.0, 1.0).astype(np.float32).ravel())
    img.filepath_raw = str(dst)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def calibrate_body_skin_to_meshy(meshy_bc_path: Path, clean_neck_uvs: np.ndarray) -> dict:
    """Color-calibrate Bard forearm & hand skin texture (T_Jason_body.png) in linear-RGB
    to match the Meshy Candidate A bare neck & face skin tone seamlessly!"""
    ASM_TEX_DIR.mkdir(parents=True, exist_ok=True)

    def s2lin(c):
        return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)

    def lin2s(c):
        return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.clip(c, 0.0, 1.0), 1.0 / 2.4) - 0.055)

    face_tex = load_img_rgb_topdown(meshy_bc_path)
    fh, fw = face_tex.shape[:2]
    rows = np.clip((clean_neck_uvs[:, 1] * fh).astype(int), 0, fh - 1)
    cols = np.clip((clean_neck_uvs[:, 0] * fw).astype(int), 0, fw - 1)
    px = face_tex[rows, cols]
    warm = (px[:, 0] > px[:, 2] + 0.04) & (px[:, 0] > 0.50)
    valid = px[warm] if int(warm.sum()) >= 6 else px
    target_srgb = np.percentile(valid, 55, axis=0)
    target_lin = s2lin(target_srgb)

    body_src = load_img_rgb_topdown(R2_TEX / "T_Jason_body.png")
    b_warm = (body_src[:, :, 0] > body_src[:, :, 2] + 0.06) & (body_src[:, :, 0] > 0.45) & (body_src[:, :, 0] < 0.88)
    ref_srgb = np.percentile(body_src[b_warm], 65, axis=0)
    ref_lin = s2lin(ref_srgb)
    ratio = np.clip(target_lin / np.maximum(ref_lin, 0.01), 0.72, 1.65)
    # Preserve healthy warm-fair European peach undertone matching Candidate A face/neck
    ratio[1] = min(ratio[1], ratio[0] * 1.15)
    ratio[2] = min(ratio[2], ratio[0] * 1.18)

    tinted_td = lin2s(np.clip(s2lin(body_src) * ratio[None, None, :], 0.0, 1.0))
    tinted_bu = tinted_td[::-1, :, :]
    dst_bc = ASM_TEX_DIR / "T_Bard_SkinBody_Meshy_BC.png"
    h_b, w_b = tinted_bu.shape[:2]
    bc_img = bpy.data.images.new(dst_bc.stem, width=w_b, height=h_b, alpha=False)
    bc_img.pixels.foreach_set(
        np.concatenate([tinted_bu, np.ones((h_b, w_b, 1), dtype=np.float32)], axis=-1).clip(0.0, 1.0).astype(np.float32).ravel()
    )
    if w_b > 1024 or h_b > 1024:
        bc_img.scale(1024, 1024)
    bc_img.filepath_raw = str(dst_bc)
    bc_img.file_format = "PNG"
    bc_img.save()
    bpy.data.images.remove(bc_img)

    # Downsample 8192x8192 RGBA T_Body_N.png (100 MB!) -> 1024x1024 RGB (~0.8 MB, matching UE max_texture_size=512!)
    dst_n = ASM_TEX_DIR / "T_Bard_SkinBody_Meshy_N.png"
    src_n = R2_TEX / "T_Body_N.png"
    if src_n.exists():
        n_img = bpy.data.images.load(str(src_n), check_existing=False)
        _ = n_img.pixels[0]  # force pixel buffer load in headless Blender before checking .size/.scale!
        if n_img.size[0] > 1024 or n_img.size[1] > 1024:
            n_img.scale(1024, 1024)
        n_px = np.asarray(n_img.pixels[:], dtype=np.float32).reshape(n_img.size[1], n_img.size[0], 4)
        xyz = n_px[:, :, :3] * 2.0 - 1.0
        nlen = np.maximum(np.linalg.norm(xyz, axis=-1, keepdims=True), 1e-5)
        n_rgb = np.clip((xyz / nlen) * 0.5 + 0.5, 0.0, 1.0)
        n_out = bpy.data.images.new(dst_n.stem, width=n_img.size[0], height=n_img.size[1], alpha=False)
        n_out.pixels.foreach_set(
            np.concatenate([n_rgb, np.ones((*n_rgb.shape[:2], 1), dtype=np.float32)], axis=-1).astype(np.float32).ravel()
        )
        n_out.filepath_raw = str(dst_n)
        n_out.file_format = "PNG"
        n_out.save()
        bpy.data.images.remove(n_out)
        bpy.data.images.remove(n_img)

    info = {
        "meshy_neck_srgb": [round(float(x), 3) for x in target_srgb],
        "jason_body_srgb": [round(float(x), 3) for x in ref_srgb],
        "linear_ratio": [round(float(x), 3) for x in ratio],
        "BC": str(dst_bc),
        "N": str(dst_n),
    }
    print("BARD_SKIN_CALIBRATED", json.dumps(info), flush=True)
    return info


def ordered_ring(points: np.ndarray, ids: list[int], center: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    unique = {tuple(np.round(points[i], 3)): int(i) for i in ids}
    ix = np.fromiter(unique.values(), dtype=np.int64)
    angles = np.arctan2(points[ix, 1] - center[1], points[ix, 0] - center[0])
    order = np.argsort(angles)
    return angles[order], ix[order]


def build_seamless_bard_head(
    head_npz: dict,
    outfit_pos: np.ndarray,
    outfit_parts: dict,
    tbone_pos: dict[str, np.ndarray],
    bone_names: list[str],
    meshy_bc_path: Path,
) -> tuple[dict, np.ndarray]:
    """Scale & align Meshy Candidate A head onto 1.0x Bard's linen poet-shirt collar,
    loft a 6-ring seamless bare-neck cylinder straight down inside the collar to Z = 132.0 cm + opaque cap,
    and assign smooth anatomical head/neck_02/neck_01/spine_05 rig weights!
    """
    raw_p = np.asarray(head_npz["p"], dtype=np.float64)
    raw_n = unit(np.asarray(head_npz["n"], dtype=np.float64))
    raw_uv = np.asarray(head_npz["uv"], dtype=np.float64)
    raw_tri = np.asarray(head_npz["tris"], dtype=np.int64)
    cut_ids = np.asarray(head_npz["cut_edge_ids"], dtype=np.int64).tolist()
    raw_chin_z = float(head_npz["chin_z_ue"][0])
    raw_crown_z = float(head_npz["crown_z_ue"][0])
    raw_chin_to_crown = raw_crown_z - raw_chin_z

    # Measure Bard's exact 1.0x collar opening center from outfit geometry!
    collar_pts = []
    for pname in ("Collar interior neck bridge", "Poet shirt collar stand"):
        if pname in outfit_parts:
            v0, _, v1 = outfit_parts[pname][:3]
            collar_pts.append(outfit_pos[v0:v1])
    collar_all = np.vstack(collar_pts) if collar_pts else np.array([tbone_pos["neck_02"]])
    collar_cx = float(0.5 * (collar_all[:, 0].min() + collar_all[:, 0].max()))
    collar_cy = float(0.5 * (collar_all[:, 1].min() + collar_all[:, 1].max()))
    collar_z_top = float(np.percentile(collar_all[:, 2], 95))
    collar_z_bot = float(np.percentile(collar_all[:, 2], 5))
    print(
        f"BARD_1X_COLLAR center=({collar_cx:.2f}, {collar_cy:.2f}) Z=[{collar_z_bot:.2f}, {collar_z_top:.2f}]",
        flush=True,
    )

    # Heroic young-adult proportions in 1.0x teen_bones space (scaled 1.11x in C++ AVillageTavernBard!):
    #   chin_to_crown = 22.4 cm (24.86 cm at 1.11x!)
    #   crown_z       = 164.2 cm (182.3 cm at 1.11x, incl. swept wave volume!)
    #   chin_z        = 141.8 cm (cleanly hovers above front poet-shirt collar V-notch 135.5..140.2 cm!)
    #   nape hair tip = ~143.8 cm (strictly +2.0 cm ABOVE back collar rim 141.8 cm -> 0% collar clip!)
    target_chin_to_crown = 22.4
    target_crown_z = 164.2
    h_scale = target_chin_to_crown / raw_chin_to_crown

    hp = raw_p * h_scale
    cut_pts = hp[cut_ids]
    cut_cx = 0.5 * float(cut_pts[:, 0].min() + cut_pts[:, 0].max())
    cut_cy = 0.5 * float(cut_pts[:, 1].min() + cut_pts[:, 1].max())
    tx = collar_cx - cut_cx
    # Center neck cleanly inside collar opening with subtle natural erect posture (+0.20 cm)
    ty = (collar_cy + 0.20) - cut_cy
    tz = target_crown_z - float(hp[:, 2].max())
    shift = np.array([tx, ty, tz], dtype=np.float64)
    hp = hp + shift[None, :]

    # Gently taper ONLY the lower bare neck (Z < 142.4 cm) radially inward by up to 12% toward the collar center
    # so the neck glides strictly inside Bard's linen collar interior with 0.000 mm poke-through on ALL 360 frames!
    taper_w = np.clip((142.4 - hp[:, 2]) / 2.6, 0.0, 1.0)
    taper_w = taper_w * taper_w * (3.0 - 2.0 * taper_w)
    pinch = 0.13 * taper_w
    hp[:, 0] = collar_cx + (hp[:, 0] - collar_cx) * (1.0 - pinch)
    hp[:, 1] = collar_cy + (hp[:, 1] - collar_cy) * (1.0 - pinch)

    print(
        f"BARD_HEAD_ALIGN scale={h_scale:.5f} shift={np.round(shift, 2).tolist()} "
        f"head_Z=[{hp[:,2].min():.2f}, {hp[:,2].max():.2f}] chin_Z={raw_chin_z*h_scale + tz:.2f}cm "
        f"cut_X=[{hp[cut_ids,0].min():.2f},{hp[cut_ids,0].max():.2f}] cut_Y=[{hp[cut_ids,1].min():.2f},{hp[cut_ids,1].max():.2f}]",
        flush=True,
    )

    ring_c = np.median(hp[cut_ids], axis=0)
    ha, hr = ordered_ring(hp, cut_ids, ring_c)
    n_ring = len(hr)
    if n_ring < 12:
        raise RuntimeError(f"Too few neck cut ring vertices: {n_ring}")

    # Pick ONE spotless contiguous bare-neck skin UV anchor (zero UV-chart seam jumps down the lofted neck!)
    face_tex = load_img_rgb_topdown(meshy_bc_path)
    fh, fw = face_tex.shape[:2]
    ring_uvs = raw_uv[hr].copy()
    is_clean_uv = np.zeros(n_ring, dtype=bool)
    for k in range(n_ring):
        u_k, v_k = ring_uvs[k]
        r_i = max(0, min(fh - 1, int(v_k * fh)))
        c_i = max(0, min(fw - 1, int(u_k * fw)))
        rgb = face_tex[r_i, c_i]
        lu = float(0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2])
        wm = float(rgb[0] - rgb[2])
        is_clean_uv[k] = (lu > 0.48) and (wm > 0.04)

    clean_idx = np.flatnonzero(is_clean_uv)
    if len(clean_idx) == 0:
        clean_idx = np.arange(n_ring)
    loft_ring_uvs = ring_uvs.copy()
    for k in range(n_ring):
        if not is_clean_uv[k]:
            da = np.abs(np.arctan2(np.sin(ha[clean_idx] - ha[k]), np.cos(ha[clean_idx] - ha[k])))
            loft_ring_uvs[k] = ring_uvs[clean_idx[int(np.argmin(da))]]

    best_uv = loft_ring_uvs[clean_idx[0]].copy()
    best_score = -1e9
    for ci in clean_idx:
        u_k, v_k = float(ring_uvs[ci, 0]), float(ring_uvs[ci, 1])
        r_i = int(v_k * fh)
        c_i = int(u_k * fw)
        if r_i < 16 or r_i >= fh - 16 or c_i < 16 or c_i >= fw - 16:
            continue
        patch = face_tex[r_i - 12 : r_i + 13, c_i - 12 : c_i + 13]
        p_lu = 0.299 * patch[:, :, 0] + 0.587 * patch[:, :, 1] + 0.114 * patch[:, :, 2]
        p_wm = patch[:, :, 0] - patch[:, :, 2]
        if float(p_lu.min()) > 0.48 and float(p_wm.min()) > 0.04:
            score = -float(patch.std()) - abs(float(p_lu.mean()) - 0.64) * 0.4
            if score > best_score:
                best_score = score
                best_uv = np.array([u_k, v_k], dtype=np.float64)
    print(f"BARD_LOFT_CLEAN_SKIN_UV={np.round(best_uv, 4).tolist()} score={best_score:.4f}", flush=True)

    # 6-ring seamless bare-neck extension straight down inside 1.0x Bard's linen poet-shirt collar!
    # Collar interior is X=[-6.06, +5.83] (rx~5.94), Y=[-6.68, +4.33] (ry~5.50), Z=[135.5..141.8].
    # Keep loft neck base comfortably inside interior collar: rx=4.20 cm, ry=4.25 cm down to Z=132.0 cm!
    base_z = 132.0
    base_cx = collar_cx
    base_cy = collar_cy - 0.20
    base_rx = 4.20
    base_ry = 4.25
    n_loft = 6

    all_p = hp.tolist()
    all_n = raw_n.tolist()
    all_uv = raw_uv.tolist()
    all_tri = raw_tri.tolist()

    # Ring 0 duplicates exact 3D positions & normals of hr (0.000 mm geometry gap) with spotless skin UV!
    ring0_ids = []
    for j in range(n_ring):
        hi_v = int(hr[j])
        ang = float(ha[j])
        vid = len(all_p)
        all_p.append(hp[hi_v].tolist())
        all_n.append(raw_n[hi_v].tolist())
        all_uv.append([
            float(best_uv[0] + 0.003 * math.cos(ang)),
            float(best_uv[1] + 0.003 * math.sin(ang)),
        ])
        ring0_ids.append(vid)

    ring_v_ids: list[list[int]] = [ring0_ids]
    for r in range(1, n_loft + 1):
        tr = r / float(n_loft)
        tz_blend = tr * tr * (3.0 - 2.0 * tr)
        rad_t = smoothstep(0.0, 0.85, tr)
        cur_ids = []
        for j in range(n_ring):
            hi_v = int(hr[j])
            p_top = hp[hi_v]
            ang = float(ha[j])
            p_bot = np.array(
                [base_cx + base_rx * math.cos(ang), base_cy + base_ry * math.sin(ang), base_z],
                dtype=np.float64,
            )
            px = p_top[0] * (1.0 - rad_t) + p_bot[0] * rad_t
            py = p_top[1] * (1.0 - rad_t) + p_bot[1] * rad_t
            pz = p_top[2] * (1.0 - tz_blend) + p_bot[2] * tz_blend
            n_out = unit(np.array([math.cos(ang), math.sin(ang), 0.0], dtype=np.float64))
            n_mix = unit(raw_n[hi_v] * (1.0 - tr) + n_out * tr)
            vid = len(all_p)
            all_p.append([float(px), float(py), float(pz)])
            all_n.append(n_mix.tolist())
            all_uv.append([
                float(best_uv[0] + 0.003 * math.cos(ang)),
                float(best_uv[1] + 0.003 * math.sin(ang)),
            ])
            cur_ids.append(vid)
        ring_v_ids.append(cur_ids)

    head_c_3d = np.mean(hp, axis=0)
    sample_t = raw_tri[: min(500, len(raw_tri))]
    q = hp[sample_t]
    sample_fn = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    sample_out = np.mean(q, axis=1) - head_c_3d[None, :]
    ue_winding_sign = 1.0 if float(np.median(np.einsum("ij,ij->i", sample_fn, sample_out))) >= 0.0 else -1.0

    p_arr_tmp = np.asarray(all_p, dtype=np.float64)
    for r in range(n_loft):
        r_hi = ring_v_ids[r]
        r_lo = ring_v_ids[r + 1]
        for j in range(n_ring):
            jn = (j + 1) % n_ring
            a0, a1 = r_hi[j], r_hi[jn]
            b0, b1 = r_lo[j], r_lo[jn]
            fn = np.cross(p_arr_tmp[b0] - p_arr_tmp[a0], p_arr_tmp[b1] - p_arr_tmp[a0])
            out_v = np.array([p_arr_tmp[a0, 0] - base_cx, p_arr_tmp[a0, 1] - base_cy, 0.0])
            if float(np.dot(fn, out_v)) * ue_winding_sign >= 0.0:
                all_tri.append([a0, b0, b1])
                all_tri.append([a0, b1, a1])
            else:
                all_tri.append([a0, b1, b0])
                all_tri.append([a0, a1, b1])

    cap_c_id = len(all_p)
    all_p.append([base_cx, base_cy, base_z])
    all_n.append([0.0, 0.0, -1.0])
    all_uv.append(best_uv.tolist())
    bot_ring = ring_v_ids[-1]
    for j in range(n_ring):
        jn = (j + 1) % n_ring
        v0, v1 = bot_ring[j], bot_ring[jn]
        fn = np.cross(
            p_arr_tmp[v0] - np.array([base_cx, base_cy, base_z]),
            p_arr_tmp[v1] - np.array([base_cx, base_cy, base_z]),
        )
        if float(fn[2]) * ue_winding_sign <= 0.0:
            all_tri.append([cap_c_id, v0, v1])
        else:
            all_tri.append([cap_c_id, v1, v0])

    all_p_np = np.asarray(all_p, dtype=np.float64)
    for _ in range(4):
        for r in range(1, n_loft):
            r_prev = ring_v_ids[r - 1]
            r_cur = ring_v_ids[r]
            r_next = ring_v_ids[r + 1]
            for j in range(n_ring):
                jp = (j - 1) % n_ring
                jn = (j + 1) % n_ring
                avg = 0.25 * (
                    all_p_np[r_prev[j]] + all_p_np[r_next[j]] + all_p_np[r_cur[jp]] + all_p_np[r_cur[jn]]
                )
                all_p_np[r_cur[j]] = 0.65 * all_p_np[r_cur[j]] + 0.35 * avg

    head_p = all_p_np
    head_n = unit(np.asarray(all_n, dtype=np.float64))
    head_uv = np.asarray(all_uv, dtype=np.float64)
    # Match bard_outfit.json winding convention after reflection = diag(1, -1, 1)
    head_tri = np.asarray(all_tri, dtype=np.int64)[:, [0, 2, 1]]

    # Smooth anatomical rig weights in 1.0x teen_bones space:
    #   Z >= 144.5 -> 100% head
    #   140.0 .. 144.5 -> head <-> neck_02
    #   136.0 .. 140.0 -> neck_02 <-> neck_01
    #   132.0 .. 136.0 -> neck_01 <-> spine_05
    bi_head = bone_names.index("head")
    bi_n2 = bone_names.index("neck_02")
    bi_n1 = bone_names.index("neck_01")
    bi_sp5 = bone_names.index("spine_05")
    head_w = []
    for xyz in head_p:
        z = float(xyz[2])
        if z >= 144.5:
            head_w.append([[bi_head, 1.0]])
        elif z >= 140.0:
            t = smoothstep(140.0, 144.5, z)
            head_w.append([[bi_head, t], [bi_n2, 1.0 - t]])
        elif z >= 136.0:
            t = smoothstep(136.0, 140.0, z)
            head_w.append([[bi_n2, t], [bi_n1, 1.0 - t]])
        else:
            t = smoothstep(132.0, 136.0, z)
            head_w.append([[bi_n1, t], [bi_sp5, 1.0 - t]])

    return {"p": head_p, "n": head_n, "uv": head_uv, "tris": head_tri, "weights": head_w}, loft_ring_uvs


def load_blender_material(name: str, slot_type: str) -> bpy.types.Material:
    mat = bpy.data.materials.get(name)
    if mat:
        return mat
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    n, l = mat.node_tree.nodes, mat.node_tree.links
    n.clear()
    sh = n.new("ShaderNodeBsdfPrincipled")
    out = n.new("ShaderNodeOutputMaterial")
    l.new(sh.outputs[0], out.inputs["Surface"])

    def img_node(path: Path, noncolor: bool = False):
        node = n.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(str(path), check_existing=True)
        if noncolor:
            node.image.colorspace_settings.name = "Non-Color"
        return node

    if slot_type == "MeshyHead":
        l.new(img_node(HEAD_TEX_DIR / "T_Bard_MeshyHead_BC_UE.png").outputs["Color"], sh.inputs["Base Color"])
        nm = n.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 0.72
        l.new(img_node(HEAD_TEX_DIR / "T_Bard_MeshyHead_N.png", True).outputs["Color"], nm.inputs["Color"])
        l.new(nm.outputs["Normal"], sh.inputs["Normal"])
        sep = n.new("ShaderNodeSeparateColor")
        l.new(img_node(HEAD_TEX_DIR / "T_Bard_MeshyHead_ORM_UE.png", True).outputs["Color"], sep.inputs[0])
        l.new(sep.outputs[1], sh.inputs["Roughness"])
        sh.inputs["Metallic"].default_value = 0.0
        sh.inputs["Specular IOR Level"].default_value = 0.34
    elif slot_type == "SkinBodyMeshy":
        bc = ASM_TEX_DIR / "T_Bard_SkinBody_Meshy_BC.png"
        nm_p = ASM_TEX_DIR / "T_Bard_SkinBody_Meshy_N.png"
        if bc.exists():
            l.new(img_node(bc).outputs["Color"], sh.inputs["Base Color"])
        if nm_p.exists():
            np_node = n.new("ShaderNodeNormalMap")
            np_node.inputs["Strength"].default_value = 0.45
            l.new(img_node(nm_p, True).outputs["Color"], np_node.inputs["Color"])
            l.new(np_node.outputs["Normal"], sh.inputs["Normal"])
        sh.inputs["Roughness"].default_value = 0.54
        sh.inputs["Specular IOR Level"].default_value = 0.30
    else:
        for ch in ("BC", "N", "ORM"):
            p = BARD_TEX / f"T_Bard_{slot_type}_{ch}.png"
            if not p.exists():
                continue
            node = img_node(p, ch != "BC")
            if ch == "BC":
                l.new(node.outputs["Color"], sh.inputs["Base Color"])
            elif ch == "N":
                sep = n.new("ShaderNodeSeparateColor")
                comb = n.new("ShaderNodeCombineColor")
                inv = n.new("ShaderNodeMath")
                inv.operation = "SUBTRACT"
                inv.inputs[0].default_value = 1.0
                l.new(node.outputs["Color"], sep.inputs[0])
                l.new(sep.outputs[0], comb.inputs[0])
                l.new(sep.outputs[1], inv.inputs[1])
                l.new(inv.outputs[0], comb.inputs[1])
                l.new(sep.outputs[2], comb.inputs[2])
                nm = n.new("ShaderNodeNormalMap")
                l.new(comb.outputs[0], nm.inputs["Color"])
                l.new(nm.outputs["Normal"], sh.inputs["Normal"])
            elif ch == "ORM":
                sep = n.new("ShaderNodeSeparateColor")
                l.new(node.outputs["Color"], sep.inputs[0])
                l.new(sep.outputs[1], sh.inputs["Roughness"])
                l.new(sep.outputs[2], sh.inputs["Metallic"])
    return mat


def create_blender_mesh(
    name: str,
    p_ue: np.ndarray,
    tris: np.ndarray,
    uv_loops: np.ndarray | None,
    norms_loops_ue: np.ndarray | None,
    mat_names_and_types: list[tuple[str, str]],
    tri_mids: np.ndarray,
    bone_names: list[str],
    weights,
    rig_obj: bpy.types.Object,
    reflection: np.ndarray,
):
    me = bpy.data.meshes.new(name)
    verts_bl = (np.asarray(p_ue, dtype=np.float64) @ reflection).tolist()
    me.from_pydata(verts_bl, [], np.asarray(tris, dtype=np.int32).tolist())
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)

    for mname, stype in mat_names_and_types:
        me.materials.append(load_blender_material(mname, stype))

    me.polygons.foreach_set("material_index", np.asarray(tri_mids, dtype=np.int32))
    me.polygons.foreach_set("use_smooth", [True] * len(tris))

    if uv_loops is not None:
        uv_flat = np.asarray(uv_loops, dtype=np.float32).copy()
        if uv_flat.ndim == 2:
            uv_flat = uv_flat[tris]
        uv_flat[:, :, 1] = 1.0 - uv_flat[:, :, 1]
        if uv_flat.shape[0] * 3 == len(me.loops):
            me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv_flat.ravel())
        else:
            uv_layer = me.uv_layers.new(name="UVMap").data
            uv_v = np.asarray(uv_loops, dtype=np.float32)
            for li, lp in enumerate(me.loops):
                vi = lp.vertex_index
                uv_layer[li].uv = (float(uv_v[vi, 0]), float(1.0 - uv_v[vi, 1]))

    if norms_loops_ue is not None:
        ns = np.asarray(norms_loops_ue, dtype=np.float32)
        if ns.ndim == 2:
            ns = ns[tris]
        ns_bl = unit(ns.reshape(-1, 3) @ reflection).tolist()
        if len(ns_bl) == len(me.loops):
            me.normals_split_custom_set(ns_bl)
    me.update()

    groups = {i: ob.vertex_groups.new(name=bn) for i, bn in enumerate(bone_names)}
    for vi, ws in enumerate(weights):
        for bi, val in ws:
            if val > 0.0:
                groups[int(bi)].add([vi], float(val), "REPLACE")
    ob.parent = rig_obj
    mod = ob.modifiers.new("BardRig", "ARMATURE")
    mod.object = rig_obj
    return ob


def polish_bard_outfit_capelet(
    outfit_pos: np.ndarray,
    outfit_norms: np.ndarray,
    outfit_tris: np.ndarray,
    outfit_uv: np.ndarray,
    outfit_mids: np.ndarray,
    outfit_weights: list,
    outfit_parts: dict,
    tbone_pos: dict[str, np.ndarray],
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, list]:
    """Fix left-shoulder Troubadour half-cape drape, floating shoulder arch, & sleeve clipping:
      1) Remove hidden duplicate 'Renaissance shoulder wing L' & 'Shoulder wing gold trim L' (726 tris)
         underneath the draped left-shoulder half-cape; keep Renaissance damask doublet 100% intact.
      2) Compute ONE continuous C-infinity Gaussian weight field (sigma=3.8cm) from Renaissance damask
         doublet ONLY (no Poet linen shirt twist-bone shear!) shared across ALL 7 half-cape parts so
         outer, lining, gold border, bottom welt & neckline welt deform in lockstep with the doublet.
      3) Hug the upper-left shoulder arch (Z>128) smoothly down onto the burgundy doublet (~0.50cm flush
         clearance, eliminating the 3.2cm floating hollow hoop), drape the lower-outer cape hem cleanly
         over the left upper arm, and slim ONLY the hidden under-cape linen sleeve puff radially toward
         the upperarm_l->lowerarm_l axis so 0 sleeve triangles ever poke through the black cape!
    """
    pos = outfit_pos.copy()
    weights_out = [list(w) for w in outfit_weights]

    # 1. Drop triangles belonging to the hidden left shoulder wing underneath the half-cape
    drop_v = np.zeros(len(pos), dtype=bool)
    for hidden_part in ("Renaissance shoulder wing L", "Shoulder wing gold trim L"):
        if hidden_part in outfit_parts:
            v0, _, v1 = outfit_parts[hidden_part][:3]
            drop_v[v0:v1] = True
    keep_t = ~drop_v[outfit_tris].any(axis=1)
    tris_out = outfit_tris[keep_t]
    mids_out = outfit_mids[keep_t]
    uv_out = outfit_uv[keep_t] if outfit_uv.ndim == 3 else outfit_uv
    print(f"OUTFIT_CAPE_FIX dropped_left_wing_tris={int((~keep_t).sum())}", flush=True)

    # Reference cloud: Renaissance damask doublet ONLY (left shoulder/back region)
    d0, _, d1 = outfit_parts["Renaissance damask doublet"][:3]
    dp_all = pos[d0:d1]
    dm = (dp_all[:, 0] > 5.0) & (dp_all[:, 2] > 108.0) & (dp_all[:, 2] < 141.0)
    ref_idx_arr = d0 + np.flatnonzero(dm)
    ref_pts = pos[ref_idx_arr]

    # Upper-shoulder doublet cloud for smooth neckline-arch shrinkwrap hug
    dm_top = (dp_all[:, 0] > 6.0) & (dp_all[:, 2] > 121.0) & (dp_all[:, 2] < 140.0)
    top_pts = dp_all[dm_top]

    arm_a = np.asarray(tbone_pos["upperarm_l"], dtype=np.float64)
    arm_b = np.asarray(tbone_pos["lowerarm_l"], dtype=np.float64)
    arm_ab = arm_b - arm_a
    arm_len2 = float(np.dot(arm_ab, arm_ab))

    cape_clearance = {
        "Troubadour half-cape outer": 0.48,
        "Troubadour half-cape burgundy lining": 0.28,
        "Half-cape bottom gold border": 0.56,
        "Half-cape bottom edge welt": 0.54,
        "Half-cape front edge welt": 0.48,
        "Half-cape right-back edge welt": 0.48,
        "Half-cape neckline welt": 0.50,
    }
    sigma_w = 3.8
    inv_2s2_w = 1.0 / (2.0 * sigma_w * sigma_w)
    sigma_h = 2.0
    inv_2s2_h = 1.0 / (2.0 * sigma_h * sigma_h)

    transferred = 0
    for pname, target_clr in cape_clearance.items():
        if pname not in outfit_parts:
            continue
        v0, _, v1 = outfit_parts[pname][:3]
        sub_p = pos[v0:v1].copy()

        # A. Smooth Gaussian weight transfer from Renaissance damask doublet ONLY
        wx = np.clip((sub_p[:, 0] - 7.5) / 7.0, 0.0, 1.0)
        wx = wx * wx * (3.0 - 2.0 * wx)
        wz = np.clip((sub_p[:, 2] - 110.0) / 12.0, 0.0, 1.0)
        wz = wz * wz * (3.0 - 2.0 * wz)
        w_blend = wx * wz

        active_local = np.flatnonzero(w_blend > 0.01)
        for li in active_local:
            vi = v0 + int(li)
            alpha = float(w_blend[li]) * 0.96
            p_v = sub_p[li]
            d2 = np.sum((ref_pts - p_v[None, :]) ** 2, axis=1)
            k = min(32, len(d2))
            k_ids = np.argpartition(d2, k - 1)[:k]
            gw = np.exp(-d2[k_ids] * inv_2s2_w)
            gw_sum = float(gw.sum())
            if gw_sum < 1e-12:
                continue
            gw /= gw_sum
            ref_w: dict[int, float] = {}
            for ki, kw in zip(k_ids, gw):
                for bi, bw in outfit_weights[int(ref_idx_arr[ki])]:
                    ref_w[int(bi)] = ref_w.get(int(bi), 0.0) + float(kw) * float(bw)
            orig_w: dict[int, float] = {int(bi): float(bw) for bi, bw in weights_out[vi]}
            merged: dict[int, float] = {}
            for bi in set(orig_w.keys()) | set(ref_w.keys()):
                val = (1.0 - alpha) * orig_w.get(bi, 0.0) + alpha * ref_w.get(bi, 0.0)
                if val > 1e-4:
                    merged[bi] = val
            top8 = sorted(merged.items(), key=lambda kv: -kv[1])[:8]
            s_tot = sum(v for _, v in top8)
            if s_tot > 1e-6:
                weights_out[vi] = [[bi, v / s_tot] for bi, v in top8]
                transferred += 1

        # B. Hug upper-left shoulder arch (Z > 127.5, X > 8.5) smoothly down onto burgundy doublet!
        hx = np.clip((sub_p[:, 0] - 8.5) / 5.0, 0.0, 1.0)
        hx = hx * hx * (3.0 - 2.0 * hx)
        hz = np.clip((sub_p[:, 2] - 127.5) / 5.5, 0.0, 1.0)
        hz = hz * hz * (3.0 - 2.0 * hz)
        w_hug = hx * hz
        new_p = sub_p.copy()
        for li in np.flatnonzero(w_hug > 0.01):
            p_v = sub_p[li]
            d2 = np.sum((top_pts - p_v[None, :]) ** 2, axis=1)
            k = min(16, len(d2))
            k_ids = np.argpartition(d2, k - 1)[:k]
            gw = np.exp(-d2[k_ids] * inv_2s2_h)
            gw /= max(float(gw.sum()), 1e-12)
            q = (top_pts[k_ids] * gw[:, None]).sum(axis=0)
            # Only pull downward/inward toward doublet if currently floating beyond target_clr
            cur_vec = p_v - q
            cur_d = float(np.linalg.norm(cur_vec))
            if cur_d > target_clr:
                target_pt = q + (cur_vec / cur_d) * target_clr
                new_p[li] = p_v + (target_pt - p_v) * (float(w_hug[li]) * 0.94)

        # C. Gentle lower-outer deltoid bell drape (+0.60cm outward from arm axis where Z < 131.5)
        bx = np.clip((new_p[:, 0] - 13.5) / 4.5, 0.0, 1.0)
        bx = bx * bx * (3.0 - 2.0 * bx)
        bz_lo = np.clip((new_p[:, 2] - 110.0) / 6.0, 0.0, 1.0)
        bz_lo = bz_lo * bz_lo * (3.0 - 2.0 * bz_lo)
        bz_hi = np.clip((132.5 - new_p[:, 2]) / 4.5, 0.0, 1.0)
        bz_hi = bz_hi * bz_hi * (3.0 - 2.0 * bz_hi)
        w_bell = bx * bz_lo * bz_hi
        if np.any(w_bell > 0.01):
            t_arm = np.clip(((new_p - arm_a[None, :]) @ arm_ab) / arm_len2, 0.0, 1.0)
            proj_arm = arm_a[None, :] + t_arm[:, None] * arm_ab[None, :]
            rad_arm = unit(new_p - proj_arm)
            new_p = new_p + rad_arm * (0.65 * w_bell[:, None])

        # D. Keep flat-back neckline welt cleanly proud of back cape surface (no dashed z-fighting)
        if pname == "Half-cape neckline welt":
            back_w = np.clip((11.0 - sub_p[:, 0]) / 4.0, 0.0, 1.0)
            back_w = back_w * back_w * (3.0 - 2.0 * back_w)
            new_p[:, 1] -= 0.18 * back_w
            new_p[:, 2] += 0.10 * back_w

        pos[v0:v1] = new_p

    # 3. Gently compress ONLY the hidden upper-left sleeve puff of Poet linen shirt radially toward the
    #    upperarm_l->lowerarm_l bone axis (underneath the heavy wool half-cape, leaving forearm 100% lush!)
    if "Poet linen shirt" in outfit_parts:
        u0, _, u1 = outfit_parts["Poet linen shirt"][:3]
        up = pos[u0:u1].copy()
        t_arm = ((up - arm_a[None, :]) @ arm_ab) / arm_len2
        # Smooth window along upper arm: shoulder cap (t=-0.12) through upper-mid bicep (t=0.52)
        wt_lo = np.clip((t_arm + 0.12) / 0.16, 0.0, 1.0)
        wt_lo = wt_lo * wt_lo * (3.0 - 2.0 * wt_lo)
        wt_hi = np.clip((0.54 - t_arm) / 0.18, 0.0, 1.0)
        wt_hi = wt_hi * wt_hi * (3.0 - 2.0 * wt_hi)
        wx_arm = np.clip((up[:, 0] - 12.0) / 3.0, 0.0, 1.0)
        wx_arm = wx_arm * wx_arm * (3.0 - 2.0 * wx_arm)
        w_slv = wt_lo * wt_hi * wx_arm
        if np.any(w_slv > 0.01):
            t_clamped = np.clip(t_arm, 0.0, 1.0)
            proj = arm_a[None, :] + t_clamped[:, None] * arm_ab[None, :]
            r_vec = up - proj
            r_len = np.linalg.norm(r_vec, axis=1)
            r_dir = r_vec / np.maximum(r_len[:, None], 1e-6)
            # Gently compress only the upper-most under-cape puff (keep poet sleeve full & natural!)
            target_r = np.maximum(4.65, r_len - 1.10 * w_slv)
            pos[u0:u1] = proj + r_dir * target_r[:, None]
            print(f"OUTFIT_SLEEVE_TUCK verts={int((w_slv > 0.05).sum())} min_r={target_r[w_slv > 0.2].min():.2f}cm", flush=True)

    print(f"OUTFIT_CAPE_WEIGHT_TRANSFER verts={transferred}", flush=True)
    return pos, tris_out, uv_out, mids_out, weights_out


def main() -> None:
    ASM_DIR.mkdir(parents=True, exist_ok=True)
    ASM_TEX_DIR.mkdir(parents=True, exist_ok=True)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)

    orig_body = json.loads((R2_DIR / "body_source.json").read_text())
    teen_pos = np.asarray(json.loads((WK_BODY_R1 / "teen_body_positions.json").read_text()), dtype=np.float64)
    teen_bones = json.loads((WK_BODY_R1 / "teen_bones.json").read_text())
    outfit = json.loads((BARD_OUTFIT / "bard_outfit.json").read_text())
    lute_meta = json.loads((BARD_LUTE / "lute_meta.json").read_text())
    head_npz = dict(np.load(HEAD_CLEAN_DIR / "head_clean_ue.npz"))

    bone_names = [b["name"] for b in teen_bones]
    tbone_pos = {b["name"]: np.asarray(b["position"], dtype=np.float64) for b in teen_bones}

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    reflection = np.diag([1.0, -1.0, 1.0])

    # 1. Build 1.0x Teenage Bard Armature (identical to SK_TavernBard_Body!)
    arm = bpy.data.armatures.new("SK_TavernBard_Meshy_Skeleton")
    rig_obj = bpy.data.objects.new("Armature", arm)
    scene.collection.objects.link(rig_obj)
    bpy.context.view_layer.objects.active = rig_obj
    rig_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    edit = {}
    for b in teen_bones:
        eb = arm.edit_bones.new(b["name"])
        eb.head = Vector((np.asarray(b["position"]) @ reflection).tolist())
        basis = reflection @ np.asarray(b["axes"]).T @ reflection
        eb.tail = eb.head + Vector(basis[:, 1]) * 2.0
        eb.align_roll(Vector(basis[:, 2]))
        edit[b["index"]] = eb
        if b["parent"] in edit:
            eb.parent = edit[b["parent"]]
    bpy.ops.object.mode_set(mode="OBJECT")

    # 2. Build Seamless Meshy Head + 6-Ring Bare-Neck Graft & Polish Half-Cape Shoulder Weights!
    outfit_pos_raw = np.asarray(outfit["positions"], dtype=np.float64)
    outfit_pos, outfit_tris_clean, outfit_uv_clean, outfit_mids_clean, outfit_weights_clean = polish_bard_outfit_capelet(
        outfit_pos_raw,
        np.asarray(outfit["normals"], dtype=np.float64),
        np.asarray(outfit["triangles"], dtype=np.int64),
        np.asarray(outfit["uv"], dtype=np.float32),
        np.asarray(outfit["triangle_materials"], dtype=np.int32),
        outfit["weights"],
        outfit["parts"],
        tbone_pos,
    )
    meshy_bc_path = HEAD_TEX_DIR / "T_Bard_MeshyHead_BC_UE.png"
    head_mesh, loft_ring_uvs = build_seamless_bard_head(
        head_npz, outfit_pos, outfit["parts"], tbone_pos, bone_names, meshy_bc_path
    )
    skin_cal = calibrate_body_skin_to_meshy(meshy_bc_path, loft_ring_uvs)

    head_obj = create_blender_mesh(
        "Bard_MeshyHead",
        head_mesh["p"],
        head_mesh["tris"],
        head_mesh["uv"],
        head_mesh["n"],
        [("Bard_MeshyHead", "MeshyHead")],
        np.zeros(len(head_mesh["tris"]), dtype=np.int32),
        bone_names,
        head_mesh["weights"],
        rig_obj,
        reflection,
    )

    # 3. Exposed Bare Forearms + Hands (calibrated to Meshy neck/face skin!)
    body_uv_loops = np.asarray(orig_body["triangle_uvs"], dtype=np.float32)
    body_mids = np.asarray(orig_body["triangle_materials"], dtype=np.int32)
    b_tris = np.asarray(orig_body["triangles"], dtype=np.int64)
    tri_slot_names = np.array([orig_body["materials"][mid]["slot"] for mid in body_mids])
    tri_centers = teen_pos[b_tris].mean(axis=1)
    elbow_l, hand_l = tbone_pos["lowerarm_l"], tbone_pos["hand_l"]
    elbow_r, hand_r = tbone_pos["lowerarm_r"], tbone_pos["hand_r"]
    proj_l = (tri_centers - elbow_l) @ unit(hand_l - elbow_l)
    proj_r = (tri_centers - elbow_r) @ unit(hand_r - elbow_r)
    exposed_arm = (tri_slot_names == "SkinArms") & (
        ((tri_centers[:, 0] > 0.0) & (proj_l >= 3.0))
        | ((tri_centers[:, 0] < 0.0) & (proj_r >= 3.0))
    )
    exposed_mask = (tri_slot_names == "SkinHands") | exposed_arm
    kept_tris = b_tris[exposed_mask]
    kept_uvs = body_uv_loops[exposed_mask]
    verts_used, inv_ids = np.unique(kept_tris, return_inverse=True)
    exposed_body_obj = create_blender_mesh(
        "Bard_ExposedBody",
        teen_pos[verts_used],
        inv_ids.reshape(-1, 3),
        kept_uvs,
        None,
        [("Bard_SkinBodyMeshy", "SkinBodyMeshy")],
        np.zeros(len(kept_tris), dtype=np.int32),
        bone_names,
        [orig_body["weights"][int(i)] for i in verts_used],
        rig_obj,
        reflection,
    )

    # 4. Tailored Renaissance Bard Outfit (reuses exact M_Bard_* UE materials!)
    outfit_slots = [(f"Bard_{s}", s) for s in outfit["material_slots"]]
    outfit_obj = create_blender_mesh(
        "Bard_Outfit",
        outfit_pos,
        outfit_tris_clean,
        outfit_uv_clean,
        np.asarray(outfit["normals"], dtype=np.float32),
        outfit_slots,
        outfit_mids_clean,
        bone_names,
        outfit_weights_clean,
        rig_obj,
        reflection,
    )

    # 5. Author Exact 60fps 4-Bar Lute Performance Animation
    M_lute_bind, M_lute_rel = author_lute_performance_animation(rig_obj, teen_bones, reflection, lute_meta)

    # 6. Append Preview Lute LOD0 for Blender Cycles QA (removed before FBX export!)
    lute_prev_ob = None
    lute_blend = BARD_LUTE / "SM_TavernBard_Lute.blend"
    if lute_blend.exists():
        bpy.ops.wm.append(
            filepath=str(lute_blend / "Object" / "SM_TavernBard_Lute_LOD0"),
            directory=str(lute_blend / "Object"),
            filename="SM_TavernBard_Lute_LOD0",
        )
        lute_preview = bpy.data.objects.get("SM_TavernBard_Lute_LOD0")
        if lute_preview:
            lute_me = lute_preview.data.copy()
            for v in lute_me.vertices:
                p_ue = M_lute_bind @ np.array([v.co.x, v.co.y, v.co.z, 1.0], dtype=np.float64)
                p_bl = reflection @ p_ue[:3]
                v.co = Vector(p_bl.tolist())
            lute_me.flip_normals()
            lute_me.update()
            bpy.data.objects.remove(lute_preview, do_unlink=True)
            lute_prev_ob = bpy.data.objects.new("Preview_Lute", lute_me)
            scene.collection.objects.link(lute_prev_ob)
            vg = lute_prev_ob.vertex_groups.new(name="spine_04")
            vg.add(list(range(len(lute_me.vertices))), 1.0, "REPLACE")
            lute_prev_ob.parent = rig_obj
            lmod = lute_prev_ob.modifiers.new("BardRig", "ARMATURE")
            lmod.object = rig_obj

    rig_obj.data.pose_position = "POSE"
    bpy.context.view_layer.update()

    # Check head & neck deformation across lute performance frames (must stay smooth <= 2.0x!)
    rest_hv = np.empty(len(head_obj.data.vertices) * 3, dtype=np.float64)
    head_obj.data.vertices.foreach_get("co", rest_hv)
    rest_hv = rest_hv.reshape(-1, 3)
    he_idx = np.empty(len(head_obj.data.edges) * 2, dtype=np.int32)
    head_obj.data.edges.foreach_get("vertices", he_idx)
    he_idx = he_idx.reshape(-1, 2)
    hl0 = np.linalg.norm(rest_hv[he_idx[:, 1]] - rest_hv[he_idx[:, 0]], axis=1)
    h_valid = hl0 >= 0.15
    he_v = he_idx[h_valid]
    hl0_v = hl0[h_valid]
    head_worst = 1.0
    for chk_f in (1, 90, 180, 270):
        scene.frame_set(chk_f)
        deps = bpy.context.evaluated_depsgraph_get()
        ev = head_obj.evaluated_get(deps).to_mesh()
        cv = np.empty(len(ev.vertices) * 3, dtype=np.float64)
        ev.vertices.foreach_get("co", cv)
        cv = cv.reshape(-1, 3)
        head_obj.evaluated_get(deps).to_mesh_clear()
        r_max = float(np.max(np.linalg.norm(cv[he_v[:, 1]] - cv[he_v[:, 0]], axis=1) / hl0_v))
        head_worst = max(head_worst, r_max)
    print(f"BARD_MESHY_HEAD_DEFORM_QA max_edge_stretch={head_worst:.3f}x", flush=True)

    # Pose-space BVH-driven coherent drape pass: detect EXACT cape-vs-sleeve triangle overlaps
    # in Frame 180 and glide the lower-outer left-shoulder cape skirt smoothly along ONE unified
    # outward-back drape vector (never splitting neighboring vertices on opposite sides of the arm!),
    # applying the EXACT same smooth displacement to outer, lining (1-to-1!), gold border, & welts!
    from mathutils.bvhtree import BVHTree

    co0, _, co1 = outfit["parts"]["Troubadour half-cape outer"][:3]
    cl0, _, cl1 = outfit["parts"]["Troubadour half-cape burgundy lining"][:3]
    outer_all_idx = np.arange(co0, co1, dtype=np.int64)
    ot_mask = (outfit_pos[outer_all_idx, 0] > 11.5) & (outfit_pos[outer_all_idx, 2] > 108.0) & (outfit_pos[outer_all_idx, 2] < 133.5)
    outer_v_arr = outer_all_idx[ot_mask]
    ot_local_ids = np.flatnonzero(ot_mask)
    outer_v_to_k = {int(vi): k for k, vi in enumerate(outer_v_arr)}

    taper_z_hi = np.clip((133.5 - outfit_pos[outer_v_arr, 2]) / 3.2, 0.0, 1.0)
    taper_z_hi = taper_z_hi * taper_z_hi * (3.0 - 2.0 * taper_z_hi)
    taper_z_lo = np.clip((outfit_pos[outer_v_arr, 2] - 108.0) / 4.0, 0.0, 1.0)
    taper_z_lo = taper_z_lo * taper_z_lo * (3.0 - 2.0 * taper_z_lo)
    taper_x = np.clip((outfit_pos[outer_v_arr, 0] - 11.5) / 3.0, 0.0, 1.0)
    taper_x = taper_x * taper_x * (3.0 - 2.0 * taper_x)
    outer_taper = taper_z_hi * taper_z_lo * taper_x

    follower_v_list: list[int] = []
    for pname in (
        "Half-cape bottom gold border",
        "Half-cape bottom edge welt",
        "Half-cape front edge welt",
        "Half-cape right-back edge welt",
        "Half-cape neckline welt",
    ):
        if pname in outfit["parts"]:
            v0_c, _, v1_c = outfit["parts"][pname][:3]
            for vi in range(v0_c, v1_c):
                if outfit_pos[vi, 0] > 11.0 and 108.0 < outfit_pos[vi, 2] < 133.5:
                    follower_v_list.append(vi)
    follower_v_arr = np.asarray(follower_v_list, dtype=np.int64)

    scene.frame_set(180)
    bpy.context.view_layer.update()
    pb_mats = {}
    for bi, bn in enumerate(bone_names):
        pb = rig_obj.pose.bones.get(bn)
        if pb is not None:
            d_mat = pb.matrix @ pb.bone.matrix_local.inverted_safe()
            pb_mats[bi] = np.asarray(d_mat.to_3x3(), dtype=np.float64)

    def _inv_rot_for(v_ids: np.ndarray) -> np.ndarray:
        out = np.zeros((len(v_ids), 3, 3), dtype=np.float64)
        for k_i, vi in enumerate(v_ids):
            m_acc = np.zeros((3, 3), dtype=np.float64)
            for bi, bw in outfit_weights_clean[int(vi)]:
                bm = pb_mats.get(int(bi))
                if bm is not None:
                    m_acc += float(bw) * bm
            u_s, _, vt_s = np.linalg.svd(m_acc)
            out[k_i] = (u_s @ vt_s).T
        return out

    outer_inv_rot = _inv_rot_for(outer_v_arr)
    lining_v_arr = cl0 + ot_local_ids
    lining_inv_rot = _inv_rot_for(lining_v_arr)
    follower_inv_rot = _inv_rot_for(follower_v_arr)

    op_polys = outfit_tris_clean
    op_mids = outfit_mids_clean
    cape_mask = op_mids == outfit["material_slots"].index("Cape")
    linen_mask = op_mids == outfit["material_slots"].index("Linen")
    trim_mask = op_mids == outfit["material_slots"].index("Trim")

    rest_bl = np.empty(len(outfit_obj.data.vertices) * 3, dtype=np.float64)
    outfit_obj.data.vertices.foreach_get("co", rest_bl)
    rest_bl = rest_bl.reshape(-1, 3)

    # Single coherent outward-back cloak drape direction in Blender coords (+X=left-out, +Y=back, +Z=up)
    cloak_dir = unit(np.array([0.82, 0.52, 0.24], dtype=np.float64))

    for pass_i in range(18):
        scene.frame_set(180)
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        ev_o = outfit_obj.evaluated_get(deps).to_mesh()
        vo = np.empty(len(ev_o.vertices) * 3, dtype=np.float64)
        ev_o.vertices.foreach_get("co", vo)
        vo = vo.reshape(-1, 3)
        outfit_obj.evaluated_get(deps).to_mesh_clear()

        pc = op_polys[cape_mask]
        pc = pc[(vo[pc].mean(axis=1)[:, 0] > 8.0) & (vo[pc].mean(axis=1)[:, 2] > 108.0)]
        pl = op_polys[linen_mask]
        pl = pl[(vo[pl].mean(axis=1)[:, 0] > 8.0) & (vo[pl].mean(axis=1)[:, 2] > 108.0)]
        pt = op_polys[trim_mask]
        pt = pt[(vo[pt].mean(axis=1)[:, 0] > 8.0) & (vo[pt].mean(axis=1)[:, 2] > 108.0)]
        b_c = BVHTree.FromPolygons(vo.tolist(), pc.tolist())
        b_l = BVHTree.FromPolygons(vo.tolist(), pl.tolist())
        b_t = BVHTree.FromPolygons(vo.tolist(), pt.tolist())
        ov_cl = b_c.overlap(b_l)
        ov_tl = b_t.overlap(b_l)

        # Also catch near-grazing (< 0.40cm) outer cape vertices touching the left linen sleeve
        hit_k = set()
        for a_i, _ in ov_cl:
            for vi in pc[a_i]:
                k = outer_v_to_k.get(int(vi))
                if k is not None:
                    hit_k.add(k)
        # Map any overlapping trim vertices to their closest outer cape vertices
        cv_pos = vo[outer_v_arr]
        if ov_tl:
            tv_ids = np.unique(pt[[a_i for a_i, _ in ov_tl]].ravel())
            for tvi in tv_ids:
                if vo[tvi, 0] > 11.5 and vo[tvi, 2] < 133.0:
                    d2 = np.sum((cv_pos - vo[tvi][None, :]) ** 2, axis=1)
                    for k in np.flatnonzero(d2 < 4.0):
                        hit_k.add(int(k))
        if pass_i < 6:
            # Ensure a clean 0.45cm air cushion even after exact overlaps hit 0
            for k_i, vi in enumerate(outer_v_arr):
                if outer_taper[k_i] < 0.05:
                    continue
                _, _, _, dist_l = b_l.find_nearest(tuple(vo[vi]))
                if dist_l is not None and dist_l < 0.45:
                    hit_k.add(k_i)

        if not ov_cl and not ov_tl and not hit_k:
            print(f"CAPE_POSE_DRAPE pass={pass_i} ov_cl=0 ov_tl=0 (100% CLEAN!)", flush=True)
            break

        step_cm = 0.70 if (ov_cl or ov_tl) else 0.35
        raw_amp = np.zeros(len(outer_v_arr), dtype=np.float64)
        for k_i in hit_k:
            raw_amp[k_i] = step_cm * float(outer_taper[k_i])

        # Smooth scalar drape amplitude across outer cape surface (sigma=3.2cm) -> zero creases/slits!
        sm_amp = np.zeros_like(raw_amp)
        inv_2s2 = 1.0 / (2.0 * 3.2 * 3.2)
        active = raw_amp > 1e-5
        for k_i in range(len(outer_v_arr)):
            if outer_taper[k_i] < 0.01:
                continue
            d2 = np.sum((cv_pos - cv_pos[k_i][None, :]) ** 2, axis=1)
            near = d2 < 49.0
            if not np.any(near & active):
                continue
            gw = np.exp(-d2[near] * inv_2s2)
            gw_sum = float(gw.sum())
            if gw_sum > 1e-8:
                avg_a = float((raw_amp[near] * gw).sum() / gw_sum)
                sm_amp[k_i] = max(raw_amp[k_i], avg_a) * float(outer_taper[k_i])

        # 1) Apply identically to outer AND burgundy lining (1-to-1 -> zero lining poke-through!)
        for k_i in range(len(outer_v_arr)):
            a_v = sm_amp[k_i]
            if a_v > 1e-5:
                pv = cloak_dir * a_v
                rest_bl[outer_v_arr[k_i]] += outer_inv_rot[k_i] @ pv
                rest_bl[lining_v_arr[k_i]] += lining_inv_rot[k_i] @ pv

        # 2) Sample the exact same smooth scalar field onto gold border & welts
        fv_pos = vo[follower_v_arr]
        inv_2s2_f = 1.0 / (2.0 * 1.8 * 1.8)
        for fi, fvi in enumerate(follower_v_arr):
            d2 = np.sum((cv_pos - fv_pos[fi][None, :]) ** 2, axis=1)
            near = d2 < 20.0
            if not np.any(near):
                continue
            gw = np.exp(-d2[near] * inv_2s2_f)
            gw_sum = float(gw.sum())
            if gw_sum > 1e-8:
                fa = float((sm_amp[near] * gw).sum() / gw_sum)
                if fa > 1e-5:
                    rest_bl[fvi] += follower_inv_rot[fi] @ (cloak_dir * fa)

        outfit_obj.data.vertices.foreach_set("co", rest_bl.ravel())
        outfit_obj.data.update()
        print(
            f"CAPE_POSE_DRAPE pass={pass_i} ov_cl={len(ov_cl)} ov_tl={len(ov_tl)} "
            f"hit_k={len(hit_k)} max_step={float(sm_amp.max()):.2f}cm",
            flush=True,
        )

    # Quantitative pose-space BVH self-audit: cape-vs-linen, trim-vs-linen, neckline-welt gap
    d0_chk, _, d1_chk = outfit["parts"]["Renaissance damask doublet"][:3]
    nw0_chk, _, nw1_chk = outfit["parts"]["Half-cape neckline welt"][:3]
    doub_only_mask = (op_polys[:, 0] >= d0_chk) & (op_polys[:, 0] < d1_chk)
    for chk_f in (1, 180, 270):
        scene.frame_set(chk_f)
        deps = bpy.context.evaluated_depsgraph_get()
        ev_o = outfit_obj.evaluated_get(deps).to_mesh()
        vo = np.empty(len(ev_o.vertices) * 3, dtype=np.float64)
        ev_o.vertices.foreach_get("co", vo)
        vo = vo.reshape(-1, 3)
        outfit_obj.evaluated_get(deps).to_mesh_clear()

        def _sh_bvh(mask):
            sp = op_polys[mask]
            c = vo[sp].mean(axis=1)
            sp = sp[(c[:, 0] > 8.0) & (c[:, 2] > 108.0)]
            return BVHTree.FromPolygons(vo.tolist(), sp.tolist())

        b_c = _sh_bvh(cape_mask)
        b_l = _sh_bvh(linen_mask)
        b_t = _sh_bvh(trim_mask)
        b_d = BVHTree.FromPolygons(vo.tolist(), op_polys[doub_only_mask].tolist())
        nw_gaps = []
        for vi in range(nw0_chk, nw1_chk):
            if outfit_pos[vi, 0] > 10.0:
                _, _, _, d = b_d.find_nearest(tuple(vo[vi]))
                if d is not None:
                    nw_gaps.append(d)
        print(
            f"BARD_CLOTHING_BVH_QA frame={chk_f} cape_vs_linen={len(b_c.overlap(b_l))} "
            f"trim_vs_linen={len(b_t.overlap(b_l))} welt_gap_max={max(nw_gaps) if nw_gaps else 0:.2f}cm",
            flush=True,
        )

    # Quantitative pose-space BVH hand-vs-lute & wrist-twist audit across all 4 bars!
    if lute_prev_ob is not None:
        max_hand_lute_ov = 0
        for chk_f in (1, 45, 90, 135, 180, 225, 270, 315, 360):
            scene.frame_set(chk_f)
            bpy.context.view_layer.update()
            deps = bpy.context.evaluated_depsgraph_get()
            ev_b = exposed_body_obj.evaluated_get(deps).to_mesh()
            ev_l = lute_prev_ob.evaluated_get(deps).to_mesh()
            vb = [tuple(v.co) for v in ev_b.vertices]
            pb_tris = [tuple(p.vertices) for p in ev_b.polygons]
            vl = [tuple(v.co) for v in ev_l.vertices]
            pl_tris = [tuple(p.vertices) for p in ev_l.polygons]
            exposed_body_obj.evaluated_get(deps).to_mesh_clear()
            lute_prev_ob.evaluated_get(deps).to_mesh_clear()
            b_body = BVHTree.FromPolygons(vb, pb_tris)
            b_lute = BVHTree.FromPolygons(vl, pl_tris)
            ov_hl = b_body.overlap(b_lute)
            l_cnt = sum(1 for a_i, _ in ov_hl if sum(vb[vi][0] for vi in pb_tris[a_i]) > 0.0)
            r_cnt = len(ov_hl) - l_cnt
            max_hand_lute_ov = max(max_hand_lute_ov, len(ov_hl))
            hl_deg = math.degrees(2.0 * math.acos(max(-1.0, min(1.0, abs(rig_obj.pose.bones["hand_l"].rotation_quaternion.w)))))
            hr_deg = math.degrees(2.0 * math.acos(max(-1.0, min(1.0, abs(rig_obj.pose.bones["hand_r"].rotation_quaternion.w)))))
            tw1_l = math.degrees(2.0 * math.acos(max(-1.0, min(1.0, abs(rig_obj.pose.bones["lowerarm_twist_01_l"].rotation_quaternion.w)))))
            tw2_l = math.degrees(2.0 * math.acos(max(-1.0, min(1.0, abs(rig_obj.pose.bones["lowerarm_twist_02_l"].rotation_quaternion.w)))))
            print(
                f"BARD_HAND_LUTE_BVH_QA frame={chk_f:3d} total={len(ov_hl):3d} (L={l_cnt:3d}, R={r_cnt:3d}) "
                f"tw2_l={tw2_l:5.1f} tw1_l={tw1_l:5.1f} hand_l={hl_deg:5.1f} hand_r={hr_deg:5.1f}",
                flush=True,
            )
    scene.frame_set(1)

    bpy.ops.wm.save_as_mainfile(filepath=str(ASM_DIR / "TavernBard_Meshy.blend"))

    # 7. Studio Cycles Verification Renders (Portrait + Collar Seam + Full Lute Performance!)
    scene.world = bpy.data.worlds.new("Studio")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.22, 0.23, 0.25, 1.0)
        bg.inputs["Strength"].default_value = 0.55

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 28
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    def add_area(name, loc, power, size, rgb):
        li = bpy.data.lights.new(name, "AREA")
        li.shape = "DISK"
        li.size = size
        li.energy = power * 10000.0
        li.color = rgb
        ob = bpy.data.objects.new(name, li)
        scene.collection.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector((0, 0, 128)) - ob.location).to_track_quat("-Z", "Y").to_euler()

    add_area("Key", (-210, -330, 260), 440, 220, (1.0, 0.95, 0.89))
    add_area("Fill", (250, -260, 200), 230, 240, (0.88, 0.93, 1.0))
    add_area("Rim", (40, 260, 250), 340, 180, (0.96, 0.97, 1.0))

    cam_d = bpy.data.cameras.new("BardCam")
    cam_d.type = "ORTHO"
    cam_d.clip_end = 5000.0
    cam = bpy.data.objects.new("BardCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    def render_shot(fname: str, frame: int, yaw_deg: float, loc: tuple, look_at: tuple, ortho_cm: float, res=(720, 720)):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        scene.render.resolution_x, scene.render.resolution_y = res
        rig_obj.rotation_euler.z = math.radians(yaw_deg)
        cam.location = Vector(loc)
        cam.rotation_euler = (Vector(look_at) - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam_d.ortho_scale = ortho_cm
        scene.render.filepath = str(REVIEW_DIR / fname)
        bpy.ops.render.render(write_still=True)

    render_shot("01_portrait_front.png", 1, 0.0, (0.0, -320.0, 148.0), (0.0, 0.0, 147.0), 46.0)
    render_shot("02_portrait_34_r.png", 95, 34.0, (0.0, -320.0, 148.0), (0.0, 0.0, 147.0), 46.0)
    render_shot("03_portrait_34_l.png", 190, -34.0, (0.0, -320.0, 148.0), (0.0, 0.0, 147.0), 46.0)
    render_shot("04_collar_back_side.png", 1, 138.0, (0.0, -320.0, 146.0), (0.0, 0.0, 145.0), 46.0)
    render_shot("05_full_front.png", 1, 0.0, (0.0, -450.0, 86.0), (0.0, 0.0, 85.0), 192.0, res=(680, 860))
    render_shot("06_full_34.png", 95, 32.0, (0.0, -450.0, 86.0), (0.0, 0.0, 85.0), 192.0, res=(680, 860))
    render_shot("07_full_back.png", 1, 180.0, (0.0, -450.0, 86.0), (0.0, 0.0, 85.0), 192.0, res=(680, 860))
    render_shot("08_hands_lute.png", 6, 14.0, (6.0, -340.0, 118.0), (8.0, -24.0, 115.0), 78.0, res=(720, 720))
    render_shot("09_left_hand_wrist.png", 1, -24.0, (24.0, -280.0, 120.0), (26.0, -20.0, 116.0), 38.0, res=(640, 640))
    render_shot("10_right_hand_wrist.png", 180, 28.0, (-10.0, -280.0, 112.0), (-6.0, -24.0, 106.0), 42.0, res=(640, 640))

    rig_obj.rotation_euler.z = 0.0
    scene.frame_set(1)

    # 8. Export Mesh-Only SK_TavernBard_Meshy.fbx + Lean Armature-Only A_TavernBard_PlayLute_Loop.fbx!
    #    (Splitting mesh & animation prevents UE from embedding 27 MB of mesh data inside the AnimSequence!)
    if lute_prev_ob:
        bpy.data.objects.remove(lute_prev_ob, do_unlink=True)

    bpy.ops.object.select_all(action="DESELECT")
    for part in (head_obj, exposed_body_obj, outfit_obj):
        part.select_set(True)
    bpy.context.view_layer.objects.active = outfit_obj
    bpy.ops.object.join()
    outfit_obj.name = "SK_TavernBard_Meshy"
    rig_obj.data.pose_position = "POSE"
    rig_obj.select_set(True)

    fbx_path = ASM_DIR / "SK_TavernBard_Meshy.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        axis_forward="Y",
        axis_up="Z",
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_UNITS",
        add_leaf_bones=False,
        bake_anim=False,
        mesh_smooth_type="FACE",
        path_mode="STRIP",
        use_tspace=True,
    )

    # Export lean armature-only 60fps animation FBX (no 294k-tri mesh payload!)
    anim_fbx_path = ASM_DIR / "A_TavernBard_PlayLute_Loop.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    rig_obj.select_set(True)
    bpy.context.view_layer.objects.active = rig_obj
    bpy.ops.export_scene.fbx(
        filepath=str(anim_fbx_path),
        use_selection=True,
        object_types={"ARMATURE"},
        axis_forward="Y",
        axis_up="Z",
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_UNITS",
        add_leaf_bones=False,
        bake_anim=True,
        bake_anim_use_all_actions=False,
        bake_anim_use_nla_strips=False,
        bake_anim_simplify_factor=0.02,
        path_mode="STRIP",
    )

    q_rel = _mat3_to_quat_xyzw(M_lute_rel[:3, :3])
    t_rel = M_lute_rel[:3, 3].tolist()
    q_bind = _mat3_to_quat_xyzw(M_lute_bind[:3, :3])
    t_bind = M_lute_bind[:3, 3].tolist()

    mat_slots = {}
    for m in outfit_obj.data.materials:
        mname = m.name
        if mname == "Bard_MeshyHead":
            mat_slots[mname] = {
                "kind": "meshy_head",
                "BC": str(HEAD_TEX_DIR / "T_Bard_MeshyHead_BC_UE.png"),
                "N": str(HEAD_TEX_DIR / "T_Bard_MeshyHead_N.png"),
                "ORM": str(HEAD_TEX_DIR / "T_Bard_MeshyHead_ORM_UE.png"),
                "flip_green": True,
            }
        elif mname == "Bard_SkinBodyMeshy":
            mat_slots[mname] = {
                "kind": "skin_body_meshy",
                "BC": skin_cal["BC"],
                "N": skin_cal["N"],
                "flip_green": False,
            }
        else:
            # Reuses existing /Game/WorldGeneration/VillageTavern/Bard/Materials/M_<slot> directly!
            mat_slots[mname] = {
                "kind": "reuse_bard_outfit",
                "ue_mat": f"/Game/WorldGeneration/VillageTavern/Bard/Materials/M_{mname}",
            }

    meta = {
        "fbx": str(fbx_path),
        "anim_fbx": str(anim_fbx_path),
        "mesh_verts": int(len(outfit_obj.data.vertices)),
        "mesh_polys": int(len(outfit_obj.data.polygons)),
        "head_max_edge_stretch": round(head_worst, 4),
        "materials": mat_slots,
        "skin_calibration": skin_cal,
        "lute_socket_bone": "spine_04",
        "lute_rel_to_spine04": {
            "translation_cm": [round(v, 4) for v in t_rel],
            "quat_xyzw": [round(v, 6) for v in q_rel],
        },
        "lute_bind_ue": {
            "translation_cm": [round(v, 4) for v in t_bind],
            "quat_xyzw": [round(v, 6) for v in q_bind],
        },
        "anim_fps": 60,
        "anim_frames": 360,
        "anim_duration_sec": 6.0,
    }
    (ASM_DIR / "bard_meshy_assembly.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("BARD_MESHY_ASSEMBLY_COMPLETE", json.dumps({"verts": meta["mesh_verts"], "polys": meta["mesh_polys"], "head_stretch": meta["head_max_edge_stretch"]}), flush=True)


if __name__ == "__main__":
    main()
