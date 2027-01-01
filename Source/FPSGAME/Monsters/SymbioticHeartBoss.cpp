#include "SymbioticHeartBoss.h"
#include "../Audio/ColdSteelSpatialAudio.h"
#include "MonsterCorpseMeshComponent.h"
#include "MonsterMeleeFootwork.h"

#include "FPSCombatHealthComponent.h"
#include "MonsterAIController.h"
#include "MonsterCombatComponent.h"
#include "MonsterCombatTuning.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "SymbioticHeartAnimInstance.h"
#include "SymbioticHeartGrabComponent.h"
#include "../FPSGAMECharacter.h"
#include "../Movement/EntityBodyContact.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/IceWallCombat.h"
#include "../Skills/IceWallLandingCameraShake.h"
#include "../Survival/FPSSurvivalComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DamageEvents.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "PhysicsEngine/SkeletalBodySetup.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"

namespace SymbioticBossAssets
{
constexpr const TCHAR* SkeletalMeshPath =
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Meshes/SK_SymbioticHeart.SK_SymbioticHeart");
constexpr const TCHAR* UpperMatPath =
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Materials/M_SymbioticHeart_Upper.M_SymbioticHeart_Upper");
constexpr const TCHAR* LegsMatPath =
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Materials/M_SymbioticHeart_BoneLegs.M_SymbioticHeart_BoneLegs");
constexpr const TCHAR* KickHitSfxPath =
	TEXT("/Game/Skills/IceSpike/S_IceImpact.S_IceImpact");
constexpr const TCHAR* HeartResonanceSfxPath =
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Audio/S_SymbioticHeart_HeartResonance.S_SymbioticHeart_HeartResonance");
constexpr const TCHAR* GrabAttackSfxPath =
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Audio/S_SymbioticHeart_GrabAttack.S_SymbioticHeart_GrabAttack");
constexpr const TCHAR* AIControllerClassPath =
	TEXT("/Game/Monsters/AI/BP_MonsterAIController.BP_MonsterAIController_C");

static USoundAttenuation* GetBossSkillAttenuation(float FalloffCm = 2800.f)
{
	static TStrongObjectPtr<USoundAttenuation> Atten;
	if (!Atten.IsValid())
	{
		USoundAttenuation* NewA = NewObject<USoundAttenuation>(GetTransientPackage());
		NewA->Attenuation.bAttenuate = true;
		NewA->Attenuation.bSpatialize = true;
		NewA->Attenuation.AttenuationShape = EAttenuationShape::Sphere;
		NewA->Attenuation.AttenuationShapeExtents = FVector(380.f, 0.f, 0.f);
		NewA->Attenuation.FalloffDistance = FalloffCm;
		Atten.Reset(NewA);
	}
	return Atten.Get();
}

constexpr const TCHAR* AllAnimPaths[] = {
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Animations/A_SymbioticHeart_Idle.A_SymbioticHeart_Idle"),
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Animations/A_SymbioticHeart_Walk.A_SymbioticHeart_Walk"),
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Animations/A_SymbioticHeart_HitReact.A_SymbioticHeart_HitReact"),
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Animations/A_SymbioticHeart_StunLoop.A_SymbioticHeart_StunLoop"),
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Animations/A_SymbioticHeart_Knockdown.A_SymbioticHeart_Knockdown"),
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Animations/A_SymbioticHeart_GetUp.A_SymbioticHeart_GetUp"),
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Animations/A_SymbioticHeart_GrabCharge.A_SymbioticHeart_GrabCharge"),
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Animations/A_SymbioticHeart_GrabWhiff.A_SymbioticHeart_GrabWhiff"),
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Animations/A_SymbioticHeart_GrabHoldThrow.A_SymbioticHeart_GrabHoldThrow"),
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Animations/A_SymbioticHeart_RitualSway.A_SymbioticHeart_RitualSway"),
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Animations/A_SymbioticHeart_KickAttack.A_SymbioticHeart_KickAttack"),
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Animations/A_SymbioticHeart_Death.A_SymbioticHeart_Death"),
};

constexpr float AwakeningDurationSec  = 0.85f;
constexpr float KickDurationSec       = 1.20f;
constexpr float KickImpactTimeSec     = 0.57f; // Exact peak whip-snap impact frame in A_SymbioticHeart_KickAttack!
constexpr float MeteorFirstWaveDelay  = 0.25f; // 3 waves at 0.25, 0.75, 1.25 s (exact 0.50 s spacing!) while Boss finishes cast at 0.75 s!
constexpr float ResonanceTelegraphSec = 0.50f; // 6 pulses at 0.50, 1.00, 1.50, 2.00, 2.50, 3.00 s (3.00 s span!)
constexpr int32 ResonancePulseTotal   = 6;
constexpr float ResonanceTotalSec     = 3.45f;
constexpr float ResonanceTriggerRange = 640.f; // Strictly inside exact 680 cm Resonance floor magic circle!
constexpr const TCHAR* ResonanceSigilMatPath =
	TEXT("/Game/Monsters/MineZombies/SymbioticHeart/Materials/M_SymbioticHeart_ResonanceSigil.M_SymbioticHeart_ResonanceSigil");
constexpr const TCHAR* BasicPlaneMeshPath = TEXT("/Engine/BasicShapes/Plane.Plane");

// Authoritative UE component-space (+Y = Front toward player, -Y = Dorsal back!) weakspot & dorsal torso geometry
// shared across PrepareSymbioticPhysics, HeartWeakpointSphere attachment, IsWeakpointHit, and MP pose rewind.
const FName HeartCoreBoneName(TEXT("heart_core"));
const FVector HeartCoreCompOffset(0.f, 5.5f, 4.5f);      // Centers on visual heart organ (0, +19.5, 154.5 cm)
constexpr float HeartCorePhysicsRadius    = 22.0f;
constexpr float HeartWeakpointSphereRadius = 23.5f;
const FVector Spine01CompOffset(0.f, -20.f, 8.f);        // Dorsal stone torso (-Y = back, never blocks front heart!)
constexpr float Spine01PhysicsRadius      = 38.0f;
const FVector Spine02CompOffset(0.f, -18.f, 16.f);       // Dorsal upper spine (-Y = back!)
constexpr float Spine02PhysicsRadius      = 34.0f;

static FTransform ComputeRefBoneComponentTransform(const FReferenceSkeleton& Ref, int32 BoneIdx)
{
	FTransform Out = FTransform::Identity;
	int32 Cur = BoneIdx;
	while (Cur != INDEX_NONE && Ref.IsValidIndex(Cur))
	{
		Out = Out * Ref.GetRefBonePose()[Cur];
		Cur = Ref.GetParentIndex(Cur);
	}
	return Out;
}

static bool RaySphereEntryDist(const FVector& Origin, const FVector& Dir, const FVector& Center, float Radius, float& OutDist)
{
	const FVector OC = Origin - Center;
	const float B = FVector::DotProduct(OC, Dir);
	const float CVal = OC.SizeSquared() - Radius * Radius;
	const float Disc = B * B - CVal;
	if (Disc < 0.f)
	{
		return false;
	}
	const float Sq = FMath::Sqrt(Disc);
	const float T1 = -B - Sq;
	if (T1 > 0.f)
	{
		OutDist = T1;
		return true;
	}
	const float T2 = -B + Sq;
	if (T2 > 0.f)
	{
		OutDist = T2;
		return true;
	}
	return false;
}
} // namespace SymbioticBossAssets

