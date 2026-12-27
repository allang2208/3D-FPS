#include "TailoringSystem.h"
#include "ForgingSystem.h"
#include "../Items/TacticalPlans.h"
#include "../Items/EquipmentPlans.h"
#include "../WorldGeneration/TownEnergy.h"
#include "TailoringQuality.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "Engine/GameInstance.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"

namespace
{
constexpr int32 TailoringPerimeterBins = 160;
constexpr int32 TailoringMaxStrokePoints = 2400;

double BinPrecisionFor(double BestError, double Tol)
{
    // Tight precision curve: 1.00 within 0.15*Tol, decaying cleanly to 0.00 at 1.05*Tol (zero free floor!)
    const double Excess = FMath::Max(0.0, BestError - Tol * 0.15);
    return FMath::Clamp(1.0 - Excess / FMath::Max(1e-5, Tol * 0.90), 0.0, 1.0);
}

double SegmentDistanceSq(FVector2D P, FVector2D A, FVector2D B)
{
    const FVector2D AB = B - A;
    const double LenSq = AB.SizeSquared();
    if (LenSq <= 1e-10) return (P - A).SizeSquared();
    const double T = FMath::Clamp(FVector2D::DotProduct(P - A, AB) / LenSq, 0.0, 1.0);
    const FVector2D Proj = A + AB * T;
    return (P - Proj).SizeSquared();
}
} // namespace

void UColdSteelTailoringSystem::Initialize(FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);
    Collection.InitializeDependency<UColdSteelStatusModel>();
    Collection.InitializeDependency<UColdSteelForgingSystem>();
    LoadTacticalChoices();
    LoadFabrics();
    LoadRecipes();
    if (!FabricCatalog.IsEmpty()) SelectedFabric = FabricCatalog[0].Id;
    SelectedRecipe = NAME_None;
    RebuildTargetBins();
}

void UColdSteelTailoringSystem::Deinitialize()
{
    // The saved order belongs to the profile. Never mutate inventory during teardown.
    Phase=ETailoringPhase::Idle;
    BoundStation.Reset();
    PendingMode.Reset();
    Super::Deinitialize();
}

UColdSteelStatusModel* UColdSteelTailoringSystem::Model() const
{
    return GetGameInstance() ? GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr;
}

void UColdSteelTailoringSystem::LoadTacticalChoices()
{
    MetalOptions.Reset();LeatherOptions.Reset();
    const auto* Forge=GetGameInstance()->GetSubsystem<UColdSteelForgingSystem>();
    auto* Status=Model();
    if(!Forge||!Status)return;
    const auto& Ruleset=TacticalPlans::Catalog();
    auto NameOf=[Status](FName Id){return ColdSteelInventory::Text(Status->CreateItem(Id.ToString()),TEXT("name"));};
    for(const auto& Metal:Forge->Metals())
    {
        const FString Name=NameOf(Metal.Item);
        if(!Name.IsEmpty())MetalOptions.Add({Metal.Item,Name,Metal.Bonus});
    }
    const double LeatherMax=ColdSteelTailoringQuality::MaxMaterialBonus;
    for(int32 Index=0;Index<Ruleset.Leathers.Num();++Index)
    {
        const FName Id=Ruleset.Leathers[Index];
        const FString Name=NameOf(Id);
        if(!Name.IsEmpty())LeatherOptions.Add({Id,Name,LeatherMax*Index/(Ruleset.Leathers.Num()-1)});
    }
}

bool UColdSteelTailoringSystem::LoadFabrics()
{
    FabricCatalog.Reset();
    FString Raw;
    TSharedPtr<FJsonObject> Root;
    const FString Path = FPaths::ProjectContentDir() / TEXT("ColdSteelData/tailoring-fabrics.json");
    if (!FFileHelper::LoadFileToString(Raw, *Path)
        || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Raw), Root) || !Root)
    {
        return false;
    }
    const TArray<TSharedPtr<FJsonValue>>* List = nullptr;
    if (!Root->TryGetArrayField(TEXT("fabrics"), List)) return false;

    for (const auto& Entry : *List)
    {
        const TSharedPtr<FJsonObject>* Obj = nullptr;
        if (!Entry->TryGetObject(Obj) || !Obj || !*Obj) continue;
        FString IdStr, NameStr, MatPath;
        double Bonus = 0.0;
        if (!(*Obj)->TryGetStringField(TEXT("item"), IdStr) || IdStr.IsEmpty()) continue;
        (*Obj)->TryGetStringField(TEXT("name"), NameStr);
        (*Obj)->TryGetNumberField(TEXT("quality_bonus"), Bonus);
        (*Obj)->TryGetStringField(TEXT("material"), MatPath);

        FTailoringFabric Fab;
        Fab.Id = FName(*IdStr);
        Fab.Name = NameStr.IsEmpty() ? IdStr : NameStr;
        Fab.Bonus = FMath::Clamp(Bonus, 0.0, ColdSteelTailoringQuality::MaxMaterialBonus);
        Fab.Material = FSoftObjectPath(MatPath);

        const TArray<TSharedPtr<FJsonValue>>* TintArr = nullptr;
        if ((*Obj)->TryGetArrayField(TEXT("tint"), TintArr) && TintArr->Num() >= 3)
        {
            Fab.Tint = FLinearColor(
                float((*TintArr)[0]->AsNumber()),
                float((*TintArr)[1]->AsNumber()),
                float((*TintArr)[2]->AsNumber()),
                TintArr->Num() >= 4 ? float((*TintArr)[3]->AsNumber()) : 1.0f);
        }
        FabricCatalog.Add(MoveTemp(Fab));
    }
    return !FabricCatalog.IsEmpty();
}

