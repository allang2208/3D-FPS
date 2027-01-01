#include "PlanarMarketSanctum.h"
#include "PlanarMarketLayout.inl"
#include "../SceneTestPortal.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/DecalComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/SceneComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "SceneView.h"
#include "TimerManager.h"
#include "UObject/UObjectIterator.h"

namespace
{
	TAutoConsoleVariable<int32> CVarPlanarMarketEnable(
		TEXT("fps.PlanarMarket.Enable"),
		1,
		TEXT("Enable Chapel Basement Planar Market Grand Sanctum assembly & portals (1=on, 0=off)."),
		ECVF_Default);

	TAutoConsoleVariable<int32> CVarPlanarMarketFogIsolation(
		TEXT("fps.PlanarMarket.FogIsolation"),
		1,
		TEXT("Isolate subterranean Sanctum (Z=-60m) from outdoor UDS ExponentialHeightFog & Z=-38m valley mist for the local client camera (1=on, 0=off)."),
		ECVF_Default);

	constexpr const TCHAR* PlanarMarketMeshRoot = TEXT("/Game/WorldGeneration/PlanarMarket/Meshes");
	constexpr const TCHAR* ColumnContactDecalPath = TEXT("/Game/WorldGeneration/PlanarMarket/Materials/M_PM_ColumnContactAO_Decal.M_PM_ColumnContactAO_Decal");

	// Exact subterranean interior containment box in APlanarMarketSanctum local space (cm).
	const FBox GSanctumInteriorBox(FVector(-2850.0, -6850.0, -450.0), FVector(2850.0, 550.0, 2750.0));

	FSoftObjectPath SanctumMeshPath(const TCHAR* AssetName)
	{
		return FSoftObjectPath(FString::Printf(TEXT("%s/%s.%s"), PlanarMarketMeshRoot, AssetName, AssetName));
	}

	constexpr const TCHAR* PortalVfxAssets[] = {
		TEXT("/Game/Dungeons/PurpleVortexPortal20261213/Meshes/SM_PurpleVortex_CoreLens.SM_PurpleVortex_CoreLens"),
		TEXT("/Game/Dungeons/PurpleVortexPortal20261213/Meshes/SM_PurpleVortex_RimMist.SM_PurpleVortex_RimMist"),
		TEXT("/Game/Dungeons/PurpleVortexPortal20261213/Meshes/SM_PurpleVortex_Motes.SM_PurpleVortex_Motes"),
		TEXT("/Game/Dungeons/PurpleVortexPortal20261213/Materials/M_CyanVortex_Core.M_CyanVortex_Core"),
		TEXT("/Game/Dungeons/PurpleVortexPortal20261213/Materials/M_CyanVortex_Mist.M_CyanVortex_Mist"),
		TEXT("/Game/Dungeons/PurpleVortexPortal20261213/Materials/M_CyanVortex_Motes.M_CyanVortex_Motes"),
	};

	const FName TagCryptToSanctum(TEXT("PlanarMarket.CryptToSanctumPortal"));
	const FName TagSanctumToCrypt(TEXT("PlanarMarket.SanctumToCryptPortal"));
}

APlanarMarketSanctum::APlanarMarketSanctum()
{
	PrimaryActorTick.bCanEverTick = false;
	PrimaryActorTick.bStartWithTickEnabled = false;

	// Assembled deterministically per-peer from compile-time layout (zero network traffic for static shell).
	bReplicates = false;
	SetCanBeDamaged(false);

	SceneRoot = CreateDefaultSubobject<USceneComponent>(TEXT("SceneRoot"));
	SceneRoot->SetMobility(EComponentMobility::Static);
	SetRootComponent(SceneRoot);
}

bool APlanarMarketSanctum::IsEnabled()
{
	return CVarPlanarMarketEnable.GetValueOnAnyThread() != 0;
}

void APlanarMarketSanctum::EnsureBlockingCollisionReady(UWorld* World)
{
	if (!World || !IsEnabled())
	{
		return;
	}
	for (TActorIterator<APlanarMarketSanctum> It(World); It; ++It)
	{
		if (APlanarMarketSanctum* Sanctum = *It; IsValid(Sanctum) && !Sanctum->bAssembled)
		{
			if (Sanctum->AssetLoadHandle.IsValid())
			{
				Sanctum->AssetLoadHandle->CancelHandle();
				Sanctum->AssetLoadHandle.Reset();
			}
			Sanctum->BeginAssembly(true);
		}
	}
}

