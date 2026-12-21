#include "AshenHornbearerAttacks.h"

#include "DemolisherBombProjectile.h"
#include "FPSCombatHealthComponent.h"
#include "MonsterGroundSupport.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Skills/FireMagicArea.h"
#include "../Skills/FPSFireballProjectile.h"
#include "../Skills/FPSIceWall.h"
#include "../Skills/FireMagicDamage.h"
#include "../Skills/IceWallLandingCameraShake.h"
#include "../Skills/MagicOcclusion.h"
#include "../Skills/MeteorAssets.h"
#include "../Weapons/ThermalTargetSubsystem.h"
#include "../Weapons/Throwables/M440IncendiaryFX.h"
#include "../Weapons/Throwables/ThrowableTypes.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "../WorldGeneration/GrassDeform/GrassDeformSubsystem.h"
#include "../WorldGeneration/VillagePresentationView.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace AshenAttackAssets
{
// Approved AlwaysCook Boss & Fireball Volumetric Niagara / Audio assets (reused cleanly from GantryWinchJuggernaut & Skills/Fireball!)
constexpr const TCHAR* FireballChargeVortexPath =
	TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/VFX/NS_JuggernautFireballCharge.NS_JuggernautFireballCharge");
constexpr const TCHAR* FireballTrailPath =
	TEXT("/Game/Monsters/MineZombies/GantryWinchJuggernaut/VFX/NS_JuggernautFireballTrail.NS_JuggernautFireballTrail");
constexpr const TCHAR* FireballCorePath =
	TEXT("/Game/Skills/Fireball/NS_FireballSlowBurnCore.NS_FireballSlowBurnCore");
constexpr const TCHAR* FireballImpactPath =
	TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/NS_FireballImpactRealistic.NS_FireballImpactRealistic");
constexpr const TCHAR* FireballWaveMatPath =
	TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/M_FireballHeatShockwave.M_FireballHeatShockwave");
constexpr const TCHAR* FireballImpactSfxPath =
	TEXT("/Game/Skills/Fireball/ImpactRealistic20260914/S_FireballImpactLayered.S_FireballImpactLayered");
constexpr const TCHAR* FireballMoltenUpgradePath =
	TEXT("/Game/Skills/Fireball/MoltenCore20261128/NS_FireballMoltenUpgrade.NS_FireballMoltenUpgrade");

constexpr float BrazierFireballSpeedCmS    = 1780.f;
constexpr float BrazierFireballSweepRadCm  = 28.f;
constexpr float BrazierFireballBaseRadCm   = 210.f;
constexpr float BrazierFireballCoreScale   = 1.24f; // Sleek twin-bowl proportion (~75% of Juggernaut's giant single crusher orb)
constexpr float BrazierBowlHoverZCm        = 22.f;

bool IsDedicatedServerRuntime(const AActor* Actor)
{
	if (!Actor) return IsRunningDedicatedServer();
	if (Actor->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return true;
	}
	if (const UGameInstance* GI = Actor->GetGameInstance())
	{
		if (GI->IsDedicatedServerInstance())
		{
			return true;
		}
	}
	return false;
}

void TriggerLocalCameraShake(UWorld* World, const FVector& Origin, float MaxDistCm, float PeakScale)
{
	if (!World || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	if (const UGameInstance* GI = World->GetGameInstance(); GI && GI->IsDedicatedServerInstance())
	{
		return;
	}
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		APlayerController* PC = It->Get();
		if (!PC || !PC->IsLocalController() || !PC->PlayerCameraManager)
		{
			continue;
		}
		const APawn* P = PC->GetPawn();
		const FVector ViewLoc = P ? P->GetActorLocation() : PC->PlayerCameraManager->GetCameraLocation();
		const float Dist = float(FVector::Dist(ViewLoc, Origin));
		if (Dist < MaxDistCm)
		{
			const float Falloff = FMath::Square(1.f - Dist / FMath::Max(1.f, MaxDistCm));
			const float Scale = PeakScale * Falloff;
			if (Scale > 0.08f)
			{
				PC->PlayerCameraManager->StartCameraShake(UIceWallLandingCameraShake::StaticClass(), Scale);
			}
		}
	}
}
} // namespace AshenAttackAssets

// ============================================================================
// AAshenChargeFireTrail (Single Replicated M-440 Incendiary Corridor per Charge)
// ============================================================================
AAshenChargeFireTrail::AAshenChargeFireTrail()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickInterval = 0.05f; // 20Hz smooth sliding fire audio & server DoT cadence
	bReplicates = true;
	SetReplicateMovement(false);
	bAlwaysRelevant = true;
	SetNetUpdateFrequency(20.f);
	SetCanBeDamaged(false);

	RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
	RootComponent = RootScene;

	BurnLoopAudio = CreateDefaultSubobject<UAudioComponent>(TEXT("BurnLoopAudio"));
	BurnLoopAudio->SetupAttachment(RootScene);
	BurnLoopAudio->bAutoActivate = false;
	BurnLoopAudio->bAutoDestroy = false;
	BurnLoopAudio->bOverrideAttenuation = true;
	BurnLoopAudio->AttenuationOverrides.bAttenuate = true;
	BurnLoopAudio->AttenuationOverrides.bSpatialize = true;
	BurnLoopAudio->AttenuationOverrides.FalloffDistance = 1950.f;
}

void AAshenChargeFireTrail::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	if (!bIncludeVisuals)
	{
		return;
	}
	auto Add = [&Out](const TCHAR* P)
	{
		const FSoftObjectPath SP(P);
		if (SP.IsValid()) Out.AddUnique(SP);
	};
	// AlwaysCook all M-440 Incendiary ground-fire stack assets (MoltenPool, NS_MeteorGroundFireR8, ISM Sparks, BillowSmoke, Scorch, 48kHz Audio)
	Add(ThrowableAssets::MeshM440MoltenDisc);
	Add(ThrowableAssets::MatM440MoltenPool);
	Add(ThrowableAssets::MeshM440SparkShard);
	Add(ThrowableAssets::MatM440SparkShard);
	Add(ThrowableAssets::MeshShockRingDisc);
	Add(ThrowableAssets::MatGroundMistRing);
	Add(ThrowableAssets::MeshSmokePlume);
	Add(ThrowableAssets::MatBlastFireball);
	Add(ThrowableAssets::MatBillowSmoke);
	Add(ThrowableAssets::NiagaraGroundFire);
	Add(ThrowableAssets::NiagaraSparkBurst);
	Add(ThrowableAssets::MatHeatShockwave);
	Add(ThrowableAssets::SoundThermiteIgnite);
	Add(ThrowableAssets::SoundFireZoneLoop);
	Add(ThrowableAssets::SoundAttenFire);
	Add(MeteorSpellAssets::Scorch);
}

void AAshenChargeFireTrail::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AAshenChargeFireTrail, TrailStartServerTime);
	DOREPLIFETIME(AAshenChargeFireTrail, NodeRadiusCm);
	DOREPLIFETIME(AAshenChargeFireTrail, NodeDurationSec);
	DOREPLIFETIME(AAshenChargeFireTrail, bTrailEnded);
	DOREPLIFETIME(AAshenChargeFireTrail, Nodes);
}

double AAshenChargeFireTrail::ServerClock() const
{
	const UWorld* World = GetWorld();
	if (!World) return 0.0;
	const AGameStateBase* GS = World->GetGameState();
	return GS ? GS->GetServerWorldTimeSeconds() : World->GetTimeSeconds();
}

