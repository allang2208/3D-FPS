#include "SymbioticHeartCombatKit.h"

#include "BlueCrystalKnightAttacks.h"
#include "FPSCombatHealthComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterTargeting.h"
#include "SymbioticHeartBoss.h"
#include "../FPSGAMECharacter.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Skills/IceWallLandingCameraShake.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Particles/ParticleSystem.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace SymbioticKitAssets
{
constexpr const TCHAR* CrystalMeteorMeshPath =
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Props/SM_SymbioticHeart_CrystalMeteor.SM_SymbioticHeart_CrystalMeteor");
constexpr const TCHAR* CrystalMeteorMatPath =
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Materials/M_SymbioticHeart_CrystalMeteor.M_SymbioticHeart_CrystalMeteor");
constexpr const TCHAR* BasaltChunkMeshPaths[3] = {
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Props/SM_SymbioticHeart_BasaltChunk_01.SM_SymbioticHeart_BasaltChunk_01"),
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Props/SM_SymbioticHeart_BasaltChunk_02.SM_SymbioticHeart_BasaltChunk_02"),
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Props/SM_SymbioticHeart_BasaltChunk_03.SM_SymbioticHeart_BasaltChunk_03"),
};
struct FDeathSplitPartSpec
{
	const TCHAR* MeshPath;
	const TCHAR* BoneName;
	FVector FallbackLocalCm;
	FVector RadialDirLocal;
	float OutSpeedMin;
	float OutSpeedMax;
	float UpSpeedMin;
	float UpSpeedMax;
};
static const FDeathSplitPartSpec DeathSplitSpecs[8] = {
	{ TEXT("/Game/Monsters/MineZombies/SymbioticHeart/DeathParts/SM_SymbioticHeart_Death_CrownMain.SM_SymbioticHeart_Death_CrownMain"), TEXT("crystal_crown"), FVector(  10.f,  29.f, 224.f), FVector( 0.25f,  0.85f, 0.45f), 260.f, 430.f, 240.f, 380.f },
	{ TEXT("/Game/Monsters/MineZombies/SymbioticHeart/DeathParts/SM_SymbioticHeart_Death_CrownSide.SM_SymbioticHeart_Death_CrownSide"), TEXT("crystal_crown"), FVector( -22.f,  24.f, 218.f), FVector(-0.75f,  0.55f, 0.35f), 280.f, 460.f, 220.f, 360.f },
	{ TEXT("/Game/Monsters/MineZombies/SymbioticHeart/DeathParts/SM_SymbioticHeart_Death_RibBasin.SM_SymbioticHeart_Death_RibBasin"),   TEXT("spine_01"),      FVector(   0.f,   1.f, 138.f), FVector( 0.05f, -0.35f, 0.15f), 110.f, 210.f,  90.f, 170.f },
	{ TEXT("/Game/Monsters/MineZombies/SymbioticHeart/DeathParts/SM_SymbioticHeart_Death_DeadHeart.SM_SymbioticHeart_Death_DeadHeart"), TEXT("heart_core"),    FVector(   1.f, -18.f, 154.f), FVector( 0.10f, -0.98f, 0.20f), 260.f, 420.f, 170.f, 290.f },
	{ TEXT("/Game/Monsters/MineZombies/SymbioticHeart/DeathParts/SM_SymbioticHeart_Death_MinerL.SM_SymbioticHeart_Death_MinerL"),       TEXT("miner_l_spine"), FVector(  54.f,  -5.f, 162.f), FVector( 0.92f, -0.28f, 0.25f), 220.f, 360.f, 150.f, 270.f },
	{ TEXT("/Game/Monsters/MineZombies/SymbioticHeart/DeathParts/SM_SymbioticHeart_Death_MinerR.SM_SymbioticHeart_Death_MinerR"),       TEXT("miner_r_spine"), FVector( -38.f,   8.f, 168.f), FVector(-0.92f, -0.22f, 0.25f), 220.f, 360.f, 150.f, 270.f },
	{ TEXT("/Game/Monsters/MineZombies/SymbioticHeart/DeathParts/SM_SymbioticHeart_Death_LegL.SM_SymbioticHeart_Death_LegL"),           TEXT("thigh_l"),       FVector(  34.f,  -7.f,  58.f), FVector( 0.85f,  0.32f, 0.12f), 180.f, 310.f,  95.f, 185.f },
	{ TEXT("/Game/Monsters/MineZombies/SymbioticHeart/DeathParts/SM_SymbioticHeart_Death_LegR.SM_SymbioticHeart_Death_LegR"),           TEXT("thigh_r"),       FVector( -34.f,  -7.f,  58.f), FVector(-0.85f,  0.32f, 0.12f), 180.f, 310.f,  95.f, 185.f },
};
constexpr const TCHAR* DeadUpperMatPath =
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Materials/MI_SymbioticHeart_Upper_Dead.MI_SymbioticHeart_Upper_Dead");
constexpr const TCHAR* DeadLegsMatPath =
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Materials/MI_SymbioticHeart_BoneLegs_Dead.MI_SymbioticHeart_BoneLegs_Dead");
constexpr const TCHAR* CrystalShardMeshPath =
	TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Props/SM_CrystalResearcher_Needle.SM_CrystalResearcher_Needle");
constexpr const TCHAR* CrystalShardMatPath =
	TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Materials/MI_CrystalResearcher_Crystal.MI_CrystalResearcher_Crystal");
constexpr const TCHAR* SapphireShockwaveMatPath =
	TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Shockwave.M_BlueCrystalSpider_Shockwave");
constexpr const TCHAR* ResonanceWaveMatPath =
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Materials/M_SymbioticHeart_ResonanceWave.M_SymbioticHeart_ResonanceWave");
constexpr const TCHAR* MeteorSigilMatPath =
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Materials/M_SymbioticHeart_MeteorSigil.M_SymbioticHeart_MeteorSigil");
constexpr const TCHAR* ResonanceSigilMatPath =
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Materials/M_SymbioticHeart_ResonanceSigil.M_SymbioticHeart_ResonanceSigil");
constexpr const TCHAR* ConstructPurpleSigilTexPath =
	TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Textures/T_Construct_PurpleSigil_2K.T_Construct_PurpleSigil_2K");
constexpr const TCHAR* CrimsonWaveFallbackMatPath =
	TEXT("/Game/Monsters/ForemanZombie/VFX/M_ForemanRallyWave.M_ForemanRallyWave");
constexpr const TCHAR* PlaneMeshPath = TEXT("/Engine/BasicShapes/Plane.Plane");
constexpr const TCHAR* IceImpactParticlePath = TEXT("/Game/Skills/IceSpike/P_IceSpikeImpact.P_IceSpikeImpact");
constexpr const TCHAR* ImpactCrystalSfxPath = TEXT("/Game/Skills/IceSpike/S_IceImpact.S_IceImpact");
// Researcher self-explosion / radial burst attack audio reused for SymbioticHeart Awakening & Death shatter!
constexpr const TCHAR* ResearcherBurstSfxPath =
	TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Audio/S_CrystalResearcher_ResonancePulse.S_CrystalResearcher_ResonancePulse");
constexpr const TCHAR* HeartResonanceSfxPath =
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Audio/S_SymbioticHeart_HeartResonance.S_SymbioticHeart_HeartResonance");

static void ConfigureVfxMesh(UStaticMeshComponent* Comp, float CullDistCm = 5500.f)
{
	if (!Comp)
	{
		return;
	}
	Comp->SetMobility(EComponentMobility::Movable);
	Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Comp->SetGenerateOverlapEvents(false);
	Comp->SetCanEverAffectNavigation(false);
	Comp->SetCastShadow(false);
	Comp->bReceivesDecals = false;
	Comp->bAffectDistanceFieldLighting = false;
	Comp->SetVisibleInRayTracing(false);
	Comp->SetCullDistance(CullDistCm);
}

static USoundAttenuation* GetSpatialAttenuation(float FalloffCm)
{
	static TMap<int32, TStrongObjectPtr<USoundAttenuation>> Cache;
	const int32 Key = FMath::RoundToInt(FalloffCm);
	if (auto* Found = Cache.Find(Key); Found && Found->IsValid())
	{
		return Found->Get();
	}
	USoundAttenuation* Atten = NewObject<USoundAttenuation>(GetTransientPackage());
	Atten->Attenuation.bAttenuate = true;
	Atten->Attenuation.bSpatialize = true;
	Atten->Attenuation.AttenuationShape = EAttenuationShape::Sphere;
	Atten->Attenuation.AttenuationShapeExtents = FVector(320.f, 0.f, 0.f);
	Atten->Attenuation.FalloffDistance = FMath::Max(600.f, FalloffCm);
	Cache.Add(Key, TStrongObjectPtr<USoundAttenuation>(Atten));
	return Atten;
}

static void ShakeLocalCamerasNear(UWorld* World, const FVector& Origin, float MaxDistCm, float BaseScale)
{
	if (!World || BaseScale <= 0.f || MaxDistCm <= 1.f)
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
		const APawn* ViewPawn = PC->GetPawn();
		const FVector ViewLoc = ViewPawn ? ViewPawn->GetActorLocation() : PC->PlayerCameraManager->GetCameraLocation();
		const float Dist = FVector::Dist(ViewLoc, Origin);
		if (Dist > MaxDistCm)
		{
			continue;
		}
		const float Alpha = 1.f - FMath::Clamp(Dist / MaxDistCm, 0.f, 1.f);
		const float Scale = FMath::Lerp(0.18f, 1.f, Alpha * Alpha) * BaseScale;
		PC->PlayerCameraManager->StartCameraShake(UIceWallLandingCameraShake::StaticClass(), Scale);
	}
}
} // namespace SymbioticKitAssets

