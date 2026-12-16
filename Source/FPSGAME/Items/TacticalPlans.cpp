#include "TacticalPlans.h"
#include "../UI/ColdSteelItemReadCache.h"
#include "../UI/ColdSteelInventoryTypes.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"

namespace TacticalPlans
{
const FGroup* FCatalog::ForPlan(const FString& Id) const
{
    const int32* Index=ByPlan.Find(Id);
    return Index?&Groups[*Index]:nullptr;
}
const FGroup* FCatalog::ForRecipe(FName Id) const
{
    const int32* Index=ByRecipe.Find(Id);
    return Index?&Groups[*Index]:nullptr;
}

static FCatalog Load()
{
    FString Raw;
    TSharedPtr<FJsonObject> Root;
    if(!FFileHelper::LoadFileToString(Raw,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData/tactical-designs.json")))||
       !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Raw),Root)||!Root)return {};
    FCatalog Index;
    const TArray<TSharedPtr<FJsonValue>>* Sets=nullptr;
    TArray<FString> LeatherIds;
    FString Belt;
    double FabricWeight=0.;
    if(!Root->TryGetArrayField(TEXT("sets"),Sets)||!Sets||!Root->TryGetStringField(TEXT("belt"),Belt)||
       !Root->TryGetStringArrayField(TEXT("leather_tiers"),LeatherIds)||LeatherIds.Num()<2||
       !Root->TryGetNumberField(TEXT("metal_weight"),Index.Tactical.Metal)||
       !Root->TryGetNumberField(TEXT("fabric_weight"),FabricWeight)||
       !(Index.Tactical.Metal>0.&&FabricWeight>0.&&Index.Tactical.Metal+FabricWeight<1.))return {};
    Index.Tactical.Leather=1.-Index.Tactical.Metal-FabricWeight;
    for(const auto& Id:LeatherIds)Index.Leathers.AddUnique(FName(*Id));
    if(Index.Leathers.Num()!=LeatherIds.Num()||Belt.IsEmpty())return {};
    const auto AppendFamily=[&Index](const TArray<TSharedPtr<FJsonValue>>& Rows,const FString& BeltId,EFamily Family)
    {
        for(const auto& Value:Rows)
        {
            const TSharedPtr<FJsonObject>* Obj=nullptr;
            FString Key;FGroup Group;
            if(!Value->TryGetObject(Obj)||!Obj||!*Obj||!(*Obj)->TryGetStringField(TEXT("id"),Key)||
               !(*Obj)->TryGetStringField(TEXT("name"),Group.Name)||
               !(*Obj)->TryGetStringArrayField(TEXT("pieces"),Group.Pieces)||Group.Pieces.Num()!=5)return false;
            Group.Family=Family;
            Group.Art=TEXT("set_")+Key;
            Group.Plan=TEXT("craft_plan_tailor_")+Group.Art;
            Index.Groups.Add(MoveTemp(Group));
        }
        if(BeltId.IsEmpty())return true;
        auto& Standalone=Index.Groups.AddDefaulted_GetRef();
        Standalone.Family=Family;
        Standalone.Plan=TEXT("craft_plan_tailor_")+BeltId;
        Standalone.Art=BeltId;
        Standalone.Pieces.Add(BeltId);
        return true;
    };
    if(!AppendFamily(*Sets,Belt,EFamily::Tactical))return {};
    // All families use the same leather tiers. Load each additional volume independently.
    const auto LoadFamily=[&](const TCHAR* File,EFamily Family,FWeights& Weights)
    {
        FWeights Parsed;
        FString FamilyBelt;
        if(!FFileHelper::LoadFileToString(Raw,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData")/File))||
           !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Raw),Root)||!Root||
           !Root->TryGetArrayField(TEXT("sets"),Sets)||!Sets||
           !Root->TryGetNumberField(TEXT("metal_weight"),Parsed.Metal)||
           !Root->TryGetNumberField(TEXT("leather_weight"),Parsed.Leather)||
           !(Parsed.Leather>0.&&Parsed.Fabric()>0.))return;
        if(Family==EFamily::Work ? Parsed.Metal!=0. : Parsed.Metal<=0.)return;
        Root->TryGetStringField(TEXT("belt"),FamilyBelt);
        const int32 Previous=Index.Groups.Num();
        if(AppendFamily(*Sets,FamilyBelt,Family))Weights=Parsed;
        else Index.Groups.SetNum(Previous);
    };
    LoadFamily(TEXT("magic-designs.json"),EFamily::Magic,Index.Magic);
    LoadFamily(TEXT("heavy-designs.json"),EFamily::Heavy,Index.Heavy);
    LoadFamily(TEXT("marksman-designs.json"),EFamily::Marksman,Index.Marksman);
    LoadFamily(TEXT("work-designs.json"),EFamily::Work,Index.Work);
    for(int32 N=0;N<Index.Groups.Num();++N)
    {
        auto& Group=Index.Groups[N];
        Group.Order=N;
        Index.ByPlan.Add(Group.Plan,N);
        if(Group.IsSet())Index.ByRecipe.Add(FName(*(TEXT("tailor_")+Group.Art)),N);
        for(const FString& Product:Group.Pieces)
        {
            const FString Recipe=TEXT("tailor_")+Product;
            if(Index.ByRecipe.Contains(FName(*Recipe)))return {};
            Index.ByRecipe.Add(FName(*Recipe),N);
            Index.ByPlan.Add(TEXT("craft_plan_")+Recipe,N);
        }
    }
    return Index;
}

