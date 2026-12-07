#include "ColdSteelPlayerState.h"
#include "../FPSGAMECharacter.h"
#include "../Weapons/Shield/OffhandShieldComponent.h"
#include "../Weapons/MeleeGuardComponent.h"
#include "../Movement/PlayerGuardBreakComponent.h"
#include "../Movement/HorseRiderComponent.h"
#include "../Movement/FPSCharacterMovementComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/BoundCongregateCaptureComponent.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Skills/LightningHasteSpeed.h"
#include "../Skills/MagicOcclusion.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Components/CapsuleComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"

uint32 AColdSteelPlayerState::RequestShieldCharge(const FString& ShieldId, const FVector& Origin, const FVector& Direction)
{
    if (HasAuthority() || !GetPawn() || ShieldId.IsEmpty()) return 0;
    if (!++ShieldChargeSequence) ++ShieldChargeSequence;
    ServerShieldChargeStart(ShieldChargeSequence, GetPawn(), ShieldId, Origin, Direction.GetSafeNormal2D());
    return ShieldChargeSequence;
}

void AColdSteelPlayerState::ReportShieldChargeHit(uint32 Sequence, AActor* Target, const FVector& ContactOrigin, const FVector& Direction)
{
    if (HasAuthority() || !Sequence || !GetPawn() || !IsValid(Target)) return;
    ServerShieldChargeHit(Sequence, GetPawn(), Target, ContactOrigin, Direction.GetSafeNormal2D());
}

void AColdSteelPlayerState::ReportShieldChargeWallArrest(uint32 Sequence, const FVector& ImpactOrigin)
{
    if (HasAuthority() || !Sequence || !GetPawn()) return;
    ServerShieldChargeWallArrest(Sequence, GetPawn(), ImpactOrigin);
}

void AColdSteelPlayerState::FinishShieldCharge(uint32 Sequence, uint8 EndMode)
{
    if (HasAuthority() || !Sequence) return;
    ServerShieldChargeFinish(Sequence, GetPawn(), EndMode);
}

bool AColdSteelPlayerState::IsShieldChargeDashOpen(const APawn* Pawn) const
{
    return HasAuthority() && ShieldChargeActiveSequence != 0 && !bShieldChargeArrested
        && ShieldChargePawn.Get() == Pawn
        && GetWorld() && GetWorld()->GetTimeSeconds() <= ShieldChargeDashUntil;
}

bool AColdSteelPlayerState::IsShieldChargeBracing(const APawn* Pawn) const
{
    return HasAuthority() && ShieldChargeActiveSequence != 0
        && ShieldChargePawn.Get() == Pawn
        && GetWorld() && GetWorld()->GetTimeSeconds() <= ShieldChargeDashUntil + 0.16;
}

float AColdSteelPlayerState::GetShieldChargeDamageReduction(const APawn* Pawn) const
{
    return IsShieldChargeBracing(Pawn) ? FMath::Clamp(ServerShieldChargeCast.FrontalDamageReduction, 0.f, 1.f) : 0.f;
}

float AColdSteelPlayerState::GetShieldChargeGuardHalfAngleDegrees(const APawn* Pawn) const
{
    return IsShieldChargeBracing(Pawn) ? FMath::Clamp(ServerShieldChargeCast.GuardHalfAngleDegrees, 70.f, 180.f) : 70.f;
}

bool AColdSteelPlayerState::IsShieldChargeSlowImmune(const APawn* Pawn) const
{
    return IsShieldChargeBracing(Pawn) && ServerShieldChargeCast.bSlowImmuneDuringCharge;
}

void AColdSteelPlayerState::HandleServerShieldChargeBlock(const AActor* Attacker)
{
    if (!HasAuthority() || !ShieldChargeActiveSequence || ServerShieldChargeCast.CounterShockMaxStacks <= 0) return;
    auto* Pawn = Cast<AFPSGAMECharacter>(ShieldChargePawn.Get());
    if (!Pawn || !ShieldChargeRewardModel || ShieldChargeCounterStacks >= ServerShieldChargeCast.CounterShockMaxStacks) return;
    ++ShieldChargeCounterStacks;
    UOffhandShieldComponent::ExecuteAuthoritativeShieldChargeCounterShock(
        Pawn, ShieldChargeRewardModel, Pawn->GetActorLocation(), ServerShieldChargeCast, false);
    bServerDirty = true;
}

