#include "CombatItemFormula.h"
#include "../UI/ColdSteelItemReadCache.h"
#include "Serialization/JsonSerializer.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "ProfilingDebugging/CpuProfilerTrace.h"
TSharedPtr<FJsonObject> CombatItemFormula::Read(const FColdSteelItem& Item)
{
    TRACE_CPUPROFILER_EVENT_SCOPE(CombatItemFormula_Read);
    TSharedPtr<FJsonObject> Data;if(!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item.Data),Data)||!Data)return nullptr;
    // Definition-owned balance fields also apply to books created before this update.
    // Instance-owned enhancement level and inventory data remain untouched.
    if(Item.Definition==TEXT("ue_alchemy_spellbook"))
    {
        static const TSharedPtr<FJsonObject> BookDefaults=[] {
            FString Text;TSharedPtr<FJsonObject> Root;
            if(FFileHelper::LoadFileToString(Text,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData/items.json")))&&
                FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Root)&&Root)
            {
                const TSharedPtr<FJsonObject>* Book=nullptr;
                if(Root->TryGetObjectField(TEXT("ue_alchemy_spellbook"),Book))return *Book;
            }
            return TSharedPtr<FJsonObject>();}();
        if(BookDefaults)for(const TCHAR* Field:{TEXT("matkFormula"),TEXT("focusEffects"),TEXT("spellbookStatsRevision")})
            if(const auto* Value=BookDefaults->Values.Find(Field))Data->SetField(Field,*Value);
    }
    static const TSharedPtr<FJsonObject> Catalog=[] {
        FString Text;TSharedPtr<FJsonObject> Root;
        if(FFileHelper::LoadFileToString(Text,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData/source-combat-items.json"))))FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Root);return Root;}();
    if(!Catalog)return Data;FString WeaponId,Name;Data->TryGetStringField(TEXT("weaponId"),WeaponId);Data->TryGetStringField(TEXT("name"),Name);
    const TSharedPtr<FJsonObject>* Source=nullptr;
    if(!Catalog->TryGetObjectField(WeaponId,Source)&&!Catalog->TryGetObjectField(Name,Source)&&!Catalog->TryGetObjectField(Item.Definition,Source))return Data;
    // Modern tactical & knight plate tuning are definition-owned, including already-owned items.
    // Keep enhancement level, enchants, appearance and inventory identity on the instance.
    const bool bModernTactical=Item.Definition==TEXT("ue_modern_tactical_helmet")
        ||Item.Definition==TEXT("ue_modern_kevlar_vest")||Item.Definition==TEXT("ue_modern_tactical_gloves")
        ||Item.Definition==TEXT("ue_modern_tactical_pants")||Item.Definition==TEXT("ue_modern_tactical_boots");
    const bool bKnightPlate=Item.Definition==TEXT("ue_knight_plate_helmet")
        ||Item.Definition==TEXT("ue_knight_plate_cuirass")||Item.Definition==TEXT("ue_knight_plate_gauntlets")
        ||Item.Definition==TEXT("ue_knight_plate_legs")||Item.Definition==TEXT("ue_knight_plate_boots");
    const bool bArcaneTemplar=Item.Definition==TEXT("ue_arcane_templar_helmet")
        ||Item.Definition==TEXT("ue_arcane_templar_cuirass")||Item.Definition==TEXT("ue_arcane_templar_gauntlets")
        ||Item.Definition==TEXT("ue_arcane_templar_legs")||Item.Definition==TEXT("ue_arcane_templar_boots");
    const bool bHeavyTactical=Item.Definition.StartsWith(TEXT("ue_heavy_tactical_"));
    const bool bDefinitionOwnedTuning=bModernTactical||bKnightPlate||bArcaneTemplar||Item.Definition.StartsWith(TEXT("ue_priestess_guard_"))||bHeavyTactical;
    if(bDefinitionOwnedTuning)Catalog->TryGetObjectField(Item.Definition,Source);
    for(const auto& Pair:(*Source)->Values)
    {
        const bool bTuning=bDefinitionOwnedTuning&&(Pair.Key==TEXT("defense")||Pair.Key==TEXT("bonusStats")
            ||Pair.Key==TEXT("bonusPerEnhance")||Pair.Key==TEXT("enhancement")
            ||Pair.Key==TEXT("armorSet")||Pair.Key==TEXT("setName")||Pair.Key==TEXT("setBonusDesc"));
        if(bTuning||!Data->HasField(Pair.Key))Data->SetField(Pair.Key,Pair.Value);
    }
    return Data;
}

TSharedPtr<const FJsonObject> CombatItemFormula::ReadOnly(const FColdSteelItem& Item)
{
    static thread_local FColdSteelJsonReadCache Cache;
    const FString Key=FString::FromInt(Item.Definition.Len())+TEXT(":")+Item.Definition+Item.Data
        +(Item.Definition==TEXT("ue_alchemy_spellbook")?TEXT(":spellbook-stats-v2"):TEXT(""));
    return Cache.Get(Key,[&]() -> TSharedPtr<const FJsonObject> {return Read(Item);});
}

double CombatItemFormula::EquipmentEnhancementLevel(const TSharedPtr<const FJsonObject>& Data)
{
    if(!Data)return 0;
    double Level=0,Limit=0;Data->TryGetNumberField(TEXT("enhanceLevel"),Level);
    const TSharedPtr<FJsonObject>* Settings=nullptr;
    if(Data->TryGetObjectField(TEXT("enhancement"),Settings)&&(*Settings)->TryGetNumberField(TEXT("maxLevel"),Limit)&&Limit>0)
        return FMath::Clamp(Level,0.,double(FMath::Clamp(int32(Limit),1,100)));
    return Level;
}
