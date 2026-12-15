#include "ScorchedFireMage.h"

#include "MonsterAIController.h"
#include "MonsterCombatComponent.h"
#include "MonsterTargeting.h"
#include "PavelCrystalNovaFX.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Skills/MagicOcclusion.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace PavelNova
{
	const FName Skill(TEXT("PavelCrystalNova"));
	constexpr float Thresholds[] = { 0.75f, 0.50f, 0.25f };
	constexpr float ChargeSeconds = 5.f;
	constexpr float RadiusCM = 7500.f;
	// A_Pavel_NovaSlam_A2 starts its committed downswing at 280, impact is at 300.
	constexpr float ReleaseLead = 20.f / 60.f;
	constexpr float Recovery = 54.f / 60.f;
}

bool UPavelCapsuleComponent::MoveComponentImpl(const FVector& Delta, const FQuat& NewRotation,
	bool bSweep, FHitResult* OutHit, EMoveComponentFlags MoveFlags, ETeleportType Teleport)
{
	// Authority only. Simulated proxies must still accept movement corrections.
	if (bAnchored)
	{
		if (OutHit) OutHit->Init();
		return false;
	}
	return Super::MoveComponentImpl(Delta, NewRotation, bSweep, OutHit, MoveFlags, Teleport);
}

float AScorchedFireMage::DamageHealthFloor() const
{
	// Clamp after shield absorption and mitigation. A lethal hit can enter only
	// the next phase.
	const float Next = AllowsCrystalNova() && NovaPhasesReleased < UE_ARRAY_COUNT(PavelNova::Thresholds)
		? MaxHealth * PavelNova::Thresholds[NovaPhasesReleased] : 0.f;
	return Next;
}

void AScorchedFireMage::Interrupt(float Duration)
{
	if (!bNovaProtected) Super::Interrupt(Duration);
}

void AScorchedFireMage::LaunchCharacter(FVector LaunchVelocity, bool bXYOverride, bool bZOverride)
{
	if (!bNovaProtected) Super::LaunchCharacter(LaunchVelocity, bXYOverride, bZOverride);
}

void AScorchedFireMage::AnchorNovaMovement()
{
	auto* Move = GetCharacterMovement();
	ConsumeMovementInputVector();
	if (GetMovementBaseObject()) SetBase(static_cast<FMovementBaseInterfaceData*>(nullptr));
	if (Move->MovementMode != MOVE_None) Move->DisableMovement();
	Move->StopMovementImmediately();
	Move->ClearAccumulatedForces();
	Move->CurrentRootMotion.Clear();
	Move->RootMotionParams.Clear();
	Move->MaxWalkSpeed = 0.f;
}

void AScorchedFireMage::OnRep_NovaProtection()
{
	if (bNovaProtected)
	{
		for (FName Tag : { FName(TEXT("ControlImmune")), FName(TEXT("KnockbackImmune")), FName(TEXT("ParryImmune")) })
		{
			if (!Tags.Contains(Tag))
			{
				NovaAddedTags.Add(Tag);
				Tags.Add(Tag);
			}
		}
	}
	else
	{
		for (FName Tag : NovaAddedTags) Tags.Remove(Tag);
		NovaAddedTags.Reset();
	}
	Combat->SetReactionLock(bNovaProtected);
}

void AScorchedFireMage::SetNovaProtection(bool bEnable)
{
	if (!HasAuthority() || bNovaProtected == bEnable) return;
	auto* Move = GetCharacterMovement();
	auto* Capsule = CastChecked<UPavelCapsuleComponent>(GetCapsuleComponent());
	if (bEnable)
	{
		bDamageableBeforeNova = CanBeDamaged();
		PreNovaMode = Move->MovementMode;
		PreNovaCustomMode = Move->CustomMovementMode;
		bNovaProtected = true;
		Capsule->bAnchored = true;
		SetCanBeDamaged(false);
		Status->SetStatusImmune(true);
		Status->ClearAllDebuffs();
		OnRep_NovaProtection();
		if (auto* AI = Cast<AMonsterAIController>(GetController())) AI->StopMovement();
		AnchorNovaMovement();
	}
	else
	{
		// Drop impulses accumulated even on the last frame of the cast. Unlock
		// before resuming walking so floor adjustment can move the capsule.
		AnchorNovaMovement();
		Capsule->bAnchored = false;
		bNovaProtected = false;
		OnRep_NovaProtection();
		Status->SetStatusImmune(false);
		if (!Dead())
		{
			SetCanBeDamaged(bDamageableBeforeNova);
			Move->MaxWalkSpeed = WalkSpeed * Status->MovementMultiplier();
			Move->SetMovementMode(PreNovaMode, PreNovaCustomMode);
			Move->bForceNextFloorCheck = true;
		}
	}
	ForceNetUpdate();
}

bool AScorchedFireMage::IsCastingNova() const
{
	return Motion.Action == EUnknownAction::Cast && Motion.Skill == PavelNova::Skill;
}

void AScorchedFireMage::OnDamagedHook(float AppliedDamage, bool bKilled)
{
	Super::OnDamagedHook(AppliedDamage, bKilled);
	if (!HasAuthority() || bKilled || AppliedDamage <= 0.f || MaxHealth <= 0.f) return;

	if (!AllowsCrystalNova()) return;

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
	if (!IsCastingNova()) Super::UpdateTactics(Target, bVisible, LastKnown);
}

