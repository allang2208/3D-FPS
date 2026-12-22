#include "FPSLeapRootMotionSource.h"
#include "EntityBodyContact.h"
#include "FPSCharacterMovementComponent.h"
#include "../Skills/LeapStrikeMotion.h"
#include "../Production/ProductionToolComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/MonsterCombatComponent.h"
#include "../Monsters/MonsterCoreStats.h"
#include "Components/CapsuleComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/PhysicsVolume.h"

namespace
{
bool IsPassthroughTargetPawn(const AActor* Actor,const AActor* Self)
{
    if(!IsValid(Actor)||Actor==Self)return false;
    if(Actor->ActorHasTag(TEXT("VillageDefense")))return false;
    return Actor->IsA<APawn>()||Actor->FindComponentByClass<UMonsterCombatComponent>()!=nullptr;
}

UCapsuleComponent* BlockingPawnCapsuleOf(const AActor* Actor)
{
    if(!IsValid(Actor))return nullptr;
    auto* Cap=Actor->FindComponentByClass<UCapsuleComponent>();
    if(!Cap||Cap->GetCollisionEnabled()==ECollisionEnabled::NoCollision)return nullptr;
    if(Cap->GetCollisionResponseToChannel(ECC_Pawn)!=ECR_Block)return nullptr;
    return Cap;
}

bool AreCapsulesOverlapping(const UCapsuleComponent* A,const UCapsuleComponent* B,float MarginCM)
{
    if(!A||!B)return false;
    const FVector Diff=A->GetComponentLocation()-B->GetComponentLocation();
    const double MinR=double(A->GetScaledCapsuleRadius()+B->GetScaledCapsuleRadius()+MarginCM);
    const double MinZ=double(A->GetScaledCapsuleHalfHeight()+B->GetScaledCapsuleHalfHeight()+MarginCM);
    return Diff.SizeSquared2D()<MinR*MinR && FMath::Abs(Diff.Z)<MinZ;
}

bool HasWalkableFloorAhead(const UWorld* World,const ACharacter* Owner,const UCharacterMovementComponent* Move,
    const FVector& ProbeXY,double CurrentFeetZ,float MaxDropCM,float MaxRiseCM)
{
    if(!World||!Move)return false;
    FCollisionQueryParams Q(SCENE_QUERY_STAT(LeapSeparationFloor),false,Owner);
    FCollisionObjectQueryParams ObjQ;
    ObjQ.AddObjectTypesToQuery(ECC_WorldStatic);
    ObjQ.AddObjectTypesToQuery(ECC_WorldDynamic);
    TArray<FHitResult> Hits;
    const FVector Start(ProbeXY.X,ProbeXY.Y,CurrentFeetZ+double(MaxRiseCM));
    const FVector End(ProbeXY.X,ProbeXY.Y,CurrentFeetZ-double(MaxDropCM));
    if(!World->LineTraceMultiByObjectType(Hits,Start,End,ObjQ,Q))return false;
    for(const FHitResult& H:Hits)
    {
        if(!H.bBlockingHit||H.bStartPenetrating)continue;
        if(const AActor* HitActor=H.GetActor())
        {
            if(HitActor->IsA<APawn>()&&!HitActor->ActorHasTag(TEXT("VillageDefense")))continue;
        }
        if(Move->IsWalkable(H))return true;
    }
    return false;
}
}