void AAshenChargeFireTrail::InitTrailAuthority(
	APawn* InBoss,
	float InNodeRadiusCm,
	float InNodeDurationSec,
	float InContactDamage,
	float InBurnMagicAttack,
	int32 InBurnStacks)
{
	BossPawn = InBoss;
	BossController = InBoss ? InBoss->GetController() : nullptr;
	NodeRadiusCm = FMath::Clamp(InNodeRadiusCm, 140.f, 300.f);
	NodeDurationSec = FMath::Clamp(InNodeDurationSec, 2.0f, 12.0f);
	ContactDamage = FMath::Max(1.f, InContactDamage);
	BurnMagicAttack = FMath::Max(1.f, InBurnMagicAttack);
	BurnStacksPerTick = FMath::Clamp(InBurnStacks, 1, 3);
	TrailStartServerTime = ServerClock();
	bTrailEnded = false;

	SetOwner(InBoss);
	SetInstigator(InBoss);
	if (InBoss && InBoss->ActorHasTag(TEXT("DevelopmentSpawned")))
	{
		Tags.AddUnique(TEXT("DevelopmentSpawned"));
	}
	SetLifeSpan(NodeDurationSec + 8.0f); // Safety net; tightened cleanly inside EndTrailAuthority()
	ForceNetUpdate();
}

void AAshenChargeFireTrail::AddTrailNodeAuthority(const FVector& WorldFloorPoint, const FVector& WorldFloorNormal)
{
	if (!HasAuthority() || bTrailEnded || Nodes.Num() >= MaxTrailNodes)
	{
		return;
	}
	const float SpawnAge = FMath::Max(0.f, float(ServerClock() - TrailStartServerTime));
	FAshenFireTrailNode NewNode;
	NewNode.Location = WorldFloorPoint;
	NewNode.Normal = WorldFloorNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	NewNode.SpawnAge = SpawnAge;
	Nodes.Add(NewNode);

	if (!AshenAttackAssets::IsDedicatedServerRuntime(this))
	{
		SyncNodeVisualsLocal();
	}
	ForceNetUpdate();
}

void AAshenChargeFireTrail::EndTrailAuthority()
{
	if (!HasAuthority() || bTrailEnded)
	{
		return;
	}
	bTrailEnded = true;
	const float TrailAge = FMath::Max(0.f, float(ServerClock() - TrailStartServerTime));
	const float LastSpawn = Nodes.IsEmpty() ? 0.f : Nodes.Last().SpawnAge;
	const float Remaining = FMath::Max(0.35f, (LastSpawn + NodeDurationSec + 0.60f) - TrailAge);
	SetLifeSpan(Remaining);
	ForceNetUpdate();
}

void AAshenChargeFireTrail::BeginPlay()
{
	Super::BeginPlay();
	if (AshenAttackAssets::IsDedicatedServerRuntime(this))
	{
		if (BurnLoopAudio)
		{
			BurnLoopAudio->Stop();
			BurnLoopAudio->SetComponentTickEnabled(false);
		}
		return;
	}

	EnsureVisualAssetsLoadedLocal();
	SyncNodeVisualsLocal();
}

void AAshenChargeFireTrail::EndPlay(const EEndPlayReason::Type Reason)
{
	if (BurnLoopAudio)
	{
		BurnLoopAudio->Stop();
	}
	// Let spawned M-440 client patches finish their natural smoldering ember/smoke cool-down unless world is ending!
	if (Reason == EEndPlayReason::EndPlayInEditor || Reason == EEndPlayReason::Quit || Reason == EEndPlayReason::LevelTransition)
	{
		for (TWeakObjectPtr<AM440IncendiaryFX>& WeakFx : SpawnedPatches)
		{
			if (AM440IncendiaryFX* Fx = WeakFx.Get(); IsValid(Fx))
			{
				Fx->Destroy();
			}
		}
	}
	NodePatchSpawned.Reset();
	SpawnedPatches.Reset();
	Super::EndPlay(Reason);
}

void AAshenChargeFireTrail::EnsureVisualAssetsLoadedLocal()
{
	if (bVisualAssetsLoaded || AshenAttackAssets::IsDedicatedServerRuntime(this))
	{
		return;
	}
	bVisualAssetsLoaded = true;
	BurnLoopSfxAsset    = LoadObject<USoundBase>(nullptr, ThrowableAssets::SoundFireZoneLoop);
	FireAudioAttenAsset = LoadObject<USoundAttenuation>(nullptr, ThrowableAssets::SoundAttenFire);
	if (BurnLoopAudio && FireAudioAttenAsset)
	{
		BurnLoopAudio->bOverrideAttenuation = false;
		BurnLoopAudio->AttenuationSettings = FireAudioAttenAsset;
	}
}

void AAshenChargeFireTrail::OnRep_TrailStart()
{
	if (!AshenAttackAssets::IsDedicatedServerRuntime(this))
	{
		SyncNodeVisualsLocal();
	}
}

void AAshenChargeFireTrail::OnRep_Nodes()
{
	if (!AshenAttackAssets::IsDedicatedServerRuntime(this))
	{
		SyncNodeVisualsLocal();
	}
}

void AAshenChargeFireTrail::SyncNodeVisualsLocal()
{
	if (AshenAttackAssets::IsDedicatedServerRuntime(this))
	{
		return;
	}
	UWorld* World = GetWorld();
	if (!World || World->bIsTearingDown)
	{
		return;
	}
	// Replication-order guard: if Nodes arrived before TrailStartServerTime on a remote client, defer spawning
	// until TrailStartServerTime replicates so TrailAge never evaluates as (ServerClock - 0.0) and skips all patches!
	if (!HasAuthority() && TrailStartServerTime <= 0.0)
	{
		return;
	}
	EnsureVisualAssetsLoadedLocal();

	const float TrailAge = (TrailStartServerTime > 0.0)
		? FMath::Max(0.f, float(ServerClock() - TrailStartServerTime))
		: 0.f;
	if (NodePatchSpawned.Num() < Nodes.Num())
	{
		NodePatchSpawned.SetNumZeroed(Nodes.Num());
	}

	for (int32 I = 0; I < Nodes.Num(); ++I)
	{
		if (NodePatchSpawned[I])
		{
			continue;
		}
		NodePatchSpawned[I] = true;

		const FVector Loc = FVector(Nodes[I].Location);
		const FVector Norm = FVector(Nodes[I].Normal).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
		const float NodeAge = FMath::Max(0.f, TrailAge - Nodes[I].SpawnAge);
		if (NodeAge >= NodeDurationSec + 2.8f)
		{
			continue;
		}

		// Spawn exact approved M-440 Incendiary ground fire patch (MoltenPool + NS_MeteorGroundFireR8 + ISM Sparks + BillowSmoke + Scorch!)
		// Budget-gated along corridor: max 2 firelights (patches 0 & 3), 2 ignite sounds (patches 0 & 3), 1 light shake (patch 0),
		// and 1 shared sliding fire-sea audio loop owned by AAshenChargeFireTrail!
		const bool bAllowLight = (I == 0 || I == 3);
		const bool bAllowIgniteSfx = (I == 0 || I == 3);
		const bool bAllowShake = (I == 0);
		if (AM440IncendiaryFX* Patch = AM440IncendiaryFX::SpawnTrailPatchLocal(
			World,
			Loc,
			Norm,
			NodeRadiusCm,
			NodeDurationSec,
			NodeAge,
			bAllowLight,
			bAllowIgniteSfx,
			/*bAllowLoopAudio=*/false,
			bAllowShake))
		{
			SpawnedPatches.Add(Patch);
		}
	}

	// Start single shared sliding M-440 fire-sea roar loop when first active node ignites
	if (BurnLoopAudio && BurnLoopSfxAsset && !BurnLoopAudio->IsPlaying() && !Nodes.IsEmpty())
	{
		BurnLoopAudio->SetSound(BurnLoopSfxAsset);
		BurnLoopAudio->SetVolumeMultiplier(0.76f);
		BurnLoopAudio->SetPitchMultiplier(0.95f);
		BurnLoopAudio->Play();
	}
}

