#include "ColdSteelPlayerState.h"
#include "../FPSGAMECharacter.h"
#include "../Weapons/Shield/OffhandShieldComponent.h"
#include "../Weapons/MeleeGuardComponent.h"
#include "../Movement/PlayerGuardBreakComponent.h"
#include "../Movement/HorseRiderComponent.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Monsters/BoundCongregateCaptureComponent.h"
#include "../Combat/CombatStatusFormula.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"

uint32 AColdSteelPlayerState::RequestShieldSlam(const FString& ShieldId, const FVector& Origin, const FVector& Forward)
{
    if (HasAuthority() || !GetPawn() || ShieldId.IsEmpty()) return 0;
    if (!++ShieldSlamSequence) ++ShieldSlamSequence;
    ServerShieldSlam(ShieldSlamSequence, GetPawn(), ShieldId, Origin, Forward.GetSafeNormal2D());
    return ShieldSlamSequence;
}

bool AColdSteelPlayerState::IsShieldSlamBracing(const APawn* Pawn) const
{
    return HasAuthority() && ShieldSlamPawn.Get() == Pawn
        && ServerShieldSlamCast.CastFrontalDamageReduction > 0.f
        && GetWorld() && GetWorld()->GetTimeSeconds() <= ShieldSlamBraceUntil;
}

float AColdSteelPlayerState::GetShieldSlamCastDamageReduction(const APawn* Pawn) const
{
    return IsShieldSlamBracing(Pawn) ? FMath::Clamp(ServerShieldSlamCast.CastFrontalDamageReduction, 0.f, 0.9f) : 0.f;
}

void AColdSteelPlayerState::TickShieldSlam()
{
    if (!HasAuthority() || !bShieldSlamAftershockPending) return;
    UWorld* World = GetWorld();
    if (!World) return;
    auto* Pawn = Cast<AFPSGAMECharacter>(ShieldSlamPawn.Get());
    const auto* Health = Pawn ? Pawn->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr;
    if (!Pawn || Pawn != GetPawn() || (Health && Health->IsDead()) || !ShieldSlamRewardModel)
    {
        bShieldSlamAftershockPending = false;
        return;
    }
    if (World->GetTimeSeconds() >= ShieldSlamAftershockAt)
    {
        bShieldSlamAftershockPending = false;
        int32 WaveKills = 0;
        const int32 WaveHits = UOffhandShieldComponent::ExecuteAuthoritativeShieldSlamAftershock(
            Pawn, ShieldSlamRewardModel, Pawn->GetActorLocation(), ServerShieldSlamCast, WaveKills, false);
        if (WaveHits > 0 || WaveKills > 0)
        {
            ShieldSlamRewardModel->TrainShieldSlam(WaveHits, WaveKills);
            bServerDirty = true;
        }
    }
}

