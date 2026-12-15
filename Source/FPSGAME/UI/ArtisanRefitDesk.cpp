#include "ArtisanRefitDesk.h"
#include "Rendering/DrawElements.h"
#include "Widgets/SLeafWidget.h"

namespace RefitDesk
{
using namespace ColdSteelUI;
namespace
{
class SMark final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SMark) {}
        SLATE_ARGUMENT(EMark,Icon)
        SLATE_ARGUMENT(FLinearColor,Ink)
        SLATE_ARGUMENT(float,Extent)
    SLATE_END_ARGS()
    void Construct(const FArguments& A)
    {
        Icon=A._Icon;Ink=A._Ink;Extent=A._Extent;
        SetVisibility(EVisibility::HitTestInvisible);
    }
    FVector2D ComputeDesiredSize(float)const override{return FVector2D(Extent,Extent);}
    int32 OnPaint(const FPaintArgs&,const FGeometry& G,const FSlateRect&,FSlateWindowElementList& Out,
        int32 Layer,const FWidgetStyle& Style,bool Enabled)const override
    {
        const double Scale=FMath::Min(G.GetLocalSize().X,G.GetLocalSize().Y)/20.;
        const auto Stroke=[&](TArray<FVector2D> Points,float Weight=1.45f)
        {
            for(auto& P:Points)P*=Scale;
            FSlateDrawElement::MakeLines(Out,Layer,G.ToPaintGeometry(),Points,ESlateDrawEffect::None,
                Ink*Style.GetColorAndOpacityTint(),true,Weight);
        };
        switch(Icon)
        {
            case EMark::Swap: Stroke({{2,6},{17,6},{13,2}}); Stroke({{18,14},{3,14},{7,18}});break;
            case EMark::Pause: Stroke({{7,3},{7,17}},2.8f); Stroke({{13,3},{13,17}},2.8f);break;
            case EMark::Play: Stroke({{5,3},{16,10},{5,17},{5,3}});break;
            case EMark::Ledger:
                Stroke({{4,3},{16,3},{16,18},{4,18},{4,3}}); Stroke({{7,7},{13,7}});Stroke({{7,11},{13,11}});
                Stroke({{7,15},{10,15}});break;
            case EMark::Details:
                Stroke({{2,3},{2,18},{18,18}});Stroke({{6,11},{6,15}},2);Stroke({{11,5},{11,15}},2);Stroke({{16,8},{16,15}},2);break;
            case EMark::Revert: Stroke({{7,2},{2,7},{7,12}});Stroke({{2,7},{13,7},{17,10},{17,14},{14,17},{7,17}});break;
            case EMark::Reset:
                Stroke({{9,2},{2,9},{2,12},{7,17},{13,17},{18,12},{18,8},{14,4},{10,4}});Stroke({{7,2},{2,2},{2,7}});break;
            case EMark::Accept: Stroke({{2,10},{8,16},{18,4}},2.f);break;
            case EMark::Close: Stroke({{4,4},{16,16}});Stroke({{4,16},{16,4}});break;
            case EMark::Next: Stroke({{7,3},{14,10},{7,17}});break;
            case EMark::Fold: Stroke({{3,13},{10,6},{17,13}},1.8f);break;
            case EMark::Lock:
                Stroke({{5.5,8},{5.5,6},{6,4},{8,2.3},{10,2},{12,2.3},{14,4},{14.5,6},{14.5,8}},1.65f);
                Stroke({{5,8},{15,8},{17,9.5},{17,16.5},{15.5,18},{4.5,18},{3,16.5},{3,9.5},{5,8}},1.5f);
                Stroke({{10,11.5},{10,14.5}},2.f);
                break;
            case EMark::Prev: Stroke({{13,3},{6,10},{13,17}});break;
            case EMark::Slots:
                Stroke({{10,1},{19,10},{10,19},{1,10},{10,1}});
                Stroke({{10,6},{14,10},{10,14},{6,10},{10,6}},1.f);break;
            default:
                Stroke({{10,1},{13,1.6},{15.5,4},{16,7},{16,13},{15,16},{13,18},{10,19},{7,18},{5,16},{4,13},{4,7},{4.5,4},{7,1.6},{10,1}},1.15f);
                Stroke({{4,9},{16,9}},1.f);Stroke({{10,1},{10,9}},1.f);
                if(Icon==EMark::Wheel)Stroke({{10,4},{10,7}},2.8f);
                else
                {
                    const double X=Icon==EMark::Right?13.:7.;
                    Stroke({{X,3.3},{X,7.6}},3.2f);
                    if(Icon==EMark::Double){Stroke({{2,4},{0,2}});Stroke({{5,1},{4,-1}});}
                }
                break;
        }
        return Layer;
    }
private:
    EMark Icon=EMark::Swap;
    FLinearColor Ink;
    float Extent=18.f;
};

