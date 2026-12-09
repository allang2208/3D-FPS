#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "HunterLodgeAnimInstance.h"
#include "../WorldGeneration/WagonTransferMotion.h"
#include "HunterLodgeNpc.generated.h"

class UCapsuleComponent;
class USceneComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class UBowFlexMeshComponent;
class UGroomComponent;
class UMaterialInstanceDynamic;
class UAnimSequence;
class USoundBase;
class ALumberMillTimberWagon;
class APlayerController;
class ATemperateHillsWorld;
struct FStreamableHandle;

UENUM()
enum class EHunterPreySpecies : uint8
{
    DeerDoe = 0,
    DeerStag = 1,
    Fox = 2,
};

UENUM()
enum class EHunterPreyStage : uint8
{
    Hidden = 0,
    FadingIn,
    AliveTarget,
    Dying,
    DownedCorpse,
    FadingOut,
};

USTRUCT()
struct FHunterPreyNetState
{
    GENERATED_BODY()

    UPROPERTY() uint8 Species = 0;
    UPROPERTY() uint8 Stage = 0;
    UPROPERTY() FVector_NetQuantize10 WorldPos = FVector::ZeroVector;
    UPROPERTY() float YawDeg = 0.f;
    UPROPERTY() float StageStartServerTime = -1.f;
    UPROPERTY() FVector_NetQuantize10 ShotOrigin = FVector::ZeroVector;
    UPROPERTY() float ArrowLaunchServerTime = -1.f;
};

/**
 * Replicated friendly Hilltop Hunting Lodge Hunter NPC:
 *  - Strong male body (SK_Smith_Body + SK_MasterArtisan_Workwear) paired with customizable MetaHuman head
 *    (SKM_Jason_head_Customizable) & HairStrands Groom strictly driven via FPSWorkerHeadAppearance
 *    (0.000 mm hair tracking, MFC_WorkerCollarTuck=1.0, zero detachment).
 *  - Daytime woodland hunting choreography with official Hunter's Longbow (SK_Bow_Flex_Original +
 *    dynamic M_BowString + SM_Bow_WoodArrow) and dither fade-in/hit/death/fade-out prey (Deer/Stag/Fox).
 *  - Evening commute down the 90.49 m HunterLodgeSupplyRoute to Lumber Mill, riding the newly designed
 *    Rear Tailboard Passenger Bench (Slot 1, Y=+28, Yaw=180) of ALumberMillTimberWagon with exact
 *    A_Hunter_BoardRear / A_Hunter_SitRearBench / A_Hunter_AlightRear kinematics, visiting the Village
 *    Tavern overnight on an unoccupied stool, and returning next morning.
 *  - Player-proximity animation & render culling (CVar fps.Hills.HunterRenderDistCm, default 50 m on foot /
 *    95 m riding wagon): pauses animations & hides all meshes/grooms/bow/prey when no player is nearby
 *    while authority AI keeps advancing exact schedule logic at <0.01 ms.
 */
UCLASS()
class FPSGAME_API AHunterLodgeNpc : public AActor
{
    GENERATED_BODY()

public:
    AHunterLodgeNpc();

    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    virtual void OnRep_ReplicatedMovement() override;

    void SetServerPresentation(
        EHunterNpcAnimState InAnim,
        float InSpeedCmPerSec,
        ALumberMillTimberWagon* InMountedWagon,
        EWagonTransferMode InTransferMode = EWagonTransferMode::Seated,
        float InTransferStartServerTime = -1.f,
        float InActionStartServerTime = -1.f,
        bool bInNarrowPassage = false);

    void SetServerPreyState(const FHunterPreyNetState& InPreyState);
    void SetLocalConversation(APlayerController* Viewer);
    void NotifyMovedForHeadGrooms();

    bool IsRidingWagon() const { return MountedWagon.IsValid(); }
    bool IsProximityRenderActive() const { return bProximityRenderActive; }
    USkeletalMeshComponent* GetBodyMesh() const { return BodyMesh; }
    USkeletalMeshComponent* GetHeadMesh() const { return HeadMesh; }
    const TArray<TObjectPtr<UGroomComponent>>& GetHeadGrooms() const { return HeadGrooms; }

    // Headless D3D12 / automated QA verification helpers (Editor-world safe, zero side effects on gameplay).
    UFUNCTION(BlueprintCallable, Category="HunterLodgeQA")
    void ConfigureForHeadlessQA(
        int32 AnimStateIdx,
        float ExplicitTimeSec,
        ALumberMillTimberWagon* Wagon,
        int32 TransferModeIdx,
        float TransferElapsedSec,
        double GroundZWorld,
        int32 PreySpeciesIdx,
        int32 PreyStageIdx,
        FVector PreyPos,
        float PreyYawDeg,
        float PreyFadeAlphaOverride,
        FVector ArrowTailWorld,
        FVector ArrowTipWorld,
        bool bShowFlyingArrow);

    UFUNCTION(BlueprintCallable, Category="HunterLodgeQA")
    FVector GetBoneWorldLocationQA(FName BoneName) const;

    UFUNCTION(BlueprintCallable, Category="HunterLodgeQA")
    FVector GetHeadMeshBoneWorldLocationQA(FName BoneName) const;

    UFUNCTION(BlueprintCallable, Category="HunterLodgeQA")
    int32 GetActiveGroomCountQA() const;

