#include "VillageStablemasterMounted.h"
#include "ArtisanDefenseArrow.h"
#include "PerkinsBowFingerPoses.h"
#include "../Movement/StableRidingHorse.h"
#include "../Monsters/WitchMonster.h"
#include "../Monsters/FleshHandMonster.h"
#include "../Tasks/VillageRebuildQuestTypes.h"
#include "../Weapons/Bow/BowFlexMeshComponent.h"
#include "BonePose.h"
#include "Components/CapsuleComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"
#include "TwoBoneIK.h"

namespace PerkinsMountedAssets
{
    // Finger-rigged R8 body (exact R5 collar seam + grafted AAA Kaitlin female hands & 38 hand/finger bones) + LikenessR6 head
    constexpr const TCHAR* BodyMeshPath   = TEXT("/Game/WorldGeneration/TemperateHills/VillageStable/StablemasterHandsR8/Meshes/SK_Stablemaster_Body_R8.SK_Stablemaster_Body_R8");
    constexpr const TCHAR* HeadMeshPath   = TEXT("/Game/WorldGeneration/TemperateHills/VillageStable/StablemasterLikenessR6/Meshes/SK_Stablemaster_FaceR6.SK_Stablemaster_FaceR6");
    // Exact Highland Longbow (bow_woodsteel) assembly & geometry datums from Content/ColdSteelData/bows.json
    constexpr const TCHAR* BowMeshPath    = TEXT("/Game/Weapons/WoodSteelLongbow20261026/SK_WoodSteelLongbow_Original.SK_WoodSteelLongbow_Original");
    constexpr const TCHAR* BowGripPath    = TEXT("/Game/Weapons/WoodSteelLongbow20261026/SM_WoodSteelLongbow_Grip.SM_WoodSteelLongbow_Grip");
    constexpr const TCHAR* BowRestPath    = TEXT("/Game/Weapons/WoodSteelLongbow20261026/SM_WoodSteelLongbow_Rest.SM_WoodSteelLongbow_Rest");
    constexpr const TCHAR* BowStringMat   = TEXT("/Game/Weapons/DarkBow20260925/ArmsV2/Materials/M_BowString.M_BowString");
    constexpr const TCHAR* UnitCylinderSM = TEXT("/Engine/BasicShapes/Cylinder.Cylinder");
    constexpr const TCHAR* ArrowMeshPath  = TEXT("/Game/Weapons/DarkBow20260925/ArmsV2/SM_Bow_WoodArrow.SM_Bow_WoodArrow");
    constexpr const TCHAR* DrawSoundPath  = TEXT("/Game/Weapons/DarkBow20260925/AudioVideoDirect20260926/S_BowVideoDirect_Draw.S_BowVideoDirect_Draw");
    constexpr const TCHAR* FireSoundPath  = TEXT("/Game/Weapons/DarkBow20260925/AudioVideoDirect20260926/S_BowVideoDirect_Release.S_BowVideoDirect_Release");

    const FVector UpperTipCm(-17.36598, 0.0,  88.33999);
    const FVector LowerTipCm(-17.36598, 0.0, -77.95815);
    const FVector BraceNockCm(-17.36598, 0.0,  9.3328);
    const FVector DrawAnchorCm(-52.581,  0.0,  9.3328);
    const FVector ArrowRestCm(-0.4, -3.9, 9.3328);
    constexpr float StringRadiusCm   = 0.095f;
    constexpr float ArrowLengthCm    = 76.f;

    constexpr float CycleDurationSec = 2.85f;
    constexpr float NockEndFrac      = 0.19f; // 0.55 s
    constexpr float DrawEndFrac      = 0.56f; // 1.60 s
    constexpr float HoldEndFrac      = 0.69f; // 1.96 s
    constexpr float ReleaseEndFrac   = 0.78f; // 2.22 s
    constexpr float ArrowSpeedCmS    = 5200.f;
    constexpr float ArrowDamage      = 4.0f;  // Intentionally low non-lethal support damage
    constexpr float MinEnemyHpRatio  = 0.22f; // Perkins can NEVER kill the Witch or FleshHand alone
}

namespace
{
    /** Transient client-only flying wooden arrow visual (zero collision, zero server cost, self-clearing timer). */
    void SpawnTransientFlyingArrow(UWorld* World, UStaticMesh* CachedArrowSM, const FVector& Start, const FVector& End)
    {
        if (!World || World->GetNetMode() == NM_DedicatedServer) return;
        UStaticMesh* ArrowSM = CachedArrowSM ? CachedArrowSM : LoadObject<UStaticMesh>(nullptr, PerkinsMountedAssets::ArrowMeshPath);
        if (!ArrowSM) return;

        const FVector Delta = End - Start;
        const double Dist = Delta.Size();
        if (Dist < 40.0) return;
        const FRotator DirRot = Delta.Rotation();
        const float FlightSec = FMath::Clamp(static_cast<float>(Dist / PerkinsMountedAssets::ArrowSpeedCmS), 0.05f, 0.75f);

        FActorSpawnParameters Params;
        Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        AActor* ArrowActor = World->SpawnActor<AActor>(AActor::StaticClass(), Start, DirRot, Params);
        if (!ArrowActor) return;
        ArrowActor->SetReplicates(false);

        auto* Root = NewObject<USceneComponent>(ArrowActor, TEXT("ArrowRoot"));
        Root->SetMobility(EComponentMobility::Movable);
        ArrowActor->SetRootComponent(Root);
        Root->RegisterComponent();

        auto* SMC = NewObject<UStaticMeshComponent>(ArrowActor, TEXT("ArrowShaft"));
        SMC->SetMobility(EComponentMobility::Movable);
        SMC->SetupAttachment(Root);
        SMC->SetStaticMesh(ArrowSM);
        SMC->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        SMC->SetCanEverAffectNavigation(false);
        SMC->bAffectDistanceFieldLighting = false;
        SMC->bVisibleInRayTracing = false;
        SMC->bReceivesDecals = false;
        SMC->SetCullDistance(5500.f);
        SMC->SetCastShadow(false);
        SMC->RegisterComponent();
        AArtisanDefenseArrow::FitWoodArrow(*SMC, FVector(-PerkinsMountedAssets::ArrowLengthCm, 0.0, 0.0), FVector::ZeroVector);
        ArrowActor->SetActorLocationAndRotation(Start, DirRot);

        const double SpawnTime = World->GetTimeSeconds();
        TWeakObjectPtr<AActor> WeakArrow(ArrowActor);
        TWeakObjectPtr<UWorld> WeakWorld(World);
        TSharedRef<FTimerHandle> MoveTimer = MakeShared<FTimerHandle>();
        World->GetTimerManager().SetTimer(*MoveTimer, [WeakArrow, WeakWorld, MoveTimer, Start, End, SpawnTime, FlightSec]()
        {
            UWorld* W = WeakWorld.Get();
            AActor* A = WeakArrow.Get();
            if (!W || !IsValid(A))
            {
                if (W) W->GetTimerManager().ClearTimer(*MoveTimer);
                return;
            }
            const float T = static_cast<float>((W->GetTimeSeconds() - SpawnTime) / FMath::Max(0.01f, FlightSec));
            if (T >= 1.f)
            {
                W->GetTimerManager().ClearTimer(*MoveTimer);
                A->Destroy();
                return;
            }
            const double ArcZ = 38.0 * 4.0 * T * (1.0 - T);
            const FVector Pos = FMath::Lerp(Start, End, T) + FVector(0.0, 0.0, ArcZ);
            const FVector NextPos = FMath::Lerp(Start, End, FMath::Min(1.f, T + 0.05f))
                + FVector(0.0, 0.0, 38.0 * 4.0 * FMath::Min(1.f, T + 0.05f) * (1.0 - FMath::Min(1.f, T + 0.05f)));
            A->SetActorLocationAndRotation(Pos, (NextPos - Pos).Rotation());
        }, 0.016f, true);

        ArrowActor->SetLifeSpan(FlightSec + 0.12f);
    }
}

// ---------------------------------------------------------------------------
// FPerkinsMountedAnimProxy / UVillageStablemasterMountedAnimInstance
// ---------------------------------------------------------------------------

void FPerkinsMountedAnimProxy::Initialize(UAnimInstance* InAnimInstance)
{
    FAnimInstanceProxy::Initialize(InAnimInstance);

    Hips.BoneName          = TEXT("Hips");
    Spine.BoneName         = TEXT("Spine");
    Spine01.BoneName       = TEXT("Spine01");
    Spine02.BoneName       = TEXT("Spine02");
    Neck.BoneName          = TEXT("neck");
    Head.BoneName          = TEXT("Head");
    LeftUpLeg.BoneName     = TEXT("LeftUpLeg");
    LeftLeg.BoneName       = TEXT("LeftLeg");
    LeftFoot.BoneName      = TEXT("LeftFoot");
    RightUpLeg.BoneName    = TEXT("RightUpLeg");
    RightLeg.BoneName      = TEXT("RightLeg");
    RightFoot.BoneName     = TEXT("RightFoot");
    LeftShoulder.BoneName  = TEXT("LeftShoulder");
    LeftArm.BoneName       = TEXT("LeftArm");
    LeftForeArm.BoneName   = TEXT("LeftForeArm");
    LeftHand.BoneName      = TEXT("LeftHand");
    RightShoulder.BoneName = TEXT("RightShoulder");
    RightArm.BoneName      = TEXT("RightArm");
    RightForeArm.BoneName  = TEXT("RightForeArm");
    RightHand.BoneName     = TEXT("RightHand");

    LeftMiddle1.BoneName   = TEXT("middle_01_l");
    LeftIndex1.BoneName    = TEXT("index_01_l");
    LeftPinky1.BoneName    = TEXT("pinky_01_l");
    RightMiddle1.BoneName  = TEXT("middle_01_r");
    RightIndex1.BoneName   = TEXT("index_01_r");
    RightPinky1.BoneName   = TEXT("pinky_01_r");

    HandFingerBones.SetNum(PerkinsBowFingerPoses::NumHandBones);
    for (int32 i = 0; i < PerkinsBowFingerPoses::NumHandBones; ++i)
    {
        HandFingerBones[i].BoneName = PerkinsBowFingerPoses::BoneNames[i];
    }
}

