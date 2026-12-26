#pragma once

#include "CoreMinimal.h"
#include "ColdSteelUIStyle.h"
#include "Components/Widget.h"
#include "Styling/SlateTypes.h"
#include "Widgets/SLeafWidget.h"
#include "ColdSteelWorkbenchTheme.generated.h"

class UBackgroundBlur;
class UBorder;
class UButton;
class UHorizontalBox;
class UImage;
class UScaleBox;
class USizeBox;
class UTextBlock;
class UTexture2D;
class UWidgetTree;
class UColdSteelEdgeChevron;
class UColdSteelEdgeTabChrome;

/**
 * Shared Cold Steel V2 workbench design tokens, machined chrome overlay, 3-segment mastery preview bar,
 * cached icon loader, and button/pill styling helpers (2026-12-25 Workbench Panel Unification).
 */
namespace ColdSteelWorkbenchTheme
{
    // --- Core Cold Steel V2 Gunsteel Surfaces ---
    inline const FLinearColor SurfaceShell    = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("11161FF8")));
    inline const FLinearColor SurfaceHeader   = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("171F2DFC")));
    inline const FLinearColor SurfaceCard     = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("151C29EC")));
    inline const FLinearColor SurfaceInset    = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("0E131DF2")));
    inline const FLinearColor SurfaceShowcase = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("0B1019F4")));
    inline const FLinearColor SurfaceFooter   = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("0D121BFA")));

    // --- Machined Bezel & Hairline Borders ---
    inline const FLinearColor BezelOuter      = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("546680FF")));
    inline const FLinearColor BezelInner      = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("0B0F17FF")));
    inline const FLinearColor CardBorder      = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("2E3A4CFF")));
    inline const FLinearColor SubtleBorder    = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("222C3CFF")));

    // --- Per-Craft Identity Accents (restrained metallic highlights on shared dark gunsteel) ---
    inline const FLinearColor AccentGold       = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("D6B87EFF"))); // Blacksmith / Generic
    inline const FLinearColor AccentGoldBright = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("F0DAA4FF")));
    inline const FLinearColor AccentGoldBg     = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("322A1EE8")));
    inline const FLinearColor AccentGoldDim    = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("84704CFF")));

    inline const FLinearColor AccentWood       = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("EEB662FF"))); // Woodworking
    inline const FLinearColor AccentWoodBright = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("FCDEA6FF")));
    inline const FLinearColor AccentWoodBg     = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("342818E8")));

    inline const FLinearColor AccentTailor     = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("78BCE8FF"))); // Tailoring
    inline const FLinearColor AccentTailorBright = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("B6E0FAFF")));
    inline const FLinearColor AccentTailorBg   = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("192A3AE8")));

    inline const FLinearColor AccentFire       = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("F69048FF"))); // Smelting / Campfire
    inline const FLinearColor AccentFireBright = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("FFC694FF")));
    inline const FLinearColor AccentFireBg     = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("3A2214E8")));

    inline const FLinearColor AccentAlchemy    = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("4EE0B4FF"))); // Alchemy / Planting
    inline const FLinearColor AccentAlchemyBright = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("9EF4D8FF")));
    inline const FLinearColor AccentAlchemyBg  = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("14322AE8")));

    inline const FLinearColor AccentArcane     = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("BC9EFCFF"))); // Enhancement
    inline const FLinearColor AccentArcaneBright = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("E2D0FFFF")));
    inline const FLinearColor AccentArcaneBg   = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("2C1C40E8")));

    inline const FLinearColor AccentSteelBlue  = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("60C4FFFF"))); // Gun Assembly / Generic
    inline const FLinearColor AccentSteelBlueBg = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("162838E8")));

    inline const FLinearColor AccentDanger     = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("FF6C7AFF"))); // Incinerator / Close
    inline const FLinearColor AccentDangerBorder = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("A8404EFF")));
    inline const FLinearColor AccentDangerBg   = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("38161EE8")));

    inline const FLinearColor PositiveBg       = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("13342AE8")));
    inline const FLinearColor PositiveBorder   = FLinearColor::FromSRGBColor(FColor::FromHex(TEXT("2E946CFF")));

    enum class EButtonKind : uint8
    {
        Neutral,
        PrimaryAccent,
        Secondary,
        CloseEsc,
        RulesPill,
        ChipIdle,
        ChipSelected,
        Positive,
        Danger
    };

    FPSGAME_API FSlateBrush ShellBrush(float Scale);
    FPSGAME_API FSlateBrush HeaderBrush(float Scale);
    FPSGAME_API FSlateBrush FooterBrush(float Scale);
    FPSGAME_API FSlateBrush CardBrush(float Scale, bool bSelected = false, const FLinearColor& Accent = AccentGold);
    FPSGAME_API FSlateBrush InsetBrush(float Scale, const FLinearColor& Outline = SubtleBorder);
    FPSGAME_API FSlateBrush ShowcaseBrush(float Scale);
    FPSGAME_API FSlateBrush PillBrush(float Scale, const FLinearColor& Fill, const FLinearColor& Outline, float RadiusPx = 6.f);

    /** Crisp SDF-antialiased procedural icon brushes (zero core-style white-square fallback in game/D3D12). */
    FPSGAME_API FSlateBrush DownArrowBrush(float Scale, float SizePx = 10.f);
    FPSGAME_API FSlateBrush SearchGlassBrush(float Scale, float SizePx = 14.f);
    FPSGAME_API FSlateBrush ClearCrossBrush(float Scale, float SizePx = 12.f);

    /**
     * Unified Cold Steel V2 workbench typography helpers (screen px -> Slate pt):
     * - Display titles (>= 17.5px emphasized): Bold (700)
     * - Section headers, buttons, chips, pills (< 17.5px emphasized): SemiBold (600) — eliminates heavy-Bold vs thin-Regular clash
     * - Body, descriptions, captions: Regular (400)
     */
    FPSGAME_API FSlateFontInfo TextFont(float Pixels, float Scale, ColdSteelUI::ETextWeight Weight = ColdSteelUI::ETextWeight::Regular);
    FPSGAME_API FSlateFontInfo WorkbenchFont(float Pixels, float Scale, bool bNumeric = false, bool bEmphasized = false);

    /** Shared vertical left-edge machined drawer-ear dimensions (Warehouse toggle & Furnace upgrade tab). */
    inline constexpr float EdgeTabWidthPx = 38.f;
    inline constexpr float EdgeTabHeightPx = 88.f;

    struct FVerticalEdgeTabWidgets
    {
        UBorder* Border = nullptr;
        UButton* Button = nullptr;
        UColdSteelEdgeTabChrome* Chrome = nullptr;
        UColdSteelEdgeChevron* Chevron = nullptr;
        USizeBox* DividerSize = nullptr;
        UImage* Divider = nullptr;
        UTextBlock* TopChar = nullptr;
        UTextBlock* BottomChar = nullptr;
    };

    FPSGAME_API FVerticalEdgeTabWidgets BuildVerticalEdgeTab(
        UWidgetTree* Tree,
        float Scale,
        const FLinearColor& Accent,
        const FLinearColor& AccentBright);

    FPSGAME_API void UpdateVerticalEdgeTab(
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
        const TCHAR* OpenTooltip);

    FPSGAME_API void StyleEdgeDrawerTab(
        UBorder* TabBorder,
        UButton* TabButton,
        UTextBlock* TabLabel,
        float Scale,
        bool bExpanded,
        const FLinearColor& Accent);

    FPSGAME_API FButtonStyle MakeButtonStyle(float Scale, EButtonKind Kind, const FLinearColor& Accent = AccentGold);
    FPSGAME_API void DisableButtonFocus(UButton* Button);
    FPSGAME_API void StyleButton(UButton* Button, float Scale, EButtonKind Kind, const FLinearColor& Accent = AccentGold);
    /** Keeps high-contrast dark ink on enabled PrimaryAccent buttons and legible silver ink when disabled. */
    FPSGAME_API void SyncPrimaryButtonInk(UButton* Button, UTextBlock* Label = nullptr);

    /** Disables redundant GPU full-screen blur behind 97%-opaque gunsteel shells while keeping widget pointers valid. */
    FPSGAME_API void DisableRedundantBlur(UBackgroundBlur* Blur);

    /** Routes Content/ColdSteelData/<RelPath> PNG loads through GameInstance UColdSteelDataIconCache (dedicated-server safe). */
    FPSGAME_API UTexture2D* LoadIcon(const UObject* Context, const FString& RelativePath);

    /** Computes aspect-preserving physical pixel dimensions fitting inside MaxWidthPx x MaxHeightPx without distortion. */
    FPSGAME_API FVector2D NaturalIconSizePx(const UTexture2D* Tex, float MaxWidthPx, float MaxHeightPx);

    /** Builds a USizeBox -> UScaleBox(ScaleToFit) -> UImage that preserves exact texture aspect ratio (zero stretching/squashing). */
    FPSGAME_API USizeBox* BuildNaturalIcon(
        UWidgetTree* Tree,
        UTexture2D* Tex,
        float MaxWidthPx,
        float MaxHeightPx,
        float Scale,
        UImage*& OutImage,
        bool bReserveFullBounds = false);

    /** Wraps an existing dynamic-brush UImage inside a centered UScaleBox(ScaleToFit) so runtime SetBrush calls never distort. */
    FPSGAME_API UWidget* WrapNaturalIcon(UWidgetTree* Tree, UImage* Img);

    /** Resizes an icon USizeBox built with BuildNaturalIcon on DPI Scale changes while keeping native aspect ratio. */
    FPSGAME_API void ResizeNaturalIcon(
        USizeBox* Box,
        const UTexture2D* Tex,
        float MaxWidthPx,
        float MaxHeightPx,
        float Scale,
        bool bReserveFullBounds = false);

    /** True when the player's current location is within town supply coverage (Bag + Compartment + Main Warehouse). */
    FPSGAME_API bool IsInTownSupply(const UObject* Context, const AActor* OptionalStation = nullptr);
    FPSGAME_API FString SupplyBadgeText(bool bInTown);
    FPSGAME_API FString MaterialSourceCaption(bool bInTown);

    /** Creates the 34x34 framed craft identity emblem (e.g. 锻 / 木 / 裁 / 枪 / 造 / 炼 / 磨 / 种 / 火). */
    FPSGAME_API USizeBox* BuildCraftBadge(
        UWidgetTree* Tree,
        const FString& Glyph,
        const FLinearColor& Accent,
        const FLinearColor& AccentBg,
        const FLinearColor& AccentBright,
        float Scale,
        UBorder*& OutBorder,
        UTextBlock*& OutGlyphText);

    /** Keeps craft badge size (34x34), brush, and 16px SemiBold glyph identical across all workbenches. */
    FPSGAME_API void UpdateCraftBadge(
        USizeBox* Box,
        UBorder* Frame,
        UTextBlock* Glyph,
        const FLinearColor& Accent,
        const FLinearColor& AccentBg,
        const FLinearColor& AccentBright,
        float Scale,
        const TCHAR* OptionalGlyphText = nullptr);

    /** Creates a compact rounded status pill (e.g. town supply badge, potential badge, sufficiency badge). */
    FPSGAME_API UBorder* BuildPill(
        UWidgetTree* Tree,
        const FString& Caption,
        const FLinearColor& Fill,
        const FLinearColor& Outline,
        const FLinearColor& TextColor,
        float Scale,
        UTextBlock*& OutLabel,
        float FontPx = 10.5f,
        bool bBold = true);

    /** Updates a pill created via BuildPill on scale or state changes. */
    FPSGAME_API void UpdatePill(
        UBorder* Pill,
        UTextBlock* Label,
        const FString& Caption,
        const FLinearColor& Fill,
        const FLinearColor& Outline,
        const FLinearColor& TextColor,
        float Scale,
        float FontPx = 10.5f,
        bool bBold = true);

    /** Single source of truth for the header town/portable supply pill across all workbenches. */
    FPSGAME_API void UpdateSupplyPill(UBorder* Pill, UTextBlock* Label, bool bInTown, float Scale);

    /** Reusable 1px structural horizontal hairline for separating logical zones inside cards. */
    struct FSectionDivider
    {
        TWeakObjectPtr<USizeBox> Size;
        TWeakObjectPtr<UImage> Line;
        float Opacity = 0.72f;
    };

    FPSGAME_API USizeBox* BuildDivider(
        UWidgetTree* Tree,
        float Scale,
        TArray<FSectionDivider>& OutTrack,
        float Opacity = 0.72f);

    FPSGAME_API void UpdateDividers(const TArray<FSectionDivider>& Dividers, float Scale);

    /** Reusable dark gunsteel rounded inset container for material tables, KPI tiles, and hint strips. */
    struct FInsetFrame
    {
        TWeakObjectPtr<UBorder> Border;
        FMargin PaddingPx = FMargin(10.f, 8.f);
        float BorderOpacity = 0.70f;
        float FillOpacity = 1.f;
    };

    FPSGAME_API UBorder* BuildInsetFrame(
        UWidgetTree* Tree,
        float Scale,
        TArray<FInsetFrame>& OutTrack,
        FMargin PaddingPx = FMargin(10.f, 8.f),
        float BorderOpacity = 0.70f,
        float FillOpacity = 1.f);

    FPSGAME_API void UpdateInsetFrames(const TArray<FInsetFrame>& Frames, float Scale);

    /** Formats Esc close button caption consistently across workbenches. */
    inline const TCHAR* EscCloseCaption() { return TEXT("Esc 关闭"); }
    inline const TCHAR* RulesButtonCaption(bool bExpanded) { return bExpanded ? TEXT("规则 -") : TEXT("规则 ?"); }
}

