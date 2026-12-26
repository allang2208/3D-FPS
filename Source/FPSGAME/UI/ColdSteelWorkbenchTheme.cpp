#include "ColdSteelWorkbenchTheme.h"

#include "ColdSteelDataIconCache.h"
#include "GunsmithUIStyle.h"
#include "../Building/CookingSystem.h"
#include "Blueprint/UserWidget.h"
#include "Blueprint/WidgetTree.h"
#include "Components/BackgroundBlur.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/ButtonSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/ScaleBox.h"
#include "Components/ScaleBoxSlot.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "ColdSteelTextToolTip.h"
#include "Engine/GameInstance.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "ImageUtils.h"
#include "Misc/App.h"
#include "Misc/Paths.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"
#include "TextureResource.h"

namespace ColdSteelWorkbenchTheme
{
    FSlateBrush ShellBrush(float Scale)
    {
        const float S = FMath::Max(0.1f, Scale);
        return ColdSteelUI::RoundedBrush(SurfaceShell, 12.f / S, BezelOuter, 1.f / S);
    }

    FSlateBrush HeaderBrush(float Scale)
    {
        const float S = FMath::Max(0.1f, Scale);
        const float R = 11.f / S;
        return ColdSteelUI::RoundedBrushCorners(SurfaceHeader, FVector4(R, R, 0.f, 0.f));
    }

    FSlateBrush FooterBrush(float Scale)
    {
        const float S = FMath::Max(0.1f, Scale);
        const float R = 11.f / S;
        return ColdSteelUI::RoundedBrushCorners(SurfaceFooter, FVector4(0.f, 0.f, R, R));
    }

    FSlateBrush CardBrush(float Scale, bool bSelected, const FLinearColor& Accent)
    {
        const float S = FMath::Max(0.1f, Scale);
        return ColdSteelUI::RoundedBrush(
            bSelected ? FLinearColor(SurfaceCard.R + Accent.R * 0.14f, SurfaceCard.G + Accent.G * 0.12f, SurfaceCard.B + Accent.B * 0.08f, 0.96f) : SurfaceCard,
            8.f / S,
            bSelected ? Accent : CardBorder,
            (bSelected ? 1.5f : 1.f) / S);
    }

    FSlateBrush InsetBrush(float Scale, const FLinearColor& Outline)
    {
        const float S = FMath::Max(0.1f, Scale);
        return ColdSteelUI::RoundedBrush(SurfaceInset, 7.f / S, Outline, 1.f / S);
    }

    FSlateBrush ShowcaseBrush(float Scale)
    {
        const float S = FMath::Max(0.1f, Scale);
        return ColdSteelUI::RoundedBrush(SurfaceShowcase, 8.f / S, BezelOuter, 1.f / S);
    }

    FSlateBrush PillBrush(float Scale, const FLinearColor& Fill, const FLinearColor& Outline, float RadiusPx)
    {
        const float S = FMath::Max(0.1f, Scale);
        return ColdSteelUI::RoundedBrush(Fill, RadiusPx / S, Outline, 1.f / S);
    }

    namespace
    {
        float DistToSegment(FVector2f P, FVector2f A, FVector2f B)
        {
            const FVector2f AB = B - A;
            const float LenSq = FVector2f::DotProduct(AB, AB);
            const float T = LenSq > KINDA_SMALL_NUMBER
                ? FMath::Clamp(FVector2f::DotProduct(P - A, AB) / LenSq, 0.f, 1.f)
                : 0.f;
            return FVector2f::Distance(P, A + AB * T);
        }

        UTexture2D* BuildSdfIconTexture(TFunctionRef<float(FVector2f)> SignedDistFn, const FColor& TintRGB)
        {
            if (IsRunningDedicatedServer() || !FApp::CanEverRender()) return nullptr;
            constexpr int32 Dim = 32;
            UTexture2D* Tex = UTexture2D::CreateTransient(Dim, Dim, PF_B8G8R8A8);
            if (!Tex || !Tex->GetPlatformData() || Tex->GetPlatformData()->Mips.IsEmpty()) return nullptr;
            Tex->SRGB = true;
            Tex->Filter = TF_Bilinear;
            Tex->NeverStream = true;
            Tex->AddToRoot();

            TArray<FColor> Pixels;
            Pixels.SetNumZeroed(Dim * Dim);
            for (int32 Y = 0; Y < Dim; ++Y)
            {
                for (int32 X = 0; X < Dim; ++X)
                {
                    const float D = SignedDistFn(FVector2f(float(X) + 0.5f, float(Y) + 0.5f));
                    const float Cov = FMath::Clamp(0.5f - D / 1.35f, 0.f, 1.f);
                    const uint8 A = static_cast<uint8>(FMath::RoundToInt(Cov * 255.f));
                    Pixels[Y * Dim + X] = FColor(TintRGB.R, TintRGB.G, TintRGB.B, A);
                }
            }
            FTexture2DMipMap& Mip = Tex->GetPlatformData()->Mips[0];
            if (void* Dest = Mip.BulkData.Lock(LOCK_READ_WRITE))
            {
                FMemory::Memcpy(Dest, Pixels.GetData(), Pixels.Num() * sizeof(FColor));
                Mip.BulkData.Unlock();
            }
            Tex->UpdateResource();
            return Tex;
        }

        FSlateBrush MakeIconBrush(UTexture2D* Tex, float Scale, float SizePx)
        {
            FSlateBrush Brush;
            if (!Tex)
            {
                Brush.DrawAs = ESlateBrushDrawType::NoDrawType;
                return Brush;
            }
            const float S = FMath::Max(0.1f, Scale);
            Brush.SetResourceObject(Tex);
            Brush.DrawAs = ESlateBrushDrawType::Image;
            Brush.ImageSize = FVector2D(SizePx / S, SizePx / S);
            Brush.TintColor = FSlateColor(FLinearColor::White);
            return Brush;
        }
    }

    FSlateBrush DownArrowBrush(float Scale, float SizePx)
    {
        static TWeakObjectPtr<UTexture2D> Cached;
        if (!Cached.IsValid())
        {
            Cached = BuildSdfIconTexture([](FVector2f P)
            {
                const float D1 = DistToSegment(P, FVector2f(6.5f, 11.5f), FVector2f(16.0f, 21.5f));
                const float D2 = DistToSegment(P, FVector2f(16.0f, 21.5f), FVector2f(25.5f, 11.5f));
                return FMath::Min(D1, D2) - 2.2f;
            }, FColor(206, 216, 232, 255));
        }
        return MakeIconBrush(Cached.Get(), Scale, SizePx);
    }

    FSlateBrush SearchGlassBrush(float Scale, float SizePx)
    {
        static TWeakObjectPtr<UTexture2D> Cached;
        if (!Cached.IsValid())
        {
            Cached = BuildSdfIconTexture([](FVector2f P)
            {
                const float Ring = FMath::Abs(FVector2f::Distance(P, FVector2f(13.2f, 13.2f)) - 7.0f) - 1.35f;
                const float Handle = DistToSegment(P, FVector2f(18.5f, 18.5f), FVector2f(26.5f, 26.5f)) - 1.65f;
                return FMath::Min(Ring, Handle);
            }, FColor(186, 198, 216, 255));
        }
        return MakeIconBrush(Cached.Get(), Scale, SizePx);
    }

    FSlateBrush ClearCrossBrush(float Scale, float SizePx)
    {
        static TWeakObjectPtr<UTexture2D> Cached;
        if (!Cached.IsValid())
        {
            Cached = BuildSdfIconTexture([](FVector2f P)
            {
                const float D1 = DistToSegment(P, FVector2f(8.5f, 8.5f), FVector2f(23.5f, 23.5f));
                const float D2 = DistToSegment(P, FVector2f(23.5f, 8.5f), FVector2f(8.5f, 23.5f));
                return FMath::Min(D1, D2) - 1.55f;
            }, FColor(196, 208, 224, 255));
        }
        return MakeIconBrush(Cached.Get(), Scale, SizePx);
    }

