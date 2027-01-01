#include "FishingHUDWidget.h"
#include "FishingComponent.h"
#include "../UI/ColdSteelUIStyle.h"
#include "Engine/Texture2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "HAL/FileManager.h"
#include "ImageUtils.h"
#include "Interfaces/ISlateRHIRendererModule.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "Rendering/DrawElements.h"
#include "RenderingThread.h"
#include "Slate/WidgetRenderer.h"
#include "Styling/CoreStyle.h"

namespace
{
    // Frozen ColdSteel Design System typography tiers (Docs/UI/ui-cold-steel-design-system.md §4).
    // Widget sits inside a 1:1 physical-pixel SDPIScaler (1 / ViewportScale), so Slate Points = Pixels * 0.75f.
    namespace FishingSpec
    {
        constexpr float FontHeroPx   = 24.f;
        constexpr float FontTitlePx  = 20.f;
        constexpr float FontHeaderPx = 16.f;
        constexpr float FontBodyPx   = 14.f;
        constexpr float FontMetaPx   = 12.f;

        constexpr float PxToPt       = 0.75f;
        constexpr float CardRadius   = ColdSteelUI::CardRadius; // 8px
        constexpr float KeycapH      = 20.f;
        constexpr float KeycapRadius = 4.f;

        // Hard clearance above bottom Hotbar (48px + 14px) + Stamina bar (~42px) = 104px occupied!
        constexpr float ActionBarBottomY  = 126.f;
        constexpr float StatusPillBottomY = 168.f;
        constexpr float FightCardBottomY  = 172.f;
        // Clear of Right Nav Rail (~76px) and Bottom-Right Weapon/Ammo Card (~128px height)!
        constexpr float TrophyRightPad    = 92.f;
        constexpr float TrophyBottomPad   = 146.f;

        static_assert(FontHeroPx == 24.f && FontTitlePx == 20.f && FontHeaderPx == 16.f && FontBodyPx == 14.f && FontMetaPx == 12.f,
            "Fishing HUD must strictly adhere to ColdSteel 24/20/16/14/12px typography tiers.");
    }

    FSlateFontInfo CSFont(float Pixels, ColdSteelUI::ETextWeight Weight = ColdSteelUI::ETextWeight::Regular)
    {
        return ColdSteelUI::TextFont(Pixels * FishingSpec::PxToPt, Weight);
    }

    FSlateFontInfo CSNumFont(float Pixels, bool bBold = true)
    {
        return ColdSteelUI::NumberFont(Pixels * FishingSpec::PxToPt, bBold);
    }

    FLinearColor WithAlpha(const FLinearColor& C, float Alpha)
    {
        return FLinearColor(C.R, C.G, C.B, C.A * FMath::Clamp(Alpha, 0.f, 1.f));
    }

    // IMPORTANT: UE5 FSlateDrawElement::MakeBox uses its InTint argument (NOT InBrush->TintColor)
    // as the fill tint! Always build the RoundedBox brush with White fill and pass FillColor into InTint!
    void DrawRoundedBox(
        FSlateWindowElementList& Out, int32 Layer, const FGeometry& Geo,
        const FVector2D& Pos, const FVector2D& Size,
        const FLinearColor& FillColor, const FVector4& CornerRadii,
        const FLinearColor& BorderColor = FLinearColor::Transparent, float BorderWidth = 0.f)
    {
        if (Size.X <= 0.5f || Size.Y <= 0.5f) return;
        const FSlateBrush Brush = ColdSteelUI::RoundedBrushCorners(FLinearColor::White, CornerRadii, BorderColor, BorderWidth);
        FSlateDrawElement::MakeBox(
            Out, Layer, Geo.ToPaintGeometry(Size, FSlateLayoutTransform(Pos)),
            &Brush, ESlateDrawEffect::None, FillColor);
    }

    void DrawRoundedBoxUniform(
        FSlateWindowElementList& Out, int32 Layer, const FGeometry& Geo,
        const FVector2D& Pos, const FVector2D& Size,
        const FLinearColor& FillColor, float Radius,
        const FLinearColor& BorderColor = FLinearColor::Transparent, float BorderWidth = 0.f)
    {
        DrawRoundedBox(Out, Layer, Geo, Pos, Size, FillColor, FVector4(Radius, Radius, Radius, Radius), BorderColor, BorderWidth);
    }

    const FLinearColor GlassFill        = FLinearColor::FromSRGBColor(FColor(16, 19, 24, 218));
    const FLinearColor GlassBorder      = FLinearColor::FromSRGBColor(FColor(218, 222, 228, 66));
    const FLinearColor SlotRecessed     = FLinearColor::FromSRGBColor(FColor(12, 14, 18, 242));
    const FLinearColor KeycapBg         = FLinearColor::FromSRGBColor(FColor(24, 21, 15, 232));
    const FLinearColor KeycapBorder     = FLinearColor::FromSRGBColor(FColor(206, 176, 114, 215));
    const FLinearColor TextShadowCol    = FLinearColor(0.f, 0.f, 0.f, 0.85f);

    const FLinearColor BarGoldDeep      = FLinearColor::FromSRGBColor(FColor(138, 112, 66, 255));
    const FLinearColor BarGoldLight     = FLinearColor::FromSRGBColor(FColor(232, 211, 154, 255));
    const FLinearColor BarDangerDeep    = FLinearColor::FromSRGBColor(FColor(172, 42, 46, 255));
    const FLinearColor BarDangerLight   = FLinearColor::FromSRGBColor(FColor(250, 96, 100, 255));
    const FLinearColor BarTealDeep      = FLinearColor::FromSRGBColor(FColor(54, 146, 120, 255));
    const FLinearColor BarTealLight     = FLinearColor::FromSRGBColor(FColor(104, 213, 173, 255));

    FLinearColor TensionRampColor(float T01)
    {
        const float T = FMath::Clamp(T01, 0.f, 1.f);
        if (T < 0.48f) return FMath::Lerp(ColdSteelUI::Success, ColdSteelUI::HUDGoldLight, T / 0.48f);
        if (T < 0.78f) return FMath::Lerp(ColdSteelUI::HUDGoldLight, ColdSteelUI::Warning, (T - 0.48f) / 0.30f);
        return FMath::Lerp(ColdSteelUI::Warning, ColdSteelUI::Danger, (T - 0.78f) / 0.22f);
    }

    FVector2D MeasureStr(const FString& Text, const FSlateFontInfo& Font)
    {
        if (Text.IsEmpty() || !FSlateApplication::IsInitialized()) return FVector2D::ZeroVector;
        return FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(Text, Font);
    }
}

void SFishingHUDWidget::Construct(const FArguments& InArgs)
{
    SetVisibility(EVisibility::HitTestInvisible);
    CachedIconBrush.DrawAs = ESlateBrushDrawType::Image;
    CachedIconBrush.ImageSize = FVector2D(84.f, 84.f);
}

void SFishingHUDWidget::UpdateState(const FFishingHUDState& InState, float InPulseTimeSec)
{
    State = InState;
    PulseTimeSec = InPulseTimeSec;
    if (State.bShowCatchCard && !State.CaughtIconRelPath.IsEmpty())
    {
        EnsureCatchIconLoaded(State.CaughtIconRelPath);
    }
}

void SFishingHUDWidget::EnsureCatchIconLoaded(const FString& IconRelPath)
{
    if (CachedIconKey == IconRelPath && CachedIconTex.IsValid()) return;
    CachedIconKey = IconRelPath;
    CachedIconBrush.SetResourceObject(nullptr);
    CachedIconTex.Reset();

    // The fish catalog already includes Icons/Fishing/ in the data-relative path.
    const FString FullPath = FPaths::ProjectContentDir() / TEXT("ColdSteelData") / IconRelPath;
    if (UTexture2D* Tex = FImageUtils::ImportFileAsTexture2D(FullPath))
    {
        CachedIconTex.Reset(Tex);
        CachedIconBrush.SetResourceObject(Tex);
        CachedIconBrush.ImageSize = FVector2D(float(Tex->GetSizeX()), float(Tex->GetSizeY()));
    }
}

void SFishingHUDWidget::DrawArc(
    FSlateWindowElementList& Out, int32 Layer, const FGeometry& Geo,
    const FVector2D& Center, float Radius, float StartDeg, float EndDeg, int32 Segs,
    const FLinearColor& Color, float Thickness)
{
    if (Segs < 2 || FMath::IsNearlyEqual(StartDeg, EndDeg, 0.1f) || Color.A <= 0.01f) return;
    TArray<FVector2D> Pts;
    Pts.Reserve(Segs + 1);
    for (int32 i = 0; i <= Segs; ++i)
    {
        const float U = float(i) / float(Segs);
        const float Ang = FMath::DegreesToRadians(FMath::Lerp(StartDeg, EndDeg, U));
        Pts.Emplace(Center.X + FMath::Cos(Ang) * Radius, Center.Y + FMath::Sin(Ang) * Radius);
    }
    FSlateDrawElement::MakeLines(Out, Layer, Geo.ToPaintGeometry(), Pts, ESlateDrawEffect::None, Color, true, Thickness);
}

