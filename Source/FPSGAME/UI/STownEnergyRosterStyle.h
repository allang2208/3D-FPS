#pragma once

#include "CoreMinimal.h"
#include "ColdSteelMarketCardStyle.h"
#include "ColdSteelNpcDialogueTheme.h"
#include "ColdSteelUIStyle.h"
#include "../WorldGeneration/TownEnergy.h"
#include "../WorldGeneration/TownEnergyRoster.h"
#include "Engine/Texture2D.h"
#include "ImageUtils.h"
#include "Misc/CoreDelegates.h"
#include "Misc/Paths.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"
#include "UObject/StrongObjectPtr.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SLeafWidget.h"
#include "Widgets/Text/STextBlock.h"

namespace TownRoster
{
using namespace ColdSteelUI;
using ColdSteelNpcDialogueTheme::Font;
using ColdSteelNpcDialogueTheme::Label;
using ColdSteelNpcDialogueTheme::MonoFont;
using ColdSteelNpcDialogueTheme::Rule;
using ColdSteelNpcDialogueTheme::SemiBoldFont;
using namespace TownEnergy;

inline const TCHAR* const Sides[] = { TEXT("西城墙"), TEXT("东城墙"), TEXT("北城墙"), TEXT("南城墙") };

inline int32 SafeSide(uint8 Side) { return FMath::Clamp(int32(Side), 0, 3); }
inline int32 SafeGroup(uint8 Group) { return FMath::Clamp(int32(Group), int32(TownEnergy::Gate), int32(TownEnergy::Count) - 1); }

inline const TCHAR* GroupShort(int32 Group)
{
    switch (Group)
    {
    case Gate:      return TEXT("城门");
    case Siege:     return TEXT("器械");
    case Turret:    return TEXT("炮塔");
    case Lightning: return TEXT("雷电");
    case Oil:       return TEXT("热油");
    case Search:    return TEXT("探照灯");
    default:        return TEXT("设施");
    }
}

inline FString Coords(const FTownCircuit& Row) { return FString::Printf(TEXT("X %d  Y %d m"), Row.X, Row.Y); }

inline FString BaseTitle(const FTownCircuit& Row)
{
    const int32 G = SafeGroup(Row.Group);
    return G == Siege ? (Row.bStone ? TEXT("配重投石机") : TEXT("固定式弩炮")) : TownEnergy::Name(G);
}

inline FString SerialText(const FTownCircuit& Row) { return FString::Printf(TEXT("%02d"), Row.Serial); }

inline FString Title(const FTownCircuit& Row) { return FString::Printf(TEXT("%s %02d"), *BaseTitle(Row), Row.Serial); }

inline FString Points(int32 Number) { return FString::Printf(TEXT("%d 点"), Number); }

inline TSharedRef<STextBlock> MonoLabel(const FString& Value, float Px, const FLinearColor& Color, bool bBold = true)
{
    return SNew(STextBlock)
        .Text(FText::FromString(Value))
        .Font(MonoFont(Px, bBold))
        .ColorAndOpacity(Color)
        .AutoWrapText(false);
}

/** Cold Steel micro-carved segmented bar (recessed slot, top 42% specular edge, bright tip, 25% ticks). */
class SColdSteelEnergyBar final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SColdSteelEnergyBar)
        : _Height(9.f)
        , _FirstFrac(0.f)
        , _SecondFrac(0.f)
        , _FirstColor(Health)
        , _FirstTip(FLinearColor(0.94f, 0.70f, 0.73f, 1.f))
        , _SecondColor(HUDGold)
        , _SecondTip(HUDGoldLight)
    {}
        SLATE_ARGUMENT(float, Height)
        SLATE_ARGUMENT(float, FirstFrac)
        SLATE_ARGUMENT(float, SecondFrac)
        SLATE_ARGUMENT(FLinearColor, FirstColor)
        SLATE_ARGUMENT(FLinearColor, FirstTip)
        SLATE_ARGUMENT(FLinearColor, SecondColor)
        SLATE_ARGUMENT(FLinearColor, SecondTip)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        BarHeight = Args._Height;
        FirstFrac = FMath::Clamp(Args._FirstFrac, 0.f, 1.f);
        SecondFrac = FMath::Clamp(Args._SecondFrac, 0.f, FMath::Max(0.f, 1.f - FirstFrac));
        FirstColor = Args._FirstColor;
        FirstTip = Args._FirstTip;
        SecondColor = Args._SecondColor;
        SecondTip = Args._SecondTip;
    }

    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(100.f, BarHeight); }

    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& Geometry, const FSlateRect&,
        FSlateWindowElementList& Elements, int32 LayerId, const FWidgetStyle&, bool) const override
    {
        const FSlateBrush* White = FCoreStyle::Get().GetBrush(TEXT("WhiteBrush"));
        const FVector2f Size = Geometry.GetLocalSize();
        if (Size.X <= 2.f || Size.Y <= 2.f) return LayerId;

        // Recessed trough + 1px border
        FSlateDrawElement::MakeBox(Elements, LayerId, Geometry.ToPaintGeometry(),
            White, ESlateDrawEffect::None, FLinearColor::FromSRGBColor(FColor(14, 15, 18, 245)));
        FSlateDrawElement::MakeBox(Elements, LayerId + 1,
            Geometry.ToPaintGeometry(FVector2f(Size.X, 1.f), FSlateLayoutTransform(FVector2f(0.f, 0.f))),
            White, ESlateDrawEffect::None, FLinearColor(0.f, 0.f, 0.f, 0.55f));

        auto DrawSegment = [&](float X0, float W, const FLinearColor& Fill, const FLinearColor& Tip)
        {
            if (W <= 0.5f) return;
            const float InnerY = 1.f;
            const float InnerH = FMath::Max(1.f, Size.Y - 2.f);
            FSlateDrawElement::MakeBox(Elements, LayerId + 2,
                Geometry.ToPaintGeometry(FVector2f(W, InnerH), FSlateLayoutTransform(FVector2f(X0, InnerY))),
                White, ESlateDrawEffect::None, Fill);
            // 42% top specular sheen
            FSlateDrawElement::MakeBox(Elements, LayerId + 3,
                Geometry.ToPaintGeometry(FVector2f(W, FMath::Max(1.f, InnerH * 0.42f)), FSlateLayoutTransform(FVector2f(X0, InnerY))),
                White, ESlateDrawEffect::None, FLinearColor(1.f, 1.f, 1.f, 0.18f));
            // 2px crisp right leading edge
            if (W >= 3.f)
            {
                FSlateDrawElement::MakeBox(Elements, LayerId + 4,
                    Geometry.ToPaintGeometry(FVector2f(2.f, InnerH), FSlateLayoutTransform(FVector2f(X0 + W - 2.f, InnerY))),
                    White, ESlateDrawEffect::None, Tip);
            }
        };

        const float UsableW = FMath::Max(0.f, Size.X - 2.f);
        const float W1 = UsableW * FirstFrac;
        const float W2 = UsableW * SecondFrac;
        DrawSegment(1.f, W1, FirstColor, FirstTip);
        if (W2 > 0.5f)
        {
            DrawSegment(1.f + W1, W2, SecondColor, SecondTip);
        }

        // Subtle quarter tick notches
        for (int32 TickIdx = 1; TickIdx <= 3; ++TickIdx)
        {
            const float TX = 1.f + UsableW * (0.25f * float(TickIdx));
            FSlateDrawElement::MakeBox(Elements, LayerId + 5,
                Geometry.ToPaintGeometry(FVector2f(1.f, Size.Y - 2.f), FSlateLayoutTransform(FVector2f(TX, 1.f))),
                White, ESlateDrawEffect::None, FLinearColor(0.04f, 0.04f, 0.05f, 0.55f));
        }

        // Subtle top/bottom/side frame lines
        const FLinearColor Edge(0.87f, 0.87f, 0.87f, 0.14f);
        FSlateDrawElement::MakeBox(Elements, LayerId + 6,
            Geometry.ToPaintGeometry(FVector2f(Size.X, 1.f), FSlateLayoutTransform(FVector2f(0.f, 0.f))), White, ESlateDrawEffect::None, Edge);
        FSlateDrawElement::MakeBox(Elements, LayerId + 6,
            Geometry.ToPaintGeometry(FVector2f(Size.X, 1.f), FSlateLayoutTransform(FVector2f(0.f, Size.Y - 1.f))), White, ESlateDrawEffect::None, Edge);
        return LayerId + 7;
    }

