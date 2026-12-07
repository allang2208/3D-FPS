#pragma once
#include "CoreMinimal.h"
#include "GameFramework/SaveGame.h"
#include "../FPSWeatherManager.h"
#include "HillsNightRaidSave.generated.h"

USTRUCT()
struct FHillsSavedRaider
{
    GENERATED_BODY()
    UPROPERTY() FName Kind=TEXT("nurse");
    UPROPERTY() int32 OriginSerial=MIN_int32;
    UPROPERTY() int32 LoadoutSeed=0;
    UPROPERTY() FTransform Transform;
    UPROPERTY() float Health=0.f;
    // Only nonzero for a saved survivor still waiting for a clear landing.
    UPROPERTY() int32 RestoreFailures=0;
};

/** Separate WorldId-keyed sidecar: never rewrites terrain, seed or construction saves. */
UCLASS()
class UHillsNightRaidSave : public USaveGame
{
    GENERATED_BODY()
public:
    // A v1 archive can omit Version when it matches its class default.
    static constexpr int32 CurrentVersion = 5;
    UPROPERTY() int32 Version=1;
    UPROPERTY() FGuid WorldId;
    UPROPERTY() int32 Seed=0;
    UPROPERTY() FFPSWeatherNetworkState Weather;
    UPROPERTY() bool Night=false;
    UPROPERTY() int32 NightSerial=MIN_int32;
    UPROPERTY() int32 Spawned=0;
    UPROPERTY() int32 NormalSpawned=0;
    UPROPERTY() uint32 NormalDraw=0;
    UPROPERTY() int32 WaveRemaining=0;
    UPROPERTY() int32 NormalKills=0;
    UPROPERTY() int32 EliteKills=0;
    UPROPERTY() int32 PendingElites=0;
    UPROPERTY() uint32 EliteDraw=0;
    UPROPERTY() FName LastEliteSpawned=NAME_None;
    UPROPERTY() uint32 LordDraw=0;
    UPROPERTY() FName LastLordSpawned=NAME_None;
    UPROPERTY() bool bLordSpawned=false;
    UPROPERTY() bool bLordKilled=false;
    UPROPERTY() int32 RandomSeed=0;
    UPROPERTY() float ShrineHealth=1800.f;
    UPROPERTY() float ShrineMaximum=1800.f;
    UPROPERTY() bool PortalActive=false;
    UPROPERTY() bool SiteChosen=false;
    UPROPERTY() FVector PortalSite=FVector::ZeroVector;
    UPROPERTY() FRotator PortalFacing=FRotator::ZeroRotator;
    UPROPERTY() double PortalAge=0.;
    UPROPERTY() double SpawnDelay=0.;
    UPROPERTY() double WaveDelay=0.;
    UPROPERTY() double PortalDelay=0.;
    UPROPERTY() TArray<FHillsSavedRaider> Raiders;
    // Survivors with no usable landing are retained off-map until the next night.
    UPROPERTY() TArray<FHillsSavedRaider> DeferredRaiders;
};
