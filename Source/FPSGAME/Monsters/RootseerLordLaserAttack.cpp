#include "RootseerLordMonster.h"

#include "MonsterAIController.h"
#include "MonsterCombatComponent.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "RootseerLordAnimInstance.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Skills/MagicOcclusion.h"
#include "Components/AudioComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Sound/SoundBase.h"

namespace RootseerLaserAssets
{
constexpr TCHAR VoidLaserMatPath[]   = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_VoidLaser.M_RootseerLord_VoidLaser");
constexpr TCHAR VoidOrbMatPath[]     = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_VoidOrb.M_RootseerLord_VoidOrb");
constexpr TCHAR VoidTendrilMatPath[] = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_VoidTendril.M_RootseerLord_VoidTendril");
constexpr TCHAR RuptureRingMatPath[] = TEXT("/Game/Monsters/RootseerLord/Materials/M_RootseerLord_RuptureFX.M_RootseerLord_RuptureFX");
constexpr TCHAR ImpactRingMeshPath[] = TEXT("/Game/Monsters/RootseerLord/VFX/SM_RootseerLord_ImpactRing.SM_RootseerLord_ImpactRing");
constexpr TCHAR EnergyLineMeshPath[] = TEXT("/Game/Monsters/ScorchedFireMage/Meshes/SM_Pavel_EnergyLine.SM_Pavel_EnergyLine");
constexpr TCHAR CylinderMeshPath[]   = TEXT("/Engine/BasicShapes/Cylinder.Cylinder");
constexpr TCHAR SphereMeshPath[]     = TEXT("/Engine/BasicShapes/Sphere.Sphere");

constexpr TCHAR LaserAttackSndPath[] = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/GateAudioV10/SW_MCO_LaserAttack.SW_MCO_LaserAttack");
constexpr TCHAR LaserLoopSndPath[]   = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/GateAudioV10/SW_MCO_LaserLoop.SW_MCO_LaserLoop");
constexpr TCHAR LaserTailSndPath[]   = TEXT("/Game/Monsters/MineZombies/MagicCrystalObelisk/GateAudioV10/SW_MCO_LaserTail.SW_MCO_LaserTail");
constexpr float LaserLoopSeconds     = 4.0f; // Seamless mastered loop duration (5 x 0.8s hops)

constexpr int32 TotalStreamInstances = 96;
constexpr int32 ChargeBranchStreams  = 72; // Streams flowing directly from all 5 crown antlers -> eye_ball
constexpr int32 FireBranchStreams    = 32; // Ongoing branch-to-eye siphon streams during 3.0s fire
constexpr int32 FireHelixStreams     = 24; // Corkscrewing purple plasma arcs along laser shaft

static const TCHAR* CrownBranchTipBones[5] = {
	TEXT("branch_l_outer_02"),
	TEXT("branch_l_upper_02"),
	TEXT("branch_center_02"),
	TEXT("branch_r_upper_02"),
	TEXT("branch_r_outer_02"),
};

static const TCHAR* CrownBranchMidBones[5] = {
	TEXT("branch_l_outer_01"),
	TEXT("branch_l_upper_01"),
	TEXT("branch_center_01"),
	TEXT("branch_r_upper_01"),
	TEXT("branch_r_outer_01"),
};

// Deterministic fallback branch offsets in Actor space (+X forward, +Y right, +Z up) for Dedicated Server or bone miss
static const FVector FallbackBranchTipOffsets[5] = {
	FVector(-12.f, -124.f, 208.f),
	FVector(-20.f,  -48.f, 232.f),
	FVector( 16.f,    0.f, 236.f),
	FVector( 18.f,   48.f, 232.f),
	FVector(-14.f,  124.f, 208.f),
};
} // namespace RootseerLaserAssets

// ============================================================================
// Magic Eye World Coordinates & Authoritative Magic LoS Raycast
// ============================================================================

FVector ARootseerLordMonster::GetMagicEyeLocation() const
{
	if (GetNetMode() != NM_DedicatedServer && GetMesh() && GetMesh()->DoesSocketExist(TEXT("eye_ball")))
	{
		return GetMesh()->GetSocketLocation(TEXT("eye_ball"));
	}
	// Exact V2 +40% deterministic Magic Eye world center (drops -56 cm when rooted, orbits with UpperAimYaw!)
	const float EyeZ = bIsRootedTreeForm ? -6.f : 50.f;
	return GetActorLocation() + GetUpperAimForwardVector() * 28.f + FVector(0.f, 0.f, EyeZ);
}

FVector ARootseerLordMonster::GetMagicEyeMuzzleLocation() const
{
	const FVector EyeCenter = GetMagicEyeLocation();
	FVector Fwd = GetUpperAimForwardVector();
	if (LaserState.bActive && !FVector(LaserState.AimDir).IsNearlyZero())
	{
		Fwd = FVector(LaserState.AimDir).GetSafeNormal();
	}
	return EyeCenter + Fwd * 24.f;
}

FVector ARootseerLordMonster::TraceMagicBeam(const FVector& From, const FVector& To) const
{
	UWorld* World = GetWorld();
	if (!World) return To;

	FCollisionQueryParams Query(SCENE_QUERY_STAT(RootseerVoidLaserSight), true, this);
	// Ignore pawns during world-geometry clipping (fellow monsters never shield victims; victims are resolved via cylinder-capsule check)
	for (int32 Pass = 0; Pass < 24; ++Pass)
	{
		FHitResult Block;
		if (!MagicOcclusion::TraceBlocker(World, From, To, Query, Block, this))
		{
			return To;
		}
		if (!Cast<APawn>(Block.GetActor()))
		{
			return Block.ImpactPoint;
		}
		Query.AddIgnoredActor(Block.GetActor());
	}
	return From;
}

// ============================================================================
// Skill 1 Gating (60 Hz Cached) & Server State Machine
// (Unified IMonsterAIContract CanMonsterAttack/TryStartMonsterAttack in RootseerLordSporeDomain.cpp)
// ============================================================================

bool ARootseerLordMonster::CanCastLaserAttack(APawn* Candidate, double Now) const
{
	if (!HasAuthority() || IsMonsterDead() || IsMonsterControlled() || IsMonsterBusy())
	{
		return false;
	}
	if (!MonsterTargeting::IsLivingOpponent(Candidate))
	{
		return false;
	}
	if (Now < NextLaserReadyTime)
	{
		return false;
	}

	const APawn* Body = MonsterTargeting::ContactBody(Candidate);
	if (!Body) return false;

	const FVector Eye = GetMagicEyeLocation();
	const FVector VictimPt = Body->GetActorLocation();
	if (FMath::Abs(VictimPt.Z - GetActorLocation().Z) > GetMonsterVerticalTolerance() + 140.f)
	{
		return false;
	}
	if (FVector::DistSquared(Eye, VictimPt) > FMath::Square(LaserMaxRange))
	{
		return false;
	}

	// 80 ms per-target LoS cache avoids redundant 60 Hz raycasts in BT_Monster Pursue/Knowledge hot path
	if (CachedAttackTarget.Get() == Candidate && (Now - CachedAttackEvalTime) <= 0.08)
	{
		return bCachedAttackReady;
	}

	const bool bClearSight = TraceMagicBeam(Eye, VictimPt).Equals(VictimPt, 2.0);
	CachedAttackTarget = Candidate;
	CachedAttackEvalTime = Now;
	bCachedAttackReady = bClearSight;
	return bClearSight;
}

