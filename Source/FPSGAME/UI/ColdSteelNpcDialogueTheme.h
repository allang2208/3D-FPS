#pragma once

#include "CoreMinimal.h"
#include "ColdSteelNpcDialogueTypes.h"
#include "Styling/SlateBrush.h"
#include "Styling/SlateTypes.h"
#include "Widgets/SWidget.h"

class SButton;
class STextBlock;

namespace ColdSteelNpcDialogueTheme
{
inline constexpr float ChoiceHeight = 38.f;
inline constexpr float UniformActionWidth = 178.f;
inline constexpr float GridSideReturnWidth = 136.f;

struct FDialogueStyle
{
    FSlateBrush GlassBrush;
    FSlateBrush FallbackBrush;
    FSlateBrush HeaderBrush;
    FSlateBrush KeycapNeutralBrush;
    FSlateBrush KeycapGoldBrush;

    FButtonStyle QuestAction;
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

/** Bottom-screen subtle dark vignette scrim (HitTestInvisible) to separate the floating card from bright 3D terrain. */
TSharedRef<SWidget> MakeBottomScrim();

/** Wraps content with Cold Steel glass blur, 1px top gold hairline, and 4 subtle gold corner ticks. */
TSharedRef<SWidget> MakeCardChrome(TSharedRef<SWidget> InnerContent);

/** Unified equal-height choice card (left keycap for numbered actions, optional right-aligned status tag, or right Esc keycap). */
TSharedRef<SButton> MakeChoiceButton(
    ColdSteelNpcDialogue::ENpcActionTone Tone,
    TSharedRef<STextBlock> Caption,
    const FString& Shortcut,
    TFunction<void()> OnClick,
    bool bShortcutLeft = true,
    bool bShowStarGlyph = false,
    const FString& TrailingTag = FString(),
    bool bTrailingTagGold = false);

/** Compact top-right exit button (26px height, main page only). */
TSharedRef<SButton> MakeHeaderButton(
    const FString& Caption,
    const FString& Shortcut,
    TFunction<void()> OnClick);
}
