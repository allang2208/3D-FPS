#include "MagicCrystalConstructAttacks.h"
#include "../Audio/ColdSteelSpatialAudio.h"

#include "BlueCrystalKnightAttacks.h"
#include "BlueCrystalResearcherAttacks.h"
#include "DemolisherBombProjectile.h"
#include "FPSCombatHealthComponent.h"
#include "MagicCrystalConstructBoss.h"
#include "MonsterCombatComponent.h"
#include "MonsterSpellAim.h"
#include "MonsterTargeting.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Combat/RangedAttackQuery.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/FPSFrostSurfaceMesh.h"
#include "../Skills/FPSIceSpikeVolley.h"
#include "../Skills/FPSIceWall.h"
#include "../Skills/MagicOcclusion.h"
#include "../WorldGeneration/FluidPresentationSubsystem.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Particles/ParticleSystem.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace ConstructV3AttackAssets
{
	const TCHAR* PlaneMeshPath          = TEXT("/Engine/BasicShapes/Plane.Plane");
	const TCHAR* PurpleSigilTexPath     = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Textures/T_Construct_PurpleSigil_2K.T_Construct_PurpleSigil_2K");
	const TCHAR* PurpleSigilMatPath     = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Materials/M_MagicCrystalConstruct_PurpleSigil.M_MagicCrystalConstruct_PurpleSigil");
	const TCHAR* SwordMeshPath             = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Props/SM_MagicCrystalConstruct_Greatsword.SM_MagicCrystalConstruct_Greatsword");
	const TCHAR* SwordFadeMatPath          = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Materials/M_MagicCrystalConstruct_SwordFade.M_MagicCrystalConstruct_SwordFade");
	const TCHAR* BlueScorchMatPath         = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Materials/M_MagicCrystalConstruct_BlueScorch.M_MagicCrystalConstruct_BlueScorch");
	const TCHAR* CrystalDomainFloorMatPath = TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Materials/M_MagicCrystalConstruct_CrystalDomainFloor.M_MagicCrystalConstruct_CrystalDomainFloor");
	const TCHAR* CrystalMatPath            = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Materials/M_BlueCrystalKnight_Crystal.M_BlueCrystalKnight_Crystal");
	const TCHAR* HostRockMatPath           = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_HostRock.M_BlueCrystalSpider_HostRock");
	const TCHAR* SpiderShockwaveMatPath    = TEXT("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/M_BlueCrystalSpider_Shockwave.M_BlueCrystalSpider_Shockwave");
	const TCHAR* ShardMeshPath             = TEXT("/Game/Skills/IceSpike/SM_IceShard.SM_IceShard");
	const TCHAR* DebrisMeshPaths[4]        = {
		TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Props/SM_MagicCrystalConstruct_Debris_01.SM_MagicCrystalConstruct_Debris_01"),
		TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Props/SM_MagicCrystalConstruct_Debris_02.SM_MagicCrystalConstruct_Debris_02"),
		TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Props/SM_MagicCrystalConstruct_Debris_03.SM_MagicCrystalConstruct_Debris_03"),
		TEXT("/Game/Monsters/MineZombies/MagicCrystalConstruct/Props/SM_MagicCrystalConstruct_Debris_04.SM_MagicCrystalConstruct_Debris_04"),
	};
	const TCHAR* SpikeMeshes[3]         = {
		TEXT("/Game/Skills/IceSpike/FrostV2/SM_IceSpike_01.SM_IceSpike_01"),
		TEXT("/Game/Skills/IceSpike/FrostV2/SM_IceSpike_02.SM_IceSpike_02"),
		TEXT("/Game/Skills/IceSpike/FrostV2/SM_IceSpike_03.SM_IceSpike_03"),
	};
	const TCHAR* AzSpireMeshes[4]       = {
		TEXT("/Game/Skills/AbsoluteZero/SM_AZ_GlacierSpire_01.SM_AZ_GlacierSpire_01"),
		TEXT("/Game/Skills/AbsoluteZero/SM_AZ_GlacierSpire_02.SM_AZ_GlacierSpire_02"),
		TEXT("/Game/Skills/AbsoluteZero/SM_AZ_GlacierSpire_03.SM_AZ_GlacierSpire_03"),
		TEXT("/Game/Skills/AbsoluteZero/SM_AZ_IceFangCluster.SM_AZ_IceFangCluster"),
	};
	const TCHAR* ImpactParticlePath     = TEXT("/Game/Skills/IceSpike/P_IceSpikeImpact.P_IceSpikeImpact");
	const TCHAR* IceWallLandingNiagara  = TEXT("/Game/Skills/IceWall/SlamV3/NS_IceWallLanding.NS_IceWallLanding");
	const TCHAR* IceImpactSoundPath     = TEXT("/Game/Skills/IceSpike/S_IceImpact.S_IceImpact");
	const TCHAR* BlizzardLandingSfxPath = TEXT("/Game/Skills/Blizzard/StormV2/S_BlizzardIceLanding.S_BlizzardIceLanding");
	const TCHAR* NeedleFireSfxPath      = TEXT("/Game/Monsters/MineZombies/BlueCrystalResearcher/Audio/S_CrystalResearcher_NeedleFire.S_CrystalResearcher_NeedleFire");
	const TCHAR* VolleyCastSfxPath      = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Audio/S_Anna_CrystalVolleyCast.S_Anna_CrystalVolleyCast");
	const TCHAR* VolleyAttenPath        = TEXT("/Game/Monsters/MineZombies/BlueCrystalKnight/Audio/ATT_Anna_CrystalSpell_3D.ATT_Anna_CrystalSpell_3D");
}

static void ConfigureNonShadowVfxPrim(UPrimitiveComponent* Comp, float CullDist = 6500.f)
{
	if (!Comp) return;
	Comp->SetMobility(EComponentMobility::Movable);
	Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Comp->SetGenerateOverlapEvents(false);
	Comp->SetCanEverAffectNavigation(false);
	Comp->SetCastShadow(false);
	Comp->SetVisibleInRayTracing(false);
	Comp->bAffectDynamicIndirectLighting = false;
	Comp->bAffectDistanceFieldLighting = false;
	Comp->bReceivesDecals = false;
	if (auto* MeshComp = Cast<UMeshComponent>(Comp))
	{
		MeshComp->SetCullDistance(CullDist);
	}
}

// ============================================================================
// 1. AConstructPurpleVolleyArray — 10s Behind-Back Purple Arcane Sigil @ 250ms
// ============================================================================
AConstructPurpleVolleyArray::AConstructPurpleVolleyArray()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(false);
	SetNetCullDistanceSquared(FMath::Square(9500.f));

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	SigilPlane = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("SigilPlane"));
	SigilPlane->SetupAttachment(Root);
	ConfigureNonShadowVfxPrim(SigilPlane, 7200.f);
	SigilPlane->SetTranslucentSortPriority(4);

	// Compliant shadowless purple sigil halo glow (ue5-lighting-workflow: k=7.2, NoShadow, InvExp=0.76, scaled 1.25x)
	constexpr float S = AMagicCrystalConstructBoss::ModelScale;
	SigilGlowLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("SigilGlowLight"));
	SigilGlowLight->SetupAttachment(Root);
	SigilGlowLight->SetUseInverseSquaredFalloff(false);
	SigilGlowLight->SetIntensityUnits(ELightUnits::Unitless);
	SigilGlowLight->SetLightFalloffExponent(7.2f);
	SigilGlowLight->SetAttenuationRadius(440.f * S);
	SigilGlowLight->SetIntensity(0.f);
	SigilGlowLight->SetLightColor(FLinearColor(0.64f, 0.18f, 1.0f, 1.f));
	SigilGlowLight->SetSourceRadius(36.f * S);
	SigilGlowLight->SetSoftSourceRadius(72.f * S);
	SigilGlowLight->SetSpecularScale(0.18f);
	SigilGlowLight->SetInverseExposureBlend(0.76f);
	SigilGlowLight->SetCastShadows(false);
	SigilGlowLight->SetCastVolumetricShadow(false);
	SigilGlowLight->SetVolumetricScatteringIntensity(0.f);
	SigilGlowLight->MaxDrawDistance = 4200.f;
	SigilGlowLight->MaxDistanceFadeRange = 750.f;
}

void AConstructPurpleVolleyArray::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	if (!bIncludeVisuals) return;
	Out.AddUnique(FSoftObjectPath(ConstructV3AttackAssets::PurpleSigilTexPath));
	Out.AddUnique(FSoftObjectPath(ConstructV3AttackAssets::PurpleSigilMatPath));
	Out.AddUnique(FSoftObjectPath(ConstructV3AttackAssets::CrystalMatPath));
	Out.AddUnique(FSoftObjectPath(ConstructV3AttackAssets::SpiderShockwaveMatPath));
	Out.AddUnique(FSoftObjectPath(ConstructV3AttackAssets::ShardMeshPath));
	for (const TCHAR* P : ConstructV3AttackAssets::SpikeMeshes) Out.AddUnique(FSoftObjectPath(P));
	Out.AddUnique(FSoftObjectPath(ConstructV3AttackAssets::ImpactParticlePath));
	Out.AddUnique(FSoftObjectPath(ConstructV3AttackAssets::NeedleFireSfxPath));
	Out.AddUnique(FSoftObjectPath(ConstructV3AttackAssets::IceImpactSoundPath));
	Out.AddUnique(FSoftObjectPath(ConstructV3AttackAssets::VolleyCastSfxPath));
	Out.AddUnique(FSoftObjectPath(ConstructV3AttackAssets::VolleyAttenPath));
}

void AConstructPurpleVolleyArray::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AConstructPurpleVolleyArray, Caster);
	DOREPLIFETIME(AConstructPurpleVolleyArray, TargetActor);
	DOREPLIFETIME(AConstructPurpleVolleyArray, ActiveDuration);
	DOREPLIFETIME(AConstructPurpleVolleyArray, FireInterval);
	DOREPLIFETIME(AConstructPurpleVolleyArray, BoltSpeed);
	DOREPLIFETIME(AConstructPurpleVolleyArray, bCancelled);
}

void AConstructPurpleVolleyArray::ConfigureAndStart(
	APawn* InCaster,
	AActor* InTarget,
	float InDurationSeconds,
	float InFireIntervalSeconds,
	float InDamagePerBolt,
	float InBoltSpeed)
{
	Caster = InCaster;
	CasterController = InCaster ? InCaster->GetController() : nullptr;
	TargetActor = InTarget;
	ActiveDuration = FMath::Clamp(InDurationSeconds, 1.f, 20.f);
	FireInterval = FMath::Clamp(InFireIntervalSeconds, 0.08f, 2.f);
	DamagePerBolt = FMath::Max(1.f, InDamagePerBolt);
	BoltSpeed = FMath::Max(800.f, InBoltSpeed);
	Age = 0.f;
	FireAccum = FireInterval; // Fire first crystal lance immediately as sigil finishes unfolding!
	bCancelled = false;

	if (GetNetMode() != NM_DedicatedServer)
	{
		EnsureVisualAssets();
	}
	UpdateArrayTransform(0.f);
	SetLifeSpan(UnfoldSeconds + ActiveDuration + FadeOutSeconds + 2.8f);
	if (HasAuthority()) ForceNetUpdate();
}

void AConstructPurpleVolleyArray::CancelArray()
{
	if (!bCancelled)
	{
		bCancelled = true;
		if (HasAuthority()) ForceNetUpdate();
	}
}

void AConstructPurpleVolleyArray::BeginPlay()
{
	Super::BeginPlay();
	if (GetNetMode() == NM_DedicatedServer)
	{
		if (SigilPlane) SigilPlane->SetVisibility(false, true);
		if (SigilGlowLight) { SigilGlowLight->SetVisibility(false, true); SigilGlowLight->SetIntensity(0.f); }
	}
	else
	{
		EnsureVisualAssets();
		UpdateArrayTransform(0.f);
	}
}

void AConstructPurpleVolleyArray::EndPlay(const EEndPlayReason::Type Reason)
{
	for (FActiveBolt& B : ActiveBolts)
	{
		CleanupBoltVisual(B);
	}
	ActiveBolts.Reset();
	for (FImpactBurstRing& R : ImpactBurstRings)
	{
		if (UStaticMeshComponent* Comp = R.Mesh.Get())
		{
			Comp->DestroyComponent();
		}
	}
	ImpactBurstRings.Reset();
	Super::EndPlay(Reason);
}