ASymbioticHeartBoss::ASymbioticHeartBoss(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer.SetDefaultSubobjectClass<UMonsterCorpseMeshComponent>(ACharacter::MeshComponentName))
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(true);
	bAlwaysRelevant = true;
	AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;

	// Use project's unified MonsterAIController
	if (UClass* AICls = StaticLoadClass(AAIController::StaticClass(), nullptr, SymbioticBossAssets::AIControllerClassPath))
	{
		AIControllerClass = AICls;
	}
	else
	{
		AIControllerClass = AMonsterAIController::StaticClass();
	}

	bUseControllerRotationPitch = false;
	bUseControllerRotationYaw = false;
	bUseControllerRotationRoll = false;

	// Tall towering predator altar capsule (264 cm height, 72 cm radius).
	// Capsule MUST ignore ECC_Visibility so firearm ballistics/hitscans pass into the SkeletalMesh PhysicsAsset!
	UCapsuleComponent* Cap = GetCapsuleComponent();
	Cap->InitCapsuleSize(72.f, 132.f);
	Cap->SetCollisionProfileName(TEXT("Pawn"));
	Cap->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	Cap->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);

	// Mount SK_SymbioticHeart (-Y front -> Yaw=-90 deg aligns to UE +X forward; Z=-132 places soles on exact Z=0!)
	// CRITICAL: Living mesh MUST block ECC_Visibility & ECC_WorldDynamic (exact pattern of BlueCrystalKnight & CrystalConstruct)
	// so all firearm bullets, shotgun pellets, bow arrows & spells register crisp anatomical hits!
	USkeletalMeshComponent* SkelMesh = GetMesh();
	SkelMesh->SetRelativeLocation(FVector(0.f, 0.f, -132.f));
	SkelMesh->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
	SkelMesh->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	SkelMesh->SetCollisionObjectType(ECC_Pawn);
	SkelMesh->SetCollisionResponseToAllChannels(ECR_Ignore);
	SkelMesh->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	SkelMesh->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
	SkelMesh->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	SkelMesh->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
	SkelMesh->SetGenerateOverlapEvents(false);
	SkelMesh->bReceivesDecals = false;
	SkelMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	SkelMesh->SetAnimInstanceClass(USymbioticHeartAnimInstance::StaticClass());

	// Exposed beating Heart Core weakspot hit volume (blocks ECC_Visibility & ECC_WorldDynamic -> guaranteed precision crit!)
	HeartWeakpointSphere = CreateDefaultSubobject<USphereComponent>(TEXT("HeartWeakpointSphere"));
	HeartWeakpointSphere->SetupAttachment(SkelMesh);
	HeartWeakpointSphere->InitSphereRadius(SymbioticBossAssets::HeartWeakpointSphereRadius);
	HeartWeakpointSphere->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	HeartWeakpointSphere->SetCollisionObjectType(ECC_Pawn);
	HeartWeakpointSphere->SetCollisionResponseToAllChannels(ECR_Ignore);
	HeartWeakpointSphere->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	HeartWeakpointSphere->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
	HeartWeakpointSphere->SetGenerateOverlapEvents(false);
	HeartWeakpointSphere->SetCanEverAffectNavigation(false);

	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		// Active menacing pursuit pace matching A_SymbioticHeart_Walk strides cleanly!
		Move->MaxWalkSpeed = 205.f;
		Move->bOrientRotationToMovement = true;
		Move->RotationRate = FRotator(0.f, 320.f, 0.f);
	}

	Combat = CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("Combat"));
	GrabComp = CreateDefaultSubobject<USymbioticHeartGrabComponent>(TEXT("GrabComp"));

	// Shadowless crimson-sapphire ambient core accent light (disabled on Dedicated Server in BeginPlay)
	HeartGlowLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("HeartGlowLight"));
	HeartGlowLight->SetupAttachment(GetRootComponent());
	HeartGlowLight->SetRelativeLocation(FVector(36.f, 0.f, 18.f));
	HeartGlowLight->SetCastShadows(false);
	HeartGlowLight->SetIntensityUnits(ELightUnits::Candelas);
	HeartGlowLight->SetIntensity(5.8f);
	HeartGlowLight->SetAttenuationRadius(480.f);
	HeartGlowLight->SetLightColor(FLinearColor(0.88f, 0.16f, 0.30f));

	// Strictly horizontal Heart Resonance magic circle matching exact 2D ResonanceRadiusCm (680 cm) beneath Boss (client-only)
	ResonanceSigilMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ResonanceSigilMesh"));
	ResonanceSigilMesh->SetupAttachment(GetRootComponent());
	ResonanceSigilMesh->SetUsingAbsoluteRotation(true);
	ResonanceSigilMesh->SetRelativeLocation(FVector(0.f, 0.f, -126.f));
	ResonanceSigilMesh->SetWorldRotation(FRotator::ZeroRotator);
	ResonanceSigilMesh->SetMobility(EComponentMobility::Movable);
	ResonanceSigilMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	ResonanceSigilMesh->SetGenerateOverlapEvents(false);
	ResonanceSigilMesh->SetCanEverAffectNavigation(false);
	ResonanceSigilMesh->SetCastShadow(false);
	ResonanceSigilMesh->bReceivesDecals = false;
	ResonanceSigilMesh->bAffectDistanceFieldLighting = false;
	ResonanceSigilMesh->SetVisibleInRayTracing(false);
	ResonanceSigilMesh->SetCullDistance(6500.f);
	ResonanceSigilMesh->SetTranslucentSortPriority(2);
	ResonanceSigilMesh->SetVisibility(false, true);

	Tags.AddUnique(TEXT("Boss"));
	Tags.AddUnique(TEXT("SymbioticHeartBoss"));
	Health = MaxHealth;
}

void ASymbioticHeartBoss::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	Out.AddUnique(FSoftObjectPath(SymbioticBossAssets::AIControllerClassPath));
	Out.AddUnique(FSoftObjectPath(SymbioticBossAssets::SkeletalMeshPath));
	for (const TCHAR* P : SymbioticBossAssets::AllAnimPaths)
	{
		Out.AddUnique(FSoftObjectPath(P));
	}
	if (bIncludeVisuals)
	{
		Out.AddUnique(FSoftObjectPath(SymbioticBossAssets::UpperMatPath));
		Out.AddUnique(FSoftObjectPath(SymbioticBossAssets::LegsMatPath));
		Out.AddUnique(FSoftObjectPath(SymbioticBossAssets::KickHitSfxPath));
		Out.AddUnique(FSoftObjectPath(SymbioticBossAssets::HeartResonanceSfxPath));
		Out.AddUnique(FSoftObjectPath(SymbioticBossAssets::GrabAttackSfxPath));
		ASymbioticCrystalMeteor::GatherAssetPaths(Out, true);
		ASymbioticHeartResonanceWaveVFX::GatherAssetPaths(Out, true);
		ASymbioticStoneShedBurstVFX::GatherAssetPaths(Out, true);
	}
}

void ASymbioticHeartBoss::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ASymbioticHeartBoss, Health);
	DOREPLIFETIME(ASymbioticHeartBoss, State);
	DOREPLIFETIME(ASymbioticHeartBoss, ActionSerial);
	DOREPLIFETIME(ASymbioticHeartBoss, bDeathShattered);
}

void ASymbioticHeartBoss::EnsureAssetsLoaded()
{
	if (USkeletalMeshComponent* SkelMesh = GetMesh())
	{
		if (!SkelMesh->GetSkeletalMeshAsset())
		{
			if (USkeletalMesh* Loaded = LoadObject<USkeletalMesh>(nullptr, SymbioticBossAssets::SkeletalMeshPath))
			{
				SkelMesh->SetSkeletalMeshAsset(Loaded);
			}
		}
		if (SkelMesh->GetAnimClass() != USymbioticHeartAnimInstance::StaticClass())
		{
			SkelMesh->SetAnimInstanceClass(USymbioticHeartAnimInstance::StaticClass());
		}
		// Ensure living mesh ALWAYS blocks firearm ECC_Visibility traces cleanly
		if (!IsDead())
		{
			SkelMesh->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
			SkelMesh->SetCollisionObjectType(ECC_Pawn);
			SkelMesh->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
			SkelMesh->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
		}
		if (const USkeletalMesh* MeshAsset = SkelMesh->GetSkeletalMeshAsset())
		{
			const FReferenceSkeleton& Ref = MeshAsset->GetRefSkeleton();
			const int32 HeartIdx = Ref.FindBoneIndex(SymbioticBossAssets::HeartCoreBoneName);
			if (HeartIdx != INDEX_NONE)
			{
				const FTransform HeartRefCS = SymbioticBossAssets::ComputeRefBoneComponentTransform(Ref, HeartIdx);
				HeartCoreLocalOffset = HeartRefCS.InverseTransformPosition(HeartRefCS.GetLocation() + SymbioticBossAssets::HeartCoreCompOffset);
				// In UE SK_SymbioticHeart component space, +Y is front (Yaw=-90 aligns +Y to Actor +X forward).
				HeartCoreLocalForward = HeartRefCS.InverseTransformVectorNoScale(FVector(0.f, 1.f, 0.f)).GetSafeNormal();
				if (HeartCoreLocalForward.IsNearlyZero())
				{
					HeartCoreLocalForward = FVector::ForwardVector;
				}
			}
			const int32 Spine1Idx = Ref.FindBoneIndex(TEXT("spine_01"));
			if (Spine1Idx != INDEX_NONE)
			{
				const FTransform Spine1RefCS = SymbioticBossAssets::ComputeRefBoneComponentTransform(Ref, Spine1Idx);
				Spine01LocalOffset = Spine1RefCS.InverseTransformPosition(Spine1RefCS.GetLocation() + SymbioticBossAssets::Spine01CompOffset);
			}
			const int32 Spine2Idx = Ref.FindBoneIndex(TEXT("spine_02"));
			if (Spine2Idx != INDEX_NONE)
			{
				const FTransform Spine2RefCS = SymbioticBossAssets::ComputeRefBoneComponentTransform(Ref, Spine2Idx);
				Spine02LocalOffset = Spine2RefCS.InverseTransformPosition(Spine2RefCS.GetLocation() + SymbioticBossAssets::Spine02CompOffset);
			}
		}
		if (HeartWeakpointSphere && SkelMesh->DoesSocketExist(SymbioticBossAssets::HeartCoreBoneName))
		{
			HeartWeakpointSphere->SetSphereRadius(SymbioticBossAssets::HeartWeakpointSphereRadius, false);
			HeartWeakpointSphere->AttachToComponent(SkelMesh, FAttachmentTransformRules::SnapToTargetNotIncludingScale, SymbioticBossAssets::HeartCoreBoneName);
			HeartWeakpointSphere->SetRelativeLocation(HeartCoreLocalOffset);
			HeartWeakpointSphere->SetRelativeRotation(FRotator::ZeroRotator);
		}
	}
}

FVector ASymbioticHeartBoss::GetHeartWeakpointWorldCenter() const
{
	if (HeartWeakpointSphere)
	{
		return HeartWeakpointSphere->GetComponentLocation();
	}
	if (const USkeletalMeshComponent* SkelMesh = GetMesh(); SkelMesh && SkelMesh->DoesSocketExist(SymbioticBossAssets::HeartCoreBoneName))
	{
		return SkelMesh->GetSocketTransform(SymbioticBossAssets::HeartCoreBoneName, RTS_World).TransformPositionNoScale(HeartCoreLocalOffset);
	}
	return GetActorLocation() + GetActorForwardVector() * 19.5f + FVector(0.f, 0.f, 22.5f);
}

FVector ASymbioticHeartBoss::GetHeartWeakpointWorldForward() const
{
	if (const USkeletalMeshComponent* SkelMesh = GetMesh(); SkelMesh && SkelMesh->DoesSocketExist(SymbioticBossAssets::HeartCoreBoneName))
	{
		const FVector Fwd = SkelMesh->GetSocketTransform(SymbioticBossAssets::HeartCoreBoneName, RTS_World)
			.TransformVectorNoScale(HeartCoreLocalForward)
			.GetSafeNormal();
		if (!Fwd.IsNearlyZero())
		{
			return Fwd;
		}
	}
	return GetActorForwardVector().GetSafeNormal();
}

