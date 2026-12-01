#include "ColdSteelDetailRules.h"
#include "ColdSteelItemTooltip.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelWeaponText.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/ButtonSlot.h"
#include "Components/ExpandableArea.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/NativeWidgetHost.h"
#include "Components/ScrollBox.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/WrapBox.h"
#include "Rendering/DrawElements.h"
#include "Widgets/SLeafWidget.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Text/STextBlock.h"
#include "Styling/CoreStyle.h"

namespace MetricsLayout = ColdSteelDetail::Layout;

namespace
{
using FRow = FColdSteelTooltipRow;

class SDetailChevron final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SDetailChevron) : _Scale(1.f) {}
        SLATE_ARGUMENT(TWeakObjectPtr<UExpandableArea>, Area)
        SLATE_ARGUMENT(float, Scale)
    SLATE_END_ARGS()
    void Construct(const FArguments& Args) { Area=Args._Area; Scale=Args._Scale; SetCanTick(false); }
    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(16,16)/Scale; }
    virtual int32 OnPaint(const FPaintArgs&,const FGeometry& G,const FSlateRect&,FSlateWindowElementList& Out,
        int32 Layer,const FWidgetStyle& Style,bool) const override
    {
        const float Y=Area.IsValid() && Area->GetIsExpanded() ? -2.f/Scale : 2.f/Scale;
        const FVector2f Center=FVector2f(G.GetLocalSize())*.5f;
        FSlateDrawElement::MakeLines(Out,Layer,G.ToPaintGeometry(),
            {Center+FVector2f(-4/Scale,-Y),Center+FVector2f(0,Y),Center+FVector2f(4/Scale,-Y)},
            ESlateDrawEffect::None,ColdSteelUI::ItemTooltipSecondary*Style.GetColorAndOpacityTint(),true,1.5f/Scale);
        return Layer;
    }
private:
    TWeakObjectPtr<UExpandableArea> Area;
    float Scale=1.f;
};

void IncludeFirstLoss(TArray<const FRow*>& Lines,const TArray<FRow>& Source,int32 Limit)
{
    if(Lines.IsEmpty() || Lines.ContainsByPredicate([](const FRow* R){return R->Tone<0;}))return;
    const FRow* Loss=Source.FindByPredicate([](const FRow& R){return !R.bSection && R.Tone<0 && !R.Value.IsEmpty();});
    if(!Loss)return;
    if(Lines.Num()==Limit)Lines.Pop();
    Lines.Add(Loss);
}
}

TArray<const FColdSteelTooltipRow*> UColdSteelItemTooltip::OverviewMetrics() const
{
    TArray<const FRow*> Metrics;
    for(const auto& Row:Presentation.Summary)
        if(!Row.bSection && !Row.Value.IsEmpty() && Metrics.Num()<3)Metrics.Add(&Row);
    if(Metrics.Num()==3 && Metrics[1]->FieldId==ColdSteelDetail::Fields::DrawTime.Id)
        if(const auto* Range=Presentation.Summary.FindByPredicate([](const FRow& R){return R.FieldId==ColdSteelDetail::Fields::EffectiveRange.Id;}))
            Metrics[2]=Range;
    IncludeFirstLoss(Metrics,Presentation.Summary,3);
    if(Presentation.bTorchFuel)
        if(const auto* Fuel=Presentation.Summary.FindByPredicate([](const FRow& R){return R.FieldId==ColdSteelDetail::Fields::Fuel.Id;});Fuel && !Metrics.Contains(Fuel))
        {
            if(Metrics.Num()==3)Metrics.Pop();
            Metrics.Add(Fuel);
        }
    return Metrics;
}