FRootMotionSource_FPSLeap::FRootMotionSource_FPSLeap()
{
    Settings.UnSetFlag(ERootMotionSourceSettingsFlags::DisablePartialEndTick);
    FinishVelocityParams.Mode=ERootMotionFinishVelocityMode::MaintainLastRootMotionVelocity;
}
FRootMotionSource* FRootMotionSource_FPSLeap::Clone() const{return new FRootMotionSource_FPSLeap(*this);}
UScriptStruct* FRootMotionSource_FPSLeap::GetScriptStruct() const{return StaticStruct();}
bool FRootMotionSource_FPSLeap::Matches(const FRootMotionSource* Other) const
{
    // The accepted endpoint is quantized in the skill receipt. MoveToForce's
    // 0.1 cm endpoint comparison would discard the matching server source.
    return FRootMotionSource::Matches(Other)&&CastSerial==static_cast<const FRootMotionSource_FPSLeap*>(Other)->CastSerial;
}
bool FRootMotionSource_FPSLeap::MatchesAndHasSameState(const FRootMotionSource* Other) const
{
    if(!FRootMotionSource_MoveToForce::MatchesAndHasSameState(Other))return false;
    const auto* Source=static_cast<const FRootMotionSource_FPSLeap*>(Other);
    return bLaunched==Source->bLaunched&&LinearVelocity.Equals(Source->LinearVelocity,.1f);
}
bool FRootMotionSource_FPSLeap::UpdateStateFrom(const FRootMotionSource* Other,bool SimulatedCatchup)
{
    if(!FRootMotionSource_MoveToForce::UpdateStateFrom(Other,SimulatedCatchup))return false;
    const auto* Source=static_cast<const FRootMotionSource_FPSLeap*>(Other);
    LinearVelocity=Source->LinearVelocity;bLaunched=Source->bLaunched;bRestoreVelocity=bLaunched;
    InitialStepSeconds=-1.f;return true;
}
bool FRootMotionSource_FPSLeap::NetSerialize(FArchive& Ar,UPackageMap* Map,bool& Success)
{
    const bool Result=FRootMotionSource_MoveToForce::NetSerialize(Ar,Map,Success);
    Ar.SerializeIntPacked(CastSerial);Ar<<LinearVelocity;Ar<<bLaunched;
    if(Ar.IsLoading()){bRestoreVelocity=bLaunched;InitialStepSeconds=-1.f;}
    Success=Success&&!Ar.IsError();return Result;
}
void FRootMotionSource_FPSLeap::PrepareRootMotion(float SimulationTime,float MovementTickTime,
    const ACharacter&,const UCharacterMovementComponent& Move)
{
    RootMotionParams.Clear();
    // A corrected walking move can briefly restore the previous airborne source.
    // Its last flight velocity must not become a walking override during replay.
    if(Move.IsMovingOnGround())
    {
        Status.SetFlag(ERootMotionSourceStatusFlags::MarkedForRemoval);
        RootMotionParams.Set(FTransform(FVector::ZeroVector));
        return;
    }
    if(!bLaunched&&SimulationTime>UE_SMALL_NUMBER)
    {
        LeapStrike::FTrajectory Path;
        if(LeapStrike::SolveTrajectory(StartLocation,TargetLocation,Move.GetGravityZ(),Move.GetPhysicsVolume()->TerminalVelocity,Path))
        {LinearVelocity=Path.Velocity;bLaunched=true;bRestoreVelocity=true;InitialStepSeconds=SimulationTime;}
    }
    // The override marker suppresses air-control/friction. PhysFalling below
    // consumes the seed once; native gravity and impact deflection own velocity.
    if(bLaunched&&!bRestoreVelocity)LinearVelocity=Move.Velocity;
    // PerformMovement accumulates overrides once before PhysFalling as well.
    // Pass through the incoming physical velocity there; never output zero.
    RootMotionParams.Set(FTransform(LinearVelocity));
    SetTime(FMath::Min(GetTime()+SimulationTime,Duration));
}

void UFPSCharacterMovementComponent::ApplyRootMotionToVelocity(float DeltaTime)
{
    if(IsFalling()&&GetRootMotionSource(LeapStrike::MotionName))return;
    Super::ApplyRootMotionToVelocity(DeltaTime);
}

