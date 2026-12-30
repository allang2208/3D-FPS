#include "PriestessGuardLord.h"
#include "PriestessGuardTuning.h"
#include "FPSCombatHealthComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterTargeting.h"
#include "FleshHandMonster.h"
#include "SymbioticHeartGrabComponent.h"
#include "BoundCongregateCaptureComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Combat/CombatControlImmunity.h"
#include "../Movement/FPSFurnitureRestComponent.h"
#include "../Movement/HorseRiderComponent.h"
#include "../Movement/PlayerKnockdownComponent.h"
#include "../Skills/EnemyAttackDamage.h"
#include "Kismet/GameplayStatics.h"

uint8 APriestessGuardLord::PlanAttackStep(EPriestessMotion Motion) const
{
    using namespace PriestessGuardTuning;
    APawn* Target = StrikeTarget.Get();
    if (!HasAuthority() || !IsValid(Target)) return 0;
    if (Motion==EPriestessMotion::Whirlwind)
    {
        const float Range=FVector::Dist2D(StrikeOrigin,Target->GetActorLocation());
        return uint8(FMath::RoundToInt(SpinEntry(Range,RecedingSpeed(Target,StrikeOrigin))));
    }
    if (!IsRegular(Motion)) return 0;
    const APawn* Body = MonsterTargeting::ContactBody(Target);
    if (!IsValid(Body)) return 0;
    float Radius=0.f, HalfHeight=0.f;
    Body->GetSimpleCollisionCylinder(Radius,HalfHeight);

    // R9 contact distances from the motion root to the pole's front edge.
    // Leave the capsule size unscaled. Plan once so a dodge after release stays a dodge.
    const float Comfortable = BladeGap(Motion,Radius);
    const float Range = FVector::Dist2D(StrikeOrigin,Body->GetActorLocation());
    const float Predicted = FVector::Dist2D(StrikeOrigin,Lead(Target,Motion,0.f));
    const float Outward=RecedingSpeed(Target,StrikeOrigin);
    const float Closing = FMath::Clamp(Predicted-Range,-ContactGrace,Outward>=PressThreshold ? 260.f : ContactGrace);
    const float Requested = FMath::Min(Range+Closing,ContactLimit(Motion)+PursuitAllowance)-Comfortable;
    return Requested <= 5.f ? 0 : uint8(FMath::Clamp(FMath::RoundToInt(Requested),0,int32(MaxStep)));
}

void APriestessGuardLord::LandBlade(APawn* Victim,float Damage,const FVector& Direction,FHitResult& Hit,
    bool bSecondPass,double ContactTime)
{
    if (!HasAuthority() || IsMonsterDead() || !IsValid(Victim)) return;
    const uint16 Serial=Action.Serial;
    const bool Spin=Action.Motion==EPriestessMotion::Whirlwind;
    const float Push=PriestessGuardTuning::PushDistance(Action.Motion);
    const auto* HealthComp=Victim->FindComponentByClass<UFPSCombatHealthComponent>();
    const float Before=HealthComp ? HealthComp->Health : 0.f;
    float Applied=0.f;
    {
        // Only this damage callback may request the authored distance. The shared
        // player path owns its sweep, resistance, owner RPC and duplicate suppression.
        TGuardValue<float> PushScope(AuthoredPush,Push);
        Applied=UGameplayStatics::ApplyPointDamage(Victim,Damage,Direction,Hit,GetController(),this,UEnemyMeleeDamage::StaticClass());
    }
    // A lethal strike or resistance to knockback still has a contact. An evasion,
    // full block or synchronous parry must not create a fictitious flesh sound.
    if (Applied>0.f && Serial==Action.Serial && !IsMonsterDead() &&
        (!IsValid(HealthComp) || HealthComp->Health<Before))
        EmitGuardContact(bSecondPass,Hit.ImpactPoint,ContactTime);
    if (Applied<=0.f || Serial!=Action.Serial || IsMonsterDead() || !IsValid(Victim) ||
        (IsValid(HealthComp) && (HealthComp->IsDead() || HealthComp->Health>=Before)) ||
        !MonsterTargeting::IsLivingOpponent(Victim) || CombatControl::IsImmune(Victim) ||
        Victim->ActorHasTag(TEXT("KnockbackImmune")) || Victim->ActorHasTag(TEXT("ControlImmune")) ||
        MonsterTargeting::ContactBody(Victim)!=Victim) return;

    const FVector Away=Direction.IsNearlyZero() ? GetActorForwardVector().GetSafeNormal2D() : Direction;
    const bool CanDown=Spin && !WhirlwindDownVictims.Contains(Victim) && !Victim->ActorHasTag(TEXT("KnockdownImmune"));
    if (auto* Player=Cast<AFPSGAMECharacter>(Victim))
    {
        if (!CanDown || UPlayerKnockdownComponent::IsKnockedDownOrPending(Player) ||
            UHorseRiderComponent::IsRiding(Player) || UFPSFurnitureRestComponent::IsResting(Player) ||
            Player->IsTraversing() || USymbioticHeartGrabVictimComponent::IsGrabbed(Player) ||
            UBoundCongregateCaptureComponent::IsCaptured(Player)) return;
        // The player component owns the replicated fall and rise. An active
        // knockdown cancels the ordinary delayed push before it can stack.
        auto* Down=UPlayerKnockdownComponent::GetOrCreate(Player);
        if (Down && Down->Apply())
        {
            WhirlwindDownVictims.Add(Victim);
            Player->LaunchCharacter(Away*540.f+FVector(0,0,175.f),true,true);
        }
        return;
    }
    if (auto* Other=Victim->FindComponentByClass<UMonsterCombatComponent>())
    {
        if (CanDown && Other->ReceiveKnockdown(this,Away*540.f+FVector(0,0,220.f),2.f))
            WhirlwindDownVictims.Add(Victim);
        else if (!HealthComp)
            Other->ReceiveDirectedKnockback(this,Away,Push);
    }
    else if (!HealthComp)
        UFleshHandPushComponent::Apply(Cast<ACharacter>(Victim),Away,Push);
}
