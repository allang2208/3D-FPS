#include "ColdSteelDetailRules.h"
#include "ColdSteelItemTooltip.h"
#include "ColdSteelTextToolTip.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelFoodPresentation.h"
#include "ColdSteelDisclosureIndicator.h"
#include "SColdSteelEffectArrow.h"
#include "ColdSteelWeaponText.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/ButtonSlot.h"
#include "Components/ExpandableArea.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/ProgressBar.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/ScaleBox.h"
#include "Components/ScrollBox.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/UniformGridPanel.h"
#include "Components/UniformGridSlot.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/NativeWidgetHost.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"
#include "Widgets/SLeafWidget.h"

namespace
{
class SItemTooltipCloseIcon final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SItemTooltipCloseIcon){} SLATE_ARGUMENT(float,PixelScale) SLATE_END_ARGS()
    void Construct(const FArguments& Args){IconScale=Args._PixelScale;}
    virtual FVector2D ComputeDesiredSize(float)const override{return FVector2D(24/IconScale,24/IconScale);}
    virtual int32 OnPaint(const FPaintArgs&,const FGeometry& Geometry,const FSlateRect&,FSlateWindowElementList& Out,int32 Layer,const FWidgetStyle& Style,bool)const override
    {
        const FVector2f Center=FVector2f(Geometry.GetLocalSize())*.5f;
        const float Half=4.5f/IconScale;
        const FLinearColor Color=ColdSteelUI::ItemTooltipSecondary*Style.GetColorAndOpacityTint();
        FSlateDrawElement::MakeLines(Out,Layer,Geometry.ToPaintGeometry(),TArray<FVector2f>{Center+FVector2f(-Half,-Half),Center+FVector2f(Half,Half)},ESlateDrawEffect::None,Color,true,1.5f/IconScale);
        FSlateDrawElement::MakeLines(Out,Layer,Geometry.ToPaintGeometry(),TArray<FVector2f>{Center+FVector2f(-Half,Half),Center+FVector2f(Half,-Half)},ESlateDrawEffect::None,Color,true,1.5f/IconScale);
        return Layer;
    }
private:
    float IconScale=1;
};
class SItemTooltipDashedRule final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SItemTooltipDashedRule){} SLATE_ARGUMENT(float,PixelScale) SLATE_END_ARGS()
    void Construct(const FArguments& Args){RuleScale=Args._PixelScale;}
    virtual FVector2D ComputeDesiredSize(float)const override{return FVector2D(1,1/RuleScale);}
    virtual int32 OnPaint(const FPaintArgs&,const FGeometry& Geometry,const FSlateRect&,FSlateWindowElementList& Out,int32 Layer,const FWidgetStyle& Style,bool)const override
    {
        const float Width=Geometry.GetLocalSize().X,Dash=5/RuleScale,Pitch=9/RuleScale;
        const auto Color=ColdSteelUI::ItemTooltipGoldRule*Style.GetColorAndOpacityTint();
        for(float X=0;X<Width;X+=Pitch)
            FSlateDrawElement::MakeBox(Out,Layer,Geometry.ToPaintGeometry(FVector2D(FMath::Min(Dash,Width-X),1/RuleScale),FSlateLayoutTransform(FVector2D(X,0))),FCoreStyle::Get().GetBrush(TEXT("WhiteBrush")),ESlateDrawEffect::None,Color);
        return Layer;
    }
private:
    float RuleScale=1;
};
bool TooltipNumeric(const FString& Value)
{
    FString Remainder=Value;
    for(const TCHAR* Unit:{TEXT("m/s"),TEXT("ms"),TEXT("cm"),TEXT("mm"),TEXT("s"),TEXT("m"),TEXT("发"),TEXT("秒"),TEXT("分"),TEXT("米"),TEXT("次"),TEXT("个"),TEXT("点"),TEXT("级")})Remainder.ReplaceInline(Unit,TEXT(""),ESearchCase::CaseSensitive);
    bool HasNumber=false;
    for(const TCHAR Character:Remainder)
    {
        if(FChar::IsDigit(Character)){HasNumber=true;continue;}
        if(Character==TEXT('∞')){HasNumber=true;continue;}
        if(!FCString::Strchr(TEXT(" +-−×/.,%()（）→:°"),Character))return false;
    }
    return HasNumber;
}
FSlateChildSize TooltipFill(float Weight=1.f)
{FSlateChildSize Result(ESlateSizeRule::Fill);Result.Value=Weight;return Result;}
FSlateFontInfo ItemCardFont(float Pixels, float Scale, bool bHeading = false)
{
    using ColdSteelUI::ETextWeight;
    ETextWeight Weight = ETextWeight::Regular;
    if (Pixels >= 20.f) Weight = ETextWeight::Bold;
    else if (bHeading || Pixels >= 16.f) Weight = ETextWeight::SemiBold;
    return ColdSteelUI::TextFont(Pixels * .75f / Scale, Weight);
}
FString TooltipLabel(const FString& Label)
{return Label;}
/**
 * 「特殊性质」段按类别上色。Icon 是目录里的语义标签，未知标签落到中性色，
 * 这样将来新增武器类型不需要改这里。
 */
const FLinearColor& TraitColor(const FString& Icon)
{
    if(Icon==TEXT("special")) return ColdSteelUI::ItemTraitSpecial;
    if(Icon==TEXT("magic")) return ColdSteelUI::ItemTraitMagic;
    if(Icon==TEXT("mechanic")) return ColdSteelUI::ItemTraitMechanic;
    if(Icon==TEXT("drawback")) return ColdSteelUI::ItemTraitDrawback;
    return ColdSteelUI::ItemTraitNeutral;
}
}

float UColdSteelItemTooltip::InnerWidth()const{return FMath::Max(1.f,(WidthPixels-42)/Scale);}
bool FColdSteelTooltipRow::ShowsEffectArrow() const
{
    if(!Tone || bSection || bStacked || Value.IsEmpty())return false;
    if(!CompactValue.IsEmpty())return true;
    if(bInlineStatModifier)
    {
        for(TCHAR Character : Value)if(FChar::IsDigit(Character))return true;
        return false;
    }
    if(Value.Len()>1 && (Value[0]=='+' || Value[0]=='-' || Value[0]==TEXT('−')) && FChar::IsDigit(Value[1]))return true;
    return TooltipNumeric(Value);
}

