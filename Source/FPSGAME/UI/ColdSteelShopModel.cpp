#include "ColdSteelShopModel.h"
#include "ColdSteelShopCatalog.h"
#include "../Items/ScrollEconomy.h"
#include "../Items/ModificationPlans.h"
#include "../Items/PortableJournal.h"
#include "../FPSWeatherManager.h"
#include "EngineUtils.h"
#include "../FPSGAMECharacter.h"
#include "../NPC/VillageArtisanMerchant.h"
#include "../NPC/VillageBaker.h"
#include "../WorldGeneration/VillageGunshopServices.h"
#include "../NPC/VillageHerbalist.h"
#include "../NPC/VillageTailorClerk.h"
#include "../NPC/VillageTavernKeeper.h"
#include "../NPC/VillageTavernChef.h"
#include "../NPC/ResidentConversation.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Multiplayer/ColdSteelInventoryRequestTypes.h"
#include "GameFramework/PlayerController.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelCurrency.h"
#include "ColdSteelItemReadCache.h"
#include "../Items/FoodSpoilage.h"
#include "../Weapons/WoodenTorchItem.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "TimerManager.h"
using namespace ColdSteelInventory;

namespace
{
int64 ShopUnitPrice(const FColdSteelItem& Item)
{
    const double Price = Number(Item, TEXT("price"), 0.);
    return FMath::IsFinite(Price) && Price >= 1 && Price <= 1000000000. ? FMath::FloorToInt64(Price) : 0;
}

bool IsTavernSellableFoodOrDrink(const FColdSteelItem& Base)
{
    if (Base.Data.IsEmpty()) return false;
    if (Text(Base, TEXT("category")) != TEXT("consumable")) return false;
    if (Base.Definition.Contains(TEXT("potion"), ESearchCase::IgnoreCase)
        || Base.Definition.Contains(TEXT("elixir"), ESearchCase::IgnoreCase))
    {
        return false;
    }
    const FString Type = Text(Base, TEXT("type"));
    if (Type.Contains(TEXT("药水")) || Type.Contains(TEXT("药剂"))
        || Type.Contains(TEXT("合剂")) || Type.Contains(TEXT("灵药")))
    {
        return false;
    }
    bool bHasFoodOrDrinkEffect = false;
    if (const auto Json = ColdSteelItemData::Read(Base.Data))
    {
        const TSharedPtr<FJsonObject>* Effect = nullptr;
        if (Json->TryGetObjectField(TEXT("useEffect"), Effect) && Effect && Effect->IsValid())
        {
            auto PositiveField = [&](const TCHAR* Key)
            {
                double Value = 0.;
                return (*Effect)->TryGetNumberField(Key, Value) && FMath::IsFinite(Value) && Value > 0.;
            };
            if (PositiveField(TEXT("hp")) || PositiveField(TEXT("maxHpPercent"))
                || PositiveField(TEXT("mp")) || PositiveField(TEXT("maxMpPercent")))
            {
                return false;
            }
            bHasFoodOrDrinkEffect = PositiveField(TEXT("hunger"))
                || PositiveField(TEXT("maxHungerPercent"))
                || PositiveField(TEXT("hydration"))
                || PositiveField(TEXT("alcohol"));
        }
    }
    return Type == TEXT("食物") || Type == TEXT("饮料") || Type == TEXT("酒饮")
        || Number(Base, TEXT("alcohol"), 0.) > 0.
        || bHasFoodOrDrinkEffect;
}
}

struct FColdSteelMenuOffer
{
    const TCHAR* Definition;
    int64 PriceIfUnlisted = 0;

    int64 Price(const FColdSteelItem& Item) const
    {
        if (Item.Data.IsEmpty()) return 0;
        const int64 CatalogPrice = ShopUnitPrice(Item);
        return CatalogPrice > 0 ? CatalogPrice : PriceIfUnlisted;
    }
};

struct FColdSteelResidentMenu
{
    TConstArrayView<FColdSteelMenuOffer> Offers;
    const TCHAR* BuyMode;
    const TCHAR* Title;
    const TCHAR* BuyPrompt;
    const TCHAR* ReachPrompt;
    const TCHAR* InvalidOffer;
    const TCHAR* SellMode = nullptr;
    const TCHAR* SaleSectionTitle = nullptr;
    const TCHAR* SaleEmptyHint = nullptr;
    const TCHAR* SaleInfoHint = nullptr;
    const TCHAR* SellRejectPrompt = nullptr;
    bool (*AcceptsSaleItem)(const FColdSteelItem& BaseCatalogItem) = nullptr;
    const TCHAR* CannotSellPrompt = nullptr;
    TConstArrayView<const TCHAR* const> (*BlueprintOffersFn)() = nullptr;

    const FColdSteelMenuOffer* FindOffer(const FString& Definition) const
    {
        return Offers.FindByPredicate([&Definition](const auto& Offer) { return Definition == Offer.Definition; });
    }

    const TCHAR* FindOfferDefinition(const FString& Definition) const
    {
        if (const auto* Offer = FindOffer(Definition)) return Offer->Definition;
        if (BlueprintOffersFn)
        {
            for (const TCHAR* PlanDef : BlueprintOffersFn())
            {
                if (Definition == PlanDef) return PlanDef;
            }
        }
        return nullptr;
    }

    int64 OfferPrice(const FString& Definition, const FColdSteelItem& Item) const
    {
        if (const auto* Offer = FindOffer(Definition)) return Offer->Price(Item);
        if (BlueprintOffersFn)
        {
            for (const TCHAR* PlanDef : BlueprintOffersFn())
            {
                if (Definition == PlanDef) return ShopUnitPrice(Item);
            }
        }
        return 0;
    }
};

