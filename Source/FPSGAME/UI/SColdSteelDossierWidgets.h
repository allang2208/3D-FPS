#pragma once

#include "CoreMinimal.h"
#include "ColdSteelUIStyle.h"
#include "Engine/Texture2D.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"
#include "Widgets/SLeafWidget.h"

/**
 * Dual-segment normalized stat bar with reference tick mark (Scheme B V2):
 * NOTE: FSlateDrawElement::MakeBox ignores Brush.TintColor and multiplies ONLY the explicit
 * InTint parameter! Every draw call below therefore passes `Color * StyleTint` explicitly.
 * - Recessed rounded dark track with subtle inner hairline rim
 * - Crisp rounded steel / magic / warm-gold base fill
 * - Emerald gain extension (Current > Tick) OR crimson segmented drawback hatch (Current < Tick)
 * - Clean vertical reference tick mark at Tick01 (equipped item or factory/base baseline)
 */
class SColdSteelStatBar final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SColdSteelStatBar)
        : _Base01(0.5f)
        , _Current01(0.5f)
        , _Tick01(-1.f)
        , _BarStyle(0)
        , _DeltaTone(0)
        , _PixelScale(1.f)
    {}
        SLATE_ARGUMENT(float, Base01)
        SLATE_ARGUMENT(float, Current01)
        SLATE_ARGUMENT(float, Tick01)
        SLATE_ARGUMENT(uint8, BarStyle)
        SLATE_ARGUMENT(int32, DeltaTone)
        SLATE_ARGUMENT(float, PixelScale)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        Base01 = FMath::Clamp(Args._Base01, 0.f, 1.f);
        Current01 = FMath::Clamp(Args._Current01, 0.f, 1.f);
        Tick01 = Args._Tick01;
        BarStyle = Args._BarStyle;
        DeltaTone = Args._DeltaTone;
        PixelScale = FMath::Max(0.1f, Args._PixelScale);
        SetCanTick(false);
    }

    void UpdateValues(float InBase01, float InCurrent01, float InTick01, uint8 InStyle, int32 InTone)
    {
        const float ClampedBase = FMath::Clamp(InBase01, 0.f, 1.f);
        const float ClampedCur = FMath::Clamp(InCurrent01, 0.f, 1.f);
        if (!FMath::IsNearlyEqual(Base01, ClampedBase) || !FMath::IsNearlyEqual(Current01, ClampedCur) ||
            !FMath::IsNearlyEqual(Tick01, InTick01) || BarStyle != InStyle || DeltaTone != InTone)
        {
            Base01 = ClampedBase;
            Current01 = ClampedCur;
            Tick01 = InTick01;
            BarStyle = InStyle;
            DeltaTone = InTone;
            Invalidate(EInvalidateWidgetReason::Paint);
        }
    }

    virtual FVector2D ComputeDesiredSize(float) const override
    {
        return FVector2D(84.f / PixelScale, 14.f / PixelScale);
    }

    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& Geometry, const FSlateRect&,
        FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool) const override
    {
        const FVector2f Size = FVector2f(Geometry.GetLocalSize());
        if (Size.X <= 4.f || Size.Y <= 2.f) return Layer;

        const FLinearColor StyleTint = Style.GetColorAndOpacityTint();
        const float TrackH = 7.5f / PixelScale;
        const float TrackY = (Size.Y - TrackH) * 0.5f;
        const float Radius = 3.75f / PixelScale;

        auto DrawRounded = [&](int32 DrawLayer, FVector2f Pos, FVector2f Dim, float R,
            const FLinearColor& FillColor, const FLinearColor& OutlineColor = FLinearColor::Transparent, float OutlineW = 0.f)
        {
            FSlateBrush Brush = ColdSteelUI::RoundedBrush(FLinearColor::White, R, OutlineColor, OutlineW);
            Brush.OutlineSettings.bUseBrushTransparency = false;
            FSlateDrawElement::MakeBox(
                Out, DrawLayer,
                Geometry.ToPaintGeometry(Dim, FSlateLayoutTransform(Pos)),
                &Brush, ESlateDrawEffect::None, FillColor * StyleTint);
        };

        // 1. Recessed dark track with crisp subtle rim
        DrawRounded(
            Layer,
            FVector2f(0.f, TrackY),
            FVector2f(Size.X, TrackH),
            Radius,
            FLinearColor::FromSRGBColor(FColor(9, 13, 20, 232)),
            FLinearColor::FromSRGBColor(FColor(126, 152, 190, 44)),
            1.f / PixelScale);

        // 2. Base fill (refined Steel / Magic / Warm Gold with subtle top highlight)
        const FLinearColor BaseColor =
            BarStyle == 1 ? FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("7888EFFF"))) :
            BarStyle == 2 ? FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("CFA960FF"))) :
                            FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("5E8AC0FF")));
        const FLinearColor BaseSheen =
            BarStyle == 1 ? FLinearColor::FromSRGBColor(FColor(196, 208, 255, 76)) :
            BarStyle == 2 ? FLinearColor::FromSRGBColor(FColor(255, 234, 178, 76)) :
                            FLinearColor::FromSRGBColor(FColor(186, 218, 255, 68));

        const float InnerPad = 1.f / PixelScale;
        const float FillH = FMath::Max(2.f / PixelScale, TrackH - InnerPad * 2.f);
        const float FillY = TrackY + InnerPad;
        const float FillR = FMath::Max(1.5f / PixelScale, Radius - InnerPad * 0.5f);
        const float UsableW = FMath::Max(1.f, Size.X - InnerPad * 2.f);

        if (Base01 > 0.005f)
        {
            const float BaseW = FMath::Clamp(UsableW * Base01, FillH, UsableW);
            DrawRounded(Layer + 1, FVector2f(InnerPad, FillY), FVector2f(BaseW, FillH), FillR, BaseColor);
            // Subtle upper specular highlight inside base fill
            const float SheenH = FMath::Max(1.f / PixelScale, FillH * 0.36f);
            DrawRounded(Layer + 2, FVector2f(InnerPad + 1.f / PixelScale, FillY),
                FVector2f(FMath::Max(1.f, BaseW - 2.f / PixelScale), SheenH), FillR * 0.6f, BaseSheen);
        }

        // 3. Gain extension (emerald) OR Drawback hatched span (crimson) + reference tick
        if (Tick01 >= 0.f)
        {
            const float RefClamped = FMath::Clamp(Tick01, 0.f, 1.f);
            if (Current01 > RefClamped + 0.006f && DeltaTone >= 0)
            {
                const float StartX = InnerPad + UsableW * RefClamped;
                const float GainW = FMath::Clamp(UsableW * (Current01 - RefClamped), 3.f / PixelScale, UsableW - (StartX - InnerPad));
                DrawRounded(
                    Layer + 2,
                    FVector2f(StartX - 1.f / PixelScale, TrackY - 1.5f / PixelScale),
                    FVector2f(GainW + 2.f / PixelScale, TrackH + 3.f / PixelScale),
                    Radius,
                    ColdSteelUI::ItemTooltipPositive.CopyWithNewOpacity(0.24f));
                DrawRounded(
                    Layer + 3,
                    FVector2f(StartX, FillY),
                    FVector2f(GainW, FillH),
                    FillR,
                    ColdSteelUI::ItemTooltipPositive);
            }
            else if (RefClamped > Current01 + 0.006f && DeltaTone < 0)
            {
                const float StartX = InnerPad + UsableW * Current01;
                const float LossW = FMath::Clamp(UsableW * (RefClamped - Current01), 3.f / PixelScale, UsableW - (StartX - InnerPad));
                DrawRounded(
                    Layer + 2,
                    FVector2f(StartX, FillY),
                    FVector2f(LossW, FillH),
                    FillR,
                    FLinearColor::FromSRGBColor(FColor(126, 32, 46, 220)));

                const float DashW = 2.6f / PixelScale;
                const float Pitch = 5.4f / PixelScale;
                for (float X = StartX + 1.f / PixelScale; X < StartX + LossW - 1.f / PixelScale; X += Pitch)
                {
                    const float SegW = FMath::Min(DashW, StartX + LossW - X);
                    if (SegW <= 0.5f) break;
                    DrawRounded(
                        Layer + 3,
                        FVector2f(X, FillY),
                        FVector2f(SegW, FillH),
                        1.2f / PixelScale,
                        ColdSteelUI::ItemTooltipNegative);
                }
            }

            // 4. Crisp vertical reference tick mark
            const float TickW = 1.6f / PixelScale;
            const float TickH = 11.5f / PixelScale;
            const float TickX = FMath::Clamp(InnerPad + UsableW * RefClamped - TickW * 0.5f, 0.f, Size.X - TickW);
            const float TickY = (Size.Y - TickH) * 0.5f;
            DrawRounded(
                Layer + 4,
                FVector2f(TickX, TickY),
                FVector2f(TickW, TickH),
                0.8f / PixelScale,
                FLinearColor::FromSRGBColor(FColor(238, 244, 255, 220)));
        }

        return Layer + 4;
    }

