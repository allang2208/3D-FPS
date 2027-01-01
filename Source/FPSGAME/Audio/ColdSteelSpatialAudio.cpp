#include "ColdSteelSpatialAudio.h"
#include "Components/AudioComponent.h"
#include "Components/SceneComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundConcurrency.h"
#include "UObject/UnrealType.h"

namespace
{
	TAutoConsoleVariable<int32> CVarColdSteelAudioOcclusion(
		TEXT("fps.Audio.Occlusion"),
		1,
		TEXT("Enable lightweight simple-collision 3D wall/building occlusion LPF for ColdSteelSpatialAudio (1=on, 0=off)."),
		ECVF_Default);

	struct FColdSteelTierSpec
	{
		float InnerRadiusCm;
		float FalloffCm;
		float StereoSpreadCm;
		float LpfMinCm;
		float LpfMaxCm;
		float LpfFreqAtMaxHz;
		bool  bEnableOcclusion;
		float OcclusionLpfHz;
		float OcclusionVol;
		float OcclusionInterpSec;
		int32 MaxConcurrency;
		float ConcurrencyVolScale;
	};

	constexpr FColdSteelTierSpec GSpecs[static_cast<int32>(EColdSteelAudioTier::Count)] = {
		// IntimateFoley (~18 m)
		{ 120.f,  1680.f, 120.f,  350.f,  1700.f, 2200.f, true, 1500.f, 0.55f, 0.14f,  6, 0.88f },
		// BowAndMelee (~32 m)
		{ 200.f,  3000.f, 150.f,  600.f,  3000.f, 2000.f, true, 1600.f, 0.58f, 0.14f,  8, 0.86f },
		// SuppressedGun (~36 m)
		{ 200.f,  3400.f, 150.f,  800.f,  3400.f, 1800.f, true, 1500.f, 0.55f, 0.12f,  8, 0.86f },
		// SkillAndMagic (~48 m)
		{ 300.f,  4500.f, 180.f, 1000.f,  4500.f, 1800.f, true, 1800.f, 0.62f, 0.15f,  8, 0.84f },
		// HeavyDefense (~68 m)
		{ 450.f,  6350.f, 220.f, 1400.f,  6400.f, 1600.f, true, 2000.f, 0.68f, 0.16f,  6, 0.82f },
		// Gunfire (~95 m)
		{ 350.f,  9150.f, 200.f, 1800.f,  9000.f, 1500.f, true, 2200.f, 0.72f, 0.14f, 10, 0.82f },
		// SiegeArtillery (~110 m)
		{ 600.f, 10400.f, 260.f, 2400.f, 10500.f, 1400.f, true, 2400.f, 0.75f, 0.18f,  4, 0.85f },
		// AmbientLoop (~24 m)
		{ 220.f,  2180.f, 160.f,  500.f,  2200.f, 1800.f, true, 1400.f, 0.52f, 0.22f,  6, 0.88f },
	};

	const FColdSteelTierSpec& GetTierSpec(EColdSteelAudioTier Tier)
	{
		const int32 Idx = FMath::Clamp(static_cast<int32>(Tier), 0, static_cast<int32>(EColdSteelAudioTier::Count) - 1);
		return GSpecs[Idx];
	}

	UWorld* ResolvePlayWorld(const UObject* WorldContextObject)
	{
		if (!WorldContextObject) return nullptr;
		if (UWorld* W = WorldContextObject->GetWorld()) return W;
		return GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	}
	bool HasValidAsset3DAttenuation(const USoundBase* Sound, float& OutMaxDistCm)
	{
		if (!Sound) return false;
		const FSoundAttenuationSettings* Settings = Sound->GetAttenuationSettingsToApply();
		if (!Settings || !Settings->bAttenuate || !Settings->bSpatialize) return false;
		const float Inner = FMath::Max3(Settings->AttenuationShapeExtents.X, Settings->AttenuationShapeExtents.Y, Settings->AttenuationShapeExtents.Z);
		const float Total = Inner + FMath::Max(0.f, Settings->FalloffDistance);
		if (Total <= 10.f) return false;
		OutMaxDistCm = Total;
		return true;
	}

	bool IsDedicatedServerWorld(const UWorld* World)
	{
		if (IsRunningDedicatedServer()) return true;
		if (!World) return false;
		if (World->GetNetMode() == NM_DedicatedServer) return true;
		if (const UGameInstance* GI = World->GetGameInstance())
		{
			if (GI->IsDedicatedServerInstance()) return true;
		}
		return false;
	}

