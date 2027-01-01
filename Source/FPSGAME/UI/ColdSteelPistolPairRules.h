#pragma once

#include "ColdSteelInventoryTypes.h"

namespace ColdSteelInventory::PistolPair
{
// The reverse arrangement is supported. Evaluate both slots of the final
// transaction, including a second item swapped back into the source slot.
inline bool Forbidden(const FColdSteelItem* Primary,const FColdSteelItem* Off)
{
    return Primary&&Off&&IsAlchemySpellbook(*Primary)&&IsDualPistol(*Off);
}

inline bool BlocksTarget(const TArray<FColdSteelItem>& Items,const FColdSteelItem& Item,int32 Slot)
{
    const bool Primary=Slot==6||Slot==9;
    if(Primary?!IsAlchemySpellbook(Item):((Slot!=8&&Slot!=11)||!IsDualPistol(Item)))return false;
    const int32 Other=Owner(Items,1,Primary?Slot+2:Slot-2);
    if(Other==INDEX_NONE||Items[Other].InstanceId==Item.InstanceId)return false;
    return Primary?Forbidden(&Item,&Items[Other]):Forbidden(&Items[Other],&Item);
}

inline bool Valid(const TArray<FColdSteelItem>& Items,FString& Reason)
{
    const FColdSteelItem* Books[2]={};
    const FColdSteelItem* Offhands[2]={};
    for(const auto& Item:Items)if(Item.Place==1)
    {
        if(Item.Cell==6||Item.Cell==9)Books[Item.Cell==9]=&Item;
        if(Item.Cell==8||Item.Cell==11)Offhands[Item.Cell==11]=&Item;
    }
    if(!Forbidden(Books[0],Offhands[0])&&!Forbidden(Books[1],Offhands[1]))return true;
    Reason=TEXT("主手装备元素炼金魔法书时，副手不能装备手枪");
    return false;
}

inline void Finish(FColdSteelProposal& Result,const TArray<FColdSteelItem>& Before)
{
    if(!Valid(Result.Items,Result.Reason))
    {
        Result.Items=Before;
        Result.bValid=false;
        Result.ActiveWeaponSlot=INDEX_NONE;
        return;
    }
    Result.bValid=true;
    Result.Reason.Empty();
}
}