/**
 * Pure Slate machined Cold Steel V2 bezel overlay:
 * - 1px inner dark bevel + 1px crisp outer metallic bezel
 * - Smooth fading top-center accent hairline
 * - 4 conformal curved metallic corner arcs hugging the 12px rounded bezel (zero 90-degree corner clash)
 * Always HitTestInvisible and SetCanTick(false).
 */
class FPSGAME_API SColdSteelWorkbenchChrome final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SColdSteelWorkbenchChrome)
        : _AccentColor(ColdSteelWorkbenchTheme::AccentGold)
        , _CornerRadiusPx(12.f)
        , _PixelScale(1.f)
        , _bDrawHeaderSeparator(false)
        , _HeaderHeightPx(0.f)
    {}
        SLATE_ARGUMENT(FLinearColor, AccentColor)
        SLATE_ARGUMENT(float, CornerRadiusPx)
        SLATE_ARGUMENT(float, PixelScale)
        SLATE_ARGUMENT(bool, bDrawHeaderSeparator)
        SLATE_ARGUMENT(float, HeaderHeightPx)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args);
    void Configure(const FLinearColor& InAccent, float InPixelScale, float InCornerRadiusPx = 12.f);

    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D::ZeroVector; }
    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& Geometry, const FSlateRect&,
        FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool) const override;

