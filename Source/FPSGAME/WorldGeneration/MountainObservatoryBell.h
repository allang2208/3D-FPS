#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Engine/NetSerialization.h"
#include "MountainObservatoryBell.generated.h"

class AFPSWeatherManager;
class USceneComponent;
class UStaticMesh;
class UStaticMeshComponent;
class USoundBase;
class USoundAttenuation;
struct FStreamableHandle;

/**
 * Interactive physically swinging bronze belfry bell for the Mountain-Top Observatory.
 *
 * - Pivots cleanly from the belfry cross-beam with a 2-axis damped harmonic pendulum solver.
 * - Responds to all player weapon attacks (melee, bow, firearm, shield bash, spells) with
 *   directional swinging impulse + resonant 3D bronze tower bell chime (replicated to all clients).
 * - Automatically tolls the hour (1..12 swinging strikes) whenever AFPSWeatherManager crosses
 *   an integer in-game hour (audible across summit and forest village below).
 * - Zero idle Tick cost (Tick disabled while at rest) and dedicated-server safe (zero audio on DS).
 */
UCLASS(Blueprintable)
class FPSGAME_API AMountainObservatoryBell : public AActor
{
    GENERATED_BODY()

public:
    AMountainObservatoryBell();

    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void Tick(float DeltaSeconds) override;
    virtual float TakeDamage(float DamageAmount, const FDamageEvent& DamageEvent, AController* EventInstigator, AActor* DamageCauser) override;

    /** Assign the bronze bell static mesh scaled so its top headstock rests cleanly at Z = 0 under the beam. */
    UFUNCTION(BlueprintCallable, Category = "Observatory|Bell")
    void ConfigureBellMesh(UStaticMesh* InBellMesh, float TargetHeightCm = 118.0f);

    /** Server-authoritative directional strike & chime broadcast (called by attacks, RPCs, or hourly timer). */
    UFUNCTION(BlueprintCallable, Category = "Observatory|Bell")
    void ServerStrikeBell(FVector StrikeDirection, float Strength = 1.0f, bool bHourlyToll = false);

    /** Universal hook for world-impact pipelines (firearms, Kukri, Shield Bash, Arrows, Spells). */
    static bool NotifyWorldImpact(const FHitResult& Hit, const FVector& StrikeDirection, float Strength = 1.0f);

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Observatory|Bell")
    TObjectPtr<USceneComponent> BeamPivotRoot;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Observatory|Bell")
    TObjectPtr<USceneComponent> SwingingYoke;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Observatory|Bell")
    TObjectPtr<UStaticMeshComponent> BellMesh;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Observatory|Bell|Audio")
    TSoftObjectPtr<USoundBase> BellTollSoundA;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Observatory|Bell|Audio")
    TSoftObjectPtr<USoundBase> BellTollSoundB;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Observatory|Bell|Audio")
    TSoftObjectPtr<USoundAttenuation> BellAttenuation;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Observatory|Bell|Physics", meta = (ClampMin = "10.0", ClampMax = "60.0"))
    float MaxSwingAngleDeg = 42.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Observatory|Bell|Physics", meta = (ClampMin = "0.2", ClampMax = "5.0"))
    float EffectivePendulumLengthM = 1.15f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Observatory|Bell|Physics", meta = (ClampMin = "0.05", ClampMax = "3.0"))
    float SwingDamping = 0.48f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Observatory|Bell|Clock")
    bool bEnableHourlyChime = true;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Observatory|Bell|Clock", meta = (ClampMin = "0.5", ClampMax = "5.0"))
    float HourlyTollIntervalSeconds = 1.95f;

protected:
    UFUNCTION(NetMulticast, Unreliable)
    void MulticastStrikeBell(FVector_NetQuantizeNormal StrikeDirection, float Strength, bool bHourlyToll);

    void ApplyLocalSwingAndAudio(const FVector& StrikeDirection, float Strength, bool bHourlyToll);
    void PollWeatherClock();
    void DispatchNextHourlyToll();
    AFPSWeatherManager* ResolveWeatherManager();

private:
    // 2-axis local pendulum state: X = Roll (Y-swing), Y = Pitch (X-swing)
    FVector2D SwingAngleDeg = FVector2D::ZeroVector;
    FVector2D SwingVelDegPerSec = FVector2D::ZeroVector;

    double LastStrikeWorldTime = -10.0;
    int32 TollParity = 0;
    int32 LastTrackedHour = INDEX_NONE;
    int32 RemainingHourlyTolls = 0;
    float NextHourlyTollCountdown = 0.0f;
    bool bHourlySwingSign = true;

    TWeakObjectPtr<AFPSWeatherManager> CachedWeather;
    FTimerHandle ClockPollTimer;
    TSharedPtr<FStreamableHandle> AudioLoadHandle;
};