namespace
{
constexpr FColdSteelMenuOffer BakerMenu[] = {
    {TEXT("bread")}, {TEXT("baguette_bread")}
};

constexpr FColdSteelMenuOffer GunshopStock[] = {
    {TEXT("ue_m1911"), 1650}, {TEXT("ue_desert_eagle"), 4250}, {TEXT("ue_super90"), 3200}, {TEXT("ue_725"), 2200},
    {TEXT("ue_akm"), 4000}, {TEXT("ue_m16a2"), 4400}
};

const FColdSteelResidentMenu GunshopMenu = {
    MakeArrayView(GunshopStock), TEXT("gunshop.buy"), TEXT("村庄枪店"), TEXT("选择一件枪械或通用改造设计图，确认后从柜台购入。"),
    TEXT("请回到枪店柜台前再购买"), TEXT("请选择货架上的一件枪械或设计图"),
    nullptr, nullptr, nullptr, nullptr, nullptr, nullptr, nullptr,
    &ColdSteelShopCatalog::GunshopSpecialModPlans
};

constexpr FColdSteelMenuOffer TavernMenu[] = {
    {TEXT("afternoon_notebook"), 1},
    {TEXT("roasted_sausage"), 14}, {TEXT("roasted_chicken_leg"), 22},
    {TEXT("roasted_lamb_ribs"), 22}, {TEXT("roasted_large_lamb"), 40},
    {TEXT("mineral_water"), 30}, {TEXT("soda_can"), 25},
    {TEXT("beer_1999"), 36}, {TEXT("beer_dalishi"), 58}, {TEXT("wine_baifei"), 68}, {TEXT("liquor_chongtian"), 118}
};

constexpr FColdSteelMenuOffer HerbalistMenu[] = {
    {TEXT("hp_potion")},         {TEXT("mp_potion")},
    {TEXT("hp_potion_medium")},  {TEXT("mp_potion_medium")},
    {TEXT("hp_potion_high")},    {TEXT("mp_potion_high")},
    {TEXT("hp_potion_special")}, {TEXT("mp_potion_special")},
    {TEXT("alchemy_pure_base_fluid"), 60},
    {TEXT("alchemy_redvein_extract"), 80},
    {TEXT("alchemy_compound_stabilizer"), 70},
    {TEXT("alchemy_silverleaf_essence"), 180}
};

const FColdSteelResidentMenu BakeryShopMenu = {
    MakeArrayView(BakerMenu), TEXT("baker.buy"), TEXT("村庄面包屋"), TEXT("选好面包和数量后购买。"),
    TEXT("请回到面包屋柜台前再购买"), TEXT("请选择货架上的面包，购买数量为 1～99")
};
const FColdSteelResidentMenu TavernShopMenu = {
    MakeArrayView(TavernMenu), TEXT("tavern.buy"), TEXT("酒馆餐酒"),
    TEXT("选好餐食、饮品与数量后购买；下方可出售背包中的食物与饮品（不含药水）。"),
    TEXT("请回到酒馆柜台前再交易"), TEXT("请选择菜单上的餐食或饮品，购买数量为 1～99"),
    TEXT("tavern.sell"),
    TEXT("收购食物与饮品"),
    TEXT("拖入或右键背包中的食物与饮品（酒、矿泉水、汽水等，不含药水）"),
    TEXT("仅收购食物与饮品（不含药水），拖入或右键加入待售"),
    TEXT("酒馆仅收购食物与饮品（酒水、矿泉水、汽水等），不收购药水或其他物品"),
    &IsTavernSellableFoodOrDrink,
    TEXT("仅可出售背包或夹层中有售价的食物与饮品")
};
const FColdSteelResidentMenu HerbalistShopMenu = {
    MakeArrayView(HerbalistMenu), TEXT("herbalist.buy"), TEXT("林芷药铺"), TEXT("选择成品药水或炼药原料与购买数量。"),
    TEXT("请回到林芷身边再购买"), TEXT("请选择货架上的药水或炼药原料，购买数量为 1～99")
};

bool IsTailorSellableFabricOrApparel(const FColdSteelItem& Base)
{
    if (Base.Data.IsEmpty()) return false;
    if (Base.Definition.StartsWith(TEXT("tailor_fabric_"))) return true;
    const FString Slot = Text(Base, TEXT("slot")).IsEmpty() ? Text(Base, TEXT("equipSlot")) : Text(Base, TEXT("slot"));
    return Slot == TEXT("armor") || Slot == TEXT("pants") || Slot == TEXT("boots")
        || Slot == TEXT("gloves") || Slot == TEXT("helmet") || Slot == TEXT("backpack") || Slot == TEXT("belt");
}

constexpr FColdSteelMenuOffer TailorShopStock[] = {
    // 2026-12-25: 服装店仅售卖 Lv1 粗亚麻布与 Lv2 加密帆布；Lv3~Lv6 高阶面料经探索搜刮获取（仍支持全部 6 阶回收）。
    {TEXT("tailor_fabric_linen"), 20},
    {TEXT("tailor_fabric_canvas"), 90},
    {TEXT("ue_field_sweater"), 35},
    {TEXT("ue_field_sweater_charcoal"), 35},
    {TEXT("ue_work_jacket"), 55},
    {TEXT("ue_jeans"), 38},
    {TEXT("ue_cargo_pants"), 42},
    {TEXT("ue_smoke_grey_capri"), 40},
    {TEXT("ue_leather_pants"), 50},
    {TEXT("ue_boots"), 45},
    {TEXT("ue_leather_boots"), 55},
    {TEXT("ue_casual_sneakers"), 28},
    {TEXT("ue_field_gloves"), 20},
    {TEXT("ue_field_gloves_black"), 20},
    {TEXT("ue_original_gloves"), 20},
    {TEXT("ue_field_hat"), 28},
    {TEXT("ue_ranger_feather_hat"), 28},
    {TEXT("ue_charcoal_sports_cap"), 25},
    {TEXT("ue_simple_sling_bag"), 35},
    {TEXT("ue_portable_backpack"), 60}
};

const FColdSteelResidentMenu TailorShopMenu = {
    MakeArrayView(TailorShopStock), TEXT("tailor.buy"), TEXT("素妍高定服装店"),
    TEXT("选购基础缝纫布料（粗亚麻布、加密帆布）与成衣鞋帽（成衣逐件购买，布料 1～99）；下方可回收各阶布料与衣物装备。"),
    TEXT("请回到服装店员身边再交易"),
    TEXT("请选择货架上的布料或成衣（成衣仅限逐件购买，布料 1～99）"),
    TEXT("tailor.sell"),
    TEXT("回收布料与衣物"),
    TEXT("拖入或右键背包中的布料、成衣、鞋靴、手套、帽饰、腰带或背包"),
    TEXT("仅回收缝纫布料与穿戴衣物，拖入或右键加入待售"),
    TEXT("服装店仅回收缝纫布料与穿戴衣物装备，不收购武器或其他杂物"),
    &IsTailorSellableFabricOrApparel,
    TEXT("仅可回收背包或夹层中有售价的布料与衣物；已装备物品请先卸下")
};

const FColdSteelResidentMenu StableMenu = {
    {}, TEXT("stable.buy"), TEXT("东门马市"), TEXT("买下的马匹可在马匹栏选择出战。"),
    TEXT("请回到马厩管理员身边再购买"), TEXT("今日马匹已更换，请重新选择")
};

constexpr FColdSteelMenuOffer StableTackStock[] = {
    {TEXT("stable_horseshoes"), 180},
    {TEXT("stable_saddle"), 360},
    {TEXT("stable_barding"), 480},
    {TEXT("stable_saddlebags"), 320}
};

const FColdSteelResidentMenu StableTackMenu = {
    MakeArrayView(StableTackStock), TEXT("stable.tack.buy"), TEXT("东门马具铺"),
    TEXT("选择马具购入；在马匹详情界面装配后立即生效，四件成套。"),
    TEXT("请回到马厩管理员身边再购买"), TEXT("请选择货架上的一件马具")
};
AFPSWeatherManager* MarketClock(UWorld* World)
{
    if(World)for(TActorIterator<AFPSWeatherManager> It(World);It;++It)return *It;
    return nullptr;
}

constexpr FColdSteelMenuOffer ChefShopStock[] = {
    {TEXT("seasoning_salt"), 8},
    {TEXT("seasoning_sugar"), 10},
    {TEXT("seasoning_oil"), 12},
    {TEXT("seasoning_vinegar"), 10}
};

const FColdSteelResidentMenu ChefShopMenu = {
    MakeArrayView(ChefShopStock), TEXT("chef.buy"), TEXT("主厨调料架"),
    TEXT("选购细海盐、细蔗糖、菜籽清油与陈酿香醋（1～99 份），备齐后即可上灶爆炒或文火慢炖。"),
    TEXT("请回到主厨巴纳比身边再购买"),
    TEXT("请选择货架上的厨房调料，购买数量为 1～99")
};

const FColdSteelResidentMenu* MenuForSeller(const AActor* Seller)
{
    if (!IsValid(Seller)) return nullptr;
    if (const auto* Counter = Cast<AVillageGunshopCounter>(Seller)) return Counter->IsOpen() ? &GunshopMenu : nullptr;
    if (StableHorseMarket::IsSeller(Seller)) return &StableMenu;
    if (Seller->IsA<AVillageBaker>()) return &BakeryShopMenu;
    if (Seller->IsA<AVillageTavernKeeper>()) return &TavernShopMenu;
    if (Seller->IsA<AVillageTavernChef>()) return &ChefShopMenu;
    if (Seller->IsA<AVillageHerbalist>()) return &HerbalistShopMenu;
    if (Seller->IsA<AVillageTailorClerk>()) return &TailorShopMenu;
    return nullptr;
}
}