private:
    FLinearColor AccentColor = ColdSteelWorkbenchTheme::AccentGold;
    float CornerRadiusPx = 12.f;
    float PixelScale = 1.f;
    bool bDrawHeaderSeparator = false;
    float HeaderHeightPx = 0.f;
};

/** UMG wrapper for SColdSteelWorkbenchChrome so UMG workbenches mount it cleanly inside an Overlay. */
UCLASS()
class FPSGAME_API UColdSteelWorkbenchChrome : public UWidget
{
    GENERATED_BODY()

public:
    void Configure(const FLinearColor& InAccent, float InPixelScale, float InCornerRadiusPx = 12.f);

protected:
    virtual TSharedRef<SWidget> RebuildWidget() override;
    virtual void ReleaseSlateResources(bool bReleaseChildren) override;

private:
    FLinearColor AccentColor = ColdSteelWorkbenchTheme::AccentGold;
    float CornerRadiusPx = 12.f;
    float PixelScale = 1.f;
    TSharedPtr<SColdSteelWorkbenchChrome> SlateChrome;
};

/**
 * 3-segment Cold Steel V2 mastery preview bar (Base steel + Guaranteed Material Floor emerald + Max Mastery Ceiling gold).
 * Also serves as 2-segment before->after delta bar when Ceiling01 <= Floor01 (e.g. Arcane Enhancement).
 * Always HitTestInvisible and SetCanTick(false).
 */
