#include "VillageStablemasterMounted.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "ArtisanDefenseArrow.h"
#include "../Movement/StableRidingHorse.h"
#include "../Monsters/WitchMonster.h"
#include "../Monsters/FleshHandMonster.h"
#include "../Monsters/MonsterTargeting.h"
#include "../Tasks/VillageRebuildQuestTypes.h"
#include "../Weapons/Bow/BowFlexMeshComponent.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"
#include "AnimationRuntime.h"
#include "BonePose.h"
#include "Components/CapsuleComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "../WorldGeneration/VillagePresentationView.h"
#include "../WorldGeneration/OutpostLifecycle.h"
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
    // Finger-rigged R8 body + LikenessR6 head
    constexpr const TCHAR* BodyMeshPath   = TEXT("/Game/WorldGeneration/TemperateHills/VillageStable/StablemasterHandsR8/Meshes/SK_Stablemaster_Body_R8.SK_Stablemaster_Body_R8");
    inline bool IsDedicatedServerActor(const AActor* Actor)
    {
        if (IsRunningDedicatedServer()) return true;
        if (!Actor) return false;
        if (Actor->GetNetMode() == NM_DedicatedServer) return true;
        if (const UGameInstance* GI = Actor->GetGameInstance())
        {
            if (GI->IsDedicatedServerInstance()) return true;
        }
        return false;
    }
    constexpr const TCHAR* HeadMeshPath   = TEXT("/Game/WorldGeneration/TemperateHills/VillageStable/StablemasterLikenessR6/Meshes/SK_Stablemaster_FaceR6.SK_Stablemaster_FaceR6");

    // Perkins's own standalone copied 3P archery animations (SK_Stablemaster_Body_R8_Skeleton; zero player cross-reference)
    constexpr const TCHAR* AnimCarryPath   = TEXT("/Game/WorldGeneration/TemperateHills/VillageStable/StablemasterHandsR8/Animations/A_Perkins_Bow_Carry.A_Perkins_Bow_Carry");
    constexpr const TCHAR* AnimReadyPath   = TEXT("/Game/WorldGeneration/TemperateHills/VillageStable/StablemasterHandsR8/Animations/A_Perkins_Bow_Ready.A_Perkins_Bow_Ready");
    constexpr const TCHAR* AnimDrawPath    = TEXT("/Game/WorldGeneration/TemperateHills/VillageStable/StablemasterHandsR8/Animations/A_Perkins_Bow_Draw.A_Perkins_Bow_Draw");
    constexpr const TCHAR* AnimHoldPath    = TEXT("/Game/WorldGeneration/TemperateHills/VillageStable/StablemasterHandsR8/Animations/A_Perkins_Bow_Hold.A_Perkins_Bow_Hold");
    constexpr const TCHAR* AnimReleasePath = TEXT("/Game/WorldGeneration/TemperateHills/VillageStable/StablemasterHandsR8/Animations/A_Perkins_Bow_Release.A_Perkins_Bow_Release");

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
    constexpr float ReleaseEndFrac   = 0.94f; // 2.68 s (full follow-through)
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
}

UAnimSequence* FPerkinsMountedAnimProxy::ResolveClip(EPerkinsBowClipSlot Slot) const
{
    const int32 Idx = static_cast<int32>(Slot);
    if (Idx >= 0 && Idx < static_cast<int32>(EPerkinsBowClipSlot::Count))
    {
        if (UAnimSequence* Seq = BowClips[Idx].Get())
        {
            return Seq;
        }
    }
    return BowClips[static_cast<int32>(EPerkinsBowClipSlot::Carry)].Get();
}

