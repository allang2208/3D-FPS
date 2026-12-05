#include "ColdSteelDungeonEventDialogue.h"

#include "ColdSteelNpcDialogueSpeech.h"
#include "ColdSteelNpcDialogueTheme.h"
#include "ColdSteelUIAudio.h"
#include "ColdSteelUIStyle.h"
#include "InputCoreTypes.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
using namespace ColdSteelUI;
using namespace ColdSteelNpcDialogue;
using namespace ColdSteelNpcDialogueTheme;

int32 NumberKeyIndex(const FKey& Key)
{
	if (Key == EKeys::One || Key == EKeys::NumPadOne) return 1;
	if (Key == EKeys::Two || Key == EKeys::NumPadTwo) return 2;
	if (Key == EKeys::Three || Key == EKeys::NumPadThree) return 3;
	if (Key == EKeys::Four || Key == EKeys::NumPadFour) return 4;
	if (Key == EKeys::Five || Key == EKeys::NumPadFive) return 5;
	if (Key == EKeys::Six || Key == EKeys::NumPadSix) return 6;
	if (Key == EKeys::Seven || Key == EKeys::NumPadSeven) return 7;
	if (Key == EKeys::Eight || Key == EKeys::NumPadEight) return 8;
	return 0;
}
}

void UColdSteelDungeonEventDialogue::Configure(
	ADungeonRandomEventNode* InNode,
	TFunction<void(int32)> InOnChoose,
	TFunction<void()> InOnClose)
{
	EventNode = InNode;
	OnChooseCallback = MoveTemp(InOnChoose);
	OnCloseCallback = MoveTemp(InOnClose);
	bShowingResult = false;
	bPendingResponse = false;
	bIntroFinished = false;
	LastOutcome = EDungeonEventOutcomeType::None;
	ResultText.Reset();
	ResultBadgeText.Reset();
	SetIsFocusable(true);
}

void UColdSteelDungeonEventDialogue::ShowResolution(
	EDungeonEventOutcomeType OutcomeType,
	const FString& ResultNarrative,
	const FString& SummaryBadge)
{
	bPendingResponse = false;
	bShowingResult = true;
	bIntroFinished = true;
	LastOutcome = OutcomeType;
	ResultText = ResultNarrative;
	ResultBadgeText = SummaryBadge;
	Refresh();
	FocusCard();
}

void UColdSteelDungeonEventDialogue::FocusCard()
{
	if (APlayerController* PC = GetOwningPlayer())
	{
		SetUserFocus(PC);
	}
}

void UColdSteelDungeonEventDialogue::NativeDestruct()
{
	if (Speech)
	{
		Speech->Stop();
	}
	Super::NativeDestruct();
}

void UColdSteelDungeonEventDialogue::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	if (!CardAnimHost || OpenAnim >= 1.f)
	{
		return;
	}

	OpenAnim = FMath::Min(1.f, OpenAnim + InDeltaTime / 0.18f);
	const float Ease = ColdSteelUI::EaseSmooth(OpenAnim);
	CardAnimHost->SetRenderOpacity(Ease);
	CardAnimHost->SetRenderTransform(FSlateRenderTransform(FVector2D(0.f, (1.f - Ease) * 18.f)));
	bAnimApplied = true;
}

void UColdSteelDungeonEventDialogue::ReleaseSlateResources(bool bReleaseChildren)
{
	if (Speech)
	{
		Speech->Stop();
	}
	Speech.Reset();
	CardAnimHost.Reset();
	ContentHost.Reset();
	CounterText.Reset();
	MetaRowHost.Reset();
	MetaNoteHost.Reset();
	MetaNoteText.Reset();
	PrevLineButton.Reset();
	ContinueHintText.Reset();
	ActionsDeckHost.Reset();
	DefaultChoiceButton.Reset();
	FrameHost.Reset();
	Super::ReleaseSlateResources(bReleaseChildren);
}

TSharedRef<SWidget> UColdSteelDungeonEventDialogue::RebuildWidget()
{
	auto Root = SAssignNew(FrameHost, SBox);
	Refresh();
	return Root;
}

