#include "../Weapons/WoodenTorchItem.h"
#include "../Items/PortableJournal.h"
#include "AfternoonNotebookReader.h"
#include "../Building/CookingSystem.h"
#include "ColdSteelQuickEquip.h"
#include "ColdSteelPistolPairRules.h"
#include "../Weapons/MagicCrystalMana.h"
#include "../Weapons/Staff/StaffCatalog.h"
#include "../Skills/ColdSteelSkillTree.h"
#include "../Dungeon/DungeonLayout.h"
#include "../Weapons/JingangRuneComponent.h"
#include "../Production/ProductionToolComponent.h"
#include "../Production/ProductionToolEnhance.h"
#include "ColdSteelStatusModel.h"
#include "../Items/ScrollEconomy.h"
#include "../Weapons/Throwables/ThrowableTypes.h"
#include "../Weapons/Throwables/FPSThrowableComponent.h"
#include "ColdSteelIncineratorStorage.h"
#include "../Skills/FPSMagicArrowRainComponent.h"
#include "../Skills/FPSElementalArrowComponent.h"
#include "ColdSteelContainerSearchSubsystem.h"
#include "GameFramework/PlayerController.h"
#include "ColdSteelProfileRecovery.h"
#include "../Items/FoodSpoilage.h"
#include "../Items/CampfireFoodCatalog.h"
#include "ColdSteelCurrency.h"
#include "ColdSteelItemRarity.h"
#include "../Items/FPSPotionUseComponent.h"
#include "../Weapons/WeaponReloadStages.h"
#include "../Weapons/PistolDualWieldComponent.h"
#include "../Weapons/RuneOrbBladesComponent.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Multiplayer/ColdSteelSharedInventorySubsystem.h"
#include "ColdSteelPickup.h"
#include "../FPSGAMECharacter.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Survival/FPSSurvivalComponent.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Monsters/MonsterCoreStats.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Serialization/JsonSerializer.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Engine/GameInstance.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "EngineUtils.h"
#include "../Weapons/GunsmithSystem.h"
#include "../Weapons/FrostSwordRunes.h"
#include "Misc/SecureHash.h"

using namespace ColdSteelInventory;

