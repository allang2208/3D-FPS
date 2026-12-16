#include "ColdSteelItemTooltipData.h"
#include "../Items/TacticalPlans.h"
#include "ColdSteelConsumablePresentation.h"
#include "../Building/ForgingQuality.h"
#include "../Building/ForgingSystem.h"
#include "../Building/GunAssemblyQuality.h"
#include "ColdSteelFoodPresentation.h"
#include "../Items/FoodSpoilage.h"
#include "ColdSteelItemRarity.h"
#include "../Building/WoodworkingQuality.h"
#include "../Building/WoodworkingSystem.h"
#include "ColdSteelWeaponText.h"
#include "ColdSteelStaffModificationUI.h"
#include "../Combat/CombatItemFormula.h"
#include "ColdSteelStatusModel.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "ColdSteelEnhancementSystem.h"
#include "Engine/GameInstance.h"
#include "../Weapons/GunsmithSystem.h"
#include "../Weapons/FullAutoTrigger.h"
#include "../Weapons/MeleeWeaponStats.h"
#include "../Weapons/Kukri/KukriEnchantment.h"
#include "../Production/RuneboundHammerTuning.h"
#include "../Production/ThunderHammerTuning.h"
#include "../Production/WarhammerCombat.h"
#include "../Weapons/PojunGrip.h"
#include "../Weapons/ModularSwordVisual.h"
#include "../Weapons/WeaponStatEvaluation.h"
#include "../Weapons/Bow/BowStats.h"
#include "../Weapons/RuneSwordRhythm.h"
#include "../Weapons/RuneSwordThrustRhythm.h"
#include "../Weapons/RuneSwordCombatTuning.h"
#include "../Weapons/RuneSwordGuardTuning.h"
#include "../Weapons/AzureDragonReach.h"
#include "../Production/ProductionToolStats.h"
#include "../Production/ProductionToolEnhance.h"
#include "../Production/ProductionResource.h"
#include "../Production/ProductionTreeHealth.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonSerializer.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "UObject/UnrealType.h"

#include "ColdSteelTooltipFormatPrivate.h"
#include "../Building/TailoringQuality.h"
#include "../Building/TailoringSystem.h"