bool UColdSteelTailoringSystem::LoadRecipes()
{
    RecipeCatalog.Reset();
    FString Raw;
    TSharedPtr<FJsonObject> Root;
    const FString Path = FPaths::ProjectContentDir() / TEXT("ColdSteelData/tailoring-recipes.json");
    if (!FFileHelper::LoadFileToString(Raw, *Path)
        || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Raw), Root) || !Root)
    {
        return false;
    }

    const TSharedPtr<FJsonObject>* SettingsObj = nullptr;
    if (Root->TryGetObjectField(TEXT("settings"), SettingsObj) && SettingsObj && *SettingsObj)
    {
        (*SettingsObj)->TryGetNumberField(TEXT("requiredCoverage"), Rules.RequiredCoverage);
        (*SettingsObj)->TryGetNumberField(TEXT("autoCompleteCoverage"), Rules.AutoCompleteCoverage);
        (*SettingsObj)->TryGetNumberField(TEXT("minimumPassScore"), Rules.MinimumPassScore);
        double MaxStrayNum = Rules.MaxStrayRatio;
        if ((*SettingsObj)->TryGetNumberField(TEXT("maxStrayRatio"), MaxStrayNum)) Rules.MaxStrayRatio = FMath::Clamp(MaxStrayNum, 0.10, 0.60);
        double UndoNum = Rules.UndoLimit;
        if ((*SettingsObj)->TryGetNumberField(TEXT("undoLimit"), UndoNum)) Rules.UndoLimit = FMath::Clamp(FMath::RoundToInt(UndoNum), 0, 10);
        (*SettingsObj)->TryGetNumberField(TEXT("precisionWeight"), Rules.PrecisionWeight);
        (*SettingsObj)->TryGetNumberField(TEXT("coverageWeight"), Rules.CoverageWeight);
        (*SettingsObj)->TryGetNumberField(TEXT("smoothnessWeight"), Rules.SmoothnessWeight);
        (*SettingsObj)->TryGetNumberField(TEXT("speedWeight"), Rules.SpeedWeight);
    }

    const TArray<TSharedPtr<FJsonValue>>* List = nullptr;
    if (!Root->TryGetArrayField(TEXT("recipes"), List)) return false;

    for (const auto& Entry : *List)
    {
        const TSharedPtr<FJsonObject>* Obj = nullptr;
        if (!Entry->TryGetObject(Obj) || !Obj || !*Obj) continue;
        FString IdStr, OutStr;
        if (!(*Obj)->TryGetStringField(TEXT("id"), IdStr) || IdStr.IsEmpty()) continue;
        if (!(*Obj)->TryGetStringField(TEXT("output"), OutStr) || OutStr.IsEmpty()) continue;

        FTailoringRecipe Rec;
        Rec.Id = FName(*IdStr);
        Rec.Output = OutStr;
        (*Obj)->TryGetStringField(TEXT("slot"), Rec.Slot);
        if((*Obj)->HasField(TEXT("metal_count"))||(*Obj)->HasField(TEXT("leather_count")))
        {
            const auto* Group=TacticalPlans::Catalog().ForRecipe(Rec.Id);
            if(!(*Obj)->TryGetNumberField(TEXT("metal_count"),Rec.MetalCount)||
               !(*Obj)->TryGetNumberField(TEXT("leather_count"),Rec.LeatherCount)||
               !Rec.UsesLeather()||Rec.MetalCount<0||
               Rec.MetalCount>999||Rec.LeatherCount>999)continue;
            if(Rec.IsBackpack())
            {
                if(Group||IdStr!=TEXT("tailor_")+OutStr||!Model()||
                   ColdSteelInventory::Text(Model()->CreateItem(OutStr),TEXT("equipSlot"))!=Rec.Slot)continue;
            }
            else
            {
                if(!Group||!Group->Pieces.Contains(OutStr)||
                   (Rec.UsesMetal()&&Group->Family==TacticalPlans::EFamily::Work)||
                   (!Rec.UsesMetal()&&(Group->Family==TacticalPlans::EFamily::Tactical||Group->Family==TacticalPlans::EFamily::Heavy)))continue;
                Rec.Weights=TacticalPlans::Catalog().WeightsFor(Group->Family,Rec.UsesMetal());
            }
        }
        (*Obj)->TryGetStringField(TEXT("name"), Rec.Name);
        (*Obj)->TryGetStringField(TEXT("armorSet"), Rec.ArmorSet);
        (*Obj)->TryGetStringField(TEXT("setName"), Rec.SetName);
        (*Obj)->TryGetStringField(TEXT("difficulty"), Rec.Difficulty);
        (*Obj)->TryGetStringField(TEXT("patternType"), Rec.PatternType);
        double Num = 0.0;
        if ((*Obj)->TryGetNumberField(TEXT("tier"), Num)) Rec.Tier = FMath::Clamp(FMath::RoundToInt(Num), 1, 4);
        if ((*Obj)->TryGetNumberField(TEXT("timeSeconds"), Num)) Rec.TimeSeconds = FMath::Clamp(Num, 25.0, 240.0);
        if ((*Obj)->TryGetNumberField(TEXT("tolerance"), Num)) Rec.Tolerance = FMath::Clamp(Num, 0.010, 0.12);
        if ((*Obj)->TryGetNumberField(TEXT("liningDefense"), Num)) Rec.LiningDefense = FMath::Clamp(FMath::RoundToInt(Num), 0, 20);

        const TArray<TSharedPtr<FJsonValue>>* BoxArr = nullptr;
        if ((*Obj)->TryGetArrayField(TEXT("iconBox"), BoxArr) && BoxArr->Num() >= 4)
        {
            Rec.IconBox = FVector4d(
                (*BoxArr)[0]->AsNumber(),
                (*BoxArr)[1]->AsNumber(),
                FMath::Max(0.05, (*BoxArr)[2]->AsNumber()),
                FMath::Max(0.05, (*BoxArr)[3]->AsNumber()));
        }

        const TArray<TSharedPtr<FJsonValue>>* OutlineArr = nullptr;
        if ((*Obj)->TryGetArrayField(TEXT("outline"), OutlineArr))
        {
            for (const auto& PtVal : *OutlineArr)
            {
                const TArray<TSharedPtr<FJsonValue>>* Pair = nullptr;
                if (PtVal->TryGetArray(Pair) && Pair->Num() >= 2)
                {
                    Rec.Outline.Add(FVector2D((*Pair)[0]->AsNumber(), (*Pair)[1]->AsNumber()));
                }
            }
        }
        const TArray<TSharedPtr<FJsonValue>>* InpArr = nullptr;
        if ((*Obj)->TryGetArrayField(TEXT("inputs"), InpArr))
        {
            for (const auto& InpVal : *InpArr)
            {
                const TSharedPtr<FJsonObject>* InpObj = nullptr;
                if (!InpVal->TryGetObject(InpObj) || !InpObj || !*InpObj) continue;
                FString ItemId;
                double Cnt = 1.0;
                if ((*InpObj)->TryGetStringField(TEXT("item"), ItemId) && !ItemId.IsEmpty())
                {
                    (*InpObj)->TryGetNumberField(TEXT("count"), Cnt);
                    Rec.Inputs.Add({ItemId, FMath::Max<int64>(1, FMath::RoundToInt64(Cnt))});
                }
            }
        }
        if (Rec.Outline.Num() >= 3)
        {
            RecipeCatalog.Add(MoveTemp(Rec));
        }
    }
    return !RecipeCatalog.IsEmpty();
}