private:
    float BarHeight = 9.f;
    float FirstFrac = 0.f, SecondFrac = 0.f;
    FLinearColor FirstColor, FirstTip, SecondColor, SecondTip;
};

struct FPaper
{
    FSlateBrush Shade       = RoundedBrush(Gray(6, 178), 0, Border, 0);
    FSlateBrush Card        = RoundedBrush(FLinearColor::FromSRGBColor(FColor(32, 33, 37, 236)), CardRadius, Border, 1.f);
    FSlateBrush CardSub     = RoundedBrush(FLinearColor::FromSRGBColor(FColor(24, 25, 29, 232)), 6.f, FLinearColor(0.87f, 0.87f, 0.87f, 0.11f), 1.f);
    FSlateBrush Inset       = RoundedBrush(FLinearColor::FromSRGBColor(FColor(16, 17, 20, 240)), 7.f, FLinearColor(HUDGold.R, HUDGold.G, HUDGold.B, 0.44f), 1.f);
    FSlateBrush InsetOk     = RoundedBrush(FLinearColor::FromSRGBColor(FColor(16, 22, 20, 240)), 7.f, FLinearColor(Success.R, Success.G, Success.B, 0.56f), 1.f);
    FSlateBrush FreeGreen   = RoundedBrush(FLinearColor::FromSRGBColor(FColor(18, 48, 36, 238)), CardRadius, FLinearColor(Success.R, Success.G, Success.B, 0.72f), 1.2f);
    FSlateBrush FreeGreenActive = RoundedBrush(FLinearColor::FromSRGBColor(FColor(22, 60, 44, 244)), CardRadius, FLinearColor(Success.R, Success.G, Success.B, 0.90f), 1.4f);
    FSlateBrush InsetPlain  = RoundedBrush(FLinearColor::FromSRGBColor(FColor(16, 17, 20, 238)), 6.f, Border, 1.f);
    FSlateBrush Item        = RoundedBrush(FLinearColor::FromSRGBColor(FColor(28, 29, 33, 240)), 7.f, Border, 1.f);
    FSlateBrush Revised     = RoundedBrush(FLinearColor::FromSRGBColor(FColor(33, 31, 27, 242)), 7.f, FLinearColor(HUDGold.R, HUDGold.G, HUDGold.B, 0.54f), 1.f);
    FSlateBrush Selected    = RoundedBrush(FLinearColor::FromSRGBColor(FColor(40, 36, 29, 246)), 7.f, FLinearColor(HUDGold.R, HUDGold.G, HUDGold.B, 0.88f), 1.5f);
    FSlateBrush HeaderBand  = RoundedBrush(FLinearColor::FromSRGBColor(FColor(255, 255, 255, 7)), 0.f, FLinearColor::Transparent, 0.f);
    FSlateBrush FooterBand  = RoundedBrush(FLinearColor::FromSRGBColor(FColor(14, 15, 18, 210)), 0.f, FLinearColor::Transparent, 0.f);
    FSlateBrush GoldPill    = RoundedBrush(FLinearColor::FromSRGBColor(FColor(52, 44, 29, 215)), 4.f, FLinearColor(HUDGold.R, HUDGold.G, HUDGold.B, 0.60f), 1.f);
    FSlateBrush OkPill      = RoundedBrush(FLinearColor::FromSRGBColor(FColor(16, 42, 34, 235)), 4.f, FLinearColor(Success.R, Success.G, Success.B, 0.36f), 1.f);
    FSlateBrush WarnPill    = RoundedBrush(FLinearColor::FromSRGBColor(FColor(48, 37, 18, 232)), 4.f, FLinearColor(Warning.R, Warning.G, Warning.B, 0.42f), 1.f);
    FSlateBrush DangerPill  = RoundedBrush(FLinearColor::FromSRGBColor(FColor(54, 21, 29, 238)), 4.f, FLinearColor(Danger.R, Danger.G, Danger.B, 0.50f), 1.f);
    FSlateBrush MutedPill   = RoundedBrush(FLinearColor::FromSRGBColor(FColor(36, 37, 42, 220)), 4.f, Border, 1.f);
    FSlateBrush KeycapBg    = RoundedBrush(FLinearColor::FromSRGBColor(FColor(24, 20, 14, 238)), 4.f, FLinearColor(HUDGold.R, HUDGold.G, HUDGold.B, 0.52f), 1.f);
    FSlateBrush PillOn      = RoundedBrush(FLinearColor::FromSRGBColor(FColor(16, 48, 38, 245)), 10.f, Success, 1.f);
    FSlateBrush PillOff     = RoundedBrush(FLinearColor::FromSRGBColor(FColor(24, 25, 29, 242)), 10.f, Gray(115), 1.f);
    FSlateBrush Dot         = RoundedBrush(FLinearColor::White, 3.f, FLinearColor::Transparent, 0.f);
    FSlateBrush DotOn       = RoundedBrush(Success, 7.f, Success, 0.f);
    FSlateBrush DotOff      = RoundedBrush(TextSecondary, 7.f, TextSecondary, 0.f);
    FSlateBrush BadgeOver   = RoundedBrush(FLinearColor::FromSRGBColor(FColor(14, 15, 18, 222)), 4.f, Border, 1.f);
    FSlateBrush CoreFrame   = RoundedBrush(FLinearColor::FromSRGBColor(FColor(14, 15, 18, 245)), 6.f, FLinearColor(HUDGold.R, HUDGold.G, HUDGold.B, 0.55f), 1.f);
    FSlateBrush CoreDead    = RoundedBrush(FLinearColor::FromSRGBColor(FColor(24, 14, 16, 245)), 6.f, FLinearColor(Danger.R, Danger.G, Danger.B, 0.65f), 1.f);
    FSlateBrush PipEmpty    = RoundedBrush(Gray(255, 22), 2.f, FLinearColor::Transparent, 0.f);
    FSlateBrush PipGold     = RoundedBrush(HUDGold, 2.f, FLinearColor::Transparent, 0.f);
    FSlateBrush PipDanger   = RoundedBrush(FLinearColor(Danger.R, Danger.G, Danger.B, 0.40f), 2.f, FLinearColor::Transparent, 0.f);

