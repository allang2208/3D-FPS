#include "GunsmithSystem.h"
#include "GunsmithOptionText.h"
#include "M249WeaponAssets.h"
#include "FrostSwordRunes.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Engine/GameInstance.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"

namespace
{
struct FWarhammerColumns {TArray<FString> Slots,Names,Defaults;};
TMap<FString,FWarhammerColumns>& WarhammerColumns(){static TMap<FString,FWarhammerColumns> Columns;return Columns;}
}

const TArray<FString>& UGunsmithSystem::Slots(const FString& Definition) const
{
    if(Definition==M249WeaponAssets::Definition)return M249WeaponAssets::FactorySlots();
    if(const auto* Columns=WarhammerColumns().Find(Definition))return Columns->Slots;
    return Definition==TEXT("ue_rsh12")?RSHSlotKeys:IsStaff(Definition)?StaffSlotKeys:IsBow(Definition)?BowSlotKeys:IsTool(Definition)?ToolSlotKeys:IsShield(Definition)?ShieldSlotKeys:IsMelee(Definition)?MeleeSlotKeys:SlotKeys;
}
const TArray<FString>& UGunsmithSystem::Categories(const FString& Definition) const
{
    if(Definition==M249WeaponAssets::Definition)return M249WeaponAssets::FactoryCategories();
    if(const auto* Columns=WarhammerColumns().Find(Definition))return Columns->Names;
    return Definition==TEXT("ue_rsh12")?RSHCategoryNames:IsStaff(Definition)?StaffCategoryNames:IsBow(Definition)?BowCategoryNames:IsTool(Definition)?ToolCategoryNames:IsShield(Definition)?ShieldCategoryNames:IsMelee(Definition)?MeleeCategoryNames:CategoryNames;
}
const TArray<FString>& UGunsmithSystem::Defaults(const FString& Definition) const
{
    if(Definition==M249WeaponAssets::Definition)return M249WeaponAssets::FactoryDefaults();
    if(const auto* Columns=WarhammerColumns().Find(Definition))return Columns->Defaults;
    return Definition==TEXT("ue_rsh12")?RSHDefaultNames:IsStaff(Definition)?StaffDefaultNames:IsBow(Definition)?BowDefaultNames:IsTool(Definition)?ToolDefaultNames:IsShield(Definition)?ShieldDefaultNames:IsMelee(Definition)?MeleeDefaultNames:DefaultNames;
}

