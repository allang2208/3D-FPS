"""Headless UE 5.8 Closeout Asset Optimization for BlueCrystal Monsters (Non-Nanite 3-LOD + Tight Collision).
Follows nanite-decision-rules.md Rules D/E/G/H:
  - SK_BlueCrystalSeveredHand (SkeletalMesh, 11.2k verts): Non-Nanite -> generate 3 Skeletal LODs (100% / 50% / 25%).
  - 7 Movable/Dynamic StaticMeshes (600..4,285 tris): Non-Nanite -> generate 3 Auto LODs (100% / 48% / 22%)
    and tighten over-segmented convex collision (e.g. 17 convex hulls -> 2 hulls on spider debris/shard).
  - Leaves SM_Anna_CrystalChunk_01..03 (140..200 tris, 2 hulls) untouched as Rule H (Non-Nanite, 1 LOD).
"""
from __future__ import annotations
import unreal as u

EAL = u.EditorAssetLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)

def save_asset(asset):
    asset.modify()
    ok = EAL.save_loaded_asset(asset, False)
    u.log(f"  [SAVE] {asset.get_path_name()} -> {ok}")
    if not ok:
        raise RuntimeError(f"Save failed: {asset.get_path_name()}")

# 1) SK_BlueCrystalSeveredHand -> 3 Skeletal LODs
SK_HAND_PATH = "/Game/Monsters/MineZombies/BlueCrystalKnight/SeveredHand/Meshes/SK_BlueCrystalSeveredHand"
sk_hand = EAL.load_asset(SK_HAND_PATH)
if sk_hand:
    cur_lods = int(SK_SUB.get_lod_count(sk_hand)) if SK_SUB else int(u.EditorSkeletalMeshLibrary.get_lod_count(sk_hand))
    print(f"[SK] {SK_HAND_PATH} before LODs={cur_lods}")
    if cur_lods < 3:
        # Configure LOD reduction settings cleanly for 3 LODs
        ok_gen = False
        if SK_SUB and hasattr(SK_SUB, "regenerate_lod"):
            ok_gen = bool(SK_SUB.regenerate_lod(sk_hand, 3, True))
        elif hasattr(u.EditorSkeletalMeshLibrary, "regenerate_lod"):
            ok_gen = bool(u.EditorSkeletalMeshLibrary.regenerate_lod(sk_hand, 3, True))
        new_lods = int(SK_SUB.get_lod_count(sk_hand)) if SK_SUB else int(u.EditorSkeletalMeshLibrary.get_lod_count(sk_hand))
        verts = []
        for li in range(new_lods):
            v = int(SK_SUB.get_num_verts(sk_hand, li)) if SK_SUB else int(u.EditorSkeletalMeshLibrary.get_num_verts(sk_hand, li))
            verts.append(v)
        print(f"[SK] {SK_HAND_PATH} regenerated ok={ok_gen} after LODs={new_lods} verts={verts}")
        if new_lods >= 3:
            save_asset(sk_hand)

# 2) 7 Movable StaticMeshes -> 3 Auto LODs + tight collision
SM_SPECS = [
    # (asset_path, lod_percents, col_mode)  col_mode: "box", "convex2", "keep"
    ("/Game/Monsters/MineZombies/BlueCrystalKnight/Props/SM_Anna_LeftArmStump",            (1.0, 0.50, 0.25), "box"),
    ("/Game/Monsters/MineZombies/BlueCrystalKnight/Props/SM_Anna_SwordCrystalCorruption",  (1.0, 0.48, 0.22), "box"),
    ("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Props/SM_BlueCrystalSpider_Debris",  (1.0, 0.48, 0.22), "convex2"),
    ("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Props/SM_BlueCrystalSpider_Shard",   (1.0, 0.48, 0.22), "convex2"),
    ("/Game/Monsters/MineZombies/BlueCrystalResearcher/Props/SM_CrystalResearcher_HeadDebris", (1.0, 0.48, 0.22), "convex2"),
    ("/Game/Monsters/MineZombies/BlueCrystalResearcher/Props/SM_CrystalResearcher_Needle", (1.0, 0.48, 0.22), "box"),
    ("/Game/Monsters/MineZombies/BlueCrystalResearcher/Props/SM_CrystalResearcher_VeinSpike",  (1.0, 0.48, 0.22), "keep"),
]

for sm_path, percents, col_mode in SM_SPECS:
    sm = EAL.load_asset(sm_path)
    if not sm:
        print(f"[WARN] Missing StaticMesh: {sm_path}")
        continue
    before_lods = int(sm.get_num_lods())
    before_tris = [int(sm.get_num_triangles(i)) for i in range(before_lods)]

    # Ensure Non-Nanite explicitly
    ns = sm.get_editor_property("nanite_settings")
    if ns and ns.get_editor_property("enabled"):
        ns.set_editor_property("enabled", False)
        sm.set_editor_property("nanite_settings", ns)

    # Set 3 Auto LODs with explicit distance screen sizes
    opts = u.StaticMeshReductionOptions()
    opts.auto_compute_lod_screen_size = False
    screens = (1.0, 0.32, 0.12)
    opts.reduction_settings = [
        u.StaticMeshReductionSettings(percent_triangles=float(pct), screen_size=float(scr))
        for pct, scr in zip(percents, screens)
    ]

    lod_count_ret = SM_SUB.set_lods(sm, opts)

    # Tighten collision primitives if requested
    if col_mode in ("box", "convex2"):
        SM_SUB.remove_collisions(sm)
        if col_mode == "box":
            SM_SUB.add_simple_collisions(sm, u.ScriptingCollisionShapeType.BOX)
        else:
            SM_SUB.set_convex_decomposition_collisions(sm, 2, 16, 100000)

    after_lods = int(SM_SUB.get_lod_count(sm))
    after_tris = [int(sm.get_num_triangles(i)) for i in range(after_lods)]
    bs = sm.get_editor_property("body_setup")
    prims = -1
    if bs:
        agg = bs.get_editor_property("agg_geom")
        if agg:
            prims = (
                len(agg.get_editor_property("sphere_elems"))
                + len(agg.get_editor_property("box_elems"))
                + len(agg.get_editor_property("sphyl_elems"))
                + len(agg.get_editor_property("convex_elems"))
            )
    u.log(f"[SM] {sm_path.split('/')[-1]:36s} | ret={lod_count_ret} LODs {before_lods}->{after_lods} tris {before_tris}->{after_tris} | prims={prims}")
    save_asset(sm)

u.log("[DONE CLOSEOUT ASSET LOD & COLLISION UPGRADE]")
