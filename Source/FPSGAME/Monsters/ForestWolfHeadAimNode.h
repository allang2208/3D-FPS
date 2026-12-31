#pragma once

#include "CoreMinimal.h"
#include "BoneControllers/AnimNode_SkeletalControlBase.h"

class AForestWolfMonster;
class UQuadrupedTemplateAnimInstance;
class USkeletalMesh;

/**
 * Closed-loop vestibulo-collic camera-aim node for AForestWolfMonster across ALL locked-target states.
 *
 * Whenever the wolf has locked onto a living target (Chase/Run/Trot/Walk, Idle/Stalk/TurnInPlace,
 * Recovery, Howl, Hit flinch, and all 5 combat attacks: QuickBite, DoubleSnapBite, Claw, DashCarveBite,
 * Pounce), this presentation-only node continuously tracks the target's real camera/eye position
 * (standing, crouching, on stairs/slopes, or banking around corners) and applies ONLY the bounded
 * residual cervical correction across neck_01 (30%), neck_02 (32%), and head (38%) — leaving chest
 * and all 4 legs untouched so ground-locked paws keep 0.00 cm slip!
 *
 * Out of combat (no locked target, Returning, Flee, StunLoop, or Dead/Ragdoll), weight smoothly
 * returns to 0 so natural idle sniffing, patrolling, stunned sway, and Powered Ragdoll V3 stay intact.
 *
 * Multiplayer & Dedicated Server safe:
 *   - Dedicated server skips completely (0.00 ms).
 *   - Host & remote clients aim toward AForestWolfMonster::GetAimTargetForPresentation() (replicated).
 *   - Toggleable via CVar fps.ForestWolf.AttackCameraAim (default 1).
 */
struct FForestWolfHeadAimNode : FAnimNode_SkeletalControlBase
{
    FForestWolfHeadAimNode();

    void Prepare(const AForestWolfMonster* Wolf, const UQuadrupedTemplateAnimInstance* Anim, float DeltaSeconds);

protected:
    virtual void InitializeBoneReferences(const FBoneContainer& Bones) override;
    virtual bool IsValidToEvaluate(const USkeleton* Skeleton, const FBoneContainer& Bones) override;
    virtual void EvaluateSkeletalControl_AnyThread(FComponentSpacePoseContext& Output, TArray<FBoneTransform>& OutBoneTransforms) override;

private:
    void CacheReference(USkeletalMesh* Asset);

    FBoneReference Neck01Bone;
    FBoneReference Neck02Bone;
    FBoneReference HeadBone;

    TWeakObjectPtr<USkeletalMesh> CachedMesh;
    FVector ForwardCS = FVector(0.f, 1.f, 0.f);
    FVector SnoutDirInHeadLocal = FVector::ForwardVector;

    // Per-frame prepared targets (written on Game thread in Prepare, consumed on Anim thread)
    FVector TargetCameraCS = FVector::ZeroVector;
    float TargetYawWeight = 0.f;
    float TargetPitchWeight = 0.f;
    float MaxPitchUpDeg = 46.f;
    float MaxPitchDownDeg = 26.f;
    float MaxYawDeg = 56.f;
    float PendingDt = 0.f;
    double LastPrepareWorldTime = -1.0;

    // Smoothed camera aim direction & envelope (updated on Anim thread with PendingDt)
    FVector SmoothedTargetDirCS = FVector(0.f, 1.f, 0.f);
    bool bHasSmoothedTargetDir = false;
    float SmoothedYawWeight = 0.f;
    float SmoothedPitchWeight = 0.f;
    float SmoothedAppliedPitchDeg = 0.f;
    float SmoothedAppliedYawDeg = 0.f;

    bool bReady = false;
    bool bHasTarget = false;
};