void APlanarMarketSanctum::AddAssetPaths(TArray<FSoftObjectPath>& Out, bool bBlockingOnly)
{
	if (!IsEnabled())
	{
		return;
	}
	for (const PlanarMarketLayout::FMeshGroup& Group : PlanarMarketLayout::GMeshGroups)
	{
		if (bBlockingOnly && Group.bClientVisualOnly)
		{
			continue;
		}
		Out.AddUnique(SanctumMeshPath(Group.AssetName));
	}
	if (!bBlockingOnly)
	{
		Out.AddUnique(FSoftObjectPath(ColumnContactDecalPath));
		for (const TCHAR* Path : PortalVfxAssets)
		{
			Out.AddUnique(FSoftObjectPath(Path));
		}
	}
}

bool APlanarMarketSanctum::IsDedicatedServerInstance() const
{
	if (IsRunningDedicatedServer())
	{
		return true;
	}
	const UWorld* World = GetWorld();
	if (!World || World->GetNetMode() == NM_DedicatedServer)
	{
		return true;
	}
	if (const UGameInstance* GI = World->GetGameInstance(); GI && GI->IsDedicatedServerInstance())
	{
		return true;
	}
	return false;
}

bool APlanarMarketSanctum::IsPointInsideSanctumLocal(const FVector& LocalPos) const
{
	return GSanctumInteriorBox.IsInsideOrOn(LocalPos);
}

APlanarMarketSanctum* APlanarMarketSanctum::EnsureAssembledForChapel(
	UWorld* World,
	const FVector& ChapelFloor,
	const FQuat& ChapelOrientation,
	double ChapelScale,
	double ChapelSiteYaw)
{
	if (!World || !IsEnabled())
	{
		return nullptr;
	}

	APlanarMarketSanctum* Sanctum = nullptr;
	for (TActorIterator<APlanarMarketSanctum> It(World); It; ++It)
	{
		if (IsValid(*It))
		{
			Sanctum = *It;
			break;
		}
	}

	if (!Sanctum)
	{
		// Place 60 m deep beneath the Chapel floor, world-axis aligned so lock-phase v3.2 marble stays crisp.
		const FVector Origin = FVector(
			FMath::GridSnap(ChapelFloor.X, 400.0),
			FMath::GridSnap(ChapelFloor.Y, 400.0),
			ChapelFloor.Z - UndergroundDepthCm);

		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		Sanctum = World->SpawnActor<APlanarMarketSanctum>(
			APlanarMarketSanctum::StaticClass(),
			Origin,
			FRotator::ZeroRotator,
			Params);
		if (!Sanctum)
		{
			UE_LOG(LogTemp, Error, TEXT("PlanarMarketSanctum: failed to spawn underground sanctum"));
			return nullptr;
		}
#if WITH_EDITOR
		Sanctum->SetActorLabel(TEXT("PlanarMarket_GrandSanctum_V39"));
#endif
		Sanctum->BeginAssembly(false);
	}

	if (!Sanctum->IsDedicatedServerInstance())
	{
		Sanctum->BuildClientChapelCryptLights(ChapelFloor, ChapelOrientation, ChapelScale);
	}

	if (World->GetNetMode() != NM_Client)
	{
		Sanctum->EnsureBidirectionalPortalsAuthority(ChapelFloor, ChapelOrientation, ChapelScale, ChapelSiteYaw);
	}
	return Sanctum;
}

void APlanarMarketSanctum::AssembleForPreview()
{
	BeginAssembly(true);
}

void APlanarMarketSanctum::BeginAssembly(bool bSyncLoad)
{
	if (bAssembled)
	{
		return;
	}

	const bool bDS = IsDedicatedServerInstance();
	TArray<FSoftObjectPath> Paths;
	AddAssetPaths(Paths, bDS);

	bool bAllLoaded = true;
	for (const FSoftObjectPath& Path : Paths)
	{
		if (!Path.ResolveObject())
		{
			bAllLoaded = false;
			break;
		}
	}

	if (bAllLoaded || bSyncLoad)
	{
		BuildStaticInstances(bSyncLoad);
		if (!bDS)
		{
			BuildClientLightingAndPostProcess();
			BuildClientContactDecals(bSyncLoad);
		}
		bAssembled = true;
		return;
	}

	TWeakObjectPtr<APlanarMarketSanctum> WeakThis(this);
	AssetLoadHandle = UAssetManager::GetStreamableManager().RequestAsyncLoad(
		MoveTemp(Paths),
		FStreamableDelegate::CreateLambda([WeakThis]()
		{
			if (APlanarMarketSanctum* Self = WeakThis.Get())
			{
				if (!Self->bAssembled)
				{
					Self->BuildStaticInstances(true);
					if (!Self->IsDedicatedServerInstance())
					{
						Self->BuildClientLightingAndPostProcess();
						Self->BuildClientContactDecals(true);
					}
					Self->bAssembled = true;
				}
			}
		}),
		FStreamableManager::AsyncLoadHighPriority);
}