void UColdSteelItemTooltip::BuildDetailTabs()
{
    auto* Nav=WidgetTree->ConstructWidget<UHorizontalBox>();
    Header->AddChildToVerticalBox(Nav)->SetPadding(FMargin(16/Scale,0));
    FButtonStyle Style=ColdSteelUI::ButtonStyle(Scale);
    Style.SetNormal(ColdSteelUI::RoundedBrush(FLinearColor::Transparent,0,FLinearColor::Transparent,0));
    Style.SetHovered(ColdSteelUI::RoundedBrush(ColdSteelUI::Gray(95,18),0,FLinearColor::Transparent,0));
    Style.SetPressed(Style.Hovered);Style.SetNormalPadding(FMargin(0));Style.SetPressedPadding(FMargin(0));
    for(const TCHAR* Caption:{TEXT("概览"),TEXT("战斗参数"),TEXT("装备说明")})
    {
        auto* Button=WidgetTree->ConstructWidget<UButton>();Button->SetStyle(Style);
        auto* Stack=WidgetTree->ConstructWidget<UVerticalBox>();Button->SetContent(Stack);
        CastChecked<UButtonSlot>(Stack->Slot)->SetPadding(FMargin(0));
        auto* Title=Text(Caption,14,ColdSteelUI::ItemTooltipSecondary);
        Stack->AddChildToVerticalBox(Title)->SetPadding(FMargin(2/Scale,7/Scale));
        auto* Line=WidgetTree->ConstructWidget<UBorder>();
        Line->SetPadding(FMargin(0));Line->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::White,0,FLinearColor::Transparent,0));
        auto* Height=WidgetTree->ConstructWidget<USizeBox>();Height->SetHeightOverride(2/Scale);Height->SetContent(Line);
        Stack->AddChildToVerticalBox(Height);
        Nav->AddChildToHorizontalBox(Button)->SetPadding(FMargin(0,0,MetricsLayout::TabGap/Scale,0));
        DetailTabs.Add(Button);TabTitles.Add(Title);TabUnderlines.Add(Line);
    }
    DetailTabs[0]->OnClicked.AddDynamic(this,&ThisClass::OpenEquipmentOverview);
    DetailTabs[1]->OnClicked.AddDynamic(this,&ThisClass::OpenCombatParameters);
    DetailTabs[2]->OnClicked.AddDynamic(this,&ThisClass::OpenEquipmentLore);
    AddRule(Header,0,0,false,true);
    RefreshTabStyle();
}

void UColdSteelItemTooltip::RefreshTabStyle()
{
    for(int32 I=0;I<TabTitles.Num();++I)
    {
        const bool Active=I==int32(DetailPage);
        TabTitles[I]->SetColorAndOpacity(Active?ColdSteelUI::ItemTooltipText:ColdSteelUI::ItemTooltipSecondary);
        TabTitles[I]->SetFont(ColdSteelUI::TextFont(14.f*.75f/Scale,
            Active?ColdSteelUI::ETextWeight::SemiBold:ColdSteelUI::ETextWeight::Regular));
        TabUnderlines[I]->SetBrushColor(Active?ColdSteelUI::ItemTooltipGold:FLinearColor::Transparent);
    }
}

void UColdSteelItemTooltip::SelectDetailPage(EDetailPage Page)
{
    if(!DetailBody || Page==DetailPage)return;
    PageScrollPixels[int32(DetailPage)]=Vertical->GetScrollOffset()*Scale;
    DetailPage=Page;
    RefreshTabStyle();
    BuildDetailPage();
    SettleSeconds=.3f;
    FitAndPlace(false);
    Vertical->SetScrollOffset(PageScrollPixels[int32(DetailPage)]/Scale);
}
void UColdSteelItemTooltip::OpenEquipmentOverview(){SelectDetailPage(EDetailPage::Overview);}
void UColdSteelItemTooltip::OpenCombatParameters(){SelectDetailPage(EDetailPage::Parameters);}
void UColdSteelItemTooltip::OpenEquipmentLore(){SelectDetailPage(EDetailPage::Lore);}

