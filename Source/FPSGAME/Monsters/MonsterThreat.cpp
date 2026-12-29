#include "MonsterThreat.h"
#include "MonsterTargeting.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerState.h"
#include "ProfilingDebugging/CpuProfilerTrace.h"
#include "CoreGlobals.h"

namespace
{
    // Server game thread only. Bound additional challenger checks separately
    // from primary vision and damage. Time is constant across a world tick.
    bool AdmitChallenger(UWorld* World, double Now)
    {
        static TWeakObjectPtr<UWorld> Previous;
        static double TickTime = -1.;
        static int32 Used = 0;
        if (Previous.Get()!=World || TickTime!=Now)
        {
            Previous=World;
            TickTime=Now;
            Used=0;
        }
        if (Used>=24) return false;
        ++Used;
        return true;
    }
}

float FMonsterThreatScores::Points(float Damage, float TotalDamage, float DistanceCM)
{
    // A small baseline prevents a 1 HP tick from earning the whole damage pool.
    const float Pressure = 65.f * (Damage / (TotalDamage + 40.f));
    const float Near = 25.f * FMath::Clamp(1.f - DistanceCM / 2000.f, 0.f, 1.f);
    const float Contact = 10.f * FMath::Clamp((500.f - DistanceCM) / 250.f, 0.f, 1.f);
    return Pressure + Near + Contact;
}

float FMonsterThreatScores::DamageOf(const APawn* Pawn) const
{
    for (int32 I = 0; I < Count; ++I)
        if (Players[I].Pawn == Pawn) return Players[I].Damage;
    return 0.f;
}

float FMonsterThreatScores::Score(const APawn* Pawn, const FVector& Origin) const
{
    return Points(DamageOf(Pawn), Total, float(FVector::Distance(Origin,Pawn->GetActorLocation())));
}

bool FMonsterThreatScores::Prefer(const APawn* A, const APawn* B)
{
    if (!B) return true;
    const auto* PA = A->GetPlayerState();
    const auto* PB = B->GetPlayerState();
    if (PA && PB && PA->GetPlayerId() != PB->GetPlayerId()) return PA->GetPlayerId() < PB->GetPlayerId();
    return A->GetUniqueID() < B->GetUniqueID();
}

float FMonsterThreatLedger::FEntry::Decayed(double Now) const
{
    const double Age = Now - At;
    if (Age < 0. || Age >= Expiry) return 0.f;
    return Age == 0. ? Value : Value * FMath::Exp2(-float(Age) / HalfLife);
}

void FMonsterThreatLedger::Reset()
{
    ExposedFocus.Reset();
    Entries.Reset();
    bUsesExposedScan=false;
    NextReview = HoldUntil = 0.;
}

void FMonsterThreatLedger::Record(AActor* Hunter, APawn* Attacker, float Applied)
{
    if (!IsValid(Hunter) || !Hunter->HasAuthority() || !IsValid(Attacker) ||
        !FMath::IsFinite(Applied) || Applied <= 0.f || Hunter == Attacker ||
        Hunter->ActorHasTag(TEXT("PlayerAlly")) || Hunter->GetWorld() != Attacker->GetWorld()) return;
    Attacker = Cast<APawn>(MonsterTargeting::DamageRecipient(Attacker));
    if (!Attacker || !Attacker->IsPlayerControlled() || !MonsterTargeting::CanAcquireOpponent(Attacker)) return;
    const double Now = Hunter->GetWorld()->GetTimeSeconds();
    if (bUsesExposedScan && !ExposedFocus.IsValid()) NextReview = Now;
    AController* Controller = Attacker->GetController();
    int32 Oldest = 0;
    for (int32 I = 0; I < Entries.Num(); ++I)
    {
        FEntry& E = Entries[I];
        if (E.Pawn.Get() == Attacker && E.Controller.Get() == Controller)
        {
            E.Value = E.Decayed(Now) + Applied;
            E.At = Now;
            return;
        }
        if (!E.Pawn.IsValid() || !E.Controller.IsValid() || E.Controller.Get() == Controller ||
            E.Pawn->GetController() != E.Controller.Get() || Now - E.At >= Expiry)
        {
            Entries.RemoveAtSwap(I--,1,EAllowShrinking::No);
        }
    }
    if (Entries.Num() == FMonsterThreatScores::Capacity)
    {
        for (int32 I = 1; I < Entries.Num(); ++I)
            if (Entries[I].At < Entries[Oldest].At) Oldest = I;
        Entries.RemoveAtSwap(Oldest,1,EAllowShrinking::No);
    }
    if (Entries.Max() == 0) Entries.Reserve(FMonsterThreatScores::Capacity);
    Entries.Add(FEntry{Attacker,Controller,Now,Applied});
}

FMonsterThreatScores FMonsterThreatLedger::Snapshot(double Now)
{
    FMonsterThreatScores View;
    for (int32 I = Entries.Num()-1; I >= 0; --I)
    {
        const FEntry& E = Entries[I];
        APawn* P = E.Pawn.Get();
        const float Damage = E.Decayed(Now);
        if (Damage <= 0.f || !P || !E.Controller.IsValid() || P->GetController() != E.Controller.Get() ||
            !MonsterTargeting::CanAcquireOpponent(P))
        {
            Entries.RemoveAtSwap(I,1,EAllowShrinking::No);
            continue;
        }
        View.Players[View.Count++] = {P,Damage};
        View.Total += Damage;
    }
    return View;
}

