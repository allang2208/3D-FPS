#include "ColdSteelDetailRules.h"
#include "ColdSteelItemTooltip.h"
#include "ColdSteelTextToolTip.h"
#include "ColdSteelUIStyle.h"
#include "ColdSteelFoodPresentation.h"
#include "ColdSteelDisclosureIndicator.h"
#include "SColdSteelDossierWidgets.h"
#include "SColdSteelEffectArrow.h"
#include "ColdSteelWeaponText.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/BorderSlot.h"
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
#include "ColdSteelScrollBar.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/UniformGridPanel.h"
#include "Components/UniformGridSlot.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/NativeWidgetHost.h"
#include "Components/WrapBox.h"
#include "Components/WrapBoxSlot.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"
#include "Widgets/SLeafWidget.h"

namespace
{
class SItemTooltipCloseIcon final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SItemTooltipCloseIcon){} SLATE_ARGUMENT(float,PixelScale) SLATE_END_ARGS()
    void Construct(const FArguments& Args){IconScale=Args._PixelScale; SetCanTick(false);}
    virtual FVector2D ComputeDesiredSize(float)const override{return FVector2D(24/IconScale,24/IconScale);}
    virtual int32 OnPaint(const FPaintArgs&,const FGeometry& Geometry,const FSlateRect&,FSlateWindowElementList& Out,int32 Layer,const FWidgetStyle& Style,bool)const override
    {
        const FVector2f Center=FVector2f(Geometry.GetLocalSize())*.5f;
        const float Half=4.5f/IconScale;
        const FLinearColor Color=ColdSteelUI::ItemTooltipSecondary*Style.GetColorAndOpacityTint();
        FSlateDrawElement::MakeLines(Out,Layer,Geometry.ToPaintGeometry(),TArray<FVector2f>{Center+FVector2f(-Half,-Half),Center+FVector2f(Half,Half)},ESlateDrawEffect::None,Color,true,1.6f/IconScale);
        FSlateDrawElement::MakeLines(Out,Layer,Geometry.ToPaintGeometry(),TArray<FVector2f>{Center+FVector2f(-Half,Half),Center+FVector2f(Half,-Half)},ESlateDrawEffect::None,Color,true,1.6f/IconScale);
        return Layer;
    }
private:
    float IconScale=1;
};
class SItemTooltipDashedRule final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SItemTooltipDashedRule){} SLATE_ARGUMENT(float,PixelScale) SLATE_END_ARGS()
    void Construct(const FArguments& Args){RuleScale=Args._PixelScale; SetCanTick(false);}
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
    if (Pixels >= 18.f) Weight = ETextWeight::Bold;
    else if (bHeading || Pixels >= 15.f) Weight = ETextWeight::SemiBold;
    return ColdSteelUI::TextFont(Pixels * .75f / Scale, Weight);
}
FString TooltipLabel(const FString& Label) { return Label; }
FString ConciseBarLabel(const FColdSteelTooltipRow& Row)
{
    FString Text = Row.Label;
    if (Text == TEXT("防御时伤害减免")) Text = TEXT("格挡减伤");
    else if (Text == TEXT("格挡体力消耗")) Text = TEXT("格挡耗体");
    else if (Text == TEXT("弹反判定时间")) Text = TEXT("弹反窗口");
    else if (Text == TEXT("防御时移动速度")) Text = TEXT("举盾移速");
    else if (Text == TEXT("装备魔法攻击")) Text = TEXT("装备魔攻");
    else if (Text == TEXT("专注施法速度")) Text = TEXT("专注施速");
    else if (Text == TEXT("专注法术耗蓝")) Text = TEXT("专注耗蓝");
    else if (Text == TEXT("专注移动速度")) Text = TEXT("专注移速");
    else if (Text == TEXT("打断扣蓝惩罚")) Text = TEXT("打断扣蓝");
    else if (Text == TEXT("武器总伤害")) Text = TEXT("武器伤害");
    else if (Text == TEXT("最大攻击距离")) Text = TEXT("攻击距离");
    else if (Text == TEXT("单次攻击体力")) Text = TEXT("攻击耗体");
    return Row.bBarLowerBetter ? (Text + TEXT(" ↓")) : Text;
}
const FLinearColor& TraitColor(const FString& Icon)
{
    if(Icon==TEXT("special")) return ColdSteelUI::ItemTraitSpecial;
    if(Icon==TEXT("magic")) return ColdSteelUI::ItemTraitMagic;
    if(Icon==TEXT("mechanic")) return ColdSteelUI::ItemTraitMechanic;
    if(Icon==TEXT("drawback")) return ColdSteelUI::ItemTraitDrawback;
    return ColdSteelUI::ItemTraitNeutral;
}
}

float UColdSteelItemTooltip::InnerWidth()const{return FMath::Max(1.f,(WidthPixels-36)/Scale);}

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
    IconSlot->SetPadding(FMargin(0,0,5/Scale,0));
    Value->SetWrapTextAt(FMath::Max(1.f,AvailableWidth-22/Scale));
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

UTextBlock* UColdSteelItemTooltip::MonoText(const FString& Value,float Pixels,const FLinearColor& Color,bool bBold)
{
    auto* Result=WidgetTree->ConstructWidget<UTextBlock>();Result->SetText(FText::FromString(Value));
    Result->SetFont(ColdSteelUI::NumberFont(Pixels*.75f/Scale,bBold));
    Result->SetColorAndOpacity(Color);Result->SetWrapTextAt(InnerWidth());
    Result->SetVisibility(ESlateVisibility::HitTestInvisible);return Result;
}

UWidget* UColdSteelItemTooltip::MakePill(const FString& Label,const FLinearColor& Bg,const FLinearColor& Outline,const FLinearColor& TextCol,float FontPx)
{
    auto* Pill=WidgetTree->ConstructWidget<UBorder>();
    Pill->SetBrush(ColdSteelUI::RoundedBrush(Bg,ColdSteelUI::ItemTooltipPillRadius/Scale,Outline,1.f/Scale));
    Pill->SetPadding(FMargin(8/Scale,3/Scale));
    Pill->SetHorizontalAlignment(HAlign_Center);
    Pill->SetVerticalAlignment(VAlign_Center);
    Pill->SetVisibility(ESlateVisibility::HitTestInvisible);
    auto* Txt=Text(Label,FontPx,TextCol,true);
    Txt->SetAutoWrapText(false);
    Txt->SetWrapTextAt(0.f);
    Pill->SetContent(Txt);
    if(auto* BSlot=Cast<UBorderSlot>(Txt->Slot))
    {
        BSlot->SetHorizontalAlignment(HAlign_Center);
        BSlot->SetVerticalAlignment(VAlign_Center);
    }
    return Pill;
}

UWidget* UColdSteelItemTooltip::MakeSectionBadge(int32 Number,const FString& Title,const FString& RightNote)
{
    auto* Row=WidgetTree->ConstructWidget<UHorizontalBox>();
    if(Number>0)
    {
        auto* NumBox=WidgetTree->ConstructWidget<UBorder>();
        NumBox->SetBrush(ColdSteelUI::RoundedBrush(
            ColdSteelUI::HUDGold.CopyWithNewOpacity(0.18f), 4.f/Scale,
            ColdSteelUI::HUDGold.CopyWithNewOpacity(0.52f), 1.f/Scale));
        NumBox->SetPadding(FMargin(5/Scale,1/Scale));
        auto* NumTxt=MonoText(FString::FromInt(Number),11,ColdSteelUI::HUDGoldLight,true);
        NumTxt->SetWrapTextAt(0.f);
        NumBox->SetContent(NumTxt);
        auto* NumSlot=Row->AddChildToHorizontalBox(NumBox);
        NumSlot->SetVerticalAlignment(VAlign_Center);
        NumSlot->SetPadding(FMargin(0,0,6/Scale,0));
    }
    auto* T=Text(Title,13,ColdSteelUI::ItemTooltipGold,true);
    T->SetWrapTextAt(0.f);
    auto* TSlot=Row->AddChildToHorizontalBox(T);
    TSlot->SetVerticalAlignment(VAlign_Center);
    TSlot->SetSize(TooltipFill());
    if(!RightNote.IsEmpty())
    {
        auto* Note=Text(RightNote,11,ColdSteelUI::ItemTooltipMuted);
        Note->SetWrapTextAt(0.f);
        Note->SetJustification(ETextJustify::Right);
        auto* NSlot=Row->AddChildToHorizontalBox(Note);
        NSlot->SetVerticalAlignment(VAlign_Center);
        NSlot->SetPadding(FMargin(8/Scale,0,0,0));
    }
    return Row;
}

