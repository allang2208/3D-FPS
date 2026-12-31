#include "LoadbearerLord.h"
#include "MonsterMeleeFootwork.h"
#include "LoadbearerOpeners.h"
#include "../Combat/RangedAttackQuery.h"
#include "LoadbearerSweepTiming.h"
#include "LoadbearerAxeTail.h"
#include "Materials/MaterialInterface.h"
#include "MonsterAIController.h"
#include "MonsterDamageBalance.h"
#include "FPSCombatHealthComponent.h"
#include "MonsterTargeting.h"
#include "MonsterSpellAim.h"
#include "../Skills/EnemyAttackDamage.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"

namespace LoadbearerAxe
{
#include "LoadbearerArc.inl"
#include "LoadbearerLeftArc.inl"
    namespace Down
    {
#include "LoadbearerChopArc.inl"
    }
    namespace ForwardCut
    {
#include "LoadbearerReachArc.inl"
    }
    namespace ReturnCut
    {
#include "LoadbearerBackswingArc.inl"
    }
    namespace PullCut
    {
#include "LoadbearerPullbackArc.inl"
    }
    namespace JumpCut
    {
#include "LoadbearerLeapArc.inl"
    }
    struct FTrack
    {
        const FVector (*Samples)[6];
        int32 First;
        int32 Count;
        float QueryRadius;
    };
    // Radius is only broad phase. The generated blade and shaft govern damage.
    static FTrack TrackFor(ELoadbearerPose Pose,bool bOffHand)
    {
        if(bOffHand)
        {
            if(Pose==ELoadbearerPose::Slash)
                return {LeftSlash::Path,LeftSlash::FirstSample,UE_ARRAY_COUNT(LeftSlash::Path),460.f};
            if(Pose==ELoadbearerPose::Backswing)
                return {LeftBackswing::Path,LeftBackswing::FirstSample,UE_ARRAY_COUNT(LeftBackswing::Path),460.f};
            if(Pose==ELoadbearerPose::Chop)
                return {LeftChop::Path,LeftChop::FirstSample,UE_ARRAY_COUNT(LeftChop::Path),430.f};
            if(Pose==ELoadbearerPose::Reach)
                return {LeftReach::Path,LeftReach::FirstSample,UE_ARRAY_COUNT(LeftReach::Path),550.f};
            if(Pose==ELoadbearerPose::Pullback)
                return {LeftPullback::Path,LeftPullback::FirstSample,UE_ARRAY_COUNT(LeftPullback::Path),550.f};
        }

        if(Pose==ELoadbearerPose::Leap)
            return {JumpCut::Path,JumpCut::FirstSample,UE_ARRAY_COUNT(JumpCut::Path),420.f};
        if(Pose==ELoadbearerPose::Pullback)
            return {PullCut::Path,PullCut::FirstSample,UE_ARRAY_COUNT(PullCut::Path),490.f};
        if(Pose==ELoadbearerPose::Backswing)
            return {ReturnCut::Path,ReturnCut::FirstSample,UE_ARRAY_COUNT(ReturnCut::Path),412.f};
        if(Pose==ELoadbearerPose::Reach)
            return {ForwardCut::Path,ForwardCut::FirstSample,UE_ARRAY_COUNT(ForwardCut::Path),520.f};
        if(Pose==ELoadbearerPose::Chop)
            return {Down::Path,Down::FirstSample,UE_ARRAY_COUNT(Down::Path),412.f};
        return {Path,FirstSample,UE_ARRAY_COUNT(Path),412.f};
    }
    constexpr float Hz=60.f;
    static_assert(LoadbearerSweepTiming::SlashSettle.Frame>FirstSample+UE_ARRAY_COUNT(Path)-1);
    static_assert(LoadbearerSweepTiming::Backswing[0].Frame<ReturnCut::FirstSample);
    static_assert(LoadbearerSweepTiming::ReachPlant.Frame==ForwardCut::FirstSample+UE_ARRAY_COUNT(ForwardCut::Path)-1);
    static_assert(LoadbearerSweepTiming::ChopPlant.Frame==Down::FirstSample+UE_ARRAY_COUNT(Down::Path)-1);
    static_assert(JumpCut::FirstSample>FLoadbearerMotion::LeapOff && JumpCut::FirstSample<FLoadbearerMotion::LeapTouch);
    static_assert(FLoadbearerMotion::LeapStrike==JumpCut::FirstSample+UE_ARRAY_COUNT(JumpCut::Path)-1);
    // Immediately outside the reach band the pursuit leap becomes available.
    constexpr float MaxLeapRange=LoadbearerSize::LeapRange/LoadbearerSize::Scale;
    constexpr float MinChopRange=180.f;
    constexpr float MaxChopRange=250.f;
    constexpr float MinReachRange=325.f;
    constexpr float MaxReachRange=440.f;
    constexpr float MaxHeightDelta=127.f*LoadbearerSize::Scale;
    constexpr float Recovery=.93f;
    const FName GripName=TEXT("grip_r");
}