void AConstructPurpleVolleyArray::EnsureVisualAssets()
{
	if (bVisualsInit || GetNetMode() == NM_DedicatedServer) return;
	bVisualsInit = true;

	PlaneMeshAsset = LoadObject<UStaticMesh>(nullptr, ConstructV3AttackAssets::PlaneMeshPath);
	ShardMeshAsset = LoadObject<UStaticMesh>(nullptr, ConstructV3AttackAssets::ShardMeshPath);
	ShockwaveMat   = LoadObject<UMaterialInterface>(nullptr, ConstructV3AttackAssets::SpiderShockwaveMatPath);

	if (SigilPlane)
	{
		if (PlaneMeshAsset)
		{
			SigilPlane->SetStaticMesh(PlaneMeshAsset);
		}
		if (UMaterialInterface* BaseMat = LoadObject<UMaterialInterface>(nullptr, ConstructV3AttackAssets::PurpleSigilMatPath))
		{
			SigilMID = UMaterialInstanceDynamic::Create(BaseMat, this);
			SigilPlane->SetMaterial(0, SigilMID);
			SigilMID->SetScalarParameterValue(TEXT("Progress"), 0.f);
			SigilMID->SetScalarParameterValue(TEXT("Fade"), 0.f);
			SigilMID->SetScalarParameterValue(TEXT("PulseFlash"), 0.f);
		}
		constexpr float S = AMagicCrystalConstructBoss::ModelScale;
		SigilPlane->SetRelativeScale3D(FVector(3.85f * S, 3.85f * S, 1.f)); // 481 cm towering purple astrolabe (1.25x)!
	}

	SpikeMeshVariants.Reset();
	for (int32 I = 0; I < 3; ++I)
	{
		if (UStaticMesh* SM = LoadObject<UStaticMesh>(nullptr, ConstructV3AttackAssets::SpikeMeshes[I]))
		{
			SpikeMeshVariants.Add(SM);
		}
	}
	CrystalMat      = LoadObject<UMaterialInterface>(nullptr, ConstructV3AttackAssets::CrystalMatPath);
	ImpactParticles = LoadObject<UParticleSystem>(nullptr, ConstructV3AttackAssets::ImpactParticlePath);
	FireSound       = LoadObject<USoundBase>(nullptr, ConstructV3AttackAssets::NeedleFireSfxPath);
	FireAttenuation = LoadObject<USoundAttenuation>(nullptr, ConstructV3AttackAssets::VolleyAttenPath);
	ImpactSound     = LoadObject<USoundBase>(nullptr, ConstructV3AttackAssets::IceImpactSoundPath);

	if (USoundBase* CastSfx = LoadObject<USoundBase>(nullptr, ConstructV3AttackAssets::VolleyCastSfxPath))
	{
		UGameplayStatics::PlaySoundAtLocation(this, CastSfx, GetActorLocation(), 0.92f, 0.88f, 0.f, FireAttenuation);
	}
}

void AConstructPurpleVolleyArray::ComputePortalOriginAndBasis(FVector& OutCenter, FVector& OutFwd, FVector& OutRight, FVector& OutUp) const
{
	const APawn* C = Caster.Get();
	const FVector BossLoc = C ? C->GetActorLocation() : GetActorLocation();
	FVector Fwd = C ? C->GetActorForwardVector().GetSafeNormal2D() : GetActorForwardVector().GetSafeNormal2D();
	if (const AActor* T = TargetActor.Get(); IsValid(T))
	{
		const FVector ToT = (T->GetActorLocation() - BossLoc).GetSafeNormal2D();
		if (!ToT.IsNearlyZero()) Fwd = ToT;
	}
	if (Fwd.IsNearlyZero()) Fwd = FVector::ForwardVector;

	OutFwd   = Fwd;
	OutUp    = FVector::UpVector;
	OutRight = FVector::CrossProduct(OutUp, OutFwd).GetSafeNormal();
	// Mount vertically behind the Boss's 12 floating crystal wings (scaled 1.25x)!
	constexpr float S = AMagicCrystalConstructBoss::ModelScale;
	OutCenter = BossLoc - OutFwd * (88.f * S) + FVector(0.f, 0.f, 162.f * S);
}

void AConstructPurpleVolleyArray::UpdateArrayTransform(float DeltaSeconds)
{
	FVector Center, Fwd, Right, Up;
	ComputePortalOriginAndBasis(Center, Fwd, Right, Up);
	SetActorLocation(Center);

	if (GetNetMode() == NM_DedicatedServer) return;

	if (SigilPlane)
	{
		// BasicShapes/Plane normal is local +Z -> MakeFromZX(Fwd, Up) stands the circle upright facing Fwd!
		const FQuat UprightQ = FRotationMatrix::MakeFromZX(Fwd, Up).ToQuat();
		SigilPlane->SetWorldLocationAndRotation(Center, UprightQ);
	}

	const float UnfoldP = FMath::Clamp(Age / UnfoldSeconds, 0.f, 1.f);
	float Fade = FMath::Clamp(Age / 0.28f, 0.f, 1.f);
	if (bCancelled || Age >= UnfoldSeconds + ActiveDuration)
	{
		Fade = FMath::Clamp(1.f - FadeOutAge / FadeOutSeconds, 0.f, 1.f);
	}
	PulseFlash = FMath::Max(0.f, PulseFlash - DeltaSeconds * 5.2f);

	if (SigilMID)
	{
		SigilMID->SetScalarParameterValue(TEXT("Progress"), UnfoldP);
		SigilMID->SetScalarParameterValue(TEXT("Fade"), Fade);
		SigilMID->SetScalarParameterValue(TEXT("PulseFlash"), PulseFlash);
	}
	if (SigilGlowLight)
	{
		SigilGlowLight->SetWorldLocation(Center + Fwd * (25.f * AMagicCrystalConstructBoss::ModelScale));
		SigilGlowLight->SetIntensity((2.4f + 2.2f * PulseFlash) * Fade);
	}
}

void AConstructPurpleVolleyArray::SpawnBoltLocalOrAuthority(uint16 BoltId, const FVector& SpawnPos, const FVector& Dir, bool bIsAuthority, int32 PortalIndex)
{
	FActiveBolt Bolt;
	Bolt.BoltId     = BoltId;
	Bolt.Position   = SpawnPos;
	Bolt.Velocity   = Dir.GetSafeNormal() * BoltSpeed;
	Bolt.Age        = 0.f;
	Bolt.MaxLife    = 2.3f;
	Bolt.bAuthority = bIsAuthority;
	Bolt.bAlive     = true;

	if (GetNetMode() != NM_DedicatedServer && !SpikeMeshVariants.IsEmpty())
	{
		auto* Comp = NewObject<UStaticMeshComponent>(this);
		Comp->SetupAttachment(Root);
		ConfigureNonShadowVfxPrim(Comp, 6000.f);
		Comp->SetStaticMesh(SpikeMeshVariants[PortalIndex % SpikeMeshVariants.Num()]);
		if (CrystalMat) Comp->SetMaterial(0, CrystalMat);
		FRotator Rot = Dir.Rotation();
		Rot.Roll += float(PortalIndex) * 47.f;
		Comp->SetWorldLocationAndRotation(SpawnPos, Rot);
		Comp->SetWorldScale3D(FVector(1.30f, 1.05f, 1.05f) * AMagicCrystalConstructBoss::ModelScale);
		Comp->RegisterComponent();
		Bolt.Visual = Comp;
	}

	ActiveBolts.Add(Bolt);
}

void AConstructPurpleVolleyArray::MulticastFireCrystalBolt_Implementation(uint16 BoltId, FVector_NetQuantize SpawnPos, FVector_NetQuantizeNormal Dir, uint8 PortalIndex)
{
	if (GetNetMode() == NM_DedicatedServer) return;
	EnsureVisualAssets();
	PulseFlash = 1.0f;

	// Dedicated clients spawn visual-only bolts; ListenServer already spawned visual inside Authority bolt!
	if (!HasAuthority())
	{
		SpawnBoltLocalOrAuthority(BoltId, FVector(SpawnPos), FVector(Dir), false, int32(PortalIndex));
	}
	if (FireSound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, FireSound, FVector(SpawnPos), 0.88f, FMath::FRandRange(0.92f, 1.04f), 0.f, FireAttenuation);
	}
}

void AConstructPurpleVolleyArray::EmitBoltShatterLocal(const FVector& Pos, const FVector& Normal, bool bHitTarget)
{
	UWorld* World = GetWorld();
	if (GetNetMode() == NM_DedicatedServer || !World) return;
	EnsureVisualAssets();

	const FVector Norm = Normal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	constexpr float S = AMagicCrystalConstructBoss::ModelScale;

	// 1) High-visibility crystal shatter particle burst oriented along impact normal
	if (ImpactParticles)
	{
		const float ParticleScale = (bHitTarget ? 1.55f : 1.05f) * S;
		UGameplayStatics::SpawnEmitterAtLocation(World, ImpactParticles, Pos, Norm.Rotation(), FVector(ParticleScale), true, EPSCPoolMethod::AutoRelease);
	}

	// 2) 12x 3D tumbling sapphire crystal shards bursting violently outward (`AFPSIceSpikeFragments`, +0 MB VRAM!)
	if (ShardMeshAsset && CrystalMat)
	{
		FActorSpawnParameters SP;
		SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		if (auto* Frags = World->SpawnActor<AFPSIceSpikeFragments>(Pos, FRotator::ZeroRotator, SP))
		{
			Frags->SetActorScale3D(FVector((bHitTarget ? 1.12f : 0.85f) * S));
			Frags->Setup(ShardMeshAsset, CrystalMat, Norm);
			Frags->ForEachComponent<UStaticMeshComponent>(false, [](UStaticMeshComponent* Comp)
			{
				ConfigureNonShadowVfxPrim(Comp, 4800.f);
			});
		}
	}

	// 3) Lightweight expanding sapphire fracture shock-ring facing outward from impact (shadowless, zero extra Actor/Light!)
	if (PlaneMeshAsset && ShockwaveMat && ImpactBurstRings.Num() < 12)
	{
		auto* RingComp = NewObject<UStaticMeshComponent>(this);
		RingComp->SetupAttachment(Root);
		ConfigureNonShadowVfxPrim(RingComp, 5200.f);
		RingComp->SetStaticMesh(PlaneMeshAsset);
		RingComp->SetTranslucentSortPriority(5);
		const FQuat RingRot = FRotationMatrix::MakeFromZ(Norm).ToQuat();
		const float StartS = (bHitTarget ? 0.36f : 0.24f) * S;
		const float EndS   = (bHitTarget ? 1.65f : 1.05f) * S;
		RingComp->SetWorldLocationAndRotation(Pos + Norm * 6.f, RingRot);
		RingComp->SetWorldScale3D(FVector(StartS, StartS, 1.f));
		UMaterialInstanceDynamic* RingMID = RingComp->CreateDynamicMaterialInstance(0, ShockwaveMat);
		if (RingMID)
		{
			RingMID->SetScalarParameterValue(TEXT("Progress"), 0.f);
			RingMID->SetScalarParameterValue(TEXT("Opacity"), bHitTarget ? 1.f : 0.72f);
		}
		RingComp->RegisterComponent();

		FImpactBurstRing Ring;
		Ring.Mesh = RingComp;
		Ring.MID = RingMID;
		Ring.Age = 0.f;
		Ring.Duration = bHitTarget ? 0.24f : 0.18f;
		Ring.StartScale = StartS;
		Ring.EndScale = EndS;
		ImpactBurstRings.Add(Ring);
	}

	// 4) Cold cryo mist splash + crisp spatialized crystal shatter audio
	if (auto* Fluid = World->GetSubsystem<UFluidPresentationSubsystem>())
	{
		Fluid->EmitColdImpact(Pos, Norm);
	}
	if (ImpactSound)
	{
		UGameplayStatics::PlaySoundAtLocation(
			this, ImpactSound, Pos, bHitTarget ? 0.92f : 0.62f, FMath::FRandRange(0.94f, 1.12f), 0.f, FireAttenuation);
	}
}

void AConstructPurpleVolleyArray::MulticastBoltImpact_Implementation(uint16 BoltId, FVector_NetQuantize ImpactPos, FVector_NetQuantizeNormal ImpactNormal, bool bHitTarget)
{
	if (GetNetMode() == NM_DedicatedServer || !GetWorld()) return;

	// Immediately retire matching remote-client visual bolt at the authoritative impact point
	if (!HasAuthority())
	{
		for (int32 I = ActiveBolts.Num() - 1; I >= 0; --I)
		{
			if (ActiveBolts[I].BoltId == BoltId)
			{
				CleanupBoltVisual(ActiveBolts[I]);
				ActiveBolts.RemoveAtSwap(I);
				break;
			}
		}
	}

	EmitBoltShatterLocal(FVector(ImpactPos), FVector(ImpactNormal), bHitTarget);
}

void AConstructPurpleVolleyArray::CleanupBoltVisual(FActiveBolt& Bolt)
{
	if (UStaticMeshComponent* Comp = Bolt.Visual.Get())
	{
		Comp->DestroyComponent();
	}
	Bolt.Visual.Reset();
}

void AConstructPurpleVolleyArray::StepImpactBurstRings(float DeltaSeconds)
{
	for (int32 I = ImpactBurstRings.Num() - 1; I >= 0; --I)
	{
		FImpactBurstRing& R = ImpactBurstRings[I];
		R.Age += DeltaSeconds;
		UStaticMeshComponent* Comp = R.Mesh.Get();
		if (!Comp || R.Age >= R.Duration)
		{
			if (Comp) Comp->DestroyComponent();
			ImpactBurstRings.RemoveAtSwap(I);
			continue;
		}
		const float T = FMath::Clamp(R.Age / FMath::Max(0.05f, R.Duration), 0.f, 1.f);
		const float Ease = 1.f - FMath::Pow(1.f - T, 2.3f);
		const float CurS = FMath::Lerp(R.StartScale, R.EndScale, Ease);
		Comp->SetWorldScale3D(FVector(CurS, CurS, 1.f));
		if (UMaterialInstanceDynamic* MID = R.MID.Get())
		{
			const float Op = (T < 0.55f) ? 1.f : FMath::Clamp(1.f - (T - 0.55f) / 0.45f, 0.f, 1.f);
			MID->SetScalarParameterValue(TEXT("Progress"), T);
			MID->SetScalarParameterValue(TEXT("Opacity"), Op);
		}
	}
}