void SFishingHUDWidget::DrawColdSteelCard(
    FSlateWindowElementList& Out, int32 Layer, const FGeometry& Geo,
    const FVector2D& Pos, const FVector2D& Size, const FLinearColor& AccentColor,
    float Alpha, bool bCornerTicks, float Radius)
{
    if (Size.X < 4.f || Size.Y < 4.f || Alpha <= 0.01f) return;

    // 1. Soft dark drop shadow
    DrawRoundedBoxUniform(Out, Layer, Geo, Pos + FVector2D(-2.f, 2.5f), Size + FVector2D(4.f, 5.f),
        FLinearColor(0.f, 0.f, 0.f, 0.42f * Alpha), Radius + 2.f);

    // 2. Dark frosted obsidian card fill + crisp 1px rim
    DrawRoundedBoxUniform(Out, Layer + 1, Geo, Pos, Size,
        WithAlpha(GlassFill, Alpha), Radius, WithAlpha(GlassBorder, Alpha), 1.f);

    // 3. Top center-lit specular accent hairline
    const float SheenInset = FMath::Min(Radius + 2.f, float(Size.X) * 0.25f);
    const float SheenW = float(Size.X) - SheenInset * 2.f;
    if (SheenW > 8.f)
    {
        TArray<FSlateGradientStop> Stops;
        Stops.Emplace(FVector2f(0.f, 0.f), FLinearColor(AccentColor.R, AccentColor.G, AccentColor.B, 0.f));
        Stops.Emplace(FVector2f(SheenW * 0.5f, 0.f), FLinearColor(AccentColor.R, AccentColor.G, AccentColor.B, 0.68f * Alpha));
        Stops.Emplace(FVector2f(SheenW, 0.f), FLinearColor(AccentColor.R, AccentColor.G, AccentColor.B, 0.f));
        FSlateDrawElement::MakeGradient(
            Out, Layer + 2,
            Geo.ToPaintGeometry(FVector2D(SheenW, 1.35f), FSlateLayoutTransform(Pos + FVector2D(SheenInset, 0.5f))),
            Stops, Orient_Vertical, ESlateDrawEffect::None);
    }

    // 4. Delicate 6px ColdSteel corner L-brackets
    if (bCornerTicks)
    {
        const float L = 6.f;
        const FLinearColor TickCol(AccentColor.R, AccentColor.G, AccentColor.B, 0.80f * Alpha);
        const float x0 = float(Pos.X) + 1.f, y0 = float(Pos.Y) + 1.f;
        const float x1 = float(Pos.X + Size.X) - 1.f, y1 = float(Pos.Y + Size.Y) - 1.f;
        auto Corner = [&](const FVector2D& A, const FVector2D& B, const FVector2D& C)
        {
            TArray<FVector2D> Pts = { A, B, C };
            FSlateDrawElement::MakeLines(Out, Layer + 2, Geo.ToPaintGeometry(), Pts, ESlateDrawEffect::None, TickCol, true, 1.35f);
        };
        Corner(FVector2D(x0, y0 + L), FVector2D(x0, y0), FVector2D(x0 + L, y0));
        Corner(FVector2D(x1 - L, y0), FVector2D(x1, y0), FVector2D(x1, y0 + L));
        Corner(FVector2D(x0, y1 - L), FVector2D(x0, y1), FVector2D(x0 + L, y1));
        Corner(FVector2D(x1 - L, y1), FVector2D(x1, y1), FVector2D(x1, y1 - L));
    }
}

void SFishingHUDWidget::DrawSculptedBar(
    FSlateWindowElementList& Out, int32 Layer, const FGeometry& Geo,
    const FVector2D& Pos, const FVector2D& Size, float Ratio01,
    const FLinearColor& FillDeep, const FLinearColor& FillLight, float Alpha)
{
    if (Size.X <= 2.f || Size.Y <= 2.f || Alpha <= 0.01f) return;
    const float OuterR = FMath::Min(3.5f, float(Size.Y) * 0.42f);
    const float InnerR = FMath::Max(1.f, OuterR - 1.f);

    DrawRoundedBoxUniform(Out, Layer, Geo, Pos, Size,
        WithAlpha(SlotRecessed, Alpha), OuterR, WithAlpha(GlassBorder, 0.72f * Alpha), 1.f);

    const float Ratio = FMath::Clamp(Ratio01, 0.f, 1.f);
    const float InnerW = FMath::Max(0.f, (float(Size.X) - 2.f) * Ratio);
    const float InnerH = FMath::Max(1.f, float(Size.Y) - 2.f);
    if (InnerW > 1.f)
    {
        const FVector2D At = Pos + FVector2D(1.f, 1.f);
        TArray<FSlateGradientStop> FillStops;
        FillStops.Emplace(FVector2f(0.f, 0.f), WithAlpha(FillDeep, Alpha));
        FillStops.Emplace(FVector2f(InnerW, 0.f), WithAlpha(FillLight, Alpha));
        FSlateDrawElement::MakeGradient(
            Out, Layer + 1, Geo.ToPaintGeometry(FVector2D(InnerW, InnerH), FSlateLayoutTransform(At)),
            FillStops, Orient_Vertical, ESlateDrawEffect::None, FVector4f(InnerR));

        const float SheenH = FMath::Max(1.f, InnerH * 0.42f);
        TArray<FSlateGradientStop> SheenStops;
        SheenStops.Emplace(FVector2f(0.f, 0.f), FLinearColor(1.f, 1.f, 1.f, 0.24f * Alpha));
        SheenStops.Emplace(FVector2f(0.f, SheenH), FLinearColor(1.f, 1.f, 1.f, 0.02f * Alpha));
        FSlateDrawElement::MakeGradient(
            Out, Layer + 2, Geo.ToPaintGeometry(FVector2D(InnerW, SheenH), FSlateLayoutTransform(At)),
            SheenStops, Orient_Horizontal, ESlateDrawEffect::None, FVector4f(InnerR, InnerR, 0.f, 0.f));
    }
}

float SFishingHUDWidget::DrawKeycapHint(
    FSlateWindowElementList& Out, int32 Layer, const FGeometry& Geo,
    const FVector2D& TopLeft, const FString& KeyText, const FString& LabelText,
    const FLinearColor& LabelColor, float Alpha)
{
    const FSlateFontInfo KeyFont = CSFont(FishingSpec::FontMetaPx, ColdSteelUI::ETextWeight::Bold);
    const FSlateFontInfo LblFont = CSFont(FishingSpec::FontBodyPx, ColdSteelUI::ETextWeight::Regular);

    const FVector2D KeySz = MeasureStr(KeyText, KeyFont);
    const float CapW = FMath::Max(FishingSpec::KeycapH, float(KeySz.X) + 12.f);
    const float CapH = FishingSpec::KeycapH;

    DrawRoundedBoxUniform(Out, Layer, Geo, TopLeft, FVector2D(CapW, CapH),
        WithAlpha(KeycapBg, Alpha), FishingSpec::KeycapRadius, WithAlpha(KeycapBorder, Alpha), 1.f);

    DrawTextWithShadow(
        Out, Layer + 1, Geo,
        TopLeft + FVector2D(CapW * 0.5f, CapH * 0.5f),
        KeyText, KeyFont, WithAlpha(ColdSteelUI::HUDGoldLight, Alpha), true, true);

    float TotalW = CapW;
    if (!LabelText.IsEmpty())
    {
        const FVector2D LblSz = MeasureStr(LabelText, LblFont);
        DrawTextWithShadow(
            Out, Layer + 1, Geo,
            TopLeft + FVector2D(CapW + 7.f, CapH * 0.5f),
            LabelText, LblFont, WithAlpha(LabelColor, Alpha), false, true);
        TotalW += 7.f + float(LblSz.X);
    }
    return TotalW;
}

void SFishingHUDWidget::DrawTextWithShadow(
    FSlateWindowElementList& Out, int32 Layer, const FGeometry& Geo,
    const FVector2D& Pos, const FString& Text, const FSlateFontInfo& Font, const FLinearColor& Color,
    bool bCenterX, bool bCenterY)
{
    if (Text.IsEmpty() || Color.A <= 0.01f) return;
    const FVector2D Sz = MeasureStr(Text, Font);
    const FVector2D At(
        Pos.X - (bCenterX ? Sz.X * 0.5f : 0.f),
        Pos.Y - (bCenterY ? Sz.Y * 0.5f : 0.f));

    FSlateDrawElement::MakeText(
        Out, Layer, Geo.ToPaintGeometry(Sz, FSlateLayoutTransform(At + FVector2D(0.f, 1.f))),
        Text, Font, ESlateDrawEffect::None, FLinearColor(0.f, 0.f, 0.f, TextShadowCol.A * Color.A));
    FSlateDrawElement::MakeText(
        Out, Layer + 1, Geo.ToPaintGeometry(Sz, FSlateLayoutTransform(At)),
        Text, Font, ESlateDrawEffect::None, Color);
}

void SFishingHUDWidget::DrawChevronArrow(
    FSlateWindowElementList& Out, int32 Layer, const FGeometry& Geo,
    const FVector2D& Center, float DirSign, float Size, const FLinearColor& Color, float Thickness)
{
    DrawDirectionalChevron(Out, Layer, Geo, Center, (DirSign >= 0.f) ? 0.f : 180.f, Size, Color, Thickness);
}