void UColdSteelDungeonEventDialogue::Refresh()
{
	if (!FrameHost)
	{
		return;
	}
	if (Speech)
	{
		Speech->Stop();
	}
	Speech.Reset();
	CardAnimHost.Reset();
	ContentHost.Reset();
	CounterText.Reset();
	MetaRowHost.Reset();
	MetaNoteHost.Reset();
	MetaNoteText.Reset();
	PrevLineButton.Reset();
	ContinueHintText.Reset();
	ActionsDeckHost.Reset();
	DefaultChoiceButton.Reset();
	ActiveChoices.Reset();

	FrameHost->SetContent(BuildFrame());
	SyncSpeechIndicators();
}

void UColdSteelDungeonEventDialogue::SyncSpeechIndicators()
{
	if (CounterText)
	{
		const int32 Total = Speech ? Speech->LineCount() : 0;
		const int32 Index = Speech ? Speech->CurrentLineIndex() : 0;
		const bool bMulti = Total > 1;
		CounterText->SetVisibility(bMulti ? EVisibility::HitTestInvisible : EVisibility::Collapsed);
		if (bMulti)
		{
			CounterText->SetText(FText::FromString(FString::Printf(TEXT("%d / %d"), Index + 1, Total)));
		}
	}

	const bool bShowNote = bShowingResult && !ResultBadgeText.IsEmpty();
	if (MetaNoteText && MetaNoteHost)
	{
		MetaNoteHost->SetVisibility(bShowNote ? EVisibility::HitTestInvisible : EVisibility::Collapsed);
		if (bShowNote)
		{
			MetaNoteText->SetText(FText::FromString(ResultBadgeText));
			const bool bIsDanger = (LastOutcome == EDungeonEventOutcomeType::TrapTrueDamage
				|| LastOutcome == EDungeonEventOutcomeType::TrapAmbush
				|| LastOutcome == EDungeonEventOutcomeType::TrapDebuff);
			const FLinearColor BadgeColor = bIsDanger
				? FLinearColor::FromSRGBColor(FColor(235, 102, 98, 255))
				: HUDGoldLight;
			MetaNoteText->SetColorAndOpacity(BadgeColor);
		}
	}

	const bool bShowPrev = Speech && Speech->CanGoBack();
	if (PrevLineButton)
	{
		PrevLineButton->SetVisibility(bShowPrev ? EVisibility::Visible : EVisibility::Collapsed);
	}

	const bool bShowContinue = Speech && !Speech->IsRevealing() && Speech->HasNextLine();
	if (ContinueHintText)
	{
		ContinueHintText->SetVisibility(bShowContinue ? EVisibility::HitTestInvisible : EVisibility::Collapsed);
	}

	if (MetaRowHost)
	{
		const bool bAnyVisible = bShowNote || bShowPrev || bShowContinue;
		MetaRowHost->SetVisibility(bAnyVisible ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed);
	}

	if (ActionsDeckHost)
	{
		const bool bReady = bShowingResult || bIntroFinished || (Speech && !Speech->HasNextLine());
		ActionsDeckHost->SetVisibility(bReady ? EVisibility::Visible : EVisibility::Collapsed);
	}
}

void UColdSteelDungeonEventDialogue::TriggerChoice(int32 ChoiceIndex)
{
	if (bPendingResponse)
	{
		return;
	}
	if (bShowingResult)
	{
		CloseDialogue();
		return;
	}
	if (!ActiveChoices.IsValidIndex(ChoiceIndex))
	{
		return;
	}
	if (!ActiveChoices[ChoiceIndex].bEnabled)
	{
		ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Slot);
		return;
	}
	if (ActiveChoices[ChoiceIndex].bIsLeave)
	{
		ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Button);
		CloseDialogue();
		return;
	}

	ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Button);
	bPendingResponse = true;
	if (OnChooseCallback)
	{
		OnChooseCallback(ChoiceIndex);
	}
}

void UColdSteelDungeonEventDialogue::CloseDialogue()
{
	if (OnCloseCallback)
	{
		OnCloseCallback();
	}
}

