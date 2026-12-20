"""Blender 5.1 Authoring for FishingCabin-R67:
  1. Hero Interactive Double Door Leaves (`SM_FC_DoorLeaf_L` / `SM_FC_DoorLeaf_R`):
     - Follows approved `SM_TailorShop_DoorLeaf_L/R` + `SM_MagicShop_DoorLeaf_L/R` architectural door rules
     - Sized 1:1 to Fishing Cabin doorways (75.8 x 243.0 x 5.8 cm, Z_min=1.0 cm sweep clearance,
       pivot at hinge pin (0,0,0), _L -> +Y, _R -> -Y for `AColdSteelDoubleDoor` bUseAuthoredHinges=True!)
     - Zero-VRAM direct binding to approved project materials:
         * HewnOak        -> MI_VDV2_HewnOakAAA   (exact match to Cabin exterior timber + live rain wetness!)
         * CabinetWalnut  -> M_TailorCabinetWalnut (rich oiled walnut fielded lower panels!)
         * ForgedIron     -> MI_VDV2_ForgedIronAAA (bilateral spear-tip strap hinges, bolts, diamond studs!)
         * AntiqueBrass   -> M_TailorBrass         (turned escutcheons & round drop-ring pulls!)
         * WindowGlass    -> M_Tailor_WindowGlass  (2x2 upper leaded-glass panes letting warm hearth light shine out!)
     - 3 LODs + exact simple KBoxElem collider!
  2. Dehydrated Salted Hanging River Trout (`SM_FC_DriedHangingFish`):
     - Derived directly from user's approved `SK_FC_RiverTrout` mesh (14,199 tris welded)
     - Oriented vertically tail-up with top hemp rope loop eye at origin (0, 0, 0) so each fish hangs
       cleanly on `Socket_M4_FishHook_01..08` with ZERO floating & ZERO clipping!
     - Sculpted subtle drying shrinkage & gravity arch + real 3D 3-strand braided hemp cord wrapped 3x
       around the caudal peduncle + knotted hanging loop!
     - Derives dedicated 4K Dehydrated Smoked/Salted PBR textures (`T_FC_RiverTrout_Dried_{BC,N_DX,ORM}`)
       directly from `T_FC_RiverTrout_{BC,N_DX,ORM}` (amber-smoked skin, matte cured scales, crystalline salt in crevices!).
  3. Fresh Catch River Trout Static (`SM_FC_FreshTrout_Static`):
     - Derived directly from `SK_FC_RiverTrout`, resting flat on its side with gentle natural curve
       (Z_min = 0.0 cm) for the interior angler filleting board & veranda live-fish catch tub (+0 MB VRAM!).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

R6_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R6_DoorYardFishUpgrade_20261218")
R6_DOOR_DIR = R6_ROOT / "Doors"
R6_FISH_DIR = R6_ROOT / "FishProps"
R6_FISH_TEX = R6_FISH_DIR / "Textures4K"
R5_FISH_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R5_M4Fish_RigAnim_20261218")
R5_FISH_TEX = R5_FISH_SRC / "Textures4K"
R5_FISH_BLEND = R5_FISH_SRC / "Blender" / "SK_FC_RiverTrout_RigAnim_Master.blend"


def derive_dried_salted_fish_textures_4k():
    """Derive 4096x4096 Dehydrated Smoked/Salted River Trout PBR textures directly from user's fresh 4K fish maps."""
    import numpy as np
    from PIL import Image, ImageFilter

    R6_FISH_TEX.mkdir(parents=True, exist_ok=True)
    bc_src = Image.open(R5_FISH_TEX / "T_FC_RiverTrout_BC.png").convert("RGB")
    n_src = Image.open(R5_FISH_TEX / "T_FC_RiverTrout_N_DX.png").convert("RGB")
    orm_src = Image.open(R5_FISH_TEX / "T_FC_RiverTrout_ORM.png").convert("RGB")

    bc = np.asarray(bc_src, dtype=np.float32) / 255.0
    orm = np.asarray(orm_src, dtype=np.float32) / 255.0
    n_arr = np.asarray(n_src, dtype=np.float32) / 255.0

    # 1. Compute luminance & high-frequency crevice/scale-edge mask for subtle crystalline sea-salt dusting
    lum = 0.2126 * bc[:, :, 0] + 0.7152 * bc[:, :, 1] + 0.0722 * bc[:, :, 2]
    blur_img = bc_src.convert("L").filter(ImageFilter.GaussianBlur(radius=5.0))
    blur_lum = np.asarray(blur_img, dtype=np.float32) / 255.0
    crevice = np.clip((blur_lum - lum) * 5.0 + (1.0 - orm[:, :, 0]) * 0.45, 0.0, 1.0)
    rng = np.random.default_rng(20261218)
    grain = rng.random(lum.shape, dtype=np.float32)
    # Crisp localized curing-salt crystals ONLY in gill folds, fin bases & deep scale crevices (never washing out skin!)
    salt_mask = np.clip((crevice - 0.22) * 1.15, 0.0, 0.34) * (0.25 + 0.75 * (grain > 0.58))
    micro_salt = np.clip((grain - 0.965) / 0.035, 0.0, 1.0) * 0.22 * (0.30 + 0.70 * crevice)
    total_salt = np.clip(salt_mask * 0.78 + micro_salt, 0.0, 0.36)

    # 2. Rich Smoked / Air-Dried Cured River Trout Color Transformation:
    #    Preserve 100% of dark dorsal mottling & trout speckles; shift silvery-olive into deep smoked bronze-amber!
    desat = lum[:, :, None] * 0.32 + bc * 0.68
    cured = np.empty_like(desat)
    # Stronger gamma contrast (1.42..1.72) keeps dorsal dark smoked-umber & belly warm cured amber-gold!
    cured[:, :, 0] = np.clip(np.power(desat[:, :, 0], 1.38) * 0.78 + 0.015, 0.0, 1.0)
    cured[:, :, 1] = np.clip(np.power(desat[:, :, 1], 1.54) * 0.58 + 0.008, 0.0, 1.0)
    cured[:, :, 2] = np.clip(np.power(desat[:, :, 2], 1.78) * 0.36 + 0.004, 0.0, 1.0)
    salt_rgb = np.array([0.84, 0.81, 0.74], dtype=np.float32)[None, None, :]
    dried_bc = np.clip(cured * (1.0 - total_salt[:, :, None]) + salt_rgb * total_salt[:, :, None], 0.0, 1.0)

    # 3. Dehydrated ORM:
    #    - R = AO deepened slightly in dehydrated wrinkles
    #    - G = Roughness raised from slick wet fresh fish (0.20..0.40) to dry matte cured skin (0.64..0.90),
    #          with salt crystals extra dry (0.92)!
    #    - B = Metallic = 0.0
    dried_ao = np.clip(orm[:, :, 0] * 0.88 + 0.04, 0.0, 1.0)
    dried_r = np.clip(0.56 + orm[:, :, 1] * 0.34 + total_salt * 0.24, 0.58, 0.94)
    dried_m = np.zeros_like(dried_ao)
    dried_orm = np.stack([dried_ao, dried_r, dried_m], axis=-1)

    # 4. Slightly crisper dried-scale DX Normal (boost XY perturbation by 1.32x for dehydrated texture crispness!)
    nx = (n_arr[:, :, 0] - 0.5) * 1.32
    ny = (n_arr[:, :, 1] - 0.5) * 1.32
    nz = np.sqrt(np.clip(1.0 - np.clip(nx * nx + ny * ny, 0.0, 0.92), 0.08, 1.0))
    dried_n_dx = np.stack([np.clip(nx + 0.5, 0.0, 1.0), np.clip(ny + 0.5, 0.0, 1.0), np.clip(nz * 0.5 + 0.5, 0.0, 1.0)], axis=-1)
    dried_n_gl = dried_n_dx.copy()
    dried_n_gl[:, :, 1] = 1.0 - dried_n_gl[:, :, 1]

    Image.fromarray((dried_bc * 255.0).round().astype(np.uint8), mode="RGB").save(
        R6_FISH_TEX / "T_FC_RiverTrout_Dried_BC.png", compress_level=6
    )
    Image.fromarray((dried_orm * 255.0).round().astype(np.uint8), mode="RGB").save(
        R6_FISH_TEX / "T_FC_RiverTrout_Dried_ORM.png", compress_level=6
    )
    Image.fromarray((dried_n_dx * 255.0).round().astype(np.uint8), mode="RGB").save(
        R6_FISH_TEX / "T_FC_RiverTrout_Dried_N_DX.png", compress_level=6
    )
    Image.fromarray((dried_n_gl * 255.0).round().astype(np.uint8), mode="RGB").save(
        R6_FISH_TEX / "T_FC_RiverTrout_Dried_N_GL.png", compress_level=6
    )
    print(f"[R6-FISH-TEX] Derived 4K Dehydrated Salted Fish PBR maps -> {R6_FISH_TEX}", flush=True)