const FTailoringRecipe* UColdSteelTailoringSystem::FindRecipe(FName Id) const
{
    return RecipeCatalog.FindByPredicate([Id](const FTailoringRecipe& R) { return R.Id == Id; });
}

const FTailoringFabric* UColdSteelTailoringSystem::FindFabric(FName Id) const
{
    return FabricCatalog.FindByPredicate([Id](const FTailoringFabric& F) { return F.Id == Id; });
}

bool UColdSteelTailoringSystem::OpenSession(AActor* Station)
{
    if(TownEnergy::Blocked(Station))return false;
    if(OrderPending()&&Model()&&!Model()->IsCampfireInventoryPending())PendingMode.Reset();
    if (RecipeCatalog.IsEmpty()) LoadRecipes();
    if (FabricCatalog.IsEmpty()) LoadFabrics();
    if (RecipeCatalog.IsEmpty() || FabricCatalog.IsEmpty())
    {
        StatusNotice = TEXT("服装裁剪配置缺失，无法打开工作台");
        return false;
    }
    BoundStation = Station;
    auto* OwnerStatus=Model();
    if(!OwnerStatus)return false;
    const auto& Saved=OwnerStatus->ProfileView().TailoringJob;
    if(Saved.Id.IsValid())
    {
        if(!RestoreOrder(Saved))
        {
            StatusNotice=TEXT("暂存工单的版型或材质不可用，已保留工单");
            OwnerStatus->PostBannerNotice(TEXT("裁缝工作台"),StatusNotice);
            BoundStation.Reset();
            return false;
        }
        StatusNotice=Saved.bFinished?TEXT("成品已暂存，请领取或废弃"):TEXT("已恢复上次支付的工单，可继续裁剪或放弃退料");
        return true;
    }
    if(bPaidActive)
    {
        bPaidActive=false;
        OrderTicket.Invalidate();
        PaidMaterials.Reset();
        Phase=ETailoringPhase::Idle;
    }
    if(!HasUnclaimedProduct() && Phase!=ETailoringPhase::Cutting && !EquipmentPlans::Knows(Model(),SelectedRecipe))
    {
        const auto* Known=RecipeCatalog.FindByPredicate([this](const auto& R){return EquipmentPlans::Knows(Model(),R.Id);});
        SelectedRecipe=Known?Known->Id:NAME_None;
        if(!Known)
        {
            StatusNotice=EquipmentPlans::NoneKnown;
            if(auto* Status=Model()) Status->PostBannerNotice(TEXT("裁缝工作台"),StatusNotice);
            BoundStation.Reset();
            return false;
        }
    }
    if (!FindFabric(SelectedFabric)) SelectedFabric = FabricCatalog[0].Id;
    if (HasUnclaimedProduct())
    {
        if (TargetBins.IsEmpty()) RebuildTargetBins();
        StatusNotice = TEXT("此前裁制完成的服装正暂存于工作台，请点击下方「领取裁制成品」");
        return true;
    }
    if (Phase == ETailoringPhase::Idle || Phase == ETailoringPhase::Claimed || Phase == ETailoringPhase::Failed)
    {
        ResetToPreview();
    }
    return true;
}

void UColdSteelTailoringSystem::CloseSession()
{
    if(!OrderPending()&&bPaidActive)
    {
        if(Phase==ETailoringPhase::Cutting)SubmitOrder(TEXT("tailor.cancel"));
        else if(HasUnclaimedProduct())ClaimProduct();
    }
    Phase=ETailoringPhase::Idle;
    bStrokeActive=false;
    BoundStation.Reset();
}

