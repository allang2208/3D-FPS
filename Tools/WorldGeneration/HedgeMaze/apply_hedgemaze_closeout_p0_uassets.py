"""UE 5.8 HedgeMaze Closeout P0 Asset Hardening Script (NullRHI).

Applies every verified P0 .uasset performance & Nanite/LOD rule fix strictly inside
this session's Hedge Maze deliverables (zero sibling files touched!):

1. Category C (POM) compliance + 3-level Auto-LOD:
   - SM_HM_CampTerrain (195,200 tris, M_HM_CampMudGround POM) -> Non-Nanite, 3 LODs (100% / 45% / 18%), preserves LOD0 complex collision.
   - SM_HM_V6_FlagstonePaving (13,984 tris, M_HM_V6_FlagstoneRelief POM) -> Disable Nanite (was violating Cat C!), 3 LODs (100% / 45% / 18%), preserves LOD0 complex collision.
2. Category E / G Non-Nanite active assets missing LODs -> 3-level Auto-LOD:
   - SM_HM_V18_RisingGate_Grille (13,556 tris, Movable portcullis) -> 3 LODs (100% / 48% / 20%)
   - SM_HM_V18_RisingGate_FloorSlot (1,364 tris) -> 3 LODs (100% / 48% / 20%)
   - SM_HM_V18_GardenSoilBed_A / B / C (2,496 tris x 376 HISM instances) -> 3 LODs (100% / 45% / 18%), preserves LOD0 complex collision.
   - Theme #1 non-Meshy misc 5 props (1.26K-4.36K):
     SM_HM_T1_GothicCryptBrazier, SM_HM_T1_IronCandelabra, SM_HM_T1_VotiveCandleCluster,
     SM_HM_T1_GraveIronFence_280, SM_HM_T1_GothicGraveCross -> 3 LODs (100% / 48% / 20%).
3. Category A high-poly pure Opaque architectural arch -> Enable Nanite:
   - SM_HM_V11_BotanicalVineArch (103,101 tris, M_HM_V11_NaturalVineBark opaque, ~65 HISM instances)
     -> Nanite=True, fallback_percent_triangles=0.15 (companion Masked foliage SM_HM_V11_BotanicalVineArch_Ivy stays Non-Nanite + 4 LODs!).
4. Static level hygiene on /Game/GameMaps/Design/L_HedgeMaze_Subject:
   - Disable visible_in_ray_tracing and affect_distance_field_lighting on small (<350 cm) static mesh components (52 components) & save map cleanly.
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

lib = u.EditorAssetLibrary
sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
MAP_PATH = "/Game/GameMaps/Design/L_HedgeMaze_Subject"
RECEIPT_PATH = Path("d:/FPS3D/FPSGAME/Work/HedgeMazeCamp/closeout_p0_uasset_receipt.json")

LOD3_TERRAIN_SOIL = [
    (1.00, 1.00),
    (0.45, 0.38),
    (0.18, 0.14),
]

LOD3_PROPS = [
    (1.00, 1.00),
    (0.48, 0.36),
    (0.20, 0.14),
]

NON_NANITE_LOD3_TARGETS = [
    # (asset_path, lod_spec, force_nanite_off)
    ("/Game/Dungeons/HedgeMaze/MeshesV6/SM_HM_CampTerrain",               LOD3_TERRAIN_SOIL, True),
    ("/Game/Dungeons/HedgeMaze/MeshesV6/SM_HM_V6_FlagstonePaving",        LOD3_TERRAIN_SOIL, True),
    ("/Game/Dungeons/HedgeMaze/MeshesV18/SM_HM_V18_RisingGate_Grille",    LOD3_PROPS,        True),
    ("/Game/Dungeons/HedgeMaze/MeshesV18/SM_HM_V18_RisingGate_FloorSlot", LOD3_PROPS,        True),
    ("/Game/Dungeons/HedgeMaze/MeshesV18/SM_HM_V18_GardenSoilBed_A",      LOD3_TERRAIN_SOIL, True),
    ("/Game/Dungeons/HedgeMaze/MeshesV18/SM_HM_V18_GardenSoilBed_B",      LOD3_TERRAIN_SOIL, True),
    ("/Game/Dungeons/HedgeMaze/MeshesV18/SM_HM_V18_GardenSoilBed_C",      LOD3_TERRAIN_SOIL, True),
    ("/Game/Dungeons/HedgeMaze/MeshesTheme01/SM_HM_T1_GothicCryptBrazier",LOD3_PROPS,        True),
    ("/Game/Dungeons/HedgeMaze/MeshesTheme01/SM_HM_T1_IronCandelabra",    LOD3_PROPS,        True),
    ("/Game/Dungeons/HedgeMaze/MeshesTheme01/SM_HM_T1_VotiveCandleCluster",LOD3_PROPS,       True),
    ("/Game/Dungeons/HedgeMaze/MeshesTheme01/SM_HM_T1_GraveIronFence_280",LOD3_PROPS,        True),
    ("/Game/Dungeons/HedgeMaze/MeshesTheme01/SM_HM_T1_GothicGraveCross",  LOD3_PROPS,        True),
]

NANITE_ENABLE_TARGETS = [
    # Pure Opaque 103K carved vine-wood arch (~65 HISM instances) — companion Masked Ivy stays Non-Nanite + 4 LODs!
    ("/Game/Dungeons/HedgeMaze/MeshesV11/SM_HM_V11_BotanicalVineArch", 0.15),
]


def read_lod_tris(sm: u.StaticMesh) -> list[int]:
    n = int(sm_sub.get_lod_count(sm))
    out = []
    for i in range(n):
        try:
            out.append(int(sm.get_num_triangles(i)))
        except Exception:
            out.append(int(sm_sub.get_number_tris(sm, i)))
    return out


def apply_auto_lods(sm: u.StaticMesh, spec: list[tuple[float, float]]):
    opts = u.StaticMeshReductionOptions()
    opts.auto_compute_lod_screen_size = False
    settings = []
    for pct, ss in spec:
        s = u.StaticMeshReductionSettings()
        s.percent_triangles = float(pct)
        s.screen_size = float(ss)
        settings.append(s)
    opts.reduction_settings = settings
    sm_sub.set_lods(sm, opts)


def main():
    receipt = {"lod_updates": [], "nanite_updates": [], "level_cleanup": {}}

    for ap, spec, force_off in NON_NANITE_LOD3_TARGETS:
        sm = u.load_asset(ap)
        if not isinstance(sm, u.StaticMesh):
            raise RuntimeError(f"Missing StaticMesh: {ap}")

        before_ns = sm.get_editor_property("nanite_settings")
        before_nanite = bool(before_ns.enabled) if before_ns else False
        before_lods = read_lod_tris(sm)

        if force_off and before_ns is not None and bool(before_ns.enabled):
            before_ns.enabled = False
            if hasattr(sm_sub, "set_nanite_settings"):
                sm_sub.set_nanite_settings(sm, before_ns, apply_changes=True)
            else:
                sm.set_editor_property("nanite_settings", before_ns)

        apply_auto_lods(sm, spec)
        sm.modify()
        lib.save_loaded_asset(sm, False)

        after_ns = sm.get_editor_property("nanite_settings")
        after_nanite = bool(after_ns.enabled) if after_ns else False
        after_lods = read_lod_tris(sm)
        entry = {
            "asset": ap,
            "nanite_before": before_nanite,
            "nanite_after": after_nanite,
            "lods_before": before_lods,
            "lods_after": after_lods,
        }
        receipt["lod_updates"].append(entry)
        print(f"[P0-LOD] {ap.split('/')[-1]:34s} | N:{before_nanite}->{after_nanite} | LODs:{before_lods} -> {after_lods}")

    for ap, fb_pct in NANITE_ENABLE_TARGETS:
        sm = u.load_asset(ap)
        if not isinstance(sm, u.StaticMesh):
            raise RuntimeError(f"Missing StaticMesh: {ap}")

        ns = sm.get_editor_property("nanite_settings")
        before_nanite = bool(ns.enabled)
        before_lods = read_lod_tris(sm)
        ns.enabled = True
        try:
            ns.fallback_percent_triangles = float(fb_pct)
        except Exception:
            pass
        try:
            ns.set_editor_property("fallback_target", u.NaniteFallbackTarget.PERCENT_TRIANGLES)
        except Exception:
            pass
        if hasattr(sm_sub, "set_nanite_settings"):
            sm_sub.set_nanite_settings(sm, ns, apply_changes=True)
        else:
            sm.set_editor_property("nanite_settings", ns)
        sm.modify()
        lib.save_loaded_asset(sm, False)

        ns2 = sm.get_editor_property("nanite_settings")
        entry = {
            "asset": ap,
            "nanite_before": before_nanite,
            "nanite_after": bool(ns2.enabled),
            "fallback_pct": round(float(ns2.fallback_percent_triangles), 3),
            "lod0_tris": before_lods[0] if before_lods else 0,
        }
        receipt["nanite_updates"].append(entry)
        print(f"[P0-NANITE] {ap.split('/')[-1]:32s} | N:{before_nanite}->{bool(ns2.enabled)} | fb={ns2.fallback_percent_triangles:.2f} | lod0={entry['lod0_tris']}")

    # Static level small-prop RT/DF hygiene on L_HedgeMaze_Subject
    world = u.EditorLoadingAndSavingUtils.load_map(MAP_PATH)
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    rt_cleared = 0
    df_cleared = 0
    actors_touched = 0
    for a in actors_sub.get_all_level_actors():
        actor_dirty = False
        for smc in a.get_components_by_class(u.StaticMeshComponent):
            if not smc.static_mesh:
                continue
            try:
                b = smc.static_mesh.get_bounding_box()
                span = max(b.max.x - b.min.x, b.max.y - b.min.y, b.max.z - b.min.z)
            except Exception:
                continue
            if span < 350.0:
                if bool(smc.get_editor_property("visible_in_ray_tracing")):
                    smc.set_editor_property("visible_in_ray_tracing", False)
                    rt_cleared += 1
                    actor_dirty = True
                if bool(smc.get_editor_property("affect_distance_field_lighting")):
                    smc.set_editor_property("affect_distance_field_lighting", False)
                    df_cleared += 1
                    actor_dirty = True
        if actor_dirty:
            a.modify()
            actors_touched += 1

    saved = u.EditorLoadingAndSavingUtils.save_map(world, MAP_PATH)
    if not saved:
        raise RuntimeError(f"Failed saving {MAP_PATH}!")
    receipt["level_cleanup"] = {
        "map": MAP_PATH,
        "actors_touched": actors_touched,
        "rt_cleared": rt_cleared,
        "df_cleared": df_cleared,
        "saved": bool(saved),
    }
    print(f"[P0-LEVEL] {MAP_PATH} | actors_touched={actors_touched} | rt_cleared={rt_cleared} | df_cleared={df_cleared} | saved={saved}")

    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"CLOSEOUT_P0_UASSETS_OK -> {RECEIPT_PATH}")


if __name__ == "__main__":
    main()