void ALoadbearerLord::PresentGroundContacts(double SourceFrame,double Age)
{
    using namespace LoadbearerAxe;
    const bool bPull=Motion.Pose==ELoadbearerPose::Pullback;
    const bool bLeap=Motion.Pose==ELoadbearerPose::Leap;
    if(bLeap && Motion.LandingAge<0.f) return;
    if(!bPull && !bLeap && Motion.Pose!=ELoadbearerPose::Chop && Motion.Pose!=ELoadbearerPose::Reach) return;
    if(GroundSerial!=Motion.Serial)
    {
        GroundSerial=Motion.Serial;
        NextGroundCue=0;
    }
    // The first three positions lift the original cut. The rest pull material across
    // the floor toward the planted foot. End before the blade swings behind the hips.
    static constexpr int32 DragFrames[]={3,7,10,13,16,19};
    static_assert(DragFrames[0]>=PullCut::FirstSample && DragFrames[UE_ARRAY_COUNT(DragFrames)-1]<
        PullCut::FirstSample+UE_ARRAY_COUNT(PullCut::Path));
    const int32 Num=bPull ? UE_ARRAY_COUNT(DragFrames) : 1;
    if(NextGroundCue>=Num) return;
    const FTrack Track=TrackFor(Motion.Pose,Motion.HasLeftAxe());
    int32 Due=INDEX_NONE;
    // Coalesce skipped cues, including a late OnRep. Never replay a line of old bursts.
    while(NextGroundCue<Num)
    {
        const int32 Frame=bPull ? DragFrames[NextGroundCue] : Track.First+Track.Count-1;
        if(SourceFrame+.0001<Frame) break;
        Due=Frame-Track.First;
        ++NextGroundCue;
    }
    if(Due==INDEX_NONE || !Axe || Axe->GetAttachParent()!=GetMesh()) return;
    const double Trigger=bLeap ? Motion.LandingAge :
        bPull ? (Track.First+Due)/60. :
        (Motion.Pose==ELoadbearerPose::Reach ? LoadbearerSweepTiming::ReachPlant.Time :
        LoadbearerSweepTiming::ChopPlant.Time+Motion.HitStopSeconds());
    const float Late=float(FMath::Max(0.,Age-Trigger));
    if(Late>(bPull ? .07f : .16f)) return;

    // Same edge midpoint as damage, in actor space, independent of the render LOD.
    const FVector Edge=Track.Samples[Due][4];
    const FVector Delta=bPull ? Edge-(Due ? Track.Samples[Due-1][4] :
        (Motion.HasLeftAxe() ? LeftReach::Path[UE_ARRAY_COUNT(LeftReach::Path)-1][4] :
           ForwardCut::Path[UE_ARRAY_COUNT(ForwardCut::Path)-1][4])) : FVector::ForwardVector;
    const FTransform RootFrame=RigFrame();
    EmitAxeContact(RootFrame.TransformPosition(Edge),
        RootFrame.TransformVectorNoScale(Delta.GetSafeNormal2D()),bPull,NextGroundCue-1,Late);
}