void UFPSCharacterMovementComponent::PhysFalling(float DeltaTime,int32 Iterations)
{
    auto* Tool=CharacterOwner?CharacterOwner->FindComponentByClass<UProductionToolComponent>():nullptr;
    const auto Base=GetRootMotionSource(LeapStrike::MotionName);
    const auto Source=Base&&Base->GetScriptStruct()==FRootMotionSource_FPSLeap::StaticStruct()?StaticCastSharedPtr<FRootMotionSource_FPSLeap>(Base):nullptr;
    if(!Source&&!(Tool&&Tool->bLeapStrike&&Tool->bLeapLaunched))
    {Super::PhysFalling(DeltaTime,Iterations);return;}
    if(!bLeapMonsterPassthrough)BeginLeapMonsterPassthrough();
    if(Source&&!Source->bLaunched)return;
    if(Source&&Source->InitialStepSeconds>=0.f)
    {DeltaTime=FMath::Min(DeltaTime,Source->InitialStepSeconds);Source->InitialStepSeconds=-1.f;}
    if(Source&&Source->bRestoreVelocity)
    {
        Velocity=Source->LinearVelocity;Source->bRestoreVelocity=false;
        CharacterOwner->ResetJumpState();
    }
    TGuardValue<FVector> NoSteering(Acceleration,FVector::ZeroVector);
    TGuardValue<float> NoDrag(FallingLateralFriction,0.f);
    TGuardValue<float> NoBraking(BrakingDecelerationFalling,0.f);
    TGuardValue<float> NoSeparateBrake(BrakingFriction,0.f);
    Super::PhysFalling(DeltaTime,Iterations);
    if(Source)Source->LinearVelocity=Velocity;
}

void UFPSCharacterMovementComponent::ProcessLanded(const FHitResult& Hit,float RemainingTime,int32 Iterations)
{
    auto* Tool=CharacterOwner?CharacterOwner->FindComponentByClass<UProductionToolComponent>():nullptr;
    // Skill state is not rewound by CMC. A saved move may land again after the
    // predicted contact, and must consume its residual flight velocity again.
    if(!GetRootMotionSource(LeapStrike::MotionName)&&!(Tool&&Tool->bLeapStrike&&Tool->bLeapLaunched))
    {
        Super::ProcessLanded(Hit,RemainingTime,Iterations);
        if(bLeapMonsterPassthrough&&IsMovingOnGround())NotifyLeapGroundedForPassthrough();
        return;
    }
    // Consume the remaining frame at this contact, rather than carrying launch
    // momentum across the floor before the tool's next tick can observe landing.
    Super::ProcessLanded(Hit,0.f,Iterations);
    if(IsMovingOnGround())
    {
        RemoveRootMotionSource(LeapStrike::MotionName);StopMovementImmediately();
        NotifyLeapGroundedForPassthrough();
        if(Tool)Tool->CompleteLeapLanding(Hit);
    }
}

void UFPSCharacterMovementComponent::BeginLeapMonsterPassthrough()
{
    auto* Capsule=CharacterOwner?CharacterOwner->GetCapsuleComponent():nullptr;
    if(!Capsule)return;
    // Release any previous per-actor ignores cleanly before starting a fresh passthrough window.
    for(const auto& Weak:LeapOverlapIgnoredPawns)
    {
        if(AActor* Other=Weak.Get())
        {
            Capsule->IgnoreActorWhenMoving(Other,false);
            if(auto* OtherCap=Other->FindComponentByClass<UCapsuleComponent>())
                OtherCap->IgnoreActorWhenMoving(CharacterOwner,false);
        }
    }
    LeapOverlapIgnoredPawns.Reset();
    bLeapPostLandGraceActive=false;
    LeapPostLandGraceRemaining=0.f;
    LeapPassiveSeparationBudgetCM=LeapStrike::SeparationMaxPassiveCM;
    if(!bLeapMonsterPassthrough)
    {
        SavedLeapPawnResponse=Capsule->GetCollisionResponseToChannel(ECC_Pawn);
        if(auto* ContactSub=GetWorld()?GetWorld()->GetSubsystem<UEntityContactSubsystem>():nullptr)
        {
            ContactSub->AcquirePassthroughLease(CharacterOwner,TEXT("PlayerLeapStrike"),4.5f,/*bIgnoreAllPawns=*/true);
        }
        else if(SavedLeapPawnResponse==ECR_Block)
        {
            Capsule->SetCollisionResponseToChannel(ECC_Pawn,ECR_Overlap);
        }
        bLeapMonsterPassthrough=true;
    }
}

