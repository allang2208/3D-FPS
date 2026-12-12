// Source/FPSGAME/Monsters/ScorchedFireMageNova.cpp
// Host SHA-256 (UTF-8, LF) f388e2697dbcbdcd56feceb55f902ed863194aeba4f3fe0ca25ee471fddba79e

// L39-46
float AScorchedFireMage::DamageHealthFloor() const
{
	// Clamp after shield absorption and mitigation. A lethal hit can enter only
	// the next phase, and the trial's surrender takes priority over the 50% gate.
	const float Next = AllowsCrystalNova() && NovaPhasesReleased < UE_ARRAY_COUNT(PavelNova::Thresholds)
		? MaxHealth * PavelNova::Thresholds[NovaPhasesReleased] : 0.f;
	return FMath::Max(Next, BookSurrenderHealth());
}

// L120-127
		if (!Dead() && !IsBookKneeling() && !IsArcaneFadingOut())
		{
			SetCanBeDamaged(bDamageableBeforeNova);
			Move->MaxWalkSpeed = WalkSpeed * Status->MovementMultiplier();
			Move->SetMovementMode(PreNovaMode, PreNovaCustomMode);
			Move->bForceNextFloorCheck = true;
		}
	}

// L136-175
void AScorchedFireMage::OnDamagedHook(float AppliedDamage, bool bKilled)
{
	Super::OnDamagedHook(AppliedDamage, bKilled);
	if (!HasAuthority() || bKilled || AppliedDamage <= 0.f || MaxHealth <= 0.f) return;

	if (!AllowsCrystalNova()) return;
	if (BookTrial.IsValid() && Health <= BookSurrenderHealth() + KINDA_SMALL_NUMBER)
	{
		EnterBookKneel();
		return;
	}

	// Called after real HP loss, including shield overflow, before any passive regeneration.
	if (NovaPhasesReached < UE_ARRAY_COUNT(PavelNova::Thresholds)
		&& Health <= MaxHealth * PavelNova::Thresholds[NovaPhasesReached] + KINDA_SMALL_NUMBER)
	{
		++NovaPhasesReached;
	}
	if (NovaPhasesReleased < NovaPhasesReached) TryStartCrystalNova();
}

void AScorchedFireMage::ResetNovaEncounter()
{
	if (!HasAuthority()) return;
	NovaPhasesReached = NovaPhasesReleased = 0;
	NovaBurst = FPavelNovaBurst();
	if (IsCastingNova()) SetAction(EUnknownAction::Ready);
	SetNovaProtection(false);
}

void AScorchedFireMage::UpdateTactics(APawn* Target, bool bVisible, FVector LastKnown)
{
	// A normal aimed cast is cancelled on lost sight or a target change. Taking
	// cover must protect just that player, without cancelling the arena attack.
	if (!bPlayerAlly && !IsBookKneeling() && !IsArcaneFadingOut() && !IsCastingNova()) Super::UpdateTactics(Target, bVisible, LastKnown);
}

void AScorchedFireMage::TryStartCrystalNova()
{
	if (!HasAuthority() || !AllowsCrystalNova() || !Sheet || Dead()) return;

// L194-208
void AScorchedFireMage::ReleaseCrystalNova()
{
	if (!HasAuthority() || !bPendingContact || !IsCastingNova()) return;
	if (!AllowsCrystalNova() || Dead())
	{
		ResetNovaEncounter();
		return;
	}
	bPendingContact = false;
	if (NovaPhasesReleased >= NovaPhasesReached)
	{
		SetAction(EUnknownAction::Ready);
		SetNovaProtection(false);
		return;
	}

// L250-257
void AScorchedFireMage::UpdateCrystalNovaFX()
{
	if (!AllowsCrystalNova())
	{
		if (NovaFX) NovaFX->HideEffect();
		return;
	}
	if (!bVisualReady || (!IsCastingNova() && NovaBurst.ReleasedAt < 0.f && !NovaFX)) return;