void ALoadbearerLord::EquipAxe(const FSoftObjectPath& MeshPath)
{
    USkeletalMeshComponent* M=GetMesh();
    auto* Prop=Cast<UStaticMesh>(MeshPath.TryLoad());
    if(!Prop || !M->GetSkeletalMeshAsset() || Axe) return;
    const auto& Ref=M->GetSkeletalMeshAsset()->GetRefSkeleton();
    const int32 Bone=Ref.FindBoneIndex(LoadbearerAxe::GripName);
    if(Bone==INDEX_NONE) return;
    // The static mesh uses the character's bind axes and the actual grip point as its origin.
    // Invert only bind rotation. The baked track owns both the palm offset and the death release.
    FTransform Frame=Ref.GetRefBonePose()[Bone];
    for(int32 P=Ref.GetParentIndex(Bone);P>=0;P=Ref.GetParentIndex(P)) Frame*=Ref.GetRefBonePose()[P];
    const int32 Left=Ref.FindBoneIndex(TEXT("grip_l"));
    if(Left!=INDEX_NONE)
    {
        FTransform Rest=Ref.GetRefBonePose()[Left];
        for(int32 P=Ref.GetParentIndex(Left);P>=0;P=Ref.GetParentIndex(P))Rest*=Ref.GetRefBonePose()[P];
        LeftRest=Rest.GetRotation().Inverse();
    }
    Axe=NewObject<UStaticMeshComponent>(this,TEXT("DoubleAxe"));
    Axe->SetMobility(EComponentMobility::Movable);
    Axe->SetStaticMesh(Prop);
    if(auto* Iron=Cast<UMaterialInterface>(FSoftObjectPath(LooseIronPath()).TryLoad()))
    {
        Axe->SetMaterial(0,Iron);
        Axe->SetBoundsScale(1.19f);
        AxeTail=MakeShared<FLoadbearerAxeTail>();
    }
    Axe->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Axe->SetGenerateOverlapEvents(false);
    Axe->SetCanEverAffectNavigation(false);
    Axe->bReceivesDecals=false;
    Axe->bAffectDistanceFieldLighting=false;
    Axe->bVisibleInRayTracing=false;
    Axe->SetupAttachment(M,LoadbearerAxe::GripName);
    RestAttachment=Frame.GetRotation().Inverse();
    Axe->SetRelativeTransform(FTransform(RestAttachment));
    Axe->RegisterComponent();
    DragPoseHandle=M->RegisterOnBoneTransformsFinalizedDelegate(
        FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateUObject(this,&ThisClass::FinalizeAxePose));
}

void ALoadbearerLord::FinalizeAxePose()
{
    if(Tether) UpdateFetters();
    if(!Axe || bLeftDropped)return;
    if(Flight.Start>=0. && !Motion.HasLeftAxe())
    {
        if(Motion.Pose==ELoadbearerPose::Retrieve)PresentReclaim(Clock());
        return;
    }
    if(Motion.HasLeftAxe())SyncLeftAxe();
    else UpdateDrag();
    if(!AxeTail || !Axe || Axe->GetAttachParent()!=GetMesh())return;
    if(bDeathStarted || !HasActorBegunPlay() || !GetMesh()->WasRecentlyRendered(.30f) ||
        GetMesh()->GetPredictedLODLevel()>1)
    {
        AxeTail->Reset(*Axe);
        return;
    }
    const FTransform WorldFrame=Axe->GetRelativeTransform()*GetMesh()->GetSocketTransform(Axe->GetAttachSocketName());
    const auto* Move=GetCharacterMovement();
    const double Floor=Move->IsMovingOnGround()?Move->CurrentFloor.HitResult.ImpactPoint.Z:-1.e8;
    AxeTail->Step(*Axe,WorldFrame,GetWorld()->GetTimeSeconds(),Floor);
}

void ALoadbearerLord::ReleaseAxe()
{
    if((Flight.Start>=0. && !Motion.HasLeftAxe()) || !Axe || Axe->GetAttachParent()!=GetMesh())return;
    MonsterRagdollPhysics::ForceEvaluatePose(GetMesh());
    if(Motion.HasLeftAxe())bLeftDropped=true;
    Axe->UpdateComponentToWorld();
    Axe->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
    // Keep the same final grip pose on budget fallback, late relevance and live ragdolls.
    // Adjust the flat-ground drop to the local floor once. Never simulate an extra damaging actor.
    const FVector At=Axe->GetComponentLocation();
    FHitResult Floor;
    FCollisionQueryParams Q(SCENE_QUERY_STAT(LoadbearerAxeGround),false,this);
    if(GetWorld()->LineTraceSingleByChannel(Floor,At+FVector::UpVector*86.,At-FVector::UpVector*290.,ECC_WorldStatic,Q)
        && Floor.ImpactNormal.Z>.58)
    {
        const FQuat Tilt=FQuat::FindBetweenNormals(FVector::UpVector,Floor.ImpactNormal);
        Axe->SetWorldLocationAndRotation(Floor.ImpactPoint+Floor.ImpactNormal*15.,Tilt*Axe->GetComponentQuat());
    }
}