void APlanarMarketSanctum::BuildStaticInstances(bool bSyncFallback)
{
	const bool bDS = IsDedicatedServerInstance();
	const bool bClientNavSkip = (GetNetMode() == NM_Client);
	int32 TotalInstances = 0;

	for (const PlanarMarketLayout::FMeshGroup& Group : PlanarMarketLayout::GMeshGroups)
	{
		if (bDS && Group.bClientVisualOnly)
		{
			continue;
		}

		const FSoftObjectPath Path = SanctumMeshPath(Group.AssetName);
		UStaticMesh* Mesh = Cast<UStaticMesh>(Path.ResolveObject());
		if (!Mesh && bSyncFallback)
		{
			Mesh = Cast<UStaticMesh>(Path.TryLoad());
		}
		if (!Mesh)
		{
			UE_LOG(LogTemp, Error, TEXT("PlanarMarketSanctum: missing mesh %s"), *Path.ToString());
			continue;
		}

		const FName CompName(*FString::Printf(TEXT("PM_ISM_%s"), Group.AssetName));
		auto* ISM = NewObject<UInstancedStaticMeshComponent>(this, CompName);
		ISM->SetupAttachment(SceneRoot);
		ISM->SetMobility(EComponentMobility::Static);
		ISM->SetStaticMesh(Mesh);
		ISM->SetCollisionProfileName(Group.bBlockingCollision ? TEXT("BlockAll") : TEXT("NoCollision"));
		ISM->SetGenerateOverlapEvents(false);
		ISM->SetCanEverAffectNavigation(Group.bBlockingCollision && !bClientNavSkip);
		if (Group.bBlockingCollision)
		{
			ISM->ComponentTags.Add(TEXT("HillsStaticSupport"));
		}

		if (Group.bClientVisualOnly)
		{
			// Overhead light fixtures (lanterns, drop chains & hanging crown chandeliers) never block movement
			// and disable CastShadow so internal chandelier lights never project ugly dark ring blotches onto the floor/domes!
			const FString NameStr(Group.AssetName);
			const bool bSmallOverheadFixture =
				NameStr.Contains(TEXT("Lantern")) ||
				NameStr.Contains(TEXT("DropChain"));
			const bool bOverheadLightProp =
				bSmallOverheadFixture ||
				NameStr.Contains(TEXT("Chandelier"));
			if (bOverheadLightProp)
			{
				ISM->SetCastShadow(false);
				ISM->bAffectDistanceFieldLighting = false;
			}
			if (bSmallOverheadFixture)
			{
				// Keep 34x small sconces & 12x drop chains out of HWRT TLAS and cull past 65 m (hero chandeliers stay in RT for mirror marble!).
				ISM->SetVisibleInRayTracing(false);
				ISM->SetCullDistances(5200, 6500);
			}
			ISM->SetReceivesDecals(false);
		}

		TArray<FTransform> Transforms;
		Transforms.Reserve(Group.Count);
		for (int32 I = 0; I < Group.Count; ++I)
		{
			const PlanarMarketLayout::FInstancePose& Pose = Group.Instances[I];
			Transforms.Emplace(
				FRotator(Pose.Pitch, Pose.Yaw, Pose.Roll),
				FVector(Pose.X, Pose.Y, Pose.Z),
				FVector(Pose.SX, Pose.SY, Pose.SZ));
		}

		AddInstanceComponent(ISM);
		ISM->RegisterComponent();
		ISM->AddInstances(Transforms, false, false);
		MeshGroups.Add(ISM);
		TotalInstances += Group.Count;
	}

	UE_LOG(LogTemp, Display, TEXT("PlanarMarketSanctum: assembled %d ISM groups (%d instances, DS=%d) at %s"),
		MeshGroups.Num(), TotalInstances, bDS ? 1 : 0, *GetActorLocation().ToCompactString());
}

