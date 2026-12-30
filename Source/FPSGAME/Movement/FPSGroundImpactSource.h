#pragma once
#include "CoreMinimal.h"
#include "GameFramework/RootMotionSource.h"
#include "FPSGroundImpactSource.generated.h"

// A short, swept push with a server-owned segment. The base move-to
// serializer carries both endpoints through native saved-move corrections.
USTRUCT()
struct FRootMotionSource_FPSGroundImpact : public FRootMotionSource_MoveToForce
{
    GENERATED_BODY()
    FRootMotionSource_FPSGroundImpact();
    UPROPERTY() double ServerStart=0.;
    virtual bool Matches(const FRootMotionSource* Other) const override;
    virtual bool UpdateStateFrom(const FRootMotionSource* Other,bool SimulatedCatchup=false) override;
    virtual bool NetSerialize(FArchive& Ar,UPackageMap* Map,bool& Success) override;
    virtual FRootMotionSource* Clone() const override {return new FRootMotionSource_FPSGroundImpact(*this);}
    virtual UScriptStruct* GetScriptStruct() const override {return StaticStruct();}
    virtual void PrepareRootMotion(float SimulationTime,float MovementTickTime,
        const ACharacter& Character,const UCharacterMovementComponent& MoveComponent) override;
};

template<> struct TStructOpsTypeTraits<FRootMotionSource_FPSGroundImpact> : TStructOpsTypeTraitsBase2<FRootMotionSource_FPSGroundImpact>
{
    enum { WithNetSerializer=true,WithCopy=true };
};