FVector ARootseerLordMonster::ComputeCoverSafeLeadPoint(
	const APawn* Target,
	const FVector& SightOrigin,
	float LeadSeconds,
	float MaxLeadCm,
	float LeadStrength) const
{
	if (!Target) return SightOrigin + GetActorForwardVector() * 500.f;
	const APawn* Body = MonsterTargeting::ContactBody(Target);
	const APawn* AimActor = Body ? Body : Target;
	const FVector BasePt = AimActor->GetActorLocation();
	const FVector FullLed = MonsterSpellAim::PredictTargetPosition(this, AimActor, LeadSeconds, MaxLeadCm, LeadStrength);
	const FVector LeadDelta = FullLed - BasePt;
	if (LeadDelta.IsNearlyZero(1.f))
	{
		return BasePt;
	}
	// Official 3-tier cover-safe lead fallback (1.0x -> 0.5x -> 0.0x) so beams never waste tracking into dungeon pillars!
	for (int32 Tier = 0; Tier < 3; ++Tier)
	{
		const float Scale = 1.f - 0.5f * float(Tier);
		const FVector Cand = BasePt + LeadDelta * Scale;
		if (Scale <= 0.01f || TraceMagicBeam(SightOrigin, Cand).Equals(Cand, 2.0))
		{
			return Cand;
		}
	}
	return BasePt;
}

bool ARootseerLordMonster::StartLaserAttackServer(APawn* Candidate, double Now)
{
	if (!HasAuthority() || !CanCastLaserAttack(Candidate, Now))
	{
		return false;
	}

	const FVector Eye = GetMagicEyeLocation();
	const FVector TargetPt = ComputeCoverSafeLeadPoint(Candidate, Eye, 0.45f, 320.f, 0.85f);
	const FVector InitialDir = (TargetPt - Eye).GetSafeNormal(UE_SMALL_NUMBER, GetUpperAimForwardVector());

	// Halt drifting motion cleanly before channeling
	if (!bIsRootedTreeForm)
	{
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			Move->StopMovementImmediately();
		}
		if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
		{
			AI->StopMovement();
		}
	}

	TrackedTarget = Candidate;
	ServerLaserAimDir = InitialDir;
	LastVisibleLaserAimPoint = TargetPt;
	bHasLastVisibleLaserAimPoint = true;
	LaserDamageTicksEmitted = 0;
	bHasCastLaserOnce = true;
	ActiveAttackKind = ERootseerLordAttackKind::VoidLaser;

	// Commit 10s cooldown IMMEDIATELY on windup entry (Phase 2 Rooted adds +1.0s laser duration -> 4.0s!)
	const float TotalCastSec = LaserChargeDuration + GetEffectiveLaserFireDuration() + LaserRecoverDuration;
	NextLaserReadyTime = Now + double(TotalCastSec + LaserCooldown);
	CachedAttackEvalTime = -100.0;

	++LaserState.Serial;
	LaserState.bActive = true;
	LaserState.bFiring = false;
	LaserState.StartServerTime = Now;
	LaserState.AimDir = InitialDir;
	LaserState.BeamEnd = Eye;

	SetState(ERootseerLordState::Attack);
	ForceNetUpdate();
	return true;
}

void ARootseerLordMonster::StopLaserAttackServer(double Now, bool bWasInterrupted)
{
	if (!HasAuthority()) return;
	const bool bWasActive = LaserState.bActive;
	LaserState.bActive = false;
	LaserState.bFiring = false;
	if (ActiveAttackKind == ERootseerLordAttackKind::VoidLaser)
	{
		ActiveAttackKind = ERootseerLordAttackKind::None;
	}
	bHasLastVisibleLaserAimPoint = false;
	LaserDamageTicksEmitted = 0;
	CachedAttackEvalTime = -100.0;

	if (bWasInterrupted && bWasActive)
	{
		// Keep a fair post-interrupt cooldown (never 0 CD) so players are rewarded for breaking the channel!
		NextLaserReadyTime = FMath::Max(NextLaserReadyTime, Now + double(FMath::Max(6.0f, LaserCooldown * 0.75f)));
	}
	if (bWasActive)
	{
		HideLaserVisualsLocal(!bWasInterrupted && !IsMonsterDead());
		ForceNetUpdate();
	}
}

