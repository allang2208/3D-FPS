#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "../Combat/CoreCombatFormula.h"
#include "VillageArtisanVitalsComponent.generated.h"

class APawn;
class UDamageType;

UCLASS()
class FPSGAME_API UVillageArtisanVitalsComponent : public UActorComponent
{
    GENERATED_BODY()
public:
    UVillageArtisanVitalsComponent();
    bool IsDowned() const { return Health <= 0.f; }
    const CoreCombatFormula::Attributes& Attributes() const;
    float MaxHealth() const;
    float GetHealth() const { return Health; }
    float WeaponDamage() const;
    float ReceiveMonsterDamage(float Amount, const UDamageType* Type, AController* Instigator, AActor* Causer);
    bool ReviveFromFirstAid(APawn* Rescuer);
    /** Authority helper for tutorial encounters: starts or puts the artisan directly into the downed help state. */
    void ForceDownedForTutorial();
    DECLARE_MULTICAST_DELEGATE_OneParam(FOnRevivedFromFirstAid, APawn*);
    FOnRevivedFromFirstAid OnRevivedFromFirstAid;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& Out) const override;

protected:
    virtual void BeginPlay() override;
private:
    UPROPERTY(VisibleInstanceOnly, ReplicatedUsing=OnRep_Health) float Health = 100.f;
    bool bStartDownedForTutorial = false;
    UFUNCTION() void OnRep_Health(float Previous);
    void SetHealth(float NewHealth);
};