UWidget* UColdSteelItemTooltip::AddStatBarRow(UVerticalBox* Parent,const FColdSteelTooltipRow& Row,int32 CardIdx,int32 RowIdx,float AvailWidth,bool bNarrow)
{
    auto* Line=WidgetTree->ConstructWidget<UHorizontalBox>();
    Parent->AddChildToVerticalBox(Line)->SetPadding(FMargin(0,3.5f/Scale));

    const float LabelPx = bNarrow ? 84.f : 92.f;
    const float ValPx = bNarrow ? 62.f : 68.f;
    const float DeltaPx = bNarrow ? 50.f : 56.f;

    const FString RowLabel = ConciseBarLabel(Row);
    auto* LabelBox=WidgetTree->ConstructWidget<USizeBox>();LabelBox->SetWidthOverride(LabelPx/Scale);
    auto* LabelTxt=Text(RowLabel,12.f,ColdSteelUI::ItemTooltipSecondary);
    LabelTxt->SetAutoWrapText(false);
    LabelTxt->SetWrapTextAt(0.f);
    LabelTxt->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
    LabelBox->SetContent(LabelTxt);
    auto* LSlot=Line->AddChildToHorizontalBox(LabelBox);
    LSlot->SetVerticalAlignment(VAlign_Center);
    LSlot->SetPadding(FMargin(0,0,8/Scale,0));

    // Dual-segment Slate bar with reference tick
    auto* BarHost=WidgetTree->ConstructWidget<UNativeWidgetHost>();
    BarHost->SetVisibility(ESlateVisibility::HitTestInvisible);
    TSharedRef<SColdSteelStatBar> BarWidget = SNew(SColdSteelStatBar)
        .Base01(Row.BarBase01)
        .Current01(Row.BarCurrent01)
        .Tick01(Row.BarTick01)
        .BarStyle(Row.BarStyle)
        .DeltaTone(Row.BarDeltaTone)
        .PixelScale(Scale);
    BarHost->SetContent(BarWidget);
    auto* BSlot=Line->AddChildToHorizontalBox(BarHost);
    BSlot->SetSize(TooltipFill());
    BSlot->SetVerticalAlignment(VAlign_Center);
    BSlot->SetPadding(FMargin(0,0,10/Scale,0));

    // Value column
    const FLinearColor ValCol =
        Row.BarStyle == 1 && (Row.FieldId == ColdSteelDetail::Fields::EquipmentMagicAttack.Id || Row.FieldId == ColdSteelDetail::Fields::ThrowDamage.Id || Row.FieldId == ColdSteelDetail::Fields::ThrowBurstDamage.Id || Row.FieldId == ColdSteelDetail::Fields::ThrowBurnDps.Id) ? ColdSteelUI::ItemTooltipMagic :
        Row.Tone > 0 && Row.FieldId.ToString().StartsWith(TEXT("staff_fx:")) ? ColdSteelUI::ItemTooltipPositive :
        Row.Tone < 0 ? ColdSteelUI::ItemTooltipNegative :
        ColdSteelUI::ItemTooltipText;
    auto* ValBox=WidgetTree->ConstructWidget<USizeBox>();ValBox->SetWidthOverride(ValPx/Scale);
    auto* ValTxt=MonoText(Row.Value,12.5f,ValCol,true);
    ValTxt->SetAutoWrapText(false);
    ValTxt->SetJustification(ETextJustify::Right);
    ValTxt->SetWrapTextAt(0.f);
    ValBox->SetContent(ValTxt);
    auto* VSlot=Line->AddChildToHorizontalBox(ValBox);
    VSlot->SetVerticalAlignment(VAlign_Center);

    // Delta column
    UTextBlock* DeltaTxt=nullptr;
    if(!Row.BarDeltaText.IsEmpty() || !Presentation.BenchmarkRefLabel.IsEmpty())
    {
        const FLinearColor DeltaCol =
            Row.BarDeltaTone > 0 ? ColdSteelUI::ItemTooltipPositive :
            Row.BarDeltaTone < 0 ? ColdSteelUI::ItemTooltipNegative :
            ColdSteelUI::ItemTooltipMuted;
        auto* DeltaBox=WidgetTree->ConstructWidget<USizeBox>();DeltaBox->SetWidthOverride(DeltaPx/Scale);
        DeltaTxt=MonoText(Row.BarDeltaText,11.5f,DeltaCol,Row.BarDeltaTone!=0);
        DeltaTxt->SetAutoWrapText(false);
        DeltaTxt->SetJustification(ETextJustify::Right);
        DeltaTxt->SetWrapTextAt(0.f);
        DeltaBox->SetContent(DeltaTxt);
        auto* DSlot=Line->AddChildToHorizontalBox(DeltaBox);
        DSlot->SetVerticalAlignment(VAlign_Center);
        DSlot->SetPadding(FMargin(6/Scale,0,0,0));
    }

    FRowView View;
    View.Card=CardIdx;View.Row=RowIdx;View.Tone=Row.Tone;
    View.Label=LabelTxt;View.Value=ValTxt;View.DeltaText=DeltaTxt;
    View.StatBar=BarWidget;
    View.Pixels=12.5f;View.bMetric=false;
    RowViews.Add(View);
    return Line;
}

void UColdSteelItemTooltip::AddHighlightStrip(UVerticalBox* Parent,const FColdSteelTooltipHighlight& Highlight,float AvailWidth)
{
    FLinearColor Accent = ColdSteelUI::CornerEnchanted;
    FLinearColor Bg = FLinearColor::FromSRGBColor(FColor(71, 156, 255, 24));
    FLinearColor BodyCol = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("CDE2FFFF")));
    if(Highlight.Style==1)
    {
        Accent=ColdSteelUI::CornerCrafted;
        Bg=FLinearColor::FromSRGBColor(FColor(56, 224, 160, 22));
        BodyCol=FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("C6F5E3FF")));
    }
    else if(Highlight.Style==2)
    {
        Accent=ColdSteelUI::ItemTooltipGold;
        Bg=FLinearColor::FromSRGBColor(FColor(199, 170, 112, 24));
        BodyCol=FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("ECE0C6FF")));
    }
    else if(Highlight.Style==3)
    {
        Accent=ColdSteelUI::ItemTooltipNegative;
        Bg=FLinearColor::FromSRGBColor(FColor(240, 86, 98, 26));
        BodyCol=FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("FFD0D5FF")));
    }

    auto* Card=WidgetTree->ConstructWidget<UBorder>();
    Card->SetBrush(ColdSteelUI::RoundedBrush(Bg, ColdSteelUI::ItemTooltipStripRadius/Scale, Accent.CopyWithNewOpacity(0.45f), 1.f/Scale));
    Card->SetPadding(FMargin(11/Scale,8/Scale,11/Scale,9/Scale));
    Parent->AddChildToVerticalBox(Card)->SetPadding(FMargin(0,7/Scale,0,4/Scale));

    auto* Stack=WidgetTree->ConstructWidget<UVerticalBox>();
    Card->SetContent(Stack);
    const float InnerWrap = FMath::Max(1.f, AvailWidth - 26/Scale);
    auto* Head=WidgetTree->ConstructWidget<UHorizontalBox>();
    Stack->AddChildToVerticalBox(Head);
    auto* T=Text(Highlight.Title,11.5f,Accent,true);
    T->SetAutoWrapText(false);
    T->SetWrapTextAt(0.f);
    T->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
    Head->AddChildToHorizontalBox(T)->SetSize(TooltipFill());
    if(!Highlight.Badge.IsEmpty())
    {
        auto* B=Text(Highlight.Badge,10.5f,Accent.CopyWithNewOpacity(0.90f),true);
        B->SetAutoWrapText(false);
        B->SetWrapTextAt(0.f);B->SetJustification(ETextJustify::Right);
        auto* BSlot=Head->AddChildToHorizontalBox(B);
        BSlot->SetVerticalAlignment(VAlign_Center);
        BSlot->SetPadding(FMargin(8/Scale,0,0,0));
    }
    if(!Highlight.Body.IsEmpty())
    {
        auto* BodyTxt=Text(Highlight.Body,11.5f,BodyCol);
        BodyTxt->SetAutoWrapText(true);
        BodyTxt->SetWrapTextAt(InnerWrap);
        BodyTxt->SetLineHeightPercentage(1.28f);
        Stack->AddChildToVerticalBox(BodyTxt)->SetPadding(FMargin(0,4/Scale,0,0));
    }
    if(!Highlight.SecondaryBody.IsEmpty())
    {
        auto* CostTxt=Text(Highlight.SecondaryBody,11.5f,FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("FF949EFF"))));
        CostTxt->SetAutoWrapText(true);
        CostTxt->SetWrapTextAt(InnerWrap);
        CostTxt->SetLineHeightPercentage(1.26f);
        Stack->AddChildToVerticalBox(CostTxt)->SetPadding(FMargin(0,3/Scale,0,0));
    }
}