    FSlateFontInfo TextFont(float Pixels, float Scale, ColdSteelUI::ETextWeight Weight)
    {
        const float S = FMath::Max(0.1f, Scale);
        return ColdSteelUI::TextFont(Pixels * 0.75f / S, Weight);
    }

    FSlateFontInfo WorkbenchFont(float Pixels, float Scale, bool bNumeric, bool bEmphasized)
    {
        const float S = FMath::Max(0.1f, Scale);
        if (!bEmphasized)
        {
            return bNumeric
                ? ColdSteelUI::NumberFont(Pixels * 0.75f / S, false)
                : ColdSteelUI::TextFont(Pixels * 0.75f / S, ColdSteelUI::ETextWeight::Regular);
        }
        // Only display panel titles (>= 17.5px) use Bold 700; all card titles, buttons, tabs,
        // chips, and badges use crisp SemiBold 600 for clean Cold Steel V2 typographic hierarchy.
        const ColdSteelUI::ETextWeight Weight = (Pixels >= 17.5f)
            ? ColdSteelUI::ETextWeight::Bold
            : ColdSteelUI::ETextWeight::SemiBold;
        return ColdSteelUI::TextFont(Pixels * 0.75f / S, Weight);
    }

    FVerticalEdgeTabWidgets BuildVerticalEdgeTab(
        UWidgetTree* Tree,
        float Scale,
        const FLinearColor& Accent,
        const FLinearColor& AccentBright)
    {
        FVerticalEdgeTabWidgets Out;
        if (!Tree) return Out;
        const float S = FMath::Max(0.1f, Scale);

        Out.Border = Tree->ConstructWidget<UBorder>();
        Out.Border->SetPadding(FMargin(0.f));

        auto* Layers = Tree->ConstructWidget<UOverlay>();
        Out.Border->SetContent(Layers);

        Out.Button = Tree->ConstructWidget<UButton>();
        DisableButtonFocus(Out.Button);
        if (auto* BtnOv = Layers->AddChildToOverlay(Out.Button))
        {
            BtnOv->SetHorizontalAlignment(HAlign_Fill);
            BtnOv->SetVerticalAlignment(VAlign_Fill);
        }

        auto* Col = Tree->ConstructWidget<UVerticalBox>();
        Out.Button->SetContent(Col);
        if (auto* ColSlot = Cast<UButtonSlot>(Col->Slot))
        {
            ColSlot->SetHorizontalAlignment(HAlign_Center);
            ColSlot->SetVerticalAlignment(VAlign_Center);
            ColSlot->SetPadding(FMargin(2.f / S, 8.f / S));
        }

        Out.Chevron = Tree->ConstructWidget<UColdSteelEdgeChevron>();
        Out.Chevron->Configure(false, AccentBright, S);
        if (auto* ChSlot = Col->AddChildToVerticalBox(Out.Chevron))
        {
            ChSlot->SetHorizontalAlignment(HAlign_Center);
            ChSlot->SetPadding(FMargin(0.f, 0.f, 0.f, 6.f / S));
        }

        Out.DividerSize = Tree->ConstructWidget<USizeBox>();
        Out.DividerSize->SetWidthOverride(14.f / S);
        Out.DividerSize->SetHeightOverride(1.f / S);
        Out.DividerSize->SetVisibility(ESlateVisibility::HitTestInvisible);
        Out.Divider = Tree->ConstructWidget<UImage>();
        Out.Divider->SetBrush(ColdSteelUI::RoundedBrush(Accent.CopyWithNewOpacity(0.42f), 0.5f / S, FLinearColor::Transparent, 0.f));
        Out.Divider->SetVisibility(ESlateVisibility::HitTestInvisible);
        Out.DividerSize->SetContent(Out.Divider);
        if (auto* DivSlot = Col->AddChildToVerticalBox(Out.DividerSize))
        {
            DivSlot->SetHorizontalAlignment(HAlign_Center);
            DivSlot->SetPadding(FMargin(0.f, 0.f, 0.f, 6.f / S));
        }

        auto MakeChar = [&]() -> UTextBlock*
        {
            auto* T = Tree->ConstructWidget<UTextBlock>();
            T->SetFont(TextFont(13.5f, S, ColdSteelUI::ETextWeight::SemiBold));
            T->SetColorAndOpacity(ColdSteelUI::TextPrimary);
            T->SetJustification(ETextJustify::Center);
            T->SetAutoWrapText(false);
            T->SetWrapTextAt(0.f);
            T->SetVisibility(ESlateVisibility::HitTestInvisible);
            return T;
        };
        Out.TopChar = MakeChar();
        if (auto* TopSlot = Col->AddChildToVerticalBox(Out.TopChar))
        {
            TopSlot->SetHorizontalAlignment(HAlign_Center);
            TopSlot->SetPadding(FMargin(0.f, 0.f, 0.f, 1.f / S));
        }
        Out.BottomChar = MakeChar();
        if (auto* BotSlot = Col->AddChildToVerticalBox(Out.BottomChar))
        {
            BotSlot->SetHorizontalAlignment(HAlign_Center);
        }

        Out.Chrome = Tree->ConstructWidget<UColdSteelEdgeTabChrome>();
        Out.Chrome->Configure(Accent, false, S);
        if (auto* ChOv = Layers->AddChildToOverlay(Out.Chrome))
        {
            ChOv->SetHorizontalAlignment(HAlign_Fill);
            ChOv->SetVerticalAlignment(VAlign_Fill);
        }
        return Out;
    }

    void UpdateVerticalEdgeTab(
        UBorder* TabBorder,
        UButton* TabButton,
        UColdSteelEdgeTabChrome* TabChrome,
        UColdSteelEdgeChevron* TabChevron,
        USizeBox* DividerSize,
        UImage* Divider,
        UTextBlock* TopChar,
        UTextBlock* BottomChar,
        float Scale,
        bool bExpanded,
        const FLinearColor& Accent,
        const FLinearColor& AccentBright,
        const TCHAR* ClosedTopChar,
        const TCHAR* ClosedBottomChar,
        const TCHAR* ClosedTooltip,
        const TCHAR* OpenTooltip)
    {
        const float S = FMath::Max(0.1f, Scale);
        StyleEdgeDrawerTab(TabBorder, TabButton, TopChar, S, bExpanded, Accent);
        if (TabButton)
        {
            if (auto* Content = TabButton->GetContent())
                if (auto* ColSlot = Cast<UButtonSlot>(Content->Slot))
                    ColSlot->SetPadding(FMargin(2.f / S, 8.f / S));
            ColdSteelToolTip::Set(*TabButton, FText::FromString(bExpanded ? OpenTooltip : ClosedTooltip));
        }
        if (TabChrome) TabChrome->Configure(Accent, bExpanded, S);
        if (TabChevron)
        {
            TabChevron->Configure(bExpanded, bExpanded ? AccentBright : Accent, S);
            if (auto* ChSlot = Cast<UVerticalBoxSlot>(TabChevron->Slot))
                ChSlot->SetPadding(FMargin(0.f, 0.f, 0.f, 6.f / S));
        }
        if (DividerSize)
        {
            DividerSize->SetWidthOverride(14.f / S);
            DividerSize->SetHeightOverride(1.f / S);
            if (auto* DivSlot = Cast<UVerticalBoxSlot>(DividerSize->Slot))
                DivSlot->SetPadding(FMargin(0.f, 0.f, 0.f, 6.f / S));
        }
        if (Divider)
        {
            Divider->SetBrush(ColdSteelUI::RoundedBrush(
                bExpanded ? Accent.CopyWithNewOpacity(0.62f) : BezelOuter.CopyWithNewOpacity(0.55f),
                0.5f / S, FLinearColor::Transparent, 0.f));
        }
        const FLinearColor TextInk = bExpanded ? AccentBright : ColdSteelUI::TextPrimary;
        const FSlateFontInfo CharFont = TextFont(13.5f, S, ColdSteelUI::ETextWeight::SemiBold);
        if (TopChar)
        {
            const FString Want(bExpanded ? TEXT("收") : ClosedTopChar);
            if (TopChar->GetText().ToString() != Want) TopChar->SetText(FText::FromString(Want));
            TopChar->SetFont(CharFont);
            TopChar->SetColorAndOpacity(TextInk);
            if (auto* TopSlot = Cast<UVerticalBoxSlot>(TopChar->Slot))
                TopSlot->SetPadding(FMargin(0.f, 0.f, 0.f, 1.f / S));
        }
        if (BottomChar)
        {
            const FString Want(bExpanded ? TEXT("起") : ClosedBottomChar);
            if (BottomChar->GetText().ToString() != Want) BottomChar->SetText(FText::FromString(Want));
            BottomChar->SetFont(CharFont);
            BottomChar->SetColorAndOpacity(TextInk);
        }
    }

