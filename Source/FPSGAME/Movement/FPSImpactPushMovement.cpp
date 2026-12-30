#include "FPSCharacterMovementComponent.h"
#include "FPSDodgeRootMotionSource.h"
#include "FPSGroundImpactSource.h"
#include "../Characters/FPSPlayerBodyComponent.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/CombatControlImmunity.h"
#include "../Skills/FPSAbsoluteZeroComponent.h"
#include "../Skills/FPSFireMagicComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "GameFramework/Character.h"
#include "GameFramework/GameStateBase.h"
#include "Engine/World.h"

namespace
{
const FName ImpactPushName(TEXT("HeQueImpactPush"));
// Keep the wall response on the source itself so movement replay sees the same policy.
const FName RecoilPushName(TEXT("GroundedRecoilPush"));
float PushSeconds(float DistanceCM,bool bStunOnWall)
{
    return bStunOnWall ? .16f : FMath::Clamp(.12f+DistanceCM*.0009f,.15f,.27f);
}
double PushClock(const UWorld* World)
{const auto* GS=World->GetGameState();return GS?GS->GetServerWorldTimeSeconds():World->GetTimeSeconds();}
}

FRootMotionSource_FPSGroundImpact::FRootMotionSource_FPSGroundImpact()
{
    Settings.UnSetFlag(ERootMotionSourceSettingsFlags::DisablePartialEndTick);
    Settings.SetFlag(ERootMotionSourceSettingsFlags::IgnoreZAccumulate);
}

bool FRootMotionSource_FPSGroundImpact::Matches(const FRootMotionSource* Other) const
{
    if(!Other || Other->GetScriptStruct()!=StaticStruct() || !FRootMotionSource::Matches(Other))return false;
    const auto* Push=static_cast<const FRootMotionSource_FPSGroundImpact*>(Other);
    // RPC endpoints and movement corrections have different quantization.
    return FMath::Abs(ServerStart-Push->ServerStart)<.1 &&
        StartLocation.Equals(Push->StartLocation,1.) && TargetLocation.Equals(Push->TargetLocation,1.);
}

bool FRootMotionSource_FPSGroundImpact::UpdateStateFrom(const FRootMotionSource* Other,bool SimulatedCatchup)
{
    if(!Other || Other->GetScriptStruct()!=StaticStruct() ||
        !FRootMotionSource_MoveToForce::UpdateStateFrom(Other,SimulatedCatchup))return false;
    ServerStart=static_cast<const FRootMotionSource_FPSGroundImpact*>(Other)->ServerStart;
    return true;
}

bool FRootMotionSource_FPSGroundImpact::NetSerialize(FArchive& Ar,UPackageMap* Map,bool& Success)
{
    const bool Mapped=FRootMotionSource_MoveToForce::NetSerialize(Ar,Map,Success);
    Ar<<ServerStart;
    Success=Success&&!Ar.IsError();
    return Mapped;
}

void FRootMotionSource_FPSGroundImpact::PrepareRootMotion(float SimulationTime,float MovementTickTime,
    const ACharacter& Character,const UCharacterMovementComponent&)
{
    RootMotionParams.Clear();
    float SampleEnd=GetTime()+SimulationTime;
    if(!Character.HasAuthority() && Character.IsLocallyControlled() && Character.GetWorld())
    {
        // A replay may cover several unacknowledged moves that predate
        // the hit. Never run the owner's push faster than the server clock.
        const float Age=float(PushClock(Character.GetWorld())-ServerStart);
        if(Age>=-.15f && Age<=Duration+.25f)
            SampleEnd=FMath::Min(SampleEnd,FMath::Max(0.f,Age));
    }
    if(Duration>UE_SMALL_NUMBER && MovementTickTime>UE_SMALL_NUMBER)
    {
        // A correction can put the owner partway along the sweep before its
        // unacknowledged moves are replayed. Spend only the distance still
        // missing at this sample, never pull back or replay a full impulse.
        const FVector Segment=TargetLocation-StartLocation;
        const FVector Axis=Segment.GetSafeNormal2D();
        const double Length=Segment.Size2D();
        const double Progress=(Character.GetActorLocation()-StartLocation)|Axis;
        const double T=FMath::Clamp(double(SampleEnd)/Duration,0.,1.);
        const double Remaining=Length*T*(2.-T)-FMath::Max(0.,Progress);
        const double Travel=FMath::Clamp(Remaining,0.,2.*Length*FMath::Max(0.f,SimulationTime)/Duration);
        RootMotionParams.Set(FTransform(Axis*(Travel/MovementTickTime)));
    }
    SetTime(SampleEnd);
}