void UColdSteelItemTooltip::AddModificationSummaryCard(UVerticalBox* Parent,float AvailWidth)
{
    if(Presentation.ModTotalSlots<=0)return;
    const bool bHasMods=!Presentation.InstalledMods.IsEmpty();

    const FLinearColor CardBg = bHasMods
        ? FLinearColor::FromSRGBColor(FColor(19, 28, 40, 226))
        : FLinearColor::FromSRGBColor(FColor(17, 24, 36, 178));
    const FLinearColor CardBorder = bHasMods
        ? ColdSteelUI::CornerCrafted.CopyWithNewOpacity(0.38f)
        : ColdSteelUI::CornerCrafted.CopyWithNewOpacity(0.24f);

    auto* Card=WidgetTree->ConstructWidget<UBorder>();
    Card->SetBrush(ColdSteelUI::RoundedBrush(CardBg, 7.f/Scale, CardBorder, 1.f/Scale));
    Card->SetPadding(bHasMods ? FMargin(11/Scale, 9/Scale, 11/Scale, 9/Scale) : FMargin(11/Scale, 7/Scale, 11/Scale, 7/Scale));
    Parent->AddChildToVerticalBox(Card)->SetPadding(FMargin(0, 8/Scale, 0, 0));

    auto* Stack=WidgetTree->ConstructWidget<UVerticalBox>();
    Card->SetContent(Stack);

    // Header row: left "已装改造" (+ Staff specialty if any), right rarity-colored slot pips + "X/Y"
    auto* Head=WidgetTree->ConstructWidget<UHorizontalBox>();
    Stack->AddChildToVerticalBox(Head);

    FString Heading = TEXT("已装改造");
    if(bHasMods && Presentation.DetailKind==ColdSteelDetail::EKind::Staff && !Presentation.StaffSpecialtyLabel.IsEmpty())
    {
        Heading = TEXT("已装改造 · ") + Presentation.StaffSpecialtyLabel;
    }
    auto* Title=Text(Heading, 11.5f, bHasMods ? ColdSteelUI::CornerCrafted : ColdSteelUI::ItemTooltipSecondary, true);
    Title->SetAutoWrapText(false);
    Title->SetWrapTextAt(0.f);
    Title->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
    auto* TitleSlot=Head->AddChildToHorizontalBox(Title);
    TitleSlot->SetSize(TooltipFill());
    TitleSlot->SetVerticalAlignment(VAlign_Center);

    TArray<uint8> FilledTiers;
    FilledTiers.Reserve(Presentation.InstalledMods.Num());
    for(const auto& M : Presentation.InstalledMods)FilledTiers.Add(M.Tier);

    auto* PipsHost=WidgetTree->ConstructWidget<UNativeWidgetHost>();
    PipsHost->SetVisibility(ESlateVisibility::HitTestInvisible);
    PipsHost->SetContent(SNew(SColdSteelModSlotPips)
        .FilledTiers(MoveTemp(FilledTiers))
        .TotalSlots(Presentation.ModTotalSlots)
        .PixelScale(Scale));
    auto* PipsSlot=Head->AddChildToHorizontalBox(PipsHost);
    PipsSlot->SetVerticalAlignment(VAlign_Center);
    PipsSlot->SetPadding(FMargin(8/Scale, 0, 8/Scale, 0));

    const FLinearColor CountCol = !bHasMods
        ? ColdSteelUI::ItemTooltipMuted
        : (Presentation.ModInstalledCount >= Presentation.ModTotalSlots
            ? ColdSteelUI::ItemTooltipPositive
            : ColdSteelUI::ItemTooltipText);
    auto* CountTxt=MonoText(FString::Printf(TEXT("%d/%d"), Presentation.ModInstalledCount, Presentation.ModTotalSlots), 12.f, CountCol, true);
    CountTxt->SetAutoWrapText(false);
    CountTxt->SetWrapTextAt(0.f);
    CountTxt->SetJustification(ETextJustify::Right);
    auto* CountSlot=Head->AddChildToHorizontalBox(CountTxt);
    CountSlot->SetVerticalAlignment(VAlign_Center);

    // Unmodified weapon (0/N): stop here as a sleek single-line bar
    if(!bHasMods)return;

    // Subtle internal separator + Option B 2-column structured slot cards
    AddRule(Stack, 6, 7, false, true);

    const float CellGap = 6.f / Scale;
    const float CellW = FMath::Max(1.f, (AvailWidth - 22.f / Scale - CellGap) * 0.5f);
    const int32 ModCount = Presentation.InstalledMods.Num();
    for(int32 RowStart = 0; RowStart < ModCount; RowStart += 2)
    {
        auto* Pair=WidgetTree->ConstructWidget<UHorizontalBox>();
        Stack->AddChildToVerticalBox(Pair)->SetPadding(FMargin(0, RowStart > 0 ? 6/Scale : 0, 0, 0));

        for(int32 Col = 0; Col < 2; ++Col)
        {
            const int32 Idx = RowStart + Col;
            const FMargin ColPad(Col == 0 ? 0.f : CellGap * 0.5f, 0.f, Col == 0 ? CellGap * 0.5f : 0.f, 0.f);
            auto* CellBox=WidgetTree->ConstructWidget<USizeBox>();
            CellBox->SetWidthOverride(CellW);
            CellBox->SetVisibility(ESlateVisibility::HitTestInvisible);
            if(Idx >= ModCount)
            {
                auto* ESlot=Pair->AddChildToHorizontalBox(CellBox);
                ESlot->SetPadding(ColPad);
                continue;
            }

            const auto& Item = Presentation.InstalledMods[Idx];
            const bool bLeg = Item.Tier >= 2;
            const bool bSpec = Item.Tier == 1;

            const FLinearColor FillCol =
                bLeg  ? FLinearColor::FromSRGBColor(FColor(224, 52, 70, 46)) :
                bSpec ? FLinearColor::FromSRGBColor(FColor(218, 174, 72, 40)) :
                        FLinearColor::FromSRGBColor(FColor(142, 170, 208, 28));
            const FLinearColor OutlineCol =
                bLeg  ? FLinearColor::FromSRGBColor(FColor(245, 84, 100, 178)) :
                bSpec ? FLinearColor::FromSRGBColor(FColor(238, 196, 94, 162)) :
                        FLinearColor::FromSRGBColor(FColor(148, 176, 212, 92));
            const FLinearColor AccentCol =
                bLeg  ? FLinearColor::FromSRGBColor(FColor(255, 72, 86, 255)) :
                bSpec ? FLinearColor::FromSRGBColor(FColor(255, 198, 72, 255)) :
                        FLinearColor::FromSRGBColor(FColor(162, 184, 214, 255));
            const FLinearColor SlotCol =
                bLeg  ? FLinearColor::FromSRGBColor(FColor(232, 158, 168, 255)) :
                bSpec ? FLinearColor::FromSRGBColor(FColor(204, 180, 126, 255)) :
                        FLinearColor::FromSRGBColor(FColor(138, 158, 186, 255));
            const FLinearColor NameCol =
                bLeg  ? FLinearColor::FromSRGBColor(FColor(255, 196, 206, 255)) :
                bSpec ? FLinearColor::FromSRGBColor(FColor(255, 228, 156, 255)) :
                        FLinearColor::FromSRGBColor(FColor(224, 235, 248, 255));

            auto* Cell=WidgetTree->ConstructWidget<UBorder>();
            Cell->SetBrush(ColdSteelUI::RoundedBrush(FillCol, 5.f/Scale, OutlineCol, 1.f/Scale));
            Cell->SetPadding(FMargin(4/Scale, 4/Scale, 7/Scale, 5/Scale));
            Cell->SetVisibility(ESlateVisibility::HitTestInvisible);

            auto* CellRow=WidgetTree->ConstructWidget<UHorizontalBox>();
            Cell->SetContent(CellRow);

            // Left 3px rarity accent bar
            auto* BarSz=WidgetTree->ConstructWidget<USizeBox>();
            BarSz->SetWidthOverride(3.f/Scale);
            auto* BarFill=WidgetTree->ConstructWidget<UBorder>();
            BarFill->SetBrush(ColdSteelUI::RoundedBrush(AccentCol, 1.5f/Scale, FLinearColor::Transparent, 0.f));
            BarFill->SetPadding(FMargin(0));
            BarSz->SetContent(BarFill);
            auto* BarSlot=CellRow->AddChildToHorizontalBox(BarSz);
            BarSlot->SetVerticalAlignment(VAlign_Fill);
            BarSlot->SetPadding(FMargin(0, 1/Scale, 6/Scale, 1/Scale));

            // Content column: top micro-row (slot label + rarity badge), bottom part name
            auto* InfoCol=WidgetTree->ConstructWidget<UVerticalBox>();
            auto* InfoSlot=CellRow->AddChildToHorizontalBox(InfoCol);
            InfoSlot->SetSize(TooltipFill());
            InfoSlot->SetVerticalAlignment(VAlign_Center);

            auto* TopLine=WidgetTree->ConstructWidget<UHorizontalBox>();
            InfoCol->AddChildToVerticalBox(TopLine);

            auto* SlotTxt=Text(Item.SlotLabel, 10.f, SlotCol, false);
            SlotTxt->SetAutoWrapText(false);
            SlotTxt->SetWrapTextAt(0.f);
            SlotTxt->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
            auto* STSlot=TopLine->AddChildToHorizontalBox(SlotTxt);
            STSlot->SetSize(TooltipFill());
            STSlot->SetVerticalAlignment(VAlign_Center);

            const FString TierStr = bLeg ? TEXT("传说") : bSpec ? TEXT("特殊") : TEXT("通用");
            if(bLeg || bSpec)
            {
                const FLinearColor BadgeBg = bLeg
                    ? FLinearColor::FromSRGBColor(FColor(245, 76, 92, 62))
                    : FLinearColor::FromSRGBColor(FColor(238, 192, 82, 54));
                auto* BadgeBox=WidgetTree->ConstructWidget<UBorder>();
                BadgeBox->SetBrush(ColdSteelUI::RoundedBrush(BadgeBg, 3.f/Scale, FLinearColor::Transparent, 0.f));
                BadgeBox->SetPadding(FMargin(4/Scale, 0.5f/Scale));
                BadgeBox->SetHorizontalAlignment(HAlign_Center);
                BadgeBox->SetVerticalAlignment(VAlign_Center);
                auto* BadgeTxt=Text(TierStr, 9.5f, NameCol, true);
                BadgeTxt->SetAutoWrapText(false);
                BadgeTxt->SetWrapTextAt(0.f);
                BadgeBox->SetContent(BadgeTxt);
                auto* BSlot=TopLine->AddChildToHorizontalBox(BadgeBox);
                BSlot->SetVerticalAlignment(VAlign_Center);
                BSlot->SetPadding(FMargin(4/Scale, 0, 0, 0));
            }
            else
            {
                auto* CommonTxt=Text(TierStr, 9.5f, FLinearColor::FromSRGBColor(FColor(138, 158, 186, 178)), true);
                CommonTxt->SetAutoWrapText(false);
                CommonTxt->SetWrapTextAt(0.f);
                CommonTxt->SetJustification(ETextJustify::Right);
                auto* CSlot=TopLine->AddChildToHorizontalBox(CommonTxt);
                CSlot->SetVerticalAlignment(VAlign_Center);
                CSlot->SetPadding(FMargin(4/Scale, 0, 0, 0));
            }

            auto* NameTxt=Text(Item.PartName, 11.5f, NameCol, true);
            NameTxt->SetAutoWrapText(false);
            NameTxt->SetWrapTextAt(0.f);
            NameTxt->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
            InfoCol->AddChildToVerticalBox(NameTxt)->SetPadding(FMargin(0, 2/Scale, 0, 0));

            CellBox->SetContent(Cell);
            auto* CSlot=Pair->AddChildToHorizontalBox(CellBox);
            CSlot->SetHorizontalAlignment(HAlign_Fill);
            CSlot->SetVerticalAlignment(VAlign_Fill);
            CSlot->SetPadding(ColPad);
        }
    }
}

void UColdSteelItemTooltip::AddShieldPreviewCard(UVerticalBox* Parent,float AvailWidth)
{
    if(Presentation.SummaryPreview.IsEmpty())return;
    auto* Card=WidgetTree->ConstructWidget<UBorder>();
    Card->SetBrush(ColdSteelUI::RoundedBrush(
        FLinearColor::FromSRGBColor(FColor(56, 224, 160, 20)),
        ColdSteelUI::ItemTooltipCardRadius/Scale,
        ColdSteelUI::CornerCrafted.CopyWithNewOpacity(0.42f), 1.f/Scale));
    Card->SetPadding(FMargin(10/Scale,7/Scale));
    Parent->AddChildToVerticalBox(Card)->SetPadding(FMargin(0,7/Scale,0,0));

    auto* Stack=WidgetTree->ConstructWidget<UVerticalBox>();
    Card->SetContent(Stack);
    const float Inner = FMath::Max(1.f, AvailWidth - 22/Scale);
    for(int32 Index=0;Index<Presentation.SummaryPreview.Num();++Index)
    {
        const auto& Row=Presentation.SummaryPreview[Index];
        if(Row.bSection)
        {
            auto* Head=WidgetTree->ConstructWidget<UHorizontalBox>();
            Stack->AddChildToVerticalBox(Head)->SetPadding(FMargin(0,0,0,4/Scale));
            auto* H=Text(Row.Label,11.5f,ColdSteelUI::CornerCrafted,true);
            H->SetWrapTextAt(Inner*.65f);
            Head->AddChildToHorizontalBox(H)->SetSize(TooltipFill());
            auto* Cap=Text(TEXT("代价绝不截断"),10.5f,ColdSteelUI::ItemTooltipMuted);
            Cap->SetWrapTextAt(0.f);Cap->SetJustification(ETextJustify::Right);
            Head->AddChildToHorizontalBox(Cap);
            continue;
        }
        auto* Line=WidgetTree->ConstructWidget<UHorizontalBox>();
        Stack->AddChildToVerticalBox(Line)->SetPadding(FMargin(0,2/Scale));
        auto* Lbl=Text(Row.Label,12,ColdSteelUI::ItemTooltipSecondary);
        Lbl->SetWrapTextAt(Inner*.44f);
        Line->AddChildToHorizontalBox(Lbl)->SetSize(TooltipFill(.44f));
        const FLinearColor ValCol =
            Row.Tone > 0 ? ColdSteelUI::ItemTooltipPositive :
            Row.Tone < 0 ? ColdSteelUI::ItemTooltipNegative :
            ColdSteelUI::ItemTooltipMuted;
        auto* Val=Text(Row.Value,12,ValCol,Row.Tone!=0);
        Val->SetWrapTextAt(Inner*.56f);Val->SetJustification(ETextJustify::Right);
        auto* VSlot=Line->AddChildToHorizontalBox(Val);
        VSlot->SetSize(TooltipFill(.56f));VSlot->SetHorizontalAlignment(HAlign_Right);
        RowViews.Add({-4,Index,Row.Tone,Lbl,Val,nullptr,nullptr,12.f,false,false});
    }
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
        auto* Rule=WidgetTree->ConstructWidget<UBorder>();Rule->SetPadding(FMargin(0));
        Rule->SetBrush(ColdSteelUI::RoundedBrush(Dark?ColdSteelUI::ItemTooltipRule:ColdSteelUI::ItemTooltipGoldRule,0,FLinearColor::Transparent,0));
        Height->SetContent(Rule);
    }
    Column->AddChildToVerticalBox(Height)->SetPadding(FMargin(0,Top/Scale,0,Bottom/Scale));
}

