#include "ColdSteelResourceMeter.h"
#include "ColdSteelMeterPresentation.h"
#include "ColdSteelUIStyle.h"
#include "HAL/PlatformTime.h"
#include "Styling/CoreStyle.h"
#include "Widgets/SLeafWidget.h"
#include "Rendering/DrawElementTypes.h"

namespace
{
float AdaptiveMeterTickSpacing(float MaxPoints)
{
    if (MaxPoints <= 100.f) return 0.f;
    const float Step = MaxPoints <= 1000.f ? 100.f
        : MaxPoints <= 3000.f ? 250.f
        : MaxPoints <= 8000.f ? 500.f : 1000.f;
    return Step / MaxPoints;
}
}

int32 ColdSteelUI::PaintResourceMeter(const FGeometry& G, FSlateWindowElementList& Out,
    int32 Layer, FVector2D Offset, FVector2D Size, float DisplayRatio,
    const FLinearColor& Fill, const FLinearColor& Deep, const FLinearColor& BorderColor,
    const FLinearColor& Tint, float GhostRatio, const FLinearColor& GhostColor,
    float PendingCostRatio, float ShieldRatio, float TickSpacingRatio,
    float FlashAlpha, bool bPulseBorder, bool bMajorTicks)
{
    if (Size.X <= 1.f || Size.Y <= 1.f) return Layer;

    const double Now = FPlatformTime::Seconds();
    const float OuterR = FMath::Min(4.f, float(Size.Y) * 0.36f);
    const float Inset = FMath::Clamp(float(Size.Y) * 0.08f, 1.f, 1.35f);
    const float InnerR = FMath::Max(1.f, OuterR - Inset);

    const float ClampedDisplay = FMath::Clamp(DisplayRatio, 0.f, 1.f);
    const bool bShielded = ShieldRatio > 0.001f;
    const bool bInsufficientPending = PendingCostRatio > 0.001f && PendingCostRatio > ClampedDisplay + 0.001f;

    int32 CurLayer = Layer;

    // 0. Optional soft outer halo for low-HP/crisis pulse, shielded ice-rim, or insufficient mana warning
    if (bPulseBorder || bShielded || bInsufficientPending)
    {
        const float Wave = 0.5f + 0.5f * FMath::Sin(float(Now * 5.6));
        const FLinearColor GlowCol = bInsufficientPending
            ? FLinearColor(1.f, 0.32f, 0.28f, 0.16f + 0.22f * Wave) * Tint
            : bShielded
            ? FLinearColor(0.37f, 0.78f, 0.92f, 0.26f) * Tint
            : FLinearColor(BorderColor.R, BorderColor.G, BorderColor.B, 0.15f + 0.22f * Wave) * Tint;
        const float Pad = 1.8f;
        const auto GlowBrush = RoundedBrush(FLinearColor::White, OuterR + 1.f, FLinearColor::Transparent, 0.f);
        FSlateDrawElement::MakeBox(Out, CurLayer,
            G.ToPaintGeometry(Size + FVector2D(Pad * 2.f), FSlateLayoutTransform(Offset - FVector2D(Pad))),
            &GlowBrush, ESlateDrawEffect::None, GlowCol);
    }
    CurLayer++;

    // Track frame + recessed dark trough
    const FLinearColor EffectiveBorder = bInsufficientPending
        ? Danger
        : bShielded ? FLinearColor(0.46f, 0.84f, 0.95f, 0.86f)
        : BorderColor;
    const auto TrackBrush = RoundedBrush(FLinearColor::White, OuterR, FLinearColor::Transparent, 0.f);
    FSlateDrawElement::MakeBox(Out, CurLayer,
        G.ToPaintGeometry(Size, FSlateLayoutTransform(Offset)),
        &TrackBrush, ESlateDrawEffect::None, EffectiveBorder * Tint);
    CurLayer++;

    const FVector2D InnerAt = Offset + FVector2D(Inset);
    const FVector2D InnerSize(FMath::Max(1.f, float(Size.X) - Inset * 2.f), FMath::Max(1.f, float(Size.Y) - Inset * 2.f));
    const auto InnerBrush = RoundedBrush(FLinearColor::White, InnerR, FLinearColor::Transparent, 0.f);
    FSlateDrawElement::MakeBox(Out, CurLayer,
        G.ToPaintGeometry(InnerSize, FSlateLayoutTransform(InnerAt)),
        &InnerBrush, ESlateDrawEffect::None, FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("101113FF"))) * Tint);

    // Subtle upper recessed trough shadow
    {
        const float ShadowH = FMath::Min(float(InnerSize.Y) * 0.35f, 3.2f);
        TArray<FSlateGradientStop> TopShadow;
        TopShadow.Emplace(FVector2f(0.f, 0.f), FLinearColor(0.f, 0.f, 0.f, 0.50f) * Tint);
        TopShadow.Emplace(FVector2f(0.f, ShadowH), FLinearColor(0.f, 0.f, 0.f, 0.f));
        FSlateDrawElement::MakeGradient(Out, CurLayer,
            G.ToPaintGeometry(FVector2D(InnerSize.X, ShadowH), FSlateLayoutTransform(InnerAt)),
            TopShadow, Orient_Horizontal, ESlateDrawEffect::None, FVector4f(InnerR, InnerR, 0.f, 0.f));
    }
    CurLayer++;

    // 1. Trailing ghost bar (damage / mana / stamina spend lag)
    if (GhostRatio > ClampedDisplay + 0.002f && GhostColor.A > 0.01f)
    {
        const float GhostW = float(InnerSize.X) * FMath::Clamp(GhostRatio, 0.f, 1.f);
        if (GhostW > 0.5f)
        {
            const FLinearColor GhostLight = FLinearColor(
                FMath::Min(1.f, GhostColor.R + 0.14f),
                FMath::Min(1.f, GhostColor.G + 0.22f),
                FMath::Min(1.f, GhostColor.B + 0.18f),
                FMath::Min(1.f, GhostColor.A + 0.20f));
            TArray<FSlateGradientStop> GhostStops;
            GhostStops.Emplace(FVector2f(0.f, 0.f), GhostColor * Tint);
            GhostStops.Emplace(FVector2f(GhostW, 0.f), GhostLight * Tint);
            FSlateDrawElement::MakeGradient(Out, CurLayer,
                G.ToPaintGeometry(FVector2D(GhostW, InnerSize.Y), FSlateLayoutTransform(InnerAt)),
                GhostStops, Orient_Vertical, ESlateDrawEffect::None, FVector4f(InnerR));
        }
    }
    CurLayer++;

    // 2. Sculpted main gradient fill (bevel sheen + bottom shade + right-edge hot flare)
    const float FillW = float(InnerSize.X) * ClampedDisplay;
    if (FillW > 0.5f)
    {
        TArray<FSlateGradientStop> Stops;
        Stops.Emplace(FVector2f(0.f, 0.f), Deep * Tint);
        Stops.Emplace(FVector2f(FillW, 0.f), Fill * Tint);
        FSlateDrawElement::MakeGradient(Out, CurLayer,
            G.ToPaintGeometry(FVector2D(FillW, InnerSize.Y), FSlateLayoutTransform(InnerAt)),
            Stops, Orient_Vertical, ESlateDrawEffect::None, FVector4f(InnerR));

        // Top 42% specular bevel highlight
        const float SheenH = FMath::Max(1.f, float(InnerSize.Y) * 0.42f);
        TArray<FSlateGradientStop> SheenStops;
        SheenStops.Emplace(FVector2f(0.f, 0.f), FLinearColor(1.f, 1.f, 1.f, 0.30f) * Tint);
        SheenStops.Emplace(FVector2f(0.f, SheenH), FLinearColor(1.f, 1.f, 1.f, 0.03f) * Tint);
        FSlateDrawElement::MakeGradient(Out, CurLayer,
            G.ToPaintGeometry(FVector2D(FillW, SheenH), FSlateLayoutTransform(InnerAt)),
            SheenStops, Orient_Horizontal, ESlateDrawEffect::None, FVector4f(InnerR, InnerR, 0.f, 0.f));

        // Lower 28% bevel shadow
        const float ShadeH = FMath::Max(1.f, float(InnerSize.Y) * 0.28f);
        TArray<FSlateGradientStop> ShadeStops;
        ShadeStops.Emplace(FVector2f(0.f, 0.f), FLinearColor(0.f, 0.f, 0.f, 0.f));
        ShadeStops.Emplace(FVector2f(0.f, ShadeH), FLinearColor(0.f, 0.f, 0.f, 0.34f) * Tint);
        FSlateDrawElement::MakeGradient(Out, CurLayer,
            G.ToPaintGeometry(FVector2D(FillW, ShadeH), FSlateLayoutTransform(InnerAt + FVector2D(0.f, float(InnerSize.Y) - ShadeH))),
            ShadeStops, Orient_Horizontal, ESlateDrawEffect::None, FVector4f(0.f, 0.f, InnerR, InnerR));

        // Right-edge hot specular flare (when not full or pending)
        if (ClampedDisplay > 0.02f && ClampedDisplay < 0.996f && PendingCostRatio <= 0.001f)
        {
            const float FlareW = FMath::Min(FillW, 3.f);
            TArray<FSlateGradientStop> FlareStops;
            FlareStops.Emplace(FVector2f(0.f, 0.f), FLinearColor(1.f, 0.96f, 0.90f, 0.f));
            FlareStops.Emplace(FVector2f(FlareW, 0.f), FLinearColor(1.f, 0.96f, 0.92f, 0.88f) * Tint);
            FSlateDrawElement::MakeGradient(Out, CurLayer + 1,
                G.ToPaintGeometry(FVector2D(FlareW, InnerSize.Y), FSlateLayoutTransform(InnerAt + FVector2D(FillW - FlareW, 0.f))),
                FlareStops, Orient_Vertical, ESlateDrawEffect::None, FVector4f(0.f));
        }
    }
    CurLayer += 2;

    // 3. Pending spell cost anticipation preview (warm gold when affordable, pulsing crimson when insufficient)
    if (PendingCostRatio > 0.001f)
    {
        const float Pulse = 0.58f + 0.34f * FMath::Sin(float(Now * 6.0));
        if (!bInsufficientPending && ClampedDisplay > 0.f)
        {
            const float StartRatio = FMath::Max(0.f, ClampedDisplay - PendingCostRatio);
            const float WidthRatio = ClampedDisplay - StartRatio;
            if (WidthRatio > 0.001f)
            {
                const FVector2D CostAt(InnerAt.X + InnerSize.X * StartRatio, InnerAt.Y);
                const FVector2D CostSize(InnerSize.X * WidthRatio, InnerSize.Y);
                TArray<FSlateGradientStop> CostStops;
                CostStops.Emplace(FVector2f(0.f, 0.f), FLinearColor(0.91f, 0.83f, 0.60f, 0.68f * Pulse) * Tint);
                CostStops.Emplace(FVector2f(float(CostSize.X), 0.f), FLinearColor(1.f, 0.93f, 0.70f, 0.96f * Pulse) * Tint);
                FSlateDrawElement::MakeGradient(Out, CurLayer,
                    G.ToPaintGeometry(CostSize, FSlateLayoutTransform(CostAt)),
                    CostStops, Orient_Vertical, ESlateDrawEffect::None, FVector4f(1.f));
            }
        }
        else if (bInsufficientPending)
        {
            const float StartRatio = ClampedDisplay;
            const float WidthRatio = FMath::Min(1.f - StartRatio, PendingCostRatio);
            if (WidthRatio > 0.001f)
            {
                const FVector2D CostAt(InnerAt.X + InnerSize.X * StartRatio, InnerAt.Y);
                const FVector2D CostSize(InnerSize.X * WidthRatio, InnerSize.Y);
                TArray<FSlateGradientStop> WarnStops;
                WarnStops.Emplace(FVector2f(0.f, 0.f), FLinearColor(0.91f, 0.27f, 0.31f, 0.72f * Pulse) * Tint);
                WarnStops.Emplace(FVector2f(float(CostSize.X), 0.f), FLinearColor(1.f, 0.51f, 0.58f, 0.94f * Pulse) * Tint);
                FSlateDrawElement::MakeGradient(Out, CurLayer,
                    G.ToPaintGeometry(CostSize, FSlateLayoutTransform(CostAt)),
                    WarnStops, Orient_Vertical, ESlateDrawEffect::None, FVector4f(1.f));
            }
        }
    }
    CurLayer++;

    // 4. Non-occluding ice-crystal overshield bar along top rim of the health track
    if (bShielded)
    {
        const float ClampedShield = FMath::Clamp(ShieldRatio, 0.f, 1.f);
        const float ShieldW = FMath::Max(FMath::Min(float(InnerSize.X), 10.f), float(InnerSize.X) * ClampedShield);
        const float ShieldH = FMath::Clamp(float(InnerSize.Y) * 0.30f, 3.f, 4.5f);
        TArray<FSlateGradientStop> ShieldStops;
        ShieldStops.Emplace(FVector2f(0.f, 0.f), FLinearColor(0.33f, 0.73f, 0.88f, 0.94f) * Tint);
        ShieldStops.Emplace(FVector2f(ShieldW, 0.f), FLinearColor(0.71f, 0.95f, 1.f, 0.98f) * Tint);
        FSlateDrawElement::MakeGradient(Out, CurLayer,
            G.ToPaintGeometry(FVector2D(ShieldW, ShieldH), FSlateLayoutTransform(InnerAt)),
            ShieldStops, Orient_Vertical, ESlateDrawEffect::None, FVector4f(InnerR, InnerR, 1.f, 1.f));
    }
    CurLayer++;

    // 5. Adaptive pacing tick marks (major every 5th step)
    if (TickSpacingRatio > 0.01f && TickSpacingRatio < 0.99f)
    {
        const FSlateBrush* WhiteBrush = FCoreStyle::Get().GetBrush(TEXT("WhiteBrush"));
        int32 Index = 1;
        for (float T = TickSpacingRatio; T < 0.99f; T += TickSpacingRatio, ++Index)
        {
            const bool bMajor = bMajorTicks && (Index % 5 == 0);
            const FLinearColor TickColor = FLinearColor(1.f, 1.f, 1.f, bMajor ? 0.30f : 0.14f) * Tint;
            const FVector2D TickOffset(InnerAt.X + InnerSize.X * T, InnerAt.Y);
            FSlateDrawElement::MakeBox(Out, CurLayer,
                G.ToPaintGeometry(FVector2D(1.f, InnerSize.Y), FSlateLayoutTransform(TickOffset)),
                WhiteBrush, ESlateDrawEffect::None, TickColor);
        }
    }
    CurLayer++;

    // 6. Short hit / spend flash pulse
    if (FlashAlpha > 0.01f)
    {
        FSlateDrawElement::MakeBox(Out, CurLayer,
            G.ToPaintGeometry(InnerSize, FSlateLayoutTransform(InnerAt)),
            &InnerBrush, ESlateDrawEffect::None, FLinearColor(1.f, 0.97f, 0.92f, FlashAlpha * 0.52f) * Tint);
    }

    return CurLayer + 1;
}

