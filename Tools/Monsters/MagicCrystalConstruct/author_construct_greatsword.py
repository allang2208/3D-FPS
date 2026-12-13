"""Blender 5.1 Photorealistic Dark-Fantasy Crystal Greatsword Sculptor for Boss 「魔晶构造体」 Phase 2.

Produces `SM_MagicCrystalConstruct_Greatsword` (+0.0 MB new texture VRAM; reuses approved
`M_BlueCrystalKnight_Crystal` & `M_BlueCrystalSpider_HostRock` + UE5 Fade material for airborne fade-in!):
  - Total length: 340 cm (Pivot at hilt-guard balance point Z=0; Blade extends Z = 0..+265 cm, Hilt Z = -75..0 cm)
  - Cutting edges face +X / -X (broad beveled quartz blade width +-24 cm -> +-3 cm tip);
    flat crystal facets face +Y / -Y (thick diamond fuller cross-section +-8.5 cm)
  - Faceted double-edged raw sapphire greatsword blade with recessed central fuller, asymmetric crystal fracture
    serrations along the upper spine, jagged basalt-and-sapphire winged crossguard, segmented rock-crystal grip,
    and faceted diamond-crystal pommel!
  - Watertight (`open_edges = 0`), full 4-channel Vertex Colors (`Col`: R=ridge wear, G=BVH crevice AO,
    B=crystal tip/facet highlight, A=rock-crystal junction staining), world-scale box UVs, 3 clean LODs (LOD0/1/2)!

Run:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python-exit-code 1 ^
      --python D:/FPS3D/FPSGAME/Tools/Monsters/MagicCrystalConstruct/author_construct_greatsword.py
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

_SELF_DIR = str(Path(__file__).resolve().parent)
if _SELF_DIR not in sys.path:
    sys.path.insert(0, _SELF_DIR)

from author_construct_master import (
    EXP_PROP_DIR,
    MASTER_DIR,
    MAT_CRY,
    MAT_ROCK,
    PROD_DIR,
    add_crystal_cluster_with_buds,
    add_geological_quartz_spire,
    add_quarry_basalt_slab,
    bmesh_to_object,
    clamp,
    create_preview_materials,
    export_static_lods,
    finalize_geological_bmesh,
)


def add_lofted_crystal_blade(bm: bmesh.types.BMesh, rng: random.Random, mat_idx: int = 1):
    """Build a razor-beveled, fuller-grooved, faceted dark-fantasy sapphire greatsword blade (Z = 6..265 cm)."""
    # Allocate custom float layers BEFORE creating BMVerts so vert references stay valid!
    lr = bm.verts.layers.float.get("vc_r") or bm.verts.layers.float.new("vc_r")
    lg = bm.verts.layers.float.get("vc_g") or bm.verts.layers.float.new("vc_g")
    lb = bm.verts.layers.float.get("vc_b") or bm.verts.layers.float.new("vc_b")
    la = bm.verts.layers.float.get("vc_a") or bm.verts.layers.float.new("vc_a")
    # 12-vertex symmetric hexagonal+fuller cross-section per Z station:
    # (x_edge, y_thick) around perimeter CCW so faces are watertight and sharp!
    # Stations: (z_cm, half_width_x, half_thick_y, fuller_indent_y, facet_jitter)
    stations = [
        (  6.0, 21.5, 8.2, 2.2, 0.25),
        ( 22.0, 23.0, 8.6, 2.5, 0.35),
        ( 52.0, 24.2, 8.8, 2.8, 0.45),
        ( 90.0, 22.8, 8.2, 2.6, 0.50),
        (132.0, 21.0, 7.6, 2.3, 0.55),
        (172.0, 18.8, 6.8, 1.9, 0.50),
        (206.0, 15.2, 5.6, 1.3, 0.40),
        (234.0, 10.2, 4.1, 0.5, 0.28),
        (254.0,  4.4, 2.0, 0.0, 0.12),
    ]

    rings = []
    for si, (z, wx, ty, fi, jit) in enumerate(stations):
        # Asymmetric slight crystalline bevel flare along blade length (never cartoonishly uniform!)
        jx_l = rng.uniform(-jit, jit) * 1.4
        jx_r = rng.uniform(-jit, jit) * 1.4
        # 12-point sharp-edged blade cross-section:
        # +X cutting edge -> front bevel -> ridge -> fuller valley -> ridge -> back bevel -> -X edge -> mirror
        ring_xy = [
            ( wx + jx_r,         0.0),                     # 0: +X razor cutting edge
            ( wx * 0.68,         ty * 0.62),               # 1: +X/+Y primary bevel
            ( wx * 0.28,         ty),                      # 2: +Y upper ridge
            ( 0.0,               max(0.8, ty - fi)),       # 3: +Y central fuller groove
            (-wx * 0.28,         ty),                      # 4: +Y lower ridge
            (-wx * 0.68,         ty * 0.62),               # 5: -X/+Y primary bevel
            (-wx + jx_l,         0.0),                     # 6: -X razor cutting edge
            (-wx * 0.68,        -ty * 0.62),               # 7: -X/-Y primary bevel
            (-wx * 0.28,        -ty),                      # 8: -Y lower ridge
            ( 0.0,              -max(0.8, ty - fi)),       # 9: -Y central fuller groove
            ( wx * 0.28,        -ty),                      # 10: -Y upper ridge
            ( wx * 0.68,        -ty * 0.62),               # 11: +X/-Y primary bevel
        ]
        r_verts = [bm.verts.new(Vector((x, y, z))) for (x, y) in ring_xy]
        rings.append(r_verts)

    n_seg = len(rings[0])
    # Stitch side faces
    for si in range(len(rings) - 1):
        r0, r1 = rings[si], rings[si + 1]
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
            f.material_index = mat_idx
            f.smooth = False  # Crisp faceted quartz planes!

    # Cap bottom tang cleanly (watertight!)
    v_bot = bm.verts.new(Vector((0.0, 0.0, 2.0)))
    for k in range(n_seg):
        kn = (k + 1) % n_seg
        f = bm.faces.new((rings[0][kn], rings[0][k], v_bot))
        f.material_index = mat_idx
        f.smooth = False

    # Faceted chisel tip point at Z = 266 cm
    v_tip = bm.verts.new(Vector((0.0, 0.0, 266.0)))
    for k in range(n_seg):
        kn = (k + 1) % n_seg
        f = bm.faces.new((rings[-1][k], rings[-1][kn], v_tip))
        f.material_index = mat_idx
        f.smooth = False

    # Set crystal vertex colors on blade faces (tip highlight + razor edge boost!)
    all_blade_v = [v for r in rings for v in r] + [v_bot, v_tip]
    for v in all_blade_v:
        t_z = clamp((v.co.z - 6.0) / 260.0)
        is_edge = abs(v.co.y) < 0.5 and abs(v.co.x) > 3.0
        v[lr] = clamp(0.45 + 0.50 * t_z + (0.20 if is_edge else 0.0))
        v[lg] = clamp(0.42 + 0.52 * t_z)
        v[lb] = clamp(0.55 + 0.45 * (t_z ** 0.75) + (0.25 if is_edge else 0.0))
        v[la] = clamp((1.0 - t_z) ** 2.6) * 0.72  # Subtle mineral root crust near crossguard!


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 0.01

    rng = random.Random(202612095)
    mats = create_preview_materials()
    bm = bmesh.new()

    # 1. Core Faceted Sapphire Greatsword Blade (Z = 6..266 cm)
    add_lofted_crystal_blade(bm, rng, mat_idx=1)

    # 2. Erupting Lateral Quartz Blade-Spine Fangs & Central Fuller Crystal Crown (realistic dark-fantasy raw crystal!)
    blade_crystals = [
        # Ricasso crystal shards flanking the lower blade
        (Vector(( 16.0,  0.0,  22.0)), Vector(( 0.48,  0.06, 0.87)), 7.2, 46.0, 2),
        (Vector((-16.0,  0.0,  24.0)), Vector((-0.46, -0.05, 0.88)), 7.0, 44.0, 2),
        (Vector((  0.0,  7.5,  30.0)), Vector(( 0.04,  0.22, 0.97)), 6.0, 42.0, 1),
        (Vector((  0.0, -7.5,  30.0)), Vector((-0.04, -0.22, 0.97)), 6.0, 42.0, 1),
        # Mid-blade jagged sapphire fracture serrations
        (Vector(( 18.5,  0.0,  76.0)), Vector(( 0.34,  0.04, 0.94)), 5.8, 36.0, 1),
        (Vector((-18.5,  0.0,  94.0)), Vector((-0.36, -0.04, 0.93)), 5.4, 34.0, 1),
        (Vector(( 16.2,  0.0, 138.0)), Vector(( 0.30,  0.02, 0.95)), 4.6, 28.0, 1),
        (Vector((-15.0,  0.0, 158.0)), Vector((-0.28, -0.03, 0.96)), 4.2, 24.0, 1),
    ]
    for bpos, dvec, rad, ln, nb in blade_crystals:
        add_crystal_cluster_with_buds(
            bm, bpos, dvec, rad, ln, rng, bone_id=0, n_buds=nb, recess_cm=5.0, mat_idx=1,
            double_terminated=False, root_crust_strength=0.45,
        )

    # 3. Rugged Fractured Quarry Basalt Crossguard Collar & Winged Crystal Quillons (Z = -6..+16 cm, X = +-44 cm)
    add_quarry_basalt_slab(bm, Vector((  0.0,  0.0,  4.0)), Vector((24.0, 12.5, 11.5)), Matrix.Identity(3), rng, bone_id=0, subdiv=4, disp_amp=0.18, mat_idx=0)
    for sx in (-1.0, 1.0):
        # Angular basalt quillon arms swept slightly upward toward blade
        add_quarry_basalt_slab(
            bm, Vector((sx * 24.0, 0.0, 8.0)), Vector((15.0, 9.5, 8.2)),
            Matrix.Rotation(math.radians(sx * -20.0), 3, "Y"), rng, bone_id=0, subdiv=3, disp_amp=0.19, mat_idx=0,
        )
        # Swept sapphire crystal quillon horns
        add_geological_quartz_spire(
            bm, Vector((sx * 26.0, 0.0, 10.0)), Vector((sx * 0.84, 0.0, 0.54)).normalized(),
            8.4, 38.0, rng, bone_id=0, recess_cm=8.0, sides=6, taper=0.78, mat_idx=1,
        )
        add_geological_quartz_spire(
            bm, Vector((sx * 22.0, 0.0,  2.0)), Vector((sx * 0.88, 0.0, -0.46)).normalized(),
            5.8, 24.0, rng, bone_id=0, recess_cm=6.0, sides=6, taper=0.76, mat_idx=1,
        )

    # Central crossguard faceted crystal core jewel on both flat faces (+Y / -Y)
    for sy in (-1.0, 1.0):
        add_geological_quartz_spire(
            bm, Vector((0.0, sy * 9.5, 5.0)), Vector((0.0, sy, 0.15)).normalized(),
            7.5, 16.0, rng, bone_id=0, recess_cm=4.0, sides=6, taper=0.68, mat_idx=1,
        )

    # 4. Chiseled Basalt & Embedded Crystal Grip (Z = -60..-4 cm) + Diamond Crystal Pommel (Z = -78..-56 cm)
    for gi, z_seg in enumerate((-14.0, -28.0, -42.0, -54.0)):
        r_x = 7.4 - gi * 0.35
        r_y = 6.2 - gi * 0.25
        add_quarry_basalt_slab(
            bm, Vector((0.0, 0.0, z_seg)), Vector((r_x, r_y, 8.5)),
            Matrix.Rotation(math.radians(18.0 * gi), 3, "Z"), rng, bone_id=0, subdiv=3, disp_amp=0.16, mat_idx=0,
        )
    # Pommel basalt collar + double-terminated inverted sapphire pommel spike
    add_quarry_basalt_slab(bm, Vector((0.0, 0.0, -60.0)), Vector((11.5, 9.5, 7.5)), Matrix.Identity(3), rng, bone_id=0, subdiv=3, disp_amp=0.17, mat_idx=0)
    add_geological_quartz_spire(
        bm, Vector((0.0, 0.0, -61.0)), Vector((0.0, 0.0, -1.0)),
        9.2, 24.0, rng, bone_id=0, recess_cm=6.0, sides=6, taper=0.74, mat_idx=1,
    )

    finalize_geological_bmesh(
        bm, rock_mat_idx=0, cry_mat_idx=1, vortex_mat_idx=-1,
        rock_uv_scale_cm=55.0, cry_uv_scale_cm=65.0, bake_rock_bvh=True,
    )
    open_edges = sum(1 for e in bm.edges if len(e.link_faces) < 2)
    obj = bmesh_to_object("SM_MagicCrystalConstruct_Greatsword", bm, [mats[MAT_ROCK], mats[MAT_CRY]])
    bm.free()

    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    lods = export_static_lods(obj, EXP_PROP_DIR, "SM_MagicCrystalConstruct_Greatsword", lod_ratios=(0.50, 0.24))

    blend_path = MASTER_DIR / "MagicCrystalConstruct_Greatsword.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    info = {
        "name": obj.name,
        "open_edges": open_edges,
        "dims_cm": [round(max(xs) - min(xs), 1), round(max(ys) - min(ys), 1), round(max(zs) - min(zs), 1)],
        "min_z": round(min(zs), 2),
        "max_z": round(max(zs), 2),
        "lods": lods,
        "blend": str(blend_path),
    }
    manifest_path = PROD_DIR / "greatsword_manifest.json"
    manifest_path.write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[GREATSWORD COMPLETE]", json.dumps(info, ensure_ascii=False))


if __name__ == "__main__":
    main()
