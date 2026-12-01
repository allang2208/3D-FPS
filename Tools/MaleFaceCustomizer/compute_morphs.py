"""Compute modular MetaHuman regional morph targets and bidirectional sculpt morphs.

Reads extracted 1-to-1 MetaHuman meshes from F:/FPSGAMEData/ArtProduction/MaleFaceCustomizer20261129/Presets/,
computes Partition-of-Unity modular feature morphs (Face, Eye, Nose, Mouth) + 16 analytical sculpt morphs
with hard neck/back-head/scalp zero-delta locks and rigid eyeball/teeth preservation, validates geometry
gates across single and combined extremes, and exports sparse morph binaries for UE5 GeometryScript baking.
"""

from __future__ import annotations

import json
import math
import pathlib
from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np

PRESET_DIR = pathlib.Path("F:/FPSGAMEData/ArtProduction/MaleFaceCustomizer20261129/Presets")
OUT_DIR = pathlib.Path("F:/FPSGAMEData/ArtProduction/MaleFaceCustomizer20261129/MorphData")

# Exact verified MetaHuman vertex index slices (identical across Jason and all 18 UE 5.8 presets)
SLICE_SKIN = slice(0, 24049)
SLICE_TEETH = slice(24049, 28295)
SLICE_SALIVA = slice(28295, 28955)
SLICE_EYEL = slice(28955, 29725)
SLICE_EYER = slice(29725, 30495)
SLICE_EYESHELL = slice(30495, 31047)
SLICE_LASHES = slice(31047, 33191)
SLICE_EYEEDGE = slice(33191, 33459)
SLICE_CARTILAGE = slice(33459, 33845)
TOTAL_VERTS = 33845


def smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def inv_smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
    return 1.0 - smoothstep(edge0, edge1, x)


def load_pos(name: str) -> np.ndarray:
    arr = np.fromfile(PRESET_DIR / f"{name}_pos.f32", dtype=np.float32).reshape(-1, 3)
    assert arr.shape == (TOTAL_VERTS, 3), f"{name} unexpected shape {arr.shape}"
    return arr


def load_tris(name: str) -> np.ndarray:
    return np.fromfile(PRESET_DIR / f"{name}_tri.i32", dtype=np.int32).reshape(-1, 3)


def umeyama_align(src: np.ndarray, dst: np.ndarray, idx: np.ndarray) -> np.ndarray:
    A = src[idx].astype(np.float64)
    B = dst[idx].astype(np.float64)
    ca, cb = A.mean(axis=0), B.mean(axis=0)
    Ac, Bc = A - ca, B - cb
    H = Ac.T @ Bc
    U, S, Vt = np.linalg.svd(H)
    R = Vt.T @ U.T
    if np.linalg.det(R) < 0:
        Vt[-1, :] *= -1
        S[-1] *= -1
        R = Vt.T @ U.T
    scale = float(S.sum() / np.sum(Ac ** 2))
    aligned = scale * ((src.astype(np.float64) - ca) @ R.T) + cb
    return aligned.astype(np.float32)


def laplacian_smooth_weights(weights: np.ndarray, skin_tris: np.ndarray, n_verts: int, iters: int = 4) -> np.ndarray:
    """Smooth a scalar vertex mask along mesh edges so transitions follow geodesic surface topology."""
    u = skin_tris[:, 0]
    v = skin_tris[:, 1]
    w = skin_tris[:, 2]
    src = np.concatenate([u, v, v, w, w, u])
    dst = np.concatenate([v, u, w, v, u, w])
    deg = np.bincount(src, minlength=n_verts).astype(np.float64)
    deg = np.maximum(deg, 1.0)
    cur = weights.astype(np.float64).copy()
    for _ in range(iters):
        acc = np.bincount(src, weights=cur[dst], minlength=n_verts)
        cur = 0.5 * cur + 0.5 * (acc / deg)
    return cur.astype(np.float32)