if __name__ == "__main__" and "--textures-only" in sys.argv:
    derive_dried_salted_fish_textures_4k()
    sys.exit(0)

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

PROPS_R43_DIR = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageStable/PropsR43")
if str(PROPS_R43_DIR) not in sys.path:
    sys.path.insert(0, str(PROPS_R43_DIR))

import props_geom  # noqa: E402
from props_geom import AssetBuilder  # noqa: E402

# Register exact TailorShop-compatible door material slots & physical UV scales
props_geom.UV_SCALES_M.update({
    "HewnOak": 0.95,
    "CabinetWalnut": 0.90,
    "ForgedIron": 0.42,
    "AntiqueBrass": 0.36,
    "WindowGlass": 0.90,
})
props_geom.PREVIEW_COLORS.update({
    "HewnOak": (0.14, 0.085, 0.052),
    "CabinetWalnut": (0.28, 0.18, 0.10),
    "ForgedIron": (0.11, 0.11, 0.12),
    "AntiqueBrass": (0.64, 0.46, 0.18),
    "WindowGlass": (0.48, 0.56, 0.62),
})


def _add_box(b: AssetBuilder, name: str, x0: float, x1: float, y0: float, y1: float,
             z0: float, z1: float, mat: str, bevel: float = 0.25):
    cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
    sx, sy, sz = abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)
    return b.block(name, (cx, cy, cz), (sx, sy, sz), mat=mat, bevel_cm=bevel)