bool ASymbioticHeartBoss::IsPointOnHeartWeakpoint(const FHitResult& Hit) const
{
	const FVector HeartCenter = GetHeartWeakpointWorldCenter();
	const FVector HeartFwd = GetHeartWeakpointWorldForward();
	const FVector Impact = Hit.ImpactPoint.IsNearlyZero() ? FVector(Hit.Location) : FVector(Hit.ImpactPoint);
	const FVector Delta = Impact - HeartCenter;
	const float HeartDist = Delta.Size();

	const FVector RayVec = Impact - Hit.TraceStart;
	const float RayLen = RayVec.Size();
	const FVector RayDir = (!Hit.TraceStart.IsNearlyZero() && RayLen > KINDA_SMALL_NUMBER)
		? (RayVec / RayLen)
		: FVector::ZeroVector;

	// Reject shots entering from behind the dorsal stone torso or landing deeply behind the heart cavity.
	if (!RayDir.IsNearlyZero() && FVector::DotProduct(RayDir, HeartFwd) > 0.28f)
	{
		return false;
	}
	if (FVector::DotProduct(Delta, HeartFwd) < -12.f)
	{
		return false;
	}

	bool bNearHeart = (HeartDist <= 30.f);
	if (!bNearHeart && HeartDist <= 36.f && !RayDir.IsNearlyZero())
	{
		const FVector RayEnd = Impact + RayDir * 14.f;
		bNearHeart = FMath::PointDistToSegment(HeartCenter, Hit.TraceStart, RayEnd) <= 26.f;
	}
	if (!bNearHeart)
	{
		return false;
	}

	// Verify ray did not strike dorsal spine_01/spine_02 strictly before reaching the exposed heart.
	if (!RayDir.IsNearlyZero())
	{
		if (const USkeletalMeshComponent* SkelMesh = GetMesh())
		{
			float HeartT = RayLen;
			SymbioticBossAssets::RaySphereEntryDist(Hit.TraceStart, RayDir, HeartCenter, SymbioticBossAssets::HeartWeakpointSphereRadius, HeartT);
			float DorsalT = 0.f;
			if (SkelMesh->DoesSocketExist(TEXT("spine_01")))
			{
				const FVector Spine1C = SkelMesh->GetSocketTransform(TEXT("spine_01"), RTS_World).TransformPositionNoScale(Spine01LocalOffset);
				if (SymbioticBossAssets::RaySphereEntryDist(Hit.TraceStart, RayDir, Spine1C, SymbioticBossAssets::Spine01PhysicsRadius - 2.f, DorsalT)
					&& DorsalT + 4.f < HeartT)
				{
					return false;
				}
			}
			if (SkelMesh->DoesSocketExist(TEXT("spine_02")))
			{
				const FVector Spine2C = SkelMesh->GetSocketTransform(TEXT("spine_02"), RTS_World).TransformPositionNoScale(Spine02LocalOffset);
				if (SymbioticBossAssets::RaySphereEntryDist(Hit.TraceStart, RayDir, Spine2C, SymbioticBossAssets::Spine02PhysicsRadius - 2.f, DorsalT)
					&& DorsalT + 4.f < HeartT)
				{
					return false;
				}
			}
		}
	}
	return true;
}

bool ASymbioticHeartBoss::IsWeakpointHit(const FHitResult& Hit) const
{
	// Keep classification available right after a lethal hit so headshot/weakpoint crit audio & HUD hitmarkers trigger.
	if (Hit.GetActor() != this)
	{
		return false;
	}
	if (HeartWeakpointSphere && Hit.Component.Get() == HeartWeakpointSphere)
	{
		return true;
	}
	if (Hit.BoneName == SymbioticBossAssets::HeartCoreBoneName)
	{
		return true;
	}
	if (!Hit.BoneName.IsNone())
	{
		return false;
	}
	// If settled against GetMesh() with NAME_None (explicitly downgraded by FMonsterNetworkHitHistory), stay non-weakpoint.
	if (Hit.Component.IsValid() && Hit.Component.Get() == GetMesh())
	{
		return false;
	}
	return IsPointOnHeartWeakpoint(Hit);
}

void ASymbioticHeartBoss::InitVisualsLocal()
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		if (HeartGlowLight)
		{
			HeartGlowLight->SetVisibility(false);
		}
		if (ResonanceSigilMesh)
		{
			ResonanceSigilMesh->SetVisibility(false, true);
		}
		return;
	}
	if (ResonanceSigilMesh)
	{
		if (UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, SymbioticBossAssets::BasicPlaneMeshPath))
		{
			ResonanceSigilMesh->SetStaticMesh(Plane);
		}
		if (UMaterialInterface* SigilMat = LoadObject<UMaterialInterface>(nullptr, SymbioticBossAssets::ResonanceSigilMatPath))
		{
			ResonanceSigilMID = UMaterialInstanceDynamic::Create(SigilMat, this);
			ResonanceSigilMesh->SetMaterial(0, ResonanceSigilMID);
			ResonanceSigilMID->SetScalarParameterValue(TEXT("Progress"), 0.f);
			ResonanceSigilMID->SetScalarParameterValue(TEXT("Fade"), 0.f);
			ResonanceSigilMID->SetScalarParameterValue(TEXT("PulseFlash"), 0.f);
		}
		const float S = ResonanceRadiusCm / 50.f;
		ResonanceSigilMesh->SetRelativeScale3D(FVector(S, S, 1.f));
		ResonanceSigilMesh->SetVisibility(false, true);
	}
	if (bDeathShattered)
	{
		bDeathSplitPresentedLocal = true;
		if (USkeletalMeshComponent* SkelMesh = GetMesh())
		{
			SkelMesh->SetVisibility(false, true);
			SkelMesh->SetHiddenInGame(true, true);
		}
		if (HeartGlowLight)
		{
			HeartGlowLight->SetVisibility(false);
		}
		return;
	}
	if (HeartGlowLight)
	{
		HeartGlowLight->SetVisibility(!IsDead());
	}
}

USymbioticHeartAnimInstance* ASymbioticHeartBoss::ResolveAnimInstance() const
{
	const USkeletalMeshComponent* SkelMesh = GetMesh();
	return SkelMesh ? Cast<USymbioticHeartAnimInstance>(SkelMesh->GetAnimInstance()) : nullptr;
}

void ASymbioticHeartBoss::BeginPlay()
{
	Super::BeginPlay();
	EnsureAssetsLoaded();
	InitVisualsLocal();

	if (HomeLocation.IsNearlyZero())
	{
		HomeLocation = GetActorLocation();
	}

	if (HasAuthority())
	{
		Health = MaxHealth;
		if (const UWorld* World = GetWorld())
		{
			NextResonanceReadyAt = World->GetTimeSeconds() + ResonanceInitialDelaySeconds;
			NextMeteorReadyAt = World->GetTimeSeconds() + 2.5;
			NextActionAllowedAt = World->GetTimeSeconds() + 0.55;
		}
		if (Combat)
		{
			Combat->RegisterInterruptHandler([this](float Seconds) { HandleInterrupt(Seconds); });
		}
	}
	SyncAnimForCurrentState();
}

void ASymbioticHeartBoss::ClearPendingMeteorTimers()
{
	if (UWorld* World = GetWorld())
	{
		for (FTimerHandle& Handle : MeteorWaveTimers)
		{
			World->GetTimerManager().ClearTimer(Handle);
		}
	}
	if (ASymbioticMeteorBarrage* Barrage = ActiveMeteorBarrage.Get(); IsValid(Barrage))
	{
		Barrage->CancelBeforeLaunch();
	}
	ActiveMeteorBarrage = nullptr;
}

void ASymbioticHeartBoss::EndPlay(const EEndPlayReason::Type Reason)
{
	StopHeartResonanceAudioLocal();
	ClearPendingMeteorTimers();
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(DeathShatterTimer);
	}
	if (HasAuthority() && GrabComp && GrabComp->IsGrabActive())
	{
		GrabComp->CancelGrab(false);
	}
	Super::EndPlay(Reason);
}

void ASymbioticHeartBoss::TriggerAwakeningFromAltar(APawn* InstigatorPawn)
{
	if (!HasAuthority() || IsDead())
	{
		return;
	}
	if (IsValid(InstigatorPawn))
	{
		CombatTarget = InstigatorPawn;
		const FVector ToP = (InstigatorPawn->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
		if (!ToP.IsNearlyZero())
		{
			SetActorRotation(FRotator(0.f, ToP.Rotation().Yaw, 0.f));
		}
		if (auto* AI = Cast<AMonsterAIController>(GetController()))
		{
			AI->SetSharedEncounterTarget(InstigatorPawn);
			AI->UpdateKnowledge();
		}
	}

	// Lower basalt stone pedestal blasts outward as twin bone legs break free!
	const FVector GroundPos = GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 132.f);
	MulticastStoneShedBurst(GroundPos, ESymbioticStoneBurstMode::AwakeningPedestalShed);

	if (const UWorld* World = GetWorld())
	{
		NextResonanceReadyAt = World->GetTimeSeconds() + ResonanceInitialDelaySeconds;
	}
	SetStateAuthority(ESymbioticHeartBossState::Awakening);
}

void ASymbioticHeartBoss::NotifyMeteorStunnedTarget(APawn* StunnedVictim)
{
	if (!HasAuthority() || IsDead() || !IsValid(StunnedVictim))
	{
		return;
	}
	const UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	PendingStunGrabTarget = StunnedVictim;
	PendingStunGrabExpiresAt = World->GetTimeSeconds() + FMath::Max(1.65, double(MeteorStunSeconds) + 0.45);
	CombatTarget = StunnedVictim;

	// Because Crystal Meteor is only a brief 0.75 s cast, Boss is usually already Idle/Chasing!
	// If Idle and ready, chain immediately into Grab Attack while the player is stunned!
	if (State == ESymbioticHeartBossState::Idle && !IsBusy())
	{
		NextActionAllowedAt = 0.0;
		TryStartAttack(StunnedVictim);
	}
}

bool ASymbioticHeartBoss::IsBusy() const
{
	if (IsDead() || IsControlled())
	{
		return true;
	}
	if (State != ESymbioticHeartBossState::Idle)
	{
		return true;
	}
	if (GrabComp && GrabComp->IsGrabActive())
	{
		return true;
	}
	return false;
}

