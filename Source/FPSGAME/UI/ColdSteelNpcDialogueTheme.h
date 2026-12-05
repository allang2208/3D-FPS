#pragma once

#include "CoreMinimal.h"
#include "ColdSteelNpcDialogueTypes.h"
#include "Misc/Attribute.h"
#include "Styling/SlateBrush.h"
#include "Styling/SlateTypes.h"
#include "Widgets/SWidget.h"

class SBox;
class SButton;
class STextBlock;
class UUserWidget;

namespace ColdSteelNpcDialogueTheme
{
inline constexpr float ChoiceHeight = 40.f;
inline constexpr float RichChoiceHeight = 48.f;
inline constexpr float UniformActionWidth = 192.f;
inline constexpr float GridSideReturnWidth = 144.f;
inline constexpr float CardHorizontalPadding = 24.f;

enum class EDialogueAccent : uint8
{
    Gold = 0,
    Crimson = 1
};

struct FDialogueShellMetrics
{
    float CardWidth = 960.f;
    float MinHeight = 240.f;
    float MaxHeight = 540.f;
    float BottomPadding = 24.f;
    float InnerContentWidth = 912.f;
};

struct FDialogueShellSpec
{
    FString DisplayName;
    FString RoleTag;
    FString Breadcrumb;
    EDialogueAccent Accent = EDialogueAccent::Gold;
    bool bTallPage = false;
    bool bShowHeaderExit = true;
    TFunction<void()> OnHeaderExit;
    TSharedPtr<SWidget> Body;
    float InitialOpenAnim = 0.f;
    bool bAnimApplied = false;
};

struct FDialogueShellHandles
{
    TSharedPtr<SWidget> Root;
    TSharedPtr<SBox> CardAnimHost;
    TSharedPtr<SBox> ContentHost;
    TSharedPtr<STextBlock> CounterText;
};

struct FRichChoiceSpec
{
    ColdSteelNpcDialogue::ENpcActionTone Tone = ColdSteelNpcDialogue::ENpcActionTone::Standard;
    FString Label;
    FString DetailHint;
    FString CheckBadge;
    FString Shortcut;
    float SuccessRatePct = -1.f;
    bool bShowStarGlyph = false;
    bool bHighRisk = false;
    bool bIsLeave = false;
    bool bEnabled = true;
    TFunction<void()> OnClick;
};

struct FDialogueStyle
{
    FSlateBrush GlassBrush;
    FSlateBrush CrimsonGlassBrush;
    FSlateBrush FallbackBrush;
    FSlateBrush HeaderBrush;
    FSlateBrush KeycapNeutralBrush;
    FSlateBrush KeycapGoldBrush;
    FSlateBrush KeycapCrimsonBrush;
    FSlateBrush KeycapBlueBrush;
    FSlateBrush KeycapGreenBrush;

    FSlateBrush BadgeSuccessBrush;
    FSlateBrush BadgeBlueBrush;
    FSlateBrush BadgeGoldBrush;
    FSlateBrush BadgeWarningBrush;
    FSlateBrush BadgeCrimsonBrush;
    FSlateBrush BadgeNeutralBrush;

    FButtonStyle QuestAction;
    FButtonStyle HighRiskAction;
    FButtonStyle RateRedAction;
    FButtonStyle RateYellowAction;
    FButtonStyle RateBlueAction;
    FButtonStyle RateGreenAction;
    FButtonStyle StandardAction;
    FButtonStyle CompletedAction;
    FButtonStyle QuietAction;
    FButtonStyle HeaderExitButton;
    FButtonStyle PlainTextButton;

    bool bInitialized = false;
    void Initialize();
};

const FDialogueStyle& Get();

/** Strict px -> Slate point conversion matching Cold Steel design system (24/20/16/14/12/11px). */
FSlateFontInfo Font(float Px, bool bBold = false);
FSlateFontInfo SemiBoldFont(float Px);
FSlateFontInfo MonoFont(float Px, bool bBold = false);

TSharedRef<STextBlock> Label(const FString& Value, float Px, const FLinearColor& Color,
    bool bEmphasized = false, bool bWrap = false, float LineHeight = 1.55f);

TSharedRef<SWidget> Rule(const FLinearColor& Color);

/** Single-source-of-truth responsive card dimensions shared by NPC and Dungeon Event dialogues. */
FDialogueShellMetrics ComputeShellMetrics(const FVector2D& ViewportSize, bool bTallPage);
FDialogueShellMetrics ComputeShellMetricsFor(const UUserWidget* Widget, bool bTallPage);

/** Bottom-screen subtle dark vignette scrim (HitTestInvisible) to separate the floating card from bright 3D terrain. */
TSharedRef<SWidget> MakeBottomScrim();

/** Wraps content with Cold Steel glass blur, 1px top accent hairline, 4 corner ticks, and strict ClipToBounds. */
TSharedRef<SWidget> MakeCardChrome(TSharedRef<SWidget> InnerContent, EDialogueAccent Accent = EDialogueAccent::Gold);

/** Builds the unified Cold Steel floating dialogue card shell (DPI scaler + scrim + clipped responsive card + header). */
FDialogueShellHandles WrapDialogueShell(const UUserWidget* OwnerWidget, const FDialogueShellSpec& Spec);

/** Wraps a choice deck with optional 1px hairline and a bounded gold SScrollBox so choices never overflow the card. */
TSharedRef<SWidget> MakeBoundedChoiceDeck(
    TSharedRef<SWidget> ChoiceContent,
    const UUserWidget* OwnerWidget,
    bool bTallPage,
    bool bShowTopRule = true);

/** Estimates comfortable minimum pixel width for a compact single-line NPC choice button (used for auto column drop). */
float EstimateCompactChoiceMinWidth(const FString& Label, const FString& TrailingTag, bool bHasShortcut = true, bool bHasStar = false);

/** Responsive equal-column grid that automatically drops column count when available width narrows, never overflowing. */
TSharedRef<SWidget> MakeAdaptiveChoiceGrid(
    const TArray<TSharedRef<SButton>>& Buttons,
    float MinSlotWidth,
    int32 MaxColumns,
    TAttribute<float> AvailableWidthHint,
    float MinSlotHeight = ChoiceHeight,
    FVector2D SlotGap = FVector2D(8.f, 8.f),
    bool bStretchShortRow = true);

/** Unified compact single-line choice card for NPC conversations (strict ClipToBounds + bounded trailing tag). */
TSharedRef<SButton> MakeChoiceButton(
    ColdSteelNpcDialogue::ENpcActionTone Tone,
    TSharedRef<STextBlock> Caption,
    const FString& Shortcut,
    TFunction<void()> OnClick,
    bool bShortcutLeft = true,
    bool bShowStarGlyph = false,
    const FString& TrailingTag = FString(),
    bool bTrailingTagGold = false);

/** Full-width vertical RPG choice card for Dungeon Random Events (2-line wrap + semantic check/risk pill + ClipToBounds). */
TSharedRef<SButton> MakeRichChoiceButton(const FRichChoiceSpec& Spec);

/** Compact top-right exit button (26px height, main page only). */
TSharedRef<SButton> MakeHeaderButton(
    const FString& Caption,
    const FString& Shortcut,
    TFunction<void()> OnClick);
}
