#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "FPSFootstepAudioComponent.generated.h"

class USoundBase;
class USoundAttenuation;
class USoundConcurrency;
class UAudioComponent;
class UAutoFootstepEffectContext;
class ATemperateHillsWorld;
class ACharacter;
struct FStreamableHandle;
USTRUCT(BlueprintType)
struct FFPSFootstepBank
{
    GENERATED_BODY()
    UPROPERTY(EditAnywhere) TArray<TObjectPtr<USoundBase>> Sounds;
    int32 Last = INDEX_NONE;
};

/** Player foley from local or replicated movement. Uses distance, not viewmodel animation notifies. */
UCLASS(ClassGroup=(Audio), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UFPSFootstepAudioComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UFPSFootstepAudioComponent();
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* TickFunction) override;
    // Two consecutive contacts form one left/right cycle. Includes travel since
    // the 30 Hz audio tick so a viewmodel can follow this clock at render rate.
    float GetStridePhaseRadians() const;
    /** Returns equipped heavy-armor audio weight in [0, 1] (0 = cloth/modern tactical, 1 = full heavy plate). */
    float GetEquippedHeavyArmorWeight() const;
    UPROPERTY(EditAnywhere, Category="Footsteps") float Volume = .38f;
    UPROPERTY(EditAnywhere, Category="Footsteps") float ArmorFoleyVolume = .42f;
    UPROPERTY(EditAnywhere, Category="Footsteps") float WalkStrideCm = 150.f;
    UPROPERTY(EditAnywhere, Category="Footsteps") float RunStrideCm = 205.f;
    UPROPERTY(EditAnywhere, Category="Footsteps") float CrouchStrideCm = 95.f;
    UPROPERTY(EditAnywhere, Category="Footsteps") TMap<FName, FFPSFootstepBank> Banks;
private:
    bool IsDedicatedServerAudioDisabled() const;
    void RequestHeavyArmorFoleyAssets();
    void Play(FName Bank, const FVector& Position, float Gain);
    void PlayHeavyArmorFoley(FName Bank, const ACharacter* Pawn, float ArmorWeight, float Gain, float PitchOffset = 0.f, bool bInterruptible = true);
    FName GroundBank(const FHitResult& Hit) const;
    float GetStepDistanceCm(const ACharacter* Pawn) const;
    UPROPERTY() TObjectPtr<UAutoFootstepEffectContext> Context;
    UPROPERTY() TObjectPtr<USoundAttenuation> RemoteAttenuation;
    UPROPERTY() TObjectPtr<USoundAttenuation> ArmorRemoteAttenuation;
    UPROPERTY() TObjectPtr<USoundConcurrency> ArmorConcurrency;
    UPROPERTY() TMap<FName, FFPSFootstepBank> ArmorBanks;
    TSharedPtr<FStreamableHandle> ArmorFoleyLoadHandle;
    TWeakObjectPtr<UAudioComponent> ActiveArmorVoice;
    TWeakObjectPtr<ATemperateHillsWorld> Hills;
    FVector Previous = FVector::ZeroVector;
    float Distance = 0;
    float LastVerticalSpeed = 0;
    float FindWorldCountdown = 0;
    double LastArmorFoleyTime = -10.0;
    double LastCrouchShiftFoleyTime = -10.0;
    bool bInitialized = false;
    bool bWasGrounded = false;
    bool bWasWet = false;
    bool bWasCrouched = false;
    bool bWasDodging = false;
    bool bAlternateStep = false;
};