void UFPSCharacterMovementComponent::StartGroundImpact(const FVector& From,const FVector& To,float Age)
{
    if(!CharacterOwner || !UpdatedComponent || MovementMode==MOVE_None)return;
    const float Length=float(FVector::Dist2D(From,To));
    const float Duration=PushSeconds(Length,false);
    if(Length<UE_SMALL_NUMBER || Age>=Duration)return;
    CancelDodge();
    RemoveRootMotionSource(ImpactPushName);
    RemoveRootMotionSource(RecoilPushName);
    auto Source=MakeShared<FRootMotionSource_FPSGroundImpact>();
    Source->InstanceName=RecoilPushName;
    Source->Priority=1100;
    Source->AccumulateMode=ERootMotionAccumulateMode::Override;
    Source->StartLocation=From;
    Source->TargetLocation=To;
    Source->ServerStart=PushClock(GetWorld())-Age;
    Source->Duration=Duration;
    Source->SetTime(Age);
    Source->FinishVelocityParams.Mode=ERootMotionFinishVelocityMode::MaintainLastRootMotionVelocity;
    ApplyRootMotionSource(Source);
    if(auto* Body=CharacterOwner->FindComponentByClass<UFPSPlayerBodyComponent>())
        Body->RecordKnockback((To-From).GetSafeNormal2D(),Length,Duration);
}

void UFPSCharacterMovementComponent::ClientGroundImpact_Implementation(FVector_NetQuantize10 From,FVector_NetQuantize10 To,double StartedAt)
{
    if(!CharacterOwner || CharacterOwner->HasAuthority() || !CharacterOwner->IsLocallyControlled())return;
    const auto Existing=GetRootMotionSource(RecoilPushName);
    if(Existing && Existing->GetScriptStruct()==FRootMotionSource_FPSGroundImpact::StaticStruct())
    {
        const auto* Push=static_cast<const FRootMotionSource_FPSGroundImpact*>(Existing.Get());
        if(Push->StartLocation.Equals(From,1.f) && Push->TargetLocation.Equals(To,1.f))return;
    }
    StartGroundImpact(From,To,FMath::Max(0.f,float(PushClock(GetWorld())-StartedAt)));
}

bool UFPSCharacterMovementComponent::HasImpactPush() const
{
    const auto Active=[](const auto& Sources)
    {
        for(const auto& Source:Sources)if(Source&&(Source->InstanceName==ImpactPushName||Source->InstanceName==RecoilPushName)&&Source->GetTime()<Source->Duration
            &&!Source->Status.HasFlag(ERootMotionSourceStatusFlags::MarkedForRemoval))return true;
        return false;
    };
    return Active(CurrentRootMotion.RootMotionSources)||Active(CurrentRootMotion.PendingAddRootMotionSources);
}

void UFPSCharacterMovementComponent::ApplyImpactPush(const FVector& Direction,float DistanceCM,bool bStunOnWall)
{
    if(!CharacterOwner||!CharacterOwner->HasAuthority()||!FMath::IsFinite(DistanceCM)||DistanceCM<=0.f
        ||Direction.ContainsNaN()||Direction.GetSafeNormal2D().IsNearlyZero())return;
    if(CombatControl::IsImmune(CharacterOwner))return;
    const auto* AZ=CharacterOwner->FindComponentByClass<UFPSAbsoluteZeroComponent>();
    const auto* Fire=CharacterOwner->FindComponentByClass<UFPSFireMagicComponent>();
    if((AZ&&AZ->HasLightStaggerResistance())||(Fire&&Fire->HasDragonLightStaggerResistance()))
    {
        if(DistanceCM<180.f)return;
        DistanceCM*=.35f;
    }
    if(!bStunOnWall)
    {
        const FVector From=CharacterOwner->GetActorLocation();
        const FVector To=From+Direction.GetSafeNormal2D()*DistanceCM;
        StartGroundImpact(From,To,0.f);
        if(!CharacterOwner->IsLocallyControlled())ClientGroundImpact(From,To,PushClock(GetWorld()));
        CharacterOwner->ForceNetUpdate();
        return;
    }
    StartImpactPush(Direction,DistanceCM,0.f,bStunOnWall);
    // The owner starts the same source; native root-motion corrections reconcile
    // its elapsed time and position. Simulated proxies use replicated movement.
    if(!CharacterOwner->IsLocallyControlled())ClientImpactPush(Direction.GetSafeNormal2D(),DistanceCM,PushClock(GetWorld()),bStunOnWall);
    CharacterOwner->ForceNetUpdate();
}