void FPerkinsMountedAnimProxy::CacheBones()
{
    FAnimInstanceProxy::CacheBones();
    const FBoneContainer& Bones = GetRequiredBones();
    Hips.Initialize(Bones);
    Spine.Initialize(Bones);
    Spine01.Initialize(Bones);
    Spine02.Initialize(Bones);
    Neck.Initialize(Bones);
    Head.Initialize(Bones);
    LeftUpLeg.Initialize(Bones);
    LeftLeg.Initialize(Bones);
    LeftFoot.Initialize(Bones);
    RightUpLeg.Initialize(Bones);
    RightLeg.Initialize(Bones);
    RightFoot.Initialize(Bones);
    LeftShoulder.Initialize(Bones);
    LeftArm.Initialize(Bones);
    LeftForeArm.Initialize(Bones);
    LeftHand.Initialize(Bones);
    RightShoulder.Initialize(Bones);
    RightArm.Initialize(Bones);
    RightForeArm.Initialize(Bones);
    RightHand.Initialize(Bones);
    LeftMiddle1.Initialize(Bones);
    LeftIndex1.Initialize(Bones);
    LeftPinky1.Initialize(Bones);
    RightMiddle1.Initialize(Bones);
    RightIndex1.Initialize(Bones);
    RightPinky1.Initialize(Bones);
    for (FBoneReference& Ref : HandFingerBones)
    {
        Ref.Initialize(Bones);
    }
}

void FPerkinsMountedAnimProxy::PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds)
{
    FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);
    BreathTime += FMath::Clamp(DeltaSeconds, 0.f, 0.1f);
    if (const auto* Anim = Cast<UVillageStablemasterMountedAnimInstance>(InAnimInstance))
    {
        bHasHorseContacts = Anim->bInputHasHorseContacts;
        SaddleCS          = Anim->InputSaddleCS;
        StirrupLCS        = Anim->InputStirrupLCS;
        StirrupRCS        = Anim->InputStirrupRCS;
        AimYawLocalDeg    = Anim->InputAimYawLocalDeg;
        AimPitchDeg       = Anim->InputAimPitchDeg;
        DrawAlpha         = Anim->InputDrawAlpha;
        ReleaseRecoil     = Anim->InputReleaseRecoil;
        AimWeight         = Anim->InputAimWeight;
    }
}

void FPerkinsMountedAnimProxy::SolveChain2Bone(
    FCSPose<FCompactPose>& Pose,
    const FBoneReference& EndBone,
    const FVector& TargetCS,
    const FVector& PoleCS,
    float Weight,
    const FQuat* OptionalEndRotCS)
{
    const FBoneContainer& Bones = Pose.GetPose().GetBoneContainer();
    if (!EndBone.IsValidToEvaluate(Bones) || Weight <= ZERO_ANIMWEIGHT_THRESH) return;
    const FCompactPoseBoneIndex E = EndBone.GetCompactPoseIndex(Bones);
    const FCompactPoseBoneIndex J = Bones.GetParentBoneIndex(E);
    if (J == INDEX_NONE) return;
    const FCompactPoseBoneIndex R = Bones.GetParentBoneIndex(J);
    if (R == INDEX_NONE) return;

    FTransform Root  = Pose.GetComponentSpaceTransform(R);
    FTransform Joint = Pose.GetComponentSpaceTransform(J);
    FTransform Tip   = Pose.GetComponentSpaceTransform(E);
    const FQuat JointBeforeRot = Joint.GetRotation();
    const FQuat TipBeforeRot   = Tip.GetRotation();
    const double Upper = FVector::Distance(Root.GetLocation(), Joint.GetLocation());
    const double Lower = FVector::Distance(Joint.GetLocation(), Tip.GetLocation());
    if (Upper < 1.0 || Lower < 1.0) return;

    AnimationCore::SolveTwoBoneIK(Root, Joint, Tip, PoleCS, TargetCS, Upper, Lower, false, 1.0, 1.0);
    if (OptionalEndRotCS)
    {
        Tip.SetRotation(*OptionalEndRotCS);
    }
    else
    {
        // Carry wrist/ankle cleanly with the solved lower limb so hands never droop in A-pose rest orientation!
        const FQuat JointDelta = Joint.GetRotation() * JointBeforeRot.Inverse();
        Tip.SetRotation((JointDelta * TipBeforeRot).GetNormalized());
    }

    TArray<FBoneTransform, TInlineAllocator<3>> Changes;
    Changes.Emplace(R, Root);
    Changes.Emplace(J, Joint);
    Changes.Emplace(E, Tip);
    Pose.LocalBlendCSBoneTransforms(Changes, Weight);
}

void FPerkinsMountedAnimProxy::SolveArmChainAnatomical(
    FCSPose<FCompactPose>& Pose,
    FCSPose<FCompactPose>& RefCS,
    const FBoneReference& EndBone,
    const FVector& TargetCS,
    const FVector& PoleCS,
    const FQuat& EndRotCS,
    bool bIsLeft)
{
    const FBoneContainer& Bones = Pose.GetPose().GetBoneContainer();
    if (!EndBone.IsValidToEvaluate(Bones)) return;
    const FCompactPoseBoneIndex E = EndBone.GetCompactPoseIndex(Bones);
    const FCompactPoseBoneIndex J = Bones.GetParentBoneIndex(E);
    if (J == INDEX_NONE) return;
    const FCompactPoseBoneIndex R = Bones.GetParentBoneIndex(J);
    if (R == INDEX_NONE) return;

    // 1. Exact ref-pose bind relationships (upper->lower, lower->hand, bone axes, rest outer-elbow bend normal)
    const FTransform RefU = RefCS.GetComponentSpaceTransform(R);
    const FTransform RefL = RefCS.GetComponentSpaceTransform(J);
    const FTransform RefH = RefCS.GetComponentSpaceTransform(E);
    const double UpperLen = FVector::Distance(RefU.GetLocation(), RefL.GetLocation());
    const double LowerLen = FVector::Distance(RefL.GetLocation(), RefH.GetLocation());
    if (UpperLen < 1.0 || LowerLen < 1.0) return;

    const FQuat UpperToLowerBind = (RefU.GetRotation().Inverse() * RefL.GetRotation()).GetNormalized();
    const FQuat LowerToHandBind  = (RefL.GetRotation().Inverse() * RefH.GetRotation()).GetNormalized();
    const FVector UpperAxisLocal = RefU.GetRotation().UnrotateVector((RefL.GetLocation() - RefU.GetLocation()).GetSafeNormal()).GetSafeNormal();
    const FVector LowerAxisLocal = RefL.GetRotation().UnrotateVector((RefH.GetLocation() - RefL.GetLocation()).GetSafeNormal()).GetSafeNormal();

    // In SK_Stablemaster_Body A-pose (+Y forward, +X left, +Z up), the back of the elbow (brown leather elbow patch)
    // points directly along -Y (character back) in Component Space! Measure that rest direction in UpperArm local space
    // so the elbow patch ALWAYS stays cleanly on the outer/back convex side of the bent elbow!
    const FVector RestUpperDirCS = (RefL.GetLocation() - RefU.GetLocation()).GetSafeNormal();
    FVector RestElbowBackCS = FVector::VectorPlaneProject(FVector(0.0, -1.0, 0.0), RestUpperDirCS).GetSafeNormal();
    if (RestElbowBackCS.IsNearlyZero()) RestElbowBackCS = FVector(bIsLeft ? 1.0 : -1.0, 0.0, 0.0);
    const FVector ElbowBackLocal = RefU.GetRotation().UnrotateVector(RestElbowBackCS).GetSafeNormal();

    // 2. Exact 2-bone IK triangle with slight reach reserve (96.5%) so the elbow bend plane is NEVER singular/locked!
    const FTransform CurU = Pose.GetComponentSpaceTransform(R);
    const FVector H = CurU.GetLocation();
    const FVector ToTarget = TargetCS - H;
    const double RawDist = ToTarget.Size();
    if (RawDist < 0.1) return;
    const FVector Axis = ToTarget / RawDist;
    const double Reach = FMath::Clamp(RawDist, FMath::Abs(UpperLen - LowerLen) + 0.5, (UpperLen + LowerLen) * 0.965);

    FVector Bend = FVector::VectorPlaneProject(PoleCS - H, Axis);
    if (!Bend.Normalize(1e-4))
    {
        Bend = FVector::VectorPlaneProject(FVector(bIsLeft ? 1.0 : -1.0, -0.5, -0.3), Axis).GetSafeNormal();
    }
    const double Along = (UpperLen * UpperLen - LowerLen * LowerLen + Reach * Reach) / (2.0 * Reach);
    const double CircleR = FMath::Sqrt(FMath::Max(0.0, UpperLen * UpperLen - Along * Along));
    const FVector NewJoint = H + Axis * Along + Bend * CircleR;
    const FVector NewWrist = H + Axis * Reach;

    const FVector UpperDir = (NewJoint - H).GetSafeNormal();
    const FVector Forearm  = (NewWrist - NewJoint).GetSafeNormal();

    // 3. Orient UpperArm strictly along UpperDir with its convex elbow-patch direction aligned with Bend (outer elbow)!
    const FQuat UAlignAxis = FQuat::FindBetweenNormals(RefU.GetRotation().RotateVector(UpperAxisLocal).GetSafeNormal(), UpperDir);
    const FQuat BaseUpperRot = (UAlignAxis * RefU.GetRotation()).GetNormalized();
    const FVector CurBack = FVector::VectorPlaneProject(BaseUpperRot.RotateVector(ElbowBackLocal), UpperDir).GetSafeNormal();
    const FVector WantBack = FVector::VectorPlaneProject(Bend, UpperDir).GetSafeNormal();
    FQuat NewUpperRot = BaseUpperRot;
    if (!CurBack.IsNearlyZero() && !WantBack.IsNearlyZero())
    {
        const double RollSin = FVector::DotProduct(UpperDir, FVector::CrossProduct(CurBack, WantBack));
        const double RollCos = FVector::DotProduct(CurBack, WantBack);
        const double RollAngle = FMath::Atan2(RollSin, RollCos);
        NewUpperRot = (FQuat(UpperDir, RollAngle) * BaseUpperRot).GetNormalized();
    }

    // 4. Build zero-twist anatomical ForeArm frame from NewUpperRot + bind elbow hinge
    const FQuat BindLowerAligned = (NewUpperRot * UpperToLowerBind).GetNormalized();
    const FVector BindLowerAxis  = BindLowerAligned.RotateVector(LowerAxisLocal).GetSafeNormal();
    const FQuat CleanLowerRot    = (FQuat::FindBetweenNormals(BindLowerAxis, Forearm) * BindLowerAligned).GetNormalized();

    // 5. Singularity-free quaternion swing-twist decomposition of (EndRotCS * ZeroTwistHand^-1) around Forearm
    const FQuat TargetHandQ   = EndRotCS.GetNormalized();
    const FQuat ZeroTwistHand = (CleanLowerRot * LowerToHandBind).GetNormalized();
    FQuat Residual = (TargetHandQ * ZeroTwistHand.Inverse()).GetNormalized();
    if (Residual.W < 0.0) Residual = FQuat(-Residual.X, -Residual.Y, -Residual.Z, -Residual.W);
    const double TotalTwist = 2.0 * FMath::Atan2(
        FVector::DotProduct(FVector(Residual.X, Residual.Y, Residual.Z), Forearm),
        double(Residual.W));

    // SK_Stablemaster_Body_R8 has a 3-bone arm chain (no lowerarm_twist helpers): distribute ~62% of axial
    // pronation/supination smoothly onto ForeArm and a small <=18 deg comfort share onto UpperArm so the wool
    // sleeve rotates naturally with the hand without wrist-cuff pinching or elbow-patch twisting!
    const double UpperShare = FMath::Clamp(TotalTwist * 0.14, -FMath::DegreesToRadians(18.0), FMath::DegreesToRadians(18.0));
    const double LowerShare = FMath::Clamp(TotalTwist * 0.62, -FMath::DegreesToRadians(78.0), FMath::DegreesToRadians(78.0));
    const FQuat FinalUpperRot = (FQuat(UpperDir, UpperShare) * NewUpperRot).GetNormalized();
    const FQuat FinalLowerRot = (FQuat(Forearm, LowerShare) * CleanLowerRot).GetNormalized();

    FTransform OutU = CurU;
    OutU.SetRotation(FinalUpperRot);
    FTransform OutL = Pose.GetComponentSpaceTransform(J);
    OutL.SetLocation(NewJoint);
    OutL.SetRotation(FinalLowerRot);
    FTransform OutH = Pose.GetComponentSpaceTransform(E);
    OutH.SetLocation(NewWrist);
    OutH.SetRotation(TargetHandQ);

    TArray<FBoneTransform, TInlineAllocator<3>> Changes;
    Changes.Emplace(R, OutU);
    Changes.Emplace(J, OutL);
    Changes.Emplace(E, OutH);
    Pose.LocalBlendCSBoneTransforms(Changes, 1.f);
}

