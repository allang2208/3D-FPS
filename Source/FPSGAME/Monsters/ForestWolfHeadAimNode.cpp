#include "ForestWolfHeadAimNode.h"

#include "ForestWolfMonster.h"
#include "FPSCombatHealthComponent.h"
#include "MonsterCombatComponent.h"
#include "QuadrupedAnimationTemplate.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"

namespace
{
TAutoConsoleVariable<int32> CVarForestWolfAttackCameraAim(
    TEXT("fps.ForestWolf.AttackCameraAim"), 1,
    TEXT("Enable runtime continuous neck/head aim toward the locked target's camera lens across all ForestWolf combat/pursuit states (1=On, 0=Off)."),
    ECVF_Default);

// Measured bind-pose snout elevation on SK_ForestWolf (-15.7 deg from horizontal forward).
constexpr float ForestWolfRestSnoutElevDeg = -15.7f;

bool IsForestWolfAttackAction(FName Action)
{
    return Action == TEXT("AttackQuickBite")
        || Action == TEXT("AttackBite")
        || Action == TEXT("AttackClaw")
        || Action == TEXT("AttackRunBite")
        || Action == TEXT("AttackPounce");
}

bool IsForestWolfHitAction(FName Action)
{
    return Action == TEXT("HitFront")
        || Action == TEXT("HitLeft")
        || Action == TEXT("HitRight");
}

bool IsDedicatedServerWolf(const AActor* Actor)
{
    if (IsRunningDedicatedServer()) return true;
    if (!Actor) return false;
    if (Actor->GetNetMode() == NM_DedicatedServer) return true;
    if (const UWorld* W = Actor->GetWorld())
    {
        if (const UGameInstance* GI = W->GetGameInstance())
        {
            return GI->IsDedicatedServerInstance();
        }
    }
    return false;
}

const APawn* FindFallbackCombatPlayer(const AForestWolfMonster* Wolf)
{
    const UWorld* World = Wolf ? Wolf->GetWorld() : nullptr;
    if (!World) return nullptr;

    const FVector Origin = Wolf->GetActorLocation();
    const FVector Forward = Wolf->GetActorForwardVector().GetSafeNormal2D();
    const APawn* Best = nullptr;
    float BestDistSq = FMath::Square(2400.f);

    for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
    {
        const APlayerController* PC = It->Get();
        const APawn* Pawn = PC ? PC->GetPawn() : nullptr;
        if (!IsValid(Pawn)) continue;
        if (const auto* Vitals = Pawn->FindComponentByClass<UFPSCombatHealthComponent>(); Vitals && Vitals->IsDead())
        {
            continue;
        }
        const FVector ToPawn = Pawn->GetActorLocation() - Origin;
        const float DistSq = float(ToPawn.SizeSquared2D());
        if (DistSq >= BestDistSq || DistSq < 16.f) continue;
        const FVector Dir2D = ToPawn.GetSafeNormal2D();
        if (FVector::DotProduct(Forward, Dir2D) < 0.15f) continue;
        BestDistSq = DistSq;
        Best = Pawn;
    }
    return Best;
}

FVector ResolveTargetCameraWorld(const APawn* TargetPawn)
{
    if (!IsValid(TargetPawn)) return FVector::ZeroVector;
    // If targeting the local 1P player, lock directly onto their live camera lens!
    if (TargetPawn->IsLocallyControlled())
    {
        if (const APlayerController* PC = Cast<APlayerController>(TargetPawn->GetController()))
        {
            if (PC->PlayerCameraManager)
            {
                // Slight -6 cm vertical bias frames open jaws & gaze dead-center on the 1P lens at both melee and sprint ranges.
                return PC->PlayerCameraManager->GetCameraLocation() - FVector(0.f, 0.f, 6.f);
            }
        }
    }
    return TargetPawn->GetPawnViewLocation() - FVector(0.f, 0.f, 6.f);
}
} // namespace