void UFPSCharacterMovementComponent::ApplySelfRecoilPush(const FVector& Direction,float DistanceCM)
{
    if(!CharacterOwner||!CharacterOwner->HasAuthority()||!FMath::IsFinite(DistanceCM)||DistanceCM<=0.f
        ||Direction.ContainsNaN()||Direction.GetSafeNormal2D().IsNearlyZero())return;
    const FVector SafeDir=Direction.GetSafeNormal2D();
    CancelFireLanceChargeMove();
    if(IsFalling())
    {
        Velocity.Z=FMath::Max(Velocity.Z,150.0);
        UpdateComponentVelocity();
    }
    StartImpactPush(SafeDir,DistanceCM,0.f,false);
    if(!CharacterOwner->IsLocallyControlled())ClientImpactPush(SafeDir,DistanceCM,PushClock(GetWorld()),false);
    CharacterOwner->ForceNetUpdate();
}

void UFPSCharacterMovementComponent::ApplySelfRecoilPushLocal(const FVector& Direction,float DistanceCM)
{
    if(!CharacterOwner||CharacterOwner->HasAuthority()||!CharacterOwner->IsLocallyControlled()
        ||!FMath::IsFinite(DistanceCM)||DistanceCM<=0.f||Direction.ContainsNaN()||Direction.GetSafeNormal2D().IsNearlyZero())return;
    const FVector SafeDir=Direction.GetSafeNormal2D();
    CancelFireLanceChargeMove();
    if(IsFalling())
    {
        Velocity.Z=FMath::Max(Velocity.Z,150.0);
        UpdateComponentVelocity();
    }
    StartImpactPush(SafeDir,DistanceCM,0.f,false);
}

void UFPSCharacterMovementComponent::ClientImpactPush_Implementation(FVector_NetQuantizeNormal Direction,float DistanceCM,double StartedAt,bool bStunOnWall)
{
    if(!CharacterOwner||CharacterOwner->HasAuthority()||!CharacterOwner->IsLocallyControlled())return;
    const float Duration=PushSeconds(DistanceCM,bStunOnWall);
    const float Age=FMath::Max(0.f,float(PushClock(GetWorld())-StartedAt));
    // A native correction may have already installed this source before the RPC.
    if(Age>=Duration||HasImpactPush())return;
    StartImpactPush(Direction,DistanceCM,Age,bStunOnWall);
}

void UFPSCharacterMovementComponent::StartImpactPush(const FVector& Direction,float DistanceCM,float Age,bool bStunOnWall)
{
    if(!UpdatedComponent||MovementMode==MOVE_None)return;
    const float Duration=PushSeconds(DistanceCM,bStunOnWall);
    CancelDodge();RemoveRootMotionSource(ImpactPushName);RemoveRootMotionSource(RecoilPushName);
    auto Source=MakeShared<FRootMotionSource_FPSDodge>();
    Source->InstanceName=bStunOnWall?ImpactPushName:RecoilPushName;Source->Priority=1100;
    Source->AccumulateMode=ERootMotionAccumulateMode::Override;
    Source->Duration=Duration;Source->SetTime(Age);
    Source->Force=Direction.GetSafeNormal2D()*(DistanceCM/Duration);
    Source->FinishVelocityParams.Mode=bStunOnWall
        ? ERootMotionFinishVelocityMode::MaintainLastRootMotionVelocity
        : ERootMotionFinishVelocityMode::SetVelocity;
    Source->FinishVelocityParams.SetVelocity=FVector::ZeroVector;
    ApplyRootMotionSource(Source);
    if(auto* Body=CharacterOwner->FindComponentByClass<UFPSPlayerBodyComponent>())Body->RecordKnockback(Direction,DistanceCM,Duration);
}

float UFPSCharacterMovementComponent::SlideAlongSurface(const FVector& Delta,float Time,const FVector& Normal,FHitResult& Hit,bool bHandleImpact)
{
    if(bExecutingImpactPush&&Hit.bBlockingHit&&!IsWalkable(Hit))
    {
        // First wall contact consumes the push. Never turn its remaining ten
        // metres into a slide along the wall or resume after the obstruction.
        const auto ImpactSource=GetRootMotionSource(ImpactPushName);
        const bool FirstImpactContact=ImpactSource&&!ImpactSource->Status.HasFlag(ERootMotionSourceStatusFlags::MarkedForRemoval);
        RemoveRootMotionSource(ImpactPushName);RemoveRootMotionSource(RecoilPushName);Velocity.X=Velocity.Y=0.f;
        // Consume the source before applying control: repeated sweeps/replayed
        // owner moves cannot refresh the same kick's collision stun.
        if(FirstImpactContact&&CharacterOwner&&CharacterOwner->HasAuthority())
        {
            const auto* Health=CharacterOwner->FindComponentByClass<UFPSCombatHealthComponent>();
            if(!Health||!Health->IsDead())UCombatStatusFormula::GetOrAdd(CharacterOwner)->AddStun(2.f);
        }
        return 0.f;
    }
    return Super::SlideAlongSurface(Delta,Time,Normal,Hit,bHandleImpact);
}
