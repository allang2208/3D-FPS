#include "ColdSteelDetailRules.h"
#include "ColdSteelItemTooltipData.h"
#include "ColdSteelWeaponText.h"
#include "../Building/WoodworkingQuality.h"
#include "../Building/ForgingQuality.h"
#include "../Building/GunAssemblyQuality.h"
#include "ColdSteelEnhancementSystem.h"
#include "ColdSteelStatusModel.h"
#include "ColdSteelItemReadCache.h"
#include "../Combat/CombatItemFormula.h"
#include "../Combat/EquipmentMaintenance.h"
#include "../Weapons/GunsmithSystem.h"
#include "../Weapons/Bow/BowDamageTuning.h"
#include "Engine/GameInstance.h"

namespace
{
FString FormulaNumber(double Value)
{
    FString Result=FString::Printf(TEXT("%.6f"),Value);
    while(Result.EndsWith(TEXT("0")))Result.LeftChopInline(1);
    if(Result.EndsWith(TEXT(".")))Result.LeftChopInline(1);
    return Result==TEXT("-0")?TEXT("0"):Result;
}
double FormulaValue(const TSharedPtr<const FJsonObject>& Object,const TCHAR* Key)
{double Value=0;if(Object)Object->TryGetNumberField(Key,Value);return Value;}
FString FormulaAttributeName(FName Key)
{
    static const TMap<FName,FString> Names={{TEXT("str"),TEXT("力量")},{TEXT("dex"),TEXT("敏捷")},{TEXT("int"),TEXT("智力")},{TEXT("intt"),TEXT("智力")},{TEXT("con"),TEXT("体质")},{TEXT("wis"),TEXT("精神")},{TEXT("luck"),TEXT("幸运")}};
    const auto* Name=Names.Find(Key);return Name?*Name:Key.ToString();
}
void FormulaRow(FColdSteelTooltipCard& Card,const ColdSteelDetail::FField& Field,const FString& Value)
{
    auto& Row=Card.Rows.AddDefaulted_GetRef();Row.FieldId=FName(Field.Id);Row.Label=Field.Label;Row.Value=Value;Row.bStacked=true;
}
struct FFormulaGroup
{
    double Base=0,PerLevel=0;
    TArray<FString> Names;
};
}

void AppendColdSteelTooltipAttackFormula(const FColdSteelItem& Item,UColdSteelStatusModel* Model,double WeaponBase,FColdSteelTooltipCard& Card)
{
    const bool bProductionAxe=ColdSteelInventory::IsEquippedProductionTool(Item);
    const auto* Enhancement=Model?Model->GetGameInstance()->GetSubsystem<UColdSteelEnhancementSystem>():nullptr;
    if(!Enhancement){FormulaRow(Card,ColdSteelDetail::Fields::AttackFormula,TEXT("—"));return;}
    double ForgeMultiplier=ColdSteelForgeQuality::Multiplier(Item)*ColdSteelAssemblyQuality::Multiplier(Item);
    // Bow physical quality is applied after damage channels are separated in WeaponDamagePanel.
    ForgeMultiplier*=ColdSteelWoodQuality::Multiplier(Item,ColdSteelWoodQuality::EChannel::Physical);
    if(ColdSteelInventory::IsBow(Item))
        if(const auto* Gunsmith=Model->GetGameInstance()->GetSubsystem<UGunsmithSystem>())
        {
            const auto Mods=Gunsmith->Calculate(Item.Definition,Gunsmith->Installed(Item)).Bow;
            ForgeMultiplier*=Mods.ShotDamage*Mods.PhysicalDamage;
        }
    auto WithForging=[&](const FString& Expression)
    {return FMath::IsNearlyEqual(ForgeMultiplier,1.)?Expression:TEXT("(")+Expression+TEXT(")×")+FormulaNumber(ForgeMultiplier);};
    auto WithMaintenance=[&](const FString& Expression)
    {return ColdSteelMaintenance::Append(WithForging(Expression),ColdSteelMaintenance::Multiplier(Item));};
    if(const auto Formula=Enhancement->AttackFormula(Item))
    {
        const double Base=ColdSteelBow::AdjustFormulaBase(Item,FormulaValue(Formula,TEXT("base")),WeaponBase);
        const double Flat=FormulaValue(Formula,TEXT("enhanceFlat"));
        FString BaseExpression=FormulaNumber(Base),EnhancedExpression=BaseExpression;
        TArray<FFormulaGroup> Groups;
        if(Flat!=0)EnhancedExpression+=TEXT("+")+FormulaNumber(Flat)+TEXT("L");
        for(const auto& Value:Formula->GetArrayField(TEXT("attrs")))
        {
            const auto Term=Value->AsObject();const FName Key(*Term->GetStringField(TEXT("key")));
            const double Coefficient=FormulaValue(Term,TEXT("base")),PerLevel=FormulaValue(Term,TEXT("perEnhance"));
            if(Coefficient==0&&PerLevel==0)continue;
            auto* Group=Groups.FindByPredicate([&](const auto& Entry){return Entry.Base==Coefficient&&Entry.PerLevel==PerLevel;});
            if(!Group){Group=&Groups.AddDefaulted_GetRef();Group->Base=Coefficient;Group->PerLevel=PerLevel;}
            Group->Names.Add(FormulaAttributeName(Key));
        }
        for(const auto& Group:Groups)
        {
            FString Names=FString::Join(Group.Names,TEXT("+"));
            if(Group.Names.Num()>1)Names=TEXT("(")+Names+TEXT(")");
            if(Group.Base!=0)BaseExpression+=TEXT("+")+FormulaNumber(Group.Base)+TEXT("×")+Names;
            const FString Factor=Group.PerLevel==0?FormulaNumber(Group.Base):TEXT("(")+FormulaNumber(Group.Base)+TEXT("+")+FormulaNumber(Group.PerLevel)+TEXT("L)");
            EnhancedExpression+=TEXT("+")+Factor+TEXT("×")+Names;
        }
        const auto* Gunsmith=Model->GetGameInstance()->GetSubsystem<UGunsmithSystem>();
        // 近战读剑类倍率，采集工具读工具倍率；两者都作用在基础公式结果上、四舍五入之前。
        const bool bTool=Gunsmith&&Gunsmith->IsTool(Item.Definition);
        if(Gunsmith&&(bTool||Gunsmith->IsMelee(Item.Definition)))
        {
            const auto Stats=Gunsmith->CalculateItem(Item,Gunsmith->Installed(Item));
            const double Multiplier=bTool?Stats.Tool.Damage:Stats.Melee.Damage;
            if(!FMath::IsNearlyEqual(Multiplier,1.))
            {
                BaseExpression=TEXT("(")+BaseExpression+TEXT(")×")+FormulaNumber(Multiplier);
                EnhancedExpression=TEXT("(")+EnhancedExpression+TEXT(")×")+FormulaNumber(Multiplier);
            }
        }
        FormulaRow(Card,ColdSteelDetail::Fields::AttackFormula,WithForging(BaseExpression));
        if(!bProductionAxe)FormulaRow(Card,ColdSteelDetail::Fields::EnhancedAttackFormula,WithMaintenance(EnhancedExpression));
    }
    else
    {
        const bool bBow=ColdSteelInventory::IsBow(Item);
        const double AttackScale=bBow?ColdSteelInventory::Number(Item,TEXT("bow_damage_coefficient_scale"),1.5):1.;
        const FString AttackTerm=TEXT("+")+(FMath::IsNearlyEqual(AttackScale,1.)?FString():FormulaNumber(AttackScale)+TEXT("×"))+TEXT("角色攻击力");
        FormulaRow(Card,ColdSteelDetail::Fields::AttackFormula,WithForging(FormulaNumber(WeaponBase)+AttackTerm));
        if(!bProductionAxe)FormulaRow(Card,ColdSteelDetail::Fields::EnhancedAttackFormula,WithMaintenance(
            bBow?FormulaNumber(WeaponBase)+TEXT("+")+FormulaNumber(WeaponBase*Enhancement->IncreasePerLevel())+TEXT("L")+AttackTerm:
            FormulaNumber(WeaponBase)+TEXT("×(1+")+FormulaNumber(Enhancement->IncreasePerLevel())+TEXT("L)")+AttackTerm));
    }
}

