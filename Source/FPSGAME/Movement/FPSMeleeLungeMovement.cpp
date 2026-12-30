#include "FPSCharacterMovementComponent.h"
#include "EntityBodyContact.h"
#include "../FPSGAMEPlayerController.h"
#include "../Monsters/BoundCongregateCaptureComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Monsters/HandBrainEffects.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/MonsterCoreStats.h"
#include "../Skills/HolyLightTargets.h"
#include "Components/CapsuleComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "Engine/ScopedMovementUpdate.h"
#include "GameFramework/Character.h"
#include "GameFramework/Controller.h"

bool UFPSCharacterMovementComponent::BeginMeleeDashMomentum(const FVector& IncomingVelocity,uint32 HammerAttackId)
{
    if(const auto* Status=CharacterOwner?CharacterOwner->FindComponentByClass<UCombatStatusFormula>():nullptr;
        Status&&Status->BlocksMovement()&&UHandBrainGripLease::Restrains(CharacterOwner))return false;
    if(UBoundCongregateCaptureComponent::IsCaptured(CharacterOwner))return false;
    if(!CharacterOwner || !UpdatedComponent || (!CharacterOwner->HasAuthority()&&!CharacterOwner->IsLocallyControlled()) ||
        (!IsMovingOnGround() && !IsFalling()) || IncomingVelocity.ContainsNaN() ||
        IncomingVelocity.SizeSquared2D()<=1.f)return false;
    Velocity.X=IncomingVelocity.X;
    Velocity.Y=IncomingVelocity.Y;
    bMeleeDashMomentum=true;
    if(CharacterOwner->GetLocalRole()==ROLE_AutonomousProxy&&!CharacterOwner->bClientUpdating)
    {
        BeginMeleeLungeRequest(EFPSMeleeMove::AirMomentum,IncomingVelocity.GetSafeNormal2D(),HammerAttackId);
        MeleeRequest.Momentum=FVector(IncomingVelocity.X,IncomingVelocity.Y,0.f);bPendingMeleeMomentum=true;
    }
    UpdateComponentVelocity();
    return true;
}

void UFPSCharacterMovementComponent::CalcVelocity(float DeltaTime,float Friction,bool bFluid,float BrakingDeceleration)
{
    if(const auto* Lock=CharacterOwner?CharacterOwner->FindComponentByClass<UCombatStatusFormula>():nullptr;
        Lock&&Lock->BlocksMovement()&&UHandBrainGripLease::Restrains(CharacterOwner)&&!HasImpactPush()&&(IsMovingOnGround()||IsFalling()))
    {
        bMeleeDashMomentum=false;
        Velocity.X=Velocity.Y=0.f;
        Acceleration.X=Acceleration.Y=0.f;
        return;
    }
    if(IsBipodMovementLocked()&&IsMovingOnGround())
    {bMeleeDashMomentum=false;Velocity=FVector::ZeroVector;Acceleration=FVector::ZeroVector;return;}
    if(bMeleeDashMomentum)
    {
        const auto* Player=Cast<AFPSGAMECharacter>(CharacterOwner);
        const auto* Status=CharacterOwner?CharacterOwner->FindComponentByClass<UCombatStatusFormula>():nullptr;
        const bool bInputResumed=Player && !Player->IsMeleeSkillMovementLocked() && !Acceleration.IsNearlyZero();
        if(!Player || IsDodging() || (!IsMovingOnGround() && !IsFalling()) ||
            (Player->Controller && AFPSGAMEPlayerController::BlocksActionContinuation(Cast<APlayerController>(Player->Controller))) ||
            (Status && Status->BlocksMovement()) || bInputResumed)
        {
            bMeleeDashMomentum=false;
        }
        else
        {
            if(!HasValidData() || HasAnimRootMotion() || DeltaTime<MIN_TICK_TIME)return;
            // Brake the real, collision-constrained velocity. Never restore a
            // cached speed after hitting a wall, or add the fixed one-metre step.
            // Native walking/falling still owns capsule sweeps and gravity.
            constexpr float AirDeceleration=300.f;
            constexpr float GroundDeceleration=1800.f;
            const double VerticalSpeed=Velocity.Z;
            Velocity.Z=0.;
            ApplyVelocityBraking(DeltaTime,0.f,IsFalling()?AirDeceleration:GroundDeceleration);
            Velocity.Z=VerticalSpeed;
            if(Velocity.SizeSquared2D()<=1.f)bMeleeDashMomentum=false;
            if(CharacterOwner&&CharacterOwner->IsA<AFPSGAMECharacter>()&&GetWorld())
                if(auto* ContactSub=GetWorld()->GetSubsystem<UEntityContactSubsystem>())
                    ContactSub->ApplyPlayerApproachBarrier(CharacterOwner,this,DeltaTime);
            return;
        }
    }
    Super::CalcVelocity(DeltaTime,Friction,bFluid,BrakingDeceleration);
    if(CharacterOwner&&CharacterOwner->IsA<AFPSGAMECharacter>()&&GetWorld())
        if(auto* ContactSub=GetWorld()->GetSubsystem<UEntityContactSubsystem>())
            ContactSub->ApplyPlayerApproachBarrier(CharacterOwner,this,DeltaTime);
}

void UFPSCharacterMovementComponent::StopMovementImmediately()
{
    bMeleeDashMomentum=false;
    Super::StopMovementImmediately();
}