bool ALoadbearerLord::HasAxeSight(const APawn* Victim,const FVector& Point) const
{
    FCollisionQueryParams Q(SCENE_QUERY_STAT(LoadbearerAxeSight),false,this);
    Q.AddIgnoredActor(Victim);
    if(const auto* Body=MonsterTargeting::ContactBody(Victim)) Q.AddIgnoredActor(Body);
    return !RangedAttackQuery::LineTraceTest(GetWorld(),this,GetActorLocation(),Point,ECC_Visibility,Q);
}

bool ALoadbearerLord::HasMonsterCloseSight(APawn* Target) const
{
    if(!IsValid(Target))return false;
    const APawn* Body=MonsterTargeting::ContactBody(Target);
    return IsValid(Body) && FMath::Abs(Body->GetActorLocation().Z-GetActorLocation().Z)<=LoadbearerAxe::MaxHeightDelta &&
        HasAxeSight(Target,Body->GetActorLocation());
}

bool ALoadbearerLord::BuildOpeners(APawn* Candidate,FLoadbearerOpeners& Out) const
{
    using namespace LoadbearerAxe;
    using P=ELoadbearerPose;
    if(!HasAuthority() || !IsValid(Candidate) || IsMonsterBusy() || Clock()<AxeReadyAt ||
       !MonsterTargeting::IsLivingOpponent(Candidate) || !GetCharacterMovement()->IsMovingOnGround())return false;

    const APawn* Body=MonsterTargeting::ContactBody(Candidate);
    if(!IsValid(Body))return false;
    const FVector Delta=Body->GetActorLocation()-GetActorLocation();
    // Keep the original choice curves in rig centimetres. Target capsules
    // and physical clearance are always evaluated in world centimetres.
    const double Distance=Delta.Size2D()/BodyScale;
    const double Now=Clock();
    if((!Motion.bUnbound && Distance>MaxReachRange && (Distance>MaxLeapRange || Now<NextLeapAt)) ||
       !HasMonsterCloseSight(Candidate))return false;

    const FVector Axis=Delta.GetSafeNormal2D(UE_SMALL_NUMBER,GetActorForwardVector());
    const FVector Side=FVector::CrossProduct(FVector::UpVector,Axis);
    const FVector V=Body->GetVelocity();
    const double Radial=V|Axis;
    const double Lateral=FMath::SmoothStep(38.,205.,FMath::Abs(V|Side));
    const double Closing=FMath::SmoothStep(50.,265.,-Radial);
    auto Offer=[&](P Action,double Min,double Max,double Score)
    {
        if(Distance<Min || Distance>Max || !ActiveSequence(Action))return;
        if(Action==P::StoneCast)
        {
            FVector Landing,End;
            float Range=0.f;
            if(!ActiveSequence(P::StoneCheck) || !CanStepWithStone(Candidate,Landing,Range,End))return;
        }
        Out.Offer(Action,Score,LastOpening);
    };

    if(!Motion.bUnbound)
    {
        if(Distance>MaxReachRange)
        {
            if(!ActiveSequence(P::Leap))return false;
            if(!PlanLeap(Candidate,Out.Launch)){Out.bLeapBlocked=true;return false;}
            Out.Offer(P::Leap,0.,LastOpening);
        }
        else if(Distance>=MinReachRange)Offer(P::Reach,MinReachRange,MaxReachRange,0.);
        else
        {
            // Same eligibility as before. Crossing the blade favours a sweep;
            // an open, stationary target can receive either cleave.
            Offer(P::Slash,0.,MinReachRange,1.33+.98*Lateral+.52*Closing);
            Offer(P::Chop,MinChopRange,MaxChopRange,1.33-.54*Lateral);
        }
        return !Out.Choices.IsEmpty();
    }

    if(ActiveSequence(P::Resonance) && Now>=NextResonanceAt &&
       (Distance>FLoadbearerMotion::StoneMax || OpenersSincePulse>=2) && CanRaiseStone(Candidate,Out.Foot))
        Out.Offer(P::Resonance,1.65,LastOpening);

    if(Motion.HasLeftAxe() && bDualReady)
    {
        // Retain the authored hand, movement and range preferences as weights.
        const double Offset=FMath::Clamp((Axis|GetActorRightVector())*2.4,-1.,1.);
        const double Outbound=FMath::SmoothStep(35.,230.,Radial);
        const double Future=Distance+FMath::Clamp(Radial*.42/BodyScale,-100.,100.);
        Offer(P::Sling,0.,221.,1.65+.75*Closing-.006*Distance);
        Offer(P::Slash,144.,326.,1.33+.98*Lateral+.52*Closing-.83*Offset
            -.005*FMath::Abs(Future-248.));
        Offer(P::Chop,177.,294.,2.03-1.48*Lateral-.54*FMath::Abs(Offset)
            -.42*Outbound-.008*FMath::Abs(Future-235.));
        Offer(P::StoneSweep,226.,345.,1.17+Lateral+.83*Offset
            -.004*FMath::Abs(Future-280.));
        Offer(P::Reach,305.,440.,1.93+.58*Outbound-1.38*Lateral-.56*Offset
            -.008*FMath::Abs(Future-386.));
        Offer(P::StoneCast,335.,FLoadbearerMotion::StoneMax,1.43+.68*Lateral+.37*Offset
            +.005*(Distance-380.)+.26*Closing);
    }
    else
    {
        Offer(P::Sling,0.,FLoadbearerMotion::StoneMin,1.33+.52*Closing);
        Offer(P::StoneSweep,FLoadbearerMotion::SweepMin,FLoadbearerMotion::StoneMin,1.33+.98*Lateral);
        if(Distance>FLoadbearerMotion::StoneMin)
            Offer(P::StoneCast,FLoadbearerMotion::StoneMin,FLoadbearerMotion::StoneMax,1.43);
    }
    return !Out.Choices.IsEmpty();
}

