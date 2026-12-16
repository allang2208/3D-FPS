#include "WoodworkingSystem.h"
#include "ForgingSystem.h"
#include "WoodworkingQuality.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Engine/GameInstance.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"

bool UWoodworkingSystem::LoadCores()
{
    FString Raw;TSharedPtr<FJsonObject> Root;
    if(!FFileHelper::LoadFileToString(Raw,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData/wood-cores.json")))
        ||!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Raw),Root)||!Root)return false;
    const TArray<TSharedPtr<FJsonValue>>* Values=nullptr;if(!Root->TryGetArrayField(TEXT("cores"),Values))return false;
    TArray<FWoodworkingCore> Parsed;
    for(const auto& Value:*Values)
    {
        const TSharedPtr<FJsonObject>* O=nullptr;FString Id,Path;FWoodworkingCore C;
        if(!Value->TryGetObject(O)||!O||!*O||!(*O)->TryGetStringField(TEXT("item"),Id)||Id.IsEmpty()
            ||!(*O)->TryGetStringField(TEXT("name"),C.Name)||!(*O)->TryGetStringField(TEXT("material"),Path)
            ||!(*O)->TryGetNumberField(TEXT("damage_bonus"),C.Bonus)||!FMath::IsFinite(C.Bonus)||C.Bonus<0||C.Bonus>ColdSteelWoodQuality::MaxMaterialBonus)return false;
        C.Id=FName(*Id);C.Material=FSoftObjectPath(Path);
        if(C.Material.IsNull()||Parsed.ContainsByPredicate([&](const auto& Existing){return Existing.Id==C.Id;}))return false;
        Parsed.Add(MoveTemp(C));
    }
    if(Parsed.IsEmpty())return false;
    CoreCatalog=MoveTemp(Parsed);SelectedCore=CoreCatalog[0].Id;
    MetalCatalog.Reset();
    const auto* Forge=GetGameInstance()->GetSubsystem<UColdSteelForgingSystem>();
    auto* Status=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if(Forge&&Status)for(const auto& Metal:Forge->Metals())
    {
        FWoodworkingCore Choice;
        Choice.Id=Metal.Item;
        Choice.Bonus=Metal.Bonus;
        Choice.Name=ColdSteelInventory::Text(Status->CreateItem(Metal.Item.ToString()),TEXT("name"));
        if(!Choice.Name.IsEmpty())MetalCatalog.Add(MoveTemp(Choice));
    }
    SelectedMetal=MetalCatalog.IsEmpty()?NAME_None:MetalCatalog[0].Id;
    ShieldMetals.Reset();LeatherCatalog.Reset();SelectedLeather=NAME_None;
    const auto* Craft=GetGameInstance()->GetSubsystem<UColdSteelCraftingSystem>();
    const auto* Shield=Craft?Craft->Find(TEXT("woodwork_wooden_buckler")):nullptr;
    if(Shield&&Shield->LeatherCount>0&&Status)
    {
        ShieldMetals=MetalCatalog;
        for(auto& M:ShieldMetals)M.Bonus*=Shield->MetalShare;
        const int32 Tiers=Shield->LeatherTiers.Num();
        for(int32 Index=0;Index<Tiers;++Index)
        {
            FWoodworkingCore Choice;
            Choice.Id=Shield->LeatherTiers[Index];
            Choice.Name=ColdSteelInventory::Text(Status->CreateItem(Choice.Id.ToString()),TEXT("name"));
            if(Choice.Name.IsEmpty()){LeatherCatalog.Reset();break;}
            Choice.Bonus=ColdSteelWoodQuality::MaxMaterialBonus*(1.-Shield->MetalShare)*Index/(Tiers-1);
            LeatherCatalog.Add(MoveTemp(Choice));
        }
        if(!LeatherCatalog.IsEmpty())SelectedLeather=LeatherCatalog[0].Id;
    }
    return true;
}
const FWoodworkingCore* UWoodworkingSystem::FindCore(FName Id) const
{return CoreCatalog.FindByPredicate([Id](const auto& C){return C.Id==Id;});}
bool UWoodworkingSystem::UsesMetal() const
{
    // Paid jobs own their original selection, including older wood-core compound bows.
    if(HasPendingJob())return Job().Core.ToString().EndsWith(TEXT("Ingot"));
    const auto* P=Pattern();
    const auto* Recipe=P?GetGameInstance()->GetSubsystem<UColdSteelCraftingSystem>()->Find(P->CraftRecipe):nullptr;
    return Recipe&&Recipe->MetalCount>0;
}
FName UWoodworkingSystem::Core() const
{return HasPendingJob()?Job().Core:(UsesMetal()?SelectedMetal:SelectedCore);}
bool UWoodworkingSystem::UsesLeather() const
{
    // Old shield jobs paid a wood core. Leave their price and quality untouched.
    if(HasPendingJob())return Job().Recipe==TEXT("woodwork_wooden_buckler")&&UsesMetal();
    const auto* P=Pattern();
    return P&&P->CraftRecipe==TEXT("woodwork_wooden_buckler")&&UsesMetal();
}
const TArray<FWoodworkingCore>& UWoodworkingSystem::Cores() const
{
    if(!UsesMetal())return CoreCatalog;
    return UsesLeather()?ShieldMetals:MetalCatalog;
}
FName UWoodworkingSystem::Leather() const
{
    if(!UsesLeather())return NAME_None;
    return HasPendingJob()?ColdSteelWoodQuality::LeatherId(Job().Item):SelectedLeather;
}
bool UWoodworkingSystem::SelectLeather(int64 Tier)
{
    if(!CanSelect()||!UsesLeather()||Tier<1||Tier>LeatherCatalog.Num())
    {Notice=TEXT("请选择可用的皮革等级");return false;}
    SelectedLeather=LeatherCatalog[int32(Tier-1)].Id;
    return true;
}
bool UWoodworkingSystem::SelectCore(FName Id)
{
    if(!CanSelect()||!Cores().ContainsByPredicate([Id](const auto& C){return C.Id==Id;}))
    {Notice=TEXT("请先处理已有工件，并选择配方对应的材质");return false;}
    if(UsesMetal())SelectedMetal=Id;else SelectedCore=Id;
    return true;
}
bool UWoodworkingSystem::InputsFor(TArray<FColdSteelCraftingInput>& Inputs) const
{
    Inputs.Reset();const auto* P=Pattern();
    if(!P)return false;
    if(HasPendingJob())
    {
        for(const auto& Paid:Job().PaidMaterials)Inputs.Add({Paid.Key,Paid.Value});return true;
    }
    return RecipeInputs(P->CraftRecipe,Core(),Inputs);
}
bool UWoodworkingSystem::RecipeInputs(FName CraftRecipe,FName CoreId,TArray<FColdSteelCraftingInput>& Inputs) const
{
    Inputs.Reset();
    const auto* Craft=GetGameInstance()->GetSubsystem<UColdSteelCraftingSystem>();
    const auto* Recipe=Craft?Craft->Find(CraftRecipe):nullptr;
    if(!Recipe||!Catalog.ContainsByPredicate([CraftRecipe](const auto& Entry){return Entry.CraftRecipe==CraftRecipe;}))return false;
    // Resolve against the requested recipe, never the currently highlighted pattern.
    const auto& Choices=Recipe->LeatherCount>0?ShieldMetals:(Recipe->MetalCount>0?MetalCatalog:CoreCatalog);
    const auto* C=Choices.FindByPredicate([CoreId](const auto& Choice){return Choice.Id==CoreId;});
    if(!C)return false;
    if(Recipe->LeatherCount>0&&!LeatherCatalog.ContainsByPredicate(
        [this](const auto& L){return L.Id==SelectedLeather;}))return false;
    const int32 Quantity=Recipe->MetalCount>0?Recipe->MetalCount:1;
    Inputs=Recipe->Inputs;
    if(auto* Existing=Inputs.FindByPredicate([&](const auto& Input){return Input.Item==C->Id.ToString();}))Existing->Count+=Quantity;
    else Inputs.Add({C->Id.ToString(),Quantity});
    if(Recipe->LeatherCount>0)Inputs.Add({SelectedLeather.ToString(),Recipe->LeatherCount});
    return true;
}
double UWoodworkingSystem::MaterialBonus() const
{
    if(HasPendingJob())return Job().QualityVersion>=ColdSteelWoodQuality::Version?Job().MaterialBonus:0.;
    const FName Id=Core();
    const auto* Choice=Cores().FindByPredicate([Id](const auto& Entry){return Entry.Id==Id;});
    if(!Choice)return 0.;
    if(!UsesLeather())return Choice->Bonus;
    const auto* Hide=LeatherCatalog.FindByPredicate([this](const auto& L){return L.Id==SelectedLeather;});
    if(!Hide)return 0.;
    // Round once in basis points. The top pair must remain exactly within the save limit.
    return FMath::Clamp(FMath::RoundToDouble((Choice->Bonus+Hide->Bonus)*10000.)/10000.,
                        0.,ColdSteelWoodQuality::MaxMaterialBonus);
}
double UWoodworkingSystem::ProcessingBonus() const
{
    if(!HasPendingJob())return 0.;
    const bool Settled=Job().bFinished;const double Score=Settled?Job().Quality:Quality();
    if(Job().QualityVersion<ColdSteelWoodQuality::Version)return ColdSteelWoodQuality::FromScore(Score)-1.;
    const bool Finished=Settled||Phase==EWoodworkingPhase::Complete||Phase==EWoodworkingPhase::Failed;
    const double Progress=Finished?1.:FMath::Clamp(Board.Metrics().Clearance/FMath::Max(.01,Rules.RequiredClearance),0.,1.);
    return ColdSteelWoodQuality::SkillBonus(Score)*Progress;
}