bool UColdSteelShopModel::OpenProfile()
{
    EndSession();
    Model = GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if (!Model) return false;
    bOpen = true;
    ProfileHandle = Model->OnChanged.AddUObject(this, &ThisClass::ProfileChanged);
    return true;
}

void UColdSteelShopModel::BeginSession()
{
    if (!OpenProfile()) return;
    for (const TCHAR* Id : {TEXT("bread"), TEXT("baguette_bread"), TEXT("mineral_water"), TEXT("soda_can")})
    {
        auto Item = Model->CreateItem(Id);
        if (!Item.Data.IsEmpty()) Shelf.Add(MoveTemp(Item));
    }
    Message = TEXT("拖动或右键加入待售栏，确认成交前物品仍在背包中");
    OnChanged.Broadcast();
}

FString UColdSteelShopModel::MerchantName() const
{
    if (Menu) return Menu->Title;
    const auto* Seller = Merchant.Get();
    return Seller ? Seller->MerchantName() : TEXT("商店");
}

bool UColdSteelShopModel::BeginArtisanSession(AVillageArtisanMerchant* Seller)
{
    auto* PC = GetGameInstance()->GetFirstLocalPlayerController();
    if (!IsValid(Seller) || !Seller->CanTradeWith(PC ? PC->GetPawn() : nullptr) || !OpenProfile()) return false;
    Merchant = Seller;
    ResidentConversation::SetLocalFacing(Seller,PC);
    BuyerPawn = PC->GetPawn();
    StockHandle = Seller->OnStockChanged.AddUObject(this, &ThisClass::RefreshArtisanStock);
    Message = Seller->IsCarpenterMerchant()
        ? TEXT("弓和法杖按基础品质出售，伐木斧可直接装备。买下一件后会补货。")
        : TEXT("武器逐件定质，十字镐按工具出售。买下一件后会补货。");
    RefreshArtisanStock();
    return true;
}

bool UColdSteelShopModel::BeginTavernSession(AVillageTavernKeeper* Seller)
{
    return BeginMenuSession(Seller);
}

bool UColdSteelShopModel::BeginChefShopSession(AVillageTavernChef* Seller)
{
    return BeginMenuSession(Seller);
}

bool UColdSteelShopModel::BeginBakerSession(AVillageBaker* Seller)
{
    return BeginMenuSession(Seller);
}

bool UColdSteelShopModel::BeginGunshopSession(AVillageGunshopCounter* Counter)
{
    return BeginMenuSession(Counter);
}

bool UColdSteelShopModel::SellsSingleItems() const
{
    return IsArtisanShop() || Menu == &GunshopMenu || Menu == &StableTackMenu;
}

bool UColdSteelShopModel::SellsSingleItem(const FColdSteelItem& Item) const
{
    if (SellsSingleItems() || IsAfternoonNotebook(Item) || ModificationPlans::IsPlan(Item.Definition)) return true;
    if (!IsTailorShop()) return false;
    const int64 StackCap = FMath::Max<int64>(1, FMath::RoundToInt64(Number(Item, TEXT("stack_max"), Number(Item, TEXT("maxStack"), 1.))));
    return StackCap <= 1;
}

bool UColdSteelShopModel::BeginHerbalistSession(AVillageHerbalist* Seller)
{
    return BeginMenuSession(Seller);
}

bool UColdSteelShopModel::BeginTailorShopSession(AVillageTailorClerk* Seller)
{
    return BeginMenuSession(Seller);
}

bool UColdSteelShopModel::IsTavernShop() const { return Menu == &TavernShopMenu; }
bool UColdSteelShopModel::IsChefShop() const { return Menu == &ChefShopMenu; }
bool UColdSteelShopModel::IsHerbalistShop() const { return Menu == &HerbalistShopMenu; }
bool UColdSteelShopModel::IsTailorShop() const { return Menu == &TailorShopMenu; }
bool UColdSteelShopModel::IsTailorShopOffer(const FString& Definition) { return TailorShopMenu.FindOffer(Definition) != nullptr; }
bool UColdSteelShopModel::IsPurchaseOnly() const { return Menu != nullptr && Menu->SellMode == nullptr; }