    FButtonStyle Quiet, Secondary, Primary, DangerBtn, TabIdle, TabActive, ChipIdle, ChipActive, ClickCard, SurveyCta;
    FEditableTextBoxStyle Input;

    FPaper()
    {
        auto Make = [](FButtonStyle& Value, const FSlateBrush& N, const FSlateBrush& H, const FSlateBrush& P, const FSlateBrush* D = nullptr)
        {
            Value = ButtonStyle();
            Value.SetNormal(N).SetHovered(H).SetPressed(P).SetNormalPadding(0).SetPressedPadding(0);
            if (D) Value.SetDisabled(*D);
        };
        const FSlateBrush Clear = RoundedBrush(FLinearColor::Transparent, 5.f, FLinearColor::Transparent, 0.f);
        Make(Quiet, Clear, RoundedBrush(Gray(235, 16), 5.f, Border, 1.f), RoundedBrush(Gray(10, 80), 5.f, Border, 1.f));
        Secondary = ColdSteelMarketCard::SecondaryActionStyle();
        Primary = ColdSteelMarketCard::PurchaseStyle();
        const FSlateBrush DangerDis = RoundedBrush(Gray(30, 175), 5.f, FLinearColor(Danger.R, Danger.G, Danger.B, 0.25f), 1.f);
        Make(DangerBtn,
            RoundedBrush(FLinearColor::FromSRGBColor(FColor(84, 28, 39, 236)), 5.f, FLinearColor(Danger.R, Danger.G, Danger.B, 0.78f), 1.2f),
            RoundedBrush(FLinearColor::FromSRGBColor(FColor(108, 34, 48, 246)), 5.f, Danger, 1.4f),
            RoundedBrush(FLinearColor::FromSRGBColor(FColor(62, 20, 29, 246)), 5.f, Danger, 1.4f),
            &DangerDis);
        Make(TabIdle, Clear, RoundedBrush(Gray(255, 13), 5.f, FLinearColor::Transparent, 0.f), RoundedBrush(Gray(255, 22), 5.f, FLinearColor::Transparent, 0.f));
        Make(TabActive, RoundedBrush(Gray(255, 18), 5.f, Border, 1.f), RoundedBrush(Gray(255, 22), 5.f, Border, 1.f), RoundedBrush(Gray(255, 16), 5.f, Border, 1.f));
        Make(ChipIdle,
            RoundedBrush(Gray(255, 9), 4.f, FLinearColor(0.87f, 0.87f, 0.87f, 0.13f), 1.f),
            RoundedBrush(Gray(255, 18), 4.f, FLinearColor(0.87f, 0.87f, 0.87f, 0.30f), 1.f),
            RoundedBrush(Gray(255, 24), 4.f, HUDGoldDim, 1.f));
        Make(ChipActive, GoldPill, GoldPill, GoldPill);
        Make(ClickCard,
            Card,
            RoundedBrush(FLinearColor::FromSRGBColor(FColor(42, 39, 33, 242)), CardRadius, FLinearColor(HUDGold.R, HUDGold.G, HUDGold.B, 0.68f), 1.2f),
            RoundedBrush(FLinearColor::FromSRGBColor(FColor(28, 26, 22, 245)), CardRadius, HUDGold, 1.2f));
        Make(SurveyCta,
            RoundedBrush(FLinearColor::FromSRGBColor(FColor(34, 29, 20, 236)), 5.f, HUDGold, 1.1f),
            RoundedBrush(FLinearColor::FromSRGBColor(FColor(66, 55, 36, 246)), 5.f, HUDGoldLight, 1.3f),
            RoundedBrush(FLinearColor::FromSRGBColor(FColor(28, 24, 16, 246)), 5.f, HUDGold, 1.3f));

        Input = FCoreStyle::Get().GetWidgetStyle<FEditableTextBoxStyle>("NormalEditableTextBox");
        Input.SetBackgroundImageNormal(InsetPlain).SetBackgroundImageHovered(Item).SetBackgroundImageFocused(Revised)
            .SetForegroundColor(TextPrimary).SetPadding(FMargin(10, 5));
    }
};

