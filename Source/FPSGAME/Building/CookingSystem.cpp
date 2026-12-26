#include "CookingSystem.h"
#include "CookingWorkbenchVisualComponent.h"

#include "../Development/DevelopmentTuningSubsystem.h"
#include "../FPSGAMECharacter.h"
#include "../Items/FoodSpoilage.h"
#include "../Multiplayer/ColdSteelPlayerState.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Tasks/ChefApprenticeship.h"
#include "../UI/ColdSteelCurrency.h"
#include "../UI/ColdSteelStatusModel.h"
#include "../UI/ColdSteelWorldInteraction.h"
#include "../WorldGeneration/HillsTavernCookingStation.h"
#include "../WorldGeneration/TemperateHillsWorld.h"
#include "../WorldGeneration/VillageWarehouseUpgrades.h"
#include "Dom/JsonObject.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"
#include "UObject/Package.h"

namespace
{
bool DeductFreshCookingIngredient(FColdSteelProfile& P, const FString& Def, int64 Count,
    const FFoodClockSample& Clock, bool bIncludeWarehouse)
{
    const double MainRate = VillageWarehouseUpgrades::SpoilageRateFromRanks(P.WarehouseUpgradeRanks);
    const int32 PlaceList[3] = {0, ColdSteelInventory::ColdSteelCompartment::Place, 4};
    const int32 NumPlaces = bIncludeWarehouse ? 3 : 2;
    for (int32 Pi = 0; Pi < NumPlaces && Count > 0; ++Pi)
    {
        const int32 Place = PlaceList[Pi];
        for (int32 N = P.Items.Num() - 1; N >= 0 && Count > 0; --N)
        {
            auto& I = P.Items[N];
            if (I.Definition != Def || I.Place != Place || (Place == 4 && !I.Container.IsEmpty())) continue;
            if (ColdSteelFood::LifetimeDays(I) > 0. && ColdSteelFood::IsExpired(I, Clock, MainRate)) continue;
            const int64 Take = FMath::Min(Count, I.Count);
            I.Count -= Take;
            Count -= Take;
            if (I.Count <= 0) P.Items.RemoveAt(N);
        }
    }
    return Count == 0;
}

bool DeductFreshCookingInput(FColdSteelProfile& P, const FCookingRecipeInput& In,
    const FFoodClockSample& Clock, bool bIncludeWarehouse)
{
    if (!In.IsGroup())
    {
        return DeductFreshCookingIngredient(P, In.Item, In.Count, Clock, bIncludeWarehouse);
    }
    int64 Remaining = In.Count;
    const double MainRate = VillageWarehouseUpgrades::SpoilageRateFromRanks(P.WarehouseUpgradeRanks);
    const int32 PlaceList[3] = {0, ColdSteelInventory::ColdSteelCompartment::Place, 4};
    const int32 NumPlaces = bIncludeWarehouse ? 3 : 2;
    for (const FString& Candidate : In.AnyOf)
    {
        if (Remaining <= 0) break;
        for (int32 Pi = 0; Pi < NumPlaces && Remaining > 0; ++Pi)
        {
            const int32 Place = PlaceList[Pi];
            for (int32 N = P.Items.Num() - 1; N >= 0 && Remaining > 0; --N)
            {
                auto& I = P.Items[N];
                if (I.Definition != Candidate || I.Place != Place || (Place == 4 && !I.Container.IsEmpty())) continue;
                if (ColdSteelFood::LifetimeDays(I) > 0. && ColdSteelFood::IsExpired(I, Clock, MainRate)) continue;
                const int64 Take = FMath::Min(Remaining, I.Count);
                I.Count -= Take;
                Remaining -= Take;
                if (I.Count <= 0) P.Items.RemoveAt(N);
            }
        }
    }
    return Remaining == 0;
}

void ApplyDishQualityMetadata(FColdSteelItem& Item, int32 QualityTier, const FCookingSettings& Rules)
{
    const int32 Tier = FMath::Clamp(QualityTier, 0, 2);
    TSharedPtr<FJsonObject> Obj;
    if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Item.Data), Obj) || !Obj) return;
    Obj->SetNumberField(TEXT("_cookingQualityTier"), double(Tier));
    Obj->SetNumberField(TEXT("_cookingQuality"), double(Rules.QualityBuffMultipliers[Tier]));
    Obj->SetNumberField(TEXT("_cookingHungerMul"), double(Rules.QualityHungerMultipliers[Tier]));
    FString BaseName;
    Obj->TryGetStringField(TEXT("name"), BaseName);
    if (!BaseName.IsEmpty() && Tier > 0)
    {
        const TCHAR* Prefix = Tier >= 2 ? TEXT("珍馐 · ") : TEXT("精制 · ");
        if (!BaseName.StartsWith(Prefix)) Obj->SetStringField(TEXT("name"), FString(Prefix) + BaseName);
    }
    if (Tier == 1) Obj->SetStringField(TEXT("rarity"), TEXT("rare"));
    else if (Tier >= 2) Obj->SetStringField(TEXT("rarity"), TEXT("epic"));
    Item.Data.Reset();
    FJsonSerializer::Serialize(Obj.ToSharedRef(), TJsonWriterFactory<>::Create(&Item.Data));
}
} // namespace

FString UColdSteelCookingSystem::StatEffectDisplayName(FName StatKey)
{
    if (StatKey.IsNone()) return TEXT("属性");
    const FString K = StatKey.ToString();
    auto Eq = [&](const TCHAR* Candidate) { return K.Equals(Candidate, ESearchCase::IgnoreCase); };

    if (Eq(TEXT("physicalDamagePercent")) || Eq(TEXT("physicalDamage"))) return TEXT("物理伤害");
    if (Eq(TEXT("physicalAttackPercent")) || Eq(TEXT("physicalAttack")) || Eq(TEXT("atkPercent")) || Eq(TEXT("atk"))) return TEXT("物理攻击");
    if (Eq(TEXT("magicDamagePercent")) || Eq(TEXT("magicAttackPercent")) || Eq(TEXT("matkPercent"))) return TEXT("法术伤害");
    if (Eq(TEXT("matk"))) return TEXT("魔法攻击");
    if (Eq(TEXT("moveSpeedPercent")) || Eq(TEXT("moveSpeed"))) return TEXT("移动速度");
    if (Eq(TEXT("maxStaminaPercent")) || Eq(TEXT("maxStamina"))) return TEXT("体力上限");
    if (Eq(TEXT("staminaRecoveryPercent")) || Eq(TEXT("staminaRecovery")) || Eq(TEXT("staminaRegenPercent")) || Eq(TEXT("staminaRegenPerSec"))) return TEXT("体力恢复");
    if (Eq(TEXT("maxHpPercent")) || Eq(TEXT("maxHealthPercent")) || Eq(TEXT("maxHp"))) return TEXT("生命上限");
    if (Eq(TEXT("maxMpPercent")) || Eq(TEXT("maxManaPercent")) || Eq(TEXT("maxMp"))) return TEXT("法力上限");
    if (Eq(TEXT("hpRegenPercent")) || Eq(TEXT("hpRegenPerSec")) || Eq(TEXT("healthRegenPercent")) || Eq(TEXT("healthRegenPerSec")) || Eq(TEXT("healthRegen"))) return TEXT("生命恢复");
    if (Eq(TEXT("manaRegenPercent")) || Eq(TEXT("mpRegenPercent")) || Eq(TEXT("manaRegenPerSec")) || Eq(TEXT("mpRegenPerSec"))) return TEXT("法力恢复");
    if (Eq(TEXT("defensePercent")) || Eq(TEXT("physicalDefensePercent")) || Eq(TEXT("def"))) return TEXT("物理防御");
    if (Eq(TEXT("magicDefensePercent")) || Eq(TEXT("mdef"))) return TEXT("法术防御");
    if (Eq(TEXT("damageTakenPercent")) || Eq(TEXT("damageReductionPercent"))) return TEXT("受到伤害");
    if (Eq(TEXT("critPercent")) || Eq(TEXT("critRatePercent")) || Eq(TEXT("crit"))) return TEXT("暴击率");
    if (Eq(TEXT("critDamagePercent")) || Eq(TEXT("critDamageBonus"))) return TEXT("暴击伤害");
    if (Eq(TEXT("attackSpeedPercent")) || Eq(TEXT("meleeAttackSpeed"))) return TEXT("攻击速度");
    if (Eq(TEXT("meleeDamagePercent"))) return TEXT("近战伤害");
    if (Eq(TEXT("rangedDamagePercent"))) return TEXT("远程伤害");
    if (Eq(TEXT("castSpeedPercent"))) return TEXT("施法速度");
    if (Eq(TEXT("magicCooldownPercent")) || Eq(TEXT("cooldownReductionPercent"))) return TEXT("技能冷却");
    if (Eq(TEXT("magicCostPercent")) || Eq(TEXT("mpCostPercent"))) return TEXT("法力消耗");
    if (Eq(TEXT("sprintStaminaCost")) || Eq(TEXT("sprintStaminaCostPercent"))) return TEXT("奔跑体力消耗");
    if (Eq(TEXT("fireDamagePercent"))) return TEXT("火焰伤害");
    if (Eq(TEXT("iceDamagePercent"))) return TEXT("冰霜伤害");
    if (Eq(TEXT("electricDamagePercent")) || Eq(TEXT("lightningDamagePercent"))) return TEXT("雷电伤害");
    if (Eq(TEXT("lightDamagePercent")) || Eq(TEXT("holyDamagePercent"))) return TEXT("圣光伤害");
    if (Eq(TEXT("healingPercent")) || Eq(TEXT("healReceivedPercent"))) return TEXT("治疗效果");
    if (Eq(TEXT("hungerDecayPercent"))) return TEXT("饱食消耗");
    if (Eq(TEXT("hydrationDecayPercent"))) return TEXT("水分消耗");
    if (Eq(TEXT("sanityRegenPerSec")) || Eq(TEXT("sanityRecoveryPercent"))) return TEXT("理智恢复");
    if (Eq(TEXT("str"))) return TEXT("力量");
    if (Eq(TEXT("dex"))) return TEXT("敏捷");
    if (Eq(TEXT("int")) || Eq(TEXT("intt"))) return TEXT("智力");
    if (Eq(TEXT("con"))) return TEXT("体质");
    if (Eq(TEXT("wis"))) return TEXT("精神");
    if (Eq(TEXT("luck"))) return TEXT("幸运");
    return K;
}

FString UColdSteelCookingSystem::FormatBuffEffectText(FName StatKey, float Magnitude)
{
    const FString Name = StatEffectDisplayName(StatKey);
    const FString KeyStr = StatKey.ToString();
    const bool bPerSec = KeyStr.EndsWith(TEXT("PerSec"), ESearchCase::IgnoreCase);
    const bool bPercent = !bPerSec && (KeyStr.Contains(TEXT("Percent"), ESearchCase::IgnoreCase)
        || KeyStr.Equals(TEXT("crit"), ESearchCase::IgnoreCase)
        || KeyStr.Equals(TEXT("critDamageBonus"), ESearchCase::IgnoreCase)
        || KeyStr.Equals(TEXT("meleeAttackSpeed"), ESearchCase::IgnoreCase)
        || KeyStr.Equals(TEXT("sprintStaminaCost"), ESearchCase::IgnoreCase));
    const TCHAR* Unit = bPerSec ? TEXT("/秒") : (bPercent ? TEXT("%") : TEXT(""));
    const TCHAR* Sign = (Magnitude < 0.f) ? TEXT("-") : TEXT("+");
    const float AbsMag = FMath::Abs(Magnitude);
    const FString NumStr = FMath::IsNearlyEqual(AbsMag, FMath::RoundToFloat(AbsMag), 0.05f)
        ? FString::Printf(TEXT("%d"), FMath::RoundToInt(AbsMag))
        : FString::Printf(TEXT("%.1f"), AbsMag);
    return FString::Printf(TEXT("%s %s%s%s"), *Name, Sign, *NumStr, Unit);
}

void UColdSteelCookingSystem::Initialize(FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);
    LoadCatalog();
}

void UColdSteelCookingSystem::Deinitialize()
{
    CloseSession();
    Super::Deinitialize();
}

