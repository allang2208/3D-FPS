#include "ChainWatcherMonster.h"

#include "ChainWatcherAnimInstance.h"
#include "MonsterAIController.h"
#include "MonsterCombatComponent.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Skills/FPSIceWall.h"
#include "../Skills/IceWallCombat.h"
#include "../Skills/MagicOcclusion.h"
#include "../WorldGeneration/VillageDefenseCombat.h"
#include "../WorldGeneration/VillageDefenseSection.h"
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

namespace ChainWatcherLaserAssets
{
// 100% zero-extra-VRAM reuse of RootseerLord SM6 Void Laser materials, VFX meshes & spatial audio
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
constexpr float LaserLoopSeconds     = 4.0f;

constexpr int32 TotalStreamInstances  = 96;
constexpr int32 ChargeLanternStreams  = 72; // 72 curved energy streams siphoning UP from all 6 gothic lanterns -> giant eyeball!
constexpr int32 FireLanternStreams    = 32; // Ongoing 6-lantern siphon streams feeding the beam during 2.40s Fire
constexpr int32 FireHelixStreams      = 24; // Corkscrewing plasma arcs hugging the laser cylinder

static const TCHAR* LanternBoneNames[6] = {
	TEXT("lantern_01"),
	TEXT("lantern_02"),
	TEXT("lantern_03"),
	TEXT("lantern_04"),
	TEXT("lantern_05"),
	TEXT("lantern_06"),
};

// Deterministic fallback lantern offsets in Actor space (+X forward, +Y right, +Z up) if socket unavailable
static const FVector FallbackLanternOffsets[6] = {
	FVector(55.f, 72.f,  15.f),
	FVector(62.f, 88.f,   5.f),
	FVector(46.f, 94.f,  10.f),
	FVector(58.f, 76.f, -20.f),
	FVector(44.f, 92.f, -24.f),
	FVector(52.f, 84.f, -45.f),
};
} // namespace ChainWatcherLaserAssets

// ============================================================================
// Giant Eyeball World Origin & Authoritative Magic LoS Raycast
// ============================================================================

FVector AChainWatcherMonster::GetMagicEyeLocation() const
{
	if (GetNetMode() != NM_DedicatedServer && GetMesh() && GetMesh()->DoesSocketExist(TEXT("eyeball_core")))
	{
		return GetMesh()->GetSocketLocation(TEXT("eyeball_core"));
	}
	// Exact V2.2 / EyeBeam deterministic giant eyeball world center (+34 cm forward, +108 cm above capsule center -> Z ≈ 254 cm)
	return GetActorLocation() + GetActorForwardVector() * 34.f + FVector(0.f, 0.f, 108.f);
}

FVector AChainWatcherMonster::GetMagicEyeMuzzleLocation() const
{
	const FVector EyeCenter = GetMagicEyeLocation();
	FVector Fwd = GetActorForwardVector();
	if (LaserState.bActive && !FVector(LaserState.AimDir).IsNearlyZero())
	{
		Fwd = FVector(LaserState.AimDir).GetSafeNormal();
	}
	return EyeCenter + Fwd * 28.f;
}

