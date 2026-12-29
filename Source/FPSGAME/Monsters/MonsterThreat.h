#pragma once

#include "CoreMinimal.h"

class APawn;
class AController;

// Short-lived, stack-only view. No actor or player identifiers are sent over
// the wire. Evaluate once per decision, never from a sort comparator.
struct FMonsterThreatScores
{
    static constexpr int32 Capacity = 4; // AFPSNetGameMode::MaxPlayers
    struct FPlayer { APawn* Pawn = nullptr; float Damage = 0.f; };
    FPlayer Players[Capacity];
    int32 Count = 0;
    float Total = 0.f;

    float DamageOf(const APawn* Pawn) const;
    float Score(const APawn* Pawn, const FVector& Origin) const;
    static float Points(float Damage, float TotalDamage, float DistanceCM);
    static bool Prefer(const APawn* A, const APawn* B);
};

// Server-only and encounter-local. No ticking, timers, replicated properties
// or allocations for a monster which has never taken player damage.
struct FMonsterThreatLedger
{
    static constexpr float HalfLife = 4.f;
    static constexpr float Expiry = 12.f;
    static constexpr float SwitchMargin = 10.f;
    static constexpr double SwitchHold = 1.5;

    void Record(AActor* Hunter, APawn* Attacker, float Applied);
    void Reset();
    FMonsterThreatScores Snapshot(double Now);
    APawn* BestAttacker(AActor* Hunter, TFunctionRef<bool(APawn*)> Eligible);
    // Caller supplies its own FOV, line of sight, encounter and ability gates.
    APawn* Challenger(AActor* Hunter, APawn* Current, bool Visible,
        TFunctionRef<bool(APawn*,bool)> Eligible);
    APawn* SelectExposed(const AActor* Hunter,const FVector& Origin,float Range,
        TFunctionRef<bool(const FVector&)> Clear);
    void Committed(double Now);
    bool CanSwitch(double Now) const { return Now >= HoldUntil; }
    bool HasDamage() const { return !Entries.IsEmpty(); }
private:
    struct FEntry
    {
        TWeakObjectPtr<APawn> Pawn;
        TWeakObjectPtr<AController> Controller;
        double At = 0.;
        float Value = 0.f;
        float Decayed(double Now) const;
    };
    TArray<FEntry> Entries;
    TWeakObjectPtr<APawn> ExposedFocus;
    bool bUsesExposedScan = false;
    double NextReview = 0.;
    double HoldUntil = 0.;
};