UWidget* UColdSteelItemTooltip::AddRow(UVerticalBox* Column,const FColdSteelTooltipRow& Row,int32 CardIndex,int32 RowIndex,bool Compact,float CustomWidth)
{
    const float Avail = CustomWidth > 0.f ? CustomWidth : InnerWidth();
    if(Row.bSection)
    {
        auto* Heading=Text(Row.Label,13,Row.Tone<0?ColdSteelUI::ItemTooltipNegative:ColdSteelUI::ItemTooltipGold,true);
        Heading->SetWrapTextAt(Avail);
        Column->AddChildToVerticalBox(Heading)->SetPadding(FMargin(0,8/Scale,0,3/Scale));
        if(Row.bDashedAfter)AddRule(Column,6,4,true);
        return Heading;
    }
    if(Row.bStacked)
    {
        auto* Group=WidgetTree->ConstructWidget<UVerticalBox>();Column->AddChildToVerticalBox(Group)->SetPadding(FMargin(0,4/Scale,0,3/Scale));
        auto* Label=Text(Row.Label,11.5f,ColdSteelUI::ItemTooltipSecondary);Label->SetWrapTextAt(Avail);Group->AddChildToVerticalBox(Label);
        auto* Value=Text(Row.Value,13,ColdSteelUI::ItemTooltipText);Value->SetWrapTextAt(Avail);Value->SetLineHeightPercentage(1.18f);Value->SetJustification(ETextJustify::Left);
        Group->AddChildToVerticalBox(Value)->SetPadding(FMargin(0,2/Scale,0,0));
        RowViews.Add({CardIndex,RowIndex,Row.Tone,Label,Value,nullptr,nullptr,13.f});
        if(Row.bDashedAfter)AddRule(Column,6,4,true);
        return Group;
    }
    auto* Line=WidgetTree->ConstructWidget<UHorizontalBox>();
    Column->AddChildToVerticalBox(Line)->SetPadding(FMargin(0,3/Scale));
    const bool Paired=!Row.Label.IsEmpty()||Row.bContinuation;
    UTextBlock* Label=nullptr;
    if(Paired)
    {
        Label=Text(TooltipLabel(Row.Label),12.5f,ColdSteelUI::ItemTooltipSecondary);Label->SetWrapTextAt(FMath::Max(1.f,Avail*.42f-8/Scale));
        auto* LabelSlot=Line->AddChildToHorizontalBox(Label);LabelSlot->SetSize(TooltipFill(.42f));LabelSlot->SetPadding(FMargin(0,0,8/Scale,0));
    }
    const FString& Display=Compact&&!Row.CompactValue.IsEmpty()?Row.CompactValue:Row.Value;
    const FLinearColor ValCol =
        Row.Tone > 0 ? ColdSteelUI::ItemTooltipPositive :
        Row.Tone < 0 ? ColdSteelUI::ItemTooltipNegative :
        ColdSteelUI::ItemTooltipText;
    auto* Value=Text(Display,12.5f,ValCol,Row.Tone!=0||TooltipNumeric(Display));
    Value->SetWrapTextAt(Avail*(Paired?.58f:1.f));Value->SetJustification(Paired?ETextJustify::Right:ETextJustify::Left);
    auto* ValueSlot=Line->AddChildToHorizontalBox(Value);
    ValueSlot->SetSize(TooltipFill(Paired?.58f:1.f));
    ValueSlot->SetHorizontalAlignment(Paired?HAlign_Right:HAlign_Left);
    RowViews.Add({CardIndex,RowIndex,Row.Tone,Label,Value,nullptr,nullptr,12.5f,Compact,false});
    if(Row.bDashedAfter)AddRule(Column,6,4,true);
    return Line;
}

void UColdSteelItemTooltip::AddCoreGrid(UVerticalBox* Body,float CustomWidth,bool bShowHeader)
{
    const float Avail = CustomWidth > 0.f ? CustomWidth : InnerWidth();
    const bool bHasBars = Presentation.Summary.ContainsByPredicate([](const auto& R){return R.bHasBar;});
    if(bHasBars)
    {
        if(bShowHeader)
        {
            const FString CoreTitle = Presentation.DetailKind == ColdSteelDetail::EKind::Bow ? TEXT("核心指标（满弓单箭）") : TEXT("核心指标");
            FString ScaleRight;
            if(!Presentation.BenchmarkLabel.IsEmpty())
            {
                ScaleRight = TEXT("标尺：") + Presentation.BenchmarkLabel;
                if(!Presentation.BenchmarkRefLabel.IsEmpty())ScaleRight += TEXT(" · 基准线：") + Presentation.BenchmarkRefLabel;
            }
            Body->AddChildToVerticalBox(MakeSectionBadge(0, CoreTitle, ScaleRight))->SetPadding(FMargin(0,0,0,6/Scale));
        }
        auto* BarTray=WidgetTree->ConstructWidget<UBorder>();
        BarTray->SetBrush(ColdSteelUI::RoundedBrush(
            FLinearColor::FromSRGBColor(FColor(17, 24, 36, 178)),
            ColdSteelUI::ItemTooltipCardRadius/Scale,
            ColdSteelUI::ItemTooltipRule, 1.f/Scale));
        BarTray->SetPadding(FMargin(11/Scale,7/Scale));
        Body->AddChildToVerticalBox(BarTray);
        auto* BarStack=WidgetTree->ConstructWidget<UVerticalBox>();
        BarTray->SetContent(BarStack);
        const float TrayInner = FMath::Max(1.f, Avail - 22/Scale);
        const bool bNarrow = TrayInner * Scale < 380.f;
        for(int32 Index=0;Index<Presentation.Summary.Num();++Index)
        {
            const auto& Row=Presentation.Summary[Index];
            if(Row.bSection)continue;
            if(Row.bHasBar)AddStatBarRow(BarStack,Row,-1,Index,TrayInner,bNarrow);
            else AddRow(BarStack,Row,-1,Index,false,TrayInner);
        }
        AddSetBlock(Body,Avail);
        return;
    }

    const bool bGrouped=Presentation.Summary.ContainsByPredicate([](const auto& R){return R.bSection&&(R.Label==TEXT("增益")||R.Label==TEXT("减益"));});
    if(!bGrouped && bShowHeader)
        Body->AddChildToVerticalBox(MakeSectionBadge(0,TEXT("核心属性")))->SetPadding(FMargin(0,0,0,6/Scale));
    if(bGrouped)
    {
        for(int32 Index=0;Index<Presentation.Summary.Num();++Index)
        {
            const auto& Row=Presentation.Summary[Index];
            const FLinearColor Tone=Row.Tone>0?ColdSteelUI::ItemTooltipPositive:Row.Tone<0?ColdSteelUI::ItemTooltipNegative:ColdSteelUI::ItemTooltipText;
            if(Row.bSection)
            {
                if(Index>0)AddRule(Body,6,5,false,true);
                auto* Heading=Text(Row.Label,12.5f,Row.Tone>0?ColdSteelUI::ItemTooltipGold:ColdSteelUI::ItemTooltipNegative,true);
                Body->AddChildToVerticalBox(Heading)->SetPadding(FMargin(0,0,0,3/Scale));
                continue;
            }
            auto* Line=WidgetTree->ConstructWidget<UHorizontalBox>();
            Body->AddChildToVerticalBox(Line)->SetPadding(FMargin(0,3/Scale));
            auto* Label=Text(TooltipLabel(Row.Label),13,ColdSteelUI::ItemTooltipSecondary);Label->SetWrapTextAt(FMath::Max(1.f,Avail*.48f));
            Line->AddChildToHorizontalBox(Label)->SetSize(TooltipFill(.48f));
            auto* Value=MonoText(Row.Value,13.5f,Tone,true);Value->SetWrapTextAt(FMath::Max(1.f,Avail*.52f));Value->SetJustification(ETextJustify::Right);
            auto* ValueSlot=Line->AddChildToHorizontalBox(Value);
            ValueSlot->SetSize(TooltipFill(.52f));ValueSlot->SetHorizontalAlignment(HAlign_Right);
            RowViews.Add({-1,Index,Row.Tone,Label,Value,nullptr,nullptr,13.5f,false,false,true});
        }
        AddSetBlock(Body,Avail);
        return;
    }

    const int32 Columns=Avail*Scale>=320.f?2:1;
    const float CellGap=Columns>1?8.f/Scale:0.f;
    const float CellWidth=Avail/Columns-CellGap;
    auto* Grid=WidgetTree->ConstructWidget<UUniformGridPanel>();Body->AddChildToVerticalBox(Grid);
    for(int32 Index=0;Index<Presentation.Summary.Num();++Index)
    {
        const auto& Row=Presentation.Summary[Index];
        const int32 X=Index%Columns,Y=Index/Columns;
        auto* Box=WidgetTree->ConstructWidget<UBorder>();
        Box->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::ItemTooltipSubCard,ColdSteelUI::ItemTooltipStripRadius/Scale,ColdSteelUI::ItemTooltipRule,1.f/Scale));
        Box->SetPadding(FMargin(10/Scale,6/Scale));
        auto* Cell=WidgetTree->ConstructWidget<UVerticalBox>();Box->SetContent(Cell);
        auto* Label=Text(TooltipLabel(Row.Label),11.5f,ColdSteelUI::ItemTooltipSecondary);Label->SetWrapTextAt(CellWidth-20/Scale);
        Cell->AddChildToVerticalBox(Label);
        const float Pixels=TooltipNumeric(Row.Value)?18.f:14.f;
        const FLinearColor ValCol=Row.Tone>0?ColdSteelUI::ItemTooltipPositive:Row.Tone<0?ColdSteelUI::ItemTooltipNegative:ColdSteelUI::ItemTooltipText;
        auto* Value=TooltipNumeric(Row.Value)?MonoText(Row.Value,Pixels,ValCol,true):Text(Row.Value,Pixels,ValCol,true);
        Value->SetWrapTextAt(CellWidth-20/Scale);
        Cell->AddChildToVerticalBox(Value)->SetPadding(FMargin(0,2/Scale,0,0));
        auto* Spaced=WidgetTree->ConstructWidget<UBorder>();
        Spaced->SetPadding(FMargin(0,3/Scale,X<Columns-1?CellGap:0,3/Scale));
        Spaced->SetBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent,0,FLinearColor::Transparent,0));
        Spaced->SetContent(Box);
        auto* GridSlot=Grid->AddChildToUniformGrid(Spaced,Y,X);
        GridSlot->SetHorizontalAlignment(HAlign_Fill);GridSlot->SetVerticalAlignment(VAlign_Fill);
        RowViews.Add({-1,Index,Row.Tone,Label,Value,nullptr,nullptr,Pixels,false,true});
    }
    AddSetBlock(Body,Avail);
}

