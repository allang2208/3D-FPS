#include "../Weapons/WoodenTorchItem.h"
#include "../Items/PortableJournal.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelCurrency.h"
#include "ColdSteelItemRarity.h"
#include "ColdSteelWarehouseRules.h"
#include "../Items/FoodSpoilage.h"
#include "../Multiplayer/ColdSteelInventoryRequestTypes.h"
using namespace ColdSteelInventory;
int32 UColdSteelStatusModel::OpenStorageCapacity() const
{
    if(bMountBagOpen && !bWarehouseOpen)return CachedMountBagCapacity;
    FGuid MountId;
    if(StableHorseAffixes::TryParseBagContainer(ActiveContainer,MountId))
    {
        const auto* Horse=Current.MountRoster.Find(MountId);
        return Horse?Horse->BagRows()*ColdSteelWarehouse::Columns:0;
    }
    return ActiveContainer.IsEmpty()?WarehouseCapacity()
        :FMath::Max(1,Current.StoragePages.FindRef(ActiveContainer))*ColdSteelWarehouse::CellsPerPage;
}
void UColdSteelStatusModel::BeginStorageSession(const FString& ContainerKey,int32 Pages,const FString& Caption)
{
    bMountBagOpen=false;CachedMountBagCapacity=0;
    // 首次打开登记容量；之后只增不减（档位调整不会让箱内既有格位越界）。
    if(!ContainerKey.IsEmpty()&&Pages>0){auto P=Snapshot();int32& Stored=P.StoragePages.FindOrAdd(ContainerKey);if(Stored<Pages){Stored=Pages;CommitState(P);}}
    ActiveContainer=ContainerKey;ActiveStorageCaption=Caption;WarehousePage=0;
}
void UColdSteelStatusModel::EndStorageSession()
{
    if(HasNetworkContainerView()){auto State=Snapshot();StripNetworkContainerView(State);AdoptNetMirror(State);NetworkContainerAnchor.Reset();}
    ActiveContainer.Empty();ActiveStorageCaption.Empty();WarehousePage=0;bMountBagOpen=false;CachedMountBagCapacity=0;
}
void UColdSteelStatusModel::BeginMountBagSession(FGuid HorseId,const FString& HorseName)
{
    if(!HorseId.IsValid()||bWarehouseOpen)return;
    ActiveContainer=StableHorseAffixes::BagContainerKey(HorseId);
    ActiveStorageCaption=HorseName.IsEmpty()?TEXT("马匹背包"):(HorseName+TEXT("的背包"));
    const auto* Horse=Current.MountRoster.Find(HorseId);
    CachedMountBagCapacity=Horse?Horse->BagRows()*ColdSteelWarehouse::Columns:0;
    WarehousePage=0;
    bMountBagOpen=true;
}
void UColdSteelStatusModel::EndMountBagSession()
{
    if(!bMountBagOpen)return;
    bMountBagOpen=false;
    CachedMountBagCapacity=0;
    if(!bWarehouseOpen)
    {
        ActiveContainer.Empty();
        ActiveStorageCaption.Empty();
        WarehousePage=0;
    }
}
FColdSteelProposal UColdSteelStatusModel::ProposeWarehouse(const FString& Id,int32 Place,int32 Cell,int32 Orientation) const
{
    auto R=ColdSteelWarehouse::Transfer(Current.Items,Id,Place,Cell,OpenStorageCapacity(),WarehousePage,Orientation,ActiveContainer);R.Revision=Current.Generation;return R;
}
bool UColdSteelStatusModel::TransferWarehouse(const FString& Id,int32 Place,int32 Cell,int32 Orientation)
{
    if(HasNetworkContainerView())return RequestContainerOperation(uint8(EColdSteelInventoryAction::ContainerMove),Id,Place,Cell,Orientation);
    SyncRuntime();
    // 储物箱（含地牢宝箱容器）里的弹药物品"取出"＝按拾取口径转弹药池；普通物品照常走仓库规则。
    if(const FColdSteelItem* Prev=FindItem(Id);(Place==0||Place==ColdSteelCompartment::Place)&&Prev&&Prev->Place==ColdSteelWarehouse::Place&&!Prev->Container.IsEmpty()&&AmmoType(Prev->Definition))
        return ConvertChestAmmoToPool(Id);
    return CommitProposal(ProposeWarehouse(Id,Place,Cell,Orientation));
}
FColdSteelProposal UColdSteelStatusModel::ProposeCompartment(const FString& Id,int32 Place,int32 Cell,int32 Orientation) const
{
    // 与仓库 Transfer 的会话校验同口径：Place 4 来源必须属于当前打开的储物容器——
    // 否则夹层通道能把关着的箱子/主仓库物品抽出来（UI 只渲染活动容器，这里兜非 UI 调用方）。
    if(const auto* I=FindItem(Id);I&&I->Place==ColdSteelWarehouse::Place&&I->Container!=ActiveContainer)
    {
        FColdSteelProposal R;R.Items=Current.Items;R.Revision=Current.Generation;
        R.Reason=TEXT("无法移动：空间不足或目标无效，物品保留原处");return R;
    }
    auto R=ColdSteelCompartment::Transfer(Current.Items,Id,Place,Cell,ColdSteelInventory::CompartmentGrid(Current.Items),OpenStorageCapacity(),Orientation);R.Revision=Current.Generation;return R;
}
bool UColdSteelStatusModel::GrantStartingArmory()
{
    auto State=Snapshot();bool Changed=false;
    for (const TCHAR* Definition : {TEXT("ue_saiga12k"), TEXT("ue_m870"), TEXT("ue_super90"), TEXT("ue_hk416"), TEXT("ue_pit_viper2011"), TEXT("ue_desert_eagle"), TEXT("ue_g18"), TEXT("ue_svd"), TEXT("ue_svch"), TEXT("ue_m24"), TEXT("ue_pkm_lowpoly"), TEXT("ue_m249"), TEXT("ue_a762"), TEXT("ue_lmg201"), TEXT("ue_akm"), TEXT("ue_qbz191"), TEXT("ue_ash12"), TEXT("ue_m1911"), TEXT("ue_rsh12"), TEXT("ue_dan_wesson715"), TEXT("ue_rune_sword"), TEXT("ue_frost_crystal_sword"), TEXT("ue_highland_claymore"), TEXT("ue_apprentice_staff"), TEXT("ue_alchemy_spellbook"), TEXT("ue_tang_dao"), TEXT("ue_xuanchi_zhenyue"), TEXT("ue_zhanmadao"), TEXT("ue_steel_warhammer"), TEXT("ue_runebound_warhammer"), TEXT("ue_thunder_god_hammer"), TEXT("ue_kukri"), TEXT("ue_tactical_hatchet"), TEXT("ue_crystal_dagger"), TEXT("ue_forged_steel_greatsword")})
    {
        if(State.ArmoryReceived.Contains(Definition))continue;
        auto Gun=CreateItem(Definition);if(Gun.Data.IsEmpty())return false;
        Gun.Magazine=(IsMeleeWeapon(Gun)||ColdSteelInventory::IsStaff(Gun)||FString(Definition)==TEXT("ue_alchemy_spellbook"))?0:FString(Definition)==TEXT("ue_saiga12k")?8:FString(Definition)==TEXT("ue_pit_viper2011")?15:FString(Definition)==TEXT("ue_desert_eagle")?7:FString(Definition)==TEXT("ue_g18")?17:(FString(Definition)==TEXT("ue_super90")||FString(Definition)==TEXT("ue_m870"))?7:FString(Definition)==TEXT("ue_svd")?10:FString(Definition)==TEXT("ue_svch")?10:FString(Definition)==TEXT("ue_m24")?5:(FString(Definition)==TEXT("ue_pkm_lowpoly")||FString(Definition)==TEXT("ue_m249"))?100:FString(Definition)==TEXT("ue_m1911")?7:FString(Definition)==TEXT("ue_rsh12")?5:FString(Definition)==TEXT("ue_dan_wesson715")?6:FString(Definition)==TEXT("ue_ash12")?20:30;
        if(!ColdSteelWarehouse::Insert(State.Items,Gun,WarehouseCapacity()))return false;
        if((FString(Definition)==TEXT("ue_super90")||FString(Definition)==TEXT("ue_m870")||FString(Definition)==TEXT("ue_saiga12k")))
        {
            if(!AddAmmoToState(State,TEXT("ammo_12g"),42))return false;
        }
        if(FString(Definition)==TEXT("ue_svd")||FString(Definition)==TEXT("ue_svch"))
        {
            if(!AddAmmoToState(State,TEXT("ammo_pkm_762x54r"),60))return false;
        }
        if(FString(Definition)==TEXT("ue_m24"))
        {
            if(!AddAmmoToState(State,TEXT("ammo_m24_762x51"),30))return false;
        }
        if(FString(Definition)==TEXT("ue_m249")&&!AddAmmoToState(State,TEXT("ammo_556"),200))return false;
        if(FString(Definition)==TEXT("ue_pkm_lowpoly"))
        {
            if(!AddAmmoToState(State,TEXT("ammo_pkm_762x54r"),300))return false;
        }
        if(FString(Definition)==TEXT("ue_ash12"))
        {
            if(!AddAmmoToState(State,TEXT("ammo_127"),80))return false;
        }
        if(FString(Definition)==TEXT("ue_qbz191")||FString(Definition)==TEXT("ue_lmg201"))
        {
            if(!AddAmmoToState(State,TEXT("ammo_58"),120))return false;
        }
        if(FString(Definition)==TEXT("ue_desert_eagle") && !AddAmmoToState(State,TEXT("ammo_50ae"),70))return false;
        if(FString(Definition)==TEXT("ue_pit_viper2011"))
        {
            if(!AddAmmoToState(State,TEXT("ammo_9"),150))return false;
        }
        if(FString(Definition)==TEXT("ue_g18"))
        {
            if(!AddAmmoToState(State,TEXT("ammo_9"),170))return false;
        }
        if(FString(Definition)==TEXT("ue_hk416"))
        {
            if(!AddAmmoToState(State,TEXT("ammo_556"),120))return false;
        }
        if(FString(Definition)==TEXT("ue_m1911"))
        {
            if(!AddAmmoToState(State,TEXT("ammo_45acp"),70))return false;
        }
        if(FString(Definition)==TEXT("ue_rsh12"))
        {
            if(!AddAmmoToState(State,TEXT("ammo_127"),50))return false;
        }
        if(FString(Definition)==TEXT("ue_dan_wesson715"))
        {
            if(!AddAmmoToState(State,TEXT("ammo_357"),60))return false;
        }
        State.ArmoryReceived.Add(Definition);Changed=true;
    }
    if(!State.ArmoryReceived.Contains(ColdSteelInventory::WoodenTorchDefinition))
    {
        for(int32 Hand=0;Hand<2;++Hand)
        {
            auto Torch=CreateItem(ColdSteelInventory::WoodenTorchDefinition);
            if(Torch.Data.IsEmpty()||!ColdSteelWarehouse::Insert(State.Items,Torch,WarehouseCapacity()))return false;
        }
        State.ArmoryReceived.Add(ColdSteelInventory::WoodenTorchDefinition);
        Changed=true;
    }
    for(const TCHAR* Definition:{TEXT("ue_hardknuckle_gloves"),TEXT("ue_st6_sleeves")})
    {
        if(State.ArmoryReceived.Contains(Definition))continue;
        auto Gear=CreateItem(Definition);if(Gear.Data.IsEmpty())return false;
        if(!ColdSteelWarehouse::Insert(State.Items,Gear,WarehouseCapacity()))return false;
        State.ArmoryReceived.Add(Definition);Changed=true;
    }
    return !Changed || CommitState(State);
}
bool UColdSteelStatusModel::WarehouseBatch(bool bMatching)
{
    if(HasNetworkContainerView())return RequestContainerOperation(uint8(EColdSteelInventoryAction::ContainerBatch),FString(),0,-1,-1,bMatching?1:0);
    SyncRuntime();auto P=Snapshot();TSet<FString> Names;TArray<FColdSteelItem> Sources;
    for(const auto& I:P.Items)if(I.Place==0)Names.Add(Text(I,TEXT("name")));
    for(const auto& I:P.Items)if((bMatching&&InOpenStorage(I)&&Names.Contains(Text(I,TEXT("name"))))||(!bMatching&&I.Place==0&&!IsAfternoonNotebook(I)))Sources.Add(I);
    Sources.Sort([&](const auto& A,const auto& B){if(!bMatching&&(Text(A,TEXT("category"))==TEXT("gold"))!=(Text(B,TEXT("category"))==TEXT("gold")))return Text(A,TEXT("category"))==TEXT("gold");return A.Cell>B.Cell;});
    int32 Moved=0,Blocked=0;
    for(const auto& I:Sources){auto R=ColdSteelWarehouse::Transfer(P.Items,I.InstanceId,bMatching?0:4,-1,OpenStorageCapacity(),WarehousePage,-1,ActiveContainer);
        if(!R.bValid){Blocked=Sources.Num()-Moved;break;}P.Items=MoveTemp(R.Items);++Moved;}
    if(Moved&&!CommitState(P))return false;
    Message=FString::Printf(TEXT("已%s %d 件物品；%d 件保留原处"),bMatching?TEXT("取出"):TEXT("存入"),Moved,Blocked);OnChanged.Broadcast();return true;
}
bool UColdSteelStatusModel::StoreMatchingToWarehouse()
{
    if(HasNetworkContainerView())return RequestContainerOperation(uint8(EColdSteelInventoryAction::ContainerStoreMatching));
    SyncRuntime();auto P=Snapshot();TSet<FString> StoredDefinitions;TArray<FString> Sources;
    for(const auto& I:P.Items)if(InOpenStorage(I))StoredDefinitions.Add(I.Definition);
    for(const auto& I:P.Items)
    {
        if(I.Place!=0||IsAfternoonNotebook(I)||!StoredDefinitions.Contains(I.Definition))continue;
        const FString Category=Text(I,TEXT("category"));
        // Exclude gear by item type, including unequipped weapons and equipment in the backpack.
        if(Category.Contains(TEXT("weapon"))||Category==TEXT("armor")||Category==TEXT("shield")||Category==TEXT("magic_book")
            ||!Text(I,TEXT("equipSlot")).IsEmpty()||!Text(I,TEXT("weaponType")).IsEmpty()
            ||!Text(I,TEXT("rangedType")).IsEmpty()||!Text(I,TEXT("offhandType")).IsEmpty())continue;
        Sources.Add(I.InstanceId);
    }
    int32 Moved=0,Blocked=0;
    for(const auto& Id:Sources)
    {
        auto R=ColdSteelWarehouse::Transfer(P.Items,Id,4,-1,OpenStorageCapacity(),WarehousePage,-1,ActiveContainer);
        if(!R.bValid){++Blocked;continue;}
        P.Items=MoveTemp(R.Items);++Moved;
    }
    if(Moved&&!CommitState(P))return false;
    Message=Sources.IsEmpty()?TEXT("没有可存入的同类物品；武器与装备不参与")
        :FString::Printf(TEXT("已存入 %d 件同类物品；%d 件保留在背包"),Moved,Blocked);
    OnChanged.Broadcast();return true;
}
bool UColdSteelStatusModel::SortWarehouse(const FString& Mode,int32 Category)
{
    if(HasNetworkContainerView())return RequestContainerOperation(uint8(EColdSteelInventoryAction::ContainerSort),FString(),Category,-1,-1,0,Mode);
    if(Mode!=TEXT("rarity")&&Mode!=TEXT("price")&&Mode!=TEXT("category"))return false;
    SyncRuntime();auto P=Snapshot();TArray<FColdSteelItem> Stored;
    for(const auto& I:P.Items)if(InOpenStorage(I))Stored.Add(I);
    const TArray<FString> Rarities={TEXT("common"),TEXT("uncommon"),TEXT("rare"),TEXT("epic"),TEXT("mythic"),TEXT("legendary")};
    Stored.StableSort([&](const auto& A,const auto& B){
        int32 AC=ColdSteelWarehouse::Category(A),BC=ColdSteelWarehouse::Category(B);
        if(Mode==TEXT("category")&&(AC==Category)!=(BC==Category))return AC==Category;
        if(Mode==TEXT("price")&&Number(A,TEXT("price"))!=Number(B,TEXT("price")))return Number(A,TEXT("price"))>Number(B,TEXT("price"));
        if(Mode==TEXT("category")&&AC!=Category&&AC!=BC)return AC<BC;
        const int32 AR=ColdSteelItemRarity::IsEquipment(A)?INDEX_NONE:FMath::Max(0,Rarities.Find(Text(A,TEXT("rarity"))));
        const int32 BR=ColdSteelItemRarity::IsEquipment(B)?INDEX_NONE:FMath::Max(0,Rarities.Find(Text(B,TEXT("rarity"))));
        if(AR!=BR)return AR>BR;if(Mode==TEXT("rarity")&&AC!=BC)return AC<BC;
        return Text(A,TEXT("name"))<Text(B,TEXT("name"));
    });
    const auto FoodNow=ColdSteelFood::Clock(this);
    if(ActiveContainer.IsEmpty()&&Stored.ContainsByPredicate([](const auto& S){return ColdSteelFood::AllowsWeightedMerge(S);}))
    {
        TArray<FColdSteelItem> Compacted;
        for(auto& Item:Stored)
        {
            if(Item.Count<=0)continue;
            for(auto& Existing:Compacted)
            {
                if(Existing.Count<Existing.StackMax&&Compatible(Existing,Item))
                {
                    const int64 Add=FMath::Min(Item.Count,Existing.StackMax-Existing.Count);
                    if(Add>0)
                    {
                        ColdSteelFood::MergeWeightedFreshness(Existing,Item,Add,1.,FoodNow);
                        Existing.Count+=Add;Item.Count-=Add;
                    }
                    if(Item.Count<=0)break;
                }
            }
            if(Item.Count>0)Compacted.Add(Item);
        }
        Stored=MoveTemp(Compacted);
    }
    const FString Active=ActiveContainer;
    P.Items.RemoveAll([Active](const auto& I){return I.Place==4&&I.Container==Active;});
    for(auto I:Stored){int32 Cell=-1;for(int32 C=0;C<OpenStorageCapacity();++C)if(ColdSteelWarehouse::Fits(P.Items,I,C,OpenStorageCapacity())){Cell=C;break;}
        if(Cell<0){Message=TEXT("无法整理，原布局保留");return false;}I.Cell=Cell;P.Items.Add(I);}
    if(!CommitState(P))return false;WarehousePage=0;OnChanged.Broadcast();return true;
}
int64 UColdSteelStatusModel::CountMaterial(const FString& Def)const
{
    if(ColdSteelCurrency::IsCurrency(Def))return SoulBalance();
    if(AmmoType(Def))return PouchCount(Def);
    int64 Count=0;for(const auto& I:Current.Items)if(I.Definition==Def&&(I.Place==0||I.Place==ColdSteelCompartment::Place||(I.Place==4&&I.Container.IsEmpty())))Count+=I.Count;return Count;
}
bool UColdSteelStatusModel::ConsumeMaterial(const FString& Def,int64 Amount)
{
    if(ColdSteelCurrency::IsCurrency(Def))return SpendSouls(Amount);
    if(AmmoType(Def))return SpendAmmo(Def,Amount);
    if(Amount<=0||CountMaterial(Def)<Amount)return false;
    SyncRuntime();auto P=Snapshot();int64 Left=Amount;
    for(int32 Place:{0,5,4})for(int32 N=P.Items.Num()-1;N>=0&&Left>0;--N){auto& I=P.Items[N];if(I.Place!=Place||(Place==4&&!I.Container.IsEmpty())||I.Definition!=Def)continue;int64 Used=FMath::Min(Left,I.Count);I.Count-=Used;Left-=Used;}
    P.Items.RemoveAll([](const auto& I){return I.Count<=0;});return CommitState(P);
}
bool UColdSteelStatusModel::AddWarehouseItem(const FColdSteelItem& Source,int32 Preferred)
{
    if(ColdSteelCurrency::IsCurrency(Source.Definition))return GrantSouls(Source.Count);
    if(AmmoType(Source.Definition))return GrantAmmo(Source.Definition,Source.Count);
    SyncRuntime();auto P=Snapshot();auto Item=Source;Item.Container=ActiveContainer; // 存入落在当前会话容器
    const int32 Cap=OpenStorageCapacity();
    if(Preferred<0)for(int32 C=WarehousePage*ColdSteelWarehouse::CellsPerPage;C<FMath::Min(Cap,(WarehousePage+1)*ColdSteelWarehouse::CellsPerPage);++C)if(ColdSteelWarehouse::Fits(P.Items,Item,C,Cap)){Preferred=C;break;}
    return ColdSteelWarehouse::Insert(P.Items,Item,Cap,Preferred)&&CommitState(P);
}
int64 UColdSteelStatusModel::WarehouseRemainingCapacity(const FColdSteelItem& Item)const
{
    if(ColdSteelCurrency::IsCurrency(Item.Definition))return ColdSteelCurrency::MaxSouls-SoulBalance();
    if(AmmoType(Item.Definition))return ColdSteelAmmo::MaxCount-PouchCount(Item.Definition);
    if(Item.Definition.IsEmpty()||Item.StackMax<1||Item.StackMax>9007199254740991ll)return 0;
    if(Item.Width<1||Item.Width>18||Item.Height<1||Item.Height>ColdSteelWarehouse::Rows)return 0;
    int64 Total=0;const int32 Cap=OpenStorageCapacity();
    const int32 MaxPageRows=ColdSteelWarehouse::PageRows(Cap);
    if(MaxPageRows<1)return 0;
    TArray<uint32> Occupied;Occupied.Init(0,Cap/18);
    auto Add=[&](int64 N){Total+=FMath::Min(N,MAX_int64-Total);};
    for(const auto& I:Items())if(InOpenStorage(I)){if(Compatible(I,Item))Add(FMath::Max<int64>(0,I.StackMax-I.Count));for(int32 Y=0;Y<I.Height;++Y)Occupied[I.Cell/18+Y]|=((1u<<I.Width)-1)<<(I.Cell%18);}
    for(int32 C=0;C<Cap;++C){
        if(C%18+Item.Width>18||(C%ColdSteelWarehouse::CellsPerPage)/18+Item.Height>MaxPageRows)continue;
        const uint32 Mask=((1u<<Item.Width)-1)<<(C%18);bool Free=true;
        for(int32 Y=0;Y<Item.Height;++Y)if(Occupied[C/18+Y]&Mask){Free=false;break;}
        if(Free){Add(Item.StackMax);for(int32 Y=0;Y<Item.Height;++Y)Occupied[C/18+Y]|=Mask;}
    }
    return Total;
}
int64 UColdSteelStatusModel::DepositWarehouseAmount(const FColdSteelItem& Item)
{
    if(AmmoType(Item.Definition))return GrantAmmo(Item.Definition,Item.Count)?Item.Count:0;
    auto Part=Item;Part.Count=FMath::Min(FMath::Max<int64>(0,Item.Count),WarehouseRemainingCapacity(Item));
    return Part.Count>0&&AddWarehouseItem(Part)?Part.Count:0;
}
bool UColdSteelStatusModel::RetrieveAllFromWarehouse()
{
    if(HasNetworkContainerView())return RequestContainerOperation(uint8(EColdSteelInventoryAction::ContainerRetrieveAll));
    SyncRuntime();auto P=Snapshot();const auto Original=P.Items;int32 Moved=0,Blocked=0;
    for(const auto& I:Original)if(InOpenStorage(I)){auto R=ColdSteelWarehouse::Transfer(P.Items,I.InstanceId,0,-1,OpenStorageCapacity(),WarehousePage,-1,ActiveContainer);if(!R.bValid){++Blocked;continue;}P.Items=MoveTemp(R.Items);++Moved;}
    if(Moved&&!CommitState(P))return false;
    Message=FString::Printf(TEXT("已取出 %d 件物品；%d 件保留在仓库"),Moved,Blocked);OnChanged.Broadcast();return true;
}
int64 UColdSteelStatusModel::CountWarehouseMaterial(TFunctionRef<bool(const FColdSteelItem&)> Predicate)const
{
    int64 Total=0;for(const auto& I:Items())if(I.Place==4&&I.Container.IsEmpty()&&Predicate(I))Total+=FMath::Min(I.Count,MAX_int64-Total);return Total;
}
int64 UColdSteelStatusModel::ConsumeWarehouseMaterial(TFunctionRef<bool(const FColdSteelItem&)> Predicate,int64 Amount)
{
    if(Amount<=0)return 0;SyncRuntime();auto P=Snapshot();int64 Left=Amount;
    for(int32 N=P.Items.Num()-1;N>=0&&Left>0;--N){auto& I=P.Items[N];if(I.Place!=4||!I.Container.IsEmpty()||!Predicate(I))continue;int64 Used=FMath::Min(Left,I.Count);I.Count-=Used;Left-=Used;}
    if(Left==Amount)return 0;P.Items.RemoveAll([](const auto& I){return I.Count<=0;});return CommitState(P)?Amount-Left:0;
}
