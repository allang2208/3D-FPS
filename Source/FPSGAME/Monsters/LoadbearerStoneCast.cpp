#include "LoadbearerLord.h"
#include "LoadbearerStoneBody.h"
#include "MonsterDamageBalance.h"
#include "MonsterTargeting.h"
#include "MonsterSpellAim.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Movement/EntityBodyContact.h"
#include "FPSCombatHealthComponent.h"
#include "../Movement/PlayerKnockdownComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Skills/EnemyAttackDamage.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"

namespace LoadbearerStone
{
    constexpr double Travel=84.*LoadbearerSize::Scale;
    constexpr double LastStep=53.;
    double StepAt(double Frame)
    {
        const double U=FMath::Clamp((Frame-FLoadbearerMotion::StoneLock)/(LastStep-FLoadbearerMotion::StoneLock),0.,1.);
        return U*U*U*(10.+U*(-15.+6.*U));
    }


}

FVector ALoadbearerLord::PredictStoneAim(const APawn* Body) const
{
    const FVector Current=Body->GetActorLocation();
    if(Body->GetVelocity().SizeSquared2D()<100.)return Current;
    const double Age=FMath::Max(0.,Clock()-Motion.Started);
    const bool bSweep=Motion.Pose==ELoadbearerPose::StoneSweep;
    const bool bNear=FVector::DistSquared2D(Current,GetActorLocation())<FMath::Square(FLoadbearerMotion::StoneSplit*BodyScale);
    const float Horizon=float(FMath::Max(0.,(bSweep ? 60. : (bNear ? 74. : 80.))/60.-Age));
    // The shared predictor sweeps the target capsule. Reject leading through
    // a corner or beyond the physical reach of this particular weapon.
    const FVector Predicted=MonsterSpellAim::PredictTargetPosition(this,Body,Horizon,315.f*BodyScale,.98f);
    const FVector Delta=Predicted-Current;
    for(double Fraction : {1.,.5})
    {
        const FVector Point=Current+Delta*Fraction;
        const double Range=FVector::Dist2D(Point,GetActorLocation())/BodyScale;
        const double Min=bSweep ? FLoadbearerMotion::SweepMin-36. : FLoadbearerMotion::StoneMin;
        const double Max=bSweep ? FLoadbearerMotion::StoneMin+45. : FLoadbearerMotion::StoneMax;
        if(Range>=Min && Range<=Max &&
           MonsterSpellAim::ClearSegment(this,Body,GetPawnViewLocation(),Point))return Point;
    }
    return Current;
}