void UFPSCharacterMovementComponent::NotifyLeapGroundedForPassthrough()
{
    if(!bLeapMonsterPassthrough||bLeapPostLandGraceActive)return;
    bLeapPostLandGraceActive=true;
    LeapPostLandGraceRemaining=LeapStrike::PostLandPassthroughSeconds;
    LeapPassiveSeparationBudgetCM=LeapStrike::SeparationMaxPassiveCM;
}

void UFPSCharacterMovementComponent::EndLeapMonsterPassthroughImmediate()
{
    auto* Capsule=CharacterOwner?CharacterOwner->GetCapsuleComponent():nullptr;
    if(bLeapMonsterPassthrough)
    {
        if(auto* ContactSub=GetWorld()?GetWorld()->GetSubsystem<UEntityContactSubsystem>():nullptr)
        {
            ContactSub->ReleasePassthroughLease(CharacterOwner,TEXT("PlayerLeapStrike"));
        }
        else if(Capsule&&SavedLeapPawnResponse!=ECR_Overlap)
        {
            Capsule->SetCollisionResponseToChannel(ECC_Pawn,SavedLeapPawnResponse);
        }
        bLeapMonsterPassthrough=false;
    }
    bLeapPostLandGraceActive=false;
    LeapPostLandGraceRemaining=0.f;
    LeapPassiveSeparationBudgetCM=0.f;
    for(const auto& Weak:LeapOverlapIgnoredPawns)
    {
        if(AActor* Other=Weak.Get())
        {
            if(Capsule)Capsule->IgnoreActorWhenMoving(Other,false);
            if(auto* OtherCap=Other->FindComponentByClass<UCapsuleComponent>())
                if(CharacterOwner)OtherCap->IgnoreActorWhenMoving(CharacterOwner,false);
        }
    }
    LeapOverlapIgnoredPawns.Reset();
}

void UFPSCharacterMovementComponent::AppendLeapCameraIgnoredActors(FCollisionQueryParams& Query) const
{
    for(const auto& Weak:LeapOverlapIgnoredPawns)
        if(const AActor* Other=Weak.Get())Query.AddIgnoredActor(Other);
    if(!bLeapMonsterPassthrough||!CharacterOwner||!GetWorld())return;
    const auto* Capsule=CharacterOwner->GetCapsuleComponent();
    if(!Capsule)return;
    TArray<FOverlapResult> Overlaps;
    FCollisionQueryParams Probe(SCENE_QUERY_STAT(LeapCameraIgnoreProbe),false,CharacterOwner);
    const float R=Capsule->GetScaledCapsuleRadius()+80.f;
    const float H=Capsule->GetScaledCapsuleHalfHeight()+40.f;
    if(GetWorld()->OverlapMultiByObjectType(Overlaps,Capsule->GetComponentLocation(),FQuat::Identity,
        FCollisionObjectQueryParams(ECC_Pawn),FCollisionShape::MakeCapsule(R,H),Probe))
    {
        for(const auto& O:Overlaps)
            if(IsPassthroughTargetPawn(O.GetActor(),CharacterOwner))Query.AddIgnoredActor(O.GetActor());
    }
}