void AAshenChargeFireTrail::UpdateVisualsLocal(float DeltaSeconds, float TrailAge)
{
	if (AshenAttackAssets::IsDedicatedServerRuntime(this))
	{
		return;
	}
	UWorld* World = GetWorld();
	if (!World || World->bIsTearingDown)
	{
		return;
	}

	int32 FirstActive = INDEX_NONE;
	int32 LastActive = INDEX_NONE;
	float PeakFuel = 0.f;

	for (int32 I = 0; I < Nodes.Num(); ++I)
	{
		const float NodeAge = FMath::Max(0.f, TrailAge - Nodes[I].SpawnAge);
		const float Remaining = FMath::Max(0.f, NodeDurationSec - NodeAge);
		const float IgniteRamp = FMath::Clamp(NodeAge / 0.14f, 0.f, 1.f);
		const float Fuel = IgniteRamp * FMath::SmoothStep(0.f, 1.35f, Remaining);
		if (Remaining > 0.05f)
		{
			if (FirstActive == INDEX_NONE) FirstActive = I;
			LastActive = I;
			PeakFuel = FMath::Max(PeakFuel, Fuel);
		}
	}

	// Slide single spatialized M-440 fire-sea loop to the active burning patch closest to the local player!
	if (FirstActive != INDEX_NONE && LastActive != INDEX_NONE && PeakFuel > 0.02f)
	{
		if (BurnLoopAudio && BurnLoopAudio->IsPlaying())
		{
			FVector BestAudioPos = (FVector(Nodes[FirstActive].Location) + FVector(Nodes[LastActive].Location)) * 0.5f;
			FVector LocalEye = FVector::ZeroVector;
			double DummyScale = 1.0;
			if (VillagePresentationView::ClosestEye(*World, BestAudioPos, 1800.f, LocalEye, DummyScale))
			{
				double BestDistSq = TNumericLimits<double>::Max();
				for (int32 I = FirstActive; I <= LastActive; ++I)
				{
					const double DSq = FVector::DistSquared(FVector(Nodes[I].Location), LocalEye);
					if (DSq < BestDistSq)
					{
						BestDistSq = DSq;
						BestAudioPos = FVector(Nodes[I].Location) + FVector(0.f, 0.f, 25.f);
					}
				}
			}
			BurnLoopAudio->SetWorldLocation(BestAudioPos);
			BurnLoopAudio->SetVolumeMultiplier(0.76f * PeakFuel);
		}
	}
	else if (BurnLoopAudio && BurnLoopAudio->IsPlaying())
	{
		BurnLoopAudio->Stop();
	}
}

void AAshenChargeFireTrail::TickDamageAuthority(float DeltaSeconds, double Now, float TrailAge)
{
	DamageTickAccum += DeltaSeconds;
	if (DamageTickAccum < 0.25f)
	{
		return;
	}
	DamageTickAccum = 0.f;

	UWorld* World = GetWorld();
	if (!World || Nodes.IsEmpty())
	{
		return;
	}

	// Collect currently burning nodes and compute combined search sphere
	TArray<int32> ActiveIdx;
	ActiveIdx.Reserve(Nodes.Num());
	FVector MinPt(BIG_NUMBER), MaxPt(-BIG_NUMBER);
	for (int32 I = 0; I < Nodes.Num(); ++I)
	{
		const float NodeAge = TrailAge - Nodes[I].SpawnAge;
		if (NodeAge >= 0.f && NodeAge <= NodeDurationSec)
		{
			ActiveIdx.Add(I);
			const FVector P = FVector(Nodes[I].Location);
			MinPt = MinPt.ComponentMin(P);
			MaxPt = MaxPt.ComponentMax(P);
		}
	}
	if (ActiveIdx.IsEmpty())
	{
		return;
	}

	const FVector Center = (MinPt + MaxPt) * 0.5f;
	const float SearchRadius = float(FVector::Dist(Center, MaxPt)) + NodeRadiusCm + 75.f;
	APawn* Boss = BossPawn.Get();
	AActor* DamageCauser = IsValid(Boss) ? static_cast<AActor*>(Boss) : static_cast<AActor*>(this);

	// 1. Gently melt any blocking player Ice Walls intersecting the burning trail
	for (int32 Idx : ActiveIdx)
	{
		const FVector NodeLoc = FVector(Nodes[Idx].Location);
		TArray<FOverlapResult> WallHits;
		FCollisionQueryParams WallQ(SCENE_QUERY_STAT(AshenFireTrailIceWall), false, this);
		if (IsValid(Boss)) WallQ.AddIgnoredActor(Boss);
		World->OverlapMultiByChannel(WallHits, NodeLoc, FQuat::Identity, ECC_WorldDynamic, FCollisionShape::MakeSphere(NodeRadiusCm), WallQ);
		for (const FOverlapResult& Ov : WallHits)
		{
			if (AFPSIceWall* Wall = Cast<AFPSIceWall>(Ov.GetActor()); Wall && Wall->IsSolid() && !MeltedIceWalls.Contains(Wall))
			{
				MeltedIceWalls.Add(Wall);
				UGameplayStatics::ApplyDamage(Wall, ContactDamage * 2.0f, BossController.Get(), DamageCauser, UFireMagicDamage::StaticClass());
			}
		}
	}

	// 2. Unified per-victim 0.50s Fire Magic DoT + +1 Burn stack (overlapping nodes NEVER double-hit!)
	TArray<APawn*> Candidates;
	MonsterTargeting::GatherAreaOpponents(World, Center, SearchRadius, Candidates);

	for (APawn* Victim : Candidates)
	{
		if (!IsValid(Victim) || Victim == Boss || !MonsterTargeting::IsLivingOpponent(Victim))
		{
			continue;
		}
		if (const double* NextAllowed = NextVictimTickTime.Find(Victim); NextAllowed && Now < *NextAllowed)
		{
			continue;
		}

		float VicBodyR = 0.f;
		const FVector VicFeet = FireMagic::GroundPoint(Victim, &VicBodyR);
		bool bStandingInFire = false;
		FCollisionQueryParams FireOccQ(SCENE_QUERY_STAT(AshenFireTrailOcclusion), false, this);
		if (IsValid(Boss)) FireOccQ.AddIgnoredActor(Boss);
		FireOccQ.AddIgnoredActor(Victim);
		if (const APawn* VicBody = MonsterTargeting::ContactBody(Victim); VicBody && VicBody != Victim)
		{
			FireOccQ.AddIgnoredActor(VicBody);
		}
		for (int32 Idx : ActiveIdx)
		{
			const FVector NodeLoc = FVector(Nodes[Idx].Location);
			if (FVector::DistSquared2D(NodeLoc, VicFeet) <= FMath::Square(NodeRadiusCm + VicBodyR * 0.5f)
				&& FMath::Abs(VicFeet.Z - NodeLoc.Z) <= FireMagic::GroundBand)
			{
				FHitResult BlockHit;
				if (!MagicOcclusion::TraceBlocker(World, NodeLoc + FVector(0.f, 0.f, 28.f), VicFeet + FVector(0.f, 0.f, 42.f), FireOccQ, BlockHit, Boss))
				{
					bStandingInFire = true;
					break;
				}
			}
		}
		if (!bStandingInFire)
		{
			continue;
		}

		NextVictimTickTime.Add(Victim, Now + 0.50);
		const auto* Vitals = Victim->FindComponentByClass<UFPSCombatHealthComponent>();
		const float HealthBefore = Vitals ? Vitals->Health : 0.f;
		const float Applied = UGameplayStatics::ApplyDamage(
			Victim,
			ContactDamage,
			BossController.Get(),
			DamageCauser,
			UFireMagicDamage::StaticClass());
		const bool bBurnLanded = Vitals ? (!Vitals->IsDead() && Vitals->Health < HealthBefore) : (Applied > 0.f);
		if (bBurnLanded && MonsterTargeting::IsLivingOpponent(Victim))
		{
			UCombatStatusFormula::GetOrAdd(Victim)->AddBurn(DamageCauser, BurnMagicAttack, BurnStacksPerTick, 5.f);
		}
	}
}