bool FPerkinsMountedAnimProxy::Evaluate(FPoseContext& Output)
{
    Output.ResetToRefPose();
    const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
    if (!Hips.IsValidToEvaluate(Bones)) return true;

    // 0. Measure exact ref-pose anatomical hand basis (X=Fwd along fingers, Y=Thumb radial) BEFORE applying fingers,
    //    so wrist orientation works with 0.0 deg error on both LeftHand & RightHand!
    auto ComputeAnatToBoneRef = [&](const FBoneReference& HandRef, const FBoneReference& MidRef,
        const FBoneReference& IdxRef, const FBoneReference& PnkRef, FCSPose<FCompactPose>& RefCS, FQuat& OutMap) -> bool
    {
        if (!HandRef.IsValidToEvaluate(Bones) || !MidRef.IsValidToEvaluate(Bones)
            || !IdxRef.IsValidToEvaluate(Bones) || !PnkRef.IsValidToEvaluate(Bones))
        {
            return false;
        }
        const FTransform HandT = RefCS.GetComponentSpaceTransform(HandRef.GetCompactPoseIndex(Bones));
        const FVector PHand = HandT.GetLocation();
        const FVector PMid  = RefCS.GetComponentSpaceTransform(MidRef.GetCompactPoseIndex(Bones)).GetLocation();
        const FVector PIdx  = RefCS.GetComponentSpaceTransform(IdxRef.GetCompactPoseIndex(Bones)).GetLocation();
        const FVector PPnk  = RefCS.GetComponentSpaceTransform(PnkRef.GetCompactPoseIndex(Bones)).GetLocation();
        const FVector RefFwd = (PMid - PHand).GetSafeNormal();
        const FVector RefRad = FVector::VectorPlaneProject(PIdx - PPnk, RefFwd).GetSafeNormal();
        if (RefFwd.IsNearlyZero() || RefRad.IsNearlyZero()) return false;
        const FQuat AnatRef = FRotationMatrix::MakeFromXY(RefFwd, RefRad).ToQuat();
        OutMap = (AnatRef.Inverse() * HandT.GetRotation()).GetNormalized();
        return true;
    };

    FQuat LeftAnatToBone = FQuat::Identity, RightAnatToBone = FQuat::Identity;
    bool bHasLeftAnat = false, bHasRightAnat = false;
    FCSPose<FCompactPose> RefCS;
    RefCS.InitPose(Output.Pose);
    {
        bHasLeftAnat  = ComputeAnatToBoneRef(LeftHand, LeftMiddle1, LeftIndex1, LeftPinky1, RefCS, LeftAnatToBone);
        bHasRightAnat = ComputeAnatToBoneRef(RightHand, RightMiddle1, RightIndex1, RightPinky1, RefCS, RightAnatToBone);

        // Compute exact rigid LeftHand -> BowRoot contract matching Blender BVHTree zero-clip fit
        // (bow_in_anat: fwd=6.10, palm=5.35, rad=-1.50 cm; yaw_out=12 deg, pitch_up=11 deg)
        if (!bHasBowInLeftHand && bHasLeftAnat)
        {
            const FTransform HandT = RefCS.GetComponentSpaceTransform(LeftHand.GetCompactPoseIndex(Bones));
            const FVector PHand = HandT.GetLocation();
            const FVector PMid  = RefCS.GetComponentSpaceTransform(LeftMiddle1.GetCompactPoseIndex(Bones)).GetLocation();
            const FVector PIdx  = RefCS.GetComponentSpaceTransform(LeftIndex1.GetCompactPoseIndex(Bones)).GetLocation();
            const FVector PPnk  = RefCS.GetComponentSpaceTransform(LeftPinky1.GetCompactPoseIndex(Bones)).GetLocation();
            const FVector EFwd  = (PMid - PHand).GetSafeNormal();
            const FVector ERad  = FVector::VectorPlaneProject(PIdx - PPnk, EFwd).GetSafeNormal();
            // In UE Mesh CS (+X left, +Y forward, +Z up), left palm faces inward right (-X): ERad ^ EFwd points INTO palm!
            const FVector EPalm = FVector::CrossProduct(ERad, EFwd).GetSafeNormal();
            const FQuat BaseBowCS = FRotationMatrix::MakeFromXZ(EFwd, ERad).ToQuat();
            const FQuat TweakCS = (FQuat(ERad, FMath::DegreesToRadians(-12.0)) * FQuat(EPalm, FMath::DegreesToRadians(-11.0))).GetNormalized();
            const FTransform BowRefCS((TweakCS * BaseBowCS).GetNormalized(), PHand + EFwd * 6.10 + EPalm * 5.35 + ERad * (-1.50));
            CachedBowInLeftHand = BowRefCS.GetRelativeTransform(HandT);
            CachedBowInLeftHand.SetScale3D(FVector::OneVector);
            bHasBowInLeftHand = true;
        }
    }

    // 0b. Apply exact player (Kaitlin K_*_J_SparrowBowV3_{Carry,Draw,Hold,Release}) finger delta quaternions
    //     in local bone space across all 38 grafted MetaHuman hand/finger bones!
    const float ClampedAim = FMath::Clamp(AimWeight, 0.f, 1.f);
    const float ClampedDraw = FMath::Clamp(DrawAlpha, 0.f, 1.f);
    const float ClampedRecoil = FMath::Clamp(ReleaseRecoil, 0.f, 1.f);
    for (int32 i = 0; i < HandFingerBones.Num() && i < PerkinsBowFingerPoses::NumHandBones; ++i)
    {
        const FBoneReference& Ref = HandFingerBones[i];
        if (!Ref.IsValidToEvaluate(Bones)) continue;
        const bool bIsLeft = (i < PerkinsBowFingerPoses::LeftBoneCount);

        FQuat DeltaQ = PerkinsBowFingerPoses::Pose_Carry[i];
        if (bIsLeft)
        {
            // Left hand wraps firmly around the Highland Longbow leather grip in both Combat (Hold) & Calm (Carry)!
            DeltaQ = FQuat::Slerp(PerkinsBowFingerPoses::Pose_Carry[i], PerkinsBowFingerPoses::Pose_Hold[i], ClampedAim);
        }
        else
        {
            // Right hand: authentic Kaitlin bowstring sequence (Nock -> DrawMid -> Hold -> RelStart -> RelEnd)
            // smoothly blended from relaxed equestrian Carry curve!
            FQuat CombatQ;
            if (ClampedRecoil > 0.02f)
            {
                CombatQ = (ClampedRecoil < 0.5f)
                    ? FQuat::Slerp(PerkinsBowFingerPoses::Pose_Hold[i], PerkinsBowFingerPoses::Pose_RelStart[i], ClampedRecoil * 2.f)
                    : FQuat::Slerp(PerkinsBowFingerPoses::Pose_RelStart[i], PerkinsBowFingerPoses::Pose_RelEnd[i], (ClampedRecoil - 0.5f) * 2.f);
            }
            else
            {
                CombatQ = (ClampedDraw < 0.55f)
                    ? FQuat::Slerp(PerkinsBowFingerPoses::Pose_Nock[i], PerkinsBowFingerPoses::Pose_DrawMid[i], ClampedDraw / 0.55f)
                    : FQuat::Slerp(PerkinsBowFingerPoses::Pose_DrawMid[i], PerkinsBowFingerPoses::Pose_Hold[i], (ClampedDraw - 0.55f) / 0.45f);
            }
            DeltaQ = FQuat::Slerp(PerkinsBowFingerPoses::Pose_Carry[i], CombatQ, ClampedAim);
        }

        const FCompactPoseBoneIndex Idx = Ref.GetCompactPoseIndex(Bones);
        Output.Pose[Idx].SetRotation((Output.Pose[Idx].GetRotation() * DeltaQ).GetNormalized());
    }

    FCSPose<FCompactPose> CS;
    CS.InitPose(Output.Pose);

    // SK_Stablemaster_Body component-space frame (Mesh has RelativeRotation Yaw=-90):
    //   +Y = Character Forward, +X = Character Left, +Z = Up.
    const FCompactPoseBoneIndex HipsIdx = Hips.GetCompactPoseIndex(Bones);
    FTransform HipsT = CS.GetComponentSpaceTransform(HipsIdx);
    const float Breath = FMath::Sin(BreathTime * 2.1f);
    const float Sway   = FMath::Sin(BreathTime * 1.15f + 0.4f);

    // 1. Seat pelvis squarely on top of the saddle seat with gentle equestrian breathing settle.
    const FVector TargetHipsLoc = bHasHorseContacts
        ? (SaddleCS + FVector(0.0, 1.5, 9.5 + 0.55 * Breath))
        : FVector(0.0, 0.0, 96.0 + 0.55 * Breath);
    HipsT.SetLocation(TargetHipsLoc);
    // Slight forward equestrian lean while riding/shooting
    const FQuat LeanQ(FVector(1.0, 0.0, 0.0), FMath::DegreesToRadians(-(4.0f + 3.5f * AimWeight)));
    HipsT.SetRotation((LeanQ * HipsT.GetRotation()).GetNormalized());
    {
        TArray<FBoneTransform, TInlineAllocator<1>> RootChange;
        RootChange.Emplace(HipsIdx, HipsT);
        CS.LocalBlendCSBoneTransforms(RootChange, 1.f);
    }

    // 2. Leg IK: clear thighs cleanly outside saddle flaps and plant riding boots squarely on stirrup treads.
    const FVector DefaultStirrupL = TargetHipsLoc + FVector(30.0, 10.0, -58.0);
    const FVector DefaultStirrupR = TargetHipsLoc + FVector(-30.0, 10.0, -58.0);
    const FVector GoalFootL = bHasHorseContacts ? (StirrupLCS + FVector(2.0, 1.5, 6.0)) : DefaultStirrupL;
    const FVector GoalFootR = bHasHorseContacts ? (StirrupRCS + FVector(-2.0, 1.5, 6.0)) : DefaultStirrupR;
    // Knee poles forward (+Y) and splayed outward (±X) cleanly outside saddle flaps
    const FVector PoleKneeL = TargetHipsLoc + FVector(40.0, 44.0, -8.0);
    const FVector PoleKneeR = TargetHipsLoc + FVector(-40.0, 44.0, -8.0);

    SolveChain2Bone(CS, LeftFoot, GoalFootL, PoleKneeL, 1.f);
    SolveChain2Bone(CS, RightFoot, GoalFootR, PoleKneeR, 1.f);

    // 3. Upper torso & head aim turn from waist in exact Meshy parent->child order:
    //    [1] Spine02 (lower, Z=103.8) -> [2] Spine01 (mid, Z=115.6) -> [3] Spine (upper chest, Z=127.8) -> [4] neck -> [5] Head
    auto ApplySpinBone = [&](const FBoneReference& Ref, float YawFrac, float PitchFrac)
    {
        if (!Ref.IsValidToEvaluate(Bones)) return;
        const FCompactPoseBoneIndex Idx = Ref.GetCompactPoseIndex(Bones);
        FTransform T = CS.GetComponentSpaceTransform(Idx);
        const FQuat YawQ(FVector::UpVector, FMath::DegreesToRadians(AimYawLocalDeg * YawFrac));
        const FQuat PitchQ(FVector(1.0, 0.0, 0.0), FMath::DegreesToRadians(AimPitchDeg * PitchFrac));
        T.SetRotation((YawQ * PitchQ * T.GetRotation()).GetNormalized());
        TArray<FBoneTransform, TInlineAllocator<1>> Ch;
        Ch.Emplace(Idx, T);
        CS.LocalBlendCSBoneTransforms(Ch, 1.f);
    };
    const float TorsoScale = FMath::Lerp(0.50f, 1.0f, AimWeight);
    ApplySpinBone(Spine02, 0.20f * TorsoScale, 0.10f * AimWeight);
    ApplySpinBone(Spine01, 0.26f * TorsoScale, 0.16f * AimWeight);
    ApplySpinBone(Spine,   0.28f * TorsoScale, 0.22f * AimWeight);
    ApplySpinBone(Neck,    0.12f,              0.20f);
    ApplySpinBone(Head,    0.14f,              0.22f);

    // 4. Arms: Smooth blend between Mounted Highland Longbow Archery (AimWeight=1) and Calm Mounted Hold (AimWeight=0).
    // Note: in SK_Stablemaster_Body_R5, upper chest bone is named "Spine" (Z=127.8), shoulder height ~Z=130.
    FVector ChestPos = TargetHipsLoc + FVector(0.0, 0.0, 36.0);
    if (Spine.IsValidToEvaluate(Bones))
    {
        ChestPos = CS.GetComponentSpaceTransform(Spine.GetCompactPoseIndex(Bones)).GetLocation() + FVector(0.0, 0.0, 2.0);
    }

    const float YawRad = FMath::DegreesToRadians(AimYawLocalDeg);
    const float PitchRad = FMath::DegreesToRadians(FMath::Clamp(AimPitchDeg, -30.f, 30.f));
    // Forward in Mesh CS at AimYawLocalDeg=0 is (0, 1, 0); +Yaw turns toward -X (right).
    const FVector AimDirCS(
        -FMath::Sin(YawRad) * FMath::Cos(PitchRad),
         FMath::Cos(YawRad) * FMath::Cos(PitchRad),
         FMath::Sin(PitchRad));
    const FVector RightDirCS = FVector::CrossProduct(FVector::UpVector, AimDirCS).GetSafeNormal();
    const FVector LeftDirCS = -RightDirCS;

    // Combat archery goals: align left bow hand & right cheek draw anchor onto one true vertical shooting plane,
    // with natural ~16 deg bow-arm bend and level horizontal drawing elbow (zero chicken-winging behind ear!).
    const FVector BowHandCombat = ChestPos + AimDirCS * 52.0 + LeftDirCS * 2.5 + FVector(0.0, 0.0, 3.0 + 0.35 * Breath);
    const FVector BowElbowPoleCombat = ChestPos + AimDirCS * 18.0 + LeftDirCS * 48.0 - FVector(0.0, 0.0, 14.0);

    const FVector NockHandPos = BowHandCombat - AimDirCS * 19.0 + RightDirCS * 3.0 + FVector(0.0, 0.0, 4.5);
    // Right wrist anchors beside jawline (+2.8 cm right) so curled fingertips hook dead-center on bowstring Y=0 plane!
    const FVector FullDrawPos = ChestPos + AimDirCS * 14.5 + RightDirCS * 2.8 + FVector(0.0, 0.0, 9.0);
    const FVector RecoilOffset = -AimDirCS * (8.0 * ReleaseRecoil) + RightDirCS * (5.0 * ReleaseRecoil);
    const FVector DrawHandCombat = FMath::Lerp(NockHandPos, FullDrawPos, ClampedDraw) + RecoilOffset;
    // Level horizontal drawing elbow pulled back & outward along arrow line (Z=+3 cm, never lifted above ear!)
    const FVector DrawElbowPoleCombat = ChestPos - AimDirCS * 42.0 + RightDirCS * 38.0 + FVector(0.0, 0.0, 3.0);

    // Calm post-combat goals (bow lowered comfortably by left thigh, right hand resting naturally near saddle pommel/reins)
    const FVector BowHandCalm = TargetHipsLoc + FVector(22.0, 20.0, 10.0 + 0.6 * Sway);
    const FVector BowElbowPoleCalm = TargetHipsLoc + FVector(46.0, -8.0, 18.0);
    const FVector RightHandCalm = TargetHipsLoc + FVector(-14.0, 25.0, 18.0 + 0.4 * Breath);
    const FVector RightElbowPoleCalm = TargetHipsLoc + FVector(-42.0, -6.0, 20.0);

    const FVector LeftGoal  = FMath::Lerp(BowHandCalm, BowHandCombat, ClampedAim);
    const FVector LeftPole  = FMath::Lerp(BowElbowPoleCalm, BowElbowPoleCombat, ClampedAim);
    const FVector RightGoal = FMath::Lerp(RightHandCalm, DrawHandCombat, ClampedAim);
    const FVector RightPole = FMath::Lerp(RightElbowPoleCalm, DrawElbowPoleCombat, ClampedAim);

    // Compute exact anatomical wrist rotations (MakeFromXY(Fwd, Thumb) matches both Left & Right hand parity 100%!)
    auto MakeHandRot = [](const FVector& Fwd, const FVector& ThumbHint, const FQuat& AnatToBone) -> FQuat
    {
        const FVector F = Fwd.GetSafeNormal();
        FVector T = FVector::VectorPlaneProject(ThumbHint, F).GetSafeNormal();
        if (T.IsNearlyZero()) T = FVector::UpVector;
        return (FRotationMatrix::MakeFromXY(F, T).ToQuat() * AnatToBone).GetNormalized();
    };

    if (bHasLeftAnat)
    {
        // Derive exact LeftHand rotation from desired Bow orientation via the rigid BowInLeftHand contract so
        // the bow aims dead-on target in Combat and rests cleanly in Calm with 0.000 cm grip slip or clipping!
        const FVector CombatBowZCS = (FVector::UpVector - RightDirCS * 0.14).GetSafeNormal();
        const FQuat CombatBowQCS   = FRotationMatrix::MakeFromXZ(AimDirCS, CombatBowZCS).ToQuat();
        const FVector CalmBowZCS   = FVector(0.34, 0.52, 0.78).GetSafeNormal();
        const FVector CalmBowXCS   = FVector::VectorPlaneProject(FVector(0.0, 1.0, -0.35), CalmBowZCS).GetSafeNormal();
        const FQuat CalmBowQCS     = FRotationMatrix::MakeFromXZ(CalmBowXCS.IsNearlyZero() ? FVector(0.0, 1.0, 0.0) : CalmBowXCS, CalmBowZCS).ToQuat();
        const FQuat DesiredBowQCS  = FQuat::Slerp(CalmBowQCS, CombatBowQCS, ClampedAim).GetNormalized();

        const FQuat LeftHandQ = bHasBowInLeftHand
            ? (DesiredBowQCS * CachedBowInLeftHand.GetRotation().Inverse()).GetNormalized()
            : FQuat::Slerp(MakeHandRot(CalmBowXCS, CalmBowZCS, LeftAnatToBone), MakeHandRot(AimDirCS, CombatBowZCS, LeftAnatToBone), ClampedAim).GetNormalized();
        SolveArmChainAnatomical(CS, RefCS, LeftHand, LeftGoal, LeftPole, LeftHandQ, true);
    }
    else
    {
        SolveChain2Bone(CS, LeftHand, LeftGoal, LeftPole, 1.f);
    }

    if (bHasRightAnat)
    {
        // Combat: right palm faces inward-left toward cheek, thumb up, 3 hooked fingers pulling straight back on bowstring!
        const FQuat RightCombatQ = MakeHandRot(AimDirCS, FVector::UpVector, RightAnatToBone);
        // Calm: right hand rests gracefully above saddle pommel/reins (palm angled gently inward & down)
        const FQuat RightCalmQ = MakeHandRot(FVector(0.68, 0.68, -0.26), FVector(0.18, 0.42, 0.89), RightAnatToBone);
        const FQuat RightHandQ = FQuat::Slerp(RightCalmQ, RightCombatQ, ClampedAim).GetNormalized();
        SolveArmChainAnatomical(CS, RefCS, RightHand, RightGoal, RightPole, RightHandQ, false);
    }
    else
    {
        SolveChain2Bone(CS, RightHand, RightGoal, RightPole, 1.f);
    }

    FCSPose<FCompactPose>::ConvertComponentPosesToLocalPosesSafe(CS, Output.Pose);
    return true;
}