void UGunsmithSystem::LoadWarhammerCatalog()
{
    WarhammerColumns().Reset();
    for(const TCHAR* CatalogFile:{TEXT("warhammer-gunsmith.json"),TEXT("runebound-warhammer-gunsmith.json"),TEXT("thunder-god-hammer-gunsmith.json"),TEXT("kukri-gunsmith.json"),TEXT("tactical-hatchet-gunsmith.json"),TEXT("crystal-dagger-gunsmith.json")})
    {
    FString Text;TSharedPtr<FJsonObject> Root;
    if(!FFileHelper::LoadFileToString(Text,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData")/CatalogFile))||
        !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text),Root)||!Root)continue;
    auto* Profile=GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();if(!Profile)return;
    const auto Item=Profile->CreateItem(Root->GetStringField(TEXT("weapon")));
    const bool Kukri=ColdSteelInventory::UsesKukriMoveset(Item);
    if(!Kukri&&!ColdSteelInventory::IsTwoHandedBlunt(Item))continue;
    FGunsmithWeapon Weapon;Weapon.Id=Item.Definition;Weapon.Model=Kukri?TEXT("kukri"):TEXT("two_handed_blunt");
    Weapon.Name=ColdSteelInventory::Text(Item,TEXT("name"));Weapon.Source=Root;
    Weapon.Base.Damage=ColdSteelInventory::Number(Item,TEXT("melee_damage"));
    Weapon.Base.Interval=ColdSteelInventory::Number(Item,Kukri?TEXT("attack_seconds"):TEXT("swing_seconds"));
    Weapon.Base.Range=ColdSteelInventory::Number(Item,Kukri?TEXT("melee_reach_cm"):TEXT("combat_reach_cm"))/100.;
    auto& Columns=WarhammerColumns().FindOrAdd(Item.Definition);Columns={};
    for(const auto& Value:Root->GetArrayField(TEXT("columns")))
    {
        const auto Column=Value->AsObject();const FString Key=Column->GetStringField(TEXT("key"));
        Weapon.Allowed.Add(Key);Columns.Slots.Add(Key);Columns.Names.Add(Column->GetStringField(TEXT("name")));
        FGunsmithOption Factory;Factory.Id=TEXT("false");Factory.Name=Column->GetStringField(TEXT("default"));
        Factory.Description=Column->GetStringField(TEXT("description"));
        Columns.Defaults.Add(Factory.Name);Weapon.Options.Add(Key,{Factory});
        FString LibraryFile;const TArray<TSharedPtr<FJsonValue>>* Options=nullptr;
        TArray<TSharedPtr<FJsonValue>> AllOptions;
        TSet<FString> Excluded;
        const TArray<TSharedPtr<FJsonValue>>* ExcludedValues=nullptr;
        if(Column->TryGetArrayField(TEXT("excluded_options"),ExcludedValues))
            for(const auto& Id:*ExcludedValues)Excluded.Add(Id->AsString());
        TSharedPtr<FJsonObject> Library;
        if(Column->TryGetArrayField(TEXT("options"),Options))AllOptions.Append(*Options);
        if(Column->TryGetStringField(TEXT("options_library"),LibraryFile))
        {
            FString LibraryText;
            if(FFileHelper::LoadFileToString(LibraryText,*(FPaths::ProjectContentDir()/TEXT("ColdSteelData")/LibraryFile))&&
                FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(LibraryText),Library)&&Library)
            {
                FString SourceColumn;
                if(Column->TryGetStringField(TEXT("options_column"),SourceColumn))
                {
                    const TArray<TSharedPtr<FJsonValue>>* LibraryColumns=nullptr;
                    if(Library->TryGetArrayField(TEXT("columns"),LibraryColumns))
                        for(const auto& Entry:*LibraryColumns)
                            if(const auto Source=Entry->AsObject();Source&&Source->GetStringField(TEXT("key"))==SourceColumn)
                                if(Source->TryGetArrayField(TEXT("options"),Options))AllOptions.Append(*Options);
                }
                else if(Library->TryGetArrayField(TEXT("options"),Options))AllOptions.Append(*Options);
            }
        }
        const TSharedPtr<FJsonObject>* CopyOverrides=nullptr;
        Column->TryGetObjectField(TEXT("option_copy"),CopyOverrides);
        for(const auto& OptionValue:AllOptions)
        {
            auto Data=OptionValue->AsObject();if(!Data)continue;
            const TSharedPtr<FJsonObject>* Copy=nullptr;
            if(CopyOverrides&&(*CopyOverrides)->TryGetObjectField(Data->GetStringField(TEXT("id")),Copy))
            {
                // A host can localize shared prose while keeping the source stats and compatibility.
                Data=MakeShared<FJsonObject>(*Data);
                for(const TCHAR* KeyName:{TEXT("description"),TEXT("effects"),TEXT("special_effects")})
                    if(const auto* Field=(*Copy)->Values.Find(KeyName))Data->SetField(KeyName,*Field);
            }
            if(Excluded.Contains(Data->GetStringField(TEXT("id"))))continue;
            const TArray<TSharedPtr<FJsonValue>>* Compatible=nullptr;
            if(Key==TEXT("blade_material")&&Data->TryGetArrayField(TEXT("weapons"),Compatible)&&!Compatible->IsEmpty()&&
                !Compatible->ContainsByPredicate([&](const auto& Id){return Id->AsString()==Item.Definition;}))continue;
            if(Key==TEXT("rune")&&!ColdSteelFrostRunes::IsWarhammerRune(Item.Definition,Data->GetStringField(TEXT("id"))))continue;
            FGunsmithOption Part;Part.Id=Data->GetStringField(TEXT("id"));Part.Name=Data->GetStringField(TEXT("name"));
            Part.Description=Data->GetStringField(TEXT("description"));Data->TryGetStringField(TEXT("appearance"),Part.Appearance);
            if(Key==TEXT("blade_material"))
            {
                Part.Description=Part.Description.Replace(TEXT("刃面"),TEXT("锤面")).Replace(TEXT("剑面"),TEXT("锤面")).Replace(TEXT("刃口"),TEXT("锤缘"));
                if(Part.Appearance.IsEmpty())Part.Appearance=Part.Description;
            }
            Part.ReadSpecialEffects(Data);
            const TArray<TSharedPtr<FJsonValue>>* Effects=nullptr;
            if(Data->TryGetArrayField(TEXT("effects"),Effects))for(const auto& Effect:*Effects)
                Part.Effects.Emplace(Effect->AsObject()->GetStringField(TEXT("text")),int32(Effect->AsObject()->GetNumberField(TEXT("benefit"))));
            const TSharedPtr<FJsonObject>* Stats=nullptr;
            if(Data->TryGetObjectField(TEXT("stats"),Stats))
            {
                (*Stats)->TryGetNumberField(TEXT("physical_damage_mult"),Part.Melee.PhysicalDamage);
                (*Stats)->TryGetNumberField(TEXT("physical_attack_add"),Part.Melee.PhysicalAttackAdd);
                (*Stats)->TryGetNumberField(TEXT("attack_speed_mult"),Part.Melee.AttackSpeed);
                (*Stats)->TryGetNumberField(TEXT("range_mult"),Part.Melee.Range);
                (*Stats)->TryGetNumberField(TEXT("stamina_mult"),Part.Melee.Stamina);
                (*Stats)->TryGetNumberField(TEXT("normal_attack_stamina_mult"),Part.Melee.NormalAttackStamina);
                (*Stats)->TryGetNumberField(TEXT("kill_stamina_max_ratio"),Part.Melee.KillStaminaMaxRatio);
                (*Stats)->TryGetNumberField(TEXT("critical_chance_add"),Part.Melee.CriticalChanceAdd);
                (*Stats)->TryGetNumberField(TEXT("melee_critical_chance_add"),Part.Melee.MeleeCriticalChanceAdd);
                (*Stats)->TryGetNumberField(TEXT("melee_critical_damage_bonus"),Part.Melee.MeleeCriticalDamageBonus);
                (*Stats)->TryGetNumberField(TEXT("block_stamina_mult"),Part.Melee.BlockStamina);
                (*Stats)->TryGetNumberField(TEXT("toughness_damage_mult"),Part.Melee.ToughnessDamage);
                (*Stats)->TryGetNumberField(TEXT("melee_hit_bleed_stacks"),Part.Melee.MeleeHitBleedStacks);
                (*Stats)->TryGetNumberField(TEXT("physical_armor_penetration"),Part.Melee.PhysicalArmorPenetration);
                (*Stats)->TryGetNumberField(TEXT("heavy_charge_speed_bonus"),Part.Melee.HeavyChargeSpeedBonus);
                (*Stats)->TryGetNumberField(TEXT("heavy_release_stamina_mult"),Part.Melee.HeavyReleaseStamina);
                (*Stats)->TryGetNumberField(TEXT("heavy_damage_mult"),Part.Melee.HeavyDamage);
                (*Stats)->TryGetNumberField(TEXT("heavy_toughness_mult"),Part.Melee.HeavyToughness);
                (*Stats)->TryGetNumberField(TEXT("quick_combat_damage_add"),Part.Melee.QuickCombatDamageAdd);
                (*Stats)->TryGetBoolField(TEXT("quick_combat_aoe"),Part.Melee.bQuickCombatAOE);
                (*Stats)->TryGetBoolField(TEXT("quick_combat_weapon_damage"),Part.Melee.bQuickCombatUsesWeaponDamage);
                (*Stats)->TryGetNumberField(TEXT("quick_combat_knockback_mult"),Part.Melee.QuickCombatKnockback);
                (*Stats)->TryGetNumberField(TEXT("quick_combat_toughness_mult"),Part.Melee.QuickCombatToughness);
                (*Stats)->TryGetNumberField(TEXT("skill_cooldown_mult"),Part.Melee.SkillCooldown);
                (*Stats)->TryGetNumberField(TEXT("martial_cooldown_mult"),Part.Melee.MartialCooldown);
                (*Stats)->TryGetNumberField(TEXT("martial_damage_mult"),Part.Melee.MartialDamage);
                (*Stats)->TryGetNumberField(TEXT("magic_cooldown_mult"),Part.Melee.MagicCooldown);
                (*Stats)->TryGetNumberField(TEXT("magic_damage_mult"),Part.Melee.MagicDamage);
                (*Stats)->TryGetNumberField(TEXT("rune_intelligence"),Part.Melee.RuneIntelligence);
                (*Stats)->TryGetNumberField(TEXT("rune_wisdom"),Part.Melee.RuneWisdom);
                (*Stats)->TryGetNumberField(TEXT("rune_vulnerability"),Part.Melee.RuneVulnerability);
                (*Stats)->TryGetNumberField(TEXT("rune_vulnerability_seconds"),Part.Melee.RuneVulnerabilitySeconds);
            }
            if(Key==TEXT("rune"))
            {
                const auto Adapt=[](const FString& Text)
                {
                    return Text.Replace(TEXT("（普攻、连段、重击、旋风、冲刺及未来的剑刃攻击）"),TEXT("（普攻、连段、重击与冲刺砸地）"))
                        .Replace(TEXT("剑刃攻击"),TEXT("战锤攻击")).Replace(TEXT("沿剑脊收束"),TEXT("沿锤身收束"))
                        .Replace(TEXT("向剑尖掠过"),TEXT("沿锤座掠过")).Replace(TEXT("沿剑刃"),TEXT("沿锤身"))
                        .Replace(TEXT("沿刃面"),TEXT("沿锤面"));
                };
                Part.Description=Adapt(Part.Description);
                Part.Appearance=Adapt(Part.Appearance);
                for(auto& Effect:Part.Effects)Effect.Key=Adapt(Effect.Key);
                for(auto& Effect:Part.SpecialEffects)Effect=Adapt(Effect);
            }
            ColdSteelGunsmithText::NormalizeOption(Part,ColdSteelGunsmithText::EOptionDomain::Melee);
            Weapon.Options.FindChecked(Key).Add(MoveTemp(Part));
        }
    }
    // Common paired heads retain one ID/stat source across compatible hammer hosts.
    MeleeWeapons.Add(Item.Definition,MoveTemp(Weapon));
    }
}