void ARootseerLordMonster::TickLaserAttackServer(float DeltaSeconds)
{
	if (!HasAuthority()) return;
	const double Now = GetServerClockSeconds();

	if (!LaserState.bActive || IsMonsterDead() || IsMonsterControlled())
	{
		StopLaserAttackServer(Now, true);
		if (!IsMonsterDead() && State == ERootseerLordState::Attack)
		{
			SetState((TrackedTarget.IsValid() && !bIsRootedTreeForm) ? ERootseerLordState::DriftChase : ERootseerLordState::Idle);
		}
		return;
	}

	const float Age = FMath::Max(0.f, float(Now - LaserState.StartServerTime));
	const float EffectiveFireDur = GetEffectiveLaserFireDuration();
	const float FireEndAge = LaserChargeDuration + EffectiveFireDur;
	const float TotalAge = FireEndAge + LaserRecoverDuration;

	// Validate living target (if original victim died mid-beam, smoothly acquire another visible opponent in range!)
	APawn* Target = TrackedTarget.Get();
	if (!MonsterTargeting::IsLivingOpponent(Target))
	{
		TArray<APawn*> Opponents;
		MonsterTargeting::GatherAreaOpponents(GetWorld(), GetMagicEyeLocation(), LaserMaxRange, Opponents);
		APawn* Best = nullptr;
		double BestDistSq = FMath::Square(double(LaserMaxRange));
		const FVector EyeNow = GetMagicEyeLocation();
		for (APawn* Opp : Opponents)
		{
			if (!MonsterTargeting::IsLivingOpponent(Opp)) continue;
			const FVector Pt = MonsterTargeting::ContactBody(Opp)->GetActorLocation();
			const double D = FVector::DistSquared(EyeNow, Pt);
			if (D < BestDistSq && TraceMagicBeam(EyeNow, Pt).Equals(Pt, 2.0))
			{
				Best = Opp;
				BestDistSq = D;
			}
		}
		TrackedTarget = Best;
		Target = Best;
	}

	const bool bInCharge = (Age < LaserChargeDuration);
	const bool bInFire   = (Age >= LaserChargeDuration && Age < FireEndAge);

	// Track target with fair cover-respecting prediction (never wallhack-tracks behind solid dungeon pillars!)
	if ((bInCharge || bInFire) && IsValid(Target))
	{
		const APawn* Body = MonsterTargeting::ContactBody(Target);
		const FVector TargetCenter = Body ? Body->GetActorLocation() : Target->GetActorLocation();
		const FVector EyeNow = GetMagicEyeLocation();
		const bool bVisible = TraceMagicBeam(EyeNow, TargetCenter).Equals(TargetCenter, 2.0);
		FVector DesiredPoint = TargetCenter;
		if (bVisible)
		{
			// Unified project lead prediction (`MonsterSpellAim::PredictTargetPosition` + 3-tier 1.0x->0.5x->0.0x cover fallback):
			// Charge leads into ignition intercept (up to 320 cm); Fire sweeps smoothly ahead of strafing players (up to 210 cm)!
			const float LeadTime = bInCharge
				? FMath::Clamp(LaserChargeDuration - Age + 0.12f, 0.16f, 0.58f)
				: 0.24f;
			const float MaxLead = bInCharge ? 320.f : 210.f;
			const float LeadStr = bInCharge ? 0.85f : 0.82f;
			DesiredPoint = ComputeCoverSafeLeadPoint(Target, EyeNow, LeadTime, MaxLead, LeadStr);
			LastVisibleLaserAimPoint = DesiredPoint;
			bHasLastVisibleLaserAimPoint = true;
		}
		else if (bHasLastVisibleLaserAimPoint)
		{
			DesiredPoint = LastVisibleLaserAimPoint;
		}

		const FVector DesiredDir = (DesiredPoint - EyeNow).GetSafeNormal(UE_SMALL_NUMBER, ServerLaserAimDir);
		// Final 0.25s of Charge tightens tracking slightly so quick side-steps right before ignition are rewarded;
		// during 3.0s Fire, oppressive sweeping rate (44 deg/s) keeps pressure high while remaining dodgeable!
		const float TrackRate = bInCharge
			? ((Age > LaserChargeDuration - 0.25f) ? LaserChargeTurnRateDeg * 0.55f : LaserChargeTurnRateDeg)
			: LaserFireTrackRateDeg;

		ServerLaserAimDir = FMath::RInterpConstantTo(
			ServerLaserAimDir.Rotation(), DesiredDir.Rotation(), DeltaSeconds, TrackRate).Vector().GetSafeNormal();

		// Rotate floating trunk OR Phase 2 rooted upper canopy yaw smoothly along the beam plane!
		const float DesiredActorYaw = float(ServerLaserAimDir.Rotation().Yaw);
		const float BodyTurnRate = bInCharge ? (LaserChargeTurnRateDeg * 0.85f) : (LaserFireTrackRateDeg * 1.15f);
		ApplyUpperOrActorYawTurn(DesiredActorYaw, BodyTurnRate, DeltaSeconds);
	}

	LaserState.AimDir = ServerLaserAimDir;

	if (bInCharge)
	{
		LaserState.bFiring = false;
		LaserState.BeamEnd = GetMagicEyeMuzzleLocation();
		return;
	}

	if (bInFire)
	{
		const FVector From = GetMagicEyeMuzzleLocation();
		const FVector To = TraceMagicBeam(From, From + ServerLaserAimDir * LaserMaxRange);
		LaserState.BeamEnd = To;
		if (!LaserState.bFiring)
		{
			// Only flip bFiring true AFTER first valid traced BeamEnd is populated (persistent-magic-network rule!)
			LaserState.bFiring = true;
			ForceNetUpdate();
		}

		// Exact 0.25s damage cadence across 3.0s Phase 1 (12 pulses) or 4.0s Phase 2 Rooted (16 pulses)!
		const float FireElapsed = FMath::Clamp(Age - LaserChargeDuration, 0.f, EffectiveFireDur);
		const int32 MaxTicks = FMath::Max(1, FMath::RoundToInt(EffectiveFireDur / FMath::Max(0.05f, LaserTickInterval)));
		const int32 DueTicks = FMath::Min(MaxTicks, FMath::FloorToInt(FireElapsed / FMath::Max(0.05f, LaserTickInterval)) + 1);
		while (LaserDamageTicksEmitted < DueTicks && !IsMonsterDead() && LaserState.bActive)
		{
			++LaserDamageTicksEmitted;
			ApplyLaserBeamDamageTick(From, To);
		}
		return;
	}

	// Recover / wind-down tail phase (0.45 s)
	if (LaserState.bFiring)
	{
		LaserState.bFiring = false;
		ForceNetUpdate();
	}
	if (Age >= TotalAge)
	{
		StopLaserAttackServer(Now, false);
		SetState((TrackedTarget.IsValid() && !bIsRootedTreeForm) ? ERootseerLordState::DriftChase : ERootseerLordState::Idle);
	}
}

void ARootseerLordMonster::ApplyLaserBeamDamageTick(const FVector& From, const FVector& To)
{
	if (!HasAuthority() || From.Equals(To, 1.0)) return;

	UWorld* World = GetWorld();
	if (!World) return;

	TArray<APawn*> Victims;
	MonsterTargeting::GatherAreaOpponents(World, From, LaserMaxRange + LaserBeamRadius + 80.f, Victims);
	const FVector Dir = (To - From).GetSafeNormal();

	for (APawn* Victim : Victims)
	{
		if (IsMonsterDead() || !LaserState.bActive) return;
		if (!MonsterTargeting::IsLivingOpponent(Victim)) continue;

		const APawn* Body = MonsterTargeting::ContactBody(Victim);
		if (!Body) continue;

		const FVector Center = Body->GetActorLocation();
		const float CapR = Body->GetSimpleCollisionRadius();
		const float HalfAxis = FMath::Max(0.f, Body->GetSimpleCollisionHalfHeight() - CapR);
		const FVector Axis(0.f, 0.f, HalfAxis);

		FVector BeamPt = FVector::ZeroVector;
		FVector BodyPt = FVector::ZeroVector;
		FMath::SegmentDistToSegmentSafe(From, To, Center - Axis, Center + Axis, BeamPt, BodyPt);
		if (FVector::DistSquared(BeamPt, BodyPt) > FMath::Square(CapR + LaserBeamRadius))
		{
			continue;
		}

		// Verify victim is not protected behind a solid pillar/wall grazed by the beam's outer radius
		if (!TraceMagicBeam(From, BodyPt).Equals(BodyPt, 2.0))
		{
			continue;
		}

		FHitResult Hit(Victim, Cast<UPrimitiveComponent>(Victim->GetRootComponent()), BeamPt, -Dir);
		Hit.TraceStart = From;
		Hit.TraceEnd = To;
		Hit.bBlockingHit = true;

		// Authoritative pure Magic Damage = MagicAttack * LaserDamageMultiplier
		UGameplayStatics::ApplyPointDamage(
			Victim,
			FMath::Max(0.f, MagicAttack * LaserDamageMultiplier),
			Dir,
			Hit,
			GetController(),
			this,
			UStatusMagicDamage::StaticClass());
	}
}

void ARootseerLordMonster::OnRep_LaserState()
{
	if (!LaserState.bActive)
	{
		HideLaserVisualsLocal(!IsMonsterDead());
	}
	else if (!LaserState.bFiring)
	{
		bHasSmoothedClientBeamEnd = false;
	}
}

// ============================================================================
// Client-Only Purple Branch-to-Eye Convergence VFX, 3.0s Beam & Spatial Audio
// ============================================================================

