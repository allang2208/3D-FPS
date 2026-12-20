#include "ProductionToolEnhance.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"

/**
 * 采集工具强化目录（`ColdSteelData/tool-enhance.json`）。
 *
 * 惰性加载一次：首次调用时读盘，之后只读缓存，不依赖 GameInstance、不依赖 UI，
 * 因此在没有世界的离线入口（commandlet、自检）里也能调用。
 */

namespace
{
    struct FToolEnhanceCatalog
    {
        TArray<FToolEnhanceLevel> Levels;
        TMap<FString,TArray<FToolEnhanceLevel>> ToolTracks;
        FString MetalSlot=TEXT("Metal");
        FString WoodSlot=TEXT("Wood");
    };

    void ReadCost(const TSharedPtr<FJsonObject>& Entry,FToolEnhanceLevel& Row)
    {
        const TSharedPtr<FJsonObject>* CostObj=nullptr;
        if(!Entry||!Entry->TryGetObjectField(TEXT("cost"),CostObj)||!CostObj)return;
        double Stones=0.,Souls=0.;
        if((*CostObj)->TryGetNumberField(TEXT("stones"),Stones)&&Stones>0.)Row.CostStones=int64(FMath::RoundToDouble(Stones));
        if((*CostObj)->TryGetNumberField(TEXT("souls"),Souls)&&Souls>0.)Row.CostSouls=int64(FMath::RoundToDouble(Souls));
    }

    int32 WoodCoreTierRank(const FString& Id)
    {
        if(Id==TEXT("wood_core_iron"))return 1;
        if(Id==TEXT("wood_core_redgrain"))return 2;
        if(Id==TEXT("wood_core_ancient"))return 3;
        if(Id==TEXT("wood_core_ebony"))return 4;
        if(Id==TEXT("wood_core_spirit"))return 5;
        return 99;
    }

    FString WoodCoreShortLabel(const FString& Id)
    {
        if(Id==TEXT("wood_core_iron"))return TEXT("铁木");
        if(Id==TEXT("wood_core_redgrain"))return TEXT("赤纹");
        if(Id==TEXT("wood_core_ancient"))return TEXT("古树");
        if(Id==TEXT("wood_core_ebony"))return TEXT("乌檀");
        if(Id==TEXT("wood_core_spirit"))return TEXT("灵纹");
        return Id;
    }

    void ReadWoodCoreDrop(const TSharedPtr<FJsonObject>& Entry,FToolEnhanceLevel& Row)
    {
        if(!Entry)return;
        double Chance=0.;
        if(Entry->TryGetNumberField(TEXT("wood_core_drop_chance"),Chance))
            Row.WoodCoreDropChance=FMath::Clamp(Chance,0.,1.);
        const TSharedPtr<FJsonObject>* Weights=nullptr;
        if(Entry->TryGetObjectField(TEXT("wood_core_weights"),Weights)&&Weights)
        {
            for(const auto& Pair:(*Weights)->Values)
            {
                double W=0.;
                if(Pair.Value.IsValid()&&Pair.Value->TryGetNumber(W)&&W>0.)
                    Row.WoodCoreWeights.Emplace(FString(Pair.Key),W);
            }
            Row.WoodCoreWeights.Sort([](const TPair<FString,double>& A,const TPair<FString,double>& B)
            {
                const int32 RA=WoodCoreTierRank(A.Key),RB=WoodCoreTierRank(B.Key);
                return RA!=RB?RA<RB:A.Key<B.Key;
            });
        }
    }