FString UColdSteelShopModel::SaleSectionTitle() const
{
    return Menu && Menu->SaleSectionTitle ? FString(Menu->SaleSectionTitle) : FString(TEXT("待售物品"));
}

FString UColdSteelShopModel::SaleEmptyHint() const
{
    return Menu && Menu->SaleEmptyHint ? FString(Menu->SaleEmptyHint) : FString(TEXT("拖入物品，或右键背包物品加入待售栏"));
}

FString UColdSteelShopModel::SaleInfoHint() const
{
    return Menu && Menu->SaleInfoHint ? FString(Menu->SaleInfoHint) : FString(TEXT("拖入或右键背包物品加入待售"));
}

bool UColdSteelShopModel::IsStableShop() const { return Menu==&StableMenu; }
bool UColdSteelShopModel::IsStableTackShop() const { return Menu==&StableTackMenu; }
bool UColdSteelShopModel::BeginStableSession(AActor* Seller)
{
    return StableHorseMarket::IsSeller(Seller) && BeginMenuSession(Seller,&StableMenu);
}
bool UColdSteelShopModel::BeginStableTackSession(AActor* Seller)
{
    return StableHorseMarket::IsSeller(Seller) && BeginMenuSession(Seller,&StableTackMenu);
}
bool UColdSteelShopModel::RefreshHorseOffers()
{
    if(!IsStableShop()||!Model)return false;
    if(!StableClock.IsValid())StableClock=MarketClock(GetWorld());
    if(StableClock.IsValid() && !StableClock->IsWeatherStateReady())return false;
    const int32 Day=StableClock.IsValid()?StableClock->GetScheduleDay():INDEX_NONE;
    const FGuid Profile=Model->ProfileView().NetworkProfileId;
    if(Day==StableDay && Profile==StableProfile)return false;
    StableDay=Day;StableProfile=Profile;
    StableOffers=StableHorseMarket::Stock(Profile,Day);
    return true;
}
bool UColdSteelShopModel::BeginMenuSession(AActor* Seller, const FColdSteelResidentMenu* OverrideMenu)
{
    const auto* NewMenu = OverrideMenu ? OverrideMenu : MenuForSeller(Seller);
    auto* PC = GetGameInstance()->GetFirstLocalPlayerController();
    if (!NewMenu || !PC || !ResidentConversation::CanReach(PC->GetPawn(), Seller) || !OpenProfile()) return false;
    Menu = NewMenu;
    MenuSeller = Seller;
    ResidentConversation::SetLocalFacing(Seller,PC);
    BuyerPawn = PC->GetPawn();
    for (const auto& Offer : Menu->Offers)
    {
        auto Item = Model->CreateItem(Offer.Definition);
        if (Offer.Price(Item) > 0) Shelf.Add(MoveTemp(Item));
    }
    if (Menu->BlueprintOffersFn)
    {
        for (const TCHAR* PlanDef : Menu->BlueprintOffersFn())
        {
            auto Item = Model->CreateItem(PlanDef);
            if (!Item.Data.IsEmpty() && ShopUnitPrice(Item) > 0) Shelf.Add(MoveTemp(Item));
        }
    }
    RefreshHorseOffers();
    Message = Menu->BuyPrompt;
    OnChanged.Broadcast();
    return true;
}

void UColdSteelShopModel::WatchSeller(FSimpleDelegate OnLeft)
{
    if (!HasResidentMenu() && !IsArtisanShop()) return;
    GetWorld()->GetTimerManager().SetTimer(ReachTimer, FTimerDelegate::CreateWeakLambda(this, [this, OnLeft]()
    {
        if (!OnLeft.IsBound()) EndSession();
        else if (SellerHasLeft()) OnLeft.Execute();
        else if (RefreshHorseOffers()) {Message=StableMenu.BuyPrompt;OnChanged.Broadcast();}
    }), .25f, true);
}

bool UColdSteelShopModel::SellerHasLeft() const
{
    const AActor* Seller = HasResidentMenu() ? MenuSeller.Get() : Merchant.Get();
    const auto* PC = GetGameInstance()->GetFirstLocalPlayerController();
    if (!Seller || !PC || !BuyerPawn.IsValid() || PC->GetPawn() != BuyerPawn.Get()) return true;
    return !ResidentConversation::CanReach(PC->GetPawn(), Seller);
}

void UColdSteelShopModel::RefreshArtisanStock()
{
    Shelf.Reset();
    if (const auto* Seller = Merchant.Get())
        for (const auto& Offer : Seller->Stock())
        {
            FColdSteelItem Item;
            if (Seller->MakeStockItem(*Model, Offer, Item)) Shelf.Add(MoveTemp(Item));
        }
    OnChanged.Broadcast();
}

void UColdSteelShopModel::EndSession()
{
    if (auto* World = GetWorld()) World->GetTimerManager().ClearTimer(ReachTimer);
    ResidentConversation::SetLocalFacing(MenuSeller.IsValid()?MenuSeller.Get():Merchant.Get(),nullptr);
    if (Merchant.IsValid()) Merchant->OnStockChanged.Remove(StockHandle);
    StockHandle.Reset(); Merchant.Reset();
    StableClock.Reset();StableOffers.Reset();StableDay=INDEX_NONE;StableProfile.Invalidate();
    MenuSeller.Reset();
    BuyerPawn.Reset();
    Menu = nullptr;
    if (Model && ProfileHandle.IsValid()) Model->OnChanged.Remove(ProfileHandle);
    ProfileHandle.Reset();
    bOpen = false; Basket.Reset(); Shelf.Reset(); SaleRules.Reset(); ++BasketRevision;
    bCommitting=false;bPendingSale=false;
}

void UColdSteelShopModel::Deinitialize() { EndSession(); OnChanged.Clear(); Super::Deinitialize(); }

int64 UColdSteelShopModel::BuyPrice(const FString& Definition) const
{
    const auto* Item = Shelf.FindByPredicate([&Definition](const auto& I) { return I.Definition == Definition; });
    if (!Item) return 0;
    if (HasResidentMenu())
    {
        const auto* Offer = Menu->FindOffer(Definition);
        return Offer ? Offer->Price(*Item) : 0;
    }
    return ShopUnitPrice(*Item);
}

