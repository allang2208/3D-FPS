#pragma once

#include "CoreMinimal.h"
#include "Containers/StaticArray.h"
#include "Subsystems/WorldSubsystem.h"
#include "UObject/ObjectKey.h"
#include "ShieldAudioSubsystem.generated.h"

class UAudioComponent;
class USoundAttenuation;
class USoundBase;
class USoundConcurrency;
struct FStreamableHandle;

UENUM()
enum class EShieldAudioCue : uint8
{
    GuardBrace = 0,
    ParryTrigger,
    GuardBreak,
    Whoosh,
    BashHit,
    ChargeLaunch,
    ChargeBrake,
    ChargeImpact,
    WallBossStop,
    Shockwave,
    Count UMETA(Hidden)
};

/**
 * Shared world subsystem for all Wooden Buckler / Offhand Shield combat audio.
 *
 * Guarantees:
 * - Zero tick; purely event-driven O(1) lookup.
 * - Complete Dedicated Server suppression (NM_DedicatedServer, IsRunningDedicatedServer,
 *   and PIE Dedicated Server Instance via UGameInstance::IsDedicatedServerInstance).
 * - Async preloading of all 15 SoundWaves + ATT_ShieldCombat_3D + CON_ShieldCombat via StreamableManager.
 * - Per-actor no-repeat variation selection + subtle +/-3% pitch jitter (zero 0.50x pitch stretching).
 * - Per-actor channel 40 ms FadeOut anti-stacking so rapid inputs stay crisp without clipping.
 * - Clean local-owner 2D vs remote-observer 3D spatialized routing (never double-firing 2D+3D).
 */
UCLASS()
class FPSGAME_API UShieldAudioSubsystem : public UWorldSubsystem
{
    GENERATED_BODY()

public:
    static void GatherPreloadPaths(TArray<FSoftObjectPath>& OutPaths);

    virtual void Initialize(FSubsystemCollectionBase& Collection) override;
    virtual void Deinitialize() override;

    bool IsAudioSuppressed() const;
    void PreloadBank();

    USoundBase* ResolveCueSound(EShieldAudioCue Cue, const AActor* Instigator = nullptr);
    USoundAttenuation* GetAttenuation() const { return Attenuation3D.Get(); }
    USoundConcurrency* GetConcurrency() const { return Concurrency.Get(); }

    /**
     * Plays a shield combat cue:
     * - Local owner pawn -> crisp 2D (zero 2D+3D doubling).
     * - Remote actor / non-local pawn -> 3D spatialized (attached for moving cues, at-location for impacts).
     */
    UAudioComponent* PlayCue(const AActor* Instigator, EShieldAudioCue Cue, const FVector& WorldLocation,
        bool bAttachToActor = false, float VolumeScale = 1.0f, float PitchCenter = 1.0f);

    /** Explicit 3D world playback for remote multicast observers (e.g. MulticastGuardImpactFX). */
    UAudioComponent* PlayCue3D(const AActor* Instigator, EShieldAudioCue Cue, const FVector& WorldLocation,
        float VolumeScale = 1.0f, float PitchCenter = 1.0f);

private:
    enum class EVoiceChannel : uint8
    {
        StanceOrMotion = 0,
        Impact,
        Shockwave,
    };

    static EVoiceChannel ChannelForCue(EShieldAudioCue Cue);
    static void GetPathsForCue(EShieldAudioCue Cue, TArray<const TCHAR*, TInlineAllocator<4>>& OutPaths);

    void PopulateResolvedBank();
    void EnsureCueLoaded(EShieldAudioCue Cue);
    void TrackActorVoice(const AActor* Instigator, EVoiceChannel Channel, UAudioComponent* Comp);
    void PruneStaleActorStates();
    bool IsWithinRemoteAudibleRange(const FVector& WorldLocation) const;

    struct FActorAudioState
    {
        TStaticArray<int8, static_cast<int32>(EShieldAudioCue::Count)> LastVariant{ InPlace, static_cast<int8>(-1) };
        TStaticArray<TWeakObjectPtr<UAudioComponent>, 3> ActiveVoices;
    };

    TArray<TObjectPtr<USoundBase>> Bank[static_cast<int32>(EShieldAudioCue::Count)];

    UPROPERTY(Transient)
    TArray<TObjectPtr<USoundBase>> RetainedSounds;

    UPROPERTY(Transient)
    TObjectPtr<USoundAttenuation> Attenuation3D;

    UPROPERTY(Transient)
    TObjectPtr<USoundConcurrency> Concurrency;

    TSharedPtr<FStreamableHandle> PreloadHandle;
    bool bPreloadRequested = false;

    TMap<FObjectKey, FActorAudioState> ActorStates;
};
