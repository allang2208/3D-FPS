#include "ColdSteelStatusTooltipSpec.h"
#include "../Combat/BasicScrollEffects.h"
#include "ColdSteelEnhancementSystem.h"
#include "ColdSteelStatusModel.h"
#include "../FPSGAMECharacter.h"
#include "../Combat/CoreCombatFormula.h"
#include "../Production/RuneboundHammerTuning.h"
#include "../Skills/FPSIceArmorComponent.h"
#include "../Skills/LightningHasteSpeed.h"
#include "../Weapons/A762Amethyst.h"
#include "../Weapons/A762AmethystComponent.h"
#include "../Weapons/HK416SilentHunterPulseComponent.h"
#include "../Weapons/M16DawnVerdictComponent.h"
#include "../Weapons/JingangRuneComponent.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Weapons/ShieldStats.h"
#include "../Weapons/WeaponStatEvaluation.h"
#include "../Weapons/FirearmReloadFactors.h"
#include "Engine/GameInstance.h"

namespace
{
    FString FmtNum(double Val, int32 Decimals = 1)
    {
        FString S = FString::Printf(TEXT("%.*f"), Decimals, Val);
        if (Decimals > 0)
        {
            while (S.EndsWith(TEXT("0"))) S.LeftChopInline(1);
            if (S.EndsWith(TEXT("."))) S.LeftChopInline(1);
        }
        return S == TEXT("-0") ? TEXT("0") : S;
    }

    FString FmtSigned(double Val, int32 Decimals = 1, const TCHAR* Suffix = TEXT(""))
    {
        return FString::Printf(TEXT("%s%s%s"), Val >= 0.0 ? TEXT("+") : TEXT(""), *FmtNum(Val, Decimals), Suffix);
    }

    void AppendAttributeMultipliers(const UColdSteelStatusModel* Model, FName AttrKey, ColdSteelStatusTooltip::FSpec& Spec)
    {
        if (!Model) return;
        const double InfMul = Model->InfectionAttributeMultiplier();
        const double SurvMul = Model->ProfileView().Survival.AttributeMultiplier();
        const double HammerMul = RuneboundHammer::AttributeMultiplier(Model->ProfileView(), AttrKey);
        if (InfMul < 0.999)
        {
            Spec.Breakdown.Add({ TEXT("感染阶段削弱"), FString::Printf(TEXT("-%.0f%% (×%.2f)"), (1.0 - InfMul) * 100.0, InfMul), ColdSteelStatusTooltip::ERowTone::Negative });
            Spec.bDangerTheme = true;
            Spec.bBadgeDanger = true;
        }
        if (SurvMul < 0.999)
        {
            Spec.Breakdown.Add({ TEXT("SAN 归零削弱"), FString::Printf(TEXT("-%.0f%% (×%.2f)"), (1.0 - SurvMul) * 100.0, SurvMul), ColdSteelStatusTooltip::ERowTone::Negative });
            Spec.bDangerTheme = true;
            Spec.bBadgeDanger = true;
        }
        if (!FMath::IsNearlyEqual(HammerMul, 1.0, 0.001))
        {
            Spec.Breakdown.Add({ TEXT("符文锤属性倍率"), FString::Printf(TEXT("×%.2f"), HammerMul), HammerMul > 1.0 ? ColdSteelStatusTooltip::ERowTone::Positive : ColdSteelStatusTooltip::ERowTone::Negative });
        }
    }

}