bool ALoadbearerLord::CanStepWithStone(const APawn* Target,FVector& Landing,float& Range,FVector& StepEnd,
                                       const FVector* Intercept) const
{
    using namespace LoadbearerStone;
    const APawn* Body=MonsterTargeting::ContactBody(Target);
    auto* Move=GetCharacterMovement();
    if(!IsValid(Body) || !Move->IsMovingOnGround())return false;
    const FVector Start=GetActorLocation();
    const FVector Delta=(Intercept ? *Intercept : Body->GetActorLocation())-Start;
    const FVector Dir=Delta.GetSafeNormal2D();
    if(Dir.IsNearlyZero() || Delta.Size2D()/BodyScale<FLoadbearerMotion::StoneMin-45. ||
        Delta.Size2D()/BodyScale>FLoadbearerMotion::StoneMax+35.)return false;
    // Store range in authored units for clip selection; site and traces remain in world space.
    Range=FMath::Clamp(float(Delta.Size2D()/BodyScale),FLoadbearerMotion::StoneMin,FLoadbearerMotion::StoneMax);
    if(const auto* Contacts=GetWorld()->GetSubsystem<UEntityContactSubsystem>())
        if(Contacts->ClampMeleeLungeDelta(this,Body,Dir,float(Travel))+.01f<Travel)return false;
    const auto* Capsule=GetCapsuleComponent();
    const double Half=Capsule->GetScaledCapsuleHalfHeight();
    const FVector Up=FVector::UpVector;
    const FVector Floor=Start-Up*(Half+2.15);
    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(ECC_WorldStatic);
    Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
    FCollisionQueryParams Q(SCENE_QUERY_STAT(LoadbearerStoneLanding),false,this);
    Q.AddIgnoredActor(Target);Q.AddIgnoredActor(Body);
    auto Locate=[&](double Offset,FVector& Point)
    {
        const FVector Site=Floor+Dir*Offset;
        FHitResult Hit;
        if(!GetWorld()->LineTraceSingleByObjectType(Hit,Site+Up*66.,Site-Up*66.,Objects,Q) ||
            Hit.bStartPenetrating || !Move->IsWalkable(Hit) || Cast<APawn>(Hit.GetActor()))return false;
        Point=Hit.ImpactPoint;
        return true;
    };
    FVector Foot,Middle;
    if(!Locate(Travel*.5,Middle) || !Locate(Travel,Foot) || !Locate(Range*BodyScale,Landing))return false;
    if(FMath::Abs(Foot.Z-Floor.Z)>15. || FMath::Abs(Middle.Z-.5*(Floor.Z+Foot.Z))>6. ||
       FMath::Abs(Landing.Z-Foot.Z)>24.)return false;
    StepEnd=Foot+Up*(Half+2.15);
    // Floor traces never authorize crossing a pawn or solid blocker.
    const FCollisionResponseParams Response(Capsule->GetCollisionResponseToChannels());
    FCollisionQueryParams Path(SCENE_QUERY_STAT(LoadbearerStepPath),false,this);
    const auto Shape=FCollisionShape::MakeCapsule(Capsule->GetScaledCapsuleRadius(),float(Half-3.));
    return !GetWorld()->SweepTestByChannel(Start,StepEnd,FQuat::Identity,Capsule->GetCollisionObjectType(),Shape,Path,Response);
}

bool ALoadbearerLord::CommitStoneStep()
{
    using namespace LoadbearerStone;
    APawn* Target=AimPawn.Get();
    if(!MonsterTargeting::IsLivingOpponent(Target) || !HasAxeSight(Target,Target->GetActorLocation()))return false;
    FVector Goal;
    float Range=0.f;
    const APawn* Body=MonsterTargeting::ContactBody(Target);
    if(!IsValid(Body))return false;
    const FVector Intercept=PredictStoneAim(Body);
    if(!CanStepWithStone(Target,Goal,Range,StoneStepEnd,&Intercept) &&
       !CanStepWithStone(Target,Goal,Range,StoneStepEnd))return false;
    StoneStepStart=GetActorLocation();
    const FVector Axis=(Goal-StoneStepStart).GetSafeNormal2D();
    if((Axis|GetActorForwardVector())<.965)return false;
    // Terrain blocks the physical swing itself. Never warp a moving stone
    // to match a probe, or snap the actor around a live attachment.
    StoneStrikePoint=Goal;
    Motion.StoneRange=Range;
    LungeBody=Body;
    AimPawn.Reset();
    ForceNetUpdate();
    return true;
}