void UColdSteelItemTooltip::AddSetBlock(UVerticalBox* Body,float CustomWidth)
{
    if(!Presentation.bHasSet||Presentation.Set.Name.IsEmpty())return;
    const float Avail = CustomWidth > 0.f ? CustomWidth : InnerWidth();
    const auto& Set=Presentation.Set;
    auto* Card=WidgetTree->ConstructWidget<UBorder>();
    Card->SetBrush(ColdSteelUI::RoundedBrush(
        FLinearColor::FromSRGBColor(FColor(199, 170, 112, Set.bComplete ? 28 : 14)),
        ColdSteelUI::ItemTooltipCardRadius/Scale,
        ColdSteelUI::HUDGold.CopyWithNewOpacity(Set.bComplete ? 0.55f : 0.28f), 1.f/Scale));
    Card->SetPadding(FMargin(10/Scale,7/Scale));
    Body->AddChildToVerticalBox(Card)->SetPadding(FMargin(0,8/Scale,0,0));

    auto* Stack=WidgetTree->ConstructWidget<UVerticalBox>();
    Card->SetContent(Stack);
    const float Inner=FMath::Max(1.f,Avail-22/Scale);
    auto* Line=WidgetTree->ConstructWidget<UHorizontalBox>();
    Stack->AddChildToVerticalBox(Line)->SetPadding(FMargin(0,0,0,Set.Pieces.IsEmpty()?4/Scale:2/Scale));
    auto* Name=Text(Set.Name,12.5f,ColdSteelUI::ItemTooltipGold,true);
    Name->SetWrapTextAt(Inner*.65f);
    Line->AddChildToHorizontalBox(Name)->SetSize(TooltipFill(.65f));
    const FString Count=FString::Printf(TEXT("(%d/%d) %s"),Set.Equipped,Set.Total,Set.bComplete?TEXT("已激活"):TEXT("未激活"));
    auto* Progress=MonoText(Count,11.5f,Set.bComplete?ColdSteelUI::ItemTooltipPositive:ColdSteelUI::ItemTooltipMuted,Set.bComplete);
    Progress->SetJustification(ETextJustify::Right);
    Line->AddChildToHorizontalBox(Progress)->SetSize(TooltipFill(.35f));
    DetailSetProgress=Progress;
    if(!Set.Pieces.IsEmpty())
    {
        AddRule(Stack,3,6,false,true);
        auto* PieceWrap=WidgetTree->ConstructWidget<UWrapBox>();
        PieceWrap->SetExplicitWrapSize(true);
        PieceWrap->SetWrapSize(FMath::Max(1.f,Inner-2/Scale));
        PieceWrap->SetInnerSlotPadding(FVector2D(6/Scale,5/Scale));
        Stack->AddChildToVerticalBox(PieceWrap);
        for(const auto& Piece:Set.Pieces)
        {
            const FLinearColor CardFill = Piece.bEquipped
                ? ColdSteelUI::ItemTooltipPositive.CopyWithNewOpacity(0.16f)
                : FLinearColor::FromSRGBColor(FColor(148, 166, 196, 18));
            const FLinearColor CardOutline = Piece.bEquipped
                ? ColdSteelUI::ItemTooltipPositive.CopyWithNewOpacity(0.62f)
                : ColdSteelUI::ItemTooltipBorder;
            const FLinearColor LabelColor = Piece.bEquipped
                ? ColdSteelUI::ItemTooltipPositive
                : ColdSteelUI::ItemTooltipSecondary;
            auto* PieceCard=WidgetTree->ConstructWidget<UBorder>();
            PieceCard->SetBrush(ColdSteelUI::RoundedBrush(CardFill,ColdSteelUI::ItemTooltipPillRadius/Scale,CardOutline,1.f/Scale));
            PieceCard->SetPadding(FMargin(8/Scale,3.5f/Scale));
            PieceCard->SetHorizontalAlignment(HAlign_Center);
            PieceCard->SetVerticalAlignment(VAlign_Center);
            PieceCard->SetVisibility(ESlateVisibility::HitTestInvisible);
            auto* PieceTxt=Text(Piece.Name,11.5f,LabelColor,Piece.bEquipped);
            PieceTxt->SetAutoWrapText(false);
            PieceTxt->SetWrapTextAt(0.f);
            PieceTxt->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
            PieceCard->SetContent(PieceTxt);
            if(auto* BSlot=Cast<UBorderSlot>(PieceTxt->Slot))
            {
                BSlot->SetHorizontalAlignment(HAlign_Center);
                BSlot->SetVerticalAlignment(VAlign_Center);
            }
            if(auto* WSlot=PieceWrap->AddChildToWrapBox(PieceCard))
            {
                WSlot->SetHorizontalAlignment(HAlign_Left);
                WSlot->SetVerticalAlignment(VAlign_Center);
                WSlot->SetFillEmptySpace(false);
            }
        }
        if(!Set.Bonuses.IsEmpty())AddRule(Stack,6,5,false,true);
    }
    for(int32 Index=0;Index<Set.Bonuses.Num();++Index)
    {
        const auto& Bonus=Set.Bonuses[Index];
        auto* Row=WidgetTree->ConstructWidget<UHorizontalBox>();
        Stack->AddChildToVerticalBox(Row)->SetPadding(FMargin(0,1.5f/Scale));
        const FLinearColor LblCol=Set.bComplete?ColdSteelUI::ItemTooltipSecondary:ColdSteelUI::ItemTooltipMuted;
        const FLinearColor ValCol=Set.bComplete?ColdSteelUI::ItemTooltipPositive:ColdSteelUI::ItemTooltipMuted;
        auto* Label=Text(Bonus.Label,12,LblCol);Label->SetWrapTextAt(Inner*.52f);
        Row->AddChildToHorizontalBox(Label)->SetSize(TooltipFill(.52f));
        auto* Value=MonoText(Bonus.Value,12,ValCol,Set.bComplete);
        Value->SetWrapTextAt(Inner*.48f);Value->SetJustification(ETextJustify::Right);
        auto* ValueSlot=Row->AddChildToHorizontalBox(Value);
        ValueSlot->SetSize(TooltipFill(.48f));ValueSlot->SetHorizontalAlignment(HAlign_Right);
    }
}

UExpandableArea* UColdSteelItemTooltip::AddSection(UVerticalBox* Column,const FString& Key,const FString& Title,bool Open,const FString& Note)
{
    auto* Area=WidgetTree->ConstructWidget<UExpandableArea>();
    auto SectionStyle=Area->GetStyle();SectionStyle.CollapsedImage.DrawAs=ESlateBrushDrawType::NoDrawType;SectionStyle.CollapsedImage.ImageSize=FVector2D::ZeroVector;SectionStyle.ExpandedImage=SectionStyle.CollapsedImage;Area->SetStyle(SectionStyle);
    Area->SetBorderBrush(ColdSteelUI::RoundedBrush(FLinearColor::Transparent,0,FLinearColor::Transparent,0));
    Area->SetHeaderPadding(FMargin(0,6/Scale));Area->SetAreaPadding(FMargin(0,0,0,5/Scale));
    const bool IsOpen=Expanded.Contains(Key)?Expanded[Key]:Open;
    const bool Intro=bStartDisclosureIntro&&!IsOpen;if(Intro)bStartDisclosureIntro=false;
    auto* HeadingRow=WidgetTree->ConstructWidget<UHorizontalBox>();
    auto* Arrow=WidgetTree->ConstructWidget<UColdSteelDisclosureIndicator>();Arrow->Configure(Scale,IsOpen,Area,Intro);Disclosures.Add(Key,Arrow);
    auto* ArrowSlot=HeadingRow->AddChildToHorizontalBox(Arrow);ArrowSlot->SetPadding(FMargin(0,0,6/Scale,0));ArrowSlot->SetVerticalAlignment(VAlign_Center);
    auto* Heading=Text(Title,13,ColdSteelUI::ItemTooltipGold,true);Heading->SetWrapTextAt(FMath::Max(1.f,InnerWidth()-40/Scale));
    auto* HeadingSlot=HeadingRow->AddChildToHorizontalBox(Heading);HeadingSlot->SetSize(TooltipFill());HeadingSlot->SetVerticalAlignment(VAlign_Center);
    if(!Note.IsEmpty())
    {
        auto* Caption=Text(Note,12,ColdSteelUI::ItemTooltipSecondary);
        Caption->SetWrapTextAt(FMath::Max(1.f,InnerWidth()*.55f));Caption->SetJustification(ETextJustify::Right);
        HeadingRow->AddChildToHorizontalBox(Caption)->SetVerticalAlignment(VAlign_Center);
    }
    Area->SetContentForSlot(TEXT("Header"),HeadingRow);
    Area->SetContentForSlot(TEXT("Body"),WidgetTree->ConstructWidget<UVerticalBox>());
    Area->SetIsExpanded(IsOpen);
    Area->OnExpansionChanged.AddDynamic(this,&ThisClass::ExpansionChanged);Sections.Add(Key,Area);
    Column->AddChildToVerticalBox(Area);AddRule(Column,0,0,false,true);return Area;
}

void UColdSteelItemTooltip::AddDetails(UVerticalBox* Body)
{
    // Non-equipment pinned detail: smooth rounded dark gunsteel sub-cards
    if(!Presentation.Cards.IsEmpty())
    {
        const int32 CardIndex=Presentation.Cards.Num()-1;const auto& Main=Presentation.Cards[CardIndex];
        auto* Card=WidgetTree->ConstructWidget<UBorder>();
        Card->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::ItemTooltipSubCard,ColdSteelUI::ItemTooltipCardRadius/Scale,ColdSteelUI::ItemTooltipRule,1.f/Scale));
        Card->SetPadding(FMargin(12/Scale,8/Scale));
        auto* Rows=WidgetTree->ConstructWidget<UVerticalBox>();
        Card->SetContent(Rows);
        const float CardW=FMath::Max(1.f,InnerWidth()-26/Scale);
        bool bHasAny=false;
        FString PendingHeading;
        for(int32 Index=0;Index<Main.Rows.Num();++Index)
        {
            const auto& Row=Main.Rows[Index];
            if(Row.bPreview){if(Row.bSection)PendingHeading.Empty();continue;}
            if(Row.bSection){PendingHeading=Row.Label;continue;}
            if(Presentation.Summary.ContainsByPredicate([&](const auto& Core){return Core.Label==Row.Label&&Core.Value==Row.Value;}))continue;
            if(!PendingHeading.IsEmpty()){AddRow(Rows,{PendingHeading,TEXT(""),0,true},CardIndex,Index,false,CardW);PendingHeading.Empty();}
            AddRow(Rows,Row,CardIndex,Index,false,CardW);
            bHasAny=true;
        }
        if(bHasAny)Body->AddChildToVerticalBox(Card)->SetPadding(FMargin(0,8/Scale,0,0));
    }
    if(!Presentation.Description.IsEmpty())
    {
        auto* LoreCard=WidgetTree->ConstructWidget<UBorder>();
        LoreCard->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::ItemTooltipSubCard,ColdSteelUI::ItemTooltipCardRadius/Scale,ColdSteelUI::ItemTooltipRule,1.f/Scale));
        LoreCard->SetPadding(FMargin(12/Scale,8/Scale));
        auto* Stack=WidgetTree->ConstructWidget<UVerticalBox>();
        LoreCard->SetContent(Stack);
        Stack->AddChildToVerticalBox(Text(TEXT("简介"),12.5f,ColdSteelUI::ItemTooltipGold,true))->SetPadding(FMargin(0,0,0,4/Scale));
        auto* Description=Text(Presentation.Description,12.5f,ColdSteelUI::ItemTooltipSecondary);
        Description->SetWrapTextAt(FMath::Max(1.f,InnerWidth()-26/Scale));
        Description->SetLineHeightPercentage(1.32f);
        Stack->AddChildToVerticalBox(Description);
        Body->AddChildToVerticalBox(LoreCard)->SetPadding(FMargin(0,8/Scale,0,0));
    }
}

