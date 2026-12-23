#include "HeQueMonster.h"
#include "MonsterCombatComponent.h"
#include "LoadbearerLord.h"
#include "MonsterAIContract.h"
#include "RootCrownRigPreview.h"
#include "M66IncineratorMonster.h"
#include "BoundCongregate.h"
#include "NightWardenMonster.h"
#include "UnknownHumanoid.h"
#include "VortexCofferM25.h"
#include "M10Mawcrawler.h"
#include "SpiralPillarM14.h"
#include "HangingBellM09.h"
#include "MonsterObstacleCollision.h"
#include "MonsterAIController.h"
#include "NurseZombie.h"
#include "HumanoidKnockdownComponent.h"
#include "HandBrainMonster.h"
#include "FleshHandMonster.h"
#include "PoisonMaggotMonster.h"
#include "HundredEyedSlagMonster.h"
#include "WolfMonster.h"
#include "../Combat/CombatControlImmunity.h"
#include "../Combat/CombatStatusFormula.h"
#include "GameFramework/CharacterMovementComponent.h"

void UMonsterCombatComponent::InterruptOwnerAttack(float Seconds,bool bAllowHandBrain)
{
    AActor* Owner=GetOwner();
    if(!Owner||bReactionLocked)return;
    if(const auto* Bearer=Cast<ALoadbearerLord>(Owner);Bearer && Bearer->ResistsStagger())return;
    if(CustomInterruptHandler){CustomInterruptHandler(Seconds);return;}
    // Unified synchronous interrupt dispatch shared by ReceiveParry, ReceiveStun, ReceiveHit and ApplyToughnessReaction.
    if(auto* Unknown=Cast<AUnknownHumanoid>(Owner))Unknown->Interrupt(Seconds);
    else if(Owner->IsA<ANightWardenMonster>())BeginReaction(Seconds);
    else if(auto* BC=Cast<ABoundCongregate>(Owner))BC->InterruptAttack(Seconds);
    else if(auto* HeQue=Cast<AHeQueMonster>(Owner))HeQue->InterruptAttack(Seconds);
    else if(auto* M66=Cast<AM66IncineratorMonster>(Owner))M66->InterruptAttack(Seconds);
    else if(auto* Crown=Cast<ARootCrownRigPreview>(Owner))Crown->InterruptAttack(Seconds);
    else if(auto* M25=Cast<AVortexCofferM25>(Owner))M25->InterruptAttack(Seconds);
    else if(auto* M14=Cast<ASpiralPillarM14>(Owner))M14->InterruptAttack(Seconds);
    else if(auto* M09=Cast<AHangingBellM09>(Owner))M09->InterruptAttack(Seconds);
    else if(auto* M10=Cast<AM10Mawcrawler>(Owner))M10->InterruptAttack(Seconds);
    else if(auto* S=Cast<AHundredEyedSlagMonster>(Owner))S->InterruptAttack(Seconds);
    else if(auto* F=Cast<AFleshHandMonster>(Owner))F->InterruptAttack(Seconds);
    else if(auto* W=Cast<AWolfMonster>(Owner))W->InterruptAttack(Seconds);
    else if(auto* M=Cast<APoisonMaggotMonster>(Owner))M->InterruptAttack(Seconds);
    else if(auto* N=Cast<ANurseZombie>(Owner))N->InterruptAttack(Seconds);
    else if(auto* H=Cast<AHandBrainMonster>(Owner)){if(bAllowHandBrain)H->InterruptAttack(Seconds);}
    else if(auto* Contract=Cast<IMonsterAIContract>(Owner)){Contract->InterruptMonsterAttack(Seconds);BeginReaction(Seconds);}
    else BeginReaction(Seconds);
}