void ARootseerLordMonster::InitLaserVisualsAndAudioLocal()
{
	if (bLaserVisualsInitialized || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	bLaserVisualsInitialized = true;

	UStaticMesh* LineSM   = LoadObject<UStaticMesh>(nullptr, RootseerLaserAssets::EnergyLineMeshPath);
	UStaticMesh* CylSM    = LoadObject<UStaticMesh>(nullptr, RootseerLaserAssets::CylinderMeshPath);
	UStaticMesh* SphSM    = LoadObject<UStaticMesh>(nullptr, RootseerLaserAssets::SphereMeshPath);
	UStaticMesh* RingSM   = LoadObject<UStaticMesh>(nullptr, RootseerLaserAssets::ImpactRingMeshPath);
	UMaterialInterface* BeamMat    = LoadObject<UMaterialInterface>(nullptr, RootseerLaserAssets::VoidLaserMatPath);
	UMaterialInterface* OrbMat     = LoadObject<UMaterialInterface>(nullptr, RootseerLaserAssets::VoidOrbMatPath);
	UMaterialInterface* TendrilMat = LoadObject<UMaterialInterface>(nullptr, RootseerLaserAssets::VoidTendrilMatPath);
	UMaterialInterface* RingMat    = LoadObject<UMaterialInterface>(nullptr, RootseerLaserAssets::RuptureRingMatPath);

	if (LaserStreamsISM && (LineSM || CylSM))
	{
		LaserStreamsISM->SetStaticMesh(LineSM ? LineSM : CylSM);
		if (TendrilMat)
		{
			LaserStreamsMID = LaserStreamsISM->CreateDynamicMaterialInstance(0, TendrilMat);
		}
		LaserStreamPoses.Init(FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector), RootseerLaserAssets::TotalStreamInstances);
		LaserStreamsISM->ClearInstances();
		LaserStreamsISM->AddInstances(LaserStreamPoses, false, false, false);
		LaserStreamsISM->SetVisibility(false);
	}

	if (LaserBeamMesh && CylSM)
	{
		LaserBeamMesh->SetStaticMesh(CylSM);
		if (BeamMat)
		{
			LaserBeamMID = LaserBeamMesh->CreateDynamicMaterialInstance(0, BeamMat);
		}
		LaserBeamMesh->SetVisibility(false);
	}

	if (LaserEyeOrbMesh && SphSM)
	{
		LaserEyeOrbMesh->SetStaticMesh(SphSM);
		if (OrbMat)
		{
			LaserEyeOrbMID = LaserEyeOrbMesh->CreateDynamicMaterialInstance(0, OrbMat);
		}
		LaserEyeOrbMesh->SetVisibility(false);
	}

	if (LaserImpactOrbMesh && SphSM)
	{
		LaserImpactOrbMesh->SetStaticMesh(SphSM);
		if (OrbMat)
		{
			LaserImpactOrbMID = LaserImpactOrbMesh->CreateDynamicMaterialInstance(0, OrbMat);
		}
		LaserImpactOrbMesh->SetVisibility(false);
	}

	if (LaserImpactRingMesh && RingSM)
	{
		LaserImpactRingMesh->SetStaticMesh(RingSM);
		if (RingMat)
		{
			LaserImpactRingMID = LaserImpactRingMesh->CreateDynamicMaterialInstance(0, RingMat);
		}
		LaserImpactRingMesh->SetVisibility(false);
	}

	// Pre-allocate spatialized audio pair in BeginPlay (client game worlds only, zero DS overhead)
	if (GetWorld() && GetWorld()->IsGameWorld() && !LaserSustainAudio)
	{
		LaserAttackSound = LoadObject<USoundBase>(nullptr, RootseerLaserAssets::LaserAttackSndPath);
		LaserLoopSound   = LoadObject<USoundBase>(nullptr, RootseerLaserAssets::LaserLoopSndPath);
		LaserTailSound   = LoadObject<USoundBase>(nullptr, RootseerLaserAssets::LaserTailSndPath);

		auto MakeVoice = [this](FName Name) -> UAudioComponent*
		{
			UAudioComponent* V = NewObject<UAudioComponent>(this, Name);
			V->SetupAttachment(GetRootComponent());
			V->bAutoActivate = false;
			V->bAutoDestroy = false;
			V->bStopWhenOwnerDestroyed = true;
			V->bAllowSpatialization = true;
			V->bOverrideAttenuation = true;
			V->AttenuationOverrides.bAttenuate = true;
			V->AttenuationOverrides.bSpatialize = true;
			V->AttenuationOverrides.AttenuationShapeExtents = FVector(520.f, 0.f, 0.f);
			V->AttenuationOverrides.FalloffDistance = 3800.f;
			V->RegisterComponent();
			return V;
		};
		LaserSustainAudio = MakeVoice(TEXT("RootseerLaserSustainVoice"));
		LaserEdgeAudio    = MakeVoice(TEXT("RootseerLaserEdgeVoice"));
		if (LaserLoopSound)
		{
			LaserSustainAudio->SetSound(LaserLoopSound);
		}
	}
}

void ARootseerLordMonster::HideLaserVisualsLocal(bool bPlayTailAudio)
{
	LiveLaserChargeAlpha = 0.f;
	LiveLaserFireAlpha = 0.f;
	LiveLaserPulseBeat = 0.f;
	bHasSmoothedClientBeamEnd = false;

	if (LaserStreamsISM && LaserStreamsISM->IsVisible()) LaserStreamsISM->SetVisibility(false);
	if (LaserBeamMesh && LaserBeamMesh->IsVisible()) LaserBeamMesh->SetVisibility(false);
	if (LaserEyeOrbMesh && LaserEyeOrbMesh->IsVisible()) LaserEyeOrbMesh->SetVisibility(false);
	if (LaserImpactOrbMesh && LaserImpactOrbMesh->IsVisible()) LaserImpactOrbMesh->SetVisibility(false);
	if (LaserImpactRingMesh && LaserImpactRingMesh->IsVisible()) LaserImpactRingMesh->SetVisibility(false);
	if (LaserImpactLight && LaserImpactLight->IsVisible())
	{
		LaserImpactLight->SetIntensity(0.f);
		LaserImpactLight->SetVisibility(false);
	}
	StopLaserAudioLocal(bPlayTailAudio);

	if (URootseerLordAnimInstance* Anim = GetRootseerAnim())
	{
		Anim->SetLaserShakeState(0.f, 0.f, 0.f, LaserLocalVisualClock);
	}
}