bool UColdSteelTailoringSystem::SelectRecipe(FName RecipeId)
{
    if(OrderPending())return false;
    if (Phase == ETailoringPhase::Cutting) return false;
    if (HasUnclaimedProduct())
    {
        StatusNotice = TEXT("请先领取当前裁制完成的服装，再切换版型");
        return false;
    }
    if (!FindRecipe(RecipeId) || !EquipmentPlans::Knows(Model(),RecipeId)) return false;
    SelectedRecipe = RecipeId;
    ResetToPreview();
    return true;
}

FString UColdSteelTailoringSystem::SelectionNotice(const FString& Material) const
{
    const auto* Rec=CurrentRecipe();
    if(Rec&&Rec->IsBackpack())return TEXT("已选")+Material;
    return FString::Printf(TEXT("已选%s，材质保底 +%.1f%%"),*Material,MaterialBonus()*100.);
}

bool UColdSteelTailoringSystem::SelectFabric(FName FabricId)
{
    if(OrderPending())return false;
    if (Phase == ETailoringPhase::Cutting) return false;
    if (HasUnclaimedProduct())
    {
        StatusNotice = TEXT("请先领取当前裁制完成的服装，再更换面料");
        return false;
    }
    if (!FindFabric(FabricId)) return false;
    SelectedFabric = FabricId;
    StatusNotice = SelectionNotice(FindFabric(FabricId)->Name);
    return true;
}

const FTailoringChoice* UColdSteelTailoringSystem::CurrentMetal() const
{
    const auto* Rec=CurrentRecipe();
    return Rec&&Rec->UsesMetal()&&MetalOptions.IsValidIndex(MetalIndex)?&MetalOptions[MetalIndex]:nullptr;
}
const FTailoringChoice* UColdSteelTailoringSystem::CurrentLeather() const
{
    const auto* Rec=CurrentRecipe();
    return Rec&&Rec->UsesLeather()&&LeatherOptions.IsValidIndex(LeatherIndex)?&LeatherOptions[LeatherIndex]:nullptr;
}
bool UColdSteelTailoringSystem::SelectMetal(int32 Index)
{
    if(OrderPending()||IsCutting()||HasUnclaimedProduct()||!CurrentMetal()||!MetalOptions.IsValidIndex(Index))return false;
    MetalIndex=Index;
    StatusNotice=SelectionNotice(MetalOptions[Index].Name);
    return true;
}
bool UColdSteelTailoringSystem::SelectLeather(int32 Index)
{
    if(OrderPending()||IsCutting()||HasUnclaimedProduct()||!CurrentLeather()||!LeatherOptions.IsValidIndex(Index))return false;
    LeatherIndex=Index;
    StatusNotice=SelectionNotice(LeatherOptions[Index].Name);
    return true;
}
double UColdSteelTailoringSystem::FabricContribution(const FTailoringFabric& Fabric) const
{
    const auto* Rec=CurrentRecipe();
    if(Rec&&Rec->IsBackpack())return 0.;
    return Rec?Fabric.Bonus*Rec->Weights.Fabric():Fabric.Bonus;
}
double UColdSteelTailoringSystem::MetalContribution(const FTailoringChoice& Metal) const
{
    const auto* Rec=CurrentRecipe();
    return Rec?Metal.Bonus*Rec->Weights.Metal:0.;
}
double UColdSteelTailoringSystem::LeatherContribution(const FTailoringChoice& Leather) const
{
    const auto* Rec=CurrentRecipe();
    return Rec?Leather.Bonus*Rec->Weights.Leather:0.;
}

bool UColdSteelTailoringSystem::InputsFor(TArray<FColdSteelCraftingInput>& OutInputs) const
{
    OutInputs.Reset();
    const auto* Rec = CurrentRecipe();
    const auto* Fab = CurrentFabric();
    if (!Rec || !Fab) return false;
    if((Rec->UsesMetal()&&!CurrentMetal())||(Rec->UsesLeather()&&!CurrentLeather()))return false;
    OutInputs = Rec->Inputs;
    if(Rec->UsesMetal())OutInputs.Add({CurrentMetal()->Id.ToString(),Rec->MetalCount});
    if(Rec->UsesLeather())OutInputs.Add({CurrentLeather()->Id.ToString(),Rec->LeatherCount});
    const FString FabId = Fab->Id.ToString();
    if (auto* Existing = OutInputs.FindByPredicate([&](const FColdSteelCraftingInput& In) { return In.Item == FabId; }))
    {
        Existing->Count += 1;
    }
    else
    {
        OutInputs.Add({FabId, 1});
    }
    return true;
}

bool UColdSteelTailoringSystem::GetPaidMaterials(TArray<FColdSteelCraftingInput>& OutPaid) const
{
    OutPaid = PaidMaterials;
    return bPaidActive;
}

bool UColdSteelTailoringSystem::GetDiscardRefund(TArray<FColdSteelCraftingInput>& OutRefund, FString& OutReason) const
{
    OutRefund.Reset();
    OutReason.Reset();
    if (!HasUnclaimedProduct() && !(Phase == ETailoringPhase::Cutting && !bPracticeMode && bPaidActive))
    {
        return false;
    }
    if (bMaterialsWaived)
    {
        OutReason = TEXT("本轮免材料制作 · 废弃不返料");
        return true;
    }
    auto* Status = Model();
    TArray<FString> Parts;
    for (const auto& Paid : PaidMaterials)
    {
        const int64 Refund = Paid.Count / 2;
        if (Refund <= 0) continue;
        OutRefund.Add({Paid.Item, Refund});
        const FString Name = Status ? ColdSteelInventory::Text(Status->CreateItem(Paid.Item), TEXT("name")) : Paid.Item;
        Parts.Add(FString::Printf(TEXT("%s × %lld"), Name.IsEmpty() ? *Paid.Item : *Name, Refund));
    }
    OutReason = Parts.IsEmpty()
        ? TEXT("废弃返还：无（各项材料折半不足 1 个）")
        : TEXT("废弃返还至背包：") + FString::Join(Parts, TEXT("、"));
    return true;
}