FVector AChainWatcherMonster::TraceMagicBeam(const FVector& From, const FVector& To) const
{
	UWorld* World = GetWorld();
	if (!World) return To;

	FCollisionQueryParams Query(SCENE_QUERY_STAT(ChainWatcherEyeLaserSight), true, this);
	// Ignore pawns during world-geometry clipping (fellow monsters never shield victims; victims resolve via segment-capsule check)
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

FVector AChainWatcherMonster::ComputeCoverSafeLeadPoint(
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
	// 3-tier cover-safe lead fallback (1.0x -> 0.5x -> 0.0x) so beams never track wastefully into walls/pillars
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

// ============================================================================
// Attack 2 Gating (80 ms Cached LoS) & Server-Authoritative Laser State Machine
// ============================================================================

bool AChainWatcherMonster::CanCastEyeLaser(APawn* Candidate, double Now) const
{
	if (!AllowsEyeLaserAttack() || !HasAuthority() || IsMonsterDead() || IsMonsterControlled() || IsMonsterBusy())
	{
		return false;
	}
	if (!MonsterTargeting::IsLivingOpponent(Candidate))
	{
		return false;
	}
	if (Now < NextAnyAttackAt || Now < NextEyeLaserAt)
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
	if (FVector::DistSquared(Eye, VictimPt) > FMath::Square(EyeLaserMaxRange))
	{
		return false;
	}

	// 80 ms per-target LoS cache avoids redundant 60 Hz raycasts in BT_Monster pursuit ticks
	if (CachedLaserTarget.Get() == Candidate && (Now - CachedLaserEvalTime) <= 0.08)
	{
		return bCachedLaserReady;
	}

	const bool bClearSight = TraceMagicBeam(Eye, VictimPt).Equals(VictimPt, 2.0);
	CachedLaserTarget = Candidate;
	CachedLaserEvalTime = Now;
	bCachedLaserReady = bClearSight;
	return bClearSight;
}

bool AChainWatcherMonster::StartEyeLaserServer(APawn* Candidate, double Now)
{
	if (!HasAuthority() || !IsValid(Candidate))
	{
		return false;
	}

	const FVector Eye = GetMagicEyeLocation();
	const FVector TargetPt = ComputeCoverSafeLeadPoint(Candidate, Eye, 0.40f, 280.f, 0.80f);
	const FVector InitialDir = (TargetPt - Eye).GetSafeNormal(UE_SMALL_NUMBER, GetActorForwardVector());

	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->StopMovementImmediately();
	}
	if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
	{
		AI->StopMovement();
	}

	TrackedTarget = Candidate;
	ActiveAttackKind = EChainWatcherAttackKind::EyeballLaser;
	ServerLaserAimDir = InitialDir;
	LastVisibleLaserAimPoint = TargetPt;
	bHasLastVisibleLaserAimPoint = true;
	LaserDamageTicksEmitted = 0;

	// Commit cooldown immediately on cast start so stagger/interrupt never creates zero-CD loops
	const float TotalCastSec = EyeLaserChargeDuration + EyeLaserFireDuration + EyeLaserRecoverDuration;
	NextAnyAttackAt = Now + 0.65;
	NextEyeLaserAt = Now + double(TotalCastSec + EyeLaserCooldown);
	CachedLaserEvalTime = -100.0;

	FaceMonsterCombatTarget(Candidate, 0.25f);

	ActionCue.Serial = uint8(ActionCue.Serial + 1);
	ActionCue.AttackKind = uint8(EChainWatcherAttackKind::EyeballLaser);
	ActionCue.StartServerTime = Now;

	++LaserState.Serial;
	LaserState.bActive = true;
	LaserState.bFiring = false;
	LaserState.StartServerTime = Now;
	LaserState.AimDir = InitialDir;
	LaserState.BeamEnd = Eye;

	SetState(EChainWatcherState::Attack);
	ForceNetUpdate();
	return true;
}

void AChainWatcherMonster::StopEyeLaserServer(double Now, bool bWasInterrupted)
{
	if (!HasAuthority()) return;
	const bool bWasActive = LaserState.bActive;
	LaserState.bActive = false;
	LaserState.bFiring = false;
	bHasLastVisibleLaserAimPoint = false;
	LaserDamageTicksEmitted = 0;
	CachedLaserEvalTime = -100.0;

	if (bWasInterrupted && bWasActive)
	{
		NextEyeLaserAt = FMath::Max(NextEyeLaserAt, Now + double(FMath::Max(5.5f, EyeLaserCooldown * 0.65f)));
	}
	if (bWasActive)
	{
		HideLaserVisualsLocal(!bWasInterrupted && !IsMonsterDead());
		ForceNetUpdate();
	}
}

void AChainWatcherMonster::TickEyeLaserServer(float DeltaSeconds)
{
	if (!HasAuthority()) return;
	const double Now = ServerClock();

	if (!LaserState.bActive || IsMonsterDead() || IsMonsterControlled())
	{
		StopEyeLaserServer(Now, true);
		if (!IsMonsterDead() && State == EChainWatcherState::Attack)
		{
			SetState(TrackedTarget.IsValid() ? EChainWatcherState::Chase : EChainWatcherState::Idle);
		}
		return;
	}

	const float Age = FMath::Max(0.f, float(Now - LaserState.StartServerTime));
	const float FireEndAge = EyeLaserChargeDuration + EyeLaserFireDuration;
	const float TotalAge = FMath::Max(FireEndAge + EyeLaserRecoverDuration, GetDurationFor(EChainWatcherAttackKind::EyeballLaser));

	// Re-acquire another visible living opponent if original victim died mid-beam
	APawn* Target = TrackedTarget.Get();
	if (!MonsterTargeting::IsLivingOpponent(Target))
	{
		TArray<APawn*> Opponents;
		MonsterTargeting::GatherAreaOpponents(GetWorld(), GetMagicEyeLocation(), EyeLaserMaxRange, Opponents);
		APawn* Best = nullptr;
		double BestDistSq = FMath::Square(double(EyeLaserMaxRange));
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

	const bool bInCharge = (Age < EyeLaserChargeDuration);
	const bool bInFire   = (Age >= EyeLaserChargeDuration && Age < FireEndAge);

	// Cover-respecting lead tracking (never wallhack-tracks behind pillars)
	if ((bInCharge || bInFire) && IsValid(Target))
	{
		const APawn* Body = MonsterTargeting::ContactBody(Target);
		const FVector TargetCenter = Body ? Body->GetActorLocation() : Target->GetActorLocation();
		const FVector EyeNow = GetMagicEyeLocation();
		const bool bVisible = TraceMagicBeam(EyeNow, TargetCenter).Equals(TargetCenter, 2.0);
		FVector DesiredPoint = TargetCenter;
		if (bVisible)
		{
			const float LeadTime = bInCharge
				? FMath::Clamp(EyeLaserChargeDuration - Age + 0.10f, 0.15f, 0.52f)
				: 0.22f;
			const float MaxLead = bInCharge ? 280.f : 185.f;
			const float LeadStr = bInCharge ? 0.80f : 0.78f;
			DesiredPoint = ComputeCoverSafeLeadPoint(Target, EyeNow, LeadTime, MaxLead, LeadStr);
			LastVisibleLaserAimPoint = DesiredPoint;
			bHasLastVisibleLaserAimPoint = true;
		}
		else if (bHasLastVisibleLaserAimPoint)
		{
			DesiredPoint = LastVisibleLaserAimPoint;
		}

		const FVector DesiredDir = (DesiredPoint - EyeNow).GetSafeNormal(UE_SMALL_NUMBER, ServerLaserAimDir);
		const float TrackRate = bInCharge
			? ((Age > EyeLaserChargeDuration - 0.25f) ? EyeLaserChargeTurnRateDeg * 0.55f : EyeLaserChargeTurnRateDeg)
			: EyeLaserFireTrackRateDeg;

		ServerLaserAimDir = FMath::RInterpConstantTo(
			ServerLaserAimDir.Rotation(), DesiredDir.Rotation(), DeltaSeconds, TrackRate).Vector().GetSafeNormal();

		const FRotator Current = GetActorRotation();
		const FRotator DesiredActorRot(0.f, float(ServerLaserAimDir.Rotation().Yaw), 0.f);
		const float BodyTurnRate = bInCharge ? (EyeLaserChargeTurnRateDeg * 0.90f) : (EyeLaserFireTrackRateDeg * 1.15f);
		SetActorRotation(FMath::RInterpConstantTo(Current, DesiredActorRot, DeltaSeconds, BodyTurnRate));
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
		const FVector To = TraceMagicBeam(From, From + ServerLaserAimDir * EyeLaserMaxRange);
		LaserState.BeamEnd = To;
		if (!LaserState.bFiring)
		{
			// Only flip bFiring true AFTER first valid traced BeamEnd is populated (persistent-magic-network rule)
			LaserState.bFiring = true;
			ForceNetUpdate();
		}

		const float FireElapsed = FMath::Clamp(Age - EyeLaserChargeDuration, 0.f, EyeLaserFireDuration);
		const int32 MaxTicks = FMath::Max(1, FMath::RoundToInt(EyeLaserFireDuration / FMath::Max(0.05f, EyeLaserTickInterval)));
		const int32 DueTicks = FMath::Min(MaxTicks, FMath::FloorToInt(FireElapsed / FMath::Max(0.05f, EyeLaserTickInterval)) + 1);
		while (LaserDamageTicksEmitted < DueTicks && !IsMonsterDead() && LaserState.bActive)
		{
			++LaserDamageTicksEmitted;
			ApplyEyeLaserDamageTick(From, To);
		}
		return;
	}

	// Recover tail phase (0.65 s)
	if (LaserState.bFiring)
	{
		LaserState.bFiring = false;
		ForceNetUpdate();
	}
	if (Age >= TotalAge)
	{
		StopEyeLaserServer(Now, false);
		SetState(TrackedTarget.IsValid() ? EChainWatcherState::Chase : EChainWatcherState::Idle);
	}
}

void AChainWatcherMonster::ApplyEyeLaserDamageTick(const FVector& From, const FVector& To)
{
	if (!HasAuthority() || From.Equals(To, 1.0)) return;
	UWorld* World = GetWorld();
	if (!World) return;

	const FVector Dir = (To - From).GetSafeNormal();

	// 1) If beam directly impacts an IceWall or VillageDefense barricade at BeamEnd, apply sustained magic melt damage
	{
		FCollisionQueryParams ImpactQ(SCENE_QUERY_STAT(ChainWatcherEyeLaserStructure), true, this);
		FHitResult BlockHit;
		if (MagicOcclusion::TraceBlocker(World, From, To + Dir * 14.f, ImpactQ, BlockHit, this))
		{
			if (AActor* HitActor = BlockHit.GetActor())
			{
				if (HitActor->IsA<AFPSIceWall>() || HitActor->IsA<AVillageDefenseSection>())
				{
					UGameplayStatics::ApplyPointDamage(
						HitActor,
						FMath::Max(0.f, MagicAttack * EyeLaserDamageMultiplier) * 1.4f,
						Dir,
						BlockHit,
						GetController(),
						this,
						UStatusMagicDamage::StaticClass());
					if (IsMonsterDead() || !LaserState.bActive) return;
				}
			}
		}
	}

	// 2) Segment-to-capsule authoritative pure Magic Damage against living opponents
	TArray<APawn*> Victims;
	MonsterTargeting::GatherAreaOpponents(World, From, EyeLaserMaxRange + EyeLaserBeamRadius + 80.f, Victims);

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
		if (FVector::DistSquared(BeamPt, BodyPt) > FMath::Square(CapR + EyeLaserBeamRadius))
		{
			continue;
		}

		if (!TraceMagicBeam(From, BodyPt).Equals(BodyPt, 2.0))
		{
			continue;
		}

		FHitResult Hit(Victim, Cast<UPrimitiveComponent>(Victim->GetRootComponent()), BeamPt, -Dir);
		Hit.TraceStart = From;
		Hit.TraceEnd = To;
		Hit.bBlockingHit = true;

		const float LaserDmg = ApplyWatcherAttackCrit(Victim, FMath::Max(0.f, MagicAttack * EyeLaserDamageMultiplier));
		UGameplayStatics::ApplyPointDamage(
			Victim,
			LaserDmg,
			Dir,
			Hit,
			GetController(),
			this,
			UStatusMagicDamage::StaticClass());
	}
}

void AChainWatcherMonster::OnRep_LaserState()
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
// Client-Only 6-Lantern-to-Eyeball Siphon VFX, Void Laser Beam & Spatial Audio
// ============================================================================

void AChainWatcherMonster::InitLaserVisualsAndAudioLocal()
{
	if (bLaserVisualsInitialized || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	bLaserVisualsInitialized = true;

	UStaticMesh* LineSM   = LoadObject<UStaticMesh>(nullptr, ChainWatcherLaserAssets::EnergyLineMeshPath);
	UStaticMesh* CylSM    = LoadObject<UStaticMesh>(nullptr, ChainWatcherLaserAssets::CylinderMeshPath);
	UStaticMesh* SphSM    = LoadObject<UStaticMesh>(nullptr, ChainWatcherLaserAssets::SphereMeshPath);
	UStaticMesh* RingSM   = LoadObject<UStaticMesh>(nullptr, ChainWatcherLaserAssets::ImpactRingMeshPath);
	UMaterialInterface* BeamMat    = LoadObject<UMaterialInterface>(nullptr, ChainWatcherLaserAssets::VoidLaserMatPath);
	UMaterialInterface* OrbMat     = LoadObject<UMaterialInterface>(nullptr, ChainWatcherLaserAssets::VoidOrbMatPath);
	UMaterialInterface* TendrilMat = LoadObject<UMaterialInterface>(nullptr, ChainWatcherLaserAssets::VoidTendrilMatPath);
	UMaterialInterface* RingMat    = LoadObject<UMaterialInterface>(nullptr, ChainWatcherLaserAssets::RuptureRingMatPath);

	if (LaserStreamsISM && (LineSM || CylSM))
	{
		LaserStreamsISM->SetStaticMesh(LineSM ? LineSM : CylSM);
		if (TendrilMat)
		{
			LaserStreamsMID = LaserStreamsISM->CreateDynamicMaterialInstance(0, TendrilMat);
		}
		LaserStreamPoses.Init(FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector), ChainWatcherLaserAssets::TotalStreamInstances);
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

	// Pre-allocate spatialized audio pair on game clients only (zero Dedicated Server cost)
	if (GetWorld() && GetWorld()->IsGameWorld() && !LaserSustainAudio)
	{
		LaserAttackSound = LoadObject<USoundBase>(nullptr, ChainWatcherLaserAssets::LaserAttackSndPath);
		LaserLoopSound   = LoadObject<USoundBase>(nullptr, ChainWatcherLaserAssets::LaserLoopSndPath);
		LaserTailSound   = LoadObject<USoundBase>(nullptr, ChainWatcherLaserAssets::LaserTailSndPath);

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
			V->AttenuationOverrides.AttenuationShapeExtents = FVector(480.f, 0.f, 0.f);
			V->AttenuationOverrides.FalloffDistance = 3500.f;
			V->RegisterComponent();
			return V;
		};
		LaserSustainAudio = MakeVoice(TEXT("ChainWatcherLaserSustainVoice"));
		LaserEdgeAudio    = MakeVoice(TEXT("ChainWatcherLaserEdgeVoice"));
		if (LaserLoopSound)
		{
			LaserSustainAudio->SetSound(LaserLoopSound);
		}
	}
}

void AChainWatcherMonster::HideLaserVisualsLocal(bool bPlayTailAudio)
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

	if (UChainWatcherAnimInstance* Anim = GetWatcherAnimInstance())
	{
		Anim->SetLaserShakeState(0.f, 0.f, 0.f, LaserLocalVisualClock);
	}
}