void APlanarMarketSanctum::BuildClientLightingAndPostProcess()
{
	// Cathedral-scale (48 x 64 x 22.8 m) calibrated lighting:
	//  - Strictly <= 4 dynamic shadow-casting hero lights (PM_Shadow_01..04)
	//  - VolumetricScatteringIntensity = 0.0 on all lights (zero froxel fill cost)
	//  - InverseExposureBlend = 0.0 on isolated subterranean lights (never exposed to outdoor UDS swings)
	//  - Mathematically calibrated k=3.4..5.0 & R=1650..4400 cm so 12.6-16 m chandeliers bathe the marble floor
	//    and golden triple domes with rich warm cathedral hierarchy matching Blender V3.9!
	auto AddHallLight = [&](
		const TCHAR* Name,
		const FVector& RelLoc,
		float Intensity,
		float RadiusCm,
		float FalloffK,
		float SrcRadius,
		float SoftRadius,
		const FLinearColor& Color,
		bool bCastShadow,
		float SpecScale,
		float MaxDrawDistCm)
	{
		auto* Light = NewObject<UPointLightComponent>(this, FName(Name));
		Light->SetupAttachment(SceneRoot);
		Light->SetMobility(EComponentMobility::Movable);
		Light->SetRelativeLocation(RelLoc);
		Light->SetIntensityUnits(ELightUnits::Unitless);
		Light->SetIntensity(Intensity);
		Light->SetUseInverseSquaredFalloff(false);
		Light->SetLightFalloffExponent(FalloffK);
		Light->SetAttenuationRadius(RadiusCm);
		Light->SetSourceRadius(SrcRadius);
		Light->SetSoftSourceRadius(SoftRadius);
		Light->SetLightColor(Color, true);
		Light->SetSpecularScale(SpecScale);
		Light->SetCastShadows(bCastShadow);
		Light->SetCastVolumetricShadow(false);
		Light->SetVolumetricScatteringIntensity(0.0f);
		Light->InverseExposureBlend = 0.0f;
		Light->MaxDrawDistance = MaxDrawDistCm;
		Light->MaxDistanceFadeRange = 1100.0f;
		AddInstanceComponent(Light);
		Light->RegisterComponent();
		HallLights.Add(Light);
	};

	const FLinearColor WarmCandle(1.00f, 0.78f, 0.46f);
	const FLinearColor RoyalGold(1.00f, 0.83f, 0.54f);
	const FLinearColor WarmIvory(1.00f, 0.89f, 0.68f);
	const FLinearColor WarmAmber(1.00f, 0.72f, 0.34f);
	const FLinearColor CelestialBlue(0.36f, 0.72f, 1.00f);
	const FLinearColor ArcaneTeal(0.38f, 0.88f, 0.78f);

	// 1) EXACTLY 4 Shadow-Casting Hero Lights (3 Crown Chandeliers + North Sealed Rift Great Gate)
	//    Calibrated with Lumen ceiling bounce active so cathedral holds v3.1 cinematic Mean Luma 85-102 & Clip <= 0.05%!
	AddHallLight(TEXT("PM_Shadow_01_ChandelierSouth"), FVector(0.0, -1600.0, 1260.0), 18.5f, 3600.0f, 4.0f, 130.0f, 210.0f, WarmCandle,    true, 0.72f, 10500.0f);
	AddHallLight(TEXT("PM_Shadow_02_StarChandelier"),  FVector(0.0, -3200.0, 1580.0), 24.0f, 4200.0f, 3.8f, 160.0f, 240.0f, RoyalGold,     true, 0.76f, 11000.0f);
	AddHallLight(TEXT("PM_Shadow_03_ChandelierNorth"), FVector(0.0, -4800.0, 1260.0), 18.5f, 3600.0f, 4.0f, 130.0f, 210.0f, WarmCandle,    true, 0.72f, 10500.0f);
	AddHallLight(TEXT("PM_Shadow_04_NorthRiftGate"),   FVector(0.0, -6020.0,  740.0), 13.5f, 3000.0f, 4.2f, 120.0f, 190.0f, CelestialBlue, true, 0.65f,  9500.0f);

	// 2) Upper Dome & Oculus Warm Vault Bounce Fills (Shadowless -> bathes 22.8m sandstone vaults & golden ribs!)
	AddHallLight(TEXT("PM_Fill_Dome1_VaultGlow"),  FVector(0.0, -1600.0, 1740.0),  8.5f, 2300.0f, 4.5f, 160.0f, 220.0f, RoyalGold, false, 0.28f, 9500.0f);
	AddHallLight(TEXT("PM_Fill_Dome2_OculusGlow"), FVector(0.0, -3200.0, 2120.0), 11.5f, 2600.0f, 4.4f, 180.0f, 260.0f, WarmIvory, false, 0.35f, 9500.0f);
	AddHallLight(TEXT("PM_Fill_Dome3_VaultGlow"),  FVector(0.0, -4800.0, 1740.0),  8.5f, 2300.0f, 4.5f, 160.0f, 220.0f, RoyalGold, false, 0.28f, 9500.0f);

	// 3) Core Non-Shadow Nave Fills (Astrolabe Pit, South Grand Arrival Terrace & Descending Ceremonial Stairs)
	AddHallLight(TEXT("PM_Fill_AstrolabePit"),  FVector(0.0, -3200.0, 445.0),  9.5f, 1900.0f, 4.8f, 95.0f, 150.0f, CelestialBlue, false, 0.75f, 8200.0f);
	AddHallLight(TEXT("PM_Fill_EntryTerrace"),  FVector(0.0,  -460.0, 680.0), 11.0f, 2300.0f, 4.6f, 85.0f, 140.0f, WarmCandle,    false, 0.45f, 7500.0f);
	AddHallLight(TEXT("PM_Fill_GrandStairMid"), FVector(0.0,  -950.0, 460.0),  8.0f, 1950.0f, 4.8f, 80.0f, 130.0f, WarmCandle,    false, 0.45f, 7500.0f);

	// 4) Practical Non-Shadow Sconce Lights paired directly to real mounted 1F/2F Gothic Wall Lanterns
	//    Warm Amber West vs Arcane Teal East aisles -> casts signature dual-tone reflections onto dark marble!
	for (const double Y : { -1600.0, -2400.0, -3200.0, -4000.0, -4800.0 })
	{
		const int32 YTag = FMath::RoundToInt(-Y * 0.01);
		AddHallLight(*FString::Printf(TEXT("PM_Sconce_1FW_%d"), YTag), FVector(-2160.0, Y, 275.0), 7.8f, 1550.0f, 5.2f, 32.0f, 54.0f, WarmAmber,  false, 0.65f, 5600.0f);
		AddHallLight(*FString::Printf(TEXT("PM_Sconce_1FE_%d"), YTag), FVector( 2160.0, Y, 275.0), 7.8f, 1550.0f, 5.2f, 32.0f, 54.0f, ArcaneTeal, false, 0.65f, 5600.0f);
		AddHallLight(*FString::Printf(TEXT("PM_Sconce_2FW_%d"), YTag), FVector(-1950.0, Y, 860.0), 8.2f, 1800.0f, 4.8f, 40.0f, 68.0f, WarmCandle, false, 0.42f, 6200.0f);
		AddHallLight(*FString::Printf(TEXT("PM_Sconce_2FE_%d"), YTag), FVector( 1950.0, Y, 860.0), 8.2f, 1800.0f, 4.8f, 40.0f, 68.0f, WarmCandle, false, 0.42f, 6200.0f);
	}
	for (const double SX : { -2120.0, 2120.0 })
	{
		const TCHAR* Side = SX < 0.0 ? TEXT("W") : TEXT("E");
		AddHallLight(*FString::Printf(TEXT("PM_Sconce_StairS_%s"), Side), FVector(SX,  -500.0, 760.0), 7.4f, 1500.0f, 5.2f, 34.0f, 56.0f, WarmCandle, false, 0.40f, 5200.0f);
		AddHallLight(*FString::Printf(TEXT("PM_Sconce_StairN_%s"), Side), FVector(SX, -5950.0, 480.0), 7.6f, 1550.0f, 5.2f, 34.0f, 56.0f, WarmCandle, false, 0.40f, 5200.0f);
	}

	// 5) Active Subterranean PostProcess via IBlendableInterface (bUnbound=true, Priority=120 > ABuildingDaylight=100!)
	//    Keep Settings free of global overrides so outdoor village views incur ZERO extra Lumen RT reflection cost;
	//    OverrideBlendableSettings applies exposure, filmic contrast & Lumen HitLighting strictly inside GSanctumInteriorBox!
	UndergroundPostProcess = NewObject<UPostProcessComponent>(this, TEXT("PM_UndergroundPostProcess"));
	UndergroundPostProcess->SetupAttachment(SceneRoot);
	UndergroundPostProcess->bUnbound = true;
	UndergroundPostProcess->Priority = 120.0f;
	UndergroundPostProcess->BlendRadius = 0.0f;
	UndergroundPostProcess->BlendWeight = 1.0f;
	UndergroundPostProcess->Settings.WeightedBlendables.Array.Add(FWeightedBlendable(1.0f, this));

	AddInstanceComponent(UndergroundPostProcess);
	UndergroundPostProcess->RegisterComponent();

	// 6) Client-only subterranean height-fog isolation timer (prevents outdoor Z=-38m valley mist from flooding Z=-60m hall)
	if (UWorld* World = GetWorld(); World && World->IsGameWorld())
	{
		World->GetTimerManager().SetTimer(
			FogIsolationTimer,
			this,
			&APlanarMarketSanctum::UpdateClientFogIsolation,
			0.20f,
			true);
	}
}