// ============================================================================
// ASymbioticStoneShedBurstVFX (Chaos Rigid-Body Basalt & Crystal Shatter)
// ============================================================================

void ASymbioticStoneShedBurstVFX::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	if (!bIncludeVisuals)
	{
		return;
	}
	for (const TCHAR* P : SymbioticKitAssets::BasaltChunkMeshPaths)
	{
		Out.AddUnique(FSoftObjectPath(P));
	}
	for (const auto& Spec : SymbioticKitAssets::DeathSplitSpecs)
	{
		Out.AddUnique(FSoftObjectPath(Spec.MeshPath));
	}
	Out.AddUnique(FSoftObjectPath(SymbioticKitAssets::DeadUpperMatPath));
	Out.AddUnique(FSoftObjectPath(SymbioticKitAssets::DeadLegsMatPath));
	Out.AddUnique(FSoftObjectPath(SymbioticKitAssets::CrystalMeteorMatPath));
	Out.AddUnique(FSoftObjectPath(SymbioticKitAssets::CrystalShardMeshPath));
	Out.AddUnique(FSoftObjectPath(SymbioticKitAssets::CrystalShardMatPath));
	Out.AddUnique(FSoftObjectPath(SymbioticKitAssets::IceImpactParticlePath));
	Out.AddUnique(FSoftObjectPath(SymbioticKitAssets::ResearcherBurstSfxPath));
	Out.AddUnique(FSoftObjectPath(SymbioticKitAssets::ImpactCrystalSfxPath));
}