void AAshenChargeFireTrail::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	const double Now = ServerClock();
	const float TrailAge = (TrailStartServerTime > 0.0) ? FMath::Max(0.f, float(Now - TrailStartServerTime)) : 0.f;

	if (HasAuthority())
	{
		TickDamageAuthority(DeltaSeconds, Now, TrailAge);
		if (bTrailEnded)
		{
			const float LastSpawn = Nodes.IsEmpty() ? 0.f : Nodes.Last().SpawnAge;
			if (TrailAge >= LastSpawn + NodeDurationSec + 0.60f)
			{
				Destroy();
				return;
			}
		}
	}

	if (!AshenAttackAssets::IsDedicatedServerRuntime(this))
	{
		if (NodePatchSpawned.Num() < Nodes.Num() && (HasAuthority() || TrailStartServerTime > 0.0))
		{
			SyncNodeVisualsLocal();
		}
		if (HasAuthority() || TrailStartServerTime > 0.0)
		{
			UpdateVisualsLocal(DeltaSeconds, TrailAge);
		}
	}
}

// ============================================================================
// AAshenBrazierFireball (Twin Antler Fire-Bowl Volumetric Fireball!)
// ============================================================================
AAshenBrazierFireball::AAshenBrazierFireball()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(true);
	bAlwaysRelevant = true;
	SetNetUpdateFrequency(40.f);
	SetCanBeDamaged(false);

	RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
	RootComponent = RootScene;

	auto MakeVFX = [this](const TCHAR* Name) -> UNiagaraComponent*
	{
		UNiagaraComponent* FX = CreateDefaultSubobject<UNiagaraComponent>(Name);
		FX->SetupAttachment(RootScene);
		FX->SetAutoActivate(false);
		FX->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		FX->SetCastShadow(false);
		FX->bAffectDistanceFieldLighting = false;
		FX->SetVisibleInRayTracing(false);
		FX->SetCullDistance(7000.f);
		FX->SetBoundsScale(4.0f);
		return FX;
	};
	CoreVFX         = MakeVFX(TEXT("CoreVFX"));
	ChargeVortexVFX = MakeVFX(TEXT("ChargeVortexVFX"));
	TrailVFX        = MakeVFX(TEXT("TrailVFX"));

	OrbLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("OrbLight"));
	OrbLight->SetupAttachment(RootScene);
	OrbLight->SetMobility(EComponentMobility::Movable);
	OrbLight->SetCastShadows(false);
	OrbLight->SetCastVolumetricShadow(false);
	OrbLight->SetUseInverseSquaredFalloff(false);
	OrbLight->SetIntensityUnits(ELightUnits::Unitless);
	OrbLight->SetLightFalloffExponent(7.0f);
	OrbLight->SetInverseExposureBlend(0.76f);
	OrbLight->SetLightColor(FLinearColor(1.0f, 0.45f, 0.10f));
	OrbLight->SetAttenuationRadius(460.f);
	OrbLight->SetSourceRadius(20.f);
	OrbLight->SetSoftSourceRadius(36.f);
	OrbLight->SetSpecularScale(0.24f);
	OrbLight->SetIntensity(0.f);
	OrbLight->SetVolumetricScatteringIntensity(0.f);
	OrbLight->bAffectTranslucentLighting = false;
	OrbLight->SetMaxDrawDistance(4600.f);
	OrbLight->MaxDistanceFadeRange = 600.f;

	ChargeAudio = CreateDefaultSubobject<UAudioComponent>(TEXT("ChargeAudio"));
	ChargeAudio->SetupAttachment(RootScene);
	ChargeAudio->bAutoActivate = false;
	ChargeAudio->bAutoDestroy = false;
	ChargeAudio->bOverrideAttenuation = true;
	ChargeAudio->AttenuationOverrides.bAttenuate = true;
	ChargeAudio->AttenuationOverrides.bSpatialize = true;
	ChargeAudio->AttenuationOverrides.FalloffDistance = 2200.f;
}

void AAshenBrazierFireball::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	if (!bIncludeVisuals)
	{
		return;
	}
	auto Add = [&Out](const TCHAR* P)
	{
		const FSoftObjectPath SP(P);
		if (SP.IsValid()) Out.AddUnique(SP);
	};
	Add(AshenAttackAssets::FireballChargeVortexPath);
	Add(AshenAttackAssets::FireballCorePath);
	Add(AshenAttackAssets::FireballTrailPath);
	Add(AshenAttackAssets::FireballImpactPath);
	Add(AshenAttackAssets::FireballWaveMatPath);
	Add(AshenAttackAssets::FireballImpactSfxPath);
	Add(AshenAttackAssets::FireballMoltenUpgradePath);
	Add(MeteorSpellAssets::BurnSound);
	Add(MeteorSpellAssets::CastSound);
	Add(MeteorSpellAssets::Scorch);
	Add(ThrowableAssets::SoundAttenFire);
}

void AAshenBrazierFireball::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AAshenBrazierFireball, ShooterBoss);
	DOREPLIFETIME(AAshenBrazierFireball, BowlSocketName);
	DOREPLIFETIME(AAshenBrazierFireball, ChargeStartServerTime);
	DOREPLIFETIME(AAshenBrazierFireball, ChargeDurationSec);
	DOREPLIFETIME(AAshenBrazierFireball, LaunchServerTime);
	DOREPLIFETIME(AAshenBrazierFireball, ExplodeServerTime);
	DOREPLIFETIME(AAshenBrazierFireball, LaunchOrigin);
	DOREPLIFETIME(AAshenBrazierFireball, LaunchVelocity);
	DOREPLIFETIME(AAshenBrazierFireball, GravityCmS2);
	DOREPLIFETIME(AAshenBrazierFireball, MaxRangeCm);
	DOREPLIFETIME(AAshenBrazierFireball, ExplosionRadiusCm);
	DOREPLIFETIME(AAshenBrazierFireball, NetExplodePoint);
	DOREPLIFETIME(AAshenBrazierFireball, NetExplodeNormal);
	DOREPLIFETIME(AAshenBrazierFireball, bNetSurfaceHit);
	DOREPLIFETIME(AAshenBrazierFireball, bLaunched);
	DOREPLIFETIME(AAshenBrazierFireball, bFinished);
}

double AAshenBrazierFireball::ServerClock() const
{
	const UWorld* World = GetWorld();
	if (!World) return 0.0;
	const AGameStateBase* GS = World->GetGameState();
	return GS ? GS->GetServerWorldTimeSeconds() : World->GetTimeSeconds();
}

FVector AAshenBrazierFireball::ResolveBowlWorldLocation() const
{
	const APawn* Boss = ShooterBoss.Get();
	if (!Boss)
	{
		return GetActorLocation();
	}
	if (const ACharacter* BossChar = Cast<ACharacter>(Boss))
	{
		if (!AshenAttackAssets::IsDedicatedServerRuntime(this))
		{
			if (const USkeletalMeshComponent* Skel = BossChar->GetMesh();
				Skel && Skel->GetNumComponentSpaceTransforms() > 0 && Skel->DoesSocketExist(BowlSocketName))
			{
				return Skel->GetSocketLocation(BowlSocketName) + FVector(0.f, 0.f, AshenAttackAssets::BrazierBowlHoverZCm);
			}
		}
	}
	const FVector Fwd = Boss->GetActorForwardVector().GetSafeNormal2D();
	const FVector Right = Boss->GetActorRightVector().GetSafeNormal2D();
	const float SideSign = (BowlSocketName == TEXT("brazier_r")) ? 1.f : -1.f;
	return Boss->GetActorLocation() + Fwd * 78.f + Right * (85.f * SideSign) + FVector(0.f, 0.f, 155.f);
}