bool UColdSteelTailoringSystem::CanStart(bool bPractice, FString& OutReason) const
{
    OutReason.Reset();
    if(OrderPending()){OutReason=TEXT("裁缝工单正在同步");return false;}
    if (!CurrentRecipe() || !CurrentFabric())
    {
        OutReason = TEXT("请先选择服装款式与裁剪面料");
        return false;
    }
    if (Phase == ETailoringPhase::Cutting)
    {
        OutReason = TEXT("当前正在裁剪进行中");
        return false;
    }
    if (HasUnclaimedProduct())
    {
        OutReason = TEXT("请先领取已裁制完成的服装");
        return false;
    }
    if (!EquipmentPlans::Knows(Model(),SelectedRecipe)){OutReason=EquipmentPlans::Locked;return false;}
    if(CurrentRecipe()->UsesMetal()&&!CurrentMetal()){OutReason=TEXT("请选择金属锭");return false;}
    if(CurrentRecipe()->UsesLeather()&&!CurrentLeather()){OutReason=TEXT("请选择皮革");return false;}
    if (bPractice) return true;

    auto* Status = Model();
    if (!Status)
    {
        OutReason = TEXT("背包档案未就绪");
        return false;
    }
    if (UDevelopmentTuningSubsystem::IsFreeCrafting(Status))
    {
        return true;
    }
    TArray<FColdSteelCraftingInput> Needed;
    if (!InputsFor(Needed))
    {
        OutReason = TEXT("配方配置无效");
        return false;
    }
    for (const auto& Req : Needed)
    {
        const int64 Have = Status->CountMaterial(Req.Item);
        if (Have < Req.Count)
        {
            const FString ItemName = ColdSteelInventory::Text(Status->CreateItem(Req.Item), TEXT("name"));
            OutReason = FString::Printf(TEXT("缺少材料：%s（%lld / %lld）"),
                ItemName.IsEmpty() ? *Req.Item : *ItemName, Have, Req.Count);
            return false;
        }
    }
    return true;
}

bool UColdSteelTailoringSystem::IsFreeCrafting() const
{
    const auto* Status = Model();
    return Status && UDevelopmentTuningSubsystem::IsFreeCrafting(Status);
}

bool UColdSteelTailoringSystem::StartCutting(bool bPractice)
{
    if(OrderPending()||TownEnergy::Blocked(BoundStation.Get()))return false;
    FString Reason;
    if(!CanStart(bPractice,Reason)){StatusNotice=Reason;return false;}
    if(!bPractice)return SubmitOrder(TEXT("tailor.start"));
    ResetToPreview();
    PaidMaterials.Reset();
    bPaidActive=bMaterialsWaived=false;
    bPracticeMode=true;
    Phase=ETailoringPhase::Cutting;
    StatusNotice=TEXT("试裁练习中，沿亮白虚线描边，不消耗材料");
    return true;
}

void UColdSteelTailoringSystem::ResetToPreview()
{
    bAwaitingRetry=false;
    CutStrokes.Reset();
    CachedTotalPts = 0;
    CachedStrayPts = 0;
    CachedErrNormSum = 0.0;
    CachedCoveredCount = 0;
    CachedBinPrecSum = 0.0;
    CachedDrawnLength = 0.0;
    UndosUsed = 0;
    Elapsed = 0.0;
    LiveCoverage = 0.0;
    LivePrecision = 1.0;
    LiveSmoothness = 1.0;
    LiveScore = 0.0;
    bStrokeActive = false;
    bPracticeMode = false;
    PendingProduct = FColdSteelItem();
    RebuildTargetBins();
    Phase = ETailoringPhase::Preview;
    StatusNotice = TEXT("选好服装样式与核心面料后，点击「开始正式裁剪」沿白色虚线连线裁衣");
}

void UColdSteelTailoringSystem::RebuildTargetBins()
{
    TargetBins.Reset();
    OutlinePerimeter = 1.0;
    const auto* Rec = CurrentRecipe();
    if (!Rec || Rec->Outline.Num() < 3) return;

    const TArray<FVector2D>& Poly = Rec->Outline;
    const int32 N = Poly.Num();
    TArray<double> CumLen;
    CumLen.Reserve(N + 1);
    CumLen.Add(0.0);
    double TotalLen = 0.0;
    for (int32 I = 0; I < N; ++I)
    {
        TotalLen += FVector2D::Distance(Poly[I], Poly[(I + 1) % N]);
        CumLen.Add(TotalLen);
    }
    if (TotalLen <= 1e-6) return;
    OutlinePerimeter = TotalLen;

    TargetBins.SetNum(TailoringPerimeterBins);
    int32 Seg = 0;
    for (int32 B = 0; B < TailoringPerimeterBins; ++B)
    {
        const double TargetD = TotalLen * (double(B) / double(TailoringPerimeterBins));
        while (Seg + 1 < N && CumLen[Seg + 1] < TargetD) ++Seg;
        const double SegLen = FMath::Max(1e-6, CumLen[Seg + 1] - CumLen[Seg]);
        const double T = FMath::Clamp((TargetD - CumLen[Seg]) / SegLen, 0.0, 1.0);
        TargetBins[B].Pos = FMath::Lerp(Poly[Seg], Poly[(Seg + 1) % N], T);
        TargetBins[B].BestError = 1.f;
        TargetBins[B].bCovered = false;
    }
}