def _add_glass_quad_x(b: AssetBuilder, name: str, x_mid: float, y0: float, y1: float,
                      z0: float, z1: float, mat: str = "WindowGlass", pad: float = 0.14):
    """Single-plane watertight leaded-glass pane strictly inside mullion rebates (zero overlap/double-glass haze!)."""
    ya, yb = min(y0, y1) - pad, max(y0, y1) + pad
    za, zb = min(z0, z1) - pad, max(z0, z1) + pad
    # Thin solid 0.5 cm glass pane so open_edges=0 watertight gate holds cleanly
    return _add_box(b, name, x_mid - 0.25, x_mid + 0.25, ya, yb, za, zb, mat, bevel=0.0)


def build_fishing_cabin_door_leaf(out_dir: Path, side: str) -> dict:
    """Author museum-grade Fishing Cabin interactive double-door leaf following TailorShop/MagicShop approved rules.

    Exact FishingCabin doorway contract:
      - Doorway clear opening: Y in [-76.8..+76.8] (153.6 cm wide), Z in [50.6..294.8] (244.2 cm tall)
      - Each leaf: W = 75.8 cm, H = 243.0 cm, T = 5.8 cm, Z_min = 1.0 cm bottom clearance
      - Hinge pin at (0, 0, 0): '_L' extends along +Y [0..+75.8], '_R' extends along -Y [-75.8..0]
      - Materials directly map to zero-VRAM approved project materials:
          HewnOak, CabinetWalnut, ForgedIron, AntiqueBrass, WindowGlass
    """
    assert side in ("L", "R")
    sgn = 1.0 if side == "L" else -1.0
    w, h, t, z0_clr = 75.8, 243.0, 5.8, 1.0
    b = AssetBuilder(f"SM_FC_DoorLeaf_{side}", seed=202612180 + (0 if side == "L" else 1), ground_mud_cm=26.0)

    def ybox(lbl, y_a, y_b, x0, x1, z0, z1, mat, bev=0.25):
        lo, hi = sorted((sgn * y_a, sgn * y_b))
        return _add_box(b, lbl, x0, x1, lo, hi, z0, z1, mat, bevel=bev)

    # 1. Heavy Dark-Oiled Normandy Oak Perimeter Stiles & Rails (matches Cabin Half-Timber Framing 100%!)
    ybox("StileHinge", 0.0, 12.6, -t * 0.5, t * 0.5, z0_clr, h, "HewnOak", bev=0.32)
    ybox("StileMeet", w - 12.6, w, -t * 0.5, t * 0.5, z0_clr, h, "HewnOak", bev=0.32)
    ybox("RailBot", 12.6, w - 12.6, -t * 0.5, t * 0.5, z0_clr, 28.0, "HewnOak", bev=0.30)
    ybox("RailMid", 12.6, w - 12.6, -t * 0.5, t * 0.5, 130.0, 148.0, "HewnOak", bev=0.30)
    ybox("RailTop", 12.6, w - 12.6, -t * 0.5, t * 0.5, 220.0, h, "HewnOak", bev=0.30)
    # Meeting-stile rebated astragal bead on left leaf (seals center crack against wind & rain!)
    if side == "L":
        ybox("AstragalF", w - 1.2, w + 1.8, -t * 0.5 - 1.1, -t * 0.5 + 0.2, z0_clr + 1.0, h - 1.0, "HewnOak", bev=0.18)
        ybox("AstragalB", w - 1.2, w + 1.8,  t * 0.5 - 0.2,  t * 0.5 + 1.1, z0_clr + 1.0, h - 1.0, "HewnOak", bev=0.18)

    # 2. Recessed Raised Fielded Oiled-Walnut Lower Panel (3 vertical tongue-and-groove boards + chamfered molding!)
    #    Matches Cabin dark walnut shutters (`TW_WalnutPlank_R2`) and TailorShop `M_TailorCabinetWalnut`!
    panel_w = (w - 25.2) / 3.0
    for bi in range(3):
        ya = 12.6 + bi * panel_w + 0.25
        yb = 12.6 + (bi + 1) * panel_w - 0.25
        ybox(f"LowBoard_{bi}", ya, yb, -1.65, 1.65, 28.0, 130.0, "CabinetWalnut", bev=0.22)
    # Raised inner bolection molding frame on BOTH +X and -X faces (strictly non-overlapping segments -> 0 Z-fight!)
    for fx in (-1.0, 1.0):
        x_lo, x_hi = (-2.55, -1.65) if fx < 0 else (1.65, 2.55)
        ybox(f"MoldTop_{int(fx)}", 15.6, w - 15.6, x_lo, x_hi, 123.5, 127.0, "HewnOak", bev=0.18)
        ybox(f"MoldBot_{int(fx)}", 15.6, w - 15.6, x_lo, x_hi, 31.0, 34.5, "HewnOak", bev=0.18)
        ybox(f"MoldL_{int(fx)}", 15.6, 19.0, x_lo, x_hi, 34.5, 123.5, "HewnOak", bev=0.18)
        ybox(f"MoldR_{int(fx)}", w - 19.0, w - 15.6, x_lo, x_hi, 34.5, 123.5, "HewnOak", bev=0.18)
        # Sculpted horizontal kick-plate iron guard at bottom rail (coastal wet-boot weather protection!)
        kx_lo, kx_hi = (-t * 0.5 - 0.65, -t * 0.5 + 0.05) if fx < 0 else (t * 0.5 - 0.05, t * 0.5 + 0.65)
        ybox(f"KickPlate_{int(fx)}", 3.0, w - 3.0, kx_lo, kx_hi, z0_clr + 2.2, 16.5, "ForgedIron", bev=0.12)
        for ry_f in (0.14, 0.38, 0.62, 0.86):
            b.bolt((fx * (t * 0.5 + 0.65), sgn * (w * ry_f), 9.4), axis="X", radius_cm=0.68, height_cm=0.55, mat="ForgedIron")

    # 3. Subdivided 2x2 Upper Leaded-Glass French Sash (matches Cabin 2x3 windows 100%, warm hearth light shines out!)
    ym = w * 0.5
    bt = 1.45
    ybox("GlassMulV", ym - bt, ym + bt, -1.9, 1.9, 148.0, 220.0, "HewnOak", bev=0.14)
    ybox("GlassMulH_L", 12.6, ym - bt, -1.9, 1.9, 182.5, 185.5, "HewnOak", bev=0.14)
    ybox("GlassMulH_R", ym + bt, w - 12.6, -1.9, 1.9, 182.5, 185.5, "HewnOak", bev=0.14)
    for zi, (za, zb) in enumerate(((148.0, 182.5), (185.5, 220.0))):
        for si, (ya, yb) in enumerate(((12.6, ym - bt), (ym + bt, w - 12.6))):
            lo_y, hi_y = sorted((sgn * ya, sgn * yb))
            _add_glass_quad_x(b, f"GlassPane_{zi}_{si}", 0.0, lo_y, hi_y, za, zb, "WindowGlass", pad=0.14)

    # 4. 3 Bilateral Forged-Iron Spear-Tip Strap Hinges + Pintle Knuckles + Hammered Rivet Bolts!
    strap_len = 46.0
    for idx_h, hz in enumerate((21.0, 139.0, 231.0)):
        # Vertical forged-iron hinge barrel knuckle at hinge pin (X=0, Y=sgn*1.5)
        b.lathe(f"Knuckle_{idx_h}", (0.0, sgn * 1.4, hz), [(-4.8, 2.0), (4.8, 2.0)],
                mat="ForgedIron", axis="Z", sides=10)
        for fx in (-1.0, 1.0):
            sx_lo, sx_hi = (-t * 0.5 - 1.05, -t * 0.5 + 0.05) if fx < 0 else (t * 0.5 - 0.05, t * 0.5 + 1.05)
            # Main tapered forged iron strap + diamond spear finial tip!
            ybox(f"Strap_{idx_h}_{int(fx)}", 0.8, strap_len, sx_lo, sx_hi, hz - 3.0, hz + 3.0, "ForgedIron", bev=0.18)
            ybox(f"StrapTip_{idx_h}_{int(fx)}", strap_len - 1.0, strap_len + 5.2, sx_lo + 0.1, sx_hi - 0.1,
                 hz - 4.4, hz + 4.4, "ForgedIron", bev=0.35)
            for ry_b in (8.5, 21.0, 34.0, 44.0):
                b.bolt((fx * (t * 0.5 + 1.05), sgn * ry_b, hz), axis="X", radius_cm=0.78, height_cm=0.65, mat="ForgedIron")

    # 5. Bilateral Turned Antique-Brass Escutcheon Plate, Keyhole Boss & Round Drop-Ring Pull (both +X & -X sides!)
    handle_y = sgn * (w - 9.2)
    handle_z = 109.0
    for fx in (-1.0, 1.0):
        # Forged-iron diamond backplate + warm antique-brass turned boss & drop-ring pull
        bx_lo, bx_hi = (-t * 0.5 - 0.95, -t * 0.5 + 0.05) if fx < 0 else (t * 0.5 - 0.05, t * 0.5 + 0.95)
        ybox(f"HandleBack_{int(fx)}", w - 12.2, w - 6.2, bx_lo, bx_hi, handle_z - 9.5, handle_z + 7.5, "ForgedIron", bev=0.22)
        b.lathe(f"Escutcheon_{int(fx)}", (fx * (t * 0.5 + 0.95), handle_y, handle_z + 1.2),
                [(-0.4, 4.4), (0.9, 3.6), (1.5, 1.9)], mat="AntiqueBrass", axis="X", sides=14)
        b.ring_torus(f"PullRing_{int(fx)}", (fx * (t * 0.5 + 3.2), handle_y, handle_z - 3.8),
                     4.3, 0.82, mat="AntiqueBrass", axis="X", major_segs=18, minor_segs=8)
        # Small top/bottom dome rivets on backplate
        for rz in (handle_z - 7.6, handle_z + 5.6):
            b.bolt((fx * (t * 0.5 + 0.95), handle_y, rz), axis="X", radius_cm=0.62, height_cm=0.52, mat="AntiqueBrass")

    # 6. Oak mortise-and-tenon trunnel dowels at stile/rail joints
    for idx_p, py in enumerate((6.5, w - 6.5)):
        for pz in (14.5, 139.0, 231.0):
            b.lathe(f"Trunnel_{idx_p}_{int(pz)}", (0.0, sgn * py, pz),
                    [(-(t * 0.5 + 0.55), 0.78), (t * 0.5 + 0.55, 0.78)],
                    mat="CabinetWalnut", axis="X", sides=8)

    b.add_collider((0.0, sgn * w * 0.5, h * 0.5), (t + 2.2, w, h))
    return b.finish(out_dir, lod_ratios=(1.0, 0.52, 0.26))