FVector UFPSCharacterMovementComponent::ApplyMeleeLungeStep(const FVector& Direction,float DistanceCM)
{
    if(const auto* Lock=CharacterOwner?CharacterOwner->FindComponentByClass<UCombatStatusFormula>():nullptr;
        Lock&&Lock->BlocksMovement()&&UHandBrainGripLease::Restrains(CharacterOwner))return FVector::ZeroVector;
    if(!CharacterOwner || !UpdatedComponent || (!CharacterOwner->HasAuthority()&&!CharacterOwner->IsLocallyControlled()) ||
        !IsMovingOnGround() || IsDodging() || !CurrentFloor.IsWalkableFloor() || DistanceCM<=0.f)
        return FVector::ZeroVector;
    const auto* Controller=CharacterOwner->GetController();
    if(!Controller || AFPSGAMEPlayerController::BlocksActionContinuation(Cast<APlayerController>(Controller)))return FVector::ZeroVector;

    const FVector Start=UpdatedComponent->GetComponentLocation();
    const FVector Forward=Direction.GetSafeNormal2D();
    float Remaining=DistanceCM;
    if(CharacterOwner->IsA<AFPSGAMECharacter>() && GetWorld())
        if(const auto* ContactSub=GetWorld()->GetSubsystem<UEntityContactSubsystem>())
            Remaining=ContactSub->ClampPlayerLungeDistance(CharacterOwner,Forward,Remaining,6.f);
    if(Remaining<=UE_SMALL_NUMBER)return FVector::ZeroVector;
    // A metre-long stride can span a ledge during one slow frame. Check ground
    // support in short swept steps, retaining accepted movement up to the edge.
    while(Remaining>UE_SMALL_NUMBER)
    {
        const float StepDistance=FMath::Min(Remaining,5.f);
        const FVector StepStart=UpdatedComponent->GetComponentLocation();
        const FVector Delta=ComputeGroundMovementDelta(Forward*StepDistance,
            CurrentFloor.HitResult,CurrentFloor.bLineTrace);
        FFindFloorResult Floor;
        FindFloor(StepStart+Delta,Floor,false);
        if(!Floor.IsWalkableFloor() || Floor.GetDistanceToFloor()>MaxStepHeight+MAX_FLOOR_DIST)break;

        FScopedMovementUpdate Movement(UpdatedComponent,EScopedUpdate::DeferredUpdates);
        FHitResult Hit;
        SafeMoveUpdatedComponent(Delta,UpdatedComponent->GetComponentQuat(),true,Hit);
        FindFloor(UpdatedComponent->GetComponentLocation(),Floor,false);
        if(!Floor.IsWalkableFloor() || Floor.GetDistanceToFloor()>MaxStepHeight+MAX_FLOOR_DIST)
        {
            Movement.RevertMove();
            break;
        }
        CurrentFloor=Floor;bForceNextFloorCheck=true;
        Remaining-=StepDistance;
        const float Travel=FVector::DotProduct(UpdatedComponent->GetComponentLocation()-StepStart,Forward);
        if(Hit.bBlockingHit || Travel+.01f<StepDistance)break;
    }
    return UpdatedComponent->GetComponentLocation()-Start;
}

