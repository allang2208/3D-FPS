#pragma once

#include "CoreMinimal.h"
#include "TownEnergyRoster.generated.h"

// Positions are presentation only. Placed objects keep their build GUID, generated
// sections use the generation's stable section number in a separate namespace.
USTRUCT()
struct FTownCircuit
{
    GENERATED_BODY()
    UPROPERTY() FGuid Id;
    UPROPERTY() int32 Serial=0;
    UPROPERTY() int32 X=0;
    UPROPERTY() int32 Y=0;
    UPROPERTY() uint8 Group=0;
    UPROPERTY() uint8 Side=0;
    UPROPERTY() uint8 Feed=0;
    UPROPERTY() bool bStone=false;
    bool operator==(const FTownCircuit&) const = default;
};

USTRUCT()
struct FTownGrid
{
    GENERATED_BODY()
    UPROPERTY() uint32 Revision=0;
    UPROPERTY() int32 Tier=0;
    UPROPERTY() int32 Shops=0;
    UPROPERTY() bool bManual=false;
    UPROPERTY() bool bOffline=false;
    UPROPERTY() TArray<FTownCircuit> Rows;
    bool operator==(const FTownGrid&) const = default;
    int32 Fixed() const;
    int32 Available() const;
    TArray<uint8> Automatic(int32 PreviewTier=0) const;
};

class AVillageDefenseSection;
namespace TownEnergy
{
    enum EFeed : uint8 { Waiting=0, Supplied=1, Disabled=2 };
    FGuid CircuitId(const AVillageDefenseSection* Device);
}
