#include "ColdSteelHUDWidget.h"
#include "../Weapons/ShieldStats.h"
#include "ColdSteelDetailRow.h"
#include "ColdSteelEnhancementSystem.h"
#include "ColdSteelMagicReadout.h"
#include "ColdSteelQuestJournal.h"
#include "ColdSteelResourceMeter.h"
#include "ColdSteelScrollBar.h"
#include "ColdSteelSkillPage.h"
#include "ColdSteelSkillTreeScreen.h"
#include "ColdSteelStatusModel.h"
#include "../Combat/PriestessGuardArmor.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelVitalsSlate.h"
#include "ColdSteelWorldInteraction.h"
#include "../Combat/CombatItemFormula.h"
#include "../FPSGAMECharacter.h"
#include "../FPSWeatherManager.h"
#include "../Monsters/FPSCombatHealthComponent.h"
#include "../Production/ProductionToolStats.h"
#include "../Skills/FPSIceArmorComponent.h"
#include "../Survival/FPSSurvivalComponent.h"
#include "../Weapons/Bow/BowStats.h"
#include "../Weapons/Bow/BowWeaponComponent.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Weapons/Unarmed/UnarmedPunchTuning.h"
#include "../Weapons/WeaponStatEvaluation.h"
#include "../Weapons/HK416SilentHunterPulseComponent.h"
#include "../WorldGeneration/NewPlayerTutorialSubsystem.h"
#include "Blueprint/WidgetBlueprintLibrary.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/GridPanel.h"
#include "Components/GridSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/NativeWidgetHost.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/UniformGridPanel.h"
#include "Components/UniformGridSlot.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Engine/GameInstance.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformTime.h"
#include "InputCoreTypes.h"
#include "UObject/UnrealType.h"

namespace
{
    float ReadFloatProp(const UObject* Object, const TCHAR* Key, float Fallback = 0.f)
    {
        const auto* Field = Object ? FindFProperty<FFloatProperty>(Object->GetClass(), Key) : nullptr;
        return Field ? Field->GetPropertyValue_InContainer(Object) : Fallback;
    }

    FString FormatCommaInt(int64 Value)
    {
        const bool bNeg = Value < 0;
        FString Raw = FString::Printf(TEXT("%lld"), bNeg ? -Value : Value);
        FString Out;
        const int32 Len = Raw.Len();
        for (int32 I = 0; I < Len; ++I)
        {
            if (I > 0 && ((Len - I) % 3) == 0) Out += TEXT(",");
            Out += Raw[I];
        }
        return bNeg ? (TEXT("-") + Out) : Out;
    }

    FString ResolveArmorSetDisplayName(const FString& SetId)
    {
        if (SetId == TEXT("ranger_field")) return TEXT("野行套装");
        if (SetId == TEXT("bandit_marksman")) return TEXT("荒原盗贼射手套");
        if (SetId == TEXT("steel_chainmail")) return TEXT("锁子甲套装");
        if (SetId == TEXT("priestess_guard")) return TEXT("密陵守卫重铠");
        if (SetId == TEXT("knight_plate")) return TEXT("骑士重板甲");
        if (SetId == TEXT("arcane_templar")) return TEXT("苍穹秘典重铠");
        if (SetId == TEXT("blue_mage")) return TEXT("法师套装");
        if (SetId == TEXT("archmage")) return TEXT("星曜大法师套装");
        if (SetId == TEXT("observatory_scholar")) return TEXT("观星秘学者套装");
        if (SetId == TEXT("st6_tactical")) return TEXT("ST6 战术套装");
        if (SetId == TEXT("modern_tactical")) return TEXT("现代战术套装");
        if (SetId == TEXT("heavy_tactical")) return TEXT("暗影重装战术套装");
        if (SetId == TEXT("workwear")) return TEXT("户外工作套装");
        return SetId;
    }

    struct FArmorSetSummary
    {
        FString SetId;
        FString DisplayName;
        int32 EquippedCount = 0;
        int32 TotalCount = 0;
        bool bComplete = false;
    };

    FArmorSetSummary InspectEquippedArmorSet(const UColdSteelStatusModel* Model)
    {
        FArmorSetSummary Out;
        if (!Model) return Out;
        TMap<FString, int32> EquippedPerSet;
        for (const FColdSteelItem& Item : Model->Items())
        {
            if (Item.Place != 1) continue;
            const auto Data = CombatItemFormula::ReadOnly(Item);
            if (!Data) continue;
            FString SetId;
            if (Data->TryGetStringField(TEXT("armorSet"), SetId) && !SetId.IsEmpty())
            {
                if (SetId != TEXT("priestess_guard")) ++EquippedPerSet.FindOrAdd(SetId);
            }
        }
        if (const int32 GuardPieces = PriestessGuardArmor::Pieces(*Model))
            EquippedPerSet.Add(TEXT("priestess_guard"), GuardPieces);
        if (EquippedPerSet.IsEmpty()) return Out;

        const FString ActiveFull = Model->ArmorSet();
        if (!ActiveFull.IsEmpty() && EquippedPerSet.Contains(ActiveFull))
        {
            Out.SetId = ActiveFull;
            Out.EquippedCount = EquippedPerSet[ActiveFull];
            // ArmorSet() only checks the 3 core slots {1,7,13}; 5-piece sets (heavy_tactical,
            // modern_tactical, knight_plate, arcane_templar, blue_mage) must still require
            // EquippedCount >= TotalCount below before showing as complete.
        }
        else
        {
            for (const auto& Pair : EquippedPerSet)
            {
                if (Pair.Value > Out.EquippedCount)
                {
                    Out.SetId = Pair.Key;
                    Out.EquippedCount = Pair.Value;
                }
            }
        }
        Out.DisplayName = ResolveArmorSetDisplayName(Out.SetId);
        // Count catalog pieces belonging to this armorSet once and cache (catalog is immutable at runtime).
        static TMap<FString, int32> CachedSetTotals;
        int32 Total = 0;
        if (const int32* Cached = CachedSetTotals.Find(Out.SetId))
        {
            Total = *Cached;
        }
        else
        {
            for (const auto& DefPair : Model->ItemDefinitions())
            {
                if (DefPair.Value.Contains(Out.SetId))
                {
                    const FColdSteelItem Probe = Model->CreateItem(DefPair.Key, 1);
                    const auto Data = CombatItemFormula::ReadOnly(Probe);
                    FString CandidateSet;
                    if (Data && Data->TryGetStringField(TEXT("armorSet"), CandidateSet) && CandidateSet == Out.SetId)
                    {
                        ++Total;
                    }
                }
            }
            if (Total > 0) CachedSetTotals.Add(Out.SetId, Total);
        }
        Out.TotalCount = FMath::Max(Total, Out.EquippedCount);
        if (Out.TotalCount > 0 && Out.EquippedCount >= Out.TotalCount) Out.bComplete = true;
        return Out;
    }

