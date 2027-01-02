#include "ColdSteelNpcDialogueSpeech.h"
#include "ColdSteelNpcDialogueTheme.h"
#include "ColdSteelScrollBar.h"
#include "ColdSteelUIStyle.h"
#include "Framework/Application/SlateApplication.h"
#include "Internationalization/BreakIterator.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SNullWidget.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/SRichTextBlock.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
constexpr double SecondsPerCharacter = 0.028;

bool EndsSentence(TCHAR Ch)
{
    return FCString::Strchr(TEXT("。！？!?；;"), Ch) != nullptr;
}

bool EndsQuotation(TCHAR Ch)
{
    return FCString::Strchr(TEXT("”’」』）)】"), Ch) != nullptr;
}
}

void SColdSteelNpcSpeech::Construct(const FArguments& Args)
{
    Passages = Args._Passages;
    bAutoAdvance = Args._bAutoAdvance;
    bCompactEvent = Args._bCompactEvent;
    OnFinished = Args._OnFinished;
    OnStateChanged = Args._OnStateChanged;

    for (int32 Section = 0; Section < Passages.Num(); ++Section)
    {
        const FColdSteelSpokenPassage& Passage = Passages[Section];
        const FString Trimmed = Passage.Text.TrimStartAndEnd();
        if (Trimmed.IsEmpty()) continue;

        if (Passage.bKeepWhole)
        {
            Lines.Add({ Trimmed, Section });
            continue;
        }

        int32 Begin = 0;
        for (int32 Index = 0; Index < Trimmed.Len(); ++Index)
        {
            const TCHAR Ch = Trimmed[Index];
            const bool bPeriod = Ch == TEXT('.') && !(Index + 1 < Trimmed.Len() && FChar::IsDigit(Trimmed[Index + 1]));
            if (!EndsSentence(Ch) && !bPeriod && Ch != TEXT('\n') && Index + 1 < Trimmed.Len()) continue;
            while (Index + 1 < Trimmed.Len() && (EndsQuotation(Trimmed[Index + 1]) || EndsSentence(Trimmed[Index + 1])))
                ++Index;
            FString Sentence = Trimmed.Mid(Begin, Index + 1 - Begin).TrimStartAndEnd();
            if (!Sentence.IsEmpty()) Lines.Add({ MoveTemp(Sentence), Section });
            Begin = Index + 1;
        }
    }

    using namespace ColdSteelUI;
    using namespace ColdSteelNpcDialogueTheme;
    const FDialogueStyle& Style = ColdSteelNpcDialogueTheme::Get();

    const float SpeechLineHeight = bCompactEvent ? 1.10f : 1.38f;

    auto TextColumn = SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight().Padding(0.f, 0.f, 0.f, 3.f)
        [
            SAssignNew(Heading, STextBlock)
            .Font(SemiBoldFont(14.f))
            .ColorAndOpacity(HUDGoldLight)
            .Visibility(EVisibility::Collapsed)
        ]
        + SVerticalBox::Slot().AutoHeight()
        [
            SNew(SOverlay)
            + SOverlay::Slot()
            [
                SAssignNew(FullSentence, SRichTextBlock)
                .Visibility(EVisibility::HitTestInvisible)
                .RenderOpacity(0.f)
                .TextStyle(&Style.SpeechDefaultTextStyle)
                .DecoratorStyleSet(Style.RichTextStyle.Get())
                .AutoWrapText(true)
                .LineHeightPercentage(SpeechLineHeight)
            ]
            + SOverlay::Slot()
            [
                SAssignNew(SpokenText, SRichTextBlock)
                .TextStyle(&Style.SpeechDefaultTextStyle)
                .DecoratorStyleSet(Style.RichTextStyle.Get())
                .AutoWrapText(true)
                .LineHeightPercentage(SpeechLineHeight)
            ]
        ]
        + SVerticalBox::Slot().AutoHeight().Padding(0.f, 6.f, 0.f, 0.f)
        [
            SAssignNew(Illustration, SBox).Visibility(EVisibility::Collapsed)
        ];

    // Unboxed appearance cue: a single refined 2px vertical hairline on the left (zero nested box!).
    auto FramedRow = SNew(SHorizontalBox)
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Fill).Padding(0.f, 3.f, 0.f, 3.f)
        [
            SAssignNew(AppearanceBar, SBox)
            .WidthOverride(2.f)
            .Visibility(EVisibility::Collapsed)
            [
                SAssignNew(AppearanceBarRule, SBorder)
                .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
                .BorderBackgroundColor(FLinearColor(HUDGold.R, HUDGold.G, HUDGold.B, 0.58f))
                .Padding(0)
                .Visibility(EVisibility::HitTestInvisible)
            ]
        ]
        + SHorizontalBox::Slot().FillWidth(1.f)
        [
            SAssignNew(TextIndentBox, SBox)
            .Padding(FMargin(0.f))
            [TextColumn]
        ];

    ChildSlot
    [
        ColdSteelUI::ApplyGoldScroll(
            SAssignNew(ScrollContainer, SScrollBox)
            .Style(&ColdSteelUI::GoldScrollBoxStyle())
            .AllowOverscroll(EAllowOverscroll::No)
            .ConsumeMouseWheel(EConsumeMouseWheel::WhenScrollingPossible)
            + SScrollBox::Slot().Padding(FMargin(0.f, 0.f, 6.f, 0.f))[FramedRow],
            FVector2D(5.5f, 5.5f), FMargin(4.f, 0.f, 0.f, 0.f), false)
    ];

    if (Lines.IsEmpty())
    {
        bNotifiedFinished = true;
        return;
    }

    StartLine(0, FSlateApplication::Get().GetCurrentTime(), false);
    EnsurePlaybackTimer();
}

