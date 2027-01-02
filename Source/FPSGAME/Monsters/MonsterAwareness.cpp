#include "MonsterAIController.h"
#include "MonsterPursuitLimits.h"
#include "GrizzlyBearMonster.h"
#include "MonsterTargeting.h"
#include "WolfMonster.h"
#include "../Combat/RangedAttackQuery.h"
#include "ProfilingDebugging/CpuProfilerTrace.h"
#include "MonsterCombatComponent.h"
#include "BlindSupplicantMonster.h"
#include "LurkerM08Monster.h"
#include "HangingBellM09.h"
#include "MantisM27Monster.h"
#include "BellowSacLobber.h"
#include "Perception/AIPerceptionComponent.h"
#include "Perception/AISense.h"
#include "Perception/AISense_Sight.h"
#include "Perception/AISense_Hearing.h"
#include "Perception/AISenseConfig_Sight.h"
#include "Perception/AISenseConfig_Hearing.h"
#include "Engine/World.h"
#include "Engine/OverlapResult.h"
#include "CoreGlobals.h"

namespace
{
bool TakeGroupAlertBudget()
{
    static uint64 Frame = MAX_uint64;
    static uint8 Count = 0;
    if (Frame != GFrameCounter) { Frame = GFrameCounter; Count = 0; }
    if (Count >= 2) return false;
    ++Count;
    return true;
}
}

bool AMonsterAIController::CanSeePlayer(APawn* Player, bool RequireFacing, bool DamageEvidence) const
{
    TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAI_CanSeePlayer);
    const auto* C = Combat();
    const float Aggro = C ? C->AggroRange() : 0.f;
    if (!GetPawn() || Aggro <= 0.f || !IsCombatOpponent(Player)) return false;
    const auto* Sight = Senses->GetSenseConfig<UAISenseConfig_Sight>();
    float Range = RequireFacing || !Sight ? Aggro : FMath::Max(Aggro, Sight->LoseSightRadius);
    // Only track the confirmed opponent farther. Do not widen passive sight,
    // the initial cone, an alternative target search or blind M07's senses.
    if (!RequireFacing && (DamageEvidence || (bConfirmedTarget && KnownTarget.Get() == Player)) && Sight && Sight->SightRadius > 0.f)
    {
        Range = FMonsterPursuitLimits::RetentionRadius(Aggro, Range);
        // Only an already provoked bear can threaten the full charge lane.
        if(GetPawn()->IsA<AGrizzlyBearMonster>())Range=FMath::Max(Range,GrizzlyTuning::PounceMax+100.f);
    }
    const FVector Delta = Player->GetActorLocation() - GetPawn()->GetActorLocation();
    // Actual 3D range prevents a different floor from counting as zero distance.
    if (Delta.SizeSquared() > FMath::Square(Range)) return false;
    if (RequireFacing && Sight && Sight->PeripheralVisionAngleDegrees < 180.f)
    {
        const float Cone = FMath::Cos(FMath::DegreesToRadians(Sight->PeripheralVisionAngleDegrees));
        if (FVector::DotProduct(GetPawn()->GetActorForwardVector().GetSafeNormal2D(), Delta.GetSafeNormal2D()) < Cone) return false;
    }
    TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAI_SightTrace);
    if (const auto* M27 = Cast<AMantisM27Monster>(GetPawn())) return M27->HasAttackSight(Player);
    if (const auto* M08 = Cast<ALurkerM08Monster>(GetPawn())) return M08->HasHuntingSight(Player);
    if (const auto* M09 = Cast<AHangingBellM09>(GetPawn())) return M09->HasAttackSight(Player);
    if (const auto* M07 = Cast<ABlindSupplicantMonster>(GetPawn())) return M07->HasMagicSight(Player);
    if (LineOfSightTo(Player)) return true;
    // Native AI sight may stop on a fellow monster. The shared knowledge
    // service also polls this path, so friend-filled firing lanes remain valid
    // even when no native perception callback was delivered.
    FCollisionQueryParams Query(SCENE_QUERY_STAT(MonsterFriendlySight),true,GetPawn());
    Query.AddIgnoredActor(Player);
    if (const APawn* Body = MonsterTargeting::ContactBody(Player); Body && Body != Player)
        Query.AddIgnoredActor(Body);
    return !RangedAttackQuery::LineTraceTest(GetWorld(),GetPawn(),
        GetPawn()->GetPawnViewLocation(),Player->GetActorLocation(),ECC_Visibility,Query);
}