const FColdSteelItem* UColdSteelStatusModel::FindItem(const FString& Id)const{return Current.Items.FindByPredicate([&](const auto& I){return I.InstanceId==Id;});}
const FColdSteelItem* UColdSteelStatusModel::Equipped(int32 S)const{int32 N=Owner(Current.Items,1,S<0?Current.ActiveWeaponSlot:S);return N>=0?&Current.Items[N]:nullptr;}
const FColdSteelItem* UColdSteelStatusModel::ActiveFirearm()const
{
    // 主手空置时副手手枪顶上主武器位置：单枪状态机、弹匣回写和备弹都读这把枪，
    // 否则开镜/换弹会因为 Equipped() 为空而整条链路停摆。
    if(const auto* Main=Equipped())return Main;
    return ColdSteelInventory::LoneOffhandPistol(Current);
}
const FColdSteelItem* UColdSteelStatusModel::ActiveKukriWeapon()const
{
    // 主手空置时副手弯刀/斧头独自出手（左手单持），招式、耐力与回执都读这把武器。
    if(const auto* Main=Equipped())return Main;
    return ColdSteelInventory::LoneOffhandBlade(Current);
}
bool UColdSteelStatusModel::HasEquippedStaff() const
{const auto* Item=Equipped();return Item&&!ActiveProductionTool()&&ColdSteelInventory::Text(*Item,TEXT("weaponType"))==TEXT("staff");}
bool UColdSteelStatusModel::CycleWeapon()
{
    AFPSGAMECharacter* ActivePawn=RuntimePawn();
    if(!ActivePawn)ActivePawn=Cast<AFPSGAMECharacter>(UGameplayStatics::GetPlayerPawn(this,0));
    if(ActivePawn)if(auto* Throw=ActivePawn->FindComponentByClass<UFPSThrowableComponent>())
    {
        if(Throw->IsPinPullOrThrowing())return true;
        if(Throw->GetState()==EThrowableState::HeldHolstering)return true;
        if(Throw->IsHandheldEquipped()&&Throw->HolsterHandheld(false))return true;
    }
    if(auto* Pawn=RuntimePawn())if(auto* Tool=Pawn->FindComponentByClass<UProductionToolComponent>();Tool&&Tool->QueueThunderWeaponSwitch())
    {Message=TEXT("接锤后切换武器");return true;}
    if(!Current.ActiveProductionTool.IsEmpty())return StowProductionTool();
    if(auto* Pawn=RuntimePawn();Pawn && Pawn->GetNetMode()==NM_Client)
    {
        auto* PS=Pawn->GetPlayerState<AColdSteelPlayerState>();
        if(!PS)return false;
        const bool Queued=PS->RequestWeaponLoadout(FString(),INDEX_NONE);
        Message=Queued?TEXT("正在切换武器组"):TEXT("暂时无法切换武器组");
        return Queued;
    }
    SyncRuntime();auto P=Snapshot();
    // Cycle the two equipment loadouts even when the destination has no weapon.
    // CommitState saves the selected slot and applies the existing unarmed path.
    P.ActiveWeaponSlot=P.ActiveWeaponSlot==6?9:6;
    return CommitState(P);
}
FColdSteelItem UColdSteelStatusModel::CreateItem(const FString& Def,int64 Count)const
{
    FColdSteelItem I;I.InstanceId=FGuid::NewGuid().ToString(EGuidFormats::Digits);I.Definition=ColdSteelStaff::CanonicalDefinition(Def);I.Count=Count;
    if(const FString* Data=Definitions.Find(I.Definition))I.Data=*Data;
    ColdSteelItemRarity::Normalize(I);
    I.LoadedAmmoType=AmmoGroupFor(I);
    const bool HasNoMagazine=IsMeleeWeapon(I)||IsBow(I)||ColdSteelInventory::IsStaff(I)||ColdSteelInventory::IsShield(I);
    I.Magazine=HasNoMagazine?0:Number(I,TEXT("gunsmith_base_mag"),30);
    if(HasNoMagazine)I.Reserve=0;
    I.StackMax=Number(I,TEXT("maxStack"),Number(I,TEXT("stack_max"),1));
    if(Def==TEXT("reforge_ticket"))I.StackMax=9999;
    if(Text(I,TEXT("category"))==TEXT("gold"))I.StackMax=9007199254740991ll;
    const auto Size=Footprint(I);I.Width=Size.X;I.Height=Size.Y;
    if(ColdSteelFood::LifetimeDays(I)>0.)ColdSteelFood::Stamp(I,ColdSteelFood::Clock(this));
    if(ColdSteelInventory::IsStaff(I))I=ColdSteelStaff::Resolve(I);
    return I;
}
bool UColdSteelStatusModel::SanitizeNetworkItem(FColdSteelItem& Item) const
{
    if(!FMath::IsFinite(Item.TorchBurnedSeconds))return false;
    Item.TorchBurnedSeconds=ColdSteelInventory::IsWoodenTorch(Item)
        ? FMath::Clamp(Item.TorchBurnedSeconds,0.,ColdSteelInventory::TorchFuelSeconds) : 0.;
    if(Item.bIncineratorAmmo)return ColdSteelIncineratorStorage::NormalizeAmmoInput(*this,Item);
    // Guest uploads are not a trusted item factory. Every instance must be
    // representable by this host's catalog, and catalogue-owned numeric fields
    // are clamped here before any game rule reads Data.
    if(Item.Definition==TEXT("ue_nightjar_n9"))
    {
        bool Converted=false;FString Why;
        if(!ColdSteelInventory::MigrateAuthoredItemFootprint(Item,Converted,Why))return false;
    }
    Item.Definition=ColdSteelStaff::CanonicalDefinition(Item.Definition);
    // Stage 1 Wildlife Loot Consolidation: canonicalize any unmigrated legacy guest item IDs.
    {
        FString Remapped;
        if(Item.Definition==TEXT("raw_venison")||Item.Definition==TEXT("raw_boar_meat")||Item.Definition==TEXT("raw_fox_meat"))
            Remapped=TEXT("raw_meat_chunk");
        else if(Item.Definition==TEXT("roasted_venison")||Item.Definition==TEXT("roasted_boar_meat")||Item.Definition==TEXT("roasted_fox_meat"))
            Remapped=TEXT("roasted_meat_chunk");
        else if(Item.Definition==TEXT("deer_hide")||Item.Definition==TEXT("crow_feather")||
                Item.Definition==TEXT("deer_antler")||Item.Definition==TEXT("boar_tusk"))
            Remapped=TEXT("leather_t1");
        else if(Item.Definition==TEXT("boar_hide")||Item.Definition==TEXT("fox_pelt"))
            Remapped=TEXT("leather_t2");
        else if(Item.Definition==TEXT("wolf_pelt"))
            Remapped=TEXT("leather_t3");
        if(!Remapped.IsEmpty())Item.Definition=Remapped;
    }
    const FString* CatalogJson=Definitions.Find(Item.Definition);
    if(!CatalogJson||CatalogJson->IsEmpty())return false;
    TSharedPtr<FJsonObject> Catalog;
    if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(*CatalogJson),Catalog)||!Catalog)return false;
    if(Item.InstanceId.IsEmpty()||Item.InstanceId.Len()>128)return false;
    if(Item.Data.IsEmpty()||Item.Data.Len()>65536)return false;
    TSharedPtr<FJsonObject> Data;
    if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item.Data),Data)||!Data)return false;

    double CatalogMax=1.;
    if(!Catalog->TryGetNumberField(TEXT("maxStack"),CatalogMax))
        if(!Catalog->TryGetNumberField(TEXT("stack_max"),CatalogMax))CatalogMax=1.;
    int64 MaxStack=int64(FMath::Clamp(CatalogMax,1.,1000000.));
    if(Item.Definition==TEXT("reforge_ticket"))MaxStack=FMath::Max<int64>(MaxStack,9999);
    if(ColdSteelCurrency::IsCurrency(Item.Definition))MaxStack=FMath::Max<int64>(MaxStack,1000000000ll);
    bool Changed=false;
    FString CatalogType;
    const bool Staff=Catalog->TryGetStringField(TEXT("weaponType"),CatalogType)&&CatalogType==TEXT("staff");
    const bool Shield=(Catalog->TryGetStringField(TEXT("weaponType"),CatalogType)&&CatalogType==TEXT("shield"))
        ||(Catalog->TryGetStringField(TEXT("category"),CatalogType)&&CatalogType==TEXT("weapon_shield"));
    if(Staff)
    {
        ColdSteelStaff::ApplyEquipmentDefinition(*Data,*Catalog);
        Item.Magazine=Item.Reserve=Item.VirtualMagazineAmmo=0;
        Item.LoadedAmmoType.Reset();
        Changed=true;
    }
    if(Shield)
    {
        for(const TCHAR* Key:{TEXT("category"),TEXT("type"),TEXT("weaponType"),TEXT("offhandType"),TEXT("weaponTypeTag"),TEXT("equipSlot")})
        {
            FString Value;
            if(Catalog->TryGetStringField(Key,Value)){Data->SetStringField(Key,Value);Changed=true;}
        }
        bool TwoHanded=false;
        if(Catalog->TryGetBoolField(TEXT("isTwoHanded"),TwoHanded)){Data->SetBoolField(TEXT("isTwoHanded"),TwoHanded);Changed=true;}
        for(const TCHAR* ObjectKey:{TEXT("defense"),TEXT("shield"),TEXT("enhancement")})
        {
            const TSharedPtr<FJsonObject>* Obj=nullptr;
            if(Catalog->TryGetObjectField(ObjectKey,Obj)&&*Obj)
            {
                FString Serialized;
                FJsonSerializer::Serialize((*Obj).ToSharedRef(),TJsonWriterFactory<TCHAR,TCondensedJsonPrintPolicy<TCHAR>>::Create(&Serialized));
                TSharedPtr<FJsonObject> Copy;
                if(FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Serialized),Copy)&&Copy)
                {Data->SetObjectField(ObjectKey,Copy);Changed=true;}
            }
        }
        Item.Magazine=Item.Reserve=Item.VirtualMagazineAmmo=0;
        Item.LoadedAmmoType.Reset();
        Changed=true;
    }
    if(ColdSteelScrollEconomy::IsScroll(Item.Definition))
        Changed|=ColdSteelScrollEconomy::RefreshCatalogFields(*Data,*Catalog);
    // NetView.* keys are host-side projections, never guest inventory state.
    if(Item.Container.StartsWith(TEXT("NetView."))){Item.Container.Reset();Changed=true;}
    if(Item.StackMax<1||Item.StackMax>MaxStack){Item.StackMax=MaxStack;Changed=true;}
    if(Item.Count<1||Item.Count>Item.StackMax){Item.Count=FMath::Clamp<int64>(Item.Count,1,Item.StackMax);Changed=true;}
    if(MaxStack<=1)Item.Count=1;

    // StackMax is also serialized inside Data and CreateItem reads it there.
    double DataMax=0.;
    if(Data->TryGetNumberField(TEXT("maxStack"),DataMax)&&DataMax>MaxStack)
    {Data->SetNumberField(TEXT("maxStack"),double(MaxStack));Changed=true;}
    if(Data->TryGetNumberField(TEXT("stack_max"),DataMax)&&DataMax>MaxStack)
    {Data->SetNumberField(TEXT("stack_max"),double(MaxStack));Changed=true;}
    // Authoritative weighted-freshness-merge flag from host catalog so guests cannot forge mergeability.
    bool CatalogWeighted=false;
    const bool bCatalogHasWeighted=Catalog->TryGetBoolField(TEXT("weightedFreshnessMerge"),CatalogWeighted)&&CatalogWeighted;
    bool StoredWeighted=false;
    const bool bStoredHasWeighted=Data->TryGetBoolField(TEXT("weightedFreshnessMerge"),StoredWeighted);
    if(bCatalogHasWeighted)
    {
        if(!bStoredHasWeighted||!StoredWeighted){Data->SetBoolField(TEXT("weightedFreshnessMerge"),true);Changed=true;}
    }
    else if(bStoredHasWeighted&&StoredWeighted)
    {
        Data->RemoveField(TEXT("weightedFreshnessMerge"));Changed=true;
    }
    // Clamp authoritative cooking workbench quality metadata on guest uploads so guests cannot forge Exquisite dishes.
    double CookTier=0.;
    if(Data->TryGetNumberField(TEXT("_cookingQualityTier"),CookTier))
    {
        const int32 ClampedTier=FMath::Clamp(int32(FMath::RoundToInt(CookTier)),0,2);
        const double ExpectedBuffMul=ClampedTier>=2?1.30:(ClampedTier==1?1.15:1.0);
        const double ExpectedHungerMul=ClampedTier>=2?1.20:(ClampedTier==1?1.10:1.0);
        Data->SetNumberField(TEXT("_cookingQualityTier"),double(ClampedTier));
        Data->SetNumberField(TEXT("_cookingQuality"),ExpectedBuffMul);
        Data->SetNumberField(TEXT("_cookingHungerMul"),ExpectedHungerMul);
        Changed=true;
    }

    auto ClampField=[&](const TCHAR* Key,double AbsMax,double CatalogMultiplier,double CatalogBonus)
    {
        double Value=0.;
        if(!Data->TryGetNumberField(Key,Value))return;
        double CatalogValue=0.;
        const bool bCatalog=Catalog->TryGetNumberField(Key,CatalogValue);
        const double Limit=bCatalog?FMath::Max(CatalogValue*CatalogMultiplier,CatalogValue+CatalogBonus):AbsMax;
        if(Value<0.||Value>Limit)
        {
            Data->SetNumberField(Key,bCatalog?FMath::Max(0.,CatalogValue):FMath::Min(AbsMax,FMath::Max(0.,Value)));
            Changed=true;
        }
    };
    // Client-editable combat numbers. The server recomputes damage from the
    // shadow model, but melee/ranged formulas still read these instance fields.
    ClampField(TEXT("melee_damage"),20000.,4.,50.);
    ClampField(TEXT("melee_reach_cm"),600.,4.,50.);
    ClampField(TEXT("ranged_damage"),20000.,4.,50.);
    ClampField(TEXT("damage"),20000.,4.,50.);
    ClampField(TEXT("attack"),20000.,4.,50.);
    ClampField(TEXT("crit"),100.,2.,10.);
    ClampField(TEXT("critDamageBonus"),10.,4.,2.);
    ClampField(TEXT("critical_chance"),1.,1.,0.);
    ClampField(TEXT("fire_interval"),2.,2.,0.);
    ClampField(TEXT("projectile_speed"),100000.,4.,1000.);
    ClampField(TEXT("magazine"),1000.,4.,20.);
    ClampField(TEXT("grid_w"),32.,1.,0.);
    ClampField(TEXT("grid_h"),32.,1.,0.);
    // Melee base damage/reach are catalogue tuning, not per-instance upgrade
    // data. Enhancement/quality/parts are applied by their own systems later.
    if(IsBow(Item))
    {
        // Bow draw speed and base damage are catalogue tuning; a forged
        // draw_seconds/full_damage would otherwise bypass the server's draw
        // session check and inflate arrow damage.
        double CatalogValue=0.;
        for(const TCHAR* Key:{TEXT("damage"),TEXT("full_damage"),TEXT("draw_seconds"),TEXT("nock_seconds"),
            TEXT("full_speed_cm"),TEXT("stamina_cost"),TEXT("sway_amplitude_cm"),
            TEXT("bow_hip_spread"),TEXT("bow_ads_in_seconds"),TEXT("range_cm"),TEXT("critDamageBonus")})
        {
            if(!Catalog->TryGetNumberField(Key,CatalogValue))continue;
            double Stored=0.;
            if(!Data->TryGetNumberField(Key,Stored)||Stored!=CatalogValue)
            {Data->SetNumberField(Key,CatalogValue);Changed=true;}
        }
    }
    if(!Staff&&!IsMeleeWeapon(Item)&&!IsBow(Item))
    {
        // Firearm/staff handling times and ranges are catalogue tuning; a
        // forged zero reload or huge range would bypass server-side pacing.
        double CatalogValue=0.;
        for(const TCHAR* Key:{TEXT("damage"),TEXT("reload"),TEXT("empty_reload"),TEXT("effective_range"),
            TEXT("bullet_speed"),TEXT("attack_interval"),TEXT("capacity")})
        {
            if(!Catalog->TryGetNumberField(Key,CatalogValue))continue;
            double Stored=0.;
            if(!Data->TryGetNumberField(Key,Stored)||Stored!=CatalogValue)
            {Data->SetNumberField(Key,CatalogValue);Changed=true;}
        }
    }
    if(Item.Definition==TEXT("tool_pickaxe")||Item.Definition==TEXT("tool_axe"))
    {
        double CatalogValue=0.;
        for(const TCHAR* Key:{TEXT("melee_damage"),TEXT("swing_seconds"),TEXT("contact_seconds"),
            TEXT("harvest_reach_cm"),TEXT("combat_reach_cm"),TEXT("harvest_sweep_radius_cm"),TEXT("combat_sweep_radius_cm")})
        {
            if(!Catalog->TryGetNumberField(Key,CatalogValue))continue;
            double Stored=0.;
            if(!Data->TryGetNumberField(Key,Stored)||Stored!=CatalogValue)
            {Data->SetNumberField(Key,CatalogValue);Changed=true;}
        }
        double EnhanceLv=0.;
        if(Data->TryGetNumberField(TEXT("enhanceLevel"),EnhanceLv))
        {
            const int32 MaxToolLv=ColdSteelToolEnhance::MaxLevel();
            const int32 ClampedLv=FMath::Clamp(int32(FMath::RoundToInt(EnhanceLv)),0,MaxToolLv);
            if(double(ClampedLv)!=EnhanceLv){Data->SetNumberField(TEXT("enhanceLevel"),double(ClampedLv));Changed=true;}
        }
        const TSharedPtr<FJsonObject>* Parts=nullptr;
        if(Data->TryGetObjectField(TEXT("gunsmith_parts"),Parts)&&Parts&&(*Parts).IsValid()&&(*Parts)->HasField(TEXT("head")))
        {
            (*Parts)->RemoveField(TEXT("head"));
            Changed=true;
        }
    }
    if(Staff||IsMeleeWeapon(Item))
    {
        double CatalogValue=0.;
        if(Catalog->TryGetNumberField(TEXT("melee_damage"),CatalogValue))
        {Data->SetNumberField(TEXT("melee_damage"),CatalogValue);Changed=true;}
        if(Catalog->TryGetNumberField(TEXT("melee_reach_cm"),CatalogValue))
        {Data->SetNumberField(TEXT("melee_reach_cm"),CatalogValue);Changed=true;}
        // Attack cadence and guard economy are catalogue tuning as well.
        for(const TCHAR* Key:{TEXT("attack_seconds"),TEXT("swing_seconds"),TEXT("contact_seconds"),
            TEXT("melee_stamina"),TEXT("block_stamina"),TEXT("block_reduction")})
        {
            if(!Catalog->TryGetNumberField(Key,CatalogValue))continue;
            double Stored=0.;
            if(!Data->TryGetNumberField(Key,Stored)||Stored!=CatalogValue)
            {Data->SetNumberField(Key,CatalogValue);Changed=true;}
        }
    }

    // Capacity must stay in the same envelope as the catalogue weapon.
    double CatalogMag=30.;
    if(!Catalog->TryGetNumberField(TEXT("gunsmith_base_mag"),CatalogMag)||CatalogMag<=0.)
        if(!Catalog->TryGetNumberField(TEXT("capacity"),CatalogMag)||CatalogMag<=0.)CatalogMag=30.;
    const int32 MaxMagazine=FMath::Clamp(int32(FMath::Max(1.,CatalogMag*4.)),1,1000);
    if(!Staff&&!Shield&&!IsMeleeWeapon(Item)&&!IsBow(Item))
    {
        if(Item.Magazine<0||Item.Magazine>MaxMagazine){Item.Magazine=FMath::Clamp(Item.Magazine,0,MaxMagazine);Changed=true;}
        if(Item.VirtualMagazineAmmo<0||Item.VirtualMagazineAmmo>Item.Magazine)
        {Item.VirtualMagazineAmmo=FMath::Clamp(Item.VirtualMagazineAmmo,0,Item.Magazine);Changed=true;}
    }
    else if(Item.Magazine!=0){Item.Magazine=0;Changed=true;}
    // Never let a client shrink a catalogue item's footprint to create free
    // inventory space. Larger variants are allowed, smaller-than-catalogue is not.
    // Normalize placement dimensions before comparing with the unrotated JSON
    // and catalog. Comparing a rotated 2x3 pistol directly to its 3x2 catalog
    // grows both axes to 3, including escrow uploaded to a new host.
    int32 Width=FMath::Max(1,Item.bRotated?Item.Height:Item.Width);
    int32 Height=FMath::Max(1,Item.bRotated?Item.Width:Item.Height);
    double GridValue=0.;
    if(Data->TryGetNumberField(TEXT("grid_w"),GridValue))Width=FMath::Max(Width,int32(GridValue));
    if(Data->TryGetNumberField(TEXT("grid_h"),GridValue))Height=FMath::Max(Height,int32(GridValue));
    double CatalogGrid=0.;
    if(Catalog->TryGetNumberField(TEXT("grid_w"),CatalogGrid))Width=FMath::Max(Width,int32(CatalogGrid));
    if(Catalog->TryGetNumberField(TEXT("grid_h"),CatalogGrid))Height=FMath::Max(Height,int32(CatalogGrid));
    // These two fixed-footprint weapons may arrive rotated, or with the old 2x3 axe snapshot.
    // JSON stores their unrotated footprint; Width/Height describe their current placement.
    // Equipment display subtype belongs to the active catalog so unified slot categories stay consistent across guests.
    FString CatalogEquipSlot, CatalogEquipType, StoredEquipType;
    if(Catalog->TryGetStringField(TEXT("equipSlot"),CatalogEquipSlot)&&!CatalogEquipSlot.IsEmpty()
        &&Catalog->TryGetStringField(TEXT("type"),CatalogEquipType)&&!CatalogEquipType.IsEmpty()
        &&(!Data->TryGetStringField(TEXT("type"),StoredEquipType)||StoredEquipType!=CatalogEquipType))
    {
        Data->SetStringField(TEXT("type"),CatalogEquipType);
        Changed=true;
    }
    const bool FixedCatalogGrid=Item.Definition==TEXT("ue_tactical_hatchet")||Item.Definition==TEXT("ue_kukri")||Item.Definition==TEXT("ue_crystal_dagger")
        ||Item.Definition==TEXT("ue_blue_mage_robe")||Item.Definition==TEXT("ue_arcane_templar_cuirass")||Item.Definition.StartsWith(TEXT("ue_priestess_guard_"))
        ||Item.Definition==TEXT("ue_leather_quiver_belt")||Item.Definition==TEXT("ue_tactical_magazine_belt")
        ||Item.Definition==TEXT("ue_melee_combat_belt")||Item.Definition==TEXT("ue_arcane_conduit_belt")
        ||Item.Definition==TEXT("ue_heavy_tactical_boots")||Item.Definition==TEXT("ue_boots")
        ||Item.Definition==TEXT("ue_casual_sneakers")||Item.Definition==TEXT("ue_st6_sleeves");
    if(FixedCatalogGrid)
    {
        Width=int32(Catalog->GetNumberField(TEXT("grid_w")));
        Height=int32(Catalog->GetNumberField(TEXT("grid_h")));
        if(Width==Height)Item.bRotated=false;
    }
    Width=FMath::Clamp(Width,1,ColdSteelWarehouse::Columns);
    Height=FMath::Clamp(Height,1,ColdSteelWarehouse::Rows);
    Data->SetNumberField(TEXT("grid_w"),Width);
    Data->SetNumberField(TEXT("grid_h"),Height);
    Item.Width=Item.bRotated?Height:Width;
    Item.Height=Item.bRotated?Width:Height;
    Changed=true;
    if(Changed)
    {
        Item.Data.Reset();
        FJsonSerializer::Serialize(Data.ToSharedRef(),TJsonWriterFactory<TCHAR,TCondensedJsonPrintPolicy<TCHAR>>::Create(&Item.Data));
    }
    return !Item.Data.IsEmpty();
}
FColdSteelProposal UColdSteelStatusModel::ProposeMove(const FString& Id,int32 Place,int32 Cell,int32 Orientation)const{const auto* I=FindItem(Id);if(Place==ColdSteelCompartment::Place||(I&&I->Place==ColdSteelCompartment::Place&&Place!=ColdSteelWarehouse::Place))return ProposeCompartment(Id,Place,Cell,Orientation);if(Place==4||(I&&I->Place==4))return ProposeWarehouse(Id,Place,Cell,Orientation);auto P=ColdSteelInventory::Move(Current.Items,Id,Place,Cell,Orientation);P.Revision=Current.Generation;return P;}
bool UColdSteelStatusModel::CommitProposal(const FColdSteelProposal& R){if(!R.bValid){Message=R.Reason;return false;}if(R.Revision!=Current.Generation){Message=TEXT("物品已变化，请重新拖动");return false;}auto P=Snapshot();P.Items=R.Items;if(R.ActiveWeaponSlot>=0){P.ActiveWeaponSlot=R.ActiveWeaponSlot;P.ActiveProductionTool.Reset();}return CommitState(P);}
bool UColdSteelStatusModel::MoveItem(const FString& Id,int32 Place,int32 Cell,int32 Orientation)
{
    if(HasNetworkContainerView()&&(Place==4||(FindItem(Id)&&FindItem(Id)->Place==4)))
        return RequestContainerOperation(uint8(EColdSteelInventoryAction::ContainerMove),Id,Place,Cell,Orientation);
    SyncRuntime();
    // 与 TransferWarehouse 同口径：拖拽把储物箱里的弹药物品放进背包/夹层＝转弹药池。
    if(const FColdSteelItem* Prev=FindItem(Id);(Place==0||Place==ColdSteelCompartment::Place)&&Prev&&Prev->Place==ColdSteelWarehouse::Place&&!Prev->Container.IsEmpty()&&AmmoType(Prev->Definition))
        return ConvertChestAmmoToPool(Id);
    if(Place==1 && IsLoadoutSlot(Cell))
    {
        const auto* Item=FindItem(Id);
        auto* Pawn=RuntimePawn();
        if(Item && (Item->Place==0 || Item->Place==ColdSteelCompartment::Place) && Pawn && Pawn->GetNetMode()==NM_Client)
        {
            auto* PS=Pawn->GetPlayerState<AColdSteelPlayerState>();
            const bool Queued=PS && PS->RequestWeaponLoadout(Id,Cell);
            Message=Queued?TEXT("正在同步装备"):TEXT("暂时无法换装");
            return Queued;
        }
    }
    return CommitProposal(ProposeMove(Id,Place,Cell,Orientation));
}
bool UColdSteelStatusModel::AddItem(const FString& Def,int64 Count){if(ColdSteelCurrency::IsCurrency(Def))return GrantSouls(Count);if(AmmoType(Def))return GrantAmmo(Def,Count);if(Count<=0||Count>9007199254740991ll||!Definitions.Contains(ColdSteelStaff::CanonicalDefinition(Def)))return false;SyncRuntime();auto P=Snapshot();if(!Insert(P.Items,CreateItem(Def,Count))){Message=TEXT("背包空间不足");return false;}return CommitState(P);}
bool UColdSteelStatusModel::Split(const FString& Id,int64 Count)
{
    if(HasNetworkContainerView()&&FindItem(Id)&&FindItem(Id)->Place==4)
        return RequestContainerOperation(uint8(EColdSteelInventoryAction::ContainerSplit),Id,0,-1,-1,Count);
    SyncRuntime();auto P=Snapshot();auto* I=P.Items.FindByPredicate([&](const auto& V){return V.InstanceId==Id;});
    if(!I||(I->Place!=0&&I->Place!=4&&I->Place!=ColdSteelCompartment::Place)||Count<=0||Count>=I->Count||Text(*I,TEXT("category"))==TEXT("gold"))return false;
    // 仓库层拆分的容量/起点都按当前会话容器算，非本容器的堆叠不能借道（见 ProposeCompartment 同口径）。
    if(I->Place==4&&I->Container!=ActiveContainer)return false;
    auto Part=*I;Part.InstanceId=FGuid::NewGuid().ToString(EGuidFormats::Digits);Part.Count=Count;int32 Cell=-1;
    const FIntPoint CompGrid=I->Place==ColdSteelCompartment::Place?CompartmentGrid(P.Items):FIntPoint::ZeroValue;
    const int32 Capacity=I->Place==4?OpenStorageCapacity():I->Place==ColdSteelCompartment::Place?CompGrid.X*CompGrid.Y:BagRows(P.Items)*18; // 储物箱按自身会话容量找空位
    const int32 Start=I->Place==4?(I->Cell/ColdSteelWarehouse::CellsPerPage)*ColdSteelWarehouse::CellsPerPage:0;
    for(int32 N=0;N<Capacity;++N){const int32 C=(Start+N)%Capacity;if(I->Place==4?ColdSteelWarehouse::Fits(P.Items,Part,C,Capacity):I->Place==ColdSteelCompartment::Place?ColdSteelCompartment::Fits(P.Items,Part,C,CompGrid):Fits(P.Items,Part,C)){Cell=C;break;}}
    if(Cell<0){Message=TEXT("没有连续空间拆分，原数量保留");return false;}
    I->Count-=Count;Part.Cell=Cell;P.Items.Add(Part);if(!CommitState(P))return false;
    if(Part.Place==4&&WarehousePage!=Cell/ColdSteelWarehouse::CellsPerPage){WarehousePage=Cell/ColdSteelWarehouse::CellsPerPage;Message=TEXT("已拆分，并切换到新堆叠所在页");OnChanged.Broadcast();}
    return true;
}
bool UColdSteelStatusModel::Sort()
{
    SyncRuntime();auto P=Snapshot();TArray<FColdSteelItem> Bag;for(const auto& I:P.Items)if(I.Place==0)Bag.Add(I);P.Items.RemoveAll([](const auto& I){return I.Place==0;});
    Bag.Sort([](const auto&A,const auto&B){if(A.Width*A.Height!=B.Width*B.Height)return A.Width*A.Height>B.Width*B.Height;return Text(A,TEXT("category"))+Text(A,TEXT("name"))+A.InstanceId<Text(B,TEXT("category"))+Text(B,TEXT("name"))+B.InstanceId;});
    // Sort preserves stack instances (the source pack contract does not merge them).
    const int32 BagCells=BagRows(P.Items)*18;
    for(auto I:Bag){int32 C=-1;for(int32 N=0;N<BagCells;++N)if(Fits(P.Items,I,N)){C=N;break;}if(C<0){Message=TEXT("无法整理，原布局保留");return false;}I.Cell=C;P.Items.Add(I);}return CommitState(P);
}
bool UColdSteelStatusModel::SortCompartment()
{
    SyncRuntime();auto P=Snapshot();TArray<FColdSteelItem> Stored;
    for(const auto& I:P.Items)if(I.Place==ColdSteelCompartment::Place)Stored.Add(I);
    if(Stored.IsEmpty()){Message=TEXT("夹层没有可整理的物品");return false;}
    P.Items.RemoveAll([](const auto& I){return I.Place==ColdSteelCompartment::Place;});
    // Sort preserves stack instances (the source pack contract does not merge them).
    Stored.Sort([](const auto&A,const auto&B){if(A.Width*A.Height!=B.Width*B.Height)return A.Width*A.Height>B.Width*B.Height;return Text(A,TEXT("category"))+Text(A,TEXT("name"))+A.InstanceId<Text(B,TEXT("category"))+Text(B,TEXT("name"))+B.InstanceId;});
    const FIntPoint CompGrid=CompartmentGrid(P.Items);const int32 Capacity=CompGrid.X*CompGrid.Y;
    for(auto I:Stored){int32 C=-1;for(int32 N=0;N<Capacity;++N)if(ColdSteelCompartment::Fits(P.Items,I,N,CompGrid)){C=N;break;}if(C<0){Message=TEXT("无法整理，原布局保留");return false;}I.Cell=C;P.Items.Add(I);}return CommitState(P);
}
bool UColdSteelStatusModel::BindHotbar(int32 Index,const FString& Id){return Index>=0&&Index<4&&BindQuickItem(Index+ColdSteelQuickBar::ItemOffset,Id);}
bool UColdSteelStatusModel::SwapHotbar(int32 A,int32 B){return A>=0&&A<4&&B>=0&&B<4&&SwapQuickBindings(A+ColdSteelQuickBar::ItemOffset,B+ColdSteelQuickBar::ItemOffset);}
const FColdSteelItem* UColdSteelStatusModel::ResolveHotbar(int32 Index)const{return Index>=0&&Index<4?ResolveQuickItem(Index+ColdSteelQuickBar::ItemOffset):nullptr;}
bool UColdSteelStatusModel::UseHotbar(int32 Index){return Index>=0&&Index<4&&UseQuickBinding(Index+ColdSteelQuickBar::ItemOffset);}
bool UColdSteelStatusModel::UseItem(const FString& Id)
{
    const FString PendingId=Id;
    AFPSGAMECharacter* Pawn=RuntimePawn();
    if(!Pawn)Pawn=Cast<AFPSGAMECharacter>(UGameplayStatics::GetPlayerPawn(this,0));
    if(const auto* ThrowItem=FindItem(PendingId);ThrowItem&&ThrowableAssets::IsThrowableDefinition(ThrowItem->Definition))
    {
        const FString PendingDef=ThrowItem->Definition;
        auto* ThrowComp=Pawn?Pawn->FindComponentByClass<UFPSThrowableComponent>():nullptr;
        return ThrowComp&&ThrowComp->EquipHandheld(PendingId,PendingDef);
    }
    // Any other consumable / scroll / tool occupies the hands: drop handheld grenade back to normal equipment first!
    if(Pawn)
    {
        if(UFPSThrowableComponent::IsBlockingOtherHandActions(Pawn))return false;
        UFPSThrowableComponent::DropHandheldForOtherAction(Pawn);
    }
    if(const auto* Tool=FindItem(PendingId);Tool&&Text(*Tool,TEXT("category"))==TEXT("tool"))return ToggleProductionTool(PendingId);
    return UseConsumableAtContact(PendingId,false);
}
bool UColdSteelStatusModel::ConsumeThrowableItem(const FString& Id)
{
    SyncRuntime();
    auto P=Snapshot();
    const int32 N=P.Items.IndexOfByPredicate([&](const auto& I){return I.InstanceId==Id;});
    if(N<0||(P.Items[N].Place!=0&&P.Items[N].Place!=ColdSteelCompartment::Place))return false;
    auto& I=P.Items[N];
    if(!ThrowableAssets::IsThrowableDefinition(I.Definition)||I.Count<=0)return false;
    if(--I.Count<=0)P.Items.RemoveAt(N);
    if(CurrentPawn.IsValid()&&CurrentPawn->GetNetMode()!=NM_Standalone)
    {
        const auto* State=CurrentPawn->GetPlayerState<AColdSteelPlayerState>();
        const FString GuestSlot=bNetShadowProfile&&State?State->CampfireGuestSlot():FString();
        return CommitCampfireState(P,TEXT("Inventory"),GuestSlot);
    }
    return CommitState(P);
}
bool UColdSteelStatusModel::UseConsumableAtContact(const FString& Id,bool bPotionContact)
{
    SettleFoodSpoilage(true);
    SyncRuntime();auto P=Snapshot();int32 N=P.Items.IndexOfByPredicate([&](const auto& I){return I.InstanceId==Id;});if(N<0||(P.Items[N].Place!=0&&P.Items[N].Place!=ColdSteelCompartment::Place))return false;
    if(P.Items[N].Definition==TEXT("spoiled_food")||ColdSteelFood::IsExpired(P.Items[N],ColdSteelFood::Clock(this)))
    {Message=TEXT("食物已腐败，不能食用");return false;}
    auto& I=P.Items[N];if(I.Cooldown>0){Message=TEXT("物品冷却中");return false;}
    if(CampfireFood::Contains(I.Definition)&&!CampfireFood::Cooked(I.Definition)){Message=TEXT("生肉需要先在篝火烤熟");return false;}
    TSharedPtr<FJsonObject> O;FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(I.Data),O);const TSharedPtr<FJsonObject>* Effect=nullptr;
    TSharedPtr<FJsonObject> CookedFood;
    const TArray<TSharedPtr<FJsonValue>>* CatalogDishBuffs=nullptr;
    if(const FString* DefJson=Definitions.Find(I.Definition))
    {
        TSharedPtr<FJsonObject> CatObj;
        if(FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(*DefJson),CatObj)&&CatObj)
        {
            if(CatObj->TryGetArrayField(TEXT("dishBuffs"),CatalogDishBuffs)&&CatalogDishBuffs&&!CatalogDishBuffs->IsEmpty())
                CookedFood=CatObj;
        }
    }
    if(CookedFood||CampfireFood::Cooked(I.Definition))
    {
        // The owner submits only the instance ID. Resolve this recipe's food
        // effect from this process's catalog, never an uploaded instance payload.
        if(!CookedFood)
        {
            const FString* Definition=Definitions.Find(I.Definition);
            if(!Definition||!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(*Definition),CookedFood)||!CookedFood)return false;
        }
        CookedFood->TryGetArrayField(TEXT("dishBuffs"),CatalogDishBuffs);
        O=CookedFood;
    }
    const bool bHasDishBuffs=CatalogDishBuffs&&!CatalogDishBuffs->IsEmpty();
    const int32 DishQualityTier=FMath::Clamp(int32(FMath::RoundToInt(Number(I,TEXT("_cookingQualityTier"),0.))),0,2);
    const float DishBuffScale=DishQualityTier>=2?1.30f:(DishQualityTier==1?1.15f:1.0f);
    const float DishHungerScale=DishQualityTier>=2?1.20f:(DishQualityTier==1?1.10f:1.0f);
    if(!O||!O->TryGetObjectField(TEXT("useEffect"),Effect)||!CurrentPawn.IsValid()){Message=TEXT("该物品当前无法使用");return false;}
    auto Num=[&](const TCHAR* K){double V=0;(*Effect)->TryGetNumberField(K,V);return V;};
    auto* Health=CurrentPawn->FindComponentByClass<UFPSCombatHealthComponent>();if(!Health||Health->IsDead())return false;
    const float HP=Num(TEXT("hp"))+Health->MaxHealth*Num(TEXT("maxHpPercent"))*.01;
    const float MP=Num(TEXT("mp"))+Derived(TEXT("maxMp"))*Num(TEXT("maxMpPercent"))*.01;
    const float Water=Num(TEXT("hydration"));
    const float Food=(Num(TEXT("hunger"))+P.Survival.MaxHunger*Num(TEXT("maxHungerPercent"))*.01)*DishHungerScale;
    const float Sanity=Num(TEXT("sanity"));
    // One food effect, refreshed by this successful contact transaction only.
    const bool SausageRecovery=I.Definition==TEXT("roasted_sausage");
    const bool LargeLambMeal=I.Definition==TEXT("roasted_large_lamb");
    if(!bHasDishBuffs&&!SausageRecovery&&!LargeLambMeal&&(HP<=0||P.Health>=Health->MaxHealth)&&(MP<=0||Mana()>=Derived(TEXT("maxMp")))&&
        (Water<=0||P.Survival.Hydration>=P.Survival.MaxHydration)&&
        (Food<=0||P.Survival.Hunger>=P.Survival.MaxHunger)&&
        (Sanity<=0||P.Survival.Sanity>=P.Survival.MaxSanity)){Message=TEXT("当前资源已满或效果不可用");return false;}
    if(!bPotionContact&&CurrentPawn->IsShieldThrowBlockingLeftHand())
    {
        Message=TEXT("盾牌未归手，暂不可使用消耗品");
        if(CurrentPawn->IsLocallyControlled())PostNotice(TEXT("盾牌未归手"), TEXT("飞盾归手前暂不可使用消耗品"));
        return false;
    }
    if(!bPotionContact&&UFPSPotionUseComponent::IsAnimatedConsumable(I.Definition))
    {
        auto* Potion=CurrentPawn->FindComponentByClass<UFPSPotionUseComponent>();
        return Potion&&Potion->TryBegin(Id,I.Definition);
    }
    if(CurrentPawn->GetNetMode()==NM_Client)
    {
        auto* State=CurrentPawn->GetPlayerState<AColdSteelPlayerState>();
        return State&&State->RequestInventoryAction(EColdSteelInventoryAction::Consume,Id);
    }
    P.Health=FMath::Clamp(P.Health+FMath::Max(0.f,HP),0.f,Health->MaxHealth);P.Mana=FMath::Clamp(P.Mana+FMath::Max(0.f,MP),0.f,Derived(TEXT("maxMp")));
    // Food's hydration cost is part of the same successful use transaction.
    P.Survival.Hydration=FMath::Clamp(P.Survival.Hydration+Water,0.f,P.Survival.MaxHydration);
    P.Survival.Hunger=FMath::Clamp(P.Survival.Hunger+FMath::Max(0.f,Food),0.f,P.Survival.MaxHunger);
    P.Survival.Sanity=FMath::Clamp(P.Survival.Sanity+Sanity,0.f,P.Survival.MaxSanity);
    if(SausageRecovery)P.Survival.SausageRecoverySeconds=FFPSSurvivalState::SausageRecoveryDuration;
    if(LargeLambMeal)P.Survival.LargeLambMealSeconds=FFPSSurvivalState::LargeLambMealDuration;
    if(bHasDishBuffs)
    {
        FString BaseDishName=Text(I,TEXT("name"));
        BaseDishName.RemoveFromStart(TEXT("珍馐 · "));
        BaseDishName.RemoveFromStart(TEXT("精制 · "));
        BaseDishName=BaseDishName.TrimStartAndEnd();
        for(const auto& Val:*CatalogDishBuffs)
        {
            const TSharedPtr<FJsonObject> Obj=Val?Val->AsObject():nullptr;
            if(!Obj)continue;
            FString BuffIdStr,StatStr;
            double Mag=0.,Dur=FFPSSurvivalState::DefaultFoodEffectDuration;
            Obj->TryGetStringField(TEXT("buffId"),BuffIdStr);
            Obj->TryGetStringField(TEXT("statKey"),StatStr);
            Obj->TryGetNumberField(TEXT("magnitude"),Mag);
            Obj->TryGetNumberField(TEXT("durationSeconds"),Dur);
            if(BuffIdStr.IsEmpty()||StatStr.IsEmpty())continue;
            FFPSFoodBuffSlot Slot;
            Slot.BuffId=FName(*BuffIdStr);
            Slot.StatKey=FName(*StatStr);
            const FString StatName=UColdSteelCookingSystem::StatEffectDisplayName(Slot.StatKey);
            Slot.DisplayName=BaseDishName.IsEmpty()
                ? StatName
                : FString::Printf(TEXT("%s · %s"),*BaseDishName,*StatName);
            Slot.Magnitude=float(Mag)*DishBuffScale;
            Slot.DurationSeconds=float(Dur);
            Slot.RemainingSeconds=float(Dur);
            Slot.QualityTier=DishQualityTier;
            P.Survival.ActivateDishBuff(Slot);
        }
    }
    if(!P.Survival.IsDeprived())P.Survival.DeprivationSeconds=0.f;
    I.Cooldown=Number(I,TEXT("useCooldown"));
    if(I.Definition==TEXT("mineral_water"))
    {
        const int32 Uses=FMath::Clamp(int32(Number(I,TEXT("remainingUses"),2)),1,2)-1;
        if(Uses>0)
        {
            O->SetNumberField(TEXT("remainingUses"),Uses);
            O->SetStringField(TEXT("ue_icon"),Text(I,TEXT("half_icon")));
            I.Data.Reset();FJsonSerializer::Serialize(O.ToSharedRef(),TJsonWriterFactory<>::Create(&I.Data));
        }
        else if(--I.Count<=0)P.Items.RemoveAt(N);
    }
    else if(--I.Count<=0)P.Items.RemoveAt(N);
    if(CurrentPawn->GetNetMode()!=NM_Standalone)
    {
        const auto* State=CurrentPawn->GetPlayerState<AColdSteelPlayerState>();
        const FString GuestSlot=bNetShadowProfile&&State?State->CampfireGuestSlot():FString();
        return CommitCampfireState(P,TEXT("Inventory"),GuestSlot);
    }
    return CommitState(P);
}
static ColdSteelInventory::FQuickWeaponTarget WeaponTargetInGroup(const UColdSteelStatusModel& Model,const FColdSteelItem& Item,int32 Active)
{
    const int32 Off=Active==6?8:11;
    const auto* Main=Model.Equipped(Active);
    const auto* Left=Model.Equipped(Off);
    if(IsWoodenTorch(Item) && Main && IsAlchemySpellbook(*Main) && CanEquip(Item,Off))
        return {Off,!Left};
    if(IsShield(Item)&&!Locked(Current.Items,Off))return MoveItem(Id,1,Off);
    if(IsAlchemySpellbook(Item))
    {
        if(!Main && Left && IsWoodenTorch(*Left))return {Active,true};
        if(!Locked(Model.Items(),Off) && (!Left || (Main && UsesStaffMelee(*Main)) ||
            (Left && IsAlchemySpellbook(*Left) && Main && !IsAlchemySpellbook(*Main))))
            return {Off,!Left};
    }
    if(CanEquip(Item,Active)&&!PistolPair::BlocksTarget(Model.Items(),Item,Active))return {Active,false};
    if(CanEquip(Item,Off)&&!PistolPair::BlocksTarget(Model.Items(),Item,Off))return {Off,IsShield(Item) && !Locked(Model.Items(),Off)};
    return {};
}

