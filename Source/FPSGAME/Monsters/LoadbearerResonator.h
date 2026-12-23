#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "LoadbearerResonator.generated.h"

class ALoadbearerLord;
class UStaticMeshComponent;

// One network identity per channel. Delayed player hits on a retired
// monolith cannot be redirected to the boss or to a later channel.
UCLASS(NotBlueprintable,Transient)
class FPSGAME_API ALoadbearerResonator final : public AActor
{
    GENERATED_BODY()
public:
    ALoadbearerResonator();
    virtual float TakeDamage(float Damage,const FDamageEvent& Event,AController* Source,AActor* Causer) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
private:
    friend class ALoadbearerLord;
    UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Surface;
    UPROPERTY(Replicated) float Health=0.f;
    UPROPERTY(Replicated) float Maximum=0.f;
    UPROPERTY(Replicated) double HitTime=-1.;
    UPROPERTY(Replicated) uint16 CastId=0;
};
