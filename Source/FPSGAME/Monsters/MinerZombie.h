#pragma once

#include "CoreMinimal.h"
#include "MonsterRagdollPhysics.h"
#include "NurseZombie.h"
#include "MinerZombie.generated.h"

class UAnimSequence;
class UFatZombieAnimInstance;
class UMaterialInterface;
class USecurityHatComponent;
class USkeletalMesh;
class USoundAttenuation;
class USpotLightComponent;
class UStaticMeshComponent;

/** Mine zombie sharing Base Body A: pickaxe melee knockback, detachable headlamp hard hat, 60% ragdoll death. */
UCLASS(Blueprintable)
class FPSGAME_API AMinerZombie : public ANurseZombie
{
    GENERATED_BODY()
public:
    AMinerZombie(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());
    virtual void OnConstruction(const FTransform& Transform) override;
    virtual void PostInitializeComponents() override;
    virtual void BeginPlay() override;
    static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);
    static void GatherSharedBasePaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    virtual void Tick(float DeltaSeconds) override;
    virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Animation") TObjectPtr<UAnimSequence> DeathClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Animation") TObjectPtr<UAnimSequence> HitReactionClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Animation") TObjectPtr<UAnimSequence> StaggerClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Animation") TObjectPtr<UAnimSequence> EmergeClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Animation") TArray<TObjectPtr<UAnimSequence>> IdleVariants;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Animation") TArray<TObjectPtr<UAnimSequence>> WalkVariants;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Animation") TArray<TObjectPtr<UAnimSequence>> AttackVariants;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Animation") TArray<TObjectPtr<UAnimSequence>> HitVariants;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Animation") TArray<TObjectPtr<UAnimSequence>> StaggerVariants;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Animation") TArray<TObjectPtr<UAnimSequence>> DeathVariants;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Animation", meta=(ClampMin="1", Units="cm/s")) float AnimationWalkSpeed = 140.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Animation", meta=(ClampMin="0", ClampMax="0.5", Units="s")) float AnimationBlendSeconds = 0.18f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Combat", meta=(ClampMin="0", Units="cm")) float MeleeReachGraceCM = 30.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Combat", meta=(ClampMin="800", Units="cm")) float LeashRadius = 3600.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Combat", meta=(ClampMin="0", Units="cm/s")) float MeleeKnockbackSpeed = 420.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Combat", meta=(ClampMin="0", Units="cm/s")) float MeleeKnockbackLift = 110.f;
    /** Passive: wearing the safety helmet blocks 1 headshot's damage and drops the helmet onto the ground. */
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Combat") bool bHelmetBlocksFirstHeadshot = true;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Audio", meta=(ClampMin="0", Units="s")) float SwingSoundTime = 0.40f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Audio", meta=(ClampMin="0", ClampMax="2")) float IdleVoiceVolume = 0.62f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Audio", meta=(ClampMin="0.4", ClampMax="1.6")) float IdleVoicePitchMin = 0.94f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Audio", meta=(ClampMin="0.4", ClampMax="1.6")) float IdleVoicePitchMax = 1.04f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Audio", meta=(ClampMin="100", Units="cm")) float IdleVoiceFalloffCM = 820.f;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="MinerZombie|Audio") TObjectPtr<USoundBase> SwingAttackSound;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="MinerZombie|Audio") TObjectPtr<USoundBase> HelmetDeflectSound;

    virtual bool CanMinerAttackTarget(APawn* Victim) const;
    virtual float MinerCombatStoppingRange() const;
    virtual bool CanCloseSightToAttack(APawn* Victim) const { return HasMeleeSight(Victim); }
    bool IsMinerAttackCooldownReady() const { return AttackCooldownReady(); }
    void FaceCombatTarget(const APawn* Victim, float DeltaSeconds, float TurnRateDeg = 540.f);
    bool IsHeadOrHelmetHit(const FHitResult& Hit) const;
    virtual void OnHelmetDetachedStateChanged(bool bDetached);
    /** Summoned underground climb-out: plays EmergeClip climbing out of black subterranean smoke, replicated to clients. */
    void BeginUndergroundEmerge(float DurationSeconds = 2.38f);
    bool IsEmerging() const { return bEmerging && State != ENurseState::Dead; }

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Death") bool bDeathRagdoll = true;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Death", meta=(ClampMin="0.2", ClampMax="0.85")) float DeathRagdollFraction = 0.52f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Death", meta=(ClampMin="0", Units="s")) float RagdollDelay = 0.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="MinerZombie|Death", meta=(ClampMin="0", ClampMax="300", Units="cm/s")) float RagdollImpulseSpeed = 120.f;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="MinerZombie|Death") bool bRagdollActive = false;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="MinerZombie|Equipment") TObjectPtr<USecurityHatComponent> MinerHelmet;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="MinerZombie|Equipment") TObjectPtr<USpotLightComponent> HeadlampLight;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="MinerZombie|Equipment") TObjectPtr<UStaticMeshComponent> PrimaryWeaponMesh;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="MinerZombie|Visual") TObjectPtr<UMaterialInterface> MinerBodyMaterial;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="MinerZombie|Visual") TObjectPtr<UMaterialInterface> MinerHeadMaterial;
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="MinerZombie|Visual") TObjectPtr<UMaterialInterface> MinerHandMaterial;

    /** Editor authoring entry: configures CTF_UseSimpleAsComplex combat hit capsules & ragdoll constraints on SK_MinerZombie_Base. */
    UFUNCTION(BlueprintCallable, Category="MinerZombie|Authoring") static bool PrepareCombatPhysics(USkeletalMesh* InMesh, bool bApply = true);