bool AConstructPurpleVolleyArray::SweepBoltSegment(UWorld* World, const FVector& Start, const FVector& End, float SweepRadius, FHitResult& OutHit) const
{
	if (!World) return false;
	FCollisionQueryParams Query(SCENE_QUERY_STAT(ConstructPurpleVolleyBolt), false, this);
	if (IsValid(Caster.Get())) Query.AddIgnoredActor(Caster.Get());

	// Multi-object sweep (WorldStatic + WorldDynamic + Pawn + PhysicsBody):
	// CRITICAL: Player capsules use UE "Pawn" profile which ignores ECC_Visibility!
	// Sweeping object types guarantees reliable hits on foot players, mounted horses, Allied Anna/Pavel, IceWalls & cover!
	FCollisionObjectQueryParams Objects;
	Objects.AddObjectTypesToQuery(ECC_WorldStatic);
	Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
	Objects.AddObjectTypesToQuery(ECC_Pawn);
	Objects.AddObjectTypesToQuery(ECC_PhysicsBody);

	TArray<FHitResult> Contacts;
	RangedAttackQuery::SweepObjects(World, Caster.Get(), Contacts, Start, End, FQuat::Identity, Objects, FCollisionShape::MakeSphere(SweepRadius), Query);

	bool bFound = false;
	for (const FHitResult& Contact : Contacts)
	{
		const UPrimitiveComponent* Comp = Contact.GetComponent();
		AActor* HitActor = Contact.GetActor();
		if (!Comp || !IsValid(HitActor)) continue;

		AActor* Recipient = MonsterTargeting::DamageRecipient(HitActor);
		const APawn* RecipientPawn = Cast<APawn>(Recipient);
		const APawn* RawPawn = Cast<APawn>(HitActor);

		const bool bOpponentBody = RecipientPawn && MonsterTargeting::IsOpponentPawn(RecipientPawn)
			&& (Comp == HitActor->GetRootComponent());
		const auto* IceWall = Cast<AFPSIceWall>(HitActor);
		const bool bSolidIceWall = IceWall && IceWall->IsSolid();

		if (!bOpponentBody && !bSolidIceWall && Comp->GetCollisionResponseToChannel(ECC_Visibility) != ECR_Block)
			continue;
		// Pass cleanly through fellow hostile monsters or non-root pawn sub-components
		if (RawPawn && !bOpponentBody)
			continue;

		if (!bFound || Contact.Time < OutHit.Time)
		{
			OutHit = Contact;
			bFound = true;
		}
	}
	return bFound;
}

void AConstructPurpleVolleyArray::StepBolts(float DeltaSeconds)
{
	UWorld* World = GetWorld();
	if (!World) return;

	constexpr float BoltSweepRadius = 11.f * AMagicCrystalConstructBoss::ModelScale; // 13.75 cm matching 1.25x bolt girth

	for (int32 I = ActiveBolts.Num() - 1; I >= 0; --I)
	{
		FActiveBolt& B = ActiveBolts[I];
		B.Age += DeltaSeconds;
		if (!B.bAlive || B.Age >= B.MaxLife)
		{
			CleanupBoltVisual(B);
			ActiveBolts.RemoveAtSwap(I);
			continue;
		}

		const FVector Start = B.Position;
		const FVector End   = Start + B.Velocity * DeltaSeconds;

		FHitResult Hit;
		if (SweepBoltSegment(World, Start, End, BoltSweepRadius, Hit))
		{
			const FVector Dir = B.Velocity.GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
			const FVector ImpactPos = Hit.ImpactPoint.IsNearlyZero() ? Start : FVector(Hit.ImpactPoint);
			const FVector ImpactNormal = Hit.ImpactNormal.IsNearlyZero() ? -Dir : FVector(Hit.ImpactNormal).GetSafeNormal();

			if (B.bAuthority && HasAuthority())
			{
				B.bAlive = false;
				AActor* HitActor = Hit.GetActor();
				AActor* Recipient = IsValid(HitActor) ? MonsterTargeting::DamageRecipient(HitActor) : nullptr;
				AActor* Causer = IsValid(Caster.Get()) ? static_cast<AActor*>(Caster.Get()) : static_cast<AActor*>(this);
				bool bHitTarget = false;

				if (auto* Wall = Cast<AFPSIceWall>(Recipient); Wall && Wall->IsSolid())
				{
					bHitTarget = true;
					UGameplayStatics::ApplyPointDamage(
						Wall, DamagePerBolt * 1.35f, Dir, Hit, CasterController.Get(), Causer, UStatusMagicDamage::StaticClass());
				}
				else if (APawn* VictimPawn = Cast<APawn>(Recipient); IsValid(VictimPawn) && MonsterTargeting::IsLivingOpponent(VictimPawn) && VictimPawn->CanBeDamaged())
				{
					bHitTarget = true;
					// Magic Damage (`UStatusMagicDamage`) -> benefits from Magic Def & Skill 2's 3-stack Magic Vulnerability!
					UGameplayStatics::ApplyPointDamage(
						VictimPawn, DamagePerBolt, Dir, Hit, CasterController.Get(), Causer, UStatusMagicDamage::StaticClass());
				}

				MulticastBoltImpact(B.BoltId, ImpactPos, ImpactNormal, bHitTarget);
				CleanupBoltVisual(B);
				ActiveBolts.RemoveAtSwap(I);
				continue;
			}
			else if (!HasAuthority())
			{
				// Remote client visual bolt: stop visually right at impact instead of flying through walls/players
				// while waiting for the authoritative MulticastBoltImpact shatter RPC.
				B.bAlive = false;
				CleanupBoltVisual(B);
				ActiveBolts.RemoveAtSwap(I);
				continue;
			}
		}

		B.Position = End;
		if (UStaticMeshComponent* Comp = B.Visual.Get())
		{
			FRotator Rot = B.Velocity.Rotation();
			Rot.Roll += B.Age * 520.f;
			Comp->SetWorldLocationAndRotation(B.Position, Rot, false, nullptr, ETeleportType::TeleportPhysics);
		}
	}
}

void AConstructPurpleVolleyArray::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Age += DeltaSeconds;

	if (HasAuthority())
	{
		// Auto-cancel if Boss died or vanished
		if (!IsValid(Caster.Get()) || Caster->IsActorBeingDestroyed())
		{
			CancelArray();
		}
		else if (const auto* Cmb = Caster->FindComponentByClass<UMonsterCombatComponent>())
		{
			float HP = 1.f, MaxHP = 1.f;
			FText UnusedName;
			if (Cmb->GetVitals(HP, MaxHP, UnusedName) && HP <= 0.f)
			{
				CancelArray();
			}
		}
	}

	const bool bInFireWindow = !bCancelled && (Age >= UnfoldSeconds) && (Age < UnfoldSeconds + ActiveDuration);
	if (bCancelled || Age >= UnfoldSeconds + ActiveDuration)
	{
		FadeOutAge += DeltaSeconds;
	}

	UpdateArrayTransform(DeltaSeconds);

	if (HasAuthority() && bInFireWindow)
	{
		FireAccum += DeltaSeconds;
		while (FireAccum >= FireInterval)
		{
			FireAccum -= FireInterval;

			FVector Center, Fwd, Right, Up;
			ComputePortalOriginAndBasis(Center, Fwd, Right, Up);

			// Pick one of the 12 amethyst portal medallions around the 1.25x sigil ring (golden-angle non-repetitive order)
			constexpr float S = AMagicCrystalConstructBoss::ModelScale;
			const int32 PortalIdx = (FiredCount * 5) % 12;
			const float Ang = float(PortalIdx) * (TWO_PI / 12.f) + Age * 0.24f;
			const float Rad = ((FiredCount & 1) ? 156.f : 118.f) * S;
			FVector SpawnPos = Center + Right * (FMath::Cos(Ang) * Rad) + Up * (FMath::Sin(Ang) * Rad) + Fwd * (18.f * S);

			// Guard against spawning embedded inside a cave wall when Boss backs up tightly against cavern geometry
			if (const APawn* C = Caster.Get())
			{
				const FVector SafeRef = C->GetActorLocation() + FVector(0.f, 0.f, 120.f * S);
				FHitResult WallCheck;
				FCollisionQueryParams WallQ(SCENE_QUERY_STAT(ConstructPurpleVolleySpawnClear), false, this);
				WallQ.AddIgnoredActor(C);
				if (GetWorld()->LineTraceSingleByChannel(WallCheck, SafeRef, SpawnPos, ECC_WorldStatic, WallQ) && WallCheck.bBlockingHit)
				{
					SpawnPos = WallCheck.ImpactPoint - (SpawnPos - SafeRef).GetSafeNormal() * 24.f;
				}
			}

			// Re-acquire nearest living opponent if current TargetActor died mid-10s volley (MP teammates / Allied Anna)
			APawn* LiveTarget = Cast<APawn>(TargetActor.Get());
			if (!IsValid(LiveTarget) || !MonsterTargeting::IsLivingOpponent(LiveTarget))
			{
				TArray<APawn*> Opps;
				MonsterTargeting::GatherAreaOpponents(GetWorld(), Center, 3000.f, Opps);
				APawn* BestOpp = nullptr;
				float BestDistSq = MAX_flt;
				for (APawn* Opp : Opps)
				{
					if (!IsValid(Opp) || Opp == Caster.Get() || !MonsterTargeting::IsLivingOpponent(Opp)) continue;
					const float D2 = float(FVector::DistSquared(Center, Opp->GetActorLocation()));
					if (D2 < BestDistSq)
					{
						BestDistSq = D2;
						BestOpp = Opp;
					}
				}
				TargetActor = BestOpp;
				LiveTarget = BestOpp;
			}

			// Ballistic intercept lead prediction (`MonsterSpellAim::LaunchAim`, straight flight -> Gravity=0)
			// with wall-clamping and 1.0x/0.5x/0.0x cover fallback!
			FVector AimPt = Center + Fwd * 1200.f;
			if (const APawn* TPawn = Cast<APawn>(TargetActor.Get()); IsValid(TPawn))
			{
				const APawn* Body = MonsterTargeting::ContactBody(TPawn);
				FVector BasePt = Body ? Body->GetActorLocation() : TPawn->GetActorLocation();
				if (Cast<ACharacter>(Body ? Body : TPawn)) BasePt.Z += 18.f;
				AimPt = IsValid(Caster.Get())
					? MonsterSpellAim::LaunchAim(Caster.Get(), TPawn, SpawnPos, BasePt, BoltSpeed, 3200.f, 0.f)
					: BasePt;
			}
			else if (const AActor* T = TargetActor.Get(); IsValid(T))
			{
				AimPt = T->GetActorLocation();
			}
			const FVector Dir = (AimPt - SpawnPos).GetSafeNormal();
			if (!Dir.IsNearlyZero())
			{
				const uint16 BoltId = ++NextBoltId;
				SpawnBoltLocalOrAuthority(BoltId, SpawnPos, Dir, true, PortalIdx);
				MulticastFireCrystalBolt(BoltId, SpawnPos, Dir, uint8(PortalIdx));
			}
			++FiredCount;
		}
	}

	StepBolts(DeltaSeconds);
	if (GetNetMode() != NM_DedicatedServer)
	{
		StepImpactBurstRings(DeltaSeconds);
	}

	if (HasAuthority() && FadeOutAge >= FadeOutSeconds && ActiveBolts.IsEmpty() && ImpactBurstRings.IsEmpty())
	{
		Destroy();
	}
}

// ============================================================================
// 2. AConstructGlacialDomainAttack — Huge Circular Sigil + Absolute-Zero Expanding Cone Forest AOE
// ============================================================================
AConstructGlacialDomainAttack::AConstructGlacialDomainAttack()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(false);
	SetNetCullDistanceSquared(FMath::Square(12000.f));

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	WarningRing = CreateDefaultSubobject<UDynamicMeshComponent>(TEXT("WarningRing"));
	WarningRing->SetupAttachment(Root);
	ConfigureNonShadowVfxPrim(WarningRing, 7500.f);
	WarningRing->SetAbsolute(true, true, true);
}

void AConstructGlacialDomainAttack::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	if (!bIncludeVisuals) return;
	Out.AddUnique(FSoftObjectPath(FrostSurfaceMesh::SigilMaterialPath));
	Out.AddUnique(FSoftObjectPath(FrostSurfaceMesh::SheetMaterialPath));
	Out.AddUnique(FSoftObjectPath(FrostSurfaceMesh::ShockRingMaterialPath));
	Out.AddUnique(FSoftObjectPath(FrostSurfaceMesh::InwardMistPath));
	Out.AddUnique(FSoftObjectPath(FrostSurfaceMesh::BurstWavePath));
	Out.AddUnique(FSoftObjectPath(ConstructV3AttackAssets::CrystalDomainFloorMatPath));
	Out.AddUnique(FSoftObjectPath(ConstructV3AttackAssets::CrystalMatPath));
	for (const TCHAR* P : ConstructV3AttackAssets::AzSpireMeshes) Out.AddUnique(FSoftObjectPath(P));
	Out.AddUnique(FSoftObjectPath(ConstructV3AttackAssets::BlizzardLandingSfxPath));
	Out.AddUnique(FSoftObjectPath(ConstructV3AttackAssets::IceImpactSoundPath));
}