    int32 DefenseMitigationPercentInt(float Def)
    {
        const float SafeDef = FMath::Max(0.f, Def);
        return FMath::Clamp(FMath::RoundToInt((SafeDef / (SafeDef + 60.f)) * 100.f), 0, 90);
    }
}


void UColdSteelHUDWidget::SetCharacterValue(const FString& Key, const FString& Value, bool bAvailable)
{
    if (auto* Row = CharacterRows.Find(Key))
    {
        if (*Row) (*Row)->SetValue(Value, bAvailable);
    }
}

void UColdSteelHUDWidget::RefreshStatusHeroAndSurvival(const AFPSGAMECharacter* Character)
{
    const float Scale = ColdSteelUI::PixelScale(this);
    if (StatusModel)
    {
        if (CharacterNameText) CharacterNameText->SetText(FText::FromString(StatusModel->CharacterName));
        if (CharacterClassText) CharacterClassText->SetText(FText::FromString(StatusModel->CharacterClass));
        if (CharacterLevelText) CharacterLevelText->SetText(FText::FromString(FString::FromInt(StatusModel->Level)));
        if (StatusSoulChipText)
        {
            StatusSoulChipText->SetText(FText::FromString(FString::Printf(TEXT("✦ 灵魂 %s"), *FormatCommaInt(StatusModel->SoulBalance()))));
        }

        const int32 AP = FMath::Max(0, StatusModel->AttributePoints);
        const bool bHasAP = AP > 0;
        const bool bAttrTutorial = UNewPlayerTutorialSubsystem::IsStatusTutorialActive(GetWorld()) && bHasAP;
        if (AttributePointsText)
        {
            AttributePointsText->SetText(FText::FromString(bHasAP ? FString::Printf(TEXT("+%d"), AP) : TEXT("0")));
            AttributePointsText->SetColorAndOpacity(bHasAP
                ? FLinearColor::FromSRGBColor(FColor(255, 241, 201, 255))
                : ColdSteelUI::TextSecondary);
        }
        if (StatusAttrPointsCaption)
        {
            StatusAttrPointsCaption->SetColorAndOpacity(bHasAP ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextSecondary);
        }
        if (StatusAttrPointsHint)
        {
            StatusAttrPointsHint->SetText(FText::FromString(bAttrTutorial ? TEXT("教程加点") : (bHasAP ? TEXT("可分配") : TEXT("已全分配"))));
            StatusAttrPointsHint->SetColorAndOpacity(bAttrTutorial ? ColdSteelUI::HUDGoldLight : (bHasAP ? ColdSteelUI::HUDGold : ColdSteelUI::TextTertiary));
        }
        if (StatusAttrPointsSurface && !bAttrTutorial)
        {
            const FLinearColor Fill = bHasAP
                ? FLinearColor::FromSRGBColor(FColor(58, 45, 21, 206))
                : FLinearColor::FromSRGBColor(FColor(20, 22, 26, 238));
            const FLinearColor Rim = bHasAP
                ? ColdSteelUI::HUDGold.CopyWithNewOpacity(0.84f)
                : ColdSteelUI::Border;
            StatusAttrPointsSurface->SetBrush(ColdSteelUI::RoundedBrush(Fill, 7.f / Scale, Rim, 1.f / Scale));
        }
        if (StatusAttrCardSurface && !bAttrTutorial)
        {
            StatusAttrCardSurface->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::StatusCard, ColdSteelUI::CardRadius / Scale,
                FLinearColor::FromSRGBColor(FColor(222, 222, 222, 40)), 1.f / Scale));
        }
        if (StatusAttrSectionPillText && StatusAttrSectionPillBorder)
        {
            StatusAttrSectionPillText->SetText(FText::FromString(bAttrTutorial
                ? FString::Printf(TEXT("✦ 教程：点击「+」加点 · 剩余 %d"), AP)
                : (bHasAP ? FString::Printf(TEXT("悬停查构成 · 可分配 +%d"), AP) : TEXT("悬停查构成"))));
            StatusAttrSectionPillText->SetColorAndOpacity(bAttrTutorial
                ? FLinearColor::FromSRGBColor(FColor(255, 241, 201, 255))
                : (bHasAP ? ColdSteelUI::HUDGoldLight : ColdSteelUI::TextSecondary));
            if (!bAttrTutorial)
            {
                StatusAttrSectionPillBorder->SetBrush(ColdSteelUI::RoundedBrush(
                    bHasAP ? FLinearColor::FromSRGBColor(FColor(199, 170, 112, 36)) : FLinearColor::FromSRGBColor(FColor(255, 255, 255, 13)),
                    4.f / Scale,
                    bHasAP ? ColdSteelUI::HUDGold.CopyWithNewOpacity(0.55f) : ColdSteelUI::Border,
                    1.f / Scale));
            }
        }
        if (bAttrTutorial && bInventoryOpen && bStatusTabActive)
        {
            bStatusTutorialGoldWasActive = true;
            StatusTutorialPulseAccum = 1.f;
            TickStatusTutorialHighlights(0.f);
        }
        else if (!bAttrTutorial)
        {
            bStatusTutorialGoldWasActive = false;
            StatusTutorialPulseAccum = 0.f;
        }

        // Armor Set chip & Adventure Record row
        const FArmorSetSummary SetSummary = InspectEquippedArmorSet(StatusModel);
        if (StatusSetChipBorder && StatusSetChipText)
        {
            if (SetSummary.EquippedCount > 0)
            {
                const FString ChipLabel = FString::Printf(TEXT("%s%s %d/%d%s"),
                    SetSummary.bComplete ? TEXT("✦ ") : TEXT(""),
                    *SetSummary.DisplayName, SetSummary.EquippedCount, SetSummary.TotalCount,
                    SetSummary.bComplete ? TEXT(" 生效") : TEXT(""));
                StatusSetChipText->SetText(FText::FromString(ChipLabel));
                StatusSetChipText->SetColorAndOpacity(SetSummary.bComplete ? ColdSteelUI::NoticeDetail : ColdSteelUI::TextSecondary);
                StatusSetChipBorder->SetBrush(ColdSteelUI::RoundedBrush(
                    FLinearColor::FromSRGBColor(FColor(18, 19, 22, 224)), 4.f / Scale,
                    SetSummary.bComplete ? ColdSteelUI::Success.CopyWithNewOpacity(0.45f) : ColdSteelUI::Border, 1.f / Scale));
                SetCharacterValue(TEXT("armorSet"), FString::Printf(TEXT("%s %d/%d"), *SetSummary.DisplayName, SetSummary.EquippedCount, SetSummary.TotalCount), true);
            }
            else
            {
                StatusSetChipText->SetText(FText::FromString(TEXT("未装套装")));
                StatusSetChipText->SetColorAndOpacity(ColdSteelUI::TextTertiary);
                StatusSetChipBorder->SetBrush(ColdSteelUI::RoundedBrush(
                    FLinearColor::FromSRGBColor(FColor(18, 19, 22, 224)), 4.f / Scale, ColdSteelUI::Border, 1.f / Scale));
                SetCharacterValue(TEXT("armorSet"), TEXT("无"), false);
            }
        }

        // Mount Aura chip
        const FStableHorseAffixBonuses Aura = StatusModel->ActiveMountAura();
        if (StatusMountChipBorder && StatusMountChipText)
        {
            TArray<FString> AuraParts;
            if (Aura.PlayerHealthRegenBonus > 0.f) AuraParts.Add(FString::Printf(TEXT("生命恢复+%.0f%%"), Aura.PlayerHealthRegenBonus * 100.f));
            if (Aura.PlayerManaRegenBonus > 0.f) AuraParts.Add(FString::Printf(TEXT("魔法恢复+%.0f%%"), Aura.PlayerManaRegenBonus * 100.f));
            if (Aura.PlayerPhysicalDamageBonus > 0.f) AuraParts.Add(FString::Printf(TEXT("物攻+%.0f%%"), Aura.PlayerPhysicalDamageBonus * 100.f));
            if (Aura.PlayerMagicDamageBonus > 0.f) AuraParts.Add(FString::Printf(TEXT("魔伤+%.0f%%"), Aura.PlayerMagicDamageBonus * 100.f));
            if (!AuraParts.IsEmpty())
            {
                StatusMountChipText->SetText(FText::FromString(TEXT("坐骑光环 · ") + FString::Join(AuraParts, TEXT(" / "))));
                StatusMountChipBorder->SetVisibility(ESlateVisibility::HitTestInvisible);
            }
            else
            {
                StatusMountChipBorder->SetVisibility(ESlateVisibility::Collapsed);
            }
        }

        // Adventure Record: kills, surviveDays, learnedSkills
        SetCharacterValue(TEXT("kills"), FormatCommaInt(StatusModel->Kills()));
        const auto* Weather = HUDWeatherSource.Get();
        SetCharacterValue(TEXT("surviveDays"), Weather ? FString::Printf(TEXT("第 %d 天"), Weather->GetScheduleDay() + 1) : TEXT("—"), Weather != nullptr);
        const TArray<FName>& Catalog = StatusModel->SkillCatalog();
        int32 LearnedCount = 0;
        for (const FName& SkillId : Catalog)
        {
            if (StatusModel->IsSkillLearned(SkillId)) ++LearnedCount;
        }
        SetCharacterValue(TEXT("learnedSkills"), FString::Printf(TEXT("%d / %d"), LearnedCount, Catalog.Num()));
    }

    // Survival strip + Condition Hero Chip
    const auto* Survival = Character ? Character->FindComponentByClass<UFPSSurvivalComponent>() : nullptr;
    const FFPSSurvivalState SurvState = Survival ? Survival->GetState() : FFPSSurvivalState{};
    const auto UpdateSurv = [&](const TCHAR* Key, UColdSteelResourceMeter* Meter, float Val, float MaxVal, const FLinearColor& Fill, const FLinearColor& Deep)
    {
        const float Ratio = Survival ? FMath::Clamp(Val / FMath::Max(1.f, MaxVal), 0.f, 1.f) : 0.f;
        if (Meter) Meter->SetSemanticValue(Ratio, Fill, Deep, true);
        SetCharacterValue(Key, Survival ? FString::Printf(TEXT("%.0f%%"), Ratio * 100.f) : TEXT("—"), Survival != nullptr);
        if (auto* RowPtr = CharacterRows.Find(Key); RowPtr && *RowPtr)
        {
            if (Survival && Ratio <= 0.f) (*RowPtr)->SetValueColor(ColdSteelUI::Danger);
            else if (Survival && Ratio <= 0.25f) (*RowPtr)->SetValueColor(ColdSteelUI::Warning);
            else (*RowPtr)->ClearValueColor();
        }
    };
    UpdateSurv(TEXT("food"), StatusHungerMeter, SurvState.Hunger, SurvState.MaxHunger, ColdSteelUI::Hunger, ColdSteelUI::HungerDeep);
    UpdateSurv(TEXT("water"), StatusHydrationMeter, SurvState.Hydration, SurvState.MaxHydration, ColdSteelUI::Hydration, ColdSteelUI::HydrationDeep);
    UpdateSurv(TEXT("sanity"), StatusSanityMeter, SurvState.Sanity, SurvState.MaxSanity, ColdSteelUI::Sanity, ColdSteelUI::SanityDeep);

    if (StatusConditionChipBorder && StatusConditionChipText)
    {
        const double InfMul = StatusModel ? StatusModel->InfectionAttributeMultiplier() : 1.0;
        const bool bSanZero = Survival && SurvState.IsSanityDepleted();
        const bool bDeprived = Survival && SurvState.IsDeprived();
        const bool bLowSurv = Survival && (SurvState.Hunger <= SurvState.MaxHunger * 0.25f || SurvState.Hydration <= SurvState.MaxHydration * 0.25f || SurvState.Sanity <= SurvState.MaxSanity * 0.25f);
        FString CondText = TEXT("体征正常 · 无感染");
        FLinearColor CondCol = ColdSteelUI::TextSecondary;
        FLinearColor RimCol = ColdSteelUI::Border;
        if (InfMul < 0.999)
        {
            CondText = FString::Printf(TEXT("⚠ 感染削弱 · 六维-%.0f%%"), (1.0 - InfMul) * 100.0);
            CondCol = ColdSteelUI::Danger;
            RimCol = ColdSteelUI::Danger.CopyWithNewOpacity(0.55f);
        }
        else if (bSanZero)
        {
            CondText = TEXT("⚠ SAN 归零 · 六维-50%");
            CondCol = ColdSteelUI::Danger;
            RimCol = ColdSteelUI::Danger.CopyWithNewOpacity(0.55f);
        }
        else if (bDeprived)
        {
            CondText = TEXT("⚠ 饥饿/脱水危急");
            CondCol = ColdSteelUI::Danger;
            RimCol = ColdSteelUI::Danger.CopyWithNewOpacity(0.55f);
        }
        else if (bLowSurv)
        {
            CondText = TEXT("⚠ 生存指标偏低");
            CondCol = ColdSteelUI::Warning;
            RimCol = ColdSteelUI::Warning.CopyWithNewOpacity(0.50f);
        }
        StatusConditionChipText->SetText(FText::FromString(CondText));
        StatusConditionChipText->SetColorAndOpacity(CondCol);
        StatusConditionChipBorder->SetBrush(ColdSteelUI::RoundedBrush(
            FLinearColor::FromSRGBColor(FColor(18, 19, 22, 224)), 4.f / Scale, RimCol, 1.f / Scale));
    }
}