inline const FPaper& Paper() { static const FPaper Style; return Style; }

struct FArtCache
{
    static constexpr int32 Count = 8;
    TStrongObjectPtr<UTexture2D> Textures[Count];
    bool bLoaded[Count] = {};
    bool bBoundExit = false;

    UTexture2D* Get(int32 Index, const TCHAR* File)
    {
        if (Index < 0 || Index >= Count) return nullptr;
        if (!bBoundExit)
        {
            bBoundExit = true;
            FCoreDelegates::OnEnginePreExit.AddLambda([this]()
            {
                for (auto& Entry : Textures) Entry.Reset();
                FMemory::Memzero(bLoaded);
            });
        }
        if (!bLoaded[Index] || !Textures[Index].IsValid())
        {
            bLoaded[Index] = true;
            Textures[Index].Reset(FImageUtils::ImportFileAsTexture2D(
                FPaths::ProjectContentDir() / TEXT("ColdSteelUI/SiegeWorkshop") / File));
        }
        return Textures[Index].Get();
    }
};

inline FArtCache& ArtCache() { static FArtCache Cache; return Cache; }

inline TSharedRef<SWidget> Line() { return SNew(SBox).HeightOverride(1.f)[Rule(Border)]; }
inline TSharedRef<SWidget> VSep(float H = 16.f) { return SNew(SBox).WidthOverride(1.f).HeightOverride(H)[Rule(Border)]; }