	bool IsWithinDistance(const UWorld* World, const FVector& Location, float MaxDistCm, float MarginScale)
	{
		if (!World || IsDedicatedServerWorld(World)) return false;
		const double MaxDist = static_cast<double>(MaxDistCm) * FMath::Max(1.0, static_cast<double>(MarginScale));
		const double MaxDistSq = MaxDist * MaxDist;

		bool bFoundListener = false;
		for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
		{
			const APlayerController* PC = It->Get();
			if (!IsValid(PC) || !PC->IsLocalController()) continue;

			FVector ListenerLoc = FVector::ZeroVector;
			FVector Fwd, Right;
			PC->GetAudioListenerPosition(ListenerLoc, Fwd, Right);
			if (ListenerLoc.IsNearlyZero())
			{
				if (PC->PlayerCameraManager)
				{
					ListenerLoc = PC->PlayerCameraManager->GetCameraLocation();
				}
				else if (const APawn* P = PC->GetPawn())
				{
					ListenerLoc = P->GetActorLocation();
				}
				else
				{
					continue;
				}
			}
			bFoundListener = true;
			if (FVector::DistSquared(ListenerLoc, Location) <= MaxDistSq)
			{
				return true;
			}
		}

		// If no local listener exists yet (e.g. headless preview or early startup), allow playback cleanly.
		return !bFoundListener;
	}
}

bool UColdSteelSpatialAudioSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	if (!Super::ShouldCreateSubsystem(Outer)) return false;
	const UWorld* World = Cast<UWorld>(Outer);
	return World && !IsDedicatedServerWorld(World);
}

void UColdSteelSpatialAudioSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	EnsurePresetsBuilt();
}

void UColdSteelSpatialAudioSubsystem::Deinitialize()
{
	TierAttenuations.Reset();
	TierConcurrencies.Reset();
	Super::Deinitialize();
}

void UColdSteelSpatialAudioSubsystem::EnsurePresetsBuilt()
{
	const int32 Count = static_cast<int32>(EColdSteelAudioTier::Count);
	const bool bOccNow = (CVarColdSteelAudioOcclusion.GetValueOnGameThread() != 0);

	if (TierAttenuations.Num() == Count && TierConcurrencies.Num() == Count)
	{
		if (bLastOcclusionEnabled != bOccNow)
		{
			bLastOcclusionEnabled = bOccNow;
			for (int32 i = 0; i < Count; ++i)
			{
				if (USoundAttenuation* Att = TierAttenuations[i])
				{
					ColdSteelSpatialAudio::FillAttenuationSettings(static_cast<EColdSteelAudioTier>(i), Att->Attenuation);
				}
			}
		}
		return;
	}

	bLastOcclusionEnabled = bOccNow;
	TierAttenuations.SetNum(Count);
	TierConcurrencies.SetNum(Count);

	for (int32 i = 0; i < Count; ++i)
	{
		const EColdSteelAudioTier Tier = static_cast<EColdSteelAudioTier>(i);
		const FColdSteelTierSpec& Spec = GetTierSpec(Tier);

		USoundAttenuation* Att = NewObject<USoundAttenuation>(this);
		ColdSteelSpatialAudio::FillAttenuationSettings(Tier, Att->Attenuation);
		TierAttenuations[i] = Att;

		USoundConcurrency* Con = NewObject<USoundConcurrency>(this);
		Con->Concurrency.MaxCount = Spec.MaxConcurrency;
		Con->Concurrency.bLimitToOwner = false;
		Con->Concurrency.ResolutionRule = EMaxConcurrentResolutionRule::StopFarthestThenPreventNew;
		// UE 5.8 exposes this editable field through reflection but has no public setter.
		if (const FFloatProperty* Scale = FindFProperty<FFloatProperty>(FSoundConcurrencySettings::StaticStruct(), TEXT("VolumeScale")))
		{
			Scale->SetPropertyValue_InContainer(&Con->Concurrency, Spec.ConcurrencyVolScale);
		}
		Con->Concurrency.VolumeScaleMode = EConcurrencyVolumeScaleMode::Distance;
		Con->Concurrency.VolumeScaleAttackTime = 0.02f;
		Con->Concurrency.VolumeScaleReleaseTime = 0.35f;
		Con->Concurrency.bVolumeScaleCanRelease = true;
		TierConcurrencies[i] = Con;
	}
}

USoundAttenuation* UColdSteelSpatialAudioSubsystem::GetAttenuation(EColdSteelAudioTier Tier)
{
	EnsurePresetsBuilt();
	const int32 Idx = FMath::Clamp(static_cast<int32>(Tier), 0, TierAttenuations.Num() - 1);
	return TierAttenuations.IsValidIndex(Idx) ? TierAttenuations[Idx].Get() : nullptr;
}

USoundConcurrency* UColdSteelSpatialAudioSubsystem::GetConcurrency(EColdSteelAudioTier Tier)
{
	EnsurePresetsBuilt();
	const int32 Idx = FMath::Clamp(static_cast<int32>(Tier), 0, TierConcurrencies.Num() - 1);
	return TierConcurrencies.IsValidIndex(Idx) ? TierConcurrencies[Idx].Get() : nullptr;
}

