#include "LoadbearerLord.h"
#include "LoadbearerStoneBody.h"
#include "LoadbearerAxeTail.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/CombatControlImmunity.h"
#include "../Movement/FPSCharacterMovementComponent.h"
#include "../Movement/PlayerKnockdownComponent.h"
#include "MonsterAIController.h"
#include "BehaviorTree/BlackboardComponent.h"
#include "MonsterTargeting.h"
#include "../Combat/RangedAttackQuery.h"
#include "MonsterCombatComponent.h"
#include "MonsterDamageBalance.h"
#include "FatZombieAnimInstance.h"
#include "../Skills/EnemyAttackDamage.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "TimerManager.h"

namespace LoadbearerCast
{
    static const FVector CenterInMesh=FVector(64.156786,12.577694,9.039273);
    static const FVector ContactArm=FVector(33.527815,-0.022088,-90.193895);
    static const FQuat Level=FQuat(0.873470849,0.051605694,0.106304265,-0.472318676);
    constexpr double FinalPitch=-39.;
    static const FTransform Back=FTransform(FQuat(0.235531939,0.095737842,-0.023322258,0.966858337),FVector(7.685877,-48.501994,283.089327));
    static const FTransform InHand=FTransform(FQuat(0.079779757,0.684962783,0.465907016,0.554429282),FVector(-93.528452,82.585237,14.735864));
#include "LoadbearerRelease.inl"
#include "LoadbearerCatch.inl"
    constexpr double AimTime=146./60.;
    constexpr double GrabTime=205./60.;
    constexpr double TearTime=235./60.;
    constexpr float BlastRadius=195.f*LoadbearerSize::Scale;
    constexpr double ThrowSpeed=2880.;
    constexpr const TCHAR* FrontHoldPath=TEXT("/Game/Monsters/Loadbearer/ReliefV21/Animations/A_LB_Hold.A_LB_Hold");
    constexpr const TCHAR* BodyPath=TEXT("/Game/Monsters/Loadbearer/ClothCatchV26/SK_LB_Unbound.SK_LB_Unbound");
    constexpr const TCHAR* StonePath=TEXT("/Game/Monsters/Loadbearer/FlailV29/SM_LB_BridledStone.SM_LB_BridledStone");
    constexpr const TCHAR* GripPath=TEXT("/Game/Monsters/Loadbearer/RightCastV20/SM_LB_ChainHaft.SM_LB_ChainHaft");
    constexpr const TCHAR* LinkPath=TEXT("/Game/Monsters/Loadbearer/RightCastV20/SM_LB_ForgedLink.SM_LB_ForgedLink");

    template<int32 N>
    FTransform At(const FTransform (&Track)[N],double Phase)
    {
        const double U=FMath::Clamp(Phase,0.,double(N-1));
        const int32 I=FMath::FloorToInt(U);
        FTransform Out;
        Out.Blend(Track[I],Track[FMath::Min(I+1,N-1)],U-I);
        return Out;
    }

    // Correct only the small release-to-aim offset. The axe somersaults in
    // the target's vertical plane throughout the flight. Match the floor
    // without yawing sideways on a cross-slope. Pickup uses this same frame.
    FQuat Plane(const FLoadbearerFlight& F,double U)
    {
        const double Heading=F.Yaw+FMath::FindDeltaAngleDegrees(double(F.Yaw),double(F.AimYaw))*
            FMath::SmoothStep(0.,.15,U);
        const FVector Along=FRotator(0.,Heading,0.).Vector();
        const FVector Up=FVector::UpVector;
        const FVector Normal=FMath::Lerp(Up,F.Normal,FMath::SmoothStep(.78,1.,U)).GetSafeNormal(UE_SMALL_NUMBER,Up);
        const FVector Tangent=Along-Up*((Normal|Along)/FMath::Max(.01,Normal.Z));
        return FRotationMatrix::MakeFromZX(Normal,Tangent).ToQuat();
    }
    FVector Center(const FLoadbearerFlight& F,double U)
    {
        const FVector End=F.Point-Plane(F,1.).RotateVector(ContactArm*LoadbearerSize::Scale);
        // The higher V22 release is already descending. Use the flight duration
        // for the gravity term so the axe does not pop upward out of the hand.
        return FMath::Lerp(F.Origin,End,U)+FVector::UpVector*(490.*F.Duration*F.Duration*U*(1.-U));
    }
    FTransform AxeAt(const FLoadbearerFlight& F,double U)
    {
        const double Degrees=FMath::Lerp(F.bShort ? ShortPitch : StartPitch,FinalPitch-360.,U);
        const FQuat Q=Plane(F,U)*FRotator(Degrees,0.,0.).Quaternion()*Level;
        return FTransform(Q,Center(F,U)-Q.RotateVector(CenterInMesh*LoadbearerSize::Scale),FVector(LoadbearerSize::Scale));
    }
}

void ALoadbearerLord::SetChangeProtection(bool bEnable)
{
    if(!HasAuthority() || bChanging==bEnable)return;
    bChanging=bEnable;
    if(bEnable)
    {
        // The attack may still take HP damage and die. Lock only reaction
        // ownership and use the same named immunity as other boss casts.
        Combat->SetReactionLock(true);
        PushUntil=HitUntil=0.;
        if(auto* Status=UCombatStatusFormula::GetOrAdd(this))
        {
            Status->ClearAllDebuffs();
            bOwnChangeImmunity=!Status->IsImmune();
            if(bOwnChangeImmunity)Status->SetStatusImmune(true);
            else Status->AddStatusImmune(Clips[int32(ELoadbearerPose::Cast)]->GetPlayLength());
        }
    }
    else
    {
        if(bOwnChangeImmunity)
            if(auto* Status=FindComponentByClass<UCombatStatusFormula>())Status->SetStatusImmune(false);
        bOwnChangeImmunity=false;
        if(!IsMonsterDead())Combat->SetReactionLock(false);
    }
    SyncControlTags(bEnable);
    FlushStatusChanges();
    ForceNetUpdate();
}