    FToolEnhanceCatalog& Catalog()
    {
        static FToolEnhanceCatalog Loaded=[]()
        {
            FToolEnhanceCatalog Result;
            FString Text;TSharedPtr<FJsonObject> Root;
            if(!FFileHelper::LoadFileToString(Text,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData/tool-enhance.json")))
                ||!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Root)||!Root)
            {UE_LOG(LogTemp,Warning,TEXT("Tool enhance catalog unavailable"));return Result;}
            Root->TryGetStringField(TEXT("metal_slot"),Result.MetalSlot);
            Root->TryGetStringField(TEXT("wood_slot"),Result.WoodSlot);
            const TArray<TSharedPtr<FJsonValue>>* Entries=nullptr;
            if(!Root->TryGetArrayField(TEXT("levels"),Entries)||!Entries)
            {UE_LOG(LogTemp,Warning,TEXT("Tool enhance catalog has no levels"));return Result;}
            for(const auto& Value:*Entries)
            {
                const auto Entry=Value->AsObject();
                if(!Entry)continue;
                FToolEnhanceLevel Row;
                if(!Entry->TryGetNumberField(TEXT("level"),Row.Level)||Row.Level<0)continue;
                Entry->TryGetStringField(TEXT("id"),Row.Id);
                Entry->TryGetStringField(TEXT("name"),Row.Name);
                Entry->TryGetStringField(TEXT("description"),Row.Description);
                const TSharedPtr<FJsonObject>* Materials=nullptr;
                if(Entry->TryGetObjectField(TEXT("materials"),Materials)&&Materials)
                    for(const auto& Pair:(*Materials)->Values)
                        if(Pair.Value.IsValid())Row.Materials.Add(FString(Pair.Key),Pair.Value->AsString());
                ReadCost(Entry,Row);
                Result.Levels.Add(MoveTemp(Row));
            }
            Result.Levels.Sort([](const FToolEnhanceLevel& A,const FToolEnhanceLevel& B){return A.Level<B.Level;});

            // 专属工具强化轨（例如矿镐：+0 石头 → +1 铁 → +2 铜 → +3 银 → +4 铂金 → +5 金，及 50% 武器总成本阶梯）。
            const TSharedPtr<FJsonObject>* Tracks=nullptr;
            if(Root->TryGetObjectField(TEXT("tool_tracks"),Tracks)&&Tracks)
            {
                for(const auto& Pair:(*Tracks)->Values)
                {
                    if(!Pair.Value.IsValid()||Pair.Value->Type!=EJson::Array)continue;
                    const FString ToolDef(Pair.Key);
                    TArray<FToolEnhanceLevel> TrackRows;
                    for(const auto& Value:Pair.Value->AsArray())
                    {
                        const auto Entry=Value->AsObject();
                        if(!Entry)continue;
                        FToolEnhanceLevel Row;
                        if(!Entry->TryGetNumberField(TEXT("level"),Row.Level)||Row.Level<0)continue;
                        Entry->TryGetStringField(TEXT("id"),Row.Id);
                        Entry->TryGetStringField(TEXT("name"),Row.Name);
                        Entry->TryGetStringField(TEXT("description"),Row.Description);
                        FString MatPath;
                        if(Entry->TryGetStringField(TEXT("material"),MatPath)&&!MatPath.IsEmpty())
                            Row.Materials.Add(ToolDef,MatPath);
                        ReadCost(Entry,Row);
                        ReadWoodCoreDrop(Entry,Row);
                        TrackRows.Add(MoveTemp(Row));
                    }
                    TrackRows.Sort([](const FToolEnhanceLevel& A,const FToolEnhanceLevel& B){return A.Level<B.Level;});
                    if(!TrackRows.IsEmpty())Result.ToolTracks.Add(ToolDef,MoveTemp(TrackRows));
                }
            }
            return Result;
        }();
        return Loaded;
    }
}

const TArray<FToolEnhanceLevel>& ColdSteelToolEnhance::Levels()
{
    return Catalog().Levels;
}

const TArray<FToolEnhanceLevel>& ColdSteelToolEnhance::LevelsForDefinition(const FString& Definition)
{
    if(const auto* Track=Catalog().ToolTracks.Find(Definition))return *Track;
    return Catalog().Levels;
}

bool ColdSteelToolEnhance::SupportsDefinition(const FString& Definition)
{
    if(Definition.IsEmpty())return false;
    if(Catalog().ToolTracks.Contains(Definition))return true;
    for(const FToolEnhanceLevel& Row:Levels())
        if(Row.Materials.Contains(Definition))return true;
    return false;
}

bool ColdSteelToolEnhance::Supports(const FColdSteelItem& Item)
{
    return SupportsDefinition(Item.Definition);
}

int32 ColdSteelToolEnhance::MaxLevel()
{
    return Levels().IsEmpty()?5:FMath::Max(1,Levels().Last().Level);
}

FString ColdSteelToolEnhance::MetalSlotName()
{
    return Catalog().MetalSlot;
}

const FToolEnhanceLevel* ColdSteelToolEnhance::Find(int32 Level)
{
    return Levels().FindByPredicate([Level](const FToolEnhanceLevel& Row){return Row.Level==Level;});
}

const FToolEnhanceLevel* ColdSteelToolEnhance::FindForDefinition(const FString& Definition,int32 Level)
{
    const auto& Track=LevelsForDefinition(Definition);
    return Track.FindByPredicate([Level](const FToolEnhanceLevel& Row){return Row.Level==Level;});
}

int32 ColdSteelToolEnhance::Level(const FColdSteelItem& Item)
{
    const int32 EnhanceLevel=FMath::Max(0,int32(ColdSteelInventory::Number(Item,TEXT("enhanceLevel"),0)));
    return FMath::Clamp(EnhanceLevel,0,MaxLevel());
}