void UMonsterCombatComponent::ReceiveParry(APawn* Defender,float Seconds,float KnockbackCM)
{
    if(bReactionLocked || !GetOwner()->HasAuthority() || IsDead() || GetOwner()->ActorHasTag(TEXT("ParryImmune")))return;
    if(const auto* Bearer=Cast<ALoadbearerLord>(GetOwner());Bearer && Bearer->ResistsStagger())return;
    const FVector Before=GetOwner()->GetActorLocation();
    const auto* Nurse=Cast<ANurseZombie>(GetOwner());
    if(IsKnockedDown())return;
    ++ExplicitKnockbackSerial;
    const float AttackTime=Nurse?Nurse->StateTime:-1.f;
    // Set reaction context before InterruptOwnerAttack starts each monster's pose.
    bParryReaction=true;
    ParryPushDirection=IsValid(Defender)?(GetOwner()->GetActorLocation()-Defender->GetActorLocation()).GetSafeNormal2D():FVector::ZeroVector;
    if(ParryPushDirection.IsNearlyZero())ParryPushDirection=-GetOwner()->GetActorForwardVector().GetSafeNormal2D();
    ParryPushDistance=0.f;ParryPushAge=0.f;
    const float Remaining=IsControlled()?FMath::Max(0.f,ReactionDuration-ReactionTime):0.f;
    const bool bControlImmune=CombatControl::IsImmune(GetOwner());
    if(!bControlImmune && Seconds>0.f)
    {
        RegisterExplicitStun(Seconds);
        // 同步写入正式眩晕状态（UCombatStatusFormula + UStatusEffectsComponent "stun"），
        // 让怪物血条眩晕图标、联机同步以及所有基于 Status->IsStunned() 的 AI 门禁与弹反时长一致生效。
        if(auto* Status=UCombatStatusFormula::GetOrAdd(GetOwner()))
            Status->RegisterExternalStunStatus(Seconds);
    }
    Seconds=FMath::Max(StunSecondsRemaining(),Remaining);
    if(!UsesToughnessBar()){Toughness=0.f;SinceHit=0.f;PublishToughnessState();}
    InterruptOwnerAttack(Seconds,true);
    if(auto* Pawn=Cast<ACharacter>(GetOwner()))
    {
        Pawn->GetCharacterMovement()->StopMovementImmediately();
        if(auto* AI=Cast<AMonsterAIController>(Pawn->GetController())){AI->StopMovement();AI->RememberDamage(Defender);}
    }
    if(KnockbackCM>0.f&&!GetOwner()->ActorHasTag(TEXT("KnockbackImmune")))
    {
        // Tiny immediate separation (<= 4 cm) avoids frame-0 capsule overlap without a jarring 20% teleport jump;
        // the rest glides smoothly on the shared terrain-aware cubic impulse curve!
        const float ImmediateDistance = FMath::Min(4.f, KnockbackCM * 0.10f);
        if(MoveParryPush(ImmediateDistance))
        {
            ParryPushDistance = FMath::Max(0.f, KnockbackCM - ImmediateDistance);
            ParryPushDuration = ComputeKnockbackDuration(KnockbackCM);
        }
        MulticastKnockbackFeedback(ParryPushDirection, KnockbackCM, false);
        if(auto* Pawn = Cast<ACharacter>(GetOwner())) Pawn->ForceNetUpdate();
    }
    UE_LOG(LogTemp,Display,TEXT("MONSTER_PARRY target=%s attack_time=%.3f stun_seconds=%.2f controlled=%d initial_push_cm=%.2f remaining_push_cm=%.2f"),
        *GetOwner()->GetName(),AttackTime,StunSecondsRemaining(),IsControlled(),FVector::Dist2D(Before,GetOwner()->GetActorLocation()),ParryPushDistance);
}
void UMonsterCombatComponent::TickParryPush(float Delta)
{
    if(ParryPushDistance<=0.f)return;
    AdvanceKnockbackPush(ParryPushDirection, ParryPushDistance, ParryPushAge, ParryPushDuration, Delta, ParryPushDistance >= 90.f);
}
bool UMonsterCombatComponent::MoveParryPush(float Distance)
{
    auto* Pawn=Cast<ACharacter>(GetOwner());
    auto* Move=Pawn?Pawn->GetCharacterMovement():nullptr;
    if(!Move || !Move->UpdatedComponent)return false;
    FHitResult Hit;
    const FVector FlatDelta=ParryPushDirection*Distance;
    FVector Delta=FlatDelta;
    if(Move->IsMovingOnGround() && Move->CurrentFloor.IsWalkableFloor())
    {
        const FVector N=Move->CurrentFloor.HitResult.ImpactNormal;
        if(N.Z>0.05f && N.Z<0.9999f)
        {
            const FVector Ramp(FlatDelta.X,FlatDelta.Y,-(FlatDelta.X*N.X+FlatDelta.Y*N.Y)/N.Z);
            Delta=Ramp.GetSafeNormal()*FlatDelta.Size2D();
        }
    }
    const float Fraction=MonsterObstacleCollision::LimitPush(Pawn,Delta);
    Move->SafeMoveUpdatedComponent(Delta*Fraction,Pawn->GetActorQuat(),true,Hit);
    Move->bForceNextFloorCheck=true;
    return Fraction>=1.f && !Hit.bBlockingHit;
}
