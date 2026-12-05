#pragma once

#include "GameFramework/Actor.h"
#include "Engine/EngineBaseTypes.h"
#include "TailorClerkAnimInstance.h"
#include "../Characters/FPSOutfitStairVisibility.h"
#include "VillageTailorClerk.generated.h"

class APlayerController;
class AVillageTailorClerk;
class UAnimSequence;
class UCapsuleComponent;
class UMaterialInstanceDynamic;
class USkeletalMeshComponent;

/** Post-cloth writeback tick in TG_LastDemotable so M_TC_DarkTights reads same-frame Chaos Cloth envelope. */
struct FTailorClerkHemTickFunction : public FTickFunction
{
    AVillageTailorClerk* Target = nullptr;

    virtual void ExecuteTick(
        float DeltaTime,
        ELevelTick TickType,
        ENamedThreads::Type CurrentThread,
        const FGraphEventRef& MyCompletionGraphEvent) override;
    virtual FString DiagnosticMessage() override { return TEXT("AVillageTailorClerk::HemTick"); }
    virtual FName DiagnosticContext(bool bDetailed) override { return FName(TEXT("TailorClerkHemTick")); }
};

/** One straight, clearance-tested indoor leg inside Village_08_TailorShop (zero-origin net frame). */
USTRUCT()
struct FTailorClerkRoamLeg
{
    GENERATED_BODY()

    UPROPERTY() FVector_NetQuantize10 Start = FVector::ZeroVector;
    UPROPERTY() FVector_NetQuantize10 End = FVector::ZeroVector;
    UPROPERTY() float StartYaw = 0.f;
    UPROPERTY() float EndYaw = 0.f;
    UPROPERTY() uint8 RestPose = 0;
    UPROPERTY() double ServerTime = 0.;
};

/** Seo-yeon (韩素妍), proprietor & master seamstress of the repaired Village Tailor Shop (08_TailorShop).
 *  Patrols 1F fabric bolts, garment rack, pattern drafting board, tailoring bench & showcase counter,
 *  pauses smoothly to greet and trade with players, manages 18-22 m Chaos Cloth LOD0 hysteresis,
 *  and drives same-frame TG_LastDemotable skirt hem-envelope conforming on inner stockings.
 */
UCLASS()
class FPSGAME_API AVillageTailorClerk : public AActor
{
    GENERATED_BODY()

public:
    AVillageTailorClerk();

    static FTransform GetStandingTransform(const AActor& TailorShopSite);

    void SetLocalConversation(APlayerController* Player);
    void SetConversationParticipant(APlayerController* Player, bool bTalking);

    virtual void Tick(float DeltaSeconds) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

#if WITH_EDITOR
    /** Editor/commandlet D3D12 visual QA helper: evaluates single-node animation pose, steps Chaos Cloth, and syncs HemEnvelope. */
    UFUNCTION(BlueprintCallable, Category="TailorClerk|Preview")
    static bool EvaluatePreviewAnimationAndCloth(USkeletalMeshComponent* MeshComp, UAnimSequence* Sequence, float TimeSec, float PlayRate = 0.f, int32 SimSteps = 12);
#endif

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
    friend struct FTailorClerkHemTickFunction;

    UPROPERTY(VisibleAnywhere) TObjectPtr<USkeletalMeshComponent> Body;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UCapsuleComponent> Capsule;

    UPROPERTY(Transient) TObjectPtr<UAnimSequence> IdlePoiseClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> IdleInspectClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> IdleWelcomeClip;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> WalkClip;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> TightsHemMID;

    UPROPERTY(ReplicatedUsing=OnRep_RoamLeg) FTailorClerkRoamLeg RoamLeg;

    TWeakObjectPtr<APlayerController> LocalTalker;
    TSet<TWeakObjectPtr<APlayerController>> Talkers;
    FTimerHandle NextStopTimer;
    FTimerHandle ClothCheckTimer;
    FTransform ShopFrame;

    FFPSRobeHemEnvelope HemEnvelope;
    TArray<int32> TightsHemPointIndices;
    int32 TightsHemStrengthIndex = INDEX_NONE;
    int32 TightsHemShapeIndex = INDEX_NONE;
    float TightsHemLastStrength = -1.f;
    FTailorClerkHemTickFunction HemTick;
    bool bHemTickRegistered = false;

    int32 PreviousStop = INDEX_NONE;
    int32 TargetStop = INDEX_NONE;
    bool bHaveRoamLeg = false;
    bool bArrivalGestureQueuedForLeg = false;
    uint32 LocalArrivalGestureSerial = 0;
    bool bWantClothSim = false;
    bool bClothSimActive = false;
    float ClothBlendCurrent = 0.f;

    void ApplyAppearance();
    void InitializeHemConform();
    void TeardownHemConform();
    void UpdateHemConform(float DeltaSeconds);
    void UpdateAnimation(float DeltaSeconds, float MovedDistCm, float SpeedCmPerSec, float RemainingDistCm,
        float SignedTurnSpeedDegPerSec, bool bPivotActive, float PivotAngleDeg, float PivotAlpha, float PivotBodyTravelDeg);
    void UpdateClothHysteresis();
    void ChooseNextStop();
    void WaitAtStop(float Delay);
    void PublishLeg(const FVector& Target, float TargetYaw, ETailorClerkAnimState RestPose);
    bool CanWalkBetween(const FVector& From, const FVector& To) const;
    double ServerNow() const;

    UFUNCTION() void OnRep_RoamLeg();
};