void AChainWatcherMonster::UpdateLanternToEyeChargeStreamsLocal(const FVector& EyeMuzzle, float ChargeAlpha, float ClockSec)
{
	if (!LaserStreamsISM || LaserStreamPoses.Num() < ChainWatcherLaserAssets::TotalStreamInstances) return;

	// Sample live world positions of all 6 gothic iron lanterns so arcane-void energy visibly
	// pours UP out of the lifted 6-lantern grape cluster straight into the giant eyeball!
	FVector LanternPts[6];
	const FTransform ActorTf = GetActorTransform();
	const USkeletalMeshComponent* Skel = GetMesh();
	for (int32 b = 0; b < 6; ++b)
	{
		if (Skel && Skel->DoesSocketExist(FName(ChainWatcherLaserAssets::LanternBoneNames[b])))
		{
			LanternPts[b] = Skel->GetSocketLocation(FName(ChainWatcherLaserAssets::LanternBoneNames[b])) + FVector(0.f, 0.f, -18.f);
		}
		else
		{
			LanternPts[b] = ActorTf.TransformPosition(ChainWatcherLaserAssets::FallbackLanternOffsets[b]);
		}
	}

	const FVector Fwd = GetActorForwardVector();
	const FVector Right = GetActorRightVector();
	const FVector Up = FVector::UpVector;

	LaserStreamsISM->SetWorldLocation(EyeMuzzle);
	if (LaserStreamsMID)
	{
		LaserStreamsMID->SetScalarParameterValue(TEXT("Intensity"), 0.85f + 1.45f * ChargeAlpha * ChargeAlpha);
	}

	for (int32 i = 0; i < ChainWatcherLaserAssets::TotalStreamInstances; ++i)
	{
		const float Seed = FMath::Frac(float(i + 1) * 0.618034f);

		if (i < ChainWatcherLaserAssets::ChargeLanternStreams)
		{
			// 72 curved Bezier void streams siphoning from all 6 gothic iron lanterns -> giant eyeball!
			const int32 LIdx = i % 6;
			const FVector P0 = LanternPts[LIdx] - EyeMuzzle; // Local to EyeMuzzle
			const float Speed = 1.50f + 1.15f * Seed + 1.10f * ChargeAlpha;
			const float T = FMath::Frac(ClockSec * Speed + float(i) * 0.754878f);
			const float U = FMath::Pow(T, 1.42f);

			const float SwirlAng = float(LIdx) * 1.05f + ClockSec * (2.6f + 1.8f * ChargeAlpha) + U * 1.8f;
			const FVector Lateral = Right * FMath::Cos(SwirlAng) + Up * FMath::Sin(SwirlAng);
			const float ArchBulge = (14.f + 16.f * Seed) * (1.f - 0.50f * U);
			const FVector P1 = P0 * 0.52f + Fwd * (34.f + 18.f * Seed) + Up * (18.f + 12.f * Seed) + Lateral * ArchBulge;

			const float InvU = 1.f - U;
			const FVector Pos = (InvU * InvU) * P0 + (2.f * InvU * U) * P1;
			const FVector Tang = (2.f * InvU) * (P1 - P0) - (2.f * U) * P1;
			const FVector Dir = Tang.GetSafeNormal(UE_SMALL_NUMBER, -P0.GetSafeNormal());

			const float Env = FMath::Sin(T * PI);
			const float Len = FMath::Lerp(42.f, 16.f, U) * (0.62f + 0.48f * ChargeAlpha) * (0.55f + 0.45f * Env);
			const float Wid = (0.68f + 1.00f * ChargeAlpha) * (0.68f + 0.45f * Seed) * Env;
			LaserStreamPoses[i] = FTransform(Dir.ToOrientationQuat(), Pos, FVector(Len, Wid, Wid));
		}
		else
		{
			// 24 swirling violet vortex wisps condensing around the giant eyeball cornea!
			const int32 LocalIdx = i - ChainWatcherLaserAssets::ChargeLanternStreams;
			const float Phase = FMath::Frac(ClockSec * (3.2f + 1.4f * Seed) + float(LocalIdx) * 0.417f);
			const float Ease = Phase * Phase;
			const float Ang = float(LocalIdx) * 2.39996f + ClockSec * 6.8f + Ease * 2.6f;
			const FVector Out = (Right * FMath::Cos(Ang) + Up * FMath::Sin(Ang) + Fwd * (0.18f + 0.32f * Seed)).GetSafeNormal();
			const FVector Swirl = FVector::CrossProduct(Fwd, Out).GetSafeNormal();
			const float Rad = FMath::Lerp(56.f - 20.f * ChargeAlpha, 6.f, Ease);
			const FVector Dir = (-Out * 0.55f + Swirl * 0.95f).GetSafeNormal();
			const float Env = FMath::Sin(Phase * PI);
			const float Len = (16.f + 22.f * ChargeAlpha) * Env;
			const float Wid = (0.78f + 1.08f * ChargeAlpha) * Env;
			LaserStreamPoses[i] = FTransform(Dir.ToOrientationQuat(), Out * Rad, FVector(Len, Wid, Wid));
		}
	}

	LaserStreamsISM->BatchUpdateInstancesTransforms(0, LaserStreamPoses, false, true, true);
}