def build_masks(jason: np.ndarray, tris: np.ndarray) -> Dict[str, np.ndarray]:
    """Build smooth Partition-of-Unity anatomical masks on skin vertices (0..24048)."""
    skin = jason[SLICE_SKIN]
    n_skin = len(skin)
    skin_tris_mask = (tris[:, 0] < n_skin) & (tris[:, 1] < n_skin) & (tris[:, 2] < n_skin)
    skin_tris = tris[skin_tris_mask]

    eyeL_c = jason[SLICE_EYEL].mean(axis=0)
    eyeR_c = jason[SLICE_EYER].mean(axis=0)
    x0 = float(0.5 * (eyeL_c[0] + eyeR_c[0]))  # ~ -0.186
    u = skin[:, 0] - x0
    au = np.abs(u)
    y = skin[:, 1]
    z = skin[:, 2]

    # 1. Hard anatomical safety envelope:
    #    - Neck seam lock: 0 for Z <= 148.0, ramp 148.0 -> 151.8
    #    - Back-of-head & ear lock: 0 for Y <= 1.0, ramp 1.0 -> 4.2
    #    - Ear pinna shield: dampen |u| > 7.2 when Y < 5.5
    #    - Upper scalp / helmet dome lock: 0 for Z >= 172.5, ramp 172.5 -> 169.0
    w_neck = smoothstep(148.0, 151.8, z)
    w_front = smoothstep(1.0, 4.2, y)
    w_scalp = inv_smoothstep(169.0, 172.5, z)
    ear_zone = smoothstep(7.2, 8.2, au) * inv_smoothstep(3.0, 5.5, y)
    w_safety = w_neck * w_front * w_scalp * (1.0 - ear_zone)

    # 2. Eye region mask (left + right orbital sockets + wide smooth feather up into brow)
    eu_L = skin[:, 0] - eyeL_c[0]
    ez_L = z - (eyeL_c[2] + 0.10)
    d_L = np.sqrt((eu_L / 2.50) ** 2 + (ez_L / 2.05) ** 2)
    eu_R = skin[:, 0] - eyeR_c[0]
    ez_R = z - (eyeR_c[2] + 0.10)
    d_R = np.sqrt((eu_R / 2.50) ** 2 + (ez_R / 2.05) ** 2)
    d_eye = np.minimum(d_L, d_R)
    w_eye = inv_smoothstep(0.62, 1.38, d_eye) * smoothstep(6.0, 8.2, y) * smoothstep(0.80, 1.55, au)

    # 3. Nose region mask (tapered nasal bridge + wider alae/nostrils)
    nose_rx = 1.25 + 1.10 * np.exp(-((z - 160.5) / 1.55) ** 2)
    d_nose_u = au / nose_rx
    w_nose_u = inv_smoothstep(0.60, 1.28, d_nose_u)
    w_nose_z = smoothstep(158.8, 160.0, z) * inv_smoothstep(163.8, 165.6, z)
    w_nose_y = smoothstep(8.2, 10.0, y)
    w_nose = w_nose_u * w_nose_z * w_nose_y

    # 4. Mouth region mask (lips, corners, philtrum, AND interior oral bag so inner mouth stays coherent)
    d_mouth = np.sqrt((u / 3.85) ** 2 + ((z - 157.25) / 2.15) ** 2)
    w_mouth_outer = inv_smoothstep(0.58, 1.22, d_mouth) * smoothstep(6.8, 9.0, y)
    w_oral_bag = inv_smoothstep(0.55, 1.05, np.sqrt((u / 3.8) ** 2 + ((z - 157.2) / 2.3) ** 2)) * smoothstep(3.8, 5.5, y) * inv_smoothstep(8.8, 10.2, y)
    w_mouth = np.maximum(w_mouth_outer, w_oral_bag)

    # Geodesic Laplacian smoothing along skin topology to eliminate steep gradients across eyelid/lip creases
    w_eye = laplacian_smooth_weights(w_eye, skin_tris, n_skin, iters=6)
    w_nose = laplacian_smooth_weights(w_nose, skin_tris, n_skin, iters=4)
    w_mouth = laplacian_smooth_weights(w_mouth, skin_tris, n_skin, iters=4)

    # Normalize overlapping feature masks so sum <= 1.0 everywhere (Partition of Unity!)
    feat_sum = w_eye + w_nose + w_mouth
    safe_denom = np.where(feat_sum > 1.0, feat_sum, 1.0)
    w_eye = w_eye / safe_denom
    w_nose = w_nose / safe_denom
    w_mouth = w_mouth / safe_denom

    # Apply hard safety envelope strictly last so locked boundaries stay exact 0.0
    w_eye_s = w_safety * w_eye
    w_nose_s = w_safety * w_nose
    w_mouth_s = w_safety * w_mouth
    w_face_s = w_safety * np.clip(1.0 - (w_eye + w_nose + w_mouth), 0.0, 1.0)

    return {
        "x0": np.array([x0], dtype=np.float32),
        "safety": w_safety.astype(np.float32),
        "face": w_face_s.astype(np.float32),
        "eye": w_eye_s.astype(np.float32),
        "nose": w_nose_s.astype(np.float32),
        "mouth": w_mouth_s.astype(np.float32),
    }


def apply_rigid_eye_delta(delta: np.ndarray, jason: np.ndarray, x0: float, dL: np.ndarray, dR: np.ndarray) -> None:
    """Apply pure rigid translation to left & right eyeball groups so spheres never deform."""
    delta[SLICE_EYEL] = dL
    delta[SLICE_EYER] = dR
    for sl in (SLICE_EYESHELL, SLICE_EYEEDGE, SLICE_CARTILAGE):
        pts = jason[sl]
        is_L = pts[:, 0] > x0
        delta[sl][is_L] = dL
        delta[sl][~is_L] = dR


