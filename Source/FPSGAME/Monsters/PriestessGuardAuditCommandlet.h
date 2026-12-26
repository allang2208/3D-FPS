#pragma once
#include "Commandlets/Commandlet.h"
#include "PriestessGuardAuditCommandlet.generated.h"

/** Explicit command-line audit. No project map, user save, interactive controller or network port. */
UCLASS()
class UPriestessGuardAuditCommandlet : public UCommandlet
{
    GENERATED_BODY()
public:
    virtual int32 Main(const FString& Params) override;
private:
    int32 Backpedal(const FString& Params);
    UFUNCTION()
    void Received(AActor* Victim, float Damage, const UDamageType* Type, AController* By, AActor* Causer);
    TMap<AActor*,int32> Hits;
};
