#include "SteleCantorLord.h"
#include "MonsterMeleeFootwork.h"
#include "MonsterCharacterMovementComponent.h"

#include "FPSCombatHealthComponent.h"
#include "MonsterAIController.h"
#include "MonsterCombatComponent.h"
#include "MonsterDamageBalance.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "Mutant3PounceCameraShake.h"
#include "SymbioticHeartGrabComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Combat/CombatControlImmunity.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/CoreCombatFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Movement/EntityBodyContact.h"
#include "../Movement/PlayerKnockdownComponent.h"
#include "../Multiplayer/ColdSteelAuthorityContext.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/MagicOcclusion.h"
#include "../Survival/FPSSurvivalComponent.h"
#include "../UI/ColdSteelStatusModel.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"

namespace SCCombat
{
	// 1:1 synced with authored A_SC_Attack_WideSweep_Combo (Hit1 R f36 = 0.60s, Hit2 L f72 = 1.20s, len = 2.50s)
	constexpr float ComboHit1Time      = 0.60f;
	constexpr float ComboHit2Time      = 1.20f;
	constexpr float SingleSweepHitTime = 0.62f;

	// 1:1 synced with authored A_SC_Pounce_PinSpray (3 irregular vomiting spasms: 1.26 / 1.82 / 2.38s)
	constexpr float PinSprayBurstTimes[] = { 1.26f, 1.82f, 2.38f };
	constexpr int32 PinSprayBurstCount   = UE_ARRAY_COUNT(PinSprayBurstTimes);

	// Rock-steady Actor-space aim point on crouched 3.4m SteleCantor's splitting marble skull!
	// Paired with PlayerKnockdownComponent's 1P lying eye (-72 cm, Z+46 cm) and Boss standoff +112 cm!
	const FVector PinCaptorAimOffsetLocal(96.f, 0.f, 142.f);
	const FName ParryImmuneTag(TEXT("ParryImmune"));

	// 1:1 synced with authored A_SC_Attack_AbyssSpraySweep V2 (spray 0.94..2.56s: UE Right +60° -> Center 0° -> UE Left -64°)
	constexpr float WideSprayStartTime = 0.94f;
	constexpr float WideSprayEndTime   = 2.56f;
	constexpr float WideSprayAzStart   = +60.f;
	constexpr float WideSprayAzEnd     = -64.f;
	constexpr float WideSprayHalfCone  = 16.f;

	// 1:1 synced with authored A_SC_Pounce_Backstep (airborne diagonal vault window 0.24..0.74s)
	constexpr float BackstepMoveStart  = 0.24f;
	constexpr float BackstepMoveEnd    = 0.74f;

	float SmoothStep(float T)
	{
		T = FMath::Clamp(T, 0.f, 1.f);
		return T * T * (3.f - 2.f * T);
	}

	FVector TargetAim(const APawn* P)
	{
		const APawn* Body = MonsterTargeting::ContactBody(P);
		return (Body ? Body : P)->GetActorLocation() + FVector(0.f, 0.f, 18.f);
	}
}

bool ASteleCantorLord::HasUnobstructedSight(const AActor* Candidate) const
{
	if (!IsValid(Candidate) || !GetWorld()) return false;
	const APawn* AsPawn = Cast<APawn>(Candidate);
	const FVector From = GetActorLocation() + FVector(0.f, 0.f, 68.f);
	const FVector To = AsPawn ? SCCombat::TargetAim(AsPawn) : (Candidate->GetActorLocation() + FVector(0.f, 0.f, 18.f));
	FCollisionQueryParams Q(SCENE_QUERY_STAT(SteleCantorSight), false, this);
	Q.AddIgnoredActor(Candidate);
	if (const APawn* Body = AsPawn ? MonsterTargeting::ContactBody(AsPawn) : nullptr)
	{
		Q.AddIgnoredActor(Body);
	}
	Candidate->ForEachAttachedActors([&Q](AActor* A) { Q.AddIgnoredActor(A); return true; });
	return !RangedAttackQuery::LineTraceTest(GetWorld(), this, From, To, ECC_Visibility, Q);
}

bool ASteleCantorLord::HasMonsterCloseSight(APawn* Candidate) const
{
	return HasUnobstructedSight(Candidate);
}

float ASteleCantorLord::GetMonsterStopRange() const
{
	const UEntityContactSubsystem* Contacts = GetWorld() ? GetWorld()->GetSubsystem<UEntityContactSubsystem>() : nullptr;
	// Standard envelope-aware combat stop floor: strictly outside front envelope + player radius + clearance!
	const float MinFloor = Contacts ? FMath::Max(165.f, Contacts->ComputeMinCombatStopRange(this, 16.f)) : 165.f;
	const float CloseMeleeStop = FMath::Max(MinFloor, 225.f);

	ESteleCantorAction Choice;
	if (!Target.IsValid() || !SelectAttack(Target.Get(), Choice))
	{
		return CloseMeleeStop;
	}
	if (Choice == ESteleCantorAction::PounceWindup)     return FMath::Max(CloseMeleeStop, 760.f);
	if (Choice == ESteleCantorAction::AbyssSpraySweep)  return FMath::Max(CloseMeleeStop, 560.f);
	return CloseMeleeStop;
}