def build_feature_morphs(
    jason: np.ndarray,
    aligned: Dict[str, np.ndarray],
    masks: Dict[str, np.ndarray],
) -> Tuple[Dict[str, np.ndarray], Dict[str, dict]]:
    """Build 24 orthogonal modular feature morphs (6 Face, 6 Eye, 6 Nose, 6 Mouth)."""
    x0 = float(masks["x0"][0])
    morphs: Dict[str, np.ndarray] = {}
    meta: Dict[str, dict] = {}

    def blend_target(spec: List[Tuple[str, float]]) -> np.ndarray:
        out = np.zeros_like(jason, dtype=np.float64)
        total_w = sum(w for _, w in spec)
        for name, w in spec:
            out += (w / total_w) * aligned[name].astype(np.float64)
        return out.astype(np.float32)

    # 6 Face Shape archetypes (distinct, realistic, male-focused + youthful East Asian option)
    face_specs = [
        ("MFC_Face_1", "清秀瓜子", [("preset_Aoi", 0.55), ("preset_Aera", 0.45)]),
        ("MFC_Face_2", "俊朗窄颌", [("preset_Mateo", 1.0)]),
        ("MFC_Face_3", "立体深邃", [("preset_Lorenzo", 1.0)]),
        ("MFC_Face_4", "棱角方颌", [("preset_Victor", 1.0)]),
        ("MFC_Face_5", "硬朗宽颌", [("preset_Bruce", 1.0)]),
        ("MFC_Face_6", "厚重国字", [("preset_Jorge", 1.0)]),
    ]
    for mname, label, spec in face_specs:
        tgt = blend_target(spec)
        d = np.zeros_like(jason, dtype=np.float32)
        d[SLICE_SKIN] = (tgt[SLICE_SKIN] - jason[SLICE_SKIN]) * masks["face"][:, None]
        morphs[mname] = d
        meta[mname] = {"category": "face", "label": label, "sources": spec}

    # 6 Eye archetypes (with rigid eyeball group translation + 1-to-1 eyelash following)
    eye_specs = [
        ("MFC_Eye_1", "清澈大眼", [("preset_Isaiah", 1.0)]),
        ("MFC_Eye_2", "俊秀杏眼", [("preset_Aoi", 0.55), ("preset_Kelvin", 0.45)]),
        ("MFC_Eye_3", "星眸剑眼", [("preset_Mateo", 1.0)]),
        ("MFC_Eye_4", "深邃欧眼", [("preset_Lorenzo", 1.0)]),
        ("MFC_Eye_5", "锐利丹凤", [("preset_Orlando", 1.0)]),
        ("MFC_Eye_6", "冷峻鹰眼", [("preset_Bruce", 1.0)]),
    ]
    j_eL = jason[SLICE_EYEL].mean(axis=0)
    j_eR = jason[SLICE_EYER].mean(axis=0)
    for mname, label, spec in eye_specs:
        tgt = blend_target(spec)
        d = np.zeros_like(jason, dtype=np.float32)
        d[SLICE_SKIN] = (tgt[SLICE_SKIN] - jason[SLICE_SKIN]) * masks["eye"][:, None]
        # Rigid eyeball displacement
        dL = tgt[SLICE_EYEL].mean(axis=0) - j_eL
        dR = tgt[SLICE_EYER].mean(axis=0) - j_eR
        apply_rigid_eye_delta(d, jason, x0, dL, dR)
        # Eyelashes follow exact MetaHuman target positions
        d[SLICE_LASHES] = tgt[SLICE_LASHES] - jason[SLICE_LASHES]
        morphs[mname] = d
        meta[mname] = {"category": "eye", "label": label, "sources": spec}

    # 6 Nose archetypes
    nose_specs = [
        ("MFC_Nose_1", "秀气小鼻", [("preset_Aera", 0.5), ("preset_Aoi", 0.5)]),
        ("MFC_Nose_2", "直挺清鼻", [("preset_Kelvin", 1.0)]),
        ("MFC_Nose_3", "精致高鼻", [("preset_Mateo", 1.0)]),
        ("MFC_Nose_4", "雕塑鹰鼻", [("preset_Lorenzo", 1.0)]),
        ("MFC_Nose_5", "英挺直鼻", [("preset_Victor", 1.0)]),
        ("MFC_Nose_6", "厚实硬鼻", [("preset_Bruce", 1.0)]),
    ]
    for mname, label, spec in nose_specs:
        tgt = blend_target(spec)
        d = np.zeros_like(jason, dtype=np.float32)
        d[SLICE_SKIN] = (tgt[SLICE_SKIN] - jason[SLICE_SKIN]) * masks["nose"][:, None]
        morphs[mname] = d
        meta[mname] = {"category": "nose", "label": label, "sources": spec}

    # 6 Mouth archetypes (with rigid teeth & saliva translation so teeth stay behind lips)
    mouth_specs = [
        ("MFC_Mouth_1", "薄唇清冽", [("preset_Lorenzo", 1.0)]),
        ("MFC_Mouth_2", "匀称少年", [("preset_Aoi", 1.0)]),
        ("MFC_Mouth_3", "立体微翘", [("preset_Mateo", 1.0)]),
        ("MFC_Mouth_4", "饱满俊唇", [("preset_Isaiah", 1.0)]),
        ("MFC_Mouth_5", "硬朗平唇", [("preset_Victor", 1.0)]),
        ("MFC_Mouth_6", "丰厚深唇", [("preset_Cameron", 1.0)]),
    ]
    j_teeth = jason[SLICE_TEETH].mean(axis=0)
    for mname, label, spec in mouth_specs:
        tgt = blend_target(spec)
        d = np.zeros_like(jason, dtype=np.float32)
        d[SLICE_SKIN] = (tgt[SLICE_SKIN] - jason[SLICE_SKIN]) * masks["mouth"][:, None]
        d_teeth = tgt[SLICE_TEETH].mean(axis=0) - j_teeth
        d[SLICE_TEETH] = d_teeth
        d[SLICE_SALIVA] = d_teeth
        morphs[mname] = d
        meta[mname] = {"category": "mouth", "label": label, "sources": spec}

    return morphs, meta