void UColdSteelHUDWidget::RefreshStatusWeaponCard(const AFPSGAMECharacter* Character)
{
    StatusRowDynamicContext.Reset();
    auto SetSlot = [&](int32 Idx, const FString& Label, const FString& Value, const FString& Detail, bool bAvailable = true)
    {
        const FString Key = FString::Printf(TEXT("weapon_s%d"), Idx);
        if (auto* RowPtr = CharacterRows.Find(Key); RowPtr && *RowPtr)
        {
            (*RowPtr)->SetLabel(Label);
            (*RowPtr)->SetValue(Value, bAvailable);
            (*RowPtr)->ClearValueColor();
        }
        CharacterTitles.Add(Key, Label);
        StatusRowDynamicContext.Add(Key, Detail);
    };

    const FColdSteelItem* ActiveTool = StatusModel ? StatusModel->ActiveProductionTool() : nullptr;
    const FColdSteelItem* Equipped = ActiveTool ? ActiveTool : (StatusModel ? StatusModel->Equipped() : nullptr);
    const FColdSteelItem* Firearm = (!ActiveTool && StatusModel) ? StatusModel->ActiveFirearm() : nullptr;
    const FColdSteelItem* EffectiveItem = Equipped ? Equipped : Firearm;

    const int32 SlotGroup = (StatusModel && StatusModel->ProfileView().ActiveWeaponSlot == 9) ? 2 : 1;
    if (StatusWeaponTitleText)
    {
        const FString Name = EffectiveItem ? ColdSteelInventory::Text(*EffectiveItem, TEXT("name")) : TEXT("徒手");
        StatusWeaponTitleText->SetText(FText::FromString(Name));
        if (WeaponNameText) WeaponNameText->SetText(FText::FromString(Name));
    }
    if (StatusWeaponEnhanceText)
    {
        int32 Enh = 0;
        if (EffectiveItem)
        {
            if (const auto Data = CombatItemFormula::ReadOnly(*EffectiveItem))
            {
                Enh = FMath::RoundToInt(CombatItemFormula::EquipmentEnhancementLevel(Data));
            }
        }
        StatusWeaponEnhanceText->SetText(Enh > 0 ? FText::FromString(FString::Printf(TEXT("+%d"), Enh)) : FText::GetEmpty());
        StatusWeaponEnhanceText->SetVisibility(Enh > 0 ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
    }

    if (!StatusModel)
    {
        if (StatusWeaponKindText) StatusWeaponKindText->SetText(FText::FromString(TEXT("未就绪")));
        for (int32 I = 0; I < 6; ++I) SetSlot(I, TEXT("—"), TEXT("—"), FString(), false);
        return;
    }

    // 1. Staff
    if (EffectiveItem && ColdSteelInventory::IsStaff(*EffectiveItem))
    {
        if (StatusWeaponKindText) StatusWeaponKindText->SetText(FText::FromString(FString::Printf(TEXT("法杖 · 武器组 %d"), SlotGroup)));
        const auto ManaRO = StatusModel->StaffManaReadout(Character);
        const auto BookRO = StatusModel->SpellbookReadout(Character);
        float CastSpeed = 1.f;
        StatusModel->ApplySpellCastSpeed(CastSpeed);
        const float ManaCostMul = StatusModel->AdjustedManaCost(100.f, false) / 100.f;
        SetSlot(0, TEXT("装备魔攻"), FString::Printf(TEXT("%.0f"), StatusModel->EquipmentMagicAttack()),
            TEXT("已装备法杖与法系装备提供的魔法攻击总加成，并入角色魔法攻击。"));
        SetSlot(1, TEXT("施法速度"), FString::Printf(TEXT("%.2f×"), CastSpeed),
            TEXT("综合装备、食物与法书专注后的施法速度倍率，越高咏唱越快。"));
        SetSlot(2, TEXT("魔法消耗"), FString::Printf(TEXT("%.0f%%"), ManaCostMul * 100.f),
            TEXT("装备减耗词缀独立相乘后的最终施法魔耗比例（单件上限 -50%）。"));
        SetSlot(3, TEXT("冷却缩减"), FString::Printf(TEXT("%.0f%%"), ManaRO.CooldownReductionPercent),
            TEXT("影响所有魔法技能的冷却时间，含法杖词缀、套装与食物增益。"));
        SetSlot(4, TEXT("魔法回满"), ManaRO.bRecoveryDisabled ? TEXT("不恢复") : FString::Printf(TEXT("%.1f s"), ManaRO.FullRecoverySeconds),
            TEXT("按当前魔法缺口与实时回蓝速度估算的完全回满耗时。"));
        SetSlot(5, TEXT("副手法书"), StatusModel->ActiveSpellbook() ? FString::Printf(TEXT("专注 %.2f×"), BookRO.CastSpeedMultiplier) : TEXT("未装备"),
            TEXT("装备炼金法书并进入专注后可额外提升施法速度并调整魔耗。"), StatusModel->ActiveSpellbook() != nullptr);
        return;
    }

    // 2. Bow
    if (EffectiveItem && ColdSteelInventory::IsBow(*EffectiveItem))
    {
        if (StatusWeaponKindText) StatusWeaponKindText->SetText(FText::FromString(FString::Printf(TEXT("弓类 · 武器组 %d"), SlotGroup)));
        const auto BowStats = ColdSteelBow::Evaluate(*EffectiveItem, StatusModel);
        const auto* BowComp = Character ? Character->FindComponentByClass<UBowWeaponComponent>() : nullptr;
        const bool bInf = Character && BowComp && Character->HasInfiniteReserveAmmoFor(BowComp->ArrowDefinition());
        const FString ArrowStr = !BowComp ? TEXT("—")
            : bInf ? TEXT("∞")
            : FString::Printf(TEXT("%lld 支"), StatusModel->PouchCount(BowComp->ArrowDefinition()));
        SetSlot(0, TEXT("满拉总伤害"), FString::Printf(TEXT("%.0f"), BowStats.Damage.Total()),
            TEXT("满拉（150%）状态下的武器总伤害，含强化、改造、弓精通与附魔；未计要害、目标护甲与距离衰减。"));
        SetSlot(1, TEXT("拉弓耗时"), FString::Printf(TEXT("%.0f ms"), BowStats.Draw * 1000.0),
            TEXT("从起拉到满弦的耗时；受拉弓速度加成（巧手、弓精通、装备、改造与完美节拍）缩短。"));
        SetSlot(2, TEXT("搭箭耗时"), FString::Printf(TEXT("%.0f ms"), BowStats.Nock * 1000.0),
            TEXT("连续射击时取出并搭上下一支箭的耗时，受巧手与装备速度缩短。"));
        SetSlot(3, TEXT("拉弓耗体"), FString::Printf(TEXT("%.1f/秒"), BowStats.Stamina),
            TEXT("拉弓与持续蓄力期间每秒消耗的体力；受套装与食物减耗倍率影响。"));
        SetSlot(4, TEXT("有效射程"), FString::Printf(TEXT("%.0f m"), BowStats.Range),
            TEXT("箭矢保持稳定弹道与伤害的参考射程。"));
        SetSlot(5, TEXT("箭袋备箭"), ArrowStr,
            TEXT("当前已选用箭种在弹药袋中的剩余可用数量。"), BowComp != nullptr);
        return;
    }

    // 3. Production Tool
    if (EffectiveItem && ColdSteelInventory::IsEquippedProductionTool(*EffectiveItem))
    {
        if (StatusWeaponKindText) StatusWeaponKindText->SetText(FText::FromString(FString::Printf(TEXT("采集工具 · 武器组 %d"), SlotGroup)));
        const auto ToolStats = ColdSteelTool::Evaluate(*EffectiveItem, StatusModel);
        const auto StaminaRO = StatusModel->MeleeStaminaReadout(Character);
        SetSlot(0, TEXT("武器总伤害"), FString::Printf(TEXT("%.0f"), ToolStats.Damage.Total()),
            TEXT("该生产工具对怪物挥击的自卫总伤害，含强化、改造、精通与附加伤害。"));
        SetSlot(1, TEXT("挥击间隔"), FString::Printf(TEXT("%.0f ms"), ToolStats.SwingSeconds * 1000.0),
            TEXT("两次普通挥击的间隔，受角色近战攻速与工具词缀影响。"));
        SetSlot(2, TEXT("挥击耗体"), FString::Printf(TEXT("%.1f"), ToolStats.StaminaCost),
            TEXT("单次普通挥击或采集动作消耗的体力。"));
        SetSlot(3, TEXT("采集距离"), FString::Printf(TEXT("%.2f m"), ToolStats.HarvestReachCM * 0.01),
            TEXT("采集树木与矿脉的最大有效接触距离。"));
        SetSlot(4, TEXT("产出倍率"), FString::Printf(TEXT("%.2f×"), ToolStats.HarvestYield),
            TEXT("采尽树木或矿岩时的基础产出倍率（含改造与附魔）。"));
        SetSlot(5, TEXT("可挥击次数"), StaminaRO.bUnlimitedAttacks ? TEXT("∞") : FString::Printf(TEXT("%d 次"), StaminaRO.AvailableAttacks),
            TEXT("按当前剩余体力向下取整可连续挥击的次数（不预支恢复）。"));
        return;
    }

    // 4. Melee Weapon (Two-Handed Sword / Blunt / One-Handed Kukri)
    if (EffectiveItem && ColdSteelInventory::IsMeleeWeapon(*EffectiveItem))
    {
        const FString SubKind = ColdSteelInventory::IsTwoHandedBlunt(*EffectiveItem) ? TEXT("双手钝器")
            : ColdSteelInventory::IsOneHandedMelee(*EffectiveItem) ? TEXT("单手近战") : TEXT("双手近战");
        if (StatusWeaponKindText) StatusWeaponKindText->SetText(FText::FromString(FString::Printf(TEXT("%s · 武器组 %d"), *SubKind, SlotGroup)));
        const auto MeleeStats = ColdSteelMelee::Evaluate(*EffectiveItem, StatusModel);
        const auto StaminaRO = StatusModel->MeleeStaminaReadout(Character);
        SetSlot(0, TEXT("武器总伤害"), FString::Printf(TEXT("%.0f"), MeleeStats.DamageParts.Total() > 0.0 ? MeleeStats.DamageParts.Total() : MeleeStats.Damage),
            TEXT("普通攻击武器总伤害（含基础与附加、强化、改造、精通与附魔）；未计重击倍率、暴击与目标防御。"));
        SetSlot(1, TEXT("攻击间隔"), FString::Printf(TEXT("%.0f ms"), MeleeStats.AttackSeconds * 1000.0),
            TEXT("普通挥砍周期，由原厂周期除以角色近战攻速倍率与武器词缀得出。"));
        SetSlot(2, TEXT("普攻耗体"), FString::Printf(TEXT("%.1f"), MeleeStats.AttackStamina),
            TEXT("每次普通攻击消耗的体力（单手近战为双手的一半），已含装备与食物减耗。"));
        SetSlot(3, TEXT("最大攻击距离"), FString::Printf(TEXT("%.2f m"), FMath::Max(MeleeStats.SlashReach, MeleeStats.ThrustReach) * 0.01),
            TEXT("包含突刺加成的最大近战命中半径（不含前踏位移）。"));
        SetSlot(4, TEXT("格挡减伤"), FString::Printf(TEXT("%.0f%%"), MeleeStats.BlockReduction * 100.0),
            TEXT("右键举武器格挡成功时的伤害减免比例（先过防御，再独立结算格挡）。"));
        SetSlot(5, TEXT("可普攻次数"), StaminaRO.bUnlimitedAttacks ? TEXT("∞") : FString::Printf(TEXT("%d 次"), StaminaRO.AvailableAttacks),
            TEXT("按当前剩余体力向下取整可连续发动普通攻击的次数。"));
        return;
    }

    // 5. Firearm (Main-hand or lone offhand pistol)
    if (EffectiveItem && Character)
    {
        if (StatusWeaponKindText) StatusWeaponKindText->SetText(FText::FromString(FString::Printf(TEXT("枪械 · 武器组 %d"), SlotGroup)));
        SetSlot(0, TEXT("武器总伤害"), FString::Printf(TEXT("%.0f"), ReadFloatProp(Character, TEXT("DamagePerShot"))),
            TEXT("单发弹丸武器总伤害（含强化、改造、对应枪械精通与附魔）；未计要害、目标护甲与距离衰减。"));
        SetSlot(1, TEXT("射击间隔"), FString::Printf(TEXT("%.0f ms"), ReadFloatProp(Character, TEXT("FireInterval")) * 1000.f),
            TEXT("两次射击的最小时间间隔（枪械射速取武器基础与配件/附魔，不受敏捷近战攻速影响）。"));
        SetSlot(2, TEXT("正常换弹"), FString::Printf(TEXT("%.0f ms"), ReadFloatProp(Character, TEXT("ReloadDuration")) * 1000.f),
            TEXT("非空弹匣实际换弹耗时 = 基础耗时 ÷ (敏捷 × 快手 × 装备换弹 × 附魔/改造)。"));
        SetSlot(3, TEXT("空仓换弹"), FString::Printf(TEXT("%.0f ms"), ReadFloatProp(Character, TEXT("EmptyReloadDuration")) * 1000.f),
            TEXT("弹匣打空后的完整换弹耗时，享受与正常换弹相同的多重加速乘区。"));
        SetSlot(4, TEXT("开镜耗时"), FString::Printf(TEXT("%.0f ms"), ReadFloatProp(Character, TEXT("ADSInDuration")) * 1000.f),
            TEXT("进入瞄准状态所需耗时，受配件、装备与套装开镜倍率影响，越低越快。"));
        SetSlot(5, TEXT("弹匣 / 备弹"), FString::Printf(TEXT("%d / %d"), Character->GetMagazineAmmo(), Character->GetReserveAmmo()),
            FString::Printf(TEXT("当前弹匣余弹与弹药袋备用弹药；当前射线有效射程 %.0f m。"), ReadFloatProp(Character, TEXT("TraceDistance")) * 0.01f));
        return;
    }

    // 6. Unarmed
    if (StatusWeaponKindText) StatusWeaponKindText->SetText(FText::FromString(TEXT("空手 · 徒手搏击")));
    SetSlot(0, TEXT("徒手伤害"), FString::Printf(TEXT("%.0f"), UnarmedPunch::Damage(StatusModel)),
        TEXT("徒手出拳伤害 = 基础拳伤 8 + 角色物理攻击，可触发暴击并受目标防御减免。"));
    SetSlot(1, TEXT("攻击距离"), FString::Printf(TEXT("%.2f m"), UnarmedPunch::ReachCM * 0.01f),
        TEXT("徒手出拳的有效近身命中距离。"));
    SetSlot(2, TEXT("出拳耗体"), FString::Printf(TEXT("%.1f"), ColdSteelMelee::UnarmedAttackStamina(StatusModel)),
        TEXT("单次徒手出拳消耗的体力，受动作体力消耗倍率影响。"));
    SetSlot(3, TEXT("出拳攻速"), FString::Printf(TEXT("%.2f×"), StatusModel->Derived(TEXT("aspd"))),
        TEXT("继承角色近战攻速倍率。"));
    SetSlot(4, TEXT("当前状态"), TEXT("未装备武器"),
        TEXT("打开背包（Tab / I）可将武器拖入顶部主手武器槽。"), false);
    SetSlot(5, TEXT("武器精通"), TEXT("装备即习得"),
        TEXT("装备对应品类武器或盾牌时将自动习得对应武器精通 Lv.1。"), false);
}

void UColdSteelHUDWidget::RefreshCharacterSheet()
{
    RefreshTopVitals();
    RefreshStamina();
    RefreshExpBar();
    if (!StatusModel && GetGameInstance()) StatusModel = GetGameInstance()->GetSubsystem<UColdSteelStatusModel>();
    const auto* Character = GetOwningPlayerPawn<AFPSGAMECharacter>();

    RefreshStatusHeroAndSurvival(Character);

    if (StatusModel)
    {
        const double AttrMul = StatusModel->EffectiveAttributeMultiplier();
        const bool bDebuffed = AttrMul < 0.999;
        const bool bAttrTutorial = UNewPlayerTutorialSubsystem::IsStatusTutorialActive(GetWorld()) && StatusModel->AttributePoints > 0;

        // Core Resource tiles (MP + EXP + Regen sub-badges)
        const float CurMp = StatusModel->Mana();
        const float MaxMp = FMath::Max(1.f, StatusModel->Derived(TEXT("maxMp")));
        SetCharacterValue(TEXT("mp"), FString::Printf(TEXT("%.0f / %.0f"), CurMp, MaxMp));
        if (StatusManaMeter)
        {
            StatusManaMeter->SetMaxPoints(MaxMp);
            StatusManaMeter->SetValue(CurMp / MaxMp, true);
        }
        SetAnimatedBarValue(ManaBar, CurMp / MaxMp);
        if (auto* MpRow = CharacterRows.Find(TEXT("mp")); MpRow && *MpRow)
        {
            (*MpRow)->SetBadge(FString::Printf(TEXT("+%.2f/秒"), StatusModel->Derived(TEXT("mpRegen"))), ColdSteelUI::TextTertiary);
        }

        const int64 CurExp = StatusModel->Experience();
        const int64 MaxExp = FMath::Max<int64>(1, StatusModel->MaxExperience());
        const float ExpRatio = FMath::Clamp(static_cast<float>(static_cast<double>(CurExp) / static_cast<double>(MaxExp)), 0.f, 1.f);
        SetCharacterValue(TEXT("exp"), FString::Printf(TEXT("%s / %s"), *FormatCommaInt(CurExp), *FormatCommaInt(MaxExp)));
        if (auto* ExpRow = CharacterRows.Find(TEXT("exp")); ExpRow && *ExpRow)
        {
            (*ExpRow)->SetValueColor(ColdSteelUI::HUDGoldLight);
            (*ExpRow)->SetBadge(FString::Printf(TEXT("%d%%"), FMath::Clamp(FMath::FloorToInt(ExpRatio * 100.f + 0.001f), 0, 99)), ColdSteelUI::TextTertiary);
        }
        if (auto* StRow = CharacterRows.Find(TEXT("stamina")); StRow && *StRow)
        {
            (*StRow)->SetBadge(FString::Printf(TEXT("+%.1f/秒"), StatusModel->StaminaRecoveryRate()), ColdSteelUI::TextTertiary);
        }

        // Base attributes with live (+Bonus) / debuff color feedback
        for (const auto& Pair : StatusModel->Attributes)
        {
            const FString KeyStr = Pair.Key.ToString();
            const double TotalVal = StatusModel->Attribute(Pair.Key);
            const double Delta = TotalVal - static_cast<double>(Pair.Value);
            SetCharacterValue(KeyStr, FString::Printf(TEXT("%g"), FMath::RoundToDouble(TotalVal * 10.0) / 10.0));
            if (auto* RowPtr = CharacterRows.Find(KeyStr); RowPtr && *RowPtr)
            {
                (*RowPtr)->SetCanAllocate(StatusModel->AttributePoints > 0);
                (*RowPtr)->SetTutorialHighlight(bAttrTutorial);
                if (bDebuffed)
                {
                    (*RowPtr)->SetValueColor(ColdSteelUI::Danger);
                    (*RowPtr)->SetBadge(FString::Printf(TEXT("×%.2f"), AttrMul), ColdSteelUI::Danger);
                }
                else
                {
                    (*RowPtr)->ClearValueColor();
                    if (Delta > 0.05)
                    {
                        (*RowPtr)->SetBadge(FString::Printf(TEXT("(+%g)"), FMath::RoundToDouble(Delta * 10.0) / 10.0), ColdSteelUI::Success);
                    }
                    else if (Delta < -0.05)
                    {
                        (*RowPtr)->SetBadge(FString::Printf(TEXT("(%g)"), FMath::RoundToDouble(Delta * 10.0) / 10.0), ColdSteelUI::Danger);
                    }
                    else
                    {
                        (*RowPtr)->SetBadge(FString(), ColdSteelUI::TextTertiary);
                    }
                }
            }
        }

        // Combat Stats 2x5 Matrix (unified × symbol + live mitigation badges!)
        const float DefVal = StatusModel->Derived(TEXT("def"));
        const float MdefVal = StatusModel->Derived(TEXT("mdef"));
        SetCharacterValue(TEXT("atk"), FString::Printf(TEXT("%.0f"), StatusModel->Derived(TEXT("atk"))));
        SetCharacterValue(TEXT("matk"), FString::Printf(TEXT("%.0f"), StatusModel->Derived(TEXT("matk"))));
        SetCharacterValue(TEXT("def"), FString::Printf(TEXT("%.0f"), DefVal));
        SetCharacterValue(TEXT("mdef"), FString::Printf(TEXT("%.0f"), MdefVal));
        if (auto* DefRow = CharacterRows.Find(TEXT("def")); DefRow && *DefRow)
        {
            (*DefRow)->SetBadge(FString::Printf(TEXT("减伤%d%%"), DefenseMitigationPercentInt(DefVal)), ColdSteelUI::NoticeDetail);
        }
        if (auto* MdefRow = CharacterRows.Find(TEXT("mdef")); MdefRow && *MdefRow)
        {
            (*MdefRow)->SetBadge(FString::Printf(TEXT("减伤%d%%"), DefenseMitigationPercentInt(MdefVal)), ColdSteelUI::NoticeDetail);
        }
        SetCharacterValue(TEXT("crit"), FString::Printf(TEXT("%.0f%%"), StatusModel->Derived(TEXT("crit"))));
        SetCharacterValue(TEXT("critMultiplier"), FString::Printf(TEXT("%.2f×"), 1.0 + StatusModel->CriticalStrikeEffect().CriticalDamageBonus));
        SetCharacterValue(TEXT("critRes"), FString::Printf(TEXT("%.0f%%"), StatusModel->Derived(TEXT("critRes"))));
        SetCharacterValue(TEXT("aspd"), FString::Printf(TEXT("%.2f×"), StatusModel->Derived(TEXT("aspd"))));

        // Recovery & Mobility Details (zero dead rows!)
        const bool bDodgeLearned = StatusModel->IsSkillLearned(TEXT("dodge"));
        SetCharacterValue(TEXT("dodgeCost"), bDodgeLearned ? FString::Printf(TEXT("%.1f 体力"), StatusModel->DodgeStaminaCost()) : TEXT("未习得"), bDodgeLearned);
        SetCharacterValue(TEXT("sprintCost"), FString::Printf(TEXT("%.1f/秒"), StatusModel->SprintStaminaPerSecond()));
        const double DexReload = 1.0 + FMath::Max(0.0, StatusModel->Attribute(TEXT("dex")) + StatusModel->EquipmentBonus(TEXT("dex")) * AttrMul) * ColdSteelWeaponStats::DexReloadSpeedPerPoint;
        const double ShieldReloadMul = ColdSteelShield::ActiveFirearmReloadSpeedMultiplier(StatusModel);
        const double TotalReloadMul = DexReload * StatusModel->ReloadSpeedMultiplier() * (1.0 + StatusModel->EquipmentBonus(TEXT("reloadSpeed"))) * ShieldReloadMul;
        SetCharacterValue(TEXT("reloadSpeed"), FString::Printf(TEXT("%.2f×"), TotalReloadMul));
        SetCharacterValue(TEXT("adsMul"), FString::Printf(TEXT("%.2f×"), StatusModel->ADSTimeMultiplier()));
        SetCharacterValue(TEXT("debuffDur"), FString::Printf(TEXT("%.2f×"), StatusModel->DebuffDurationMultiplier()));
        const float HunterMoveMul = UHK416SilentHunterPulseComponent::MoveSpeedMultiplierFor(Character);
        const float MoveMul = StatusModel->PistolMovementMultiplier() * StatusModel->MachineGunMovementMultiplier() * StatusModel->FoodMoveSpeedMultiplier() * HunterMoveMul;
        SetCharacterValue(TEXT("moveMul"), FString::Printf(TEXT("%.2f×"), MoveMul));
    }

    // Pawn-dependent HP + Walk/Sprint speed
    if (Character)
    {
        const auto* Health = Character->FindComponentByClass<UFPSCombatHealthComponent>();
        if (Health && Health->MaxHealth > 0.f)
        {
            const float Ratio = FMath::Clamp(Health->Health / Health->MaxHealth, 0.f, 1.f);
            if (StatusHealthMeter)
            {
                StatusHealthMeter->SetMaxPoints(Health->MaxHealth);
                StatusHealthMeter->SetValue(Ratio, false);
            }
            SetAnimatedBarValue(HealthBar, Ratio);
            SetCharacterValue(TEXT("hp"), FString::Printf(TEXT("%.0f / %.0f"), FMath::Max(0.f, Health->Health), Health->MaxHealth));
            if (auto* HpRow = CharacterRows.Find(TEXT("hp")); HpRow && *HpRow)
            {
                const float Regen = StatusModel ? StatusModel->Derived(TEXT("hpRegen")) : 0.f;
                const FString RegenText = Regen >= 0.f ? FString::Printf(TEXT("+%.2f/秒"), Regen) : FString::Printf(TEXT("%.2f/秒"), Regen);
                (*HpRow)->SetBadge(RegenText, Regen < 0.f ? ColdSteelUI::Danger : ColdSteelUI::TextTertiary);
                if (Ratio <= 0.25f) (*HpRow)->SetValueColor(ColdSteelUI::Danger);
                else if (Ratio <= 0.5f) (*HpRow)->SetValueColor(ColdSteelUI::Warning);
                else (*HpRow)->ClearValueColor();
            }
        }
        else
        {
            if (StatusHealthMeter) StatusHealthMeter->SetValue(0.f, false);
            SetCharacterValue(TEXT("hp"), TEXT("—"), false);
        }
        const float FoodMoveScale = (StatusModel ? StatusModel->FoodMoveSpeedMultiplier() : 1.f) * UHK416SilentHunterPulseComponent::MoveSpeedMultiplierFor(Character);
        SetCharacterValue(TEXT("moveSpeed"), FString::Printf(TEXT("%.1f m/s"), ReadFloatProp(Character, TEXT("WalkSpeed")) * FoodMoveScale / 100.f));
        SetCharacterValue(TEXT("moveSpeedDetail"), FString::Printf(TEXT("%.1f m/s"), ReadFloatProp(Character, TEXT("SprintSpeed")) * FoodMoveScale / 100.f));
    }
    else
    {
        if (StatusHealthMeter) StatusHealthMeter->SetValue(0.f, false);
        SetCharacterValue(TEXT("hp"), TEXT("—"), false);
        SetCharacterValue(TEXT("moveSpeed"), TEXT("—"), false);
        SetCharacterValue(TEXT("moveSpeedDetail"), TEXT("—"), false);
    }

    RefreshStatusWeaponCard(Character);
    if (!ActiveStatusKey.IsEmpty()) ShowStatusTooltip(ActiveStatusKey);
}

void UColdSteelHUDWidget::TickStatusTutorialHighlights(float DeltaTime)
{
    const bool bActive = bInventoryOpen && bStatusTabActive
        && StatusModel && StatusModel->AttributePoints > 0
        && UNewPlayerTutorialSubsystem::IsStatusTutorialActive(GetWorld());
    if (!bActive)
    {
        if (bStatusTutorialGoldWasActive)
        {
            bStatusTutorialGoldWasActive = false;
            StatusTutorialPulseAccum = 0.f;
            RefreshCharacterSheet();
        }
        return;
    }

    if (!bStatusTutorialGoldWasActive)
    {
        bStatusTutorialGoldWasActive = true;
        StatusTutorialPulseAccum = 1.f;
        RefreshCharacterSheet();
    }
    StatusTutorialPulseAccum += DeltaTime;
    if (StatusTutorialPulseAccum < 0.045f) return;
    StatusTutorialPulseAccum = 0.f;

    const float Scale = ColdSteelUI::PixelScale(this);
    const float Pulse01 = 0.5f + 0.5f * FMath::Sin(float(FPlatformTime::Seconds() * 4.5));
    const FLinearColor GoldHot = FLinearColor::FromSRGBColor(FColor(255, 232, 163, 255));
    const FLinearColor Rim = FMath::Lerp(ColdSteelUI::HUDGold, GoldHot, Pulse01);

    // Synchronized Cold Steel sRGB golden breathing frame on "基础属性" card, "自由属性点" hero badge, and section pill.
    if (StatusAttrCardSurface)
    {
        const FLinearColor CardFill = FMath::Lerp(
            FLinearColor::FromSRGBColor(FColor(30, 29, 26, 232)),
            FLinearColor::FromSRGBColor(FColor(44, 38, 25, 238)), Pulse01);
        StatusAttrCardSurface->SetBrush(ColdSteelUI::RoundedBrush(
            CardFill, ColdSteelUI::CardRadius / Scale, Rim.CopyWithNewOpacity(0.68f + 0.30f * Pulse01), 1.8f / Scale));
    }
    if (StatusAttrPointsSurface)
    {
        const FLinearColor BadgeFill = FMath::Lerp(
            FLinearColor::FromSRGBColor(FColor(58, 45, 21, 224)),
            FLinearColor::FromSRGBColor(FColor(86, 66, 28, 242)), Pulse01);
        StatusAttrPointsSurface->SetBrush(ColdSteelUI::RoundedBrush(
            BadgeFill, 7.f / Scale, Rim.CopyWithNewOpacity(0.75f + 0.25f * Pulse01), 1.8f / Scale));
    }
    if (StatusAttrSectionPillBorder)
    {
        const FLinearColor PillFill = FMath::Lerp(
            FLinearColor::FromSRGBColor(FColor(66, 51, 22, 215)),
            FLinearColor::FromSRGBColor(FColor(98, 75, 31, 238)), Pulse01);
        StatusAttrSectionPillBorder->SetBrush(ColdSteelUI::RoundedBrush(
            PillFill, 4.f / Scale, Rim.CopyWithNewOpacity(0.70f + 0.30f * Pulse01), 1.2f / Scale));
    }
}