void ARootseerLordMonster::UpdateBranchToEyeChargeStreamsLocal(const FVector& EyeMuzzle, float ChargeAlpha, float ClockSec)
{
	if (!LaserStreamsISM || LaserStreamPoses.Num() < RootseerLaserAssets::TotalStreamInstances) return;

	// Sample LIVE world positions of all 5 antler crown branches (tips + mid joints) so purple energy
	// visibly pours straight out of the trembling wooden branches and curves directly into the Magic Eye!
	FVector BranchTips[5];
	FVector BranchMids[5];
	const FTransform ActorTf = GetActorTransform();
	const USkeletalMeshComponent* Skel = GetMesh();
	for (int32 b = 0; b < 5; ++b)
	{
		if (Skel && Skel->DoesSocketExist(FName(RootseerLaserAssets::CrownBranchTipBones[b])))
		{
			BranchTips[b] = Skel->GetSocketLocation(FName(RootseerLaserAssets::CrownBranchTipBones[b]));
		}
		else
		{
			BranchTips[b] = ActorTf.TransformPosition(RootseerLaserAssets::FallbackBranchTipOffsets[b]);
		}

		if (Skel && Skel->DoesSocketExist(FName(RootseerLaserAssets::CrownBranchMidBones[b])))
		{
			BranchMids[b] = Skel->GetSocketLocation(FName(RootseerLaserAssets::CrownBranchMidBones[b]));
		}
		else
		{
			BranchMids[b] = FMath::Lerp(EyeMuzzle + FVector(0.f, 0.f, 70.f), BranchTips[b], 0.52f);
		}
	}

	const FRotator UpperRot(0.f, GetUpperAimYaw(), 0.f);
	const FVector Fwd = UpperRot.Vector();
	const FVector Right = UpperRot.RotateVector(FVector::RightVector);
	const FVector Up = FVector::UpVector;

	LaserStreamsISM->SetWorldLocation(EyeMuzzle);
	if (LaserStreamsMID)
	{
		LaserStreamsMID->SetScalarParameterValue(TEXT("Intensity"), 0.85f + 1.35f * ChargeAlpha * ChargeAlpha);
	}

	for (int32 i = 0; i < RootseerLaserAssets::TotalStreamInstances; ++i)
	{
		const float Seed = FMath::Frac(float(i + 1) * 0.618034f);

		if (i < RootseerLaserAssets::ChargeBranchStreams)
		{
			// 72 cohesive curved Bezier plasma streams peeling smoothly from all 5 crown antler branches -> sucked straight into eye_ball!
			const int32 BIdx = i % 5;
			const int32 StreamLane = (i / 5) % 4;
			const float BranchFrac = FMath::Clamp(0.22f + 0.24f * float(StreamLane) + 0.14f * Seed, 0.15f, 1.0f);
			const FVector P0World = FMath::Lerp(BranchMids[BIdx], BranchTips[BIdx], BranchFrac);

			const FVector P0 = P0World - EyeMuzzle; // Local to EyeMuzzle
			const float Speed = 1.45f + 1.15f * Seed + 1.05f * ChargeAlpha;
			const float T = FMath::Frac(ClockSec * Speed + float(i) * 0.754878f);
			// Smooth gravitational acceleration into the Magic Eye core
			const float U = FMath::Pow(T, 1.45f);

			// Cohesive inward-sweeping canopy arc (forward of trunk, gently hugging the antlers rather than jutting wildly!)
			const float SwirlAng = float(BIdx) * 1.25f + ClockSec * (2.4f + 1.8f * ChargeAlpha) + U * 1.6f;
			const FVector Lateral = Right * FMath::Cos(SwirlAng) + Up * FMath::Sin(SwirlAng);
			const float ArchBulge = (10.f + 14.f * Seed) * (1.f - 0.55f * U);
			const FVector P1 = P0 * 0.56f + Fwd * (28.f + 18.f * Seed) + Lateral * ArchBulge;

			const float InvU = 1.f - U;
			const FVector Pos = (InvU * InvU) * P0 + (2.f * InvU * U) * P1;
			const FVector Tang = (2.f * InvU) * (P1 - P0) - (2.f * U) * P1;
			const FVector Dir = Tang.GetSafeNormal(UE_SMALL_NUMBER, -P0.GetSafeNormal());

			const float Env = FMath::Sin(T * PI);
			const float Len = FMath::Lerp(44.f, 18.f, U) * (0.65f + 0.45f * ChargeAlpha) * (0.55f + 0.45f * Env);
			const float Wid = (0.72f + 1.05f * ChargeAlpha) * (0.70f + 0.45f * Seed) * Env;
			LaserStreamPoses[i] = FTransform(Dir.ToOrientationQuat(), Pos, FVector(Len, Wid, Wid));
		}
		else
		{
			// 24 silky swirling violet vortex wisps condensing around the Magic Eye core!
			const int32 LocalIdx = i - RootseerLaserAssets::ChargeBranchStreams;
			const float Phase = FMath::Frac(ClockSec * (3.2f + 1.4f * Seed) + float(LocalIdx) * 0.417f);
			const float Ease = Phase * Phase;
			const float Ang = float(LocalIdx) * 2.39996f + ClockSec * 6.8f + Ease * 2.6f;
			const FVector Out = (Right * FMath::Cos(Ang) + Up * FMath::Sin(Ang) + Fwd * (0.18f + 0.32f * Seed)).GetSafeNormal();
			const FVector Swirl = FVector::CrossProduct(Fwd, Out).GetSafeNormal();
			const float Rad = FMath::Lerp(62.f - 22.f * ChargeAlpha, 6.f, Ease);
			const FVector Dir = (-Out * 0.55f + Swirl * 0.95f).GetSafeNormal();
			const float Env = FMath::Sin(Phase * PI);
			const float Len = (18.f + 24.f * ChargeAlpha) * Env;
			const float Wid = (0.82f + 1.15f * ChargeAlpha) * Env;
			LaserStreamPoses[i] = FTransform(Dir.ToOrientationQuat(), Out * Rad, FVector(Len, Wid, Wid));
		}
	}

	LaserStreamsISM->BatchUpdateInstancesTransforms(0, LaserStreamPoses, false, true, true);
}