FVector AColdSteelPlayerState::GetShieldChargeDirection(const APawn* Pawn) const
{
    return (ShieldChargePawn.Get() == Pawn && !ShieldChargeDirection.IsNearlyZero())
        ? ShieldChargeDirection
        : (Pawn ? Pawn->GetActorForwardVector().GetSafeNormal2D() : FVector::ForwardVector);
}

void AColdSteelPlayerState::SettleShieldCharge(bool bCancelled)
{
    if (!HasAuthority() || !ShieldChargeActiveSequence) return;
    if (auto* Pawn = Cast<AFPSGAMECharacter>(ShieldChargePawn.Get()))
    {
        // Core A (撼地终结): fire normal terminal brake shockwave if grounded; if airborne off a ledge, arm 2.5 s landing dive-slam.
        if (!bCancelled && ServerShieldChargeCast.bEarthshatterCore && !bShieldChargeEarthshatterFired && ShieldChargeRewardModel)
        {
            bShieldChargeEarthshatterFired = true;
            const auto* Move = Pawn->GetCharacterMovement();
            if (Move && Move->IsFalling())
            {
                if (ShieldChargeCarriedTargets.Num() > 0)
                {
                    ShieldChargeKills += UOffhandShieldComponent::ReleaseAuthoritativeShieldChargeCarry(
                        Pawn, ShieldChargeDirection, ShieldChargeCarriedTargets,
                        ServerShieldChargeCast.EarthshatterCarryKnockdownSeconds, false, false);
                }
                const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.;
                bShieldChargeAirEarthshatterPending = true;
                ShieldChargeAirEarthshatterUntil = Now + 2.5;
                ShieldChargeAirEarthshatterPawn = Pawn;
                ShieldChargeAirEarthshatterModel = ShieldChargeRewardModel;
                ShieldChargeAirEarthshatterCast = ServerShieldChargeCast;
                ShieldChargeAirEarthshatterCounterStacks = ShieldChargeCounterStacks;
            }
            else
            {
                int32 WaveKills = 0;
                const int32 WaveHits = UOffhandShieldComponent::ExecuteAuthoritativeShieldChargeEarthshatter(
                    Pawn, ShieldChargeRewardModel, Pawn->GetActorLocation(), ServerShieldChargeCast,
                    false, ShieldChargeCounterStacks, WaveKills, false, &ShieldChargeCarriedTargets);
                ShieldChargeHits += WaveHits;
                ShieldChargeKills += WaveKills;
                if (ShieldChargeCarriedTargets.Num() > 0)
                {
                    ShieldChargeKills += UOffhandShieldComponent::ReleaseAuthoritativeShieldChargeCarry(
                        Pawn, ShieldChargeDirection, ShieldChargeCarriedTargets,
                        ServerShieldChargeCast.EarthshatterCarryKnockdownSeconds, false, false);
                }
            }
        }
        else if (ShieldChargeCarriedTargets.Num() > 0)
        {
            ShieldChargeKills += UOffhandShieldComponent::ReleaseAuthoritativeShieldChargeCarry(
                Pawn, ShieldChargeDirection, ShieldChargeCarriedTargets,
                ServerShieldChargeCast.EarthshatterCarryKnockdownSeconds, false, bCancelled);
        }
        // Path 2 Col 0 (铁壁余势): grant post-charge steel ward & light-stagger poise on authority.
        if (!bCancelled && ServerShieldChargeCast.PostWardSeconds > 0.f && ServerShieldChargeCast.PostWardDamageReduction > 0.f)
        {
            if (auto* WardStatus = UCombatStatusFormula::GetOrAdd(Pawn))
                WardStatus->AddShieldChargeWard(ServerShieldChargeCast.PostWardDamageReduction, ServerShieldChargeCast.PostWardSeconds);
        }
    }
    else if (ShieldChargeCarriedTargets.Num() > 0)
    {
        UOffhandShieldComponent::ReleaseAuthoritativeShieldChargeCarry(
            nullptr, ShieldChargeDirection, ShieldChargeCarriedTargets, 0.35f, false, true);
    }
    if (ShieldChargeRewardModel)
    {
        ShieldChargeRewardModel->TrainShieldCharge(ShieldChargeHits, ShieldChargeKills);
        bServerDirty = true;
    }
    ShieldChargeActiveSequence = 0;
    ShieldChargePawn.Reset();
    ShieldChargeRewardModel = nullptr;
    ShieldChargeItemId.Reset();
    ShieldChargeUntil = 0.;
    ShieldChargeDashUntil = 0.;
    bShieldChargeArrested = false;
    bShieldChargeEarthshatterFired = false;
    bShieldChargeMomentumGranted = false;
    ShieldChargeHits = 0;
    ShieldChargeKills = 0;
    ShieldChargeCounterStacks = 0;
    ShieldChargeRefluxUsed = 0;
    ShieldChargeTargets.Reset();
    ShieldChargeCarriedTargets.Reset();
}