bool ASymbioticHeartBoss::CanAttackTarget(APawn* Victim) const
{
	if (!IsValid(Victim) || IsBusy())
	{
		return false;
	}
	const UWorld* World = GetWorld();
	if (!World || World->GetTimeSeconds() < NextActionAllowedAt)
	{
		return false;
	}
	if (const auto* VH = Victim->FindComponentByClass<UFPSCombatHealthComponent>(); VH && VH->IsDead())
	{
		return false;
	}

	const double Now = World->GetTimeSeconds();
	const float Dist2D = FVector::Dist2D(GetActorLocation(), Victim->GetActorLocation());
	if (Dist2D > AggroRange)
	{
		return false;
	}

	// 1) Meteor-Stunned -> Grab Combo ready?
	if (const APawn* StunTgt = PendingStunGrabTarget.Get(); IsValid(StunTgt) && Now <= PendingStunGrabExpiresAt)
	{
		if (GrabComp && GrabComp->CanGrabTarget(StunTgt, StunGrabMaxRangeCm, /*bIgnoreCooldown=*/true))
		{
			return true;
		}
	}
	// 2) Heart Resonance off cooldown & target strictly inside ResonanceTriggerRange (640 <= 680 cm magic circle)?
	if (Now >= NextResonanceReadyAt && Dist2D <= SymbioticBossAssets::ResonanceTriggerRange)
	{
		return true;
	}
	// 3) Close range (MonsterCombatTuning::LongMeleeRange = 285 cm, w/ chest-height LOS or blocking IceWall) -> prioritize Kick Attack!
	if (IceWallCombat::BlockingWall(this, Victim, KickAttackRangeCm)
		|| (Dist2D <= KickAttackRangeCm && FMath::Abs(GetActorLocation().Z - Victim->GetActorLocation().Z) <= 155.f && HasMeleeSight(Victim)))
	{
		return true;
	}
	// 4) Mid range -> Grab off 20s CD & valid LOS?
	if (GrabComp && GrabComp->CanGrabTarget(Victim, GrabMaxRangeCm, /*bIgnoreCooldown=*/false))
	{
		return true;
	}
	// 5) Pulled back (MonsterCombatTuning::MediumLobMinRange..MediumLobMaxRange = 320..1600 cm) -> Crystal Meteor off 15s CD?
	if (Dist2D >= MeteorMinRangeCm && Dist2D <= MeteorMaxRangeCm && Now >= NextMeteorReadyAt)
	{
		return true;
	}

	// Otherwise return FALSE so Behavior Tree actively CHASES (`Pursue`) the player to close into Kick range!
	return false;
}

bool ASymbioticHeartBoss::HasMeleeSight(const AActor* Target) const
{
	const UWorld* World = GetWorld();
	if (!World || !IsValid(Target))
	{
		return false;
	}
	FHitResult Hit;
	FCollisionQueryParams QP(SCENE_QUERY_STAT(SymbioticMeleeSight), true);
	QP.AddIgnoredActor(this);
	QP.AddIgnoredActor(Target);
	const FVector Start = GetActorLocation() + FVector(0.f, 0.f, -10.f);
	const FVector End = Target->GetActorLocation() + FVector(0.f, 0.f, 20.f);
	return !World->LineTraceSingleByChannel(Hit, Start, End, ECC_WorldStatic, QP);
}

bool ASymbioticHeartBoss::TryStartAttack(APawn* Victim)
{
	if (!HasAuthority() || !CanAttackTarget(Victim))
	{
		return false;
	}
	CombatTarget = Victim;
	const UWorld* World = GetWorld();
	const double Now = World ? World->GetTimeSeconds() : 0.0;

	// -------------------------------------------------------------------------
	// Priority 1: Meteor-Stunned Target -> IMMEDIATELY chain into Grab Attack!
	// -------------------------------------------------------------------------
	if (APawn* StunTgt = PendingStunGrabTarget.Get(); IsValid(StunTgt) && Now <= PendingStunGrabExpiresAt)
	{
		const UCombatStatusFormula* VStatus = StunTgt->FindComponentByClass<UCombatStatusFormula>();
		const bool bStillStunnedOrFresh = (VStatus && VStatus->IsStunned()) || (PendingStunGrabExpiresAt - Now > 0.85);
		if (bStillStunnedOrFresh && GrabComp && GrabComp->CanGrabTarget(StunTgt, StunGrabMaxRangeCm, /*bIgnoreCooldown=*/true))
		{
			PendingStunGrabTarget = nullptr;
			PendingStunGrabExpiresAt = 0.0;
			if (StartGrabAttackAuthority(StunTgt, /*bIgnoreCooldown=*/true, /*bBoostedStunCombo=*/true))
			{
				return true;
			}
		}
		else if (!bStillStunnedOrFresh)
		{
			PendingStunGrabTarget = nullptr;
			PendingStunGrabExpiresAt = 0.0;
		}
	}

	const float Dist2D = FVector::Dist2D(GetActorLocation(), Victim->GetActorLocation());

	// -------------------------------------------------------------------------
	// Priority 2: Heart Resonance cooldown expired -> IMMEDIATELY use Heart Resonance!
	// -------------------------------------------------------------------------
	if (Now >= NextResonanceReadyAt && Dist2D <= SymbioticBossAssets::ResonanceTriggerRange)
	{
		StartHeartResonanceAuthority(Victim);
		return true;
	}

	// -------------------------------------------------------------------------
	// Priority 3: Close Range (<= 285 cm w/ LOS or IceWall) -> PRIORITIZE Heavy Kick normal attack!
	// -------------------------------------------------------------------------
	if (IceWallCombat::BlockingWall(this, Victim, KickAttackRangeCm)
		|| (Dist2D <= KickAttackRangeCm && FMath::Abs(GetActorLocation().Z - Victim->GetActorLocation().Z) <= 155.f && HasMeleeSight(Victim)))
	{
		StartKickAttackAuthority(Victim);
		return true;
	}

	// -------------------------------------------------------------------------
	// Priority 4: Mid Range (> 285 cm && <= 700 cm) -> Grab Attack if 20 s CD ready!
	// -------------------------------------------------------------------------
	if (GrabComp && GrabComp->CanGrabTarget(Victim, GrabMaxRangeCm, /*bIgnoreCooldown=*/false))
	{
		if (StartGrabAttackAuthority(Victim, /*bIgnoreCooldown=*/false, /*bBoostedStunCombo=*/false))
		{
			return true;
		}
	}

	// -------------------------------------------------------------------------
	// Priority 5: Pulled Back (320..1600 cm) -> Crystal Meteor if 15 s CD ready! (brief 0.75 s cast!)
	// -------------------------------------------------------------------------
	if (Dist2D >= MeteorMinRangeCm && Dist2D <= MeteorMaxRangeCm && Now >= NextMeteorReadyAt)
	{
		StartCrystalMeteorAuthority(Victim);
		return true;
	}

	return false;
}

void ASymbioticHeartBoss::SetLocomotion(bool bMoving, bool /*bReturning*/)
{
	if (USymbioticHeartAnimInstance* Anim = ResolveAnimInstance())
	{
		const float Vel2D = bMoving ? FMath::Max(GetVelocity().Size2D(), 140.f) : 0.f;
		Anim->SetMoveSpeed(Vel2D);
	}
}

void ASymbioticHeartBoss::ReachedHome()
{
	if (!HasAuthority() || IsDead())
	{
		return;
	}
	if (GrabComp && GrabComp->IsGrabActive())
	{
		GrabComp->CancelGrab(true);
	}
	PendingStunGrabTarget = nullptr;
	PendingStunGrabExpiresAt = 0.0;
	SetStateAuthority(ESymbioticHeartBossState::Idle);
}

void ASymbioticHeartBoss::SetStateAuthority(ESymbioticHeartBossState NewState)
{
	if (!HasAuthority())
	{
		return;
	}
	if (State == ESymbioticHeartBossState::Dead && NewState != ESymbioticHeartBossState::Dead)
	{
		return;
	}
	State = NewState;
	ActionElapsed = 0.f;
	++ActionSerial;
	LastSeenActionSerial = ActionSerial;
	SyncAnimForCurrentState();
	ForceNetUpdate();
}

void ASymbioticHeartBoss::FinishSkillToIdleAuthority(float RecoverySeconds)
{
	if (!HasAuthority() || IsDead())
	{
		return;
	}
	if (const UWorld* World = GetWorld())
	{
		NextActionAllowedAt = World->GetTimeSeconds() + FMath::Max(0.15f, RecoverySeconds);
	}
	SetStateAuthority(ESymbioticHeartBossState::Idle);
}

void ASymbioticHeartBoss::OnRep_State()
{
	if (ActionSerial != LastSeenActionSerial || State == ESymbioticHeartBossState::Dead)
	{
		LastSeenActionSerial = ActionSerial;
		SyncAnimForCurrentState();
	}
}

void ASymbioticHeartBoss::PlayHeartResonanceAudioLocal()
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	StopHeartResonanceAudioLocal();
	if (USoundBase* ResSfx = LoadObject<USoundBase>(nullptr, SymbioticBossAssets::HeartResonanceSfxPath))
	{
		ActiveResonanceAudio = UGameplayStatics::SpawnSoundAttached(
			ResSfx,
			GetRootComponent(),
			NAME_None,
			FVector(0.f, 0.f, 20.f),
			EAttachLocation::KeepRelativeOffset,
			true,
			1.45f,
			FMath::FRandRange(0.98f, 1.02f),
			0.f,
			SymbioticBossAssets::GetBossSkillAttenuation(3200.f));
	}
}

void ASymbioticHeartBoss::StopHeartResonanceAudioLocal()
{
	if (UAudioComponent* AC = ActiveResonanceAudio.Get(); IsValid(AC) && AC->IsPlaying())
	{
		AC->FadeOut(0.18f, 0.f);
	}
	ActiveResonanceAudio = nullptr;
}