void UColdSteelCookingSystem::LoadCatalog()
{
    RecipeCatalog.Reset();
    Rules = FCookingSettings();
    Rules.StageNames = {TEXT("热锅下料"), TEXT("控火翻炒"), TEXT("调味收汁")};

    FString Text;
    TSharedPtr<FJsonObject> Root;
    const FString Path = FPaths::ProjectContentDir() / TEXT("ColdSteelData/cooking-recipes.json");
    if (!FFileHelper::LoadFileToString(Text, *Path)
        || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root) || !Root)
    {
        UE_LOG(LogTemp, Warning, TEXT("CookingSystem: unable to load %s"), *Path);
        return;
    }

    const TSharedPtr<FJsonObject>* SettingsObj = nullptr;
    if (Root->TryGetObjectField(TEXT("settings"), SettingsObj) && SettingsObj && (*SettingsObj).IsValid())
    {
        const auto& S = *SettingsObj;
        double V = 0.;
        if (S->TryGetNumberField(TEXT("stages"), V)) Rules.Stages = FMath::Clamp(FMath::RoundToInt(V), 1, 5);
        if (S->TryGetNumberField(TEXT("refinedScoreMin"), V)) Rules.RefinedScoreMin = FMath::Clamp(FMath::RoundToInt(V), 1, 99);
        if (S->TryGetNumberField(TEXT("exquisiteScoreMin"), V)) Rules.ExquisiteScoreMin = FMath::Clamp(FMath::RoundToInt(V), Rules.RefinedScoreMin + 1, 100);
        if (S->TryGetNumberField(TEXT("xpPerChefLevel"), V)) Rules.XpPerChefLevel = FMath::Max(10, FMath::RoundToInt(V));
        if (S->TryGetNumberField(TEXT("maxChefLevel"), V)) Rules.MaxChefLevel = FMath::Clamp(FMath::RoundToInt(V), 1, 30);
        if (S->TryGetNumberField(TEXT("sweetSpotBonusPerLevel"), V)) Rules.SweetSpotBonusPerLevel = FMath::Clamp(float(V), 0.f, 0.1f);
        if (S->TryGetNumberField(TEXT("defaultBuffDurationSeconds"), V)) Rules.DefaultBuffDurationSeconds = FMath::Clamp(float(V), 60.f, 3600.f);
        const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
        if (S->TryGetArrayField(TEXT("stageNames"), Arr) && Arr && !Arr->IsEmpty())
        {
            Rules.StageNames.Reset();
            for (const auto& E : *Arr) if (E) Rules.StageNames.Add(E->AsString());
        }
        if (S->TryGetArrayField(TEXT("qualityBuffMultipliers"), Arr) && Arr && Arr->Num() >= 3)
            for (int32 I = 0; I < 3; ++I) Rules.QualityBuffMultipliers[I] = FMath::Clamp(float((*Arr)[I]->AsNumber()), 0.5f, 3.0f);
        if (S->TryGetArrayField(TEXT("qualityHungerMultipliers"), Arr) && Arr && Arr->Num() >= 3)
            for (int32 I = 0; I < 3; ++I) Rules.QualityHungerMultipliers[I] = FMath::Clamp(float((*Arr)[I]->AsNumber()), 0.5f, 3.0f);
        if (S->TryGetArrayField(TEXT("xpPerQuality"), Arr) && Arr && Arr->Num() >= 3)
            for (int32 I = 0; I < 3; ++I) Rules.XpPerQuality[I] = FMath::Clamp(FMath::RoundToInt((*Arr)[I]->AsNumber()), 0, 500);
    }

    const TArray<TSharedPtr<FJsonValue>>* Rows = nullptr;
    if (!Root->TryGetArrayField(TEXT("recipes"), Rows) || !Rows) return;
    for (const auto& RowVal : *Rows)
    {
        const auto Obj = RowVal ? RowVal->AsObject() : nullptr;
        if (!Obj) continue;
        FCookingRecipe R;
        FString IdStr, MethodStr;
        Obj->TryGetStringField(TEXT("id"), IdStr);
        R.Id = FName(*IdStr);
        Obj->TryGetStringField(TEXT("name"), R.Name);
        Obj->TryGetStringField(TEXT("method"), MethodStr);
        R.Method = (MethodStr.Equals(TEXT("simmer_stew"), ESearchCase::IgnoreCase) || MethodStr.Equals(TEXT("stew"), ESearchCase::IgnoreCase))
            ? ECookingMethod::SimmerStew : ECookingMethod::StirFry;
        if (!Obj->TryGetStringField(TEXT("methodLabel"), R.MethodLabel) || R.MethodLabel.IsEmpty())
        {
            R.MethodLabel = (R.Method == ECookingMethod::StirFry) ? TEXT("爆炒") : TEXT("煮炖");
        }
        Obj->TryGetStringField(TEXT("output"), R.Output);
        Obj->TryGetStringField(TEXT("difficulty"), R.Difficulty);
        Obj->TryGetStringField(TEXT("desc"), R.Description);
        Obj->TryGetStringField(TEXT("manualSummary"), R.ManualSummary);

        double N = 1.;
        if (Obj->TryGetNumberField(TEXT("outputCount"), N)) R.OutputCount = FMath::Clamp(FMath::RoundToInt(N), 1, 10);
        if (Obj->TryGetNumberField(TEXT("tier"), N)) R.Tier = FMath::Clamp(FMath::RoundToInt(N), 1, 5);
        if (Obj->TryGetNumberField(TEXT("requiredChefLevel"), N)) R.RequiredChefLevel = FMath::Clamp(FMath::RoundToInt(N), 1, Rules.MaxChefLevel);
        if (Obj->TryGetNumberField(TEXT("unlockCostSouls"), N)) R.UnlockCostSouls = FMath::Max(0, FMath::RoundToInt(N));
        Obj->TryGetBoolField(TEXT("unlockedByDefault"), R.bUnlockedByDefault);

        R.TargetTempMin = (R.Method == ECookingMethod::StirFry) ? 155.f : 88.f;
        R.TargetTempMax = (R.Method == ECookingMethod::StirFry) ? 210.f : 102.f;
        R.TargetTosses = (R.Method == ECookingMethod::StirFry) ? 8 : 0;
        R.CookSeconds = (R.Method == ECookingMethod::StirFry) ? 10.f : 14.f;
        if (Obj->TryGetNumberField(TEXT("targetTempMin"), N)) R.TargetTempMin = float(N);
        if (Obj->TryGetNumberField(TEXT("targetTempMax"), N)) R.TargetTempMax = float(N);
        if (Obj->TryGetNumberField(TEXT("targetTosses"), N)) R.TargetTosses = FMath::Max(0, FMath::RoundToInt(N));
        if (Obj->TryGetNumberField(TEXT("cookSeconds"), N)) R.CookSeconds = FMath::Clamp(float(N), 3.f, 45.f);
        R.IdealTimeMin = FMath::Max(4.f, R.CookSeconds - 2.f);
        R.IdealTimeMax = R.CookSeconds + 2.f;
        R.MinPlateTime = FMath::Max(3.f, R.IdealTimeMin - 4.f);
        R.MaxOvercookTime = R.IdealTimeMax + 8.f;
        if (Obj->TryGetNumberField(TEXT("idealTimeMin"), N)) R.IdealTimeMin = FMath::Clamp(float(N), 3.f, 60.f);
        if (Obj->TryGetNumberField(TEXT("idealTimeMax"), N)) R.IdealTimeMax = FMath::Clamp(float(N), R.IdealTimeMin + 1.f, 90.f);
        if (Obj->TryGetNumberField(TEXT("minPlateTime"), N)) R.MinPlateTime = FMath::Clamp(float(N), 2.f, R.IdealTimeMin);
        if (Obj->TryGetNumberField(TEXT("maxOvercookTime"), N)) R.MaxOvercookTime = FMath::Clamp(float(N), R.IdealTimeMax + 2.f, 120.f);

        const TArray<TSharedPtr<FJsonValue>>* InputsArr = nullptr;
        if (Obj->TryGetArrayField(TEXT("inputs"), InputsArr) && InputsArr)
        {
            for (const auto& InVal : *InputsArr)
            {
                const auto InObj = InVal ? InVal->AsObject() : nullptr;
                if (!InObj) continue;
                FCookingRecipeInput In;
                InObj->TryGetStringField(TEXT("item"), In.Item);
                InObj->TryGetStringField(TEXT("displayName"), In.DisplayName);
                double Cnt = 1.;
                InObj->TryGetNumberField(TEXT("count"), Cnt);
                In.Count = FMath::Clamp<int64>(FMath::RoundToInt64(Cnt), 1, 99);
                const TArray<TSharedPtr<FJsonValue>>* AnyArr = nullptr;
                if (InObj->TryGetArrayField(TEXT("anyOf"), AnyArr) && AnyArr)
                {
                    for (const auto& Cand : *AnyArr)
                    {
                        const FString CandStr = Cand ? Cand->AsString() : FString();
                        if (!CandStr.IsEmpty()) In.AnyOf.AddUnique(CandStr);
                    }
                }
                if (!In.Item.IsEmpty()) R.Inputs.Add(MoveTemp(In));
            }
        }

        const TArray<TSharedPtr<FJsonValue>>* StepsArr = nullptr;
        if (Obj->TryGetArrayField(TEXT("steps"), StepsArr) && StepsArr)
        {
            int32 CumulativeTosses = 0;
            for (const auto& SVal : *StepsArr)
            {
                const auto SObj = SVal ? SVal->AsObject() : nullptr;
                if (!SObj) continue;
                FCookingRecipeStep Step;
                SObj->TryGetStringField(TEXT("action"), Step.Action);
                SObj->TryGetStringField(TEXT("item"), Step.Item);
                SObj->TryGetStringField(TEXT("label"), Step.Label);
                double Val = 0.;
                if (SObj->TryGetNumberField(TEXT("count"), Val)) Step.Count = FMath::Max(1, FMath::RoundToInt(Val));
                if (SObj->TryGetNumberField(TEXT("targetCuts"), Val)) Step.TargetCuts = FMath::Clamp(FMath::RoundToInt(Val), 1, 12);
                if (SObj->TryGetNumberField(TEXT("targetHeat"), Val)) Step.TargetHeat = FMath::Clamp(FMath::RoundToInt(Val), 0, 3);
                if (SObj->TryGetNumberField(TEXT("targetTosses"), Val))
                {
                    CumulativeTosses += FMath::Max(1, FMath::RoundToInt(Val));
                    Step.TargetTosses = CumulativeTosses;
                }
                if (SObj->TryGetNumberField(TEXT("duration"), Val)) Step.Duration = float(Val);
                R.Steps.Add(MoveTemp(Step));
            }
        }

        const TArray<TSharedPtr<FJsonValue>>* BuffsArr = nullptr;
        if (Obj->TryGetArrayField(TEXT("buffs"), BuffsArr) && BuffsArr)
        {
            for (const auto& BVal : *BuffsArr)
            {
                const auto BObj = BVal ? BVal->AsObject() : nullptr;
                if (!BObj) continue;
                FCookingBuffPreview B;
                FString IdS, StatS;
                BObj->TryGetStringField(TEXT("buffId"), IdS);
                BObj->TryGetStringField(TEXT("displayName"), B.DisplayName);
                BObj->TryGetStringField(TEXT("statKey"), StatS);
                double Mag = 0., Dur = Rules.DefaultBuffDurationSeconds;
                BObj->TryGetNumberField(TEXT("magnitude"), Mag);
                BObj->TryGetNumberField(TEXT("durationSeconds"), Dur);
                B.BuffId = FName(*IdS);
                B.StatKey = FName(*StatS);
                B.Magnitude = float(Mag);
                B.DurationSeconds = float(Dur);
                // Always derive the canonical gameplay stat effect name dynamically from StatKey.
                if (!B.StatKey.IsNone())
                {
                    B.DisplayName = StatEffectDisplayName(B.StatKey);
                }
                if (!B.BuffId.IsNone() && !B.StatKey.IsNone()) R.Buffs.Add(MoveTemp(B));
            }
        }

        if (!R.Id.IsNone() && !R.Output.IsEmpty() && !R.Inputs.IsEmpty() && !FindRecipe(R.Id))
            RecipeCatalog.Add(MoveTemp(R));
    }

    if (SelectedRecipe.IsNone() && !RecipeCatalog.IsEmpty())
        SelectedRecipe = RecipeCatalog[0].Id;
}