void SFishingHUDWidget::DrawDirectionalChevron(
    FSlateWindowElementList& Out, int32 Layer, const FGeometry& Geo,
    const FVector2D& Center, float AngleDeg, float Size, const FLinearColor& Color, float Thickness)
{
    if (Color.A <= 0.01f) return;
    const float Rad = FMath::DegreesToRadians(AngleDeg);
    const FVector2D Fwd(FMath::Cos(Rad), FMath::Sin(Rad));
    const FVector2D Perp(-Fwd.Y, Fwd.X);
    TArray<FVector2D> Pts = {
        Center - Fwd * (Size * 0.42f) - Perp * (Size * 0.72f),
        Center + Fwd * (Size * 0.48f),
        Center - Fwd * (Size * 0.42f) + Perp * (Size * 0.72f),
    };
    FSlateDrawElement::MakeLines(Out, Layer, Geo.ToPaintGeometry(), Pts, ESlateDrawEffect::None, Color, true, Thickness);
}

void SFishingHUDWidget::DrawMouseLMBPrompt(
    FSlateWindowElementList& Out, int32 Layer, const FGeometry& Geo,
    const FVector2D& Center, bool bHoldMode, bool bActiveHeld, float AnimTimeSec,
    const FLinearColor& AccentColor, float Alpha)
{
    constexpr float BodyW = 48.f;
    constexpr float BodyH = 68.f;
    const FVector2D BodyPos(Center.X - BodyW * 0.5f, Center.Y - BodyH * 0.5f);
    const float SplitY = float(BodyPos.Y) + BodyH * 0.44f;

    float Press01 = 0.f;
    float RippleU = 0.f;
    if (!bHoldMode)
    {
        // Snappy click-tap rhythm (~3.0 clicks/sec): rapid press-down, expanding click impact wave, crisp release!
        const float Cycle = FMath::Fmod(FMath::Max(0.f, AnimTimeSec * 3.0f), 1.f);
        if (Cycle < 0.14f)      Press01 = FMath::SmoothStep(0.f, 1.f, Cycle / 0.14f);
        else if (Cycle < 0.38f) Press01 = 1.f;
        else if (Cycle < 0.64f) Press01 = 1.f - FMath::SmoothStep(0.f, 1.f, (Cycle - 0.38f) / 0.26f);
        else                    Press01 = 0.f;
        RippleU = Cycle;
    }
    else
    {
        if (bActiveHeld)
        {
            Press01 = 1.f;
            RippleU = FMath::Fmod(FMath::Max(0.f, AnimTimeSec * 1.4f), 1.f);
        }
        else
        {
            // Inviting HOLD animation: press down swiftly, HOLD SOLIDLY for 68% of cycle, brief release!
            const float Cycle = FMath::Fmod(FMath::Max(0.f, AnimTimeSec * 0.95f), 1.f);
            if (Cycle < 0.12f)      Press01 = FMath::SmoothStep(0.f, 1.f, Cycle / 0.12f);
            else if (Cycle < 0.80f) Press01 = 1.f;
            else if (Cycle < 0.92f) Press01 = 1.f - FMath::SmoothStep(0.f, 1.f, (Cycle - 0.80f) / 0.12f);
            else                    Press01 = 0.f;
            RippleU = FMath::Clamp((Cycle - 0.12f) / 0.68f, 0.f, 1.f);
        }
    }

    // 1. Expanding click-impact ripples (Bite Click mode) OR glowing emerald hold aura (Hold mode)
    const FVector2D LmbOrigin(BodyPos.X + BodyW * 0.24f, BodyPos.Y + BodyH * 0.18f);
    if (!bHoldMode)
    {
        for (int32 k = 0; k < 2; ++k)
        {
            const float U = FMath::Fmod(RippleU + k * 0.5f, 1.f);
            const float Fade = FMath::Pow(1.f - U, 1.4f) * Alpha;
            const float Rad = FMath::Lerp(14.f, 48.f, FMath::Pow(U, 0.72f));
            DrawArc(Out, Layer, Geo, LmbOrigin, Rad, 170.f, 305.f, 22, WithAlpha(AccentColor, 0.92f * Fade), 2.8f - 1.3f * U);
        }
        if (Press01 > 0.30f)
        {
            const float SparkA = Press01 * Alpha;
            for (float Deg : { 198.f, 228.f, 258.f })
            {
                const float R = FMath::DegreesToRadians(Deg);
                const FVector2D D(FMath::Cos(R), FMath::Sin(R));
                TArray<FVector2D> Ray = {
                    LmbOrigin + D * (17.f + 4.f * Press01),
                    LmbOrigin + D * (29.f + 8.f * Press01)
                };
                FSlateDrawElement::MakeLines(Out, Layer + 1, Geo.ToPaintGeometry(), Ray, ESlateDrawEffect::None, WithAlpha(FLinearColor::White, 0.95f * SparkA), true, 2.4f);
            }
        }
    }
    else
    {
        const float GlowPulse = bActiveHeld ? (0.85f + 0.15f * FMath::Sin(AnimTimeSec * 8.f)) : (0.35f + 0.65f * Press01);
        DrawArc(Out, Layer, Geo, Center, 43.f, 0.f, 360.f, 36, WithAlpha(AccentColor, 0.28f * GlowPulse * Alpha), 5.f);
    }

    // 2. Ergonomic dark obsidian mouse body + metallic rim
    DrawRoundedBox(Out, Layer + 1, Geo, BodyPos + FVector2D(-3.f, 3.f), FVector2D(BodyW + 6.f, BodyH + 6.f),
        FLinearColor(0.f, 0.f, 0.f, 0.52f * Alpha), FVector4(24.f, 24.f, 22.f, 22.f));

    DrawRoundedBox(Out, Layer + 2, Geo, BodyPos, FVector2D(BodyW, BodyH),
        WithAlpha(FLinearColor::FromSRGBColor(FColor(22, 26, 34, 246)), Alpha),
        FVector4(23.f, 23.f, 21.f, 21.f),
        WithAlpha(FLinearColor::LerpUsingHSV(FLinearColor(0.75f, 0.78f, 0.84f, 1.f), AccentColor, 0.50f), 0.95f * Alpha),
        1.9f);

    // 3. Animated Left Mouse Button (Top-Left Quadrant — visibly depresses & glows bright gold/emerald!)
    const float PressTravel = Press01 * (bHoldMode ? 2.8f : 3.8f);
    const FVector2D LmbPos(BodyPos.X + 2.5f, BodyPos.Y + 2.5f + PressTravel);
    const FVector2D LmbSize(BodyW * 0.5f - 4.0f, (SplitY - float(BodyPos.Y)) - 4.0f - PressTravel * 0.45f);
    const FLinearColor LmbFill = FMath::Lerp(
        FLinearColor(AccentColor.R, AccentColor.G, AccentColor.B, 0.36f * Alpha),
        FLinearColor::LerpUsingHSV(AccentColor, FLinearColor::White, bHoldMode ? 0.16f : 0.36f),
        Press01);
    DrawRoundedBox(Out, Layer + 3, Geo, LmbPos, LmbSize,
        WithAlpha(LmbFill, Alpha),
        FVector4(20.f, 2.f, 2.f, 2.f),
        WithAlpha(FLinearColor::White, (0.35f + 0.65f * Press01) * Alpha),
        1.2f);

    // Subtle right button dim charcoal tone so left button pops unmistakably
    const FVector2D RmbPos(BodyPos.X + BodyW * 0.5f + 1.5f, BodyPos.Y + 2.5f);
    const FVector2D RmbSize(BodyW * 0.5f - 4.0f, (SplitY - float(BodyPos.Y)) - 4.0f);
    DrawRoundedBox(Out, Layer + 3, Geo, RmbPos, RmbSize,
        WithAlpha(FLinearColor::FromSRGBColor(FColor(38, 43, 54, 185)), Alpha),
        FVector4(2.f, 20.f, 2.f, 2.f));

    // 4. Crisp partition seams + metallic scroll wheel pill
    const FLinearColor SeamCol = WithAlpha(FLinearColor(0.84f, 0.88f, 0.94f, 0.78f), Alpha);
    TArray<FVector2D> HSeam = { FVector2D(BodyPos.X + 2.5f, SplitY), FVector2D(BodyPos.X + BodyW - 2.5f, SplitY) };
    TArray<FVector2D> VSeam = { FVector2D(Center.X, BodyPos.Y + 2.5f), FVector2D(Center.X, SplitY) };
    FSlateDrawElement::MakeLines(Out, Layer + 4, Geo.ToPaintGeometry(), HSeam, ESlateDrawEffect::None, SeamCol, true, 1.35f);
    FSlateDrawElement::MakeLines(Out, Layer + 4, Geo.ToPaintGeometry(), VSeam, ESlateDrawEffect::None, SeamCol, true, 1.35f);

    DrawRoundedBoxUniform(Out, Layer + 5, Geo, FVector2D(Center.X - 2.5f, BodyPos.Y + 9.5f), FVector2D(5.f, 12.f),
        WithAlpha(FLinearColor::FromSRGBColor(FColor(186, 192, 204, 240)), Alpha), 2.5f,
        WithAlpha(SlotRecessed, Alpha), 1.f);

    // 5. Lower palm animation accent: Hold-down arrows in Hold mode, or subtle click pulse dot in Click mode
    if (bHoldMode)
    {
        const float HoldBounce = bActiveHeld ? 0.f : (2.4f * Press01);
        DrawDirectionalChevron(Out, Layer + 5, Geo, FVector2D(Center.X, SplitY + 13.f + HoldBounce), 90.f, 8.5f, WithAlpha(AccentColor, 0.98f * Alpha), 2.3f);
        DrawDirectionalChevron(Out, Layer + 5, Geo, FVector2D(Center.X, SplitY + 21.f + HoldBounce), 90.f, 6.5f, WithAlpha(AccentColor, 0.60f * Alpha), 1.7f);
    }
    else
    {
        // Subtle glowing downward press chevron inside palm synced with click
        DrawDirectionalChevron(Out, Layer + 5, Geo, FVector2D(Center.X, SplitY + 16.f + Press01 * 2.5f), 90.f, 7.f, WithAlpha(AccentColor, (0.45f + 0.55f * Press01) * Alpha), 2.f);
    }
}