void ALoadbearerLord::AdvanceStoneSweep(double ClipTime)
{
    if(!HasAuthority() || !Motion.IsChainSweep())return;
    if(Motion.Pose==ELoadbearerPose::StoneReturn)
    {
        if(ClipTime>=Clips[int32(ELoadbearerPose::StoneReturn)]->GetPlayLength())CancelMonsterAttack();
        return;
    }
    if(Motion.StoneRange<=0.f)
    {
        APawn* Victim=AimPawn.Get();
        const APawn* Body=IsValid(Victim) ? MonsterTargeting::ContactBody(Victim) : nullptr;
        if(!IsValid(Body) || !MonsterTargeting::IsLivingOpponent(Victim) ||
           !HasAxeSight(Victim,Body->GetActorLocation()) || !GetCharacterMovement()->IsMovingOnGround())
        {
            CancelMonsterAttack();
            return;
        }
        // The left foot braces inside the animation; no capsule lunge.
        // Commit a horizontal plane once and allow a dodge after lock.
        const FVector Center=PredictStoneAim(Body);
        StoneStepStart=GetActorLocation();
        const FVector Axis=(Center-StoneStepStart).GetSafeNormal2D();
        if((Axis|GetActorForwardVector())<.94){CancelMonsterAttack();return;}
        Motion.StoneRange=FMath::Clamp(float(FVector::Dist2D(Center,StoneStepStart)/BodyScale),195.f,380.f);
        StoneStrikePoint=StoneStepStart+Axis*(Motion.StoneRange*BodyScale);
        StoneStrikePoint.Z=FMath::Clamp(Center.Z,StoneStepStart.Z-52.*BodyScale,StoneStepStart.Z+26.*BodyScale);
        AimPawn.Reset();
        ForceNetUpdate();
    }
    if(ClipTime>=Clips[int32(ELoadbearerPose::StoneSweep)]->GetPlayLength())CancelMonsterAttack();
}

void ALoadbearerLord::AdvanceStoneCast(double ClipTime)
{
    using namespace LoadbearerStone;
    if(!HasAuthority() || Motion.Pose!=ELoadbearerPose::StoneCast)return;
    if(Motion.StoneRange<=0.f && !CommitStoneStep())
    {
        CancelMonsterAttack();
        return;
    }
    const uint16 Serial=Motion.Serial;
    const double Frame=ClipTime*60.;
    const double Next=StepAt(Frame);
    if(!bStepClamped && Next>StoneStepProgress)
    {
        const FVector Goal=FMath::Lerp(StoneStepStart,StoneStepEnd,Next);
        FVector Delta=Goal-GetActorLocation();
        if(!GetCharacterMovement()->IsMovingOnGround() || Delta.Size2D()>Travel+6. ||
           FMath::Abs(Delta.Z)>22.)
        {
            CancelMonsterAttack();
            return;
        }
        // A target may run into the committed stride after the footprint
        // check. Shorten this step once, never chase it or make up lost travel.
        const double Distance=Delta.Size2D();
        if(Distance>.01)
        {
            if(const auto* Contacts=GetWorld()->GetSubsystem<UEntityContactSubsystem>())
            {
                const float Safe=Contacts->ClampMeleeLungeDelta(this,LungeBody.Get(),Delta.GetSafeNormal2D(),float(Distance));
                if(Safe+.01<Distance)
                {
                    Delta*=Safe/Distance;
                    bStepClamped=true;
                }
            }
        }
        FHitResult Hit;
        AddActorWorldOffset(Delta,true,&Hit);
        if(Motion.Serial!=Serial || IsActorBeingDestroyed())return;
        if(Hit.bStartPenetrating || Hit.IsValidBlockingHit() ||
           (!bStepClamped && FVector::DistSquared2D(GetActorLocation(),Goal)>FMath::Square(4.)))
        {
            CancelMonsterAttack();
            return;
        }
        StoneStepProgress=Next;
        if(bStepClamped || Next>=1.)ForceNetUpdate();
    }
    if(ClipTime>=Clips[int32(ELoadbearerPose::StoneCast)]->GetPlayLength())CancelMonsterAttack();
}

namespace LoadbearerStone
{
    constexpr float ShockRadius=240.f*LoadbearerSize::Scale;
    // The chain is visual for damage purposes. Sweep the tapered stone
    // against the real target capsule and use the same cover rules for both arcs.
    struct FStrikeCapsule
    {
        FVector Center,Axis;
        float Radius=32.f;
        explicit FStrikeCapsule(const APawn* Body)
        {
            Center=Body->GetActorLocation();
            float Half=84.f;
            if(const ACharacter* Character=Cast<ACharacter>(Body))
                Character->GetCapsuleComponent()->GetScaledCapsuleSize(Radius,Half);
            Axis=FVector::UpVector*FMath::Max(0.f,Half-Radius);
        }
    };
    bool Eligible(const APawn* Pawn)
    {
        if(!MonsterTargeting::IsLivingOpponent(Pawn) || Pawn->IsActorBeingDestroyed() ||
           !Pawn->CanBeDamaged())return false;
        const auto* HP=Pawn->FindComponentByClass<UFPSCombatHealthComponent>();
        return !HP || (!HP->IsDead() && !HP->IsInvulnerable());
    }
}

