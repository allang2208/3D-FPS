#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "TurretShotBudget.generated.h"

/** Separate outgoing and local presentation limits. No tick and no gameplay decisions. */
UCLASS()
class UTurretShotBudget final : public UWorldSubsystem
{
    GENERATED_BODY()
public:
    enum : uint8 { Path=1, Flash=2, Smoke=4 };
    bool SendCue(double Now,uint32 Phase,bool bPriority);
    uint8 Plan(const FVector& Muzzle,const FVector& Direction,float RangeCM,uint32 Phase,bool bSpecial);
    bool TakeSlot(bool bSpecial);
    bool HasRoom(bool bSpecial) const {return Live<(bSpecial?MaxLive:NormalLimit);}
    void ReturnSlot();

private:
    static constexpr int32 MaxLive=96;
    static constexpr int32 NormalLimit=80;
    int32 Live=0;
    uint64 Frame=MAX_uint64;
    FVector Eye=FVector::ZeroVector,Forward=FVector::ZeroVector;
    int32 Starts=0,Flashes=0,Smokes=0;
    int32 Demand=0;
    uint32 Turn=0;
    double SendWindow=-1.;
    int32 Requests=0,SendStride=1;
    float RecentPeak=0.f;
    double LastTime=-1.;
    float Tokens=24.f;
};