FRotator AAshenBrazierFireball::ResolveBowlWorldRotation() const
{
	if (const APawn* Boss = ShooterBoss.Get())
	{
		return Boss->GetActorForwardVector().GetSafeNormal2D().Rotation();
	}
	return GetActorRotation();
}

void AAshenBrazierFireball::EnsureVisualAssetsLoadedLocal()
{
	if (bAssetsAttached || AshenAttackAssets::IsDedicatedServerRuntime(this))
	{
		return;
	}
	bAssetsAttached = true;

	CoreSystemAsset      = LoadObject<UNiagaraSystem>(nullptr, AshenAttackAssets::FireballCorePath);
	ChargeVortexAsset    = LoadObject<UNiagaraSystem>(nullptr, AshenAttackAssets::FireballChargeVortexPath);
	UpgradeFlareAsset    = LoadObject<UNiagaraSystem>(nullptr, AshenAttackAssets::FireballMoltenUpgradePath);
	TrailSystemAsset     = LoadObject<UNiagaraSystem>(nullptr, AshenAttackAssets::FireballTrailPath);
	ExplosionSystemAsset = LoadObject<UNiagaraSystem>(nullptr, AshenAttackAssets::FireballImpactPath);
	ShockwaveMatAsset    = LoadObject<UMaterialInterface>(nullptr, AshenAttackAssets::FireballWaveMatPath);
	ChargeLoopSfxAsset   = LoadObject<USoundBase>(nullptr, MeteorSpellAssets::BurnSound);
	LaunchCastSfxAsset   = LoadObject<USoundBase>(nullptr, MeteorSpellAssets::CastSound);
	ImpactSfxAsset       = LoadObject<USoundBase>(nullptr, AshenAttackAssets::FireballImpactSfxPath);
	FireAudioAttenAsset  = LoadObject<USoundAttenuation>(nullptr, ThrowableAssets::SoundAttenFire);

	if (CoreVFX && CoreSystemAsset)
	{
		CoreVFX->SetAsset(CoreSystemAsset);
		CoreVFX->SetVariableFloat(TEXT("User.Flight"), bLaunched ? 1.f : 0.f);
		CoreVFX->SetVariableFloat(TEXT("User.FlightAge"), 0.f);
		CoreVFX->SetRelativeScale3D(FVector(0.36f));
		if (!bFinished)
		{
			CoreVFX->Activate(true);
			UThermalTargetSubsystem::RegisterFire(CoreVFX, FVector(42.f));
		}
	}
	if (ChargeVortexVFX && ChargeVortexAsset)
	{
		ChargeVortexVFX->SetAsset(ChargeVortexAsset);
		ChargeVortexVFX->SetRelativeScale3D(FVector(0.84f));
		ChargeVortexVFX->SetVariableFloat(TEXT("User.ChargeAlpha"), 0.15f);
		ChargeVortexVFX->SetVariableFloat(TEXT("User.Flight"), bLaunched ? 1.f : 0.f);
		ChargeVortexVFX->SetVariableFloat(TEXT("User.Scale"), 0.88f);
		if (!bFinished)
		{
			ChargeVortexVFX->Activate(true);
		}
	}
	if (TrailVFX && TrailSystemAsset)
	{
		TrailVFX->SetAsset(TrailSystemAsset);
		TrailVFX->SetRelativeScale3D(FVector(0.86f));
	}
	// Play charge roar only on brazier_l so twin bowls don't stack dual identical loops!
	if (ChargeAudio && ChargeLoopSfxAsset && BowlSocketName == TEXT("brazier_l") && !bLaunched && !bFinished)
	{
		ChargeAudio->SetSound(ChargeLoopSfxAsset);
		ChargeAudio->SetVolumeMultiplier(0.72f);
		ChargeAudio->SetPitchMultiplier(0.92f);
		ChargeAudio->Play();
	}
}

void AAshenBrazierFireball::BeginChargeAttached(
	APawn* InBoss,
	FName InBowlSocket,
	float InChargeDurationSec,
	float InMagicDamage,
	float InExplosionRadiusCm,
	float InBurnMagicAttack,
	int32 InBurnStacks)
{
	ShooterBoss = InBoss;
	BossController = InBoss ? InBoss->GetController() : nullptr;
	BowlSocketName = InBowlSocket;
	ChargeDurationSec = FMath::Max(0.25f, InChargeDurationSec);
	MagicDamage = FMath::Max(1.f, InMagicDamage);
	ExplosionRadiusCm = FMath::Clamp(InExplosionRadiusCm, 150.f, 420.f);
	BurnMagicAttack = FMath::Max(1.f, InBurnMagicAttack);
	BurnStacks = FMath::Clamp(InBurnStacks, 1, 5);
	ChargeStartServerTime = ServerClock();
	bLaunched = false;
	bFinished = false;

	SetOwner(InBoss);
	SetInstigator(InBoss);
	if (InBoss)
	{
		AddTickPrerequisiteActor(InBoss);
		if (InBoss->ActorHasTag(TEXT("DevelopmentSpawned")))
		{
			Tags.AddUnique(TEXT("DevelopmentSpawned"));
		}
	}

	const FVector BowlLoc = ResolveBowlWorldLocation();
	SetActorLocation(BowlLoc, false, nullptr, ETeleportType::TeleportPhysics);
	SetLifeSpan(ChargeDurationSec + 5.5f);
	ForceNetUpdate();
}

void AAshenBrazierFireball::LaunchAtTargetAuthority(APawn* TargetPawn)
{
	if (!HasAuthority() || bLaunched || bFinished)
	{
		return;
	}
	const FVector Origin = ResolveBowlWorldLocation();
	SetActorLocation(Origin, false, nullptr, ETeleportType::TeleportPhysics);

	APawn* Boss = ShooterBoss.Get();
	FVector AimPoint = Origin + (Boss ? Boss->GetActorForwardVector().GetSafeNormal2D() : FVector::ForwardVector) * 1400.f - FVector(0.f, 0.f, 110.f);
	if (IsValid(TargetPawn))
	{
		FVector ChestTarget = TargetPawn->GetActorLocation();
		if (Cast<ACharacter>(TargetPawn))
		{
			ChestTarget.Z += 12.f;
		}
		AimPoint = Boss
			? MonsterSpellAim::LaunchAim(Boss, TargetPawn, Origin, ChestTarget, AshenAttackAssets::BrazierFireballSpeedCmS, MaxRangeCm, GravityCmS2)
			: ChestTarget;
	}

	const FVector Delta = AimPoint - Origin;
	const float Dist = FMath::Max(80.f, float(Delta.Size()));
	const float EstFlightT = FMath::Clamp(Dist / AshenAttackAssets::BrazierFireballSpeedCmS, 0.05f, 2.2f);
	FVector AimDir = (Delta + FVector(0.f, 0.f, 0.5f * GravityCmS2 * EstFlightT * EstFlightT)).GetSafeNormal();
	if (AimDir.IsNearlyZero())
	{
		AimDir = Boss ? Boss->GetActorForwardVector() : FVector::ForwardVector;
	}

	LaunchOrigin = Origin;
	LaunchVelocity = AimDir * AshenAttackAssets::BrazierFireballSpeedCmS;
	LaunchServerTime = ServerClock();
	DistanceTravelled = 0.f;
	FlightAge = 0.f;
	bLaunched = true;

	SetActorRotation(AimDir.Rotation());
	PresentLaunchLocal();
	ForceNetUpdate();
}

void AAshenBrazierFireball::CancelBeforeLaunchAuthority()
{
	if (!HasAuthority() || bLaunched)
	{
		return;
	}
	Destroy();
}

