#pragma once

#include "CoreMinimal.h"
#include "ColdSteelNpcDialogueTypes.h"
#include "../Dungeons/DungeonAttributeCheck.h"
#include "Misc/Attribute.h"
#include "Styling/SlateBrush.h"
#include "Styling/SlateStyle.h"
#include "Styling/SlateTypes.h"
#include "Widgets/SWidget.h"

class SBox;
class SButton;
class STextBlock;
class UUserWidget;

namespace ColdSteelNpcDialogueTheme
{
inline constexpr float ChoiceHeight = 40.f;
inline constexpr float EventChoiceHeight = 38.f;
inline constexpr float RichChoiceHeight = 44.f;
inline constexpr float EventChoiceGap = 4.f;
inline constexpr float EventHorizontalPadding = 16.f;
inline constexpr float UniformActionWidth = 192.f;
inline constexpr float GridSideReturnWidth = 144.f;
inline constexpr float CardHorizontalPadding = 24.f;

enum class EDialogueAccent : uint8
{
    Gold = 0,
    Crimson = 1
};

enum class EDialogueLayout : uint8
{
    Npc,
    TallNpc,
    CompactEvent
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
    EDialogueLayout Layout = EDialogueLayout::Npc;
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
    EDungeonCheckAttribute CheckAttribute = EDungeonCheckAttribute::None;
    float SuccessRatePct = -1.f;
    float CheckBonusPct = 0.f;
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
    FSlateBrush BadgeDarkPillNeutralBorder;
    FSlateBrush CheckBannerSuccessBrush;
    FSlateBrush CheckBannerFailBrush;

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

    FTextBlockStyle SpeechDefaultTextStyle;
    FTextBlockStyle SpeechAppearanceTextStyle;
    FTextBlockStyle EventSpeechTextStyle;
    FTextBlockStyle EventAppearanceTextStyle;
    FTextBlockStyle TitleDefaultTextStyle;
    FTextBlockStyle DetailDefaultTextStyle;
    FTextBlockStyle MetaDefaultTextStyle;
    FTextBlockStyle PillDefaultTextStyle;
    FTextBlockStyle BannerDefaultTextStyle;
    TUniquePtr<FSlateStyleSet> RichTextStyle;

    bool bInitialized = false;
    void Initialize();
};

const FDialogueStyle& Get();

/** Authoritative 6-attribute semantic color for random event checks (力量红/敏捷绿/智力蓝/体质黄/精神青/幸运紫). */
FLinearColor AttributeCheckColor(EDungeonCheckAttribute Attr);

/** Continuous percentage color matching the Event Timeline ramp (0% #E5413E -> 33% #F1C13F -> 66% #418BE7 -> 100% #3DC45B). */
FLinearColor SuccessRateTierColor(float RatePct);

/** Luminous breathing-pulse readout widget for success-rate percentages (0px layout shift, exact NotoSansSC baseline). */
TSharedRef<SWidget> MakePulsingRateText(float RatePct, float FontPx, bool bBold = true, float PhaseOffsetSec = 0.f);

/** Escapes XML/rich-text control characters before passing plain text to SRichTextBlock. */
FString EscapeRichText(const FString& PlainText);

/**
 * Formats plain dialogue/hint text into SRichTextBlock markup using StylePrefix ("Detail"|"Speech"|"Meta").
 * Always colors explicit "<属性>判定"/"<属性>检定" phrases in the 6-attribute semantic colors;
 * when ContextAttr != None (or bColorAllAttributeNames == true), also colors matching attribute words.
 */
FString FormatAttributeRichMarkup(
    const FString& PlainText,
    const TCHAR* StylePrefix,
    EDungeonCheckAttribute ContextAttr = EDungeonCheckAttribute::None,
    bool bColorAllAttributeNames = false);

/**
 * Formats NPC/event spoken text into SRichTextBlock markup up to VisibleCodeUnits characters:
 *  - Friendly NPC names highlighted in Emerald Green (<StylePrefix.NpcAlly>)
 *  - Enemy monster names highlighted in Crimson Red (<StylePrefix.EnemyName>)
 *  - Optional dungeon attribute checks (<属性>判定/检定, 【判定成功】/【判定失败】) when bHighlightDungeonChecks == true
 * Scans the full string before slicing to VisibleCodeUnits so typewriter reveal colors names from character #1.
 */
FString FormatDialogueSpeechMarkup(
    const FString& FullPlainText,
    int32 VisibleCodeUnits,
    const TCHAR* StylePrefix,
    bool bHighlightDungeonChecks = false);

/** Formats result summary badge text ("检定成功 · 获得 ..." / "检定失败 · 受到 ...") with semantic colors. */
FString FormatMetaOutcomeMarkup(const FString& PlainText, bool bIsDanger);

/** Builds the standardized top Check Result Banner for attribute-check resolution dialogues. */
TSharedRef<SWidget> MakeCheckResultBanner(const FDungeonParsedCheckHeader& Header);

/** Strict px -> Slate point conversion matching Cold Steel design system (24/20/16/14/12/11px). */
FSlateFontInfo Font(float Px, bool bBold = false);
FSlateFontInfo SemiBoldFont(float Px);
FSlateFontInfo MonoFont(float Px, bool bBold = false);

TSharedRef<STextBlock> Label(const FString& Value, float Px, const FLinearColor& Color,
    bool bEmphasized = false, bool bWrap = false, float LineHeight = 1.55f);

TSharedRef<SWidget> Rule(const FLinearColor& Color);

/** Single-source-of-truth responsive card dimensions shared by NPC and Dungeon Event dialogues. */
FDialogueShellMetrics ComputeShellMetrics(const FVector2D& ViewportSize, EDialogueLayout Layout);
FDialogueShellMetrics ComputeShellMetricsFor(const UUserWidget* Widget, EDialogueLayout Layout);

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
    EDialogueLayout Layout,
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