namespace ColdSteelSpatialAudio
{
	float GetMaxAudibleDistanceCm(EColdSteelAudioTier Tier)
	{
		const FColdSteelTierSpec& Spec = GetTierSpec(Tier);
		return Spec.InnerRadiusCm + Spec.FalloffCm;
	}

	void FillAttenuationSettings(EColdSteelAudioTier Tier, FSoundAttenuationSettings& OutSettings)
	{
		const FColdSteelTierSpec& Spec = GetTierSpec(Tier);
		const bool bAllowOcclusion = (CVarColdSteelAudioOcclusion.GetValueOnAnyThread() != 0) && Spec.bEnableOcclusion;

		OutSettings.bAttenuate = true;
		OutSettings.bSpatialize = true;
		OutSettings.SpatializationAlgorithm = ESoundSpatializationAlgorithm::SPATIALIZATION_Default;
		OutSettings.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound;
		OutSettings.AttenuationShape = EAttenuationShape::Sphere;
		OutSettings.AttenuationShapeExtents = FVector(Spec.InnerRadiusCm, 0.f, 0.f);
		OutSettings.FalloffDistance = Spec.FalloffCm;
		OutSettings.StereoSpread = Spec.StereoSpreadCm;
		// Smoothly blend to non-spatialized within 35..85 cm so 1P self-originating sounds never hard-pan L/R
		OutSettings.NonSpatializedRadiusStart = 35.f;
		OutSettings.NonSpatializedRadiusEnd = 85.f;

		// Natural high-frequency air absorption over distance
		OutSettings.bAttenuateWithLPF = true;
		OutSettings.LPFRadiusMin = Spec.LpfMinCm;
		OutSettings.LPFRadiusMax = Spec.LpfMaxCm;
		OutSettings.LPFFrequencyAtMin = 20000.f;
		OutSettings.LPFFrequencyAtMax = Spec.LpfFreqAtMaxHz;

		// Lightweight simple-collision wall/building occlusion (muffles behind walls without complex mesh traces)
		OutSettings.bEnableOcclusion = bAllowOcclusion;
		OutSettings.bUseComplexCollisionForOcclusion = false;
		OutSettings.OcclusionTraceChannel = ECC_Visibility;
		OutSettings.OcclusionLowPassFilterFrequency = Spec.OcclusionLpfHz;
		OutSettings.OcclusionVolumeAttenuation = Spec.OcclusionVol;
		OutSettings.OcclusionInterpolationTime = Spec.OcclusionInterpSec;
	}

	USoundAttenuation* GetAttenuation(const UObject* WorldContextObject, EColdSteelAudioTier Tier)
	{
		UWorld* World = ResolvePlayWorld(WorldContextObject);
		if (!World || IsDedicatedServerWorld(World)) return nullptr;
		if (auto* Sub = World->GetSubsystem<UColdSteelSpatialAudioSubsystem>())
		{
			return Sub->GetAttenuation(Tier);
		}
		return nullptr;
	}

	USoundConcurrency* GetConcurrency(const UObject* WorldContextObject, EColdSteelAudioTier Tier)
	{
		UWorld* World = ResolvePlayWorld(WorldContextObject);
		if (!World || IsDedicatedServerWorld(World)) return nullptr;
		if (auto* Sub = World->GetSubsystem<UColdSteelSpatialAudioSubsystem>())
		{
			return Sub->GetConcurrency(Tier);
		}
		return nullptr;
	}

	USoundAttenuation* ResolveAttenuation(const UObject* WorldContextObject, const USoundBase* Sound, EColdSteelAudioTier Tier)
	{
		float DummyMax = 0.f;
		if (HasValidAsset3DAttenuation(Sound, DummyMax))
		{
			return nullptr;
		}
		return GetAttenuation(WorldContextObject, Tier);
	}

	USoundConcurrency* ResolveConcurrency(const UObject* WorldContextObject, const USoundBase* Sound, EColdSteelAudioTier Tier)
	{
		if (Sound && !Sound->ConcurrencySet.IsEmpty())
		{
			return nullptr;
		}
		return GetConcurrency(WorldContextObject, Tier);
	}

	bool IsWithinAudibleRange(const UWorld* World, const FVector& Location, EColdSteelAudioTier Tier, float MarginScale)
	{
		return IsWithinDistance(World, Location, GetMaxAudibleDistanceCm(Tier), MarginScale);
	}