void ASymbioticHeartBoss::SyncAnimForCurrentState()
{
	if (State != ESymbioticHeartBossState::HeartResonance)
	{
		StopHeartResonanceAudioLocal();
	}
	// Guarantee Awakening pedestal-shed VFX + Researcher burst SFX play once on remote clients even if first-tick multicast raced SpawnActor!
	if (State == ESymbioticHeartBossState::Awakening && !bAwakeningBurstPresentedLocal)
	{
		bAwakeningBurstPresentedLocal = true;
		const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 132.f;
		const FVector FloorOrigin = GetActorLocation() - FVector(0.f, 0.f, HalfH);
		ASymbioticStoneShedBurstVFX::SpawnBurstLocal(GetWorld(), FloorOrigin, ESymbioticStoneBurstMode::AwakeningPedestalShed, 1.0f);
	}
	USymbioticHeartAnimInstance* Anim = ResolveAnimInstance();
	if (!Anim)
	{
		if (State == ESymbioticHeartBossState::HeartResonance)
		{
			PlayHeartResonanceAudioLocal();
		}
		return;
	}
	switch (State)
	{
	case ESymbioticHeartBossState::Idle:
		Anim->SetStunned(false);
		Anim->ExitSkillToLocomotion(0.16f);
		break;
	case ESymbioticHeartBossState::Awakening:
		// Dramatic awakening salute: raise both mutated arms overhead while the lower basalt pedestal explodes outward!
		Anim->EnterRitualSway(/*bInHeartResonanceMode=*/false);
		break;
	case ESymbioticHeartBossState::KickAttack:
		Anim->TriggerKickAttack();
		break;
	case ESymbioticHeartBossState::CrystalMeteor:
		Anim->EnterRitualSway(/*bInHeartResonanceMode=*/false);
		break;
	case ESymbioticHeartBossState::HeartResonance:
		Anim->EnterRitualSway(/*bInHeartResonanceMode=*/true);
		PlayHeartResonanceAudioLocal();
		break;
	case ESymbioticHeartBossState::GrabAttack:
		// Exclusively driven by GrabComp::SyncOwnerAnimForPhase (zero state-machine conflict!)
		break;
	case ESymbioticHeartBossState::HitReact:
		Anim->TriggerHitReact();
		break;
	case ESymbioticHeartBossState::Stunned:
		Anim->SetStunned(true);
		break;
	case ESymbioticHeartBossState::KnockedDown:
		Anim->TriggerKnockdown(0.90f);
		break;
	case ESymbioticHeartBossState::Dead:
		Anim->TriggerDeath();
		break;
	default:
		break;
	}
}

void ASymbioticHeartBoss::StartKickAttackAuthority(APawn* Victim)
{
	CombatTarget = Victim;
	bKickImpactFired = false;
	bKickHeadingLocked = false;
	SetStateAuthority(ESymbioticHeartBossState::KickAttack);
}

void ASymbioticHeartBoss::StartCrystalMeteorAuthority(APawn* Victim)
{
	CombatTarget = Victim;
	if (UWorld* World = GetWorld())
	{
		NextMeteorReadyAt = World->GetTimeSeconds() + MeteorCooldownSeconds;
		ClearPendingMeteorTimers();

		// Immediately manifest the giant 280 cm ground magic circle beneath the player right at chant start (t=0.00 s)!
		// Tracks player during 0.00..1.00 s -> locks permanently at t=1.00 s (0.25 s pre-spawn!) -> drops all 3 waves
		// onto that exact locked circle at t=1.25 / 1.75 / 2.25 s while Boss resumes chasing/attacking at t=1.25 s!
		const FVector InitLoc = IsValid(Victim) ? Victim->GetActorLocation() : GetActorLocation();
		FActorSpawnParameters SP;
		SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		if (ASymbioticMeteorBarrage* Barrage = World->SpawnActor<ASymbioticMeteorBarrage>(InitLoc, FRotator::ZeroRotator, SP))
		{
			Barrage->ConfigureAndStart(
				this,
				Victim,
				MeteorCastDurationSeconds,
				MeteorLockBeforeSpawnSeconds,
				MeteorWaveIntervalSeconds,
				MeteorFallSeconds,
				MeteorImpactRadiusCm,
				MeteorBaseMagicDamage,
				MeteorStunSeconds,
				MeteorMagicVulnStacks,
				MeteorMagicVulnDuration);
			ActiveMeteorBarrage = Barrage;
		}
	}
	SetStateAuthority(ESymbioticHeartBossState::CrystalMeteor);
}

void ASymbioticHeartBoss::StartHeartResonanceAuthority(APawn* Victim)
{
	CombatTarget = Victim;
	ResonancePulsesFired = 0;
	if (const UWorld* World = GetWorld())
	{
		NextResonanceReadyAt = World->GetTimeSeconds() + SymbioticBossAssets::ResonanceTotalSec + ResonanceCooldownSeconds;
	}
	SetStateAuthority(ESymbioticHeartBossState::HeartResonance);
}

bool ASymbioticHeartBoss::StartGrabAttackAuthority(APawn* Victim, bool bIgnoreCooldown, bool bBoostedStunCombo)
{
	if (!GrabComp || !GrabComp->TryStartGrab(Victim, bIgnoreCooldown, bBoostedStunCombo))
	{
		return false;
	}
	CombatTarget = Victim;
	// Set Boss state to GrabAttack AFTER GrabComp starts; SyncAnim skips GrabAttack to avoid double-triggering!
	SetStateAuthority(ESymbioticHeartBossState::GrabAttack);
	return true;
}

void ASymbioticHeartBoss::FacePointSmooth(const FVector& WorldPoint, float DeltaSeconds, float MaxYawDegPerSec)
{
	const FVector ToPt = (WorldPoint - GetActorLocation()).GetSafeNormal2D();
	if (ToPt.IsNearlyZero())
	{
		return;
	}
	const float CurYaw = GetActorRotation().Yaw;
	const float DesiredYaw = ToPt.Rotation().Yaw;
	const float DeltaYaw = FMath::FindDeltaAngleDegrees(CurYaw, DesiredYaw);
	const float Step = FMath::Clamp(DeltaYaw, -MaxYawDegPerSec * DeltaSeconds, MaxYawDegPerSec * DeltaSeconds);
	SetActorRotation(FRotator(0.f, CurYaw + Step, 0.f));
}

void ASymbioticHeartBoss::FaceCombatTarget(APawn* Target, float DeltaSeconds, float TurnRateDegPerSec)
{
	if (!IsValid(Target) || IsBusy())
	{
		return;
	}
	FacePointSmooth(Target->GetActorLocation(), DeltaSeconds, TurnRateDegPerSec);
}

void ASymbioticHeartBoss::ExecuteKickImpactAuthority()
{
	if (bKickImpactFired || !HasAuthority())
	{
		return;
	}
	bKickImpactFired = true;

	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	const FVector BossLoc = GetActorLocation();
	const FVector BossFwd = GetActorForwardVector().GetSafeNormal2D();
	bool bHitAny = false;
	FVector HitFxLoc = BossLoc + BossFwd * 165.f;

	// Shatter blocking player IceWalls cleanly inside KickHitRangeCm (325 cm), matching MinerZombie standard!
	if (APawn* Primary = CombatTarget.Get(); IsValid(Primary))
	{
		if (IceWallCombat::ApplyMelee(this, Primary, KickHitRangeCm, KickBasePhysicalDamage, 0.42f))
		{
			MulticastKickImpactFX(HitFxLoc);
			return;
		}
	}

	auto TryKickPawn = [&](APawn* Candidate)
	{
		if (!IsValid(Candidate) || Candidate == this)
		{
			return;
		}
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

		const FVector CandLoc = Candidate->GetActorLocation();
		const float Dist2D = FVector::Dist2D(BossLoc, CandLoc);
		const float DistZ = FMath::Abs(BossLoc.Z - CandLoc.Z);
		float EffectiveKickRange = KickHitRangeCm;
		float EnvelopeGap = Dist2D;
		if (const auto* ContactSub = World->GetSubsystem<UEntityContactSubsystem>())
		{
			EffectiveKickRange = ContactSub->ComputeEnvelopeAwareHitReach(this, Candidate, KickHitRangeCm, 145.f);
			EnvelopeGap = ContactSub->ComputeEnvelopeSurfaceGap(this, Candidate);
		}
		if (Dist2D > EffectiveKickRange || DistZ > 165.f || !HasMeleeSight(Candidate))
		{
			return;
		}
		const FVector ToCand = (CandLoc - BossLoc).GetSafeNormal2D();
		if (EnvelopeGap > 55.f && FVector::DotProduct(BossFwd, ToCand) < 0.42f)
		{
			return;
		}

		// Normal melee attack (`UEnemyMeleeDamage`) — respects shield/weapon guard, parry & dodge i-frames!
		const float Applied = UGameplayStatics::ApplyDamage(
			Candidate,
			KickBasePhysicalDamage,
			GetController(),
			this,
			UEnemyMeleeDamage::StaticClass());

		if (Applied > 0.f)
		{
			bHitAny = true;
			HitFxLoc = CandLoc;
			if (ACharacter* VictimChar = Cast<ACharacter>(Candidate))
			{
				const FVector KnockDir = ToCand.IsNearlyZero() ? BossFwd : ToCand;
				VictimChar->LaunchCharacter(KnockDir * KickKnockbackSpeedCms + FVector(0.f, 0.f, 210.f), true, true);
			}
		}
	};

	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		if (APlayerController* PC = It->Get())
		{
			TryKickPawn(PC->GetPawn());
		}
	}
	TArray<APawn*> Allies;
	MonsterTargeting::GatherActivePlayerAllies(World, Allies);
	for (APawn* Ally : Allies)
	{
		TryKickPawn(Ally);
	}

	if (bHitAny)
	{
		MulticastKickImpactFX(HitFxLoc);
	}
}

void ASymbioticHeartBoss::SpawnMeteorWaveAuthority(int32 WaveIdx)
{
	UWorld* World = GetWorld();
	APawn* Target = CombatTarget.Get();
	if (!World || !HasAuthority() || !IsValid(Target))
	{
		return;
	}

	// Reuse FPSGAME MonsterSpellAim lead prediction right as each wave spawns!
	const FVector PredictedXY = MonsterSpellAim::PredictTargetPosition(
		this, Target, MeteorFallSeconds, 380.f, 0.88f);

	// Ground-snap cleanly onto cavern floor below PredictedXY
	FVector ImpactPos = PredictedXY;
	FVector ImpactNrm = FVector::UpVector;
	FHitResult GroundHit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(SymbioticMeteorGround), false, this);
	Params.AddIgnoredActor(Target);
	if (World->LineTraceSingleByChannel(
		GroundHit,
		PredictedXY + FVector(0.f, 0.f, 280.f),
		PredictedXY - FVector(0.f, 0.f, 520.f),
		ECC_WorldStatic,
		Params))
	{
		ImpactPos = GroundHit.ImpactPoint;
	}
	else if (const ACharacter* TargetChar = Cast<ACharacter>(Target))
	{
		ImpactPos.Z = Target->GetActorLocation().Z - TargetChar->GetSimpleCollisionHalfHeight();
	}
	// Keep meteor warning magic circle strictly horizontal (UpVector) on uneven cavern floors!
	ImpactNrm = FVector::UpVector;

	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	if (ASymbioticCrystalMeteor* Meteor = World->SpawnActor<ASymbioticCrystalMeteor>(ImpactPos, FRotator::ZeroRotator, SP))
	{
		Meteor->ArmMeteor(
			this,
			ImpactPos,
			ImpactNrm,
			MeteorFallSeconds,
			MeteorImpactRadiusCm,
			MeteorBaseMagicDamage,
			MeteorStunSeconds,
			MeteorMagicVulnStacks,
			MeteorMagicVulnDuration);
	}
	(void)WaveIdx;
}