class SColdSteelResourceMeter : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SColdSteelResourceMeter) {} SLATE_END_ARGS()
    void Construct(const FArguments&) {}
    FColdSteelMeterTransition Transition;
    FColdSteelGhostTransition GhostTransition;
    double LastDropFlashAt = -10.0;
    bool bMana = false;
    bool bStamina = false;
    bool bSemantic = false;
    bool bWarnOnLowFill = true;
    bool bSemanticGhostTrail = false;
    bool bCriticalAlert = false;
    FLinearColor SemanticFill = FLinearColor::White, SemanticDeep = FLinearColor::White;
    float PendingCostRatio = 0.f;
    float ShieldRatio = 0.f;
    float MaxPoints = 0.f;

    bool NeedsContinuousPulse(double Now) const
    {
        if (Transition.IsAnimating(Now) || GhostTransition.IsAnimating(Now)) return true;
        if (Now - LastDropFlashAt < 0.18) return true;
        if (PendingCostRatio > 0.001f) return true;
        if (bCriticalAlert) return true;
        if (!bMana && !bStamina && !bSemantic && Transition.bInitialized && Transition.Target > 0.f && Transition.Target <= 0.25f) return true;
        if (bSemantic && bWarnOnLowFill && Transition.bInitialized && Transition.Target <= 0.f) return true;
        return false;
    }

    void EnsureAnimated(double Now)
    {
        if (NeedsContinuousPulse(Now) && !AnimationTimer.IsValid())
        {
            AnimationTimer = RegisterActiveTimer(0.f,
                FWidgetActiveTimerDelegate::CreateSP(this, &SColdSteelResourceMeter::Animate));
        }
    }

    void SetTarget(float Ratio, bool bSnap = false)
    {
        const double Now = FPlatformTime::Seconds();
        const float PreviousTarget = Transition.Target;
        Transition.SetTarget(Ratio, Now, bSnap);
        GhostTransition.SetTarget(Ratio, PreviousTarget, Now, bSnap);
        if (!bSnap && (!bSemantic || bSemanticGhostTrail) && Ratio < PreviousTarget - 0.01f)
        {
            LastDropFlashAt = Now;
        }
        Invalidate(EInvalidateWidgetReason::Paint);
        EnsureAnimated(Now);
    }

    void SetPendingCost(float InRatio)
    {
        const float Next = FMath::Clamp(InRatio, 0.f, 1.f);
        if (PendingCostRatio != Next)
        {
            PendingCostRatio = Next;
            Invalidate(EInvalidateWidgetReason::Paint);
            EnsureAnimated(FPlatformTime::Seconds());
        }
    }

    void SetShield(float InRatio)
    {
        const float Next = FMath::Clamp(InRatio, 0.f, 1.f);
        if (ShieldRatio != Next)
        {
            ShieldRatio = Next;
            Invalidate(EInvalidateWidgetReason::Paint);
        }
    }

    void SetPoints(float InPoints)
    {
        if (MaxPoints != InPoints)
        {
            MaxPoints = InPoints;
            Invalidate(EInvalidateWidgetReason::Paint);
        }
    }

    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(160, 14); }
    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&,
        FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool) const override
    {
        const double Now = FPlatformTime::Seconds();
        const float Ratio = Transition.Target;
        const bool bLowDanger = !bMana && !bStamina && !bSemantic && Ratio > 0.f && Ratio <= 0.25f;
        const bool bSemanticCrit = bSemantic && bWarnOnLowFill && Ratio <= 0.f;
        const bool bSemanticWarn = bSemantic && bWarnOnLowFill && Ratio > 0.f && Ratio <= 0.25f;

        const auto Deep = bSemantic
            ? (bSemanticCrit ? FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("7A232DFF")))
                : bSemanticWarn ? FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("8F5B1FFF"))) : SemanticDeep)
            : bStamina ? ColdSteelUI::StaminaDeep
            : bMana ? ColdSteelUI::ManaDeep : ColdSteelUI::HealthDeep;
        const auto Light = bSemantic
            ? (bSemanticCrit ? ColdSteelUI::Danger : bSemanticWarn ? ColdSteelUI::Warning : SemanticFill)
            : bStamina ? (Ratio <= 0.25f ? ColdSteelUI::Warning : ColdSteelUI::Stamina)
            : bMana ? ColdSteelUI::Mana : ColdSteelUI::Health;

        const float DisplayRatio = Transition.ValueAt(Now);
        const float GhostRatio = GhostTransition.ValueAt(Now);
        const FLinearColor GhostColor = bMana
            ? FLinearColor(0.81f, 0.72f, 0.50f, 0.62f)
            : bStamina ? FLinearColor(0.78f, 0.72f, 0.44f, 0.58f)
            : (!bSemantic ? FLinearColor(0.89f, 0.44f, 0.46f, 0.80f)
                : (bSemanticGhostTrail
                    ? (bCriticalAlert ? FLinearColor(0.95f, 0.34f, 0.34f, 0.82f) : FLinearColor(0.56f, 0.85f, 0.99f, 0.72f))
                    : FLinearColor::Transparent));

        const float TickSpacing = AdaptiveMeterTickSpacing(MaxPoints);
        const float FlashAlpha = (!bSemantic || bSemanticGhostTrail)
            ? FMath::Clamp(1.f - float((Now - LastDropFlashAt) / 0.16), 0.f, 1.f)
            : 0.f;
        const FLinearColor FrameBorder = bLowDanger || bSemanticCrit || bCriticalAlert
            ? ColdSteelUI::Danger
            : bSemanticWarn ? ColdSteelUI::Warning
            : ColdSteelUI::Border;
        const bool bPulseBorder = bLowDanger || bSemanticCrit || bCriticalAlert;

        return ColdSteelUI::PaintResourceMeter(G, Out, Layer, FVector2D::ZeroVector, G.GetLocalSize(),
            DisplayRatio, Light, Deep, FrameBorder, Style.GetColorAndOpacityTint(),
            GhostRatio, GhostColor, PendingCostRatio, ShieldRatio, TickSpacing,
            FlashAlpha, bPulseBorder, true);
    }

