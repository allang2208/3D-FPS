#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "QuarryWorkerAnimInstance.h"
#include "WagonTransferMotion.h"
#include "IronMineWorkerActor.generated.h"

class UCapsuleComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class USkeletalMesh;
class UStaticMesh;
class UAnimSequence;
class UMaterialInterface;
class UParticleSystem;
class USoundBase;
class UGroomComponent;
class AIronMineOreWagon;
class ATemperateHillsWorld;
struct FStreamableHandle;

UENUM()
enum class EIronMineWorkerRole : uint8
{
    PitMiner = 0,           // Role 0: Open-cut pit iron-vein pickaxe miner (SM_RusticPickaxe)
    CrusherSmelter = 1,     // Role 1: Crusher/Furnace ore-breaker & ingot dresser (SM_QRY_MasonHammer + Chisel)
    OreHaulerAndDriver = 2, // Role 2: Carries dark iron-ore block to wagon bay & drives daily <17:00 Ore Wagon
};

UENUM()
enum class EIronMineWorkerTool : uint8
{
    None = 0,
    Pickaxe,
    HammerAndChisel,
    CarriedIronOre,
};

/**
 * Replicated friendly Iron Mine worker NPC active at the restored Redridge Iron Mine (09:00..18:15 shift,
 * plus Role 2 driving the daily Iron Ore Supply Wagon along IronMineSupplyRoute into the village before 17:00
 * and resting inside the Village Tavern overnight).
 * Reuses audited Quarry worker animations (UQuarryWorkerAnimInstance) with iron-mine tempo, tool & metallic SFX tuning.
 */
UCLASS()
class FPSGAME_API AIronMineWorker : public AActor
{
    GENERATED_BODY()

public:
    AIronMineWorker();

    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    virtual void OnRep_ReplicatedMovement() override;

    void InitializeRole(EIronMineWorkerRole InRole);
    void SetServerPresentation(EQuarryWorkerAnimState InAnim, EIronMineWorkerTool InTool, float InSpeedCmPerSec,
        bool bInRestingIndoors, const FVector& InImpactPoint, AIronMineOreWagon* InMountedWagon,
        EWagonTransferMode InTransferMode = EWagonTransferMode::Seated, float InTransferStartServerTime = -1.f);
    void SetWorkTempoScale(float InTempo)
    {
        if (HasAuthority()) ReplicatedWorkTempo = FMath::Clamp(InTempo, 0.85f, 1.35f);
    }

    EIronMineWorkerRole GetWorkerRole() const { return static_cast<EIronMineWorkerRole>(WorkerRole); }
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
    UPROPERTY(ReplicatedUsing=OnRep_WorkState) TWeakObjectPtr<AIronMineOreWagon> MountedWagon;
    UPROPERTY(ReplicatedUsing=OnRep_WorkState) uint8 ReplicatedTransferMode = 0;
    UPROPERTY(Replicated) float ReplicatedTransferStartTime = -1.f;

    UFUNCTION() void OnRep_WorkerRole();
    UFUNCTION() void OnRep_WorkState();

    UPROPERTY(Transient) TObjectPtr<UStaticMesh> PickaxeMeshAsset;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> HammerMeshAsset;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> ChiselMeshAsset;
    UPROPERTY(Transient) TObjectPtr<UStaticMesh> CarriedOreMeshAsset;
    UPROPERTY(Transient) TObjectPtr<UMaterialInterface> IronOreMatAsset;
    UPROPERTY(Transient) TObjectPtr<UParticleSystem> OreChipVfx;
    UPROPERTY(Transient) TObjectPtr<USoundBase> PickaxeHitSfx;

    bool bAppearanceApplied = false;
    uint8 AppliedRole = 255;
    uint8 PreloadedRole = 255;
    TSharedPtr<FStreamableHandle> VisualLoadHandle;
    double LastVisualNeededAt = -100.;
    float PrevActionPhase = 0.f;
    float ActionRateScale = 1.f;
    bool bWorkerRTVisible = true;
    double NextWorkerRTCheckAt = -1.;
    void UpdateRayTracingVisibility(bool bForce = false);

    TWeakObjectPtr<AIronMineOreWagon> TickPrereqWagon;
    TWeakObjectPtr<ATemperateHillsWorld> CachedHills;
    float ActiveTransferElapsedSec = -1.f;
    FDelegateHandle BodyPoseFinalizedHandle;
    FVector ClientRepTargetLoc = FVector::ZeroVector;
    FRotator ClientRepTargetRot = FRotator::ZeroRotator;
    bool bHasClientRepTarget = false;
    bool bWasMountedOnClient = false;

    void EnsureVisualPreload();
    void ApplyAppearanceAndAnims();
    void ReleaseAppearanceAndAnims();
    void ApplyToolAndVisibility();
    void UpdateMountedSeatTransform();
    void OnBodyPoseFinalized();
    void UpdateDynamicToolTransform();
    void TickWorkImpactFeedback();
};