void AColdSteelPlayerState::ServerShieldSlam_Implementation(uint32 Sequence, APawn* ActionPawn,
    const FString& ShieldId, FVector_NetQuantize Origin, FVector_NetQuantizeNormal Forward)
{
    if (!HasAuthority()) return;
    if (!Sequence || static_cast<int32>(Sequence - ShieldSlamReceivedSequence) <= 0) return;
    ShieldSlamReceivedSequence = Sequence;

    auto* Pawn = Cast<AFPSGAMECharacter>(GetPawn());
    const auto* Health = Pawn ? Pawn->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr;
    const auto* Status = Pawn ? Pawn->FindComponentByClass<UCombatStatusFormula>() : nullptr;
    const auto* Guard = UMeleeGuardComponent::Find(Pawn);
    const auto* Broken = Pawn ? Pawn->FindComponentByClass<UPlayerGuardBreakComponent>() : nullptr;
    const auto* GS = GetWorld() ? GetWorld()->GetGameState() : nullptr;
    const double Clock = GS ? GS->GetServerWorldTimeSeconds() : (GetWorld() ? GetWorld()->GetTimeSeconds() : 0.);

    const auto Reply = [&](bool Accepted, int32 Hits)
    {
        const auto State = ShadowModel ? ShadowModel->Snapshot() : FColdSteelProfile();
        ClientShieldSlamResult(Sequence, ActionPawn, Accepted, Hits, State.UppercutStaminaSpent,
            State.ShieldSlamCooldown, State.ShieldSlamCooldownDuration,
            State.ShieldChargeCooldown, State.ShieldChargeCooldownDuration,
            State.OathStaminaRestored, State.MartialCooldownRevision, Clock);
    };

    const FColdSteelItem* ActiveShield = ShadowModel ? ShadowModel->ActiveShield() : nullptr;
    if (!Pawn || Pawn != ActionPawn || !ShadowModel || !ActiveShield || ActiveShield->InstanceId != ShieldId
        || IsServerShieldThrowActive(Pawn)
        || !Health || Health->IsDead() || ShadowModel->ActiveProductionTool()
        || UHorseRiderComponent::IsSeated(Pawn) || Pawn->IsTraversing() || Pawn->IsDodging() || Pawn->IsSliding()
        || Pawn->IsCastBlockingLeftHandAction() || !PendingCastSkill.IsNone()
        || UBoundCongregateCaptureComponent::IsCaptured(Pawn)
        || (Status && Status->BlocksMovement())
        || (Guard && Guard->IsGuarding()) || (Broken && Broken->IsActive()))
    {
        Reply(false, 0);
        return;
    }

    const FShieldSlamCast Cast = ShadowModel->ShieldSlamStats();
    if (!ShadowModel->CommitShieldSlamCast(Cast))
    {
        Reply(false, 0);
        return;
    }

    const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.;
    ShieldSlamPawn = Pawn;
    ShieldSlamRewardModel = ShadowModel;
    ServerShieldSlamCast = Cast;
    ShieldSlamBraceUntil = Now + 0.42;

    // Clamp client-reported origin within bounded server tolerance of pawn position to prevent teleport exploits.
    const FVector ServerBase = Pawn->GetActorLocation() + FVector(0.f, 0.f, 45.f);
    const FVector DeltaOrigin = FVector(Origin) - ServerBase;
    const FVector SafeOrigin = DeltaOrigin.SizeSquared() <= FMath::Square(140.f) ? FVector(Origin) : ServerBase;
    const FVector SafeForward = FVector(Forward).GetSafeNormal2D(SMALL_NUMBER, Pawn->GetActorForwardVector().GetSafeNormal2D());

    int32 Kills = 0;
    const int32 Hits = UOffhandShieldComponent::ExecuteAuthoritativeShieldSlamFan(
        Pawn, ShadowModel, SafeOrigin, SafeForward, Cast, Kills, false);
    if (Cast.bBastionCounterCore && Cast.AftershockDelaySeconds > 0.f)
    {
        bShieldSlamAftershockPending = true;
        ShieldSlamAftershockAt = Now + Cast.AftershockDelaySeconds;
        ShieldSlamAftershockOrigin = Pawn->GetActorLocation();
    }
    ShadowModel->TrainShieldSlam(Hits, Kills);
    bServerDirty = true;
    Reply(true, Hits);
}

void AColdSteelPlayerState::ClientShieldSlamResult_Implementation(uint32 Sequence, APawn* ActionPawn, bool Accepted,
    int32 HitCount, double TotalSpent, float Cooldown, float Duration, float ChargeCooldown, float ChargeDuration,
    double OathStaminaRestored, int64 Revision, double ServerAt)
{
    if (HasAuthority() || !Sequence || static_cast<int32>(Sequence - ShieldSlamReceiptSequence) <= 0) return;
    ShieldSlamReceiptSequence = Sequence;
    auto* Pawn = Cast<AFPSGAMECharacter>(GetPawn());
    auto* Model = GetGameInstance() ? GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr;
    if (Model)
    {
        Model->ApplyShieldSlamReceipt(Accepted ? TotalSpent : 0., Cooldown, Duration, Revision, ServerAt);
        if (Accepted)
        {
            Model->ApplyShieldChargeReceipt(0., ChargeCooldown, ChargeDuration, Revision, ServerAt);
            if (OathStaminaRestored > 0.)
                Model->ApplyOathRefundReceipt(OathStaminaRestored);
        }
    }
    if (!Pawn || Pawn != ActionPawn || !Pawn->IsLocallyControlled()) return;
    auto* Shield = UOffhandShieldComponent::Find(Pawn);
    if (!Accepted && Sequence == ShieldSlamSequence)
    {
        if (Shield && Shield->IsShieldSlamActive()) Shield->CancelShieldSlam();
        if (Model) Model->PostNotice(TEXT("盾牌猛击未执行"), TEXT("服务器体力、冷却或盾牌状态不满足条件"));
        return;
    }
    if (Accepted && HitCount > 0 && Shield && Shield->IsShieldSlamActive())
    {
        Shield->NotifyShieldSlamServerHits(HitCount);
    }
}