void ASymbioticStoneShedBurstVFX::SpawnBurstLocal(
	UWorld* World,
	const FVector& Origin,
	ESymbioticStoneBurstMode Mode,
	float ScaleMultiplier)
{
	if (!World || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}

	UStaticMesh* ChunkMeshes[3] = {
		LoadObject<UStaticMesh>(nullptr, SymbioticKitAssets::BasaltChunkMeshPaths[0]),
		LoadObject<UStaticMesh>(nullptr, SymbioticKitAssets::BasaltChunkMeshPaths[1]),
		LoadObject<UStaticMesh>(nullptr, SymbioticKitAssets::BasaltChunkMeshPaths[2]),
	};
	UMaterialInterface* ChunkMat = LoadObject<UMaterialInterface>(nullptr, SymbioticKitAssets::CrystalMeteorMatPath);
	UStaticMesh* ShardMesh = LoadObject<UStaticMesh>(nullptr, SymbioticKitAssets::CrystalShardMeshPath);
	UMaterialInterface* ShardMat = LoadObject<UMaterialInterface>(nullptr, SymbioticKitAssets::CrystalShardMatPath);

	int32 BasaltCount = 16;
	int32 CrystalCount = 8;
	float BaseZMin = 16.f;
	float BaseZMax = 92.f;
	float RingRadiusCm = 54.f;
	float OutSpeedMin = 240.f;
	float OutSpeedMax = 520.f;
	float UpSpeedMin = 150.f;
	float UpSpeedMax = 380.f;
	float ShakeDist = 1500.f;
	float ShakeScale = 0.72f;

	if (Mode == ESymbioticStoneBurstMode::AwakeningPedestalShed)
	{
		// Lower basalt pedestal shattering outward as the twin bone legs break free!
		BasaltCount = 18;
		CrystalCount = 6;
		BaseZMin = 14.f;
		BaseZMax = 78.f;
		RingRadiusCm = 62.f;
		OutSpeedMin = 260.f;
		OutSpeedMax = 540.f;
		UpSpeedMin = 160.f;
		UpSpeedMax = 360.f;
		ShakeDist = 1800.f;
		ShakeScale = 0.85f;
	}
	else if (Mode == ESymbioticStoneBurstMode::DeathCollapseShatter)
	{
		// Chest stone collar + towering sapphire crystal crown exploding outward on cardiac rupture!
		BasaltCount = 14;
		CrystalCount = 12;
		BaseZMin = 85.f;
		BaseZMax = 215.f;
		RingRadiusCm = 52.f;
		OutSpeedMin = 280.f;
		OutSpeedMax = 620.f;
		UpSpeedMin = 190.f;
		UpSpeedMax = 460.f;
		ShakeDist = 2000.f;
		ShakeScale = 0.95f;
	}
	else // MeteorImpactShatter
	{
		BasaltCount = 7;
		CrystalCount = 6;
		BaseZMin = 18.f;
		BaseZMax = 65.f;
		RingRadiusCm = 46.f;
		OutSpeedMin = 290.f;
		OutSpeedMax = 580.f;
		UpSpeedMin = 220.f;
		UpSpeedMax = 470.f;
		ShakeDist = 1350.f;
		ShakeScale = 0.62f;
	}

	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	// 1) Spawn tumbling Chaos rigid-body quarry basalt chunks (`SM_SymbioticHeart_BasaltChunk_01..03`)
	for (int32 i = 0; i < BasaltCount; ++i)
	{
		UStaticMesh* Mesh = ChunkMeshes[i % 3];
		if (!Mesh)
		{
			continue;
		}
		const float Ang = (2.f * PI * float(i) / float(BasaltCount)) + FMath::FRandRange(-0.24f, 0.24f);
		const FVector RadialDir(FMath::Cos(Ang), FMath::Sin(Ang), 0.f);
		const FVector SpawnPos = Origin
			+ RadialDir * FMath::FRandRange(RingRadiusCm * 0.45f, RingRadiusCm * 1.15f)
			+ FVector(0.f, 0.f, FMath::FRandRange(BaseZMin, BaseZMax));
		const FRotator SpawnRot(
			FMath::FRandRange(-180.f, 180.f),
			FMath::FRandRange(-180.f, 180.f),
			FMath::FRandRange(-180.f, 180.f));
		const float S = FMath::FRandRange(0.58f, 1.16f) * FMath::Clamp(ScaleMultiplier, 0.5f, 1.8f);
		const FVector Vel = RadialDir * FMath::FRandRange(OutSpeedMin, OutSpeedMax)
			+ FVector(0.f, 0.f, FMath::FRandRange(UpSpeedMin, UpSpeedMax));
		const FVector AngVel(
			FMath::FRandRange(-420.f, 420.f),
			FMath::FRandRange(-420.f, 420.f),
			FMath::FRandRange(-420.f, 420.f));

		if (ABlueCrystalDeathShard* Chunk = World->SpawnActor<ABlueCrystalDeathShard>(SpawnPos, SpawnRot, SP))
		{
			Chunk->LaunchRigidChunk(Mesh, ChunkMat, SpawnPos, SpawnRot, FVector(S), Vel, AngVel, FMath::FRandRange(7.5f, 12.0f));
		}
	}

	// 2) Spawn accompanying sharp sapphire crystal splinters
	if (ShardMesh)
	{
		for (int32 i = 0; i < CrystalCount; ++i)
		{
			const float Ang = (2.f * PI * float(i) / float(CrystalCount)) + FMath::FRandRange(-0.35f, 0.35f);
			const FVector RadialDir(FMath::Cos(Ang), FMath::Sin(Ang), 0.f);
			const FVector SpawnPos = Origin
				+ RadialDir * FMath::FRandRange(22.f, RingRadiusCm)
				+ FVector(0.f, 0.f, FMath::FRandRange(BaseZMin + 12.f, BaseZMax + 25.f));
			const FRotator SpawnRot(
				FMath::FRandRange(-180.f, 180.f),
				FMath::FRandRange(-180.f, 180.f),
				FMath::FRandRange(-180.f, 180.f));
			const float S = FMath::FRandRange(0.55f, 1.10f) * FMath::Clamp(ScaleMultiplier, 0.5f, 1.6f);
			const FVector Vel = RadialDir * FMath::FRandRange(OutSpeedMin * 1.15f, OutSpeedMax * 1.25f)
				+ FVector(0.f, 0.f, FMath::FRandRange(UpSpeedMin * 1.10f, UpSpeedMax * 1.20f));
			const FVector AngVel(
				FMath::FRandRange(-560.f, 560.f),
				FMath::FRandRange(-560.f, 560.f),
				FMath::FRandRange(-560.f, 560.f));

			if (ABlueCrystalDeathShard* Shard = World->SpawnActor<ABlueCrystalDeathShard>(SpawnPos, SpawnRot, SP))
			{
				Shard->LaunchRigidChunk(ShardMesh, ShardMat, SpawnPos, SpawnRot, FVector(S), Vel, AngVel, FMath::FRandRange(6.5f, 10.5f));
			}
		}
	}

	// 3) Sapphire crystal & stone impact particle burst + spatial rock/crystal shatter audio + camera shake
	if (UParticleSystem* ShatterPS = LoadObject<UParticleSystem>(nullptr, SymbioticKitAssets::IceImpactParticlePath))
	{
		const float PsScale = (Mode == ESymbioticStoneBurstMode::MeteorImpactShatter) ? 1.75f : 2.35f;
		UGameplayStatics::SpawnEmitterAtLocation(
			World, ShatterPS, Origin + FVector(0.f, 0.f, (BaseZMin + BaseZMax) * 0.5f),
			FRotator::ZeroRotator, FVector(PsScale), true, EPSCPoolMethod::AutoRelease);
	}

	// Awakening battle trigger & Death shatter both play Researcher's radial burst explosion SFX (`S_CrystalResearcher_ResonancePulse`)!
	USoundBase* BurstSfx = LoadObject<USoundBase>(
		nullptr,
		(Mode == ESymbioticStoneBurstMode::MeteorImpactShatter)
			? SymbioticKitAssets::ImpactCrystalSfxPath
			: SymbioticKitAssets::ResearcherBurstSfxPath);
	if (BurstSfx)
	{
		const float Vol = (Mode == ESymbioticStoneBurstMode::MeteorImpactShatter) ? 1.12f : 1.26f;
		const float Pitch = (Mode == ESymbioticStoneBurstMode::MeteorImpactShatter)
			? FMath::FRandRange(0.84f, 0.94f)
			: FMath::FRandRange(0.95f, 1.03f);
		UGameplayStatics::PlaySoundAtLocation(
			World, BurstSfx, Origin + FVector(0.f, 0.f, 85.f),
			Vol, Pitch, 0.f,
			SymbioticKitAssets::GetSpatialAttenuation(2800.f));
	}

	SymbioticKitAssets::ShakeLocalCamerasNear(World, Origin, ShakeDist, ShakeScale);
}

void ASymbioticStoneShedBurstVFX::SpawnDeathModelSplitLocal(
	UWorld* World,
	const USkeletalMeshComponent* BossMesh,
	const FVector& FallbackGroundOrigin)
{
	if (!World || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}

	const FTransform MeshWorldTf = BossMesh ? BossMesh->GetComponentTransform() : FTransform(FallbackGroundOrigin);
	const FVector CenterWorld = BossMesh && BossMesh->DoesSocketExist(FName(TEXT("spine_01")))
		? BossMesh->GetSocketLocation(FName(TEXT("spine_01")))
		: (FallbackGroundOrigin + FVector(0.f, 0.f, 130.f));

	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	// 1) Launch ALL 8 bespoke anatomical & crystal split Boss fragments from their EXACT live skeletal transforms!
	for (int32 i = 0; i < UE_ARRAY_COUNT(SymbioticKitAssets::DeathSplitSpecs); ++i)
	{
		const auto& Spec = SymbioticKitAssets::DeathSplitSpecs[i];
		UStaticMesh* PartMesh = LoadObject<UStaticMesh>(nullptr, Spec.MeshPath);
		if (!PartMesh)
		{
			continue;
		}

		FVector SpawnPos = MeshWorldTf.TransformPosition(Spec.FallbackLocalCm);
		FRotator SpawnRot = MeshWorldTf.GetRotation().Rotator();
		if (BossMesh && BossMesh->DoesSocketExist(FName(Spec.BoneName)))
		{
			const FTransform BoneTf = BossMesh->GetSocketTransform(FName(Spec.BoneName), RTS_World);
			SpawnPos = BoneTf.GetLocation();
			// Offset CrownSide slightly left so both crystal crown halves separate cleanly without initial overlap!
			if (i == 1)
			{
				SpawnPos += MeshWorldTf.TransformVectorNoScale(FVector(-26.f, 0.f, -6.f));
			}
		}

		// Clamp minimum spawn Z cleanly above floor so Chaos convex hulls bounce & settle naturally with zero ground clip!
		SpawnPos.Z = FMath::Max(SpawnPos.Z, FallbackGroundOrigin.Z + 32.f);

		FVector OutDir = MeshWorldTf.TransformVectorNoScale(Spec.RadialDirLocal).GetSafeNormal2D();
		if (OutDir.IsNearlyZero())
		{
			OutDir = (SpawnPos - CenterWorld).GetSafeNormal2D();
		}
		if (OutDir.IsNearlyZero())
		{
			const float Ang = float(i) * (2.f * PI / 8.f);
			OutDir = FVector(FMath::Cos(Ang), FMath::Sin(Ang), 0.f);
		}

		const FVector Vel = OutDir * FMath::FRandRange(Spec.OutSpeedMin, Spec.OutSpeedMax)
			+ FVector(0.f, 0.f, FMath::FRandRange(Spec.UpSpeedMin, Spec.UpSpeedMax));
		const FVector AngVel(
			FMath::FRandRange(-280.f, 280.f),
			FMath::FRandRange(-280.f, 280.f),
			FMath::FRandRange(-280.f, 280.f));

		// Pass nullptr for override material -> preserves multi-slot dead Upper & BoneLegs materials baked onto each fragment!
		if (ABlueCrystalDeathShard* PartActor = World->SpawnActor<ABlueCrystalDeathShard>(SpawnPos, SpawnRot, SP))
		{
			PartActor->LaunchRigidChunk(
				PartMesh,
				nullptr,
				SpawnPos,
				SpawnRot,
				FVector::OneVector,
				Vel,
				AngVel,
				FMath::FRandRange(18.0f, 23.0f));
		}
	}

	// 2) Accompanying 16 sapphire crystal shards + 10 fractured quarry basalt rubble chunks scattering across the floor!
	SpawnBurstLocal(World, FallbackGroundOrigin, ESymbioticStoneBurstMode::DeathCollapseShatter, 1.05f);
}