bool ASteleCantorLord::SelectAttack(APawn* Enemy, ESteleCantorAction& OutAction) const
{
	if (!HasAuthority() || IsMonsterBusy() || !MonsterTargeting::IsLivingOpponent(Enemy)) return false;
	const FVector Delta = SCCombat::TargetAim(Enemy) - GetActorLocation();
	const float AbsZ = FMath::Abs(Delta.Z);
	if (AbsZ > GetMonsterVerticalTolerance() || !HasUnobstructedSight(Enemy)) return false;

	const float Dist2D = Delta.Size2D();
	const double Now = Clock();

	const UEntityContactSubsystem* Contacts = GetWorld() ? GetWorld()->GetSubsystem<UEntityContactSubsystem>() : nullptr;
	const APawn* ContactBody = MonsterTargeting::ContactBody(Enemy);
	const float EffMeleeTrigger = Contacts
		? Contacts->ComputeEnvelopeAwareHitReach(this, ContactBody ? ContactBody : Enemy, MeleeTriggerRange, 72.f)
		: MeleeTriggerRange;

	// Priority 1: Pounce Grab (CD 20s) — dramatic mid/long-range gap closer with unobstructed ballistic arc!
	if (Now >= NextPounceAt && Dist2D >= PounceMinRange && Dist2D <= PounceMaxRange && AbsZ <= 185.f)
	{
		FVector DummyVel;
		if (BuildPounceVelocity(Enemy, DummyVel))
		{
			OutAction = ESteleCantorAction::PounceWindup;
			return true;
		}
	}

	// Priority 2: Wide-Area Black-Crimson Liquid Spray Sweep (CD 8s) — mid-range area denial (220..820 cm)!
	if (Now >= NextWideSprayAt && Dist2D >= WideSprayMinRange && Dist2D <= WideSprayMaxRange && AbsZ <= 165.f)
	{
		OutAction = ESteleCantorAction::AbyssSpraySweep;
		return true;
	}

	// Priority 3: Normal Close-Range 2-Hit Combo (primary) / flanking single wide sweep!
	if (Now >= NextMeleeAt && Dist2D <= EffMeleeTrigger && AbsZ <= 145.f)
	{
		// Primarily unleash the signature Right->Left 2-Hit Combo; mix occasional single L/R sweep on 4th cadence!
		if ((MeleeMixCounter % 4) == 3)
		{
			const float SideDot = FVector::DotProduct(GetActorRightVector().GetSafeNormal2D(), Delta.GetSafeNormal2D());
			OutAction = (SideDot < -0.15f) ? ESteleCantorAction::WideSweepL : ESteleCantorAction::WideSweepR;
		}
		else
		{
			OutAction = ESteleCantorAction::WideCombo;
		}
		return true;
	}

	return false;
}

bool ASteleCantorLord::CanMonsterAttack(APawn* Candidate) const
{
	ESteleCantorAction Action;
	return SelectAttack(Candidate, Action);
}

bool ASteleCantorLord::TryStartMonsterAttack(APawn* Candidate)
{
	ESteleCantorAction Action;
	if (!SelectAttack(Candidate, Action)) return false;

	const FVector Heading = (SCCombat::TargetAim(Candidate) - GetActorLocation()).GetSafeNormal2D();
	if (!Heading.IsNearlyZero())
	{
		SetActorRotation(FRotator(0.f, Heading.Rotation().Yaw, 0.f));
	}

	Target = Candidate;
	AttackTarget = Candidate;
	const double Now = Clock();

	// Anti-stuck / anti-0CD iron rule: ALWAYS commit cooldown on attack ENTRY (never wait until end)!
	switch (Action)
	{
	case ESteleCantorAction::PounceWindup:
		NextPounceAt = Now + FMath::Max(1.f, PounceCooldownSeconds);
		EvadedPounceThisAttempt.Reset();
		PinnedVictim.Reset();
		PinSprayBurstsApplied = 0;
		Tags.AddUnique(SCCombat::ParryImmuneTag);
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			bSavedPounceOrient = Move->bOrientRotationToMovement;
			SavedPounceAirControl = Move->AirControl;
			bSavedPounceMovement = true;
			Move->bOrientRotationToMovement = false;
			Move->AirControl = 0.f;
		}
		break;

	case ESteleCantorAction::AbyssSpraySweep:
		NextWideSprayAt = Now + FMath::Max(1.f, WideSprayCooldownSeconds);
		break;

	case ESteleCantorAction::WideCombo:
	case ESteleCantorAction::WideSweepR:
	case ESteleCantorAction::WideSweepL:
		NextMeleeAt = Now + FMath::Max(0.8f, MeleeCooldownSeconds);
		++MeleeMixCounter;
		break;

	default:
		break;
	}

	Enter(Action);
	return true;
}

