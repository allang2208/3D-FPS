#include "FreshlyCorruptedResearcher.h"

#include "BlueCrystalKnightAttacks.h"
#include "BlueCrystalResearcherAttacks.h"
#include "BlueCrystalShardProjectile.h"
#include "MonsterAIController.h"
#include "MonsterCombatComponent.h"
#include "../Skills/IceWallLandingCameraShake.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Particles/ParticleSystem.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/PhysicsConstraintTemplate.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

#if WITH_EDITOR
#include "AssetRegistry/AssetRegistryModule.h"
#include "Rendering/SkeletalMeshModel.h"
#endif

namespace FreshResearcherAssets
{
constexpr TCHAR MeshPath[]        = TEXT("/Game/Monsters/MineZombies/FreshlyCorruptedResearcher/Meshes/SK_FreshlyCorruptedResearcher.SK_FreshlyCorruptedResearcher");
constexpr TCHAR IdleAnimPath[]    = TEXT("/Game/Monsters/MineZombies/FreshlyCorruptedResearcher/Animations/A_FreshResearcher_Idle.A_FreshResearcher_Idle");
constexpr TCHAR WalkAnimPath[]    = TEXT("/Game/Monsters/MineZombies/FreshlyCorruptedResearcher/Animations/A_FreshResearcher_Walk.A_FreshResearcher_Walk");
constexpr TCHAR NeedleAnimPath[]  = TEXT("/Game/Monsters/MineZombies/FreshlyCorruptedResearcher/Animations/A_FreshResearcher_NeedleVolley.A_FreshResearcher_NeedleVolley");
constexpr TCHAR VeinAnimPath[]    = TEXT("/Game/Monsters/MineZombies/FreshlyCorruptedResearcher/Animations/A_FreshResearcher_VeinErupt.A_FreshResearcher_VeinErupt");
constexpr TCHAR PulseAnimPath[]   = TEXT("/Game/Monsters/MineZombies/FreshlyCorruptedResearcher/Animations/A_FreshResearcher_ResonancePulse.A_FreshResearcher_ResonancePulse");
constexpr TCHAR HitAnimPath[]     = TEXT("/Game/Monsters/MineZombies/FreshlyCorruptedResearcher/Animations/A_FreshResearcher_Hit.A_FreshResearcher_Hit");
constexpr TCHAR StaggerAnimPath[] = TEXT("/Game/Monsters/MineZombies/FreshlyCorruptedResearcher/Animations/A_FreshResearcher_Stagger.A_FreshResearcher_Stagger");
constexpr TCHAR DeathAnimPath[]   = TEXT("/Game/Monsters/MineZombies/FreshlyCorruptedResearcher/Animations/A_FreshResearcher_Death.A_FreshResearcher_Death");

constexpr TCHAR OutfitMatPath[]   = TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/Materials/M_Obs_AssistantFemale_Outfit.M_Obs_AssistantFemale_Outfit");
constexpr TCHAR HeadDebrisMeshPath[] = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Props/SM_CrystalResearcher_HeadDebris.SM_CrystalResearcher_HeadDebris");
constexpr TCHAR HeadDebrisMatPath[]  = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Materials/MI_CrystalResearcher_PropDebris.MI_CrystalResearcher_PropDebris");
constexpr TCHAR BurstPulseSfxPath[]  = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Audio/S_CrystalResearcher_ResonancePulse.S_CrystalResearcher_ResonancePulse");
constexpr TCHAR ShatterSfxPath[]     = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Audio/S_CrystalResearcher_DeathShatter.S_CrystalResearcher_DeathShatter");
constexpr TCHAR IceImpactParticlePath[] = TEXT("/Game/Skills/IceSpike/P_IceSpikeImpact.P_IceSpikeImpact");

USoundAttenuation* GetBurstAttenuation()
{
	static TStrongObjectPtr<USoundAttenuation> Atten;
	if (!Atten.IsValid())
	{
		USoundAttenuation* NewA = NewObject<USoundAttenuation>(GetTransientPackage());
		NewA->Attenuation.bAttenuate = true;
		NewA->Attenuation.bSpatialize = true;
		NewA->Attenuation.AttenuationShape = EAttenuationShape::Sphere;
		NewA->Attenuation.AttenuationShapeExtents = FVector(320.f, 0.f, 0.f);
		NewA->Attenuation.FalloffDistance = 2600.f;
		Atten.Reset(NewA);
	}
	return Atten.Get();
}
} // namespace FreshResearcherAssets