def build_sculpt_morphs(
    jason: np.ndarray,
    masks: Dict[str, np.ndarray],
) -> Tuple[Dict[str, np.ndarray], Dict[str, dict]]:
    """Build 16 continuous bidirectional analytical sculpt morphs (-1.0 .. +1.0)."""
    skin = jason[SLICE_SKIN]
    w_safe = masks["safety"]
    x0 = float(masks["x0"][0])
    u = skin[:, 0] - x0
    au = np.abs(u)
    sgn = np.tanh(u / 0.85)  # smooth odd sign function (zero at midline, +-1 away from midline)
    y = skin[:, 1]
    z = skin[:, 2]

    eyeL_c = jason[SLICE_EYEL].mean(axis=0)
    eyeR_c = jason[SLICE_EYER].mean(axis=0)
    lashes = jason[SLICE_LASHES]

    morphs: Dict[str, np.ndarray] = {}
    meta: Dict[str, dict] = {}

    def new_delta() -> np.ndarray:
        return np.zeros_like(jason, dtype=np.float32)

    # --- FACE SHAPE (7) ---
    # 1. JawWidth (+1 wider jaw, -1 slimmer jaw)
    d = new_delta()
    w = w_safe * smoothstep(1.8, 4.8, au) * smoothstep(149.8, 152.2, z) * inv_smoothstep(156.5, 160.2, z) * smoothstep(1.5, 4.2, y)
    d[SLICE_SKIN, 0] = 0.85 * w * sgn
    morphs["MFC_Sculpt_JawWidth"] = d
    meta["MFC_Sculpt_JawWidth"] = {"category": "sculpt_face", "label": "下颌宽窄"}

    # 2. ChinLength (+1 longer/lower chin, -1 shorter/higher chin)
    d = new_delta()
    w = w_safe * inv_smoothstep(2.2, 6.2, au) * smoothstep(149.6, 151.8, z) * inv_smoothstep(154.6, 156.8, z) * smoothstep(4.2, 7.2, y)
    d[SLICE_SKIN, 2] = -0.68 * w
    d[SLICE_SKIN, 1] = 0.14 * w
    morphs["MFC_Sculpt_ChinLength"] = d
    meta["MFC_Sculpt_ChinLength"] = {"category": "sculpt_face", "label": "下巴长短"}

    # 3. ChinShape (+1 square/broad chin, -1 tapered V-chin)
    d = new_delta()
    w_sides = w_safe * smoothstep(0.6, 2.4, au) * inv_smoothstep(3.2, 5.8, au) * smoothstep(150.2, 152.2, z) * inv_smoothstep(154.8, 156.8, z) * smoothstep(5.5, 8.2, y)
    w_tip = w_safe * inv_smoothstep(0.8, 2.4, au) * smoothstep(150.2, 152.0, z) * inv_smoothstep(154.2, 155.8, z) * smoothstep(6.5, 9.0, y)
    d[SLICE_SKIN, 0] = 0.55 * w_sides * sgn
    d[SLICE_SKIN, 2] = 0.18 * w_tip  # +1 flattens tip slightly; -1 extends sharp V tip slightly
    morphs["MFC_Sculpt_ChinShape"] = d
    meta["MFC_Sculpt_ChinShape"] = {"category": "sculpt_face", "label": "下巴方尖"}

    # 4. CheekWidth (+1 wider cheekbones, -1 narrower cheekbones)
    d = new_delta()
    w = w_safe * smoothstep(3.2, 6.0, au) * smoothstep(157.8, 160.4, z) * inv_smoothstep(163.5, 166.5, z) * smoothstep(2.0, 5.2, y)
    d[SLICE_SKIN, 0] = 0.72 * w * sgn
    d[SLICE_SKIN, 1] = 0.20 * w
    morphs["MFC_Sculpt_CheekWidth"] = d
    meta["MFC_Sculpt_CheekWidth"] = {"category": "sculpt_face", "label": "颧骨宽窄"}

    # 5. CheekHeight (+1 higher cheekbones, -1 lower cheekbones)
    d = new_delta()
    w = w_safe * smoothstep(2.5, 5.2, au) * inv_smoothstep(6.8, 8.8, au) * smoothstep(158.0, 160.2, z) * inv_smoothstep(162.8, 164.8, z) * smoothstep(4.5, 7.5, y)
    # Exclude eye mask so eye sockets never squash!
    w = w * (1.0 - masks["eye"])
    d[SLICE_SKIN, 2] = 0.45 * w
    d[SLICE_SKIN, 1] = 0.25 * w
    morphs["MFC_Sculpt_CheekHeight"] = d
    meta["MFC_Sculpt_CheekHeight"] = {"category": "sculpt_face", "label": "颧骨高低"}

    # 6. CheekFullness (+1 fuller cheeks, -1 leaner/hollow cheeks)
    d = new_delta()
    w = w_safe * smoothstep(2.4, 4.8, au) * inv_smoothstep(6.5, 8.6, au) * smoothstep(153.5, 156.2, z) * inv_smoothstep(160.0, 162.8, z) * smoothstep(4.2, 7.2, y)
    w = w * (1.0 - masks["mouth"])
    d[SLICE_SKIN, 0] = 0.50 * w * sgn
    d[SLICE_SKIN, 1] = 0.36 * w
    morphs["MFC_Sculpt_CheekFullness"] = d
    meta["MFC_Sculpt_CheekFullness"] = {"category": "sculpt_face", "label": "面颊丰瘦"}

    # 7. ForeheadWidth (+1 wider temples/forehead, -1 narrower)
    d = new_delta()
    w = w_safe * smoothstep(2.0, 5.2, au) * smoothstep(165.4, 167.4, z) * inv_smoothstep(170.2, 172.2, z) * smoothstep(2.5, 5.5, y)
    d[SLICE_SKIN, 0] = 0.62 * w * sgn
    morphs["MFC_Sculpt_ForeheadWidth"] = d
    meta["MFC_Sculpt_ForeheadWidth"] = {"category": "sculpt_face", "label": "额头宽窄"}

    # --- EYES & BROWS (4) ---
    # 8. EyeSpacing (+1 wider-set eyes, -1 closer-set eyes)
    #    Rigidly translates eyeballs + shell + edge + cartilage + lashes by +-0.36 cm!
    d = new_delta()
    amp_eye_x = 0.36
    # Use smooth eye socket envelope that equals 1.0 across entire eyeball/eyelid area
    dL_e = np.sqrt(((skin[:, 0] - eyeL_c[0]) / 2.2) ** 2 + ((z - eyeL_c[2]) / 1.75) ** 2)
    dR_e = np.sqrt(((skin[:, 0] - eyeR_c[0]) / 2.2) ** 2 + ((z - eyeR_c[2]) / 1.75) ** 2)
    w_eL = w_safe * inv_smoothstep(0.78, 1.28, dL_e) * smoothstep(6.0, 8.0, y) * smoothstep(0.55, 1.25, u)
    w_eR = w_safe * inv_smoothstep(0.78, 1.28, dR_e) * smoothstep(6.0, 8.0, y) * smoothstep(0.55, 1.25, -u)
    d[SLICE_SKIN, 0] = amp_eye_x * (w_eL - w_eR)
    apply_rigid_eye_delta(d, jason, x0, np.array([amp_eye_x, 0.0, 0.0], dtype=np.float32), np.array([-amp_eye_x, 0.0, 0.0], dtype=np.float32))
    is_lash_L = lashes[:, 0] > x0
    d[SLICE_LASHES, 0] = np.where(is_lash_L, amp_eye_x, -amp_eye_x)
    morphs["MFC_Sculpt_EyeSpacing"] = d
    meta["MFC_Sculpt_EyeSpacing"] = {"category": "sculpt_eye", "label": "眼距宽窄"}

    # 9. EyeHeight (+1 higher eyes, -1 lower eyes)
    d = new_delta()
    amp_eye_z = 0.36
    w_e_both = w_safe * inv_smoothstep(0.78, 1.30, np.minimum(dL_e, dR_e)) * smoothstep(6.0, 8.0, y) * smoothstep(0.75, 1.35, au)
    d[SLICE_SKIN, 2] = amp_eye_z * w_e_both
    apply_rigid_eye_delta(d, jason, x0, np.array([0.0, 0.0, amp_eye_z], dtype=np.float32), np.array([0.0, 0.0, amp_eye_z], dtype=np.float32))
    d[SLICE_LASHES, 2] = amp_eye_z
    morphs["MFC_Sculpt_EyeHeight"] = d
    meta["MFC_Sculpt_EyeHeight"] = {"category": "sculpt_eye", "label": "眼位高低"}

    # 10. EyeTilt (+1 upturned outer corners / phoenix eyes, -1 downturned gentle eyes)
    #     Pure X-Z rotation around each eye center -> eyeballs stay untouched spherical at center!
    d = new_delta()
    ang = math.radians(6.5)
    c_a, s_a = math.cos(ang), math.sin(ang)
    # Skin: rotate left eye CCW (+ang), right eye CW (-ang) in (x, z) so outer corners lift for +1
    w_tL = w_safe * inv_smoothstep(0.72, 1.25, dL_e) * smoothstep(6.5, 8.5, y) * smoothstep(0.75, 1.45, u)
    w_tR = w_safe * inv_smoothstep(0.72, 1.25, dR_e) * smoothstep(6.5, 8.5, y) * smoothstep(0.75, 1.45, -u)
    dxL = skin[:, 0] - eyeL_c[0]
    dzL = z - eyeL_c[2]
    rxL = (dxL * c_a - dzL * s_a) - dxL
    rzL = (dxL * s_a + dzL * c_a) - dzL
    dxR = skin[:, 0] - eyeR_c[0]
    dzR = z - eyeR_c[2]
    rxR = (dxR * c_a + dzR * s_a) - dxR
    rzR = (-dxR * s_a + dzR * c_a) - dzR
    d[SLICE_SKIN, 0] = w_tL * rxL + w_tR * rxR
    d[SLICE_SKIN, 2] = w_tL * rzL + w_tR * rzR
    # Rotate lashes identically around respective eye centers
    lx = lashes[:, 0]
    lz = lashes[:, 2]
    for is_left, ec, sign_a in ((True, eyeL_c, 1.0), (False, eyeR_c, -1.0)):
        m = (lx > x0) if is_left else (lx <= x0)
        ddx = lx[m] - ec[0]
        ddz = lz[m] - ec[2]
        sa = sign_a * s_a
        d[SLICE_LASHES, 0][m] = (ddx * c_a - ddz * sa) - ddx
        d[SLICE_LASHES, 2][m] = (ddx * sa + ddz * c_a) - ddz
    morphs["MFC_Sculpt_EyeTilt"] = d
    meta["MFC_Sculpt_EyeTilt"] = {"category": "sculpt_eye", "label": "眼角倾斜"}

    # 11. BrowDepth (+1 prominent deep masculine brow ridge, -1 flatter softer brow)
    d = new_delta()
    w = w_safe * inv_smoothstep(3.8, 6.2, au) * smoothstep(165.4, 166.5, z) * inv_smoothstep(168.0, 169.8, z) * smoothstep(7.5, 9.8, y)
    w = w * (1.0 - masks["eye"] * 0.7)
    d[SLICE_SKIN, 1] = 0.55 * w
    d[SLICE_SKIN, 2] = -0.15 * w
    morphs["MFC_Sculpt_BrowDepth"] = d
    meta["MFC_Sculpt_BrowDepth"] = {"category": "sculpt_eye", "label": "眉骨深浅"}

    # --- NOSE & MOUTH (5) ---
    # 12. NoseHeight (+1 higher/taller nasal bridge & tip, -1 lower/softer bridge)
    d = new_delta()
    w_n = masks["nose"] * smoothstep(159.4, 160.4, z)
    d[SLICE_SKIN, 1] = 0.55 * w_n
    morphs["MFC_Sculpt_NoseHeight"] = d
    meta["MFC_Sculpt_NoseHeight"] = {"category": "sculpt_nose", "label": "鼻梁高低"}

    # 13. NoseWidth (+1 wider nostrils/wings, -1 slimmer narrow nose)
    d = new_delta()
    w_nw = masks["nose"] * smoothstep(0.35, 1.35, au) * smoothstep(159.3, 160.1, z) * inv_smoothstep(161.6, 163.4, z)
    d[SLICE_SKIN, 0] = 0.42 * w_nw * sgn
    morphs["MFC_Sculpt_NoseWidth"] = d
    meta["MFC_Sculpt_NoseWidth"] = {"category": "sculpt_nose", "label": "鼻翼宽窄"}

    # 14. NoseLength (+1 longer downward nose tip, -1 shorter upturned tip)
    d = new_delta()
    w_nl = masks["nose"] * smoothstep(159.2, 160.2, z) * inv_smoothstep(161.8, 163.8, z) * smoothstep(10.2, 12.0, y)
    d[SLICE_SKIN, 2] = -0.40 * w_nl
    d[SLICE_SKIN, 1] = 0.12 * w_nl
    morphs["MFC_Sculpt_NoseLength"] = d
    meta["MFC_Sculpt_NoseLength"] = {"category": "sculpt_nose", "label": "鼻尖长短"}

    # 15. MouthWidth (+1 wider mouth corners, -1 smaller narrower mouth)
    d = new_delta()
    w_mw = w_safe * smoothstep(0.7, 2.2, au) * inv_smoothstep(3.2, 4.6, au) * smoothstep(155.4, 156.6, z) * inv_smoothstep(158.2, 159.4, z) * smoothstep(8.2, 10.2, y)
    d[SLICE_SKIN, 0] = 0.46 * w_mw * sgn
    morphs["MFC_Sculpt_MouthWidth"] = d
    meta["MFC_Sculpt_MouthWidth"] = {"category": "sculpt_mouth", "label": "嘴角宽窄"}

    # 16. LipThickness (+1 fuller thicker lips, -1 sleeker thinner lips)
    #     Only deforms outer lip surface (y > 9.6) so teeth remain untouched inside!
    d = new_delta()
    lip_z0 = 157.32  # exact mouth slit Z
    w_lip_base = w_safe * inv_smoothstep(1.8, 3.3, au) * smoothstep(155.5, 156.4, z) * inv_smoothstep(158.2, 159.1, z) * smoothstep(9.8, 11.1, y)
    lip_dir_z = np.tanh((z - lip_z0) / 0.35)  # +1 on upper lip, -1 on lower lip, 0 at lip seam
    d[SLICE_SKIN, 2] = 0.24 * w_lip_base * lip_dir_z
    d[SLICE_SKIN, 1] = 0.26 * w_lip_base
    morphs["MFC_Sculpt_LipThickness"] = d
    meta["MFC_Sculpt_LipThickness"] = {"category": "sculpt_mouth", "label": "唇部厚薄"}

    return morphs, meta