// ============================================================================
// ASymbioticHeartResonanceWaveVFX (Foreman-Style Concentric Expanding Wave — Crimson/Sapphire Recolor)
// ============================================================================

ASymbioticHeartResonanceWaveVFX::ASymbioticHeartResonanceWaveVFX()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = false;
	SetActorEnableCollision(false);

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	WavePlane = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("WavePlane"));
	WavePlane->SetupAttachment(Root);
	SymbioticKitAssets::ConfigureVfxMesh(WavePlane, 6000.f);
	WavePlane->SetTranslucentSortPriority(3);

	FlashLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("FlashLight"));
	FlashLight->SetupAttachment(Root);
	FlashLight->SetCastShadows(false);
	FlashLight->SetIntensityUnits(ELightUnits::Candelas);
	FlashLight->SetIntensity(14.f);
	FlashLight->SetAttenuationRadius(780.f);
	FlashLight->SetLightColor(FLinearColor(0.88f, 0.14f, 0.42f));
	FlashLight->SetRelativeLocation(FVector(0.f, 0.f, 120.f));
}

void ASymbioticHeartResonanceWaveVFX::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	if (!bIncludeVisuals)
	{
		return;
	}
	Out.AddUnique(FSoftObjectPath(SymbioticKitAssets::PlaneMeshPath));
	Out.AddUnique(FSoftObjectPath(SymbioticKitAssets::ResonanceWaveMatPath));
	Out.AddUnique(FSoftObjectPath(SymbioticKitAssets::ResonanceSigilMatPath));
	Out.AddUnique(FSoftObjectPath(SymbioticKitAssets::ConstructPurpleSigilTexPath));
	Out.AddUnique(FSoftObjectPath(SymbioticKitAssets::CrimsonWaveFallbackMatPath));
	Out.AddUnique(FSoftObjectPath(SymbioticKitAssets::HeartResonanceSfxPath));
}

void ASymbioticHeartResonanceWaveVFX::SpawnPulseLocal(UWorld* World, const FVector& Origin, float MaxRadiusCm, int32 PulseIndex)
{
	if (!World || World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	if (ASymbioticHeartResonanceWaveVFX* Wave = World->SpawnActor<ASymbioticHeartResonanceWaveVFX>(Origin, FRotator::ZeroRotator, SP))
	{
		Wave->InitPulse(Origin, MaxRadiusCm, PulseIndex);
	}
}

void ASymbioticHeartResonanceWaveVFX::InitPulse(const FVector& Origin, float InMaxRadiusCm, int32 PulseIndex)
{
	if (GetNetMode() == NM_DedicatedServer)
	{
		Destroy();
		return;
	}

	// Ground snap Z, keeping expanding Heart Resonance shockwave ring STRICTLY HORIZONTAL (Pitch=0, Roll=0)
	// matching the horizontal ResonanceSigil (+2 cm above sigil to prevent Z-fighting on uneven cavern terrain)!
	FVector GroundLoc = Origin;
	if (UWorld* World = GetWorld())
	{
		FHitResult Hit;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(SymbioticResonanceFloor), false, this);
		if (World->LineTraceSingleByChannel(Hit, Origin + FVector(0.f, 0.f, 140.f), Origin - FVector(0.f, 0.f, 360.f), ECC_WorldStatic, Q)
			&& Hit.ImpactNormal.Z >= 0.45f)
		{
			GroundLoc = Hit.ImpactPoint;
		}
	}
	SetActorLocationAndRotation(
		FVector(Origin.X, Origin.Y, GroundLoc.Z + 16.0f),
		FRotator::ZeroRotator);

	Duration = 0.48f;
	StartRadius = 80.f;
	EndRadius = FMath::Max(260.f, InMaxRadiusCm);
	Elapsed = 0.f;

	UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, SymbioticKitAssets::PlaneMeshPath);
	if (Plane && WavePlane)
	{
		WavePlane->SetStaticMesh(Plane);
		UMaterialInterface* BaseMat = LoadObject<UMaterialInterface>(nullptr, SymbioticKitAssets::ResonanceWaveMatPath);
		if (!BaseMat)
		{
			BaseMat = LoadObject<UMaterialInterface>(nullptr, SymbioticKitAssets::CrimsonWaveFallbackMatPath);
		}
		if (BaseMat)
		{
			WaveMID = UMaterialInstanceDynamic::Create(BaseMat, this);
			WavePlane->SetMaterial(0, WaveMID);
			WaveMID->SetScalarParameterValue(TEXT("Progress"), 0.f);
			WaveMID->SetScalarParameterValue(TEXT("WaveTime"), 0.f);
			WaveMID->SetScalarParameterValue(TEXT("OpacityScale"), 0.68f);
		}
		const float InitS = StartRadius / 50.f;
		WavePlane->SetRelativeScale3D(FVector(InitS, InitS, 1.f));
		WavePlane->SetVisibility(true);
	}

	// Dedicated bespoke Heart Resonance audio (`S_SymbioticHeart_HeartResonance`, 2.66s) is owned cleanly by ASymbioticHeartBoss
	// when HeartResonance starts (preventing 6 overlapping clips); each expanding ring still delivers camera thump!
	(void)PulseIndex;
	SymbioticKitAssets::ShakeLocalCamerasNear(GetWorld(), Origin, EndRadius * 1.45f, 0.36f);
	SetLifeSpan(Duration + 0.14f);
}

void ASymbioticHeartResonanceWaveVFX::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Elapsed += DeltaSeconds;
	const float P = FMath::Clamp(Elapsed / FMath::Max(0.1f, Duration), 0.f, 1.f);
	// Exact Foreman energetic expansion curve (1 - (1 - P)^2.25) sweeping crisply across the cavern floor!
	const float Eased = 1.f - FMath::Pow(1.f - P, 2.25f);
	const float CurR = FMath::Lerp(StartRadius, EndRadius, Eased);
	const float S = CurR / 50.f;
	if (WavePlane)
	{
		WavePlane->SetRelativeScale3D(FVector(S, S, 1.f));
	}
	if (WaveMID)
	{
		WaveMID->SetScalarParameterValue(TEXT("Progress"), P);
		WaveMID->SetScalarParameterValue(TEXT("WaveTime"), Elapsed);
	}
	if (FlashLight)
	{
		FlashLight->SetIntensity(14.f * (1.f - P) * (1.f - P));
	}
	if (Elapsed >= Duration)
	{
		Destroy();
	}
}