bool ALoadbearerLord::CanMonsterAttack(APawn* Candidate) const
{
    if(!HasAuthority() || IsMonsterBusy() || !IsValid(Candidate) || !MonsterTargeting::IsLivingOpponent(Candidate) ||
       !GetCharacterMovement()->IsMovingOnGround() || Clock()<AxeReadyAt)return false;
    const APawn* Body=MonsterTargeting::ContactBody(Candidate);
    if(!IsValid(Body))return false;
    const double Now=Clock();
    const FVector Here=GetActorLocation(),There=Body->GetActorLocation();
    const float Yaw=float(GetActorRotation().Yaw);
    // Repeated BT/axe pickup probes consume no random numbers. The attack
    // task always rebuilds the choices against live cover and footing.
    if(Now<Readiness.Until && Readiness.Serial==Motion.Serial && Readiness.Target==Candidate &&
       Readiness.Body.Get()==Body && Readiness.Origin.Equals(Here,3.) && Readiness.Destination.Equals(There,3.) &&
       FMath::Abs(FMath::FindDeltaAngleDegrees(Yaw,Readiness.Yaw))<2.f)return Readiness.bReady;
    FLoadbearerOpeners Options;
    Readiness.bReady=BuildOpeners(Candidate,Options);
    Readiness.Target=Candidate;
    Readiness.Body=Body;
    Readiness.Serial=Motion.Serial;
    Readiness.Origin=Here;
    Readiness.Destination=There;
    Readiness.Yaw=Yaw;
    Readiness.Until=Now+.08;
    return Readiness.bReady;
}

void ALoadbearerLord::FaceMonsterCombatTarget(APawn* Candidate,float Dt)
{
    if(!HasAuthority() || !IsValid(Candidate) || IsMonsterDead() || IsMonsterControlled()) return;
    if((bChanging && bAimCommitted) || bReclaiming || Motion.Pose==ELoadbearerPose::Retrieve)return;
    if(Motion.IsAttack() && Motion.ClipSeconds(Clock()-Motion.Started)>=Motion.AimLock()) return;
    const APawn* Body=MonsterTargeting::ContactBody(Candidate);
    FVector Aim=Motion.IsStoneStrike() && IsValid(Body)
        ? PredictStoneAim(Body) : Candidate->GetActorLocation();
    if(Motion.Pose==ELoadbearerPose::Leap && IsValid(Body))
    {
        const double Windup=FMath::Max(0.,FLoadbearerMotion::LeapOff/60.-(Clock()-Motion.Started));
        const FVector Lead=PredictLeapAim(Body,Windup);
        if(HasAxeSight(Candidate,Lead))Aim=Lead;
    }
    if(Motion.HasLeftAxe() && Motion.IsAttack() && !Motion.IsStoneStrike() &&
       Motion.Pose!=ELoadbearerPose::Sling && IsValid(Body))
    {
        const double Release=Motion.Pose==ELoadbearerPose::Slash ? .606 :
            (Motion.Pose==ELoadbearerPose::Reach ? 1.32 : 1.27);
        const float Lead=float(FMath::Clamp(Release-(Clock()-Motion.Started),0.,.46));
        const FVector Predicted=MonsterSpellAim::PredictTargetPosition(this,Body,Lead,108.f*BodyScale,.84f);
        if(HasAxeSight(Candidate,Predicted))Aim=Predicted;
    }
    const FVector Axis=(Aim-GetActorLocation()).GetSafeNormal2D();
    if(!Axis.IsNearlyZero())
        SetActorRotation(FMath::RInterpConstantTo(GetActorRotation(),Axis.Rotation(),Dt,Motion.IsAttack() ? 260.f : 115.f));
}

