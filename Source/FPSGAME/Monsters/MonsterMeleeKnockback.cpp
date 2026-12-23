#include "HeQueMonster.h"
#include "LoadbearerLord.h"
#include "DrownedNunLord.h"
#include "MonsterCombatComponent.h"
#include "UnknownHumanoid.h"
#include "RootCrownRigPreview.h"
#include "M66IncineratorMonster.h"
#include "VortexCofferM25.h"
#include "M10Mawcrawler.h"
#include "SpiralPillarM14.h"
#include "HangingBellM09.h"
#include "MonsterObstacleCollision.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "MonsterAIController.h"
#include "WolfMonster.h"
#include "PoisonMaggotMonster.h"
#include "HundredEyedSlagMonster.h"
#include "NurseZombie.h"
#include "MinerZombie.h"
#include "HumanoidKnockdownComponent.h"
#include "HandBrainMonster.h"
#include "FleshHandMonster.h"
#include "FleshHandKnockdownComponent.h"
#include "MonsterCoreStats.h"
#include "MonsterAIContract.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/CombatControlImmunity.h"
#include "../FPSGAMECharacter.h"
#include "../Weapons/Shield/ShieldImpactFXSubsystem.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"

namespace
{
inline float CubicRem(float U)
{
    const float Inv = 1.f - FMath::Clamp(U, 0.f, 1.f);
    return Inv * Inv * Inv;
}
}

float UMonsterCombatComponent::ComputeKnockbackDuration(float DistanceCM)
{
    // Short shoves (<= 110 cm) complete in a crisp 0.15 s; stronger heavy knockbacks
    // (Shield Slam / Shield Charge 200-360 cm) scale smoothly up to 0.30 s for grounded weight.
    return FMath::Clamp(0.15f + FMath::Max(0.f, DistanceCM - 110.f) * 0.00050f, 0.15f, 0.30f);
}

void UMonsterCombatComponent::ArmShieldChargeWallSlam(APawn* Attacker, float BonusDamage, float ExtraStunSeconds)
{
    if (bReactionLocked) return;
    if (!GetOwner() || !GetOwner()->HasAuthority() || !GetWorld() || !IsValid(Attacker) || BonusDamage <= 0.f) return;
    ShieldChargeWallAttacker = Attacker;
    ShieldChargeWallBonusDamage = BonusDamage;
    ShieldChargeWallBonusStun = FMath::Max(0.f, ExtraStunSeconds);
    ShieldChargeWallExpiresAt = GetWorld()->GetTimeSeconds() + 1.0;
}

void UMonsterCombatComponent::ReceiveDirectedPull(APawn* Attacker,const FVector& Destination,float MaximumDistanceCM)
{
    auto* Pawn=Cast<ACharacter>(GetOwner());
    if(!Pawn||!Pawn->HasAuthority()||IsDead()||IsKnockedDown()||MaximumDistanceCM<=0.f
        ||Pawn->ActorHasTag(TEXT("KnockbackImmune"))||Pawn->ActorHasTag(TEXT("ControlImmune"))||Pawn->ActorHasTag(TEXT("Boss")))return;
    if(const auto* Status=Pawn->FindComponentByClass<UCombatStatusFormula>();Status&&Status->IsImmune())return;
    if(const auto* Bearer=Cast<ALoadbearerLord>(Pawn);Bearer && Bearer->ResistsStagger())return;
    FMonsterCoreStats Stats;MonsterCoreStats::Get(Pawn,Stats);
    if(Stats.Rank==EMonsterRank::Boss)return;
    if(Stats.Rank==EMonsterRank::Elite||Stats.Rank==EMonsterRank::Lord)
        MaximumDistanceCM*=1.f-ToughnessResistance(EMonsterAttackForm::Impact);
    const FVector Offset=Destination-Pawn->GetActorLocation();
    const float StopDistance=Pawn->GetCapsuleComponent()->GetScaledCapsuleRadius()+20.f;
    const float Distance=FMath::Min(MaximumDistanceCM,FMath::Max(0.f,Offset.Size2D()-StopDistance));
    if(Distance<=0.f)return;
    ++ExplicitKnockbackSerial;
    MeleePushDirection=Offset.GetSafeNormal2D();MeleePushDistance=Distance;MeleePushAge=0.f;
    MeleePushDuration=ComputeKnockbackDuration(Distance);
    // No extra stun, launch, poise reset or teleport. Existing movement sweep owns walls/floor.
    Pawn->GetCharacterMovement()->StopMovementImmediately();
    if(auto* AI=Cast<AMonsterAIController>(Pawn->GetController())){AI->StopMovement();AI->RememberDamage(Attacker);}
    Pawn->ForceNetUpdate();
}

void UMonsterCombatComponent::ReceiveMeleeKnockback(APawn* Attacker,float DistanceCM)
{
    const FVector Dir = IsValid(Attacker)
        ? (GetOwner()->GetActorLocation() - Attacker->GetActorLocation()).GetSafeNormal2D()
        : -GetOwner()->GetActorForwardVector().GetSafeNormal2D();
    ReceiveDirectedKnockback(Attacker, Dir, DistanceCM);
}

void UMonsterCombatComponent::ReceiveDirectedKnockback(APawn* Attacker,const FVector& PushDirection,float DistanceCM)
{
    if(!GetOwner()||!GetOwner()->HasAuthority()||IsDead()||DistanceCM<=0.f||GetOwner()->ActorHasTag(TEXT("KnockbackImmune")))return;
    if(IsKnockedDown())return;
    if(const auto* Bearer=Cast<ALoadbearerLord>(GetOwner());Bearer && Bearer->ResistsStagger())return;
    FVector Dir = PushDirection.GetSafeNormal2D();
    if(Dir.IsNearlyZero())
        Dir = IsValid(Attacker) ? (GetOwner()->GetActorLocation() - Attacker->GetActorLocation()).GetSafeNormal2D() : -GetOwner()->GetActorForwardVector().GetSafeNormal2D();
    if(Dir.IsNearlyZero()) return;
    ++ExplicitKnockbackSerial;

    // Smart stacking: if already mid-knockback, blend remaining momentum with fresh impulse instead of snapping backwards.
    float EffectiveDistance = DistanceCM;
    if(MeleePushDistance > 0.f && MeleePushDuration > 0.f && MeleePushAge < MeleePushDuration)
    {
        const float RemDist = MeleePushDistance * CubicRem(MeleePushAge / MeleePushDuration);
        const FVector Combined = MeleePushDirection * (RemDist * 0.45f) + Dir * DistanceCM;
        if(!Combined.IsNearlyZero()) Dir = Combined.GetSafeNormal2D();
        EffectiveDistance = FMath::Min(FMath::Max(DistanceCM, RemDist + DistanceCM * 0.40f), 460.f);
    }

    // Cancel competing forward AI velocity so locomotion never fights the knockback slide.
    if(auto* Pawn = Cast<ACharacter>(GetOwner()))
    {
        if(auto* Move = Pawn->GetCharacterMovement())
        {
            Move->Velocity.X = 0.;
            Move->Velocity.Y = 0.;
        }
        Pawn->ConsumeMovementInputVector();
        if(EffectiveDistance >= 75.f)
        {
            if(auto* AI = Cast<AMonsterAIController>(Pawn->GetController()))
            {
                AI->StopMovement();
                if(IsValid(Attacker)) AI->RememberDamage(Attacker);
            }
        }
        Pawn->ForceNetUpdate();
    }

    // Zero frame-0 teleport pop: explosive cubic ease-out peaks at 3x mean velocity right on frame 1!
    MeleePushDirection = Dir;
    MeleePushDistance = EffectiveDistance;
    MeleePushAge = 0.f;
    MeleePushDuration = ComputeKnockbackDuration(EffectiveDistance);
    MulticastKnockbackFeedback(Dir, EffectiveDistance, false);
}