// ============================================================================
// ASymbioticCrystalMeteor (Replicated Falling Crystal Meteor — Attack #2)
// ============================================================================

ASymbioticCrystalMeteor::ASymbioticCrystalMeteor()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	bAlwaysRelevant = true;
	SetReplicateMovement(false);
	SetActorEnableCollision(false);

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	MeteorMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("MeteorMesh"));
	MeteorMesh->SetupAttachment(Root);
	SymbioticKitAssets::ConfigureVfxMesh(MeteorMesh, 6500.f);
	MeteorMesh->SetCastShadow(true);

	WarningRingMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("WarningRingMesh"));
	WarningRingMesh->SetupAttachment(Root);
	WarningRingMesh->SetUsingAbsoluteRotation(true);
	SymbioticKitAssets::ConfigureVfxMesh(WarningRingMesh, 6500.f);
	WarningRingMesh->SetTranslucentSortPriority(3);

	ImpactGlowLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("ImpactGlowLight"));
	ImpactGlowLight->SetupAttachment(Root);
	ImpactGlowLight->SetCastShadows(false);
	ImpactGlowLight->SetIntensityUnits(ELightUnits::Candelas);
	ImpactGlowLight->SetIntensity(8.f);
	ImpactGlowLight->SetAttenuationRadius(360.f);
	ImpactGlowLight->SetLightColor(FLinearColor(0.20f, 0.56f, 1.0f));
	ImpactGlowLight->SetRelativeLocation(FVector(0.f, 0.f, 45.f));
}

void ASymbioticCrystalMeteor::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	if (!bIncludeVisuals)
	{
		return;
	}
	Out.AddUnique(FSoftObjectPath(SymbioticKitAssets::CrystalMeteorMeshPath));
	Out.AddUnique(FSoftObjectPath(SymbioticKitAssets::CrystalMeteorMatPath));
	Out.AddUnique(FSoftObjectPath(SymbioticKitAssets::MeteorSigilMatPath));
	Out.AddUnique(FSoftObjectPath(SymbioticKitAssets::ConstructPurpleSigilTexPath));
	Out.AddUnique(FSoftObjectPath(SymbioticKitAssets::SapphireShockwaveMatPath));
	Out.AddUnique(FSoftObjectPath(SymbioticKitAssets::PlaneMeshPath));
	ASymbioticStoneShedBurstVFX::GatherAssetPaths(Out, true);
}

void ASymbioticCrystalMeteor::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ASymbioticCrystalMeteor, ImpactPoint);
	DOREPLIFETIME(ASymbioticCrystalMeteor, ImpactNormal);
	DOREPLIFETIME(ASymbioticCrystalMeteor, FallSeconds);
	DOREPLIFETIME(ASymbioticCrystalMeteor, ImpactRadiusCm);
	DOREPLIFETIME(ASymbioticCrystalMeteor, StartHeightCm);
	DOREPLIFETIME(ASymbioticCrystalMeteor, bShowIndividualSigil);
	DOREPLIFETIME(ASymbioticCrystalMeteor, bImpacted);
}

void ASymbioticCrystalMeteor::ArmMeteor(
	APawn* InOwnerBoss,
	const FVector& InImpactPoint,
	const FVector& InImpactNormal,
	float InFallSeconds,
	float InImpactRadiusCm,
	float InBaseMagicDamage,
	float InStunSeconds,
	int32 InMagicVulnStacks,
	float InMagicVulnDuration,
	bool bInShowIndividualSigil)
{
	OwnerBoss = InOwnerBoss;
	ImpactPoint = InImpactPoint;
	ImpactNormal = InImpactNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	FallSeconds = FMath::Clamp(InFallSeconds, 0.25f, 2.0f);
	ImpactRadiusCm = FMath::Clamp(InImpactRadiusCm, 75.f, 520.f);
	BaseMagicDamage = FMath::Max(1.f, InBaseMagicDamage);
	StunSeconds = FMath::Max(0.f, InStunSeconds);
	MagicVulnStacks = FMath::Max(0, InMagicVulnStacks);
	MagicVulnDuration = FMath::Max(1.f, InMagicVulnDuration);
	bShowIndividualSigil = bInShowIndividualSigil;

	// Probe cavern ceiling height above ImpactPoint so meteor never spawns clipping above low mine tunnels!
	StartHeightCm = 680.f;
	if (UWorld* World = GetWorld())
	{
		FHitResult CeilHit;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(SymbioticMeteorCeiling), false, this);
		if (InOwnerBoss)
		{
			Q.AddIgnoredActor(InOwnerBoss);
		}
		if (World->LineTraceSingleByChannel(
			CeilHit,
			InImpactPoint + FVector(0.f, 0.f, 120.f),
			InImpactPoint + FVector(0.f, 0.f, 760.f),
			ECC_WorldStatic,
			Q))
		{
			StartHeightCm = FMath::Clamp(CeilHit.ImpactPoint.Z - InImpactPoint.Z - 70.f, 260.f, 680.f);
		}
	}

	SetActorLocation(ImpactPoint);
	if (GetNetMode() != NM_DedicatedServer)
	{
		InitVisualsLocal();
	}
	ForceNetUpdate();
}

void ASymbioticCrystalMeteor::BeginPlay()
{
	Super::BeginPlay();
	if (GetNetMode() == NM_DedicatedServer)
	{
		if (MeteorMesh) MeteorMesh->SetVisibility(false, true);
		if (WarningRingMesh) WarningRingMesh->SetVisibility(false, true);
		if (ImpactGlowLight) ImpactGlowLight->SetVisibility(false);
	}
	else if (!ImpactPoint.IsNearlyZero())
	{
		InitVisualsLocal();
	}
	SetLifeSpan(FMath::Max(3.5f, FallSeconds + 2.5f));
}

