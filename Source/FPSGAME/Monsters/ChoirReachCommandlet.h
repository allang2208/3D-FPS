#pragma once

#include "Commandlets/Commandlet.h"
#include "ChoirReachCommandlet.generated.h"

/** Opt-in range and contact checks in a transient physics world. */
UCLASS()
class UChoirReachCommandlet : public UCommandlet
{
    GENERATED_BODY()
public:
    virtual int32 Main(const FString& Params) override;
private:
    int32 ReadBossAssets();
    UFUNCTION()
    void RecordDamage(AActor* Victim, float Damage, const UDamageType* Type, AController* Instigator, AActor* Causer);
    int32 Hits=0;
    float Total=0.f;
};