AFreshlyCorruptedResearcher::AFreshlyCorruptedResearcher(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	// Tailored female Observatory researcher capsule (~174 cm tall with crystal crown -> clean QuarryCavern NavData fit!)
	GetCapsuleComponent()->InitCapsuleSize(34.f, 86.f);
	BareSkullCapsuleRadius = 34.f;
	BareSkullCapsuleHalfHeight = 86.f;

	Tags.Remove(TEXT("BlueCrystalResearcher"));
	Tags.AddUnique(TEXT("FreshlyCorruptedResearcher"));
	Tags.AddUnique(TEXT("KnockdownImmune"));

	// Lv6 Elite Caster — shares BlueCrystalResearcher's full 3-skill crystal symbiont combat kit!
	Level = 6;
	Rank = EMonsterRank::Elite;
	MaxHealth = Health = 500.f;
	AttackDamage = 33.f;
	WalkSpeed = 195.f;
	// Exact match to measured A_FreshResearcher_Walk stance speed (98.93 cm/s -> zero foot skating!)
	AnimationWalkSpeed = 99.f;
	ExperienceReward = 260;
}

const TCHAR* AFreshlyCorruptedResearcher::GetResearcherMeshAssetPath() const   { return FreshResearcherAssets::MeshPath; }
const TCHAR* AFreshlyCorruptedResearcher::GetResearcherIdleAnimPath() const    { return FreshResearcherAssets::IdleAnimPath; }
const TCHAR* AFreshlyCorruptedResearcher::GetResearcherWalkAnimPath() const    { return FreshResearcherAssets::WalkAnimPath; }
const TCHAR* AFreshlyCorruptedResearcher::GetResearcherNeedleAnimPath() const  { return FreshResearcherAssets::NeedleAnimPath; }
const TCHAR* AFreshlyCorruptedResearcher::GetResearcherVeinAnimPath() const    { return FreshResearcherAssets::VeinAnimPath; }
const TCHAR* AFreshlyCorruptedResearcher::GetResearcherPulseAnimPath() const   { return FreshResearcherAssets::PulseAnimPath; }
const TCHAR* AFreshlyCorruptedResearcher::GetResearcherHitAnimPath() const     { return FreshResearcherAssets::HitAnimPath; }
const TCHAR* AFreshlyCorruptedResearcher::GetResearcherStaggerAnimPath() const { return FreshResearcherAssets::StaggerAnimPath; }
const TCHAR* AFreshlyCorruptedResearcher::GetResearcherDeathAnimPath() const   { return FreshResearcherAssets::DeathAnimPath; }

bool AFreshlyCorruptedResearcher::IsBodyRigidCrystalBone(FName BoneName) const
{
	// Freshly corrupted: ONLY the 4 newly erupted crystal monolith head chunks are rigid crystal!
	return BoneName == TEXT("CrystalHead_Core")
		|| BoneName == TEXT("CrystalHead_SpireL")
		|| BoneName == TEXT("CrystalHead_SpireR")
		|| BoneName == TEXT("CrystalHead_CrownB");
}

void AFreshlyCorruptedResearcher::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AFreshlyCorruptedResearcher, bHeadEruptionTriggered);
}

void AFreshlyCorruptedResearcher::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/AI/BP_MonsterAIController.BP_MonsterAIController_C")));
	Out.AddUnique(FSoftObjectPath(FreshResearcherAssets::MeshPath));
	Out.AddUnique(FSoftObjectPath(FreshResearcherAssets::IdleAnimPath));
	Out.AddUnique(FSoftObjectPath(FreshResearcherAssets::WalkAnimPath));
	Out.AddUnique(FSoftObjectPath(FreshResearcherAssets::NeedleAnimPath));
	Out.AddUnique(FSoftObjectPath(FreshResearcherAssets::VeinAnimPath));
	Out.AddUnique(FSoftObjectPath(FreshResearcherAssets::PulseAnimPath));
	Out.AddUnique(FSoftObjectPath(FreshResearcherAssets::HitAnimPath));
	Out.AddUnique(FSoftObjectPath(FreshResearcherAssets::StaggerAnimPath));
	Out.AddUnique(FSoftObjectPath(FreshResearcherAssets::DeathAnimPath));
	if (bIncludeVisuals)
	{
		Out.AddUnique(FSoftObjectPath(FreshResearcherAssets::OutfitMatPath));
		Out.AddUnique(FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/SK_Obs_AssistantFemale_Body.SK_Obs_AssistantFemale_Body")));
		Out.AddUnique(FSoftObjectPath(TEXT("/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/Animations/A_Obs_AsstFemale_Idle.A_Obs_AsstFemale_Idle")));
		Out.AddUnique(FSoftObjectPath(TEXT("/Game/Monsters/MineZombies/FreshlyCorruptedResearcher/Animations/A_LostResearcher_WanderTwitch.A_LostResearcher_WanderTwitch")));
		Out.AddUnique(FSoftObjectPath(FreshResearcherAssets::HeadDebrisMeshPath));
		Out.AddUnique(FSoftObjectPath(FreshResearcherAssets::HeadDebrisMatPath));
		Out.AddUnique(FSoftObjectPath(FreshResearcherAssets::BurstPulseSfxPath));
		Out.AddUnique(FSoftObjectPath(FreshResearcherAssets::ShatterSfxPath));
		Out.AddUnique(FSoftObjectPath(FreshResearcherAssets::IceImpactParticlePath));
	}
	// Shared combat props, crystal materials, audio & VFX from parent BlueCrystalResearcher
	ABlueCrystalResearcher::GatherAssetPaths(Out, bIncludeVisuals);
}