void ASymbioticCrystalMeteor::InitVisualsLocal()
{
	if (bVisualsInit || GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	bVisualsInit = true;
	SetActorLocation(ImpactPoint);

	SpinYawDeg = FMath::FRandRange(-180.f, 180.f);
	SpinPitchDeg = FMath::FRandRange(-14.f, 14.f);

	if (MeteorMesh)
	{
		if (UStaticMesh* SM = LoadObject<UStaticMesh>(nullptr, SymbioticKitAssets::CrystalMeteorMeshPath))
		{
			MeteorMesh->SetStaticMesh(SM);
		}
		if (UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, SymbioticKitAssets::CrystalMeteorMatPath))
		{
			MeteorMesh->SetMaterial(0, Mat);
		}
		MeteorMesh->SetRelativeLocation(FVector(0.f, 0.f, StartHeightCm));
		MeteorMesh->SetRelativeScale3D(FVector(0.22f));
		MeteorMesh->SetVisibility(true);
	}

	if (WarningRingMesh && bShowIndividualSigil)
	{
		UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, SymbioticKitAssets::PlaneMeshPath);
		UMaterialInterface* SigilMat = LoadObject<UMaterialInterface>(nullptr, SymbioticKitAssets::MeteorSigilMatPath);
		if (!SigilMat)
		{
			SigilMat = LoadObject<UMaterialInterface>(nullptr, SymbioticKitAssets::SapphireShockwaveMatPath);
		}
		if (Plane && SigilMat)
		{
			WarningRingMesh->SetStaticMesh(Plane);
			WarningRingMID = WarningRingMesh->CreateDynamicMaterialInstance(0, SigilMat);
			// Keep individual meteor warning sigil strictly horizontal (Pitch=0, Roll=0) for accurate 2D radius readability on uneven cavern floors!
			WarningRingMesh->SetWorldLocationAndRotation(ImpactPoint + FVector(0.f, 0.f, 12.0f), FRotator::ZeroRotator);
			// Exact 1:1 scale matching ImpactRadiusCm (Plane is 100x100 cm -> radius 50 cm)
			const float FullScale = ImpactRadiusCm / 50.f;
			WarningRingMesh->SetRelativeScale3D(FVector(FullScale, FullScale, 1.f));
			WarningRingMesh->SetVisibility(true);
			if (WarningRingMID)
			{
				WarningRingMID->SetScalarParameterValue(TEXT("Progress"), 0.f);
				WarningRingMID->SetScalarParameterValue(TEXT("Fade"), 1.f);
				WarningRingMID->SetScalarParameterValue(TEXT("PulseFlash"), 0.f);
			}
		}
	}
	else if (WarningRingMesh)
	{
		WarningRingMesh->SetVisibility(false, true);
	}
}

void ASymbioticCrystalMeteor::UpdateFallingVisualsLocal(float Progress01, float DeltaSeconds)
{
	if (!bVisualsInit)
	{
		InitVisualsLocal();
	}

	// 0.00..0.24: rapid arcane materialization overhead; 0.24..1.00: accelerating ballistic plunge (p^2.35)!
	const float GrowAlpha = FMath::SmoothStep(0.0f, 0.24f, Progress01);
	const float DropP = FMath::Clamp((Progress01 - 0.14f) / 0.86f, 0.f, 1.f);
	const float DropEase = FMath::Pow(DropP, 2.35f);
	const float CurZ = FMath::Lerp(StartHeightCm, 38.f, DropEase);

	SpinYawDeg += 260.f * DeltaSeconds;
	if (MeteorMesh && !bImpacted)
	{
		MeteorMesh->SetRelativeLocation(FVector(0.f, 0.f, CurZ));
		MeteorMesh->SetRelativeRotation(FRotator(SpinPitchDeg, SpinYawDeg, 0.f));
		MeteorMesh->SetRelativeScale3D(FVector(FMath::Lerp(0.18f, 0.96f, GrowAlpha)));
	}

	if (WarningRingMesh && bShowIndividualSigil && !bImpacted)
	{
		// Keep outer arcane magic circle strictly matched 1:1 to exact ImpactRadiusCm; shader handles radial unfold + warning surge!
		const float FullScale = ImpactRadiusCm / 50.f;
		WarningRingMesh->SetRelativeScale3D(FVector(FullScale, FullScale, 1.f));
		if (WarningRingMID)
		{
			const float FadeIn = FMath::SmoothStep(0.f, 0.14f, Progress01);
			const float PreImpactSurge = FMath::SmoothStep(0.60f, 1.0f, Progress01);
			WarningRingMID->SetScalarParameterValue(TEXT("Progress"), Progress01);
			WarningRingMID->SetScalarParameterValue(TEXT("Fade"), FadeIn);
			WarningRingMID->SetScalarParameterValue(TEXT("PulseFlash"), PreImpactSurge);
		}
	}

	if (ImpactGlowLight && !bImpacted)
	{
		ImpactGlowLight->SetIntensity(FMath::Lerp(4.f, 24.f, Progress01 * Progress01));
	}
}

void ASymbioticCrystalMeteor::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (bImpacted)
	{
		if (GetNetMode() != NM_DedicatedServer && ImpactGlowLight)
		{
			const float Post = Elapsed - FallSeconds;
			ImpactGlowLight->SetIntensity(FMath::Max(0.f, 36.f * (1.f - Post * 3.2f)));
		}
		Elapsed += DeltaSeconds;
		return;
	}

	Elapsed += DeltaSeconds;
	const float P = FMath::Clamp(Elapsed / FMath::Max(0.05f, FallSeconds), 0.f, 1.f);
	if (GetNetMode() != NM_DedicatedServer)
	{
		UpdateFallingVisualsLocal(P, DeltaSeconds);
	}

	if (HasAuthority() && Elapsed >= FallSeconds)
	{
		DetonateAuthority();
	}
}

void ASymbioticCrystalMeteor::DetonateAuthority()
{
	if (bImpacted || !HasAuthority())
	{
		return;
	}
	bImpacted = true;

	UWorld* World = GetWorld();
	APawn* BossPawn = OwnerBoss.Get();
	AController* BossCtrl = BossPawn ? BossPawn->GetController() : nullptr;
	ASymbioticHeartBoss* SymbBoss = Cast<ASymbioticHeartBoss>(BossPawn);

	if (World)
	{
		auto ApplyMeteorImpactTo = [&](APawn* Candidate)
		{
			if (!IsValid(Candidate) || Candidate == BossPawn)
			{
				return;
			}
			// Zero friendly fire on fellow hostile monsters; hit players & PlayerAllies!
			const bool bIsPlayer = Candidate->IsPlayerControlled();
			const bool bIsAlly = Candidate->ActorHasTag(TEXT("PlayerAlly")) || Candidate->ActorHasTag(TEXT("Friendly"));
			if (!bIsPlayer && !bIsAlly)
			{
				return;
			}
			const UFPSCombatHealthComponent* Health = Candidate->FindComponentByClass<UFPSCombatHealthComponent>();
			if (Health && Health->IsDead())
			{
				return;
			}

			const FVector Loc = Candidate->GetActorLocation();
			const float Dist2D = FVector::Dist2D(Loc, ImpactPoint);
			const float DistZ = FMath::Abs(Loc.Z - ImpactPoint.Z);
			if (Dist2D > ImpactRadiusCm || DistZ > 220.f)
			{
				return;
			}

			// Respect player Dodge i-frames cleanly!
			const AFPSGAMECharacter* FPSChar = Cast<AFPSGAMECharacter>(Candidate);
			if ((Health && Health->IsInvulnerable()) || (FPSChar && FPSChar->IsDodging()))
			{
				return;
			}

			// 1) Official Magic Damage through mdef + MagicVulnerabilityMultiplier
			UGameplayStatics::ApplyDamage(
				Candidate,
				BaseMagicDamage,
				BossCtrl,
				BossPawn ? static_cast<AActor*>(BossPawn) : static_cast<AActor*>(this),
				UStatusMagicDamage::StaticClass());

			// 2) Apply 2.0 s Stun + 2 stacks of 15.0 s Magic Vulnerability!
			const bool bStillAlive = !Health || !Health->IsDead();
			if (bStillAlive)
			{
				if (UCombatStatusFormula* Status = UCombatStatusFormula::GetOrAdd(Candidate))
				{
					if (MagicVulnStacks > 0)
					{
						Status->AddMagicVulnerabilityUncapped(MagicVulnStacks, MagicVulnDuration);
					}
					if (StunSeconds > 0.f)
					{
						Status->AddStun(StunSeconds);
						// Only notify Boss for Stun->Grab combo if victim was genuinely stunned (not stun-resisted / immune)!
						if (bIsPlayer && SymbBoss && Status->IsStunned())
						{
							SymbBoss->NotifyMeteorStunnedTarget(Candidate);
						}
					}
				}
			}
		};

		for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
		{
			if (APlayerController* PC = It->Get())
			{
				ApplyMeteorImpactTo(PC->GetPawn());
			}
		}
		TArray<APawn*> Allies;
		MonsterTargeting::GatherActivePlayerAllies(World, Allies);
		for (APawn* Ally : Allies)
		{
			ApplyMeteorImpactTo(Ally);
		}
	}

	if (GetNetMode() != NM_DedicatedServer)
	{
		PresentImpactLocal();
	}
	ForceNetUpdate();
	SetLifeSpan(0.65f);
}