UWidget* UColdSteelItemTooltip::WithEffectArrow(UTextBlock* Value,const FColdSteelTooltipRow& Row,float AvailableWidth)
{
    if(!Presentation.bEquipment || !Row.ShowsEffectArrow() || !EffectArrowAtlas)return Value;
    auto* Pair=WidgetTree->ConstructWidget<UHorizontalBox>();
    auto* Arrow=WidgetTree->ConstructWidget<UNativeWidgetHost>();
    Arrow->SetVisibility(ESlateVisibility::HitTestInvisible);
    Arrow->SetContent(SNew(SColdSteelEffectArrow).Atlas(EffectArrowAtlas).Gain(Row.Tone>0).PixelScale(Scale));
    auto* IconSlot=Pair->AddChildToHorizontalBox(Arrow);
    IconSlot->SetVerticalAlignment(VAlign_Center);
    IconSlot->SetPadding(FMargin(0,0,6/Scale,0));
    Value->SetWrapTextAt(FMath::Max(1.f,AvailableWidth-24/Scale));
    Pair->AddChildToHorizontalBox(Value)->SetVerticalAlignment(VAlign_Center);
    return Pair;
}
UTextBlock* UColdSteelItemTooltip::Text(const FString& Value,float Pixels,const FLinearColor& Color,bool bHeading)
{
    auto* Result=WidgetTree->ConstructWidget<UTextBlock>();Result->SetText(FText::FromString(Value));
    Result->SetFont(ItemCardFont(Pixels,Scale,bHeading));
    Result->SetColorAndOpacity(Color);Result->SetWrapTextAt(InnerWidth());
    Result->SetVisibility(ESlateVisibility::HitTestInvisible);return Result;
}
const FColdSteelTooltipRow& UColdSteelItemTooltip::RowData(const FRowView& View,const FColdSteelTooltipContent& Content)
{
    if(View.Card==-4)return Content.SummaryPreview[View.Row];
    if(View.Card==-3)return Content.Set.Bonuses[View.Row];
    if(View.Card==-1)return Content.Summary[View.Row];
    if(View.Card==-2)return Content.Comparison[View.Row];
    return Content.Cards[View.Card].Rows[View.Row];
}
void UColdSteelItemTooltip::AddRule(UVerticalBox* Column,float Top,float Bottom,bool Dashed,bool Dark)
{
    auto* Height=WidgetTree->ConstructWidget<USizeBox>();Height->SetHeightOverride(1/Scale);
    if(Dashed&&!Dark)
    {
        auto* Host=WidgetTree->ConstructWidget<UNativeWidgetHost>();Host->SetVisibility(ESlateVisibility::HitTestInvisible);
        Host->SetContent(SNew(SItemTooltipDashedRule).PixelScale(Scale));Height->SetContent(Host);
    }
    else
    {
        auto* Rule=WidgetTree->ConstructWidget<UBorder>();Rule->SetPadding(FMargin(0));Rule->SetBrush(ColdSteelUI::RoundedBrush(Dark?ColdSteelUI::ItemTooltipBorder:ColdSteelUI::ItemTooltipGoldRule,0,FLinearColor::Transparent,0));Height->SetContent(Rule);
    }
    Column->AddChildToVerticalBox(Height)->SetPadding(FMargin(0,Top/Scale,0,Bottom/Scale));
}
UWidget* UColdSteelItemTooltip::AddRow(UVerticalBox* Column,const FColdSteelTooltipRow& Row,int32 CardIndex,int32 RowIndex,bool Compact)
{
    if(Row.bSection)
    {
        auto* Heading=Text(Row.Label,14,Row.Tone<0?ColdSteelUI::ItemTooltipText:ColdSteelUI::ItemTooltipGold,true);
        Column->AddChildToVerticalBox(Heading)->SetPadding(FMargin(0,12/Scale,0,4/Scale));
        if(Row.bDashedAfter)AddRule(Column,9,5,true);
        return Heading;
    }
    if(Row.bStacked)
    {
        auto* Group=WidgetTree->ConstructWidget<UVerticalBox>();Column->AddChildToVerticalBox(Group)->SetPadding(FMargin(0,6/Scale,0,4/Scale));
        auto* Label=Text(Row.Label,12,ColdSteelUI::ItemTooltipSecondary);Group->AddChildToVerticalBox(Label);
        auto* Value=Text(Row.Value,14,ColdSteelUI::ItemTooltipText);Value->SetLineHeightPercentage(1.15f);Value->SetJustification(ETextJustify::Left);
        Group->AddChildToVerticalBox(Value)->SetPadding(FMargin(0,3/Scale,0,0));RowViews.Add({CardIndex,RowIndex,Row.Tone,Label,Value});
        if(Row.bDashedAfter)AddRule(Column,9,5,true);
        return Group;
    }
    auto* Line=WidgetTree->ConstructWidget<UHorizontalBox>();
    Column->AddChildToVerticalBox(Line)->SetPadding(FMargin(0,5/Scale));
    const bool Paired=!Row.Label.IsEmpty()||Row.bContinuation;
    UTextBlock* Label=nullptr;
    if(Paired)
    {
        Label=Text(TooltipLabel(Row.Label),14,ColdSteelUI::ItemTooltipSecondary);Label->SetWrapTextAt(FMath::Max(1.f,InnerWidth()*.4f-12/Scale));
        auto* LabelSlot=Line->AddChildToHorizontalBox(Label);LabelSlot->SetSize(TooltipFill(.4f));LabelSlot->SetPadding(FMargin(0,0,12/Scale,0));
    }
    const FString& Display=Compact&&!Row.CompactValue.IsEmpty()?Row.CompactValue:Row.Value;
    auto* Value=Text(Display,14,Presentation.bEquipment?ColdSteelUI::ItemTooltipText:
        Row.Tone>0?ColdSteelUI::ItemTooltipPositive:Row.Tone<0?ColdSteelUI::ItemTooltipNegative:ColdSteelUI::ItemTooltipText);
    Value->SetWrapTextAt(InnerWidth()*(Paired?.6f:1.f));Value->SetJustification(Paired?ETextJustify::Right:ETextJustify::Left);
    auto* ValueSlot=Line->AddChildToHorizontalBox(WithEffectArrow(Value,Row,InnerWidth()*(Paired?.6f:1.f)));
    ValueSlot->SetSize(TooltipFill(Paired?.6f:1.f));
    ValueSlot->SetHorizontalAlignment(Paired?HAlign_Right:HAlign_Left);
    RowViews.Add({CardIndex,RowIndex,Row.Tone,Label,Value,14.f,Compact,false});
    if(Row.bDashedAfter)AddRule(Column,9,5,true);
    return Line;
}
void UColdSteelItemTooltip::AddCoreGrid(UVerticalBox* Body)
{
    const bool bGrouped=Presentation.Summary.ContainsByPredicate([](const auto& R){return R.bSection&&(R.Label==TEXT("增益")||R.Label==TEXT("减益"));});
    if(!bGrouped)
        Body->AddChildToVerticalBox(Text(TEXT("核心属性"),16,ColdSteelUI::ItemTooltipGold))->SetPadding(FMargin(0,0,0,6/Scale));
    if(bGrouped)
    {
        for(int32 Index=0;Index<Presentation.Summary.Num();++Index)
        {
            const auto& Row=Presentation.Summary[Index];
            const FLinearColor Tone=Row.Tone>0?ColdSteelUI::ItemTooltipGold:ColdSteelUI::ItemTooltipText;
            if(Row.bSection)
            {
                // One neutral hairline between the gain and loss blocks; the
                // colored headings and values carry the gain/loss semantics.
                if(Index>0)AddRule(Body,8,6,false,true);
                auto* Heading=Text(Row.Label,14,Tone,true);
                Body->AddChildToVerticalBox(Heading)->SetPadding(FMargin(0,0,0,4/Scale));
                continue;
            }
            auto* Line=WidgetTree->ConstructWidget<UHorizontalBox>();
            Body->AddChildToVerticalBox(Line)->SetPadding(FMargin(0,5/Scale));
            auto* Label=Text(TooltipLabel(Row.Label),14,Presentation.bEquipment?ColdSteelUI::ItemTooltipSecondary:Tone);Label->SetWrapTextAt(FMath::Max(1.f,InnerWidth()*.44f));
            Line->AddChildToHorizontalBox(Label)->SetSize(TooltipFill(.46f));
            auto* Value=Text(Row.Value,16,Presentation.bEquipment?ColdSteelUI::ItemTooltipText:Tone);Value->SetWrapTextAt(FMath::Max(1.f,InnerWidth()*.54f));Value->SetJustification(ETextJustify::Right);
            auto* ValueSlot=Line->AddChildToHorizontalBox(WithEffectArrow(Value,Row,InnerWidth()*.54f));
            ValueSlot->SetSize(TooltipFill(.54f));ValueSlot->SetHorizontalAlignment(HAlign_Right);
            RowViews.Add({-1,Index,Row.Tone,Label,Value,16.f,false,false,true});
        }
        // 护甲正是走分组摘要的那一类，套装块必须在这条返回之前渲染，
        // 否则「锁子甲套装（4/5）」永远不出现。
        AddSetBlock(Body);
        return;
    }
    const int32 Columns=Presentation.bEquipment && bPinned && WidthPixels>=480?3:WidthPixels>=340?2:1;
    const float CellGap=Columns>1?12.f/Scale:0.f;
    const float CellWidth=InnerWidth()/Columns-CellGap;
    auto* Grid=WidgetTree->ConstructWidget<UUniformGridPanel>();Body->AddChildToVerticalBox(Grid);
    for(int32 Index=0;Index<Presentation.Summary.Num();++Index)
    {
        const auto& Row=Presentation.Summary[Index];
        int32 CellIndex=Index;
        if(Columns==3 && Presentation.Summary.Num()==6 && Presentation.Summary[2].Label==ColdSteelWeaponText::Capacity &&
            Presentation.Summary[3].Label==ColdSteelWeaponText::EffectiveRange && (Index==2 || Index==3))
            CellIndex=5-Index;
        const int32 X=CellIndex%Columns,Y=CellIndex/Columns;
        auto* Width=WidgetTree->ConstructWidget<USizeBox>();Width->SetWidthOverride(CellWidth);
        auto* Cell=WidgetTree->ConstructWidget<UVerticalBox>();Width->SetContent(Cell);
        auto* Label=Text(TooltipLabel(Row.Label),14,ColdSteelUI::ItemTooltipSecondary);Label->SetWrapTextAt(CellWidth);Cell->AddChildToVerticalBox(Label);
        const float Pixels=TooltipNumeric(Row.Value)?24.f:16.f;
        auto* Value=Text(Row.Value,Pixels,Presentation.bEquipment?ColdSteelUI::ItemTooltipText:
            Row.Tone>0?ColdSteelUI::ItemTooltipPositive:Row.Tone<0?ColdSteelUI::ItemTooltipNegative:ColdSteelUI::ItemTooltipText);
        Value->SetWrapTextAt(CellWidth);Cell->AddChildToVerticalBox(WithEffectArrow(Value,Row,CellWidth))->SetPadding(FMargin(0,3/Scale,0,0));
        if(Columns!=3 || Y<(Presentation.Summary.Num()-1)/Columns)AddRule(Cell,7,0);
        auto* Spaced=WidgetTree->ConstructWidget<UBorder>();Spaced->SetPadding(FMargin(0,5/Scale,X<Columns-1?CellGap:0,5/Scale));Spaced->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent,0,FLinearColor::Transparent,0));
        Spaced->SetContent(Width);auto* GridSlot=Grid->AddChildToUniformGrid(Spaced,Y,X);GridSlot->SetHorizontalAlignment(HAlign_Fill);GridSlot->SetVerticalAlignment(VAlign_Top);
        RowViews.Add({-1,Index,Row.Tone,Label,Value,Pixels,false,true});
    }
    // 套装进度接在数值下面（用户 2026-10-22 要求）：先报「锁子甲套装（4/5）」，
    // 再列出凑齐后才生效的属性。未凑齐也用同样版式，让玩家自己判断差的那件值不值。
    AddSetBlock(Body);
}
void UColdSteelItemTooltip::AddSetBlock(UVerticalBox* Body)
{
    if(!Presentation.bHasSet||Presentation.Set.Name.IsEmpty())return;
    const auto& Set=Presentation.Set;
    // 与 2.23 分组摘要同一条中性暗线分隔，不再叠背景色块或第二套配色。
    AddRule(Body,10,8,false,true);
    auto* Line=WidgetTree->ConstructWidget<UHorizontalBox>();
    Body->AddChildToVerticalBox(Line)->SetPadding(FMargin(0,0,0,4/Scale));
    auto* Name=Text(Set.Name,14,ColdSteelUI::ItemTooltipGold,true);
    Name->SetWrapTextAt(FMath::Max(1.f,InnerWidth()*.62f));
    auto* NameSlot=Line->AddChildToHorizontalBox(Name);NameSlot->SetSize(TooltipFill(.62f));NameSlot->SetVerticalAlignment(VAlign_Center);
    // 件数用等宽数字右对齐，凑齐与否只靠这一处颜色区分，不加图标。
    const FString Count=FString::Printf(TEXT("（%d/%d）"),Set.Equipped,Set.Total);
    auto* Progress=Text(Count,14,Set.bComplete?ColdSteelUI::ItemTooltipGold:ColdSteelUI::ItemTooltipSecondary);
    Progress->SetJustification(ETextJustify::Right);
    Line->AddChildToHorizontalBox(Progress)->SetSize(TooltipFill(.38f));
    for(int32 Index=0;Index<Set.Bonuses.Num();++Index)
    {
        const auto& Bonus=Set.Bonuses[Index];
        auto* Row=WidgetTree->ConstructWidget<UHorizontalBox>();
        Body->AddChildToVerticalBox(Row)->SetPadding(FMargin(0,2/Scale,0,2/Scale));
        // 未凑齐时属性整体降为次要色，读起来是「还没生效」而不是「已经给了」。
        const FLinearColor Tone=Set.bComplete?ColdSteelUI::ItemTooltipText:ColdSteelUI::ItemTooltipSecondary;
        auto* Label=Text(Bonus.Label,14,Tone);Label->SetWrapTextAt(FMath::Max(1.f,InnerWidth()*.46f));
        Row->AddChildToHorizontalBox(Label)->SetSize(TooltipFill(.46f));
        auto* Value=Text(Bonus.Value,14,Tone);
        Value->SetWrapTextAt(FMath::Max(1.f,InnerWidth()*.54f));Value->SetJustification(ETextJustify::Right);
        auto* ValueSlot=Row->AddChildToHorizontalBox(Value);
        ValueSlot->SetSize(TooltipFill(.54f));ValueSlot->SetHorizontalAlignment(HAlign_Right);
        // 套装行不进 RowViews：UpdateRows 会按索引回查 Presentation.Summary，
        // 套装数据不在那张表里，登记进去会越界。这些行内容本身是静态的。
    }
}
UExpandableArea* UColdSteelItemTooltip::AddSection(UVerticalBox* Column,const FString& Key,const FString& Title,bool Open,const FString& Note)
{
    auto* Area=WidgetTree->ConstructWidget<UExpandableArea>();
    auto SectionStyle=Area->GetStyle();SectionStyle.CollapsedImage.DrawAs=ESlateBrushDrawType::NoDrawType;SectionStyle.CollapsedImage.ImageSize=FVector2D::ZeroVector;SectionStyle.ExpandedImage=SectionStyle.CollapsedImage;Area->SetStyle(SectionStyle);
    Area->SetBorderBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent,0,FLinearColor::Transparent,0));
    Area->SetHeaderPadding(FMargin(0,7/Scale));Area->SetAreaPadding(FMargin(0,0,0,6/Scale));
    const bool IsOpen=Expanded.Contains(Key)?Expanded[Key]:Open;
    const bool Intro=bStartDisclosureIntro&&!IsOpen;if(Intro)bStartDisclosureIntro=false;
    auto* HeadingRow=WidgetTree->ConstructWidget<UHorizontalBox>();
    auto* Arrow=WidgetTree->ConstructWidget<UColdSteelDisclosureIndicator>();Arrow->Configure(Scale,IsOpen,Area,Intro);Disclosures.Add(Key,Arrow);
    auto* ArrowSlot=HeadingRow->AddChildToHorizontalBox(Arrow);ArrowSlot->SetPadding(FMargin(0,0,6/Scale,0));ArrowSlot->SetVerticalAlignment(VAlign_Center);
    auto* Heading=Text(Title,14,ColdSteelUI::ItemTooltipGold,true);Heading->SetWrapTextAt(FMath::Max(1.f,InnerWidth()-40/Scale));
    auto* HeadingSlot=HeadingRow->AddChildToHorizontalBox(Heading);HeadingSlot->SetSize(TooltipFill());HeadingSlot->SetVerticalAlignment(VAlign_Center);
    if(!Note.IsEmpty())
    {
        auto* Caption=Text(Note,14,ColdSteelUI::ItemTooltipSecondary);
        Caption->SetWrapTextAt(FMath::Max(1.f,InnerWidth()*.58f));Caption->SetJustification(ETextJustify::Right);
        HeadingRow->AddChildToHorizontalBox(Caption)->SetVerticalAlignment(VAlign_Center);
    }
    Area->SetContentForSlot(TEXT("Header"),HeadingRow);
    Area->SetContentForSlot(TEXT("Body"),WidgetTree->ConstructWidget<UVerticalBox>());
    Area->SetIsExpanded(IsOpen);
    Area->OnExpansionChanged.AddDynamic(this,&ThisClass::ExpansionChanged);Sections.Add(Key,Area);
    Column->AddChildToVerticalBox(Area);AddRule(Column,0,0);return Area;
}
void UColdSteelItemTooltip::AddDetails(UVerticalBox* Body)
{
    for(int32 Index=0;Index+1<Presentation.Cards.Num();++Index)
    {
        const auto& Card=Presentation.Cards[Index];
        const bool Enchantment=Card.Title==TEXT("附魔效果");
        const bool Modification=Card.Title==TEXT("改造项目");
        const auto* Affix=Enchantment?Card.Rows.FindByPredicate([](const auto& R){return R.Label==TEXT("当前词缀");}):nullptr;
        const FString Note=Affix?TEXT("词缀：")+Affix->Value:FString();
        const FString Key=TEXT("extra:")+Card.Title;
        auto* Section=AddSection(Body,Key,Enchantment?TEXT("附魔"):Modification?TEXT("改造"):Card.Title,
            Presentation.bEquipment && (Enchantment||Modification),Note);
        auto* Rows=CastChecked<UVerticalBox>(Section->GetContentForSlot(TEXT("Body")));
        for(int32 Row=0;Row<Card.Rows.Num();++Row)
        {
            const auto& Entry=Card.Rows[Row];
            if(&Entry==Affix || (Row==0 && Modification && Entry.bSection && Entry.Label==TEXT("合计改造数值")))continue;
            AddRow(Rows,Entry,Index,Row);
        }
    }
    if(!Presentation.ComparisonTitle.IsEmpty())
    {
        auto* Line=WidgetTree->ConstructWidget<UHorizontalBox>();
        Body->AddChildToVerticalBox(Line)->SetPadding(FMargin(0,10/Scale,0,6/Scale));
        Line->AddChildToHorizontalBox(Text(TEXT("装备对比"),16,ColdSteelUI::ItemTooltipGold))->SetVerticalAlignment(VAlign_Center);
        ComparisonText=Text(Presentation.ComparisonTitle,14,ColdSteelUI::ItemTooltipSecondary);
        ComparisonText->SetWrapTextAt(FMath::Max(1.f,InnerWidth()-88/Scale));
        auto* CaptionSlot=Line->AddChildToHorizontalBox(ComparisonText);CaptionSlot->SetSize(TooltipFill());
        CaptionSlot->SetPadding(FMargin(12/Scale,0,0,0));CaptionSlot->SetVerticalAlignment(VAlign_Center);
        for(int32 Index=0;Index<FMath::Min(3,Presentation.Comparison.Num());++Index)
        {AddRow(Body,Presentation.Comparison[Index],-2,Index,true);AddRule(Body,2,2);}
    }
    if(!Presentation.bEquipment)
        Body->AddChildToVerticalBox(Text(TEXT("进阶详情"),16,ColdSteelUI::ItemTooltipGold))->SetPadding(FMargin(0,8/Scale,0,6/Scale));
    if(!Presentation.Cards.IsEmpty()||!Presentation.Comparison.IsEmpty())
    {
        auto* Area=AddSection(Body,TEXT("main:details"),TEXT("详细参数"),false);auto* Rows=Cast<UVerticalBox>(Area->GetContentForSlot(TEXT("Body")));
        if(!Presentation.bEquipment&&!Presentation.Summary.IsEmpty()&&!Presentation.Summary.ContainsByPredicate([](const auto& R){return R.bSection&&(R.Label==TEXT("增益")||R.Label==TEXT("减益"));}))
        {
            AddRow(Rows,{TEXT("核心参数"),TEXT(""),0,true},-1,0);
            for(int32 Index=0;Index<Presentation.Summary.Num();++Index)AddRow(Rows,Presentation.Summary[Index],-1,Index);
            AddRule(Rows,8,2);
        }
        if(!Presentation.Cards.IsEmpty())
        {
            const int32 CardIndex=Presentation.Cards.Num()-1;const auto& Main=Presentation.Cards[CardIndex];
            FString PendingHeading;
            for(int32 Index=0;Index<Main.Rows.Num();++Index)
            {
                const auto& Row=Main.Rows[Index];
                // Preview mechanisms are already visible above the details, once per view.
                if(Row.bPreview){if(Row.bSection)PendingHeading.Empty();continue;}
                if(Row.bSection){PendingHeading=Row.Label;continue;}
                if(Presentation.Summary.ContainsByPredicate([&](const auto& Core){return Core.Label==Row.Label&&Core.Value==Row.Value;}))continue;
                if(!PendingHeading.IsEmpty()){AddRow(Rows,{PendingHeading,TEXT(""),0,true},CardIndex,Index);PendingHeading.Empty();}
                UWidget* Detail=AddRow(Rows,Row,CardIndex,Index);
                if(Row.Label.StartsWith(TEXT("强化后")) || (!EnhancementTarget && Row.Label.Contains(TEXT("强化"))))
                    EnhancementTarget=Detail;
            }
        }
        if(!Presentation.Comparison.IsEmpty())
        {
            AddRule(Rows,12,8);Rows->AddChildToVerticalBox(Text(TEXT("完整装备对比"),14,ColdSteelUI::ItemTooltipGold,true));
            Rows->AddChildToVerticalBox(Text(TEXT("差值（已装备 → 当前查看）"),12,ColdSteelUI::ItemTooltipSecondary));
            for(int32 Index=0;Index<Presentation.Comparison.Num();++Index)AddRow(Rows,Presentation.Comparison[Index],-2,Index);
        }
    }
    if(!Presentation.Description.IsEmpty())
    {
        auto* Area=AddSection(Body,TEXT("description"),TEXT("物品说明"),!Presentation.bEquipment);
        auto* Description=Text(Presentation.Description,14,ColdSteelUI::ItemTooltipSecondary);Description->SetWrapTextAt(FMath::Max(1.f,InnerWidth()-30/Scale));
        Cast<UVerticalBox>(Area->GetContentForSlot(TEXT("Body")))->AddChildToVerticalBox(Description)->SetPadding(FMargin(30/Scale,0,0,0));
    }
    if(!Presentation.Traits.IsEmpty())
    {
        // Placed directly under 物品说明 so the mechanical character of a weapon is
        // read straight after its background text. Only weapons carry traits, so
        // other categories simply never render this section.
        auto* Area=AddSection(Body,TEXT("traits"),TEXT("特殊性质"),!Presentation.bEquipment);
        auto* Rows=Cast<UVerticalBox>(Area->GetContentForSlot(TEXT("Body")));
        for(int32 Index=0;Index<Presentation.Traits.Num();++Index)
        {
            const auto& Trait=Presentation.Traits[Index];
            auto* Line=Text(Trait.Text,14,TraitColor(Trait.Icon));
            Line->SetWrapTextAt(FMath::Max(1.f,InnerWidth()-30/Scale));
            Rows->AddChildToVerticalBox(Line)->SetPadding(FMargin(30/Scale,Index>0?6/Scale:0,0,0));
        }
    }
}
void UColdSteelItemTooltip::BuildCards()
{
    const float OldScroll=Vertical?Vertical->GetScrollOffset():0;const bool HadFocus=HasFocusedDescendants();
    RootColumn->ClearChildren();RowViews.Reset();Sections.Reset();Disclosures.Reset();ComparisonText=nullptr;FoodProgressBar=nullptr;
    EnhancementText=nullptr;EnhancementTarget=nullptr;ScopeText=nullptr;DetailBody=nullptr;
    DetailTabs.Reset();TabTitles.Reset();TabUnderlines.Reset();
    const bool Tabbed=bPinned && Presentation.bEquipment;
    Shadow->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::Gray(0,35),10/Scale,FLinearColor::Transparent,0));Shadow->SetRenderTranslation(FVector2D(2/Scale,4/Scale));
    Surface->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::ItemTooltipSurface,8/Scale,ColdSteelUI::ItemTooltipBorder,1/Scale));Surface->SetPadding(FMargin(0));
    Header=WidgetTree->ConstructWidget<UVerticalBox>();RootColumn->AddChildToVerticalBox(Header);
    auto* HeaderPanel=WidgetTree->ConstructWidget<UBorder>();HeaderPanel->SetPadding(FMargin(16/Scale));HeaderPanel->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::ItemTooltipHeader,8/Scale,FLinearColor::Transparent,0));Header->AddChildToVerticalBox(HeaderPanel);
    auto* Heading=WidgetTree->ConstructWidget<UHorizontalBox>();HeaderPanel->SetContent(Heading);
    const bool HasBadge=Tabbed && Presentation.EnhancementLevel>0;
    const float IconWidth=Tabbed?FMath::Min(ColdSteelDetail::Layout::Wide(WidthPixels)?ColdSteelDetail::Layout::HeaderIcon:ColdSteelDetail::Layout::NarrowHeaderIcon,WidthPixels*.20f):Presentation.bWideIcon?FMath::Min(bPinned?150.f:128.f,WidthPixels*.34f):64.f;
    const float IconHeight=Tabbed?46.f:64.f;
    auto* IconFrame=WidgetTree->ConstructWidget<USizeBox>();IconFrame->SetWidthOverride(IconWidth/Scale);IconFrame->SetHeightOverride(IconHeight/Scale);
    auto* PictureSlot=Heading->AddChildToHorizontalBox(IconFrame);PictureSlot->SetPadding(FMargin(0,0,16/Scale,0));PictureSlot->SetVerticalAlignment(VAlign_Center);
    auto* IconLayers=WidgetTree->ConstructWidget<UOverlay>();IconFrame->SetContent(IconLayers);
    auto* FitIcon=WidgetTree->ConstructWidget<UScaleBox>();FitIcon->SetStretch(EStretch::ScaleToFit);
    auto* FitSlot=IconLayers->AddChildToOverlay(FitIcon);FitSlot->SetHorizontalAlignment(HAlign_Fill);FitSlot->SetVerticalAlignment(VAlign_Fill);
    Icon=WidgetTree->ConstructWidget<UImage>();FitIcon->SetContent(Icon);
    MissingIcon=Text(TEXT("?"),24,ColdSteelUI::ItemTooltipSecondary);auto* MissingSlot=IconLayers->AddChildToOverlay(MissingIcon);MissingSlot->SetHorizontalAlignment(HAlign_Center);MissingSlot->SetVerticalAlignment(VAlign_Center);
    auto* Identity=WidgetTree->ConstructWidget<UVerticalBox>();auto* IdentitySlot=Heading->AddChildToHorizontalBox(Identity);IdentitySlot->SetSize(TooltipFill());IdentitySlot->SetVerticalAlignment(VAlign_Center);
    const float IdentityWidth=FMath::Max(1.f,(WidthPixels-32-IconWidth-16-(bPinned?32:0)-(HasBadge?78:0))/Scale);
    TitleText=Text(TEXT(""),20,ColdSteelUI::ItemTooltipText);TitleText->SetWrapTextAt(IdentityWidth);Identity->AddChildToVerticalBox(TitleText);
    MetaText=Text(TEXT(""),Tabbed?13:12,Tabbed?ColdSteelUI::ItemTooltipSecondary:ColdSteelUI::ItemTooltipGold);MetaText->SetWrapTextAt(IdentityWidth);Identity->AddChildToVerticalBox(MetaText)->SetPadding(FMargin(0,5/Scale,0,0));
    LocationText=Text(TEXT(""),12,ColdSteelUI::ItemTooltipSecondary);LocationText->SetWrapTextAt(IdentityWidth);Identity->AddChildToVerticalBox(LocationText)->SetPadding(FMargin(0,5/Scale,0,0));
    if(HasBadge)
    {
        auto* Badge=WidgetTree->ConstructWidget<UButton>();
        FButtonStyle Style=ColdSteelUI::ButtonStyle(Scale);
        Style.SetNormal(ColdSteelUI::RoundedBrush(FLinearColor::Transparent,4/Scale,ColdSteelUI::ItemTooltipGold,1/Scale));
        Style.SetHovered(ColdSteelUI::RoundedBrush(ColdSteelUI::ItemTooltipGoldRule,4/Scale,ColdSteelUI::ItemTooltipGold,1/Scale));
        Style.SetPressed(Style.Hovered);Style.SetNormalPadding(FMargin(0));Style.SetPressedPadding(FMargin(0));Badge->SetStyle(Style);
        EnhancementText=Text(TEXT(""),14,ColdSteelUI::ItemTooltipGold,true);Badge->SetContent(EnhancementText);
        CastChecked<UButtonSlot>(EnhancementText->Slot)->SetPadding(FMargin(6/Scale,2/Scale));
        Badge->OnClicked.AddDynamic(this,&ThisClass::ShowEnhancementDetails);
        const bool HasDefenseFormula=!Presentation.Cards.IsEmpty() && Presentation.Cards.Last().Rows.ContainsByPredicate(
            [](const FColdSteelTooltipRow& R){return R.FieldId==ColdSteelDetail::Fields::PhysicalDefenseFormula.Id || R.FieldId==ColdSteelDetail::Fields::MagicDefenseFormula.Id;});
        const bool HasFormula=!Presentation.Cards.IsEmpty() && Presentation.Cards.Last().Rows.ContainsByPredicate(
            [](const FColdSteelTooltipRow& R){const auto* F=ColdSteelDetail::Find(R.FieldId);return F && F->Group==ColdSteelDetail::EGroup::Formula;});
        ColdSteelToolTip::Set(*Badge,FText::FromString(HasDefenseFormula?TEXT("查看防御公式"):HasFormula?TEXT("查看伤害公式"):TEXT("查看强化相关参数")));
        Heading->AddChildToHorizontalBox(Badge)->SetVerticalAlignment(VAlign_Center);
    }
    Close=WidgetTree->ConstructWidget<UButton>();FButtonStyle CloseStyle=ColdSteelUI::ButtonStyle(Scale);
    CloseStyle.SetNormal(ColdSteelUI::RoundedBrush(FLinearColor::Transparent,4/Scale,FLinearColor::Transparent,0));
    CloseStyle.SetHovered(ColdSteelUI::RoundedBrush(ColdSteelUI::Gray(204),4/Scale,FLinearColor::Transparent,0));
    CloseStyle.SetPressed(ColdSteelUI::RoundedBrush(ColdSteelUI::Gray(204),4/Scale,FLinearColor::Transparent,0));
    CloseStyle.SetNormalPadding(FMargin(0));CloseStyle.SetPressedPadding(FMargin(0));Close->SetStyle(CloseStyle);
    auto* CloseIcon=WidgetTree->ConstructWidget<UNativeWidgetHost>();CloseIcon->SetVisibility(ESlateVisibility::HitTestInvisible);CloseIcon->SetContent(SNew(SItemTooltipCloseIcon).PixelScale(Scale));Close->SetContent(CloseIcon);
    auto* CloseContent=CastChecked<UButtonSlot>(CloseIcon->Slot);CloseContent->SetPadding(FMargin(0));CloseContent->SetHorizontalAlignment(HAlign_Fill);CloseContent->SetVerticalAlignment(VAlign_Fill);
    Close->OnClicked.AddDynamic(this,&ThisClass::CloseClicked);ColdSteelToolTip::Set(*Close, FText::FromString(TEXT("关闭详情（Esc）")));
    auto* CloseFrame=WidgetTree->ConstructWidget<USizeBox>();CloseFrame->SetWidthOverride(24/Scale);CloseFrame->SetHeightOverride(24/Scale);CloseFrame->SetContent(Close);CloseFrame->SetVisibility(bPinned?ESlateVisibility::Visible:ESlateVisibility::Collapsed);
    auto* CloseSlot=Heading->AddChildToHorizontalBox(CloseFrame);CloseSlot->SetPadding(FMargin(8/Scale,0,0,0));CloseSlot->SetVerticalAlignment(VAlign_Top);
    BodyHeight=WidgetTree->ConstructWidget<USizeBox>();
    const float BodyInset=ColdSteelDetail::Layout::BodyInset/Scale;
    RootColumn->AddChildToVerticalBox(BodyHeight)->SetPadding(FMargin(ColdSteelDetail::Layout::SideInset/Scale,BodyInset,ColdSteelDetail::Layout::SideInset/Scale,Tabbed?BodyInset:0.f));
    Vertical=WidgetTree->ConstructWidget<UScrollBox>();Vertical->SetAllowOverscroll(false);Vertical->SetScrollbarThickness(FVector2D(6/Scale,6/Scale));Vertical->SetConsumeMouseWheel(EConsumeMouseWheel::WhenScrollingPossible);BodyHeight->SetContent(Vertical);
    Cards=WidgetTree->ConstructWidget<UHorizontalBox>();Vertical->AddChild(Cards);auto* Body=WidgetTree->ConstructWidget<UVerticalBox>();Cards->AddChildToHorizontalBox(Body)->SetSize(TooltipFill());
    if(Tabbed)
    {
        DetailBody=Body;
        BuildDetailTabs();
        BuildDetailPage();
    }
    else BuildStandardBody(Body);
    FooterFrame=WidgetTree->ConstructWidget<UBorder>();FooterFrame->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent,0,FLinearColor::Transparent,0));FooterFrame->SetPadding(FMargin(16/Scale,10/Scale,16/Scale,12/Scale));RootColumn->AddChildToVerticalBox(FooterFrame);
    auto* Footer=WidgetTree->ConstructWidget<UVerticalBox>();FooterFrame->SetContent(Footer);AddRule(Footer,0,9);
    FooterText=Text(TEXT(""),12,ColdSteelUI::ItemTooltipSecondary);FooterText->SetJustification(ETextJustify::Center);Footer->AddChildToVerticalBox(FooterText);
    Vertical->SetScrollOffset(OldScroll);if(HadFocus)SetKeyboardFocus();
}
void UColdSteelItemTooltip::BuildStandardBody(UVerticalBox* Body)
{
    AddCoreGrid(Body);
    ScopeText=Text(TEXT(""),12,ColdSteelUI::ItemTooltipSecondary);
    Body->AddChildToVerticalBox(ScopeText)->SetPadding(FMargin(0,7/Scale,0,0));
    if(!Presentation.SummaryPreview.IsEmpty())
    {
        AddRule(Body,10,0,false,true);
        for(int32 Index=0;Index<Presentation.SummaryPreview.Num();++Index)
            AddRow(Body,Presentation.SummaryPreview[Index],-4,Index);
    }
    if(!Presentation.Cards.IsEmpty())
    {
        const int32 CardIndex=Presentation.Cards.Num()-1;const auto& Main=Presentation.Cards[CardIndex];
        for(int32 Index=0;Index<Main.Rows.Num();++Index)
            if(Main.Rows[Index].bPreview)AddRow(Body,Main.Rows[Index],CardIndex,Index);
    }
    AddLifetimeBar(Body);
    if(bPinned)AddDetails(Body);
}
void UColdSteelItemTooltip::AddLifetimeBar(UVerticalBox* Body)
{
    if(Presentation.HasLifetimeBar())
    {
        FoodProgressBar=WidgetTree->ConstructWidget<UProgressBar>();
        FProgressBarStyle Style;
        Style.SetBackgroundImage(ColdSteelUI::RoundedBrush(ColdSteelUI::Gray(205),2/Scale,FLinearColor::Transparent,0));
        Style.SetFillImage(ColdSteelUI::RoundedBrush(FLinearColor::White,2/Scale,FLinearColor::Transparent,0));
        FoodProgressBar->SetWidgetStyle(Style);FoodProgressBar->SetBarFillType(EProgressBarFillType::LeftToRight);
        FoodProgressBar->SetBarFillStyle(EProgressBarFillStyle::Scale);
        FoodProgressBar->SetVisibility(ESlateVisibility::HitTestInvisible);
        auto* BarFrame=WidgetTree->ConstructWidget<USizeBox>();BarFrame->SetHeightOverride(4/Scale);BarFrame->SetContent(FoodProgressBar);
        Body->AddChildToVerticalBox(BarFrame)->SetPadding(FMargin(0,9/Scale,0,4/Scale));
    }
}
void UColdSteelItemTooltip::UpdateRows(const FColdSteelTooltipContent* Previous)
{
    auto Set=[](UTextBlock* Block,const FString& Value){if(Block&&Block->GetText().ToString()!=Value)Block->SetText(FText::FromString(Value));};
    Set(TitleText,Presentation.Name);
    if(DetailBody && DetailSetProgress.IsValid())
        Set(DetailSetProgress.Get(),FString::Printf(TEXT("%s（%d/%d）"),*Presentation.Set.Name,Presentation.Set.Equipped,Presentation.Set.Total));
    FooterFrame->SetVisibility(DetailBody && (!PreviewInstance.IsSet() || PreviewInstance->ActionHint.IsEmpty()) ? ESlateVisibility::Collapsed : ESlateVisibility::SelfHitTestInvisible);
    if(PreviewInstance.IsSet())Set(FooterText,PreviewInstance->ActionHint);
    else Set(FooterText,bPinned?TEXT("已固定 · 滚轮浏览 · Esc 关闭"):TEXT("点击物品或按 F1 查看完整详情"));
    FString Meta=Presentation.Type;
    if(DetailBody && !Presentation.Cards.IsEmpty())
        if(const auto* Kind=Presentation.Cards.Last().Rows.FindByPredicate([](const auto& R){return R.FieldId==ColdSteelDetail::Fields::WeaponType.Id;}))
            if(!Kind->Value.IsEmpty())Meta=Kind->Value;
    const FString RarityLabel=ColdSteelUI::RarityLabel(Presentation.Rarity);
    if(!RarityLabel.IsEmpty())Meta+=(Meta.IsEmpty()?FString():TEXT(" · "))+RarityLabel;
    if(Presentation.Level>0)Meta+=FString::Printf(TEXT(" · Lv.%d"),Presentation.Level);
    if(EnhancementText)Set(EnhancementText,FString::Printf(TEXT("强化 +%d"),Presentation.EnhancementLevel));
    else if(!Presentation.Enhancement.IsEmpty())Meta+=TEXT(" · ")+Presentation.Enhancement;
    const bool JoinLocation=bPinned && Presentation.bEquipment;
    if(JoinLocation)
    {
        FString Location=Presentation.Location;
        if(DetailBody && !PreviewInstance.IsSet())
        {
            if(Location==TEXT("背包"))Location.Empty();
            else Location.RemoveFromStart(TEXT("背包 · "));
        }
        if(!Location.IsEmpty())Meta+=TEXT(" · ")+Location;
    }
    Set(MetaText,Meta);Set(LocationText,Presentation.Location);Set(ScopeText,Presentation.ValueScope);Set(ComparisonText,Presentation.ComparisonTitle);
    LocationText->SetVisibility(JoinLocation?ESlateVisibility::Collapsed:ESlateVisibility::HitTestInvisible);
    if(FoodProgressBar)
    {
        // Card and tooltip share the same direction: full green while fresh and
        // shrinking as lifetime is consumed; keep a 2px visible minimum.
        const float Remaining=ColdSteelFoodUI::Remaining(Presentation.FoodProgress);
        FoodProgressBar->SetPercent(FMath::Max(Remaining,2.f/FMath::Max(1.f,WidthPixels-32.f)));
        FoodProgressBar->SetFillColorAndOpacity(ColdSteelFoodUI::Color(Presentation.FoodProgress));
    }
    if(ScopeText)ScopeText->SetVisibility(Presentation.ValueScope.IsEmpty()?ESlateVisibility::Collapsed:ESlateVisibility::HitTestInvisible);
    for(auto& View:RowViews)
    {
        const auto& Row=RowData(View,Presentation);
        if(Previous)
        {
            const auto& Old=RowData(View,*Previous);
            if(Old.Value==Row.Value && Old.CompactValue==Row.CompactValue)continue;
        }
        Set(View.Label.Get(),TooltipLabel(Row.Label));
        if(auto* Value=View.Value.Get())
        {
            const FString Formatted=View.Format==EValueFormat::Plain?FString():DetailDisplay(Row,View.Format);
            const FString& Display=View.Format!=EValueFormat::Plain?Formatted:View.bCompact&&!Row.CompactValue.IsEmpty()?Row.CompactValue:Row.Value;
            if(Value->GetText().ToString()!=Display)
            {
                Value->SetText(FText::FromString(Display));
                if(View.bMetric)
                {
                    const float Pixels=TooltipNumeric(Display)?24.f:16.f;
                    if(View.Pixels!=Pixels)
                    {
                        View.Pixels=Pixels;
                        Value->SetFont(ItemCardFont(Pixels,Scale));
                    }
                }
            }
            if(!Presentation.bEquipment && View.Tone!=Row.Tone)
            {
                View.Tone=Row.Tone;
                const FLinearColor Color=View.bSummaryTone
                    ?(Row.Tone>0?ColdSteelUI::ItemTooltipGold:ColdSteelUI::ItemTooltipText)
                    :(Row.Tone>0?ColdSteelUI::ItemTooltipPositive:Row.Tone<0?ColdSteelUI::ItemTooltipNegative:ColdSteelUI::ItemTooltipText);
                Value->SetColorAndOpacity(Color);
                if(View.bSummaryTone)if(auto* Label=View.Label.Get())Label->SetColorAndOpacity(Color);
            }
        }
    }
}
