#include "EquipmentFolio.h"
#include "../UI/ColdSteelInventoryTypes.h"

namespace EquipmentFolio
{
bool IsBook(const FColdSteelItem& Item)
{
    return Item.Definition==Id;
}

static bool PrivateCopy(const FColdSteelItem& Item)
{
    // A ground drop or another player's open container is not the owner's copy.
    return Item.Count>0&&Item.Place!=2&&IsBook(Item)&&!Item.Container.StartsWith(TEXT("NetView."));
}

bool Owns(const TArray<FColdSteelItem>& Items)
{
    return Items.ContainsByPredicate(PrivateCopy);
}

static int32 Rank(const FColdSteelItem& Item)
{
    if(!Item.Container.IsEmpty())return 0;
    if(Item.Place==0||Item.Place==ColdSteelInventory::ColdSteelCompartment::Place)return 2;
    return Item.Place==4?1:0;
}

static const FColdSteelItem* Preferred(const TArray<FColdSteelItem>& Items)
{
    const FColdSteelItem* Result=nullptr;
    for(const auto& I:Items)
        if(PrivateCopy(I)&&(!Result||Rank(I)>Rank(*Result)))Result=&I;
    return Result;
}

bool Migrate(FColdSteelProfile& State)
{
    const auto* Copy=Preferred(State.Items);
    if(!Copy)return false;
    // Pages live on the character. Old debug copies have no independent contents.
    const FString Keep=Copy->InstanceId;
    bool Changed=false;
    for(int32 N=State.Items.Num()-1;N>=0;--N)
    {
        auto& I=State.Items[N];
        if(!PrivateCopy(I))continue;
        if(I.InstanceId!=Keep)
        {
            for(auto& Slot:State.Hotbar)if(Slot==I.InstanceId)Slot.Reset();
            for(auto& Binding:State.QuickBindings)if(Binding.ItemId==I.InstanceId)Binding=FColdSteelQuickBinding();
            State.Items.RemoveAt(N);
            Changed=true;
        }
        else if(I.Count!=1||I.StackMax!=1)
        {
            I.Count=I.StackMax=1;
            Changed=true;
        }
    }
    if(!State.CampfireWorldReceipts.Contains(Receipt))
    {
        State.CampfireWorldReceipts.Add(Receipt,State.CampfireInventoryRevision);
        Changed=true;
    }
    return Changed;
}

bool AllowsChange(const TArray<FColdSteelItem>& Before,const TArray<FColdSteelItem>& After,
                  bool bAllowAcquisition,FString& Reason)
{
    const auto* Old=Preferred(Before);
    bool Found=false;
    for(const auto& I:After)
    {
        if(!PrivateCopy(I))continue;
        if(Found||I.Count!=1||I.StackMax!=1){Reason=TEXT("每个角色只能持有一本设计图册。");return false;}
        if(Old?I.InstanceId!=Old->InstanceId:!bAllowAcquisition){Reason=Protected;return false;}
        // Permit leaving a pre-update copy in place or taking it out, never depositing it anew.
        if(!Rank(I)&&(!Old||I.Place!=Old->Place||I.Container!=Old->Container))
        {Reason=StorageOnly;return false;}
        Found=true;
    }
    if(Old&&!Found){Reason=Protected;return false;}
    return true;
}
}
