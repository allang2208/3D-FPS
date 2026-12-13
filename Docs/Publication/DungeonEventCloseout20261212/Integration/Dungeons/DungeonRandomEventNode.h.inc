// Source/FPSGAME/Dungeons/DungeonRandomEventNode.h | UTF-8 LF SHA-256: 4dcdd2d6fef16538ad1fc46d7a7b2e59b4f54cf67e7aca0da1e262c48a806d23

// L138-L150

	/** True once the singingMiner prop actor has transformed into Boss combat or departed peacefully after regaining clarity. */
	UPROPERTY(ReplicatedUsing = OnRep_SingingMinerDismissed, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon Event")
	bool bSingingMinerDismissed = false;

	/** True once symbioticAltar Option 2 ("攻击心脏") has shattered the stone pedestal and awakened ASymbioticHeartBoss. */
	UPROPERTY(ReplicatedUsing = OnRep_SymbioticAltarAwakened, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon Event")
	bool bSymbioticAltarAwakened = false;

	/** True once the largest crystal-encrusted stalactite tip has been shattered by a successful Strength check (hides HeroTip across network). */
	UPROPERTY(ReplicatedUsing = OnRep_StalactiteShattered, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon Event")
	bool bStalactiteShattered = false;

// L155-L181
	/** Authoritative stage of Mine-Exclusive Event 「迷路的研究员 (lostResearcher)」: 0=Wandering, 1=Soothed, 2=Slain, 3=Transformed. */
	UPROPERTY(ReplicatedUsing = OnRep_LostResearcherState, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon Event")
	uint8 LostResearcherStage = 0;

	/** Replicated live wander offset (cm, local to SceneRoot) of the wandering Observatory female researcher. */
	UPROPERTY(Replicated, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon Event")
	FVector_NetQuantize LostResearcherLocalOffset = FVector::ZeroVector;

	/** Replicated facing yaw (deg, world space) of the wandering Observatory female researcher. */
	UPROPERTY(Replicated, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon Event")
	float LostResearcherWorldYaw = 0.f;

	/** Replicated gait flag: true while shambling to next room waypoint (plays A_LostResearcher_WanderTwitch), false while paused (Idle). */
	UPROPERTY(ReplicatedUsing = OnRep_LostResearcherState, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon Event")
	bool bLostResearcherWalking = false;

	/** Authoritative wall state of 「藏宝库 (treasureVault)」: 0=IntactCrackedFissure, 1=BreachedOpen, 2=CollapsedSealed (permanent!). */
	UPROPERTY(ReplicatedUsing = OnRep_TreasureVaultState, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon Event")
	uint8 TreasureVaultWallState = 0;

	/** True once the outer cracked wall of 「藏宝库」 has been breached, enabling interaction on the interior tilted chest (`treasureVaultChest`). */
	UPROPERTY(ReplicatedUsing = OnRep_TreasureVaultState, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon Event")
	bool bVaultChestUnlocked = false;

	/** Replicated authoritative relative ceiling height (cm) above SceneRoot for seamless ceiling-snapped resonant stalactite placement on all clients. */
	UPROPERTY(ReplicatedUsing = OnRep_StalactiteShattered, VisibleAnywhere, BlueprintReadOnly, Category = "Dungeon Event")
	float ResonantCeilingRelZ = 0.f;

// L232-L242
	bool IsShoringWinch() const { return EventId == FName(TEXT("shoringWinch")); }
	bool IsLostSpellbook() const { return EventId == FName(TEXT("lostSpellbook")); }
	bool IsBrokenCrystalDagger() const { return EventId == FName(TEXT("brokenCrystalDagger")); }
	bool IsSingingMiner() const { return EventId == FName(TEXT("singingMiner")); }
	bool IsCursedBrokenBridge() const { return EventId == FName(TEXT("cursedBrokenBridge")); }
	bool IsResonantStalactite() const { return EventId == FName(TEXT("resonantStalactite")); }
	bool IsStrangeCaveMushroom() const { return EventId == FName(TEXT("strangeCaveMushroom")); }
	bool IsSymbioticAltar() const { return EventId == FName(TEXT("symbioticAltar")); }
	bool IsLostResearcher() const { return EventId == FName(TEXT("lostResearcher")); }
	bool IsTreasureVault() const { return EventId == FName(TEXT("treasureVault")); }
	bool IsTreasureVaultChest() const { return EventId == FName(TEXT("treasureVaultChest")); }

// L244-L253
	/** Crimson pure-action event 「模仿声音的求救者」: map/tracker marker only, gameplay owned by AMimicCallerEncounter (no beacon, no dialogue, never locks exits). */
	bool IsMimicCaller() const { return EventId == FName(TEXT("mimicCaller")); }
	/** Glowing loot interaction on the charred explorer remains left after the mimicCaller fire outcome. */
	bool IsMimicCallerRemains() const { return EventId == FName(TEXT("mimicCallerRemains")); }

	/** Authority: completes a node whose outcome was resolved outside the dialogue (e.g. AMimicCallerEncounter). */
	void CompleteExternalEventOnAuthority(APlayerController* PC);

	/** Authority helper called by outer `treasureVault` fissure node once breached to unlock the interior tilted chest! */
	void UnlockVaultChestAuthority();

// L265-L265
	bool IsBridgeAmbushActive() const;

// L381-L403
	UFUNCTION()
	void OnRep_SingingMinerDismissed();

	UFUNCTION()
	void OnRep_SymbioticAltarAwakened();

	UFUNCTION()
	void OnRep_StalactiteShattered();

	UFUNCTION()
	void OnRep_MirrorShattered();

	UFUNCTION()
	void OnRep_LostResearcherState();

	UFUNCTION()
	void OnRep_TreasureVaultState();

	UFUNCTION(NetMulticast, Unreliable)
	void MulticastPlayLostResearcherSlainFX(FVector_NetQuantize HeadWorldPos);

	UFUNCTION(NetMulticast, Unreliable)
	void MulticastPlayTreasureVaultWallFX(bool bBreached, bool bFireMagic);

// L415-L424
	void RefreshLostResearcherVisuals();
	void ClearLostResearcherAppearance();
	void TickLostResearcherWander(float DeltaSeconds);
	void PickNextLostResearcherWaypointAuthority();
	FVector GetLostResearcherWorldLocation() const;
	void RefreshTreasureVaultVisuals();
	void TickTreasureVaultWallAnim(float DeltaSeconds);
	void SpawnTreasureVaultInteriorChestAuthority();
	void LaunchTreasureVaultWallDebrisLocal(bool bBreached, bool bFireMagic);
	void SyncM4BridgeRepairedState();

// L439-L447
	int32 SpawnAmbushSquad(APawn* PlayerPawn, bool bEliteForeman = false, bool bLightSquad = false, bool bOreSpiderSquad = false, bool bBruteSquad = false, bool bBrokenBridgeSquad = false, bool bEerieMirrorHardSquad = false, bool bResearcherSquad = false, bool bDemolisherSquad = false);
	APawn* SpawnKeepsakeTrial(APawn* PlayerPawn);
	TArray<AActor*> SpawnKeepsakeDestroySquad(APawn* PlayerPawn);
	/** Demon Statue refusal («拒绝契约») forced encounter: 2 miners that seal the room until cleared. */
	TArray<AActor*> SpawnDemonRefusalSquad(APawn* PlayerPawn);
	ACrystalCorruptedMiner* SpawnSingingMinerBoss(APawn* PlayerPawn);
	ASymbioticHeartBoss* SpawnSymbioticHeartBoss(APawn* PlayerPawn);
	AFreshlyCorruptedResearcher* SpawnFreshlyCorruptedResearcher(APawn* PlayerPawn);
	AMirrorPhantomBoss* SpawnMirrorPhantomBoss(APawn* PlayerPawn);

// L650-L652
	/** Server-authoritative retry counter for repeatable M4 cursedBrokenBridge checks so every retry rolls fresh RNG. */
	uint32 BridgeAttemptCount = 0;
	bool bResolvingChoice = false;