void ASteleCantorLord::StepActiveAttack(float FromAge, float ToAge, float DeltaSeconds)
{
	const uint16 StepSerial=Motion.Serial;
	const UAnimSequence* Clip = ClipForAction(Motion.Action);
	const float ClipLen = Clip ? FMath::Max(0.25f, Clip->GetPlayLength()) : 1.50f;

	switch (Motion.Action)
	{
	case ESteleCantorAction::WideCombo:
	{
		// Smooth tracking during windup and mid-combo pivot, plus envelope-clamped forward step (ZERO pass-through!)
		if (AttackTarget.IsValid() && (ToAge < 0.48f || (ToAge > 0.78f && ToAge < 1.08f)))
		{
			const FVector ToT = (AttackTarget->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
			if (!ToT.IsNearlyZero())
			{
				SetActorRotation(FRotator(0.f, FMath::FixedTurn(GetActorRotation().Yaw, ToT.Rotation().Yaw, 260.f * DeltaSeconds), 0.f));
			}
			// Forward stride step during strikes clamped cleanly against player envelope
			if (ToAge > 0.25f && ToAge < 1.15f)
			{
				float StepCm = 85.f * DeltaSeconds;
				if (const UEntityContactSubsystem* Contacts = GetWorld() ? GetWorld()->GetSubsystem<UEntityContactSubsystem>() : nullptr)
				{
					StepCm = Contacts->ClampMeleeLungeDelta(this, AttackTarget.Get(), GetActorForwardVector().GetSafeNormal2D(), StepCm, 18.f);
				}
				if (StepCm > 0.1f)
				{
					AddActorWorldOffset(GetActorForwardVector().GetSafeNormal2D() * StepCm, true);
				}
			}
		}
		MonsterMeleeSpacing::Beat(this, AttackTarget.Get(), FromAge, ToAge, SCCombat::ComboHit1Time, MonsterMeleeSpacing::EStep::Assist);
		if (Motion.Serial!=StepSerial || IsMonsterDead()) return;
		if (!bHit1Consumed && ToAge >= SCCombat::ComboHit1Time)
		{
			bHit1Consumed = true;
			MeleeHitSet.Reset();
			ExecuteMeleeArcHit(MeleeHit1Reach, 0.21f, MeleeHit1Multiplier, 115.f, false);
			if (Motion.Serial!=StepSerial || IsMonsterDead()) return;
		}
		// On a long frame, resolve the first contact before spending any
		// return travel. A parried strike cannot move or hit a second time.
		constexpr float ReturnStart=SCCombat::ComboHit1Time+.04f;
		MonsterMeleeSpacing::WindupStep(this, AttackTarget.Get(), FromAge-ReturnStart, ToAge-ReturnStart,
			SCCombat::ComboHit2Time-ReturnStart-.055f, MeleeTriggerRange-30.f, 100.f, 0.f, 18.f);
		if (Motion.Serial!=StepSerial || IsMonsterDead()) return;
		if (!bHit2Consumed && ToAge >= SCCombat::ComboHit2Time)
		{
			bHit2Consumed = true;
			MeleeHitSet.Reset();
			ExecuteMeleeArcHit(MeleeHit2Reach, 0.14f, MeleeHit2Multiplier, 210.f, true);
			if (Motion.Serial!=StepSerial || IsMonsterDead()) return;
		}
		if (ToAge >= ClipLen)
		{
			Enter(ESteleCantorAction::Idle);
		}
		break;
	}

	case ESteleCantorAction::WideSweepR:
	case ESteleCantorAction::WideSweepL:
	{
		if (AttackTarget.IsValid() && ToAge < 0.46f)
		{
			const FVector ToT = (AttackTarget->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
			if (!ToT.IsNearlyZero())
			{
				SetActorRotation(FRotator(0.f, FMath::FixedTurn(GetActorRotation().Yaw, ToT.Rotation().Yaw, 260.f * DeltaSeconds), 0.f));
			}
		}
		MonsterMeleeSpacing::Beat(this, AttackTarget.Get(), FromAge, ToAge, SCCombat::SingleSweepHitTime, MonsterMeleeSpacing::EStep::Heavy);
		if (Motion.Serial!=StepSerial || IsMonsterDead()) return;
		if (!bHit1Consumed && ToAge >= SCCombat::SingleSweepHitTime)
		{
			bHit1Consumed = true;
			MeleeHitSet.Reset();
			ExecuteMeleeArcHit(MeleeHit1Reach + 12.f, 0.18f, 1.10f, 165.f, false);
			if (Motion.Serial!=StepSerial || IsMonsterDead()) return;
		}
		if (ToAge >= ClipLen)
		{
			Enter(ESteleCantorAction::Idle);
		}
		break;
	}

	case ESteleCantorAction::AbyssSpraySweep:
	{
		// Lock facing once self-pry telegraph completes (t=0.88s) so player can read & flank/hide behind steles!
		if (AttackTarget.IsValid() && ToAge < 0.78f)
		{
			const FVector ToT = (AttackTarget->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
			if (!ToT.IsNearlyZero())
			{
				const float NewYaw = FMath::FixedTurn(GetActorRotation().Yaw, ToT.Rotation().Yaw, 210.f * DeltaSeconds);
				SetActorRotation(FRotator(0.f, NewYaw, 0.f));
				Motion.Yaw = NewYaw;
			}
		}
		if (FromAge < 0.85f && ToAge >= 0.85f)
		{
			// Refresh radial stele/wall occlusion right before opening the 126-deg deluge!
			Motion.Yaw = GetActorRotation().Yaw;
			CaptureWideSprayLimits();
			ForceNetUpdate();
		}
		if (ToAge >= SCCombat::WideSprayStartTime && ToAge <= SCCombat::WideSprayEndTime)
		{
			StepWideSpraySweep(ToAge);
			if (Motion.Serial!=StepSerial || IsMonsterDead()) return;
		}
		if (ToAge >= ClipLen)
		{
			Enter(ESteleCantorAction::Idle);
		}
		break;
	}

	case ESteleCantorAction::PounceWindup:
	{
		const float WindupDur = ClipLen;
		// Smooth lead-prediction aim until 0.10s before takeoff (fair dodgeable window!)
		if (ToAge < FMath::Max(0.20f, WindupDur - 0.10f) && AttackTarget.IsValid())
		{
			const float Rem = FMath::Max(0.f, WindupDur - ToAge);
			const FVector AimPt = MonsterSpellAim::InterceptPoint2D(
				this, AttackTarget.Get(), GetActorLocation(), 1900.f, Rem, PounceMaxRange + 550.f, 520.f, 0.86f);
			const FVector ToAim = (AimPt - GetActorLocation()).GetSafeNormal2D();
			if (!ToAim.IsNearlyZero())
			{
				SetActorRotation(FMath::RInterpConstantTo(GetActorRotation(), FRotator(0.f, ToAim.Rotation().Yaw, 0.f), DeltaSeconds, 620.f));
			}
		}
		if (ToAge >= WindupDur)
		{
			FVector LaunchVel;
			if (!AttackTarget.IsValid() || !HasUnobstructedSight(AttackTarget.Get()) || !BuildPounceVelocity(AttackTarget.Get(), LaunchVel))
			{
				Enter(ESteleCantorAction::PounceWhiff);
				break;
			}
			SetActorRotation(FRotator(0.f, LaunchVel.Rotation().Yaw, 0.f));
			if (UEntityContactSubsystem* Contacts = GetWorld() ? GetWorld()->GetSubsystem<UEntityContactSubsystem>() : nullptr)
			{
				Contacts->AcquirePassthroughLease(this, TEXT("SteleCantorFlight"), ActivePounceFlightSeconds + 0.55f, /*bIgnoreAllPawns=*/true);
			}
			Enter(ESteleCantorAction::PounceFlight);
			UMonsterCharacterMovementComponent::GuardTravel(this, ActivePounceFlightSeconds+.4f, true);
			LaunchCharacter(LaunchVel, true, true);
		}
		break;
	}

	case ESteleCantorAction::PounceFlight:
	{
		if (ToAge >= 0.16f && TryCaptureVictimInPounce(GetActorLocation()))
		{
			break;
		}
		if (ToAge > FMath::Max(0.45f, ActivePounceFlightSeconds) + 0.72f)
		{
			if (UEntityContactSubsystem* Contacts = GetWorld() ? GetWorld()->GetSubsystem<UEntityContactSubsystem>() : nullptr)
			{
				Contacts->ReleasePassthroughLease(this, TEXT("SteleCantorFlight"));
			}
			Enter(ESteleCantorAction::PounceWhiff);
		}
		break;
	}

	case ESteleCantorAction::PouncePinSpray:
	{
		ACharacter* Victim = PinnedVictim.Get();
		const UFPSCombatHealthComponent* Vitals = IsValid(Victim) ? Victim->FindComponentByClass<UFPSCombatHealthComponent>() : nullptr;
		if (!IsValid(Victim) || Victim->IsActorBeingDestroyed() || (Vitals && Vitals->IsDead()))
		{
			StartPostPinBackstep();
			break;
		}
		UpdatePinAndSprayBursts(ToAge);
		if (Motion.Serial!=StepSerial || IsMonsterDead()) return;
		if (ToAge >= PouncePinDurationSeconds)
		{
			// Seamless transition directly into diagonal back-side vault-hop!
			StartPostPinBackstep();
		}
		break;
	}

	case ESteleCantorAction::PounceBackstep:
	{
		StepPostPinBackstep(ToAge, DeltaSeconds);
		if (Motion.Serial!=StepSerial || IsMonsterDead()) return;
		if (ToAge >= ClipLen)
		{
			CancelPounceState(true);
			NextMeleeAt = FMath::Max(NextMeleeAt, Clock() + 0.65);
			Enter(ESteleCantorAction::Idle);
			if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController())) AI->UpdateKnowledge();
		}
		break;
	}

	case ESteleCantorAction::PounceWhiff:
	{
		if (ToAge >= 0.85f)
		{
			CancelPounceState(true);
			NextMeleeAt = FMath::Max(NextMeleeAt, Clock() + 0.60);
			Enter(ESteleCantorAction::Idle);
			if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController())) AI->UpdateKnowledge();
		}
		break;
	}

	default:
		break;
	}
}