void UMonsterCombatComponent::ReceiveStun(APawn* Attacker,float Seconds,float KnockbackCM)
{
    const FVector Dir = IsValid(Attacker)
        ? (GetOwner()->GetActorLocation() - Attacker->GetActorLocation()).GetSafeNormal2D()
        : -GetOwner()->GetActorForwardVector().GetSafeNormal2D();
    ReceiveDirectedStun(Attacker, Seconds, Dir, KnockbackCM);
}

void UMonsterCombatComponent::ReceiveDirectedStun(APawn* Attacker,float Seconds,const FVector& PushDirection,float KnockbackCM)
{
    // Explicit skill stun, independent of toughness stagger and its duration.
    if(bReactionLocked||!GetOwner()||!GetOwner()->HasAuthority()||IsDead())return;
    if(const auto* Bearer=Cast<ALoadbearerLord>(GetOwner());Bearer && Bearer->ResistsStagger())return;
    if(Seconds<=0.f){ReceiveDirectedKnockback(Attacker,PushDirection,KnockbackCM);return;}
    if(auto* HeQue=Cast<AHeQueMonster>(GetOwner());HeQue&&HeQue->IsKnockedDown())
    {RegisterExplicitStun(Seconds);HeQue->ExtendControl(Seconds);return;}
    if(auto* M66=Cast<AM66IncineratorMonster>(GetOwner());M66&&M66->IsKnockedDown())
    {RegisterExplicitStun(Seconds);M66->ExtendControl(Seconds);return;}
    if(auto* Crown=Cast<ARootCrownRigPreview>(GetOwner());Crown&&Crown->IsKnockedDown())
    {RegisterExplicitStun(Seconds);Crown->ExtendControl(Seconds);return;}
    if(auto* F=Cast<AFleshHandMonster>(GetOwner());F&&F->Knockdown&&F->Knockdown->IsControlling())
    { RegisterExplicitStun(Seconds);F->Knockdown->ExtendControl(Seconds);return; }
    if(auto* N=Cast<ANurseZombie>(GetOwner());N && N->Knockdown && N->Knockdown->IsControlling())
    { RegisterExplicitStun(Seconds);N->Knockdown->ExtendControl(Seconds);return; }
    if(auto* Contract=Cast<IMonsterAIContract>(GetOwner());Contract && Contract->IsMonsterKnockedDown())
    { RegisterExplicitStun(Seconds);Contract->ExtendMonsterKnockdownControl(Seconds);return; }
    if(auto* Pawn=Cast<ACharacter>(GetOwner()))
    {
        Pawn->GetCharacterMovement()->StopMovementImmediately();
        if(auto* AI=Cast<AMonsterAIController>(Pawn->GetController())){AI->StopMovement();AI->RememberDamage(Attacker);}
        Pawn->ForceNetUpdate();
    }
    const float Remaining=IsControlled()?FMath::Max(0.f,ReactionDuration-ReactionTime):0.f;
    RegisterExplicitStun(Seconds);
    Seconds=FMath::Max(StunSecondsRemaining(),Remaining);
    bParryReaction=false;
    if(!UsesToughnessBar()){Toughness=0.f;SinceHit=0.f;PublishToughnessState();}
    InterruptOwnerAttack(Seconds,true);
    if(KnockbackCM>0.f&&!GetOwner()->ActorHasTag(TEXT("KnockbackImmune")))
    {
        ++ExplicitKnockbackSerial;
        FVector Dir = PushDirection.GetSafeNormal2D();
        if(Dir.IsNearlyZero())
            Dir = IsValid(Attacker)?(GetOwner()->GetActorLocation()-Attacker->GetActorLocation()).GetSafeNormal2D():-GetOwner()->GetActorForwardVector().GetSafeNormal2D();
        if(!Dir.IsNearlyZero())
        {
            MeleePushDirection = Dir;
            MeleePushDistance = KnockbackCM;
            MeleePushAge = 0.f;
            MeleePushDuration = ComputeKnockbackDuration(KnockbackCM);
            MulticastKnockbackFeedback(Dir, KnockbackCM, false);
        }
    }
    UE_LOG(LogTemp,Display,TEXT("QUICK_COMBAT_STUN target=%s seconds=%.2f knockback_cm=%.1f"),
        *GetOwner()->GetName(),Seconds,KnockbackCM);
}

