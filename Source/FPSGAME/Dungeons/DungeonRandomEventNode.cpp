#include "DungeonRandomEventNode.h"
#include "DungeonAttributeCheck.h"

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
#include "../Skills/FPSFireMagicComponent.h"
#include "../Skills/FPSFireballProjectile.h"
#include "../Skills/MeteorAssets.h"
#include "../Survival/FPSSurvivalComponent.h"
#include "../UI/ColdSteelCurrency.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelWorldInteraction.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "../WorldGeneration/VillageInteriorLighting.h"
#include "Components/AudioComponent.h"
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

/** Exact trap true damage ratio for Supply Pile: 20% of player's MaxHealth. */
constexpr float TrapMaxHealthTrueDamageRatio = 0.20f;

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

/** Exact true damage ratio for Abandoned Ore Cart failed pry check: 10% MaxHealth. */
constexpr float OreCartTrapTrueDamageRatio = 0.10f;

/** Exact true damage ratio & mana restore ratio for Exposed Crystal Vein (15% MaxHP shatter / +20% MaxMP arc channel). */
constexpr float CrystalVeinTrapTrueDamageRatio = 0.15f;
constexpr float CrystalVeinManaRestoreRatio = 0.20f;

/** Exact true damage ratio for Dynamite Magazine failed disarm check: 20% MaxHealth blast damage. */
constexpr float DynamiteMagazineTrapTrueDamageRatio = 0.20f;

/** Exact true damage ratios for Toxic Gas Vent failed checks: 12% poison inhalation / 15% pressure valve burst. */
constexpr float ToxicGasVentPoisonDamageRatio = 0.12f;
constexpr float ToxicGasVentBurstDamageRatio = 0.15f;

/** Exact healing & ember-scald ratios for Miner's Ration Campfire Cache (minersRationCache). */
constexpr float RationCacheFullHealHpRatio = 0.45f;
constexpr float RationCacheFullHealMpRatio = 0.30f;
constexpr float RationCacheFailHealHpRatio = 0.15f;
constexpr float RationCacheLuckyHealHpRatio = 0.20f;
constexpr float RationCacheSafeHealHpRatio = 0.20f;
constexpr float RationCacheScaldDamageRatio = 0.10f;

/** Exact rust-clasp injury & safe wind-listening mana recovery ratios for Mine Canary Cage (canaryCage). */
constexpr float CanaryCageTrapTrueDamageRatio = 0.08f;
constexpr float CanaryCageSafeManaRestoreRatio = 0.15f;

/** Exact healing & prayer mana recovery ratios for Mine Spirit Offering Shrine (mineSpiritShrine). */
constexpr float MineSpiritShrineFoodHealHpRatio = 0.25f;
constexpr float MineSpiritShrinePrayerManaRatio = 0.10f;

/** Tunable framework parameters for Karst Mineral Spring (karstMineralSpring, wet/karst small rooms only). */
constexpr float KarstSpringDrinkHydrationGain = 45.f;
constexpr float KarstSpringDrinkSanityGain = 25.f;
constexpr float KarstSpringDrinkHealHpRatio = 0.15f;
constexpr float KarstSpringDrinkFailHydrationGain = 15.f;
constexpr float KarstSpringChillDurationSec = 180.f;
constexpr float KarstSpringCollectHydrationGain = 15.f;
constexpr float KarstSpringWashHydrationGain = 20.f;
constexpr float KarstSpringWashSanityGain = 12.f;
const FVector KarstSpringAudioLocalPos(-4.f, -2.f, 26.f);

/** Tunable framework parameters for Miner's Signal Lantern Post (lanternCode, Gold scout + ambush). */
constexpr double LanternCodeDecodeBaseRatePct = 40.0;
constexpr double LanternCodeFollowBaseRatePct = 35.0;
constexpr int32 LanternCodeDecodeRevealDepth = 2;
constexpr int32 LanternCodeSafeRevealDepth = 1;
constexpr int64 LanternCodeDecodeSouls = 180;
constexpr int64 LanternCodeFollowSoulsMin = 280;
constexpr int64 LanternCodeFollowSoulsMax = 440;
constexpr int64 LanternCodeFollowEnhancementStones = 2;
constexpr int64 LanternCodeSafeSouls = 80;
constexpr float LanternCodeSafeManaRestoreRatio = 0.12f;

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

FString FriendlyItemDisplayName(const FString& ItemDefId)
{
	if (ItemDefId == TEXT("hp_potion")) return TEXT("治疗药水");
	if (ItemDefId == TEXT("hp_potion_medium")) return TEXT("中级生命药水");
	if (ItemDefId == TEXT("hp_potion_high")) return TEXT("高级生命药水");
	if (ItemDefId == TEXT("mp_potion")) return TEXT("魔力药水");
	if (ItemDefId == TEXT("mp_potion_medium")) return TEXT("中级魔法药水");
	if (ItemDefId == TEXT("mp_potion_high")) return TEXT("高级魔法药水");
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
	if (ItemDefId == TEXT("soda_can")) return TEXT("罐装汽水");
	if (ItemDefId == TEXT("beer_1999")) return TEXT("1999啤酒");
	if (ItemDefId == TEXT("wine_baifei")) return TEXT("白非红酒");
	if (ItemDefId == TEXT("beer_dalishi")) return TEXT("大力士精酿");
	if (ItemDefId == TEXT("liquor_chongtian")) return TEXT("冲天");
	if (ItemDefId == TEXT("ue_wooden_torch")) return TEXT("火把");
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

bool ConsumeCarriedOffering(UColdSteelStatusModel* Model, const FString& Def, bool bAllowEquipped)
{
	if (!Model || Def.IsEmpty() || CountCarriedItem(Model, Def, bAllowEquipped) < 1)
	{
		return false;
	}
	Model->SyncRuntime();
	FColdSteelProfile State = Model->Snapshot();
	TArray<int32> PlaceOrder = { 0, 5 };
	if (bAllowEquipped)
	{
		PlaceOrder.Add(1);
	}
	bool bConsumed = false;
	for (int32 Place : PlaceOrder)
	{
		for (int32 i = State.Items.Num() - 1; i >= 0; --i)
		{
			FColdSteelItem& Item = State.Items[i];
			if (Item.Place == Place && Item.Definition == Def && Item.Count > 0)
			{
				Item.Count -= 1;
				bConsumed = true;
				break;
			}
		}
		if (bConsumed)
		{
			break;
		}
	}
	if (!bConsumed)
	{
		return false;
	}
	State.Items.RemoveAll([](const FColdSteelItem& Item) { return Item.Count <= 0; });
	return Model->CommitState(MoveTemp(State));
}
}

ADungeonRandomEventNode::ADungeonRandomEventNode()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	bReplicates = true;
	SetReplicateMovement(false);
	bAlwaysRelevant = true;

	SceneRoot = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(SceneRoot);

	PropMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PropMesh"));
	PropMesh->SetupAttachment(SceneRoot);
	PropMesh->SetCollisionProfileName(TEXT("BlockAll"));
	PropMesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	PropMesh->SetCastShadow(true);
	PropMesh->bAffectDistanceFieldLighting = true;
	PropMesh->bReceivesDecals = false;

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

	if (bConsumedOnServer)
	{
		bBeaconSuppressed = true;
	}
	else if (const APlayerController* LocalPC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr)
	{
		if (IsCompletedFor(LocalPC))
		{
			bBeaconSuppressed = true;
		}
	}

	RefreshVisualAssets();

	if (GetNetMode() == NM_DedicatedServer || bBeaconSuppressed)
	{
		SetBeaconActive(false);
	}
	if (bBeaconSuppressed && IsMysteryChest())
	{
		StartChestOpenAnimation(/*bInstant=*/true);
	}
	if (bToxicGasReleased)
	{
		EnsureRoomHazardVolume();
		StartToxicGasVisuals();
		SetActorTickEnabled(true);
	}
}

void ADungeonRandomEventNode::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	SetActorTickEnabled(false);
	ToxicGasExposureSeconds.Reset();
	if (IsValid(ToxicGasNiagara))
	{
		ToxicGasNiagara->DeactivateImmediate();
		ToxicGasNiagara->DestroyComponent();
		ToxicGasNiagara = nullptr;
	}
	ClearCampfireVisuals();
	ClearSpringAudio();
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
	if (!bAnimatingChestOpen && !bToxicGasReleased)
	{
		SetActorTickEnabled(false);
		return;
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

	if (!bAnimatingChestOpen && !bToxicGasReleased)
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
			StartChestOpenAnimation(/*bInstant=*/false);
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
	return IsDemonStatue() || IsForemanLedger() || IsDynamiteMagazine() || IsToxicGasVent();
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
				SpringWaterMesh->SetStaticMesh(LoadedWater);
				SpringWaterMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				SpringWaterMesh->SetCastShadow(false);
				SpringWaterMesh->SetVisibility(true, true);
				SpringWaterMesh->SetHiddenInGame(false, true);
				SpringWaterMesh->MarkRenderStateDirty();
			}
		}
		else
		{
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
	const bool bCrimson = IsHighRiskCrimsonEvent();

	if (PropMesh)
	{
		const TCHAR* BaseMeshPath = bChest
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
														: (bLanternCode ? LanternCodeMeshAssetPath : SupplyPileMeshAssetPath))))))))))));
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
			else
			{
				// supplyPile, abandonedOreCart & foremanLedger are authored grounded Z=0, front aligned to +X, 1:1 cm scale
				PropMesh->SetRelativeRotation(FRotator::ZeroRotator);
				PropMesh->SetRelativeScale3D(FVector::OneVector);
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

	if (BeaconPillarMesh)
	{
		BeaconPillarMesh->SetRelativeScale3D(
			(bDemon || bGoddess)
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
												: (bCrystal ? FVector(1.10f, 1.10f, 1.08f) : FVector::OneVector))))))))));
	}
	if (BeaconGlowLight)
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

	const bool bDedicated = (GetNetMode() == NM_DedicatedServer);
	const APlayerController* LocalPC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
	const bool bShouldShowBeacon = !bDedicated && !bBeaconSuppressed && !bConsumedOnServer && !IsCompletedFor(LocalPC);

	RefreshCampfireVisuals();
	RefreshSpringVisualsAndAudio();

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
														: (bCart ? OreCartBeaconGlowIntensityCd : DefaultBeaconGlowIntensityCd)))))))))));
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
	if (!Model && GetWorld() && GetWorld()->GetGameInstance())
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
	const FString PlayerKey = BuildPlayerCompletionKey(PC);
	if (CompletedPlayerKeys.Contains(PlayerKey))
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
	const float DistSq = FVector::DistSquared(Pawn->GetActorLocation(), GetActorLocation());
	return DistSq <= FMath::Square(EventServerMaxRangeCm);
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
													: (IsAbandonedOreCart() ? OreCartBeaconGlowIntensityCd : DefaultBeaconGlowIntensityCd)))))))))));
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
	if (IsLanternCode())
	{
		return bCanAct ? TEXT("查探信号灯桩") : TEXT("矿灯已熄");
	}
	if (IsKarstMineralSpring())
	{
		return bCanAct ? TEXT("掬饮滴水石泉") : TEXT("石泉已歇");
	}
	if (IsMineSpiritShrine())
	{
		return bCanAct ? TEXT("查看地灵供龛") : TEXT("供奉已毕");
	}
	if (IsCanaryCage())
	{
		return bCanAct ? TEXT("查看金丝雀笼") : TEXT("金丝雀已放飞");
	}
	if (IsMinersRationCache())
	{
		return bCanAct ? TEXT("查看补给篝火箱") : TEXT("补给已取用");
	}
	if (IsToxicGasVent())
	{
		return bCanAct ? TEXT("检查毒气泄压阀") : TEXT("泄压阀已闭");
	}
	if (IsDynamiteMagazine())
	{
		return bCanAct ? TEXT("检查炸药储藏库") : TEXT("炸药库已封");
	}
	if (IsExposedCrystalVein())
	{
		return bCanAct ? TEXT("开采晶矿脉") : TEXT("矿脉已竭");
	}
	if (IsForemanLedger())
	{
		return bCanAct ? TEXT("翻阅黑账本") : TEXT("账本已封");
	}
	if (IsAbandonedOreCart())
	{
		return bCanAct ? TEXT("检查脱轨矿车") : TEXT("已搜查完毕");
	}
	if (IsDemonStatue())
	{
		return bCanAct ? TEXT("凝视魔像") : TEXT("契约已定");
	}
	if (IsGoddessStatue())
	{
		return bCanAct ? TEXT("向女神祈祷") : TEXT("已承蒙赐福");
	}
	if (IsMysteryChest())
	{
		return bCanAct ? TEXT("查看宝箱") : TEXT("已开启");
	}
	return bCanAct ? TEXT("查看遗物") : TEXT("已搜寻完毕");
}

