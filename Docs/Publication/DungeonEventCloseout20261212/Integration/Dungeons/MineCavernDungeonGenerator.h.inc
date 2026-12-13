// Source/FPSGAME/Dungeons/MineCavernDungeonGenerator.h | UTF-8 LF SHA-256: cee61ced34d3cbea07b901e452b7173bbcdac5419c1fcdef9f0211817c450b7b

// L195-L202
	/** Toggle invisible M4 broken-bridge chasm air walls (blocks jumping & side-wall bypass over the gap until repaired). */
	UFUNCTION(BlueprintCallable, Category = "Dungeon|Events")
	void SetM4BridgeAirWallsEnabled(bool bEnabled);

	/** Switches M4 between broken-chasm state (full-width air wall active, repair span hidden) and repaired state (solid middle span visible & walkable, air wall disabled). */
	UFUNCTION(BlueprintCallable, Category = "Dungeon|Events")
	void SetM4BridgeRepaired(bool bRepaired);

// L205-L210
	/** Replicated per-room progression & gate states consumed by UMineCavernProgressionSubsystem & top-left HUD tracker. */
	UPROPERTY(ReplicatedUsing = OnRep_RoomProgress, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon")
	TArray<FMineCavernRoomProgressRep> ReplicatedRoomProgress;

	UFUNCTION()
	void OnRep_RoomProgress();