void ASteleCantorLord::ExecuteMeleeArcHit(float ReachCm, float MinDot, float DamageMultiplier, float KnockbackCm, bool bStrongKnockback)
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World) return;

	TArray<APawn*> Opponents;
	MonsterTargeting::GatherAreaOpponents(World, GetActorLocation(), ReachCm + 180.f, Opponents);
	const uint16 StrikeSerial = Motion.Serial;
	const bool bClaw = Motion.Action == ESteleCantorAction::WideSweepL ||
		(Motion.Action == ESteleCantorAction::WideCombo && bStrongKnockback);
	bool bSounded = false;
	const UEntityContactSubsystem* Contacts = World->GetSubsystem<UEntityContactSubsystem>();
	const FVector BossLoc = GetActorLocation();
	const FVector BossFwd = GetActorForwardVector().GetSafeNormal2D();

	for (APawn* Victim : Opponents)
	{
		if (!IsValid(Victim) || MeleeHitSet.Contains(Victim)) continue;
		const APawn* Body = MonsterTargeting::ContactBody(Victim);
		const AActor* Measure = Body ? static_cast<const AActor*>(Body) : static_cast<const AActor*>(Victim);
		const FVector Delta = Measure->GetActorLocation() - BossLoc;
		if (FMath::Abs(Delta.Z) > 155.f) continue;

		const float EffReach = Contacts
			? Contacts->ComputeEnvelopeAwareHitReach(this, Measure, ReachCm, bStrongKnockback ? 102.f : 86.f)
			: ReachCm;
		if (Delta.Size2D() > EffReach) continue;

		const FVector Dir2D = Delta.GetSafeNormal2D();
		if (!Dir2D.IsNearlyZero() && FVector::DotProduct(BossFwd, Dir2D) < MinDot) continue;
		if (!HasUnobstructedSight(Victim)) continue;

		MeleeHitSet.Add(Victim);
		const auto* Vitals = Victim->FindComponentByClass<UFPSCombatHealthComponent>();
		const float Before = Vitals ? Vitals->Health : 0.f;
		const FVector Contact = Measure->GetActorLocation() + FVector(0.f, 0.f, 32.f) - Dir2D * 20.f;
		const float RawDmg = FMath::Max(0.f, PhysicalAttack * DamageMultiplier);
		const float Applied = UGameplayStatics::ApplyDamage(
			Victim, RawDmg, GetController(), this, UEnemyMeleeDamage::StaticClass());
		// Each call is one sweep. Parry can change Motion inside ApplyDamage.
		if (Motion.Serial!=StrikeSerial || IsMonsterDead() || IsActorBeingDestroyed()) return;
		if (!IsValid(Victim)) continue;
		if (!bSounded && (IsValid(Vitals) ? Vitals->Health < Before : Applied > 0.f))
		{
			bSounded = true;
			NotifyCantorContact(Contact, bClaw);
		}
		if (Applied > 0.f && bStrongKnockback && KnockbackCm > 10.f)
		{
			if (ACharacter* VicChar = Cast<ACharacter>(Victim))
			{
				VicChar->LaunchCharacter(Dir2D * (KnockbackCm * 2.2f) + FVector(0.f, 0.f, 165.f), true, false);
			}
		}
	}
}

void ASteleCantorLord::CaptureWideSprayLimits()
{
	UWorld* World = GetWorld();
	Motion.Limits.Reset();
	if (!World) return;

	FCollisionQueryParams Q(SCENE_QUERY_STAT(SteleCantorSprayLimits), false, this);
	TArray<APawn*> Nearby;
	MonsterTargeting::GatherAreaOpponents(World, GetActorLocation(), WideSprayMaxRange + 180.f, Nearby);
	for (APawn* P : Nearby)
	{
		Q.AddIgnoredActor(P);
		if (const APawn* Body = MonsterTargeting::ContactBody(P)) Q.AddIgnoredActor(Body);
	}

	const FVector Origin(Motion.Origin);
	const FVector Start = Origin + FVector(0.f, 0.f, 185.f);
	const float MaxTrace = WideSprayMaxRange + 40.f;
	for (int32 i = 0; i < 37; ++i)
	{
		const FVector Dir = FRotator(0.f, Motion.Yaw + (i - 18) * 5.f, 0.f).Vector();
		FHitResult Hit;
		const bool bBlocked = RangedAttackQuery::LineTraceSingle(World, this, Hit, Start, Start + Dir * MaxTrace, ECC_Visibility, Q);
		const float Reach = bBlocked ? FMath::Max(25.f, Hit.Distance - 6.f) : MaxTrace;
		Motion.Limits.Add(static_cast<uint16>(FMath::Clamp(FMath::RoundToInt(Reach), 1, 65000)));
	}
}