class FPSGAME_API SColdSteelWorkbenchStatBar final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SColdSteelWorkbenchStatBar)
        : _Base01(0.5f)
        , _Floor01(0.5f)
        , _Ceiling01(0.5f)
        , _PixelScale(1.f)
        , _FloorColor(ColdSteelUI::ItemTooltipPositive)
        , _CeilingColor(FLinearColor::FromSRGBColor(FColor(156, 126, 74, 235)))
    {}
        SLATE_ARGUMENT(float, Base01)
        SLATE_ARGUMENT(float, Floor01)
        SLATE_ARGUMENT(float, Ceiling01)
        SLATE_ARGUMENT(float, PixelScale)
        SLATE_ARGUMENT(FLinearColor, FloorColor)
        SLATE_ARGUMENT(FLinearColor, CeilingColor)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args);
    void UpdateValues(float InBase01, float InFloor01, float InCeiling01, float InPixelScale = -1.f,
        const FLinearColor* InFloorColor = nullptr, const FLinearColor* InCeilingColor = nullptr);

    virtual FVector2D ComputeDesiredSize(float) const override;
    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& Geometry, const FSlateRect&,
        FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool) const override;

private:
    float Base01 = 0.5f;
    float Floor01 = 0.5f;
    float Ceiling01 = 0.5f;
    float PixelScale = 1.f;
    FLinearColor FloorColor = ColdSteelUI::ItemTooltipPositive;
    FLinearColor CeilingColor = FLinearColor::FromSRGBColor(FColor(156, 126, 74, 235));
};

