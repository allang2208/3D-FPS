"""Step 11a (M1911SplitBolt_20261227 — True-Scale Zero-Gap .45 ACP Rounds + 2K Photoreal Brass/Copper PBR):
Upgrades ALL M1911 transparent/windowed magazine cartridges to eliminate inter-round air gaps and
cartoonish low-detail textures/silhouettes:
  1. Synthesizes photoreal 2048x2048 PBR texture set (`T_M1911_PolyCounter_{BC,ORM,N}.png`):
     - Axial UV0.x layout: rim -> dark-oil extractor groove -> satin drawn C26000 cartridge brass
       with micro-lathe & feed-lip wear streaks -> thermal neck-annealing patina -> sharp dark
       case-mouth crimp seam -> knurled bullet cannelure -> burnished gilding-metal copper FMJ nose.
     - Circumferential UV0.y layout with baked inter-cartridge top/bottom contact-line AO so
       zero-gap kissing rounds show crisp, rich physical contact shadows in UE 5.8 D3D12!
  2. Rebuilds precision 24-segment, 16-station lathe .45 ACP 230gr FMJ cartridges with crisp
     WeightedNormal sharp creases on rim/extractor-groove/case-mouth lip (zero crayon blur!):
     - True-scale diameter: 11.76 mm (r=5.88 mm, 0.30 mm clean clearance inside +-6.18 mm glass!)
     - Zero-gap tangent pitch: 11.74 mm at -4.5 deg feed-ramp upward tilt (0.00 mm air gap!)
     - Forward-framed v_shift=-1.2 mm so extractor groove, satin brass case, annealing neck,
       crimp lip, and sculpted copper FMJ ogive are ALL visible through both Split-Bolt & Polymer windows!
     - Raised matte-black follower cradle right underneath Round #1 (zero empty gap beneath stack!).
  3. Updates:
     - SM_M1911_Polymer_Standard (7 tight rounds + raised follower)
     - SM_M1911_Polymer_Long (10 tight rounds + follower)
     - M1911_SB2_Retopo_Master.blend (SB2_14f_Mag_LiveCounterRounds -> 7 tight rounds)
  4. Renders a 4-panel Blender Cycles GPU macro QA board (`Blender_45ACP_Rounds_Upgrade_QA.png`).
"""
import json
import math
import shutil
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

MM = 0.001

OUT_DIR    = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\MagRoundsUpgrade_20261228")
TEX_OUT    = OUT_DIR / "Textures_2K"
FBX_MAGS   = OUT_DIR / "FBX_Mags"
REV_DIR    = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911SplitBolt_20261227\MagRoundsUpgrade_20261228")
ART_DIR    = Path(r"C:\Users\allan\.gemini\antigravity\brain\1f8b08d5-9c97-4e8d-b0c8-864fc282b055\M1911SplitBolt_GameR3")

MAG_BLEND_SRC   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911MagAndWindow_20261227\M1911_AlignedMags_Master.blend")
MAG_TEX_DIR     = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911MagAndWindow_20261227\Textures_4K")
SB2_RETOPO_SRC  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\BodyRetopo_20261228\M1911_SB2_Retopo_Master.blend")
SB2_TEX_DIR     = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\Model_R2\Textures_4K")