void AppendColdSteelTooltipMagicFormula(const FColdSteelItem& Item,UColdSteelStatusModel* Model,FColdSteelTooltipCard& Card)
{
    const auto Data=CombatItemFormula::ReadOnly(Item);const TSharedPtr<FJsonObject>* Formula=nullptr;
    if(!Data||!Data->TryGetObjectField(TEXT("matkFormula"),Formula))return;
    const auto Value=[&](const TCHAR* Key){return FormulaValue(*Formula,Key);};
    if(Model)Card.Rows.Add(FColdSteelTooltipRow::Metric(FName(ColdSteelDetail::Fields::EquipmentMagicAttack.Id),ColdSteelWeaponText::EquipmentMagicAttack,FormulaNumber(Model->ItemMagicAttack(Item))));
    FString Base=FormulaNumber(Value(TEXT("base"))),Enhanced=Base;
    const double Flat=Value(TEXT("enhanceBase"));
    if(Flat!=0)Enhanced+=TEXT("+")+FormulaNumber(Flat)+TEXT("L");
    TArray<FFormulaGroup> Groups;
    for(const bool Wisdom:{false,true})
    {
        const double Coefficient=Value(Wisdom?TEXT("wisMul"):TEXT("intMul"));
        const double PerLevel=Value(Wisdom?TEXT("enhanceWisMul"):TEXT("enhanceIntMul"));
        if(Coefficient==0&&PerLevel==0)continue;
        auto* Group=Groups.FindByPredicate([&](const auto& Entry){return Entry.Base==Coefficient&&Entry.PerLevel==PerLevel;});
        if(!Group){Group=&Groups.AddDefaulted_GetRef();Group->Base=Coefficient;Group->PerLevel=PerLevel;}
        Group->Names.Add(Wisdom?TEXT("精神"):TEXT("智力"));
    }
    for(const auto& Group:Groups)
    {
        FString Names=FString::Join(Group.Names,TEXT("+"));
        if(Group.Names.Num()>1)Names=TEXT("(")+Names+TEXT(")");
        if(Group.Base!=0)Base+=TEXT("+")+FormulaNumber(Group.Base)+TEXT("×")+Names;
        const FString Factor=Group.PerLevel==0?FormulaNumber(Group.Base):TEXT("(")+FormulaNumber(Group.Base)+TEXT("+")+FormulaNumber(Group.PerLevel)+TEXT("L)");
        Enhanced+=TEXT("+")+Factor+TEXT("×")+Names;
    }
    const double Quality=ColdSteelWoodQuality::Multiplier(Item,ColdSteelWoodQuality::EChannel::MagicAttack);
    if(!FMath::IsNearlyEqual(Quality,1.))
    {Base=TEXT("(")+Base+TEXT(")×")+FormulaNumber(Quality);Enhanced=TEXT("(")+Enhanced+TEXT(")×")+FormulaNumber(Quality);}
    FormulaRow(Card,ColdSteelDetail::Fields::MagicAttackFormula,Base);
    FormulaRow(Card,ColdSteelDetail::Fields::EnhancedMagicFormula,ColdSteelMaintenance::Append(Enhanced,ColdSteelMaintenance::Multiplier(Data)));
}
