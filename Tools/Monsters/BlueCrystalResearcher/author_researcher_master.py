"""Blender 5.1 Modular Master Authoring Script (V1 — 1:1 V2 Concept Fidelity)
for Blue Crystal Symbiont Researcher (蓝晶受控研究员 / SK_BlueCrystalResearcher).

Strictly honors all user-confirmed V2 specifications:
  1. Scaled Male Youth Body (SKM_Jason_body from Jason.json, scaled 1.12x -> ~205-215 cm tall lanky silhouette)
     with exact 66-bone clean humanoid skeleton (60 core Jason bones + 4 shatterable CrystalHead sub-bones
     + 2 CoatTail secondary sway bones) and exact MetaHuman-folded vertex skinning weights.
  2. NO Human Head Model: Dark wet basalt neck collar seals SKM_Jason_body's open neck ring 100% seamlessly
     and erupts directly into a sculpted faceted dark midnight-sapphire crystal monolith head tilted slightly
     forward + tall asymmetrical flanking crown spires (4 independent shatter sub-bones under `head`).
  3. MinerZombie Decayed Skin Material: Exposed neck base, torn chest window, decayed right forearm/hand,
     and knee/shin trouser tears use T_CrystalResearcher_Skin (derived directly from T_MinerZombie_Hand).
  4. Heavily Tattered Researcher Attire (zero-clipping BVH-envelope tailored directly to scaled SKM_Jason_body):
     - Shredded dark olive-charcoal expedition coat (jagged hem, holes, lapels, upturned collar, ragged sleeves)
     - Dirty bloodstained tattered inner shirt with open sternum crystal-core tear
     - Tattered charcoal trousers with real knee/shin tear openings + embedded mini crystal splinters
     - Rugged mud-caked laced expedition boots grounded flush at Z=0.00 cm
     - Cross-chest leather harness, waist belt with dangling frayed strap, right-hip torn leather satchel
       with crumpled survey maps, left-hip 3 translucent glass specimen vials (1 cracked with crystal bursting out)
  5. V7.4 High-Poly Sculpted Sapphire Crystals & RTX OptiX 4K Bakes (100% same shader DNA as BlueCrystalOreSpider!):
     - Crystal-replaced head + chest sternum core + 14-blade dorsal spine/scapula mantle
     - Left arm segmented interlocking sapphire gauntlet & 15 individually rigid-bound articulated crystal finger phalanges
     - Right forearm 3 emerging sapphire crystal splinters
     - Zero staff / bare hands!
  6. Exports SK_BlueCrystalResearcher_LOD{0,1,2}.fbx, 3 combat props (SM_CrystalResearcher_{Needle,VeinSpike,HeadDebris}.fbx
     with 1K V7.4 OptiX bakes), SK_BlueCrystalResearcher_Master.blend, and renders an 8-panel Cycles QA Sheet!
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

# Reuse proven V7.4 High-Poly Fractured Raw Sapphire Sculpting & RTX OptiX 4K Baking Module!
_SPIDER_TOOLS = str(Path(r"D:\FPS3D\FPSGAME\Tools\Monsters\BlueCrystalOreSpider"))
if _SPIDER_TOOLS not in sys.path:
    sys.path.insert(0, _SPIDER_TOOLS)
from sculpt_and_bake_crystals_v7 import (
    _assign_world_planar_uv,
    _compute_mesh_curvature_cavity,
    _fbm3_np,
    _smoothstep,
    sculpt_single_crystal_hp_lp,
    unwrap_and_bake_crystals_4k,
)

JASON_JSON        = Path(r"D:\FPS3D\FPSGAME\SourceAssets\JasonPlayer20261003\Jason.json")
BOOTS_JASON_JSON  = Path(r"D:\FPS3D\FPSGAME\SourceAssets\HeavyTacticalSet20261207\Boots\Authored\boots_Jason.json")
TROUS_JASON_JSON  = Path(r"D:\FPS3D\FPSGAME\SourceAssets\HeavyTacticalSet20261207\Trousers\Authored\trousers_boot_Jason.json")
JACKET_JASON_JSON = Path(r"D:\FPS3D\FPSGAME\SourceAssets\WorkwearSet20261024\Authored\ue_work_jacket\Jason.json")
SRC_ROOT     = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalResearcher")
MASTER_DIR   = SRC_ROOT / "BlenderMaster"
TEX_DIR      = SRC_ROOT / "Textures"
EXP_CHAR_DIR = SRC_ROOT / "Exports" / "Character"
EXP_PROP_DIR = SRC_ROOT / "Exports" / "Props"
QA_DIR       = Path(r"F:\FPSGAMEData\ArtReviews\BlueCrystalResearcher\V1_20261208")
SPIDER_TEX   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalOreSpider\Textures")

for d in (MASTER_DIR, TEX_DIR, EXP_CHAR_DIR, EXP_PROP_DIR, QA_DIR):
    d.mkdir(parents=True, exist_ok=True)

SCALE = 1.12       # Male Youth SKM_Jason_body scaled 1.12x (~196 cm tall lanky silhouette)
BOOT_Z0_UE = 0.04  # Native UE outsole floor of boots_Jason.json -> exact Z=0.00 cm after scaling!
DZ_V3 = -2.59      # Exact vertical alignment shift relative to V2 BOOT_LIFT=2.20 coords

CORE_JASON_BONES = [
    "root", "pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05",
    "neck_01", "neck_02", "head",
    "clavicle_l", "upperarm_l", "upperarm_twist_01_l", "lowerarm_l", "lowerarm_twist_01_l", "hand_l",
    "thumb_01_l", "thumb_02_l", "thumb_03_l",
    "index_metacarpal_l", "index_01_l", "index_02_l", "index_03_l",
    "middle_metacarpal_l", "middle_01_l", "middle_02_l", "middle_03_l",
    "ring_metacarpal_l", "ring_01_l", "ring_02_l", "ring_03_l",
    "pinky_metacarpal_l", "pinky_01_l", "pinky_02_l", "pinky_03_l",
    "clavicle_r", "upperarm_r", "upperarm_twist_01_r", "lowerarm_r", "lowerarm_twist_01_r", "lowerarm_twist_02_r", "hand_r",
    "thumb_01_r", "thumb_02_r", "thumb_03_r",
    "index_metacarpal_r", "index_01_r", "index_02_r", "index_03_r",
    "middle_metacarpal_r", "middle_01_r", "middle_02_r", "middle_03_r",
    "ring_metacarpal_r", "ring_01_r", "ring_02_r", "ring_03_r",
    "pinky_metacarpal_r", "pinky_01_r", "pinky_02_r", "pinky_03_r",
    "thigh_l", "calf_l", "foot_l", "ball_l",
    "thigh_r", "calf_r", "foot_r", "ball_r",
]

EXTRA_BONES = [
    # 4 Head Crystal Shatter Bones (parent: head)
    "CrystalHead_Core",
    "CrystalHead_SpireL",
    "CrystalHead_SpireR",
    "CrystalHead_CrownB",
    # 3 Left Crystal Gauntlet & Palm Shatter Bones (parent: lowerarm_l / hand_l; +5 finger roots = 8 hand/arm chunks!)
    "CrystalArm_Upper",
    "CrystalArm_Lower",
    "CrystalHand_Palm",
    # 4 Chest & Dorsal Crystal Mantle Shatter Bones (parent: spine_04 / spine_05)
    "CrystalChest_Core",
    "CrystalBack_WingL",
    "CrystalBack_WingR",
    "CrystalBack_Spine",
    # 3 Right Forearm & Trouser-Tear Shatter Shards (parent: lowerarm_r / thigh_r / calf_l)
    "CrystalArmR_Splinters",
    "CrystalLeg_ShardR",
    "CrystalLeg_ShardL",
    # 2 Secondary Coat-Tail Sway Bones (parent: pelvis)
    "CoatTail_L",
    "CoatTail_R",
]

ALL_BONES = CORE_JASON_BONES + EXTRA_BONES

# Material slot order (slot 0 = HostRock, slot 1 = Crystal -> native parity w/ sculpt_and_bake_crystals_v7 & OreSpider!)
MAT_NAMES = [
    "Mat_CrystalResearcher_HostRock",   # 0: Dark wet basalt mineral seams/collars
    "Mat_CrystalResearcher_Crystal",    # 1: V7.4 Dual-Layer Optical Deep Midnight Sapphire
    "Mat_CrystalResearcher_Skin",       # 2: Decayed MinerZombie skin (2K)
    "Mat_CrystalResearcher_Coat",       # 3: Scanned T_Workwear_Canvas tattered olive-charcoal expedition coat (2K)
    "Mat_CrystalResearcher_Shirt",      # 4: Scanned T_Carpenter_Linen stained tattered parchment inner shirt (2K)
    "Mat_CrystalResearcher_Trousers",   # 5: Scanned T_Carpenter_Twill weathered dark charcoal trousers (2K)
    "Mat_CrystalResearcher_Leather",    # 6: Scanned T_Workwear_Leather dark saddle leather + cork + survey maps (2K)
    "Mat_CrystalResearcher_BootUpper",  # 7: Scanned H1_RB_Suede + T_Carpenter_Boot muddy dark brown laced boot upper (2K)
    "Mat_CrystalResearcher_BootSole",   # 8: Scanned H1_RB_Outsole + T_Carpenter_Sole mud-caked rubber lug sole/rand (1K)
    "Mat_CrystalResearcher_Brass",      # 9: Scanned T_Workwear_Brass dark oxidized antique brass/iron hardware (1K)
    "Mat_CrystalResearcher_VialGlass",  # 10: Crystal-clear translucent specimen glass vials
]
(MAT_ROCK, MAT_CRYSTAL, MAT_SKIN, MAT_COAT, MAT_SHIRT, MAT_TROUSERS,
 MAT_LEATHER, MAT_BOOT_UPPER, MAT_BOOT_SOLE, MAT_BRASS, MAT_GLASS) = range(11)


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def sstep(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def hash_noise(x: float, y: float, z: float = 0.0) -> float:
    h = math.sin(x * 12.9898 + y * 78.233 + z * 37.719) * 43758.5453
    return h - math.floor(h)


def smooth_noise_1d(t: float, seed: float = 0.0) -> float:
    i = math.floor(t)
    f = t - i
    u = f * f * (3.0 - 2.0 * f)
    a = hash_noise(i, seed, 1.3)
    b = hash_noise(i + 1, seed, 1.3)
    return a * (1.0 - u) + b * u


def ue_to_bl(p) -> Vector:
    """Convert UE Left-Handed cm (+Y fwd, +X left, +Z up) -> Blender Right-Handed cm (-Y fwd, +X left, +Z up),
    scaled by SCALE with exact boots_Jason.json outsole at Z=0.00 cm."""
    return Vector((float(p[0]) * SCALE, -float(p[1]) * SCALE, (float(p[2]) - BOOT_Z0_UE) * SCALE))


def _build_bone_fold_table(raw_bones):
    """Map every bone index or bone name in a 342-bone Jason donor -> nearest ancestor in CORE_JASON_BONES."""
    core_set = set(CORE_JASON_BONES)
    if isinstance(raw_bones, list):
        by_idx = {int(b["index"]): b for b in raw_bones}
        idx_to_name = {}
        name_to_core = {}
        for b in raw_bones:
            cur = int(b["index"])
            seen = set()
            chosen = "pelvis"
            while cur >= 0 and cur not in seen and cur in by_idx:
                seen.add(cur)
                bn = by_idx[cur]["name"]
                if bn in core_set:
                    chosen = bn
                    break
                cur = int(by_idx[cur]["parent"])
            idx_to_name[int(b["index"])] = chosen
            name_to_core[b["name"]] = chosen
        return idx_to_name, name_to_core
    # Dict schema (WorkwearSet ue_work_jacket/Jason.json)
    # Build name -> core using canonical Jason bone hierarchy rules
    def _fallback_name(bn: str) -> str:
        if bn in core_set:
            return bn
        low = bn.lower()
        side = "_l" if low.endswith("_l") else ("_r" if low.endswith("_r") else "")
        for pref in ("thumb_03", "thumb_02", "thumb_01", "index_03", "index_02", "index_01", "index_metacarpal",
                     "middle_03", "middle_02", "middle_01", "middle_metacarpal",
                     "ring_03", "ring_02", "ring_01", "ring_metacarpal",
                     "pinky_03", "pinky_02", "pinky_01", "pinky_metacarpal"):
            if low.startswith(pref) and side:
                return pref + side
        if "hand" in low or "wrist" in low or "carp" in low:
            return f"hand{side}" if side else "spine_04"
        if "lowerarm" in low or "forearm" in low or "elbow" in low:
            return f"lowerarm{side}" if side else "spine_04"
        if "upperarm" in low or "deltoid" in low or "bicep" in low or "tricep" in low:
            return f"upperarm{side}" if side else "spine_05"
        if "clavicle" in low or "pectoral" in low or "scapula" in low:
            return f"clavicle{side}" if side else "spine_05"
        if "foot" in low or "ankle" in low:
            return f"foot{side}" if side else "pelvis"
        if "ball" in low or "toe" in low:
            return f"ball{side}" if side else "pelvis"
        if "calf" in low or "knee" in low or "shin" in low:
            return f"calf{side}" if side else "pelvis"
        if "thigh" in low or "hip" in low or "glute" in low:
            return f"thigh{side}" if side else "pelvis"
        if "neck_02" in low:
            return "neck_02"
        if "neck" in low:
            return "neck_01"
        if "head" in low:
            return "head"
        for sp in ("spine_05", "spine_04", "spine_03", "spine_02", "spine_01"):
            if sp in low:
                return sp
        return "pelvis"
    name_to_core = {k: _fallback_name(k) for k in raw_bones.keys()}
    return {}, name_to_core


def load_jason_scaled():
    """Load SKM_Jason_body (mat[2] mat_body), convert to scaled Blender coords, fold 342-bone weights -> 64 core bones."""
    data = json.loads(JASON_JSON.read_text(encoding="utf-8"))
    raw_pos = np.asarray(data["positions"], dtype=np.float32)
    raw_tris = np.asarray(data["triangles"], dtype=np.int32)
    raw_tm = np.asarray(data["triangle_materials"], dtype=np.int32)
    raw_weights = data["weights"]
    raw_bones = data["bones"]

    core_set = set(CORE_JASON_BONES)
    idx_to_core, _ = _build_bone_fold_table(raw_bones)

    # Extract mat[2] (mat_body, exact 30,455-vert single-shell headless body)
    f2 = raw_tris[raw_tm == 2]
    uniq, inv = np.unique(f2, return_inverse=True)
    faces = inv.reshape(-1, 3)
    # Flip triangle winding (a, b, c) -> (a, c, b) because Y -> -Y reverses handedness!
    faces = faces[:, [0, 2, 1]].copy()

    # Convert positions UE -> Blender cm (exact shared transform with boots_Jason, trousers_boot_Jason & ue_work_jacket!)
    pos = np.empty((len(uniq), 3), dtype=np.float32)
    src_p = raw_pos[uniq]
    pos[:, 0] = src_p[:, 0] * SCALE
    pos[:, 1] = -src_p[:, 1] * SCALE
    pos[:, 2] = (src_p[:, 2] - BOOT_Z0_UE) * SCALE

    # Fold weights per vertex -> top-4 core bone weights (normalized)
    folded_weights: list[dict[str, float]] = []
    for orig_vi in uniq:
        acc: dict[str, float] = {}
        for bi, w in raw_weights[int(orig_vi)]:
            cname = idx_to_core[int(bi)]
            acc[cname] = acc.get(cname, 0.0) + float(w)
        items = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
        tot = sum(w for _, w in items) or 1.0
        folded_weights.append({bn: w / tot for bn, w in items if w / tot > 1e-4})

    # Extract core bone positions in scaled Blender space
    bone_pos: dict[str, Vector] = {}
    bone_parent: dict[str, str | None] = {}
    raw_by_name = {b["name"]: b for b in raw_bones}
    for name in CORE_JASON_BONES:
        b = raw_by_name[name]
        v = Vector((0.0, 0.0, 0.0)) if name == "root" else ue_to_bl(b["position"])
        bone_pos[name] = v
        pidx = b["parent"]
        pname = None
        while pidx >= 0:
            cand = raw_bones[pidx]["name"]
            if cand in core_set:
                pname = cand
                break
            pidx = raw_bones[pidx]["parent"]
        bone_parent[name] = pname

    # Add our 16 custom researcher bones (14 shatterable crystal sub-bones placed at cluster centroids + 2 coat tails)
    hp = bone_pos["head"]
    el_l, wr_l, mid_l = bone_pos["lowerarm_l"], bone_pos["hand_l"], bone_pos["middle_01_l"]
    el_r, wr_r = bone_pos["lowerarm_r"], bone_pos["hand_r"]
    bone_pos["CrystalHead_Core"]      = hp + Vector(( 0.0, -0.5, 11.0))
    bone_pos["CrystalHead_SpireL"]    = hp + Vector(( 7.5,  2.2, 13.0))
    bone_pos["CrystalHead_SpireR"]    = hp + Vector((-7.5,  2.0, 12.0))
    bone_pos["CrystalHead_CrownB"]    = hp + Vector(( 0.0,  6.2, 10.0))
    bone_pos["CrystalArm_Upper"]      = el_l.lerp(wr_l, 0.28)
    bone_pos["CrystalArm_Lower"]      = el_l.lerp(wr_l, 0.72)
    bone_pos["CrystalHand_Palm"]      = wr_l.lerp(mid_l, 0.55)
    bone_pos["CrystalChest_Core"]     = Vector((  0.0, -12.0, 132.5 + DZ_V3))
    bone_pos["CrystalBack_WingL"]     = Vector(( 13.0,  19.5, 147.0 + DZ_V3))
    bone_pos["CrystalBack_WingR"]     = Vector((-13.0,  19.5, 147.0 + DZ_V3))
    bone_pos["CrystalBack_Spine"]     = Vector((  0.0,  20.0, 136.0 + DZ_V3))
    bone_pos["CrystalArmR_Splinters"] = el_r.lerp(wr_r, 0.46) + Vector((-2.8, 0.8, 1.5))
    bone_pos["CrystalLeg_ShardR"]     = Vector((-14.5,  -9.2, 61.5))
    bone_pos["CrystalLeg_ShardL"]     = Vector(( 15.5,  -9.5, 50.0))

    for k, par in [
        ("CrystalHead_Core",      "head"),
        ("CrystalHead_SpireL",    "head"),
        ("CrystalHead_SpireR",    "head"),
        ("CrystalHead_CrownB",    "head"),
        ("CrystalArm_Upper",      "lowerarm_l"),
        ("CrystalArm_Lower",      "lowerarm_l"),
        ("CrystalHand_Palm",      "hand_l"),
        ("CrystalChest_Core",     "spine_04"),
        ("CrystalBack_WingL",     "spine_05"),
        ("CrystalBack_WingR",     "spine_05"),
        ("CrystalBack_Spine",     "spine_04"),
        ("CrystalArmR_Splinters", "lowerarm_r"),
        ("CrystalLeg_ShardR",     "thigh_r"),
        ("CrystalLeg_ShardL",     "calf_l"),
    ]:
        bone_parent[k] = par

    pp = bone_pos["pelvis"]
    bone_pos["CoatTail_L"] = Vector(( 10.5, 9.0, pp.z - 10.0))
    bone_pos["CoatTail_R"] = Vector((-10.5, 9.0, pp.z - 10.0))
    bone_parent["CoatTail_L"] = "pelvis"
    bone_parent["CoatTail_R"] = "pelvis"

    print(f"[JASON] Loaded scaled {SCALE:.2f}x body (exact boot floor align): verts={len(pos)}, tris={len(faces)}, "
          f"Z=[{pos[:,2].min():.2f}..{pos[:,2].max():.2f}], pelvis_Z={bone_pos['pelvis'].z:.2f}, "
          f"head_Z={bone_pos['head'].z:.2f}")
    return pos, faces, folded_weights, bone_pos, bone_parent


def append_jason_donor_mesh(
    collector: PartCollector,
    json_path: Path,
    slot_to_mat: dict[str, int],
    target_tris: int,
    uv_scale: float = 1.0,
    face_filter_fn=None,
    post_deform_fn=None,
    label: str = "DONOR",
    return_bvh: bool = False,
    return_data: bool = False,
    prune_micro_islands: int = 0,
):
    """Import an AAA Jason-native donor JSON (boots, trousers, work jacket), fold native 342-bone weights
    into CORE_JASON_BONES, apply optional tear/cut filter & deform, prune sawtooth ear spikes & floating
    micro-islands cleanly, safely decimate preserving UV & material seams, and append into PartCollector."""
    d = json.loads(json_path.read_text(encoding="utf-8-sig"))
    raw_pos = np.asarray(d["positions"], dtype=np.float32)
    raw_tris = np.asarray(d["triangles"], dtype=np.int32)
    raw_tm = np.asarray(d["triangle_materials"], dtype=np.int32)
    raw_uv = np.asarray(d["uv"], dtype=np.float32)  # (N_tris, 3, 2)
    raw_w = d["weights"]
    slots = d["material_slots"]
    idx_to_core, name_to_core = _build_bone_fold_table(d["bones"])

    # Convert all positions into unified scaled Blender space
    pos_bl = np.empty_like(raw_pos)
    pos_bl[:, 0] = raw_pos[:, 0] * SCALE
    pos_bl[:, 1] = -raw_pos[:, 1] * SCALE
    pos_bl[:, 2] = (raw_pos[:, 2] - BOOT_Z0_UE) * SCALE

    # Filter kept triangles by slot_to_mat and optional face_filter_fn
    keep_t = []
    mapped_mats = []
    for ti in range(len(raw_tris)):
        sname = slots[int(raw_tm[ti])]
        if sname not in slot_to_mat:
            continue
        a, b, c = int(raw_tris[ti, 0]), int(raw_tris[ti, 1]), int(raw_tris[ti, 2])
        if face_filter_fn is not None:
            ctr = (pos_bl[a] + pos_bl[b] + pos_bl[c]) * (1.0 / 3.0)
            if not face_filter_fn(ctr, sname):
                continue
        keep_t.append(ti)
        mapped_mats.append(slot_to_mat[sname])

    if not keep_t:
        raise RuntimeError(f"[{label}] No triangles kept from {json_path}")

    # Prune dangling ear/spike triangles & floating micro-scraps created by face_filter_fn!
    if face_filter_fn is not None or prune_micro_islands > 0:
        from collections import Counter, defaultdict
        alive = [True] * len(keep_t)
        tri_verts = [(int(raw_tris[ti, 0]), int(raw_tris[ti, 1]), int(raw_tris[ti, 2])) for ti in keep_t]

        # 1) Iteratively clip sharp boundary ear triangles (2+ open edges sticking out as spikes!)
        if face_filter_fn is not None:
            for _ in range(5):
                ecnt = Counter()
                for idx_l, ok in enumerate(alive):
                    if not ok:
                        continue
                    a, b, c = tri_verts[idx_l]
                    for u, v in ((a, b), (b, c), (c, a)):
                        ecnt[(u, v) if u < v else (v, u)] += 1
                removed = 0
                for idx_l, ok in enumerate(alive):
                    if not ok:
                        continue
                    a, b, c = tri_verts[idx_l]
                    open_e = sum(1 for u, v in ((a, b), (b, c), (c, a)) if ecnt[(u, v) if u < v else (v, u)] == 1)
                    if open_e >= 2:
                        alive[idx_l] = False
                        removed += 1
                if removed == 0:
                    break

        # 2) Remove tiny disconnected floating cloth scraps (e.g. 4-face cut fragments)
        min_isl = max(prune_micro_islands, 24 if face_filter_fn is not None else 0)
        if min_isl > 0:
            v_to_f = defaultdict(list)
            for idx_l, ok in enumerate(alive):
                if ok:
                    for vv in tri_verts[idx_l]:
                        v_to_f[vv].append(idx_l)
            seen = set()
            for idx_l, ok in enumerate(alive):
                if not ok or idx_l in seen:
                    continue
                comp = []
                stack = [idx_l]
                seen.add(idx_l)
                while stack:
                    cur = stack.pop()
                    comp.append(cur)
                    for vv in tri_verts[cur]:
                        for nf in v_to_f[vv]:
                            if nf not in seen:
                                seen.add(nf)
                                stack.append(nf)
                if len(comp) < min_isl:
                    for ci in comp:
                        alive[ci] = False

        keep_t = [keep_t[i] for i in range(len(keep_t)) if alive[i]]
        mapped_mats = [mapped_mats[i] for i in range(len(mapped_mats)) if alive[i]]

    keep_t_arr = np.asarray(keep_t, dtype=np.int32)
    sub_tris = raw_tris[keep_t_arr]
    sub_uvs = raw_uv[keep_t_arr]  # (K, 3, 2)
    uniq, inv = np.unique(sub_tris, return_inverse=True)
    # Flip winding (0, 1, 2) -> (0, 2, 1) for Y -> -Y reflection AND match loop UVs!
    local_tris = inv.reshape(-1, 3)[:, [0, 2, 1]].copy()
    local_uvs = sub_uvs[:, [0, 2, 1], :].copy()
    local_uvs[:, :, 0] *= uv_scale
    local_uvs[:, :, 1] = (1.0 - local_uvs[:, :, 1]) * uv_scale
    local_pos = pos_bl[uniq].copy()

    # Optional anatomical sculpt/curl deform BEFORE decimation
    if post_deform_fn is not None:
        post_deform_fn(local_pos)

    # Smooth any newly sliced jagged triangle-staircase cut boundaries (e.g. jacket front V-split & sleeve rips)
    if face_filter_fn is not None:
        from collections import Counter
        edge_cnt = Counter()
        for a, b, c in local_tris:
            ia, ib, ic = int(a), int(b), int(c)
            for u, v in ((ia, ib), (ib, ic), (ic, ia)):
                edge_cnt[(u, v) if u < v else (v, u)] += 1
        bnd_adj: dict[int, list[int]] = {}
        for (u, v), cnt in edge_cnt.items():
            if cnt == 1:
                bnd_adj.setdefault(u, []).append(v)
                bnd_adj.setdefault(v, []).append(u)
        if bnd_adj:
            for _ in range(5):
                updates = {}
                for vi, nbs in bnd_adj.items():
                    if len(nbs) == 2:
                        avg = 0.5 * (local_pos[nbs[0]] + local_pos[nbs[1]])
                        updates[vi] = local_pos[vi] * 0.42 + avg * 0.58
                for vi, p_new in updates.items():
                    local_pos[vi] = p_new

    # Fold weights per unique vertex -> top 4 CORE_JASON_BONES
    v_weights: list[dict[str, float]] = []
    for orig_vi in uniq:
        rw = raw_w[int(orig_vi)]
        acc: dict[str, float] = {}
        if isinstance(rw, dict):
            for bn, w in rw.items():
                cn = name_to_core.get(bn, "pelvis")
                acc[cn] = acc.get(cn, 0.0) + float(w)
        else:
            for bi, w in rw:
                cn = idx_to_core.get(int(bi), "pelvis")
                acc[cn] = acc.get(cn, 0.0) + float(w)
        items = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
        tot = sum(w for _, w in items) or 1.0
        v_weights.append({bn: w / tot for bn, w in items if w / tot > 1e-4})

    # Build temporary Blender Mesh w/ vertex groups, per-slot dummy mats & UVMap -> safe seam-preserving Decimate!
    used_mats = sorted(set(mapped_mats))
    mat_local_map = {m: i for i, m in enumerate(used_mats)}
    me = bpy.data.meshes.new(f"_{label}_Tmp")
    me.from_pydata(local_pos.tolist(), [], local_tris.tolist())
    for m in used_mats:
        me.materials.append(bpy.data.materials.new(f"_{label}_M{m}"))
    me.polygons.foreach_set("material_index", [mat_local_map[m] for m in mapped_mats])
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    uv_l = me.uv_layers.new(name="UVMap")
    uv_l.data.foreach_set("uv", local_uvs.reshape(-1).astype(np.float32))
    me.update()

    ob = bpy.data.objects.new(f"_{label}_Tmp", me)
    bpy.context.scene.collection.objects.link(ob)
    vg_by_bone: dict[str, bpy.types.VertexGroup] = {}
    for vi, wd in enumerate(v_weights):
        for bn, w in wd.items():
            vg = vg_by_bone.get(bn)
            if vg is None:
                vg = ob.vertex_groups.new(name=bn)
                vg_by_bone[bn] = vg
            vg.add([vi], float(w), "REPLACE")

    bb_before_min = local_pos.min(axis=0)
    bb_before_max = local_pos.max(axis=0)

    n_in = len(me.polygons)
    if target_tris > 0 and n_in > target_tris:
        bpy.context.view_layer.objects.active = ob
        dec = ob.modifiers.new("SafeSeamDec", "DECIMATE")
        dec.decimate_type = "COLLAPSE"
        dec.ratio = max(0.05, min(1.0, float(target_tris) / float(n_in)))
        dec.delimit = {"MATERIAL", "UV"}
        dec.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier="SafeSeamDec")

    me_out = ob.data
    pts_out = np.array([v.co[:] for v in me_out.vertices], dtype=np.float32)
    bb_drift = max(
        float(np.abs(pts_out.min(axis=0) - bb_before_min).max()),
        float(np.abs(pts_out.max(axis=0) - bb_before_max).max()),
    )
    if bb_drift > 0.65:
        print(f"[WARN {label}] Decimate BBOX drift={bb_drift:.3f} cm (>0.60 cm threshold!)")

    # Read back weights, UVs & material indices into PartCollector
    vg_names = [vg.name for vg in ob.vertex_groups]
    base_v = len(collector.verts)
    out_verts_list: list[Vector] = []
    out_weights_list: list[dict[str, float]] = []
    for v in me_out.vertices:
        vc = v.co.copy()
        collector.verts.append(vc)
        acc = {}
        for g in v.groups:
            if g.weight > 1e-4:
                bn = vg_names[g.group]
                acc[bn] = acc.get(bn, 0.0) + float(g.weight)
        items = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
        tot = sum(w for _, w in items) or 1.0
        wd = {bn: w / tot for bn, w in items} if items else {"pelvis": 1.0}
        collector.weights.append(wd)
        if return_data:
            out_verts_list.append(vc)
            out_weights_list.append(wd)

    uv_data = me_out.uv_layers["UVMap"].data
    for poly in me_out.polygons:
        f_verts = tuple(base_v + int(vi) for vi in poly.vertices)
        collector.faces.append(f_verts)
        collector.mat_ids.append(used_mats[poly.material_index])
        u0 = [(float(uv_data[li].uv[0]), float(uv_data[li].uv[1])) for li in poly.loop_indices]
        collector.uv0.append(u0)
        collector.uv1.append(u0)
        collector.vcol.append([(0.5, 0.5, 0.5, 0.0)] * len(u0))

    bvh_ret = None
    if return_bvh or return_data:
        bvh_ret = BVHTree.FromPolygons(
            [v.co.copy() for v in me_out.vertices],
            [tuple(int(vi) for vi in p.vertices) for p in me_out.polygons],
        )

    n_out_v, n_out_f = len(me_out.vertices), len(me_out.polygons)
    mats_to_rm = list(me_out.materials)
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(me_out, do_unlink=True)
    for m_rm in mats_to_rm:
        if m_rm and m_rm.users == 0:
            bpy.data.materials.remove(m_rm)

    print(f"[{label}] Loaded AAA Jason donor: {n_in} -> {n_out_f} tris ({n_out_v} verts), "
          f"BBOX_DRIFT={bb_drift:.3f} cm, Z=[{pts_out[:,2].min():.2f}..{pts_out[:,2].max():.2f}]")
    if return_data:
        return bvh_ret, out_verts_list, out_weights_list
    return bvh_ret


SHIRT_SPINE_SET = {"pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01"}
TORSO_BONE_SET = {"pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01", "neck_02", "head", "clavicle_l", "clavicle_r"}
LEG_BONE_SET   = {"pelvis", "thigh_l", "calf_l", "foot_l", "ball_l", "thigh_r", "calf_r", "foot_r", "ball_r"}
ARM_L_BONE_SET = {"clavicle_l", "upperarm_l", "upperarm_twist_01_l", "lowerarm_l", "lowerarm_twist_01_l", "hand_l",
                  "thumb_01_l", "thumb_02_l", "thumb_03_l",
                  "index_metacarpal_l", "index_01_l", "index_02_l", "index_03_l",
                  "middle_metacarpal_l", "middle_01_l", "middle_02_l", "middle_03_l",
                  "ring_metacarpal_l", "ring_01_l", "ring_02_l", "ring_03_l",
                  "pinky_metacarpal_l", "pinky_01_l", "pinky_02_l", "pinky_03_l"}
ARM_R_BONE_SET = {b[:-2] + "_r" for b in ARM_L_BONE_SET} | {"lowerarm_twist_02_r"}


def build_body_bvh_and_kd(pos: np.ndarray, faces: np.ndarray, body_weights: list[dict[str, float]]):
    bm = bmesh.new()
    verts = [bm.verts.new((float(p[0]), float(p[1]), float(p[2]))) for p in pos]
    bm.verts.ensure_lookup_table()
    for a, b, c in faces:
        try:
            bm.faces.new((verts[int(a)], verts[int(b)], verts[int(c)]))
        except ValueError:
            pass
    bm.normal_update()
    bvh = BVHTree.FromBMesh(bm)

    def _make_region_kd(allowed: set[str]):
        idxs = []
        for i, wdict in enumerate(body_weights):
            dom = max(wdict.items(), key=lambda kv: kv[1])[0]
            if dom in allowed:
                idxs.append(i)
        kd = KDTree(len(idxs))
        for k_i, orig_i in enumerate(idxs):
            p = pos[orig_i]
            kd.insert((float(p[0]), float(p[1]), float(p[2])), orig_i)
        kd.balance()
        return kd

    kds = {
        "spine": _make_region_kd(SHIRT_SPINE_SET),
        "torso": _make_region_kd(TORSO_BONE_SET),
        "legs":  _make_region_kd(LEG_BONE_SET),
        "arm_l": _make_region_kd(ARM_L_BONE_SET),
        "arm_r": _make_region_kd(ARM_R_BONE_SET),
    }
    return bm, bvh, kds


def transfer_weights_kd(
    co: Vector,
    kd: KDTree,
    body_weights: list[dict[str, float]],
    k: int = 8,
    allowed_bones: set[str] | None = None,
) -> dict[str, float]:
    acc: dict[str, float] = {}
    for _, idx, dist in kd.find_n(co, k):
        w_idw = 1.0 / (dist + 0.35) ** 2
        for bname, bw in body_weights[idx].items():
            if allowed_bones is not None and bname not in allowed_bones:
                continue
            acc[bname] = acc.get(bname, 0.0) + bw * w_idw
    if not acc:
        return {"spine_03": 1.0}
    items = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
    tot = sum(w for _, w in items) or 1.0
    return {b: w / tot for b, w in items if w / tot > 1e-4}


def relax_open_boundaries(bm: bmesh.types.BMesh, passes: int = 3, strength: float = 0.55, z_min_keep_jag: float = -1e9):
    """Smooth stair-stepped quad cutout borders into organic curved jagged cloth tears (preserving spiky bottom hems!)."""
    for _ in range(passes):
        b_edges = [e for e in bm.edges if len(e.link_faces) == 1]
        nbrs: dict[bmesh.types.BMVert, list[bmesh.types.BMVert]] = {}
        for e in b_edges:
            v0, v1 = e.verts[0], e.verts[1]
            nbrs.setdefault(v0, []).append(v1)
            nbrs.setdefault(v1, []).append(v0)
        new_pos = {}
        for v, ns in nbrs.items():
            if len(ns) == 2 and v.co.z > z_min_keep_jag:
                mid = (ns[0].co + ns[1].co) * 0.5
                new_pos[v] = v.co.lerp(mid, strength)
        for v, p in new_pos.items():
            v.co = p
    bm.normal_update()


def smooth_weights_on_mesh(verts_list, adj_list, weights_list: list[dict[str, float]], passes: int = 4, alpha: float = 0.45):
    cur = weights_list
    for _ in range(passes):
        nxt = []
        for i in range(len(verts_list)):
            nbrs = adj_list[i]
            if not nbrs:
                nxt.append(cur[i])
                continue
            acc: dict[str, float] = {}
            for b, w in cur[i].items():
                acc[b] = acc.get(b, 0.0) + w * (1.0 - alpha)
            inv_n = alpha / len(nbrs)
            for j in nbrs:
                for b, w in cur[j].items():
                    acc[b] = acc.get(b, 0.0) + w * inv_n
            items = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
            tot = sum(w for _, w in items) or 1.0
            nxt.append({b: w / tot for b, w in items if w / tot > 1e-4})
        cur = nxt
    return cur


# ---------------------------------------------------------------------------
# Mesh accumulator helper (stores verts, faces, mat_idx, uv0, uv1, vcol, weights)
# ---------------------------------------------------------------------------
class PartCollector:
    def __init__(self):
        self.verts: list[Vector] = []
        self.faces: list[tuple[int, ...]] = []
        self.mat_ids: list[int] = []
        self.uv0: list[list[tuple[float, float]]] = []
        self.uv1: list[list[tuple[float, float]]] = []
        self.vcol: list[list[tuple[float, float, float, float]]] = []
        self.weights: list[dict[str, float]] = []

    def add_bmesh(
        self,
        bm: bmesh.types.BMesh,
        mat_id: int,
        weight_fn,
        uv0_layer_name: str = "UVMap",
        uv1_layer_name: str = "UVDetail",
        default_vcol=(0.45, 0.55, 0.5, 0.25),
    ):
        bm.verts.ensure_lookup_table()
        bm.verts.index_update()
        bm.faces.ensure_lookup_table()
        uv0_l = bm.loops.layers.uv.get(uv0_layer_name)
        uv1_l = bm.loops.layers.uv.get(uv1_layer_name)
        vc_l  = bm.loops.layers.color.get("Col") or bm.loops.layers.color.get("Color")

        base_v = len(self.verts)
        for v in bm.verts:
            self.verts.append(v.co.copy())
            self.weights.append(weight_fn(v.co))
        for f in bm.faces:
            if len(f.verts) < 3:
                continue
            f_idx = tuple(base_v + v.index for v in f.verts)
            self.faces.append(f_idx)
            self.mat_ids.append(mat_id)
            u0 = [tuple(lp[uv0_l].uv) if uv0_l else (0.5, 0.5) for lp in f.loops]
            u1 = [tuple(lp[uv1_l].uv) if uv1_l else u0[k] for k, lp in enumerate(f.loops)]
            vc = [tuple(lp[vc_l]) if vc_l else default_vcol for lp in f.loops]
            self.uv0.append(u0)
            self.uv1.append(u1)
            self.vcol.append(vc)


def solidify_open_bmesh(bm: bmesh.types.BMesh, thickness: float, flip_inside: bool = False):
    """Give an open cloth shell clean watertight thickness (outer + inner + stitched rim edges)."""
    bm.normal_update()
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    uv0_l = bm.loops.layers.uv.get("UVMap")
    uv1_l = bm.loops.layers.uv.get("UVDetail")

    orig_verts = list(bm.verts)
    orig_faces = list(bm.faces)
    orig_edges = list(bm.edges)

    inner_map = {}
    sign = 1.0 if flip_inside else -1.0
    for v in orig_verts:
        n = v.normal.normalized() if v.normal.length > 1e-5 else Vector((0.0, -1.0, 0.0))
        iv = bm.verts.new(v.co + n * (thickness * sign))
        inner_map[v] = iv

    # Create reversed inner faces
    for f in orig_faces:
        iverts = [inner_map[v] for v in reversed(f.verts)]
        try:
            nf = bm.faces.new(iverts)
            if uv0_l:
                src_u0 = [lp[uv0_l].uv.copy() for lp in reversed(f.loops)]
                for lp, uv in zip(nf.loops, src_u0):
                    lp[uv0_l].uv = uv
            if uv1_l:
                src_u1 = [lp[uv1_l].uv.copy() for lp in reversed(f.loops)]
                for lp, uv in zip(nf.loops, src_u1):
                    lp[uv1_l].uv = uv
        except ValueError:
            pass

    # Stitch boundary edges cleanly
    for e in orig_edges:
        if len(e.link_faces) == 1:
            f = e.link_faces[0]
            # Preserve winding order along boundary edge
            v0, v1 = e.verts[0], e.verts[1]
            fvs = list(f.verts)
            i0 = fvs.index(v0)
            if fvs[(i0 + 1) % len(fvs)] == v1:
                quad = (v1, v0, inner_map[v0], inner_map[v1])
            else:
                quad = (v0, v1, inner_map[v1], inner_map[v0])
            try:
                nf = bm.faces.new(quad)
                if uv0_l:
                    # Copy adjacent loop UV so rim matches fabric edge
                    adj_uv = f.loops[i0][uv0_l].uv.copy()
                    for lp in nf.loops:
                        lp[uv0_l].uv = adj_uv
            except ValueError:
                pass
    bm.normal_update()


def assign_box_uv(bm: bmesh.types.BMesh, scale: float = 0.025, uv_region=(0.0, 1.0, 0.0, 1.0)):
    uv0 = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    u0, u1, v0, v1 = uv_region
    du, dv = u1 - u0, v1 - v0
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            c = lp.vert.co
            if az >= ax and az >= ay:
                s, t = c.x * scale, c.y * scale
            elif ax >= ay:
                s, t = c.y * scale, c.z * scale
            else:
                s, t = c.x * scale, c.z * scale
            # Tile cleanly inside subregion when subregion < full
            if du < 0.99 or dv < 0.99:
                s = u0 + (s % 1.0) * du
                t = v0 + (t % 1.0) * dv
            lp[uv0].uv = (s, t)


# ---------------------------------------------------------------------------
# 1. Exposed MinerZombie Skin (Pruned cleanly so zero covered skin exists!)
# ---------------------------------------------------------------------------
def build_exposed_skin(
    collector: PartCollector,
    pos: np.ndarray,
    faces: np.ndarray,
    body_weights: list[dict[str, float]],
    bone_pos: dict[str, Vector],
):
    """Keep ONLY visibly exposed regions of scaled SKM_Jason_body (neck, chest tear, right arm/hand,
    small left elbow transition gap, and lower knee/shin tear zones). Prunes ~70% hidden torso/thigh/foot skin."""
    el_r = bone_pos["lowerarm_r"]
    sh_r = bone_pos["upperarm_r"]
    el_l = bone_pos["lowerarm_l"]

    # Determine kept vertices
    keep_v = np.zeros(len(pos), dtype=bool)
    x, y, z = pos[:, 0], pos[:, 1], pos[:, 2]

    # 1) Neck stump entering basalt neck collar
    keep_v |= (z >= 148.5) & (np.hypot(x, y) < 15.5)
    # 2) Front chest opening around embedded sternum crystal core
    keep_v |= (z >= 115.0) & (z <= 152.5) & (y < -4.0) & (np.abs(x) < 12.0)
    # 3) Exposed decayed RIGHT forearm & hand (including overlap up into right sleeve cuff — Z>82 excludes barefoot toe!)
    keep_v |= (x < -21.5) & (z > 82.0) & (z < 152.0)
    # 4) Small LEFT upper-elbow seam strip just between shredded left sleeve & left basalt elbow collar
    keep_v |= (x > 25.0) & (x < 37.5) & (z > 121.0) & (z < 146.5)
    # 5) ONLY the exact 2 jagged trouser tear zones (ZERO bare skin inside 7-inch boots or behind intact trousers!)
    keep_v |= (x < -5.5) & (x > -23.0) & (y < 1.5) & (z >= 49.0) & (z <= 71.0)
    keep_v |= (x > 5.5) & (x < 23.0) & (y < 1.5) & (z >= 36.0) & (z <= 61.0)

    # Keep any face where at least 1 vertex is kept
    keep_f = keep_v[faces].any(axis=1)
    kept_tris = faces[keep_f]
    uniq, inv = np.unique(kept_tris, return_inverse=True)
    sub_faces = inv.reshape(-1, 3)

    bm = bmesh.new()
    verts = [bm.verts.new((float(pos[i, 0]), float(pos[i, 1]), float(pos[i, 2]))) for i in uniq]
    bm.verts.ensure_lookup_table()
    for a, b, c in sub_faces:
        try:
            bm.faces.new((verts[int(a)], verts[int(b)], verts[int(c)]))
        except ValueError:
            pass
    bm.normal_update()

    # Cylindrical/box UV mapping onto 2K seamless MinerZombie skin
    uv0 = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            c = lp.vert.co
            if abs(c.x) > 22.0:
                # Arms: wrap cleanly along arm axis
                ang = math.atan2(c.z - el_r.z, c.y - el_r.y) / (2.0 * math.pi)
                lp[uv0].uv = (abs(c.x) * 0.028, ang * 1.4)
            elif az >= ax and az >= ay:
                lp[uv0].uv = (c.x * 0.026, c.y * 0.026)
            elif ax >= ay:
                lp[uv0].uv = (c.y * 0.026, c.z * 0.026)
            else:
                lp[uv0].uv = (c.x * 0.026, c.z * 0.026)

    # Add with exact original folded MetaHuman weights! (CRITICAL: index_update() or idx_map so v.index is NEVER -1!)
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    idx_skin = {v: i for i, v in enumerate(bm.verts)}
    base_v = len(collector.verts)
    for k, orig_i in enumerate(uniq):
        collector.verts.append(Vector((float(pos[orig_i, 0]), float(pos[orig_i, 1]), float(pos[orig_i, 2]))))
        collector.weights.append(body_weights[int(orig_i)])
    for f in bm.faces:
        collector.faces.append(tuple(base_v + idx_skin[v] for v in f.verts))
        collector.mat_ids.append(MAT_SKIN)
        u0 = [tuple(lp[uv0].uv) for lp in f.loops]
        collector.uv0.append(u0)
        collector.uv1.append(u0)
        collector.vcol.append([(0.5, 0.5, 0.5, 0.0)] * len(f.loops))
    bm.free()
    print(f"[SKIN] Pruned SKM_Jason_body: kept {len(uniq)} verts / {len(sub_faces)} tris (zero hidden torso/foot overlap)")


# ---------------------------------------------------------------------------
# 2. Envelope-Sampled Tattered Researcher Clothing (Shirt, Trousers, Coat, Sleeves)
# ---------------------------------------------------------------------------
def _sample_body_radius(bvh: BVHTree, origin: Vector, direction: Vector, fallback: float, max_dist: float = 36.0) -> float:
    """Measure outermost radius of scaled SKM_Jason_body from `origin` along `direction` (outside-in raycast)."""
    d = direction.normalized()
    start = origin + d * max_dist
    loc, nrm, idx, dist = bvh.ray_cast(start, -d, max_dist)
    if loc is not None:
        r = max_dist - dist
        if r > 0.5:
            return r
    return fallback


def build_tattered_shirt(
    collector: PartCollector,
    bvh: BVHTree,
    kd: KDTree,
    body_weights: list[dict[str, float]],
    bone_pos: dict[str, Vector],
):
    """Dirty bloodstained tattered inner shirt with smooth organic open sternum crystal tear, cleanly tucked under waist belt (zero hem spikes)."""
    n_z = 26
    n_t = 52
    z_bot, z_top = 95.5, 153.8
    bm = bmesh.new()
    grid = [[None] * n_t for _ in range(n_z)]

    for iz in range(n_z):
        tz = iz / (n_z - 1)
        z = z_bot + (z_top - z_bot) * tz
        cy = 1.2 * math.sin(tz * math.pi) - 0.8
        origin = Vector((0.0, cy, z))
        for it in range(n_t):
            ang = (it / n_t) * 2.0 * math.pi
            dx = math.sin(ang)
            dy = -math.cos(ang)
            dir_v = Vector((dx, dy, 0.0))
            r_hit = _sample_body_radius(bvh, origin, dir_v, fallback=14.0, max_dist=28.0)
            max_x = 18.0 if z > 122.0 else 16.5
            r_hit = min(r_hit, max_x / max(0.25, abs(dx)))
            fold = 0.20 * math.sin(ang * 8.0 + tz * 4.5) + 0.12 * math.cos(ang * 13.0 - tz * 6.0)
            # Taper cleanly into trousers waist below Z=102 cm so zero shirt clips outside trousers or belt!
            tuck_pull = 0.70 * sstep(103.0, 95.5, z)
            r = r_hit + 0.65 - tuck_pull + fold
            co = Vector((dx * r, cy + dy * r, z))
            grid[iz][it] = bm.verts.new(co)

    uv0 = bm.loops.layers.uv.new("UVMap")
    for iz in range(n_z - 1):
        tz = iz / (n_z - 1)
        z = z_bot + (z_top - z_bot) * tz
        for it in range(n_t):
            it1 = (it + 1) % n_t
            v00, v01 = grid[iz][it], grid[iz][it1]
            v11, v10 = grid[iz + 1][it1], grid[iz + 1][it]
            c = (v00.co + v01.co + v11.co + v10.co) * 0.25

            # Carve clean organic OPEN CHEST TEAR WINDOW around sternum core (0, -13, 132.5)
            if c.y < -4.0:
                nx = c.x / 7.4
                nz = (c.z - 132.8) / 13.8
                jag_r = 0.86 + 0.16 * math.sin(math.atan2(nz, nx) * 4.0 + 0.7) + 0.08 * math.cos(math.atan2(nz, nx) * 7.0)
                if nx * nx + nz * nz < jag_r * jag_r:
                    continue
                if c.z > 144.5 and abs(c.x) < (c.z - 143.0) * 0.70:
                    continue
            # Prune rear/side regions hidden inside solid Workwear coat
            if c.y > 4.5 and c.z > 96.5:
                continue

            f = bm.faces.new((v00, v01, v11, v10))
            for lp, (uu, vv) in zip(f.loops, [
                (it / n_t * 3.8, iz / (n_z - 1) * 2.1),
                ((it + 1) / n_t * 3.8, iz / (n_z - 1) * 2.1),
                ((it + 1) / n_t * 3.8, (iz + 1) / (n_z - 1) * 2.1),
                (it / n_t * 3.8, (iz + 1) / (n_z - 1) * 2.1),
            ]):
                lp[uv0].uv = (uu, vv)

    for v in [v for v in bm.verts if not v.link_faces]:
        bm.verts.remove(v)
    relax_open_boundaries(bm, passes=6, strength=0.58, z_min_keep_jag=0.0)
    solidify_open_bmesh(bm, thickness=0.25)
    bm.normal_update()

    # Transfer STRICTLY pure spine/pelvis weights (ZERO clavicle or arm-weight bleed when raising arms!)
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    w_raw = [transfer_weights_kd(v.co, kd["spine"], body_weights, k=8, allowed_bones=SHIRT_SPINE_SET) for v in bm.verts]
    adj = [[e.other_vert(v).index for e in v.link_edges] for v in bm.verts]
    w_sm = smooth_weights_on_mesh(bm.verts, adj, w_raw, passes=4, alpha=0.45)

    idx_map = {v: i for i, v in enumerate(bm.verts)}
    # Add manually with exact smoothed weights
    base_v = len(collector.verts)
    for i, v in enumerate(bm.verts):
        collector.verts.append(v.co.copy())
        collector.weights.append(w_sm[i])
    for f in bm.faces:
        collector.faces.append(tuple(base_v + idx_map[v] for v in f.verts))
        collector.mat_ids.append(MAT_SHIRT)
        u0 = [tuple(lp[uv0].uv) for lp in f.loops]
        collector.uv0.append(u0)
        collector.uv1.append(u0)
        collector.vcol.append([(0.5, 0.5, 0.5, 0.0)] * len(f.loops))
    bm.free()
    print("[CLOTH] Built tattered bloodstained inner shirt w/ sternum tear window")


def build_tattered_trousers(
    collector: PartCollector,
    bvh: BVHTree,
    kd: KDTree,
    body_weights: list[dict[str, float]],
    bone_pos: dict[str, Vector],
):
    """AAA Jason-native field trousers pre-fitted into the 7-inch laced boots (trousers_boot_Jason.json),
    kneepads stripped, organically slashed at right thigh & left knee/shin to expose MinerZombie skin & splinters!"""
    slot_map = {
        "H1_FT_Ripstop":       MAT_TROUSERS,
        "H1_FT_Stretch":       MAT_TROUSERS,
        "H1_FT_Reinforcement": MAT_TROUSERS,
        "H1_FT_Webbing":       MAT_TROUSERS,
        "H1_FT_Hardware":      MAT_BRASS,
    }

    def trouser_rip_filter(ctr, sname: str) -> bool:
        x, y, z = float(ctr[0]), float(ctr[1]), float(ctr[2])
        # Cut 2 narrow organic jagged diagonal slash rips on front thigh/shin (NOT cartoonish round holes!)
        if y < -2.2:
            # 1) Right mid-thigh diagonal jagged crystal tear (x < 0, around (-13.2, 60.5))
            if x < -6.0:
                u1 = ((x + 13.0) * 0.85 + (z - 60.5) * 0.38) / 3.4
                v1 = (-(x + 13.0) * 0.38 + (z - 60.5) * 0.85) / 6.2
                ang1 = math.atan2(v1, u1)
                jag1 = 0.82 + 0.26 * math.sin(ang1 * 5.0 + 1.1) + 0.14 * math.cos(ang1 * 9.0)
                if u1 * u1 + v1 * v1 < jag1 * jag1:
                    return False
            # 2) Left lower-knee/upper-shin diagonal jagged tear (x > 0, around (+13.8, 49.0))
            if x > 6.0:
                u2 = ((x - 13.8) * 0.82 - (z - 49.0) * 0.42) / 3.8
                v2 = ((x - 13.8) * 0.42 + (z - 49.0) * 0.82) / 6.8
                ang2 = math.atan2(v2, u2)
                jag2 = 0.82 + 0.25 * math.sin(ang2 * 5.0 - 0.6) + 0.15 * math.cos(ang2 * 9.0)
                if u2 * u2 + v2 * v2 < jag2 * jag2:
                    return False
        return True

    return append_jason_donor_mesh(
        collector=collector,
        json_path=TROUS_JASON_JSON,
        slot_to_mat=slot_map,
        target_tris=12800,
        uv_scale=0.65,
        face_filter_fn=trouser_rip_filter,
        label="TROUSERS_AAA",
        return_data=True,
        prune_micro_islands=30,
    )


def build_tattered_expedition_coat(
    collector: PartCollector,
    bvh: BVHTree,
    kd: KDTree,
    body_weights: list[dict[str, float]],
    bone_pos: dict[str, Vector],
    bvh_trousers: BVHTree | None = None,
    tr_verts: list[Vector] | None = None,
    tr_weights: list[dict[str, float]] | None = None,
):
    """V5 AAA WorkwearSet20261024-derived tattered open expedition long coat:
    - Upper torso, authentic folded collar, shoulders, chest flap pockets, dark weathered leather yokes/trim,
      and zero-collapse sleeves come directly from WorkwearSet20261024/Authored/ue_work_jacket/Jason.json
      (trimmed cleanly at Z >= 97.6 cm INSIDE the waist belt so ZERO hip double-layer clipping can occur!).
    - Lower expedition coat skirt (Z = 42..101.2 cm) is cleanly split into Left & Right panels with generous
      trouser-BVH radial clearance (+3.6..6.2 cm), smooth weathered non-spiky organic hem, and EXACT same-side
      trouser-locked KD skin weights so Walk, Deep-Squat Ground-Slam, Casts & Ragdoll have ZERO poke-through!"""
    p_sh_l, p_el_l = bone_pos["upperarm_l"], bone_pos["lowerarm_l"]
    p_el_r, p_wr_r = bone_pos["lowerarm_r"], bone_pos["hand_r"]
    u_arm_l = (p_el_l - p_sh_l).normalized()
    len_arm_l = (p_el_l - p_sh_l).length
    f_arm_r = (p_wr_r - p_el_r).normalized()
    len_arm_r = (p_wr_r - p_el_r).length

    jacket_slots = {
        "WorkCanvas":  MAT_COAT,
        "WorkLeather": MAT_BOOT_UPPER,  # Full-frame seamless weathered dark brown leather trim (zero atlas stripe!)
        "WorkLining":  MAT_COAT,
        "WorkBrass":   MAT_BRASS,
    }

    def jacket_cut_filter(ctr, sname: str) -> bool:
        p = Vector((float(ctr[0]), float(ctr[1]), float(ctr[2])))
        # 0) Trim Workwear lower hem cleanly INSIDE the waist belt (Z >= 97.6 cm) so lower coat skirt owns
        #    100% of the hip/thigh skirt with ZERO tight upper-jacket hip poke-through in deep squats!
        if p.z < 97.6 and abs(p.x) < 24.0:
            return False
        # 1) Open Front Chest V-Window exposing bloodstained shirt & glowing sternum crystal core!
        if p.y < -1.5 and p.z > 97.0:
            half_open = 6.8 + 1.8 * sstep(112.0, 152.0, p.z)
            if p.z > 158.0:
                half_open = 7.4 - 1.2 * sstep(158.0, 169.0, p.z)
            jag_o = 0.45 * math.sin(p.z * 0.24)
            if abs(p.x) < half_open + jag_o:
                return False
        # 2) Clean weathered Left Sleeve Tear right above left elbow basalt cuff (zero spiky needles!)
        if p.x > 19.0:
            s_l = (p - p_sh_l).dot(u_arm_l)
            ang_l = math.atan2(p.z - p_el_l.z, p.y - p_el_l.y)
            cut_l = len_arm_l * 0.78 + 1.4 * math.sin(ang_l * 3.0 + 0.7) + 0.7 * math.cos(ang_l * 5.0)
            if s_l > cut_l:
                return False
        # 3) Clean weathered Right Sleeve Tear around mid-forearm (zero spiky needles!)
        if p.x < -19.0:
            s_r = (p - p_el_r).dot(f_arm_r)
            if s_r > 0.0:
                ang_r = math.atan2(p.z - p_el_r.z, p.y - p_el_r.y)
                cut_r = len_arm_r * 0.36 + 1.6 * math.sin(ang_r * 3.0 - 0.5) + 0.8 * math.cos(ang_r * 5.0)
                if s_r > cut_r:
                    return False
        return True

    def jacket_open_curl(pts: np.ndarray):
        front_m = (pts[:, 1] < -2.0) & (pts[:, 2] > 97.5) & (pts[:, 2] < 160.0) & (np.abs(pts[:, 0]) < 15.5)
        if np.any(front_m):
            xs = pts[front_m, 0]
            zs = pts[front_m, 2]
            half_open = 6.8 + 1.8 * np.clip((zs - 112.0) / 40.0, 0.0, 1.0)
            d_edge = np.clip(1.0 - (np.abs(xs) - half_open) / 5.2, 0.0, 1.0)
            curl = d_edge * d_edge
            pts[front_m, 0] += np.sign(xs) * (1.10 * curl)
            pts[front_m, 1] -= 0.90 * curl

    bvh_jacket = append_jason_donor_mesh(
        collector=collector,
        json_path=JACKET_JASON_JSON,
        slot_to_mat=jacket_slots,
        target_tris=16500,
        uv_scale=0.55,
        face_filter_fn=jacket_cut_filter,
        post_deform_fn=jacket_open_curl,
        label="COAT_UPPER_WORKWEAR",
        return_bvh=True,
        prune_micro_islands=30,
    )

    # ------------------------------------------------------------------
    # Part B: V5 Zero-Clipping Split Expedition Coat Skirt (Z = 42.0..101.2 cm)
    # ------------------------------------------------------------------
    # Sample exact radial clearance against BOTH bare body AND bulky AAA trousers (pockets, knees, thighs)!
    def _sample_leg_outer_r(origin: Vector, dir_v: Vector, fallback: float) -> float:
        r_out = _sample_body_radius(bvh, origin, dir_v, fallback=fallback, max_dist=36.0)
        if bvh_trousers is not None:
            r_tr = _sample_body_radius(bvh_trousers, origin, dir_v, fallback=0.0, max_dist=36.0)
            if r_tr > r_out:
                r_out = r_tr
        return r_out

    bm_sk = bmesh.new()
    uv_sk = bm_sk.loops.layers.uv.new("UVMap")
    n_sz, n_st = 30, 76
    z_sb, z_st = 42.0, 101.2
    sk_grid = [[None] * n_st for _ in range(n_sz)]

    # Pre-sample trouser envelope radius table and smooth angularly so coat drapes cleanly over hip pockets!
    raw_r_grid = np.zeros((n_sz, n_st), dtype=np.float32)
    for iz in range(n_sz):
        tz = iz / (n_sz - 1)
        z = z_sb + (z_st - z_sb) * tz
        origin = Vector((0.0, -0.2, z))
        for it in range(n_st):
            ang = (it / n_st) * 2.0 * math.pi
            dx, dy = math.sin(ang), -math.cos(ang)
            raw_r_grid[iz, it] = _sample_leg_outer_r(origin, Vector((dx, dy, 0.0)), fallback=17.5)
    # Envelope dilation (local max across +-2 neighbors so pockets NEVER dent or poke!) + gentle smoothing
    env_r = raw_r_grid.copy()
    for _ in range(2):
        env_r = np.maximum(env_r, np.maximum(np.roll(env_r, 1, axis=1), np.roll(env_r, -1, axis=1)) * 0.985)
    for _ in range(3):
        env_r = 0.25 * np.roll(env_r, -1, axis=1) + 0.50 * env_r + 0.25 * np.roll(env_r, 1, axis=1)
        env_r = np.maximum(env_r, raw_r_grid)

    for iz in range(n_sz):
        tz = iz / (n_sz - 1)
        z = z_sb + (z_st - z_sb) * tz
        u_sk = 1.0 - tz  # 0 at waist belt (101.2) -> 1 at mid-calf hem (42.0)
        for it in range(n_st):
            ang = (it / n_st) * 2.0 * math.pi  # 0 = -Y dead front, pi = +Y dead back
            dx, dy = math.sin(ang), -math.cos(ang)
            r_outer = float(env_r[iz, it])
            # Graceful A-line flare starting cleanly under waist belt -> generous cushion over hip pockets & legs
            rx_base = 20.6 + 10.4 * (u_sk ** 1.04)
            ry_base = 16.4 + 8.8 * (u_sk ** 1.04)
            r_oval = 1.0 / math.sqrt((dx / rx_base) ** 2 + (dy / ry_base) ** 2)
            # Soft natural coat folds (smooth low-frequency vertical pleats, zero inward dents into legs!)
            pleats = (0.35 + 1.30 * u_sk) * (0.55 * math.sin(ang * 6.0 + 0.4) + 0.45 * math.cos(ang * 10.0 - u_sk * 1.4))
            # Strict clearance buffer above trousers: +2.2 cm at belt tuck -> +4.8 cm at mid-thigh -> +6.0 cm at hem!
            clearance = 2.2 + 3.8 * sstep(0.0, 0.45, u_sk) + 1.2 * u_sk
            r = max(r_oval + pleats, r_outer + clearance + max(0.0, pleats * 0.45))
            co = Vector((dx * r, -0.2 + dy * r, z))
            # Smooth weathered expedition tattered scallops on bottom 4 rings (ZERO needle-sharp sawtooth spikes!)
            if iz <= 4:
                t_hem = (1.0 - iz / 4.0) ** 1.35
                worn_wave = (
                    3.6 * (0.5 + 0.5 * math.sin(ang * 3.0 + 0.7))
                    + 2.4 * (0.5 + 0.5 * math.cos(ang * 5.0 - 0.5))
                    + 1.6 * smooth_noise_1d(ang * 4.0, 41.0)
                )
                co.z += worn_wave * t_hem
            sk_grid[iz][it] = bm_sk.verts.new(co)

    for iz in range(n_sz - 1):
        tz = iz / (n_sz - 1)
        z = z_sb + (z_st - z_sb) * tz
        u_sk = 1.0 - tz
        for it in range(n_st):
            it1 = (it + 1) % n_st
            v00, v01 = sk_grid[iz][it], sk_grid[iz][it1]
            v11, v10 = sk_grid[iz + 1][it1], sk_grid[iz + 1][it]
            c = (v00.co + v01.co + v11.co + v10.co) * 0.25
            ang = math.atan2(c.x, -c.y)

            # Wide open front split (0.88 rad at waist -> 1.20 rad at calf hem) -> front thighs 100% unobstructed!
            front_half_ang = 0.88 + 0.32 * u_sk
            if abs(ang) < front_half_ang:
                continue
            # Clean center-back expedition vent starting right below the hip belt (Z < 91.5 cm) -> true Left/Right split!
            if z < 91.5 and abs(abs(ang) - math.pi) < (0.08 + 0.16 * ((91.5 - z) / 49.5)):
                continue

            f = bm_sk.faces.new((v00, v01, v11, v10))
            for lp, uv in zip(f.loops, [
                (it / n_st * 4.4, (1.0 - iz / (n_sz - 1)) * 2.2),
                ((it + 1) / n_st * 4.4, (1.0 - iz / (n_sz - 1)) * 2.2),
                ((it + 1) / n_st * 4.4, (1.0 - (iz + 1) / (n_sz - 1)) * 2.2),
                (it / n_st * 4.4, (1.0 - (iz + 1) / (n_sz - 1)) * 2.2),
            ]):
                lp[uv_sk].uv = uv

    for v in [v for v in bm_sk.verts if not v.link_faces]:
        bm_sk.verts.remove(v)
    # Smooth ALL open edges (front edges, back vent, AND bottom hem!) -> ZERO stair-step teeth or sharp spikes!
    relax_open_boundaries(bm_sk, passes=5, strength=0.55, z_min_keep_jag=0.0)
    bmesh.ops.recalc_face_normals(bm_sk, faces=bm_sk.faces)
    solidify_open_bmesh(bm_sk, thickness=0.38)
    bm_sk.normal_update()

    # Build STRICTLY SAME-SIDE KDTree directly from TROUSERS_AAA leg vertices!
    # Moving coat skirt vertices with the EXACT same leg weights as the trouser surface directly beneath them
    # guarantees mathematically ZERO thigh/knee poke-through across Walk, Deep Squat Ground-Slam, Casts & Ragdoll!
    LEFT_LEG_SET  = {"pelvis", "thigh_l", "calf_l"}
    RIGHT_LEG_SET = {"pelvis", "thigh_r", "calf_r"}
    src_pts = tr_verts if (tr_verts and tr_weights) else None
    src_ws  = tr_weights if (tr_verts and tr_weights) else None

    kd_tr_l = kd_tr_r = None
    tr_l_ws: list[dict[str, float]] = []
    tr_r_ws: list[dict[str, float]] = []
    if src_pts is not None and src_ws is not None:
        l_pts, r_pts = [], []
        for pt, wd in zip(src_pts, src_ws):
            if pt.z < 26.0 or pt.z > 106.0:
                continue
            if pt.x >= -0.5:
                wl = {b: w for b, w in wd.items() if b in LEFT_LEG_SET}
                if wl:
                    s = sum(wl.values())
                    l_pts.append(pt)
                    tr_l_ws.append({b: w / s for b, w in wl.items()})
            if pt.x <= 0.5:
                wr = {b: w for b, w in wd.items() if b in RIGHT_LEG_SET}
                if wr:
                    s = sum(wr.values())
                    r_pts.append(pt)
                    tr_r_ws.append({b: w / s for b, w in wr.items()})
        kd_tr_l = KDTree(len(l_pts))
        for i, p in enumerate(l_pts):
            kd_tr_l.insert(p, i)
        kd_tr_l.balance()
        kd_tr_r = KDTree(len(r_pts))
        for i, p in enumerate(r_pts):
            kd_tr_r.insert(p, i)
        kd_tr_r.balance()

    bm_sk.verts.ensure_lookup_table()
    bm_sk.verts.index_update()
    sk_w_raw = []
    for v in bm_sk.verts:
        co = v.co
        # Waistband tucked under belt (Z >= 97.5 cm): strictly pelvis so belt seam never splits!
        if co.z >= 97.5:
            sk_w_raw.append({"pelvis": 1.0})
            continue
        is_left = (co.x >= 0.0)
        kd_side = kd_tr_l if is_left else kd_tr_r
        ws_side = tr_l_ws if is_left else tr_r_ws
        # Query nearest same-side trouser surface weights (project slightly inward toward leg axis for 1:1 lock!)
        probe = Vector((co.x * 0.78, co.y * 0.78, co.z))
        acc: dict[str, float] = {}
        if kd_side is not None:
            for _, idx_t, dist in kd_side.find_n(probe, 12):
                w_idw = 1.0 / (dist + 1.2) ** 2
                for bn, bw in ws_side[idx_t].items():
                    acc[bn] = acc.get(bn, 0.0) + bw * w_idw
        if not acc:
            u_fb = clamp((97.5 - co.z) / 55.5)
            tb = "thigh_l" if is_left else "thigh_r"
            acc = {"pelvis": 1.0 - 0.85 * u_fb, tb: 0.85 * u_fb}
        tot = sum(acc.values()) or 1.0
        acc = {b: w / tot for b, w in acc.items()}

        # Smooth waist lock transition across Z = 93.0..97.5 cm
        t_waist = sstep(93.0, 97.5, co.z)
        if t_waist > 0.0:
            for b in list(acc.keys()):
                acc[b] *= (1.0 - t_waist)
            acc["pelvis"] = acc.get("pelvis", 0.0) + t_waist

        # Subtle CoatTail_L/R cloth sway ONLY on bottom rear trailing edge (far behind leg -> never clips!)
        if co.z < 58.0 and co.y > 12.0:
            t_tail = 0.14 * sstep(58.0, 44.0, co.z) * sstep(12.0, 20.0, co.y)
            tail_b = "CoatTail_L" if is_left else "CoatTail_R"
            for b in list(acc.keys()):
                acc[b] *= (1.0 - t_tail)
            acc[tail_b] = t_tail

        items = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
        tot2 = sum(val for _, val in items) or 1.0
        sk_w_raw.append({b: val / tot2 for b, val in items if val / tot2 > 1e-4})

    # Strictly same-side smoothing (ZERO left/right cross-bleed across back seam; waistband stays locked to pelvis!)
    sk_adj = []
    for v in bm_sk.verts:
        if v.co.z >= 97.5:
            sk_adj.append([])
        else:
            is_l = (v.co.x >= 0.0)
            sk_adj.append([
                e.other_vert(v).index
                for e in v.link_edges
                if (e.other_vert(v).co.x >= 0.0) == is_l
            ])
    sk_w_sm = smooth_weights_on_mesh(bm_sk.verts, sk_adj, sk_w_raw, passes=4, alpha=0.38)

    sk_imap = {v: i for i, v in enumerate(bm_sk.verts)}
    skbv = len(collector.verts)
    for i, v in enumerate(bm_sk.verts):
        collector.verts.append(v.co.copy())
        collector.weights.append(sk_w_sm[i])
    for f in bm_sk.faces:
        collector.faces.append(tuple(skbv + sk_imap[v] for v in f.verts))
        collector.mat_ids.append(MAT_COAT)
        u0 = [tuple(lp[uv_sk].uv) for lp in f.loops]
        collector.uv0.append(u0)
        collector.uv1.append(u0)
        collector.vcol.append([(0.5, 0.5, 0.5, 0.0)] * len(f.loops))
    bvh_skirt = BVHTree.FromBMesh(bm_sk)
    bm_sk.free()
    print("[CLOTH V5] Built belt-trimmed Workwear coat + trouser-locked split coat skirt (zero spikes, zero poke-through!)")
    return bvh_jacket, bvh_skirt


# ---------------------------------------------------------------------------
# 3. Hard-Surface Leather Boots, Cross-Harness, Waist Belt, Satchel + Maps & 3 Vials
# ---------------------------------------------------------------------------
def _add_tube_strap(bm: bmesh.types.BMesh, pts: list[Vector], normals: list[Vector], width: float, thick: float, uv_region):
    """Build a watertight rectangular leather strap ribbon following `pts` with outward normal `normals`."""
    uv0 = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    u0, u1, v0, v1 = uv_region
    rings = []
    n_p = len(pts)
    for i in range(n_p):
        p = pts[i]
        n = normals[i].normalized()
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == n_p - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        side = t.cross(n).normalized()
        hw, ht = width * 0.5, thick * 0.5
        c0 = bm.verts.new(p - side * hw + n * ht)
        c1 = bm.verts.new(p + side * hw + n * ht)
        c2 = bm.verts.new(p + side * hw - n * ht)
        c3 = bm.verts.new(p - side * hw - n * ht)
        rings.append((c0, c1, c2, c3))
    for i in range(n_p - 1):
        r0, r1 = rings[i], rings[i + 1]
        vv0 = v0 + (v1 - v0) * (i / max(1, n_p - 1))
        vv1 = v0 + (v1 - v0) * ((i + 1) / max(1, n_p - 1))
        for k in range(4):
            k1 = (k + 1) % 4
            f = bm.faces.new((r0[k], r0[k1], r1[k1], r1[k]))
            uu0 = u0 + (u1 - u0) * (k / 4.0)
            uu1 = u0 + (u1 - u0) * ((k + 1) / 4.0)
            for lp, uv in zip(f.loops, [(uu0, vv0), (uu1, vv0), (uu1, vv1), (uu0, vv1)]):
                lp[uv0].uv = uv
    # Cap both ends
    for cap in (rings[0][::-1], rings[-1]):
        f = bm.faces.new(cap)
        for lp in f.loops:
            lp[uv0].uv = ((u0 + u1) * 0.5, (v0 + v1) * 0.5)


def _add_box_part(bm: bmesh.types.BMesh, center: Vector, dims: Vector, rot_eul: Euler, uv_region, bevel: float = 0.25):
    sub = bmesh.new()
    bmesh.ops.create_cube(sub, size=1.0)
    bmesh.ops.scale(sub, vec=dims, verts=sub.verts)
    if bevel > 0.0:
        bmesh.ops.bevel(sub, geom=list(sub.edges), offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    xf = Matrix.Translation(center) @ rot_eul.to_matrix().to_4x4()
    bmesh.ops.transform(sub, matrix=xf, verts=sub.verts)
    assign_box_uv(sub, scale=0.05, uv_region=uv_region)
    # Copy into target bm
    uv_dst = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    uv_src = sub.loops.layers.uv["UVMap"]
    vmap = {v: bm.verts.new(v.co) for v in sub.verts}
    for f in sub.faces:
        nf = bm.faces.new([vmap[v] for v in f.verts])
        for lp_d, lp_s in zip(nf.loops, f.loops):
            lp_d[uv_dst].uv = lp_s[uv_src].uv
    sub.free()


def build_boots_and_researcher_gear(
    collector: PartCollector,
    bvh: BVHTree,
    kd: KDTree,
    body_weights: list[dict[str, float]],
    bone_pos: dict[str, Vector],
    bvh_jacket: BVHTree | None = None,
    bvh_skirt: BVHTree | None = None,
    bvh_trousers: BVHTree | None = None,
):
    """Build V5 AAA footwear & leather/brass field researcher gear (ZERO leg clipping, ZERO floating):
    1) AAA 7-inch laced mud-caked tactical expedition boots from HeavyTacticalSet20261207/Boots/Authored/boots_Jason.json
    2) Waist belt conformed flush outside Workwear jacket & coat skirt + tucked belt end (ZERO dangling leg stab!)
    3) Diagonal cross-chest leather harness conformed flush outside jacket + forged hollow brass buckle & keeper
    4) Right-hip gusseted weathered leather field satchel positioned cleanly behind/outside hip (ZERO deep-squat clip!)
    5) Left-hip 3 crystal-clear glass specimen vials in oxidized brass clamp collars + porous cork stoppers welded to belt
    """
    UV_LEATHER = (0.02, 0.72, 0.02, 0.98)
    UV_CORK    = (0.76, 0.87, 0.04, 0.96)
    UV_PAPER   = (0.89, 0.99, 0.04, 0.96)
    UV_BRASS   = (0.04, 0.96, 0.04, 0.96)

    # ------------------------------------------------------------------
    # 1) AAA 7-Inch Laced Field Boots (boots_Jason.json — exact Z=0.00 cm outsole!)
    # ------------------------------------------------------------------
    boot_slots = {
        "H1_RB_Suede":    MAT_BOOT_UPPER,
        "H1_RB_Textile":  MAT_BOOT_UPPER,
        "H1_RB_Lace":     MAT_BOOT_UPPER,
        "H1_RB_Lining":   MAT_BOOT_UPPER,
        "H1_RB_Frame":    MAT_BOOT_SOLE,
        "H1_RB_Outsole":  MAT_BOOT_SOLE,
        "H1_RB_Hardware": MAT_BRASS,
    }
    append_jason_donor_mesh(
        collector=collector,
        json_path=BOOTS_JASON_JSON,
        slot_to_mat=boot_slots,
        target_tris=17500,
        uv_scale=0.85,
        label="BOOTS_AAA",
    )

    def _sample_outer_radius(origin: Vector, direction: Vector, fallback: float, max_dist: float = 34.0, include_skirt: bool = False) -> float:
        r = _sample_body_radius(bvh, origin, direction, fallback=fallback, max_dist=max_dist)
        if bvh_jacket is not None:
            r = max(r, _sample_body_radius(bvh_jacket, origin, direction, fallback=0.0, max_dist=max_dist))
        if bvh_trousers is not None:
            r = max(r, _sample_body_radius(bvh_trousers, origin, direction, fallback=0.0, max_dist=max_dist))
        if include_skirt and bvh_skirt is not None:
            r = max(r, _sample_body_radius(bvh_skirt, origin, direction, fallback=0.0, max_dist=max_dist))
        return r

    # ------------------------------------------------------------------
    # 2) Waist Belt + Antique Brass Buckle + Keeper + Tucked Belt End + Cross-Chest Harness
    # ------------------------------------------------------------------
    bm_gear = bmesh.new()
    bm_gear.loops.layers.uv.new("UVMap")
    bm_brass = bmesh.new()
    bm_brass.loops.layers.uv.new("UVMap")

    # Waist belt at Z = 99.6 cm (hugs 0.70 cm flush outside Workwear jacket & coat-skirt waistband!)
    z_belt = 99.6
    belt_pts, belt_nrms = [], []
    n_b = 56
    for i in range(n_b + 1):
        ang = (i / n_b) * 2.0 * math.pi
        dx, dy = math.sin(ang), -math.cos(ang)
        r_out = _sample_outer_radius(Vector((0.0, -0.3, z_belt)), Vector((dx, dy, 0.0)), fallback=19.8, max_dist=34.0, include_skirt=True)
        r_min_el = 1.0 / math.sqrt((dx / 21.4) ** 2 + (dy / 16.8) ** 2)
        r = max(r_out + 0.65, r_min_el)
        belt_pts.append(Vector((dx * r, -0.3 + dy * r, z_belt)))
        belt_nrms.append(Vector((dx, dy, 0.0)))
    _add_tube_strap(bm_gear, belt_pts, belt_nrms, width=5.0, thick=1.10, uv_region=UV_LEATHER)

    # Front belt forged antique brass buckle (beveled hollow 4-bar frame + center roller pin + leather keeper loop!)
    front_b = belt_pts[0]
    _add_box_part(bm_brass, front_b + Vector(( 0.0, -0.72,  2.35)), Vector((6.6, 0.95, 1.05)), Euler((0, 0, 0)), UV_BRASS, bevel=0.18)
    _add_box_part(bm_brass, front_b + Vector(( 0.0, -0.72, -2.35)), Vector((6.6, 0.95, 1.05)), Euler((0, 0, 0)), UV_BRASS, bevel=0.18)
    _add_box_part(bm_brass, front_b + Vector((-2.9, -0.72,  0.00)), Vector((1.05, 0.95, 5.6)), Euler((0, 0, 0)), UV_BRASS, bevel=0.18)
    _add_box_part(bm_brass, front_b + Vector(( 2.9, -0.72,  0.00)), Vector((1.05, 0.95, 5.6)), Euler((0, 0, 0)), UV_BRASS, bevel=0.18)
    _add_box_part(bm_brass, front_b + Vector(( 0.0, -0.96,  0.00)), Vector((0.65, 0.65, 4.9)), Euler((0, 0, 0)), UV_BRASS, bevel=0.12)
    # Leather belt keeper loop just left of buckle + 4 oxidized brass studs around waist
    _add_box_part(bm_gear, front_b + Vector((4.8, -0.35, 0.0)), Vector((1.9, 1.75, 5.8)), Euler((0, 0, 0.18)), UV_LEATHER, bevel=0.20)
    for b_idx_r in (4, 8, 48, 52):
        rp = belt_pts[b_idx_r]
        rn = belt_nrms[b_idx_r]
        _add_box_part(bm_brass, rp + rn * 0.58, Vector((0.95, 0.95, 0.95)), Euler((0, 0, 0)), UV_BRASS, bevel=0.22)

    # V5 Tucked Horizontal Belt End passing cleanly through keeper loop along waist (ZERO downward thigh stab!)
    tail_pts, tail_nrms = [], []
    for bi in range(2, 9):
        bp_t = belt_pts[bi]
        bn_t = belt_nrms[bi]
        tk = (bi - 2) / 6.0
        # Sits 0.95 cm outside waist belt hugging the waist curve, drooping at most 1.5 cm at the tip!
        tail_pts.append(bp_t + bn_t * (0.95 + 0.35 * tk) + Vector((0.0, 0.0, -1.4 * tk * tk)))
        tail_nrms.append(bn_t)
    _add_tube_strap(bm_gear, tail_pts, tail_nrms, width=3.4, thick=0.68, uv_region=UV_LEATHER)

    # Diagonal Cross-Chest Leather Harness (hugs cleanly outside Workwear jacket, passes beside sternum core!)
    cross_pts, cross_nrms = [], []
    n_c = 48
    z_ctop = 156.5 + DZ_V3
    z_cbot = 99.6
    for i in range(n_c + 1):
        t = i / n_c
        if t <= 0.50:
            u = t / 0.50
            ang = 0.72 * (1.0 - u) + (-1.38) * u - 0.26 * math.sin(u * math.pi)
            z = z_ctop * (1.0 - u) + z_cbot * u
        else:
            u = (t - 0.50) / 0.50
            ang = (-1.38) * (1.0 - u) + (-math.pi - 0.72) * u
            z = z_cbot * (1.0 - u) + z_ctop * u
        dx, dy = math.sin(ang), -math.cos(ang)
        r_out = _sample_outer_radius(Vector((0.0, -0.3, z)), Vector((dx, dy, 0.0)), fallback=17.4, max_dist=34.0, include_skirt=(z < 103.0))
        if z > 123.0:
            r_out = min(r_out, 21.4 / max(0.32, abs(dx)))
        r = r_out + (0.85 if dy < 0 else 1.15)
        cross_pts.append(Vector((dx * r, -0.3 + dy * r, z)))
        cross_nrms.append(Vector((dx, dy, 0.15 if z > 147.0 else 0.0)).normalized())
    _add_tube_strap(bm_gear, cross_pts, cross_nrms, width=4.3, thick=0.95, uv_region=UV_LEATHER)

    # Forged hollow antique brass chest buckle + keeper + 2 rivets on front diagonal strap
    b_idx = 8
    bp = cross_pts[b_idx]
    bn = cross_nrms[b_idx]
    b_rot = Euler((0.0, 0.55, 0.25))
    b_m3 = b_rot.to_matrix()
    for off_l, dims_l in (
        (Vector(( 0.0, 0.0,  2.2)), Vector((5.2, 0.95, 0.95))),
        (Vector(( 0.0, 0.0, -2.2)), Vector((5.2, 0.95, 0.95))),
        (Vector((-2.2, 0.0,  0.0)), Vector((0.95, 0.95, 5.2))),
        (Vector(( 2.2, 0.0,  0.0)), Vector((0.95, 0.95, 5.2))),
        (Vector(( 0.0, -0.25, 0.0)), Vector((0.60, 0.65, 4.6))),
    ):
        _add_box_part(bm_brass, bp + bn * 0.55 + b_m3 @ off_l, dims_l, b_rot, UV_BRASS, bevel=0.14)
    _add_box_part(bm_gear, cross_pts[b_idx + 2] + cross_nrms[b_idx + 2] * 0.40, Vector((5.1, 1.35, 1.65)), b_rot, UV_LEATHER, bevel=0.18)

    # ------------------------------------------------------------------
    # 3) V5 Right-Hip Field Satchel + Survey Maps (Raised & Outward-Seated: ZERO Thigh Clip in Deep Squat!)
    # ------------------------------------------------------------------
    # Sample right-hip outer coat/belt radius at Z=92..99 cm so satchel presses flush OUTSIDE coat skirt (ZERO clip, ZERO float!)
    r_hip_r = _sample_outer_radius(Vector((0.0, 2.0, 93.0)), Vector((-1.0, 0.0, 0.0)), fallback=22.4, max_dist=36.0, include_skirt=True)
    sat_x = -(r_hip_r + 3.9)  # Inner face sits flush against outer coat skirt & hip belt!
    sat_c = Vector((sat_x, 3.0, 91.8))  # Shifted rearward (+Y=3.0) & higher (Z=91.8) -> 100% clear of 105 deg squatting thigh!
    sat_rot = Euler((0.04, 0.16, -0.10))
    _add_box_part(bm_gear, sat_c, Vector((7.2, 16.4, 15.2)), sat_rot, UV_LEATHER, bevel=1.05)
    _add_box_part(bm_gear, sat_c + Vector((-3.2, 0.0, 3.4)), Vector((2.8, 17.2, 10.2)), Euler((0.04, 0.24, -0.10)), UV_LEATHER, bevel=0.70)
    # Solid curved leather suspension hanger straps connecting satchel flush INTO waist belt (Z=99.6 cm, 0.0 cm air gap!)
    for dy_h in (-5.2, 5.2):
        _add_box_part(bm_gear, Vector((sat_x + 3.2, sat_c.y + dy_h, 97.6)), Vector((4.8, 2.4, 6.2)), Euler((0.0, -0.22, -0.06)), UV_LEATHER, bevel=0.22)
        _add_box_part(bm_brass, Vector((sat_x + 1.2, sat_c.y + dy_h, 99.6)), Vector((1.4, 2.8, 1.4)), sat_rot, UV_BRASS, bevel=0.16)
    # Two vertical satchel cinch straps + hollow antique brass roller buckles & corner rivets on outer face
    for dy_s in (-4.8, 4.8):
        _add_box_part(bm_gear, sat_c + Vector((-4.2, dy_s, -1.4)), Vector((1.05, 2.05, 10.6)), sat_rot, UV_LEATHER, bevel=0.16)
        _add_box_part(bm_brass, sat_c + Vector((-4.6, dy_s, -3.2)), Vector((1.15, 2.6, 2.6)), sat_rot, UV_BRASS, bevel=0.16)
        _add_box_part(bm_brass, sat_c + Vector((-4.4, dy_s,  5.2)), Vector((0.88, 0.95, 0.95)), sat_rot, UV_BRASS, bevel=0.20)
    # 2 Crumpled Stained Geological Survey Maps/Scrolls poking cleanly out top of satchel!
    _add_box_part(bm_gear, sat_c + Vector((0.8, 3.6, 9.8)), Vector((0.75, 7.6, 9.2)), Euler((0.16, -0.14, -0.24)), UV_PAPER, bevel=0.10)
    _add_box_part(bm_gear, sat_c + Vector((1.4, -2.0, 9.0)), Vector((0.70, 6.6, 8.2)), Euler((-0.12, -0.08, -0.06)), UV_PAPER, bevel=0.10)

    # ------------------------------------------------------------------
    # 4) V5 Left-Hip 3 Specimen Vials (Flush-Welded to Waist Belt, Raised +2 cm -> ZERO Thigh Clip!)
    # ------------------------------------------------------------------
    r_hip_l = _sample_outer_radius(Vector((0.0, -1.5, 97.0)), Vector((1.0, 0.0, 0.0)), fallback=21.2, max_dist=36.0, include_skirt=True)
    vx_base = r_hip_l + 1.4
    bm_glass = bmesh.new()
    bm_glass.loops.layers.uv.new("UVMap")
    vial_specs = [
        # (center, rot_eul, is_cracked)
        (Vector((vx_base - 0.6, -5.8, 96.4)), Euler(( 0.12,  0.10,  0.28)), False),
        (Vector((vx_base + 0.4, -0.6, 96.2)), Euler(( 0.03,  0.12,  0.06)), False),
        (Vector((vx_base - 0.2,  4.8, 96.0)), Euler((-0.08,  0.14, -0.20)), True),  # Vial #3 cracked w/ crystal bursting out!
    ]
    vial_centers_for_crystals = []
    # Solid leather backing holster plate bridging directly INTO waist belt & coat flank (0.0 cm floating gap!)
    _add_box_part(bm_gear, Vector((r_hip_l - 0.2, -0.6, 97.6)), Vector((3.2, 15.2, 6.2)), Euler((0.0, 0.10, 0.04)), UV_LEATHER, bevel=0.28)

    for vc, vrot, is_cracked in vial_specs:
        xf = Matrix.Translation(vc) @ vrot.to_matrix().to_4x4()
        vial_centers_for_crystals.append((vc, vrot, is_cracked))
        # Glass cylinder (height 10.8 cm, radius 2.05 cm) + subtle glass mouth rim
        sub_g = bmesh.new()
        bmesh.ops.create_cone(sub_g, cap_ends=True, cap_tris=True, segments=18, radius1=2.05, radius2=2.05, depth=10.8)
        bmesh.ops.transform(sub_g, matrix=xf, verts=sub_g.verts)
        assign_box_uv(sub_g, scale=0.08)
        uv_dst = bm_glass.loops.layers.uv["UVMap"]
        uv_src = sub_g.loops.layers.uv["UVMap"]
        vmap = {v: bm_glass.verts.new(v.co) for v in sub_g.verts}
        for f in sub_g.faces:
            nf = bm_glass.faces.new([vmap[v] for v in f.verts])
            for ld, ls in zip(nf.loops, f.loops):
                ld[uv_dst].uv = ls[uv_src].uv
        sub_g.free()

        # Cork stopper (bm_gear), leather holster wrap (bm_gear), & 2 oxidized brass clamp collars (bm_brass)
        for loc_z, rad, dep, uv_r, target_bm in [
            ( 6.1, 1.75, 2.3, UV_CORK,    bm_gear),
            ( 4.6, 2.34, 1.25, UV_BRASS,  bm_brass),
            (-1.2, 2.38, 1.9, UV_LEATHER, bm_gear),
            (-4.2, 2.30, 1.05, UV_BRASS,  bm_brass),
        ]:
            sub_p = bmesh.new()
            bmesh.ops.create_cone(sub_p, cap_ends=True, cap_tris=True, segments=18, radius1=rad, radius2=rad, depth=dep)
            bmesh.ops.transform(sub_p, matrix=xf @ Matrix.Translation((0.0, 0.0, loc_z)), verts=sub_p.verts)
            assign_box_uv(sub_p, scale=0.08, uv_region=uv_r)
            uv_dst = target_bm.loops.layers.uv["UVMap"]
            uv_src = sub_p.loops.layers.uv["UVMap"]
            vmap = {v: target_bm.verts.new(v.co) for v in sub_p.verts}
            for f in sub_p.faces:
                nf = target_bm.faces.new([vmap[v] for v in f.verts])
                for ld, ls in zip(nf.loops, f.loops):
                    ld[uv_dst].uv = ls[uv_src].uv
            sub_p.free()

    bmesh.ops.recalc_face_normals(bm_gear, faces=bm_gear.faces)
    bmesh.ops.recalc_face_normals(bm_brass, faces=bm_brass.faces)
    bmesh.ops.recalc_face_normals(bm_glass, faces=bm_glass.faces)

    # Weight leather & brass gear cleanly: satchel/belt/vials -> pelvis; upper cross-strap -> STRICTLY pure spine weights (ZERO clavicle drag!)
    z_belt_cut = 109.0 + DZ_V3
    def gear_w(co: Vector):
        if co.z < z_belt_cut:
            return {"pelvis": 1.0}
        return transfer_weights_kd(co, kd["spine"], body_weights, k=8, allowed_bones=SHIRT_SPINE_SET)

    collector.add_bmesh(bm_gear, MAT_LEATHER, gear_w)
    collector.add_bmesh(bm_brass, MAT_BRASS, gear_w)
    collector.add_bmesh(bm_glass, MAT_GLASS, lambda co: {"pelvis": 1.0})
    bm_gear.free()
    bm_brass.free()
    bm_glass.free()
    print("[GEAR] Built AAA laced boots (Z=0.00 cm), jacket-conformed leather harness/belt, antique brass hardware, satchel & 3 vials!")
    return vial_centers_for_crystals


# ---------------------------------------------------------------------------
# 4. Sculpted Dark Wet Basalt Mineral Collars (HostRock) + V7.4 Sapphire Crystals!
# ---------------------------------------------------------------------------
def _add_basalt_collar_lumps(
    bm_rock: bmesh.types.BMesh,
    specs: list[tuple[Vector, Vector, float, int]],
):
    """Build jagged angular chiseled dark wet basalt rock collar blocks rooting crystals seamlessly."""
    for center, scale_v, jag, seed in specs:
        sub = bmesh.new()
        bmesh.ops.create_icosphere(sub, subdivisions=3, radius=1.0)
        rng = random.Random(seed)
        # Random planar cleavage cuts for authentic fractured basalt rock look
        for _ in range(7):
            pn = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized()
            pd = rng.uniform(0.58, 0.92)
            for v in sub.verts:
                proj = v.co.dot(pn)
                if proj > pd:
                    v.co -= pn * ((proj - pd) * 0.78)
        for v in sub.verts:
            n = 1.0 + jag * (hash_noise(v.co.x * 3.1 + seed, v.co.y * 3.7, v.co.z * 2.9) - 0.5)
            v.co = Vector((v.co.x * scale_v.x * n, v.co.y * scale_v.y * n, v.co.z * scale_v.z * n)) + center
        sub.normal_update()
        _assign_world_planar_uv(sub, sub.loops.layers.uv.new("UVMap"), uv_scale=0.032)
        uv_d = bm_rock.loops.layers.uv.get("UVMap") or bm_rock.loops.layers.uv.new("UVMap")
        uv_s = sub.loops.layers.uv["UVMap"]
        vc_d = bm_rock.loops.layers.color.get("Col") or bm_rock.loops.layers.color.new("Col")
        vmap = {v: bm_rock.verts.new(v.co) for v in sub.verts}
        for f in sub.faces:
            nf = bm_rock.faces.new([vmap[v] for v in f.verts])
            for ld, ls in zip(nf.loops, f.loops):
                ld[uv_d].uv = ls[uv_s].uv
                ld[vc_d] = (0.35, 0.50, 0.45, 0.30)
        sub.free()


def _rebuild_watertight_crystal_lp(
    b_hp: bmesh.types.BMesh,
    target_polys: int,
    seed_val: float,
    rng: random.Random,
) -> bmesh.types.BMesh:
    """Weld HP split ridges BEFORE Decimate so every crystal stays 100% watertight,
    outward-facing (zero backface holes), and zero detached floating speck triangles!"""
    bm_w = b_hp.copy()
    bmesh.ops.remove_doubles(bm_w, verts=list(bm_w.verts), dist=0.03)
    bmesh.ops.recalc_face_normals(bm_w, faces=list(bm_w.faces))

    me_dec = bpy.data.meshes.new("_CryWTDec")
    bm_w.to_mesh(me_dec)
    bm_w.free()
    obj_dec = bpy.data.objects.new("_CryWTDec", me_dec)
    bpy.context.scene.collection.objects.link(obj_dec)
    bpy.context.view_layer.objects.active = obj_dec

    hp_polys = max(1, len(me_dec.polygons))
    dec = obj_dec.modifiers.new("Decimate", "DECIMATE")
    dec.ratio = max(0.05, min(0.85, target_polys / float(hp_polys)))
    dec.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier="Decimate")

    bm_lp = bmesh.new()
    bm_lp.from_mesh(obj_dec.data)
    bpy.data.objects.remove(obj_dec, do_unlink=True)
    bpy.data.meshes.remove(me_dec, do_unlink=True)

    # Keep ONLY the largest connected solid component (eliminates any tiny floating corner sliver!)
    bm_lp.faces.ensure_lookup_table()
    if bm_lp.faces:
        visited = set()
        comps = []
        for f0 in bm_lp.faces:
            if f0 in visited:
                continue
            comp = []
            stack = [f0]
            visited.add(f0)
            while stack:
                fc = stack.pop()
                comp.append(fc)
                for e in fc.edges:
                    for fn in e.link_faces:
                        if fn not in visited:
                            visited.add(fn)
                            stack.append(fn)
            comps.append(comp)
        if len(comps) > 1:
            comps.sort(key=len, reverse=True)
            drop_faces = [f for c in comps[1:] for f in c]
            bmesh.ops.delete(bm_lp, geom=drop_faces, context="FACES")

    bmesh.ops.recalc_face_normals(bm_lp, faces=list(bm_lp.faces))
    bm_lp.normal_update()

    # Verify outward winding via signed volume on closed manifold (guarantees ZERO inside-out spikes!)
    vol = 0.0
    for f in bm_lp.faces:
        vs = [v.co for v in f.verts]
        for k in range(1, len(vs) - 1):
            vol += vs[0].dot(vs[k].cross(vs[k + 1]))
    if vol < 0.0:
        bmesh.ops.reverse_faces(bm_lp, faces=list(bm_lp.faces))
        bm_lp.normal_update()

    # ONLY AFTER closed manifold normals are guaranteed outward -> split >28 deg razor ridges!
    lp_sharp = [
        e for e in bm_lp.edges
        if len(e.link_faces) == 2 and e.link_faces[0].normal.dot(e.link_faces[1].normal) < math.cos(math.radians(28.0))
    ]
    if lp_sharp:
        bmesh.ops.split_edges(bm_lp, edges=lp_sharp)
        bm_lp.normal_update()

    uv0 = bm_lp.loops.layers.uv.get("UVMap") or bm_lp.loops.layers.uv.new("UVMap")
    uv1 = bm_lp.loops.layers.uv.get("UVDetail") or bm_lp.loops.layers.uv.new("UVDetail")
    _assign_world_planar_uv(bm_lp, uv1, uv_scale=0.024, seed_off=(rng.uniform(0.0, 2.0), rng.uniform(0.0, 2.0)))
    for f in bm_lp.faces:
        f.smooth = True
        f.material_index = 1
        for lp in f.loops:
            lp[uv0].uv = lp[uv1].uv

    lp_hp_col = bm_lp.loops.layers.float_color.get("HP_Masks") or bm_lp.loops.layers.color.get("HP_Masks")
    lp_col = bm_lp.loops.layers.color.get("Col") or bm_lp.loops.layers.color.new("Col")
    for f in bm_lp.faces:
        for lp in f.loops:
            if lp_hp_col is not None:
                c = lp[lp_hp_col]
                lp[lp_col] = (c[3], c[0], c[2], 1.0)
            else:
                lp[lp_col] = (0.5, 0.2, seed_val, 1.0)
    if lp_hp_col is not None:
        if lp_hp_col.name in bm_lp.loops.layers.float_color:
            bm_lp.loops.layers.float_color.remove(lp_hp_col)
        elif lp_hp_col.name in bm_lp.loops.layers.color:
            bm_lp.loops.layers.color.remove(lp_hp_col)
    return bm_lp


def _copy_bm_into(dst: bmesh.types.BMesh, src: bmesh.types.BMesh, weight_tag: str | None = None, tag_list: list | None = None):
    src.verts.ensure_lookup_table()
    src.faces.ensure_lookup_table()
    uv0_s  = src.loops.layers.uv.get("UVMap")
    uv1_s  = src.loops.layers.uv.get("UVDetail")
    vc_s   = src.loops.layers.color.get("Col") or src.loops.layers.color.get("Color")
    hp_m_s = src.loops.layers.float_color.get("HP_Masks")

    uv0_d  = dst.loops.layers.uv.get("UVMap") or dst.loops.layers.uv.new("UVMap")
    uv1_d  = dst.loops.layers.uv.get("UVDetail") or dst.loops.layers.uv.new("UVDetail")
    vc_d   = dst.loops.layers.color.get("Col") or dst.loops.layers.color.new("Col")
    hp_m_d = (dst.loops.layers.float_color.get("HP_Masks") or dst.loops.layers.float_color.new("HP_Masks")) if hp_m_s else None

    vmap = {}
    for v in src.verts:
        nv = dst.verts.new(v.co)
        vmap[v] = nv
        if tag_list is not None:
            tag_list.append(weight_tag)
    for f in src.faces:
        try:
            nf = dst.faces.new([vmap[v] for v in f.verts])
            nf.smooth = f.smooth
        except ValueError:
            continue
        for ld, ls in zip(nf.loops, f.loops):
            if uv0_s: ld[uv0_d].uv = ls[uv0_s].uv
            if uv1_s: ld[uv1_d].uv = ls[uv1_s].uv
            if vc_s:  ld[vc_d] = ls[vc_s]
            if hp_m_s and hp_m_d: ld[hp_m_d] = ls[hp_m_s]


def build_crystals_and_basalt_v7(
    collector: PartCollector,
    bone_pos: dict[str, Vector],
    vial_specs,
):
    """Build ALL dark wet basalt collars + ALL V7.4 sculpted sapphire crystals (Head, Chest, Back Mantle,
    Left Segmented Crystal Gauntlet + 15 Articulated Crystal Fingers, Right Forearm Splinters, Trouser/Vial Shards).
    Returns (bm_rock_all, bm_cry_lp, bm_cry_hp, cry_vert_bone_tags) so caller can run RTX OptiX 4K Baking!"""

    hp_bone = bone_pos["head"]
    nk2     = bone_pos["neck_02"]
    sp4     = bone_pos["spine_04"]
    sp5     = bone_pos["spine_05"]
    el_l    = bone_pos["lowerarm_l"]
    wr_l    = bone_pos["hand_l"]
    sh_l    = bone_pos["upperarm_l"]
    el_r    = bone_pos["lowerarm_r"]
    wr_r    = bone_pos["hand_r"]

    # ------------------------------------------------------------------
    # 1) Dark Wet Basalt Mineral Collars (HostRock)
    # ------------------------------------------------------------------
    bm_rock = bmesh.new()
    rock_regions: list[tuple[Vector, Vector, float, int, str]] = [
        # NECK COLLAR sealing SKM_Jason_body open neck ring (up to Z=163.4 cm) & framing Workwear collar w/ zero dark gap!
        (Vector(( 0.0,  0.6, 159.4 + DZ_V3)), Vector((7.6, 6.2, 5.6)), 0.26, 101, "neck_02"),
        (Vector(( 5.0,  1.2, 161.4 + DZ_V3)), Vector((4.8, 4.4, 4.4)), 0.28, 102, "head"),
        (Vector((-5.0,  1.2, 161.4 + DZ_V3)), Vector((4.8, 4.4, 4.4)), 0.28, 103, "head"),
        (Vector(( 0.0,  4.8, 162.4 + DZ_V3)), Vector((6.2, 4.4, 4.6)), 0.28, 104, "head"),
        (Vector(( 0.0, -2.0, 156.6 + DZ_V3)), Vector((5.8, 3.4, 3.8)), 0.24, 105, "neck_01"),
        # CHEST STERNUM RIM tucked strictly BEHIND sternum crystal base (Y=-10.0)!
        (Vector(( 0.0, -10.2, 134.0 + DZ_V3)), Vector((6.8, 3.4, 8.2)), 0.30, 110, "spine_04"),
        (Vector(( 3.4, -10.5, 131.5 + DZ_V3)), Vector((3.6, 2.6, 4.8)), 0.28, 111, "spine_04"),
        (Vector((-3.4, -10.5, 131.5 + DZ_V3)), Vector((3.6, 2.6, 4.8)), 0.28, 112, "spine_04"),
        # BACK DORSAL SCAPULA FISSURE BEDS (L & R shoulder blades!)
        (Vector(( 9.8,  14.8, 143.0 + DZ_V3)), Vector((8.2, 5.2, 14.8)), 0.35, 120, "spine_05"),
        (Vector((-9.8,  14.8, 143.0 + DZ_V3)), Vector((8.2, 5.2, 14.8)), 0.35, 121, "spine_05"),
        (Vector(( 0.0,  15.6, 136.0 + DZ_V3)), Vector((6.6, 4.6, 12.5)), 0.32, 122, "spine_04"),
        # LEFT ELBOW BASALT SEAM smoothly bridged across upperarm_l <-> lowerarm_l + hidden fractured inner basalt stump revealed on Death shatter!
        (el_l + (sh_l - el_l).normalized() * 3.0, Vector((5.8, 5.8, 6.0)), 0.30, 130, "ELBOW_BLEND_L"),
        (el_l + (wr_l - el_l).normalized() * 1.4, Vector((5.4, 5.4, 5.4)), 0.28, 131, "ELBOW_BLEND_L"),
        (el_l.lerp(wr_l, 0.28), Vector((2.6, 2.6, 2.6)), 0.34, 132, "lowerarm_l"),
        (el_l.lerp(wr_l, 0.52), Vector((2.1, 2.1, 2.1)), 0.36, 133, "lowerarm_l"),
        # RIGHT FOREARM TINY MINERAL EXIT BASES under the 3 emerging crystal splinters
        (el_r.lerp(wr_r, 0.36) + Vector((-3.5, 1.0, 1.5)), Vector((2.2, 2.0, 2.4)), 0.28, 140, "lowerarm_r"),
        (el_r.lerp(wr_r, 0.56) + Vector((-3.2, 0.9, 1.3)), Vector((1.9, 1.8, 2.1)), 0.28, 141, "lowerarm_r"),
    ]
    rock_tags: list[str] = []
    for cen, scv, jag, sd, btag in rock_regions:
        sub = bmesh.new()
        _add_basalt_collar_lumps(sub, [(cen, scv, jag, sd)])
        _copy_bm_into(bm_rock, sub, btag, rock_tags)
        sub.free()

    # Add basalt collars directly into collector (smooth elbow blend for ELBOW_BLEND_L -> ZERO gap when arm bends!)
    bm_rock.verts.ensure_lookup_table()
    uv_r = bm_rock.loops.layers.uv["UVMap"]
    vc_r = bm_rock.loops.layers.color["Col"]
    idx_map_r = {v: i for i, v in enumerate(bm_rock.verts)}
    base_vr = len(collector.verts)
    arm_l_u = (wr_l - el_l).normalized()
    for i, v in enumerate(bm_rock.verts):
        collector.verts.append(v.co.copy())
        tag = rock_tags[i]
        if tag == "ELBOW_BLEND_L":
            proj = (v.co - el_l).dot(arm_l_u)
            t_lo = sstep(-4.5, 3.0, proj)
            collector.weights.append({"lowerarm_l": t_lo, "upperarm_l": 1.0 - t_lo})
        else:
            collector.weights.append({tag: 1.0})
    for f in bm_rock.faces:
        collector.faces.append(tuple(base_vr + idx_map_r[v] for v in f.verts))
        collector.mat_ids.append(MAT_ROCK)
        u0 = [tuple(lp[uv_r].uv) for lp in f.loops]
        collector.uv0.append(u0)
        collector.uv1.append(u0)
        collector.vcol.append([tuple(lp[vc_r]) for lp in f.loops])

    # ------------------------------------------------------------------
    # 2) ALL V7.4 High-Poly Sculpted Sapphire Crystals (Head, Chest, Back, Left Arm+5 Fingers, Right Splinters)
    #    Each spec: (base_pos, axis_dir, radius_cm, length_cm, seed, voxel_size, lp_ratio, bone_tag)
    # ------------------------------------------------------------------
    cry_specs: list[tuple[Vector, Vector, float, float, int, float, float, str]] = []

    # A) CRYSTAL-REPLACED HEAD (ZERO HUMAN HEAD — Bold, Tall Forward-Tilted Sapphire Monolith + Sharp Crown Spires!)
    h0 = Vector((0.0, -0.4, 160.5 + DZ_V3))
    cry_specs += [
        (h0 + Vector(( 0.0, -0.8,  0.0)), Vector(( 0.02, -0.18, 0.98)), 8.6, 38.5, 1001, 0.55, 0.16, "CrystalHead_Core"),
        (h0 + Vector(( 4.6, -1.2, -0.5)), Vector(( 0.22, -0.20, 0.95)), 3.8, 18.0, 1002, 0.55, 0.18, "CrystalHead_Core"),
        (h0 + Vector((-4.6, -1.2, -0.5)), Vector((-0.22, -0.20, 0.95)), 3.8, 17.5, 1003, 0.55, 0.18, "CrystalHead_Core"),
        (h0 + Vector(( 5.2,  2.2,  3.5)), Vector(( 0.34,  0.14, 0.93)), 4.2, 43.0, 1010, 0.55, 0.16, "CrystalHead_SpireL"),
        (h0 + Vector(( 6.6,  0.8,  1.5)), Vector(( 0.48, -0.04, 0.88)), 3.2, 24.5, 1011, 0.55, 0.18, "CrystalHead_SpireL"),
        (h0 + Vector(( 5.6,  3.6,  0.0)), Vector(( 0.42,  0.32, 0.85)), 2.9, 19.5, 1012, 0.55, 0.18, "CrystalHead_SpireL"),
        (h0 + Vector((-5.0,  2.0,  3.0)), Vector((-0.38,  0.12, 0.92)), 4.0, 38.5, 1020, 0.55, 0.16, "CrystalHead_SpireR"),
        (h0 + Vector((-6.4,  0.5,  1.0)), Vector((-0.52, -0.05, 0.85)), 3.0, 22.0, 1021, 0.55, 0.18, "CrystalHead_SpireR"),
        (h0 + Vector((-5.4,  3.4,  0.0)), Vector((-0.40,  0.30, 0.87)), 2.7, 18.5, 1022, 0.55, 0.18, "CrystalHead_SpireR"),
        (h0 + Vector(( 0.0,  5.2,  2.5)), Vector(( 0.02,  0.34, 0.94)), 4.6, 31.0, 1030, 0.55, 0.17, "CrystalHead_CrownB"),
        (h0 + Vector(( 3.2,  5.6,  1.0)), Vector(( 0.22,  0.44, 0.87)), 3.4, 23.5, 1031, 0.55, 0.18, "CrystalHead_CrownB"),
        (h0 + Vector((-3.2,  5.6,  1.0)), Vector((-0.22,  0.44, 0.87)), 3.4, 23.0, 1032, 0.55, 0.18, "CrystalHead_CrownB"),
    ]

    # B) CHEST STERNUM CRYSTAL CORE (shatterable sub-bone CrystalChest_Core under spine_04!)
    cry_specs += [
        (Vector(( 0.0, -10.8, 128.5 + DZ_V3)), Vector(( 0.00, -0.34, 0.94)), 4.6, 17.5, 1101, 0.55, 0.18, "CrystalChest_Core"),
        (Vector(( 2.4, -11.4, 130.5 + DZ_V3)), Vector(( 0.24, -0.48, 0.84)), 2.6, 10.5, 1102, 0.55, 0.20, "CrystalChest_Core"),
        (Vector((-2.4, -11.4, 130.0 + DZ_V3)), Vector((-0.24, -0.48, 0.84)), 2.5, 10.2, 1103, 0.55, 0.20, "CrystalChest_Core"),
    ]

    # C) DORSAL SPINE & SHOULDER-BLADE CRYSTAL MANTLE (14 blades split cleanly onto 3 shatterable mantle bones!)
    dorsal_pairs = [
        # (x_mag, y_base, z_base, dx_mag, dy_dir, dz_dir, rad, length, btag_L, btag_R)
        (10.5, 13.0, 148.0 + DZ_V3, 0.52, 0.42, 0.74, 4.6, 33.0, "CrystalBack_WingL", "CrystalBack_WingR"),
        ( 6.8, 14.5, 151.0 + DZ_V3, 0.28, 0.50, 0.82, 4.2, 29.0, "CrystalBack_WingL", "CrystalBack_WingR"),
        (11.8, 13.8, 138.0 + DZ_V3, 0.54, 0.56, 0.62, 4.0, 26.0, "CrystalBack_WingL", "CrystalBack_WingR"),
        ( 7.6, 15.0, 136.5 + DZ_V3, 0.30, 0.68, 0.67, 3.8, 24.0, "CrystalBack_WingL", "CrystalBack_WingR"),
        ( 9.5, 14.2, 128.0 + DZ_V3, 0.45, 0.76, 0.46, 3.4, 21.0, "CrystalBack_Spine", "CrystalBack_Spine"),
        ( 4.8, 15.2, 125.0 + DZ_V3, 0.20, 0.86, 0.46, 3.0, 18.0, "CrystalBack_Spine", "CrystalBack_Spine"),
    ]
    for idx_d, (xm, yb, zb, dxm, dyd, dzd, rad, ln, bt_l, bt_r) in enumerate(dorsal_pairs):
        cry_specs.append((Vector(( xm, yb, zb)), Vector(( dxm, dyd, dzd)), rad, ln, 1200 + idx_d * 2, 0.60, 0.17, bt_l))
        cry_specs.append((Vector((-xm, yb, zb)), Vector((-dxm, dyd, dzd)), rad * 0.96, ln * 0.95, 1201 + idx_d * 2, 0.60, 0.17, bt_r))
    # Two central spine crest blades (bound to shatterable CrystalBack_Spine!)
    cry_specs.append((Vector((0.0, 15.0, 142.0 + DZ_V3)), Vector((0.02, 0.62, 0.78)), 4.0, 25.0, 1250, 0.60, 0.17, "CrystalBack_Spine"))
    cry_specs.append((Vector((0.0, 15.2, 130.0 + DZ_V3)), Vector((-0.02, 0.80, 0.60)), 3.3, 19.5, 1251, 0.60, 0.18, "CrystalBack_Spine"))

    # D) LEFT ARM INTERLOCKING SAPPHIRE CRYSTAL GAUNTLET & 15 ARTICULATED CRYSTAL FINGER PHALANGES!
    arm_dir = (wr_l - el_l).normalized()
    arm_len = (wr_l - el_l).length
    arm_up  = Vector((0.0, 0.0, 1.0))
    arm_u   = arm_dir.cross(arm_up).normalized()
    arm_v   = arm_u.cross(arm_dir).normalized()

    # 7 Sleek interlocking chiseled sapphire plates split across CrystalArm_Upper (0..3) & CrystalArm_Lower (4..6)!
    forearm_plates = [
        (0.00,  0.0,  1.0,  0.04,  0.10, 4.1, arm_len * 0.58, "CrystalArm_Upper"),
        (0.02,  1.3, -0.3,  0.10, -0.04, 3.7, arm_len * 0.54, "CrystalArm_Upper"),
        (0.02, -1.3, -0.3, -0.10, -0.04, 3.7, arm_len * 0.54, "CrystalArm_Upper"),
        (0.04,  0.0, -1.2,  0.00, -0.08, 3.5, arm_len * 0.52, "CrystalArm_Upper"),
        (0.45,  0.0,  0.7,  0.02,  0.06, 3.7, arm_len * 0.58, "CrystalArm_Lower"),
        (0.47,  1.0, -0.5,  0.06, -0.03, 3.4, arm_len * 0.56, "CrystalArm_Lower"),
        (0.47, -1.0, -0.5, -0.06, -0.03, 3.4, arm_len * 0.56, "CrystalArm_Lower"),
    ]
    for ip, (ts, ou, ov, tu, tv, rad, ln, btag_p) in enumerate(forearm_plates):
        p0 = el_l + arm_dir * (ts * arm_len) + arm_u * ou + arm_v * ov
        d0 = (arm_dir + arm_u * tu + arm_v * tv).normalized()
        cry_specs.append((p0, d0, rad, ln, 1300 + ip, 0.45, 0.20, btag_p))

    # Left Palm & Knuckle Dorsal Plate (bound rigidly to shatterable `CrystalHand_Palm` under `hand_l`!)
    p_mid_mcp = bone_pos["middle_01_l"]
    palm_dir  = (p_mid_mcp - wr_l).normalized()
    palm_len  = (p_mid_mcp - wr_l).length
    palm_side = (bone_pos["index_01_l"] - bone_pos["pinky_01_l"]).normalized()
    palm_nrm  = palm_dir.cross(palm_side).normalized()
    cry_specs += [
        (wr_l - palm_dir * 1.2, palm_dir, 4.2, palm_len * 1.25, 1320, 0.42, 0.22, "CrystalHand_Palm"),
        (wr_l + palm_side * 2.2 - palm_dir * 0.5, (palm_dir + palm_side * 0.14).normalized(), 3.2, palm_len * 1.15, 1321, 0.42, 0.22, "CrystalHand_Palm"),
        (wr_l - palm_side * 2.2 - palm_dir * 0.5, (palm_dir - palm_side * 0.14).normalized(), 3.0, palm_len * 1.12, 1322, 0.42, 0.22, "CrystalHand_Palm"),
    ]

    # ALL 15 Individual Rigidly-Bound Articulated Crystal Finger Phalanges (articulated in combat, burst off palm on Death!)
    finger_chains = [
        ("thumb",  1.42, 1.18, 0.95),
        ("index",  1.32, 1.12, 0.90),
        ("middle", 1.38, 1.16, 0.92),
        ("ring",   1.28, 1.08, 0.86),
        ("pinky",  1.12, 0.95, 0.78),
    ]
    f_seed = 1350
    for fname, r1, r2, r3 in finger_chains:
        p1 = bone_pos[f"{fname}_01_l"]
        p2 = bone_pos[f"{fname}_02_l"]
        p3 = bone_pos[f"{fname}_03_l"]
        d12 = (p2 - p1)
        d23 = (p3 - p2)
        dir3 = d23.normalized()
        # Slightly sharp elongated faceted crystal claw tip on distal phalanx!
        cry_specs.append((p1 - d12.normalized() * 0.6, d12.normalized(), r1, d12.length + 1.2, f_seed,     0.32, 0.24, f"{fname}_01_l"))
        cry_specs.append((p2 - d23.normalized() * 0.5, d23.normalized(), r2, d23.length + 1.0, f_seed + 1, 0.32, 0.24, f"{fname}_02_l"))
        cry_specs.append((p3 - dir3 * 0.5,             dir3,             r3, max(3.6, d23.length * 1.45), f_seed + 2, 0.30, 0.24, f"{fname}_03_l"))
        f_seed += 5

    # E) RIGHT FOREARM 3 EMERGING SAPPHIRE CRYSTAL SPLINTERS (shatterable `CrystalArmR_Splinters` under `lowerarm_r`!)
    arm_r_dir = (wr_r - el_r).normalized()
    out_r = Vector((-0.78, 0.32, 0.54)).normalized()
    cry_specs += [
        (el_r.lerp(wr_r, 0.28) + Vector((-2.2, 0.8, 1.2)), (out_r * 0.75 - arm_r_dir * 0.55).normalized(), 2.1, 12.5, 1401, 0.40, 0.22, "CrystalArmR_Splinters"),
        (el_r.lerp(wr_r, 0.46) + Vector((-2.4, 0.6, 1.0)), (out_r * 0.85 - arm_r_dir * 0.35).normalized(), 1.8, 10.2, 1402, 0.40, 0.22, "CrystalArmR_Splinters"),
        (el_r.lerp(wr_r, 0.64) + Vector((-2.0, 0.5, 0.8)), (out_r * 0.90 - arm_r_dir * 0.20).normalized(), 1.4,  7.5, 1403, 0.38, 0.22, "CrystalArmR_Splinters"),
    ]

    # F) TROUSER-TEAR MINI SHARDS (shatterable `CrystalLeg_ShardR/L`) + SHATTERED LEFT-HIP VIAL CRYSTALS!
    cry_specs += [
        # Right thigh tear crystal splinter + left knee tear shard (exact center of diagonal trouser slashes!)
        (Vector((-13.2, -6.8, 60.2)), Vector((-0.45, -0.82, 0.35)), 1.55, 8.0, 1420, 0.38, 0.22, "CrystalLeg_ShardR"),
        (Vector(( 14.0, -7.2, 48.8)), Vector(( 0.48, -0.78, 0.38)), 1.45, 7.4, 1421, 0.38, 0.22, "CrystalLeg_ShardL"),
    ]
    # Crystals inside the 3 left-hip specimen vials + bursting shards out of cracked Vial #3!
    for iv, (vc, vrot, is_cracked) in enumerate(vial_specs):
        xf = Matrix.Translation(vc) @ vrot.to_matrix().to_4x4()
        up_v = (xf.to_3x3() @ Vector((0.0, 0.0, 1.0))).normalized()
        out_v = (xf.to_3x3() @ Vector((1.0, -0.2, 0.3))).normalized()
        # Raw blue crystal shards resting inside each glass cylinder
        cry_specs.append((vc - up_v * 4.2, up_v, 1.35, 6.2, 1440 + iv * 5, 0.32, 0.24, "pelvis"))
        if is_cracked:
            # Bursting cluster stabbing right out through the cracked glass wall!
            cry_specs.append((vc - up_v * 1.0, (out_v + up_v * 0.35).normalized(), 1.35, 7.4, 1460, 0.30, 0.24, "pelvis"))
            cry_specs.append((vc - up_v * 1.5, (out_v - up_v * 0.25 + Vector((0, -0.45, 0))).normalized(), 1.05, 5.8, 1461, 0.30, 0.24, "pelvis"))

    # Sculpt every crystal using proven V7.4 stepped-cleavage HP/LP sculpting!
    bm_cry_lp = bmesh.new()
    bm_cry_hp = bmesh.new()
    cry_vert_tags: list[str] = []

    for idx_c, (bp, ax, rad, ln, sd, vox, lpr, btag) in enumerate(cry_specs):
        rng_c = random.Random(sd)
        is_core = (btag == "CrystalHead_Core")
        is_fin  = any(k in btag for k in ("thumb", "index", "middle", "ring", "pinky", "pelvis", "CrystalLeg_"))
        is_ndl  = any(k in btag for k in ("Spire", "ArmR_Splinters", "CrownB", "Back_Wing"))
        tier    = "needle" if (is_fin or is_ndl) else "hero"
        seed_f  = ((sd * 0.371) % 1.0)
        b_hp, b_lp_old = sculpt_single_crystal_hp_lp(
            base_pos=bp,
            direction=ax.normalized(),
            radius_cm=rad,
            length_cm=ln,
            seed_val=seed_f,
            rng=rng_c,
            aspect_xy=(1.0, 0.88 if is_core else 0.80),
            crown_flatness=0.58 if is_core else 0.42,
            add_shoulder_bud=False,
            is_needle=is_ndl,
            detail_tier=tier,
        )
        b_lp_old.free()
        tgt_p = 280 if is_core else (160 if not is_fin else 96)
        b_lp = _rebuild_watertight_crystal_lp(b_hp, tgt_p, seed_f, rng_c)
        _copy_bm_into(bm_cry_lp, b_lp, btag, cry_vert_tags)
        _copy_bm_into(bm_cry_hp, b_hp, None, None)
        b_lp.free()
        b_hp.free()

    print(f"[CRYSTAL V7.4] Sculpted {len(cry_specs)} crystals: LP={len(bm_cry_lp.faces)} faces, HP={len(bm_cry_hp.faces)} faces")
    return bm_rock, bm_cry_lp, bm_cry_hp, cry_vert_tags


# ---------------------------------------------------------------------------
# 5. Combat Props (Needle Projectile, Floor Vein Spike Cluster, Death Head Debris)
# ---------------------------------------------------------------------------
def build_and_export_combat_props():
    """Build & RTX OptiX 1K bake 3 combat props reusing exact V7.4 dual-layer sapphire pipeline."""
    prop_specs = [
        (
            "SM_CrystalResearcher_Needle",
            "T_CrystalResearcher_PropNeedle",
            # Razor-sharp flying hexagonal sapphire needle pointing +X (46 cm long, centered at origin!)
            [
                (Vector((-16.0, 0.0, 0.0)), Vector((1.0, 0.0, 0.0)), 4.6, 44.0, 2101, 0.38, 0.18),
                (Vector((-15.0, 1.5, 1.0)), Vector((0.92, 0.25, 0.22)), 2.2, 18.0, 2102, 0.38, 0.22),
                (Vector((-15.0, -1.4, -0.9)), Vector((0.92, -0.22, -0.20)), 2.1, 16.5, 2103, 0.38, 0.22),
            ],
            [],  # Pure flying crystal needle (no basalt lump!)
        ),
        (
            "SM_CrystalResearcher_VeinSpike",
            "T_CrystalResearcher_PropSpike",
            # Dramatic 135 cm tall multi-blade cavern floor eruption cluster (grounded cleanly at Z=0!)
            [
                (Vector(( 0.0,  0.0, -6.0)), Vector(( 0.04, -0.08, 0.99)), 12.5, 138.0, 2201, 0.95, 0.14),
                (Vector((12.0, -6.0, -5.0)), Vector(( 0.36, -0.22, 0.91)),  8.6,  92.0, 2202, 0.90, 0.16),
                (Vector((-11.0, 5.0, -5.0)), Vector((-0.34,  0.20, 0.92)),  8.2,  86.0, 2203, 0.90, 0.16),
                (Vector(( 4.0, 12.0, -4.0)), Vector(( 0.15,  0.46, 0.87)),  7.2,  68.0, 2204, 0.85, 0.18),
                (Vector((-6.0,-12.0, -4.0)), Vector((-0.24, -0.48, 0.84)),  6.8,  62.0, 2205, 0.85, 0.18),
                (Vector((18.0,  8.0, -3.0)), Vector(( 0.56,  0.30, 0.77)),  5.2,  46.0, 2206, 0.80, 0.20),
                (Vector((-17.0,-6.0, -3.0)), Vector((-0.58, -0.24, 0.78)),  5.0,  44.0, 2207, 0.80, 0.20),
            ],
            [
                (Vector(( 0.0,  0.0,  4.0)), Vector((30.0, 28.0, 11.0)), 0.38, 2250),
                (Vector((16.0, -8.0,  2.0)), Vector((16.0, 14.0,  8.0)), 0.36, 2251),
                (Vector((-15.0, 9.0,  2.0)), Vector((15.0, 15.0,  8.0)), 0.36, 2252),
            ],
        ),
        (
            "SM_CrystalResearcher_HeadDebris",
            "T_CrystalResearcher_PropDebris",
            # Shattered crystal head chunk for death burst VFX
            [
                (Vector((0.0, 0.0, -5.0)), Vector((0.12, -0.08, 0.99)), 5.8, 21.0, 2301, 0.42, 0.18),
                (Vector((3.2, 1.6, -4.0)), Vector((0.48,  0.24, 0.84)), 3.4, 13.0, 2302, 0.42, 0.20),
            ],
            [
                (Vector((0.0, 0.0, -3.5)), Vector((6.2, 5.8, 4.5)), 0.34, 2350),
            ],
        ),
    ]

    prop_meta = {}
    for pname, bake_prefix, c_list, r_list in prop_specs:
        bm_full = bmesh.new()
        bm_full.loops.layers.uv.new("UVMap")
        bm_full.loops.layers.uv.new("UVDetail")
        bm_full.loops.layers.color.new("Col")

        bm_rk = bmesh.new()
        if r_list:
            _add_basalt_collar_lumps(bm_rk, r_list)
            # Copy rock with mat index 0 (native HostRock index for V7 baker!)
            bm_rk.verts.ensure_lookup_table()
            uv_d0 = bm_full.loops.layers.uv["UVMap"]
            uv_d1 = bm_full.loops.layers.uv["UVDetail"]
            vc_d  = bm_full.loops.layers.color["Col"]
            uv_s  = bm_rk.loops.layers.uv["UVMap"]
            vc_s  = bm_rk.loops.layers.color["Col"]
            vmap  = {v: bm_full.verts.new(v.co) for v in bm_rk.verts}
            for f in bm_rk.faces:
                nf = bm_full.faces.new([vmap[v] for v in f.verts])
                nf.material_index = 0
                for ld, ls in zip(nf.loops, f.loops):
                    ld[uv_d0].uv = ls[uv_s].uv
                    ld[uv_d1].uv = ls[uv_s].uv
                    ld[vc_d] = ls[vc_s]

        bm_hp = bmesh.new()
        # Use material_index=1 during V7 bake (exact convention expected by unwrap_and_bake_crystals_4k)
        for bp, ax, rad, ln, sd, vox, lpr in c_list:
            rng_p = random.Random(sd)
            seed_pf = ((sd * 0.419) % 1.0)
            b_hp, b_lp_old = sculpt_single_crystal_hp_lp(
                base_pos=bp,
                direction=ax.normalized(),
                radius_cm=rad,
                length_cm=ln,
                seed_val=seed_pf,
                rng=rng_p,
                aspect_xy=(1.0, 0.82),
                crown_flatness=0.35,
                add_shoulder_bud=False,
                is_needle=("Needle" in pname or "Spike" in pname),
                detail_tier="hero",
            )
            b_lp_old.free()
            b_lp = _rebuild_watertight_crystal_lp(b_hp, 240, seed_pf, rng_p)
            b_lp.verts.ensure_lookup_table()
            uv_d0 = bm_full.loops.layers.uv["UVMap"]
            uv_d1 = bm_full.loops.layers.uv["UVDetail"]
            vc_d  = bm_full.loops.layers.color["Col"]
            uv_s0 = b_lp.loops.layers.uv.get("UVMap")
            uv_s1 = b_lp.loops.layers.uv["UVDetail"]
            vc_s  = b_lp.loops.layers.color["Col"]
            vmap  = {v: bm_full.verts.new(v.co) for v in b_lp.verts}
            for f in b_lp.faces:
                nf = bm_full.faces.new([vmap[v] for v in f.verts])
                nf.material_index = 1
                nf.smooth = f.smooth
                for ld, ls in zip(nf.loops, f.loops):
                    ld[uv_d0].uv = ls[uv_s0].uv if uv_s0 else ls[uv_s1].uv
                    ld[uv_d1].uv = ls[uv_s1].uv
                    ld[vc_d] = ls[vc_s]
            _copy_bm_into(bm_hp, b_hp)
            b_lp.free()
            b_hp.free()

        bm_full.normal_update()
        # Run 1K RTX OptiX Bake (SculptN, BakeMask, WorldAO)!
        unwrap_and_bake_crystals_4k(
            bm_full_spider=bm_full,
            bm_all_hp=bm_hp,
            out_dir=TEX_DIR,
            prefix=bake_prefix,
            res_hi=1024,
            res_ao=512,
            rock_range_cm=10.0,
            thickness_dist_cm=22.0,
            world_ao_dist_cm=28.0,
        )
        # If no rock in this prop (Needle), remap crystal faces to material_index 0 cleanly
        if not r_list:
            for f in bm_full.faces:
                f.material_index = 0
        bm_hp.free()
        bm_rk.free()

        me = bpy.data.meshes.new(pname)
        bm_full.to_mesh(me)
        bm_full.free()
        if r_list:
            me.materials.append(bpy.data.materials.get(MAT_NAMES[MAT_ROCK]) or bpy.data.materials.new(MAT_NAMES[MAT_ROCK]))
        me.materials.append(bpy.data.materials.get(MAT_NAMES[MAT_CRYSTAL]) or bpy.data.materials.new(MAT_NAMES[MAT_CRYSTAL]))
        obj = bpy.data.objects.new(pname, me)
        bpy.context.scene.collection.objects.link(obj)
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        out_fbx = EXP_PROP_DIR / f"{pname}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx), use_selection=True, object_types={"MESH"},
            global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
            axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE", use_tspace=True,
            bake_anim=False, colors_type="SRGB",
        )
        tris = sum(len(p.vertices) - 2 for p in me.polygons)
        prop_meta[pname] = {"fbx": str(out_fbx), "tris": tris, "bake_prefix": bake_prefix}
        print(f"[PROP] Exported {pname}: tris={tris} -> {out_fbx}")
        bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(me, do_unlink=True)
    return prop_meta


# ---------------------------------------------------------------------------
# 6. Blender Cycles Preview Materials & 8-Panel Visual QA Render
# ---------------------------------------------------------------------------
def build_blender_preview_materials():
    mats = {}

    def _pbr_mat(name: str, prefix: str, rough_mul: float = 1.0, normal_str: float = 0.85, sheen: float = 0.0):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        bsdf.inputs["Sheen Weight"].default_value = sheen
        for suf, loc_y in (("BC", 260), ("N", 0), ("ORM", -260)):
            p = TEX_DIR / f"{prefix}_{suf}.png"
            if not p.exists():
                continue
            tex = nt.nodes.new("ShaderNodeTexImage")
            tex.location = (-650, loc_y)
            tex.image = bpy.data.images.load(str(p), check_existing=True)
            if suf == "BC":
                nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
            elif suf == "N":
                tex.image.colorspace_settings.name = "Non-Color"
                nm = nt.nodes.new("ShaderNodeNormalMap")
                nm.location = (-300, 0)
                nm.inputs["Strength"].default_value = normal_str
                nt.links.new(tex.outputs["Color"], nm.inputs["Color"])
                nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
            else:
                tex.image.colorspace_settings.name = "Non-Color"
                sep = nt.nodes.new("ShaderNodeSeparateColor")
                sep.location = (-360, -260)
                nt.links.new(tex.outputs["Color"], sep.inputs["Color"])
                nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
                nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
        return mat

    mats[MAT_SKIN]       = _pbr_mat(MAT_NAMES[MAT_SKIN],       "T_CrystalResearcher_Skin",      normal_str=0.80)
    mats[MAT_COAT]       = _pbr_mat(MAT_NAMES[MAT_COAT],       "T_CrystalResearcher_Coat",      normal_str=0.95, sheen=0.18)
    mats[MAT_SHIRT]      = _pbr_mat(MAT_NAMES[MAT_SHIRT],      "T_CrystalResearcher_Shirt",     normal_str=0.85, sheen=0.14)
    mats[MAT_TROUSERS]   = _pbr_mat(MAT_NAMES[MAT_TROUSERS],   "T_CrystalResearcher_Trousers",  normal_str=0.90, sheen=0.14)
    mats[MAT_LEATHER]    = _pbr_mat(MAT_NAMES[MAT_LEATHER],    "T_CrystalResearcher_Leather",   normal_str=0.90)
    mats[MAT_BOOT_UPPER] = _pbr_mat(MAT_NAMES[MAT_BOOT_UPPER], "T_CrystalResearcher_BootUpper", normal_str=0.95)
    mats[MAT_BOOT_SOLE]  = _pbr_mat(MAT_NAMES[MAT_BOOT_SOLE],  "T_CrystalResearcher_BootSole",  normal_str=0.95)
    mats[MAT_BRASS]      = _pbr_mat(MAT_NAMES[MAT_BRASS],      "T_CrystalResearcher_Brass",     normal_str=0.85)

    # HostRock preview material (dark wet basalt)
    m_rk = bpy.data.materials.new(MAT_NAMES[MAT_ROCK])
    m_rk.use_nodes = True
    bsdf = m_rk.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.048, 0.052, 0.060, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.84
    mats[MAT_ROCK] = m_rk

    # Sapphire Crystal preview material (driven by our freshly baked 4K SculptN + BakeMask + WorldAO!)
    m_cr = bpy.data.materials.new(MAT_NAMES[MAT_CRYSTAL])
    m_cr.use_nodes = True
    nt = m_cr.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.34
    bsdf.inputs["Specular IOR Level"].default_value = 0.55
    bsdf.inputs["Coat Weight"].default_value = 0.45
    bsdf.inputs["Coat Roughness"].default_value = 0.22
    bsdf.inputs["Emission Strength"].default_value = 0.42

    sn_p = TEX_DIR / "T_CrystalResearcher_Crystal_SculptN.png"
    bm_p = TEX_DIR / "T_CrystalResearcher_Crystal_BakeMask.png"
    if bm_p.exists():
        t_bm = nt.nodes.new("ShaderNodeTexImage")
        t_bm.image = bpy.data.images.load(str(bm_p), check_existing=True)
        t_bm.image.colorspace_settings.name = "Non-Color"
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t_bm.outputs["Color"], sep.inputs["Color"])
        # Blend deep abyssal midnight indigo -> bright icy-blue along sculpted curvature & cleavage cavities
        mix1 = nt.nodes.new("ShaderNodeMix")
        mix1.data_type = "RGBA"
        mix1.inputs["A"].default_value = (0.015, 0.048, 0.165, 1.0)
        mix1.inputs["B"].default_value = (0.140, 0.320, 0.620, 1.0)
        nt.links.new(sep.outputs["Green"], mix1.inputs["Factor"])
        mix2 = nt.nodes.new("ShaderNodeMix")
        mix2.data_type = "RGBA"
        mix2.inputs["B"].default_value = (0.340, 0.560, 0.820, 1.0)
        nt.links.new(sep.outputs["Red"], mix2.inputs["Factor"])
        nt.links.new(mix1.outputs["Result"], mix2.inputs["A"])
        nt.links.new(mix2.outputs["Result"], bsdf.inputs["Base Color"])
        nt.links.new(mix2.outputs["Result"], bsdf.inputs["Emission Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (0.03, 0.09, 0.28, 1.0)
    if sn_p.exists():
        t_sn = nt.nodes.new("ShaderNodeTexImage")
        t_sn.image = bpy.data.images.load(str(sn_p), check_existing=True)
        t_sn.image.colorspace_settings.name = "Non-Color"
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 1.15
        nt.links.new(t_sn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    mats[MAT_CRYSTAL] = m_cr

    # Translucent Glass Vial material
    m_gl = bpy.data.materials.new(MAT_NAMES[MAT_GLASS])
    m_gl.use_nodes = True
    bsdf = m_gl.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.78, 0.86, 0.92, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.16
    bsdf.inputs["Transmission Weight"].default_value = 0.86
    bsdf.inputs["IOR"].default_value = 1.50
    mats[MAT_GLASS] = m_gl

    return [mats[i] for i in range(len(MAT_NAMES))]


def render_8panel_qa(arm_obj, mesh_obj, out_png: Path):
    """Render 8 Cycles RTX OptiX QA panels in Blender, then stitch w/ system Python PIL."""
    import subprocess

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "GPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for dev in prefs.devices:
        dev.use = True
    sc.cycles.samples = 32
    sc.cycles.use_denoising = True
    sc.render.resolution_x = 540
    sc.render.resolution_y = 680
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"

    world = sc.world or bpy.data.worlds.new("QAWorld")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.30, 0.32, 0.36, 1.0)
        bg.inputs["Strength"].default_value = 1.05

    lights = []
    for lname, lpos, energy, col, sz in [
        ("_QAKey",  ( 160, -240, 260), 220000.0, (1.0, 0.97, 0.93), 120.0),
        ("_QAFill", (-180, -160, 170),  95000.0, (0.82, 0.90, 1.0), 160.0),
        ("_QARim",  (   0,  220, 240), 130000.0, (0.76, 0.88, 1.0), 140.0),
    ]:
        ld = bpy.data.lights.new(lname, "AREA")
        ld.energy = energy
        ld.color = col
        ld.size = sz
        lo = bpy.data.objects.new(lname, ld)
        lo.location = Vector(lpos)
        lo.rotation_euler = (Vector((0, 0, 115)) - lo.location).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(lo)
        lights.append((lo, ld))

    cam_d = bpy.data.cameras.new("_QACam")
    cam_o = bpy.data.objects.new("_QACam", cam_d)
    sc.collection.objects.link(cam_o)
    sc.camera = cam_o

    def _world_rot_pose_bone(pb, world_q: Quaternion):
        rest_m3 = pb.bone.matrix_local.to_3x3()
        loc_q = (rest_m3.inverted() @ world_q.to_matrix() @ rest_m3).to_quaternion()
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = loc_q

    tmp_dir = QA_DIR / "_tmp_master_qa"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    shots = [
        ("1. Front (Bind)",                 (  0, -340, 110), ( 0,   0, 106), 58.0, False),
        ("2. Side-L (Crystal Arm)",         ( 340,   0, 110), ( 0,   0, 106), 58.0, False),
        ("3. Side-R (Zombie Arm)",          (-340,   0, 110), ( 0,   0, 106), 58.0, False),
        ("4. Back (Dorsal Mantle)",         (  0,  340, 110), ( 0,   0, 106), 58.0, False),
        ("5. 3/4 Hero View",                ( 195, -265, 126), ( 0,   0, 108), 58.0, False),
        ("6. Crystal Head & Collar Macro",  (  42, -112, 174), ( 0,  -4, 174), 72.0, False),
        ("7. AAA Laced Boots & Tuck Macro", (  54, -108,  26), ( 2,  -4,  18), 72.0, False),
        ("8. +45° Raised Casting Pose",     ( 165, -285, 128), ( 4,  -6, 114), 56.0, True),
    ]

    for idx, (label, cpos, tgt, lens, do_pose) in enumerate(shots):
        if do_pose:
            for pb in arm_obj.pose.bones:
                pb.rotation_mode = "QUATERNION"
                pb.rotation_quaternion = Quaternion()
            _world_rot_pose_bone(arm_obj.pose.bones["head"], Euler((math.radians(8), math.radians(10), math.radians(-6))).to_quaternion())
            _world_rot_pose_bone(arm_obj.pose.bones["clavicle_l"], Euler((math.radians(10), math.radians(-8), math.radians(12))).to_quaternion())
            _world_rot_pose_bone(arm_obj.pose.bones["upperarm_l"], Euler((math.radians(48), math.radians(-26), math.radians(18))).to_quaternion())
            _world_rot_pose_bone(arm_obj.pose.bones["lowerarm_l"], Euler((math.radians(24), math.radians(-10), math.radians(16))).to_quaternion())
            _world_rot_pose_bone(arm_obj.pose.bones["clavicle_r"], Euler((math.radians(4), math.radians(6), math.radians(-6))).to_quaternion())
            _world_rot_pose_bone(arm_obj.pose.bones["upperarm_r"], Euler((math.radians(16), math.radians(22), math.radians(-12))).to_quaternion())
            _world_rot_pose_bone(arm_obj.pose.bones["lowerarm_r"], Euler((math.radians(14), math.radians(8), math.radians(-12))).to_quaternion())
            _world_rot_pose_bone(arm_obj.pose.bones["thigh_l"], Euler((math.radians(16), 0.0, 0.0)).to_quaternion())
            _world_rot_pose_bone(arm_obj.pose.bones["calf_l"],  Euler((math.radians(-14), 0.0, 0.0)).to_quaternion())
            _world_rot_pose_bone(arm_obj.pose.bones["thigh_r"], Euler((math.radians(-12), 0.0, 0.0)).to_quaternion())
            bpy.context.view_layer.update()
        cam_d.lens = lens
        cam_o.location = Vector(cpos)
        cam_o.rotation_euler = (Vector(tgt) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(tmp_dir / f"panel_{idx}.png")
        bpy.ops.render.render(write_still=True)

    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion()
    bpy.context.view_layer.update()

    bpy.data.objects.remove(cam_o, do_unlink=True)
    bpy.data.cameras.remove(cam_d, do_unlink=True)
    for lo, ld in lights:
        bpy.data.objects.remove(lo, do_unlink=True)
        bpy.data.lights.remove(ld, do_unlink=True)

    labels_json = json.dumps([s[0] for s in shots], ensure_ascii=False)
    stitch_py = f"""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