void ARootseerLordMonster::UpdateLaserFireStreamsLocal(const FVector& EyeMuzzle, const FVector& Dir, float Length, float FireElapsed, bool bHitSolid)
{
	if (!LaserStreamsISM || LaserStreamPoses.Num() < RootseerLaserAssets::TotalStreamInstances) return;

	// Keep sampling all 5 trembling crown branches so purple siphon streaks keep feeding the eye during the 3.0s laser!
	FVector BranchTips[5];
	const FTransform ActorTf = GetActorTransform();
	const USkeletalMeshComponent* Skel = GetMesh();
	for (int32 b = 0; b < 5; ++b)
	{
		if (Skel && Skel->DoesSocketExist(FName(RootseerLaserAssets::CrownBranchTipBones[b])))
		{
			BranchTips[b] = Skel->GetSocketLocation(FName(RootseerLaserAssets::CrownBranchTipBones[b]));
		}
		else
		{
			BranchTips[b] = ActorTf.TransformPosition(RootseerLaserAssets::FallbackBranchTipOffsets[b]);
		}
	}

	const FVector Up = FVector::CrossProduct(Dir, GetActorRightVector()).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	const FVector Right = FVector::CrossProduct(Up, Dir).GetSafeNormal();

	LaserStreamsISM->SetWorldLocation(EyeMuzzle);
	if (LaserStreamsMID)
	{
		LaserStreamsMID->SetScalarParameterValue(TEXT("Intensity"), 2.15f + 0.85f * LiveLaserPulseBeat);
	}

	const int32 HelixEnd = RootseerLaserAssets::FireBranchStreams + RootseerLaserAssets::FireHelixStreams;
	for (int32 i = 0; i < RootseerLaserAssets::TotalStreamInstances; ++i)
	{
		const float Seed = FMath::Frac(float(i + 1) * 0.618034f);

		if (i < RootseerLaserAssets::FireBranchStreams)
		{
			// 32 continuous branch-to-eye siphon streams feeding the beam
			const int32 BIdx = i % 5;
			const FVector P0 = BranchTips[BIdx] - EyeMuzzle;
			const float T = FMath::Frac(FireElapsed * (2.4f + 1.2f * Seed) + float(i) * 0.754878f);
			const float U = T * T;
			const FVector P1 = P0 * 0.52f + Dir * (24.f + 16.f * Seed);
			const float InvU = 1.f - U;
			const FVector Pos = (InvU * InvU) * P0 + (2.f * InvU * U) * P1;
			const FVector Tang = (2.f * InvU) * (P1 - P0) - (2.f * U) * P1;
			const FVector Axis = Tang.GetSafeNormal(UE_SMALL_NUMBER, -P0.GetSafeNormal());
			const float Env = FMath::Sin(T * PI);
			const float Wid = (0.95f + 0.65f * Seed) * Env;
			LaserStreamPoses[i] = FTransform(Axis.ToOrientationQuat(), Pos, FVector(38.f * Env, Wid, Wid));
		}
		else if (i < HelixEnd)
		{
			// 24 silky corkscrewing electric-violet plasma arcs hugging the beam shaft!
			const int32 HIdx = i - RootseerLaserAssets::FireBranchStreams;
			const float P = FMath::Frac(FireElapsed * (2.3f + 1.0f * Seed) + float(HIdx) * 0.371f);
			const float Ang = float(HIdx) * 2.39996f + P * 11.5f - FireElapsed * 8.0f;
			float S, C;
			FMath::SinCos(&S, &C, Ang);
			const FVector RadDir = Right * C + Up * S;
			const FVector TanDir = Up * C - Right * S;
			const float Rad = LaserBeamRadius * (0.78f + 0.34f * Seed);
			const float DistAlong = FMath::Lerp(22.f, FMath::Max(40.f, Length - 18.f), P);
			const FVector Axis = (Dir * 0.94f + TanDir * 0.32f).GetSafeNormal();
			const float Env = FMath::Sin(P * PI);
			const float Span = FMath::Clamp(Length * 0.08f, 30.f, 64.f) * Env;
			const float Wid = (0.95f + 0.85f * Seed) * Env;
			LaserStreamPoses[i] = FTransform(Axis.ToOrientationQuat(), Dir * DistAlong + RadDir * Rad, FVector(Span, Wid, Wid));
		}
		else if (bHitSolid)
		{
			// 40 violent purple plasma splash sparks bursting continuously off the laser impact point!
			const int32 SIdx = i - HelixEnd;
			const float P = FMath::Frac(FireElapsed * (3.2f + 1.6f * Seed) + float(SIdx) * 0.523f);
			const float Ang = float(SIdx) * 2.39996f + FireElapsed * 1.4f;
			float S, C;
			FMath::SinCos(&S, &C, Ang);
			const FVector RadDir = Right * C + Up * S;
			const float SplashR = 16.f + (68.f + 56.f * Seed) * P;
			const float BackOff = 10.f + (22.f + 46.f * Seed) * P;
			const FVector Axis = (RadDir - Dir * (0.35f + 0.45f * Seed)).GetSafeNormal();
			const float Env = FMath::Sin(P * PI);
			const float Span = (22.f + 26.f * Seed) * (1.f - 0.35f * P);
			const float Wid = (1.05f + 1.05f * Seed) * Env;
			LaserStreamPoses[i] = FTransform(Axis.ToOrientationQuat(), Dir * FMath::Max(10.f, Length - BackOff) + RadDir * SplashR, FVector(Span, Wid, Wid));
		}
		else
		{
			LaserStreamPoses[i] = FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector);
		}
	}

	LaserStreamsISM->BatchUpdateInstancesTransforms(0, LaserStreamPoses, false, true, true);
}

void ARootseerLordMonster::UpdateLaserAudioLocal(bool bCharging, bool bFiring, float ChargeAlpha, float FireElapsed, const FVector& EyeMuzzle)
{
	if (!LaserSustainAudio || !LaserEdgeAudio || IsMonsterDead()) return;

	LaserSustainAudio->SetWorldLocation(EyeMuzzle);
	LaserEdgeAudio->SetWorldLocation(EyeMuzzle);

	if (bFiring)
	{
		if (!bLaserAudioFireActive || LaserAudioSerial != LaserState.Serial)
		{
			LaserAudioSerial = LaserState.Serial;
			bLaserAudioChargeActive = false;
			bLaserAudioFireActive = true;

			constexpr float FirePitch = 0.84f; // Deep ominous mycelial-void resonance
			LaserSustainAudio->SetPitchMultiplier(FirePitch);
			LaserSustainAudio->SetVolumeMultiplier(0.92f);
			LaserEdgeAudio->SetPitchMultiplier(FirePitch);
			LaserEdgeAudio->SetVolumeMultiplier(0.95f);

			const float Cursor = FMath::Max(0.f, FireElapsed) * FirePitch;
			const bool bPlayOnset = LaserAttackSound && Cursor < 0.22f;
			if (bPlayOnset)
			{
				LaserEdgeAudio->SetSound(LaserAttackSound);
				LaserEdgeAudio->FadeIn(0.01f, 1.0f, Cursor, EAudioFaderCurve::Sin);
			}
			if (LaserLoopSound)
			{
				LaserSustainAudio->SetSound(LaserLoopSound);
				LaserSustainAudio->FadeIn(bPlayOnset ? 0.26f : 0.06f, 1.0f,
					FMath::Fmod(Cursor, RootseerLaserAssets::LaserLoopSeconds), EAudioFaderCurve::Sin);
			}
		}
		return;
	}

	if (bCharging)
	{
		if (!bLaserAudioChargeActive || LaserAudioSerial != LaserState.Serial)
		{
			LaserAudioSerial = LaserState.Serial;
			bLaserAudioChargeActive = true;
			bLaserAudioFireActive = false;
			if (LaserLoopSound)
			{
				LaserSustainAudio->SetSound(LaserLoopSound);
				LaserSustainAudio->FadeIn(0.25f, 0.35f, 0.0f, EAudioFaderCurve::Sin);
			}
		}
		// Rising harmonic pitch & volume during 1.45s branch-to-eye convergence!
		LaserSustainAudio->SetPitchMultiplier(FMath::Lerp(0.56f, 0.94f, ChargeAlpha * ChargeAlpha));
		LaserSustainAudio->SetVolumeMultiplier(FMath::Lerp(0.28f, 0.72f, ChargeAlpha));
		return;
	}

	if (bLaserAudioChargeActive || bLaserAudioFireActive)
	{
		StopLaserAudioLocal(bLaserAudioFireActive);
	}
}

void ARootseerLordMonster::StopLaserAudioLocal(bool bWithTail)
{
	if (!LaserSustainAudio || !LaserEdgeAudio)
	{
		bLaserAudioChargeActive = false;
		bLaserAudioFireActive = false;
		return;
	}

	const bool bHadAny = bLaserAudioChargeActive || bLaserAudioFireActive;
	bLaserAudioChargeActive = false;
	bLaserAudioFireActive = false;

	if (!bWithTail || IsMonsterDead() || !bHadAny)
	{
		LaserSustainAudio->Stop();
		LaserEdgeAudio->Stop();
		return;
	}

	LaserSustainAudio->FadeOut(0.18f, 0.f, EAudioFaderCurve::Sin);
	if (LaserTailSound)
	{
		LaserEdgeAudio->Stop();
		LaserEdgeAudio->SetSound(LaserTailSound);
		LaserEdgeAudio->SetPitchMultiplier(0.84f);
		LaserEdgeAudio->SetVolumeMultiplier(0.88f);
		LaserEdgeAudio->FadeIn(0.03f, 0.95f, 0.f, EAudioFaderCurve::Sin);
	}
	else
	{
		LaserEdgeAudio->FadeOut(0.10f, 0.f);
	}
}