    void StyleEdgeDrawerTab(
        UBorder* TabBorder,
        UButton* TabButton,
        UTextBlock* TabLabel,
        float Scale,
        bool bExpanded,
        const FLinearColor& Accent)
    {
        const float S = FMath::Max(0.1f, Scale);
        const float R = 8.f / S;
        const FLinearColor Fill = bExpanded
            ? FLinearColor(SurfaceCard.R + Accent.R * 0.11f, SurfaceCard.G + Accent.G * 0.09f, SurfaceCard.B + Accent.B * 0.06f, 0.97f)
            : FLinearColor(SurfaceHeader.R, SurfaceHeader.G, SurfaceHeader.B, 0.97f);
        const FLinearColor Outline = bExpanded
            ? Accent.CopyWithNewOpacity(0.84f)
            : BezelOuter;
        if (TabBorder)
        {
            TabBorder->SetPadding(FMargin(0.f));
            TabBorder->SetBrush(ColdSteelUI::RoundedBrushCorners(Fill, FVector4(R, 0.f, 0.f, R), Outline, 1.f / S));
        }
        if (TabButton)
        {
            DisableButtonFocus(TabButton);
            const FLinearColor HoverFill(
                FMath::Clamp(SurfaceHeader.R + Accent.R * 0.16f, 0.f, 1.f),
                FMath::Clamp(SurfaceHeader.G + Accent.G * 0.13f, 0.f, 1.f),
                FMath::Clamp(SurfaceHeader.B + Accent.B * 0.09f, 0.f, 1.f),
                0.98f);
            const FLinearColor PressFill(SurfaceInset.R, SurfaceInset.G, SurfaceInset.B, 0.98f);
            FButtonStyle Style;
            Style.SetNormalPadding(FMargin(0.f));
            Style.SetPressedPadding(FMargin(0.f));
            Style.SetNormal(ColdSteelUI::RoundedBrushCorners(FLinearColor::Transparent, FVector4(R, 0.f, 0.f, R)));
            Style.SetHovered(ColdSteelUI::RoundedBrushCorners(HoverFill, FVector4(R, 0.f, 0.f, R), Accent, 1.25f / S));
            Style.SetPressed(ColdSteelUI::RoundedBrushCorners(PressFill, FVector4(R, 0.f, 0.f, R), Accent, 1.25f / S));
            Style.SetDisabled(ColdSteelUI::RoundedBrushCorners(FLinearColor::Transparent, FVector4(R, 0.f, 0.f, R)));
            TabButton->SetStyle(Style);
        }
        if (TabLabel)
        {
            TabLabel->SetFont(TextFont(13.5f, S, ColdSteelUI::ETextWeight::SemiBold));
            TabLabel->SetColorAndOpacity(bExpanded
                ? FLinearColor(FMath::Min(1.f, Accent.R + 0.18f), FMath::Min(1.f, Accent.G + 0.18f), FMath::Min(1.f, Accent.B + 0.16f), 1.f)
                : ColdSteelUI::TextPrimary);
        }
    }

