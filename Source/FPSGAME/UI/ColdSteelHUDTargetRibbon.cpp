#include "ColdSteelHUDWidget.h"
#include "ColdSteelHUDLayout.h"
#include "ColdSteelUIStyle.h"
#include "StatusEffectIconPainter.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"

void UColdSteelHUDWidget::PaintTargetStatusRibbon(const FGeometry& Geometry, FSlateWindowElementList& Elements,
    int32 Layer, const FWidgetStyle& Style, const FMonsterHitFeedback& Feedback,
    float CardWidth, float CardBottomY, float S, double Now) const
{
    const int32 EffectCount = HUDTargetEffects.Num();
    if (EffectCount <= 0) return;

    const FVector2D View = Geometry.GetLocalSize();
    const float ViewW = float(View.X) / S;
    const FColdSteelHUDLayout Layout(ViewW);
    const auto Measure = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();

    const auto BadgeFont = ColdSteelUI::TextFont(11.f * 0.75f * S, true);
    const auto PillNameFont = ColdSteelUI::TextFont(12.f * 0.75f * S);
    const auto PillTimeFont = ColdSteelUI::NumberFont(11.f * 0.75f * S, true);
    const auto PillStackFont = ColdSteelUI::NumberFont(11.f * 0.75f * S, true);

    auto Tint = [&](FLinearColor Color)
    {
        Color *= Style.GetColorAndOpacityTint();
        Color.A *= Feedback.Opacity;
        return Color;
    };
    auto PaintBox = [&](int32 DrawLayer, FVector2D Origin, FVector2D Size, const FLinearColor& Fill,
        float Radius = 0.f, const FLinearColor& Edge = FLinearColor::Transparent, float EdgeW = 1.f)
    {
        const auto Brush = ColdSteelUI::RoundedBrush(FLinearColor::White, Radius * S, Tint(Edge), Edge.A > 0.f ? EdgeW * S : 0.f);
        FSlateDrawElement::MakeBox(Elements, DrawLayer,
            Geometry.ToPaintGeometry(Size * S, FSlateLayoutTransform(Origin)),
            &Brush, ESlateDrawEffect::None, Tint(Fill));
    };

    // Centered safe horizontal corridor respecting left UStatusEffectsHUD & right Event Track / Timeline
    const float LeftLane = (ViewW - Layout.CompassWidth) * 0.5f - 24.f;
    const float LeftOccupied = (LeftLane >= 78.f) ? (12.f + FMath::Min(398.f, LeftLane)) : 12.f;
    const float LeftHalfClear = FMath::Max(CardWidth * 0.5f, ViewW * 0.5f - LeftOccupied - 12.f);
    const bool bRightTrackExpanded = bTimelineDetailsOpen || TimelineExpansion > 0.05f;
    const float RightHalfClear = (ViewW >= 1600.f || bRightTrackExpanded)
        ? FMath::Max(CardWidth * 0.5f, Layout.EventLeft - 12.f - ViewW * 0.5f)
        : FMath::Max(CardWidth * 0.5f, ViewW * 0.5f - 24.f);
    const float CorridorCap = FMath::Min(680.f, FMath::Min(ViewW - 24.f, FMath::Min(2.f * LeftHalfClear, 2.f * RightHalfClear)));
    const float ViewportRatioCap = (ViewW < 1600.f) ? FMath::Max(CardWidth, ViewW * 0.44f) : 680.f;
    const float SafeRibbonW = FMath::Clamp(FMath::Min(CorridorCap, ViewportRatioCap), FMath::Min(CardWidth, ViewW - 24.f), 680.f);

    struct FPillMeasure
    {
        const FHUDTargetEffect* Entry = nullptr;
        FStatusEffectView LiveView;
        FString TimeStr;
        FString StackStr;
        float Progress = 0.f;
        float FullW = 0.f;
        float CompactW = 0.f;
    };

    TArray<FPillMeasure, TInlineAllocator<16>> Pills;
    Pills.Reserve(EffectCount);
    constexpr float IconSz = 14.f;
    constexpr float PillH = 24.f;
    constexpr float Gap = 5.f;

    for (int32 I = 0; I < EffectCount; ++I)
    {
        FPillMeasure P;
        P.Entry = &HUDTargetEffects[I];
        P.LiveView = P.Entry->View;
        const bool bTimed = !P.LiveView.Persistent && P.LiveView.Battles < 0 && P.LiveView.Duration > 0.f;
        if (bTimed)
        {
            const float Elapsed = float(FMath::Max(0.0, Now - P.Entry->SampledAt));
            P.LiveView.Remaining = FMath::Max(0.f, P.LiveView.Remaining - Elapsed);
            P.Progress = FMath::Clamp(P.LiveView.Remaining / P.LiveView.Duration, 0.f, 1.f);
        }
        else
        {
            P.Progress = 1.f;
        }
        P.TimeStr = P.LiveView.TimeText();
        if (P.LiveView.Stacks > 1)
        {
            P.StackStr = P.LiveView.Stacks >= 100 ? TEXT("×99") : FString::Printf(TEXT("×%d"), P.LiveView.Stacks);
        }
        const float NameW = float(Measure->Measure(P.LiveView.Name, PillNameFont).X) / S;
        const float TimeW = float(Measure->Measure(P.TimeStr, PillTimeFont).X) / S;
        const float StackW = P.StackStr.IsEmpty() ? 0.f : (float(Measure->Measure(P.StackStr, PillStackFont).X) / S + 6.f);

        // Full Scheme B: pad(7) + icon(14) + gap(4) + name + [gap(4)+stack] + gap(4) + time + pad(7)
        P.FullW = 14.f + IconSz + 4.f + NameW + (StackW > 0.f ? (4.f + StackW) : 0.f) + 4.f + TimeW;
        // Compact Scheme A: pad(5) + icon(14) + gap(3) + time + [gap(3)+stack] + pad(5)
        P.CompactW = 10.f + IconSz + 3.f + TimeW + (StackW > 0.f ? (3.f + StackW) : 0.f);
        Pills.Add(MoveTemp(P));
    }

    auto MeasureTotal = [&](int32 Count, int32 FullKeepCount) -> float
    {
        float Sum = 0.f;
        for (int32 I = 0; I < Count; ++I)
        {
            if (I > 0) Sum += Gap;
            Sum += (I < FullKeepCount) ? Pills[I].FullW : Pills[I].CompactW;
        }
        return Sum;
    };

    int32 ShownCount = Pills.Num();
    int32 FullKeep = Pills.Num();
    int32 OverflowCount = 0;

    // Level 0 & Level 1: all full Scheme B pills fit inside SafeRibbonW (symmetrically centered)
    if (MeasureTotal(Pills.Num(), Pills.Num()) > SafeRibbonW)
    {
        // Level 2: Priority hybrid compaction (keep highest-priority K full pills, compact trailing pills in same row)
        bool bFitLevel2 = false;
        for (int32 K = Pills.Num() - 1; K >= 1; --K)
        {
            if (MeasureTotal(Pills.Num(), K) <= SafeRibbonW)
            {
                FullKeep = K;
                bFitLevel2 = true;
                break;
            }
        }
        // Level 3: Narrow viewport / extreme count fallback -> core top pills + compact + "+N" pill
        if (!bFitLevel2)
        {
            ShownCount = 0;
            FullKeep = 0;
            for (int32 KeepTry : {2, 1, 0})
            {
                float Used = 0.f;
                int32 FitCount = 0;
                for (int32 I = 0; I < Pills.Num(); ++I)
                {
                    const float W = (I < KeepTry) ? Pills[I].FullW : Pills[I].CompactW;
                    const int32 RemAfter = Pills.Num() - 1 - I;
                    float MoreReserve = 0.f;
                    if (RemAfter > 0)
                    {
                        const FString MoreStr = FString::Printf(TEXT("+%d"), RemAfter);
                        MoreReserve = Gap + float(Measure->Measure(MoreStr, BadgeFont).X) / S + 14.f;
                    }
                    const float Add = (FitCount > 0 ? Gap : 0.f) + W;
                    if (Used + Add + MoreReserve <= SafeRibbonW)
                    {
                        Used += Add;
                        ++FitCount;
                    }
                    else
                    {
                        break;
                    }
                }
                if (FitCount > 0)
                {
                    ShownCount = FitCount;
                    FullKeep = FMath::Min(KeepTry, FitCount);
                    OverflowCount = Pills.Num() - ShownCount;
                    break;
                }
            }
        }
    }

    const FString MoreText = OverflowCount > 0 ? FString::Printf(TEXT("+%d"), OverflowCount) : FString();
    const float MoreW = OverflowCount > 0 ? (float(Measure->Measure(MoreText, BadgeFont).X) / S + 14.f) : 0.f;
    const float RibbonTotalW = MeasureTotal(ShownCount, FullKeep)
        + (OverflowCount > 0 ? ((ShownCount > 0 ? Gap : 0.f) + MoreW) : 0.f);

    const float RibbonTopY = CardBottomY + 4.f * S;
    float DrawX = (float(View.X) - RibbonTotalW * S) * 0.5f;
    const FSlateBrush* WhiteBrush = FCoreStyle::Get().GetBrush(TEXT("WhiteBrush"));

    for (int32 I = 0; I < ShownCount; ++I)
    {
        const auto& P = Pills[I];
        const bool bFull = I < FullKeep;
        const float PW = bFull ? P.FullW : P.CompactW;
        const bool bBuff = P.LiveView.Kind == TEXT("buff");
        const FLinearColor PillBg = P.Entry->Priority == 0
            ? FLinearColor::FromSRGBColor(FColor(38, 33, 24, 242))
            : bFull ? FLinearColor::FromSRGBColor(FColor(24, 26, 31, 240))
            : FLinearColor::FromSRGBColor(FColor(22, 24, 28, 232));
        const FLinearColor PillEdge = bBuff
            ? FLinearColor::FromSRGBColor(FColor(104, 213, 173, 128))
            : P.Entry->Priority == 0 ? FLinearColor::FromSRGBColor(FColor(245, 213, 122, 184))
            : P.Entry->Priority == 1 ? FLinearColor::FromSRGBColor(FColor(232, 211, 154, 134))
            : FLinearColor::FromSRGBColor(FColor(255, 129, 147, 96));

        const FVector2D PillOrigin(DrawX, RibbonTopY);
        PaintBox(Layer + 3, PillOrigin, FVector2D(PW, PillH), PillBg, 5.f, PillEdge, 1.f);

        float InnerX = bFull ? 7.f : 5.f;
        ColdSteelUI::PaintStatusEffectIcon(Geometry, Elements, Layer + 5,
            PillOrigin + FVector2D(InnerX, (PillH - IconSz - 2.f) * 0.5f) * S,
            IconSz * S, P.LiveView, Tint(FLinearColor::White));
        InnerX += IconSz + (bFull ? 4.f : 3.f);

        if (bFull)
        {
            const float NameW = float(Measure->Measure(P.LiveView.Name, PillNameFont).X) / S;
            FSlateDrawElement::MakeText(Elements, Layer + 6,
                Geometry.ToPaintGeometry(FVector2D(NameW + 4.f, 18.f) * S, FSlateLayoutTransform(PillOrigin + FVector2D(InnerX, 3.5f) * S)),
                P.LiveView.Name, PillNameFont, ESlateDrawEffect::None, Tint(FLinearColor::FromSRGBColor(FColor(239, 239, 239, 255))));
            InnerX += NameW + 4.f;
            if (!P.StackStr.IsEmpty())
            {
                const float StkTextW = float(Measure->Measure(P.StackStr, PillStackFont).X) / S;
                const float StkBoxW = StkTextW + 6.f;
                PaintBox(Layer + 5, PillOrigin + FVector2D(InnerX, 4.f) * S, FVector2D(StkBoxW, 13.f),
                    FLinearColor(0.f, 0.f, 0.f, 0.72f), 3.f);
                FSlateDrawElement::MakeText(Elements, Layer + 6,
                    Geometry.ToPaintGeometry(FVector2D(StkTextW + 2.f, 14.f) * S, FSlateLayoutTransform(PillOrigin + FVector2D(InnerX + 3.f, 4.f) * S)),
                    P.StackStr, PillStackFont, ESlateDrawEffect::None, Tint(ColdSteelUI::HUDGoldLight));
                InnerX += StkBoxW + 4.f;
            }
            const float TimeW = float(Measure->Measure(P.TimeStr, PillTimeFont).X) / S;
            FSlateDrawElement::MakeText(Elements, Layer + 6,
                Geometry.ToPaintGeometry(FVector2D(TimeW + 4.f, 16.f) * S, FSlateLayoutTransform(PillOrigin + FVector2D(InnerX, 4.5f) * S)),
                P.TimeStr, PillTimeFont, ESlateDrawEffect::None, Tint(FLinearColor::FromSRGBColor(FColor(191, 197, 206, 255))));
        }
        else
        {
            const float TimeW = float(Measure->Measure(P.TimeStr, PillTimeFont).X) / S;
            FSlateDrawElement::MakeText(Elements, Layer + 6,
                Geometry.ToPaintGeometry(FVector2D(TimeW + 4.f, 16.f) * S, FSlateLayoutTransform(PillOrigin + FVector2D(InnerX, 4.5f) * S)),
                P.TimeStr, PillTimeFont, ESlateDrawEffect::None, Tint(FLinearColor::FromSRGBColor(FColor(232, 232, 232, 255))));
            InnerX += TimeW + 3.f;
            if (!P.StackStr.IsEmpty())
            {
                const float StkTextW = float(Measure->Measure(P.StackStr, PillStackFont).X) / S;
                const float StkBoxW = StkTextW + 6.f;
                PaintBox(Layer + 5, PillOrigin + FVector2D(InnerX, 4.f) * S, FVector2D(StkBoxW, 13.f),
                    FLinearColor(0.f, 0.f, 0.f, 0.72f), 3.f);
                FSlateDrawElement::MakeText(Elements, Layer + 6,
                    Geometry.ToPaintGeometry(FVector2D(StkTextW + 2.f, 14.f) * S, FSlateLayoutTransform(PillOrigin + FVector2D(InnerX + 3.f, 4.f) * S)),
                    P.StackStr, PillStackFont, ESlateDrawEffect::None, Tint(ColdSteelUI::HUDGoldLight));
            }
        }

        // Bottom 2.5px real-time countdown progress strip
        const float BarInset = 1.f;
        const float BarW = FMath::Max(1.f, PW - BarInset * 2.f);
        FSlateDrawElement::MakeBox(Elements, Layer + 7,
            Geometry.ToPaintGeometry(FVector2D(BarW, 2.5f) * S, FSlateLayoutTransform(PillOrigin + FVector2D(BarInset, PillH - 3.f) * S)),
            WhiteBrush, ESlateDrawEffect::None, Tint(FLinearColor(0.f, 0.f, 0.f, 0.68f)));
        if (P.Progress > 0.01f)
        {
            const FLinearColor BarCol = P.LiveView.Color.A > 0.05f ? P.LiveView.Color : ColdSteelUI::HUDGoldLight;
            FSlateDrawElement::MakeBox(Elements, Layer + 8,
                Geometry.ToPaintGeometry(FVector2D(BarW * P.Progress, 2.5f) * S, FSlateLayoutTransform(PillOrigin + FVector2D(BarInset, PillH - 3.f) * S)),
                WhiteBrush, ESlateDrawEffect::None, Tint(BarCol));
        }

        DrawX += (PW + Gap) * S;
    }

    if (OverflowCount > 0)
    {
        const FVector2D MoreOrigin(DrawX, RibbonTopY);
        PaintBox(Layer + 3, MoreOrigin, FVector2D(MoreW, PillH),
            FLinearColor::FromSRGBColor(FColor(34, 32, 28, 242)), 5.f,
            FLinearColor::FromSRGBColor(FColor(199, 170, 112, 145)), 1.f);
        const float TextW = float(Measure->Measure(MoreText, BadgeFont).X) / S;
        FSlateDrawElement::MakeText(Elements, Layer + 6,
            Geometry.ToPaintGeometry(FVector2D(TextW + 4.f, 18.f) * S, FSlateLayoutTransform(MoreOrigin + FVector2D((MoreW - TextW) * 0.5f, 4.5f) * S)),
            MoreText, BadgeFont, ESlateDrawEffect::None, Tint(ColdSteelUI::HUDGoldLight));
    }
}