/** UMG wrapper for SColdSteelWorkbenchStatBar. */
UCLASS()
class FPSGAME_API UColdSteelWorkbenchStatBar : public UWidget
{
    GENERATED_BODY()

public:
    void SetValues(float InBase01, float InFloor01, float InCeiling01, float InPixelScale = -1.f);

protected:
    virtual TSharedRef<SWidget> RebuildWidget() override;
    virtual void ReleaseSlateResources(bool bReleaseChildren) override;

private:
    float Base01 = 0.5f;
    float Floor01 = 0.5f;
    float Ceiling01 = 0.5f;
    float PixelScale = 1.f;
    TSharedPtr<SColdSteelWorkbenchStatBar> SlateBar;
};

/**
 * Pure vector directional chevron (< or >) for side-edge drawer tabs (Warehouse toggle & Furnace upgrade).
 * Drawn with anti-aliased Slate MakeLines so it never depends on font glyph coverage and stays crisp at any DPI.
 * Always HitTestInvisible and SetCanTick(false).
 */
class FPSGAME_API SColdSteelEdgeChevron final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SColdSteelEdgeChevron)
        : _bPointRight(false)
        , _Color(ColdSteelWorkbenchTheme::AccentGoldBright)
        , _PixelScale(1.f)
    {}
        SLATE_ARGUMENT(bool, bPointRight)
        SLATE_ARGUMENT(FLinearColor, Color)
        SLATE_ARGUMENT(float, PixelScale)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args);
    void Configure(bool bInPointRight, const FLinearColor& InColor, float InPixelScale);

    virtual FVector2D ComputeDesiredSize(float) const override;
    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& Geometry, const FSlateRect&,
        FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool) const override;

private:
    bool bPointRight = false;
    FLinearColor Color = ColdSteelWorkbenchTheme::AccentGoldBright;
    float PixelScale = 1.f;
};

/** UMG wrapper for SColdSteelEdgeChevron. */
UCLASS()
class FPSGAME_API UColdSteelEdgeChevron : public UWidget
{
    GENERATED_BODY()

public:
    void Configure(bool bInPointRight, const FLinearColor& InColor, float InPixelScale);

protected:
    virtual TSharedRef<SWidget> RebuildWidget() override;
    virtual void ReleaseSlateResources(bool bReleaseChildren) override;

private:
    bool bPointRight = false;
    FLinearColor Color = ColdSteelWorkbenchTheme::AccentGoldBright;
    float PixelScale = 1.f;
    TSharedPtr<SColdSteelEdgeChevron> SlateChevron;
};

/**
 * Pure Slate machined Cold Steel V2 chrome overlay for vertical left-edge drawer-ear tabs:
 * - Cosine-faded vertical metallic accent bar along the left outer spine
 * - Top-left and bottom-left conformal curved corner highlights hugging the 8px rounded outer bezel
 * Always HitTestInvisible and SetCanTick(false).
 */
class FPSGAME_API SColdSteelEdgeTabChrome final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SColdSteelEdgeTabChrome)
        : _AccentColor(ColdSteelWorkbenchTheme::AccentGold)
        , _bExpanded(false)
        , _PixelScale(1.f)
    {}
        SLATE_ARGUMENT(FLinearColor, AccentColor)
        SLATE_ARGUMENT(bool, bExpanded)
        SLATE_ARGUMENT(float, PixelScale)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args);
    void Configure(const FLinearColor& InAccent, bool bInExpanded, float InPixelScale);

    virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D::ZeroVector; }
    virtual int32 OnPaint(const FPaintArgs&, const FGeometry& Geometry, const FSlateRect&,
        FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool) const override;

private:
    FLinearColor AccentColor = ColdSteelWorkbenchTheme::AccentGold;
    bool bExpanded = false;
    float PixelScale = 1.f;
};

/** UMG wrapper for SColdSteelEdgeTabChrome. */
UCLASS()
class FPSGAME_API UColdSteelEdgeTabChrome : public UWidget
{
    GENERATED_BODY()

public:
    void Configure(const FLinearColor& InAccent, bool bInExpanded, float InPixelScale);

protected:
    virtual TSharedRef<SWidget> RebuildWidget() override;
    virtual void ReleaseSlateResources(bool bReleaseChildren) override;

private:
    FLinearColor AccentColor = ColdSteelWorkbenchTheme::AccentGold;
    bool bExpanded = false;
    float PixelScale = 1.f;
    TSharedPtr<SColdSteelEdgeTabChrome> SlateChrome;
};