    FButtonStyle MakeButtonStyle(float Scale, EButtonKind Kind, const FLinearColor& Accent)
    {
        const float S = FMath::Max(0.1f, Scale);
        FButtonStyle Style = ColdSteelUI::ButtonStyle(S);
        Style.SetNormalPadding(FMargin(0.f));
        Style.SetPressedPadding(FMargin(0.f));

        auto Brighten = [](const FLinearColor& C, float Add, float Alpha = 1.f)
        {
            return FLinearColor(FMath::Clamp(C.R + Add, 0.f, 1.f), FMath::Clamp(C.G + Add, 0.f, 1.f), FMath::Clamp(C.B + Add, 0.f, 1.f), Alpha);
        };

        const float R = (Kind == EButtonKind::RulesPill || Kind == EButtonKind::ChipIdle || Kind == EButtonKind::ChipSelected) ? 6.f / S : 7.f / S;
        const float W = 1.f / S;
        switch (Kind)
        {
        case EButtonKind::PrimaryAccent:
        {
            const FLinearColor Base(Accent.R * 0.84f, Accent.G * 0.80f, Accent.B * 0.72f, 0.98f);
            Style.SetNormal(ColdSteelUI::RoundedBrush(Base, R, Accent, W));
            Style.SetHovered(ColdSteelUI::RoundedBrush(Brighten(Base, 0.10f, 1.f), R, FLinearColor::White.CopyWithNewOpacity(0.85f), W));
            Style.SetPressed(ColdSteelUI::RoundedBrush(Brighten(Base, -0.08f, 1.f), R, Accent, W));
            Style.SetDisabled(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(34, 42, 56, 220)), R, CardBorder, W));
            break;
        }
        case EButtonKind::Secondary:
            Style.SetNormal(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(30, 38, 52, 224)), R, BezelOuter, W));
            Style.SetHovered(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(44, 54, 72, 240)), R, Accent, W));
            Style.SetPressed(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(20, 26, 36, 240)), R, Accent, W));
            Style.SetDisabled(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(22, 26, 34, 140)), R, SubtleBorder, W));
            break;
        case EButtonKind::CloseEsc:
            Style.SetNormal(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(42, 26, 32, 232)), R, AccentDangerBorder, W));
            Style.SetHovered(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(74, 34, 42, 245)), R, AccentDanger, W));
            Style.SetPressed(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(32, 18, 24, 245)), R, AccentDanger, W));
            Style.SetDisabled(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(30, 24, 28, 150)), R, SubtleBorder, W));
            break;
        case EButtonKind::RulesPill:
            Style.SetNormal(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(24, 34, 48, 228)), R, BezelOuter, W));
            Style.SetHovered(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(32, 48, 68, 242)), R, AccentSteelBlue, W));
            Style.SetPressed(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(18, 26, 38, 242)), R, AccentSteelBlue, W));
            Style.SetDisabled(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(20, 26, 34, 150)), R, SubtleBorder, W));
            break;
        case EButtonKind::ChipSelected:
        {
            const FLinearColor SelBg(Accent.R * 0.24f, Accent.G * 0.20f, Accent.B * 0.14f, 0.94f);
            Style.SetNormal(ColdSteelUI::RoundedBrush(SelBg, R, Accent, 1.5f / S));
            Style.SetHovered(ColdSteelUI::RoundedBrush(Brighten(SelBg, 0.06f, 0.98f), R, Accent, 1.5f / S));
            Style.SetPressed(ColdSteelUI::RoundedBrush(SelBg, R, Accent, 1.5f / S));
            Style.SetDisabled(ColdSteelUI::RoundedBrush(SelBg.CopyWithNewOpacity(0.55f), R, Accent.CopyWithNewOpacity(0.55f), W));
            break;
        }
        case EButtonKind::ChipIdle:
            Style.SetNormal(ColdSteelUI::RoundedBrush(SurfaceInset, R, CardBorder, W));
            Style.SetHovered(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(26, 34, 48, 240)), R, BezelOuter, W));
            Style.SetPressed(ColdSteelUI::RoundedBrush(SurfaceShowcase, R, Accent, W));
            Style.SetDisabled(ColdSteelUI::RoundedBrush(SurfaceInset.CopyWithNewOpacity(0.55f), R, SubtleBorder, W));
            break;
        case EButtonKind::Positive:
            Style.SetNormal(ColdSteelUI::RoundedBrush(PositiveBg, R, PositiveBorder, W));
            Style.SetHovered(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(28, 76, 62, 242)), R, ColdSteelUI::ItemTooltipPositive, W));
            Style.SetPressed(ColdSteelUI::RoundedBrush(PositiveBg, R, ColdSteelUI::ItemTooltipPositive, W));
            Style.SetDisabled(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(20, 28, 26, 140)), R, SubtleBorder, W));
            break;
        case EButtonKind::Danger:
            Style.SetNormal(ColdSteelUI::RoundedBrush(AccentDangerBg, R, AccentDangerBorder, W));
            Style.SetHovered(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(92, 30, 40, 245)), R, AccentDanger, W));
            Style.SetPressed(ColdSteelUI::RoundedBrush(AccentDangerBg, R, AccentDanger, W));
            Style.SetDisabled(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(34, 22, 26, 140)), R, SubtleBorder, W));
            break;
        case EButtonKind::Neutral:
        default:
            Style.SetNormal(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(26, 34, 46, 228)), R, CardBorder, W));
            Style.SetHovered(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(38, 48, 66, 242)), R, BezelOuter, W));
            Style.SetPressed(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(18, 24, 34, 242)), R, Accent, W));
            Style.SetDisabled(ColdSteelUI::RoundedBrush(FLinearColor::FromSRGBColor(FColor(20, 24, 32, 140)), R, SubtleBorder, W));
            break;
        }
        return Style;
    }

    void DisableButtonFocus(UButton* Button)
    {
        if (!Button) return;
        PRAGMA_DISABLE_DEPRECATION_WARNINGS
        Button->IsFocusable = false;
        PRAGMA_ENABLE_DEPRECATION_WARNINGS
    }

    void StyleButton(UButton* Button, float Scale, EButtonKind Kind, const FLinearColor& Accent)
    {
        if (!Button) return;
        DisableButtonFocus(Button);
        Button->SetStyle(MakeButtonStyle(Scale, Kind, Accent));
        if (Kind == EButtonKind::PrimaryAccent)
        {
            SyncPrimaryButtonInk(Button);
        }
    }

    void SyncPrimaryButtonInk(UButton* Button, UTextBlock* Label)
    {
        if (!Button) return;
        UTextBlock* Target = Label ? Label : Cast<UTextBlock>(Button->GetContent());
        if (!Target) return;
        const bool bEnabled = Button->GetIsEnabled();
        Target->SetColorAndOpacity(bEnabled
            ? FLinearColor::FromSRGBColor(FColor(14, 18, 26, 255))
            : FLinearColor::FromSRGBColor(FColor(138, 150, 170, 225)));
    }

    void DisableRedundantBlur(UBackgroundBlur* Blur)
    {
        if (!Blur) return;
        Blur->SetBlurStrength(0.f);
        Blur->SetBlurRadius(0);
        Blur->SetOverrideAutoRadiusCalculation(true);
        Blur->SetVisibility(Blur->GetChildrenCount() == 0 ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible);
    }

    UTexture2D* LoadIcon(const UObject* Context, const FString& RelativePath)
    {
        if (RelativePath.IsEmpty() || IsRunningDedicatedServer()) return nullptr;
        if (const UWorld* World = Context ? Context->GetWorld() : nullptr)
        {
            if (UGameInstance* GI = World->GetGameInstance())
            {
                if (auto* Cache = GI->GetSubsystem<UColdSteelDataIconCache>())
                {
                    return Cache->GetTexture(RelativePath);
                }
            }
        }
        return FImageUtils::ImportFileAsTexture2D(FPaths::ProjectContentDir() / TEXT("ColdSteelData") / RelativePath);
    }

    FVector2D NaturalIconSizePx(const UTexture2D* Tex, float MaxWidthPx, float MaxHeightPx)
    {
        const float SafeMaxW = FMath::Max(8.f, MaxWidthPx);
        const float SafeMaxH = FMath::Max(8.f, MaxHeightPx);
        if (Tex && Tex->GetSizeX() > 0 && Tex->GetSizeY() > 0)
        {
            const float W = static_cast<float>(Tex->GetSizeX());
            const float H = static_cast<float>(Tex->GetSizeY());
            const float Fit = FMath::Min(SafeMaxW / W, SafeMaxH / H);
            return FVector2D(FMath::Max(8.f, W * Fit), FMath::Max(8.f, H * Fit));
        }
        const float Side = FMath::Min(SafeMaxW, SafeMaxH);
        return FVector2D(Side, Side);
    }

    UWidget* WrapNaturalIcon(UWidgetTree* Tree, UImage* Img)
    {
        auto* Fit = Tree->ConstructWidget<UScaleBox>();
        Fit->SetStretch(EStretch::ScaleToFit);
        Fit->SetStretchDirection(EStretchDirection::Both);
        Fit->SetVisibility(ESlateVisibility::HitTestInvisible);
        if (Img)
        {
            Img->SetVisibility(ESlateVisibility::HitTestInvisible);
            Fit->SetContent(Img);
            if (auto* FitSlot = Cast<UScaleBoxSlot>(Img->Slot))
            {
                FitSlot->SetHorizontalAlignment(HAlign_Center);
                FitSlot->SetVerticalAlignment(VAlign_Center);
            }
        }
        return Fit;
    }

    USizeBox* BuildNaturalIcon(
        UWidgetTree* Tree,
        UTexture2D* Tex,
        float MaxWidthPx,
        float MaxHeightPx,
        float Scale,
        UImage*& OutImage,
        bool bReserveFullBounds)
    {
        const float S = FMath::Max(0.1f, Scale);
        const FVector2D SizePx = bReserveFullBounds
            ? FVector2D(FMath::Max(8.f, MaxWidthPx), FMath::Max(8.f, MaxHeightPx))
            : NaturalIconSizePx(Tex, MaxWidthPx, MaxHeightPx);
        auto* Box = Tree->ConstructWidget<USizeBox>();
        Box->SetWidthOverride(SizePx.X / S);
        Box->SetHeightOverride(SizePx.Y / S);
        Box->SetVisibility(ESlateVisibility::HitTestInvisible);

        auto* Img = Tree->ConstructWidget<UImage>();
        Img->SetVisibility(ESlateVisibility::HitTestInvisible);
        if (Tex)
        {
            Img->SetBrushFromTexture(Tex, true);
        }
        else
        {
            Img->SetVisibility(ESlateVisibility::Collapsed);
        }
        Box->SetContent(WrapNaturalIcon(Tree, Img));
        OutImage = Img;
        return Box;
    }

    void ResizeNaturalIcon(
        USizeBox* Box,
        const UTexture2D* Tex,
        float MaxWidthPx,
        float MaxHeightPx,
        float Scale,
        bool bReserveFullBounds)
    {
        if (!Box) return;
        const float S = FMath::Max(0.1f, Scale);
        const FVector2D SizePx = bReserveFullBounds
            ? FVector2D(FMath::Max(8.f, MaxWidthPx), FMath::Max(8.f, MaxHeightPx))
            : NaturalIconSizePx(Tex, MaxWidthPx, MaxHeightPx);
        Box->SetWidthOverride(SizePx.X / S);
        Box->SetHeightOverride(SizePx.Y / S);
    }

    bool IsInTownSupply(const UObject* Context, const AActor* OptionalStation)
    {
        const UWorld* World = Context ? Context->GetWorld() : nullptr;
        if (!World) return false;
        if (OptionalStation)
        {
            return UColdSteelCookingSystem::IsLocationInTownSupplyZone(World, OptionalStation->GetActorLocation(), OptionalStation);
        }
        if (const UUserWidget* AsWidget = Cast<UUserWidget>(Context))
        {
            if (const APlayerController* OwnPC = AsWidget->GetOwningPlayer())
            {
                if (const APawn* Pawn = OwnPC->GetPawn())
                {
                    return UColdSteelCookingSystem::IsLocationInTownSupplyZone(World, Pawn->GetActorLocation(), nullptr);
                }
            }
        }
        for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
        {
            if (const APlayerController* PC = It->Get(); PC && PC->IsLocalController())
            {
                if (const APawn* Pawn = PC->GetPawn())
                {
                    return UColdSteelCookingSystem::IsLocationInTownSupplyZone(World, Pawn->GetActorLocation(), nullptr);
                }
            }
        }
        return false;
    }

    FString SupplyBadgeText(bool bInTown)
    {
        return bInTown ? TEXT("城镇供料 · 含主仓库") : TEXT("随身供料 · 背包+夹层");
    }

    FString MaterialSourceCaption(bool bInTown)
    {
        return bInTown ? TEXT("材料来源 · 背包 + 夹层 + 城镇主仓库") : TEXT("材料来源 · 背包 + 夹层");
    }

    USizeBox* BuildCraftBadge(
        UWidgetTree* Tree,
        const FString& Glyph,
        const FLinearColor& Accent,
        const FLinearColor& AccentBg,
        const FLinearColor& AccentBright,
        float Scale,
        UBorder*& OutBorder,
        UTextBlock*& OutGlyphText)
    {
        const float S = FMath::Max(0.1f, Scale);
        auto* Box = Tree->ConstructWidget<USizeBox>();
        Box->SetWidthOverride(34.f / S);
        Box->SetHeightOverride(34.f / S);
        Box->SetVisibility(ESlateVisibility::HitTestInvisible);

        auto* Frame = Tree->ConstructWidget<UBorder>();
        Frame->SetBrush(PillBrush(S, AccentBg, Accent, 8.f));
        Frame->SetPadding(FMargin(0.f));
        Frame->SetHorizontalAlignment(HAlign_Center);
        Frame->SetVerticalAlignment(VAlign_Center);
        Frame->SetVisibility(ESlateVisibility::HitTestInvisible);
        Box->SetContent(Frame);

        auto* Label = Tree->ConstructWidget<UTextBlock>();
        Label->SetText(FText::FromString(Glyph));
        Label->SetFont(TextFont(16.f, S, ColdSteelUI::ETextWeight::SemiBold));
        Label->SetColorAndOpacity(AccentBright);
        Label->SetJustification(ETextJustify::Center);
        Label->SetAutoWrapText(false);
        Label->SetVisibility(ESlateVisibility::HitTestInvisible);
        Frame->SetContent(Label);

        OutBorder = Frame;
        OutGlyphText = Label;
        return Box;
    }

    void UpdateCraftBadge(
        USizeBox* Box,
        UBorder* Frame,
        UTextBlock* Glyph,
        const FLinearColor& Accent,
        const FLinearColor& AccentBg,
        const FLinearColor& AccentBright,
        float Scale,
        const TCHAR* OptionalGlyphText)
    {
        const float S = FMath::Max(0.1f, Scale);
        if (Box)
        {
            Box->SetWidthOverride(34.f / S);
            Box->SetHeightOverride(34.f / S);
        }
        if (Frame)
        {
            Frame->SetBrush(PillBrush(S, AccentBg, Accent, 8.f));
        }
        if (Glyph)
        {
            if (OptionalGlyphText)
            {
                const FString Want(OptionalGlyphText);
                if (Glyph->GetText().ToString() != Want) Glyph->SetText(FText::FromString(Want));
            }
            Glyph->SetFont(TextFont(16.f, S, ColdSteelUI::ETextWeight::SemiBold));
            Glyph->SetColorAndOpacity(AccentBright);
        }
    }

    UBorder* BuildPill(
        UWidgetTree* Tree,
        const FString& Caption,
        const FLinearColor& Fill,
        const FLinearColor& Outline,
        const FLinearColor& TextColor,
        float Scale,
        UTextBlock*& OutLabel,
        float FontPx,
        bool bBold)
    {
        const float S = FMath::Max(0.1f, Scale);
        auto* Pill = Tree->ConstructWidget<UBorder>();
        Pill->SetBrush(PillBrush(S, Fill, Outline, 5.f));
        Pill->SetPadding(FMargin(8.f / S, 2.5f / S));
        Pill->SetHorizontalAlignment(HAlign_Center);
        Pill->SetVerticalAlignment(VAlign_Center);
        Pill->SetVisibility(ESlateVisibility::HitTestInvisible);

        auto* Label = Tree->ConstructWidget<UTextBlock>();
        Label->SetText(FText::FromString(Caption));
        Label->SetFont(TextFont(FontPx, S, bBold ? ColdSteelUI::ETextWeight::SemiBold : ColdSteelUI::ETextWeight::Regular));
        Label->SetColorAndOpacity(TextColor);
        Label->SetAutoWrapText(false);
        Label->SetVisibility(ESlateVisibility::HitTestInvisible);
        Pill->SetContent(Label);

        OutLabel = Label;
        return Pill;
    }

    void UpdatePill(
        UBorder* Pill,
        UTextBlock* Label,
        const FString& Caption,
        const FLinearColor& Fill,
        const FLinearColor& Outline,
        const FLinearColor& TextColor,
        float Scale,
        float FontPx,
        bool bBold)
    {
        const float S = FMath::Max(0.1f, Scale);
        if (Pill)
        {
            Pill->SetBrush(PillBrush(S, Fill, Outline, 5.f));
            Pill->SetPadding(FMargin(8.f / S, 2.5f / S));
        }
        if (Label)
        {
            if (Label->GetText().ToString() != Caption) Label->SetText(FText::FromString(Caption));
            Label->SetFont(TextFont(FontPx, S, bBold ? ColdSteelUI::ETextWeight::SemiBold : ColdSteelUI::ETextWeight::Regular));
            Label->SetColorAndOpacity(TextColor);
        }
    }

    void UpdateSupplyPill(UBorder* Pill, UTextBlock* Label, bool bInTown, float Scale)
    {
        UpdatePill(
            Pill,
            Label,
            SupplyBadgeText(bInTown),
            bInTown ? AccentGoldBg : SurfaceInset,
            bInTown ? AccentGoldDim : CardBorder,
            bInTown ? AccentGoldBright : ColdSteelUI::TextSecondary,
            Scale,
            10.5f,
            true);
    }

    USizeBox* BuildDivider(
        UWidgetTree* Tree,
        float Scale,
        TArray<FSectionDivider>& OutTrack,
        float Opacity)
    {
        const float S = FMath::Max(0.1f, Scale);
        auto* Box = Tree->ConstructWidget<USizeBox>();
        Box->SetHeightOverride(1.f / S);
        Box->SetVisibility(ESlateVisibility::HitTestInvisible);

        auto* Img = Tree->ConstructWidget<UImage>();
        Img->SetBrush(ColdSteelUI::RoundedBrush(CardBorder.CopyWithNewOpacity(Opacity), 0.f, FLinearColor::Transparent, 0.f));
        Img->SetVisibility(ESlateVisibility::HitTestInvisible);
        Box->SetContent(Img);

        OutTrack.Add({Box, Img, Opacity});
        return Box;
    }

    void UpdateDividers(const TArray<FSectionDivider>& Dividers, float Scale)
    {
        const float S = FMath::Max(0.1f, Scale);
        for (const FSectionDivider& Div : Dividers)
        {
            if (auto* Sz = Div.Size.Get())
            {
                Sz->SetHeightOverride(1.f / S);
            }
            if (auto* Img = Div.Line.Get())
            {
                Img->SetBrush(ColdSteelUI::RoundedBrush(CardBorder.CopyWithNewOpacity(Div.Opacity), 0.f, FLinearColor::Transparent, 0.f));
            }
        }
    }

    UBorder* BuildInsetFrame(
        UWidgetTree* Tree,
        float Scale,
        TArray<FInsetFrame>& OutTrack,
        FMargin PaddingPx,
        float BorderOpacity,
        float FillOpacity)
    {
        const float S = FMath::Max(0.1f, Scale);
        auto* Frame = Tree->ConstructWidget<UBorder>();
        const FLinearColor Fill = SurfaceInset.CopyWithNewOpacity(SurfaceInset.A * FillOpacity);
        const FLinearColor Edge = CardBorder.CopyWithNewOpacity(BorderOpacity);
        Frame->SetBrush(ColdSteelUI::RoundedBrush(Fill, 7.f / S, Edge, 1.f / S));
        Frame->SetPadding(FMargin(PaddingPx.Left / S, PaddingPx.Top / S, PaddingPx.Right / S, PaddingPx.Bottom / S));
        OutTrack.Add({Frame, PaddingPx, BorderOpacity, FillOpacity});
        return Frame;
    }

    void UpdateInsetFrames(const TArray<FInsetFrame>& Frames, float Scale)
    {
        const float S = FMath::Max(0.1f, Scale);
        for (const FInsetFrame& Entry : Frames)
        {
            if (auto* Frame = Entry.Border.Get())
            {
                const FLinearColor Fill = SurfaceInset.CopyWithNewOpacity(SurfaceInset.A * Entry.FillOpacity);
                const FLinearColor Edge = CardBorder.CopyWithNewOpacity(Entry.BorderOpacity);
                Frame->SetBrush(ColdSteelUI::RoundedBrush(Fill, 7.f / S, Edge, 1.f / S));
                Frame->SetPadding(FMargin(
                    Entry.PaddingPx.Left / S,
                    Entry.PaddingPx.Top / S,
                    Entry.PaddingPx.Right / S,
                    Entry.PaddingPx.Bottom / S));
            }
        }
    }
}

