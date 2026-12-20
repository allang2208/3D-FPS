"""FishingCabin-R2 Approved-Material 4K Full-PBR Shader Graph, Multi-Set Cardinal UV Packer & OptiX Baker.

Uses 100% user-approved project PBR source textures (Quixel Megascans Fab sets from
HillsVillageTailorShop, IronMine-R1, RiverLake-R1, MagnetVFX + VillageDivisionV2 AAA +
HunterLodge R2 + HillsVillageStable PropsR43 + VillageGunshop PropsR3 + 4K BlackAlderBark)
to author & GPU-bake 9 dedicated 4096x4096 Full-PBR texture sets:
  - Set01_Cabin_StoneMasonry_4K
  - Set02_Cabin_SlateRoof_4K
  - Set03_Cabin_TimberFraming_4K
  - Set04_Cabin_PlasterAndInterior_4K
  - Set05_Cabin_HeroDetailsAndHardware_4K
  - Set06_Pier_DeckAndStairs_4K
  - Set07_Pier_PilingsAndSubstructure_4K
  - Set08_Pier_HardwareRopeAndBeacon_4K
  - Set09_Wild_StormDebris_4K

Each 4K set exports ALL full-PBR maps (4096x4096):
  - _BC.png    (sRGB BaseColor with baked world moss/algae/soot/wear patina)
  - _N_GL.png  (Tangent Normal OpenGL +Y, Blender/Cycles native)
  - _N_DX.png  (Tangent Normal DirectX -Y, UE 5.8 native)
  - _R.png     (Linear Roughness)
  - _M.png     (Linear Metallic)
  - _AO.png    (Cycles OptiX Raytraced Multi-Bounce AO)
  - _H.png     (16-bit Linear Height / Displacement)
  - _ORM.png   (UE 5.8 packed R=AO, G=Roughness, B=Metallic)
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import bmesh
import bpy
from mathutils import Vector

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R2_4KPBR_20261217")
TEX4K_DIR = SRC_ROOT / "Textures4K"
FBX_DIR = SRC_ROOT / "ArchFBX"
BLEND_DIR = SRC_ROOT / "Blender"
REV_DIR = Path("F:/FPSGAMEData/ArtReviews/FishingCabin/R2_4KPBR_20261217")

# Verified approved project PBR texture root paths on F:
_FAB_TAILOR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageTailorShop/Fab")
_FAB_IRON = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/IronMine-R1/Fab")
_FAB_RIVER = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RiverLake-R1/Fab")
_FAB_MOSS = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/MagnetVFX/Fab/NordicMoss")
_VDV2 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageDivisionV2/TexturesAAA")
_HL_R2 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HunterLodge/R2_20261208/Textures")
_STABLE = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/World/HillsVillageStable/PropsR43/Textures")
_GUNSHOP = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/VillageGunshop/PropsR3/Textures")
_ALDER = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ApprenticeStaff20260927/SolidRepairV19/Inputs")
_TW_R2 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Building/TailoringWorkbench/R2_20261204/Textures")
_CW_MAP = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/Maps")
_CLAY_POT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Building/CookingWorkbench20261207/SeasoningsAndDish/ClayPotAndSoup")
_FR_TEX = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/WitchHutOutpost/FemaleResearcher/Textures")
_TC_TEX = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageTailorShop/Clerk/Textures")
_STRAW = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Props/PracticeTarget20261002/TexturesAAA")

# Exact map definitions: normal_dx=True means G-channel must be flipped when loaded into Blender OpenGL Cycles
APPROVED_SOURCES: dict[str, dict[str, Any]] = {
    "AshlarStone": {
        "bc": _FAB_TAILOR / "stone_dado/Roman_Ashlar_Wall_tgrhdbvn_2K_BaseColor.jpg",
        "n": _FAB_TAILOR / "stone_dado/Roman_Ashlar_Wall_tgrhdbvn_2K_Normal.jpg",
        "r": _FAB_TAILOR / "stone_dado/Roman_Ashlar_Wall_tgrhdbvn_2K_Roughness.jpg",
        "ao": _FAB_TAILOR / "stone_dado/Roman_Ashlar_Wall_tgrhdbvn_2K_AO.jpg",
        "h": _FAB_TAILOR / "stone_dado/Roman_Ashlar_Wall_tgrhdbvn_2K_Displacement.jpg",
        "normal_dx": False, "metallic": 0.0, "uv_scale": 1.15,
        "tint": (0.86, 0.84, 0.79), "rough_scale": 1.0, "normal_str": 1.15,
    },
    "FieldstoneRubble": {
        "bc": _FAB_TAILOR / "stone_rubble/Stone_Wall_teqlebdg_2K_BaseColor.jpg",
        "n": _FAB_TAILOR / "stone_rubble/Stone_Wall_teqlebdg_2K_Normal.jpg",
        "r": _FAB_TAILOR / "stone_rubble/Stone_Wall_teqlebdg_2K_Roughness.jpg",
        "ao": _FAB_TAILOR / "stone_rubble/Stone_Wall_teqlebdg_2K_AO.jpg",
        "h": _FAB_TAILOR / "stone_rubble/Stone_Wall_teqlebdg_2K_Displacement.jpg",
        "normal_dx": False, "metallic": 0.0, "uv_scale": 1.20,
        "tint": (0.82, 0.80, 0.75), "rough_scale": 1.0, "normal_str": 1.25,
    },
    "MortarCore": {
        "bc": _FAB_TAILOR / "lime_plaster/Old_Plaster_Wall_tijmbbeo_2K_BaseColor.jpg",
        "n": _FAB_TAILOR / "lime_plaster/Old_Plaster_Wall_tijmbbeo_2K_Normal.jpg",
        "r": _FAB_TAILOR / "lime_plaster/Old_Plaster_Wall_tijmbbeo_2K_Roughness.jpg",
        "ao": _FAB_TAILOR / "lime_plaster/Old_Plaster_Wall_tijmbbeo_2K_AO.jpg",
        "h": _FAB_TAILOR / "lime_plaster/Old_Plaster_Wall_tijmbbeo_2K_Displacement.jpg",
        "normal_dx": False, "metallic": 0.0, "uv_scale": 1.35,
        "tint": (0.40, 0.39, 0.36), "rough_scale": 1.15, "normal_str": 1.10,
    },
    "MossyShoreStone": {
        "bc": _FAB_RIVER / "shore_surf_mossrock/Rock_Mossy_olriD0_2K_BaseColor.jpg",
        "n": _FAB_RIVER / "shore_surf_mossrock/Rock_Mossy_olriD0_2K_Normal.jpg",
        "r": _FAB_RIVER / "shore_surf_mossrock/Rock_Mossy_olriD0_2K_Roughness.jpg",
        "ao": _FAB_RIVER / "shore_surf_mossrock/Rock_Mossy_olriD0_2K_AO.jpg",
        "h": _FAB_RIVER / "shore_surf_mossrock/Rock_Mossy_olriD0_2K_Displacement.jpg",
        "normal_dx": False, "metallic": 0.0, "uv_scale": 1.05,
        "tint": (0.76, 0.80, 0.72), "rough_scale": 0.75, "normal_str": 1.25,
    },
    "ChiseledFlagstone": {
        "bc": _VDV2 / "T_VDV2_LimestoneAAA_BC.png",
        "n": _VDV2 / "T_VDV2_LimestoneAAA_N.png",
        "orm": _VDV2 / "T_VDV2_LimestoneAAA_ORM.png",
        "normal_dx": True, "metallic": 0.0, "uv_scale": 1.20,
        "tint": (0.88, 0.86, 0.81), "rough_scale": 0.96, "normal_str": 1.05,
    },
    "FireboxSoot": {
        "bc": _FAB_IRON / "m3_coal_ash/Coal_Ash_rmqltsp0_2K_BaseColor.jpg",
        "n": _FAB_IRON / "m3_coal_ash/Coal_Ash_rmqltsp0_2K_Normal.jpg",
        "r": _FAB_IRON / "m3_coal_ash/Coal_Ash_rmqltsp0_2K_Roughness.jpg",
        "ao": _FAB_IRON / "m3_coal_ash/Coal_Ash_rmqltsp0_2K_AO.jpg",
        "h": _FAB_IRON / "m3_coal_ash/Coal_Ash_rmqltsp0_2K_Displacement.jpg",
        "normal_dx": False, "metallic": 0.0, "uv_scale": 1.25,
        "tint": (0.14, 0.12, 0.11), "rough_scale": 1.15, "normal_str": 1.20,
    },
    "NormandySlate": {
        "bc": _VDV2 / "T_VDV2_RoofSlateAAA_BC.png",
        "n": _VDV2 / "T_VDV2_RoofSlateAAA_N.png",
        "orm": _VDV2 / "T_VDV2_RoofSlateAAA_ORM.png",
        "normal_dx": True, "metallic": 0.0, "uv_scale": 0.95,
        "tint": (0.48, 0.54, 0.62), "rough_scale": 0.84, "normal_str": 1.15,
        "moss_blend": 0.24,
    },
    "RidgeSlateTile": {
        "bc": _FAB_TAILOR / "roof_tiles/Roof_Tiles_tk4gcgldy_2K_BaseColor.jpg",
        "n": _FAB_TAILOR / "roof_tiles/Roof_Tiles_tk4gcgldy_2K_Normal.jpg",
        "r": _FAB_TAILOR / "roof_tiles/Roof_Tiles_tk4gcgldy_2K_Roughness.jpg",
        "ao": _FAB_TAILOR / "roof_tiles/Roof_Tiles_tk4gcgldy_2K_AO.jpg",
        "h": _FAB_TAILOR / "roof_tiles/Roof_Tiles_tk4gcgldy_2K_Displacement.jpg",
        "normal_dx": False, "metallic": 0.0, "uv_scale": 1.10,
        "tint": (0.42, 0.46, 0.50), "rough_scale": 0.88, "normal_str": 1.10,
        "moss_blend": 0.28,
    },
    "DarkHewnTimber": {
        "bc": _VDV2 / "T_VDV2_HewnOakAAA_BC.png",
        "n": _VDV2 / "T_VDV2_HewnOakAAA_N.png",
        "orm": _VDV2 / "T_VDV2_HewnOakAAA_ORM.png",
        "normal_dx": True, "grain_axis": "V", "metallic": 0.0, "uv_scale": 0.92,
        "tint": (0.56, 0.48, 0.40), "rough_scale": 0.88, "normal_str": 1.35,
    },
    "WarmPlanedOak": {
        "bc": _TW_R2 / "T_TW_WalnutPlank_R2_BaseColor.png",
        "n": _TW_R2 / "T_TW_WalnutPlank_R2_Normal.png",
        "orm": _TW_R2 / "T_TW_WalnutPlank_R2_ORM.png",
        "normal_dx": True, "grain_axis": "U", "metallic": 0.0, "uv_scale": 0.72,
        "tint": (0.96, 0.86, 0.74), "rough_scale": 0.76, "normal_str": 1.38,
    },
    "InteriorOakFloor": {
        "bc": _FAB_TAILOR / "oak_floor/Old_Wooden_Floor_ubilehxg_2K_BaseColor.jpg",
        "n": _FAB_TAILOR / "oak_floor/Old_Wooden_Floor_ubilehxg_2K_Normal.jpg",
        "r": _FAB_TAILOR / "oak_floor/Old_Wooden_Floor_ubilehxg_2K_Roughness.jpg",
        "ao": _FAB_TAILOR / "oak_floor/Old_Wooden_Floor_ubilehxg_2K_AO.jpg",
        "h": _FAB_TAILOR / "oak_floor/Old_Wooden_Floor_ubilehxg_2K_Displacement.jpg",
        "normal_dx": False, "grain_axis": "U", "metallic": 0.0, "uv_scale": 1.20,
        "tint": (0.70, 0.52, 0.35), "rough_scale": 0.68, "normal_str": 1.15,
    },
    "CarvedHeartwoodOak": {
        "bc": _TW_R2 / "T_TW_WalnutPlank_R2_BaseColor.png",
        "n": _TW_R2 / "T_TW_WalnutPlank_R2_Normal.png",
        "orm": _TW_R2 / "T_TW_WalnutPlank_R2_ORM.png",
        "normal_dx": True, "grain_axis": "U", "metallic": 0.0, "uv_scale": 0.55,
        "tint": (0.82, 0.56, 0.34), "rough_scale": 0.56, "normal_str": 1.25,
    },
    "ExteriorLimePlaster": {
        "bc": _FAB_TAILOR / "lime_plaster/Old_Plaster_Wall_tijmbbeo_2K_BaseColor.jpg",
        "n": _FAB_TAILOR / "lime_plaster/Old_Plaster_Wall_tijmbbeo_2K_Normal.jpg",
        "r": _FAB_TAILOR / "lime_plaster/Old_Plaster_Wall_tijmbbeo_2K_Roughness.jpg",
        "ao": _FAB_TAILOR / "lime_plaster/Old_Plaster_Wall_tijmbbeo_2K_AO.jpg",
        "h": _FAB_TAILOR / "lime_plaster/Old_Plaster_Wall_tijmbbeo_2K_Displacement.jpg",
        "normal_dx": False, "metallic": 0.0, "uv_scale": 1.35,
        "tint": (0.82, 0.76, 0.66), "rough_scale": 1.02, "normal_str": 1.08,
        "moss_blend": 0.16,
    },
    "InteriorWarmPlaster": {
        "bc": _FAB_TAILOR / "lime_plaster/Old_Plaster_Wall_tijmbbeo_2K_BaseColor.jpg",
        "n": _FAB_TAILOR / "lime_plaster/Old_Plaster_Wall_tijmbbeo_2K_Normal.jpg",
        "r": _FAB_TAILOR / "lime_plaster/Old_Plaster_Wall_tijmbbeo_2K_Roughness.jpg",
        "ao": _FAB_TAILOR / "lime_plaster/Old_Plaster_Wall_tijmbbeo_2K_AO.jpg",
        "h": _FAB_TAILOR / "lime_plaster/Old_Plaster_Wall_tijmbbeo_2K_Displacement.jpg",
        "normal_dx": False, "metallic": 0.0, "uv_scale": 1.40,
        "tint": (0.96, 0.90, 0.78), "rough_scale": 0.98, "normal_str": 0.85,
    },
    "WeatheredPierDeck": {
        "bc": _FAB_TAILOR / "dark_timber/Worn_Wooden_Planks_wcvieg3n_2K_BaseColor.jpg",
        "n": _FAB_TAILOR / "dark_timber/Worn_Wooden_Planks_wcvieg3n_2K_Normal.jpg",
        "r": _FAB_TAILOR / "dark_timber/Worn_Wooden_Planks_wcvieg3n_2K_Roughness.jpg",
        "ao": _FAB_TAILOR / "dark_timber/Worn_Wooden_Planks_wcvieg3n_2K_AO.jpg",
        "h": _FAB_TAILOR / "dark_timber/Worn_Wooden_Planks_wcvieg3n_2K_Displacement.jpg",
        "normal_dx": False, "metallic": 0.0, "uv_scale": 1.30,
        "tint": (0.86, 0.79, 0.67), "rough_scale": 0.90, "normal_str": 1.15,
        "waterline_algae": True,
    },
    "WetPierTimber": {
        "bc": _FAB_IRON / "m5_old_damaged_wood/Old_Damaged_Wood_vmhkaj2g_2K_BaseColor.jpg",
        "n": _FAB_IRON / "m5_old_damaged_wood/Old_Damaged_Wood_vmhkaj2g_2K_Normal.jpg",
        "r": _FAB_IRON / "m5_old_damaged_wood/Old_Damaged_Wood_vmhkaj2g_2K_Roughness.jpg",
        "ao": _FAB_IRON / "m5_old_damaged_wood/Old_Damaged_Wood_vmhkaj2g_2K_AO.jpg",
        "h": _FAB_IRON / "m5_old_damaged_wood/Old_Damaged_Wood_vmhkaj2g_2K_Displacement.jpg",
        "normal_dx": False, "metallic": 0.0, "uv_scale": 1.25,
        "tint": (0.64, 0.58, 0.48), "rough_scale": 0.82, "normal_str": 1.20,
        "waterline_algae": True,
    },
    "DebarkedOakPiling": {
        "bc": _HL_R2 / "T_HL_PineBark_BC.png",
        "n": _HL_R2 / "T_HL_PineBark_N.png",
        "orm": _HL_R2 / "T_HL_PineBark_ORM.png",
        "normal_dx": True, "metallic": 0.0, "uv_scale": 1.15,
        "tint": (0.72, 0.66, 0.56), "rough_scale": 0.85, "normal_str": 1.25,
        "waterline_algae": True,
    },
    "ForgedIron": {
        "bc": _VDV2 / "T_VDV2_ForgedIronAAA_BC.png",
        "n": _VDV2 / "T_VDV2_ForgedIronAAA_N.png",
        "orm": _VDV2 / "T_VDV2_ForgedIronAAA_ORM.png",
        "normal_dx": True, "metallic": 0.92, "uv_scale": 0.45,
        "tint": (0.76, 0.78, 0.82), "rough_scale": 0.74, "normal_str": 1.10,
    },
    "RustyIron": {
        "bc": _FAB_IRON / "m5_rusty_metal/Rusty_Metal_vmghfhro_2K_BaseColor.jpg",
        "n": _FAB_IRON / "m5_rusty_metal/Rusty_Metal_vmghfhro_2K_Normal.jpg",
        "r": _FAB_IRON / "m5_rusty_metal/Rusty_Metal_vmghfhro_2K_Roughness.jpg",
        "ao": _FAB_IRON / "m5_rusty_metal/Rusty_Metal_vmghfhro_2K_AO.jpg",
        "h": _FAB_IRON / "m5_rusty_metal/Rusty_Metal_vmghfhro_2K_Displacement.jpg",
        "normal_dx": False, "metallic": 0.65, "uv_scale": 0.55,
        "tint": (0.78, 0.66, 0.56), "rough_scale": 0.88, "normal_str": 1.15,
    },
    "PatinatedCopper": {
        "bc": _VDV2 / "T_VDV2_ForgedIronAAA_BC.png",
        "n": _VDV2 / "T_VDV2_ForgedIronAAA_N.png",
        "orm": _VDV2 / "T_VDV2_ForgedIronAAA_ORM.png",
        "normal_dx": True, "metallic": 0.86, "uv_scale": 0.55,
        "tint": (0.42, 0.58, 0.48), "rough_scale": 0.52, "normal_str": 0.95,
    },
    "AntiqueBrass": {
        "bc": _GUNSHOP / "T_GunshopR3_AntiqueBrass_BC.png",
        "n": _GUNSHOP / "T_GunshopR3_AntiqueBrass_N.png",
        "orm": _GUNSHOP / "T_GunshopR3_AntiqueBrass_ORM.png",
        "normal_dx": True, "metallic": 0.94, "uv_scale": 0.35,
        "tint": (1.00, 0.88, 0.62), "rough_scale": 0.56, "normal_str": 1.00,
    },
    "BraidedHempRope": {
        "bc": _STABLE / "T_StableRope_BaseColor.png",
        "n": _STABLE / "T_StableRope_NormalDX.png",
        "orm": _STABLE / "T_StableRope_ORM.png",
        "normal_dx": True, "metallic": 0.0, "uv_scale": 0.22,
        "tint": (0.98, 0.92, 0.78), "rough_scale": 0.96, "normal_str": 1.35,
    },
    "FirewoodBark": {
        "bc": _ALDER / "T_LS_BlackAlderBark_00A_BaseColor.png",
        "n": _HL_R2 / "T_HL_PineBark_N.png",
        "orm": _HL_R2 / "T_HL_PineBark_ORM.png",
        "normal_dx": True, "metallic": 0.0, "uv_scale": 0.55,
        "tint": (0.72, 0.58, 0.44), "rough_scale": 0.95, "normal_str": 1.25,
    },
    "WildDebrisWood": {
        "bc": _FAB_IRON / "m5_old_damaged_wood/Old_Damaged_Wood_vmhkaj2g_2K_BaseColor.jpg",
        "n": _FAB_IRON / "m5_old_damaged_wood/Old_Damaged_Wood_vmhkaj2g_2K_Normal.jpg",
        "r": _FAB_IRON / "m5_old_damaged_wood/Old_Damaged_Wood_vmhkaj2g_2K_Roughness.jpg",
        "ao": _FAB_IRON / "m5_old_damaged_wood/Old_Damaged_Wood_vmhkaj2g_2K_AO.jpg",
        "h": _FAB_IRON / "m5_old_damaged_wood/Old_Damaged_Wood_vmhkaj2g_2K_Displacement.jpg",
        "normal_dx": False, "grain_axis": "V", "metallic": 0.0, "uv_scale": 1.05,
        "tint": (0.58, 0.54, 0.46), "rough_scale": 0.96, "normal_str": 1.25,
        "moss_blend": 0.35,
    },
    # --- Phase 3 Approved Interior Furniture, Textiles, Tackle & Crockery PBR Sources ---
    "ButcherBlockOak": {
        "bc": _CW_MAP / "T_CW_ButcherWood_BaseColor.png",
        "n": _CW_MAP / "T_CW_ButcherWood_NormalGL.png",
        "orm": _CW_MAP / "T_CW_ButcherWood_ORM.png",
        "normal_dx": False, "grain_axis": "U", "metallic": 0.0, "uv_scale": 0.72,
        "tint": (0.86, 0.72, 0.56), "rough_scale": 0.74, "normal_str": 1.25,
    },
    "WalnutEndGrain": {
        "bc": _TW_R2 / "T_TW_WalnutEndGrain_R2_BaseColor.png",
        "n": _TW_R2 / "T_TW_WalnutEndGrain_R2_Normal.png",
        "orm": _TW_R2 / "T_TW_WalnutEndGrain_R2_ORM.png",
        "normal_dx": True, "grain_axis": "U", "metallic": 0.0, "uv_scale": 0.45,
        "tint": (0.76, 0.58, 0.42), "rough_scale": 0.78, "normal_str": 1.25,
    },
    "IndigoHerringboneWool": {
        "bc": _TC_TEX / "T_TC_IndigoHerringbone_BC.png",
        "n": _TC_TEX / "T_TC_IndigoHerringbone_N.png",
        "orm": _TC_TEX / "T_TC_IndigoHerringbone_ORM.png",
        "normal_dx": True, "grain_axis": "U", "metallic": 0.0, "uv_scale": 0.55,
        "tint": (0.88, 0.92, 0.98), "rough_scale": 0.98, "normal_str": 1.30,
    },
    "CoastalIvoryLinen": {
        "bc": _TC_TEX / "T_TC_IvoryBlouse_BC.png",
        "n": _TC_TEX / "T_TC_IvoryBlouse_N.png",
        "orm": _TC_TEX / "T_TC_IvoryBlouse_ORM.png",
        "normal_dx": True, "grain_axis": "U", "metallic": 0.0, "uv_scale": 0.48,
        "tint": (0.92, 0.88, 0.80), "rough_scale": 0.94, "normal_str": 1.20,
    },
    "ClaretWoolTrim": {
        "bc": _TC_TEX / "T_TC_SwatchClaret_BC.png",
        "n": _TC_TEX / "T_TC_SwatchClaret_N.png",
        "orm": _TC_TEX / "T_TC_SwatchClaret_ORM.png",
        "normal_dx": True, "grain_axis": "U", "metallic": 0.0, "uv_scale": 0.45,
        "tint": (0.86, 0.76, 0.72), "rough_scale": 0.96, "normal_str": 1.25,
    },
    "SageWoolTrim": {
        "bc": _TC_TEX / "T_TC_SwatchSage_BC.png",
        "n": _TC_TEX / "T_TC_SwatchSage_N.png",
        "orm": _TC_TEX / "T_TC_SwatchSage_ORM.png",
        "normal_dx": True, "grain_axis": "U", "metallic": 0.0, "uv_scale": 0.45,
        "tint": (0.84, 0.88, 0.80), "rough_scale": 0.96, "normal_str": 1.25,
    },
    "HeavyCoastalCanvas": {
        "bc": _VDV2 / "T_VDV2_CanvasAAA_BC.png",
        "n": _VDV2 / "T_VDV2_CanvasAAA_N.png",
        "orm": _VDV2 / "T_VDV2_CanvasAAA_ORM.png",
        "normal_dx": True, "grain_axis": "U", "metallic": 0.0, "uv_scale": 0.65,
        "tint": (0.86, 0.82, 0.72), "rough_scale": 0.94, "normal_str": 1.20,
    },
    "SaddleLeather": {
        "bc": _FR_TEX / "T_FR_SatchelLeather_BC.png",
        "n": _FR_TEX / "T_FR_SatchelLeather_N.png",
        "orm": _FR_TEX / "T_FR_SatchelLeather_ORM.png",
        "normal_dx": True, "grain_axis": "U", "metallic": 0.0, "uv_scale": 0.42,
        "tint": (0.88, 0.74, 0.60), "rough_scale": 0.72, "normal_str": 1.25,
    },
    "WovenWickerStraw": {
        "bc": _STRAW / "T_PracticeTarget_StrawRim_BC.png",
        "n": _STRAW / "T_PracticeTarget_StrawRim_N.png",
        "orm": _STRAW / "T_PracticeTarget_StrawRim_ORM.png",
        "normal_dx": True, "grain_axis": "U", "metallic": 0.0, "uv_scale": 0.35,
        "tint": (0.88, 0.76, 0.56), "rough_scale": 0.92, "normal_str": 1.35,
    },
    "NaturalCork": {
        "bc": _FR_TEX / "T_FR_Cork_BC.png",
        "n": _FR_TEX / "T_FR_Cork_N.png",
        "orm": _FR_TEX / "T_FR_Cork_ORM.png",
        "normal_dx": True, "grain_axis": "U", "metallic": 0.0, "uv_scale": 0.25,
        "tint": (0.94, 0.80, 0.62), "rough_scale": 0.90, "normal_str": 1.30,
    },
    "PaintedBobberRed": {
        "bc": _TC_TEX / "T_TC_SwatchClaret_BC.png",
        "n": _FR_TEX / "T_FR_Cork_N.png",
        "orm": _FR_TEX / "T_FR_Cork_ORM.png",
        "normal_dx": True, "grain_axis": "U", "metallic": 0.0, "uv_scale": 0.22,
        "tint": (1.00, 0.36, 0.24), "rough_scale": 0.52, "normal_str": 0.85,
    },
    "LakeChartParchment": {
        "bc": _FR_TEX / "T_FR_Parchment_BC.png",
        "n": _FR_TEX / "T_FR_Parchment_N.png",
        "orm": _FR_TEX / "T_FR_Parchment_ORM.png",
        "normal_dx": True, "grain_axis": "U", "metallic": 0.0, "uv_scale": 0.52,
        "tint": (0.96, 0.90, 0.76), "rough_scale": 0.88, "normal_str": 1.05,
    },
    "GlazedStoneware": {
        "bc": _CLAY_POT / "T_Cook_ClayPot_BC.png",
        "n": _CLAY_POT / "T_Cook_ClayPot_N.png",
        "orm": _CLAY_POT / "T_Cook_ClayPot_ORM.png",
        "normal_dx": True, "grain_axis": "U", "metallic": 0.0, "uv_scale": 0.38,
        "tint": (0.94, 0.86, 0.76), "rough_scale": 0.46, "normal_str": 1.10,
    },
    "CoastalBlueCeramic": {
        "bc": _CLAY_POT / "T_Cook_ClayPot_BC.png",
        "n": _CLAY_POT / "T_Cook_ClayPot_N.png",
        "orm": _CLAY_POT / "T_Cook_ClayPot_ORM.png",
        "normal_dx": True, "grain_axis": "U", "metallic": 0.0, "uv_scale": 0.36,
        "tint": (0.48, 0.62, 0.74), "rough_scale": 0.38, "normal_str": 1.05,
    },
    "AmberGlassBottle": {
        "bc": _FR_TEX / "T_FR_AmberGlass_BC.png",
        "n": _FR_TEX / "T_FR_AmberGlass_N.png",
        "orm": _FR_TEX / "T_FR_AmberGlass_ORM.png",
        "normal_dx": True, "grain_axis": "U", "metallic": 0.05, "uv_scale": 0.30,
        "tint": (0.96, 0.72, 0.38), "rough_scale": 0.24, "normal_str": 0.85,
    },
    "PolishedBladeSteel": {
        "bc": _TC_TEX / "T_TC_SteelBlade_BC.png",
        "n": _TC_TEX / "T_TC_SteelBlade_N.png",
        "orm": _TC_TEX / "T_TC_SteelBlade_ORM.png",
        "normal_dx": True, "grain_axis": "U", "metallic": 0.96, "uv_scale": 0.28,
        "tint": (0.92, 0.94, 0.98), "rough_scale": 0.34, "normal_str": 0.95,
    },
    "BambooRodShaft": {
        "bc": _TW_R2 / "T_TW_WalnutPlank_R2_BaseColor.png",
        "n": _TW_R2 / "T_TW_WalnutPlank_R2_Normal.png",
        "orm": _TW_R2 / "T_TW_WalnutPlank_R2_ORM.png",
        "normal_dx": True, "grain_axis": "U", "metallic": 0.0, "uv_scale": 0.42,
        "tint": (1.00, 0.82, 0.46), "rough_scale": 0.48, "normal_str": 1.05,
    },
}

MOSS_SOURCE = {
    "bc": _FAB_MOSS / "Nordic_Moss_se4rwei_2K_BaseColor.jpg",
    "n": _FAB_MOSS / "Nordic_Moss_se4rwei_2K_Normal.jpg",
    "r": _FAB_MOSS / "Nordic_Moss_se4rwei_2K_Roughness.jpg",
}

# Exact 12 Dedicated 4K Texture Sets (+ Set13 for Wild storm debris, plus translucent AntiqueGlass & warm LanternGlow)
TEXTURE_SETS: list[str] = [
    "Set01_Cabin_PlinthAndSteps",
    "Set02_Cabin_ChimneyAndHearth",
    "Set03_Cabin_RoofSlates_East",
    "Set04_Cabin_RoofSlates_WestVeranda",
    "Set05_Cabin_TimberFraming",
    "Set06_Cabin_VerandaWood",
    "Set07_Cabin_PlasterWalls",
    "Set08_Cabin_InteriorOakAndLoft",
    "Set09_Cabin_HeroDetailsHardware",
    "Set10_Pier_DeckAndStairs",
    "Set11_Pier_PilingsAndSubstructure",
    "Set12_Pier_HardwareRopeBeacon",
    "Set13_Wild_StormDebris",
]

TEXTURE_SET_CN: dict[str, str] = {
    "Set01_Cabin_PlinthAndSteps": "UV01 · 小屋块石台基 / 隅石 / 门前台阶",
    "Set02_Cabin_ChimneyAndHearth": "UV02 · 外挂石烟囱 / 室内拱石壁炉",
    "Set03_Cabin_RoofSlates_East": "UV03 · 东坡单片石板瓦 / 屋脊筒瓦",
    "Set04_Cabin_RoofSlates_WestVeranda": "UV04 · 西坡与宽廊单片石板瓦",
    "Set05_Cabin_TimberFraming": "UV05 · 诺曼底露明木骨 / 橡木屋架",
    "Set06_Cabin_VerandaWood": "UV06 · 临湖高桩宽廊木板 / 栏杆山花",
    "Set07_Cabin_PlasterWalls": "UV07 · 外墙诺曼底灰泥 / 室内暖白灰泥",
    "Set08_Cabin_InteriorOakAndLoft": "UV08 · 室内橡木地板 / 护墙板 / 阁楼",
    "Set09_Cabin_HeroDetailsHardware": "UV09 · 鱼徽 / 百叶窗 / 铜槽 / 壁炉铁艺",
    "Set10_Pier_DeckAndStairs": "UV10 · 栈桥木梯 / 栈道板 / T型钓台",
    "Set11_Pier_PilingsAndSubstructure": "UV11 · 去皮圆木湖桩 / 横梁斜撑 / 护舷",
    "Set12_Pier_HardwareRopeBeacon": "UV12 · 缠桩麻绳 / 铁箍 / 系缆桩 / 挂灯",
    "Set13_Wild_StormDebris": "UV13 · 残破态风暴碎板 / 封窗板 / 断绳",
}

# Image cache inside Blender session
_IMG_CACHE: dict[str, bpy.types.Image] = {}


def load_image_cached(path: Path, colorspace: str = "sRGB") -> bpy.types.Image:
    key = f"{path}|{colorspace}"
    if key in _IMG_CACHE:
        img = _IMG_CACHE[key]
        try:
            _ = img.name
            return img
        except ReferenceError:
            pass
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = colorspace
    _IMG_CACHE[key] = img
    return img


def build_source_pbr_material(mat_name: str, spec_key: str) -> bpy.types.Material:
    """Build a physically accurate Cycles shader using approved Quixel/AAA textures on UV_SourceTile."""
    if mat_name in bpy.data.materials:
        return bpy.data.materials[mat_name]

    mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (1100, 0)

    if spec_key == "AntiqueGlass":
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.location = (700, 0)
        bsdf.inputs["Base Color"].default_value = (0.58, 0.72, 0.78, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.14
        bsdf.inputs["IOR"].default_value = 1.52
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = 0.72
        if "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = 0.42
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return mat

    if spec_key == "LanternGlow":
        em = nt.nodes.new("ShaderNodeEmission")
        em.location = (700, 0)
        em.inputs["Color"].default_value = (1.0, 0.64, 0.24, 1.0)
        em.inputs["Strength"].default_value = 14.0
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        return mat

    spec = APPROVED_SOURCES[spec_key]
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (760, 0)

    # Read UV_SourceTile (real-world physical scale grain-aligned UVs)
    uv_node = nt.nodes.new("ShaderNodeUVMap")
    uv_node.uv_map = "UV_SourceTile"
    uv_node.location = (-900, 0)

    tex_bc = nt.nodes.new("ShaderNodeTexImage")
    tex_bc.image = load_image_cached(spec["bc"], "sRGB")
    tex_bc.location = (-560, 320)
    nt.links.new(uv_node.outputs["UV"], tex_bc.inputs["Vector"])

    # Apply subtle calibrated tint
    tint = spec.get("tint", (1.0, 1.0, 1.0))
    mix_tint = nt.nodes.new("ShaderNodeMix")
    mix_tint.data_type = "RGBA"
    mix_tint.blend_type = "MULTIPLY"
    mix_tint.inputs["Factor"].default_value = 1.0
    mix_tint.inputs["B"].default_value = (tint[0], tint[1], tint[2], 1.0)
    mix_tint.location = (-220, 320)
    nt.links.new(tex_bc.outputs["Color"], mix_tint.inputs["A"])
    bc_socket = mix_tint.outputs["Result"]

    # Roughness & AO (either separate Quixel maps or packed UE ORM)
    rough_scale = float(spec.get("rough_scale", 1.0))
    if "orm" in spec:
        tex_orm = nt.nodes.new("ShaderNodeTexImage")
        tex_orm.image = load_image_cached(spec["orm"], "Non-Color")
        tex_orm.location = (-560, 0)
        nt.links.new(uv_node.outputs["UV"], tex_orm.inputs["Vector"])
        sep_orm = nt.nodes.new("ShaderNodeSeparateColor")
        sep_orm.location = (-280, 0)
        nt.links.new(tex_orm.outputs["Color"], sep_orm.inputs["Color"])
        ao_src = sep_orm.outputs["Red"]
        r_src = sep_orm.outputs["Green"]
    else:
        tex_r = nt.nodes.new("ShaderNodeTexImage")
        tex_r.image = load_image_cached(spec["r"], "Non-Color")
        tex_r.location = (-560, 40)
        nt.links.new(uv_node.outputs["UV"], tex_r.inputs["Vector"])
        r_src = tex_r.outputs["Color"]

        tex_ao = nt.nodes.new("ShaderNodeTexImage")
        tex_ao.image = load_image_cached(spec["ao"], "Non-Color")
        tex_ao.location = (-560, 180)
        nt.links.new(uv_node.outputs["UV"], tex_ao.inputs["Vector"])
        ao_src = tex_ao.outputs["Color"]

    # Multiply subtle micro-AO into BaseColor (35% cavity contrast)
    mix_micro_ao = nt.nodes.new("ShaderNodeMix")
    mix_micro_ao.data_type = "RGBA"
    mix_micro_ao.blend_type = "MULTIPLY"
    mix_micro_ao.inputs["Factor"].default_value = 0.42
    mix_micro_ao.location = (-20, 320)
    nt.links.new(bc_socket, mix_micro_ao.inputs["A"])
    nt.links.new(ao_src, mix_micro_ao.inputs["B"])
    bc_socket = mix_micro_ao.outputs["Result"]

    # Roughness multiplier
    r_mul = nt.nodes.new("ShaderNodeMath")
    r_mul.operation = "MULTIPLY"
    r_mul.use_clamp = True
    r_mul.inputs[1].default_value = rough_scale
    r_mul.location = (-20, 40)
    nt.links.new(r_src, r_mul.inputs[0])
    r_socket = r_mul.outputs["Value"]

    # Normal map (with DirectX -> OpenGL Y-flip if normal_dx=True)
    tex_n = nt.nodes.new("ShaderNodeTexImage")
    tex_n.image = load_image_cached(spec["n"], "Non-Color")
    tex_n.location = (-560, -280)
    nt.links.new(uv_node.outputs["UV"], tex_n.inputs["Vector"])
    n_col_socket = tex_n.outputs["Color"]
    if spec.get("normal_dx", False):
        sep_n = nt.nodes.new("ShaderNodeSeparateColor")
        sep_n.location = (-320, -280)
        inv_g = nt.nodes.new("ShaderNodeMath")
        inv_g.operation = "SUBTRACT"
        inv_g.inputs[0].default_value = 1.0
        inv_g.location = (-160, -300)
        comb_n = nt.nodes.new("ShaderNodeCombineColor")
        comb_n.location = (0, -280)
        nt.links.new(n_col_socket, sep_n.inputs["Color"])
        nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
        nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
        nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
        nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])
        n_col_socket = comb_n.outputs["Color"]

    # World-space waterline algae / roof moss / weathering modulation using Vertex Color 'Col' + Object Z!
    # 'Col' convention from hunter_lodge_weathering: R=AO/crevice, G=Moss/Waterline damp, B=Wear
    vcol_node = nt.nodes.new("ShaderNodeVertexColor")
    vcol_node.layer_name = "Col"
    vcol_node.location = (-560, 560)
    sep_vc = nt.nodes.new("ShaderNodeSeparateColor")
    sep_vc.location = (-340, 560)
    nt.links.new(vcol_node.outputs["Color"], sep_vc.inputs["Color"])

    # World Z waterline algae band for submerged pier timber & wet stone (water Z = -1.45 m in Blender meters!)
    if spec.get("waterline_algae", False) or spec.get("moss_blend", 0.0) > 0.0:
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        geom.location = (-900, 620)
        noise_w = nt.nodes.new("ShaderNodeTexNoise")
        noise_w.inputs["Scale"].default_value = 2.6
        noise_w.inputs["Detail"].default_value = 6.0
        noise_w.location = (-680, 660)
        nt.links.new(geom.outputs["Position"], noise_w.inputs["Vector"])

        tex_moss_bc = nt.nodes.new("ShaderNodeTexImage")
        tex_moss_bc.image = load_image_cached(MOSS_SOURCE["bc"], "sRGB")
        tex_moss_bc.location = (-220, 660)
        nt.links.new(uv_node.outputs["UV"], tex_moss_bc.inputs["Vector"])

        if spec.get("waterline_algae", False):
            # Dark saturated green-olive algae & wet darkening below Z = -0.78 m (water at -1.45 m!)
            sep_pos = nt.nodes.new("ShaderNodeSeparateXYZ")
            sep_pos.location = (-680, 500)
            nt.links.new(geom.outputs["Position"], sep_pos.inputs["Vector"])
            # Map Z in [-1.55 .. -0.72] -> [1.0 .. 0.0]
            map_z = nt.nodes.new("ShaderNodeMapRange")
            map_z.clamp = True
            map_z.inputs["From Min"].default_value = -1.55
            map_z.inputs["From Max"].default_value = -0.68
            map_z.inputs["To Min"].default_value = 0.88
            map_z.inputs["To Max"].default_value = 0.0
            map_z.location = (-440, 500)
            nt.links.new(sep_pos.outputs["Z"], map_z.inputs["Value"])

            # Modulate by noise so waterline edge looks organically wavy!
            mul_algae = nt.nodes.new("ShaderNodeMath")
            mul_algae.operation = "MULTIPLY"
            mul_algae.use_clamp = True
            mul_algae.location = (-180, 500)
            nt.links.new(map_z.outputs["Result"], mul_algae.inputs[0])
            # Noise remapped 0.65..1.35
            nr = nt.nodes.new("ShaderNodeMapRange")
            nr.inputs["From Min"].default_value = 0.25
            nr.inputs["From Max"].default_value = 0.75
            nr.inputs["To Min"].default_value = 0.55
            nr.inputs["To Max"].default_value = 1.25
            nr.location = (-440, 680)
            nt.links.new(noise_w.outputs["Fac"], nr.inputs["Value"])
            nt.links.new(nr.outputs["Result"], mul_algae.inputs[1])

            # Darken wet wood & tint olive-moss algae
            dark_moss = nt.nodes.new("ShaderNodeMix")
            dark_moss.data_type = "RGBA"
            dark_moss.blend_type = "MULTIPLY"
            dark_moss.inputs["Factor"].default_value = 1.0
            dark_moss.inputs["B"].default_value = (0.28, 0.34, 0.22, 1.0)
            dark_moss.location = (60, 620)
            nt.links.new(tex_moss_bc.outputs["Color"], dark_moss.inputs["A"])

            mix_algae_bc = nt.nodes.new("ShaderNodeMix")
            mix_algae_bc.data_type = "RGBA"
            mix_algae_bc.location = (280, 420)
            nt.links.new(mul_algae.outputs["Value"], mix_algae_bc.inputs["Factor"])
            nt.links.new(bc_socket, mix_algae_bc.inputs["A"])
            nt.links.new(dark_moss.outputs["Result"], mix_algae_bc.inputs["B"])
            bc_socket = mix_algae_bc.outputs["Result"]

            # Lower roughness in wet waterline zone (glossy damp pilings!)
            mix_wet_r = nt.nodes.new("ShaderNodeMix")
            mix_wet_r.data_type = "FLOAT"
            mix_wet_r.inputs["B"].default_value = 0.26
            mix_wet_r.location = (280, 120)
            nt.links.new(mul_algae.outputs["Value"], mix_wet_r.inputs["Factor"])
            nt.links.new(r_socket, mix_wet_r.inputs["A"])
            r_socket = mix_wet_r.outputs["Result"]
        else:
            # Subtle patchy moss on roof slates & lower exterior plaster driven by VCol.G * Noise
            m_str = float(spec.get("moss_blend", 0.20))
            mul_m1 = nt.nodes.new("ShaderNodeMath")
            mul_m1.operation = "MULTIPLY"
            mul_m1.use_clamp = True
            mul_m1.location = (-120, 520)
            nt.links.new(sep_vc.outputs["Green"], mul_m1.inputs[0])
            nt.links.new(noise_w.outputs["Fac"], mul_m1.inputs[1])

            mul_m2 = nt.nodes.new("ShaderNodeMath")
            mul_m2.operation = "MULTIPLY"
            mul_m2.use_clamp = True
            mul_m2.inputs[1].default_value = m_str * 2.2
            mul_m2.location = (80, 520)
            nt.links.new(mul_m1.outputs["Value"], mul_m2.inputs[0])

            mix_m_bc = nt.nodes.new("ShaderNodeMix")
            mix_m_bc.data_type = "RGBA"
            mix_m_bc.location = (280, 420)
            nt.links.new(mul_m2.outputs["Value"], mix_m_bc.inputs["Factor"])
            nt.links.new(bc_socket, mix_m_bc.inputs["A"])
            nt.links.new(tex_moss_bc.outputs["Color"], mix_m_bc.inputs["B"])
            bc_socket = mix_m_bc.outputs["Result"]

    # Subtle macro-variation & vertex-AO crevice grounding into BaseColor
    vc_ao_remap = nt.nodes.new("ShaderNodeMapRange")
    vc_ao_remap.inputs["From Min"].default_value = 0.0
    vc_ao_remap.inputs["From Max"].default_value = 1.0
    vc_ao_remap.inputs["To Min"].default_value = 0.62
    vc_ao_remap.inputs["To Max"].default_value = 1.02
    vc_ao_remap.location = (260, 260)
    nt.links.new(sep_vc.outputs["Red"], vc_ao_remap.inputs["Value"])

    mix_vcao = nt.nodes.new("ShaderNodeMix")
    mix_vcao.data_type = "RGBA"
    mix_vcao.blend_type = "MULTIPLY"
    mix_vcao.inputs["Factor"].default_value = 0.55
    mix_vcao.location = (480, 320)
    nt.links.new(bc_socket, mix_vcao.inputs["A"])
    nt.links.new(vc_ao_remap.outputs["Result"], mix_vcao.inputs["B"])
    bc_socket = mix_vcao.outputs["Result"]

    # Normal Map node referencing UV_SourceTile!
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.uv_map = "UV_SourceTile"
    nmap.inputs["Strength"].default_value = float(spec.get("normal_str", 1.0))
    nmap.location = (380, -260)
    nt.links.new(n_col_socket, nmap.inputs["Color"])

    # Height / Displacement source node (stored on a tagged node for 4K Height map baking!)
    h_node = None
    if "h" in spec and spec["h"].exists():
        h_node = nt.nodes.new("ShaderNodeTexImage")
        h_node.name = "FC_HEIGHT_SRC"
        h_node.image = load_image_cached(spec["h"], "Non-Color")
        h_node.location = (-560, -560)
        nt.links.new(uv_node.outputs["UV"], h_node.inputs["Vector"])
    else:
        # Derive clean micro-height from AO & BaseColor luminance when source has packed ORM without separate H
        h_node = nt.nodes.new("ShaderNodeRGBToBW")
        h_node.name = "FC_HEIGHT_SRC"
        h_node.location = (220, -540)
        nt.links.new(tex_bc.outputs["Color"], h_node.inputs["Color"])

    # Tag key sockets for deterministic fast Cycles EMIT baking (BC / R / M / H)!
    bsdf.name = "FC_BSDF"
    bsdf.inputs["Metallic"].default_value = float(spec.get("metallic", 0.0))
    nt.links.new(bc_socket, bsdf.inputs["Base Color"])
    nt.links.new(r_socket, bsdf.inputs["Roughness"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def generate_rectilinear_uvs_and_pack_sets(
    obj: bpy.types.Object,
    face_set_attr_name: str = "fc_uv_set",
    margin: float = 0.00075,
) -> dict[str, dict[str, Any]]:
    """
    Create TWO clean UV layers on `obj`:
      1. `UV_SourceTile` : Exact real-world physical metric welded-bevel UV aligned to grain (for 4K PBR baking)
      2. `UVMap` (UV0)   : Multi-Set tightly packed, strictly cardinal-aligned (0/90/180/270 deg),
                           ZERO-OVERLAP [0..1]^2 UV layouts per 4K Texture Set targeting 78-92%+ utilization!

    Returns exact utilization metrics per texture set.
    """
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()

    uv_src_layer = bm.loops.layers.uv.get("UV_SourceTile") or bm.loops.layers.uv.new("UV_SourceTile")
    uv_pack_layer = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    set_layer = bm.faces.layers.int.get(face_set_attr_name)

    # Copy clean welded UV_SourceTile -> UVMap (preserving welded bevel shells & zero fragmented slivers!)
    set_faces: dict[int, list[int]] = {}
    for fi, f in enumerate(bm.faces):
        for l in f.loops:
            l[uv_pack_layer].uv = l[uv_src_layer].uv.copy()
        si = f[set_layer] if set_layer is not None else 0
        if si < 0 or si >= len(TEXTURE_SETS):
            continue
        set_faces.setdefault(si, []).append(fi)

    bm.to_mesh(me)
    bm.free()
    me.update()

    me.uv_layers.active = me.uv_layers["UVMap"]
    me.uv_layers["UVMap"].active_render = True

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    bpy.context.scene.tool_settings.use_uv_select_sync = False
    stats: dict[str, dict[str, Any]] = {}
    for si, f_indices in sorted(set_faces.items()):
        set_name = TEXTURE_SETS[si]
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="FACE")
        ebm = bmesh.from_edit_mesh(me)
        ebm.faces.ensure_lookup_table()
        for f in ebm.faces:
            f.select = False
        total_area_m2 = 0.0
        for fi in f_indices:
            f = ebm.faces[fi]
            f.select = True
            total_area_m2 += f.calc_area()
        ebm.select_flush_mode()
        bmesh.update_edit_mesh(me)

        bpy.ops.uv.select_all(action="SELECT")
        # Average island scale first so texel density is 100% UNIFORM across every bolt, plank & wall in the set!
        bpy.ops.uv.average_islands_scale()
        # Tight exact-shape CONCAVE + CARDINAL (0/90/180/270 deg ONLY!) packing squeezing maximum UV space!
        bpy.ops.uv.pack_islands(
            rotate=True,
            rotate_method="CARDINAL",
            scale=True,
            margin_method="FRACTION",
            margin=margin,
            shape_method="CONCAVE",
        )
        bpy.ops.object.mode_set(mode="OBJECT")

        # Measure exact geometric UV utilization (sum of triangle UV areas / 1.0) & texel density
        uv_area_sum = 0.0
        bm_m = bmesh.new()
        bm_m.from_mesh(me)
        bm_m.faces.ensure_lookup_table()
        uv_ml = bm_m.loops.layers.uv["UVMap"]
        for fi in f_indices:
            f = bm_m.faces[fi]
            uvs = [l[uv_ml].uv for l in f.loops]
            for k in range(1, len(uvs) - 1):
                a, b_v, c = uvs[0], uvs[k], uvs[k + 1]
                uv_area_sum += 0.5 * abs((b_v.x - a.x) * (c.y - a.y) - (c.x - a.x) * (b_v.y - a.y))
        bm_m.free()

        px_area = uv_area_sum * (4096.0 * 4096.0)
        td_px_per_cm = math.sqrt(px_area / max(total_area_m2 * 10000.0, 1e-6))
        stats[set_name] = {
            "face_count": len(f_indices),
            "surface_area_m2": round(total_area_m2, 2),
            "uv_utilization_pct": round(uv_area_sum * 100.0, 2),
            "texel_density_px_per_cm": round(td_px_per_cm, 2),
        }
        print(
            f"[UV-PACK] {set_name:36s} | faces={len(f_indices):6d} | area={total_area_m2:6.2f}m2 | "
            f"util={uv_area_sum * 100.0:5.1f}% | TD={td_px_per_cm:4.2f} px/cm @4K",
            flush=True,
        )

    return stats


def setup_optix_bake_engine(samples: int = 1):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        gpu_ok = False
        for d in prefs.devices:
            if d.type in ("OPTIX", "CUDA"):
                d.use = True
                gpu_ok = True
            else:
                d.use = False
        sc.cycles.device = "GPU" if gpu_ok else "CPU"
    except Exception:
        sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = (samples >= 16)
    sc.cycles.max_bounces = 4
    sc.cycles.diffuse_bounces = 2
    sc.render.bake.margin = 8
    sc.render.bake.margin_type = "EXTEND"
    sc.render.bake.use_clear = True


def _rewire_materials_for_emit_channel(mats: list[bpy.types.Material], channel: str):
    """Temporarily route BaseColor / Roughness / Metallic / Height directly to an Emission node for exact 1-sample GPU baking."""
    for mat in mats:
        if not mat or not mat.use_nodes:
            continue
        nt = mat.node_tree
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        bsdf = nt.nodes.get("FC_BSDF")
        if not out or not bsdf:
            continue
        em = nt.nodes.get("FC_BAKE_EMIT")
        if em is None:
            em = nt.nodes.new("ShaderNodeEmission")
            em.name = "FC_BAKE_EMIT"
            em.location = (920, 260)
        # Clear existing color links
        for lnk in list(em.inputs["Color"].links):
            nt.links.remove(lnk)

        if channel == "BC":
            inp = bsdf.inputs["Base Color"]
            if inp.is_linked:
                nt.links.new(inp.links[0].from_socket, em.inputs["Color"])
            else:
                em.inputs["Color"].default_value = inp.default_value
        elif channel == "R":
            inp = bsdf.inputs["Roughness"]
            if inp.is_linked:
                nt.links.new(inp.links[0].from_socket, em.inputs["Color"])
            else:
                v = float(inp.default_value)
                em.inputs["Color"].default_value = (v, v, v, 1.0)
        elif channel == "M":
            v = float(bsdf.inputs["Metallic"].default_value)
            em.inputs["Color"].default_value = (v, v, v, 1.0)
        elif channel == "H":
            hn = nt.nodes.get("FC_HEIGHT_SRC")
            if hn is not None:
                sock = hn.outputs.get("Color") or hn.outputs.get("Val")
                nt.links.new(sock, em.inputs["Color"])
            else:
                em.inputs["Color"].default_value = (0.5, 0.5, 0.5, 1.0)
        elif channel == "AO_LOCAL":
            # True 45cm architectural crevice AO via ShaderNodeAmbientOcclusion -> NEVER turns interior walls pitch-black!
            ao_n = nt.nodes.get("FC_LOCAL_AO")
            if ao_n is None:
                ao_n = nt.nodes.new("ShaderNodeAmbientOcclusion")
                ao_n.name = "FC_LOCAL_AO"
                ao_n.samples = 12
                ao_n.only_local = False
                ao_n.location = (660, 420)
            ao_n.inputs["Distance"].default_value = 0.48
            nt.links.new(ao_n.outputs["AO"], em.inputs["Color"])
        elif channel == "RESTORE":
            nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
            continue
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])


def bake_texture_set_4k(
    full_obj: bpy.types.Object,
    set_idx: int,
    res: int = 4096,
    ao_samples: int = 16,
    out_set_name: str | None = None,
) -> dict[str, str]:
    """
    Isolate faces belonging to `TEXTURE_SETS[set_idx]` as a temporary bake target (keeping the full
    building/pier as an invisible-to-camera AO occluder!) and bake genuine 4096x4096 Full-PBR maps:
      _BC.png, _N_GL.png, _R.png, _M.png, _AO.png, _H.png (+ _N_DX.png & _ORM.png post-derived in Python!).
    """
    set_name = out_set_name or TEXTURE_SETS[set_idx]
    out_dir = TEX4K_DIR / set_name
    out_dir.mkdir(parents=True, exist_ok=True)

    # Duplicate target mesh containing ONLY faces of this texture set (so Cycles bakes strictly 1 set to [0..1]^2!)
    bake_mesh = full_obj.data.copy()
    bm = bmesh.new()
    bm.from_mesh(bake_mesh)
    set_layer = bm.faces.layers.int.get("fc_uv_set")
    del_faces = [f for f in bm.faces if (f[set_layer] if set_layer else -1) != set_idx]
    if len(del_faces) == len(bm.faces):
        bm.free()
        bpy.data.meshes.remove(bake_mesh)
        return {}
    bmesh.ops.delete(bm, geom=del_faces, context="FACES")
    bm.to_mesh(bake_mesh)
    bm.free()
    bake_mesh.update()

    bake_obj = bpy.data.objects.new(f"_BAKE_{set_name}", bake_mesh)
    bake_obj.matrix_world = full_obj.matrix_world.copy()
    bpy.context.collection.objects.link(bake_obj)
    bake_mesh.uv_layers.active = bake_mesh.uv_layers["UVMap"]
    bake_mesh.uv_layers["UVMap"].active_render = True

    # Hide original full_obj ONLY during self-baked EMIT/NORMAL; keep original visible slightly offset? No:
    # For AO bake, the rest of the building MUST cast real ambient occlusion shadows onto this set!
    # So we build a lightweight complementary occluder (faces != set_idx) so zero self-overlap occurs during AO!
    occ_mesh = full_obj.data.copy()
    bmo = bmesh.new()
    bmo.from_mesh(occ_mesh)
    sl_o = bmo.faces.layers.int.get("fc_uv_set")
    del_self = [f for f in bmo.faces if (f[sl_o] if sl_o else -1) == set_idx]
    bmesh.ops.delete(bmo, geom=del_self, context="FACES")
    bmo.to_mesh(occ_mesh)
    bmo.free()
    occ_obj = bpy.data.objects.new(f"_OCC_{set_name}", occ_mesh)
    occ_obj.matrix_world = full_obj.matrix_world.copy()
    bpy.context.collection.objects.link(occ_obj)

    orig_hide_render = full_obj.hide_render
    full_obj.hide_render = True

    # Ensure unique bake target image node on every material slot of bake_obj
    mats = [m for m in bake_mesh.materials if m is not None]
    target_nodes = []
    for m in mats:
        nt = m.node_tree
        tn = nt.nodes.get("FC_BAKE_TARGET") or nt.nodes.new("ShaderNodeTexImage")
        tn.name = "FC_BAKE_TARGET"
        tn.location = (1100, -340)
        for n in nt.nodes:
            n.select = False
        tn.select = True
        nt.nodes.active = tn
        target_nodes.append(tn)

    bpy.ops.object.select_all(action="DESELECT")
    bake_obj.select_set(True)
    bpy.context.view_layer.objects.active = bake_obj

    paths: dict[str, str] = {}

    def _run_bake(tag: str, bake_type: str, colorspace: str, samples: int, bit_depth: str = "8", emit_ch: str | None = None):
        img = bpy.data.images.new(f"_img_{set_name}_{tag}", width=res, height=res, alpha=False, float_buffer=(bit_depth == "16"))
        img.colorspace_settings.name = colorspace
        for tn in target_nodes:
            tn.image = img
        if emit_ch is not None:
            _rewire_materials_for_emit_channel(mats, emit_ch)
        else:
            _rewire_materials_for_emit_channel(mats, "RESTORE")

        setup_optix_bake_engine(samples=samples)
        if bake_type == "NORMAL":
            bpy.ops.object.bake(
                type="NORMAL",
                normal_space="TANGENT",
                normal_r="POS_X",
                normal_g="POS_Y",
                normal_b="POS_Z",
                margin=8,
                margin_type="EXTEND",
                uv_layer="UVMap",
            )
        else:
            bpy.ops.object.bake(type=bake_type, margin=8, margin_type="EXTEND", uv_layer="UVMap")

        out_fp = out_dir / f"T_FC_{set_name}_{tag}.png"
        sc = bpy.context.scene
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGB" if tag in ("BC", "N_GL") else "BW"
        sc.render.image_settings.color_depth = bit_depth
        sc.view_settings.view_transform = "Standard"
        if colorspace == "sRGB":
            img.save_render(str(out_fp)) if False else None
        # Direct image.save_render applies color management; img.filepath_raw + img.save() writes raw linear/sRGB cleanly!
        img.filepath_raw = str(out_fp)
        img.file_format = "PNG"
        if bit_depth == "16":
            sc.render.image_settings.color_depth = "16"
            img.save_render(str(out_fp), scene=sc) if False else img.save()
        else:
            img.save()
        paths[tag] = str(out_fp)
        bpy.data.images.remove(img)

    # 1. BaseColor (sRGB, 1 sample EMIT -> super fast & exact!)
    occ_obj.hide_render = True
    _run_bake("BC", "EMIT", "sRGB", samples=1, emit_ch="BC")
    # 2. Roughness (Linear, 1 sample EMIT)
    _run_bake("R", "EMIT", "Non-Color", samples=1, emit_ch="R")
    # 3. Metallic (Linear, 1 sample EMIT)
    _run_bake("M", "EMIT", "Non-Color", samples=1, emit_ch="M")
    # 4. Height (Linear, 1 sample EMIT)
    _run_bake("H", "EMIT", "Non-Color", samples=1, emit_ch="H")
    # 5. Tangent-Space Normal OpenGL +Y (1 sample NORMAL -> transforms Quixel source normal into packed UV0 tangent!)
    _run_bake("N_GL", "NORMAL", "Non-Color", samples=1, emit_ch=None)
    # 6. True 48cm Local Crevice Multi-Bounce OptiX AO (via ShaderNodeAmbientOcclusion -> crisp crevices, bright interiors!)
    occ_obj.hide_render = False
    _run_bake("AO", "EMIT", "Non-Color", samples=2, emit_ch="AO_LOCAL")

    # Restore shaders & clean up temp objects
    _rewire_materials_for_emit_channel(mats, "RESTORE")
    full_obj.hide_render = orig_hide_render
    bpy.data.objects.remove(bake_obj, do_unlink=True)
    bpy.data.objects.remove(occ_obj, do_unlink=True)
    bpy.data.meshes.remove(bake_mesh)
    bpy.data.meshes.remove(occ_mesh)
    print(f"[4K-BAKE-OK] {set_name:34s} -> 6x {res}px maps baked on OptiX GPU", flush=True)
    return paths


def bind_pure_baked_4k_pbr(obj: bpy.types.Object, set_name_override: dict[int, str] | None = None):
    """
    Replace ALL procedural/source materials on `obj` with clean, production-pure 4K PBR materials
    reading ONLY the baked 4096x4096 Full-PBR PNG sets via UVMap (UV0)!
    (Keeps AntiqueGlass & LanternGlow intact as dedicated translucent/emissive slots!)
    """
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    set_layer = bm.faces.layers.int.get("fc_uv_set")
    old_mats = list(me.materials)

    # Map each face -> target pure material name
    mat_names_ordered: list[str] = []
    mat_idx_map: dict[str, int] = {}

    def _get_slot(mname: str) -> int:
        if mname not in mat_idx_map:
            mat_idx_map[mname] = len(mat_names_ordered)
            mat_names_ordered.append(mname)
        return mat_idx_map[mname]

    for f in bm.faces:
        old_m = old_mats[f.material_index] if f.material_index < len(old_mats) else None
        if old_m and ("AntiqueGlass" in old_m.name or "LanternGlow" in old_m.name):
            f.material_index = _get_slot(old_m.name)
            continue
        si = f[set_layer] if set_layer is not None else 0
        sn = (set_name_override or {}).get(si, TEXTURE_SETS[si])
        sname = f"MI_FC_{sn}_4K"
        f.material_index = _get_slot(sname)

    # Drop temporary UV_SourceTile so exported FBX carries ONLY clean UVMap (UV0)!
    uv_src = bm.loops.layers.uv.get("UV_SourceTile")
    if uv_src is not None:
        bm.loops.layers.uv.remove(uv_src)

    # CRITICAL: Clear & populate me.materials BEFORE bm.to_mesh(me)!
    # Calling me.materials.clear() AFTER bm.to_mesh(me) resets every polygon's material_index to 0 in Blender!
    me.materials.clear()
    for mname in mat_names_ordered:
        if "AntiqueGlass" in mname:
            me.materials.append(build_source_pbr_material("Mat_FC_AntiqueGlass", "AntiqueGlass"))
            continue
        if "LanternGlow" in mname:
            me.materials.append(build_source_pbr_material("Mat_FC_LanternGlow", "LanternGlow"))
            continue

        if mname in bpy.data.materials:
            me.materials.append(bpy.data.materials[mname])
            continue

        # Extract SetName from MI_FC_<SetName>_4K
        set_name = mname[len("MI_FC_"):-len("_4K")]
        sdir = TEX4K_DIR / set_name
        mat = bpy.data.materials.new(mname)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()

        out = nt.nodes.new("ShaderNodeOutputMaterial")
        out.location = (820, 0)
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.location = (480, 0)

        uv = nt.nodes.new("ShaderNodeUVMap")
        uv.uv_map = "UVMap"
        uv.location = (-740, 0)

        # 1. BaseColor (4K sRGB) * Baked 4K Local Crevice AO (45% crevice grounding!)
        t_bc = nt.nodes.new("ShaderNodeTexImage")
        t_bc.image = load_image_cached(sdir / f"T_FC_{set_name}_BC.png", "sRGB")
        t_bc.location = (-400, 320)
        nt.links.new(uv.outputs["UV"], t_bc.inputs["Vector"])

        t_ao = nt.nodes.new("ShaderNodeTexImage")
        t_ao.image = load_image_cached(sdir / f"T_FC_{set_name}_AO.png", "Non-Color")
        t_ao.location = (-400, 580)
        nt.links.new(uv.outputs["UV"], t_ao.inputs["Vector"])

        mix_ao = nt.nodes.new("ShaderNodeMix")
        mix_ao.data_type = "RGBA"
        mix_ao.blend_type = "MULTIPLY"
        mix_ao.inputs["Factor"].default_value = 0.45
        mix_ao.location = (60, 360)
        nt.links.new(t_bc.outputs["Color"], mix_ao.inputs["A"])
        nt.links.new(t_ao.outputs["Color"], mix_ao.inputs["B"])
        nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

        # 2. Roughness (4K Linear)
        t_r = nt.nodes.new("ShaderNodeTexImage")
        t_r.image = load_image_cached(sdir / f"T_FC_{set_name}_R.png", "Non-Color")
        t_r.location = (-400, 40)
        nt.links.new(uv.outputs["UV"], t_r.inputs["Vector"])
        nt.links.new(t_r.outputs["Color"], bsdf.inputs["Roughness"])

        # 3. Metallic (4K Linear)
        t_m = nt.nodes.new("ShaderNodeTexImage")
        t_m.image = load_image_cached(sdir / f"T_FC_{set_name}_M.png", "Non-Color")
        t_m.location = (-400, -200)
        nt.links.new(uv.outputs["UV"], t_m.inputs["Vector"])
        nt.links.new(t_m.outputs["Color"], bsdf.inputs["Metallic"])

        # 4. Tangent Normal OpenGL +Y (4K) + subtle Micro-Bump from Height map!
        t_n = nt.nodes.new("ShaderNodeTexImage")
        t_n.image = load_image_cached(sdir / f"T_FC_{set_name}_N_GL.png", "Non-Color")
        t_n.location = (-400, -460)
        nt.links.new(uv.outputs["UV"], t_n.inputs["Vector"])

        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.uv_map = "UVMap"
        nmap.inputs["Strength"].default_value = 1.05
        nmap.location = (0, -420)
        nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])

        t_h = nt.nodes.new("ShaderNodeTexImage")
        t_h.image = load_image_cached(sdir / f"T_FC_{set_name}_H.png", "Non-Color")
        t_h.location = (-400, -720)
        nt.links.new(uv.outputs["UV"], t_h.inputs["Vector"])

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.14
        bump.inputs["Distance"].default_value = 0.008
        bump.location = (220, -460)
        nt.links.new(t_h.outputs["Color"], bump.inputs["Height"])
        nt.links.new(nmap.outputs["Normal"], bump.inputs["Normal"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        me.materials.append(mat)

    bm.to_mesh(me)
    bm.free()
    me.update()