void ASteleCantorLord::StepWideSpraySweep(float ToAge)
{
	const uint16 SpraySerial=Motion.Serial;
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World) return;

	const float U = FMath::Clamp((ToAge - SCCombat::WideSprayStartTime) / (SCCombat::WideSprayEndTime - SCCombat::WideSprayStartTime), 0.f, 1.f);
	const float CurLocalAzDeg = FMath::Lerp(SCCombat::WideSprayAzStart, SCCombat::WideSprayAzEnd, SCCombat::SmoothStep(U));
	const float BeamWorldYaw = Motion.Yaw + CurLocalAzDeg;
	const FVector BeamDir = FRotator(0.f, BeamWorldYaw, 0.f).Vector().GetSafeNormal2D();
	const FVector MouthOrigin = FVector(Motion.Origin) + FVector(0.f, 0.f, 195.f);
	const double Now = Clock();

	TArray<APawn*> Opponents;
	MonsterTargeting::GatherAreaOpponents(World, GetActorLocation(), WideSprayMaxRange + 90.f, Opponents);

	for (APawn* Victim : Opponents)
	{
		if (!IsValid(Victim) || Victim->ActorHasTag(TEXT("VillageDefense"))) continue;
		const double* LastTick = SprayLastTickByVictim.Find(Victim);
		if (LastTick && (Now - *LastTick) < WideSprayTickInterval) continue;

		const UFPSCombatHealthComponent* Vitals = Victim->FindComponentByClass<UFPSCombatHealthComponent>();
		if (Vitals && (Vitals->IsDead() || Vitals->IsInvulnerable())) continue;
		if (const AFPSGAMECharacter* FPSVic = Cast<AFPSGAMECharacter>(Victim); FPSVic && FPSVic->IsDodging()) continue;

		const FVector VicLoc = SCCombat::TargetAim(Victim);
		const FVector Delta = VicLoc - GetActorLocation();
		const float Dist2D = Delta.Size2D();
		if (Dist2D > WideSprayMaxRange || FMath::Abs(Delta.Z) > 165.f) continue;

		const FVector ToVic2D = Delta.GetSafeNormal2D();
		if (!ToVic2D.IsNearlyZero())
		{
			const float CosTol = FMath::Cos(FMath::DegreesToRadians(SCCombat::WideSprayHalfCone));
			if (FVector::DotProduct(BeamDir, ToVic2D) < CosTol) continue;
		}

		// Fair pillar/stele cover via MagicOcclusion::TraceBlocker (hiding behind WhisperGarden steles blocks fluid!)
		FHitResult OccHit;
		FCollisionQueryParams OccParams(SCENE_QUERY_STAT(SteleCantorWideSprayLOS), false, this);
		OccParams.AddIgnoredActor(Victim);
		if (MagicOcclusion::TraceBlocker(World, MouthOrigin, VicLoc, OccParams, OccHit, this))
		{
			continue;
		}

		SprayLastTickByVictim.Add(Victim, Now);
		ApplyAbyssMagicAndSanityDamage(Victim, MagicAttack * WideSprayTickMagicMultiplier, WideSprayTickSanityDrain);
		if (Motion.Serial!=SpraySerial || IsMonsterDead()) return;
	}
}

void ASteleCantorLord::ApplyAbyssMagicAndSanityDamage(AActor* Victim, float RawMagicDamage, float SanityDrain)
{
	if (!HasAuthority() || !IsValid(Victim)) return;

	// Exact SymbioticHeartGrabComponent formula: Magic Defense + MagicVulnerabilityMultiplier + UCombatDirectDamage + ApplySanityDamage!
	const float ClampedRaw = FMath::Max(0.f, RawMagicDamage);
	float FinalMagicDmg = ClampedRaw;
	if (const APawn* AsPawn = Cast<APawn>(Victim))
	{
		if (const UColdSteelStatusModel* Model = ColdSteelAuthority::ForPawn(AsPawn))
		{
			const double MDef = Model->Derived(TEXT("mdef"));
			FinalMagicDmg = static_cast<float>(CoreCombatFormula::Defense(ClampedRaw, MDef, /*bMagic=*/true));
		}
	}
	if (const UCombatStatusFormula* Status = Victim->FindComponentByClass<UCombatStatusFormula>())
	{
		FinalMagicDmg *= Status->MagicVulnerabilityMultiplier();
	}
	FinalMagicDmg = FMath::Max(1.f, FMath::RoundToFloat(FinalMagicDmg));

	UGameplayStatics::ApplyDamage(
		Victim, FinalMagicDmg, GetController(), this, UCombatDirectDamage::StaticClass());

	if (IsValid(Victim) && SanityDrain > 0.f)
	{
		if (UFPSSurvivalComponent* Survival = Victim->FindComponentByClass<UFPSSurvivalComponent>())
		{
			Survival->ApplySanityDamage(SanityDrain, 1.f);
			Victim->ForceNetUpdate();
		}
	}
}