void AAshenBrazierFireball::BeginPlay()
{
	Super::BeginPlay();
	if (AshenAttackAssets::IsDedicatedServerRuntime(this))
	{
		if (CoreVFX)         { CoreVFX->DeactivateImmediate(); CoreVFX->SetVisibility(false); }
		if (ChargeVortexVFX) { ChargeVortexVFX->DeactivateImmediate(); ChargeVortexVFX->SetVisibility(false); }
		if (TrailVFX)        { TrailVFX->DeactivateImmediate(); TrailVFX->SetVisibility(false); }
		if (OrbLight)        { OrbLight->SetVisibility(false); OrbLight->SetComponentTickEnabled(false); }
		if (ChargeAudio)     ChargeAudio->Stop();
		return;
	}
	EnsureVisualAssetsLoadedLocal();
	ClientPrevPos = GetActorLocation();
	if (bFinished)
	{
		bExplosionPresented = true;
		if (CoreVFX)         CoreVFX->DeactivateImmediate();
		if (ChargeVortexVFX) ChargeVortexVFX->DeactivateImmediate();
		if (TrailVFX)        TrailVFX->DeactivateImmediate();
		if (OrbLight)        OrbLight->SetVisibility(false);
		if (ChargeAudio)     ChargeAudio->Stop();
	}
	else if (bLaunched && !bLaunchPresented)
	{
		PresentLaunchLocal();
	}
}

void AAshenBrazierFireball::EndPlay(const EEndPlayReason::Type Reason)
{
	if (ChargeAudio)
	{
		ChargeAudio->Stop();
	}
	Super::EndPlay(Reason);
}

void AAshenBrazierFireball::UpdateChargeVisualsLocal(float ChargeAlpha)
{
	if (AshenAttackAssets::IsDedicatedServerRuntime(this))
	{
		return;
	}
	const float Smooth = ChargeAlpha * ChargeAlpha * (3.0f - 2.0f * ChargeAlpha);
	const float Pulse = 1.0f + 0.06f * FMath::Sin(float(ServerClock()) * 22.0f) * ChargeAlpha;
	const float CoreScale = FMath::Lerp(0.35f, AshenAttackAssets::BrazierFireballCoreScale, Smooth) * Pulse;

	if (CoreVFX)
	{
		CoreVFX->SetRelativeScale3D(FVector(CoreScale));
		CoreVFX->SetVariableFloat(TEXT("User.Flight"), 0.f);
		CoreVFX->SetVariableFloat(TEXT("User.FlightAge"), 0.f);
	}
	if (ChargeVortexVFX)
	{
		ChargeVortexVFX->SetRelativeScale3D(FVector(0.84f));
		ChargeVortexVFX->SetVariableFloat(TEXT("User.ChargeAlpha"), FMath::Clamp(Smooth, 0.08f, 1.0f));
		ChargeVortexVFX->SetVariableFloat(TEXT("User.Flight"), 0.f);
		ChargeVortexVFX->SetVariableFloat(TEXT("User.Scale"), 0.96f * Pulse);
	}
	if (OrbLight)
	{
		OrbLight->SetVisibility(true);
		OrbLight->SetAttenuationRadius(FMath::Lerp(280.f, 460.f, Smooth));
		OrbLight->SetIntensity(FMath::Lerp(1.1f, 3.8f, Smooth) * Pulse);
	}
	if (ChargeAudio && ChargeAudio->IsPlaying())
	{
		ChargeAudio->SetPitchMultiplier(FMath::Lerp(0.90f, 1.48f, ChargeAlpha));
		ChargeAudio->SetVolumeMultiplier(FMath::Lerp(0.50f, 0.95f, ChargeAlpha));
	}

	// Late-charge ignition warning surge at 75% so players clearly read which antler bowl is about to whip!
	if (!bLateChargeFlareFired && ChargeAlpha >= 0.75f)
	{
		bLateChargeFlareFired = true;
		if (UpgradeFlareAsset)
		{
			if (UNiagaraComponent* Flare = UNiagaraFunctionLibrary::SpawnSystemAttached(
				UpgradeFlareAsset, RootScene, NAME_None, FVector::ZeroVector, FRotator::ZeroRotator,
				EAttachLocation::KeepRelativeOffset, true, true, ENCPoolMethod::AutoRelease))
			{
				Flare->SetVariableFloat(TEXT("User.Scale"), 1.30f);
			}
		}
	}
}

void AAshenBrazierFireball::UpdateFlightVisualsLocal(const FVector& PrevPos, const FVector& CurPos, const FVector& Vel)
{
	if (AshenAttackAssets::IsDedicatedServerRuntime(this))
	{
		return;
	}
	const float Pulse = 1.0f + 0.04f * FMath::Sin(FlightAge * 24.0f);
	const float FullCoreScale = AshenAttackAssets::BrazierFireballCoreScale * 1.05f * Pulse;
	if (CoreVFX)
	{
		CoreVFX->SetRelativeScale3D(FVector(FullCoreScale));
		CoreVFX->SetVariableFloat(TEXT("User.Flight"), 1.f);
		CoreVFX->SetVariableFloat(TEXT("User.FlightAge"), FlightAge);
	}
	if (ChargeVortexVFX)
	{
		ChargeVortexVFX->SetRelativeScale3D(FVector(0.84f));
		ChargeVortexVFX->SetVariableFloat(TEXT("User.ChargeAlpha"), 1.0f);
		ChargeVortexVFX->SetVariableFloat(TEXT("User.Flight"), 1.f);
		ChargeVortexVFX->SetVariableFloat(TEXT("User.Scale"), 1.02f * Pulse);
	}
	if (TrailVFX && TrailVFX->IsActive())
	{
		TrailVFX->SetVariableFloat(TEXT("User.Fade"), 1.0f);
		TrailVFX->SetVariableVec3(TEXT("User.FlightDirection"), Vel.GetSafeNormal());
		TrailVFX->SetVariableFloat(TEXT("User.FlightSpeed"), float(Vel.Size()));
		TrailVFX->SetVariablePosition(TEXT("User.PreviousPosition"), PrevPos);
		TrailVFX->SetVariablePosition(TEXT("User.CurrentPosition"), CurPos);
	}
	if (OrbLight)
	{
		OrbLight->SetIntensity(4.6f * Pulse);
	}
}

void AAshenBrazierFireball::PresentLaunchLocal()
{
	if (bLaunchPresented)
	{
		return;
	}
	bLaunchPresented = true;
	if (ChargeAudio)
	{
		ChargeAudio->Stop();
	}
	if (AshenAttackAssets::IsDedicatedServerRuntime(this))
	{
		return;
	}
	EnsureVisualAssetsLoadedLocal();

	const FVector Pos = GetActorLocation();
	if (TrailVFX && TrailSystemAsset)
	{
		TrailVFX->SetAsset(TrailSystemAsset);
		TrailVFX->SetVariableFloat(TEXT("User.Fade"), 1.0f);
		TrailVFX->SetVariableVec3(TEXT("User.FlightDirection"), GetActorForwardVector());
		TrailVFX->SetVariableFloat(TEXT("User.FlightSpeed"), AshenAttackAssets::BrazierFireballSpeedCmS);
		TrailVFX->SetVariablePosition(TEXT("User.PreviousPosition"), Pos);
		TrailVFX->SetVariablePosition(TEXT("User.CurrentPosition"), Pos);
		TrailVFX->Activate(true);
	}
	if (UpgradeFlareAsset && GetWorld())
	{
		UNiagaraFunctionLibrary::SpawnSystemAtLocation(
			GetWorld(), UpgradeFlareAsset, Pos, GetActorRotation(), FVector(1.35f), true, true, ENCPoolMethod::AutoRelease);
	}
	if (LaunchCastSfxAsset)
	{
		UGameplayStatics::PlaySoundAtLocation(this, LaunchCastSfxAsset, Pos, 1.05f, BowlSocketName == TEXT("brazier_r") ? 0.86f : 0.78f, 0.f, FireAudioAttenAsset.Get());
	}
	if (ImpactSfxAsset)
	{
		UGameplayStatics::PlaySoundAtLocation(this, ImpactSfxAsset, Pos, 0.45f, 0.85f, 0.f, FireAudioAttenAsset.Get());
	}
	ClientPrevPos = Pos;
}

