#include "ColdSteelDungeonEventDialogue.h"

#include "ColdSteelNpcDialogueSpeech.h"
#include "ColdSteelNpcDialogueTheme.h"
#include "ColdSteelUIAudio.h"
#include "ColdSteelUIStyle.h"
#include "InputCoreTypes.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/SRichTextBlock.h"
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
	bCustomDialogueMode = false;
	CustomDisplayName.Reset();
	CustomRoleTag.Reset();
	CustomPassages.Reset();
	CustomChoices.Reset();
	LastOutcome = EDungeonEventOutcomeType::None;
	ResultText.Reset();
	ResultBadgeText.Reset();
	SetIsFocusable(true);
}

void UColdSteelDungeonEventDialogue::ConfigureCustomDialogue(
	ADungeonRandomEventNode* InNode,
	const FString& InDisplayName,
	const FString& InRoleTag,
	TArray<FColdSteelSpokenPassage> InPassages,
	TArray<FDungeonEventChoiceSpec> InChoices,
	TFunction<void(int32)> InOnChoose,
	TFunction<void()> InOnClose)
{
	EventNode = InNode;
	OnChooseCallback = MoveTemp(InOnChoose);
	OnCloseCallback = MoveTemp(InOnClose);
	bShowingResult = false;
	bPendingResponse = false;
	bIntroFinished = false;
	bCustomDialogueMode = true;
	CustomDisplayName = InDisplayName;
	CustomRoleTag = InRoleTag;
	CustomPassages = MoveTemp(InPassages);
	CustomChoices = MoveTemp(InChoices);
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
	// Another player may have resolved the shared node while we were reading. A submitted
	// choice must still wait for its own result (actor replication can beat the controller RPC).
	if (!bCustomDialogueMode && !bPendingResponse)
	{
		const ADungeonRandomEventNode* Node = EventNode.Get();
		if ((!bShowingResult && (!Node || Node->bConsumedOnServer || Node->bDynamiteDetonated))
			|| (Node && Node->IsBridgeAmbushActive()))
		{
			CloseDialogue();
			return;
		}
	}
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
	MetaNoteBar.Reset();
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
	MetaNoteBar.Reset();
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
			const bool bIsDanger = (LastOutcome == EDungeonEventOutcomeType::TrapTrueDamage
				|| LastOutcome == EDungeonEventOutcomeType::TrapAmbush
				|| LastOutcome == EDungeonEventOutcomeType::TrapDebuff)
				|| ResultBadgeText.StartsWith(TEXT("判定失败"));
			MetaNoteText->SetText(FText::FromString(FormatMetaOutcomeMarkup(ResultBadgeText, bIsDanger)));
			if (MetaNoteBar)
			{
				const FLinearColor BarCol = bIsDanger
					? FLinearColor::FromSRGBColor(FColor(214, 78, 86, 255))
					: Success;
				MetaNoteBar->SetBorderBackgroundColor(BarCol);
			}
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
		ColdSteelUIAudio::Play(this, ColdSteelUIAudio::ECue::Button);
		if (EventNode.IsValid() && EventNode->IsCursedBrokenBridge()
			&& LastOutcome != EDungeonEventOutcomeType::RewardBlessing && EventNode->CanInteract(GetOwningPlayer()))
		{
			bShowingResult = false;
			LastOutcome = EDungeonEventOutcomeType::None;
			ResultText.Reset();
			ResultBadgeText.Reset();
			Refresh();
			FocusCard();
		}
		else CloseDialogue();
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
	FDungeonParsedCheckHeader ParsedCheckHeader;
	bool bHasCheckBanner = false;
	bool bIsDangerOutcome = false;

	if (bShowingResult)
	{
		FString CleanBody;
		bHasCheckBanner = DungeonAttributeCheck::TryParseResultLine(ResultText, ParsedCheckHeader, CleanBody);
		bIsDangerOutcome = (LastOutcome == EDungeonEventOutcomeType::TrapTrueDamage
			|| LastOutcome == EDungeonEventOutcomeType::TrapAmbush
			|| LastOutcome == EDungeonEventOutcomeType::TrapDebuff)
			|| (bHasCheckBanner && !ParsedCheckHeader.bSuccess);

		FColdSteelSpokenPassage Res;
		Res.Text = bHasCheckBanner ? CleanBody : ResultText;
		Res.Kind = EColdSteelSpeechKind::Appearance;
		Res.bKeepWhole = true;
		Res.AccentBarColorOverride = bIsDangerOutcome
			? FLinearColor(214.f / 255.f, 78.f / 255.f, 86.f / 255.f, 0.72f)
			: FLinearColor(Success.R, Success.G, Success.B, 0.68f);
		Passages.Add(MoveTemp(Res));
	}
	else if (bCustomDialogueMode)
	{
		Passages = CustomPassages;
		ActiveChoices = CustomChoices;
	}
	else if (EventNode.IsValid())
	{
		Passages = EventNode->BuildIntroPassages();
		ActiveChoices = EventNode->BuildChoices(GetOwningPlayer());
	}

	for (FColdSteelSpokenPassage& Passage : Passages)
	{
		Passage.bHighlightDungeonChecks = true;
		// Keep authored paragraphs without paying for an empty text row between them.
		Passage.Text.ReplaceInline(TEXT("\n\n"), TEXT("\n"));
	}

	SAssignNew(Speech, SColdSteelNpcSpeech)
		.Passages(MoveTemp(Passages))
		.bCompactEvent(true)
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

	SAssignNew(MetaNoteText, SRichTextBlock)
		.TextStyle(&Style.MetaDefaultTextStyle)
		.DecoratorStyleSet(Style.RichTextStyle.Get())
		.AutoWrapText(true)
		.LineHeightPercentage(1.12f);

	SAssignNew(MetaNoteHost, SBox)
		.Visibility(EVisibility::Collapsed)
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0.f, 0.f, 8.f, 0.f)
			[
				SNew(SBox).WidthOverride(2.5f).HeightOverride(13.f)
				[
					SAssignNew(MetaNoteBar, SBorder)
					.BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
					.BorderBackgroundColor(HUDGold)
					.Padding(0)
					.Visibility(EVisibility::HitTestInvisible)
				]
			]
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
		.Padding(FMargin(0.f, 4.f, 0.f, 2.f))
		.Visibility(EVisibility::Collapsed)
		[MetaRow];

	// Mode B: Full-width vertical RPG choice cards (never overflows, zero text crushing, semantic check/risk pills).
	TSharedRef<SVerticalBox> ChoiceList = SNew(SVerticalBox);

	if (bShowingResult)
	{
		const bool bBridgeEvent = EventNode.IsValid() && EventNode->IsCursedBrokenBridge();
		const bool bBridgeRetryable = bBridgeEvent
			&& (LastOutcome != EDungeonEventOutcomeType::RewardBlessing)
			&& !EventNode->bConsumedOnServer;

		const FString ConfirmText = bBridgeEvent
			? (bBridgeRetryable
				? TEXT("继续尝试修复断桥")
				: TEXT("「我恨桥。」（踏上断桥继续前行）"))
			: ((LastOutcome == EDungeonEventOutcomeType::TrapTrueDamage)
				? TEXT("强忍剧痛，离开此地")
				: (LastOutcome == EDungeonEventOutcomeType::TrapDebuff
					? TEXT("忍下反噬，离开此地")
					: ((bHasCheckBanner && !ParsedCheckHeader.bSuccess)
						? TEXT("整理气息，离开此地")
						: (LastOutcome == EDungeonEventOutcomeType::None
							? TEXT("继续前行")
							: (LastOutcome == EDungeonEventOutcomeType::RewardBlessing
								? TEXT("沐浴余辉，继续前行")
								: (LastOutcome == EDungeonEventOutcomeType::RewardDemonPact
									? TEXT("承受契约反噬，踏入深渊")
									: TEXT("收起收获，离开此地")))))));

		FRichChoiceSpec ConfirmSpec;
		ConfirmSpec.Tone = bIsDangerOutcome ? ENpcActionTone::Standard : ENpcActionTone::QuestHighlight;
		ConfirmSpec.bHighRisk = bIsDangerOutcome;
		ConfirmSpec.Label = ConfirmText;
		ConfirmSpec.Shortcut = TEXT("1");
		ConfirmSpec.CheckBadge = bBridgeRetryable ? TEXT("回车重试 · Esc 离开") : TEXT("Esc / 回车");
		ConfirmSpec.bShowStarGlyph = false;
		ConfirmSpec.OnClick = [this] { if (bShowingResult) TriggerChoice(0); };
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
			Spec.CheckAttribute = Opt.CheckAttribute;
			Spec.SuccessRatePct = Opt.SuccessRatePct;
			Spec.CheckBonusPct = Opt.CheckBonusPct;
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
			const float TopGap = (i == 0) ? 0.f : EventChoiceGap;
			ChoiceList->AddSlot().AutoHeight().Padding(0.f, TopGap, 0.f, 0.f)[Btn];
		}
	}

	SAssignNew(ActionsDeckHost, SBox)
		.Padding(FMargin(0.f, EventChoiceGap, 0.f, 0.f))
		[
			MakeBoundedChoiceDeck(ChoiceList, this, EDialogueLayout::CompactEvent)
		];

	auto BodyCol = SNew(SVerticalBox);
	if (bHasCheckBanner)
	{
		BodyCol->AddSlot().AutoHeight().Padding(0.f, 0.f, 0.f, 6.f)
		[
			MakeCheckResultBanner(ParsedCheckHeader)
		];
	}
	BodyCol->AddSlot().FillHeight(1.f)
	[
		SNew(SBox).MinDesiredHeight(44.f)[Speech.ToSharedRef()]
	];
	BodyCol->AddSlot().AutoHeight()[MetaRowHost.ToSharedRef()];
	BodyCol->AddSlot().AutoHeight()[ActionsDeckHost.ToSharedRef()];
	return BodyCol;
}

