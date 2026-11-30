"""Headless UE 5.8 all-in-one installer for WitchHut Research Outpost (R3):
  1. Imports SK_Researcher_Outfit (+ 4 calibrated 1K materials + 3 LODs) on SK_Smith_Body.
  2. Audits L_AbandonedVillage Village_02_Tavern SM_TavernStool positions (exact 3rd stool on T4_C).
  3. Builds M_WitchHut_HerbBrew_Amber (warm golden herbal brew material for occupied cauldron).
  4. Re-installs WitchHut_Compound in L_ForestPathVillage with clean dual-state tagging:
       - WitchHut.Wild     : creepy skull totems, bones, prison props, toxic green brew & gas
       - WitchHut.Occupied : warm golden-amber herbal brew, renovated dais specimen sorting table,
                             herb drying rack, specimen crates, twin warm clearing lantern posts
                             (saved Hidden + NoCollision by default until player occupies WitchHut!)
       - Researcher work anchors (WitchHut.ResearcherCauldron/SpecimenTable/InteriorDesk/Porch)
  5. Installs WitchHut_OutpostFootpath (142.1 m woodland footpath from WitchHut clearing mouth to
     LumberMill Grand Timber Gateway Arch, exact WitchHutSupplyFootpath.h knots, terrain-tilted
     flagstone stepping pads, border cobbles, ferns & 6 warm lantern posts — tagged WitchHut.Occupied!)
  6. Prunes overhanging PCGVolume trees (+-2.7 m) & meadow grass (+-1.35 m) along the 142.1 m footpath
     corridor in L_ForestPathForest.umap (backing up to Before/ first), runs full material/ISM/Nanite
     audit, and saves maps + JSON receipt.
"""
from __future__ import annotations

import json
import math
import random
import shutil
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageMagicShop/Characters")))
import import_researcher_outfit  # noqa: E402

TER_I16 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/EastBridge-R1/Terrain/region.i16")
IMPORT_RECEIPT = Path("F:/FPSGAMEData/ArtProduction/HillsVillageMagicShop/WitchHutR2/import_receipt_r2.json")
OUTPOST_DIR = Path("F:/FPSGAMEData/ArtProduction/HillsVillageMagicShop/WitchHutOutpost")
INSTALL_RECEIPT = OUTPOST_DIR / "install_outpost_receipt.json"
STOOL_AUDIT_PATH = OUTPOST_DIR / "tavern_stools_audit.json"
BEFORE_DIR = OUTPOST_DIR / "Before"

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
ABANDONED_MAP = "/Game/GameMaps/L_AbandonedVillage"
HUT_CX_CM = 15200.0
HUT_CY_CM = -4400.0

# Exact WitchHutSupplyFootpath.h knots (single source of truth!)
FOOTPATH_KNOTS = [
    (15280.0, -3780.0),
    (15520.0, -2950.0),
    (15880.0, -1950.0),
    (16240.0,  -850.0),
    (16600.0,   350.0),
    (16960.0,  1650.0),
    (17260.0,  2950.0),
    (17440.0,  4250.0),
    (17520.0,  5500.0),
    (17500.0,  6650.0),
    (17260.0,  7580.0),
    (16500.0,  7820.0),
    (15420.0,  7680.0),
    (15400.0,  7050.0),
]

# Reused Resident Project AAA Assets (100% verified package paths)
NORM_DOOR = "/Game/UnrealNormandy/StaticMeshes/SM_Door_00A"
NORM_DEAD_TREE_A = "/Game/UnrealNormandy/StaticMeshes/SM_DeadTree_00A"
NORM_DEAD_TREE_B = "/Game/UnrealNormandy/StaticMeshes/SM_DeadTree_01A"
NORM_IVY_A = "/Game/UnrealNormandy/StaticMeshes/SM_IvyWall_00A"
NORM_IVY_B = "/Game/UnrealNormandy/StaticMeshes/SM_IvyWall_01A"
NORM_IVY_C = "/Game/UnrealNormandy/StaticMeshes/SM_IvyWall_02A"
NORM_STONE_MOSS_A = "/Game/UnrealNormandy/StaticMeshes/SM_H_StoneWall_00A_PieceA_Mossy"
NORM_STONE_MOSS_B = "/Game/UnrealNormandy/StaticMeshes/SM_H_StoneWall_00A_PieceB_Mossy"

YARD_LAMP_POST = "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/SM_Stable_YardLampPost"

HERB_STAND = "/Game/WorldGeneration/TemperateHills/VillageHerbalist/Props/SM_HerbalistDryingStand"
HERB_DRY = "/Game/WorldGeneration/TemperateHills/VillageHerbalist/Props/SM_HerbalistDryBunch"
HERB_FLOWER = "/Game/WorldGeneration/TemperateHills/VillageHerbalist/Props/SM_HerbalistFlowerBunch"
HERB_SIEVE = "/Game/WorldGeneration/TemperateHills/VillageHerbalist/Props/SM_HerbalistGatheringSieve"
HERB_POT = "/Game/WorldGeneration/TemperateHills/VillageHerbalist/Props/SM_HerbalistWindowPot"
TORCH_CARD_MAT = "/Game/WorldGeneration/TemperateHills/VillageHerbalist/Lighting/M_HerbalistTorchFlame"

SMITH_STOOL = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageOakStool"
SMITH_BED = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/ArtPassR2/Meshes/SM_VillageTimberBed"

TAVERN_PREP = "/Game/WorldGeneration/VillageTavern/KitchenStations/SM_TavernPrepBench"
TAVERN_DISH = "/Game/WorldGeneration/VillageTavern/Service/SM_TavernDish"
TAVERN_PITCHER = "/Game/WorldGeneration/VillageTavern/Service/SM_TavernPitcher"
TAVERN_TANKARD = "/Game/WorldGeneration/VillageTavern/Service/SM_TavernTankard"
TAVERN_BROKEN_STOOL = "/Game/WorldGeneration/VillageTavern/Furniture/SM_TavernBrokenStool"
TAVERN_BROKEN_BOWL = "/Game/WorldGeneration/VillageTavern/DiningBowls/SM_TavernBrokenBowl"

WH_CRATE_A = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xchoej3_tier_2/StaticMeshes/SM_WarehouseQuixel_CrateA"
WH_BARREL = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_tmgpcg2fa_tier_2/StaticMeshes/SM_WarehouseQuixel_Barrel"
WH_CHEST = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_vigiaeoga_tier_2/StaticMeshes/SM_WarehouseQuixel_Chest"
WH_SACK_BURLAP = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xiwobcw_tier_2/StaticMeshes/SM_WarehouseQuixel_SackBurlap"
WH_SACK_JUTE = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/SM_xfygbcr_tier_2/StaticMeshes/SM_WarehouseQuixel_SackJute"

LM_FENCE_PANEL = "/Game/ForestPathStudy/VillageRegion/LumberMill/Ruined/SM_LM_CampFencePanel_Ruined"
LM_FENCE_SOLID = "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_CampFencePanel"
LM_FENCE_POST = "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_CampFencePost"
LM_CHOP_STUMP = "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_ChoppingStumpA"
LM_BARK_CHIP = "/Game/ForestPathStudy/VillageRegion/LumberMill/Arch/SM_LM_BarkChipScatterA"
LM_LOGPILE = "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/lumber_logpile_s1_SM/SM_xg4lbews_tier_2/StaticMeshes/SM_SM_xg4lbews_tier_2"
LM_BUCKET = "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_bucket_ubupeirfa/ubupeirfa_tier_2/StaticMeshes/SM_ubupeirfa_tier_2"
LM_ROPE = "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_rope_vhnmee2s/vhnmee2s_tier_2/StaticMeshes/SM_vhnmee2s_tier_2"

RL_BOULDER_A = "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_boulder_mossy_a/veqhehl_tier_2/StaticMeshes/veqhehl_tier_2"
RL_BOULDER_B = "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_boulder_mossy_b/ulldfii_tier_2/StaticMeshes/ulldfii_tier_2"
RL_SHELF_ROCK = "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/shore_rock_shelf/wepoefs_tier_2/StaticMeshes/wepoefs_tier_2"
RL_COBBLE_A = "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_cobble_a/uknmedo_tier_2/StaticMeshes/uknmedo_tier_2"
RL_COBBLE_B = "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_cobble_b/vgincgwmw_tier_2/StaticMeshes/vgincgwmw_tier_2"
RL_MOSSY_LOG = "/Game/ForestPathStudy/VillageRegion/RiverLake/Wood/river_mossy_log/tjrtcibda_tier_2/StaticMeshes/tjrtcibda_tier_2"
RL_DRIFTWOOD_A = "/Game/ForestPathStudy/VillageRegion/RiverLake/Wood/shore_driftwood_a/SM_xlkoadp_tier_2/StaticMeshes/SM_xlkoadp_tier_2"
RL_FERN_A = "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_glade_fern/xf5lebcqx_tier_2/StaticMeshes/SM_xf5lebcqx_VarA"
RL_FERN_B = "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_glade_fern/xf5lebcqx_tier_2/StaticMeshes/SM_xf5lebcqx_VarB"
RL_FERN_C = "/Game/ForestPathStudy/VillageRegion/RiverLake/Flora/wetland_glade_fern/xf5lebcqx_tier_2/StaticMeshes/SM_xf5lebcqx_VarC"
ECO_NURSE_LOG = "/Game/WorldGeneration/TemperateHills/EcologyUpgrade/SM_NurseLogMoss"
ECO_FUNGI_A = "/Game/WorldGeneration/TemperateHills/EcologyUpgrade/Fungi/pdvv2_tier_2/StaticMeshes/pdvv2_LOD0_TIER2_001"
ECO_FUNGI_B = "/Game/WorldGeneration/TemperateHills/EcologyUpgrade/Fungi/pdvv2_tier_2/StaticMeshes/pdvv2_LOD0_TIER2_002"

WITCH_BOTTLE = "/Game/Monsters/WitchRebuilt/Props/SM_WitchRebuilt_Bottle"
WITCH_STAFF = "/Game/Monsters/WitchRebuilt/Props/SM_WitchRebuilt_StaffPhysics"
ALC_MANUAL_OPEN = "/Game/Building/PotionWorkbench20261015/ManualV5/Meshes/SM_AlchemyManualOpen"
ALC_TRAY = "/Game/Building/PotionWorkbench20261015/InteractionV7/SM_AlchemyReagentTray"
ALC_REDROOT = "/Game/Building/PotionWorkbench20261015/InteractionV7/SM_AlchemyRedRootOpen"
ALC_BLUEFUNGUS = "/Game/Building/PotionWorkbench20261015/InteractionV7/SM_AlchemyBlueFungusOpen"
ALC_BASEFLUID = "/Game/Building/PotionWorkbench20261015/InteractionV7/SM_AlchemyBaseFluidOpen"
ALC_CATALYST = "/Game/Building/PotionWorkbench20261015/InteractionV7/SM_AlchemyCatalystOpen"
ALC_V3_BASE = "/Game/Items/AlchemyMaterials20261015/V3/Meshes/SM_Alchemy_PureBaseFluid"
ALC_V3_SILVER = "/Game/Items/AlchemyMaterials20261015/V3/Meshes/SM_Alchemy_SilverleafEssence"
ALC_V3_RED = "/Game/Items/AlchemyMaterials20261015/V3/Meshes/SM_Alchemy_RedveinExtract"
ALC_V3_BLUE = "/Game/Items/AlchemyMaterials20261015/V3/Meshes/SM_Alchemy_BluemarrowCrystals"
POT_COMMON = "/Game/Items/Consumables/PotionTiersV1/SM_Potion_Common_Closed"
POT_MEDIUM = "/Game/Items/Consumables/PotionTiersV1/SM_Potion_Medium_Closed"
POT_HIGH = "/Game/Items/Consumables/PotionTiersV1/SM_Potion_High_Closed"
POT_SPECIAL = "/Game/Items/Consumables/PotionTiersV1/SM_Potion_Special_Closed"
MAGIC_BOOK_FMT = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Books/SM_MagicBook_{:02d}"

VFX_CAMPFIRE = "/Game/Building/Campfire20261012/Realistic/NS_CampfireRealisticFlame"
VFX_HEARTH = "/Game/WorldGeneration/TemperateHills/ShopLighting/NS_StaffHearthFire"
VFX_CHIMNEY_SMOKE = "/Game/NiagaraExamples/FX_Smoke/NS_Chimney_Smoke"
VFX_POISON_GAS = "/Game/Monsters/M10Mawcrawler/CombatPaceV10/NS_M10LocalPoisonGas"
VFX_GROUND_MIST = "/Game/Dungeons/FacilityAtmosphere20261107/FX/NS_GroundMist"

lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
mat_lib = u.MaterialEditingLibrary
save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def build_ground_sampler():
    heights = struct.unpack("<" + str(1025 * 1025) + "h", TER_I16.read_bytes())

    def gz_cm(x_cm: float, y_cm: float) -> float:
        gx = max(0.0, min(1024.0, x_cm * 0.01 + 624.0))
        gy = max(0.0, min(1024.0, y_cm * 0.01 + 320.0))
        i0 = max(0, min(1023, int(math.floor(gx))))
        j0 = max(0, min(1023, int(math.floor(gy))))
        i = i0 if (-252 <= (i0 - 624) < 252) else (i0 & ~1)
        j = j0 if (-252 <= (j0 - 320) < 612) else (j0 & ~1)
        k = min(1024, i + (1 if (-252 <= (i - 624) < 252) else 2))
        l = min(1024, j + (1 if (-252 <= (j - 320) < 612) else 2))
        uf = (gx - i) / max(1, k - i)
        vf = (gy - j) / max(1, l - j)
        a = heights[j * 1025 + i]
        d = heights[l * 1025 + k]
        if uf >= vf:
            return float(a * (1.0 - uf) + heights[j * 1025 + k] * (uf - vf) + d * vf)
        return float(a * (1.0 - vf) + heights[l * 1025 + i] * (vf - uf) + d * uf)

    return gz_cm


def make_tf(loc, yaw=0.0, pitch=0.0, roll=0.0, scale=1.0):
    sc = (scale, scale, scale) if isinstance(scale, (int, float)) else scale
    return u.Transform(
        location=u.Vector(*loc),
        rotation=u.Rotator(pitch=float(pitch), yaw=float(yaw), roll=float(roll)),
        scale=u.Vector(*sc),
    )


def audit_tavern_stools():
    """Read-only dump of SM_TavernTable & SM_TavernStool local transforms in Village_02_Tavern."""
    w = save_utils.load_map(ABANDONED_MAP)
    if not w:
        u.log_warning("Could not load L_AbandonedVillage for stool audit")
        return
    out = {"tables": [], "stools": []}
    for act in actors_sub.get_all_level_actors():
        lbl = act.get_actor_label()
        if "Tavern" not in lbl:
            continue
        inv_tf = act.get_actor_transform().inverse()
        for comp in act.get_components_by_class(u.StaticMeshComponent):
            sm = comp.static_mesh
            if not sm:
                continue
            nm = sm.get_name()
            if nm not in ("SM_TavernTable", "SM_TavernStool"):
                continue
            tags = [str(t) for t in comp.component_tags]
            if isinstance(comp, u.InstancedStaticMeshComponent):
                for idx in range(comp.get_instance_count()):
                    wtf = comp.get_instance_transform(idx, True)
                    ltf = u.MathLibrary.compose_transforms(wtf, inv_tf)
                    entry = {
                        "actor": lbl,
                        "comp": comp.get_name(),
                        "idx": idx,
                        "tags": tags,
                        "local_loc": [round(float(ltf.translation.x), 2), round(float(ltf.translation.y), 2), round(float(ltf.translation.z), 2)],
                        "local_yaw": round(float(ltf.rotation.rotator().yaw), 2),
                    }
                    (out["tables"] if nm == "SM_TavernTable" else out["stools"]).append(entry)
            else:
                wtf = comp.get_component_transform()
                ltf = u.MathLibrary.compose_transforms(wtf, inv_tf)
                entry = {
                    "actor": lbl,
                    "comp": comp.get_name(),
                    "tags": tags,
                    "local_loc": [round(float(ltf.translation.x), 2), round(float(ltf.translation.y), 2), round(float(ltf.translation.z), 2)],
                    "local_yaw": round(float(ltf.rotation.rotator().yaw), 2),
                }
                (out["tables"] if nm == "SM_TavernTable" else out["stools"]).append(entry)
    OUTPOST_DIR.mkdir(parents=True, exist_ok=True)
    STOOL_AUDIT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"[TAVERN-STOOL-AUDIT] tables={len(out['tables'])} stools={len(out['stools'])} -> {STOOL_AUDIT_PATH}")