const UColdSteelShopModel::FSaleRule& UColdSteelShopModel::SaleRuleFor(const FString& Definition) const
{
    if (const auto* Cached = SaleRules.Find(Definition)) return *Cached;
    const auto Base = Model->CreateItem(Definition);
    // Search collectibles carry an authored recovery value. Read the trusted
    // catalogue, not an instance's saved/client-supplied price fields.
    const bool bScroll = ColdSteelScrollEconomy::IsScroll(Definition);
    const double SellValue = bScroll || Definition.StartsWith(TEXT("search_"))
        ? Number(Base, TEXT("sell_souls"), Number(Base, TEXT("price"), 0) * (bScroll ? 1. : .5))
        : Number(Base, TEXT("price"), 0) * .5;
    const double BasePrice = Base.Data.IsEmpty() || Flag(Base, TEXT("unsellable")) || Flag(Base, TEXT("questItem"))
        ? 0. : SellValue;
    const bool bAccepted = !Menu || !Menu->AcceptsSaleItem || Menu->AcceptsSaleItem(Base);
    if (SaleRules.Num() >= 128) SaleRules.Reset();
    return SaleRules.Add(Definition, FSaleRule{BasePrice, Number(Base, TEXT("maxUses"), 1), bAccepted});
}

bool UColdSteelShopModel::PassesSaleFilter(const FColdSteelItem& Item) const
{
    if (!Model || Item.bIncineratorAmmo || ColdSteelCurrency::IsCurrency(Item.Definition)) return false;
    return SaleRuleFor(Item.Definition).bAcceptedByShop;
}

int64 UColdSteelShopModel::SellPrice(const FColdSteelItem& Item) const
{
    if (!Model || Item.bIncineratorAmmo || ColdSteelCurrency::IsCurrency(Item.Definition)) return 0;
    const auto& Rule = SaleRuleFor(Item.Definition);
    double Price = Rule.BasePrice;
    const double MaxUses = Rule.MaxUses;
    if (MaxUses > 1) Price *= FMath::Clamp(Number(Item, TEXT("remainingUses"), MaxUses) / MaxUses, 0., 1.);
    return FMath::IsFinite(Price) && Price >= 1 && Price <= double(ColdSteelCurrency::MaxSouls)
        ? FMath::FloorToInt64(Price) : 0;
}

bool UColdSteelShopModel::CanSell(const FColdSteelItem& Item) const
{
    if (IsPurchaseOnly() || !Model) return false;
    if ((Item.Place != 0 && Item.Place != ColdSteelCompartment::Place) || !Item.Container.IsEmpty()
        || Item.Count <= 0 || Flag(Item, TEXT("unsellable")) || Flag(Item, TEXT("questItem")))
    {
        return false;
    }
    if (!PassesSaleFilter(Item)) return false;
    if (ColdSteelFood::LifetimeDays(Item) > 0. && ColdSteelFood::IsExpired(Item, ColdSteelFood::Clock(Model)))
    {
        return false;
    }
    return SellPrice(Item) > 0;
}

bool UColdSteelShopModel::Fail(const FString& Reason)
{ Message = Reason; OnChanged.Broadcast(); return false; }

bool UColdSteelShopModel::CanTrade()
{
    if (!bOpen || !Model || bCommitting) return false;
    if (HasResidentMenu())
    {
        const auto* PC = GetGameInstance()->GetFirstLocalPlayerController();
        if (!PC || PC->GetPawn() != BuyerPawn.Get() || !ResidentConversation::CanReach(PC->GetPawn(), MenuSeller.Get()))
            return Fail(Menu->ReachPrompt);
    }
    if (IsArtisanShop())
    {
        const auto* PC = GetGameInstance()->GetFirstLocalPlayerController();
        if (!Merchant.IsValid() || !PC || PC->GetPawn() != BuyerPawn.Get() || !Merchant->CanTradeWith(PC->GetPawn()))
            return Fail(TEXT("请回到工匠身边再交易"));
    }
    if(Model->IsCampfireInventoryPending())return Fail(TEXT("上一笔物品操作正在结算"));
    return true;
}

bool UColdSteelShopModel::AddToSale(const FString& Id)
{
    if (!bOpen || !Model || bCommitting || IsPurchaseOnly()) return false;
    const auto* Item = Model->FindItem(Id);
    if (!Item) return Fail(TEXT("未找到该物品"));
    if (HasResidentMenu() && Menu->AcceptsSaleItem && !PassesSaleFilter(*Item))
    {
        return Fail(Menu->SellRejectPrompt ? FString(Menu->SellRejectPrompt) : FString(TEXT("该商店不收购此物品")));
    }
    if (ColdSteelFood::LifetimeDays(*Item) > 0. && ColdSteelFood::IsExpired(*Item, ColdSteelFood::Clock(Model)))
    {
        return Fail(TEXT("已腐败变质的食物无法出售"));
    }
    if (!CanSell(*Item))
    {
        if (HasResidentMenu() && Menu->CannotSellPrompt)
        {
            return Fail(Menu->CannotSellPrompt);
        }
        return Fail(TEXT("仅可出售背包或夹层中有售价的物品；已装备物品请先卸下"));
    }
    if (Basket.ContainsByPredicate([&Id](const auto& Entry) { return Entry.Id == Id; }))
        return Fail(TEXT("该物品已在待售栏中，可在下方修改数量"));
    if(Basket.Num()>=MaxSaleLines)return Fail(TEXT("单次最多出售 128 组物品，请先结算当前待售栏"));
    Basket.Add({Id, Item->Count}); ++BasketRevision;
    Message = TEXT("已加入待售栏，尚未出售"); OnChanged.Broadcast(); return true;
}

void UColdSteelShopModel::RemoveFromSale(const FString& Id)
{
    if(!bOpen||bCommitting)return;
    if (Basket.RemoveAll([&Id](const auto& Entry) { return Entry.Id == Id; }))
    { ++BasketRevision; Message = TEXT("已移出待售栏"); OnChanged.Broadcast(); }
}

bool UColdSteelShopModel::SetSaleCount(const FString& Id, int64 Count)
{
    if(!bOpen||bCommitting)return false;
    auto* Entry = Basket.FindByPredicate([&Id](const auto& E) { return E.Id == Id; });
    const auto* Item = Model ? Model->FindItem(Id) : nullptr;
    if (!Entry || !Item || Count < 1 || Count > Item->Count) return Fail(TEXT("出售数量超出持有数量"));
    if (Entry->Count != Count) { Entry->Count = Count; ++BasketRevision; OnChanged.Broadcast(); }
    return true;
}