const FCatalog& Catalog()
{
    static const FCatalog Index=Load();
    return Index;
}

bool Learned(const FColdSteelProfile& Profile,const FGroup& Group)
{
    for(const FString& Id:Profile.DesignFolioEntries)
        if(Catalog().ForPlan(Id)==&Group)return true;
    return false;
}

bool Migrate(FColdSteelProfile& Profile,const TMap<FString,FString>& Definitions)
{
    const auto& Index=Catalog();
    if(Index.Groups.IsEmpty())return false;
    bool Changed=false;
    // Preserve the first learned position. Only collapse equivalent set records.
    TSet<FString> Seen;
    for(int32 N=0;N<Profile.DesignFolioEntries.Num();)
    {
        FString& Key=Profile.DesignFolioEntries[N];
        const auto* Group=Index.ForPlan(Key);
        if(Group&&Group->IsSet()&&Definitions.Contains(Group->Plan))
        {
            if(Seen.Contains(Group->Plan)){Profile.DesignFolioEntries.RemoveAt(N);Changed=true;continue;}
            Seen.Add(Group->Plan);
            if(Key!=Group->Plan){Key=Group->Plan;Changed=true;}
        }
        ++N;
    }
    // Owning an unconsumed old scroll must never grant knowledge.
    for(auto& Item:Profile.Items)
    {
        if(Item.Definition==TEXT("ue_tactical_magazine_belt")||Item.Definition==TEXT("ue_leather_quiver_belt")||
           Item.Definition==TEXT("ue_melee_combat_belt")||Item.Definition==TEXT("ue_arcane_conduit_belt"))
        {
            // Old instances carry a snapshot of the pickup path. Preserve their quality, enhancements and placement.
            const FString* Row=Definitions.Find(Item.Definition);
            const auto Source=Row?ColdSteelItemData::Read(*Row):nullptr;
            FString Mesh;
            if(!Source||!Source->TryGetStringField(TEXT("world_mesh"),Mesh)||Mesh.IsEmpty()||
               Item.Data.Contains(Mesh,ESearchCase::CaseSensitive))continue;
            TSharedPtr<FJsonObject> Stored;
            if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item.Data),Stored)||!Stored)continue;
            for(const TCHAR* Field:{TEXT("world_mesh"),TEXT("world_material"),TEXT("ue_icon"),TEXT("ue_equipment_icon_mesh")})
            {
                FString Value;
                if(Source->TryGetStringField(Field,Value))Stored->SetStringField(Field,Value);
            }
            Item.Data.Reset();
            FJsonSerializer::Serialize(Stored.ToSharedRef(),TJsonWriterFactory<TCHAR,TCondensedJsonPrintPolicy<TCHAR>>::Create(&Item.Data));
            Changed=true;
            continue;
        }
        if(Item.Definition.StartsWith(TEXT("craft_plan_tailor_"))&&!Item.Data.Contains(TEXT("craft_deferred")))
        {
            const auto* Row=Definitions.Find(Item.Definition);
            if(Row&&Row->Contains(TEXT("craft_deferred"))){Item.Data=*Row;Changed=true;continue;}
        }
        const auto* Group=Index.ForPlan(Item.Definition);
        if(!Group||Item.Definition==Group->Plan)continue;
        if(const auto* Row=Definitions.Find(Group->Plan))
        {
            Item.Definition=Group->Plan;
            Item.Data=*Row;
            Changed=true;
        }
    }
    for(auto& HotbarId:Profile.HotbarDefinitions)
        if(const auto* Group=Index.ForPlan(HotbarId);Group&&HotbarId!=Group->Plan&&Definitions.Contains(Group->Plan))
        {HotbarId=Group->Plan;Changed=true;}
    return Changed;
}
}