bool AMonsterAIController::CanResumeTarget(const APawn* Candidate, const UMonsterCombatComponent& Component) const
{
    if (!bReturning) return true;
    if (EncounterTarget.IsValid() && Candidate != EncounterTarget.Get() &&
        !(bSharedEncounter && EncounterTarget->IsPlayerControlled() && Candidate->IsPlayerControlled())) return false;
    if (LeashPhase == ELeashPhase::Open) return true;
    const auto Limits = PursuitLimits(Component);
    const FVector Home = Component.Home();
    return Limits.CanReenter(Home, Candidate->GetActorLocation()) &&
        FVector::DistSquared2D(Home, GetPawn()->GetActorLocation()) <= FMath::Square(Limits.OuterRadius);
}

void AMonsterAIController::AlertToTarget(APawn* Target)
{
    if (!HasAuthority() || !IsCombatOpponent(Target)) return;
    if (KnownTarget.IsValid() && IsCombatOpponent(KnownTarget.Get()) && KnownTarget->IsPlayerControlled()) return;
    if (KnownTarget.Get() == Target && bConfirmedTarget && !bReturning) return;
    DiscoverPlayer(Target, false, true);
}

void AMonsterAIController::DiscoverPlayer(APawn* Player, bool Broadcast, bool ReturnHit)
{
    TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAI_DiscoverPlayer);
    const auto* C = Combat();
    if (!HasAuthority() || !bDecisionEnabled || !GetPawn() || !GetPawn()->IsActorTickEnabled()
        || !C || C->IsDead() || C->AggroRange() <= 0.f || !IsCombatOpponent(Player)) return;
    if (bAwaitingReplacement && C->IsBusy() && !ReturnHit) return;
    if (bReturning)
    {
        if (ReturnHit && LeashPhase != ELeashPhase::Exhausted)
        {
            // The damage event can interrupt withdrawal even when the shooter
            // is still outside the visual re-entry zone. Never move the anchor.
            const auto Limits = PursuitLimits(*C);
            const bool Outside = !Limits.CanReenter(C->Home(), Player->GetActorLocation());
            if (Outside && LeashPhase == ELeashPhase::Withdrawing && Limits.OuterRadius <= Limits.Radius) return;
            LeashPhase = Outside ? ELeashPhase::Countering : ELeashPhase::Open;
        }
        else
        {
            if (!CanResumeTarget(Player, *C)) return;
            LeashPhase = ELeashPhase::Open;
        }
        if (bSharedEncounter && bEncounterOwnsTarget && Player->IsPlayerControlled()) EncounterTarget=Player;
    }
    const bool AlreadyConfirmed = bConfirmedTarget && KnownTarget.Get() == Player;
    if (!AlreadyConfirmed || bReturning)
    {
        LastConfirmedSightTime = MinerLastSightTime = -100.;
        if (!bReturning) LeashPhase = ELeashPhase::Open;
    }
    KnownTarget = Player; LastKnown = Player->GetNavAgentLocation();
    LastEvidence = GetWorld()->GetTimeSeconds(); EvidenceLifetime = MemorySeconds;
    bConfirmedTarget = true; bReturning = false; bAwaitingReplacement = false;
    PendingDamageTarget.Reset(); PassiveDiscoveryAt = -1.f;
    if (!Broadcast) bPendingGroupAlert = false;
    else if (!AlreadyConfirmed) bPendingGroupAlert = true;
    if (!AlreadyConfirmed)
        if (auto* Bellow=Cast<ABellowSacLobber>(GetPawn())) Bellow->NotifyDiscovery(Broadcast);
}