protected:
    virtual void EnsureAssetsLoaded();
    void EnsureCommonMinerAudioAndAI();
    void EnsureMinerSharedBodyAndBaseClips();
    bool bMinerAssetsLoaded = false;

    virtual void AlignVisual();
    virtual void AttachEquipment();
    virtual void ConfigureEquipmentLights();
    virtual void UpdateEquipmentVisuals(float DeltaSeconds);
    virtual void ReleaseEquipmentOnDeath();
    virtual bool ShouldMoveActorForPreRagdollDeathGrounding() const { return false; }

    virtual float ApplyMeleeDamage(APawn* Victim) override;
    virtual void ProcessAttackContact(float Previous, float Current) override;
    virtual void StartDeathPresentation() override;
    virtual void StartHitPresentation(UAnimSequence* Clip, float Duration) override;
    virtual void SetHitPresentationTime(UAnimSequence* Clip, float Elapsed, float Remaining) override;
    virtual void StartStateAnimation(UAnimSequence* Clip, bool bLoop) override;
    virtual void SetAttackAnimationTime(float Seconds) override;
    virtual void SetWalkAnimationRate(float Rate) override;
    virtual bool ShouldRunLowSpeedChaseGuard() const { return true; }

    UFUNCTION(NetMulticast, Unreliable) void MulticastHelmetDeflect(FVector_NetQuantize Point);
    UFUNCTION() void OnRep_Emerging();
    virtual void ApplyEmergePresentation();
    void SpawnEmergeBlackSmoke();
    void TryMinerMelee();
    bool HasMeleeSight(const AActor* Actor) const;

    UFatZombieAnimInstance* GetBlendedAnimation();
    static UAnimSequence* PickRandomVariant(const TArray<TObjectPtr<UAnimSequence>>& Pool, UAnimSequence* Fallback, TObjectPtr<UAnimSequence>& InOutLast);
    static bool GetMeshRefBoneTransform(const USkeletalMesh* MeshAsset, FName BoneName, FTransform& OutTransform);
    static FVector GetMeshRefForward2D(const USkeletalMesh* MeshAsset);
    void ReleaseMeshPropWithPhysics(UStaticMeshComponent* Prop, FName HandBone, float MassKg);
    void StartDeathRagdoll();
    bool TraceWalkableDeathFloor(const FVector& Origin, float TraceUp, float TraceDown, FHitResult& OutHit) const;
    bool ComputeLowestDeathSurfaceZ(double& OutLowestSurfaceZ) const;
    float UpdatePreRagdollDeathGrounding(float DeltaSeconds, bool bMoveActorOnAuthority = false);
    USoundAttenuation* GetCachedSoundAttenuation(float FalloffDistance);
    double CurrentSyncedServerTime() const;

    UPROPERTY(Replicated) FVector_NetQuantizeNormal ReplicatedDeathPushDir = FVector::ZeroVector;
    UPROPERTY(Replicated) uint8 ReplicatedDeathVariant = 0;
    UPROPERTY(Replicated) uint8 ReplicatedDeathHitZone = 0;
    UPROPERTY(ReplicatedUsing=OnRep_Emerging) bool bEmerging = false;
    UPROPERTY(Replicated) float EmergeDuration = 2.38f;
    UPROPERTY(Replicated) float EmergeStartServerTime = 0.f;
    float EmergeElapsed = 0.f;
    bool bEmergeSmokeSpawned = false;
    float ActiveDeathHandoffTime = -1.f;
    float DeathFallVelocityZ = 0.f;
    int32 ClientFreezeRetryCount = 0;
    bool bClientRagdollBudgetOwned = false;
    FVector IncomingHitDirection = FVector::ZeroVector;
    FName IncomingHitBone = NAME_None;
    FMonsterRagdollHandoff ClientRagdollHandoff;
    FMonsterMuscleDecayState ClientMuscleDecay;
    float PrimaryWeaponForwardTiltDeg = 55.f;
    float BareSkullCapsuleRadius = 28.f;
    float BareSkullCapsuleHalfHeight = 89.f;
    bool bPrimaryWeaponDropped = false;
    bool bMinerMeleeConsumed = false;
    bool bSwingSoundPlayed = false;
    bool bHelmetCapsuleAdapted = false;
    float ActiveAttackTime = 0.f;
    float LowSpeedChaseSeconds = 0.f;
    float VisualLowSpeedChaseSeconds = 0.f;
    bool bChaseVisualIdle = false;
    double HelmetBlockGraceUntil = -1.0;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> LastIdleVariant;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> LastWalkVariant;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> LastAttackVariant;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> LastHitVariant;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> LastStaggerVariant;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> LastDeathVariant;
    UPROPERTY(Transient) TMap<int32, TObjectPtr<USoundAttenuation>> CachedSoundAttenuations;

private:
    void ComputeDeathMomentum(FVector& OutExtraLinear, FVector& OutAngular) const;
    void FreezeDeathRagdoll();
    FTimerHandle DeathRagdollTimer;
};