FVector UFPSCharacterMovementComponent::ApplyShadowStepDashStep(const FVector& Direction,float DistanceCM,bool bFinishDepenetrate)
{
    if(const auto* Lock=CharacterOwner?CharacterOwner->FindComponentByClass<UCombatStatusFormula>():nullptr;
        Lock&&Lock->BlocksMovement()&&UHandBrainGripLease::Restrains(CharacterOwner))return FVector::ZeroVector;
    if(!CharacterOwner || !UpdatedComponent || (!CharacterOwner->HasAuthority()&&!CharacterOwner->IsLocallyControlled()) ||
        !IsMovingOnGround() || IsDodging() || !CurrentFloor.IsWalkableFloor())
        return FVector::ZeroVector;
    const auto* Controller=CharacterOwner->GetController();
    if(!Controller || AFPSGAMEPlayerController::BlocksActionContinuation(Cast<APlayerController>(Controller)))return FVector::ZeroVector;

    auto* Capsule=CharacterOwner->GetCapsuleComponent();
    const FVector Forward=Direction.GetSafeNormal2D();
    const FVector Start=UpdatedComponent->GetComponentLocation();
    TArray<AActor*,TInlineAllocator<16>> TempIgnored;
    auto* ContactSub = GetWorld() ? GetWorld()->GetSubsystem<UEntityContactSubsystem>() : nullptr;
    TArray<FName,TInlineAllocator<16>> LeaseTags;
    if(Capsule && DistanceCM>0.f && !Forward.IsNearlyZero() && GetWorld())
    {
        const float HalfH=Capsule->GetScaledCapsuleHalfHeight();
        const float Rad=Capsule->GetScaledCapsuleRadius();
        const FVector Mid=Start+Forward*(DistanceCM*.5f);
        const FVector Extent(DistanceCM*.5f+Rad+80.f,DistanceCM*.5f+Rad+80.f,HalfH+80.f);
        TArray<FOverlapResult> Overlaps;
        FCollisionQueryParams Q(SCENE_QUERY_STAT(ShadowStepPassThrough),false,CharacterOwner);
        if(GetWorld()->OverlapMultiByChannel(Overlaps,Mid,FQuat::Identity,ECC_Pawn,FCollisionShape::MakeBox(Extent),Q))
        {
            for(const auto& O:Overlaps)
            {
                AActor* Other=O.GetActor();
                if(!IsValid(Other)||Other==CharacterOwner||!Cast<APawn>(Other))continue;
                FMonsterCoreStats Stats;
                // Stop cleanly before Lord/Boss capsules so the dash never clips into giant bosses.
                if(MonsterCoreStats::Get(Other,Stats)&&(Stats.Rank==EMonsterRank::Lord||Stats.Rank==EMonsterRank::Boss))continue;
                if(!Capsule->MoveIgnoreActors.Contains(Other))
                {
                    Capsule->IgnoreActorWhenMoving(Other,true);
                    TempIgnored.Add(Other);
                    if(ContactSub)
                    {
                        const FName Tag(*FString::Printf(TEXT("ShadowStep_%d"),LeaseTags.Num()));
                        ContactSub->AcquirePassthroughLease(CharacterOwner,Tag,0.20f,/*bIgnoreAllPawns=*/false,Other);
                        LeaseTags.Add(Tag);
                    }
                }
            }
        }
    }

    FVector Displaced=FVector::ZeroVector;
    if(DistanceCM>0.f && !Forward.IsNearlyZero())
    {
        Displaced=ApplyMeleeLungeStep(Forward,DistanceCM);
    }

    if(ContactSub && bFinishDepenetrate)
        for(const FName& Tag:LeaseTags)ContactSub->ReleasePassthroughLease(CharacterOwner,Tag);
    if(ContactSub && bFinishDepenetrate)
        for(const FName& Tag:LeaseTags)ContactSub->ReleasePassthroughLease(CharacterOwner,Tag);
    if(Capsule)
        for(AActor* Ignored:TempIgnored)
            if(IsValid(Ignored))Capsule->IgnoreActorWhenMoving(Ignored,false);

    // Safe post-dash depenetration: if the dash finishes overlapping any pawn capsule, nudge cleanly outside.
    if(bFinishDepenetrate && Capsule && GetWorld())
    {
        const float HalfH=Capsule->GetScaledCapsuleHalfHeight();
        const float Rad=Capsule->GetScaledCapsuleRadius();
        TArray<FOverlapResult> Overlaps;
        FCollisionQueryParams Q(SCENE_QUERY_STAT(ShadowStepDepenetrate),false,CharacterOwner);
        if(GetWorld()->OverlapMultiByChannel(Overlaps,UpdatedComponent->GetComponentLocation(),FQuat::Identity,
            ECC_Pawn,FCollisionShape::MakeCapsule(Rad+4.f,HalfH),Q))
        {
            for(const auto& O:Overlaps)
            {
                const auto* OtherPawn=Cast<APawn>(O.GetActor());
                if(!IsValid(OtherPawn)||OtherPawn==CharacterOwner)continue;
                const FVector MyLoc=UpdatedComponent->GetComponentLocation();
                const FVector OtherLoc=OtherPawn->GetActorLocation();
                FVector Push=(MyLoc-OtherLoc).GetSafeNormal2D();
                if(Push.IsNearlyZero())Push=Forward.IsNearlyZero()?CharacterOwner->GetActorForwardVector().GetSafeNormal2D():Forward;
                float OtherRad=42.f;
                if(const auto* OtherCap=OtherPawn->FindComponentByClass<UCapsuleComponent>())OtherRad=OtherCap->GetScaledCapsuleRadius();
                const float Dist2D=FVector::Dist2D(MyLoc,OtherLoc);
                const float Need=FMath::Max(0.f,Rad+OtherRad+10.f-Dist2D);
                if(Need>1.f)
                {
                    const FVector Moved=ApplyMeleeLungeStep(Push,Need);
                    if(Moved.Size2D()<Need*.5f && !Forward.IsNearlyZero())ApplyMeleeLungeStep(-Forward,Need);
                }
            }
        }
    }
    return UpdatedComponent->GetComponentLocation()-Start;
}

