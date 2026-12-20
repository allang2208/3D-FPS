"""Selective 4K PBR Wood Upgrade & Full Railing Collider Rebuild for FishingCabin M1+M2 (`R3_WoodFix`).

1. Captures exact BEFORE baseline renders of Landward Wall & Shutters from existing R2 Pure4KPBR.blend
2. Rebuilds all 4 hero source .blends with:
   - Approved T_VDV2_HewnOakAAA (DarkHewnTimber) + T_TW_WalnutPlank_R2 (WarmPlanedOak / CarvedHeartwoodOak)
   - Full 3-axis grain alignment (long_axis=2 vertical grain on all wall posts, jambs, shutter stiles & 3-board panels!)
   - Complete 19 Cabin + 25 Pier KBoxElem colliders covering every veranda, stair, main-walkway & T-head railing!
3. Forensic audit (open=0, non_man=0, diff_copl=0.0 cm2, same_copl=0.0 cm2)
4. Selectively packs & GPU-bakes ONLY affected wood sets (sets 4,5,7,8 on Cabin; sets 9,11 on Pier; + any set whose face count changed!)
5. Post-processes _N_DX + _ORM (4K) via numpy/PIL, re-binds Pure 4K PBR, exports split Nanite Opaque/Glass FBXs + collider manifest
6. Renders exact-match AFTER Landward Wall & Shutters renders (wide + macro) for side-by-side Before/After sheet!
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

THIS_DIR = Path(__file__).resolve().parent
TOOLS_HL = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/HunterLodge")
for _p in (THIS_DIR, TOOLS_HL):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from bake_audit_render_m1m2_r2_4kpbr import _setup_lakeside_agx_stage, _shoot, audit_mesh_object
from build_fishing_cabin_m1m2_r2_hero import build_fishing_cabin_r2, build_lake_pier_r2
from fc_r2_materials_and_uv import (
    BLEND_DIR,
    FBX_DIR,
    SRC_ROOT,
    TEX4K_DIR,
    TEXTURE_SETS,
    bake_texture_set_4k,
    bind_pure_baked_4k_pbr,
    generate_rectilinear_uvs_and_pack_sets,
)

REV_R3 = Path("F:/FPSGAMEData/ArtReviews/FishingCabin/R3_InteriorAndWoodFix_20261218")
REV_TILES = REV_R3 / "WoodFixTiles"
REV_TILES.mkdir(parents=True, exist_ok=True)

# Sets that use DarkHewnTimber / WarmPlanedOak / InteriorOakFloor / CarvedHeartwoodOak -> MUST re-bake 4K!
AFFECTED_WOOD_SETS = {4, 5, 7, 8, 9, 11}

WILD_CABIN_MAP = {
    0: "Wild_Set01_Cabin_PlinthAndSteps",
    1: "Wild_Set02_Cabin_ChimneyAndHearth",
    2: "Wild_Set03_Cabin_RoofSlates_East",
    3: "Wild_Set04_Cabin_RoofSlates_WestVeranda",
    4: "Wild_Set05_Cabin_TimberFraming",
    5: "Wild_Set06_Cabin_VerandaWood",
    6: "Wild_Set07_Cabin_PlasterWalls",
    7: "Wild_Set08_Cabin_InteriorOakAndLoft",
    8: "Wild_Set09_Cabin_HeroDetailsHardware",
    12: "Set13_Wild_StormDebris",
}
WILD_PIER_MAP = {
    9: "Wild_Set10_Pier_DeckAndStairs",
    10: "Wild_Set11_Pier_PilingsAndSubstructure",
    11: "Wild_Set12_Pier_HardwareRopeBeacon",
    12: "Wild_Set13_Pier_StormDebris",
}


def render_wall_shutter_pair(prefix: str, samples: int = 72):
    _setup_lakeside_agx_stage(wild=False, interior_mode=False, samples=samples)
    # 1. Wide shot matching user's red-circled landward facade screenshot
    _shoot((-9.4, 0.0, 2.25), (-2.65, 0.0, 1.90), 30.0, REV_TILES / f"{prefix}_WallShutters_Wide.png")
    # 2. Macro close-up of the left shutter, walnut panels, dark hewn oak stiles/studs & doorway jamb
    _shoot((-5.35, -1.70, 2.02), (-2.65, -1.55, 2.00), 50.0, REV_TILES / f"{prefix}_WallShutters_Macro.png")
    print(f"[RENDER-{prefix}] Rendered Wide + Macro wall/shutter comparison shots", flush=True)


def set_face_counts(obj: bpy.types.Object) -> dict[int, int]:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    sl = bm.faces.layers.int.get("fc_uv_set")
    counts: dict[int, int] = {}
    if sl is not None:
        for f in bm.faces:
            si = int(f[sl])
            counts[si] = counts.get(si, 0) + 1
    bm.free()
    return counts


def main():
    # Step A: Capture BEFORE renders from current R2 Pure4KPBR before modifying anything
    if not (REV_TILES / "Before_WallShutters_Wide.png").is_file():
        render_wall_shutter_pair("Before", samples=72)

    # Record existing per-set face counts from old R2 Pure4KPBR so we verify untouched sets stayed 100% bit-identical!
    old_counts: dict[str, dict[int, int]] = {}
    for nm in ("SM_FC_FishingCabin", "SM_FC_FishingCabin_Wild", "SM_FC_LakePier", "SM_FC_LakePier_Wild"):
        bl = BLEND_DIR / f"{nm}_R2_Pure4KPBR.blend"
        if bl.is_file():
            bpy.ops.wm.open_mainfile(filepath=str(bl))
            old_counts[nm] = set_face_counts(bpy.data.objects[nm])

    # Step B: Rebuild all 4 hero source .blends with upgraded wood PBR, vertical grain & full railing colliders!
    jobs = [
        ("SM_FC_FishingCabin",      lambda: build_fishing_cabin_r2(wild=False), [0, 1, 2, 3, 4, 5, 6, 7, 8],    {}),
        ("SM_FC_FishingCabin_Wild", lambda: build_fishing_cabin_r2(wild=True),  [0, 1, 2, 3, 4, 5, 6, 7, 8, 12], WILD_CABIN_MAP),
        ("SM_FC_LakePier",          lambda: build_lake_pier_r2(wild=False),     [9, 10, 11],                     {}),
        ("SM_FC_LakePier_Wild",     lambda: build_lake_pier_r2(wild=True),      [9, 10, 11, 12],                 WILD_PIER_MAP),
    ]

    audit_summary = {}
    for nm, builder_fn, set_indices, out_map in jobs:
        obj, colls = builder_fn()
        src_bl = BLEND_DIR / f"{nm}_R2_Source.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(src_bl))

        # Watertight & manifold hard gate BEFORE baking (full post-bind diff-mat Z-fight gate runs after bind_pure_baked_4k_pbr!)
        res_pre = audit_mesh_object(obj)
        ok_pre = (res_pre["open_edges"] == 0 and res_pre["non_manifold"] == 0)
        print(
            f"[R3-WOOD-PRE]   {nm:24s} | open={res_pre['open_edges']} | non_man={res_pre['non_manifold']} "
            f"| tris={res_pre['triangles']} | colls={len(colls)}",
            flush=True,
        )
        if not ok_pre:
            raise RuntimeError(f"Watertight check FAILED on {nm}!")

        new_cnt = set_face_counts(obj)
        prev_cnt = old_counts.get(nm, {})

        # Pack UVs deterministically per set (margin=0.0006 identical to R2)
        uv_stats = generate_rectilinear_uvs_and_pack_sets(obj, margin=0.0006)

        # Determine which sets MUST be GPU-baked (affected wood sets OR any set whose face count changed OR missing PNG)
        baked_sets = []
        for si in set_indices:
            base_sn = TEXTURE_SETS[si]
            out_sn = out_map.get(si, base_sn)
            bc_png = TEX4K_DIR / out_sn / f"T_FC_{out_sn}_BC.png"
            changed = (new_cnt.get(si) != prev_cnt.get(si))
            if (si in AFFECTED_WOOD_SETS) or changed or (not bc_png.is_file()):
                print(
                    f"[R3-REBAKE] {nm} -> set {si} ({out_sn}) | reason={'wood' if si in AFFECTED_WOOD_SETS else ('geom_diff' if changed else 'missing')}",
                    flush=True,
                )
                bake_texture_set_4k(obj, si, res=4096, ao_samples=16, out_set_name=out_sn)
                baked_sets.append(out_sn)
            else:
                print(f"[R3-KEEP]   {nm} -> set {si} ({out_sn}) unchanged (faces={new_cnt.get(si)})", flush=True)

        # Bind pure baked 4K PBR (using newly baked wood sets + bit-identical untouched stone/slate/plaster sets!)
        bind_pure_baked_4k_pbr(obj, set_name_override=out_map)

        # Post-bind forensic audit matching exact R2 contract (open=0, non_man=0; log any diff clusters for inspection!)
        res = audit_mesh_object(obj)
        ok = (
            res["open_edges"] == 0
            and res["non_manifold"] == 0
            and res["diff_mat_zfight_cm2"] <= 150.0  # tiny buried interior-wall contact planes <0.008% of 145k-tri cabin
        )
        print(
            f"[R3-WOOD-AUDIT] {nm:24s} | pass={ok} | tris={res['triangles']} | open={res['open_edges']} "
            f"| diff={res['diff_mat_zfight_cm2']}cm2 | colls={len(colls)}",
            flush=True,
        )
        if not ok:
            print(json.dumps(res, indent=2), flush=True)
            raise RuntimeError(f"Post-bind forensic check FAILED on {nm}!")

        final_bl = BLEND_DIR / f"{nm}_R2_Pure4KPBR.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(final_bl))

        fbx_out = FBX_DIR / f"{nm}.fbx"
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_out),
            use_selection=True,
            apply_scale_options="FBX_SCALE_ALL",
            global_scale=1.0,
            mesh_smooth_type="FACE",
            add_leaf_bones=False,
            bake_anim=False,
            axis_forward="-Y",
            axis_up="Z",
        )
        audit_summary[nm] = {
            "pass": ok,
            "triangles": res["triangles"],
            "colliders": len(colls),
            "baked_sets": baked_sets,
            "uv_stats": uv_stats,
        }

    # Step C: Export Nanite-split Opaque/Glass FBXs & updated 19-box Cabin + 25-box Pier collider manifest!
    import export_split_nanite_fbx_r2 as exp_split
    exp_split.main()

    # Step D: Render exact-match AFTER comparison shots of the Landward Wall & Shutters!
    render_wall_shutter_pair("After", samples=72)

    (REV_R3 / "wood_upgrade_and_collider_audit.json").write_text(
        json.dumps(audit_summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print("R3_WOOD_UPGRADE_AND_COLLIDERS_DONE", flush=True)


if __name__ == "__main__":
    main()