bool ALoadbearerLord::HasStoneReturnTarget() const
{
    using namespace LoadbearerStone;
    if(Motion.StoneRange<=0.f || !IsValid(Stone) || !StoneBody || !StoneBody->IsLive())return false;
    const FVector Origin=StoneStepStart;
    const FVector Forward=(StoneStrikePoint-Origin).GetSafeNormal2D();
    const FVector Right=FVector::CrossProduct(FVector::UpVector,Forward);
    const double Radius=Motion.StoneRange*BodyScale;
    // Preview a horizontal return sector on the committed bearing. This
    // never deals damage or locks a new victim. The live sweep can still miss.
    auto Section=[&](int32 I)
    {
        const double A=FMath::DegreesToRadians(-77.+I*11.);
        return FVector(Origin.X,Origin.Y,StoneStrikePoint.Z+18.*BodyScale)+
            (Forward*FMath::Cos(A)+Right*FMath::Sin(A))*Radius;
    };
    TArray<APawn*> Candidates;
    MonsterTargeting::GatherAreaOpponents(GetWorld(),Origin,float(Radius+175.*BodyScale),Candidates);
    for(const APawn* Pawn:Candidates)
    {
        if(!Eligible(Pawn))continue;
        const APawn* Body=MonsterTargeting::ContactBody(Pawn);
        if(!IsValid(Body))continue;
        const FStrikeCapsule Cap(Body);
        FVector Start=Section(0);
        for(int32 I=1;I<=14;++I)
        {
            const FVector End=Section(I);
            FVector Head,Victim;
            FMath::SegmentDistToSegmentSafe(Start,End,Cap.Center-Cap.Axis,Cap.Center+Cap.Axis,Head,Victim);
            if(FVector::DistSquared(Head,Victim)<=FMath::Square(Cap.Radius+57.f*BodyScale) &&
               HasAxeSight(Pawn,Victim))return true;
            Start=End;
        }
    }
    return false;
}

// Reserve before entering damage callbacks: a parry, dodge, or synchronous
// reaction cannot make the same leg hit a pawn again on the next substep.
bool ALoadbearerLord::DealStoneHit(APawn* Pawn,uint16 Serial,double Frame,float Multiplier)
{
    if(!HasAuthority() || Motion.Serial!=Serial || IsMonsterDead() || IsMonsterControlled() ||
       IsActorBeingDestroyed() || !MonsterTargeting::IsLivingOpponent(Pawn))return false;
    if(StrikeContacts().Contains(Pawn))return StoneDamaged.Contains(Pawn);
    StrikeContacts().Add(Pawn);
    if(!LoadbearerStone::Eligible(Pawn))return false;
    const float Accepted=UGameplayStatics::ApplyDamage(Pawn,FMath::Max(0.f,PhysicalAttack*Multiplier),
        GetController(),this,UEnemyMeleeDamage::StaticClass());
    if(Accepted<=0.f || Motion.Serial!=Serial || IsMonsterDead() || IsActorBeingDestroyed() ||
       IsMonsterControlled())return false;
    if(IsValid(Pawn))
    {
        StoneDamaged.Add(Pawn);
        RecordStrikeSound(Pawn->GetActorLocation(),Serial);
    }
    if(Motion.IsStoneStrike() && Motion.ImpactAge<0.f)
    {
        Motion.ImpactAge=float(Frame/60.);
        AxeReadyAt+=Motion.HitStopSeconds();
        ForceNetUpdate();
    }
    return true;
}

