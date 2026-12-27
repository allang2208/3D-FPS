#include "DesignFolioReader.h"
#include "DesignFolioOrnaments.h"
#include "../Items/EquipmentPlans.h"
#include "../Items/TacticalPlans.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "ColdSteelEnhancementSystem.h"
#include "ColdSteelStatusModel.h"
#include "CookingManualLayout.h"
#include "DesignFolioCollection.h"
#include "../FPSGAMEPlayerController.h"
#include "ColdSteelHUDWidget.h"
#include "Engine/GameInstance.h"
#include "Engine/Texture2D.h"
#include "GameFramework/PlayerController.h"
#include "Framework/Application/SlateApplication.h"
#include "Rendering/DrawElements.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Widgets/SLeafWidget.h"
#include "Styling/CoreStyle.h"

namespace DesignFolio
{
    // All hit targets and page content use the same virtual page coordinates as the printed spreads.
    constexpr float Width=2.f*CookingManualLayout::PageWidth, Height=CookingManualLayout::PageHeight;
    constexpr int32 GuardPlate = 123; // The legacy grid ends at 119. Weapon sheets own 120..122.
    constexpr int32 DesertEaglePlate = 124;
    enum ESurface { IndexArt, SteelArt, CrystalArt, SupplementArt, Marks, Equipment, TwoHandedIcons, OneHandedIcons, GuardIcon, DesertEagleIcon, CrystalIndex, ExpandedAtlas };
    static const FSoftObjectPath Plates[]={
        FSoftObjectPath(TEXT("/Game/Items/EquipmentBlueprint/Pages/Learning/T_Workshop_Start.T_Workshop_Start")),
        FSoftObjectPath(TEXT("/Game/Items/EquipmentBlueprint/Pages/Silhouettes/T_Workshop_Steel.T_Workshop_Steel")),
        FSoftObjectPath(TEXT("/Game/Items/EquipmentBlueprint/Pages/Silhouettes/T_Workshop_Crystal.T_Workshop_Crystal")),
        FSoftObjectPath(TEXT("/Game/Items/EquipmentBlueprint/Pages/Engraved/T_Workshop_Supplement.T_Workshop_Supplement")),
        FSoftObjectPath(TEXT("/Game/Items/EquipmentBlueprint/Pages/Engraved/T_Workshop_Marks.T_Workshop_Marks")),
        FSoftObjectPath(TEXT("/Game/Items/EquipmentBlueprint/Pages/Learning/T_Workshop_Equipment.T_Workshop_Equipment")),
        FSoftObjectPath(TEXT("/Game/Items/EquipmentBlueprint/Pages/TwoHanded/T_Workshop_TwoHandedIcons.T_Workshop_TwoHandedIcons")),
        FSoftObjectPath(TEXT("/Game/Items/EquipmentBlueprint/Pages/OneHanded/T_Workshop_OneHandedIcons.T_Workshop_OneHandedIcons")),
        FSoftObjectPath(TEXT("/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/Icons/T_PG_Cuirass.T_PG_Cuirass")),
        FSoftObjectPath(TEXT("/Game/Items/EquipmentBlueprint/Pages/Pistols/T_Workshop_DE50Icon.T_Workshop_DE50Icon")),
        FSoftObjectPath(TEXT("/Game/Items/EquipmentBlueprint/Pages/Learning/T_Workshop_CrystalKnown.T_Workshop_CrystalKnown")),
        FSoftObjectPath(TEXT("/Game/Items/EquipmentBlueprint/Pages/Snipers/T_Workshop_Equipment120.T_Workshop_Equipment120"))
    };
    // Sheet numbers are stable across profiles. Only learned records receive a
    // physical page, a texture request and a clickable entry in the current book.
    // The order within each edition matches Pages/<folder>/pages.json.
    struct FEdition
    {
        ESection Section;
        const TCHAR* Folder;
        TArray<FString> Products;
    };
    static const FEdition Editions[] = {
        { ESection::TwoHanded, TEXT("TwoHanded"),
            { TEXT("ue_forged_steel_greatsword"), TEXT("ue_frost_crystal_sword"), TEXT("ue_highland_claymore"),
              TEXT("ue_rune_sword"), TEXT("ue_xuanchi_zhenyue"), TEXT("ue_tang_dao"), TEXT("ue_zhanmadao"),
              TEXT("ue_steel_warhammer"), TEXT("ue_runebound_warhammer"), TEXT("ue_thunder_god_hammer") } },
        { ESection::OneHanded, TEXT("OneHanded"),
            { TEXT("ue_kukri"), TEXT("ue_tactical_hatchet"), TEXT("ue_crystal_dagger") } },
        { ESection::Shield, TEXT("Shields"), { TEXT("ue_wooden_buckler") } },
        { ESection::Staff, TEXT("Staffs"), { TEXT("ue_apprentice_staff") } },
        { ESection::Rifle, TEXT("Rifles"),
            { TEXT("ue_m4a1"), TEXT("ue_akm"), TEXT("ue_qbz191"), TEXT("ue_m16a2"),
              TEXT("ue_hk416"), TEXT("ue_a762"), TEXT("ue_ash12") } },
        { ESection::Sniper, TEXT("Snipers"),
            { TEXT("ue_svd"), TEXT("ue_svch"), TEXT("ue_m24") } },
        { ESection::Pistol, TEXT("Pistols"),
            { TEXT("ue_m1911"), TEXT("ue_g18"), TEXT("ue_pit_viper2011"),
              TEXT("ue_dan_wesson715"), TEXT("ue_rsh12"), TEXT("ue_desert_eagle") } },
        { ESection::Shotgun, TEXT("Shotguns"),
            { TEXT("ue_super90"), TEXT("ue_m870"), TEXT("ue_saiga12k") } },
        { ESection::MachineGun, TEXT("MachineGuns"),
            { TEXT("ue_m249"), TEXT("ue_pkm_lowpoly"), TEXT("ue_lmg201") } },
        { ESection::Bow, TEXT("Bows"),
            { TEXT("bow_dark"), TEXT("bow_woodsteel"), TEXT("bow_frontier_compound") } },
        { ESection::Backpacks, TEXT("Backpacks"),
            { TEXT("ue_simple_sling_bag"), TEXT("ue_mountain_backpack"), TEXT("ue_portable_backpack"),
              TEXT("ue_expedition_backpack"), TEXT("ue_pathfinder_backpack"), TEXT("ue_farreach_backpack"),
              TEXT("ue_special_duty_backpack") } }
    };
    static const FEdition* FindEdition(const FString& Output, int32& Order)
    {
        for (const FEdition& Edition : Editions)
        {
            Order = Edition.Products.IndexOfByKey(Output);
            if (Order != INDEX_NONE) return &Edition;
        }
        return nullptr;
    }
    static const FLinearColor Navy=FLinearColor::FromSRGBColor(FColor(28,66,76));
    static FString BoundLabel(const FString& Text,int32 Limit)
    {
        return Text.Len()<=Limit ? Text : Text.Left(Limit-1)+TEXT("…");
    }
}

