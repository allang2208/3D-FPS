#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/BoneReference.h"
#include "AnimNodes/AnimNode_SequenceEvaluator.h"
#include "VillageElfMage.h"
#include "VillageElfMageAnimInstance.generated.h"

class UAnimSequence;

/**
 * Dedicated C++ animation state machine for AVillageElfMage (SK_ElfMage_Skeleton / Kaitlin-compatible 342-bone rig).
 * Mirrors UFPSPlayerBodyAnimInstance's native right-arm staff carry & casting architecture:
 *   - Smooth 0.20 s full-body base cross-fade (Idle / stride-locked Walk / Jog)
 *   - AnchorStaffArm right-arm layering (clavicle_r..hand_r) so the 180 cm Fire Staff stays poised
 *     upright during movement & balcony patrol (zero skirt/balustrade clipping!)
 *   - Synchronized Player Staff.NativeArm.CastGather / CastRelease + dedicated Heavy Sky-Call casts
 *   - Living Dragon Breath extended channel hold with subtle arcane oscillation
 *   - Exact Player StaffGripPose + FPSBodyStaffGrip::Transfer right-hand finger grasp (zero flat mannequin hand!)
 *   - Live balcony downward AimPitch tracking on upper spine, head, and staff shoulder + free left-hand arcane focus
 */
struct FElfMageAnimProxy : public FAnimInstanceProxy
{
    FElfMageAnimProxy() = default;
    explicit FElfMageAnimProxy(UAnimInstance* InInstance) : FAnimInstanceProxy(InInstance) {}

    // Base full-body locomotion evaluators (smoothly cross-faded)
    FAnimNode_SequenceEvaluator_Standalone BaseCur;
    FAnimNode_SequenceEvaluator_Standalone BasePrev;

    // Right-arm staff carry / cast evaluators (smoothly cross-faded + anchored via AnchorStaffArm)
    FAnimNode_SequenceEvaluator_Standalone StaffCur;
    FAnimNode_SequenceEvaluator_Standalone StaffPrev;

    // Cached bone references & masks
    FBoneReference Pelvis, Spine01, Spine03, Spine05, Neck01, Head;
    FBoneReference HandR, HandL, ClavicleR, UpperArmR, LowerArmR;
    TArray<uint8> StaffMotionBones;
    TArray<FCompactPoseBoneIndex> RightFingerCompact;
    TArray<int32> RightFingerMeshIndices;

    // Live inputs mirrored from UVillageElfMageAnimInstance in PreUpdate
    EElfMageDefenseState DefenseState = EElfMageDefenseState::AtDesk;
    bool bStaffActive = false;
    float MoveSpeedCM = 0.f;
    float AimPitchDeg = 0.f;
    float StateElapsed = 0.f;
    float StateDuration = 0.5f;
    float DeskIdlePhase = 0.f;

    // Smoothed blend weights & clocks
    UAnimSequence* LastBaseClip = nullptr;
    UAnimSequence* PrevBaseClip = nullptr;
    float BaseBlendAlpha = 1.f;
    float BaseCurTime = 0.f;
    float BasePrevTime = 0.f;

    UAnimSequence* LastStaffClip = nullptr;
    UAnimSequence* PrevStaffClip = nullptr;
    float StaffSwapAlpha = 1.f;
    float StaffCurTime = 0.f;
    float StaffPrevTime = 0.f;
    float StaffLayerWeight = 0.f;
    float CarryClock = 0.f;

    float SmoothedAimPitch = 0.f;
    float GatherCoilWeight = 0.f;
    float ReleaseCommitWeight = 0.f;
    float ChannelWeight = 0.f;
    float LeftArcaneWeight = 0.f;
    float ChannelClock = 0.f;

    // Right-hand staff finger grasp in local bone space (mesh bone index -> local FTransform)
    TArray<FTransform> StaffFingerLocals;
    bool bHasStaffFingers = false;

    virtual void Initialize(UAnimInstance* InAnimInstance) override;
    virtual void CacheBones() override;
    virtual void PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds) override;
    virtual void Update(float DeltaSeconds) override;
    virtual bool Evaluate(FPoseContext& Output) override;

private:
    static float Ease5(float T);
    static void SolveTwoBoneIK(FCSPose<FCompactPose>& Pose, const FBoneReference& End, const FTransform& Target, const FVector& Pole, float Weight);
    void AnchorStaffArm(FPoseContext& Authored, FCSPose<FCompactPose>& BaseCS) const;
};

UCLASS()
class FPSGAME_API UVillageElfMageAnimInstance : public UAnimInstance
{
    GENERATED_BODY()

public:
    UVillageElfMageAnimInstance() : Proxy(this) {}
    UFUNCTION(BlueprintCallable, Category="ElfMage")
    void SetClips(
        UAnimSequence* InIdle,
        UAnimSequence* InWalk,
        UAnimSequence* InJog,
        UAnimSequence* InStaffCarry,
        UAnimSequence* InCastGatherFast,
        UAnimSequence* InCastReleaseFast,
        UAnimSequence* InCastGatherHeavy,
        UAnimSequence* InCastReleaseHeavy);

    void SetStaffFingerPose(const TArray<FTransform>& InMeshLocalFingers);

    UFUNCTION(BlueprintCallable, Category="ElfMage")
    void InitializeDefaultStaffFingers();

    UFUNCTION(BlueprintCallable, Category="ElfMage")
    void TickPreviewPose(float DeltaSeconds = 0.016f);

    UFUNCTION(BlueprintCallable, Category="ElfMage")
    void SetDefenseMotion(
        EElfMageDefenseState InState,
        bool bInStaffActive,
        float InMoveSpeedCM,
        float InAimPitchDeg,
        float InStateElapsed,
        float InStateDuration,
        float InDeskIdlePhase,
        bool bSnapImmediate = false);

    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipIdle;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipWalk;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipJog;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipStaffCarry;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipCastGatherFast;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipCastReleaseFast;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipCastGatherHeavy;
    UPROPERTY(Transient) TObjectPtr<UAnimSequence> ClipCastReleaseHeavy;

    EElfMageDefenseState DesiredState = EElfMageDefenseState::AtDesk;
    bool bDesiredStaffActive = false;
    float DesiredMoveSpeedCM = 0.f;
    float DesiredAimPitchDeg = 0.f;
    float DesiredStateElapsed = 0.f;
    float DesiredStateDuration = 0.5f;
    float DesiredDeskIdlePhase = 0.f;
    bool bPendingSnapImmediate = false;

    TArray<FTransform> PendingStaffFingerLocals;
    bool bPendingStaffFingersDirty = false;

protected:
    virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override { return &Proxy; }
    virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override {}

private:
    FElfMageAnimProxy Proxy;
};