void ALoadbearerLord::LandStoneSlam(const FVector& Center,uint16 Serial,double Frame)
{
    using namespace LoadbearerStone;
    if(!HasAuthority() || Motion.Pose!=ELoadbearerPose::StoneCast || Motion.Serial!=Serial ||
       Motion.StoneRange<=0.f || !Motion.bUnbound || bStoneSlamResolved ||
       IsMonsterDead() || IsMonsterControlled() || IsActorBeingDestroyed())return;
    bStoneSlamResolved=true;
    StoneLanding.Stamp=Clock();
    StoneLanding.Origin=Center;
    ForceNetUpdate();
    const FVector Source=Center+FVector::UpVector*24.;
    TArray<APawn*> Candidates;
    MonsterTargeting::GatherAreaOpponents(GetWorld(),Source,ShockRadius,Candidates);
    for(APawn* Pawn:Candidates)
    {
        if(Motion.Serial!=Serial || IsMonsterDead() || IsActorBeingDestroyed() || IsMonsterControlled())return;
        if(!Eligible(Pawn))continue;
        const APawn* Body=MonsterTargeting::ContactBody(Pawn);
        if(!IsValid(Body))continue;
        const FStrikeCapsule Cap(Body);
        const FVector Nearest=FMath::ClosestPointOnSegment(Center,Cap.Center-Cap.Axis,Cap.Center+Cap.Axis);
        if(FVector::DistSquared(Center,Nearest)>FMath::Square(ShockRadius+Cap.Radius))continue;
        FCollisionQueryParams Cover(SCENE_QUERY_STAT(LoadbearerStoneBlast),false,this);
        Cover.AddIgnoredActor(Pawn);Cover.AddIgnoredActor(Body);
        if(RangedAttackQuery::LineTraceTest(GetWorld(),this,Source,Cap.Center,ECC_Visibility,Cover))continue;
        // A direct victim keeps the stronger direct damage and is eligible
        // for this single landing knockdown. A blocked hit cannot be retried.
        if(!DealStoneHit(Pawn,Serial,Frame,StoneShockwaveDamageMultiplier) || !IsValid(Pawn) ||
           !Pawn->IsPlayerControlled() || Body!=Pawn || !MonsterTargeting::IsLivingOpponent(Pawn) ||
           UPlayerKnockdownComponent::IsKnockedDownOrPending(Pawn) ||
           UPlayerKnockdownComponent::IsPinned(Pawn))continue;
        if(auto* Character=Cast<AFPSGAMECharacter>(Pawn))
            if(auto* KD=UPlayerKnockdownComponent::GetOrCreate(Character))KD->Apply();
    }
}