void AFreshlyCorruptedResearcher::BeginPlay()
{
	Super::BeginPlay();
	if (bHeadEruptionTriggered && !bHeadEruptionPresentedLocal && GetNetMode() != NM_DedicatedServer && !IsRunningDedicatedServer())
	{
		const FVector HeadPos = (GetMesh() && GetMesh()->GetBoneIndex(TEXT("head")) != INDEX_NONE)
			? GetMesh()->GetBoneLocation(TEXT("head")) + FVector(0.f, 0.f, 12.f)
			: (GetActorLocation() + FVector(0.f, 0.f, 68.f));
		PresentHeadCrystalExplosionLocal(HeadPos);
	}
}

void AFreshlyCorruptedResearcher::TriggerHeadEruptionTransform(APawn* TargetPawn)
{
	if (!HasAuthority())
	{
		return;
	}

	if (IsValid(TargetPawn))
	{
		const FVector ToP = (TargetPawn->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
		if (!ToP.IsNearlyZero())
		{
			SetActorRotation(FRotator(0.f, ToP.Rotation().Yaw, 0.f));
		}
		if (auto* AI = Cast<AMonsterAIController>(GetController()))
		{
			AI->SetSharedEncounterTarget(TargetPawn);
			AI->UpdateKnowledge();
		}
	}

	const FVector HeadPos = (GetMesh() && GetMesh()->GetBoneIndex(TEXT("head")) != INDEX_NONE)
		? GetMesh()->GetBoneLocation(TEXT("head")) + FVector(0.f, 0.f, 12.f)
		: (GetActorLocation() + FVector(0.f, 0.f, 68.f));

	bHeadEruptionTriggered = true;
	MulticastHeadCrystalExplosionFX(HeadPos);
	ForceNetUpdate();
}

void AFreshlyCorruptedResearcher::OnRep_HeadEruptionTriggered()
{
	if (bHeadEruptionTriggered && !bHeadEruptionPresentedLocal)
	{
		const FVector HeadPos = (GetMesh() && GetMesh()->GetBoneIndex(TEXT("head")) != INDEX_NONE)
			? GetMesh()->GetBoneLocation(TEXT("head")) + FVector(0.f, 0.f, 12.f)
			: (GetActorLocation() + FVector(0.f, 0.f, 68.f));
		PresentHeadCrystalExplosionLocal(HeadPos);
	}
}

void AFreshlyCorruptedResearcher::MulticastHeadCrystalExplosionFX_Implementation(FVector_NetQuantize HeadWorldPos)
{
	PresentHeadCrystalExplosionLocal(FVector(HeadWorldPos));
}

void AFreshlyCorruptedResearcher::PresentHeadCrystalExplosionLocal(const FVector& HeadWorldPos)
{
	if (bHeadEruptionPresentedLocal || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	bHeadEruptionPresentedLocal = true;

	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	// 1) Intense radial blue-crystal flash & flying crystal splinters centered directly on her erupting skull!
	if (ABlueCrystalImpactVFX* HeadBurst = World->SpawnActor<ABlueCrystalImpactVFX>(HeadWorldPos, FRotator::ZeroRotator, SP))
	{
		HeadBurst->LaunchCrystalImpact(HeadWorldPos, FVector::UpVector, 260.f, 22, false, 0.78f);
	}

	// 2) Complementary cryo shock-ring eruption around her upper torso / head
	if (ABlueCrystalPulseBurstVFX* PulseVFX = World->SpawnActor<ABlueCrystalPulseBurstVFX>(HeadWorldPos - FVector(0.f, 0.f, 45.f), FRotator::ZeroRotator, SP))
	{
		PulseVFX->LaunchPulseBurst(HeadWorldPos - FVector(0.f, 0.f, 45.f), 260.f, 0.85f);
	}

	// 3) 6 tumbling Chaos rigid-body crystal head-shatter debris chunks bursting outward in 360 degrees!
	UStaticMesh* DebrisMesh = LoadObject<UStaticMesh>(nullptr, FreshResearcherAssets::HeadDebrisMeshPath);
	UMaterialInterface* DebrisMat = LoadObject<UMaterialInterface>(nullptr, FreshResearcherAssets::HeadDebrisMatPath);
	if (DebrisMesh)
	{
		for (int32 i = 0; i < 6; ++i)
		{
			const float Ang = (2.f * PI * float(i) / 6.f) + FMath::FRandRange(-0.28f, 0.28f);
			const FVector Dir(FMath::Cos(Ang), FMath::Sin(Ang), 0.f);
			const FVector SpawnPos = HeadWorldPos + Dir * FMath::FRandRange(12.f, 24.f) + FVector(0.f, 0.f, FMath::FRandRange(-4.f, 12.f));
			const FRotator SpawnRot(FMath::FRandRange(-180.f, 180.f), FMath::FRandRange(-180.f, 180.f), FMath::FRandRange(-180.f, 180.f));
			const FVector Vel = Dir * FMath::FRandRange(220.f, 420.f) + FVector(0.f, 0.f, FMath::FRandRange(140.f, 290.f));
			const FVector AngVel(FMath::FRandRange(-480.f, 480.f), FMath::FRandRange(-480.f, 480.f), FMath::FRandRange(-480.f, 480.f));
			const float Scale = FMath::FRandRange(0.55f, 0.95f);
			if (ABlueCrystalDeathShard* Chunk = World->SpawnActor<ABlueCrystalDeathShard>(SpawnPos, SpawnRot, SP))
			{
				Chunk->LaunchRigidChunk(DebrisMesh, DebrisMat, SpawnPos, SpawnRot, FVector(Scale), Vel, AngVel, FMath::FRandRange(7.5f, 11.0f));
			}
		}
	}

	// 4) Extra crisp center crystal particle flash
	if (UParticleSystem* ImpactPS = LoadObject<UParticleSystem>(nullptr, FreshResearcherAssets::IceImpactParticlePath))
	{
		UGameplayStatics::SpawnEmitterAtLocation(World, ImpactPS, HeadWorldPos, FRotator::ZeroRotator, FVector(2.1f), true, EPSCPoolMethod::AutoRelease);
	}

	// 5) Layered visceral crystal-eruption audio (Researcher burst + crisp crystal shatter crackle)
	USoundAttenuation* Atten = FreshResearcherAssets::GetBurstAttenuation();
	if (USoundBase* BurstSfx = LoadObject<USoundBase>(nullptr, FreshResearcherAssets::BurstPulseSfxPath))
	{
		UGameplayStatics::PlaySoundAtLocation(World, BurstSfx, HeadWorldPos, 1.18f, FMath::FRandRange(1.02f, 1.10f), 0.f, Atten);
	}
	if (USoundBase* ShatterSfx = LoadObject<USoundBase>(nullptr, FreshResearcherAssets::ShatterSfxPath))
	{
		UGameplayStatics::PlaySoundAtLocation(World, ShatterSfx, HeadWorldPos, 1.08f, FMath::FRandRange(0.96f, 1.06f), 0.f, Atten);
	}

	// 6) Local tactile camera shake for nearby players witnessing the transformation
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		if (APlayerController* PC = It->Get(); PC && PC->IsLocalController() && PC->PlayerCameraManager)
		{
			if (const APawn* P = PC->GetPawn(); P && FVector::Dist(P->GetActorLocation(), HeadWorldPos) <= 1200.f)
			{
				PC->PlayerCameraManager->StartCameraShake(UIceWallLandingCameraShake::StaticClass(), 0.72f);
			}
		}
	}
}

// ============================================================================
// Editor Authoring: 25-Body Hybrid PhysicsAsset for SK_FreshlyCorruptedResearcher
//   - 21 Female-Proportioned Soft-Body Humanoid Bodies & 20 Anatomical Soft Joints (PM_CrystalResearcher_SoftBody)
//   - 4 Unconstrained Hard Rigid-Body Crystal Head Chunks (PM_CrystalResearcher_RigidCrystal)
// ============================================================================
bool AFreshlyCorruptedResearcher::PrepareFreshResearcherPhysics(USkeletalMesh* InMesh, bool bApply)
{
#if WITH_EDITOR
	if (!InMesh || !InMesh->GetPhysicsAsset()) return false;
	UPhysicsAsset* Asset = InMesh->GetPhysicsAsset();
	const FReferenceSkeleton& Ref = InMesh->GetRefSkeleton();
	if (!bApply) return true;
	if (Ref.FindBoneIndex(TEXT("pelvis")) == INDEX_NONE || Ref.FindBoneIndex(TEXT("head")) == INDEX_NONE) return false;

	UPhysicalMaterial* SoftPM = LoadObject<UPhysicalMaterial>(
		nullptr, TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Physics/PM_CrystalResearcher_SoftBody.PM_CrystalResearcher_SoftBody"));
	UPhysicalMaterial* RigidPM = LoadObject<UPhysicalMaterial>(
		nullptr, TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Physics/PM_CrystalResearcher_RigidCrystal.PM_CrystalResearcher_RigidCrystal"));

	TArray<FTransform> Frames = Ref.GetRefBonePose();
	for (int32 I = 0; I < Frames.Num(); ++I)
	{
		if (Ref.GetParentIndex(I) >= 0)
		{
			Frames[I] = Frames[I] * Frames[Ref.GetParentIndex(I)];
		}
	}

	Asset->Modify();
	Asset->SkeletalBodySetups.Reset();
	Asset->ConstraintSetup.Reset();
	Asset->CollisionDisableTable.Reset();

	auto FinalizeBody = [&](USkeletalBodySetup* Body, float MassKg, bool bRigidCrystal, bool bNoCollLiving, bool bForBounds)
	{
		const bool bIsRoot = (Body->BoneName == TEXT("root"));
		Body->CollisionTraceFlag = CTF_UseSimpleAsComplex;
		Body->PhysicsType = bIsRoot ? PhysType_Kinematic : PhysType_Default;
		Body->bConsiderForBounds = bForBounds;
		Body->PhysMaterial = bRigidCrystal ? RigidPM : SoftPM;
		Body->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
		Body->DefaultInstance.SetResponseToChannel(ECC_Visibility, bNoCollLiving ? ECR_Ignore : ECR_Block);
		Body->DefaultInstance.SetResponseToChannel(ECC_Pawn, ECR_Ignore);
		Body->DefaultInstance.SetResponseToChannel(ECC_WorldStatic, ECR_Block);
		Body->DefaultInstance.SetResponseToChannel(ECC_WorldDynamic, ECR_Block);
		Body->DefaultInstance.SetCollisionEnabled(bIsRoot ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics);
		Body->DefaultInstance.SetMassOverride(MassKg, true);
		Body->DefaultInstance.bUseCCD = !bIsRoot;
		Body->DefaultInstance.LinearDamping = bRigidCrystal ? 0.16f : 0.03f;
		Body->DefaultInstance.AngularDamping = bRigidCrystal ? 0.42f : 0.06f;
		Body->DefaultInstance.PositionSolverIterationCount = bRigidCrystal ? 12 : 18;
		Body->DefaultInstance.VelocitySolverIterationCount = bRigidCrystal ? 6 : 10;
		Body->InvalidatePhysicsData();
		Body->CreatePhysicsMeshes();
		Asset->SkeletalBodySetups.Add(Body);
	};

	auto AddSphereBody = [&](const TCHAR* BoneName, float RadiusCm, const FVector& CompOffset, float MassKg, bool bNoColl, bool bForBounds)
	{
		const int32 Idx = Ref.FindBoneIndex(BoneName);
		if (Idx == INDEX_NONE) return;
		const FTransform& BoneT = Frames[Idx];
		auto* Body = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
		Body->BoneName = BoneName;
		FKSphereElem Sph;
		Sph.Center = BoneT.InverseTransformPosition(BoneT.GetLocation() + CompOffset);
		Sph.Radius = RadiusCm / FMath::Max(0.01f, float(BoneT.GetScale3D().GetAbsMax()));
		Body->AggGeom.SphereElems.Add(Sph);
		FinalizeBody(Body, MassKg, false, bNoColl, bForBounds);
	};

	auto AddBoxBody = [&](const TCHAR* BoneName, const FVector& ExtentsCm, const FVector& CompOffset, float MassKg)
	{
		const int32 Idx = Ref.FindBoneIndex(BoneName);
		if (Idx == INDEX_NONE) return;
		const FTransform& BoneT = Frames[Idx];
		auto* Body = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
		Body->BoneName = BoneName;
		const float ScaleInv = 1.f / FMath::Max(0.01f, float(BoneT.GetScale3D().GetAbsMax()));
		const FTransform LocalT = FTransform(FQuat::Identity, BoneT.GetLocation() + CompOffset).GetRelativeTransform(BoneT);
		FKBoxElem Box;
		Box.Center = LocalT.GetLocation();
		Box.Rotation = LocalT.GetRotation().Rotator();
		Box.X = ExtentsCm.X * ScaleInv;
		Box.Y = ExtentsCm.Y * ScaleInv;
		Box.Z = ExtentsCm.Z * ScaleInv;
		Body->AggGeom.BoxElems.Add(Box);
		FinalizeBody(Body, MassKg, false, false, true);
	};

	auto AddCapsuleBody = [&](const TCHAR* StartBone, const TCHAR* EndBone, float RadiusCm, float MassKg)
	{
		const int32 SIdx = Ref.FindBoneIndex(StartBone);
		const int32 EIdx = Ref.FindBoneIndex(EndBone);
		if (SIdx == INDEX_NONE || EIdx == INDEX_NONE) return;
		const FTransform& BoneT = Frames[SIdx];
		const FVector A = BoneT.GetLocation();
		const FVector B = Frames[EIdx].GetLocation();
		const FVector Delta = B - A;
		const float Len = Delta.Size();

		auto* Body = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
		Body->BoneName = StartBone;
		const float ScaleInv = 1.f / FMath::Max(0.01f, float(BoneT.GetScale3D().GetAbsMax()));
		if (Len < 2.0f)
		{
			FKSphereElem Sph;
			Sph.Center = FVector::ZeroVector;
			Sph.Radius = RadiusCm * ScaleInv;
			Body->AggGeom.SphereElems.Add(Sph);
		}
		else
		{
			const FVector MidWorld = 0.5f * (A + B);
			const FQuat WorldRot = FRotationMatrix::MakeFromZ(Delta / Len).ToQuat();
			const FTransform LocalT = FTransform(WorldRot, MidWorld).GetRelativeTransform(BoneT);
			FKSphylElem Cap;
			Cap.Center = LocalT.GetLocation();
			Cap.Rotation = LocalT.GetRotation().Rotator();
			Cap.Radius = RadiusCm * ScaleInv;
			Cap.Length = FMath::Max(1.5f, Len - RadiusCm * 0.55f) * ScaleInv;
			Body->AggGeom.SphylElems.Add(Cap);
		}
		FinalizeBody(Body, MassKg, false, false, true);
	};

	// PART A: 21 Female-Proportioned Soft-Body Humanoid Hit & Ragdoll Bodies
	AddSphereBody(TEXT("root"), 2.f, FVector::ZeroVector, 1.f, true, false);
	AddSphereBody(TEXT("pelvis"), 10.5f, FVector(0.f, 0.f, 2.f), 14.f, false, true);
	AddCapsuleBody(TEXT("spine_01"), TEXT("spine_02"), 8.6f, 5.5f);
	AddCapsuleBody(TEXT("spine_02"), TEXT("spine_03"), 8.8f, 6.0f);
	AddCapsuleBody(TEXT("spine_03"), TEXT("spine_04"), 9.2f, 6.5f);
	AddCapsuleBody(TEXT("spine_04"), TEXT("spine_05"), 9.6f, 7.0f);
	AddCapsuleBody(TEXT("spine_05"), TEXT("neck_01"),  8.8f, 6.0f);
	AddCapsuleBody(TEXT("neck_01"),  TEXT("head"),      4.8f, 2.0f);
	AddSphereBody(TEXT("head"), 7.2f, FVector(0.f, 0.f, 5.f), 3.6f, false, true);

	AddCapsuleBody(TEXT("upperarm_l"), TEXT("lowerarm_l"), 5.0f, 3.2f);
	AddCapsuleBody(TEXT("lowerarm_l"), TEXT("hand_l"),     4.2f, 2.2f);
	AddSphereBody(TEXT("hand_l"), 4.0f, FVector::ZeroVector, 1.1f, false, true);

	AddCapsuleBody(TEXT("upperarm_r"), TEXT("lowerarm_r"), 5.0f, 3.2f);
	AddCapsuleBody(TEXT("lowerarm_r"), TEXT("hand_r"),     4.2f, 2.2f);
	AddSphereBody(TEXT("hand_r"), 4.0f, FVector::ZeroVector, 1.1f, false, true);

	AddCapsuleBody(TEXT("thigh_l"), TEXT("calf_l"), 7.8f, 8.0f);
	AddCapsuleBody(TEXT("calf_l"),  TEXT("foot_l"), 5.8f, 4.8f);
	AddBoxBody(TEXT("foot_l"), FVector(8.8f, 19.f, 6.8f), FVector(0.f, 3.5f, -2.8f), 1.9f);

	AddCapsuleBody(TEXT("thigh_r"), TEXT("calf_r"), 7.8f, 8.0f);
	AddCapsuleBody(TEXT("calf_r"),  TEXT("foot_r"), 5.8f, 4.8f);
	AddBoxBody(TEXT("foot_r"), FVector(8.8f, 19.f, 6.8f), FVector(0.f, 3.5f, -2.8f), 1.9f);

	// PART B: 4 Unconstrained Vertex-Fitted Hard Rigid-Body Crystal Head Chunks (0 Constraints!)
	static const FName HeadCrystalBones[4] = {
		TEXT("CrystalHead_Core"), TEXT("CrystalHead_SpireL"), TEXT("CrystalHead_SpireR"), TEXT("CrystalHead_CrownB")
	};
	auto IsHeadCrystal = [](FName N)
	{
		for (FName C : HeadCrystalBones) if (C == N) return true;
		return false;
	};

	TMap<FName, TArray<FVector>> CrystalLocalVerts;
	if (const FSkeletalMeshModel* ImportedModel = InMesh->GetImportedModel();
		ImportedModel && !ImportedModel->LODModels.IsEmpty())
	{
		const FSkeletalMeshLODModel& LOD0 = ImportedModel->LODModels[0];
		for (const FSkelMeshSection& Section : LOD0.Sections)
		{
			if (Section.bDisabled) continue;
			for (const FSoftSkinVertex& V : Section.SoftVertices)
			{
				int32 BestBone = INDEX_NONE;
				uint16 BestW = 0;
				for (int32 W = 0; W < MAX_TOTAL_INFLUENCES; ++W)
				{
					if (V.InfluenceWeights[W] > BestW && Section.BoneMap.IsValidIndex(V.InfluenceBones[W]))
					{
						BestW = V.InfluenceWeights[W];
						BestBone = Section.BoneMap[V.InfluenceBones[W]];
					}
				}
				if (BestBone == INDEX_NONE) continue;
				const FName BName = Ref.GetBoneName(BestBone);
				if (!IsHeadCrystal(BName)) continue;
				CrystalLocalVerts.FindOrAdd(BName).Add(Frames[BestBone].InverseTransformPosition(FVector(V.Position)));
			}
		}
	}

	TArray<FVector> HullDirs;
	for (int32 A = 0; A < 3; ++A)
	{
		for (float S : { -1.f, 1.f }) { FVector D = FVector::ZeroVector; D[A] = S; HullDirs.Add(D); }
	}
	for (float A : { -1.f, 1.f })
	{
		for (float B : { -1.f, 1.f })
		{
			HullDirs.Add(FVector(A, B, 0.f).GetSafeNormal());
			HullDirs.Add(FVector(A, 0.f, B).GetSafeNormal());
			HullDirs.Add(FVector(0.f, A, B).GetSafeNormal());
			for (float C : { -1.f, 1.f }) HullDirs.Add(FVector(A, B, C).GetSafeNormal());
		}
	}

	for (FName CName : HeadCrystalBones)
	{
		const int32 BIdx = Ref.FindBoneIndex(CName);
		if (BIdx == INDEX_NONE) continue;
		const TArray<FVector>* Verts = CrystalLocalVerts.Find(CName);
		auto* Body = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
		Body->BoneName = CName;
		if (Verts && Verts->Num() >= 8)
		{
			FKConvexElem Hull;
			for (const FVector& D : HullDirs)
			{
				float BestDot = -FLT_MAX;
				FVector BestV = FVector::ZeroVector;
				for (const FVector& P : *Verts)
				{
					const float Dot = float(FVector::DotProduct(P, D));
					if (Dot > BestDot) { BestDot = Dot; BestV = P; }
				}
				bool bDup = false;
				for (const FVector& Ex : Hull.VertexData)
				{
					if (FVector::DistSquared(Ex, BestV) < 0.25f) { bDup = true; break; }
				}
				if (!bDup) Hull.VertexData.Add(BestV);
			}
			Hull.UpdateElemBox();
			Body->AggGeom.ConvexElems.Add(Hull);
		}
		else
		{
			FKSphereElem Sph;
			Sph.Radius = 6.5f;
			Body->AggGeom.SphereElems.Add(Sph);
		}
		FinalizeBody(Body, (CName == TEXT("CrystalHead_Core")) ? 3.2f : 2.0f, true, false, true);
	}

	// Build BodySetupIndexMap BEFORE creating constraints & collision disable table so FindBodyIndex finds ALL 25 bodies!
	Asset->UpdateBodySetupIndexMap();

	// PART C: 19 Anatomical Soft-Body Humanoid Joints (0 Constraints on the 4 CrystalHead chunks!)
	auto AddJoint = [&](const TCHAR* Child, const TCHAR* Parent, float Swing1Deg, float Swing2Deg, float TwistDeg)
	{
		const int32 CIdx = Asset->FindBodyIndex(Child);
		const int32 PIdx = Asset->FindBodyIndex(Parent);
		if (CIdx == INDEX_NONE || PIdx == INDEX_NONE) return;
		const int32 ChildRef = Ref.FindBoneIndex(Child);
		const int32 ParRef = Ref.FindBoneIndex(Parent);
		if (ChildRef == INDEX_NONE || ParRef == INDEX_NONE) return;

		auto* Con = NewObject<UPhysicsConstraintTemplate>(Asset, NAME_None, RF_Transactional);
		FConstraintInstance& Inst = Con->DefaultInstance;
		Inst.JointName = Child;
		Inst.ConstraintBone1 = Child;
		Inst.ConstraintBone2 = Parent;
		Inst.SetLinearXLimit(ELinearConstraintMotion::LCM_Locked, 0.f);
		Inst.SetLinearYLimit(ELinearConstraintMotion::LCM_Locked, 0.f);
		Inst.SetLinearZLimit(ELinearConstraintMotion::LCM_Locked, 0.f);
		Inst.SetAngularSwing1Limit(EAngularConstraintMotion::ACM_Limited, Swing1Deg);
		Inst.SetAngularSwing2Limit(EAngularConstraintMotion::ACM_Limited, Swing2Deg);
		Inst.SetAngularTwistLimit(EAngularConstraintMotion::ACM_Limited, TwistDeg);
		Inst.ProfileInstance.bDisableCollision = true;
		Inst.SetDisableCollision(true);
		Inst.SetRefFrame(EConstraintFrame::Frame1, FTransform::Identity);
		Inst.SetRefFrame(EConstraintFrame::Frame2, Frames[ChildRef].GetRelativeTransform(Frames[ParRef]));
		Asset->ConstraintSetup.Add(Con);
		Asset->DisableCollision(CIdx, PIdx);
	};

	AddJoint(TEXT("spine_01"),   TEXT("pelvis"),     24.f, 22.f, 18.f);
	AddJoint(TEXT("spine_02"),   TEXT("spine_01"),   20.f, 18.f, 15.f);
	AddJoint(TEXT("spine_03"),   TEXT("spine_02"),   20.f, 18.f, 15.f);
	AddJoint(TEXT("spine_04"),   TEXT("spine_03"),   20.f, 18.f, 15.f);
	AddJoint(TEXT("spine_05"),   TEXT("spine_04"),   18.f, 16.f, 15.f);
	AddJoint(TEXT("neck_01"),    TEXT("spine_05"),   30.f, 26.f, 24.f);
	AddJoint(TEXT("head"),       TEXT("neck_01"),    28.f, 24.f, 24.f);
	AddJoint(TEXT("upperarm_l"), TEXT("spine_05"),   65.f, 55.f, 45.f);
	AddJoint(TEXT("lowerarm_l"), TEXT("upperarm_l"), 65.f, 14.f, 25.f);
	AddJoint(TEXT("hand_l"),     TEXT("lowerarm_l"), 35.f, 25.f, 25.f);
	AddJoint(TEXT("upperarm_r"), TEXT("spine_05"),   65.f, 55.f, 45.f);
	AddJoint(TEXT("lowerarm_r"), TEXT("upperarm_r"), 65.f, 14.f, 25.f);
	AddJoint(TEXT("hand_r"),     TEXT("lowerarm_r"), 35.f, 25.f, 25.f);
	AddJoint(TEXT("thigh_l"),    TEXT("pelvis"),     58.f, 38.f, 24.f);
	AddJoint(TEXT("calf_l"),     TEXT("thigh_l"),    68.f, 10.f, 10.f);
	AddJoint(TEXT("foot_l"),     TEXT("calf_l"),     32.f, 18.f, 16.f);
	AddJoint(TEXT("thigh_r"),    TEXT("pelvis"),     58.f, 38.f, 24.f);
	AddJoint(TEXT("calf_r"),     TEXT("thigh_r"),    68.f, 10.f, 10.f);
	AddJoint(TEXT("foot_r"),     TEXT("calf_r"),     32.f, 18.f, 16.f);

	// Disable mutual collision between torso/pelvis/thighs and head-crystal siblings at spawn so zero internal jitter!
	const int32 RootIdx = Asset->FindBodyIndex(TEXT("root"));
	for (int32 I = 0; I < Asset->SkeletalBodySetups.Num(); ++I)
	{
		if (RootIdx != INDEX_NONE && I != RootIdx) Asset->DisableCollision(RootIdx, I);
	}
	for (int32 I = 0; I < 4; ++I)
	{
		const int32 Ci = Asset->FindBodyIndex(HeadCrystalBones[I]);
		const int32 HeadIdx = Asset->FindBodyIndex(TEXT("head"));
		const int32 NeckIdx = Asset->FindBodyIndex(TEXT("neck_01"));
		if (Ci != INDEX_NONE && HeadIdx != INDEX_NONE) Asset->DisableCollision(Ci, HeadIdx);
		if (Ci != INDEX_NONE && NeckIdx != INDEX_NONE) Asset->DisableCollision(Ci, NeckIdx);
		for (int32 J = I + 1; J < 4; ++J)
		{
			const int32 Cj = Asset->FindBodyIndex(HeadCrystalBones[J]);
			if (Ci != INDEX_NONE && Cj != INDEX_NONE) Asset->DisableCollision(Ci, Cj);
		}
	}

	Asset->UpdateBodySetupIndexMap();
	Asset->UpdateBoundsBodiesArray();
	Asset->MarkPackageDirty();
	UE_LOG(LogTemp, Display, TEXT("FRESH_RESEARCHER_PHYSICS_BAKED asset=%s bodies=%d constraints=%d"),
		*Asset->GetPathName(), Asset->SkeletalBodySetups.Num(), Asset->ConstraintSetup.Num());
	return true;
#else
	(void)InMesh; (void)bApply;
	return false;
#endif
}