def compute_face_normals(verts: np.ndarray, tris: np.ndarray) -> np.ndarray:
    v0 = verts[tris[:, 0]]
    v1 = verts[tris[:, 1]]
    v2 = verts[tris[:, 2]]
    n = np.cross(v1 - v0, v2 - v0)
    lens = np.linalg.norm(n, axis=1, keepdims=True)
    return n / np.maximum(lens, 1e-12)


def validate_all(
    jason: np.ndarray,
    tris: np.ndarray,
    morphs: Dict[str, np.ndarray],
    meta: Dict[str, dict],
    aligned: Dict[str, np.ndarray],
) -> dict:
    """Run hard safety & geometry integrity gates on every single morph and extreme combinations."""
    skin = jason[SLICE_SKIN]
    neck_idx = np.where(skin[:, 2] <= 148.0)[0]
    back_idx = np.where(skin[:, 1] <= 1.0)[0]
    scalp_idx = np.where(skin[:, 2] >= 172.5)[0]

    # Filter triangles purely on skin (0..24048) with non-degenerate base area
    skin_tris_mask = (tris[:, 0] < 24049) & (tris[:, 1] < 24049) & (tris[:, 2] < 24049)
    skin_tris = tris[skin_tris_mask]
    e1 = jason[skin_tris[:, 1]] - jason[skin_tris[:, 0]]
    e2 = jason[skin_tris[:, 2]] - jason[skin_tris[:, 0]]
    base_area = 0.5 * np.linalg.norm(np.cross(e1, e2), axis=1)
    valid_tris = skin_tris[base_area > 1e-6]
    base_normals = compute_face_normals(jason, valid_tris)

    # Precompute valid reference normals for all aligned presets so natural MetaHuman
    # eyelid crease folds (which turn >90 deg relative to Jason) are distinguished from true inversions.
    preset_normals = {k: compute_face_normals(v, valid_tris) for k, v in aligned.items()}

    # Eyeball & teeth reference internal radii (float64 for accuracy)
    def rel_radii(pts: np.ndarray) -> np.ndarray:
        p64 = pts.astype(np.float64)
        c = p64.mean(axis=0)
        return np.linalg.norm(p64 - c, axis=1)

    r_eyeL_0 = rel_radii(jason[SLICE_EYEL])
    r_eyeR_0 = rel_radii(jason[SLICE_EYER])
    r_teeth_0 = rel_radii(jason[SLICE_TEETH])

    report = {"morphs": {}, "combo_tests": [], "all_passed": True}

    def check_state(label: str, pos: np.ndarray, delta_total: np.ndarray, ref_preset_names: List[str]) -> dict:
        has_nan = bool(np.isnan(pos).any() or np.isinf(pos).any())
        neck_max = float(np.linalg.norm(delta_total[neck_idx], axis=1).max())
        back_max = float(np.linalg.norm(delta_total[back_idx], axis=1).max())
        scalp_max = float(np.linalg.norm(delta_total[scalp_idx], axis=1).max())
        max_disp = float(np.linalg.norm(delta_total, axis=1).max())
        nn = compute_face_normals(pos, valid_tris)
        # Triangle is truly inverted only if its normal disagrees with Jason AND every active reference preset
        best_dot = np.sum(nn * base_normals, axis=1)
        for pn in ref_preset_names:
            best_dot = np.maximum(best_dot, np.sum(nn * preset_normals[pn], axis=1))
        flipped = int(np.sum(best_dot <= 0.0))
        min_dot = float(best_dot.min())
        eyeL_err = float(np.abs(rel_radii(pos[SLICE_EYEL]) - r_eyeL_0).max())
        eyeR_err = float(np.abs(rel_radii(pos[SLICE_EYER]) - r_eyeR_0).max())
        teeth_err = float(np.abs(rel_radii(pos[SLICE_TEETH]) - r_teeth_0).max())
        # 5e-4 cm = 0.005 mm tolerance covers IEEE-754 float32 rounding at Z~165cm
        passed = (
            (not has_nan)
            and neck_max < 1e-6
            and back_max < 1e-6
            and scalp_max < 1e-6
            and flipped == 0
            and eyeL_err < 5e-4
            and eyeR_err < 5e-4
            and teeth_err < 5e-4
        )
        if not passed:
            report["all_passed"] = False
        return {
            "label": label,
            "passed": passed,
            "max_disp_cm": round(max_disp, 4),
            "neck_max": neck_max,
            "back_max": back_max,
            "scalp_max": scalp_max,
            "flipped_tris": flipped,
            "min_best_dot": round(min_dot, 4),
            "eyeL_rigid_err": round(eyeL_err, 6),
            "eyeR_rigid_err": round(eyeR_err, 6),
            "teeth_rigid_err": round(teeth_err, 6),
        }

    # Check every single morph (+1.0, and -1.0 for sculpt morphs)
    for name, d in morphs.items():
        refs = [src for src, _ in meta[name].get("sources", [])]
        res_p = check_state(f"{name}@+1", jason + d, d, refs)
        entry = {"pos": res_p, "active_verts": int(np.sum(np.linalg.norm(d, axis=1) > 1e-4))}
        if name.startswith("MFC_Sculpt_"):
            res_n = check_state(f"{name}@-1", jason - d, -d, [])
            entry["neg"] = res_n
        report["morphs"][name] = entry

    # Test 10 worst-case simultaneous multi-morph extreme combinations
    rng = np.random.default_rng(20261129)
    faces = [k for k in morphs if k.startswith("MFC_Face_")]
    eyes = [k for k in morphs if k.startswith("MFC_Eye_")]
    noses = [k for k in morphs if k.startswith("MFC_Nose_")]
    mouths = [k for k in morphs if k.startswith("MFC_Mouth_")]
    sculpts = [k for k in morphs if k.startswith("MFC_Sculpt_")]

    for i in range(10):
        dt = np.zeros_like(jason, dtype=np.float32)
        picks = [faces[i % len(faces)], eyes[(i * 2) % len(eyes)], noses[(i * 3) % len(noses)], mouths[(i * 5) % len(mouths)]]
        refs: List[str] = []
        for pk in picks:
            dt += morphs[pk]
            refs.extend(src for src, _ in meta[pk].get("sources", []))
        # Add 6 simultaneous extreme sculpt sliders (+1 or -1)
        chosen_s = rng.choice(sculpts, size=6, replace=False)
        for sk in chosen_s:
            w = 1.0 if (rng.random() > 0.5) else -1.0
            dt += w * morphs[sk]
        report["combo_tests"].append(check_state(f"ExtremeCombo_{i}", jason + dt, dt, refs))

    return report


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    jason = load_pos("jason_head")
    tris = load_tris("jason_head")
    skin = jason[SLICE_SKIN]
    face_idx = np.where((skin[:, 1] > 2.0) & (skin[:, 2] > 149.0) & (skin[:, 2] < 171.0))[0]

    preset_names = sorted([p.stem[:-4] for p in PRESET_DIR.glob("preset_*_pos.f32")])
    aligned: Dict[str, np.ndarray] = {}
    for pname in preset_names:
        aligned[pname] = umeyama_align(load_pos(pname), jason, face_idx)

    masks = build_masks(jason, tris)
    feat_morphs, feat_meta = build_feature_morphs(jason, aligned, masks)
    sculpt_morphs, sculpt_meta = build_sculpt_morphs(jason, masks)

    all_morphs = {**feat_morphs, **sculpt_morphs}
    all_meta = {**feat_meta, **sculpt_meta}

    report = validate_all(jason, tris, all_morphs, all_meta, aligned)

    # Export sparse binaries for fast stdlib loading inside UE 5.8 Python
    manifest = {"total_verts": TOTAL_VERTS, "morph_count": len(all_morphs), "morphs": []}
    for name, d in all_morphs.items():
        mags = np.linalg.norm(d, axis=1)
        idx = np.where(mags > 1e-4)[0].astype(np.int32)
        dlt = d[idx].astype(np.float32)
        idx.tofile(OUT_DIR / f"{name}.idx.i32")
        dlt.tofile(OUT_DIR / f"{name}.dlt.f32")
        manifest["morphs"].append({
            "name": name,
            **all_meta[name],
            "active_verts": int(len(idx)),
            "max_disp_cm": round(float(mags.max()), 4),
        })

    (OUT_DIR / "morph_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    (OUT_DIR / "validation_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    # Concise summary printout
    print(f"Exported {len(all_morphs)} morph targets to {OUT_DIR}")
    print(f"ALL GATES PASSED: {report['all_passed']}")
    failed_items = []
    for k, v in report["morphs"].items():
        if not v["pos"]["passed"]:
            failed_items.append((k + "@+1", v["pos"]))
        if "neg" in v and not v["neg"]["passed"]:
            failed_items.append((k + "@-1", v["neg"]))
    for c in report["combo_tests"]:
        if not c["passed"]:
            failed_items.append((c["label"], c))
    if failed_items:
        print("FAILED ITEMS:")
        for lbl, info in failed_items:
            print(" ", lbl, info)
    else:
        print("All 40 morphs (+1/-1) & 10 extreme multi-morph combos passed with 0 flipped tris, 0 neck/back/scalp delta, 0 eyeball/teeth distortion!")


if __name__ == "__main__":
    main()