void ALoadbearerLord::AdvanceChange(float Dt)
{
    using namespace LoadbearerCast;
    if(!bChanging)
    {
        if(Motion.bUnbound || Health>MaxHealth*.60f || !UnboundBody || IsMonsterBusy() ||
           !GetCharacterMovement()->IsMovingOnGround()) return;
        for(int32 I=int32(ELoadbearerPose::Cast);I<=int32(ELoadbearerPose::Stride);++I)
            if(!Clips.IsValidIndex(I) || !Clips[I])return;
        if(auto* AI=Cast<AMonsterAIController>(GetController()))
        {
            if(MonsterTargeting::IsLivingOpponent(AI->GetEncounterTarget()))PhaseTarget=AI->GetEncounterTarget();
            AI->StopMovement();
        }
        GetCharacterMovement()->StopMovementImmediately();
        SetChangeProtection(true);
        ChooseMotion();
        return;
    }
    const double Now=Clock();
    const double Age=Now-Motion.Started;
    if(!bAimCommitted)
    {
        APawn* Target=PhaseTarget.Get();
        if(!MonsterTargeting::IsLivingOpponent(Target))
        {
            if(auto* AI=Cast<AMonsterAIController>(GetController())) Target=Cast<APawn>(AI->GetFocusActor());
        }
        if(MonsterTargeting::IsLivingOpponent(Target))
        {
            PhaseTarget=Target;
            FaceMonsterCombatTarget(Target,Dt);
        }
        if(Age>=AimTime)
        {
            bAimCommitted=true;
            const auto* Body=MonsterTargeting::IsLivingOpponent(Target) ? MonsterTargeting::ContactBody(Target) : nullptr;
            CastGoal=Body ? Body->GetActorLocation() : GetActorLocation()+GetActorForwardVector()*(750.*BodyScale);
            // No last-frame about-face if the intended victim has dodged behind the thrower.
            if(FVector::DotProduct((CastGoal-GetActorLocation()).GetSafeNormal2D(),GetActorForwardVector())<.85)
                CastGoal=GetActorLocation()+GetActorForwardVector()*(750.*BodyScale);
            Flight.bShort=Clips[int32(ELoadbearerPose::CastNear)] &&
                FVector::DistSquared2D(CastGoal,GetActorLocation())<FMath::Square(395.*BodyScale);
            if(Flight.bShort)ForceNetUpdate();
        }
    }
    if(Flight.Start<0. && bAimCommitted && Age>=(Flight.bShort ? ShortLaunch : LaunchTime))
        BeginCastFlight();
    if(Age>=TearTime && !Motion.bUnbound)
    {
        Motion.bUnbound=true;
        Motion.bFrontCarry=true;
        ForceNetUpdate();
    }
    if(Age>=Clips[int32(ELoadbearerPose::Cast)]->GetPlayLength())
    {
        SetChangeProtection(false);
        HitUntil=0.;
        AxeReadyAt=Now+.28;
        ChooseMotion();
    }
}

void ALoadbearerLord::BeginCastFlight()
{
    using namespace LoadbearerCast;
    auto* World=GetWorld();
    if(!World || !HasAuthority() || Flight.Start>=0.)return;
    const FVector Start=GetActorLocation();
    const FVector Forward=GetActorForwardVector();
    const FVector Up=FVector::UpVector;
    FVector Aim=CastGoal-Start;
    const FVector Direction=Aim.GetSafeNormal2D(UE_SMALL_NUMBER,Forward);
    const double Distance=FMath::Clamp(Aim.Size2D(),232.*BodyScale,1800.*BodyScale);
    Flight.Origin=RigFrame().TransformPosition(Flight.bShort ? ShortCenter : StartCenter);
    Flight.Yaw=float(GetActorRotation().Yaw);
    Flight.AimYaw=float(Direction.Rotation().Yaw);
    FCollisionQueryParams Q(SCENE_QUERY_STAT(LoadbearerCastFloor),false,this);
    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_WorldStatic);Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    auto FindFloor=[&](FVector P)
    {
        FHitResult Hit;
        if(!World->LineTraceSingleByObjectType(Hit,P+Up*100.,P-Up*620.,Objects,Q) ||
            Hit.bStartPenetrating || Hit.ImpactNormal.Z<.62 || Cast<APawn>(Hit.GetActor()))return false;
        Flight.Point=Hit.ImpactPoint+Hit.ImpactNormal*.5;
        Flight.Normal=Hit.ImpactNormal.GetSafeNormal(UE_SMALL_NUMBER,Up);
        return true;
    };
    // Prevent the hand reaching through nearby cover before the projectile is spawned.
    FHitResult Barrier;
    FVector Goal=Start+Direction*Distance;
    Goal.Z=Start.Z+FMath::Clamp(Aim.Z,-235.,235.);
    if(World->LineTraceSingleByObjectType(Barrier,Start+Up*70.,Flight.Origin,Objects,Q))
    {
        Flight.Origin=Barrier.Location-Forward*(28.*BodyScale);
        Goal=Flight.Origin-Forward*(42.*BodyScale);
    }
    Flight.bGround=FindFloor(Goal);
    if(!Flight.bGround)
    {
        for(int32 I=1;I<=5 && !Flight.bGround;++I)
            Flight.bGround=FindFloor(FMath::Lerp(Goal,Start,I*.2));
    }
    if(!Flight.bGround)Flight.Point=Start-Up*GetCapsuleComponent()->GetScaledCapsuleHalfHeight()+Forward*80.;
    auto SetDuration=[this]()
    {
        Flight.Duration=float(FMath::Clamp(FVector::Distance(LoadbearerCast::Center(Flight,1.),Flight.Origin)/(ThrowSpeed*BodyScale),.265/1.5,.54/1.5));
    };
    SetDuration();
    FVector Last=Flight.Origin;
    for(int32 I=1;I<=12;++I)
    {
        const FVector Next=Center(Flight,I/12.);
        if(World->SweepSingleByObjectType(Barrier,Last,Next,FQuat::Identity,Objects,FCollisionShape::MakeSphere(18.f*BodyScale),Q))
        {
            const FVector NearSide=Barrier.Location-(Next-Last).GetSafeNormal2D()*(55.*BodyScale);
            Flight.bGround=FindFloor(NearSide);
            if(!Flight.bGround){Flight.Point=NearSide;Flight.Normal=Up;}
            SetDuration();
            break;
        }
        Last=Next;
    }
    // Rebase on the exact authored crossing even if a server tick skipped it.
    Flight.Start=Motion.Started+(Flight.bShort ? ShortLaunch : LaunchTime);
    const float Remaining=float(FMath::Max(.001,Flight.Start+Flight.Duration-Clock()));
    GetWorldTimerManager().SetTimer(LandTimer,this,&ALoadbearerLord::LandCast,Remaining,false);
    ForceNetUpdate();
    PresentFlight();
}

void ALoadbearerLord::LandCast()
{
    using namespace LoadbearerCast;
    if(!HasAuthority() || Flight.Start<0. || Flight.Impact>=0.)return;
    Flight.Impact=Clock();
    ForceNetUpdate();
    PresentFlight();
    if(!Flight.bGround || IsMonsterDead())return;
    TArray<APawn*> Targets;
    MonsterTargeting::GatherAreaOpponents(GetWorld(),Flight.Point,BlastRadius+180.f,Targets);
    TSet<APawn*> Seen;
    for(APawn* Pawn:Targets)
    {
        if(IsMonsterDead() || IsActorBeingDestroyed())return;
        if(!MonsterTargeting::IsLivingOpponent(Pawn) || Seen.Contains(Pawn)) continue;
        const APawn* Body=MonsterTargeting::ContactBody(Pawn);
        if(!IsValid(Body))continue;
        const FVector P=Body->GetActorLocation();
        float Radius=32.f,Half=84.f;
        if(const ACharacter* Character=Cast<ACharacter>(Body))
            Character->GetCapsuleComponent()->GetScaledCapsuleSize(Radius,Half);
        const FVector Axis=FVector::UpVector*FMath::Max(0.f,Half-Radius);
        const FVector Near=FMath::ClosestPointOnSegment(Flight.Point,P-Axis,P+Axis);
        if(FVector::DistSquared(Near,Flight.Point)>FMath::Square(BlastRadius+Radius))continue;
        FCollisionQueryParams Q(SCENE_QUERY_STAT(LoadbearerCastCover),false,this);
        Q.AddIgnoredActor(Pawn);Q.AddIgnoredActor(Body);
        if(RangedAttackQuery::LineTraceTest(GetWorld(),this,Flight.Point+Flight.Normal*24.,Near,ECC_Visibility,Q))continue;
        Seen.Add(Pawn);
        const float Applied=UGameplayStatics::ApplyDamage(Pawn,FMath::Max(0.f,PhysicalAttack*AxeThrowDamageMultiplier),
            GetController(),this,UEnemyMeleeDamage::StaticClass());
        if(IsActorBeingDestroyed())return;
        if(Applied<=0.f || !MonsterTargeting::IsLivingOpponent(Pawn) || Pawn!=Body ||
           CombatControl::IsImmune(Pawn) || Pawn->ActorHasTag(TEXT("KnockbackImmune")) ||
           UPlayerKnockdownComponent::IsKnockedDownOrPending(Pawn) || UPlayerKnockdownComponent::IsPinned(Pawn))continue;
        if(auto* Move=Pawn->FindComponentByClass<UFPSCharacterMovementComponent>())
        {
            const FVector Away=(P-Flight.Point).GetSafeNormal2D(UE_SMALL_NUMBER,GetActorForwardVector());
            const float Weight=1.f-FMath::SmoothStep(0.f,BlastRadius,float(FVector::Dist2D(P,Flight.Point)));
            Move->ApplyImpactPush(Away,45.f+65.f*Weight);
        }
    }
}