void ASymbioticHeartBoss::ExecuteResonancePulseAuthority(int32 PulseIdx)
{
	UWorld* World = GetWorld();
	if (!World || !HasAuthority())
	{
		return;
	}

	const FVector BossLoc = GetActorLocation();
	MulticastResonancePulseFX(BossLoc, ResonanceRadiusCm, PulseIdx);

	auto ApplyPulseTo = [&](APawn* Candidate)
	{
		if (!IsValid(Candidate) || Candidate == this)
		{
			return;
		}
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

		const FVector CandLoc = Candidate->GetActorLocation();
		const float Dist2D = FVector::Dist2D(BossLoc, CandLoc);
		const float DistZ = FMath::Abs(BossLoc.Z - CandLoc.Z);
		if (Dist2D > ResonanceRadiusCm || DistZ > 260.f)
		{
			return;
		}

		// Respect player Dodge i-frames on each shockwave pulse!
		const AFPSGAMECharacter* FPSChar = Cast<AFPSGAMECharacter>(Candidate);
		if ((Health && Health->IsInvulnerable()) || (FPSChar && FPSChar->IsDodging()))
		{
			return;
		}

		// Official Magic Damage (`UStatusMagicDamage` -> mdef + Crystal Meteor's MagicVulnerabilityMultiplier!)
		UGameplayStatics::ApplyDamage(
			Candidate,
			ResonancePulseMagicDamage,
			GetController(),
			this,
			UStatusMagicDamage::StaticClass());

		// Reduce SAN simultaneously on every 0.50 s shockwave hit!
		if (ResonancePulseSanityDrain > 0.f)
		{
			if (UFPSSurvivalComponent* Survival = Candidate->FindComponentByClass<UFPSSurvivalComponent>())
			{
				Survival->ApplySanityDamage(ResonancePulseSanityDrain, 1.f);
				Candidate->ForceNetUpdate();
			}
		}
	};

	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		if (APlayerController* PC = It->Get())
		{
			ApplyPulseTo(PC->GetPawn());
		}
	}
	TArray<APawn*> Allies;
	MonsterTargeting::GatherActivePlayerAllies(World, Allies);
	for (APawn* Ally : Allies)
	{
		ApplyPulseTo(Ally);
	}
}

void ASymbioticHeartBoss::TickActiveStateAuthority(float DeltaSeconds)
{
	ActionElapsed += DeltaSeconds;
	APawn* Target = CombatTarget.Get();

	switch (State)
	{
	case ESymbioticHeartBossState::Idle:
		if (IsValid(Target))
		{
			// Only rotate manually when standing still; let CharacterMovement orient cleanly while stalking!
			if (GetVelocity().SizeSquared2D() < 25.f)
			{
				FacePointSmooth(Target->GetActorLocation(), DeltaSeconds, 240.f);
			}
			// Proactively execute immediate Meteor-Stun -> Grab combo even between BT ticks!
			if (PendingStunGrabTarget.IsValid() && CanAttackTarget(Target))
			{
				TryStartAttack(Target);
			}
		}
		break;

	case ESymbioticHeartBossState::Awakening:
		if (IsValid(Target))
		{
			FacePointSmooth(Target->GetActorLocation(), DeltaSeconds, 300.f);
		}
		if (ActionElapsed >= SymbioticBossAssets::AwakeningDurationSec)
		{
			FinishSkillToIdleAuthority(0.25f);
		}
		break;

	case ESymbioticHeartBossState::KickAttack:
	{
		// Track lead-predicted target smoothly during the slow 0.53 s coiled leg-raise,
		// locking yaw 0.09 s before kick snap so players can sidestep/dodge cleanly!
		if (!bKickHeadingLocked)
		{
			if (ActionElapsed >= SymbioticBossAssets::KickImpactTimeSec - 0.09f)
			{
				bKickHeadingLocked = true;
			}
			else if (IsValid(Target))
			{
				const float Rem = FMath::Max(0.05f, SymbioticBossAssets::KickImpactTimeSec - ActionElapsed);
				const FVector LeadPt = MonsterSpellAim::PredictTargetPosition(this, Target, Rem, 210.f, 0.85f);
				FacePointSmooth(LeadPt, DeltaSeconds, 380.f);
			}
		}
		MonsterMeleeSpacing::Beat(this, Target, ActionElapsed-DeltaSeconds, ActionElapsed, SymbioticBossAssets::KickImpactTimeSec, MonsterMeleeSpacing::EStep::Heavy);
		if (!bKickImpactFired && ActionElapsed >= SymbioticBossAssets::KickImpactTimeSec)
		{
			ExecuteKickImpactAuthority();
		}
		if (ActionElapsed >= SymbioticBossAssets::KickDurationSec)
		{
			FinishSkillToIdleAuthority(0.42f);
		}
		break;
	}

	case ESymbioticHeartBossState::CrystalMeteor:
	{
		// Brief 0.75 s raised-arm trembling cast! Waves 0..2 fire independently at 0.25/0.75/1.25 s via timers
		// so the Boss immediately resumes chasing/kicking/grabbing at t = 0.75 s!
		if (IsValid(Target))
		{
			const FVector LeadPt = MonsterSpellAim::PredictTargetPosition(this, Target, MeteorFallSeconds, 340.f, 0.80f);
			FacePointSmooth(LeadPt, DeltaSeconds, 280.f);
		}
		if (ActionElapsed >= MeteorCastDurationSeconds)
		{
			FinishSkillToIdleAuthority(0.25f);
		}
		break;
	}

	case ESymbioticHeartBossState::HeartResonance:
	{
		if (IsValid(Target))
		{
			const FVector LeadPt = MonsterSpellAim::PredictTargetPosition(this, Target, 0.45f, 240.f, 0.78f);
			FacePointSmooth(LeadPt, DeltaSeconds, 220.f);
		}
		while (ResonancePulsesFired < SymbioticBossAssets::ResonancePulseTotal
			&& ActionElapsed >= SymbioticBossAssets::ResonanceTelegraphSec + float(ResonancePulsesFired) * ResonancePulseIntervalSeconds)
		{
			ExecuteResonancePulseAuthority(ResonancePulsesFired);
			++ResonancePulsesFired;
		}
		if (ActionElapsed >= SymbioticBossAssets::ResonanceTotalSec)
		{
			FinishSkillToIdleAuthority(0.70f);
		}
		break;
	}

	case ESymbioticHeartBossState::GrabAttack:
	{
		// GrabComp exclusively drives movement, capture, hold/lift, throw & whiff!
		// Once GrabComp finishes -> return Boss cleanly to Idle with crisp recovery cadence.
		if (!GrabComp || !GrabComp->IsGrabActive())
		{
			FinishSkillToIdleAuthority(0.55f);
		}
		break;
	}

	case ESymbioticHeartBossState::HitReact:
	case ESymbioticHeartBossState::Stunned:
	case ESymbioticHeartBossState::KnockedDown:
	{
		ControlRemaining -= DeltaSeconds;
		if (ControlRemaining <= 0.f)
		{
			if (State == ESymbioticHeartBossState::Stunned)
			{
				if (USymbioticHeartAnimInstance* Anim = ResolveAnimInstance())
				{
					Anim->SetStunned(false);
				}
			}
			FinishSkillToIdleAuthority(0.30f);
		}
		break;
	}

	case ESymbioticHeartBossState::Dead:
	default:
		break;
	}
}

void ASymbioticHeartBoss::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (HasAuthority())
	{
		TickActiveStateAuthority(FMath::Clamp(DeltaSeconds, 0.f, 0.05f));
	}

	// Client-side subtle core point-light pulse + Heart Resonance floor magic circle (zero Dedicated Server cost!)
	if (GetNetMode() != NM_DedicatedServer)
	{
		HeartWeakpointFlashAlpha = FMath::Max(0.f, HeartWeakpointFlashAlpha - DeltaSeconds * 4.5f);
		UpdateResonanceSigilLocal(DeltaSeconds);
		if (HeartGlowLight)
		{
			if (IsDead())
			{
				if (const USymbioticHeartAnimInstance* Anim = ResolveAnimInstance(); Anim && !Anim->bHeartbeatActive)
				{
					HeartGlowLight->SetIntensity(FMath::FInterpTo(HeartGlowLight->Intensity, 0.f, DeltaSeconds, 8.f));
				}
			}
			else if (const USymbioticHeartAnimInstance* Anim = ResolveAnimInstance())
			{
				const float Period = 60.f / FMath::Clamp(Anim->EffectiveHeartbeatBpm, 40.f, 170.f);
				const float Ph = FMath::Fmod(Anim->HeartbeatClockSec, Period) / Period;
				const float Beat = FMath::Exp(-FMath::Square((Ph - 0.14f) / 0.06f));
				const float BaseI = (State == ESymbioticHeartBossState::HeartResonance) ? 10.5f : 4.2f;
				const float FlashBoost = 16.0f * HeartWeakpointFlashAlpha;
				HeartGlowLight->SetIntensity(BaseI + 9.0f * Anim->HeartbeatAmpScale * Beat + FlashBoost);
				const FLinearColor NormalTint(0.88f, 0.16f, 0.30f);
				const FLinearColor CritTint(1.00f, 0.56f, 0.24f);
				HeartGlowLight->SetLightColor(FMath::Lerp(NormalTint, CritTint, HeartWeakpointFlashAlpha));
			}
		}
	}
}