// The same Slate pass is used for both faces of a turning leaf. Keep the page
// identity on the leaf so a cancelled drag restores the previous contents.
class SDesignFolioSpread final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SDesignFolioSpread) {}
        SLATE_ARGUMENT(TWeakObjectPtr<UDesignFolioReader>, Reader)
        SLATE_ARGUMENT(int32, Spread)
    SLATE_END_ARGS()

    void Construct(const FArguments& InArgs)
    {
        Reader = InArgs._Reader;
        Spread = InArgs._Spread;
        SetVisibility(EVisibility::HitTestInvisible);
    }
    virtual FVector2D ComputeDesiredSize(float) const override
    {
        return FVector2D(DesignFolio::Width, DesignFolio::Height);
    }
    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& Geometry, const FSlateRect&,
        FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle&, bool) const override
    {
        const auto* Owner = Reader.Get();
        return Owner ? Owner->PaintSpread(Spread, Geometry, Out, Layer) : Layer;
    }
private:
    TWeakObjectPtr<UDesignFolioReader> Reader;
    int32 Spread = 0;
};

UDesignFolioReader::UDesignFolioReader(const FObjectInitializer& Initializer)
    : Super(Initializer) {}

static UColdSteelHUDWidget* FolioInventoryHUD(APlayerController* PC)
{
    auto* Controller = Cast<AFPSGAMEPlayerController>(PC);
    return Controller ? Controller->GetColdSteelHUD() : nullptr;
}

bool UDesignFolioReader::Open(APlayerController* PC, UColdSteelStatusModel* Status)
{
    if (!PC || !PC->IsLocalController() || !Status || PC->GetNetMode() == NM_DedicatedServer) return false;
    auto* Reader = CreateWidget<UDesignFolioReader>(PC);
    if (!Reader) return false;
    if (auto* HUD = FolioInventoryHUD(PC))
    {
        HUD->CancelQuickDrag();
        HUD->HideItemTooltip(true);
    }
    Reader->PreviousFocus = FSlateApplication::Get().GetKeyboardFocusedWidget();
    Reader->OnReaderClosed.BindUObject(Reader, &UDesignFolioReader::CloseBook);
    Reader->LoadBook(*Status);
    Reader->AddToViewport(340);
    Reader->SetKeyboardFocus();
    return true;
}

void UDesignFolioReader::CloseBook()
{
    auto* HUD = FolioInventoryHUD(GetOwningPlayer());
    RemoveFromParent();
    if (HUD && HUD->IsInventoryOpen())
    {
        if (auto* TargetWidget = HUD->GetDesiredFocusTarget()) TargetWidget->SetKeyboardFocus();
        else HUD->SetKeyboardFocus();
    }
    else if (const auto Focus = PreviousFocus.Pin())
    {
        FSlateApplication::Get().SetKeyboardFocus(Focus);
    }
}