private:
    TWeakPtr<FActiveTimerHandle> AnimationTimer;
    EActiveTimerReturnType Animate(double, float)
    {
        Invalidate(EInvalidateWidgetReason::Paint);
        const double Now = FPlatformTime::Seconds();
        if (NeedsContinuousPulse(Now)) return EActiveTimerReturnType::Continue;
        AnimationTimer.Reset();
        return EActiveTimerReturnType::Stop;
    }
};

TSharedRef<SWidget> UColdSteelResourceMeter::RebuildWidget()
{
    SAssignNew(Meter, SColdSteelResourceMeter);
    Meter->bMana = bMana;
    Meter->bStamina = bStamina;
    Meter->bSemantic = bSemantic;
    Meter->bWarnOnLowFill = bWarnOnLowFill;
    Meter->bSemanticGhostTrail = bSemanticGhostTrail;
    Meter->bCriticalAlert = bCriticalAlert;
    Meter->SemanticFill = SemanticFill;
    Meter->SemanticDeep = SemanticDeep;
    Meter->PendingCostRatio = PendingCostRatio;
    Meter->ShieldRatio = ShieldRatio;
    Meter->MaxPoints = MaxPoints;
    if (bHasValue) Meter->SetTarget(Value, true);
    return Meter.ToSharedRef();
}

