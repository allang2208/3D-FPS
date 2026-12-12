// Source/FPSGAME/Dungeons/DungeonRandomEventNode.h
// Host SHA-256 (UTF-8, LF) 4dcdd2d6fef16538ad1fc46d7a7b2e59b4f54cf67e7aca0da1e262c48a806d23

// L11
class ABlueCrystalKnight;

// L233-234
	bool IsLostSpellbook() const { return EventId == FName(TEXT("lostSpellbook")); }
	bool IsBrokenCrystalDagger() const { return EventId == FName(TEXT("brokenCrystalDagger")); }

// L341-343
	/** Only the summoned trial actor may begin its recovery dialogue. */
	void NotifyTrialReadyForDialogue(APawn* Trial);
	void CompleteTrialDialogueOnAuthority(APlayerController* PC);

// L440-441
	APawn* SpawnKeepsakeTrial(APawn* PlayerPawn);
	TArray<AActor*> SpawnKeepsakeDestroySquad(APawn* PlayerPawn);

// L588-597

	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> SpellbookMesh;
	TWeakObjectPtr<APawn> SpawnedTrial;
	TSet<TWeakObjectPtr<APlayerController>> TrialParticipants;
	bool bTrialDialogueOpened = false;
	bool bTrialDialogueCompleted = false;
	FTimerHandle TrialDialogueSafetyTimer;
	FTimerHandle TrialRosterTimer;
	bool EligibleForTrial(APlayerController* PC) const;
	void RefreshTrialParticipants();