EColdSteelSpeechKind SColdSteelNpcSpeech::CurrentKind() const
{
    if (!Lines.IsValidIndex(Line)) return EColdSteelSpeechKind::Dialogue;
    const int32 Section = Lines[Line].Passage;
    return Passages.IsValidIndex(Section) ? Passages[Section].Kind : EColdSteelSpeechKind::Dialogue;
}

void SColdSteelNpcSpeech::StartLine(int32 Index, double Now, bool bInstantReveal)
{
    const int32 OldPassage = Lines.IsValidIndex(Line) ? Lines[Line].Passage : INDEX_NONE;
    Line = Index;
    const FLine& Current = Lines[Line];
    const FColdSteelSpokenPassage& Passage = Passages[Current.Passage];

    if (OldPassage != Current.Passage)
    {
        const ColdSteelNpcDialogueTheme::FDialogueStyle& Style = ColdSteelNpcDialogueTheme::Get();
        const bool bAppearance = Passage.Kind == EColdSteelSpeechKind::Appearance;
        if (AppearanceBar)
        {
            AppearanceBar->SetVisibility(bAppearance ? EVisibility::HitTestInvisible : EVisibility::Collapsed);
        }
        if (AppearanceBarRule)
        {
            const FLinearColor BarCol = Passage.AccentBarColorOverride.IsSet()
                ? Passage.AccentBarColorOverride.GetValue()
                : FLinearColor(ColdSteelUI::HUDGold.R, ColdSteelUI::HUDGold.G, ColdSteelUI::HUDGold.B, 0.58f);
            AppearanceBarRule->SetBorderBackgroundColor(BarCol);
        }
        if (TextIndentBox)
        {
            TextIndentBox->SetPadding(bAppearance ? FMargin(12.f, 0.f, 0.f, 0.f) : FMargin(0.f));
        }
        const FTextBlockStyle& BodyStyle = bCompactEvent
            ? (bAppearance ? Style.EventAppearanceTextStyle : Style.EventSpeechTextStyle)
            : (bAppearance ? Style.SpeechAppearanceTextStyle : Style.SpeechDefaultTextStyle);
        if (FullSentence) FullSentence->SetTextStyle(BodyStyle);
        if (SpokenText) SpokenText->SetTextStyle(BodyStyle);
        Heading->SetText(FText::FromString(Passage.Heading));
        Heading->SetVisibility(Passage.Heading.IsEmpty() ? EVisibility::Collapsed : EVisibility::HitTestInvisible);
        Illustration->SetContent(Passage.Illustration ? Passage.Illustration.ToSharedRef() : SNullWidget::NullWidget);
        Illustration->SetVisibility(Passage.Illustration ? EVisibility::HitTestInvisible : EVisibility::Collapsed);
    }

    CharacterEnds.Reset();
    const auto Characters = FBreakIterator::GetCharacterBoundaryIterator();
    Characters->SetStringRef(Current.Text);
    Characters->ResetToBeginning();
    const int32 TextLen = Current.Text.Len();
    int32 PrevPos = 0;
    int32 SkipUntil = 0;
    for (int32 End = Characters->MoveToNext(); End != INDEX_NONE; End = Characters->MoveToNext())
    {
        if (PrevPos >= SkipUntil)
        {
            if (PrevPos + 7 <= TextLen && FCString::Strncmp(*Current.Text + PrevPos, TEXT("[[RED]]"), 7) == 0)
            {
                SkipUntil = PrevPos + 7;
            }
            else if (PrevPos + 8 <= TextLen && FCString::Strncmp(*Current.Text + PrevPos, TEXT("[[/RED]]"), 8) == 0)
            {
                SkipUntil = PrevPos + 8;
            }
        }
        if (End > SkipUntil)
        {
            CharacterEnds.Add(End);
        }
        PrevPos = End;
    }
    Characters->ClearString();

    StartedAt = Now;
    NextLineAt = 0.;
    VisibleCharacters = 0;
    const TCHAR* SpeechPrefix = bCompactEvent ? TEXT("Speech") : TEXT("NpcSpeech");
    const FString FullFormatted = ColdSteelNpcDialogueTheme::FormatDialogueSpeechMarkup(
        Current.Text, Current.Text.Len(), SpeechPrefix, Passage.bHighlightDungeonChecks);
    FullSentence->SetText(FText::FromString(FullFormatted));
    if (ScrollContainer) ScrollContainer->ScrollToStart();
    Reveal(bInstantReveal ? CharacterEnds.Num() : 1, Now);
    OnStateChanged.ExecuteIfBound();
}