void UMonsterCombatComponent::MulticastKnockbackFeedback_Implementation(FVector_NetQuantizeNormal PushDir,float DistanceCM,bool bWallSlam)
{
    if (bReactionLocked) return;
    // Server invocation precedes cosmetic filtering. Remote peers get the durable motion clock.
    auto* Bearer=Cast<ALoadbearerLord>(GetOwner());
    auto* Nun=Cast<ADrownedNunLord>(GetOwner());
    // Keep the lord's full-body 1.4 s stagger for the same strong pushes that stop AI.
    // Small fallback nudges still slide and lean, without restarting the whole cast.
    if(Nun&&Nun->HasAuthority()&&DistanceCM>=75.f)Nun->GroundedPush();
    if(Bearer && Bearer->HasAuthority() && DistanceCM>0.f) Bearer->GroundedPush();
    UWorld* World = GetWorld();
    if(!World || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
    if(IsDead() || IsKnockedDown()) return;
    const FVector Dir = FVector(PushDir).GetSafeNormal2D();
    if(Dir.IsNearlyZero()) return;

    // 1. Universal grounded recoil lean (works on every monster rig without new anim assets).
    if(!Bearer&&(!Nun||DistanceCM<75.f)) StartKnockbackLean(Dir, FMath::GetMappedRangeValueClamped(FVector2D(40.f, 340.f), FVector2D(0.40f, 1.15f), DistanceCM));

    // 2. Pooled ground-skidding boot dust for strong knockbacks & wall-slam dust/debris bursts (zero draw-call growth).
    if(auto* FX = World->GetSubsystem<UShieldImpactFXSubsystem>())
    {
        if(bWallSlam)
        {
            if(const auto* Pawn = Cast<ACharacter>(GetOwner()))
            {
                const float Rad = Pawn->GetCapsuleComponent() ? Pawn->GetCapsuleComponent()->GetScaledCapsuleRadius() : 34.f;
                const FVector WallPoint = Pawn->GetActorLocation() - Dir * Rad;
                FX->EmitWallSlamImpact(WallPoint, Dir, FMath::Clamp(DistanceCM / 140.f, 0.65f, 1.35f));
            }
        }
        else if(DistanceCM >= 120.f)
        {
            FX->EmitKnockbackWake(GetOwner(), Dir, DistanceCM, nullptr);
        }
    }
}

void UMonsterCombatComponent::StartKnockbackLean(const FVector& PushDir,float Strength)
{
    auto* Character = Cast<ACharacter>(GetOwner());
    auto* Mesh = Character ? Character->GetMesh() : nullptr;
    if(!Mesh || !Mesh->GetAttachParent() || Mesh->IsSimulatingPhysics() || IsDead() || IsKnockedDown() || FalconLeanAge >= 0.f)
        return;
    if(KnockbackLeanAge >= 0.f)
    {
        Mesh->SetRelativeRotation(KnockbackLeanBase);
        KnockbackLeanAge = -1.f;
    }
    const FVector WorldAxis = FVector::CrossProduct(FVector::UpVector, PushDir.GetSafeNormal2D()).GetSafeNormal();
    if(WorldAxis.IsNearlyZero()) return;
    KnockbackLeanAxis = Mesh->GetAttachParent()->GetComponentTransform().InverseTransformVectorNoScale(WorldAxis).GetSafeNormal();
    if(KnockbackLeanAxis.IsNearlyZero()) return;
    KnockbackLeanBase = KnockbackLeanLast = Mesh->GetRelativeRotation().Quaternion();
    KnockbackLeanDegrees = FMath::Clamp(10.5f * Strength, 4.5f, 13.5f);
    KnockbackLeanDuration = FMath::Clamp(0.24f + 0.08f * Strength, 0.24f, 0.36f);
    KnockbackLeanAge = 0.f;
}

void UMonsterCombatComponent::TickKnockbackLean(float Delta)
{
    auto* Character = Cast<ACharacter>(GetOwner());
    auto* Mesh = Character ? Character->GetMesh() : nullptr;
    KnockbackLeanAge += FMath::Max(0.f, Delta);
    if(!Mesh || !Mesh->GetAttachParent() || Mesh->IsSimulatingPhysics())
    {
        KnockbackLeanAge = -1.f;
        return;
    }
    const FQuat Current = Mesh->GetRelativeRotation().Quaternion();
    if(!Current.Equals(KnockbackLeanLast, 0.00001f)) KnockbackLeanBase = Current;
    if(KnockbackLeanAge >= KnockbackLeanDuration || IsDead() || IsKnockedDown() || FalconLeanAge >= 0.f)
    {
        Mesh->SetRelativeRotation(KnockbackLeanBase);
        KnockbackLeanAge = -1.f;
        return;
    }
    // Crisp 38 ms inertial pitch-back followed by smooth damped spring upright recovery.
    const float Rise = FMath::SmoothStep(0.f, 0.038f, KnockbackLeanAge);
    const float Recover = 1.f - FMath::SmoothStep(0.065f, KnockbackLeanDuration, KnockbackLeanAge);
    const float Weight = Rise * Recover;
    KnockbackLeanLast = FQuat(KnockbackLeanAxis, FMath::DegreesToRadians(-KnockbackLeanDegrees * Weight)) * KnockbackLeanBase;
    Mesh->SetRelativeRotation(KnockbackLeanLast);
}

bool UMonsterCombatComponent::AdvanceKnockbackPush(FVector& InOutDir,float& InOutDistance,float& InOutAge,float Duration,float Delta,bool bAllowWallSlam)
{
    if(InOutDistance <= 0.f || Delta <= 0.f) return false;
    auto* Pawn = Cast<ACharacter>(GetOwner());
    auto* Move = Pawn ? Pawn->GetCharacterMovement() : nullptr;
    if(!Move || !Move->UpdatedComponent || InOutDir.IsNearlyZero())
    {
        InOutDistance = 0.f;
        return false;
    }

    const float SafeDur = FMath::Max(0.14f, Duration);
    const float Before = FMath::Clamp(InOutAge / SafeDur, 0.f, 1.f);
    InOutAge = FMath::Min(SafeDur, InOutAge + Delta);
    const float After = FMath::Clamp(InOutAge / SafeDur, 0.f, 1.f);
    const float Travel = InOutDistance * (CubicRem(Before) - CubicRem(After));
    const float RemainingAfter = InOutDistance * CubicRem(After);

    // Prevent AI pathing velocity from fighting the knockback while grounded.
    if(Move->IsMovingOnGround())
    {
        Move->Velocity.X = 0.;
        Move->Velocity.Y = 0.;
    }
    Pawn->ConsumeMovementInputVector();

    auto ProjectFloorDelta = [Move](const FVector& Flat) -> FVector
    {
        if(!Move->IsMovingOnGround() || !Move->CurrentFloor.IsWalkableFloor()) return Flat;
        const FVector N = Move->CurrentFloor.HitResult.ImpactNormal;
        if(N.Z <= 0.05f || N.Z >= 0.9999f) return Flat;
        const FVector Ramp(Flat.X, Flat.Y, -(Flat.X * N.X + Flat.Y * N.Y) / N.Z);
        return Ramp.GetSafeNormal() * Flat.Size2D();
    };

    float Pending = Travel;
    bool bKeepGoing = true;
    while(Pending > UE_SMALL_NUMBER && bKeepGoing)
    {
        const float Step = FMath::Min(Pending, 28.f);
        Pending -= Step;

        const FVector FlatDelta = InOutDir * Step;
        const FVector MoveDelta = ProjectFloorDelta(FlatDelta);

        const float Fraction = MonsterObstacleCollision::LimitPush(Pawn, MoveDelta);
        FHitResult Hit;
        Move->SafeMoveUpdatedComponent(MoveDelta * Fraction, Pawn->GetActorQuat(), true, Hit);

        if(Hit.bBlockingHit)
        {
            // 1. Climbable stair/curb riser: step cleanly up instead of stopping dead!
            bool bHandled = false;
            if(Move->IsMovingOnGround() && Hit.ImpactNormal.Z < 0.70f && Hit.ImpactNormal.Z > -0.15f)
            {
                FStepDownResult StepDown;
                if(Move->StepUp(Move->GetGravityDirection(), MoveDelta * (1.f - Hit.Time), Hit, &StepDown))
                {
                    bHandled = true;
                }
            }
            if(!bHandled)
            {
                const FVector WallN2D = FVector(Hit.ImpactNormal.X, Hit.ImpactNormal.Y, 0.f).GetSafeNormal();
                const float WallDot = WallN2D.IsNearlyZero() ? 1.f : FVector::DotProduct(InOutDir, -WallN2D);
                if(WallDot < 0.72f && !WallN2D.IsNearlyZero())
                {
                    // 2. Glancing wall/pillar contact (< 44 deg): deflect & slide cleanly along wall tangent!
                    const FVector SlideDir = (InOutDir - WallN2D * FVector::DotProduct(InOutDir, WallN2D)).GetSafeNormal2D();
                    if(!SlideDir.IsNearlyZero())
                    {
                        InOutDir = SlideDir;
                        InOutDistance *= 0.78f;
                        const float RemSlice = Step * (1.f - Hit.Time) * 0.78f;
                        if(RemSlice > 0.5f)
                        {
                            const FVector SlideDelta = ProjectFloorDelta(SlideDir * RemSlice);
                            const float SlideFrac = MonsterObstacleCollision::LimitPush(Pawn, SlideDelta);
                            FHitResult SlideHit;
                            Move->SafeMoveUpdatedComponent(SlideDelta * SlideFrac, Pawn->GetActorQuat(), true, SlideHit);
                            if(SlideHit.bBlockingHit || SlideFrac < 0.98f) bKeepGoing = false;
                        }
                    }
                    else
                    {
                        bKeepGoing = false;
                    }
                }
                else
                {
                    // 3. Hard frontal wall slam: halt cleanly with zero clipping + grounded wall-slam FX!
                    if(bAllowWallSlam && RemainingAfter >= 42.f && !WallN2D.IsNearlyZero())
                    {
                        float SlamVisual = FMath::Clamp(RemainingAfter, 60.f, 240.f);
                        // Shield Charge (碎甲重震): pinning a plowed target into a solid wall triggers shock damage & extra stun!
                        if(Pawn->HasAuthority() && ShieldChargeWallBonusDamage > 0.f && GetWorld()
                            && GetWorld()->GetTimeSeconds() <= ShieldChargeWallExpiresAt && !IsDead())
                        {
                            APawn* Attacker = ShieldChargeWallAttacker.Get();
                            const float BonusDmg = ShieldChargeWallBonusDamage;
                            const float ExtraStun = ShieldChargeWallBonusStun;
                            ShieldChargeWallBonusDamage = 0.f;
                            ShieldChargeWallBonusStun = 0.f;
                            ShieldChargeWallExpiresAt = 0.;
                            ShieldChargeWallAttacker.Reset();
                            if(Attacker && IsValid(Attacker))
                            {
                                const float Applied = UGameplayStatics::ApplyDamage(
                                    Pawn, BonusDmg, Attacker->GetController(), Attacker, UCombatDirectDamage::StaticClass());
                                if(auto* FPSAttacker = Cast<AFPSGAMECharacter>(Attacker); FPSAttacker && Applied > 0.f)
                                {
                                    FWeaponDamageResult WallRes;
                                    WallRes.Applied.BasePhysical = Applied;
                                    WallRes.bResolved = true;
                                    WallRes.bKilled = IsDead();
                                    FPSAttacker->NotifyConfirmedWeaponHit(Pawn, Applied, &WallRes, false);
                                }
                                if(!IsDead() && ExtraStun > 0.f)
                                {
                                    if(auto* Status = UCombatStatusFormula::GetOrAdd(Pawn))
                                        Status->AddStunWithExtension(0.f, ExtraStun);
                                }
                                SlamVisual = 260.f;
                            }
                        }
                        MulticastKnockbackFeedback(WallN2D, SlamVisual, true);
                    }
                    bKeepGoing = false;
                }
            }
        }
        else if(Fraction < 0.99f)
        {
            bKeepGoing = false;
        }

        // 4. Descending slope floor conformance & true cliff/ledge gravity handoff (no mid-air hovering!).
        if(Move->IsMovingOnGround())
        {
            FFindFloorResult Floor;
            Move->FindFloor(Move->UpdatedComponent->GetComponentLocation(), Floor, false);
            if(Floor.IsWalkableFloor() && Floor.GetDistanceToFloor() <= Move->MaxStepHeight + 14.f)
            {
                if(Floor.GetDistanceToFloor() > 2.5f)
                {
                    FHitResult DownHit;
                    Move->SafeMoveUpdatedComponent(FVector(0.f, 0.f, -(Floor.GetDistanceToFloor() - 2.f)), Pawn->GetActorQuat(), true, DownHit);
                }
                Move->CurrentFloor = Floor;
                Move->bForceNextFloorCheck = true;
            }
            else if(!Floor.IsWalkableFloor() || Floor.GetDistanceToFloor() > Move->MaxStepHeight + 18.f)
            {
                // Pushed off a real ledge or cliff: transition to native falling with conserved horizontal momentum!
                const float CurSpeed = 3.f * InOutDistance * FMath::Square(1.f - After) / SafeDur;
                Move->SetMovementMode(MOVE_Falling);
                Move->Velocity = InOutDir * FMath::Clamp(CurSpeed * 0.78f, 180.f, 660.f) + FVector(0.f, 0.f, -55.f);
                InOutDistance = 0.f;
                Pawn->ForceNetUpdate();
                return false;
            }
        }
    }

    Pawn->ForceNetUpdate();
    if(!bKeepGoing || InOutAge >= SafeDur)
    {
        InOutDistance = 0.f;
        return false;
    }
    return true;
}

void UMonsterCombatComponent::TickMeleePush(float Delta)
{
    if(MeleePushDistance<=0.f)return;
    AdvanceKnockbackPush(MeleePushDirection, MeleePushDistance, MeleePushAge, MeleePushDuration, Delta, MeleePushDistance >= 90.f);
}

bool UMonsterCombatComponent::MoveMeleePush(float Distance)
{
    auto* Pawn=Cast<ACharacter>(GetOwner());auto* Move=Pawn?Pawn->GetCharacterMovement():nullptr;
    if(!Move||!Move->UpdatedComponent)return false;
    const FVector FlatDelta=MeleePushDirection*Distance;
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
    FHitResult Hit;Move->SafeMoveUpdatedComponent(Delta*Fraction,Pawn->GetActorQuat(),true,Hit);
    Move->bForceNextFloorCheck=true;return Fraction>=1.f && !Hit.bBlockingHit;
}

bool UMonsterCombatComponent::ReceiveForcedLaunch(APawn* Attacker,FVector LaunchVelocity,float ControlSeconds)
{
    auto* Pawn=Cast<ACharacter>(GetOwner());
    if(!Pawn||!Pawn->HasAuthority()||IsDead())return false;
    if(auto* Nun=Cast<ADrownedNunLord>(Pawn))return Nun->TryStartMonsterKnockdown(Attacker,LaunchVelocity,ControlSeconds);
    if(!CanReceiveLaunchOrKnockdown())return false;
    const float Hold=FMath::Max(ControlSeconds,StunSecondsRemaining());
    bool Launched=false;
    if(auto* HeQue=Cast<AHeQueMonster>(Pawn))Launched=HeQue->StartLaunch(Attacker,LaunchVelocity,Hold);
    else if(auto* M66=Cast<AM66IncineratorMonster>(Pawn))Launched=M66->StartLaunch(Attacker,LaunchVelocity,Hold);
    else if(auto* Crown=Cast<ARootCrownRigPreview>(Pawn))Launched=Crown->StartLaunch(Attacker,LaunchVelocity,Hold);
    else if(auto* F=Cast<AFleshHandMonster>(Pawn))Launched=F->Knockdown&&F->Knockdown->Launch(Attacker,LaunchVelocity,Hold,true);
    else if(auto* N=Cast<ANurseZombie>(Pawn))Launched=N->Knockdown&&N->Knockdown->Launch(Attacker,LaunchVelocity,Hold,true);
    else if(auto* Contract=Cast<IMonsterAIContract>(Pawn))Launched=Contract->TryStartMonsterKnockdown(Attacker,LaunchVelocity,Hold);
    ParryPushDistance=MeleePushDistance=0.f;
    ++ExplicitKnockbackSerial;
    if(Launched)
    {
        ClearHumanoidStun();
        ToughnessReactionUntil=0.;
        ReactionTime=ReactionDuration=0.f;bParryReaction=false;
        // Physical control does not erase a previously applied explicit stun.
        return true;
    }
    auto* Move=Pawn->GetCharacterMovement();
    if(!Move)return false;
    if(auto* AI=Cast<AMonsterAIController>(Pawn->GetController())){AI->StopMovement();AI->RememberDamage(Attacker);}
    const float Remaining=IsControlled()?FMath::Max(0.f,ReactionDuration-ReactionTime):0.f;
    const float Duration=FMath::Max(Hold,Remaining);
    if(auto* Unknown=Cast<AUnknownHumanoid>(Pawn))Unknown->Interrupt(Duration);
    else if(auto* M14=Cast<ASpiralPillarM14>(Pawn))M14->InterruptAttack(Duration);
    else if(auto* M09=Cast<AHangingBellM09>(Pawn))M09->InterruptAttack(Duration);
    else if(auto* M10=Cast<AM10Mawcrawler>(Pawn))M10->InterruptAttack(Duration);
    else if(auto* S=Cast<AHundredEyedSlagMonster>(Pawn))S->InterruptAttack(Duration);
    else if(auto* F=Cast<AFleshHandMonster>(Pawn))F->InterruptAttack(Duration);
    else if(auto* W=Cast<AWolfMonster>(Pawn))W->InterruptAttack(Duration);
    else if(auto* M=Cast<APoisonMaggotMonster>(Pawn))M->InterruptAttack(Duration);
    else if(auto* N=Cast<ANurseZombie>(Pawn))N->InterruptAttack(Duration);
    else if(auto* H=Cast<AHandBrainMonster>(Pawn))H->InterruptAttack(Duration);
    else if(auto* Contract=Cast<IMonsterAIContract>(Pawn))Contract->InterruptMonsterAttack(Duration);
    // Suspended monsters have no gravity: bound their impulse in time instead
    // of changing their ceiling locomotion or leaving them drifting forever.
    if(Move->GravityScale<=SMALL_NUMBER)
    {
        if(SuspendedLaunchRemaining<=0.f)SuspendedMovementMode=Move->MovementMode;
        SuspendedLaunchRemaining=ControlSeconds;
    }
    Move->StopMovementImmediately();Move->ClearAccumulatedForces();
    Move->SetMovementMode(MOVE_Falling);Pawn->LaunchCharacter(LaunchVelocity,true,true);
    return true;
}

void UMonsterCombatComponent::TickForcedLaunch(float Delta)
{
    if(SuspendedLaunchRemaining<=0.f)return;
    SuspendedLaunchRemaining=FMath::Max(0.f,SuspendedLaunchRemaining-Delta);
    if(SuspendedLaunchRemaining>0.f)return;
    if(auto* Pawn=Cast<ACharacter>(GetOwner()))
        if(auto* Move=Pawn->GetCharacterMovement())
        {
            Move->StopMovementImmediately();Move->ClearAccumulatedForces();
            Move->SetMovementMode(static_cast<EMovementMode>(SuspendedMovementMode));
        }
}

bool UMonsterCombatComponent::ReceiveForcedLaunchEx(APawn* Attacker,FVector LaunchVelocity,float ControlSeconds,bool bAllowNormalRank)
{
    TGuardValue<bool> Scope(bBypassNormalKnockdownGate, bBypassNormalKnockdownGate || bAllowNormalRank);
    return ReceiveForcedLaunch(Attacker, LaunchVelocity, ControlSeconds);
}

bool UMonsterCombatComponent::ReceiveKnockdownEx(APawn* Attacker,FVector LaunchVelocity,float DownSeconds,bool bAllowNormalRank)
{
    TGuardValue<bool> Scope(bBypassNormalKnockdownGate, bBypassNormalKnockdownGate || bAllowNormalRank);
    return ReceiveKnockdown(Attacker, LaunchVelocity, DownSeconds);
}

bool UMonsterCombatComponent::IsShieldChargeImmovable() const
{
    const AActor* OwnerActor = GetOwner();
    if (!IsValid(OwnerActor)) return true;
    if (IsDead()) return false;
    FMonsterCoreStats Stats;
    if (MonsterCoreStats::Get(OwnerActor, Stats)
        && (Stats.Rank == EMonsterRank::Boss || Stats.Rank == EMonsterRank::Lord))
    {
        return true;
    }
    if (OwnerActor->ActorHasTag(TEXT("Boss"))
        || OwnerActor->ActorHasTag(TEXT("KnockbackImmune"))
        || OwnerActor->ActorHasTag(TEXT("ControlImmune"))
        || OwnerActor->ActorHasTag(TEXT("SpiralPillarM14"))
        || OwnerActor->ActorHasTag(TEXT("HangingBellM09"))
        || OwnerActor->ActorHasTag(TEXT("VortexCofferM25")))
    {
        return true;
    }
    if (Cast<ASpiralPillarM14>(OwnerActor) || Cast<AHangingBellM09>(OwnerActor) || Cast<AVortexCofferM25>(OwnerActor))
    {
        return true;
    }
    if (const auto* Status = OwnerActor->FindComponentByClass<UCombatStatusFormula>(); Status && Status->IsImmune())
    {
        return true;
    }
    const auto* Pawn = Cast<ACharacter>(OwnerActor);
    const auto* Move = Pawn ? Pawn->GetCharacterMovement() : nullptr;
    if (!Move || !Move->UpdatedComponent || Move->GravityScale <= SMALL_NUMBER || Move->MovementMode == MOVE_None)
    {
        return true;
    }
    return false;
}

bool UMonsterCombatComponent::CanBeShieldChargeCarried()
{
    const AActor* OwnerActor = GetOwner();
    if (!IsValid(OwnerActor) || IsDead() || IsKnockedDown() || IsShieldChargeImmovable())
        return false;
    if (OwnerActor->HasAuthority())
        AdvanceToughnessBar();
    if (const auto* Miner = Cast<AMinerZombie>(OwnerActor); Miner && Miner->IsEmerging())
        return false;
    FMonsterCoreStats Stats;
    const bool bHasStats = MonsterCoreStats::Get(OwnerActor, Stats);
    const bool bOrdinary = !bHasStats || Stats.Rank == EMonsterRank::Normal || Stats.Rank == EMonsterRank::Minor;
    return bOrdinary || IsToughnessBroken();
}

bool UMonsterCombatComponent::StepShieldChargeCarry(APawn* Attacker,const FVector& DesiredSlotWorld,const FVector& ChargeDir2D,const TArray<AActor*>& IgnoreActors,float Delta,bool& OutSlammedWall)
{
    OutSlammedWall = false;
    auto* Pawn = Cast<ACharacter>(GetOwner());
    auto* Move = Pawn ? Pawn->GetCharacterMovement() : nullptr;
    if (!Pawn || !Pawn->HasAuthority() || !Move || !Move->UpdatedComponent || IsDead() || IsKnockedDown() || IsShieldChargeImmovable())
        return false;

    const FVector SafeDir = ChargeDir2D.GetSafeNormal2D(SMALL_NUMBER, Pawn->GetActorForwardVector().GetSafeNormal2D());
    ParryPushDistance = 0.f;
    MeleePushDistance = 0.f;
    FormationPullDistance = 0.f;
    if (ShieldChargeWallBonusDamage > 0.f && GetWorld())
    {
        ShieldChargeWallExpiresAt = FMath::Max(ShieldChargeWallExpiresAt, GetWorld()->GetTimeSeconds() + 0.65);
    }

    if (Move->IsMovingOnGround())
    {
        Move->Velocity.X = 0.;
        Move->Velocity.Y = 0.;
    }
    Pawn->ConsumeMovementInputVector();
    if (auto* AI = Cast<AMonsterAIController>(Pawn->GetController()))
    {
        AI->StopMovement();
        if (IsValid(Attacker)) AI->RememberDamage(Attacker);
    }

    // Maintain continuous stagger across the carry without spamming hit-reaction restarts every frame.
    const float RemainingReaction = IsControlled() ? FMath::Max(0.f, ReactionDuration - ReactionTime) : 0.f;
    if (!IsControlled() || RemainingReaction < 0.22f)
    {
        ReceiveDirectedStun(Attacker, 0.45f, SafeDir, 0.f);
        // Sub-120 cm feedback skips wake dust while replicating universal body-lean stagger to remote clients.
        MulticastKnockbackFeedback(SafeDir, 90.f, false);
    }

    // Temporarily ignore attacker & sibling carried pawns during terrain sweep so the fan glides smoothly without self-blocking.
    UCapsuleComponent* Capsule = Pawn->GetCapsuleComponent();
    TArray<AActor*, TInlineAllocator<8>> AddedIgnores;
    auto PushIgnore = [&](AActor* Other)
    {
        if (Capsule && IsValid(Other) && Other != Pawn && !Capsule->MoveIgnoreActors.Contains(Other))
        {
            Capsule->IgnoreActorWhenMoving(Other, true);
            AddedIgnores.Add(Other);
        }
    };
    PushIgnore(Attacker);
    for (AActor* Ign : IgnoreActors) PushIgnore(Ign);

    auto CleanupIgnores = [&]()
    {
        if (Capsule)
        {
            for (AActor* Ign : AddedIgnores)
            {
                if (IsValid(Ign)) Capsule->IgnoreActorWhenMoving(Ign, false);
            }
        }
    };

    const FVector CurLoc = Pawn->GetActorLocation();
    const FVector ToSlot2D(DesiredSlotWorld.X - CurLoc.X, DesiredSlotWorld.Y - CurLoc.Y, 0.f);
    const float DistToSlot = ToSlot2D.Size2D();
    const float MaxStepThisFrame = FMath::Max(45.f, FMath::Max(Delta, 0.016f) * 2600.f);
    float Pending = FMath::Min(DistToSlot, MaxStepThisFrame);
    FVector StepDir = DistToSlot > 1.f ? (ToSlot2D / DistToSlot) : SafeDir;

    auto ProjectFloorDelta = [Move](const FVector& Flat) -> FVector
    {
        if (!Move->IsMovingOnGround() || !Move->CurrentFloor.IsWalkableFloor()) return Flat;
        const FVector N = Move->CurrentFloor.HitResult.ImpactNormal;
        if (N.Z <= 0.05f || N.Z >= 0.9999f) return Flat;
        const FVector Ramp(Flat.X, Flat.Y, -(Flat.X * N.X + Flat.Y * N.Y) / N.Z);
        return Ramp.GetSafeNormal() * Flat.Size2D();
    };

    bool bHitHardWall = false;
    FVector HardWallNormal = -SafeDir;
    while (Pending > UE_SMALL_NUMBER)
    {
        const float Slice = FMath::Min(Pending, 28.f);
        Pending -= Slice;
        const FVector MoveDelta = ProjectFloorDelta(StepDir * Slice);
        const float Fraction = MonsterObstacleCollision::LimitPush(Pawn, MoveDelta);
        FHitResult Hit;
        Move->SafeMoveUpdatedComponent(MoveDelta * Fraction, Pawn->GetActorQuat(), true, Hit);

        if (Hit.bBlockingHit)
        {
            bool bSteppedUp = false;
            if (Move->IsMovingOnGround() && Hit.ImpactNormal.Z < 0.70f && Hit.ImpactNormal.Z > -0.15f)
            {
                FStepDownResult StepDown;
                if (Move->StepUp(Move->GetGravityDirection(), MoveDelta * (1.f - Hit.Time), Hit, &StepDown))
                {
                    bSteppedUp = true;
                }
            }
            if (!bSteppedUp)
            {
                const FVector WallN2D(Hit.ImpactNormal.X, Hit.ImpactNormal.Y, 0.f);
                const FVector NormWall = WallN2D.GetSafeNormal();
                const float WallDot = NormWall.IsNearlyZero() ? 1.f : FVector::DotProduct(StepDir, -NormWall);
                if (WallDot < 0.72f && !NormWall.IsNearlyZero())
                {
                    // Glancing pillar/wall contact: slide cleanly along wall tangent.
                    const FVector SlideDir = (StepDir - NormWall * FVector::DotProduct(StepDir, NormWall)).GetSafeNormal2D();
                    if (!SlideDir.IsNearlyZero())
                    {
                        StepDir = SlideDir;
                        const float RemSlice = Slice * (1.f - Hit.Time) * 0.80f;
                        if (RemSlice > 0.5f)
                        {
                            const FVector SlideDelta = ProjectFloorDelta(SlideDir * RemSlice);
                            const float SlideFrac = MonsterObstacleCollision::LimitPush(Pawn, SlideDelta);
                            FHitResult SlideHit;
                            Move->SafeMoveUpdatedComponent(SlideDelta * SlideFrac, Pawn->GetActorQuat(), true, SlideHit);
                            if (SlideHit.bBlockingHit || SlideFrac < 0.98f) break;
                        }
                    }
                    else
                    {
                        bHitHardWall = true;
                        HardWallNormal = NormWall;
                        break;
                    }
                }
                else
                {
                    bHitHardWall = true;
                    if (!NormWall.IsNearlyZero()) HardWallNormal = NormWall;
                    break;
                }
            }
        }
        else if (Fraction < 0.98f)
        {
            bHitHardWall = true;
            break;
        }

        if (Move->IsMovingOnGround())
        {
            FFindFloorResult Floor;
            Move->FindFloor(Move->UpdatedComponent->GetComponentLocation(), Floor, false);
            if (Floor.IsWalkableFloor() && Floor.GetDistanceToFloor() <= Move->MaxStepHeight + 16.f)
            {
                if (Floor.GetDistanceToFloor() > 2.5f)
                {
                    FHitResult DownHit;
                    Move->SafeMoveUpdatedComponent(FVector(0.f, 0.f, -(Floor.GetDistanceToFloor() - 2.f)), Pawn->GetActorQuat(), true, DownHit);
                }
                Move->CurrentFloor = Floor;
                Move->bForceNextFloorCheck = true;
            }
            else if (!Floor.IsWalkableFloor() || Floor.GetDistanceToFloor() > Move->MaxStepHeight + 20.f)
            {
                Move->SetMovementMode(MOVE_Falling);
                Move->Velocity = SafeDir * 320.f + FVector(0.f, 0.f, -55.f);
                break;
            }
        }
    }

    CleanupIgnores();
    Pawn->ForceNetUpdate();

    const FVector EndLoc = Pawn->GetActorLocation();
    const float LagFromSlot = FVector::Dist2D(EndLoc, DesiredSlotWorld);
    const FVector AttackerLoc = IsValid(Attacker) ? Attacker->GetActorLocation() : EndLoc;
    const float DistFromAttacker = IsValid(Attacker) ? FVector::Dist2D(EndLoc, AttackerLoc) : 0.f;
    const float AlongFromAttacker = IsValid(Attacker)
        ? FVector::DotProduct(FVector(EndLoc.X - AttackerLoc.X, EndLoc.Y - AttackerLoc.Y, 0.f), SafeDir)
        : 0.f;
    // Keep monsters pinned directly in front of the shield against a head-on wall/Boss until player arrest arrives;
    // detach immediately when genuinely snagged behind the player on a side pillar/doorframe or pulled too far away.
    if ((bHitHardWall && (LagFromSlot > 175.f || AlongFromAttacker < -20.f)) || DistFromAttacker > 265.f)
    {
        OutSlammedWall = bHitHardWall;
        if (bHitHardWall)
        {
            MulticastKnockbackFeedback(HardWallNormal, 220.f, true);
        }
        return false;
    }
    return true;
}

bool UMonsterCombatComponent::FinishShieldChargeCarryKnockdown(APawn* Attacker,const FVector& ChargeDir2D,float DownSeconds,bool bArrestSlam,bool bCancelled)
{
    if (bReactionLocked) return false;
    auto* Pawn = Cast<ACharacter>(GetOwner());
    if (!Pawn || !Pawn->HasAuthority() || IsDead()) return false;

    const FVector SafeDir = ChargeDir2D.GetSafeNormal2D(SMALL_NUMBER, Pawn->GetActorForwardVector().GetSafeNormal2D());
    ParryPushDistance = 0.f;
    MeleePushDistance = 0.f;
    FormationPullDistance = 0.f;

    if (bCancelled)
    {
        ShieldChargeWallBonusDamage = 0.f;
        ShieldChargeWallBonusStun = 0.f;
        ShieldChargeWallExpiresAt = 0.;
        ShieldChargeWallAttacker.Reset();
        if (!IsControlled() || (ReactionDuration - ReactionTime) < 0.30f)
            ReceiveDirectedStun(Attacker, 0.35f, SafeDir, 0.f);
        return true;
    }

    // If slammed into a solid wall or Boss/immovable arrest and 碎甲重震 armed wall-slam bonus, detonate it cleanly now!
    if (bArrestSlam && ShieldChargeWallBonusDamage > 0.f && GetWorld()
        && GetWorld()->GetTimeSeconds() <= ShieldChargeWallExpiresAt && !IsDead())
    {
        APawn* WallAttacker = ShieldChargeWallAttacker.Get() ? ShieldChargeWallAttacker.Get() : Attacker;
        const float BonusDmg = ShieldChargeWallBonusDamage;
        const float ExtraStun = ShieldChargeWallBonusStun;
        ShieldChargeWallBonusDamage = 0.f;
        ShieldChargeWallBonusStun = 0.f;
        ShieldChargeWallExpiresAt = 0.;
        ShieldChargeWallAttacker.Reset();
        if (WallAttacker && IsValid(WallAttacker))
        {
            const float Applied = UGameplayStatics::ApplyDamage(
                Pawn, BonusDmg, WallAttacker->GetController(), WallAttacker, UCombatDirectDamage::StaticClass());
            if (auto* FPSAttacker = Cast<AFPSGAMECharacter>(WallAttacker); FPSAttacker && Applied > 0.f)
            {
                FWeaponDamageResult WallRes;
                WallRes.Applied.BasePhysical = Applied;
                WallRes.bResolved = true;
                WallRes.bKilled = IsDead();
                FPSAttacker->NotifyConfirmedWeaponHit(Pawn, Applied, &WallRes, false);
            }
            if (!IsDead() && ExtraStun > 0.f)
            {
                DownSeconds += ExtraStun;
                if (auto* Status = UCombatStatusFormula::GetOrAdd(Pawn))
                    Status->AddStunWithExtension(0.f, ExtraStun);
            }
            MulticastKnockbackFeedback(-SafeDir, 240.f, true);
        }
    }
    if (IsDead()) return true;

    const float ClampedDown = FMath::Clamp(DownSeconds, 0.6f, 4.0f);
    const FVector LaunchVel = bArrestSlam
        ? (-SafeDir * 60.f + FVector(0.f, 0.f, 260.f))
        : (SafeDir * 220.f + FVector(0.f, 0.f, 240.f));

    if (ReceiveKnockdownEx(Attacker, LaunchVel, ClampedDown, /*bAllowNormalRank=*/true))
        return true;
    if (ReceiveForcedLaunchEx(Attacker, LaunchVel, ClampedDown, /*bAllowNormalRank=*/true))
    {
        // Species without dedicated knockdown components (e.g. Wolf/Maggot/Animal) still retain the full hard-control duration.
        if (!IsKnockedDown() && StunSecondsRemaining() < ClampedDown)
        {
            RegisterExplicitStun(ClampedDown);
            InterruptOwnerAttack(ClampedDown, true);
        }
        return true;
    }
    ReceiveDirectedStun(Attacker, ClampedDown, SafeDir, bArrestSlam ? 0.f : 90.f);
    return true;
}

void UMonsterCombatComponent::FlushPendingUnifiedKnockback()
{
    if (!PendingUnifiedKnockback.bPending) return;
    const FPendingMonsterUnifiedKnockback Req = PendingUnifiedKnockback;
    PendingUnifiedKnockback.bPending = false;

    AActor* OwnerActor = GetOwner();
    UWorld* World = GetWorld();
    if (!IsValid(OwnerActor) || !OwnerActor->HasAuthority() || !World || IsDead() || bReactionLocked) return;
    static const IConsoleVariable* CVarUnified = IConsoleManager::Get().FindConsoleVariable(TEXT("fps.Combat.UnifiedFallbackKnockback"));
    if (CVarUnified && CVarUnified->GetInt() <= 0) return;

    // ── STRICT SKIP RULE: attack already applied its own knockback, knockdown, stun-push, parry-push, launch, or pull! ──
    if (ExplicitKnockbackSerial != Req.PreExplicitSerial) return;
    if (const auto* Lord=Cast<ALoadbearerLord>(OwnerActor); Lord && Lord->BracedAgainstLightPush()) return;
    if (IsKnockedDown() || CombatControl::IsImmune(OwnerActor) || OwnerActor->ActorHasTag(TEXT("KnockbackImmune"))) return;
    if (MeleePushDistance > 0.f || ParryPushDistance > 0.f || FormationPullDistance > 0.f || SuspendedLaunchRemaining > 0.f) return;

    const double Now = World->GetTimeSeconds();
    if (Now - LastUnifiedMonsterKnockbackAt < 0.16) return;

    FMonsterCoreStats Stats;
    float RankScale = 1.0f;
    if (MonsterCoreStats::Get(OwnerActor, Stats))
    {
        if (Stats.Rank == EMonsterRank::Boss) return; // Colossal bosses never drift on generic fallback hits
        if (Stats.Rank == EMonsterRank::Lord)  RankScale = 0.30f;
        else if (Stats.Rank == EMonsterRank::Elite) RankScale = 0.55f;
    }
    const float BaseDist = (Req.Form == EMonsterAttackForm::Blade) ? 34.f : 42.f;
    const float EffectiveDist = BaseDist * RankScale;
    if (EffectiveDist < 10.f) return;

    LastUnifiedMonsterKnockbackAt = Now;
    ++UnifiedFallbackKnockbackCount;
    // Stay strictly < 75 cm so fallback push gives tactile separation + body recoil lean without overriding poise/toughness gates!
    ReceiveDirectedKnockback(Req.Attacker.Get(), Req.Direction, EffectiveDist);
}

bool UMonsterCombatComponent::ReceiveKnockdown(APawn* Attacker,FVector LaunchVelocity,float DownSeconds)
{
    if(!GetOwner()->HasAuthority() || IsDead())return false;
    if(auto* Nun=Cast<ADrownedNunLord>(GetOwner()))
    {
        const bool bNunKnocked=Nun->TryStartMonsterKnockdown(Attacker,LaunchVelocity,DownSeconds);
        if(bNunKnocked)++ExplicitKnockbackSerial;
        return bNunKnocked;
    }
    if(!CanReceiveLaunchOrKnockdown())return false;
    ++ExplicitKnockbackSerial;
    DownSeconds=FMath::Max(DownSeconds,StunSecondsRemaining());
    if(auto* M14=Cast<ASpiralPillarM14>(GetOwner())){M14->InterruptAttack(FMath::Max(.7f,DownSeconds));return true;}
    if(auto* M09=Cast<AHangingBellM09>(GetOwner())){M09->InterruptAttack(FMath::Max(.7f,DownSeconds));return true;}
    bool Launched=false;
    if(auto* HeQue=Cast<AHeQueMonster>(GetOwner()))Launched=HeQue->StartLaunch(Attacker,LaunchVelocity,DownSeconds);
    else if(auto* M66=Cast<AM66IncineratorMonster>(GetOwner()))Launched=M66->StartLaunch(Attacker,LaunchVelocity,DownSeconds);
    else if(auto* Crown=Cast<ARootCrownRigPreview>(GetOwner()))Launched=Crown->StartLaunch(Attacker,LaunchVelocity,DownSeconds);
    else if(auto* F=Cast<AFleshHandMonster>(GetOwner()))Launched=F->Knockdown&&F->Knockdown->Launch(Attacker,LaunchVelocity,DownSeconds);
    else if(auto* N=Cast<ANurseZombie>(GetOwner()))Launched=N->Knockdown&&N->Knockdown->Launch(Attacker,LaunchVelocity,DownSeconds);
    else if(auto* Contract=Cast<IMonsterAIContract>(GetOwner()))Launched=Contract->TryStartMonsterKnockdown(Attacker,LaunchVelocity,DownSeconds);
    if(!Launched)return false;
    ClearHumanoidStun();
    ParryPushDistance=MeleePushDistance=0.f;
    ReactionTime=ReactionDuration=0.f;ToughnessReactionUntil=0.;bParryReaction=false;
    bStunned=StunSecondsRemaining()>0.f;
    if(!UsesToughnessBar()){Toughness=0.f;PublishToughnessState();}
    return true;
}