bool ALoadbearerLord::TryStartMonsterAttack(APawn* Candidate)
{
    FLoadbearerOpeners Options;
    if(!BuildOpeners(Candidate,Options))
    {
        if(Options.bLeapBlocked)NextLeapAt=Clock()+.85;
        return false;
    }
    const ELoadbearerPose Attack=Options.Pick(Options.Choices.Num()>1 ? FMath::FRand() : 0.);
    if(Attack==ELoadbearerPose::Resonance)ResonanceFoot=Options.Foot;
    if(Attack==ELoadbearerPose::Leap)LeapVelocity=Options.Launch;
    bLeapLocked=false;
    if(auto* AI=Cast<AMonsterAIController>(GetController())) AI->StopMovement();
    GetCharacterMovement()->StopMovementImmediately();
    SwingPose=Attack;
    bFollowupConsidered=false;
    NextSample=0;
    OpeningContacts.Reset();
    ReturnContacts.Reset();
    AimPawn=Candidate;
    ChooseMotion();
    if(!Motion.IsAttack()) return false;
    if(Attack==ELoadbearerPose::Resonance)
    {
        StartResonance();
        if(Motion.Pose!=ELoadbearerPose::Resonance)return false;
        OpenersSincePulse=0;
    }
    else if(Motion.bUnbound && OpenersSincePulse<2)++OpenersSincePulse;
    LastOpening=Attack;
    if(Motion.Pose==ELoadbearerPose::Leap) NextLeapAt=Motion.Started+9.;
    const double Length=ActiveSequence(Motion.Pose)->GetPlayLength();
    AxeReadyAt=Motion.Started+Motion.AttackDuration(Length)+LoadbearerAxe::Recovery;
    return true;
}

void ALoadbearerLord::CancelMonsterAttack()
{
    if(!HasAuthority() || SwingPose==ELoadbearerPose::Idle) return;
    SwingPose=ELoadbearerPose::Idle;
    ChooseMotion();
}