void UColdSteelResourceMeter::SetSemanticGhostTrail(bool bEnable)
{
    if (bSemanticGhostTrail == bEnable) return;
    bSemanticGhostTrail = bEnable;
    if (Meter)
    {
        Meter->bSemanticGhostTrail = bSemanticGhostTrail;
        Meter->Invalidate(EInvalidateWidgetReason::Paint);
    }
}

void UColdSteelResourceMeter::SetCriticalAlert(bool bEnable)
{
    if (bCriticalAlert == bEnable) return;
    bCriticalAlert = bEnable;
    if (Meter)
    {
        Meter->bCriticalAlert = bCriticalAlert;
        Meter->Invalidate(EInvalidateWidgetReason::Paint);
        Meter->EnsureAnimated(FPlatformTime::Seconds());
    }
}

void UColdSteelResourceMeter::SetPendingCostRatio(float InRatio)
{
    const float Next = FMath::Clamp(InRatio, 0.f, 1.f);
    if (PendingCostRatio == Next) return;
    PendingCostRatio = Next;
    if (Meter) Meter->SetPendingCost(PendingCostRatio);
}

void UColdSteelResourceMeter::SetShieldRatio(float InRatio)
{
    const float Next = FMath::Clamp(InRatio, 0.f, 1.f);
    if (ShieldRatio == Next) return;
    ShieldRatio = Next;
    if (Meter) Meter->SetShield(ShieldRatio);
}