void UVillageStablemasterMountedAnimInstance::SetMountedInputs(
    bool bInHasHorseContacts,
    const FVector& InSaddleCS,
    const FVector& InStirrupLCS,
    const FVector& InStirrupRCS,
    float InAimYawLocalDeg,
    float InAimPitchDeg,
    float InDrawAlpha,
    float InReleaseRecoil,
    float InAimWeight)
{
    bInputHasHorseContacts = bInHasHorseContacts;
    InputSaddleCS          = InSaddleCS;
    InputStirrupLCS        = InStirrupLCS;
    InputStirrupRCS        = InStirrupRCS;
    InputAimYawLocalDeg    = InAimYawLocalDeg;
    InputAimPitchDeg       = InAimPitchDeg;
    InputDrawAlpha         = InDrawAlpha;
    InputReleaseRecoil     = InReleaseRecoil;
    InputAimWeight         = InAimWeight;
}

// ---------------------------------------------------------------------------
// AVillageStablemasterMounted
// ---------------------------------------------------------------------------

AVillageStablemasterMounted::AVillageStablemasterMounted(const FObjectInitializer& ObjectInitializer)
    : Super(ObjectInitializer)
{
    PrimaryActorTick.bCanEverTick = true;
    bReplicates = true;
    SetReplicateMovement(true);
    AutoPossessAI = EAutoPossessAI::Disabled;
    bUseControllerRotationYaw = false;

    Tags.AddUnique(TEXT("NPC"));
    Tags.AddUnique(TEXT("Friendly"));
    Tags.AddUnique(VillageRebuildQuest::TagWildernessPerkins);

    UCapsuleComponent* Cap = GetCapsuleComponent();
    Cap->InitCapsuleSize(30.f, 84.f);
    Cap->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Cap->SetCollisionResponseToAllChannels(ECR_Ignore);
    Cap->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    Cap->SetCanEverAffectNavigation(false);

    if (auto* Move = GetCharacterMovement())
    {
        Move->GravityScale = 0.f;
        Move->DefaultLandMovementMode = MOVE_None;
        Move->SetMovementMode(MOVE_None);
        Move->SetComponentTickEnabled(false);
    }

    USkeletalMeshComponent* Body = GetMesh();
    Body->SetRelativeLocation(FVector(0.f, 0.f, -84.f));
    Body->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
    Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Body->SetCanEverAffectNavigation(false);
    Body->bAffectDistanceFieldLighting = false;
    Body->bVisibleInRayTracing = false;
    Body->bReceivesDecals = false;
    Body->bEnableUpdateRateOptimizations = true;
    Body->SetCullDistance(8500.f);
    Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;

    HeadMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("StablemasterHead"));
    HeadMesh->SetupAttachment(Body);
    HeadMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    HeadMesh->SetCanEverAffectNavigation(false);
    HeadMesh->bAffectDistanceFieldLighting = false;
    HeadMesh->bVisibleInRayTracing = false;
    HeadMesh->bReceivesDecals = false;
    HeadMesh->SetCullDistance(6500.f);

    BowRoot = CreateDefaultSubobject<USceneComponent>(TEXT("BowRoot"));
    BowRoot->SetupAttachment(Body);

    BowMesh = CreateDefaultSubobject<UBowFlexMeshComponent>(TEXT("HighlandLongbow"));
    BowMesh->SetupAttachment(BowRoot);
    BowMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    BowMesh->SetCanEverAffectNavigation(false);
    BowMesh->bAffectDistanceFieldLighting = false;
    BowMesh->bVisibleInRayTracing = false;
    BowMesh->bReceivesDecals = false;
    BowMesh->SetCullDistance(6500.f);

    auto MakeBowPart = [&](const TCHAR* Name) -> UStaticMeshComponent*
    {
        auto* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
        C->SetupAttachment(BowRoot);
        C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        C->SetCanEverAffectNavigation(false);
        C->bAffectDistanceFieldLighting = false;
        C->bVisibleInRayTracing = false;
        C->bReceivesDecals = false;
        C->SetCastShadow(false);
        C->SetCullDistance(5500.f);
        return C;
    };
    BowGripMesh     = MakeBowPart(TEXT("BowGripMesh"));
    BowRestMesh     = MakeBowPart(TEXT("BowRestMesh"));
    BowStringUpper  = MakeBowPart(TEXT("BowStringUpper"));
    BowStringLower  = MakeBowPart(TEXT("BowStringLower"));
    NockedArrowMesh = MakeBowPart(TEXT("NockedArrow"));
    NockedArrowMesh->SetVisibility(false);
}

