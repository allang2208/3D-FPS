#pragma once
#include "CoreMinimal.h"
#include "GameFramework/SaveGame.h"
#include "Subsystems/WorldSubsystem.h"
#include "../UI/ColdSteelItemInstance.h"
#include "VillageSiegeUpgrades.h"
#include "VillageDefenseState.generated.h"

class APawn;

/** Stored before touching the wallet. The profile receipt decides whether to replay the repair. */
USTRUCT()
struct FVillagePendingRepair
{
    GENERATED_BODY()
    UPROPERTY() int32 Section=INDEX_NONE;
    UPROPERTY() FGuid PlacedId;
    UPROPERTY() FString PlayerSlot;
    UPROPERTY() int64 ProfileRevision=0;
    UPROPERTY() bool bGuest=false;
    UPROPERTY() int32 UpgradeIndex=INDEX_NONE;
    UPROPERTY() int32 NewCoreTier=0;
    UPROPERTY() float NewCoreHealth=0.f;
    UPROPERTY() bool bUseCrystalBlock=false;
    bool IsPending() const { return Section!=INDEX_NONE || UpgradeIndex!=INDEX_NONE || NewCoreTier>0; }
};

UCLASS()
class UVillageDefenseSave : public USaveGame
{
    GENERATED_BODY()
public:
    UPROPERTY() FGuid WorldId;
    UPROPERTY() int32 Version=3;
    UPROPERTY() FGuid Generation;
    UPROPERTY() TMap<int32,float> DamagedSections;
    UPROPERTY() TMap<FGuid,float> DamagedPlacedSections;
    UPROPERTY() FVillagePendingRepair PendingRepair;
    UPROPERTY() int32 CoreTier=1;
    UPROPERTY() float CoreHealth=-1.f;
    UPROPERTY() bool bManualGrid=false;
    UPROPERTY() TMap<FGuid,uint8> GridChoices;
    UPROPERTY() TMap<FGuid,int32> GridSerials;
    UPROPERTY() TArray<int32> LastGridSerial;
    UPROPERTY() uint16 SiegeRanks=0;
    UPROPERTY() uint64 SiegeRanksV2=0;
    UPROPERTY() uint64 SiegeRanksExtra=0;
    UPROPERTY() uint8 OilDrawRank=0;
    VillageSiegeUpgrades::FRanks WorkshopRanks() const {return {SiegeRanksV2,SiegeRanksExtra,OilDrawRank};}
    UPROPERTY() TMap<FGuid, FColdSteelItem> SmartTurretWeapons;
};

UCLASS()
class UVillageDefenseState : public UWorldSubsystem
{
    GENERATED_BODY()
public:
    VillageSiegeUpgrades::FRanks SelectGeneration(const FGuid& Id,const FGuid& Generation);
    float Restore(const FGuid& Id,int32 Section,float Default,const FGuid& PlacedId={});
    void Record(const FGuid& Id,int32 Section,float Health,const FGuid& PlacedId={});
    bool LoadTurretWeapon(const FGuid& Id,const FGuid& PlacedId,FColdSteelItem& OutItem);
    void SaveTurretWeapon(const FGuid& Id,const FGuid& PlacedId,const FColdSteelItem& Item);
    void ClearTurretWeapon(const FGuid& Id,const FGuid& PlacedId);
    bool PurchaseRepair(const FGuid& Id,int32 Section,APawn* Payer,int32 Cost,FText& Failure,const FGuid& PlacedId={},float ExpectedHealth=0.f);
    double OilReadyTime(const FGuid& PlacedId) const {return OilReadyTimes.FindRef(PlacedId);}
    void SetOilReadyTime(const FGuid& PlacedId,double ReadyAt){if(PlacedId.IsValid())OilReadyTimes.Add(PlacedId,ReadyAt);}
    bool PurchaseUpgrade(const FGuid& Id,int32 Index,int32 ExpectedRank,APawn* Payer,FText& Failure);
    void ForgetPlaced(const FGuid& Id,const TSet<FGuid>& Removed);
    void RestoreCore(class AChapelShrine& Core);
    void PlanGrid(const FGuid& WorldId,struct FTownGrid& Grid);
    bool ApplyGrid(class AChapelShrine& Core,APawn* Player,uint32 Revision,bool Automatic,
        const TArray<uint8>& Feeds,bool ConfirmGates,FString& Result);
    void RecordCore(const class AChapelShrine& Core);
    bool BuyCore(class AChapelShrine& Core,APawn* Payer,bool Upgrade,int32 Tier,int32 Life,FText& Failure);
    void Flush();
    virtual void Deinitialize() override;
private:
    UVillageDefenseSave* Load(const FGuid& Id);
    void RecoverRepair(UVillageDefenseSave& Save);
    void ApplyPaidWork(UVillageDefenseSave& Save);
    bool Purchase(const FGuid& Id,APawn* Payer,int32 Cost,const FVillagePendingRepair& Work,float Expected,FText& Failure);
    bool WriteNow(UVillageDefenseSave& Save);
    bool bPurchasing=false;
    UPROPERTY() TMap<FGuid,TObjectPtr<UVillageDefenseSave>> Saves;
    TSet<FGuid> Dirty;
    TMap<FGuid,double> OilReadyTimes;
    TSet<FGuid> TransientWorlds;
    FTimerHandle SaveTimer;
};