void ALoadbearerLord::AdvanceAxeAttack(float Dt)
{
    using namespace LoadbearerAxe;
    if(IsMonsterDead() || IsMonsterControlled() || Motion.Pose!=SwingPose || !Motion.IsAttack())
    {
        CancelMonsterAttack();
        return;
    }
    const double Age=Clock()-Motion.Started;
    if(Motion.Pose==ELoadbearerPose::Slash || Motion.Pose==ELoadbearerPose::Chop || Motion.Pose==ELoadbearerPose::Reach)
            MonsterMeleeSpacing::Beat(this, AimPawn.Get(), float(Motion.ClipSeconds(FMath::Max(0.,Age-Dt))), float(Motion.ClipSeconds(Age)), float(Motion.AimLock()), MonsterMeleeSpacing::EStep::Heavy);
    const double ClipTime=Motion.ClipSeconds(Age);
    if(ClipTime<Motion.AimLock())
    {
        if(AimPawn.IsValid() && MonsterTargeting::IsLivingOpponent(AimPawn.Get()))
            FaceMonsterCombatTarget(AimPawn.Get(),Dt);
        return;
    }
    if(Motion.Pose==ELoadbearerPose::Resonance){AdvanceResonance(ClipTime);return;}
    if(Motion.IsChainSweep())
    {
        AdvanceStoneSweep(ClipTime);
        if(Motion.Pose!=ELoadbearerPose::StoneSweep || bFollowupConsidered ||
           ClipTime*60.<FLoadbearerMotion::ReturnDecision)return;
        bFollowupConsidered=true;
        if(!HasFollowupTarget(ELoadbearerPose::StoneReturn))return;
        SwingPose=ELoadbearerPose::StoneReturn;
        AimPawn.Reset();
        NextSample=0;
        ChooseMotion();
        if(Motion.Pose==ELoadbearerPose::StoneReturn)
            AxeReadyAt=Motion.Started+Motion.AttackDuration(ActiveSequence(Motion.Pose)->GetPlayLength())+Recovery;
        return;
    }
    if(Motion.Pose==ELoadbearerPose::StoneCast){AdvanceStoneCast(ClipTime);return;}
    if(Motion.Pose==ELoadbearerPose::Sling){AdvanceSling(ClipTime);return;}
    const bool bLeap=Motion.Pose==ELoadbearerPose::Leap;
    if(bLeap && !AdvanceLeap(Age,Dt)) return;
    // Catch up over missed frames without depending on render LOD, URO or multicast delivery.
    const FTrack Track=TrackFor(Motion.Pose,Motion.HasLeftAxe());
    const int32 Last=bLeap ? Track.Count-1 : FMath::Min(Track.Count-1,FMath::FloorToInt(ClipTime*Hz)-Track.First);
    const uint16 Serial=Motion.Serial;
    if(NextSample<=Last)
    {
        TArray<APawn*> Candidates;
        MonsterTargeting::GatherAreaOpponents(GetWorld(),GetActorLocation(),Track.QueryRadius*BodyScale,Candidates);
        // Falling poses are visual until the server accepts a walkable landing.
        // Rebase the final arc onto the real path, then resolve it as one impact.
        FVector Approach[UE_ARRAY_COUNT(JumpCut::Path)][6];
        const FVector (*Samples)[6]=Track.Samples;
        if(bLeap)
        {
            for(int32 I=0;I<Track.Count;++I)
            {
                const FVector Offset=LeapSampleOffset(Track.First+I);
                for(int32 K=0;K<6;++K) Approach[I][K]=Track.Samples[I][K]+Offset;
            }
            Samples=Approach;
            LeapOrigins.Reset();
        }
        bool bLeapHit=false;
        while(NextSample<=Last)
        {
            const int32 Sample=NextSample++;
            bool bDealtDamage=false;
            for(APawn* Victim:Candidates)
            {
                if(!IsValid(Victim) || StrikeContacts().Contains(Victim) || !MonsterTargeting::IsLivingOpponent(Victim)) continue;
                if(ApplyAxeSample(Samples[Sample],Sample>0 ? Samples[Sample-1] : nullptr,Victim))
                    bDealtDamage=true;
                // Synchronous parry, death, stun or push may have changed state inside ApplyDamage.
                if(Motion.Serial!=Serial || IsMonsterDead() || IsMonsterControlled() || IsActorBeingDestroyed()) return;
            }
            // Only the leap resolves the entire approach on one tick. Begin its hold
            // after ground contact, never in the air or between victims.
            if(bLeap)
            {
                bLeapHit|=bDealtDamage;
                if(Sample!=Last) continue;
                bDealtDamage=bLeapHit;
            }
            if(bDealtDamage && Motion.RegisterImpact(Track.First+Sample))
            {
                AxeReadyAt+=Motion.HitStopSeconds();
                ForceNetUpdate();
                return;
            }
        }
    }
    const double Length=ActiveSequence(Motion.Pose)->GetPlayLength();
    if(ClipTime>=Length)
    {
        CancelMonsterAttack();
        return;
    }
    // Decide exactly once after the hold and all primary damage. A miss may still
    // chain into a live target. The follow-up never retargets, or chains again.
    if(bFollowupConsidered || (!Motion.bUnbound && UnboundBody && Health<=MaxHealth*.60f)) return;
    ELoadbearerPose Followup;
    if(Motion.Pose==ELoadbearerPose::Slash)
    {
        if(Age<LoadbearerSweepTiming::ChainTime+Motion.HitStopSeconds()) return;
        Followup=ELoadbearerPose::Backswing;
    }
    else if(Motion.Pose==ELoadbearerPose::Reach)
    {
        if(Age<LoadbearerSweepTiming::ReachDecision) return;
        Followup=ELoadbearerPose::Pullback;
    }
    else return;
    bFollowupConsidered=true;
    if(!HasFollowupTarget(Followup)) return;

    SwingPose=Followup;
    AimPawn.Reset();
    NextSample=0;
    ChooseMotion();
    if(Motion.Pose==Followup)
        AxeReadyAt=Motion.Started+Motion.AttackDuration(ActiveSequence(Followup)->GetPlayLength())+Recovery;
}

