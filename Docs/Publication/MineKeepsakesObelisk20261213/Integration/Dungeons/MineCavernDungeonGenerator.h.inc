// Source/FPSGAME/Dungeons/MineCavernDungeonGenerator.h
// Host SHA-256 (UTF-8, LF) cee61ced34d3cbea07b901e452b7173bbcdac5419c1fcdef9f0211817c450b7b

// L169
	bool TeleportToKeepsake(APlayerController* PC, FName EventId, FString& OutStatus);

// L212-222
	/** True once players completed Broken Crystal Dagger Option 1 (awakened Anna as Ally -> R12 Boss becomes Crystal Construct!). */
	UPROPERTY(Replicated, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon|Events")
	bool bBrokenDaggerKnightAllied = false;

	UPROPERTY(Replicated, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon|Events")
	bool bLostSpellbookMageAllied = false;

	const TArray<FMineCavernRoomProgressRep>& GetRoomProgress() const { return ReplicatedRoomProgress; }
	TArray<FMineCavernRoomProgressRep>& GetMutableRoomProgress() { return ReplicatedRoomProgress; }
	bool IsBrokenDaggerKnightAllied() const { return bBrokenDaggerKnightAllied; }
	void SetBrokenDaggerKnightAllied(bool bAllied) { bBrokenDaggerKnightAllied = bAllied; if (HasAuthority()) ForceNetUpdate(); }