void ASymbioticCrystalMeteor::OnRep_Impacted()
{
	if (bImpacted)
	{
		PresentImpactLocal();
	}
}

void ASymbioticCrystalMeteor::PresentImpactLocal()
{
	if (bImpactPresented || GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	bImpactPresented = true;

	if (MeteorMesh)
	{
		MeteorMesh->SetVisibility(false, true);
	}
	if (WarningRingMesh)
	{
		WarningRingMesh->SetVisibility(false, true);
	}
	ASymbioticStoneShedBurstVFX::SpawnBurstLocal(GetWorld(), ImpactPoint, ESymbioticStoneBurstMode::MeteorImpactShatter, 1.05f);
}

// ============================================================================
// ASymbioticMeteorBarrage (Tracking 280 cm Magic Circle -> 0.25 s Early Lock -> 3 Locked Waves!)
// ============================================================================

ASymbioticMeteorBarrage::ASymbioticMeteorBarrage()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	bAlwaysRelevant = true;
	SetReplicateMovement(false);
	SetActorEnableCollision(false);

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	SigilMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("SigilMesh"));
	SigilMesh->SetupAttachment(Root);
	SigilMesh->SetUsingAbsoluteRotation(true);
	SymbioticKitAssets::ConfigureVfxMesh(SigilMesh, 7200.f);
	SigilMesh->SetTranslucentSortPriority(3);
	SigilMesh->SetVisibility(false, true);
}

void ASymbioticMeteorBarrage::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ASymbioticMeteorBarrage, CurrentGroundPos);
	DOREPLIFETIME(ASymbioticMeteorBarrage, CurrentGroundNormal);
	DOREPLIFETIME(ASymbioticMeteorBarrage, ImpactRadiusCm);
	DOREPLIFETIME(ASymbioticMeteorBarrage, CastDurationSeconds);
	DOREPLIFETIME(ASymbioticMeteorBarrage, LockTimeSeconds);
	DOREPLIFETIME(ASymbioticMeteorBarrage, WaveIntervalSeconds);
	DOREPLIFETIME(ASymbioticMeteorBarrage, FallSeconds);
	DOREPLIFETIME(ASymbioticMeteorBarrage, bPositionLocked);
	DOREPLIFETIME(ASymbioticMeteorBarrage, bFinished);
	DOREPLIFETIME(ASymbioticMeteorBarrage, bCancelled);
	DOREPLIFETIME(ASymbioticMeteorBarrage, PulseFlashSerial);
}

void ASymbioticMeteorBarrage::SnapToFloor(const FVector& QueryXY, FVector& OutGroundPoint, FVector& OutGroundNormal) const
{
	OutGroundPoint = QueryXY;
	OutGroundNormal = FVector::UpVector;
	const UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	FHitResult Hit;
	FCollisionQueryParams QP(SCENE_QUERY_STAT(SymbioticBarrageFloor), false, this);
	if (OwnerBoss.IsValid()) QP.AddIgnoredActor(OwnerBoss.Get());
	if (TargetPawn.IsValid()) QP.AddIgnoredActor(TargetPawn.Get());
	if (World->LineTraceSingleByChannel(Hit, QueryXY + FVector(0.f, 0.f, 260.f), QueryXY - FVector(0.f, 0.f, 520.f), ECC_WorldStatic, QP)
		&& Hit.ImpactNormal.Z >= 0.45f)
	{
		OutGroundPoint = Hit.ImpactPoint;
	}
	else if (const ACharacter* TgtChar = Cast<ACharacter>(TargetPawn.Get()))
	{
		OutGroundPoint.Z = TgtChar->GetActorLocation().Z - TgtChar->GetSimpleCollisionHalfHeight();
	}
	// Always keep meteor tracking/locked magic circle strictly horizontal (UpVector) regardless of floor bumps!
	OutGroundNormal = FVector::UpVector;
}

void ASymbioticMeteorBarrage::ConfigureAndStart(
	APawn* InOwnerBoss,
	APawn* InTarget,
	float InCastDurationSeconds,
	float InLockBeforeSpawnSeconds,
	float InWaveIntervalSeconds,
	float InFallSeconds,
	float InImpactRadiusCm,
	float InBaseMagicDamage,
	float InStunSeconds,
	int32 InMagicVulnStacks,
	float InMagicVulnDuration)
{
	OwnerBoss = InOwnerBoss;
	TargetPawn = InTarget;
	CastDurationSeconds = FMath::Clamp(InCastDurationSeconds, 0.45f, 3.0f);
	LockTimeSeconds = FMath::Max(0.10f, CastDurationSeconds - FMath::Clamp(InLockBeforeSpawnSeconds, 0.05f, 0.90f));
	WaveIntervalSeconds = FMath::Clamp(InWaveIntervalSeconds, 0.15f, 1.5f);
	FallSeconds = FMath::Clamp(InFallSeconds, 0.25f, 1.8f);
	ImpactRadiusCm = FMath::Clamp(InImpactRadiusCm, 100.f, 520.f);
	BaseMagicDamage = FMath::Max(1.f, InBaseMagicDamage);
	StunSeconds = FMath::Max(0.f, InStunSeconds);
	MagicVulnStacks = FMath::Max(0, InMagicVulnStacks);
	MagicVulnDuration = FMath::Max(1.f, InMagicVulnDuration);

	FVector InitPos = IsValid(InTarget) ? InTarget->GetActorLocation() : GetActorLocation();
	FVector GroundPos, GroundNrm;
	SnapToFloor(InitPos, GroundPos, GroundNrm);
	CurrentGroundPos = GroundPos;
	CurrentGroundNormal = GroundNrm;
	SetActorLocation(GroundPos);

	if (GetNetMode() != NM_DedicatedServer)
	{
		InitVisualsLocal();
	}
	SetLifeSpan(CastDurationSeconds + 2.f * WaveIntervalSeconds + FallSeconds + 1.2f);
	ForceNetUpdate();
}

void ASymbioticMeteorBarrage::CancelBeforeLaunch()
{
	if (!HasAuthority() || WavesSpawned > 0 || bCancelled)
	{
		return;
	}
	bCancelled = true;
	bFinished = true;
	ForceNetUpdate();
	SetLifeSpan(0.45f);
}

void ASymbioticMeteorBarrage::BeginPlay()
{
	Super::BeginPlay();
	if (GetNetMode() == NM_DedicatedServer)
	{
		if (SigilMesh) SigilMesh->SetVisibility(false, true);
	}
	else if (!FVector(CurrentGroundPos).IsNearlyZero())
	{
		InitVisualsLocal();
	}
}