void AVillageStablemasterMounted::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
    if (!bIncludeVisuals) return;
    Out.AddUnique(FSoftObjectPath(PerkinsMountedAssets::BodyMeshPath));
    Out.AddUnique(FSoftObjectPath(PerkinsMountedAssets::HeadMeshPath));
    Out.AddUnique(FSoftObjectPath(PerkinsMountedAssets::BowMeshPath));
    Out.AddUnique(FSoftObjectPath(PerkinsMountedAssets::BowGripPath));
    Out.AddUnique(FSoftObjectPath(PerkinsMountedAssets::BowRestPath));
    Out.AddUnique(FSoftObjectPath(PerkinsMountedAssets::BowStringMat));
    Out.AddUnique(FSoftObjectPath(PerkinsMountedAssets::ArrowMeshPath));
    Out.AddUnique(FSoftObjectPath(PerkinsMountedAssets::DrawSoundPath));
    Out.AddUnique(FSoftObjectPath(PerkinsMountedAssets::FireSoundPath));
}

void AVillageStablemasterMounted::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AVillageStablemasterMounted, MountedHorse);
    DOREPLIFETIME(AVillageStablemasterMounted, EncounterState);
    DOREPLIFETIME(AVillageStablemasterMounted, ReplicatedAimYawWorld);
    DOREPLIFETIME(AVillageStablemasterMounted, ReplicatedAimPitchDeg);
    DOREPLIFETIME(AVillageStablemasterMounted, ReplicatedCyclePhase);
}