void UDesignFolioReader::LoadBook(UColdSteelStatusModel& Status)
{
    const auto& Catalog=Status.ItemDefinitions();
    const auto& Learned=Status.ProfileView().DesignFolioEntries;
    // Expand a reader-local view. Never grant knowledge to the saved profile, quests or loot.
    const bool bPreview=UDevelopmentTuningSubsystem::AreAllPlansUnlocked(&Status);
    TArray<FString> PreviewKeys;
    TSet<FString> Permanent;
    if(bPreview)
    {
        Permanent.Reserve(Learned.Num());
        for(const auto& Key:Learned)Permanent.Add(Key);
        for(const auto& Pair:Catalog)
            if((EquipmentPlans::IsPlan(Pair.Key)||ModificationPlans::IsPlan(Pair.Key))&&!Permanent.Contains(Pair.Key))
                PreviewKeys.Add(Pair.Key);
        PreviewKeys.Sort();
        PreviewKeys.Append(Learned);
    }
    bSteelLearned=Learned.Contains(EquipmentPlans::Steel);
    bCrystalLearned=Learned.Contains(EquipmentPlans::Crystal)||(bPreview&&Catalog.Contains(EquipmentPlans::Crystal));
    // Reserve the two existing illustration IDs before sorting the player's collection.
    auto Sample = [&](const TCHAR* Name)
    {
        FRecord& Document = Records.AddDefaulted_GetRef();
        Document.SampleRow = Records.Num()-1;
        Document.bTemporary=bPreview&&!Permanent.Contains(Document.SampleRow==0?EquipmentPlans::Steel:EquipmentPlans::Crystal);
        Document.PrintOrder = Document.SampleRow;
        Document.Title = Name;
        Document.Type = TEXT("双手剑");
        Document.Station = TEXT("锻造工作台");
        Directory.Sections[int32(DesignFolio::ESection::TwoHanded)].Documents.Add(Records.Num()-1);
    };
    Sample(TEXT("锻钢双手剑"));
    if (bCrystalLearned) Sample(TEXT("魔晶双手剑"));
    TSet<FString> Seen;
    const auto& VisibleKeys=bPreview?PreviewKeys:Learned;
    for (const FString& RawKey:VisibleKeys)
    {
        const auto* Outfit=TacticalPlans::Catalog().ForPlan(RawKey);
        const FString& Key=Outfit?Outfit->Plan:RawKey;
        if(Key==EquipmentPlans::Steel || Key==EquipmentPlans::Crystal) continue;
        const FString* Json=Catalog.Find(Key);
        if (!Json || Seen.Contains(Key)) continue;
        TSharedPtr<FJsonObject> Obj;
        if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(*Json),Obj) || !Obj ||
            !DesignFolio::IsRecord(Key,*Obj)) continue;
        FRecord Entry;
        Entry.bTemporary=bPreview&&!Permanent.Contains(Key);
        auto Subject = DesignFolio::ESection::Appendix;
        if(Outfit)
        {
            FString Recipe;
            double Plate=0;
            const bool bGuard = Outfit->Art==TEXT("set_priestess_guard");
            if(!Obj->TryGetStringField(TEXT("craft_recipe"),Recipe)||EquipmentPlans::Key(FName(*Recipe))!=Key||
               !EquipmentPlans::Knows(&Status,FName(*Recipe))||!Obj->TryGetNumberField(TEXT("craft_plate"),Plate)||
               (bGuard ? Plate!=DesignFolio::GuardPlate : Plate<0||Plate>=120)||
               !Obj->TryGetStringField(TEXT("craft_station"),Entry.Station))continue;
            const FString* Product=Catalog.Find(Outfit->Pieces[0]);
            if(!Product)continue;
            Entry.bTemporary=bPreview&&!TacticalPlans::Learned(Status.ProfileView(),*Outfit);
            Entry.Plate=int32(Plate);
            Entry.PrintOrder=Outfit->Order;
            Entry.Title=Outfit->IsSet()?Outfit->Name:ColdSteelInventory::Text(Status.CreateItem(Outfit->Pieces[0]),TEXT("name"));
            Entry.Type=Outfit->IsSet()?TEXT("五件套　·　点击查看部位"):TEXT("独立装备　·　腰带");
            Entry.ArtKey=Outfit->Art;
            switch(Outfit->Family)
            {
            case TacticalPlans::EFamily::Work:
                Subject=DesignFolio::ESection::Work;Entry.ArtFolder=TEXT("Work");break;
            case TacticalPlans::EFamily::Marksman:
                Subject=DesignFolio::ESection::Marksman;Entry.ArtFolder=TEXT("Marksman");break;
            case TacticalPlans::EFamily::Heavy:
                Subject=DesignFolio::ESection::Heavy;Entry.ArtFolder=TEXT("Heavy");break;
            case TacticalPlans::EFamily::Magic:
                Subject=DesignFolio::ESection::Magic;Entry.ArtFolder=TEXT("Magic");break;
            default:
                Subject=DesignFolio::ESection::Tactical;Entry.ArtFolder=TEXT("Tactical");break;
            }
            const int32 Parent=Records.Add(MoveTemp(Entry));
            Directory.Sections[int32(Subject)].Documents.Add(Parent);
            if(Outfit->IsSet())
            {
                auto& Children=Directory.Subpages.Add(Parent);
                for(const auto& Id:Outfit->Pieces)
                {
                    FRecord Child;
                    Child.ArtKey=Id;
                    Child.ArtFolder=Records[Parent].ArtFolder;
                    Child.bTemporary=Records[Parent].bTemporary;
                    Children.Add(Records.Add(MoveTemp(Child)));
                }
            }
            Seen.Add(Key);
            bWithEquipment|=!bGuard;
            continue;
        }
        if(EquipmentPlans::IsPlan(Key))
        {
            FString Output;
            if(!Obj->TryGetStringField(TEXT("craft_output"),Output)||!Obj->TryGetStringField(TEXT("craft_station"),Entry.Station))continue;
            const auto* Edition = DesignFolio::FindEdition(Output, Entry.PrintOrder);
            if (Edition)
            {
                FString RecipeName;
                if (!Obj->TryGetStringField(TEXT("craft_recipe"),RecipeName) || RecipeName.IsEmpty()) continue;
                const FName RecipeId(*RecipeName);
                if (EquipmentPlans::Key(RecipeId)!=Key || !EquipmentPlans::Knows(&Status,RecipeId)) continue;
            }
            double Plate=0;
            const bool DedicatedIcons=Edition&&(Edition->Section==DesignFolio::ESection::TwoHanded ||
                                                 Edition->Section==DesignFolio::ESection::OneHanded);
            const bool bDesertEagle=Edition&&Output==TEXT("ue_desert_eagle");
            if(!Obj->TryGetNumberField(TEXT("craft_plate"),Plate)||Plate<0||
                (bDesertEagle ? Plate!=DesignFolio::DesertEaglePlate : !DedicatedIcons&&Plate>=120))continue;
            const FString* Product=Catalog.Find(Output);
            if(!Product||!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(*Product),Obj)||!Obj)continue;
            Subject = DesignFolio::Classify(Output,*Obj);
            if(DedicatedIcons&&Subject!=Edition->Section)continue;
            Entry.Plate=DedicatedIcons?INDEX_NONE:int32(Plate);
            bWithEquipment|=!DedicatedIcons&&!bDesertEagle;
            if (Edition && Subject==Edition->Section)
            {
                // The illustrated spread already carries the formula and the bill of materials.
                if (!Obj->TryGetStringField(TEXT("name"),Entry.Title)) continue;
                Entry.Type=DesignFolio::SectionName(int32(Subject));
                if (Subject==DesignFolio::ESection::Backpacks)
                {
                    int32 Extra=0, Pocket=0;
                    Obj->TryGetNumberField(TEXT("bagExtraCells"),Extra);
                    Obj->TryGetNumberField(TEXT("bagCompartmentCells"),Pocket);
                    Entry.Type=FString::Printf(TEXT("主包 +%d 格 · 夹层 %d 格"),Extra,Pocket);
                }
                if (Subject==DesignFolio::ESection::MachineGun || Subject==DesignFolio::ESection::Sniper ||
                    Subject==DesignFolio::ESection::Pistol || Subject==DesignFolio::ESection::TwoHanded)
                    Obj->TryGetStringField(TEXT("weaponTypeTag"),Entry.Type);
                if(Subject==DesignFolio::ESection::TwoHanded&&Entry.Type==TEXT("双手钝器"))Entry.Type=TEXT("双手锤");
                Directory.Sections[int32(Subject)].Documents.Add(Records.Add(MoveTemp(Entry)));
                Seen.Add(Key);
                continue;
            }
            Entry.PrintOrder=INDEX_NONE;
            const TSharedPtr<FJsonObject>* Defense=nullptr;
            if(Obj->TryGetObjectField(TEXT("defense"),Defense)&&Defense&&Defense->IsValid())
            {
                double Base=0.,Step=0.;
                (*Defense)->TryGetNumberField(TEXT("base"),Base);
                (*Defense)->TryGetNumberField(TEXT("perEnhance"),Step);
                Entry.Attributes.Add(FString::Printf(TEXT("防御  %g ＋ %g × L"),Base,Step));
            }
            if(auto* Enhance=Status.GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>())
            {
                const auto ProductItem=Status.CreateItem(Output);
                if(const auto Formula=Enhance->AttackFormula(ProductItem))
                {
                    double Base=0.,Growth=0.;
                    Formula->TryGetNumberField(TEXT("base"),Base);
                    Formula->TryGetNumberField(TEXT("enhanceFlat"),Growth);
                    Entry.Attributes.Add(FString::Printf(TEXT("伤害  %g ＋ %g × L"),Base,Growth));
                    const TArray<TSharedPtr<FJsonValue>>* Terms=nullptr;
                    if(Formula->TryGetArrayField(TEXT("attrs"),Terms)&&Terms)
                    for(const auto& Term:*Terms)
                    {
                        const auto& T=Term->AsObject();
                        const FString K=T->GetStringField(TEXT("key"));
                        const FString Display=K==TEXT("dex")?TEXT("敏捷"):K==TEXT("str")?TEXT("力量"):
                            K==TEXT("wis")?TEXT("精神"):K==TEXT("con")?TEXT("体质"):K==TEXT("luck")?TEXT("幸运"):TEXT("智力");
                        double Factor=0.,Level=0.;
                        T->TryGetNumberField(TEXT("base"),Factor);
                        T->TryGetNumberField(TEXT("perEnhance"),Level);
                        Entry.Attributes.Add(FString::Printf(TEXT("＋%s ×（%g ＋ %g × L）"),*Display,Factor,Level));
                    }
                }
            }
        }
        if (!Obj->TryGetStringField(TEXT("name"),Entry.Title)) continue;
        Obj->TryGetStringField(TEXT("type"),Entry.Type);
        Obj->TryGetStringField(TEXT("desc"),Entry.Description);
        FString Category,Tier;
        Obj->TryGetStringField(TEXT("category"),Category);
        Obj->TryGetStringField(TEXT("modification_tier"),Tier);
        if(Entry.Plate!=INDEX_NONE)
        {
            FString Group;
            if(Obj->TryGetStringField(TEXT("weaponTypeTag"),Group)&&!Group.IsEmpty())Entry.Type=Group;
            if(Entry.Description.IsEmpty())Entry.Description=FString::Printf(TEXT("这份图稿记录了%s的制作方案，可在%s选用。"),*Entry.Title,*Entry.Station);
        }
        Entry.Tier=Tier==TEXT("special")?TEXT("特殊"):Tier==TEXT("legendary")?TEXT("传说"):TEXT("");
        Entry.Mark=(Key==TEXT("mod_blueprint_special")||Tier==TEXT("special"))?0:
            (Key==TEXT("mod_blueprint_legendary")||Key==TEXT("siege_blueprint_insulated_oil_pack")||Tier==TEXT("legendary"))?1:
            (Category==TEXT("recipe")||Entry.Type.Contains(TEXT("配方")))?3:2;
        if(Entry.Type.IsEmpty()) Entry.Type=Entry.Plate!=INDEX_NONE?TEXT("装备"):Category==TEXT("recipe")?TEXT("物品配方"):TEXT("设计图");
        double Stack=1;
        Obj->TryGetNumberField(TEXT("stack_max"),Stack);
        Entry.Stack=FMath::Max(1,int32(Stack));
        Entry.Description.ReplaceInline(TEXT("\r"),TEXT(""));
        Entry.Description.ReplaceInline(TEXT("\n"),TEXT(" "));
        const TArray<TSharedPtr<FJsonValue>>* Stats=nullptr;
        if (Obj->TryGetArrayField(TEXT("stats"),Stats) && Stats)
        {
            for(const auto& Value:*Stats)
            {
                if(!Value || Value->Type!=EJson::Object) continue;
                FString Stat,Amount;
                const auto& Pair=Value->AsObject();
                if(Pair && Pair->TryGetStringField(TEXT("name"),Stat) && Pair->TryGetStringField(TEXT("value"),Amount)
                    && Stat!=TEXT("装备等级") && Stat!=TEXT("背包占格"))
                    Entry.Notes.Emplace(Stat,Amount);
            }
        }
        Directory.Sections[int32(Subject)].Documents.Add(Records.Add(MoveTemp(Entry)));
        Seen.Add(Key);
    }
    using namespace DesignFolio;
    auto Book = MakeShared<FPrintedManual>();
    Book->Title = TEXT("设计图册");
    Book->OpenBinding = FSoftObjectPath(TEXT("/Game/Items/EquipmentBlueprint/Reader/SM_EquipmentDraft_Open.SM_EquipmentDraft_Open"));
    Surfaces.SetNum(DesertEagleIcon + 1);
    for(const auto Category:{ESection::Tactical,ESection::Magic,ESection::Heavy,ESection::Marksman,ESection::Work})
    {
        Directory.Sections[int32(Category)].Documents.StableSort([this](int32 A,int32 B)
        {
            const int32 First=Records[A].PrintOrder,Second=Records[B].PrintOrder;
            return (First==INDEX_NONE?MAX_int32:First)<(Second==INDEX_NONE?MAX_int32:Second);
        });
    }
    for(auto& Record:Records)
    {
        if(Record.ArtKey.IsEmpty())continue;
        const FString Asset=TEXT("T_Workshop_")+Record.ArtKey;
        const FSoftObjectPath Path(FString::Printf(TEXT("/Game/Items/EquipmentBlueprint/Pages/%s/%s.%s"),
            *Record.ArtFolder,*Asset,*Asset));
        Record.PrintedSurface=Surfaces.Add(TSoftObjectPtr<UTexture2D>(Path));
    }
    for (const auto& Edition : Editions)
    {
        auto& Documents = Directory.Sections[int32(Edition.Section)].Documents;
        Documents.StableSort([this](int32 A, int32 B)
        {
            const int32 First = Records[A].PrintOrder;
            const int32 Second = Records[B].PrintOrder;
            return (First==INDEX_NONE ? MAX_int32 : First) < (Second==INDEX_NONE ? MAX_int32 : Second);
        });
        for (const int32 Id : Documents)
        {
            FRecord& Document = Records[Id];
            if (!Edition.Products.IsValidIndex(Document.PrintOrder)) continue;
            const FString AssetName = FString(TEXT("T_Workshop_")) + Edition.Products[Document.PrintOrder];
            const FSoftObjectPath Path(FString::Printf(TEXT("/Game/Items/EquipmentBlueprint/Pages/%s/%s.%s"),
                Edition.Folder, *AssetName, *AssetName));
            Document.PrintedSurface = Surfaces.Add(TSoftObjectPtr<UTexture2D>(Path));
        }
    }
    Directory.Bind(*Book, Records.Num());
    for(int32 P=0;P<Directory.Pages.Num();++P)
    {
        const int32 Index=Directory.Pages[P].Record;
        if(!Records.IsValidIndex(Index))continue;
        const int32 Art=Records[Index].PrintedSurface;
        if(Surfaces.IsValidIndex(Art))Book->Spreads[P].DetailArt=Surfaces[Art].ToSoftObjectPath();
    }
    auto AddPlate = [&](int32 SurfaceIndex, int32 Plate)
    {
        Surfaces[SurfaceIndex] = TSoftObjectPtr<UTexture2D>(Plates[Plate]);
        Book->Artwork.Add(Plates[Plate]);
    };
    AddPlate(IndexArt, bCrystalLearned ? CrystalIndex : IndexArt);
    AddPlate(TwoHandedIcons,TwoHandedIcons);
    if(Directory.Sections[int32(ESection::OneHanded)].Documents.ContainsByPredicate(
        [this](int32 Id){return Records[Id].PrintedSurface!=INDEX_NONE;}))
        AddPlate(OneHandedIcons,OneHandedIcons);
    AddPlate(SupplementArt, SupplementArt);
    if (!Directory.Sections[Appendix].Documents.IsEmpty()) AddPlate(Marks, Marks);
    if (Records.ContainsByPredicate([](const FRecord& Doc){ return Doc.Plate==GuardPlate; }))
        AddPlate(GuardIcon, GuardIcon);
    if (Records.ContainsByPredicate([](const FRecord& Doc){ return Doc.Plate==DesertEaglePlate; }))
        AddPlate(DesertEagleIcon, DesertEagleIcon);
    if (bWithEquipment)
    {
        const bool bLastCell = Records.ContainsByPredicate([](const FRecord& Doc){ return Doc.Plate==119; });
        AddPlate(Equipment, bLastCell ? ExpandedAtlas : Equipment);
    }
    Book->MakeSpread = [WeakReader = TWeakObjectPtr<UDesignFolioReader>(this)](int32 Index) -> TSharedRef<SWidget>
    {
        return SNew(SDesignFolioSpread)
            .Reader(WeakReader)
            .Spread(Index);
    };
    ConfigurePrintedBook(Book);
}