FForestWolfHeadAimNode::FForestWolfHeadAimNode()
{
    Alpha = 0.f;
    Neck01Bone.BoneName = TEXT("neck_01");
    Neck02Bone.BoneName = TEXT("neck_02");
    HeadBone.BoneName   = TEXT("head");
}

void FForestWolfHeadAimNode::InitializeBoneReferences(const FBoneContainer& Bones)
{
    Neck01Bone.Initialize(Bones);
    Neck02Bone.Initialize(Bones);
    HeadBone.Initialize(Bones);
}

bool FForestWolfHeadAimNode::IsValidToEvaluate(const USkeleton*, const FBoneContainer& Bones)
{
    return bReady
        && (TargetYawWeight > KINDA_SMALL_NUMBER
            || TargetPitchWeight > KINDA_SMALL_NUMBER
            || SmoothedYawWeight > 0.005f
            || SmoothedPitchWeight > 0.005f)
        && Neck01Bone.IsValidToEvaluate(Bones)
        && Neck02Bone.IsValidToEvaluate(Bones)
        && HeadBone.IsValidToEvaluate(Bones);
}

void FForestWolfHeadAimNode::CacheReference(USkeletalMesh* Asset)
{
    if (CachedMesh.Get() == Asset) return;
    CachedMesh = Asset;
    bReady = false;
    bHasSmoothedTargetDir = false;
    if (!Asset) return;

    const FReferenceSkeleton& Ref = Asset->GetRefSkeleton();
    const int32 PelvisIdx = Ref.FindBoneIndex(TEXT("pelvis"));
    const int32 ChestIdx  = Ref.FindBoneIndex(TEXT("chest"));
    const int32 HeadIdx   = Ref.FindBoneIndex(TEXT("head"));
    if (PelvisIdx == INDEX_NONE || ChestIdx == INDEX_NONE || HeadIdx == INDEX_NONE) return;

    TArray<FTransform> BindCS = Ref.GetRefBonePose();
    for (int32 I = 0; I < BindCS.Num(); ++I)
    {
        const int32 ParentIdx = Ref.GetParentIndex(I);
        if (ParentIdx != INDEX_NONE)
        {
            BindCS[I] *= BindCS[ParentIdx];
        }
    }

    ForwardCS = (BindCS[ChestIdx].GetLocation() - BindCS[PelvisIdx].GetLocation()).GetSafeNormal2D();
    if (ForwardCS.IsNearlyZero()) ForwardCS = FVector(0.f, 1.f, 0.f);

    const float ElevRad = FMath::DegreesToRadians(ForestWolfRestSnoutElevDeg);
    const FVector RestSnoutCS = (ForwardCS * FMath::Cos(ElevRad) + FVector::UpVector * FMath::Sin(ElevRad)).GetSafeNormal();
    SnoutDirInHeadLocal = BindCS[HeadIdx].InverseTransformVectorNoScale(RestSnoutCS).GetSafeNormal();
    if (SnoutDirInHeadLocal.IsNearlyZero()) SnoutDirInHeadLocal = FVector::ForwardVector;
    bReady = true;
}