const FCookingRecipe* UColdSteelCookingSystem::FindRecipe(FName Id) const
{
    return RecipeCatalog.FindByPredicate([Id](const FCookingRecipe& R) { return R.Id == Id; });
}

UColdSteelStatusModel* UColdSteelCookingSystem::LocalModel() const
{
    return GetGameInstance() ? GetGameInstance()->GetSubsystem<UColdSteelStatusModel>() : nullptr;
}

const TCHAR* UColdSteelCookingSystem::QualityTierName(int32 Tier)
{
    return Tier >= 2 ? TEXT("珍馐") : Tier == 1 ? TEXT("精制") : TEXT("普通");
}

const TCHAR* UColdSteelCookingSystem::HeatLevelName(int32 Level)
{
    switch (FMath::Clamp(Level, 0, 3))
    {
    case 1:  return TEXT("文火");
    case 2:  return TEXT("中火");
    case 3:  return TEXT("旺火");
    default: return TEXT("关火");
    }
}

int32 UColdSteelCookingSystem::QualityTierForScore(int32 Score) const
{
    if (Score >= Rules.ExquisiteScoreMin) return 2;
    if (Score >= Rules.RefinedScoreMin) return 1;
    return 0;
}

int32 UColdSteelCookingSystem::ChefLevelFor(const UColdSteelStatusModel* Model) const
{
    if (!Model) return 1;
    const int32 MaxLv = FMath::Max(1, Model->DevelopmentSkillDefinition(TEXT("cooking")).MaxLevel);
    const int32 LearnedLv = Model->MasteryProgress(TEXT("cooking")).Level;
    if (LearnedLv > 0) return FMath::Clamp(LearnedLv, 1, MaxLv);
    if (const auto* Saved = Model->ProfileView().Skills.Find(TEXT("cooking")))
        return FMath::Clamp(Saved->Level, 1, MaxLv);
    return 1;
}

int32 UColdSteelCookingSystem::ChefXpFor(const UColdSteelStatusModel* Model) const
{
    if (!Model) return 0;
    const auto Prog = Model->MasteryProgress(TEXT("cooking"));
    if (Prog.Level > 0) return FMath::Max(0, Prog.Experience);
    if (const auto* Saved = Model->ProfileView().Skills.Find(TEXT("cooking")))
        return FMath::Max(0, Saved->Experience);
    return 0;
}

int32 UColdSteelCookingSystem::ChefLevelProgressXp(const UColdSteelStatusModel* Model) const { return ChefXpFor(Model); }

int32 UColdSteelCookingSystem::ChefNextLevelXp(const UColdSteelStatusModel* Model) const
{
    if (!Model) return FMath::Max(1, Rules.XpPerChefLevel);
    const auto& Def = Model->DevelopmentSkillDefinition(TEXT("cooking"));
    return ColdSteelSkills::ExperienceRequired(Def, ChefLevelFor(Model));
}

bool UColdSteelCookingSystem::IsRecipeUnlocked(const UColdSteelStatusModel* Model, FName RecipeId) const
{
    const auto* R = FindRecipe(RecipeId);
    if (!R) return false;
    if (R->bUnlockedByDefault) return true;
    if (UDevelopmentTuningSubsystem::IsFreeCrafting(Model)) return true;
    return Model && Model->Snapshot().UnlockedCookingRecipes.Contains(RecipeId);
}

bool UColdSteelCookingSystem::IsLocationInTownSupplyZone(const UWorld* World, const FVector& WorldLocation, const AActor* OptionalStation)
{
    if (!World) return false;
    // 1. Town Tavern kitchen workbench is always inside the town warehouse supply perimeter.
    if (OptionalStation && OptionalStation->IsA<AHillsTavernCookingStation>())
    {
        return true;
    }
    // 2. Open-world village maps (ForestVillage / TemperateHills): deterministic on host, client, and dedicated server.
    for (TActorIterator<ATemperateHillsWorld> It(const_cast<UWorld*>(World)); It; ++It)
    {
        const ATemperateHillsWorld* Hills = *It;
        if (!IsValid(Hills)) continue;
        const FTemperateVillageSite& Site = Hills->GetVillageSite();
        if (!Site.bPlaced) return false;
        if (Site.ContainsVillage(WorldLocation)) return true;
        const FVector2D Local = Site.Local(WorldLocation.X, WorldLocation.Y);
        return FMath::Abs(Local.X) <= Site.PadHalfX && FMath::Abs(Local.Y) <= Site.PadHalfY;
    }
    // 3. Hub map ("DayNight_Lighting") holds the personal main warehouse chest -> allow global supply;
    //    dungeons / expedition / combat maps have no town warehouse -> backpack only.
    const FString MapName = UWorld::RemovePIEPrefix(World->GetPackage() ? World->GetPackage()->GetName() : FString());
    if (MapName.EndsWith(TEXT("DayNight_Lighting")))
    {
        return true;
    }
    return false;
}

bool UColdSteelCookingSystem::CanUseWarehouseSupply(const AActor* ContextActor) const
{
    const AActor* Ref = ContextActor ? ContextActor : BoundStation.Get();
    UWorld* World = Ref ? Ref->GetWorld() : GetWorld();
    if (!Ref && World)
    {
        if (const APlayerController* PC = World->GetFirstPlayerController())
        {
            Ref = PC->GetPawn();
        }
    }
    if (!World) return false;
    return IsLocationInTownSupplyZone(World, Ref ? Ref->GetActorLocation() : FVector::ZeroVector, Ref);
}

int64 UColdSteelCookingSystem::FreshIngredientCount(const UColdSteelStatusModel* Model, const FString& Def) const
{
    return FreshIngredientCount(Model, Def, CanUseWarehouseSupply());
}

int64 UColdSteelCookingSystem::FreshIngredientCount(const UColdSteelStatusModel* Model, const FString& Def, bool bIncludeWarehouse) const
{
    if (!Model) return 0;
    const UObject* ClockCtx = Model->GetWorld() ? static_cast<const UObject*>(Model) : static_cast<const UObject*>(this);
    const auto Clock = ColdSteelFood::Clock(ClockCtx);
    const double MainRate = Model->MainWarehouseSpoilageRate();
    int64 Total = 0;
    for (const auto& I : Model->Items())
    {
        if (I.Definition != Def || I.Count <= 0) continue;
        const bool bInBagOrComp = (I.Place == 0 || I.Place == ColdSteelInventory::ColdSteelCompartment::Place);
        const bool bInMainWarehouse = (I.Place == 4 && I.Container.IsEmpty());
        if (!bInBagOrComp && !(bIncludeWarehouse && bInMainWarehouse)) continue;
        if (ColdSteelFood::LifetimeDays(I) > 0. && ColdSteelFood::IsExpired(I, Clock, MainRate)) continue;
        Total += I.Count;
    }
    return Total;
}

int64 UColdSteelCookingSystem::FreshWarehouseIngredientCount(const UColdSteelStatusModel* Model, const FString& Def) const
{
    if (!Model) return 0;
    const UObject* ClockCtx = Model->GetWorld() ? static_cast<const UObject*>(Model) : static_cast<const UObject*>(this);
    const auto Clock = ColdSteelFood::Clock(ClockCtx);
    const double MainRate = Model->MainWarehouseSpoilageRate();
    int64 Total = 0;
    for (const auto& I : Model->Items())
    {
        if (I.Definition != Def || I.Count <= 0) continue;
        if (I.Place != 4 || !I.Container.IsEmpty()) continue;
        if (ColdSteelFood::LifetimeDays(I) > 0. && ColdSteelFood::IsExpired(I, Clock, MainRate)) continue;
        Total += I.Count;
    }
    return Total;
}

int64 UColdSteelCookingSystem::FreshInputCount(const UColdSteelStatusModel* Model, const FCookingRecipeInput& In) const
{
    return FreshInputCount(Model, In, CanUseWarehouseSupply());
}

int64 UColdSteelCookingSystem::FreshInputCount(const UColdSteelStatusModel* Model, const FCookingRecipeInput& In, bool bIncludeWarehouse) const
{
    if (!In.IsGroup())
    {
        return FreshIngredientCount(Model, In.Item, bIncludeWarehouse);
    }
    int64 Sum = 0;
    for (const FString& Cand : In.AnyOf)
    {
        Sum += FreshIngredientCount(Model, Cand, bIncludeWarehouse);
    }
    return Sum;
}

int64 UColdSteelCookingSystem::FreshWarehouseInputCount(const UColdSteelStatusModel* Model, const FCookingRecipeInput& In) const
{
    if (!In.IsGroup())
    {
        return FreshWarehouseIngredientCount(Model, In.Item);
    }
    int64 Sum = 0;
    for (const FString& Cand : In.AnyOf)
    {
        Sum += FreshWarehouseIngredientCount(Model, Cand);
    }
    return Sum;
}

FString UColdSteelCookingSystem::ResolveVisualItemForInput(const UColdSteelStatusModel* Model, const FCookingRecipeInput& In) const
{
    return ResolveVisualItemForInput(Model, In, CanUseWarehouseSupply());
}

FString UColdSteelCookingSystem::ResolveVisualItemForInput(const UColdSteelStatusModel* Model, const FCookingRecipeInput& In, bool bIncludeWarehouse) const
{
    if (!In.IsGroup()) return In.Item;
    if (Model)
    {
        for (const FString& Cand : In.AnyOf)
        {
            if (FreshIngredientCount(Model, Cand, bIncludeWarehouse) > 0) return Cand;
        }
    }
    return In.AnyOf[0];
}

FString UColdSteelCookingSystem::InputDisplayName(const UColdSteelStatusModel* Model, const FCookingRecipeInput& In) const
{
    if (!In.DisplayName.IsEmpty()) return In.DisplayName;
    if (Model)
    {
        const FColdSteelItem Sample = Model->CreateItem(In.Item, 1);
        const FString Name = ColdSteelInventory::Text(Sample, TEXT("name"));
        if (!Name.IsEmpty()) return Name;
    }
    return In.Item;
}

bool UColdSteelCookingSystem::CanCook(const UColdSteelStatusModel* Model, FName RecipeId, FString& OutReason) const
{
    return CanCook(Model, RecipeId, OutReason, CanUseWarehouseSupply());
}

bool UColdSteelCookingSystem::CanCook(const UColdSteelStatusModel* Model, FName RecipeId, FString& OutReason, bool bIncludeWarehouse) const
{
    const auto* R = FindRecipe(RecipeId);
    if (!R || !Model) { OutReason = TEXT("未选择有效菜谱"); return false; }
    if (!IsRecipeUnlocked(Model, RecipeId))
    {
        OutReason = FString::Printf(TEXT("菜谱尚未解锁（需厨艺 Lv.%d）"), R->RequiredChefLevel);
        return false;
    }
    if (UDevelopmentTuningSubsystem::IsFreeCrafting(Model)) return true;
    const TCHAR* ScopeHint = bIncludeWarehouse ? TEXT("背包与主仓库") : TEXT("当前背包（城外不调用仓库）");
    for (const auto& In : R->Inputs)
    {
        if (FreshInputCount(Model, In, bIncludeWarehouse) < In.Count)
        {
            OutReason = In.Item.StartsWith(TEXT("seasoning_"))
                ? FString::Printf(TEXT("调料不足（已检测%s，可向酒馆主厨巴纳比购买盐、糖、油、醋）"), ScopeHint)
                : (In.IsGroup()
                    ? FString::Printf(TEXT("新鲜食材不足：%s 需凑满 %lld 份（已检测%s，腐败食材无法下锅）"), *InputDisplayName(Model, In), In.Count, ScopeHint)
                    : FString::Printf(TEXT("新鲜食材不足（已检测%s，腐败食材无法下锅）"), ScopeHint));
            return false;
        }
    }
    return true;
}

bool UColdSteelCookingSystem::OpenSession(AActor* Station)
{
    if (!ColdSteelWorldInteraction::IsCookingBench(Station)) return false;
    if (RecipeCatalog.IsEmpty()) LoadCatalog();
    BoundStation = Station;
    if (SelectedRecipe.IsNone() && !RecipeCatalog.IsEmpty()) SelectedRecipe = RecipeCatalog[0].Id;
    ResetToPreview();
    return true;
}

void UColdSteelCookingSystem::CloseSession()
{
    BoundStation.Reset();
    Visual.Reset();
    Phase = ECookingPhase::Idle;
    bPracticeMode = false;
    bCuttingBoardMode = false;
}