TSharedRef<SWidget> UColdSteelDungeonEventDialogue::BuildBody()
{
	const FDialogueStyle& Style = ColdSteelNpcDialogueTheme::Get();
	TArray<FColdSteelSpokenPassage> Passages;

	if (bShowingResult)
	{
		FColdSteelSpokenPassage Res;
		Res.Text = ResultText;
		Res.Kind = (LastOutcome == EDungeonEventOutcomeType::TrapTrueDamage
			|| LastOutcome == EDungeonEventOutcomeType::TrapDebuff)
			? EColdSteelSpeechKind::System
			: EColdSteelSpeechKind::Dialogue;
		Res.bKeepWhole = true;
		Passages.Add(MoveTemp(Res));
	}
	else if (EventNode.IsValid())
	{
		Passages = EventNode->BuildIntroPassages();
		ActiveChoices = EventNode->BuildChoices(GetOwningPlayer());
	}

	SAssignNew(Speech, SColdSteelNpcSpeech)
		.Passages(MoveTemp(Passages))
		.bAutoAdvance(false)
		.OnFinished(FSimpleDelegate::CreateWeakLambda(this, [this]
		{
			bIntroFinished = true;
			SyncSpeechIndicators();
		}))
		.OnStateChanged(FSimpleDelegate::CreateWeakLambda(this, [this]
		{
			if (Speech && !Speech->HasNextLine())
			{
				bIntroFinished = true;
			}
			SyncSpeechIndicators();
		}));

	SAssignNew(PrevLineButton, SButton)
		.ButtonStyle(&Style.PlainTextButton)
		.ContentPadding(FMargin(6.f, 2.f))
		.Visibility(EVisibility::Collapsed)
		.OnClicked_Lambda([this]
		{
			if (Speech && Speech->GoPrevious())
			{
				ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Slot);
			}
			return FReply::Handled();
		})
		[
			Label(TEXT("‹ 上一句"), 12.f, TextSecondary)
		];

	SAssignNew(MetaNoteText, STextBlock)
		.Font(SemiBoldFont(12.5f))
		.ColorAndOpacity(HUDGoldLight)
		.AutoWrapText(true)
		.LineHeightPercentage(1.32f);

	SAssignNew(MetaNoteHost, SBox)
		.Visibility(EVisibility::Collapsed)
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 8.f, 0.f)
			[SNew(SBox).WidthOverride(2.f).HeightOverride(12.f)[Rule(HUDGold)]]
			+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
			[MetaNoteText.ToSharedRef()]
		];

	SAssignNew(ContinueHintText, STextBlock)
		.Text(FText::FromString(TEXT("点击或按空格继续 ›")))
		.Font(Font(12.f, false))
		.ColorAndOpacity(FLinearColor(HUDGoldLight.R, HUDGoldLight.G, HUDGoldLight.B, 0.85f))
		.Visibility(EVisibility::Collapsed);

	auto MetaRow = SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 10.f, 0.f)[PrevLineButton.ToSharedRef()]
		+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)[MetaNoteHost.ToSharedRef()]
		+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[ContinueHintText.ToSharedRef()];

	SAssignNew(MetaRowHost, SBox)
		.Padding(FMargin(0.f, 3.f, 0.f, 2.f))
		.Visibility(EVisibility::Collapsed)
		[MetaRow];

	// Mode B: Full-width vertical RPG choice cards (never overflows, zero text crushing, semantic check/risk pills).
	TSharedRef<SVerticalBox> ChoiceList = SNew(SVerticalBox);

	if (bShowingResult)
	{
		const FString ConfirmText = (LastOutcome == EDungeonEventOutcomeType::TrapTrueDamage)
			? TEXT("强忍剧痛，离开此地")
			: (LastOutcome == EDungeonEventOutcomeType::TrapDebuff
				? TEXT("忍下债印反噬，离开此地")
				: (LastOutcome == EDungeonEventOutcomeType::RewardBlessing
					? TEXT("沐浴余辉，继续前行")
					: (LastOutcome == EDungeonEventOutcomeType::RewardDemonPact
						? TEXT("承受契约反噬，踏入深渊")
						: TEXT("收起收获，离开此地"))));

		FRichChoiceSpec ConfirmSpec;
		ConfirmSpec.Tone = ENpcActionTone::QuestHighlight;
		ConfirmSpec.Label = ConfirmText;
		ConfirmSpec.Shortcut = TEXT("1");
		ConfirmSpec.CheckBadge = TEXT("Esc / 回车");
		ConfirmSpec.bShowStarGlyph = false;
		ConfirmSpec.OnClick = [this]
		{
			ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Button);
			CloseDialogue();
		};
		auto Btn = MakeRichChoiceButton(ConfirmSpec);
		DefaultChoiceButton = Btn;
		ChoiceList->AddSlot().AutoHeight()[Btn];
	}
	else
	{
		const int32 NumChoices = ActiveChoices.Num();
		for (int32 i = 0; i < NumChoices; ++i)
		{
			const FDungeonEventChoiceSpec& Opt = ActiveChoices[i];
			FRichChoiceSpec Spec;
			Spec.Tone = Opt.bIsLeave
				? ENpcActionTone::Quiet
				: (Opt.bHighlightGold ? ENpcActionTone::QuestHighlight : ENpcActionTone::Standard);
			Spec.Label = Opt.Label;
			Spec.DetailHint = Opt.DetailHint;
			Spec.CheckBadge = !Opt.CheckBadge.IsEmpty() ? Opt.CheckBadge : (Opt.DetailHint.IsEmpty() ? Opt.TrailingTag : FString());
			Spec.Shortcut = FString::Printf(TEXT("%d"), i + 1);
			Spec.SuccessRatePct = Opt.SuccessRatePct;
			Spec.bShowStarGlyph = Opt.bHighlightGold && !Opt.bIsLeave;
			Spec.bHighRisk = Opt.bHighRisk;
			Spec.bIsLeave = Opt.bIsLeave;
			Spec.bEnabled = Opt.bEnabled;
			Spec.OnClick = [this, i] { TriggerChoice(i); };

			auto Btn = MakeRichChoiceButton(Spec);
			if (!DefaultChoiceButton && Opt.bEnabled)
			{
				DefaultChoiceButton = Btn;
			}
			const float TopGap = (i == 0) ? 0.f : (Opt.bIsLeave ? 8.f : 6.f);
			ChoiceList->AddSlot().AutoHeight().Padding(0.f, TopGap, 0.f, 0.f)[Btn];
		}
	}

	SAssignNew(ActionsDeckHost, SBox)
		.Padding(FMargin(0.f, 6.f, 0.f, 0.f))
		[
			MakeBoundedChoiceDeck(ChoiceList, this, /*bTallPage=*/!bShowingResult, /*bShowTopRule=*/true)
		];

	return SNew(SVerticalBox)
		+ SVerticalBox::Slot().FillHeight(1.f)
		[
			SNew(SBox).MinDesiredHeight(72.f)[Speech.ToSharedRef()]
		]
		+ SVerticalBox::Slot().AutoHeight()[MetaRowHost.ToSharedRef()]
		+ SVerticalBox::Slot().AutoHeight()[ActionsDeckHost.ToSharedRef()];
}