def build_amber_herb_brew_material():
    """Create warm glowing golden-amber herbal decoction material for the occupied cauldron."""
    folder = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/Materials"
    name = "M_WitchHut_HerbBrew_Amber"
    pkg = f"{folder}/{name}"
    lib.make_directory(folder)
    mat = u.load_asset(pkg) if lib.does_asset_exist(pkg) else tools.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    mat_lib.delete_all_material_expressions(mat)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", False)

    def node(cls, x, y, **kw):
        n = mat_lib.create_material_expression(mat, cls, x, y)
        for k, v in kw.items():
            n.set_editor_property(k, v)
        return n

    base_col = node(u.MaterialExpressionConstant3Vector, -420, -180, constant=u.LinearColor(0.62, 0.34, 0.05, 1.0))
    emissive_col = node(u.MaterialExpressionConstant3Vector, -420, 40, constant=u.LinearColor(1.85, 0.96, 0.18, 1.0))
    time_n = node(u.MaterialExpressionTime, -760, 200)
    mul_t = node(u.MaterialExpressionMultiply, -600, 200)
    t_spd = node(u.MaterialExpressionConstant, -760, 290, r=0.45)
    mat_lib.connect_material_expressions(time_n, "", mul_t, "A")
    mat_lib.connect_material_expressions(t_spd, "", mul_t, "B")
    sine = node(u.MaterialExpressionSine, -440, 200)
    mat_lib.connect_material_expressions(mul_t, "", sine, "")
    pulse_scale = node(u.MaterialExpressionMultiply, -280, 200)
    p_amp = node(u.MaterialExpressionConstant, -440, 300, r=0.18)
    mat_lib.connect_material_expressions(sine, "", pulse_scale, "A")
    mat_lib.connect_material_expressions(p_amp, "", pulse_scale, "B")
    pulse_add = node(u.MaterialExpressionAdd, -140, 200)
    p_base = node(u.MaterialExpressionConstant, -280, 300, r=0.88)
    mat_lib.connect_material_expressions(pulse_scale, "", pulse_add, "A")
    mat_lib.connect_material_expressions(p_base, "", pulse_add, "B")
    em_mul = node(u.MaterialExpressionMultiply, -20, 80)
    mat_lib.connect_material_expressions(emissive_col, "", em_mul, "A")
    mat_lib.connect_material_expressions(pulse_add, "", em_mul, "B")
    rough = node(u.MaterialExpressionConstant, -200, -40, r=0.14)
    spec = node(u.MaterialExpressionConstant, -200, -110, r=0.68)

    mat_lib.connect_material_property(base_col, "", u.MaterialProperty.MP_BASE_COLOR)
    mat_lib.connect_material_property(em_mul, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    mat_lib.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    mat_lib.connect_material_property(spec, "", u.MaterialProperty.MP_SPECULAR)
    mat_lib.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    return mat


def resample_footpath(knots, step_cm=165.0):
    """Smooth polyline resample with cumulative distance & unit tangent."""
    cum = [0.0]
    for a, b in zip(knots, knots[1:]):
        cum.append(cum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    total = cum[-1]

    def eval_at(d):
        d = max(0.0, min(total, d))
        for i in range(len(knots) - 1):
            if d <= cum[i + 1] or i == len(knots) - 2:
                span = max(1e-4, cum[i + 1] - cum[i])
                t = max(0.0, min(1.0, (d - cum[i]) / span))
                x = knots[i][0] + (knots[i + 1][0] - knots[i][0]) * t
                y = knots[i][1] + (knots[i + 1][1] - knots[i][1]) * t
                dx = knots[i + 1][0] - knots[i][0]
                dy = knots[i + 1][1] - knots[i][1]
                ln = max(1e-4, math.hypot(dx, dy))
                return x, y, dx / ln, dy / ln
        return knots[-1][0], knots[-1][1], 0.0, 1.0

    pts = []
    d = 80.0
    while d < total - 60.0:
        x, y, tx, ty = eval_at(d)
        pts.append((d, x, y, tx, ty))
        d += step_cm
    return total, eval_at, pts


def dist_to_polyline_sq(px, py, knots):
    best = 1e18
    for (ax, ay), (bx, by) in zip(knots, knots[1:]):
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        if l2 < 1e-4:
            d2 = (px - ax) ** 2 + (py - ay) ** 2
        else:
            t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
            qx, qy = ax + dx * t, ay + dy * t
            d2 = (px - qx) ** 2 + (py - qy) ** 2
        if d2 < best:
            best = d2
    return best


def backup_maps():
    BEFORE_DIR.mkdir(parents=True, exist_ok=True)
    for mname in ("L_ForestPathVillage.umap", "L_ForestPathForest.umap"):
        src = Path("D:/FPS3D/FPSGAME/Content/GameMaps") / mname
        dst = BEFORE_DIR / f"{src.stem}.before_outpost.umap"
        if src.exists() and not dst.exists():
            shutil.copy2(src, dst)


def install_witchhut_and_footpath(amber_brew_mat):
    imp = json.loads(IMPORT_RECEIPT.read_text(encoding="utf-8"))
    Q = {k: v["mesh_path"] for k, v in imp["quixel_3d"].items()}
    A = {k: v["mesh_path"] for k, v in imp["arch_meshes"].items()}

    backup_maps()
    fallback_gz = build_ground_sampler()

    world = save_utils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError(f"Could not load {VILLAGE_MAP}")
    lvl_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if lvl_sub:
        lvl_sub.set_current_level_by_name("L_ForestPathVillage")

    # Cleanly remove prior WitchHut_Compound & WitchHut_OutpostFootpath (idempotent!)
    for act in list(actors_sub.get_all_level_actors()):
        lbl = act.get_actor_label()
        atags = {str(t) for t in act.tags}
        if lbl in ("WitchHut_Compound", "WitchHut_OutpostFootpath") or "WitchHut.R1" in atags or "WitchHut.OutpostFootpath" in atags:
            actors_sub.destroy_actor(act)

    # Prune intruding PCGVolume trees & meadow grass around WitchHut clearing AND along 142.1m Footpath corridor!
    pruned_trees, pruned_grass = 0, 0
    dirty_sublevels = set()
    for act in list(actors_sub.get_all_level_actors()):
        lbl = act.get_actor_label()
        is_pcg = isinstance(act, u.PCGVolume)
        is_meadow = isinstance(act, u.ForestVillageRegion) or lbl.startswith("Forest meadow")
        if not (is_pcg or is_meadow):
            continue
        for comp in act.get_components_by_class(u.InstancedStaticMeshComponent):
            sm = comp.static_mesh
            if not sm:
                continue
            sm_lo = sm.get_name().lower()
            if is_meadow and not any(k in sm_lo for k in ("grass", "plant", "fern", "bush", "flower", "shrub")):
                continue
            n = comp.get_instance_count()
            if n == 0:
                continue
            kept = []
            removed = 0
            for idx in range(n):
                tf = comp.get_instance_transform(idx, True)
                wx = float(tf.translation.x)
                wy = float(tf.translation.y)
                lx = wx - HUT_CX_CM
                ly = wy - HUT_CY_CM
                if is_pcg:
                    if lx * lx + ly * ly <= 1220.0 * 1220.0:
                        removed += 1
                        continue
                    if dist_to_polyline_sq(wx, wy, FOOTPATH_KNOTS) <= 275.0 * 275.0:
                        removed += 1
                        continue
                else:
                    in_cottage = (-335.0 <= lx <= 335.0) and (-660.0 <= ly <= 220.0)
                    in_caul = ((lx - 265.0) ** 2 + (ly - 240.0) ** 2) <= 185.0 ** 2
                    in_prep = ((lx - 435.0) ** 2 + (ly - 108.0) ** 2) <= 125.0 ** 2
                    in_cage = ((lx + 255.0) ** 2 + (ly - 275.0) ** 2) <= 255.0 ** 2
                    in_path = (-140.0 <= lx <= 180.0) and (150.0 <= ly <= 420.0)
                    in_footpath = dist_to_polyline_sq(wx, wy, FOOTPATH_KNOTS) <= 135.0 * 135.0
                    if in_cottage or in_caul or in_prep or in_cage or in_path or in_footpath:
                        removed += 1
                        continue
                kept.append(tf)
            if removed > 0:
                act.modify()
                comp.modify()
                comp.clear_instances()
                if kept:
                    comp.add_instances(kept, False, True, False)
                pkg_name = act.get_outermost().get_name()
                if pkg_name != VILLAGE_MAP:
                    dirty_sublevels.add(pkg_name)
                if is_pcg:
                    pruned_trees += removed
                else:
                    pruned_grass += removed
    u.log(f"[WITCH-OUTPOST-CLEAR] pruned_pcg_trees={pruned_trees} pruned_grass={pruned_grass} sublevels={sorted(dirty_sublevels)}")

    obj_world_static = [getattr(u.ObjectTypeQuery, "ECC_WORLD_STATIC", u.ObjectTypeQuery.OBJECT_TYPE_QUERY1)]
    gz_cache = {}

    def gz_cm(x_cm: float, y_cm: float) -> float:
        key = (int(round(x_cm)), int(round(y_cm)))
        if key in gz_cache:
            return gz_cache[key]
        hits = u.SystemLibrary.line_trace_multi_for_objects(
            world,
            u.Vector(x_cm, y_cm, 8000.0),
            u.Vector(x_cm, y_cm, -2000.0),
            obj_world_static,
            True,
            [],
            u.DrawDebugTrace.NONE,
            True,
        )
        val = None
        for h in hits:
            ht = h.to_tuple()
            h_act = ht[9]
            if isinstance(h_act, (u.Landscape, u.LandscapeProxy)):
                val = float(ht[4].z)
                break
        if val is None:
            val = fallback_gz(x_cm, y_cm)
        gz_cache[key] = val
        return val

    base_z = gz_cm(HUT_CX_CM, HUT_CY_CM)

    def gz_rel(lx: float, ly: float) -> float:
        return gz_cm(HUT_CX_CM + lx, HUT_CY_CM + ly) - base_z

    subs = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    handles = u.SubobjectDataBlueprintFunctionLibrary

    root_loc = u.Vector(HUT_CX_CM, HUT_CY_CM, base_z)
    actor = actors_sub.spawn_actor_from_class(u.Actor, root_loc, u.Rotator(pitch=0.0, yaw=0.0, roll=0.0))
    actor.set_actor_label("WitchHut_Compound")
    actor.tags = ["WitchHut.R1", "WitchHut.R2", "WitchHut.R3"]

    if not actor.root_component:
        root_p = subs.k2_gather_subobject_data_for_instance(actor)[0]
        subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=root_p, new_class=u.SceneComponent))
    actor.root_component.set_mobility(u.ComponentMobility.STATIC)
    actor.set_actor_transform(make_tf((HUT_CX_CM, HUT_CY_CM, base_z)), False, True)
    parent = subs.k2_gather_subobject_data_for_instance(actor)[0]

    def add_sub_to(parent_handle, cls):
        h, err = subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent_handle, new_class=cls))
        c = handles.get_associated_object(handles.get_data(h))
        if not c:
            raise RuntimeError(f"Failed adding {cls}: {err}")
        c.modify()
        return c

    def add_sub(cls):
        return add_sub_to(parent, cls)

    mesh_cache = {}

    def get_sm(path: str):
        clean = path.split(".")[0]
        if clean not in mesh_cache:
            obj = u.load_asset(clean)
            if not obj:
                raise RuntimeError(f"Missing StaticMesh: {clean}")
            mesh_cache[clean] = obj
        return mesh_cache[clean]

    def sm_bounds(path: str):
        bb = get_sm(path).get_bounding_box()
        return (
            (float(bb.min.x), float(bb.min.y), float(bb.min.z)),
            (float(bb.max.x), float(bb.max.y), float(bb.max.z)),
        )

    groups = defaultdict(list)
    role_counts = Counter()

    def queue_mesh(role: str, path: str, tf, solid=False, shadow=False, cull=4500.0, extra_tags=(), movable=False, override_mat=None):
        get_sm(path)
        mat_key = override_mat.get_path_name() if override_mat is not None else ""
        key = (path.split(".")[0], bool(solid), bool(shadow), int(cull), tuple(extra_tags), bool(movable), mat_key)
        groups[key].append((tf, override_mat))
        role_counts[role] += 1

    def seat_standing(role: str, path: str, lx: float, ly: float, z_surf: float, yaw=0.0,
                      scale=1.0, sink=0.0, pitch=0.0, roll=0.0, solid=False, shadow=False, cull=4500.0, extra_tags=()):
        bmin, bmax = sm_bounds(path)
        rot = u.Rotator(pitch=float(pitch), yaw=float(yaw), roll=float(roll))
        basis = u.Transform(rotation=rot, scale=u.Vector(scale, scale, scale))
        corners = [
            u.MathLibrary.transform_location(basis, u.Vector(x, y, z))
            for x in (bmin[0], bmax[0])
            for y in (bmin[1], bmax[1])
            for z in (bmin[2], bmax[2])
        ]
        r_min_x = min(c.x for c in corners); r_max_x = max(c.x for c in corners)
        r_min_y = min(c.y for c in corners); r_max_y = max(c.y for c in corners)
        r_min_z = min(c.z for c in corners); r_max_z = max(c.z for c in corners)
        ox = lx - 0.5 * (r_min_x + r_max_x)
        oy = ly - 0.5 * (r_min_y + r_max_y)
        oz = z_surf - r_min_z - sink
        queue_mesh(role, path, make_tf((ox, oy, oz), yaw=yaw, pitch=pitch, roll=roll, scale=scale),
                   solid=solid, shadow=shadow, cull=cull, extra_tags=extra_tags)
        return r_max_z - r_min_z

    def seat_fitted(role: str, path: str, lx: float, ly: float, z_surf: float, yaw=0.0,
                    target_cm=22.0, sink=0.0, pitch=0.0, roll=0.0, solid=False, shadow=False, cull=3200.0, extra_tags=()):
        bmin, bmax = sm_bounds(path)
        span = max(bmax[0] - bmin[0], bmax[1] - bmin[1], bmax[2] - bmin[2], 1e-3)
        sc = target_cm / span
        return seat_standing(role, path, lx, ly, z_surf, yaw=yaw, scale=sc, sink=sink,
                             pitch=pitch, roll=roll, solid=solid, shadow=shadow, cull=cull, extra_tags=extra_tags)

    WILD = ("WitchHut.Wild",)
    OCC = ("WitchHut.Occupied",)

    # =========================================================================
    # 1. HERO WALKABLE COTTAGE & INTERIOR (Shared Shell + Wild/Occupied Props)
    # =========================================================================
    cot_x, cot_y = 0.0, -340.0
    cot_max_gz = max(
        gz_rel(cot_x + dx, cot_y + dy)
        for dx in (-265.0, -135.0, 0.0, 135.0, 265.0)
        for dy in (-265.0, -130.0, 0.0, 130.0, 250.0, 395.0)
    )
    cot_z = cot_max_gz + 4.0
    floor_z = cot_z + 24.0
    porch_z = cot_z + 22.0

    def c_xy(dx, dy):
        return (cot_x + dx, cot_y + dy)

    queue_mesh("HeroCottage", A["SM_WitchHut_Cottage_R2"], make_tf((cot_x, cot_y, cot_z)),
               solid=True, shadow=True, cull=38000.0, extra_tags=("WitchHut.Solid",))

    d_min, d_max = sm_bounds(NORM_DOOR)
    d_scale = 212.0 / max(d_max[2] - d_min[2], 1.0)
    queue_mesh("CottageDoor", NORM_DOOR,
               make_tf((cot_x - 62.0, cot_y + 236.0, floor_z - d_min[2] * d_scale), yaw=-112.0, scale=d_scale),
               solid=False, shadow=True, cull=12000.0)

    # Interior fireplace & hearth (creepy bones & witch staff tagged WitchHut.Wild!)
    seat_standing("InteriorFireplace", Q["medieval_fireplace"], *c_xy(-96.0, -214.0), floor_z, yaw=0.0, scale=1.0, solid=True, shadow=True, cull=9000.0)
    seat_fitted("HearthLogs", Q["burnt_firepit_wood"], *c_xy(-96.0, -182.0), floor_z + 6.0, yaw=17.0, target_cm=54.0, cull=4000.0)
    seat_fitted("HearthSidePot", Q["cauldron_iron_side"], *c_xy(16.0, -198.0), floor_z, yaw=37.0, target_cm=46.0, solid=True, cull=4500.0)
    seat_fitted("HearthKindling", Q["burnt_firepit_wood"], *c_xy(-14.0, -158.0), floor_z, yaw=-42.0, target_cm=44.0, cull=3500.0)
    seat_fitted("HearthBones", Q["animal_bones_set"], *c_xy(-42.0, -142.0), floor_z, yaw=68.0, target_cm=34.0, cull=3200.0, extra_tags=WILD)
    seat_fitted("WitchStaff", WITCH_STAFF, *c_xy(-94.0, 212.0), floor_z, yaw=23.0, target_cm=166.0, pitch=10.0, roll=-6.0, cull=4000.0, extra_tags=WILD)

    # Interior Apothecary Worktable
    tbl_x, tbl_y = c_xy(136.0, -24.0)
    tbl_h = seat_standing("ApothecaryTable", Q["medieval_table"], tbl_x, tbl_y, floor_z, yaw=86.5, scale=1.0, solid=True, shadow=True, cull=7000.0)
    tbl_top = floor_z + tbl_h - 1.0
    seat_fitted("TableManual", ALC_MANUAL_OPEN, tbl_x - 10.0, tbl_y + 22.0, tbl_top, yaw=-68.0, target_cm=38.0)
    seat_fitted("TableTray", ALC_TRAY, tbl_x + 14.0, tbl_y - 16.0, tbl_top, yaw=108.0, target_cm=42.0)
    seat_fitted("TableRedRoot", ALC_REDROOT, tbl_x + 21.0, tbl_y - 31.0, tbl_top + 2.0, yaw=31.0, target_cm=16.0)
    seat_fitted("TableBlueFungus", ALC_BLUEFUNGUS, tbl_x + 5.0, tbl_y - 24.0, tbl_top + 2.0, yaw=-48.0, target_cm=15.0)
    seat_fitted("TableBaseFluid", ALC_BASEFLUID, tbl_x + 18.0, tbl_y - 2.0, tbl_top + 2.0, yaw=122.0, target_cm=18.0)
    seat_fitted("TableCatalyst", ALC_CATALYST, tbl_x - 13.0, tbl_y - 48.0, tbl_top, yaw=57.0, target_cm=17.0)
    seat_fitted("TableWitchBottleA", WITCH_BOTTLE, tbl_x - 20.0, tbl_y + 58.0, tbl_top, yaw=27.0, target_cm=22.0, extra_tags=WILD)
    seat_fitted("TableWitchBottleTipped", WITCH_BOTTLE, tbl_x + 12.0, tbl_y + 54.0, tbl_top, yaw=-52.0, pitch=90.0, target_cm=20.0, extra_tags=WILD)
    seat_fitted("TablePotionMed", POT_MEDIUM, tbl_x - 5.0, tbl_y + 66.0, tbl_top, yaw=64.0, target_cm=17.0)
    seat_fitted("TablePotionHigh", POT_HIGH, tbl_x + 24.0, tbl_y + 31.0, tbl_top, yaw=-19.0, target_cm=19.0)
    seat_fitted("TableCerBottles", Q["ceramic_bottles_pack"], tbl_x + 23.0, tbl_y - 59.0, tbl_top, yaw=47.0, target_cm=23.0)
    seat_fitted("TableScrolls", Q["medieval_scrolls"], tbl_x - 21.0, tbl_y - 14.0, tbl_top, yaw=33.0, target_cm=29.0)
    seat_fitted("TableScrollsB", Q["medieval_scrolls"], tbl_x + 4.0, tbl_y + 42.0, tbl_top, yaw=-74.0, target_cm=22.0)
    seat_fitted("TableCandleA", Q["beeswax_candle_a"], tbl_x - 29.0, tbl_y + 52.0, tbl_top, yaw=18.0, target_cm=20.0)
    seat_fitted("TableCandleB", Q["beeswax_candle_b"], tbl_x + 26.0, tbl_y + 11.0, tbl_top, yaw=-58.0, target_cm=16.0)
    seat_standing("TableDish", TAVERN_DISH, tbl_x - 16.0, tbl_y - 62.0, tbl_top, yaw=34.0, scale=0.82, cull=2800.0)
    seat_fitted("TableDishFungi", ECO_FUNGI_A, tbl_x - 15.0, tbl_y - 61.0, tbl_top + 2.0, yaw=62.0, target_cm=13.0)
    tb1_h = seat_fitted("TableBookStack1", MAGIC_BOOK_FMT.format(7), tbl_x - 23.0, tbl_y - 36.0, tbl_top, yaw=28.0, pitch=90.0, target_cm=23.0)
    seat_fitted("TableBookStack2", MAGIC_BOOK_FMT.format(10), tbl_x - 21.5, tbl_y - 34.5, tbl_top + tb1_h, yaw=-14.0, pitch=90.0, target_cm=22.0)
    seat_standing("TableStool", SMITH_STOOL, tbl_x - 76.0, tbl_y + 4.0, floor_z, yaw=43.0, scale=1.0, solid=True, cull=4500.0)
    seat_fitted("UnderTableTippedJar", Q["old_ceramic_jar"], tbl_x + 4.0, tbl_y + 24.0, floor_z, yaw=128.0, pitch=84.0, target_cm=32.0, cull=3500.0, extra_tags=WILD)
    seat_fitted("UnderTableScroll", Q["medieval_scrolls"], tbl_x - 12.0, tbl_y - 26.0, floor_z, yaw=52.0, target_cm=28.0, cull=3000.0)
    seat_standing("CornerBrokenStool", TAVERN_BROKEN_STOOL, *c_xy(212.0, 56.0), floor_z, yaw=-134.0, scale=0.92, cull=3800.0, extra_tags=WILD)

    # Rear-Right Apothecary Dispensary Shelf
    sh_x, sh_y = c_xy(145.0, -224.0)
    seat_standing("ApothecaryShelf", A["SM_WitchHut_Shelf_R2"], sh_x, sh_y, floor_z, yaw=-2.5, scale=1.0, solid=True, shadow=True, cull=7000.0)

    def sh_pt(dx, dy):
        r = math.radians(-2.5)
        return (sh_x + dx * math.cos(r) - dy * math.sin(r), sh_y + dx * math.sin(r) + dy * math.cos(r))

    seat_fitted("ShelfR1Basket", Q["old_wicker_basket"], *sh_pt(-44.0, 3.5), floor_z + 16.0, yaw=26.0, target_cm=34.0)
    seat_fitted("ShelfR1ShroomA", Q["bolete_mushrooms"], *sh_pt(-46.5, 2.5), floor_z + 29.0, yaw=48.0, target_cm=17.0)
    seat_fitted("ShelfR1ShroomB", ECO_FUNGI_A, *sh_pt(-38.0, 5.5), floor_z + 28.0, yaw=-22.0, target_cm=13.0)
    seat_fitted("ShelfR1Scroll", Q["medieval_scrolls"], *sh_pt(-17.0, 8.5), floor_z + 16.0, yaw=-44.0, target_cm=24.0)
    seat_fitted("ShelfR1Catalyst", ALC_CATALYST, *sh_pt(-18.0, -5.5), floor_z + 16.0, yaw=35.0, target_cm=17.0)
    seat_fitted("ShelfR1Jar", Q["old_ceramic_jar"], *sh_pt(6.0, -2.5), floor_z + 16.0, yaw=118.0, target_cm=33.0)
    seat_fitted("ShelfR1Tankard", TAVERN_TANKARD, *sh_pt(25.5, 8.0), floor_z + 16.0, yaw=-62.0, target_cm=17.0)
    seat_fitted("ShelfR1BrokenBowl", TAVERN_BROKEN_BOWL, *sh_pt(43.0, 7.5), floor_z + 16.0, yaw=34.0, target_cm=20.0, extra_tags=WILD)
    seat_fitted("ShelfR1MiniPot", Q["cauldron_iron_side"], *sh_pt(49.0, -5.0), floor_z + 16.0, yaw=72.0, target_cm=27.0)

    seat_fitted("ShelfR2Jar", Q["old_ceramic_jar"], *sh_pt(-50.0, -2.0), floor_z + 66.0, yaw=42.0, target_cm=27.0)
    seat_fitted("ShelfR2CerBottle", Q["ceramic_bottles_pack"], *sh_pt(-31.0, 7.5), floor_z + 66.0, yaw=-18.0, target_cm=22.0)
    seat_fitted("ShelfR2Root", ALC_REDROOT, *sh_pt(-17.0, -4.5), floor_z + 66.0, yaw=65.0, target_cm=18.0)
    seat_standing("ShelfR2Dish", TAVERN_DISH, *sh_pt(2.0, 2.5), floor_z + 66.0, yaw=24.0, scale=0.76, cull=2800.0)
    seat_fitted("ShelfR2Fungus", ALC_BLUEFUNGUS, *sh_pt(1.0, 1.5), floor_z + 68.0, yaw=-36.0, target_cm=14.0)
    seat_fitted("ShelfR2Shroom", Q["bolete_mushrooms"], *sh_pt(7.5, 5.0), floor_z + 68.0, yaw=74.0, target_cm=12.0)
    seat_fitted("ShelfR2Bones", Q["animal_bones_set"], *sh_pt(17.0, 8.5), floor_z + 66.0, yaw=-32.0, target_cm=27.0, extra_tags=WILD)
    seat_fitted("ShelfR2WitchBot", WITCH_BOTTLE, *sh_pt(34.0, -5.5), floor_z + 66.0, yaw=78.0, target_cm=20.0, extra_tags=WILD)
    seat_fitted("ShelfR2Candle", Q["beeswax_candle_b"], *sh_pt(30.5, 7.0), floor_z + 66.0, yaw=-25.0, target_cm=16.0)
    seat_fitted("ShelfR2Pitcher", TAVERN_PITCHER, *sh_pt(50.5, 1.5), floor_z + 66.0, yaw=-132.0, target_cm=24.0)

    seat_fitted("ShelfBook1", MAGIC_BOOK_FMT.format(1), *sh_pt(-58.5, -2.0), floor_z + 118.0, yaw=175.0, target_cm=24.0)
    seat_fitted("ShelfBook2", MAGIC_BOOK_FMT.format(2), *sh_pt(-51.8,  2.0), floor_z + 118.0, yaw=182.0, target_cm=24.0)
    seat_fitted("ShelfBook3", MAGIC_BOOK_FMT.format(3), *sh_pt(-45.2, -1.0), floor_z + 118.0, yaw=178.0, target_cm=24.0)
    seat_fitted("ShelfBookLean", MAGIC_BOOK_FMT.format(4), *sh_pt(-33.8, 0.8), floor_z + 118.0, yaw=181.0, roll=-24.0, target_cm=24.0)
    sb1_h = seat_fitted("ShelfBookFlat1", MAGIC_BOOK_FMT.format(5), *sh_pt(-6.0, 1.5), floor_z + 118.0, yaw=-16.0, pitch=90.0, target_cm=23.5)
    sb2_h = seat_fitted("ShelfBookFlat2", MAGIC_BOOK_FMT.format(8), *sh_pt(-4.5, 3.0), floor_z + 118.0 + sb1_h, yaw=21.0, pitch=90.0, target_cm=22.5)
    seat_fitted("ShelfBookCandle", Q["beeswax_candle_a"], *sh_pt(-9.0, 4.5), floor_z + 118.0 + sb1_h + sb2_h, yaw=14.0, target_cm=15.5)
    seat_fitted("ShelfBookVial", POT_COMMON, *sh_pt(1.0, -0.5), floor_z + 118.0 + sb1_h + sb2_h, yaw=52.0, target_cm=13.0)
    seat_fitted("ShelfR3PotMed", POT_MEDIUM, *sh_pt(22.0, -5.5), floor_z + 118.0, yaw=38.0, target_cm=17.0)
    seat_fitted("ShelfR3WitchBot", WITCH_BOTTLE, *sh_pt(34.5, 5.5), floor_z + 118.0, yaw=-44.0, target_cm=21.0, extra_tags=WILD)
    seat_fitted("ShelfR3PotSpec", POT_SPECIAL, *sh_pt(46.0, -3.5), floor_z + 118.0, yaw=112.0, target_cm=19.0)
    seat_fitted("ShelfR3TippedBot", Q["ceramic_bottles_pack"], *sh_pt(53.5, 8.5), floor_z + 118.0, yaw=58.0, pitch=90.0, target_cm=19.5)

    seat_fitted("ShelfSkull", Q["horned_animal_skull"], *sh_pt(-35.0, 5.5), floor_z + 168.0, yaw=-28.0, pitch=-4.0, target_cm=29.0, extra_tags=WILD)
    seat_fitted("ShelfR4ScrollA", Q["medieval_scrolls"], *sh_pt(-2.0, 7.5), floor_z + 168.0, yaw=14.0, target_cm=23.0)
    seat_fitted("ShelfR4ScrollB", Q["medieval_scrolls"], *sh_pt(6.0, -3.0), floor_z + 168.0, yaw=-26.0, target_cm=20.0)
    seat_fitted("ShelfR4Candle", Q["beeswax_candle_b"], *sh_pt(16.0, 8.5), floor_z + 168.0, yaw=32.0, target_cm=14.5)
    seat_standing("ShelfSieve", HERB_SIEVE, *sh_pt(37.5, 2.0), floor_z + 168.0, yaw=48.0, scale=0.68, cull=3000.0)
    seat_fitted("ShelfFungiTopA", Q["bolete_mushrooms"], *sh_pt(35.5, 1.0), floor_z + 169.5, yaw=18.0, target_cm=13.0)
    seat_fitted("ShelfFungiTopB", ECO_FUNGI_B, *sh_pt(41.5, 4.5), floor_z + 169.5, yaw=-64.0, target_cm=10.5)
    seat_fitted("ShelfR4TippedVial", POT_COMMON, *sh_pt(56.0, 8.5), floor_z + 168.0, yaw=-38.0, pitch=90.0, target_cm=13.5)

    dr_x, dr_y = c_xy(-212.0, 118.0)
    seat_standing("HerbDryingStand", HERB_STAND, dr_x, dr_y, floor_z, yaw=84.0, scale=1.0, solid=True, shadow=False, cull=6000.0)
    for dy, hp, tyaw, dz, troll in (
        (-44, HERB_DRY, 76, 3.0, 5.0), (-19, HERB_FLOWER, -104, -5.0, -4.0),
        (11, HERB_DRY, -78, 1.0, 7.0), (41, HERB_FLOWER, 108, -3.0, -6.0),
    ):
        queue_mesh("HangingHerb", hp, make_tf((dr_x + dy * 0.08, dr_y + dy, floor_z + 162.0 + dz), yaw=tyaw, roll=troll), cull=3800.0)
    seat_standing("HerbSieve", HERB_SIEVE, dr_x + 4.0, dr_y - 22.0, floor_z + 20.0, yaw=38.0, scale=0.76, cull=3200.0)
    seat_fitted("HerbBasket", Q["old_wicker_basket"], *c_xy(-191.0, 179.0), floor_z, yaw=47.0, target_cm=48.0, solid=False, cull=4200.0)
    seat_fitted("BasketShroom", Q["bolete_mushrooms"], *c_xy(-194.0, 176.0), floor_z + 22.0, yaw=28.0, target_cm=22.0, cull=3200.0)
    seat_fitted("FloorSpilledShroom", Q["bolete_mushrooms"], *c_xy(-158.0, 172.0), floor_z, yaw=-54.0, pitch=68.0, target_cm=16.0, cull=3000.0, extra_tags=WILD)

    seat_standing("WitchBed", SMITH_BED, *c_xy(-196.0, -86.0), floor_z, yaw=88.0, scale=0.96, solid=True, shadow=False, cull=7000.0)
    seat_standing("InteriorChest", WH_CHEST, *c_xy(-196.0, 10.0), floor_z, yaw=101.0, scale=0.88, solid=True, shadow=False, cull=5500.0)
    seat_fitted("ChestTopScroll", Q["medieval_scrolls"], *c_xy(-198.0, 6.0), floor_z + 52.0, yaw=32.0, target_cm=26.0, cull=3200.0)
    seat_standing("InteriorBarrel", WH_BARREL, *c_xy(210.0, 175.0), floor_z, yaw=27.0, scale=0.90, solid=True, shadow=False, cull=5500.0)
    seat_standing("InteriorSack", WH_SACK_BURLAP, *c_xy(158.0, 192.0), floor_z, yaw=-41.0, scale=0.86, solid=False, shadow=False, cull=4500.0)
    seat_fitted("InteriorJarFloor", Q["old_ceramic_jar"], *c_xy(201.0, 118.0), floor_z, yaw=67.0, target_cm=38.0, cull=4000.0)
    seat_fitted("InteriorFloorBones", Q["animal_bones_set"], *c_xy(174.0, 148.0), floor_z, yaw=-24.0, target_cm=32.0, cull=3200.0, extra_tags=WILD)

    seat_standing("WinPotW", HERB_POT, *c_xy(-244.0, -34.0), floor_z + 94.0, yaw=28.0, scale=0.85, cull=3200.0)
    seat_fitted("WinScrollW", Q["medieval_scrolls"], *c_xy(-243.0, 14.0), floor_z + 94.0, yaw=76.0, target_cm=24.0, cull=3000.0)
    seat_fitted("WinCandleE", Q["beeswax_candle_a"], *c_xy(244.0, -18.0), floor_z + 94.0, yaw=20.0, target_cm=19.0, cull=3200.0)
    seat_fitted("WinBottleE", POT_HIGH, *c_xy(243.0, 12.0), floor_z + 94.0, yaw=-42.0, target_cm=18.0, cull=3000.0)
    seat_fitted("WinBottleFL", WITCH_BOTTLE, *c_xy(-172.0, 224.0), floor_z + 94.0, yaw=-25.0, target_cm=20.0, cull=3200.0, extra_tags=WILD)
    seat_fitted("WinShroomFL", Q["bolete_mushrooms"], *c_xy(-142.0, 224.0), floor_z + 94.0, yaw=52.0, target_cm=15.0, cull=3000.0)
    seat_fitted("WinCandleFR", Q["beeswax_candle_b"], *c_xy(148.0, 224.0), floor_z + 94.0, yaw=40.0, target_cm=18.0, cull=3200.0)
    seat_fitted("WinJarFR", Q["ceramic_bottles_pack"], *c_xy(176.0, 223.0), floor_z + 94.0, yaw=-31.0, target_cm=21.0, cull=3000.0)

    # Porch & Exterior Cottage Dressing
    lp_min, lp_max = sm_bounds(Q["hanging_iron_lamp"])
    lamp_h = lp_max[2] - lp_min[2]
    porch_lamp_xy = c_xy(86.0, 436.0)
    porch_lamp_z = cot_z + 234.0 - lamp_h
    seat_standing("PorchHangingLamp", Q["hanging_iron_lamp"], porch_lamp_xy[0], porch_lamp_xy[1], porch_lamp_z, yaw=18.0, scale=1.0, shadow=False, cull=7500.0)
    crate_h = seat_standing("PorchCrate", WH_CRATE_A, *c_xy(-168.0, 312.0), porch_z, yaw=23.0, scale=0.86, solid=True, shadow=False, cull=6000.0)
    seat_fitted("PorchCrateJar", Q["old_ceramic_jar"], *c_xy(-174.0, 307.0), porch_z + crate_h, yaw=-34.0, target_cm=33.0, cull=4000.0)
    seat_standing("PorchCrateTankard", TAVERN_TANKARD, *c_xy(-144.0, 324.0), porch_z + crate_h, yaw=52.0, scale=1.0, cull=3200.0)
    seat_fitted("PorchCrateBrokenBowl", TAVERN_BROKEN_BOWL, *c_xy(-158.0, 336.0), porch_z + crate_h, yaw=-18.0, target_cm=19.0, cull=3200.0, extra_tags=WILD)
    seat_standing("PorchBarrel", WH_BARREL, *c_xy(168.0, 302.0), porch_z, yaw=-19.0, scale=0.92, solid=True, shadow=False, cull=6000.0)
    seat_fitted("PorchBasket", Q["old_wicker_basket"], *c_xy(154.0, 360.0), porch_z, yaw=64.0, target_cm=46.0, cull=4500.0)
    seat_fitted("PorchBasketShroom", Q["bolete_mushrooms"], *c_xy(156.0, 358.0), porch_z + 18.0, yaw=18.0, target_cm=19.0, cull=3200.0)
    seat_standing("PorchSack", WH_SACK_JUTE, *c_xy(-126.0, 366.0), porch_z, yaw=-31.0, scale=0.82, cull=4500.0)
    seat_fitted("PorchBones", Q["animal_bones_set"], *c_xy(118.0, 344.0), porch_z, yaw=27.0, target_cm=34.0, cull=3500.0, extra_tags=WILD)
    for hx, hdy, hdz, hyaw, hp in (
        (-182.0, 376.0,  2.0, -34.0, HERB_DRY),
        (-136.0, 381.0, -6.0,  58.0, HERB_FLOWER),
        ( 142.0, 374.0, -3.0, -72.0, HERB_DRY),
        ( 186.0, 380.0,  4.0,  24.0, HERB_DRY),
        ( 164.0, 378.0, -8.0, 118.0, HERB_FLOWER),
    ):
        queue_mesh("PorchHangingHerb", hp, make_tf((*c_xy(hx, hdy), cot_z + 244.0 + hdz), yaw=hyaw), cull=4500.0)

    for ipath, (ix, iy), iz, iyaw, isc in (
        (NORM_IVY_A, c_xy(-276.0, 120.0), cot_z + 25.0, 90.0, 0.92),
        (NORM_IVY_B, c_xy(-276.0, -135.0), cot_z + 30.0, 90.0, 0.96),
        (NORM_IVY_C, c_xy(276.0, 110.0), cot_z + 20.0, -90.0, 0.90),
        (NORM_IVY_A, c_xy(276.0, -145.0), cot_z + 35.0, -90.0, 0.95),
        (NORM_IVY_B, c_xy(90.0, -278.0), cot_z + 28.0, 180.0, 1.02),
    ):
        queue_mesh("WallIvy", ipath, make_tf((ix, iy, iz), yaw=iyaw, scale=isc), cull=11000.0)
    for dx, dy, dz, iyaw, isc in (
        (-228.0, 254.0, cot_z + 40.0, 0.0, 0.95),
        (226.0,  254.0, cot_z + 35.0, 180.0, 0.88),
        (-268.0, -24.0, cot_z + 18.0, 90.0, 1.05),
        (268.0,  -42.0, cot_z + 22.0, -90.0, 1.00),
    ):
        seat_standing("QuixelIvy", Q["english_ivy"], *c_xy(dx, dy), dz, yaw=iyaw, scale=isc, cull=9000.0)

    # =========================================================================
    # 2. HERO OUTDOOR CAULDRON BREWING ZONE (Wild Green vs Occupied Warm Amber!)
    # =========================================================================
    caul_x, caul_y = 265.0, 240.0
    caul_max_gz = max(gz_rel(caul_x + dx, caul_y + dy) for dx in (-95.0, 0.0, 95.0) for dy in (-95.0, 0.0, 95.0))
    caul_z = caul_max_gz + 2.0
    queue_mesh("CauldronRig", A["SM_WitchHut_CauldronRig_R2"], make_tf((caul_x, caul_y, caul_z), yaw=-22.0),
               solid=True, shadow=True, cull=24000.0, extra_tags=("WitchHut.Solid",))
    caul_h = seat_standing("HeroQuixelCauldron", Q["cauldron_iron_hero"], caul_x, caul_y, caul_z + 28.0, yaw=-22.0, scale=1.0, solid=False, shadow=True, cull=16000.0)
    # Wild: eerie green poison liquid
    queue_mesh("CauldronLiquidWild", A["SM_WitchHut_CauldronLiquid_R2"],
               make_tf((caul_x, caul_y, caul_z + 28.0 + caul_h * 0.74), yaw=0.0, scale=1.02),
               solid=False, shadow=False, cull=14000.0, extra_tags=WILD)
    # Occupied: warm golden-amber herbal decoction
    queue_mesh("CauldronLiquidOccupied", A["SM_WitchHut_CauldronLiquid_R2"],
               make_tf((caul_x, caul_y, caul_z + 28.0 + caul_h * 0.74), yaw=0.0, scale=1.02),
               solid=False, shadow=False, cull=14000.0, extra_tags=OCC, override_mat=amber_brew_mat)

    seat_fitted("FirepitWoodA", Q["burnt_firepit_wood"], caul_x - 4.0, caul_y + 3.0, caul_z + 6.0, yaw=18.0, target_cm=58.0, sink=4.0, cull=6500.0)
    seat_fitted("FirepitWoodB", Q["burnt_firepit_wood"], caul_x + 6.0, caul_y - 4.0, caul_z + 7.0, yaw=102.0, target_cm=54.0, sink=4.0, cull=6500.0)

    pb_x, pb_y = 435.0, 108.0
    pb_z = gz_rel(pb_x, pb_y)
    pb_h = seat_standing("OutdoorPrepBench", TAVERN_PREP, pb_x, pb_y, pb_z, yaw=-68.0, scale=0.95, sink=6.0, solid=True, shadow=True, cull=9500.0)
    pb_top = pb_z - 6.0 + pb_h
    seat_fitted("PrepPot", Q["cauldron_iron_side"], pb_x - 10.0, pb_y - 34.0, pb_top, yaw=25.0, target_cm=42.0, cull=5500.0)
    seat_fitted("PrepBottleA", WITCH_BOTTLE, pb_x + 6.0, pb_y + 12.0, pb_top, yaw=15.0, target_cm=22.0, cull=4000.0, extra_tags=WILD)
    seat_fitted("PrepBottleB", POT_SPECIAL, pb_x + 16.0, pb_y + 26.0, pb_top, yaw=-35.0, target_cm=18.0, cull=4000.0)
    seat_fitted("PrepJar", Q["old_ceramic_jar"], pb_x - 8.0, pb_y + 44.0, pb_top, yaw=64.0, target_cm=30.0, cull=4500.0)
    seat_fitted("PrepBones", Q["animal_bones_set"], pb_x + 12.0, pb_y - 8.0, pb_top, yaw=-20.0, target_cm=34.0, cull=4200.0, extra_tags=WILD)
    seat_fitted("PrepRedRoot", ALC_V3_RED, pb_x - 14.0, pb_y + 18.0, pb_top, yaw=10.0, target_cm=19.0, cull=4000.0)
    seat_standing("ChopStump", LM_CHOP_STUMP, 452.0, 255.0, gz_rel(452.0, 255.0), yaw=32.0, scale=1.0, sink=5.0, solid=True, shadow=True, cull=9500.0)
    seat_standing("BarkChips", LM_BARK_CHIP, 448.0, 260.0, gz_rel(448.0, 260.0), yaw=15.0, scale=1.05, sink=2.0, cull=4500.0)
    seat_standing("FirewoodPile", LM_LOGPILE, 398.0, -45.0, gz_rel(398.0, -45.0), yaw=78.0, scale=0.82, sink=8.0, solid=True, shadow=True, cull=12000.0)
    seat_fitted("BrewBucket", LM_BUCKET, 342.0, 326.0, gz_rel(342.0, 326.0), yaw=42.0, target_cm=42.0, sink=3.0, cull=5500.0)
    seat_fitted("BrewBasket", Q["old_wicker_basket"], 212.0, 368.0, gz_rel(212.0, 368.0), yaw=-18.0, target_cm=48.0, sink=3.0, cull=5500.0)
    seat_fitted("BrewRope", LM_ROPE, 382.0, 295.0, gz_rel(382.0, 295.0), yaw=12.0, target_cm=44.0, sink=2.0, cull=4500.0)

    # =========================================================================
    # 3. PRISON DAIS (Wild Ritual Circle -> Occupied Botanical Research Station!)
    # =========================================================================
    cage_x, cage_y = -255.0, 275.0
    cage_max_gz = max(gz_rel(cage_x + dx, cage_y + dy) for dx in (-195.0, -95.0, 0.0, 95.0, 195.0) for dy in (-195.0, -95.0, 0.0, 95.0, 195.0))
    cage_z = cage_max_gz + 2.0
    cage_floor_z = cage_z + 20.0
    queue_mesh("CageBase", A["SM_WitchHut_CageBase_R2"], make_tf((cage_x, cage_y, cage_z), yaw=18.0),
               solid=True, shadow=True, cull=28000.0, extra_tags=("WitchHut.Solid",))
    queue_mesh("CageBarrier", A["SM_WitchHut_CageBarrier_R2"], make_tf((cage_x, cage_y, cage_z), yaw=18.0),
               solid=True, shadow=False, cull=28000.0, extra_tags=("WitchHut.CageLocked", "WitchHut.Solid", "WitchHut.Wild"), movable=True)

    # Wild ritual clutter around dais
    for deg_c, rad_c, ck, csz, cpitch in (
        (38.0, 206.0, "beeswax_candle_a", 24.0, 0.0), (46.0, 202.0, "beeswax_candle_b", 16.0, 0.0),
        (114.0, 208.0, "beeswax_candle_b", 22.0, 0.0), (165.0, 205.0, "beeswax_candle_a", 19.0, 82.0),
        (232.0, 204.0, "beeswax_candle_a", 25.0, 0.0), (294.0, 208.0, "beeswax_candle_b", 18.0, 0.0),
        (303.0, 202.0, "beeswax_candle_a", 14.0, 0.0),
    ):
        ang = math.radians(deg_c)
        seat_fitted("RitualCandle", Q[ck], cage_x + rad_c * math.cos(ang), cage_y + rad_c * math.sin(ang),
                    cage_z + 10.5, yaw=deg_c + 24.0, pitch=cpitch, target_cm=csz, cull=5000.0, extra_tags=WILD)
    for deg_s, rad_s in ((52.0, 244.0), (218.0, 236.0)):
        ang = math.radians(deg_s)
        sx_s, sy_s = cage_x + rad_s * math.cos(ang), cage_y + rad_s * math.sin(ang)
        seat_fitted("RitualSkull", Q["horned_animal_skull"], sx_s, sy_s, gz_rel(sx_s, sy_s), yaw=deg_s + 162.0, target_cm=46.0, sink=3.0, cull=6000.0, extra_tags=WILD)
    seat_standing("CapturedMageChest", WH_CHEST, -388.0, 92.0, gz_rel(-388.0, 92.0), yaw=56.0, scale=0.92, sink=5.0, solid=True, shadow=True, cull=9500.0, extra_tags=WILD)
    seat_standing("CapturedMageSack", WH_SACK_BURLAP, -428.0, 148.0, gz_rel(-428.0, 148.0), yaw=34.0, scale=0.86, sink=4.0, cull=6000.0, extra_tags=WILD)
    seat_fitted("CapturedMageTippedJar", Q["old_ceramic_jar"], -362.0, 128.0, gz_rel(-362.0, 128.0), yaw=-48.0, pitch=86.0, target_cm=34.0, sink=3.0, cull=5000.0, extra_tags=WILD)
    for bx, by, bid, byaw in ((-336.0, 66.0, 2, 24.0), (-318.0, 49.0, 5, -43.0), (-354.0, 38.0, 8, 78.0), (-328.0, 84.0, 6, 134.0)):
        seat_fitted("SpilledGrimoire", MAGIC_BOOK_FMT.format(bid), bx, by, gz_rel(bx, by), yaw=byaw, target_cm=25.0, roll=90.0, sink=1.5, cull=4200.0, extra_tags=WILD)
    seat_fitted("SpilledScroll", Q["medieval_scrolls"], -312.0, 74.0, gz_rel(-312.0, 74.0), yaw=62.0, target_cm=30.0, sink=1.5, cull=4200.0, extra_tags=WILD)
    seat_fitted("RitualBones", Q["animal_bones_set"], -122.0, 456.0, gz_rel(-122.0, 456.0), yaw=35.0, target_cm=44.0, sink=2.5, cull=5000.0, extra_tags=WILD)

    # --- 3B. OCCUPIED RENOVATION PROPS (Hidden until player occupies WitchHut!) ---
    # Outdoor Botanical Specimen Sorting Table cleanly centered on the cleared octagonal stone dais!
    st_x, st_y = cage_x - 24.0, cage_y + 12.0
    st_h = seat_standing("OccSpecimenTable", TAVERN_PREP, st_x, st_y, cage_floor_z, yaw=22.0, scale=1.0, solid=True, shadow=True, cull=12000.0, extra_tags=OCC)
    st_top = cage_floor_z + st_h
    seat_fitted("OccManual", ALC_MANUAL_OPEN, st_x - 32.0, st_y - 10.0, st_top, yaw=28.0, target_cm=38.0, cull=4800.0, extra_tags=OCC)
    seat_fitted("OccTray", ALC_TRAY, st_x + 16.0, st_y + 12.0, st_top, yaw=18.0, target_cm=42.0, cull=4800.0, extra_tags=OCC)
    seat_fitted("OccRed", ALC_V3_RED, st_x + 28.0, st_y + 20.0, st_top, yaw=32.0, target_cm=18.0, cull=4200.0, extra_tags=OCC)
    seat_fitted("OccBlue", ALC_V3_BLUE, st_x + 4.0, st_y + 22.0, st_top, yaw=-24.0, target_cm=18.0, cull=4200.0, extra_tags=OCC)
    seat_fitted("OccSilver", ALC_V3_SILVER, st_x - 10.0, st_y + 18.0, st_top, yaw=45.0, target_cm=18.0, cull=4200.0, extra_tags=OCC)
    seat_fitted("OccBase", ALC_V3_BASE, st_x + 42.0, st_y - 4.0, st_top, yaw=12.0, target_cm=19.0, cull=4200.0, extra_tags=OCC)
    seat_fitted("OccPotMed", POT_MEDIUM, st_x - 52.0, st_y + 8.0, st_top, yaw=60.0, target_cm=17.0, cull=4200.0, extra_tags=OCC)
    seat_fitted("OccPotHigh", POT_HIGH, st_x - 44.0, st_y + 22.0, st_top, yaw=-15.0, target_cm=19.0, cull=4200.0, extra_tags=OCC)
    seat_fitted("OccPotSpec", POT_SPECIAL, st_x + 56.0, st_y + 16.0, st_top, yaw=38.0, target_cm=20.0, cull=4200.0, extra_tags=OCC)
    seat_fitted("OccScrollA", Q["medieval_scrolls"], st_x - 6.0, st_y - 22.0, st_top, yaw=-35.0, target_cm=28.0, cull=4200.0, extra_tags=OCC)
    seat_fitted("OccCandle", Q["beeswax_candle_a"], st_x + 52.0, st_y - 16.0, st_top, yaw=14.0, target_cm=20.0, cull=4200.0, extra_tags=OCC)
    # Outdoor Herb Drying Stand & Organized Specimen Shipping Crates on flat sunlit lawn north of dais (zero dais-rim overlap!)
    od_x, od_y = -210.0, 590.0
    seat_standing("OccDryingStand", HERB_STAND, od_x, od_y, gz_rel(od_x, od_y), yaw=30.0, scale=1.0, sink=4.0, solid=True, shadow=True, cull=9500.0, extra_tags=OCC)
    for off_u, hp, tyaw in ((-36.0, HERB_DRY, 24.0), (-12.0, HERB_FLOWER, 120.0), (14.0, HERB_DRY, -60.0), (38.0, HERB_FLOWER, 38.0)):
        rad_od = math.radians(30.0)
        hx_o = od_x + off_u * math.cos(rad_od)
        hy_o = od_y + off_u * math.sin(rad_od)
        queue_mesh("OccHangingHerb", hp, make_tf((hx_o, hy_o, gz_rel(od_x, od_y) + 158.0), yaw=tyaw), cull=5500.0, extra_tags=OCC)
    seat_standing("OccCrate1", WH_CRATE_A, -305.0, 550.0, gz_rel(-305.0, 550.0), yaw=24.0, scale=0.92, sink=4.0, solid=True, shadow=True, cull=9500.0, extra_tags=OCC)
    seat_standing("OccCrate2", WH_CRATE_A, -260.0, 635.0, gz_rel(-260.0, 635.0), yaw=-18.0, scale=0.84, sink=4.0, solid=False, shadow=False, cull=8500.0, extra_tags=OCC)
    seat_standing("OccSack1", WH_SACK_JUTE, -285.0, 512.0, gz_rel(-285.0, 512.0), yaw=18.0, scale=0.90, sink=4.0, solid=False, shadow=False, cull=6500.0, extra_tags=OCC)
    seat_standing("OccSieve", HERB_SIEVE, cage_x + 95.0, cage_y + 72.0, cage_floor_z, yaw=-26.0, scale=0.90, cull=4500.0, extra_tags=OCC)
    seat_standing("OccStool", SMITH_STOOL, st_x + 48.0, st_y - 68.0, cage_floor_z, yaw=18.0, scale=1.0, solid=True, cull=6500.0, extra_tags=OCC)

    # =========================================================================
    # 4. WILD SKULL TOTEMS vs OCCUPIED WARM LANTERN POSTS + WOODLAND RING
    # =========================================================================
    totem_specs = [
        ( 378.0,  535.0, -145.0, True),
        (-210.0,  595.0,  -35.0, True),
        (-520.0,   35.0,   15.0, False),
        ( 515.0, -215.0,  165.0, False),
    ]
    totem_lantern_lights = []
    for ti, (tx, ty, tyaw, b_lit) in enumerate(totem_specs):
        tz = gz_rel(tx, ty)
        queue_mesh("WitchTotem", A["SM_WitchHut_Totem_R2"], make_tf((tx, ty, tz), yaw=tyaw),
                   solid=True, shadow=True, cull=22000.0, extra_tags=("WitchHut.Solid", "WitchHut.Wild"))
        rad = math.radians(tyaw)
        ca, sa = math.cos(rad), math.sin(rad)
        seat_fitted("TotemSkull", Q["horned_animal_skull"], tx + ca * 10.0, ty + sa * 10.0, tz + 190.0, yaw=tyaw, target_cm=46.0, cull=9500.0, extra_tags=WILD)
        hx = tx + ca * 50.0 - sa * 5.0
        hy = ty + sa * 50.0 + ca * 5.0
        hz = tz + 219.0 - lamp_h
        seat_standing("TotemLamp", Q["hanging_iron_lamp"], hx, hy, hz, yaw=tyaw, scale=0.96, cull=11000.0, extra_tags=WILD)
        if b_lit:
            totem_lantern_lights.append((ti, hx, hy, hz + lamp_h * 0.42))
        queue_mesh("TotemHerb", HERB_DRY, make_tf((tx - ca * 42.0, ty - sa * 42.0, tz + 178.0), yaw=tyaw + 90.0), cull=6500.0, extra_tags=WILD)

    # Occupied Clearing Entrance Warm Lantern Posts (clean Normandy yard posts + 32 cm SM_Props_Lantern_02A flush on hook!)
    norm_lantern = "/Game/UnrealNormandy/StaticMeshes/SM_Props_Lantern_02A"
    nl_bmin, nl_bmax = sm_bounds(norm_lantern)
    nl_span_z = max(nl_bmax[2] - nl_bmin[2], 1e-3)
    nl_sc = 32.0 / nl_span_z
    occ_clearing_posts = [
        (270.0, 520.0, -155.0),
        (-68.0, 595.0,  -55.0),
    ]
    occ_lantern_lights = []
    for lpx, lpy, lpyaw in occ_clearing_posts:
        lpz = gz_rel(lpx, lpy)
        seat_standing("OccClearingLampPost", YARD_LAMP_POST, lpx, lpy, lpz, yaw=lpyaw, scale=1.0, sink=2.0, solid=True, shadow=True, cull=16000.0, extra_tags=OCC)
        rad = math.radians(lpyaw)
        hx = lpx + 36.0 * math.cos(rad)
        hy = lpy + 36.0 * math.sin(rad)
        hook_z = lpz - 2.0 + 232.0
        hz = hook_z - 32.0
        queue_mesh("OccClearingLamp", norm_lantern, make_tf((hx, hy, hz - nl_bmin[2] * nl_sc), yaw=lpyaw, scale=nl_sc), cull=11000.0, extra_tags=OCC)
        occ_lantern_lights.append((hx, hy, hz + 15.0))

    # Perimeter fences, dead trees, stumps, boulders, logs, courtyard flagstones, ferns & mushrooms (shared!)
    for fx, fy, fyaw, fpath in (
        (-505.0, -215.0,  94.0, LM_FENCE_PANEL), (-475.0, -470.0, 118.0, LM_FENCE_SOLID),
        (-285.0, -650.0, 166.0, LM_FENCE_PANEL), (  35.0, -680.0, 182.0, LM_FENCE_SOLID),
        ( 315.0, -630.0, -152.0, LM_FENCE_PANEL), ( 495.0, -430.0, -108.0, LM_FENCE_PANEL),
        ( 525.0,  -35.0,  -84.0, LM_FENCE_SOLID),
    ):
        seat_standing("PerimeterFence", fpath, fx, fy, gz_rel(fx, fy), yaw=fyaw, scale=1.0, sink=18.0, solid=True, shadow=False, cull=16000.0)
    for px, py, pyaw in ((-512.0, -90.0, 0.0), (-395.0, -580.0, 35.0), (175.0, -670.0, 15.0), (528.0, 92.0, -10.0)):
        seat_standing("PerimeterPost", LM_FENCE_POST, px, py, gz_rel(px, py), yaw=pyaw, scale=1.0, sink=16.0, solid=True, shadow=False, cull=16000.0)

    seat_standing("DeadTreeA", NORM_DEAD_TREE_A, -565.0, -120.0, gz_rel(-565.0, -120.0), yaw=28.0, scale=0.88, sink=28.0, solid=True, shadow=True, cull=32000.0)
    seat_standing("DeadTreeB", NORM_DEAD_TREE_B,  570.0,  220.0, gz_rel( 570.0,  220.0), yaw=-112.0, scale=0.82, sink=26.0, solid=True, shadow=True, cull=32000.0)
    for sx, sy, syaw, ssc in ((-455.0, 445.0, 24.0, 1.05), (525.0, 415.0, -68.0, 0.92), (-360.0, -525.0, 142.0, 1.12), (425.0, -495.0, 52.0, 0.95)):
        seat_standing("MossyStump", Q["mossy_tree_stump"], sx, sy, gz_rel(sx, sy), yaw=syaw, scale=ssc, sink=14.0, solid=True, shadow=True, cull=16000.0)
    for bpath, bx, by, byaw, bsc, bsink in (
        (RL_BOULDER_A, -340.0, -195.0,  24.0, 1.15, 22.0), (RL_BOULDER_B,  335.0, -230.0, -58.0, 1.08, 20.0),
        (RL_SHELF_ROCK, -445.0, 265.0,  72.0, 1.05, 18.0), (RL_BOULDER_A,  465.0, -285.0, 132.0, 1.22, 24.0),
        (RL_BOULDER_B, -165.0, -640.0,  18.0, 1.30, 26.0), (RL_BOULDER_A,  195.0, -610.0, -95.0, 1.18, 22.0),
        (RL_BOULDER_B, -495.0,  515.0,  45.0, 1.12, 22.0), (RL_BOULDER_A,  535.0,  510.0, -24.0, 1.04, 20.0),
        (NORM_STONE_MOSS_A, -278.0, -340.0, 90.0, 0.72, 16.0), (NORM_STONE_MOSS_B, 278.0, -340.0, -90.0, 0.72, 16.0),
    ):
        seat_standing("MossyBoulder", bpath, bx, by, gz_rel(bx, by), yaw=byaw, scale=bsc, sink=bsink, solid=True, shadow=False, cull=20000.0)
    for lpath, lx, ly, lyaw, lsc, lsink in (
        (RL_MOSSY_LOG, -420.0, 560.0, 34.0, 1.05, 12.0), (RL_DRIFTWOOD_A, 470.0, 490.0, -48.0, 1.00, 10.0),
        (ECO_NURSE_LOG, -520.0, -355.0, 62.0, 0.92, 14.0), (RL_DRIFTWOOD_A, 325.0, -560.0, 18.0, 0.95, 10.0),
    ):
        seat_standing("MossyLog", lpath, lx, ly, gz_rel(lx, ly), yaw=lyaw, scale=lsc, sink=lsink, solid=False, shadow=False, cull=15000.0)
    for px_f, py_f, pyaw_f, psc_f in ((-8.0, 232.0, 14.0, 1.08), (48.0, 348.0, -29.0, 0.94), (146.0, 296.0, 42.0, 0.88), (-96.0, 318.0, 61.0, 0.92), (84.0, 468.0, -18.0, 0.98), (-54.0, 178.0, -37.0, 0.84)):
        queue_mesh("CourtyardFlagstones", A["SM_WitchHut_FlagstonePad_R2"], make_tf((px_f, py_f, gz_rel(px_f, py_f) + 1.0), yaw=pyaw_f, scale=psc_f), solid=False, shadow=False, cull=14000.0)

    rng = random.Random(20261128)
    for ci, (cx_s, cy_s) in enumerate(((-138, 125), (142, 132), (-165, 175), (168, 185), (165, 315), (365, 315), (320, 125), (162, 180), (-110, 145), (-395, 365), (-220, 475), (-85, 395))):
        seat_fitted("GroundCobble", RL_COBBLE_A if (ci % 2 == 0) else RL_COBBLE_B, cx_s, cy_s, gz_rel(cx_s, cy_s), yaw=rng.uniform(0, 360), target_cm=rng.uniform(28.0, 44.0), sink=4.0, cull=6500.0)
    ferns = (RL_FERN_A, RL_FERN_B, RL_FERN_C)
    for fi, (fx, fy) in enumerate(((-310, -220), (-325, -45), (-305, 85), (-290, -480), (-155, -595), (45, -620), (245, -575), (315, -430), (310, -180), (320, -25), (270, 90), (-260, 120), (-455, 165), (-490, 345), (-395, 485), (-265, 530), (-145, 545), (145, 520), (295, 465), (415, 440), (495, 340), (515, 185), (490, -85), (465, -355), (-470, -280), (-415, -490), (-190, 145), (175, 140), (365, 375), (-340, 445), (-115, 485), (195, 435))):
        seat_standing("GladeFern", ferns[fi % 3], fx + rng.uniform(-18, 18), fy + rng.uniform(-18, 18), gz_rel(fx, fy), yaw=rng.uniform(0, 360), scale=rng.uniform(0.85, 1.35), sink=3.0, cull=8500.0)
    for mx, my in ((-288, -110), (-295, 45), (295, -90), (288, 60), (-435, 425), (505, 395), (-345, -505), (405, -475), (-395, 535), (445, 465), (-145, 435), (-365, 335), (195, 335), (355, 225), (425, 235), (-170, 165), (165, 165), (-310, -340)):
        seat_fitted("BoleteShroom", Q["bolete_mushrooms"], mx, my, gz_rel(mx, my), yaw=rng.uniform(0, 360), target_cm=rng.uniform(22.0, 34.0), sink=2.0, cull=4800.0)

    # =========================================================================
    # 5. COMMIT WITCHHUT_COMPOUND MESHES (Hide Occupied by default!)
    # =========================================================================
    def commit_groups(target_parent, batch_groups):
        h_cnt, s_cnt, i_cnt = 0, 0, 0
        for (mpath, solid, shadow, cull, extra_tags, movable, _mat_key), entries in batch_groups.items():
            sm = get_sm(mpath)
            tfs = [e[0] for e in entries]
            ov_mat = entries[0][1]
            slots = [s.material_interface for s in sm.get_editor_property("static_materials")]
            if ov_mat is not None:
                slots = [ov_mat]
            ism_ok = (not movable) and (ov_mat is None) and len(tfs) > 1 and bool(slots) and all(
                m is not None and bool(m.get_base_material().get_editor_property("used_with_instanced_static_meshes"))
                for m in slots
            )
            tags = list(extra_tags)
            if solid and "WitchHut.Solid" not in tags:
                tags.append("WitchHut.Solid")
            is_occ_only = ("WitchHut.Occupied" in tags) and ("WitchHut.Wild" not in tags)

            def apply_common(c):
                c.set_static_mesh(sm)
                if ov_mat is not None:
                    c.set_material(0, ov_mat)
                c.set_cast_shadow(shadow)
                c.set_editor_property("receives_decals", False)
                c.set_editor_property("generate_overlap_events", False)
                c.set_editor_property("ld_max_draw_distance", float(cull))
                if solid and not is_occ_only:
                    c.set_collision_profile_name("BlockAll")
                    c.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
                else:
                    c.set_collision_profile_name("NoCollision")
                    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
                if is_occ_only:
                    c.set_visibility(False)
                    c.set_hidden_in_game(True)
                c.component_tags = tags

            if ism_ok:
                c = add_sub_to(target_parent, u.HierarchicalInstancedStaticMeshComponent)
                c.set_mobility(u.ComponentMobility.STATIC)
                c.set_relative_transform(make_tf((0.0, 0.0, 0.0)), False, True)
                c.set_editor_property("instance_end_cull_distance", int(cull))
                apply_common(c)
                c.clear_instances()
                c.add_instances(tfs, False, False, False)
                h_cnt += 1
                i_cnt += len(tfs)
            else:
                for tf in tfs:
                    c = add_sub_to(target_parent, u.StaticMeshComponent)
                    c.set_mobility(u.ComponentMobility.MOVABLE if movable else u.ComponentMobility.STATIC)
                    c.set_relative_transform(tf, False, True)
                    apply_common(c)
                    s_cnt += 1
                    i_cnt += 1
        return h_cnt, s_cnt, i_cnt

    hism_count, smc_count, total_instances = commit_groups(parent, groups)

    # =========================================================================
    # 6. LIGHTING, FLAME CARDS & NIAGARA VFX (Dual-State Tagged!)
    # =========================================================================
    flame_card_mat = u.load_asset(TORCH_CARD_MAT)

    def add_flame_card_to(p_h, lx, ly, lz, w=14.0, h=14.0, cull=3600.0, tags=()):
        if not flame_card_mat:
            return
        card = add_sub_to(p_h, u.MaterialBillboardComponent)
        card.set_mobility(u.ComponentMobility.STATIC)
        card.set_relative_location(u.Vector(lx, ly, lz), False, True)
        card.add_element(flame_card_mat, None, False, w, h, None)
        card.set_cast_shadow(False)
        card.set_collision_profile_name("NoCollision")
        card.set_editor_property("ld_max_draw_distance", cull)
        if tags:
            card.component_tags = list(tags)
        if "WitchHut.Occupied" in tags:
            card.set_visibility(False)
            card.set_hidden_in_game(True)

    def add_light_to(p_h, lx, ly, lz, rgb, intensity_lm, radius=850.0, max_dist=5200.0, tags=()):
        li = add_sub_to(p_h, u.PointLightComponent)
        li.set_mobility(u.ComponentMobility.MOVABLE)
        li.set_relative_location(u.Vector(lx, ly, lz), False, True)
        li.set_editor_property("intensity_units", u.LightUnits.LUMENS)
        li.set_intensity(float(intensity_lm))
        li.set_light_color(u.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
        li.set_attenuation_radius(float(radius))
        li.set_cast_shadows(False)
        li.set_editor_property("use_inverse_squared_falloff", False)
        li.set_editor_property("light_falloff_exponent", 2.0)
        li.set_editor_property("max_draw_distance", float(max_dist))
        li.set_editor_property("max_distance_fade_range", 900.0)
        li.set_editor_property("volumetric_scattering_intensity", 0.0)
        if tags:
            li.component_tags = list(tags)
        if "WitchHut.Occupied" in tags:
            li.set_visibility(False)
            li.set_hidden_in_game(True)

    def add_vfx_to(p_h, asset_path, lx, ly, lz, scale=1.0, tags=()):
        ns = u.load_asset(asset_path)
        if not ns:
            return
        nc = add_sub_to(p_h, u.NiagaraComponent)
        nc.set_mobility(u.ComponentMobility.MOVABLE)
        nc.set_relative_transform(make_tf((lx, ly, lz), scale=scale), False, True)
        nc.set_asset(ns)
        is_occ = "WitchHut.Occupied" in tags
        nc.set_editor_property("auto_activate", not is_occ)
        if is_occ:
            nc.set_visibility(False)
            nc.set_hidden_in_game(True)
        if tags:
            nc.component_tags = list(tags)

    # Shared cottage lights/hearth/campfire
    add_flame_card_to(parent, porch_lamp_xy[0], porch_lamp_xy[1], porch_lamp_z + lamp_h * 0.42, w=12.0, h=14.0, cull=4200.0)
    add_light_to(parent, porch_lamp_xy[0], porch_lamp_xy[1], porch_lamp_z + lamp_h * 0.38, (1.0, 0.78, 0.44), 38.0, radius=620.0, max_dist=4800.0)
    add_vfx_to(parent, VFX_HEARTH, *c_xy(-96.0, -182.0), floor_z + 18.0, scale=0.85)
    add_flame_card_to(parent, *c_xy(-96.0, -182.0), floor_z + 24.0, w=26.0, h=30.0, cull=3600.0)
    add_flame_card_to(parent, *c_xy(-88.0, -178.0), floor_z + 20.0, w=18.0, h=22.0, cull=3600.0)
    add_light_to(parent, *c_xy(-96.0, -172.0), floor_z + 48.0, (1.0, 0.66, 0.30), 52.0, radius=760.0, max_dist=3600.0)
    add_flame_card_to(parent, tbl_x - 29.0, tbl_y + 52.0, tbl_top + 21.0, w=5.0, h=7.0, cull=2400.0)
    add_light_to(parent, tbl_x - 10.0, tbl_y + 20.0, tbl_top + 48.0, (1.0, 0.84, 0.56), 22.0, radius=480.0, max_dist=2800.0)
    add_vfx_to(parent, VFX_CHIMNEY_SMOKE, *c_xy(-110.0, -298.0), cot_z + 632.0, scale=0.95)
    add_vfx_to(parent, VFX_CAMPFIRE, caul_x, caul_y, caul_z + 10.0, scale=0.92)
    add_flame_card_to(parent, caul_x - 4.0, caul_y + 4.0, caul_z + 22.0, w=34.0, h=36.0, cull=6200.0)
    add_flame_card_to(parent, caul_x + 8.0, caul_y - 6.0, caul_z + 20.0, w=26.0, h=28.0, cull=6200.0)
    add_light_to(parent, caul_x, caul_y, caul_z + 24.0, (1.0, 0.56, 0.22), 48.0, radius=720.0, max_dist=5200.0)
    # Wild toxic gas + emerald cauldron light + cage seal light + wild totem lights + creepy ground mist
    add_vfx_to(parent, VFX_POISON_GAS, caul_x, caul_y, caul_z + 28.0 + caul_h * 0.78, scale=0.52, tags=WILD)
    add_light_to(parent, caul_x, caul_y, caul_z + 28.0 + caul_h + 24.0, (0.28, 0.96, 0.44), 34.0, radius=640.0, max_dist=5200.0, tags=WILD)
    add_light_to(parent, cage_x, cage_y, cage_floor_z + 150.0, (0.30, 0.94, 0.68), 44.0, radius=820.0, max_dist=5800.0, tags=("WitchHut.CageLocked", "WitchHut.Wild"))
    for _, lx, ly, lz in totem_lantern_lights:
        add_flame_card_to(parent, lx, ly, lz, w=11.0, h=13.0, cull=5200.0, tags=WILD)
        add_light_to(parent, lx, ly, lz - 6.0, (0.94, 0.84, 0.46), 30.0, radius=560.0, max_dist=5400.0, tags=WILD)
    add_vfx_to(parent, VFX_GROUND_MIST, 20.0, 220.0, gz_rel(20.0, 220.0) + 12.0, scale=1.15, tags=WILD)

    # Occupied warm amber brew glow + gentle simmering steam + dais worktable candle + warm entrance lanterns!
    add_light_to(parent, caul_x, caul_y, caul_z + 28.0 + caul_h + 24.0, (1.0, 0.72, 0.28), 32.0, radius=640.0, max_dist=5200.0, tags=OCC)
    add_vfx_to(parent, VFX_CHIMNEY_SMOKE, caul_x, caul_y, caul_z + 28.0 + caul_h * 0.82, scale=0.26, tags=OCC)
    add_flame_card_to(parent, st_x + 52.0, st_y - 16.0, st_top + 21.0, w=5.0, h=7.0, cull=3200.0, tags=OCC)
    add_light_to(parent, st_x, st_y, st_top + 65.0, (1.0, 0.80, 0.48), 30.0, radius=560.0, max_dist=4200.0, tags=OCC)
    for lx, ly, lz in occ_lantern_lights:
        add_flame_card_to(parent, lx, ly, lz, w=12.0, h=14.0, cull=5200.0, tags=OCC)
        add_light_to(parent, lx, ly, lz - 6.0, (1.0, 0.78, 0.42), 36.0, radius=680.0, max_dist=5400.0, tags=OCC)

    # =========================================================================
    # 7. C++ QUEST + RESEARCHER WORK ANCHORS
    # =========================================================================
    def add_anchor(tag_name: str, lx: float, ly: float, yaw: float, rel_z: float):
        sc = add_sub(u.SceneComponent)
        sc.set_mobility(u.ComponentMobility.STATIC)
        sc.set_relative_transform(make_tf((lx, ly, rel_z), yaw=yaw), False, True)
        sc.component_tags = [tag_name]

    add_anchor("WitchHut.MageCaptive",            cage_x - 45.0, cage_y - 16.0,  22.0, cage_floor_z)
    add_anchor("WitchHut.ApprenticeCaptive",      cage_x + 45.0, cage_y + 16.0, -12.0, cage_floor_z)
    add_anchor("WitchHut.BossSpawn",              68.0, 315.0,  82.0, gz_rel(68.0, 315.0))
    add_anchor("WitchHut.DogSpawn0",              215.0, 565.0, 75.0, gz_rel(215.0, 565.0))
    add_anchor("WitchHut.DogSpawn1",              -95.0, 610.0, 105.0, gz_rel(-95.0, 610.0))
    # Researcher work anchors (standing Z = exact ground/dais/floor surface; subsystem adds +88 cm capsule half-height!)
    #  - Cauldron: angled between front iron tripod legs (-84, +58, yaw=-35) for unobstructed brewing reach!
    #  - SpecimenTable: shifted cleanly along front table edge (-2, -74, yaw=+88), >= 50 cm clear of OccStool!
    #  - InteriorDesk: facing ApothecaryTable inside HeroCottage (tbl_x-94, tbl_y+18, yaw=-10)
    #  - HerbRack: SE clearing side of OccDryingStand (-177, +533, yaw=+120), +54.5 cm clear of stone dais rim!
    add_anchor("WitchHut.ResearcherCauldron",      caul_x - 84.0, caul_y + 58.0, -35.0, gz_rel(caul_x - 84.0, caul_y + 58.0))
    add_anchor("WitchHut.ResearcherSpecimenTable", st_x - 2.0,    st_y - 74.0,    88.0, cage_floor_z)
    add_anchor("WitchHut.ResearcherInteriorDesk",  tbl_x - 94.0,  tbl_y + 18.0,  -10.0, floor_z)
    add_anchor("WitchHut.ResearcherHerbRack",      od_x + 33.0,   od_y - 57.0,   120.0, gz_rel(od_x + 33.0, od_y - 57.0))
    add_anchor("WitchHut.ResearcherPorch",         80.0,          620.0,          78.0, gz_rel(80.0, 620.0))
    scroll_bb = sm_bounds(Q["medieval_scrolls"])
    u.log(f"[WITCH-OUTPOST] ScrollSM={Q['medieval_scrolls']} bounds={scroll_bb}")

    # =========================================================================
    # 8. BUILD 142.1 m FOREST FOOTPATH ACTOR (WitchHut_OutpostFootpath!)
    # =========================================================================
    fp_origin_x, fp_origin_y = FOOTPATH_KNOTS[0]
    fp_origin_z = gz_cm(fp_origin_x, fp_origin_y)
    fp_actor = actors_sub.spawn_actor_from_class(u.Actor, u.Vector(fp_origin_x, fp_origin_y, fp_origin_z), u.Rotator(pitch=0.0, yaw=0.0, roll=0.0))
    fp_actor.set_actor_label("WitchHut_OutpostFootpath")
    fp_actor.tags = ["WitchHut.OutpostFootpath", "WitchHut.R3"]
    if not fp_actor.root_component:
        fp_rp = subs.k2_gather_subobject_data_for_instance(fp_actor)[0]
        subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=fp_rp, new_class=u.SceneComponent))
    fp_actor.root_component.set_mobility(u.ComponentMobility.STATIC)
    fp_actor.set_actor_transform(make_tf((fp_origin_x, fp_origin_y, fp_origin_z)), False, True)
    fp_parent = subs.k2_gather_subobject_data_for_instance(fp_actor)[0]

    fp_groups = defaultdict(list)

    def fp_queue(path: str, tf, solid=False, shadow=False, cull=14000.0):
        get_sm(path)
        key = (path.split(".")[0], bool(solid), bool(shadow), int(cull), OCC, False, "")
        fp_groups[key].append((tf, None))

    def fp_rel(wx, wy):
        return wx - fp_origin_x, wy - fp_origin_y, gz_cm(wx, wy) - fp_origin_z

    total_len_cm, eval_fp, fp_samples = resample_footpath(FOOTPATH_KNOTS, step_cm=162.0)
    fp_rng = random.Random(20261129)

    for idx_s, (dist_cm, wx, wy, tx, ty) in enumerate(fp_samples):
        # Right vector perpendicular to trail tangent
        rx_v, ry_v = -ty, tx
        lat = ((1.0 if idx_s % 2 == 0 else -1.0) * fp_rng.uniform(6.0, 22.0))
        px = wx + rx_v * lat
        py = wy + ry_v * lat
        lx, ly, lz = fp_rel(px, py)
        # Terrain pitch & roll across 60 cm footprint so stepping pads conform seamlessly to slopes!
        zf = gz_cm(px + tx * 45.0, py + ty * 45.0)
        zb = gz_cm(px - tx * 45.0, py - ty * 45.0)
        zr = gz_cm(px + rx_v * 45.0, py + ry_v * 45.0)
        zl = gz_cm(px - rx_v * 45.0, py - ry_v * 45.0)
        base_yaw = math.degrees(math.atan2(ty, tx))
        pitch_deg = max(-16.0, min(16.0, math.degrees(math.atan2(zf - zb, 90.0))))
        roll_deg = max(-14.0, min(14.0, -math.degrees(math.atan2(zr - zl, 90.0))))
        yaw_deg = base_yaw + fp_rng.uniform(-16.0, 16.0)
        sc = fp_rng.uniform(0.86, 1.06)
        fp_queue(A["SM_WitchHut_FlagstonePad_R2"], make_tf((lx, ly, lz + 0.8), yaw=yaw_deg, pitch=pitch_deg, roll=roll_deg, scale=sc), solid=False, shadow=False, cull=14000.0)

        # Occasional mossy cobble edging & glade fern tufts along trail shoulders
        if idx_s % 2 == 0:
            side = 1.0 if (idx_s % 4 == 0) else -1.0
            cx_w = wx + rx_v * side * fp_rng.uniform(102.0, 148.0)
            cy_w = wy + ry_v * side * fp_rng.uniform(102.0, 148.0)
            clx, cly, clz = fp_rel(cx_w, cy_w)
            cp = RL_COBBLE_A if (idx_s % 4 == 0) else RL_COBBLE_B
            bmin, bmax = sm_bounds(cp)
            span = max(bmax[0] - bmin[0], bmax[1] - bmin[1], bmax[2] - bmin[2], 1e-3)
            csc = fp_rng.uniform(28.0, 42.0) / span
            fp_queue(cp, make_tf((clx, cly, clz - bmin[2] * csc - 4.0), yaw=fp_rng.uniform(0, 360), scale=csc), solid=False, shadow=False, cull=7500.0)
        if idx_s % 4 == 1:
            side = -1.0 if (idx_s % 8 == 1) else 1.0
            fx_w = wx + rx_v * side * fp_rng.uniform(135.0, 195.0)
            fy_w = wy + ry_v * side * fp_rng.uniform(135.0, 195.0)
            flx, fly, flz = fp_rel(fx_w, fy_w)
            fp_queue(ferns[idx_s % 3], make_tf((flx, fly, flz - 3.0), yaw=fp_rng.uniform(0, 360), scale=fp_rng.uniform(0.82, 1.18)), solid=False, shadow=False, cull=8500.0)

    # 6 Warm Timber Lantern Posts lighting the 142.1 m woodland footpath!
    trail_lantern_dists = [1700.0, 4000.0, 6400.0, 8800.0, 11200.0, 13000.0]
    trail_lantern_lights = []
    lp_bmin, _ = sm_bounds(YARD_LAMP_POST)
    for li_idx, td in enumerate(trail_lantern_dists):
        wx, wy, tx, ty = eval_fp(td)
        rx_v, ry_v = -ty, tx
        side = 1.0 if (li_idx % 2 == 0) else -1.0
        px = wx + rx_v * side * 168.0
        py = wy + ry_v * side * 168.0
        # Aim post hook cleanly back toward footpath center!
        hook_yaw = math.degrees(math.atan2(-ry_v * side, -rx_v * side))
        plx, ply, plz = fp_rel(px, py)
        fp_queue(YARD_LAMP_POST, make_tf((plx, ply, plz - lp_bmin[2] - 2.0), yaw=hook_yaw, scale=1.0), solid=True, shadow=True, cull=16000.0)
        rad = math.radians(hook_yaw)
        hx = plx + 36.0 * math.cos(rad)
        hy = ply + 36.0 * math.sin(rad)
        hz = plz - 2.0 + 232.0 - 32.0
        fp_queue(norm_lantern, make_tf((hx, hy, hz - nl_bmin[2] * nl_sc), yaw=hook_yaw, scale=nl_sc), solid=False, shadow=False, cull=12000.0)
        trail_lantern_lights.append((hx, hy, hz + 15.0))

    fp_hism, fp_smc, fp_inst = commit_groups(fp_parent, fp_groups)
    for lx, ly, lz in trail_lantern_lights:
        add_flame_card_to(fp_parent, lx, ly, lz, w=11.0, h=13.0, cull=4800.0, tags=OCC)
        add_light_to(fp_parent, lx, ly, lz - 6.0, (1.0, 0.78, 0.42), 34.0, radius=660.0, max_dist=4200.0, tags=OCC)

    # =========================================================================
    # 9. AUTOMATED MATERIAL / ISM / NANITE AUDIT ON BOTH ACTORS + SAVE
    # =========================================================================
    mat_issues = []
    for chk_actor in (actor, fp_actor):
        for smc in chk_actor.get_components_by_class(u.StaticMeshComponent):
            sm = smc.static_mesh
            if not sm:
                continue
            is_hism = isinstance(smc, u.InstancedStaticMeshComponent)
            nanite_on = bool(sm.get_editor_property("nanite_settings").enabled)
            n_mats = max(smc.get_num_materials(), len(sm.get_editor_property("static_materials")))
            for idx in range(n_mats):
                mi = smc.get_material(idx)
                if not mi or "WorldGridMaterial" in mi.get_path_name() or "DefaultMaterial" in mi.get_path_name():
                    mat_issues.append({"actor": chk_actor.get_actor_label(), "mesh": sm.get_name(), "slot": idx, "err": "MISSING_OR_DEFAULT_MAT"})
                    continue
                base = mi.get_base_material() if isinstance(mi, u.MaterialInstance) else mi
                if isinstance(base, u.Material):
                    if is_hism and not bool(base.get_editor_property("used_with_instanced_static_meshes")):
                        mat_issues.append({"actor": chk_actor.get_actor_label(), "mesh": sm.get_name(), "slot": idx, "err": "MISSING_ISM_FLAG"})
                    if nanite_on and not bool(base.get_editor_property("used_with_nanite")):
                        mat_issues.append({"actor": chk_actor.get_actor_label(), "mesh": sm.get_name(), "slot": idx, "err": "MISSING_NANITE_FLAG"})

    if mat_issues:
        raise RuntimeError(f"Material audit failed: {mat_issues}")

    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError(f"Failed saving {VILLAGE_MAP}")
    if dirty_sublevels:
        saved_ok = save_utils.save_dirty_packages(True, True)
        u.log(f"[WITCH-OUTPOST] save_dirty_packages(sublevels={sorted(dirty_sublevels)}) -> {saved_ok}")

    receipt = {
        "revision": "R3_Outpost",
        "compound_world_cm": [HUT_CX_CM, HUT_CY_CM, round(base_z, 2)],
        "footpath_origin_cm": [fp_origin_x, fp_origin_y, round(fp_origin_z, 2)],
        "footpath_length_m": round(total_len_cm * 0.01, 2),
        "footpath_pads": len(fp_samples),
        "footpath_lantern_posts": len(trail_lantern_lights),
        "compound_hism": hism_count,
        "compound_smc": smc_count,
        "compound_instances": total_instances,
        "footpath_hism": fp_hism,
        "footpath_smc": fp_smc,
        "footpath_instances": fp_inst,
        "pruned_pcg_trees": pruned_trees,
        "pruned_grass": pruned_grass,
        "amber_brew_material": amber_brew_mat.get_path_name(),
        "material_all_clear": True,
        "runtime_tested": False,
    }
    OUTPOST_DIR.mkdir(parents=True, exist_ok=True)
    INSTALL_RECEIPT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"WITCH_HUT_OUTPOST_INSTALL_COMPLETE {json.dumps(receipt, ensure_ascii=False)}")


def main():
    if not u.EditorAssetLibrary.does_asset_exist("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Outfit/SK_Researcher_Outfit"):
        u.log("=== [1/3] Importing SK_Researcher_Outfit ===")
        import_researcher_outfit.main()
    else:
        u.log("=== [1/3] SK_Researcher_Outfit already exists, reusing ===")
    u.log("=== [2/3] Ensuring M_WitchHut_HerbBrew_Amber ===")
    amber_mat = build_amber_herb_brew_material()
    u.log("=== [3/3] Installing WitchHut Dual-State + 142.1m Forest Footpath ===")
    install_witchhut_and_footpath(amber_mat)


if __name__ == "__main__":
    main()
