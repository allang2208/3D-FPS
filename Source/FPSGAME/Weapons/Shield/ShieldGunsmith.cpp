#include "../GunsmithSystem.h"
#include "../GunsmithOptionText.h"
#include "ModularShieldVisual.h"
#include "../../UI/ColdSteelStatusModel.h"
#include "Engine/GameInstance.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"

/**
 * 副手盾牌改造目录（Content/ColdSteelData/shield-gunsmith.json）。
 *
 * 在铁匠改造台（EGunsmithWorkbenchMode::Blacksmith）进行改装，
 * 当前小圆盾开放四个独立拆模槽位：盾芯（boss）、盾牌包边（rim）、绑带护手（grip_strap）、木面材质（wood_material）。
 * 存档与联机复用统一的 gunsmith_parts / gunsmith_unlocked 结构。
 */
void UGunsmithSystem::LoadShieldCatalog()
{
    ColdSteelModularShield::ResetCatalogCache();
    ShieldWeapons.Reset();
    ShieldSlotKeys.Reset();
    ShieldCategoryNames.Reset();
    ShieldDefaultNames.Reset();

    FString Text;
    TSharedPtr<FJsonObject> Root;
    if (!FFileHelper::LoadFileToString(Text, *(FPaths::ProjectContentDir() / TEXT("ColdSteelData/shield-gunsmith.json")))
        || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root) || !Root)
    {
        UE_LOG(LogTemp, Error, TEXT("Shield gunsmith catalog unavailable"));
        return;
    }

    auto* Profile = GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    if (!Profile) return;

    TMap<FString, TArray<FGunsmithOption>> FactoryOptions;
    for (const auto& Value : Root->GetArrayField(TEXT("columns")))
    {
        const auto Column = Value->AsObject();
        if (!Column) continue;
        const FString Key = Column->GetStringField(TEXT("key"));
        ShieldSlotKeys.Add(Key);
        ShieldCategoryNames.Add(Column->GetStringField(TEXT("name")));

        FGunsmithOption Factory;
        Factory.Id = TEXT("false");
        Factory.Name = Column->GetStringField(TEXT("default"));
        Factory.Description = Column->GetStringField(TEXT("description"));
        ShieldDefaultNames.Add(Factory.Name);
        FactoryOptions.Add(Key, { Factory });

        const TArray<TSharedPtr<FJsonValue>>* Options = nullptr;
        if (Column->TryGetArrayField(TEXT("options"), Options))
        {
            for (const auto& Entry : *Options)
            {
                const auto Data = Entry->AsObject();
                if (!Data) continue;
                FGunsmithOption Part;
                Part.Id = Data->GetStringField(TEXT("id"));
                Part.Name = Data->GetStringField(TEXT("name"));
                Part.Description = Data->GetStringField(TEXT("description"));
                Data->TryGetStringField(TEXT("appearance"), Part.Appearance);
                Part.ReadSpecialEffects(Data);

                const TArray<TSharedPtr<FJsonValue>>* Compatible = nullptr;
                if (Data->TryGetArrayField(TEXT("weapons"), Compatible))
                    for (const auto& Id : *Compatible) Part.CompatibleWeapons.Add(Id->AsString());

                const TArray<TSharedPtr<FJsonValue>>* Effects = nullptr;
                if (Data->TryGetArrayField(TEXT("effects"), Effects))
                    for (const auto& Effect : *Effects)
                        Part.Effects.Emplace(Effect->AsObject()->GetStringField(TEXT("text")),
                            int32(Effect->AsObject()->GetNumberField(TEXT("benefit"))));

                const TSharedPtr<FJsonObject>* Stats = nullptr;
                if (Data->TryGetObjectField(TEXT("stats"), Stats) && Stats && (*Stats).IsValid())
                {
                    (*Stats)->TryGetNumberField(TEXT("physical_defense_mult"), Part.Shield.PhysicalDefense);
                    (*Stats)->TryGetNumberField(TEXT("physical_defense_add"), Part.Shield.PhysicalDefenseAdd);
                    (*Stats)->TryGetNumberField(TEXT("magic_defense_mult"), Part.Shield.MagicDefense);
                    (*Stats)->TryGetNumberField(TEXT("magic_defense_add"), Part.Shield.MagicDefenseAdd);
                    (*Stats)->TryGetNumberField(TEXT("guard_stamina_mult"), Part.Shield.GuardStamina);
                    (*Stats)->TryGetNumberField(TEXT("parry_window_mult"), Part.Shield.ParryWindow);
                    (*Stats)->TryGetNumberField(TEXT("parry_stun_mult"), Part.Shield.ParryStun);
                    (*Stats)->TryGetNumberField(TEXT("block_reduction_add"), Part.Shield.BlockReductionAdd);
                    (*Stats)->TryGetNumberField(TEXT("shield_skill_damage_mult"), Part.Shield.SkillDamage);
                    (*Stats)->TryGetNumberField(TEXT("non_throw_shield_skill_damage_mult"), Part.Shield.NonThrowSkillDamage);
                    (*Stats)->TryGetNumberField(TEXT("shield_bash_knockback_mult"), Part.Shield.BashKnockback);
                    (*Stats)->TryGetNumberField(TEXT("shield_skill_cooldown_mult"), Part.Shield.SkillCooldown);
                    (*Stats)->TryGetNumberField(TEXT("shield_slam_damage_mult"), Part.Shield.SlamDamage);
                    (*Stats)->TryGetNumberField(TEXT("shield_slam_bleed_chance"), Part.Shield.SlamBleedChance);
                    (*Stats)->TryGetNumberField(TEXT("shield_slam_bleed_seconds"), Part.Shield.SlamBleedSeconds);
                    double BleedStacks = 0.;
                    if ((*Stats)->TryGetNumberField(TEXT("shield_slam_bleed_stacks"), BleedStacks))
                        Part.Shield.SlamBleedStacks = FMath::Max(0, FMath::RoundToInt(BleedStacks));
                    (*Stats)->TryGetNumberField(TEXT("shield_throw_damage_mult"), Part.Shield.ThrowDamage);
                    (*Stats)->TryGetNumberField(TEXT("shield_throw_bleed_chance"), Part.Shield.ThrowBleedChance);
                    (*Stats)->TryGetNumberField(TEXT("shield_throw_bleed_seconds"), Part.Shield.ThrowBleedSeconds);
                    double ThrowBleedStacks = 0.;
                    if ((*Stats)->TryGetNumberField(TEXT("shield_throw_bleed_stacks"), ThrowBleedStacks))
                        Part.Shield.ThrowBleedStacks = FMath::Max(0, FMath::RoundToInt(ThrowBleedStacks));
                    (*Stats)->TryGetNumberField(TEXT("shield_bash_bleed_chance"), Part.Shield.BashBleedChance);
                    (*Stats)->TryGetNumberField(TEXT("shield_bash_bleed_seconds"), Part.Shield.BashBleedSeconds);
                    double BashBleedStacks = 0.;
                    if ((*Stats)->TryGetNumberField(TEXT("shield_bash_bleed_stacks"), BashBleedStacks))
                        Part.Shield.BashBleedStacks = FMath::Max(0, FMath::RoundToInt(BashBleedStacks));
                    (*Stats)->TryGetNumberField(TEXT("guard_melee_reflect_ratio"), Part.Shield.GuardMeleeReflectRatio);
                    (*Stats)->TryGetNumberField(TEXT("action_stamina_mult"), Part.Shield.ActionStamina);
                    (*Stats)->TryGetNumberField(TEXT("martial_cooldown_mult"), Part.Shield.MartialCooldown);
                    (*Stats)->TryGetNumberField(TEXT("ranged_damage_reduction"), Part.Shield.RangedDamageReduction);
                    (*Stats)->TryGetNumberField(TEXT("physical_damage_reduction"), Part.Shield.PhysicalDamageReduction);
                    (*Stats)->TryGetNumberField(TEXT("magic_damage_reduction"), Part.Shield.MagicDamageReduction);
                    (*Stats)->TryGetNumberField(TEXT("guard_ranged_stamina_mult"), Part.Shield.GuardRangedStamina);
                    (*Stats)->TryGetNumberField(TEXT("guard_magic_stamina_mult"), Part.Shield.GuardMagicStamina);
                    (*Stats)->TryGetNumberField(TEXT("guard_move_speed_mult"), Part.Shield.GuardMoveSpeed);
                    (*Stats)->TryGetNumberField(TEXT("guard_raise_speed_mult"), Part.Shield.GuardRaiseSpeed);
                    (*Stats)->TryGetNumberField(TEXT("shield_throw_cooldown_mult"), Part.Shield.ShieldThrowCooldown);
                    (*Stats)->TryGetNumberField(TEXT("firearm_recoil_mult"), Part.Shield.FirearmRecoil);
                    (*Stats)->TryGetNumberField(TEXT("firearm_stability_bonus"), Part.Shield.FirearmStabilityBonus);
                    (*Stats)->TryGetNumberField(TEXT("firearm_reload_speed_mult"), Part.Shield.FirearmReloadSpeed);
                    (*Stats)->TryGetBoolField(TEXT("notched_rim_ads_cradle"), Part.Shield.bNotchedRim);
                }

                ColdSteelGunsmithText::NormalizeOption(Part, ColdSteelGunsmithText::EOptionDomain::Shield);
                FactoryOptions.FindChecked(Key).Add(MoveTemp(Part));
            }
        }
    }

    for (const auto& Value : Root->GetArrayField(TEXT("weapons")))
    {
        const TSharedPtr<FJsonObject> Entry = Value->AsObject();
        if (!Entry) continue;
        const FString Id = Entry->GetStringField(TEXT("id"));
        const auto Item = Profile->CreateItem(Id);
        if (!ColdSteelInventory::IsShield(Item)) continue;

        FGunsmithWeapon Weapon;
        Weapon.Id = Id;
        Weapon.Model = TEXT("shield");
        Weapon.Name = ColdSteelInventory::Text(Item, TEXT("name"));
        Weapon.Allowed = ShieldSlotKeys;
        Weapon.Options = FactoryOptions;
        Weapon.Source = Entry;
        for (auto& Column : Weapon.Options)
        {
            Column.Value.RemoveAll([&](const FGunsmithOption& Part)
            {
                return !Part.CompatibleWeapons.IsEmpty() && !Part.CompatibleWeapons.Contains(Id);
            });
        }
        Weapon.Base.Damage = 0;
        Weapon.Base.Interval = 0;
        Weapon.Base.Range = 0;
        Weapon.Base.ADS = Weapon.Base.Reload = Weapon.Base.EmptyReload = Weapon.Base.Speed = 0;
        Weapon.Base.Recoil = Weapon.Base.Shake = Weapon.Base.Spread = 0;
        Weapon.Base.Capacity = 0;
        ShieldWeapons.Add(Id, MoveTemp(Weapon));
    }
}