void AColdSteelPlayerState::TickShieldCharge(float DeltaSeconds)
{
    if (!HasAuthority()) return;
    const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.;
    if (bShieldChargeAirEarthshatterPending)
    {
        auto* AirPawn = Cast<AFPSGAMECharacter>(ShieldChargeAirEarthshatterPawn.Get());
        const auto* AirHealth = AirPawn ? AirPawn->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr;
        const auto* AirMove = AirPawn ? AirPawn->GetCharacterMovement() : nullptr;
        if (!AirPawn || AirPawn != GetPawn() || !ShieldChargeAirEarthshatterModel
            || (AirHealth && AirHealth->IsDead())
            || UBoundCongregateCaptureComponent::IsCaptured(AirPawn)
            || Now > ShieldChargeAirEarthshatterUntil)
        {
            bShieldChargeAirEarthshatterPending = false;
            ShieldChargeAirEarthshatterUntil = 0.;
            ShieldChargeAirEarthshatterPawn.Reset();
            ShieldChargeAirEarthshatterModel = nullptr;
        }
        else if (AirMove && AirMove->IsMovingOnGround())
        {
            bShieldChargeAirEarthshatterPending = false;
            ShieldChargeAirEarthshatterUntil = 0.;
            int32 WaveKills = 0;
            const int32 WaveHits = UOffhandShieldComponent::ExecuteAuthoritativeShieldChargeEarthshatter(
                AirPawn, ShieldChargeAirEarthshatterModel, AirPawn->GetActorLocation(),
                ShieldChargeAirEarthshatterCast, false, ShieldChargeAirEarthshatterCounterStacks, WaveKills, false);
            if (WaveHits > 0 || WaveKills > 0)
            {
                ShieldChargeAirEarthshatterModel->TrainShieldCharge(WaveHits, WaveKills);
                bServerDirty = true;
            }
            ShieldChargeAirEarthshatterPawn.Reset();
            ShieldChargeAirEarthshatterModel = nullptr;
        }
    }
    if (!ShieldChargeActiveSequence) return;
    auto* Pawn = Cast<AFPSGAMECharacter>(ShieldChargePawn.Get());
    const auto* Health = Pawn ? Pawn->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr;
    const auto* Status = Pawn ? Pawn->FindComponentByClass<UCombatStatusFormula>() : nullptr;
    const auto* Broken = Pawn ? Pawn->FindComponentByClass<UPlayerGuardBreakComponent>() : nullptr;
    const FColdSteelItem* ActiveShield = ShadowModel ? ShadowModel->ActiveShield() : nullptr;
    const bool bAbnormalEnd = !Pawn || Pawn != GetPawn() || (Health && Health->IsDead())
        || !ActiveShield || ActiveShield->InstanceId != ShieldChargeItemId
        || UBoundCongregateCaptureComponent::IsCaptured(Pawn)
        || (Status && Status->BlocksMovement())
        || (Broken && Broken->IsActive());
    if (bAbnormalEnd || Now > ShieldChargeUntil)
    {
        SettleShieldCharge(true);
        return;
    }
    if (DeltaSeconds > 0.f && !bShieldChargeArrested && ServerShieldChargeCast.bEarthshatterCore
        && ShieldChargeCarriedTargets.Num() > 0)
    {
        const int32 SnagKills = UOffhandShieldComponent::AdvanceAuthoritativeShieldChargeCarry(
            Pawn, ShieldChargeDirection, ShieldChargeCarriedTargets, DeltaSeconds,
            ServerShieldChargeCast.EarthshatterCarryKnockdownSeconds,
            ServerShieldChargeCast.EarthshatterArrestCarryKnockdownSeconds);
        if (SnagKills > 0)
        {
            ShieldChargeKills += SnagKills;
            bServerDirty = true;
        }
    }
}