void ALoadbearerLord::SetMonsterTarget(APawn* Target)
{
    if(!HasAuthority() || CombatTarget.Get()==Target)return;
    CombatTarget=Target;
    Readiness.Until=-1.;
}

void ALoadbearerLord::CancelReclaim()
{
    if(!bReclaiming)return;
    bReclaiming=false;
    PickupOpponent.Reset();
    NextPickupProbe=Clock()+1.25;
}

namespace LoadbearerReclaim
{
    // Range from the capsule axis to the planted handle, in centimetres.
    constexpr double Radius=235.*LoadbearerSize::Scale;
    constexpr double MaxPull=105.*LoadbearerSize::Scale;
    constexpr double HeightTolerance=60.*LoadbearerSize::Scale;
    constexpr double MaxTurn=48.;
    constexpr double MinThreat=245.*LoadbearerSize::Scale;
    constexpr double DrawStart=14./60.;
    constexpr double DrawEnd=28./60.;
    // A loose reach envelope, independent of mesh LOD and the flight yaw.
    const FVector Palm=FVector(146.,-102.,128.)*LoadbearerSize::Scale;

    static bool ClearReach(const ALoadbearerLord& Lord,const FVector& Grip,double Yaw)
    {
        const FVector Here=Lord.GetActorLocation();
        const double Floor=Here.Z-Lord.GetCapsuleComponent()->GetScaledCapsuleHalfHeight()-2.15;
        const FVector Catch=FVector(Here.X,Here.Y,Floor)+FRotator(0.,Yaw,0.).RotateVector(Palm);
        if(FMath::Abs(Grip.Z-Catch.Z)>HeightTolerance ||
           FVector::DistSquared2D(Here,Grip)>FMath::Square(Radius) ||
           FVector::DistSquared(Catch,Grip)>FMath::Square(MaxPull))return false;
        FCollisionQueryParams Q(SCENE_QUERY_STAT(LoadbearerShortPull),false,&Lord);
        const auto* World=Lord.GetWorld();
        const FVector Mid=(Grip+Catch)*.5+FVector::UpVector*24.;
        const auto Shape=FCollisionShape::MakeSphere(15.f*LoadbearerSize::Scale);
        return World && !World->LineTraceTestByChannel(Here+FVector::UpVector*42.,Grip,ECC_Visibility,Q) &&
            !World->SweepTestByChannel(Grip,Mid,FQuat::Identity,ECC_Visibility,Shape,Q) &&
            !World->SweepTestByChannel(Mid,Catch,FQuat::Identity,ECC_Visibility,Shape,Q);
    }
}

bool ALoadbearerLord::StartReclaim()
{
    using namespace LoadbearerReclaim;
    APawn* Target=CombatTarget.Get();
    auto* AI=Cast<AMonsterAIController>(GetController());
    auto* Movement=GetCharacterMovement();
    if(!HasAuthority() || !AI || !AI->bDecisionEnabled || AI->IsWandering() || !bDualReady ||
       !Motion.bUnbound || Motion.HasLeftAxe() || Motion.Pose!=ELoadbearerPose::Move ||
       IsMonsterBusy() || bChanging || SwingPose!=ELoadbearerPose::Idle ||
       Flight.Impact<0. || !Flight.bGround || !Movement->IsMovingOnGround() ||
       GetVelocity().SizeSquared2D()<FMath::Square(18.) ||
       !MonsterTargeting::IsLivingOpponent(Target))return false;
    const auto* BB=AI->GetBlackboardComponent();
    if(!BB || !BB->GetValueAsBool(TEXT("HasTarget")) || BB->GetValueAsBool(TEXT("Returning")) ||
       BB->GetValueAsBool(TEXT("Hold")) || BB->GetValueAsObject(TEXT("Target"))!=Target)return false;
    const FVector Here=GetActorLocation();
    const FVector Grip=LoadbearerCast::AxeAt(Flight,1.).GetLocation();
    const FVector Delta=Grip-Here;
    if(Delta.SizeSquared2D()>FMath::Square(Radius) ||
       (Delta.GetSafeNormal2D()|GetVelocity().GetSafeNormal2D())<.12 ||
       FVector::DistSquared2D(Here,Target->GetActorLocation())<FMath::Square(MinThreat) ||
       CanMonsterAttack(Target))return false;

    // Remain at the pursuit position. Only yaw yields to the reach.
    const double Yaw=GetActorRotation().Yaw;
    const double Facing=Delta.GetSafeNormal2D().Rotation().Yaw-Palm.Rotation().Yaw;
    const double Turn=FMath::Clamp(FMath::FindDeltaAngleDegrees(Yaw,Facing),-MaxTurn,MaxTurn);
    if(!ClearReach(*this,Grip,Yaw+Turn))return false;
    ReclaimYaw=float(Yaw);
    ReclaimTurn=float(Turn);
    PickupOpponent=Target;
    bReclaiming=true;
    AI->StopMovement();
    Movement->StopMovementImmediately();
    return true;
}