void FPerkinsMountedAnimProxy::PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds)
{
    FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);
    const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.1f);
    BreathTime += Dt;

    if (const auto* Anim = Cast<UVillageStablemasterMountedAnimInstance>(InAnimInstance))
    {
        BowClips[static_cast<int32>(EPerkinsBowClipSlot::Carry)]   = Anim->ClipCarry;
        BowClips[static_cast<int32>(EPerkinsBowClipSlot::Ready)]   = Anim->ClipReady;
        BowClips[static_cast<int32>(EPerkinsBowClipSlot::Draw)]    = Anim->ClipDraw;
        BowClips[static_cast<int32>(EPerkinsBowClipSlot::Hold)]    = Anim->ClipHold;
        BowClips[static_cast<int32>(EPerkinsBowClipSlot::Release)] = Anim->ClipRelease;

        bHasHorseContacts = Anim->bInputHasHorseContacts;
        SaddleCS          = Anim->InputSaddleCS;
        StirrupLCS        = Anim->InputStirrupLCS;
        StirrupRCS        = Anim->InputStirrupRCS;
        AimYawLocalDeg    = Anim->InputAimYawLocalDeg;
        AimPitchDeg       = Anim->InputAimPitchDeg;
        DrawAlpha         = Anim->InputDrawAlpha;
        ReleasePhase      = Anim->InputReleasePhase;
        AimWeight         = Anim->InputAimWeight;
    }

    // Select active standalone Perkins bow clip slot & normalized playback clock
    EPerkinsBowClipSlot DesiredSlot = EPerkinsBowClipSlot::Carry;
    float DesiredTime = 0.f;

    if (AimWeight < 0.25f)
    {
        DesiredSlot = EPerkinsBowClipSlot::Carry;
        if (UAnimSequence* CarryClip = ResolveClip(EPerkinsBowClipSlot::Carry))
        {
            const float Len = FMath::Max(0.01f, CarryClip->GetPlayLength());
            DesiredTime = FMath::Fmod(BreathTime, Len);
        }
    }
    else if (ReleasePhase > 0.005f)
    {
        DesiredSlot = EPerkinsBowClipSlot::Release;
        if (UAnimSequence* RelClip = ResolveClip(EPerkinsBowClipSlot::Release))
        {
            // Keep combat follow-through in frames [0..9] (0..45% of Release) so the bow stays raised on target
            // instead of dropping to hip-carry and whipping 160 deg back up between consecutive shots.
            DesiredTime = FMath::Clamp(ReleasePhase, 0.f, 1.f) * 0.45f * RelClip->GetPlayLength();
        }
    }
    else if (DrawAlpha >= 0.99f)
    {
        DesiredSlot = EPerkinsBowClipSlot::Hold;
        if (UAnimSequence* HoldClip = ResolveClip(EPerkinsBowClipSlot::Hold))
        {
            const float Len = FMath::Max(0.01f, HoldClip->GetPlayLength());
            DesiredTime = FMath::Fmod(BreathTime, Len);
        }
    }
    else if (DrawAlpha > 0.01f)
    {
        DesiredSlot = EPerkinsBowClipSlot::Draw;
        if (UAnimSequence* DrawClip = ResolveClip(EPerkinsBowClipSlot::Draw))
        {
            // Skip initial 0..30% forward-hunch lead-in so mounted Perkins stays upright from Ready -> Draw -> Hold
            const float MappedAlpha = FMath::Lerp(0.30f, 1.f, FMath::Clamp(DrawAlpha, 0.f, 1.f));
            DesiredTime = MappedAlpha * DrawClip->GetPlayLength();
        }
    }
    else
    {
        // Use upright Draw@30% as Ready stance when Draw clip is available (exact 0.000 cm seam into Draw)
        if (UAnimSequence* DrawClip = ResolveClip(EPerkinsBowClipSlot::Draw))
        {
            DesiredSlot = EPerkinsBowClipSlot::Draw;
            DesiredTime = 0.30f * DrawClip->GetPlayLength();
        }
        else
        {
            DesiredSlot = EPerkinsBowClipSlot::Ready;
            DesiredTime = 0.f;
        }
    }

    if (DesiredSlot != ActiveSlot)
    {
        PrevSlot = ActiveSlot;
        PrevClipTime = ActiveClipTime;
        ActiveSlot = DesiredSlot;
        // Smooth transition when raising/lowering bow (Carry <-> Ready) or recovering Release -> Ready (Draw@30%)
        const bool bCarryTransition = (PrevSlot == EPerkinsBowClipSlot::Carry || ActiveSlot == EPerkinsBowClipSlot::Carry
            || (PrevSlot == EPerkinsBowClipSlot::Release
                && (ActiveSlot == EPerkinsBowClipSlot::Ready || ActiveSlot == EPerkinsBowClipSlot::Draw)));
        SlotBlendDuration = bCarryTransition ? 0.22f : 0.08f;
        SlotBlendAlpha = 0.f;
    }
    ActiveClipTime = DesiredTime;
    if (SlotBlendAlpha < 1.f)
    {
        SlotBlendAlpha = FMath::Min(1.f, SlotBlendAlpha + Dt / FMath::Max(0.02f, SlotBlendDuration));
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
        const FQuat JointDelta = Joint.GetRotation() * JointBeforeRot.Inverse();
        Tip.SetRotation((JointDelta * TipBeforeRot).GetNormalized());
    }

    TArray<FBoneTransform, TInlineAllocator<3>> Changes;
    Changes.Emplace(R, Root);
    Changes.Emplace(J, Joint);
    Changes.Emplace(E, Tip);
    Pose.LocalBlendCSBoneTransforms(Changes, Weight);
}

