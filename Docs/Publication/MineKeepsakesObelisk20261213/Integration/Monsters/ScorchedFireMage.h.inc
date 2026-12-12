// Source/FPSGAME/Monsters/ScorchedFireMage.h
// Host SHA-256 (UTF-8, LF) d2fc9ced90dd515faa410db839d51feace55edd2c117d681c7cb1f7ca9df8b45

// L17-19
class UPavelCrystalNovaFX;
class ADungeonRandomEventNode;
class AMagicCrystalConstructBoss;

// L82-98
	virtual FText GetDisplayNameText() const override { return FText::FromString(bPlayerAlly ? TEXT("侵蚀魔法师·帕维尔（协战）") : TEXT("侵蚀魔法师·Павел")); }
	virtual void CoreStats(FMonsterCoreStats& Out) const override;
	virtual FVector AimOrigin() const override;
	virtual bool CanAttack(APawn* Target) const override;
	virtual bool StartAttack(APawn* Target) override;
	virtual void Pursue(AMonsterAIController& AI, APawn* Visible, FVector LastKnown) override;
	virtual void UpdateTactics(APawn* Target, bool bVisible, FVector LastKnown) override;
	void ResetNovaEncounter();
	void ConfigureBookTrial(ADungeonRandomEventNode* Node);
	void ConfigureBookAlly(AMagicCrystalConstructBoss* Boss);
	bool IsBookAlly() const { return bPlayerAlly; }
	APawn* GetBookAllyTarget() const;
	void BeginArcaneFadeOut();
	bool IsBookKneeling() const { return KneelAt >= 0.f; }
	bool IsArcaneFadingOut() const { return FadeAt >= 0.f; }
	virtual void FireballImpact(const FVector& Center, const FFireballCast& CastData, const FHitResult* Direct) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

// L206-208
	virtual void OnDamagedHook(float AppliedDamage, bool bKilled) override;
	virtual void ReleaseAttack() override;
	virtual void OnMagicReleased() override;

// L215-240
	// Only the trial owns a health floor. Late viewers resume the kneel and fade clocks.
	UPROPERTY(ReplicatedUsing=OnRep_BookState) bool bPlayerAlly = false;
	UPROPERTY(ReplicatedUsing=OnRep_BookState) float KneelAt = -1.f;
	UPROPERTY(ReplicatedUsing=OnRep_BookState) float FadeAt = -1.f;
	UFUNCTION() void OnRep_BookState();
	TWeakObjectPtr<ADungeonRandomEventNode> BookTrial;
	TWeakObjectPtr<AMagicCrystalConstructBoss> AllyOpponent;
	TWeakObjectPtr<class AConstructGlacialDomainAttack> PendingDomain;
	TArray<TWeakObjectPtr<UMaterialInstanceDynamic>> BookFadeMaterials;
	float NextAllyMove = 0.f;
	bool bAllyLaunchReported = false;
	bool bTrialNotified = false;
	bool bBookFadeBound = false;
	virtual float DamageHealthFloor() const override;
	float BookSurrenderHealth() const;
	void EnterBookKneel();
	void StopBookCombat();
	void TickBookPresentation();
	bool FindAllyAim(const FVector& Origin, FVector& OutAim) const;
	bool CanStartAllySpell(const APawn* Target) const;
	bool StartAllySpell(APawn* Target);
	void ReleaseAllySpell();

	// Only hostile Pavel may queue, channel, release or show a health-threshold nova.
	bool AllowsCrystalNova() const { return !bPlayerAlly && !IsBookKneeling() && !IsArcaneFadingOut(); }
	bool IsCastingNova() const;