void UFPSCharacterMovementComponent::PruneLeapOverlapIgnoredPawns()
{
    auto* Capsule=CharacterOwner?CharacterOwner->GetCapsuleComponent():nullptr;
    for(int32 I=LeapOverlapIgnoredPawns.Num()-1;I>=0;--I)
    {
        AActor* Other=LeapOverlapIgnoredPawns[I].Get();
        auto* OtherCap=BlockingPawnCapsuleOf(Other);
        if(!Other||!OtherCap||!Capsule||!AreCapsulesOverlapping(Capsule,OtherCap,LeapStrike::SeparationMarginCM))
        {
            if(Other)
            {
                if(Capsule)Capsule->IgnoreActorWhenMoving(Other,false);
                if(auto* RawCap=Other->FindComponentByClass<UCapsuleComponent>())
                    if(CharacterOwner)RawCap->IgnoreActorWhenMoving(CharacterOwner,false);
            }
            LeapOverlapIgnoredPawns.RemoveAtSwap(I);
        }
    }
}

void UFPSCharacterMovementComponent::TickLeapMonsterPassthrough(float DeltaSeconds)
{
    if(!bLeapMonsterPassthrough&&LeapOverlapIgnoredPawns.IsEmpty())return;
    if(!CharacterOwner||!UpdatedComponent||!GetWorld()||MovementMode==MOVE_None)
    {
        EndLeapMonsterPassthroughImmediate();
        return;
    }
    if(const auto* Health=CharacterOwner->FindComponentByClass<UFPSCombatHealthComponent>();Health&&Health->IsDead())
    {
        EndLeapMonsterPassthroughImmediate();
        return;
    }
    auto* Capsule=CharacterOwner->GetCapsuleComponent();
    if(!Capsule){EndLeapMonsterPassthroughImmediate();return;}
    const float SafeDt=FMath::Clamp(DeltaSeconds,0.f,0.1f);

    if(bLeapMonsterPassthrough)
    {
        const auto* Tool=CharacterOwner->FindComponentByClass<UProductionToolComponent>();
        const bool bStillAirborne=IsFalling()&&(GetRootMotionSource(LeapStrike::MotionName)!=nullptr
            ||(Tool&&(Tool->IsLeapControlImmune()||(Tool->bLeapStrike&&Tool->bLeapLaunched&&!Tool->bLeapLanded))));
        if(bStillAirborne)
        {
            bLeapPostLandGraceActive=false;
            return;
        }
        if(!bLeapPostLandGraceActive)NotifyLeapGroundedForPassthrough();
        LeapPostLandGraceRemaining-=SafeDt;
        if(LeapPostLandGraceRemaining>0.f)return;

        // Post-landing grace expired: capture any still-overlapping monster pawns into bidirectional
        // MoveIgnore before restoring global ECC_Pawn collision, so we never physics-lock or snap.
        TArray<FOverlapResult> Overlaps;
        FCollisionQueryParams Q(SCENE_QUERY_STAT(LeapPostGraceCapture),false,CharacterOwner);
        const float ProbeR=Capsule->GetScaledCapsuleRadius()+LeapStrike::SeparationMarginCM;
        const float ProbeH=Capsule->GetScaledCapsuleHalfHeight()+LeapStrike::SeparationMarginCM;
        if(GetWorld()->OverlapMultiByObjectType(Overlaps,UpdatedComponent->GetComponentLocation(),FQuat::Identity,
            FCollisionObjectQueryParams(ECC_Pawn),FCollisionShape::MakeCapsule(ProbeR,ProbeH),Q))
        {
            for(const auto& O:Overlaps)
            {
                AActor* Other=O.GetActor();
                if(!IsPassthroughTargetPawn(Other,CharacterOwner))continue;
                auto* OtherCap=BlockingPawnCapsuleOf(Other);
                if(!OtherCap||!AreCapsulesOverlapping(Capsule,OtherCap,LeapStrike::SeparationMarginCM))continue;
                Capsule->IgnoreActorWhenMoving(Other,true);
                OtherCap->IgnoreActorWhenMoving(CharacterOwner,true);
                LeapOverlapIgnoredPawns.AddUnique(Other);
            }
        }
        if(auto* ContactSub=GetWorld()?GetWorld()->GetSubsystem<UEntityContactSubsystem>():nullptr)
        {
            ContactSub->ReleasePassthroughLease(CharacterOwner,TEXT("PlayerLeapStrike"));
        }
        else if(SavedLeapPawnResponse!=ECR_Overlap)
        {
            Capsule->SetCollisionResponseToChannel(ECC_Pawn,SavedLeapPawnResponse);
        }
        bLeapMonsterPassthrough=false;
        bLeapPostLandGraceActive=false;
        LeapPostLandGraceRemaining=0.f;
    }

    if(LeapOverlapIgnoredPawns.IsEmpty())return;
    PruneLeapOverlapIgnoredPawns();
    if(LeapOverlapIgnoredPawns.IsEmpty()||SafeDt<=UE_SMALL_NUMBER)return;

    // Gentle bounded separation: push light/normal/elite monsters slightly outward on authority,
    // and smoothly glide the player (capped speed & total passive budget, zero large teleport!).
    const FVector MyLoc=UpdatedComponent->GetComponentLocation();
    const float MyRad=Capsule->GetScaledCapsuleRadius();
    const float MyHalfH=Capsule->GetScaledCapsuleHalfHeight();
    FVector SumAway=FVector::ZeroVector;
    float MaxPlayerNeed=0.f;

    for(const auto& Weak:LeapOverlapIgnoredPawns)
    {
        AActor* Other=Weak.Get();
        auto* OtherCap=BlockingPawnCapsuleOf(Other);
        if(!Other||!OtherCap)continue;
        const FVector OtherLoc=OtherCap->GetComponentLocation();
        const float OtherRad=OtherCap->GetScaledCapsuleRadius();
        const float Dist2D=float(FVector::Dist2D(MyLoc,OtherLoc));
        const float Need=FMath::Max(0.f,MyRad+OtherRad+LeapStrike::SeparationMarginCM-Dist2D);
        FVector Away=(MyLoc-OtherLoc).GetSafeNormal2D();
        if(Away.IsNearlyZero())Away=-CharacterOwner->GetActorForwardVector().GetSafeNormal2D();
        if(Away.IsNearlyZero())Away=FVector::ForwardVector;

        bool bNudgedMonster=false;
        if(CharacterOwner->HasAuthority()&&OtherRad<=90.f&&Other->FindComponentByClass<UMonsterCombatComponent>()!=nullptr)
        {
            FMonsterCoreStats Stats;
            const bool bHeavyRank=MonsterCoreStats::Get(Other,Stats)&&(Stats.Rank==EMonsterRank::Lord||Stats.Rank==EMonsterRank::Boss);
            auto* OtherChar=Cast<ACharacter>(Other);
            auto* OtherMove=OtherChar?OtherChar->GetCharacterMovement():nullptr;
            if(!bHeavyRank&&OtherMove&&OtherMove->IsMovingOnGround())
            {
                const float MonsterStep=FMath::Min3(Need*0.65f,LeapStrike::SeparationMonsterSpeedCM*SafeDt,LeapStrike::SeparationMaxStepCM);
                if(MonsterStep>0.25f)
                {
                    const FVector PushDir=-Away;
                    const double MonsterFeetZ=OtherLoc.Z-double(OtherCap->GetScaledCapsuleHalfHeight());
                    if(HasWalkableFloorAhead(GetWorld(),OtherChar,OtherMove,OtherLoc+PushDir*(MonsterStep+14.f),MonsterFeetZ,65.f,45.f))
                    {
                        FHitResult MHit;
                        OtherMove->SafeMoveUpdatedComponent(PushDir*MonsterStep,OtherCap->GetComponentQuat(),true,MHit);
                        if(MHit.bBlockingHit&&MHit.Time<1.f)
                        {
                            FVector SlideDelta=FVector::VectorPlaneProject(PushDir*(MonsterStep*(1.f-MHit.Time)),MHit.ImpactNormal);
                            SlideDelta.Z=0.;
                            if(!SlideDelta.IsNearlyZero())
                            {
                                FHitResult MSlideHit;
                                OtherMove->SafeMoveUpdatedComponent(SlideDelta,OtherCap->GetComponentQuat(),true,MSlideHit);
                            }
                        }
                        bNudgedMonster=true;
                    }
                }
            }
        }
        const float RemainingForPlayer=bNudgedMonster?FMath::Max(0.f,Need*0.55f):Need;
        MaxPlayerNeed=FMath::Max(MaxPlayerNeed,RemainingForPlayer);
        SumAway+=Away*FMath::Max(1.f,RemainingForPlayer);
    }

    if(IsMovingOnGround()&&LeapPassiveSeparationBudgetCM>0.5f&&MaxPlayerNeed>0.5f&&CharacterOwner->GetLocalRole()!=ROLE_SimulatedProxy)
    {
        FVector EscapeDir=SumAway.GetSafeNormal2D();
        if(EscapeDir.IsNearlyZero())EscapeDir=-CharacterOwner->GetActorForwardVector().GetSafeNormal2D();
        if(!Acceleration.IsNearlyZero())
        {
            const FVector InputDir=Acceleration.GetSafeNormal2D();
            if(FVector::DotProduct(InputDir,EscapeDir)>0.15)
                EscapeDir=(EscapeDir*0.45+InputDir*0.55).GetSafeNormal2D();
        }
        const float StepCM=FMath::Min3(MaxPlayerNeed,
            FMath::Min(LeapStrike::SeparationPlayerSpeedCM*SafeDt,LeapStrike::SeparationMaxStepCM),
            LeapPassiveSeparationBudgetCM);
        if(StepCM>0.25f&&!EscapeDir.IsNearlyZero())
        {
            static constexpr float CandidateAngles[]={0.f,45.f,-45.f,90.f,-90.f,135.f,-135.f,180.f};
            const double FeetZ=MyLoc.Z-double(MyHalfH);
            const FQuat Quat=UpdatedComponent->GetComponentQuat();
            for(float AngleDeg:CandidateAngles)
            {
                const FVector Dir=EscapeDir.RotateAngleAxis(double(AngleDeg),FVector::UpVector).GetSafeNormal2D();
                if(!HasWalkableFloorAhead(GetWorld(),CharacterOwner,this,MyLoc+Dir*(StepCM+12.f),FeetZ,65.f,FMath::Max(45.f,MaxStepHeight)))
                    continue;
                const FVector Before=UpdatedComponent->GetComponentLocation();
                FHitResult SlideHit;
                SafeMoveUpdatedComponent(Dir*StepCM,Quat,true,SlideHit);
                if(SlideHit.bBlockingHit&&SlideHit.Time<1.f)
                    SlideAlongSurface(Dir*StepCM,1.f-SlideHit.Time,SlideHit.ImpactNormal,SlideHit,true);
                const float Moved2D=float(FVector::Dist2D(Before,UpdatedComponent->GetComponentLocation()));
                if(Moved2D>=StepCM*0.40f)
                {
                    LeapPassiveSeparationBudgetCM=FMath::Max(0.f,LeapPassiveSeparationBudgetCM-Moved2D);
                    FFindFloorResult NewFloor;
                    FindFloor(UpdatedComponent->GetComponentLocation(),NewFloor,false);
                    if(NewFloor.IsWalkableFloor())
                    {
                        CurrentFloor=NewFloor;
                        AdjustFloorHeight();
                    }
                    break;
                }
            }
        }
    }
    PruneLeapOverlapIgnoredPawns();
}