void APlanarMarketSanctum::OverrideBlendableSettings(FSceneView& View, float Weight) const
{
	if (View.bIsSceneCapture || Weight <= KINDA_SMALL_NUMBER)
	{
		return;
	}
	const FVector LocalEye = GetActorTransform().InverseTransformPosition(View.ViewMatrices.GetViewOrigin());
	if (!IsPointInsideSanctumLocal(LocalEye))
	{
		return;
	}

	const float Alpha = FMath::Clamp(Weight, 0.0f, 1.0f);
	FPostProcessSettings& S = View.FinalPostProcessSettings;

	// Authoritative subterranean exposure (overrides outdoor UDS day/night swings cleanly!)
	S.AutoExposureMethod = AEM_Histogram;
	S.AutoExposureBias = FMath::Lerp(S.AutoExposureBias, -0.05f, Alpha);
	S.AutoExposureMinBrightness = FMath::Lerp(S.AutoExposureMinBrightness, -2.2f, Alpha);
	S.AutoExposureMaxBrightness = FMath::Lerp(S.AutoExposureMaxBrightness, 2.2f, Alpha);
	S.AutoExposureLowPercent = FMath::Lerp(S.AutoExposureLowPercent, 45.0f, Alpha);
	S.AutoExposureHighPercent = FMath::Lerp(S.AutoExposureHighPercent, 85.0f, Alpha);
	S.AutoExposureSpeedUp = FMath::Lerp(S.AutoExposureSpeedUp, 5.0f, Alpha);
	S.AutoExposureSpeedDown = FMath::Lerp(S.AutoExposureSpeedDown, 3.0f, Alpha);

	// Unified v3.1 filmic contrast + Lumen mirror reflections on Nero Marquina dark marble floor
	S.ColorContrast = FMath::Lerp(S.ColorContrast, FVector4(1.02f, 1.02f, 1.02f, 1.0f), Alpha);
	S.ColorSaturation = FMath::Lerp(S.ColorSaturation, FVector4(0.92f, 0.92f, 0.92f, 1.0f), Alpha);
	S.ColorSaturationMidtones = FMath::Lerp(S.ColorSaturationMidtones, FVector4(0.96f, 0.96f, 0.95f, 1.0f), Alpha);
	S.ColorOffsetShadows = FMath::Lerp(S.ColorOffsetShadows, FVector4(0.0006f, 0.0006f, 0.0008f, 0.0f), Alpha);
	S.IndirectLightingIntensity = FMath::Lerp(S.IndirectLightingIntensity, 1.52f, Alpha);
	S.LocalExposureMethod = ELocalExposureMethod::Bilateral;
	S.LocalExposureShadowContrastScale = FMath::Lerp(S.LocalExposureShadowContrastScale, 0.56f, Alpha);
	S.LocalExposureHighlightContrastScale = FMath::Lerp(S.LocalExposureHighlightContrastScale, 0.68f, Alpha);
	S.VignetteIntensity = FMath::Lerp(S.VignetteIntensity, 0.14f, Alpha);
	S.BloomIntensity = FMath::Lerp(S.BloomIntensity, 0.18f, Alpha);
	S.FilmGrainIntensity = 0.0f;
	S.ColorGradingIntensity = 0.0f;
	S.LumenReflectionQuality = FMath::Max(S.LumenReflectionQuality, 2.0f);
	S.LumenRayLightingMode = ELumenRayLightingModeOverride::HitLightingForReflections;
	S.LumenMaxReflectionBounces = FMath::Max(S.LumenMaxReflectionBounces, 1);
}