bool FPerkinsMountedAnimProxy::Evaluate(FPoseContext& Output)
{
    Output.ResetToRefPose();
    const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
    if (!Hips.IsValidToEvaluate(Bones)) return true;

    // 1. Evaluate Perkins's standalone copied 3P archery animation (A_Perkins_Bow_{Carry,Ready,Draw,Hold,Release})
    //    with smooth crossfade between phases.
    UAnimSequence* CurClip = ResolveClip(ActiveSlot);
    if (CurClip)
    {
        FAnimationPoseData CurData(Output);
        CurClip->GetAnimationPose(CurData, FAnimExtractContext(double(ActiveClipTime), false));

        if (SlotBlendAlpha < 0.999f)
        {
            UAnimSequence* PrevClip = ResolveClip(PrevSlot);
            if (PrevClip && PrevClip != CurClip)
            {
                FCompactPose PrevPose;
                FBlendedCurve PrevCurve;
                UE::Anim::FStackAttributeContainer PrevAttrs;
                PrevPose.SetBoneContainer(&Bones);
                PrevCurve.InitFrom(Output.Curve);
                FAnimationPoseData PrevData(PrevPose, PrevCurve, PrevAttrs);
                PrevClip->GetAnimationPose(PrevData, FAnimExtractContext(double(PrevClipTime), false));

                const float SmoothAlpha = FMath::SmoothStep(0.f, 1.f, SlotBlendAlpha);
                FCompactPose BlendedPose;
                FBlendedCurve BlendedCurve;
                UE::Anim::FStackAttributeContainer BlendedAttrs;
                BlendedPose.SetBoneContainer(&Bones);
                BlendedCurve.InitFrom(Output.Curve);
                FAnimationPoseData BlendedData(BlendedPose, BlendedCurve, BlendedAttrs);

                FAnimationRuntime::BlendTwoPosesTogether(CurData, PrevData, SmoothAlpha, BlendedData);
                Output.Pose.MoveBonesFrom(BlendedPose);
                Output.Curve.MoveFrom(BlendedCurve);
                Output.CustomAttributes.MoveFrom(BlendedAttrs);
            }
        }
    }

    FCSPose<FCompactPose> CS;
    CS.InitPose(Output.Pose);

    // 2. Seat pelvis squarely on top of the horse saddle with gentle equestrian breathing settle.
    const FCompactPoseBoneIndex HipsIdx = Hips.GetCompactPoseIndex(Bones);
    FTransform HipsT = CS.GetComponentSpaceTransform(HipsIdx);
    const float Breath = FMath::Sin(BreathTime * 2.1f);
    const FVector TargetHipsLoc = bHasHorseContacts
        ? (SaddleCS + FVector(0.0, 1.5, 9.5 + 0.55 * Breath))
        : FVector(0.0, 0.0, 96.0 + 0.55 * Breath);
    HipsT.SetLocation(TargetHipsLoc);
    // Keep pelvis upright on saddle (the copied archery clips already include authentic upper-torso posture!)
    const FQuat LeanQ(FVector(1.0, 0.0, 0.0), FMath::DegreesToRadians(-3.5f));
    HipsT.SetRotation((LeanQ * HipsT.GetRotation()).GetNormalized());
    {
        TArray<FBoneTransform, TInlineAllocator<1>> RootChange;
        RootChange.Emplace(HipsIdx, HipsT);
        CS.LocalBlendCSBoneTransforms(RootChange, 1.f);
    }

    // 3. Leg IK: clear thighs cleanly outside saddle flaps and plant riding boots squarely on stirrup treads.
    const FVector DefaultStirrupL = TargetHipsLoc + FVector(30.0, 10.0, -58.0);
    const FVector DefaultStirrupR = TargetHipsLoc + FVector(-30.0, 10.0, -58.0);
    const FVector GoalFootL = bHasHorseContacts ? (StirrupLCS + FVector(2.0, 1.5, 6.0)) : DefaultStirrupL;
    const FVector GoalFootR = bHasHorseContacts ? (StirrupRCS + FVector(-2.0, 1.5, 6.0)) : DefaultStirrupR;
    const FVector PoleKneeL = TargetHipsLoc + FVector(40.0, 44.0, -8.0);
    const FVector PoleKneeR = TargetHipsLoc + FVector(-40.0, 44.0, -8.0);

    SolveChain2Bone(CS, LeftFoot, GoalFootL, PoleKneeL, 1.f);
    SolveChain2Bone(CS, RightFoot, GoalFootR, PoleKneeR, 1.f);

    // 4. Aim upper torso + copied archery arms cleanly toward target (or look at player during calm dialogue).
    //    In A_Perkins_Bow_*, arrow aim is along Mesh +Y (AimYawLocalDeg=0, AimPitchDeg=0).
    //    Distributing 100% of AimYawLocalDeg / AimPitchDeg across Spine02 -> Spine01 -> Spine aims the entire
    //    copied archery upper body (both arms, hands, bow, string & arrow) as one coherent unit with ZERO arm twist!
    const FQuat AimYawRot(FVector::UpVector, FMath::DegreesToRadians(AimYawLocalDeg));
    const FVector AimPitchAxis = AimYawRot.RotateVector(FVector(1.0, 0.0, 0.0)).GetSafeNormal();
    auto ApplySpinBone = [&](const FBoneReference& Ref, float YawFrac, float PitchFrac)
    {
        if (!Ref.IsValidToEvaluate(Bones) || (FMath::IsNearlyZero(YawFrac) && FMath::IsNearlyZero(PitchFrac))) return;
        const FCompactPoseBoneIndex Idx = Ref.GetCompactPoseIndex(Bones);
        FTransform T = CS.GetComponentSpaceTransform(Idx);
        const FQuat YawQ(FVector::UpVector, FMath::DegreesToRadians(AimYawLocalDeg * YawFrac));
        const FQuat PitchQ(AimPitchAxis, FMath::DegreesToRadians(AimPitchDeg * PitchFrac));
        T.SetRotation((YawQ * PitchQ * T.GetRotation()).GetNormalized());
        TArray<FBoneTransform, TInlineAllocator<1>> Ch;
        Ch.Emplace(Idx, T);
        CS.LocalBlendCSBoneTransforms(Ch, 1.f);
    };

    const float CombatBlend = FMath::Clamp(AimWeight, 0.f, 1.f);
    ApplySpinBone(Spine02, FMath::Lerp(0.15f, 0.25f, CombatBlend), FMath::Lerp(0.05f, 0.25f, CombatBlend));
    ApplySpinBone(Spine01, FMath::Lerp(0.20f, 0.35f, CombatBlend), FMath::Lerp(0.10f, 0.35f, CombatBlend));
    ApplySpinBone(Spine,   FMath::Lerp(0.20f, 0.40f, CombatBlend), FMath::Lerp(0.10f, 0.40f, CombatBlend));
    // In Calm dialogue, turn neck + head warmly toward player; in Combat, head already rides 100% with Spine aim.
    ApplySpinBone(Neck,    FMath::Lerp(0.20f, 0.00f, CombatBlend), FMath::Lerp(0.30f, 0.00f, CombatBlend));
    ApplySpinBone(Head,    FMath::Lerp(0.25f, 0.00f, CombatBlend), FMath::Lerp(0.35f, 0.00f, CombatBlend));

    FCSPose<FCompactPose>::ConvertComponentPosesToLocalPosesSafe(CS, Output.Pose);
    return true;
}