class SInlay final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SInlay):_Floating(false) {}
        SLATE_ARGUMENT(bool,Floating)
    SLATE_END_ARGS()
    void Construct(const FArguments& Args){bFloating=Args._Floating;SetVisibility(EVisibility::HitTestInvisible);}
    bool bFloating=false;
    FVector2D ComputeDesiredSize(float) const override{return FVector2D(1,1);}
    int32 OnPaint(const FPaintArgs&,const FGeometry& G,const FSlateRect&,FSlateWindowElementList& Out,
        int32 Layer,const FWidgetStyle&,bool)const override
    {
        const FVector2D Size=G.GetLocalSize();
        if(Size.X<62||Size.Y<32)return Layer;
        for(int Corner=0;Corner<4;++Corner)
        {
            auto P=[&](double X,double Y){return FVector2D(Corner&1?Size.X-X:X,Corner&2?Size.Y-Y:Y);};
            TArray<FVector2D> Line;
            Line.Add(P(bFloating?34:25,2));
            for(int I=0;I<=9;++I)
            {
                const double A=I*PI/18.;
                Line.Add(P(10.-8.*FMath::Sin(A),10.-8.*FMath::Cos(A)));
            }
            Line.Add(P(2,bFloating?20:14));
            if(bFloating)FSlateDrawElement::MakeLines(Out,Layer, G.ToPaintGeometry(),Line,ESlateDrawEffect::None,
                HUDGold.CopyWithNewOpacity(.15f),true,4.f);
            FSlateDrawElement::MakeLines(Out,Layer,G.ToPaintGeometry(),Line,ESlateDrawEffect::None,
                (bFloating?HUDGoldLight:HUDGold).CopyWithNewOpacity(.76f),true,bFloating?1.6f:1.23f);
        }
        const double X=Size.X*.5,W=FMath::Min(Size.X*.27,256.);
        const TArray<FVector2D> Rim={{X-W,1},{X,1},{X+W,1}};
        const TArray<FLinearColor> C={HUDGold.CopyWithNewOpacity(0),HUDGoldLight.CopyWithNewOpacity(.65f),HUDGold.CopyWithNewOpacity(0)};
        FSlateDrawElement::MakeLines(Out,Layer,G.ToPaintGeometry(),Rim,C,ESlateDrawEffect::None,FLinearColor::White,true,1.f);
        return Layer;
    }
};
}

TSharedRef<SWidget> Mark(EMark Kind,FLinearColor Ink,float Width)
{
    return SNew(SMark).Icon(Kind).Ink(Ink).Extent(Width);
}

TSharedRef<STextBlock> Copy(const FString& Value,int32 Px,FLinearColor Ink,bool Bold)
{
    return SNew(STextBlock).Text(FText::FromString(Value)).Font(GunsmithUI::TextFont(Px,Bold))
        .ColorAndOpacity(Ink).AutoWrapText(false).OverflowPolicy(ETextOverflowPolicy::Ellipsis)
        .ToolTip(ColdSteelToolTip::Make(FText::FromString(Value)));
}

TSharedRef<SWidget> Frame(const FSlateBrush& Brush,TSharedRef<SWidget> Inner,FMargin Pad,bool Floating)
{
    return SNew(SOverlay)
        +SOverlay::Slot()[SNew(SBorder).BorderImage(&Brush).Padding(Pad)[Inner]]
        +SOverlay::Slot()[SNew(SInlay).Floating(Floating)];
}

TSharedRef<SWidget> Rule()
{
    return SNew(SBox).HeightOverride(1)
        [SNew(SImage).Image(FCoreStyle::Get().GetBrush("WhiteBrush")).ColorAndOpacity(HUDGold.CopyWithNewOpacity(.28f))];
}

TSharedRef<SWidget> Button(const FButtonStyle& Style,EMark Kind,TAttribute<FString> Caption,
    TFunction<void()> Action,TAttribute<bool> Active,bool Primary)
{
    const FLinearColor Ink=Primary?Gray(23):TextPrimary;
    return SNew(SBox).HeightOverride(36).IsEnabled(Active)
        [SNew(SButton).ButtonStyle(&Style).HAlign(HAlign_Center).VAlign(VAlign_Center).ContentPadding(FMargin(5,1))
            .IsEnabled(Active).OnClicked_Lambda([Action](){Action();return FReply::Handled();})
            [SNew(SHorizontalBox)
                +SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0,0,7,0)[Mark(Kind,Primary?Ink:HUDGoldLight,16)]
                +SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
                    [SNew(STextBlock).Font(GunsmithUI::TextFont(14,true)).ColorAndOpacity(Ink)
                        .Text_Lambda([Caption](){return FText::FromString(Caption.Get());})]]];
}

FString Money(int64 Value)
{
    FString Txt=FString::Printf(TEXT("%lld"),Value);
    for(int32 P=Txt.Len()-3;P>0;P-=3)Txt.InsertAt(P,TEXT(","));
    return Txt+TEXT(" 魂");
}
}
