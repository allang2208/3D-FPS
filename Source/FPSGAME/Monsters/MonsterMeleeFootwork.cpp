#include "MonsterMeleeFootwork.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterAIController.h"
#include "MonsterAIContract.h"
#include "MonsterTargeting.h"
#include "MonsterSpellAim.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Movement/EntityBodyContact.h"
#include "../Skills/MagicOcclusion.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/GameStateBase.h"

namespace MonsterMeleeSpacing
{
namespace
{
struct FStepLimits
{
    float Speed, Maximum, TakeUp, Skin;
    bool bMobile=false;
};

FStepLimits Limits(EStep Style)
{
    // cm/s, total cm per beat, initial adjustment, clearance beyond the body.
    switch (Style)
    {
        case EStep::Claw:   return {485.f,490.f,28.f,34.f};
        case EStep::Weapon: return {470.f,330.f,22.f,34.f};
        case EStep::Heavy:  return {428.f,525.f,20.f,38.f};
        case EStep::Bite:   return {540.f,260.f,24.f,22.f};
        case EStep::Assist: return {405.f,210.f, 0.f,18.f};
        case EStep::Mobile: return {395.f,145.f, 0.f,34.f,true};
    }
    return {};
}

// Integral of a trapezoidal weight. Acceleration and planting use the same
// distance even when the last tick crosses contact. No distance is banked.
float Phase(float X)
{
    constexpr float Ramp=.105f;
    X=FMath::Clamp(X,0.f,1.f);
    if (X<Ramp) return X*X/(2.f*Ramp);
    if (X>1.f-Ramp) return 1.f-Ramp-FMath::Square(1.f-X)/(2.f*Ramp);
    return X-.5f*Ramp;
}

void Drive(ACharacter* Actor,APawn* Target,float Previous,float Current,float Begin,float Lock,
    float Contact,float Stop,FStepLimits Tuning,float Turn,const FVector* FixedAxis=nullptr)
{
    if (Previous>=Lock || Current<=Begin || Current<=Previous || Lock<=Begin ||
        !IsValid(Actor) || !Actor->HasAuthority() || !IsValid(Target))return;
    auto* Combat=Actor->FindComponentByClass<UMonsterCombatComponent>();
    auto* Move=Cast<UMonsterCharacterMovementComponent>(Actor->GetCharacterMovement());
    if(!Combat || !Move || !Move->IsMovingOnGround() || Combat->bStunned || Combat->IsControlled() ||
        Combat->IsDead() || Combat->IsKnockedDown())return;
    if(const auto* AI=Cast<AMonsterAIController>(Actor->GetController());
        AI && (!AI->bDecisionEnabled || AI->IsReturningHome()))return;
    if(const auto* Contract=Cast<IMonsterAIContract>(Actor);Contract && Contract->IsMonsterAnchored())return;
    UWorld* World=Actor->GetWorld();
    const double Now=World->GetTimeSeconds();
    const bool First=Combat->StrideSampleAt<0. || Now-Combat->StrideSampleAt>FMath::Max(.35f,Contact-Begin+.1f) ||
        Current<Combat->StrideClock-.001f || Begin!=Combat->StrideBegin || Contact!=Combat->StrideContact;
    if(!First && Current<=Combat->StrideClock)return;
    const FVector Gap=Target->GetActorLocation()-Actor->GetActorLocation();
    const float Range=float(Gap.Size2D());
    if(First)
    {
        Combat->StrideTarget=Target;
        Combat->StrideBegin=Begin;
        Combat->StrideContact=Contact;
        Combat->bStridePresented=false;
        const float Desired=Stop>0.f?Stop:Combat->StopRange()-Tuning.TakeUp;
        // A long-range secondary skill must not dictate the stop of a close attack.
        Combat->StrideStop=FMath::Clamp(Desired, FMath::Max(0.f,Range-Tuning.TakeUp), Range);
    }
    else Previous=FMath::Max(Previous,Combat->StrideClock);
    Combat->StrideClock=Current;
    Combat->StrideSampleAt=Now;
    // Remain committed to one actor through the beat, even after a threat change.
    if(Combat->StrideTarget.Get()!=Target || Target==Actor || !MonsterTargeting::IsLivingOpponent(Target) ||
        MonsterTargeting::ContactBody(Target)!=Target || MonsterTargeting::IsDownedArtisan(Target))return;
    const auto* Status=Combat->ResolveStatusComponent();
    if(Status && (Status->BlocksMovement() || Status->IsFrozen() || Status->IsPetrified() || Status->IsStunned()))return;
    const float Rate=Status?FMath::Clamp(Status->MovementMultiplier(),0.f,1.f):1.f;
    const float A=FMath::Max(Previous,Begin), B=FMath::Min(Current,Lock);
    if(Rate<=0.f || A>=B || Range<1.f || FMath::Abs(Actor->GetNavAgentLocation().Z-Target->GetNavAgentLocation().Z)>145.)return;
    const FVector Facing=FixedAxis?*FixedAxis:Actor->GetActorForwardVector().GetSafeNormal2D();
    if((Facing|Gap)<.78*Range)return;
    auto* Bodies=World->GetSubsystem<UEntityContactSubsystem>();
    if(!Bodies || Bodies->AreMutuallyPassthrough(Actor,Target))return;
    if(Range<=Combat->StrideStop+.1f && Turn<=0.f)return;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(MeleeStride),false,Actor);
    Query.AddIgnoredActor(Target);
    Target->ForEachAttachedActors([&Query](AActor* A){if(A)Query.AddIgnoredActor(A);return true;});
    FHitResult Block;
    if(MagicOcclusion::TraceBlocker(World,Actor->GetPawnViewLocation(),Target->GetActorLocation(),Query,Block,Actor))return;
    const float Duration=Lock-Begin;
    const float Seconds=FMath::Min(Current-Previous,.125f);
    // The last short push stays straight after the old aim cut-off.
    const float AimEnd=Lock-FMath::Min(.13f,.17f*Duration);
    if(Turn>0.f && A<AimEnd)
    {
        const FVector Aim=MonsterSpellAim::PredictTargetPosition(Actor,Target,FMath::Min(Contact-B,.24f),55.f,.6f);
        const float Yaw=FMath::FixedTurn(float(Actor->GetActorRotation().Yaw),float((Aim-Actor->GetActorLocation()).Rotation().Yaw),
            Turn*FMath::Min(FMath::Min(B,AimEnd)-A,Seconds));
        Actor->SetActorRotation(FRotator(0,Yaw,0));
    }
    const FVector Dir=FixedAxis?*FixedAxis:Actor->GetActorForwardVector().GetSafeNormal2D();
    const float GapToSpend=float(Gap|Dir)-Combat->StrideStop;
    if(GapToSpend<=.1f)return;
    const float Slice=Phase((B-Begin)/Duration)-Phase((A-Begin)/Duration);
    const float Speed=Tuning.bMobile?FMath::Max(0.f,Tuning.Speed*Rate-FMath::Max(0.f,float(Move->Velocity|Dir))):Tuning.Speed*Rate;
    const float Budget=FMath::Min(Duration*Speed,Tuning.Maximum*Rate/.895f);
    float Left=FMath::Min3(GapToSpend,Budget*Slice,Seconds*Speed);
    while(Left>.05f)
    {
        const float Step=Bodies->ClampMeleeLungeDelta(Actor,Target,Dir,FMath::Min(Left,14.f),Tuning.Skin);
        if(Step<=.05f)break;
        const FVector From=Actor->GetActorLocation();
        FFindFloorResult Floor;
        Move->FindFloor(From+Dir*Step,Floor,false);
        if(!Floor.IsWalkableFloor() || Floor.GetDistanceToFloor()>Move->MaxStepHeight)break;
        if(!Move->CurrentFloor.IsWalkableFloor())Move->FindFloor(From,Move->CurrentFloor,false);
        if(!Move->CurrentFloor.IsWalkableFloor())break;
        Move->MoveAlongFloor(Dir*(Step*60.f),1.f/60.f);
        Move->bForceNextFloorCheck=true;
        Left-=Step;
        const float Travel=float((Actor->GetActorLocation()-From)|Dir);
        if(Travel>.1f && !Combat->bStridePresented)
        {
            Combat->bStridePresented=true;
            const auto* GS=World->GetGameState();
            const double Stamp=GS?GS->GetServerWorldTimeSeconds():Now;
            Combat->MeleeStrideUntil=float(Stamp)+FMath::Clamp(Contact-B+.10f,.14f,1.6f);
        }
        if(Travel<.8f*Step || !Move->IsMovingOnGround())break;
    }
}
}