void UColdSteelItemTooltip::BuildCards()
{
    const float OldScroll=Vertical?Vertical->GetScrollOffset():0;const bool HadFocus=HasFocusedDescendants();
    RootColumn->ClearChildren();RowViews.Reset();Sections.Reset();Disclosures.Reset();ComparisonText=nullptr;FoodProgressBar=nullptr;
    EnhancementText=nullptr;EnhancementTarget=nullptr;FormulaAnchor=nullptr;ParamsAnchor=nullptr;ScopeText=nullptr;DetailBody=nullptr;
    FooterRightText=nullptr;ShowcaseIcon.Reset();Icon=nullptr;
    DetailTabs.Reset();TabTitles.Reset();TabUnderlines.Reset();

    const bool bDossierPinned = bPinned && (Presentation.bEquipment || Presentation.bDualWingEquipment);
    const float OuterR = ColdSteelUI::ItemTooltipOuterRadius / Scale;
    const float CardR = ColdSteelUI::ItemTooltipCardRadius / Scale;

    // Smooth rounded outer shell & soft drop shadow (clean 4-side rim, zero left vertical strip)
    Shadow->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::Gray(0,130),(ColdSteelUI::ItemTooltipOuterRadius+2.f)/Scale,FLinearColor::Transparent,0));
    Shadow->SetRenderTranslation(FVector2D(3/Scale,7/Scale));
    const FLinearColor ShellOutline = (!Presentation.bEquipment && !Presentation.Rarity.IsEmpty())
        ? ColdSteelUI::RarityColor(Presentation.Rarity).CopyWithNewOpacity(0.55f)
        : ColdSteelUI::ItemTooltipBorder;
    Surface->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::ItemTooltipSurface,OuterR,ShellOutline,1.f/Scale));
    Surface->SetPadding(FMargin(0));

    // ---- HEADER (top corners rounded to match outer shell) ----
    Header=WidgetTree->ConstructWidget<UVerticalBox>();RootColumn->AddChildToVerticalBox(Header);
    auto* HeaderPanel=WidgetTree->ConstructWidget<UBorder>();
    HeaderPanel->SetBrush(ColdSteelUI::RoundedBrushCorners(ColdSteelUI::ItemTooltipHeader,FVector4(OuterR,OuterR,0.f,0.f),FLinearColor::Transparent,0.f));
    HeaderPanel->SetPadding(FMargin(18/Scale,13/Scale,16/Scale,12/Scale));
    Header->AddChildToVerticalBox(HeaderPanel);

    auto MakeIconSlot = [&](float W, float H, bool bWideRack, bool bExhibitPedestal) -> UWidget*
    {
        auto* FrameBox=WidgetTree->ConstructWidget<USizeBox>();
        FrameBox->SetWidthOverride(W/Scale);FrameBox->SetHeightOverride(H/Scale);

        const FLinearColor PedestalOutline = bExhibitPedestal
            ? SpineColor().CopyWithNewOpacity(0.48f)
            : ColdSteelUI::ItemTooltipBorder;
        auto* RackBg=WidgetTree->ConstructWidget<UBorder>();
        RackBg->SetBrush(ColdSteelUI::RoundedBrush(ColdSteelUI::ItemTooltipShowcase,CardR,PedestalOutline,1.f/Scale));
        RackBg->SetPadding(FMargin(bWideRack?8/Scale:6/Scale,4/Scale));
        FrameBox->SetContent(RackBg);

        auto* IconLayers=WidgetTree->ConstructWidget<UOverlay>();
        RackBg->SetContent(IconLayers);

        auto* IconHost=WidgetTree->ConstructWidget<UNativeWidgetHost>();
        IconHost->SetVisibility(ESlateVisibility::HitTestInvisible);
        ShowcaseIcon=SNew(SColdSteelShowcaseIcon).bAutoRotatePortrait(bWideRack);
        IconHost->SetContent(ShowcaseIcon.ToSharedRef());
        auto* HostSlot=IconLayers->AddChildToOverlay(IconHost);
        HostSlot->SetHorizontalAlignment(HAlign_Fill);HostSlot->SetVerticalAlignment(VAlign_Fill);

        MissingIcon=Text(TEXT("?"),22,ColdSteelUI::ItemTooltipMuted,true);
        MissingIcon->SetWrapTextAt(0.f);
        auto* MissSlot=IconLayers->AddChildToOverlay(MissingIcon);
        MissSlot->SetHorizontalAlignment(HAlign_Center);MissSlot->SetVerticalAlignment(VAlign_Center);

        // Corner micro-tags inside hover wide showcase rack
        if(bWideRack && !bPinned && !Presentation.HeaderTags.IsEmpty())
        {
            auto* LeftTag=MakePill(Presentation.HeaderTags[0],
                FLinearColor::FromSRGBColor(FColor(12,16,24,210)),
                ColdSteelUI::ItemTooltipBorder, ColdSteelUI::ItemTooltipSecondary, 10.f);
            auto* LT=IconLayers->AddChildToOverlay(LeftTag);
            LT->SetHorizontalAlignment(HAlign_Left);LT->SetVerticalAlignment(VAlign_Top);
            LT->SetPadding(FMargin(2/Scale,2/Scale,0,0));
            if(Presentation.HeaderTags.Num()>1)
            {
                const FLinearColor TagAccent = Presentation.DetailKind==ColdSteelDetail::EKind::Staff
                    ? ColdSteelUI::ItemTooltipMagic : ColdSteelUI::ItemTooltipGold;
                auto* RightTag=MakePill(Presentation.HeaderTags[1],
                    FLinearColor::FromSRGBColor(FColor(12,16,24,215)),
                    TagAccent.CopyWithNewOpacity(0.50f), TagAccent, 10.f);
                auto* RT=IconLayers->AddChildToOverlay(RightTag);
                RT->SetHorizontalAlignment(HAlign_Right);RT->SetVerticalAlignment(VAlign_Top);
                RT->SetPadding(FMargin(0,2/Scale,2/Scale,0));
            }
        }
        return FrameBox;
    };

    auto BuildTitleAndBadges = [&](UVerticalBox* ParentBox, float MaxW, bool bInteractiveEnh)
    {
        auto* TitleLine=WidgetTree->ConstructWidget<UWrapBox>();
        TitleLine->SetExplicitWrapSize(true);
        TitleLine->SetWrapSize(MaxW);
        TitleLine->SetInnerSlotPadding(FVector2D(7/Scale,4/Scale));
        ParentBox->AddChildToVerticalBox(TitleLine);

        auto AddTitleItem = [&](UWidget* Child)
        {
            if(auto* WSlot = TitleLine->AddChildToWrapBox(Child))
            {
                WSlot->SetVerticalAlignment(VAlign_Center);
                WSlot->SetHorizontalAlignment(HAlign_Left);
                WSlot->SetFillEmptySpace(false);
            }
        };

        TitleText=Text(TEXT(""),18,ColdSteelUI::ItemTooltipText,true);
        TitleText->SetWrapTextAt(MaxW);
        AddTitleItem(TitleText);

        // 3-Color Rounded Processing Pills: Gold (+N) / Green (改 X/Y) / Blue (附魔) / Violet (杖冠/专注)
        if(Presentation.EnhancementLevel>0)
        {
            const FString EnhCap = bDossierPinned
                ? FString::Printf(TEXT("已强化 +%d"),Presentation.EnhancementLevel)
                : FString::Printf(TEXT("+%d"),Presentation.EnhancementLevel);
            if(bInteractiveEnh)
            {
                auto* EnhBtn=WidgetTree->ConstructWidget<UButton>();
                FButtonStyle Style=ColdSteelUI::ButtonStyle(Scale);
                Style.SetNormal(ColdSteelUI::RoundedBrush(ColdSteelUI::CornerEnhanced.CopyWithNewOpacity(0.16f),ColdSteelUI::ItemTooltipPillRadius/Scale,ColdSteelUI::CornerEnhanced.CopyWithNewOpacity(0.62f),1.f/Scale));
                Style.SetHovered(ColdSteelUI::RoundedBrush(ColdSteelUI::CornerEnhanced.CopyWithNewOpacity(0.28f),ColdSteelUI::ItemTooltipPillRadius/Scale,ColdSteelUI::CornerEnhanced,1.f/Scale));
                Style.SetPressed(Style.Hovered);Style.SetNormalPadding(FMargin(0));Style.SetPressedPadding(FMargin(0));
                EnhBtn->SetStyle(Style);
                EnhancementText=MonoText(EnhCap,11.f,ColdSteelUI::CornerEnhanced,true);
                EnhancementText->SetAutoWrapText(false);
                EnhancementText->SetWrapTextAt(0.f);
                EnhBtn->SetContent(EnhancementText);
                auto* EnhBtnSlot=CastChecked<UButtonSlot>(EnhancementText->Slot);
                EnhBtnSlot->SetPadding(FMargin(8/Scale,3/Scale));
                EnhBtnSlot->SetHorizontalAlignment(HAlign_Center);
                EnhBtnSlot->SetVerticalAlignment(VAlign_Center);
                EnhBtn->OnClicked.AddDynamic(this,&ThisClass::ShowEnhancementDetails);
                ColdSteelToolTip::Set(*EnhBtn,FText::FromString(TEXT("定位到下方计算公式")));
                AddTitleItem(EnhBtn);
            }
            else
            {
                AddTitleItem(MakePill(EnhCap,ColdSteelUI::CornerEnhanced.CopyWithNewOpacity(0.16f),ColdSteelUI::CornerEnhanced.CopyWithNewOpacity(0.62f),ColdSteelUI::CornerEnhanced,11.f));
            }
        }
        if(Presentation.ModInstalledCount>0 && Presentation.ModTotalSlots>0)
        {
            const FString ModCap = bDossierPinned
                ? FString::Printf(TEXT("已改 %d/%d 槽"),Presentation.ModInstalledCount,Presentation.ModTotalSlots)
                : FString::Printf(TEXT("改 %d/%d"),Presentation.ModInstalledCount,Presentation.ModTotalSlots);
            AddTitleItem(MakePill(ModCap,ColdSteelUI::CornerCrafted.CopyWithNewOpacity(0.15f),ColdSteelUI::CornerCrafted.CopyWithNewOpacity(0.58f),ColdSteelUI::CornerCrafted,11.f));
        }
        if(Presentation.bHasEnchantment)
        {
            const FString EncCap = (bDossierPinned && !Presentation.EnchantAffixName.IsEmpty())
                ? (TEXT("附魔 · ") + Presentation.EnchantAffixName) : TEXT("附魔");
            AddTitleItem(MakePill(EncCap,ColdSteelUI::CornerEnchanted.CopyWithNewOpacity(0.16f),ColdSteelUI::CornerEnchanted.CopyWithNewOpacity(0.62f),ColdSteelUI::CornerEnchanted,11.f));
        }
        if(Presentation.DetailKind==ColdSteelDetail::EKind::Staff && Presentation.bCrownInstalled)
        {
            const FString CrownCap = Presentation.bCrownActive ? TEXT("杖冠已激活") : TEXT("杖冠未激活");
            const FLinearColor Col = Presentation.bCrownActive ? ColdSteelUI::ItemTooltipFocus : ColdSteelUI::ItemTooltipMuted;
            AddTitleItem(MakePill(CrownCap,Col.CopyWithNewOpacity(0.18f),Col.CopyWithNewOpacity(0.55f),Col,11.f));
        }
        else if(Presentation.DetailKind==ColdSteelDetail::EKind::Spellbook)
        {
            AddTitleItem(MakePill(TEXT("专注典籍"),ColdSteelUI::ItemTooltipFocus.CopyWithNewOpacity(0.18f),ColdSteelUI::ItemTooltipFocus.CopyWithNewOpacity(0.55f),ColdSteelUI::ItemTooltipFocus,11.f));
        }
        if(!Presentation.bEquipment && !Presentation.Rarity.IsEmpty())
        {
            const FString RarityLbl = ColdSteelUI::RarityLabel(Presentation.Rarity);
            if(!RarityLbl.IsEmpty())
            {
                const FLinearColor RC = ColdSteelUI::RarityColor(Presentation.Rarity);
                AddTitleItem(MakePill(RarityLbl,RC.CopyWithNewOpacity(0.16f),RC.CopyWithNewOpacity(0.55f),RC,10.5f));
            }
        }
        if((bDossierPinned || Presentation.DetailKind==ColdSteelDetail::EKind::Throwable) && !Presentation.HeaderTags.IsEmpty())
        {
            const FString Joined = FString::Join(Presentation.HeaderTags, TEXT(" · "));
            AddTitleItem(MakePill(Joined,FLinearColor::FromSRGBColor(FColor(148,166,196,28)),ColdSteelUI::ItemTooltipBorder,ColdSteelUI::ItemTooltipSecondary,10.5f));
        }

        MetaText=Text(TEXT(""),12,ColdSteelUI::ItemTooltipSecondary);
        MetaText->SetWrapTextAt(MaxW);
        ParentBox->AddChildToVerticalBox(MetaText)->SetPadding(FMargin(0,4/Scale,0,0));

        LocationText=Text(TEXT(""),11.5f,ColdSteelUI::ItemTooltipMuted);
        LocationText->SetWrapTextAt(MaxW);
        ParentBox->AddChildToVerticalBox(LocationText)->SetPadding(FMargin(0,2/Scale,0,0));
    };

    // Close button (smooth rounded)
    Close=WidgetTree->ConstructWidget<UButton>();
    FButtonStyle CloseStyle=ColdSteelUI::ButtonStyle(Scale);
    CloseStyle.SetNormal(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(255,255,255,14)),6/Scale,ColdSteelUI::ItemTooltipRule,1/Scale));
    CloseStyle.SetHovered(ColdSteelUI::RoundedBrush(ColdSteelUI::TooltipCloseHover,6/Scale,FLinearColor::Transparent,0));
    CloseStyle.SetPressed(ColdSteelUI::RoundedBrush(ColdSteelUI::TooltipCloseNormal,6/Scale,FLinearColor::Transparent,0));
    CloseStyle.SetNormalPadding(FMargin(0));CloseStyle.SetPressedPadding(FMargin(0));Close->SetStyle(CloseStyle);
    auto* CloseIcon=WidgetTree->ConstructWidget<UNativeWidgetHost>();CloseIcon->SetVisibility(ESlateVisibility::HitTestInvisible);
    CloseIcon->SetContent(SNew(SItemTooltipCloseIcon).PixelScale(Scale));Close->SetContent(CloseIcon);
    auto* CloseContent=CastChecked<UButtonSlot>(CloseIcon->Slot);CloseContent->SetPadding(FMargin(0));CloseContent->SetHorizontalAlignment(HAlign_Fill);CloseContent->SetVerticalAlignment(VAlign_Fill);
    Close->OnClicked.AddDynamic(this,&ThisClass::CloseClicked);
    ColdSteelToolTip::Set(*Close, FText::FromString(TEXT("关闭详情（Esc）")));
    auto* CloseFrame=WidgetTree->ConstructWidget<USizeBox>();
    CloseFrame->SetWidthOverride(26/Scale);CloseFrame->SetHeightOverride(26/Scale);CloseFrame->SetContent(Close);
    CloseFrame->SetVisibility(bPinned?ESlateVisibility::Visible:ESlateVisibility::Collapsed);

    const bool bWideHoverShowcase = !bPinned && Presentation.bWideIcon;
    const bool bExhibitSquare = Presentation.DetailKind==ColdSteelDetail::EKind::Shield || Presentation.DetailKind==ColdSteelDetail::EKind::Spellbook || Presentation.DetailKind==ColdSteelDetail::EKind::Throwable;

    if(bWideHoverShowcase)
    {
        // Wide top showcase rack for Firearms, Melee, Staff, Bow, Tool on Hover
        auto* HeaderStack=WidgetTree->ConstructWidget<UVerticalBox>();
        HeaderPanel->SetContent(HeaderStack);
        const float RackW = FMath::Max(1.f, WidthPixels - 32.f);
        HeaderStack->AddChildToVerticalBox(MakeIconSlot(RackW, 74.f, true, false))->SetPadding(FMargin(0,0,0,8/Scale));
        BuildTitleAndBadges(HeaderStack, RackW/Scale, false);
    }
    else
    {
        // Horizontal Header (Pinned Dossier OR Hover Square Exhibit for Shield/Spellbook/Armor/Non-Equip)
        auto* Heading=WidgetTree->ConstructWidget<UHorizontalBox>();
        HeaderPanel->SetContent(Heading);

        const float IconW = bDossierPinned ? (Presentation.bWideIcon ? 152.f : 64.f) : (bExhibitSquare ? 74.f : 60.f);
        const float IconH = bDossierPinned ? (Presentation.bWideIcon ? 58.f : 64.f) : (bExhibitSquare ? 74.f : 60.f);
        auto* IconSlot=Heading->AddChildToHorizontalBox(MakeIconSlot(IconW, IconH, Presentation.bWideIcon, bExhibitSquare));
        IconSlot->SetPadding(FMargin(0,0,12/Scale,0));IconSlot->SetVerticalAlignment(VAlign_Center);

        auto* Identity=WidgetTree->ConstructWidget<UVerticalBox>();
        auto* IdentitySlot=Heading->AddChildToHorizontalBox(Identity);
        IdentitySlot->SetSize(TooltipFill());IdentitySlot->SetVerticalAlignment(VAlign_Center);
        const float IdentityW = FMath::Max(1.f, (WidthPixels - 32.f - IconW - 12.f - (bPinned ? 34.f : 0.f)) / Scale);
        BuildTitleAndBadges(Identity, IdentityW, bDossierPinned);

        auto* CloseSlot=Heading->AddChildToHorizontalBox(CloseFrame);
        CloseSlot->SetPadding(FMargin(8/Scale,0,0,0));CloseSlot->SetVerticalAlignment(VAlign_Top);
    }

    AddRule(Header, 0, 0, false, false);

    // ---- BODY ----
    BodyHeight=WidgetTree->ConstructWidget<USizeBox>();
    const float SidePad = bDossierPinned ? 0.f : 16.f/Scale;
    const float RightPad = bDossierPinned ? 0.f : 16.f/Scale;
    const float TopPad = bDossierPinned ? 0.f : 10.f/Scale;
    const float BotPad = bDossierPinned ? 0.f : 10.f/Scale;
    RootColumn->AddChildToVerticalBox(BodyHeight)->SetPadding(FMargin(SidePad, TopPad, RightPad, BotPad));

    Vertical=WidgetTree->ConstructWidget<UColdSteelScrollBox>();
    Vertical->SetAllowOverscroll(false);
    ColdSteelUI::ConfigureGoldScrollBox(Vertical,6/Scale);
    Vertical->SetConsumeMouseWheel(EConsumeMouseWheel::WhenScrollingPossible);
    BodyHeight->SetContent(Vertical);

    Cards=WidgetTree->ConstructWidget<UHorizontalBox>();
    Vertical->AddChild(Cards);
    auto* Body=WidgetTree->ConstructWidget<UVerticalBox>();
    Cards->AddChildToHorizontalBox(Body)->SetSize(TooltipFill());

    if(bDossierPinned)
    {
        DetailBody=Body;
        BuildPinnedDossier(Body);
    }
    else
    {
        BuildStandardBody(Body);
    }

    // ---- FOOTER (bottom corners rounded to match outer shell) ----
    AddRule(RootColumn, 0, 0, false, true);
    FooterFrame=WidgetTree->ConstructWidget<UBorder>();
    FooterFrame->SetBrush(ColdSteelUI::RoundedBrushCorners(ColdSteelUI::ItemTooltipFooter,FVector4(0.f,0.f,OuterR,OuterR),FLinearColor::Transparent,0.f));
    FooterFrame->SetPadding(FMargin(18/Scale,8/Scale,16/Scale,9/Scale));
    RootColumn->AddChildToVerticalBox(FooterFrame);

    auto* FooterRow=WidgetTree->ConstructWidget<UHorizontalBox>();
    FooterFrame->SetContent(FooterRow);
    FooterText=Text(TEXT(""),11,ColdSteelUI::ItemTooltipMuted);
    FooterText->SetLineHeightPercentage(1.24f);
    FooterText->SetWrapTextAt(FMath::Max(1.f, (WidthPixels - 156.f)/Scale));
    auto* FL=FooterRow->AddChildToHorizontalBox(FooterText);
    FL->SetSize(TooltipFill());FL->SetVerticalAlignment(VAlign_Center);

    FooterRightText=Text(TEXT(""),11,ColdSteelUI::ItemTooltipGold,true);
    FooterRightText->SetWrapTextAt(0.f);
    FooterRightText->SetJustification(ETextJustify::Right);
    auto* FR=FooterRow->AddChildToHorizontalBox(FooterRightText);
    FR->SetVerticalAlignment(VAlign_Center);FR->SetPadding(FMargin(12/Scale,0,0,0));

    Vertical->SetScrollOffset(OldScroll);
    if(HadFocus)SetKeyboardFocus();
}