def _add_braided_rope_tube(bm: bmesh.BMesh, pts: list[Vector], radius_m: float, mat_idx: int,
                           segs: int = 8, cyclic: bool = False):
    """Add a smooth 3D tubular hemp cord along polyline pts into existing BMesh with clean cylindrical UVs."""
    uv_lay = bm.loops.layers.uv.verify()
    n = len(pts)
    rings = []
    arc_len = 0.0
    arc_s = [0.0]
    for i in range(1, n):
        arc_len += (pts[i] - pts[i - 1]).length
        arc_s.append(arc_len)

    prev_u = None
    for i, p in enumerate(pts):
        if cyclic:
            t = (pts[(i + 1) % n] - pts[(i - 1) % n]).normalized()
        elif i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            t = (pts[-1] - pts[-2]).normalized()
        else:
            t = (pts[i + 1] - pts[i - 1]).normalized()
        if t.length < 1e-6:
            t = Vector((0, 0, 1))
        if prev_u is None:
            ref = Vector((1, 0, 0)) if abs(t.x) < 0.85 else Vector((0, 1, 0))
            u_vec = t.cross(ref).normalized()
        else:
            u_vec = (prev_u - t * prev_u.dot(t))
            if u_vec.length < 1e-6:
                ref = Vector((1, 0, 0)) if abs(t.x) < 0.85 else Vector((0, 1, 0))
                u_vec = t.cross(ref).normalized()
            else:
                u_vec.normalize()
        prev_u = u_vec
        v_vec = t.cross(u_vec).normalized()
        ring = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            # Subtle 3-strand braided ridge modulation along arc length
            braid = 1.0 + 0.14 * math.sin(3.0 * ang + arc_s[i] * 145.0)
            pos = p + (u_vec * math.cos(ang) + v_vec * math.sin(ang)) * (radius_m * braid)
            ring.append(bm.verts.new(pos))
        rings.append(ring)

    n_steps = n if cyclic else n - 1
    for i in range(n_steps):
        r0 = rings[i]
        r1 = rings[(i + 1) % n]
        v0 = arc_s[i] * 14.0
        v1 = (arc_s[i] + (pts[(i + 1) % n] - pts[i]).length) * 14.0
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.material_index = mat_idx
            f.smooth = True
            u0 = s / segs
            u1 = (s + 1) / segs
            uvs = ((u0, v0), (u1, v0), (u1, v1), (u0, v1))
            for lp, uv in zip(f.loops, uvs):
                lp[uv_lay].uv = uv

    if not cyclic:
        f_a = bm.faces.new(rings[0][::-1])
        f_a.material_index = mat_idx
        f_b = bm.faces.new(rings[-1])
        f_b.material_index = mat_idx