APawn* FMonsterThreatLedger::BestAttacker(AActor* Hunter, TFunctionRef<bool(APawn*)> Eligible)
{
    if (Entries.IsEmpty() || !Hunter || !Hunter->HasAuthority()) return nullptr;
    const auto View = Snapshot(Hunter->GetWorld()->GetTimeSeconds());
    APawn* Best = nullptr;
    float Top = -1.f;
    for (int32 I = 0; I < View.Count; ++I)
    {
        APawn* P = View.Players[I].Pawn;
        const float Score = View.Score(P,Hunter->GetActorLocation());
        if ((Score > Top || (Score == Top && View.Prefer(P,Best))) && Eligible(P))
        { Best = P; Top = Score; }
    }
    return Best;
}

void FMonsterThreatLedger::Committed(double Now)
{
    HoldUntil = Now + SwitchHold;
}

APawn* FMonsterThreatLedger::SelectExposed(const AActor* Hunter,const FVector& Origin,float Range,
    TFunctionRef<bool(const FVector&)> Clear)
{
    if (!Hunter || !Hunter->HasAuthority()) return nullptr;
    const double Now = Hunter->GetWorld()->GetTimeSeconds();
    const double RadiusSq = FMath::Square(Range);
    bUsesExposedScan = true;
    APawn* Prior = ExposedFocus.Get();
    auto Reachable = [&](APawn* P)
    {
        if (!MonsterTargeting::CanAcquireOpponent(P)) return false;
        const FVector Point = MonsterTargeting::ContactBody(P)->GetActorLocation();
        return FVector::DistSquared(Origin,Point)<=RadiusSq && Clear(Point);
    };
    const bool Keep = Prior && Reachable(Prior);
    if (Keep && (Now<NextReview || Now<HoldUntil)) return Prior;
    if (!Prior && Now<NextReview) return nullptr;
    // Stationary casters recheck their firing lane, but do not overlap the
    // entire room on every frame of a long spell cooldown.
    NextReview = Now + (Keep ? .30 : .10);
    TArray<APawn*> Nearby;
    MonsterTargeting::GatherAreaOpponents(Hunter->GetWorld(),Origin,Range,Nearby);
    const auto Scores = Snapshot(Now);
    APawn* Best = Keep ? Prior : nullptr;
    float Top = Keep ? Scores.Score(Prior,Origin)+SwitchMargin : -1.f;
    double BestDistance = TNumericLimits<double>::Max();
    for (APawn* P : Nearby)
    {
        if (!IsValid(P) || P==Prior) continue;
        const float Points = Scores.Score(P,Origin);
        const double D = FVector::DistSquared(Origin,P->GetActorLocation());
        if (Points<Top || (Points==Top && (D>BestDistance || (D==BestDistance&&!Scores.Prefer(P,Best))))) continue;
        if (!Reachable(P)) continue;
        Best=P; Top=Points; BestDistance=D;
    }
    if (Best && Keep && Best!=Prior) Committed(Now);
    ExposedFocus=Best;
    return Best;
}

APawn* FMonsterThreatLedger::Challenger(AActor* Hunter, APawn* Current, bool Visible,
    TFunctionRef<bool(APawn*,bool)> Eligible)
{
    if (!Hunter || !Hunter->HasAuthority() || !IsValid(Current) || !Current->IsPlayerControlled()) return nullptr;
    UWorld* World = Hunter->GetWorld();
    const double Now = World->GetTimeSeconds();
    if (Now < NextReview || Now < HoldUntil || World->GetNumPlayerControllers() < 2) return nullptr;
    TRACE_CPUPROFILER_EVENT_SCOPE(MonsterAI_ThreatSelection);
    // Phased knowledge service normally drives this. Repeated hits and tree
    // restarts cannot force another player scan inside this window.
    NextReview = Now + .25 + double(Hunter->GetUniqueID()%11)*.005;
    const auto View = Snapshot(Now);
    const FVector Origin = Hunter->GetActorLocation();
    const float Required = View.Score(Current,Origin) * (Visible ? 1.f : .5f) + SwitchMargin;
    struct FChoice { APawn* Player; float Score; };
    TArray<FChoice,TInlineAllocator<FMonsterThreatScores::Capacity>> Ranked;
    for (auto It = World->GetPlayerControllerIterator(); It; ++It)
    {
        const APlayerController* PC = It->Get();
        APawn* P = PC ? PC->GetPawn().Get() : nullptr;
        if (!IsValid(P) || P == Current) continue;
        const float Score = View.Score(P,Origin);
        if (Score >= Required) Ranked.Add({P,Score});
    }
    Ranked.Sort([](const FChoice& A,const FChoice& B)
    {
        return A.Score == B.Score ? FMonsterThreatScores::Prefer(A.Player,B.Player) : A.Score > B.Score;
    });
    for (const FChoice& Pick : Ranked)
    {
        if (!MonsterTargeting::CanAcquireOpponent(Pick.Player)) continue;
        if (!AdmitChallenger(World,Now))
        {
            // Different retry times keep a large spawn wave from retrying in lockstep.
            NextReview=Now+.02+double((Hunter->GetUniqueID()*2654435761u+uint32(GFrameCounter)*2246822519u)>>24)*(.135/256.);
            return nullptr;
        }
        if (!Eligible(Pick.Player,View.DamageOf(Pick.Player)>0.f)) continue;
        Committed(Now);
        return Pick.Player;
    }
    return nullptr;
}