FVector UFPSCharacterMovementComponent::ApplyShieldChargeStep(const FVector& Direction,float DistanceCM,bool bFinishDepenetrate,bool bKeepAirMomentum)
{
    if(const auto* Lock=CharacterOwner?CharacterOwner->FindComponentByClass<UCombatStatusFormula>():nullptr;
        Lock&&Lock->BlocksMovement()&&UHandBrainGripLease::Restrains(CharacterOwner))return FVector::ZeroVector;
    if(!CharacterOwner || !UpdatedComponent || (!CharacterOwner->HasAuthority()&&!CharacterOwner->IsLocallyControlled()) ||
        (!IsMovingOnGround() && !IsFalling()) || IsDodging())
        return FVector::ZeroVector;
    const auto* Controller=CharacterOwner->GetController();
    if(!Controller || AFPSGAMEPlayerController::BlocksActionContinuation(Cast<APlayerController>(Controller)))return FVector::ZeroVector;

    auto* Capsule=CharacterOwner->GetCapsuleComponent();
    const FVector Forward=Direction.GetSafeNormal2D();
    const FVector Start=UpdatedComponent->GetComponentLocation();
    const FQuat Quat=UpdatedComponent->GetComponentQuat();

    // Pass through normal/elite pawns while stopping cleanly on Boss/Lord and solid structures (including VillageDefense walls/gates).
    auto* ContactSub = GetWorld() ? GetWorld()->GetSubsystem<UEntityContactSubsystem>() : nullptr;
    TArray<AActor*,TInlineAllocator<16>> TempIgnored;
    TArray<FName,TInlineAllocator<16>> LeaseTags;
    if(Capsule && DistanceCM>0.f && !Forward.IsNearlyZero() && GetWorld())
    {
        const float HalfH=Capsule->GetScaledCapsuleHalfHeight();
        const float Rad=Capsule->GetScaledCapsuleRadius();
        const FVector Mid=Start+Forward*(DistanceCM*.5f);
        const FVector Extent(DistanceCM*.5f+Rad+80.f,DistanceCM*.5f+Rad+80.f,HalfH+140.f);
        TArray<FOverlapResult> Overlaps;
        FCollisionQueryParams Q(SCENE_QUERY_STAT(ShieldChargePassThrough),false,CharacterOwner);
        if(GetWorld()->OverlapMultiByChannel(Overlaps,Mid,FQuat::Identity,ECC_Pawn,FCollisionShape::MakeBox(Extent),Q))
        {
            for(const auto& O:Overlaps)
            {
                AActor* Other=O.GetActor();
                if(!IsValid(Other)||Other==CharacterOwner||!Cast<APawn>(Other))continue;
                if(Other->ActorHasTag(TEXT("VillageDefense")))continue;
                FMonsterCoreStats Stats;
                if(MonsterCoreStats::Get(Other,Stats)&&(Stats.Rank==EMonsterRank::Lord||Stats.Rank==EMonsterRank::Boss))continue;
                if(const auto* Combat=Other->FindComponentByClass<UMonsterCombatComponent>(); Combat && Combat->IsShieldChargeImmovable())continue;
                if(!Capsule->MoveIgnoreActors.Contains(Other))
                {
                    Capsule->IgnoreActorWhenMoving(Other,true);
                    TempIgnored.Add(Other);
                    if(ContactSub)
                    {
                        const FName Tag(*FString::Printf(TEXT("ShieldCharge_%d"),LeaseTags.Num()));
                        ContactSub->AcquirePassthroughLease(CharacterOwner,Tag,0.20f,/*bIgnoreAllPawns=*/false,Other);
                        LeaseTags.Add(Tag);
                    }
                }
            }
        }
    }

    constexpr float MaxChargeStepHeight=45.f;
    constexpr float MaxStepDownSnap=55.f;
    float Remaining=FMath::Max(0.f,DistanceCM);
    if(Remaining>UE_SMALL_NUMBER && !Forward.IsNearlyZero())
    {
        while(Remaining>UE_SMALL_NUMBER)
        {
            const float SubStep=FMath::Min(Remaining,12.f);
            const FVector StepStart=UpdatedComponent->GetComponentLocation();
            bool bBlockedHeadOn=false;

            if(IsMovingOnGround())
            {
                const FVector Delta=CurrentFloor.IsWalkableFloor()
                    ? ComputeGroundMovementDelta(Forward*SubStep,CurrentFloor.HitResult,CurrentFloor.bLineTrace)
                    : (Forward*SubStep);
                FHitResult Hit;
                SafeMoveUpdatedComponent(Delta,Quat,true,Hit);

                if(Hit.bBlockingHit)
                {
                    const float LeftTime=FMath::Clamp(1.f-Hit.Time,0.f,1.f);
                    const FVector LeftDelta=Delta*LeftTime;
                    bool bResolvedHit=false;

                    if(IsWalkable(Hit) && LeftTime>UE_SMALL_NUMBER)
                    {
                        const FVector RampDelta=ComputeGroundMovementDelta(Forward*(SubStep*LeftTime),Hit,false);
                        FHitResult RampHit;
                        SafeMoveUpdatedComponent(RampDelta,Quat,true,RampHit);
                        if(!RampHit.bBlockingHit || IsWalkable(RampHit))
                        {
                            bResolvedHit=true;
                        }
                        else
                        {
                            Hit=RampHit;
                        }
                    }

                    if(!bResolvedHit && !IsWalkable(Hit) && LeftTime>UE_SMALL_NUMBER)
                    {
                        TGuardValue<float> StepGuard(MaxStepHeight,FMath::Max(MaxStepHeight,MaxChargeStepHeight));
                        FStepDownResult StepDown;
                        if(StepUp(GetGravityDirection(),LeftDelta,Hit,&StepDown))
                        {
                            bResolvedHit=true;
                        }
                        else
                        {
                            const FVector WallN2D=Hit.ImpactNormal.GetSafeNormal2D();
                            const float HeadOn=WallN2D.IsNearlyZero()?1.f:FVector::DotProduct(Forward,-WallN2D);
                            if(HeadOn<0.707f)
                            {
                                SlideAlongSurface(LeftDelta,1.f,Hit.ImpactNormal,Hit,true);
                                bResolvedHit=true;
                            }
                            else
                            {
                                bBlockedHeadOn=true;
                            }
                        }
                    }
                }

                // Follow downhill slopes & stairs smoothly; step off larger drops (> 55 cm) into MOVE_Falling without reverting!
                if(IsMovingOnGround())
                {
                    FFindFloorResult NewFloor;
                    FindFloor(UpdatedComponent->GetComponentLocation(),NewFloor,false);
                    if(NewFloor.IsWalkableFloor() && NewFloor.FloorDist<=MaxStepDownSnap)
                    {
                        if(NewFloor.FloorDist>MAX_FLOOR_DIST)
                        {
                            const float DropAmt=FMath::Max(0.f,NewFloor.FloorDist-MIN_FLOOR_DIST);
                            if(DropAmt>0.01f)
                            {
                                FHitResult DownHit;
                                SafeMoveUpdatedComponent(FVector(0.f,0.f,-DropAmt),Quat,true,DownHit);
                                if(bCaptureStairs && !DownHit.bBlockingHit)
                                    FrameStairDisplacement-=DropAmt;
                                FindFloor(UpdatedComponent->GetComponentLocation(),NewFloor,false);
                            }
                        }
                        CurrentFloor=NewFloor;
                        bForceNextFloorCheck=true;
                    }
                    else
                    {
                        SetMovementMode(MOVE_Falling);
                        Velocity.X=0.f;Velocity.Y=0.f;
                        Velocity.Z=FMath::Min(Velocity.Z,0.0);
                    }
                }
            }
            else if(IsFalling())
            {
                // Keep horizontal velocity driven solely by authored charge curve while gravity governs Velocity.Z.
                Velocity.X=0.f;Velocity.Y=0.f;
                const FVector AirDelta=Forward*SubStep;
                FHitResult AirHit;
                SafeMoveUpdatedComponent(AirDelta,Quat,true,AirHit);

                if(AirHit.bBlockingHit)
                {
                    const float LeftTime=FMath::Clamp(1.f-AirHit.Time,0.f,1.f);
                    if(IsWalkable(AirHit) && LeftTime>UE_SMALL_NUMBER)
                    {
                        const FVector RampDelta=ComputeGroundMovementDelta(Forward*(SubStep*LeftTime),AirHit,false);
                        FHitResult RampHit;
                        SafeMoveUpdatedComponent(RampDelta,Quat,true,RampHit);
                    }
                    else
                    {
                        const FVector WallN2D=AirHit.ImpactNormal.GetSafeNormal2D();
                        const float HeadOn=WallN2D.IsNearlyZero()?1.f:FVector::DotProduct(Forward,-WallN2D);
                        if(HeadOn<0.707f && LeftTime>UE_SMALL_NUMBER)
                            SlideAlongSurface(AirDelta*LeftTime,1.f,AirHit.ImpactNormal,AirHit,true);
                        else
                            bBlockedHeadOn=true;
                    }
                }

                // Seamlessly re-attach to lower walkable ground when touching down mid-charge.
                if(Velocity.Z<=0.0)
                {
                    FFindFloorResult LandFloor;
                    FindFloor(UpdatedComponent->GetComponentLocation(),LandFloor,false);
                    if(LandFloor.IsWalkableFloor() && LandFloor.FloorDist<=MAX_FLOOR_DIST+6.f)
                    {
                        if(LandFloor.FloorDist>MIN_FLOOR_DIST)
                        {
                            FHitResult SnapHit;
                            SafeMoveUpdatedComponent(FVector(0.f,0.f,-(LandFloor.FloorDist-MIN_FLOOR_DIST)),Quat,true,SnapHit);
                            FindFloor(UpdatedComponent->GetComponentLocation(),LandFloor,false);
                        }
                        CurrentFloor=LandFloor;
                        Velocity.Z=0.0;
                        SetMovementMode(MOVE_Walking);
                        bForceNextFloorCheck=true;
                    }
                }
            }

            const float StepMoved2D=FMath::Max(0.f,static_cast<float>(FVector::DotProduct(UpdatedComponent->GetComponentLocation()-StepStart,Forward)));
            Remaining-=SubStep;
            if(bBlockedHeadOn || StepMoved2D<SubStep*0.12f)break;
        }
    }

    if(ContactSub && bFinishDepenetrate)
        for(const FName& Tag:LeaseTags)ContactSub->ReleasePassthroughLease(CharacterOwner,Tag);
    if(Capsule)
        for(AActor* Ignored:TempIgnored)
            if(IsValid(Ignored))Capsule->IgnoreActorWhenMoving(Ignored,false);

    // Safe post-charge depenetration (works both grounded and airborne).
    if(bFinishDepenetrate && Capsule && GetWorld())
    {
        const float HalfH=Capsule->GetScaledCapsuleHalfHeight();
        const float Rad=Capsule->GetScaledCapsuleRadius();
        TArray<FOverlapResult> Overlaps;
        FCollisionQueryParams Q(SCENE_QUERY_STAT(ShieldChargeDepenetrate),false,CharacterOwner);
        if(GetWorld()->OverlapMultiByChannel(Overlaps,UpdatedComponent->GetComponentLocation(),FQuat::Identity,
            ECC_Pawn,FCollisionShape::MakeCapsule(Rad+4.f,HalfH),Q))
        {
            for(const auto& O:Overlaps)
            {
                const auto* OtherPawn=Cast<APawn>(O.GetActor());
                if(!IsValid(OtherPawn)||OtherPawn==CharacterOwner||OtherPawn->ActorHasTag(TEXT("VillageDefense")))continue;
                const FVector MyLoc=UpdatedComponent->GetComponentLocation();
                const FVector OtherLoc=OtherPawn->GetActorLocation();
                FVector Push=(MyLoc-OtherLoc).GetSafeNormal2D();
                if(Push.IsNearlyZero())Push=Forward.IsNearlyZero()?CharacterOwner->GetActorForwardVector().GetSafeNormal2D():Forward;
                float OtherRad=42.f;
                if(const auto* OtherCap=OtherPawn->FindComponentByClass<UCapsuleComponent>())OtherRad=OtherCap->GetScaledCapsuleRadius();
                const float Dist2D=FVector::Dist2D(MyLoc,OtherLoc);
                const float Need=FMath::Max(0.f,Rad+OtherRad+10.f-Dist2D);
                if(Need>1.f)
                {
                    if(IsMovingOnGround())
                    {
                        const FVector Moved=ApplyMeleeLungeStep(Push,Need);
                        if(Moved.Size2D()<Need*.5f && !Forward.IsNearlyZero())ApplyMeleeLungeStep(-Forward,Need);
                    }
                    else
                    {
                        FHitResult PushHit;
                        SafeMoveUpdatedComponent(Push*Need,Quat,true,PushHit);
                    }
                }
            }
        }
        // Carry natural forward arc velocity when unobstructed rush finishes while still airborne over a drop.
        if(bKeepAirMomentum && IsFalling() && !Forward.IsNearlyZero())
        {
            constexpr float AirCarrySpeed=360.f;
            Velocity.X=Forward.X*AirCarrySpeed;
            Velocity.Y=Forward.Y*AirCarrySpeed;
            UpdateComponentVelocity();
        }
    }
    return UpdatedComponent->GetComponentLocation()-Start;
}
FVector UFPSCharacterMovementComponent::ApplyFireLanceChargeStep(
    const FVector& Direction, float DistanceCM, bool bFinishDepenetrate, bool& OutArrested, FHitResult& OutBlockingHit)
{
    OutArrested=false;
    OutBlockingHit=FHitResult{};
    if(const auto* Lock=CharacterOwner?CharacterOwner->FindComponentByClass<UCombatStatusFormula>():nullptr;
        Lock&&Lock->BlocksMovement()&&UHandBrainGripLease::Restrains(CharacterOwner))return FVector::ZeroVector;
    if(!CharacterOwner || !UpdatedComponent || (!CharacterOwner->HasAuthority()&&!CharacterOwner->IsLocallyControlled()) ||
        (!IsMovingOnGround() && !IsFalling()) || IsDodging())
        return FVector::ZeroVector;
    const auto* Controller=CharacterOwner->GetController();
    if(!Controller || AFPSGAMEPlayerController::BlocksActionContinuation(Cast<APlayerController>(Controller)))return FVector::ZeroVector;

    auto* Capsule=CharacterOwner->GetCapsuleComponent();
    const FVector Forward=Direction.GetSafeNormal2D();
    const FVector Start=UpdatedComponent->GetComponentLocation();
    const FQuat Quat=UpdatedComponent->GetComponentQuat();

    auto IsLivingHostileMonster=[this](AActor* Actor)->bool
    {
        if(!IsValid(Actor)||Actor==CharacterOwner)return false;
        const auto* Combat=Actor->FindComponentByClass<UMonsterCombatComponent>();
        if(!Combat||Combat->IsDead())return false;
        return !HolyLightTargets::IsFriendly(Actor) && !RangedAttackQuery::IsFriendlyUnit(CharacterOwner,Actor);
    };

    // Only bypass friendly/allied pawns and corpses so co-op teammates never sabotage a charge;
    // EVERY living hostile monster, Boss/Lord, VillageDefense structure, and hard surface arrests cleanly!
    auto* ContactSub = GetWorld() ? GetWorld()->GetSubsystem<UEntityContactSubsystem>() : nullptr;
    TArray<AActor*,TInlineAllocator<8>> TempIgnored;
    TArray<FName,TInlineAllocator<8>> LeaseTags;
    if(Capsule && DistanceCM>0.f && !Forward.IsNearlyZero() && GetWorld())
    {
        const float HalfH=Capsule->GetScaledCapsuleHalfHeight();
        const float Rad=Capsule->GetScaledCapsuleRadius();
        const FVector Mid=Start+Forward*(DistanceCM*.5f);
        const FVector Extent(DistanceCM*.5f+Rad+80.f,DistanceCM*.5f+Rad+80.f,HalfH+140.f);
        TArray<FOverlapResult> Overlaps;
        FCollisionQueryParams Q(SCENE_QUERY_STAT(FireLanceFriendlyPass),false,CharacterOwner);
        if(GetWorld()->OverlapMultiByChannel(Overlaps,Mid,FQuat::Identity,ECC_Pawn,FCollisionShape::MakeBox(Extent),Q))
        {
            for(const auto& O:Overlaps)
            {
                AActor* Other=O.GetActor();
                if(!IsValid(Other)||Other==CharacterOwner||!Cast<APawn>(Other))continue;
                if(Other->ActorHasTag(TEXT("VillageDefense")))continue;
                const auto* Combat=Other->FindComponentByClass<UMonsterCombatComponent>();
                const bool bDeadMonster=Combat&&Combat->IsDead();
                const bool bFriendly=HolyLightTargets::IsFriendly(Other)||RangedAttackQuery::IsFriendlyUnit(CharacterOwner,Other);
                if(!bDeadMonster && !bFriendly)continue;
                if(!Capsule->MoveIgnoreActors.Contains(Other))
                {
                    Capsule->IgnoreActorWhenMoving(Other,true);
                    TempIgnored.Add(Other);
                    if(ContactSub)
                    {
                        const FName Tag(*FString::Printf(TEXT("FireLanceAlly_%d"),LeaseTags.Num()));
                        ContactSub->AcquirePassthroughLease(CharacterOwner,Tag,0.16f,/*bIgnoreAllPawns=*/false,Other);
                        LeaseTags.Add(Tag);
                    }
                }
            }
        }
    }

    const float CapRad=Capsule?Capsule->GetScaledCapsuleRadius():34.f;
    const float CapHalfH=Capsule?Capsule->GetScaledCapsuleHalfHeight():88.f;
    auto ProbeForwardHostile=[&](const FVector& AtLoc,FHitResult& OutHit)->bool
    {
        if(!GetWorld()||Forward.IsNearlyZero())return false;
        TArray<FOverlapResult> Overlaps;
        FCollisionObjectQueryParams ObjParams;
        ObjParams.AddObjectTypesToQuery(ECC_Pawn);
        ObjParams.AddObjectTypesToQuery(ECC_WorldDynamic);
        FCollisionQueryParams Q(SCENE_QUERY_STAT(FireLanceHostileProbe),false,CharacterOwner);
        const FVector ProbeCenter=AtLoc+Forward*(CapRad*0.55f+18.f);
        if(!GetWorld()->OverlapMultiByObjectType(Overlaps,ProbeCenter,FQuat::Identity,ObjParams,
            FCollisionShape::MakeCapsule(CapRad+16.f,FMath::Max(45.f,CapHalfH*0.90f)),Q))
            return false;

        AActor* BestActor=nullptr;
        float BestDistSq=FLT_MAX;
        for(const auto& O:Overlaps)
        {
            AActor* Other=O.GetActor();
            if(!IsLivingHostileMonster(Other))continue;
            const FVector ToM=Other->GetActorLocation()-AtLoc;
            const float FwdProj=static_cast<float>(FVector::DotProduct(ToM,Forward));
            if(FwdProj<-10.f)continue;
            const float DistSq=ToM.SizeSquared2D();
            if(DistSq<BestDistSq)
            {
                BestDistSq=DistSq;
                BestActor=Other;
            }
        }
        if(!IsValid(BestActor))return false;
        OutHit=FHitResult{};
        OutHit.bBlockingHit=true;
        OutHit.HitObjectHandle=FActorInstanceHandle(BestActor);
        OutHit.ImpactPoint=FMath::Lerp(AtLoc,BestActor->GetActorLocation(),0.55f)+FVector(0.f,0.f,20.f);
        OutHit.Location=OutHit.ImpactPoint;
        OutHit.ImpactNormal=-Forward;
        OutHit.Normal=-Forward;
        return true;
    };

    constexpr float MaxChargeStepHeight=45.f;
    constexpr float MaxStepDownSnap=55.f;
    float Remaining=FMath::Max(0.f,DistanceCM);
    if(Remaining>UE_SMALL_NUMBER && !Forward.IsNearlyZero())
    {
        while(Remaining>UE_SMALL_NUMBER)
        {
            const float SubStep=FMath::Min(Remaining,12.f);
            const FVector StepStart=UpdatedComponent->GetComponentLocation();

            // 1) Check immediate forward hostile contact first (catches custom/hovering/boss/immovable monsters cleanly!)
            FHitResult HostileHit;
            if(ProbeForwardHostile(StepStart,HostileHit))
            {
                OutArrested=true;
                OutBlockingHit=HostileHit;
                break;
            }

            FHitResult LastBlockHit;
            bool bHadSolidBlock=false;

            if(IsMovingOnGround())
            {
                const FVector Delta=CurrentFloor.IsWalkableFloor()
                    ? ComputeGroundMovementDelta(Forward*SubStep,CurrentFloor.HitResult,CurrentFloor.bLineTrace)
                    : (Forward*SubStep);
                FHitResult Hit;
                SafeMoveUpdatedComponent(Delta,Quat,true,Hit);

                if(Hit.bBlockingHit)
                {
                    LastBlockHit=Hit;
                    if(IsLivingHostileMonster(Hit.GetActor()))
                    {
                        OutArrested=true;
                        OutBlockingHit=Hit;
                        break;
                    }
                    const float LeftTime=FMath::Clamp(1.f-Hit.Time,0.f,1.f);
                    const FVector LeftDelta=Delta*LeftTime;
                    bool bResolvedHit=false;

                    if(IsWalkable(Hit) && LeftTime>UE_SMALL_NUMBER)
                    {
                        const FVector RampDelta=ComputeGroundMovementDelta(Forward*(SubStep*LeftTime),Hit,false);
                        FHitResult RampHit;
                        SafeMoveUpdatedComponent(RampDelta,Quat,true,RampHit);
                        if(!RampHit.bBlockingHit || IsWalkable(RampHit))
                        {
                            bResolvedHit=true;
                        }
                        else
                        {
                            Hit=RampHit;
                            LastBlockHit=RampHit;
                            if(IsLivingHostileMonster(RampHit.GetActor()))
                            {
                                OutArrested=true;
                                OutBlockingHit=RampHit;
                                break;
                            }
                        }
                    }

                    if(!bResolvedHit && !IsWalkable(Hit) && LeftTime>UE_SMALL_NUMBER)
                    {
                        TGuardValue<float> StepGuard(MaxStepHeight,FMath::Max(MaxStepHeight,MaxChargeStepHeight));
                        FStepDownResult StepDown;
                        if(StepUp(GetGravityDirection(),LeftDelta,Hit,&StepDown))
                        {
                            bResolvedHit=true;
                        }
                        else
                        {
                            bHadSolidBlock=true;
                            const FVector WallN2D=Hit.ImpactNormal.GetSafeNormal2D();
                            const float HeadOn=WallN2D.IsNearlyZero()?1.f:static_cast<float>(FVector::DotProduct(Forward,-WallN2D));
                            if(HeadOn>=0.55f)
                            {
                                OutArrested=true;
                                OutBlockingHit=Hit;
                                break;
                            }
                            SlideAlongSurface(LeftDelta,1.f,Hit.ImpactNormal,Hit,true);
                        }
                    }
                    else if(!bResolvedHit && !IsWalkable(Hit))
                    {
                        bHadSolidBlock=true;
                    }
                }

                if(IsMovingOnGround())
                {
                    FFindFloorResult NewFloor;
                    FindFloor(UpdatedComponent->GetComponentLocation(),NewFloor,false);
                    if(NewFloor.IsWalkableFloor() && NewFloor.FloorDist<=MaxStepDownSnap)
                    {
                        if(NewFloor.FloorDist>MAX_FLOOR_DIST)
                        {
                            const float DropAmt=FMath::Max(0.f,NewFloor.FloorDist-MIN_FLOOR_DIST);
                            if(DropAmt>0.01f)
                            {
                                FHitResult DownHit;
                                SafeMoveUpdatedComponent(FVector(0.f,0.f,-DropAmt),Quat,true,DownHit);
                                if(bCaptureStairs && !DownHit.bBlockingHit)
                                    FrameStairDisplacement-=DropAmt;
                                FindFloor(UpdatedComponent->GetComponentLocation(),NewFloor,false);
                            }
                        }
                        CurrentFloor=NewFloor;
                        bForceNextFloorCheck=true;
                    }
                    else
                    {
                        SetMovementMode(MOVE_Falling);
                        Velocity.X=0.f;Velocity.Y=0.f;
                        Velocity.Z=FMath::Min(Velocity.Z,0.0);
                    }
                }
            }
            else if(IsFalling())
            {
                Velocity.X=0.f;Velocity.Y=0.f;
                const FVector AirDelta=Forward*SubStep;
                FHitResult AirHit;
                SafeMoveUpdatedComponent(AirDelta,Quat,true,AirHit);

                if(AirHit.bBlockingHit)
                {
                    LastBlockHit=AirHit;
                    if(IsLivingHostileMonster(AirHit.GetActor()))
                    {
                        OutArrested=true;
                        OutBlockingHit=AirHit;
                        break;
                    }
                    const float LeftTime=FMath::Clamp(1.f-AirHit.Time,0.f,1.f);
                    if(IsWalkable(AirHit) && LeftTime>UE_SMALL_NUMBER)
                    {
                        const FVector RampDelta=ComputeGroundMovementDelta(Forward*(SubStep*LeftTime),AirHit,false);
                        FHitResult RampHit;
                        SafeMoveUpdatedComponent(RampDelta,Quat,true,RampHit);
                        if(RampHit.bBlockingHit && !IsWalkable(RampHit))
                        {
                            LastBlockHit=RampHit;
                            bHadSolidBlock=true;
                        }
                    }
                    else
                    {
                        bHadSolidBlock=true;
                        const FVector WallN2D=AirHit.ImpactNormal.GetSafeNormal2D();
                        const float HeadOn=WallN2D.IsNearlyZero()?1.f:static_cast<float>(FVector::DotProduct(Forward,-WallN2D));
                        if(HeadOn>=0.55f)
                        {
                            OutArrested=true;
                            OutBlockingHit=AirHit;
                            break;
                        }
                        if(LeftTime>UE_SMALL_NUMBER)
                            SlideAlongSurface(AirDelta*LeftTime,1.f,AirHit.ImpactNormal,AirHit,true);
                    }
                }

                if(Velocity.Z<=0.0)
                {
                    FFindFloorResult LandFloor;
                    FindFloor(UpdatedComponent->GetComponentLocation(),LandFloor,false);
                    if(LandFloor.IsWalkableFloor() && LandFloor.FloorDist<=MAX_FLOOR_DIST+6.f)
                    {
                        if(LandFloor.FloorDist>MIN_FLOOR_DIST)
                        {
                            FHitResult SnapHit;
                            SafeMoveUpdatedComponent(FVector(0.f,0.f,-(LandFloor.FloorDist-MIN_FLOOR_DIST)),Quat,true,SnapHit);
                            FindFloor(UpdatedComponent->GetComponentLocation(),LandFloor,false);
                        }
                        CurrentFloor=LandFloor;
                        Velocity.Z=0.0;
                        SetMovementMode(MOVE_Walking);
                        bForceNextFloorCheck=true;
                    }
                }
            }

            const float StepMoved2D=FMath::Max(0.f,static_cast<float>(FVector::DotProduct(UpdatedComponent->GetComponentLocation()-StepStart,Forward)));
            Remaining-=SubStep;
            // Wedged in corner or blocked by anything stopping forward movement -> arrest immediately!
            if(StepMoved2D<SubStep*0.22f && (bHadSolidBlock || LastBlockHit.bBlockingHit))
            {
                OutArrested=true;
                OutBlockingHit=LastBlockHit;
                break;
            }
            if(ProbeForwardHostile(UpdatedComponent->GetComponentLocation(),HostileHit))
            {
                OutArrested=true;
                OutBlockingHit=HostileHit;
                break;
            }
        }
    }

    if(ContactSub)
        for(const FName& Tag:LeaseTags)ContactSub->ReleasePassthroughLease(CharacterOwner,Tag);
    if(Capsule)
        for(AActor* Ignored:TempIgnored)
            if(IsValid(Ignored))Capsule->IgnoreActorWhenMoving(Ignored,false);

    if(bFinishDepenetrate && !OutArrested && IsFalling() && !Forward.IsNearlyZero())
    {
        constexpr float AirCarrySpeed=360.f;
        Velocity.X=Forward.X*AirCarrySpeed;
        Velocity.Y=Forward.Y*AirCarrySpeed;
        UpdateComponentVelocity();
    }
    return UpdatedComponent->GetComponentLocation()-Start;
}