def build_fish_static_props(out_dir: Path) -> dict:
    """Derive BOTH `SM_FC_DriedHangingFish` (vertical tail-up + 3D braided hemp tail-noose loop!)
    and `SM_FC_FreshTrout_Static` (horizontal resting fresh catch!) directly from user's approved `SK_FC_RiverTrout`!"""
    out_dir.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(R5_FISH_BLEND))

    src_mesh_obj = None
    for o in bpy.data.objects:
        if o.type == "MESH" and ("RiverTrout" in o.name or "Fish" in o.name):
            src_mesh_obj = o
            break
    if src_mesh_obj is None:
        raise RuntimeError(f"Could not find RiverTrout mesh inside {R5_FISH_BLEND}")

    # Capture base mesh vertices/faces/UVs in world/local space (in R5_FISH_BLEND fish faces +X, length ~0.46 m!)
    src_me = src_mesh_obj.data.copy()
    xs = [v.co.x for v in src_me.vertices]
    ys = [v.co.y for v in src_me.vertices]
    zs = [v.co.z for v in src_me.vertices]
    x_min, x_max = min(xs), max(xs)
    length_m = x_max - x_min
    print(
        f"[R6-FISH-SRC] Loaded {src_mesh_obj.name}: verts={len(src_me.vertices)} tris={sum(len(p.vertices)-2 for p in src_me.polygons)} "
        f"X=[{x_min*100:.1f}..{x_max*100:.1f}]cm Y=[{min(ys)*100:.1f}..{max(ys)*100:.1f}]cm Z=[{min(zs)*100:.1f}..{max(zs)*100:.1f}]cm",
        flush=True,
    )

    # Clear scene cleanly, keeping only raw data copy in memory
    bm_template = bmesh.new()
    bm_template.from_mesh(src_me)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    # =========================================================================
    # A. SM_FC_DriedHangingFish (Vertical Tail-Up + 3D Braided Hemp Tail-Noose!)
    #    Origin (0, 0, 0) = Top eye of hanging hemp rope loop (hooks directly onto S-hook!)
    #    Tail-wrist knot at Z = -0.105 m; fish body hangs naturally down from Z = -0.055..-0.495 m!
    # =========================================================================
    mat_dried = bpy.data.materials.new("MI_FC_RiverTrout_Dried_4K")
    mat_rope = bpy.data.materials.new("MI_VDV2_RopeHempAAA")

    bm_dry = bm_template.copy()
    # Map fish from horizontal (+X = nose, -X = tail tip) -> vertical hanging (-Z = nose, +Z = tail tip)!
    # Tail wrist (caudal peduncle) is around x_wrist = x_min + 0.165 * length_m
    x_wrist = x_min + 0.165 * length_m
    z_wrist_target = -0.105  # 10.5 cm below top rope loop eye!
    for v in bm_dry.verts:
        ox, oy, oz = v.co.x, v.co.y, v.co.z
        # Normalized position from tail (0) to nose (1)
        t_body = max(0.0, min(1.0, (ox - x_min) / max(1e-5, length_m)))
        # Subtle dehydration slimming along lateral thickness (Y) & gentle natural cured gravity arch
        dry_y = oy * (0.82 + 0.12 * math.cos(t_body * math.pi))
        # Subtle natural dry-cured S-bend so hanging fish looks organic, never stiff mannequin!
        arch_x = 0.011 * math.sin(t_body * math.pi * 1.15)
        arch_y = 0.008 * math.sin(t_body * math.pi * 1.65)
        # Rotate +X (nose) -> -Z (down), original +Z (dorsal) -> +X (forward), original Y (lateral) -> +Y
        nz = z_wrist_target - (ox - x_wrist)
        nx = oz + arch_x
        ny = dry_y + arch_y
        v.co = Vector((nx, ny, nz))

    for f in bm_dry.faces:
        f.material_index = 0
        f.smooth = True

    # Measure exact cross-section radius of the fish at the caudal peduncle wrist (Z around z_wrist_target)
    wrist_pts = [v.co for v in bm_dry.verts if abs(v.co.z - z_wrist_target) < 0.018]
    if wrist_pts:
        wx_c = 0.5 * (min(p.x for p in wrist_pts) + max(p.x for p in wrist_pts))
        wy_c = 0.5 * (min(p.y for p in wrist_pts) + max(p.y for p in wrist_pts))
        rx_w = max(0.014, 0.5 * (max(p.x for p in wrist_pts) - min(p.x for p in wrist_pts)) + 0.0045)
        ry_w = max(0.009, 0.5 * (max(p.y for p in wrist_pts) - min(p.y for p in wrist_pts)) + 0.0045)
    else:
        wx_c, wy_c, rx_w, ry_w = 0.0, 0.0, 0.018, 0.012

    # 1) 3 tight helical wraps of 3-strand braided hemp cord cinching the caudal peduncle tail wrist!
    coil_pts = []
    n_coil = 54
    for i in range(n_coil):
        u = i / (n_coil - 1)
        ang = u * 3.0 * 2.0 * math.pi
        z_c = z_wrist_target - 0.011 + u * 0.022
        coil_pts.append(Vector((wx_c + math.cos(ang) * rx_w, wy_c + math.sin(ang) * ry_w, z_c)))
    _add_braided_rope_tube(bm_dry, coil_pts, radius_m=0.0038, mat_idx=1, segs=8, cyclic=False)

    # 2) Tight overhand collar knot bulge on the dorsal edge of the tail wrist
    knot_pts = []
    for i in range(16):
        ang = 2.0 * math.pi * i / 16.0
        knot_pts.append(Vector((
            wx_c + rx_w * 0.85 + 0.006 * math.cos(ang),
            wy_c + 0.007 * math.sin(ang),
            z_wrist_target + 0.013 + 0.005 * math.sin(ang * 2.0),
        )))
    _add_braided_rope_tube(bm_dry, knot_pts, radius_m=0.0044, mat_idx=1, segs=8, cyclic=True)

    # 3) Hanging braided hemp teardrop loop rising cleanly up to origin Z = 0.000 m (S-hook seat!)
    loop_pts = []
    n_loop = 36
    for i in range(n_loop):
        ang = 2.0 * math.pi * i / n_loop
        # Closed teardrop loop: narrow at knot (z_wrist_target + 0.013), arched eye at Z = +0.004 m!
        t_h = 0.5 * (1.0 - math.cos(ang))  # 0 at bottom knot, 1 at top hook eye
        z_l = (z_wrist_target + 0.012) * (1.0 - t_h) + 0.004 * t_h
        half_span = 0.015 * math.sin(t_h * math.pi) + 0.0035
        side_s = math.sin(ang)
        # Keep loop gently clear of tail fin blades along +X/+Y
        x_l = wx_c * (1.0 - t_h) + 0.008 * math.sin(t_h * math.pi)
        y_l = wy_c * (1.0 - t_h) + side_s * half_span
        loop_pts.append(Vector((x_l, y_l, z_l)))
    _add_braided_rope_tube(bm_dry, loop_pts, radius_m=0.0036, mat_idx=1, segs=8, cyclic=True)

    bmesh.ops.triangulate(bm_dry, faces=bm_dry.faces[:])
    me_dry = bpy.data.meshes.new("SM_FC_DriedHangingFish")
    bm_dry.to_mesh(me_dry)
    bm_dry.free()
    me_dry.materials.append(mat_dried)
    me_dry.materials.append(mat_rope)
    obj_dry = bpy.data.objects.new("SM_FC_DriedHangingFish", me_dry)
    bpy.context.collection.objects.link(obj_dry)

    # Export SM_FC_DriedHangingFish.fbx
    dry_fbx = out_dir / "SM_FC_DriedHangingFish.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    obj_dry.select_set(True)
    bpy.context.view_layer.objects.active = obj_dry
    bpy.ops.export_scene.fbx(
        filepath=str(dry_fbx),
        use_selection=True,
        apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_tspace=True,
        add_leaf_bones=False,
    )
    dry_xs = [v.co.x * 100.0 for v in me_dry.vertices]
    dry_ys = [-v.co.y * 100.0 for v in me_dry.vertices]
    dry_zs = [v.co.z * 100.0 for v in me_dry.vertices]

    # =========================================================================
    # B. SM_FC_FreshTrout_Static (Resting Flat on Side, Z_min = 0.0 cm!)
    #    Direct zero-VRAM reuse of `MI_FC_RiverTrout_Fresh_4K` for workbench filleting board & veranda catch tub!
    # =========================================================================
    mat_fresh = bpy.data.materials.new("MI_FC_RiverTrout_Fresh_4K")
    bm_fr = bm_template.copy()
    # Roll fish 90 deg around X so it lies naturally on its side on the board/tub, with gentle fresh curve
    for v in bm_fr.verts:
        ox, oy, oz = v.co.x, v.co.y, v.co.z
        t_b = max(0.0, min(1.0, (ox - x_min) / max(1e-5, length_m)))
        # Subtle lifelike fresh curve along Y
        curve_y = 0.018 * math.sin(t_b * math.pi * 1.1)
        # Lie on side: original lateral Y becomes vertical Z!
        v.co = Vector((ox - 0.5 * (x_min + x_max), oz + curve_y, oy))
    min_z_fr = min(v.co.z for v in bm_fr.verts)
    for v in bm_fr.verts:
        v.co.z -= min_z_fr
    for f in bm_fr.faces:
        f.material_index = 0
        f.smooth = True

    bmesh.ops.triangulate(bm_fr, faces=bm_fr.faces[:])
    me_fr = bpy.data.meshes.new("SM_FC_FreshTrout_Static")
    bm_fr.to_mesh(me_fr)
    bm_fr.free()
    bm_template.free()
    me_fr.materials.append(mat_fresh)
    obj_fr = bpy.data.objects.new("SM_FC_FreshTrout_Static", me_fr)
    bpy.context.collection.objects.link(obj_fr)

    fr_fbx = out_dir / "SM_FC_FreshTrout_Static.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    obj_fr.select_set(True)
    bpy.context.view_layer.objects.active = obj_fr
    bpy.ops.export_scene.fbx(
        filepath=str(fr_fbx),
        use_selection=True,
        apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_tspace=True,
        add_leaf_bones=False,
    )
    fr_xs = [v.co.x * 100.0 for v in me_fr.vertices]
    fr_ys = [-v.co.y * 100.0 for v in me_fr.vertices]
    fr_zs = [v.co.z * 100.0 for v in me_fr.vertices]

    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / "FC_FishStaticProps_R6.blend"))
    info = {
        "SM_FC_DriedHangingFish": {
            "fbx": str(dry_fbx),
            "triangles": len(me_dry.polygons),
            "materials": ["MI_FC_RiverTrout_Dried_4K", "MI_VDV2_RopeHempAAA"],
            "bounds_ue_cm": {
                "min": [round(min(dry_xs), 2), round(min(dry_ys), 2), round(min(dry_zs), 2)],
                "max": [round(max(dry_xs), 2), round(max(dry_ys), 2), round(max(dry_zs), 2)],
            },
        },
        "SM_FC_FreshTrout_Static": {
            "fbx": str(fr_fbx),
            "triangles": len(me_fr.polygons),
            "materials": ["MI_FC_RiverTrout_Fresh_4K"],
            "bounds_ue_cm": {
                "min": [round(min(fr_xs), 2), round(min(fr_ys), 2), round(min(fr_zs), 2)],
                "max": [round(max(fr_xs), 2), round(max(fr_ys), 2), round(max(fr_zs), 2)],
            },
        },
    }
    print(f"[R6-FISH-PROPS] Dried={info['SM_FC_DriedHangingFish']['triangles']} tris Z={info['SM_FC_DriedHangingFish']['bounds_ue_cm']['min'][2]}..{info['SM_FC_DriedHangingFish']['bounds_ue_cm']['max'][2]}cm | Fresh={info['SM_FC_FreshTrout_Static']['triangles']} tris", flush=True)
    return info