void ColdSteelStatusTooltip::BuildSpec(
        const FString& Key,
        const FString& DisplayTitle,
        const FString& DisplayValue,
        const UColdSteelStatusModel* Model,
        const TMap<FString, FString>& DynamicContexts,
        ColdSteelStatusTooltip::FSpec& Out)
    {
        Out.Title = DisplayTitle;
        Out.Value = DisplayValue;

        if (!Model)
        {
            Out.Kicker = TEXT("角色状态");
            return;
        }

        const double AttrMul = Model->EffectiveAttributeMultiplier();

        // ---- 1. Base 6 Attributes ----
        if (Key == TEXT("str") || Key == TEXT("dex") || Key == TEXT("intt") || Key == TEXT("con") || Key == TEXT("wis") || Key == TEXT("luck"))
        {
            const FName AttrName(*Key);
            const int32 BaseAlloc = Model->Attributes.FindRef(AttrName);
            const double EquipAdd = Model->EquipmentBonus(AttrName);
            const double TotalVal = Model->Attribute(AttrName);
            const double Extra = TotalVal - static_cast<double>(BaseAlloc);

            Out.Breakdown.Add({ TEXT("基础分配"), FString::FromInt(BaseAlloc), ColdSteelStatusTooltip::ERowTone::Neutral });
            if (FMath::Abs(EquipAdd) > 0.01)
            {
                Out.Breakdown.Add({ TEXT("装备与强化加成"), FmtSigned(EquipAdd, 1), EquipAdd > 0.0 ? ColdSteelStatusTooltip::ERowTone::Positive : ColdSteelStatusTooltip::ERowTone::Negative });
            }

            if (Key == TEXT("str"))
            {
                Out.Kicker = TEXT("基础属性 · 近战与物防");
                const int32 MG = Model->MasteryEffect(TEXT("machineGunMastery")).Strength;
                const int32 Heavy = Model->MasteryEffect(TEXT("heavyStrike")).Strength;
                const int32 Up = Model->MasteryEffect(TEXT("swordUppercut")).Strength;
                const int32 Whirl = Model->MasteryEffect(TEXT("whirlwind")).Strength;
                if (MG > 0) Out.Breakdown.Add({ TEXT("技能常驻 · 机枪精通"), FString::Printf(TEXT("+%d"), MG), ColdSteelStatusTooltip::ERowTone::Positive });
                if (Heavy + Up + Whirl > 0)
                {
                    Out.Breakdown.Add({ TEXT("武技常驻（重击/上挑/旋风斩）"), FString::Printf(TEXT("+%d"), Heavy + Up + Whirl), ColdSteelStatusTooltip::ERowTone::Positive });
                }
                Out.Impacts.Add({ TEXT("基础物攻"), FmtSigned(TotalVal * 0.05, 2) });
                Out.Impacts.Add({ TEXT("基础物防"), FString::Printf(TEXT("+%d"), FMath::FloorToInt(TotalVal * 0.3)) });
                Out.Formulas.Add(TEXT("基础物攻 = 四舍五入(10 + 力量×0.05 + 敏捷×0.10)"));
                Out.Formulas.Add(TEXT("基础物防 = 向下取整(体质×1.2 + 力量×0.3)"));
                Out.Formulas.Add(TEXT("近战武器与武技另按各自力量系数额外加成伤害。"));
            }
            else if (Key == TEXT("dex"))
            {
                Out.Kicker = TEXT("基础属性 · 攻速与换弹");
                const int32 Hands = Model->DexterousHandsEffect().Dexterity;
                const int32 Pistol = Model->PistolEffect().Dexterity;
                const int32 Bow = Model->MasteryEffect(TEXT("bowMastery")).Dexterity;
                if (Hands > 0) Out.Breakdown.Add({ TEXT("技能常驻 · 巧手"), FString::Printf(TEXT("+%d"), Hands), ColdSteelStatusTooltip::ERowTone::Positive });
                if (Pistol > 0) Out.Breakdown.Add({ TEXT("技能常驻 · 手枪精通"), FString::Printf(TEXT("+%d"), Pistol), ColdSteelStatusTooltip::ERowTone::Positive });
                if (Bow > 0) Out.Breakdown.Add({ TEXT("技能常驻 · 弓精通"), FString::Printf(TEXT("+%d"), Bow), ColdSteelStatusTooltip::ERowTone::Positive });
                const double RawDex = (static_cast<double>(BaseAlloc) + EquipAdd) * AttrMul;
                Out.Impacts.Add({ TEXT("近战攻速"), FString::Printf(TEXT("+%.0f%%"), TotalVal * 2.0) });
                Out.Impacts.Add({ TEXT("体力恢复"), FString::Printf(TEXT("+%.1f%%"), RawDex * 1.5) });
                Out.Impacts.Add({ TEXT("换弹提速"), FString::Printf(TEXT("+%.1f%%"), ColdSteelWeaponStats::DexterityReloadBonus(TotalVal) * 100.) });
                Out.Impacts.Add({ TEXT("基础物攻"), FmtSigned(TotalVal * 0.10, 2) });
                Out.Formulas.Add(TEXT("近战攻速 = 1 + 敏捷×0.02（仅作用于近战，枪械射速取武器基础值）"));
                Out.Formulas.Add(TEXT("体力恢复倍率 = 1 + (基础+装备敏捷)×0.015"));
                Out.Formulas.Add(FString::Printf(TEXT("每点有效敏捷增加 %.1f%% 换弹速度，和其他换弹加成相加。"),
                    ColdSteelWeaponStats::DexReloadSpeedPerPoint * 100.));
            }
            else if (Key == TEXT("intt"))
            {
                Out.Kicker = TEXT("基础属性 · 魔攻与魔力");
                Out.Impacts.Add({ TEXT("基础魔攻"), FString::Printf(TEXT("+%d"), FMath::FloorToInt(TotalVal * 1.5)) });
                Out.Impacts.Add({ TEXT("魔法上限"), FString::Printf(TEXT("+%.0f"), TotalVal * 5.0) });
                Out.Impacts.Add({ TEXT("基础魔防"), FString::Printf(TEXT("+%d"), FMath::FloorToInt(TotalVal * 0.3)) });
                Out.Impacts.Add({ TEXT("魔法恢复"), FString::Printf(TEXT("+%.2f/秒"), TotalVal * 0.02) });
                Out.Formulas.Add(TEXT("基础魔攻 = 向下取整(智力×1.5 + 精神×0.5)"));
                Out.Formulas.Add(TEXT("魔法上限贡献 智力×5；魔防贡献 智力×0.3；回蓝贡献 智力×0.02/秒。"));
            }
            else if (Key == TEXT("con"))
            {
                Out.Kicker = TEXT("基础属性 · 生存与抗性核心");
                const int32 SG = Model->MasteryEffect(TEXT("shotgunMastery")).Constitution;
                if (SG > 0) Out.Breakdown.Add({ TEXT("技能常驻 · 霰弹枪精通"), FString::Printf(TEXT("+%d"), SG), ColdSteelStatusTooltip::ERowTone::Positive });
                const auto& T = Model->StaminaSettings();
                Out.Impacts.Add({ TEXT("生命上限"), FString::Printf(TEXT("+%.0f"), TotalVal * 10.0) });
                Out.Impacts.Add({ TEXT("体力上限"), FString::Printf(TEXT("+%.0f"), TotalVal * T.PerConstitution) });
                Out.Impacts.Add({ TEXT("基础物防"), FString::Printf(TEXT("+%d"), FMath::FloorToInt(TotalVal * 1.2)) });
                Out.Impacts.Add({ TEXT("暴击抵抗"), FString::Printf(TEXT("+%.0f%%"), FMath::FloorToDouble(TotalVal)) });
                Out.Formulas.Add(TEXT("生命上限 = (100 + 体质×10 + (等级-1)×10) × (1 + 装备最大生命%) + 装备固定生命"));
                Out.Formulas.Add(FString::Printf(TEXT("体力上限 = (%.0f + 体质×%.0f + 装备体力) × 食物增益；暴击抵抗 = 体质%%"), T.BaseMaximum, T.PerConstitution));
            }
            else if (Key == TEXT("wis"))
            {
                Out.Kicker = TEXT("基础属性 · 魔防与回蓝");
                const int32 RifleW = Model->RifleEffect().Wisdom;
                if (RifleW > 0) Out.Breakdown.Add({ TEXT("技能常驻 · 步枪精通"), FString::Printf(TEXT("+%d"), RifleW), ColdSteelStatusTooltip::ERowTone::Positive });
                Out.Impacts.Add({ TEXT("魔法上限"), FString::Printf(TEXT("+%.0f"), TotalVal * 10.0) });
                Out.Impacts.Add({ TEXT("基础魔防"), FString::Printf(TEXT("+%d"), FMath::FloorToInt(TotalVal * 1.2)) });
                Out.Impacts.Add({ TEXT("魔法恢复"), FString::Printf(TEXT("+%.2f/秒"), TotalVal * 0.08) });
                Out.Impacts.Add({ TEXT("基础魔攻"), FString::Printf(TEXT("+%d"), FMath::FloorToInt(TotalVal * 0.5)) });
                Out.Formulas.Add(TEXT("基础魔防 = 向下取整(精神×1.2 + 智力×0.3)"));
                Out.Formulas.Add(TEXT("魔法恢复 = 1 + 精神×0.08 + 智力×0.02（战斗中持续恢复）。"));
            }
            else // luck
            {
                Out.Kicker = TEXT("基础属性 · 暴击倾向");
                const int32 CritL = Model->CriticalStrikeEffect().Luck;
                if (CritL > 0) Out.Breakdown.Add({ TEXT("技能常驻 · 暴击技能"), FString::Printf(TEXT("+%d"), CritL), ColdSteelStatusTooltip::ERowTone::Positive });
                Out.Impacts.Add({ TEXT("基础暴击率"), FString::Printf(TEXT("%.0f%%"), FMath::FloorToDouble(2.0 + TotalVal)) });
                Out.Formulas.Add(TEXT("基础暴击率 = 向下取整(2 + 幸运)%；随机暴击率 = max(0, 暴击率 - 目标暴击抵抗)。"));
                Out.Formulas.Add(TEXT("武器与法术均可触发随机暴击；头部要害命中不重复叠加暴击倍率。"));
            }

            AppendAttributeMultipliers(Model, AttrName, Out);
            if (Out.bDangerTheme)
            {
                Out.Badge = FString::Printf(TEXT("减益生效 ×%.2f"), AttrMul);
            }
            else if (FMath::Abs(Extra) > 0.05)
            {
                Out.Badge = FString::Printf(TEXT("基础 %d · 额外 %s"), BaseAlloc, *FmtSigned(Extra, 1));
            }
            else
            {
                Out.Badge = FString::Printf(TEXT("纯基础 %d"), BaseAlloc);
            }
            return;
        }

        // ---- 2. Combat Derived Stats ----
        if (Key == TEXT("def") || Key == TEXT("mdef"))
        {
            const bool bMagic = Key == TEXT("mdef");
            const float TotalDef = Model->Derived(bMagic ? TEXT("mdef") : TEXT("def"));
            const float MitigationPct = (FMath::Max(0.f, TotalDef) / (FMath::Max(0.f, TotalDef) + 60.f)) * 100.f;
            Out.Kicker = bMagic ? TEXT("战斗属性 · 魔法承伤减免") : TEXT("战斗属性 · 物理承伤减免");
            Out.Badge = FString::Printf(TEXT("%s减伤 %.1f%%"), bMagic ? TEXT("魔法") : TEXT("物理"), MitigationPct);

            const double Str = Model->Attribute(TEXT("str"));
            const double Con = Model->Attribute(TEXT("con"));
            const double IntVal = Model->Attribute(TEXT("intt"));
            const double Wis = Model->Attribute(TEXT("wis"));
            const double AttrBase = bMagic ? FMath::FloorToDouble(Wis * 1.2 + IntVal * 0.3) : FMath::FloorToDouble(Con * 1.2 + Str * 0.3);
            Out.Breakdown.Add({ bMagic ? TEXT("属性基础（精神×1.2 + 智力×0.3）") : TEXT("属性基础（体质×1.2 + 力量×0.3）"),
                FString::Printf(TEXT("%.0f"), AttrBase), ColdSteelStatusTooltip::ERowTone::Neutral });

            // Separate armor vs active offhand shield (with shield mastery bonus)
            double ArmorSum = 0.0, ShieldSum = 0.0;
            const double ShieldMul = 1.0 + Model->ShieldDefenseBonusRatio();
            if (auto* Enh = Model->GetGameInstance() ? Model->GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>() : nullptr)
            {
                const auto& Profile = Model->ProfileView();
                for (const FColdSteelItem& Item : Profile.Items)
                {
                    if (Item.Place != 1) continue;
                    const bool bShield = ColdSteelInventory::IsShield(Item);
                    if (bShield && (Model->ActiveProductionTool() || Item.Cell != (Profile.ActiveWeaponSlot == 6 ? 8 : 11) || ColdSteelInventory::Locked(Profile.Items, Item.Cell)))
                        continue;
                    const double D = bMagic ? Enh->MagicDefense(Item) : Enh->Defense(Item);
                    if (bShield) ShieldSum += FMath::FloorToDouble(D * ShieldMul);
                    else ArmorSum += D;
                }
                if (ArmorSum > 0.01) Out.Breakdown.Add({ TEXT("防具与强化防御"), FmtSigned(ArmorSum, 0), ColdSteelStatusTooltip::ERowTone::Positive });
                if (ShieldSum > 0.01)
                {
                    const FString ShieldLbl = ShieldMul > 1.001
                        ? FString::Printf(TEXT("副手盾牌（含盾牌精通+%.0f%%）"), (ShieldMul - 1.0) * 100.0)
                        : TEXT("副手盾牌");
                    Out.Breakdown.Add({ ShieldLbl, FmtSigned(ShieldSum, 0), ColdSteelStatusTooltip::ERowTone::Positive });
                }
                if (!bMagic)
                {
                    if (const FColdSteelItem* Eq = Model->Equipped())
                    {
                        const double CraftPct = Enh->CraftEffect(*Eq, TEXT("defensePercent"));
                        if (FMath::Abs(CraftPct) > 0.001)
                        {
                            Out.Breakdown.Add({ TEXT("武器工艺防御词缀"), FmtSigned(CraftPct * 100.0, 0, TEXT("%")), CraftPct > 0.0 ? ColdSteelStatusTooltip::ERowTone::Positive : ColdSteelStatusTooltip::ERowTone::Negative });
                        }
                    }
                }
            }
            if (const auto* Jingang = UJingangRuneComponent::From(Model))
            {
                const float JMul = Jingang->DefenseMultiplier();
                if (!FMath::IsNearlyEqual(JMul, 1.f, 0.001f))
                {
                    Out.Breakdown.Add({ TEXT("金刚符文倍率"), FString::Printf(TEXT("×%.2f"), JMul), ColdSteelStatusTooltip::ERowTone::Gold });
                }
            }
            if (const auto* Pawn = Model->RuntimePawn())
            {
                if (const auto* Ice = Pawn->FindComponentByClass<UFPSIceArmorComponent>())
                {
                    const float IceBonus = Ice->DefenseBonus(bMagic);
                    if (IceBonus > 0.01f)
                    {
                        Out.Breakdown.Add({ TEXT("冰甲术护盾防御"), FmtSigned(IceBonus, 0), ColdSteelStatusTooltip::ERowTone::Positive });
                    }
                }
            }
            if (!bMagic)
            {
                const double MeleeDefMul = ColdSteelMelee::EquippedModifiers(Model).PhysicalDefenseMultiplier;
                if (!FMath::IsNearlyEqual(MeleeDefMul, 1.0, 0.001))
                {
                    Out.Breakdown.Add({ TEXT("近战武器防御倍率"), FString::Printf(TEXT("×%.2f"), MeleeDefMul), MeleeDefMul > 1.0 ? ColdSteelStatusTooltip::ERowTone::Positive : ColdSteelStatusTooltip::ERowTone::Negative });
                }
            }

            Out.Conclusion = FString::Printf(
                TEXT("当前对常规%s伤害减免 %.1f%%（实际承伤 %.1f%%）；破甲/腐蚀优先扣减防御，单次最终承伤不低于原伤害 10%%，格挡随后独立结算。"),
                bMagic ? TEXT("魔法") : TEXT("物理"), MitigationPct, 100.f - MitigationPct);
            Out.Formulas.Add(bMagic
                ? TEXT("总魔防 = (基础魔防 + 防具与盾牌) × 金刚倍率 + 冰甲术")
                : TEXT("总物防 = (基础物防 + 防具与盾牌) × 工艺/金刚/近战倍率 + 冰甲术"));
            Out.Formulas.Add(TEXT("减伤公式：承伤 = 向下取整(原伤害 × 60 ÷ (防御 + 60))"));
            return;
        }

        if (Key == TEXT("atk"))
        {
            Out.Kicker = TEXT("战斗属性 · 物理基础攻击");
            const double BaseAtk = CoreCombatFormula::Round(10.0 + Model->Attribute(TEXT("str")) * 0.05 + Model->Attribute(TEXT("dex")) * 0.10);
            const double EquipAtk = CoreCombatFormula::Round(Model->EquipmentBonus(TEXT("atk")));
            const auto MeleeMod = ColdSteelMelee::EquippedModifiers(Model);
            const float FoodMul = Model->FoodPhysicalAttackMultiplier();
            const float FoodPhysDmgMul = Model->FoodPhysicalDamageMultiplier();
            const double HammerMul = RuneboundHammer::AttackMultiplier(Model->ProfileView(), TEXT("atk"));
            double FirearmAtkMul = 1.0;
            if (const auto* Firearm = Model->ActiveProductionTool() ? nullptr : Model->ActiveFirearm())
                if (const auto* G = Model->GetGameInstance() ? Model->GetGameInstance()->GetSubsystem<UGunsmithSystem>() : nullptr)
                    FirearmAtkMul = G->Calculate(Firearm->Definition, G->Installed(*Firearm)).FirearmPhysicalAttackMultiplier;
            Out.Breakdown.Add({ TEXT("属性基础（10 + 力量×0.05 + 敏捷×0.10）"), FString::Printf(TEXT("%.0f"), BaseAtk), ColdSteelStatusTooltip::ERowTone::Neutral });
            if (FMath::Abs(EquipAtk) > 0.01) Out.Breakdown.Add({ TEXT("装备物理攻击"), FmtSigned(EquipAtk, 0), EquipAtk > 0.0 ? ColdSteelStatusTooltip::ERowTone::Positive : ColdSteelStatusTooltip::ERowTone::Negative });
            if (FMath::Abs(MeleeMod.PhysicalAttackAdd) > 0.01) Out.Breakdown.Add({ TEXT("近战武器附带物攻"), FmtSigned(MeleeMod.PhysicalAttackAdd, 0), ColdSteelStatusTooltip::ERowTone::Positive });
            if (!FMath::IsNearlyEqual(MeleeMod.PhysicalAttackMultiplier, 1.0, 0.001)) Out.Breakdown.Add({ TEXT("近战武器物攻倍率"), FString::Printf(TEXT("×%.2f"), MeleeMod.PhysicalAttackMultiplier), ColdSteelStatusTooltip::ERowTone::Gold });
            if (!FMath::IsNearlyEqual(FirearmAtkMul, 1.0, 0.001)) Out.Breakdown.Add({ TEXT("枪械改造物攻倍率"), FString::Printf(TEXT("×%.2f"), FirearmAtkMul), ColdSteelStatusTooltip::ERowTone::Gold });
            if (FoodMul > 1.001f) Out.Breakdown.Add({ TEXT("酒饮与菜肴物理攻击增益"), FString::Printf(TEXT("+%.0f%% (×%.2f)"), (FoodMul - 1.f) * 100.f, FoodMul), ColdSteelStatusTooltip::ERowTone::Positive });
            if (FoodPhysDmgMul > 1.001f) Out.Breakdown.Add({ TEXT("菜肴与酒饮物理伤害增益（结算）"), FString::Printf(TEXT("+%.0f%% (×%.2f)"), (FoodPhysDmgMul - 1.f) * 100.f, FoodPhysDmgMul), ColdSteelStatusTooltip::ERowTone::Gold });
            if (!FMath::IsNearlyEqual(HammerMul, 1.0, 0.001)) Out.Breakdown.Add({ TEXT("符文锤物攻倍率"), FString::Printf(TEXT("×%.2f"), HammerMul), ColdSteelStatusTooltip::ERowTone::Gold });
            const float HunterAtkMul = UHK416SilentHunterPulseComponent::AttackMultiplierFor(Model);
            if (HunterAtkMul > 1.001f) Out.Breakdown.Add({ TEXT("寂静猎手 · 现身"), FString::Printf(TEXT("+%.0f%% (×%.2f)"), (HunterAtkMul - 1.f) * 100.f, HunterAtkMul), ColdSteelStatusTooltip::ERowTone::Gold });
            Out.Formulas.Add(TEXT("基础物攻 = 四舍五入(10 + 力量×0.05 + 敏捷×0.10) + 装备物攻，再乘近战与酒饮倍率。"));
            Out.Formulas.Add(TEXT("枪械、近战与弓的最终单次伤害见右侧「当前武器实值」。"));
            return;
        }

        if (Key == TEXT("matk"))
        {
            Out.Kicker = TEXT("战斗属性 · 魔法基础攻击");
            const double BaseMatk = FMath::FloorToDouble(Model->Attribute(TEXT("intt")) * 1.5 + Model->Attribute(TEXT("wis")) * 0.5);
            const double EquipBonus = CoreCombatFormula::Round(Model->EquipmentBonus(TEXT("matk")));
            const double StaffMatk = Model->EquipmentMagicAttack();
            Out.Breakdown.Add({ TEXT("属性基础（智力×1.5 + 精神×0.5）"), FString::Printf(TEXT("%.0f"), BaseMatk), ColdSteelStatusTooltip::ERowTone::Neutral });
            if (StaffMatk > 0.01) Out.Breakdown.Add({ TEXT("法杖与法系装备魔攻"), FmtSigned(StaffMatk, 0), ColdSteelStatusTooltip::ERowTone::Positive });
            if (FMath::Abs(EquipBonus) > 0.01) Out.Breakdown.Add({ TEXT("其他装备词缀魔攻"), FmtSigned(EquipBonus, 0), EquipBonus > 0.0 ? ColdSteelStatusTooltip::ERowTone::Positive : ColdSteelStatusTooltip::ERowTone::Negative });
            const float FoodMag = Model->FoodMagicDamageMultiplier();
            if (FoodMag > 1.001f) Out.Breakdown.Add({ TEXT("食物魔法伤害增益（施法结算）"), FString::Printf(TEXT("+%.0f%%"), (FoodMag - 1.f) * 100.f), ColdSteelStatusTooltip::ERowTone::Gold });
            const float HunterMatkMul = UHK416SilentHunterPulseComponent::AttackMultiplierFor(Model);
            if (HunterMatkMul > 1.001f) Out.Breakdown.Add({ TEXT("寂静猎手 · 现身"), FString::Printf(TEXT("+%.0f%% (×%.2f)"), (HunterMatkMul - 1.f) * 100.f, HunterMatkMul), ColdSteelStatusTooltip::ERowTone::Gold });
            const double DungeonMagDmg = Model->DungeonEffect(TEXT("magicDamagePercent"));
            if (FMath::Abs(DungeonMagDmg) > 0.01) Out.Breakdown.Add({ TEXT("地牢事件魔法伤害修正（施法结算）"), FmtSigned(DungeonMagDmg, 0, TEXT("%")), DungeonMagDmg > 0.0 ? ColdSteelStatusTooltip::ERowTone::Positive : ColdSteelStatusTooltip::ERowTone::Negative });
            const double ItemCooldown = ColdSteelBasicScrolls::ActiveSpellCooldownBonus(*Model);
            if (ItemCooldown < 0.) Out.Breakdown.Add({ TEXT("魔力充沛的 · 魔法技能冷却"), FmtSigned(ItemCooldown * 100., 0, TEXT("%")), ERowTone::Positive });
            const double DungeonMagCd = Model->DungeonEffect(TEXT("magicCooldownPercent"));
            if (FMath::Abs(DungeonMagCd) > 0.01) Out.Breakdown.Add({ TEXT("地牢事件魔法冷却修正（不含武技）"), FmtSigned(DungeonMagCd, 0, TEXT("%")), DungeonMagCd < 0.0 ? ColdSteelStatusTooltip::ERowTone::Positive : ColdSteelStatusTooltip::ERowTone::Negative });
            Out.Formulas.Add(TEXT("总魔攻 = 向下取整(智力×1.5 + 精神×0.5) + 装备魔攻 + 法杖魔攻。"));
            return;
        }

        if (Key == TEXT("crit"))
        {
            Out.Kicker = TEXT("战斗属性 · 随机暴击率");
            const double BaseCrit = FMath::FloorToDouble(2.0 + Model->Attribute(TEXT("luck")));
            const double EquipCrit = CoreCombatFormula::Round(Model->EquipmentBonus(TEXT("crit")));
            const double MeleeCrit = ColdSteelMelee::EquippedModifiers(Model).CriticalChanceAdd;
            const double HasteCrit = LightningHaste::CritChanceBonus(Model->RuntimePawn());
            const double FoodCrit = Model->FoodCritRateBonusPercent();
            Out.Breakdown.Add({ TEXT("属性基础（2 + 幸运）"), FString::Printf(TEXT("%.0f%%"), BaseCrit), ColdSteelStatusTooltip::ERowTone::Neutral });
            if (FMath::Abs(EquipCrit) > 0.01) Out.Breakdown.Add({ TEXT("装备暴击率"), FmtSigned(EquipCrit, 0, TEXT("%")), ColdSteelStatusTooltip::ERowTone::Positive });
            if (FMath::Abs(MeleeCrit) > 0.01) Out.Breakdown.Add({ TEXT("近战武器暴击率"), FmtSigned(MeleeCrit, 0, TEXT("%")), ColdSteelStatusTooltip::ERowTone::Positive });
            if (HasteCrit > 0.01) Out.Breakdown.Add({ TEXT("雷霆疾行增益"), FmtSigned(HasteCrit, 0, TEXT("%")), ColdSteelStatusTooltip::ERowTone::Gold });
            if (FoodCrit > 0.01) Out.Breakdown.Add({ TEXT("菜肴暴击率增益"), FmtSigned(FoodCrit, 1, TEXT("%")), ColdSteelStatusTooltip::ERowTone::Gold });
            if (const auto* Am = UA762AmethystComponent::From(Model); Am && Am->CritRateBonusPercent() > 0.01f)
            {
                Out.Breakdown.Add({ TEXT("魔力紫水晶（5层）"), FmtSigned(Am->CritRateBonusPercent(), 0, TEXT("%")), ColdSteelStatusTooltip::ERowTone::Gold });
            }
            Out.Formulas.Add(TEXT("随机暴击率 = max(0, 暴击率 - 目标暴击抵抗)；头部要害可独立触发暴击。"));
            return;
        }

        if (Key == TEXT("critMultiplier"))
        {
            Out.Kicker = TEXT("战斗属性 · 暴击伤害倍率");
            const double Bonus = Model->CriticalStrikeEffect().CriticalDamageBonus;
            const double HunterCritDmg = UHK416SilentHunterPulseComponent::CritDamageBonusFor(Model->RuntimePawn());
            const double DawnCritDmg = UM16DawnVerdictComponent::CritDamageBonusFor(Model->RuntimePawn());
            const double BaseCritBonus = FMath::Max(0.0, Bonus - HunterCritDmg - DawnCritDmg);
            Out.Breakdown.Add({ TEXT("基础暴击倍率"), TEXT("1.00×"), ColdSteelStatusTooltip::ERowTone::Neutral });
            Out.Breakdown.Add({ TEXT("暴击技能与装备暴击伤害"), FString::Printf(TEXT("+%.0f%%"), BaseCritBonus * 100.0), ColdSteelStatusTooltip::ERowTone::Positive });
            if (HunterCritDmg > 0.001) Out.Breakdown.Add({ TEXT("寂静猎手 · 现身"), FString::Printf(TEXT("+%.0f%%"), HunterCritDmg * 100.0), ColdSteelStatusTooltip::ERowTone::Gold });
            if (DawnCritDmg > 0.001) Out.Breakdown.Add({ TEXT("晨曦裁决 · 圣律"), FString::Printf(TEXT("+%.0f%%"), DawnCritDmg * 100.0), ColdSteelStatusTooltip::ERowTone::Gold });
            Out.Formulas.Add(TEXT("暴击倍率 = 1 + 暴击伤害加成；随机暴击与要害命中只应用一次，步枪要害倍率独立相乘。"));
            return;
        }

        if (Key == TEXT("critRes"))
        {
            Out.Kicker = TEXT("战斗属性 · 暴击抵抗");
            const double BaseRes = FMath::FloorToDouble(Model->Attribute(TEXT("con")));
            const double EquipRes = CoreCombatFormula::Round(Model->EquipmentBonus(TEXT("critRes")));
            const double SetRes = Model->SetEffect(TEXT("critRes"));
            Out.Breakdown.Add({ TEXT("体质基础抵抗"), FString::Printf(TEXT("%.0f%%"), BaseRes), ColdSteelStatusTooltip::ERowTone::Neutral });
            if (FMath::Abs(EquipRes) > 0.01) Out.Breakdown.Add({ TEXT("装备暴击抵抗"), FmtSigned(EquipRes, 0, TEXT("%")), ColdSteelStatusTooltip::ERowTone::Positive });
            if (FMath::Abs(SetRes) > 0.01) Out.Breakdown.Add({ TEXT("套装暴击抵抗"), FmtSigned(SetRes, 0, TEXT("%")), ColdSteelStatusTooltip::ERowTone::Gold });
            Out.Formulas.Add(TEXT("受击时直接抵消攻击者的随机暴击率，最低将对方随机暴击率压至 0%。"));
            return;
        }

        if (Key == TEXT("aspd"))
        {
            Out.Kicker = TEXT("战斗属性 · 近战攻速倍率");
            const double DexMul = 1.0 + Model->Attribute(TEXT("dex")) * 0.02;
            const double EquipSpd = Model->EquipmentBonus(TEXT("meleeAttackSpeed"));
            const float BerserkMul = Model->BerserkAttackSpeedMultiplier();
            const float InspireMul = Model->MagicInspirationAttackSpeedMultiplier();
            Out.Breakdown.Add({ TEXT("敏捷基础（1 + 敏捷×0.02）"), FString::Printf(TEXT("%.2f×"), DexMul), ColdSteelStatusTooltip::ERowTone::Neutral });
            if (FMath::Abs(EquipSpd) > 0.001) Out.Breakdown.Add({ TEXT("装备近战攻速"), FmtSigned(EquipSpd * 100.0, 0, TEXT("%")), EquipSpd > 0.0 ? ColdSteelStatusTooltip::ERowTone::Positive : ColdSteelStatusTooltip::ERowTone::Negative });
            if (!FMath::IsNearlyEqual(BerserkMul, 1.f, 0.001f)) Out.Breakdown.Add({ TEXT("狂暴攻速倍率"), FString::Printf(TEXT("×%.2f"), BerserkMul), ColdSteelStatusTooltip::ERowTone::Gold });
            if (!FMath::IsNearlyEqual(InspireMul, 1.f, 0.001f)) Out.Breakdown.Add({ TEXT("魔法灵感攻速倍率"), FString::Printf(TEXT("×%.2f"), InspireMul), ColdSteelStatusTooltip::ERowTone::Gold });
            Out.Formulas.Add(TEXT("仅作用于近战武器与徒手挥击周期；枪械射击间隔取武器基础与配件/附魔值。"));
            return;
        }

        if (Key == TEXT("moveSpeed") || Key == TEXT("moveSpeedDetail") || Key == TEXT("moveMul"))
        {
            const double EquipmentMove = Model->EquipmentBonus(ColdSteelBasicScrolls::MoveKey);
            const auto* Boots = Model->Equipped(13);
            const double Swift = Boots ? ColdSteelBasicScrolls::Effect(*Boots, ColdSteelBasicScrolls::MoveKey) : 0.;
            const double OtherMove = EquipmentMove - Swift;
            if (Swift > 0.) Out.Breakdown.Add({ TEXT("极速的 · 鞋子"), FmtSigned(Swift * 100., 0, TEXT("%")), ERowTone::Positive });
            if (!FMath::IsNearlyZero(OtherMove)) Out.Breakdown.Add({ TEXT("装备移动速度"), FmtSigned(OtherMove * 100., 1, TEXT("%")), OtherMove > 0. ? ERowTone::Positive : ERowTone::Negative });
        }
        if (Key == TEXT("moveSpeed") || Key == TEXT("moveSpeedDetail"))
        {
            Out.Kicker = Key == TEXT("moveSpeed") ? TEXT("移动能力 · 站立步行") : TEXT("移动能力 · 站立奔跑");
            const float PistolMul = Model->PistolMovementMultiplier();
            const float MGMul = Model->MachineGunMovementMultiplier();
            const float FoodMul = Model->FoodMoveSpeedMultiplier();
            if (PistolMul > 1.001f) Out.Breakdown.Add({ TEXT("手枪精通持械提速"), FString::Printf(TEXT("+%.0f%%"), (PistolMul - 1.f) * 100.f), ColdSteelStatusTooltip::ERowTone::Positive });
            if (MGMul < 0.999f) Out.Breakdown.Add({ TEXT("机枪持械减速"), FString::Printf(TEXT("-%.0f%%"), (1.f - MGMul) * 100.f), ColdSteelStatusTooltip::ERowTone::Negative });
            if (FoodMul > 1.001f) Out.Breakdown.Add({ TEXT("饮品移速增益"), FString::Printf(TEXT("+%.0f%%"), (FoodMul - 1.f) * 100.f), ColdSteelStatusTooltip::ERowTone::Positive });
            if (const auto* Am = UA762AmethystComponent::From(Model); Am && Am->MoveSpeedMultiplier() > 1.001f)
            {
                Out.Breakdown.Add({ TEXT("魔力紫水晶（20层）"), FString::Printf(TEXT("+%.0f%%"), (Am->MoveSpeedMultiplier() - 1.f) * 100.f), ColdSteelStatusTooltip::ERowTone::Gold });
            }
            const float HunterMoveMul = UHK416SilentHunterPulseComponent::MoveSpeedMultiplierFor(Model->RuntimePawn());
            if (HunterMoveMul > 1.001f) Out.Breakdown.Add({ TEXT("寂静猎手 · 猎手"), FString::Printf(TEXT("+%.0f%%"), (HunterMoveMul - 1.f) * 100.f), ColdSteelStatusTooltip::ERowTone::Gold });
            Out.Formulas.Add(TEXT("读取角色当前步行/冲刺配置上限并乘持械与饮品倍率；不含滑铲、开镜或过渡状态。"));
            return;
        }

        // ---- 3. Core Vitals & Survival ----
        if (Key == TEXT("hp"))
        {
            Out.Kicker = TEXT("核心资源 · 生命与回复");
            const float Regen = Model->Derived(TEXT("hpRegen"));
            const auto Aura = Model->ActiveMountAura();
            Out.Badge = (Regen >= 0.f) ? FString::Printf(TEXT("恢复 +%.2f/秒"), Regen) : FString::Printf(TEXT("流失 %.2f/秒"), Regen);
            Out.Breakdown.Add({ TEXT("基础自然恢复"), TEXT("+1.00/秒"), ColdSteelStatusTooltip::ERowTone::Neutral });
            const double TribFlat = Model->TributeEffect(TEXT("hpRegenFlat"));
            const double DungFlat = Model->DungeonEffect(TEXT("hpRegenFlat"));
            if (TribFlat + DungFlat > 0.01) Out.Breakdown.Add({ TEXT("祭品/地牢固定恢复"), FmtSigned(TribFlat + DungFlat, 2, TEXT("/秒")), ColdSteelStatusTooltip::ERowTone::Positive });
            const double DungHpRegenPct = Model->DungeonEffect(TEXT("hpRegenPercent"));
            if (FMath::Abs(DungHpRegenPct) > 0.01) Out.Breakdown.Add({ TEXT("地牢自然回复倍率"), FmtSigned(DungHpRegenPct, 0, TEXT("%")), DungHpRegenPct > 0 ? ColdSteelStatusTooltip::ERowTone::Positive : ColdSteelStatusTooltip::ERowTone::Negative });
            const double DungMaxHpPct = Model->DungeonEffect(TEXT("hpRegenMaxHpPercent"));
            if (DungMaxHpPct > 0.001) Out.Breakdown.Add({ TEXT("荧光菌群持续回复"), FString::Printf(TEXT("+%.1f%%最大生命/秒（+%.2f/秒）"), DungMaxHpPct, Model->Derived(TEXT("maxHp")) * (DungMaxHpPct / 100.0)), ColdSteelStatusTooltip::ERowTone::Positive });
            else if (DungMaxHpPct < -0.001) Out.Breakdown.Add({ TEXT("地牢诅咒持续流失"), FString::Printf(TEXT("%.1f%%最大生命/秒（%.2f/秒）"), DungMaxHpPct, Model->Derived(TEXT("maxHp")) * (DungMaxHpPct / 100.0)), ColdSteelStatusTooltip::ERowTone::Negative });
            if (Aura.PlayerHealthRegenBonus > 0.001f) Out.Breakdown.Add({ TEXT("战马坐骑光环"), FString::Printf(TEXT("+%.0f%%"), Aura.PlayerHealthRegenBonus * 100.f), ColdSteelStatusTooltip::ERowTone::Gold });
            Out.Formulas.Add(TEXT("生命上限 = (100 + 体质×10 + (等级-1)×10) × (1 + 装备最大生命%) + 装备固定生命。"));
            return;
        }

        if (Key == TEXT("mp"))
        {
            Out.Kicker = TEXT("核心资源 · 魔法与回蓝");
            const float Regen = Model->Derived(TEXT("mpRegen"));
            const auto Aura = Model->ActiveMountAura();
            const auto* Am = UA762AmethystComponent::From(Model);
            const float AmDrain = (Am && Am->ShouldDrainMana() && !Model->HasInfiniteMana())
                ? (A762Amethyst::ZeroStackManaDrainPerSecond * static_cast<float>(Model->Derived(TEXT("maxMp")))) : 0.f;
            const float NetRegen = Regen - AmDrain;
            Out.Badge = (NetRegen >= 0.f) ? FString::Printf(TEXT("恢复 +%.2f/秒"), NetRegen) : FString::Printf(TEXT("流失 %.2f/秒"), NetRegen);
            if (NetRegen < 0.f) Out.bBadgeDanger = true;
            Out.Breakdown.Add({ TEXT("基础回蓝（1 + 精神×0.08 + 智力×0.02）"), FString::Printf(TEXT("%.2f/秒"), 1.0 + Model->Attribute(TEXT("wis")) * 0.08 + Model->Attribute(TEXT("intt")) * 0.02), ColdSteelStatusTooltip::ERowTone::Neutral });
            const double DungMpRegenPct = Model->DungeonEffect(TEXT("mpRegenPercent"));
            if (FMath::Abs(DungMpRegenPct) > 0.01) Out.Breakdown.Add({ TEXT("地牢自然回复倍率"), FmtSigned(DungMpRegenPct, 0, TEXT("%")), DungMpRegenPct > 0 ? ColdSteelStatusTooltip::ERowTone::Positive : ColdSteelStatusTooltip::ERowTone::Negative });
            if (Aura.PlayerManaRegenBonus > 0.001f) Out.Breakdown.Add({ TEXT("灵驹坐骑光环"), FString::Printf(TEXT("+%.0f%%"), Aura.PlayerManaRegenBonus * 100.f), ColdSteelStatusTooltip::ERowTone::Gold });
            if (AmDrain > 0.001f) Out.Breakdown.Add({ TEXT("魔力紫水晶（0层渴求）"), FString::Printf(TEXT("-1%%最大魔法/秒（-%.2f/秒）"), AmDrain), ColdSteelStatusTooltip::ERowTone::Negative });
            Out.Formulas.Add(TEXT("魔法上限 = (100 + 精神×10 + 智力×5 + (等级-1)×10) × (1 + 装备最大魔法%) + 固定加成；战斗中持续恢复。"));
            return;
        }

        if (Key == TEXT("stamina"))
        {
            Out.Kicker = TEXT("核心资源 · 体力消耗与恢复");
            const auto& T = Model->StaminaSettings();
            Out.Badge = FString::Printf(TEXT("恢复 +%.1f/秒"), Model->StaminaRecoveryRate());
            Out.Breakdown.Add({ TEXT("恢复延迟"), FString::Printf(TEXT("%.1f s"), T.RecoveryDelay), ColdSteelStatusTooltip::ERowTone::Neutral });
            Out.Breakdown.Add({ TEXT("冲刺消耗"), FString::Printf(TEXT("%.1f/秒"), Model->SprintStaminaPerSecond()), ColdSteelStatusTooltip::ERowTone::Neutral });
            Out.Breakdown.Add({ TEXT("近战基础 / 采集基础"), FString::Printf(TEXT("%.1f / %.1f"), T.MeleeCost, T.HarvestCost), ColdSteelStatusTooltip::ERowTone::Neutral });
            const double DungStamRegenPct = Model->DungeonEffect(TEXT("staminaRegenPercent"));
            if (FMath::Abs(DungStamRegenPct) > 0.01) Out.Breakdown.Add({ TEXT("地牢体力恢复倍率"), FmtSigned(DungStamRegenPct, 0, TEXT("%")), DungStamRegenPct > 0 ? ColdSteelStatusTooltip::ERowTone::Positive : ColdSteelStatusTooltip::ERowTone::Negative });
            Out.Formulas.Add(FString::Printf(TEXT("体力上限 = (%.0f + 体质×%.0f + 装备加成) × 食物增益 %.2f。"), T.BaseMaximum, T.PerConstitution, Model->FoodStaminaMaximumMultiplier()));
            return;
        }

        if (Key == TEXT("exp"))
        {
            Out.Kicker = TEXT("角色成长 · 经验与等级");
            Out.Badge = FString::Printf(TEXT("当前 Lv.%d"), Model->Level);
            Out.Breakdown.Add({ TEXT("当前经验"), FString::Printf(TEXT("%lld"), Model->Experience()), ColdSteelStatusTooltip::ERowTone::Gold });
            Out.Breakdown.Add({ TEXT("升级门槛"), FString::Printf(TEXT("%lld"), Model->MaxExperience()), ColdSteelStatusTooltip::ERowTone::Neutral });
            Out.Breakdown.Add({ TEXT("距离升级还差"), FString::Printf(TEXT("%lld"), FMath::Max<int64>(0, Model->MaxExperience() - Model->Experience())), ColdSteelStatusTooltip::ERowTone::Positive });
            Out.Formulas.Add(TEXT("升级经验 = (20 + 等级×20 + 等级²×12) × 8；每升 1 级获得 3 点自由属性点，溢出经验自动保留。"));
            return;
        }

        if (Key == TEXT("food") || Key == TEXT("water") || Key == TEXT("sanity"))
        {
            Out.Kicker = TEXT("生存指标 · 实时体征");
            if (Key == TEXT("food"))
            {
                Out.Formulas.Add(TEXT("正常状态下约 1 个游戏日耗尽；低于 25% 预警，归零后每秒损失 10% 最大生命。"));
            }
            else if (Key == TEXT("water"))
            {
                Out.Formulas.Add(TEXT("消耗速率为饱腹的两倍（约半个游戏日耗尽）；归零后每秒损失 10% 最大生命。"));
            }
            else
            {
                Out.Formulas.Add(TEXT("SAN 归零将触发精神崩溃：所有动作消耗 ×2、六维基础属性 -50%。通过休息或营火恢复。"));
            }
            return;
        }

        // ---- 4. Recovery & Mobility ----
        if (Key == TEXT("dodgeCost"))
        {
            Out.Kicker = TEXT("行动明细 · 闪避");
            Out.Formulas.Add(TEXT("闪避消耗随「闪避」技能等级与装备/食物动作体力消耗倍率降低；未习得前无法施展。"));
            return;
        }
        if (Key == TEXT("sprintCost"))
        {
            Out.Kicker = TEXT("行动明细 · 冲刺");
            Out.Formulas.Add(TEXT("按住 Shift 奔跑期间每秒消耗的体力，受动作体力减耗词缀影响。"));
            return;
        }
        if (Key == TEXT("reloadSpeed"))
        {
            Out.Kicker = TEXT("行动明细 · 枪械换弹");
            const auto Factors = ColdSteelWeaponStats::ActiveReloadFactors(Model);
            Out.Value = FString::Printf(TEXT("%.2f×"), Factors.Total());
            const auto AddSpeed = [&](const TCHAR* Label, double Bonus)
            {
                if (FMath::IsNearlyZero(Bonus, .00001)) return;
                Out.Breakdown.Add({Label, FString::Printf(TEXT("%+.1f%%"), Bonus * 100.),
                    Bonus > 0. ? ERowTone::Positive : ERowTone::Negative});
            };
            AddSpeed(TEXT("敏捷"), Factors.Dexterity);
            AddSpeed(TEXT("巧手"), Factors.Skills.DexterousHands);
            AddSpeed(TEXT("雷电迅捷"), Factors.Skills.LightningHaste);
            AddSpeed(TEXT("复仇飞盾 · 单手协战"), Factors.Skills.ShieldThrow);
            AddSpeed(TEXT("地牢增益"), Factors.Skills.Dungeon);
            AddSpeed(TEXT("装备"), Factors.EquipmentBonus);
            AddSpeed(TEXT("套装"), Factors.SetBonus);
            AddSpeed(TEXT("副手盾牌"), Factors.Shield);
            AddSpeed(TEXT("魔力紫水晶"), Factors.Amethyst);
            AddSpeed(TEXT("枪械附魔"), Factors.Weapon.Enchantment);
            AddSpeed(TEXT("枪械工艺"), Factors.Weapon.Craft);
            Out.Formulas.Add(TEXT("换弹耗时 = 配件修正后耗时 ÷（1 + 换弹速度加成之和）。普通与空仓分别计算。"));
            Out.Formulas.Add(TEXT("双持时面板显示主手，左右枪的附魔分别生效。"));
            return;
        }
        if (Key == TEXT("adsMul"))
        {
            Out.Kicker = TEXT("行动明细 · 开镜操控");
            Out.Formulas.Add(TEXT("由装备与套装 adsPercent 词缀叠加（范围 0.50× ~ 1.50×），数值越低开镜越快。"));
            return;
        }
        if (Key == TEXT("debuffDur"))
        {
            Out.Kicker = TEXT("行动明细 · 负面抗性");
            Out.Formulas.Add(TEXT("影响受到控制与负面状态时的持续时长（如骑士重板甲套装提供 0.75× 减益时长）。"));
            return;
        }
        if (Key == TEXT("moveMul"))
        {
            Out.Kicker = TEXT("行动明细 · 综合移速倍率");
            if (const auto* Am = UA762AmethystComponent::From(Model); Am && Am->MoveSpeedMultiplier() > 1.001f)
            {
                Out.Breakdown.Add({ TEXT("魔力紫水晶（20层）"), FString::Printf(TEXT("+%.0f%%"), (Am->MoveSpeedMultiplier() - 1.f) * 100.f), ColdSteelStatusTooltip::ERowTone::Gold });
            }
            const float HunterMoveMul = UHK416SilentHunterPulseComponent::MoveSpeedMultiplierFor(Model->RuntimePawn());
            if (HunterMoveMul > 1.001f) Out.Breakdown.Add({ TEXT("寂静猎手 · 猎手"), FString::Printf(TEXT("+%.0f%%"), (HunterMoveMul - 1.f) * 100.f), ColdSteelStatusTooltip::ERowTone::Gold });
            Out.Formulas.Add(TEXT("移动倍率计入装备与附魔、套装、地牢效果、持械和食物饮品的移动速度修正。"));
            return;
        }

        // ---- 5. Dynamic Weapon Rows & Adventure Records ----
        if (const FString* Dyn = DynamicContexts.Find(Key); Dyn && !Dyn->IsEmpty())
        {
            Out.Kicker = TEXT("当前武器实值");
            Out.Formulas.Add(*Dyn);
            return;
        }
        if (Key == TEXT("kills"))
        {
            Out.Kicker = TEXT("冒险记录 · 战斗统计");
            Out.Formulas.Add(TEXT("实际击杀怪物累计次数（每个敌人死亡只结算一次），随角色存档持久保存。"));
            return;
        }
        if (Key == TEXT("surviveDays"))
        {
            Out.Kicker = TEXT("冒险记录 · 世界历");
            Out.Formulas.Add(TEXT("读取当前世界权威天气时钟的日程天数（新手教程期间时间保持静止）。"));
            return;
        }
        if (Key == TEXT("learnedSkills"))
        {
            Out.Kicker = TEXT("冒险记录 · 技能进度");
            Out.Formulas.Add(TEXT("武器精通在装备对应品类武器时自动习得；武技与魔法通过导师、任务与探索习得（按 T 查看技能树）。"));
            return;
        }
        if (Key == TEXT("armorSet"))
        {
            Out.Kicker = TEXT("冒险记录 · 套装状态");
            Out.Formulas.Add(TEXT("统计护甲栏实际穿戴的同名套装件数；集齐整套后自动激活对应套装属性（悬停防具查看明细）。"));
            return;
        }
    }