bool ASteleCantorLord::BuildPounceVelocity(APawn* Victim, FVector& OutVelocity) const
{
	if (!IsValid(Victim) || !GetWorld()) return false;
	OutVelocity = FVector::ZeroVector;

	const FVector Start = GetActorLocation();
	const FVector TargetPos = Victim->GetActorLocation();
	const FVector RawOffset = TargetPos - Start;
	const float Dist2D = RawOffset.Size2D();
	const bool bTakingOff = (Motion.Action == ESteleCantorAction::PounceWindup && AttackTarget.Get() == Victim);
	const float EffMin = bTakingOff ? FMath::Min(PounceMinRange, 140.f) : PounceMinRange;
	const float MaxTravel = PounceMaxRange + 650.f;
	if (Dist2D < EffMin || Dist2D > (bTakingOff ? MaxTravel : PounceMaxRange) || FMath::Abs(RawOffset.Z) > 190.f)
	{
		return false;
	}

	const UCapsuleComponent* Capsule = GetCapsuleComponent();
	const UCharacterMovementComponent* Move = GetCharacterMovement();
	if (!Capsule || !Move) return false;
	const float HalfH = Capsule->GetScaledCapsuleHalfHeight();
	const float Gravity = Move->GetGravityZ();

	const float EstFlightSec = FMath::Clamp(Dist2D / 1850.f, 0.48f, 0.78f);
	const FVector PredictedFull = MonsterSpellAim::PredictTargetPosition(
		this, Victim, EstFlightSec + 0.04f, /*MaxLeadDistance=*/580.f, /*LeadStrength=*/0.86f);
	const FVector LeadDelta = PredictedFull - TargetPos;

	FCollisionQueryParams Query(SCENE_QUERY_STAT(SteleCantorPounceArc), false, this);
	Query.AddIgnoredActor(Victim);
	const FCollisionShape Shape = FCollisionShape::MakeCapsule(Capsule->GetScaledCapsuleRadius(), FMath::Max(10.f, HalfH - 2.f));
	const FCollisionResponseParams Response(Capsule->GetCollisionResponseToChannels());

	static constexpr float LeadScales[] = { 1.0f, 0.65f, 0.25f };
	const int32 NumCand = (LeadDelta.SizeSquared2D() > 16.f) ? UE_ARRAY_COUNT(LeadScales) : 1;

	for (int32 CIdx = 0; CIdx < NumCand; ++CIdx)
	{
		const FVector Aim = TargetPos + LeadDelta * LeadScales[CIdx];
		FVector Planar = Aim - Start;
		Planar.Z = 0.f;
		const float StandOff = FMath::Min(150.f, 75.f + .65f * PounceCaptureRadiusCm);
		if (Planar.Size() <= StandOff) continue;
		FVector Landing = Aim - Planar.GetSafeNormal() * StandOff;

		FVector Travel = (Landing - Start);
		Travel.Z = 0.f;
		Travel = Travel.GetClampedToMaxSize(MaxTravel);
		Landing.X = Start.X + Travel.X;
		Landing.Y = Start.Y + Travel.Y;

		FHitResult Floor;
		if (!GetWorld()->LineTraceSingleByChannel(Floor, Landing + FVector(0.f, 0.f, 180.f), Landing - FVector(0.f, 0.f, 380.f), ECC_Visibility, Query)
			|| !Move->IsWalkable(Floor))
		{
			continue;
		}
		Landing = Floor.ImpactPoint + FVector(0.f, 0.f, HalfH + 2.f);
		if (FMath::Abs(Landing.Z - Start.Z) > 210.f) continue;

		const float ActualFlight = FMath::Clamp(FVector::Dist2D(Start, Landing) / 1850.f, 0.48f, 0.78f);
		const FVector CandidateVel = (Landing - Start) / ActualFlight - FVector(0.f, 0.f, 0.5f * Gravity * ActualFlight);

		FVector Prev = Start;
		bool bClear = true;
		for (int32 Step = 1; Step <= 16; ++Step)
		{
			const float T = ActualFlight * Step / 16.f;
			const FVector Next = Start + CandidateVel * T + FVector(0.f, 0.f, 0.5f * Gravity * T * T);
			FHitResult Hit;
			if (Step < 15 && GetWorld()->SweepSingleByChannel(Hit, Prev, Next, FQuat::Identity, Capsule->GetCollisionObjectType(), Shape, Query, Response))
			{
				bClear = false;
				break;
			}
			Prev = Next;
		}
		if (bClear)
		{
			const_cast<ASteleCantorLord*>(this)->ActivePounceFlightSeconds = ActualFlight;
			OutVelocity = CandidateVel;
			return true;
		}
	}
	return false;
}

void ASteleCantorLord::Landed(const FHitResult& Hit)
{
	if (HasAuthority() && Motion.Action == ESteleCantorAction::PounceFlight)
	{
		ACharacter::Landed(Hit);
		if (UEntityContactSubsystem* Contacts = GetWorld() ? GetWorld()->GetSubsystem<UEntityContactSubsystem>() : nullptr)
		{
			Contacts->ReleasePassthroughLease(this, TEXT("SteleCantorFlight"));
		}
		if (!TryCaptureVictimInPounce(GetActorLocation()))
		{
			if (UCharacterMovementComponent* Move = GetCharacterMovement()) Move->StopMovementImmediately();
			Enter(ESteleCantorAction::PounceWhiff);
		}
		// A successful capture owns the contact sound instead. Never count both.
		NotifyCantorLanding(Hit.ImpactPoint);
		return;
	}
	// A timeout or failed grab can enter Whiff before real ground contact.
	if (HasAuthority() && bAwaitPounceLanding) NotifyCantorLanding(Hit.ImpactPoint);
	Super::Landed(Hit);
}

bool ASteleCantorLord::TryCaptureVictimInPounce(const FVector& Center)
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World || Motion.Action != ESteleCantorAction::PounceFlight) return false;

	const FVector BossFwd = GetActorForwardVector().GetSafeNormal2D();
	const FVector SnatchCenter = Center + BossFwd * 75.f;

	auto TryLatch = [&](APawn* Candidate) -> bool
	{
		ACharacter* Victim = Cast<ACharacter>(Candidate);
		if (!IsValid(Victim) || Victim == this || !MonsterTargeting::IsOpponentPawn(Victim)) return false;
		if (Victim->ActorHasTag(TEXT("VillageDefense"))) return false;
		if (USymbioticHeartGrabVictimComponent::IsGrabbed(Victim)) return false;
		if (const UPlayerKnockdownComponent* KD = UPlayerKnockdownComponent::Find(Victim); KD && KD->IsPinned()) return false;
		if (EvadedPounceThisAttempt.Contains(Victim)) return false;

		const FVector VicLoc = Victim->GetActorLocation();
		const FVector ToVic = (VicLoc - Center).GetSafeNormal2D();
		if (!ToVic.IsNearlyZero() && FVector::DotProduct(BossFwd, ToVic) < 0.18f) return false;
		if (FVector::Dist2D(VicLoc, SnatchCenter) > PounceCaptureRadiusCm || FMath::Abs(VicLoc.Z - Center.Z) > 155.f) return false;

		// Chest + waist LOS check via MagicOcclusion (cannot pounce-grab through steles/pillars!)
		FHitResult LosHit;
		FCollisionQueryParams LosParams(SCENE_QUERY_STAT(SteleCantorPounceLOS), false, this);
		LosParams.AddIgnoredActor(Victim);
		const float BossHH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 124.f;
		const float VicHH = Victim->GetCapsuleComponent() ? Victim->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 88.f;
		if (MagicOcclusion::TraceBlocker(World, Center + FVector(0.f, 0.f, 18.f), VicLoc + FVector(0.f, 0.f, 15.f), LosParams, LosHit, this)
			|| MagicOcclusion::TraceBlocker(World, FVector(Center.X, Center.Y, Center.Z - BossHH + 50.f), FVector(VicLoc.X, VicLoc.Y, VicLoc.Z - VicHH + 45.f), LosParams, LosHit, this))
		{
			return false;
		}

		const UFPSCombatHealthComponent* Vitals = Victim->FindComponentByClass<UFPSCombatHealthComponent>();
		const AFPSGAMECharacter* FPSVic = Cast<AFPSGAMECharacter>(Victim);
		if (Vitals && Vitals->IsDead()) return false;

		const bool bEvadedByDodge = (Vitals && Vitals->IsInvulnerable()) || (FPSVic && FPSVic->IsDodging());
		if (bEvadedByDodge || CombatControl::IsImmune(Victim))
		{
			if (bEvadedByDodge) EvadedPounceThisAttempt.Add(Victim);
			return false;
		}

		BeginPinOnVictim(Victim);
		return true;
	};

	if (TryLatch(AttackTarget.Get())) return true;
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		if (APlayerController* PC = It->Get())
		{
			if (APawn* P = PC->GetPawn(); P && P != AttackTarget.Get() && TryLatch(P)) return true;
		}
	}
	return false;
}

