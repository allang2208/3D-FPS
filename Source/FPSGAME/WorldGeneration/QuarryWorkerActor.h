#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "QuarryWorkerAnimInstance.h"
#include "QuarryWorkerActor.generated.h"

class UCapsuleComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class USkeletalMesh;
class UStaticMesh;
class UAnimSequence;
class UParticleSystem;
class USoundBase;
class UGroomComponent;
class AQuarryStoneWagon;

UENUM()
enum class EQuarryWorkerRole : uint8
{
    PickaxeMiner = 0,    // Role 0: Mining limestone vein at SM_QRY_MiningRockSeam (SM_RusticPickaxe)
    StoneMason = 1,      // Role 1: Two-handed chiseling at SM_QRY_ChiselStation (SM_QRY_MasonHammer + SM_QRY_MasonChisel)
    HaulerAndDriver = 2, // Role 2: Carrying SM_QRY_CarriedStoneBlock to loading bay & driving 17:00 Stone Wagon
};

UENUM()
enum class EQuarryWorkerTool : uint8
{
    None = 0,
    Pickaxe,
    MasonHammerAndChisel,
    CarriedStoneBlock,
};

/**
 * Replicated friendly Quarry worker NPC active at the restored White Cliffs Quarry Camp (09:00..17:00 shift,
 * plus Role 2 driving the 17:00 Heavy Stone Wagon along QuarrySupplyRoute into the village and resting at the Tavern).
 */
UCLASS()
class FPSGAME_API AQuarryWorker : public AActor
{
    GENERATED_BODY()

public:
    AQuarryWorker();

    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    virtual void OnRep_ReplicatedMovement() override;

    // Server-side initialization & driving controls (called by UQuarryOperationsSubsystem).
    void InitializeRole(EQuarryWorkerRole InRole);
    void SetServerPresentation(EQuarryWorkerAnimState InAnim, EQuarryWorkerTool InTool, float InSpeedCmPerSec,
        bool bInRestingIndoors, const FVector& InImpactPoint, AQuarryStoneWagon* InMountedWagon);
    void SetWorkTempoScale(float InTempo)
    {
        if (HasAuthority()) ReplicatedWorkTempo = FMath::Clamp(InTempo, 0.85f, 1.35f);
    }

    EQuarryWorkerRole GetWorkerRole() const { return static_cast<EQuarryWorkerRole>(WorkerRole); }
    USkeletalMeshComponent* GetBodyMesh() const { return BodyMesh; }

private:
    UPROPERTY(VisibleAnywhere) TObjectPtr<UCapsuleComponent> Capsule;
    UPROPERTY(VisibleAnywhere) TObjectPtr<USkeletalMeshComponent> BodyMesh;
    UPROPERTY(VisibleAnywhere) TObjectPtr<USkeletalMeshComponent> HeadMesh;
    UPROPERTY(VisibleAnywhere) TObjectPtr<USkeletalMeshComponent> WorkwearMesh;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> ToolMesh;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> OffhandToolMesh;
    UPROPERTY(Transient) TArray<TObjectPtr<UGroomComponent>> HeadGrooms;

    UPROPERTY(ReplicatedUsing=OnRep_WorkerRole) uint8 WorkerRole = 0;
    UPROPERTY(ReplicatedUsing=OnRep_WorkState) uint8 ReplicatedAnimState = 0;
    UPROPERTY(ReplicatedUsing=OnRep_WorkState) uint8 ReplicatedTool = 0;
    UPROPERTY(Replicated) float ReplicatedMoveSpeed = 0.f;
    UPROPERTY(Replicated) float ReplicatedWorkTempo = 1.f;
    UPROPERTY(ReplicatedUsing=OnRep_WorkState) bool bRestingIndoors = false;
    UPROPERTY(Replicated) FVector_NetQuantize10 ImpactPoint = FVector::ZeroVector;
    UPROPERTY(ReplicatedUsing=OnRep_WorkState) TWeakObjectPtr<AQuarryStoneWagon> MountedWagon;

    UFUNCTION() void OnRep_WorkerRole();
    UFUNCTION() void OnRep_WorkState();

    UPROPERTY(Transient) TObjectPtr<UStaticMesh> PickaxeMeshAsset;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> HammerMeshAsset;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> ChiselMeshAsset;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> StoneBlockMeshAsset;
    UPROPERTY(Transient) TObjectPtr<UParticleSystem> StoneChipVfx;
    UPROPERTY(Transient) TObjectPtr<USoundBase> PickaxeHitSfx;

    bool bAppearanceApplied = false;
    uint8 AppliedRole = 255;
    float PrevActionPhase = 0.f;
    float ActionRateScale = 1.f;
    bool bWorkerRTVisible = true;
    double NextWorkerRTCheckAt = -1.;
    void UpdateRayTracingVisibility(bool bForce = false);

    // Smooth remote-client walking interpolation + tick ordering behind mounted wagon (0.0mm rein/seat lag).
    TWeakObjectPtr<AQuarryStoneWagon> TickPrereqWagon;
    FVector ClientRepTargetLoc = FVector::ZeroVector;
    FRotator ClientRepTargetRot = FRotator::ZeroRotator;
    bool bHasClientRepTarget = false;
    bool bWasMountedOnClient = false;

    void ApplyAppearanceAndAnims();
    void ApplyToolAndVisibility();
    void UpdateMountedSeatTransform();
    void UpdateDynamicToolTransform();
    void TickWorkImpactFeedback();
};