double UColdSteelTailoringSystem::DistanceToOutline(FVector2D Point, int32* OutNearestBin) const
{
    const auto* Rec = CurrentRecipe();
    if (!Rec || Rec->Outline.Num() < 3) return 1.0;

    double MinDistSq = 1e9;
    const auto& Poly = Rec->Outline;
    const int32 N = Poly.Num();
    for (int32 I = 0; I < N; ++I)
    {
        const double D2 = SegmentDistanceSq(Point, Poly[I], Poly[(I + 1) % N]);
        if (D2 < MinDistSq) MinDistSq = D2;
    }
    if (OutNearestBin && !TargetBins.IsEmpty())
    {
        double BestBinD2 = 1e9;
        int32 BestIdx = 0;
        for (int32 B = 0; B < TargetBins.Num(); ++B)
        {
            const double D2 = (Point - TargetBins[B].Pos).SizeSquared();
            if (D2 < BestBinD2)
            {
                BestBinD2 = D2;
                BestIdx = B;
            }
        }
        *OutNearestBin = BestIdx;
    }
    return FMath::Sqrt(MinDistSq);
}

void UColdSteelTailoringSystem::BeginStroke(FVector2D NormPos)
{
    if(OrderPending()||NormPos.ContainsNaN())return;
    if(TownEnergy::Blocked(BoundStation.Get()))return;
    if (Phase != ETailoringPhase::Cutting) return;
    if (CachedTotalPts >= TailoringMaxStrokePoints)
    {
        StatusNotice = TEXT("画笔轨迹已达上限，请点击「完成裁剪」或撤销多余笔画");
        return;
    }
    NormPos.X = FMath::Clamp(NormPos.X, 0.0, 1.0);
    NormPos.Y = FMath::Clamp(NormPos.Y, 0.0, 1.0);
    CutStrokes.AddDefaulted();
    bStrokeActive = true;
    RecordSamplePoint(NormPos);
    UpdateScoresFromCounters();
}

void UColdSteelTailoringSystem::AddStrokePoint(FVector2D NormPos)
{
    if(OrderPending()||NormPos.ContainsNaN())return;
    if(TownEnergy::Blocked(BoundStation.Get()))return;
    if (Phase != ETailoringPhase::Cutting || !bStrokeActive || CutStrokes.IsEmpty()) return;
    if (CachedTotalPts >= TailoringMaxStrokePoints) return;
    NormPos.X = FMath::Clamp(NormPos.X, 0.0, 1.0);
    NormPos.Y = FMath::Clamp(NormPos.Y, 0.0, 1.0);

    auto& Active = CutStrokes.Last();
    if (Active.Points.IsEmpty())
    {
        RecordSamplePoint(NormPos);
    }
    else
    {
        const FVector2D Prev = Active.Points.Last().Pos;
        const double Dist = FVector2D::Distance(Prev, NormPos);
        if (Dist < 0.0035) return;
        const int32 SubSteps = FMath::Clamp(FMath::CeilToInt(Dist / 0.0075), 1, 24);
        for (int32 S = 1; S <= SubSteps && CachedTotalPts < TailoringMaxStrokePoints; ++S)
        {
            const double Alpha = double(S) / double(SubSteps);
            RecordSamplePoint(FMath::Lerp(Prev, NormPos, Alpha));
        }
    }
    UpdateScoresFromCounters();
    if (LiveCoverage >= Rules.AutoCompleteCoverage)
    {
        bStrokeActive = false;
        EvaluateFinal(false);
    }
}

void UColdSteelTailoringSystem::EndStroke()
{
    bStrokeActive = false;
}

bool UColdSteelTailoringSystem::UndoStroke()
{
    if(OrderPending())return false;
    if (Phase != ETailoringPhase::Cutting || CutStrokes.IsEmpty() || UndosUsed >= Rules.UndoLimit) return false;
    bStrokeActive = false;
    CutStrokes.Pop();
    ++UndosUsed;
    RecomputeMetricsFromStrokes();
    StatusNotice = FString::Printf(TEXT("已撤销上一刀（剩余撤销 %d / %d）"), UndosRemaining(), Rules.UndoLimit);
    return true;
}

void UColdSteelTailoringSystem::RecordSamplePoint(FVector2D NormPos)
{
    if (CachedTotalPts >= TailoringMaxStrokePoints || CutStrokes.IsEmpty()) return;
    const auto* Rec = CurrentRecipe();
    const double Tol = FMath::Max(0.010, Rec ? Rec->Tolerance : 0.022);
    const double Err = DistanceToOutline(NormPos);
    uint8 Band = 0;
    if (Err > Tol * 1.05) Band = 2;
    else if (Err > Tol * 0.45) Band = 1;

    auto& ActivePts = CutStrokes.Last().Points;
    if (!ActivePts.IsEmpty())
    {
        CachedDrawnLength += FVector2D::Distance(ActivePts.Last().Pos, NormPos);
    }
    ActivePts.Add({NormPos, float(Err), Band});

    ++CachedTotalPts;
    if (Band == 2) ++CachedStrayPts;
    CachedErrNormSum += FMath::Clamp(Err / (Tol * 0.85), 0.0, 2.0);

    const double CoverRadius = Tol * 1.10;
    const double CoverRadiusSq = CoverRadius * CoverRadius;
    for (auto& Bin : TargetBins)
    {
        const double D2 = (NormPos - Bin.Pos).SizeSquared();
        if (D2 <= CoverRadiusSq)
        {
            const float D = float(FMath::Sqrt(D2));
            if (!Bin.bCovered)
            {
                Bin.bCovered = true;
                Bin.BestError = D;
                ++CachedCoveredCount;
                CachedBinPrecSum += BinPrecisionFor(D, Tol);
            }
            else if (D < Bin.BestError)
            {
                CachedBinPrecSum += BinPrecisionFor(D, Tol) - BinPrecisionFor(Bin.BestError, Tol);
                Bin.BestError = D;
            }
        }
    }
}

