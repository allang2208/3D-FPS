#include "StableRidingHorse.h"
#include "HorseRiderComponent.h"
#include "StableManeComponent.h"
#include "../FPSGAMECharacter.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Materials/MaterialInterface.h"

namespace HorseRetreat
{
    // Dynamic R53 Rear (1.40 s): haunch gather (0..0.18s) -> peak buck & throw (0.56s = 0.40) -> forehoof landing & bolt (1.12s = 0.80).
    constexpr float ThrowFraction=.40f;
    constexpr float BoltFraction=.80f;
    constexpr float BrakeSlideSeconds=.18f;
    constexpr float RunBeforeFade=2.1f;
    constexpr float FadeSeconds=1.25f;
}

void AStableRidingHorse::TickRetreat(float Delta)
{
    auto* Move=GetCharacterMovement();
    if(RetreatStartedAt<0.)
    {
        if(!HasAuthority() || Move->IsFalling())
        {
            if(HasAuthority() && InJump())AdvanceJump(Delta);
            UpdateGait(Delta);
            Mane->UpdateMotion(Delta);
            return;
        }
        if(InJump())SetJumpPhase(EStableJumpPhase::Grounded);
        if(Rider)
            if(auto* Ride=Rider->FindComponentByClass<UHorseRiderComponent>())
                Ride->AbortLowTransferOnRetreat(*this);
        RetreatEntryVelocity=FVector::VectorPlaneProject(Move->Velocity,FVector::UpVector);
        Drive(0,0,false);
        SmoothedSteering=0.f;
        ConsumeMovementInputVector();
        if(RetreatEntryVelocity.SizeSquared2D()>FMath::Square(20.f))
        {
            Move->SetMovementMode(MOVE_Walking);
            Move->Velocity=RetreatEntryVelocity;
        }
        else Move->StopMovementImmediately();
        PivotWeight=0.f;
        PivotDegreesPerSecond=0;
        bLeftStall=true;
        bEscapeRunning=false;
        EscapeYaw=GetActorRotation().Yaw;
        RetreatStartedAt=JumpClock();
        ForceNetUpdate();
    }

    const float Age=FMath::Max(0.f,float(JumpClock()-RetreatStartedAt));
    const float RearTime=RearAnimation?FMath::Max(RearAnimation->GetPlayLength(),.2f):1.4f;
    const float BoltTime=RearTime*HorseRetreat::BoltFraction;

    if(HasAuthority() && Age<BoltTime)
    {
        if(Age<HorseRetreat::BrakeSlideSeconds && !RetreatEntryVelocity.IsNearlyZero(10.f))
        {
            const float Decay=FMath::Square(1.f-Age/HorseRetreat::BrakeSlideSeconds);
            const FVector SlideVel=RetreatEntryVelocity*Decay;
            if(ClearBody(SlideVel*Delta,GetActorRotation()))
            {
                if(Move->MovementMode!=MOVE_Walking)Move->SetMovementMode(MOVE_Walking);
                Move->Velocity=SlideVel;
            }
            else
            {
                RetreatEntryVelocity=FVector::ZeroVector;
                Move->StopMovementImmediately();
            }
        }
        else if(!RetreatEntryVelocity.IsNearlyZero())
        {
            RetreatEntryVelocity=FVector::ZeroVector;
            Move->StopMovementImmediately();
        }
    }

    if(HasAuthority() && Rider && Age>=RearTime*HorseRetreat::ThrowFraction)
        if(auto* Ride=Rider->FindComponentByClass<UHorseRiderComponent>())Ride->ThrowFromHorse(*this);

    if(Age<BoltTime)
    {
        if(bFadeMaterialsApplied)ApplyHorseFade(0.f);
        // During foreleg descent, begin angling toward a clear escape lane so landing surges straight into gallop.
        if(HasAuthority() && !Rider && Age>=RearTime*.56f)
        {
            const float Yaw=GetActorRotation().Yaw;
            const double Now=JumpClock();
            const FRotator Desired(0.f,EscapeYaw,0.f);
            if(Now>=NextEscapeTurn && !ClearBody(Desired.Vector()*115.f,Desired))
            {
                NextEscapeTurn=Now+.22;
                for(const float Offset:{40.f,-40.f,75.f,-75.f,115.f,-115.f,150.f,-150.f,180.f})
                {
                    const FRotator Option(0.f,Yaw+Offset,0.f);
                    if(ClearBody(Option.Vector()*115.f,Option)){EscapeYaw=Option.Yaw;break;}
                }
            }
            const float Error=FMath::FindDeltaAngleDegrees(Yaw,EscapeYaw);
            const FRotator Facing(0.f,Yaw+FMath::Clamp(Error,-105.f*Delta,105.f*Delta),0.f);
            if(!FMath::IsNearlyZero(Error,.2f) && ClearBody(FVector::ZeroVector,Facing))SetActorRotation(Facing);
        }
        if(RearAnimation)
        {
            auto* Skin=GetMesh();
            Skin->VisibilityBasedAnimTickOption=Rider?EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones:EVisibilityBasedAnimTickOption::AlwaysTickPose;
            if(CurrentClip!=RearAnimation)
            {
                Skin->SetAnimation(RearAnimation);
                Skin->Play(false);
                Skin->SetPlayRate(0.f);
                CurrentClip=RearAnimation;
            }
            Skin->SetPosition(FMath::Min(Age,RearTime),false);
        }
    }
    else
    {
        const float RunAge=Age-BoltTime;
        if(RunAge>=HorseRetreat::RunBeforeFade+HorseRetreat::FadeSeconds)
        {
            if(HasAuthority())Destroy();
            else SetActorHiddenInGame(true);
            return;
        }
        if(HasAuthority())RunFromDanger(Delta);
        UpdateGait(Delta);
        if(RunAge>=HorseRetreat::RunBeforeFade)
        {
            UpdateAuxiliaryCollision(false,false);
            if(GetNetMode()!=NM_DedicatedServer)
                ApplyHorseFade(FMath::SmoothStep(0.f,HorseRetreat::FadeSeconds,RunAge-HorseRetreat::RunBeforeFade));
        }
    }
    Mane->UpdateMotion(Delta);
}