// ============================================================================
// SColdSteelWorkbenchChrome & UColdSteelWorkbenchChrome
// ============================================================================
void SColdSteelWorkbenchChrome::Construct(const FArguments& Args)
{
    AccentColor = Args._AccentColor;
    CornerRadiusPx = Args._CornerRadiusPx;
    PixelScale = FMath::Max(0.1f, Args._PixelScale);
    bDrawHeaderSeparator = Args._bDrawHeaderSeparator;
    HeaderHeightPx = Args._HeaderHeightPx;
    SetVisibility(EVisibility::HitTestInvisible);
    SetCanTick(false);
}

void SColdSteelWorkbenchChrome::Configure(const FLinearColor& InAccent, float InPixelScale, float InCornerRadiusPx)
{
    const float S = FMath::Max(0.1f, InPixelScale);
    if (!AccentColor.Equals(InAccent, 0.002f) || !FMath::IsNearlyEqual(PixelScale, S, 0.001f) || !FMath::IsNearlyEqual(CornerRadiusPx, InCornerRadiusPx, 0.05f))
    {
        AccentColor = InAccent;
        PixelScale = S;
        CornerRadiusPx = InCornerRadiusPx;
        Invalidate(EInvalidateWidgetReason::Paint);
    }
}

int32 SColdSteelWorkbenchChrome::OnPaint(const FPaintArgs&, const FGeometry& Geometry, const FSlateRect&,
    FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool) const
{
    const FVector2f Sz = FVector2f(Geometry.GetLocalSize());
    if (Sz.X < 36.f || Sz.Y < 28.f) return Layer;

    const FLinearColor Tint = Style.GetColorAndOpacityTint();
    const FSlateBrush* White = FCoreStyle::Get().GetBrush(TEXT("WhiteBrush"));
    const float InvS = 1.f / PixelScale;
    const float R = FMath::Min3(CornerRadiusPx * InvS, Sz.X * 0.35f, Sz.Y * 0.35f);
    const float Leg = 10.f * InvS;
    const float Thick = 1.6f * InvS;

    // 1. Smooth continuous top-center specular accent hairline (28 overlapping spans, zero banding)
    const float HairW = FMath::Min(Sz.X * 0.56f, 340.f * InvS);
    const float HairX0 = (Sz.X - HairW) * 0.5f;
    const float HairH = 1.5f * InvS;
    constexpr int32 Spans = 28;
    const float SegW = HairW / Spans;
    for (int32 I = 0; I < Spans; ++I)
    {
        const float T = (I + 0.5f) / Spans;
        const float CosW = FMath::Cos((T - 0.5f) * PI);
        const float Bell = CosW * CosW;
        const FLinearColor Col = AccentColor.CopyWithNewOpacity(0.88f * Bell) * Tint;
        FSlateDrawElement::MakeBox(
            Out, Layer,
            Geometry.ToPaintGeometry(FVector2f(SegW + 1.0f, HairH), FSlateLayoutTransform(FVector2f(HairX0 + I * SegW, 0.5f * InvS))),
            White, ESlateDrawEffect::None, Col);
    }

    // 2. Four conformal curved metallic corner bezel highlights hugging the rounded bezel
    const FLinearColor CornerCol = AccentColor.CopyWithNewOpacity(0.92f) * Tint;
    auto DrawCorner = [&](FVector2f Center, float StartRad, float EndRad, FVector2f TanStart, FVector2f TanEnd)
    {
        constexpr int32 ArcSteps = 12;
        TArray<FVector2D> Pts;
        Pts.Reserve(ArcSteps + 3);
        Pts.Add(FVector2D(TanStart));
        for (int32 S = 0; S <= ArcSteps; ++S)
        {
            const float A = FMath::Lerp(StartRad, EndRad, float(S) / ArcSteps);
            Pts.Add(FVector2D(Center.X + FMath::Cos(A) * R, Center.Y + FMath::Sin(A) * R));
        }
        Pts.Add(FVector2D(TanEnd));
        FSlateDrawElement::MakeLines(Out, Layer + 1, Geometry.ToPaintGeometry(), Pts, ESlateDrawEffect::None, CornerCol, true, Thick);
    };

    const float Inset = 0.75f * InvS;
    const float W = Sz.X, H = Sz.Y;
    // Top-Left (PI .. 1.5*PI)
    DrawCorner(FVector2f(Inset + R, Inset + R), PI, 1.5f * PI,
        FVector2f(Inset, Inset + R + Leg), FVector2f(Inset + R + Leg, Inset));
    // Top-Right (1.5*PI .. 2*PI)
    DrawCorner(FVector2f(W - Inset - R, Inset + R), 1.5f * PI, 2.f * PI,
        FVector2f(W - Inset - R - Leg, Inset), FVector2f(W - Inset, Inset + R + Leg));
    // Bottom-Right (0 .. 0.5*PI)
    DrawCorner(FVector2f(W - Inset - R, H - Inset - R), 0.f, 0.5f * PI,
        FVector2f(W - Inset, H - Inset - R - Leg), FVector2f(W - Inset - R - Leg, H - Inset));
    // Bottom-Left (0.5*PI .. PI)
    DrawCorner(FVector2f(Inset + R, H - Inset - R), 0.5f * PI, PI,
        FVector2f(Inset + R + Leg, H - Inset), FVector2f(Inset, H - Inset - R - Leg));

    return Layer + 2;
}

