#include "ColdSteelDetailRules.h"
#include "ColdSteelItemTooltip.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelWeaponText.h"
#include "Blueprint/WidgetTree.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"

namespace
{
using FRow=FColdSteelTooltipRow;

struct FParameter
{
    const FRow* Row;
    FString Section;
    bool Placed=false;
};

FString TypesetFormula(const FString& Source)
{
    FString Display;
    for(int32 I=0;I<Source.Len();++I)
    {
        const TCHAR Ch=Source[I];
        if(Ch==TEXT('+') || Ch==TEXT('×'))
        {
            if(I>0 && Source[I-1]!=TEXT(' '))Display.AppendChar(TEXT(' '));
            Display.AppendChar(Ch);
            if(I+1<Source.Len() && Source[I+1]!=TEXT(' '))Display.AppendChar(0x00A0);
        }
        else Display.AppendChar(Ch);
    }
    return Display;
}
}

FString UColdSteelItemTooltip::DetailDisplay(const FRow& Row,EValueFormat Format)
{
    if(Format==EValueFormat::Formula)return TypesetFormula(Row.Value);
    const FString& Raw=Format==EValueFormat::CompactParameter && !Row.CompactValue.IsEmpty()?Row.CompactValue:Row.Value;
    return Raw.Replace(TEXT(" /100"),TEXT(" / 100"));
}