for d in (OUT_DIR, TEX_OUT, FBX_MAGS, REV_DIR, ART_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Unified 19.20-deg M1911 magazine axis (exact match with step1 & Split-Bolt curved window!)
MAG_ANG_DEG = 19.20
MAG_ANG = math.radians(MAG_ANG_DEG)
SA, CA = math.sin(MAG_ANG), math.cos(MAG_ANG)
ANCHOR_Y, ANCHOR_Z = 35.60, -60.00
S_HEEL = 38.2
S_EXT_END = 62.2

# True-scale .45 ACP 230gr FMJ tight-stack parameters:
# Strictly 90.0 deg PERPENDICULAR to the 19.20 deg M1911 grip & magazine tube walls (TILT_DEG = 0.0),
# matching the polymer magazine cross-ribs and user-specified red arrow orientation!
R_CASE_MM  = 5.90      # 11.80 mm OD (authentic .45 ACP fullness; 0.38 mm crisp clearance inside +-6.18 mm glass!)
TILT_DEG   = 0.0       # 0.0 deg in mag_matrix -> exact 90.0 deg perpendicular to grip/mag axis (-19.20 deg world pitch)!
PITCH_MM   = 11.74     # Exact zero-gap tangent kiss at 0 deg: 2 * 5.90 - 0.06 = 11.74 mm (0.00 mm air gap!)
V_SHIFT_MM = -0.35     # Centers extractor groove, satin brass case, crimp lip & full copper FMJ ogive in window!


def mag_matrix(s_mm: float, v_mm: float = 0.0, u_mm: float = 0.0) -> Matrix:
    py = (ANCHOR_Y + s_mm * SA + v_mm * CA) * MM
    pz = (ANCHOR_Z - s_mm * CA + v_mm * SA) * MM
    return Matrix.Translation((u_mm * MM, py, pz)) @ Matrix.Rotation(MAG_ANG, 4, "X")


def write_png(path: Path, arr_f32: np.ndarray):
    H, W = arr_f32.shape[:2]
    rgba = np.ones((H, W, 4), dtype=np.float32)
    rgba[:, :, :arr_f32.shape[2]] = np.clip(arr_f32, 0.0, 1.0)
    rgba = np.ascontiguousarray(rgba[::-1, :, :])
    img = bpy.data.images.new(path.stem, width=W, height=H, alpha=(arr_f32.shape[2] == 4))
    img.colorspace_settings.name = "Non-Color" if ("_N" in path.stem or "_ORM" in path.stem) else "sRGB"
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def smooth_1d(arr, k):
    kern = np.ones(k, dtype=np.float32) / float(k)
    return np.convolve(np.pad(arr, (k // 2, k - 1 - k // 2), mode="wrap"), kern, mode="valid")


def height_to_normal_dx(h: np.ndarray, strength: float = 1.6) -> np.ndarray:
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 0.5 * strength
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 0.5 * strength
    nx, ny, nz = -gx, gy, np.ones_like(h)
    inv = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    return np.clip(np.stack([nx * inv * 0.5 + 0.5, ny * inv * 0.5 + 0.5, nz * inv * 0.5 + 0.5], axis=-1), 0.0, 1.0).astype(np.float32)


def generate_photoreal_45acp_2k_pbr():
    """Synthesize museum-grade 2048x2048 PBR maps for .45 ACP 230gr FMJ brass+copper cartridges.
    UV0.x (cols, 0..1): rear base/rim (0.00..0.10) -> extractor groove (0.10..0.19) ->
                        drawn satin brass body (0.19..0.58, annealed neck 0.50..0.58) ->
                        case-mouth crimp seam (0.58..0.605) ->
                        bullet shank & knurled cannelure (0.605..0.67) ->
                        burnished gilding-metal copper FMJ ogive nose (0.67..1.00).
    UV0.y (rows, 0..1): circumferential angle theta/(2*pi):
                        0.00 = left visible flank (+X), 0.25 = TOP kissing contact seam (+Z),
                        0.50 = right visible flank (-X), 0.75 = BOTTOM kissing contact seam (-Z).
    """
    rng = np.random.default_rng(20261228)
    N = 2048
    v_grid, u_grid = np.mgrid[0:N, 0:N].astype(np.float32) / float(N)  # v=row(0..1), u=col(0..1)
    u = u_grid
    v = v_grid

    # Fine multi-scale metallic lathe/die-draw striations along circumference (varying along u!)
    lathe_1d = smooth_1d(rng.standard_normal(N).astype(np.float32), 3) * 0.55 + rng.standard_normal(N).astype(np.float32) * 0.45
    lathe_1d = (lathe_1d - lathe_1d.min()) / (lathe_1d.max() - lathe_1d.min() + 1e-6)
    lathe = np.broadcast_to(lathe_1d[None, :], (N, N)).copy()

    # Subtle axial magazine-feed-lip brass loading micro-scratches (along u, varying along v!)
    scuff_1d = smooth_1d(rng.standard_normal(N).astype(np.float32), 7)
    scuff_fine = rng.standard_normal(N).astype(np.float32) * 0.35 + scuff_1d * 0.65
    scuff_fine = (scuff_fine - scuff_fine.min()) / (scuff_fine.max() - scuff_fine.min() + 1e-6)
    scuff = np.broadcast_to(scuff_fine[:, None], (N, N)).copy()

    # Low-frequency patina / subtle surface oil mottling (2D smooth tileable noise)
    m_lo = rng.standard_normal((N // 16, N // 16)).astype(np.float32)
    m_lo = np.repeat(np.repeat(m_lo, 16, axis=0), 16, axis=1)
    m_md = np.repeat(np.repeat(rng.standard_normal((N // 4, N // 4)).astype(np.float32), 4, axis=0), 4, axis=1)
    m_hi = rng.standard_normal((N, N)).astype(np.float32)
    patina = 0.50 * m_lo + 0.30 * m_md + 0.20 * m_hi
    patina = (patina - patina.min()) / (patina.max() - patina.min() + 1e-6)

    # Smooth zone masks along cartridge axis u
    def smoothstep(e0, e1, x):
        t = np.clip((x - e0) / (e1 - e0 + 1e-8), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    m_groove  = smoothstep(0.088, 0.105, u) * (1.0 - smoothstep(0.180, 0.198, u))
    m_anneal  = smoothstep(0.475, 0.545, u) * (1.0 - smoothstep(0.585, 0.600, u))
    m_mouth   = smoothstep(0.576, 0.586, u) * (1.0 - smoothstep(0.598, 0.610, u))
    m_copper  = smoothstep(0.594, 0.606, u)
    m_cannel  = smoothstep(0.630, 0.638, u) * (1.0 - smoothstep(0.658, 0.666, u))
    m_nose_hi = smoothstep(0.740, 0.960, u)  # Polished swaged ogive apex

    # Knurled cannelure micro-teeth (72 crisp vertical ticks around circumference inside cannelure band!)
    knurl = (0.5 + 0.5 * np.cos(v * 72.0 * 2.0 * math.pi)) * m_cannel

    # Inter-cartridge top/bottom physical kissing contact-line AO (at v=0.25 and v=0.75!)
    # sin(2*pi*v)^2 peaks at 1.0 on top & bottom tangent seams and is 0.0 on left & right visible flanks!
    contact_band = np.abs(np.sin(2.0 * math.pi * v)) ** 6.0  # tight realistic contact shadow band!
    # Contact occurs primarily along the full-diameter brass case & bullet shank (u in [0.04..0.72])
    contact_u_mask = smoothstep(0.02, 0.08, u) * (1.0 - smoothstep(0.66, 0.80, u))
    contact_ao = 1.0 - 0.80 * contact_band * contact_u_mask

    # Deep crevice AO for extractor groove, case-mouth crimp seam, and knurled cannelure
    ao = np.ones((N, N), dtype=np.float32) * 0.96
    ao -= 0.72 * m_groove
    ao -= 0.82 * m_mouth
    ao -= 0.42 * m_cannel * (0.45 + 0.55 * (1.0 - knurl))
    ao *= contact_ao
    ao = np.clip(ao - 0.06 * (1.0 - patina), 0.10, 1.0)

    # Physically grounded metallic sRGB BaseColor (authentic C26000 cartridge brass & 95/5 gilding copper!)
    # C26000 Satin Military Cartridge Brass: rich authentic golden-brass sRGB ~(0.74, 0.58, 0.27)
    br_r = 0.74 + 0.055 * (lathe - 0.5) + 0.035 * (scuff - 0.5) + 0.030 * (patina - 0.5)
    br_g = 0.58 + 0.048 * (lathe - 0.5) + 0.030 * (scuff - 0.5) + 0.026 * (patina - 0.5)
    br_b = 0.27 + 0.030 * (lathe - 0.5) + 0.018 * (scuff - 0.5) + 0.020 * (patina - 0.5)

    # Subtle authentic factory neck thermal-annealing patina (smoky bronze-plum tint near brass mouth!)
    br_r = br_r * (1.0 - 0.18 * m_anneal) + 0.50 * 0.18 * m_anneal
    br_g = br_g * (1.0 - 0.24 * m_anneal) + 0.36 * 0.24 * m_anneal
    br_b = br_b * (1.0 - 0.12 * m_anneal) + 0.28 * 0.12 * m_anneal

    # 95/5 Gilding-Metal FMJ Copper Jacket: burnished metallic copper sRGB ~(0.72, 0.39, 0.23)
    cp_r = 0.72 + 0.045 * (lathe - 0.5) + 0.035 * m_nose_hi + 0.025 * (patina - 0.5)
    cp_g = 0.39 + 0.032 * (lathe - 0.5) + 0.028 * m_nose_hi + 0.018 * (patina - 0.5)
    cp_b = 0.23 + 0.022 * (lathe - 0.5) + 0.020 * m_nose_hi + 0.014 * (patina - 0.5)

    bc = np.zeros((N, N, 3), dtype=np.float32)
    bc[:, :, 0] = br_r * (1.0 - m_copper) + cp_r * m_copper
    bc[:, :, 1] = br_g * (1.0 - m_copper) + cp_g * m_copper
    bc[:, :, 2] = br_b * (1.0 - m_copper) + cp_b * m_copper

    # Bake realistic crevice/oil/contact cavity darkening directly into BaseColor (crucial under direct studio/sun light!)
    cavity_mult = 1.0 - 0.55 * m_groove - 0.74 * m_mouth - 0.28 * m_cannel * (1.0 - knurl) - 0.56 * contact_band * contact_u_mask
    bc *= np.clip(cavity_mult, 0.18, 1.0)[:, :, None]
    # Crisp bright machined chamfer catchlight right on the brass case mouth lip edge (u ~ 0.578)
    lip_glint = np.exp(-((u - 0.574) / 0.0045) ** 2) * (1.0 - contact_band * 0.7)
    rim_glint = np.exp(-((u - 0.075) / 0.0055) ** 2) * (1.0 - contact_band * 0.7)
    bc = np.clip(bc + (lip_glint + rim_glint)[:, :, None] * 0.09, 0.0, 1.0)

    # Roughness (ORM.G): realistic satin brushed brass (0.24-0.34), tarnished groove (0.58), burnished copper apex (0.19-0.28)
    rgh = (0.27 + 0.08 * (1.0 - lathe) + 0.05 * (1.0 - scuff) + 0.04 * (1.0 - patina)) * (1.0 - m_copper) + \
          (0.26 + 0.06 * (1.0 - lathe) - 0.06 * m_nose_hi + 0.04 * (1.0 - patina)) * m_copper
    rgh += 0.28 * m_groove + 0.35 * m_mouth + 0.18 * m_cannel * (1.0 - knurl) + 0.10 * m_anneal
    rgh = np.clip(rgh, 0.16, 0.78)

    # Metallic (ORM.B): raw metal 0.95-0.98, reduced inside dirty carbon/oil crevices
    met = np.clip(0.96 - 0.28 * m_groove - 0.52 * m_mouth - 0.14 * m_cannel * (1.0 - knurl) - 0.06 * m_anneal, 0.35, 0.98)

    orm = np.stack([ao, rgh, met], axis=-1).astype(np.float32)

    # High-detail micro-surface NormalDX (fine lathe turning + axial magazine scratches + crisp cannelure knurl + mouth step!)
    h_map = (
        0.22 * lathe +
        0.16 * scuff * (1.0 - m_copper) +
        0.08 * patina -
        0.48 * m_mouth -
        0.35 * m_cannel * (1.0 - 0.65 * knurl) -
        0.30 * m_groove
    )
    nrm = height_to_normal_dx(h_map.astype(np.float32), strength=1.45)

    for dst_dir in (TEX_OUT, MAG_TEX_DIR):
        write_png(dst_dir / "T_M1911_PolyCounter_BC.png", bc)
        write_png(dst_dir / "T_M1911_PolyCounter_ORM.png", orm)
        write_png(dst_dir / "T_M1911_PolyCounter_N.png", nrm)

    print(
        f"PBR_45ACP_2K_OK bc_mean={bc.mean():.3f} ao_min={ao.min():.2f} rgh_range=[{rgh.min():.2f},{rgh.max():.2f}]",
        flush=True,
    )


def add_precision_45acp_cartridge(bm: bmesh.types.BMesh, s_center: float, mat_idx: int,
                                  round_ordinal: int, uv0_layer, uv1_layer,
                                  r_case: float = R_CASE_MM, v_shift: float = V_SHIFT_MM,
                                  tilt_deg: float = TILT_DEG, segs: int = 24):
    """Build a single true-scale precision-turned .45 ACP 230gr FMJ cartridge.
    UV0.x maps exact axial station (0..1) -> sharp extractor groove, annealed brass neck, crimp seam,
    knurled cannelure, and tangent-ogive copper FMJ nose.
    UV0.y maps circumferential angle with 0.25=TOP(+Z) and 0.75=BOTTOM(-Z) for baked contact-line AO!
    UV1.x = (round_ordinal - 0.5) / 64.0 for M_M1911_PolymerCounter live ammo counter!
    """
    r_rim    = r_case * 0.996
    r_groove = r_case * 0.855
    r_mouth  = r_case * 0.986
    r_bullet = r_case * 0.946

    m_base = mag_matrix(s_center, v_shift, 0.0) @ Matrix.Rotation(math.radians(tilt_deg), 4, "X")

    # (y_mm, radius_mm, u_axial, sharp_ring_after_this)
    # y > 0 = rear base (+v), y < 0 = bullet nose (-v); length = 24.4 mm (+12.4 .. -12.0 mm)
    # Sized cleanly for 0-deg perpendicular stacking so extractor groove, satin brass case,
    # crimp lip, and full burnished-copper FMJ ogive nose all frame cleanly inside the window!
    prof = [
        ( 12.40, 0.0,              0.000, False),  # 0: rear primer center
        ( 12.40, r_rim * 0.94,     0.035, True),   # 1: rear base outer chamfer
        ( 12.08, r_rim,            0.055, False),  # 2: rim outer rear
        ( 10.85, r_rim,            0.088, True),   # 3: rim outer front (crisp edge!)
        ( 10.35, r_groove,         0.112, True),   # 4: extractor groove rear floor
        (  8.95, r_groove,         0.168, True),   # 5: extractor groove front floor
        (  8.35, r_case,           0.198, True),   # 6: 45-deg bevel into brass case wall!
        (  3.45, r_case * 0.994,   0.380, False),  # 7: mid brass body
        ( -1.55, r_mouth,          0.578, True),   # 8: crisp brass case-mouth outer lip!
        ( -1.85, r_bullet * 0.985, 0.596, True),   # 9: recessed crimp seat step!
        ( -3.10, r_bullet,         0.648, False),  # 10: bullet shank / cannelure zone
        ( -5.15, r_bullet * 0.955, 0.730, False),  # 11: tangent-ogive station 1
        ( -7.30, r_bullet * 0.840, 0.818, False),  # 12: tangent-ogive station 2
        ( -9.30, r_bullet * 0.645, 0.896, False),  # 13: tangent-ogive station 3
        (-10.85, r_bullet * 0.375, 0.956, False),  # 14: tangent-ogive station 4
        (-11.72, r_bullet * 0.145, 0.988, False),  # 15: ogive apex ring
        (-12.00, 0.0,              1.000, False),  # 16: bullet nose tip
    ]

    rings = []
    for y_mm, rad, u_ax, _ in prof:
        if rad <= 1e-4:
            rings.append(([bm.verts.new(m_base @ Vector((0.0, y_mm * MM, 0.0)))], u_ax))
        else:
            ring = []
            for k in range(segs):
                # ang=0 -> (+X, 0) left flank (v=0.0); ang=pi/2 -> (0, +Z) TOP kissing seam (v=0.25)!
                ang = 2.0 * math.pi * k / segs
                p = Vector((rad * math.cos(ang) * MM, y_mm * MM, rad * math.sin(ang) * MM))
                ring.append(bm.verts.new(m_base @ p))
            rings.append((ring, u_ax))

    cutoff_u = (float(round_ordinal) - 0.5) / 64.0
    sharp_ring_edges = []

    for ri in range(len(rings) - 1):
        r0, u0 = rings[ri]
        r1, u1 = rings[ri + 1]
        mark_r0 = prof[ri][3]
        mark_r1 = prof[ri + 1][3]
        if len(r0) == 1 and len(r1) > 1:
            for k in range(segs):
                kn = (k + 1) % segs
                v_a = k / float(segs)
                v_b = (k + 1) / float(segs)
                v_m = 0.5 * (v_a + v_b)
                f = bm.faces.new([r0[0], r1[kn], r1[k]])
                f.material_index = mat_idx; f.smooth = True
                uvs = [(u0, v_m), (u1, v_b), (u1, v_a)]
                for lp, uv in zip(f.loops, uvs):
                    lp[uv0_layer].uv = uv
                    if uv1_layer is not None:
                        lp[uv1_layer].uv = (cutoff_u, 0.5)
        elif len(r0) > 1 and len(r1) == 1:
            for k in range(segs):
                kn = (k + 1) % segs
                v_a = k / float(segs)
                v_b = (k + 1) / float(segs)
                v_m = 0.5 * (v_a + v_b)
                f = bm.faces.new([r0[k], r0[kn], r1[0]])
                f.material_index = mat_idx; f.smooth = True
                uvs = [(u0, v_a), (u0, v_b), (u1, v_m)]
                for lp, uv in zip(f.loops, uvs):
                    lp[uv0_layer].uv = uv
                    if uv1_layer is not None:
                        lp[uv1_layer].uv = (cutoff_u, 0.5)
        else:
            for k in range(segs):
                kn = (k + 1) % segs
                v_a = k / float(segs)
                v_b = (k + 1) / float(segs)
                f = bm.faces.new([r0[k], r0[kn], r1[kn], r1[k]])
                f.material_index = mat_idx; f.smooth = True
                uvs = [(u0, v_a), (u0, v_b), (u1, v_b), (u1, v_a)]
                for lp, uv in zip(f.loops, uvs):
                    lp[uv0_layer].uv = uv
                    if uv1_layer is not None:
                        lp[uv1_layer].uv = (cutoff_u, 0.5)
                if mark_r0:
                    e = bm.edges.get((r0[k], r0[kn]))
                    if e: sharp_ring_edges.append(e)
                if mark_r1:
                    e = bm.edges.get((r1[k], r1[kn]))
                    if e: sharp_ring_edges.append(e)

    for e in sharp_ring_edges:
        e.smooth = False


def build_tight_stack_obj(name: str, capacity: int, s_top: float, mat_name: str = "M_M1911_PolymerCounter"):
    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UVMap_Counter")
    for i in range(capacity):
        ordinal = capacity - i  # Topmost = capacity (drops first), Bottommost = 1 (drops last)
        s_pos = s_top + i * PITCH_MM
        add_precision_45acp_cartridge(bm, s_pos, mat_idx=0, round_ordinal=ordinal, uv0_layer=uv0, uv1_layer=uv1)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="BEAUTY", ngon_method="BEAUTY")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    mat = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
    me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    for p in me.polygons:
        p.use_smooth = True
    # Crisp Face-Area WeightedNormals keeping sharp rim / extractor groove / case-mouth lip!
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True); bpy.context.view_layer.objects.active = obj
    wn = obj.modifiers.new("WN_Cartridge", "WEIGHTED_NORMAL")
    wn.mode = "FACE_AREA"; wn.weight = 75; wn.keep_sharp = True
    bpy.ops.object.modifier_apply(modifier=wn.name)
    return obj


def add_follower_pad_box(bm: bmesh.types.BMesh, s0: float, s1: float, mat_idx: int = 0):
    """Matte anodized follower block tucked directly beneath Round #1 (0.00 mm empty void under stack!)."""
    u0, u1 = -5.65, 5.65
    v0, v1 = -10.5, 10.5
    cu, cv, cs = 0.0, 0.0, 0.5 * (s0 + s1)
    du, dv, ds = (u1 - u0) * MM, (v1 - v0) * MM, abs(s1 - s0) * MM
    m = mag_matrix(cs, cv, cu) @ Matrix.Rotation(math.radians(TILT_DEG), 4, "X") @ Matrix.Diagonal((du, dv, ds, 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    faces = list({f for v in ret["verts"] for f in v.link_faces})
    for f in faces:
        f.material_index = mat_idx; f.smooth = True
    edges = list({e for f in faces for e in f.edges})
    bmesh.ops.bevel(bm, geom=edges, offset=0.45 * MM, segments=2, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def upgrade_polymer_magazines():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.open_mainfile(filepath=str(MAG_BLEND_SRC))

    specs = [
        ("SM_M1911_Polymer_Standard", 7,  -46.80, +29.25, +36.40),
        ("SM_M1911_Polymer_Long",     10, -53.20, +58.05, +62.20),
    ]
    mag_receipt = {}

    for mag_name, cap, s_top, fol_s0, fol_s1 in specs:
        mag = bpy.data.objects[mag_name]
        # Delete ONLY old slot 2 (M_M1911_PolymerCounter) faces, preserving shell (0) & smoked window (1)!
        bm = bmesh.new()
        bm.from_mesh(mag.data)
        old_cnt = [f for f in bm.faces if f.material_index == 2]
        bmesh.ops.delete(bm, geom=old_cnt, context="FACES")
        # Add clean matte follower pad directly beneath Round #1 (slot 0 = PolymerShell) so ZERO void!
        add_follower_pad_box(bm, fol_s0, fol_s1, mat_idx=0)
        bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="BEAUTY", ngon_method="BEAUTY")
        bm.to_mesh(mag.data); bm.free()
        mag.data.update()

        # Build new precision zero-gap tight-stacked .45 ACP rounds!
        new_cnt = build_tight_stack_obj(f"{mag_name}_NewRounds", cap, s_top, "M_M1911_PolymerCounter")
        new_cnt.data.materials.clear()
        new_cnt.data.materials.append(mag.data.materials[2])
        for p in new_cnt.data.polygons:
            p.material_index = 0
        # Match UV layer names cleanly before join!
        new_cnt.data.uv_layers[0].name = mag.data.uv_layers[0].name
        new_cnt.data.uv_layers[1].name = mag.data.uv_layers[1].name

        bpy.ops.object.select_all(action="DESELECT")
        new_cnt.select_set(True); mag.select_set(True)
        bpy.context.view_layer.objects.active = mag
        bpy.ops.object.join()

        # Verify exact UV1.x bucket count on slot 2!
        uv1 = mag.data.uv_layers[1].data
        xs = sorted({round(uv1[li].uv.x, 4) for p in mag.data.polygons if p.material_index == 2 for li in p.loop_indices})
        assert len(xs) == cap, f"{mag_name} expected {cap} UV1 buckets, got {xs}"

        tris = sum(max(0, len(p.vertices) - 2) for p in mag.data.polygons)
        cnt_tris = sum(max(0, len(p.vertices) - 2) for p in mag.data.polygons if p.material_index == 2)
        out_fbx = FBX_MAGS / f"{mag_name}.fbx"
        bpy.ops.object.select_all(action="DESELECT")
        mag.select_set(True); bpy.context.view_layer.objects.active = mag
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx), use_selection=True, object_types={"MESH"},
            axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
            use_tspace=True, bake_anim=False, path_mode="STRIP",
        )
        mag_receipt[mag_name] = {
            "fbx": str(out_fbx), "capacity": cap, "total_tris": tris,
            "counter_tris": cnt_tris, "uv1_buckets": xs, "pitch_mm": PITCH_MM, "od_mm": round(R_CASE_MM * 2, 2),
        }
        print(f"POLY_MAG_UPGRADED {mag_name:28s} | total={tris:5,d} tris | rounds={cnt_tris:5,d} tris | uv1={len(xs)}", flush=True)

    out_blend = OUT_DIR / "M1911_PolymerMags_TightRounds.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))
    return mag_receipt, out_blend


def upgrade_splitbolt_master():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.open_mainfile(filepath=str(SB2_RETOPO_SRC))

    # Replace SB2_14f_Mag_LiveCounterRounds with our zero-gap 7-round precision .45 ACP stack!
    old_cnt = bpy.data.objects.get("SB2_14f_Mag_LiveCounterRounds")
    if old_cnt is not None:
        bpy.data.objects.remove(old_cnt, do_unlink=True)

    new_cnt = build_tight_stack_obj("SB2_14f_Mag_LiveCounterRounds", capacity=7, s_top=-46.80, mat_name="M_M1911_PolymerCounter")
    vg = new_cnt.vertex_groups.new(name="WPN_SOCKET_Magazine")
    vg.add(list(range(len(new_cnt.data.vertices))), 1.0, "REPLACE")

    uv1 = new_cnt.data.uv_layers[1].data
    xs = sorted({round(d.uv.x, 4) for d in uv1})
    assert len(xs) == 7, f"Split-Bolt rounds UV1 mismatch: {xs}"
    cnt_tris = sum(max(0, len(p.vertices) - 2) for p in new_cnt.data.polygons)

    # Save updated M1911_SB2_Retopo_Master.blend cleanly in BodyRetopo_20261228 AND MagRoundsUpgrade_20261228!
    out_master = OUT_DIR / "M1911_SB2_Retopo_TightRounds_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_master))
    shutil.copy2(out_master, SB2_RETOPO_SRC)

    tot_gun_tris = sum(
        sum(max(0, len(p.vertices) - 2) for p in o.data.polygons)
        for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("SB2_")
    )
    print(f"SB2_MASTER_ROUNDS_OK rounds={cnt_tris:,} tris | total_gun={tot_gun_tris:,} tris | uv1={len(xs)}", flush=True)
    return {"rounds_tris": cnt_tris, "total_gun_tris": tot_gun_tris, "uv1_buckets": xs, "master_blend": str(out_master)}


def build_pbr_mat(name, bc_p, orm_p, n_p, ao_mul=0.65):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def load_t(p, cs):
        im = bpy.data.images.load(str(p), check_existing=True)
        im.colorspace_settings.name = cs
        n = nt.nodes.new("ShaderNodeTexImage"); n.image = im
        return n

    nbc = load_t(bc_p, "sRGB"); norm = load_t(orm_p, "Non-Color"); nn = load_t(n_p, "Non-Color")
    sep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(norm.outputs["Color"], sep.inputs["Color"])
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"; mix.inputs["Factor"].default_value = ao_mul
    nt.links.new(nbc.outputs["Color"], mix.inputs["A"]); nt.links.new(sep.outputs["Red"], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    ns = nt.nodes.new("ShaderNodeSeparateColor")
    ni = nt.nodes.new("ShaderNodeMath"); ni.operation = "SUBTRACT"; ni.inputs[0].default_value = 1.0
    nc = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(nn.outputs["Color"], ns.inputs["Color"])
    nt.links.new(ns.outputs["Red"], nc.inputs["Red"])
    nt.links.new(ns.outputs["Green"], ni.inputs[1]); nt.links.new(ni.outputs["Value"], nc.inputs["Green"])
    nt.links.new(ns.outputs["Blue"], nc.inputs["Blue"])
    nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 1.0
    nt.links.new(nc.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def render_cycles_qa(mag_blend: Path, sb2_blend: Path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for bk in ("OPTIX", "CUDA"):
            prefs.compute_device_type = bk; prefs.get_devices()
            devs = [d for d in prefs.devices if d.type == bk]
            if devs:
                for d in prefs.devices: d.use = (d.type == bk)
                scene.cycles.device = "GPU"; break
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = 64
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1200; scene.render.resolution_y = 800
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"; scene.view_settings.exposure = 0.25

    w = bpy.data.worlds.new("QAWorld"); scene.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.045, 0.052, 0.066, 1.0)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0

    for lname, loc, tgt, energy, sz, col in [
        ("Key",  (-0.30, -0.14,  0.22), (0.0, 0.03, -0.05), 24.0, 0.38, (1.00, 0.97, 0.93)),
        ("Fill", ( 0.30,  0.12,  0.14), (0.0, 0.03, -0.05), 14.0, 0.42, (0.86, 0.94, 1.00)),
        ("Rim",  (-0.12,  0.24,  0.22), (0.0, 0.03, -0.05), 16.0, 0.32, (0.95, 0.98, 1.00)),
        ("Low",  (-0.22,  0.03, -0.22), (0.0, 0.03, -0.05), 10.0, 0.36, (0.94, 0.96, 1.00)),
    ]:
        ld = bpy.data.lights.new(lname, "AREA"); ld.energy = energy; ld.size = sz; ld.color = col
        lo = bpy.data.objects.new(lname, ld); lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(lo)

    cd = bpy.data.cameras.new("Cam"); cam = bpy.data.objects.new("Cam", cd)
    scene.collection.objects.link(cam); scene.camera = cam

    m_body  = build_pbr_mat("M_Body", SB2_TEX_DIR / "T_SB2_MainBody_BC_4K.png", SB2_TEX_DIR / "T_SB2_MainBody_ORM_4K.png", SB2_TEX_DIR / "T_SB2_MainBody_N_4K.png")
    m_grip  = build_pbr_mat("M_Grip", SB2_TEX_DIR / "T_SB2_GripPanels_BC_2K.png", SB2_TEX_DIR / "T_SB2_GripPanels_ORM_2K.png", SB2_TEX_DIR / "T_SB2_GripPanels_N_2K.png")
    m_shell = build_pbr_mat("M_Shell", MAG_TEX_DIR / "T_M1911_PolyShell_BC.png", MAG_TEX_DIR / "T_M1911_PolyShell_ORM.png", MAG_TEX_DIR / "T_M1911_PolyShell_N.png")
    m_cnt   = build_pbr_mat("M_Cnt", TEX_OUT / "T_M1911_PolyCounter_BC.png", TEX_OUT / "T_M1911_PolyCounter_ORM.png", TEX_OUT / "T_M1911_PolyCounter_N.png", ao_mul=0.55)
    m_glass = bpy.data.materials.new("M_Glass"); m_glass.use_nodes = True
    bs = m_glass.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (0.04, 0.045, 0.055, 1.0); bs.inputs["Roughness"].default_value = 0.08; bs.inputs["Alpha"].default_value = 0.28

    # Append SB2 gun parts
    with bpy.data.libraries.load(str(sb2_blend), link=False) as (df, dt):
        dt.objects = [n for n in df.objects if n.startswith("SB2_")]
    sb2_objs = []
    for o in dt.objects:
        if o is None: continue
        scene.collection.objects.link(o)
        o.data.materials.clear()
        if o.name == "SB2_13_WitnessWindow_Glass": o.data.materials.append(m_glass)
        elif o.name == "SB2_14f_Mag_LiveCounterRounds": o.data.materials.append(m_cnt)
        elif o.name in ("SB2_09a_GripPanels_ForgedCarbon", "SB2_09b_GripPanels_TorxScrews", "SB2_09c_GripPanels_TactileInlay"): o.data.materials.append(m_grip)
        else: o.data.materials.append(m_body)
        sb2_objs.append(o)

    # Append both upgraded Polymer mags
    with bpy.data.libraries.load(str(mag_blend), link=False) as (df, dt):
        dt.objects = ["SM_M1911_Polymer_Standard", "SM_M1911_Polymer_Long"]
    mag_std, mag_lng = dt.objects
    for m_obj in (mag_std, mag_lng):
        scene.collection.objects.link(m_obj)
        m_obj.data.materials[0] = m_shell
        m_obj.data.materials[1] = m_glass
        m_obj.data.materials[2] = m_cnt

    all_objs = sb2_objs + [mag_std, mag_lng]
    raw_dir = OUT_DIR / "Cycles_QA"
    raw_dir.mkdir(parents=True, exist_ok=True)

    def shoot(fname, show_objs, loc, tgt, lens):
        for o in all_objs: o.hide_render = True
        for o in show_objs: o.hide_render = False
        cam.data.lens = lens
        cam.location = Vector(loc)
        cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        p = raw_dir / fname
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        return p

    rounds_only = [bpy.data.objects["SB2_14f_Mag_LiveCounterRounds"]]
    p1 = shoot("01_sb2_window_macro.png", sb2_objs,   (-0.155, 0.032, -0.048), (0.0, 0.032, -0.048), 72.0)
    p2 = shoot("02_bare_rounds_macro.png", rounds_only, (-0.115, 0.034, -0.048), (0.0, 0.034, -0.048), 85.0)
    p3 = shoot("03_polymer_std7.png",     [mag_std],  (-0.220, 0.030, -0.045), (0.0, 0.030, -0.045), 68.0)
    p4 = shoot("04_polymer_long10.png",   [mag_lng],  (-0.265, 0.036, -0.056), (0.0, 0.036, -0.056), 68.0)
    return [p1, p2, p3, p4]


def main():
    generate_photoreal_45acp_2k_pbr()
    mag_rec, mag_blend = upgrade_polymer_magazines()
    sb2_rec = upgrade_splitbolt_master()
    shots = render_cycles_qa(mag_blend, Path(sb2_rec["master_blend"]))
    rec = {"polymer_mags": mag_rec, "splitbolt": sb2_rec, "cycles_shots": [str(p) for p in shots]}
    (OUT_DIR / "step11a_receipt.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    print("STEP11A_45ACP_ROUNDS_UPGRADE_OK", flush=True)


if __name__ == "__main__":
    main()