void UColdSteelWorkbenchChrome::Configure(const FLinearColor& InAccent, float InPixelScale, float InCornerRadiusPx)
{
    AccentColor = InAccent;
    PixelScale = FMath::Max(0.1f, InPixelScale);
    CornerRadiusPx = InCornerRadiusPx;
    if (SlateChrome.IsValid())
    {
        SlateChrome->Configure(AccentColor, PixelScale, CornerRadiusPx);
    }
}

TSharedRef<SWidget> UColdSteelWorkbenchChrome::RebuildWidget()
{
    SetVisibility(ESlateVisibility::HitTestInvisible);
    SlateChrome = SNew(SColdSteelWorkbenchChrome)
        .AccentColor(AccentColor)
        .CornerRadiusPx(CornerRadiusPx)
        .PixelScale(PixelScale);
    return SlateChrome.ToSharedRef();
}

void UColdSteelWorkbenchChrome::ReleaseSlateResources(bool bReleaseChildren)
{
    Super::ReleaseSlateResources(bReleaseChildren);
    SlateChrome.Reset();
}

// ============================================================================
// SColdSteelWorkbenchStatBar & UColdSteelWorkbenchStatBar
// ============================================================================
void SColdSteelWorkbenchStatBar::Construct(const FArguments& Args)
{
    Base01 = FMath::Clamp(Args._Base01, 0.f, 1.f);
    Floor01 = FMath::Clamp(Args._Floor01, 0.f, 1.f);
    Ceiling01 = FMath::Clamp(Args._Ceiling01, 0.f, 1.f);
    PixelScale = FMath::Max(0.1f, Args._PixelScale);
    FloorColor = Args._FloorColor;
    CeilingColor = Args._CeilingColor;
    SetVisibility(EVisibility::HitTestInvisible);
    SetCanTick(false);
}