void UColdSteelItemTooltip::BuildDetailParameters()
{
    const float Width=FMath::Max(1.f,InnerWidth()-ColdSteelDetail::Layout::GroupRail(WidthPixels,Scale));
    const auto Shown=OverviewMetrics();
    auto AlreadyShown=[&](const FRow& R)
    {
        return Shown.ContainsByPredicate([&](const FRow* M){return ColdSteelDetail::SameField(*M,R) && M->Value==R.Value;});
    };
    TArray<FParameter> Fields;
    TArray<const FRow*> Formula;
    if(!Presentation.Cards.IsEmpty())
    {
        FString Group=TEXT("装备属性");
        FName SectionId;
        for(const auto& R:Presentation.Cards.Last().Rows)
        {
            if(R.bSection){Group=R.Label;SectionId=R.FieldId;continue;}
            const auto* Field=ColdSteelDetail::Find(R.FieldId);
            if(R.bStacked && Field && Field->Group==ColdSteelDetail::EGroup::Formula){Formula.Add(&R);continue;}
            if(AlreadyShown(R))continue;
            if(SectionId==TEXT("section:item_info") && (R.FieldId==ColdSteelDetail::Fields::ItemType.Id || R.FieldId==ColdSteelDetail::Fields::WeaponType.Id ||
                (R.FieldId==ColdSteelDetail::Fields::EquipSlot.Id && R.Value==TEXT("武器槽"))))continue;
            Fields.Add({&R,Group});
        }
    }
    for(const auto& R:Presentation.Summary)
    {
        if(R.bSection || AlreadyShown(R))continue;
        if(!Fields.ContainsByPredicate([&](const FParameter& P){return ColdSteelDetail::SameField(*P.Row,R) && P.Row->Value==R.Value;}))
            Fields.Add({&R,TEXT("装备属性")});
    }
    bool HasCommon=false,HasDeep=false;
    auto Divider=[&]
    {
        if(HasCommon && !HasDeep)AddRule(DetailBody,1,4,false,true);
        HasDeep=true;
    };
    auto Render=[&](UVerticalBox* Container,const FRow& R)
    {
        if(R.bStacked)
        {
            Container->AddChildToVerticalBox(Text(R.Label,13,ColdSteelUI::ItemTooltipSecondary))->SetPadding(FMargin(0,4/Scale,0,1/Scale));
            auto* Content=Text(R.Value,14,ColdSteelUI::ItemTooltipText);Content->SetWrapTextAt(Width);BindDetailValue(R,Content);
            Container->AddChildToVerticalBox(Content);
        }
        else
        {
            const auto* Field=ColdSteelDetail::Find(R.FieldId);
            const FString Label=Field && Field->Caption?FString(Field->Caption):R.Label;
            DetailValue(Container,R,Width,&Label);
        }
    };
    for(const auto& Group:ColdSteelDetail::Sections())
    {
        UVerticalBox* Container=nullptr;
        for(const auto* Field:ColdSteelDetail::FieldList())
        {
            if(Field->Group!=Group.Group)continue;
            for(auto& P:Fields)
            {
                if(P.Placed || P.Row->FieldId!=Field->Id)continue;
                if(!Container)
                {
                    if(Group.Folded)Divider();else HasCommon=true;
                    Container=DetailGroup(DetailBody,Group.Title,Group.Folded,Group.Key);
                }
                Render(Container,*P.Row);P.Placed=true;
            }
        }
    }
    // Keep class-specific attributes and unknown catalogue sections in author order.
    TMap<FString,UVerticalBox*> Remaining;
    for(const auto& P:Fields)
    {
        if(P.Placed)continue;
        const auto* Field=ColdSteelDetail::Find(P.Row->FieldId);
        const bool Enhancement=(Field && Field->Group==ColdSteelDetail::EGroup::Enhancement) || P.Row->FieldId.ToString().StartsWith(TEXT("growth:"));
        const FString Title=Enhancement?TEXT("强化属性"):P.Section==ColdSteelWeaponText::CombatParameters?TEXT("其他战斗参数"):P.Section;
        const FString Key=Enhancement?TEXT("enhancement"):TEXT("field:")+Title;
        UVerticalBox*& Container=Remaining.FindOrAdd(Key);
        if(!Container){Divider();Container=DetailGroup(DetailBody,Title,true,Key);}
        Render(Container,*P.Row);
    }
    for(int32 I=0;I+1<Presentation.Cards.Num();++I)
    {
        const auto& Card=Presentation.Cards[I];
        const bool Enchant=Card.Role==FColdSteelTooltipCard::ERole::Enchantment,Craft=Card.Role==FColdSteelTooltipCard::ERole::Modification;
        if(Enchant || Craft)
        {
            const auto Visible=OverviewEffects(Card);
            const bool HasNamedSections=Card.Rows.ContainsByPredicate([](const FRow& R){return R.bSection && R.FieldId!=TEXT("section:mod_total");});
            if(!HasNamedSections && HiddenEffectCount(Card,Visible)==0)continue;
        }
        if(Card.Rows.IsEmpty())continue;
        Divider();auto* Container=DetailGroup(DetailBody,Card.Title,true,TEXT("card:")+Card.Title);
        for(const auto& R:Card.Rows)
        {
            if(R.bSection)Container->AddChildToVerticalBox(Text(R.Label,14,ColdSteelUI::ItemTooltipGold,true))->SetPadding(FMargin(0,5/Scale,0,1/Scale));
            else Render(Container,R);
        }
    }
    if(Presentation.bHasSet && !Presentation.Set.Bonuses.IsEmpty())
    {
        Divider();auto* Container=DetailGroup(DetailBody,TEXT("套装效果"),true,TEXT("set"));
        Container->AddChildToVerticalBox(Text(Presentation.Set.Name+(Presentation.Set.bComplete?TEXT(" · 已激活"):TEXT(" · 未激活")),14,ColdSteelUI::ItemTooltipSecondary));
        for(const auto& R:Presentation.Set.Bonuses)DetailValue(Container,R,Width,nullptr,false,Presentation.Set.bComplete);
    }
    if(Presentation.Comparison.ContainsByPredicate([](const FRow& R){return R.Tone!=0;}))
    {
        Divider();auto* Container=DetailGroup(DetailBody,TEXT("完整装备对比"),true,TEXT("comparison"));
        Container->AddChildToVerticalBox(Text(Presentation.ComparisonTitle,13,ColdSteelUI::ItemTooltipSecondary));
        for(const auto& R:Presentation.Comparison)if(R.Tone)Render(Container,R);
    }
    if(!Presentation.Traits.IsEmpty())
    {
        Divider();auto* Container=DetailGroup(DetailBody,TEXT("特殊性质"),true,TEXT("traits"));
        for(const auto& Trait:Presentation.Traits)
        {
            auto* Line=Text(Trait.Text,14,ColdSteelUI::ItemTooltipText);
            Line->SetWrapTextAt(Width);Line->SetLineHeightPercentage(1.22f);
            Container->AddChildToVerticalBox(Line)->SetPadding(FMargin(0,2/Scale,0,4/Scale));
        }
    }
    if(!Formula.IsEmpty())
    {
        const bool bDefenseOnly=!Formula.ContainsByPredicate([](const FRow* R){
            return R->FieldId!=ColdSteelDetail::Fields::PhysicalDefenseFormula.Id &&
                   R->FieldId!=ColdSteelDetail::Fields::MagicDefenseFormula.Id;
        });
        Divider();auto* Container=DetailGroup(DetailBody,bDefenseOnly?TEXT("防御公式"):TEXT("伤害公式"),true,TEXT("damage-formula"));bool HasLevel=false;
        for(const auto* R:Formula)
        {
            Container->AddChildToVerticalBox(Text(ColdSteelDetail::Find(R->FieldId)->Caption,13,ColdSteelUI::ItemTooltipSecondary))->SetPadding(FMargin(0,5/Scale,0,2/Scale));
            auto* Expression=Text(TypesetFormula(R->Value),15,ColdSteelUI::ItemTooltipText,true);
            Expression->SetWrapTextAt(Width);Expression->SetLineHeightPercentage(1.2f);Container->AddChildToVerticalBox(Expression);
            BindDetailValue(*R,Expression,EValueFormat::Formula);
            HasLevel|=R->Value.Contains(TEXT("L"),ESearchCase::CaseSensitive);
        }
        if(HasLevel)Container->AddChildToVerticalBox(Text(TEXT("L = 强化等级"),13,ColdSteelUI::ItemTooltipSecondary))->SetPadding(FMargin(0,6/Scale,0,0));
    }
    if(!HasCommon && !HasDeep)
        DetailBody->AddChildToVerticalBox(Text(TEXT("无其他战斗参数"),14,ColdSteelUI::ItemTooltipSecondary));
}