void AVillageStablemasterMounted::EnsureVisualsLoaded()
{
    if (bVisualsLoaded || GetNetMode() == NM_DedicatedServer) return;
    bVisualsLoaded = true;

    if (USkeletalMesh* BodySM = LoadObject<USkeletalMesh>(nullptr, PerkinsMountedAssets::BodyMeshPath))
    {
        GetMesh()->SetSkeletalMeshAsset(BodySM);
        GetMesh()->SetAnimationMode(EAnimationMode::AnimationBlueprint);
        GetMesh()->SetAnimInstanceClass(UVillageStablemasterMountedAnimInstance::StaticClass());
    }
    if (USkeletalMesh* HeadSM = LoadObject<USkeletalMesh>(nullptr, PerkinsMountedAssets::HeadMeshPath))
    {
        HeadMesh->SetSkeletalMeshAsset(HeadSM);
        HeadMesh->SetLeaderPoseComponent(GetMesh());
    }
    if (USkeletalMesh* BowSM = LoadObject<USkeletalMesh>(nullptr, PerkinsMountedAssets::BowMeshPath))
    {
        BowMesh->SetFlexMesh(BowSM);
    }
    if (UStaticMesh* GripSM = LoadObject<UStaticMesh>(nullptr, PerkinsMountedAssets::BowGripPath))
    {
        BowGripMesh->SetStaticMesh(GripSM);
    }
    if (UStaticMesh* RestSM = LoadObject<UStaticMesh>(nullptr, PerkinsMountedAssets::BowRestPath))
    {
        BowRestMesh->SetStaticMesh(RestSM);
    }
    UStaticMesh* CylSM = LoadObject<UStaticMesh>(nullptr, PerkinsMountedAssets::UnitCylinderSM);
    UMaterialInterface* StrMat = LoadObject<UMaterialInterface>(nullptr, PerkinsMountedAssets::BowStringMat);
    for (UStaticMeshComponent* Str : { BowStringUpper.Get(), BowStringLower.Get() })
    {
        if (Str)
        {
            if (CylSM) Str->SetStaticMesh(CylSM);
            if (StrMat) Str->SetMaterial(0, StrMat);
            Str->SetCastShadow(false);
        }
    }
    if (UStaticMesh* ArrowSM = LoadObject<UStaticMesh>(nullptr, PerkinsMountedAssets::ArrowMeshPath))
    {
        NockedArrowMesh->SetStaticMesh(ArrowSM);
    }
    BowDrawSound = LoadObject<USoundBase>(nullptr, PerkinsMountedAssets::DrawSoundPath);
    BowReleaseSound = LoadObject<USoundBase>(nullptr, PerkinsMountedAssets::FireSoundPath);
}

void AVillageStablemasterMounted::BeginPlay()
{
    Super::BeginPlay();
    if (GetNetMode() == NM_DedicatedServer)
    {
        if (GetMesh()) GetMesh()->SetComponentTickEnabled(false);
        if (HeadMesh) HeadMesh->SetComponentTickEnabled(false);
        return;
    }
    EnsureVisualsLoaded();
}

void AVillageStablemasterMounted::SetRodBetween(UStaticMeshComponent* Rod, const FVector& A, const FVector& B, float RadiusCm) const
{
    if (!Rod) return;
    const FVector Delta = B - A;
    const double Len = Delta.Size();
    if (Len < 0.2)
    {
        Rod->SetVisibility(false);
        return;
    }
    const FQuat Rot = FQuat::FindBetweenNormals(FVector::UpVector, Delta / Len);
    Rod->SetRelativeLocationAndRotation((A + B) * 0.5, Rot.Rotator());
    Rod->SetRelativeScale3D(FVector(RadiusCm / 50.0, RadiusCm / 50.0, Len / 100.0));
    Rod->SetVisibility(true);
}

FTransform AVillageStablemasterMounted::ComputeBowInLeftHandTransform() const
{
    const USkeletalMesh* BodySK = GetMesh() ? GetMesh()->GetSkeletalMeshAsset() : nullptr;
    if (!BodySK) return FTransform::Identity;
    const FReferenceSkeleton& Ref = BodySK->GetRefSkeleton();
    const int32 LH = Ref.FindBoneIndex(TEXT("LeftHand"));
    const int32 M1 = Ref.FindBoneIndex(TEXT("middle_01_l"));
    const int32 I1 = Ref.FindBoneIndex(TEXT("index_01_l"));
    const int32 P1 = Ref.FindBoneIndex(TEXT("pinky_01_l"));
    if (LH == INDEX_NONE || M1 == INDEX_NONE || I1 == INDEX_NONE || P1 == INDEX_NONE)
    {
        return FTransform::Identity;
    }
    TArray<FTransform> CS = Ref.GetRefBonePose();
    for (int32 i = 0; i < CS.Num(); ++i)
    {
        const int32 P = Ref.GetParentIndex(i);
        if (P != INDEX_NONE) CS[i] = CS[i] * CS[P];
    }
    const FTransform& HandT = CS[LH];
    const FVector PHand = HandT.GetLocation();
    const FVector EFwd  = (CS[M1].GetLocation() - PHand).GetSafeNormal();
    const FVector ERad  = FVector::VectorPlaneProject(CS[I1].GetLocation() - CS[P1].GetLocation(), EFwd).GetSafeNormal();
    const FVector EPalm = FVector::CrossProduct(ERad, EFwd).GetSafeNormal();
    const FQuat BaseBowCS = FRotationMatrix::MakeFromXZ(EFwd, ERad).ToQuat();
    const FQuat TweakCS = (FQuat(ERad, FMath::DegreesToRadians(-12.0)) * FQuat(EPalm, FMath::DegreesToRadians(-11.0))).GetNormalized();
    const FTransform BowRefCS((TweakCS * BaseBowCS).GetNormalized(), PHand + EFwd * 6.10 + EPalm * 5.35 + ERad * (-1.50));
    FTransform Out = BowRefCS.GetRelativeTransform(HandT);
    Out.SetScale3D(FVector::OneVector);
    return Out;
}