namespace ColdSteelTooltipPrivate
{
TArray<FColdSteelTooltipRow> AppendCraftQuality(const FColdSteelItem& I,UColdSteelStatusModel* Model,const J& O,FColdSteelTooltipContent& Out)
{
    TArray<FColdSteelTooltipRow> ForgeSummary;
    if(const J Forge=Object(O,TEXT("_forgeQuality")))
    {
        auto& C=Out.Cards.AddDefaulted_GetRef();C.Title=TEXT("锻造工艺");C.MinimumWidth=300;
        Row(C,ColdSteelWeaponText::ForgeQuality,String(Forge,TEXT("label"),TEXT("—")));
        const double Multiplier=ColdSteelForgeQuality::Multiplier(I);
        const double Percent=(Multiplier-1)*100;
        Row(C,ColdSteelWeaponText::ForgeDamageModifier,Signed(Percent,TEXT("%")),Percent>0?1:Percent<0?-1:0);
        ForgeSummary=C.Rows;
        const bool MaterialRules=Number(Forge,TEXT("version"))>=ColdSteelForgeQuality::Version;
        if(MaterialRules)
        {
            Row(C,TEXT("投入金属"),String(Forge,TEXT("materialName"),TEXT("—")));
            Row(C,TEXT("材质保底"),Signed(Number(Forge,TEXT("materialBonus"))*100,TEXT("%")),1);
            Row(C,TEXT("命中提升"),FString::Printf(TEXT("+%.2f%% / %.0f%%"),
                ColdSteelForgeQuality::HitBonus(int32(Number(Forge,TEXT("hits"))))*100,ColdSteelForgeQuality::MaxHitBonus*100),1);
        }
        const bool FromSmith=Forge->HasField(TEXT("blacksmithPercent"));
        if(!FromSmith)Row(C,TEXT("有效命中"),N(Number(Forge,TEXT("hits")))+TEXT(" / ")+N(Number(Forge,TEXT("total"),20)));
        Row(C,TEXT("工艺倍率"),FString::Printf(TEXT("×%.4f"),Multiplier));
        Note(C,TEXT("作用"),TEXT("乘于基础伤害，已计入武器总伤害"));
        Note(C,TEXT("例外"),TEXT("附加伤害按各自公式结算，不乘此倍率"));
        Note(C,TEXT("说明"),FromSmith?TEXT("铁匠出售的成品，锻造品质介于 -25% 和 +5% 之间"):
            MaterialRules?TEXT("材质保底与命中提升相加，最高 +25%，与强化独立"):
            TEXT("旧版锻造成品，保留原工艺品质与伤害倍率"));
    }
    if(Model)
        if(const auto* ForgeSystem=Model->GetGameInstance()->GetSubsystem<UColdSteelForgingSystem>())
            if(const auto* Metal=ForgeSystem->FindMetal(FName(*I.Definition)))
            {
                auto& C=Out.Cards.AddDefaulted_GetRef();C.Title=TEXT("金属材质");C.MinimumWidth=300;
                Row(C,TEXT("材质保底"),Signed(Metal->Bonus*100,TEXT("%")),Metal->Bonus>0?1:0);
                const auto& Weights=TacticalPlans::Catalog();
                Row(C,TEXT("战术防具金属加成"),FString::Printf(TEXT("%+.1f%%"),Metal->Bonus*Weights.Tactical.Metal*100.),Metal->Bonus>0.?1:0);
                Row(C,TEXT("魔法防具金属加成"),FString::Printf(TEXT("%+.1f%%"),Metal->Bonus*Weights.Magic.Metal*100.),Metal->Bonus>0.?1:0);
                Row(C,TEXT("重甲金属加成"),FString::Printf(TEXT("%+.1f%%"),Metal->Bonus*Weights.Heavy.Metal*100.),Metal->Bonus>0.?1:0);
                Row(C,TEXT("射手防具金属加成"),FString::Printf(TEXT("%+.1f%%"),Metal->Bonus*Weights.Marksman.Metal*100.),Metal->Bonus>0.?1:0);
                Note(C,TEXT("用途"),TEXT("用于铁匠锻造、枪械装配和边境复合弓。加工最高再加 15%"));
                if(const auto* Wood=Model->GetGameInstance()->GetSubsystem<UWoodworkingSystem>())
                    if(const auto* Choice=Wood->BucklerMetals().FindByPredicate([&](const auto& M){return M.Id==Metal->Item;}))
                        Row(C,TEXT("圆盾金属加成"),FString::Printf(TEXT("%+.1f%%"),Choice->Bonus*100.),Choice->Bonus>0.?1:0);
            }
    if(Model&&I.Definition.StartsWith(TEXT("leather_t")))
        if(const auto* Wood=Model->GetGameInstance()->GetSubsystem<UWoodworkingSystem>())
            if(const auto* Leather=Wood->Leathers().FindByPredicate([&](const auto& L){return L.Id==FName(*I.Definition);}))
            {
                auto& C=Out.Cards.AddDefaulted_GetRef();C.Title=TEXT("皮革选材");C.MinimumWidth=300;
                Row(C,TEXT("圆盾皮革加成"),Signed(Leather->Bonus*100.,TEXT("%")),Leather->Bonus>0.?1:0);
                if(const auto* Tailor=Model->GetGameInstance()->GetSubsystem<UColdSteelTailoringSystem>())
                    if(const auto* Choice=Tailor->Leathers().FindByPredicate([&](const auto& L){return L.Id==Leather->Id;}))
                    {
                        const auto& Rules=TacticalPlans::Catalog();
                        Row(C,TEXT("战术防具皮革加成"),Signed(Choice->Bonus*Rules.Tactical.Leather*100.,TEXT("%")),Choice->Bonus>0.?1:0);
                        Row(C,TEXT("魔法防具皮革加成"),Signed(Choice->Bonus*Rules.Magic.Leather*100.,TEXT("%")),Choice->Bonus>0.?1:0);
                        Row(C,TEXT("重甲皮革加成"),Signed(Choice->Bonus*Rules.Heavy.Leather*100.,TEXT("%")),Choice->Bonus>0.?1:0);
                        Row(C,TEXT("射手防具皮革加成"),Signed(Choice->Bonus*Rules.Marksman.Leather*100.,TEXT("%")),Choice->Bonus>0.?1:0);
                        Row(C,TEXT("工作防具皮革加成"),Signed(Choice->Bonus*Rules.Work.Leather*100.,TEXT("%")),Choice->Bonus>0.?1:0);
                    }
                Note(C,TEXT("用途"),TEXT("圆盾搭配金属锭，防具按配方选材。保底合计最高 +10%。"));
            }
    if(I.Definition==TEXT("magicCrystalIngot"))
    {
        auto& C=Out.Cards.AddDefaulted_GetRef();C.Title=TEXT("魔晶双手剑 · 锻造品质");C.MinimumWidth=320;
        Row(C,TEXT("基础消耗"),TEXT("高密度魔晶锭 ×8"));
        Row(C,TEXT("用量上限"),TEXT("18 块 · 保底 +10%"),1);
        Note(C,TEXT("品质"),TEXT("每多投入 2 块，材质保底提高 2 个百分点。锻造命中另计，合计最高 +25%。"));
    }
    if(Model&&I.Definition.StartsWith(TEXT("wood_core_")))
        if(const auto* Wood=Model->GetGameInstance()->GetSubsystem<UWoodworkingSystem>())
            if(const auto* Core=Wood->FindCore(FName(*I.Definition)))
            {
                auto& C=Out.Cards.AddDefaulted_GetRef();C.Title=TEXT("木芯材质");C.MinimumWidth=300;
                Row(C,TEXT("材质保底"),Signed(Core->Bonus*100,TEXT("%")),Core->Bonus>0?1:0);
                ForgeSummary.Append(C.Rows);
                Note(C,TEXT("用途"),TEXT("每件投入 1 枚。长弓提高物理伤害，法杖提高本件魔攻。"));
                Note(C,TEXT("加工"),TEXT("合格成品保留材质加成，小游戏额外提供最高 +15%"));
            }
    double WoodScore=0;
    if(ColdSteelWoodQuality::Read(I,WoodScore))
    {
        const double Multiplier=ColdSteelWoodQuality::Multiplier(I,ColdSteelWoodQuality::Channel(I)),Percent=(Multiplier-1)*100;
        auto& C=Out.Cards.AddDefaulted_GetRef();C.Title=TEXT("木工工艺");C.MinimumWidth=300;
        Row(C,TEXT("工艺评分"),N(WoodScore)+TEXT(" / 100"));
        Row(C,ColdSteelWoodQuality::StatLabel(I),Signed(Percent,TEXT("%")),Percent>0?1:Percent<0?-1:0);
        ForgeSummary.Append(C.Rows);
        Row(C,TEXT("工艺倍率"),FString::Printf(TEXT("×%.3f"),Multiplier));
        const auto WoodChannel=ColdSteelWoodQuality::Channel(I);
        Note(C,TEXT("作用"),WoodChannel==ColdSteelWoodQuality::EChannel::Physical?
            TEXT("已计入本弓物理伤害；附加魔法伤害不受此修正影响"):
            WoodChannel==ColdSteelWoodQuality::EChannel::Defense?
            TEXT("已计入本盾物理防御与魔法防御（随强化成长同步生效）；格挡减伤、耗体与弹反窗口不受此修正影响"):
            TEXT("已计入本件法杖魔法攻击，参与法术伤害计算；挥杖物理伤害不受此修正影响"));
        if(ColdSteelWoodQuality::UsesMaterials(I))
        {
            const double Material=ColdSteelWoodQuality::MaterialBonus(I)*100,Skill=ColdSteelWoodQuality::SkillBonus(WoodScore)*100;
            const J Quality=Object(O,TEXT("_woodworkingQuality"));
            const FString MaterialId=Quality?String(Quality,TEXT("core"),TEXT("")):FString();
            const bool IsMetal=MaterialId.EndsWith(TEXT("Ingot"));
            if(Model&&!MaterialId.IsEmpty())
            {
                const FString MaterialName=ColdSteelInventory::Text(Model->CreateItem(MaterialId),TEXT("name"));
                if(!MaterialName.IsEmpty())Row(C,IsMetal?TEXT("投入金属"):TEXT("投入木芯"),MaterialName);
            }
            const FName Leather=ColdSteelWoodQuality::LeatherId(I);
            if(!Leather.IsNone())
            {
                if(Model)Row(C,TEXT("投入皮革"),ColdSteelInventory::Text(Model->CreateItem(Leather.ToString()),TEXT("name")));
                Row(C,TEXT("合计保底"),FString::Printf(TEXT("%+.1f%%"),Material),Material>0?1:0);
            }
            else Row(C,IsMetal?TEXT("金属锭保底"):TEXT("木芯保底"),Signed(Material,TEXT("%")),Material>0?1:0);
            Row(C,TEXT("加工加成"),Signed(Skill,TEXT("%")),Skill>0?1:0);
            Note(C,TEXT("评分规则"),TEXT("材质保底与加工加成相加，最高 +25%。加工满分 +15%"));
        }
        else Note(C,TEXT("评分规则"),TEXT("旧版工艺：50 分无修正，100 分 +25%，最低 -25%；保留原数值"));
    }
    if(const J Assembly=Object(O,TEXT("_assemblyQuality")))
    {
        auto& C=Out.Cards.AddDefaulted_GetRef();C.Title=TEXT("枪械装配工艺");C.MinimumWidth=300;
        Row(C,TEXT("装配品质"),String(Assembly,TEXT("label"),TEXT("—")));
        Row(C,TEXT("工艺评分"),N(Number(Assembly,TEXT("score")))+TEXT(" / 100"));
        const double Base=ColdSteelAssemblyQuality::MaterialBonus(I),Multiplier=ColdSteelAssemblyQuality::Multiplier(I);
        Row(C,TEXT("金属材质"),String(Assembly,TEXT("materialName"),TEXT("旧制枪械")));
        Row(C,TEXT("材质保底"),FString::Printf(TEXT("+%.2f%%"),Base*100),Base>0?1:0);
        Row(C,TEXT("装配提升"),FString::Printf(TEXT("+%.2f%%"),(Multiplier-1.-Base)*100),Multiplier>1.+Base?1:0);
        Row(C,TEXT("伤害加成"),FString::Printf(TEXT("+%.2f%%"),(Multiplier-1.)*100),Multiplier>1.?1:0);
        ForgeSummary.Append(C.Rows);
        Row(C,TEXT("工艺倍率"),FString::Printf(TEXT("×%.4f"),Multiplier));
        Note(C,TEXT("作用"),TEXT("与近战锻造相同，乘于基础伤害公式；已计入武器总伤害，附加伤害独立结算"));
        Note(C,TEXT("说明"),Number(Assembly,TEXT("version"))>=ColdSteelAssemblyQuality::Version?
            TEXT("材质最高 +10%，装配最高 +15%，合计最高 +25%；不再修正后坐力和散布"):
            TEXT("旧制枪械按已保存评分折算伤害；没有材质记录时保底为 0%"));
    }
    if(Model&&I.Definition.StartsWith(TEXT("tailor_fabric_")))
        if(const auto* Tailor=Model->GetGameInstance()->GetSubsystem<UColdSteelTailoringSystem>())
            if(const auto* Fab=Tailor->FindFabric(FName(*I.Definition)))
            {
                auto& C=Out.Cards.AddDefaulted_GetRef();C.Title=TEXT("裁缝面料");C.MinimumWidth=300;
                Row(C,TEXT("材质保底"),Signed(Fab->Bonus*100,TEXT("%")),Fab->Bonus>0?1:0);
                const auto& Weights=TacticalPlans::Catalog();
                Row(C,TEXT("战术防具面料加成"),FString::Printf(TEXT("%+.1f%%"),Fab->Bonus*Weights.Tactical.Fabric()*100.),Fab->Bonus>0.?1:0);
                Row(C,TEXT("魔法防具（用锭）"),FString::Printf(TEXT("%+.1f%%"),Fab->Bonus*Weights.Magic.Fabric()*100.),Fab->Bonus>0.?1:0);
                Row(C,TEXT("魔法防具（无锭）"),FString::Printf(TEXT("%+.1f%%"),Fab->Bonus*(1.-Weights.Magic.Leather)*100.),Fab->Bonus>0.?1:0);
                Row(C,TEXT("重甲面料加成"),FString::Printf(TEXT("%+.1f%%"),Fab->Bonus*Weights.Heavy.Fabric()*100.),Fab->Bonus>0.?1:0);
                Row(C,TEXT("射手防具（用锭）"),FString::Printf(TEXT("%+.1f%%"),Fab->Bonus*Weights.Marksman.Fabric()*100.),Fab->Bonus>0.?1:0);
                Row(C,TEXT("射手防具（无锭）"),FString::Printf(TEXT("%+.1f%%"),Fab->Bonus*(1.-Weights.Marksman.Leather)*100.),Fab->Bonus>0.?1:0);
                Row(C,TEXT("工作防具面料加成"),FString::Printf(TEXT("%+.1f%%"),Fab->Bonus*Weights.Work.Fabric()*100.),Fab->Bonus>0.?1:0);
                ForgeSummary.Append(C.Rows);
                Note(C,TEXT("用途"),TEXT("用于服装工作台连线裁剪，每件投入 1 匹；仅影响防具物理/魔法防御及腰带强化变动属性的品质保底"));
                Note(C,TEXT("裁剪"),TEXT("虚线连线匹配评分另提供 0%～+15% 动态提升，合计最高 +25%"));
            }
    ColdSteelTailoringQuality::FRecord TailorRec;
    if(ColdSteelTailoringQuality::Read(I,TailorRec))
    {
        const double Percent=(TailorRec.Multiplier-1.)*100.;
        auto& C=Out.Cards.AddDefaulted_GetRef();C.Title=TEXT("裁缝工艺");C.MinimumWidth=300;
        Row(C,TEXT("裁制评级"),TailorRec.Label);
        Row(C,TEXT("连线匹配"),FString::Printf(TEXT("%.1f / 100"),TailorRec.Score));
        const FString Slot = ColdSteelInventory::Text(I,TEXT("equipSlot"));
        const bool bShowBonus=Slot!=TEXT("backpack");
        if(bShowBonus)Row(C,TEXT("综合加成"),Signed(Percent,TEXT("%")),Percent>0?1:0);
        ForgeSummary.Append(C.Rows);
        if(!TailorRec.FabricName.IsEmpty())Row(C,TEXT("投入面料"),TailorRec.FabricName);
        if(Model&&!TailorRec.MetalId.IsEmpty())
            Row(C,TEXT("投入金属"),ColdSteelInventory::Text(Model->CreateItem(TailorRec.MetalId),TEXT("name")));
        if(Model&&!TailorRec.LeatherId.IsEmpty())
            Row(C,TEXT("投入皮革"),ColdSteelInventory::Text(Model->CreateItem(TailorRec.LeatherId),TEXT("name")));
        if(bShowBonus)Row(C,TEXT("材质保底"),FString::Printf(TEXT("%+.1f%%"),TailorRec.MaterialBonus*100.),TailorRec.MaterialBonus>0?1:0);
        if(bShowBonus)Row(C,TEXT("裁剪提升"),FString::Printf(TEXT("+%.2f%% / %.0f%%"),
            TailorRec.SkillBonus*100.,ColdSteelTailoringQuality::MaxSkillBonus*100.),TailorRec.SkillBonus>0?1:0);
        Row(C,TEXT("轮廓覆盖 / 精度"),FString::Printf(TEXT("%.0f%% / %.0f%%"),
            TailorRec.Coverage*100.,TailorRec.Precision*100.));
        if(bShowBonus)Row(C,TEXT("工艺倍率"),FString::Printf(TEXT("×%.4f"),TailorRec.Multiplier));
        if(Slot==TEXT("backpack"))
        {
            Note(C,TEXT("作用"),TEXT("背包无防御与强化变动数值，保持标准容积规格，仅记录裁制工艺评级"));
        }
        else if(Slot==TEXT("belt"))
        {
            Note(C,TEXT("作用"),TEXT("仅作用于腰带随强化变动的属性（含强化成长），已实时计入角色面板与战斗结算"));
        }
        else
        {
            Note(C,TEXT("作用"),TEXT("仅作用于装备的物理防御与魔法防御（含强化成长），不改变非强化词缀"));
        }
        if(bShowBonus)Note(C,TEXT("说明"),!TailorRec.MetalId.IsEmpty()?TEXT("面料、金属锭和皮革共同提供最高 +10% 保底。裁剪另加最高 +15%。"):
            !TailorRec.LeatherId.IsEmpty()?TEXT("面料和皮革共同提供最高 +10% 保底。裁剪另加最高 +15%。"):
            TEXT("面料保底最高 +10%，虚线裁剪最高 +15%，合计最高 +25%"));
    }
    return ForgeSummary;
}
}