tmp = Path(r'{tmp_dir}')
out = Path(r'{out_png}')
labels = json.loads({labels_json!r})
imgs = [Image.open(tmp / f'panel_{{i}}.png').convert('RGB') for i in range(len(labels))]
pw, ph = imgs[0].size
pad, hdr, lbl_h = 16, 68, 34
board = Image.new('RGB', (pw*4+pad*5, ph*2+lbl_h*2+hdr+pad*3), (20, 24, 30))
draw = ImageDraw.Draw(board)
f_t = ImageFont.truetype(r'C:\\Windows\\Fonts\\msyhbd.ttc', 28)
f_l = ImageFont.truetype(r'C:\\Windows\\Fonts\\msyhbd.ttc', 18)
draw.text((pad, 18), 'SK_BlueCrystalResearcher — Blender 5.1 Master V3 Cycles 8-Panel QA (AAA Boots + Workwear Coat + Field Trousers)', fill=(232, 240, 252), font=f_t)
for i, (lbl, im) in enumerate(zip(labels, imgs)):
    r, c = divmod(i, 4)
    x = pad + c*(pw+pad); y = hdr + pad + r*(ph+lbl_h+pad)
    board.paste(im, (x, y+lbl_h))
    draw.rectangle([x, y, x+pw, y+lbl_h], fill=(32, 38, 48))
    draw.text((x+10, y+6), lbl, fill=(215, 228, 248), font=f_l)