void AMonsterAIController::Perceived(AActor* Actor, FAIStimulus Stimulus)
{
    TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAI_PerceptionCallback);
    auto* Player = Cast<APawn>(MonsterTargeting::DamageRecipient(Actor));
    const auto* C = Combat();
    if (!HasAuthority() || !bDecisionEnabled || !GetPawn() || !GetPawn()->IsActorTickEnabled()
        || !IsCombatOpponent(Player) || !C || C->IsDead() || C->AggroRange() <= 0.f || !Stimulus.WasSuccessfullySensed()) return;
    // Once engaged, an unrelated stimulus must not oscillate the target.
    const bool Other = bConfirmedTarget && KnownTarget.Get() != Player;
    APawn* SeenInThisUpdate = nullptr;
    if (Stimulus.Type == UAISense::GetSenseID<UAISense_Sight>())
    {
        if (Other && !bReturning) return; // scored on the service, no duplicate full refresh
        // An unaware monster already reacting to a hit must finish that
        // deadline; a cached sight event must not cancel it in the same frame.
        if ((!Other || bReturning) && !PendingDamageTarget.IsValid() && !Cast<ABlindSupplicantMonster>(GetPawn())
            && CanResumeTarget(Player, *C) && CanSeePlayer(Player, !bConfirmedTarget))
        {
            DiscoverPlayer(Player, true);
            SeenInThisUpdate = Player;
        }
    }
    else if (Stimulus.Type == UAISense::GetSenseID<UAISense_Hearing>())
    {
        if (auto* Wolf = Cast<AWolfMonster>(GetPawn()); Wolf && Wolf->IsWildlifeWolf() &&
            (Stimulus.Tag == TEXT("Gunshot") || Stimulus.Tag == TEXT("GunshotSuppressed")))
        {
            Wolf->RememberWildlifeThreat(Stimulus.StimulusLocation);
            return;
        }
        const auto* Bellow = Cast<ABellowSacLobber>(GetPawn());
        const auto* Mantis = Cast<AMantisM27Monster>(GetPawn());
        const auto* M07 = Cast<ABlindSupplicantMonster>(GetPawn());
        const bool Sensitive = Mantis || M07 || (Bellow && Bellow->bSoundSensitive);
        const float SensitiveRange = Mantis ? Mantis->GunshotHearingRadius : M07 ? M07->HearingRadius : Bellow ? Bellow->HearingRadius : 1800.f;
        const bool Suppressed = Stimulus.Tag == TEXT("GunshotSuppressed");
        const bool Gunshot = Suppressed || Stimulus.Tag == TEXT("Gunshot");
        if (PendingDamageTarget.IsValid() && !(Mantis && Gunshot)) return;
        if (bConfirmedTarget && !(Sensitive && Gunshot)) return;
        const auto* Hearing = Senses->GetSenseConfig<UAISenseConfig_Hearing>();
        const FVector From = GetPawn()->GetPawnViewLocation();
        const float DistanceSq = FVector::DistSquared(From, Stimulus.StimulusLocation);
        // The single gunshot event reaches sensitive ears farther away, while
        // ordinary monsters retain their previous 18 m / suppressed 5 m limits.
        if (Gunshot && DistanceSq > FMath::Square(Sensitive ?
            (Suppressed ? FMath::Min(1000.f, SensitiveRange) : SensitiveRange) :
            (Suppressed ? 500.f : 1800.f))) return;
        FCollisionQueryParams Query(SCENE_QUERY_STAT(MonsterNoise), false, GetPawn());
        Query.AddIgnoredActor(Player);
        FHitResult Hit;
        bool Occluded;
        {
            TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAI_HearingTrace);
            Occluded = GetWorld()->LineTraceSingleByChannel(Hit, From, Stimulus.StimulusLocation, ECC_Visibility, Query);
        }
        // M07 hunts purely by sound: occlusion does not mute what it hears.
        if (Occluded && !(Mantis && Gunshot) && !M07 && DistanceSq > FMath::Square((Hearing ? Hearing->HearingRange : 1800.f) * (Sensitive ? .65f : .35f))) return;
        // Sensitive gunshot discovery shares the visual/group-warning path.
        // A pending 1-2 second hit-reaction deadline still takes precedence.
        if (Other) { if (Sensitive && Gunshot) RememberAlternate(Player); return; }
        if (Sensitive && Gunshot) DiscoverPlayer(Player, true);
        else if (!bReturning)
        {
            KnownTarget = Player; LastKnown = Stimulus.StimulusLocation;
            if (Gunshot) LastKnown.Z -= Player->GetActorLocation().Z - Player->GetNavAgentLocation().Z;
            LastEvidence = GetWorld()->GetTimeSeconds(); EvidenceLifetime = 6.f;
        }
    }
    RefreshKnowledge(SeenInThisUpdate);
}

void AMonsterAIController::RememberDamage(APawn* Player)
{
    TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAI_DamageDiscovery);
    if (IsValid(Player)) Player = Cast<APawn>(MonsterTargeting::DamageRecipient(Player));
    const auto* C = Combat();
    if (!HasAuthority() || !bDecisionEnabled || !GetPawn() || !GetPawn()->IsActorTickEnabled()
        || !IsCombatOpponent(Player) || !C || C->IsDead() || C->AggroRange() <= 0.f) return;
    // A returning hunter is already alert. Do this before both the existing
    // target fast path and the first-hit timer. Hold still owns stun/attacks.
    if (bReturning)
    {
        if (EncounterTarget.IsValid() && EncounterTarget.Get() != Player &&
            !(bSharedEncounter && EncounterTarget->IsPlayerControlled() && Player->IsPlayerControlled()))
        {
            RememberAlternate(Player);
            return;
        }
        DiscoverPlayer(Player, true, true);
        if (!bReturning) UpdateKnowledge();
        return;
    }
    if (bConfirmedTarget && KnownTarget.IsValid())
    {
        // Further hits during combat do not re-enter the passive reaction phase.
        if (KnownTarget.Get() == Player)
        {
            LastEvidence = GetWorld()->GetTimeSeconds();
            EvidenceLifetime = MemorySeconds;
            // Continuing fire across the normal boundary should not cause a
            // brief turn home just to turn straight back on the next round.
            LeashPhase = ELeashPhase::Countering;
        }
        else RememberAlternate(Player);
        return;
    }
    if (PendingDamageTarget.IsValid() && PendingDamageTarget.Get()!=Player)
        RememberAlternate(Player);
    if (!PendingDamageTarget.IsValid())
    {
        PendingDamageTarget = Player;
        KnownTarget.Reset(); bReturning = false;
        const float MinDelay = FMath::Max(0.f, PassiveDiscoveryDelayMin);
        const float MaxDelay = FMath::Max(MinDelay, PassiveDiscoveryDelayMax);
        PassiveDiscoveryAt = GetWorld()->GetTimeSeconds() + WanderRandom.FRandRange(MinDelay, MaxDelay);
        UpdateKnowledge();
    }
    // Repeated hits keep the first deadline. Hit/stagger animation and death
    // retain their existing immediate response independently of aggro timing.
}