void SColdSteelWorkbenchStatBar::UpdateValues(float InBase01, float InFloor01, float InCeiling01, float InPixelScale,
    const FLinearColor* InFloorColor, const FLinearColor* InCeilingColor)
{
    const float NB = FMath::Clamp(InBase01, 0.f, 1.f);
    const float NF = FMath::Clamp(InFloor01, 0.f, 1.f);
    const float NC = FMath::Clamp(InCeiling01, 0.f, 1.f);
    const float NS = InPixelScale > 0.f ? FMath::Max(0.1f, InPixelScale) : PixelScale;
    const FLinearColor NFloorCol = InFloorColor ? *InFloorColor : FloorColor;
    const FLinearColor NCeilCol = InCeilingColor ? *InCeilingColor : CeilingColor;
    if (!FMath::IsNearlyEqual(Base01, NB, 0.002f) || !FMath::IsNearlyEqual(Floor01, NF, 0.002f)
        || !FMath::IsNearlyEqual(Ceiling01, NC, 0.002f) || !FMath::IsNearlyEqual(PixelScale, NS, 0.001f)
        || !FloorColor.Equals(NFloorCol, 0.002f) || !CeilingColor.Equals(NCeilCol, 0.002f))
    {
        Base01 = NB;
        Floor01 = NF;
        Ceiling01 = NC;
        PixelScale = NS;
        FloorColor = NFloorCol;
        CeilingColor = NCeilCol;
        Invalidate(EInvalidateWidgetReason::Paint);
    }
}

FVector2D SColdSteelWorkbenchStatBar::ComputeDesiredSize(float) const
{
    return FVector2D(120.f / PixelScale, 10.f / PixelScale);
}

int32 SColdSteelWorkbenchStatBar::OnPaint(const FPaintArgs&, const FGeometry& Geometry, const FSlateRect&,
    FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool) const
{
    const FVector2f Sz = FVector2f(Geometry.GetLocalSize());
    if (Sz.X < 6.f || Sz.Y < 2.f) return Layer;

    const FLinearColor Tint = Style.GetColorAndOpacityTint();
    const float InvS = 1.f / PixelScale;
    const float TrackH = FMath::Min(Sz.Y, 8.f * InvS);
    const float TrackY = (Sz.Y - TrackH) * 0.5f;
    const float Radius = TrackH * 0.5f;

    auto DrawBar = [&](int32 DrawLayer, float X, float W, float Y, float H, float R, const FLinearColor& Fill,
        const FLinearColor& Outline = FLinearColor::Transparent, float OutlineW = 0.f)
    {
        if (W <= 0.5f) return;
        FSlateBrush Brush = ColdSteelUI::RoundedBrush(FLinearColor::White, R, Outline, OutlineW);
        Brush.OutlineSettings.bUseBrushTransparency = false;
        FSlateDrawElement::MakeBox(
            Out, DrawLayer,
            Geometry.ToPaintGeometry(FVector2f(W, H), FSlateLayoutTransform(FVector2f(X, Y))),
            &Brush, ESlateDrawEffect::None, Fill * Tint);
    };

    // 1. Recessed dark track
    DrawBar(Layer, 0.f, Sz.X, TrackY, TrackH, Radius,
        FLinearColor::FromSRGBColor(FColor(10, 14, 21, 240)),
        FLinearColor::FromSRGBColor(FColor(54, 70, 94, 128)), 1.f * InvS);

    const float Pad = 1.f * InvS;
    const float UsableW = FMath::Max(1.f, Sz.X - Pad * 2.f);
    const float FillH = FMath::Max(2.f * InvS, TrackH - Pad * 2.f);
    const float FillY = TrackY + Pad;
    const float FillR = FMath::Max(1.f * InvS, FillH * 0.5f);

    // 2. Max mastery ceiling (warm gold translucent band)
    if (Ceiling01 > FMath::Max(Base01, Floor01) + 0.004f)
    {
        DrawBar(Layer + 1, Pad, FMath::Clamp(UsableW * Ceiling01, FillH, UsableW), FillY, FillH, FillR, CeilingColor);
    }

    // 3. Guaranteed material floor / enhancement delta (emerald green)
    if (Floor01 > Base01 + 0.004f)
    {
        DrawBar(Layer + 2, Pad, FMath::Clamp(UsableW * Floor01, FillH, UsableW), FillY, FillH, FillR, FloorColor);
    }

    // 4. Base weapon stat (crisp cold steel)
    if (Base01 > 0.004f)
    {
        const FLinearColor BaseCol = FLinearColor::FromSRGBColor(FColor(184, 204, 230, 255));
        DrawBar(Layer + 3, Pad, FMath::Clamp(UsableW * Base01, FillH, UsableW), FillY, FillH, FillR, BaseCol);
    }

    return Layer + 4;
}

void UColdSteelWorkbenchStatBar::SetValues(float InBase01, float InFloor01, float InCeiling01, float InPixelScale)
{
    Base01 = FMath::Clamp(InBase01, 0.f, 1.f);
    Floor01 = FMath::Clamp(InFloor01, 0.f, 1.f);
    Ceiling01 = FMath::Clamp(InCeiling01, 0.f, 1.f);
    if (InPixelScale > 0.f) PixelScale = FMath::Max(0.1f, InPixelScale);
    if (SlateBar.IsValid())
    {
        SlateBar->UpdateValues(Base01, Floor01, Ceiling01, PixelScale);
    }
}

TSharedRef<SWidget> UColdSteelWorkbenchStatBar::RebuildWidget()
{
    SetVisibility(ESlateVisibility::HitTestInvisible);
    SlateBar = SNew(SColdSteelWorkbenchStatBar)
        .Base01(Base01)
        .Floor01(Floor01)
        .Ceiling01(Ceiling01)
        .PixelScale(PixelScale);
    return SlateBar.ToSharedRef();
}

void UColdSteelWorkbenchStatBar::ReleaseSlateResources(bool bReleaseChildren)
{
    Super::ReleaseSlateResources(bReleaseChildren);
    SlateBar.Reset();
}

// ============================================================================
// SColdSteelEdgeChevron & UColdSteelEdgeChevron
// ============================================================================
void SColdSteelEdgeChevron::Construct(const FArguments& Args)
{
    bPointRight = Args._bPointRight;
    Color = Args._Color;
    PixelScale = FMath::Max(0.1f, Args._PixelScale);
    SetVisibility(EVisibility::HitTestInvisible);
    SetCanTick(false);
}

void SColdSteelEdgeChevron::Configure(bool bInPointRight, const FLinearColor& InColor, float InPixelScale)
{
    const float S = FMath::Max(0.1f, InPixelScale);
    if (bPointRight != bInPointRight || !Color.Equals(InColor, 0.002f) || !FMath::IsNearlyEqual(PixelScale, S, 0.001f))
    {
        bPointRight = bInPointRight;
        Color = InColor;
        PixelScale = S;
        Invalidate(EInvalidateWidgetReason::LayoutAndVolatility);
    }
}

FVector2D SColdSteelEdgeChevron::ComputeDesiredSize(float) const
{
    const float InvS = 1.f / PixelScale;
    return FVector2D(16.f * InvS, 12.f * InvS);
}