TArray<FColdSteelSpokenPassage> ADungeonRandomEventNode::BuildIntroPassages() const
{
	TArray<FColdSteelSpokenPassage> Passages;

	FColdSteelSpokenPassage Intro;
	if (IsLanternCode())
	{
		Intro.Text = TEXT("幽暗矿道旁立着一座铁箍石砌基座的旧矿队信号灯桩：粗凿暗橡木立柱顶端斜挑一盏黑铁遮光矿井信号灯，侧开的铁遮光门后，螺纹琥珀透镜正每隔数秒重复闪出「三短一长」的沉稳暗号。柱身铆接的风化石板上留着旧矿队以粉笔刻画的点划暗号表与巷道记号，一旁木垫台上还压着一只锈锁紧闭的铁箍密封箱。\n\n若凭智力对照石板译出暗号并回灯应答，便可借信号网直接点亮前方 2 层未知矿室的真实轮廓；若凭好运不加解码、径直循着尾灯摸向暗处，或许能顺藤摸到锈坏的旧矿队工资箱；亦可直接拉下遮光铁门熄灯静观，稳妥辨明前方 1 层路线再行上路。");
	}
	else if (IsKarstMineralSpring())
	{
		Intro.Text = TEXT("潮湿的溶洞岩壁前层叠堆起三阶灰白钙华石台，一汪澄澈微碧的天然岩泉蓄在光滑的石盆之中。后方悬垂的喀斯特钟乳石尖正不紧不慢地滴落清亮水珠，在碧绿水面上漾开一圈圈柔和涟漪；石沿边静静倚着老矿工留下的铁箍木水勺与木桩铁钩，微暖金辉在水波间微微轻晃。\n\n若凭强健体质俯身痛饮清冽岩泉，不仅能大口补足水分、安定心神，更能冲刷体内淤积的矿毒并令筋骨轻健；若以敏捷手法借木勺承接钟乳石乳，便可灌装成随身可带的净水与清心药剂；也可只轻拭面庞稍作喘息，稳妥上路。");
	}
	else if (IsMineSpiritShrine())
	{
		Intro.Text = TEXT("微暖金光映照着一座老矿工世代立在巷道转角的石砌地灵供龛：厚重玄武岩石座托起高耸的铁箍叠石龛身，上层加高石台上肃立着一尊铜绿斑驳的持镐老矿神铜像；腰高前伸的雕石供案上依次并排摆着三件供具——左侧盛放干粮的浅口石盘、居中敬酒的石铜酒盏，以及右侧堆满冰冷余炭、尚未引燃的铆钉锻铁火盆。\n\n若愿从随身背包中取出熟食干粮、饮品美酒或一支火把供奉给矿道地灵，必将换回实打实的丰厚赐礼（酒馆美酒更受矿神偏爱，火把还可重燃长明火盆并照亮深处矿路）；若随身暂未携带供品，也可先离开搜寻再折返，或空手行矿工礼祈祷。");
	}
	else if (IsCanaryCage())
	{
		Intro.Text = TEXT("微暖金光洒在一座固定于厚重玄武岩底座上的老旧橡木铁箍巡检台：上层悬着一盏铜绿斑驳的穹顶黄铜鸟笼，一只羽色鲜亮的矿井金丝雀正立在木栖棍上轻偏小头，乌黑透亮的小眼睛警觉地凝视着前方幽深矿风的来向；下层暗红拉手抽屉与黄铜卷轴图筒里还留着早年矿区巡检员手绘的通风巷道残图。\n\n若凭敏锐感知轻启铜门放飞金丝雀循风探路，不仅能在地图上一次揭开前方 3 层未知矿室的真实轮廓，还能借金丝雀示警保持高度敏锐；若凭好运细检笼底抽屉与巡检图筒，或许能翻出完好补给与残图；亦可静听清脆啼鸣，稳妥辨明风向。");
	}
	else if (IsMinersRationCache())
	{
		Intro.Text = TEXT("微暖的金辉映照着矿道转角处一处完整的矿工补给营地：厚实玄武岩石台前方围着一圈暖意未绝的石砌篝火坑，弧形石砌隔热矮墙稳稳护住后方那只铆钉铁箍橡木补给箱；箱顶齐整码放着麻绳捆扎的帆布铺盖、干粮铁盒与缝线皮水壶，火塘边石台上还煨着一口厚重铸铁炖锅与旧铁杯。\n\n若凭强健体质挑旺炉火、温热干粮休整片刻，便可大幅恢复血蓝并驱散地底湿寒；若凭好运细翻补给箱夹层暗格，或许还能摸出老矿工私藏的应急药水与私房赏金；也可以稳妥取走干粮即刻上路。");
	}
	else if (IsToxicGasVent())
	{
		Intro.Text = TEXT("暗红微光映照着一座牢牢锚入暗玄武岩石台的铸铁毒气泄压阀：厚重铁柱正中立着斑驳暗红六辐手轮，上方裂纹黄铜压力表的指针已死死顶入赤红超压区，双侧黄铜螺母弯管微微震颤，空气中弥漫着呛喉的硫磺与地底毒瘴味，阀座后方的石台上还紧坐着一只沉甸甸的铆钉挂锁铁箱。\n\n若凭强健体质闭气硬拧主阀，便可强行封堵毒口并撬开阀后封存铁箱夺取重宝；若以敏捷手法巧卸旁路铜螺母安全泄压，还能借清冽矿风振奋身心——但稍有失手，轻则高压崩震伤身，重则呛入矿毒令体力与步履沉滞。");
	}
	else if (IsDynamiteMagazine())
	{
		Intro.Text = TEXT("暗红微光笼罩着一架铁角包边的沉重橡木炸药托盘：敞开的铁箍木箱里整齐码放着三捆渗油的暗红蜡纸炸药卷，箱前摆着铜木压杆起爆箱与盘卷引信绳，右侧紧靠着两只刷有褪色红环的黑火药桶，刺鼻的硝烟与硝化甘油气味弥漫在潮湿矿风之中。\n\n若凭敏捷手法剥离潮湿引信并隔离药卷，或许能从箱底安全取出强化石与丰厚赏金；若以智力测算药量实施定向爆破，还可震开暗壁富矿层——但稍有差池，轻则爆燃炸伤，重则巨响惊动深处矿工围剿。");
	}
	else if (IsExposedCrystalVein())
	{
		Intro.Text = TEXT("岩层崩裂处裸露出一簇交错生长的蓝宝与琥珀晶矿脉，一把采石十字镐仍深深斜楔在暗色矿岩缝隙里。晶柱棱面间游走着细密微弱的魔力微弧，空气里弥漫着臭氧与精纯奥术的清冽气息。\n\n若凭蛮力顺着天然晶理凿取，或许能切下完好的强化晶石；若以智力引导逸散电弧，便可吸纳残余魔力回复自身法力——但高压晶簇极不稳定，一旦失手，轻则晶爆伤身，重则震动引来深层工头与矿工精英围攻。");
	}
	else if (IsForemanLedger())
	{
		Intro.Text = TEXT("暗红微光笼罩着一座饱经矿尘侵蚀的工头值班木案。厚重的黑皮账本被粗大熟铁链死死锁在斜案之上，泛黄纸页间残留着干涸墨渍与令人不安的契约烙印，仿佛仍困着未散的矿工亡魂。\n\n若凭借智力还原暗账编号，或许能取回克扣的矿区物资；若以精神撕毁亡魂债契，也许能赢得亡灵庇护——但一旦失手，恐遭恶毒债印缠身，甚至惊动暴怒的矿洞工头。");
	}
	else if (IsAbandonedOreCart())
	{
		Intro.Text = TEXT("一辆装满杂乱矿石的铁木矿车侧倾脱轨，前轮死死卡在断裂枕木与碎岩之间。倾泻而出的矿渣旁压着一只锈迹斑斑的矿工铁工具箱和半截矿镐，车斗底部的暗影里偶尔传来细微的抓挠声。\n\n靠蛮力将车斗撬起或许能取出压在底下的工具箱，屏息细察车底异响也可能摸清藏着的应急药瓶——你打算如何处置这辆脱轨矿车？");
	}
	else if (IsDemonStatue())
	{
		Intro.Text = TEXT("幽暗岩窟深处矗立着一座深炭玄武岩雕成的魅魔石像。双角如冠、折翼覆背，清冷纤细的面容低眸凝视，双手捧着嵌有暗红血石的古铁圣杯，八角石座刻满古老的深渊契文。\n\n低沉的魅惑回声在颅内响起——若愿献祭当前 30% 的生命与魔力（不会致死），便可换取远超常理的深渊战力或丰厚重礼。你要与恶魔雕像缔结契约吗？");
	}
	else if (IsGoddessStatue())
	{
		Intro.Text = TEXT("幽深岩窟间矗立着一座历经岁月风化却依然圣洁的白色大理石天使女神像。厚实羽翼收拢肩背，女神垂眸凝视前方，右手轻按竖直插地长剑，左手自然搭于倚身鸢盾之上，一缕微暖圣辉自穹顶倾泻而下。\n\n八角石座铭文尚可辨认——向神像虔诚祈祷，可在三道持续 10 分钟的神佑赐福中择一加身。你要向古老女神像祈求哪一种祝福？");
	}
	else if (IsMysteryChest())
	{
		Intro.Text = TEXT("矿道一隅静静陈放着一只铁带箍身、雕着做旧古铜暗纹的沉重宝箱。锁扣早已松动，箱盖微隙间透出隐约金辉，四周却弥漫着煤灰与铁锈交织的诡异死寂。\n\n箱中或许封存着丰厚的灵魂与强化石，但也可能暗藏惊动矿道游魂的警戒机括——你要打开这只神秘宝箱吗？");
	}
	else
	{
		Intro.Text = TEXT("昏暗矿道旁堆着一处早已弃置的冒险者行囊：破损的旧披风下压着磨旧的帆布背包、数支未启封的药水瓶与一只铁皮包角木箱，旁边的铜制防风油灯仍跳动着微弱的余火。\n\n行囊中或许藏着完好的补给药水或强化石，但铁箱扣环边缘隐约缠着一根细若游丝的绊线——你打算如何处置这堆遗物？");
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
	if (!Model && GetWorld() && GetWorld()->GetGameInstance())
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
		Spec.SuccessRatePct = static_cast<float>(Preview.FinalRatePct);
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

	if (IsLanternCode())
	{
		const auto IntCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Intelligence, LanternCodeDecodeBaseRatePct);
		const auto LuckCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Luck, LanternCodeFollowBaseRatePct);
		Choices.Add(MakeCheckChoice(
			TEXT("对照石板暗号表译码并回灯应答"),
			IntCheck,
			TEXT("成功：自动展开地图并以金色脉冲揭露前方 2 层未知矿室轮廓，获中级魔法药水 ×1 与灵魂 · 失败：回错暗号惊动提灯矿工小队伏击"),
			true,
			false));
		Choices.Add(MakeCheckChoice(
			TEXT("不加译码，径直追随最后亮起的矿灯"),
			LuckCheck,
			TEXT("成功：摸到锈坏的密封工资箱，收获丰厚灵魂与强化石 · 失败：误闯巢区惊动蓝晶矿石蜘蛛伏击"),
			true,
			false));
		Choices.Add(MakeSimpleChoice(
			TEXT("拉下遮光门熄灯静默观察"),
			TEXT("零风险保底"),
			TEXT("零战斗风险：熄灯隐蔽并借远方余光自动展开地图，金色脉冲标出前方 1 层矿室轮廓，恢复少量魔力并拾得散落灵魂"),
			false,
			false,
			false));
		Choices.Add(MakeSimpleChoice(TEXT("暂不触碰信号灯，转身离开（可稍后折返）"), TEXT(""), TEXT(""), false, false, true));
		return Choices;
	}
	if (IsKarstMineralSpring())
	{
		const auto ConCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Constitution, 45.0);
		const auto DexCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Agility, 45.0);
		Choices.Add(MakeCheckChoice(
			TEXT("俯身痛饮清冽岩泉，洗去尘毒"),
			ConCheck,
			TEXT("成功：大幅恢复水分与理智、净化全部中毒、回复 15% 生命并获「泉润清心」（回体 +20%/双防 +8%，10 分钟） · 失败：寒泉呛水，小幅补水并附「寒泉滞息」（3 分钟）"),
			true,
			false));
		Choices.Add(MakeCheckChoice(
			TEXT("借铁箍木勺承接石乳，灌装随身净水"),
			DexCheck,
			TEXT("成功：获得矿泉水 ×2 与清心解毒合剂 ×1，并小幅补水 · 失败：石沿湿滑洒漏大半，仍保底收获矿泉水 ×1 与小幅补水"),
			true,
			false));
		Choices.Add(MakeSimpleChoice(
			TEXT("轻掬清泉拂面喘息，稳妥休整"),
			TEXT("零风险保底"),
			TEXT("适度恢复水分与理智，无任何风险"),
			false,
			false,
			false));
		Choices.Add(MakeSimpleChoice(TEXT("暂不饮用，转身离开（可稍后折返）"), TEXT(""), TEXT(""), false, false, true));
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
			TEXT("在石盘上供奉一份随身熟食"),
			*FoodBadge,
			TEXT("必得：强化石 ×2 · 中级生命药水 ×1 · 灵魂 ×260，并立即回复 25% 最大生命（仅消耗随身背包熟食）"),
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
		const TCHAR* DrinkDetail = bDrinkIsBooze
			? TEXT("矿神大悦加码！必得「矿脉庇护」（物攻/魔攻/双防 +12%，10 分钟）· 强化石 ×2 · 灵魂 ×360 · 侦察前方 2 层矿室")
			: TEXT("必得「矿脉庇护」（物攻/魔攻/双防 +12%，10 分钟）· 强化石 ×1 · 灵魂 ×220（献酒馆美酒可升级至强化石 ×2 + 360 魂 + 侦察 2 层）");
		Choices.Add(MakeSimpleChoice(
			TEXT("向石铜酒盏敬献一瓶饮品或美酒"),
			*DrinkBadge,
			DrinkDetail,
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
			TEXT("献出一支随身火把，重燃神龛铁火盆"),
			*TorchBadge,
			TEXT("点燃长明火！必得：强化石 ×3 · 灵魂 ×320 · 侦察前方 3 层矿室 ·「长明照路」（暴击 +6%/回体 +25%/移速 +8%，10 分钟）"),
			bHasTorch,
			false,
			false,
			bHasTorch));

		Choices.Add(MakeSimpleChoice(
			TEXT("空手行矿工礼，默念祈祷"),
			TEXT("零消耗保底"),
			TEXT("无需支付任何物品，获得灵魂 ×80 并恢复 10% 最大魔力"),
			false,
			false,
			false,
			true));

		Choices.Add(MakeSimpleChoice(TEXT("暂不供奉，转身离开（可稍后折返）"), TEXT(""), TEXT(""), false, false, true, true));
		return Choices;
	}
	if (IsCanaryCage())
	{
		const auto WisCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Spirit, 45.0);
		const auto LuckCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Luck, 40.0);
		Choices.Add(MakeCheckChoice(
			TEXT("放飞金丝雀循风探路"),
			WisCheck,
			TEXT("成功：侦察前方 3 层未知矿室、获「金丝雀预警」（暴击率 +8%/移速 +8%，10 分钟）与灵魂 ×220 · 失败：惊动 2 只矿工伏击，但保底侦察前方 1 层"),
			true,
			false));
		Choices.Add(MakeCheckChoice(
			TEXT("轻手翻检笼底抽屉与巡检图筒"),
			LuckCheck,
			TEXT("成功：获得强化石 ×2、中级生命药水 ×1、灵魂 ×300 并侦察前方 2 层未知矿室 · 失败：锈扣弹手受 8% 真伤，仍拾得灵魂 ×80"),
			true,
			false));
		Choices.Add(MakeSimpleChoice(
			TEXT("静听啼鸣辨别风向"),
			TEXT("零风险保底"),
			TEXT("侦察前方 1 层未知矿室，立即恢复 15% 最大魔力并获得灵魂 ×80"),
			false,
			false,
			false));
		Choices.Add(MakeSimpleChoice(TEXT("暂不打扰，轻步离开"), TEXT(""), TEXT(""), false, false, true));
		return Choices;
	}
	if (IsMinersRationCache())
	{
		const auto ConCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Constitution, 45.0);
		const auto LuckCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Luck, 40.0);
		Choices.Add(MakeCheckChoice(
			TEXT("挑旺篝火，热食休整驱散湿寒"),
			ConCheck,
			TEXT("成功：回复 45% 生命与 30% 魔力并获「炉火暖胃」（回血 +4/秒、回体 +20%，10 分钟） · 失败：柴湿呛烟但仍保底回复 15% 生命"),
			true,
			false));
		Choices.Add(MakeCheckChoice(
			TEXT("借火光翻找补给箱底夹层暗格"),
			LuckCheck,
			TEXT("成功：获得中级生命药水 ×2、灵魂 ×320 并回复 20% 生命 · 失败：仅获灵魂 ×60 并被暗炭烫伤受 10% 真伤"),
			true,
			false));
		Choices.Add(MakeSimpleChoice(
			TEXT("取走干粮稍作歇息，稳妥上路"),
			TEXT("零风险保底"),
			TEXT("立即回复 20% 最大生命，无任何风险"),
			false,
			false,
			false));
		Choices.Add(MakeSimpleChoice(TEXT("暂不触碰，转身离开"), TEXT(""), TEXT(""), false, false, true));
		return Choices;
	}
	if (IsToxicGasVent())
	{
		const auto ConCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Constitution, 35.0);
		const auto DexCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Agility, 35.0);
		Choices.Add(MakeCheckChoice(
			TEXT("闭气强拧主阀，撬开阀后封存铁箱"),
			ConCheck,
			TEXT("成功：获得强化石 ×2、中级生命药水 ×2 与灵魂 ×220 · 失败：整间释放绿色毒雾（每 0.5 秒叠 1 层中毒）、受 12% 真伤并附「矿毒侵蚀」"),
			true,
			true));
		Choices.Add(MakeCheckChoice(
			TEXT("巧卸旁路螺母，借压安全泄放毒气"),
			DexCheck,
			TEXT("成功：获得「稳息行者」（移速 +10%/回体 +25%，10 分钟）与灵魂 ×200 · 失败：整间释放绿色毒雾（每 0.5 秒叠 1 层中毒）并受 15% 真伤"),
			true,
			true));
		Choices.Add(MakeSimpleChoice(
			(bLocksExitGate && !bConsumedOnServer)
				? TEXT("暂退准备（未作出抉择前，出口铁闸门仍将封锁）")
				: TEXT("屏息绕行，谨慎离开"),
			TEXT(""), TEXT(""), false, false, true));
		return Choices;
	}
	if (IsDynamiteMagazine())
	{
		const auto DexCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Agility, 30.0);
		const auto IntCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Intelligence, 25.0);
		Choices.Add(MakeCheckChoice(
			TEXT("敏捷排险，拆离潮湿引信与药卷"),
			DexCheck,
			TEXT("成功：获得强化石 ×2 与灵魂 ×360 · 失败：炸药爆燃造成 20% 最大生命真实伤害"),
			true,
			true));
		Choices.Add(MakeCheckChoice(
			TEXT("智力定爆，控量引爆暗壁富矿层"),
			IntCheck,
			TEXT("成功：获得强化石 ×2、中级魔力药水 ×1 与灵魂 ×260 · 失败：巨响引来矿工伏击"),
			true,
			true));
		Choices.Add(MakeSimpleChoice(
			(bLocksExitGate && !bConsumedOnServer)
				? TEXT("暂退准备（未作出抉择前，出口铁闸门仍将封锁）")
				: TEXT("暂不触碰，谨慎离开"),
			TEXT(""), TEXT(""), false, false, true));
		return Choices;
	}
	if (IsExposedCrystalVein())
	{
		const auto StrCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Strength, 35.0);
		const auto IntCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Intelligence, 35.0);
		Choices.Add(MakeCheckChoice(
			TEXT("力量凿矿，顺晶理切下晶簇"),
			StrCheck,
			TEXT("成功：获得强化石 ×2 与灵魂 ×180 · 失败：晶簇碎爆造成 15% 最大生命真实伤害"),
			true,
			false));
		Choices.Add(MakeCheckChoice(
			TEXT("智力导流，引出逸散魔力"),
			IntCheck,
			TEXT("成功：立即恢复 20% 最大魔力并获得中级魔力药水 ×1 与灵魂 ×220 · 失败：惊动工头与矿工精英伏击"),
			true,
			false));
		Choices.Add(MakeSimpleChoice(TEXT("不扰矿脉，安静绕行"), TEXT(""), TEXT(""), false, false, true));
		return Choices;
	}
	if (IsForemanLedger())
	{
		const auto IntCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Intelligence, 30.0);
		const auto WisCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Spirit, 30.0);
		Choices.Add(MakeCheckChoice(
			TEXT("智力查账，核对暗库编号"),
			IntCheck,
			TEXT("成功：取回克扣的矿区物资 · 失败：施加「工头债印」（魔攻 -15%，持续 10 分钟）"),
			true,
			false));
		Choices.Add(MakeCheckChoice(
			TEXT("精神毁账，撕毁亡魂契约"),
			WisCheck,
			TEXT("成功：获得「矿工谢意」（双防 +15%，持续 10 分钟） · 失败：惊动矿洞工头与矿工精英伏击"),
			true,
			true));
		Choices.Add(MakeSimpleChoice(
			(bLocksExitGate && !bConsumedOnServer)
				? TEXT("暂退准备（未作出抉择前，出口铁闸门仍将封锁）")
				: TEXT("合上账本，转身离开"),
			TEXT(""), TEXT(""), false, false, true));
		return Choices;
	}
	if (IsAbandonedOreCart())
	{
		const auto StrCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Strength, 40.0);
		const auto WisCheck = DungeonAttributeCheck::EvaluatePreview(Model, EDungeonCheckAttribute::Spirit, 45.0);
		Choices.Add(MakeCheckChoice(
			TEXT("力量撬车，拉出车底工具箱"),
			StrCheck,
			TEXT("成功：取得强化石与灵魂 · 失败：车斗滑坠造成 10% 真实伤害"),
			true,
			false));
		Choices.Add(MakeCheckChoice(
			TEXT("感知查车，辨听车斗异响"),
			WisCheck,
			TEXT("成功：安全搜出应急药水与灵魂 · 失败：惊动暗处矿工伏击"),
			false,
			false));
		Choices.Add(MakeSimpleChoice(TEXT("绕过矿车，继续前行"), TEXT(""), TEXT(""), false, false, true));
		return Choices;
	}
	if (IsDemonStatue())
	{
		Choices.Add(MakeSimpleChoice(
			TEXT("缔结恶魔战契"),
			TEXT("献祭 30% 当前血蓝"),
			TEXT("不会致死 · 获得「恶魔战契」物理攻击与魔法攻击 +35%（持续 10 分钟）"),
			true,
			true));
		Choices.Add(MakeSimpleChoice(
			TEXT("索取深渊重礼"),
			TEXT("献祭 30% 当前血蓝"),
			TEXT("不会致死 · 立即获得强化石 ×4 与灵魂 ×450"),
			true,
			true));
		Choices.Add(MakeSimpleChoice(
			(bLocksExitGate && !bConsumedOnServer)
				? TEXT("暂退准备（未作出抉择前，出口铁闸门仍将封锁）")
				: TEXT("拒绝契约，转身离开"),
			TEXT(""), TEXT(""), false, false, true));
		return Choices;
	}
	if (IsGoddessStatue())
	{
		Choices.Add(MakeSimpleChoice(
			TEXT("祈求战辉赐福"),
			TEXT("神佑 · 10 分钟"),
			TEXT("物理攻击与魔法攻击 +18%"),
			true,
			false));
		Choices.Add(MakeSimpleChoice(
			TEXT("祈求圣佑庇护"),
			TEXT("神佑 · 10 分钟"),
			TEXT("物理防御与魔法防御 +20% · 生命回复 +3 / 秒"),
			true,
			false));
		Choices.Add(MakeSimpleChoice(
			TEXT("祈求狩月灵佑"),
			TEXT("神佑 · 10 分钟"),
			TEXT("移动速度 +12% · 魔力与体力回复 +35%"),
			true,
			false));
		Choices.Add(MakeSimpleChoice(TEXT("静默行礼离开"), TEXT(""), TEXT(""), false, false, true));
		return Choices;
	}
	if (IsMysteryChest())
	{
		Choices.Add(MakeSimpleChoice(
			TEXT("打开神秘宝箱"),
			TEXT("灵魂 / 强化石"),
			TEXT("可能封存丰厚灵魂与强化石，但也可能触动警戒机括引来矿工伏击"),
			true,
			false));
		Choices.Add(MakeSimpleChoice(TEXT("转身离开"), TEXT(""), TEXT(""), false, false, true));
		return Choices;
	}

	Choices.Add(MakeSimpleChoice(
		TEXT("仔细翻找背包与药囊"),
		TEXT("稳妥搜寻"),
		TEXT("优先寻找完好的补给药水与强化石，避开可疑的铁箱绊线"),
		true,
		false));
	Choices.Add(MakeSimpleChoice(
		TEXT("撬开铁木箱探查暗格"),
		TEXT("高风险偏向"),
		TEXT("更高几率获得强化石，但可能触发绊线陷阱造成真实伤害"),
		false,
		true));
	Choices.Add(MakeSimpleChoice(TEXT("暂不触碰，转身离开"), TEXT(""), TEXT(""), false, false, true));
	return Choices;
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