void AScorchedFireMage::TryStartCrystalNova()
{
	if (!HasAuthority() || !AllowsCrystalNova() || !Sheet || Dead()) return;
	if (NovaPhasesReleased >= NovaPhasesReached || (IsCastingNova() && bPendingContact)) return;

	// A threshold preempts control, normal attacks and even a previous recovery.
	SetNovaProtection(true);
	CancelRangedAction();
	AttackTarget.Reset();
	UpdateCombatFocus(nullptr, false, GetActorLocation());

	SetAction(EUnknownAction::Cast, PavelNova::ChargeSeconds + PavelNova::Recovery);
	Motion.Skill = PavelNova::Skill;
	Motion.Windup = PavelNova::ChargeSeconds;
	Motion.Preparation = Motion.Windup - PavelNova::ReleaseLead;
	Motion.Recovery = PavelNova::Recovery;
	ContactAt = Motion.Started + Motion.Windup;
	bPendingContact = true;
	ForceNetUpdate();
}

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

	// Commit before damage callbacks. The expanding crest is presentation only.
	++NovaPhasesReleased;
	const FVector Center = GetActorLocation();
	NovaBurst.Origin = Center;
	NovaBurst.ReleasedAt = ServerTime();
	OnMagicReleased();
	ForceNetUpdate();

	UWorld* World = GetWorld();
	TArray<APawn*> Opponents;
	MonsterTargeting::GatherAreaOpponents(World, Center, PavelNova::RadiusCM, Opponents);
	FCollisionQueryParams Sight(SCENE_QUERY_STAT(PavelNovaCover), true, this);
	// Players cannot act as cover for one another. Keep solid scenery, including
	// the four R12 pillars, and respect the shared magic-permeable exceptions.
	for (APawn* Pawn : Opponents)
	{
		if (IsValid(Pawn)) Sight.AddIgnoredActor(Pawn);
	}

	for (APawn* Victim : Opponents)
	{
		if (Victim == this || !MonsterTargeting::IsLivingOpponent(Victim)) continue;
		const FVector Body = Victim->GetActorLocation();
		if (FVector::DistSquared(Center, Body) > FMath::Square(PavelNova::RadiusCM)) continue;

		// One torso ray: an exposed hand at the pillar edge does not forfeit cover.
		FHitResult Block;
		if (MagicOcclusion::TraceBlocker(World, Center, Body, Sight, Block, this)) continue;
		const FVector Direction = (Body - Center).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
		FHitResult Hit(Victim, Cast<UPrimitiveComponent>(Victim->GetRootComponent()), Body, -Direction);
		Hit.TraceStart = Center;
		Hit.TraceEnd = Body;
		UGameplayStatics::ApplyPointDamage(Victim, CrystalNovaDamage, Direction, Hit,
			GetController(), this, UStatusMagicDamage::StaticClass());
	}
	// Retaliation callbacks from this blast still see the protected caster.
	// Damage and control resume even though the staff recovery pose continues.
	SetNovaProtection(false);
}

void AScorchedFireMage::UpdateCrystalNovaFX()
{
	if (!AllowsCrystalNova())
	{
		if (NovaFX) NovaFX->HideEffect();
		if (TrailingNovaFX) TrailingNovaFX->HideEffect();
		return;
	}
	if (!bVisualReady || (!IsCastingNova() && NovaBurst.ReleasedAt < 0.f && !NovaFX)) return;
	const float Now = ServerTime();
	const float WaveAge = Now - NovaBurst.ReleasedAt;
	const bool bWave = NovaBurst.ReleasedAt >= 0.f && WaveAge >= 0.f && WaveAge < UPavelCrystalNovaFX::WaveSeconds;
	const bool bCharging = IsCastingNova() && bNovaProtected;
	// Preserve the previous wave even when replication coalesces its release
	// and the next threshold into a single snapshot. Keep both origins fixed.
	if (bWave && bCharging && Motion.Started >= NovaBurst.ReleasedAt && TrailingReleaseTime != NovaBurst.ReleasedAt)
	{
		Swap(NovaFX,TrailingNovaFX);
		TrailingReleaseTime = NovaBurst.ReleasedAt;
	}
	const bool bTrailing = bWave && TrailingReleaseTime == NovaBurst.ReleasedAt;
	if (TrailingNovaFX && !bTrailing) TrailingNovaFX->HideEffect();
	if (!bCharging && !bWave)
	{
		if (NovaFX) NovaFX->HideEffect();
		return;
	}

	auto EnsureFX = [this](TObjectPtr<UPavelCrystalNovaFX>& FX)
	{
		if (FX) return;
		FX = NewObject<UPavelCrystalNovaFX>(this);
		FX->SetupAttachment(RootComponent);
		FX->SetAbsolute(true, true, true);
		FX->RegisterComponent();
		FX->Build();
	};

	if (bCharging)
	{
		EnsureFX(NovaFX);
		const float Age = FMath::Max(0.f, Now - Motion.Started);
		if (NovaFX->ShowGather(GetActorLocation(), Motion.Started, Age / PavelNova::ChargeSeconds)
			&& Age < 0.25f && CrystalCastSound)
		{
			UGameplayStatics::PlaySoundAtLocation(this, CrystalCastSound, GetActorLocation(),
				1.f, 0.74f, 0.f, CrystalSpellAtten);
		}
	}
	else if (bTrailing && NovaFX) NovaFX->HideEffect();
	if (!bWave || (bCharging && !bTrailing)) return;
	auto& WaveFX = bTrailing ? TrailingNovaFX : NovaFX;
	EnsureFX(WaveFX);
	if (WaveFX->ShowBurst(NovaBurst.Origin, NovaBurst.ReleasedAt, WaveAge, PavelNova::RadiusCM)
		&& WaveAge < 0.35f && ShieldBreakSound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, ShieldBreakSound, NovaBurst.Origin,
			1.2f, 0.75f, 0.f, CrystalSpellAtten);
	}
}
