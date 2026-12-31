#pragma once
#include "NurseZombie.h"
#include "FatZombiePusPool.h"
#include "FatZombie.generated.h"

/** Meshy infected heavy zombie ("感染者"), using shared melee/BT execution, 3 random heavy walks and pus death pool. */
UCLASS(Blueprintable)
class FPSGAME_API AFatZombie : public ANurseZombie
{
    GENERATED_BODY()
public:
    AFatZombie(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());
    virtual void PostInitializeComponents() override;
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void OnConstruction(const FTransform& Transform) override;
    static void GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals = true);
    virtual float TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="FatZombie|Stats") float MagicAttack = 36.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="FatZombie|Pus") bool bLeaveDeathPus = true;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="FatZombie|Pus") float DeathPusDamageMultiplier = 0.40f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="FatZombie|Pus") FFatZombiePusSettings DeathPus;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="FatZombie|Animation") TObjectPtr<UAnimSequence> DeathClip;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="FatZombie|Animation") TArray<TObjectPtr<UAnimSequence>> WalkVariants;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="FatZombie|Animation") TArray<float> WalkVariantReferenceSpeeds;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="FatZombie|Animation", meta=(ClampMin="1", Units="cm/s")) float AnimationWalkSpeed = 78.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="FatZombie|Animation", meta=(ClampMin="0", ClampMax="0.6", Units="s")) float AnimationBlendSeconds = .24f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="FatZombie|Animation", meta=(ClampMin="2.0", Units="s")) float WalkVariantSwitchMinSeconds = 5.5f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="FatZombie|Animation", meta=(ClampMin="3.0", Units="s")) float WalkVariantSwitchMaxSeconds = 8.5f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="FatZombie|Death") bool bDeathRagdoll = true;
    // Death clips hand off at 60%; retain the serialized delay for the no-clip fallback.
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="FatZombie|Death", meta=(ClampMin="0", Units="s", ToolTip="Fallback delay without a death clip. Death clips hand off to physics at 60%.")) float RagdollDelay = 0.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="FatZombie|Death", meta=(ClampMin="0", ClampMax="300", Units="cm/s")) float RagdollImpulseSpeed = 90.f;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="FatZombie|Death") bool bRagdollActive = false;
    // Editor authoring entry: report stored query/body settings before changing them.
    UFUNCTION(BlueprintCallable, Category="FatZombie|Authoring") static bool PrepareCombatPhysics(USkeletalMesh* InMesh, bool bApply = true);
    // Author only the dedicated duplicate of the accepted idle animation.
    UFUNCTION(BlueprintCallable, Category="FatZombie|Authoring") static bool AuthorStaggerAnimation(UAnimSequence* Clip);
protected:
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    virtual void StartDeathPresentation() override;
    virtual void StartHitPresentation(UAnimSequence* Clip, float Duration) override;
    virtual void SetHitPresentationTime(UAnimSequence* Clip, float Elapsed, float Remaining) override;
    virtual void StartStateAnimation(UAnimSequence* Clip, bool bLoop) override;
    virtual void SetAttackAnimationTime(float Seconds) override;
    virtual void SetWalkAnimationRate(float Rate) override;
private:
    void EnsureAssetsLoaded();
    bool bFatZombieAssetsLoaded = false;
    UPROPERTY(ReplicatedUsing=OnRep_ActiveWalkVariantIndex) uint8 ActiveWalkVariantIndex = 0;
    UFUNCTION() void OnRep_ActiveWalkVariantIndex();
    uint8 PickNextWalkVariantIndex() const;
    UAnimSequence* GetActiveWalkClip() const;
    float GetActiveWalkReferenceSpeed() const;
    void TransitionToActiveWalk(float BlendSeconds, bool bContinueOutgoingLoop);
    float WalkVariantSwitchTimer = 0.f;
    float NextWalkVariantSwitchSeconds = 6.5f;
    float ChaseElapsedSeconds = 0.f;
    float VisualLowSpeedChaseSeconds = 0.f;
    bool bChaseVisualIdle = false;
    class UFatZombieAnimInstance* GetBlendedAnimation();
    void AlignVisual();
    FVector IncomingHitDirection = FVector::ZeroVector;
    void SpawnDeathPus();
    void StartDeathRagdoll();
    void FreezeDeathRagdoll();
    FTimerHandle DeathRagdollTimer;
    FTransform DeathPusAnchor;
};
