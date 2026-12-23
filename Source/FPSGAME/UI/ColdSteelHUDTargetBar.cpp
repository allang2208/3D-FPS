#include "ColdSteelHUDWidget.h"
#include "ColdSteelHUDLayout.h"
#include "ColdSteelUIStyle.h"
#include "../Monsters/MonsterCoreStats.h"
#include "../Monsters/LoadbearerResonator.h"
#include "../WorldGeneration/VillageDefenseSection.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "HAL/PlatformTime.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"

namespace
{
struct FTargetBarVisualSpec
{
    float DisplayRatio = 0.f;
    float GhostRatio = -1.f;
    float ShieldRatio = 0.f;
    float MaxPoints = 0.f;
    float FlashAlpha = 0.f;
    bool bLowHpPulse = false;
    bool bBrokenStripes = false;
    bool bRecoverSweep = false;
    bool bShowFlare = true;
    FLinearColor FillDeep = FLinearColor::Black;
    FLinearColor FillLight = FLinearColor::White;
    FLinearColor GhostDeep = FLinearColor::Transparent;
    FLinearColor GhostLight = FLinearColor::Transparent;
    FLinearColor BorderColor = ColdSteelUI::Border;
};

FLinearColor SRGBHex(const TCHAR* Hex)
{
    return FLinearColor::FromSRGBColor(FColor::FromHex(Hex));
}

float AdaptiveTickStep(float MaxVal)
{
    if (MaxVal <= 1000.f) return 100.f;
    if (MaxVal <= 3000.f) return 250.f;
    if (MaxVal <= 8000.f) return 500.f;
    return 1000.f;
}

void PaintSculptedTargetBar(const FGeometry& Geometry, FSlateWindowElementList& Elements, int32 BaseLayer,
    FVector2D Offset, FVector2D Size, float S, double Now, const FTargetBarVisualSpec& Spec, const FLinearColor& Tint)
{
    if (Size.X <= 2.f || Size.Y <= 2.f) return;

    const float OuterR = FMath::Min(4.f * S, float(Size.Y) * 0.36f);
    const float Inset = FMath::Max(1.f, 1.f * S);
    const float InnerR = FMath::Max(1.f, OuterR - Inset);

    const bool bShielded = Spec.ShieldRatio > 0.001f;

    // Optional soft outer glow for low-HP execute warning, Broken burst window, or active ice-crystal overshield (matching player bottom-left status bar rules)
    if (Spec.bLowHpPulse || Spec.bBrokenStripes || bShielded)
    {
        const float Wave = 0.5f + 0.5f * FMath::Sin(float(Now * (Spec.bBrokenStripes ? 7.0 : 5.4)));
        const FLinearColor GlowCol = Spec.bBrokenStripes
            ? FLinearColor(0.95f, 0.79f, 0.42f, (0.20f + 0.22f * Wave)) * Tint
            : bShielded
            ? FLinearColor(0.37f, 0.78f, 0.92f, 0.26f) * Tint
            : FLinearColor(1.0f, 0.30f, 0.24f, (0.16f + 0.22f * Wave)) * Tint;
        const float Pad = 2.f * S;
        const auto GlowBrush = ColdSteelUI::RoundedBrush(FLinearColor::White, OuterR + Pad * 0.5f, FLinearColor::Transparent, 0.f);
        FSlateDrawElement::MakeBox(Elements, BaseLayer,
            Geometry.ToPaintGeometry(Size + FVector2D(Pad * 2.f), FSlateLayoutTransform(Offset - FVector2D(Pad))),
            &GlowBrush, ESlateDrawEffect::None, GlowCol);
    }

    // Track border + deep recessed dark slot (cyan rim when shielded, matching player bottom-left resource meter)
    const FLinearColor EffectiveBorder = bShielded ? FLinearColor(0.46f, 0.84f, 0.95f, 0.86f) : Spec.BorderColor;
    const auto FrameBrush = ColdSteelUI::RoundedBrush(FLinearColor::White, OuterR, FLinearColor::Transparent, 0.f);
    FSlateDrawElement::MakeBox(Elements, BaseLayer + 1,
        Geometry.ToPaintGeometry(Size, FSlateLayoutTransform(Offset)),
        &FrameBrush, ESlateDrawEffect::None, EffectiveBorder * Tint);

    const FVector2D InnerAt = Offset + FVector2D(Inset);
    const FVector2D InnerSize(FMath::Max(1.f, float(Size.X) - Inset * 2.f), FMath::Max(1.f, float(Size.Y) - Inset * 2.f));
    const auto SlotBrush = ColdSteelUI::RoundedBrush(FLinearColor::White, InnerR, FLinearColor::Transparent, 0.f);
    FSlateDrawElement::MakeBox(Elements, BaseLayer + 2,
        Geometry.ToPaintGeometry(InnerSize, FSlateLayoutTransform(InnerAt)),
        &SlotBrush, ESlateDrawEffect::None, SRGBHex(TEXT("101113FF")) * Tint);

    // Subtle top inner trough shadow
    {
        const float ShadowH = FMath::Min(float(InnerSize.Y) * 0.35f, 3.5f * S);
        TArray<FSlateGradientStop> TopShadow;
        TopShadow.Emplace(FVector2f(0.f, 0.f), FLinearColor(0.f, 0.f, 0.f, 0.52f) * Tint);
        TopShadow.Emplace(FVector2f(0.f, ShadowH), FLinearColor(0.f, 0.f, 0.f, 0.f));
        FSlateDrawElement::MakeGradient(Elements, BaseLayer + 2,
            Geometry.ToPaintGeometry(FVector2D(InnerSize.X, ShadowH), FSlateLayoutTransform(InnerAt)),
            TopShadow, Orient_Horizontal, ESlateDrawEffect::None, FVector4f(InnerR, InnerR, 0.f, 0.f));
    }

    const float Display = FMath::Clamp(Spec.DisplayRatio, 0.f, 1.f);

    // 1. Trailing ghost bar (damage / toughness lag)
    if (Spec.GhostRatio > Display + 0.002f && Spec.GhostLight.A > 0.01f)
    {
        const float GhostW = float(InnerSize.X) * FMath::Clamp(Spec.GhostRatio, 0.f, 1.f);
        if (GhostW > 0.5f)
        {
            TArray<FSlateGradientStop> GhostStops;
            GhostStops.Emplace(FVector2f(0.f, 0.f), Spec.GhostDeep * Tint);
            GhostStops.Emplace(FVector2f(GhostW, 0.f), Spec.GhostLight * Tint);
            FSlateDrawElement::MakeGradient(Elements, BaseLayer + 3,
                Geometry.ToPaintGeometry(FVector2D(GhostW, InnerSize.Y), FSlateLayoutTransform(InnerAt)),
                GhostStops, Orient_Vertical, ESlateDrawEffect::None, FVector4f(InnerR));
        }
    }

    // 2. Sculpted main gradient fill
    const float FillW = float(InnerSize.X) * Display;
    if (FillW > 0.5f)
    {
        const FLinearColor FillBoost = Spec.bBrokenStripes
            ? FLinearColor::LerpUsingHSV(FLinearColor::White, FLinearColor(1.18f, 1.12f, 0.96f, 1.f),
                0.5f + 0.5f * FMath::Sin(float(Now * 7.0)))
            : FLinearColor::White;
        TArray<FSlateGradientStop> FillStops;
        FillStops.Emplace(FVector2f(0.f, 0.f), (Spec.FillDeep * FillBoost) * Tint);
        FillStops.Emplace(FVector2f(FillW, 0.f), (Spec.FillLight * FillBoost) * Tint);
        FSlateDrawElement::MakeGradient(Elements, BaseLayer + 4,
            Geometry.ToPaintGeometry(FVector2D(FillW, InnerSize.Y), FSlateLayoutTransform(InnerAt)),
            FillStops, Orient_Vertical, ESlateDrawEffect::None, FVector4f(InnerR));

        // Upper specular bevel sheen (top 42%)
        const float SheenH = FMath::Max(1.f, float(InnerSize.Y) * 0.42f);
        TArray<FSlateGradientStop> SheenStops;
        SheenStops.Emplace(FVector2f(0.f, 0.f), FLinearColor(1.f, 1.f, 1.f, 0.30f) * Tint);
        SheenStops.Emplace(FVector2f(0.f, SheenH), FLinearColor(1.f, 1.f, 1.f, 0.03f) * Tint);
        FSlateDrawElement::MakeGradient(Elements, BaseLayer + 4,
            Geometry.ToPaintGeometry(FVector2D(FillW, SheenH), FSlateLayoutTransform(InnerAt)),
            SheenStops, Orient_Horizontal, ESlateDrawEffect::None, FVector4f(InnerR, InnerR, 0.f, 0.f));

        // Bottom bevel shade (lower 28%)
        const float ShadeH = FMath::Max(1.f, float(InnerSize.Y) * 0.28f);
        TArray<FSlateGradientStop> ShadeStops;
        ShadeStops.Emplace(FVector2f(0.f, 0.f), FLinearColor(0.f, 0.f, 0.f, 0.f));
        ShadeStops.Emplace(FVector2f(0.f, ShadeH), FLinearColor(0.f, 0.f, 0.f, 0.34f) * Tint);
        FSlateDrawElement::MakeGradient(Elements, BaseLayer + 4,
            Geometry.ToPaintGeometry(FVector2D(FillW, ShadeH), FSlateLayoutTransform(InnerAt + FVector2D(0.f, float(InnerSize.Y) - ShadeH))),
            ShadeStops, Orient_Horizontal, ESlateDrawEffect::None, FVector4f(0.f, 0.f, InnerR, InnerR));

        // Animated scrolling diagonal energy stripes during Broken burst window
        if (Spec.bBrokenStripes && FillW > 4.f)
        {
            const float H = float(InnerSize.Y);
            const float Dx = H * 0.72f;
            const float Spacing = 16.f * S;
            const float Scroll = FMath::Fmod(float(Now * 36.0) * S, Spacing);
            const float XMin = float(InnerAt.X);
            const float XMax = XMin + FillW;
            const float Y0 = float(InnerAt.Y);
            const FLinearColor StripeCol = FLinearColor(1.f, 0.98f, 0.86f, 0.26f) * Tint;
            const float StrokeW = FMath::Max(1.5f, 3.5f * S);
            for (float XStart = XMin - Spacing + Scroll; XStart < XMax + Dx + Spacing; XStart += Spacing)
            {
                const float TMin = FMath::Max(0.f, (XStart - XMax) / FMath::Max(0.1f, Dx));
                const float TMax = FMath::Min(1.f, (XStart - XMin) / FMath::Max(0.1f, Dx));
                if (TMax > TMin + 0.02f)
                {
                    TArray<FVector2D> Seg;
                    Seg.Reserve(2);
                    Seg.Emplace(XStart - TMin * Dx, Y0 + TMin * H);
                    Seg.Emplace(XStart - TMax * Dx, Y0 + TMax * H);
                    FSlateDrawElement::MakeLines(Elements, BaseLayer + 5, Geometry.ToPaintGeometry(), Seg,
                        ESlateDrawEffect::None, StripeCol, true, StrokeW);
                }
            }
        }

        // Sweeping silver sheen during Recovering refill phase
        if (Spec.bRecoverSweep && FillW > 8.f)
        {
            const float SweepPhase = FMath::Fmod(float(Now * 0.56), 1.f);
            const float SweepHalf = FMath::Clamp(FillW * 0.16f, 8.f * S, 26.f * S);
            const float SweepCenter = FillW * (SweepPhase * 1.35f - 0.18f);
            const float LeftX = FMath::Max(0.f, SweepCenter - SweepHalf);
            const float RightX = FMath::Min(FillW, SweepCenter + SweepHalf);
            const float SweepW = RightX - LeftX;
            if (SweepW > 2.f)
            {
                TArray<FSlateGradientStop> SweepStops;
                SweepStops.Emplace(FVector2f(0.f, 0.f), FLinearColor(1.f, 1.f, 1.f, 0.f));
                SweepStops.Emplace(FVector2f(SweepW * 0.5f, 0.f), FLinearColor(1.f, 1.f, 1.f, 0.34f) * Tint);
                SweepStops.Emplace(FVector2f(SweepW, 0.f), FLinearColor(1.f, 1.f, 1.f, 0.f));
                FSlateDrawElement::MakeGradient(Elements, BaseLayer + 5,
                    Geometry.ToPaintGeometry(FVector2D(SweepW, InnerSize.Y), FSlateLayoutTransform(InnerAt + FVector2D(LeftX, 0.f))),
                    SweepStops, Orient_Vertical, ESlateDrawEffect::None, FVector4f(0.f));
            }
        }

        // Right-edge hot specular flare line
        if (Spec.bShowFlare && Display > 0.015f && Display < 0.998f)
        {
            const float FlareW = FMath::Min(FillW, 3.2f * S);
            TArray<FSlateGradientStop> FlareStops;
            FlareStops.Emplace(FVector2f(0.f, 0.f), FLinearColor(1.f, 0.96f, 0.90f, 0.f));
            FlareStops.Emplace(FVector2f(FlareW, 0.f), FLinearColor(1.f, 0.96f, 0.91f, 0.90f) * Tint);
            FSlateDrawElement::MakeGradient(Elements, BaseLayer + 5,
                Geometry.ToPaintGeometry(FVector2D(FlareW, InnerSize.Y), FSlateLayoutTransform(InnerAt + FVector2D(FillW - FlareW, 0.f))),
                FlareStops, Orient_Vertical, ESlateDrawEffect::None, FVector4f(0.f));
        }
    }

    // 2.5. Non-occluding ice-crystal overshield bar along top rim of the health track (exact mirror of Player bottom-left ColdSteelResourceMeter!)
    if (bShielded)
    {
        const float ClampedShield = FMath::Clamp(Spec.ShieldRatio, 0.f, 1.f);
        const float ShieldW = FMath::Max(FMath::Min(float(InnerSize.X), 10.f * S), float(InnerSize.X) * ClampedShield);
        const float ShieldH = FMath::Clamp(float(InnerSize.Y) * 0.30f, 3.f * S, 4.5f * S);
        TArray<FSlateGradientStop> ShieldStops;
        ShieldStops.Emplace(FVector2f(0.f, 0.f), FLinearColor(0.33f, 0.73f, 0.88f, 0.94f) * Tint);
        ShieldStops.Emplace(FVector2f(ShieldW, 0.f), FLinearColor(0.71f, 0.95f, 1.f, 0.98f) * Tint);
        FSlateDrawElement::MakeGradient(Elements, BaseLayer + 5,
            Geometry.ToPaintGeometry(FVector2D(ShieldW, ShieldH), FSlateLayoutTransform(InnerAt)),
            ShieldStops, Orient_Vertical, ESlateDrawEffect::None, FVector4f(InnerR, InnerR, 1.f, 1.f));
    }

    // 3. Adaptive pacing tick marks (major every 5th step)
    if (Spec.MaxPoints > 100.f)
    {
        const float Step = AdaptiveTickStep(Spec.MaxPoints);
        const FSlateBrush* WhiteBrush = FCoreStyle::Get().GetBrush(TEXT("WhiteBrush"));
        const float TickW = FMath::Max(1.f, 1.f * S);
        int32 Index = 1;
        for (float V = Step; V < Spec.MaxPoints - 0.5f; V += Step, ++Index)
        {
            const float Ratio = V / Spec.MaxPoints;
            const bool bMajor = (Index % 5) == 0;
            const FLinearColor TickCol = FLinearColor(1.f, 1.f, 1.f, bMajor ? 0.30f : 0.14f) * Tint;
            FSlateDrawElement::MakeBox(Elements, BaseLayer + 6,
                Geometry.ToPaintGeometry(FVector2D(TickW, InnerSize.Y), FSlateLayoutTransform(InnerAt + FVector2D(float(InnerSize.X) * Ratio, 0.f))),
                WhiteBrush, ESlateDrawEffect::None, TickCol);
        }
    }

    // 4. Short warm hit flash overlay
    if (Spec.FlashAlpha > 0.01f)
    {
        FSlateDrawElement::MakeBox(Elements, BaseLayer + 7,
            Geometry.ToPaintGeometry(InnerSize, FSlateLayoutTransform(InnerAt)),
            &SlotBrush, ESlateDrawEffect::None, FLinearColor(1.f, 0.97f, 0.92f, Spec.FlashAlpha * 0.58f) * Tint);
    }
}

void PaintCornerArcs(const FGeometry& Geometry, FSlateWindowElementList& Elements, int32 Layer,
    FVector2D Origin, float Width, float Height, float S, const FLinearColor& Color, float Thickness, float Leg = 6.f)
{
    constexpr float Radius = ColdSteelUI::PanelRadius;
    constexpr float Inset = 0.75f;
    for (int32 X : {0, 1})
    {
        for (int32 Y : {0, 1})
        {
            TArray<FVector2D> Points;
            Points.Reserve(11);
            auto AddPt = [&](FVector2D P)
            {
                if (X) P.X = Width - P.X;
                if (Y) P.Y = Height - P.Y;
                Points.Add(Origin + P * S);
            };
            AddPt(FVector2D(Radius + Leg, Inset));
            for (int32 I = 0; I <= 8; ++I)
            {
                const float Angle = -PI * 0.5f - I * (PI * 0.5f / 8.f);
                AddPt(FVector2D(Radius + (Radius - Inset) * FMath::Cos(Angle), Radius + (Radius - Inset) * FMath::Sin(Angle)));
            }
            AddPt(FVector2D(Inset, Radius + Leg));
            FSlateDrawElement::MakeLines(Elements, Layer, Geometry.ToPaintGeometry(), Points,
                ESlateDrawEffect::None, Color, true, Thickness * S);
        }
    }
}

FString BuildDamageSplitSuffix(const FMonsterHitFeedback& Feedback)
{
    if (!Feedback.DamageResult.bResolved) return FString();
    const auto& App = Feedback.DamageResult.Applied;
    const double Phys = App.BasePhysical + App.AddedPhysical;
    const double Mag = App.BaseMagic + App.AddedMagic;
    if (Phys >= 0.5 && Mag >= 0.5)
    {
        return FString::Printf(TEXT(" (物%.0f·魔%.0f)"), Phys, Mag);
    }
    if (Feedback.DamageResult.HasAdditional() && App.Base() >= 0.5 && App.Additional() >= 0.5)
    {
        return FString::Printf(TEXT(" (基%.0f·附%.0f)"), App.Base(), App.Additional());
    }
    return FString();
}
}

