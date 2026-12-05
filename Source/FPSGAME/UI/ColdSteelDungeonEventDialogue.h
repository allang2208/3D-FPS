#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "../Dungeons/DungeonRandomEventNode.h"
#include "ColdSteelDungeonEventDialogue.generated.h"

class SBox;
class SButton;
class STextBlock;
class SColdSteelNpcSpeech;

/**
 * NPC-identical Cold Steel floating dialogue card for Universal Dungeon Random Events.
 *
 * Uses the exact same ColdSteelNpcDialogueTheme chrome, SColdSteelNpcSpeech reveal widget,
 * SUniformGridPanel equal-width choice cards, 1..N number key shortcuts, Space/Enter advance,
 * and Esc close behavior as UColdSteelNpcDialogue.
 */
UCLASS()
class FPSGAME_API UColdSteelDungeonEventDialogue : public UUserWidget
{
	GENERATED_BODY()

public:
	void Configure(ADungeonRandomEventNode* InNode, TFunction<void(int32)> InOnChoose, TFunction<void()> InOnClose);

	/** Transitions the dialogue card cleanly to the outcome narration + reward/trap badge. */
	void ShowResolution(EDungeonEventOutcomeType OutcomeType, const FString& ResultNarrative, const FString& SummaryBadge);

	void FocusCard();

protected:
	virtual void NativeDestruct() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
	virtual void ReleaseSlateResources(bool bReleaseChildren) override;
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual FReply NativeOnFocusReceived(const FGeometry& Geometry, const FFocusEvent& Event) override;
	virtual FReply NativeOnPreviewKeyDown(const FGeometry& Geometry, const FKeyEvent& Event) override;
	virtual FReply NativeOnMouseButtonDown(const FGeometry& Geometry, const FPointerEvent& Event) override;
	virtual FReply NativeOnMouseButtonDoubleClick(const FGeometry& Geometry, const FPointerEvent& Event) override;

private:
	void Refresh();
	void SyncSpeechIndicators();
	void TriggerChoice(int32 ChoiceIndex);
	void CloseDialogue();
	TSharedRef<SWidget> BuildFrame();
	TSharedRef<SWidget> BuildBody();

	TWeakObjectPtr<ADungeonRandomEventNode> EventNode;
	TFunction<void(int32)> OnChooseCallback;
	TFunction<void()> OnCloseCallback;

	bool bShowingResult = false;
	bool bPendingResponse = false;
	bool bIntroFinished = false;
	EDungeonEventOutcomeType LastOutcome = EDungeonEventOutcomeType::None;
	FString ResultText;
	FString ResultBadgeText;
	TArray<FDungeonEventChoiceSpec> ActiveChoices;

	float OpenAnim = 0.f;
	bool bAnimApplied = false;

	TSharedPtr<SBox> FrameHost;
	TSharedPtr<SBox> CardAnimHost;
	TSharedPtr<SBox> ContentHost;
	TSharedPtr<SColdSteelNpcSpeech> Speech;
	TSharedPtr<STextBlock> CounterText;
	TSharedPtr<SWidget> MetaRowHost;
	TSharedPtr<SWidget> MetaNoteHost;
	TSharedPtr<STextBlock> MetaNoteText;
	TSharedPtr<SButton> PrevLineButton;
	TSharedPtr<STextBlock> ContinueHintText;
	TSharedPtr<SWidget> ActionsDeckHost;
	TSharedPtr<SButton> DefaultChoiceButton;
};