void AChainWatcherMonster::UpdateLaserFireStreamsLocal(const FVector& EyeMuzzle, const FVector& Dir, float Length, float FireElapsed, bool bHitSolid)
{
	if (!LaserStreamsISM || LaserStreamPoses.Num() < ChainWatcherLaserAssets::TotalStreamInstances) return;

	FVector LanternPts[6];
	const FTransform ActorTf = GetActorTransform();
	const USkeletalMeshComponent* Skel = GetMesh();
	for (int32 b = 0; b < 6; ++b)
	{
		if (Skel && Skel->DoesSocketExist(FName(ChainWatcherLaserAssets::LanternBoneNames[b])))
		{
			LanternPts[b] = Skel->GetSocketLocation(FName(ChainWatcherLaserAssets::LanternBoneNames[b])) + FVector(0.f, 0.f, -18.f);
		}
		else
		{
			LanternPts[b] = ActorTf.TransformPosition(ChainWatcherLaserAssets::FallbackLanternOffsets[b]);
		}
	}

	const FVector Up = FVector::CrossProduct(Dir, GetActorRightVector()).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	const FVector Right = FVector::CrossProduct(Up, Dir).GetSafeNormal();

	LaserStreamsISM->SetWorldLocation(EyeMuzzle);
	if (LaserStreamsMID)
	{
		LaserStreamsMID->SetScalarParameterValue(TEXT("Intensity"), 2.15f + 0.85f * LiveLaserPulseBeat);
	}

	const int32 HelixEnd = ChainWatcherLaserAssets::FireLanternStreams + ChainWatcherLaserAssets::FireHelixStreams;
	for (int32 i = 0; i < ChainWatcherLaserAssets::TotalStreamInstances; ++i)
	{
		const float Seed = FMath::Frac(float(i + 1) * 0.618034f);

		if (i < ChainWatcherLaserAssets::FireLanternStreams)
		{
			// 32 continuous lantern-to-eye siphon streams feeding the sustained beam
			const int32 LIdx = i % 6;
			const FVector P0 = LanternPts[LIdx] - EyeMuzzle;
			const float T = FMath::Frac(FireElapsed * (2.5f + 1.2f * Seed) + float(i) * 0.754878f);
			const float U = T * T;
			const FVector P1 = P0 * 0.50f + Dir * (24.f + 16.f * Seed) + FVector::UpVector * 16.f;
			const float InvU = 1.f - U;
			const FVector Pos = (InvU * InvU) * P0 + (2.f * InvU * U) * P1;
			const FVector Tang = (2.f * InvU) * (P1 - P0) - (2.f * U) * P1;
			const FVector Axis = Tang.GetSafeNormal(UE_SMALL_NUMBER, -P0.GetSafeNormal());
			const float Env = FMath::Sin(T * PI);
			const float Wid = (0.90f + 0.62f * Seed) * Env;
			LaserStreamPoses[i] = FTransform(Axis.ToOrientationQuat(), Pos, FVector(36.f * Env, Wid, Wid));
		}
		else if (i < HelixEnd)
		{
			// 24 corkscrewing electric-violet plasma arcs hugging the beam shaft
			const int32 HIdx = i - ChainWatcherLaserAssets::FireLanternStreams;
			const float P = FMath::Frac(FireElapsed * (2.3f + 1.0f * Seed) + float(HIdx) * 0.371f);
			const float Ang = float(HIdx) * 2.39996f + P * 11.5f - FireElapsed * 8.0f;
			float S, C;
			FMath::SinCos(&S, &C, Ang);
			const FVector RadDir = Right * C + Up * S;
			const FVector TanDir = Up * C - Right * S;
			const float Rad = EyeLaserBeamRadius * (0.78f + 0.34f * Seed);
			const float DistAlong = FMath::Lerp(22.f, FMath::Max(40.f, Length - 18.f), P);
			const FVector Axis = (Dir * 0.94f + TanDir * 0.32f).GetSafeNormal();
			const float Env = FMath::Sin(P * PI);
			const float Span = FMath::Clamp(Length * 0.08f, 28.f, 60.f) * Env;
			const float Wid = (0.90f + 0.80f * Seed) * Env;
			LaserStreamPoses[i] = FTransform(Axis.ToOrientationQuat(), Dir * DistAlong + RadDir * Rad, FVector(Span, Wid, Wid));
		}
		else if (bHitSolid)
		{
			// 40 plasma splash sparks bursting off the laser impact point
			const int32 SIdx = i - HelixEnd;
			const float P = FMath::Frac(FireElapsed * (3.2f + 1.6f * Seed) + float(SIdx) * 0.523f);
			const float Ang = float(SIdx) * 2.39996f + FireElapsed * 1.4f;
			float S, C;
			FMath::SinCos(&S, &C, Ang);
			const FVector RadDir = Right * C + Up * S;
			const float SplashR = 14.f + (64.f + 50.f * Seed) * P;
			const float BackOff = 10.f + (20.f + 42.f * Seed) * P;
			const FVector Axis = (RadDir - Dir * (0.35f + 0.45f * Seed)).GetSafeNormal();
			const float Env = FMath::Sin(P * PI);
			const float Span = (20.f + 24.f * Seed) * (1.f - 0.35f * P);
			const float Wid = (0.98f + 0.98f * Seed) * Env;
			LaserStreamPoses[i] = FTransform(Axis.ToOrientationQuat(), Dir * FMath::Max(10.f, Length - BackOff) + RadDir * SplashR, FVector(Span, Wid, Wid));
		}
		else
		{
			LaserStreamPoses[i] = FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector);
		}
	}

	LaserStreamsISM->BatchUpdateInstancesTransforms(0, LaserStreamPoses, false, true, true);
}