void UColdSteelItemTooltip::BuildDetailPage()
{
    const bool RestoreFocus=DetailBody->HasFocusedDescendants();
    DetailBody->ClearChildren();Sections.Reset();Disclosures.Reset();RowViews.Reset();FoodProgressBar=nullptr;DetailSetProgress.Reset();
    auto IndexRows=[&](int32 Card,const TArray<FColdSteelTooltipRow>& Rows)
    {
        for(int32 I=0;I<Rows.Num();++I)BuildingRows.Add(&Rows[I],FIntPoint(Card,I));
    };
    if(DetailPage!=EDetailPage::Lore)
    {
        IndexRows(-1,Presentation.Summary);IndexRows(-2,Presentation.Comparison);IndexRows(-3,Presentation.Set.Bonuses);
        for(int32 C=0;C<Presentation.Cards.Num();++C)IndexRows(C,Presentation.Cards[C].Rows);
    }
    if(DetailPage==EDetailPage::Overview)BuildDetailOverview();
    else if(DetailPage==EDetailPage::Parameters)BuildDetailParameters();
    else
    {
        DetailBody->AddChildToVerticalBox(Text(TEXT("物品说明"),14,ColdSteelUI::ItemTooltipGold,true))->SetPadding(FMargin(0,0,0,8/Scale));
        auto* Lore=Text(Presentation.Description.IsEmpty()?TEXT("暂无物品说明"):Presentation.Description,15,ColdSteelUI::ItemTooltipText);
        Lore->SetLineHeightPercentage(1.30f);DetailBody->AddChildToVerticalBox(Lore)->SetPadding(FMargin(0,0,0,10/Scale));
    }
    BuildingRows.Reset();
    if(RestoreFocus)DetailTabs[int32(DetailPage)]->SetKeyboardFocus();
}

UVerticalBox* UColdSteelItemTooltip::DetailGroup(UVerticalBox* Parent,const FString& Title,bool Drawer,const FString& Key,UWidget* EndAction)
{
    const bool Wide=MetricsLayout::Wide(WidthPixels);
    auto* Rows=WidgetTree->ConstructWidget<UVerticalBox>();
    if(Drawer)
    {
        auto* Area=WidgetTree->ConstructWidget<UExpandableArea>();
        auto Style=Area->GetStyle();Style.CollapsedImage.DrawAs=ESlateBrushDrawType::NoDrawType;
        Style.CollapsedImage.ImageSize=FVector2D::ZeroVector;Style.ExpandedImage=Style.CollapsedImage;Area->SetStyle(Style);
        Area->SetBorderBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent,0,FLinearColor::Transparent,0));
        Area->SetHeaderPadding(FMargin(0,MetricsLayout::DrawerPadding/Scale));Area->SetAreaPadding(FMargin(MetricsLayout::GroupRail(WidthPixels,Scale),1/Scale,0,10/Scale));
        auto* Heading=WidgetTree->ConstructWidget<UHorizontalBox>();
        Heading->AddChildToHorizontalBox(Text(Title,14,ColdSteelUI::ItemTooltipText,true))->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
        auto* Chevron=WidgetTree->ConstructWidget<UNativeWidgetHost>();Chevron->SetVisibility(ESlateVisibility::HitTestInvisible);
        Chevron->SetContent(SNew(SDetailChevron).Area(Area).Scale(Scale));Heading->AddChildToHorizontalBox(Chevron)->SetVerticalAlignment(VAlign_Center);
        Area->SetContentForSlot(TEXT("Header"),Heading);Area->SetContentForSlot(TEXT("Body"),Rows);
        Area->SetIsExpanded(ReadingDrawerKey==Key);Area->OnExpansionChanged.AddDynamic(this,&ThisClass::ExpansionChanged);Sections.Add(Key,Area);
        Parent->AddChildToVerticalBox(Area);
    }
    else if(Wide)
    {
        auto* Line=WidgetTree->ConstructWidget<UHorizontalBox>();
        auto* Rail=WidgetTree->ConstructWidget<USizeBox>();Rail->SetWidthOverride((MetricsLayout::TitleWidth+MetricsLayout::GroupGap)/Scale);
        auto* Label=Text(Title,14,ColdSteelUI::ItemTooltipGold,true);Label->SetWrapTextAt(MetricsLayout::TitleWidth/Scale);Rail->SetContent(Label);
        Line->AddChildToHorizontalBox(Rail)->SetVerticalAlignment(VAlign_Top);
        Line->AddChildToHorizontalBox(Rows)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
        if(EndAction)
        {
            auto* ActionSlot=Line->AddChildToHorizontalBox(EndAction);
            ActionSlot->SetVerticalAlignment(VAlign_Top);ActionSlot->SetPadding(FMargin(6/Scale,0,0,0));
        }
        Parent->AddChildToVerticalBox(Line)->SetPadding(FMargin(0,MetricsLayout::RowPadding/Scale,0,MetricsLayout::GroupBottom/Scale));
    }
    else
    {
        auto* Label=Text(Title,14,ColdSteelUI::ItemTooltipGold,true);
        UWidget* Heading=Label;
        if(EndAction)
        {
            auto* Line=WidgetTree->ConstructWidget<UHorizontalBox>();
            Label->SetWrapTextAt(FMath::Max(1.f,InnerWidth()-EndAction->GetDesiredSize().X-6/Scale));
            Line->AddChildToHorizontalBox(Label)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
            Line->AddChildToHorizontalBox(EndAction)->SetVerticalAlignment(VAlign_Center);
            Heading=Line;
        }
        Parent->AddChildToVerticalBox(Heading)->SetPadding(FMargin(0,3/Scale));
        Parent->AddChildToVerticalBox(Rows)->SetPadding(FMargin(0,0,0,8/Scale));
    }
    return Rows;
}