private:
    float Base01 = 0.5f;
    float Current01 = 0.5f;
    float Tick01 = -1.f;
    uint8 BarStyle = 0;
    int32 DeltaTone = 0;
    float PixelScale = 1.f;
};

/**
 * Smart weapon/item icon display inside rounded showcase racks and pedestals:
 * Aspect-fits any live render-target or static PNG brush, and automatically rotates
 * portrait long weapons (swords, staves, polearms with H > 1.35*W) horizontally by +-90 deg
 * when displayed inside a wide showcase banner.
 */
class SColdSteelShowcaseIcon final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SColdSteelShowcaseIcon)
        : _bAutoRotatePortrait(false)
        , _PortraitAngleDeg(90.f)
    {}
        SLATE_ARGUMENT(bool, bAutoRotatePortrait)
        SLATE_ARGUMENT(float, PortraitAngleDeg)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        bAutoRotatePortrait = Args._bAutoRotatePortrait;
        PortraitAngleDeg = Args._PortraitAngleDeg;
        Brush.DrawAs = ESlateBrushDrawType::NoDrawType;
        SetCanTick(false);
    }

    void SetAutoRotate(bool bEnable, float InPortraitAngleDeg = 90.f)
    {
        if (bAutoRotatePortrait != bEnable || !FMath::IsNearlyEqual(PortraitAngleDeg, InPortraitAngleDeg))
        {
            bAutoRotatePortrait = bEnable;
            PortraitAngleDeg = InPortraitAngleDeg;
            Invalidate(EInvalidateWidgetReason::Paint);
        }
    }

    void SetBrush(const FSlateBrush& InBrush)
    {
        Brush = InBrush;
        bHasImage = (Brush.GetResourceObject() != nullptr);
        Invalidate(EInvalidateWidgetReason::Paint);
    }

    void SetTexture(UTexture2D* Texture)
    {
        if (!Texture)
        {
            Brush.SetResourceObject(nullptr);
            Brush.DrawAs = ESlateBrushDrawType::NoDrawType;
            bHasImage = false;
        }
        else
        {
            Brush = FSlateBrush();
            Brush.SetResourceObject(Texture);
            Brush.ImageSize = FVector2D(Texture->GetSizeX(), Texture->GetSizeY());
            Brush.DrawAs = ESlateBrushDrawType::Image;
            bHasImage = true;
        }
        Invalidate(EInvalidateWidgetReason::Paint);
    }

    UObject* GetResourceObject() const { return Brush.GetResourceObject(); }

    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D::ZeroVector; }

    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& Geometry, const FSlateRect&,
        FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool) const override
    {
        if (!bHasImage || !Brush.GetResourceObject()) return Layer;
        const FVector2f Box = FVector2f(Geometry.GetLocalSize());
        if (Box.X <= 2.f || Box.Y <= 2.f) return Layer;

        FVector2f TexSize = FVector2f(Brush.ImageSize);
        if (const auto* Tex = Cast<UTexture2D>(Brush.GetResourceObject()))
        {
            if (Tex->GetSizeX() > 0 && Tex->GetSizeY() > 0)
            {
                TexSize = FVector2f(float(Tex->GetSizeX()), float(Tex->GetSizeY()));
            }
        }
        if (TexSize.X <= 1.f || TexSize.Y <= 1.f) TexSize = FVector2f(128.f, 128.f);

        const FLinearColor Tint = Style.GetColorAndOpacityTint();
        const bool bWideBox = Box.X > Box.Y * 1.25f;
        const bool bPortraitTex = TexSize.Y > TexSize.X * 1.35f;

        if (bAutoRotatePortrait && bWideBox && bPortraitTex)
        {
            const float Fit = FMath::Min(Box.Y / TexSize.X, Box.X / TexSize.Y);
            const float DrawW = TexSize.X * Fit;
            const float DrawH = TexSize.Y * Fit;
            const float OffX = (Box.X - DrawW) * 0.5f;
            const float OffY = (Box.Y - DrawH) * 0.5f;
            const float AngleRad = FMath::DegreesToRadians(PortraitAngleDeg);
            FSlateDrawElement::MakeRotatedBox(
                Out, Layer,
                Geometry.ToPaintGeometry(FVector2f(DrawW, DrawH), FSlateLayoutTransform(FVector2f(OffX, OffY))),
                &Brush, ESlateDrawEffect::None, AngleRad,
                TOptional<FVector2f>(), FSlateDrawElement::RelativeToElement, Tint);
        }
        else
        {
            const float Fit = FMath::Min(Box.X / TexSize.X, Box.Y / TexSize.Y);
            const float DrawW = TexSize.X * Fit;
            const float DrawH = TexSize.Y * Fit;
            const float OffX = (Box.X - DrawW) * 0.5f;
            const float OffY = (Box.Y - DrawH) * 0.5f;
            FSlateDrawElement::MakeBox(
                Out, Layer,
                Geometry.ToPaintGeometry(FVector2f(DrawW, DrawH), FSlateLayoutTransform(FVector2f(OffX, OffY))),
                &Brush, ESlateDrawEffect::None, Tint);
        }

        return Layer;
    }