float AreaEntry(const ACharacter* Owner,const APawn* Target,float Range,float LookAhead,float StopFloor)
{
    if(!IsValid(Owner) || !IsValid(Target) || !Target->IsPlayerControlled() ||
        MonsterTargeting::ContactBody(Target)!=Target || Range<=StopFloor)return Range;
    const auto* Status=Owner->FindComponentByClass<UCombatStatusFormula>();
    if(Status && Status->BlocksMovement())return Range;
    const FVector Here=Owner->GetActorLocation(),At=Target->GetActorLocation();
    const FVector Axis=(At-Here).GetSafeNormal2D();
    if((Target->GetVelocity()|Axis)<30. || FVector::DistSquared2D(At,Here)>FMath::Square(Range))return Range;
    const FVector Predicted=MonsterSpellAim::PredictTargetPosition(Owner,Target,LookAhead,135.f,.82f);
    return Range-FMath::Clamp(float((Predicted-At)|Axis),0.f,Range-StopFloor);
}

void Beat(ACharacter* Attacker,APawn* Target,float Previous,float Current,float Contact,EStep Style,float Begin,float Stop)
{
    if(Current<=Begin || Previous>=Contact || Contact<=Begin)return;
    const float Lock=Contact-FMath::Min(.055f,(Contact-Begin)*.15f);
    Drive(Attacker,Target,Previous,Current,Begin,Lock,Contact,Stop,Limits(Style),0.f);
}

void SideSweep(ACharacter* Attacker,APawn* Target,float Previous,float Current,float LockAt,float StartYaw)
{
    const FVector Axis=FRotator(0,StartYaw,0).Vector();
    Drive(Attacker,Target,Previous,Current,0.f,LockAt,LockAt,140.f,{510.f,208.f,58.f,18.f},0.f,&Axis);
}

void WindupStep(ACharacter* Attacker,APawn* Target,float Previous,float Current,
    float LockAt,float Stop,float Budget,float YawRate,float Skin)
{
    auto Tuning=Limits(Skin<10.f?EStep::Bite:EStep::Claw);
    // Ground bites with a 58 cm jaw offset have a very narrow contact window.
    if(Skin<5.f)Tuning.Speed=665.f;
    Tuning.Skin=Skin;
    Tuning.TakeUp=Budget;
    Drive(Attacker,Target,Previous,Current,0.f,LockAt,LockAt,Stop,Tuning,YawRate);
}
}