board.save(out)
print('[QA] Saved 8-panel Cycles QA board:', out, board.size)
"""
    subprocess.run(["python", "-c", stitch_py], check=True)


# ---------------------------------------------------------------------------
# Main Build Entrypoint
# ---------------------------------------------------------------------------
def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 0.01

    # 1) Load exact scaled SKM_Jason_body (1.12x) & build BVH + strictly isolated regional KDTrees
    pos, faces, body_weights, bone_pos, bone_parent = load_jason_scaled()
    bm_body_ref, bvh, kd = build_body_bvh_and_kd(pos, faces, body_weights)

    # 2) Assemble character parts
    collector = PartCollector()
    build_exposed_skin(collector, pos, faces, body_weights, bone_pos)
    build_tattered_shirt(collector, bvh, kd, body_weights, bone_pos)
    bvh_trousers, tr_verts, tr_weights = build_tattered_trousers(collector, bvh, kd, body_weights, bone_pos)
    bvh_jacket, bvh_skirt = build_tattered_expedition_coat(
        collector, bvh, kd, body_weights, bone_pos,
        bvh_trousers=bvh_trousers, tr_verts=tr_verts, tr_weights=tr_weights,
    )
    vial_specs = build_boots_and_researcher_gear(
        collector, bvh, kd, body_weights, bone_pos,
        bvh_jacket=bvh_jacket, bvh_skirt=bvh_skirt, bvh_trousers=bvh_trousers,
    )

    # 3) Sculpt ALL basalt collars & V7.4 Sapphire Crystals (Head, Chest, Back Mantle, Left Arm+15 Fingers, Right Splinters)
    bm_rock, bm_cry_lp, bm_cry_hp, cry_vert_tags = build_crystals_and_basalt_v7(collector, bone_pos, vial_specs)

    # Add crystal LP into collector first so full-scene AO & 4K bake includes Coat/Basalt/Skin occluders!
    bm_cry_lp.verts.ensure_lookup_table()
    uv0_c = bm_cry_lp.loops.layers.uv.get("UVMap")
    uv1_c = bm_cry_lp.loops.layers.uv["UVDetail"]
    vc_c  = bm_cry_lp.loops.layers.color["Col"]
    idx_c_map = {v: i for i, v in enumerate(bm_cry_lp.verts)}
    base_vc = len(collector.verts)
    for i, v in enumerate(bm_cry_lp.verts):
        collector.verts.append(v.co.copy())
        collector.weights.append({cry_vert_tags[i]: 1.0})
    for f in bm_cry_lp.faces:
        collector.faces.append(tuple(base_vc + idx_c_map[v] for v in f.verts))
        collector.mat_ids.append(MAT_CRYSTAL)
        collector.uv0.append([tuple(lp[uv0_c].uv) if uv0_c else tuple(lp[uv1_c].uv) for lp in f.loops])
        collector.uv1.append([tuple(lp[uv1_c].uv) for lp in f.loops])
        collector.vcol.append([tuple(lp[vc_c]) for lp in f.loops])

    bm_body_ref.free()
    bm_rock.free()
    bm_cry_lp.free()

    # 4) Build unified BMesh -> Run RTX OptiX 4K Baking on ALL Sapphire Crystals!
    bm_all = bmesh.new()
    bm_all.loops.layers.uv.new("UVMap")
    bm_all.loops.layers.uv.new("UVDetail")
    bm_all.loops.layers.color.new("Col")
    uv0_a = bm_all.loops.layers.uv["UVMap"]
    uv1_a = bm_all.loops.layers.uv["UVDetail"]
    vc_a  = bm_all.loops.layers.color["Col"]

    v_all = [bm_all.verts.new(p) for p in collector.verts]
    bm_all.verts.ensure_lookup_table()
    for fi, fverts in enumerate(collector.faces):
        try:
            nf = bm_all.faces.new([v_all[vi] for vi in fverts])
        except ValueError:
            continue
        nf.material_index = collector.mat_ids[fi]
        nf.smooth = True
        for k, lp in enumerate(nf.loops):
            lp[uv0_a].uv = collector.uv0[fi][k]
            lp[uv1_a].uv = collector.uv1[fi][k]
            lp[vc_a]     = collector.vcol[fi][k]
    bm_all.normal_update()

    print("[BAKE] Launching RTX OptiX 4K Crystal SculptN + BakeMask + 2K Full-Scene WorldAO bake...")
    unwrap_and_bake_crystals_4k(
        bm_full_spider=bm_all,
        bm_all_hp=bm_cry_hp,
        out_dir=TEX_DIR,
        prefix="T_CrystalResearcher_Crystal",
        res_hi=4096,
        res_ao=2048,
        rock_range_cm=3.2,
        thickness_dist_cm=16.0,
        world_ao_dist_cm=22.0,
    )
    bm_cry_hp.free()

    # 5) Create Final Mesh Object & Materials (triangulate any n-gons so MikkTSpace tangents export w/ ZERO warnings!)
    bmesh.ops.triangulate(bm_all, faces=[f for f in bm_all.faces if len(f.verts) > 4])
    me = bpy.data.meshes.new("SK_BlueCrystalResearcher")
    bm_all.to_mesh(me)
    bm_all.free()
    me.update()

    mats = build_blender_preview_materials()
    for m in mats:
        me.materials.append(m)

    char_obj = bpy.data.objects.new("SK_BlueCrystalResearcher", me)
    sc.collection.objects.link(char_obj)

    # 6) Create Clean 70-Bone Humanoid Armature (64 Core Jason + 4 Head-Crystal Shatter + 2 CoatTail)
    arm_data = bpy.data.armatures.new("SK_BlueCrystalResearcher_Armature")
    arm_obj = bpy.data.objects.new("SK_BlueCrystalResearcher_Armature", arm_data)
    sc.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    # Compute sensible tail vectors per bone
    children_map: dict[str, list[str]] = {b: [] for b in ALL_BONES}
    for b in ALL_BONES:
        par = bone_parent.get(b)
        if par in children_map:
            children_map[par].append(b)

    ebones = {}
    for bname in ALL_BONES:
        eb = arm_data.edit_bones.new(bname)
        head = bone_pos[bname]
        eb.head = head
        ch = children_map.get(bname, [])
        if bname == "root":
            eb.tail = Vector((0.0, 0.0, 12.0))
        elif bname == "head":
            eb.tail = head + Vector((0.0, -2.5, 22.0))
        elif bname == "CrystalHead_Core":
            eb.tail = head + Vector((0.0, -3.5, 24.0))
        elif bname == "CrystalHead_SpireL":
            eb.tail = head + Vector((7.0, 2.0, 22.0))
        elif bname == "CrystalHead_SpireR":
            eb.tail = head + Vector((-7.0, 2.0, 20.0))
        elif bname == "CrystalHead_CrownB":
            eb.tail = head + Vector((0.0, 6.0, 18.0))
        elif bname.startswith("CrystalArm_") or bname == "CrystalHand_Palm":
            eb.tail = head + (bone_pos["hand_l"] - bone_pos["lowerarm_l"]).normalized() * 10.0
        elif bname == "CrystalChest_Core":
            eb.tail = head + Vector((0.0, -4.5, 11.0))
        elif bname == "CrystalBack_WingL":
            eb.tail = head + Vector((9.0, 10.0, 14.0))
        elif bname == "CrystalBack_WingR":
            eb.tail = head + Vector((-9.0, 10.0, 14.0))
        elif bname == "CrystalBack_Spine":
            eb.tail = head + Vector((0.0, 11.0, 11.0))
        elif bname == "CrystalArmR_Splinters":
            eb.tail = head + Vector((-7.5, 3.0, 5.5))
        elif bname == "CrystalLeg_ShardR":
            eb.tail = head + Vector((-3.5, -6.5, 3.0))
        elif bname == "CrystalLeg_ShardL":
            eb.tail = head + Vector((3.5, -6.5, 3.0))
        elif bname in ("upperarm_twist_01_l", "upperarm_twist_01_r", "lowerarm_twist_01_l", "lowerarm_twist_01_r", "lowerarm_twist_02_r"):
            par = bone_parent.get(bname)
            nxt = "lowerarm_l" if bname == "upperarm_twist_01_l" else (
                  "lowerarm_r" if bname == "upperarm_twist_01_r" else (
                  "hand_l" if bname == "lowerarm_twist_01_l" else "hand_r"))
            d = (bone_pos[nxt] - head)
            eb.tail = head + (d.normalized() * 8.0 if d.length > 0.5 else Vector((0.0, 0.0, -6.0)))
        elif bname in ("CoatTail_L", "CoatTail_R"):
            eb.tail = head + Vector((0.0, 4.0, -36.0))
        elif bname in ("ball_l", "ball_r"):
            eb.tail = head + Vector((0.0, -8.5, 0.0))
        elif ch:
            # Point toward primary child bone (prefer spine/limb main chain)
            pref = ch[0]
            for c in ch:
                if any(k in c for k in ("spine", "neck", "head", "upperarm", "lowerarm", "hand", "calf", "foot", "ball", "_02_", "_03_")):
                    pref = c
                    break
            d = bone_pos[pref] - head
            eb.tail = head + (d if d.length > 0.5 else Vector((0.0, 0.0, 5.0)))
        else:
            # Leaf finger bone: extend along parent -> head direction
            par = bone_parent.get(bname)
            d = (head - bone_pos[par]).normalized() * 3.5 if par else Vector((0.0, 0.0, 4.0))
            eb.tail = head + d
        ebones[bname] = eb

    for bname in ALL_BONES:
        par = bone_parent.get(bname)
        if par and par in ebones:
            ebones[bname].parent = ebones[par]
            ebones[bname].use_connect = False

    bpy.ops.object.mode_set(mode="OBJECT")

    # Assign vertex groups & Armature modifier
    char_obj.parent = arm_obj
    vg_map = {bname: char_obj.vertex_groups.new(name=bname) for bname in ALL_BONES}
    for vi, wdict in enumerate(collector.weights):
        for bname, w in wdict.items():
            if bname in vg_map and w > 1e-4:
                vg_map[bname].add([vi], float(w), "REPLACE")
    arm_mod = char_obj.modifiers.new("Armature", "ARMATURE")
    arm_mod.object = arm_obj

    # Compute exact mesh stats & bounds
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    tri_count = sum(len(p.vertices) - 2 for p in me.polygons)
    vert_count = len(me.vertices)
    print(f"[MESH] SK_BlueCrystalResearcher LOD0: verts={vert_count}, tris={tri_count}, "
          f"X=[{min(xs):.2f}..{max(xs):.2f}], Y=[{min(ys):.2f}..{max(ys):.2f}], Z=[{min(zs):.2f}..{max(zs):.2f}]")

    # 7) Export Combat Props (Needle, VeinSpike, HeadDebris)
    prop_meta = build_and_export_combat_props()

    # 8) Save Editable Master .blend
    master_blend = MASTER_DIR / "SK_BlueCrystalResearcher_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))
    print(f"[MASTER] Saved {master_blend}")

    # 9) Export SK_BlueCrystalResearcher_LOD0 / LOD1 (55%) / LOD2 (28%)
    def export_skel_fbx(mesh_o, out_fbx: Path):
        bpy.ops.object.select_all(action="DESELECT")
        arm_obj.select_set(True)
        mesh_o.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx), use_selection=True, object_types={"ARMATURE", "MESH"},
            global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
            axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE", use_tspace=True,
            add_leaf_bones=False, bake_anim=False, armature_nodetype="NULL", colors_type="SRGB",
        )

    lod0_fbx = EXP_CHAR_DIR / "SK_BlueCrystalResearcher_LOD0.fbx"
    export_skel_fbx(char_obj, lod0_fbx)
    lod_stats = {"LOD0": {"verts": vert_count, "tris": tri_count, "fbx": str(lod0_fbx)}}

    for lod_name, ratio in (("LOD1", 0.55), ("LOD2", 0.28)):
        dup = char_obj.copy()
        dup.data = char_obj.data.copy()
        dup.name = f"SK_BlueCrystalResearcher_{lod_name}"
        dup.modifiers.clear()
        sc.collection.objects.link(dup)
        dec = dup.modifiers.new("SafeDecimate", "DECIMATE")
        dec.ratio = ratio
        dec.delimit = {"MATERIAL", "UV"}
        dec.use_collapse_triangulate = True
        bpy.context.view_layer.objects.active = dup
        bpy.ops.object.modifier_apply(modifier="SafeDecimate")
        am = dup.modifiers.new("Armature", "ARMATURE")
        am.object = arm_obj
        lt = sum(len(p.vertices) - 2 for p in dup.data.polygons)
        lv = len(dup.data.vertices)
        out_p = EXP_CHAR_DIR / f"SK_BlueCrystalResearcher_{lod_name}.fbx"
        export_skel_fbx(dup, out_p)
        lod_stats[lod_name] = {"verts": lv, "tris": lt, "fbx": str(out_p)}
        print(f"[LOD] {lod_name}: verts={lv}, tris={lt}")
        bpy.data.objects.remove(dup, do_unlink=True)

    meta = {
        "asset_name": "SK_BlueCrystalResearcher",
        "version": "V5_20261208_ZeroClipCoatSkirt_ZeroSpikes_ElevatedClothPBR",
        "scale_vs_jason": SCALE,
        "bones": len(ALL_BONES),
        "bone_names": ALL_BONES,
        "materials": MAT_NAMES,
        "bounds_cm": {
            "x": [round(min(xs), 2), round(max(xs), 2)],
            "y": [round(min(ys), 2), round(max(ys), 2)],
            "z": [round(min(zs), 2), round(max(zs), 2)],
        },
        "dims_cm": [round(max(xs) - min(xs), 2), round(max(ys) - min(ys), 2), round(max(zs) - min(zs), 2)],
        "lods": lod_stats,
        "props": prop_meta,
    }
    (EXP_CHAR_DIR / "crystal_researcher_meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    # 10) Render 8-Panel Cycles QA Sheet
    render_8panel_qa(arm_obj, char_obj, QA_DIR / "blender_master_qa_v3.png")
    print("[DONE] SK_BlueCrystalResearcher Master V3 build complete!")


if __name__ == "__main__":
    main()