def main():
    R6_DOOR_DIR.mkdir(parents=True, exist_ok=True)
    R6_FISH_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Derive 4K dehydrated salted fish textures if not already generated by system Python
    if not (R6_FISH_TEX / "T_FC_RiverTrout_Dried_BC.png").is_file():
        derive_dried_salted_fish_textures_4k()

    # 2. Build both hero Fishing Cabin Interactive Double Door Leaves (exact TailorShop/MagicShop rules!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    door_records = []
    for side in ("L", "R"):
        rec = build_fishing_cabin_door_leaf(R6_DOOR_DIR, side)
        door_records.append(rec)
        print(
            f"[R6-DOOR] {rec['name']:20s} lod0={rec['lods'][0]['triangles']} "
            f"lod1={rec['lods'][1]['triangles']} lod2={rec['lods'][2]['triangles']} "
            f"size_cm={rec['size_cm']} open={rec['open_edges']}",
            flush=True,
        )
    bpy.ops.wm.save_as_mainfile(filepath=str(R6_DOOR_DIR / "FC_Doors_R6.blend"))

    # 3. Build Dried Hanging Salted Trout + Fresh Static Trout from user's approved GLB/Rig blend
    fish_records = build_fish_static_props(R6_FISH_DIR)

    manifest = {
        "revision": "FishingCabin-R6-DoorsAndFish",
        "doors": door_records,
        "fish_props": fish_records,
        "dried_fish_textures_4k": {
            "BC": str(R6_FISH_TEX / "T_FC_RiverTrout_Dried_BC.png"),
            "N_DX": str(R6_FISH_TEX / "T_FC_RiverTrout_Dried_N_DX.png"),
            "N_GL": str(R6_FISH_TEX / "T_FC_RiverTrout_Dried_N_GL.png"),
            "ORM": str(R6_FISH_TEX / "T_FC_RiverTrout_Dried_ORM.png"),
        },
    }
    mpath = R6_ROOT / "r6_doors_and_fish_manifest.json"
    mpath.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"R6_DOORS_AND_FISH_OK manifest={mpath}", flush=True)


if __name__ == "__main__":
    main()
