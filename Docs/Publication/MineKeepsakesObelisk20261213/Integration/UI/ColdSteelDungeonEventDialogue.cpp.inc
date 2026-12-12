// Source/FPSGAME/UI/ColdSteelDungeonEventDialogue.cpp
// Host SHA-256 (UTF-8, LF) 53f9e8668deceee5181e0cd1dbc4798b4b1cd532c4a806f41d06d633c4737d03

// L46-76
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

// L118-129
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

// L339-342
	else if (bCustomDialogueMode)
	{
		Passages = CustomPassages;
		ActiveChoices = CustomChoices;

// L531-540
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

// L610-614
	if (bCustomDialogueMode && !bShowingResult && ActiveChoices.Num() == 1
		&& ActionsDeckHost && ActionsDeckHost->GetVisibility() == EVisibility::Visible
		&& (bAdvanceKey || bAcceptKey))
	{
		TriggerChoice(0);
