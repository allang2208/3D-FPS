#pragma once
#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "ExplosiveWarningSubsystem.generated.h"

class AActor;
class ABellowSacProjectile;
class APlayerController;

enum class EExplosiveThreatKind : uint8
{
    Sac = 0,
    Bomb = 1,
    SelfDestruct = 2
};

struct FExplosiveWarning
{
    TWeakObjectPtr<AActor> ThreatActor;
    TWeakObjectPtr<ABellowSacProjectile> Projectile;
    FVector WorldLocation = FVector::ZeroVector;
    EExplosiveThreatKind Kind = EExplosiveThreatKind::Sac;
    float BlastRadius = 140.f;
    float FuseRemaining = 0.f;
    float FuseProgress = 0.f;
    float Distance = 0.f;
    bool bArmed = false;
    bool bExposed = false;
    bool bHighUrgency = false;
};

/** Local presentation registry for explosive threats (BellowSac, Demolisher dynamite & self-destruct). Damage stays on actors. */
UCLASS()
class FPSGAME_API UExplosiveWarningSubsystem : public UTickableWorldSubsystem
{
    GENERATED_BODY()
public:
    void Register(ABellowSacProjectile* Projectile);
    void Unregister(ABellowSacProjectile* Projectile);
    void RegisterThreat(AActor* ThreatActor);
    void UnregisterThreat(AActor* ThreatActor);
    const TArray<FExplosiveWarning>& ForPlayer(const APlayerController* Player) const;
    virtual void Tick(float DeltaTime) override;
    virtual bool IsTickable() const override { return Projectiles.Num() > 0 || Threats.Num() > 0; }
    virtual TStatId GetStatId() const override;
    virtual void Deinitialize() override;
protected:
    virtual bool DoesSupportWorldType(EWorldType::Type Type) const override;
private:
    TArray<TWeakObjectPtr<ABellowSacProjectile>> Projectiles;
    TArray<TWeakObjectPtr<AActor>> Threats;
    TMap<TWeakObjectPtr<const APlayerController>, TArray<FExplosiveWarning>> Views;
    float UntilRefresh = 0.f;
};