void AColdSteelPlayerState::ServerShieldChargeStart_Implementation(uint32 Sequence, APawn* ActionPawn,
    const FString& ShieldId, FVector_NetQuantize Origin, FVector_NetQuantizeNormal Direction)
{
    if (!HasAuthority()) return;
    if (!Sequence || static_cast<int32>(Sequence - ShieldChargeReceivedSequence) <= 0) return;
    ShieldChargeReceivedSequence = Sequence;
    TickShieldCharge();

    auto* Pawn = Cast<AFPSGAMECharacter>(GetPawn());
    const auto* Health = Pawn ? Pawn->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr;
    const auto* Status = Pawn ? Pawn->FindComponentByClass<UCombatStatusFormula>() : nullptr;
    const auto* Guard = UMeleeGuardComponent::Find(Pawn);
    const auto* Broken = Pawn ? Pawn->FindComponentByClass<UPlayerGuardBreakComponent>() : nullptr;
    const auto* GS = GetWorld() ? GetWorld()->GetGameState() : nullptr;
    const double Clock = GS ? GS->GetServerWorldTimeSeconds() : (GetWorld() ? GetWorld()->GetTimeSeconds() : 0.);

    const auto Reply = [&](bool Accepted, bool bArrested, bool bResetSlam, int32 Hits, const FVector& CuePos)
    {
        const auto State = ShadowModel ? ShadowModel->Snapshot() : FColdSteelProfile();
        ClientShieldChargeResult(Sequence, ActionPawn, Accepted, bArrested, bResetSlam, Hits, CuePos,
            State.UppercutStaminaSpent, State.ShieldChargeCooldown, State.ShieldChargeCooldownDuration,
            State.OathStaminaRestored, State.MartialCooldownRevision, Clock);
    };

    const FColdSteelItem* ActiveShield = ShadowModel ? ShadowModel->ActiveShield() : nullptr;
    if (ShieldChargeActiveSequence || IsServerShieldThrowActive(Pawn) || !Pawn || Pawn != ActionPawn || !ShadowModel
        || !ActiveShield || ActiveShield->InstanceId != ShieldId
        || !Health || Health->IsDead() || ShadowModel->ActiveProductionTool()
        || UHorseRiderComponent::IsSeated(Pawn) || Pawn->IsTraversing() || Pawn->IsDodging() || Pawn->IsSliding()
        || Pawn->IsCastBlockingLeftHandAction() || !PendingCastSkill.IsNone()
        || UBoundCongregateCaptureComponent::IsCaptured(Pawn)
        || (Status && Status->BlocksMovement())
        || (Guard && Guard->IsGuarding()) || (Broken && Broken->IsActive()))
    {
        Reply(false, false, false, 0, FVector(Origin));
        return;
    }

    const FShieldChargeCast Cast = ShadowModel->ShieldChargeStats();
    if (!ShadowModel->CommitShieldChargeCast(Cast))
    {
        Reply(false, false, false, 0, FVector(Origin));
        return;
    }

    const float Rate = FMath::Max(0.05f, LightningHaste::ActionSpeed(Pawn));
    const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.;
    ShieldChargeActiveSequence = Sequence;
    ShieldChargePawn = Pawn;
    ShieldChargeRewardModel = ShadowModel;
    ShieldChargeItemId = ShieldId;
    ServerShieldChargeCast = Cast;
    ShieldChargeStartOrigin = Pawn->GetActorLocation();
    ShieldChargeDirection = FVector(Direction).GetSafeNormal2D(SMALL_NUMBER, Pawn->GetActorForwardVector().GetSafeNormal2D());
    const float RushDur = (ShieldCharge::RushEndSeconds - ShieldCharge::BraceSeconds) * ShieldCharge::RushDurationScale(Cast.ChargeDistanceCM);
    const float TotalDur = ShieldCharge::TotalDurationForDistance(Cast.ChargeDistanceCM);
    ShieldChargeDashUntil = Now + (ShieldCharge::BraceSeconds + RushDur + 0.35f) / Rate;
    ShieldChargeUntil = Now + (TotalDur + 0.80f) / Rate;
    bShieldChargeArrested = false;
    bShieldChargeEarthshatterFired = false;
    bShieldChargeAirEarthshatterPending = false;
    ShieldChargeAirEarthshatterUntil = 0.;
    ShieldChargeAirEarthshatterPawn.Reset();
    ShieldChargeAirEarthshatterModel = nullptr;
    bShieldChargeMomentumGranted = false;
    ShieldChargeHits = 0;
    ShieldChargeKills = 0;
    ShieldChargeCounterStacks = 0;
    ShieldChargeRefluxUsed = 0;
    ShieldChargeTargets.Reset();
    ShieldChargeCarriedTargets.Reset();
    bServerDirty = true;

    Reply(true, false, false, 0, Pawn->GetActorLocation());
}

