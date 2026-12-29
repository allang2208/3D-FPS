#include "LoadbearerLord.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterTargeting.h"
#include "MonsterSpellAim.h"
#include "../Movement/EntityBodyContact.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"

namespace
{
    // d(s) = s * (1 - ramp + ramp*s). Its derivative grows throughout the jump.
    double LeapSpeedRatio(double MidTime)
    {
        const double S=FMath::Clamp(MidTime/FLoadbearerMotion::AirSeconds,0.,1.);
        return 1.+FLoadbearerMotion::ForwardRamp*(2.*S-1.);
    }
}

void ALoadbearerLord::SyncLeapGravity()
{
    const bool bInFlight=Motion.Pose==ELoadbearerPose::Leap && Motion.LaunchAge>=0.f && Motion.LandingAge<0.f;
    if(bInFlight==bLeapGravityActive) return;
    auto* Move=GetCharacterMovement();
    if(!Move) return;
    if(bInFlight)
    {
        SavedLeapGravity=Move->GravityScale;
        Move->GravityScale=SavedLeapGravity*FLoadbearerMotion::LeapGravity;
    }
    else if(FMath::IsNearlyEqual(Move->GravityScale,SavedLeapGravity*FLoadbearerMotion::LeapGravity))
    {
        Move->GravityScale=SavedLeapGravity;
    }
    bLeapGravityActive=bInFlight;
}

FVector ALoadbearerLord::LeapSampleOffset(int32 SourceFrame) const
{
    if(SourceFrame>=FLoadbearerMotion::LeapTouch || LeapOrigins.Num()<2) return FVector::ZeroVector;
    const double At=Motion.LandingAge-(FLoadbearerMotion::LeapTouch-SourceFrame)/60.;
    for(int32 I=LeapOrigins.Num()-1;I>0;--I)
    {
        const auto& A=LeapOrigins[I-1];
        const auto& B=LeapOrigins[I];
        if(A.Key>At || A.Key>=B.Key) continue;
        const FVector P=FMath::Lerp(A.Value,B.Value,FMath::Clamp((At-A.Key)/(B.Key-A.Key),0.,1.));
        return RigFrame().InverseTransformPosition(P);
    }
    return FVector::ZeroVector;
}

FVector ALoadbearerLord::PredictLeapAim(const APawn* Body,double Windup) const
{
    // The duration is fixed, unlike a projectile. Only predict the horizontal
    // displacement through touchdown. The shared predictor also clips walls.
    const float Horizon=float(FLoadbearerMotion::AirSeconds+FMath::Clamp(Windup,0.,.32));
    return MonsterSpellAim::PredictTargetPosition(this,Body,Horizon,430.f,.90f);
}

bool ALoadbearerLord::PlanLeap(const APawn* Candidate,FVector& OutVelocity) const
{
    const auto* Body=MonsterTargeting::ContactBody(Candidate);
    if(!HasAuthority() || !IsValid(Body)) return false;
    const FVector Current=Body->GetActorLocation();
    // Before choosing the move, check the direct arc. Re-solve only at aim
    // lock. A partial lead is safer than committing to a wall or a ledge.
    if(Motion.Pose==ELoadbearerPose::Leap)
    {
        const FVector Lead=PredictLeapAim(Body,FLoadbearerMotion::LeapOff/60.-(Clock()-Motion.Started))-Current;
        if(Lead.SizeSquared2D()>1.)
            for(const double Fraction:{1.,.5})
            {
                const FVector Aim=Current+Lead*Fraction;
                if(HasAxeSight(Candidate,Aim) && SolveLeap(Body,Aim,OutVelocity))return true;
            }
    }
    return SolveLeap(Body,Current,OutVelocity);
}