void UColdSteelItemTooltip::DetailValue(UVerticalBox* Column,const FRow& R,float Width,const FString* LabelOverride,bool Compact,bool Active)
{
    const FString& Label=LabelOverride?*LabelOverride:R.Label;
    const bool Paired=!Label.IsEmpty() || R.bContinuation;
    auto* Line=WidgetTree->ConstructWidget<UHorizontalBox>();
    const float Rail=Paired?MetricsLayout::ValueRail(WidthPixels,Width,Scale):0.f;
    if(Paired)
    {
        auto* Box=WidgetTree->ConstructWidget<USizeBox>();Box->SetWidthOverride(Rail);
        auto* Caption=Text(Label,13,ColdSteelUI::ItemTooltipSecondary);Caption->SetWrapTextAt(FMath::Max(1.f,Rail-MetricsLayout::ValueGap/Scale));
        Box->SetContent(Caption);Line->AddChildToHorizontalBox(Box)->SetVerticalAlignment(VAlign_Top);
    }
    const auto Format=Compact?EValueFormat::CompactParameter:EValueFormat::Parameter;
    const FString Display=DetailDisplay(R,Format);
    auto* Value=Text(Display,14,Active?ColdSteelUI::ItemTooltipText:ColdSteelUI::ItemTooltipSecondary,Paired);
    Value->SetWrapTextAt(FMath::Max(1.f,Width-Rail));
    BindDetailValue(R,Value,Format);
    Line->AddChildToHorizontalBox(Active?WithEffectArrow(Value,R,Width-Rail):static_cast<UWidget*>(Value))->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
    Column->AddChildToVerticalBox(Line)->SetPadding(FMargin(0,MetricsLayout::RowPadding/Scale));
}

TArray<const FColdSteelTooltipRow*> UColdSteelItemTooltip::OverviewEffects(const FColdSteelTooltipCard& Card)
{
    TArray<const FRow*> Effects;
    const FRow* Special=nullptr;
    const FRow* Loss=nullptr;
    const FRow* First=nullptr;
    for(const auto& R:Card.Rows)
    {
        if(R.bSection || R.Value.IsEmpty() || R.FieldId==ColdSteelDetail::Fields::Affix.Id)continue;
        if(!First)First=&R;
        if(!Special && R.FieldId==ColdSteelDetail::Fields::Special.Id)Special=&R;
        if(!Loss && R.Tone<0)Loss=&R;
        if(Effects.Num()<2 && R.ShowsEffectArrow())Effects.Add(&R);
    }
    if(Special && Loss && Special!=Loss)return {Special,Loss};
    for(const FRow* Priority:{Special,Loss})
    {
        if(!Priority || Effects.Contains(Priority))continue;
        if(Effects.Num()==2)Effects.Pop();
        Effects.Add(Priority);
    }
    if(Effects.IsEmpty() && First)Effects.Add(First);
    return Effects;
}

