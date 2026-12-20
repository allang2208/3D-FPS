#include "DungeonRandomEventNode.h"
#include "../WorldGeneration/RiverPilotFXSubsystem.h"
#include "../Water/ClearwaterRain.h"
#include "DungeonAttributeCheck.h"
#include "DungeonHangingSway.h"
#include "DungeonRoomSubsystem.h"
#include "DungeonSpawnAudio.h"
#include "EerieMirrorReflection.h"
#include "HedgeMazeDungeonGenerator.h"
#if __has_include("../Items/ModificationPlans.h")
#include "../Items/ModificationPlans.h"
#endif
#include "../Monsters/ChainWatcherMonster.h"
#include "../Monsters/EyelessWatcherMonster.h"
#include "MineCavernProgressionSubsystem.h"
#include "../Monsters/BlueCrystalOreSpider.h"
#include "../Monsters/BlueCrystalResearcher.h"
#include "../Monsters/MirrorPhantomBoss.h"

#include "../FPSGAMECharacter.h"
#include "../FPSGAMEPlayerController.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/ForemanZombie.h"
#include "../Monsters/LanternMinerZombie.h"
#include "../Monsters/MinerZombie.h"
#include "../Monsters/MonsterAIController.h"
#include "../Monsters/PoisonMaggotProjectile.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Multiplayer/ColdSteelSharedInventorySubsystem.h"
#include "../Skills/FPSFireMagicComponent.h"
#include "../Skills/FPSFireballProjectile.h"
#include "../Skills/MeteorAssets.h"
#include "../Survival/FPSSurvivalComponent.h"
#include "../UI/ColdSteelCurrency.h"
#include "../UI/ColdSteelPickup.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelWorldInteraction.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "../WorldGeneration/VillageInteriorLighting.h"
#include "Animation/AnimSequence.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "FXSystem.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "NavigationData.h"
#include "NavigationPath.h"
#include "NavigationSystem.h"
#include "NavMesh/NavMeshBoundsVolume.h"
#include "EngineUtils.h"
#if WITH_EDITOR
#include "Builders/CubeBuilder.h"
#include "Components/BrushComponent.h"
#include "Engine/Polys.h"
#include "Model.h"
#endif
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Sound/SoundBase.h"

namespace
{
constexpr TCHAR EerieMirrorFrameMeshAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/EerieMirror/Meshes/SM_DungeonEvent_EerieMirror_Frame.SM_DungeonEvent_EerieMirror_Frame");
constexpr TCHAR EerieMirrorGlassMeshAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/EerieMirror/Meshes/SM_DungeonEvent_EerieMirror_Glass.SM_DungeonEvent_EerieMirror_Glass");
constexpr TCHAR EerieMirrorGlassShatteredMeshAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/EerieMirror/Meshes/SM_DungeonEvent_EerieMirror_GlassShattered.SM_DungeonEvent_EerieMirror_GlassShattered");
constexpr TCHAR EerieMirrorShatterVfxAssetPath[] =
	TEXT("/Game/Dungeons/FacilityDetailRepair20261010/FX/NS_GlassShatter_NoMarks.NS_GlassShatter_NoMarks");
constexpr TCHAR SupplyPileMeshAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/SupplyPile/Meshes/SM_DungeonEvent_SupplyPile.SM_DungeonEvent_SupplyPile");
constexpr TCHAR MysteryChestBaseMeshAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/MysteryChest/Meshes/SM_DungeonEvent_MysteryChest_Base.SM_DungeonEvent_MysteryChest_Base");
constexpr TCHAR MysteryChestLidMeshAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/MysteryChest/Meshes/SM_DungeonEvent_MysteryChest_Lid.SM_DungeonEvent_MysteryChest_Lid");
constexpr TCHAR GoddessStatueMeshAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/GoddessStatue/Meshes/SM_DungeonEvent_GoddessStatue.SM_DungeonEvent_GoddessStatue");
constexpr TCHAR DemonStatueMeshAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/DemonStatue/Meshes/SM_DungeonEvent_DemonStatue.SM_DungeonEvent_DemonStatue");
constexpr TCHAR AbandonedOreCartMeshAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_AbandonedOreCart.SM_DungeonEvent_AbandonedOreCart");
constexpr TCHAR ForemanLedgerMeshAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_ForemanLedger.SM_DungeonEvent_ForemanLedger");
constexpr TCHAR ExposedCrystalVeinMeshAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_ExposedCrystalVein.SM_DungeonEvent_ExposedCrystalVein");
constexpr TCHAR DynamiteMagazineMeshAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_DynamiteMagazine.SM_DungeonEvent_DynamiteMagazine");
constexpr TCHAR ToxicGasVentMeshAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_ToxicGasVent.SM_DungeonEvent_ToxicGasVent");
constexpr TCHAR MinersRationCacheMeshAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_MinersRationCache.SM_DungeonEvent_MinersRationCache");
constexpr TCHAR CanaryCageMeshAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_CanaryCage.SM_DungeonEvent_CanaryCage");
constexpr TCHAR MineSpiritShrineMeshAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_MineSpiritShrine.SM_DungeonEvent_MineSpiritShrine");
constexpr TCHAR KarstMineralSpringMeshAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_KarstMineralSpring.SM_DungeonEvent_KarstMineralSpring");
constexpr TCHAR KarstMineralSpringWaterMeshAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_KarstMineralSpring_Water.SM_DungeonEvent_KarstMineralSpring_Water");
constexpr TCHAR KarstMineralSpringDripAudioAssetPath[] =
	TEXT("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Audio/SC_CAV_T2_StalactiteDrips_RandomMix.SC_CAV_T2_StalactiteDrips_RandomMix");
constexpr TCHAR LanternCodeMeshAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_LanternCode.SM_DungeonEvent_LanternCode");
constexpr TCHAR ApprovedCampfireFlameAssetPath[] =
	TEXT("/Game/Building/Campfire20261013/TorchFire/NS_CampfireTorchFire.NS_CampfireTorchFire");
constexpr TCHAR HearthFlameVolumeMeshAssetPath[] =
	TEXT("/Game/Weapons/WoodenTorch20261122/WindResponseR10/SM_HearthFlameVolume.SM_HearthFlameVolume");
constexpr TCHAR GoldPillarMeshAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/VFX/SM_DungeonEvent_GoldPillar.SM_DungeonEvent_GoldPillar");
constexpr TCHAR CrimsonPillarMatAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/VFX/MI_DungeonEvent_CrimsonPillarVFX.MI_DungeonEvent_CrimsonPillarVFX");
constexpr TCHAR ToxicRoomGasSystemAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/VFX/NS_DungeonEvent_ToxicRoomGas.NS_DungeonEvent_ToxicRoomGas");
constexpr TCHAR ToxicRoomGasFallbackAssetPath[] =
	TEXT("/Game/Monsters/M10Mawcrawler/CombatPaceV10/NS_M10LocalPoisonGas.NS_M10LocalPoisonGas");
constexpr TCHAR ToxicGasReleaseSoundAssetPath[] =
	TEXT("/Game/Monsters/M10Mawcrawler/Audio/AudioV1/S_M10_Gas.S_M10_Gas");
constexpr TCHAR RewardCueAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/Audio/S_DungeonEvent_Reward.S_DungeonEvent_Reward");
constexpr TCHAR TrapCueAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/Audio/S_DungeonEvent_Trap.S_DungeonEvent_Trap");
constexpr TCHAR ChestOpenCueAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/Audio/S_DungeonEvent_ChestOpen.S_DungeonEvent_ChestOpen");
constexpr TCHAR BlessingCueAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/Audio/S_DungeonEvent_Blessing.S_DungeonEvent_Blessing");
constexpr TCHAR DemonPactCueAssetPath[] =
	TEXT("/Game/Dungeons/UniversalEvents/Audio/S_DungeonEvent_DemonPact.S_DungeonEvent_DemonPact");

/** Exact trap true damage ratio for Supply Pile: 10% of player's MaxHealth (2026-12-11 tuning pass, was 20%). */
constexpr float TrapMaxHealthTrueDamageRatio = 0.10f;

// =============================================================================
// 属性检定五档基准（2026-12-11 数值精修）
// 边界 [10%, 99%]，软拐点 20 / 80，每级 3 属性点、初始六维各 10 点。
// 锚点：Lv20 把 57 点全投单一属性（属性值 67）时
//   T1 89.9% / T2 82.8% / T3 75.0% / T4 67.0% / T5 60.0%
// 禁止在事件里再写裸字面量基准率；新增检定一律引用本表。
// =============================================================================
constexpr double DungeonCheckTierTrivialBasePct  = 27.0;  // T1 极易
constexpr double DungeonCheckTierEasyBasePct     = 16.0;  // T2 简单
constexpr double DungeonCheckTierStandardBasePct = 8.0;   // T3 标准
constexpr double DungeonCheckTierHardBasePct     = 0.0;   // T4 困难
constexpr double DungeonCheckTierSevereBasePct   = -7.0;  // T5 极难

/** Supply Pile (冒险者遗物) — 2026-12-11: pure-RNG tails replaced by two attribute checks. */
constexpr int64 SupplyPilePotionCount = 2;               // 2 瓶随机生命药水
constexpr int64 SupplyPileStoneCount = 2;                // 2 瓶随机生命药水 + 2 强化石

/** Goddess Statue (古老女神像) — 2026-12-11: blessing magnitudes re-tuned down. */
constexpr float GoddessWarAtkPct = 10.f;                 // 战辉赐福：物攻/魔攻 +10%
constexpr float GoddessAegisDefPct = 10.f;               // 圣佑庇护：物防/魔防 +10%
constexpr float GoddessHuntMovePct = 5.f;                // 狩月灵佑：移动速度 +5%
constexpr float GoddessHuntRegenPct = 50.f;              // 狩月灵佑：体力/魔力恢复速度 +50%

/** Demon Statue (恶魔雕像) — 2026-12-11: war pact +20%, bounty = stones only, refusal triggers a fight. */
constexpr float DemonPactAtkPct = 20.f;                  // 战契：物攻/魔攻 +20%
constexpr int64 DemonBountyStones = 4;                   // 深渊重礼：强化石 ×4（灵魂已移除）
constexpr int32 DemonRefusalMinerCount = 2;              // 拒绝契约：2 只矿工强行遭遇战

/** Uniform scale for hinged Mystery Chest (~187x116x134 cm -> ~157x97x112 cm) fitting cleanly in M1-M8. */
constexpr float MysteryChestMeshScale = 0.84f;

/** Uniform scale for SM_DungeonEvent_GoddessStatue (107.6x116.8x215 cm, Z=0 base pivot, +X front). */
constexpr float GoddessStatueMeshScale = 1.0f;

/** Uniform scale for SM_DungeonEvent_DemonStatue (98.6x120.5x215 cm, Z=0 base pivot, +X front). */
constexpr float DemonStatueMeshScale = 1.0f;

/** Timed duration (seconds) for Ancient Goddess Statue blessings, Demon War Pact & Mine Event status cards: 10 min. */
constexpr float GoddessBlessDurationSec = 600.f;
constexpr float DemonPrayerDurationSec = 600.f;
constexpr float MineEventStatusDurationSec = 600.f;

/** Abandoned Ore Cart (脱轨的矿车) — 2026-12-12 Excel alignment: T2/T2, stone+magic_crystal_ore, 15% MaxHP trap. */
constexpr float OreCartTrapTrueDamageRatio = 0.15f;
constexpr int64 OreCartSuccessStones = 1;
constexpr int64 OreCartSuccessMagicOre = 10;

/** Foreman's Black Ledger (工头的黑账本) — 2026-12-12 Excel alignment: T3/T3 + Choice 2 forced combat, -10% ATK/MATK, +5% DEF/MDEF. */
constexpr int64 ForemanLedgerTreasureStones = 2;
constexpr int64 ForemanLedgerTreasureSouls = 1000;
constexpr float ForemanLedgerDebtAtkPct = -10.f;
constexpr float ForemanLedgerGratitudeDefPct = 5.f;

/** Exposed Crystal Vein (裸露的晶矿脉) — 2026-12-12 Excel alignment: T2/T2, 15% shatter, 50% mana + 500 souls, Researcher ambush. */
constexpr float CrystalVeinTrapTrueDamageRatio = 0.15f;
constexpr float CrystalVeinManaRestoreRatio = 0.50f;
constexpr int64 CrystalVeinSuccessStones = 1;
constexpr int64 CrystalVeinSuccessMagicOre = 10;
constexpr int64 CrystalVeinMagicSouls = 500;

/** Dynamite Magazine (炸药储藏库) — 2026-12-12 Excel alignment: T3/T4, 20% blast true damage. */
constexpr float DynamiteMagazineTrapTrueDamageRatio = 0.20f;
constexpr int64 DynamiteDisarmStones = 2;
constexpr int64 DynamiteDisarmSouls = 360;
constexpr int64 DynamiteBlastStones = 2;
constexpr int64 DynamiteBlastSouls = 260;

/** Toxic Gas Vent (封堵的毒气泄压阀) — 2026-12-12 Excel alignment: T3/T2, 15% true damage, 2 stones + 1000 souls. */
constexpr float ToxicGasVentPoisonDamageRatio = 0.15f;
constexpr float ToxicGasVentBurstDamageRatio = 0.15f;
constexpr int64 ToxicGasVentSuccessStones = 2;
constexpr int64 ToxicGasVentSuccessSouls = 1000;

/** Miner's Ration Campfire Cache (矿工补给篝火箱) — 2026-12-12 Excel alignment: deterministic rest + T2 Luck. */
constexpr float RationCacheFullHealHpRatio = 0.50f;
constexpr float RationCacheFullHealMpRatio = 0.50f;
constexpr float RationCacheFullHealSanRatio = 0.50f;
constexpr float RationCacheLuckyHealHpRatio = 0.20f;
constexpr int64 RationCacheLuckySouls = 300;
constexpr float RationCacheScaldDamageRatio = 0.10f;
constexpr int64 RationCacheScaldSouls = 60;

/** Mine Canary Cage (矿井金丝雀笼) — 2026-12-12 Excel alignment: T2/T2, 10% scratch, reveal 4/3/2. */
constexpr float CanaryCageTrapTrueDamageRatio = 0.10f;
constexpr int32 CanaryCageFlyRevealDepth = 4;
constexpr float CanaryCageAlertCritPct = 5.f;
constexpr float CanaryCageAlertMovePct = 2.f;
constexpr int32 CanaryCageDrawerRevealDepth = 3;
constexpr int64 CanaryCageDrawerStones = 1;
constexpr int64 CanaryCageDrawerSouls = 300;
constexpr int32 CanaryCageSafeRevealDepth = 2;

/** Mine Spirit Offering Shrine (矿道地灵供龛) — 2026-12-12 Excel alignment. */
constexpr float MineSpiritShrineFoodHealHpRatio = 0.25f;
constexpr int64 MineSpiritShrineFoodStones = 2;
constexpr int64 MineSpiritShrineFoodMagicOre = 10;
constexpr int64 MineSpiritShrineFoodSouls = 500;
constexpr float MineSpiritShrineFavorStatPct = 15.f;
constexpr int64 MineSpiritShrineDrinkStones = 2;
constexpr int64 MineSpiritShrineDrinkSouls = 500;
constexpr float MineSpiritShrineTorchCritPct = 5.f;
constexpr float MineSpiritShrineTorchMovePct = 2.f;
constexpr int32 MineSpiritShrineTorchRevealDepth = 3;

/** Karst Mineral Spring (喀斯特滴水石泉) — 2026-12-12 Excel alignment: T1/T2, +100 water, +50% SAN, +25% HP/all-regen. */
constexpr float KarstSpringDrinkHydrationGain = 100.f;
constexpr float KarstSpringDrinkSanityRatio = 0.50f;
constexpr float KarstSpringDrinkHealHpRatio = 0.25f;
constexpr float KarstSpringVitalityRegenPct = 25.f;
const FVector KarstSpringAudioLocalPos(-4.f, -2.f, 26.f);

/** Miner's Signal Lantern Post (矿灯暗号) — 2026-12-12 Excel alignment: T3/T3, reveal 6/2, 500 souls, 15% MP. */
constexpr double LanternCodeDecodeBaseRatePct = DungeonCheckTierStandardBasePct;
constexpr double LanternCodeFollowBaseRatePct = DungeonCheckTierStandardBasePct;
constexpr int32 LanternCodeDecodeRevealDepth = 6;
constexpr int32 LanternCodeSafeRevealDepth = 2;
constexpr int64 LanternCodeDecodeSouls = 500;
constexpr int64 LanternCodeFollowSouls = 500;
constexpr int64 LanternCodeFollowEnhancementStones = 1;
constexpr float LanternCodeSafeManaRestoreRatio = 0.15f;

/** Exact local-space iron brazier charcoal center (cm) measured from SM_DungeonEvent_MineSpiritShrine. */
const FVector MineSpiritShrineFlameLocalPos(17.7f, -21.1f, 85.9f);
const FVector MineSpiritShrineHearthLightLocalPos(17.7f, -21.1f, 119.0f);

/** Exact local-space firepit log-cluster center (cm) measured from SM_DungeonEvent_MinersRationCache. */
const FVector MinersRationCacheFlameLocalPos(39.6f, -4.3f, 25.5f);
const FVector MinersRationCacheHearthLightLocalPos(39.6f, -4.3f, 56.0f);

/** Dwell interval (seconds) inside room-wide toxic gas before stacking +1 UMaggotPoisonComponent stack. */
constexpr float ToxicGasPoisonStackIntervalSec = 0.5f;
constexpr float ToxicGasSmokeHoldSec = 7.0f;
constexpr float ToxicGasSmokeFadeSec = 1.5f;
constexpr float ToxicGasSmokeLifetimeSec = ToxicGasSmokeHoldSec + ToxicGasSmokeFadeSec;
constexpr float ToxicGasSurgeDurationSec = 1.8f;
constexpr float ToxicGasOriginSwapIntervalSec = 0.22f;

/** Meteor ground-impact explosion radius (cm) for failed Dynamite Magazine checks (fits M1-M8 transition rooms cleanly). */
constexpr float DynamiteBlastRadiusCm = 260.f;

/** Non-lethal current HP & MP sacrifice ratio at Demon Statue (30%, strictly leaves >= 1 HP). */
constexpr float DemonSacrificeCurrentRatio = 0.30f;

/** Exact rear barrel hinge pin coordinates in unscaled SM_DungeonEvent_MysteryChest_Base local space (cm). */
const FVector MysteryChestHingeLocalPos(0.f, -50.2f, 79.4f);

/** Final wide-open resting roll angle (negative Roll around +X lifts front +Y lid UP and BACK away from player). */
constexpr float MysteryChestFinalOpenRollDeg = -106.f;

/** Total duration of weighted 4-phase chest lid opening swing (seconds). */
constexpr float MysteryChestOpenDurationSec = 0.95f;

/** Default grounded warm-amber beacon fill light intensity (cd), calibrated for moody dark cavern lighting. */
constexpr float DefaultBeaconGlowIntensityCd = 5.2f;

/** Calibrated softer fill intensity (cd) for antique white marble SM_DungeonEvent_GoddessStatue (keeps Luma>240 <= 0.08%). */
constexpr float GoddessBeaconGlowIntensityCd = 2.6f;

/** Calibrated abyssal crimson fill intensity (cd) for dark basalt SM_DungeonEvent_DemonStatue (red has lower Rec.709 luma). */
constexpr float DemonBeaconGlowIntensityCd = 5.4f;

/** Calibrated golden fill intensity (cd) for derailed iron/oak SM_DungeonEvent_AbandonedOreCart. */
constexpr float OreCartBeaconGlowIntensityCd = 4.8f;

/** Tunable framework parameters for HedgeMaze Exclusive Crimson Event 「游荡的观者 (`wanderingWatcher`)」. */
constexpr TCHAR WanderingWatcherEyeballItemId[] = TEXT("horrific_eyeball");
constexpr TCHAR WanderingWatcherPreviewMeshPath[] =
	TEXT("/Game/Monsters/ChainWatcher/Eyeless/CorpseFollow/SK_EyelessWatcher_CorpseFollow.SK_EyelessWatcher_CorpseFollow");
constexpr TCHAR WanderingWatcherIdleAnimPath[] =
	TEXT("/Game/Monsters/ChainWatcher/Animations/A_ChainWatcher_Idle.A_ChainWatcher_Idle");
constexpr TCHAR WanderingWatcherWalkAnimPath[] =
	TEXT("/Game/Monsters/ChainWatcher/Animations/A_ChainWatcher_Walk.A_ChainWatcher_Walk");
constexpr double WanderingWatcherAmbushAgiBaseRatePct = DungeonCheckTierHardBasePct;
constexpr float WanderingWatcherWanderSpeedCms = 88.f;
constexpr float WanderingWatcherWanderRadiusMinCm = 130.f;
constexpr float WanderingWatcherWanderRadiusMaxCm = 300.f;
constexpr float WanderingWatcherCapsuleRadiusCm = 54.f;
constexpr float WanderingWatcherCapsuleHalfHeightCm = 135.f;
constexpr float WanderingWatcherBeaconGlowIntensityCd = 22.f;

/** Asset & ghost-light config for HedgeMaze Gold Event #7: 「诡异的幽光枯树 (`eerieGlowDeadTree`)」.
 *  SM_HM_EGT_HollowTree: 300 cm, Z=0 grounded, hollow mouth faces +X_local, Nanite ON, 2 analytical KBoxElems,
 *  trunk-cavity cyan emissive baked into vertex color R (material breathing pulse, zero CPU).
 *  Gameplay choices, checks & rewards are intentionally deferred for future design (only safe leave option active). */
constexpr TCHAR EgtHollowTreeMeshPath[] =
	TEXT("/Game/Dungeons/HedgeMaze/EerieGlowDeadTree/Meshes/SM_HM_EGT_HollowTree.SM_HM_EGT_HollowTree");
constexpr TCHAR EgtWispMotesMeshPath[] =
	TEXT("/Game/Dungeons/HedgeMaze/EerieGlowDeadTree/Meshes/SM_HM_EGT_WispMotes.SM_HM_EGT_WispMotes");
// Blender manifest cavity anchor (-3.5, -4.2, 103.8) cm, nudged slightly toward the mouth so the cyan spill reaches the roots.
const FVector EgtCavityGlowRelLoc(6.f, -4.f, 104.f);
const FLinearColor EgtCavityGlowColor(0.10f, 0.95f, 0.85f, 1.f);
constexpr float EgtCavityGlowIntensity = 4.6f;      // Unitless, ue5-lighting-workflow k=7.0, CastShadows=false
constexpr float EgtCavityGlowRadiusCm = 330.f;
constexpr float EgtBeaconGlowIntensityCd = 9.f;
// V2 chain fix (2026-12-19): chains & bells split from SM_HM_EGT_HollowTree, pivot = hanging point (Blender manifest v2, UE cm).
struct FEgtHangingPartSpec
{
	const TCHAR* MeshPath;
	FVector PivotRelLoc;
	float LengthCm;
	float MaxTiltDeg;
	float RadiusCm;
};
const FEgtHangingPartSpec EgtHangingPartSpecs[] = {
	{ TEXT("/Game/Dungeons/HedgeMaze/EerieGlowDeadTree/Meshes/SM_HM_EGT_ChainL.SM_HM_EGT_ChainL"),         FVector(-0.13f,   78.29f, 183.39f), 72.8f, 16.f, 6.f },
	{ TEXT("/Game/Dungeons/HedgeMaze/EerieGlowDeadTree/Meshes/SM_HM_EGT_ChainR.SM_HM_EGT_ChainR"),         FVector(-0.25f,  -83.87f, 188.04f), 89.0f, 16.f, 6.f },
	{ TEXT("/Game/Dungeons/HedgeMaze/EerieGlowDeadTree/Meshes/SM_HM_EGT_BellBig.SM_HM_EGT_BellBig"),       FVector(-0.14f, -119.61f, 195.97f), 71.4f, 18.f, 9.f },
	{ TEXT("/Game/Dungeons/HedgeMaze/EerieGlowDeadTree/Meshes/SM_HM_EGT_BellSmallL.SM_HM_EGT_BellSmallL"), FVector( 0.32f,   67.31f, 259.85f), 37.5f, 20.f, 6.f },
	{ TEXT("/Game/Dungeons/HedgeMaze/EerieGlowDeadTree/Meshes/SM_HM_EGT_BellSmallR.SM_HM_EGT_BellSmallR"), FVector(-0.05f,  -83.75f, 265.64f), 43.2f, 20.f, 6.f },
};

/** Asset & ghost-light config for HedgeMaze Gold Event #8: 「幽灵蔷薇 (`ghostRose`)」.
 *  SM_HM_GRS_GhostRoseTree: 240 cm, Z=0 grounded, sculpted front faces +X_local, Nanite ON, 2 analytical KBoxElems,
 *  six blooms + two buds carry a cyan emissive mask in vertex color R (material breathing pulse, zero CPU).
 *  Petal motes reuse the approved additive M_HM_EGT_WispMote. Choices/checks/rewards deferred for future design. */
constexpr TCHAR GrsRoseTreeMeshPath[] =
	TEXT("/Game/Dungeons/HedgeMaze/GhostRose/Meshes/SM_HM_GRS_GhostRoseTree.SM_HM_GRS_GhostRoseTree");
constexpr TCHAR GrsPetalMotesMeshPath[] =
	TEXT("/Game/Dungeons/HedgeMaze/GhostRose/Meshes/SM_HM_GRS_PetalMotes.SM_HM_GRS_PetalMotes");
// Blender manifest bloom anchors (upper / lower bloom clusters, already pushed 14 cm toward the viewer).
const FVector GrsBloomLightUpperRelLoc(16.f, -11.f, 212.f);
const FVector GrsBloomLightLowerRelLoc(17.f, -1.f, 130.f);
constexpr float GrsBloomLightIntensity = 2.8f;      // Unitless, k=7.0, CastShadows=false
constexpr float GrsBloomLightRadiusCm = 240.f;
constexpr float GrsBeaconGlowIntensityCd = 8.f;
// 2026-12-19: natural height-map soil mound (irregular edge, roots fully buried) using approved M_HM_A24_Nursery soil.
constexpr TCHAR GrsSoilMoundMeshPath[] =
	TEXT("/Game/Dungeons/HedgeMaze/GhostRose/Meshes/SM_HM_GRS_SoilMound.SM_HM_GRS_SoilMound");

/** Calibrated crimson fill intensity (cd) for cursed dark-oak SM_DungeonEvent_ForemanLedger. */
constexpr float ForemanLedgerBeaconGlowIntensityCd = 4.6f;
constexpr float CrystalVeinBeaconGlowIntensityCd = 4.6f;
constexpr float DynamiteMagazineBeaconGlowIntensityCd = 4.3f;
constexpr float ToxicGasVentBeaconGlowIntensityCd = 4.3f;
constexpr float MinersRationCacheBeaconGlowIntensityCd = 3.7f;
constexpr float CanaryCageBeaconGlowIntensityCd = 4.0f;
constexpr float MineSpiritShrineBeaconGlowIntensityCd = 4.2f;
constexpr float KarstSpringBeaconGlowIntensityCd = 3.7f;
constexpr float LanternCodeBeaconGlowIntensityCd = 4.0f;

/** Tunable framework parameters for Universal Gold Event #5: Eerie Floor Mirror (eerieMirror). */
constexpr float EerieMirrorInspectMinSanity = 60.f;           // Prerequisite: SAN >= 60
constexpr double EerieMirrorInspectSpiritBaseRatePct = DungeonCheckTierStandardBasePct; // Option 0: Spirit check (T3 = 8.0)
constexpr int32 EerieMirrorInspectRevealDepth = 3;            // Option 0 success: scout next 3 rooms
constexpr float EerieMirrorInsightBonusPct = 15.f;            // Buff "镜中洞察": +15% check success rate
constexpr int32 EerieMirrorInsightCheckCharges = 3;           // Buff "镜中洞察": lasts for next 3 random event checks
constexpr float EerieMirrorInspectFailMaxSanityRatio = 0.25f; // Option 0 failure: lose 25% of MaxSanity
constexpr float EerieMirrorMentalWeaknessDurationSec = 600.f; // Debuff "精神虚弱": 10 min (600s)
constexpr float EerieMirrorMentalWeaknessMagicDmgPct = -15.f; // Magic damage -15%
constexpr float EerieMirrorMentalWeaknessMagicCdPct = 25.f;   // Magic cooldown +25% (excludes martial skills)
const FVector EerieMirrorGlassLocalCenter(1.15f, 0.f, 116.25f);
const FVector EerieMirrorGlassLocalNormal(1.f, 0.f, 0.f);
constexpr float EerieMirrorGlassWidthCm = 62.4f;
constexpr float EerieMirrorGlassHeightCm = 161.5f;

constexpr float EerieMirrorBeaconGlowIntensityCd = 4.1f;

FString FriendlyItemDisplayName(const FString& ItemDefId)
{
	if (ItemDefId == TEXT("hp_potion")) return TEXT("治疗药水");
	if (ItemDefId == TEXT("hp_potion_medium")) return TEXT("中级生命药水");
	if (ItemDefId == TEXT("hp_potion_high")) return TEXT("高级生命药水");
	if (ItemDefId == TEXT("hp_potion_special")) return TEXT("特级生命药水");
	if (ItemDefId == TEXT("mp_potion")) return TEXT("魔力药水");
	if (ItemDefId == TEXT("mp_potion_medium")) return TEXT("中级魔法药水");
	if (ItemDefId == TEXT("mp_potion_high")) return TEXT("高级魔法药水");
	if (ItemDefId == TEXT("mp_potion_special")) return TEXT("特级魔法药水");
	if (ItemDefId == TEXT("enhancement_stone")) return TEXT("强化石");
	if (ItemDefId == TEXT("souls")) return TEXT("灵魂");
	if (ItemDefId == TEXT("bread")) return TEXT("普通面包");
	if (ItemDefId == TEXT("baguette_bread")) return TEXT("法棍面包");
	if (ItemDefId == TEXT("roasted_sausage")) return TEXT("烤香肠");
	if (ItemDefId == TEXT("roasted_meat_chunk")) return TEXT("烤小肉块");
	if (ItemDefId == TEXT("roasted_chicken_leg")) return TEXT("烤鸡腿");
	if (ItemDefId == TEXT("roasted_lamb_ribs")) return TEXT("烤羊肋排");
	if (ItemDefId == TEXT("roasted_large_steak")) return TEXT("烤大肉排");
	if (ItemDefId == TEXT("roasted_large_lamb")) return TEXT("大份烤羊排");
	if (ItemDefId == TEXT("mineral_water")) return TEXT("矿泉水");
	if (ItemDefId == TEXT("purify_elixir")) return TEXT("清心解毒合剂");
	if (ItemDefId == TEXT("stamina_elixir")) return TEXT("活力耐力药剂");
	if (ItemDefId == TEXT("soda_can")) return TEXT("罐装汽水");
	if (ItemDefId == TEXT("beer_1999")) return TEXT("1999啤酒");
	if (ItemDefId == TEXT("wine_baifei")) return TEXT("白非红酒");
	if (ItemDefId == TEXT("beer_dalishi")) return TEXT("大力士精酿");
	if (ItemDefId == TEXT("liquor_chongtian")) return TEXT("冲天");
	if (ItemDefId == TEXT("ue_wooden_torch")) return TEXT("火把");
	if (ItemDefId == TEXT("ironOre")) return TEXT("铁矿石");
	if (ItemDefId == TEXT("silverOre")) return TEXT("银矿石");
	if (ItemDefId == TEXT("goldOre")) return TEXT("金矿石");
	if (ItemDefId == TEXT("mithrilOre")) return TEXT("秘银矿石");
	if (ItemDefId == TEXT("starSapphire")) return TEXT("星蓝宝石");
	if (ItemDefId == TEXT("magic_crystal_ore")) return TEXT("魔晶矿");
	if (ItemDefId == TEXT("wood")) return TEXT("木材");
	if (ItemDefId == TEXT("enchant_scroll_convergence")) return TEXT("附魔卷轴：汇聚");
	if (ItemDefId == TEXT("enchant_scroll_heavy")) return TEXT("附魔卷轴：沉重");
	if (ItemDefId == TEXT("enchant_scroll_sharp")) return TEXT("附魔卷轴：锋利的");
	if (ItemDefId == TEXT("enchant_scroll_calm")) return TEXT("附魔卷轴：冷静的");
	if (ItemDefId == TEXT("enchant_scroll_boundless_strength")) return TEXT("附魔卷轴：力大无穷");
	if (ItemDefId == TEXT("enchant_scroll_blood_wolf")) return TEXT("附魔卷轴：血狼");
	if (ItemDefId == TEXT("enchant_scroll_frost_hawk")) return TEXT("附魔卷轴：霜鸦");
	if (ItemDefId == TEXT("enchant_scroll_azure_dragon")) return TEXT("附魔卷轴：苍龙");
	if (ItemDefId == TEXT("enchant_scroll_dealer")) return TEXT("附魔卷轴：庄家");
	if (ItemDefId == TEXT("enchant_scroll_big_blind")) return TEXT("附魔卷轴：大盲注");
	if (ItemDefId == TEXT("enchant_scroll_berserk")) return TEXT("附魔卷轴：狂暴的");
	if (ItemDefId == TEXT("enchant_scroll_cowboy")) return TEXT("附魔卷轴：牛仔");
	if (ItemDefId == TEXT("enchant_scroll_rift_slash")) return TEXT("附魔卷轴：裂空");
	if (ItemDefId == TEXT("enchant_scroll_electrified")) return TEXT("附魔卷轴：感电的");
	if (ItemDefId == TEXT("enchant_scroll_shatter_bullet")) return TEXT("附魔卷轴：碎裂子弹");
	if (ItemDefId == TEXT("enchant_scroll_skeleton")) return TEXT("附魔卷轴：骷髅射手");
	if (ItemDefId == TEXT("enchant_scroll_tarantula")) return TEXT("附魔卷轴：狼蛛");
	if (ItemDefId == TEXT("enchant_scroll_turbocharger")) return TEXT("附魔卷轴：涡轮增压");
	return ItemDefId;
}

const TArray<FString>& GetShrineFoodCandidates()
{
	// Ordered lowest-tier first so basic rations are offered before rare feasts.
	static const TArray<FString> Foods = {
		TEXT("bread"), TEXT("baguette_bread"), TEXT("roasted_sausage"),
		TEXT("roasted_meat_chunk"), TEXT("roasted_chicken_leg"),
		TEXT("roasted_lamb_ribs"), TEXT("roasted_large_steak"),
		TEXT("roasted_large_lamb")
	};
	return Foods;
}

const TArray<FString>& GetShrineBoozeCandidates()
{
	static const TArray<FString> Booze = {
		TEXT("beer_1999"), TEXT("wine_baifei"), TEXT("beer_dalishi"), TEXT("liquor_chongtian")
	};
	return Booze;
}

const TArray<FString>& GetShrineWaterCandidates()
{
	static const TArray<FString> Drinks = {
		TEXT("mineral_water"), TEXT("soda_can")
	};
	return Drinks;
}

bool IsCarriedInventoryPlace(int32 Place, bool bAllowEquipped)
{
	// Place 0 = backpack, Place 5 = backpack compartment, Place 1 = equipped; strictly excludes Place 4 (home warehouse / chests)!
	return Place == 0 || Place == 5 || (bAllowEquipped && Place == 1);
}

int64 CountCarriedItem(const UColdSteelStatusModel* Model, const FString& Def, bool bAllowEquipped)
{
	if (!Model || Def.IsEmpty())
	{
		return 0;
	}
	int64 Total = 0;
	for (const FColdSteelItem& Item : Model->ProfileView().Items)
	{
		if (Item.Definition == Def && Item.Count > 0 && IsCarriedInventoryPlace(Item.Place, bAllowEquipped))
		{
			Total += Item.Count;
		}
	}
	return Total;
}

bool FindCarriedOffering(
	const UColdSteelStatusModel* Model,
	const TArray<FString>& Candidates,
	bool bAllowEquipped,
	FString& OutDef,
	int64& OutCount)
{
	OutDef.Reset();
	OutCount = 0;
	if (!Model)
	{
		return false;
	}
	for (const FString& Def : Candidates)
	{
		const int64 Cnt = CountCarriedItem(Model, Def, bAllowEquipped);
		if (Cnt > 0)
		{
			OutDef = Def;
			OutCount = Cnt;
			return true;
		}
	}
	return false;
}

bool StageCarriedOffering(FColdSteelProfile& State, const FString& Def, bool bAllowEquipped, int64 Quantity)
{
	if (Def.IsEmpty() || Quantity <= 0) return false;
	int64 Remaining = Quantity;
	for (int32 Place : { 0, 5, 1 })
	{
		if (!bAllowEquipped && Place == 1) break;
		for (int32 i = State.Items.Num() - 1; i >= 0 && Remaining > 0; --i)
		{
			FColdSteelItem& Item = State.Items[i];
			if (Item.Place == Place && Item.Definition == Def && Item.Count > 0)
			{
				const int64 Take = FMath::Min<int64>(Item.Count, Remaining);
				Item.Count -= Take;
				Remaining -= Take;
			}
		}
		if (Remaining <= 0)
		{
			break;
		}
	}
	if (Remaining > 0)
	{
		return false;
	}
	State.Items.RemoveAll([](const FColdSteelItem& Item) { return Item.Count <= 0; });
	return true;
}
}

ADungeonRandomEventNode::ADungeonRandomEventNode()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	bReplicates = true;
	SetReplicateMovement(false);
	bAlwaysRelevant = true;
	// Static nodes only change on interaction (ForceNetUpdate); wandering researchers opt into 8 Hz.
	SetNetUpdateFrequency(2.f);

	SceneRoot = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(SceneRoot);

	PropMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PropMesh"));
	PropMesh->SetupAttachment(SceneRoot);
	PropMesh->SetCollisionProfileName(TEXT("BlockAll"));
	PropMesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	PropMesh->SetCastShadow(true);
	PropMesh->bAffectDistanceFieldLighting = true;
	PropMesh->bReceivesDecals = false;
	// Planar gothic mirror glass pane (or shattered shards after Option 2) for universal event eerieMirror (client-only).
	EerieMirrorGlassMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("EerieMirrorGlassMesh"));
	EerieMirrorGlassMesh->SetupAttachment(PropMesh);
	EerieMirrorGlassMesh->SetCollisionProfileName(TEXT("NoCollision"));
	EerieMirrorGlassMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	EerieMirrorGlassMesh->SetVisibility(false, true);
	EerieMirrorGlassMesh->SetHiddenInGame(true, true);
	EerieMirrorGlassMesh->SetCastShadow(false);
	EerieMirrorGlassMesh->bAffectDistanceFieldLighting = false;
	EerieMirrorGlassMesh->SetVisibleInRayTracing(false);
	EerieMirrorGlassMesh->SetCanEverAffectNavigation(false);
	EerieMirrorGlassMesh->bReceivesDecals = false;
	EerieMirrorGlassMesh->ComponentTags.AddUnique(TEXT("Warehouse.SkipOutline"));

	// Proximity-gated ultra-low-cost ShowOnly player silhouette reflection driver (zero Tick/RT on Dedicated Server).
	EerieMirrorReflection = CreateDefaultSubobject<UEerieMirrorReflectionComponent>(TEXT("EerieMirrorReflection"));


	// Rear iron barrel hinge pivot attached directly to PropMesh so it inherits chest -90 deg Yaw & 0.84 scale automatically!
	LidHinge = CreateDefaultSubobject<USceneComponent>(TEXT("LidHinge"));
	LidHinge->SetupAttachment(PropMesh);
	LidHinge->SetRelativeLocation(MysteryChestHingeLocalPos);
	LidHinge->SetRelativeRotation(FRotator::ZeroRotator);

	// Vaulted chest lid attached to LidHinge (no Warehouse.SkipOutline tag -> outlines seamlessly with PropMesh!)
	PropLidMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PropLidMesh"));
	PropLidMesh->SetupAttachment(LidHinge);
	PropLidMesh->SetCollisionProfileName(TEXT("BlockAllDynamic"));
	PropLidMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	PropLidMesh->SetVisibility(false, true);
	PropLidMesh->SetHiddenInGame(true, true);
	PropLidMesh->SetCastShadow(true);
	PropLidMesh->bAffectDistanceFieldLighting = true;
	PropLidMesh->bReceivesDecals = false;

	// Translucent SingleLayerWater spring basin surface (excluded from green highlight outline, HWRT, Nav & collision).
	SpringWaterMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("SpringWaterMesh"));
	SpringWaterMesh->SetupAttachment(PropMesh);
	SpringWaterMesh->SetCollisionProfileName(TEXT("NoCollision"));
	SpringWaterMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SpringWaterMesh->SetVisibility(false, true);
	SpringWaterMesh->SetHiddenInGame(true, true);
	SpringWaterMesh->SetCastShadow(false);
	SpringWaterMesh->bAffectDistanceFieldLighting = false;
	SpringWaterMesh->SetVisibleInRayTracing(false);
	SpringWaterMesh->SetCanEverAffectNavigation(false);
	SpringWaterMesh->bReceivesDecals = false;
	SpringWaterMesh->ComponentTags.AddUnique(TEXT("Warehouse.SkipOutline"));

	BeaconPillarMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BeaconPillarMesh"));
	BeaconPillarMesh->SetupAttachment(SceneRoot);
	BeaconPillarMesh->SetCollisionProfileName(TEXT("NoCollision"));
	BeaconPillarMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	BeaconPillarMesh->SetCastShadow(false);
	BeaconPillarMesh->bAffectDistanceFieldLighting = false;
	BeaconPillarMesh->SetVisibleInRayTracing(false);
	BeaconPillarMesh->SetCanEverAffectNavigation(false);
	BeaconPillarMesh->bReceivesDecals = false;
	// Exclude the golden light pillar VFX from NPC-style green custom-depth focus outline!
	BeaconPillarMesh->ComponentTags.AddUnique(TEXT("Warehouse.SkipOutline"));

	// Grounded soft warm-amber beacon fill light strictly compliant with ue5-lighting-workflow:
	// k=7.0 tight attenuation, CastShadows=false, low specular, disabled completely on Dedicated Server.
	BeaconGlowLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("BeaconGlowLight"));
	BeaconGlowLight->SetupAttachment(SceneRoot);
	BeaconGlowLight->SetRelativeLocation(FVector(0.f, 0.f, 92.f));
	BeaconGlowLight->SetIntensity(DefaultBeaconGlowIntensityCd);
	BeaconGlowLight->SetIntensityUnits(ELightUnits::Candelas);
	BeaconGlowLight->SetAttenuationRadius(430.f);
	BeaconGlowLight->SetUseInverseSquaredFalloff(false);
	BeaconGlowLight->SetLightFalloffExponent(7.0f);
	BeaconGlowLight->SetLightColor(FLinearColor(0.95f, 0.68f, 0.24f, 1.f));
	BeaconGlowLight->SetSourceRadius(45.f);
	BeaconGlowLight->SetSoftSourceRadius(90.f);
	BeaconGlowLight->SpecularScale = 0.14f;
	BeaconGlowLight->SetCastShadows(false);
	BeaconGlowLight->MaxDrawDistance = 2800.f;
	BeaconGlowLight->MaxDistanceFadeRange = 650.f;

	// Moving room-wander pivot, query capsule & 0-cloth Eyeless Watcher preview mesh for 「游荡的观者 (wanderingWatcher)」
	WanderingWatcherRoot = CreateDefaultSubobject<USceneComponent>(TEXT("WanderingWatcherRoot"));
	WanderingWatcherRoot->SetupAttachment(SceneRoot);
	WanderingWatcherRoot->SetRelativeLocation(FVector::ZeroVector);

	WanderingWatcherCapsule = CreateDefaultSubobject<UCapsuleComponent>(TEXT("WanderingWatcherCapsule"));
	WanderingWatcherCapsule->SetupAttachment(WanderingWatcherRoot);
	WanderingWatcherCapsule->InitCapsuleSize(WanderingWatcherCapsuleRadiusCm, WanderingWatcherCapsuleHalfHeightCm);
	WanderingWatcherCapsule->SetRelativeLocation(FVector(0.f, 0.f, WanderingWatcherCapsuleHalfHeightCm));
	WanderingWatcherCapsule->SetCollisionObjectType(ECC_WorldDynamic);
	WanderingWatcherCapsule->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	WanderingWatcherCapsule->SetCollisionResponseToAllChannels(ECR_Ignore);
	WanderingWatcherCapsule->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	WanderingWatcherCapsule->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
	WanderingWatcherCapsule->SetCanEverAffectNavigation(false);
	WanderingWatcherCapsule->SetGenerateOverlapEvents(false);

	WanderingWatcherMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("WanderingWatcherMesh"));
	WanderingWatcherMesh->PrimaryComponentTick.bStartWithTickEnabled = false;
	WanderingWatcherMesh->SetupAttachment(WanderingWatcherRoot);
	WanderingWatcherMesh->SetRelativeLocationAndRotation(FVector::ZeroVector, FRotator(0.f, -90.f, 0.f));
	WanderingWatcherMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	WanderingWatcherMesh->SetGenerateOverlapEvents(false);
	WanderingWatcherMesh->SetReceivesDecals(false);
	WanderingWatcherMesh->bVisibleInRayTracing = false;
	WanderingWatcherMesh->bAffectDistanceFieldLighting = false;
	WanderingWatcherMesh->SetCastShadow(true);
	WanderingWatcherMesh->SetBoundsScale(1.75f);
	WanderingWatcherMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	WanderingWatcherMesh->bEnableUpdateRateOptimizations = true;
	WanderingWatcherMesh->LDMaxDrawDistance = 5800.f;
	WanderingWatcherMesh->SetVisibility(false, true);
	WanderingWatcherMesh->SetHiddenInGame(true, true);

	WanderingWatcherLanternLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("WanderingWatcherLanternLight"));
	WanderingWatcherLanternLight->SetupAttachment(WanderingWatcherMesh, TEXT("lantern_grip_r"));
	WanderingWatcherLanternLight->SetRelativeLocation(FVector(0.f, 0.f, -45.f));
	WanderingWatcherLanternLight->SetMobility(EComponentMobility::Movable);
	WanderingWatcherLanternLight->SetUseInverseSquaredFalloff(false);
	WanderingWatcherLanternLight->SetIntensityUnits(ELightUnits::Unitless);
	WanderingWatcherLanternLight->SetLightFalloffExponent(7.0f);
	WanderingWatcherLanternLight->SetCastShadows(false);
	WanderingWatcherLanternLight->SetCastVolumetricShadow(false);
	WanderingWatcherLanternLight->SetVolumetricScatteringIntensity(0.f);
	WanderingWatcherLanternLight->SetLightColor(FLinearColor(0.16f, 0.76f, 1.0f));
	WanderingWatcherLanternLight->SetIntensity(0.f);
	WanderingWatcherLanternLight->SetAttenuationRadius(240.f);
	WanderingWatcherLanternLight->SetSourceRadius(18.f);
	WanderingWatcherLanternLight->SetSoftSourceRadius(32.f);
	WanderingWatcherLanternLight->SetSpecularScale(0.22f);
	WanderingWatcherLanternLight->SetInverseExposureBlend(0.72f);
	WanderingWatcherLanternLight->MaxDrawDistance = 3400.f;
	WanderingWatcherLanternLight->MaxDistanceFadeRange = 650.f;
	WanderingWatcherLanternLight->SetVisibility(false);
}

void ADungeonRandomEventNode::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ADungeonRandomEventNode, EventId);
	DOREPLIFETIME(ADungeonRandomEventNode, RoomCode);
	DOREPLIFETIME(ADungeonRandomEventNode, EventSeed);
	DOREPLIFETIME(ADungeonRandomEventNode, EventGrade);
	DOREPLIFETIME(ADungeonRandomEventNode, bConsumedOnServer);
	DOREPLIFETIME(ADungeonRandomEventNode, bDynamiteDetonated);
	DOREPLIFETIME(ADungeonRandomEventNode, bToxicGasReleased);
	DOREPLIFETIME(ADungeonRandomEventNode, bCampfireStoked);
	DOREPLIFETIME(ADungeonRandomEventNode, bShrineBrazierLit);
	DOREPLIFETIME(ADungeonRandomEventNode, bMirrorShattered);
	DOREPLIFETIME(ADungeonRandomEventNode, WanderingWatcherStage);
	DOREPLIFETIME(ADungeonRandomEventNode, WanderingWatcherLocalOffset);
	DOREPLIFETIME(ADungeonRandomEventNode, WanderingWatcherWorldYaw);
	DOREPLIFETIME(ADungeonRandomEventNode, bWanderingWatcherWalking);
	DOREPLIFETIME(ADungeonRandomEventNode, bLocksExitGate);
	DOREPLIFETIME(ADungeonRandomEventNode, bHasRoomHazardVolume);
	DOREPLIFETIME(ADungeonRandomEventNode, RoomHazardCenter);
	DOREPLIFETIME(ADungeonRandomEventNode, RoomHazardRotation);
	DOREPLIFETIME(ADungeonRandomEventNode, RoomHazardHalfExtent);
	DOREPLIFETIME(ADungeonRandomEventNode, RoomGasEmitterPoints);
	DOREPLIFETIME(ADungeonRandomEventNode, RoomGasPuffRadiusCm);
}

void ADungeonRandomEventNode::BeginPlay()
{
	Super::BeginPlay();

	if (bDynamiteDetonated)
	{
		bBeaconSuppressed = true;
		ApplyDynamiteDetonatedVisualState();
		return;
	}

	bool bAlreadyConsumed = bConsumedOnServer;
	if (bConsumedOnServer)
	{
		bBeaconSuppressed = true;
	}
	else if (const APlayerController* LocalPC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
		LocalPC && LocalPC->IsLocalController())
	{
		if (IsCompletedFor(LocalPC))
		{
			bAlreadyConsumed = true;
			bBeaconSuppressed = true;
		}
	}

	RefreshVisualAssets();

	if (GetNetMode() == NM_DedicatedServer || bBeaconSuppressed)
	{
		SetBeaconActive(false);
	}
	if (GetNetMode() == NM_DedicatedServer && WanderingWatcherLanternLight)
	{
		WanderingWatcherLanternLight->SetIntensity(0.f);
		WanderingWatcherLanternLight->SetVisibility(false);
		WanderingWatcherLanternLight->Deactivate();
		WanderingWatcherLanternLight->SetComponentTickEnabled(false);
	}
	if (bAlreadyConsumed && IsMysteryChest())
	{
		StartChestOpenAnimation(/*bInstant=*/true);
	}
	if (bToxicGasReleased)
	{
		EnsureRoomHazardVolume();
		StartToxicGasVisuals();
		SetActorTickEnabled(true);
	}
	if (IsWanderingWatcher() && WanderingWatcherStage == 0)
	{
		if (HasAuthority())
		{
			WanderingWatcherWorldYaw = GetActorRotation().Yaw;
			SetNetUpdateFrequency(10.f);
		}
		SetActorTickEnabled(true);
	}
}

void ADungeonRandomEventNode::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	SetActorTickEnabled(false);
	ClearWanderingWatcherAppearance();
	ToxicGasExposureSeconds.Reset();
	if (IsValid(ToxicGasNiagara))
	{
		ToxicGasNiagara->DeactivateImmediate();
		ToxicGasNiagara->DestroyComponent();
		ToxicGasNiagara = nullptr;
	}
	ClearCampfireVisuals();
	ClearSpringAudio();
	if (EerieMirrorReflection)
	{
		EerieMirrorReflection->SetMirrorEnabled(false);
	}
	if (HasAuthority())
	{
		for (TWeakObjectPtr<AActor>& WeakMonster : SpawnedAmbushMonsters)
		{
			if (AActor* Monster = WeakMonster.Get(); IsValid(Monster))
			{
				Monster->Destroy();
			}
		}
		SpawnedAmbushMonsters.Reset();
	}
	Super::EndPlay(EndPlayReason);
}

void ADungeonRandomEventNode::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const bool bWanderWatcher = IsWanderingWatcher() && (WanderingWatcherStage == 0);
	if (!bAnimatingChestOpen && !bToxicGasReleased && !bWanderWatcher)
	{
		SetActorTickEnabled(false);
		return;
	}

	if (bWanderWatcher)
	{
		TickWanderingWatcherWander(FMath::Clamp(DeltaSeconds, 0.f, 0.1f));
	}

	if (bAnimatingChestOpen)
	{
		ChestOpenElapsed += FMath::Clamp(DeltaSeconds, 0.f, 0.08f);
		const float RollDeg = EvaluateWeightedChestOpenRoll(ChestOpenElapsed);
		ApplyLidRollDegrees(RollDeg);

		if (ChestOpenElapsed >= MysteryChestOpenDurationSec)
		{
			bAnimatingChestOpen = false;
			bChestOpenedVisual = true;
			ApplyLidRollDegrees(MysteryChestFinalOpenRollDeg);
		}
	}

	if (bToxicGasReleased)
	{
		const float ClampedDt = FMath::Clamp(DeltaSeconds, 0.f, 0.25f);
		ToxicGasElapsedSec += ClampedDt;
		if (GetNetMode() != NM_DedicatedServer)
		{
			UpdateToxicGasVisuals(ClampedDt);
		}
		if (HasAuthority())
		{
			UpdateToxicGasHazardAuthority(ClampedDt);
		}
	}

	if (!bAnimatingChestOpen && !bToxicGasReleased && !(IsWanderingWatcher() && WanderingWatcherStage == 0))
	{
		SetActorTickEnabled(false);
	}
}

float ADungeonRandomEventNode::EvaluateWeightedChestOpenRoll(float ElapsedSec)
{
	// Non-linear 4-phase weighted heavy iron-bound lid opening curve (WORKFLOW.md animation rhythm):
	//   0.00-0.14s : Unlatch anticipation (heavy break-loose lift 0 -> -8.5 deg)
	//   0.14-0.64s : Weighted accelerating swing up & back (-8.5 -> -112.5 deg slight overshoot)
	//   0.64-0.81s : Rear iron hinge stop rebound (-112.5 -> -103.0 deg)
	//   0.81-0.95s : Heavy settle into permanent wide-open resting pose (-103.0 -> -106.0 deg)
	const float T = FMath::Clamp(ElapsedSec, 0.f, MysteryChestOpenDurationSec);
	if (T < 0.14f)
	{
		const float u = T / 0.14f;
		return FMath::Lerp(0.f, -8.5f, u * u * (3.f - 2.f * u));
	}
	if (T < 0.64f)
	{
		const float u = (T - 0.14f) / 0.50f;
		// Punchy ease-in-out cubic with strong middle momentum
		const float Ease = (u < 0.5f)
			? (4.f * u * u * u)
			: (1.f - FMath::Pow(-2.f * u + 2.f, 3.f) * 0.5f);
		return FMath::Lerp(-8.5f, -112.5f, Ease);
	}
	if (T < 0.81f)
	{
		const float u = (T - 0.64f) / 0.17f;
		const float Ease = 0.5f * (1.f - FMath::Cos(PI * u));
		return FMath::Lerp(-112.5f, -103.0f, Ease);
	}
	const float u = (T - 0.81f) / 0.14f;
	const float Ease = 0.5f * (1.f - FMath::Cos(PI * u));
	return FMath::Lerp(-103.0f, MysteryChestFinalOpenRollDeg, Ease);
}

void ADungeonRandomEventNode::ApplyLidRollDegrees(float RollDeg)
{
	if (LidHinge)
	{
		LidHinge->SetRelativeRotation(FRotator(0.f, 0.f, RollDeg));
	}
}

void ADungeonRandomEventNode::StartChestOpenAnimation(bool bInstant)
{
	if (!IsMysteryChest() || !LidHinge)
	{
		return;
	}

	if (bInstant || GetNetMode() == NM_DedicatedServer)
	{
		bAnimatingChestOpen = false;
		bChestOpenedVisual = true;
		ChestOpenElapsed = MysteryChestOpenDurationSec;
		ApplyLidRollDegrees(MysteryChestFinalOpenRollDeg);
		SetActorTickEnabled(false);
		return;
	}

	if (bChestOpenedVisual || bAnimatingChestOpen)
	{
		return;
	}

	bAnimatingChestOpen = true;
	ChestOpenElapsed = 0.f;
	SetActorTickEnabled(true);

	if (USoundBase* OpenSound = Cast<USoundBase>(StaticLoadObject(USoundBase::StaticClass(), nullptr, ChestOpenCueAssetPath)))
	{
		UGameplayStatics::PlaySoundAtLocation(this, OpenSound, GetActorLocation() + FVector(0.f, 0.f, 65.f), 0.92f);
	}
}

void ADungeonRandomEventNode::SetChestOpenPoseInstant(bool bOpen)
{
	if (!IsMysteryChest())
	{
		return;
	}
	bAnimatingChestOpen = false;
	bChestOpenedVisual = bOpen;
	ChestOpenElapsed = bOpen ? MysteryChestOpenDurationSec : 0.f;
	ApplyLidRollDegrees(bOpen ? MysteryChestFinalOpenRollDeg : 0.f);
	SetActorTickEnabled(false);
	SetBeaconActive(!bOpen);
}

void ADungeonRandomEventNode::OnRep_EventConfig()
{
	RefreshVisualAssets();
	if (IsWanderingWatcher() && WanderingWatcherStage == 0)
	{
		SetActorTickEnabled(true);
	}
}

void ADungeonRandomEventNode::OnRep_ConsumedState()
{
	if (bDynamiteDetonated)
	{
		ApplyDynamiteDetonatedVisualState();
		return;
	}
	if (bConsumedOnServer)
	{
		SetBeaconActive(false);
		if (IsMysteryChest())
		{
			StartChestOpenAnimation(/*bInstant=*/!HasActorBegunPlay());
		}
		if (const APlayerController* LocalPC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr)
		{
			ColdSteelWorldInteraction::UpdateResidentHighlight(LocalPC, nullptr);
		}
	}
}

void ADungeonRandomEventNode::OnRep_DynamiteDetonated()
{
	if (bDynamiteDetonated)
	{
		ApplyDynamiteDetonatedVisualState();
	}
}

void ADungeonRandomEventNode::ApplyDynamiteDetonatedVisualState()
{
	bBeaconSuppressed = true;
	SetBeaconActive(false);

	if (PropMesh)
	{
		PropMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		PropMesh->SetVisibility(false, true);
		PropMesh->SetHiddenInGame(true, true);
		PropMesh->SetStaticMesh(nullptr);
		PropMesh->MarkRenderStateDirty();
	}
	if (PropLidMesh)
	{
		PropLidMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		PropLidMesh->SetVisibility(false, true);
		PropLidMesh->SetHiddenInGame(true, true);
		PropLidMesh->SetStaticMesh(nullptr);
		PropLidMesh->MarkRenderStateDirty();
	}
	if (SpringWaterMesh)
	{
		SpringWaterMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		SpringWaterMesh->SetVisibility(false, true);
		SpringWaterMesh->SetHiddenInGame(true, true);
		if (SpringWaterMesh->GetStaticMesh() && ClearwaterRain::Active(GetWorld()))
		{
			if(auto* WaterFX=GetWorld()->GetSubsystem<URiverPilotFXSubsystem>()) WaterFX->UnregisterWaterSurface(SpringWaterMesh);
			SpringWaterMesh->SetMaterial(0,nullptr);
		}
		SpringWaterMesh->SetStaticMesh(nullptr);
		SpringWaterMesh->MarkRenderStateDirty();
	}
	ClearSpringAudio();

	if (GetNetMode() != NM_DedicatedServer && GetWorld())
	{
		if (const APlayerController* LocalPC = GetWorld()->GetFirstPlayerController())
		{
			ColdSteelWorldInteraction::UpdateResidentHighlight(LocalPC, nullptr);
		}
	}
}

void ADungeonRandomEventNode::PlayDynamiteExplosionLocal(const FVector& BlastOrigin)
{
	ApplyDynamiteDetonatedVisualState();

	if (GetNetMode() == NM_DedicatedServer || bPlayedDynamiteExplosionVFX)
	{
		return;
	}
	bPlayedDynamiteExplosionVFX = true;

	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	// Reuse permanent-Cook Meteor ground-impact VFX (NS_MeteorImpactR8) without molten lava pool decal
	if (UNiagaraSystem* ImpactSys = LoadObject<UNiagaraSystem>(nullptr, MeteorSpellAssets::Impact))
	{
		if (UNiagaraComponent* FX = UNiagaraFunctionLibrary::SpawnSystemAtLocation(
			World,
			ImpactSys,
			BlastOrigin + FVector(0.f, 0.f, 6.f),
			FRotator::ZeroRotator,
			FVector::OneVector,
			/*bAutoDestroy=*/true,
			/*bAutoActivate=*/false,
			ENCPoolMethod::AutoRelease))
		{
			FX->SetVariableFloat(TEXT("User.ImpactRadius"), DynamiteBlastRadiusCm);
			FX->SetVariableFloat(TEXT("User.SurfaceHit"), 1.f);
			FX->SetVariableVec3(TEXT("User.LocalUp"),
				FX->GetComponentTransform().InverseTransformVectorNoScale(FVector::UpVector));
			if (UFluidPresentationSubsystem* Budget = World->GetSubsystem<UFluidPresentationSubsystem>())
			{
				Budget->ConfigureSmoke(FX, 14, false);
			}
			FX->Activate(true);
		}
	}

	if (UMaterialInterface* HeatMat = LoadObject<UMaterialInterface>(nullptr, MeteorSpellAssets::HeatMaterial))
	{
		FActorSpawnParameters WaveParams;
		WaveParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		if (AFireballShockwave* Wave = World->SpawnActor<AFireballShockwave>(
			BlastOrigin + FVector(0.f, 0.f, 3.f),
			FRotator::ZeroRotator,
			WaveParams))
		{
			Wave->Setup(HeatMat, DynamiteBlastRadiusCm, true);
		}
	}

	if (USoundBase* BlastSound = LoadObject<USoundBase>(nullptr, MeteorSpellAssets::LandSound))
	{
		UGameplayStatics::PlaySoundAtLocation(this, BlastSound, BlastOrigin, 0.95f, 1.04f);
	}

	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		if (APlayerController* LocalPC = It->Get(); LocalPC && LocalPC->IsLocalController())
		{
			if (APawn* LocalPawn = LocalPC->GetPawn())
			{
				if (UFPSFireMagicComponent* FireMagic = LocalPawn->FindComponentByClass<UFPSFireMagicComponent>())
				{
					FireMagic->NotifyMeteorImpact(BlastOrigin);
				}
			}
		}
	}
}

void ADungeonRandomEventNode::MulticastPlayDynamiteExplosion_Implementation(FVector_NetQuantize BlastOrigin)
{
	bDynamiteDetonated = true;
	PlayDynamiteExplosionLocal(FVector(BlastOrigin));
}

void ADungeonRandomEventNode::TriggerDynamiteDetonation()
{
	bDynamiteDetonated = true;
	bConsumedOnServer = true;
	ApplyDynamiteDetonatedVisualState();

	const FVector BlastOrigin = GetActorLocation();
	if (HasAuthority() && GetWorld() && GetWorld()->GetNetMode() != NM_Standalone)
	{
		MulticastPlayDynamiteExplosion(BlastOrigin);
		ForceNetUpdate();
	}
	else
	{
		PlayDynamiteExplosionLocal(BlastOrigin);
	}

	UE_LOG(LogTemp, Display, TEXT("[DungeonRandomEvent] DynamiteDetonated Node=%s Room=%s Origin=(%.1f,%.1f,%.1f) Radius=%.0f"),
		*EventId.ToString(), *RoomCode, BlastOrigin.X, BlastOrigin.Y, BlastOrigin.Z, DynamiteBlastRadiusCm);
}

void ADungeonRandomEventNode::ConfigureEvent(FName InEventId, const FString& InRoomCode, int32 InEventSeed, const FString& InGrade)
{
	EventId = InEventId.IsNone() ? FName(TEXT("supplyPile")) : InEventId;
	RoomCode = InRoomCode;
	EventSeed = InEventSeed;
	EventGrade = InGrade.IsEmpty() ? TEXT("D") : InGrade;
	WanderingWatcherStage = 0;
	WanderingWatcherLocalOffset = FVector::ZeroVector;
	WanderingWatcherWorldYaw = GetActorRotation().Yaw;
	bWanderingWatcherWalking = false;
	bWanderingWatcherHasTarget = false;
	WanderingWatcherPauseRemaining = 0.9f;
	bWanderingWatcherRewardAwarded = false;
	SetNetUpdateFrequency(IsWanderingWatcher() ? 10.f : 2.f);
	if (IsWanderingWatcher()) SetActorTickEnabled(true);
	RefreshVisualAssets();
}

void ADungeonRandomEventNode::SetAmbushSpawnAnchors(const TArray<FVector>& InWorldAnchors)
{
	AmbushSpawnAnchors = InWorldAnchors;
}

void ADungeonRandomEventNode::SetRoomHazardVolume(
	const FVector& InWorldCenter,
	const FRotator& InWorldRotation,
	const FVector& InHalfExtent,
	const TArray<FVector>& InInteriorAnchors)
{
	RoomHazardCenter = InWorldCenter;
	RoomHazardRotation = InWorldRotation;
	RoomHazardHalfExtent = FVector(
		FMath::Clamp(static_cast<float>(InHalfExtent.X), 300.f, 2200.f),
		FMath::Clamp(static_cast<float>(InHalfExtent.Y), 300.f, 2200.f),
		FMath::Clamp(static_cast<float>(InHalfExtent.Z), 200.f, 1100.f));

	RoomGasEmitterPoints.Reset();
	constexpr float MinPointSpacingSq = 250.f * 250.f;
	for (const FVector& Anchor : InInteriorAnchors)
	{
		bool bTooClose = false;
		for (const FVector_NetQuantize& Existing : RoomGasEmitterPoints)
		{
			if (FVector::DistSquared(FVector(Existing), Anchor) < MinPointSpacingSq)
			{
				bTooClose = true;
				break;
			}
		}
		if (!bTooClose)
		{
			RoomGasEmitterPoints.Add(Anchor);
			if (RoomGasEmitterPoints.Num() >= 10)
			{
				break;
			}
		}
	}

	if (RoomGasEmitterPoints.Num() == 0)
	{
		RoomGasEmitterPoints.Add(GetActorLocation() + FVector(0.f, 0.f, 75.f));
	}

	// Scale puff radius smoothly with actual room area (e.g. M6 ~152m2 -> ~590cm, M8 ~230m2 -> ~682cm, matching M10 720cm scale)
	const float RoomAreaM2 = FMath::Max(25.f, (2.f * RoomHazardHalfExtent.X * 2.f * RoomHazardHalfExtent.Y) / 10000.f);
	RoomGasPuffRadiusCm = FMath::Clamp(FMath::Sqrt(RoomAreaM2) * 45.f, 440.f, 700.f);
	bHasRoomHazardVolume = true;
}

void ADungeonRandomEventNode::EnsureRoomHazardVolume()
{
	if (bHasRoomHazardVolume && RoomGasEmitterPoints.Num() > 0)
	{
		return;
	}

	UWorld* World = GetWorld();
	const FVector Origin = GetActorLocation();
	const FRotator YawRot(0.f, GetActorRotation().Yaw, 0.f);
	const FVector AxisX = YawRot.RotateVector(FVector::ForwardVector);
	const FVector AxisY = YawRot.RotateVector(FVector::RightVector);

	// Auto-probe enclosing room walls, floor, and ceiling when spawned outside MineCavernDungeonGenerator!
	float PosX = 620.f, NegX = 620.f, PosY = 560.f, NegY = 560.f, PosZ = 340.f, NegZ = 80.f;
	if (World)
	{
		FCollisionQueryParams ProbeParams(SCENE_QUERY_STAT(DungeonToxicRoomProbe), false, this);
		for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
		{
			if (const APlayerController* PC = It->Get(); PC && PC->GetPawn())
			{
				ProbeParams.AddIgnoredActor(PC->GetPawn());
			}
		}

		const FVector ProbeCenter = Origin + FVector(0.f, 0.f, 120.f);
		auto ProbeDist = [&](const FVector& Dir, float MaxDist, float Margin, float DefaultDist) -> float
		{
			FHitResult Hit;
			if (World->LineTraceSingleByChannel(Hit, ProbeCenter, ProbeCenter + Dir * MaxDist, ECC_WorldStatic, ProbeParams))
			{
				return FMath::Clamp(Hit.Distance - Margin, 240.f, MaxDist);
			}
			return DefaultDist;
		};

		PosX = ProbeDist(AxisX, 1200.f, 55.f, 620.f);
		NegX = ProbeDist(-AxisX, 1200.f, 55.f, 620.f);
		PosY = ProbeDist(AxisY, 1200.f, 55.f, 560.f);
		NegY = ProbeDist(-AxisY, 1200.f, 55.f, 560.f);
		PosZ = ProbeDist(FVector::UpVector, 700.f, 35.f, 340.f);
		NegZ = ProbeDist(-FVector::UpVector, 240.f, 0.f, 120.f);
	}

	const float HalfX = FMath::Max(300.f, 0.5f * (PosX + NegX));
	const float HalfY = FMath::Max(300.f, 0.5f * (PosY + NegY));
	const float HalfZ = FMath::Max(220.f, 0.5f * (PosZ + NegZ));
	const FVector Center = Origin + AxisX * (0.5f * (PosX - NegX)) + AxisY * (0.5f * (PosY - NegY))
		+ FVector(0.f, 0.f, 120.f + 0.5f * (PosZ - NegZ));

	TArray<FVector> FallbackAnchors;
	FallbackAnchors.Add(Origin + FVector(0.f, 0.f, 80.f));
	const float OffX = HalfX * 0.58f;
	const float OffY = HalfY * 0.58f;
	for (const FVector2D& Grid : {
		FVector2D(0.f, 0.f), FVector2D(OffX, 0.f), FVector2D(-OffX, 0.f),
		FVector2D(0.f, OffY), FVector2D(0.f, -OffY),
		FVector2D(OffX, OffY), FVector2D(-OffX, -OffY), FVector2D(OffX, -OffY), FVector2D(-OffX, OffY) })
	{
		FVector Pt = Center + AxisX * Grid.X + AxisY * Grid.Y;
		Pt.Z = Origin.Z + 60.f;
		if (World)
		{
			FHitResult FloorHit;
			FCollisionQueryParams FloorQ(SCENE_QUERY_STAT(DungeonToxicFloorSnap), false, this);
			if (World->LineTraceSingleByChannel(FloorHit, Pt + FVector(0.f, 0.f, 180.f), Pt - FVector(0.f, 0.f, 260.f), ECC_WorldStatic, FloorQ))
			{
				Pt.Z = FloorHit.ImpactPoint.Z + 55.f;
			}
		}
		FallbackAnchors.Add(Pt);
	}

	SetRoomHazardVolume(Center, YawRot, FVector(HalfX, HalfY, HalfZ), FallbackAnchors);
}

void ADungeonRandomEventNode::OnRep_ToxicGasReleased()
{
	if (bToxicGasReleased)
	{
		bBeaconSuppressed = true;
		SetBeaconActive(false);
		EnsureRoomHazardVolume();
		StartToxicGasVisuals();
		SetActorTickEnabled(true);
	}
}

void ADungeonRandomEventNode::PushToxicGasOriginWindow()
{
	if (!IsValid(ToxicGasNiagara) || RoomGasEmitterPoints.Num() == 0)
	{
		return;
	}
	static const FName OriginNames[3] = {
		TEXT("User.EmitOrigin0"),
		TEXT("User.EmitOrigin1"),
		TEXT("User.EmitOrigin2")
	};
	const int32 Count = RoomGasEmitterPoints.Num();
	for (int32 Slot = 0; Slot < 3; ++Slot)
	{
		const int32 Idx = (ToxicGasOriginCursor + Slot) % Count;
		ToxicGasNiagara->SetVariablePosition(OriginNames[Slot], FVector(RoomGasEmitterPoints[Idx]));
	}
}

void ADungeonRandomEventNode::StartToxicGasVisuals()
{
	if (GetNetMode() == NM_DedicatedServer || !GetWorld())
	{
		return;
	}
	EnsureRoomHazardVolume();

	if (!IsValid(ToxicGasNiagara))
	{
		UNiagaraSystem* GasSys = LoadObject<UNiagaraSystem>(nullptr, ToxicRoomGasSystemAssetPath);
		if (!GasSys)
		{
			GasSys = LoadObject<UNiagaraSystem>(nullptr, ToxicRoomGasFallbackAssetPath);
		}
		if (!GasSys)
		{
			UE_LOG(LogTemp, Warning, TEXT("[DungeonRandomEvent] Failed loading ToxicRoomGas Niagara asset!"));
			return;
		}

		ToxicGasNiagara = NewObject<UNiagaraComponent>(this, TEXT("ToxicRoomGasFX"));
		ToxicGasNiagara->SetupAttachment(SceneRoot);
		ToxicGasNiagara->SetAsset(GasSys);
		ToxicGasNiagara->SetAutoActivate(false);
		ToxicGasNiagara->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		ToxicGasNiagara->SetCastShadow(false);
		ToxicGasNiagara->RegisterComponent();
	}

	// Set fixed bounds to cover the ENTIRE room OBB + puff overhang so smoke never frustum-culls!
	const FTransform RoomTf(RoomHazardRotation, FVector(RoomHazardCenter));
	const FVector PadExt = FVector(RoomHazardHalfExtent) + FVector(RoomGasPuffRadiusCm);
	FBox WorldGasBox(ForceInit);
	for (int32 sx = -1; sx <= 1; sx += 2)
	{
		for (int32 sy = -1; sy <= 1; sy += 2)
		{
			for (int32 sz = -1; sz <= 1; sz += 2)
			{
				WorldGasBox += RoomTf.TransformPosition(FVector(sx * PadExt.X, sy * PadExt.Y, sz * PadExt.Z));
			}
		}
	}
	const FBox LocalGasBox = WorldGasBox.TransformBy(ToxicGasNiagara->GetComponentTransform().ToInverseMatrixWithScale());
	ToxicGasNiagara->SetSystemFixedBounds(LocalGasBox);

	ToxicGasOriginCursor = 0;
	ToxicGasOriginSwapAccum = 0.f;
	ToxicGasBudgetAccum = 0.f;
	PushToxicGasOriginWindow();

	const float BaseRate = FMath::Clamp(static_cast<float>(RoomGasEmitterPoints.Num()) * 1.45f, 9.f, 15.f);
	ToxicGasNiagara->SetVariableFloat(TEXT("User.Radius"), RoomGasPuffRadiusCm);
	ToxicGasNiagara->SetVariableFloat(TEXT("User.DiffusionSpeed"), 2.0f);
	ToxicGasNiagara->SetVariableFloat(TEXT("User.SmokeHoldTime"), ToxicGasSmokeHoldSec);
	ToxicGasNiagara->SetVariableFloat(TEXT("User.SmokeLifetime"), ToxicGasSmokeLifetimeSec);
	ToxicGasNiagara->SetVariableVec3(TEXT("User.EmitDrift"), FVector(0.f, 0.f, 6.f));
	ToxicGasNiagara->SetVariableFloat(TEXT("User.EmissionRate"), BaseRate * 2.3f);

	if (!ToxicGasNiagara->IsActive())
	{
		ToxicGasNiagara->Activate(true);
	}

	if (USoundBase* GasSound = LoadObject<USoundBase>(nullptr, ToxicGasReleaseSoundAssetPath))
	{
		UGameplayStatics::PlaySoundAtLocation(this, GasSound, GetActorLocation() + FVector(0.f, 0.f, 90.f), 0.95f, 0.94f);
	}
}

void ADungeonRandomEventNode::UpdateToxicGasVisuals(float DeltaSeconds)
{
	if (!IsValid(ToxicGasNiagara) || RoomGasEmitterPoints.Num() == 0)
	{
		return;
	}

	ToxicGasOriginSwapAccum += DeltaSeconds;
	if (ToxicGasOriginSwapAccum >= ToxicGasOriginSwapIntervalSec)
	{
		ToxicGasOriginSwapAccum = 0.f;
		ToxicGasOriginCursor = (ToxicGasOriginCursor + 3) % RoomGasEmitterPoints.Num();
		PushToxicGasOriginWindow();
	}

	ToxicGasBudgetAccum += DeltaSeconds;
	if (ToxicGasBudgetAccum >= 0.35f)
	{
		ToxicGasBudgetAccum = 0.f;
		const float BaseRate = FMath::Clamp(static_cast<float>(RoomGasEmitterPoints.Num()) * 1.45f, 9.f, 15.f);
		const float SurgeMul = (ToxicGasElapsedSec < ToxicGasSurgeDurationSec) ? 2.3f : 1.0f;

		float DistScale = 1.f;
		if (UWorld* World = GetWorld())
		{
			double BestDistSq = TNumericLimits<double>::Max();
			bool bFoundLocal = false;
			for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
			{
				const APlayerController* LocalPC = It->Get();
				if (!LocalPC || !LocalPC->IsLocalController())
				{
					continue;
				}
				FVector Eye;
				FRotator Rot;
				LocalPC->GetPlayerViewPoint(Eye, Rot);
				const FTransform RoomTf(RoomHazardRotation, FVector(RoomHazardCenter));
				const FVector LocalEye = RoomTf.InverseTransformPosition(Eye);
				const FVector Clamped(
					FMath::Clamp(LocalEye.X, -RoomHazardHalfExtent.X, RoomHazardHalfExtent.X),
					FMath::Clamp(LocalEye.Y, -RoomHazardHalfExtent.Y, RoomHazardHalfExtent.Y),
					FMath::Clamp(LocalEye.Z, -RoomHazardHalfExtent.Z, RoomHazardHalfExtent.Z));
				BestDistSq = FMath::Min(BestDistSq, FVector::DistSquared(LocalEye, Clamped));
				bFoundLocal = true;
			}
			if (bFoundLocal)
			{
				const double Dist = FMath::Sqrt(BestDistSq);
				// 100% inside & near room (<20m), smoothly fades to 0% past 42m to save distant GPU fill
				DistScale = 1.f - FMath::SmoothStep(2000.f, 4200.f, static_cast<float>(Dist));
			}
		}

		ToxicGasNiagara->SetVariableFloat(TEXT("User.EmissionRate"), BaseRate * SurgeMul * DistScale);
	}
}

bool ADungeonRandomEventNode::IsPointInsideToxicGasRoom(const FVector& WorldPoint, const AActor* IgnoreActor) const
{
	if (!bHasRoomHazardVolume)
	{
		return false;
	}

	// 1) Exact oriented room interior bounding box check (exiting doorways leaves immediately!)
	const FTransform RoomTf(RoomHazardRotation, FVector(RoomHazardCenter));
	const FVector LocalPt = RoomTf.InverseTransformPosition(WorldPoint);
	if (FMath::Abs(LocalPt.X) > RoomHazardHalfExtent.X
		|| FMath::Abs(LocalPt.Y) > RoomHazardHalfExtent.Y
		|| FMath::Abs(LocalPt.Z) > RoomHazardHalfExtent.Z)
	{
		return false;
	}

	// 2) Walkable cavity proximity + line-of-sight wall occlusion (prevents L-shaped outer corner or wall bleed!)
	if (RoomGasEmitterPoints.Num() == 0)
	{
		return true;
	}

	UWorld* World = GetWorld();
	const float MaxHorizReachSq = FMath::Square(FMath::Max(RoomGasPuffRadiusCm * 1.25f, 560.f));
	constexpr float MaxVertReachCm = 360.f;

	FCollisionQueryParams LosParams(SCENE_QUERY_STAT(DungeonToxicRoomLOS), false, this);
	if (IgnoreActor)
	{
		LosParams.AddIgnoredActor(IgnoreActor);
	}

	for (const FVector_NetQuantize& EmitterQ : RoomGasEmitterPoints)
	{
		const FVector EmitterPos(EmitterQ);
		if (FMath::Abs(WorldPoint.Z - EmitterPos.Z) > MaxVertReachCm)
		{
			continue;
		}
		if (FVector::DistSquared2D(WorldPoint, EmitterPos) > MaxHorizReachSq)
		{
			continue;
		}
		if (!World)
		{
			return true;
		}
		FHitResult WallHit;
		const FVector GasEye = EmitterPos + FVector(0.f, 0.f, 55.f);
		if (!World->LineTraceSingleByChannel(WallHit, GasEye, WorldPoint, ECC_WorldStatic, LosParams))
		{
			return true;
		}
	}

	return false;
}

void ADungeonRandomEventNode::UpdateToxicGasHazardAuthority(float DeltaSeconds)
{
	UWorld* World = GetWorld();
	if (!World || !HasAuthority())
	{
		return;
	}

	TSet<TWeakObjectPtr<APawn>> InsidePawns;
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		APlayerController* PC = It->Get();
		APawn* Pawn = PC ? PC->GetPawn() : nullptr;
		if (!IsValid(Pawn))
		{
			continue;
		}
		UFPSCombatHealthComponent* Health = Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
		if (!Health || Health->IsDead() || Health->IsInvulnerable())
		{
			continue;
		}

		const FVector CheckPt = Pawn->GetActorLocation() + FVector(0.f, 0.f, 55.f);
		if (!IsPointInsideToxicGasRoom(CheckPt, Pawn))
		{
			continue;
		}

		const TWeakObjectPtr<APawn> Key(Pawn);
		InsidePawns.Add(Key);
		float& DwellSec = ToxicGasExposureSeconds.FindOrAdd(Key);
		DwellSec += DeltaSeconds;

		while (DwellSec >= ToxicGasPoisonStackIntervalSec && !Health->IsDead())
		{
			DwellSec -= ToxicGasPoisonStackIntervalSec;
			UMaggotPoisonComponent* Poison = Pawn->FindComponentByClass<UMaggotPoisonComponent>();
			if (!Poison)
			{
				Poison = NewObject<UMaggotPoisonComponent>(Pawn);
				Pawn->AddInstanceComponent(Poison);
				Poison->RegisterComponent();
			}
			// Shared official player poison path: stack badge, 1 dmg/stack/s, 5s decay, antidote/immunity compatible!
			Poison->AddStack(this);
		}
	}

	for (auto It = ToxicGasExposureSeconds.CreateIterator(); It; ++It)
	{
		if (!It.Key().IsValid() || !InsidePawns.Contains(It.Key()))
		{
			It.RemoveCurrent();
		}
	}
}

void ADungeonRandomEventNode::TriggerToxicGasRelease()
{
	EnsureRoomHazardVolume();
	bToxicGasReleased = true;
	bConsumedOnServer = true;
	bBeaconSuppressed = true;
	SetBeaconActive(false);

	ToxicGasElapsedSec = 0.f;
	ToxicGasExposureSeconds.Reset();
	StartToxicGasVisuals();
	SetActorTickEnabled(true);

	if (HasAuthority())
	{
		ForceNetUpdate();
	}

	UE_LOG(LogTemp, Display,
		TEXT("[DungeonRandomEvent] ToxicGasReleased Room=%s Center=(%.0f,%.0f,%.0f) Half=(%.0f,%.0f,%.0f) Origins=%d PuffRadius=%.0f"),
		*RoomCode,
		RoomHazardCenter.X, RoomHazardCenter.Y, RoomHazardCenter.Z,
		RoomHazardHalfExtent.X, RoomHazardHalfExtent.Y, RoomHazardHalfExtent.Z,
		RoomGasEmitterPoints.Num(), RoomGasPuffRadiusCm);
}

void ADungeonRandomEventNode::PrewarmToxicGasVisualsForQA(float SimSeconds)
{
	if (GetNetMode() == NM_DedicatedServer || !bToxicGasReleased)
	{
		return;
	}
#if WITH_EDITOR
	if (UWorld* World = GetWorld(); World && IsRunningCommandlet() && !World->FXSystem && World->Scene)
	{
		World->FXSystem = FFXSystemInterface::Create(World->GetFeatureLevel(), World->Scene);
	}
#endif
	if (!IsValid(ToxicGasNiagara))
	{
		StartToxicGasVisuals();
	}
	if (!IsValid(ToxicGasNiagara))
	{
		return;
	}

	ToxicGasNiagara->SetForceSolo(true);
	if (UNiagaraSystem* Sys = ToxicGasNiagara->GetAsset())
	{
		Sys->WaitForCompilationComplete(true, false);
	}
	ToxicGasNiagara->SetVariableFloat(TEXT("User.Radius"), RoomGasPuffRadiusCm);
	ToxicGasNiagara->SetVariableFloat(TEXT("User.DiffusionSpeed"), 2.0f);
	ToxicGasNiagara->SetVariableFloat(TEXT("User.SmokeHoldTime"), ToxicGasSmokeHoldSec);
	ToxicGasNiagara->SetVariableFloat(TEXT("User.SmokeLifetime"), ToxicGasSmokeLifetimeSec);
	ToxicGasNiagara->SetVariableVec3(TEXT("User.EmitDrift"), FVector(0.f, 0.f, 6.f));
	PushToxicGasOriginWindow();
	ToxicGasNiagara->Activate(true);

	constexpr float StepSec = 0.25f;
	const int32 Steps = FMath::Clamp(FMath::RoundToInt(SimSeconds / StepSec), 1, 32);
	const float BaseRate = FMath::Clamp(static_cast<float>(RoomGasEmitterPoints.Num()) * 1.45f, 9.f, 15.f);
	for (int32 s = 0; s < Steps; ++s)
	{
		ToxicGasOriginCursor = (s * 3) % FMath::Max(1, RoomGasEmitterPoints.Num());
		PushToxicGasOriginWindow();
		ToxicGasNiagara->SetVariableFloat(TEXT("User.EmissionRate"), (s < 7) ? (BaseRate * 2.2f) : BaseRate);
		ToxicGasNiagara->AdvanceSimulationByTime(StepSec, 0.05f);
	}
	ToxicGasNiagara->TickComponent(0.016f, LEVELTICK_All, nullptr);
	ToxicGasNiagara->MarkRenderDynamicDataDirty();
	ToxicGasNiagara->MarkRenderStateDirty();
	UE_LOG(LogTemp, Display, TEXT("[QA-TOXICGAS-PREWARM] Active=%d Solo=%d Origins=%d PuffRadius=%.0f"),
		ToxicGasNiagara->IsActive() ? 1 : 0,
		ToxicGasNiagara->GetForceSolo() ? 1 : 0,
		RoomGasEmitterPoints.Num(),
		RoomGasPuffRadiusCm);
}

void ADungeonRandomEventNode::OnRep_CampfireStoked()
{
	RefreshCampfireVisuals();
}

void ADungeonRandomEventNode::OnRep_ShrineBrazierLit()
{
	RefreshCampfireVisuals();
}

void ADungeonRandomEventNode::ClearCampfireVisuals()
{
	if (IsValid(CampfireNiagara))
	{
		CampfireNiagara->DeactivateImmediate();
		CampfireNiagara->DestroyComponent();
		CampfireNiagara = nullptr;
	}
	for (UStaticMeshComponent* Vol : CampfireFlameVolumes)
	{
		if (IsValid(Vol))
		{
			Vol->DestroyComponent();
		}
	}
	CampfireFlameVolumes.Reset();
	if (IsValid(CampfireHearthLight))
	{
		CampfireHearthLight->DestroyComponent();
		CampfireHearthLight = nullptr;
	}
}

void ADungeonRandomEventNode::RefreshCampfireVisuals()
{
	const bool bRationFire = IsMinersRationCache();
	const bool bShrineFire = IsMineSpiritShrine() && bShrineBrazierLit;
	if (GetNetMode() == NM_DedicatedServer || (!bRationFire && !bShrineFire) || bDynamiteDetonated)
	{
		ClearCampfireVisuals();
		return;
	}

	// Layered 3D raymarched volumetric live fire (SM_HearthFlameVolume) seated inside either the ration campfire ring
	// or the mineSpiritShrine iron brazier bowl once a carried wooden torch is offered (zero new .uassets!).
	struct FFlameVolumeSlot
	{
		FVector LocalPos;
		FVector IdleScale;
		FVector StokedScale;
		float PhaseOffset;
		FVector2D GentleLean;
	};
	static const FFlameVolumeSlot RationSlots[3] = {
		{ FVector(39.6f, -4.3f, 19.0f), FVector(1.55f, 1.55f, 1.45f), FVector(2.10f, 2.10f, 1.98f), 1.73f,  FVector2D(0.04f, -0.02f) },
		{ FVector(46.0f,  5.0f, 17.5f), FVector(1.05f, 1.05f, 0.96f), FVector(1.45f, 1.45f, 1.32f), 7.13f,  FVector2D(-0.05f, 0.04f) },
		{ FVector(33.5f,-12.0f, 17.5f), FVector(0.98f, 0.98f, 0.90f), FVector(1.36f, 1.36f, 1.24f), 12.47f, FVector2D(0.03f,  0.05f) },
	};
	static const FFlameVolumeSlot ShrineSlots[2] = {
		{ MineSpiritShrineFlameLocalPos,                                 FVector(0.74f, 0.74f, 0.82f), FVector(0.74f, 0.74f, 0.82f), 2.91f,  FVector2D(0.02f, -0.02f) },
		{ MineSpiritShrineFlameLocalPos + FVector(1.8f, 2.4f, -0.6f),    FVector(0.48f, 0.48f, 0.56f), FVector(0.48f, 0.48f, 0.56f), 9.43f,  FVector2D(-0.03f, 0.03f) },
	};
	const FFlameVolumeSlot* ActiveSlots = bRationFire ? RationSlots : ShrineSlots;
	const int32 DesiredVolCount = bRationFire ? 3 : 2;
	const FVector ActiveFlamePos = bRationFire ? MinersRationCacheFlameLocalPos : MineSpiritShrineFlameLocalPos;
	const FVector ActiveLightPos = bRationFire ? MinersRationCacheHearthLightLocalPos : MineSpiritShrineHearthLightLocalPos;

	if (CampfireFlameVolumes.Num() != DesiredVolCount)
	{
		for (UStaticMeshComponent* OldVol : CampfireFlameVolumes)
		{
			if (IsValid(OldVol))
			{
				OldVol->DestroyComponent();
			}
		}
		CampfireFlameVolumes.Reset();
		if (UStaticMesh* VolMesh = Cast<UStaticMesh>(StaticLoadObject(UStaticMesh::StaticClass(), nullptr, HearthFlameVolumeMeshAssetPath)))
		{
			for (int32 i = 0; i < DesiredVolCount; ++i)
			{
				UStaticMeshComponent* Vol = NewObject<UStaticMeshComponent>(this, *FString::Printf(TEXT("RationCacheFlameVol_%d"), i), RF_Transient);
				Vol->SetupAttachment(SceneRoot);
				Vol->SetMobility(EComponentMobility::Movable);
				Vol->SetStaticMesh(VolMesh);
				Vol->SetRelativeLocation(ActiveSlots[i].LocalPos);
				Vol->SetRelativeScale3D(bCampfireStoked ? ActiveSlots[i].StokedScale : ActiveSlots[i].IdleScale);
				Vol->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				Vol->SetGenerateOverlapEvents(false);
				Vol->SetCastShadow(false);
				Vol->bAffectDistanceFieldLighting = false;
				Vol->SetReceivesDecals(false);
				Vol->SetVisibleInRayTracing(false);
				Vol->SetCanEverAffectNavigation(false);
				Vol->ComponentTags.AddUnique(TEXT("Warehouse.SkipOutline"));
				Vol->SetCustomPrimitiveDataFloat(0, ActiveSlots[i].PhaseOffset);
				Vol->SetCustomPrimitiveDataVector2(1, ActiveSlots[i].GentleLean);
				Vol->RegisterComponent();
				CampfireFlameVolumes.Add(Vol);
			}
		}
	}
	else
	{
		for (int32 i = 0; i < DesiredVolCount; ++i)
		{
			if (UStaticMeshComponent* Vol = CampfireFlameVolumes[i]; IsValid(Vol))
			{
				Vol->SetRelativeLocation(ActiveSlots[i].LocalPos);
				Vol->SetRelativeScale3D(bCampfireStoked ? ActiveSlots[i].StokedScale : ActiveSlots[i].IdleScale);
				Vol->SetVisibility(true);
				Vol->MarkRenderStateDirty();
			}
		}
	}

	if (!IsValid(CampfireNiagara))
	{
		if (UNiagaraSystem* FlameSys = Cast<UNiagaraSystem>(StaticLoadObject(UNiagaraSystem::StaticClass(), nullptr, ApprovedCampfireFlameAssetPath)))
		{
			CampfireNiagara = NewObject<UNiagaraComponent>(this, TEXT("RationCacheCampfireVFX"), RF_Transient);
			CampfireNiagara->SetupAttachment(SceneRoot);
			CampfireNiagara->SetMobility(EComponentMobility::Movable);
			CampfireNiagara->SetRelativeLocation(ActiveFlamePos);
			CampfireNiagara->SetAutoActivate(false);
			CampfireNiagara->SetAutoDestroy(false);
			CampfireNiagara->SetAsset(FlameSys);
			CampfireNiagara->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			CampfireNiagara->SetCanEverAffectNavigation(false);
			CampfireNiagara->SetCastShadow(false);
			CampfireNiagara->bAffectDistanceFieldLighting = false;
			CampfireNiagara->SetVisibleInRayTracing(false);
			CampfireNiagara->ComponentTags.AddUnique(TEXT("Warehouse.SkipOutline"));
			CampfireNiagara->RegisterComponent();
		}
	}
	if (IsValid(CampfireNiagara))
	{
		CampfireNiagara->SetRelativeLocation(ActiveFlamePos);
		const FVector FlameScale = bRationFire
			? (bCampfireStoked ? FVector(0.84f, 0.84f, 0.76f) : FVector(0.62f, 0.62f, 0.56f))
			: FVector(0.36f, 0.36f, 0.34f);
		CampfireNiagara->SetRelativeScale3D(FlameScale);
		if (!CampfireNiagara->IsActive())
		{
			CampfireNiagara->Activate(true);
		}
	}

	const bool bNewLight = !IsValid(CampfireHearthLight);
	if (bNewLight)
	{
		CampfireHearthLight = NewObject<UPointLightComponent>(this, TEXT("RationCacheHearthLight"), RF_Transient);
		CampfireHearthLight->SetupAttachment(SceneRoot);
		CampfireHearthLight->SetMobility(EComponentMobility::Movable);
		CampfireHearthLight->SetRelativeLocation(ActiveLightPos);
		CampfireHearthLight->SetLightColor(FLinearColor(1.0f, 0.58f, 0.24f, 1.0f));
		CampfireHearthLight->SetCastShadows(false);
		CampfireHearthLight->SetCastVolumetricShadow(false);
		CampfireHearthLight->SetUseInverseSquaredFalloff(false);
		CampfireHearthLight->SetIntensityUnits(ELightUnits::Unitless);
		CampfireHearthLight->SetLightFalloffExponent(8.0f);
		CampfireHearthLight->SetInverseExposureBlend(0.76f);
		CampfireHearthLight->SetAttenuationRadius(bRationFire ? 620.f : 540.f);
		CampfireHearthLight->SetSourceRadius(18.f);
		CampfireHearthLight->SetSoftSourceRadius(34.f);
		CampfireHearthLight->SetSpecularScale(0.14f);
		CampfireHearthLight->SetVolumetricScatteringIntensity(0.f);
		CampfireHearthLight->SetMaxDrawDistance(3600.f);
		CampfireHearthLight->SetMaxDistanceFadeRange(750.f);
		CampfireHearthLight->RegisterComponent();
		UVillageInteriorLighting::RegisterHearthLight(CampfireHearthLight, 0.095f, 1.75f);
	}
	if (IsValid(CampfireHearthLight))
	{
		CampfireHearthLight->SetRelativeLocation(ActiveLightPos);
		CampfireHearthLight->SetIntensity(bRationFire ? (bCampfireStoked ? 3.25f : 2.35f) : 2.45f);
		CampfireHearthLight->SetAttenuationRadius(bRationFire ? (bCampfireStoked ? 720.f : 620.f) : 540.f);
		CampfireHearthLight->MarkRenderStateDirty();
	}
}

void ADungeonRandomEventNode::PrewarmCampfireVisualsForQA(float SimSeconds, bool bStoked)
{
	if (GetNetMode() == NM_DedicatedServer || !IsMinersRationCache())
	{
		return;
	}
	bCampfireStoked = bStoked;
#if WITH_EDITOR
	if (UWorld* World = GetWorld(); World && IsRunningCommandlet() && !World->FXSystem && World->Scene)
	{
		World->FXSystem = FFXSystemInterface::Create(World->GetFeatureLevel(), World->Scene);
	}
#endif
	RefreshCampfireVisuals();
	if (!IsValid(CampfireNiagara))
	{
		return;
	}
	CampfireNiagara->SetForceSolo(true);
	if (UNiagaraSystem* Sys = CampfireNiagara->GetAsset())
	{
		Sys->WaitForCompilationComplete(true, false);
	}
	CampfireNiagara->Activate(true);
	constexpr float StepSec = 0.12f;
	const int32 Steps = FMath::Clamp(FMath::RoundToInt(SimSeconds / StepSec), 1, 30);
	for (int32 s = 0; s < Steps; ++s)
	{
		CampfireNiagara->AdvanceSimulationByTime(StepSec, 0.03f);
	}
	CampfireNiagara->TickComponent(0.016f, LEVELTICK_All, nullptr);
	CampfireNiagara->MarkRenderDynamicDataDirty();
	CampfireNiagara->MarkRenderStateDirty();
	UE_LOG(LogTemp, Display, TEXT("[QA-CAMPFIRE-PREWARM] Active=%d Solo=%d Stoked=%d"),
		CampfireNiagara->IsActive() ? 1 : 0,
		CampfireNiagara->GetForceSolo() ? 1 : 0,
		bCampfireStoked ? 1 : 0);
}

void ADungeonRandomEventNode::PrewarmShrineBrazierForQA(float SimSeconds, bool bLit)
{
	if (GetNetMode() == NM_DedicatedServer || !IsMineSpiritShrine())
	{
		return;
	}
	bShrineBrazierLit = bLit;
#if WITH_EDITOR
	if (UWorld* World = GetWorld(); World && IsRunningCommandlet() && !World->FXSystem && World->Scene)
	{
		World->FXSystem = FFXSystemInterface::Create(World->GetFeatureLevel(), World->Scene);
	}
#endif
	RefreshCampfireVisuals();
	if (!bLit || !IsValid(CampfireNiagara))
	{
		return;
	}
	CampfireNiagara->SetForceSolo(true);
	if (UNiagaraSystem* Sys = CampfireNiagara->GetAsset())
	{
		Sys->WaitForCompilationComplete(true, false);
	}
	CampfireNiagara->Activate(true);
	constexpr float StepSec = 0.12f;
	const int32 Steps = FMath::Clamp(FMath::RoundToInt(SimSeconds / StepSec), 1, 30);
	for (int32 s = 0; s < Steps; ++s)
	{
		CampfireNiagara->AdvanceSimulationByTime(StepSec, 0.03f);
	}
	CampfireNiagara->TickComponent(0.016f, LEVELTICK_All, nullptr);
	CampfireNiagara->MarkRenderDynamicDataDirty();
	CampfireNiagara->MarkRenderStateDirty();
	UE_LOG(LogTemp, Display, TEXT("[QA-SHRINE-BRAZIER-PREWARM] Active=%d Lit=%d Vols=%d"),
		CampfireNiagara->IsActive() ? 1 : 0,
		bShrineBrazierLit ? 1 : 0,
		CampfireFlameVolumes.Num());
}

bool ADungeonRandomEventNode::IsHighRiskCrimsonEvent() const
{
	return IsDemonStatue() || IsForemanLedger() || IsDynamiteMagazine() || IsToxicGasVent() || IsWanderingWatcher();
}

void ADungeonRandomEventNode::OnRep_MirrorShattered()
{
	RefreshEerieMirrorVisuals(/*bJustShattered=*/bMirrorShattered && HasActorBegunPlay());
}

void ADungeonRandomEventNode::OnRep_WanderingWatcherState()
{
	RefreshWanderingWatcherVisuals();
	if (IsWanderingWatcher() && WanderingWatcherStage == 0)
	{
		SetActorTickEnabled(true);
	}
}

void ADungeonRandomEventNode::ClearWanderingWatcherAppearance()
{
	if (WanderingWatcherLanternLight)
	{
		WanderingWatcherLanternLight->SetIntensity(0.f);
		WanderingWatcherLanternLight->SetVisibility(false);
	}
	if (!bWanderingWatcherAppearanceApplied && (!WanderingWatcherMesh || !WanderingWatcherMesh->GetSkeletalMeshAsset()))
	{
		return;
	}
	if (WanderingWatcherMesh)
	{
		WanderingWatcherMesh->Stop();
		WanderingWatcherMesh->SetSkeletalMeshAsset(nullptr);
		WanderingWatcherMesh->SetVisibility(false, true);
		WanderingWatcherMesh->SetHiddenInGame(true, true);
		WanderingWatcherMesh->SetComponentTickEnabled(false);
		WanderingWatcherMesh->MarkRenderStateDirty();
	}
	bWanderingWatcherAppearanceApplied = false;
	bWanderingWatcherAnimPlayingWalk = false;
}

FVector ADungeonRandomEventNode::GetWanderingWatcherWorldLocation() const
{
	if (WanderingWatcherRoot)
	{
		return WanderingWatcherRoot->GetComponentLocation();
	}
	return GetActorLocation() + GetActorTransform().TransformVectorNoScale(FVector(WanderingWatcherLocalOffset));
}

void ADungeonRandomEventNode::RefreshWanderingWatcherVisuals()
{
	const UWorld* World = GetWorld();
	const UGameInstance* GI = World ? World->GetGameInstance() : nullptr;
	const bool bDedicated = (GetNetMode() == NM_DedicatedServer)
		|| IsRunningDedicatedServer()
		|| (GI && GI->IsDedicatedServerInstance());

	const bool bIsWatcher = IsWanderingWatcher() && !bDynamiteDetonated;
	const bool bVisiblePreview = bIsWatcher && (WanderingWatcherStage == 0) && !bConsumedOnServer;

	if (WanderingWatcherCapsule)
	{
		WanderingWatcherCapsule->SetCollisionEnabled(bVisiblePreview ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
	}

	if (!bVisiblePreview)
	{
		ClearWanderingWatcherAppearance();
		if (bIsWatcher)
		{
			bBeaconSuppressed = true;
			SetBeaconActive(false);
		}
		return;
	}

	if (WanderingWatcherRoot && (!bWanderingWatcherAppearanceApplied || HasAuthority()))
	{
		WanderingWatcherRoot->SetRelativeLocation(FVector(WanderingWatcherLocalOffset));
		WanderingWatcherRoot->SetWorldRotation(FRotator(0.f, WanderingWatcherWorldYaw, 0.f));
	}

	if (bDedicated || !WanderingWatcherMesh)
	{
		return;
	}

	if (!bWanderingWatcherAppearanceApplied)
	{
		ClearWanderingWatcherAppearance();
		USkeletalMesh* PreviewSK = LoadObject<USkeletalMesh>(nullptr, WanderingWatcherPreviewMeshPath);
		if (!PreviewSK)
		{
			return;
		}
		WanderingWatcherMesh->SetSkeletalMeshAsset(PreviewSK);
		WanderingWatcherMesh->SetRelativeLocationAndRotation(FVector::ZeroVector, FRotator(0.f, -90.f, 0.f));
		WanderingWatcherMesh->SetVisibility(true, false);
		WanderingWatcherMesh->SetHiddenInGame(false, false);
		WanderingWatcherMesh->SetComponentTickEnabled(true);
		WanderingWatcherMesh->SetAnimationMode(EAnimationMode::AnimationSingleNode);
		WanderingWatcherMesh->MarkRenderStateDirty();

		if (WanderingWatcherLanternLight)
		{
			WanderingWatcherLanternLight->AttachToComponent(
				WanderingWatcherMesh, FAttachmentTransformRules::SnapToTargetNotIncludingScale, TEXT("lantern_grip_r"));
			WanderingWatcherLanternLight->SetRelativeLocation(FVector(0.f, 0.f, -45.f));
			WanderingWatcherLanternLight->SetIntensity(0.80f);
			WanderingWatcherLanternLight->SetVisibility(true);
		}

		bWanderingWatcherAppearanceApplied = true;
		bWanderingWatcherAnimPlayingWalk = !bWanderingWatcherWalking;
	}

	const bool bWantWalk = (WanderingWatcherStage == 0) && bWanderingWatcherWalking;
	if (bWanderingWatcherAnimPlayingWalk != bWantWalk || !WanderingWatcherMesh->IsPlaying())
	{
		bWanderingWatcherAnimPlayingWalk = bWantWalk;
		UAnimSequence* Clip = bWantWalk
			? LoadObject<UAnimSequence>(nullptr, WanderingWatcherWalkAnimPath)
			: LoadObject<UAnimSequence>(nullptr, WanderingWatcherIdleAnimPath);
		if (!Clip)
		{
			Clip = LoadObject<UAnimSequence>(nullptr, WanderingWatcherIdleAnimPath);
		}
		if (Clip)
		{
			WanderingWatcherMesh->SetAnimationMode(EAnimationMode::AnimationSingleNode);
			WanderingWatcherMesh->PlayAnimation(Clip, true);
			WanderingWatcherMesh->SetPlayRate(bWantWalk ? 0.78f : 0.90f);
		}
	}
}

void ADungeonRandomEventNode::PickNextWanderingWatcherWaypointAuthority()
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World)
	{
		return;
	}
	const FTransform RootTf = GetActorTransform();
	const FVector CurWorld = RootTf.TransformPosition(FVector(WanderingWatcherLocalOffset));
	const FVector OriginWorld = GetActorLocation();

	float MaxRadius = WanderingWatcherWanderRadiusMaxCm;
	if (bHasRoomHazardVolume)
	{
		MaxRadius = FMath::Clamp(
			FMath::Min(RoomHazardHalfExtent.X, RoomHazardHalfExtent.Y) - 170.f,
			WanderingWatcherWanderRadiusMinCm + 30.f,
			380.f);
	}

	FCollisionQueryParams QP(SCENE_QUERY_STAT(WanderingWatcherWanderProbe), false, this);
	for (int32 Try = 0; Try < 14; ++Try)
	{
		const float Ang = FMath::FRandRange(0.f, 2.f * PI);
		const float Dist = FMath::FRandRange(WanderingWatcherWanderRadiusMinCm, MaxRadius);
		const FVector CandXY = OriginWorld + FVector(FMath::Cos(Ang) * Dist, FMath::Sin(Ang) * Dist, 0.f);
		if (FVector::Dist2D(CandXY, CurWorld) < 120.f)
		{
			continue;
		}
		FHitResult FloorHit;
		if (!World->LineTraceSingleByChannel(FloorHit, CandXY + FVector(0.f, 0.f, 160.f), CandXY - FVector(0.f, 0.f, 200.f), ECC_WorldStatic, QP)
			|| FloorHit.ImpactNormal.Z < 0.72f
			|| FMath::Abs(FloorHit.ImpactPoint.Z - OriginWorld.Z) > 65.f)
		{
			continue;
		}
		const FVector CandWorld = FloorHit.ImpactPoint;
		FHitResult SweepHit;
		const FVector StartCap = CurWorld + FVector(0.f, 0.f, WanderingWatcherCapsuleHalfHeightCm + 8.f);
		const FVector EndCap = CandWorld + FVector(0.f, 0.f, WanderingWatcherCapsuleHalfHeightCm + 8.f);
		if (World->SweepSingleByChannel(
			SweepHit,
			StartCap,
			EndCap,
			FQuat::Identity,
			ECC_WorldStatic,
			FCollisionShape::MakeCapsule(WanderingWatcherCapsuleRadiusCm + 16.f, WanderingWatcherCapsuleHalfHeightCm - 18.f),
			QP))
		{
			continue;
		}
		WanderingWatcherTargetOffset = RootTf.InverseTransformPosition(CandWorld);
		bWanderingWatcherHasTarget = true;
		return;
	}
	WanderingWatcherTargetOffset = FVector::ZeroVector;
	bWanderingWatcherHasTarget = true;
}

void ADungeonRandomEventNode::RefreshEerieGlowDeadTreeVisuals()
{
	// HedgeMaze Gold Event #7 「诡异的幽光枯树」 trunk ghost-light. The hollow interior emissive itself lives in
	// M_HM_EGT_HollowTree (vertex color R x breathing pulse, zero CPU); here we only add the cyan cavity spill light
	// and the additive wisp motes (WPO drift in-material, no Tick). Client-only, lazily allocated for this event alone.
	const bool bShow = IsEerieGlowDeadTree() && !bDynamiteDetonated && PropMesh != nullptr
		&& GetNetMode() != NM_DedicatedServer;
	if (!bShow)
	{
		if (EgtWispMotesMesh)
		{
			EgtWispMotesMesh->SetVisibility(false);
			EgtWispMotesMesh->SetHiddenInGame(true);
		}
		if (EgtCavityGlowLight)
		{
			EgtCavityGlowLight->SetIntensity(0.f);
			EgtCavityGlowLight->SetVisibility(false);
			EgtCavityGlowLight->SetHiddenInGame(true);
		}
		for (UStaticMeshComponent* Part : EgtHangingParts)
		{
			if (Part)
			{
				Part->SetVisibility(false);
				Part->SetHiddenInGame(true);
			}
		}
		return;
	}

	if (!EgtWispMotesMesh)
	{
		EgtWispMotesMesh = NewObject<UStaticMeshComponent>(this, TEXT("EgtWispMotes"));
		EgtWispMotesMesh->SetupAttachment(PropMesh);
		EgtWispMotesMesh->SetMobility(EComponentMobility::Movable);
		EgtWispMotesMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		EgtWispMotesMesh->SetGenerateOverlapEvents(false);
		EgtWispMotesMesh->SetCanEverAffectNavigation(false);
		EgtWispMotesMesh->SetCastShadow(false);
		EgtWispMotesMesh->SetVisibleInRayTracing(false);
		EgtWispMotesMesh->bAffectDistanceFieldLighting = false;
		EgtWispMotesMesh->SetReceivesDecals(false);
		EgtWispMotesMesh->SetCullDistance(3600.f);
		EgtWispMotesMesh->ComponentTags.AddUnique(TEXT("Warehouse.SkipOutline"));
		EgtWispMotesMesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, EgtWispMotesMeshPath));
		EgtWispMotesMesh->RegisterComponent();
	}
	EgtWispMotesMesh->SetRelativeLocationAndRotation(FVector::ZeroVector, FRotator::ZeroRotator);
	EgtWispMotesMesh->SetVisibility(true);
	EgtWispMotesMesh->SetHiddenInGame(false);

	if (!EgtCavityGlowLight)
	{
		EgtCavityGlowLight = NewObject<UPointLightComponent>(this, TEXT("EgtCavityGlowLight"));
		EgtCavityGlowLight->SetupAttachment(PropMesh);
		EgtCavityGlowLight->SetMobility(EComponentMobility::Movable);
		EgtCavityGlowLight->SetUseInverseSquaredFalloff(false);
		EgtCavityGlowLight->SetIntensityUnits(ELightUnits::Unitless);
		EgtCavityGlowLight->SetLightFalloffExponent(7.0f);
		EgtCavityGlowLight->SetCastShadows(false);
		EgtCavityGlowLight->SetCastVolumetricShadow(false);
		EgtCavityGlowLight->SetVolumetricScatteringIntensity(0.f);
		EgtCavityGlowLight->SetLightColor(EgtCavityGlowColor);
		EgtCavityGlowLight->SetAttenuationRadius(EgtCavityGlowRadiusCm);
		EgtCavityGlowLight->SetSourceRadius(24.f);
		EgtCavityGlowLight->SetSoftSourceRadius(60.f);
		EgtCavityGlowLight->SpecularScale = 0.18f;
		EgtCavityGlowLight->SetInverseExposureBlend(0.72f);
		EgtCavityGlowLight->MaxDrawDistance = 2800.f;
		EgtCavityGlowLight->MaxDistanceFadeRange = 600.f;
		EgtCavityGlowLight->RegisterComponent();
	}
	EgtCavityGlowLight->SetRelativeLocation(EgtCavityGlowRelLoc);
	EgtCavityGlowLight->SetIntensity(EgtCavityGlowIntensity);
	EgtCavityGlowLight->SetVisibility(true);
	EgtCavityGlowLight->SetHiddenInGame(false);
	EgtCavityGlowLight->MarkRenderStateDirty();

	// V2: iron chains & bells hang as separate client-only parts driven by a damped-pendulum sway (wind / rain / storm / pawn brush).
	if (EgtHangingParts.IsEmpty())
	{
		if (!EgtHangingSway)
		{
			EgtHangingSway = NewObject<UDungeonHangingSwayComponent>(this, TEXT("EgtHangingSway"));
			EgtHangingSway->RegisterComponent();
		}
		int32 PartIndex = 0;
		for (const FEgtHangingPartSpec& Spec : EgtHangingPartSpecs)
		{
			UStaticMesh* PartMesh = LoadObject<UStaticMesh>(nullptr, Spec.MeshPath);
			if (!PartMesh)
			{
				continue;
			}
			UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(this, *FString::Printf(TEXT("EgtHangingPart%d"), PartIndex++));
			Part->SetupAttachment(PropMesh);
			Part->SetMobility(EComponentMobility::Movable);
			Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Part->SetGenerateOverlapEvents(false);
			Part->SetCanEverAffectNavigation(false);
			Part->SetCastShadow(false);                    // swaying props never invalidate VSM pages
			Part->SetVisibleInRayTracing(false);
			Part->bAffectDistanceFieldLighting = false;
			Part->SetReceivesDecals(false);
			Part->SetCullDistance(4200.f);
			Part->SetStaticMesh(PartMesh);
			Part->SetRelativeLocationAndRotation(Spec.PivotRelLoc, FRotator::ZeroRotator);
			Part->RegisterComponent();
			EgtHangingParts.Add(Part);
			EgtHangingSway->AddHangingPart(Part, Spec.LengthCm, Spec.MaxTiltDeg, Spec.RadiusCm);
		}
	}
	for (UStaticMeshComponent* Part : EgtHangingParts)
	{
		if (Part)
		{
			Part->SetVisibility(true);
			Part->SetHiddenInGame(false);
		}
	}
}

void ADungeonRandomEventNode::RefreshGhostRoseVisuals()
{
	// HedgeMaze Gold Event #8 「幽灵蔷薇」 bloom ghost-light. Petal emissive lives in M_HM_GRS_GhostRoseTree (vertex color R x
	// breathing pulse, zero CPU); here we add 2 shadowless cyan bloom lights + additive petal motes (WPO drift, no Tick).
	// Client-only, lazily allocated for this event alone.
	const bool bShow = IsGhostRose() && !bDynamiteDetonated && PropMesh != nullptr
		&& GetNetMode() != NM_DedicatedServer;

	// Soil mound exists on every net mode (walkable collision must match on server & clients).
	const bool bSoil = IsGhostRose() && !bDynamiteDetonated && PropMesh != nullptr;
	if (bSoil && !GrsSoilMoundMesh)
	{
		if (UStaticMesh* SoilMesh = LoadObject<UStaticMesh>(nullptr, GrsSoilMoundMeshPath))
		{
			GrsSoilMoundMesh = NewObject<UStaticMeshComponent>(this, TEXT("GrsSoilMound"));
			GrsSoilMoundMesh->SetupAttachment(PropMesh);
			GrsSoilMoundMesh->SetMobility(EComponentMobility::Movable);
			GrsSoilMoundMesh->SetStaticMesh(SoilMesh);
			GrsSoilMoundMesh->SetRelativeLocationAndRotation(FVector::ZeroVector, FRotator::ZeroRotator);
			GrsSoilMoundMesh->SetCollisionProfileName(TEXT("BlockAll"));
			GrsSoilMoundMesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
			GrsSoilMoundMesh->SetCanEverAffectNavigation(true);
			GrsSoilMoundMesh->SetGenerateOverlapEvents(false);
			GrsSoilMoundMesh->SetCastShadow(true);
			GrsSoilMoundMesh->ComponentTags.AddUnique(TEXT("Warehouse.SkipOutline"));
			GrsSoilMoundMesh->RegisterComponent();
		}
	}
	if (GrsSoilMoundMesh)
	{
		GrsSoilMoundMesh->SetVisibility(bSoil);
		GrsSoilMoundMesh->SetHiddenInGame(!bSoil);
		GrsSoilMoundMesh->SetCollisionEnabled(bSoil ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
	}
	UPointLightComponent* Lights[2] = { GrsBloomLightUpper, GrsBloomLightLower };
	if (!bShow)
	{
		if (GrsPetalMotesMesh)
		{
			GrsPetalMotesMesh->SetVisibility(false);
			GrsPetalMotesMesh->SetHiddenInGame(true);
		}
		for (UPointLightComponent* L : Lights)
		{
			if (L)
			{
				L->SetIntensity(0.f);
				L->SetVisibility(false);
				L->SetHiddenInGame(true);
			}
		}
		return;
	}

	if (!GrsPetalMotesMesh)
	{
		GrsPetalMotesMesh = NewObject<UStaticMeshComponent>(this, TEXT("GrsPetalMotes"));
		GrsPetalMotesMesh->SetupAttachment(PropMesh);
		GrsPetalMotesMesh->SetMobility(EComponentMobility::Movable);
		GrsPetalMotesMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		GrsPetalMotesMesh->SetGenerateOverlapEvents(false);
		GrsPetalMotesMesh->SetCanEverAffectNavigation(false);
		GrsPetalMotesMesh->SetCastShadow(false);
		GrsPetalMotesMesh->SetVisibleInRayTracing(false);
		GrsPetalMotesMesh->bAffectDistanceFieldLighting = false;
		GrsPetalMotesMesh->SetReceivesDecals(false);
		GrsPetalMotesMesh->SetCullDistance(3600.f);
		GrsPetalMotesMesh->ComponentTags.AddUnique(TEXT("Warehouse.SkipOutline"));
		GrsPetalMotesMesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, GrsPetalMotesMeshPath));
		GrsPetalMotesMesh->RegisterComponent();
	}
	GrsPetalMotesMesh->SetRelativeLocationAndRotation(FVector::ZeroVector, FRotator::ZeroRotator);
	GrsPetalMotesMesh->SetVisibility(true);
	GrsPetalMotesMesh->SetHiddenInGame(false);

	auto EnsureBloomLight = [this](TObjectPtr<UPointLightComponent>& Light, const TCHAR* Name, const FVector& RelLoc)
	{
		if (!Light)
		{
			Light = NewObject<UPointLightComponent>(this, Name);
			Light->SetupAttachment(PropMesh);
			Light->SetMobility(EComponentMobility::Movable);
			Light->SetUseInverseSquaredFalloff(false);
			Light->SetIntensityUnits(ELightUnits::Unitless);
			Light->SetLightFalloffExponent(7.0f);
			Light->SetCastShadows(false);
			Light->SetCastVolumetricShadow(false);
			Light->SetVolumetricScatteringIntensity(0.f);
			Light->SetLightColor(EgtCavityGlowColor);
			Light->SetAttenuationRadius(GrsBloomLightRadiusCm);
			Light->SetSourceRadius(18.f);
			Light->SetSoftSourceRadius(44.f);
			Light->SpecularScale = 0.16f;
			Light->SetInverseExposureBlend(0.72f);
			Light->MaxDrawDistance = 2600.f;
			Light->MaxDistanceFadeRange = 600.f;
			Light->RegisterComponent();
		}
		Light->SetRelativeLocation(RelLoc);
		Light->SetIntensity(GrsBloomLightIntensity);
		Light->SetVisibility(true);
		Light->SetHiddenInGame(false);
		Light->MarkRenderStateDirty();
	};
	EnsureBloomLight(GrsBloomLightUpper, TEXT("GrsBloomLightUpper"), GrsBloomLightUpperRelLoc);
	EnsureBloomLight(GrsBloomLightLower, TEXT("GrsBloomLightLower"), GrsBloomLightLowerRelLoc);
}

void ADungeonRandomEventNode::TickWanderingWatcherWander(float DeltaSeconds)
{
	if (!IsWanderingWatcher() || WanderingWatcherStage != 0)
	{
		return;
	}

	if (HasAuthority())
	{
		UWorld* World = GetWorld();
		const FTransform RootTf = GetActorTransform();
		FVector CurLocal = FVector(WanderingWatcherLocalOffset);
		const FVector CurWorld = RootTf.TransformPosition(CurLocal);

		APawn* NearPlayer = nullptr;
		float BestDistSq = FMath::Square(290.f);
		if (World)
		{
			for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
			{
				if (APlayerController* PC = It->Get())
				{
					if (APawn* P = PC->GetPawn(); IsValid(P))
					{
						const float DSq = FVector::DistSquared2D(P->GetActorLocation(), CurWorld);
						if (DSq < BestDistSq && FMath::Abs(P->GetActorLocation().Z - CurWorld.Z) < 280.f)
						{
							if (const auto* Vitals = P->FindComponentByClass<UFPSCombatHealthComponent>(); Vitals && Vitals->IsDead()) continue;
							BestDistSq = DSq;
							NearPlayer = P;
						}
					}
				}
			}
		}

		bool bWantWalk = false;
		if (NearPlayer)
		{
			const FVector ToP = (NearPlayer->GetActorLocation() - CurWorld).GetSafeNormal2D();
			if (!ToP.IsNearlyZero())
			{
				const float TargetYaw = ToP.Rotation().Yaw;
				WanderingWatcherWorldYaw = FMath::RInterpTo(FRotator(0.f, WanderingWatcherWorldYaw, 0.f), FRotator(0.f, TargetYaw, 0.f), DeltaSeconds, 2.8f).Yaw;
			}
			WanderingWatcherPauseRemaining = FMath::Max(WanderingWatcherPauseRemaining, 0.85f);
		}
		else if (WanderingWatcherPauseRemaining > 0.f)
		{
			WanderingWatcherPauseRemaining -= DeltaSeconds;
			if (WanderingWatcherPauseRemaining <= 0.f)
			{
				PickNextWanderingWatcherWaypointAuthority();
			}
		}
		else
		{
			if (!bWanderingWatcherHasTarget)
			{
				PickNextWanderingWatcherWaypointAuthority();
			}
			const FVector Delta = WanderingWatcherTargetOffset - CurLocal;
			const float Dist2D = Delta.Size2D();
			if (Dist2D <= 18.f)
			{
				bWanderingWatcherHasTarget = false;
				WanderingWatcherPauseRemaining = FMath::FRandRange(1.6f, 3.2f);
			}
			else
			{
				bWantWalk = true;
				const FVector StepLocal = Delta.GetSafeNormal() * FMath::Min(Dist2D, WanderingWatcherWanderSpeedCms * DeltaSeconds);
				CurLocal += StepLocal;
				if (World)
				{
					const FVector NextW = RootTf.TransformPosition(CurLocal);
					FHitResult FH;
					FCollisionQueryParams QP(SCENE_QUERY_STAT(WanderingWatcherFloor), false, this);
					if (World->LineTraceSingleByChannel(FH, NextW + FVector(0.f, 0.f, 100.f), NextW - FVector(0.f, 0.f, 140.f), ECC_WorldStatic, QP)
						&& FH.ImpactNormal.Z >= 0.70f)
					{
						CurLocal = RootTf.InverseTransformPosition(FH.ImpactPoint);
					}
				}
				WanderingWatcherLocalOffset = CurLocal;
				const FVector MoveWorldDir = RootTf.TransformVectorNoScale(Delta).GetSafeNormal2D();
				if (!MoveWorldDir.IsNearlyZero())
				{
					const float TargetYaw = MoveWorldDir.Rotation().Yaw;
					WanderingWatcherWorldYaw = FMath::RInterpTo(FRotator(0.f, WanderingWatcherWorldYaw, 0.f), FRotator(0.f, TargetYaw, 0.f), DeltaSeconds, 3.4f).Yaw;
				}
			}
		}

		if (bWanderingWatcherWalking != bWantWalk)
		{
			bWanderingWatcherWalking = bWantWalk;
			ForceNetUpdate();
		}
	}

	if (WanderingWatcherRoot)
	{
		const FVector CurRel = WanderingWatcherRoot->GetRelativeLocation();
		const FVector TargetRel = FVector(WanderingWatcherLocalOffset);
		const FVector NextRel = HasAuthority() ? TargetRel : FMath::VInterpTo(CurRel, TargetRel, DeltaSeconds, 10.f);
		WanderingWatcherRoot->SetRelativeLocation(NextRel);

		const FRotator CurRot = WanderingWatcherRoot->GetComponentRotation();
		const FRotator NextRot = HasAuthority()
			? FRotator(0.f, WanderingWatcherWorldYaw, 0.f)
			: FMath::RInterpTo(CurRot, FRotator(0.f, WanderingWatcherWorldYaw, 0.f), DeltaSeconds, 10.f);
		WanderingWatcherRoot->SetWorldRotation(NextRot);

		if (BeaconGlowLight && !bBeaconSuppressed && !bConsumedOnServer)
		{
			BeaconGlowLight->SetRelativeLocation(NextRel + FVector(0.f, 0.f, 155.f));
		}
		if (BeaconPillarMesh && !bBeaconSuppressed && !bConsumedOnServer)
		{
			BeaconPillarMesh->SetRelativeLocation(NextRel);
		}
	}

	if (GetNetMode() != NM_DedicatedServer && !IsRunningDedicatedServer())
	{
		const bool bWantWalkNow = (WanderingWatcherStage == 0) && bWanderingWatcherWalking;
		if (!bWanderingWatcherAppearanceApplied || bWanderingWatcherAnimPlayingWalk != bWantWalkNow
			|| (WanderingWatcherMesh && !WanderingWatcherMesh->IsPlaying()))
		{
			RefreshWanderingWatcherVisuals();
		}
	}
}

AChainWatcherMonster* ADungeonRandomEventNode::SpawnWanderingWatcherCombatant(
	APawn* PlayerPawn, bool bFrenzied, bool bAmbushDebuffed, APlayerController* TriggerPC)
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World || !IsValid(PlayerPawn))
	{
		return nullptr;
	}

	const FVector LiveFloorPos = GetWanderingWatcherWorldLocation();
	const FVector ToPlayer = (PlayerPawn->GetActorLocation() - LiveFloorPos).GetSafeNormal2D();
	const FRotator FacePlayer(0.f, ToPlayer.IsNearlyZero() ? WanderingWatcherWorldYaw : ToPlayer.Rotation().Yaw, 0.f);
	const FVector SpawnLoc = LiveFloorPos + FVector(0.f, 0.f, 147.2f);

	FActorSpawnParameters SP;
	SP.OverrideLevel = GetLevel();
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;

	AChainWatcherMonster* Watcher = bFrenzied
		? World->SpawnActor<AChainWatcherMonster>(AChainWatcherMonster::StaticClass(), SpawnLoc, FacePlayer, SP)
		: static_cast<AChainWatcherMonster*>(World->SpawnActor<AEyelessWatcherMonster>(AEyelessWatcherMonster::StaticClass(), SpawnLoc, FacePlayer, SP));
	if (!Watcher)
	{
		UE_LOG(LogTemp, Error, TEXT("[DungeonRandomEvent] Failed to spawn WanderingWatcher combatant (frenzied=%d) in room=%s"),
			bFrenzied ? 1 : 0, *RoomCode);
		return nullptr;
	}

	if (bFrenzied)
	{
		Watcher->ApplyFrenziedModifier();
		Watcher->Tags.AddUnique(TEXT("DungeonEvent.FrenziedLanternWatcher"));
	}
	else
	{
		if (bAmbushDebuffed)
		{
			Watcher->ApplyAmbushDebuff();
		}
		Watcher->Tags.AddUnique(TEXT("DungeonEvent.EyelessWatcher"));
	}
	Watcher->Tags.AddUnique(TEXT("DungeonEvent.AmbushMonster"));
	Watcher->Tags.AddUnique(TEXT("DungeonEvent.WanderingWatcherCombat"));

	if (!Watcher->GetController())
	{
		Watcher->SpawnDefaultController();
	}
	if (AMonsterAIController* AI = Cast<AMonsterAIController>(Watcher->GetController()))
	{
		AI->SetEncounterTarget(PlayerPawn);
		AI->UpdateKnowledge();
	}

	TWeakObjectPtr<APlayerController> TriggerPCWeak(TriggerPC);
	Watcher->OnDefeated.AddWeakLambda(this, [this, bFrenzied, TriggerPCWeak](AChainWatcherMonster* Defeated, AController* Killer)
	{
		HandleWanderingWatcherDefeated(Defeated, Killer, bFrenzied, TriggerPCWeak.Get());
	});

	SpawnedAmbushMonsters.Add(Watcher);
	if (DungeonSpawnAudio::IsDungeonWorld(World))
	{
		DungeonSpawnAudio::BroadcastMonsterSpawn(World, SpawnLoc);
	}

	UE_LOG(LogTemp, Display, TEXT("[DungeonRandomEvent] WanderingWatcher transformed -> %s in room=%s HP=%.0f/%.0f PhysATK=%.1f Crit+%.0f%% pos=(%.0f,%.0f,%.0f)"),
		*Watcher->DisplayName.ToString(), *RoomCode, Watcher->Health, Watcher->MaxHealth,
		Watcher->PhysicalAttack, Watcher->CritChanceBonusPct, SpawnLoc.X, SpawnLoc.Y, SpawnLoc.Z);
	return Watcher;
}

void ADungeonRandomEventNode::HandleWanderingWatcherDefeated(
	AChainWatcherMonster* DefeatedWatcher, AController* Killer, bool bAwardModBlueprint, APlayerController* TriggerPC)
{
	if (!HasAuthority())
	{
		return;
	}
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	if (!RoomCode.IsEmpty())
	{
		for (TActorIterator<AHedgeMazeDungeonGenerator> It(World); It; ++It)
		{
			if (AHedgeMazeDungeonGenerator* Gen = *It; IsValid(Gen))
			{
				Gen->UnlockRoomAfterEncounter(FName(*RoomCode));
			}
		}
	}

	if (!bAwardModBlueprint || bWanderingWatcherRewardAwarded)
	{
		return;
	}
	bWanderingWatcherRewardAwarded = true;

	const FVector DropAnchor = IsValid(DefeatedWatcher) ? DefeatedWatcher->GetActorLocation() : GetWanderingWatcherWorldLocation();
	FVector FloorDropPos = DropAnchor;
	{
		FHitResult FH;
		FCollisionQueryParams QP(SCENE_QUERY_STAT(WanderingWatcherRewardFloor), false, DefeatedWatcher);
		if (World->LineTraceSingleByChannel(FH, DropAnchor + FVector(0.f, 0.f, 120.f), DropAnchor - FVector(0.f, 0.f, 420.f), ECC_WorldStatic, QP))
		{
			FloorDropPos = FH.ImpactPoint + FVector(0.f, 0.f, 4.f);
		}
	}

	TArray<APlayerController*> Recipients;
	auto AddRecipient = [&Recipients](APlayerController* CandPC)
	{
		if (IsValid(CandPC) && IsValid(CandPC->GetPawn()))
		{
			Recipients.AddUnique(CandPC);
		}
	};
	AddRecipient(TriggerPC);
	if (APlayerController* KillerPC = Cast<APlayerController>(Killer))
	{
		AddRecipient(KillerPC);
	}
	const bool bStreamedDungeon = UDungeonRoomSubsystem::Supports(World);
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		if (APlayerController* PC = It->Get())
		{
			if (APawn* P = PC->GetPawn(); IsValid(P))
			{
				if (bStreamedDungeon && !UDungeonRoomSubsystem::IsDungeonPawn(P))
				{
					continue;
				}
				if (FVector::DistSquared2D(P->GetActorLocation(), DropAnchor) <= FMath::Square(2800.f))
				{
					AddRecipient(PC);
				}
			}
		}
	}

	int32 RecipientIdx = 0;
	for (APlayerController* RecipientPC : Recipients)
	{
		APawn* P = RecipientPC->GetPawn();
		UColdSteelStatusModel* Model = ColdSteelAuthority::ForPawn(P);
		AColdSteelPlayerState* Guest = RecipientPC->IsLocalController() ? nullptr : RecipientPC->GetPlayerState<AColdSteelPlayerState>();
		if (!IsValid(Model))
		{
			continue;
		}

		const uint32 RewardSeed = HashCombine(
			static_cast<uint32>(EventSeed ^ 0x4652454Eu),
			HashCombine(GetTypeHash(BuildPlayerCompletionKey(RecipientPC)), static_cast<uint32>(RecipientIdx++ * 4099 + 17)));
		FRandomStream RewardRng(static_cast<int32>(RewardSeed));

		FString PlanName;
#if __has_include("../Items/ModificationPlans.h")
		const FString PlanId = ModificationPlans::RollRandomAnyPlan(Model, RewardRng, &PlanName);
#else
		TArray<FString> AllPlans;
		for (const TPair<FString, FString>& Def : Model->ItemDefinitions())
		{
			if (Def.Key.StartsWith(TEXT("mod_plan_"), ESearchCase::CaseSensitive))
			{
				AllPlans.Add(Def.Key);
			}
		}
		AllPlans.Sort();
		FString PlanId;
		if (!AllPlans.IsEmpty())
		{
			const FColdSteelProfile& Prof = Model->ProfileView();
			TSet<FString> Learned(Prof.DesignFolioEntries);
			TSet<FString> Owned;
			for (const FColdSteelItem& ItItem : Prof.Items)
			{
				if (ItItem.Count > 0 && ItItem.Definition.StartsWith(TEXT("mod_plan_"), ESearchCase::CaseSensitive))
				{
					Owned.Add(ItItem.Definition);
				}
			}
			TArray<FString> UnlearnedUnowned;
			TArray<FString> Unlearned;
			for (const FString& Cand : AllPlans)
			{
				if (!Learned.Contains(Cand))
				{
					Unlearned.Add(Cand);
					if (!Owned.Contains(Cand)) UnlearnedUnowned.Add(Cand);
				}
			}
			const TArray<FString>& Pool = !UnlearnedUnowned.IsEmpty() ? UnlearnedUnowned : (!Unlearned.IsEmpty() ? Unlearned : AllPlans);
			PlanId = Pool[RewardRng.RandRange(0, Pool.Num() - 1)];
			PlanName = PlanId;
		}
#endif
		if (PlanId.IsEmpty())
		{
			continue;
		}

		bool bGranted = false;
		const bool bCanCommit = (Model->RuntimePawn() == P)
			&& !Model->IsCampfireInventoryPending()
			&& !Model->IsStagingNetworkContainer()
			&& !Model->HasUnconfirmedTransactionSave()
			&& (!Guest || (Guest->GetShadowModel() == Model && Model->IsNetShadowProfile() && !Guest->CampfireGuestSlot().IsEmpty()));
		if (bCanCommit)
		{
			Model->SyncRuntime();
			FColdSteelProfile State = Model->Snapshot();
			TArray<TPair<FString, int64>> RewardLoot;
			RewardLoot.Add({ PlanId, 1 });
			if (Model->CommitDungeonEvent(MoveTemp(State), NAME_None, RewardLoot, FloorDropPos, Guest))
			{
				if (Guest)
				{
					Guest->NotifyWarehouseUpgradeCommitted();
				}
				bGranted = true;
			}
		}

		if (!bGranted)
		{
			UGameInstance* GI = World->GetGameInstance();
			if (UColdSteelStatusModel* HostModel = GI ? GI->GetSubsystem<UColdSteelStatusModel>() : nullptr)
			{
				FColdSteelItem Drop = HostModel->CreateItem(PlanId, 1);
				Drop.Place = 2;
				Drop.Cell = -1;
				Drop.BackpackCell = -1;
				Drop.Container.Reset();
				Drop.HarvestWorldId.Invalidate();
				Drop.Map = (World->GetNetMode() == NM_Standalone)
					? UGameplayStatics::GetCurrentLevelName(World, true)
					: UDungeonRoomSubsystem::LogicalMap(P);
				Drop.Position = FloorDropPos;
				Drop.WorldRotation = FRotator(0.f, FMath::FRandRange(0.f, 360.f), 0.f);
				if (World->GetNetMode() == NM_Standalone)
				{
					HostModel->SyncRuntime();
					FColdSteelProfile ProfileState = HostModel->Snapshot();
					ProfileState.Items.Add(Drop);
					if (HostModel->CommitState(MoveTemp(ProfileState)))
					{
						FActorSpawnParameters PickupSP;
						PickupSP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
						if (AColdSteelPickup* Pickup = World->SpawnActor<AColdSteelPickup>(Drop.Position, Drop.WorldRotation, PickupSP))
						{
							Pickup->InitializeItem(Drop);
						}
						bGranted = true;
					}
				}
				else if (UColdSteelSharedInventorySubsystem* Shared = World->GetSubsystem<UColdSteelSharedInventorySubsystem>())
				{
					bGranted = Shared->AddWorldDrops({ Drop });
				}
			}
		}

		if (bGranted)
		{
			RecipientPC->ClientMessage(FString::Printf(TEXT("击败发狂的提灯观者 — 获得随机改造设计图：%s ×1"), *PlanName));
			UE_LOG(LogTemp, Display, TEXT("[DungeonRandomEvent] Frenzied LanternWatcher defeated -> awarded %s (%s) to %s"),
				*PlanId, *PlanName, *GetNameSafe(RecipientPC));
		}
	}
}


void ADungeonRandomEventNode::RefreshEerieMirrorVisuals(bool bJustShattered)
{
	const UWorld* World = GetWorld();
	const UGameInstance* GI = World ? World->GetGameInstance() : nullptr;
	const bool bDedicated = (GetNetMode() == NM_DedicatedServer)
		|| IsRunningDedicatedServer()
		|| (GI && GI->IsDedicatedServerInstance());

	if (!EerieMirrorGlassMesh)
	{
		return;
	}

	if (bDedicated || !IsEerieMirror())
	{
		if (EerieMirrorReflection)
		{
			EerieMirrorReflection->SetMirrorEnabled(false);
		}
		EerieMirrorGlassMesh->SetStaticMesh(nullptr);
		EerieMirrorGlassMesh->SetVisibility(false, true);
		EerieMirrorGlassMesh->SetHiddenInGame(true, true);
		EerieMirrorGlassMesh->MarkRenderStateDirty();
		return;
	}

	const TCHAR* GlassPath = bMirrorShattered ? EerieMirrorGlassShatteredMeshAssetPath : EerieMirrorGlassMeshAssetPath;
	if (UStaticMesh* LoadedGlass = Cast<UStaticMesh>(StaticLoadObject(UStaticMesh::StaticClass(), nullptr, GlassPath)))
	{
		if (EerieMirrorGlassMesh->GetStaticMesh() != LoadedGlass)
		{
			EerieMirrorGlassMesh->EmptyOverrideMaterials();
			EerieMirrorGlassMesh->SetStaticMesh(LoadedGlass);
		}
		EerieMirrorGlassMesh->SetRelativeLocation(FVector::ZeroVector);
		EerieMirrorGlassMesh->SetRelativeRotation(FRotator::ZeroRotator);
		EerieMirrorGlassMesh->SetRelativeScale3D(FVector::OneVector);
		EerieMirrorGlassMesh->SetVisibility(true, true);
		EerieMirrorGlassMesh->SetHiddenInGame(false, true);
		EerieMirrorGlassMesh->MarkRenderStateDirty();
	}

	if (EerieMirrorReflection)
	{
		if (bMirrorShattered)
		{
			EerieMirrorReflection->SetMirrorEnabled(false);
		}
		else
		{
			EerieMirrorReflection->ConfigureMirrorGlass(
				EerieMirrorGlassMesh,
				EerieMirrorGlassLocalCenter,
				EerieMirrorGlassLocalNormal,
				EerieMirrorGlassWidthCm,
				EerieMirrorGlassHeightCm);
			EerieMirrorReflection->SetMirrorEnabled(true);
		}
	}

	if (bJustShattered && World && !World->IsPreviewWorld())
	{
		if (UNiagaraSystem* ShatterVfx = Cast<UNiagaraSystem>(StaticLoadObject(UNiagaraSystem::StaticClass(), nullptr, EerieMirrorShatterVfxAssetPath)))
		{
			const FVector BurstPos = EerieMirrorGlassMesh->GetComponentTransform().TransformPosition(EerieMirrorGlassLocalCenter);
			UNiagaraFunctionLibrary::SpawnSystemAtLocation(
				GetWorld(),
				ShatterVfx,
				BurstPos,
				GetActorRotation(),
				FVector(1.35f),
				true,
				true,
				ENCPoolMethod::AutoRelease);
		}
	}
}

void ADungeonRandomEventNode::ClearSpringAudio()
{
	if (IsValid(SpringAudioComp))
	{
		SpringAudioComp->Stop();
		SpringAudioComp->DestroyComponent();
	}
	SpringAudioComp = nullptr;
}

void ADungeonRandomEventNode::RefreshSpringVisualsAndAudio()
{
	const UWorld* World = GetWorld();
	const UGameInstance* GI = World ? World->GetGameInstance() : nullptr;
	const bool bDedicated = (GetNetMode() == NM_DedicatedServer)
		|| IsRunningDedicatedServer()
		|| (GI && GI->IsDedicatedServerInstance());
	const bool bShowSpring = IsKarstMineralSpring() && !bDedicated && !bDynamiteDetonated;

	if (SpringWaterMesh)
	{
		if (bShowSpring)
		{
			if (UStaticMesh* LoadedWater = Cast<UStaticMesh>(StaticLoadObject(UStaticMesh::StaticClass(), nullptr, KarstMineralSpringWaterMeshAssetPath)))
			{
				const bool bRainKit=ClearwaterRain::Active(GetWorld());
				auto* WaterFX=bRainKit ? GetWorld()->GetSubsystem<URiverPilotFXSubsystem>() : nullptr;
				if (WaterFX && SpringWaterMesh->GetStaticMesh()!=LoadedWater)
				{
					WaterFX->UnregisterWaterSurface(SpringWaterMesh);
					SpringWaterMesh->SetMaterial(0,nullptr);
				}
				SpringWaterMesh->SetStaticMesh(LoadedWater);
				if (WaterFX) WaterFX->RegisterWaterSurface(SpringWaterMesh);
				SpringWaterMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				SpringWaterMesh->SetCastShadow(false);
				SpringWaterMesh->SetVisibility(true, true);
				SpringWaterMesh->SetHiddenInGame(false, true);
				SpringWaterMesh->MarkRenderStateDirty();
			}
		}
		else
		{
			if (SpringWaterMesh->GetStaticMesh() && ClearwaterRain::Active(GetWorld()))
			{
				if(auto* WaterFX=GetWorld()->GetSubsystem<URiverPilotFXSubsystem>()) WaterFX->UnregisterWaterSurface(SpringWaterMesh);
				SpringWaterMesh->SetMaterial(0,nullptr);
			}
			SpringWaterMesh->SetStaticMesh(nullptr);
			SpringWaterMesh->SetVisibility(false, true);
			SpringWaterMesh->SetHiddenInGame(true, true);
			SpringWaterMesh->MarkRenderStateDirty();
		}
	}

	const bool bPlayDripAudio = bShowSpring && World && World->IsGameWorld();
	if (!bPlayDripAudio)
	{
		ClearSpringAudio();
		return;
	}

	if (!IsValid(SpringAudioComp))
	{
		if (USoundBase* DripCue = Cast<USoundBase>(StaticLoadObject(USoundBase::StaticClass(), nullptr, KarstMineralSpringDripAudioAssetPath)))
		{
			SpringAudioComp = NewObject<UAudioComponent>(this, TEXT("KarstSpringDripAudio"), RF_Transient);
			SpringAudioComp->SetupAttachment(SceneRoot);
			SpringAudioComp->SetRelativeLocation(KarstSpringAudioLocalPos);
			SpringAudioComp->SetSound(DripCue);
			SpringAudioComp->VolumeMultiplier = 0.42f;
			SpringAudioComp->bAllowSpatialization = true;
			SpringAudioComp->bOverrideAttenuation = true;
			SpringAudioComp->AttenuationOverrides.bAttenuate = true;
			SpringAudioComp->AttenuationOverrides.bSpatialize = true;
			SpringAudioComp->AttenuationOverrides.AttenuationShape = EAttenuationShape::Sphere;
			SpringAudioComp->AttenuationOverrides.AttenuationShapeExtents = FVector(110.f, 0.f, 0.f);
			SpringAudioComp->AttenuationOverrides.FalloffDistance = 640.f;
			SpringAudioComp->bIsUISound = false;
			SpringAudioComp->bAutoDestroy = false;
			SpringAudioComp->SetAutoActivate(false);
			SpringAudioComp->RegisterComponent();
			const float StartOffset = FMath::Fmod(static_cast<float>(FMath::Abs(EventSeed % 17)) * 0.9f, 12.f);
			SpringAudioComp->Play(StartOffset);
		}
	}
}

void ADungeonRandomEventNode::RefreshVisualAssets()
{
	if (bDynamiteDetonated)
	{
		ApplyDynamiteDetonatedVisualState();
		return;
	}

	const bool bChest = IsMysteryChest();
	const bool bGoddess = IsGoddessStatue();
	const bool bDemon = IsDemonStatue();
	const bool bCart = IsAbandonedOreCart();
	const bool bLedger = IsForemanLedger();
	const bool bCrystal = IsExposedCrystalVein();
	const bool bDynamite = IsDynamiteMagazine();
	const bool bToxicGas = IsToxicGasVent();
	const bool bRationCache = IsMinersRationCache();
	const bool bCanaryCage = IsCanaryCage();
	const bool bSpiritShrine = IsMineSpiritShrine();
	const bool bKarstSpring = IsKarstMineralSpring();
	const bool bLanternCode = IsLanternCode();
	const bool bEerieMirror = IsEerieMirror();
	const bool bWanderingWatcher = IsWanderingWatcher();
	const bool bEerieGlowDeadTree = IsEerieGlowDeadTree();
	const bool bGhostRose = IsGhostRose();
	const bool bCrimson = IsHighRiskCrimsonEvent();

	if (PropMesh)
	{
		if (bWanderingWatcher)
		{
			PropMesh->SetStaticMesh(nullptr);
			PropMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			PropMesh->SetVisibility(false, true);
			PropMesh->SetHiddenInGame(true, true);
		}
		else
		{
		const TCHAR* BaseMeshPath = bEerieMirror ? EerieMirrorFrameMeshAssetPath : bChest
			? MysteryChestBaseMeshAssetPath
			: (bGoddess
				? GoddessStatueMeshAssetPath
				: (bDemon
					? DemonStatueMeshAssetPath
					: (bCart
						? AbandonedOreCartMeshAssetPath
						: (bLedger
							? ForemanLedgerMeshAssetPath
							: (bCrystal
								? ExposedCrystalVeinMeshAssetPath
								: (bDynamite
									? DynamiteMagazineMeshAssetPath
									: (bToxicGas
										? ToxicGasVentMeshAssetPath
										: (bRationCache
											? MinersRationCacheMeshAssetPath
											: (bCanaryCage
												? CanaryCageMeshAssetPath
												: (bSpiritShrine
													? MineSpiritShrineMeshAssetPath
													: (bKarstSpring
														? KarstMineralSpringMeshAssetPath
														: (bLanternCode ? LanternCodeMeshAssetPath : (bEerieGlowDeadTree ? EgtHollowTreeMeshPath : (bGhostRose ? GrsRoseTreeMeshPath : SupplyPileMeshAssetPath))))))))))))));
		if (UStaticMesh* LoadedBase = Cast<UStaticMesh>(StaticLoadObject(UStaticMesh::StaticClass(), nullptr, BaseMeshPath)))
		{
			PropMesh->SetStaticMesh(LoadedBase);
			PropMesh->EmptyOverrideMaterials();
			if (bChest)
			{
				// MysteryChest front lock crest faces +Y; rotate -90 deg Yaw so front aligns with Actor +X!
				PropMesh->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
				PropMesh->SetRelativeScale3D(FVector(MysteryChestMeshScale));
			}
			else if (bGoddess)
			{
				// SM_DungeonEvent_GoddessStatue is normalized to 215 cm height, Z=0 base pivot, front already aligned to +X!
				PropMesh->SetRelativeRotation(FRotator::ZeroRotator);
				PropMesh->SetRelativeScale3D(FVector(GoddessStatueMeshScale));
			}
			else if (bDemon)
			{
				// SM_DungeonEvent_DemonStatue is normalized to 215 cm height, Z=0 base pivot, front already aligned to +X!
				PropMesh->SetRelativeRotation(FRotator::ZeroRotator);
				PropMesh->SetRelativeScale3D(FVector(DemonStatueMeshScale));
			}
			else if (bEerieGlowDeadTree || bGhostRose)
			{
				// SM_HM_EGT_HollowTree (300 cm) & SM_HM_GRS_GhostRoseTree (240 cm): Z=0 grounded, Nanite ON, 2 analytical KBoxElems, front already faces +X_local!
				PropMesh->SetRelativeLocationAndRotation(FVector::ZeroVector, FRotator::ZeroRotator);
				PropMesh->SetRelativeScale3D(FVector::OneVector);
				PropMesh->SetCollisionProfileName(TEXT("BlockAll"));
				PropMesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
				PropMesh->SetCanEverAffectNavigation(true);
				PropMesh->SetVisibility(true, true);
				PropMesh->SetHiddenInGame(false, true);
			}
			else
			{
				// supplyPile, abandonedOreCart & foremanLedger are authored grounded Z=0, front aligned to +X, 1:1 cm scale
				PropMesh->SetRelativeRotation(FRotator::ZeroRotator);
				PropMesh->SetRelativeScale3D(FVector::OneVector);
			}
		}
		}
	}

	if (LidHinge)
	{
		LidHinge->SetRelativeLocation(MysteryChestHingeLocalPos);
		if (!bChest)
		{
			ApplyLidRollDegrees(0.f);
		}
		else if (bChestOpenedVisual)
		{
			ApplyLidRollDegrees(MysteryChestFinalOpenRollDeg);
		}
		else if (!bAnimatingChestOpen)
		{
			ApplyLidRollDegrees(0.f);
		}
	}

	if (PropLidMesh)
	{
		if (bChest)
		{
			if (UStaticMesh* LoadedLid = Cast<UStaticMesh>(StaticLoadObject(UStaticMesh::StaticClass(), nullptr, MysteryChestLidMeshAssetPath)))
			{
				PropLidMesh->SetStaticMesh(LoadedLid);
				PropLidMesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
				PropLidMesh->SetVisibility(true, true);
				PropLidMesh->SetHiddenInGame(false, true);
				PropLidMesh->MarkRenderStateDirty();
			}
		}
		else
		{
			PropLidMesh->SetStaticMesh(nullptr);
			PropLidMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			PropLidMesh->SetVisibility(false, true);
			PropLidMesh->SetHiddenInGame(true, true);
		}
	}

	const bool bDedicated = (GetNetMode() == NM_DedicatedServer);
	if (!bDedicated && BeaconPillarMesh)
	{
		BeaconPillarMesh->SetRelativeScale3D(
			(bDemon || bGoddess || bEerieMirror)
				? FVector(1.12f, 1.12f, 1.18f)
				: (bCart
					? FVector(1.18f, 1.18f, 1.04f)
					: (bDynamite
						? FVector(1.12f, 1.12f, 1.08f)
						: (bToxicGas
							? FVector(1.08f, 1.08f, 1.10f)
							: (bRationCache
								? FVector(1.16f, 1.16f, 1.02f)
								: (bCanaryCage
									? FVector(1.06f, 1.06f, 1.08f)
									: (bSpiritShrine
										? FVector(1.08f, 1.08f, 1.15f)
										: (bKarstSpring
											? FVector(1.14f, 1.14f, 1.06f)
											: (bLanternCode
												? FVector(1.12f, 1.12f, 1.12f)
												: (bGhostRose ? FVector(1.16f, 1.16f, 1.30f) : (bEerieGlowDeadTree ? FVector(1.34f, 1.34f, 1.46f) : (bCrystal ? FVector(1.10f, 1.10f, 1.08f) : FVector::OneVector))))))))))));
	}
	if (!bDedicated && BeaconGlowLight)
	{
		if (bGoddess)
		{
			BeaconGlowLight->SetRelativeLocation(FVector(62.f, 0.f, 165.f));
			BeaconGlowLight->SetAttenuationRadius(440.f);
			BeaconGlowLight->SetSourceRadius(55.f);
			BeaconGlowLight->SetSoftSourceRadius(110.f);
			BeaconGlowLight->SpecularScale = 0.08f;
			BeaconGlowLight->SetLightColor(FLinearColor(0.96f, 0.76f, 0.34f, 1.f));
		}
		else if (bDemon)
		{
			BeaconGlowLight->SetRelativeLocation(FVector(58.f, 0.f, 152.f));
			BeaconGlowLight->SetAttenuationRadius(460.f);
			BeaconGlowLight->SetSourceRadius(52.f);
			BeaconGlowLight->SetSoftSourceRadius(105.f);
			BeaconGlowLight->SpecularScale = 0.14f;
			BeaconGlowLight->SetLightColor(FLinearColor(0.95f, 0.09f, 0.06f, 1.f));
		}
		else if (bLedger)
		{
			BeaconGlowLight->SetRelativeLocation(FVector(36.f, 0.f, 128.f));
			BeaconGlowLight->SetAttenuationRadius(440.f);
			BeaconGlowLight->SetSourceRadius(45.f);
			BeaconGlowLight->SetSoftSourceRadius(95.f);
			BeaconGlowLight->SpecularScale = 0.14f;
			BeaconGlowLight->SetLightColor(FLinearColor(0.95f, 0.09f, 0.06f, 1.f));
		}
		else if (bDynamite)
		{
			BeaconGlowLight->SetRelativeLocation(FVector(36.f, 0.f, 122.f));
			BeaconGlowLight->SetAttenuationRadius(440.f);
			BeaconGlowLight->SetSourceRadius(48.f);
			BeaconGlowLight->SetSoftSourceRadius(96.f);
			BeaconGlowLight->SpecularScale = 0.12f;
			BeaconGlowLight->SetLightColor(FLinearColor(0.95f, 0.09f, 0.06f, 1.f));
		}
		else if (bToxicGas)
		{
			BeaconGlowLight->SetRelativeLocation(FVector(34.f, 0.f, 128.f));
			BeaconGlowLight->SetAttenuationRadius(440.f);
			BeaconGlowLight->SetSourceRadius(46.f);
			BeaconGlowLight->SetSoftSourceRadius(94.f);
			BeaconGlowLight->SpecularScale = 0.12f;
			BeaconGlowLight->SetLightColor(FLinearColor(0.95f, 0.09f, 0.06f, 1.f));
		}
		else if (bRationCache)
		{
			BeaconGlowLight->SetRelativeLocation(FVector(24.f, 0.f, 112.f));
			BeaconGlowLight->SetAttenuationRadius(430.f);
			BeaconGlowLight->SetSourceRadius(50.f);
			BeaconGlowLight->SetSoftSourceRadius(100.f);
			BeaconGlowLight->SpecularScale = 0.10f;
			BeaconGlowLight->SetLightColor(FLinearColor(0.95f, 0.68f, 0.24f, 1.f));
		}
		else if (bCanaryCage)
		{
			BeaconGlowLight->SetRelativeLocation(FVector(28.f, 0.f, 118.f));
			BeaconGlowLight->SetAttenuationRadius(435.f);
			BeaconGlowLight->SetSourceRadius(46.f);
			BeaconGlowLight->SetSoftSourceRadius(92.f);
			BeaconGlowLight->SpecularScale = 0.10f;
			BeaconGlowLight->SetLightColor(FLinearColor(0.95f, 0.72f, 0.28f, 1.f));
		}
		else if (bSpiritShrine)
		{
			BeaconGlowLight->SetRelativeLocation(FVector(42.f, 0.f, 134.f));
			BeaconGlowLight->SetAttenuationRadius(445.f);
			BeaconGlowLight->SetSourceRadius(48.f);
			BeaconGlowLight->SetSoftSourceRadius(96.f);
			BeaconGlowLight->SpecularScale = 0.10f;
			BeaconGlowLight->SetLightColor(FLinearColor(0.95f, 0.72f, 0.28f, 1.f));
		}
		else if (bKarstSpring)
		{
			BeaconGlowLight->SetRelativeLocation(FVector(10.f, -2.f, 118.f));
			BeaconGlowLight->SetAttenuationRadius(430.f);
			BeaconGlowLight->SetSourceRadius(48.f);
			BeaconGlowLight->SetSoftSourceRadius(96.f);
			BeaconGlowLight->SpecularScale = 0.10f;
			BeaconGlowLight->SetLightColor(FLinearColor(0.95f, 0.72f, 0.28f, 1.f));
		}
		else if (bCrystal)
		{
			BeaconGlowLight->SetRelativeLocation(FVector(30.f, 0.f, 118.f));
			BeaconGlowLight->SetAttenuationRadius(440.f);
			BeaconGlowLight->SetSourceRadius(48.f);
			BeaconGlowLight->SetSoftSourceRadius(96.f);
			BeaconGlowLight->SpecularScale = 0.10f;
			BeaconGlowLight->SetLightColor(FLinearColor(0.95f, 0.70f, 0.28f, 1.f));
		}
		else if (bCart)
		{
			BeaconGlowLight->SetRelativeLocation(FVector(18.f, 0.f, 118.f));
			BeaconGlowLight->SetAttenuationRadius(450.f);
			BeaconGlowLight->SetSourceRadius(50.f);
			BeaconGlowLight->SetSoftSourceRadius(100.f);
			BeaconGlowLight->SpecularScale = 0.14f;
			BeaconGlowLight->SetLightColor(FLinearColor(0.95f, 0.68f, 0.24f, 1.f));
		}
		else if (bLanternCode)
		{
			BeaconGlowLight->SetRelativeLocation(FVector(58.f, -24.f, 126.f));
			BeaconGlowLight->SetAttenuationRadius(450.f);
			BeaconGlowLight->SetSourceRadius(42.f);
			BeaconGlowLight->SetSoftSourceRadius(88.f);
			BeaconGlowLight->SpecularScale = 0.14f;
			BeaconGlowLight->SetLightColor(FLinearColor(0.98f, 0.72f, 0.24f, 1.f));
		}
		else if (bEerieMirror)
		{
			// Conventional Gold event fill light placed gently in front (+X) to reveal carved walnut/bronze scrollwork without washing out the eerie mirror glass.
			BeaconGlowLight->SetRelativeLocation(FVector(56.f, 0.f, 152.f));
			BeaconGlowLight->SetAttenuationRadius(440.f);
			BeaconGlowLight->SetSourceRadius(50.f);
			BeaconGlowLight->SetSoftSourceRadius(104.f);
			BeaconGlowLight->SpecularScale = 0.09f;
			BeaconGlowLight->SetLightColor(FLinearColor(0.95f, 0.72f, 0.30f, 1.f));
		}
		else if (bWanderingWatcher)
		{
			BeaconGlowLight->SetRelativeLocation(FVector(WanderingWatcherLocalOffset) + FVector(0.f, 0.f, 155.f));
			BeaconGlowLight->SetAttenuationRadius(480.f);
			BeaconGlowLight->SetSourceRadius(46.f);
			BeaconGlowLight->SetSoftSourceRadius(96.f);
			BeaconGlowLight->SpecularScale = 0.12f;
			BeaconGlowLight->SetLightColor(FLinearColor(0.95f, 0.10f, 0.12f, 1.f));
		}
		else if (bEerieGlowDeadTree)
		{
			// Soft warm-gold beacon key held well forward (+X) & high so the cyan trunk ghost-light stays the hero read.
			BeaconGlowLight->SetRelativeLocation(FVector(118.f, 0.f, 205.f));
			BeaconGlowLight->SetAttenuationRadius(480.f);
			BeaconGlowLight->SetSourceRadius(48.f);
			BeaconGlowLight->SetSoftSourceRadius(104.f);
			BeaconGlowLight->SpecularScale = 0.08f;
			BeaconGlowLight->SetLightColor(FLinearColor(0.95f, 0.74f, 0.36f, 1.f));
		}
		else if (bGhostRose)
		{
			// Soft warm-gold beacon key held forward (+X) & high so the cyan ghost blooms stay the hero read.
			BeaconGlowLight->SetRelativeLocation(FVector(105.f, 0.f, 190.f));
			BeaconGlowLight->SetAttenuationRadius(440.f);
			BeaconGlowLight->SetSourceRadius(44.f);
			BeaconGlowLight->SetSoftSourceRadius(96.f);
			BeaconGlowLight->SpecularScale = 0.08f;
			BeaconGlowLight->SetLightColor(FLinearColor(0.95f, 0.74f, 0.36f, 1.f));
		}
		else
		{
			BeaconGlowLight->SetRelativeLocation(FVector(0.f, 0.f, 92.f));
			BeaconGlowLight->SetAttenuationRadius(430.f);
			BeaconGlowLight->SetSourceRadius(45.f);
			BeaconGlowLight->SetSoftSourceRadius(90.f);
			BeaconGlowLight->SpecularScale = 0.14f;
			BeaconGlowLight->SetLightColor(FLinearColor(0.95f, 0.68f, 0.24f, 1.f));
		}
	}

	RefreshEerieMirrorVisuals();
	const APlayerController* LocalPC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
	const bool bShouldShowBeacon = !bDedicated && !bBeaconSuppressed && !bConsumedOnServer && !IsCompletedFor(LocalPC);

	RefreshCampfireVisuals();
	RefreshSpringVisualsAndAudio();
	RefreshWanderingWatcherVisuals();
	RefreshEerieGlowDeadTreeVisuals();
	RefreshGhostRoseVisuals();

	if (bShouldShowBeacon)
	{
		if (BeaconPillarMesh)
		{
			if (UStaticMesh* LoadedPillar = Cast<UStaticMesh>(StaticLoadObject(UStaticMesh::StaticClass(), nullptr, GoldPillarMeshAssetPath)))
			{
				BeaconPillarMesh->SetStaticMesh(LoadedPillar);
				if (bCrimson)
				{
					if (UMaterialInterface* CrimsonMat = Cast<UMaterialInterface>(StaticLoadObject(UMaterialInterface::StaticClass(), nullptr, CrimsonPillarMatAssetPath)))
					{
						BeaconPillarMesh->SetMaterial(0, CrimsonMat);
					}
				}
				else
				{
					BeaconPillarMesh->EmptyOverrideMaterials();
				}
				BeaconPillarMesh->SetVisibility(true, true);
				BeaconPillarMesh->SetHiddenInGame(false, true);
				BeaconPillarMesh->MarkRenderStateDirty();
			}
		}
		if (BeaconGlowLight)
		{
			const float InitIntensity = bGoddess
				? GoddessBeaconGlowIntensityCd
				: (bDemon
					? DemonBeaconGlowIntensityCd
					: (bLedger
						? ForemanLedgerBeaconGlowIntensityCd
						: (bDynamite
							? DynamiteMagazineBeaconGlowIntensityCd
							: (bToxicGas
								? ToxicGasVentBeaconGlowIntensityCd
								: (bRationCache
									? MinersRationCacheBeaconGlowIntensityCd
									: (bCanaryCage
										? CanaryCageBeaconGlowIntensityCd
										: (bSpiritShrine
											? MineSpiritShrineBeaconGlowIntensityCd
											: (bKarstSpring
												? KarstSpringBeaconGlowIntensityCd
												: (bLanternCode
													? LanternCodeBeaconGlowIntensityCd
													: (bCrystal
														? CrystalVeinBeaconGlowIntensityCd
														: (bWanderingWatcher ? WanderingWatcherBeaconGlowIntensityCd : (bGhostRose ? GrsBeaconGlowIntensityCd : (bEerieGlowDeadTree ? EgtBeaconGlowIntensityCd : (bCart ? OreCartBeaconGlowIntensityCd : bEerieMirror ? EerieMirrorBeaconGlowIntensityCd : DefaultBeaconGlowIntensityCd))))))))))))));
			BeaconGlowLight->SetIntensity(InitIntensity);
			BeaconGlowLight->SetVisibility(true);
			BeaconGlowLight->SetHiddenInGame(false);
			BeaconGlowLight->MarkRenderStateDirty();
		}
	}
	else
	{
		SetBeaconActive(false);
	}
}

FName ADungeonRandomEventNode::GetClaimKey() const
{
	const FString SafeRoom = RoomCode.IsEmpty() ? TEXT("Room") : RoomCode;
	return FName(*FString::Printf(TEXT("DungeonEvent.%s.%s.%d"), *EventId.ToString(), *SafeRoom, EventSeed));
}

FString ADungeonRandomEventNode::BuildPlayerCompletionKey(const APlayerController* PC) const
{
	if (!IsValid(PC))
	{
		return TEXT("Local");
	}
	if (const APlayerState* PS = PC->PlayerState)
	{
		if (PS->GetPlayerId() > 0)
		{
			return FString::Printf(TEXT("PS_%d"), PS->GetPlayerId());
		}
		if (!PS->GetPlayerName().IsEmpty())
		{
			return PS->GetPlayerName();
		}
	}
	return FString::Printf(TEXT("PC_%u"), PC->GetUniqueID());
}

bool ADungeonRandomEventNode::IsCompletedInModel(const APlayerController* PC) const
{
	const APawn* Pawn = IsValid(PC) ? PC->GetPawn() : nullptr;
	const UColdSteelStatusModel* Model = Pawn ? ColdSteelAuthority::ForPawn(Pawn) : nullptr;
	if (!Model && (!PC || PC->IsLocalController()) && GetWorld() && GetWorld()->GetGameInstance())
	{
		Model = GetWorld()->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
	}
	if (!Model)
	{
		return false;
	}
	if (Model->ProfileView().DungeonRun.RunId.IsEmpty())
	{
		return false;
	}
	return Model->HasDungeonClaim(GetClaimKey());
}

bool ADungeonRandomEventNode::IsCompletedFor(const APlayerController* PC) const
{
	if (bConsumedOnServer || bDynamiteDetonated)
	{
		return true;
	}
	if (!CompletedPlayerKeys.IsEmpty() && CompletedPlayerKeys.Contains(BuildPlayerCompletionKey(PC)))
	{
		return true;
	}
	return IsCompletedInModel(PC);
}

bool ADungeonRandomEventNode::IsWithinInteractRange(const APawn* Pawn) const
{
	if (!IsValid(Pawn))
	{
		return false;
	}
	const FVector RefPos = IsWanderingWatcher() ? GetWanderingWatcherWorldLocation() : GetActorLocation();
	const float MaxRange = (IsWanderingWatcher() || IsEerieGlowDeadTree() || IsGhostRose()) ? (EventServerMaxRangeCm + 85.f) : EventServerMaxRangeCm;
	const float DistSq = FVector::DistSquared(Pawn->GetActorLocation(), RefPos);
	return DistSq <= FMath::Square(MaxRange);
}

bool ADungeonRandomEventNode::IsBridgeAmbushActive() const
{
	if (!IsCursedBrokenBridge() || bConsumedOnServer || RoomCode.IsEmpty()) return false;
	const auto* Progress = UMineCavernProgressionSubsystem::Get(GetWorld());
	return Progress && Progress->IsEventCombatLocked(FName(*RoomCode));
}

bool ADungeonRandomEventNode::CanInteract(const APlayerController* PC) const
{
	if (!IsValid(PC))
	{
		return false;
	}
	const APawn* Pawn = PC->GetPawn();
	if (!IsValid(Pawn))
	{
		return false;
	}
	const auto* Health = Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
	if (Health && Health->IsDead())
	{
		return false;
	}
	return !IsCompletedFor(PC);
}

void ADungeonRandomEventNode::MarkCompletedLocally(const APlayerController* PC)
{
	CompletedPlayerKeys.Add(BuildPlayerCompletionKey(PC));
	bBeaconSuppressed = true;
	// On a Listen Server, OnRep_ConsumedState never fires locally when a remote guest resolves the shared node!
	// Therefore whenever the node is consumed on server (or resolved by local controller), update local visuals immediately.
	const bool bUpdateLocalVisuals = (GetNetMode() != NM_DedicatedServer) && (!PC || PC->IsLocalController() || bConsumedOnServer);
	if (bUpdateLocalVisuals)
	{
		SetBeaconActive(false);
		if (IsMysteryChest())
		{
			StartChestOpenAnimation(/*bInstant=*/false);
		}
		const APlayerController* HighlightPC = (PC && PC->IsLocalController())
			? PC
			: (GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr);
		if (HighlightPC)
		{
			ColdSteelWorldInteraction::UpdateResidentHighlight(HighlightPC, nullptr);
		}
	}
}

void ADungeonRandomEventNode::SetBeaconActive(bool bActive)
{
	if (GetNetMode() == NM_DedicatedServer || bDynamiteDetonated)
	{
		bActive = false;
	}
	bBeaconSuppressed = !bActive;

	if (BeaconPillarMesh)
	{
		if (bActive)
		{
			if (!BeaconPillarMesh->GetStaticMesh())
			{
				if (UStaticMesh* LoadedPillar = Cast<UStaticMesh>(StaticLoadObject(UStaticMesh::StaticClass(), nullptr, GoldPillarMeshAssetPath)))
				{
					BeaconPillarMesh->SetStaticMesh(LoadedPillar);
				}
			}
			if (IsHighRiskCrimsonEvent())
			{
				if (UMaterialInterface* CrimsonMat = Cast<UMaterialInterface>(StaticLoadObject(UMaterialInterface::StaticClass(), nullptr, CrimsonPillarMatAssetPath)))
				{
					BeaconPillarMesh->SetMaterial(0, CrimsonMat);
				}
			}
			else
			{
				BeaconPillarMesh->EmptyOverrideMaterials();
			}
			BeaconPillarMesh->SetVisibility(true, true);
			BeaconPillarMesh->SetHiddenInGame(false, true);
		}
		else
		{
			// Physically clear mesh & override materials so zero beacon pillar can ever linger after interaction!
			BeaconPillarMesh->SetVisibility(false, true);
			BeaconPillarMesh->SetHiddenInGame(true, true);
			BeaconPillarMesh->EmptyOverrideMaterials();
			BeaconPillarMesh->SetStaticMesh(nullptr);
		}
		BeaconPillarMesh->MarkRenderStateDirty();
	}

	if (BeaconGlowLight)
	{
		const float TargetIntensity = IsGoddessStatue()
			? GoddessBeaconGlowIntensityCd
			: (IsDemonStatue()
				? DemonBeaconGlowIntensityCd
				: (IsForemanLedger()
					? ForemanLedgerBeaconGlowIntensityCd
					: (IsDynamiteMagazine()
						? DynamiteMagazineBeaconGlowIntensityCd
						: (IsToxicGasVent()
							? ToxicGasVentBeaconGlowIntensityCd
							: (IsMinersRationCache()
								? MinersRationCacheBeaconGlowIntensityCd
								: (IsCanaryCage()
									? CanaryCageBeaconGlowIntensityCd
									: (IsMineSpiritShrine()
										? MineSpiritShrineBeaconGlowIntensityCd
										: (IsKarstMineralSpring()
											? KarstSpringBeaconGlowIntensityCd
											: (IsLanternCode()
												? LanternCodeBeaconGlowIntensityCd
												: (IsExposedCrystalVein()
													? CrystalVeinBeaconGlowIntensityCd
													: (IsWanderingWatcher() ? WanderingWatcherBeaconGlowIntensityCd : (IsGhostRose() ? GrsBeaconGlowIntensityCd : (IsEerieGlowDeadTree() ? EgtBeaconGlowIntensityCd : (IsAbandonedOreCart() ? OreCartBeaconGlowIntensityCd : IsEerieMirror() ? EerieMirrorBeaconGlowIntensityCd : DefaultBeaconGlowIntensityCd))))))))))))));
		BeaconGlowLight->SetIntensity(bActive ? TargetIntensity : 0.f);
		BeaconGlowLight->SetVisibility(bActive);
		BeaconGlowLight->SetHiddenInGame(!bActive);
		BeaconGlowLight->MarkRenderStateDirty();
	}

	// For Lantern Code Signal Post: toggle Slot 1 Fresnel lens HLSL 3-short-1-long Morse pulse ('SignalActive' 1 -> 0)!
	// Never allocate dynamic material instances on Dedicated Server.
	if (GetNetMode() != NM_DedicatedServer && IsLanternCode() && PropMesh && PropMesh->GetNumMaterials() >= 2)
	{
		UMaterialInstanceDynamic* LensMid = Cast<UMaterialInstanceDynamic>(PropMesh->GetMaterial(1));
		if (!LensMid)
		{
			if (UMaterialInterface* BaseLens = PropMesh->GetMaterial(1))
			{
				LensMid = PropMesh->CreateDynamicMaterialInstance(1, BaseLens);
			}
		}
		if (LensMid)
		{
			LensMid->SetScalarParameterValue(TEXT("SignalActive"), bActive ? 1.0f : 0.0f);
		}
		PropMesh->MarkRenderStateDirty();
	}

	// For Mystery Chest Base: also extinguish Slot 2 LuminousGold rim & lock cabochon when opened!
	if (GetNetMode() != NM_DedicatedServer && IsMysteryChest() && PropMesh)
	{
		if (!bActive)
		{
			if (UMaterialInterface* DarkIronMat = PropMesh->GetMaterial(3))
			{
				PropMesh->SetMaterial(2, DarkIronMat);
			}
		}
		else
		{
			PropMesh->EmptyOverrideMaterials();
		}
		PropMesh->MarkRenderStateDirty();
	}
}

FString ADungeonRandomEventNode::GetDisplayName() const
{
	if (IsWanderingWatcher())
	{
		return TEXT("游荡的观者");
	}
	if (IsEerieGlowDeadTree())
	{
		return TEXT("诡异的幽光枯树");
	}
	if (IsGhostRose())
	{
		return TEXT("幽灵蔷薇");
	}
	if (IsLanternCode())
	{
		return TEXT("矿灯暗号");
	}
	if (IsKarstMineralSpring())
	{
		return TEXT("喀斯特滴水石泉");
	}
	if (IsMineSpiritShrine())
	{
		return TEXT("矿道地灵供龛");
	}
	if (IsCanaryCage())
	{
		return TEXT("矿井金丝雀笼");
	}
	if (IsMinersRationCache())
	{
		return TEXT("矿工补给篝火箱");
	}
	if (IsToxicGasVent())
	{
		return TEXT("封堵的毒气泄压阀");
	}
	if (IsDynamiteMagazine())
	{
		return TEXT("炸药储藏库");
	}
	if (IsExposedCrystalVein())
	{
		return TEXT("裸露的晶矿脉");
	}
	if (IsForemanLedger())
	{
		return TEXT("工头的黑账本");
	}
	if (IsAbandonedOreCart())
	{
		return TEXT("脱轨的矿车");
	}
	if (IsDemonStatue())
	{
		return TEXT("恶魔雕像");
	}
	if (IsEerieMirror())
	{
		return TEXT("诡异的落地镜");
	}
	if (IsGoddessStatue())
	{
		return TEXT("古老女神像");
	}
	if (IsMysteryChest())
	{
		return TEXT("神秘宝箱");
	}
	return TEXT("冒险者遗物");
}

FString ADungeonRandomEventNode::GetRoleTag() const
{
	if (IsWanderingWatcher())
	{
		return TEXT("树篱迷宫专属 · 红色高危事件");
	}
	if (IsEerieGlowDeadTree())
	{
		return TEXT("树篱迷宫专属 · 金色幽光事件");
	}
	if (IsGhostRose())
	{
		return TEXT("树篱迷宫专属 · 金色幽光事件");
	}
	if (IsLanternCode())
	{
		return TEXT("矿洞专属 · 信号灯暗号侦察");
	}
	if (IsKarstMineralSpring())
	{
		return TEXT("矿洞专属 · 溶洞清泉");
	}
	if (IsMineSpiritShrine())
	{
		return TEXT("矿洞专属 · 探险贡品祭龛");
	}
	if (IsCanaryCage())
	{
		return TEXT("矿洞专属 · 活体风道侦察");
	}
	if (IsMinersRationCache())
	{
		return TEXT("矿洞专属 · 补给篝火");
	}
	if (IsToxicGasVent())
	{
		return TEXT("矿洞专属 · 高危毒气机关");
	}
	if (IsDynamiteMagazine())
	{
		return TEXT("矿洞专属 · 高危爆破库");
	}
	if (IsExposedCrystalVein())
	{
		return TEXT("矿洞专属 · 晶簇富矿");
	}
	if (IsForemanLedger())
	{
		return TEXT("矿洞专属 · 高危值班账案");
	}
	if (IsAbandonedOreCart())
	{
		return TEXT("矿洞专属 · 废弃轨车");
	}
	if (IsDemonStatue())
	{
		return TEXT("随机事件 · 深渊魔龛");
	}
	if (IsEerieMirror())
	{
		return TEXT("通用事件 · 诡异古镜");
	}
	if (IsGoddessStatue())
	{
		return TEXT("随机事件 · 古老神龛");
	}
	if (IsMysteryChest())
	{
		return TEXT("随机事件 · 封尘宝匣");
	}
	return TEXT("随机事件 · 遗物搜寻");
}

FString ADungeonRandomEventNode::GetInteractVerb(bool bCanAct) const
{
	if (IsWanderingWatcher())
	{
		return bCanAct ? TEXT("靠近观察") : TEXT("庭院已归沉寂");
	}
	if (IsEerieGlowDeadTree())
	{
		return bCanAct ? TEXT("查探") : TEXT("幽光渐寂");
	}
	if (IsGhostRose())
	{
		return bCanAct ? TEXT("查探") : TEXT("花影渐寂");
	}
	if (IsLanternCode())
	{
		return bCanAct ? TEXT("查探") : TEXT("矿灯已熄");
	}
	if (IsKarstMineralSpring())
	{
		return bCanAct ? TEXT("查看") : TEXT("石泉已歇");
	}
	if (IsMineSpiritShrine())
	{
		return bCanAct ? TEXT("查看") : TEXT("供奉已毕");
	}
	if (IsCanaryCage())
	{
		return bCanAct ? TEXT("查看") : TEXT("金丝雀已放飞");
	}
	if (IsMinersRationCache())
	{
		return bCanAct ? TEXT("查看") : TEXT("补给已取用");
	}
	if (IsToxicGasVent())
	{
		return bCanAct ? TEXT("检查") : TEXT("泄压阀已闭");
	}
	if (IsDynamiteMagazine())
	{
		return bCanAct ? TEXT("检查") : TEXT("炸药库已封");
	}
	if (IsExposedCrystalVein())
	{
		return bCanAct ? TEXT("勘察") : TEXT("矿脉已竭");
	}
	if (IsForemanLedger())
	{
		return bCanAct ? TEXT("翻阅") : TEXT("账本已封");
	}
	if (IsAbandonedOreCart())
	{
		return bCanAct ? TEXT("检查") : TEXT("已搜查完毕");
	}
	if (IsDemonStatue())
	{
		return bCanAct ? TEXT("凝视") : TEXT("契约已定");
	}
	if (IsEerieMirror())
	{
		return bCanAct ? TEXT("靠近") : (bMirrorShattered ? TEXT("落地镜已碎裂") : TEXT("镜影已归沉寂"));
	}
	if (IsGoddessStatue())
	{
		return bCanAct ? TEXT("祈祷") : TEXT("已承蒙赐福");
	}
	if (IsMysteryChest())
	{
		return bCanAct ? TEXT("查看") : TEXT("已开启");
	}
	return bCanAct ? TEXT("查看") : TEXT("已搜寻完毕");
}

TArray<FColdSteelSpokenPassage> ADungeonRandomEventNode::BuildIntroPassages() const
{
	TArray<FColdSteelSpokenPassage> Passages;

	FColdSteelSpokenPassage Intro;
	if (IsWanderingWatcher())
	{
		Intro.Text = TEXT("暗红微光笼罩着残破的石庭，一具高大佝偻的无眼巨影正提着一串幽蓝铁笼灯在雾气中来回徘徊。它残缺的颈口焦躁地朝四下偏转，铁链随蹒跚的脚步哗啦作响，仿佛正循着微弱气息盲目寻觅着什么。\n\n它的躁动正随你的靠近愈发剧烈，随时可能暴起发难。你打算如何应对这头游荡的怪物？");
	}
	else if (IsEerieGlowDeadTree())
	{
		Intro.Text = TEXT("微暖金光掠过庭院中央一株早已枯死的空心老树：皲裂树皮被带刺枯藤层层缠绞，扭曲枝杈间垂挂着锈蚀铁链、破布条与几只铜铃，两枚粗大铁钉深深楔入树身。树干正中裂开一道一人高的漆黑树洞，冰冷的青色幽光正从洞底缓缓脉动渗出。\n几点幽微光粒在洞中无声浮游，四下无风，枝头铜铃却偶尔轻响一声。你打算如何处置这株诡异的幽光枯树？");
	}
	else if (IsGhostRose())
	{
		Intro.Text = TEXT("微暖金光映着庭院中央一株孤零零的苍白蔷薇树：两股带刺老藤自盘根土丘拧绞向上，细枝间舒展着灰绿叶片，六朵碗口大的苍白蔷薇与两枚花苞静静绽放，每一片花瓣都透着冰冷的青色幽光，仿佛月色凝在了花心。\n几粒青色光点绕着花朵无声飘浮，四下却闻不到半点花香。你打算如何处置这株幽灵蔷薇？");
	}
	else if (IsLanternCode())
	{
		Intro.Text = TEXT("幽暗矿道旁立着一座铁箍石砌基座的旧矿队信号灯桩：粗凿暗橡木立柱顶端斜挑一盏黑铁遮光矿井信号灯，侧开的铁遮光门后，螺纹琥珀透镜正每隔数秒重复闪出「三短一长」的沉稳暗号。柱身铆接的风化石板上留着旧矿队以粉笔刻画的点划暗号表与巷道记号，一旁木垫台上还压着一只锈锁紧闭的铁箍密封箱。\n\n明灭不定的灯光仿佛在向深处传递着某种讯息——你打算如何回应这座旧信号灯桩？");
	}
	else if (IsKarstMineralSpring())
	{
		Intro.Text = TEXT("潮湿的溶洞岩壁前层叠堆起三阶灰白钙华石台，一汪澄澈微碧的天然岩泉蓄在光滑的石盆之中。后方悬垂的喀斯特钟乳石尖正不紧不慢地滴落清亮水珠，在碧绿水面上漾开一圈圈柔和涟漪；石沿边静静倚着老矿工留下的铁箍木水勺与木桩铁钩，微暖金辉在水波间微微轻晃。\n\n这汪清冽天然岩泉透着沁人心脾的灵润气息——你要痛饮一番还是装瓶带走？");
	}
	else if (IsMineSpiritShrine())
	{
		Intro.Text = TEXT("微暖金光映照着一座老矿工世代立在巷道转角的石砌地灵供龛：厚重玄武岩石座托起高耸的铁箍叠石龛身，上层加高石台上肃立着一尊铜绿斑驳的持镐老矿神铜像；腰高前伸的雕石供案上依次并排摆着三件供具——左侧盛放干粮的浅口石盘、居中敬酒的石铜酒盏，以及右侧堆满冰冷余炭、尚未引燃的铆钉锻铁火盆。\n\n若愿献上随身携带的祭品，或许能得地灵眷顾；若身无长物，亦可空手致礼或先行离去。");
	}
	else if (IsCanaryCage())
	{
		Intro.Text = TEXT("微暖金光洒在一座固定于厚重玄武岩底座上的老旧橡木铁箍巡检台：上层悬着一盏铜绿斑驳的穹顶黄铜鸟笼，一只羽色鲜亮的矿井金丝雀正立在木栖棍上轻偏小头，乌黑透亮的小眼睛警觉地凝视着前方幽深矿风的来向；下层暗红拉手抽屉与黄铜卷轴图筒里似乎还留着早年巡检员的物件。\n\n前路幽深莫测，你打算如何借助这座巡检台探明前情？");
	}
	else if (IsMinersRationCache())
	{
		Intro.Text = TEXT("微暖的金辉映照着矿道转角处一处完整的矿工补给营地：厚实玄武岩石台前方围着一圈暖意未绝的石砌篝火坑，弧形石砌隔热矮墙稳稳护住后方那只铆钉铁箍橡木补给箱；箱顶齐整码放着帆布铺盖与干粮铁盒，火塘边石台上还煨着一口厚重铸铁炖锅。\n\n摇曳余火透着难得的安稳气息，补给箱底层似乎还留着些未被动过的缝隙——你要在此休整还是探查一番？");
	}
	else if (IsToxicGasVent())
	{
		Intro.Text = TEXT("暗红微光映照着一座牢牢锚入暗玄武岩石台的铸铁毒气泄压阀：厚重铁柱正中立着斑驳暗红六辐手轮，上方裂纹黄铜压力表的指针已死死顶入赤红超压区，双侧黄铜螺母弯管微微震颤，空气中弥漫着呛喉的硫磺与地底毒瘴味，阀座后方的石台上还紧坐着一只沉甸甸的铆钉挂锁铁箱。\n\n超压阀体随时可能失控爆裂，而出入口已被高危结界暂时封锁——你打算如何处置这座泄压阀？");
	}
	else if (IsDynamiteMagazine())
	{
		Intro.Text = TEXT("暗红微光笼罩着一架铁角包边的沉重橡木炸药托盘：敞开的铁箍木箱里整齐码放着三捆渗油的暗红蜡纸炸药卷，箱前摆着铜木压杆起爆箱与盘卷引信绳，右侧紧靠着两只刷有褪色红环的黑火药桶，刺鼻的硝烟与硝化甘油气味弥漫在潮湿矿风之中。\n\n箱底与暗壁深处或许藏着可观的收获，但这些受潮渗油的炸药随时可能失控——你要如何处理这座炸药储藏库？");
	}
	else if (IsExposedCrystalVein())
	{
		Intro.Text = TEXT("岩层崩裂处裸露出一簇交错生长的蓝宝与琥珀晶矿脉，一把采石十字镐仍深深斜楔在暗色矿岩缝隙里。晶柱棱面间游走着细密微弱的魔力微弧，空气里弥漫着臭氧与精纯奥术的清冽气息。\n\n高压晶簇蕴含着诱人的矿脉与魔力，却极不稳定——你打算如何处置这处裸露的晶矿脉？");
	}
	else if (IsForemanLedger())
	{
		Intro.Text = TEXT("暗红微光笼罩着一座饱经矿尘侵蚀的工头值班木案。厚重的黑皮账本被粗大熟铁链死死锁在斜案之上，泛黄纸页间残留着干涸墨渍与令人不安的契约烙印，仿佛仍困着未散的矿工亡魂。\n\n纸页深处似乎藏着工头私藏的隐秘与沉重债契——你打算如何处置这本黑账？");
	}
	else if (IsAbandonedOreCart())
	{
		Intro.Text = TEXT("一辆装满杂乱矿石的铁木矿车侧倾脱轨，前轮死死卡在断裂枕木与碎岩之间。倾泻而出的矿渣旁压着一只锈迹斑斑的矿工铁工具箱和半截矿镐，车斗底部的暗影里偶尔传来细微的抓挠声。\n\n车底与矿渣间似乎藏着些被压住的物件，而那阵断续异响却让人心生警惕——你打算如何处置这辆脱轨矿车？");
	}
	else if (IsDemonStatue())
	{
		Intro.Text = TEXT("幽暗岩窟深处矗立着一座深炭玄武岩雕成的魅魔石像。双角如冠、折翼覆背，清冷纤细的面容低眸凝视，双手捧着嵌有暗红血石的古铁圣杯，八角石座刻满古老的深渊契文。\n\n低沉的魅惑回声在颅内响起——它渴望饮下你的气血与灵力，作为换取深渊恩赐的筹码。你要与恶魔雕像缔结契约吗？");
	}
	else if (IsEerieMirror())
	{
		Intro.Text = TEXT("昏暗的房间中央突兀地矗立着一面华丽却透着寒意的哥特式雕花落地镜。暗沉的胡桃木镜框缠满氧化古铜藤纹与铆钉铁箍，尖拱顶冠下蒙着一层泛起微雾的暗银古镜面。\n\n当你停步凝望镜面时，一股莫名的寒意顺着脊背爬升——镜中映出的并非你清晰的容貌，而是一道模糊、漆黑、仿佛慢了半拍的人形黑影，正隔着烟雾般的镜水静静注视着你。");
	}
	else if (IsGoddessStatue())
	{
		Intro.Text = TEXT("幽深岩窟间矗立着一座历经岁月风化却依然圣洁的白色大理石天使女神像。厚实羽翼收拢肩背，女神垂眸凝视前方，右手轻按竖直插地长剑，左手自然搭于倚身鸢盾之上，一缕微暖圣辉自穹顶倾泻而下。\n\n八角石座上的古老铭文尚可辨认，向神像虔诚祈祷或许能承接一道神佑——你要向古老女神像祈求哪一种祝福？");
	}
	else if (IsMysteryChest())
	{
		Intro.Text = TEXT("矿道一隅静静陈放着一只铁带箍身、雕着做旧古铜暗纹的沉重宝箱。锁扣早已松动，箱盖微隙间透出隐约金辉，四周却弥漫着煤灰与铁锈交织的诡异死寂。\n\n箱盖之下不知封存着尘封的宝物，还是暗藏惊动矿道游魂的警戒机括——你要打开这只神秘宝箱吗？");
	}
	else
	{
		Intro.Text = TEXT("昏暗矿道旁堆着一处早已弃置的冒险者行囊：破损的旧披风下压着磨旧的帆布背包与一只铁皮包角木箱，旁边的铜制防风油灯仍跳动着微弱的余火。\n\n行囊深处或许还留着些完好的遗物，但铁箱扣环边缘隐约缠着一根细若游丝的绊线——你打算如何处置这堆行囊？");
	}
	Intro.Kind = EColdSteelSpeechKind::Appearance;
	Intro.bKeepWhole = true;
	Passages.Add(MoveTemp(Intro));

	return Passages;
}

TArray<FDungeonEventChoiceSpec> ADungeonRandomEventNode::BuildChoices(const APlayerController* PC) const
{
	TArray<FDungeonEventChoiceSpec> Choices;

	const UColdSteelStatusModel* Model = nullptr;
	if (const APawn* Pawn = IsValid(PC) ? PC->GetPawn() : nullptr)
	{
		Model = ColdSteelAuthority::ForPawn(Pawn);
	}
	if (!Model && (!PC || PC->IsLocalController()) && GetWorld() && GetWorld()->GetGameInstance())
	{
		Model = GetWorld()->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
	}

	auto MakeCheckChoice = [](
		const TCHAR* Label,
		const FDungeonAttributeCheckPreview& Preview,
		const TCHAR* DetailHint,
		bool bGold,
		bool bHighRisk) -> FDungeonEventChoiceSpec
	{
		FDungeonEventChoiceSpec Spec;
		Spec.Label = Label;
		Spec.CheckBadge = DungeonAttributeCheck::FormatChoiceTag(Preview);
		Spec.DetailHint = DetailHint;
		Spec.TrailingTag = DungeonAttributeCheck::FormatChoiceTag(Preview, DetailHint);
		Spec.CheckAttribute = Preview.Attribute;
		Spec.SuccessRatePct = static_cast<float>(Preview.FinalRatePct);
		Spec.CheckBonusPct = static_cast<float>(Preview.EventBuffBonusPct);
		Spec.bHighlightGold = bGold;
		Spec.bHighRisk = bHighRisk;
		Spec.bIsLeave = false;
		return Spec;
	};

	auto MakeSimpleChoice = [](
		const TCHAR* Label,
		const TCHAR* CheckBadge,
		const TCHAR* DetailHint,
		bool bGold,
		bool bHighRisk,
		bool bLeave = false,
		bool bEnabled = true) -> FDungeonEventChoiceSpec
	{
		FDungeonEventChoiceSpec Spec;
		Spec.Label = Label;
		Spec.CheckBadge = CheckBadge ? CheckBadge : TEXT("");
		Spec.DetailHint = DetailHint ? DetailHint : TEXT("");
		Spec.TrailingTag = Spec.DetailHint.IsEmpty() ? Spec.CheckBadge : Spec.DetailHint;
		Spec.SuccessRatePct = -1.f;
		Spec.bHighlightGold = bGold;
		Spec.bHighRisk = bHighRisk;
		Spec.bIsLeave = bLeave;
		Spec.bEnabled = bEnabled;
		return Spec;
	};

	if (IsGhostRose())
	{
		// Gameplay options, attribute checks & rewards are intentionally deferred for future design.
		Choices.Add(MakeSimpleChoice(
			TEXT("暂不触碰，转身离开"),
			TEXT(""),
			TEXT("不计入节点消耗，可稍后折返"),
			false,
			false,
			true));
		return Choices;
	}
	if (IsEerieGlowDeadTree())
	{
		// Gameplay options, attribute checks & rewards are intentionally deferred for future design.
		Choices.Add(MakeSimpleChoice(
			TEXT("暂不触碰，转身离开"),
			TEXT(""),
			TEXT("不计入节点消耗，可稍后折返"),
			false,
			false,
			true));
		return Choices;
	}
	if (IsWanderingWatcher())
	{
		const bool bHasEyeball = CountCarriedItem(Model, WanderingWatcherEyeballItemId, /*bAllowEquipped=*/false) > 0;
		{
			FDungeonEventChoiceSpec GiveEye = MakeSimpleChoice(
				TEXT("给他恐怖的眼球"),
				bHasEyeball ? TEXT("消耗：恐怖的眼球 ×1") : TEXT("缺少：恐怖的眼球"),
				bHasEyeball ? TEXT("递出眼球将激怒它，击败发狂形态可得改造图纸") : TEXT("随身行囊中未携带恐怖的眼球"),
				false, true, false, bHasEyeball);
			Choices.Add(MoveTemp(GiveEye));
		}
		{
			FDungeonEventChoiceSpec GiveFlower = MakeSimpleChoice(
				TEXT("给他忘忧花"), TEXT("后续开发"), TEXT("忘忧花尚未现世，此分支将在后续版本开放"),
				false, false, false, false);
			Choices.Add(MoveTemp(GiveFlower));
		}
		{
			const auto AgiT4Check = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Agility, WanderingWatcherAmbushAgiBaseRatePct);
			Choices.Add(MakeCheckChoice(TEXT("偷袭！"), AgiT4Check, TEXT("趁其失明抢占先手，成则重创、败则正面接战"), false, true));
		}
		Choices.Add(MakeSimpleChoice(TEXT("暂不惊动，悄然离开"), TEXT(""), (bLocksExitGate && !bConsumedOnServer) ? TEXT("出口仍封锁，试试找找别的路") : TEXT("不计入节点消耗，可稍后折返"), false, false, true));
		return Choices;
	}
	if (IsLanternCode())
	{
		const auto IntCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Intelligence, LanternCodeDecodeBaseRatePct);
		const auto LuckCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Luck, LanternCodeFollowBaseRatePct);
		Choices.Add(MakeCheckChoice(
			TEXT("对照暗号表译码并回灯应答"),
			IntCheck,
			TEXT("是摩斯密码？"),
			true,
			false));
		Choices.Add(MakeCheckChoice(
			TEXT("径直追随最后亮起的矿灯"),
			LuckCheck,
			TEXT("相信直觉没准有好东西"),
			true,
			false));
		Choices.Add(MakeSimpleChoice(
			TEXT("拉下遮光门熄灯静默观察"),
			TEXT("零风险"),
			TEXT("稳妥侦察"),
			false,
			false,
			false));
		Choices.Add(MakeSimpleChoice(TEXT("暂不触碰信号灯，转身离开"), TEXT(""), TEXT("暂时离开"), false, false, true));
		return Choices;
	}
	if (IsKarstMineralSpring())
	{
		const auto ConCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Constitution, DungeonCheckTierTrivialBasePct);
		const auto DexCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Agility, DungeonCheckTierEasyBasePct);
		Choices.Add(MakeCheckChoice(
			TEXT("俯身痛饮岩泉，洗去尘毒"),
			ConCheck,
			TEXT("看起来没啥危险"),
			true,
			false));
		Choices.Add(MakeCheckChoice(
			TEXT("借木勺承接石乳，灌装净水"),
			DexCheck,
			TEXT("尝试将泉水装瓶带走"),
			true,
			false));
		Choices.Add(MakeSimpleChoice(TEXT("暂不饮用，转身离开"), TEXT(""), TEXT("没时间休息了"), false, false, true));
		return Choices;
	}
	if (IsMineSpiritShrine())
	{
		FString FoodDef;
		int64 FoodCount = 0;
		const bool bHasFood = FindCarriedOffering(Model, GetShrineFoodCandidates(), /*bAllowEquipped=*/false, FoodDef, FoodCount);
		const FString FoodBadge = bHasFood
			? FString::Printf(TEXT("消耗：%s ×1（余 %lld）"), *FriendlyItemDisplayName(FoodDef), FoodCount)
			: TEXT("缺少随身食物");
		Choices.Add(MakeSimpleChoice(
			TEXT("供奉一份随身熟食"),
			*FoodBadge,
			TEXT("消耗背包熟食 ×1（不扣仓库）"),
			bHasFood,
			false,
			false,
			bHasFood));

		FString DrinkDef;
		int64 DrinkCount = 0;
		bool bDrinkIsBooze = FindCarriedOffering(Model, GetShrineBoozeCandidates(), /*bAllowEquipped=*/false, DrinkDef, DrinkCount);
		const bool bHasDrink = bDrinkIsBooze || FindCarriedOffering(Model, GetShrineWaterCandidates(), /*bAllowEquipped=*/false, DrinkDef, DrinkCount);
		const FString DrinkBadge = bHasDrink
			? (bDrinkIsBooze
				? FString::Printf(TEXT("美酒加码：%s ×1（余 %lld）"), *FriendlyItemDisplayName(DrinkDef), DrinkCount)
				: FString::Printf(TEXT("消耗：%s ×1（余 %lld）"), *FriendlyItemDisplayName(DrinkDef), DrinkCount))
			: TEXT("缺少随身饮品/酒水");
		Choices.Add(MakeSimpleChoice(
			TEXT("敬献一瓶饮品或美酒"),
			*DrinkBadge,
			TEXT("消耗饮品/美酒 ×1，酒馆美酒加码"),
			bHasDrink,
			false,
			false,
			bHasDrink));

		const int64 TorchCount = CountCarriedItem(Model, TEXT("ue_wooden_torch"), /*bAllowEquipped=*/true);
		const bool bHasTorch = TorchCount > 0;
		const FString TorchBadge = bHasTorch
			? FString::Printf(TEXT("消耗：火把 ×1（余 %lld）"), TorchCount)
			: TEXT("缺少随身火把");
		Choices.Add(MakeSimpleChoice(
			TEXT("献出火把，重燃长明火盆"),
			*TorchBadge,
			TEXT("消耗随身火把 ×1，点燃 3D 体积活火"),
			bHasTorch,
			false,
			false,
			bHasTorch));

		Choices.Add(MakeSimpleChoice(
			TEXT("空手行矿工礼，默念祈祷"),
			TEXT("零消耗"),
			TEXT("无需支付任何物品"),
			false,
			false,
			false,
			true));
		return Choices;
	}
	if (IsCanaryCage())
	{
		const auto WisCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Spirit, DungeonCheckTierEasyBasePct);
		const auto LuckCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Luck, DungeonCheckTierEasyBasePct);
		Choices.Add(MakeCheckChoice(
			TEXT("放飞金丝雀循风探路"),
			WisCheck,
			TEXT("金丝雀没准能带来好消息"),
			true,
			false));
		Choices.Add(MakeCheckChoice(
			TEXT("翻检笼底抽屉与图筒"),
			LuckCheck,
			TEXT("没准能获得点好东西"),
			true,
			false));
		Choices.Add(MakeSimpleChoice(
			TEXT("静听啼鸣辨别风向"),
			TEXT("零风险"),
			TEXT("稳妥侦察"),
			false,
			false,
			false));
		Choices.Add(MakeSimpleChoice(TEXT("暂不打扰，轻步离开"), TEXT(""), TEXT("不计入节点消耗"), false, false, true));
		return Choices;
	}
	if (IsMinersRationCache())
	{
		const auto LuckCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Luck, DungeonCheckTierEasyBasePct);
		Choices.Add(MakeSimpleChoice(
			TEXT("挑旺篝火，热食休整"),
			TEXT(""),
			TEXT("休息一会"),
			true,
			false,
			false));
		Choices.Add(MakeCheckChoice(
			TEXT("借火光翻找箱底夹层"),
			LuckCheck,
			TEXT("找找还有什么留下"),
			true,
			false));
		Choices.Add(MakeSimpleChoice(TEXT("暂不触碰，转身离开"), TEXT(""), TEXT("没时间休息了"), false, false, true));
		return Choices;
	}
	if (IsToxicGasVent())
	{
		const auto ConCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Constitution, DungeonCheckTierStandardBasePct);
		const auto DexCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Agility, DungeonCheckTierEasyBasePct);
		Choices.Add(MakeCheckChoice(
			TEXT("闭气强拧主阀，撬开阀后铁箱"),
			ConCheck,
			TEXT("拧紧阀门顺便看看有啥好东西"),
			true,
			true));
		Choices.Add(MakeCheckChoice(
			TEXT("巧卸旁路螺母，安全泄放"),
			DexCheck,
			TEXT("只处理机关不碰别的"),
			true,
			true));
		Choices.Add(MakeSimpleChoice(
			TEXT("屏息绕行，谨慎离开"),
			TEXT(""),
			(bLocksExitGate && !bConsumedOnServer) ? TEXT("出口仍封锁，试试找找别的路") : TEXT(""),
			false, false, true));
		return Choices;
	}
	if (IsDynamiteMagazine())
	{
		const auto DexCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Agility, DungeonCheckTierStandardBasePct);
		const auto IntCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Intelligence, DungeonCheckTierHardBasePct);
		Choices.Add(MakeCheckChoice(
			TEXT("尝试拆弹，拆离引信与药卷"),
			DexCheck,
			TEXT("没准能获得点好东西"),
			true,
			true));
		Choices.Add(MakeCheckChoice(
			TEXT("定向爆破，控量引爆富矿层"),
			IntCheck,
			TEXT("收益更高但可能会引来麻烦"),
			true,
			true));
		Choices.Add(MakeSimpleChoice(
			TEXT("暂不触碰，谨慎离开"),
			TEXT(""),
			(bLocksExitGate && !bConsumedOnServer) ? TEXT("高危事件未结算前出口仍封锁") : TEXT(""),
			false, false, true));
		return Choices;
	}
	if (IsExposedCrystalVein())
	{
		const auto StrCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Strength, DungeonCheckTierEasyBasePct);
		const auto IntCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Intelligence, DungeonCheckTierEasyBasePct);
		Choices.Add(MakeCheckChoice(
			TEXT("蛮力凿矿，顺晶理切下晶簇"),
			StrCheck,
			TEXT("没准能获得点好东西"),
			true,
			false));
		Choices.Add(MakeCheckChoice(
			TEXT("魔力导流，引出逸散魔力"),
			IntCheck,
			TEXT("尝试恢复魔法值"),
			true,
			false));
		Choices.Add(MakeSimpleChoice(TEXT("不扰矿脉，安静绕行"), TEXT(""), TEXT("多一事不如少一事"), false, false, true));
		return Choices;
	}
	if (IsForemanLedger())
	{
		const auto IntCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Intelligence, DungeonCheckTierStandardBasePct);
		const auto WisCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Spirit, DungeonCheckTierStandardBasePct);
		Choices.Add(MakeCheckChoice(
			TEXT("尝试读读账本"),
			IntCheck,
			TEXT("看看藏了什么好东西"),
			true,
			false));
		Choices.Add(MakeCheckChoice(
			TEXT("精神毁账，撕毁亡魂契约"),
			WisCheck,
			TEXT("强大的精神才能摧毁账本"),
			true,
			true));
		Choices.Add(MakeSimpleChoice(
			TEXT("暴力撕毁账本"),
			TEXT(""),
			TEXT("进入一场艰难的战斗"),
			false,
			true,
			false));
		return Choices;
	}
	if (IsAbandonedOreCart())
	{
		const auto StrCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Strength, DungeonCheckTierEasyBasePct);
		const auto WisCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Spirit, DungeonCheckTierEasyBasePct);
		Choices.Add(MakeCheckChoice(
			TEXT("蛮力撬车，拉出工具箱"),
			StrCheck,
			TEXT("没准能获得点好东西"),
			true,
			false));
		Choices.Add(MakeCheckChoice(
			TEXT("感知查车，辨听异响"),
			WisCheck,
			TEXT("没准能获得点好东西"),
			true,
			false));
		Choices.Add(MakeSimpleChoice(TEXT("绕过矿车，继续前行"), TEXT(""), TEXT("多一事不如少一事"), false, false, true));
		return Choices;
	}
	if (IsEerieMirror())
	{
		const auto WisCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Spirit, EerieMirrorInspectSpiritBaseRatePct);
		float CurSanity = 100.f;
		if (const APawn* Pawn = IsValid(PC) ? PC->GetPawn() : nullptr)
		{
			if (const UFPSSurvivalComponent* Survival = Pawn->FindComponentByClass<UFPSSurvivalComponent>())
			{
				CurSanity = Survival->GetState().Sanity;
			}
		}
		const bool bHasEnoughSanity = (CurSanity >= EerieMirrorInspectMinSanity - 0.01f);
		const int32 RoundedSan = FMath::RoundToInt(CurSanity);

		FDungeonEventChoiceSpec InspectOpt = MakeCheckChoice(
			TEXT("仔细观察"),
			WisCheck,
			TEXT("需要清醒的精神才能发现真相"),
			true,
			false);
		if (!bHasEnoughSanity)
		{
			InspectOpt.CheckBadge = FString::Printf(TEXT("需 SAN ≥ 60（当前 %d）"), RoundedSan);
		}
		InspectOpt.bEnabled = bHasEnoughSanity;
		Choices.Add(MoveTemp(InspectOpt));

		Choices.Add(MakeSimpleChoice(
			TEXT("砸碎镜子"),
			TEXT(""),
			TEXT("进入隐藏首领战「镜中虚影」并封锁房间"),
			false,
			true));

		Choices.Add(MakeSimpleChoice(
			TEXT("直接绕开"),
			TEXT(""),
			TEXT("还是别管了"),
			false,
			false,
			true));
		return Choices;
	}
	if (IsDemonStatue())
	{
		Choices.Add(MakeSimpleChoice(
			TEXT("缔结恶魔战契"),
			TEXT(""),
			TEXT("献祭生命（30%）获得强悍的力量"),
			true,
			true));
		Choices.Add(MakeSimpleChoice(
			TEXT("索取深渊重礼"),
			TEXT(""),
			TEXT("献祭生命（30%）获得珍贵的礼物"),
			true,
			true));
		Choices.Add(MakeSimpleChoice(
			TEXT("拒绝契约，转身离开"),
			TEXT(""),
			TEXT("进入一场艰难的战斗"),
			false,
			true,
			false));
		return Choices;
	}
	if (IsGoddessStatue())
	{
		Choices.Add(MakeSimpleChoice(
			TEXT("祈求战辉赐福"),
			TEXT(""),
			TEXT("获得伤害相关的祝福"),
			true,
			false));
		Choices.Add(MakeSimpleChoice(
			TEXT("祈求圣佑庇护"),
			TEXT(""),
			TEXT("获得防御相关的祝福"),
			true,
			false));
		Choices.Add(MakeSimpleChoice(
			TEXT("祈求狩月灵佑"),
			TEXT(""),
			TEXT("获得续航相关的祝福"),
			true,
			false));
		Choices.Add(MakeSimpleChoice(TEXT("静默行礼离开"), TEXT(""), TEXT("安静离开"), false, false, true));
		return Choices;
	}
	if (IsMysteryChest())
	{
		Choices.Add(MakeSimpleChoice(
			TEXT("打开神秘宝箱"),
			TEXT(""),
			TEXT(""),
			true,
			false));
		Choices.Add(MakeSimpleChoice(TEXT("转身离开"), TEXT(""), TEXT(""), false, false, true));
		return Choices;
	}

	// Supply Pile (冒险者遗物) — 2026-12-11 pilot: standardized choice titles & after-slash subtitles per Excel model.
	{
		const auto DexCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Agility, DungeonCheckTierTrivialBasePct);
		const auto StrCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Strength, DungeonCheckTierEasyBasePct);
		Choices.Add(MakeCheckChoice(
			TEXT("仔细翻找背包与药囊"),
			DexCheck,
			TEXT("没准能获得点好东西"),
			true,
			false));
		Choices.Add(MakeCheckChoice(
			TEXT("撬开铁木箱探查暗格"),
			StrCheck,
			TEXT("没准能获得点好东西"),
			true,
			true));
		Choices.Add(MakeSimpleChoice(TEXT("暂不触碰，转身离开"), TEXT(""), TEXT(""), false, false, true));
		return Choices;
	}
}

bool ADungeonRandomEventNode::FindClearAmbushSpot(
	const FVector& Candidate,
	const APawn* PlayerPawn,
	const TArray<FVector>& UsedSpots,
	FVector& OutFloorPos,
	float CapsuleRadius,
	float CapsuleHalfHeight,
	float MaxDeltaZCm,
	float MaxWalkPathCm,
	const FVector* OverridePlayerPos) const
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return false;
	}

	const FVector ChestLoc = GetActorLocation();
	const bool bHasPlayerPos = IsValid(PlayerPawn) || (OverridePlayerPos != nullptr);
	const FVector PlayerPos = IsValid(PlayerPawn)
		? PlayerPawn->GetActorLocation()
		: (OverridePlayerPos ? *OverridePlayerPos : ChestLoc);
	const FVector PlayerFeet = IsValid(PlayerPawn)
		? PlayerPawn->GetNavAgentLocation()
		: (OverridePlayerPos ? *OverridePlayerPos : ChestLoc);

	if (FVector::Dist2D(Candidate, ChestLoc) < 175.f)
	{
		return false;
	}
	if (bHasPlayerPos && FVector::Dist2D(Candidate, PlayerPos) < 165.f)
	{
		return false;
	}
	for (const FVector& Used : UsedSpots)
	{
		if (FVector::Dist2D(Candidate, Used) < 135.f)
		{
			return false;
		}
	}

	FHitResult FloorHit;
	FCollisionQueryParams FloorQuery(SCENE_QUERY_STAT(MysteryChestAmbushFloor), true);
	FloorQuery.AddIgnoredActor(this);
	if (IsValid(PlayerPawn))
	{
		FloorQuery.AddIgnoredActor(PlayerPawn);
	}
	const FVector TraceStart(Candidate.X, Candidate.Y, Candidate.Z + 140.f);
	const FVector TraceEnd(Candidate.X, Candidate.Y, Candidate.Z - 180.f);
	if (!World->LineTraceSingleByChannel(FloorHit, TraceStart, TraceEnd, ECC_Visibility, FloorQuery) || !FloorHit.bBlockingHit)
	{
		return false;
	}
	if (FloorHit.ImpactNormal.Z < 0.72f
		|| FMath::Abs(FloorHit.ImpactPoint.Z - Candidate.Z) > 95.f
		|| FMath::Abs(FloorHit.ImpactPoint.Z - ChestLoc.Z) > MaxDeltaZCm)
	{
		return false;
	}

	FVector FinalFloor = FloorHit.ImpactPoint;

	// Hard NavMesh reachability gate: verifies contiguous floor connectivity on DefaultNavData (APS_NavigationData-Nurse,
	// 34x184 cm — avoids false stalactite-tip cutouts from 312 cm giant boss RecastNavMesh-BlindSupplicantM07), while exact
	// monster body clearance (e.g. 42x244 cm ForemanZombie) is enforced below via 3D Chaos capsule + 260 cm headroom trace!
	if (UNavigationSystemV1* NavSys = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World))
	{
		ANavigationData* NavData = NavSys->GetDefaultNavDataInstance(FNavigationSystem::DontCreate);
		if (!NavData)
		{
			NavData = NavSys->GetNavDataForProps(FNavAgentProperties(34.f, 184.f), PlayerFeet);
		}
		if (NavData)
		{
			FNavLocation TargetNav;
			const bool bHasTargetNav =
				(bHasPlayerPos && NavSys->ProjectPointToNavigation(PlayerFeet, TargetNav, FVector(120.f, 120.f, 140.f), NavData))
				|| NavSys->ProjectPointToNavigation(ChestLoc, TargetNav, FVector(140.f, 140.f, 140.f), NavData);

			if (bHasTargetNav)
			{
				FNavLocation SpotNav;
				// Tight projection extent (<= 65 cm) prevents snapping across culvert walls or cliff rims!
				if (!NavSys->ProjectPointToNavigation(FinalFloor, SpotNav, FVector(65.f, 65.f, 65.f), NavData))
				{
					return false;
				}
				if (FMath::Abs(SpotNav.Location.Z - FinalFloor.Z) > 55.f
					|| FMath::Abs(SpotNav.Location.Z - ChestLoc.Z) > MaxDeltaZCm)
				{
					return false;
				}
				if (FVector::Dist2D(SpotNav.Location, ChestLoc) < 165.f)
				{
					return false;
				}
				if (bHasPlayerPos && FVector::Dist2D(SpotNav.Location, PlayerPos) < 160.f)
				{
					return false;
				}
				for (const FVector& Used : UsedSpots)
				{
					if (FVector::Dist2D(SpotNav.Location, Used) < 125.f)
					{
						return false;
					}
				}

				FPathFindingQuery PathQuery(this, *NavData, SpotNav.Location, TargetNav.Location, NavData->GetDefaultQueryFilter());
				PathQuery.SetAllowPartialPaths(false);
				const FNavAgentProperties WalkAgentProps(34.f, 184.f);
				const FPathFindingResult PathRes = NavSys->FindPathSync(WalkAgentProps, PathQuery);
				if (!PathRes.IsSuccessful() || !PathRes.Path.IsValid() || PathRes.Path->IsPartial())
				{
					return false;
				}
				if (PathRes.Path->GetLength() > MaxWalkPathCm)
				{
					return false;
				}

				// Re-snap exact floor surface at projected NavMesh XY so feet never float above NavMesh height.
				FHitResult NavFloorHit;
				if (World->LineTraceSingleByChannel(
					NavFloorHit,
					SpotNav.Location + FVector(0.f, 0.f, 90.f),
					SpotNav.Location - FVector(0.f, 0.f, 120.f),
					ECC_Visibility,
					FloorQuery)
					&& NavFloorHit.bBlockingHit
					&& NavFloorHit.ImpactNormal.Z >= 0.72f
					&& FMath::Abs(NavFloorHit.ImpactPoint.Z - SpotNav.Location.Z) <= 55.f)
				{
					FinalFloor = NavFloorHit.ImpactPoint;
				}
				else
				{
					FinalFloor = SpotNav.Location;
				}
			}
		}
	}

	// +16 cm step-able clearance avoids false rejects on 12 cm iron rails/sleepers while strictly catching walls, crates, carts & low decks.
	const FVector CapsuleCenter = FinalFloor + FVector(0.f, 0.f, CapsuleHalfHeight + 16.f);
	FCollisionQueryParams ClearQuery(SCENE_QUERY_STAT(MysteryChestAmbushClear), false);
	ClearQuery.AddIgnoredActor(this);
	if (IsValid(PlayerPawn))
	{
		ClearQuery.AddIgnoredActor(PlayerPawn);
	}
	if (World->OverlapBlockingTestByChannel(CapsuleCenter, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(CapsuleRadius, CapsuleHalfHeight), ClearQuery))
	{
		return false;
	}

	// Explicit vertical headroom trace so 230 cm ForemanZombie never clips low scaffold undersides (e.g. M13 195 cm deck).
	FHitResult HeadHit;
	if (World->LineTraceSingleByChannel(
		HeadHit,
		FinalFloor + FVector(0.f, 0.f, 22.f),
		FinalFloor + FVector(0.f, 0.f, CapsuleHalfHeight * 2.f + 16.f),
		ECC_Visibility,
		FloorQuery)
		&& HeadHit.bBlockingHit)
	{
		return false;
	}

	OutFloorPos = FinalFloor;
	return true;
}

bool ADungeonRandomEventNode::PickAmbushSpotForMember(
	bool bPreferBackSpot,
	float CapsuleRadius,
	float CapsuleHalfHeight,
	const APawn* PlayerPawn,
	const TArray<FVector>& UsedSpots,
	FVector& OutFloorPos,
	FString& OutSourceTag,
	const FVector* OverridePlayerPos) const
{
	const FVector ChestLoc = GetActorLocation();

	// Tier 1: Strictly prefer curated per-room fixed ambush anchors (zero blind radial scatter in special-terrain rooms!)
	if (!AmbushSpawnAnchors.IsEmpty())
	{
		if (bPreferBackSpot)
		{
			float BestDist = -1.f;
			bool bFoundBack = false;
			for (const FVector& Anchor : AmbushSpawnAnchors)
			{
				FVector TestFloor;
				if (FindClearAmbushSpot(Anchor, PlayerPawn, UsedSpots, TestFloor, CapsuleRadius, CapsuleHalfHeight, 135.f, 1950.f, OverridePlayerPos))
				{
					const float D = FVector::Dist2D(TestFloor, ChestLoc);
					if (D >= 220.f && D <= 1150.f && D > BestDist)
					{
						BestDist = D;
						OutFloorPos = TestFloor;
						bFoundBack = true;
					}
				}
			}
			if (bFoundBack)
			{
				OutSourceTag = TEXT("FixedAnchorBack");
				return true;
			}
		}

		for (const FVector& Anchor : AmbushSpawnAnchors)
		{
			if (FindClearAmbushSpot(Anchor, PlayerPawn, UsedSpots, OutFloorPos, CapsuleRadius, CapsuleHalfHeight, 135.f, 1950.f, OverridePlayerPos))
			{
				OutSourceTag = TEXT("FixedAnchor");
				return true;
			}
		}

		// Tier 2: Tight 48 cm micro-jitter around curated fixed anchors (handles co-op players standing directly on an anchor)
		static const FVector2D MicroOffsets[] = {
			FVector2D(48.f, 0.f), FVector2D(-48.f, 0.f), FVector2D(0.f, 48.f), FVector2D(0.f, -48.f)
		};
		for (const FVector& Anchor : AmbushSpawnAnchors)
		{
			for (const FVector2D& Off : MicroOffsets)
			{
				const FVector Jittered = Anchor + FVector(Off.X, Off.Y, 0.f);
				if (FindClearAmbushSpot(Jittered, PlayerPawn, UsedSpots, OutFloorPos, CapsuleRadius, CapsuleHalfHeight, 135.f, 1950.f, OverridePlayerPos))
				{
					OutSourceTag = TEXT("FixedAnchorJitter");
					return true;
				}
			}
		}
	}

	// Tier 3: NavMesh-gated radial fallback (ONLY when no fixed anchors are authored or all fixed anchors are occupied!)
	const float BaseYawRad = FMath::DegreesToRadians(GetActorRotation().Yaw);
	static constexpr float Radii[] = { 265.f, 345.f, 430.f, 220.f };
	static constexpr float AnglesDeg[] = { -55.f, 55.f, 0.f, -105.f, 105.f, -150.f, 150.f, 180.f, -30.f, 30.f, -80.f, 80.f };
	if (bPreferBackSpot)
	{
		float BestDist = -1.f;
		bool bFoundBack = false;
		for (float R : Radii)
		{
			for (float Deg : AnglesDeg)
			{
				const float A = BaseYawRad + FMath::DegreesToRadians(Deg);
				const FVector Cand = ChestLoc + FVector(FMath::Cos(A) * R, FMath::Sin(A) * R, 0.f);
				FVector TestFloor;
				if (FindClearAmbushSpot(Cand, PlayerPawn, UsedSpots, TestFloor, CapsuleRadius, CapsuleHalfHeight, 110.f, 1750.f, OverridePlayerPos))
				{
					const float D = FVector::Dist2D(TestFloor, ChestLoc);
					if (D >= 260.f && D <= 760.f && D > BestDist)
					{
						BestDist = D;
						OutFloorPos = TestFloor;
						bFoundBack = true;
					}
				}
			}
		}
		if (bFoundBack)
		{
			OutSourceTag = TEXT("RadialFallbackBack");
			return true;
		}
	}

	for (float R : Radii)
	{
		for (float Deg : AnglesDeg)
		{
			const float A = BaseYawRad + FMath::DegreesToRadians(Deg);
			const FVector Cand = ChestLoc + FVector(FMath::Cos(A) * R, FMath::Sin(A) * R, 0.f);
			if (FindClearAmbushSpot(Cand, PlayerPawn, UsedSpots, OutFloorPos, CapsuleRadius, CapsuleHalfHeight, 110.f, 1750.f, OverridePlayerPos))
			{
				OutSourceTag = TEXT("RadialFallback");
				return true;
			}
		}
	}

	// Tier 4: Reachable NavMesh ring around player/event (never blind pit fallback!)
	if (UWorld* World = GetWorld())
	{
		if (UNavigationSystemV1* NavSys = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World))
		{
			if (ANavigationData* NavData = NavSys->GetDefaultNavDataInstance(FNavigationSystem::DontCreate))
			{
				const FVector RefPt = IsValid(PlayerPawn)
					? PlayerPawn->GetNavAgentLocation()
					: (OverridePlayerPos ? *OverridePlayerPos : ChestLoc);
				FNavLocation RefNav;
				if (NavSys->ProjectPointToNavigation(RefPt, RefNav, FVector(120.f, 120.f, 140.f), NavData)
					|| NavSys->ProjectPointToNavigation(ChestLoc, RefNav, FVector(140.f, 140.f, 140.f), NavData))
				{
					for (int32 Try = 0; Try < 8; ++Try)
					{
						FNavLocation ReachLoc;
						if (NavSys->GetRandomReachablePointInRadius(RefNav.Location, 360.f, ReachLoc, NavData))
						{
							if (FVector::Dist2D(ReachLoc.Location, ChestLoc) >= 150.f)
							{
								OutFloorPos = ReachLoc.Location;
								OutSourceTag = TEXT("NavReachableEmergency");
								return true;
							}
						}
					}
				}
			}
		}
	}

	return false;
}

FString ADungeonRandomEventNode::AuditAmbushSpawnsJson() const
{
	const FVector ChestLoc = GetActorLocation();
	const FVector Fwd = GetActorForwardVector().GetSafeNormal2D();
	const FVector SimPlayerPos = ChestLoc + (Fwd.IsNearlyZero() ? FVector::ForwardVector : Fwd) * 145.f;

	int32 AnchorsTotal = AmbushSpawnAnchors.Num();
	int32 AnchorsValidMiner = 0;
	int32 AnchorsValidForeman = 0;
	TArray<FString> FailedAnchors;

	const TArray<FVector> EmptyUsed;
	for (int32 i = 0; i < AmbushSpawnAnchors.Num(); ++i)
	{
		FVector FloorM, FloorF;
		const bool bOkM = FindClearAmbushSpot(AmbushSpawnAnchors[i], nullptr, EmptyUsed, FloorM, 34.f, 90.f, 135.f, 1950.f, &SimPlayerPos);
		const bool bOkF = FindClearAmbushSpot(AmbushSpawnAnchors[i], nullptr, EmptyUsed, FloorF, 42.f, 122.f, 135.f, 1950.f, &SimPlayerPos);
		if (bOkM) { ++AnchorsValidMiner; }
		if (bOkF) { ++AnchorsValidForeman; }
		if (!bOkM || !bOkF)
		{
			FailedAnchors.Add(FString::Printf(TEXT("A%d(M=%d,F=%d,loc=%.0f,%.0f,%.0f)"),
				i, bOkM ? 1 : 0, bOkF ? 1 : 0, AmbushSpawnAnchors[i].X, AmbushSpawnAnchors[i].Y, AmbushSpawnAnchors[i].Z));
		}
	}

	auto SimSquad = [&](bool bEliteForeman, int32& OutPlaced, int32& OutFixedOnly, TArray<FString>& OutSources)
	{
		TArray<FVector> Used;
		OutPlaced = 0;
		OutFixedOnly = 0;
		for (int32 i = 0; i < 3; ++i)
		{
			const bool bForeman = bEliteForeman && (i == 0);
			const bool bBack = (!bEliteForeman && i == 2) || bForeman;
			const float CapR = bForeman ? 42.f : 34.f;
			const float CapH = bForeman ? 122.f : 90.f;
			FVector Spot;
			FString Src;
			if (PickAmbushSpotForMember(bBack, CapR, CapH, nullptr, Used, Spot, Src, &SimPlayerPos))
			{
				Used.Add(Spot);
				++OutPlaced;
				if (Src.StartsWith(TEXT("FixedAnchor")))
				{
					++OutFixedOnly;
				}
				OutSources.Add(Src);
			}
			else
			{
				OutSources.Add(TEXT("FAILED"));
			}
		}
	};

	int32 NormPlaced = 0, NormFixed = 0, ElitePlaced = 0, EliteFixed = 0;
	TArray<FString> NormSrc, EliteSrc;
	SimSquad(false, NormPlaced, NormFixed, NormSrc);
	SimSquad(true, ElitePlaced, EliteFixed, EliteSrc);

	const bool bPass = (AnchorsTotal >= 5) && (AnchorsValidMiner == AnchorsTotal) && (AnchorsValidForeman == AnchorsTotal)
		&& (NormPlaced == 3) && (NormFixed == 3) && (ElitePlaced == 3) && (EliteFixed == 3);

	bool bHasLiveNav = false;
	if (UWorld* World = GetWorld())
	{
		if (UNavigationSystemV1* NavSys = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World))
		{
			ANavigationData* NavData = NavSys->GetNavDataForProps(FNavAgentProperties(34.f, 180.f), SimPlayerPos);
			if (!NavData) { NavData = NavSys->GetDefaultNavDataInstance(FNavigationSystem::DontCreate); }
			if (NavData)
			{
				FNavLocation DummyNav;
				bHasLiveNav = NavSys->ProjectPointToNavigation(SimPlayerPos, DummyNav, FVector(120.f, 120.f, 140.f), NavData)
					|| NavSys->ProjectPointToNavigation(ChestLoc, DummyNav, FVector(140.f, 140.f, 140.f), NavData);
			}
		}
	}

	return FString::Printf(
		TEXT("{\"room\":\"%s\",\"event\":\"%s\",\"live_nav\":%s,\"anchors_total\":%d,\"anchors_valid_miner\":%d,\"anchors_valid_foreman\":%d,\"normal_placed\":%d,\"normal_fixed\":%d,\"elite_placed\":%d,\"elite_fixed\":%d,\"normal_sources\":\"%s\",\"elite_sources\":\"%s\",\"failed_anchors\":\"%s\",\"pass\":%s}"),
		*RoomCode, *EventId.ToString(), bHasLiveNav ? TEXT("true") : TEXT("false"),
		AnchorsTotal, AnchorsValidMiner, AnchorsValidForeman,
		NormPlaced, NormFixed, ElitePlaced, EliteFixed,
		*FString::Join(NormSrc, TEXT(",")),
		*FString::Join(EliteSrc, TEXT(",")),
		*FString::Join(FailedAnchors, TEXT(";")),
		bPass ? TEXT("true") : TEXT("false"));
}

bool ADungeonRandomEventNode::ForceBuildNavMeshForQA(UObject* WorldContext, FVector Center, FVector Extent)
{
#if WITH_EDITOR
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContext, EGetWorldErrorMode::ReturnNull) : nullptr;
	if (!World)
	{
		return false;
	}
	ANavMeshBoundsVolume* Volume = nullptr;
	for (TActorIterator<ANavMeshBoundsVolume> It(World); It; ++It)
	{
		if (It->ActorHasTag(TEXT("AmbushQANavigation")))
		{
			Volume = *It;
			break;
		}
	}
	if (!Volume)
	{
		Volume = World->SpawnActor<ANavMeshBoundsVolume>();
	}
	if (!Volume)
	{
		return false;
	}
	Volume->Tags.AddUnique(TEXT("AmbushQANavigation"));
	Volume->SetActorLabel(TEXT("AmbushQANavigation"));
	Volume->SupportedAgents = FNavAgentSelector();
	Volume->SupportedAgents.MarkInitialized();
	if (!Volume->Brush)
	{
		Volume->Brush = NewObject<UModel>(Volume, NAME_None, RF_Transactional);
		Volume->Brush->Initialize(Volume, false);
		Volume->Brush->Polys = NewObject<UPolys>(Volume->Brush, NAME_None, RF_Transactional);
		Volume->GetBrushComponent()->Brush = Volume->Brush;
	}
	UCubeBuilder* Cube = NewObject<UCubeBuilder>(Volume);
	Cube->X = Extent.X * 2.0;
	Cube->Y = Extent.Y * 2.0;
	Cube->Z = Extent.Z * 2.0;
	if (!Cube->Build(World, Volume))
	{
		return false;
	}
	Volume->GetBrushComponent()->BuildSimpleBrushCollision();
	Volume->SetActorLocation(Center);
	Volume->ReregisterAllComponents();
	if (!FNavigationSystem::GetCurrent<UNavigationSystemV1>(World))
	{
		FNavigationSystem::AddNavigationSystemToWorld(*World, FNavigationSystemRunMode::EditorMode);
	}
	if (UNavigationSystemV1* NavSys = FNavigationSystem::GetCurrent<UNavigationSystemV1>(World))
	{
		NavSys->RemoveNavigationBuildLock(
			ENavigationBuildLock::NoUpdateInEditor
			| ENavigationBuildLock::InitialLock
			| ENavigationBuildLock::Custom
			| ENavigationBuildLock::AsyncLoadLock);
		NavSys->OnNavigationBoundsUpdated(Volume);
		NavSys->Build();
		// Pump navigation ticks briefly so dynamic Recast/APS tiles finalize immediately in headless Python
		for (int32 TickIdx = 0; TickIdx < 60 && NavSys->IsNavigationBeingBuilt(World); ++TickIdx)
		{
			NavSys->Tick(0.05f);
			FPlatformProcess::Sleep(0.01f);
		}
		return true;
	}
#endif
	return false;
}

bool ADungeonRandomEventNode::TestProbeAmbushSpotForQA(FVector WorldProbe, bool bAsForeman) const
{
	const FVector ChestLoc = GetActorLocation();
	const FVector Fwd = GetActorForwardVector().GetSafeNormal2D();
	const FVector SimPlayerPos = ChestLoc + (Fwd.IsNearlyZero() ? FVector::ForwardVector : Fwd) * 145.f;
	const TArray<FVector> EmptyUsed;
	FVector OutFloor;
	return FindClearAmbushSpot(
		WorldProbe,
		nullptr,
		EmptyUsed,
		OutFloor,
		bAsForeman ? 42.f : 34.f,
		bAsForeman ? 122.f : 90.f,
		125.f,
		1950.f,
		&SimPlayerPos);
}

int32 ADungeonRandomEventNode::SpawnAmbushSquad(APawn* PlayerPawn, bool bEliteForeman, bool bLightSquad, bool bOreSpiderSquad, bool bResearcherSquad)
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World || !IsValid(PlayerPawn))
	{
		return 0;
	}

	const FVector ChestLoc = GetActorLocation();
	const float BaseYawRad = FMath::DegreesToRadians(GetActorRotation().Yaw);

	// Squad presets:
	// - Researcher: 1 BlueCrystalResearcher (40x96cm capsule, elite ambush for ExposedCrystalVein)
	// - OreSpider: 1 BlueCrystalOreSpider (60cm capsule, safe in transition rooms!)
	// - EliteForeman: 1 ForemanZombie + 2 MinerZombie
	// - Light: 2 MinerZombie
	// - Normal/Lantern: 2 MinerZombie + 1 LanternMinerZombie
	TArray<UClass*> SquadClasses;
	if (bResearcherSquad)
	{
		SquadClasses = { ABlueCrystalResearcher::StaticClass() };
	}
	else if (bOreSpiderSquad)
	{
		SquadClasses = { ABlueCrystalOreSpider::StaticClass() };
	}
	else if (bEliteForeman)
	{
		SquadClasses = { AForemanZombie::StaticClass(), AMinerZombie::StaticClass(), AMinerZombie::StaticClass() };
	}
	else if (bLightSquad)
	{
		SquadClasses = { AMinerZombie::StaticClass(), AMinerZombie::StaticClass() };
	}
	else
	{
		SquadClasses = { AMinerZombie::StaticClass(), AMinerZombie::StaticClass(), ALanternMinerZombie::StaticClass() };
	}

	TArray<FVector> UsedSpots;
	TArray<AActor*> SpawnedList;
	int32 SpawnedCount = 0;

	for (int32 i = 0; i < SquadClasses.Num(); ++i)
	{
		const bool bIsForeman = (SquadClasses[i] == AForemanZombie::StaticClass());
		const bool bIsSpider = (SquadClasses[i] == ABlueCrystalOreSpider::StaticClass());
		const bool bIsResearcher = (SquadClasses[i] == ABlueCrystalResearcher::StaticClass());
		const bool bIsLantern = (SquadClasses[i] == ALanternMinerZombie::StaticClass());
		const bool bPreferBackSpot = bIsLantern || (!bEliteForeman && i == 2) || bIsForeman || bIsSpider || bIsResearcher;
		const float CapR = bIsSpider ? 60.f : ((bIsForeman) ? 42.f : (bIsResearcher ? 40.f : 34.f));
		const float CapH = bIsSpider ? 80.f : (bIsForeman ? 122.f : (bIsResearcher ? 96.f : 90.f));

		FVector FloorPos = FVector::ZeroVector;
		FString SourceTag;
		bool bFound = PickAmbushSpotForMember(bPreferBackSpot, CapR, CapH, PlayerPawn, UsedSpots, FloorPos, SourceTag);

		if (!bFound)
		{
			if (!AmbushSpawnAnchors.IsEmpty())
			{
				FloorPos = AmbushSpawnAnchors[i % AmbushSpawnAnchors.Num()];
				SourceTag = TEXT("AuthoredAnchorLastResort");
			}
			else
			{
				const float FallbackAng = BaseYawRad + FMath::DegreesToRadians((i - 1) * 52.f);
				FloorPos = ChestLoc + FVector(FMath::Cos(FallbackAng) * 235.f, FMath::Sin(FallbackAng) * 235.f, 0.f);
				SourceTag = TEXT("GeometricLastResort");
			}
		}

		UsedSpots.Add(FloorPos);
		const float HalfHeightZ = bIsSpider ? 82.f : (bIsForeman ? 120.f : (bIsResearcher ? 98.f : 94.f));
		const FVector SpawnLoc = FloorPos + FVector(0.f, 0.f, HalfHeightZ);
		const FVector ToPlayer = PlayerPawn->GetActorLocation() - SpawnLoc;
		const FRotator FacePlayer(0.f, ToPlayer.Rotation().Yaw, 0.f);

		FActorSpawnParameters SP;
		SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;

		if (AMinerZombie* Monster = Cast<AMinerZombie>(World->SpawnActor<AActor>(SquadClasses[i], SpawnLoc, FacePlayer, SP)))
		{
			Monster->SpawnPosition = SpawnLoc;
			Monster->Tags.AddUnique(TEXT("DungeonEvent.AmbushMonster"));
			if (AForemanZombie* Foreman = Cast<AForemanZombie>(Monster))
			{
				Foreman->SetSafeRoomSummonAnchors(AmbushSpawnAnchors);
			}
			if (!Monster->GetController())
			{
				Monster->SpawnDefaultController();
			}
			if (auto* AI = Cast<AMonsterAIController>(Monster->GetController()))
			{
				AI->SetEncounterTarget(PlayerPawn);
				AI->UpdateKnowledge();
			}
			SpawnedList.Add(Monster);
			++SpawnedCount;
		}
	}

	if (SpawnedCount != SquadClasses.Num() || SpawnedList.ContainsByPredicate([](AActor* Member){ return !IsValid(Member); }))
	{
		for (AActor* Member : SpawnedList) if (IsValid(Member)) Member->Destroy();
		return 0;
	}
	for (AActor* Member : SpawnedList) SpawnedAmbushMonsters.Add(Member);

	UE_LOG(LogTemp, Display, TEXT("[DungeonRandomEvent] %s ambush spawned %d/%d monsters in room=%s (authoredAnchors=%d)"),
		bEliteForeman ? TEXT("EliteForeman") : (bLightSquad ? TEXT("LightMiner") : TEXT("NormalMiner")),
		SpawnedCount, SquadClasses.Num(), *RoomCode, AmbushSpawnAnchors.Num());
	return SpawnedCount;
}

TArray<AActor*> ADungeonRandomEventNode::SpawnDemonRefusalSquad(APawn* PlayerPawn)
{
	// Demon Statue «拒绝契约» forced encounter: DemonRefusalMinerCount miners seal the room.
	// Reuses the standard miner capsule envelope (34 x 90) so the authored ambush anchors stay valid.
	TArray<AActor*> SpawnedList;
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World || !IsValid(PlayerPawn))
	{
		return SpawnedList;
	}

	const FVector NodeLoc = GetActorLocation();
	const float BaseYawRad = FMath::DegreesToRadians(GetActorRotation().Yaw);

	TArray<FVector> UsedSpots;
	for (int32 i = 0; i < DemonRefusalMinerCount; ++i)
	{
		const bool bPreferBackSpot = (i == 0);
		FVector FloorPos = FVector::ZeroVector;
		FString SourceTag;
		bool bFound = PickAmbushSpotForMember(bPreferBackSpot, 34.f, 90.f, PlayerPawn, UsedSpots, FloorPos, SourceTag);
		if (!bFound)
		{
			if (!AmbushSpawnAnchors.IsEmpty())
			{
				FloorPos = AmbushSpawnAnchors[i % AmbushSpawnAnchors.Num()];
				SourceTag = TEXT("AuthoredAnchorLastResort");
			}
			else
			{
				const float FallbackAng = BaseYawRad + FMath::DegreesToRadians((i - 0.5f) * 70.f);
				FloorPos = NodeLoc + FVector(FMath::Cos(FallbackAng) * 235.f, FMath::Sin(FallbackAng) * 235.f, 0.f);
				SourceTag = TEXT("GeometricLastResort");
			}
		}

		UsedSpots.Add(FloorPos);
		const FVector SpawnLoc = FloorPos + FVector(0.f, 0.f, 94.f);
		const FVector ToPlayer = PlayerPawn->GetActorLocation() - SpawnLoc;
		const FRotator FacePlayer(0.f, ToPlayer.Rotation().Yaw, 0.f);

		FActorSpawnParameters SP;
		SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;

		if (AMinerZombie* Monster = Cast<AMinerZombie>(
			World->SpawnActor<AActor>(AMinerZombie::StaticClass(), SpawnLoc, FacePlayer, SP)))
		{
			Monster->SpawnPosition = SpawnLoc;
			Monster->Tags.AddUnique(TEXT("DungeonEvent.AmbushMonster"));
			Monster->Tags.AddUnique(TEXT("DungeonEvent.DemonRefusalFight"));
			if (!Monster->GetController())
			{
				Monster->SpawnDefaultController();
			}
			if (auto* AI = Cast<AMonsterAIController>(Monster->GetController()))
			{
				AI->SetEncounterTarget(PlayerPawn);
				AI->UpdateKnowledge();
			}
			SpawnedAmbushMonsters.Add(Monster);
			SpawnedList.Add(Monster);
		}
	}

	UE_LOG(LogTemp, Display, TEXT("[DungeonRandomEvent] DemonStatue refusal spawned %d/%d miners in room=%s"),
		SpawnedList.Num(), DemonRefusalMinerCount, *RoomCode);
	return SpawnedList;
}

AMirrorPhantomBoss* ADungeonRandomEventNode::SpawnMirrorPhantomBoss(APawn* PlayerPawn)
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World || !IsValid(PlayerPawn))
	{
		return nullptr;
	}

	// Pick a clean floor-snapped spawn spot right in front of the shattered mirror (+X forward) so the shadow steps straight out of the broken glass!
	const FVector FrontCand = GetActorLocation() + GetActorForwardVector() * 145.f;
	FVector FloorPos = FrontCand;
	FString SourceTag = TEXT("MirrorFront");
	TArray<FVector> UsedSpots;
	if (!FindClearAmbushSpot(FrontCand, PlayerPawn, UsedSpots, FloorPos, 34.f, 92.f))
	{
		if (!PickAmbushSpotForMember(false, 34.f, 92.f, PlayerPawn, UsedSpots, FloorPos, SourceTag))
		{
			if (!AmbushSpawnAnchors.IsEmpty())
			{
				FloorPos = AmbushSpawnAnchors[0];
				SourceTag = TEXT("AuthoredAnchorLastResort");
			}
			else
			{
				FHitResult FloorHit;
				FCollisionQueryParams Q(SCENE_QUERY_STAT(MirrorPhantomSpawnFloor), true, this);
				if (World->LineTraceSingleByChannel(FloorHit, FrontCand + FVector(0.f, 0.f, 160.f), FrontCand - FVector(0.f, 0.f, 240.f), ECC_Visibility, Q))
				{
					FloorPos = FloorHit.ImpactPoint;
				}
				else
				{
					FloorPos = GetActorLocation() + GetActorForwardVector() * 115.f;
				}
				SourceTag = TEXT("MirrorFrontDirectFallback");
			}
		}
	}

	const FVector SpawnLoc = FloorPos + FVector(0.f, 0.f, 94.f);
	const FVector ToPlayer = (PlayerPawn->GetActorLocation() - SpawnLoc).GetSafeNormal2D();
	const FRotator FacePlayer(0.f, ToPlayer.IsNearlyZero() ? GetActorRotation().Yaw : ToPlayer.Rotation().Yaw, 0.f);
	const FTransform SpawnTf(FacePlayer, SpawnLoc);

	AMirrorPhantomBoss* Boss = World->SpawnActorDeferred<AMirrorPhantomBoss>(
		AMirrorPhantomBoss::StaticClass(),
		SpawnTf,
		nullptr,
		nullptr,
		ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn);
	if (!Boss)
	{
		UE_LOG(LogTemp, Error, TEXT("[DungeonRandomEvent] Failed to spawn AMirrorPhantomBoss in room=%s"), *RoomCode);
		return nullptr;
	}

	Boss->Home = SpawnLoc;
	Boss->Tags.AddUnique(TEXT("DungeonEvent.AmbushMonster"));
	Boss->Tags.AddUnique(TEXT("DungeonEvent.MirrorPhantomBoss"));
	Boss->ConfigureFromPlayer(PlayerPawn);
	Boss->FinishSpawning(SpawnTf);

	if (!Boss->GetController())
	{
		Boss->SpawnDefaultController();
	}
	if (auto* AI = Cast<AMonsterAIController>(Boss->GetController()))
	{
		AI->SetEncounterTarget(PlayerPawn);
		AI->UpdateKnowledge();
	}
	SpawnedAmbushMonsters.Add(Boss);

	UE_LOG(LogTemp, Display, TEXT("[DungeonRandomEvent] EerieMirror shattered & spawned Boss AMirrorPhantomBoss in room=%s (source=%s pos=(%.0f,%.0f,%.0f) maxHp=%.0f)"),
		*RoomCode, *SourceTag, SpawnLoc.X, SpawnLoc.Y, SpawnLoc.Z, Boss->MaxHealth);
	return Boss;
}

FDungeonEventResolution ADungeonRandomEventNode::ResolveChoiceOnAuthority(APlayerController* PC, int32 ChoiceIndex)
{
	FDungeonEventResolution Result;
	if (!HasAuthority() || !IsValid(PC) || PC->GetWorld() != GetWorld() || bResolvingChoice || IsActorBeingDestroyed())
	{
		return Result;
	}
	TGuardValue<bool> ResolveGuard(bResolvingChoice, true);

	const bool bChest = IsMysteryChest();
	const bool bGoddess = IsGoddessStatue();
	const bool bDemon = IsDemonStatue();
	const bool bCart = IsAbandonedOreCart();
	const bool bLedger = IsForemanLedger();
	const bool bCrystal = IsExposedCrystalVein();
	const bool bDynamite = IsDynamiteMagazine();
	const bool bToxicGas = IsToxicGasVent();
	const bool bRationCache = IsMinersRationCache();
	const bool bCanaryCage = IsCanaryCage();
	const bool bSpiritShrine = IsMineSpiritShrine();
	const bool bKarstSpring = IsKarstMineralSpring();
	const bool bLanternCode = IsLanternCode();
	const bool bEerieMirror = IsEerieMirror();
	const bool bWanderingWatcher = IsWanderingWatcher();
	const bool bEerieGlowDeadTree = IsEerieGlowDeadTree();
	const bool bGhostRose = IsGhostRose();
	const bool bSupplyPile = IsSupplyPile();
	if (bEerieGlowDeadTree || bGhostRose)
	{
		// Deferred-options placeholders (eerieGlowDeadTree / ghostRose): never consume or mutate state.
		Result.bConsumed = false;
		return Result;
	}
	if (!bChest && !bGoddess && !bDemon && !bCart && !bLedger && !bCrystal && !bDynamite
		&& !bToxicGas && !bRationCache && !bCanaryCage && !bSpiritShrine && !bKarstSpring
		&& !bLanternCode && !bEerieMirror && !bWanderingWatcher && !bSupplyPile) return Result;

	const int32 ActionCount = bSpiritShrine ? 4 : ((bDemon || bLedger || bGoddess || bCanaryCage || bLanternCode || bWanderingWatcher) ? 3 : (bChest ? 1 : 2));
	if (ChoiceIndex < 0 || ChoiceIndex >= ActionCount)
	{
		Result.bConsumed = false;
		return Result;
	}

	APawn* Pawn = PC->GetPawn();
	if (!IsValid(Pawn) || Pawn->GetController() != PC || !IsWithinInteractRange(Pawn)
		|| (UDungeonRoomSubsystem::Supports(GetWorld()) && !UDungeonRoomSubsystem::IsDungeonPawn(Pawn)))
	{
		return Result;
	}

	UFPSCombatHealthComponent* Health = Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
	if (!Health || Health->IsDead())
	{
		return Result;
	}

	UColdSteelStatusModel* Model = ColdSteelAuthority::ForPawn(Pawn);
	AColdSteelPlayerState* Guest = PC->IsLocalController() ? nullptr : PC->GetPlayerState<AColdSteelPlayerState>();
	// During admission/respawn the guest shadow may be absent or still attached to the previous pawn.
	// A remote request must never read or write the listen host's GameInstance profile.
	const auto* PlayerState = PC->GetPlayerState<AColdSteelPlayerState>();
	if (!IsValid(Model) || Model->RuntimePawn() != Pawn || Model->IsCampfireInventoryPending()
		|| (PlayerState && PlayerState->RoomTransferToken.IsValid())
		|| Model->IsStagingNetworkContainer() || Model->HasUnconfirmedTransactionSave()
		|| (!PC->IsLocalController() && (!IsValid(Guest) || Guest->GetShadowModel() != Model
			|| !Model->IsNetShadowProfile() || Guest->CampfireGuestSlot().IsEmpty())))
	{
		Result.ResultNarrative = TEXT("档案暂未就绪，请稍后重试。");
		Result.SummaryBadge = TEXT("未结算");
		return Result;
	}

	if (IsCompletedFor(PC))
	{
		Result.bConsumed = true;
		Result.OutcomeType = EDungeonEventOutcomeType::None;
		Result.ResultNarrative = bWanderingWatcher
			? TEXT("庭院石板上只余下散落的冷青灯屑与断链痕迹，那道盲目徘徊的巨影已然迎战或倒下。")
			: (bLanternCode
			? TEXT("信号灯桩上的黑铁遮光门已紧紧合拢，透镜余温尽散，只余下风化石板上静止的旧矿队暗号记号。")
			: (bKarstSpring
			? TEXT("钙华石盆里的泉水重归平静，只有钟乳石尖仍沿着微湿的岩棱滴落细碎水珠，留下一室清凉湿润的回响。")
			: (bSpiritShrine
			? (bShrineBrazierLit
				? TEXT("地灵供龛右侧的铁火盆正燃着温暖的长明火，老矿神铜像在跳动火光中静默守护着这条深井矿道。")
				: TEXT("这座矿道地灵供龛已经受领了你的供奉，雕石供案前弥漫着安宁沉静的地脉微息。"))
			: (bCanaryCage
			? TEXT("黄铜鸟笼的小门已然敞开，金丝雀循着前方矿风振翅远去，只余下笼底清理干净的巡检残图。")
			: (bRationCache
			? TEXT("这处矿工补给篝火箱的干粮与暗格已被取用整理妥当，只剩石圈里的余火静静跳动。")
			: (bToxicGas
			? TEXT("这座毒气泄压阀的压力表指针已落回安全区，刺鼻硫磺毒瘴也已彻底平息。")
			: (bDynamite
				? (bDynamiteDetonated
					? TEXT("这座炸药储藏库已在剧烈爆炸中彻底化为灰烬，原地只剩焦黑烟痕。")
					: TEXT("这架炸药储藏库的引信已被彻底拆封隔离，再也不会突然引爆。"))
				: (bCrystal
					? TEXT("这簇裸露晶矿脉的精纯魔力已经耗散，只剩下黯淡的碎岩与残晶。")
					: (bLedger
						? TEXT("工头的黑账本已被锁链重新合拢，纸页间再无低语传出。")
						: (bCart
							? TEXT("这辆脱轨的矿车已经被彻底翻查过，只剩下些散落碎矿。")
							: (bDemon
								? TEXT("这座恶魔雕像的血石圣杯已黯淡无光，深渊契约早已缔结完毕。")
								: (bEerieMirror
									? (bMirrorShattered
										? TEXT("这面华丽的哥特落地镜已被砸得支离破碎，只余下挂在雕花木框边缘的残缺镜片与散落一地的碎玻璃。")
										: TEXT("诡异的落地镜已恢复一片死寂的灰雾，镜面深处不再有异样的黑影浮现。"))
									: (bGoddess
									? TEXT("这座古老女神像的圣辉已经消散，神佑之力早已赐予了前来祈祷的旅人。")
									: (bChest
										? TEXT("这只神秘宝箱已经被开启，里面空空如也。")
										: TEXT("这堆冒险者遗物已经被仔细搜寻过，里面只剩下些风化的碎布与空瓶。")))))))))))))));
		Result.SummaryBadge = GetInteractVerb(/*bCanAct=*/false);
		return Result;
	}

	const FString PlayerKey = BuildPlayerCompletionKey(PC);
	const uint32 EventSalt = bGhostRose ? 13219u : bEerieGlowDeadTree ? 12959u : bWanderingWatcher ? 8191u : bEerieMirror ? 1759u : bChest ? 541u : (bGoddess ? 997u : (bDemon ? 1483u : (bCart ? 2027u : (bLedger ? 2659u : (bCrystal ? 3217u : (bDynamite ? 3823u : (bToxicGas ? 4421u : (bRationCache ? 5003u : (bCanaryCage ? 5641u : (bSpiritShrine ? 6217u : (bKarstSpring ? 6841u : (bLanternCode ? 7457u : 131u))))))))))));
	const uint32 RollSeed = HashCombine(
		HashCombine(static_cast<uint32>(EventSeed), GetTypeHash(RoomCode)),
		HashCombine(GetTypeHash(PlayerKey), static_cast<uint32>(ChoiceIndex * 7919) + EventSalt));
	FRandomStream Rng(static_cast<int32>(RollSeed));
	const float Roll = Rng.FRand();

	TArray<TPair<FString, int64>> Loot;
	FName BlessingBuffId = NAME_None;
	TMap<FName, float> BlessingEffects;
	float StatusDurationSec = GoddessBlessDurationSec;
	int32 EventCheckBuffCharges = 0;
	bool bDemonApplyWarPact = false;
	bool bDemonRefusalFight = false;
	bool bEliteAmbush = false;
	bool bLightAmbush = false;
	bool bOreSpiderAmbush = false;
	bool bResearcherAmbush = false;
	bool bMirrorPhantomBossFight = false;
	bool bWanderingWatcherFrenziedFight = false;
	bool bWanderingWatcherEyelessFight = false;
	bool bWanderingWatcherAmbushSuccess = false;
	AChainWatcherMonster* TransformedWatcher = nullptr;
	bool bShatterEerieMirror = false;
	bool bTriggerDynamiteBlast = false;
	bool bTriggerToxicGasLeak = false;
	bool bStokeCampfire = false;
	bool bIgniteShrineBrazier = false;
	FString Offering;
	int64 OfferingQuantity = 1;
	bool bAllowEquippedOffering = false;
	int32 RevealMapDepth = 0;
	float RestoreHealthMaxRatio = 0.f;
	float RestoreManaMaxRatio = 0.f;
	float RestoreHydrationAmount = 0.f;
	float RestoreSanityAmount = 0.f;
	float RestoreSanityMaxRatio = 0.f;
	float DrainSanityAmount = 0.f;
	bool bClearPoison = false;
	float TrapTrueDamageRatio = TrapMaxHealthTrueDamageRatio;
	FString CustomTrapNarrative;
	FString CustomTrapBadge;
	FString CustomAmbushNarrative;
	FString CustomAmbushBadge;
	bool bConsumeCheckCharge = false;
	auto RollEventCheck = [&](EDungeonCheckAttribute Attribute, double BaseRate, FRandomStream& Stream)
	{
		// The const overload rolls without spending a charge before the reward can be committed.
		const auto Check = DungeonAttributeCheck::ExecuteRoll(static_cast<const UColdSteelStatusModel*>(Model), Attribute, BaseRate, Stream);
		bConsumeCheckCharge = Check.Preview.EventBuffBonusPct > 0.0;
		return Check;
	};
	auto NotSettled = []()
	{
		FDungeonEventResolution Failure;
		Failure.ResultNarrative = TEXT("本次结算未能保存，请稍后重试。");
		Failure.SummaryBadge = TEXT("未结算 · 可重试");
		return Failure;
	};
	float ManaCost = 0.f;
	auto CommitEventProfile = [&](bool bClaim) -> bool
	{
		// ApplyTrueDamage already synchronizes live state, including death/revive callbacks.
		if (Model->RuntimePawn() != Pawn || Pawn->GetController() != PC) return false;
		if (Result.TrueDamageDealt <= 0.f) Model->SyncRuntime();
		FColdSteelProfile State = Model->Snapshot();
		const FName Claim = bClaim && !State.DungeonRun.RunId.IsEmpty() ? GetClaimKey() : NAME_None;
		if (!Offering.IsEmpty() && !StageCarriedOffering(State, Offering, bAllowEquippedOffering, OfferingQuantity)) return false;
		if (bConsumeCheckCharge && !UColdSteelStatusModel::StageDungeonCheckCharge(State)) return false;
		if (!BlessingBuffId.IsNone())
		{
			UColdSteelStatusModel::StageDungeonBuff(State, BlessingBuffId, BlessingEffects,
				EventCheckBuffCharges > 0 ? 0.f : StatusDurationSec, EventCheckBuffCharges);
		}
		if (RestoreHealthMaxRatio > 0.f && !Health->IsDead())
		{
			const float Gain = FMath::Max(1.f, FMath::RoundToFloat(Health->MaxHealth * RestoreHealthMaxRatio));
			State.Health = FMath::Min(Health->MaxHealth, Health->Health + Gain);
		}
		if (RestoreManaMaxRatio > 0.f)
		{
			const float MaxMana = static_cast<float>(UColdSteelStatusModel::ResourceMaximum(State, true));
			State.Mana = FMath::Min(MaxMana, State.Mana + FMath::Max(1.f, FMath::RoundToFloat(MaxMana * RestoreManaMaxRatio)));
		}
		State.Mana = FMath::Max(0.f, State.Mana - ManaCost);
		// ApplyColdSteelProfile restores these only after a successful save, including depletion
		// notifications. A rejected reward must not mutate live vitals.
		auto& Survival = State.Survival;
		Survival.Hydration = FMath::Clamp(Survival.Hydration + RestoreHydrationAmount, 0.f, Survival.MaxHydration);
		Survival.Sanity = FMath::Clamp(Survival.Sanity + RestoreSanityAmount + Survival.MaxSanity * RestoreSanityMaxRatio
			- DrainSanityAmount, 0.f, Survival.MaxSanity);
		if (RestoreHydrationAmount > 0.f && !Survival.IsDeprived()) Survival.DeprivationSeconds = 0.f;
		if (!Model->CommitDungeonEvent(MoveTemp(State), Claim, Loot, GetActorLocation(), Guest)) return false;
		if (bConsumeCheckCharge || !BlessingBuffId.IsNone()) Model->SyncDungeonBattleTiles();
		if (RestoreHealthMaxRatio > 0.f || RestoreHydrationAmount > 0.f || RestoreSanityAmount > 0.f
			|| RestoreSanityMaxRatio > 0.f || DrainSanityAmount > 0.f) Pawn->ForceNetUpdate();
		if (Guest) Guest->NotifyWarehouseUpgradeCommitted();
		return true;
	};
	const int32 PreviousMonsterCount = SpawnedAmbushMonsters.Num();
	auto DiscardEncounter = [&]()
	{
		while (SpawnedAmbushMonsters.Num() > PreviousMonsterCount)
		{
			if (AActor* Member = SpawnedAmbushMonsters.Pop(EAllowShrinking::No).Get()) Member->Destroy();
		}
	};
	auto LockEncounter = [&](const TCHAR* Objective)
	{
		auto* Progress = UMineCavernProgressionSubsystem::Get(GetWorld());
		if (!Progress || RoomCode.IsEmpty()) return;
		TArray<AActor*> Wave;
		for (int32 I = PreviousMonsterCount; I < SpawnedAmbushMonsters.Num(); ++I)
			if (AActor* Member = SpawnedAmbushMonsters[I].Get()) Wave.Add(Member);
		Progress->LockRoomExitForEventCombat(FName(*RoomCode), FText::FromString(Objective), Wave);
	};
	const TCHAR* CombatObjective = TEXT("清理房内全部伏击怪物以开启来路与出口门禁");

	if (bEerieMirror)
	{
		// Universal Gold Event #5: Eerie Floor Mirror (eerieMirror)
		if (ChoiceIndex == 0)
		{
			// Server-authoritative SAN >= 60 prerequisite gate
			float CurSanity = 100.f;
			if (const UFPSSurvivalComponent* Survival = Pawn->FindComponentByClass<UFPSSurvivalComponent>())
			{
				CurSanity = Survival->GetState().Sanity;
			}
			if (CurSanity < EerieMirrorInspectMinSanity - 0.01f)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::None;
				Result.bConsumed = false;
				Result.ResultNarrative = TEXT("你的心神过于动荡，目光刚触及镜中黑影便一阵眩晕，无法镇定细察。");
				Result.SummaryBadge = FString::Printf(TEXT("理智不足 · 当前 SAN %d / 需要 %d"),
					FMath::FloorToInt(CurSanity), FMath::RoundToInt(EerieMirrorInspectMinSanity));
				return Result;
			}

			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Spirit, EerieMirrorInspectSpiritBaseRatePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardBlessing;
				RevealMapDepth = EerieMirrorInspectRevealDepth;
				BlessingBuffId = TEXT("mirrorInsight");
				BlessingEffects.Add(TEXT("eventCheckRateBonusPct"), EerieMirrorInsightBonusPct);
				EventCheckBuffCharges = EerieMirrorInsightCheckCharges;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你强压住心悸，死死盯住镜中那道模糊的黑影。随着镜面微雾缓缓褪去，黑影背后的空间竟映出了幽深通道的错位倒影——前路轮廓在脑海中清晰浮现，一股冰冷而敏锐的直觉悄然沉淀在心底。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(
					TEXT("判定成功 · 侦察前方 %d 层矿室 · 获得「镜中洞察」（后续 %d 次判定 +%d%%）"),
					EerieMirrorInspectRevealDepth,
					EerieMirrorInsightCheckCharges,
					FMath::RoundToInt(EerieMirrorInsightBonusPct));
			}
			else
			{
				float MaxSanity = 100.f;
				if (const UFPSSurvivalComponent* Survival = Pawn->FindComponentByClass<UFPSSurvivalComponent>())
				{
					MaxSanity = FMath::Max(1.f, Survival->GetState().MaxSanity);
				}
				const float SanLoss = FMath::Max(1.f, FMath::RoundToFloat(MaxSanity * EerieMirrorInspectFailMaxSanityRatio));
				Result.OutcomeType = EDungeonEventOutcomeType::TrapDebuff;
				DrainSanityAmount = SanLoss;
				BlessingBuffId = TEXT("mentalWeakness");
				BlessingEffects.Add(TEXT("magicDamagePercent"), EerieMirrorMentalWeaknessMagicDmgPct);
				BlessingEffects.Add(TEXT("magicCooldownPercent"), EerieMirrorMentalWeaknessMagicCdPct);
				StatusDurationSec = EerieMirrorMentalWeaknessDurationSec;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n镜中的漆黑剪影忽然微微偏过头颅，与你的动作彻底错开。冰冷的深渊凝视直刺识海，一阵尖锐耳鸣猛然炸响，思绪仿佛被寒雾死死扼住。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(
					TEXT("判定失败 · 失去 25%% 最大 SAN（-%d）· 精神虚弱（魔法伤害-15%%、魔法冷却+25%%，10 分钟）"),
					FMath::RoundToInt(SanLoss));
			}
		}
		else
		{
			// Option 1: 【砸碎镜子】 — shatter mirror glass across network & awaken Boss 「镜中虚影」
			Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
			bMirrorPhantomBossFight = true;
			bShatterEerieMirror = true;
			CustomAmbushNarrative = TEXT("你毫不犹豫地狠狠砸向古镜！刺耳的碎裂声在房间内回荡，暗银镜片四散崩飞——镜中那道模糊的漆黑倒影竟踏碎镜框缓步走出，周身溢散着令人窒息的灰黑死雾！");
			CustomAmbushBadge = TEXT("镜面碎裂 · 首领战：镜中虚影（封锁出入口）");
		}
	}
	else if (bLanternCode)
	{
		// Mine-Exclusive Event #10: Miner's Signal Lantern Post (lanternCode) — 2026-12-12 Excel alignment (T3/T3).
		if (ChoiceIndex == 0)
		{
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Intelligence, LanternCodeDecodeBaseRatePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardSouls;
				RevealMapDepth = LanternCodeDecodeRevealDepth;
				Loot.Add({ FString(ColdSteelCurrency::Definition), LanternCodeDecodeSouls });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你迅速对照石板上的点划暗号表拉动遮光门回灯应答，远处幽深矿道里接连闪回一串清晰应和！暗码勾连起整片矿区的巷道脉络，你在灯桩暗格下亦顺手取走了前人留存的物事。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(
					TEXT("判定成功 · 侦察前方 %d 层矿室 · 获得灵魂 ×%lld"),
					LanternCodeDecodeRevealDepth, LanternCodeDecodeSouls);
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
				bEliteAmbush = false;
				bLightAmbush = false;
				CustomAmbushNarrative = FString::Printf(
					TEXT("%s\n\n你拉错了一拍遮光节拍！对面巷道骤然响起急促警哨与摇铃回声，刺目的提灯光晕随即在暗影中晃动——巡逻的矿工小队已朝信号灯桩扑杀而来！"),
					*CheckLine);
				CustomAmbushBadge = TEXT("判定失败 · 伏击：提灯矿工 ×1 + 矿工 ×2");
			}
		}
		else if (ChoiceIndex == 1)
		{
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Luck, LanternCodeFollowBaseRatePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
				Loot.Add({ TEXT("enhancement_stone"), LanternCodeFollowEnhancementStones });
				Loot.Add({ FString(ColdSteelCurrency::Definition), LanternCodeFollowSouls });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你抛开暗号表，凭直觉顺着尾灯微光拐进侧后暗隅——一束余光正巧落在一只锁扣早已锈坏的旧矿队密封箱上，箱内完好保存着前人遗留的财货。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(
					TEXT("判定成功 · 获得强化石 ×%lld、灵魂 ×%lld"),
					LanternCodeFollowEnhancementStones, LanternCodeFollowSouls);
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
				bOreSpiderAmbush = true;
				CustomAmbushNarrative = FString::Printf(
					TEXT("%s\n\n追随尾灯踏入暗处的一刹那，头顶岩缝猛然传来蓝晶摩擦的尖锐咔哒声——幽光竟将你引向了蜘蛛巢区，一道闪烁冷蓝寒芒的节肢巨影自岩顶猛扑而下！"),
					*CheckLine);
				CustomAmbushBadge = TEXT("判定失败 · 伏击：蓝晶矿石蜘蛛 ×1");
			}
		}
		else
		{
			Result.OutcomeType = EDungeonEventOutcomeType::RewardSouls;
			RevealMapDepth = LanternCodeSafeRevealDepth;
			RestoreManaMaxRatio = LanternCodeSafeManaRestoreRatio;
			Result.ResultNarrative = TEXT("你没有贸然回灯，而是顺手拉下遮光铁门掩去自身光源。静默之中，你循着远方余光沉稳辨清了前方巷道走势，凝神调息间心神也随之回暖。");
			Result.SummaryBadge = FString::Printf(
				TEXT("稳妥侦察 · 侦察前方 %d 层矿室 · 回蓝 15%%"),
				LanternCodeSafeRevealDepth);
		}
	}
	else if (bKarstSpring)
	{
		// Mine-Exclusive Event #9: Karst Mineral Spring (karstMineralSpring) — 2026-12-12 Excel alignment (T1/T2, 3 choices).
		if (ChoiceIndex == 0)
		{
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Constitution, DungeonCheckTierTrivialBasePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardBlessing;
				RestoreHydrationAmount = KarstSpringDrinkHydrationGain;
				RestoreSanityMaxRatio = KarstSpringDrinkSanityRatio;
				RestoreHealthMaxRatio = KarstSpringDrinkHealHpRatio;
				bClearPoison = true;
				BlessingBuffId = TEXT("karstSpringVitality");
				BlessingEffects.Add(TEXT("hpRegenPercent"), KarstSpringVitalityRegenPct);
				BlessingEffects.Add(TEXT("staminaRegenPercent"), KarstSpringVitalityRegenPct);
				BlessingEffects.Add(TEXT("mpRegenPercent"), KarstSpringVitalityRegenPct);
				StatusDurationSec = MineEventStatusDurationSec;
				const UMaggotPoisonComponent* PoisonComp = Pawn->FindComponentByClass<UMaggotPoisonComponent>();
				const bool bHadPoison = (PoisonComp && PoisonComp->Stacks > 0);
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你俯身连饮数口冰凉微甘的喀斯特岩泉，清冽水意顺喉而下%s。一阵痛饮洗去了今天的疲惫，浑身气息都舒展轻快了许多，足以更好地应对接下来的挑战了。"),
					*CheckLine,
					bHadPoison ? TEXT("，体内残留的中毒滞涩亦随之涤净") : TEXT(""));
				Result.SummaryBadge = bHadPoison
					? TEXT("判定成功 · 水分 +100 · SAN 恢复 50% · 回血 25% · 净化中毒 · 获得「泉润清心」（生命/体力/魔法自然恢复+25%，10 分钟）")
					: TEXT("判定成功 · 水分 +100 · SAN 恢复 50% · 回血 25% · 获得「泉润清心」（生命/体力/魔法自然恢复+25%，10 分钟）");
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardPotion;
				RestoreHydrationAmount = KarstSpringDrinkHydrationGain;
				RestoreSanityMaxRatio = KarstSpringDrinkSanityRatio;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你俯身掬起岩泉喝了两口，清凉泉水虽润湿了干渴的喉咙、缓解了些许疲惫，除此之外却并无其他特效。"),
					*CheckLine);
				Result.SummaryBadge = TEXT("判定失败 · 水分 +100 · SAN 恢复 50%");
			}
		}
		else
		{
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Agility, DungeonCheckTierEasyBasePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardPotion;
				Loot.Add({ TEXT("purify_elixir"), 1 });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你顺手执起石沿旁的铁箍木水勺，稳稳承接钟乳石尖滴落的澄澈石乳，细心灌装封口收入囊中。"),
					*CheckLine);
				Result.SummaryBadge = TEXT("判定成功 · 获得清心解毒合剂 ×1");
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::None;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n长满青苔的钙华石沿比预想中湿滑得多，你笨手笨脚地歪斜了木勺，清澈石乳哗啦全洒回石盆，折腾半天啥也没装到。"),
					*CheckLine);
				Result.SummaryBadge = TEXT("判定失败 · 一无所获");
			}
		}
	}
	else if (bSpiritShrine)
	{
		// Mine-Exclusive Event #8: Mine Spirit Offering Shrine (mineSpiritShrine) — 2026-12-12 Excel alignment (4 choices).
		if (ChoiceIndex == 0)
		{
			FString FoodDef;
			int64 FoodCnt = 0;
			if (!FindCarriedOffering(Model, GetShrineFoodCandidates(), /*bAllowEquipped=*/false, FoodDef, FoodCnt))
			{
				Result.bConsumed = false;
				Result.OutcomeType = EDungeonEventOutcomeType::None;
				Result.ResultNarrative = TEXT("你翻找了一遍随身背包，并未找到可供奉的熟食干粮。供龛依旧静静等待，你可以稍后再来。");
				Result.SummaryBadge = TEXT("缺少随身食物 · 未消耗节点");
				return Result;
			}
			Offering = FoodDef;
			Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
			Loot.Add({ TEXT("enhancement_stone"), MineSpiritShrineFoodStones });
			Loot.Add({ TEXT("magic_crystal_ore"), MineSpiritShrineFoodMagicOre });
			Loot.Add({ FString(ColdSteelCurrency::Definition), MineSpiritShrineFoodSouls });
			RestoreHealthMaxRatio = MineSpiritShrineFoodHealHpRatio;
			const FString PaidName = FriendlyItemDisplayName(FoodDef);
			Result.ResultNarrative = FString::Printf(
				TEXT("你将随身携带的【%s】郑重摆上左侧浅口石盘。一阵温润地脉暖流自石龛底座升腾而起，冲淡了满身矿尘疲惫，供案石缝中悄然显露出老矿神的丰厚回赠。"),
				*PaidName);
			Result.SummaryBadge = FString::Printf(
				TEXT("供奉 %s ×1 · 获得强化石 ×%lld、魔晶矿 ×%lld、灵魂 ×%lld · 回血 25%%"),
				*PaidName, MineSpiritShrineFoodStones, MineSpiritShrineFoodMagicOre, MineSpiritShrineFoodSouls);
		}
		else if (ChoiceIndex == 1)
		{
			FString DrinkDef;
			int64 DrinkCnt = 0;
			const bool bIsBooze = FindCarriedOffering(Model, GetShrineBoozeCandidates(), /*bAllowEquipped=*/false, DrinkDef, DrinkCnt);
			const bool bFoundDrink = bIsBooze || FindCarriedOffering(Model, GetShrineWaterCandidates(), /*bAllowEquipped=*/false, DrinkDef, DrinkCnt);
			if (!bFoundDrink)
			{
				Result.bConsumed = false;
				Result.OutcomeType = EDungeonEventOutcomeType::None;
				Result.ResultNarrative = TEXT("你翻检了随身行囊，手头暂时没有饮品或酒水可以斟入酒盏。供龛仍在等候，可稍后折返。");
				Result.SummaryBadge = TEXT("缺少随身饮品/酒水 · 未消耗节点");
				return Result;
			}
			Offering = DrinkDef;
			Result.OutcomeType = EDungeonEventOutcomeType::RewardBlessing;
			BlessingBuffId = TEXT("mineSpiritFavor");
			BlessingEffects.Add(TEXT("atkPercent"), MineSpiritShrineFavorStatPct);
			BlessingEffects.Add(TEXT("matkPercent"), MineSpiritShrineFavorStatPct);
			BlessingEffects.Add(TEXT("defPercent"), MineSpiritShrineFavorStatPct);
			BlessingEffects.Add(TEXT("mdefPercent"), MineSpiritShrineFavorStatPct);
			StatusDurationSec = MineEventStatusDurationSec;
			Loot.Add({ TEXT("enhancement_stone"), MineSpiritShrineDrinkStones });
			Loot.Add({ FString(ColdSteelCurrency::Definition), MineSpiritShrineDrinkSouls });
			const FString PaidName = FriendlyItemDisplayName(DrinkDef);
			if (bIsBooze)
			{
				RevealMapDepth = 2;
				Result.ResultNarrative = FString::Printf(
					TEXT("你将珍藏的酒馆美酒【%s】满斟入石铜酒盏！醇厚酒香在石龛间弥漫开来，青铜矿神像仿佛微微颔首——温厚地脉庇护瞬间环绕周身，石龛暗缝中显露厚礼，悠远的地脉回声更为你勾勒出前方深处矿道的轮廓。"),
					*PaidName);
				Result.SummaryBadge = FString::Printf(
					TEXT("美酒加码 %s ×1 · 获得「矿脉庇护」（攻/魔/双防 +15%%，10 分钟）· 强化石 ×%lld · 灵魂 ×%lld · 侦察前方 2 层矿室"),
					*PaidName, MineSpiritShrineDrinkStones, MineSpiritShrineDrinkSouls);
			}
			else
			{
				Result.ResultNarrative = FString::Printf(
					TEXT("你将随身的【%s】缓缓斟满石铜酒盏。清冽水光映出矿神古像的柔和光泽，温厚地脉庇护缓缓流遍周身，石盘暗缝间亦静静显露出老矿神的回礼。"),
					*PaidName);
				Result.SummaryBadge = FString::Printf(
					TEXT("敬献 %s ×1 · 获得「矿脉庇护」（攻/魔/双防 +15%%，10 分钟）· 强化石 ×%lld · 灵魂 ×%lld"),
					*PaidName, MineSpiritShrineDrinkStones, MineSpiritShrineDrinkSouls);
			}
		}
		else if (ChoiceIndex == 2)
		{
			if (CountCarriedItem(Model, TEXT("ue_wooden_torch"), true) < 1)
			{
				Result.bConsumed = false;
				Result.OutcomeType = EDungeonEventOutcomeType::None;
				Result.ResultNarrative = TEXT("你摸遍了行囊与腰间，并未带着可献上的火把。铁火盆里的余炭依旧冰冷，可备妥火把后再来点亮。");
				Result.SummaryBadge = TEXT("缺少随身火把 · 未消耗节点");
				return Result;
			}
			Offering = TEXT("ue_wooden_torch");
			bAllowEquippedOffering = true;
			bIgniteShrineBrazier = true;
			Result.OutcomeType = EDungeonEventOutcomeType::RewardBlessing;
			BlessingBuffId = TEXT("eternalTorchGrace");
			BlessingEffects.Add(TEXT("critChanceFlat"), MineSpiritShrineTorchCritPct);
			BlessingEffects.Add(TEXT("moveSpeedPercent"), MineSpiritShrineTorchMovePct);
			StatusDurationSec = MineEventStatusDurationSec;
			RevealMapDepth = MineSpiritShrineTorchRevealDepth;
			Result.ResultNarrative = TEXT("你将随身的一支火把投入右侧锻铁火盆——沉寂多年的冷炭轰然复燃，温暖澄澈的橘红火焰瞬间照亮了整座石龛与高台铜像！借着长明地脉之火，前方深处矿道的真实轮廓豁然明晰，浑身感官也随之锐利轻盈。");
			Result.SummaryBadge = FString::Printf(
				TEXT("献上火把 ×1 · 点燃长明火 · 获得「长明照路」（暴击率+5%%、移速+2%%，10 分钟）· 侦察前方 %d 层矿室"),
				MineSpiritShrineTorchRevealDepth);
		}
		else
		{
			Result.OutcomeType = EDungeonEventOutcomeType::None;
			Result.ResultNarrative = TEXT("你依老矿工的规矩向高台青铜矿神像躬身叩拳、低声默念祈祷。石龛前寂静无声，冷清的矿风缓缓掠过石案——看来无任何神灵回应你的祈祷，只能继续上路了。");
			Result.SummaryBadge = TEXT("空手祈祷 · 无事发生");
		}
	}
	else if (bCanaryCage)
	{
		// Mine-Exclusive Event #7: Mine Canary Cage (canaryCage) — 2026-12-12 Excel alignment (T2/T2).
		if (ChoiceIndex == 0)
		{
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Spirit, DungeonCheckTierEasyBasePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardBlessing;
				RevealMapDepth = CanaryCageFlyRevealDepth;
				BlessingBuffId = TEXT("canaryAlert");
				BlessingEffects.Add(TEXT("critChanceFlat"), CanaryCageAlertCritPct);
				BlessingEffects.Add(TEXT("moveSpeedPercent"), CanaryCageAlertMovePct);
				StatusDurationSec = MineEventStatusDurationSec;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你轻声安抚后推开铜门，金丝雀振翅掠入幽暗风道，清脆的鸣叫在深处岔口接连回响！前方幽深矿道的脉络随之在脑海中清晰勾勒，警觉直觉也悄然绷紧。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(
					TEXT("判定成功 · 侦察前方 %d 层矿室 · 获得「金丝雀预警」（暴击率+5%%、移速+2%%，10 分钟）"),
					CanaryCageFlyRevealDepth);
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
				bLightAmbush = true;
				RevealMapDepth = 1;
				CustomAmbushNarrative = FString::Printf(
					TEXT("%s\n\n铜门刚一开启，受惊的金丝雀竟尖鸣乱窜直扑暗巷——这是个陷阱！刺耳的鸣叫瞬间惊动了潜伏在阴影中的游荡矿工，混乱中你只勉强借它的掠影辨清前方一隅走向，伏兵已然扑杀而至！"),
					*CheckLine);
				CustomAmbushBadge = TEXT("判定失败 · 伏击：矿工 ×2 · 保底侦察前方 1 层矿室");
			}
		}
		else if (ChoiceIndex == 1)
		{
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Luck, DungeonCheckTierEasyBasePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
				RevealMapDepth = CanaryCageDrawerRevealDepth;
				Loot.Add({ TEXT("enhancement_stone"), CanaryCageDrawerStones });
				Loot.Add({ FString(ColdSteelCurrency::Definition), CanaryCageDrawerSouls });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你顺手拉开笼底抽屉并旋开黄铜图筒，在巡检杂物下翻出一卷受潮泛黄的残缺地图。纸面墨迹虽已模糊得看不清细节，但循着残留的巷道标注仍勉强辨认出了前方的走向，暗格里还压着几样巡检员遗留的物件。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(
					TEXT("判定成功 · 获得强化石 ×%lld、灵魂 ×%lld · 侦察前方 %d 层矿室"),
					CanaryCageDrawerStones, CanaryCageDrawerSouls, CanaryCageDrawerRevealDepth);
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapTrueDamage;
				TrapTrueDamageRatio = CanaryCageTrapTrueDamageRatio;
				CustomTrapNarrative = FString::Printf(
					TEXT("%s\n\n你笨手笨脚地在窄小的笼底抽屉里一通乱摸，指节猛地刮上锈蚀锋利的铁皮卡扣，手背顿时被划出一道火辣辣的口子；图筒里则只剩受潮发霉的碎纸，什么也没能捞着。"),
					*CheckLine);
				CustomTrapBadge = TEXT("判定失败 · 10% 真伤");
			}
		}
		else
		{
			Result.OutcomeType = EDungeonEventOutcomeType::RewardSouls;
			RevealMapDepth = CanaryCageSafeRevealDepth;
			Result.ResultNarrative = TEXT("你没有惊扰笼中的生灵，只是静立一旁聆听金丝雀迎风而起的长短啼鸣，顺着微凉矿风的起伏沉稳辨明了前方深处矿道的走势。");
			Result.SummaryBadge = FString::Printf(TEXT("稳妥侦察 · 侦察前方 %d 层矿室"), CanaryCageSafeRevealDepth);
		}
	}
	else if (bRationCache)
	{
		// Mine-Exclusive Event #6: Miner's Ration Campfire Cache (minersRationCache) — 2026-12-12 Excel alignment (deterministic rest + T2 Luck, 3 choices).
		if (ChoiceIndex == 0)
		{
			Result.OutcomeType = EDungeonEventOutcomeType::RewardBlessing;
			BlessingBuffId = TEXT("hearthWarmth");
			BlessingEffects.Add(TEXT("hpRegenFlat"), 4.f);
			BlessingEffects.Add(TEXT("staminaRegenPercent"), 20.f);
			StatusDurationSec = MineEventStatusDurationSec;
			RestoreHealthMaxRatio = RationCacheFullHealHpRatio;
			RestoreManaMaxRatio = RationCacheFullHealMpRatio;
			RestoreSanityMaxRatio = RationCacheFullHealSanRatio;
			bStokeCampfire = true;
			Result.ResultNarrative = TEXT("你拨旺石圈里的橡木炭火，在铸铁炖锅里温热咸肉与麦饼。滚烫暖意伴着食物香气缓缓流遍四肢，驱散了地底渗骨的湿寒与沉沉疲惫，连紧绷的心神也随之松弛下来。");
			Result.SummaryBadge = TEXT("篝火休整 · 回血 50% · 回蓝 50% · SAN 恢复 50% · 获得「炉火暖胃」（回血 +4/秒、回体 +20%，10 分钟）");
		}
		else
		{
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Luck, DungeonCheckTierEasyBasePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardPotion;
				Loot.Add({ TEXT("hp_potion_medium"), 2 });
				Loot.Add({ FString(ColdSteelCurrency::Definition), RationCacheLuckySouls });
				RestoreHealthMaxRatio = RationCacheLuckyHealHpRatio;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n借着摇曳火光，你的指尖在橡木补给箱底层摸到一块松动活板——暗格里整整齐齐藏着老矿工留下的应急补给与私房存货，你顺手咽下几口干粮缓了缓气力。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(
					TEXT("判定成功 · 获得中级生命药水 ×2、灵魂 ×%lld · 回血 20%%"),
					RationCacheLuckySouls);
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapTrueDamage;
				TrapTrueDamageRatio = RationCacheScaldDamageRatio;
				Loot.Add({ FString(ColdSteelCurrency::Definition), RationCacheScaldSouls });
				CustomTrapNarrative = FString::Printf(
					TEXT("%s\n\n箱底并无暗格，起身时脚下一滑踢翻了火塘边滚烫的暗炭！飞溅的灼热灰烬狠狠烫伤了小腿，你只得仓促收拢散落在石边的一点零碎退开。"),
					*CheckLine);
				CustomTrapBadge = FString::Printf(
					TEXT("判定失败 · 10%% 真伤 · 保底获得灵魂 ×%lld"),
					RationCacheScaldSouls);
			}
		}
	}
	else if (bToxicGas)
	{
		// Mine-Exclusive Event #5: Abandoned Mine Toxic Gas Relief Valve (toxicGasVent) — 2026-12-12 Excel alignment (T3/T2).
		if (ChoiceIndex == 0)
		{
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Constitution, DungeonCheckTierStandardBasePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
				Loot.Add({ TEXT("enhancement_stone"), ToxicGasVentSuccessStones });
				Loot.Add({ FString(ColdSteelCurrency::Definition), ToxicGasVentSuccessSouls });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你强忍刺鼻硫磺毒雾死死咬牙拧紧暗红手轮，高压表针应声回落！险情平息后，你顺势撬开阀后坐实的铆钉挂锁铁箱，取走了箱中完好封存的物资。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(
					TEXT("判定成功 · 获得强化石 ×%lld、灵魂 ×%lld"),
					ToxicGasVentSuccessStones, ToxicGasVentSuccessSouls);
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapTrueDamage;
				TrapTrueDamageRatio = ToxicGasVentPoisonDamageRatio;
				bTriggerToxicGasLeak = true;
				BlessingBuffId = TEXT("mineGasPoison");
				BlessingEffects.Add(TEXT("staminaRegenPercent"), -25.f);
				BlessingEffects.Add(TEXT("moveSpeedPercent"), -8.f);
				StatusDurationSec = MineEventStatusDurationSec;
				CustomTrapNarrative = FString::Printf(
					TEXT("%s\n\n锈死的手轮猛然打滑，浓烈刺喉的绿色毒雾瞬间自阀体喷涌并吞没整间矿室！呛鼻毒瘴死死灌入肺腑，四肢顿时沉滞发沉——整间矿室已被毒雾笼罩，必须立刻撤离！"),
					*CheckLine);
				CustomTrapBadge = TEXT("判定失败 · 15% 真伤 · 附加「矿毒侵蚀」（10 分钟）· 整间毒雾（每 0.5 秒叠 1 层中毒）");
			}
		}
		else
		{
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Agility, DungeonCheckTierEasyBasePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::None;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你灵巧旋松侧旁黄铜六角螺母，借旁路将超压毒气平稳导入废井。尖锐嘶鸣渐趋平息，压在矿道尽头的高危封锁随之轰然解开。"),
					*CheckLine);
				Result.SummaryBadge = TEXT("判定成功 · 毒气已安全泄放，出口门禁已开启");
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapTrueDamage;
				TrapTrueDamageRatio = ToxicGasVentBurstDamageRatio;
				bTriggerToxicGasLeak = true;
				CustomTrapNarrative = FString::Printf(
					TEXT("%s\n\n旁路铜螺母在超压冲击下骤然崩脱！失控喷涌的高压绿色毒雾瞬间覆盖整间矿室，刺骨气浪震得胸口发闷——整间毒雾正在迅速弥漫，必须立刻撤离！"),
					*CheckLine);
				CustomTrapBadge = TEXT("判定失败 · 15% 真伤 · 整间毒雾（每 0.5 秒叠 1 层中毒）");
			}
		}
	}
	else if (bDynamite)
	{
		// Mine-Exclusive Event #4: Abandoned Mine Dynamite Magazine (dynamiteMagazine) — 2026-12-12 Excel alignment (T3/T4).
		if (ChoiceIndex == 0)
		{
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Agility, DungeonCheckTierStandardBasePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
				Loot.Add({ TEXT("enhancement_stone"), DynamiteDisarmStones });
				Loot.Add({ FString(ColdSteelCurrency::Definition), DynamiteDisarmSouls });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你屏住呼吸，指尖稳稳剥离受潮的雷管并将高危药卷逐一隔离妥当。掀开木箱暗底的松动隔板，里面整齐封存着完好的物品。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(TEXT("判定成功 · 获得强化石 ×%lld、灵魂 ×%lld"), DynamiteDisarmStones, DynamiteDisarmSouls);
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapTrueDamage;
				TrapTrueDamageRatio = DynamiteMagazineTrapTrueDamageRatio;
				bTriggerDynamiteBlast = true;
				CustomTrapNarrative = FString::Printf(
					TEXT("%s\n\n渗油的蜡纸药卷在指尖骤然摩擦走火！震耳欲聋的爆燃瞬间吞没了整座炸药储藏库，滚烫气浪裹挟着木屑狠狠将你震飞！"),
					*CheckLine);
				CustomTrapBadge = TEXT("判定失败 · 爆燃真伤（最大生命 20%）");
			}
		}
		else
		{
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Intelligence, DungeonCheckTierHardBasePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
				Loot.Add({ TEXT("enhancement_stone"), DynamiteBlastStones });
				Loot.Add({ TEXT("mp_potion_medium"), 1 });
				Loot.Add({ FString(ColdSteelCurrency::Definition), DynamiteBlastSouls });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你精准测算装药量并压下起爆杆，一声沉闷低响震塌暗壁却未伤及托盘——烟尘散尽，裂隙后滚出一批封存完好的富矿与补给。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(TEXT("判定成功 · 获得强化石 ×%lld、中级魔法药水 ×1、灵魂 ×%lld"), DynamiteBlastStones, DynamiteBlastSouls);
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
				bEliteAmbush = false;
				bTriggerDynamiteBlast = true;
				CustomAmbushNarrative = FString::Printf(
					TEXT("%s\n\n引爆装药偏了半寸！剧烈殉爆瞬间将整座炸药储藏库炸得粉身碎骨，震耳轰响在矿道间回荡不绝——暗处骚动的身影正循声从四周扑杀而来！"),
					*CheckLine);
				CustomAmbushBadge = TEXT("判定失败 · 殉爆触发伏击：2 只矿工 + 1 只提灯矿工");
			}
		}
	}
	else if (bCrystal)
	{
		// Mine-Exclusive Event #3: Exposed Crystal Vein (exposedCrystalVein) — 2026-12-12 Excel alignment (T2/T2).
		if (ChoiceIndex == 0)
		{
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Strength, DungeonCheckTierEasyBasePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
				Loot.Add({ TEXT("enhancement_stone"), CrystalVeinSuccessStones });
				Loot.Add({ TEXT("magic_crystal_ore"), CrystalVeinSuccessMagicOre });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你握紧岩缝中残存的十字镐，顺着天然晶理干脆利落地一击敲下——整簇晶柱应声整齐崩落，留下一捧光泽剔透、切口完好的矿藏。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(TEXT("判定成功 · 获得强化石 ×%lld、魔晶矿 ×%lld"), CrystalVeinSuccessStones, CrystalVeinSuccessMagicOre);
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapTrueDamage;
				TrapTrueDamageRatio = CrystalVeinTrapTrueDamageRatio;
				CustomTrapNarrative = FString::Printf(
					TEXT("%s\n\n矿镐不慎偏离了天然晶理！高压晶柱在闷响中骤然碎爆，漫天锐利晶屑穿透护甲飞溅而来。"),
					*CheckLine);
				CustomTrapBadge = TEXT("判定失败 · 晶爆真伤（最大生命 15%）");
			}
		}
		else
		{
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Intelligence, DungeonCheckTierEasyBasePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardPotion;
				RestoreManaMaxRatio = CrystalVeinManaRestoreRatio;
				Loot.Add({ TEXT("mp_potion_medium"), 1 });
				Loot.Add({ FString(ColdSteelCurrency::Definition), CrystalVeinMagicSouls });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你沉心梳导晶簇表面跃动的奥术电弧，温润清冽的魔力顺着指尖平稳涌入经脉，疲惫干涸的精神顿时一振，散落的晶辉间还凝出了几件完好的收获。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(
					TEXT("判定成功 · 回复 %d%% 最大魔力 · 获得中级魔法药水 ×1、灵魂 ×%lld"),
					FMath::RoundToInt(CrystalVeinManaRestoreRatio * 100.f), CrystalVeinMagicSouls);
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
				bResearcherAmbush = true;
				CustomAmbushNarrative = FString::Printf(
					TEXT("%s\n\n失控的蓝白电弧猛然炸裂，刺耳晶鸣震彻矿道！一道身披晶化风衣的诡异身影循着魔力共鸣踏出岩影，周身锋锐晶针正缓缓浮起！"),
					*CheckLine);
				CustomAmbushBadge = TEXT("判定失败 · 精英伏击：侵蚀研究员 ×1");
			}
		}
	}
	else if (bLedger)
	{
		// Mine-Exclusive Event: Foreman's Black Ledger (foremanLedger) — 2026-12-12 Excel alignment (T3/T3 + Choice 2 forced combat).
		if (ChoiceIndex == 0)
		{
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Intelligence, DungeonCheckTierStandardBasePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardSouls;
				Loot.Add({ TEXT("enhancement_stone"), ForemanLedgerTreasureStones });
				Loot.Add({ FString(ColdSteelCurrency::Definition), ForemanLedgerTreasureSouls });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你顺着泛黄账页间密密麻麻的暗记反复推演，终于破译出藏匿暗格的机关手法。撬开案下隐蔽夹层，工头生前私藏的宝藏静静映入眼帘。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(TEXT("判定成功 · 获得强化石 ×%lld、灵魂 ×%lld"), ForemanLedgerTreasureStones, ForemanLedgerTreasureSouls);
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapDebuff;
				BlessingBuffId = TEXT("foremanDebtMark");
				BlessingEffects.Add(TEXT("atkPercent"), ForemanLedgerDebtAtkPct);
				BlessingEffects.Add(TEXT("matkPercent"), ForemanLedgerDebtAtkPct);
				StatusDurationSec = MineEventStatusDurationSec;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n黑账页脚的暗红印泥骤然渗出刺骨阴寒，一道漆黑铁印凭空烙上你的手背，沉滞的债怨顺着脉络蔓延全身。"),
					*CheckLine);
				Result.SummaryBadge = TEXT("判定失败 · 附加减益「工头债印」（物攻/魔攻 -10%，10 分钟）");
			}
		}
		else if (ChoiceIndex == 1)
		{
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Spirit, DungeonCheckTierStandardBasePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardBlessing;
				BlessingBuffId = TEXT("minerGratitude");
				BlessingEffects.Add(TEXT("defPercent"), ForemanLedgerGratitudeDefPct);
				BlessingEffects.Add(TEXT("mdefPercent"), ForemanLedgerGratitudeDefPct);
				StatusDurationSec = MineEventStatusDurationSec;
				RevealMapDepth = 3; // gamedev F-REVEAL-NODES: 矿工亡魂指引深层 3 层路线迷雾!
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你稳住心神，以清明意志冲散纸页间缠绕的怨念，亲手将束缚亡魂的卖身契撕成碎屑。一道温润微光化作护佑环绕周身，残留意志更在脑海中勾勒出前方深处矿道的走向。"),
					*CheckLine);
				Result.SummaryBadge = TEXT("判定成功 · 获得「矿工谢意」（物防/魔防 +5%，10 分钟）· 侦察前方 3 层矿室");
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapDebuff;
				BlessingBuffId = TEXT("foremanDebtMark");
				BlessingEffects.Add(TEXT("atkPercent"), ForemanLedgerDebtAtkPct);
				BlessingEffects.Add(TEXT("matkPercent"), ForemanLedgerDebtAtkPct);
				StatusDurationSec = MineEventStatusDurationSec;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n黑账纸页在灵压冲击下纹丝不动，反倒迸出一道刺骨反噬！暗红契文顺着指尖倒卷而上，冰冷沉滞的怨念烙印死死攀附在你的手背。"),
					*CheckLine);
				Result.SummaryBadge = TEXT("判定失败 · 附加减益「工头债印」（物攻/魔攻 -10%，10 分钟）");
			}
		}
		else
		{
			// Choice 2: 「暴力撕毁账本」 — forced elite foreman ambush (1 Foreman + 2 Miners, locks room exit until cleared)
			Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
			bEliteAmbush = true;
			CustomAmbushNarrative = TEXT("你一把扯断锈铁锁链，将整本黑账狠狠撕得粉碎！凄厉的哨声骤然在岩壁间炸响，沉重铁靴踏碎黑暗——暴怒的矿洞工头已率领手下从四周合围而来！");
			CustomAmbushBadge = TEXT("暴力撕毁 · 精英伏击：工头 ×1 + 矿工 ×2");
		}
	}
	else if (bCart)
	{
		// Mine-Exclusive Event: Abandoned Derailed Ore Cart (abandonedOreCart) — 2026-12-12 Excel alignment (T2/T2).
		if (ChoiceIndex == 0)
		{
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Strength, DungeonCheckTierEasyBasePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
				Loot.Add({ TEXT("enhancement_stone"), OreCartSuccessStones });
				Loot.Add({ TEXT("magic_crystal_ore"), OreCartSuccessMagicOre });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你咬紧牙关借着断木发力，沉重的铁木车斗在刺耳摩擦声中缓缓抬离枕木。你趁机拉出压在车底的铁皮工具箱，掀开卡扣，从中取走了留存完好的物品。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(TEXT("判定成功 · 获得强化石 ×%lld、魔晶矿 ×%lld"), OreCartSuccessStones, OreCartSuccessMagicOre);
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapTrueDamage;
				TrapTrueDamageRatio = OreCartTrapTrueDamageRatio;
				CustomTrapNarrative = FString::Printf(
					TEXT("%s\n\n生锈的矿车车轴在重压下突然崩断！倾斜的车斗轰然滑落，崩塌的矿岩狠狠砸在身上。"),
					*CheckLine);
				CustomTrapBadge = TEXT("判定失败 · 砸伤真伤（最大生命 15%）");
			}
		}
		else
		{
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Spirit, DungeonCheckTierEasyBasePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
				Loot.Add({ TEXT("enhancement_stone"), OreCartSuccessStones });
				Loot.Add({ TEXT("magic_crystal_ore"), OreCartSuccessMagicOre });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你屏息凝神辨明那阵细微抓挠不过是松动碎岩滑落所致，避开失稳的矿渣堆，从车斗暗格里安然摸出了几件留存完好的物品。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(TEXT("判定成功 · 获得强化石 ×%lld、魔晶矿 ×%lld"), OreCartSuccessStones, OreCartSuccessMagicOre);
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
				bEliteAmbush = false;
				CustomAmbushNarrative = FString::Printf(
					TEXT("%s\n\n那阵抓挠声根本不是碎岩滑落！车底暗影骤然翻涌，数道枯槁身影嘶吼着从矿道四周猛扑而出！"),
					*CheckLine);
				CustomAmbushBadge = TEXT("判定失败 · 遭遇伏击：2 只矿工 + 1 只提灯矿工");
			}
		}
	}
	else if (bDemon)
	{
		// Ancient Succubus Demon Statue: Sacrifice 30% current HP & MP (strictly non-lethal, min 1 HP)
		// Choice 0: 10-minute Demon War Pact (+20% ATK / +20% MATK)
		// Choice 1: Abyssal Bounty (Enhancement Stone x4 — souls removed 2026-12-11)
		// Choice 2: Refuse the pact -> 2 miners engage in a forced fight
		Result.OutcomeType = EDungeonEventOutcomeType::RewardDemonPact;
		if (ChoiceIndex == 0)
		{
			bDemonApplyWarPact = true;
			StatusDurationSec = DemonPrayerDurationSec;
			BlessingBuffId = TEXT("demonPrayer");
			BlessingEffects.Add(TEXT("atkPercent"), DemonPactAtkPct);
			BlessingEffects.Add(TEXT("matkPercent"), DemonPactAtkPct);
		}
		else if (ChoiceIndex == 1)
		{
			Loot.Add({ TEXT("enhancement_stone"), DemonBountyStones });
		}
		else
		{
			// Refusal is an act, not a leave: the statue forces a 2-miner encounter.
			// No blood sacrifice is taken because OutcomeType switches to TrapAmbush (bypassing RewardDemonPact).
			bDemonRefusalFight = true;
			Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
			CustomAmbushNarrative = TEXT("你拂袖拒绝，转身欲走——八角石座上的深渊契文骤然泛起暗红血光！沉重脚步自矿道暗影里踏出，被契约驱使的身影横刃拦住了你的去路，出口铁闸门随之轰然落下。");
			CustomAmbushBadge = TEXT("拒绝契约 · 2 只矿工强行遭遇战（封锁出入口）");
		}
	}
	else if (bGoddess)
	{
		// Ancient Goddess Statue: 3 deterministic 10-minute timed combat buffs (zero gift items).
		Result.OutcomeType = EDungeonEventOutcomeType::RewardBlessing;
		if (ChoiceIndex == 0)
		{
			BlessingBuffId = TEXT("goddessWarBless");
			BlessingEffects.Add(TEXT("atkPercent"), GoddessWarAtkPct);
			BlessingEffects.Add(TEXT("matkPercent"), GoddessWarAtkPct);
			Result.ResultNarrative = TEXT("暖金色的圣辉自女神像双眸流淌而出，沿着双臂缓缓渗入兵刃与法印之间，一股炽烈而沉稳的战意自胸腔升腾而起。");
			Result.SummaryBadge = FString::Printf(
				TEXT("获得祝福 · 女神·战辉赐福（物攻/魔攻 +%d%%，持续 10 分钟）"),
				FMath::RoundToInt(GoddessWarAtkPct));
		}
		else if (ChoiceIndex == 1)
		{
			BlessingBuffId = TEXT("goddessAegisBless");
			BlessingEffects.Add(TEXT("defPercent"), GoddessAegisDefPct);
			BlessingEffects.Add(TEXT("mdefPercent"), GoddessAegisDefPct);
			Result.ResultNarrative = TEXT("柔和而坚定的圣光如薄纱般覆满肩甲，连日跋涉积攒的疲惫与痛楚在温润辉光中悄然抚平，周身仿佛凝起一层无形壁垒。");
			Result.SummaryBadge = FString::Printf(
				TEXT("获得祝福 · 女神·圣佑庇护（物防/魔防 +%d%%，持续 10 分钟）"),
				FMath::RoundToInt(GoddessAegisDefPct));
		}
		else
		{
			BlessingBuffId = TEXT("goddessHuntBless");
			BlessingEffects.Add(TEXT("moveSpeedPercent"), GoddessHuntMovePct);
			BlessingEffects.Add(TEXT("mpRegenPercent"), GoddessHuntRegenPct);
			BlessingEffects.Add(TEXT("staminaRegenPercent"), GoddessHuntRegenPct);
			Result.ResultNarrative = TEXT("清冽如月华的微风悄然环绕双足，呼吸骤然变得轻盈悠长，源源不绝的生机沿着脉络缓缓回涌。");
			Result.SummaryBadge = FString::Printf(
				TEXT("获得祝福 · 女神·狩月灵佑（移速 +%d%% · 体力/魔法恢复速度 +%d%%，持续 10 分钟）"),
				FMath::RoundToInt(GoddessHuntMovePct),
				FMath::RoundToInt(GoddessHuntRegenPct));
		}
	}
	else if (bWanderingWatcher)
	{
		if (ChoiceIndex == 0)
		{
			if (CountCarriedItem(Model, WanderingWatcherEyeballItemId, /*bAllowEquipped=*/false) <= 0)
			{
				Result.bConsumed = false;
				Result.OutcomeType = EDungeonEventOutcomeType::None;
				Result.ResultNarrative = TEXT("你探手摸遍随身行囊，并未找到可交予这头无眼怪物的恐怖眼球。");
				Result.SummaryBadge = TEXT("缺少：恐怖的眼球");
				return Result;
			}
			Offering = WanderingWatcherEyeballItemId;
			OfferingQuantity = 1;
			bAllowEquippedOffering = false;
			Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
			bWanderingWatcherFrenziedFight = true;
			CustomAmbushNarrative = TEXT("你将「恐怖的眼球」抛向巨影，它猛地将眼球按入颈口，惨白巨瞳骤然迸出猩红狂光！六盏提灯剧烈震荡，发狂的提灯观者已彻底暴走并向你扑来！");
			CustomAmbushBadge = TEXT("触发死战 · 发狂的提灯观者（生命+50% · 攻击+25% · 暴击+25%）");
		}
		else if (ChoiceIndex == 1)
		{
			Result.bConsumed = false;
			Result.OutcomeType = EDungeonEventOutcomeType::None;
			Result.ResultNarrative = TEXT("忘忧花尚未现世，此分支将在后续版本开放。");
			Result.SummaryBadge = TEXT("后续开发 · 暂未开放");
			return Result;
		}
		else
		{
			const auto CheckRes = RollEventCheck(EDungeonCheckAttribute::Agility, WanderingWatcherAmbushAgiBaseRatePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
			bWanderingWatcherEyelessFight = true;
			bWanderingWatcherAmbushSuccess = CheckRes.bSuccess;
			if (CheckRes.bSuccess)
			{
				CustomAmbushNarrative = FString::Printf(TEXT("%s\n\n你屏息贴近它的视觉盲区，抢在铁链扬起前狠狠重创其颈侧与腰腹！吃痛的无眼观者踉跄后退、气力大损，发出一声嘶哑低吼后仓促迎战。"), *CheckLine);
				CustomAmbushBadge = TEXT("判定成功 · 偷袭重创 · 无眼观者生命-50%、攻击-25%");
			}
			else
			{
				CustomAmbushNarrative = FString::Printf(TEXT("%s\n\n你踏碎石板边缘的碎砾，清脆的声响瞬间惊动了它敏锐的听觉！无眼观者猛地旋身甩出铁笼提灯逼退你的突袭，毫发无伤地摆开杀阵。"), *CheckLine);
				CustomAmbushBadge = TEXT("判定失败 · 偷袭败露 · 无眼观者状态未减、全盛迎战");
			}
		}
	}
	else if (bSupplyPile)
	{
		// Supply Pile (冒险者遗物) — 2026-12-12 Excel alignment (T1/T2, pure scene prose + concrete SummaryBadge).
		const bool bCrateChoice = (ChoiceIndex == 1);
		const EDungeonCheckAttribute CheckAttr = bCrateChoice ? EDungeonCheckAttribute::Strength : EDungeonCheckAttribute::Agility;
		const double CheckBase = bCrateChoice ? DungeonCheckTierEasyBasePct : DungeonCheckTierTrivialBasePct;
		const auto CheckRes = RollEventCheck(CheckAttr, CheckBase, Rng);
		const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);

		if (CheckRes.bSuccess)
		{
			Result.OutcomeType = EDungeonEventOutcomeType::RewardPotion;
			// Roll 2 independent random health potions (never mana variants): 50% basic / 32% medium / 14% high / 4% special.
			auto RollRandomHpPotion = [&Rng]() -> FString
			{
				const float R = Rng.FRand();
				if (R < 0.50f) return TEXT("hp_potion");
				if (R < 0.82f) return TEXT("hp_potion_medium");
				if (R < 0.96f) return TEXT("hp_potion_high");
				return TEXT("hp_potion_special");
			};
			TArray<TPair<FString, int64>> RolledPotions;
			for (int64 p = 0; p < SupplyPilePotionCount; ++p)
			{
				const FString PotionId = RollRandomHpPotion();
				bool bMerged = false;
				for (TPair<FString, int64>& Entry : RolledPotions)
				{
					if (Entry.Key == PotionId)
					{
						++Entry.Value;
						bMerged = true;
						break;
					}
				}
				if (!bMerged)
				{
					RolledPotions.Add({ PotionId, 1 });
				}
			}
			FString PotionSummary;
			for (const TPair<FString, int64>& Entry : RolledPotions)
			{
				Loot.Add(Entry);
				if (!PotionSummary.IsEmpty())
				{
					PotionSummary += TEXT("、");
				}
				PotionSummary += FString::Printf(TEXT("%s ×%lld"), *FriendlyItemDisplayName(Entry.Key), Entry.Value);
			}

			if (bCrateChoice)
			{
				Loot.Add({ TEXT("enhancement_stone"), SupplyPileStoneCount });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你用随身匕首沿着锈蚀铁扣一点点撬动，卡死的箱盖「咔」地弹开——夹层里整齐码着完好的补给，底层暗格中还压着几块沉甸甸的物件。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(
					TEXT("判定成功 · 获得 %s + 强化石 ×%lld"),
					*PotionSummary, SupplyPileStoneCount);
			}
			else
			{
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你指尖贴着帆布缝隙缓缓摸索，避开了缠绕在铁箱扣环上的那根细若游丝的绊线，顺利掏出一只软木衬垫的小药匣——里面躺着密封完好的物品。"),
					*CheckLine);
				Result.SummaryBadge = FString::Printf(TEXT("判定成功 · 获得 %s"), *PotionSummary);
			}
		}
		else
		{
			// Trap: 绊线被触发，10% 最大生命真实伤害（无拾取）。
			Result.OutcomeType = EDungeonEventOutcomeType::TrapTrueDamage;
			TrapTrueDamageRatio = TrapMaxHealthTrueDamageRatio;
			CustomTrapNarrative = FString::Printf(
				TEXT("%s\n\n%s你拨动了藏在铁箱扣环边缘的那根细若游丝的绊线——「铮」的一声脆响，铁皮包角的夹层猛地弹出一道锈钩，擦着你的手臂划出一道血口，箱中物件也随震动散落一地，再也无法辨认。"),
				*CheckLine,
				bCrateChoice ? TEXT("锈死的铁扣在蛮力下骤然崩断，连带扯动了整条绷紧的铁丝！\n\n") : TEXT(""));
			CustomTrapBadge = FString::Printf(
				TEXT("判定失败 · 受到 %d%% 最大生命真实伤害，一无所获"),
				FMath::RoundToInt(TrapMaxHealthTrueDamageRatio * 100.f));
		}
	}
	else if (bChest)
	{
		// Mystery Chest (Choice 0 = Open):
		//   35% Souls (220..360) | 35% Enhancement Stone (2..3) | 30% Ambush Trap (2 MinerZombie + 1 LanternMinerZombie)
		if (Roll < 0.35f)
		{
			Result.OutcomeType = EDungeonEventOutcomeType::RewardSouls;
			const int64 SoulAmount = static_cast<int64>(Rng.RandRange(22, 36) * 10);
			Loot.Add({ FString(ColdSteelCurrency::Definition), SoulAmount });
			Result.ResultNarrative = TEXT("沉重的铁木箱盖缓缓掀开，一团凝练的幽白微光自暗绒衬垫间升腾而起，化作温润暖流悄然汇入体内。");
			Result.SummaryBadge = FString::Printf(TEXT("获得奖励 · 灵魂 ×%lld"), SoulAmount);
		}
		else if (Roll < 0.70f)
		{
			Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
			const int64 Qty = (Rng.FRand() < 0.45f) ? 3 : 2;
			Loot.Add({ TEXT("enhancement_stone"), Qty });
			Result.ResultNarrative = TEXT("锈蚀的古铜锁扣应声弹开，暗格绒布中整齐码放着数枚未经开采损耗、仍泛着微光的精纯物件。");
			Result.SummaryBadge = FString::Printf(TEXT("获得奖励 · 强化石 ×%lld"), Qty);
		}
		else
		{
			Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
			CustomAmbushNarrative = TEXT("「铛」的一声刺耳铁响！箱盖下的警戒机括骤然击发，回音在死寂矿道里炸开——四周暗影瞬间骚动，沉重脚步声正朝你合围而来！");
			CustomAmbushBadge = TEXT("遭遇伏击 · 周围刷新 2 只矿工与 1 只提灯矿工");
		}
	}

	const float HealthBefore = Health->Health;
	if (Result.OutcomeType == EDungeonEventOutcomeType::RewardDemonPact)
	{
		// Non-lethal 30% current HP & MP blood/mana sacrifice (always leaves >= 1 HP!)
		float HpSacrificed = 0.f;
		if (Health && Health->Health > 1.f)
		{
			const float RawHpCost = FMath::FloorToFloat(Health->Health * DemonSacrificeCurrentRatio);
			const float SafeHpCost = FMath::Clamp(RawHpCost, 0.f, FMath::Max(0.f, Health->Health - 1.f));
			if (SafeHpCost >= 1.f)
			{
				HpSacrificed = Health->ApplyTrueDamage(SafeHpCost, this);
			}
		}
		Result.TrueDamageDealt = HpSacrificed;

		ManaCost = FMath::FloorToFloat(FMath::Max(0.f, Model->ProfileView().Mana) * DemonSacrificeCurrentRatio);

		const int32 RoundedHp = FMath::RoundToInt(HpSacrificed);
		const int32 RoundedMp = FMath::RoundToInt(ManaCost);
		const int32 PactAtkPctInt = FMath::RoundToInt(DemonPactAtkPct);
		if (bDemonApplyWarPact)
		{
			Result.ResultNarrative = TEXT("暗红血石骤然沸燃！一缕刺骨寒意自心口抽离，随之倒灌而入的却是狂暴炽烈的深渊魔焰，血管仿佛在漆黑契文的灼烧下轰鸣沸腾。");
			Result.SummaryBadge = FString::Printf(
				TEXT("献祭 %d血/%d蓝 · 获得恶魔·战契祈祷（物攻/魔攻 +%d%%，持续 10 分钟）"),
				RoundedHp, RoundedMp, PactAtkPctInt);
		}
		else
		{
			Result.ResultNarrative = TEXT("血石圣杯悄然吞下你的血气与灵力，杯底暗焰翻涌凝结，片刻后在冰冷石座上析出几枚泛着微光的沉重物件。");
			Result.SummaryBadge = FString::Printf(
				TEXT("献祭 %d血/%d蓝 · 获得强化石 ×%lld"),
				RoundedHp, RoundedMp, DemonBountyStones);
		}
	}
	else if (Result.OutcomeType == EDungeonEventOutcomeType::TrapAmbush)
	{
		if (bMirrorPhantomBossFight)
		{
			SpawnMirrorPhantomBoss(Pawn);
			CombatObjective = TEXT("击败首领「镜中虚影」以开启来路与出口门禁");
		}
		else if (bWanderingWatcherFrenziedFight || bWanderingWatcherEyelessFight)
		{
			if (WanderingWatcherCapsule) WanderingWatcherCapsule->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			TransformedWatcher = SpawnWanderingWatcherCombatant(Pawn, bWanderingWatcherFrenziedFight, bWanderingWatcherAmbushSuccess, PC);
			CombatObjective = bWanderingWatcherFrenziedFight ? TEXT("击败「发狂的提灯观者」") : TEXT("击败「无眼观者」");
		}
		else if (bDemonRefusalFight)
		{
			// 「拒绝契约」— statue forces a 2-miner encounter; gates seal until the room is cleared.
			SpawnDemonRefusalSquad(Pawn);
			CombatObjective = TEXT("击杀深渊契约驱使的 2 只矿工以开启来路与出口门禁");
		}
		else
		{
			SpawnAmbushSquad(Pawn, bEliteAmbush, bLightAmbush, bOreSpiderAmbush, bResearcherAmbush);
		}

		if (SpawnedAmbushMonsters.Num() == PreviousMonsterCount
			|| (bDemonRefusalFight && SpawnedAmbushMonsters.Num() - PreviousMonsterCount != DemonRefusalMinerCount)
			|| !SpawnedAmbushMonsters.Last().IsValid())
		{
			DiscardEncounter();
			return NotSettled();
		}
		Result.ResultNarrative = CustomAmbushNarrative.IsEmpty()
			? TEXT("「铛」的一声刺耳铁响！箱盖下的警戒机关骤然触发，暗影中冲出一群矿工！")
			: CustomAmbushNarrative;
		Result.SummaryBadge = CustomAmbushBadge.IsEmpty()
			? TEXT("遭遇伏击 · 周围刷新 2 只矿工与 1 只提灯矿工！")
			: CustomAmbushBadge;
	}
	else if (Result.OutcomeType == EDungeonEventOutcomeType::TrapTrueDamage)
	{
		const float RawDamage = FMath::Max(1.f, FMath::RoundToFloat(Health->MaxHealth * TrapTrueDamageRatio));
		Result.TrueDamageDealt = Health->ApplyTrueDamage(RawDamage, this);

		const int32 RoundedDmg = FMath::RoundToInt(Result.TrueDamageDealt);
		const int32 PctInt = FMath::RoundToInt(TrapTrueDamageRatio * 100.f);
		if (!CustomTrapNarrative.IsEmpty())
		{
			// Keep ResultNarrative strictly event prose (no mechanical damage numbers appended); exact damage stays in SummaryBadge.
			Result.ResultNarrative = CustomTrapNarrative;
			Result.SummaryBadge = CustomTrapBadge.IsEmpty()
				? FString::Printf(TEXT("判定失败 · 受到 %d 点真实伤害（最大生命 %d%%）"), RoundedDmg, PctInt)
				: CustomTrapBadge;
		}
		else
		{
			Result.ResultNarrative = TEXT("「咔哒」一声脆响！隐藏在铁箱扣环下的弹簧机括骤然击发，数枚淬寒铁针穿透护甲直击要害。");
			Result.SummaryBadge = FString::Printf(TEXT("遭遇陷阱 · 受到 %d 点真实伤害（最大生命 %d%%）"), RoundedDmg, PctInt);
		}
	}

	if (!CommitEventProfile(true))
	{
		UE_LOG(LogTemp, Warning, TEXT("[DungeonRandomEvent] Profile commit rejected: %s in %s"), *EventId.ToString(), *RoomCode);
		if (Result.OutcomeType == EDungeonEventOutcomeType::TrapAmbush) DiscardEncounter();
		// Only undo this event's nonlethal loss. Do not rewind death, revival or a different pawn.
		if (Result.TrueDamageDealt > 0.f && Model->RuntimePawn() == Pawn && !Health->IsDead()
			&& FMath::IsNearlyEqual(Health->Health, HealthBefore - Result.TrueDamageDealt, 0.01f))
		{
			Health->Health = HealthBefore;
			Model->SyncRuntime();
			Pawn->ForceNetUpdate();
		}
		return NotSettled();
	}

	bConsumedOnServer = true;
	if (Result.OutcomeType == EDungeonEventOutcomeType::TrapAmbush) LockEncounter(CombatObjective);
	if (bClearPoison)
	{
		if (auto* Poison = Pawn->FindComponentByClass<UMaggotPoisonComponent>())
		{
			Poison->ClearPoison();
			Pawn->ForceNetUpdate();
		}
	}
	if (bShatterEerieMirror)
	{
		bMirrorShattered = true;
		RefreshEerieMirrorVisuals(/*bJustShattered=*/true);
	}
	if (bStokeCampfire)
	{
		bCampfireStoked = true;
		RefreshCampfireVisuals();
	}
	if (bIgniteShrineBrazier)
	{
		bShrineBrazierLit = true;
		RefreshCampfireVisuals();
	}
	if (bWanderingWatcher) SetNetUpdateFrequency(2.f);
	if (IsValid(TransformedWatcher))
	{
		WanderingWatcherStage = 1;
		bWanderingWatcherWalking = false;
		RefreshWanderingWatcherVisuals();
		if (!RoomCode.IsEmpty())
		{
			if (UWorld* W = GetWorld())
			{
				for (TActorIterator<AHedgeMazeDungeonGenerator> It(W); It; ++It)
				{
					if (AHedgeMazeDungeonGenerator* Gen = *It; IsValid(Gen))
					{
						Gen->LockRoomForEncounter(FName(*RoomCode), /*bUseCrimsonSeal=*/true);
					}
				}
			}
		}
	}
	Result.RevealedMapDepth = RevealMapDepth;
	if (RevealMapDepth > 0)
	{
		if (UWorld* World = GetWorld())
		{
			// Broadcast map scout reveal to OTHER teammates in the dungeon (without auto-opening their map mid-combat!).
			// The initiating player's result RPC carries the reveal and originating dialogue ID.
			const FString EventTitle = GetDisplayName();
			const bool bStreamedDungeon = UDungeonRoomSubsystem::Supports(World);
			for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
			{
				if (auto* FPSPC = Cast<AFPSGAMEPlayerController>(It->Get()); FPSPC && FPSPC != PC)
				{
					const auto* Teammate = FPSPC->GetPlayerState<AColdSteelPlayerState>();
					if (!FPSPC->GetPawn() || (Teammate && Teammate->RoomTransferToken.IsValid())
						|| (bStreamedDungeon && !UDungeonRoomSubsystem::IsDungeonPawn(FPSPC->GetPawn()))) continue;
					FPSPC->ClientRevealDungeonMapNodes(RevealMapDepth, /*bAutoOpenMap=*/false, EventTitle, FString());
				}
			}
		}
	}
	ForceNetUpdate();
	Result.bConsumed = true;
	OnEventResolved.Broadcast(this);

	// Immediately extinguish golden/crimson VFX and trigger lid animation, dynamite detonation, or room toxic gas!
	MarkCompletedLocally(PC);
	if (bTriggerDynamiteBlast)
	{
		TriggerDynamiteDetonation();
	}
	else if (bTriggerToxicGasLeak)
	{
		TriggerToxicGasRelease();
	}
	else if (bChest && GetNetMode() == NM_DedicatedServer)
	{
		StartChestOpenAnimation(/*bInstant=*/true);
	}

	UE_LOG(LogTemp, Display, TEXT("[DungeonRandomEvent] Node=%s Room=%s Choice=%d Outcome=%d TrueDmg=%.1f Consumed=%d"),
		*EventId.ToString(), *RoomCode, ChoiceIndex, static_cast<int32>(Result.OutcomeType), Result.TrueDamageDealt, Result.bConsumed ? 1 : 0);

	return Result;
}

void ADungeonRandomEventNode::PlayOutcomeCue(const UObject* WorldContext, EDungeonEventOutcomeType OutcomeType)
{
	if (!WorldContext)
	{
		return;
	}
	const TCHAR* AssetPath = nullptr;
	if (OutcomeType == EDungeonEventOutcomeType::RewardDemonPact)
	{
		AssetPath = DemonPactCueAssetPath;
	}
	else if (OutcomeType == EDungeonEventOutcomeType::RewardBlessing)
	{
		AssetPath = BlessingCueAssetPath;
	}
	else if (OutcomeType == EDungeonEventOutcomeType::RewardPotion
		|| OutcomeType == EDungeonEventOutcomeType::RewardEnhancementStone
		|| OutcomeType == EDungeonEventOutcomeType::RewardSouls)
	{
		AssetPath = RewardCueAssetPath;
	}
	else if (OutcomeType == EDungeonEventOutcomeType::TrapTrueDamage
		|| OutcomeType == EDungeonEventOutcomeType::TrapAmbush
		|| OutcomeType == EDungeonEventOutcomeType::TrapDebuff)
	{
		AssetPath = TrapCueAssetPath;
	}
	if (!AssetPath)
	{
		return;
	}

	USoundBase* Sound = Cast<USoundBase>(StaticLoadObject(USoundBase::StaticClass(), nullptr, AssetPath));
	if (!Sound && OutcomeType == EDungeonEventOutcomeType::RewardBlessing)
	{
		Sound = Cast<USoundBase>(StaticLoadObject(USoundBase::StaticClass(), nullptr, RewardCueAssetPath));
	}
	else if (!Sound && OutcomeType == EDungeonEventOutcomeType::RewardDemonPact)
	{
		Sound = Cast<USoundBase>(StaticLoadObject(USoundBase::StaticClass(), nullptr, TrapCueAssetPath));
	}
	if (Sound)
	{
		UGameplayStatics::PlaySound2D(WorldContext, Sound, 0.95f);
	}
	else
	{
		UE_LOG(LogTemp, Warning, TEXT("[DungeonRandomEvent] Failed loading outcome audio cue: %s"), AssetPath);
	}
}

static FAutoConsoleCommandWithWorld CmdSpawnWanderingWatcherEvent(
	TEXT("fps.Dungeon.SpawnWanderingWatcher"),
	TEXT("Spawns a live HedgeMaze Crimson Event 「游荡的观者 (wanderingWatcher)」 360 cm ahead of the player for direct inspection & testing."),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World)
	{
		if (!World || World->GetNetMode() == NM_Client)
		{
			return;
		}
		APlayerController* PC = World->GetFirstPlayerController();
		APawn* Pawn = PC ? PC->GetPawn() : nullptr;
		if (!IsValid(Pawn))
		{
			return;
		}
		FVector EyeLoc;
		FRotator EyeRot;
		PC->GetPlayerViewPoint(EyeLoc, EyeRot);
		FVector Fwd = EyeRot.Vector();
		Fwd.Z = 0.f;
		Fwd = Fwd.GetSafeNormal(UE_SMALL_NUMBER, Pawn->GetActorForwardVector());
		FVector SpawnLoc = Pawn->GetActorLocation() + Fwd * 360.f;
		FHitResult Hit;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(SpawnWanderingWatcherCmd), true, Pawn);
		if (World->LineTraceSingleByChannel(Hit, SpawnLoc + FVector(0.f, 0.f, 180.f), SpawnLoc - FVector(0.f, 0.f, 320.f), ECC_Visibility, Q))
		{
			SpawnLoc.Z = Hit.ImpactPoint.Z;
		}
		const FRotator FacePlayer(0.f, (-Fwd).Rotation().Yaw, 0.f);
		FActorSpawnParameters SP;
		SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		if (ADungeonRandomEventNode* Node = World->SpawnActor<ADungeonRandomEventNode>(ADungeonRandomEventNode::StaticClass(), SpawnLoc, FacePlayer, SP))
		{
			Node->ConfigureEvent(FName(TEXT("wanderingWatcher")), TEXT("DebugWanderingWatcher"), FMath::Rand(), TEXT("C"));
			UE_LOG(LogTemp, Display, TEXT("[DungeonRandomEvent] Spawned WanderingWatcher at (%.0f, %.0f, %.0f) facing player."), SpawnLoc.X, SpawnLoc.Y, SpawnLoc.Z);
		}
	}));

static FAutoConsoleCommandWithWorld CmdSpawnEerieGlowDeadTreeEvent(
	TEXT("fps.Dungeon.SpawnEerieGlowDeadTree"),
	TEXT("Spawns a live HedgeMaze Gold Event 「诡异的幽光枯树 (eerieGlowDeadTree)」 430 cm ahead of the player, hollow facing them."),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World)
	{
		if (!World || World->GetNetMode() == NM_Client)
		{
			return;
		}
		APlayerController* PC = World->GetFirstPlayerController();
		APawn* Pawn = PC ? PC->GetPawn() : nullptr;
		if (!IsValid(Pawn))
		{
			return;
		}
		FVector EyeLoc;
		FRotator EyeRot;
		PC->GetPlayerViewPoint(EyeLoc, EyeRot);
		FVector Fwd = EyeRot.Vector();
		Fwd.Z = 0.f;
		Fwd = Fwd.GetSafeNormal(UE_SMALL_NUMBER, Pawn->GetActorForwardVector());
		FVector SpawnLoc = Pawn->GetActorLocation() + Fwd * 430.f;
		FHitResult Hit;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(SpawnEerieGlowDeadTreeCmd), true, Pawn);
		if (World->LineTraceSingleByChannel(Hit, SpawnLoc + FVector(0.f, 0.f, 180.f), SpawnLoc - FVector(0.f, 0.f, 320.f), ECC_Visibility, Q))
		{
			SpawnLoc.Z = Hit.ImpactPoint.Z;
		}
		const FRotator FacePlayer(0.f, (-Fwd).Rotation().Yaw, 0.f);
		FActorSpawnParameters SP;
		SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		if (ADungeonRandomEventNode* Node = World->SpawnActor<ADungeonRandomEventNode>(ADungeonRandomEventNode::StaticClass(), SpawnLoc, FacePlayer, SP))
		{
			Node->ConfigureEvent(FName(TEXT("eerieGlowDeadTree")), TEXT("DebugEerieGlowDeadTree"), FMath::Rand(), TEXT("C"));
			UE_LOG(LogTemp, Display, TEXT("[DungeonRandomEvent] Spawned EerieGlowDeadTree at (%.0f, %.0f, %.0f) facing player."), SpawnLoc.X, SpawnLoc.Y, SpawnLoc.Z);
		}
	}));

static FAutoConsoleCommandWithWorld CmdSpawnGhostRoseEvent(
	TEXT("fps.Dungeon.SpawnGhostRose"),
	TEXT("Spawns a live HedgeMaze Gold Event 「幽灵蔷薇 (ghostRose)」 360 cm ahead of the player, blooms facing them."),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World)
	{
		if (!World || World->GetNetMode() == NM_Client)
		{
			return;
		}
		APlayerController* PC = World->GetFirstPlayerController();
		APawn* Pawn = PC ? PC->GetPawn() : nullptr;
		if (!IsValid(Pawn))
		{
			return;
		}
		FVector EyeLoc;
		FRotator EyeRot;
		PC->GetPlayerViewPoint(EyeLoc, EyeRot);
		FVector Fwd = EyeRot.Vector();
		Fwd.Z = 0.f;
		Fwd = Fwd.GetSafeNormal(UE_SMALL_NUMBER, Pawn->GetActorForwardVector());
		FVector SpawnLoc = Pawn->GetActorLocation() + Fwd * 360.f;
		FHitResult Hit;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(SpawnGhostRoseCmd), true, Pawn);
		if (World->LineTraceSingleByChannel(Hit, SpawnLoc + FVector(0.f, 0.f, 180.f), SpawnLoc - FVector(0.f, 0.f, 320.f), ECC_Visibility, Q))
		{
			SpawnLoc.Z = Hit.ImpactPoint.Z;
		}
		const FRotator FacePlayer(0.f, (-Fwd).Rotation().Yaw, 0.f);
		FActorSpawnParameters SP;
		SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		if (ADungeonRandomEventNode* Node = World->SpawnActor<ADungeonRandomEventNode>(ADungeonRandomEventNode::StaticClass(), SpawnLoc, FacePlayer, SP))
		{
			Node->ConfigureEvent(FName(TEXT("ghostRose")), TEXT("DebugGhostRose"), FMath::Rand(), TEXT("C"));
			UE_LOG(LogTemp, Display, TEXT("[DungeonRandomEvent] Spawned GhostRose at (%.0f, %.0f, %.0f) facing player."), SpawnLoc.X, SpawnLoc.Y, SpawnLoc.Z);
		}
	}));