void ALoadbearerLord::AdvanceReclaim()
{
    using namespace LoadbearerReclaim;
    if(!HasAuthority() || !Motion.bUnbound || IsMonsterDead())return;
    const double Now=Clock();
    if(!bReclaiming)
    {
        if(Motion.HasLeftAxe() || Motion.Pose!=ELoadbearerPose::Move || Now<NextPickupProbe)return;
        NextPickupProbe=Now+.12;
        StartReclaim();
        return;
    }
    if(Motion.Pose!=ELoadbearerPose::Retrieve || bChanging || IsMonsterControlled() ||
       !GetCharacterMovement()->IsMovingOnGround())
    {
        CancelReclaim();
        return;
    }
    const double Age=Now-Motion.Started;
    if(!Motion.HasLeftAxe())
    {
        APawn* Target=PickupOpponent.Get();
        const auto* AI=Cast<AMonsterAIController>(GetController());
        const auto* BB=AI ? AI->GetBlackboardComponent() : nullptr;
        if(!BB || !AI->bDecisionEnabled || AI->IsWandering() || BB->GetValueAsBool(TEXT("Returning")) ||
           !BB->GetValueAsBool(TEXT("HasTarget")) || !MonsterTargeting::IsLivingOpponent(Target) ||
           BB->GetValueAsObject(TEXT("Target"))!=Target || Target!=CombatTarget.Get() ||
           Flight.Impact<0. || !Flight.bGround ||
           FVector::DistSquared2D(GetActorLocation(),Target->GetActorLocation())<FMath::Square(185.*BodyScale))
        {
            CancelReclaim();
            return;
        }
        const double Phase=FMath::SmoothStep(0.,DrawEnd,Age);
        SetActorRotation(FRotator(0.,ReclaimYaw+ReclaimTurn*Phase,0.));
        if(Age<DrawStart || (Age<FLoadbearerMotion::ReclaimContact && Now<NextPickupProbe))return;
        NextPickupProbe=Now+.08;
        // Only the short draw window needs dynamic obstruction checks.
        const FVector Grip=LoadbearerCast::AxeAt(Flight,1.).GetLocation();
        if(!ClearReach(*this,Grip,ReclaimYaw+ReclaimTurn))
        {
            CancelReclaim();
            return;
        }
        if(Age<FLoadbearerMotion::ReclaimContact)return;
        Motion.LeftSince=Motion.Started+FLoadbearerMotion::ReclaimContact;
        Motion.bFrontCarry=false;
        ForceNetUpdate();
    }
    if(Age>=Clips[int32(ELoadbearerPose::Retrieve)]->GetPlayLength())
    {
        CancelReclaim();
        AxeReadyAt=FMath::Max(AxeReadyAt,Now+.08);
    }
}

void ALoadbearerLord::PresentReclaim(double Now)
{
    using namespace LoadbearerReclaim;
    if(!Axe || !bPlanted || Motion.HasLeftAxe() || bLeftDropped || !bDualReady)return;
    if(Motion.Pose!=ELoadbearerPose::Retrieve)
    {
        if(bDrawingAxe)
        {
            // A stagger or lost target can interrupt even after the handle
            // reaches the hand. Restore this same axe without another hit.
            Axe->SetWorldTransform(LoadbearerCast::AxeAt(Flight,1.));
            bDrawingAxe=false;
        }
        return;
    }
    const double Age=Now-Motion.Started;
    if(Age<DrawStart || !GetMesh())return;
    const double Alpha=FMath::SmoothStep(DrawStart,DrawEnd,Age);
    const FTransform Planted=LoadbearerCast::AxeAt(Flight,1.);
    const FTransform Socket=FTransform(LeftRest)*GetMesh()->GetSocketTransform(TEXT("grip_l"));
    const FVector Lift=FVector::UpVector*(4.*Alpha*(1.-Alpha)*24.*BodyScale);
    const FVector Center=FMath::Lerp(Planted.GetLocation(),Socket.GetLocation(),Alpha)+Lift;
    Axe->SetWorldLocationAndRotation(Center,FQuat::Slerp(Planted.GetRotation(),Socket.GetRotation(),Alpha));
    bDrawingAxe=true;
}

void ALoadbearerLord::SyncLeftAxe()
{
    if(!Axe || !Motion.HasLeftAxe() || bLeftDropped || !GetMesh() || !bDualReady)return;
    bDrawingAxe=false;
    const FName Socket(TEXT("grip_l"));
    if(Axe->GetAttachParent()!=GetMesh() || Axe->GetAttachSocketName()!=Socket)
    {
        Axe->AttachToComponent(GetMesh(),FAttachmentTransformRules::SnapToTargetIncludingScale,Socket);
        if(AxeTail)AxeTail->Reset(*Axe);
    }
    const FTransform Local(LeftRest);
    if(!Axe->GetRelativeTransform().Equals(Local,.0001))Axe->SetRelativeTransform(Local);
}

void ALoadbearerLord::OnRep_Flight()
{
    if(HasActorBegunPlay())PresentFlight();
}
void ALoadbearerLord::PresentFlight()
{
    using namespace LoadbearerCast;
    if(!Axe || Flight.Start<0. || bPlanted || Motion.HasLeftAxe() || bLeftDropped)return;
    if(Axe->GetAttachParent())
    {
        Axe->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
        if(AxeTail)AxeTail->Reset(*Axe);
    }
    const double Now=Clock();
    const double U=Flight.Impact>=0. ? 1. : FMath::Clamp((Now-Flight.Start)/Flight.Duration,0.,1.);
    Axe->SetWorldTransform(AxeAt(Flight,U));
    if(Audio)PresentFlightAudio(Now);
    if(Flight.Impact>=0.)
    {
        bPlanted=true;
        const float Late=float(FMath::Max(0.,Now-Flight.Impact));
        if(Flight.bGround && Late<.16f)EmitAxeContact(Flight.Point,
            Plane(Flight,1.).RotateVector(FVector::ForwardVector),false,0,Late,true);
    }
}

void ALoadbearerLord::AdvanceSling(double ClipTime)
{
    using namespace LoadbearerCast;
    // Contact and damage run in the post-physics tick.
    if(ClipTime>=Clips[int32(ELoadbearerPose::Sling)]->GetPlayLength())CancelMonsterAttack();
}

struct FLoadbearerTether
{
    FTransform BackInv=FTransform::Identity,HandInv=FTransform::Identity;
    FVector Node[10]{},Velocity[10]{};
    FVector PreviousX=FVector::ForwardVector;
    TArray<FTransform> Poses;
    double Last=-1.;
    static constexpr double Size=LoadbearerSize::Scale;
    static constexpr double MaxSpan=168.43*Size;
    // Two moving masses: the end ring and the handle below it. The back
    // supplies only the upper pivot, never a fixed transform for the grip.
    FVector LastPivot=FVector::ZeroVector;
    FVector PinPos=FVector::ZeroVector,PinSpeed=FVector::ZeroVector;
    FVector HandlePos=FVector::ZeroVector,HandleSpeed=FVector::ZeroVector;
    bool bHanging=false;