int32 UDesignFolioReader::PaintSpread(int32 Spread, const FGeometry& G,
    FSlateWindowElementList& Out, int32 Layer) const
{
    using namespace DesignFolio;
    // The shared 3D reader rasterizes this 2048 x 1536 layout at 1.5x.
    auto At=[&](float X,float Y,float W,float H)
    {
        return G.ToPaintGeometry(FVector2f(W,H), FSlateLayoutTransform(FVector2f(X,Y)));
    };
    auto Label=[&](float X,float Y,float Pixels,const FString& Text,FLinearColor Color,bool Heavy=false)
    {
        FSlateDrawElement::MakeText(Out,Layer+2,At(X,Y,900,Pixels*1.5f),Text,
            CookingManualLayout::Font(Pixels,Heavy),ESlateDrawEffect::None,Color);
    };

    if (!Directory.Pages.IsValidIndex(Spread)) return Layer;
    const auto& Page = Directory.Pages[Spread];
    const int32 SampleRow = Records.IsValidIndex(Page.Record) ? Records[Page.Record].SampleRow : INDEX_NONE;
    const bool bSample = SampleRow != INDEX_NONE;
    const int32 PrintedSurface = Records.IsValidIndex(Page.Record) ? Records[Page.Record].PrintedSurface : INDEX_NONE;
    const int32 ImageIndex = PrintedSurface!=INDEX_NONE ? PrintedSurface :
        (bSample ? int32(SteelArt) + SampleRow : int32(SupplementArt));
    auto Box=[&](float X,float Y,float W,float H,FLinearColor Tint)
    {
        FSlateDrawElement::MakeBox(Out,Layer+1,At(X,Y,W,H),FCoreStyle::Get().GetBrush("WhiteBrush"),
            ESlateDrawEffect::None,Tint);
    };
    auto Image=[&](int32 TextureIndex,float X,float Y,float W,float H,FVector2f A,FVector2f B,int32 Z)
    {
        if(!Surfaces.IsValidIndex(TextureIndex)||!Surfaces[TextureIndex]) return;
        FSlateBrush Brush;
        Brush.SetResourceObject(Surfaces[TextureIndex].Get());
        Brush.DrawAs=ESlateBrushDrawType::Image;
        Brush.SetUVRegion(FBox2f(A,B));
        FSlateDrawElement::MakeBox(Out,Layer+Z,At(X,Y,W,H),&Brush,ESlateDrawEffect::None);
    };
    auto Icon=[&](const FRecord& Document,float X,float Y,float D)
    {
        const bool Single=Page.Section==int32(ESection::OneHanded);
        if((Single||Page.Section==int32(ESection::TwoHanded))&&Document.PrintOrder!=INDEX_NONE)
        {
            const int32 Columns=Single?3:5,GridRows=Single?1:2;
            const int32 Col=Document.PrintOrder%Columns,Row=Document.PrintOrder/Columns;
            Image(Single?OneHandedIcons:TwoHandedIcons,X,Y-12,D,D*1.25f,
                  FVector2f((Col+.002f)/Columns,(Row+.002f)/GridRows),
                  FVector2f((Col+.998f)/Columns,(Row+.998f)/GridRows),1);
            return;
        }
        if (Document.SampleRow!=INDEX_NONE)
        {
            const float SourceY = FirstRow + 8 + Document.SampleRow * RowHeight;
            Image(IndexArt, X, Y-22, D, 156, FVector2f(Right/Width,SourceY/Height),
                FVector2f((Right+112)/Width,(SourceY+156)/Height),1);
            return;
        }
        if(Document.Plate==DesertEaglePlate)
        {
            Image(DesertEagleIcon,X,Y+D/6,D,D*2.f/3.f,FVector2f(0,0),FVector2f(1,1),1);
            return;
        }
        if(Document.Plate==GuardPlate)
        {
            Image(GuardIcon,X,Y,D,D,FVector2f(0,0),FVector2f(1,1),1);
            return;
        }
        if(Document.Plate!=INDEX_NONE)
        {
            const float Col=Document.Plate%12,Row=Document.Plate/12;
            Image(Equipment,X,Y,D,D,FVector2f((Col+.002f)/12,(Row+.002f)/10),FVector2f((Col+.998f)/12,(Row+.998f)/10),1);
            return;
        }
        const int32 Symbol=Document.Mark;
        Image(Marks,X,Y,D,D,FVector2f((Symbol+.002f)*.25f,0),FVector2f((Symbol+.998f)*.25f,1),1);
    };
    if(PrintedSurface!=INDEX_NONE&&(!Surfaces.IsValidIndex(ImageIndex)||!Surfaces[ImageIndex]))
    {
        using namespace CookingManualLayout;
        for(int32 Side=0;Side<2;++Side)
            Image(SupplementArt,Side*PageWidth,0,PageWidth,Height,FVector2f(0,0),FVector2f(.5f,1),0);
        Label(Left,310,46,TEXT("这张图稿暂时无法读取"),Ochre,true);
        Label(Left+346,1319,28,Page.Parent!=INDEX_NONE?TEXT("‹ 返回套装"):TEXT("‹ 返回分目"),Navy);
        return Layer+3;
    }
    if (Surfaces.IsValidIndex(ImageIndex) && Surfaces[ImageIndex])
    {
        using namespace CookingManualLayout;
        // The left leaf of the supplement is unprinted. Use it for both halves of the
        // directory so neither a recipe heading nor a locked entry can bleed through.
        auto RulePair=[&](float X,float Y)
        {
            Box(X,Y,Content,2.f,Rule);
            Box(X,Y+6,Content,1.f,SoftRule);
        };
        auto CenterText=[&](float CX,float Y,float Pixels,const FString& Text,FLinearColor Tint)
        {
            Label(CX-.5f*Pixels*Text.Len(),Y,Pixels,Text,Tint,true);
        };
        auto Link=[&](const FBox2f& Bounds,const TCHAR* Name)
        {
            CenterText(Bounds.GetCenter().X,Bounds.GetCenter().Y-20,30,Name,Navy);
        };
        if (Page.Record == INDEX_NONE)
        {
            for (int32 Side=0; Side<2; ++Side)
            {
                Image(SupplementArt,Side*PageWidth,0,PageWidth,Height,FVector2f(0,0),FVector2f(.5f,1),0);
                Box(Side ? Right : Left,1308,Content,1.6f,SoftRule);
            }
            RulePair(Right,301);
            if (Spread == 0)
            {
                // Retain the illustrated frontispiece above the updated reading guide.
                Image(IndexArt,0,0,PageWidth,928,FVector2f(0,0),FVector2f(.5f,928.f/Height),1);
                Box(Left,950,Content,307,TintSurface);
                Box(Left,950,5,307,Ochre);
                Label(Left+26,963,34,TEXT("翻阅指引"),Title,true);
                Label(Left+26,1022,29,TEXT("· 在右页选一卷，或直接点击类别。"),Ink);
                Label(Left+26,1075,29,TEXT("· 左页选类别，右页点名称查看图稿。"),Ink);
                Label(Left+26,1128,29,TEXT("· 拖动书页、滚轮或方向键均可翻页。"),Ink);
                Label(Left+26,1181,29,TEXT("· 左上书签回总目，右键或 Esc 合书。"),Herb,true);
                Label(Left+20,1320,27,TEXT("设计图册　·　卷首"),Ochre);
                Label(Left+600,1317,32,TEXT("01"),Ochre);
                Label(Right,171,28,TEXT("林溪镇工坊藏稿　·　分卷索引"),Ochre,true);
                Label(Right,214,58,TEXT("图稿总目"),Title,true);
                int32 Collected=0;
                for(int32 Chapter=0;Chapter<Directory.ChapterCount();++Chapter)Collected+=Directory.CountIn(Chapter);
                Label(Right+474,238,28,FString::Printf(TEXT("共 %d 份"),Collected),Navy,true);
                for (int32 C=0; C<Directory.ChapterCount(); ++C)
                {
                    const FChapter& Volume=ChapterAt(C);
                    const auto Color=FLinearColor::FromSRGBColor(Volume.Color);
                    const float Y=ChapterBox(C).Min.Y;
                    DrawSeal(Out,Layer+2,G,C,Right+61,Y+75,48);
                    Label(Right+136,Y+26,29,Volume.Number,Color,true);
                    Label(Right+214,Y+12,45,Volume.Name,Title,true);
                    Label(Right+516,Y+25,28,FString::Printf(TEXT("%d 份  ▸"),Directory.CountIn(C)),Color,true);
                    if (C == MainChapters)
                        Label(Right+136,Y+84,27,TEXT("配方、改造件及其他工坊藏稿"),Muted);
                    else for (int32 I=0; I<Volume.Count; ++I)
                    {
                        const FBox2f Bounds=SubjectBox(C,I);
                        if (I) Box(Bounds.Min.X-5,Bounds.Min.Y+19,1.4f,24,SoftRule);
                        Label(Bounds.Min.X+9,Bounds.Min.Y+14,26,SectionName(int32(Volume.First)+I),Color,true);
                    }
                    Box(Right,Y+155,Content,1.6f,SoftRule);
                }
                Label(Right+20,1320,27,TEXT("设计图册　·　总目"),Ochre);
                Label(Right+600,1317,32,TEXT("02"),Ochre);
                return Layer+3;
            }

            const FChapter& Volume=ChapterAt(Page.Chapter);
            const auto Color=FLinearColor::FromSRGBColor(Volume.Color);
            const FDivider& Group=Directory.Sections[Page.Section];
            const float Mid=Left+Content*.5f;
            const float Extra=(6-Volume.Count)*15.f;
            CenterText(Mid,173,34,Volume.Number,Ochre);
            Box(Mid-175,195,105,2,Rule);
            Box(Mid+70,195,105,2,Rule);
            DrawSeal(Out,Layer+2,G,Page.Chapter,Mid,370+Extra*.5f,133+Extra*.44f);
            CenterText(Mid,517+Extra,58,Volume.Name,Color);
            RulePair(Left,600+Extra);
            for (int32 I=0; I<Volume.Count; ++I)
            {
                const int32 Subject=int32(Volume.First)+I;
                const FBox2f Bounds=SectionBox(I,Volume.Count);
                const float X=Bounds.Min.X, Y=Bounds.Min.Y;
                const bool Active=Subject==Page.Section;
                if (Active)
                {
                    Box(X,Y,Bounds.GetSize().X,Bounds.GetSize().Y,Color.CopyWithNewOpacity(.11f));
                    Box(X,Y,6,Bounds.GetSize().Y,Color);
                }
                Label(X+26,Y+22,28,FString::Printf(TEXT("%02d"),I+1),Ochre,true);
                Label(X+96,Y+15,38,SectionName(Subject),Active ? Color : Ink,true);
                Label(X+461,Y+21,28,FString::Printf(TEXT("%d 份"),Directory.Sections[Subject].Documents.Num()),Muted);
                Label(X+565,Y+19,30,Active ? TEXT("◆") : TEXT("▸"),Color,true);
                Box(X,Y+88,Bounds.GetSize().X,1,SoftRule);
            }
            Link(ReturnBox(false),TEXT("回总目"));
            if (Page.Chapter>0) Link(VolumeBox(false),TEXT("‹ 上一卷"));
            if (Page.Chapter+1<Directory.ChapterCount()) Link(VolumeBox(true),TEXT("下一卷 ›"));
            Label(Left+20,1320,27,FString::Printf(TEXT("设计图册　·　%s"),Volume.Number),Ochre);
            Label(Left+515,1320,27,FString::Printf(TEXT("%d 个分目"),Volume.Count),Ochre);
            Label(Right,171,28,FString::Printf(TEXT("%s　·　%s"),Volume.Number,Volume.Name),Color,true);
            Label(Right,214,55,SectionName(Page.Section),Title,true);
            Label(Right+474,238,28,FString::Printf(TEXT("共 %d 份"),Group.Documents.Num()),Color,true);
            if (Group.Documents.IsEmpty())
            {
                DrawSeal(Out,Layer+1,G,Page.Chapter,Right+Content*.5f,654,195,true);
                CenterText(Right+Content*.5f,898,44,TEXT("暂未收录"),Color);
                CenterText(Right+Content*.5f,988,28,TEXT("学会这一类的制作图纸后，图稿会收录于此。"),Muted);
            }
            for (int32 Row=0; Row<Rows; ++Row)
            {
                const int32 J=Page.Sheet*Rows+Row;
                if (!Group.Documents.IsValidIndex(J)) break;
                const int32 Id=Group.Documents[J];
                const auto& Document=Records[Id];
                const float Y=DocumentBox(Row).Min.Y-3;
                Icon(Document,Right,Y+30,112);
                const float TitleX=J>=99 ? 193.f : 180.f;
                const int32 Folio=Directory.Pages[Directory.DocumentPages[Id]].FirstFolio;
                const float FolioX=Folio>=100 ? 522.f : 534.f;
                // Retain the last digits of long Latin names such as Pit Viper 2011.
                const bool bLatinTitle=FCString::IsPureAnsi(*Document.Title);
                const FString NameLine=BoundLabel(Document.Title,bLatinTitle?17:13);
                const float NameWidth=FMath::Max(1,NameLine.Len())*(bLatinTitle?.74f:1.f);
                const float Size=FMath::Min(36.f,(FolioX-TitleX-10.f)/NameWidth);
                const int32 DrawingNo=Document.PrintOrder==INDEX_NONE ? J+1 : Document.PrintOrder+1;
                Label(Right+128,Y+27,29,FString::Printf(TEXT("%02d"),DrawingNo),Ochre,true);
                Label(Right+TitleX,Y+21,Size,NameLine,Title,true);
                Label(Right+FolioX,Y+32,26,FString::Printf(TEXT("第 %02d 页 ▸"),Folio),Ochre,true);
                Label(Right+128,Y+71,26,BoundLabel(Document.Type,18),Muted);
                const bool bSampleOnly=Document.SampleRow==0 && !bSteelLearned && !Document.bTemporary;
                const FString StatusLine=Document.bTemporary ? FString(TEXT("F6 临时解锁　·　"))+
                    (Document.Station.IsEmpty()?FString(TEXT("工匠改造")):Document.Station) :
                    bSampleOnly ? FString(TEXT("自带图稿　·　制作需学习")) :
                    (!Document.Station.IsEmpty() ? FString(TEXT("已学习　·　"))+Document.Station : FString(TEXT("已收录　·　可翻阅")));
                Label(Right+128,Y+110,26,StatusLine,(bSampleOnly||Document.bTemporary)?Ochre:Herb,true);
                Box(Right,Y+RowHeight-1,Content,1.4f,SoftRule);
            }
            if (Group.Sheets()>1)
            {
                if (Page.Sheet>0) Link(SheetBox(false),TEXT("‹ 上一栏"));
                CenterText(Right+Content*.5f,1218,28,FString::Printf(TEXT("%02d / %02d"),Page.Sheet+1,Group.Sheets()),Color);
                if (Page.Sheet+1<Group.Sheets()) Link(SheetBox(true),TEXT("下一栏 ›"));
            }
            Label(Right+20,1320,27,FString::Printf(TEXT("分目　·　%s"),SectionName(Page.Section)),Ochre);
            Label(Right+502,1320,27,FString::Printf(TEXT("%02d / %02d"),Page.Section-int32(Volume.First)+1,Volume.Count),Ochre);
            return Layer+3;
        }

        Image(ImageIndex,0,0,Width,Height,FVector2f(0,0),FVector2f(1,1),0);
        Link(ReturnBox(true),Page.Parent!=INDEX_NONE?TEXT("‹ 返回套装"):TEXT("‹ 返回分目"));
        if(const auto* Pieces=Directory.Subpages.Find(Page.Record))
        {
            for(int32 Row=0;Row<Pieces->Num();++Row)
            {
                const int32 ChildPage=Directory.DocumentPages[(*Pieces)[Row]];
                const auto Bounds=OutfitRow(Row);
                CenterText(Right+594,Bounds.GetCenter().Y-17,
                    26,FString::Printf(TEXT("第 %02d 页 ›"),Directory.Pages[ChildPage].FirstFolio),Ochre);
            }
        }
        if (PrintedSurface!=INDEX_NONE)
        {
            for (int32 Side=0; Side<2; ++Side)
            {
                const int32 Number=Page.FirstFolio+Side;
                Label((Side?Right:Left)+(Number>=100?586:610),1319,32,FString::Printf(TEXT("%02d"),Number),Ochre,true);
            }
            return Layer+3;
        }
        if (!bSample && Records.IsValidIndex(Page.Record))
        {
            const FRecord& R=Records[Page.Record];
            auto Center=[&](float Y,float Pixels,const FString& Text,FLinearColor Tint)
            {
                const float Size=FMath::Min(Pixels,635.f/FMath::Max(1,Text.Len()));
                Label(Left+(Content-Text.Len()*Size)*.5f,Y,Size,Text,Tint,true);
            };
            Center(176,29,TEXT("林溪镇工坊藏稿"),Ochre);
            Center(232,60,BoundLabel(R.Title,18),Title);
            Center(332,31,BoundLabel(R.Type,16),Herb);
            Box(Left,399,Content,2.f,Rule);
            Box(Left,405,Content,1.f,SoftRule);
            const int32 Lines=FMath::Clamp(FMath::DivideAndRoundUp(R.Description.Len(),19),1,11);
            const float InfoY=FMath::Min(1061.f,1290.f-90.f-Lines*45.f);
            const float IconSize=FMath::Min(610.f,InfoY-442.f);
            Icon(R,Left+(Content-IconSize)*.5f,416+(InfoY-416-IconSize)*.5f,IconSize);
            Box(Left,InfoY,Content,Lines*45+87,TintSurface);
            Box(Left,InfoY,5,Lines*45+87,Navy);
            Label(Left+24,InfoY+12,34,TEXT("基础介绍"),Navy,true);
            for(int32 I=0;I<Lines;++I)
                Label(Left+24,InfoY+66+I*45,31,R.Description.Mid(I*19,19),Ink);
            auto Attribute=[&](float Y,const FString& K,const FString& V)
            {
                Label(Right,Y,31,BoundLabel(K,7),Ochre,true);
                Label(Right+242,Y,30,BoundLabel(V,14),Navy,true);
                Box(Right,Y+49,Content,1.4f,SoftRule);
            };
            Attribute(336,R.Plate==INDEX_NONE?TEXT("图稿类别"):TEXT("装备类型"),R.Type);
            Attribute(397,R.Plate==INDEX_NONE?TEXT("收录状态"):TEXT("制作地点"),R.Plate==INDEX_NONE?
                FString(R.bTemporary?TEXT("F6 临时解锁"):TEXT("已收录")):R.Station);
            Label(Right,507,42,TEXT("基本属性"),Navy,true);
            Box(Right+201,535,Content-201,2,Rule);
            if(R.Attributes.IsEmpty()) Attribute(584,TEXT("堆叠上限"),FString::FromInt(R.Stack));
            else
            {
                Label(Right+452,517,25,TEXT("L 为强化等级"),Ochre);
                for(int32 I=0;I<FMath::Min(5,R.Attributes.Num());++I)Label(Right+15,586+I*52,30,R.Attributes[I],Navy,true);
            }
            if(!R.Tier.IsEmpty())Attribute(645,TEXT("改造级别"),R.Tier);
            const float TraitsTop=R.Attributes.IsEmpty()?(R.Tier.IsEmpty()?686.f:747.f):610.f+52.f*FMath::Min(5,R.Attributes.Num());
            Label(Right,TraitsTop,42,TEXT("特性"),Navy,true);
            Box(Right+113,TraitsTop+28,Content-113,2,Rule);
            if(!R.Notes.IsEmpty())
            {
                for(int32 I=0;I<FMath::Min(R.Notes.Num(),R.Attributes.IsEmpty()?5:4);++I)
                    Attribute(TraitsTop+82+70*I,R.Notes[I].Key,R.Notes[I].Value);
            }
            else
            {
                Box(Right,TraitsTop+88,Content,140,TintSurface);
                Box(Right,TraitsTop+88,5,140,Rust);
                Label(Right+24,TraitsTop+103,31,R.bTemporary?TEXT("F6 临时解锁"):
                    R.Plate==INDEX_NONE?TEXT("图稿留存"):TEXT("制作配方已学会"),Rust,true);
                Label(Right+24,TraitsTop+163,28,R.bTemporary?TEXT("关闭全解锁后，图册恢复原有记录。"):
                    R.Plate==INDEX_NONE?TEXT("交出原件后仍可在图册中查阅。"):TEXT("制作不再消耗图纸，可重复使用配方。"),Ink);
            }
            for(int32 I=0;I<2;++I)
            {
                const float X=I?Right:Left;
                Box(X,1308,Content,1.6f,SoftRule);
                Label(X+20,1320,27,I?TEXT("设计图册　·　属性与特性"):TEXT("设计图册　·　收录"),Ochre);
                Label(X+586,1317,32,FString::Printf(TEXT("%02d"),Page.FirstFolio+I),Ochre);
            }
        }
    }
    return Layer+3;
}