void ASteleCantorLord::BeginPinOnVictim(ACharacter* Victim)
{
	if (!HasAuthority() || !IsValid(Victim)) return;

	if (UCharacterMovementComponent* Move = GetCharacterMovement()) Move->StopMovementImmediately();
	PinnedVictim = Victim;
	PinSprayBurstsApplied = 0;

	// Align victim facing Boss so lying head (-VictimFwd * 72 cm) gazes straight up into crouched SteleCantor's split skull!
	const FVector ToBoss = (GetActorLocation() - Victim->GetActorLocation()).GetSafeNormal2D();
	if (!ToBoss.IsNearlyZero())
	{
		const FRotator VicRot(0.f, ToBoss.Rotation().Yaw, 0.f);
		Victim->SetActorRotation(VicRot);
		if (Victim->IsLocallyControlled())
		{
			if (APlayerController* PC = Cast<APlayerController>(Victim->GetController()))
			{
				FRotator Look = PC->GetControlRotation();
				Look.Yaw = VicRot.Yaw;
				PC->SetControlRotation(Look);
			}
		}
	}

	if (UPlayerKnockdownComponent* KD = UPlayerKnockdownComponent::GetOrCreate(Victim))
	{
		if (!KD->BeginPinnedKnockdown(this, PouncePinDurationSeconds, SCCombat::PinCaptorAimOffsetLocal))
		{
			const uint16 FailedPinSerial=Motion.Serial;
			ApplyAbyssMagicAndSanityDamage(Victim, MagicAttack * PounceSprayBurstMagicMultiplier, PounceSprayBurstSanityDrain);
			if (Motion.Serial!=FailedPinSerial || IsMonsterDead()) return;
			PinnedVictim.Reset();
			Enter(ESteleCantorAction::PounceWhiff);
			return;
		}
	}

	MoveIgnoreActorAdd(Victim);
	Victim->MoveIgnoreActorAdd(this);
	if (UEntityContactSubsystem* Contacts = GetWorld() ? GetWorld()->GetSubsystem<UEntityContactSubsystem>() : nullptr)
	{
		Contacts->ReleasePassthroughLease(this, TEXT("SteleCantorFlight"));
		Contacts->AcquirePassthroughLease(this, TEXT("SteleCantorPin"), PouncePinDurationSeconds + 1.5f, /*bIgnoreAllPawns=*/false, Victim);
	}
	bPounceCollisionIgnored = true;

	if (APlayerController* PC = Cast<APlayerController>(Victim->GetController()))
	{
		PC->ClientStartCameraShake(UMutant3PounceCameraShake::StaticClass(), 0.28f);
	}

	// Exact 112 cm boss pin standoff paired 1:1 with A_SC_Pounce_PinSpray + SC_AbyssSpray_DNW2!
	const FVector VicFwd = Victim->GetActorForwardVector().GetSafeNormal2D();
	const float VicHH = Victim->GetCapsuleComponent() ? Victim->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 88.f;
	const float BossHH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 124.f;
	const float FloorZ = Victim->GetActorLocation().Z - VicHH;
	const FVector DesiredPos(
		Victim->GetActorLocation().X + VicFwd.X * 112.f,
		Victim->GetActorLocation().Y + VicFwd.Y * 112.f,
		FloorZ + BossHH + 2.f);
	SetActorLocationAndRotation(DesiredPos, FRotator(0.f, (-VicFwd).Rotation().Yaw, 0.f), /*bSweep=*/true);

	Enter(ESteleCantorAction::PouncePinSpray);
}

void ASteleCantorLord::UpdatePinAndSprayBursts(float PinElapsed)
{
	const uint16 PinSerial=Motion.Serial;
	ACharacter* Victim = PinnedVictim.Get();
	if (!IsValid(Victim)) return;

	if (UCharacterMovementComponent* Move = GetCharacterMovement()) Move->Velocity = FVector::ZeroVector;
	const FVector VicChest = Victim->GetActorLocation() - Victim->GetActorForwardVector().GetSafeNormal2D() * 42.f;
	const FVector ToChest = (VicChest - GetActorLocation()).GetSafeNormal2D();
	if (!ToChest.IsNearlyZero())
	{
		SetActorRotation(FRotator(0.f, ToChest.Rotation().Yaw, 0.f));
	}

	while (PinSprayBurstsApplied < SCCombat::PinSprayBurstCount && PinElapsed >= SCCombat::PinSprayBurstTimes[PinSprayBurstsApplied])
	{
		++PinSprayBurstsApplied;
		if (APlayerController* PC = Cast<APlayerController>(Victim->GetController()))
		{
			PC->ClientStartCameraShake(UMutant3PounceCameraShake::StaticClass(), 0.16f);
		}
		ApplyAbyssMagicAndSanityDamage(Victim, MagicAttack * PounceSprayBurstMagicMultiplier, PounceSprayBurstSanityDrain);
		if (Motion.Serial!=PinSerial || IsMonsterDead() || !IsValid(Victim) || PinnedVictim.Get()!=Victim) return;
		if (const UFPSCombatHealthComponent* Vitals = Victim->FindComponentByClass<UFPSCombatHealthComponent>(); Vitals && Vitals->IsDead())
		{
			return;
		}
	}
}