void ASymbioticHeartBoss::UpdateResonanceSigilLocal(float DeltaSeconds)
{
	if (!ResonanceSigilMesh || GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	const bool bActive = (!IsDead() && State == ESymbioticHeartBossState::HeartResonance);
	const float TargetAlpha = bActive ? 1.0f : 0.0f;
	ResonanceSigilAlpha = FMath::FInterpTo(ResonanceSigilAlpha, TargetAlpha, DeltaSeconds, bActive ? 7.5f : 5.5f);
	if (bActive)
	{
		ResonanceSigilProgress = FMath::Clamp(ResonanceSigilProgress + DeltaSeconds / 0.50f, 0.f, 1.f);
	}
	else if (ResonanceSigilAlpha < 0.01f)
	{
		ResonanceSigilProgress = 0.f;
	}
	ResonanceSigilPulseFlash = FMath::Max(0.f, ResonanceSigilPulseFlash - DeltaSeconds * 3.4f);

	const bool bShow = (ResonanceSigilAlpha > 0.01f);
	if (ResonanceSigilMesh->IsVisible() != bShow)
	{
		ResonanceSigilMesh->SetVisibility(bShow, true);
	}
	if (bShow)
	{
		// Keep sigil STRICTLY HORIZONTAL (Pitch=0, Roll=0) directly beneath the Boss at exact 1:1 2D ResonanceRadiusCm (680 cm),
		// immune to uneven dungeon rocks & slopes so players can judge the exact danger perimeter cleanly!
		const float S = ResonanceRadiusCm / 50.f;
		ResonanceSigilMesh->SetRelativeScale3D(FVector(S, S, 1.f));
		const FVector BossLoc = GetActorLocation();
		float FloorZ = BossLoc.Z - 126.f;
		if (UWorld* World = GetWorld())
		{
			FHitResult Hit;
			FCollisionQueryParams Q(SCENE_QUERY_STAT(SymbioticResonanceSigilFloor), false, this);
			if (World->LineTraceSingleByChannel(Hit, BossLoc + FVector(0.f, 0.f, 40.f), BossLoc - FVector(0.f, 0.f, 280.f), ECC_WorldStatic, Q)
				&& Hit.ImpactNormal.Z >= 0.45f)
			{
				FloorZ = Hit.ImpactPoint.Z;
			}
		}
		ResonanceSigilMesh->SetWorldLocationAndRotation(
			FVector(BossLoc.X, BossLoc.Y, FloorZ + 14.0f),
			FRotator::ZeroRotator);
		if (ResonanceSigilMID)
		{
			ResonanceSigilMID->SetScalarParameterValue(TEXT("Progress"), ResonanceSigilProgress);
			ResonanceSigilMID->SetScalarParameterValue(TEXT("Fade"), ResonanceSigilAlpha);
			ResonanceSigilMID->SetScalarParameterValue(TEXT("PulseFlash"), ResonanceSigilPulseFlash);
		}
	}
}

void ASymbioticHeartBoss::HandleInterrupt(float DurationSeconds)
{
	if (!HasAuthority() || IsDead())
	{
		return;
	}
	// Never interrupt Awakening emergence intro; require real Toughness Break (>= 0.75 s) during Resonance or active Grab Hold!
	if (State == ESymbioticHeartBossState::Awakening)
	{
		return;
	}
	const bool bHighPoisePhase = (State == ESymbioticHeartBossState::HeartResonance)
		|| (State == ESymbioticHeartBossState::GrabAttack && GrabComp && GrabComp->GetPhase() == ESymbioticHeartGrabPhase::Holding);
	if (bHighPoisePhase && DurationSeconds < 0.75f)
	{
		return;
	}

	// Safety: immediately free any grabbed player cleanly on Toughness Break / Hard Stun!
	if (GrabComp && GrabComp->IsGrabActive())
	{
		GrabComp->CancelGrab(/*bResetAnimToLocomotion=*/false);
	}
	PendingStunGrabTarget = nullptr;
	PendingStunGrabExpiresAt = 0.0;

	if (auto* AI = Cast<AMonsterAIController>(GetController()))
	{
		AI->StopMovement();
	}

	if (DurationSeconds >= 0.75f)
	{
		ControlRemaining = FMath::Max(1.0f, DurationSeconds);
		SetStateAuthority(ESymbioticHeartBossState::Stunned);
	}
	else
	{
		ControlRemaining = FMath::Clamp(DurationSeconds, 0.38f, 0.60f);
		SetStateAuthority(ESymbioticHeartBossState::HitReact);
	}
}

float ASymbioticHeartBoss::TakeDamage(float Damage, const FDamageEvent& Event, AController* InstigatorCtrl, AActor* Causer)
{
	if (!HasAuthority() || IsDead() || Damage <= 0.f)
	{
		return 0.f;
	}
	if (State == ESymbioticHeartBossState::Awakening)
	{
		return 0.f;
	}
	// Accept damage from players & Friendly PlayerAllies; reject hostile fellow monsters
	if (Causer && Causer->FindComponentByClass<UMonsterCombatComponent>() != nullptr && !Causer->ActorHasTag(TEXT("Friendly")))
	{
		return 0.f;
	}

	const bool bOneHitKill = UDevelopmentTuningSubsystem::ShouldOneHitKill(this, InstigatorCtrl, Causer);
	float EffectiveDamage = bOneHitKill
		? (Health + 10.f)
		: CombatFormulaRuntime::MitigateMonster(
			this,
			Damage,
			Event.DamageTypeClass ? Event.DamageTypeClass->GetDefaultObject<UDamageType>() : nullptr,
			Causer);
	if (EffectiveDamage <= 0.f)
	{
		return 0.f;
	}

	const float Applied = FMath::Min(Health, EffectiveDamage);
	Health = FMath::Max(0.f, Health - Applied);

	if (Event.IsOfType(FPointDamageEvent::ClassID))
	{
		const auto& Pt = static_cast<const FPointDamageEvent&>(Event);
		if (IsWeakpointHit(Pt.HitInfo))
		{
			MulticastHeartWeakpointFlash();
		}
	}

	APawn* Attacker = InstigatorCtrl ? InstigatorCtrl->GetPawn().Get() : Cast<APawn>(Causer);
	if (IsValid(Attacker) && !CombatTarget.IsValid())
	{
		CombatTarget = Attacker;
	}
	if (Combat)
	{
		Combat->ReceiveHit(Applied, Attacker, MonsterToughness::FormOf(Event.DamageTypeClass));
	}

	if (Health <= 0.f)
	{
		EnterDeathAuthority();
		ColdSteelSkills::NotifyKillByOwner(GetGameInstance(), InstigatorCtrl, this);
		ColdSteelSkills::AwardKillByOwner(GetGameInstance(), InstigatorCtrl, this, ExperienceReward);
	}
	ForceNetUpdate();
	return Applied;
}

void ASymbioticHeartBoss::EnterDeathAuthority()
{
	if (!HasAuthority() || State == ESymbioticHeartBossState::Dead)
	{
		return;
	}

	// Unconditionally release any grabbed player & cancel pending meteor waves BEFORE disabling collision!
	ClearPendingMeteorTimers();
	if (GrabComp && GrabComp->IsGrabActive())
	{
		GrabComp->CancelGrab(/*bResetAnimToLocomotion=*/false);
	}
	PendingStunGrabTarget = nullptr;
	PendingStunGrabExpiresAt = 0.0;

	Health = 0.f;
	if (auto* AI = Cast<AMonsterAIController>(GetController()))
	{
		AI->StopMovement();
	}
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->StopMovementImmediately();
		Move->DisableMovement();
	}
	if (UCapsuleComponent* Cap = GetCapsuleComponent())
	{
		Cap->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
	if (HeartWeakpointSphere)
	{
		HeartWeakpointSphere->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
	if (USkeletalMeshComponent* SkelMesh = GetMesh())
	{
		SkelMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}

	SetStateAuthority(ESymbioticHeartBossState::Dead);

	// Schedule dramatic anatomical & crystal model-split shatter at exact cardiac rupture frame (t = 0.72 s)!
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().SetTimer(
			DeathShatterTimer,
			this,
			&ASymbioticHeartBoss::FireDeathRuptureShatterAuthority,
			USymbioticHeartAnimInstance::DeathCardiacRuptureSeconds,
			false);
	}

	// Keep actor alive briefly after shatter so replicated bDeathShattered reaches all clients cleanly
	SetLifeSpan(5.0f);
}

void ASymbioticHeartBoss::FireDeathRuptureShatterAuthority()
{
	if (!HasAuthority() || bDeathShattered)
	{
		return;
	}
	bDeathShattered = true;
	PresentDeathModelSplitLocal();
	ForceNetUpdate();
}

void ASymbioticHeartBoss::OnRep_DeathShattered()
{
	if (bDeathShattered)
	{
		PresentDeathModelSplitLocal();
	}
}

void ASymbioticHeartBoss::PresentDeathModelSplitLocal()
{
	if (bDeathSplitPresentedLocal)
	{
		return;
	}
	bDeathSplitPresentedLocal = true;

	const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 132.f;
	const FVector FloorOrigin = GetActorLocation() - FVector(0.f, 0.f, HalfH);

	if (GetNetMode() != NM_DedicatedServer && !IsRunningDedicatedServer())
	{
		// Spawn all 8 bespoke split Boss anatomical/crystal pieces + sapphire shards + basalt chunks from exact live bones!
		ASymbioticStoneShedBurstVFX::SpawnDeathModelSplitLocal(GetWorld(), GetMesh(), FloorOrigin);
		if (HeartGlowLight)
		{
			HeartGlowLight->SetIntensity(0.f);
			HeartGlowLight->SetVisibility(false);
		}
	}

	// Hide intact welded skeletal mesh cleanly — ZERO floating dead body; all fractured pieces rest on floor via Chaos!
	if (USkeletalMeshComponent* SkelMesh = GetMesh())
	{
		SkelMesh->SetVisibility(false, true);
		SkelMesh->SetHiddenInGame(true, true);
	}
}

void ASymbioticHeartBoss::MulticastResonancePulseFX_Implementation(FVector_NetQuantize Origin, float RadiusCm, int32 PulseIdx)
{
	ResonanceSigilPulseFlash = 1.0f;
	ASymbioticHeartResonanceWaveVFX::SpawnPulseLocal(GetWorld(), Origin, RadiusCm, PulseIdx);
}

void ASymbioticHeartBoss::MulticastStoneShedBurst_Implementation(FVector_NetQuantize Origin, ESymbioticStoneBurstMode Mode)
{
	if (Mode == ESymbioticStoneBurstMode::AwakeningPedestalShed)
	{
		if (bAwakeningBurstPresentedLocal)
		{
			return;
		}
		bAwakeningBurstPresentedLocal = true;
	}
	ASymbioticStoneShedBurstVFX::SpawnBurstLocal(GetWorld(), Origin, Mode, 1.0f);
}

void ASymbioticHeartBoss::MulticastKickImpactFX_Implementation(FVector_NetQuantize HitLoc)
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	if (USoundBase* Sfx = LoadObject<USoundBase>(nullptr, SymbioticBossAssets::KickHitSfxPath))
	{
		ColdSteelSpatialAudio::PlayAtLocation(this, Sfx, HitLoc, EColdSteelAudioTier::HeavyDefense, 1.15f, 0.78f);
	}
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
	{
		if (APlayerController* PC = It->Get(); PC && PC->IsLocalController() && PC->PlayerCameraManager)
		{
			if (const APawn* P = PC->GetPawn(); P && FVector::Dist(P->GetActorLocation(), HitLoc) <= 550.f)
			{
				PC->PlayerCameraManager->StartCameraShake(UIceWallLandingCameraShake::StaticClass(), 0.72f);
			}
		}
	}
}