void AColdSteelPlayerState::ServerShieldChargeHit_Implementation(uint32 Sequence, APawn* ActionPawn,
    AActor* Target, FVector_NetQuantize ContactOrigin, FVector_NetQuantizeNormal Direction)
{
    if (!HasAuthority()) return;
    TickShieldCharge();
    auto* Pawn = Cast<AFPSGAMECharacter>(GetPawn());
    if (!ShieldChargeActiveSequence || Sequence != ShieldChargeActiveSequence || bShieldChargeArrested
        || !Pawn || Pawn != ActionPawn || ShieldChargePawn.Get() != Pawn || !ShadowModel || !IsValid(Target))
        return;
    if (ShieldChargeTargets.Contains(Target)) return;

    const FColdSteelItem* ActiveShield = ShadowModel->ActiveShield();
    if (!ActiveShield || ActiveShield->InstanceId != ShieldChargeItemId) return;

    // Anti-exploit geometry check: target must lie within bounded distance of the server-side charge corridor.
    const FVector TargetLoc = Target->GetActorLocation();
    const FVector Rel = TargetLoc - ShieldChargeStartOrigin;
    const float Along = FVector::DotProduct(FVector(Rel.X, Rel.Y, 0.f), ShieldChargeDirection);
    const float MaxAlong = ServerShieldChargeCast.ChargeDistanceCM + 220.f;
    if (Along < -120.f || Along > MaxAlong) return;

    const FVector ProjPoint = ShieldChargeStartOrigin + ShieldChargeDirection * FMath::Clamp(Along, 0.f, ServerShieldChargeCast.ChargeDistanceCM);
    float TargetRadius = 42.f;
    if (const auto* Cap = Target->FindComponentByClass<UCapsuleComponent>())
        TargetRadius = Cap->GetScaledCapsuleRadius();
    const float Lateral = FVector::Dist2D(TargetLoc, ProjPoint);
    if (Lateral > ServerShieldChargeCast.HitWidthCM * 0.5f + TargetRadius + 95.f) return;

    // Also keep contact within reasonable tolerance of current server pawn location.
    if (FVector::Dist2D(TargetLoc, Pawn->GetActorLocation()) > ServerShieldChargeCast.ChargeDistanceCM + 260.f) return;

    FCollisionQueryParams OcclusionQuery(SCENE_QUERY_STAT(ServerShieldChargeOcclusion), true, Pawn);
    for (const TWeakObjectPtr<AActor>& Weak : ShieldChargeCarriedTargets)
        if (AActor* Ign = Weak.Get(); IsValid(Ign)) OcclusionQuery.AddIgnoredActor(Ign);
    for (const TWeakObjectPtr<AActor>& Weak : ShieldChargeTargets)
        if (AActor* Ign = Weak.Get(); IsValid(Ign) && !Ign->ActorHasTag(TEXT("VillageDefense")))
            OcclusionQuery.AddIgnoredActor(Ign);
    const double ServerZ = Pawn->GetActorLocation().Z;
    const double SafeContactZ = FMath::Clamp(static_cast<double>(ContactOrigin.Z), ServerZ - 240.0, ServerZ + 240.0);
    const FVector ProbeOrigin = FVector(ProjPoint.X, ProjPoint.Y, SafeContactZ + 44.0);
    if (!MagicOcclusion::HasExposure(GetWorld(), Target, ProbeOrigin, OcclusionQuery, Pawn)) return;

    ShieldChargeTargets.Add(Target);
    const FVector SafeDir = FVector(Direction).GetSafeNormal2D(SMALL_NUMBER, ShieldChargeDirection);
    bool bKilled = false;
    bool bBossArrest = false;
    if (UOffhandShieldComponent::ExecuteAuthoritativeShieldChargeContact(
        Pawn, ShadowModel, Target, ProbeOrigin, SafeDir, ServerShieldChargeCast, bKilled, bBossArrest, false,
        ShieldChargeCounterStacks, &ShieldChargeCarriedTargets))
    {
        if (ColdSteelSkills::IsMasteryTrainingTarget(Pawn, Target))
        {
            ++ShieldChargeHits;
            if (bKilled) ++ShieldChargeKills;
        }
        bool bCooldownOrSlamChanged = false;
        bool bResetSlam = false;
        // Path 3 Col 1 (破阵回涌): server-authoritative cooldown & stamina reflux.
        if (ServerShieldChargeCast.RefluxMaxTriggers > 0 && ShieldChargeRefluxUsed < ServerShieldChargeCast.RefluxMaxTriggers)
        {
            const int32 Gain = FMath::Min(bKilled ? 2 : 1, ServerShieldChargeCast.RefluxMaxTriggers - ShieldChargeRefluxUsed);
            if (Gain > 0)
            {
                ShieldChargeRefluxUsed += Gain;
                ShadowModel->ApplyShieldChargeReflux(
                    ServerShieldChargeCast.RefluxCooldownRefund * float(Gain),
                    ServerShieldChargeCast.RefluxStaminaRefund * float(Gain));
                bCooldownOrSlamChanged = true;
            }
        }
        // Core B (战阵连击): grant 4s 破阵乘胜 & reset Shield Slam cooldown on authority.
        if (ServerShieldChargeCast.bVanguardComboCore && !bShieldChargeMomentumGranted)
        {
            bShieldChargeMomentumGranted = true;
            if (auto* ComboStatus = UCombatStatusFormula::GetOrAdd(Pawn))
            {
                ComboStatus->AddShieldChargeMomentum(ServerShieldChargeCast.MomentumSeconds,
                    ServerShieldChargeCast.MomentumDamageBonus, ServerShieldChargeCast.MomentumToughnessBonus,
                    ServerShieldChargeCast.MomentumAttackSpeedBonus);
            }
            ShadowModel->ResetShieldSlamCooldown();
            bResetSlam = true;
            bCooldownOrSlamChanged = true;
        }
        bServerDirty = true;
        if (bBossArrest)
        {
            bShieldChargeArrested = true;
            // Core A (撼地终结): Boss/Lord/immovable arrest triggers upgraded Earthshatter + forced knockdown!
            if (ServerShieldChargeCast.bEarthshatterCore && !bShieldChargeEarthshatterFired)
            {
                bShieldChargeEarthshatterFired = true;
                int32 WaveKills = 0;
                const int32 WaveHits = UOffhandShieldComponent::ExecuteAuthoritativeShieldChargeEarthshatter(
                    Pawn, ShadowModel, Pawn->GetActorLocation(), ServerShieldChargeCast,
                    true, ShieldChargeCounterStacks, WaveKills, false, &ShieldChargeCarriedTargets);
                ShieldChargeHits += WaveHits;
                ShieldChargeKills += WaveKills;
                ShieldChargeKills += UOffhandShieldComponent::ReleaseAuthoritativeShieldChargeCarry(
                    Pawn, ShieldChargeDirection, ShieldChargeCarriedTargets,
                    ServerShieldChargeCast.EarthshatterArrestCarryKnockdownSeconds, true, false);
            }
        }
        else if (ServerShieldChargeCast.bEarthshatterCore && ShieldChargeCarriedTargets.Num() > 0)
        {
            ShieldChargeKills += UOffhandShieldComponent::AdvanceAuthoritativeShieldChargeCarry(
                Pawn, ShieldChargeDirection, ShieldChargeCarriedTargets, 0.033f,
                ServerShieldChargeCast.EarthshatterCarryKnockdownSeconds,
                ServerShieldChargeCast.EarthshatterArrestCarryKnockdownSeconds);
        }
        if (bBossArrest || bCooldownOrSlamChanged)
        {
            const auto* GS = GetWorld() ? GetWorld()->GetGameState() : nullptr;
            const double Clock = GS ? GS->GetServerWorldTimeSeconds() : (GetWorld() ? GetWorld()->GetTimeSeconds() : 0.);
            const auto State = ShadowModel->Snapshot();
            ClientShieldChargeResult(Sequence, ActionPawn, true, bBossArrest, bResetSlam, ShieldChargeHits, TargetLoc,
                State.UppercutStaminaSpent, State.ShieldChargeCooldown, State.ShieldChargeCooldownDuration,
                State.OathStaminaRestored, State.MartialCooldownRevision, Clock);
        }
    }
}