void ARootseerLordMonster::ApplyLocalBeamImpactCameraTremor(const FVector& EyeMuzzle, const FVector& BeamEnd, float PulseBeat, float DeltaSeconds)
{
	UWorld* World = GetWorld();
	if (!World || !World->IsGameWorld() || World->GetNetMode() == NM_DedicatedServer) return;

	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		APlayerController* PC = It->Get();
		if (!PC || !PC->IsLocalController() || !PC->GetPawn()) continue;

		const FVector PlayerPos = PC->GetPawn()->GetActorLocation();
		const FVector ClosestOnBeam = FMath::ClosestPointOnSegment(PlayerPos, EyeMuzzle, BeamEnd);
		const float DistToBeam = float(FVector::Distance(PlayerPos, ClosestOnBeam));
		if (DistToBeam > 950.f) continue;

		const float Proximity = FMath::Square(1.f - FMath::Clamp(DistToBeam / 950.f, 0.f, 1.f));
		const float ShakeAmp = Proximity * (0.28f + 0.55f * PulseBeat) * FMath::Min(DeltaSeconds * 60.f, 1.5f);
		const float PitchJolt = FMath::Sin(LaserLocalVisualClock * 58.f) * ShakeAmp * 0.22f;
		const float YawJolt   = FMath::Cos(LaserLocalVisualClock * 47.f + 0.7f) * ShakeAmp * 0.16f;
		PC->AddPitchInput(PitchJolt);
		PC->AddYawInput(YawJolt);
	}
}

void ARootseerLordMonster::UpdateLaserPresentationLocal(float DeltaSeconds)
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer()) return;
	if (!bLaserVisualsInitialized)
	{
		InitLaserVisualsAndAudioLocal();
	}

	if (!LaserState.bActive || IsMonsterDead())
	{
		if (LiveLaserChargeAlpha > 0.f || LiveLaserFireAlpha > 0.f
			|| (LaserBeamMesh && LaserBeamMesh->IsVisible())
			|| (LaserStreamsISM && LaserStreamsISM->IsVisible())
			|| (LaserEyeOrbMesh && LaserEyeOrbMesh->IsVisible()))
		{
			HideLaserVisualsLocal(!IsMonsterDead());
		}
		return;
	}

	LaserLocalVisualClock += DeltaSeconds;
	const float Age = FMath::Max(0.f, float(GetServerClockSeconds() - LaserState.StartServerTime));
	const float FireEndAge = LaserChargeDuration + GetEffectiveLaserFireDuration();

	const bool bInCharge = (Age < LaserChargeDuration)
		|| (!LaserState.bFiring && Age < LaserChargeDuration + 0.25f);
	const bool bInFire = LaserState.bFiring && (Age >= LaserChargeDuration) && (Age < FireEndAge);
	const bool bInRecover = !bInCharge && !bInFire;

	const float ChargeAlpha = bInCharge
		? FMath::Clamp(Age / FMath::Max(0.1f, LaserChargeDuration), 0.f, 1.f)
		: 0.f;
	const float FireElapsed = bInFire ? FMath::Max(0.f, Age - LaserChargeDuration) : 0.f;
	const float RecoverAlpha = bInRecover
		? FMath::Clamp(1.f - (Age - FireEndAge) / FMath::Max(0.1f, LaserRecoverDuration), 0.f, 1.f)
		: 0.f;

	// Sharp pulse envelope spiking cleanly on every 0.25s magic-damage tick!
	const float PulseBeat = bInFire
		? FMath::Square(1.f - FMath::Frac(FireElapsed / FMath::Max(0.05f, LaserTickInterval)))
		: 0.f;

	LiveLaserChargeAlpha = bInCharge ? ChargeAlpha : 0.f;
	LiveLaserFireAlpha   = bInFire ? 1.f : (bInRecover ? RecoverAlpha * 0.45f : 0.f);
	LiveLaserPulseBeat   = PulseBeat;

	if (URootseerLordAnimInstance* Anim = GetRootseerAnim())
	{
		Anim->SetLaserShakeState(LiveLaserChargeAlpha, LiveLaserFireAlpha, LiveLaserPulseBeat, LaserLocalVisualClock);
	}

	const FVector EyeMuzzle = GetMagicEyeMuzzleLocation();
	UpdateLaserAudioLocal(bInCharge, bInFire, ChargeAlpha, FireElapsed, EyeMuzzle);

	// 1) Swelling Magic Eye convergence core orb (present across Charge, Fire, and brief Recover fadeout)
	if (LaserEyeOrbMesh)
	{
		const float OrbScale = bInCharge
			? FMath::Lerp(0.14f, 0.86f, ChargeAlpha * ChargeAlpha) * (0.94f + 0.06f * FMath::Sin(LaserLocalVisualClock * 32.f))
			: (bInFire
				? (0.94f + 0.22f * PulseBeat)
				: (0.72f * RecoverAlpha));
		LaserEyeOrbMesh->SetWorldLocation(EyeMuzzle);
		LaserEyeOrbMesh->SetWorldScale3D(FVector(FMath::Max(0.02f, OrbScale)));
		LaserEyeOrbMesh->SetVisibility(OrbScale > 0.03f);
		if (LaserEyeOrbMID)
		{
			const float OrbI = bInCharge ? (0.85f + 1.65f * ChargeAlpha) : (bInFire ? (2.35f + 0.85f * PulseBeat) : (1.25f * RecoverAlpha));
			LaserEyeOrbMID->SetScalarParameterValue(TEXT("Intensity"), OrbI);
		}
	}

	// 2) Phase-specific Beam & Branch-to-Eye Energy Streams
	if (bInCharge)
	{
		if (LaserBeamMesh) LaserBeamMesh->SetVisibility(false);
		if (LaserImpactOrbMesh) LaserImpactOrbMesh->SetVisibility(false);
		if (LaserImpactLight) { LaserImpactLight->SetIntensity(0.f); LaserImpactLight->SetVisibility(false); }
		// Repurpose LaserImpactRingMesh as an imploding purple intake halo collapsing from canopy -> eye!
		if (LaserImpactRingMesh)
		{
			const float IntakeCycle = FMath::Frac(ChargeAlpha * 2.2f);
			const float IntakeScale = FMath::Lerp(2.45f, 0.35f, FMath::Pow(IntakeCycle, 1.35f));
			const FVector FwdAim = FVector(LaserState.AimDir).GetSafeNormal(UE_SMALL_NUMBER, GetActorForwardVector());
			LaserImpactRingMesh->SetWorldLocation(EyeMuzzle + FwdAim * FMath::Lerp(32.f, 4.f, IntakeCycle));
			LaserImpactRingMesh->SetWorldRotation(FRotationMatrix::MakeFromZ(FwdAim).ToQuat() * FQuat(FVector::UpVector, LaserLocalVisualClock * 3.5f));
			LaserImpactRingMesh->SetWorldScale3D(FVector(IntakeScale, IntakeScale, 0.42f));
			LaserImpactRingMesh->SetVisibility(true);
			if (LaserImpactRingMID)
			{
				LaserImpactRingMID->SetScalarParameterValue(TEXT("Progress"), 1.f - IntakeCycle);
				LaserImpactRingMID->SetScalarParameterValue(TEXT("Opacity"), FMath::Sin(IntakeCycle * PI) * (0.45f + 0.55f * ChargeAlpha));
			}
		}
		if (LaserStreamsISM)
		{
			LaserStreamsISM->SetVisibility(true);
			UpdateBranchToEyeChargeStreamsLocal(EyeMuzzle, ChargeAlpha, LaserLocalVisualClock);
		}
		return;
	}

	if (bInFire)
	{
		const FVector TargetEnd = FVector(LaserState.BeamEnd);
		if (!bHasSmoothedClientBeamEnd)
		{
			SmoothedClientBeamEnd = TargetEnd;
			bHasSmoothedClientBeamEnd = true;
		}
		else
		{
			SmoothedClientBeamEnd = FMath::VInterpTo(SmoothedClientBeamEnd, TargetEnd, DeltaSeconds, 26.f);
		}

		const FVector Seg = SmoothedClientBeamEnd - EyeMuzzle;
		const float Len = float(Seg.Size());
		const bool bLit = Len > 10.f;
		const bool bHitSolid = bLit && (Len < LaserMaxRange - 6.f);

		if (LaserBeamMesh)
		{
			LaserBeamMesh->SetVisibility(bLit);
			if (bLit)
			{
				const FVector Dir = Seg / Len;
				// Visual cylinder radius matches 38 cm gameplay core + soft 18% outer violet corona + 0.25s pulse swell!
				const float Thickness = ((LaserBeamRadius * 1.18f) / 50.f) * (1.0f + 0.14f * PulseBeat);
				LaserBeamMesh->SetWorldTransform(FTransform(
					FRotationMatrix::MakeFromZ(Dir).ToQuat(),
					EyeMuzzle + Seg * 0.5f,
					FVector(Thickness, Thickness, Len / 100.f)));
				if (LaserBeamMID)
				{
					// March wavefront crests outward at ~840 cm/s (210 cm wavelength / 0.25s = exact 4 Hz visual beat!)
					LaserBeamMID->SetScalarParameterValue(TEXT("PulseOffset"), Len * 0.5f - FireElapsed * 840.f);
					LaserBeamMID->SetScalarParameterValue(TEXT("Intensity"), 1.15f + 0.42f * PulseBeat);
				}

				if (LaserStreamsISM)
				{
					LaserStreamsISM->SetVisibility(true);
					UpdateLaserFireStreamsLocal(EyeMuzzle, Dir, Len, FireElapsed, bHitSolid);
				}

				// Impact burn core, spinning shock ring & shadow-free purple ground glow at BeamEnd
				if (LaserImpactOrbMesh)
				{
					LaserImpactOrbMesh->SetVisibility(bHitSolid);
					if (bHitSolid)
					{
						LaserImpactOrbMesh->SetWorldLocation(SmoothedClientBeamEnd - Dir * 8.f);
						LaserImpactOrbMesh->SetWorldScale3D(FVector(1.08f + 0.28f * PulseBeat));
						if (LaserImpactOrbMID)
						{
							LaserImpactOrbMID->SetScalarParameterValue(TEXT("Intensity"), 2.1f + 0.9f * PulseBeat);
						}
					}
				}
				if (LaserImpactRingMesh)
				{
					LaserImpactRingMesh->SetVisibility(bHitSolid);
					if (bHitSolid)
					{
						const float RingCycle = FMath::Frac(FireElapsed / FMath::Max(0.05f, LaserTickInterval));
						const float RingScale = FMath::Lerp(0.45f, 1.75f, 1.f - FMath::Pow(1.f - RingCycle, 2.2f));
						LaserImpactRingMesh->SetWorldLocation(SmoothedClientBeamEnd - Dir * 6.f);
						LaserImpactRingMesh->SetWorldRotation(FRotationMatrix::MakeFromZ(-Dir).ToQuat() * FQuat(FVector::UpVector, FireElapsed * 5.f));
						LaserImpactRingMesh->SetWorldScale3D(FVector(RingScale, RingScale, 0.55f));
						if (LaserImpactRingMID)
						{
							LaserImpactRingMID->SetScalarParameterValue(TEXT("Progress"), RingCycle);
							LaserImpactRingMID->SetScalarParameterValue(TEXT("Opacity"), FMath::Clamp(1.f - RingCycle * RingCycle, 0.f, 1.f));
						}
					}
				}
				if (LaserImpactLight)
				{
					LaserImpactLight->SetVisibility(bHitSolid);
					if (bHitSolid)
					{
						LaserImpactLight->SetWorldLocation(SmoothedClientBeamEnd - Dir * 22.f);
						LaserImpactLight->SetIntensity(2.35f + 1.15f * PulseBeat);
					}
				}

				ApplyLocalBeamImpactCameraTremor(EyeMuzzle, SmoothedClientBeamEnd, PulseBeat, DeltaSeconds);
			}
		}
		return;
	}

	// Brief Recover dissipation (0.45 s): beam shuts off, residual sparks/light fade cleanly
	if (LaserBeamMesh) LaserBeamMesh->SetVisibility(false);
	if (LaserStreamsISM) LaserStreamsISM->SetVisibility(false);
	if (LaserImpactOrbMesh) LaserImpactOrbMesh->SetVisibility(false);
	if (LaserImpactRingMesh) LaserImpactRingMesh->SetVisibility(false);
	if (LaserImpactLight)
	{
		LaserImpactLight->SetIntensity(1.6f * RecoverAlpha * RecoverAlpha);
		LaserImpactLight->SetVisibility(RecoverAlpha > 0.04f);
	}
}