void AVillageStablemasterMounted::UpdateBowAndStringPresentation(float DrawAlpha, float AimWeight, bool bShowNockedArrow)
{
    if (!BowRoot || !BowMesh || !GetMesh()) return;

    if (!bCachedBowInLeftHand)
    {
        CachedBowInLeftHand = ComputeBowInLeftHandTransform();
        bCachedBowInLeftHand = true;
    }

    FVector HandRHookWorld = GetMesh()->GetSocketLocation(TEXT("RightHand"));
    if (GetMesh()->DoesSocketExist(TEXT("index_03_r")) && GetMesh()->DoesSocketExist(TEXT("middle_03_r")))
    {
        const FVector PipMid = 0.5 * (GetMesh()->GetSocketLocation(TEXT("index_02_r")) + GetMesh()->GetSocketLocation(TEXT("middle_02_r")));
        const FVector DipMid = 0.5 * (GetMesh()->GetSocketLocation(TEXT("index_03_r")) + GetMesh()->GetSocketLocation(TEXT("middle_03_r")));
        // Exact concave inner crook between PIP and DIP of the Mediterranean index/middle string-hook fingers
        HandRHookWorld = FMath::Lerp(PipMid, DipMid, 0.72f);
    }
    else if (GetMesh()->DoesSocketExist(TEXT("middle_02_r")))
    {
        HandRHookWorld = 0.5 * (GetMesh()->GetSocketLocation(TEXT("index_02_r")) + GetMesh()->GetSocketLocation(TEXT("middle_02_r")));
    }

    const FRotator AimWorldRot(FMath::Clamp(SmoothedAimPitch, -30.f, 30.f), GetActorRotation().Yaw + SmoothedAimYawLocal, 0.f);
    const FVector AimFwd = AimWorldRot.Vector();
    const FVector AimRight = FVector::CrossProduct(FVector::UpVector, AimFwd).GetSafeNormal();

    // Rigid LeftHand -> BowRoot contract matching our Blender BVHTree 0-clip fit identically in Combat & Calm!
    FTransform LeftHandWorld = GetMesh()->GetSocketTransform(TEXT("LeftHand"), RTS_World);
    LeftHandWorld.SetScale3D(FVector::OneVector);
    const FTransform BowWorld = CachedBowInLeftHand * LeftHandWorld;
    BowRoot->SetWorldTransform(BowWorld);

    // Compute exact bowstring nock position in BowRoot space: locked directly into the inner crook of hooked Index/Middle fingers!
    FVector NockLocal = PerkinsMountedAssets::BraceNockCm;
    if (AimWeight > 0.35f && DrawAlpha > 0.02f)
    {
        const FVector IdealNock = FMath::Lerp(PerkinsMountedAssets::BraceNockCm, PerkinsMountedAssets::DrawAnchorCm, FMath::Clamp(DrawAlpha, 0.f, 1.f));
        // Nudge 0.4 cm inward toward palm/bowstring crease so string seats cleanly inside the finger pads without clipping knuckles
        const FVector HookPadWorld = HandRHookWorld - AimRight * 0.4;
        const FVector HandRLocal = BowWorld.InverseTransformPosition(HookPadWorld);
        const FVector ClampedHand(
            FMath::Clamp(HandRLocal.X, PerkinsMountedAssets::DrawAnchorCm.X - 6.0, PerkinsMountedAssets::BraceNockCm.X),
            FMath::Clamp(HandRLocal.Y, -3.5, 3.5),
            FMath::Clamp(HandRLocal.Z, PerkinsMountedAssets::BraceNockCm.Z - 4.5, PerkinsMountedAssets::BraceNockCm.Z + 4.5));
        const float TrackAlpha = FMath::GetMappedRangeValueClamped(FVector2D(0.05f, 0.30f), FVector2D(0.0f, 1.0f), DrawAlpha);
        NockLocal = FMath::Lerp(IdealNock, ClampedHand, TrackAlpha);
    }

    FVector UpperTip = PerkinsMountedAssets::UpperTipCm;
    FVector LowerTip = PerkinsMountedAssets::LowerTipCm;
    BowMesh->ApplyStringLoad(NockLocal, PerkinsMountedAssets::BraceNockCm, 1.15f);
    BowMesh->Tips(UpperTip, LowerTip);

    SetRodBetween(BowStringUpper, UpperTip, NockLocal, PerkinsMountedAssets::StringRadiusCm);
    SetRodBetween(BowStringLower, LowerTip, NockLocal, PerkinsMountedAssets::StringRadiusCm);

    if (bShowNockedArrow && NockedArrowMesh && NockedArrowMesh->GetStaticMesh())
    {
        const FVector Axis = (PerkinsMountedAssets::ArrowRestCm - NockLocal).GetSafeNormal();
        AArtisanDefenseArrow::FitWoodArrow(*NockedArrowMesh, NockLocal, NockLocal + Axis * PerkinsMountedAssets::ArrowLengthCm);
        NockedArrowMesh->SetVisibility(true);
    }
    else if (NockedArrowMesh)
    {
        NockedArrowMesh->SetVisibility(false);
    }
}

void AVillageStablemasterMounted::ApplyEditorPreviewPose(
    AStableRidingHorse* InHorse, float InDrawAlpha, float InAimYawWorld, float InAimPitchDeg, float InAimWeight)
{
    EnsureVisualsLoaded();
    MountedHorse = InHorse;
    EncounterState = (InAimWeight > 0.5f) ? EPerkinsEncounterState::Combat : EPerkinsEncounterState::PostCombatDialogue;
    ReplicatedAimYawWorld = InAimYawWorld;
    ReplicatedAimPitchDeg = InAimPitchDeg;
    SmoothedAimWeight = FMath::Clamp(InAimWeight, 0.f, 1.f);

    if (IsValid(InHorse))
    {
        UpdateMountedPlacement(0.016f);
    }
    SmoothedAimYawLocal = FMath::Clamp(FMath::FindDeltaAngleDegrees(GetActorRotation().Yaw, InAimYawWorld), -62.f, 62.f);
    SmoothedAimPitch = FMath::Clamp(InAimPitchDeg, -30.f, 30.f);

    if (!GetMesh()->GetAnimInstance())
    {
        GetMesh()->InitAnim(true);
    }
    if (auto* Anim = Cast<UVillageStablemasterMountedAnimInstance>(GetMesh()->GetAnimInstance()))
    {
        bool bHasContacts = false;
        FVector SaddleCS(0.0, 0.0, 92.0), StirrupLCS(28.0, 10.0, 32.0), StirrupRCS(-28.0, 10.0, 32.0);
        if (IsValid(InHorse))
        {
            const FTransform MeshToWorld = GetMesh()->GetComponentTransform();
            const FQuat Tilt = InHorse->GroundTilt();
            const FVector SeatWorld = InHorse->Saddle() + Tilt.RotateVector(InHorse->GetActorForwardVector()) * 2.5f + Tilt.GetUpVector() * 9.0f;
            SaddleCS   = MeshToWorld.InverseTransformPosition(SeatWorld);
            StirrupLCS = MeshToWorld.InverseTransformPosition(InHorse->Stirrup(true));
            StirrupRCS = MeshToWorld.InverseTransformPosition(InHorse->Stirrup(false));
            bHasContacts = true;
        }
        Anim->SetMountedInputs(bHasContacts, SaddleCS, StirrupLCS, StirrupRCS,
            SmoothedAimYawLocal, SmoothedAimPitch, FMath::Clamp(InDrawAlpha, 0.f, 1.f), 0.f, SmoothedAimWeight);
        GetMesh()->TickAnimation(0.033f, false);
        GetMesh()->RefreshBoneTransforms();
        GetMesh()->RefreshFollowerComponents();
        if (HeadMesh)
        {
            HeadMesh->RefreshBoneTransforms();
        }
    }
    UpdateBowAndStringPresentation(FMath::Clamp(InDrawAlpha, 0.f, 1.f), SmoothedAimWeight, SmoothedAimWeight > 0.5f);
}

void AVillageStablemasterMounted::BindMountedHorse(AStableRidingHorse* InHorse)
{
    MountedHorse = InHorse;
    if (IsValid(InHorse))
    {
        UpdateMountedPlacement(0.016f);
        ForceNetUpdate();
    }
}

void AVillageStablemasterMounted::SetEncounterStateAuthority(EPerkinsEncounterState NextState)
{
    if (!HasAuthority() || EncounterState == NextState) return;
    EncounterState = NextState;
    if (NextState == EPerkinsEncounterState::Combat)
    {
        ShotCycleTime = 0.25f;
        bShotFiredThisCycle = false;
        bDrawSoundPlayedThisCycle = false;
    }
    ForceNetUpdate();
}

void AVillageStablemasterMounted::SetCombatTargetsAuthority(AActor* InWitch, AActor* InFleshHand)
{
    TargetWitch = InWitch;
    TargetFleshHand = InFleshHand;
}

AActor* AVillageStablemasterMounted::PickActiveTargetAuthority() const
{
    auto IsAliveMonster = [](AActor* A) -> bool
    {
        if (!IsValid(A) || A->IsActorBeingDestroyed()) return false;
        if (const auto* Witch = Cast<AWitchMonster>(A)) return Witch->Health > 0.f && Witch->State != ENurseState::Dead;
        if (const auto* Hand = Cast<AFleshHandMonster>(A)) return !Hand->Dead();
        return false;
    };

    AActor* Witch = TargetWitch.Get();
    AActor* Hand  = TargetFleshHand.Get();
    const bool bWitchAlive = IsAliveMonster(Witch);
    const bool bHandAlive  = IsAliveMonster(Hand);
    if (bWitchAlive && bHandAlive)
    {
        const double DW = FVector::DistSquared(GetActorLocation(), Witch->GetActorLocation());
        const double DH = FVector::DistSquared(GetActorLocation(), Hand->GetActorLocation());
        return (DW <= DH) ? Witch : Hand;
    }
    if (bWitchAlive) return Witch;
    if (bHandAlive)  return Hand;
    return nullptr;
}

void AVillageStablemasterMounted::UpdateMountedPlacement(float DeltaSeconds)
{
    AStableRidingHorse* Horse = MountedHorse.Get();
    if (!IsValid(Horse)) return;

    const FQuat Tilt = Horse->GroundTilt();
    const FVector SeatUp  = Tilt.GetUpVector();
    const FVector SeatFwd = Tilt.RotateVector(Horse->GetActorForwardVector());
    const FVector SeatWorld = Horse->Saddle() + SeatFwd * 2.5f + SeatUp * 9.0f;

    // On authority during combat, gently turn the horse so target stays inside natural waist-aim cone.
    if (HasAuthority() && EncounterState == EPerkinsEncounterState::Combat)
    {
        const float HorseYaw = Horse->GetActorRotation().Yaw;
        const float DeltaYaw = FMath::FindDeltaAngleDegrees(HorseYaw, ReplicatedAimYawWorld);
        if (FMath::Abs(DeltaYaw) > 36.f && DeltaSeconds > 0.f)
        {
            const float Step = FMath::Clamp(DeltaYaw, -55.f * DeltaSeconds, 55.f * DeltaSeconds);
            Horse->SetActorRotation(FRotator(0.f, HorseYaw + Step, 0.f));
        }
    }

    const FRotator SeatRot(0.f, Horse->GetActorRotation().Yaw, 0.f);
    if (FVector::DistSquared(GetActorLocation(), SeatWorld) > 0.01
        || FMath::Abs(FMath::FindDeltaAngleDegrees(GetActorRotation().Yaw, SeatRot.Yaw)) > 0.05f)
    {
        SetActorLocationAndRotation(SeatWorld, SeatRot, false, nullptr, ETeleportType::TeleportPhysics);
    }
}