void AColdSteelPlayerState::ServerShieldChargeWallArrest_Implementation(uint32 Sequence, APawn* ActionPawn, FVector_NetQuantize ImpactOrigin)
{
    if (!HasAuthority()) return;
    TickShieldCharge();
    auto* Pawn = Cast<AFPSGAMECharacter>(GetPawn());
    if (!ShieldChargeActiveSequence || Sequence != ShieldChargeActiveSequence || bShieldChargeArrested
        || !Pawn || Pawn != ActionPawn || ShieldChargePawn.Get() != Pawn || !ShadowModel)
        return;
    const FVector ServerPos = Pawn->GetActorLocation();
    const FVector SafeOrigin = FVector::DistSquared(ServerPos, FVector(ImpactOrigin)) <= FMath::Square(180.f) ? FVector(ImpactOrigin) : ServerPos;
    FHitResult WallHit;
    const FVector TraceStart = SafeOrigin + FVector(0.f, 0.f, 20.f);
    if (!UOffhandShieldComponent::TraceShieldChargeSolidWall(GetWorld(), Pawn, TraceStart, ShieldChargeDirection, 135.f, WallHit))
        return;

    bShieldChargeArrested = true;
    if (ServerShieldChargeCast.bEarthshatterCore && !bShieldChargeEarthshatterFired)
    {
        bShieldChargeEarthshatterFired = true;
        int32 WaveKills = 0;
        const int32 WaveHits = UOffhandShieldComponent::ExecuteAuthoritativeShieldChargeEarthshatter(
            Pawn, ShadowModel, SafeOrigin, ServerShieldChargeCast,
            true, ShieldChargeCounterStacks, WaveKills, false, &ShieldChargeCarriedTargets);
        ShieldChargeHits += WaveHits;
        ShieldChargeKills += WaveKills;
        ShieldChargeKills += UOffhandShieldComponent::ReleaseAuthoritativeShieldChargeCarry(
            Pawn, ShieldChargeDirection, ShieldChargeCarriedTargets,
            ServerShieldChargeCast.EarthshatterArrestCarryKnockdownSeconds, true, false);
        bServerDirty = true;
    }
    else
    {
        UMeleeGuardComponent::BroadcastShieldCombatEvent(Pawn, 2, WallHit.ImpactPoint, ShieldChargeDirection, 1.28f, true);
    }
}