int32 UColdSteelHUDWidget::PaintTargetHUD(const FGeometry& Geometry, FSlateWindowElementList& Elements,
    int32 Layer, const FWidgetStyle& Style, const FMonsterHitFeedback& Feedback) const
{
    const float S = 1.f / ColdSteelUI::PixelScale(this);
    const FVector2D View = Geometry.GetLocalSize();
    const float ViewW = float(View.X) / S;
    const FColdSteelHUDLayout Layout(ViewW);
    const double Now = FPlatformTime::Seconds();

    const bool bMatchingTarget = HUDDisplayTarget == Feedback.Target;
    const bool bMatchingMeters = HUDMeterTarget == Feedback.Target;
    const bool bResonator = Feedback.Target.IsValid() && Feedback.Target->IsA<ALoadbearerResonator>();
    const bool bFriendly = Feedback.bFriendly;
    const bool bPreview = Feedback.bAimPreview;
    const bool bHasRank = !bFriendly && bMatchingTarget && bHUDTargetHasRank;
    const EMonsterRank Rank = bHasRank ? static_cast<EMonsterRank>(HUDTargetRank) : EMonsterRank::Normal;
    const bool bBoss = bHasRank && Rank == EMonsterRank::Boss;
    const bool bLord = bHasRank && Rank == EMonsterRank::Lord;
    const bool bElite = bHasRank && Rank == EMonsterRank::Elite;
    const bool bHasToughness = Feedback.ToughnessThreshold > 0.f;
    const bool bBroken = bHasToughness && Feedback.ToughnessPhase == EMonsterToughnessPhase::Broken;
    const bool bRecovering = bHasToughness && Feedback.ToughnessPhase == EMonsterToughnessPhase::Recovering;
    const bool bLegacyTough = bHasToughness && Feedback.ToughnessPhase == EMonsterToughnessPhase::Legacy;

    const float BaseCardWidth = bBoss ? 476.f : 440.f;
    const float CardWidth = FMath::Max(1.f, FMath::Min(BaseCardWidth, ViewW - 24.f));
    const float PadX = 14.f;
    const float ContentW = FMath::Max(1.f, CardWidth - PadX * 2.f);
    const bool bInline = CardWidth >= 340.f;

    const float HpTrackH = bBoss ? 16.f : 14.f;
    const float ToughTrackH = bBoss ? 11.f : 10.f;
    const float Row1H = 21.f;
    const float HpRowH = bInline ? (HpTrackH + 4.f) : (HpTrackH + 18.f);
    const float ToughRowH = bInline ? (ToughTrackH + 4.f) : (ToughTrackH + 18.f);
    const float TopPad = 9.f;
    const float BottomPad = 10.f;
    const float Row1ToHpGap = 6.f;
    const float HpToToughGap = 5.f;
    const float HpRowTop = TopPad + Row1H + Row1ToHpGap;
    const float ToughRowTop = HpRowTop + HpRowH + HpToToughGap;
    const float CardHeight = (bHasToughness ? (ToughRowTop + ToughRowH) : (HpRowTop + HpRowH)) + BottomPad;

    const FVector2D At((View.X - CardWidth * S) * 0.5f, Layout.TargetTop * S);
    const auto Measure = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
    const auto NameFont = ColdSteelUI::TextFont(14.f * 0.75f * S, true);
    const auto BadgeFont = ColdSteelUI::TextFont(11.f * 0.75f * S, true);
    const auto LabelFont = ColdSteelUI::TextFont(12.f * 0.75f * S);
    const auto NumberFont = ColdSteelUI::NumberFont(12.f * 0.75f * S, true);
    const auto DamageFont = ColdSteelUI::NumberFont(14.f * 0.75f * S, true);
    const auto SplitFont = ColdSteelUI::TextFont(11.f * 0.75f * S);

    auto Tint = [&](FLinearColor Color)
    {
        Color *= Style.GetColorAndOpacityTint();
        Color.A *= Feedback.Opacity;
        return Color;
    };
    auto Fit = [&](const FString& Value, const FSlateFontInfo& Font, float AvailablePx)
    {
        return ColdSteelUI::Ellipsize(Value, Font, FMath::Max(1.f, AvailablePx) * S, *Measure);
    };
    auto PaintBox = [&](int32 DrawLayer, FVector2D Origin, FVector2D Size, const FLinearColor& Fill,
        float Radius = 0.f, const FLinearColor& Edge = FLinearColor::Transparent, float EdgeW = 1.f)
    {
        const auto Brush = ColdSteelUI::RoundedBrush(FLinearColor::White, Radius * S, Tint(Edge), Edge.A > 0.f ? EdgeW * S : 0.f);
        FSlateDrawElement::MakeBox(Elements, DrawLayer,
            Geometry.ToPaintGeometry(Size * S, FSlateLayoutTransform(Origin)),
            &Brush, ESlateDrawEffect::None, Tint(Fill));
    };
    auto PaintText = [&](int32 DrawLayer, const FString& Value, FVector2D PosPx, float BoxW,
        const FSlateFontInfo& Font, const FLinearColor& Color)
    {
        FSlateDrawElement::MakeText(Elements, DrawLayer,
            Geometry.ToPaintGeometry(FVector2D(FMath::Max(1.f, BoxW), 24.f) * S, FSlateLayoutTransform(At + PosPx * S)),
            Value, Font, ESlateDrawEffect::None, Tint(Color));
    };

    // ── 1. Main Card Backdrop & Border ──────────────────────────────────────────────
    const FLinearColor PanelFill = bPreview
        ? FLinearColor::FromSRGBColor(FColor(24, 26, 30, 210))
        : ColdSteelUI::GlassTint;
    const FLinearColor PanelBorder = bPreview
        ? (bResonator ? FLinearColor::FromSRGBColor(FColor(96, 226, 206, 132)) : FLinearColor::FromSRGBColor(FColor(159, 197, 216, 74)))
        : bFriendly ? FLinearColor::FromSRGBColor(FColor(104, 213, 173, 94))
        : bResonator ? FLinearColor::FromSRGBColor(FColor(78, 232, 208, 165))
        : bBroken ? FLinearColor::FromSRGBColor(FColor(232, 211, 154, 152))
        : bBoss ? FLinearColor::FromSRGBColor(FColor(199, 170, 112, 136))
        : bLord ? FLinearColor::FromSRGBColor(FColor(199, 170, 112, 112))
        : ColdSteelUI::Border;
    PaintBox(Layer + 1, At, FVector2D(CardWidth, CardHeight), PanelFill, ColdSteelUI::PanelRadius, PanelBorder, 1.f);

    // Boss top central bright gold hairline
    if (bBoss && !bPreview)
    {
        const float InsetX = CardWidth * 0.16f;
        const float LineW = CardWidth - InsetX * 2.f;
        TArray<FSlateGradientStop> GoldLine;
        GoldLine.Emplace(FVector2f(0.f, 0.f), FLinearColor(0.91f, 0.83f, 0.60f, 0.f));
        GoldLine.Emplace(FVector2f(LineW * S * 0.5f, 0.f), Tint(ColdSteelUI::HUDGoldLight));
        GoldLine.Emplace(FVector2f(LineW * S, 0.f), FLinearColor(0.91f, 0.83f, 0.60f, 0.f));
        FSlateDrawElement::MakeGradient(Elements, Layer + 2,
            Geometry.ToPaintGeometry(FVector2D(LineW, 1.5f) * S, FSlateLayoutTransform(At + FVector2D(InsetX, 0.f) * S)),
            GoldLine, Orient_Vertical, ESlateDrawEffect::None, FVector4f(0.f));
    }

    // ── 2. Row 1: Rank/Faction Badge + Name + Level | Right Combat/Aim Readout ─────
    float RightUsedW = 0.f;
    if (bPreview)
    {
        const FString AimLabel = Feedback.DistanceMeters >= 0.5f
            ? FString::Printf(TEXT("◎ 预瞄 · %.0fm"), Feedback.DistanceMeters)
            : TEXT("◎ 预瞄");
        const float TextW = float(Measure->Measure(AimLabel, BadgeFont).X) / S;
        const float PillW = TextW + 12.f;
        const float PillX = CardWidth - PadX - PillW;
        PaintBox(Layer + 3, At + FVector2D(PillX, TopPad + 1.f) * S, FVector2D(PillW, 18.f),
            FLinearColor::FromSRGBColor(FColor(45, 62, 74, 130)), 4.f,
            FLinearColor::FromSRGBColor(FColor(143, 212, 240, 92)), 1.f);
        PaintText(Layer + 5, AimLabel, FVector2D(PillX + 6.f, TopPad + 3.f), TextW + 4.f,
            BadgeFont, FLinearColor::FromSRGBColor(FColor(159, 197, 216, 255)));
        RightUsedW = PillW + 8.f;
    }
    else if (Feedback.bKilled)
    {
        const FString KillText = bResonator ? TEXT("✦ 已击碎打断") : TEXT("✦ 击杀");
        const float TextW = float(Measure->Measure(KillText, DamageFont).X) / S;
        PaintText(Layer + 5, KillText, FVector2D(CardWidth - PadX - TextW, TopPad + 1.f), TextW + 4.f,
            DamageFont, bResonator ? FLinearColor::FromSRGBColor(FColor(114, 245, 224, 255)) : ColdSteelUI::Success);
        RightUsedW = TextW + 8.f;
    }
    else if (Feedback.Damage > 0.f)
    {
        const bool bCrit = Feedback.DamageResult.bResolved && Feedback.DamageResult.bCritical;
        const FString MainDmg = bCrit
            ? FString::Printf(TEXT("✦ 暴击 -%.0f"), Feedback.Damage)
            : FString::Printf(TEXT("-%.0f"), Feedback.Damage);
        const FString SplitSuffix = bInline ? BuildDamageSplitSuffix(Feedback) : FString();
        const float MainW = float(Measure->Measure(MainDmg, DamageFont).X) / S;
        const float SplitW = SplitSuffix.IsEmpty() ? 0.f : float(Measure->Measure(SplitSuffix, SplitFont).X) / S;
        const float TotalRightW = MainW + SplitW;
        const float StartX = CardWidth - PadX - TotalRightW;
        PaintText(Layer + 5, MainDmg, FVector2D(StartX, TopPad + 1.f), MainW + 4.f,
            DamageFont, bCrit ? ColdSteelUI::DamageCritical : ColdSteelUI::Danger);
        if (!SplitSuffix.IsEmpty())
        {
            PaintText(Layer + 5, SplitSuffix, FVector2D(StartX + MainW, TopPad + 3.5f), SplitW + 4.f,
                SplitFont, ColdSteelUI::TextSecondary);
        }
        RightUsedW = TotalRightW + 8.f;
    }
    else if (bFriendly && Feedback.MaxHealth > 0.f)
    {
        const FString FriendlyRight = !Feedback.FriendlyActivity.IsEmpty()
            ? Feedback.FriendlyActivity.ToString()
            : FString::Printf(TEXT("完好度 %.0f%%"), FMath::Clamp(Feedback.Health / Feedback.MaxHealth * 100.f, 0.f, 100.f));
        const float TextW = float(Measure->Measure(FriendlyRight, LabelFont).X) / S;
        PaintText(Layer + 5, FriendlyRight, FVector2D(CardWidth - PadX - TextW, TopPad + 2.5f), TextW + 4.f,
            LabelFont, ColdSteelUI::Success);
        RightUsedW = TextW + 8.f;
    }

    float CursorX = PadX;
    auto DrawBadge = [&](const FString& Text, const FLinearColor& Bg, const FLinearColor& Edge, const FLinearColor& TextCol)
    {
        const float TextW = float(Measure->Measure(Text, BadgeFont).X) / S;
        const float BadgeW = TextW + 10.f;
        PaintBox(Layer + 3, At + FVector2D(CursorX, TopPad + 1.f) * S, FVector2D(BadgeW, 18.f), Bg, 4.f, Edge, 1.f);
        PaintText(Layer + 5, Text, FVector2D(CursorX + 5.f, TopPad + 3.f), TextW + 4.f, BadgeFont, TextCol);
        CursorX += BadgeW + 6.f;
    };
    if (bFriendly)
    {
        DrawBadge(TEXT("友方"), SRGBHex(TEXT("182D27FF")), FLinearColor::FromSRGBColor(FColor(104, 213, 173, 155)), ColdSteelUI::Success);
    }
    else if (bResonator)
    {
        DrawBadge(TEXT("◈ 击碎打断"), SRGBHex(TEXT("133032FF")), FLinearColor::FromSRGBColor(FColor(86, 236, 212, 195)), SRGBHex(TEXT("96FFF0FF")));
    }
    else if (bBoss)
    {
        DrawBadge(TEXT("✦ 首领"), SRGBHex(TEXT("3B1B1FFF")), FLinearColor::FromSRGBColor(FColor(255, 107, 107, 210)), SRGBHex(TEXT("FFD89AFF")));
    }
    else if (bLord)
    {
        DrawBadge(TEXT("✦ 领主"), SRGBHex(TEXT("3A2F1AFF")), FLinearColor::FromSRGBColor(FColor(232, 211, 154, 210)), SRGBHex(TEXT("F5D57AFF")));
    }
    else if (bElite)
    {
        DrawBadge(TEXT("精英"), SRGBHex(TEXT("2A2720FF")), FLinearColor::FromSRGBColor(FColor(199, 170, 112, 170)), ColdSteelUI::HUDGoldLight);
    }

    const FString LevelText = (bMatchingTarget && !bFriendly && !HUDTargetLevel.IsEmpty()) ? HUDTargetLevel : FString();
    const float LevelW = LevelText.IsEmpty() ? 0.f : (float(Measure->Measure(LevelText, LabelFont).X) / S + 6.f);
    const float NameMaxW = FMath::Max(24.f, CardWidth - PadX - RightUsedW - CursorX - LevelW);
    const FString FittedName = Fit(Feedback.Name.ToString(), NameFont, NameMaxW);
    const float NameActualW = float(Measure->Measure(FittedName, NameFont).X) / S;
    const FLinearColor NameCol = Feedback.bKilled
        ? ColdSteelUI::Success
        : bPreview ? FLinearColor::FromSRGBColor(FColor(221, 228, 236, 255))
        : FLinearColor::FromSRGBColor(FColor(242, 242, 242, 255));
    PaintText(Layer + 5, FittedName, FVector2D(CursorX, TopPad + 0.5f), NameMaxW, NameFont, NameCol);
    if (!LevelText.IsEmpty())
    {
        PaintText(Layer + 5, LevelText, FVector2D(CursorX + NameActualW + 6.f, TopPad + 2.5f), LevelW,
            LabelFont, ColdSteelUI::TextTertiary);
    }

    // ── 3. Row 2: Thick Sculpted Health Track (or Friendly Status Line) ─────────────
    const float ValueColW = FMath::Min(98.f, FMath::Max(1.f, ContentW - 140.f));
    const float LabelColW = 36.f;
    const float TrackX = bInline ? (PadX + LabelColW) : PadX;
    const float TrackW = bInline ? FMath::Max(16.f, ContentW - LabelColW - ValueColW - 10.f) : ContentW;

    auto PaintResourceRow = [&](float RowY, float TrackH, const FString& Label, const FLinearColor& LabelCol,
        const FString& ValueStr, const FLinearColor& ValueCol, const FTargetBarVisualSpec& BarSpec)
    {
        const float TextY = bInline ? (RowY + (TrackH - 12.f) * 0.5f) : RowY;
        PaintText(Layer + 5, Label, FVector2D(PadX, TextY), LabelColW, LabelFont, LabelCol);
        const FString FittedVal = Fit(ValueStr, NumberFont, bInline ? ValueColW : (ContentW - LabelColW));
        const float ValW = float(Measure->Measure(FittedVal, NumberFont).X) / S;
        PaintText(Layer + 5, FittedVal, FVector2D(CardWidth - PadX - ValW, TextY), ValW + 4.f, NumberFont, ValueCol);
        const float BarY = bInline ? (RowY + 2.f) : (RowY + 16.f);
        PaintSculptedTargetBar(Geometry, Elements, Layer + 2, At + FVector2D(TrackX, BarY) * S,
            FVector2D(TrackW, TrackH) * S, S, Now, BarSpec, Tint(FLinearColor::White));
    };

    if (Feedback.MaxHealth <= 0.f && !Feedback.FriendlyActivity.IsEmpty())
    {
        PaintText(Layer + 5, TEXT("状态"), FVector2D(PadX, HpRowTop + 2.f), LabelColW, LabelFont, ColdSteelUI::TextSecondary);
        const FString ActStr = Fit(Feedback.FriendlyActivity.ToString(), LabelFont, ContentW - LabelColW);
        const float ActW = float(Measure->Measure(ActStr, LabelFont).X) / S;
        PaintText(Layer + 5, ActStr, FVector2D(CardWidth - PadX - ActW, HpRowTop + 2.f), ActW + 4.f,
            LabelFont, ColdSteelUI::TextPrimary);
    }
    else
    {
        const float RawHpRatio = FMath::Clamp(Feedback.Health / FMath::Max(1.f, Feedback.MaxHealth), 0.f, 1.f);
        const float DisplayHpRatio = bMatchingMeters ? HUDTargetHealthTransition.ValueAt(Now) : RawHpRatio;
        const float GhostHpRatio = (!bPreview && bMatchingMeters) ? HUDTargetHealthGhost.ValueAt(Now) : -1.f;
        const float RawShieldRatio = (Feedback.Shield > 0.f && Feedback.MaxHealth > 0.f)
            ? FMath::Clamp(Feedback.Shield / Feedback.MaxHealth, 0.f, 1.f)
            : 0.f;
        const float DisplayShieldRatio = bMatchingMeters ? HUDTargetShieldTransition.ValueAt(Now) : RawShieldRatio;
        const bool bLowHp = !bFriendly && !bPreview && Feedback.Health > 0.f && RawHpRatio <= 0.25f;
        const bool bCritHit = Feedback.DamageResult.bResolved && Feedback.DamageResult.bCritical;

        FTargetBarVisualSpec HpSpec;
        HpSpec.DisplayRatio = DisplayHpRatio;
        HpSpec.GhostRatio = GhostHpRatio;
        HpSpec.ShieldRatio = DisplayShieldRatio;
        HpSpec.MaxPoints = Feedback.MaxHealth;
        HpSpec.FlashAlpha = (!bPreview && bMatchingMeters)
            ? FMath::Clamp(1.f - float((Now - HUDTargetHealthFlashAt) / 0.16), 0.f, 1.f)
            : 0.f;
        HpSpec.bLowHpPulse = bLowHp;
        HpSpec.bShowFlare = !bPreview;
        if (bFriendly)
        {
            HpSpec.FillDeep = SRGBHex(TEXT("2B5E4FFF"));
            HpSpec.FillLight = ColdSteelUI::Success;
            HpSpec.BorderColor = FLinearColor::FromSRGBColor(FColor(104, 213, 173, 92));
        }
        else if (bResonator)
        {
            HpSpec.FillDeep = SRGBHex(TEXT("185F5CFF"));
            HpSpec.FillLight = SRGBHex(TEXT("45F0D6FF"));
            HpSpec.BorderColor = FLinearColor::FromSRGBColor(FColor(92, 232, 210, 130));
        }
        else if (bPreview)
        {
            HpSpec.FillDeep = SRGBHex(TEXT("5C2F36FF"));
            HpSpec.FillLight = SRGBHex(TEXT("AE606BFF"));
            HpSpec.BorderColor = FLinearColor::FromSRGBColor(FColor(190, 200, 212, 60));
        }
        else if (bBoss)
        {
            HpSpec.FillDeep = SRGBHex(TEXT("6B232CFF"));
            HpSpec.FillLight = SRGBHex(TEXT("D95563FF"));
            HpSpec.BorderColor = bLowHp ? ColdSteelUI::Danger : FLinearColor::FromSRGBColor(FColor(222, 222, 222, 62));
        }
        else
        {
            HpSpec.FillDeep = SRGBHex(TEXT("6A3038FF"));
            HpSpec.FillLight = SRGBHex(TEXT("C96A76FF"));
            HpSpec.BorderColor = bLowHp ? ColdSteelUI::Danger : FLinearColor::FromSRGBColor(FColor(222, 222, 222, 58));
        }
        HpSpec.GhostDeep = bCritHit ? FLinearColor(1.f, 0.30f, 0.24f, 0.92f) : FLinearColor(0.89f, 0.44f, 0.46f, 0.86f);
        HpSpec.GhostLight = bCritHit ? FLinearColor(1.f, 0.88f, 0.72f, 0.96f) : FLinearColor(1.f, 0.83f, 0.77f, 0.94f);

        const FString HpLabel = (bFriendly && FocusedDefense.IsValid()) ? TEXT("耐久") : TEXT("生命");
        const int32 DispHp = Feedback.Health > 0.f ? FMath::Max(1, FMath::CeilToInt(Feedback.Health)) : 0;
        const FString HpVal = FString::Printf(TEXT("%d / %.0f"), DispHp, Feedback.MaxHealth);
        const FLinearColor HpValCol = bLowHp ? ColdSteelUI::Danger
            : bPreview ? FLinearColor::FromSRGBColor(FColor(207, 215, 224, 255))
            : FLinearColor::FromSRGBColor(FColor(239, 239, 239, 255));
        if (Feedback.Shield > 0.5f && bInline)
        {
            // Player bottom-left rule: crisp cyan "+N 盾" pill badge tucked right beside the HP readout!
            const FString ShieldStr = FString::Printf(TEXT("+%.0f 盾"), Feedback.Shield);
            const float ShieldTextW = float(Measure->Measure(ShieldStr, BadgeFont).X) / S;
            const float ShieldPillW = ShieldTextW + 10.f;
            const float HpValW = float(Measure->Measure(HpVal, NumberFont).X) / S;
            const float RightTotalW = HpValW + 5.f + ShieldPillW;
            const float AdjustedTrackW = FMath::Max(16.f, ContentW - LabelColW - RightTotalW - 10.f);
            const float TextY = HpRowTop + (HpTrackH - 12.f) * 0.5f;
            PaintText(Layer + 5, HpLabel, FVector2D(PadX, TextY), LabelColW, LabelFont, ColdSteelUI::TextSecondary);
            const float ShieldPillX = CardWidth - PadX - ShieldPillW;
            PaintBox(Layer + 3, At + FVector2D(ShieldPillX, HpRowTop + 1.f) * S, FVector2D(ShieldPillW, HpTrackH + 2.f),
                FLinearColor::FromSRGBColor(FColor(34, 74, 94, 175)), 4.f,
                FLinearColor::FromSRGBColor(FColor(118, 214, 242, 145)), 1.f);
            PaintText(Layer + 5, ShieldStr, FVector2D(ShieldPillX + 5.f, TextY + 1.f), ShieldTextW + 4.f,
                BadgeFont, FLinearColor::FromSRGBColor(FColor(139, 228, 255, 255)));
            PaintText(Layer + 5, HpVal, FVector2D(ShieldPillX - 5.f - HpValW, TextY), HpValW + 4.f, NumberFont, HpValCol);
            PaintSculptedTargetBar(Geometry, Elements, Layer + 2, At + FVector2D(TrackX, HpRowTop + 2.f) * S,
                FVector2D(AdjustedTrackW, HpTrackH) * S, S, Now, HpSpec, Tint(FLinearColor::White));
        }
        else
        {
            PaintResourceRow(HpRowTop, HpTrackH, HpLabel, ColdSteelUI::TextSecondary, HpVal, HpValCol, HpSpec);
        }
    }

    // ── 4. Row 3: Thick Sculpted Toughness / Poise Track (4-State Semantics) ────────
    if (bHasToughness)
    {
        float RawToughRatio = 0.f;
        if (bBroken)
        {
            const float BrokenDur = Feedback.ToughnessPhaseDuration > 0.01f ? Feedback.ToughnessPhaseDuration : 3.f;
            RawToughRatio = FMath::Clamp(Feedback.ToughnessPhaseRemaining / BrokenDur, 0.f, 1.f);
        }
        else
        {
            RawToughRatio = FMath::Clamp(Feedback.Toughness / FMath::Max(1.f, Feedback.ToughnessThreshold), 0.f, 1.f);
        }
        const float DisplayToughRatio = bMatchingMeters ? HUDTargetToughnessTransition.ValueAt(Now) : RawToughRatio;
        const float GhostToughRatio = (!bPreview && bMatchingMeters && Feedback.ToughnessPhase == EMonsterToughnessPhase::Guarded)
            ? HUDTargetToughnessGhost.ValueAt(Now) : -1.f;

        FTargetBarVisualSpec TSpec;
        TSpec.DisplayRatio = bBroken ? FMath::Max(0.06f, DisplayToughRatio) : DisplayToughRatio;
        TSpec.GhostRatio = GhostToughRatio;
        TSpec.FlashAlpha = (!bPreview && bMatchingMeters)
            ? FMath::Clamp(1.f - float((Now - HUDTargetToughnessFlashAt) / 0.18), 0.f, 1.f)
            : 0.f;
        TSpec.bBrokenStripes = bBroken;
        TSpec.bRecoverSweep = bRecovering;
        TSpec.bShowFlare = !bPreview && !bBroken;
        TSpec.GhostDeep = FLinearColor(0.69f, 0.64f, 0.89f, 0.74f);
        TSpec.GhostLight = FLinearColor(0.92f, 0.89f, 1.f, 0.92f);

        FString TLabel = TEXT("韧性");
        FLinearColor TLabelCol = ColdSteelUI::TextSecondary;
        FString TVal = FString::Printf(TEXT("%.0f / %.0f"), Feedback.Toughness, Feedback.ToughnessThreshold);
        FLinearColor TValCol = bPreview ? FLinearColor::FromSRGBColor(FColor(207, 215, 224, 255))
            : FLinearColor::FromSRGBColor(FColor(232, 232, 232, 255));

        if (bBroken)
        {
            TLabel = TEXT("破韧");
            TLabelCol = SRGBHex(TEXT("F5D57AFF"));
            TVal = FString::Printf(TEXT("易伤 · %.1fs"), FMath::Max(0.f, Feedback.ToughnessPhaseRemaining));
            TValCol = SRGBHex(TEXT("F5D57AFF"));
            TSpec.FillDeep = SRGBHex(TEXT("9C6218FF"));
            TSpec.FillLight = SRGBHex(TEXT("F5D57AFF"));
            TSpec.BorderColor = ColdSteelUI::HUDGoldLight;
        }
        else if (bRecovering)
        {
            TLabel = TEXT("回韧");
            TLabelCol = SRGBHex(TEXT("C4CBE0FF"));
            TVal = FString::Printf(TEXT("恢复 · %.1fs"), FMath::Max(0.f, Feedback.ToughnessPhaseRemaining));
            TValCol = SRGBHex(TEXT("C4CBE0FF"));
            TSpec.FillDeep = SRGBHex(TEXT("50535EFF"));
            TSpec.FillLight = SRGBHex(TEXT("B9C0D4FF"));
            TSpec.BorderColor = FLinearColor::FromSRGBColor(FColor(185, 192, 212, 92));
        }
        else if (bLegacyTough)
        {
            TLabel = TEXT("硬直");
            TSpec.FillDeep = SRGBHex(TEXT("474A54FF"));
            TSpec.FillLight = SRGBHex(TEXT("B4A8D8FF"));
            TSpec.BorderColor = FLinearColor::FromSRGBColor(FColor(222, 222, 222, 54));
        }
        else
        {
            TSpec.FillDeep = SRGBHex(TEXT("4E4370FF"));
            TSpec.FillLight = SRGBHex(TEXT("A697D6FF"));
            TSpec.BorderColor = FLinearColor::FromSRGBColor(FColor(222, 222, 222, 58));
        }

        PaintResourceRow(ToughRowTop, ToughTrackH, TLabel, TLabelCol, TVal, TValCol, TSpec);
    }

    // ── 5. Main Card Rounded Corner Arcs ────────────────────────────────────────────
    const FLinearColor CornerColor = bPreview
        ? (bResonator ? FLinearColor::FromSRGBColor(FColor(96, 226, 206, 175)) : FLinearColor::FromSRGBColor(FColor(159, 197, 216, 145)))
        : bFriendly ? ColdSteelUI::Success
        : bResonator ? FLinearColor::FromSRGBColor(FColor(78, 236, 212, 220))
        : (bBoss || bBroken) ? ColdSteelUI::HUDGoldLight
        : ColdSteelUI::HUDGold;
    PaintCornerArcs(Geometry, Elements, Layer + 10, At, CardWidth, CardHeight, S,
        Tint(CornerColor), bBoss ? 1.6f : (bPreview ? 1.15f : 1.35f), bBoss ? 8.f : 6.f);

    // ── 6. Detached Single-Row Horizontal Status Ribbon (STRICTLY 24px HIGH) ────────
    if (bMatchingTarget && !Feedback.bKilled && !HUDTargetEffects.IsEmpty())
    {
        PaintTargetStatusRibbon(Geometry, Elements, Layer, Style, Feedback, CardWidth, float(At.Y) + CardHeight * S, S, Now);
    }

    return Layer + 11;
}