void UColdSteelShopModel::ClearSale()
{ if(!bOpen||bCommitting)return;Basket.Reset(); ++BasketRevision; Message = TEXT("已清空待售选择，物品保留原处"); OnChanged.Broadcast(); }

void UColdSteelShopModel::ProfileChanged()
{
    if (!bOpen || bCommitting) return;
    const int32 Removed = Basket.RemoveAll([this](const auto& E)
    { const auto* I = Model->FindItem(E.Id); return !I || !CanSell(*I) || E.Count > I->Count; });
    if (Removed) { ++BasketRevision; Message = TEXT("部分物品已变化，已从待售栏移除，请重新选择"); }
    OnChanged.Broadcast();
}

bool UColdSteelShopModel::QuoteSale(FColdSteelShopQuote& Out) const
{
    Out = {}; Out.BasketRevision = BasketRevision;
    if (!bOpen || !Model || Basket.IsEmpty()) return false;
    for (const auto& Entry : Basket)
    {
        const auto* Item = Model->FindItem(Entry.Id);
        if (!Item || !CanSell(*Item) || Entry.Count < 1 || Entry.Count > Item->Count) return false;
        const int64 Price = SellPrice(*Item);
        if (Entry.Count > (ColdSteelCurrency::MaxSouls - Out.Total) / Price) return false;
        Out.Lines.Add({*Item, Entry.Count, Price}); Out.Total += Price * Entry.Count;
    }
    return Out.Total > 0;
}

bool UColdSteelShopModel::BuyHorse(FGuid Id)
{
    if(!IsStableShop() || !CanTrade())return false;
    auto* PC=GetGameInstance()->GetFirstLocalPlayerController();
    FColdSteelInventoryRequest R;
    R.Action=EColdSteelInventoryAction::Shop;R.Mode=StableMenu.BuyMode;
    R.MountId=Id;R.Target=MenuSeller.Get();R.Pawn=PC->GetPawn();R.Count=1;
    if(GetWorld()->GetNetMode()==NM_Standalone)
    {
        FString Reason;
        bool Saved;
        {
            TGuardValue<bool> Guard(bCommitting,true);
            Model->SyncRuntime();
            Saved=ExecuteNetworkTrade(Model,R,FString(),Reason);
        }
        RefreshHorseOffers();Message=Reason;OnChanged.Broadcast();
        return Saved;
    }
    auto* PS=PC->GetPlayerState<AColdSteelPlayerState>();
    bPendingSale=false;bCommitting=true;
    if(!PS || !PS->RequestInventoryAction(R)){bCommitting=false;return Fail(TEXT("交易正在等待角色同步"));}
    if(bCommitting){Message=TEXT("正在登记马匹");OnChanged.Broadcast();}
    return true;
}
bool UColdSteelShopModel::Buy(const FString& StockItemId, int32 Count)
{
    if (!CanTrade()) return false;
    const auto* Selected = Shelf.FindByPredicate([&](const auto& Item) { return Item.InstanceId == StockItemId; });
    if (!Selected) return Fail(TEXT("商品已更新，请重新选择"));
    const FString Definition = Selected->Definition;
    const int64 UnitPrice = HasResidentMenu() ? BuyPrice(Definition) : ShopUnitPrice(*Selected);
    if (UnitPrice <= 0 || Count < 1 || Count > 99) return Fail(TEXT("请选择有效商品，购买数量为 1～99"));
    if (SellsSingleItem(*Selected) && Count != 1) return Fail(TEXT("这件商品请逐件购买"));
    if(IsArtisanShop()||HasResidentMenu()||GetWorld()->GetNetMode()!=NM_Standalone)
    {
        auto* PC=GetGameInstance()->GetFirstLocalPlayerController();auto* PS=PC?PC->GetPlayerState<AColdSteelPlayerState>():nullptr;
        FColdSteelInventoryRequest R;R.Action=EColdSteelInventoryAction::Shop;R.Mode=TEXT("shop.buy");R.Definition=FName(*Definition);R.Count=Count;
        if(IsArtisanShop())
        {
            R.Mode=Merchant->TradeMode(false);R.Target=Merchant.Get();R.Item=StockItemId;
        }
        else if(HasResidentMenu())
        {
            R.Mode=Menu->BuyMode;R.Target=MenuSeller.Get();
        }
        if(GetWorld()->GetNetMode()==NM_Standalone)
        {
            R.Pawn=PC?PC->GetPawn():nullptr;
            FString Reason;
            bool Saved=false;
            {
                TGuardValue<bool> Guard(bCommitting,true);
                Model->SyncRuntime();
                Saved=ExecuteNetworkTrade(Model,R,FString(),Reason);
            }
            Message=Reason;OnChanged.Broadcast();return Saved;
        }
        bPendingSale=false;bCommitting=true;if(!PS||!PS->RequestInventoryAction(R)){bCommitting=false;return Fail(TEXT("交易正在等待角色同步"));}
        if(bCommitting){Message=TEXT("交易已提交，等待结算");OnChanged.Broadcast();}return true;
    }
    Model->SyncRuntime(); auto Next = Model->Snapshot();
    if (!ColdSteelCurrency::Debit(Next, UnitPrice * Count)) return Fail(TEXT("灵魂不足"));
    if (!Insert(Next.Items, Model->CreateItem(Definition, Count))) return Fail(TEXT("背包空间不足，未扣除灵魂"));
    bool Saved = false;
    { TGuardValue<bool> Guard(bCommitting, true); Saved = Model->CommitState(MoveTemp(Next)); }
    if (!Saved) return Fail(Model->ResultMessage());
    Message = FString::Printf(TEXT("购买成功 · 花费 %lld 灵魂"), UnitPrice * Count);
    OnChanged.Broadcast(); return true;
}