TSharedRef<SWidget> UColdSteelDungeonEventDialogue::BuildFrame()
{
	FDialogueShellSpec ShellSpec;
	ShellSpec.DisplayName = EventNode.IsValid() ? EventNode->GetDisplayName() : TEXT("冒险者遗物");
	ShellSpec.RoleTag = EventNode.IsValid() ? EventNode->GetRoleTag() : TEXT("随机事件");
	ShellSpec.Accent = (EventNode.IsValid() && EventNode->IsHighRiskCrimsonEvent())
		? EDialogueAccent::Crimson
		: EDialogueAccent::Gold;
	ShellSpec.bTallPage = !bShowingResult;
	ShellSpec.bShowHeaderExit = true;
	ShellSpec.OnHeaderExit = [this]
	{
		ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Button);
		CloseDialogue();
	};
	ShellSpec.Body = BuildBody();
	ShellSpec.InitialOpenAnim = OpenAnim;
	ShellSpec.bAnimApplied = bAnimApplied;

	const FDialogueShellHandles Handles = WrapDialogueShell(this, ShellSpec);
	CardAnimHost = Handles.CardAnimHost;
	ContentHost = Handles.ContentHost;
	CounterText = Handles.CounterText;
	return Handles.Root.ToSharedRef();
}

FReply UColdSteelDungeonEventDialogue::NativeOnFocusReceived(const FGeometry& Geometry, const FFocusEvent& Event)
{
	if (DefaultChoiceButton && DefaultChoiceButton->IsEnabled()
		&& ActionsDeckHost && ActionsDeckHost->GetVisibility() == EVisibility::Visible)
	{
		return FReply::Handled().SetUserFocus(DefaultChoiceButton.ToSharedRef(), Event.GetCause());
	}
	return Super::NativeOnFocusReceived(Geometry, Event);
}

