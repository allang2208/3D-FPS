// Source/FPSGAME/UI/ColdSteelDungeonEventDialogue.h
// Host SHA-256 (UTF-8, LF) cc8453b0579b425c084aea4a5dc7bc44ec595fadb3d47d32d49f56adfa879306

// L29-38

	/** Configures a standalone story dialogue (e.g., awakened Corrupted Knight covenant) reusing the Cold Steel dialogue chrome. */
	void ConfigureCustomDialogue(
		ADungeonRandomEventNode* InNode,
		const FString& InDisplayName,
		const FString& InRoleTag,
		TArray<FColdSteelSpokenPassage> InPassages,
		TArray<FDungeonEventChoiceSpec> InChoices,
		TFunction<void(int32)> InOnChoose,
		TFunction<void()> InOnClose);

// L70-74
	bool bCustomDialogueMode = false;
	FString CustomDisplayName;
	FString CustomRoleTag;
	TArray<FColdSteelSpokenPassage> CustomPassages;
	TArray<FDungeonEventChoiceSpec> CustomChoices;