int32 SColdSteelEdgeChevron::OnPaint(const FPaintArgs&, const FGeometry& Geometry, const FSlateRect&,
    FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool) const
{
    const FVector2f Sz = FVector2f(Geometry.GetLocalSize());
    if (Sz.X < 6.f || Sz.Y < 6.f) return Layer;

    const float InvS = 1.f / PixelScale;
    const FLinearColor PrimaryCol = Color * Style.GetColorAndOpacityTint();
    const FLinearColor EchoCol = PrimaryCol.CopyWithNewOpacity(PrimaryCol.A * 0.44f);
    const float Cx = Sz.X * 0.5f;
    const float Cy = Sz.Y * 0.5f;
    const float Dir = bPointRight ? 1.f : -1.f;
    const float WingX = 3.4f * InvS;
    const float HalfH = FMath::Min(Sz.Y * 0.40f, 4.6f * InvS);
    const float PairShift = 2.2f * InvS;

    // Leading bright chevron (pointing into the motion direction)
    const float LeadTipX = Cx + Dir * (PairShift + WingX * 0.5f);
    const float LeadBackX = LeadTipX - Dir * WingX;
    const TArray<FVector2D> LeadPts = {
        FVector2D(LeadBackX, Cy - HalfH),
        FVector2D(LeadTipX, Cy),
        FVector2D(LeadBackX, Cy + HalfH)
    };

    // Subtle trailing echo chevron (4.4px behind for crisp machined « / » directional read)
    const float EchoTipX = Cx - Dir * (PairShift - WingX * 0.5f);
    const float EchoBackX = EchoTipX - Dir * WingX;
    const float EchoHalfH = HalfH * 0.86f;
    const TArray<FVector2D> EchoPts = {
        FVector2D(EchoBackX, Cy - EchoHalfH),
        FVector2D(EchoTipX, Cy),
        FVector2D(EchoBackX, Cy + EchoHalfH)
    };

    FSlateDrawElement::MakeLines(Out, Layer, Geometry.ToPaintGeometry(), EchoPts, ESlateDrawEffect::None, EchoCol, true, FMath::Max(1.1f, 1.4f * InvS));
    FSlateDrawElement::MakeLines(Out, Layer + 1, Geometry.ToPaintGeometry(), LeadPts, ESlateDrawEffect::None, PrimaryCol, true, FMath::Max(1.35f, 1.9f * InvS));
    return Layer + 2;
}

void UColdSteelEdgeChevron::Configure(bool bInPointRight, const FLinearColor& InColor, float InPixelScale)
{
    bPointRight = bInPointRight;
    Color = InColor;
    PixelScale = FMath::Max(0.1f, InPixelScale);
    if (SlateChevron.IsValid())
    {
        SlateChevron->Configure(bPointRight, Color, PixelScale);
    }
}

TSharedRef<SWidget> UColdSteelEdgeChevron::RebuildWidget()
{
    SlateChevron = SNew(SColdSteelEdgeChevron)
        .bPointRight(bPointRight)
        .Color(Color)
        .PixelScale(PixelScale);
    return SlateChevron.ToSharedRef();
}

void UColdSteelEdgeChevron::ReleaseSlateResources(bool bReleaseChildren)
{
    Super::ReleaseSlateResources(bReleaseChildren);
    SlateChevron.Reset();
}

// ============================================================================
// SColdSteelEdgeTabChrome & UColdSteelEdgeTabChrome
// ============================================================================
void SColdSteelEdgeTabChrome::Construct(const FArguments& Args)
{
    AccentColor = Args._AccentColor;
    bExpanded = Args._bExpanded;
    PixelScale = FMath::Max(0.1f, Args._PixelScale);
    SetVisibility(EVisibility::HitTestInvisible);
    SetCanTick(false);
}

void SColdSteelEdgeTabChrome::Configure(const FLinearColor& InAccent, bool bInExpanded, float InPixelScale)
{
    const float S = FMath::Max(0.1f, InPixelScale);
    if (!AccentColor.Equals(InAccent, 0.002f) || bExpanded != bInExpanded || !FMath::IsNearlyEqual(PixelScale, S, 0.001f))
    {
        AccentColor = InAccent;
        bExpanded = bInExpanded;
        PixelScale = S;
        Invalidate(EInvalidateWidgetReason::Paint);
    }
}

int32 SColdSteelEdgeTabChrome::OnPaint(const FPaintArgs&, const FGeometry& Geometry, const FSlateRect&,
    FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool) const
{
    const FVector2f Sz = FVector2f(Geometry.GetLocalSize());
    if (Sz.X < 12.f || Sz.Y < 24.f) return Layer;

    const float InvS = 1.f / PixelScale;
    const FLinearColor Tint = Style.GetColorAndOpacityTint();
    const FSlateBrush* White = FCoreStyle::Get().GetBrush(TEXT("WhiteBrush"));
    const float R = FMath::Min3(8.f * InvS, Sz.X * 0.42f, Sz.Y * 0.25f);
    const float Inset = 0.75f * InvS;

    // 1. Cosine-faded vertical metallic accent bar along the left outer spine
    const float BarH = FMath::Max(12.f * InvS, Sz.Y - (R + 4.f * InvS) * 2.f);
    const float BarY0 = (Sz.Y - BarH) * 0.5f;
    const float BarW = (bExpanded ? 2.0f : 1.6f) * InvS;
    const float PeakAlpha = bExpanded ? 0.94f : 0.62f;
    constexpr int32 Spans = 18;
    const float SegH = BarH / Spans;
    for (int32 I = 0; I < Spans; ++I)
    {
        const float T = (I + 0.5f) / Spans;
        const float CosW = FMath::Cos((T - 0.5f) * PI);
        const float Bell = CosW * CosW;
        const FLinearColor Col = AccentColor.CopyWithNewOpacity(PeakAlpha * Bell) * Tint;
        FSlateDrawElement::MakeBox(
            Out, Layer,
            Geometry.ToPaintGeometry(FVector2f(BarW, SegH + 0.8f), FSlateLayoutTransform(FVector2f(Inset, BarY0 + I * SegH))),
            White, ESlateDrawEffect::None, Col);
    }

    // 2. Curved top-left and bottom-left metallic corner arcs hugging the 8px rounded outer edge
    const FLinearColor CornerCol = AccentColor.CopyWithNewOpacity(bExpanded ? 0.92f : 0.58f) * Tint;
    const float Leg = 5.5f * InvS;
    const float Thick = 1.4f * InvS;
    auto DrawCorner = [&](FVector2f Center, float StartRad, float EndRad, FVector2f TanStart, FVector2f TanEnd)
    {
        constexpr int32 ArcSteps = 10;
        TArray<FVector2D> Pts;
        Pts.Reserve(ArcSteps + 3);
        Pts.Add(FVector2D(TanStart));
        for (int32 SIdx = 0; SIdx <= ArcSteps; ++SIdx)
        {
            const float A = FMath::Lerp(StartRad, EndRad, float(SIdx) / ArcSteps);
            Pts.Add(FVector2D(Center.X + FMath::Cos(A) * R, Center.Y + FMath::Sin(A) * R));
        }
        Pts.Add(FVector2D(TanEnd));
        FSlateDrawElement::MakeLines(Out, Layer + 1, Geometry.ToPaintGeometry(), Pts, ESlateDrawEffect::None, CornerCol, true, Thick);
    };

    // Top-Left arc (PI .. 1.5*PI)
    DrawCorner(FVector2f(Inset + R, Inset + R), PI, 1.5f * PI,
        FVector2f(Inset, Inset + R + Leg), FVector2f(Inset + R + Leg, Inset));
    // Bottom-Left arc (0.5*PI .. PI)
    DrawCorner(FVector2f(Inset + R, Sz.Y - Inset - R), 0.5f * PI, PI,
        FVector2f(Inset + R + Leg, Sz.Y - Inset), FVector2f(Inset, Sz.Y - Inset - R - Leg));

    return Layer + 2;
}

void UColdSteelEdgeTabChrome::Configure(const FLinearColor& InAccent, bool bInExpanded, float InPixelScale)
{
    AccentColor = InAccent;
    bExpanded = bInExpanded;
    PixelScale = FMath::Max(0.1f, InPixelScale);
    if (SlateChrome.IsValid())
    {
        SlateChrome->Configure(AccentColor, bExpanded, PixelScale);
    }
}

TSharedRef<SWidget> UColdSteelEdgeTabChrome::RebuildWidget()
{
    SlateChrome = SNew(SColdSteelEdgeTabChrome)
        .AccentColor(AccentColor)
        .bExpanded(bExpanded)
        .PixelScale(PixelScale);
    return SlateChrome.ToSharedRef();
}

void UColdSteelEdgeTabChrome::ReleaseSlateResources(bool bReleaseChildren)
{
    Super::ReleaseSlateResources(bReleaseChildren);
    SlateChrome.Reset();
}