void FForestWolfHeadAimNode::Prepare(const AForestWolfMonster* Wolf, const UQuadrupedTemplateAnimInstance* Anim, float DeltaSeconds)
{
    TargetYawWeight   = 0.f;
    TargetPitchWeight = 0.f;
    bHasTarget        = false;

    if (!Wolf || !Anim || IsDedicatedServerWolf(Wolf) || CVarForestWolfAttackCameraAim.GetValueOnGameThread() == 0)
    {
        Alpha = 0.f;
        SmoothedYawWeight = 0.f;
        SmoothedPitchWeight = 0.f;
        SmoothedAppliedPitchDeg = 0.f;
        SmoothedAppliedYawDeg = 0.f;
        bHasSmoothedTargetDir = false;
        PendingDt = 0.f;
        return;
    }

    USkeletalMeshComponent* Mesh = Wolf->GetMesh();
    if (!Mesh || Wolf->Dead() || Mesh->IsSimulatingPhysics() || Anim->ActiveAction == TEXT("Death"))
    {
        Alpha = 0.f;
        SmoothedYawWeight = 0.f;
        SmoothedPitchWeight = 0.f;
        SmoothedAppliedPitchDeg = 0.f;
        SmoothedAppliedYawDeg = 0.f;
        bHasSmoothedTargetDir = false;
        PendingDt = 0.f;
        return;
    }

    CacheReference(Mesh->GetSkeletalMeshAsset());
    if (!bReady)
    {
        Alpha = 0.f;
        return;
    }

    // Track real elapsed game time so synchronous SampleAction(0.f) substeps never double-tick or freeze damping!
    const double WorldNow = Wolf->GetWorld() ? Wolf->GetWorld()->GetTimeSeconds() : -1.0;
    float RealDt = FMath::Max(0.f, DeltaSeconds);
    if (RealDt <= SMALL_NUMBER && WorldNow >= 0.0 && LastPrepareWorldTime >= 0.0)
    {
        RealDt = FMath::Clamp(float(WorldNow - LastPrepareWorldTime), 0.f, 0.10f);
    }
    if (WorldNow >= 0.0 && (RealDt > SMALL_NUMBER || LastPrepareWorldTime < 0.0))
    {
        LastPrepareWorldTime = WorldNow;
    }
    PendingDt = FMath::Clamp(RealDt, 0.f, 0.10f);

    const bool bStunned = (Anim->ActiveAction == TEXT("StunLoop"))
        || (Wolf->Combat && (Wolf->Combat->bStunned || Wolf->Combat->StunSecondsRemaining() > 0.f));
    const bool bOutOfCombatState = (Wolf->State == EWolfState::Returning || Wolf->State == EWolfState::Flee);

    if (!bStunned && !bOutOfCombatState)
    {
        const APawn* TargetPawn = Wolf->GetAimTargetForPresentation();
        // Remote client first-packet fallback ONLY when the wolf is unmistakably in active combat state
        // (never locks onto out-of-aggro players during peaceful Idle/patrol!).
        if (!IsValid(TargetPawn) && !Wolf->HasAuthority()
            && (Wolf->State == EWolfState::Bite || Wolf->State == EWolfState::Pounce || Wolf->State == EWolfState::Chase))
        {
            TargetPawn = FindFallbackCombatPlayer(Wolf);
        }

        if (IsValid(TargetPawn))
        {
            const auto* Vitals = TargetPawn->FindComponentByClass<UFPSCombatHealthComponent>();
            if (!Vitals || !Vitals->IsDead())
            {
                const FVector CamWorld = ResolveTargetCameraWorld(TargetPawn);
                TargetCameraCS = Mesh->GetComponentTransform().InverseTransformPosition(CamWorld);
                bHasTarget = true;

                const bool bAttacking = IsForestWolfAttackAction(Anim->ActiveAction)
                    || Wolf->State == EWolfState::Bite
                    || Wolf->State == EWolfState::Pounce;
                const bool bHowling = (Anim->ActiveAction == TEXT("Howl") || Wolf->State == EWolfState::Howl);
                const bool bHitFlinch = IsForestWolfHitAction(Anim->ActiveAction) || Wolf->State == EWolfState::Stagger;

                if (bAttacking)
                {
                    // Continuous 1.0 lock across all 5 attacks (no end-of-clip fade dip into Recovery/Chase!).
                    TargetYawWeight   = 1.0f;
                    TargetPitchWeight = 1.0f;
                    MaxPitchUpDeg     = 46.f;
                    MaxPitchDownDeg   = 28.f;
                    MaxYawDeg         = 48.f;
                }
                else if (bHowling)
                {
                    // Keep head turned horizontally toward target while preserving iconic upward howl posture
                    TargetYawWeight   = 0.90f;
                    TargetPitchWeight = 0.35f;
                    MaxPitchUpDeg     = 34.f;
                    MaxPitchDownDeg   = 18.f;
                    MaxYawDeg         = 50.f;
                }
                else if (bHitFlinch)
                {
                    // Preserve punchy impact recoil while snapping glare aggressively back onto target camera
                    TargetYawWeight   = 0.65f;
                    TargetPitchWeight = 0.65f;
                    MaxPitchUpDeg     = 42.f;
                    MaxPitchDownDeg   = 24.f;
                    MaxYawDeg         = 48.f;
                }
                else
                {
                    // Chase (Run/Trot/Walk/Turn), Stalking Idle, TurnInPlace, Recovery:
                    // Same seamless upward pitch ceiling as attacks so Run <-> Attack <-> Recovery has ZERO step jump!
                    TargetYawWeight   = 1.0f;
                    TargetPitchWeight = 1.0f;
                    MaxPitchUpDeg     = 46.f;
                    MaxPitchDownDeg   = 28.f;
                    MaxYawDeg         = 56.f;
                }
            }
        }
    }

    Alpha = (TargetYawWeight > KINDA_SMALL_NUMBER
        || TargetPitchWeight > KINDA_SMALL_NUMBER
        || SmoothedYawWeight > 0.005f
        || SmoothedPitchWeight > 0.005f) ? 1.f : 0.f;
}