void AMonsterAIController::ConsumePassiveDiscovery()
{
    TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAI_PassiveDiscovery);
    if (PassiveDiscoveryAt < 0.f) return;
    if (!IsCombatOpponent(PendingDamageTarget.Get()))
    {
        PendingDamageTarget.Reset();
        if (auto* C=Combat()) PendingDamageTarget=C->Threat.BestAttacker(GetPawn(),[&](APawn* P){return IsCombatOpponent(P);});
        if (!PendingDamageTarget.IsValid()) { PassiveDiscoveryAt = -1.f; return; }
    }
    if (GetWorld()->GetTimeSeconds() < PassiveDiscoveryAt) return;
    APawn* Player = PendingDamageTarget.Get();
    if (Player->IsPlayerControlled() && !EncounterTarget.IsValid())
        if (auto* C=Combat())
            if (APawn* Best=C->Threat.BestAttacker(GetPawn(),[&](APawn* P){return IsCombatOpponent(P);}))
            {
                if(Best!=Player)RememberAlternate(Player);
                Player=Best;
            }
    PendingDamageTarget.Reset(); PassiveDiscoveryAt = -1.f;
    DiscoverPlayer(Player, true);
}

void AMonsterAIController::BroadcastGroupAlert()
{
    TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAI_GroupAlertAttempt);
    const float Now = GetWorld()->GetTimeSeconds();
    if (!bPendingGroupAlert || !IsCombatOpponent(KnownTarget.Get()) || Now < NextBroadcast) return;
    if (GroupAlertRadius <= 0.f) { bPendingGroupAlert = false; return; }
    if (!TakeGroupAlertBudget()) return;
    TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAI_GroupAlertAdmitted);
    bPendingGroupAlert = false;
    NextBroadcast = Now + FMath::Max(1.f, GroupAlertCooldown);
    const FVector Center = GetPawn()->GetActorLocation();
    APawn* Player = KnownTarget.Get();
    TArray<FOverlapResult> Hits;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(MonsterGroupAlert), false, GetPawn());
    {
        TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAI_GroupAlertOverlap);
        GetWorld()->OverlapMultiByObjectType(Hits, Center, FQuat::Identity, FCollisionObjectQueryParams(ECC_Pawn),
            FCollisionShape::MakeSphere(GroupAlertRadius), Query);
    }
    TSet<AMonsterAIController*> Recipients;
    for (const auto& Hit : Hits)
    {
        const auto* NearbyPawn = Cast<APawn>(Hit.GetActor());
        auto* Ally = NearbyPawn ? Cast<AMonsterAIController>(NearbyPawn->GetController()) : nullptr;
        if (!Ally || Ally == this || Recipients.Contains(Ally)) continue;
        Recipients.Add(Ally);
        if (FVector::DistSquared(Center, NearbyPawn->GetActorLocation()) > FMath::Square(GroupAlertRadius)
            || Ally->EncounterArea != EncounterArea) continue;
        const auto* AllyCombat = Ally->Combat();
        if (!AllyCombat || AllyCombat->IsDead() || !Ally->bDecisionEnabled || !NearbyPawn->IsActorTickEnabled()) continue;
        if (Ally->bConfirmedTarget && Ally->IsCombatOpponent(Ally->KnownTarget.Get())) continue;
        // Exactly one hop from the triggering monster, including upper/lower
        // floors in this sphere. No recursive broadcast, no wall-ray per ally.
        TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAI_GroupAlertRecipient);
        const bool Urgent=Ally->bReturning || Ally->PendingDamageTarget.IsValid();
        Ally->DiscoverPlayer(Player, false);
        // Other listeners publish on their already staggered knowledge service.
        if (Urgent || Recipients.Num()<=4) Ally->UpdateKnowledge();
    }
}