bool UColdSteelShopModel::ConfirmSale(const FColdSteelShopQuote& Quote)
{
    if (IsPurchaseOnly() || !CanTrade()) return false;
    if (Quote.BasketRevision != BasketRevision || Quote.Lines.IsEmpty()) return Fail(TEXT("待售选择已变化，请重新确认"));
    Model->SyncRuntime();
    FColdSteelShopQuote Current;
    if (!QuoteSale(Current) || Current.Total != Quote.Total || Current.Lines.Num() != Quote.Lines.Num())
        return Fail(TEXT("物品或售价已变化，请重新确认"));
    // Confirmation protects item contents on both standalone and network transactions.
    for(int32 Index=0;Index<Quote.Lines.Num();++Index)
    {
        const auto& Line=Quote.Lines[Index];const auto& Now=Current.Lines[Index];
        auto LiveItem=Now.Item;LiveItem.Cooldown=Line.Item.Cooldown;
        if(ColdSteelInventory::IsWoodenTorch(LiveItem)&&ColdSteelInventory::TorchFuelRemaining(LiveItem)>0.)
            LiveItem.TorchBurnedSeconds=Line.Item.TorchBurnedSeconds;
        if(Line.Count!=Now.Count||Line.UnitPrice!=Now.UnitPrice
            ||!FColdSteelItem::StaticStruct()->CompareScriptStruct(&LiveItem,&Line.Item,0))
            return Fail(TEXT("待售物品已变化，请重新确认"));
    }
    if(HasResidentMenu()||GetWorld()->GetNetMode()!=NM_Standalone)
    {
        auto* PC=GetGameInstance()->GetFirstLocalPlayerController();auto* PS=PC?PC->GetPlayerState<AColdSteelPlayerState>():nullptr;
        FColdSteelInventoryRequest R;R.Action=EColdSteelInventoryAction::Shop;R.Mode=TEXT("shop.sell");R.Count=Quote.Total;
        if(IsArtisanShop()){R.Mode=Merchant->TradeMode(true);R.Target=Merchant.Get();}
        else if(HasResidentMenu()){R.Mode=Menu->SellMode;R.Target=MenuSeller.Get();}
        for(const auto& Line:Quote.Lines)
        {
            auto& Entry=R.TradeItems.AddDefaulted_GetRef();Entry.Key=Line.Item.InstanceId;Entry.Value=Line.Count;
        }
        if(GetWorld()->GetNetMode()==NM_Standalone)
        {
            R.Pawn=PC?PC->GetPawn():nullptr;
            FString Reason;
            bool Saved=false;
            {
                TGuardValue<bool> Guard(bCommitting,true);
                Saved=ExecuteNetworkTrade(Model,R,FString(),Reason);
            }
            if(Saved){Basket.Reset();++BasketRevision;}
            Message=Reason;OnChanged.Broadcast();return Saved;
        }
        bPendingSale=true;PendingSaleRevision=BasketRevision;
        bCommitting=true;if(!PS||!PS->RequestInventoryAction(R)){bCommitting=false;bPendingSale=false;return Fail(TEXT("交易正在等待角色同步"));}
        if(bCommitting){Message=TEXT("交易已提交，等待结算");OnChanged.Broadcast();}return true;
    }
    auto Next = Model->Snapshot();
    for (int32 Index = 0; Index < Quote.Lines.Num(); ++Index)
    {
        const auto& Line = Quote.Lines[Index];
        auto* Item = Next.Items.FindByPredicate([&Line](const auto& I) { return I.InstanceId == Line.Item.InstanceId; });
        Item->Count -= Line.Count;
    }
    Next.Items.RemoveAll([](const auto& Item) { return Item.Count <= 0; });
    if (!ColdSteelCurrency::Credit(Next, Quote.Total)) return Fail(TEXT("灵魂余额已达上限，未出售物品"));
    bool Saved = false;
    { TGuardValue<bool> Guard(bCommitting, true); Saved = Model->CommitState(MoveTemp(Next)); }
    if (!Saved) return Fail(Model->ResultMessage());
    Basket.Reset(); ++BasketRevision;
    Message = FString::Printf(TEXT("出售成功 · 获得 %lld 灵魂"), Quote.Total);
    OnChanged.Broadcast(); return true;
}