void UColdSteelCookingSystem::BindVisual(UCookingWorkbenchVisualComponent* InVisual)
{
    Visual = InVisual;
}

bool UColdSteelCookingSystem::SelectRecipe(FName RecipeId)
{
    if (Phase == ECookingPhase::ActiveTabletop || Phase == ECookingPhase::PlatingAnim || Phase == ECookingPhase::PendingNetwork)
        return false;
    if (!FindRecipe(RecipeId)) return false;
    SelectedRecipe = RecipeId;
    ResetToPreview();
    if (Visual.IsValid()) Visual->RefreshRecipeProps();
    return true;
}

void UColdSteelCookingSystem::ResetToPreview()
{
    Phase = ECookingPhase::Preview;
    bPracticeMode = false;
    bCuttingBoardMode = false;
    HeatLevel = 0;
    PanTempC = 28.f;
    const FCookingRecipe* R = CurrentRecipe();
    const int32 N = R ? R->Inputs.Num() : 0;
    CutCounts.Init(0, N);
    TargetCutCounts.Init(0, N);
    if (R)
    {
        for (int32 I = 0; I < N; ++I)
        {
            const FString& Def = R->Inputs[I].Item;
            if (Def.StartsWith(TEXT("seasoning_"))) continue;
            // Strictly data-driven choppability: ONLY ingredients explicitly listed in a recipe "chop" step need cutting!
            // Direct-add ingredients such as fresh eggs ("egg") have NO "chop" step -> TargetCutCounts[I] == 0 (免切直投).
            int32 ReqCuts = 0;
            for (const FCookingRecipeStep& S : R->Steps)
            {
                if (S.Action == TEXT("chop") && S.Item == Def)
                {
                    ReqCuts = (S.TargetCuts > 0) ? S.TargetCuts : (Def.Contains(TEXT("meat")) ? 4 : 3);
                    break;
                }
            }
            TargetCutCounts[I] = ReqCuts;
        }
    }
    AddedCounts.Init(0, N);
    ChopIngredientIdx = INDEX_NONE;
    LastChopStrokeIndex = 0;
    ChopTimer = 0.f;
    ChopDuration = 0.28f;
    bOilInPan = false;
    bOilBeforeMeatBonus = false;
    bHasAddedMeat = false;
    TossCount = 0;
    TossImpulse = 0.f;
    TossCooldown = 0.f;
    SinceLastToss = 0.f;
    CookProgress = 0.f;
    SimmerElapsedSeconds = 0.f;
    bSimmerTimerActive = false;
    bAnnouncedGoldenWindow = false;
    bAnnouncedOverdueWindow = false;
    IdealHeatSeconds = 0.f;
    ActiveCookSeconds = 0.f;
    EvennessScore = 92.f;
    ScorchAccum = 0.f;
    MistakePenalty = 0;
    MistakeCount = 0;
    bRunFailed = false;
    TransferIngredientIdx = INDEX_NONE;
    TransferTimer = 0.f;
    TransferDuration = 1.45f;
    PlatingTimer = 0.f;
    FinalScore = 0;
    bLastSuccess = true;
    LastMessage = TEXT("选择爆炒或煮炖菜谱后点击「开灶制作」，按切配 → 控火 → 放料 → 翻炒 → 装盘顺序完成烹饪！");
    if (Visual.IsValid()) Visual->RefreshRecipeProps();
}

bool UColdSteelCookingSystem::StartCooking(bool bPractice)
{
    if (!BoundStation.IsValid()) return false;
    if (Phase == ECookingPhase::ActiveTabletop || Phase == ECookingPhase::PlatingAnim || Phase == ECookingPhase::PendingNetwork)
        return false;
    const auto* Model = LocalModel();
    const FCookingRecipe* R = CurrentRecipe();
    if (!R) return false;
    if (!bPractice)
    {
        FString Reason;
        if (!CanCook(Model, SelectedRecipe, Reason))
        {
            bLastSuccess = false;
            LastMessage = Reason;
            return false;
        }
    }
    ResetToPreview();
    bPracticeMode = bPractice;
    Phase = ECookingPhase::ActiveTabletop;
    // Start with stove OFF (lever at Far Left 0°) so player chops ingredients cleanly first, then turns 180° heat dial!
    HeatLevel = 0;
    PanTempC = 28.f;
    if (R->Method == ECookingMethod::SimmerStew)
    {
        LastMessage = AreAllChoppableInputsChopped()
            ? FString::Printf(TEXT("【开始%s】请先依序向粗陶砂锅放料，再开火合盖上汽，灶旁黄铜沙漏将自动翻转计时！"), *R->MethodLabel)
            : FString::Printf(TEXT("【步骤 1 · 处理食材】请先点击砧板厨刀切配需切食材（免切食材可直接放料），再入砂锅开火合盖翻沙漏计时！"));
    }
    else
    {
        LastMessage = AreAllChoppableInputsChopped()
            ? TEXT("【开始烹饪】请拨动灶台 180° 火力开关热锅，再依序放入调料与食材！")
            : TEXT("【步骤 1 · 备料】请先点击砧板上的厨刀切配生鲜（免切食材可直接下锅），完成后开火下料（错序扣分）！");
    }
    if (Visual.IsValid())
    {
        Visual->RefreshRecipeProps();
        Visual->PlayCue(TEXT("Heat"));
    }
    return true;
}

bool UColdSteelCookingSystem::SetHeatLevel(int32 Level)
{
    if (Phase != ECookingPhase::ActiveTabletop) return false;
    const int32 Clamped = FMath::Clamp(Level, 0, 3);
    if (Clamped == HeatLevel) return false;
    HeatLevel = Clamped;
    if (Visual.IsValid()) Visual->PlayCue(TEXT("Heat"));
    const FCookingRecipe* R = CurrentRecipe();
    if (R && R->Method == ECookingMethod::SimmerStew && AreAllIngredientsAdded() && !bSimmerTimerActive && HeatLevel > 0)
    {
        LastMessage = FString::Printf(TEXT("灶火调至【%s】！粗陶砂锅合盖升温中（当前 %.0f °C，达 76 °C 上汽自动翻转沙漏）"),
            HeatLevelName(HeatLevel), PanTempC);
    }
    else
    {
        LastMessage = FString::Printf(TEXT("灶火调至【%s】（当前锅温 %.0f °C）"), HeatLevelName(HeatLevel), PanTempC);
    }
    return true;
}

bool UColdSteelCookingSystem::AdjustHeat(int32 Delta)
{
    return SetHeatLevel(HeatLevel + Delta);
}

void UColdSteelCookingSystem::HandleWindowDeactivated()
{
    if (Phase == ECookingPhase::ActiveTabletop && HeatLevel > 0)
    {
        HeatLevel = 0;
        LastMessage = TEXT("窗口切出后台，已自动关火防焦糊。");
    }
}

void UColdSteelCookingSystem::RecordStepMistake(int32 PenaltyPts, const FString& Reason)
{
    ++MistakeCount;
    MistakePenalty += FMath::Max(1, PenaltyPts);
    if (Visual.IsValid()) Visual->PlayCue(TEXT("Heat"));
    if (MistakePenalty >= FailPenaltyThreshold)
    {
        TriggerCookingFailure(FString::Printf(TEXT("失误扣分过多（累计 -%d 分）：%s，本轮烹饪失败！"), MistakePenalty, *Reason));
        return;
    }
    LastMessage = FString::Printf(TEXT("⚠ %s（-%d分 · 累计失误 -%d/%d 分）"),
        *Reason, PenaltyPts, MistakePenalty, FailPenaltyThreshold);
}

void UColdSteelCookingSystem::TriggerCookingFailure(const FString& Reason)
{
    HeatLevel = 0;
    bCuttingBoardMode = false;
    bRunFailed = true;
    bLastSuccess = false;
    FinalScore = 0;
    LastQuality = 0;
    ChopTimer = 0.f;
    ChopIngredientIdx = INDEX_NONE;
    LastChopStrokeIndex = 0;
    TransferTimer = 0.f;
    TransferIngredientIdx = INDEX_NONE;
    PlatingTimer = 0.f;
    Phase = ECookingPhase::Complete;
    LastMessage = Reason;
}

bool UColdSteelCookingSystem::IsInputChoppable(int32 InputIndex) const
{
    return TargetCutCounts.IsValidIndex(InputIndex) && TargetCutCounts[InputIndex] > 0;
}

int32 UColdSteelCookingSystem::InputCutCount(int32 InputIndex) const
{
    return CutCounts.IsValidIndex(InputIndex) ? CutCounts[InputIndex] : 0;
}

int32 UColdSteelCookingSystem::InputTargetCuts(int32 InputIndex) const
{
    return TargetCutCounts.IsValidIndex(InputIndex) ? TargetCutCounts[InputIndex] : 0;
}

bool UColdSteelCookingSystem::IsInputChopped(int32 InputIndex) const
{
    if (!IsInputChoppable(InputIndex)) return true;
    return CutCounts.IsValidIndex(InputIndex) && CutCounts[InputIndex] >= TargetCutCounts[InputIndex];
}

bool UColdSteelCookingSystem::AreAllChoppableInputsChopped() const
{
    const FCookingRecipe* R = CurrentRecipe();
    if (!R) return true;
    for (int32 I = 0; I < R->Inputs.Num(); ++I)
    {
        if (IsInputChoppable(I) && !IsInputChopped(I)) return false;
    }
    return true;
}

int32 UColdSteelCookingSystem::NextPendingChopInputIndex() const
{
    const FCookingRecipe* R = CurrentRecipe();
    if (!R) return INDEX_NONE;
    for (const FCookingRecipeStep& S : R->Steps)
    {
        if (S.Action != TEXT("chop")) continue;
        for (int32 I = 0; I < R->Inputs.Num(); ++I)
        {
            if (R->Inputs[I].Item == S.Item && IsInputChoppable(I) && !IsInputChopped(I))
                return I;
        }
    }
    for (int32 I = 0; I < R->Inputs.Num(); ++I)
    {
        if (IsInputChoppable(I) && !IsInputChopped(I)) return I;
    }
    return INDEX_NONE;
}

bool UColdSteelCookingSystem::HasChopVisualSwapped(int32 InputIndex) const
{
    if (!IsInputChopped(InputIndex)) return false;
    if (ChopTimer > 0.f && ChopIngredientIdx == InputIndex)
    {
        return CurrentChopProgress() >= 0.45f;
    }
    return true;
}

bool UColdSteelCookingSystem::EnterCuttingBoardMode()
{
    if (Phase != ECookingPhase::ActiveTabletop) return false;
    if (IsTransferBusy()) return false;
    if (bCuttingBoardMode) return true;
    bCuttingBoardMode = true;
    if (Visual.IsValid()) Visual->PlayCue(TEXT("Heat"));
    if (AreAllChoppableInputsChopped())
    {
        LastMessage = TEXT("砧板生鲜已全部切配达标！点击【返回厨台】、按【Esc】或【右键】返回主灶台投放食材。");
    }
    else
    {
        LastMessage = TEXT("【砧板备菜】左键点击生鲜食材逐刀切配（1 击 1 刀，切满规定刀数即可）；【右键 / Esc】返回厨台。");
    }
    return true;
}

bool UColdSteelCookingSystem::ExitCuttingBoardMode()
{
    if (!bCuttingBoardMode) return false;
    bCuttingBoardMode = false;
    if (Visual.IsValid()) Visual->PlayCue(TEXT("Heat"));
    const int32 NextIdx = CurrentStepIndex();
    const FCookingRecipe* R = CurrentRecipe();
    if (R && R->Steps.IsValidIndex(NextIdx))
    {
        LastMessage = FString::Printf(TEXT("已返回厨台主界面 — 下一步：%s"), *R->Steps[NextIdx].Label);
    }
    else
    {
        LastMessage = TEXT("已返回厨台主界面，点击切好的食材与调料依序下锅！");
    }
    return true;
}