// Only the post-physics authority enters this path. No hit tests against
// the chosen aim point, decorative links, windup or the trailing idle load.
void ALoadbearerLord::SweepStone(const FTransform& Previous,const FTransform& Current,float Seconds,
                               uint16 Serial,double StartFrame,double EndFrame)
{
    const bool bCast=Motion.IsStoneStrike();
    const bool bSweep=Motion.IsChainSweep();
    const bool bReturn=Motion.Pose==ELoadbearerPose::StoneReturn;
    if(bStoneSlamResolved)return;
    if(!HasAuthority() || !Motion.bUnbound || Motion.Serial!=Serial || IsMonsterDead() ||
       (!bCast && Motion.Pose!=ELoadbearerPose::Sling) || (bCast && Motion.StoneRange<=0.f) ||
       Seconds<=0.f || EndFrame<StartFrame || IsMonsterControlled())return;
    const double Open=bSweep ? (bReturn ? 11./Motion.Rate : 37.) : (bCast ? (Motion.IsShortStone() ? 23. : 32.) : 34.);
    const double Close=bSweep ? (bReturn ? 49./Motion.Rate : 68.) : (bCast ? 108. : 75.);
    if(EndFrame<Open || StartFrame>Close)return;

    // Interpolate *observed* orientations to bound the error on the 2 m tip
    // during a slow frame. Do not let a teleport create a long attack sweep.
    const FVector Delta=Current.GetLocation()-Previous.GetLocation();
    const double Theta=Previous.GetRotation().AngularDistance(Current.GetRotation());
    if(Delta.SizeSquared()>FMath::Square(460.*BodyScale) ||
       Delta.Size()+Theta*205.*BodyScale<.01)return;
    const double Range=FMath::Max(.0001,EndFrame-StartFrame);
    const double Begin=FMath::Clamp((Open-StartFrame)/Range,0.,1.);
    const double End=FMath::Clamp((Close-StartFrame)/Range,0.,1.);
    if(End<=Begin)return;
    const int32 Steps=FMath::Clamp(FMath::CeilToInt(Theta/.21),1,12);
    auto Sample=[&](double T)
    {
        return FTransform(FQuat::Slerp(Previous.GetRotation(),Current.GetRotation(),T),
                          Previous.GetLocation()+Delta*T,Current.GetScale3D());
    };
    TArray<APawn*> Candidates;
    MonsterTargeting::GatherAreaOpponents(GetWorld(),(Previous.GetLocation()+Current.GetLocation())*.5,
                                         float(330.*BodyScale+Delta.Size()*.5),Candidates);
    if(Candidates.IsEmpty())return;
    const FVector Base(0.,0.,14.),Tip(-14.33,-11.30,204.62);
    FTransform Before=Sample(Begin);
    for(int32 Step=1;Step<=Steps;++Step)
    {
        const FTransform After=Sample(FMath::Lerp(Begin,End,double(Step)/Steps));
        for(APawn* Pawn:Candidates)
        {
            if(!MonsterTargeting::IsLivingOpponent(Pawn) || StrikeContacts().Contains(Pawn))continue;
            const APawn* Target=MonsterTargeting::ContactBody(Pawn);
            if(!IsValid(Target))continue;
            float Radius=32.f,Half=84.f;
            if(const ACharacter* Character=Cast<ACharacter>(Target))
                Character->GetCapsuleComponent()->GetScaledCapsuleSize(Radius,Half);
            const FVector P=Target->GetActorLocation();
            const FVector Axis=FVector::UpVector*FMath::Max(0.f,Half-Radius);
            bool bTouches=false;
            for(int32 J=0;J<=9 && !bTouches;++J)
            {
                const double U=J/9.;
                const FVector Local=FMath::Lerp(Base,Tip,U);
                const FVector A=Before.TransformPosition(Local);
                const FVector B=After.TransformPosition(Local);
                FVector Rock,Victim;
                FMath::SegmentDistToSegmentSafe(A,B,P-Axis,P+Axis,Rock,Victim);
                const double Width=FMath::Lerp(48.,13.,U)*BodyScale;
                if(FVector::DistSquared(Rock,Victim)>FMath::Square(Width+Radius) || !HasAxeSight(Pawn,Victim))continue;
                FCollisionQueryParams Q(SCENE_QUERY_STAT(LoadbearerStoneCover),false,this);
                Q.AddIgnoredActor(Pawn);Q.AddIgnoredActor(Target);
                bTouches=!GetWorld()->LineTraceTestByChannel(Rock,Victim,ECC_Visibility,Q);
            }
            if(!bTouches)continue;
            DealStoneHit(Pawn,Serial,EndFrame,StoneSweepDamageMultiplier);
            if(Motion.Serial!=Serial || IsMonsterDead() || IsActorBeingDestroyed() || IsMonsterControlled())return;
        }
        Before=After;
    }
}

void ALoadbearerLord::MulticastStoneContact_Implementation(FVector_NetQuantize10 Point,
    FVector_NetQuantizeNormal Direction,bool bTrail,double Stamp)
{
    if(!GroundFX || GetNetMode()==NM_DedicatedServer || IsMonsterDead())return;
    if(!HasAuthority() && StoneBody)
    {
        StoneBody->QueueContact(Point,Direction,bTrail,Stamp);
        return;
    }
    const float Age=float(FMath::Max(0.,Clock()-Stamp));
    if(Age>(bTrail?.12f:.26f))return;
    EmitAxeContact(Point,Direction,bTrail,0,Age,false,true);
}