    FTransform SuspendGrip(const FVector& Pivot,const FVector& Outside,double SideOfPivot,
                           double FloorZ,double Dt,bool bReset,bool bLow,
                           const FVector& Shoulder,const FVector& Elbow,const FVector& Wrist,const FVector& Palm)
    {
        const FVector Up=FVector::UpVector;
        const FVector Rear=FVector::CrossProduct(Up,Outside);
        const double ShoulderGap=FMath::Clamp(158.*Size-SideOfPivot,60.*Size,118.*Size);
        auto Reject=[&](const FVector& P,const FVector& Start,const FVector& End,double Radius)
        {
            const FVector D=P-FMath::ClosestPointOnSegment(P,Start,End);
            if(D.SizeSquared()>=Radius*Radius)return FVector::ZeroVector;
            return (D+Outside*.4+Rear*.55).GetSafeNormal(UE_SMALL_NUMBER,Outside)*(Radius-D.Size());
        };
        auto ClearArm=[&](const FVector& P,const FVector& Start,const FVector& End,double Radius)
        {
            const FVector D=P-FMath::ClosestPointOnSegment(P,Start,End);
            if(D.SizeSquared()>=Radius*Radius)return FVector::ZeroVector;
            // Bias the cord over the outside rear of the elbow pad, so it
            // cannot switch sides when an elbow passes through the chord.
            return (D+(Outside*14.+Rear*22.+Up*8.)*Size).GetSafeNormal(UE_SMALL_NUMBER,Outside)*(Radius-D.Size());
        };
        const bool bNew=!bHanging || bReset || FVector::DistSquared(Pivot,LastPivot)>FMath::Square(185.);
        if(bNew)
        {
            LastPivot=Pivot;
            PinPos=Pivot+Outside*ShoulderGap+Rear*(65.*Size)-
                Up*FMath::Sqrt(FMath::Square(166.7*Size)-ShoulderGap*ShoulderGap-FMath::Square(65.*Size));
            HandlePos=PinPos-Up*(40.*Size);
            PinSpeed=HandleSpeed=FVector::ZeroVector;
            bHanging=true;
        }
        const int32 Steps=FMath::Clamp(FMath::CeilToInt(Dt*(bLow?60.:120.)),1,6);
        const double H=Dt/Steps;
        const double PinDamping=FMath::Exp(-4.6*H),GripDamping=FMath::Exp(-6.*H);
        const FVector Gravity=Up*(-980.*H*H);
        for(int32 I=1;I<=Steps;++I)
        {
            const FVector Origin=FMath::Lerp(LastPivot,Pivot,double(I)/Steps);
            const FVector PrevPin=PinPos,PrevHandle=HandlePos;
            PinPos+=PinSpeed*(H*PinDamping)+Gravity;
            HandlePos+=HandleSpeed*(H*GripDamping)+Gravity;
            for(int32 Pass=0;Pass<4;++Pass)
            {
                // The collar routes the upper links outside the right shoulder.
                // Keep the loaded end below that guide even in a fast jump.
                PinPos.Z=FMath::Min(PinPos.Z,Origin.Z-70.*Size);
                FVector Offset=(PinPos-Origin).GetClampedToMaxSize(166.7*Size);
                const double Side=Offset|Outside;
                const double Out=FMath::Clamp(Side,ShoulderGap,150.*Size);
                Offset-=Outside*Side;
                Offset.Z=FMath::Min(Offset.Z,-70.*Size);
                const double Available=FMath::Sqrt(FMath::Max(0.,FMath::Square(166.7*Size)-Out*Out));
                PinPos=Origin+Outside*Out+Offset.GetClampedToMaxSize(Available);
                FVector Shaft=(PinPos-HandlePos).GetSafeNormal(UE_SMALL_NUMBER,Up);
                if(Shaft.Z<.55)
                    Shaft=Shaft.GetSafeNormal2D(UE_SMALL_NUMBER,Outside)*FMath::Sqrt(1.-.55*.55)+Up*.55;
                if(Pass!=3)PinPos-=(PinPos-HandlePos-Shaft*(40.*Size))*.36;
                HandlePos=PinPos-Shaft*(40.*Size);
                HandlePos.Z=FMath::Max(HandlePos.Z,FloorZ+43.*Size);
                if(Pass<3 && !bLow)
                {
                    // Project the cord as well as the handle. Moving only
                    // an individual ring would open gaps in a loaded chain.
                    for(const double Ratio : {.40,.54,.68,.82})
                    {
                        const FVector Point=FMath::Lerp(Origin,PinPos,Ratio);
                        const FVector High=ClearArm(Point,Shoulder,Elbow,45.*Size);
                        const FVector Low=ClearArm(Point,Elbow,Wrist,37.*Size);
                        PinPos+=(High.SizeSquared()>Low.SizeSquared()?High:Low)*(.79/Ratio);
                    }
                    for(const double Factor : {1.,0.,-.84})
                    {
                        const FVector Point=HandlePos+Factor*(PinPos-HandlePos);
                        const FVector Push=Reject(Point,Elbow,Wrist,36.*Size)+Reject(Point,Wrist,Palm,34.*Size);
                        if(Factor>0.)PinPos+=Push;
                        else HandlePos+=Push/(1.-Factor);
                    }
                }
            }
            PinSpeed=bNew ? FVector::ZeroVector : ((PinPos-PrevPin)/H).GetClampedToMaxSize(1120.);
            HandleSpeed=bNew ? FVector::ZeroVector : ((HandlePos-PrevHandle)/H).GetClampedToMaxSize(1160.);
        }
        LastPivot=Pivot;
        const FVector Axis=(PinPos-HandlePos).GetSafeNormal(UE_SMALL_NUMBER,Up);
        return FTransform(FRotationMatrix::MakeFromZX(Axis,Outside).ToQuat(),HandlePos,FVector(Size));
    }

};

void ALoadbearerLord::GatherFetterAssets(TArray<FSoftObjectPath>& Out,bool bVisuals)
{
    using namespace LoadbearerCast;
    Out.AddUnique(FSoftObjectPath(BodyPath));
    Out.AddUnique(FSoftObjectPath(StonePath));
    Out.AddUnique(FSoftObjectPath(FrontHoldPath));
    if(!bVisuals)return;
    for(const TCHAR* Path:{GripPath,LinkPath})Out.AddUnique(FSoftObjectPath(Path));
}