void AConstructGlacialDomainAttack::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AConstructGlacialDomainAttack, Caster);
	DOREPLIFETIME(AConstructGlacialDomainAttack, NetCenter);
	DOREPLIFETIME(AConstructGlacialDomainAttack, NetNormal);
	DOREPLIFETIME(AConstructGlacialDomainAttack, RadiusCM);
	DOREPLIFETIME(AConstructGlacialDomainAttack, WindupSeconds);
	DOREPLIFETIME(AConstructGlacialDomainAttack, ExpandSeconds);
	DOREPLIFETIME(AConstructGlacialDomainAttack, bDetonated);
}

void AConstructGlacialDomainAttack::ConfigureAndStart(
	APawn* InCaster,
	const FVector& InGroundCenter,
	const FVector& InGroundNormal,
	float InRadiusCM,
	float InWindupSeconds,
	float InDamage)
{
	Caster = InCaster;
	CasterController = InCaster ? InCaster->GetController() : nullptr;
	NetCenter = InGroundCenter;
	NetNormal = InGroundNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	RadiusCM = FMath::Clamp(InRadiusCM, 260.f, 1050.f);
	WindupSeconds = FMath::Clamp(InWindupSeconds, 0.5f, 2.5f);
	ExpandSeconds = 0.42f;
	DamageAmount = FMath::Max(1.f, InDamage);
	SetActorLocation(InGroundCenter);

	if (GetNetMode() != NM_DedicatedServer)
	{
		BuildWindupVisuals();
	}
	SetLifeSpan(WindupSeconds + 3.4f);
	if (HasAuthority()) ForceNetUpdate();
}

void AConstructGlacialDomainAttack::BeginPlay()
{
	Super::BeginPlay();
	if (GetNetMode() == NM_DedicatedServer)
	{
		if (WarningRing) WarningRing->SetVisibility(false);
		return;
	}
	if (!NetCenter.IsNearlyZero())
	{
		SetActorLocation(FVector(NetCenter));
		BuildWindupVisuals();
		if (bDetonated) BuildEruptionVisuals();
	}
}

void AConstructGlacialDomainAttack::EndPlay(const EEndPlayReason::Type Reason)
{
	if (InwardMistFX) { InwardMistFX->Deactivate(); InwardMistFX->DestroyComponent(); InwardMistFX = nullptr; }
	if (BurstWaveFX)  { BurstWaveFX->Deactivate();  BurstWaveFX->DestroyComponent();  BurstWaveFX = nullptr; }
	Super::EndPlay(Reason);
}

void AConstructGlacialDomainAttack::BuildWindupVisuals()
{
	if (bWindupBuilt || GetNetMode() == NM_DedicatedServer || !GetWorld()) return;
	bWindupBuilt = true;

	const FVector Center(NetCenter);
	const FVector Norm = FVector(NetNormal).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);

	// 1) Tactical combat ground warning boundary (exact AOE radius!)
	if (WarningRing)
	{
		if (UMaterialInterface* WarnMat = ADemolisherBombProjectile::ResolveWarningZoneMaterial())
		{
			WarningRing->SetMaterial(0, WarnMat);
			ADemolisherBombProjectile::BuildGroundWarningSurface(GetWorld(), this, Center, Norm, false, RadiusCM, WarningRing);
		}
	}

	// 2) Huge circular terrain-conforming Arcane Cryo Magic Circle (reusing original crystal attack's M_AbsoluteZeroSigil!)
	if (UMaterialInterface* SigilMat = LoadObject<UMaterialInterface>(nullptr, FrostSurfaceMesh::SigilMaterialPath))
	{
		WindupSigil = FrostSurfaceMesh::BuildConformingDisc(
			this, Root, Caster.Get(), Center, FVector::ForwardVector,
			RadiusCM * 1.06f, RadiusCM * 1.06f, SigilMat, WindupSigilMID, 40, 8, true, 4.2f);
		ConfigureNonShadowVfxPrim(WindupSigil, 8000.f);
		if (WindupSigilMID)
		{
			WindupSigilMID->SetScalarParameterValue(TEXT("Progress"), 0.f);
			WindupSigilMID->SetScalarParameterValue(TEXT("Fade"), 0.92f);
			WindupSigilMID->SetScalarParameterValue(TEXT("Synergy"), 1.f);
			WindupSigilMID->SetScalarParameterValue(TEXT("ColorSeed"), FMath::Fmod(Center.X * 0.013f + Center.Y * 0.029f, 10.f));
		}
	}

	// 3) Absolute Zero inward-suction cryo mist pulling cold fog across the entire huge circle!
	if (UNiagaraSystem* MistSys = LoadObject<UNiagaraSystem>(nullptr, FrostSurfaceMesh::InwardMistPath))
	{
		InwardMistFX = UNiagaraFunctionLibrary::SpawnSystemAtLocation(
			GetWorld(), MistSys, Center, FRotator::ZeroRotator, FVector::OneVector, false, false);
		if (InwardMistFX)
		{
			InwardMistFX->SetCastShadow(false);
			InwardMistFX->SetVariablePosition(TEXT("User.Center"), Center);
			InwardMistFX->SetVariableFloat(TEXT("User.Progress"), 0.f);
			InwardMistFX->SetVariableFloat(TEXT("User.Strength"), 0.95f);
			InwardMistFX->SetVariableFloat(TEXT("User.Radius"), RadiusCM * 1.08f);
			InwardMistFX->SetVariableFloat(TEXT("User.Synergy"), 1.f);
			InwardMistFX->Activate(true);
		}
	}
}

void AConstructGlacialDomainAttack::BuildEruptionVisuals()
{
	if (bEruptionBuilt || GetNetMode() == NM_DedicatedServer || !GetWorld()) return;
	bEruptionBuilt = true;

	const FVector Center(NetCenter);
	if (WarningRing) WarningRing->SetVisibility(false);
	if (InwardMistFX)
	{
		InwardMistFX->SetVariableFloat(TEXT("User.Strength"), 0.f);
		InwardMistFX->Deactivate();
	}

	LandingSound = LoadObject<USoundBase>(nullptr, ConstructV3AttackAssets::BlizzardLandingSfxPath);
	ShatterSound = LoadObject<USoundBase>(nullptr, ConstructV3AttackAssets::IceImpactSoundPath);
	if (LandingSound)
	{
		ColdSteelSpatialAudio::PlayAtLocation(this, LandingSound, Center + FVector(0.f, 0.f, 45.f), EColdSteelAudioTier::HeavyDefense, 1.15f, 0.90f);
	}
	if (ShatterSound)
	{
		ColdSteelSpatialAudio::PlayAtLocation(this, ShatterSound, Center + FVector(0.f, 0.f, 45.f), EColdSteelAudioTier::HeavyDefense, 0.95f, 0.88f);
	}

	// 1) Terrain-conforming deep royal-sapphire Magic Crystal floor fracture web (replaces pale ice FrostSurfaceSheet!)
	UMaterialInterface* FloorMat = LoadObject<UMaterialInterface>(nullptr, ConstructV3AttackAssets::CrystalDomainFloorMatPath);
	if (!FloorMat) FloorMat = LoadObject<UMaterialInterface>(nullptr, FrostSurfaceMesh::SheetMaterialPath);
	if (FloorMat)
	{
		FrostSheet = FrostSurfaceMesh::BuildConformingDisc(
			this, Root, Caster.Get(), Center, FVector::ForwardVector,
			RadiusCM, RadiusCM, FloorMat, FrostSheetMID, 36, 8, true, 4.0f);
		ConfigureNonShadowVfxPrim(FrostSheet, 8000.f);
		if (FrostSheetMID)
		{
			FrostSheetMID->SetScalarParameterValue(TEXT("Fade"), 1.f);
			FrostSheetMID->SetScalarParameterValue(TEXT("RevealRadius"), 0.08f);
			FrostSheetMID->SetScalarParameterValue(TEXT("EmissiveBoost"), 1.65f);
		}
	}

	// 2) 360-deg expanding sapphire shockwave ring
	if (UMaterialInterface* ShockMat = LoadObject<UMaterialInterface>(nullptr, FrostSurfaceMesh::ShockRingMaterialPath))
	{
		ShockRing = FrostSurfaceMesh::BuildShockRing(this, Root, Center + FVector(0.f, 0.f, 5.f), ShockMat, ShockRingMID, 52);
		ConfigureNonShadowVfxPrim(ShockRing, 8000.f);
		if (ShockRingMID)
		{
			ShockRingMID->SetScalarParameterValue(TEXT("WaveProgress"), 0.f);
			ShockRingMID->SetScalarParameterValue(TEXT("Fade"), 1.f);
			ShockRingMID->SetScalarParameterValue(TEXT("Intensity"), 2.4f);
		}
	}

	// 3) 360-deg outward billowing cold burst wave
	if (UNiagaraSystem* BurstSys = LoadObject<UNiagaraSystem>(nullptr, FrostSurfaceMesh::BurstWavePath))
	{
		BurstWaveFX = UNiagaraFunctionLibrary::SpawnSystemAtLocation(
			GetWorld(), BurstSys, Center + FVector(0.f, 0.f, 18.f), FRotator::ZeroRotator, FVector::OneVector, false, false);
		if (BurstWaveFX)
		{
			BurstWaveFX->SetCastShadow(false);
			BurstWaveFX->SetVariableFloat(TEXT("User.Radius"), RadiusCM);
			BurstWaveFX->Activate(true);
		}
	}

	// 4) V4: Expanding Magic Crystal cone forest skinned with approved M_BlueCrystalKnight_Crystal (ZERO pale ice!)
	UMaterialInterface* SpireMat = LoadObject<UMaterialInterface>(nullptr, ConstructV3AttackAssets::CrystalMatPath);
	if (!SpireMat) SpireMat = LoadObject<UMaterialInterface>(nullptr, FrostSurfaceMesh::SpireMaterialPath);
	if (SpireMat)
	{
		SpireMID = UMaterialInstanceDynamic::Create(SpireMat, this);
		if (SpireMID)
		{
			SpireMID->SetScalarParameterValue(TEXT("GlowBoost"), 2.65f);
		}
	}

	SpikeISMs.Reset();
	for (int32 B = 0; B < 4; ++B)
	{
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, ConstructV3AttackAssets::AzSpireMeshes[B]);
		if (!Mesh) continue;
		auto* ISM = NewObject<UInstancedStaticMeshComponent>(this);
		AddInstanceComponent(ISM);
		ISM->SetupAttachment(Root);
		ConfigureNonShadowVfxPrim(ISM, 8500.f);
		ISM->SetStaticMesh(Mesh);
		if (SpireMID) ISM->SetMaterial(0, SpireMID);
		ISM->RegisterComponent();
		SpikeISMs.Add(ISM);
	}

	if (SpikeISMs.IsEmpty()) return;

	const int32 Seed = int32(FMath::RoundToInt(Center.X * 13.f + Center.Y * 31.f)) ^ 0x6C2A9B;
	FRandomStream Rng(Seed);
	FCollisionQueryParams Query(SCENE_QUERY_STAT(ConstructGlacialCone), false, this);
	if (IsValid(Caster.Get())) Query.AddIgnoredActor(Caster.Get());

	const int32 HeroBuckets = FMath::Min(3, SpikeISMs.Num());
	const int32 FangBucket  = (SpikeISMs.Num() >= 4) ? 3 : (SpikeISMs.Num() - 1);
	const float BaseAngle   = Rng.FRandRange(0.f, TWO_PI);
	const float SpireScale  = FMath::Max(1.f, RadiusCM / 560.f);

	auto PlaceSpire = [&](float RadialFrac, float AngleRad, float HeightM, float WidthM, float TiltOutDeg, int32 Bucket, bool bHero)
	{
		const float Dist = RadiusCM * FMath::Clamp(RadialFrac, 0.12f, 0.97f);
		FVector Sample(Center.X + FMath::Cos(AngleRad) * Dist, Center.Y + FMath::Sin(AngleRad) * Dist, Center.Z);
		FHitResult WallHit;
		if (MagicOcclusion::TraceBlocker(GetWorld(), Center + FVector(0.f, 0.f, 75.f), Sample + FVector(0.f, 0.f, 75.f), Query, WallHit))
			return;
		FHitResult FloorHit;
		if (!GetWorld()->LineTraceSingleByChannel(FloorHit, Sample + FVector(0.f, 0.f, 220.f), Sample - FVector(0.f, 0.f, 320.f), ECC_Visibility, Query))
			return;
		Sample = FloorHit.ImpactPoint;
		const FVector Nrm = FloorHit.ImpactNormal.IsNearlyZero() ? FVector::UpVector : FloorHit.ImpactNormal.GetSafeNormal();
		const FVector Up = FMath::Lerp(FVector::UpVector, Nrm, 0.35f).GetSafeNormal();
		const FVector Radial(FMath::Cos(AngleRad), FMath::Sin(AngleRad), 0.f);
		const FVector Tangent = FVector::CrossProduct(Up, Radial).GetSafeNormal(UE_SMALL_NUMBER, FVector::RightVector);
		const FQuat Rot = (FQuat(Tangent, FMath::DegreesToRadians(TiltOutDeg))
			* FQuat(Up, FMath::DegreesToRadians(Rng.FRandRange(0.f, 360.f)))
			* FQuat::FindBetweenNormals(FVector::UpVector, Up)).GetNormalized();

		FRadialConeSpire S;
		S.BasePos = Sample - Nrm * (6.f + WidthM * SpireScale * 3.f);
		S.Rotation = Rot;
		S.FullScale = FVector(WidthM, WidthM * Rng.FRandRange(0.90f, 1.12f), HeightM) * SpireScale;
		S.TriggerRadius = FMath::Max(48.f * SpireScale, Dist);
		S.RiseSeconds = Rng.FRandRange(0.085f, 0.13f);
		S.HoldSeconds = 1.28f + Rng.FRandRange(-0.10f, 0.18f);
		S.MeshBucket = FMath::Clamp(Bucket, 0, SpikeISMs.Num() - 1);
		S.InstanceIndex = SpikeISMs[S.MeshBucket]->AddInstance(FTransform(S.Rotation, S.BasePos, FVector(0.001f)), true);
		RadialSpires.Add(S);
	};

	// Tier 0: Inner crater ring (14 low outward-tilted crystal fangs, 14..32% R)
	for (int32 I = 0; I < 14; ++I)
	{
		const float A = BaseAngle + (TWO_PI * float(I) / 14.f) + Rng.FRandRange(-0.15f, 0.15f);
		PlaceSpire(Rng.FRandRange(0.14f, 0.32f), A, Rng.FRandRange(0.65f, 1.18f), Rng.FRandRange(0.85f, 1.22f), Rng.FRandRange(42.f, 58.f), FangBucket, false);
	}
	// Tier 1: Mid radiating glacier rays (8 rays x 3 spires = 24 mid spires, 36..70% R)
	for (int32 Ray = 0; Ray < 8; ++Ray)
	{
		const float RayA = BaseAngle + (TWO_PI * float(Ray) / 8.f) + Rng.FRandRange(-0.10f, 0.10f);
		PlaceSpire(Rng.FRandRange(0.36f, 0.50f), RayA, Rng.FRandRange(1.55f, 2.25f), Rng.FRandRange(1.05f, 1.45f), Rng.FRandRange(22.f, 34.f), Rng.RandRange(0, HeroBuckets - 1), true);
		PlaceSpire(Rng.FRandRange(0.54f, 0.69f), RayA + Rng.FRandRange(-0.12f, 0.12f), Rng.FRandRange(1.95f, 2.75f), Rng.FRandRange(1.25f, 1.65f), Rng.FRandRange(18.f, 30.f), Rng.RandRange(0, HeroBuckets - 1), true);
		PlaceSpire(Rng.FRandRange(0.45f, 0.64f), RayA + 0.24f, Rng.FRandRange(0.95f, 1.45f), Rng.FRandRange(0.90f, 1.20f), Rng.FRandRange(35.f, 48.f), FangBucket, false);
	}
	// Tier 2: Outer monumental crystal crown ring (26 towering monolith cones ringing 73..96% R!)
	for (int32 I = 0; I < 26; ++I)
	{
		const float A = BaseAngle + (TWO_PI * float(I) / 26.f) + Rng.FRandRange(-0.08f, 0.08f);
		const float Frac = (I & 1) ? Rng.FRandRange(0.73f, 0.84f) : Rng.FRandRange(0.84f, 0.96f);
		const float H = Rng.FRandRange(2.45f, 3.65f);
		PlaceSpire(Frac, A, H, H * Rng.FRandRange(0.52f, 0.68f), Rng.FRandRange(11.f, 23.f), Rng.RandRange(0, HeroBuckets - 1), true);
		if ((I % 2) == 0)
		{
			PlaceSpire(Frac - 0.04f, A + 0.11f, H * 0.48f, H * 0.38f, Rng.FRandRange(28.f, 44.f), FangBucket, false);
		}
	}
}