void AChainWatcherMonster::UpdateLaserAudioLocal(bool bCharging, bool bFiring, float ChargeAlpha, float FireElapsed, const FVector& EyeMuzzle)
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

			constexpr float FirePitch = 0.88f;
			LaserSustainAudio->SetPitchMultiplier(FirePitch);
			LaserSustainAudio->SetVolumeMultiplier(0.90f);
			LaserEdgeAudio->SetPitchMultiplier(FirePitch);
			LaserEdgeAudio->SetVolumeMultiplier(0.92f);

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
				LaserSustainAudio->FadeIn(bPlayOnset ? 0.24f : 0.06f, 1.0f,
					FMath::Fmod(Cursor, ChainWatcherLaserAssets::LaserLoopSeconds), EAudioFaderCurve::Sin);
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
				LaserSustainAudio->FadeIn(0.24f, 0.34f, 0.0f, EAudioFaderCurve::Sin);
			}
		}
		LaserSustainAudio->SetPitchMultiplier(FMath::Lerp(0.58f, 0.96f, ChargeAlpha * ChargeAlpha));
		LaserSustainAudio->SetVolumeMultiplier(FMath::Lerp(0.26f, 0.70f, ChargeAlpha));
		return;
	}

	if (bLaserAudioChargeActive || bLaserAudioFireActive)
	{
		StopLaserAudioLocal(bLaserAudioFireActive);
	}
}

