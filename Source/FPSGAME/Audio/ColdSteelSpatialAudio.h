#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "ColdSteelSpatialAudio.generated.h"

class UAudioComponent;
class USceneComponent;
class USoundAttenuation;
class USoundBase;
class USoundConcurrency;
struct FSoundAttenuationSettings;

/**
 * Standardized 3D spatialization, physical NaturalSound distance attenuation, air-absorption LPF,
 * lightweight simple-collision occlusion, and voice concurrency tiers for FPSGAME.
 */
UENUM(BlueprintType)
enum class EColdSteelAudioTier : uint8
{
	/** Near-field foley, bow draw creaks, reload mechanics, doors/windows, crafting (~18 m). */
	IntimateFoley = 0,

	/** NPC bow releases, melee swings & impacts, tree felling, weapon foley (~32 m). */
	BowAndMelee = 1,

	/** Suppressed gunfire & suppressed smart turrets (~36 m). */
	SuppressedGun = 2,

	/** Spells, elemental magic, Elf Mage fireballs/dragon breath, mid-tier monster abilities (~48 m). */
	SkillAndMagic = 3,

	/** Lightning spire discharge, searchlight shatter, hot oil ignition, village gates, boss slams (~68 m). */
	HeavyDefense = 4,

	/** Unsuppressed smart turrets & firearm reports (~95 m). */
	Gunfire = 5,

	/** Trebuchet launch & stone impacts, heavy ballista, meteor strikes, giant boss roars (~110 m). */
	SiegeArtillery = 6,

	/** Persistent spatial loops: braziers, torches, water, machinery (~24 m). */
	AmbientLoop = 7,

	Count UMETA(Hidden)
};

/**
 * Per-world GC-safe cache of FPSGAME's 8 tiered USoundAttenuation & USoundConcurrency presets.
 * Automatically skipped on dedicated servers and cleaned up cleanly on PIE/level unload.
 */
UCLASS()
class FPSGAME_API UColdSteelSpatialAudioSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	USoundAttenuation* GetAttenuation(EColdSteelAudioTier Tier);
	USoundConcurrency* GetConcurrency(EColdSteelAudioTier Tier);

private:
	void EnsurePresetsBuilt();

	UPROPERTY(Transient)
	TArray<TObjectPtr<USoundAttenuation>> TierAttenuations;

	UPROPERTY(Transient)
	TArray<TObjectPtr<USoundConcurrency>> TierConcurrencies;

	bool bLastOcclusionEnabled = true;
};

namespace ColdSteelSpatialAudio
{
	/** Maximum audible distance in cm (InnerRadius + FalloffDistance) for the tier. */
	FPSGAME_API float GetMaxAudibleDistanceCm(EColdSteelAudioTier Tier);

	/** Populate a raw FSoundAttenuationSettings struct (zero UObject allocation, ideal for UAudioComponent::AdjustAttenuation). */
	FPSGAME_API void FillAttenuationSettings(EColdSteelAudioTier Tier, FSoundAttenuationSettings& OutSettings);

	/** Retrieve cached world-scoped USoundAttenuation* (nullptr on dedicated server). */
	FPSGAME_API USoundAttenuation* GetAttenuation(const UObject* WorldContextObject, EColdSteelAudioTier Tier);

	/** Retrieve cached world-scoped USoundConcurrency* (nullptr on dedicated server). */
	FPSGAME_API USoundConcurrency* GetConcurrency(const UObject* WorldContextObject, EColdSteelAudioTier Tier);

	/** Returns nullptr if Sound already owns a valid 3D USoundAttenuation asset (preserving bespoke curves), else returns Tier fallback. */
	FPSGAME_API USoundAttenuation* ResolveAttenuation(const UObject* WorldContextObject, const USoundBase* Sound, EColdSteelAudioTier Tier);

	/** Returns nullptr if Sound already owns ConcurrencySet entries, else returns Tier fallback concurrency. */
	FPSGAME_API USoundConcurrency* ResolveConcurrency(const UObject* WorldContextObject, const USoundBase* Sound, EColdSteelAudioTier Tier);

	/** True if any local audio listener is within MarginScale * MaxAudibleDistanceCm (always false on dedicated server). */
	FPSGAME_API bool IsWithinAudibleRange(const UWorld* World, const FVector& Location, EColdSteelAudioTier Tier, float MarginScale = 1.08f);

	/** Apply 3D spatialization, NaturalSound attenuation, LPF, occlusion & concurrency directly to a UAudioComponent. */
	FPSGAME_API void ApplyToComponent(UAudioComponent* AudioComp, EColdSteelAudioTier Tier);

	/** Play a fire-and-forget 3D sound at Location with full distance attenuation, LPF, occlusion, concurrency, and early distance cull. */
	FPSGAME_API void PlayAtLocation(
		const UObject* WorldContextObject,
		USoundBase* Sound,
		const FVector& Location,
		EColdSteelAudioTier Tier,
		float VolumeMultiplier = 1.f,
		float PitchMultiplier = 1.f,
		float StartTime = 0.f);

	/** Rotation-preserving overload of PlayAtLocation. */
	FPSGAME_API void PlayAtLocation(
		const UObject* WorldContextObject,
		USoundBase* Sound,
		const FVector& Location,
		const FRotator& Rotation,
		EColdSteelAudioTier Tier,
		float VolumeMultiplier = 1.f,
		float PitchMultiplier = 1.f,
		float StartTime = 0.f);

	/** Spawn a 3D UAudioComponent at Location (for controllable one-shots/loops). Returns nullptr on dedicated server. */
	FPSGAME_API UAudioComponent* SpawnAtLocation(
		const UObject* WorldContextObject,
		USoundBase* Sound,
		const FVector& Location,
		EColdSteelAudioTier Tier,
		float VolumeMultiplier = 1.f,
		float PitchMultiplier = 1.f,
		float StartTime = 0.f,
		bool bAutoDestroy = true);

	/** Spawn a 3D UAudioComponent attached to AttachToComponent with full spatial attenuation & concurrency. Returns nullptr on dedicated server. */
	FPSGAME_API UAudioComponent* SpawnAttached(
		USoundBase* Sound,
		USceneComponent* AttachToComponent,
		EColdSteelAudioTier Tier,
		FName AttachPointName = NAME_None,
		FVector Location = FVector::ZeroVector,
		EAttachLocation::Type LocationType = EAttachLocation::KeepRelativeOffset,
		bool bStopWhenAttachedToDestroyed = true,
		float VolumeMultiplier = 1.f,
		float PitchMultiplier = 1.f,
		float StartTime = 0.f,
		bool bAutoDestroy = true);
}