void AColdSteelPlayerState::ServerShieldChargeFinish_Implementation(uint32 Sequence, APawn* ActionPawn, uint8 EndMode)
{
    if (!HasAuthority()) return;
    if (!Sequence || Sequence != ShieldChargeActiveSequence || ActionPawn != ShieldChargePawn.Get()) return;
    if (EndMode == 2)
    {
        // Rush-end terminal brake (0.62 s): fire Core A Earthshatter & release carried targets on time
        // while keeping IsShieldChargeBracing active for the remaining 100 ms arrest tail.
        if (!bShieldChargeArrested)
        {
            bShieldChargeArrested = true;
            if (auto* Pawn = Cast<AFPSGAMECharacter>(ShieldChargePawn.Get()); Pawn && ServerShieldChargeCast.bEarthshatterCore && !bShieldChargeEarthshatterFired && ShieldChargeRewardModel)
            {
                bShieldChargeEarthshatterFired = true;
                const auto* Move = Pawn->GetCharacterMovement();
                if (Move && Move->IsFalling())
                {
                    if (ShieldChargeCarriedTargets.Num() > 0)
                    {
                        ShieldChargeKills += UOffhandShieldComponent::ReleaseAuthoritativeShieldChargeCarry(
                            Pawn, ShieldChargeDirection, ShieldChargeCarriedTargets,
                            ServerShieldChargeCast.EarthshatterCarryKnockdownSeconds, false, false);
                    }
                    const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.;
                    bShieldChargeAirEarthshatterPending = true;
                    ShieldChargeAirEarthshatterUntil = Now + 2.5;
                    ShieldChargeAirEarthshatterPawn = Pawn;
                    ShieldChargeAirEarthshatterModel = ShieldChargeRewardModel;
                    ShieldChargeAirEarthshatterCast = ServerShieldChargeCast;
                    ShieldChargeAirEarthshatterCounterStacks = ShieldChargeCounterStacks;
                }
                else
                {
                    int32 WaveKills = 0;
                    const int32 WaveHits = UOffhandShieldComponent::ExecuteAuthoritativeShieldChargeEarthshatter(
                        Pawn, ShieldChargeRewardModel, Pawn->GetActorLocation(), ServerShieldChargeCast,
                        false, ShieldChargeCounterStacks, WaveKills, false, &ShieldChargeCarriedTargets);
                    ShieldChargeHits += WaveHits;
                    ShieldChargeKills += WaveKills;
                    if (ShieldChargeCarriedTargets.Num() > 0)
                    {
                        ShieldChargeKills += UOffhandShieldComponent::ReleaseAuthoritativeShieldChargeCarry(
                            Pawn, ShieldChargeDirection, ShieldChargeCarriedTargets,
                            ServerShieldChargeCast.EarthshatterCarryKnockdownSeconds, false, false);
                    }
                }
                bServerDirty = true;
            }
        }
        return;
    }
    SettleShieldCharge(EndMode == 1);
}