void AVillageStablemasterMounted::TickAuthorityCombat(float DeltaSeconds)
{
    if (!HasAuthority()) return;

    if (EncounterState == EPerkinsEncounterState::Combat)
    {
        AActor* Target = PickActiveTargetAuthority();
        if (Target)
        {
            const FVector From = GetActorLocation() + FVector(0.0, 0.0, 48.0);
            const FVector AimPt = Target->GetActorLocation() + FVector(0.0, 0.0, 62.0);
            const FRotator AimRot = (AimPt - From).Rotation();
            ReplicatedAimYawWorld = AimRot.Yaw;
            ReplicatedAimPitchDeg = FMath::Clamp(AimRot.Pitch, -28.f, 28.f);

            ShotCycleTime += DeltaSeconds;
            if (ShotCycleTime >= PerkinsMountedAssets::CycleDurationSec)
            {
                ShotCycleTime -= PerkinsMountedAssets::CycleDurationSec;
                bShotFiredThisCycle = false;
                bDrawSoundPlayedThisCycle = false;
            }
            const float Frac = FMath::Clamp(ShotCycleTime / PerkinsMountedAssets::CycleDurationSec, 0.f, 1.f);
            ReplicatedCyclePhase = Frac;

            if (!bShotFiredThisCycle && Frac >= PerkinsMountedAssets::HoldEndFrac)
            {
                bShotFiredThisCycle = true;
                const FVector Muzzle = From + AimRot.Vector() * 72.0;
                MulticastFireVisualArrow(Muzzle, AimPt);
                const float TravelSec = FMath::Clamp(
                    static_cast<float>(FVector::Distance(Muzzle, AimPt) / PerkinsMountedAssets::ArrowSpeedCmS), 0.05f, 0.65f);
                TWeakObjectPtr<AVillageStablemasterMounted> WeakSelf(this);
                TWeakObjectPtr<AActor> WeakTarget(Target);
                FTimerHandle HitTimer;
                GetWorldTimerManager().SetTimer(HitTimer, [WeakSelf, WeakTarget, Muzzle]()
                {
                    if (AVillageStablemasterMounted* Self = WeakSelf.Get(); IsValid(Self))
                    {
                        Self->DeliverNonLethalArrowDamageAuthority(WeakTarget, Muzzle);
                    }
                }, TravelSec, false);
            }
        }
        else
        {
            ReplicatedCyclePhase = 0.f;
        }
    }
    else if (EncounterState == EPerkinsEncounterState::PostCombatDialogue)
    {
        // Face the nearest player warmly during dialogue
        if (UWorld* World = GetWorld())
        {
            double BestD2 = DBL_MAX;
            APawn* Nearest = nullptr;
            for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
            {
                APawn* P = It->IsValid() ? It->Get()->GetPawn() : nullptr;
                if (!IsValid(P)) continue;
                const double D2 = FVector::DistSquared(GetActorLocation(), P->GetActorLocation());
                if (D2 < BestD2) { BestD2 = D2; Nearest = P; }
            }
            if (Nearest)
            {
                const FRotator Look = (Nearest->GetActorLocation() - GetActorLocation()).Rotation();
                ReplicatedAimYawWorld = Look.Yaw;
                ReplicatedAimPitchDeg = -4.f;
            }
        }
        ReplicatedCyclePhase = 0.f;
    }
}

void AVillageStablemasterMounted::DeliverNonLethalArrowDamageAuthority(TWeakObjectPtr<AActor> Victim, FVector HitOrigin)
{
    if (!HasAuthority()) return;
    AActor* Target = Victim.Get();
    if (!IsValid(Target) || Target->IsActorBeingDestroyed()) return;

    float CurHp = 0.f;
    float MaxHp = 0.f;
    if (const auto* Witch = Cast<AWitchMonster>(Target))
    {
        if (Witch->State == ENurseState::Dead) return;
        CurHp = Witch->Health;
        MaxHp = FMath::Max(1.f, Witch->MaxHealth);
    }
    else if (const auto* Hand = Cast<AFleshHandMonster>(Target))
    {
        if (Hand->Dead()) return;
        CurHp = Hand->Health;
        MaxHp = FMath::Max(1.f, Hand->MaxHealth);
    }
    else
    {
        return;
    }

    const float FloorHp = MaxHp * PerkinsMountedAssets::MinEnemyHpRatio;
    const float AllowedDamage = FMath::Min(PerkinsMountedAssets::ArrowDamage, FMath::Max(0.f, CurHp - FloorHp));
    if (AllowedDamage <= 0.1f) return;

    FPointDamageEvent Ev;
    Ev.Damage = AllowedDamage;
    Ev.ShotDirection = (Target->GetActorLocation() - HitOrigin).GetSafeNormal();
    Target->TakeDamage(AllowedDamage, Ev, nullptr, this);
}

void AVillageStablemasterMounted::MulticastFireVisualArrow_Implementation(FVector_NetQuantize StartLoc, FVector_NetQuantize EndLoc)
{
    if (GetNetMode() == NM_DedicatedServer) return;
    SpawnTransientFlyingArrow(GetWorld(), NockedArrowMesh ? NockedArrowMesh->GetStaticMesh() : nullptr, StartLoc, EndLoc);
    if (BowReleaseSound)
    {
        UGameplayStatics::PlaySoundAtLocation(this, BowReleaseSound, StartLoc, 0.82f, FMath::FRandRange(0.96f, 1.04f));
    }
}

void AVillageStablemasterMounted::TickPresentation(float DeltaSeconds)
{
    if (GetNetMode() == NM_DedicatedServer) return;

    const bool bCombat = (EncounterState == EPerkinsEncounterState::Combat);
    SmoothedAimWeight = FMath::FInterpTo(SmoothedAimWeight, bCombat ? 1.f : 0.f, DeltaSeconds, 5.5f);

    const float LocalYawTarget = FMath::Clamp(FMath::FindDeltaAngleDegrees(GetActorRotation().Yaw, ReplicatedAimYawWorld), -62.f, 62.f);
    SmoothedAimYawLocal = FMath::FInterpTo(SmoothedAimYawLocal, LocalYawTarget, DeltaSeconds, 7.5f);
    SmoothedAimPitch = FMath::FInterpTo(SmoothedAimPitch, ReplicatedAimPitchDeg, DeltaSeconds, 7.5f);

    float DrawAlpha = 0.f;
    float Recoil = 0.f;
    bool bShowNockedArrow = false;
    if (bCombat)
    {
        const float P = ReplicatedCyclePhase;
        if (P < PerkinsMountedAssets::NockEndFrac)
        {
            DrawAlpha = 0.f;
            bShowNockedArrow = (P > 0.08f);
        }
        else if (P < PerkinsMountedAssets::DrawEndFrac)
        {
            const float T = (P - PerkinsMountedAssets::NockEndFrac) / (PerkinsMountedAssets::DrawEndFrac - PerkinsMountedAssets::NockEndFrac);
            DrawAlpha = FMath::SmoothStep(0.f, 1.f, T);
            bShowNockedArrow = true;
            if (!bDrawSoundPlayedThisCycle && T > 0.1f && BowDrawSound)
            {
                bDrawSoundPlayedThisCycle = true;
                UGameplayStatics::PlaySoundAtLocation(this, BowDrawSound, GetActorLocation(), 0.55f);
            }
        }
        else if (P < PerkinsMountedAssets::HoldEndFrac)
        {
            DrawAlpha = 1.f;
            bShowNockedArrow = true;
        }
        else if (P < PerkinsMountedAssets::ReleaseEndFrac)
        {
            const float T = (P - PerkinsMountedAssets::HoldEndFrac) / (PerkinsMountedAssets::ReleaseEndFrac - PerkinsMountedAssets::HoldEndFrac);
            DrawAlpha = 1.f - T * 0.35f;
            Recoil = FMath::Sin(T * PI);
            bShowNockedArrow = false;
        }
        else
        {
            const float T = (P - PerkinsMountedAssets::ReleaseEndFrac) / FMath::Max(0.01f, 1.f - PerkinsMountedAssets::ReleaseEndFrac);
            DrawAlpha = FMath::Lerp(0.65f, 0.f, FMath::SmoothStep(0.f, 1.f, T));
            bShowNockedArrow = false;
            bDrawSoundPlayedThisCycle = false;
        }
    }
    if (auto* Anim = Cast<UVillageStablemasterMountedAnimInstance>(GetMesh()->GetAnimInstance()))
    {
        bool bHasContacts = false;
        FVector SaddleCS(0.0, 0.0, 92.0), StirrupLCS(28.0, 10.0, 32.0), StirrupRCS(-28.0, 10.0, 32.0);
        if (AStableRidingHorse* Horse = MountedHorse.Get(); IsValid(Horse))
        {
            const FTransform MeshToWorld = GetMesh()->GetComponentTransform();
            const FQuat Tilt = Horse->GroundTilt();
            const FVector SeatWorld = Horse->Saddle() + Tilt.RotateVector(Horse->GetActorForwardVector()) * 2.5f + Tilt.GetUpVector() * 9.0f;
            SaddleCS   = MeshToWorld.InverseTransformPosition(SeatWorld);
            StirrupLCS = MeshToWorld.InverseTransformPosition(Horse->Stirrup(true));
            StirrupRCS = MeshToWorld.InverseTransformPosition(Horse->Stirrup(false));
            bHasContacts = true;
        }
        Anim->SetMountedInputs(bHasContacts, SaddleCS, StirrupLCS, StirrupRCS,
            SmoothedAimYawLocal, SmoothedAimPitch, DrawAlpha, Recoil, SmoothedAimWeight);
    }
    UpdateBowAndStringPresentation(DrawAlpha, SmoothedAimWeight, bShowNockedArrow);
}

void AVillageStablemasterMounted::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    UpdateMountedPlacement(DeltaSeconds);
    TickAuthorityCombat(DeltaSeconds);
    TickPresentation(DeltaSeconds);
}