void UColdSteelTailoringSystem::UpdateScoresFromCounters()
{
    const auto* Rec = CurrentRecipe();
    if (!Rec || TargetBins.IsEmpty()) return;

    LiveCoverage = double(CachedCoveredCount) / double(TargetBins.Num());
    const double BinPrecision = CachedCoveredCount > 0 ? (CachedBinPrecSum / double(CachedCoveredCount)) : 1.0;
    const double StrokePrecision = CachedTotalPts > 0
        ? FMath::Clamp(1.0 - (CachedErrNormSum / double(CachedTotalPts)), 0.0, 1.0)
        : 1.0;
    // All-point real stroke accuracy carries 65% so sloppy scribbles cannot hide behind per-bin best hits
    LivePrecision = CachedCoveredCount > 0 ? (StrokePrecision * 0.65 + BinPrecision * 0.35) : 1.0;

    const double CurStray = CachedTotalPts > 0 ? double(CachedStrayPts) / double(CachedTotalPts) : 0.0;
    // Accelerating penalty when red-line stray ratio crosses 10%
    const double StrayPenalty = CurStray * 1.50 + FMath::Max(0.0, CurStray - 0.10) * 2.50;
    const double UndoPenalty = double(UndosUsed) * 0.08;
    // Smooth continuous stroke discipline: excessive pen-lifts slightly trim smoothness
    const double LiftPenalty = double(FMath::Max(0, CutStrokes.Num() - 3)) * 0.035;
    // Anti-scribble guard: redrawing >1.55x perimeter progressively penalizes smoothness
    const double LengthRatio = OutlinePerimeter > 1e-4 ? (CachedDrawnLength / OutlinePerimeter) : 0.0;
    const double OversketchPenalty = FMath::Clamp((LengthRatio - 1.55) * 0.55, 0.0, 0.55);
    LiveSmoothness = FMath::Clamp(1.0 - StrayPenalty - UndoPenalty - LiftPenalty - OversketchPenalty, 0.0, 1.0);

    const double ParTime = FMath::Max(20.0, Rec->TimeSeconds);
    const double SpeedScore = FMath::Clamp(1.10 - (Elapsed / ParTime) * 0.45, 0.30, 1.0);

    if (CachedCoveredCount == 0)
    {
        LiveScore = 0.0;
    }
    else
    {
        const double Weighted =
            Rules.PrecisionWeight * LivePrecision +
            Rules.CoverageWeight * LiveCoverage +
            Rules.SmoothnessWeight * LiveSmoothness +
            Rules.SpeedWeight * SpeedScore;
        LiveScore = FMath::Clamp(Weighted * 100.0, 0.0, 100.0);
    }
}

void UColdSteelTailoringSystem::RecomputeMetricsFromStrokes()
{
    const auto* Rec = CurrentRecipe();
    if (!Rec || TargetBins.IsEmpty()) return;
    const double Tol = FMath::Max(0.010, Rec->Tolerance);
    const double CoverRadius = Tol * 1.10;
    const double CoverRadiusSq = CoverRadius * CoverRadius;

    for (auto& Bin : TargetBins)
    {
        Bin.bCovered = false;
        Bin.BestError = 1.f;
    }

    CachedTotalPts = 0;
    CachedStrayPts = 0;
    CachedErrNormSum = 0.0;
    CachedCoveredCount = 0;
    CachedBinPrecSum = 0.0;
    CachedDrawnLength = 0.0;

    for (const auto& Stroke : CutStrokes)
    {
        for (int32 I = 0; I < Stroke.Points.Num(); ++I)
        {
            const auto& Pt = Stroke.Points[I];
            if (I > 0) CachedDrawnLength += FVector2D::Distance(Stroke.Points[I - 1].Pos, Pt.Pos);
            ++CachedTotalPts;
            if (Pt.Band == 2) ++CachedStrayPts;
            CachedErrNormSum += FMath::Clamp(double(Pt.Error) / (Tol * 0.85), 0.0, 2.0);

            for (auto& Bin : TargetBins)
            {
                const double D2 = (Pt.Pos - Bin.Pos).SizeSquared();
                if (D2 <= CoverRadiusSq)
                {
                    const float D = float(FMath::Sqrt(D2));
                    Bin.bCovered = true;
                    if (D < Bin.BestError) Bin.BestError = D;
                }
            }
        }
    }

    for (const auto& Bin : TargetBins)
    {
        if (Bin.bCovered)
        {
            ++CachedCoveredCount;
            CachedBinPrecSum += BinPrecisionFor(Bin.BestError, Tol);
        }
    }

    UpdateScoresFromCounters();
}