inline TSharedRef<SWidget> Pair(TSharedRef<SWidget> A, TSharedRef<SWidget> B)
{
    return SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)[A]
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(8.f, 0.f, 0.f, 0.f)[B];
}

inline TSharedRef<SWidget> Keycap(const FString& Key)
{
    return SNew(SBorder).BorderImage(&Paper().KeycapBg).Padding(FMargin(5.f, 1.f))
        [MonoLabel(Key, 11.f, HUDGoldLight, true)];
}

inline FSlateBrush EventRampCardBrush(float AvailPct)
{
    // Exact Event Timeline color rule (0% #E5413E Red -> 33% #F1C13F Yellow -> 66% #418BE7 Blue -> 100% #3DC45B Green)
    // paired with Cold Steel dark glass card fills from ColdSteelNpcDialogueTheme (RateRed/Yellow/Blue/Green).
    struct FFillStop { float P; FColor C; };
    static const FFillStop Fills[] = {
        { 0.00f, FColor(48, 21, 25, 238) }, // 0%   Red
        { 0.33f, FColor(48, 38, 19, 238) }, // 33%  Yellow
        { 0.50f, FColor(44, 36, 20, 238) }, // 50%  Warm gold bridge
        { 0.58f, FColor(24, 36, 50, 238) }, // 58%  Sky-blue bridge
        { 0.66f, FColor(19, 35, 53, 238) }, // 66%  Blue
        { 1.00f, FColor(17, 45, 34, 238) }  // 100% Green
    };
    const float P = FMath::Clamp(AvailPct / 100.f, 0.f, 1.f);
    FLinearColor Fill = FLinearColor::FromSRGBColor(Fills[UE_ARRAY_COUNT(Fills) - 1].C);
    for (int32 I = 0; I < UE_ARRAY_COUNT(Fills) - 1; ++I)
    {
        if (P <= Fills[I + 1].P || I == UE_ARRAY_COUNT(Fills) - 2)
        {
            const float Span = Fills[I + 1].P - Fills[I].P;
            const float T = (Span > KINDA_SMALL_NUMBER) ? FMath::Clamp((P - Fills[I].P) / Span, 0.f, 1.f) : 0.f;
            const FColor& A = Fills[I].C;
            const FColor& B = Fills[I + 1].C;
            Fill = FLinearColor::FromSRGBColor(FColor(
                FMath::RoundToInt(FMath::Lerp(float(A.R), float(B.R), T)),
                FMath::RoundToInt(FMath::Lerp(float(A.G), float(B.G), T)),
                FMath::RoundToInt(FMath::Lerp(float(A.B), float(B.B), T)),
                238));
            break;
        }
    }
    const FLinearColor AccentColor = ColdSteelNpcDialogueTheme::SuccessRateTierColor(AvailPct);
    return RoundedBrush(Fill, CardRadius, FLinearColor(AccentColor.R, AccentColor.G, AccentColor.B, 0.78f), 1.2f);
}

inline TSharedRef<SWidget> StatusPill(const FString& Text, const FSlateBrush* Brush, const FLinearColor& Color, bool bShowDot = true)
{
    auto Row = SNew(SHorizontalBox);
    if (bShowDot)
    {
        Row->AddSlot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 6.f, 0.f)
        [
            SNew(SBox).WidthOverride(6.f).HeightOverride(6.f)
            [SNew(SBorder).Padding(0).BorderImage(&Paper().Dot).BorderBackgroundColor(Color)]
        ];
    }
    Row->AddSlot().AutoWidth().VAlign(VAlign_Center)[Label(Text, 12.f, Color, true)];
    return SNew(SBorder).BorderImage(Brush).Padding(FMargin(8.f, 3.f))[Row];
}
}
