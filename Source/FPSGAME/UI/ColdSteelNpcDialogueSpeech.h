#pragma once

#include "CoreMinimal.h"
#include "Widgets/DeclarativeSyntaxSupport.h"
#include "Widgets/SCompoundWidget.h"

class SBorder;
class SBox;
class SRichTextBlock;
class SScrollBox;
class STextBlock;

enum class EColdSteelSpeechKind : uint8
{
    Dialogue = 0,
    Appearance,
    System
};

struct FColdSteelSpokenPassage
{
    FString Text;
    FString Heading;
    TSharedPtr<SWidget> Illustration;
    EColdSteelSpeechKind Kind = EColdSteelSpeechKind::Dialogue;
    /** Keep the entire passage as one beat instead of splitting on sentence punctuation. */
    bool bKeepWhole = false;
    /** Highlight random-event attribute check terms (<Attr>判定/<Attr>检定) with the 6-attribute semantic palette. */
    bool bHighlightDungeonChecks = false;
    /** Optional tint for the 2px left appearance hairline (e.g. success emerald / failure crimson on event outcomes). */
    TOptional<FLinearColor> AccentBarColorOverride;
    /** Reserved for Phase 3 NPC voice assets (/Game/Audio/NpcVoice/...). */
    FString VoiceAsset;
};

/**
 * Plays authored passages in sequence with clean Cold Steel typography, scrollable overflow,
 * unboxed appearance accent bar, manual advance, and previous-beat backtrack.
 */
class SColdSteelNpcSpeech : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SColdSteelNpcSpeech)
        : _bAutoAdvance(false)
        , _bCompactEvent(false)
    {}
        SLATE_ARGUMENT(TArray<FColdSteelSpokenPassage>, Passages)
        SLATE_ARGUMENT(bool, bAutoAdvance)
        SLATE_ARGUMENT(bool, bCompactEvent)
        SLATE_EVENT(FSimpleDelegate, OnFinished)
        SLATE_EVENT(FSimpleDelegate, OnStateChanged)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args);
    bool IsRevealing() const { return VisibleCharacters < CharacterEnds.Num(); }
    bool HasMore() const { return IsRevealing() || Lines.IsValidIndex(Line + 1); }
    bool HasNextLine() const { return Lines.IsValidIndex(Line + 1); }
    bool CanGoBack() const { return Line > 0; }
    bool IsAutoAdvanceEnabled() const { return bAutoAdvance; }
    int32 LineCount() const { return Lines.Num(); }
    int32 CurrentLineIndex() const { return Line; }
    EColdSteelSpeechKind CurrentKind() const;

    bool RevealOrAdvance();
    bool GoPrevious();
    bool ScrollPage(bool bForward);
    void SetAutoAdvance(bool bEnable);
    void Stop();

private:
    struct FLine
    {
        FString Text;
        int32 Passage = 0;
    };

    TArray<FColdSteelSpokenPassage> Passages;
    TArray<FLine> Lines;
    TArray<int32> CharacterEnds;
    int32 Line = INDEX_NONE;
    int32 VisibleCharacters = 0;
    double StartedAt = 0.;
    double NextLineAt = 0.;
    bool bAutoAdvance = false;
    bool bCompactEvent = false;
    bool bNotifiedFinished = false;

    TSharedPtr<SScrollBox> ScrollContainer;
    TSharedPtr<SBox> AppearanceBar;
    TSharedPtr<SBorder> AppearanceBarRule;
    TSharedPtr<SBox> TextIndentBox;
    TSharedPtr<STextBlock> Heading;
    TSharedPtr<SRichTextBlock> FullSentence;
    TSharedPtr<SRichTextBlock> SpokenText;
    TSharedPtr<SBox> Illustration;
    TWeakPtr<FActiveTimerHandle> Playback;
    FSimpleDelegate OnFinished;
    FSimpleDelegate OnStateChanged;

    void StartLine(int32 Index, double Now, bool bInstantReveal = false);
    void Reveal(int32 Count, double Now);
    void EnsurePlaybackTimer();
    EActiveTimerReturnType TickPlayback(double Now, float Delta);
};