int32 ADungeonRandomEventNode::SpawnAmbushSquad(APawn* PlayerPawn, bool bEliteForeman, bool bLightSquad, bool bOreSpiderSquad)
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World || !IsValid(PlayerPawn))
	{
		return 0;
	}

	const FVector ChestLoc = GetActorLocation();
	const float BaseYawRad = FMath::DegreesToRadians(GetActorRotation().Yaw);

	// Squad presets:
	// - OreSpider: 1 BlueCrystalOreSpider (60cm capsule, safe in transition rooms!)
	// - EliteForeman: 1 ForemanZombie + 2 MinerZombie
	// - Light: 2 MinerZombie
	// - Normal/Lantern: 2 MinerZombie + 1 LanternMinerZombie
	UClass* OreSpiderClass = FindObject<UClass>(nullptr, TEXT("/Script/FPSGAME.BlueCrystalOreSpider"));
	const TArray<UClass*> SquadClasses = bOreSpiderSquad
		? TArray<UClass*>{ OreSpiderClass ? OreSpiderClass : ALanternMinerZombie::StaticClass() }
		: (bEliteForeman
			? TArray<UClass*>{ AForemanZombie::StaticClass(), AMinerZombie::StaticClass(), AMinerZombie::StaticClass() }
			: (bLightSquad
				? TArray<UClass*>{ AMinerZombie::StaticClass(), AMinerZombie::StaticClass() }
				: TArray<UClass*>{ AMinerZombie::StaticClass(), AMinerZombie::StaticClass(), ALanternMinerZombie::StaticClass() }));

	TArray<FVector> UsedSpots;
	int32 SpawnedCount = 0;

	for (int32 i = 0; i < SquadClasses.Num(); ++i)
	{
		const bool bIsForeman = (SquadClasses[i] == AForemanZombie::StaticClass());
		const bool bIsSpider = (OreSpiderClass != nullptr && SquadClasses[i] == OreSpiderClass);
		const bool bPreferBackSpot = (!bEliteForeman && i == 2) || bIsForeman || bIsSpider;
		const float CapR = bIsSpider ? 60.f : (bIsForeman ? 42.f : 34.f);
		const float CapH = bIsSpider ? 80.f : (bIsForeman ? 122.f : 90.f);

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
		const float HalfHeightZ = bIsSpider ? 82.f : (bIsForeman ? 120.f : 94.f);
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
			SpawnedAmbushMonsters.Add(Monster);
			++SpawnedCount;
		}
	}

	UE_LOG(LogTemp, Display, TEXT("[DungeonRandomEvent] %s ambush spawned %d/%d monsters in room=%s (authoredAnchors=%d)"),
		bEliteForeman ? TEXT("EliteForeman") : (bLightSquad ? TEXT("LightMiner") : TEXT("NormalMiner")),
		SpawnedCount, SquadClasses.Num(), *RoomCode, AmbushSpawnAnchors.Num());
	return SpawnedCount;
}