void UColdSteelResourceMeter::SetMaxPoints(float InMaxPoints)
{
    if (MaxPoints == InMaxPoints) return;
    MaxPoints = InMaxPoints;
    if (Meter) Meter->SetPoints(MaxPoints);
}

void UColdSteelResourceMeter::SetSemanticValue(float InRatio, const FLinearColor& Fill, const FLinearColor& Deep, bool bInWarnOnLowFill)
{
    const float Next = FMath::IsFinite(InRatio) ? FMath::Clamp(InRatio, 0.f, 1.f) : 0.f;
    const bool bBoundaryCross = (Next <= 0.f) != (Value <= 0.f) || (Next >= 1.f) != (Value >= 1.f)
        || (Next <= 0.25f) != (Value <= 0.25f);
    if (bHasValue && bSemantic && !bBoundaryCross && FMath::Abs(Value - Next) < 0.0025f
        && SemanticFill == Fill && SemanticDeep == Deep && bWarnOnLowFill == bInWarnOnLowFill) return;
    const bool bSnap = !bHasValue;
    bHasValue = true;
    bSemantic = true;
    bWarnOnLowFill = bInWarnOnLowFill;
    bMana = bStamina = false;
    Value = Next;
    SemanticFill = Fill;
    SemanticDeep = Deep;
    if (Meter)
    {
        Meter->bMana = Meter->bStamina = false;
        Meter->bSemantic = true;
        Meter->bWarnOnLowFill = bWarnOnLowFill;
        Meter->SemanticFill = Fill;
        Meter->SemanticDeep = Deep;
        Meter->SetTarget(Value, bSnap);
    }
}