void UColdSteelItemTooltip::BuildStandardBody(UVerticalBox* Body)
{
    const float Avail = InnerWidth();
    AddCoreGrid(Body, Avail, true);

    // Suppress verbose 65-char ValueScope disclaimer on Hover for the 6 weapon categories (shown in Pinned Footer instead).
    const bool bShowHoverScope = !Presentation.bDualWingEquipment && !Presentation.ValueScope.IsEmpty();
    ScopeText=Text(TEXT(""),11.5f,ColdSteelUI::ItemTooltipMuted);
    ScopeText->SetWrapTextAt(Avail);
    Body->AddChildToVerticalBox(ScopeText)->SetPadding(FMargin(0,bShowHoverScope?6/Scale:0,0,0));
    ScopeText->SetVisibility(bShowHoverScope?ESlateVisibility::HitTestInvisible:ESlateVisibility::Collapsed);

    // Enchantment highlight strips first (Style == 0, blue)
    for(const auto& H : Presentation.HoverHighlights)
    {
        if(H.Style==0)AddHighlightStrip(Body, H, Avail);
    }

    // Unified Option B modification summary card for all modifiable weapons & shields (shows 0/N compact row when unmodified)
    if(!bPinned && Presentation.ModTotalSlots > 0)
    {
        AddModificationSummaryCard(Body, Avail);
    }

    // Remaining highlight strips (Bow/Staff innate traits gold, Spellbook/Throwable warnings red)
    for(const auto& H : Presentation.HoverHighlights)
    {
        if(H.Style!=0)AddHighlightStrip(Body, H, Avail);
    }

    // Optional legacy preview card (only populated if a non-modifiable item sets SummaryPreview)
    if(!Presentation.SummaryPreview.IsEmpty())
    {
        AddShieldPreviewCard(Body, Avail);
    }

    // Legacy preview rows (e.g. non-weapon items with bPreview)
    if(!Presentation.Cards.IsEmpty())
    {
        const int32 CardIndex=Presentation.Cards.Num()-1;const auto& Main=Presentation.Cards[CardIndex];
        for(int32 Index=0;Index<Main.Rows.Num();++Index)
            if(Main.Rows[Index].bPreview)AddRow(Body,Main.Rows[Index],CardIndex,Index,false,Avail);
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
        Style.SetBackgroundImage(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(255,255,255,26)),3/Scale,FLinearColor::Transparent,0));
        Style.SetFillImage(ColdSteelUI::RoundedBrush(FLinearColor::White,3/Scale,FLinearColor::Transparent,0));
        FoodProgressBar->SetWidgetStyle(Style);FoodProgressBar->SetBarFillType(EProgressBarFillType::LeftToRight);
        FoodProgressBar->SetBarFillStyle(EProgressBarFillStyle::Scale);
        FoodProgressBar->SetVisibility(ESlateVisibility::HitTestInvisible);
        auto* BarFrame=WidgetTree->ConstructWidget<USizeBox>();BarFrame->SetHeightOverride(5/Scale);BarFrame->SetContent(FoodProgressBar);
        Body->AddChildToVerticalBox(BarFrame)->SetPadding(FMargin(0,8/Scale,0,3/Scale));
    }
}