bool UColdSteelCookingSystem::StrikeChopOnIngredient(int32 InputIndex)
{
    if (Phase != ECookingPhase::ActiveTabletop || !bCuttingBoardMode) return false;
    if (IsChopBusy() || IsTransferBusy()) return false;
    const FCookingRecipe* R = CurrentRecipe();
    if (!R || !R->Inputs.IsValidIndex(InputIndex) || !CutCounts.IsValidIndex(InputIndex) || !TargetCutCounts.IsValidIndex(InputIndex))
        return false;
    if (!IsInputChoppable(InputIndex)) return false;
    if (AddedIngredientCount(InputIndex) > 0)
    {
        LastMessage = TEXT("该食材已下锅，无需再切配。");
        return false;
    }

    const FString& Def = R->Inputs[InputIndex].Item;
    const FString NameHint = Def.Contains(TEXT("steak")) ? FString(TEXT("大生肉排"))
        : Def.Contains(TEXT("meat")) ? FString(TEXT("生肉"))
        : (Def == TEXT("any_vegetable")) ? FString(TEXT("新鲜蔬菜"))
        : Def.Contains(TEXT("tomato")) ? FString(TEXT("番茄"))
        : Def.Contains(TEXT("potato")) ? FString(TEXT("土豆"))
        : Def.Contains(TEXT("carrot")) ? FString(TEXT("胡萝卜"))
        : InputDisplayName(LocalModel(), R->Inputs[InputIndex]);
    const int32 Target = TargetCutCounts[InputIndex];

    // Strict cut-count judgment: over-chopping beyond TargetCuts incurs mistake penalty!
    if (CutCounts[InputIndex] >= Target)
    {
        ++CutCounts[InputIndex];
        ChopIngredientIdx = InputIndex;
        LastChopStrokeIndex = Target;
        ChopDuration = 0.28f;
        ChopTimer = ChopDuration;
        RecordStepMistake(10, FString::Printf(TEXT("刀数过多！【%s】已切满 %d 刀，过度剁碎影响口感"), *NameHint, Target));
        return true;
    }

    ++CutCounts[InputIndex];
    ChopIngredientIdx = InputIndex;
    LastChopStrokeIndex = CutCounts[InputIndex];
    ChopDuration = 0.28f;
    ChopTimer = ChopDuration;
    if (Visual.IsValid()) Visual->PlayCue(TEXT("Heat"));

    if (CutCounts[InputIndex] < Target)
    {
        LastMessage = FString::Printf(TEXT("切配【%s】：第 %d / %d 刀（继续左键落刀）"), *NameHint, CutCounts[InputIndex], Target);
    }
    else if (AreAllChoppableInputsChopped())
    {
        LastMessage = FString::Printf(TEXT("【%s】切满 %d / %d 刀！全部备菜完成，点击【返回厨台】、按【Esc】或【右键】回灶台投放！"), *NameHint, Target, Target);
    }
    else
    {
        LastMessage = FString::Printf(TEXT("【%s】切满 %d / %d 刀达标！请继续切配其余食材，切完按【Esc / 右键】返回厨台。"), *NameHint, Target, Target);
    }
    return true;
}

bool UColdSteelCookingSystem::ChopNextPendingIngredient()
{
    if (!bCuttingBoardMode) return EnterCuttingBoardMode();
    const int32 NextIdx = NextPendingChopInputIndex();
    return NextIdx != INDEX_NONE ? StrikeChopOnIngredient(NextIdx) : false;
}

bool UColdSteelCookingSystem::ChopIngredient(int32 InputIndex)
{
    if (!bCuttingBoardMode) EnterCuttingBoardMode();
    return StrikeChopOnIngredient(InputIndex);
}

int32 UColdSteelCookingSystem::AddedIngredientCount(int32 InputIndex) const
{
    return AddedCounts.IsValidIndex(InputIndex) ? AddedCounts[InputIndex] : 0;
}

bool UColdSteelCookingSystem::HasAnyFoodInPan() const
{
    const FCookingRecipe* R = CurrentRecipe();
    if (!R) return false;
    for (int32 I = 0; I < R->Inputs.Num() && I < AddedCounts.Num(); ++I)
    {
        if (AddedCounts[I] > 0 && !R->Inputs[I].Item.StartsWith(TEXT("seasoning_")))
            return true;
    }
    return false;
}

bool UColdSteelCookingSystem::AreAllIngredientsAdded() const
{
    const FCookingRecipe* R = CurrentRecipe();
    if (!R || AddedCounts.Num() < R->Inputs.Num()) return false;
    for (int32 I = 0; I < R->Inputs.Num(); ++I)
    {
        if (AddedCounts[I] < R->Inputs[I].Count) return false;
    }
    return true;
}

float UColdSteelCookingSystem::AddedIngredientFraction() const
{
    const FCookingRecipe* R = CurrentRecipe();
    if (!R) return 0.f;
    int32 TotalNeed = 0, TotalAdded = 0;
    for (int32 I = 0; I < R->Inputs.Num(); ++I)
    {
        TotalNeed += int32(R->Inputs[I].Count);
        TotalAdded += AddedCounts.IsValidIndex(I) ? FMath::Min<int32>(AddedCounts[I], int32(R->Inputs[I].Count)) : 0;
    }
    return TotalNeed > 0 ? float(TotalAdded) / float(TotalNeed) : 0.f;
}

bool UColdSteelCookingSystem::AddIngredientUnit(int32 InputIndex, bool /*bAddAll*/)
{
    if (Phase != ECookingPhase::ActiveTabletop) return false;
    // Wait for active chop or carry/pour motion so props never snap mid-air!
    if (IsChopBusy() || IsTransferBusy()) return false;
    const FCookingRecipe* R = CurrentRecipe();
    if (!R || !R->Inputs.IsValidIndex(InputIndex) || !AddedCounts.IsValidIndex(InputIndex)) return false;

    const FCookingRecipeInput& In = R->Inputs[InputIndex];
    const int32 Remaining = FMath::Max(0, int32(In.Count) - AddedCounts[InputIndex]);
    if (Remaining <= 0)
    {
        LastMessage = TEXT("该项原料已全部下锅。");
        return false;
    }

    // 1. Raw produce/meat MUST reach required cut count on the carving board before entering the wok!
    if (IsInputChoppable(InputIndex) && !IsInputChopped(InputIndex))
    {
        RecordStepMistake(15, FString::Printf(TEXT("刀数不足（已切 %d / %d 刀）！请先点击砧板厨刀切够规定刀数"),
            InputCutCount(InputIndex), InputTargetCuts(InputIndex)));
        return false;
    }

    // 2. Enforce strict recipe step sequence (chop -> heat -> ordered add -> toss -> ordered add -> toss -> plate)
    const int32 CurIdx = CurrentStepIndex();
    if (R->Steps.IsValidIndex(CurIdx))
    {
        const FCookingRecipeStep& CurStep = R->Steps[CurIdx];
        if (CurStep.Action == TEXT("chop"))
        {
            RecordStepMistake(15, FString::Printf(TEXT("备料未完成！请先「%s」"), *CurStep.Label));
            return false;
        }
        if (CurStep.Action == TEXT("heat"))
        {
            RecordStepMistake(15, FString::Printf(TEXT("尚未开火热锅！请先「%s」再放料"), *CurStep.Label));
            return false;
        }
        if (CurStep.Action == TEXT("toss"))
        {
            RecordStepMistake(15, FString::Printf(TEXT("火候与翻炒步骤未完成！请先「%s」"), *CurStep.Label));
            return false;
        }
        if (CurStep.Action == TEXT("add") && CurStep.Item != In.Item)
        {
            RecordStepMistake(15, FString::Printf(TEXT("放料顺序错误！当前应先「%s」"), *CurStep.Label));
            return false;
        }
    }

    // Single-click adds the ENTIRE required batch cleanly (no repetitive multi-click dosing!)
    AddedCounts[InputIndex] = int32(In.Count);
    TransferIngredientIdx = InputIndex;
    const bool bSeasoning = In.Item.StartsWith(TEXT("seasoning_"));
    TransferDuration = bSeasoning ? 1.55f : 1.35f;
    TransferTimer = TransferDuration;

    if (R->Method == ECookingMethod::SimmerStew)
    {
        if (In.Item.Contains(TEXT("meat")) || In.Item.Contains(TEXT("steak"))) bHasAddedMeat = true;
        if (AreAllIngredientsAdded())
        {
            const bool bSteam = R->MethodLabel.Contains(TEXT("蒸"));
            LastMessage = (HeatLevel > 0)
                ? TEXT("全部食材与调料已入粗陶砂锅！合盖加热中，待砂锅上汽后自动启动计时！")
                : (bSteam
                    ? TEXT("【步骤 3 · 调火】全部原料已入粗陶砂锅！请拨动 180° 火力开关至【中火】合盖起蒸并启动计时！")
                    : TEXT("【步骤 3 · 调火】全部原料已入粗陶砂锅！请拨动 180° 火力开关至【文/中火】合盖起炖并启动计时！"));
        }
        else
        {
            const int32 NextStepIdx = CurrentStepIndex();
            const FString NextLbl = R->Steps.IsValidIndex(NextStepIdx) ? R->Steps[NextStepIdx].Label : TEXT("继续放入剩余配料");
            LastMessage = FString::Printf(TEXT("【%s】已放入粗陶砂锅——下一步：%s"), *InputDisplayName(LocalModel(), In), *NextLbl);
        }
    }
    else if (In.Item == TEXT("seasoning_oil"))
    {
        bOilInPan = true;
        if (!bHasAddedMeat) bOilBeforeMeatBonus = true;
        const int32 NextStepIdx = CurrentStepIndex();
        const FString NextLbl = R->Steps.IsValidIndex(NextStepIdx) ? R->Steps[NextStepIdx].Label : TEXT("投入主料");
        LastMessage = FString::Printf(TEXT("菜籽清油徐徐淋入热锅，油香四溢——下一步：%s！"), *NextLbl);
    }
    else if (In.Item.Contains(TEXT("egg")))
    {
        bHasAddedMeat = true;
        SinceLastToss = 0.f;
        LastMessage = TEXT("新鲜鸡蛋免切直接磕入热油，蛋液蓬松起泡——点击炒锅或按【空格】抖锅颠勺滑炒嫩蛋！");
    }
    else if (In.Item.Contains(TEXT("meat")) || In.Item.Contains(TEXT("steak")))
    {
        bHasAddedMeat = true;
        SinceLastToss = 0.f;
        LastMessage = TEXT("切好的肉片一次入锅，滋滋作响——点击炒锅或按【空格】抖锅颠勺滑炒！");
    }
    else if (bSeasoning)
    {
        LastMessage = TEXT("调料细细撒匀入锅！继续旺火颠勺翻炒收汁！");
    }
    else
    {
        SinceLastToss = 0.f;
        LastMessage = TEXT("切好的配菜一次入锅，色彩诱人——继续按步骤翻炒调味！");
    }

    if (Visual.IsValid())
    {
        Visual->PlayCue(TEXT("Pour"));
    }
    return true;
}