private:
    FSlateBrush Brush;
    bool bHasImage = false;
    bool bAutoRotatePortrait = false;
    float PortraitAngleDeg = 90.f;
};

/**
 * Compact rarity-colored slot progress pips for Hover Tooltip modification summary:
 * - Each installed slot renders as a rounded capsule in its tier accent (Legendary red / Special gold / Common steel)
 * - Uninstalled slots render as recessed slate capsules so X/Y fill ratio reads at a glance
 * - Zero Tick, pure client Slate paint, DPI-scaled via PixelScale
 */
class SColdSteelModSlotPips final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SColdSteelModSlotPips)
        : _TotalSlots(0)
        , _PixelScale(1.f)
    {}
        SLATE_ARGUMENT(TArray<uint8>, FilledTiers)
        SLATE_ARGUMENT(int32, TotalSlots)
        SLATE_ARGUMENT(float, PixelScale)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        FilledTiers = Args._FilledTiers;
        TotalSlots = FMath::Clamp(Args._TotalSlots, 0, 16);
        PixelScale = FMath::Max(0.1f, Args._PixelScale);
        SetCanTick(false);
    }

    virtual FVector2D ComputeDesiredSize(float) const override
    {
        if (TotalSlots <= 0) return FVector2D::ZeroVector;
        const float PipW = (TotalSlots <= 6 ? 10.f : 8.f) / PixelScale;
        const float Gap = 3.f / PixelScale;
        const float H = 12.f / PixelScale;
        const float W = TotalSlots * PipW + FMath::Max(0, TotalSlots - 1) * Gap + 2.f / PixelScale;
        return FVector2D(W, H);
    }

    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& Geometry, const FSlateRect&,
        FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool) const override
    {
        if (TotalSlots <= 0) return Layer;
        const FVector2f Local = FVector2f(Geometry.GetLocalSize());
        const FLinearColor StyleTint = Style.GetColorAndOpacityTint();

        const float PipW = (TotalSlots <= 6 ? 10.f : 8.f) / PixelScale;
        const float PipH = 5.f / PixelScale;
        const float Gap = 3.f / PixelScale;
        const float Radius = 2.f / PixelScale;
        const float StartX = 1.f / PixelScale;
        const float Y0 = (Local.Y - PipH) * 0.5f;

        auto DrawBox = [&](int32 DrawLayer, FVector2f Pos, FVector2f Dim, float R,
            const FLinearColor& Fill, const FLinearColor& Outline = FLinearColor::Transparent, float OutlineW = 0.f)
        {
            FSlateBrush B = ColdSteelUI::RoundedBrush(FLinearColor::White, R, Outline, OutlineW);
            B.OutlineSettings.bUseBrushTransparency = false;
            FSlateDrawElement::MakeBox(
                Out, DrawLayer,
                Geometry.ToPaintGeometry(Dim, FSlateLayoutTransform(Pos)),
                &B, ESlateDrawEffect::None, Fill * StyleTint);
        };

        for (int32 I = 0; I < TotalSlots; ++I)
        {
            const float Px = StartX + I * (PipW + Gap);
            if (I < FilledTiers.Num())
            {
                const uint8 Tier = FilledTiers[I];
                const FLinearColor Accent =
                    Tier >= 2 ? FLinearColor::FromSRGBColor(FColor(255, 72, 86, 255)) :
                    Tier == 1 ? FLinearColor::FromSRGBColor(FColor(255, 198, 72, 255)) :
                                FLinearColor::FromSRGBColor(FColor(162, 184, 214, 255));
                if (Tier >= 1)
                {
                    const float Halo = 1.f / PixelScale;
                    DrawBox(Layer, FVector2f(Px - Halo, Y0 - Halo), FVector2f(PipW + Halo * 2.f, PipH + Halo * 2.f),
                        3.f / PixelScale, Accent.CopyWithNewOpacity(0.28f));
                }
                DrawBox(Layer + 1, FVector2f(Px, Y0), FVector2f(PipW, PipH), Radius, Accent);
            }
            else
            {
                DrawBox(Layer, FVector2f(Px, Y0), FVector2f(PipW, PipH), Radius,
                    FLinearColor::FromSRGBColor(FColor(140, 164, 198, 34)),
                    FLinearColor::FromSRGBColor(FColor(140, 164, 198, 66)), 1.f / PixelScale);
            }
        }
        return Layer + 2;
    }

private:
    TArray<uint8> FilledTiers;
    int32 TotalSlots = 0;
    float PixelScale = 1.f;
};