void ASteleCantorLord::ReleasePinnedVictim()
{
	ACharacter* Victim = PinnedVictim.Get();
	if (IsValid(Victim))
	{
		if (bPounceCollisionIgnored)
		{
			MoveIgnoreActorRemove(Victim);
			Victim->MoveIgnoreActorRemove(this);
		}
		if (HasAuthority())
		{
			if (UPlayerKnockdownComponent* KD = UPlayerKnockdownComponent::Find(Victim))
			{
				KD->EndPinnedKnockdown(this);
			}
		}
	}
	if (UEntityContactSubsystem* Contacts = GetWorld() ? GetWorld()->GetSubsystem<UEntityContactSubsystem>() : nullptr)
	{
		Contacts->ReleasePassthroughLease(this, TEXT("SteleCantorPin"));
		Contacts->ReleasePassthroughLease(this, TEXT("SteleCantorFlight"));
	}
	bPounceCollisionIgnored = false;
	PinnedVictim.Reset();
}

int8 ASteleCantorLord::ChooseClearBackstepSide(const FVector& BackDir, const FVector& RightDir) const
{
	UWorld* World = GetWorld();
	const UCapsuleComponent* Cap = GetCapsuleComponent();
	if (!World || !Cap) return 1;

	const FVector Start = GetActorLocation() + FVector(0.f, 0.f, 12.f);
	const FCollisionShape Shape = FCollisionShape::MakeCapsule(Cap->GetScaledCapsuleRadius(), FMath::Max(10.f, Cap->GetScaledCapsuleHalfHeight() - 16.f));
	FCollisionQueryParams Q(SCENE_QUERY_STAT(SteleCantorBackstepClear), false, this);
	if (PinnedVictim.IsValid()) Q.AddIgnoredActor(PinnedVictim.Get());

	auto MeasureSide = [&](float Sign) -> float
	{
		const FVector Delta = BackDir * BackstepBackwardDistanceCm + RightDir * (Sign * BackstepLateralDistanceCm);
		FHitResult Hit;
		if (World->SweepSingleByChannel(Hit, Start, Start + Delta, FQuat::Identity, ECC_WorldStatic, Shape, Q))
		{
			return Hit.Distance;
		}
		return Delta.Size();
	};
	return (MeasureSide(+1.f) >= MeasureSide(-1.f) - 25.f) ? 1 : -1;
}

void ASteleCantorLord::StartPostPinBackstep()
{
	// Capture clean facing toward victim BEFORE releasing pin, then vault diagonally back-sideways!
	BackstepLookDir = GetActorForwardVector().GetSafeNormal2D();
	if (BackstepLookDir.IsNearlyZero()) BackstepLookDir = FVector::ForwardVector;
	const FVector BackDir = -BackstepLookDir;
	const FVector RightDir = FVector::CrossProduct(FVector::UpVector, BackstepLookDir).GetSafeNormal2D();
	const int8 SideSign = ChooseClearBackstepSide(BackDir, RightDir);

	ReleasePinnedVictim();

	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->StopMovementImmediately();
		Move->bOrientRotationToMovement = false;
	}

	BackstepOriginWorld = GetActorLocation();
	BackstepDeltaWorld = BackDir * BackstepBackwardDistanceCm + RightDir * (float(SideSign) * BackstepLateralDistanceCm);
	BackstepProgressApplied = 0.f;

	Enter(ESteleCantorAction::PounceBackstep, SideSign);
}

void ASteleCantorLord::StepPostPinBackstep(float ToAge, float DeltaSeconds)
{
	if (!HasAuthority()) return;

	// Keep eyes eerily locked on the rising victim throughout the diagonal back-side vault!
	SetActorRotation(FRotator(0.f, BackstepLookDir.Rotation().Yaw, 0.f));

	if (ToAge < SCCombat::BackstepMoveStart) return;
	const float TargetU = SCCombat::SmoothStep((ToAge - SCCombat::BackstepMoveStart) / (SCCombat::BackstepMoveEnd - SCCombat::BackstepMoveStart));
	const float StepU = FMath::Max(0.f, TargetU - BackstepProgressApplied);
	if (StepU <= UE_SMALL_NUMBER) return;
	BackstepProgressApplied = TargetU;

	const FVector StepDelta = BackstepDeltaWorld * StepU;
	// Cliff / ledge guard: verify walkable floor ahead of the step before committing swept offset!
	if (UWorld* World = GetWorld())
	{
		const UCapsuleComponent* Cap = GetCapsuleComponent();
		const float HalfH = Cap ? Cap->GetScaledCapsuleHalfHeight() : 124.f;
		const FVector ProbeStart = GetActorLocation() + StepDelta + FVector(0.f, 0.f, 45.f);
		FHitResult FloorHit;
		FCollisionQueryParams FQ(SCENE_QUERY_STAT(SteleCantorBackstepFloor), false, this);
		if (World->LineTraceSingleByChannel(FloorHit, ProbeStart, ProbeStart - FVector(0.f, 0.f, HalfH + 140.f), ECC_WorldStatic, FQ))
		{
			FHitResult SweepHit;
			AddActorWorldOffset(StepDelta, /*bSweep=*/true, &SweepHit);
		}
	}
}

void ASteleCantorLord::CancelPounceState(bool bReleaseVictim)
{
	if (bReleaseVictim)
	{
		ReleasePinnedVictim();
	}
	Tags.Remove(SCCombat::ParryImmuneTag);
	EvadedPounceThisAttempt.Reset();
	PinSprayBurstsApplied = 0;
	if (bSavedPounceMovement)
	{
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			Move->bOrientRotationToMovement = bSavedPounceOrient;
			Move->AirControl = SavedPounceAirControl;
		}
		bSavedPounceMovement = false;
	}
}