void AChainWatcherMonster::StopLaserAudioLocal(bool bWithTail)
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
		LaserEdgeAudio->SetPitchMultiplier(0.88f);
		LaserEdgeAudio->SetVolumeMultiplier(0.86f);
		LaserEdgeAudio->FadeIn(0.03f, 0.92f, 0.f, EAudioFaderCurve::Sin);
	}
	else
	{
		LaserEdgeAudio->FadeOut(0.10f, 0.f);
	}
}

void AChainWatcherMonster::ApplyLocalBeamImpactCameraTremor(const FVector& EyeMuzzle, const FVector& BeamEnd, float PulseBeat, float DeltaSeconds)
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
		if (DistToBeam > 900.f) continue;

		const float Proximity = FMath::Square(1.f - FMath::Clamp(DistToBeam / 900.f, 0.f, 1.f));
		const float ShakeAmp = Proximity * (0.24f + 0.48f * PulseBeat) * FMath::Min(DeltaSeconds * 60.f, 1.5f);
		const float PitchJolt = FMath::Sin(LaserLocalVisualClock * 58.f) * ShakeAmp * 0.20f;
		const float YawJolt   = FMath::Cos(LaserLocalVisualClock * 47.f + 0.7f) * ShakeAmp * 0.14f;
		PC->AddPitchInput(PitchJolt);
		PC->AddYawInput(YawJolt);
	}
}