bool UColdSteelCookingSystem::TriggerWokToss()
{
    if (Phase != ECookingPhase::ActiveTabletop) return false;
    if (TossCooldown > 0.f || IsChopBusy() || IsTransferBusy()) return false;
    const FCookingRecipe* R = CurrentRecipe();
    if (!R) return false;

    if (R->Method == ECookingMethod::StirFry)
    {
        if (!HasAnyFoodInPan())
        {
            TossCooldown = 0.44f;
            TossImpulse = 0.65f;
            if (Visual.IsValid()) Visual->TriggerPhysicalToss();
            RecordStepMistake(10, TEXT("锅内尚无食材，空锅颠勺无效！请先按步骤切配、热锅并放料"));
            return true;
        }
        if (HeatLevel == 0 || PanTempC < R->TargetTempMin - 35.f)
        {
            RecordStepMistake(10, FString::Printf(TEXT("火候判定未达标（当前锅温 %.0f °C）！请先将火力调至中/旺火"), PanTempC));
            return true;
        }

        TossCooldown = 0.44f;
        TossImpulse = 1.0f;
        SinceLastToss = 0.f;
        if (Visual.IsValid()) Visual->TriggerPhysicalToss();

        ++TossCount;
        // Tossing vents excess scorching heat cleanly & advances even stir-fry caramelization!
        PanTempC = FMath::Max(110.f, PanTempC - 6.0f);
        const bool bHotEnough = (PanTempC >= R->TargetTempMin - 20.f);
        const float Gain = bHotEnough ? (1.0f / float(FMath::Max(4, R->TargetTosses))) : 0.06f;
        CookProgress = FMath::Clamp(CookProgress + Gain, 0.f, 1.f);
        EvennessScore = FMath::Clamp(EvennessScore + (bHotEnough ? 3.5f : 1.0f), 40.f, 100.f);
        ScorchAccum = FMath::Max(0.f, ScorchAccum - 0.40f);

        if (CanPlateDish())
        {
            LastMessage = FString::Printf(TEXT("漂亮颠勺（%d/%d 次）！锅气与火候均已达标——点击前方素陶盘或按【F】出锅装盘！"),
                TossCount, FMath::Max(1, R->TargetTosses));
        }
        else if (!bHotEnough)
        {
            LastMessage = FString::Printf(TEXT("颠勺第 %d 次（锅温略低 %.0f °C，建议维持中/旺火出锅气）"), TossCount, PanTempC);
        }
        else
        {
            const int32 NextIdx = CurrentStepIndex();
            const FString NextHint = R->Steps.IsValidIndex(NextIdx) ? R->Steps[NextIdx].Label : TEXT("继续翻炒");
            LastMessage = FString::Printf(TEXT("漂亮颠勺！锅气翻腾（%d/%d 次 · 熟度 %d%%）— 下一步：%s"),
                TossCount, FMath::Max(1, R->TargetTosses), FMath::RoundToInt(CookProgress * 100.f), *NextHint);
        }
        return true;
    }

    // SimmerStew mode: briefly lifts clay-pot lid to vent excess heat & steam (never shortcuts the timer!)
    if (!AreAllIngredientsAdded())
    {
        LastMessage = TEXT("粗陶砂锅尚在放料阶段，请先将切好的食材与细海盐全部入锅后再合盖开火！");
        return true;
    }
    TossCooldown = 0.70f;
    SinceLastToss = 0.f;
    ++TossCount;
    PanTempC = FMath::Max(68.f, PanTempC - 7.5f);
    EvennessScore = FMath::Clamp(EvennessScore + 3.0f, 40.f, 100.f);
    ScorchAccum = FMath::Max(0.f, ScorchAccum - 0.65f);
    if (Visual.IsValid()) Visual->TriggerStewStir();
    const bool bSteam = R->MethodLabel.Contains(TEXT("蒸"));
    if (CurrentSimmerTimingState() == 3)
    {
        LastMessage = FString::Printf(TEXT("微掀陶盖散热（%s %.0f °C）——已入黄金出锅窗（%.1f / %.0f 秒），立即点素陶盘或按【F】出锅！"),
            bSteam ? TEXT("锅温") : TEXT("汤温"), PanTempC, SimmerElapsedSeconds, R->CookSeconds);
    }
    else
    {
        LastMessage = FString::Printf(TEXT("微掀砂锅盖放气降温（当前 %.0f °C · 已%s %.1f / %.0f 秒 · 黄金窗 %.0f–%.0f 秒）"),
            PanTempC, bSteam ? TEXT("蒸") : TEXT("炖"), SimmerElapsedSeconds, R->CookSeconds, R->IdealTimeMin, R->IdealTimeMax);
    }
    return true;
}

int32 UColdSteelCookingSystem::CurrentSimmerTimingState() const
{
    const FCookingRecipe* R = CurrentRecipe();
    if (!R || R->Method != ECookingMethod::SimmerStew || !bSimmerTimerActive) return 0;
    if (SimmerElapsedSeconds < R->MinPlateTime) return 1;
    if (SimmerElapsedSeconds < R->IdealTimeMin) return 2;
    if (SimmerElapsedSeconds <= R->IdealTimeMax) return 3;
    return 4;
}

float UColdSteelCookingSystem::ComputeTimingScore01() const
{
    const FCookingRecipe* R = CurrentRecipe();
    if (!R || R->Method != ECookingMethod::SimmerStew) return 1.f;
    if (!bSimmerTimerActive || SimmerElapsedSeconds <= 0.01f) return 0.f;
    if (SimmerElapsedSeconds >= R->IdealTimeMin && SimmerElapsedSeconds <= R->IdealTimeMax)
        return 1.f;
    if (SimmerElapsedSeconds < R->IdealTimeMin)
    {
        const float Span = FMath::Max(1.f, R->IdealTimeMin - R->MinPlateTime);
        if (SimmerElapsedSeconds < R->MinPlateTime)
            return FMath::Clamp(0.45f * (SimmerElapsedSeconds / FMath::Max(1.f, R->MinPlateTime)), 0.f, 0.45f);
        return FMath::Lerp(0.55f, 1.0f, FMath::Clamp((SimmerElapsedSeconds - R->MinPlateTime) / Span, 0.f, 1.f));
    }
    // Overdue beyond IdealTimeMax: steady decay until MaxOvercookTime failure
    const float OverSpan = FMath::Max(2.f, R->MaxOvercookTime - R->IdealTimeMax);
    const float OverFrac = FMath::Clamp((SimmerElapsedSeconds - R->IdealTimeMax) / OverSpan, 0.f, 1.f);
    return FMath::Lerp(1.0f, 0.18f, OverFrac);
}

float UColdSteelCookingSystem::ComputeHeatControlScore01() const
{
    return (ActiveCookSeconds > 0.5f) ? FMath::Clamp(IdealHeatSeconds / ActiveCookSeconds, 0.f, 1.f) : 0.85f;
}

bool UColdSteelCookingSystem::IsStepDone(int32 StepIdx) const
{
    const FCookingRecipe* R = CurrentRecipe();
    if (!R || !R->Steps.IsValidIndex(StepIdx)) return false;
    const FCookingRecipeStep& S = R->Steps[StepIdx];
    if (S.Action == TEXT("chop"))
    {
        for (int32 I = 0; I < R->Inputs.Num(); ++I)
        {
            if (R->Inputs[I].Item == S.Item)
                return IsInputChopped(I) && !(ChopTimer > 0.f && ChopIngredientIdx == I);
        }
        return true;
    }
    if (S.Action == TEXT("heat"))
    {
        // All prior chop AND add steps must be done before heat step marks done!
        for (int32 Prior = 0; Prior < StepIdx; ++Prior)
        {
            const FString& PA = R->Steps[Prior].Action;
            if ((PA == TEXT("chop") || PA == TEXT("add")) && !IsStepDone(Prior)) return false;
        }
        if (R->Method == ECookingMethod::SimmerStew)
        {
            return bSimmerTimerActive || (HeatLevel >= 1 && (HeatLevel >= S.TargetHeat || PanTempC >= 76.f));
        }
        return HeatLevel >= S.TargetHeat || PanTempC >= R->TargetTempMin - 15.f || HasAnyFoodInPan();
    }
    if (S.Action == TEXT("add"))
    {
        for (int32 I = 0; I < R->Inputs.Num(); ++I)
        {
            if (R->Inputs[I].Item == S.Item)
                return AddedIngredientCount(I) >= R->Inputs[I].Count;
        }
        return false;
    }
    if (S.Action == TEXT("toss"))
    {
        for (int32 Prior = 0; Prior < StepIdx; ++Prior)
        {
            if ((R->Steps[Prior].Action == TEXT("add") || R->Steps[Prior].Action == TEXT("chop")) && !IsStepDone(Prior))
                return false;
        }
        const bool bIsFinalToss = (StepIdx >= R->Steps.Num() - 2);
        return TossCount >= S.TargetTosses && (!bIsFinalToss || (AreAllIngredientsAdded() && CookProgress >= 0.78f));
    }
    if (S.Action == TEXT("simmer"))
    {
        for (int32 Prior = 0; Prior < StepIdx; ++Prior)
        {
            const FString& PA = R->Steps[Prior].Action;
            if ((PA == TEXT("chop") || PA == TEXT("add") || PA == TEXT("heat")) && !IsStepDone(Prior)) return false;
        }
        return AreAllIngredientsAdded() && bSimmerTimerActive && SimmerElapsedSeconds >= R->IdealTimeMin;
    }
    if (S.Action == TEXT("plate"))
    {
        return Phase == ECookingPhase::PlatingAnim || Phase == ECookingPhase::PendingNetwork || (Phase == ECookingPhase::Complete && !bRunFailed);
    }
    return false;
}

int32 UColdSteelCookingSystem::CurrentStepIndex() const
{
    const FCookingRecipe* R = CurrentRecipe();
    if (!R) return INDEX_NONE;
    for (int32 I = 0; I < R->Steps.Num(); ++I)
    {
        if (!IsStepDone(I)) return I;
    }
    return R->Steps.Num() - 1;
}

bool UColdSteelCookingSystem::CanPlateDish() const
{
    if (Phase != ECookingPhase::ActiveTabletop) return false;
    if (IsChopBusy() || IsTransferBusy()) return false;
    const FCookingRecipe* R = CurrentRecipe();
    if (!R) return false;
    if (!AreAllChoppableInputsChopped() || !AreAllIngredientsAdded()) return false;
    if (R->Method == ECookingMethod::SimmerStew)
    {
        return bSimmerTimerActive && SimmerElapsedSeconds >= R->MinPlateTime;
    }
    if (TossCount < R->TargetTosses) return false;
    return CookProgress >= 0.78f;
}

int32 UColdSteelCookingSystem::ComputeLiveScorePreview() const
{
    const FCookingRecipe* R = CurrentRecipe();
    if (!R) return 0;

    const int32 Lv = ChefLevelFor(LocalModel());
    const float SkillBonus = FMath::Min(12.f, float(FMath::Max(0, Lv - 1)) * 1.5f);

    if (R->Method == ECookingMethod::SimmerStew)
    {
        // Clay-Pot Stew 3-Pillar Scoring:
        //   1. 处理食材 / 切菜准确度 (25 pts; over-cuts also penalize via MistakePenalty)
        //   2. 控制火候稳温占比     (40 pts; holding 88-102 C ideal simmer band)
        //   3. 计时出锅精准度       (35 pts; 100% inside [IdealTimeMin..IdealTimeMax] golden window!)
        const float PrepPts = AreAllChoppableInputsChopped() ? 25.f : 10.f;
        const float HeatPts = 40.f * ComputeHeatControlScore01();
        const float TimePts = 35.f * ComputeTimingScore01();
        const float ScorchPenalty = CurrentScorchRatio() * 34.f;
        const float Total = PrepPts + HeatPts + TimePts + FMath::Min(10.f, SkillBonus) - ScorchPenalty - float(MistakePenalty);
        return FMath::Clamp(FMath::RoundToInt(Total), 0, 100);
    }

    // StirFry Scoring:
    // 1. Doneness (0..40)
    const float DonePts = 40.f * FMath::Clamp(CookProgress / 0.92f, 0.f, 1.f);
    // 2. Heat accuracy + oil sequence (0..32)
    const float HeatRatio = ComputeHeatControlScore01();
    float HeatPts = 24.f * HeatRatio + (bOilBeforeMeatBonus ? 8.f : 2.f);
    // 3. Wok-Toss Evenness (0..28)
    const float TossFrac = FMath::Clamp(float(TossCount) / float(FMath::Max(1, R->TargetTosses)), 0.f, 1.f);
    const float TechPts = 18.f * TossFrac + 10.f * FMath::Clamp(EvennessScore / 100.f, 0.f, 1.f);
    // 4. Scorch & Step-Mistake penalties!
    const float ScorchPenalty = CurrentScorchRatio() * 38.f;
    const float Total = DonePts + HeatPts + TechPts + SkillBonus - ScorchPenalty - float(MistakePenalty);

    return FMath::Clamp(FMath::RoundToInt(Total), 0, 100);
}

