#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "LanternMinerProjectile.generated.h"

class APawn;
class UAudioComponent;
class UDynamicMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UPointLightComponent;
class USoundBase;
class UStaticMeshComponent;

USTRUCT(BlueprintType)
struct FLanternBurnSettings
{
    GENERATED_BODY()
    UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(ClampMin="0")) float Damage = 16.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(ClampMin="0.1", Units="s")) float Interval = 0.5f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(ClampMin="0.5", Units="s")) float Duration = 4.0f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(ClampMin="40", Units="cm")) float Radius = 210.f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(ClampMin="0", Units="s")) float SpreadSeconds = 0.30f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite, meta=(ClampMin="0", Units="s")) float FadeSeconds = 0.60f;
    UPROPERTY(EditAnywhere, BlueprintReadWrite) int32 ShapeSeed = 0;
};

/** Ground-conforming burning kerosene fire zone spawned when a thrown miner oil lantern shatters. */
UCLASS()
class FPSGAME_API ALanternBurnZone : public AActor
{
    GENERATED_BODY()
public:
    ALanternBurnZone();
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
    void InitializeFrom(APawn* Source, const FLanternBurnSettings& Settings);
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="BurnZone") TObjectPtr<UDynamicMeshComponent> Surface;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="BurnZone") TObjectPtr<UPointLightComponent> FireLight;
    UPROPERTY(EditDefaultsOnly, Category="BurnZone") TObjectPtr<UMaterialInterface> BurnMaterial;
    UPROPERTY(EditDefaultsOnly, Category="BurnZone") TObjectPtr<USoundBase> BurnLoopSound;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="BurnZone", Replicated) int32 Seed = 0;

private:
    struct FGroundTriangle
    {
        FVector A, B, C;
        FVector Coverage;
        FVector Arrival;
    };
    TArray<FGroundTriangle> GroundTriangles;
    UPROPERTY(Replicated) FLanternBurnSettings Tuning;
    UPROPERTY(Replicated) double NetworkStartTime = 0.0;
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> FlameMat;
    UPROPERTY(Transient) TObjectPtr<UAudioComponent> BurnAudio;

    TWeakObjectPtr<AController> DamageInstigator;
    TWeakObjectPtr<APawn> SourcePawn;
    FName SourceFaction;
    uint8 SourceTeam = 255;
    double StartTime = 0.0;
    float QueryRadius = 210.f;
    int32 DamagePulses = 0;
    bool bAudioFadingOut = false;
    FTimerHandle DamageTimer;

    bool BuildFootprint();
    bool TraceGround(FVector LocalXY, FVector& Ground, FVector& Normal) const;
    float GetSpreadProgress(float Age) const;
    bool TouchesGround(const APawn* Target, float Spread) const;
    bool IsHostile(const APawn* Target) const;
    void PulseDamage();
};

/** Spinning parabolic kerosene hurricane lantern thrown by ALanternMinerZombie. */
UCLASS()
class FPSGAME_API ALanternMinerProjectile : public AActor
{
    GENERATED_BODY()
public:
    ALanternMinerProjectile();
    void Launch(APawn* Source, const FVector& Destination, float InBurnDamage, float InBurnRadius, float InBurnDuration);
    virtual void Tick(float DeltaSeconds) override;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Projectile") TObjectPtr<UStaticMeshComponent> LanternMesh;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Projectile") TObjectPtr<UPointLightComponent> FlightLight;
    UPROPERTY(EditDefaultsOnly, Category="Projectile") TObjectPtr<USoundBase> ShatterSound;

private:
    void ExplodeAt(const FVector& GroundPoint, const FVector& GroundNormal);
    UFUNCTION(NetMulticast, Unreliable) void MulticastShatter(FVector_NetQuantize Point);

    TWeakObjectPtr<APawn> Shooter;
    FVector Origin = FVector::ZeroVector;
    FVector Goal = FVector::ZeroVector;
    FQuat InitialRotation = FQuat::Identity;
    FVector SpinAxis = FVector::RightVector;
    float Age = 0.f;
    float FlightSeconds = 1.25f;
    float ArcHeight = 160.f;
    float BurnDamage = 16.f;
    float BurnRadius = 210.f;
    float BurnDuration = 4.0f;
    bool bLaunched = false;
};