void SColdSteelNpcSpeech::Reveal(int32 Count, double Now)
{
    VisibleCharacters = FMath::Min(Count, CharacterEnds.Num());
    const FLine& Current = Lines[Line];
    const bool bHighlight = Passages.IsValidIndex(Current.Passage) && Passages[Current.Passage].bHighlightDungeonChecks;
    const FString& Text = Current.Text;
    const TCHAR* SpeechPrefix = bCompactEvent ? TEXT("Speech") : TEXT("NpcSpeech");
    if (IsRevealing())
    {
        const int32 VisibleCodeUnits = (VisibleCharacters > 0) ? CharacterEnds[VisibleCharacters - 1] : 0;
        const FString Formatted = ColdSteelNpcDialogueTheme::FormatDialogueSpeechMarkup(
            Text, VisibleCodeUnits, SpeechPrefix, bHighlight);
        SpokenText->SetText(FText::FromString(Formatted));
        return;
    }

    const FString FullFormatted = ColdSteelNpcDialogueTheme::FormatDialogueSpeechMarkup(
        Text, Text.Len(), SpeechPrefix, bHighlight);
    SpokenText->SetText(FText::FromString(FullFormatted));
    if (Lines.IsValidIndex(Line + 1))
    {
        NextLineAt = Now + FMath::Clamp(1.1 + CharacterEnds.Num() * 0.085, 1.8, 8.5);
    }
    else if (!bNotifiedFinished)
    {
        bNotifiedFinished = true;
        OnFinished.ExecuteIfBound();
    }
    OnStateChanged.ExecuteIfBound();
}

bool SColdSteelNpcSpeech::RevealOrAdvance()
{
    if (!Lines.IsValidIndex(Line)) return false;
    const double Now = FSlateApplication::Get().GetCurrentTime();
    if (IsRevealing())
    {
        Reveal(CharacterEnds.Num(), Now);
        EnsurePlaybackTimer();
        return true;
    }
    if (Lines.IsValidIndex(Line + 1))
    {
        StartLine(Line + 1, Now, false);
        EnsurePlaybackTimer();
        return true;
    }
    return false;
}

bool SColdSteelNpcSpeech::GoPrevious()
{
    if (!CanGoBack()) return false;
    const double Now = FSlateApplication::Get().GetCurrentTime();
    StartLine(Line - 1, Now, true);
    EnsurePlaybackTimer();
    return true;
}

bool SColdSteelNpcSpeech::ScrollPage(bool bForward)
{
    if (!ScrollContainer) return false;
    const float End = ScrollContainer->GetScrollOffsetOfEnd();
    if (End <= 0.5f) return false;
    // Retain a line of context when moving through a long description.
    const float Step = FMath::Max(1.f, float(ScrollContainer->GetTickSpaceGeometry().GetLocalSize().Y) - 22.f);
    ScrollContainer->SetScrollOffset(FMath::Clamp(ScrollContainer->GetScrollOffset() + (bForward ? Step : -Step), 0.f, End));
    return true;
}

void SColdSteelNpcSpeech::SetAutoAdvance(bool bEnable)
{
    if (bAutoAdvance == bEnable) return;
    bAutoAdvance = bEnable;
    if (bAutoAdvance && !IsRevealing() && Lines.IsValidIndex(Line + 1))
    {
        const double Now = FSlateApplication::Get().GetCurrentTime();
        NextLineAt = Now + FMath::Clamp(0.8 + CharacterEnds.Num() * 0.045, 1.2, 4.5);
        EnsurePlaybackTimer();
    }
    OnStateChanged.ExecuteIfBound();
}

void SColdSteelNpcSpeech::EnsurePlaybackTimer()
{
    if (Playback.IsValid()) return;
    const bool bNeedTick = IsRevealing() || (bAutoAdvance && Lines.IsValidIndex(Line + 1));
    if (bNeedTick)
    {
        Playback = RegisterActiveTimer(0.025f, FWidgetActiveTimerDelegate::CreateSP(this, &SColdSteelNpcSpeech::TickPlayback));
    }
}

EActiveTimerReturnType SColdSteelNpcSpeech::TickPlayback(double Now, float)
{
    if (IsRevealing())
    {
        const int32 Count = 1 + FMath::FloorToInt((Now - StartedAt) / SecondsPerCharacter);
        if (Count > VisibleCharacters) Reveal(Count, Now);
    }
    else if (bAutoAdvance && Lines.IsValidIndex(Line + 1) && Now >= NextLineAt)
    {
        StartLine(Line + 1, Now, false);
    }

    const bool bKeepRunning = IsRevealing() || (bAutoAdvance && Lines.IsValidIndex(Line + 1));
    if (bKeepRunning) return EActiveTimerReturnType::Continue;
    Playback.Reset();
    return EActiveTimerReturnType::Stop;
}

void SColdSteelNpcSpeech::Stop()
{
    if (const auto Handle = Playback.Pin()) UnRegisterActiveTimer(Handle.ToSharedRef());
    Playback.Reset();
    OnFinished.Unbind();
    OnStateChanged.Unbind();
}