void ASymbioticMeteorBarrage::InitVisualsLocal()
{
	if (bVisualsInit || GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	bVisualsInit = true;
	SmoothedVisualGroundPos = FVector(CurrentGroundPos);
	bHasSmoothedVisualPos = true;
	SetActorLocation(SmoothedVisualGroundPos);
	if (SigilMesh)
	{
		UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, SymbioticKitAssets::PlaneMeshPath);
		UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, SymbioticKitAssets::MeteorSigilMatPath);
		if (!Mat) Mat = LoadObject<UMaterialInterface>(nullptr, SymbioticKitAssets::SapphireShockwaveMatPath);
		if (Plane && Mat)
		{
			SigilMesh->SetStaticMesh(Plane);
			SigilMID = SigilMesh->CreateDynamicMaterialInstance(0, Mat);
			// Strictly horizontal (Pitch=0, Roll=0) 280 cm meteor warning circle on uneven cavern floors!
			SigilMesh->SetWorldLocationAndRotation(FVector(CurrentGroundPos) + FVector(0.f, 0.f, 12.0f), FRotator::ZeroRotator);
			const float Scale = ImpactRadiusCm / 50.f;
			SigilMesh->SetRelativeScale3D(FVector(Scale, Scale, 1.f));
			SigilMesh->SetVisibility(true);
			if (SigilMID)
			{
				SigilMID->SetScalarParameterValue(TEXT("Progress"), 0.f);
				SigilMID->SetScalarParameterValue(TEXT("Fade"), 0.f);
				SigilMID->SetScalarParameterValue(TEXT("PulseFlash"), 0.f);
			}
		}
	}
}

void ASymbioticMeteorBarrage::OnRep_State()
{
	if (PulseFlashSerial != LastSeenPulseSerial)
	{
		LastSeenPulseSerial = PulseFlashSerial;
		LocalPulseFlash = 1.0f;
	}
}

void ASymbioticMeteorBarrage::SpawnLockedWaveAuthority(int32 WaveIdx)
{
	UWorld* World = GetWorld();
	if (!World || !HasAuthority())
	{
		return;
	}
	// All 3 consecutive waves drop squarely onto the EXACT locked ground magic circle position!
	const FVector LockedPos = FVector(CurrentGroundPos);
	const FVector LockedNrm = FVector(CurrentGroundNormal).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	if (ASymbioticCrystalMeteor* Meteor = World->SpawnActor<ASymbioticCrystalMeteor>(LockedPos, FRotator::ZeroRotator, SP))
	{
		Meteor->ArmMeteor(
			OwnerBoss.Get(),
			LockedPos,
			LockedNrm,
			FallSeconds,
			ImpactRadiusCm,
			BaseMagicDamage,
			StunSeconds,
			MagicVulnStacks,
			MagicVulnDuration,
			/*bInShowIndividualSigil=*/false);
	}
	++PulseFlashSerial;
	LocalPulseFlash = 1.0f;
	ForceNetUpdate();
	(void)WaveIdx;
}

void ASymbioticMeteorBarrage::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const float Dt = FMath::Clamp(DeltaSeconds, 0.f, 0.05f);
	Elapsed += Dt;

	if (HasAuthority() && !bCancelled)
	{
		// Abort cleanly if Boss dies before launching Wave 1
		const ASymbioticHeartBoss* Boss = Cast<ASymbioticHeartBoss>(OwnerBoss.Get());
		if (WavesSpawned == 0 && (!IsValid(Boss) || Boss->IsDead()))
		{
			CancelBeforeLaunch();
		}
		else
		{
			// Phase 1 (0.00 .. LockTimeSeconds = 1.00 s): Actively track player's ground position beneath their feet!
			if (!bPositionLocked)
			{
				if (Elapsed >= LockTimeSeconds)
				{
					// LOCK PERMANENTLY 0.25 s before first meteor spawns! Zero further tracking -> fair reaction dodge window!
					bPositionLocked = true;
					++PulseFlashSerial;
					LocalPulseFlash = 1.0f;
					ForceNetUpdate();
				}
				else if (APawn* Tgt = TargetPawn.Get(); IsValid(Tgt))
				{
					FVector GroundPos, GroundNrm;
					SnapToFloor(Tgt->GetActorLocation(), GroundPos, GroundNrm);
					// Smooth fast follow onto player's live feet (never teleports harshly, stays dead-on player!)
					const FVector Prev = FVector(CurrentGroundPos);
					const FVector Next = FMath::VInterpTo(Prev, GroundPos, Dt, 16.f);
					CurrentGroundPos = Next;
					CurrentGroundNormal = GroundNrm;
					SetActorLocation(Next);
				}
			}

			// Phase 2 (t = 1.25 s, 1.75 s, 2.25 s): Drop all 3 waves straight onto the EXACT locked magic circle!
			if (bPositionLocked)
			{
				while (WavesSpawned < 3 && Elapsed >= CastDurationSeconds + float(WavesSpawned) * WaveIntervalSeconds)
				{
					SpawnLockedWaveAuthority(WavesSpawned);
					++WavesSpawned;
				}
				const float AllImpactedAt = CastDurationSeconds + 2.f * WaveIntervalSeconds + FallSeconds + 0.08f;
				if (!bFinished && Elapsed >= AllImpactedAt)
				{
					bFinished = true;
					ForceNetUpdate();
					SetLifeSpan(0.45f);
				}
			}
		}
	}

	if (GetNetMode() != NM_DedicatedServer)
	{
		if (!bVisualsInit && !FVector(CurrentGroundPos).IsNearlyZero())
		{
			InitVisualsLocal();
		}
		const float TargetFade = (bFinished || bCancelled) ? 0.f : 1.f;
		LocalFade = FMath::FInterpTo(LocalFade, TargetFade, Dt, (bFinished || bCancelled) ? 7.5f : 9.0f);
		LocalPulseFlash = FMath::Max(0.f, LocalPulseFlash - Dt * 3.2f);

		if (SigilMesh)
		{
			const FVector TargetPos = FVector(CurrentGroundPos);
			if (!bHasSmoothedVisualPos || HasAuthority() || bPositionLocked || FVector::DistSquared(SmoothedVisualGroundPos, TargetPos) > 160000.f)
			{
				SmoothedVisualGroundPos = TargetPos;
				bHasSmoothedVisualPos = true;
			}
			else
			{
				// Silky-smooth remote-client interpolation between replicated FVector_NetQuantize tracking updates!
				SmoothedVisualGroundPos = FMath::VInterpTo(SmoothedVisualGroundPos, TargetPos, Dt, 18.f);
			}
			// Strictly horizontal (Pitch=0, Roll=0) regardless of uneven rock slopes underneath!
			SigilMesh->SetWorldLocationAndRotation(SmoothedVisualGroundPos + FVector(0.f, 0.f, 12.0f), FRotator::ZeroRotator);
			const float Scale = ImpactRadiusCm / 50.f;
			SigilMesh->SetRelativeScale3D(FVector(Scale, Scale, 1.f));
			SigilMesh->SetVisibility(LocalFade > 0.01f);
		}
		if (SigilMID)
		{
			// Countdown progress climbs 0->1 across chant -> locks at 1.0 across all 3 waves with crimson lock surge!
			const float Prog = FMath::Clamp(Elapsed / FMath::Max(0.2f, CastDurationSeconds), 0.f, 1.f);
			const float LockGlow = bPositionLocked ? FMath::Max(0.45f, LocalPulseFlash) : LocalPulseFlash;
			SigilMID->SetScalarParameterValue(TEXT("Progress"), Prog);
			SigilMID->SetScalarParameterValue(TEXT("Fade"), LocalFade);
			SigilMID->SetScalarParameterValue(TEXT("PulseFlash"), LockGlow);
		}
	}
}