bool ColdSteelToolEnhance::CanEnhance(const FColdSteelItem& Item,int32& OutNextLevel)
{
    const int32 Current=Level(Item);
    OutNextLevel=Current+1;
    return Supports(Item)&&Current<MaxLevel();
}

FString ColdSteelToolEnhance::MetalMaterialPath(const FColdSteelItem& Item,int32 LevelOverride)
{
    const int32 Wanted=LevelOverride>=0?FMath::Clamp(LevelOverride,0,MaxLevel()):Level(Item);
    const FToolEnhanceLevel* Row=FindForDefinition(Item.Definition,Wanted);
    if(!Row)return FString();
    const FString* Path=Row->Materials.Find(Item.Definition);
    return Path?*Path:FString();
}

FString ColdSteelToolEnhance::LevelName(int32 Level)
{
    const FToolEnhanceLevel* Row=Find(Level);
    return Row?Row->Name:FString();
}

FString ColdSteelToolEnhance::LevelNameForDefinition(const FString& Definition,int32 Level)
{
    const FToolEnhanceLevel* Row=FindForDefinition(Definition,Level);
    return Row?Row->Name:FString();
}

FString ColdSteelToolEnhance::LevelName(const FColdSteelItem& Item,int32 LevelOverride)
{
    const int32 Wanted=LevelOverride>=0?FMath::Clamp(LevelOverride,0,MaxLevel()):Level(Item);
    return LevelNameForDefinition(Item.Definition,Wanted);
}

bool ColdSteelToolEnhance::CustomCostForLevel(const FColdSteelItem& Item,int32 TargetLevel,int64& OutStones,int64& OutSouls)
{
    const FToolEnhanceLevel* Row=FindForDefinition(Item.Definition,TargetLevel);
    if(!Row||(Row->CostStones<=0&&Row->CostSouls<=0))return false;
    if(Row->CostStones>0)OutStones=Row->CostStones;
    if(Row->CostSouls>0)OutSouls=Row->CostSouls;
    return true;
}

double ColdSteelToolEnhance::WoodCoreDropChance(const FString& Definition,int32 Level)
{
    const FToolEnhanceLevel* Row=FindForDefinition(Definition,FMath::Clamp(Level,0,MaxLevel()));
    return Row?Row->WoodCoreDropChance:0.;
}

FString ColdSteelToolEnhance::WoodCorePoolSummary(const FString& Definition,int32 Level)
{
    const FToolEnhanceLevel* Row=FindForDefinition(Definition,FMath::Clamp(Level,0,MaxLevel()));
    if(!Row||Row->WoodCoreDropChance<=0.||Row->WoodCoreWeights.IsEmpty())return FString();
    double Total=0.;
    for(const auto& Pair:Row->WoodCoreWeights)Total+=Pair.Value;
    if(Total<=0.)return FString();
    TArray<FString> Parts;
    for(const auto& Pair:Row->WoodCoreWeights)
    {
        const int32 Pct=FMath::RoundToInt(Pair.Value/Total*100.);
        Parts.Add(FString::Printf(TEXT("%s %d%%"),*WoodCoreShortLabel(Pair.Key),Pct));
    }
    return FString::Join(Parts,TEXT(" / "));
}

FString ColdSteelToolEnhance::RollWoodCoreDrop(const FString& Definition,int32 Level,double BonusHarvestChance,int32& OutCount)
{
    OutCount=0;
    const FToolEnhanceLevel* Row=FindForDefinition(Definition,FMath::Clamp(Level,0,MaxLevel()));
    if(!Row||Row->WoodCoreDropChance<=0.||Row->WoodCoreWeights.IsEmpty())return FString();
    // 第一段：判定是否触发高级木芯掉落
    if(FMath::FRand()>=float(Row->WoodCoreDropChance))return FString();
    // 第二段：按强化等级对应池内权重抽取具体阶级木芯
    double TotalWeight=0.;
    for(const auto& Pair:Row->WoodCoreWeights)TotalWeight+=Pair.Value;
    if(TotalWeight<=0.)return FString();
    double Pick=double(FMath::FRand())*TotalWeight;
    FString Chosen=Row->WoodCoreWeights.Last().Key;
    for(const auto& Pair:Row->WoodCoreWeights)
    {
        if(Pick<Pair.Value){Chosen=Pair.Key;break;}
        Pick-=Pair.Value;
    }
    OutCount=1;
    // 幸运挂饰联动：已产出高级木芯后，再以额外产出概率追加 +1 块同款木芯
    if(BonusHarvestChance>0.&&FMath::FRand()<float(BonusHarvestChance))
        OutCount+=1;
    return Chosen;
}