    UFUNCTION(BlueprintCallable, Category="HunterLodgeQA")
    FVector GetPrimaryGroomWorldLocationQA() const;

    UFUNCTION(BlueprintCallable, Category="HunterLodgeQA")
    bool IsBodyAnimPausedQA() const;

    UFUNCTION(BlueprintCallable, Category="HunterLodgeQA")
    bool IsProximityRenderActiveQA() const { return bProximityRenderActive; }

    UFUNCTION(BlueprintCallable, Category="HunterLodgeQA")
    void EvaluateProximityAtDistanceQA(float SimulatedDistCm);

    static constexpr float BodyDropZCm = 85.2f;
    static constexpr float CapsuleHalfHeightCm = 88.f;
    static constexpr float CapsuleRadiusCm = 26.f;

private:
    UPROPERTY(VisibleAnywhere) TObjectPtr<UCapsuleComponent> Capsule;
    UPROPERTY(VisibleAnywhere) TObjectPtr<USkeletalMeshComponent> BodyMesh;
    UPROPERTY(VisibleAnywhere) TObjectPtr<USkeletalMeshComponent> HeadMesh;
    UPROPERTY(VisibleAnywhere) TObjectPtr<USkeletalMeshComponent> WorkwearMesh;
    UPROPERTY(Transient) TArray<TObjectPtr<UGroomComponent>> HeadGrooms;

    // Official Hunter's Longbow (bow_dark) assembly: SK_Bow_Flex_Original + grip + sight + 2-rod dynamic string + arrows.
    UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> BowRoot;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UBowFlexMeshComponent> BowMesh;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> BowGripMesh;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> BowRestMesh;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> BowSightMesh;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> BowStringUpper;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> BowStringLower;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> NockedArrowMesh;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> FlyingArrowMesh;

    // Independent world-space hunting prey mesh (zero extra actor churn; hidden/paused when far or idle).
    UPROPERTY(VisibleAnywhere) TObjectPtr<USkeletalMeshComponent> PreyMesh;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> PreyFadeMID;
    uint8 AppliedPreySpecies = 255;
    uint8 AppliedPreyAnimStage = 255;
    float LastPlayedArrowLaunchTime = -1.f;
    float LastPlayedDrawStartTime = -1.f;
    float LastPlayedDeathStartTime = -1.f;

    UPROPERTY(Transient) TObjectPtr<USoundBase> BowDrawSfx;
    UPROPERTY(Transient) TObjectPtr<USoundBase> BowReleaseSfx;
    UPROPERTY(Transient) TObjectPtr<USoundBase> PreyDeathSfx[3];

    UPROPERTY(ReplicatedUsing=OnRep_WorkState) uint8 ReplicatedAnimState = 0;
    UPROPERTY(Replicated) float ReplicatedMoveSpeed = 0.f;
    UPROPERTY(ReplicatedUsing=OnRep_WorkState) TWeakObjectPtr<ALumberMillTimberWagon> MountedWagon;
    UPROPERTY(ReplicatedUsing=OnRep_WorkState) uint8 ReplicatedTransferMode = 0;
    UPROPERTY(Replicated) float ReplicatedTransferStartTime = -1.f;
    UPROPERTY(Replicated) float ReplicatedActionStartTime = -1.f;
    UPROPERTY(ReplicatedUsing=OnRep_WorkState) uint8 ReplicatedNarrowPassage = 0;
    UPROPERTY(ReplicatedUsing=OnRep_PreyState) FHunterPreyNetState ReplicatedPrey;

    UFUNCTION() void OnRep_WorkState();
    UFUNCTION() void OnRep_PreyState();

    TWeakObjectPtr<ALumberMillTimberWagon> TickPrereqWagon;
    TWeakObjectPtr<ATemperateHillsWorld> CachedHills;
    TWeakObjectPtr<APlayerController> LocalConversationViewer;
    TSharedPtr<FStreamableHandle> VisualLoadHandle;
    FDelegateHandle BodyPoseFinalizedHandle;

    float ActiveExplicitTimeSec = -1.f;
    FVector ClientRepTargetLoc = FVector::ZeroVector;
    FRotator ClientRepTargetRot = FRotator::ZeroRotator;
    bool bHasClientRepTarget = false;
    bool bWasMountedOnClient = false;
    bool bAppearanceApplied = false;
    bool bProximityRenderActive = false;
    bool bProximityInitialized = false;
    double NextProximityCheckAt = -1.0;
    double LastVisualNeededAt = -100.0;

    EHunterNpcAnimState ResolveEffectiveAnimState() const;
    float ComputeEffectiveExplicitTime(EHunterNpcAnimState EffState) const;
    double SampleGroundZAt(const FVector& WorldXY, double FallbackZ) const;
    double GetServerNowSeconds() const;
    void EnsureVisualPreload();
    void ApplyAppearanceAndAnims();
    void ReleaseAppearanceAndAnims();
    void UpdateCapsuleCollision();
    void UpdateMountedSeatTransform();
    void UpdateProximityPresentation(bool bForce = false);
    void OnBodyPoseFinalized();
    void UpdateBowAndStringTransform();
    void UpdatePreyAndArrowPresentation();
    void ApplyPreySpeciesMeshAndMat(EHunterPreySpecies Species);
    void SetRodBetween(UStaticMeshComponent* Rod, const FVector& A, const FVector& B, float RadiusCm) const;
};
