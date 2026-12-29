#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ViperVenomCloud.generated.h"

class UNiagaraComponent;
struct FColdSteelSkillShot;
struct FStreamableHandle;

// TakeDamage can clear status components, tear down the root and destroy the victim.
// A stack-local capture keeps concurrent pellets and different weapons independent.
struct FViperVenomContact
{
    FViperVenomContact(AActor* Shooter, const FHitResult& Hit, const FColdSteelSkillShot& Shot);
    void Resolve(AActor* Shooter, bool bContact, bool bKilled) const;

private:
    TWeakObjectPtr<AActor> Victim;
    FVector Center=FVector::ZeroVector;
    int32 InheritedStacks=-1;
};

UCLASS(NotBlueprintable,Transient)
class FPSGAME_API AViperVenomCloud final : public AActor
{
    GENERATED_BODY()
public:
    AViperVenomCloud();
    static void Release(AActor* Source, const FVector& Center, int32 Layers);
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
    // The layer count and exposure ledger never leave the server.
    int32 Transfer=0;
    TSet<TWeakObjectPtr<AActor>> Exposed;
    FTimerHandle ExposureTimer, BurstTimer, VisualExpiryTimer;
    UPROPERTY(Replicated) double ExpiresAt=0.;
    UPROPERTY(Transient) TObjectPtr<UNiagaraComponent> Mist;
    TSharedPtr<FStreamableHandle> PendingMist;

    void Expose();
    void StartMist();
    void SustainMist();
    void StopMist();
};