TSharedRef<SWidget> UColdSteelDungeonEventDialogue::BuildFrame()
{
	FDialogueShellSpec ShellSpec;
	ShellSpec.DisplayName = bCustomDialogueMode
		? CustomDisplayName
		: (EventNode.IsValid() ? EventNode->GetDisplayName() : TEXT("冒险者遗物"));
	ShellSpec.RoleTag = bCustomDialogueMode
		? CustomRoleTag
		: (EventNode.IsValid() ? EventNode->GetRoleTag() : TEXT("随机事件"));
	ShellSpec.Accent = (!bCustomDialogueMode && EventNode.IsValid() && EventNode->IsHighRiskCrimsonEvent())
		? EDialogueAccent::Crimson
		: EDialogueAccent::Gold;
	ShellSpec.Layout = EDialogueLayout::CompactEvent;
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

	const bool bPageDown = Key == EKeys::PageDown || Key == EKeys::Gamepad_RightShoulder;
	const bool bPageUp = Key == EKeys::PageUp || Key == EKeys::Gamepad_LeftShoulder;
	if ((bPageDown || bPageUp) && Speech && Speech->ScrollPage(bPageDown))
	{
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
		TriggerChoice(0);
		return FReply::Handled();
	}

	if (bCustomDialogueMode && !bShowingResult && ActiveChoices.Num() == 1
		&& ActionsDeckHost && ActionsDeckHost->GetVisibility() == EVisibility::Visible
		&& (bAdvanceKey || bAcceptKey))
	{
		TriggerChoice(0);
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
			TriggerChoice(0);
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