void AChainWatcherMonster::UpdateLaserPresentationLocal(float DeltaSeconds)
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
			|| (LaserEyeOrbMesh && LaserEyeOrbMesh->IsVisible())
			|| (LaserImpactOrbMesh && LaserImpactOrbMesh->IsVisible())
			|| (LaserImpactRingMesh && LaserImpactRingMesh->IsVisible())
			|| (LaserImpactLight && LaserImpactLight->IsVisible()))
		{
			HideLaserVisualsLocal(!IsMonsterDead());
		}
		return;
	}

	LaserLocalVisualClock += DeltaSeconds;
	const float Age = FMath::Max(0.f, float(ServerClock() - LaserState.StartServerTime));
	const float FireEndAge = EyeLaserChargeDuration + EyeLaserFireDuration;

	const bool bInCharge = (Age < EyeLaserChargeDuration)
		|| (!LaserState.bFiring && Age < EyeLaserChargeDuration + 0.25f);
	const bool bInFire = LaserState.bFiring && (Age >= EyeLaserChargeDuration) && (Age < FireEndAge);
	const bool bInRecover = !bInCharge && !bInFire;

	const float ChargeAlpha = bInCharge
		? FMath::Clamp(Age / FMath::Max(0.1f, EyeLaserChargeDuration), 0.f, 1.f)
		: 0.f;
	const float FireElapsed = bInFire ? FMath::Max(0.f, Age - EyeLaserChargeDuration) : 0.f;
	const float RecoverAlpha = bInRecover
		? FMath::Clamp(1.f - (Age - FireEndAge) / FMath::Max(0.1f, EyeLaserRecoverDuration), 0.f, 1.f)
		: 0.f;

	const float PulseBeat = bInFire
		? FMath::Square(1.f - FMath::Frac(FireElapsed / FMath::Max(0.05f, EyeLaserTickInterval)))
		: 0.f;

	LiveLaserChargeAlpha = bInCharge ? ChargeAlpha : 0.f;
	LiveLaserFireAlpha   = bInFire ? 1.f : (bInRecover ? RecoverAlpha * 0.45f : 0.f);
	LiveLaserPulseBeat   = PulseBeat;

	if (UChainWatcherAnimInstance* Anim = GetWatcherAnimInstance())
	{
		Anim->SetLaserShakeState(LiveLaserChargeAlpha, LiveLaserFireAlpha, LiveLaserPulseBeat, LaserLocalVisualClock);
	}

	const FVector EyeMuzzle = GetMagicEyeMuzzleLocation();
	UpdateLaserAudioLocal(bInCharge, bInFire, ChargeAlpha, FireElapsed, EyeMuzzle);

	// 1) Swelling Giant Eyeball convergence orb
	if (LaserEyeOrbMesh)
	{
		const float OrbScale = bInCharge
			? FMath::Lerp(0.12f, 0.78f, ChargeAlpha * ChargeAlpha) * (0.94f + 0.06f * FMath::Sin(LaserLocalVisualClock * 32.f))
			: (bInFire
				? (0.86f + 0.20f * PulseBeat)
				: (0.64f * RecoverAlpha));
		LaserEyeOrbMesh->SetWorldLocation(EyeMuzzle);
		LaserEyeOrbMesh->SetWorldScale3D(FVector(FMath::Max(0.02f, OrbScale)));
		LaserEyeOrbMesh->SetVisibility(OrbScale > 0.03f);
		if (LaserEyeOrbMID)
		{
			const float OrbI = bInCharge ? (0.85f + 1.65f * ChargeAlpha) : (bInFire ? (2.30f + 0.85f * PulseBeat) : (1.20f * RecoverAlpha));
			LaserEyeOrbMID->SetScalarParameterValue(TEXT("Intensity"), OrbI);
		}
	}

	// 2) Phase-specific Beam & 6-Lantern Siphon Energy Streams
	if (bInCharge)
	{
		if (LaserBeamMesh) LaserBeamMesh->SetVisibility(false);
		if (LaserImpactOrbMesh) LaserImpactOrbMesh->SetVisibility(false);
		if (LaserImpactLight) { LaserImpactLight->SetIntensity(0.f); LaserImpactLight->SetVisibility(false); }
		if (LaserImpactRingMesh)
		{
			const float IntakeCycle = FMath::Frac(ChargeAlpha * 2.2f);
			const float IntakeScale = FMath::Lerp(2.20f, 0.32f, FMath::Pow(IntakeCycle, 1.35f));
			const FVector FwdAim = FVector(LaserState.AimDir).GetSafeNormal(UE_SMALL_NUMBER, GetActorForwardVector());
			LaserImpactRingMesh->SetWorldLocation(EyeMuzzle + FwdAim * FMath::Lerp(28.f, 4.f, IntakeCycle));
			LaserImpactRingMesh->SetWorldRotation(FRotationMatrix::MakeFromZ(FwdAim).ToQuat() * FQuat(FVector::UpVector, LaserLocalVisualClock * 3.5f));
			LaserImpactRingMesh->SetWorldScale3D(FVector(IntakeScale, IntakeScale, 0.40f));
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
			UpdateLanternToEyeChargeStreamsLocal(EyeMuzzle, ChargeAlpha, LaserLocalVisualClock);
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
		const bool bHitSolid = bLit && (Len < EyeLaserMaxRange - 6.f);

		if (LaserBeamMesh)
		{
			LaserBeamMesh->SetVisibility(bLit);
			if (bLit)
			{
				const FVector Dir = Seg / Len;
				const float Thickness = ((EyeLaserBeamRadius * 1.16f) / 50.f) * (1.0f + 0.14f * PulseBeat);
				LaserBeamMesh->SetWorldTransform(FTransform(
					FRotationMatrix::MakeFromZ(Dir).ToQuat(),
					EyeMuzzle + Seg * 0.5f,
					FVector(Thickness, Thickness, Len / 100.f)));
				if (LaserBeamMID)
				{
					LaserBeamMID->SetScalarParameterValue(TEXT("PulseOffset"), Len * 0.5f - FireElapsed * 840.f);
					LaserBeamMID->SetScalarParameterValue(TEXT("Intensity"), 1.15f + 0.42f * PulseBeat);
				}

				if (LaserStreamsISM)
				{
					LaserStreamsISM->SetVisibility(true);
					UpdateLaserFireStreamsLocal(EyeMuzzle, Dir, Len, FireElapsed, bHitSolid);
				}

				if (LaserImpactOrbMesh)
				{
					LaserImpactOrbMesh->SetVisibility(bHitSolid);
					if (bHitSolid)
					{
						LaserImpactOrbMesh->SetWorldLocation(SmoothedClientBeamEnd - Dir * 8.f);
						LaserImpactOrbMesh->SetWorldScale3D(FVector(1.00f + 0.25f * PulseBeat));
						if (LaserImpactOrbMID)
						{
							LaserImpactOrbMID->SetScalarParameterValue(TEXT("Intensity"), 2.0f + 0.85f * PulseBeat);
						}
					}
				}
				if (LaserImpactRingMesh)
				{
					LaserImpactRingMesh->SetVisibility(bHitSolid);
					if (bHitSolid)
					{
						const float RingCycle = FMath::Frac(FireElapsed / FMath::Max(0.05f, EyeLaserTickInterval));
						const float RingScale = FMath::Lerp(0.42f, 1.62f, 1.f - FMath::Pow(1.f - RingCycle, 2.2f));
						LaserImpactRingMesh->SetWorldLocation(SmoothedClientBeamEnd - Dir * 6.f);
						LaserImpactRingMesh->SetWorldRotation(FRotationMatrix::MakeFromZ(-Dir).ToQuat() * FQuat(FVector::UpVector, FireElapsed * 5.f));
						LaserImpactRingMesh->SetWorldScale3D(FVector(RingScale, RingScale, 0.52f));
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
						LaserImpactLight->SetIntensity(2.20f + 1.05f * PulseBeat);
					}
				}

				ApplyLocalBeamImpactCameraTremor(EyeMuzzle, SmoothedClientBeamEnd, PulseBeat, DeltaSeconds);
			}
		}
		return;
	}

	// Recover fadeout (0.65 s)
	if (LaserBeamMesh) LaserBeamMesh->SetVisibility(false);
	if (LaserStreamsISM) LaserStreamsISM->SetVisibility(false);
	if (LaserImpactOrbMesh) LaserImpactOrbMesh->SetVisibility(false);
	if (LaserImpactRingMesh) LaserImpactRingMesh->SetVisibility(false);
	if (LaserImpactLight)
	{
		LaserImpactLight->SetIntensity(1.4f * RecoverAlpha * RecoverAlpha);
		LaserImpactLight->SetVisibility(RecoverAlpha > 0.04f);
	}
}