void APlanarMarketSanctum::UpdateClientFogIsolation()
{
	if (IsDedicatedServerInstance())
	{
		return;
	}
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	const bool bIsolateEnabled = (CVarPlanarMarketFogIsolation.GetValueOnGameThread() != 0);
	bool bInside = false;
	if (bIsolateEnabled)
	{
		for (auto It = World->GetPlayerControllerIterator(); It; ++It)
		{
			if (APlayerController* PC = It->Get(); PC && PC->IsLocalController() && PC->PlayerCameraManager)
			{
				const FVector LocalEye = GetActorTransform().InverseTransformPosition(PC->PlayerCameraManager->GetCameraLocation());
				if (IsPointInsideSanctumLocal(LocalEye))
				{
					bInside = true;
					break;
				}
			}
		}
	}

	if (bInside)
	{
		// Keep outdoor UDS / ValleyMist height fog hidden on this local client while inside the Z=-60m hall.
		for (TObjectIterator<UExponentialHeightFogComponent> It; It; ++It)
		{
			UExponentialHeightFogComponent* Fog = *It;
			if (!IsValid(Fog) || Fog->GetWorld() != World)
			{
				continue;
			}
			if (!SuppressedFogVisibility.Contains(Fog))
			{
				SuppressedFogVisibility.Add(Fog, Fog->IsVisible());
			}
			if (Fog->IsVisible())
			{
				Fog->SetVisibility(false, false);
			}
		}
		bFogSuppressedForLocalCamera = true;
	}
	else if (bFogSuppressedForLocalCamera)
	{
		RestoreSuppressedFog();
	}
}