void FForestWolfHeadAimNode::EvaluateSkeletalControl_AnyThread(
    FComponentSpacePoseContext& Output,
    TArray<FBoneTransform>& OutBoneTransforms)
{
    const FBoneContainer& Bones = Output.Pose.GetPose().GetBoneContainer();
    const FCompactPoseBoneIndex Neck01Idx = Neck01Bone.GetCompactPoseIndex(Bones);
    const FCompactPoseBoneIndex Neck02Idx = Neck02Bone.GetCompactPoseIndex(Bones);
    const FCompactPoseBoneIndex HeadIdx   = HeadBone.GetCompactPoseIndex(Bones);
    if (Neck01Idx == INDEX_NONE || Neck02Idx == INDEX_NONE || HeadIdx == INDEX_NONE) return;

    const FTransform OrigNeck01 = Output.Pose.GetComponentSpaceTransform(Neck01Idx);
    const FTransform OrigNeck02 = Output.Pose.GetComponentSpaceTransform(Neck02Idx);
    const FTransform OrigHead   = Output.Pose.GetComponentSpaceTransform(HeadIdx);

    const FVector HeadPosCS = OrigHead.GetLocation();
    const FVector CurSnout  = OrigHead.TransformVectorNoScale(SnoutDirInHeadLocal).GetSafeNormal();
    FVector CurPlanar       = FVector(CurSnout.X, CurSnout.Y, 0.f).GetSafeNormal();
    if (CurPlanar.IsNearlyZero()) CurPlanar = ForwardCS;

    float DesiredYawW   = 0.f;
    float DesiredPitchW = 0.f;
    FVector LiveTargetDirCS = CurSnout;
    bool bValidAimGeometry = false;

    if (bHasTarget && (TargetYawWeight > KINDA_SMALL_NUMBER || TargetPitchWeight > KINDA_SMALL_NUMBER))
    {
        const FVector ToCamCS = TargetCameraCS - HeadPosCS;
        const float DistSq    = float(ToCamCS.SizeSquared());
        // Active across full LeashRadius + margin (18 cm .. 4200 cm)
        if (DistSq > FMath::Square(18.f) && DistSq < FMath::Square(4200.f))
        {
            const FVector DesiredDir = ToCamCS.GetSafeNormal();
            const FVector DesPlanar  = FVector(DesiredDir.X, DesiredDir.Y, 0.f).GetSafeNormal();
            if (!DesPlanar.IsNearlyZero())
            {
                // Allow wide predatory cornering gaze up to +/-85 deg, smoothly fading 85..125 deg so wolf never owl-twists backward!
                const float BodyYawRad = FMath::Atan2(
                    FVector::DotProduct(FVector::CrossProduct(ForwardCS, DesPlanar), FVector::UpVector),
                    FVector::DotProduct(ForwardCS, DesPlanar));
                const float AbsBodyYawDeg = FMath::Abs(FMath::RadiansToDegrees(BodyYawRad));
                const float FrontFade = 1.f - FMath::SmoothStep(85.f, 125.f, AbsBodyYawDeg);

                if (FrontFade > 0.005f)
                {
                    LiveTargetDirCS   = DesiredDir;
                    DesiredYawW       = TargetYawWeight * FrontFade;
                    DesiredPitchW     = TargetPitchWeight * FrontFade;
                    bValidAimGeometry = true;
                }
            }
        }
    }

    // Smooth target direction & envelope separately from instantaneous animated snout bob so sprint vestibulo-collic
    // stabilization locks straight onto the camera with ZERO phase lag while transitions stay buttery smooth!
    const float Dt = PendingDt;
    PendingDt = 0.f;
    if (Dt > SMALL_NUMBER)
    {
        const float WeightRate = bValidAimGeometry ? 12.f : 8.f;
        const float WAlpha = 1.f - FMath::Exp(-WeightRate * Dt);
        SmoothedYawWeight   = FMath::Lerp(SmoothedYawWeight, DesiredYawW, WAlpha);
        SmoothedPitchWeight = FMath::Lerp(SmoothedPitchWeight, DesiredPitchW, WAlpha);

        if (bValidAimGeometry)
        {
            if (!bHasSmoothedTargetDir || (SmoothedYawWeight < 0.04f && SmoothedPitchWeight < 0.04f))
            {
                SmoothedTargetDirCS = LiveTargetDirCS;
                bHasSmoothedTargetDir = true;
            }
            else
            {
                const float DirAlpha = 1.f - FMath::Exp(-16.f * Dt);
                SmoothedTargetDirCS = FMath::Lerp(SmoothedTargetDirCS, LiveTargetDirCS, DirAlpha).GetSafeNormal();
            }
        }
    }
    else if (bValidAimGeometry && !bHasSmoothedTargetDir)
    {
        SmoothedTargetDirCS = LiveTargetDirCS;
        bHasSmoothedTargetDir = true;
    }

    if (SmoothedYawWeight <= 0.005f && SmoothedPitchWeight <= 0.005f)
    {
        bHasSmoothedTargetDir = false;
        SmoothedAppliedPitchDeg = 0.f;
        SmoothedAppliedYawDeg = 0.f;
        return;
    }

    float TargetDeltaPitchDeg = 0.f;
    float TargetDeltaYawDeg   = 0.f;
    if (bHasSmoothedTargetDir)
    {
        const FVector AimDir    = SmoothedTargetDirCS.GetSafeNormal();
        const FVector AimPlanar = FVector(AimDir.X, AimDir.Y, 0.f).GetSafeNormal();
        if (!AimPlanar.IsNearlyZero())
        {
            const float CurPitchDeg = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(CurSnout.Z, -0.999f, 0.999f)));
            // Clamp absolute target snout elevation to anatomical canine envelope [-38, +42] deg so Run <-> Attack
            // transitions are 100% seamless AND steep overhead/cliff targets never over-extend the neck!
            const float DesPitchDeg = FMath::Clamp(
                FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp(AimDir.Z, -0.999f, 0.999f))),
                -38.f, 42.f);
            const float RawPitch    = DesPitchDeg - CurPitchDeg;

            const float RawYawRad = FMath::Atan2(
                FVector::DotProduct(FVector::CrossProduct(CurPlanar, AimPlanar), FVector::UpVector),
                FVector::DotProduct(CurPlanar, AimPlanar));
            const float RawYaw = FMath::RadiansToDegrees(RawYawRad);

            TargetDeltaPitchDeg = FMath::Clamp(RawPitch, -MaxPitchDownDeg, MaxPitchUpDeg) * SmoothedPitchWeight;
            TargetDeltaYawDeg   = FMath::Clamp(RawYaw,   -MaxYawDeg,       MaxYawDeg)     * SmoothedYawWeight;
        }
    }

    // Fast safety slew (26 Hz) prevents single-frame pops on clip cuts while keeping sprint vestibulo-collic lock crisp;
    // on Dt==0 synchronous SampleAction substeps, preserve this frame's already-smoothed values with zero snap!
    if (Dt > SMALL_NUMBER)
    {
        const float DeltaAlpha = 1.f - FMath::Exp(-26.f * Dt);
        SmoothedAppliedPitchDeg = FMath::Lerp(SmoothedAppliedPitchDeg, TargetDeltaPitchDeg, DeltaAlpha);
        SmoothedAppliedYawDeg   = FMath::Lerp(SmoothedAppliedYawDeg,   TargetDeltaYawDeg,   DeltaAlpha);
    }

    const float FinalPitchRad = FMath::DegreesToRadians(SmoothedAppliedPitchDeg);
    const float FinalYawRad   = FMath::DegreesToRadians(SmoothedAppliedYawDeg);
    if (FMath::Abs(FinalPitchRad) < 1e-4f && FMath::Abs(FinalYawRad) < 1e-4f)
    {
        return;
    }

    // Apply Yaw FIRST around world Up, then Pitch around the target horizontal right axis Cross(StepAzimuth, Up)
    // so large combined yaw (50 deg) + pitch (42 deg) rotates cleanly in-plane with ZERO cross-coupling roll!
    auto MakeStepQuat = [&](float Share, float CumYawAfter) -> FQuat
    {
        const FQuat QYaw = FQuat(FVector::UpVector, FinalYawRad * Share);
        const FVector StepFwd = FQuat(FVector::UpVector, FinalYawRad * CumYawAfter).RotateVector(CurPlanar).GetSafeNormal();
        const FVector StepPitchUpAxis = FVector::CrossProduct(StepFwd, FVector::UpVector).GetSafeNormal();
        const FQuat QPitch = FQuat(StepPitchUpAxis, FinalPitchRad * Share);
        return (QPitch * QYaw).GetNormalized();
    };

    auto Propagate = [](const FTransform& OrigChild, const FVector& Pivot, const FQuat& DeltaQ) -> FTransform
    {
        FTransform Out = OrigChild;
        Out.SetLocation(Pivot + DeltaQ.RotateVector(OrigChild.GetLocation() - Pivot));
        Out.SetRotation((DeltaQ * OrigChild.GetRotation()).GetNormalized());
        return Out;
    };

    // Distribute organically across neck_01 (30%) -> neck_02 (32%) -> head (38%); all head children (jaw/tongue/ears) follow automatically!
    const FQuat Q1 = MakeStepQuat(0.30f, 0.30f);
    FTransform NewNeck01 = OrigNeck01;
    NewNeck01.SetRotation((Q1 * OrigNeck01.GetRotation()).GetNormalized());

    const FVector Pivot1 = OrigNeck01.GetLocation();
    const FTransform PropNeck02 = Propagate(OrigNeck02, Pivot1, Q1);
    const FQuat Q2 = MakeStepQuat(0.32f, 0.62f);
    FTransform NewNeck02 = PropNeck02;
    NewNeck02.SetRotation((Q2 * PropNeck02.GetRotation()).GetNormalized());

    const FVector Pivot2 = PropNeck02.GetLocation();
    const FTransform PropHead1 = Propagate(OrigHead, Pivot1, Q1);
    const FTransform PropHead2 = Propagate(PropHead1, Pivot2, Q2);
    const FQuat Q3 = MakeStepQuat(0.38f, 1.00f);
    FTransform NewHead = PropHead2;
    NewHead.SetRotation((Q3 * PropHead2.GetRotation()).GetNormalized());

    // Emit in strict ascending FCompactPoseBoneIndex order
    OutBoneTransforms.Add(FBoneTransform(Neck01Idx, NewNeck01));
    OutBoneTransforms.Add(FBoneTransform(Neck02Idx, NewNeck02));
    OutBoneTransforms.Add(FBoneTransform(HeadIdx,   NewHead));
    OutBoneTransforms.Sort([](const FBoneTransform& A, const FBoneTransform& B)
    {
        return A.BoneIndex.GetInt() < B.BoneIndex.GetInt();
    });
}
