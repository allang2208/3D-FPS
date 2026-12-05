"""UE 5.8 Headless Authoring: Mount Dedicated Reusable Mine PCG (`PCG_MineCavernMaster`)
onto Mine Room 01 inside /Game/GameMaps/Design/L_QuarryCavern_Subject!

Operations (idempotent — safe to re-run standalone OR from author_quarry_cavern_r8_camp.py):
  1. Removes any prior `PCG_Mine01_*` volume / guide actors cleanly.
  2. Tags Mine Room 01 world actors per the reusable Mine PCG Tag Contract:
       - `MinePCG.Floor`       -> CAV_R10_Mine01Terrain
       - `MinePCG.TimberZone`  -> Timber bents, West Mezzanine Deck, Collapsed Drift Barricade, South Portal
       - `MinePCG.Exclude`     -> Turntable, Ore Carts, Ashlar Stacks, Log Piles, Crates, Barrels, Benches
  3. Spawns lightweight invisible PCG Guide Actors (`bHiddenInGame=True`, `NoCollision`, 0 draw cost):
       - `PCG_Mine01_Guide_Rail_NS` & `PCG_Mine01_Guide_Rail_WE`   (tag: `MinePCG.RailSpline`)
       - `PCG_Mine01_Guide_WallPerimeter`                          (tag: `MinePCG.WallSpline`)
       - `PCG_Mine01_Guide_Walkway_Center/West/East`               (tag: `MinePCG.WalkwaySpline`)
       - `PCG_Mine01_Guide_WorkZones`                              (tag: `MinePCG.WorkZone`)
       - `PCG_Mine01_Guide_ExcludePads` (exact post bases, ramp/step toes & HISM boulders -> `MinePCG.Exclude`)
  4. Spawns `PCG_Mine01_MasterVolume` covering Mine Room 01 (`X=4100..6920, Y=-7680..-3960, Z=-50..+160`),
     assigns `/Game/ForestPathStudy/VillageRegion/QuarryCavern/MinePCG/PCG_MineCavernMaster`,
     invokes native `pcg_comp.generate_local(True)`, saves `/Game/GameMaps/Design/L_QuarryCavern_Subject`,
     and exports EVERY generated HISM instance transform to:
       F:/FPSGAMEData/ArtProduction/QuarryCavern/MinePCG/mine01-pcg-generated-instances.json
     for exact 3D BVH Forensic Grounding & Walkability Audit!
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import unreal as u

MAP_PATH = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
MASTER_GRAPH_PATH = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/MinePCG/PCG_MineCavernMaster"
R10_PLAN_PATH = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R10_MineRoom01/r10-mine-room01-plan.json")
PROD_DIR = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/MinePCG")
PROD_DIR.mkdir(parents=True, exist_ok=True)
INSTANCES_OUT = PROD_DIR / "mine01-pcg-generated-instances.json"

actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
save_utils = u.EditorLoadingAndSavingUtils

# Clean actor tags owned by Mine PCG contract
MINE_PCG_TAGS = (
    "MinePCG.Floor",
    "MinePCG.RailSpline",
    "MinePCG.WallSpline",
    "MinePCG.WalkwaySpline",
    "MinePCG.TimberZone",
    "MinePCG.WorkZone",
    "MinePCG.Exclude",
)


def add_actor_tag(actor, tag: str):
    tags = list(actor.tags)
    tname = u.Name(tag)
    if tname not in tags:
        tags.append(tname)
        actor.tags = tags


def clear_mine_pcg_tags(actor):
    tset = {u.Name(t) for t in MINE_PCG_TAGS}
    tags = [t for t in actor.tags if t not in tset]
    actor.tags = tags


def add_subobject(actor, cls):
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    bf = u.SubobjectDataBlueprintFunctionLibrary
    parent = sub.k2_gather_subobject_data_for_instance(actor)[0]
    handle, err = sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent, new_class=cls))
    obj = bf.get_associated_object(bf.get_data(handle))
    if not obj:
        raise RuntimeError(f"add_subobject({cls}) failed: {err}")
    return obj


def spawn_spline_guide(label: str, pts_xyz: list[tuple[float, float, float]], tag: str, closed: bool = False):
    act = actor_sub.spawn_actor_from_class(u.Actor, u.Vector(*pts_xyz[0]), u.Rotator(0, 0, 0))
    act.set_actor_label(label)
    act.set_folder_path(u.Name("QuarryCavernR10_MinePCG/Guides"))
    spl = add_subobject(act, u.SplineComponent)
    spl.set_world_location(u.Vector(*pts_xyz[0]), False, False)
    spl.clear_spline_points(False)
    for i, (x, y, z) in enumerate(pts_xyz):
        spl.add_spline_world_point(u.Vector(x, y, z))
        spl.set_spline_point_type(i, u.SplinePointType.LINEAR, False)
    spl.set_closed_loop(bool(closed), True)
    spl.set_editor_property("hidden_in_game", True)
    act.set_actor_hidden_in_game(True)
    add_actor_tag(act, tag)
    return act


def spawn_box_marker(label: str, center_xyz: tuple[float, float, float], half_extents_xyz: tuple[float, float, float], tag: str, folder="QuarryCavernR10_MinePCG/Guides"):
    act = actor_sub.spawn_actor_from_class(u.Actor, u.Vector(*center_xyz), u.Rotator(0, 0, 0))
    act.set_actor_label(label)
    act.set_folder_path(u.Name(folder))
    box = add_subobject(act, u.BoxComponent)
    box.set_world_location(u.Vector(*center_xyz), False, False)
    box.set_box_extent(u.Vector(*half_extents_xyz), True)
    box.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    box.set_editor_property("hidden_in_game", True)
    box.set_editor_property("can_ever_affect_navigation", False)
    act.set_actor_hidden_in_game(True)
    add_actor_tag(act, tag)
    return act


def mount_mine_room01_pcg(save_level: bool = True):
    master_graph = u.load_asset(MASTER_GRAPH_PATH)
    if not master_graph or not isinstance(master_graph, u.PCGGraph):
        raise RuntimeError(f"Missing PCG_MineCavernMaster: {MASTER_GRAPH_PATH}")

    r10_plan = json.loads(R10_PLAN_PATH.read_text(encoding="utf-8"))

    # 1) Remove any prior PCG_Mine01_* actors cleanly & reset MinePCG tags on existing actors
    existing = list(actor_sub.get_all_level_actors())
    removed = 0
    for a in existing:
        lbl = a.get_actor_label()
        if lbl.startswith("PCG_Mine01_"):
            # Clean generated PCG resources before destroying
            for pcg_c in a.get_components_by_class(u.PCGComponent):
                try:
                    pcg_c.cleanup_local(True)
                except Exception:
                    pass
            actor_sub.destroy_actor(a)
            removed += 1
        elif lbl.startswith("CAV_R10_"):
            clear_mine_pcg_tags(a)
    print(f"[MPCG-MOUNT] Cleaned {removed} prior PCG_Mine01_* actors")

    # 2) Tag existing Mine Room 01 actors per reusable Tag Contract
    tag_counts = {k: 0 for k in MINE_PCG_TAGS}
    TIMBER_PREFIXES = (
        "CAV_R10_AditTimberGallery",
        "CAV_R10_Adit_TimberBent_",
        "CAV_R10_West_MezzanineDeck",
        "CAV_R10_EastDrift_TimberBent",
        "CAV_R10_EastDrift_Barricade",
        "CAV_R10_East_ShoringProp_",
        "CAV_R10_LogPile_",
        "CAV_R10_UnderDeck_OffcutCrib",
        "CAV_R10_DeepExit_TimberPortal",
    )
    EXCLUDE_SKIP = (
        "CAV_R10_Mine01Terrain",
        "CAV_R10_Mine01VaultShell",
        "CAV_R10_FloorDuckboards",
        "CAV_R10_AditTimberGallery",
        "CAV_R10_MineRailsNetwork",
        "CAV_R10_West_MezzanineDeck",
        "CAV_R10_West_OreChuteHoist",
        "CAV_R10_West_HoistPulley",
        "CAV_R10_DeepExit_Portcullis",
        "CAV_R10_Web_AditN",
        "CAV_R10_Web_AditW",
        "CAV_R10_Web_AditE",
        "CAV_R10_Web_AditMouth",
        "CAV_R10_Web_EastDrift",
    )
    for a in actor_sub.get_all_level_actors():
        lbl = a.get_actor_label()
        if not lbl.startswith("CAV_R10_"):
            continue
        if lbl == "CAV_R10_Mine01Terrain":
            add_actor_tag(a, "MinePCG.Floor")
            tag_counts["MinePCG.Floor"] += 1
            continue
        if lbl.startswith("CAV_R10_Wall_") or lbl.startswith("CAV_R10_Ceil_") or lbl.startswith("CAV_R10_Bounce_"):
            continue
        if any(lbl.startswith(p) for p in TIMBER_PREFIXES):
            add_actor_tag(a, "MinePCG.TimberZone")
            tag_counts["MinePCG.TimberZone"] += 1
            # Do NOT exclude full arch/gallery/mezzanine/portal AABB (we add exact post-base exclude boxes below!)
            if (
                lbl == "CAV_R10_AditTimberGallery"
                or lbl.startswith("CAV_R10_Adit_TimberBent_")
                or lbl == "CAV_R10_West_MezzanineDeck"
                or lbl == "CAV_R10_DeepExit_TimberPortal"
                or lbl == "CAV_R10_EastDrift_TimberBent"
            ):
                continue
        if lbl in EXCLUDE_SKIP:
            continue
        # Deck props sit up at Z>=170cm; exclude all floor props (turntable, carts, crates, barrels, ashlar, logs, nook!)
        loc = a.get_actor_location()
        if loc.z < 140.0:
            add_actor_tag(a, "MinePCG.Exclude")
            tag_counts["MinePCG.Exclude"] += 1

    # 3) Spawn Spline Guides for Mine Room 01 (RailSpline, WallSpline, WalkwaySpline)
    # 3a) Narrow-gauge Mine Rail Splines (N-S main haulage line extended north to portal Y=-3720 + W-E cross spurs)
    spawn_spline_guide(
        "PCG_Mine01_Guide_Rail_NS",
        [
            (5550.0, -3720.0, 44.0), (5550.0, -4250.0, 44.0), (5550.0, -4680.0, 32.0),
            (5550.0, -5050.0, 18.0), (5550.0, -5550.0, 18.0), (5550.0, -6100.0, 18.0),
            (5550.0, -6700.0, 18.0), (5550.0, -7320.0, 18.0), (5550.0, -7640.0, 18.0),
        ],
        "MinePCG.RailSpline",
        closed=False,
    )
    spawn_spline_guide(
        "PCG_Mine01_Guide_Rail_WE",
        [
            (5040.0, -6100.0, 18.0), (5320.0, -6100.0, 18.0), (5550.0, -6100.0, 18.0),
            (5920.0, -6100.0, 18.0), (6320.0, -6100.0, 18.0),
        ],
        "MinePCG.RailSpline",
        closed=False,
    )
    tag_counts["MinePCG.RailSpline"] += 2

    # 3b) Cavern Wall-Base Perimeter Splines (traces interior visible floor-to-wall seam, staying INSIDE terrain rim!)
    spawn_spline_guide(
        "PCG_Mine01_Guide_WallPerimeter_West",
        [
            (5385.0, -3760.0, 44.0), (5385.0, -4260.0, 44.0), (5380.0, -4820.0, 22.0), (5140.0, -5040.0, 18.0),
            (4590.0, -5110.0, 18.0), (4460.0, -5440.0, 18.0), (4445.0, -6080.0, 18.0),
            (4465.0, -6720.0, 18.0), (4670.0, -7060.0, 18.0), (5310.0, -7160.0, 18.0),
            (5385.0, -7460.0, 18.0),
        ],
        "MinePCG.WallSpline",
        closed=False,
    )
    spawn_spline_guide(
        "PCG_Mine01_Guide_WallPerimeter_East",
        [
            (5715.0, -3760.0, 44.0), (5715.0, -4260.0, 44.0), (5720.0, -4820.0, 22.0), (6060.0, -5000.0, 18.0),
            (6510.0, -5120.0, 18.0), (6660.0, -5540.0, 18.0), (6695.0, -6080.0, 18.0),
            (6635.0, -6620.0, 18.0), (6320.0, -7010.0, 18.0), (5790.0, -7160.0, 18.0),
            (5715.0, -7460.0, 18.0),
        ],
        "MinePCG.WallSpline",
        closed=False,
    )
    tag_counts["MinePCG.WallSpline"] += 2

    # 3c) Protected 3-Lane FPS Combat Walkways (keeps center rail corridor, West ramp/steps loop & East combat lane clear!)
    spawn_spline_guide(
        "PCG_Mine01_Guide_Walkway_Center",
        [(5550.0, -3680.0, 44.0), (5550.0, -5040.0, 18.0), (5550.0, -6100.0, 18.0), (5550.0, -7560.0, 18.0)],
        "MinePCG.WalkwaySpline",
    )
    spawn_spline_guide(
        "PCG_Mine01_Guide_Walkway_WestLoop",
        [
            (5550.0, -5180.0, 18.0), (5060.0, -5040.0, 18.0), (4740.0, -5020.0, 18.0),
            (4740.0, -5560.0, 80.0), (4740.0, -6520.0, 80.0), (4740.0, -6960.0, 18.0),
            (5160.0, -6980.0, 18.0), (5550.0, -6920.0, 18.0),
        ],
        "MinePCG.WalkwaySpline",
    )
    spawn_spline_guide(
        "PCG_Mine01_Guide_Walkway_EastLane",
        [
            (5550.0, -5180.0, 18.0), (5960.0, -5280.0, 18.0), (6180.0, -5580.0, 18.0),
            (6020.0, -5920.0, 18.0), (5860.0, -6380.0, 18.0), (5920.0, -6740.0, 18.0),
            (5550.0, -6920.0, 18.0),
        ],
        "MinePCG.WalkwaySpline",
    )
    tag_counts["MinePCG.WalkwaySpline"] += 3

    # 3d) Industrial Storytelling WorkZone Anchors (Layer 6: Coiled Chains, Wedges & Tools!)
    work_zones = [
        ("PCG_Mine01_Guide_Work_TurntableNW", (5260.0, -5780.0, 18.0)),
        ("PCG_Mine01_Guide_Work_ChuteCartA",  (5080.0, -6360.0, 18.0)),
        ("PCG_Mine01_Guide_Work_CartBEast",   (6180.0, -6380.0, 18.0)),
        ("PCG_Mine01_Guide_Work_ToolNook",    (6260.0, -5220.0, 18.0)),
        ("PCG_Mine01_Guide_Work_SouthPortal", (5820.0, -7080.0, 18.0)),
    ]
    for wlbl, wxyz in work_zones:
        spawn_box_marker(wlbl, wxyz, (40.0, 40.0, 60.0), "MinePCG.WorkZone")
        tag_counts["MinePCG.WorkZone"] += 1

    # 3e) Precision Structural Exclude Pads (Turntable pit, Cart A/B, Ramp/Step toes, Timber Bent Posts, Mezzanine Posts, HISM Boulders!)
    excl_pads = [
        ("PCG_Mine01_Excl_Turntable",    (5550.0, -6100.0, 18.0), (245.0, 245.0, 160.0)),
        ("PCG_Mine01_Excl_CartA",        (5185.0, -6100.0, 18.0), (135.0, 110.0, 160.0)),
        ("PCG_Mine01_Excl_CartB",        (6210.0, -6225.0, 18.0), (135.0, 125.0, 160.0)),
        ("PCG_Mine01_Excl_RampBody",     (4740.0, -5300.0, 50.0), (155.0, 310.0, 180.0)),
        ("PCG_Mine01_Excl_StepBody",     (4740.0, -6730.0, 50.0), (155.0, 260.0, 180.0)),
        ("PCG_Mine01_Excl_DuckNook",     (6260.0, -5130.0, 18.0), (245.0, 165.0, 160.0)),
        ("PCG_Mine01_Excl_DuckUnder",    (4705.0, -5980.0, 18.0), (205.0, 380.0, 160.0)),
        ("PCG_Mine01_Excl_CargoNE",      (6010.0, -5600.0, 18.0), (145.0, 130.0, 160.0)),
        ("PCG_Mine01_Excl_SackBaleSE",   (6185.0, -6680.0, 18.0), (175.0, 125.0, 160.0)),
        ("PCG_Mine01_Excl_SouthPortalL", (5372.0, -7320.0, 40.0), (55.0,  95.0,  180.0)),
        ("PCG_Mine01_Excl_SouthPortalR", (5728.0, -7320.0, 40.0), (55.0,  95.0,  180.0)),
        # Keep PCG strictly off hidden outer cliff banks & West duckwalk / East curb flanking the North Entry Adit (Y=-4940..-3680)
        ("PCG_Mine01_Excl_AditBankL",    (5210.0, -4310.0, 40.0), (155.0, 640.0, 180.0)),
        ("PCG_Mine01_Excl_AditBankR",    (5890.0, -4310.0, 40.0), (155.0, 640.0, 180.0)),
        ("PCG_Mine01_Excl_AditDuckwalkW",(5403.0, -4322.0, 40.0), (32.0,  615.0, 180.0)),
        ("PCG_Mine01_Excl_AditCurbE",    (5696.0, -4322.0, 40.0), (22.0,  605.0, 180.0)),
        ("PCG_Mine01_Excl_PortalSill",   (5550.0, -3712.0, 44.0), (185.0,  26.0, 180.0)),
    ]
    # Exact Entry Adit Timber Gallery 5 battered bent plinth pads (left & right posts @ X=5550 +- 194)
    for bi, by in enumerate((-3935.0, -4180.0, -4430.0, -4680.0, -4925.0)):
        excl_pads.append((f"PCG_Mine01_Excl_Bent{bi}L", (5550.0 - 194.0, by, 40.0), (48.0, 52.0, 180.0)))
        excl_pads.append((f"PCG_Mine01_Excl_Bent{bi}R", (5550.0 + 194.0, by, 40.0), (48.0, 52.0, 180.0)))
    # Exact East Drift Timber Bent post pads (X=6760, Y=-6100 +- 186)
    excl_pads.append(("PCG_Mine01_Excl_EastBentN", (6760.0, -6100.0 + 186.0, 40.0), (52.0, 46.0, 180.0)))
    excl_pads.append(("PCG_Mine01_Excl_EastBentS", (6760.0, -6100.0 - 186.0, 40.0), (52.0, 46.0, 180.0)))
    # Exact West Mezzanine Support Posts (X=4500/4940, Y=-6480/-6160/-5840/-5590)
    for px in (4500.0, 4940.0):
        for py in (-6480.0, -6160.0, -5840.0, -5590.0):
            excl_pads.append((f"PCG_Mine01_Excl_MezPost_{int(px)}_{int(-py)}", (px, py, 40.0), (44.0, 44.0, 180.0)))
    # Existing Mine01 HISM Boulders (so PCG never spawns inside large placed mossy boulders!)
    for idx, hi in enumerate(r10_plan.get("hism_instances", [])):
        if "boulder" in hi.get("key", "").lower():
            lx, ly, lz = hi["loc"]
            sc = max(hi["scale"][0], hi["scale"][1])
            rad = max(75.0, 95.0 * sc)
            excl_pads.append((f"PCG_Mine01_Excl_Boulder_{idx}", (lx, ly, lz + 25.0), (rad, rad, 140.0)))

    for elbl, exyz, ehe in excl_pads:
        spawn_box_marker(elbl, exyz, ehe, "MinePCG.Exclude")
        tag_counts["MinePCG.Exclude"] += 1

    print(f"[MPCG-TAGS] {json.dumps(tag_counts)}")

    # 4) Spawn PCG_Mine01_MasterVolume (AActor + BoxComponent + Native UPCGComponent!)
    #    Bounded strictly X=4420..6750, Y=-7560..-3720, Z=+13..+160 (covers full wooden corridor + main hall floor!)
    cx, cy, cz = 5585.0, -5640.0, 86.5
    hx, hy, hz = 1165.0, 1920.0, 73.5
    vol = actor_sub.spawn_actor_from_class(u.Actor, u.Vector(cx, cy, cz), u.Rotator(0, 0, 0))
    vol.set_actor_label("PCG_Mine01_MasterVolume")
    vol.set_folder_path(u.Name("QuarryCavernR10_MinePCG"))

    box = add_subobject(vol, u.BoxComponent)
    box.set_world_location(u.Vector(cx, cy, cz), False, False)
    box.set_box_extent(u.Vector(hx, hy, hz), True)
    box.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    box.set_editor_property("hidden_in_game", True)
    box.set_editor_property("can_ever_affect_navigation", False)

    pcg_comp = add_subobject(vol, u.PCGComponent)
    pcg_comp.set_graph(master_graph)
    pcg_comp.set_editor_property("seed", 20261201)
    pcg_comp.set_editor_property("generation_trigger", u.PCGComponentGenerationTrigger.GENERATE_ON_DEMAND)

    if save_level:
        ok = save_utils.save_dirty_packages(True, True)
        print(f"[MPCG-SAVE] Mounted PCG_Mine01_MasterVolume & saved map={ok}")
    print(f"MINE_ROOM01_PCG_MOUNT_READY tags={json.dumps(tag_counts)}")
    return {"tag_counts": tag_counts, "volume_center": [cx, cy, cz], "volume_half_extents": [hx, hy, hz]}


def export_mine_room01_pcg_instances():
    """Harvest EVERY generated HISM instance from PCG_Mine01_MasterVolume after PCGWorldPartitionBuilder runs."""
    vol = None
    for a in actor_sub.get_all_level_actors():
        if a.get_actor_label() == "PCG_Mine01_MasterVolume":
            vol = a
            break
    if not vol:
        raise RuntimeError("PCG_Mine01_MasterVolume not found in level!")

    his_comps = list(vol.get_components_by_class(u.InstancedStaticMeshComponent))
    inst_records = []
    mesh_summary = {}
    for comp in his_comps:
        sm = comp.get_editor_property("static_mesh")
        mpath = sm.get_path_name().split(".")[0] if sm else "None"
        mname = sm.get_name() if sm else "None"
        n_inst = comp.get_instance_count()
        coll = str(comp.get_collision_enabled())
        mats = []
        for mi in range(comp.get_num_materials()):
            m = comp.get_material(mi)
            mats.append(m.get_name() if m else "None")
        mesh_summary[mname] = mesh_summary.get(mname, 0) + n_inst
        for i in range(n_inst):
            tf = comp.get_instance_transform(i, True)
            loc = tf.translation
            rot = tf.rotation.rotator()
            sc = tf.scale3d
            inst_records.append({
                "mesh_name": mname,
                "mesh_path": mpath,
                "collision": coll,
                "materials": mats,
                "loc": [round(float(loc.x), 2), round(float(loc.y), 2), round(float(loc.z), 2)],
                "rot_pyr": [round(float(rot.pitch), 2), round(float(rot.yaw), 2), round(float(rot.roll), 2)],
                "scale": [round(float(sc.x), 3), round(float(sc.y), 3), round(float(sc.z), 3)],
            })

    summary = {
        "map": MAP_PATH,
        "master_graph": MASTER_GRAPH_PATH,
        "hism_components": len(his_comps),
        "total_instances": len(inst_records),
        "per_mesh_counts": dict(sorted(mesh_summary.items())),
        "instances": inst_records,
    }
    INSTANCES_OUT.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[MPCG-EXPORT] hism_components={len(his_comps)} total_instances={len(inst_records)} per_mesh={json.dumps(mesh_summary)}")
    if len(inst_records) == 0:
        raise RuntimeError("PCG_Mine01_MasterVolume has 0 generated instances after PCGWorldPartitionBuilder!")
    print(f"MINE_ROOM01_PCG_EXPORT_OK total_instances={len(inst_records)} -> {INSTANCES_OUT}")
    return summary


def main():
    import os
    u.EditorLevelLibrary.load_level(MAP_PATH)
    if os.environ.get("MINE_PCG_EXPORT_ONLY", "0") == "1":
        export_mine_room01_pcg_instances()
    else:
        mount_mine_room01_pcg(save_level=True)


if __name__ == "__main__":
    main()