void AConstructGlacialDomainAttack::UpdateEruptionVisuals(float DeltaSeconds, float CurEruptAge, float CurrRadius)
{
	if (GetNetMode() == NM_DedicatedServer) return;

	const float WaveFrac = FMath::Clamp(CurEruptAge / FMath::Max(0.08f, ExpandSeconds), 0.f, 1.f);
	const float LateFade = FMath::Clamp(1.f - FMath::Max(0.f, CurEruptAge - 1.95f) / 0.95f, 0.f, 1.f);

	if (WindupSigilMID)
	{
		const float SigilFade = FMath::Clamp(1.f - CurEruptAge / 0.55f, 0.f, 1.f);
		WindupSigilMID->SetScalarParameterValue(TEXT("Fade"), SigilFade * 0.92f);
	}
	if (FrostSheetMID)
	{
		FrostSheetMID->SetScalarParameterValue(TEXT("RevealRadius"), FMath::Lerp(0.08f, 1.08f, WaveFrac));
		FrostSheetMID->SetScalarParameterValue(TEXT("EmissiveBoost"), FMath::Lerp(1.45f, 0.16f, FMath::Clamp(CurEruptAge / 0.85f, 0.f, 1.f)));
		FrostSheetMID->SetScalarParameterValue(TEXT("Fade"), LateFade);
	}
	if (ShockRing && ShockRingMID)
	{
		const float RingR = FMath::Max(45.f, CurrRadius);
		const float S = RingR / 100.f;
		const float ZScale = FMath::Max(1.f, RadiusCM / 560.f);
		ShockRing->SetWorldScale3D(FVector(S, S, FMath::Lerp(1.1f, 0.45f, WaveFrac) * ZScale));
		ShockRingMID->SetScalarParameterValue(TEXT("WaveProgress"), WaveFrac);
		ShockRingMID->SetScalarParameterValue(TEXT("Fade"), FMath::Clamp(1.f - CurEruptAge / 0.65f, 0.f, 1.f));
	}
	if (SpireMID)
	{
		const float EruptBoost = FMath::Lerp(2.75f, 1.35f, FMath::Clamp(CurEruptAge / 0.72f, 0.f, 1.f));
		const float CollapseSurge = 1.15f * FMath::Clamp((CurEruptAge - 1.35f) / 0.45f, 0.f, 1.f);
		SpireMID->SetScalarParameterValue(TEXT("GlowBoost"), EruptBoost + CollapseSurge);
	}

	bool bAnyDirty = false;
	for (FRadialConeSpire& S : RadialSpires)
	{
		if (S.bCollapsed) continue;
		if (!S.bSpawned)
		{
			if (CurrRadius < S.TriggerRadius) continue;
			S.bSpawned = true;
			S.Age = 0.f;
		}
		else
		{
			S.Age += DeltaSeconds;
		}

		const float RiseEnd = FMath::Max(0.05f, S.RiseSeconds);
		const float HoldEnd = RiseEnd + S.HoldSeconds;
		const float CollapseEnd = HoldEnd + 0.20f;
		FVector Scale = S.FullScale;
		if (S.Age < RiseEnd)
		{
			const float U = S.Age / RiseEnd;
			const float Overshoot = 1.f + 0.14f * FMath::Sin(U * PI);
			const float Ease = 1.f - FMath::Pow(1.f - U, 3.f);
			Scale = FVector(S.FullScale.X * FMath::Lerp(0.35f, 1.f, Ease), S.FullScale.Y * FMath::Lerp(0.35f, 1.f, Ease), S.FullScale.Z * Ease * Overshoot);
		}
		else if (S.Age < HoldEnd)
		{
			if (S.bHoldSettled) continue;
			S.bHoldSettled = true;
		}
		else if (S.Age < CollapseEnd)
		{
			const float C = (S.Age - HoldEnd) / 0.20f;
			Scale = S.FullScale * FMath::Max(0.001f, 1.f - C * C);
		}
		else
		{
			S.bCollapsed = true;
			Scale = FVector::ZeroVector;
		}

		if (SpikeISMs.IsValidIndex(S.MeshBucket) && S.InstanceIndex != INDEX_NONE)
		{
			SpikeISMs[S.MeshBucket]->UpdateInstanceTransform(S.InstanceIndex, FTransform(S.Rotation, S.BasePos, Scale), true, false, true);
			bAnyDirty = true;
		}
	}
	if (bAnyDirty)
	{
		for (UInstancedStaticMeshComponent* ISM : SpikeISMs) if (ISM) ISM->MarkRenderStateDirty();
	}
}

void AConstructGlacialDomainAttack::StepWaveAuthority(float PrevRadius, float CurrRadius)
{
	if (!HasAuthority() || !GetWorld()) return;

	const FVector Center(NetCenter);
	const FVector Norm = FVector(NetNormal).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	AActor* Causer = IsValid(Caster.Get()) ? static_cast<AActor*>(Caster.Get()) : static_cast<AActor*>(this);
	const float DomainScale = FMath::Max(1.f, RadiusCM / 560.f);

	// 1) Shatter overlapping player IceWalls as wave sweeps across them
	{
		TArray<FOverlapResult> WallOvs;
		FCollisionQueryParams WallQuery(SCENE_QUERY_STAT(ConstructGlacialWalls), false, this);
		FCollisionObjectQueryParams WallObj;
		WallObj.AddObjectTypesToQuery(ECC_WorldDynamic);
		WallObj.AddObjectTypesToQuery(ECC_WorldStatic);
		if (GetWorld()->OverlapMultiByObjectType(WallOvs, Center + FVector(0.f, 0.f, 70.f), FQuat::Identity, WallObj, FCollisionShape::MakeSphere(CurrRadius + 40.f * DomainScale), WallQuery))
		{
			for (const FOverlapResult& Ov : WallOvs)
			{
				if (auto* Wall = Cast<AFPSIceWall>(Ov.GetActor()); Wall && Wall->IsSolid() && !HitTargets.Contains(Wall))
				{
					HitTargets.Add(Wall);
					const FVector Push = (Wall->GetActorLocation() - Center).GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
					FHitResult Hit(Wall, Cast<UPrimitiveComponent>(Wall->GetRootComponent()), Wall->GetActorLocation(), -Push);
					UGameplayStatics::ApplyPointDamage(Wall, DamageAmount * 1.4f, Push, Hit, CasterController.Get(), Causer, UStatusMagicDamage::StaticClass());
				}
			}
		}
	}

	// 2) Hostile-only expanding wave AOE Magic Damage + 5s Slow + 3 stacks Magic Vulnerability!
	TArray<APawn*> Opponents;
	MonsterTargeting::GatherAreaOpponents(GetWorld(), Center, CurrRadius + 85.f * DomainScale, Opponents);

	FCollisionQueryParams OcclQuery(SCENE_QUERY_STAT(ConstructGlacialOccl), false, this);
	if (IsValid(Caster.Get())) OcclQuery.AddIgnoredActor(Caster.Get());
	for (APawn* Opp : Opponents) if (IsValid(Opp)) OcclQuery.AddIgnoredActor(Opp);

	for (APawn* Candidate : Opponents)
	{
		if (!IsValid(Candidate) || Candidate == Caster.Get() || HitTargets.Contains(Candidate) || !Candidate->CanBeDamaged()) continue;
		if (!MonsterTargeting::IsLivingOpponent(Candidate)) continue;

		const APawn* Body = MonsterTargeting::ContactBody(Candidate);
		float BodyR = 0.f, BodyHalfH = 0.f;
		if (Body) Body->GetSimpleCollisionCylinder(BodyR, BodyHalfH);
		const FVector BodyLoc = Body ? Body->GetActorLocation() : Candidate->GetActorLocation();
		const FVector FeetLoc = BodyLoc - FVector(0.f, 0.f, BodyHalfH);
		if (FMath::Abs(FeetLoc.Z - Center.Z) > 220.f * DomainScale) continue;

		const float Dist2D = FMath::Max(0.f, FVector::Dist2D(BodyLoc, Center) - BodyR);
		if (Dist2D > CurrRadius) continue;

		const FVector ContactPt = FeetLoc + FVector(0.f, 0.f, 55.f);
		FHitResult BlockHit;
		if (MagicOcclusion::TraceBlocker(GetWorld(), Center + Norm * 45.f, ContactPt, OcclQuery, BlockHit, Causer))
			continue;

		HitTargets.Add(Candidate);

		FVector PushDir = (BodyLoc - Center).GetSafeNormal2D();
		if (PushDir.IsNearlyZero()) PushDir = FVector::ForwardVector;

		const auto* Vitals = Candidate->FindComponentByClass<UFPSCombatHealthComponent>();
		const float HPBefore = Vitals ? Vitals->Health : 0.f;
		FHitResult Hit(Candidate, Cast<UPrimitiveComponent>(Candidate->GetRootComponent()), ContactPt, -PushDir);
		Hit.TraceStart = Center + Norm * 45.f;
		Hit.TraceEnd = ContactPt;

		const float Applied = UGameplayStatics::ApplyPointDamage(
			Candidate, DamageAmount, PushDir, Hit, CasterController.Get(), Causer, UStatusMagicDamage::StaticClass());
		const bool bLanded = Vitals ? (!Vitals->IsDead() && Vitals->Health < HPBefore) : (Applied > 0.f);
		if (IsValid(Candidate) && bLanded && !MonsterTargeting::IsDownedArtisan(Candidate))
		{
			if (auto* VC = Cast<ACharacter>(Candidate))
			{
				VC->LaunchCharacter(PushDir * 240.f + FVector(0.f, 0.f, 210.f), false, false);
			}
			if (auto* Status = UCombatStatusFormula::GetOrAdd(Candidate))
			{
				// User spec: 5s Slow + 3 stacks Magic Vulnerability!
				Status->AddSlow(5.0f, 0.40f);
				Status->AddMagicVulnerability(3);
			}
		}
	}
}

void AConstructGlacialDomainAttack::OnRep_Detonated()
{
	if (bDetonated)
	{
		EruptAge = 0.f;
		BuildEruptionVisuals();
	}
}