bool ALoadbearerLord::HasFollowupTarget(ELoadbearerPose Followup) const
{
    using namespace LoadbearerAxe;
    const int32 Index=int32(Followup);
    if(!HasAuthority() || IsMonsterDead() || IsMonsterControlled() || !GetCharacterMovement()->IsMovingOnGround() ||
        !Clips.IsValidIndex(Index) || !Clips[Index]) return false;

    if(Followup==ELoadbearerPose::StoneReturn)return HasStoneReturnTarget();
    const FTrack Track=TrackFor(Followup,Motion.HasLeftAxe());
    TArray<APawn*> Candidates;
    MonsterTargeting::GatherAreaOpponents(GetWorld(),GetActorLocation(),Track.QueryRadius*BodyScale,Candidates);
    for(const APawn* Victim:Candidates)
    {
        if(!MonsterTargeting::IsLivingOpponent(Victim) || Victim->IsActorBeingDestroyed() || !Victim->CanBeDamaged()) continue;
        const auto* VictimHealth=Victim->FindComponentByClass<UFPSCombatHealthComponent>();
        if(VictimHealth && (VictimHealth->IsDead() || VictimHealth->IsInvulnerable())) continue;
        // Test the current capsule against the follow-up without applying or reserving
        // damage. The live samples re-evaluate position and cover at contact time.
        for(int32 I=0; I<Track.Count; ++I)
            if(AxeSampleTouches(Track.Samples[I],I ? Track.Samples[I-1] : nullptr,Victim)) return true;
    }
    return false;
}

bool ALoadbearerLord::AxeSampleTouches(const FVector* Now,const FVector* Previous,const APawn* Candidate) const
{
    const APawn* Body=MonsterTargeting::ContactBody(Candidate);
    if(!Body) Body=Candidate;
    const FVector Center=Body->GetActorLocation();
    float Radius=35.f,Half=86.f;
    if(const auto* Char=Cast<ACharacter>(Body))
        Char->GetCapsuleComponent()->GetScaledCapsuleSize(Radius,Half);
    const FVector Axis=FVector::UpVector*FMath::Max(0.f,Half-Radius);
    const auto Frame=RigFrame();
    auto Touch=[&](const FVector& A,const FVector& B,float R)
    {
        FVector OnWeapon,OnPawn;
        FMath::SegmentDistToSegmentSafe(Frame.TransformPosition(A),Frame.TransformPosition(B),Center-Axis,Center+Axis,OnWeapon,OnPawn);
        return FVector::DistSquared(OnWeapon,OnPawn)<=FMath::Square(Radius+R*BodyScale) && HasAxeSight(Candidate,OnPawn);
    };
    // 0..2 cover ferrule to hub, or only hook to hub on the pullback. 3..5 follow
    // the cutting edge. The dangling links never form a damaging segment.
    bool bHit=Touch(Now[3],Now[4],9.f) || Touch(Now[4],Now[5],9.f) ||
        Touch(Now[2],Now[4],16.f) || Touch(Now[0],Now[2],8.f);
    if(!bHit && Previous)
        for(int32 I=0; I<6 && !bHit; ++I) bHit=Touch(Previous[I],Now[I],I==2?15.f:8.f);
    return bHit;
}

bool ALoadbearerLord::ApplyAxeSample(const FVector* Now,const FVector* Previous,APawn* Candidate)
{
    if(!HasAuthority() || StrikeContacts().Contains(Candidate) ||
       !AxeSampleTouches(Now,Previous,Candidate))return false;
    // Reserve before any damage callback can trigger a parry or interrupt.
    StrikeContacts().Add(Candidate);
    // Player TakeDamage reports accepted damage after dodge, parry and absorption.
    const uint16 Serial=Motion.Serial;
    const FVector Point=Candidate->GetActorLocation();
    const bool bAccepted=UGameplayStatics::ApplyDamage(Candidate,FMath::Max(0.f,PhysicalAttack*AxeSlashDamageMultiplier),
        GetController(),this,UEnemyMeleeDamage::StaticClass())>0.f;
    if(bAccepted)RecordStrikeSound(Point,Serial);
    return bAccepted;
}