bool UColdSteelCookingSystem::RequestPlateDish()
{
    if (Phase != ECookingPhase::ActiveTabletop) return false;
    if (IsChopBusy() || IsTransferBusy()) return false;
    const FCookingRecipe* R = CurrentRecipe();
    if (!R) return false;

    if (!AreAllChoppableInputsChopped() || !AreAllIngredientsAdded())
    {
        RecordStepMistake(10, TEXT("尚未完成切配或全部放料，不能提前起锅"));
        return false;
    }
    if (R->Method == ECookingMethod::SimmerStew)
    {
        if (!bSimmerTimerActive || SimmerElapsedSeconds < R->MinPlateTime)
        {
            const bool bSteam = R->MethodLabel.Contains(TEXT("蒸"));
            RecordStepMistake(15, FString::Printf(TEXT("%s时间不足（已%s %.1f 秒，至少需 %.0f 秒）！请继续合盖控火计时至 %.0f–%.0f 秒黄金窗"),
                bSteam ? TEXT("蒸煮") : TEXT("炖煮"), bSteam ? TEXT("蒸") : TEXT("炖"),
                SimmerElapsedSeconds, R->MinPlateTime, R->IdealTimeMin, R->IdealTimeMax));
            return false;
        }
    }
    else
    {
        if (TossCount < R->TargetTosses)
        {
            RecordStepMistake(10, FString::Printf(TEXT("炒菜颠勺次数不足（当前 %d / %d 次），请继续抖锅颠勺"), TossCount, R->TargetTosses));
            return false;
        }
        if (CookProgress < 0.78f)
        {
            RecordStepMistake(10, FString::Printf(TEXT("火候与熟度未达标（当前 %d%%），请继续翻炒"), FMath::RoundToInt(CookProgress * 100.f)));
            return false;
        }
    }

    FinalScore = ComputeLiveScorePreview();
    if (FinalScore < 35)
    {
        TriggerCookingFailure(FString::Printf(TEXT("综合评分过低（仅 %d 分，失误扣分 -%d 分），菜肴未达出品标准，烹饪失败！"), FinalScore, MistakePenalty));
        return false;
    }

    HeatLevel = 0; // Automatically shut off stove when plating!
    bCuttingBoardMode = false;
    Phase = ECookingPhase::PlatingAnim;
    PlatingTimer = 1.25f;
    const bool bSteamPlate = (R->Method == ECookingMethod::SimmerStew) && R->MethodLabel.Contains(TEXT("蒸"));
    LastMessage = (R->Method == ECookingMethod::SimmerStew)
        ? FString::Printf(TEXT("砂锅%s！耗时 %.1f 秒 · 控火 %d%% · 计时 %d%%…"),
            bSteamPlate ? TEXT("揭盖装盘") : TEXT("起锅盛汤"),
            SimmerElapsedSeconds, FMath::RoundToInt(ComputeHeatControlScore01() * 100.f), FMath::RoundToInt(ComputeTimingScore01() * 100.f))
        : TEXT("起锅装盘，香气四溢…");
    if (Visual.IsValid()) Visual->PlayCue(TEXT("Plate"));
    return true;
}

void UColdSteelCookingSystem::Tick(float DeltaTime)
{
    const float Dt = FMath::Clamp(DeltaTime, 0.f, 0.1f);
    if (TossCooldown > 0.f) TossCooldown = FMath::Max(0.f, TossCooldown - Dt);
    if (TossImpulse > 0.f) TossImpulse = FMath::Max(0.f, TossImpulse - Dt / 0.60f);

    if (ChopTimer > 0.f)
    {
        ChopTimer = FMath::Max(0.f, ChopTimer - Dt);
        if (ChopTimer <= 0.f)
        {
            ChopIngredientIdx = INDEX_NONE;
        }
    }

    if (TransferTimer > 0.f)
    {
        TransferTimer = FMath::Max(0.f, TransferTimer - Dt);
        if (TransferTimer <= 0.f) TransferIngredientIdx = INDEX_NONE;
    }

    if (Phase == ECookingPhase::PlatingAnim)
    {
        PlatingTimer -= Dt;
        if (PlatingTimer <= 0.f)
        {
            PlatingTimer = 0.f;
            FinalizeRun();
        }
        return;
    }

    if (Phase != ECookingPhase::ActiveTabletop) return;
    const FCookingRecipe* R = CurrentRecipe();
    if (!R) return;

    const bool bStirFry = (R->Method == ECookingMethod::StirFry);
    // Physical thermal curve per stove damper level (0=Off, 1=Low, 2=Med, 3=High)
    // Clay pot StewTarget: Level 1 (86C gentle low) & Level 2 (95C sweet spot) hold the 88-102 C band cleanly,
    // while Level 3 (118C high) boils up fast then requires dialing back to avoid overheating!
    static const float StirTarget[4] = {28.f, 118.f, 182.f, 234.f};
    static const float StewTarget[4] = {28.f, 86.f, 95.f, 118.f};
    const float TargetT = bStirFry ? StirTarget[FMath::Clamp(HeatLevel, 0, 3)] : StewTarget[FMath::Clamp(HeatLevel, 0, 3)];
    const float ThermalRate = (TargetT > PanTempC) ? (bStirFry ? 0.85f : 0.78f) : (bStirFry ? 0.24f : 0.30f);
    PanTempC = FMath::FInterpTo(PanTempC, TargetT, Dt, ThermalRate);

    if (bStirFry)
    {
        if (!HasAnyFoodInPan()) return;
        ActiveCookSeconds += Dt;
        const bool bInIdealBand = (PanTempC >= R->TargetTempMin - 10.f && PanTempC <= R->TargetTempMax + 10.f);
        if (bInIdealBand) IdealHeatSeconds += Dt;

        SinceLastToss += Dt;
        if (PanTempC >= R->TargetTempMin - 25.f)
        {
            const float PassiveRate = (0.32f / FMath::Max(4.f, R->CookSeconds));
            CookProgress = FMath::Clamp(CookProgress + PassiveRate * Dt, 0.f, 1.f);
        }
        const bool bOverTemp = PanTempC > R->TargetTempMax + 12.f;
        const bool bNeedsToss = (PanTempC >= 140.f && SinceLastToss > 4.2f && !IsTransferBusy());
        if (bOverTemp || bNeedsToss)
        {
            const float OilShield = bOilInPan ? 0.55f : 1.0f;
            ScorchAccum = FMath::Min(8.f, ScorchAccum + Dt * (bOverTemp ? 0.95f : 0.55f) * OilShield);
            EvennessScore = FMath::Max(35.f, EvennessScore - Dt * 4.0f * OilShield);
        }
    }
    else
    {
        // SimmerStew 5-step timed clay-pot loop: timer starts once all ingredients are added & pot reaches simmer warmth (>=76 C)!
        if (!AreAllIngredientsAdded()) return;
        if (!bSimmerTimerActive)
        {
            if (HeatLevel > 0 && PanTempC >= 76.f)
            {
                bSimmerTimerActive = true;
                if (Visual.IsValid()) Visual->PlayCue(TEXT("Toss"));
                LastMessage = FString::Printf(TEXT("【步骤 4 · 沙漏计时】砂锅上汽，黄铜沙漏已翻转！稳住 %.0f–%.0f °C，待金沙流尽（%.0f–%.0f 秒）准点出锅！"),
                    R->TargetTempMin, R->TargetTempMax, R->IdealTimeMin, R->IdealTimeMax);
            }
            return;
        }

        SimmerElapsedSeconds += Dt;
        ActiveCookSeconds += Dt;
        const bool bInIdealBand = (PanTempC >= R->TargetTempMin - 5.f && PanTempC <= R->TargetTempMax + 5.f);
        if (bInIdealBand) IdealHeatSeconds += Dt;
        CookProgress = FMath::Clamp(SimmerElapsedSeconds / FMath::Max(4.f, R->CookSeconds), 0.f, 1.f);

        const bool bSteam = R->MethodLabel.Contains(TEXT("蒸"));
        if (!bAnnouncedGoldenWindow && SimmerElapsedSeconds >= R->IdealTimeMin)
        {
            bAnnouncedGoldenWindow = true;
            if (Visual.IsValid()) Visual->PlayCue(TEXT("Plate"));
            LastMessage = bSteam
                ? FString::Printf(TEXT("★【沙尽入黄金窗（%.0f–%.0f 秒）】金沙流尽、皮莹馅鲜！立即点击前方素陶盘或按【F】揭盖装盘！"),
                    R->IdealTimeMin, R->IdealTimeMax)
                : FString::Printf(TEXT("★【沙尽入黄金窗（%.0f–%.0f 秒）】金沙流尽、肉酥汤浓！立即点击前方素陶盘或按【F】出锅盛汤！"),
                    R->IdealTimeMin, R->IdealTimeMax);
        }
        else if (!bAnnouncedOverdueWindow && SimmerElapsedSeconds > R->IdealTimeMax)
        {
            bAnnouncedOverdueWindow = true;
            if (Visual.IsValid()) Visual->PlayCue(TEXT("Heat"));
            LastMessage = bSteam
                ? TEXT("⚠ 蒸煮已超过黄金窗口！饺皮开始过软破皮，请尽快装盘（超时过久将蒸烂失败）！")
                : TEXT("⚠ 炖煮已超过黄金窗口！汤汁开始收干偏老，请尽快出锅（超时过久将熬干失败）！");
        }

        if (PanTempC > R->TargetTempMax + 5.f)
        {
            ScorchAccum = FMath::Min(8.f, ScorchAccum + Dt * 0.90f);
            EvennessScore = FMath::Max(40.f, EvennessScore - Dt * 4.5f);
        }
        if (SimmerElapsedSeconds > R->IdealTimeMax)
        {
            ScorchAccum = FMath::Min(8.f, ScorchAccum + Dt * 0.65f);
        }
        if (SimmerElapsedSeconds >= R->MaxOvercookTime)
        {
            TriggerCookingFailure(bSteam
                ? TEXT("蒸煮超时过久，面皮塌烂粘底！本轮烹饪失败。")
                : TEXT("炖煮超时过久，砂锅汤汁熬干发苦！本轮烹饪失败。"));
            return;
        }
    }

    if (ScorchAccum >= 8.0f)
    {
        TriggerCookingFailure(TEXT("火候失控导致严重焦糊！本轮烹饪失败。"));
    }
}

void UColdSteelCookingSystem::FinalizeRun()
{
    LastQuality = QualityTierForScore(FinalScore);

    if (bPracticeMode)
    {
        Phase = ECookingPhase::Complete;
        bLastSuccess = true;
        LastMessage = FString::Printf(TEXT("试火练习出锅！综合评分 %d 分 → 预估品质【%s】（未消耗食材与调料）"),
            FinalScore, QualityTierName(LastQuality));
        return;
    }

    UWorld* World = GetWorld();
    if (World && World->GetNetMode() == NM_Client)
    {
        if (auto* PC = World->GetFirstPlayerController())
        {
            if (auto* PS = PC->GetPlayerState<AColdSteelPlayerState>())
            {
                Phase = ECookingPhase::PendingNetwork;
                LastMessage = TEXT("正在由主机结算菜肴并写入背包…");
                PendingCookSerial = ++PS->CookingInputSerial;
                PS->ServerSubmitCooking(BoundStation.Get(), SelectedRecipe, FinalScore, PendingCookSerial);
                return;
            }
        }
        Phase = ECookingPhase::Complete;
        bLastSuccess = false;
        LastMessage = TEXT("联机玩家状态未就绪，未能结算");
        return;
    }

    int32 OutQuality = 0, OutXp = 0;
    FString OutMsg;
    bLastSuccess = ExecuteAuthoritativeCook(LocalModel(), SelectedRecipe, FinalScore, OutQuality, OutXp, OutMsg, BoundStation.Get());
    LastQuality = OutQuality;
    LastMessage = OutMsg;
    Phase = ECookingPhase::Complete;
}

void UColdSteelCookingSystem::NotifyRecipeUnlockedToast(UColdSteelStatusModel* Model, FName RecipeId) const
{
    const FCookingRecipe* R = FindRecipe(RecipeId);
    if (!Model || !R) return;

    FString DishIcon;
    if (!R->Output.IsEmpty() && Model->ItemDefinitions().Contains(R->Output))
    {
        DishIcon = ColdSteelInventory::Text(Model->CreateItem(R->Output, 1), TEXT("icon"));
    }
    if (DishIcon.IsEmpty())
    {
        DishIcon = TEXT("Icons/cooking_manual.png");
    }

    FColdSteelToastCard Card;
    Card.Category = EColdSteelToastCategory::RecipeUnlock;
    Card.TagText = TEXT("解锁配方");
    Card.MetaText = FString::Printf(TEXT("厨台 · %s"), *R->MethodLabel);
    Card.BadgeText = FString::Printf(TEXT("厨艺 Lv.%d"), R->RequiredChefLevel);
    Card.Title = R->Name;
    Card.Highlight = TEXT("已收录至《主厨手记》与灶台菜谱");
    Card.Footer = R->Buffs.IsEmpty()
        ? TEXT("可随时在酒馆灶台开火烹饪")
        : FString::Printf(TEXT("料理增益 · %s"), *FormatBuffEffectText(R->Buffs[0].StatKey, R->Buffs[0].Magnitude));
    Card.IconPath = DishIcon;
    Card.AccentColor = FLinearColor::FromSRGBColor(FColor(96, 214, 166, 255));
    Card.Duration = 4.2f;
    Model->PostToastCard(Card);
}