void AColdSteelPlayerState::ClientShieldChargeResult_Implementation(uint32 Sequence, APawn* ActionPawn, bool Accepted,
    bool bArrested, bool bResetSlamCooldown, int32 HitCount, FVector_NetQuantize CuePos, double TotalSpent,
    float Cooldown, float Duration, double OathStaminaRestored, int64 Revision, double ServerAt)
{
    if (HasAuthority() || !Sequence || static_cast<int32>(Sequence - ShieldChargeReceiptSequence) < 0) return;
    ShieldChargeReceiptSequence = Sequence;
    auto* Pawn = Cast<AFPSGAMECharacter>(GetPawn());
    auto* Model = GetGameInstance() ? GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr;
    if (Model)
    {
        Model->ApplyShieldChargeReceipt(Accepted ? TotalSpent : 0., Cooldown, Duration, Revision, ServerAt);
        if (Accepted && OathStaminaRestored > 0.)
            Model->ApplyOathRefundReceipt(OathStaminaRestored);
        if (Accepted && bResetSlamCooldown)
            Model->ApplyShieldSlamReceipt(0., 0.f, 0.f, Revision, ServerAt);
    }
    if (!Pawn || Pawn != ActionPawn || !Pawn->IsLocallyControlled()) return;
    auto* Shield = UOffhandShieldComponent::Find(Pawn);
    if (!Accepted && Sequence == ShieldChargeSequence)
    {
        if (Shield && Shield->IsShieldChargeActive()) Shield->CancelShieldCharge();
        if (Model) Model->PostNotice(TEXT("盾牌冲撞未执行"), TEXT("服务器体力、冷却或盾牌状态不满足条件"));
        return;
    }
    if (Accepted && Shield && Shield->IsShieldChargeActive())
    {
        Shield->NotifyShieldChargeServerResult(true, bArrested, HitCount, FVector(CuePos));
    }
}