void ASymbioticHeartBoss::MulticastHeartWeakpointFlash_Implementation()
{
	if (GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer())
	{
		return;
	}
	HeartWeakpointFlashAlpha = 1.0f;
}

// ============================================================================
// Editor Authoring: Crisp Firearm Hitbox PhysicsAsset (CTF_UseSimpleAsComplex)
// ============================================================================
bool ASymbioticHeartBoss::PrepareSymbioticPhysics(USkeletalMesh* InMesh, bool bApply)
{
#if WITH_EDITOR
	if (!InMesh || !InMesh->GetPhysicsAsset())
	{
		return false;
	}
	UPhysicsAsset* Asset = InMesh->GetPhysicsAsset();
	const FReferenceSkeleton& Ref = InMesh->GetRefSkeleton();
	if (!bApply)
	{
		return true;
	}
	if (Ref.FindBoneIndex(TEXT("pelvis")) == INDEX_NONE || Ref.FindBoneIndex(TEXT("heart_core")) == INDEX_NONE)
	{
		return false;
	}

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

	auto AddSphereBody = [&](const TCHAR* BoneName, float RadiusCm, const FVector& CompOffset, bool bNoCollision, bool bForBounds)
	{
		const int32 Idx = Ref.FindBoneIndex(BoneName);
		if (Idx == INDEX_NONE) return;
		const FTransform& BoneT = Frames[Idx];
		auto* Body = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
		Body->BoneName = BoneName;
		Body->CollisionTraceFlag = CTF_UseSimpleAsComplex;
		Body->PhysicsType = PhysType_Default;
		Body->bConsiderForBounds = bForBounds;
		FKSphereElem Sph;
		Sph.Center = BoneT.InverseTransformPosition(BoneT.GetLocation() + CompOffset);
		Sph.Radius = RadiusCm / FMath::Max(0.01f, float(BoneT.GetScale3D().GetAbsMax()));
		Body->AggGeom.SphereElems.Add(Sph);
		Body->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
		Body->DefaultInstance.SetResponseToChannel(ECC_Visibility, bNoCollision ? ECR_Ignore : ECR_Block);
		Body->DefaultInstance.SetResponseToChannel(ECC_WorldDynamic, bNoCollision ? ECR_Ignore : ECR_Block);
		Body->DefaultInstance.SetResponseToChannel(ECC_Pawn, ECR_Ignore);
		Body->DefaultInstance.SetCollisionEnabled(bNoCollision ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryOnly);
		Body->InvalidatePhysicsData();
		Body->CreatePhysicsMeshes();
		Asset->SkeletalBodySetups.Add(Body);
	};

	auto AddCapsuleBody = [&](const TCHAR* StartBone, const TCHAR* EndBone, float RadiusCm)
	{
		const int32 SIdx = Ref.FindBoneIndex(StartBone);
		const int32 EIdx = Ref.FindBoneIndex(EndBone);
		if (SIdx == INDEX_NONE || EIdx == INDEX_NONE) return;
		const FTransform& BoneT = Frames[SIdx];
		const FVector A = BoneT.GetLocation();
		const FVector B = Frames[EIdx].GetLocation();
		const FVector Delta = B - A;
		const float Len = Delta.Size();
		if (Len < 4.f) return;

		auto* Body = NewObject<USkeletalBodySetup>(Asset, NAME_None, RF_Transactional);
		Body->BoneName = StartBone;
		Body->CollisionTraceFlag = CTF_UseSimpleAsComplex;
		Body->PhysicsType = PhysType_Default;
		Body->bConsiderForBounds = true;

		const FVector MidWorld = 0.5f * (A + B);
		const FQuat WorldRot = FRotationMatrix::MakeFromZ(Delta / Len).ToQuat();
		const FTransform LocalT = FTransform(WorldRot, MidWorld).GetRelativeTransform(BoneT);
		const float ScaleInv = 1.f / FMath::Max(0.01f, float(BoneT.GetScale3D().GetAbsMax()));

		FKSphylElem Cap;
		Cap.Center = LocalT.GetLocation();
		Cap.Rotation = LocalT.GetRotation().Rotator();
		Cap.Radius = RadiusCm * ScaleInv;
		Cap.Length = FMath::Max(4.f, Len - RadiusCm * 0.45f) * ScaleInv;
		Body->AggGeom.SphylElems.Add(Cap);
		Body->DefaultInstance.SetCollisionProfileName(TEXT("Ragdoll"));
		Body->DefaultInstance.SetResponseToChannel(ECC_Visibility, ECR_Block);
		Body->DefaultInstance.SetResponseToChannel(ECC_WorldDynamic, ECR_Block);
		Body->DefaultInstance.SetResponseToChannel(ECC_Pawn, ECR_Ignore);
		Body->DefaultInstance.SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		Body->InvalidatePhysicsData();
		Body->CreatePhysicsMeshes();
		Asset->SkeletalBodySetups.Add(Body);
	};

	// Root non-colliding bounds anchor
	AddSphereBody(TEXT("root"), 2.f, FVector::ZeroVector, true, false);
	// Pelvis, dorsal stone torso (-Y = back!), lateral rib shelves & unobstructed front pulsing heart core (+Y = front!)
	// Note: UE FBX import (convert_scene=True) flips Blender -Y front -> UE +Y front (mounted at Yaw=-90 -> Actor +X)!
	AddSphereBody(TEXT("pelvis"),        30.f, FVector(  0.f,  -6.f,   4.f), false, true);
	AddSphereBody(TEXT("spine_01"),      SymbioticBossAssets::Spine01PhysicsRadius, SymbioticBossAssets::Spine01CompOffset, false, true); // Dorsal stone torso (-Y = back, leaves front heart 100% unobstructed!)
	AddSphereBody(TEXT("spine_02"),      SymbioticBossAssets::Spine02PhysicsRadius, SymbioticBossAssets::Spine02CompOffset, false, true); // Dorsal upper spine (-Y = back!)
	AddSphereBody(TEXT("heart_core"),    SymbioticBossAssets::HeartCorePhysicsRadius, SymbioticBossAssets::HeartCoreCompOffset, false, true); // Centered dead-on visual beating heart weakspot (+Y front!)
	AddSphereBody(TEXT("rib_jaw_l"),     20.f, FVector( 20.f,   2.f,   4.f), false, true); // Lateral rib jaw (+X side, never overlaps centerline!)
	AddSphereBody(TEXT("rib_jaw_r"),     20.f, FVector(-20.f,   2.f,   4.f), false, true); // Lateral rib jaw (-X side, never overlaps centerline!)
	AddSphereBody(TEXT("crystal_crown"), 42.f, FVector(  0.f, -12.f,  34.f), false, true); // Dorsal crystal crown (-Y = back!)
	// Left & Right fused miners (torsos, heads & mutated grasping arms!)
	AddSphereBody(TEXT("miner_l_spine"), 22.f, FVector( 14.f,  -4.f,  16.f), false, true);
	AddSphereBody(TEXT("miner_l_head"),  16.f, FVector(  2.f,   2.f,  10.f), false, true);
	AddCapsuleBody(TEXT("miner_l_upperarm"), TEXT("miner_l_forearm"), 13.f);
	AddCapsuleBody(TEXT("miner_l_forearm"),  TEXT("miner_l_hand"),    11.f);
	AddSphereBody(TEXT("miner_r_spine"), 22.f, FVector(-14.f,  -4.f,  16.f), false, true);
	AddSphereBody(TEXT("miner_r_head"),  16.f, FVector( -2.f,   2.f,  10.f), false, true);
	AddCapsuleBody(TEXT("miner_r_upperarm"), TEXT("miner_r_forearm"), 13.f);
	AddCapsuleBody(TEXT("miner_r_forearm"),  TEXT("miner_r_hand"),    11.f);
	// Articulated twin bone legs (thighs, shins, forward-offset clawed feet!)
	AddCapsuleBody(TEXT("thigh_l"), TEXT("calf_l"), 20.f);
	AddCapsuleBody(TEXT("calf_l"),  TEXT("foot_l"), 17.f);
	AddSphereBody(TEXT("foot_l"),   18.f, FVector(0.f, 8.f, -6.f), false, true);
	AddCapsuleBody(TEXT("thigh_r"), TEXT("calf_r"), 20.f);
	AddCapsuleBody(TEXT("calf_r"),  TEXT("foot_r"), 17.f);
	AddSphereBody(TEXT("foot_r"),   18.f, FVector(0.f, 8.f, -6.f), false, true);

	Asset->UpdateBodySetupIndexMap();
	Asset->UpdateBoundsBodiesArray();
	Asset->MarkPackageDirty();
	return true;
#else
	return false;
#endif
}