void UColdSteelCookingSystem::HandleNetworkCookingResult(uint32 Sequence, bool bSuccess, int32 QualityTier, int32 NewXp, const FString& Message)
{
    if (PendingCookSerial != 0 && Sequence == PendingCookSerial)
    {
        PendingCookSerial = 0;
        bLastSuccess = bSuccess;
        LastQuality = FMath::Clamp(QualityTier, 0, 2);
        LastMessage = Message;
        if (Phase == ECookingPhase::PendingNetwork)
            Phase = ECookingPhase::Complete;
        return;
    }
    if (FName* QueuedRecipe = PendingUnlockRecipes.Find(Sequence))
    {
        const FName UnlockedId = *QueuedRecipe;
        PendingUnlockRecipes.Remove(Sequence);
        bLastSuccess = bSuccess;
        LastMessage = Message;
        if (bSuccess && !UnlockedId.IsNone())
        {
            NotifyRecipeUnlockedToast(LocalModel(), UnlockedId);
        }
        return;
    }
    // Fallback for legacy/unmatched replies when idle/preview
    if (Phase == ECookingPhase::PendingNetwork && PendingCookSerial == 0)
    {
        bLastSuccess = bSuccess;
        LastQuality = FMath::Clamp(QualityTier, 0, 2);
        LastMessage = Message;
        Phase = ECookingPhase::Complete;
    }
}

bool UColdSteelCookingSystem::RequestUnlockRecipe(FName RecipeId, FString& OutReason)
{
    const auto* R = FindRecipe(RecipeId);
    if (!R) { OutReason = TEXT("未知菜谱"); return false; }
    UWorld* World = GetWorld();
    if (World && World->GetNetMode() == NM_Client)
    {
        if (auto* PC = World->GetFirstPlayerController())
        {
            if (auto* PS = PC->GetPlayerState<AColdSteelPlayerState>())
            {
                const uint32 UnlockSerial = ++PS->CookingInputSerial;
                if (PendingUnlockRecipes.Num() >= 16) PendingUnlockRecipes.Empty();
                PendingUnlockRecipes.Add(UnlockSerial, RecipeId);
                PS->ServerUnlockCookingRecipe(BoundStation.Get(), RecipeId, UnlockSerial);
                OutReason = TEXT("已向主机提交菜谱解锁请求…");
                LastMessage = OutReason;
                bLastSuccess = true;
                return true;
            }
        }
        OutReason = TEXT("联机状态未就绪");
        LastMessage = OutReason;
        bLastSuccess = false;
        return false;
    }
    UColdSteelStatusModel* Model = LocalModel();
    const bool bWasAlreadyUnlocked = IsRecipeUnlocked(Model, RecipeId);
    const bool bOk = ExecuteAuthoritativeUnlock(Model, RecipeId, OutReason);
    if (bOk && !bWasAlreadyUnlocked)
    {
        NotifyRecipeUnlockedToast(Model, RecipeId);
    }
    LastMessage = OutReason;
    bLastSuccess = bOk;
    return bOk;
}

bool UColdSteelCookingSystem::ExecuteAuthoritativeUnlock(UColdSteelStatusModel* Operator, FName RecipeId, FString& OutMessage) const
{
    const auto* R = FindRecipe(RecipeId);
    if (!Operator || !R) { OutMessage = TEXT("菜谱或档案未就绪"); return false; }
    if (IsRecipeUnlocked(Operator, RecipeId)) { OutMessage = TEXT("该菜谱已解锁"); return true; }
    const int32 Lv = ChefLevelFor(Operator);
    if (Lv < R->RequiredChefLevel && !UDevelopmentTuningSubsystem::IsFreeCrafting(Operator))
    {
        OutMessage = FString::Printf(TEXT("厨艺等级不足：需厨艺 Lv.%d（当前 Lv.%d）"), R->RequiredChefLevel, Lv);
        return false;
    }
    Operator->SyncRuntime();
    auto P = Operator->Snapshot();
    const bool bFree = UDevelopmentTuningSubsystem::IsFreeCrafting(Operator);
    if (!bFree && P.Souls < R->UnlockCostSouls)
    {
        OutMessage = FString::Printf(TEXT("灵魂不足：解锁需 %d 灵魂"), R->UnlockCostSouls);
        return false;
    }
    if (!bFree && R->UnlockCostSouls > 0)
    {
        if (!ColdSteelCurrency::Debit(P, R->UnlockCostSouls))
        {
            OutMessage = FString::Printf(TEXT("灵魂不足：解锁需 %d 灵魂"), R->UnlockCostSouls);
            return false;
        }
        if (Operator->IsNetShadowProfile())
        {
            if (R->UnlockCostSouls > ColdSteelCurrency::MaxSouls - P.ServerSoulDebits)
            {
                OutMessage = TEXT("灵魂扣款超出上限");
                return false;
            }
            P.ServerSoulDebits += R->UnlockCostSouls;
        }
    }
    P.UnlockedCookingRecipes.AddUnique(RecipeId);
    FString GuestSlot;
    if (Operator->IsNetShadowProfile())
    {
        const auto* Pawn = Operator->RuntimePawn();
        const auto* OwnerPS = Pawn ? Pawn->GetPlayerState<AColdSteelPlayerState>() : nullptr;
        GuestSlot = OwnerPS ? OwnerPS->CampfireGuestSlot() : FString();
    }
    if (!Operator->CommitWorkshopCheckpoint(MoveTemp(P), GuestSlot))
    {
        OutMessage = TEXT("保存菜谱解锁失败");
        return false;
    }
    OutMessage = FString::Printf(TEXT("已解锁菜谱「%s」！"), *R->Name);
    return true;
}

bool UColdSteelCookingSystem::ExecuteAuthoritativeCook(UColdSteelStatusModel* Operator, FName RecipeId, int32 InFinalScore,
    int32& OutQualityTier, int32& OutNewXp, FString& OutMessage, const AActor* Station) const
{
    OutQualityTier = 0;
    OutNewXp = Operator ? ChefXpFor(Operator) : 0;
    const auto* R = FindRecipe(RecipeId);
    if (!Operator || !R) { OutMessage = TEXT("菜谱或操作者档案无效"); return false; }
    const bool bFree = UDevelopmentTuningSubsystem::IsFreeCrafting(Operator);
    if (!bFree && !ChefApprenticeship::HasLearnedCookingSkill(Operator->ProfileView()))
    {
        OutMessage = TEXT("请先向酒馆主厨学习厨艺");
        return false;
    }
    if (!IsRecipeUnlocked(Operator, RecipeId))
    {
        OutMessage = FString::Printf(TEXT("菜谱「%s」尚未解锁"), *R->Name);
        return false;
    }

    const int32 ClampedScore = FMath::Clamp(InFinalScore, 0, 100);
    const int32 Tier = QualityTierForScore(ClampedScore);

    Operator->SyncRuntime();
    auto P = Operator->Snapshot();
    const bool bIncludeWarehouse = Station
        ? IsLocationInTownSupplyZone(Station->GetWorld(), Station->GetActorLocation(), Station)
        : CanUseWarehouseSupply();
    const UObject* ClockCtx = Station ? static_cast<const UObject*>(Station)
        : (Operator->GetWorld() ? static_cast<const UObject*>(Operator) : static_cast<const UObject*>(this));
    const auto Clock = ColdSteelFood::Clock(ClockCtx);
    if (!bFree)
    {
        for (const auto& In : R->Inputs)
        {
            if (!DeductFreshCookingInput(P, In, Clock, bIncludeWarehouse))
            {
                OutMessage = bIncludeWarehouse
                    ? TEXT("新鲜食材或调料不足（已检测背包与主仓库，原库存已保留）")
                    : TEXT("新鲜食材或调料不足（城外仅检测背包，原库存已保留）");
                return false;
            }
        }
    }

    for (int32 C = 0; C < R->OutputCount; ++C)
    {
        FColdSteelItem Dish = Operator->CreateItem(R->Output, 1);
        if (Dish.Data.IsEmpty())
        {
            OutMessage = TEXT("成品菜肴数据未在目录登记");
            return false;
        }
        ApplyDishQualityMetadata(Dish, Tier, Rules);
        if (ColdSteelFood::LifetimeDays(Dish) > 0. && Clock.Id.IsValid())
            ColdSteelFood::Stamp(Dish, Clock);
        if (!ColdSteelInventory::Insert(P.Items, MoveTemp(Dish)))
        {
            OutMessage = TEXT("背包空间不足，请清理后再起锅（食材已保留）");
            return false;
        }
    }

    const int32 XpGain = Rules.XpPerQuality[FMath::Clamp(Tier, 0, 2)];
    const FColdSteelSkillDefinition& CookDef = Operator->DevelopmentSkillDefinition(TEXT("cooking"));
    P.LearnedSkills.AddUnique(TEXT("cooking"));
    auto& CookProg = P.Skills.FindOrAdd(TEXT("cooking"));
    CookProg.Level = FMath::Clamp(CookProg.Level, 1, CookDef.MaxLevel);
    const int32 BeforeLv = CookProg.Level;
    ColdSteelSkills::AddExperience(P, CookDef, XpGain);
    P.CookingXp = 0;
    const auto& AfterProg = P.Skills.FindChecked(TEXT("cooking"));
    OutNewXp = AfterProg.Experience;
    OutQualityTier = Tier;

    const ChefApprenticeship::EStage BeforeChefStage = ChefApprenticeship::Stage(P);
    ChefApprenticeship::RecordDishCooked(P, R->Method, RecipeId);
    const ChefApprenticeship::EStage AfterChefStage = ChefApprenticeship::Stage(P);

    FString GuestSlot;
    if (Operator->IsNetShadowProfile())
    {
        ++P.CampfireInventoryRevision;
        const auto* Pawn = Operator->RuntimePawn();
        const auto* OwnerPS = Pawn ? Pawn->GetPlayerState<AColdSteelPlayerState>() : nullptr;
        GuestSlot = OwnerPS ? OwnerPS->CampfireGuestSlot() : FString();
    }

    if (!Operator->CommitWorkshopCheckpoint(MoveTemp(P), GuestSlot))
    {
        OutMessage = TEXT("保存烹饪结果失败");
        return false;
    }

    if (AfterProg.Level > BeforeLv)
    {
        OutMessage = FString::Printf(TEXT("起锅成功！「%s（%s）」已入袋 · 评分 %d 分 · 厨艺 +%d XP（升至 Lv.%d！）"),
            *R->Name, QualityTierName(Tier), ClampedScore, XpGain, AfterProg.Level);
    }
    else if (AfterProg.Level >= CookDef.MaxLevel)
    {
        OutMessage = FString::Printf(TEXT("起锅成功！「%s（%s）」已入袋 · 评分 %d 分 · 厨艺已满级"),
            *R->Name, QualityTierName(Tier), ClampedScore);
    }
    else
    {
        OutMessage = FString::Printf(TEXT("起锅成功！「%s（%s）」已入袋 · 评分 %d 分 · 厨艺 +%d XP"),
            *R->Name, QualityTierName(Tier), ClampedScore, XpGain);
    }

    if (AfterChefStage != BeforeChefStage)
    {
        if (AfterChefStage == ChefApprenticeship::EStage::ReadyToClaim)
        {
            OutMessage += TEXT("  ·  【厨艺修炼达标】爆炒与炖煮均已完成，快回酒馆主厨处领取《主厨手记》！");
        }
        else if (AfterChefStage == ChefApprenticeship::EStage::StirFryDone)
        {
            OutMessage += TEXT("  ·  【厨艺修炼进度 1/2】爆炒考核已达成！下一步请切换「蔬菜肉汤」完成炖煮考核。");
        }
        else if (AfterChefStage == ChefApprenticeship::EStage::SimmerDone)
        {
            OutMessage += TEXT("  ·  【厨艺修炼进度 1/2】炖煮考核已达成！下一步请切换「西红柿炒鸡蛋」完成爆炒考核。");
        }
    }
    return true;
}