void UColdSteelItemTooltip::UpdateRows(const FColdSteelTooltipContent* Previous)
{
    auto Set=[](UTextBlock* Block,const FString& Value){if(Block&&Block->GetText().ToString()!=Value)Block->SetText(FText::FromString(Value));};
    Set(TitleText,Presentation.Name);
    if(DetailSetProgress.IsValid() && Presentation.bHasSet)
    {
        Set(DetailSetProgress.Get(),FString::Printf(TEXT("(%d/%d) %s"),
            Presentation.Set.Equipped,Presentation.Set.Total,
            Presentation.Set.bComplete?TEXT("已激活"):TEXT("未激活")));
    }

    // Footer text
    if(FooterFrame)
    {
        FooterFrame->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
        if(PreviewInstance.IsSet() && !PreviewInstance->ActionHint.IsEmpty())
        {
            Set(FooterText,PreviewInstance->ActionHint);
            Set(FooterRightText,bPinned?TEXT("Esc 关闭"):TEXT(""));
        }
        else if(bPinned && (Presentation.bEquipment || Presentation.bDualWingEquipment))
        {
            Set(FooterText,Presentation.ValueScope.IsEmpty()?TEXT("已固定 · 滚轮浏览"):(TEXT("口径：")+Presentation.ValueScope));
            Set(FooterRightText,TEXT("ESC / 右键关闭"));
        }
        else if(bPinned)
        {
            Set(FooterText,TEXT("已固定 · 滚轮浏览"));
            Set(FooterRightText,TEXT("ESC 关闭"));
        }
        else
        {
            Set(FooterText,Presentation.bDualWingEquipment?TEXT("右键 / F1 展开完整双翼档案"):TEXT("点击物品或按 F1 查看完整详情"));
            if(Presentation.DetailKind==ColdSteelDetail::EKind::Shield)Set(FooterRightText,TEXT("主手双手武器不可并用"));
            else if(Presentation.DetailKind==ColdSteelDetail::EKind::Staff)Set(FooterRightText,TEXT("左键挥杖 · 快捷键施法"));
            else if(Presentation.DetailKind==ColdSteelDetail::EKind::Bow)Set(FooterRightText,TEXT("按住左键拉弓 · R 缓收"));
            else if(Presentation.DetailKind==ColdSteelDetail::EKind::Throwable)Set(FooterRightText,TEXT("快捷栏速投 · 右键手持"));
            else Set(FooterRightText,!Presentation.ComparisonTitle.IsEmpty()?Presentation.ComparisonTitle:TEXT(""));
        }
    }

    // Meta line (category + level + location)
    FString Meta=Presentation.Type;
    if(!Presentation.Cards.IsEmpty())
        if(const auto* Kind=Presentation.Cards.Last().Rows.FindByPredicate([](const auto& R){return R.FieldId==ColdSteelDetail::Fields::WeaponType.Id;}))
            if(!Kind->Value.IsEmpty() && Presentation.bEquipment)Meta=Kind->Value;
    if(Presentation.Level>0)Meta+=FString::Printf(TEXT(" · Lv.%d"),Presentation.Level);
    if(!Presentation.Location.IsEmpty())
    {
        FString Loc=Presentation.Location;
        if(bPinned && !PreviewInstance.IsSet())
        {
            if(Loc==TEXT("背包"))Loc.Empty();
            else Loc.RemoveFromStart(TEXT("背包 · "));
        }
        if(!Loc.IsEmpty())Meta+=TEXT(" · ")+Loc;
    }
    Set(MetaText,Meta);
    if(LocationText)LocationText->SetVisibility(ESlateVisibility::Collapsed);
    if(EnhancementText)Set(EnhancementText,FString::Printf(TEXT("已强化 +%d"),Presentation.EnhancementLevel));
    if(ScopeText)Set(ScopeText,Presentation.ValueScope);
    if(ComparisonText)Set(ComparisonText,Presentation.ComparisonTitle);

    if(FoodProgressBar)
    {
        const float Remaining=ColdSteelFoodUI::Remaining(Presentation.FoodProgress);
        FoodProgressBar->SetPercent(FMath::Max(Remaining,2.f/FMath::Max(1.f,WidthPixels-36.f)));
        FoodProgressBar->SetFillColorAndOpacity(ColdSteelFoodUI::Color(Presentation.FoodProgress));
    }

    for(auto& View:RowViews)
    {
        auto ValidRow=[&](const FColdSteelTooltipContent& C)
        {
            if(View.Card==-4)return C.SummaryPreview.IsValidIndex(View.Row);
            if(View.Card==-3)return C.Set.Bonuses.IsValidIndex(View.Row);
            if(View.Card==-2)return C.Comparison.IsValidIndex(View.Row);
            if(View.Card==-1)return C.Summary.IsValidIndex(View.Row);
            return C.Cards.IsValidIndex(View.Card) && C.Cards[View.Card].Rows.IsValidIndex(View.Row);
        };
        if(!ValidRow(Presentation))continue;
        const auto& Row=RowData(View,Presentation);
        if(auto Bar=View.StatBar.Pin())
        {
            Bar->UpdateValues(Row.BarBase01,Row.BarCurrent01,Row.BarTick01,Row.BarStyle,Row.BarDeltaTone);
        }
        if(auto* DText=View.DeltaText.Get())
        {
            Set(DText,Row.BarDeltaText);
            const FLinearColor DCol = Row.BarDeltaTone>0?ColdSteelUI::ItemTooltipPositive:Row.BarDeltaTone<0?ColdSteelUI::ItemTooltipNegative:ColdSteelUI::ItemTooltipMuted;
            DText->SetColorAndOpacity(DCol);
        }
        if(Previous && ValidRow(*Previous))
        {
            const auto& Old=RowData(View,*Previous);
            if(Old.Value==Row.Value && Old.CompactValue==Row.CompactValue && Old.Tone==Row.Tone)continue;
        }
        if(auto* Lbl=View.Label.Get())
        {
            const FString ExpectedLbl = View.StatBar.IsValid() ? ConciseBarLabel(Row) : TooltipLabel(Row.Label);
            Set(Lbl,ExpectedLbl);
        }
        if(auto* Value=View.Value.Get())
        {
            const FString Formatted=View.Format==EValueFormat::Plain?FString():DetailDisplay(Row,View.Format);
            const FString& Display=View.Format!=EValueFormat::Plain?Formatted:View.bCompact&&!Row.CompactValue.IsEmpty()?Row.CompactValue:Row.Value;
            if(Value->GetText().ToString()!=Display)
            {
                Value->SetText(FText::FromString(Display));
            }
            if(View.Tone!=Row.Tone && !View.StatBar.IsValid())
            {
                View.Tone=Row.Tone;
                const FLinearColor Color=Row.Tone>0?ColdSteelUI::ItemTooltipPositive:Row.Tone<0?ColdSteelUI::ItemTooltipNegative:ColdSteelUI::ItemTooltipText;
                Value->SetColorAndOpacity(Color);
            }
        }
    }
}