void AStableRidingHorse::RunFromDanger(float Delta)
{
    auto* Move=GetCharacterMovement();
    const float Yaw=GetActorRotation().Yaw;
    if(!bEscapeRunning)
    {
        bEscapeRunning=true;
        if(FMath::IsNearlyZero(EscapeYaw))EscapeYaw=Yaw;
        Move->SetMovementMode(MOVE_Walking);
        Move->bCanWalkOffLedges=false;
        Move->MaxWalkSpeed=Traits.CanterSpeed()*AffixBonuses.BaseMoveMultiplier*AffixBonuses.CanterSpeedMultiplier;
    }
    // Accelerate along the current heading. In the enclosed stable, find a clear turn
    // before putting the shoulders through a gate or driving the capsule into a wall.
    const float LookAhead=FMath::Max(92.f,float(GetVelocity().Size2D())*.22f);
    const double Now=JumpClock();
    const FRotator Desired(0,EscapeYaw,0);
    if(Now>=NextEscapeTurn && !ClearBody(Desired.Vector()*LookAhead,Desired))
    {
        NextEscapeTurn=Now+.22;
        for(const float Offset:{35.f,-35.f,70.f,-70.f,105.f,-105.f,145.f,-145.f,180.f})
        {
            const FRotator Option(0,Yaw+Offset,0);
            if(ClearBody(Option.Vector()*LookAhead,Option))
            {
                EscapeYaw=Option.Yaw;
                break;
            }
        }
    }
    const float Error=FMath::FindDeltaAngleDegrees(Yaw,EscapeYaw);
    const FRotator Facing(0,Yaw+FMath::Clamp(Error,-165.f*Delta,165.f*Delta),0);
    if(!FMath::IsNearlyZero(Error) && ClearBody(FVector::ZeroVector,Facing))SetActorRotation(Facing);
    const FVector Forward=GetActorForwardVector();
    const float EscapeSpeed=Traits.CanterSpeed()*AffixBonuses.BaseMoveMultiplier*AffixBonuses.CanterSpeedMultiplier;
    if(FMath::Abs(Error)<70.f && ClearBody(Forward*FMath::Max(15.f,EscapeSpeed*Delta),GetActorRotation()))
        AddMovementInput(Forward,1.f,true);
    else Move->StopMovementImmediately();
}