FDungeonEventResolution ADungeonRandomEventNode::ResolveChoiceOnAuthority(APlayerController* PC, int32 ChoiceIndex)
{
	FDungeonEventResolution Result;
	if (!HasAuthority() || !IsValid(PC))
	{
		return Result;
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

	// Leave option: MineSpiritShrine has 5 choices (0..3=Act, 4=Leave);
	// GoddessStatue, MinersRationCache, CanaryCage, KarstMineralSpring & LanternCode have 4 choices (0..2=Act, 3=Leave);
	// MysteryChest has 2 choices (0=Open, 1=Leave); all 3-choice events (0..1=Act, 2=Leave).
	const int32 LeaveIndex = bSpiritShrine ? 4 : ((bGoddess || bRationCache || bCanaryCage || bKarstSpring || bLanternCode) ? 3 : (bChest ? 1 : 2));
	if (ChoiceIndex == LeaveIndex)
	{
		Result.bConsumed = false;
		return Result;
	}

	APawn* Pawn = PC->GetPawn();
	if (!IsValid(Pawn) || !IsWithinInteractRange(Pawn))
	{
		return Result;
	}

	UFPSCombatHealthComponent* Health = Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
	if (Health && Health->IsDead())
	{
		return Result;
	}

	if (IsCompletedFor(PC))
	{
		Result.bConsumed = true;
		Result.OutcomeType = EDungeonEventOutcomeType::None;
		Result.ResultNarrative = bLanternCode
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
								: (bGoddess
									? TEXT("这座古老女神像的圣辉已经消散，神佑之力早已赐予了前来祈祷的旅人。")
									: (bChest
										? TEXT("这只神秘宝箱已经被开启，里面空空如也。")
										: TEXT("这堆冒险者遗物已经被仔细搜寻过，里面只剩下些风化的碎布与空瓶。")))))))))))));
		Result.SummaryBadge = GetInteractVerb(/*bCanAct=*/false);
		return Result;
	}

	if (ChoiceIndex < 0 || ChoiceIndex >= LeaveIndex)
	{
		return Result;
	}

	UColdSteelStatusModel* Model = ColdSteelAuthority::ForPawn(Pawn);
	if (!Model && GetWorld() && GetWorld()->GetGameInstance())
	{
		Model = GetWorld()->GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
	}

	const FString PlayerKey = BuildPlayerCompletionKey(PC);
	const uint32 EventSalt = bChest ? 541u : (bGoddess ? 997u : (bDemon ? 1483u : (bCart ? 2027u : (bLedger ? 2659u : (bCrystal ? 3217u : (bDynamite ? 3823u : (bToxicGas ? 4421u : (bRationCache ? 5003u : (bCanaryCage ? 5641u : (bSpiritShrine ? 6217u : (bKarstSpring ? 6841u : (bLanternCode ? 7457u : 131u))))))))))));
	const uint32 RollSeed = HashCombine(
		HashCombine(static_cast<uint32>(EventSeed), GetTypeHash(RoomCode)),
		HashCombine(GetTypeHash(PlayerKey), static_cast<uint32>(ChoiceIndex * 7919) + EventSalt));
	FRandomStream Rng(static_cast<int32>(RollSeed));
	const float Roll = Rng.FRand();

	TArray<TPair<FString, int64>> Loot;
	FName BlessingBuffId = NAME_None;
	TMap<FName, float> BlessingEffects;
	float StatusDurationSec = GoddessBlessDurationSec;
	bool bDemonApplyWarPact = false;
	bool bEliteAmbush = false;
	bool bLightAmbush = false;
	bool bOreSpiderAmbush = false;
	bool bTriggerDynamiteBlast = false;
	bool bTriggerToxicGasLeak = false;
	bool bStokeCampfire = false;
	bool bIgniteShrineBrazier = false;
	bool bConsumedCarriedOffering = false;
	int32 RevealMapDepth = 0;
	float RestoreHealthMaxRatio = 0.f;
	float RestoreManaMaxRatio = 0.f;
	float RestoreHydrationAmount = 0.f;
	float RestoreSanityAmount = 0.f;
	bool bClearPoison = false;
	float TrapTrueDamageRatio = TrapMaxHealthTrueDamageRatio;
	FString CustomTrapNarrative;
	FString CustomTrapBadge;
	FString CustomAmbushNarrative;
	FString CustomAmbushBadge;

	if (bLanternCode)
	{
		// Mine-Exclusive Event #10: Miner's Signal Lantern Post (lanternCode, Gold scout + payroll/ambush)
		if (ChoiceIndex == 0)
		{
			const auto CheckRes = DungeonAttributeCheck::ExecuteRoll(Model, EDungeonCheckAttribute::Intelligence, LanternCodeDecodeBaseRatePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardPotion;
				RevealMapDepth = LanternCodeDecodeRevealDepth;
				Loot.Add({ TEXT("mp_potion_medium"), 1 });
				Loot.Add({ FString(ColdSteelCurrency::Definition), LanternCodeDecodeSouls });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你迅速对照石板上的点划暗号表拉动遮光门回灯应答，远处幽深矿道里接连闪回一串清晰应和！暗号标出了塌方、补给点与一条安全近路——地图已自动展开并以金色脉冲标出前方 %d 层未知矿室轮廓，同时收获中级魔法药水 ×1 与灵魂 ×%lld！"),
					*CheckLine, LanternCodeDecodeRevealDepth, LanternCodeDecodeSouls);
				Result.SummaryBadge = FString::Printf(
					TEXT("智力译码成功 · 揭露前方 %d 层矿室 · 中级魔法药水 ×1 · 灵魂 ×%lld"),
					LanternCodeDecodeRevealDepth, LanternCodeDecodeSouls);
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
				bEliteAmbush = false;
				bLightAmbush = false;
				CustomAmbushNarrative = FString::Printf(
					TEXT("%s\n\n你拉错了一拍遮光节拍！对面巷道骤然响起急促警哨与摇铃回声，1 只提灯矿工率领 2 只巡逻矿工立刻朝信号灯桩扑杀而来！"),
					*CheckLine);
				CustomAmbushBadge = TEXT("译码失败 · 提灯矿工 ×1 + 矿工 ×2 伏击！");
			}
		}
		else if (ChoiceIndex == 1)
		{
			const auto CheckRes = DungeonAttributeCheck::ExecuteRoll(Model, EDungeonCheckAttribute::Luck, LanternCodeFollowBaseRatePct, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
				const int64 PaySouls = static_cast<int64>(Rng.RandRange(
					static_cast<int32>(LanternCodeFollowSoulsMin / 10),
					static_cast<int32>(LanternCodeFollowSoulsMax / 10)) * 10);
				Loot.Add({ TEXT("enhancement_stone"), LanternCodeFollowEnhancementStones });
				Loot.Add({ FString(ColdSteelCurrency::Definition), PaySouls });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你没有理会暗号表，凭直觉顺着尾灯微光拐进侧后暗隅——一束余光正巧落在一只锁扣早已锈坏的旧矿队密封工资箱上！你顺利起出强化石 ×%lld 与灵魂 ×%lld！"),
					*CheckLine, LanternCodeFollowEnhancementStones, PaySouls);
				Result.SummaryBadge = FString::Printf(
					TEXT("幸运追灯成功 · 强化石 ×%lld · 灵魂 ×%lld"),
					LanternCodeFollowEnhancementStones, PaySouls);
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
				bOreSpiderAmbush = true;
				CustomAmbushNarrative = FString::Printf(
					TEXT("%s\n\n追随尾灯踏入暗处的一刹那，头顶岩缝猛然传来蓝晶摩擦的尖锐咔哒声——灯光将你引向了矿石蜘蛛的伏击巢区！1 只蓝晶矿石蜘蛛自暗影猛扑而下！"),
					*CheckLine);
				CustomAmbushBadge = TEXT("追灯失败 · 蓝晶矿石蜘蛛精英伏击！");
			}
		}
		else
		{
			Result.OutcomeType = EDungeonEventOutcomeType::RewardSouls;
			RevealMapDepth = LanternCodeSafeRevealDepth;
			RestoreManaMaxRatio = LanternCodeSafeManaRestoreRatio;
			Loot.Add({ FString(ColdSteelCurrency::Definition), LanternCodeSafeSouls });
			Result.ResultNarrative = FString::Printf(
				TEXT("你没有贸然回灯，而是顺手拉下遮光铁门掩去自身光源，静静循着远处信号灯熄灭前的微光辨明了前方 %d 层矿室的通道走向——地图已自动展开标出轮廓，顺手回复 12%% 最大魔力并拾得灯桩底座旁的灵魂 ×%lld。"),
				LanternCodeSafeRevealDepth, LanternCodeSafeSouls);
			Result.SummaryBadge = FString::Printf(
				TEXT("零风险保底 · 侦察前方 %d 层矿室 · 回蓝 12%% · 灵魂 ×%lld"),
				LanternCodeSafeRevealDepth, LanternCodeSafeSouls);
		}
	}
	else if (bKarstSpring)
	{
		// Mine-Exclusive Event #9: Karst Mineral Spring (karstMineralSpring, Gold wet/karst-only sustain & water/SAN event)
		if (ChoiceIndex == 0)
		{
			const auto CheckRes = DungeonAttributeCheck::ExecuteRoll(Model, EDungeonCheckAttribute::Constitution, 45.0, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardBlessing;
				RestoreHydrationAmount = KarstSpringDrinkHydrationGain;
				RestoreSanityAmount = KarstSpringDrinkSanityGain;
				RestoreHealthMaxRatio = KarstSpringDrinkHealHpRatio;
				bClearPoison = true;
				BlessingBuffId = TEXT("karstSpringVitality");
				BlessingEffects.Add(TEXT("staminaRegenPercent"), 20.f);
				BlessingEffects.Add(TEXT("defPercent"), 8.f);
				BlessingEffects.Add(TEXT("mdefPercent"), 8.f);
				StatusDurationSec = MineEventStatusDurationSec;
				const UMaggotPoisonComponent* PoisonComp = Pawn->FindComponentByClass<UMaggotPoisonComponent>();
				const bool bHadPoison = (PoisonComp && PoisonComp->Stacks > 0);
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你稳住呼吸，俯身连饮数口冰凉微甘的喀斯特岩泉。清冽水意顺喉而下，瞬间涤去肺腑矿尘与沉沉倦意%s——大幅恢复水分与理智、回复 15%% 最大生命，并在接下来 10 分钟内获得【泉润清心】（体力恢复 +20%%、双防 +8%%）！"),
					*CheckLine,
					bHadPoison ? TEXT("，体内残留的中毒症状亦随之彻底净化") : TEXT(""));
				Result.SummaryBadge = bHadPoison
					? TEXT("体质检定成功 · 净毒 · 补水/理智 · 回血 15% · 泉润清心（10 分钟）")
					: TEXT("体质检定成功 · 补水/理智 · 回血 15% · 泉润清心（10 分钟）");
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapDebuff;
				RestoreHydrationAmount = KarstSpringDrinkFailHydrationGain;
				BlessingBuffId = TEXT("karstSpringChill");
				BlessingEffects.Add(TEXT("moveSpeedPercent"), -8.f);
				BlessingEffects.Add(TEXT("staminaRegenPercent"), -15.f);
				StatusDurationSec = KarstSpringChillDurationSec;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n久行干渴之下饮得太急，刺骨冰凉的地底岩泉呛得你连连咳嗽，一股寒意直贯四肢——虽小幅解渴，却沾染了 3 分钟【寒泉滞息】（移速 -8%%、体力恢复 -15%%）。"),
					*CheckLine);
				Result.SummaryBadge = TEXT("体质检定失败 · 小幅补水 · 附带寒泉滞息（3 分钟）");
			}
		}
		else if (ChoiceIndex == 1)
		{
			const auto CheckRes = DungeonAttributeCheck::ExecuteRoll(Model, EDungeonCheckAttribute::Agility, 45.0, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardPotion;
				RestoreHydrationAmount = KarstSpringCollectHydrationGain;
				Loot.Add({ TEXT("mineral_water"), 2 });
				Loot.Add({ TEXT("purify_elixir"), 1 });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你顺手执起石沿旁的铁箍木水勺，稳稳承接钟乳石尖滴落的澄澈石乳并仔细分装封口——获得了矿泉水 ×2、清心解毒合剂 ×1，顺带抿了一口清泉解渴！"),
					*CheckLine);
				Result.SummaryBadge = TEXT("敏捷检定成功 · 矿泉水 ×2 · 清心解毒合剂 ×1 · 小幅补水");
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardPotion;
				RestoreHydrationAmount = KarstSpringCollectHydrationGain;
				Loot.Add({ TEXT("mineral_water"), 1 });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n长满青苔的钙华石沿比预想中湿滑，手腕一滑将大半勺清泉洒回了石盆，只勉强封存下矿泉水 ×1，顺手润了润干涩的喉咙。"),
					*CheckLine);
				Result.SummaryBadge = TEXT("敏捷检定失败 · 保底获得矿泉水 ×1 · 小幅补水");
			}
		}
		else
		{
			Result.OutcomeType = EDungeonEventOutcomeType::RewardPotion;
			RestoreHydrationAmount = KarstSpringWashHydrationGain;
			RestoreSanityAmount = KarstSpringWashSanityGain;
			Result.ResultNarrative = TEXT("你没有贪多，只是轻掬一捧清冽岩泉拍净面颊矿灰并浅啜润喉。冰凉清爽的触感令紧绷神经缓缓舒展，水分与理智随之安稳回升。");
			Result.SummaryBadge = TEXT("零风险保底 · 适度恢复水分与理智");
		}
	}
	else if (bSpiritShrine)
	{
		// Mine-Exclusive Event #8: Mine Spirit Offering Shrine (mineSpiritShrine, Gold carried-item payment event)
		if (ChoiceIndex == 0)
		{
			FString FoodDef;
			int64 FoodCnt = 0;
			if (!FindCarriedOffering(Model, GetShrineFoodCandidates(), /*bAllowEquipped=*/false, FoodDef, FoodCnt)
				|| !ConsumeCarriedOffering(Model, FoodDef, /*bAllowEquipped=*/false))
			{
				Result.bConsumed = false;
				Result.OutcomeType = EDungeonEventOutcomeType::None;
				Result.ResultNarrative = TEXT("你翻找了一遍随身背包，并未找到可供奉的熟食干粮。供龛依旧静静等待，你可以稍后再来。");
				Result.SummaryBadge = TEXT("缺少随身食物 · 未消耗节点");
				return Result;
			}
			bConsumedCarriedOffering = true;
			Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
			Loot.Add({ TEXT("enhancement_stone"), 2 });
			Loot.Add({ TEXT("hp_potion_medium"), 1 });
			Loot.Add({ FString(ColdSteelCurrency::Definition), 260 });
			RestoreHealthMaxRatio = MineSpiritShrineFoodHealHpRatio;
			const FString PaidName = FriendlyItemDisplayName(FoodDef);
			Result.ResultNarrative = FString::Printf(
				TEXT("你将随身携带的【%s ×1】郑重摆上左侧浅口石盘。一阵温润地脉暖流自石龛底座升腾而起，冲淡了满身矿尘疲惫——老矿神回赠了强化石 ×2、中级生命药水 ×1 与灵魂 ×260，并为你恢复了 25%% 最大生命！"),
				*PaidName);
			Result.SummaryBadge = FString::Printf(
				TEXT("供奉 %s ×1 · 强化石 ×2 · 中级生命药水 ×1 · 灵魂 ×260 · 回血 25%%"),
				*PaidName);
		}
		else if (ChoiceIndex == 1)
		{
			FString DrinkDef;
			int64 DrinkCnt = 0;
			const bool bIsBooze = FindCarriedOffering(Model, GetShrineBoozeCandidates(), /*bAllowEquipped=*/false, DrinkDef, DrinkCnt);
			const bool bFoundDrink = bIsBooze || FindCarriedOffering(Model, GetShrineWaterCandidates(), /*bAllowEquipped=*/false, DrinkDef, DrinkCnt);
			if (!bFoundDrink || !ConsumeCarriedOffering(Model, DrinkDef, /*bAllowEquipped=*/false))
			{
				Result.bConsumed = false;
				Result.OutcomeType = EDungeonEventOutcomeType::None;
				Result.ResultNarrative = TEXT("你翻检了随身行囊，手头暂时没有饮品或酒水可以斟入酒盏。供龛仍在等候，可稍后折返。");
				Result.SummaryBadge = TEXT("缺少随身饮品/酒水 · 未消耗节点");
				return Result;
			}
			bConsumedCarriedOffering = true;
			Result.OutcomeType = EDungeonEventOutcomeType::RewardBlessing;
			BlessingBuffId = TEXT("mineSpiritFavor");
			BlessingEffects.Add(TEXT("atkPercent"), 12.f);
			BlessingEffects.Add(TEXT("matkPercent"), 12.f);
			BlessingEffects.Add(TEXT("defPercent"), 12.f);
			BlessingEffects.Add(TEXT("mdefPercent"), 12.f);
			StatusDurationSec = MineEventStatusDurationSec;
			const FString PaidName = FriendlyItemDisplayName(DrinkDef);
			if (bIsBooze)
			{
				Loot.Add({ TEXT("enhancement_stone"), 2 });
				Loot.Add({ FString(ColdSteelCurrency::Definition), 360 });
				RevealMapDepth = 2;
				Result.ResultNarrative = FString::Printf(
					TEXT("你将珍藏的酒馆美酒【%s ×1】满斟入石铜酒盏！醇厚酒香在石龛间弥漫开来，青铜矿神像仿佛微微颔首——矿神大悦赐下【矿脉庇护】（物攻/魔攻/双防 +12%%，持续 10 分钟），额外回赠强化石 ×2、灵魂 ×360，并借地脉回声为你揭露前方 2 层未知矿室！"),
					*PaidName);
				Result.SummaryBadge = FString::Printf(
					TEXT("美酒加码 %s ×1 · 矿脉庇护（10 分钟）· 强化石 ×2 · 灵魂 ×360 · 侦察 2 层"),
					*PaidName);
			}
			else
			{
				Loot.Add({ TEXT("enhancement_stone"), 1 });
				Loot.Add({ FString(ColdSteelCurrency::Definition), 220 });
				Result.ResultNarrative = FString::Printf(
					TEXT("你将随身的【%s ×1】缓缓斟满石铜酒盏。清冽水光映出矿神古像的柔和光泽——你获得了【矿脉庇护】（物攻/魔攻/双防 +12%%，持续 10 分钟），并在石盘暗缝中收获强化石 ×1 与灵魂 ×220！"),
					*PaidName);
				Result.SummaryBadge = FString::Printf(
					TEXT("敬献 %s ×1 · 矿脉庇护（10 分钟）· 强化石 ×1 · 灵魂 ×220"),
					*PaidName);
			}
		}
		else if (ChoiceIndex == 2)
		{
			if (!ConsumeCarriedOffering(Model, TEXT("ue_wooden_torch"), /*bAllowEquipped=*/true))
			{
				Result.bConsumed = false;
				Result.OutcomeType = EDungeonEventOutcomeType::None;
				Result.ResultNarrative = TEXT("你摸遍了行囊与腰间，并未带着可献上的火把。铁火盆里的余炭依旧冰冷，可备妥火把后再来点亮。");
				Result.SummaryBadge = TEXT("缺少随身火把 · 未消耗节点");
				return Result;
			}
			bConsumedCarriedOffering = true;
			bIgniteShrineBrazier = true;
			Result.OutcomeType = EDungeonEventOutcomeType::RewardBlessing;
			BlessingBuffId = TEXT("eternalTorchGrace");
			BlessingEffects.Add(TEXT("critChanceFlat"), 6.f);
			BlessingEffects.Add(TEXT("staminaRegenPercent"), 25.f);
			BlessingEffects.Add(TEXT("moveSpeedPercent"), 8.f);
			StatusDurationSec = MineEventStatusDurationSec;
			Loot.Add({ TEXT("enhancement_stone"), 3 });
			Loot.Add({ FString(ColdSteelCurrency::Definition), 320 });
			RevealMapDepth = 3;
			Result.ResultNarrative = TEXT("你将随身的一支【火把 ×1】投入右侧锻铁火盆——沉寂多年的冷炭轰然复燃，温暖澄澈的橘红火焰瞬间照亮了整座石龛与高台铜像！借着长明地脉之火，前方 3 层未知矿室的真实轮廓即刻浮现于地图之上，你获得强化石 ×3、灵魂 ×320 与 10 分钟【长明照路】（暴击率 +6%、体力恢复 +25%、移动速度 +8%）！");
			Result.SummaryBadge = TEXT("献上火把 ×1 · 点燃长明火 · 侦察 3 层 · 强化石 ×3 · 灵魂 ×320 · 长明照路");
		}
		else
		{
			Result.OutcomeType = EDungeonEventOutcomeType::RewardSouls;
			RestoreManaMaxRatio = MineSpiritShrinePrayerManaRatio;
			Loot.Add({ FString(ColdSteelCurrency::Definition), 80 });
			Result.ResultNarrative = TEXT("你未携多余补给，便依老矿工的规矩向高台青铜矿神像躬身叩拳致意。微弱而安定的地脉清气拂过眉心，为你恢复了 10% 最大魔力，案角石缝里静静躺着前人遗留的灵魂 ×80。");
			Result.SummaryBadge = TEXT("零消耗保底 · 灵魂 ×80 · 恢复 10% 最大魔力");
		}
	}
	else if (bCanaryCage)
	{
		// Mine-Exclusive Event #7: Mine Canary Cage (canaryCage, Gold scout + War-Fog map reveal + crit/speed buff)
		if (ChoiceIndex == 0)
		{
			const auto CheckRes = DungeonAttributeCheck::ExecuteRoll(Model, EDungeonCheckAttribute::Spirit, 45.0, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardBlessing;
				RevealMapDepth = 3;
				BlessingBuffId = TEXT("canaryAlert");
				BlessingEffects.Add(TEXT("critChanceFlat"), 8.f);
				BlessingEffects.Add(TEXT("moveSpeedPercent"), 8.f);
				StatusDurationSec = MineEventStatusDurationSec;
				Loot.Add({ FString(ColdSteelCurrency::Definition), 220 });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你轻声安抚后推开铜门，金丝雀振翅掠入幽暗风道，清脆的鸣叫在深处岔口接连回响！你的地图即刻勾勒出前方 3 层未知矿室的真实轮廓，警觉直觉随之绷紧——获得【金丝雀预警】（暴击率 +8%%、移动速度 +8%%，持续 10 分钟）与灵魂 ×220！"),
					*CheckLine);
				Result.SummaryBadge = TEXT("侦察成功 · 揭露前方 3 层未知矿室 · 金丝雀预警（10 分钟）· 灵魂 ×220");
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
				bLightAmbush = true;
				RevealMapDepth = 1;
				CustomAmbushNarrative = FString::Printf(
					TEXT("%s\n\n铜门刚一开启，受惊的金丝雀拍打着羽翼尖鸣乱窜，瞬间惊动了藏在暗巷里的 2 只游荡矿工！混乱中你仍凭它的飞掠方向保底探明了前方 1 层未知矿室的轮廓——先击退扑来的矿工！"),
					*CheckLine);
				CustomAmbushBadge = TEXT("检定失败 · 惊动 2 只矿工伏击 · 保底侦察前方 1 层矿室");
			}
		}
		else if (ChoiceIndex == 1)
		{
			const auto CheckRes = DungeonAttributeCheck::ExecuteRoll(Model, EDungeonCheckAttribute::Luck, 40.0, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
				RevealMapDepth = 2;
				Loot.Add({ TEXT("enhancement_stone"), 2 });
				Loot.Add({ TEXT("hp_potion_medium"), 1 });
				Loot.Add({ FString(ColdSteelCurrency::Definition), 300 });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你顺手拉开笼底抽屉并旋开黄铜图筒——里面竟藏着一卷标注清晰的老矿区通风详图与巡检员私存补给！地图即刻显露前方 2 层未知矿室，同时收获强化石 ×2、中级生命药水 ×1 与灵魂 ×300！"),
					*CheckLine);
				Result.SummaryBadge = TEXT("幸运检定成功 · 揭露前方 2 层 · 强化石 ×2 · 中级生命药水 ×1 · 灵魂 ×300");
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapTrueDamage;
				TrapTrueDamageRatio = CanaryCageTrapTrueDamageRatio;
				Loot.Add({ FString(ColdSteelCurrency::Definition), 80 });
				CustomTrapNarrative = FString::Printf(
					TEXT("%s\n\n抽屉内的锈蚀弹簧卡扣猛然弹回划伤了你的手背！巡检图筒里只剩受潮发霉的碎纸，你只在夹缝里摸出散落的灵魂 ×80。"),
					*CheckLine);
				CustomTrapBadge = TEXT("幸运检定失败 · 锈扣弹伤真伤 8% · 拾得灵魂 ×80");
			}
		}
		else
		{
			Result.OutcomeType = EDungeonEventOutcomeType::RewardSouls;
			RevealMapDepth = 1;
			RestoreManaMaxRatio = CanaryCageSafeManaRestoreRatio;
			Loot.Add({ FString(ColdSteelCurrency::Definition), 80 });
			Result.ResultNarrative = TEXT("你没有惊扰笼中的生灵，只是静立一旁聆听金丝雀迎风而起的长短啼鸣，顺着微凉矿风辨明了前方 1 层未知矿室的通道轮廓，并沉心调息回复了 15% 最大魔力，顺手拾得台面遗落的灵魂 ×80。");
			Result.SummaryBadge = TEXT("零风险保底 · 侦察前方 1 层矿室 · 回蓝 15% · 灵魂 ×80");
		}
	}
	else if (bRationCache)
	{
		// Mine-Exclusive Event #6: Miner's Ration Campfire Cache (minersRationCache, Gold sustain + first Luck check)
		if (ChoiceIndex == 0)
		{
			const auto CheckRes = DungeonAttributeCheck::ExecuteRoll(Model, EDungeonCheckAttribute::Constitution, 45.0, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardBlessing;
				BlessingBuffId = TEXT("hearthWarmth");
				BlessingEffects.Add(TEXT("hpRegenFlat"), 4.f);
				BlessingEffects.Add(TEXT("staminaRegenPercent"), 20.f);
				StatusDurationSec = MineEventStatusDurationSec;
				RestoreHealthMaxRatio = RationCacheFullHealHpRatio;
				RestoreManaMaxRatio = RationCacheFullHealMpRatio;
				bStokeCampfire = true;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你拨旺石圈里的橡木炭火，在铸铁炖锅里温热咸肉与麦饼。滚烫暖流迅速驱散地底湿寒——立即恢复 45%% 最大生命与 30%% 最大魔力，并在接下来 10 分钟内获得【炉火暖胃】（生命恢复 +4/秒、体力恢复 +20%%）！"),
					*CheckLine);
				Result.SummaryBadge = TEXT("检定成功 · 回血 45% / 回蓝 30% · 获得炉火暖胃（10 分钟）");
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardPotion;
				RestoreHealthMaxRatio = RationCacheFailHealHpRatio;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n底层的潮湿木柴腾起一阵浓烟呛得你连连咳嗽，未能将炉火烧旺。你只得草草咽下冷硬的铁盒干粮与清水——虽无增益，仍保底恢复了 15%% 最大生命。"),
					*CheckLine);
				Result.SummaryBadge = TEXT("检定失败 · 柴湿呛烟 · 保底回复 15% 最大生命");
			}
		}
		else if (ChoiceIndex == 1)
		{
			const auto CheckRes = DungeonAttributeCheck::ExecuteRoll(Model, EDungeonCheckAttribute::Luck, 40.0, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardPotion;
				Loot.Add({ TEXT("hp_potion_medium"), 2 });
				Loot.Add({ FString(ColdSteelCurrency::Definition), 320 });
				RestoreHealthMaxRatio = RationCacheLuckyHealHpRatio;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n借着摇曳火光，你的指尖在橡木补给箱底层摸到一块松动活板——暗格里整整齐齐藏着老矿工的私房补给：中级生命药水 ×2、灵魂 ×320，顺手咽下的应急干粮也为你恢复了 20%% 最大生命！"),
					*CheckLine);
				Result.SummaryBadge = TEXT("幸运检定成功 · 中级生命药水 ×2 · 灵魂 ×320 · 回血 20%");
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapTrueDamage;
				TrapTrueDamageRatio = RationCacheScaldDamageRatio;
				Loot.Add({ FString(ColdSteelCurrency::Definition), 60 });
				CustomTrapNarrative = FString::Printf(
					TEXT("%s\n\n箱底并无暗格，起身时脚滑踢翻了火塘边滚烫的暗炭！你只拾得散落的灵魂 ×60，小腿却被飞溅的灼热灰烬烫伤。"),
					*CheckLine);
				CustomTrapBadge = TEXT("幸运检定失败 · 获得灵魂 ×60 · 暗炭烫伤真伤 10%");
			}
		}
		else
		{
			Result.OutcomeType = EDungeonEventOutcomeType::RewardPotion;
			RestoreHealthMaxRatio = RationCacheSafeHealHpRatio;
			Result.ResultNarrative = TEXT("你没有冒然折腾火塘或翻撬木箱，只是从箱顶铁盒里取用了一整份干净干粮与皮囊清水，靠着隔热石墙稍作歇息——稳妥恢复了 20% 最大生命。");
			Result.SummaryBadge = TEXT("零风险保底 · 立即回复 20% 最大生命");
		}
	}
	else if (bToxicGas)
	{
		// Mine-Exclusive Event #5: Abandoned Mine Toxic Gas Relief Valve (toxicGasVent)
		// [PLACEHOLDER REWARD HOOK]: Rewards below use minimal placeholder grants until custom reward system plugs in.
		if (ChoiceIndex == 0)
		{
			const auto CheckRes = DungeonAttributeCheck::ExecuteRoll(Model, EDungeonCheckAttribute::Constitution, 35.0, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
				Loot.Add({ TEXT("enhancement_stone"), 2 });
				Loot.Add({ TEXT("hp_potion_medium"), 2 });
				Loot.Add({ FString(ColdSteelCurrency::Definition), 220 });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你强忍刺鼻硫磺毒雾死死咬牙拧紧暗红手轮，高压表针应声回落！你顺势撬开阀后坐实的铆钉挂锁铁箱，起出了完好的强化石 ×2、中级生命药水 ×2 与灵魂 ×220。"),
					*CheckLine);
				Result.SummaryBadge = TEXT("体质检定成功 · 强化石 ×2 · 中级生命药水 ×2 · 灵魂 ×220");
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
					TEXT("%s\n\n锈死的手轮猛然打滑，浓烈刺喉的绿色毒雾瞬间自阀体喷涌并吞没整间矿室！你呛入毒瘴陷入【矿毒侵蚀】（10 分钟），房间内每停留 0.5 秒都将叠加 1 层【中毒】——立刻撤离！"),
					*CheckLine);
				CustomTrapBadge = TEXT("毒气失控！每 0.5 秒叠 1 层中毒 · 真伤 12% + 矿毒侵蚀 10 分钟");
			}
		}
		else
		{
			const auto CheckRes = DungeonAttributeCheck::ExecuteRoll(Model, EDungeonCheckAttribute::Agility, 35.0, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardBlessing;
				BlessingBuffId = TEXT("steadyBreather");
				BlessingEffects.Add(TEXT("moveSpeedPercent"), 10.f);
				BlessingEffects.Add(TEXT("staminaRegenPercent"), 25.f);
				StatusDurationSec = MineEventStatusDurationSec;
				Loot.Add({ FString(ColdSteelCurrency::Definition), 200 });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你灵巧旋松侧旁黄铜六角螺母，借旁路将超压毒气平稳导入废井，清冽流畅的矿风顿时涌回通道——你在接下来 10 分钟内获得【稳息行者】（移动速度 +10%%、体力恢复 +25%%），并顺手收起阀台遗落的灵魂 ×200！"),
					*CheckLine);
				Result.SummaryBadge = TEXT("敏捷检定成功 · 稳息行者（移速 +10%/回体 +25%，10 分钟）· 灵魂 ×200");
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapTrueDamage;
				TrapTrueDamageRatio = ToxicGasVentBurstDamageRatio;
				bTriggerToxicGasLeak = true;
				CustomTrapNarrative = FString::Printf(
					TEXT("%s\n\n旁路铜螺母在超压冲击下骤然崩脱！失控喷涌的高压绿色毒雾瞬间覆盖整间矿室，房间内每停留 0.5 秒都将叠加 1 层【中毒】——立刻撤离！"),
					*CheckLine);
				CustomTrapBadge = TEXT("毒气失控！每 0.5 秒叠 1 层中毒 · 高压崩震真伤 15%");
			}
		}
	}
	else if (bDynamite)
	{
		// Mine-Exclusive Event #4: Abandoned Mine Dynamite Magazine (dynamiteMagazine)
		// [PLACEHOLDER REWARD HOOK]: Rewards below use minimal placeholder grants until custom reward system plugs in.
		if (ChoiceIndex == 0)
		{
			const auto CheckRes = DungeonAttributeCheck::ExecuteRoll(Model, EDungeonCheckAttribute::Agility, 30.0, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
				Loot.Add({ TEXT("enhancement_stone"), 2 });
				Loot.Add({ FString(ColdSteelCurrency::Definition), 360 });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你屏住呼吸稳稳剥离潮湿雷管，将高危药卷逐一隔离妥当，在木箱暗底起出了完好的强化石 ×2 与矿区赏金灵魂 ×360。"),
					*CheckLine);
				Result.SummaryBadge = TEXT("敏捷检定成功 · 强化石 ×2 · 灵魂 ×360");
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapTrueDamage;
				TrapTrueDamageRatio = DynamiteMagazineTrapTrueDamageRatio;
				bTriggerDynamiteBlast = true;
				CustomTrapNarrative = FString::Printf(
					TEXT("%s\n\n渗油的蜡纸药卷在指尖骤然摩擦走火！轰鸣爆燃将整堆炸药储藏库彻底炸得灰飞烟灭，滚烫气浪狠狠将你震飞！"),
					*CheckLine);
				CustomTrapBadge = TEXT("敏捷检定失败 · 爆燃真伤（最大生命 20%）");
			}
		}
		else
		{
			const auto CheckRes = DungeonAttributeCheck::ExecuteRoll(Model, EDungeonCheckAttribute::Intelligence, 25.0, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
				Loot.Add({ TEXT("enhancement_stone"), 2 });
				Loot.Add({ TEXT("mp_potion_medium"), 1 });
				Loot.Add({ FString(ColdSteelCurrency::Definition), 260 });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你精准测算装药量并压下起爆杆，一声闷响震塌暗壁却未伤及托盘，裂隙后滚出丰厚富矿——获得强化石 ×2、中级魔力药水 ×1、灵魂 ×260。"),
					*CheckLine);
				Result.SummaryBadge = TEXT("智力检定成功 · 强化石 ×2 · 中级魔力药水 ×1 · 灵魂 ×260");
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
				bEliteAmbush = false;
				bTriggerDynamiteBlast = true;
				CustomAmbushNarrative = FString::Printf(
					TEXT("%s\n\n引爆装药偏了半寸！剧烈殉爆瞬间将整座炸药储藏库炸得粉身碎骨，震耳轰响在矿道间激荡——矿工与提灯矿工循声从四周扑杀而来！"),
					*CheckLine);
				CustomAmbushBadge = TEXT("智力检定失败 · 殉爆惊动矿工伏击！");
			}
		}
	}
	else if (bCrystal)
	{
		// Mine-Exclusive Event #3: Exposed Crystal Vein (exposedCrystalVein)
		// [PLACEHOLDER REWARD HOOK]: Rewards below use minimal placeholder grants until custom reward system plugs in.
		if (ChoiceIndex == 0)
		{
			const auto CheckRes = DungeonAttributeCheck::ExecuteRoll(Model, EDungeonCheckAttribute::Strength, 35.0, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
				Loot.Add({ TEXT("enhancement_stone"), 2 });
				Loot.Add({ FString(ColdSteelCurrency::Definition), 180 });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你借着岩缝十字镐精准敲击晶理，整簇晶柱应声整齐崩落，留下一捧精纯晶核——获得强化石 ×2、灵魂 ×180。"),
					*CheckLine);
				Result.SummaryBadge = TEXT("力量检定成功 · 强化石 ×2 · 灵魂 ×180");
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapTrueDamage;
				TrapTrueDamageRatio = CrystalVeinTrapTrueDamageRatio;
				CustomTrapNarrative = FString::Printf(
					TEXT("%s\n\n矿镐偏离了天然晶理！高压晶柱骤然碎爆，锐利晶屑穿透护甲飞溅而来！"),
					*CheckLine);
				CustomTrapBadge = TEXT("力量检定失败 · 晶爆真伤（最大生命 15%）");
			}
		}
		else
		{
			const auto CheckRes = DungeonAttributeCheck::ExecuteRoll(Model, EDungeonCheckAttribute::Intelligence, 35.0, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardPotion;
				RestoreManaMaxRatio = CrystalVeinManaRestoreRatio;
				Loot.Add({ TEXT("mp_potion_medium"), 1 });
				Loot.Add({ FString(ColdSteelCurrency::Definition), 220 });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你沉心梳导晶簇表面跳动的奥术电弧，温润清冽的精纯魔力顺着经脉涌入体内（回复 20%% 最大魔力），同时凝出中级魔法药水 ×1 与灵魂 ×220！"),
					*CheckLine);
				Result.SummaryBadge = TEXT("智力检定成功 · 回复 20% 最大魔力 · 中级魔法药水 ×1 · 灵魂 ×220");
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
				bEliteAmbush = true;
				CustomAmbushNarrative = FString::Printf(
					TEXT("%s\n\n失控的蓝白电弧猛然炸裂，刺耳晶鸣震彻矿道！重甲工头挥舞巨镐率领 2 只矿工冲出岩影，朝你猛扑而来！"),
					*CheckLine);
				CustomAmbushBadge = TEXT("智力检定失败 · 精英伏击：工头 ×1 + 矿工 ×2！");
			}
		}
	}
	else if (bLedger)
	{
		// Mine-Exclusive Event: Foreman's Black Ledger (foremanLedger)
		// [PLACEHOLDER REWARD HOOK]: Rewards below use minimal placeholder grants until custom reward system plugs in.
		if (ChoiceIndex == 0)
		{
			const auto CheckRes = DungeonAttributeCheck::ExecuteRoll(Model, EDungeonCheckAttribute::Intelligence, 30.0, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardSouls;
				const int64 PlaceholderSouls = static_cast<int64>(Rng.RandRange(35, 55) * 10);
				Loot.Add({ FString(ColdSteelCurrency::Definition), PlaceholderSouls });
				Loot.Add({ TEXT("enhancement_stone"), 1 });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你顺着暗账夹页破译出仓库编号，撬开案下暗格取回了被私吞的工钱与封存物资——获得灵魂 ×%lld、强化石 ×1。"),
					*CheckLine, PlaceholderSouls);
				Result.SummaryBadge = FString::Printf(TEXT("智力检定成功 · 灵魂 ×%lld · 强化石 ×1"), PlaceholderSouls);
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapDebuff;
				BlessingBuffId = TEXT("foremanDebtMark");
				BlessingEffects.Add(TEXT("matkPercent"), -15.f);
				StatusDurationSec = MineEventStatusDurationSec;
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n黑账页脚的暗红印泥骤然渗出阴寒怨念，一道冰冷铁印烙上你的手背——在接下来 10 分钟内陷入【工头债印】（魔法攻击 -15%%）！"),
					*CheckLine);
				Result.SummaryBadge = TEXT("智力检定失败 · 附加减益：工头债印（魔攻 -15%，10 分钟）");
			}
		}
		else
		{
			const auto CheckRes = DungeonAttributeCheck::ExecuteRoll(Model, EDungeonCheckAttribute::Spirit, 30.0, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardBlessing;
				BlessingBuffId = TEXT("minerGratitude");
				BlessingEffects.Add(TEXT("defPercent"), 15.f);
				BlessingEffects.Add(TEXT("mdefPercent"), 15.f);
				StatusDurationSec = MineEventStatusDurationSec;
				RevealMapDepth = 3; // gamedev F-REVEAL-NODES: 矿工亡魂指引深层 3 层路线迷雾!
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你稳住心神撕碎束缚矿工亡魂的卖身契，微暖的慰藉微光化作护佑环绕周身，残留意志更在脑海中勾勒出前方深层矿道走向——在接下来 10 分钟内获得【矿工谢意】（双防 +15%%），并揭开前方 3 层矿室迷雾！"),
					*CheckLine);
				Result.SummaryBadge = TEXT("精神检定成功 · 矿工谢意（双防 +15%，10 分钟）· 揭示前方 3 层路线");
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
				bEliteAmbush = true;
				CustomAmbushNarrative = FString::Printf(
					TEXT("%s\n\n账本铁链猛然绷断！凄厉哨声震彻岩壁，沉重铁靴踏碎黑暗——1 只暴怒的矿洞工头率领 2 只矿工从四周扑杀而来！"),
					*CheckLine);
				CustomAmbushBadge = TEXT("精神检定失败 · 精英伏击：工头 ×1 + 矿工 ×2！");
			}
		}
	}
	else if (bCart)
	{
		// Mine-Exclusive Event: Abandoned Derailed Ore Cart (abandonedOreCart)
		// [PLACEHOLDER REWARD HOOK]: Rewards below use minimal placeholder grants until custom reward system plugs in.
		if (ChoiceIndex == 0)
		{
			const auto CheckRes = DungeonAttributeCheck::ExecuteRoll(Model, EDungeonCheckAttribute::Strength, 40.0, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
				const int64 PlaceholderSouls = static_cast<int64>(Rng.RandRange(14, 22) * 10);
				Loot.Add({ TEXT("enhancement_stone"), 1 });
				Loot.Add({ FString(ColdSteelCurrency::Definition), PlaceholderSouls });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你咬紧牙关将沉重的脱轨铁车撬离断轨，顺利拉出压在车底的工具箱——获得了强化石 ×1、灵魂 ×%lld。"),
					*CheckLine, PlaceholderSouls);
				Result.SummaryBadge = FString::Printf(TEXT("力量检定成功 · 强化石 ×1 · 灵魂 ×%lld"), PlaceholderSouls);
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapTrueDamage;
				TrapTrueDamageRatio = OreCartTrapTrueDamageRatio;
				CustomTrapNarrative = FString::Printf(
					TEXT("%s\n\n生锈的矿车车轴突然崩断，倾覆的沉重矿岩砸落下来！"),
					*CheckLine);
				CustomTrapBadge = TEXT("力量检定失败 · 砸伤真伤（最大生命 10%）");
			}
		}
		else
		{
			const auto CheckRes = DungeonAttributeCheck::ExecuteRoll(Model, EDungeonCheckAttribute::Spirit, 45.0, Rng);
			const FString CheckLine = DungeonAttributeCheck::FormatResultLine(CheckRes);
			if (CheckRes.bSuccess)
			{
				Result.OutcomeType = EDungeonEventOutcomeType::RewardPotion;
				Loot.Add({ TEXT("hp_potion_medium"), 1 });
				Result.ResultNarrative = FString::Printf(
					TEXT("%s\n\n你静心辨别出抓挠声只是松动矿石滑落所致，避开险情并从车斗夹缝中安全取出了中级生命药水 ×1。"),
					*CheckLine);
				Result.SummaryBadge = TEXT("精神检定成功 · 获得中级生命药水 ×1");
			}
			else
			{
				Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
				bEliteAmbush = false;
				CustomAmbushNarrative = FString::Printf(
					TEXT("%s\n\n抓挠声并非矿石滑落！暗处数道黑影骤然扑出，2 只矿工与 1 只提灯矿工封住了你的退路！"),
					*CheckLine);
				CustomAmbushBadge = TEXT("精神检定失败 · 遭遇矿工伏击！");
			}
		}
	}
	else if (bDemon)
	{
		// Ancient Succubus Demon Statue: Sacrifice 30% current HP & MP (strictly non-lethal, min 1 HP)
		// Choice 0: 10-minute Demon War Pact (+35% ATK / +35% MATK)
		// Choice 1: Abyssal Bounty (Enhancement Stone x4 + Souls x450)
		Result.OutcomeType = EDungeonEventOutcomeType::RewardDemonPact;
		if (ChoiceIndex == 0)
		{
			bDemonApplyWarPact = true;
			BlessingBuffId = TEXT("demonPrayer");
			BlessingEffects.Add(TEXT("atkPercent"), 35.f);
			BlessingEffects.Add(TEXT("matkPercent"), 35.f);
		}
		else
		{
			Loot.Add({ TEXT("enhancement_stone"), 4 });
			Loot.Add({ FString(ColdSteelCurrency::Definition), 450 });
		}
	}
	else if (bGoddess)
	{
		// Ancient Goddess Statue: 3 deterministic 10-minute timed combat buffs (zero gift items).
		Result.OutcomeType = EDungeonEventOutcomeType::RewardBlessing;
		if (ChoiceIndex == 0)
		{
			BlessingBuffId = TEXT("goddessWarBless");
			BlessingEffects.Add(TEXT("atkPercent"), 18.f);
			BlessingEffects.Add(TEXT("matkPercent"), 18.f);
			Result.ResultNarrative = TEXT("暖金色的神辉自女神像双眸流淌而出，沿着双臂渗入兵刃与法印——战意如焰升腾！你在接下来 10 分钟内获得【女神·战辉赐福】（物理攻击 +18%、魔法攻击 +18%）。");
			Result.SummaryBadge = TEXT("获得祝福：女神·战辉赐福（物攻/魔攻 +18%，持续 10 分钟）");
		}
		else if (ChoiceIndex == 1)
		{
			BlessingBuffId = TEXT("goddessAegisBless");
			BlessingEffects.Add(TEXT("defPercent"), 20.f);
			BlessingEffects.Add(TEXT("mdefPercent"), 20.f);
			BlessingEffects.Add(TEXT("hpRegenFlat"), 3.f);
			Result.ResultNarrative = TEXT("柔和而坚定的圣光如薄纱覆满甲胄，疲惫与伤痛在温润辉光中悄然抚平——你在接下来 10 分钟内获得【女神·圣佑庇护】（物理防御 +20%、魔法防御 +20%、生命恢复 +3/秒）。");
			Result.SummaryBadge = TEXT("获得祝福：女神·圣佑庇护（双防 +20% · 回血 +3/秒，持续 10 分钟）");
		}
		else
		{
			BlessingBuffId = TEXT("goddessHuntBless");
			BlessingEffects.Add(TEXT("moveSpeedPercent"), 12.f);
			BlessingEffects.Add(TEXT("mpRegenPercent"), 35.f);
			BlessingEffects.Add(TEXT("staminaRegenPercent"), 35.f);
			Result.ResultNarrative = TEXT("清冽如月光的风息环绕双足，呼吸骤然轻盈，魔力与体力源源不绝地涌回脉络——你在接下来 10 分钟内获得【女神·狩月灵佑】（移动速度 +12%、魔力恢复 +35%、体力恢复 +35%）。");
			Result.SummaryBadge = TEXT("获得祝福：女神·狩月灵佑（移速 +12% · 回蓝/回体 +35%，持续 10 分钟）");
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
			Result.ResultNarrative = FString::Printf(
				TEXT("沉重的铁木箱盖缓缓掀开，一团凝练的幽白魂火自暗绒衬垫间升腾而起，化作暖流汇入体内——你获得了 %lld 灵魂！"),
				SoulAmount);
			Result.SummaryBadge = FString::Printf(TEXT("获得奖励：灵魂 ×%lld"), SoulAmount);
		}
		else if (Roll < 0.70f)
		{
			Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
			const int64 Qty = (Rng.FRand() < 0.45f) ? 3 : 2;
			Loot.Add({ TEXT("enhancement_stone"), Qty });
			Result.ResultNarrative = FString::Printf(
				TEXT("锈蚀的古铜锁扣应声弹开，暗格绒布中整齐码放着未经开采损耗的精纯矿晶——你获得了强化石 ×%lld！"),
				Qty);
			Result.SummaryBadge = FString::Printf(TEXT("获得奖励：强化石 ×%lld"), Qty);
		}
		else
		{
			Result.OutcomeType = EDungeonEventOutcomeType::TrapAmbush;
		}
	}
	else if (ChoiceIndex == 0)
	{
		if (Roll < 0.42f)
		{
			Result.OutcomeType = EDungeonEventOutcomeType::RewardPotion;
			const bool bMana = (Rng.FRand() < 0.35f);
			const FString PotionId = bMana ? TEXT("mp_potion_medium") : TEXT("hp_potion_medium");
			const int64 Qty = (Rng.FRand() < 0.45f) ? 2 : 1;
			Loot.Add({ PotionId, Qty });
			const FString ItemName = FriendlyItemDisplayName(PotionId);
			Result.ResultNarrative = FString::Printf(
				TEXT("你小心拨开残破的斗篷与帆布夹层，在软木衬垫中找到了密封完好的%s ×%lld，瓶口蜡封仍未破裂。"),
				*ItemName, Qty);
			Result.SummaryBadge = FString::Printf(TEXT("获得奖励：%s ×%lld"), *ItemName, Qty);
		}
		else if (Roll < 0.77f)
		{
			Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
			const int64 Qty = (Rng.FRand() < 0.50f) ? 2 : 1;
			Loot.Add({ TEXT("enhancement_stone"), Qty });
			Result.ResultNarrative = FString::Printf(
				TEXT("你在背包底部的皮袋中摸到几枚沉甸甸的晶石——抖落矿灰后，露出了闪烁冷辉的强化石 ×%lld。"),
				Qty);
			Result.SummaryBadge = FString::Printf(TEXT("获得奖励：强化石 ×%lld"), Qty);
		}
		else
		{
			Result.OutcomeType = EDungeonEventOutcomeType::TrapTrueDamage;
		}
	}
	else
	{
		if (Roll < 0.50f)
		{
			Result.OutcomeType = EDungeonEventOutcomeType::RewardEnhancementStone;
			const int64 Qty = (Rng.FRand() < 0.50f) ? 3 : 2;
			Loot.Add({ TEXT("enhancement_stone"), Qty });
			Result.ResultNarrative = FString::Printf(
				TEXT("你用匕首撬开锈蚀的铁扣，夹层暗格随之弹开——绒布里整齐码放着强化石 ×%lld！"),
				Qty);
			Result.SummaryBadge = FString::Printf(TEXT("获得奖励：强化石 ×%lld"), Qty);
		}
		else if (Roll < 0.65f)
		{
			Result.OutcomeType = EDungeonEventOutcomeType::RewardPotion;
			Loot.Add({ TEXT("hp_potion_medium"), 2 });
			Loot.Add({ TEXT("mp_potion_medium"), 1 });
			Result.ResultNarrative = TEXT("铁木箱的暗格比想象中稳固，里面藏着一支远征小队的应急药盒：中级生命药水 ×2、中级魔法药水 ×1。");
			Result.SummaryBadge = TEXT("获得奖励：中级生命药水 ×2 · 中级魔法药水 ×1");
		}
		else
		{
			Result.OutcomeType = EDungeonEventOutcomeType::TrapTrueDamage;
		}
	}

	const FName ClaimKey = GetClaimKey();
	const FString RunId = Model ? Model->ProfileView().DungeonRun.RunId : FString();

	// Unified instant HP / MP restoration for sustain events (e.g. minersRationCache, exposedCrystalVein).
	if (RestoreHealthMaxRatio > 0.f && Health && !Health->IsDead())
	{
		const float MaxHp = FMath::Max(1.f, Health->MaxHealth);
		const float CurHp = FMath::Clamp(Health->Health, 0.f, MaxHp);
		const float GainHp = FMath::Max(1.f, FMath::RoundToFloat(MaxHp * RestoreHealthMaxRatio));
		const float NewHp = FMath::Min(MaxHp, CurHp + GainHp);
		if (NewHp > CurHp + 0.01f)
		{
			Health->Health = NewHp;
			Pawn->ForceNetUpdate();
			if (Model)
			{
				Model->SyncRuntime();
			}
		}
	}
	if (RestoreManaMaxRatio > 0.f && Model)
	{
		Model->SyncRuntime();
		FColdSteelProfile ManaState = Model->Snapshot();
		const float MaxMp = static_cast<float>(UColdSteelStatusModel::ResourceMaximum(ManaState, /*Mana=*/true));
		const float CurMp = FMath::Max(0.f, ManaState.Mana);
		const float GainMp = FMath::Max(1.f, FMath::RoundToFloat(MaxMp * RestoreManaMaxRatio));
		const float NewMp = FMath::Min(MaxMp, CurMp + GainMp);
		if (NewMp > CurMp + 0.01f)
		{
			ManaState.Mana = NewMp;
			Model->CommitState(MoveTemp(ManaState));
		}
	}
	if (RestoreHydrationAmount > 0.f || RestoreSanityAmount > 0.f)
	{
		if (UFPSSurvivalComponent* Survival = Pawn->FindComponentByClass<UFPSSurvivalComponent>())
		{
			Survival->RestoreResources(0.f, RestoreHydrationAmount, RestoreSanityAmount);
			Pawn->ForceNetUpdate();
		}
	}
	if (bClearPoison)
	{
		if (UMaggotPoisonComponent* PoisonComp = Pawn->FindComponentByClass<UMaggotPoisonComponent>())
		{
			PoisonComp->ClearPoison();
			Pawn->ForceNetUpdate();
		}
	}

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

		float MpSacrificed = 0.f;
		if (Model)
		{
			Model->SyncRuntime();
			FColdSteelProfile ManaState = Model->Snapshot();
			const float CurMp = FMath::Max(0.f, ManaState.Mana);
			MpSacrificed = FMath::FloorToFloat(CurMp * DemonSacrificeCurrentRatio);
			if (MpSacrificed >= 1.f)
			{
				ManaState.Mana = FMath::Max(0.f, CurMp - MpSacrificed);
				Model->CommitState(MoveTemp(ManaState));
			}
		}

		bool bRewarded = false;
		if (bDemonApplyWarPact && Model && !BlessingBuffId.IsNone())
		{
			bRewarded = Model->ApplyDungeonTimedBuff(BlessingBuffId, BlessingEffects, DemonPrayerDurationSec);
			if (!RunId.IsEmpty())
			{
				Model->SyncRuntime();
				FColdSteelProfile State = Model->Snapshot();
				if (!State.DungeonRun.Claimed.Contains(ClaimKey))
				{
					State.DungeonRun.Claimed.Add(ClaimKey);
					Model->CommitState(MoveTemp(State));
				}
			}
		}
		else if (Loot.Num() > 0 && Model)
		{
			if (!RunId.IsEmpty())
			{
				bRewarded = Model->GrantDungeonReward(RunId, ClaimKey, Loot, GetActorLocation());
			}
			else
			{
				bRewarded = true;
				for (const TPair<FString, int64>& Entry : Loot)
				{
					if (ColdSteelCurrency::IsCurrency(Entry.Key))
					{
						bRewarded &= Model->GrantSouls(Entry.Value);
					}
					else
					{
						bRewarded &= Model->AddItem(Entry.Key, Entry.Value);
					}
				}
			}
		}

		const int32 RoundedHp = FMath::RoundToInt(HpSacrificed);
		const int32 RoundedMp = FMath::RoundToInt(MpSacrificed);
		if (bDemonApplyWarPact)
		{
			Result.ResultNarrative = FString::Printf(
				TEXT("暗红血石骤然沸燃！一缕冰冷剧痛自心口抽离（献祭 %d 生命、%d 魔力），随之奔涌而入的却是狂暴炽烈的深渊魔焰——你在接下来 10 分钟内获得【恶魔·战契祈祷】（物理攻击 +35%%、魔法攻击 +35%%）！"),
				RoundedHp, RoundedMp);
			Result.SummaryBadge = FString::Printf(
				TEXT("献祭 %d血/%d蓝 · 获得恶魔战契（物攻/魔攻 +35%%，10 分钟）"),
				RoundedHp, RoundedMp);
		}
		else
		{
			Result.ResultNarrative = FString::Printf(
				TEXT("血石圣杯吞下你的献祭（消耗 %d 生命、%d 魔力），杯底暗焰翻涌凝结成沉甸甸的深渊重礼——你获得了强化石 ×4、灵魂 ×450！"),
				RoundedHp, RoundedMp);
			Result.SummaryBadge = FString::Printf(
				TEXT("献祭 %d血/%d蓝 · 获得强化石 ×4、灵魂 ×450"),
				RoundedHp, RoundedMp);
		}
	}
	else if ((Result.OutcomeType == EDungeonEventOutcomeType::RewardBlessing || Result.OutcomeType == EDungeonEventOutcomeType::TrapDebuff)
		&& !BlessingBuffId.IsNone() && Model)
	{
		bool bApplied = Model->ApplyDungeonTimedBuff(BlessingBuffId, BlessingEffects, StatusDurationSec);
		if (Loot.Num() > 0)
		{
			if (!RunId.IsEmpty())
			{
				bApplied |= Model->GrantDungeonReward(RunId, ClaimKey, Loot, GetActorLocation());
			}
			else
			{
				for (const TPair<FString, int64>& Entry : Loot)
				{
					if (ColdSteelCurrency::IsCurrency(Entry.Key))
					{
						bApplied |= Model->GrantSouls(Entry.Value);
					}
					else
					{
						bApplied |= Model->AddItem(Entry.Key, Entry.Value);
					}
				}
			}
		}
		else if (!RunId.IsEmpty())
		{
			Model->SyncRuntime();
			FColdSteelProfile State = Model->Snapshot();
			if (!State.DungeonRun.Claimed.Contains(ClaimKey))
			{
				State.DungeonRun.Claimed.Add(ClaimKey);
				Model->CommitState(MoveTemp(State));
			}
		}
		(void)bApplied;
	}
	else if (Result.OutcomeType == EDungeonEventOutcomeType::TrapAmbush)
	{
		SpawnAmbushSquad(Pawn, bEliteAmbush, bLightAmbush, bOreSpiderAmbush);

		if (Model && !RunId.IsEmpty())
		{
			Model->SyncRuntime();
			FColdSteelProfile State = Model->Snapshot();
			if (!State.DungeonRun.Claimed.Contains(ClaimKey))
			{
				State.DungeonRun.Claimed.Add(ClaimKey);
				Model->CommitState(MoveTemp(State));
			}
		}

		Result.ResultNarrative = CustomAmbushNarrative.IsEmpty()
			? TEXT("「铛」的一声刺耳铁响！箱盖下的警戒机关骤然触发，暗影中冲出 2 只矿工与 1 只提灯矿工！")
			: CustomAmbushNarrative;
		Result.SummaryBadge = CustomAmbushBadge.IsEmpty()
			? TEXT("遭遇伏击 · 周围刷新 2 只矿工与 1 只提灯矿工！")
			: CustomAmbushBadge;
	}
	else if (Result.OutcomeType == EDungeonEventOutcomeType::TrapTrueDamage)
	{
		float RawDamage = 20.f;
		float DealtDamage = 0.f;
		if (Health)
		{
			RawDamage = FMath::Max(1.f, FMath::RoundToFloat(Health->MaxHealth * TrapTrueDamageRatio));
			DealtDamage = Health->ApplyTrueDamage(RawDamage, this);
		}
		Result.TrueDamageDealt = DealtDamage > 0.f ? DealtDamage : RawDamage;

		bool bAppliedCompanionDebuff = false;
		if (!BlessingBuffId.IsNone() && Model)
		{
			bAppliedCompanionDebuff = Model->ApplyDungeonTimedBuff(BlessingBuffId, BlessingEffects, StatusDurationSec);
		}
		if (Loot.Num() > 0 && Model)
		{
			if (!RunId.IsEmpty())
			{
				bAppliedCompanionDebuff |= Model->GrantDungeonReward(RunId, ClaimKey, Loot, GetActorLocation());
			}
			else
			{
				for (const TPair<FString, int64>& Entry : Loot)
				{
					if (ColdSteelCurrency::IsCurrency(Entry.Key))
					{
						bAppliedCompanionDebuff |= Model->GrantSouls(Entry.Value);
					}
					else
					{
						bAppliedCompanionDebuff |= Model->AddItem(Entry.Key, Entry.Value);
					}
				}
			}
		}

		if (Model && !RunId.IsEmpty())
		{
			Model->SyncRuntime();
			FColdSteelProfile State = Model->Snapshot();
			if (!State.DungeonRun.Claimed.Contains(ClaimKey))
			{
				State.DungeonRun.Claimed.Add(ClaimKey);
				Model->CommitState(MoveTemp(State));
			}
		}

		(void)bAppliedCompanionDebuff;
		const int32 RoundedDmg = FMath::RoundToInt(Result.TrueDamageDealt);
		const int32 PctInt = FMath::RoundToInt(TrapTrueDamageRatio * 100.f);
		if (!CustomTrapNarrative.IsEmpty())
		{
			Result.ResultNarrative = FString::Printf(
				TEXT("%s\n你受到了 %d 点真实伤害（最大生命的 %d%%）！"),
				*CustomTrapNarrative, RoundedDmg, PctInt);
			Result.SummaryBadge = CustomTrapBadge.IsEmpty()
				? FString::Printf(TEXT("检定失败 · 受到 %d 点真实伤害（最大生命 %d%%）"), RoundedDmg, PctInt)
				: CustomTrapBadge;
		}
		else
		{
			Result.ResultNarrative = FString::Printf(
				TEXT("「咔哒」一声脆响！隐藏在铁箱扣环下的弹簧机括骤然击发，数枚淬寒铁针穿透护甲直击要害——你受到了 %d 点真实伤害（最大生命的 %d%%）！"),
				RoundedDmg, PctInt);
			Result.SummaryBadge = FString::Printf(TEXT("遭遇陷阱 · 受到 %d 点真实伤害（最大生命 %d%%）"), RoundedDmg, PctInt);
		}
	}
	else if (Loot.Num() > 0 && Model)
	{
		bool bGranted = false;
		if (!RunId.IsEmpty())
		{
			bGranted = Model->GrantDungeonReward(RunId, ClaimKey, Loot, GetActorLocation());
		}
		else
		{
			bGranted = true;
			for (const TPair<FString, int64>& Entry : Loot)
			{
				if (ColdSteelCurrency::IsCurrency(Entry.Key))
				{
					if (!Model->GrantSouls(Entry.Value))
					{
						bGranted = false;
					}
				}
				else if (!Model->AddItem(Entry.Key, Entry.Value))
				{
					bGranted = false;
				}
			}
		}

		(void)bGranted;
	}
	else if (Model && !RunId.IsEmpty())
	{
		// Heal-only / no-loot outcomes (e.g. minersRationCache safe ration heal or damp-wood consolation heal) still record ClaimKey!
		Model->SyncRuntime();
		FColdSteelProfile State = Model->Snapshot();
		if (!State.DungeonRun.Claimed.Contains(ClaimKey))
		{
			State.DungeonRun.Claimed.Add(ClaimKey);
			Model->CommitState(MoveTemp(State));
		}
	}

	CompletedPlayerKeys.Add(PlayerKey);
	bConsumedOnServer = true;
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
	if (bConsumedCarriedOffering && Model)
	{
		if (auto* Char = Cast<AFPSGAMECharacter>(Pawn))
		{
			// Immediately refresh 1P/3P held gear so sacrificing an equipped wooden torch (Place==1) never leaves a ghost torch.
			Char->ApplyColdSteelProfile(Model);
		}
	}

	// Unified authoritative sync for remote guest clients: bump CampfireInventoryRevision so the guest's
	// OnRep_MirrorBlob partial merge deterministically adopts server-granted items, consumed offerings,
	// mana changes, timed FormulaBuffs, and Claimed flags in one single atomic mirror push!
	if (Model && !PC->IsLocalController())
	{
		if (auto* PS = PC->GetPlayerState<AColdSteelPlayerState>())
		{
			Model->SyncRuntime();
			FColdSteelProfile RevState = Model->Snapshot();
			++RevState.CampfireInventoryRevision;
			Model->CommitState(MoveTemp(RevState));
			PS->NotifyWarehouseUpgradeCommitted();
		}
	}

	Result.RevealedMapDepth = RevealMapDepth;
	if (RevealMapDepth > 0)
	{
		if (UWorld* World = GetWorld())
		{
			// Broadcast map scout reveal to OTHER teammates in the dungeon (without auto-opening their map mid-combat!).
			// The initiating player (PC) receives ClientRevealDungeonMapNodes with bAutoOpenMap=true right after ClientDungeonRandomEventResult.
			const FString EventTitle = GetDisplayName();
			for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
			{
				if (auto* FPSPC = Cast<AFPSGAMEPlayerController>(It->Get()); FPSPC && FPSPC != PC)
				{
					FPSPC->ClientRevealDungeonMapNodes(RevealMapDepth, /*bAutoOpenMap=*/false, EventTitle, Result.SummaryBadge);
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