void UVillageStablemasterMountedAnimInstance::SetBowClips(
    UAnimSequence* InCarry,
    UAnimSequence* InReady,
    UAnimSequence* InDraw,
    UAnimSequence* InHold,
    UAnimSequence* InRelease)
{
    ClipCarry   = InCarry;
    ClipReady   = InReady;
    ClipDraw    = InDraw;
    ClipHold    = InHold;
    ClipRelease = InRelease;
}

void UVillageStablemasterMountedAnimInstance::SetMountedInputs(
    bool bInHasHorseContacts,
    const FVector& InSaddleCS,
    const FVector& InStirrupLCS,
    const FVector& InStirrupRCS,
    float InAimYawLocalDeg,
    float InAimPitchDeg,
    float InDrawAlpha,
    float InReleasePhase,
    float InAimWeight)
{
    bInputHasHorseContacts = bInHasHorseContacts;
    InputSaddleCS          = InSaddleCS;
    InputStirrupLCS        = InStirrupLCS;
    InputStirrupRCS        = InStirrupRCS;
    InputAimYawLocalDeg    = InAimYawLocalDeg;
    InputAimPitchDeg       = InAimPitchDeg;
    InputDrawAlpha         = InDrawAlpha;
    InputReleasePhase      = InReleasePhase;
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
    Out.AddUnique(FSoftObjectPath(PerkinsMountedAssets::AnimCarryPath));
    Out.AddUnique(FSoftObjectPath(PerkinsMountedAssets::AnimReadyPath));
    Out.AddUnique(FSoftObjectPath(PerkinsMountedAssets::AnimDrawPath));
    Out.AddUnique(FSoftObjectPath(PerkinsMountedAssets::AnimHoldPath));
    Out.AddUnique(FSoftObjectPath(PerkinsMountedAssets::AnimReleasePath));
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

void AVillageStablemasterMounted::PushClipsToAnimInstance()
{
    if (auto* Anim = Cast<UVillageStablemasterMountedAnimInstance>(GetMesh() ? GetMesh()->GetAnimInstance() : nullptr))
    {
        Anim->SetBowClips(AnimBowCarry, AnimBowReady, AnimBowDraw, AnimBowHold, AnimBowRelease);
    }
}

void AVillageStablemasterMounted::EnsureVisualsLoaded()
{
    if (bVisualsLoaded || PerkinsMountedAssets::IsDedicatedServerActor(this)) return;
    bVisualsLoaded = true;

    AnimBowCarry   = LoadObject<UAnimSequence>(nullptr, PerkinsMountedAssets::AnimCarryPath);
    AnimBowReady   = LoadObject<UAnimSequence>(nullptr, PerkinsMountedAssets::AnimReadyPath);
    AnimBowDraw    = LoadObject<UAnimSequence>(nullptr, PerkinsMountedAssets::AnimDrawPath);
    AnimBowHold    = LoadObject<UAnimSequence>(nullptr, PerkinsMountedAssets::AnimHoldPath);
    AnimBowRelease = LoadObject<UAnimSequence>(nullptr, PerkinsMountedAssets::AnimReleasePath);

    if (USkeletalMesh* BodySM = LoadObject<USkeletalMesh>(nullptr, PerkinsMountedAssets::BodyMeshPath))
    {
        GetMesh()->SetSkeletalMeshAsset(BodySM);
        GetMesh()->SetAnimationMode(EAnimationMode::AnimationBlueprint);
        GetMesh()->SetAnimInstanceClass(UVillageStablemasterMountedAnimInstance::StaticClass());
        PushClipsToAnimInstance();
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

void AVillageStablemasterMounted::SyncPlayerAllyRegistrationAuthority()
{
    if (!HasAuthority()) return;
    const bool bHostileTargetable = (EncounterState == EPerkinsEncounterState::Standby
        || EncounterState == EPerkinsEncounterState::Combat);
    if (bHostileTargetable)
    {
        Tags.AddUnique(TEXT("PlayerAlly"));
        MonsterTargeting::RegisterPlayerAlly(this);
    }
    else
    {
        Tags.Remove(TEXT("PlayerAlly"));
        MonsterTargeting::UnregisterPlayerAlly(this);
    }
}

void AVillageStablemasterMounted::BeginPlay()
{
    Super::BeginPlay();
    SyncPlayerAllyRegistrationAuthority();
    if (PerkinsMountedAssets::IsDedicatedServerActor(this))
    {
        if (GetMesh()) GetMesh()->SetComponentTickEnabled(false);
        if (HeadMesh) HeadMesh->SetComponentTickEnabled(false);
        return;
    }
    UpdateEncounterBudget();
}

void AVillageStablemasterMounted::EndPlay(EEndPlayReason::Type Reason)
{
    if (HasAuthority())
    {
        Tags.Remove(TEXT("PlayerAlly"));
        MonsterTargeting::UnregisterPlayerAlly(this);
    }
    if (AStableRidingHorse* Horse = MountedHorse.Get(); IsValid(Horse) && Horse->GetPerkinsMountedRider() == this)
    {
        Horse->SetPerkinsMountedRider(nullptr);
    }
    ReleaseEncounterArt();
    Super::EndPlay(Reason);
}

void AVillageStablemasterMounted::ReleaseEncounterArt()
{
    if (VisualPreload)
    {
        VisualPreload->CancelHandle();
        VisualPreload.Reset();
    }
    if (!bVisualsLoaded) return;
    bVisualsLoaded=bLocalPresentation=bCachedBowInLeftHand=false;
    HeadMesh->SetLeaderPoseComponent(nullptr);
    HeadMesh->SetSkeletalMeshAsset(nullptr);
    HeadMesh->SetComponentTickEnabled(false);
    BowMesh->SetFlexMesh(nullptr);
    for (auto* Part:{BowGripMesh.Get(),BowRestMesh.Get(),BowStringUpper.Get(),BowStringLower.Get(),NockedArrowMesh.Get()})
    {
        Part->SetStaticMesh(nullptr);
        Part->EmptyOverrideMaterials();
    }
    GetMesh()->SetAnimInstanceClass(nullptr);
    GetMesh()->SetSkeletalMeshAsset(nullptr);
    GetMesh()->SetComponentTickEnabled(false);
    AnimBowCarry=AnimBowReady=AnimBowDraw=AnimBowHold=AnimBowRelease=nullptr;
    BowDrawSound=BowReleaseSound=nullptr;
}

void AVillageStablemasterMounted::UpdateEncounterBudget()
{
    UWorld* W=GetWorld();
    if (!W || W->bIsTearingDown || bPosePreview) return;
    const double Now=W->GetTimeSeconds();
    if (Now<NextPresenceAt) return;
    NextPresenceAt=Now+.25;
    const FVector Center=IsValid(MountedHorse)?MountedHorse->GetActorLocation():GetActorLocation();
    if (HasAuthority())
        bEncounterObserved=OutpostLifecycle::UpdateAuthorityObserved2D(
            W,Center,OutpostLifecycle::EActorKind::Worker,bEncounterObserved);
    if (!PerkinsMountedAssets::IsDedicatedServerActor(this))
    {
        bool HasView=false;
        const double D=VillagePresentationView::Distance(*W,Center,0.,&HasView);
        const auto Policy=OutpostLifecycle::GetThresholds(OutpostLifecycle::EActorKind::Worker);
        const bool Warm=HasView && D<=Policy.PreloadMaxCm;
        const bool Visible=HasView && D<=Policy.FarMaxCm+(bLocalPresentation?Policy.HysteresisCm:0.f);
        if (Warm)
        {
            LastVisualUse=Now;
            if (!bVisualsLoaded && (!VisualPreload || VisualPreload->WasCanceled()))
            {
                TArray<FSoftObjectPath> Paths;
                GatherAssetPaths(Paths);
                VisualPreload=UAssetManager::GetStreamableManager().RequestAsyncLoad(MoveTemp(Paths));
            }
        }
        if (Visible && !bVisualsLoaded && VisualPreload && VisualPreload->HasLoadCompleted())
            EnsureVisualsLoaded();
        if (bVisualsLoaded && Visible!=bLocalPresentation)
        {
            bLocalPresentation=Visible;
            GetMesh()->SetVisibility(Visible,true);
            GetMesh()->SetComponentTickEnabled(Visible);
            if (Visible)
            {
                NockedArrowMesh->SetVisibility(false);
                GetMesh()->MarkRenderDynamicDataDirty();
            }
        }
        if (!Warm && Now-LastVisualUse>=Policy.GraceSec) ReleaseEncounterArt();
    }
    // Mounted placement and shots remain authoritative even on a headless server.
    const bool Live=bLocalPresentation || (HasAuthority() &&
        (bEncounterObserved||EncounterState==EPerkinsEncounterState::Combat));
    const float Step=Live?0.f:.25f;
    if (!FMath::IsNearlyEqual(GetActorTickInterval(),Step)) SetActorTickInterval(Step);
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

void AVillageStablemasterMounted::UpdateBowAndStringPresentation(
    float DrawAlpha, float AimWeight, bool bStringHooked, bool bShowNockedArrow)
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
        HandRHookWorld = FMath::Lerp(PipMid, DipMid, 0.72f);
    }
    else if (GetMesh()->DoesSocketExist(TEXT("middle_02_r")))
    {
        HandRHookWorld = 0.5 * (GetMesh()->GetSocketLocation(TEXT("index_02_r")) + GetMesh()->GetSocketLocation(TEXT("middle_02_r")));
    }

    // Rigid LeftHand -> BowRoot contract matching BVHTree zero-clip fit identically in Combat & Calm
    FTransform LeftHandWorld = GetMesh()->GetSocketTransform(TEXT("LeftHand"), RTS_World);
    LeftHandWorld.SetScale3D(FVector::OneVector);
    const FTransform BowWorld = CachedBowInLeftHand * LeftHandWorld;
    BowRoot->SetWorldTransform(BowWorld);

    // Lock bowstring nock directly into the hooked index/middle finger crook during Ready/Draw/Hold!
    FVector NockLocal = PerkinsMountedAssets::BraceNockCm;
    if (AimWeight > 0.35f && bStringHooked)
    {
        const FVector HandRLocal = BowWorld.InverseTransformPosition(HandRHookWorld);
        NockLocal = FVector(
            FMath::Clamp(HandRLocal.X, PerkinsMountedAssets::DrawAnchorCm.X - 4.0, PerkinsMountedAssets::BraceNockCm.X),
            FMath::Clamp(HandRLocal.Y, -3.0, 3.0),
            FMath::Clamp(HandRLocal.Z, PerkinsMountedAssets::BraceNockCm.Z - 4.0, PerkinsMountedAssets::BraceNockCm.Z + 4.0));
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
    bPosePreview=true;
    bLocalPresentation=true;
    EnsureVisualsLoaded();
    GetMesh()->SetVisibility(true,true);
    GetMesh()->SetComponentTickEnabled(true);
    MountedHorse = InHorse;
    const bool bLiveStep = (InAimWeight >= 2.0f);
    const bool bCombatMode = bLiveStep ? (InAimWeight >= 2.5f) : (InAimWeight > 0.5f);
    EncounterState = bCombatMode ? EPerkinsEncounterState::Combat : EPerkinsEncounterState::PostCombatDialogue;
    ReplicatedAimYawWorld = InAimYawWorld;
    ReplicatedAimPitchDeg = InAimPitchDeg;
    SmoothedAimWeight = bLiveStep ? (bCombatMode ? 1.f : 0.f) : FMath::Clamp(InAimWeight, 0.f, 1.f);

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
    PushClipsToAnimInstance();

    float EvalDrawAlpha = FMath::Clamp(InDrawAlpha, 0.f, 1.f);
    float EvalReleasePhase = 0.f;
    bool bStringHooked = bCombatMode;
    bool bShowNockedArrow = bCombatMode;
    if (bLiveStep && bCombatMode)
    {
        const float P = FMath::Clamp(InDrawAlpha, 0.f, 1.f);
        if (P < PerkinsMountedAssets::NockEndFrac)
        {
            EvalDrawAlpha = 0.f;
            bStringHooked = (P > 0.08f);
            bShowNockedArrow = (P > 0.08f);
        }
        else if (P < PerkinsMountedAssets::DrawEndFrac)
        {
            const float T = (P - PerkinsMountedAssets::NockEndFrac) / (PerkinsMountedAssets::DrawEndFrac - PerkinsMountedAssets::NockEndFrac);
            EvalDrawAlpha = FMath::SmoothStep(0.f, 1.f, T);
            bStringHooked = true;
            bShowNockedArrow = true;
        }
        else if (P < PerkinsMountedAssets::HoldEndFrac)
        {
            EvalDrawAlpha = 1.f;
            bStringHooked = true;
            bShowNockedArrow = true;
        }
        else if (P < PerkinsMountedAssets::ReleaseEndFrac)
        {
            const float T = (P - PerkinsMountedAssets::HoldEndFrac) / (PerkinsMountedAssets::ReleaseEndFrac - PerkinsMountedAssets::HoldEndFrac);
            EvalDrawAlpha = 0.f;
            EvalReleasePhase = FMath::Clamp(T, 0.01f, 1.f);
            bStringHooked = false;
            bShowNockedArrow = false;
        }
        else
        {
            EvalDrawAlpha = 0.f;
            EvalReleasePhase = 0.f;
            bStringHooked = false;
            bShowNockedArrow = false;
        }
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
            SmoothedAimYawLocal, SmoothedAimPitch, EvalDrawAlpha, EvalReleasePhase, SmoothedAimWeight);
        // Live-step mode advances one 20fps frame preserving clip crossfades; static QA converges to steady state.
        const int32 Steps = bLiveStep ? 1 : 16;
        const float StepDt = bLiveStep ? 0.05f : 0.033f;
        for (int32 i = 0; i < Steps; ++i)
        {
            GetMesh()->TickAnimation(StepDt, false);
            GetMesh()->RefreshBoneTransforms();
        }
        GetMesh()->RefreshFollowerComponents();
        if (HeadMesh)
        {
            HeadMesh->RefreshBoneTransforms();
        }
    }
    UpdateBowAndStringPresentation(EvalDrawAlpha, SmoothedAimWeight, bStringHooked, bShowNockedArrow);
}

void AVillageStablemasterMounted::BindMountedHorse(AStableRidingHorse* InHorse)
{
    MountedHorse = InHorse;
    if (IsValid(InHorse))
    {
        InHorse->SetPerkinsMountedRider(this);
        UpdateMountedPlacement(0.016f);
        ForceNetUpdate();
    }
}

void AVillageStablemasterMounted::SetEncounterStateAuthority(EPerkinsEncounterState NextState)
{
    if (!HasAuthority()) return;
    if (EncounterState == NextState)
    {
        SyncPlayerAllyRegistrationAuthority();
        return;
    }
    EncounterState = NextState;
    SyncPlayerAllyRegistrationAuthority();
    NextPresenceAt=-1.;
    SetActorTickInterval(0.f);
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
    if (PerkinsMountedAssets::IsDedicatedServerActor(this) || !bLocalPresentation) return;
    SpawnTransientFlyingArrow(GetWorld(), NockedArrowMesh ? NockedArrowMesh->GetStaticMesh() : nullptr, StartLoc, EndLoc);
    if (BowReleaseSound)
    {
        ColdSteelSpatialAudio::PlayAtLocation(
            this, BowReleaseSound, StartLoc, EColdSteelAudioTier::BowAndMelee, 0.82f, FMath::FRandRange(0.96f, 1.04f));
    }
}

void AVillageStablemasterMounted::TickPresentation(float DeltaSeconds)
{
    if (PerkinsMountedAssets::IsDedicatedServerActor(this)) return;

    const bool bCombat = (EncounterState == EPerkinsEncounterState::Combat);
    SmoothedAimWeight = FMath::FInterpTo(SmoothedAimWeight, bCombat ? 1.f : 0.f, DeltaSeconds, 5.5f);

    const float LocalYawTarget = FMath::Clamp(FMath::FindDeltaAngleDegrees(GetActorRotation().Yaw, ReplicatedAimYawWorld), -62.f, 62.f);
    SmoothedAimYawLocal = FMath::FInterpTo(SmoothedAimYawLocal, LocalYawTarget, DeltaSeconds, 7.5f);
    SmoothedAimPitch = FMath::FInterpTo(SmoothedAimPitch, ReplicatedAimPitchDeg, DeltaSeconds, 7.5f);

    float DrawAlpha = 0.f;
    float ReleasePhase = 0.f;
    bool bStringHooked = false;
    bool bShowNockedArrow = false;
    if (bCombat)
    {
        const float P = ReplicatedCyclePhase;
        if (P < PerkinsMountedAssets::NockEndFrac)
        {
            DrawAlpha = 0.f;
            bStringHooked = (P > 0.08f);
            bShowNockedArrow = (P > 0.08f);
            bDrawSoundPlayedThisCycle = false;
        }
        else if (P < PerkinsMountedAssets::DrawEndFrac)
        {
            const float T = (P - PerkinsMountedAssets::NockEndFrac) / (PerkinsMountedAssets::DrawEndFrac - PerkinsMountedAssets::NockEndFrac);
            DrawAlpha = FMath::SmoothStep(0.f, 1.f, T);
            bStringHooked = true;
            bShowNockedArrow = true;
            if (!bDrawSoundPlayedThisCycle && T > 0.1f && BowDrawSound)
            {
                bDrawSoundPlayedThisCycle = true;
                ColdSteelSpatialAudio::PlayAtLocation(
                    this, BowDrawSound, GetActorLocation(), EColdSteelAudioTier::IntimateFoley, 0.55f);
            }
        }
        else if (P < PerkinsMountedAssets::HoldEndFrac)
        {
            DrawAlpha = 1.f;
            bStringHooked = true;
            bShowNockedArrow = true;
        }
        else if (P < PerkinsMountedAssets::ReleaseEndFrac)
        {
            const float T = (P - PerkinsMountedAssets::HoldEndFrac) / (PerkinsMountedAssets::ReleaseEndFrac - PerkinsMountedAssets::HoldEndFrac);
            ReleasePhase = FMath::Clamp(T, 0.01f, 1.f);
            bStringHooked = false;
            bShowNockedArrow = false;
        }
        else
        {
            // Brief settle back to Ready before next shot
            DrawAlpha = 0.f;
            ReleasePhase = 0.f;
            bStringHooked = false;
            bShowNockedArrow = false;
            bDrawSoundPlayedThisCycle = false;
        }
    }

    PushClipsToAnimInstance();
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
            SmoothedAimYawLocal, SmoothedAimPitch, DrawAlpha, ReleasePhase, SmoothedAimWeight);
    }
    UpdateBowAndStringPresentation(DrawAlpha, SmoothedAimWeight, bStringHooked, bShowNockedArrow);
}

void AVillageStablemasterMounted::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    UpdateEncounterBudget();
    if (bLocalPresentation || HasAuthority()) UpdateMountedPlacement(DeltaSeconds);
    if (bEncounterObserved || EncounterState==EPerkinsEncounterState::Combat)
        TickAuthorityCombat(DeltaSeconds);
    if (bLocalPresentation && bVisualsLoaded) TickPresentation(DeltaSeconds);
}