ColdSteelInventory::FQuickWeaponTarget ColdSteelInventory::ActiveWeaponTarget(const UColdSteelStatusModel& Model,const FColdSteelItem& Item)
{
    int32 Active=Model.ProfileView().ActiveWeaponSlot;
    if(auto* Pawn=Model.RuntimePawn();Pawn && Pawn->GetNetMode()==NM_Client)
        if(auto* PS=Pawn->GetPlayerState<AColdSteelPlayerState>())Active=PS->RequestedWeaponSlot(Active);
    return WeaponTargetInGroup(Model,Item,Active);
}

int32 ColdSteelInventory::QuickEquipSlot(const UColdSteelStatusModel& Model,const FColdSteelItem& I)
{
    const auto Target=WeaponTargetInGroup(Model,I,Model.ProfileView().ActiveWeaponSlot);
    if(Target.Slot!=INDEX_NONE)
    {
        const bool BothLoadoutsInUse=(Model.Equipped(6)||Model.Equipped(8)) && (Model.Equipped(9)||Model.Equipped(11));
        if(Target.bPreferPairing || BothLoadoutsInUse)
            return Target.Slot;
    }
    const auto AutoSlot=[&](int32 S)
    {
        if(!CanEquip(I,S)||Locked(Model.Items(),S)||PistolPair::BlocksTarget(Model.Items(),I,S))return false;
        if((!UsesKukriMoveset(I)&&!IsWoodenTorch(I))||(S!=8&&S!=11))return true;
        const auto* Paired=Model.Equipped(S==8?6:9);
        return Paired&&(IsDualPistol(*Paired)||UsesKukriMoveset(*Paired)||UsesStaffMelee(*Paired)||(IsWoodenTorch(I)&&IsAlchemySpellbook(*Paired)));
    };
    for(int32 S=0;S<SlotNames().Num();++S)if(AutoSlot(S)&&!Model.Equipped(S))return S;
    for(int32 S=0;S<SlotNames().Num();++S)if(AutoSlot(S))return S;
    return INDEX_NONE;
}