FReply UColdSteelDungeonEventDialogue::NativeOnPreviewKeyDown(const FGeometry& Geometry, const FKeyEvent& Event)
{
	const FKey Key = Event.GetKey();
	if (Key == EKeys::Escape || Key == EKeys::Gamepad_FaceButton_Right)
	{
		if (!Event.IsRepeat())
		{
			ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Button);
			CloseDialogue();
		}
		return FReply::Handled();
	}

	const bool bAdvanceKey = Key == EKeys::SpaceBar || Key == EKeys::Gamepad_FaceButton_Left;
	const bool bAcceptKey = Key == EKeys::Enter || Key == EKeys::Gamepad_FaceButton_Bottom;
	if (Speech && (bAdvanceKey || bAcceptKey) && Event.IsRepeat())
	{
		return FReply::Handled();
	}

	if (Speech && Speech->HasMore() && (bAdvanceKey || bAcceptKey))
	{
		if (Speech->RevealOrAdvance())
		{
			ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Slot);
		}
		return FReply::Handled();
	}

	if (bShowingResult && (bAdvanceKey || bAcceptKey))
	{
		ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Button);
		CloseDialogue();
		return FReply::Handled();
	}

	if (Key == EKeys::BackSpace && Speech && Speech->CanGoBack())
	{
		if (!Event.IsRepeat() && Speech->GoPrevious())
		{
			ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Slot);
		}
		return FReply::Handled();
	}

	const int32 ChoiceNum = NumberKeyIndex(Key);
	if (ChoiceNum > 0 && !Event.IsRepeat())
	{
		if (bShowingResult && ChoiceNum == 1)
		{
			ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Button);
			CloseDialogue();
			return FReply::Handled();
		}
		const bool bChoicesVisible = ActionsDeckHost && ActionsDeckHost->GetVisibility() == EVisibility::Visible;
		if (!bShowingResult && bChoicesVisible && ChoiceNum <= ActiveChoices.Num())
		{
			TriggerChoice(ChoiceNum - 1);
			return FReply::Handled();
		}
	}

	return Super::NativeOnPreviewKeyDown(Geometry, Event);
}

FReply UColdSteelDungeonEventDialogue::NativeOnMouseButtonDown(const FGeometry& Geometry, const FPointerEvent& Event)
{
	if (Event.GetEffectingButton() == EKeys::LeftMouseButton && Speech && Speech->RevealOrAdvance())
	{
		ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Slot);
		return FReply::Handled();
	}
	return Super::NativeOnMouseButtonDown(Geometry, Event);
}

FReply UColdSteelDungeonEventDialogue::NativeOnMouseButtonDoubleClick(const FGeometry& Geometry, const FPointerEvent& Event)
{
	if (Event.GetEffectingButton() == EKeys::LeftMouseButton && Speech && Speech->RevealOrAdvance())
	{
		ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Slot);
		return FReply::Handled();
	}
	return Super::NativeOnMouseButtonDoubleClick(Geometry, Event);
}