	void ApplyToComponent(UAudioComponent* AudioComp, EColdSteelAudioTier Tier)
	{
		if (!IsValid(AudioComp)) return;
		UWorld* World = AudioComp->GetWorld();
		if (IsDedicatedServerWorld(World)) return;

		AudioComp->bIsUISound = false;
		AudioComp->bAllowSpatialization = true;

		if (USoundAttenuation* Att = GetAttenuation(AudioComp, Tier))
		{
			AudioComp->bOverrideAttenuation = false;
			AudioComp->AttenuationSettings = Att;
		}
		else
		{
			AudioComp->bOverrideAttenuation = true;
			FillAttenuationSettings(Tier, AudioComp->AttenuationOverrides);
		}

		if (USoundConcurrency* Con = GetConcurrency(AudioComp, Tier))
		{
			AudioComp->ConcurrencySet.Add(Con);
		}
	}

	void PlayAtLocation(
		const UObject* WorldContextObject,
		USoundBase* Sound,
		const FVector& Location,
		EColdSteelAudioTier Tier,
		float VolumeMultiplier,
		float PitchMultiplier,
		float StartTime)
	{
		PlayAtLocation(WorldContextObject, Sound, Location, FRotator::ZeroRotator, Tier, VolumeMultiplier, PitchMultiplier, StartTime);
	}

	void PlayAtLocation(
		const UObject* WorldContextObject,
		USoundBase* Sound,
		const FVector& Location,
		const FRotator& Rotation,
		EColdSteelAudioTier Tier,
		float VolumeMultiplier,
		float PitchMultiplier,
		float StartTime)
	{
		if (!IsValid(Sound) || !WorldContextObject) return;
		UWorld* World = ResolvePlayWorld(WorldContextObject);
		if (!World || IsDedicatedServerWorld(World)) return;

		float AssetMaxDistCm = 0.f;
		const bool bKeepAssetAtt = HasValidAsset3DAttenuation(Sound, AssetMaxDistCm);
		const float EffectiveMaxDist = bKeepAssetAtt ? AssetMaxDistCm : GetMaxAudibleDistanceCm(Tier);
		if (!IsWithinDistance(World, Location, EffectiveMaxDist, 1.08f)) return;

		USoundAttenuation* Att = bKeepAssetAtt ? nullptr : GetAttenuation(World, Tier);
		USoundConcurrency* Con = Sound->ConcurrencySet.IsEmpty() ? GetConcurrency(World, Tier) : nullptr;
		UGameplayStatics::PlaySoundAtLocation(
			World, Sound, Location, Rotation, VolumeMultiplier, PitchMultiplier, StartTime, Att, Con);
	}

	UAudioComponent* SpawnAtLocation(
		const UObject* WorldContextObject,
		USoundBase* Sound,
		const FVector& Location,
		EColdSteelAudioTier Tier,
		float VolumeMultiplier,
		float PitchMultiplier,
		float StartTime,
		bool bAutoDestroy)
	{
		if (!IsValid(Sound) || !WorldContextObject) return nullptr;
		UWorld* World = ResolvePlayWorld(WorldContextObject);
		if (!World || IsDedicatedServerWorld(World)) return nullptr;

		float AssetMaxDistCm = 0.f;
		const bool bKeepAssetAtt = HasValidAsset3DAttenuation(Sound, AssetMaxDistCm);
		USoundAttenuation* Att = bKeepAssetAtt ? nullptr : GetAttenuation(World, Tier);
		USoundConcurrency* Con = Sound->ConcurrencySet.IsEmpty() ? GetConcurrency(World, Tier) : nullptr;
		return UGameplayStatics::SpawnSoundAtLocation(
			World, Sound, Location, FRotator::ZeroRotator, VolumeMultiplier, PitchMultiplier, StartTime, Att, Con, bAutoDestroy);
	}

	UAudioComponent* SpawnAttached(
		USoundBase* Sound,
		USceneComponent* AttachToComponent,
		EColdSteelAudioTier Tier,
		FName AttachPointName,
		FVector Location,
		EAttachLocation::Type LocationType,
		bool bStopWhenAttachedToDestroyed,
		float VolumeMultiplier,
		float PitchMultiplier,
		float StartTime,
		bool bAutoDestroy)
	{
		if (!IsValid(Sound) || !IsValid(AttachToComponent)) return nullptr;
		UWorld* World = AttachToComponent->GetWorld();
		if (!World || IsDedicatedServerWorld(World)) return nullptr;

		float AssetMaxDistCm = 0.f;
		const bool bKeepAssetAtt = HasValidAsset3DAttenuation(Sound, AssetMaxDistCm);
		USoundAttenuation* Att = bKeepAssetAtt ? nullptr : GetAttenuation(World, Tier);
		USoundConcurrency* Con = Sound->ConcurrencySet.IsEmpty() ? GetConcurrency(World, Tier) : nullptr;
		return UGameplayStatics::SpawnSoundAttached(
			Sound, AttachToComponent, AttachPointName, Location, FRotator::ZeroRotator, LocationType,
			bStopWhenAttachedToDestroyed, VolumeMultiplier, PitchMultiplier, StartTime, Att, Con, bAutoDestroy);
	}
}