void AConstructGlacialDomainAttack::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Age += DeltaSeconds;

	if (!bDetonated)
	{
		const float P = FMath::Clamp(Age / FMath::Max(0.1f, WindupSeconds), 0.f, 1.f);
		if (GetNetMode() != NM_DedicatedServer)
		{
			// Remote client late-bunch safety: build windup sigil/ring/mist once NetCenter arrives if missed in BeginPlay.
			if (!bWindupBuilt && !NetCenter.IsNearlyZero())
			{
				SetActorLocation(FVector(NetCenter));
				BuildWindupVisuals();
			}
			if (WarningRing && WarningRing->IsVisible())
			{
				ADemolisherBombProjectile::UpdateGroundWarningMaterial(WarningRing, P, P > 0.72f ? 1.f : 0.f, RadiusCM);
			}
			if (WindupSigilMID)
			{
				WindupSigilMID->SetScalarParameterValue(TEXT("Progress"), P);
				WindupSigilMID->SetScalarParameterValue(TEXT("Fade"), 0.85f + 0.15f * P);
			}
			if (InwardMistFX)
			{
				InwardMistFX->SetVariableFloat(TEXT("User.Progress"), P);
				InwardMistFX->SetVariableFloat(TEXT("User.Strength"), 0.75f + 0.65f * P);
			}
		}

		if (HasAuthority() && Age >= WindupSeconds)
		{
			bDetonated = true;
			EruptAge = 0.f;
			PrevWaveRadius = 0.f;
			ForceNetUpdate();
			if (GetNetMode() != NM_DedicatedServer) BuildEruptionVisuals();
			const float FirstR = FMath::Min(RadiusCM, 150.f * FMath::Max(1.f, RadiusCM / 560.f));
			StepWaveAuthority(0.f, FirstR);
			PrevWaveRadius = FirstR;
		}
		return;
	}

	EruptAge += DeltaSeconds;
	const float CurrRadius = RadiusCM * FMath::Clamp(EruptAge / FMath::Max(0.08f, ExpandSeconds), 0.f, 1.f);
	if (HasAuthority() && PrevWaveRadius < RadiusCM)
	{
		StepWaveAuthority(PrevWaveRadius, CurrRadius);
		PrevWaveRadius = CurrRadius;
	}
	if (GetNetMode() != NM_DedicatedServer)
	{
		UpdateEruptionVisuals(DeltaSeconds, EruptAge, CurrRadius);
	}
	if (HasAuthority() && EruptAge >= 3.10f)
	{
		Destroy();
	}
}

// ============================================================================
// 3. AConstructCrystalGreatswordAttack — V4 Colossal 3x Boss-Overhead Cleave
//    (Lead-Predicted, Non-Linear Slow Raise -> Explosive Cleave, Ground Shatter + Blue Scorch!)
// ============================================================================
AConstructCrystalGreatswordAttack::AConstructCrystalGreatswordAttack()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(false);
	SetNetCullDistanceSquared(FMath::Square(11500.f));

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	SwordMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("SwordMesh"));
	SwordMesh->SetupAttachment(Root);
	ConfigureNonShadowVfxPrim(SwordMesh, 9500.f);
	SwordMesh->SetRelativeScale3D(FVector(SwordScale));

	TrailGhostA = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("TrailGhostA"));
	TrailGhostA->SetupAttachment(Root);
	ConfigureNonShadowVfxPrim(TrailGhostA, 7800.f);
	TrailGhostA->SetRelativeScale3D(FVector(SwordScale));
	TrailGhostA->SetVisibility(false);

	TrailGhostB = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("TrailGhostB"));
	TrailGhostB->SetupAttachment(Root);
	ConfigureNonShadowVfxPrim(TrailGhostB, 7800.f);
	TrailGhostB->SetRelativeScale3D(FVector(SwordScale));
	TrailGhostB->SetVisibility(false);

	// Shadowless compliant sapphire scorch afterglow light (ue5-lighting-workflow: k=7.2, NoShadow, InvExp=0.76, scaled 1.25x)
	ScorchGlowLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("ScorchGlowLight"));
	ScorchGlowLight->SetupAttachment(Root);
	ScorchGlowLight->SetUseInverseSquaredFalloff(false);
	ScorchGlowLight->SetIntensityUnits(ELightUnits::Unitless);
	ScorchGlowLight->SetLightFalloffExponent(7.2f);
	ScorchGlowLight->SetAttenuationRadius(480.f * AttackScale);
	ScorchGlowLight->SetIntensity(0.f);
	ScorchGlowLight->SetLightColor(FLinearColor(0.18f, 0.62f, 1.0f, 1.f));
	ScorchGlowLight->SetSourceRadius(36.f * AttackScale);
	ScorchGlowLight->SetSoftSourceRadius(72.f * AttackScale);
	ScorchGlowLight->SetSpecularScale(0.22f);
	ScorchGlowLight->SetInverseExposureBlend(0.76f);
	ScorchGlowLight->SetCastShadows(false);
	ScorchGlowLight->SetCastVolumetricShadow(false);
	ScorchGlowLight->SetVolumetricScatteringIntensity(0.f);
	ScorchGlowLight->MaxDrawDistance = 4600.f;
	ScorchGlowLight->MaxDistanceFadeRange = 750.f;
	ScorchGlowLight->SetVisibility(false);
}

void AConstructCrystalGreatswordAttack::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	if (!bIncludeVisuals) return;
	Out.AddUnique(FSoftObjectPath(ConstructV3AttackAssets::SwordMeshPath));
	Out.AddUnique(FSoftObjectPath(ConstructV3AttackAssets::SwordFadeMatPath));
	Out.AddUnique(FSoftObjectPath(ConstructV3AttackAssets::BlueScorchMatPath));
	Out.AddUnique(FSoftObjectPath(ConstructV3AttackAssets::CrystalMatPath));
	Out.AddUnique(FSoftObjectPath(ConstructV3AttackAssets::HostRockMatPath));
	for (const TCHAR* DP : ConstructV3AttackAssets::DebrisMeshPaths) Out.AddUnique(FSoftObjectPath(DP));
	Out.AddUnique(FSoftObjectPath(FrostSurfaceMesh::InwardMistPath));
	Out.AddUnique(FSoftObjectPath(ConstructV3AttackAssets::IceWallLandingNiagara));
	Out.AddUnique(FSoftObjectPath(ConstructV3AttackAssets::ImpactParticlePath));
	Out.AddUnique(FSoftObjectPath(ConstructV3AttackAssets::VolleyCastSfxPath));
	Out.AddUnique(FSoftObjectPath(ConstructV3AttackAssets::BlizzardLandingSfxPath));
	Out.AddUnique(FSoftObjectPath(ConstructV3AttackAssets::IceImpactSoundPath));
}

void AConstructCrystalGreatswordAttack::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AConstructCrystalGreatswordAttack, Caster);
	DOREPLIFETIME(AConstructCrystalGreatswordAttack, NetBossOrigin);
	DOREPLIFETIME(AConstructCrystalGreatswordAttack, NetImpactPoint);
	DOREPLIFETIME(AConstructCrystalGreatswordAttack, NetGroundNormal);
	DOREPLIFETIME(AConstructCrystalGreatswordAttack, NetCleaveForward);
	DOREPLIFETIME(AConstructCrystalGreatswordAttack, bImpactExecuted);
}

void AConstructCrystalGreatswordAttack::ConfigureAndStart(
	APawn* InCaster,
	const FVector& InBossGroundOrigin,
	const FVector& InGroundImpactPoint,
	const FVector& InGroundNormal,
	const FVector& InCleaveForward,
	float InPhysicalDamage)
{
	Caster = InCaster;
	CasterController = InCaster ? InCaster->GetController() : nullptr;
	NetBossOrigin = InBossGroundOrigin;
	NetImpactPoint = InGroundImpactPoint;
	NetGroundNormal = InGroundNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	FVector Fwd = InCleaveForward.GetSafeNormal2D();
	if (Fwd.IsNearlyZero()) Fwd = FVector::ForwardVector;
	NetCleaveForward = Fwd;
	PhysicalDamage = FMath::Max(1.f, InPhysicalDamage);
	Age = 0.f;
	bImpactExecuted = false;
	SetActorLocation(InBossGroundOrigin);

	if (GetNetMode() != NM_DedicatedServer)
	{
		EnsureVisualsBuilt();
		UpdateSwordKinematics(0.f);
	}
	SetLifeSpan(TotalLifetime + 0.4f);
	if (HasAuthority()) ForceNetUpdate();
}

void AConstructCrystalGreatswordAttack::BeginPlay()
{
	Super::BeginPlay();
	if (GetNetMode() == NM_DedicatedServer)
	{
		if (SwordMesh) SwordMesh->SetVisibility(false);
		if (TrailGhostA) TrailGhostA->SetVisibility(false);
		if (TrailGhostB) TrailGhostB->SetVisibility(false);
		if (ScorchGlowLight) { ScorchGlowLight->SetIntensity(0.f); ScorchGlowLight->SetVisibility(false); }
		return;
	}
	if (!NetBossOrigin.IsNearlyZero() || !NetImpactPoint.IsNearlyZero())
	{
		SetActorLocation(NetBossOrigin.IsNearlyZero() ? FVector(NetImpactPoint) : FVector(NetBossOrigin));
		EnsureVisualsBuilt();
		UpdateSwordKinematics(0.f);
		if (bImpactExecuted) PlayImpactBurstLocal();
	}
}

void AConstructCrystalGreatswordAttack::EndPlay(const EEndPlayReason::Type Reason)
{
	if (SummonMistFX)
	{
		SummonMistFX->Deactivate();
		SummonMistFX->DestroyComponent();
		SummonMistFX = nullptr;
	}
	Super::EndPlay(Reason);
}

void AConstructCrystalGreatswordAttack::EnsureVisualsBuilt()
{
	if (bVisualsBuilt || GetNetMode() == NM_DedicatedServer || !GetWorld()) return;
	bVisualsBuilt = true;

	UStaticMesh* GreatswordSM = LoadObject<UStaticMesh>(nullptr, ConstructV3AttackAssets::SwordMeshPath);
	SolidRockMat        = LoadObject<UMaterialInterface>(nullptr, ConstructV3AttackAssets::HostRockMatPath);
	SolidCrystalMat     = LoadObject<UMaterialInterface>(nullptr, ConstructV3AttackAssets::CrystalMatPath);
	SlamNiagaraAsset    = LoadObject<UNiagaraSystem>(nullptr, ConstructV3AttackAssets::IceWallLandingNiagara);
	ImpactParticleAsset = LoadObject<UParticleSystem>(nullptr, ConstructV3AttackAssets::ImpactParticlePath);
	SummonSound         = LoadObject<USoundBase>(nullptr, ConstructV3AttackAssets::VolleyCastSfxPath);
	SlamSound           = LoadObject<USoundBase>(nullptr, ConstructV3AttackAssets::BlizzardLandingSfxPath);
	ShatterSound        = LoadObject<USoundBase>(nullptr, ConstructV3AttackAssets::IceImpactSoundPath);

	DebrisMeshes.Reset();
	for (const TCHAR* DP : ConstructV3AttackAssets::DebrisMeshPaths)
	{
		if (UStaticMesh* DM = LoadObject<UStaticMesh>(nullptr, DP))
		{
			DebrisMeshes.Add(DM);
		}
	}

	if (UMaterialInterface* FadeBase = LoadObject<UMaterialInterface>(nullptr, ConstructV3AttackAssets::SwordFadeMatPath))
	{
		FadeMID  = UMaterialInstanceDynamic::Create(FadeBase, this);
		GhostMID = UMaterialInstanceDynamic::Create(FadeBase, this);
		if (FadeMID)  FadeMID->SetScalarParameterValue(TEXT("FadeAlpha"), 0.f);
		if (GhostMID) GhostMID->SetScalarParameterValue(TEXT("FadeAlpha"), 0.44f);
	}

	if (GreatswordSM)
	{
		if (SwordMesh)
		{
			SwordMesh->SetStaticMesh(GreatswordSM);
			SwordMesh->SetWorldScale3D(FVector(SwordScale));
			SwordMesh->SetCastShadow(true);
		}
		for (UStaticMeshComponent* Ghost : { TrailGhostA.Get(), TrailGhostB.Get() })
		{
			if (!Ghost) continue;
			Ghost->SetStaticMesh(GreatswordSM);
			Ghost->SetWorldScale3D(FVector(SwordScale));
			for (int32 S = 0; S < Ghost->GetNumMaterials(); ++S)
			{
				if (GhostMID) Ghost->SetMaterial(S, GhostMID);
			}
			Ghost->SetVisibility(false);
		}
	}
	ApplySwordMaterials(false);

	const FVector BossBase = NetBossOrigin.IsNearlyZero() ? FVector(NetImpactPoint) : FVector(NetBossOrigin);
	const FVector Fwd = FVector(NetCleaveForward).GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
	const FVector TrenchCenter = BossBase + Fwd * (585.f * AttackScale);

	// Elongated terrain-conforming ground cleave telegraph covering the full 11.0 m x 4.1 m (1.25x) strike trench!
	if (UMaterialInterface* WarnMat = ADemolisherBombProjectile::ResolveWarningZoneMaterial())
	{
		WarningZoneMesh = FrostSurfaceMesh::BuildConformingDisc(
			this, Root, Caster.Get(), TrenchCenter, Fwd,
			440.f * AttackScale, 165.f * AttackScale, WarnMat, WarningZoneMID, 40, 10, true, 3.8f);
		ConfigureNonShadowVfxPrim(WarningZoneMesh, 8800.f);
	}

	// Airborne inward-suction sapphire mist coalescing high above the Boss around the 3.75x colossal greatsword!
	if (UNiagaraSystem* MistSys = LoadObject<UNiagaraSystem>(nullptr, FrostSurfaceMesh::InwardMistPath))
	{
		const FVector AirCenter = BossBase + Fwd * (20.f * AttackScale) + FVector(0.f, 0.f, 595.f * AttackScale);
		SummonMistFX = UNiagaraFunctionLibrary::SpawnSystemAtLocation(
			GetWorld(), MistSys, AirCenter, FRotator::ZeroRotator, FVector(AttackScale), false, false);
		if (SummonMistFX)
		{
			SummonMistFX->SetCastShadow(false);
			SummonMistFX->SetVariablePosition(TEXT("User.Center"), AirCenter);
			SummonMistFX->SetVariableFloat(TEXT("User.Progress"), 0.f);
			SummonMistFX->SetVariableFloat(TEXT("User.Strength"), 0.95f);
			SummonMistFX->SetVariableFloat(TEXT("User.Radius"), 340.f * AttackScale);
			SummonMistFX->SetVariableFloat(TEXT("User.Synergy"), 1.f);
			SummonMistFX->Activate(true);
		}
	}

	if (SummonSound)
	{
		ColdSteelSpatialAudio::PlayAtLocation(this, SummonSound, BossBase + FVector(0.f, 0.f, 520.f * AttackScale), EColdSteelAudioTier::HeavyDefense, 1.22f, 0.72f);
	}
}

