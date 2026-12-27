#pragma once
#include "Commandlets/Commandlet.h"
#include "ChoirCourtCommandlet.generated.h"

UCLASS()
class UChoirCourtCommandlet : public UCommandlet
{
    GENERATED_BODY()
public:
    virtual int32 Main(const FString& Params) override;
private:
    UFUNCTION() void OnContact(AActor* Victim,float Damage,const UDamageType* Type,AController* By,AActor* Causer);
    int32 HitCount=0;
    float Loss=0;
    int32 Frame=0;
    int32 FirstHit=-1;
};