void APlanarMarketSanctum::RestoreSuppressedFog()
{
	for (const TPair<TWeakObjectPtr<UExponentialHeightFogComponent>, bool>& Pair : SuppressedFogVisibility)
	{
		if (UExponentialHeightFogComponent* Fog = Pair.Key.Get())
		{
			Fog->SetVisibility(Pair.Value, false);
		}
	}
	SuppressedFogVisibility.Reset();
	bFogSuppressedForLocalCamera = false;
}

void APlanarMarketSanctum::BuildClientContactDecals(bool bSyncFallback)
{
	const FSoftObjectPath DecalPath(ColumnContactDecalPath);
	UMaterialInterface* DecalMat = Cast<UMaterialInterface>(DecalPath.ResolveObject());
	if (!DecalMat && bSyncFallback)
	{
		DecalMat = Cast<UMaterialInterface>(DecalPath.TryLoad());
	}
	if (!DecalMat)
	{
		UE_LOG(LogTemp, Warning, TEXT("PlanarMarketSanctum: missing column contact AO decal %s"), ColumnContactDecalPath);
		return;
	}

	int32 Index = 0;
	for (const PlanarMarketLayout::FColumnDecalPose& Pose : PlanarMarketLayout::GColumnDecals)
	{
		auto* Decal = NewObject<UDecalComponent>(this, *FString::Printf(TEXT("PM_ColAO_%02d"), Index++));
		Decal->SetupAttachment(SceneRoot);
		Decal->SetMobility(EComponentMobility::Static);
		Decal->SetRelativeLocation(FVector(Pose.X, Pose.Y, Pose.Z));
		Decal->SetRelativeRotation(FRotator(-90.0f, 0.0f, 0.0f));
		Decal->DecalSize = FVector(65.0f, Pose.RadiusCm, Pose.RadiusCm);
		Decal->SetDecalMaterial(DecalMat);
		Decal->FadeScreenSize = 0.002f;
		Decal->SortOrder = 2;
		AddInstanceComponent(Decal);
		Decal->RegisterComponent();
		ColumnDecals.Add(Decal);
	}
}

void APlanarMarketSanctum::BuildClientChapelCryptLights(
	const FVector& ChapelFloor,
	const FQuat& ChapelOrientation,
	double ChapelScale)
{
	if (bClientChapelLightsBuilt)
	{
		return;
	}
	bClientChapelLightsBuilt = true;

	auto SpawnCryptLight = [&](const TCHAR* Name, const FVector& ChapelLocalCm, float Intensity, float RadiusCm, const FLinearColor& Color)
	{
		const FVector WorldPos = ChapelFloor + ChapelOrientation.RotateVector(ChapelLocalCm * ChapelScale);
		auto* Light = NewObject<UPointLightComponent>(this, FName(Name));
		Light->SetupAttachment(SceneRoot);
		Light->SetMobility(EComponentMobility::Movable);
		Light->SetWorldLocation(WorldPos);
		Light->SetIntensityUnits(ELightUnits::Unitless);
		Light->SetIntensity(Intensity);
		Light->SetUseInverseSquaredFalloff(false);
		Light->SetLightFalloffExponent(5.6f);
		Light->SetAttenuationRadius(RadiusCm);
		Light->SetSourceRadius(24.0f);
		Light->SetSoftSourceRadius(42.0f);
		Light->SetLightColor(Color, true);
		Light->SetSpecularScale(0.26f);
		Light->SetCastShadows(false);
		Light->SetCastVolumetricShadow(false);
		Light->SetVolumetricScatteringIntensity(0.0f);
		Light->InverseExposureBlend = 0.52f;
		Light->MaxDrawDistance = 3500.0f;
		Light->MaxDistanceFadeRange = 700.0f;
		AddInstanceComponent(Light);
		Light->RegisterComponent();
		HallLights.Add(Light);
	};

	// Warm welcoming stair descent torch glow + cool subterranean vestibule fill ahead of the Cyan Starlight Portal.
	SpawnCryptLight(TEXT("PM_ChapelCrypt_StairTorch"), FVector(645.0, 263.5, -45.0),  7.2f, 1100.0f, FLinearColor(1.00f, 0.76f, 0.42f));
	SpawnCryptLight(TEXT("PM_ChapelCrypt_Vestibule"),  FVector(965.0, 263.5, -165.0), 6.4f,  980.0f, FLinearColor(0.56f, 0.84f, 1.00f));
}