#if WITH_EDITOR
bool ARootseerLordMonster::PreviewLaserStage(float StageAgeSec, const FVector& TargetWorldPos)
{
	EnsureAssetsLoaded();
	InitLaserVisualsAndAudioLocal();

	const FVector Eye = GetMagicEyeLocation();
	const FVector Dir = (TargetWorldPos - Eye).GetSafeNormal(UE_SMALL_NUMBER, GetActorForwardVector());
	const double FakeNow = GetServerClockSeconds();

	SporeCastState.bActive = false;
	SporeCastState.bReleased = false;
	HideSporeCastVisualsLocal();
	SummonCastState.bActive = false;
	HideSummonCastVisualsLocal();

	State = ERootseerLordState::Attack;
	ApplyStatePresentation(true);

	++LaserState.Serial;
	LaserState.bActive = true;
	LaserState.StartServerTime = FakeNow - double(FMath::Max(0.f, StageAgeSec));
	LaserState.AimDir = Dir;
	LaserState.bFiring = (StageAgeSec >= LaserChargeDuration && StageAgeSec < (LaserChargeDuration + GetEffectiveLaserFireDuration()));
	LaserState.BeamEnd = LaserState.bFiring ? TargetWorldPos : GetMagicEyeMuzzleLocation();
	bHasSmoothedClientBeamEnd = false;
	LaserLocalVisualClock = StageAgeSec;

	UpdateLaserPresentationLocal(0.016f);
	UpdateDriftPresentation(0.016f);
	UpdateEyeLightVisuals(0.016f);
	if (GetMesh())
	{
		GetMesh()->TickAnimation(0.016f, false);
		GetMesh()->RefreshBoneTransforms();
		GetMesh()->MarkRenderTransformDirty();
	}
	// Refresh once more post-bone-tick so branch-to-eye streams lock onto the live trembling antler positions!
	UpdateLaserPresentationLocal(0.016f);
	SyncRootedWaistVibrationLocal(false);
	return true;
}
#endif
