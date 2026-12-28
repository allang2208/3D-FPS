#include "M1911SplitBoltComponent.h"
#include "FPSSplitBoltTrailSubsystem.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"

UM1911SplitBoltComponent::UM1911SplitBoltComponent()
{
    SetIsReplicatedByDefault(true);
    PrimaryComponentTick.bCanEverTick = false;
    PrimaryComponentTick.bStartWithTickEnabled = false;
}

bool UM1911SplitBoltComponent::TryClaimOnHitRollAuthority(const FString& InstanceId, uint32 FireSequence)
{
    if (!GetOwner() || !GetOwner()->HasAuthority())
        return false;
    if (FireSequence == 0)
        return true;

    for (const auto& Entry : ClaimedHitRolls)
    {
        if (Entry.Value == FireSequence && Entry.Key == InstanceId)
            return false;
    }

    constexpr int32 MaxHistory = 24;
    if (ClaimedHitRolls.Num() < MaxHistory)
    {
        ClaimedHitRolls.Emplace(InstanceId, FireSequence);
    }
    else
    {
        ClaimedHitRolls[NextClaimedSlot] = TPair<FString, uint32>(InstanceId, FireSequence);
        NextClaimedSlot = (NextClaimedSlot + 1) % MaxHistory;
    }
    return true;
}

void UM1911SplitBoltComponent::NotifyLaunchAuthority(int32 TrailId, const FVector& Muzzle, const FVector& Direction)
{
    UWorld* World = GetWorld();
    if (!World || !GetOwner() || !GetOwner()->HasAuthority())
        return;

    const FVector SafeDir = Direction.GetSafeNormal(SMALL_NUMBER, FVector::ForwardVector);
    if (World->GetNetMode() == NM_Standalone)
    {
        if (auto* FX = World->GetSubsystem<UFPSSplitBoltTrailSubsystem>())
            FX->SpawnLaunchFlash(Muzzle, SafeDir, GetOwner());
        return;
    }

    MulticastSplitBoltLaunch(TrailId, FVector_NetQuantize10(Muzzle), FVector_NetQuantizeNormal(SafeDir));
}

void UM1911SplitBoltComponent::NotifyArcCompletedAuthority(int32 TrailId, const TArray<FVector>& RawPoints,
    const FVector& ImpactNormal, bool bHitTarget, float FlightSpeedCM)
{
    UWorld* World = GetWorld();
    if (!World || !GetOwner() || !GetOwner()->HasAuthority() || RawPoints.Num() < 2)
        return;
    // Standalone renders the curved arc live in real time; no multicast needed.
    if (World->GetNetMode() == NM_Standalone)
        return;

    // Decimate smoothly to <= 22 quantized waypoints (~260 bytes) preserving exact start, curve & end.
    constexpr int32 MaxNetPoints = 22;
    TArray<FVector_NetQuantize10> NetPoints;
    if (RawPoints.Num() <= MaxNetPoints)
    {
        NetPoints.Reserve(RawPoints.Num());
        for (const FVector& P : RawPoints)
            NetPoints.Emplace(P);
    }
    else
    {
        NetPoints.Reserve(MaxNetPoints);
        const int32 LastIdx = RawPoints.Num() - 1;
        for (int32 K = 0; K < MaxNetPoints; ++K)
        {
            const int32 Idx = (K == MaxNetPoints - 1)
                ? LastIdx
                : FMath::RoundToInt((static_cast<float>(K) / static_cast<float>(MaxNetPoints - 1)) * LastIdx);
            NetPoints.Emplace(RawPoints[FMath::Clamp(Idx, 0, LastIdx)]);
        }
    }

    const FVector SafeNormal = ImpactNormal.GetSafeNormal(SMALL_NUMBER, FVector::UpVector);
    MulticastSplitBoltArc(TrailId, NetPoints, FVector_NetQuantizeNormal(SafeNormal), bHitTarget, FlightSpeedCM);
}

void UM1911SplitBoltComponent::MulticastSplitBoltLaunch_Implementation(int32 TrailId,
    FVector_NetQuantize10 Muzzle, FVector_NetQuantizeNormal Direction)
{
    UWorld* World = GetWorld();
    if (!World || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
        return;
    if (const UGameInstance* GI = World->GetGameInstance(); GI && GI->IsDedicatedServerInstance())
        return;
    if (auto* FX = World->GetSubsystem<UFPSSplitBoltTrailSubsystem>())
        FX->SpawnLaunchFlash(FVector(Muzzle), FVector(Direction), GetOwner());
}

void UM1911SplitBoltComponent::MulticastSplitBoltArc_Implementation(int32 TrailId,
    const TArray<FVector_NetQuantize10>& Points, FVector_NetQuantizeNormal ImpactNormal,
    bool bHitTarget, float FlightSpeedCM)
{
    UWorld* World = GetWorld();
    if (!World || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer() || Points.Num() < 2)
        return;
    if (const UGameInstance* GI = World->GetGameInstance(); GI && GI->IsDedicatedServerInstance())
        return;
    TArray<FVector> Decoded;
    Decoded.Reserve(Points.Num());
    for (const FVector_NetQuantize10& P : Points)
        Decoded.Add(FVector(P));
    if (auto* FX = World->GetSubsystem<UFPSSplitBoltTrailSubsystem>())
        FX->PlayReplicatedArc(this, TrailId, Decoded, FVector(ImpactNormal), bHitTarget, FlightSpeedCM);
}