bool ALoadbearerLord::SolveLeap(const APawn* Body,const FVector& Aim,FVector& OutVelocity) const
{
    const auto* Move=GetCharacterMovement();
    const auto* Capsule=GetCapsuleComponent();
    if(!Move->IsMovingOnGround() || Move->GetGravityZ()>-100.f) return false;
    const FVector Start=GetActorLocation();
    const FVector Delta=Aim-Start;
    const FVector Dir=Delta.GetSafeNormal2D();
    // Land short by the actual cutting radius. A target can step out of the committed path.
    if(Dir.IsNearlyZero() || Delta.SizeSquared2D()<FMath::Square(360.*BodyScale) || Delta.SizeSquared2D()>FMath::Square(LoadbearerSize::LeapRange+430.))
        return false;
    // Respect unusually wide contact bodies without extending the strike itself.
    // Do not grant a pass-through lease: the flight and landing remain swept.
    const auto* Contacts=GetWorld()->GetSubsystem<UEntityContactSubsystem>();
    const double Setback=Contacts ? Contacts->ComputeEnvelopeAwareHitReach(this,Body,285.8f*BodyScale,14.f) : 285.8*BodyScale;
    double Travel=FMath::Clamp(Delta.Size2D()-Setback,140.*BodyScale,1100.);
    if(Contacts)
    {
        const double Safe=Contacts->ClampMeleeLungeDelta(this,Body,Dir,float(Travel));
        if(Safe<140.*BodyScale)return false;
        Travel=FMath::Min(Travel,Safe);
    }
    const double Half=Capsule->GetScaledCapsuleHalfHeight();
    const FVector Feet=Start-FVector::UpVector*Half;
    const FVector Probe=Feet+Dir*Travel;
    FCollisionQueryParams Q(SCENE_QUERY_STAT(LoadbearerLeapFloor),false,this);
    const FCollisionResponseParams Responses(Capsule->GetCollisionResponseToChannels());
    const auto Channel=Capsule->GetCollisionObjectType();
    FHitResult Floor;
    if(!GetWorld()->LineTraceSingleByChannel(Floor,Probe+FVector::UpVector*98.,
        Probe-FVector::UpVector*98.,Channel,Q,Responses) ||
        Floor.bStartPenetrating || !Move->IsWalkable(Floor) ||
        (Floor.GetActor() && Floor.GetActor()->IsA<APawn>())) return false;
    const FVector End=Floor.ImpactPoint+FVector::UpVector*(Half+2.15);
    const double T=FLoadbearerMotion::AirSeconds;
    const FVector G(0.,0.,Move->GetGravityZ()*FLoadbearerMotion::LeapGravity);
    // XY stores mean speed. Z is the initial vertical launch speed.
    OutVelocity=(End-Start)/T-G*(.5*T);
    if(OutVelocity.ContainsNaN() || OutVelocity.Z<340. || OutVelocity.Z>1350.)return false;

    // A tall clearance sweep includes the stele and the raised head of the axe.
    // Keep the live movement capsule unchanged for stairs and ordinary navigation.
    const double Radius=Capsule->GetScaledCapsuleRadius();
    // The V17 upper edge reaches 570 cm above the feet, roughly 54 cm
    // off the centre line. Include room for the rounded cap at that offset.
    const double TallHalf=296.*BodyScale;
    const FVector Lift(0,0,TallHalf-Half+6.);
    const FCollisionShape Shape=FCollisionShape::MakeCapsule(float(Radius),float(TallHalf));
    FVector Previous=Start+Lift;
    for(int32 I=1;I<=16;++I)
    {
        const double Time=T*I/16.;
        const double HorizontalTime=Time*LeapSpeedRatio(.5*Time);
        const FVector Point=Start+OutVelocity*FVector(HorizontalTime,HorizontalTime,Time)+G*(.5*Time*Time)+Lift;
        if(GetWorld()->SweepTestByChannel(Previous,Point,FQuat::Identity,Channel,Shape,Q,Responses))return false;
        Previous=Point;
    }
    return true;
}