void AAshenBrazierFireball::OnRep_Launched()
{
	if (bLaunched && !bLaunchPresented)
	{
		PresentLaunchLocal();
	}
}

void AAshenBrazierFireball::OnRep_Finished()
{
	if (bFinished && !bExplosionPresented)
	{
		PresentExplosionLocal();
	}
}

void AAshenBrazierFireball::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.05f);

	if (bFinished)
	{
		if (!bExplosionPresented)
		{
			PresentExplosionLocal();
		}
		if (!AshenAttackAssets::IsDedicatedServerRuntime(this) && OrbLight)
		{
			ImpactAge += Dt;
			const float Fade = FMath::Exp(-ImpactAge * 16.f) * FMath::Clamp((0.28f - ImpactAge) / 0.07f, 0.f, 1.f);
			OrbLight->SetIntensity(ImpactLightPeak * Fade);
			if (ImpactAge >= 0.30f)
			{
				OrbLight->SetIntensity(0.f);
				OrbLight->SetVisibility(false);
				SetActorTickEnabled(false);
			}
		}
		return;
	}

	// Phase 1: Attached & charging inside Boss's burning antler fire bowl!
	if (!bLaunched)
	{
		if (HasAuthority() && !IsValid(ShooterBoss.Get()))
		{
			Destroy();
			return;
		}
		const FVector BowlLoc = ResolveBowlWorldLocation();
		const FRotator BowlRot = ResolveBowlWorldRotation();
		SetActorLocationAndRotation(BowlLoc, BowlRot, false, nullptr, ETeleportType::TeleportPhysics);
		if (!AshenAttackAssets::IsDedicatedServerRuntime(this))
		{
			EnsureVisualAssetsLoadedLocal();
			const float ChargeAlpha = (ChargeStartServerTime > 0.0)
				? FMath::Clamp(float((ServerClock() - ChargeStartServerTime) / FMath::Max(0.1f, ChargeDurationSec)), 0.f, 1.f)
				: 0.f;
			UpdateChargeVisualsLocal(ChargeAlpha);
		}
		return;
	}

	// Phase 2: Flying Volumetric Brazier Fireball
	FlightAge += Dt;
	if (!HasAuthority())
	{
		if (!bLaunchPresented)
		{
			PresentLaunchLocal();
		}
		const FVector CurPos = GetActorLocation();
		const FVector PrevPos = ClientPrevPos.IsNearlyZero() ? CurPos : ClientPrevPos;
		const FVector Vel = (Dt > 1e-4f && (CurPos - PrevPos).SizeSquared() > 1.f)
			? ((CurPos - PrevPos) / Dt)
			: FVector(LaunchVelocity);
		if (!Vel.IsNearlyZero())
		{
			SetActorRotation(Vel.Rotation());
		}
		UpdateFlightVisualsLocal(PrevPos, CurPos, Vel);
		ClientPrevPos = CurPos;
		return;
	}

	UWorld* World = GetWorld();
	if (!World)
	{
		Destroy();
		return;
	}

	const FVector PrevPos = GetActorLocation();
	const FVector Vel = FVector(LaunchVelocity) + FVector(0.f, 0.f, -GravityCmS2 * FlightAge);
	const FVector NextPos = FVector(LaunchOrigin)
		+ FVector(LaunchVelocity) * FlightAge
		+ FVector(0.f, 0.f, -0.5f * GravityCmS2 * FlightAge * FlightAge);

	FCollisionQueryParams Query(SCENE_QUERY_STAT(AshenBrazierFireballSweep), false, this);
	if (ShooterBoss) Query.AddIgnoredActor(ShooterBoss);
	FCollisionObjectQueryParams Objects;
	Objects.AddObjectTypesToQuery(ECC_WorldStatic);
	Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
	Objects.AddObjectTypesToQuery(ECC_Pawn);
	Objects.AddObjectTypesToQuery(ECC_PhysicsBody);

	TArray<FHitResult> Hits;
	RangedAttackQuery::SweepObjects(
		World,
		ShooterBoss.Get(),
		Hits,
		PrevPos,
		NextPos,
		FQuat::Identity,
		Objects,
		FCollisionShape::MakeSphere(AshenAttackAssets::BrazierFireballSweepRadCm),
		Query);

	FHitResult BestHit;
	bool bBlocked = false;
	for (const FHitResult& H : Hits)
	{
		const UPrimitiveComponent* Comp = H.GetComponent();
		const AActor* HitActor = H.GetActor();
		if (!Comp || !HitActor || HitActor == this || HitActor == ShooterBoss.Get())
		{
			continue;
		}
		// Never collide with the twin fireball or our own ground fire trail!
		if (HitActor->IsA<AAshenBrazierFireball>() || HitActor->IsA<AAshenChargeFireTrail>())
		{
			continue;
		}
		if (const APawn* HitPawn = Cast<APawn>(HitActor))
		{
			if (!MonsterTargeting::IsOpponentPawn(HitPawn))
			{
				continue;
			}
		}
		else if (const AFPSIceWall* Wall = Cast<AFPSIceWall>(HitActor))
		{
			if (!Wall->IsSolid())
			{
				continue;
			}
		}
		else if (Comp->GetCollisionResponseToChannel(ECC_Visibility) != ECR_Block)
		{
			continue;
		}

		if (!bBlocked || H.Time < BestHit.Time)
		{
			BestHit = H;
			bBlocked = true;
		}
	}

	const FVector FinalPos = bBlocked ? FVector(BestHit.Location) : NextPos;
	SetActorLocation(FinalPos, false, nullptr, ETeleportType::TeleportPhysics);
	if (!Vel.IsNearlyZero())
	{
		SetActorRotation(Vel.Rotation());
	}
	DistanceTravelled += float(FVector::Dist(PrevPos, FinalPos));
	UpdateFlightVisualsLocal(PrevPos, FinalPos, Vel);

	if (bBlocked)
	{
		ExplodeAuthority(&BestHit);
	}
	else if (DistanceTravelled >= MaxRangeCm || FlightAge >= 2.9f)
	{
		ExplodeAuthority(nullptr);
	}
}

