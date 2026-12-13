#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "MimicCallerPlayerComponent.generated.h"

class UAudioComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class USoundClass;
class USoundMix;

/**
 * Per-player presentation & movement state for the crimson event 「模仿声音的求救者 (mimicCaller)」.
 *
 * Created on demand by the server (GetOrCreate, replicated like UPlayerKnockdownComponent):
 *  - bCautiousWalk (replicated): forced "警戒步行" inside the mutation zone — sprint/slide blocked and
 *    ground speed capped on BOTH server and owning client CMC (prediction-consistent), camera lowered,
 *    FOV narrowed and a slow breathing sway added through the character camera pipeline (GetCameraMotion).
 *  - Client RPCs drive owner-only presentation: dread camera push/shake, parry clang kick,
 *    30 s 「心悸」 palpitation filter (master low-pass + heartbeat), and the low-SAN hallucination
 *    (forced look-back + glowing blue eyes in the dark).
 * Dedicated Server never creates audio, MIDs, ISMs or sound mixes.
 */
UCLASS(ClassGroup=(Dungeon), meta=(BlueprintSpawnableComponent))
class FPSGAME_API UMimicCallerPlayerComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UMimicCallerPlayerComponent();

	static UMimicCallerPlayerComponent* GetOrCreate(AActor* Owner);
	static UMimicCallerPlayerComponent* Find(const AActor* Owner);

	/** Ground speed multiplier consumed by UFPSCharacterMovementComponent::GetMaxSpeed (1.0 when unaffected). */
	static float MoveSpeedMultiplier(const AActor* Owner);
	/** True while cautious walk forbids sprint / slide. */
	static bool BlocksSprint(const AActor* Owner);

	/** Authority: toggles forced cautious walk; ThreatLocation is where the voice comes from. */
	void SetCautiousWalk(bool bEnable, const FVector& InThreatLocation);
	bool IsCautiousWalk() const { return bCautiousWalk; }

	UFUNCTION(Client, Reliable)
	void ClientPlayDreadApproach(FVector_NetQuantize ThreatPoint);

	UFUNCTION(Client, Reliable)
	void ClientPlayParryClang(FVector_NetQuantize ImpactPoint);

	UFUNCTION(Client, Reliable)
	void ClientPlayPalpitation(float DurationSeconds);

	UFUNCTION(Client, Reliable)
	void ClientPlayHallucination(FVector_NetQuantize LookTarget, float DurationSeconds);

	/** Local camera layer (actor-local offset, additive rotation, additive vertical FOV degrees). */
	void GetCameraMotion(FVector& OutLocalOffset, FRotator& OutRotation, float& OutFOV) const;

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

protected:
	virtual void OnRegister() override;
	virtual void OnUnregister() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
	UPROPERTY(ReplicatedUsing = OnRep_CautiousWalk)
	bool bCautiousWalk = false;

	UPROPERTY(Replicated)
	FVector_NetQuantize ThreatLocation = FVector::ZeroVector;

	UFUNCTION()
	void OnRep_CautiousWalk();

	bool IsLocalPresentation() const;
	void RefreshTickState();
	void RefreshOwnerSpeedLimits() const;
	void StartPalpitationLocal(float DurationSeconds);
	void StopPalpitationLocal();
	void SpawnHallucinationEyesLocal();
	void ClearHallucinationLocal();

	// Local presentation clocks (owning client / listen host only)
	float CautiousAlpha = 0.f;
	float PresentationTime = 0.f;
	float DreadAge = -1.f;
	float ClangKick = 0.f;
	float PalpitationRemaining = 0.f;
	float PalpitationDuration = 0.f;
	float HallucinationAge = -1.f;
	float HallucinationDuration = 0.f;
	FVector HallucinationTarget = FVector::ZeroVector;
	TWeakObjectPtr<class APlayerController> HallucinationLockedPC;
	TWeakObjectPtr<class UFPSCombatHealthComponent> CachedHealth;
	bool bInputLockedByHallucination = false;
	bool bPalpitationMixPushed = false;

	UPROPERTY(Transient)
	TObjectPtr<UAudioComponent> HeartbeatAudio;

	UPROPERTY(Transient)
	TObjectPtr<UAudioComponent> WhisperAudio;

	UPROPERTY(Transient)
	TObjectPtr<UAudioComponent> WhisperAudioLayerB;

	UPROPERTY(Transient)
	TObjectPtr<USoundMix> PalpitationMix;

	UPROPERTY(Transient)
	TObjectPtr<USoundClass> HeartbeatSoundClass;

	UPROPERTY(Transient)
	TObjectPtr<UInstancedStaticMeshComponent> EyesISM;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> EyesMID;
};