bool ALoadbearerLord::AdvanceLeap(double Age,float Dt)
{
    // Only called by the authority after the aim window. No hand-animated actor offsets.
    if(Motion.LandingAge>=0.f) return true;
    auto* Move=GetCharacterMovement();
    if(Motion.LaunchAge>=0.f)
    {
        const double AirAge=Age-Motion.LaunchAge;
        if(AirAge>FLoadbearerMotion::AirSeconds+.32 || (AirAge>.12 && !Move->IsFalling()))
        {
            CancelMonsterAttack();
            return false;
        }
        if(AirAge>.06 && FVector::DotProduct(Move->Velocity,LeapVelocity.GetSafeNormal2D())<.45*LeapVelocity.Size2D())
        {
            CancelMonsterAttack();
            return false;
        }
        LeapOrigins.Emplace(Age,GetActorLocation());
        // CMC still sweeps the capsule and integrates vertical velocity. The locked
        // horizontal heading never follows a dodging player or pushes through a wall.
        if(Move->IsFalling())
        {
            const double Ratio=LeapSpeedRatio(AirAge+.5*Dt);
            Move->Velocity.X=LeapVelocity.X*Ratio;
            Move->Velocity.Y=LeapVelocity.Y*Ratio;
        }
        return false;
    }
    if(!bLeapLocked)
    {
        APawn* Victim=AimPawn.Get();
        if(!MonsterTargeting::IsLivingOpponent(Victim) || !HasMonsterCloseSight(Victim) ||
            !PlanLeap(Victim,LeapVelocity))
        {
            CancelMonsterAttack();
            return false;
        }
        SetActorRotation(LeapVelocity.GetSafeNormal2D().Rotation());
        bLeapLocked=true;
        LungeBody=MonsterTargeting::ContactBody(Victim);
        AimPawn.Reset();
    }
    if(Age<FLoadbearerMotion::LeapOff/60.)return false;
    if(!Move->IsMovingOnGround())
    {
        CancelMonsterAttack();
        return false;
    }
    // The target can close the gap between aim lock and takeoff. Abort an
    // occupied landing, never steer toward a dodge or shorten an airborne arc.
    if(const APawn* Body=LungeBody.Get())
    {
        if(const auto* Contacts=GetWorld()->GetSubsystem<UEntityContactSubsystem>())
        {
            const FVector Heading=LeapVelocity.GetSafeNormal2D();
            const float Distance=float(LeapVelocity.Size2D()*FLoadbearerMotion::AirSeconds);
            const FVector Offset=Body->GetActorLocation()-GetActorLocation();
            const float Width=Contacts->ComputeEnvelopeAwareHitReach(this,Body,0.f,14.f);
            if(FMath::Abs(Offset|FVector::CrossProduct(Heading,FVector::UpVector))<Width &&
               Contacts->ClampMeleeLungeDelta(this,Body,Heading,Distance)+.01f<Distance)
            {
                CancelMonsterAttack();
                return false;
            }
        }
    }
    Motion.LaunchAge=float(Age);
    LeapOrigins.Reset();
    LeapOrigins.Emplace(Age,GetActorLocation());
    SyncLeapGravity();
    Move->StopMovementImmediately();
    Move->ClearAccumulatedForces();
    Move->SetMovementMode(MOVE_Falling);
    // Deliberately bypass our external knockback filter only for this authored self-launch.
    const double InitialRatio=LeapSpeedRatio(.5*Dt);
    UMonsterCharacterMovementComponent::GuardTravel(this, float(FLoadbearerMotion::AirSeconds)+.4f, true);
    Super::LaunchCharacter(LeapVelocity*FVector(InitialRatio,InitialRatio,1.),true,true);
    ForceNetUpdate();
    return false;
}

void ALoadbearerLord::Landed(const FHitResult& Hit)
{
    Super::Landed(Hit);
    if(!HasAuthority() || Motion.Pose!=ELoadbearerPose::Leap || Motion.LaunchAge<0.f ||
        Motion.LandingAge>=0.f || SwingPose!=ELoadbearerPose::Leap) return;
    const double Age=Clock()-Motion.Started;
    auto* Move=GetCharacterMovement();
    Move->StopMovementImmediately();
    if(IsMonsterDead() || IsMonsterControlled() || !Move->IsWalkable(Hit) ||
        Age-Motion.LaunchAge<FLoadbearerMotion::AirSeconds-.13 ||
        Age-Motion.LaunchAge>FLoadbearerMotion::AirSeconds+.32 ||
        (Hit.GetActor() && Hit.GetActor()->IsA<APawn>()))
    {
        CancelMonsterAttack();
        return;
    }
    Motion.LandingAge=float(Age);
    LeapOrigins.Emplace(Age,GetActorLocation());
    SyncLeapGravity();
    AxeReadyAt+=Age-FLoadbearerMotion::LeapTouch/60.;
    ForceNetUpdate();
}