int32 UColdSteelItemTooltip::HiddenEffectCount(const FColdSteelTooltipCard& Card,const TArray<const FRow*>& Visible)
{
    int32 Count=0;
    for(const auto& R:Card.Rows)
        if(!R.bSection && R.FieldId!=ColdSteelDetail::Fields::Affix.Id && !R.Value.IsEmpty() && !Visible.Contains(&R))++Count;
    return Count;
}

FReply UColdSteelItemTooltip::OpenEffectDetails(FString SectionKey)
{
    OpenCombatParameters();
    if(UExpandableArea* Area=Sections.FindRef(SectionKey))
    {
        Area->SetIsExpanded(true);
        Vertical->ScrollWidgetIntoView(Area,false,EDescendantScrollDestination::TopOrLeft);
        SettleSeconds=.3f;
    }
    return FReply::Handled();
}

void UColdSteelItemTooltip::BuildDetailOverview()
{
    const auto Metrics=OverviewMetrics();
    if(!Metrics.IsEmpty())
    {
        auto* Line=WidgetTree->ConstructWidget<UHorizontalBox>();DetailBody->AddChildToVerticalBox(Line);
        const float Width=InnerWidth()/Metrics.Num();
        for(const auto* R:Metrics)
        {
            auto* Cell=WidgetTree->ConstructWidget<UVerticalBox>();Line->AddChildToHorizontalBox(Cell)->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
            auto* Label=Text(R->Label,13,ColdSteelUI::ItemTooltipSecondary);Label->SetWrapTextAt(Width-4/Scale);
            Cell->AddChildToVerticalBox(Label);
            const bool Numeric=R->Value.Len()<=12 && R->Value.GetCharArray().ContainsByPredicate([](TCHAR Ch){return FChar::IsDigit(Ch);});
            auto* Value=Text(R->Value,Numeric?MetricsLayout::OverviewValue:MetricsLayout::OverviewText,ColdSteelUI::ItemTooltipText);Value->SetWrapTextAt(Width-4/Scale);
            Cell->AddChildToVerticalBox(WithEffectArrow(Value,*R,Width))->SetPadding(FMargin(0,2/Scale,0,0));
            BindDetailValue(*R,Value);
        }
    }
    AddLifetimeBar(DetailBody);
    bool HasRule=false;
    auto Separate=[&]{if(!HasRule){AddRule(DetailBody,10,5,false,true);HasRule=true;}};
    for(int32 I=0;I+1<Presentation.Cards.Num();++I)
    {
        const auto& Card=Presentation.Cards[I];
        const bool Enchant=Card.Role==FColdSteelTooltipCard::ERole::Enchantment;
        if(!Enchant && Card.Role!=FColdSteelTooltipCard::ERole::Modification)continue;
        const auto Effects=OverviewEffects(Card);
        FString Source=Enchant?TEXT("附魔"):TEXT("改造");
        if(Enchant)
            if(const auto* Affix=Card.Rows.FindByPredicate([](const FRow& R){return R.FieldId==ColdSteelDetail::Fields::Affix.Id;}))
                Source+=TEXT(" · ")+Affix->Value;
        Separate();
        UNativeWidgetHost* More=nullptr;
        float Width=InnerWidth()-MetricsLayout::GroupRail(WidthPixels,Scale);
        const int32 Hidden=HiddenEffectCount(Card,Effects);
        if(Hidden>0)
        {
            More=WidgetTree->ConstructWidget<UNativeWidgetHost>();
            const auto Link=SNew(SButton)
                .ButtonStyle(&FCoreStyle::Get().GetWidgetStyle<FButtonStyle>("NoBorder"))
                .ContentPadding(FMargin(3/Scale,1/Scale))
                .OnClicked_UObject(this,&ThisClass::OpenEffectDetails,TEXT("card:")+Card.Title)
                [
                    SNew(STextBlock)
                    .Text(FText::FromString(FString::Printf(TEXT("另 %d 项 ›"),Hidden)))
                    .Font(ColdSteelUI::TextFont(13.f*.75f/Scale,ColdSteelUI::ETextWeight::SemiBold))
                    .ColorAndOpacity(ColdSteelUI::ItemTooltipDisclosure)
                ];
            More->SetContent(Link);
            More->TakeWidget()->SlatePrepass(1.f);
            if(MetricsLayout::Wide(WidthPixels))Width=FMath::Max(1.f,Width-More->GetDesiredSize().X-6.f/Scale);
        }
        auto* Band=DetailGroup(DetailBody,Source,false,FString(),More);
        auto* Wrap=WidgetTree->ConstructWidget<UWrapBox>();
        Wrap->SetExplicitWrapSize(true);Wrap->SetWrapSize(Width);Wrap->SetInnerSlotPadding(FVector2D(12/Scale,3/Scale));Band->AddChildToVerticalBox(Wrap);
        for(const auto* R:Effects)
        {
            auto* Pair=WidgetTree->ConstructWidget<UHorizontalBox>();
            float LabelWidth=0;
            if(!R->Label.IsEmpty() && R->FieldId!=ColdSteelDetail::Fields::Special.Id)
            {
                auto* Caption=Text(R->Label,14,ColdSteelUI::ItemTooltipSecondary);Caption->SetWrapTextAt(Width*.4f);
                Pair->AddChildToHorizontalBox(Caption)->SetPadding(FMargin(0,0,4/Scale,0));
                Caption->TakeWidget()->SlatePrepass(1.f);
                LabelWidth=FMath::Min(float(Caption->GetDesiredSize().X)+4/Scale,Width*.45f);
            }
            auto* Value=Text(R->Value,14,ColdSteelUI::ItemTooltipText,R->ShowsEffectArrow());
            Value->SetWrapTextAt(FMath::Max(1.f,Width-LabelWidth));
            BindDetailValue(*R,Value);
            Pair->AddChildToHorizontalBox(WithEffectArrow(Value,*R,Width-LabelWidth));Wrap->AddChild(Pair);
        }
    }
    if(Presentation.bHasSet)
    {
        Separate();
        auto* Band=DetailGroup(DetailBody,TEXT("套装"),false,FString());
        auto* Progress=Text(FString::Printf(TEXT("%s（%d/%d）"),*Presentation.Set.Name,Presentation.Set.Equipped,Presentation.Set.Total),14,ColdSteelUI::ItemTooltipText,true);
        Band->AddChildToVerticalBox(Progress);DetailSetProgress=Progress;
    }
    TArray<const FRow*> Changes;
    for(const auto& R:Presentation.Comparison)if(R.Tone)Changes.Add(&R);
    Changes.StableSort([this](const FRow& A,const FRow& B){
        return ColdSteelDetail::ComparisonRank(Presentation.DetailKind,A.FieldId)<ColdSteelDetail::ComparisonRank(Presentation.DetailKind,B.FieldId);
    });
    const FRow* Loss=nullptr;
    for(const auto* R:Changes)if(R->Tone<0){Loss=R;break;}
    if(Changes.Num()>2)Changes.SetNum(2,EAllowShrinking::No);
    if(Loss && !Changes.ContainsByPredicate([](const FRow* R){return R->Tone<0;}))Changes.Last()=Loss;
    if(!Changes.IsEmpty())
    {
        Separate();auto* Band=DetailGroup(DetailBody,TEXT("装备对比"),false,FString());
        Band->AddChildToVerticalBox(Text(Presentation.ComparisonTitle,13,ColdSteelUI::ItemTooltipSecondary));
        for(const auto* R:Changes)
        {
            DetailValue(Band,*R,InnerWidth()-MetricsLayout::GroupRail(WidthPixels,Scale),nullptr,true);
        }
    }
}
