#include "VillageWorkshopPayment.h"
#include "../Items/EngineeringMaterials.h"
#include "../UI/ColdSteelWarehouseRules.h"

namespace VillageWorkshopPayment
{
namespace
{
    constexpr int32 Sources[]={0,ColdSteelInventory::ColdSteelCompartment::Place,ColdSteelWarehouse::Place};

    bool Eligible(const FColdSteelItem& Item)
    {
        if(Item.Count<=0 || !Item.Container.IsEmpty() || Item.bIncineratorAmmo)return false;
        for(int32 Source:Sources)if(Item.Place==Source)return true;
        return false;
    }

    bool Take(FColdSteelProfile& Profile,const TCHAR* Definition,int64 Needed)
    {
        for(int32 Source:Sources)
        {
            for(int32 I=Profile.Items.Num()-1; I>=0 && Needed>0; --I)
            {
                FColdSteelItem& Item=Profile.Items[I];
                if(Item.Place!=Source || Item.Definition!=Definition || !Eligible(Item))continue;
                const int64 Used=FMath::Min(Needed,Item.Count);
                Needed-=Used;
                Item.Count-=Used;
                if(Item.Count==0)Profile.Items.RemoveAt(I);
            }
            if(Needed==0)return true;
        }
        return false;
    }
}

FStock Read(const FColdSteelProfile& Profile)
{
    FStock Stock;
    Stock.Revision=Profile.CampfireInventoryRevision;
    for(const FColdSteelItem& Item:Profile.Items)
    {
        if(!Eligible(Item))continue;
        if(Item.Definition==EngineeringMaterials::Id)Stock.Packs+=Item.Count;
        else if(Item.Definition==VillageSiegeUpgrades::TrebuchetHotOilBlueprintId)Stock.Blueprints+=Item.Count;
    }
    return Stock;
}

bool StageMaterials(FColdSteelProfile& Payer,const VillageSiegeUpgrades::FUpgradeQuote& Quote,FText& Failure)
{
    if(!Quote.Packs && !Quote.Blueprint)return true;
    const FStock Stock=Read(Payer);
    const int32 Missing=Quote.MissingPacks(Stock.Packs);
    if(Missing>0)
    {
        Failure=FText::FromString(FString::Printf(TEXT("工程材料不足，需 %d 包，持有 %lld 包，还缺 %d 包。"),
            Quote.Packs,static_cast<long long>(Stock.Packs),Missing));
        return false;
    }
    if(Quote.Blueprint && Stock.Blueprints<1)
    {
        Failure=FText::FromString(TEXT("需要 1 张「隔热包装方案设计图」才能解锁该项目。"));
        return false;
    }
    if((Quote.Packs && !Take(Payer,EngineeringMaterials::Id,Quote.Packs))
        || (Quote.Blueprint && !Take(Payer,Quote.Blueprint,1)))
    {
        Failure=FText::FromString(TEXT("材料库存已变更，请重新确认。"));
        return false;
    }
    return true;
}
}