void UColdSteelShopModel::NetworkTradeFinished(bool Success,const FString& Reason)
{
    if(!bCommitting)return;
    bCommitting=false;
    if(Success&&bPendingSale&&PendingSaleRevision==BasketRevision){Basket.Reset();++BasketRevision;}
    bPendingSale=false;if(!bOpen)return;
    RefreshHorseOffers();ProfileChanged();Message=Reason;OnChanged.Broadcast();
}
bool UColdSteelShopModel::ExecuteNetworkTrade(UColdSteelStatusModel* Profile,const FColdSteelInventoryRequest& R,const FString& HostSlot,FString& Reason)
{
    if(!Profile||!Profile->GetWorld()||Profile->GetWorld()->GetNetMode()==NM_Client)return false;
    auto* Session=NewObject<UColdSteelShopModel>(Profile->GetGameInstance());Session->Model=Profile;
    auto Next=Profile->Snapshot();int64 Credit=0,Debit=0;
    auto* Seller=Cast<AVillageArtisanMerchant>(R.Target.Get());
    const bool ArtisanBuy=IsValid(Seller)&&R.Mode==Seller->TradeMode(false);
    const bool ArtisanSale=IsValid(Seller)&&R.Mode==Seller->TradeMode(true);
    const auto* Vendor=R.Target.Get();
    const auto* SellerMenu=(StableHorseMarket::IsSeller(Vendor) && R.Mode==StableTackMenu.BuyMode)
        ? &StableTackMenu : MenuForSeller(Vendor);
    const bool MenuBuy=SellerMenu && R.Mode==SellerMenu->BuyMode;
    const bool MenuSale=SellerMenu && SellerMenu->SellMode && R.Mode==SellerMenu->SellMode;
    const bool GeneralBuy=!R.Target && R.Mode==TEXT("shop.buy");
    const bool GeneralSale=!R.Target && R.Mode==TEXT("shop.sell");
    FGuid SoldLot;
    if(ArtisanBuy||ArtisanSale)
    {
        if(Seller->GetWorld()!=Profile->GetWorld()||Profile->RuntimePawn()!=R.Pawn.Get()||!Seller->CanTradeWith(R.Pawn.Get()))
        {Reason=TEXT("请回到工匠身边再交易");return false;}
    }
    if(MenuBuy||MenuSale)
    {
        if(Vendor->GetWorld()!=Profile->GetWorld()||Profile->RuntimePawn()!=R.Pawn.Get()
            ||!ResidentConversation::CanReach(R.Pawn.Get(),Vendor))
        {Reason=SellerMenu->ReachPrompt;return false;}
    }
    FString BoughtHorse;
    if(MenuBuy && SellerMenu==&StableMenu)
    {
        const auto* Clock=MarketClock(Profile->GetWorld());
        if(!Clock){Reason=TEXT("村庄时钟尚未就绪");return false;}
        const auto Offers=StableHorseMarket::Stock(Next.NetworkProfileId,Clock->GetScheduleDay());
        const auto* Offer=Offers.FindByPredicate([&](const auto& Lot){return Lot.Horse.HorseId==R.MountId;});
        if(!Offer || R.Count!=1){Reason=StableMenu.InvalidOffer;return false;}
        auto& Roster=Next.MountRoster;
        if(Roster.Find(R.MountId)){Reason=TEXT("这匹马已经购入");return false;}
        Debit=Offer->Price;
        if(!ColdSteelCurrency::Debit(Next,Debit)){Reason=TEXT("灵魂不足");return false;}
        if(Roster.Horses.IsEmpty())Roster.Deployed=R.MountId;
        Roster.Horses.Add(Offer->Horse);
        ++Roster.Revision;
        BoughtHorse=Offer->Horse.DisplayName();
    }
    else if(ArtisanBuy||MenuBuy||GeneralBuy)
    {
        const FString Id=R.Definition.ToString();
        FColdSteelItem Item;
        int64 UnitPrice=0;
        if(ArtisanBuy)
        {
            if(R.Count!=1||!FGuid::ParseExact(R.Item,EGuidFormats::Digits,SoldLot))
            {Reason=TEXT("请选择货架上的一件商品");return false;}
            const auto* Offer=Seller->Stock().FindByPredicate([&](const auto& Entry)
            {return Entry.Definition==R.Definition&&Entry.Lot==SoldLot;});
            if(!Offer||!Seller->MakeStockItem(*Profile,*Offer,Item))
            {Reason=TEXT("这件商品已售出，请重新选择");return false;}
            UnitPrice=ShopUnitPrice(Item);
        }
        else if(MenuBuy)
        {
            const TCHAR* MatchedDef=SellerMenu->FindOfferDefinition(Id);
            if(!MatchedDef||R.Count<1||R.Count>99||!R.TradeItems.IsEmpty())
            {Reason=SellerMenu->InvalidOffer;return false;}
            Item=Profile->CreateItem(MatchedDef,1);
            const int64 StackCap=FMath::Max<int64>(1,FMath::RoundToInt64(Number(Item,TEXT("stack_max"),Number(Item,TEXT("maxStack"),1.))));
            const bool bSingleOnly=(SellerMenu==&GunshopMenu || SellerMenu==&StableTackMenu || ModificationPlans::IsPlan(Id) || (SellerMenu==&TailorShopMenu && StackCap<=1));
            if((bSingleOnly || IsAfternoonNotebook(Item)) && R.Count!=1)
            {Reason=SellerMenu->InvalidOffer;return false;}
            if(R.Count>1)Item=Profile->CreateItem(MatchedDef,R.Count);
            UnitPrice=SellerMenu->OfferPrice(Id,Item);
        }
        else
        {
            if(Id!=TEXT("bread")&&Id!=TEXT("baguette_bread")&&Id!=TEXT("mineral_water")&&Id!=TEXT("soda_can"))return false;
            if(R.Count<1||R.Count>99)return false;
            Item=Profile->CreateItem(Id,R.Count);
            UnitPrice=ShopUnitPrice(Item);
        }
        Debit=UnitPrice*R.Count;
        if(!Debit){Reason=TEXT("商品售价无效");return false;}
        if(!ColdSteelCurrency::Debit(Next,Debit)){Reason=TEXT("灵魂不足");return false;}
        if(!Insert(Next.Items,Item)){Reason=TEXT("背包空间不足，未扣除灵魂");return false;}
    }
    else if(ArtisanSale||MenuSale||GeneralSale)
    {
        if(MenuSale)Session->Menu=SellerMenu;
        if(R.TradeItems.IsEmpty()||R.TradeItems.Num()>MaxSaleLines){Reason=TEXT("单次出售数量无效，请重新选择");return false;}
        for(const auto& Entry:R.TradeItems)
        {
            auto* I=Next.Items.FindByPredicate([&](const auto& V){return V.InstanceId==Entry.Key;});
            if(!I||Entry.Value<1||Entry.Value>I->Count){Reason=TEXT("待售物品已变化");return false;}
            if(MenuSale&&SellerMenu->AcceptsSaleItem&&!Session->PassesSaleFilter(*I))
            {
                Reason=SellerMenu->SellRejectPrompt?FString(SellerMenu->SellRejectPrompt):FString(TEXT("该商店不收购此物品"));
                return false;
            }
            if(!Session->CanSell(*I)){Reason=TEXT("待售物品已变化");return false;}
            const int64 Price=Session->SellPrice(*I);
            if(Price<=0||Entry.Value>(ColdSteelCurrency::MaxSouls-Credit)/Price)return false;
            Credit+=Price*Entry.Value;I->Count-=Entry.Value;
        }
        if(Credit!=R.Count){Reason=TEXT("售价已变化，请重新确认");return false;}
        Next.Items.RemoveAll([](const auto& I){return I.Count<=0;});
        if(!ColdSteelCurrency::Credit(Next,Credit)){Reason=TEXT("灵魂已达上限，未出售物品");return false;}
    }
    else {Reason=TEXT("这笔交易已失效，请重新打开商店");return false;}
    if(!HostSlot.IsEmpty())
    {
        if(Credit>ColdSteelCurrency::MaxSouls-Next.ServerSoulCredits||Debit>ColdSteelCurrency::MaxSouls-Next.ServerSoulDebits)return false;
        Next.ServerSoulCredits+=Credit;Next.ServerSoulDebits+=Debit;
    }
    const bool Saved=(ArtisanBuy||MenuBuy||MenuSale)&&HostSlot.IsEmpty()&&Profile->GetWorld()->GetNetMode()==NM_Standalone
        ?Profile->CommitState(MoveTemp(Next)):Profile->CommitCampfireState(MoveTemp(Next),TEXT("Inventory"),HostSlot);
    if(!Saved){Reason=Profile->ResultMessage();return false;}
    if(ArtisanBuy)Seller->RestockSoldLot(SoldLot);
    if(!BoughtHorse.IsEmpty()){Reason=FString::Printf(TEXT("%s 已收入马匹栏 · 花费 %lld 灵魂"),*BoughtHorse,Debit);return true;}
    Reason=Credit>0?FString::Printf(TEXT("出售成功 · 获得 %lld 灵魂"),Credit):FString::Printf(TEXT("购买成功 · 花费 %lld 灵魂"),Debit);
    return true;
}