bool UColdSteelStatusModel::DefaultAction(const FString& Id)
{
    const auto* Found=FindItem(Id);if(!Found)return false;
    if(Found->Place==4)return TransferWarehouse(Id,0);
    const auto I=*Found;
    // 装备槽：储物/焚化/马匹背包会话打开时按面板文案“存入当前容器”处理；否则自动卸下
    // （背包优先，背包满时兜底到夹层）。
    if((bWarehouseOpen||bIncineratorOpen||(bMountBagOpen&&OpenStorageCapacity()>0))&&(I.Place==0||I.Place==1||I.Place==ColdSteelCompartment::Place))return TransferWarehouse(Id,4);
    if(I.Place==1)return MoveItem(Id,0,-1);
    // 背包格与装备夹层（Place 5）同语义：右键/双击/Enter/物品菜单都走这里。
    // 夹层来源的穿戴由 ProposeMove 路由到 Compartment::Transfer（目的地 1），
    // 不需要先回背包；被换下的装备按夹层原格/背包回填。
    if(I.Place!=0&&I.Place!=ColdSteelCompartment::Place)return false;
    if(IsAfternoonNotebook(I))
    {
        auto* PC=RuntimePawn()?Cast<APlayerController>(RuntimePawn()->GetController()):nullptr;
        if(!PC&&!RuntimePawn()&&GetWorld())PC=GetWorld()->GetFirstPlayerController();
        const bool bOpen=UAfternoonNotebookReader::Open(PC);
        Message=bOpen?TEXT("已摊开《午后的笔记本》"):TEXT("当前无法翻阅《午后的笔记本》");
        return bOpen;
    }
    if(Text(I,TEXT("category"))==TEXT("consumable")||(Text(I,TEXT("category"))==TEXT("tool")&&!IsEquippedProductionTool(I)))return UseItem(Id);
    if(Text(I,TEXT("category"))==TEXT("enhancement"))
    {
        Message=I.Definition.StartsWith(TEXT("enchant_scroll_"))?TEXT("附魔卷轴请在强化台的附魔页使用"):TEXT("强化道具请在强化台使用");
        return false;
    }
    if(auto* Pawn=RuntimePawn();Pawn && Pawn->GetNetMode()==NM_Client && (CanEquip(I,6)||CanEquip(I,8)))
    {
        auto* PS=Pawn->GetPlayerState<AColdSteelPlayerState>();
        const bool Queued=PS && PS->RequestWeaponLoadout(Id,INDEX_NONE);
        Message=Queued?TEXT("正在同步装备"):TEXT("暂时无法换装");
        return Queued;
    }
    const int32 Slot=QuickEquipSlot(*this,I);
    if(Slot!=INDEX_NONE)return MoveItem(Id,1,Slot);
    Message=TEXT("该物品不能穿戴或使用");return false;
}
