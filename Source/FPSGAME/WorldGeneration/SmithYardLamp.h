#pragma once

#include "../Building/BronzeTorch.h"
#include "SmithYardLamp.generated.h"

class UMaterialInstanceDynamic;

/** Village shop lantern. Local origin is the wall plate, local +X points into the lit bay. */
UCLASS()
class FPSGAME_API AVillageShopChainLamp : public ABronzeTorch
{
    GENERATED_BODY()

public:
    AVillageShopChainLamp();
    virtual void Tick(float DeltaSeconds) override;
    void SetDaytimeWickScale(float Scale);
    static const FName AlwaysLit;
    static const FName Unlit;

protected:
    virtual void BeginPlay() override;
    virtual void GetClockStaggerBounds(float& OutDuskMin, float& OutDuskMax, float& OutDawnMin, float& OutDawnMax) const override;

private:
    void UpdateWick();
    void UpdateWetSpecular(bool bForce = false);
    void ApplyFalloffProfile(bool bNatural, bool bExteriorSconce);
    UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> Wick;
    float LastIgnition = -1.f;
    float DaytimeWickScale = 1.f;
    float LastAppliedWick = -1.f;
    float LastWetSpecular = -1.f;
    double NextWetSpecularAt = -1.;
    int32 LastNaturalFalloffCvar = -1;
    float LastShopWallLampRadiusCm = -1.f;
};
