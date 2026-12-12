// Source/FPSGAME/Dungeons/MineCavernProgressionSubsystem.h
// Host SHA-256 (UTF-8, LF) f0103c72ba5144283faf965700bd0af2c18689057e8a0ca59f7788d9d47d0c13

// L52-55

	/** True while a small-room event combat (e.g. Broken Crystal Dagger Option 1/2) actively locks the exit portcullis. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "MineCavern")
	bool bEventCombatLocked = false;

// L135-146

	/** Locks BOTH incoming Entry (Entry-Only seal) & Exit iron portcullises for event-triggered combat until all monsters clear. */
	void LockRoomExitForEventCombat(FName RoomCode, const FText& ObjectiveText, const TArray<AActor*>& TrackedEnemies);

	/** Unlocks incoming Entry & Exit iron portcullises once event-triggered combat / covenant dialogue completes. */
	void UnlockRoomExitForEventCombat(FName RoomCode);

	/** Persists whether players awakened Anna via Broken Crystal Dagger Option 1 (replaces R12 Boss with Crystal Construct + Ally Anna). */
	void SetBrokenDaggerKnightAllied(bool bAllied);
	bool IsBrokenDaggerKnightAllied() const;
	void SetLostSpellbookMageAllied(bool bAllied);
	bool IsLostSpellbookMageAllied() const;

// L201-206

	bool IsEventCombatLocked(FName RoomCode) const
	{
		const auto* Progress = FindProgressConst(RoomCode);
		return Progress && Progress->bEventCombatLocked;
	}

// L236-240
		TArray<TWeakObjectPtr<AActor>> EventCombatMonsters;
	};

	void PollAuthorityEncounters();
	void SpawnBossArenaEncounter(const struct FMineCavernMapRoom& BossRoomGeo, APawn* TriggeringPlayer);

// L261-266
	bool bBossArenaSpawned = false;
	TWeakObjectPtr<class ABlueCrystalKnight> SpawnedAllyBossKnight;
	TWeakObjectPtr<class AScorchedFireMage> SpawnedAllyBossMage;
	void ReleaseBossAllies();
	FTimerHandle AllyVictoryFadeTimer;