void ALoadbearerLord::EquipFetters()
{
    using namespace LoadbearerCast;
    // This runs at spawn, not at detachment. Both forms now have an explicit
    // world speed and their own distance-matched sequence.
    auto* M=GetMesh();
    UnboundBody=Cast<USkeletalMesh>(FSoftObjectPath(BodyPath).TryLoad());
    if(!M->GetSkeletalMeshAsset() || !UnboundBody ||
       UnboundBody->GetSkeleton()!=M->GetSkeletalMeshAsset()->GetSkeleton())
    {
        UnboundBody=nullptr;
        return;
    }
    FrontHold=Cast<UAnimSequence>(FSoftObjectPath(FrontHoldPath).TryLoad());
    const bool bVisual=bLocalPresentation && Axe!=nullptr;
    const auto& Ref=M->GetSkeletalMeshAsset()->GetRefSkeleton();
    const int32 Hand=Ref.FindBoneIndex(TEXT("hand_r")),Mount=Ref.FindBoneIndex(TEXT("stele"));
    if(Hand<0 || Mount<0)return;
    TArray<FTransform> Rest=Ref.GetRefBonePose();
    for(int32 I=1;I<Rest.Num();++I)Rest[I]*=Rest[Ref.GetParentIndex(I)];
    // The separate collar and its eye must already be visible before the pull.
    // Preserve the first-phase welded hit boxes until the real detach event.
    // Keep this mesh on the dedicated server too. A swap at the instant
    // of release could publish a reference-pose socket as the first sample.
    auto* Welded=M->GetPhysicsAsset();
    M->SetSkeletalMeshAsset(UnboundBody);
    M->SetPhysicsAsset(Welded,true);
    bHasDrape=bVisual && !UnboundBody->GetMeshClothingAssets().IsEmpty();
    if(!UnboundBody->GetMeshClothingAssets().IsEmpty())
    {
        M->ClothBlendWeight=0.f;
        M->SuspendClothingSimulation();
    }
    if(!Cast<UFatZombieAnimInstance>(M->GetAnimInstance()))
        M->SetAnimInstanceClass(UFatZombieAnimInstance::StaticClass());
    Tether=MakeShared<FLoadbearerTether>();
    Tether->HandInv=Rest[Hand].Inverse();
    Tether->BackInv=Rest[Mount].Inverse();
    const auto Setup=[this](UStaticMeshComponent* Prop,const TCHAR* Path)
    {
        AddInstanceComponent(Prop);
        Prop->SetMobility(EComponentMobility::Movable);
        Prop->SetStaticMesh(Cast<UStaticMesh>(FSoftObjectPath(Path).TryLoad()));
        Prop->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Prop->SetGenerateOverlapEvents(false);
        Prop->SetCanEverAffectNavigation(false);
        Prop->SetVisibleInRayTracing(false);
        Prop->bAffectDistanceFieldLighting=false;
        Prop->bReceivesDecals=false;
        // Keep the damaging slab visible throughout actor relevance. Limit
        // only the small, non-gameplay fittings, never its physics body.
        if(Prop!=Stone.Get())Prop->SetCullDistance(5000.f);
        Prop->SetVisibility(false);
        Prop->SetupAttachment(GetRootComponent());
        Prop->RegisterComponent();
    };
    Stone=NewObject<UStaticMeshComponent>(this);
    Setup(Stone,StonePath);
    // A late-joining proxy can skip the entire mounted phase.
    Stone->SetWorldScale3D(FVector(BodyScale));
    if(!Stone->GetStaticMesh()) { UnboundBody=nullptr;return; }
    StoneBody=NewObject<ULoadbearerStoneBody>(this);
    AddInstanceComponent(StoneBody);
    StoneBody->RegisterComponent();
    // The dedicated server has no axe component, but it still evaluates
    // hand_r. Use the same finalized pose as the listen host.
    if(!DragPoseHandle.IsValid())
        DragPoseHandle=M->RegisterOnBoneTransformsFinalizedDelegate(
            FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateUObject(this,&ThisClass::FinalizeAxePose));
    if(bVisual)
    {
        ChainHaft=NewObject<UStaticMeshComponent>(this);
        FetterLinks=NewObject<UInstancedStaticMeshComponent>(this);
        Setup(ChainHaft,GripPath);Setup(FetterLinks,LinkPath);
        Tether->Poses.Init(FTransform::Identity,19);
        FetterLinks->SetCastShadow(false);
        FetterLinks->AddInstances(Tether->Poses,false,false,false);
    }
    UpdateFetters();
}

void ALoadbearerLord::ApplyUnboundBody()
{
    if(!UnboundBody || bBodyChanged)return;
    bBodyChanged=true;
    auto* M=GetMesh();
    if(bHasDrape)M->SuspendClothingSimulation();
    if(M->GetSkeletalMeshAsset()!=UnboundBody)M->SetSkeletalMeshAsset(UnboundBody);
    M->SetPhysicsAsset(UnboundBody->GetPhysicsAsset(),true);
    if(!Cast<UFatZombieAnimInstance>(M->GetAnimInstance()))
        M->SetAnimInstanceClass(UFatZombieAnimInstance::StaticClass());
    bHasDrape=bLocalPresentation && !UnboundBody->GetMeshClothingAssets().IsEmpty();
    bDrapeVisible=false;
    DrapeProbe=0.f;
    M->SetForcedLOD(0);
    if(bHasDrape){M->ClothBlendWeight=0.f;M->SuspendClothingSimulation();}
    // The mesh and active sequence stayed the same. Do not start a second
    // blend in the middle of the tear or restart the solver.
    if(Tether) Tether->Last=-1.;
}

void ALoadbearerLord::UpdateFetters()
{
    using namespace LoadbearerCast;
    if(!Tether || !Stone || !StoneBody || !GetWorld())return;
    auto& Rig=*Tether;
    auto* M=GetMesh();
    if(IsMonsterDead())
    {
        if(!Motion.bUnbound && Stone->GetAttachParent()!=M)
        {
            Stone->AttachToComponent(M,FAttachmentTransformRules::KeepWorldTransform,TEXT("stele"));
            Stone->SetRelativeTransform(Back*Rig.BackInv);
        }
        if(ChainHaft)ChainHaft->SetVisibility(false);
        if(FetterLinks)FetterLinks->SetVisibility(false);
        return;
    }
    const double Now=GetWorld()->GetTimeSeconds();
    const double Elapsed=Now-Rig.Last;
    if(Elapsed<=0.)return;
    const bool bLow=M->GetPredictedLODLevel()>1;
    const bool bCast=Motion.Pose==ELoadbearerPose::Cast;
    if(!HasAuthority() && bLow && Elapsed<.05 && !bCast && !Motion.bUnbound)return;
    const bool bReset=Rig.Last<0. || Elapsed>.135;
    Rig.Last=Now;
    const double Delta=FMath::Clamp(Elapsed,.001,.05);
    const double Time=Motion.ClipSeconds(Clock()-Motion.Started);
    const FTransform Base=Rig.BackInv*M->GetSocketTransform(TEXT("stele"));
    const FTransform Hand=Rig.HandInv*M->GetSocketTransform(TEXT("hand_r"));
    const FTransform Mounted=Back*Base;
    const FVector Outside=GetActorRightVector();
    const FVector Hanger=Mounted.TransformPosition(FVector(-69.,0.,14.));
    const double CatchFrame=Time*60.;
    const bool bCaught=Motion.bUnbound || (bCast && Time>=GrabTime);
    FTransform PalmGrip=InHand*Hand;
    if(HasAuthority() && Motion.Pose==ELoadbearerPose::Resonance)
    {
        // FK palm pad (0,-18,-18) in the Blender bind basis. The forearm
        // carries the shackle independently while the fingers grip the edge.
        LiftPalm=M->GetSocketLocation(TEXT("hand_r"))+Hand.TransformVector(FVector(0.,18.,-18.));
    }
    if(Motion.Pose==ELoadbearerPose::Resonance || Motion.Pose==ELoadbearerPose::StoneBreak)
    {
        // Slip the grip into the crook of the bracer so the palm is free.
        // Feed the same endpoint to the server's cables and the visible links.
        const double Loop=Motion.Pose==ELoadbearerPose::StoneBreak ?
            1.-FMath::SmoothStep(4.,29.,CatchFrame) :
            FMath::SmoothStep(42.,62.,CatchFrame)*(1.-FMath::SmoothStep(
                double(LoadbearerBeat::End+4),double(LoadbearerBeat::End+28),CatchFrame));
        if(Loop>0.)
        {
            const FVector Wrist=M->GetSocketLocation(TEXT("hand_r"));
            const FVector Backward=(M->GetSocketLocation(TEXT("lowerarm_r"))-Wrist).GetSafeNormal();
            const FVector Seat=Wrist+(Outside*16.+Backward*11.)*BodyScale;
            const FVector Down=(-FVector::UpVector+Outside*.12).GetSafeNormal();
            const FQuat Axis=FRotationMatrix::MakeFromZX(Down,Outside).ToQuat();
            PalmGrip.SetRotation(FQuat::Slerp(PalmGrip.GetRotation(),Axis,Loop));
            PalmGrip.SetLocation(FMath::Lerp(PalmGrip.GetLocation(),Seat,Loop));
        }
    }
    const FVector Shoulder=(!bCaught && !bLow) ? M->GetSocketLocation(TEXT("upperarm_r")) : FVector::ZeroVector;
    if(!Motion.bUnbound && !StoneBody->IsLive())
    {
        Stone->SetWorldTransform(Mounted);
        if(ChainHaft)Stone->SetVisibility(true);
    }
    StoneBody->FollowGrip(Mounted,PalmGrip.TransformPosition(FVector(0.,0.,40.)));
    if(!ChainHaft || !FetterLinks)return;
    FTransform Haft=PalmGrip;
    if(!bCaught)
    {
        const double FloorZ=GetActorLocation().Z-GetCapsuleComponent()->GetScaledCapsuleHalfHeight()-2.15;
        const FVector Elbow=bLow ? Hanger : M->GetSocketLocation(TEXT("lowerarm_r"));
        const FVector PowerWrist=bLow ? Hanger : M->GetSocketLocation(TEXT("hand_r"));
        Haft=Rig.SuspendGrip(Hanger,Outside,(Hanger-GetActorLocation())|Outside,FloorZ,Delta,bReset,bLow,
                             Shoulder,Elbow,PowerWrist,PalmGrip.GetLocation());
        if(bCast && CatchFrame>CatchStart)
        {
            // Sync only during the intercept. Use the current hand transform
            // for first contact, so the thumb can close without a final pop.
            const FTransform CatchPose=(Flight.bShort ? At(CatchNearTrack,CatchFrame-CatchStart)
                : At(CatchTrack,CatchFrame-CatchStart))*RigFrame();
            const double Guide=FMath::SmoothStep(CatchStart,192.,CatchFrame);
            const FTransform Free=Haft;
            Haft.Blend(Free,CatchPose,Guide);
            if(CatchFrame>=CatchContact)Haft=PalmGrip;
            else if(CatchFrame>=195.)
            {
                const FTransform Arriving=Haft;
                Haft.Blend(Arriving,PalmGrip,FMath::SmoothStep(195.,CatchContact,CatchFrame));
            }
            const FVector Cord=Haft.TransformPosition(FVector(0.,0.,40.))-Hanger;
            Haft.AddToTranslation(Cord.GetClampedToMaxSize(Rig.MaxSpan)-Cord);
        }
    }
    else Rig.bHanging=false;
    ChainHaft->SetWorldTransform(Haft);
    if(!ChainHaft->IsVisible())ChainHaft->SetVisibility(true);
    // After release the endpoints must both be sampled after physics.
    if(!Motion.bUnbound)PoseFetterLinks(float(Elapsed));
}