void AConstructCrystalGreatswordAttack::ApplySwordMaterials(bool bSolid)
{
	if (!SwordMesh || (bCurrentlySolid == bSolid && SwordMesh->GetMaterial(0) != nullptr)) return;
	bCurrentlySolid = bSolid;
	const int32 NumMats = SwordMesh->GetNumMaterials();
	for (int32 I = 0; I < NumMats; ++I)
	{
		if (!bSolid)
		{
			if (FadeMID) SwordMesh->SetMaterial(I, FadeMID);
		}
		else
		{
			const TArray<FName> SlotNames = SwordMesh->GetMaterialSlotNames();
			const FName SlotName = SlotNames.IsValidIndex(I) ? SlotNames[I] : NAME_None;
			const bool bCrystal = SlotName.ToString().Contains(TEXT("Crystal"), ESearchCase::IgnoreCase) || (I == 1);
			if (UMaterialInterface* M = bCrystal ? SolidCrystalMat.Get() : SolidRockMat.Get())
			{
				SwordMesh->SetMaterial(I, M);
			}
		}
	}
}

void AConstructCrystalGreatswordAttack::UpdateSwordKinematics(float CurrentAge)
{
	if (GetNetMode() == NM_DedicatedServer || !SwordMesh) return;

	if (CurrentAge >= SwordGoneTime)
	{
		if (SwordMesh->IsVisible()) SwordMesh->SetVisibility(false);
		if (TrailGhostA && TrailGhostA->IsVisible()) TrailGhostA->SetVisibility(false);
		if (TrailGhostB && TrailGhostB->IsVisible()) TrailGhostB->SetVisibility(false);
		return;
	}

	const FVector BossBase = NetBossOrigin.IsNearlyZero() ? FVector(NetImpactPoint) : FVector(NetBossOrigin);
	const FVector Impact(NetImpactPoint);
	const FVector Fwd = FVector(NetCleaveForward).GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
	const FVector Up = FVector::UpVector;
	const float SlopeZ = FMath::Clamp(float(Impact.Z - BossBase.Z), -180.f, 180.f);

	// 3.75x Greatsword geometry (pivot at hilt-guard): blade tip = +997.5 cm, pommel = -318.75 cm!
	// Overhead Boss spawn -> slow weighty cock-back raise -> explosive accelerating cleave embedding tip into floor!
	const FVector SpawnPivot  = BossBase + Fwd * (24.f * AttackScale) + Up * (545.f * AttackScale);
	const FVector CockPivot   = BossBase - Fwd * (48.f * AttackScale) + Up * (645.f * AttackScale);
	const FVector StrikePivot = BossBase + Fwd * (195.f * AttackScale) + Up * (165.f * AttackScale + SlopeZ * 0.55f);

	auto ComputePose = [&](float T, FVector& OutPivot, float& OutAngleDeg)
	{
		if (T < FadeInEnd)
		{
			// Phase A: Airborne fade-in directly overhead above the Boss!
			const float U = FMath::Clamp(T / FadeInEnd, 0.f, 1.f);
			const float Ease = U * U * (3.f - 2.f * U);
			OutPivot = SpawnPivot + Up * ((24.f * Ease - 16.f * (1.f - Ease)) * AttackScale);
			OutAngleDeg = FMath::Lerp(-8.f, -14.f, Ease);
		}
		else if (T < RaiseEnd)
		{
			// Phase B: Slow, weighty colossal sword raise & cock-back overhead (non-linear S-curve + apex tension!)
			const float U = FMath::Clamp((T - FadeInEnd) / (RaiseEnd - FadeInEnd), 0.f, 1.f);
			// Slower heavy heave near the top: smoothstep blended with sqrt for heavy momentum feel
			const float Smooth = U * U * (3.f - 2.f * U);
			const float HeavyLift = FMath::Lerp(Smooth, FMath::Sin(U * HALF_PI), 0.25f);
			const float Tension = FMath::SmoothStep(0.72f, 1.0f, U);
			const float MicroTremor = Tension * FMath::Sin(T * 62.f) * 1.15f;
			OutPivot = FMath::Lerp(SpawnPivot + Up * (24.f * AttackScale), CockPivot, HeavyLift) + Up * (Tension * 8.f * AttackScale);
			OutAngleDeg = FMath::Lerp(-14.f, -58.f, HeavyLift) + MicroTremor;
		}
		else if (T < CleaveHitTime)
		{
			// Phase C: Explosive accelerating vertical cleave (pow(u, 4.2) -> whips final 70% of arc in 50 ms!)
			const float U = FMath::Clamp((T - RaiseEnd) / (CleaveHitTime - RaiseEnd), 0.f, 1.f);
			const float AccelAngle = FMath::Pow(U, 4.2f);
			const float AccelPos   = FMath::Pow(U, 3.4f);
			// Natural curved downward overhead sweep arc (bows slightly forward/upward before plunging!)
			const float ArcLift = FMath::Sin(U * PI) * (85.f * AttackScale) * (1.f - AccelPos * 0.6f);
			OutPivot = FMath::Lerp(CockPivot + Up * (8.f * AttackScale), StrikePivot, AccelPos) + Up * ArcLift;
			OutAngleDeg = FMath::Lerp(-58.f, 104.f, AccelAngle);
		}
		else
		{
			// Phase D: Embedded deep into the cavern stone with heavy damped impact tremor!
			const float Post = T - CleaveHitTime;
			const float Ring = FMath::Exp(-12.f * Post) * FMath::Sin(Post * TWO_PI * 18.f);
			OutPivot = StrikePivot;
			OutAngleDeg = 104.f + Ring * 2.4f;
		}
	};

	auto OrientSword = [&](UStaticMeshComponent* Comp, const FVector& Pivot, float AngleDeg)
	{
		const float Rad = FMath::DegreesToRadians(AngleDeg);
		const FVector BladeDir = (FMath::Cos(Rad) * Up + FMath::Sin(Rad) * Fwd).GetSafeNormal();
		const FVector EdgeFwd  = (FMath::Cos(Rad) * Fwd - FMath::Sin(Rad) * Up).GetSafeNormal();
		const FQuat Rot = FRotationMatrix::MakeFromZX(BladeDir, EdgeFwd).ToQuat();
		Comp->SetWorldLocationAndRotation(Pivot, Rot);
		Comp->SetWorldScale3D(FVector(SwordScale));
	};

	FVector CurPivot;
	float CurAng = -12.f;
	ComputePose(CurrentAge, CurPivot, CurAng);
	OrientSword(SwordMesh, CurPivot, CurAng);

	// Material state machine: Overhead Fade-In -> Solid Crystal Cleave -> Dissolve Fade-Out
	if (CurrentAge < FadeInEnd)
	{
		ApplySwordMaterials(false);
		const float FA = FMath::SmoothStep(0.f, 1.f, CurrentAge / FadeInEnd);
		if (FadeMID) FadeMID->SetScalarParameterValue(TEXT("FadeAlpha"), FA);
		if (SummonMistFX) SummonMistFX->SetVariableFloat(TEXT("User.Progress"), FA);
	}
	else if (CurrentAge < DissolveStart)
	{
		ApplySwordMaterials(true);
		if (SummonMistFX && SummonMistFX->IsActive())
		{
			SummonMistFX->SetVariableFloat(TEXT("User.Strength"), 0.f);
			SummonMistFX->Deactivate();
		}
	}
	else
	{
		ApplySwordMaterials(false);
		const float DissolveP = FMath::Clamp((CurrentAge - DissolveStart) / (SwordGoneTime - DissolveStart), 0.f, 1.f);
		if (FadeMID) FadeMID->SetScalarParameterValue(TEXT("FadeAlpha"), 1.f - DissolveP);
	}

	// Translucent crystal afterimage trails accentuating the explosive accelerating cleave!
	const bool bShowTrails = (CurrentAge >= RaiseEnd + 0.04f) && (CurrentAge <= CleaveHitTime + 0.16f);
	if (TrailGhostA && TrailGhostB)
	{
		TrailGhostA->SetVisibility(bShowTrails);
		TrailGhostB->SetVisibility(bShowTrails);
		if (bShowTrails)
		{
			FVector PA, PB;
			float AA, AB;
			ComputePose(FMath::Max(RaiseEnd, CurrentAge - 0.028f), PA, AA);
			ComputePose(FMath::Max(RaiseEnd, CurrentAge - 0.056f), PB, AB);
			OrientSword(TrailGhostA, PA, AA);
			OrientSword(TrailGhostB, PB, AB);
			const float TrailFade = FMath::Clamp(1.f - FMath::Max(0.f, CurrentAge - CleaveHitTime) / 0.16f, 0.f, 1.f);
			if (GhostMID) GhostMID->SetScalarParameterValue(TEXT("FadeAlpha"), 0.48f * TrailFade);
		}
	}

	if (WarningZoneMesh && WarningZoneMesh->IsVisible())
	{
		if (CurrentAge >= CleaveHitTime)
		{
			WarningZoneMesh->SetVisibility(false);
		}
		else
		{
			const float WarnP = FMath::Clamp(CurrentAge / CleaveHitTime, 0.f, 1.f);
			ADemolisherBombProjectile::UpdateGroundWarningMaterial(WarningZoneMesh, WarnP, WarnP > 0.78f ? 1.f : 0.f, 440.f * AttackScale);
		}
	}
}

void AConstructCrystalGreatswordAttack::UpdateScorchVisuals(float CurrentAge)
{
	if (GetNetMode() == NM_DedicatedServer || !bImpactFXPlayed) return;
	const float Post = FMath::Max(0.f, CurrentAge - CleaveHitTime);
	const float Heat = FMath::Lerp(1.0f, 0.14f, FMath::Clamp(Post / 3.2f, 0.f, 1.f));
	const float Fade = 1.f - FMath::SmoothStep(3.4f, ScorchFadeEnd - CleaveHitTime, Post);

	if (ScorchMID)
	{
		ScorchMID->SetScalarParameterValue(TEXT("ImpactHeat"), Heat);
		ScorchMID->SetScalarParameterValue(TEXT("ScarFade"), FMath::Clamp(Fade, 0.f, 1.f));
	}
	if (ScorchMesh && Fade <= 0.002f && ScorchMesh->IsVisible())
	{
		ScorchMesh->SetVisibility(false);
	}
	if (ScorchGlowLight)
	{
		const float LightEnv = FMath::Pow(FMath::Clamp(1.f - Post / 3.0f, 0.f, 1.f), 1.6f);
		ScorchGlowLight->SetIntensity(4.4f * LightEnv);
		if (LightEnv <= 0.005f && ScorchGlowLight->IsVisible())
		{
			ScorchGlowLight->SetVisibility(false);
		}
	}
}