bool UColdSteelTailoringSystem::FinishCutting()
{
    if(OrderPending())return false;
    if(TownEnergy::Blocked(BoundStation.Get()))return false;
    if (Phase != ETailoringPhase::Cutting) return false;
    if (LiveCoverage < Rules.RequiredCoverage)
    {
        StatusNotice = FString::Printf(
            TEXT("当前覆盖仅 %.0f%%（需 ≥%.0f%% 才可结算），请继续沿白色虚线描边；如需中断请点「放弃裁剪」"),
            LiveCoverage * 100.0, Rules.RequiredCoverage * 100.0);
        return false;
    }
    bStrokeActive = false;
    EvaluateFinal(false);
    return true;
}

bool UColdSteelTailoringSystem::AbortCutting()
{
    if(Phase!=ETailoringPhase::Cutting||OrderPending())return false;
    bStrokeActive=false;
    if(!bPracticeMode)return SubmitOrder(TEXT("tailor.cancel"));
    ResetToPreview();
    StatusNotice=TEXT("已结束试裁练习，未消耗材料");
    return true;
}

void UColdSteelTailoringSystem::EvaluateFinal(bool bTimedOut)
{
    if(OrderPending())return;
    RecomputeMetricsFromStrokes();
    if(!bPracticeMode)
    {
        if(!SubmitOrder(TEXT("tailor.finish")))bAwaitingRetry=true;
        return;
    }
    if(StrayRatio()>Rules.MaxStrayRatio||LiveCoverage<Rules.RequiredCoverage||LiveScore<Rules.MinimumPassScore)
    {
        Phase=ETailoringPhase::Failed;
        StatusNotice=FString::Printf(TEXT("试裁%s，覆盖 %.0f%%，匹配 %.1f 分，未消耗材料"),
            bTimedOut?TEXT("超时"):TEXT("未达标"),LiveCoverage*100.,LiveScore);
        return;
    }
    if(auto* Status=Model())
    {
        PendingProduct=Status->CreateItem(CurrentRecipe()->Output);
        StampProduct(PendingProduct,LiveScore,LivePrecision,LiveCoverage);
    }
    Phase=ETailoringPhase::Complete;
    StatusNotice=CurrentRecipe()&&CurrentRecipe()->IsBackpack()?
        FString::Printf(TEXT("试裁完成 · %s（匹配 %.1f 分）"),*ColdSteelTailoringQuality::Label(LiveScore),LiveScore):
        FString::Printf(TEXT("试裁完成 · %s（匹配 %.1f 分 · 正式裁剪可获 +%.2f%%）"),
        *ColdSteelTailoringQuality::Label(LiveScore),LiveScore,(TotalMultiplier()-1.)*100.);
}

bool UColdSteelTailoringSystem::ClaimProduct()
{
    if(Phase!=ETailoringPhase::Complete||OrderPending())return false;
    if(bPracticeMode){ResetToPreview();return true;}
    return HasUnclaimedProduct()&&SubmitOrder(TEXT("tailor.claim"));
}

bool UColdSteelTailoringSystem::DiscardProduct()
{
    return HasUnclaimedProduct()&&!OrderPending()&&SubmitOrder(TEXT("tailor.cancel"));
}

void UColdSteelTailoringSystem::Tick(float DeltaTime)
{
    if(OrderPending()||bAwaitingRetry)return;
    if(TownEnergy::Blocked(BoundStation.Get()))return ;
    if (Phase != ETailoringPhase::Cutting) return;
    Elapsed += FMath::Clamp(double(DeltaTime), 0.0, 0.1);
    const auto* Rec = CurrentRecipe();
    const double Limit = Rec ? Rec->TimeSeconds : 75.0;
    if (Elapsed >= Limit)
    {
        Elapsed = Limit;
        bStrokeActive = false;
        EvaluateFinal(true);
    }
}

double UColdSteelTailoringSystem::RemainingSeconds() const
{
    const auto* Rec = CurrentRecipe();
    const double Limit = Rec ? Rec->TimeSeconds : 75.0;
    return FMath::Max(0.0, Limit - Elapsed);
}

double UColdSteelTailoringSystem::MaterialBonus() const
{
    if(const auto* Rec=CurrentRecipe();Rec&&Rec->IsBackpack())return 0.;
    if(bPaidActive)return OrderBonus;
    const auto* Fab = CurrentFabric();
    if(!Fab)return 0.;
    const auto* Metal=CurrentMetal();
    const auto* Leather=CurrentLeather();
    // Quantities determine the cost only. Each selected grade contributes once.
    const double Total=FabricContribution(*Fab)+(Metal?MetalContribution(*Metal):0.)+(Leather?LeatherContribution(*Leather):0.);
    return FMath::Clamp(FMath::RoundToDouble(Total*10000.)/10000.,0.,ColdSteelTailoringQuality::MaxMaterialBonus);
}

bool UColdSteelTailoringSystem::StampProduct(FColdSteelItem& Item,double Score,double Precision,double Coverage) const
{
    const auto* Fab=CurrentFabric();
    const auto* Metal=CurrentMetal();
    const auto* Leather=CurrentLeather();
    return Fab&&ColdSteelTailoringQuality::Apply(Item,Score,Precision,Coverage,MaterialBonus(),Fab->Id,Fab->Name,0,
        Metal?Metal->Id:NAME_None,Leather?Leather->Id:NAME_None);
}

double UColdSteelTailoringSystem::SkillBonus() const
{
    if(const auto* Rec=CurrentRecipe();Rec&&Rec->IsBackpack())return 0.;
    return ColdSteelTailoringQuality::SkillBonus(LiveScore);
}

double UColdSteelTailoringSystem::TotalMultiplier() const
{
    if(const auto* Rec=CurrentRecipe();Rec&&Rec->IsBackpack())return 1.;
    return ColdSteelTailoringQuality::ComputeMultiplier(MaterialBonus(), LiveScore);
}