void AAshenBrazierFireball::ExplodeAuthority(const FHitResult* Hit)
{
	if (!HasAuthority() || bFinished)
	{
		return;
	}
	bFinished = true;
	ExplodeServerTime = ServerClock();
	const FVector Contact = Hit ? FVector(Hit->ImpactPoint) : GetActorLocation();
	const FVector Normal = Hit ? FVector(Hit->ImpactNormal).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector) : FVector::UpVector;
	NetExplodePoint = Contact;
	NetExplodeNormal = Normal;
	bNetSurfaceHit = (Hit != nullptr);

	if (UWorld* World = GetWorld())
	{
		APawn* Boss = ShooterBoss.Get();
		AActor* DamageCauser = IsValid(Boss) ? static_cast<AActor*>(Boss) : static_cast<AActor*>(this);

		// 1. Blast any blocking player Ice Wall inside explosion radius
		TArray<FOverlapResult> WallHits;
		FCollisionQueryParams WallQ(SCENE_QUERY_STAT(AshenFireballIceWall), false, this);
		if (IsValid(Boss)) WallQ.AddIgnoredActor(Boss);
		World->OverlapMultiByChannel(WallHits, Contact, FQuat::Identity, ECC_WorldDynamic, FCollisionShape::MakeSphere(ExplosionRadiusCm), WallQ);
		TSet<AFPSIceWall*> SeenWalls;
		for (const FOverlapResult& Ov : WallHits)
		{
			if (AFPSIceWall* Wall = Cast<AFPSIceWall>(Ov.GetActor()); Wall && Wall->IsSolid() && !SeenWalls.Contains(Wall))
			{
				SeenWalls.Add(Wall);
				UGameplayStatics::ApplyDamage(Wall, MagicDamage * 1.5f, BossController.Get(), DamageCauser, UFireMagicDamage::StaticClass());
			}
		}

		// 2. Fire Magic AoE Damage (`UFireMagicDamage`) + Burn stacks (respecting dodge i-frames!)
		TArray<APawn*> Candidates;
		MonsterTargeting::GatherAreaOpponents(World, Contact, ExplosionRadiusCm + 50.f, Candidates);
		for (APawn* Victim : Candidates)
		{
			if (!IsValid(Victim) || Victim == Boss || !MonsterTargeting::IsLivingOpponent(Victim))
			{
				continue;
			}
			const FVector VicLoc = Victim->GetActorLocation();
			const float Dist3D = float(FVector::Dist(Contact, VicLoc));
			if (Dist3D > ExplosionRadiusCm + 38.f)
			{
				continue;
			}
			const bool bDirectHit = (Hit && Hit->GetActor() == Victim);
			if (!bDirectHit)
			{
				FCollisionQueryParams LosQ(SCENE_QUERY_STAT(AshenFireballSplashLoS), false, this);
				if (IsValid(Boss)) LosQ.AddIgnoredActor(Boss);
				LosQ.AddIgnoredActor(Victim);
				FHitResult BlockHit;
				if (World->LineTraceSingleByChannel(BlockHit, Contact + Normal * 24.f, VicLoc + FVector(0.f, 0.f, 20.f), ECC_Visibility, LosQ))
				{
					const AActor* Blocker = BlockHit.GetActor();
					if (Blocker && Blocker != Victim && !Blocker->IsA<APawn>())
					{
						continue;
					}
				}
			}
			const float DistAlpha = bDirectHit
				? 0.f
				: FMath::Clamp((Dist3D - ExplosionRadiusCm * 0.45f) / FMath::Max(1.f, ExplosionRadiusCm * 0.55f), 0.f, 1.f);
			const float ScaledDmg = MagicDamage * FMath::Lerp(1.0f, 0.65f, DistAlpha);

			const auto* Vitals = Victim->FindComponentByClass<UFPSCombatHealthComponent>();
			const float HealthBefore = Vitals ? Vitals->Health : 0.f;
			const float Applied = UGameplayStatics::ApplyDamage(
				Victim,
				ScaledDmg,
				BossController.Get(),
				DamageCauser,
				UFireMagicDamage::StaticClass());

			const bool bBlastLanded = Vitals ? (!Vitals->IsDead() && Vitals->Health < HealthBefore) : (Applied > 0.f);
			if (bBlastLanded && MonsterTargeting::IsLivingOpponent(Victim))
			{
				UCombatStatusFormula::GetOrAdd(Victim)->AddBurn(DamageCauser, BurnMagicAttack, BurnStacks, 5.f);
				if (ACharacter* VictimChar = Cast<ACharacter>(Victim))
				{
					const FVector Away = (VicLoc - Contact).GetSafeNormal2D();
					const FVector KnockDir = Away.IsNearlyZero() ? FVector(LaunchVelocity).GetSafeNormal2D() : Away;
					VictimChar->LaunchCharacter(KnockDir * 390.f + FVector(0.f, 0.f, 150.f), true, true);
				}
			}
		}
	}

	PresentExplosionLocal();
	SetLifeSpan(1.40f);
	ForceNetUpdate();
}

void AAshenBrazierFireball::PresentExplosionLocal()
{
	if (bExplosionPresented)
	{
		return;
	}
	bExplosionPresented = true;

	if (CoreVFX)         CoreVFX->DeactivateImmediate();
	if (ChargeVortexVFX) ChargeVortexVFX->DeactivateImmediate();
	if (TrailVFX)        { TrailVFX->SetVariableFloat(TEXT("User.Fade"), 0.0f); TrailVFX->Deactivate(); }
	if (ChargeAudio)     ChargeAudio->Stop();

	if (AshenAttackAssets::IsDedicatedServerRuntime(this))
	{
		SetActorTickEnabled(false);
		return;
	}

	UWorld* World = GetWorld();
	if (!World || World->bIsTearingDown)
	{
		return;
	}
	// Late-joining clients arriving well after explosion suppress stale burst/audio/shake!
	if (ExplodeServerTime > 0.0 && (ServerClock() - ExplodeServerTime) > 0.50)
	{
		return;
	}
	EnsureVisualAssetsLoadedLocal();

	const FVector Contact = FVector(NetExplodePoint);
	const FVector Normal = FVector(NetExplodeNormal).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	const FRotator Rot = FRotationMatrix::MakeFromZ(Normal).Rotator();
	const float EffectScale = FMath::Max(1.05f, ExplosionRadiusCm / AshenAttackAssets::BrazierFireballBaseRadCm);

	if (ExplosionSystemAsset)
	{
		if (UNiagaraComponent* FX = UNiagaraFunctionLibrary::SpawnSystemAtLocation(
			World, ExplosionSystemAsset, Contact + Normal * 10.f, Rot, FVector(EffectScale * 0.80f), true, false, ENCPoolMethod::AutoRelease))
		{
			FX->SetVariableFloat(TEXT("User.SurfaceHit"), bNetSurfaceHit ? 1.f : 0.f);
			FX->SetVariableVec3(TEXT("User.LocalUp"), Rot.UnrotateVector(FVector::UpVector));
			FX->SetVariableFloat(TEXT("User.ImpactGrowth"), EffectScale - 1.f);
			UThermalTargetSubsystem::RegisterFire(FX, FVector(46.f, 46.f, 66.f) * EffectScale, FVector(0.f, 0.f, 22.f), 0.85f);
			if (auto* Budget = World->GetSubsystem<UFluidPresentationSubsystem>())
			{
				Budget->ConfigureSmoke(FX, 9, false);
			}
			FX->Activate(true);
		}
	}
	if (UpgradeFlareAsset)
	{
		UNiagaraFunctionLibrary::SpawnSystemAtLocation(
			World, UpgradeFlareAsset, Contact + Normal * 12.f, Rot, FVector(EffectScale * 1.25f), true, true, ENCPoolMethod::AutoRelease);
	}
	if (ShockwaveMatAsset)
	{
		if (AFireballShockwave* Wave = World->SpawnActor<AFireballShockwave>(Contact + Normal * 4.f, Rot))
		{
			Wave->Setup(ShockwaveMatAsset, ExplosionRadiusCm, bNetSurfaceHit);
		}
	}
	if (bNetSurfaceHit)
	{
		if (ADemolisherScorchMark* Scorch = World->SpawnActor<ADemolisherScorchMark>(Contact, FRotator::ZeroRotator))
		{
			Scorch->InitScorch(Contact, Normal, ExplosionRadiusCm * 0.92f, true);
		}
	}
	if (auto* GrassDeform = World->GetSubsystem<UGrassDeformSubsystem>())
	{
		GrassDeform->AddImpulse(Contact, ExplosionRadiusCm * 1.15f, 1.0f, 920.f);
	}
	if (OrbLight)
	{
		OrbLight->SetWorldLocation(Contact + Normal * 28.f);
		OrbLight->SetCastShadows(false);
		OrbLight->SetLightColor(FLinearColor(1.0f, 0.50f, 0.14f));
		OrbLight->SetAttenuationRadius(520.f * EffectScale);
		ImpactAge = 0.f;
		ImpactLightPeak = 7.8f * EffectScale;
		OrbLight->SetIntensity(ImpactLightPeak);
		OrbLight->SetVisibility(true);
	}
	if (ImpactSfxAsset)
	{
		UGameplayStatics::PlaySoundAtLocation(this, ImpactSfxAsset, Contact, 1.05f, FMath::FRandRange(0.82f, 0.94f), 0.f, FireAudioAttenAsset.Get());
	}
	AshenAttackAssets::TriggerLocalCameraShake(World, Contact, 880.f, 0.78f);
}
