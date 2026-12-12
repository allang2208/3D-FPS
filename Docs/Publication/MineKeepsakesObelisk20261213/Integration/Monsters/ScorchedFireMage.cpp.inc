// Source/FPSGAME/Monsters/ScorchedFireMage.cpp
// Host SHA-256 (UTF-8, LF) b9393a9d07ce650a950f98cbe5fcf9e35ab054a469191e98d263ebafaf8e8776

// L264-266
	DOREPLIFETIME(AScorchedFireMage, bPlayerAlly);
	DOREPLIFETIME(AScorchedFireMage, KneelAt);
	DOREPLIFETIME(AScorchedFireMage, FadeAt);

// L332
	if (bPlayerAlly || IsBookKneeling() || IsArcaneFadingOut()) OnRep_BookState();

// L483-487
{
	if (!HasAuthority() || IsBookKneeling() || IsArcaneFadingOut() || !Sheet || Dead() || Busy() || Controlled() || !Target) return false;
	if (!bPlayerAlly && CanStartLeftPunch(Target)) return true;
	if (ServerTime() < NextSpellAt) return false;
	if (bPlayerAlly) return CanStartAllySpell(Target);

// L494-498
	if (!HasAuthority() || IsBookKneeling() || IsArcaneFadingOut() || !Sheet || Dead() || Busy() || Controlled() || !Target) return false;

	// Priority 1: Close-range fast Left Punch — randomly draws between Colab #1 (R2_v01) & #4 (R3_v01)
	// (0.55s raised-fist blue-line windup -> full-body forward lunge punch -> physical hit + 5m knockback + 1.5s stun)
	if (!bPlayerAlly && CanStartLeftPunch(Target))

// L535-537
	if (ServerTime() < NextSpellAt) return false;
	if (bPlayerAlly) return StartAllySpell(Target);

// L563-579
	if (!AllowsCrystalNova() && IsCastingNova())
	{
		ResetNovaEncounter();
		return;
	}
	if (IsBookKneeling() || IsArcaneFadingOut()) return;
	if (bPlayerAlly)
	{
		ReleaseAllySpell();
		return;
	}
	if (IsCastingNova())
	{
		ReleaseCrystalNova();
		return;
	}

// L649
		if (BookTrial.IsValid()) PendingDomain = Domain;

// L750-753
	if (bNovaProtected || IsBookKneeling() || IsArcaneFadingOut()) return 0.f;
	if (bPlayerAlly && ((InstigatorController && InstigatorController->IsPlayerController())
		|| (Causer && (Causer->ActorHasTag(TEXT("Friendly")) || Cast<APlayerController>(Causer->GetInstigatorController())))))
		return 0.f;

// L776-778
			// The allied shield burst must not run the hostile player area query.
			if (bPlayerAlly) MulticastShieldBreakFX(GetActorLocation());
			else TriggerShieldBreakExplosion();

// L1131-1144
	if (IsBookKneeling() || IsArcaneFadingOut())
	{
		TickBookPresentation();
		return;
	}

	if (HasAuthority() && !Dead())
	{
		TickShieldRegeneration(DeltaSeconds);
		if (AllowsCrystalNova() && NovaPhasesReleased < NovaPhasesReached)
		{
			TryStartCrystalNova();
		}
		if (bNovaProtected) AnchorNovaMovement();

// L1241
		LoadPaths.AddUnique(FSoftObjectPath(TEXT("/Game/Dungeons/UniversalEvents/MineEvents/Materials/M_CAV_LostSpellbook_Dissolve.M_CAV_LostSpellbook_Dissolve")));