void ALoadbearerLord::PoseFetterLinks(float Elapsed)
{
    using namespace LoadbearerCast;
    if(!FetterLinks || !ChainHaft || !Tether || !Stone || IsMonsterDead())return;
    auto& Rig=*Tether;
    const auto* M=GetMesh();
    const bool bLow=M->GetPredictedLODLevel()>1;
    const double Delta=FMath::Clamp(double(Elapsed),.001,.05);
    const bool bReset=Elapsed>.135f;
    const bool bCast=Motion.Pose==ELoadbearerPose::Cast;
    const double CatchFrame=bCast ? Motion.ClipSeconds(Clock()-Motion.Started)*60. : 0.;
    const bool bCaught=Motion.bUnbound || CatchFrame>=GrabTime*60.;
    const bool bSwing=Motion.Pose==ELoadbearerPose::Sling;
    const FVector Outside=GetActorRightVector();
    const FVector Shoulder=(!bCaught && !bLow) ? M->GetSocketLocation(TEXT("upperarm_r")) : FVector::ZeroVector;
    const FTransform Load=Stone->GetComponentTransform();
    const FTransform Haft=ChainHaft->GetComponentTransform();
    const FVector B=Haft.TransformPosition(FVector(0.,0.,40.));
    const bool bPhysical=Motion.bUnbound && StoneBody && StoneBody->IsLive();
    const FVector A=bPhysical ? StoneBody->ChainPoint(2) : ULoadbearerStoneBody::Bridle(Load,B);
    const FTransform Relative=FetterLinks->GetComponentTransform().Inverse();
    // Each visual span has physical endpoints. Slack falls between the
    // links, it cannot bend the load or move the split above a taut chord.
    auto Strand=[&](FVector Start,FVector End,int32 First,int32 Count,double Rest,FVector Guide)
    {
        const FVector Span=End-Start;
        const double Length=Span.Size();
        const FVector Axis=Span.GetSafeNormal(UE_SMALL_NUMBER,FVector::UpVector);
        const FVector Normal=FVector::VectorPlaneProject(-FVector::UpVector,Axis);
        const FVector Down=(Normal+FVector::VectorPlaneProject(Guide,Axis)*.13).GetSafeNormal(UE_SMALL_NUMBER,Outside);
        const double Sag=.415*FMath::Sqrt(FMath::Max(0.,Rest*Rest*BodyScale*BodyScale-Length*Length));
        const double ZMin=FMath::Min(GetActorLocation().Z-GetCapsuleComponent()->GetScaledCapsuleHalfHeight()+6.,
                                      FMath::Min(Start.Z,End.Z));
        auto Point=[&](double T)
        {
            FVector P=Start+Span*T+Down*(4.*Sag*T*(1.-T));
            P.Z=FMath::Max(ZMin,P.Z);
            return P;
        };
        FVector X=Guide;
        for(int32 J=0;J<Count;++J)
        {
            const FVector P=Point(double(J)/Count),Q=Point(double(J+1)/Count);
            const FVector Z=(Q-P).GetSafeNormal(UE_SMALL_NUMBER,Axis);
            const FQuat BaseQ=FRotationMatrix::MakeFromZX(Z,X).ToQuat();
            X=BaseQ.GetAxisX();
            const FQuat Rotation=((J+First)&1) ? FQuat(Z,UE_HALF_PI)*BaseQ : BaseQ;
            Rig.Poses[First+J]=FTransform(Rotation,(P+Q)*.5,FVector(BodyScale,BodyScale,FMath::Clamp((Q-P).Size()/19.4,.91*BodyScale,1.27*BodyScale)))*Relative;
        }
    };
    const FVector YokeAxis=Load.GetUnitAxis(EAxis::X);
    const FVector Toward=(B-A).GetSafeNormal(UE_SMALL_NUMBER,FVector::UpVector);
    Rig.Poses[8]=FTransform(FRotationMatrix::MakeFromZX(Toward,YokeAxis).ToQuat(),A,FVector(1.43,1.32,1.08)*BodyScale)*Relative;
    Strand(Load.TransformPosition(FVector(-69.,0.,14.)),A,9,5,96.,-YokeAxis);
    Strand(Load.TransformPosition(FVector(69.,0.,14.)),A,14,5,96.,YokeAxis);
    if(bPhysical)
    {
        const FVector N1=StoneBody->ChainPoint(0),N2=StoneBody->ChainPoint(1);
        Strand(B,N1,0,3,60.,Haft.GetUnitAxis(EAxis::X));
        Strand(N1,N2,3,3,59.,Haft.GetUnitAxis(EAxis::X));
        Strand(N2,A,6,2,49.55,YokeAxis);
        FetterLinks->BatchUpdateInstancesTransforms(0,Rig.Poses,false,true,true);
        if(!FetterLinks->IsVisible())FetterLinks->SetVisibility(true);
        return;
    }
    // Eight hanging rings. Endpoint positions are real attachment transforms, including
    // before the grab. A straight fallback is used only for initialization or large teleports.
    const bool bInit=bReset || FVector::DistSquared(A,Rig.Node[0])>FMath::Square(160.) ||
        FVector::DistSquared(B,Rig.Node[9])>FMath::Square(160.);
    if(bInit)
    {
        for(int32 I=0;I<=9;++I)
        {
            const double U=I/9.;
            Rig.Node[I]=FMath::Lerp(A,B,U)-FVector::UpVector*(FMath::Sin(UE_PI*U)*30.);
            Rig.Velocity[I]=FVector::ZeroVector;
        }
        Rig.PreviousX=GetActorRightVector();
    }
    const FVector OldA=Rig.Node[0],OldB=Rig.Node[9];
    const int32 Steps=bLow ? 1 : FMath::Clamp(FMath::CeilToInt(Delta*120.),1,6);
    const double H=Delta/Steps;
    const double Damping=FMath::Exp(-5.4*H);
    const double Floor=GetActorLocation().Z-GetCapsuleComponent()->GetScaledCapsuleHalfHeight()+8.;
    const double Stretch=FMath::Max(1.,FVector::Distance(A,B)/(168.55*BodyScale));
    const bool bReceiving=bCast && CatchFrame>=CatchContact;
    const bool bGuardHand=(bCaught || bReceiving) && !bLow && !bSwing;
    const bool bLoose=!bCaught && !bReceiving;
    const FVector Hip=bLoose && !bLow ? M->GetSocketLocation(TEXT("thigh_r")) : FVector::ZeroVector;
    const FVector Palm=Haft.GetLocation();
    const FVector Wrist=bGuardHand ? M->GetSocketLocation(TEXT("hand_r")) : Palm;
    const FVector Butt=Palm-Haft.GetUnitAxis(EAxis::Z)*33.;
    for(int32 Step=1;Step<=Steps;++Step)
    {
        FVector Prev[10];
        Rig.Node[0]=FMath::Lerp(OldA,A,double(Step)/Steps);
        Rig.Node[9]=FMath::Lerp(OldB,B,double(Step)/Steps);
        for(int32 I=1;I<9;++I)
        {
            Prev[I]=Rig.Node[I];
            const FVector Pull=bLoose ? Outside*(105.*FMath::Sin(UE_PI*I/9.)) : FVector::ZeroVector;
            Rig.Node[I]+=Rig.Velocity[I]*(Damping*H)+(Pull-FVector::UpVector*980.)*(H*H);
        }
        // Tension depends on actual eye separation, never on a clip marker.
        const FVector SpanNow=Rig.Node[9]-Rig.Node[0];
        const double Tension=FMath::SmoothStep(158.,168.55,SpanNow.Size()/BodyScale);
        if(Tension>0.)
            for(int32 I=1;I<9;++I)
                Rig.Node[I]=FMath::Lerp(Rig.Node[I],Rig.Node[0]+SpanNow*((17.05+19.4*(I-1))/168.55),Tension);
        const int32 Iter=bLow ? 4 : 12;
        for(int32 J=0;J<Iter;++J)
        {
            for(int32 K=0;K<9;++K)
            {
                const int32 I=(J&1) ? 8-K : K;
                const FVector Span=Rig.Node[I+1]-Rig.Node[I];
                const double Rest=(I==0 ? 17.05 : (I==8 ? 15.7 : 19.4))*Stretch*BodyScale;
                const FVector Diff=Span-Span.GetSafeNormal(UE_SMALL_NUMBER,Outside)*Rest;
                const double Weight=I==0 ? 0. : (I==8 ? 1. : .5);
                Rig.Node[I]+=Diff*Weight;Rig.Node[I+1]-=Diff*(1.-Weight);
            }
            for(int32 I=1;I<9;++I)
            {
                FVector& P=Rig.Node[I];
                if(bGuardHand && I>=5 && (J==4 || J==8 || J+1==Iter))
                {
                    const FVector Closest=FMath::ClosestPointOnSegment(P,Wrist,Palm);
                    if(FVector::DistSquared(P,Closest)<FMath::Square(25.*BodyScale))
                        P=Closest+(P-Closest).GetSafeNormal(UE_SMALL_NUMBER,Outside)*(25.*BodyScale);
                    const FVector Shaft=FMath::ClosestPointOnSegment(P,Butt,Palm);
                    if(FVector::DistSquared(P,Shaft)<FMath::Square(17.*BodyScale))
                        P=Shaft+(P-Shaft).GetSafeNormal(UE_SMALL_NUMBER,Outside)*(17.*BodyScale);
                }
                P.Z=FMath::Max(P.Z,Floor);
                if(bLoose && !bLow && (J==4 || J==8 || J+1==Iter))
                {
                    const FVector Nearest=FMath::ClosestPointOnSegment(P,Shoulder,Hip);
                    const FVector Offset=P-Nearest;
                    if(Offset.SizeSquared()<FMath::Square(33.*BodyScale))
                        P=Nearest+Offset.GetSafeNormal(UE_SMALL_NUMBER,Outside)*(33.*BodyScale);
                }
                if(!Motion.bUnbound && I<=4)
                {
                    FVector Local=Load.InverseTransformPosition(P);
                    if(Local.X>-65. && FMath::Abs(Local.Y)<53. && Local.Z>-12. && Local.Z<75.)
                    {
                        Local.X=-65.;
                        P=Load.TransformPosition(Local);
                    }
                }
            }
        }
        for(int32 I=1;I<9;++I)Rig.Velocity[I]=((Rig.Node[I]-Prev[I])/H).GetClampedToMaxSize(1180.);
    }
    FVector X=Rig.PreviousX;
    for(int32 I=0;I<8;++I)
    {
        const FVector Z=(Rig.Node[I+2]-Rig.Node[I]).GetSafeNormal(UE_SMALL_NUMBER,FVector::UpVector);
        const FQuat Q=FRotationMatrix::MakeFromZX(Z,X).ToQuat();
        X=Q.GetAxisX();
        if(!I)Rig.PreviousX=X;
        Rig.Poses[I]=FTransform((I&1) ? FQuat(Z,UE_HALF_PI)*Q : Q,Rig.Node[I+1],FVector(BodyScale))*Relative;
    }
    FetterLinks->BatchUpdateInstancesTransforms(0,Rig.Poses,false,true,true);
    if(!FetterLinks->IsVisible())FetterLinks->SetVisibility(true);
}