void AConstructCrystalGreatswordAttack::PlayImpactBurstLocal()
{
	if (bImpactFXPlayed || GetNetMode() == NM_DedicatedServer || !GetWorld()) return;
	// Ensure sound/Niagara/debris asset handles are loaded even if OnRep_ImpactExecuted arrives before BeginPlay/Tick built visuals.
	EnsureVisualsBuilt();
	bImpactFXPlayed = true;

	const FVector BossBase = NetBossOrigin.IsNearlyZero() ? FVector(NetImpactPoint) : FVector(NetBossOrigin);
	const FVector Fwd = FVector(NetCleaveForward).GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
	const FVector Right = FVector::CrossProduct(FVector::UpVector, Fwd).GetSafeNormal();
	if (WarningZoneMesh) WarningZoneMesh->SetVisibility(false);

	auto SampleGround = [&](float AlongDist) -> FVector
	{
		const FVector Probe = BossBase + Fwd * AlongDist;
		FHitResult Hit;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(ConstructSwordBurstGround), false, this);
		if (IsValid(Caster.Get())) Q.AddIgnoredActor(Caster.Get());
		if (GetWorld()->LineTraceSingleByChannel(Hit, Probe + FVector(0.f, 0.f, 260.f), Probe - FVector(0.f, 0.f, 360.f), ECC_WorldStatic, Q))
		{
			return Hit.ImpactPoint;
		}
		return FVector(Probe.X, Probe.Y, NetImpactPoint.Z);
	};

	const FVector TrenchCenter = SampleGround(595.f * AttackScale);
	const FVector BurstPts[4] = {
		SampleGround(330.f * AttackScale),
		SampleGround(540.f * AttackScale),
		SampleGround(740.f * AttackScale),
		SampleGround(920.f * AttackScale),
	};

	// 1) Massive ground-cleave crystal shockwave detonation along the trench (scaled 1.25x = 575 cm)!
	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	if (auto* Burst = GetWorld()->SpawnActor<ABlueCrystalPulseBurstVFX>(TrenchCenter, FRotator::ZeroRotator, SP))
	{
		Burst->LaunchPulseBurst(TrenchCenter, 460.f * AttackScale, 1.55f);
	}

	// 2) Twin Niagara IceWall slam bursts + 4 staggered crystal shatter eruptions down the 9.4 m impact line!
	if (SlamNiagaraAsset)
	{
		UNiagaraFunctionLibrary::SpawnSystemAtLocation(GetWorld(), SlamNiagaraAsset, BurstPts[1], Fwd.Rotation(), FVector(1.85f * AttackScale), true, true);
		UNiagaraFunctionLibrary::SpawnSystemAtLocation(GetWorld(), SlamNiagaraAsset, BurstPts[2], Fwd.Rotation(), FVector(1.85f * AttackScale), true, true);
	}
	if (ImpactParticleAsset)
	{
		for (int32 K = 0; K < 4; ++K)
		{
			UGameplayStatics::SpawnEmitterAtLocation(GetWorld(), ImpactParticleAsset, BurstPts[K] + FVector(0.f, 0.f, 26.f * AttackScale), FRotator::ZeroRotator, FVector(1.75f * AttackScale), true);
		}
	}
	if (auto* Fluid = GetWorld()->GetSubsystem<UFluidPresentationSubsystem>())
	{
		Fluid->EmitColdImpact(BurstPts[0] + FVector(0.f, 0.f, 18.f * AttackScale), FVector::UpVector);
		Fluid->EmitColdImpact(BurstPts[2] + FVector(0.f, 0.f, 18.f * AttackScale), FVector::UpVector);
		Fluid->EmitColdImpact(BurstPts[3] + FVector(0.f, 0.f, 18.f * AttackScale), FVector::UpVector);
	}

	// 3) 14 Chaos physics basalt+crystal boulders blasting sideways out of the cleaved quarry stone trench!
	if (!DebrisMeshes.IsEmpty())
	{
		for (int32 I = 0; I < 14; ++I)
		{
			const float T = float(I) / 13.f;
			const FVector BasePt = FMath::Lerp(BurstPts[0], BurstPts[3], T);
			const float SideSign = (I & 1) ? 1.f : -1.f;
			const FVector SideDir = (Right * SideSign * FMath::FRandRange(0.72f, 1.0f) + Fwd * FMath::FRandRange(-0.30f, 0.45f)).GetSafeNormal2D();
			const FVector SpawnPos = BasePt + SideDir * FMath::FRandRange(18.f * AttackScale, 65.f * AttackScale) + FVector(0.f, 0.f, FMath::FRandRange(16.f * AttackScale, 55.f * AttackScale));
			const FRotator SpawnRot(FMath::FRandRange(-180.f, 180.f), FMath::FRandRange(-180.f, 180.f), FMath::FRandRange(-180.f, 180.f));
			const FVector Vel = SideDir * FMath::FRandRange(340.f * 1.15f, 820.f * 1.15f) + FVector(0.f, 0.f, FMath::FRandRange(240.f * 1.15f, 560.f * 1.15f));
			const FVector AngVel(FMath::FRandRange(-420.f, 420.f), FMath::FRandRange(-420.f, 420.f), FMath::FRandRange(-420.f, 420.f));
			UStaticMesh* ChunkSM = DebrisMeshes[I % DebrisMeshes.Num()];
			if (auto* Shard = GetWorld()->SpawnActor<ABlueCrystalDeathShard>(SpawnPos, SpawnRot, SP))
			{
				Shard->LaunchRigidChunk(ChunkSM, nullptr, SpawnPos, SpawnRot, FVector(FMath::FRandRange(0.55f * AttackScale, 1.15f * AttackScale)), Vel, AngVel, FMath::FRandRange(5.5f, 8.5f));
			}
		}
	}

	// 4) Persistent terrain-conforming charred obsidian + glowing BLUE SCORCH SCAR along the ground cleave trench (1.25x)!
	if (UMaterialInterface* ScorchMat = LoadObject<UMaterialInterface>(nullptr, ConstructV3AttackAssets::BlueScorchMatPath))
	{
		ScorchMesh = FrostSurfaceMesh::BuildConformingDisc(
			this, Root, Caster.Get(), TrenchCenter, Fwd,
			435.f * AttackScale, 152.f * AttackScale, ScorchMat, ScorchMID, 42, 10, true, 4.2f);
		ConfigureNonShadowVfxPrim(ScorchMesh, 8800.f);
		if (ScorchMesh) ScorchMesh->SetTranslucentSortPriority(3);
		if (ScorchMID)
		{
			ScorchMID->SetScalarParameterValue(TEXT("ImpactHeat"), 1.0f);
			ScorchMID->SetScalarParameterValue(TEXT("ScarFade"), 1.0f);
			ScorchMID->SetScalarParameterValue(TEXT("Seed"), FMath::Fmod(float(TrenchCenter.X * 0.017 + TrenchCenter.Y * 0.031), 10.f));
		}
	}
	if (ScorchGlowLight)
	{
		ScorchGlowLight->SetWorldLocation(TrenchCenter + FVector(0.f, 0.f, 60.f * AttackScale));
		ScorchGlowLight->SetIntensity(4.4f);
		ScorchGlowLight->SetVisibility(true);
	}

	// 5) Layered thunderous ground-slam & crystal shatter audio
	if (SlamSound)
	{
		ColdSteelSpatialAudio::PlayAtLocation(this, SlamSound, TrenchCenter, EColdSteelAudioTier::HeavyDefense, 1.38f, 0.74f);
	}
	if (ShatterSound)
	{
		ColdSteelSpatialAudio::PlayAtLocation(this, ShatterSound, TrenchCenter, EColdSteelAudioTier::HeavyDefense, 1.25f, 0.80f);
	}
}

void AConstructCrystalGreatswordAttack::ExecutePhysicalCleaveImpactAuthority()
{
	if (!HasAuthority() || bImpactExecuted || !GetWorld()) return;
	bImpactExecuted = true;
	ForceNetUpdate();
	if (GetNetMode() != NM_DedicatedServer) PlayImpactBurstLocal();

	const FVector BossBase = NetBossOrigin.IsNearlyZero() ? FVector(NetImpactPoint) : FVector(NetBossOrigin);
	const FVector Fwd = FVector(NetCleaveForward).GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
	const FVector Right = FVector::CrossProduct(FVector::UpVector, Fwd).GetSafeNormal();
	AActor* Causer = IsValid(Caster.Get()) ? static_cast<AActor*>(Caster.Get()) : static_cast<AActor*>(this);

	// 3.75x Greatsword ground cleave trench (1.25x): runs from Boss + 175 cm out to Boss + 1287.5 cm, half-width 212.5 cm!
	const FVector Mid = BossBase + Fwd * (585.f * AttackScale);
	const float RefZ = 0.5f * float(BossBase.Z + NetImpactPoint.Z);

	// 1) Shatter blocking IceWalls anywhere along the 11.1 m colossal cleave path
	{
		TArray<FOverlapResult> WallOvs;
		FCollisionQueryParams WallQuery(SCENE_QUERY_STAT(ConstructSwordWalls), false, this);
		FCollisionObjectQueryParams WallObj;
		WallObj.AddObjectTypesToQuery(ECC_WorldDynamic);
		WallObj.AddObjectTypesToQuery(ECC_WorldStatic);
		TSet<AActor*> HitWalls;
		if (GetWorld()->OverlapMultiByObjectType(WallOvs, Mid + FVector(0.f, 0.f, 95.f * AttackScale), FQuat::Identity, WallObj, FCollisionShape::MakeSphere(520.f * AttackScale), WallQuery))
		{
			for (const FOverlapResult& Ov : WallOvs)
			{
				if (auto* Wall = Cast<AFPSIceWall>(Ov.GetActor()); Wall && Wall->IsSolid() && !HitWalls.Contains(Wall))
				{
					HitWalls.Add(Wall);
					FHitResult Hit(Wall, Cast<UPrimitiveComponent>(Wall->GetRootComponent()), Wall->GetActorLocation(), -Fwd);
					UGameplayStatics::ApplyPointDamage(Wall, PhysicalDamage * 1.8f, Fwd, Hit, CasterController.Get(), Causer, UEnemyMeleeDamage::StaticClass());
				}
			}
		}
	}

	// 2) Hostile-only colossal cleave hit detection -> PHYSICAL damage (`UEnemyMeleeDamage`) + 5.0 s Slow!
	TArray<APawn*> Opponents;
	MonsterTargeting::GatherAreaOpponents(GetWorld(), Mid, 620.f * AttackScale, Opponents);

	for (APawn* Candidate : Opponents)
	{
		if (!IsValid(Candidate) || Candidate == Caster.Get() || !Candidate->CanBeDamaged()) continue;
		if (!MonsterTargeting::IsLivingOpponent(Candidate)) continue;

		const APawn* Body = MonsterTargeting::ContactBody(Candidate);
		float BodyR = 0.f, BodyHalfH = 0.f;
		if (Body) Body->GetSimpleCollisionCylinder(BodyR, BodyHalfH);
		const FVector BodyLoc = Body ? Body->GetActorLocation() : Candidate->GetActorLocation();
		const FVector FeetLoc = BodyLoc - FVector(0.f, 0.f, BodyHalfH);
		if (FMath::Abs(FeetLoc.Z - RefZ) > 280.f * AttackScale) continue;

		const FVector Rel = BodyLoc - BossBase;
		const float Along = FVector::DotProduct(Rel, Fwd);
		const float Across = FMath::Abs(FVector::DotProduct(Rel, Right));
		if (Along < 140.f * AttackScale - BodyR || Along > 1030.f * AttackScale + BodyR || Across > 170.f * AttackScale + BodyR) continue;

		const float SideSign = (FVector::DotProduct(Rel, Right) >= 0.f) ? 1.f : -1.f;
		FVector PushDir = (Fwd * 0.45f + Right * SideSign * 0.89f).GetSafeNormal2D();
		if (PushDir.IsNearlyZero()) PushDir = Fwd;

		const auto* Vitals = Candidate->FindComponentByClass<UFPSCombatHealthComponent>();
		const float HPBefore = Vitals ? Vitals->Health : 0.f;
		FHitResult Hit(Candidate, Cast<UPrimitiveComponent>(Candidate->GetRootComponent()), BodyLoc, -PushDir);
		Hit.TraceStart = BossBase + Fwd * FMath::Clamp(Along, 180.f * AttackScale, 980.f * AttackScale) + FVector(0.f, 0.f, 340.f * AttackScale);
		Hit.TraceEnd = BodyLoc;

		// Physical Damage (`UEnemyMeleeDamage`) + 5.0s Slow per user spec!
		const float Applied = UGameplayStatics::ApplyPointDamage(
			Candidate, PhysicalDamage, PushDir, Hit, CasterController.Get(), Causer, UEnemyMeleeDamage::StaticClass());
		const bool bLanded = Vitals ? (!Vitals->IsDead() && Vitals->Health < HPBefore) : (Applied > 0.f);
		if (IsValid(Candidate) && bLanded && !MonsterTargeting::IsDownedArtisan(Candidate))
		{
			if (auto* VC = Cast<ACharacter>(Candidate))
			{
				VC->LaunchCharacter(PushDir * 440.f + FVector(0.f, 0.f, 195.f), false, false);
			}
			if (auto* Status = UCombatStatusFormula::GetOrAdd(Candidate))
			{
				Status->AddSlow(5.0f, 0.45f);
			}
		}
	}
}

void AConstructCrystalGreatswordAttack::OnRep_ImpactExecuted()
{
	if (bImpactExecuted)
	{
		PlayImpactBurstLocal();
	}
}

void AConstructCrystalGreatswordAttack::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Age += DeltaSeconds;

	if (HasAuthority() && !bImpactExecuted && Age >= CleaveHitTime)
	{
		ExecutePhysicalCleaveImpactAuthority();
	}
	if (GetNetMode() != NM_DedicatedServer)
	{
		// Remote client late-bunch safety: build 3.75x sword, telegraph trench & mist once replicated origin arrives.
		if (!bVisualsBuilt && (!NetBossOrigin.IsNearlyZero() || !NetImpactPoint.IsNearlyZero()))
		{
			SetActorLocation(NetBossOrigin.IsNearlyZero() ? FVector(NetImpactPoint) : FVector(NetBossOrigin));
			EnsureVisualsBuilt();
		}
		UpdateSwordKinematics(Age);
		UpdateScorchVisuals(Age);
	}
	if (HasAuthority() && Age >= TotalLifetime)
	{
		Destroy();
	}
}