int32 SFishingHUDWidget::OnPaint(
    const FPaintArgs& Args, const FGeometry& Geo, const FSlateRect& MyCullingRect,
    FSlateWindowElementList& Out, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const
{
    const bool bAnything = (State.Phase != EFishingPhase::Inactive) || State.bShowCatchCard || State.CalloutAlpha > 0.01f;
    if (!bAnything) return LayerId;

    const FVector2D View = Geo.GetLocalSize();
    if (View.X < 320.f || View.Y < 240.f) return LayerId;

    const float CX = float(View.X) * 0.5f;
    const float CY = float(View.Y) * 0.5f;
    int32 L = LayerId + 1;

    const FSlateFontInfo FontHero24    = CSFont(FishingSpec::FontHeroPx,   ColdSteelUI::ETextWeight::Bold);
    const FSlateFontInfo FontTitle20   = CSFont(FishingSpec::FontTitlePx,  ColdSteelUI::ETextWeight::Bold);
    const FSlateFontInfo FontHeader16  = CSFont(FishingSpec::FontHeaderPx, ColdSteelUI::ETextWeight::SemiBold);
    const FSlateFontInfo FontNum16B    = CSNumFont(FishingSpec::FontHeaderPx, true);
    const FSlateFontInfo FontBody14    = CSFont(FishingSpec::FontBodyPx,   ColdSteelUI::ETextWeight::Regular);
    const FSlateFontInfo FontBody14SB  = CSFont(FishingSpec::FontBodyPx,   ColdSteelUI::ETextWeight::SemiBold);
    const FSlateFontInfo FontMeta12    = CSFont(FishingSpec::FontMetaPx,   ColdSteelUI::ETextWeight::Regular);
    const FSlateFontInfo FontMeta12B   = CSFont(FishingSpec::FontMetaPx,   ColdSteelUI::ETextWeight::Bold);

    // =========================================================================
    // 1. READY / WAITINGBITE — SERENE SINGLE-LINE WATER STATUS PILL
    // =========================================================================
    if (State.Phase == EFishingPhase::Ready || State.Phase == EFishingPhase::WaitingBite)
    {
        const bool bValid = (State.Phase == EFishingPhase::WaitingBite) || State.bAimingValidWater;
        const FString MainTxt = (State.Phase == EFishingPhase::WaitingBite)
            ? (State.bFishInvestigating ? TEXT("鱼影靠近浮漂 · 留意咬钩") : TEXT("静候鱼讯中"))
            : (bValid
                ? FString::Printf(TEXT("%s  ·  水深 %.1f m"), *State.WaterZoneName, State.AimWaterDepthM)
                : TEXT("请面朝翠影湖或东溪水域"));

        const FLinearColor DotCol = (State.Phase == EFishingPhase::WaitingBite)
            ? (State.bFishInvestigating ? ColdSteelUI::HUDGoldLight : ColdSteelUI::Success)
            : (bValid ? ColdSteelUI::Success : ColdSteelUI::TextTertiary);

        const FVector2D TxtSz = MeasureStr(MainTxt, FontBody14SB);
        const float PillW = FMath::Max(196.f, float(TxtSz.X) + 44.f);
        const float PillH = 34.f;
        const FVector2D PillPos(CX - PillW * 0.5f, float(View.Y) - FishingSpec::StatusPillBottomY - PillH);

        DrawColdSteelCard(Out, L, Geo, PillPos, FVector2D(PillW, PillH), bValid ? ColdSteelUI::HUDGold : GlassBorder, 0.96f, false, 8.f);

        DrawRoundedBoxUniform(Out, L + 3, Geo, PillPos + FVector2D(14.f, (PillH - 7.f) * 0.5f), FVector2D(7.f, 7.f), DotCol, 3.5f);

        DrawTextWithShadow(
            Out, L + 3, Geo,
            PillPos + FVector2D(28.f, PillH * 0.5f),
            MainTxt, FontBody14SB,
            bValid ? ColdSteelUI::TextPrimary : ColdSteelUI::TextSecondary, false, true);
        L += 5;
    }

    // =========================================================================
    // 2. CHARGING CAST — SLEEK CURVED GOLD/EMERALD POWER ARC + DISTANCE READOUT
    // =========================================================================
    if (State.Phase == EFishingPhase::ChargingCast)
    {
        const FVector2D ArcCenter(CX, CY + 128.f);
        const float ArcR = 68.f;
        const float Charge = FMath::Clamp(State.CastCharge01, 0.f, 1.f);
        const FLinearColor FillCol = State.bAimingValidWater
            ? FMath::Lerp(ColdSteelUI::HUDGold, ColdSteelUI::Success, Charge)
            : ColdSteelUI::Warning;

        DrawArc(Out, L,     Geo, ArcCenter, ArcR, 205.f, 335.f, 36, FLinearColor(0.06f, 0.07f, 0.09f, 0.72f), 9.f);
        DrawArc(Out, L + 1, Geo, ArcCenter, ArcR, 205.f, 335.f, 36, WithAlpha(GlassBorder, 0.70f), 1.2f);
        DrawArc(Out, L + 2, Geo, ArcCenter, ArcR, 205.f, FMath::Lerp(205.f, 335.f, Charge), 32, FillCol, 5.5f);

        const float EndRad = FMath::DegreesToRadians(FMath::Lerp(205.f, 335.f, Charge));
        const FVector2D PipPos(ArcCenter.X + FMath::Cos(EndRad) * ArcR - 4.f, ArcCenter.Y + FMath::Sin(EndRad) * ArcR - 4.f);
        DrawRoundedBoxUniform(Out, L + 3, Geo, PipPos, FVector2D(8.f, 8.f), ColdSteelUI::HUDGoldLight, 4.f);

        const FString DistTxt = FString::Printf(TEXT("%.1f m"), State.CastRangeM);
        DrawTextWithShadow(Out, L + 3, Geo, ArcCenter + FVector2D(0.f, -26.f), DistTxt, FontTitle20, ColdSteelUI::TextPrimary, true, true);
        const FString SubTxt = State.bAimingValidWater
            ? FString::Printf(TEXT("%s · 深 %.1f m"), *State.WaterZoneName, State.AimWaterDepthM)
            : TEXT("落点未入水");
        DrawTextWithShadow(Out, L + 3, Geo, ArcCenter + FVector2D(0.f, -4.f), SubTxt, FontMeta12,
            State.bAimingValidWater ? ColdSteelUI::TextSecondary : ColdSteelUI::Warning, true, true);
        L += 5;
    }

    // =========================================================================
    // 3. BITE WINDOW — PURE ANIMATED MOUSE LEFT-CLICK ICON + COUNTDOWN RING (ZERO VERBOSE TEXT!)
    // =========================================================================
    if (State.Phase == EFishingPhase::BiteWindow)
    {
        const FVector2D RingC(CX, CY - 14.f);
        const float Rem = FMath::Clamp(State.BiteWindowRemaining01, 0.f, 1.f);
        const float Pulse = 1.f + 0.042f * FMath::Sin(PulseTimeSec * 20.f);
        const bool bGold = State.bInGoldenStrikeWindow;
        const FLinearColor RingCol = bGold ? ColdSteelUI::HUDGoldLight : ColdSteelUI::Warning;

        // Sleek dark obsidian circular backdrop disc for high outdoor readability
        const float DiscR = 57.f * Pulse;
        DrawRoundedBoxUniform(Out, L, Geo, RingC - FVector2D(DiscR, DiscR), FVector2D(DiscR * 2.f, DiscR * 2.f),
            FLinearColor::FromSRGBColor(FColor(14, 17, 22, 198)), DiscR, WithAlpha(RingCol, 0.30f), 1.f);

        // Concentric countdown strike ring + outer pulsing halo
        DrawArc(Out, L + 1, Geo, RingC, 59.f * Pulse, 0.f, 360.f, 48, FLinearColor(0.05f, 0.06f, 0.08f, 0.86f), 8.5f);
        DrawArc(Out, L + 2, Geo, RingC, 59.f * Pulse, -90.f, -90.f + 360.f * Rem, 44, RingCol, 5.5f);
        DrawArc(Out, L + 2, Geo, RingC, 68.f * Pulse, 0.f, 360.f, 48, WithAlpha(RingCol, 0.42f), 1.6f);

        // Animated Mouse Left-Click Icon centered inside countdown ring!
        DrawMouseLMBPrompt(Out, L + 3, Geo, RingC, false, false, PulseTimeSec, RingCol, 1.f);
        L += 10;
    }

    // =========================================================================
    // 4. SCHEME A 4-DIRECTION FIGHT COCKPIT — COMPASS / EXHAUSTED REEL + TENSION ARC + TELEMETRY CARD
    // =========================================================================
    if (State.Phase == EFishingPhase::Fighting)
    {
        const float T01 = FMath::Clamp(State.Tension01, 0.f, 1.f);
        const FLinearColor TCol = TensionRampColor(T01);
        const float DangerPulse = (T01 > 0.78f) ? (0.5f + 0.5f * FMath::Sin(PulseTimeSec * 20.f)) : 0.f;
        const bool bTired = (State.FightBehavior == EFishFightBehavior::TiredRest);
        const bool bLeap  = (State.FightBehavior == EFishFightBehavior::AirLeap);
        const bool bBurst = (State.FightBehavior == EFishFightBehavior::BurstRun);
        const bool bWrong = bBurst && State.bWrongPullDirection;

        // 4A. Refined Curved Tension Arc — drawn BEHIND card top edge so legs tuck cleanly into dashboard with ZERO text overlap!
        const float CardW = 384.f;
        const float CardH = 76.f;
        const FVector2D CardPos(CX - CardW * 0.5f, float(View.Y) - FishingSpec::FightCardBottomY - CardH);
        const FVector2D ArcC(CX, CardPos.Y + 76.f);
        const float ArcR = 104.f;
        constexpr float ArcA0 = 222.f;
        constexpr float ArcA1 = 318.f;

        DrawArc(Out, L,     Geo, ArcC, ArcR, ArcA0, ArcA1, 40, FLinearColor(0.05f, 0.06f, 0.08f, 0.85f), 10.f);
        DrawArc(Out, L + 1, Geo, ArcC, ArcR, ArcA0, ArcA1, 40, WithAlpha(GlassBorder, 0.70f), 1.2f);
        DrawArc(Out, L + 1, Geo, ArcC, ArcR, FMath::Lerp(ArcA0, ArcA1, 0.78f), ArcA1, 14, WithAlpha(ColdSteelUI::Danger, 0.36f), 6.f);

        for (float Frac : { 0.25f, 0.50f, 0.75f })
        {
            const float Rad = FMath::DegreesToRadians(FMath::Lerp(ArcA0, ArcA1, Frac));
            const FVector2D Dir(FMath::Cos(Rad), FMath::Sin(Rad));
            TArray<FVector2D> Tick = { ArcC + Dir * (ArcR - 6.5f), ArcC + Dir * (ArcR + 6.5f) };
            FSlateDrawElement::MakeLines(Out, L + 2, Geo.ToPaintGeometry(), Tick, ESlateDrawEffect::None, WithAlpha(ColdSteelUI::TextTertiary, 0.80f), true, 1.2f);
        }

        const float EndDeg = FMath::Lerp(ArcA0, ArcA1, T01);
        DrawArc(Out, L + 2, Geo, ArcC, ArcR, ArcA0, EndDeg, 36, TCol, 6.f + 1.5f * DangerPulse);
        const float PipRad = FMath::DegreesToRadians(EndDeg);
        const FVector2D PipAt(ArcC.X + FMath::Cos(PipRad) * ArcR - 4.5f, ArcC.Y + FMath::Sin(PipRad) * ArcR - 4.5f);
        DrawRoundedBoxUniform(Out, L + 3, Geo, PipAt, FVector2D(9.f, 9.f), FLinearColor::White, 4.5f, TCol, 1.5f);

        // 4B. ColdSteel Frosted Obsidian Fight Telemetry Card (384 x 76 px, drawn cleanly ABOVE arc legs!)
        const FLinearColor CardAccent = (T01 > 0.78f || bLeap || bWrong)
            ? ColdSteelUI::Danger
            : ((bTired || State.bCounterPullMatched) ? ColdSteelUI::Success : ColdSteelUI::HUDGold);
        DrawColdSteelCard(Out, L + 4, Geo, CardPos, FVector2D(CardW, CardH), CardAccent, 0.96f, true, FishingSpec::CardRadius);

        const FString PhaseLbl = bLeap
            ? TEXT("跃水挣扎")
            : (bTired
                ? (State.bReeling ? TEXT("脱力 · 收线中") : TEXT("脱力 · 长按收线"))
                : (bWrong
                    ? TEXT("方向错误 · 回体!")
                    : (State.bCounterPullMatched ? TEXT("反向控线中") : TEXT("冲刺 · 反向拉扯"))));
        const FLinearColor PhaseCol = (bLeap || bWrong)
            ? ColdSteelUI::Danger
            : ((bTired || State.bCounterPullMatched) ? ColdSteelUI::Success : ColdSteelUI::HUDGoldLight);

        DrawTextWithShadow(Out, L + 7, Geo, CardPos + FVector2D(16.f, 18.f), PhaseLbl, FontBody14SB, PhaseCol, false, true);
        DrawTextWithShadow(Out, L + 7, Geo, CardPos + FVector2D(CardW * 0.55f, 18.f),
            FString::Printf(TEXT("张力 %d%%"), FMath::RoundToInt(T01 * 100.f)), FontNum16B, TCol, true, true);
        const FString DistTxt = FString::Printf(TEXT("距岸 %.1f m"), State.DistanceToShoreM);
        const FVector2D DistSz = MeasureStr(DistTxt, FontBody14SB);
        DrawTextWithShadow(Out, L + 7, Geo, CardPos + FVector2D(CardW - 16.f - DistSz.X, 18.f), DistTxt, FontBody14SB, ColdSteelUI::TextPrimary, false, true);

        const float HalfBarW = (CardW - 48.f) * 0.5f;
        const float BarY = float(CardPos.Y) + 54.f;
        const float ReelProgress = 1.f - FMath::Clamp((State.DistanceToShoreM - 1.85f) / FMath::Max(2.f, State.InitialDistanceM - 1.85f), 0.f, 1.f);

        const bool bRecoverWarn = bWrong || (State.bFishRecoveringStamina && State.WrongPullEscape01 > 0.12f);
        const FString StamLbl = bRecoverWarn ? TEXT("鱼体力 ▲ 恢复中") : TEXT("鱼体力");
        const FLinearColor StamLblCol = bRecoverWarn ? ColdSteelUI::Danger : ColdSteelUI::TextSecondary;
        DrawTextWithShadow(Out, L + 7, Geo, FVector2D(CardPos.X + 16.f, BarY - 13.f), StamLbl, FontMeta12B, StamLblCol, false, true);
        DrawSculptedBar(Out, L + 7, Geo, FVector2D(CardPos.X + 16.f, BarY), FVector2D(HalfBarW, 7.5f), State.FishStamina01,
            bRecoverWarn ? BarDangerDeep : BarGoldDeep, bRecoverWarn ? BarDangerLight : BarGoldLight, 1.f);

        const float RightBarX = float(CardPos.X) + 16.f + HalfBarW + 16.f;
        DrawTextWithShadow(Out, L + 7, Geo, FVector2D(RightBarX, BarY - 13.f), TEXT("收线进度"), FontMeta12, ColdSteelUI::TextSecondary, false, true);
        DrawSculptedBar(Out, L + 7, Geo, FVector2D(RightBarX, BarY), FVector2D(HalfBarW, 7.5f), ReelProgress, BarTealDeep, BarTealLight, 1.f);

        // 4C. Center-Lower Interactive Widget Area (strictly >= 26px clear above Tension Arc apex on both 720p and 1080p!)
        const FVector2D CompassC(CX, CardPos.Y - 152.f);

        if (bBurst && !State.RecommendedPullDir2D.IsNearlyZero())
        {
            // --- 4-DIRECTION COUNTER-PULL COMPASS RING (↑ W / ↓ S / ← A / → D + LIVE 2D PULL CURSOR) ---
            constexpr float CompR = 46.f;
            const FVector2D Req = State.RecommendedPullDir2D.GetSafeNormal();
            const FVector2D ScreenReq(Req.X, -Req.Y);
            const float ReqScreenAngDeg = FMath::RadiansToDegrees(FMath::Atan2(float(ScreenReq.Y), float(ScreenReq.X)));

            const float WrongFlash = bWrong ? (0.55f + 0.45f * FMath::Sin(PulseTimeSec * 22.f)) : 0.f;
            const FLinearColor ActiveCol = State.bCounterPullMatched
                ? ColdSteelUI::Success
                : (bWrong ? FMath::Lerp(ColdSteelUI::HUDGoldLight, ColdSteelUI::Warning, WrongFlash) : ColdSteelUI::HUDGoldLight);

            // Dark translucent circular obsidian disc + fine crosshairs
            DrawRoundedBoxUniform(Out, L + 5, Geo, CompassC - FVector2D(CompR, CompR), FVector2D(CompR * 2.f, CompR * 2.f),
                FLinearColor::FromSRGBColor(FColor(14, 17, 22, 198)), CompR,
                WithAlpha(State.bCounterPullMatched ? ColdSteelUI::Success : (bWrong ? ColdSteelUI::Danger : GlassBorder), 0.78f), 1.6f);

            const FLinearColor CrossCol(0.75f, 0.78f, 0.84f, 0.22f);
            FSlateDrawElement::MakeLines(Out, L + 6, Geo.ToPaintGeometry(), { CompassC - FVector2D(CompR - 8.f, 0.f), CompassC + FVector2D(CompR - 8.f, 0.f) }, ESlateDrawEffect::None, CrossCol, true, 1.f);
            FSlateDrawElement::MakeLines(Out, L + 6, Geo.ToPaintGeometry(), { CompassC - FVector2D(0.f, CompR - 8.f), CompassC + FVector2D(0.f, CompR - 8.f) }, ESlateDrawEffect::None, CrossCol, true, 1.f);

            // Glowing 90-deg target directional wedge arc on compass rim!
            DrawArc(Out, L + 7, Geo, CompassC, CompR, ReqScreenAngDeg - 44.f, ReqScreenAngDeg + 44.f, 24, ActiveCol, State.bCounterPullMatched ? 6.5f : 5.5f);
            DrawArc(Out, L + 7, Geo, CompassC, CompR + 6.f, ReqScreenAngDeg - 36.f, ReqScreenAngDeg + 36.f, 18, WithAlpha(ActiveCol, 0.45f), 2.f);

            // Crimson Escape Danger Outer Ring whenever sustained wrong pull builds escape risk!
            if (State.WrongPullEscape01 > 0.05f)
            {
                const float EscSweep = 360.f * FMath::Clamp(State.WrongPullEscape01, 0.f, 1.f);
                DrawArc(Out, L + 7, Geo, CompassC, CompR + 11.f, -90.f, -90.f + EscSweep, 36,
                    WithAlpha(ColdSteelUI::Danger, 0.78f + 0.22f * WrongFlash), 3.8f);
            }

            struct FDirSlot { FVector2D MathDir; float ScreenDeg; const TCHAR* Key; const TCHAR* ShortAct; };
            static const FDirSlot kSlots[4] = {
                { FVector2D( 1.f,  0.f),   0.f, TEXT("D"), TEXT("右拉") },
                { FVector2D(-1.f,  0.f), 180.f, TEXT("A"), TEXT("左拉") },
                { FVector2D( 0.f,  1.f), -90.f, TEXT("W"), TEXT("上提") },
                { FVector2D( 0.f, -1.f),  90.f, TEXT("S"), TEXT("下拉") },
            };

            const FVector2D Pull2D = State.PlayerPullInput2D;
            const float PullLen = float(Pull2D.Size());
            const FVector2D PullUnit = (PullLen > 0.15f) ? (Pull2D / PullLen) : FVector2D::ZeroVector;
            const float Wave01 = FMath::Fmod(FMath::Max(0.f, PulseTimeSec * 2.2f), 1.f);

            for (const FDirSlot& Slot : kSlots)
            {
                const bool bIsTarget = (FVector2D::DotProduct(Req, Slot.MathDir) > 0.70f);
                const bool bIsWrongPulled = bWrong && !bIsTarget && (FVector2D::DotProduct(PullUnit, Slot.MathDir) > 0.55f);
                const FVector2D ScDir(Slot.MathDir.X, -Slot.MathDir.Y);

                if (bIsTarget)
                {
                    const float Slide = 8.f * FMath::Sin(Wave01 * PI);
                    const FVector2D BaseAt = CompassC + ScDir * (CompR + 16.f + Slide * 0.45f);
                    DrawDirectionalChevron(Out, L + 8, Geo, BaseAt, Slot.ScreenDeg, 15.f, ActiveCol, 3.0f);
                    DrawDirectionalChevron(Out, L + 8, Geo, BaseAt + ScDir * (10.f + Slide * 0.55f), Slot.ScreenDeg, 11.f, WithAlpha(ActiveCol, 0.75f), 2.2f);

                    const FString ActStr = State.bCounterPullMatched ? TEXT("控线") : FString(Slot.ShortAct);
                    const FVector2D LblSz = MeasureStr(ActStr, FontBody14SB);
                    const float BadgeW = 24.f + 7.f + float(LblSz.X) + 16.f;
                    const float BadgeH = 26.f;
                    FVector2D BadgeCenter = CompassC + ScDir * (CompR + 40.f);
                    if (FMath::Abs(ScDir.X) > 0.5f) BadgeCenter.X += ScDir.X * (BadgeW * 0.5f - 6.f);
                    else                            BadgeCenter.Y += ScDir.Y * (BadgeH * 0.5f - 2.f);
                    const FVector2D BadgePos(BadgeCenter.X - BadgeW * 0.5f, BadgeCenter.Y - BadgeH * 0.5f);
                    DrawColdSteelCard(Out, L + 8, Geo, BadgePos, FVector2D(BadgeW, BadgeH), ActiveCol, 0.96f, false, 6.f);
                    DrawKeycapHint(Out, L + 11, Geo, BadgePos + FVector2D(8.f, 3.f), Slot.Key, ActStr, ActiveCol, 1.f);
                }
                else if (bIsWrongPulled)
                {
                    DrawArc(Out, L + 7, Geo, CompassC, CompR, Slot.ScreenDeg - 36.f, Slot.ScreenDeg + 36.f, 16, WithAlpha(ColdSteelUI::Danger, 0.92f), 5.f);
                    const FVector2D WarnAt = CompassC + ScDir * (CompR + 15.f);
                    DrawDirectionalChevron(Out, L + 8, Geo, WarnAt, Slot.ScreenDeg, 12.f, ColdSteelUI::Danger, 2.8f);
                }
                else
                {
                    // Subtle inactive cardinal hint (chevron + dim W/A/S/D letter inside rim so 4-way design is clear!)
                    DrawDirectionalChevron(Out, L + 7, Geo, CompassC + ScDir * (CompR + 12.f), Slot.ScreenDeg, 8.f, FLinearColor(0.75f, 0.79f, 0.86f, 0.30f), 1.5f);
                    DrawTextWithShadow(Out, L + 7, Geo, CompassC + ScDir * (CompR - 14.f), Slot.Key, FontMeta12, FLinearColor(0.75f, 0.79f, 0.86f, 0.34f), true, true);
                }
            }

            // Live 2D Rod-Pull Vector Tether + Cursor Dot inside the compass!
            const FVector2D CursorAt = CompassC + FVector2D(Pull2D.X, -Pull2D.Y) * (CompR - 11.f);
            const FLinearColor CurCol = State.bCounterPullMatched
                ? ColdSteelUI::Success
                : (bWrong ? ColdSteelUI::Danger : ColdSteelUI::TextPrimary);
            if (PullLen > 0.08f)
            {
                FSlateDrawElement::MakeLines(Out, L + 8, Geo.ToPaintGeometry(), { CompassC, CursorAt }, ESlateDrawEffect::None, WithAlpha(CurCol, 0.90f), true, 2.6f);
            }
            DrawRoundedBoxUniform(Out, L + 8, Geo, CompassC - FVector2D(3.f, 3.f), FVector2D(6.f, 6.f), FLinearColor(0.88f, 0.90f, 0.94f, 0.65f), 3.f);
            DrawRoundedBoxUniform(Out, L + 9, Geo, CursorAt - FVector2D(6.f, 6.f), FVector2D(12.f, 12.f), CurCol, 6.f, FLinearColor::White, 1.5f);
        }
        else if (bTired)
        {
            // --- EXHAUSTED (`TiredRest`) ANIMATED HOLD-LMB MOUSE PROMPT ("长按左键收线")! ---
            constexpr float ReelR = 54.f;
            const FLinearColor ReelCol = State.bReeling ? FLinearColor::LerpUsingHSV(ColdSteelUI::Success, ColdSteelUI::HUDGoldLight, 0.25f) : ColdSteelUI::Success;
            const float SpinRate = State.bReeling ? 320.f : 125.f;
            const float SpinDeg = FMath::Fmod(PulseTimeSec * SpinRate, 360.f);

            DrawRoundedBoxUniform(Out, L + 5, Geo, CompassC - FVector2D(ReelR, ReelR), FVector2D(ReelR * 2.f, ReelR * 2.f),
                FLinearColor::FromSRGBColor(FColor(12, 20, 18, 204)), ReelR, WithAlpha(ReelCol, 0.50f), 1.6f);

            DrawArc(Out, L + 6, Geo, CompassC, ReelR, SpinDeg, SpinDeg + 115.f, 24, ReelCol, 5.f);
            DrawArc(Out, L + 6, Geo, CompassC, ReelR, SpinDeg + 180.f, SpinDeg + 295.f, 24, WithAlpha(ReelCol, 0.72f), 4.f);
            if (State.TiredWindowRemaining01 > 0.01f)
            {
                DrawArc(Out, L + 6, Geo, CompassC, ReelR + 8.f, -90.f, -90.f + 360.f * State.TiredWindowRemaining01, 40, WithAlpha(ColdSteelUI::HUDGoldLight, 0.64f), 2.2f);
            }

            DrawMouseLMBPrompt(Out, L + 7, Geo, CompassC, true, State.bReeling, PulseTimeSec, ReelCol, 1.f);

            const FString ReelLabel = State.bReeling ? TEXT("收线拉近中") : TEXT("长按左键收线");
            const FVector2D RLblSz = MeasureStr(ReelLabel, FontHeader16);
            const float RPillW = FMath::Max(160.f, float(RLblSz.X) + 34.f);
            const float RPillH = 32.f;
            const FVector2D RPillPos(CX - RPillW * 0.5f, CompassC.Y - ReelR - RPillH - 14.f);
            DrawColdSteelCard(Out, L + 7, Geo, RPillPos, FVector2D(RPillW, RPillH), ReelCol, 0.96f, true, 8.f);
            DrawTextWithShadow(Out, L + 10, Geo, RPillPos + FVector2D(RPillW * 0.5f, RPillH * 0.5f), ReelLabel, FontHeader16, ReelCol, true, true);
        }

        // 4D. AirLeap Mid-Air Breach QTE Ring (upper-center, 24/16/12px tiers!)
        if (State.bAirLeapQTEActive)
        {
            const FVector2D QteC(CX, CY - 54.f);
            const float QRem = FMath::Clamp(State.AirLeapQTERemaining01, 0.f, 1.f);
            const float QPulse = 1.f + 0.05f * FMath::Sin(PulseTimeSec * 24.f);

            DrawArc(Out, L + 10, Geo, QteC, 50.f * QPulse, 0.f, 360.f, 44, FLinearColor(0.06f, 0.07f, 0.09f, 0.82f), 9.f);
            DrawArc(Out, L + 11, Geo, QteC, 50.f * QPulse, -90.f, -90.f + 360.f * QRem, 40, ColdSteelUI::HUDGoldLight, 5.5f);
            DrawArc(Out, L + 11, Geo, QteC, 58.f * QPulse, 0.f, 360.f, 44, WithAlpha(ColdSteelUI::Danger, 0.45f), 1.5f);

            DrawTextWithShadow(Out, L + 12, Geo, QteC + FVector2D(0.f, -4.f), TEXT("压竿"), FontHero24, ColdSteelUI::HUDGoldLight, true, true);

            const float QCardW = 196.f;
            const FVector2D QCardPos(CX - QCardW * 0.5f, QteC.Y + 64.f);
            DrawColdSteelCard(Out, L + 11, Geo, QCardPos, FVector2D(QCardW, 36.f), ColdSteelUI::HUDGoldLight, 0.98f, true, 8.f);
            DrawKeycapHint(Out, L + 14, Geo, QCardPos + FVector2D(14.f, 8.f), TEXT("空格 / RMB"), TEXT("压制跃水"), ColdSteelUI::TextPrimary, 1.f);
        }
        L += 16;
    }

    // =========================================================================
    // 5. TRANSIENT CALLOUT BANNER (UPPER-MID, CLEAN FROSTED GLASS, 16px)
    // =========================================================================
    if (State.CalloutAlpha > 0.01f && !State.CalloutText.IsEmpty())
    {
        const float A = FMath::Clamp(State.CalloutAlpha, 0.f, 1.f);
        const FVector2D MsgSz = MeasureStr(State.CalloutText, FontHeader16);
        const float BoxW = FMath::Max(210.f, float(MsgSz.X) + 36.f);
        const float BoxH = 38.f;
        const FVector2D BoxPos(CX - BoxW * 0.5f, CY - 172.f - (1.f - A) * 10.f);
        DrawColdSteelCard(Out, L, Geo, BoxPos, FVector2D(BoxW, BoxH), State.CalloutColor, A, false, 8.f);
        DrawTextWithShadow(Out, L + 3, Geo, BoxPos + FVector2D(BoxW * 0.5f, BoxH * 0.5f),
            State.CalloutText, FontHeader16, WithAlpha(State.CalloutColor, A), true, true);
        L += 5;
    }

    // =========================================================================
    // 6. CATCH REVEAL TROPHY CARD (CLEAR OF RIGHT NAV RAIL & WEAPON READOUT!)
    // =========================================================================
    if (State.bShowCatchCard && State.CatchCardAlpha > 0.01f)
    {
        const float A = FMath::Clamp(State.CatchCardAlpha, 0.f, 1.f);
        const FString RarityKey = (State.CaughtRarity == EFishRarity::Trophy)
            ? TEXT("mythic")
            : ((State.CaughtRarity == EFishRarity::Fine) ? TEXT("rare") : TEXT("common"));
        const FLinearColor RarityCol = ColdSteelUI::RarityColor(RarityKey);
        const FString RarityLbl = (State.CaughtRarity == EFishRarity::Trophy)
            ? TEXT("鱼王")
            : ((State.CaughtRarity == EFishRarity::Fine) ? TEXT("珍稀") : TEXT("普通"));

        const float CardW = 344.f;
        const float CardH = 122.f;
        const float SlideX = (1.f - A) * 28.f;
        const FVector2D CardPos(
            float(View.X) - FishingSpec::TrophyRightPad - CardW + SlideX,
            float(View.Y) - FishingSpec::TrophyBottomPad - CardH);

        DrawColdSteelCard(Out, L, Geo, CardPos, FVector2D(CardW, CardH), RarityCol, A, true, FishingSpec::CardRadius);

        const FVector2D IconPos = CardPos + FVector2D(14.f, 17.f);
        const FVector2D IconSz(88.f, 88.f);
        DrawRoundedBoxUniform(Out, L + 3, Geo, IconPos, IconSz, WithAlpha(SlotRecessed, A), 6.f, WithAlpha(RarityCol, 0.65f * A), 1.f);
        if (CachedIconTex.IsValid())
        {
            // Contain the upright inventory artwork inside the square catch-card well.
            const FVector2D GridShape(FMath::Max(1, State.CaughtGridW), FMath::Max(1, State.CaughtGridH));
            const FVector2D ArtSize = GridShape * (80.0 / FMath::Max(GridShape.X, GridShape.Y));
            const FVector2D ArtOrigin = IconPos + (IconSz - ArtSize) * 0.5;
            FSlateDrawElement::MakeBox(
                Out, L + 4,
                Geo.ToPaintGeometry(ArtSize, FSlateLayoutTransform(ArtOrigin)),
                &CachedIconBrush, ESlateDrawEffect::None, FLinearColor(1.f, 1.f, 1.f, A));
        }

        const float TX = float(CardPos.X) + 116.f;
        const float TY = float(CardPos.Y) + 16.f;
        const FString RarTag = RarityLbl.IsEmpty() ? TEXT("渔获") : RarityLbl;
        const FVector2D RarSz = MeasureStr(RarTag, FontMeta12B);
        DrawRoundedBoxUniform(Out, L + 3, Geo, FVector2D(TX, TY), FVector2D(RarSz.X + 12.f, 19.f),
            WithAlpha(RarityCol, 0.22f * A), 4.f, WithAlpha(RarityCol, 0.78f * A), 1.f);
        DrawTextWithShadow(Out, L + 4, Geo, FVector2D(TX + (RarSz.X + 12.f) * 0.5f, TY + 9.5f), RarTag, FontMeta12B, WithAlpha(RarityCol, A), true, true);

        const FString GridTxt = FString::Printf(TEXT("%d×%d"), State.CaughtGridW, State.CaughtGridH);
        float TagCurX = TX + float(RarSz.X) + 20.f;
        DrawTextWithShadow(Out, L + 4, Geo, FVector2D(TagCurX, TY + 9.5f), GridTxt, FontMeta12, WithAlpha(ColdSteelUI::TextTertiary, A), false, true);

        if (State.bPerfectStrikeBonus)
        {
            const FVector2D GridSz = MeasureStr(GridTxt, FontMeta12);
            DrawTextWithShadow(Out, L + 4, Geo, FVector2D(TagCurX + GridSz.X + 10.f, TY + 9.5f),
                TEXT("★ 完美刺鱼"), FontMeta12B, WithAlpha(ColdSteelUI::HUDGoldLight, A), false, true);
        }

        DrawTextWithShadow(Out, L + 4, Geo, FVector2D(TX, TY + 34.f), State.CaughtName, FontTitle20, WithAlpha(ColdSteelUI::TextPrimary, A), false, true);
        DrawTextWithShadow(Out, L + 4, Geo, FVector2D(TX, TY + 60.f),
            FString::Printf(TEXT("%.1f cm  ·  %.2f kg"), State.CaughtLengthCm, State.CaughtWeightKg),
            FontBody14SB, WithAlpha(ColdSteelUI::HUDGoldLight, A), false, true);
        const FString FootTxt = FString::Printf(TEXT("%s  ·  %s"),
            *State.CaughtHabitat, State.bAddedToBackpack ? TEXT("已收入背包") : TEXT("落于脚边"));
        DrawTextWithShadow(Out, L + 4, Geo, FVector2D(TX, TY + 84.f), FootTxt, FontMeta12, WithAlpha(ColdSteelUI::TextSecondary, A), false, true);
        L += 6;
    }

    // =========================================================================
    // 7. COMPACT SINGLE-ROW COLDSTEEL KEYCAP ACTION BAR (CLEAR ABOVE HOTBAR! HIDDEN IN BITEWINDOW!)
    // =========================================================================
    if (State.Phase != EFishingPhase::Inactive && State.Phase != EFishingPhase::CatchReveal && State.Phase != EFishingPhase::BiteWindow)
    {
        struct FHintPair { FString Key; FString Label; };
        TArray<FHintPair> Hints;
        if (State.Phase == EFishingPhase::Ready)
        {
            Hints.Add({ TEXT("长按 LMB"), TEXT("蓄力抛竿") });
            Hints.Add({ TEXT("G / 滚轮"), TEXT("切换装备") });
        }
        else if (State.Phase == EFishingPhase::ChargingCast)
        {
            Hints.Add({ TEXT("松开 LMB"), TEXT("抛竿入水") });
            Hints.Add({ TEXT("RMB"), TEXT("取消") });
        }
        else if (State.Phase == EFishingPhase::WaitingBite)
        {
            Hints.Add({ TEXT("轻点 LMB"), TEXT("轻抖诱鱼") });
            Hints.Add({ TEXT("RMB"), TEXT("收竿") });
        }
        else if (State.Phase == EFishingPhase::Fighting)
        {
            if (State.FightBehavior == EFishFightBehavior::TiredRest)
            {
                Hints.Add({ TEXT("长按 LMB"), TEXT("快速收线") });
                Hints.Add({ TEXT("RMB"), TEXT("切线放弃") });
            }
            else
            {
                Hints.Add({ TEXT("W/A/S/D · 鼠标"), TEXT("四向反拉") });
                Hints.Add({ TEXT("按住 LMB"), TEXT("收线") });
                Hints.Add({ TEXT("空格"), TEXT("压制跃水") });
                Hints.Add({ TEXT("RMB"), TEXT("放弃") });
            }
        }

        if (Hints.Num() > 0)
        {
            const FSlateFontInfo KeyFont = CSFont(FishingSpec::FontMetaPx, ColdSteelUI::ETextWeight::Bold);
            const FSlateFontInfo LblFont = CSFont(FishingSpec::FontBodyPx, ColdSteelUI::ETextWeight::Regular);
            constexpr float ItemGap = 18.f;
            float TotalContentW = 0.f;
            for (int32 i = 0; i < Hints.Num(); ++i)
            {
                const float CapW = FMath::Max(FishingSpec::KeycapH, float(MeasureStr(Hints[i].Key, KeyFont).X) + 12.f);
                const float LblW = float(MeasureStr(Hints[i].Label, LblFont).X);
                TotalContentW += CapW + 7.f + LblW + (i + 1 < Hints.Num() ? ItemGap : 0.f);
            }

            const float BarW = TotalContentW + 28.f;
            const float BarH = 32.f;
            const FVector2D BarPos(CX - BarW * 0.5f, float(View.Y) - FishingSpec::ActionBarBottomY - BarH);
            DrawColdSteelCard(Out, L, Geo, BarPos, FVector2D(BarW, BarH), ColdSteelUI::HUDGoldDim, 0.90f, false, 8.f);

            float CurX = float(BarPos.X) + 14.f;
            const float CapY = float(BarPos.Y) + (BarH - FishingSpec::KeycapH) * 0.5f;
            for (int32 i = 0; i < Hints.Num(); ++i)
            {
                const float UsedW = DrawKeycapHint(Out, L + 3, Geo, FVector2D(CurX, CapY), Hints[i].Key, Hints[i].Label, ColdSteelUI::TextSecondary, 0.96f);
                CurX += UsedW + ItemGap;
            }
            L += 5;
        }
    }

    return L;
}

// =============================================================================
// REAL SLATE RGBA FRAME EXPORTER FOR LIVE ANIMATED GIF PREVIEWS (`FishingCabin-R73`)
// =============================================================================
bool UFishingComponent::RenderFishingHUDPreviewFrames(
    const FString& OutDir, int32 Scenario, int32 NumFrames, int32 Width, int32 Height)
{
    if (NumFrames <= 0 || Width < 320 || Height < 240) return false;
    if (!FSlateApplication::IsInitialized())
    {
        auto& Module = FModuleManager::LoadModuleChecked<ISlateRHIRendererModule>(TEXT("SlateRHIRenderer"));
        FSlateApplication::InitializeAsStandaloneApplication(Module.CreateSlateRHIRenderer());
    }
    IFileManager::Get().MakeDirectory(*OutDir, true);

    TSharedRef<SFishingHUDWidget> Widget = SNew(SFishingHUDWidget);
    FWidgetRenderer Renderer(/*bUseGammaCorrection=*/true, /*bClearTarget=*/true);
    const FVector2D Size{ static_cast<double>(Width), static_cast<double>(Height) };
    TStrongObjectPtr<UTextureRenderTarget2D> Target(FWidgetRenderer::CreateTargetFor(Size, TF_Bilinear, false));
    if (!Target.IsValid()) return false;

    FFishingHUDState Warm;
    Warm.Phase = EFishingPhase::BiteWindow;
    Warm.BiteWindowRemaining01 = 0.85f;
    Widget->UpdateState(Warm, 0.f);
    for (int32 w = 0; w < 3; ++w) Renderer.DrawWidget(Target.Get(), Widget, Size, 0.016f);

    const float FrameDt = (Scenario == 0) ? 0.05f : 0.0625f;
    for (int32 f = 0; f < NumFrames; ++f)
    {
        const float T = float(f) * FrameDt;
        const float U = float(f) / float(FMath::Max(1, NumFrames - 1));
        FFishingHUDState St;

        if (Scenario == 0)
        {
            St.Phase = EFishingPhase::BiteWindow;
            St.BiteWindowRemaining01 = FMath::Lerp(1.0f, 0.06f, U);
            St.bInGoldenStrikeWindow = (U < 0.36f);
        }
        else
        {
            St.Phase = EFishingPhase::Fighting;
            St.InitialDistanceM = 13.5f;
            if (U < 0.17f)
            {
                const float Sub = U / 0.17f;
                St.FightBehavior = EFishFightBehavior::BurstRun;
                St.FishLungeDir2D = FVector2D(-1.f, 0.f);
                St.RecommendedPullDir2D = FVector2D(1.f, 0.f);
                St.PlayerPullInput2D = FVector2D(FMath::SmoothStep(0.10f, 0.50f, Sub), 0.f);
                St.bCounterPullMatched = (Sub > 0.38f);
                St.Tension01 = FMath::Lerp(0.46f, 0.38f, Sub);
                St.FishStamina01 = FMath::Lerp(0.88f, 0.68f, Sub);
                St.DistanceToShoreM = 11.4f;
            }
            else if (U < 0.34f)
            {
                const float Sub = (U - 0.17f) / 0.17f;
                St.FightBehavior = EFishFightBehavior::BurstRun;
                St.FishLungeDir2D = FVector2D(1.f, 0.f);
                St.RecommendedPullDir2D = FVector2D(-1.f, 0.f);
                St.PlayerPullInput2D = FVector2D(-FMath::SmoothStep(0.10f, 0.48f, Sub), 0.f);
                St.bCounterPullMatched = (Sub > 0.35f);
                St.Tension01 = FMath::Lerp(0.54f, 0.42f, Sub);
                St.FishStamina01 = FMath::Lerp(0.68f, 0.46f, Sub);
                St.DistanceToShoreM = 10.6f;
            }
            else if (U < 0.56f)
            {
                const float Sub = (U - 0.34f) / 0.22f;
                St.FightBehavior = EFishFightBehavior::BurstRun;
                St.FishLungeDir2D = FVector2D(0.f, -1.f);
                St.RecommendedPullDir2D = FVector2D(0.f, 1.f);
                if (Sub < 0.56f)
                {
                    const float W = Sub / 0.56f;
                    St.PlayerPullInput2D = FVector2D(0.f, -FMath::Lerp(0.45f, 0.92f, W));
                    St.bWrongPullDirection = true;
                    St.bFishRecoveringStamina = true;
                    St.WrongPullEscape01 = FMath::Lerp(0.14f, 0.62f, W);
                    St.Tension01 = FMath::Lerp(0.58f, 0.84f, W);
                    St.FishStamina01 = FMath::Lerp(0.46f, 0.66f, W);
                    St.DistanceToShoreM = FMath::Lerp(10.6f, 12.1f, W);
                }
                else
                {
                    const float C = (Sub - 0.56f) / 0.44f;
                    St.PlayerPullInput2D = FVector2D(0.f, FMath::Lerp(0.25f, 0.95f, C));
                    St.bCounterPullMatched = true;
                    St.WrongPullEscape01 = FMath::Lerp(0.62f, 0.12f, C);
                    St.Tension01 = FMath::Lerp(0.76f, 0.46f, C);
                    St.FishStamina01 = FMath::Lerp(0.66f, 0.32f, C);
                    St.DistanceToShoreM = FMath::Lerp(12.1f, 11.0f, C);
                }
            }
            else if (U < 0.72f)
            {
                const float Sub = (U - 0.56f) / 0.16f;
                St.FightBehavior = EFishFightBehavior::BurstRun;
                St.FishLungeDir2D = FVector2D(0.f, 1.f);
                St.RecommendedPullDir2D = FVector2D(0.f, -1.f);
                St.PlayerPullInput2D = FVector2D(0.f, -FMath::SmoothStep(0.08f, 0.45f, Sub));
                St.bCounterPullMatched = (Sub > 0.32f);
                St.Tension01 = FMath::Lerp(0.56f, 0.38f, Sub);
                St.FishStamina01 = FMath::Lerp(0.32f, 0.02f, Sub);
                St.DistanceToShoreM = FMath::Lerp(11.0f, 9.6f, Sub);
            }
            else
            {
                const float Sub = (U - 0.72f) / 0.28f;
                St.FightBehavior = EFishFightBehavior::TiredRest;
                St.bReeling = (Sub > 0.38f);
                St.TiredWindowRemaining01 = FMath::Lerp(1.0f, 0.15f, Sub);
                St.Tension01 = FMath::Lerp(0.28f, 0.35f, Sub);
                St.FishStamina01 = 0.01f;
                St.DistanceToShoreM = FMath::Lerp(9.6f, 3.1f, FMath::Max(0.f, (Sub - 0.25f) / 0.75f));
            }
        }

        Widget->UpdateState(St, T);
        Renderer.DrawWidget(Target.Get(), Widget, Size, FrameDt);
        FlushRenderingCommands();

        TArray<FColor> Pixels;
        FReadSurfaceDataFlags Read(RCM_UNorm);
        Read.SetLinearToGamma(false);
        if (!Target->GameThread_GetRenderTargetResource()->ReadPixels(Pixels, Read)) return false;

        TArray64<uint8> PNG;
        FImageUtils::PNGCompressImageArray(Width, Height, Pixels, PNG);
        const FString Fname = FString::Printf(TEXT("frame_%03d.png"), f);
        if (!FFileHelper::SaveArrayToFile(PNG, *(OutDir / Fname))) return false;
    }
    return true;
}