void UColdSteelResourceMeter::SetStaminaValue(float InRatio)
{
    const float Next = FMath::IsFinite(InRatio) ? FMath::Clamp(InRatio, 0.f, 1.f) : 0.f;
    const bool bBoundaryCross = (Next <= 0.f) != (Value <= 0.f) || (Next >= 1.f) != (Value >= 1.f)
        || (Next <= 0.25f) != (Value <= 0.25f);
    if (bHasValue && bStamina && !bSemantic && !bBoundaryCross && FMath::Abs(Value - Next) < 0.0025f) return;
    const bool bSnap = !bHasValue;
    bHasValue = true;
    Value = Next;
    bMana = false;
    bStamina = true;
    bSemantic = false;
    if (Meter)
    {
        Meter->bMana = false;
        Meter->bStamina = true;
        Meter->bSemantic = false;
        Meter->SetTarget(Value, bSnap);
    }
}

void UColdSteelResourceMeter::SetValue(float InRatio, bool bInMana)
{
    const float Next = FMath::IsFinite(InRatio) ? FMath::Clamp(InRatio, 0.f, 1.f) : 0.f;
    const bool bBoundaryCross = (Next <= 0.f) != (Value <= 0.f) || (Next >= 1.f) != (Value >= 1.f)
        || (!bInMana && ((Next <= 0.25f) != (Value <= 0.25f)));
    if (bHasValue && !bSemantic && !bBoundaryCross && FMath::Abs(Value - Next) < 0.0025f && bMana == bInMana) return;
    const bool bSnap = !bHasValue;
    bHasValue = true;
    Value = Next;
    bMana = bInMana;
    bStamina = false;
    bSemantic = false;
    if (Meter)
    {
        Meter->bMana = bMana;
        Meter->bStamina = false;
        Meter->bSemantic = false;
        Meter->SetTarget(Value, bSnap);
    }
}

void UColdSteelResourceMeter::ResetAnimation()
{
    bHasValue = false;
    if (Meter)
    {
        Meter->Transition = FColdSteelMeterTransition{};
        Meter->GhostTransition = FColdSteelGhostTransition{};
        Meter->LastDropFlashAt = -10.0;
    }
}

void UColdSteelResourceMeter::ReleaseSlateResources(bool bReleaseChildren)
{
    Super::ReleaseSlateResources(bReleaseChildren);
    Meter.Reset();
}