void APlanarMarketSanctum::EnsureBidirectionalPortalsAuthority(
	const FVector& ChapelFloor,
	const FQuat& ChapelOrientation,
	double ChapelScale,
	double ChapelSiteYaw)
{
	UWorld* World = GetWorld();
	if (!World || World->GetNetMode() == NM_Client)
	{
		return;
	}

	auto FindTaggedPortal = [World](FName Tag) -> ASceneTestPortal*
	{
		for (TActorIterator<ASceneTestPortal> It(World); It; ++It)
		{
			if (IsValid(*It) && It->ActorHasTag(Tag))
			{
				return *It;
			}
		}
		return nullptr;
	};

	auto SpawnOrGetPortal = [&](FName Tag, const FVector& Loc, const FRotator& Rot, const FVector& DestLoc, const FRotator& DestRot, const FString& Label) -> ASceneTestPortal*
	{
		ASceneTestPortal* Portal = FindTaggedPortal(Tag);
		if (!Portal)
		{
			FActorSpawnParameters Params;
			Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			Portal = World->SpawnActor<ASceneTestPortal>(ASceneTestPortal::StaticClass(), Loc, Rot, Params);
			if (!Portal)
			{
				return nullptr;
			}
			Portal->Tags.AddUnique(Tag);
		}
		else
		{
			Portal->SetActorLocationAndRotation(Loc, Rot);
		}
		Portal->ConfigureLocalTeleport(DestLoc, DestRot, Label, FColor(64, 224, 255));
		Portal->SetUseCyanVortexVisual(true);
		return Portal;
	};

	// 1) Chapel Option A Crypt Vestibule Portal -> Sanctum South Grand Arrival Terrace (facing North -Y!)
	const FVector CryptPortalLoc = ChapelFloor + ChapelOrientation.RotateVector(FVector(1110.0, 263.5, -310.0) * ChapelScale);
	const FRotator CryptPortalRot(0.0, ChapelSiteYaw + 180.0, 0.0);
	const FVector SanctumArrivalLoc = GetSanctumArrivalLocation();
	const FRotator SanctumArrivalRot = GetSanctumArrivalRotation();

	// 2) Sanctum South Grand Entrance Archway Portal -> Chapel Option A Crypt Landing (facing West up stairs!)
	const FVector SanctumPortalLoc = GetActorLocation() + FVector(0.0, -45.0, 300.0);
	const FRotator SanctumPortalRot(0.0, -90.0, 0.0);
	const FVector CryptArrivalLoc = ChapelFloor + ChapelOrientation.RotateVector(FVector(965.0, 263.5, -310.0) * ChapelScale) + FVector(0.0, 0.0, 95.0);
	const FRotator CryptArrivalRot(0.0, ChapelSiteYaw + 180.0, 0.0);

	CryptToSanctumPortal = SpawnOrGetPortal(
		TagCryptToSanctum, CryptPortalLoc, CryptPortalRot,
		SanctumArrivalLoc, SanctumArrivalRot,
		TEXT("进入星穹大圣殿（位面集市）"));

	SanctumToCryptPortal = SpawnOrGetPortal(
		TagSanctumToCrypt, SanctumPortalLoc, SanctumPortalRot,
		CryptArrivalLoc, CryptArrivalRot,
		TEXT("返回教堂圣坛地窖"));
}

void APlanarMarketSanctum::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(FogIsolationTimer);
	}
	RestoreSuppressedFog();
	if (UndergroundPostProcess)
	{
		UndergroundPostProcess->Settings.WeightedBlendables.Array.RemoveAll([this](const FWeightedBlendable& Item)
		{
			return Item.Object == this;
		});
		UndergroundPostProcess->bEnabled = false;
	}
	if (AssetLoadHandle.IsValid())
	{
		AssetLoadHandle->CancelHandle();
		AssetLoadHandle.Reset();
	}
	Super::EndPlay(EndPlayReason);
}
