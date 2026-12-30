#include "CandleHuskMonster.h"
#include "MonsterMeleeFootwork.h"
#include "MonsterCharacterMovementComponent.h"

#include "FPSCombatHealthComponent.h"
#include "FatZombieAnimInstance.h"
#include "MonsterCombatComponent.h"
#include "MonsterCombatTuning.h"
#include "MonsterDamageBalance.h"
#include "MonsterTargeting.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Movement/EntityBodyContact.h"
#include "../Skills/EnemyAttackDamage.h"
#include "../Skills/FPSIceWall.h"
#include "../Skills/IceWallCombat.h"
#include "../WorldGeneration/VillageDefenseCombat.h"
#include "../WorldGeneration/VillageDefenseSection.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"

namespace
{
constexpr TCHAR CandleHuskMeshPath[]       = TEXT("/Game/Monsters/CandleHusk/SK_CandleHusk.SK_CandleHusk");
constexpr TCHAR CandleHuskCorpseMeshPath[] = TEXT("/Game/Monsters/CandleHusk/CorpseFollow/SK_CandleHusk_CorpseFollow.SK_CandleHusk_CorpseFollow");
constexpr TCHAR CandleHuskWeaponPropPath[] = TEXT("/Game/Monsters/CandleHusk/Props/SM_CandleHusk_Candelabra.SM_CandleHusk_Candelabra");
// Strictly cloned from project-approved NS_TorchFlame (MI_TorchSoft_Flame01/02) at beeswax candle size per ue5-lighting-workflow/SKILL.md §3.6!
constexpr TCHAR ApprovedCandleFlamePath[]  = TEXT("/Game/Monsters/CandleHusk/VFX/NS_CandleHusk_CandleFlame.NS_CandleHusk_CandleFlame");

// Dedicated 8-clip 60fps 2-handed polearm animation suite (Colab HY-Motion 1.0-Lite + Blender 5.1 V3.0 Neutral-Wrist IK Polish)
constexpr TCHAR CandleIdleAnimPath[]         = TEXT("/Game/Monsters/CandleHusk/Animations/A_CandleHusk_Idle.A_CandleHusk_Idle");
constexpr TCHAR CandleWalkAnimPath[]         = TEXT("/Game/Monsters/CandleHusk/Animations/A_CandleHusk_Walk.A_CandleHusk_Walk");
constexpr TCHAR CandleChaseAnimPath[]        = TEXT("/Game/Monsters/CandleHusk/Animations/A_CandleHusk_Chase.A_CandleHusk_Chase");
constexpr TCHAR CandlePolearmSweepAnimPath[] = TEXT("/Game/Monsters/CandleHusk/Animations/A_CandleHusk_PolearmSweep.A_CandleHusk_PolearmSweep");
constexpr TCHAR CandleArcaneOrbAnimPath[]    = TEXT("/Game/Monsters/CandleHusk/Animations/A_CandleHusk_ArcaneOrb.A_CandleHusk_ArcaneOrb");
constexpr TCHAR ChargeThrustC3AnimPath[]     = TEXT("/Game/Monsters/CandleHusk/Animations/A_CandleHusk_ChargeThrust_C3.A_CandleHusk_ChargeThrust_C3");
constexpr TCHAR ChargeThrustC4AnimPath[]     = TEXT("/Game/Monsters/CandleHusk/Animations/A_CandleHusk_ChargeThrust_C4.A_CandleHusk_ChargeThrust_C4");
constexpr TCHAR BurstDoubleThrustAnimPath[]  = TEXT("/Game/Monsters/CandleHusk/Animations/A_CandleHusk_BurstDoubleThrust.A_CandleHusk_BurstDoubleThrust");
constexpr TCHAR CandleDeathAnimPath[]        = TEXT("/Game/Monsters/CandleHusk/Animations/A_CandleHusk_Death.A_CandleHusk_Death");

// Shared hit / orb VFX & SFX from LanternHusk base skeleton
constexpr TCHAR LanternSharedHitAnimPath[]    = TEXT("/Game/Monsters/LanternHusk/Animations/A_LanternHusk_Hit.A_LanternHusk_Hit");
constexpr TCHAR LanternSharedOrbVfxPath[]     = TEXT("/Game/Skills/IceSpike/P_IceSpikeImpact.P_IceSpikeImpact");
constexpr TCHAR LanternSharedOrbMatPath[]     = TEXT("/Game/Monsters/LanternHusk/Materials/MI_LanternHusk_ArcaneCore.MI_LanternHusk_ArcaneCore");

// 5 candle wick socket names & subtle size hierarchy (center #3 sovereign candle tallest, outer #1/#5 smallest)
constexpr int32 NumCandelabraWicks = 5;
constexpr TCHAR CandleWickSocketNames[NumCandelabraWicks][16] = {
	TEXT("candle_wick_1"),
	TEXT("candle_wick_2"),
	TEXT("candle_wick_3"),
	TEXT("candle_wick_4"),
	TEXT("candle_wick_5"),
};
constexpr float CandleWickFlameScales[NumCandelabraWicks] = { 0.90f, 0.98f, 1.12f, 0.96f, 0.88f };

// 5 continuous physical hit timestamps across the 2.25s horizontal charge-thrust (synced 1:1 with V3.2 5-hit jab pulses!)
constexpr int32 NumChargeThrustHits = 5;
constexpr float ChargeThrustHitTimes[NumChargeThrustHits] = { 0.42f, 0.68f, 0.95f, 1.22f, 1.48f };

// V3.5 Fast Heavy-Impact 2-hit escalating double-thrust contact windows (1.75s @ 60fps: Hit1@0.38s -> Chamber@0.67s -> Hit2@0.81s)
constexpr float DoubleThrustHit1Start = 0.30f;
constexpr float DoubleThrustHit1End   = 0.43f;
constexpr float DoubleThrustHit2Reset = 0.60f;
constexpr float DoubleThrustHit2Start = 0.72f;
constexpr float DoubleThrustHit2End   = 0.89f;

constexpr float CandelabraBaseIntensity = 1.35f;
constexpr float CandleFlameOnDistSq     = 2600.f * 2600.f;
constexpr float CandleFlameOffDistSq    = 3200.f * 3200.f;
constexpr float CloseChargeBrakeCM      = 74.f;
} // namespace

ACandleHuskMonster::ACandleHuskMonster(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	DisplayName = FText::FromString(TEXT("持烛魔偶"));
	Level = 5;
	Rank = EMonsterRank::Normal;
	MaxHealth = 290.f;
	Health = 290.f;
	PhysicalDefense = 30;
	MagicDefense = 38;
	CriticalResistance = 16;
	PhysicalAttack = 21.f;
	MagicAttack = 23.f;
	ExperienceReward = 250;

	// Explicitly match LanternHusk base patrol/chase locomotion speeds (135 / 340 cm/s);
	// 2H Charge Thrust accelerates +50% above base chase speed -> 510 cm/s!
	PatrolWalkSpeed = 135.f;
	ChaseMoveSpeed = 340.f;
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->MaxWalkSpeed = ChaseMoveSpeed;
	}

	// Align all polearm melee ranges with Miner LongMelee standard:
	//   MonsterCombatTuning::AttackDistance(LongMeleeRange = 190) = 285 cm base
	//   Trigger = 275 cm (Base - 10), Stopping = 245 cm (Base - 40), EffectiveReach = 315 cm (Base + 30)
	const float StandardBase = MonsterCombatTuning::AttackDistance(MonsterCombatTuning::LongMeleeRange);
	DoubleThrustTriggerRange = StandardBase - 10.f;
	RightHookTriggerRange = StandardBase - 10.f;
	RightHookHitRange = StandardBase + StandardMeleeReachGraceCM;
	RightHookHalfArcDeg = 78.f;
	RightHookDamageMultiplier = 1.15f;
	RightHookCooldown = 2.6f;
	RightHookHitStart = 0.30f;
	RightHookHitEnd = 0.46f;

	// Long-range orb yields mid-range space (320..920 cm) primarily to signature 5-hit charge thrust
	OrbMinRange = 360.f;
	OrbCooldown = 5.6f;
	OrbLaunchTime = 0.78f;

	// Replace LanternHusk tag with CandleHusk while preserving Enemy / Trait.Construct / Trait.Humanoid
	Tags.Remove(TEXT("LanternHusk"));
	Tags.AddUnique(TEXT("CandleHusk"));

	// Warm beeswax candlelight (strictly ue5-lighting-workflow compliant: Unitless, non-inverse-sq, k=7.5, no shadow!)
	CandelabraGlowLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("CandelabraGlowLight"));
	CandelabraGlowLight->SetupAttachment(GetMesh());
	CandelabraGlowLight->SetMobility(EComponentMobility::Movable);
	CandelabraGlowLight->SetUseInverseSquaredFalloff(false);
	CandelabraGlowLight->SetIntensityUnits(ELightUnits::Unitless);
	CandelabraGlowLight->SetLightFalloffExponent(7.5f);
	CandelabraGlowLight->SetCastShadows(false);
	CandelabraGlowLight->SetCastVolumetricShadow(false);
	CandelabraGlowLight->SetVolumetricScatteringIntensity(0.f);
	CandelabraGlowLight->SetLightColor(FLinearColor(1.0f, 0.58f, 0.22f));
	CandelabraGlowLight->SetIntensity(CandelabraBaseIntensity);
	CandelabraGlowLight->SetAttenuationRadius(260.f);
	CandelabraGlowLight->SetSourceRadius(12.f);
	CandelabraGlowLight->SetSoftSourceRadius(22.f);
	CandelabraGlowLight->SetSpecularScale(0.20f);
	CandelabraGlowLight->SetInverseExposureBlend(0.76f);
	CandelabraGlowLight->MaxDrawDistance = 3200.f;
	CandelabraGlowLight->MaxDistanceFadeRange = 600.f;
}

void ACandleHuskMonster::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	Out.AddUnique(FSoftObjectPath(CandleHuskMeshPath));
	Out.AddUnique(FSoftObjectPath(CandleIdleAnimPath));
	Out.AddUnique(FSoftObjectPath(CandleWalkAnimPath));
	Out.AddUnique(FSoftObjectPath(CandleChaseAnimPath));
	Out.AddUnique(FSoftObjectPath(CandlePolearmSweepAnimPath));
	Out.AddUnique(FSoftObjectPath(CandleArcaneOrbAnimPath));
	Out.AddUnique(FSoftObjectPath(ChargeThrustC3AnimPath));
	Out.AddUnique(FSoftObjectPath(ChargeThrustC4AnimPath));
	Out.AddUnique(FSoftObjectPath(BurstDoubleThrustAnimPath));
	Out.AddUnique(FSoftObjectPath(CandleDeathAnimPath));
	Out.AddUnique(FSoftObjectPath(LanternSharedHitAnimPath));
	if (bIncludeVisuals)
	{
		Out.AddUnique(FSoftObjectPath(CandleHuskCorpseMeshPath));
		Out.AddUnique(FSoftObjectPath(CandleHuskWeaponPropPath));
		Out.AddUnique(FSoftObjectPath(ApprovedCandleFlamePath));
		GatherHuskSounds(Out, true);
		Out.AddUnique(FSoftObjectPath(LanternSharedOrbVfxPath));
		Out.AddUnique(FSoftObjectPath(LanternSharedOrbMatPath));
	}
}

const TCHAR* ACandleHuskMonster::GetVisualMeshPath() const
{
	return CandleHuskMeshPath;
}

const TCHAR* ACandleHuskMonster::GetCorpseMeshPath() const
{
	return CandleHuskCorpseMeshPath;
}

void ACandleHuskMonster::EnsureAssetsLoaded()
{
	// Pre-bind all 8 dedicated CandleHusk 2-handed polearm animations BEFORE Super::EnsureAssetsLoaded()
	// so LanternHusk's dual-wield wide-arm animations never override CandleHusk's polearm suite!
	auto LoadClip = [](TObjectPtr<UAnimSequence>& Slot, const TCHAR* Path)
	{
		if (!Slot)
		{
			Slot = LoadObject<UAnimSequence>(nullptr, Path);
		}
	};
	LoadClip(IdleClip, CandleIdleAnimPath);
	LoadClip(WalkClip, CandleWalkAnimPath);
	LoadClip(ChaseClip, CandleChaseAnimPath);
	LoadClip(AttackRightHookClip, CandlePolearmSweepAnimPath);
	LoadClip(AttackArcaneOrbClip, CandleArcaneOrbAnimPath);
	LoadClip(ChargeThrustC3Clip, ChargeThrustC3AnimPath);
	LoadClip(ChargeThrustC4Clip, ChargeThrustC4AnimPath);
	LoadClip(BurstDoubleThrustClip, BurstDoubleThrustAnimPath);
	LoadClip(DeathClip, CandleDeathAnimPath);

	// Preload standalone 180 cm candelabra prop upfront on clients so there is ZERO disk hitch or
	// async StaticMesh compilation pop-in on the killing blow (Dedicated Server loads nothing!).
	if (GetNetMode() != NM_DedicatedServer && !DroppedCandelabraAsset)
	{
		DroppedCandelabraAsset = LoadObject<UStaticMesh>(nullptr, CandleHuskWeaponPropPath);
	}

	Super::EnsureAssetsLoaded();
}

void ACandleHuskMonster::BeginPlay()
{
	Super::BeginPlay();

	if (HasAuthority())
	{
		// Brief opening stagger so spawned CandleHusk closes cleanly before first charge
		NextChargeThrustAt = ServerClock() + 1.2;
	}

	if (GetNetMode() == NM_DedicatedServer)
	{
		if (CandelabraGlowLight)
		{
			CandelabraGlowLight->SetIntensity(0.f);
			CandelabraGlowLight->SetVisibility(false);
			CandelabraGlowLight->Deactivate();
			CandelabraGlowLight->SetComponentTickEnabled(false);
		}
		return;
	}

	// Late-Join guard: if CandleHusk replicated already Dead before BeginPlay, NEVER light candles on the corpse!
	if (IsMonsterDead())
	{
		bCandleFlamesExtinguished = true;
		bCandleFlamesWanted = false;
		if (CandelabraGlowLight)
		{
			CandelabraGlowLight->SetIntensity(0.f);
			CandelabraGlowLight->SetVisibility(false);
		}
		return;
	}

	// Snap warm candlelight directly to central sovereign candle wick socket when present
	if (CandelabraGlowLight && GetMesh())
	{
		const FName AnchorSocket = GetMesh()->DoesSocketExist(TEXT("candle_wick_3"))
			? FName(TEXT("candle_wick_3"))
			: FName(TEXT("weapon_r"));
		CandelabraGlowLight->AttachToComponent(
			GetMesh(),
			FAttachmentTransformRules::SnapToTargetNotIncludingScale,
			AnchorSocket);
		CandelabraGlowLight->SetRelativeLocation(FVector(0.f, 0.f, 8.f));
	}

	SetupCandleFlames();
}

void ACandleHuskMonster::EndPlay(const EEndPlayReason::Type Reason)
{
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(CandelabraSleepTimer);
	}
	if (IsValid(DroppedCandelabraMesh))
	{
		DroppedCandelabraMesh->DestroyComponent();
		DroppedCandelabraMesh = nullptr;
	}
	RestoreChargeWalkSpeed();
	SetCandleFlamesActive(false);
	for (TObjectPtr<UNiagaraComponent>& Comp : CandleFlameComponents)
	{
		if (IsValid(Comp))
		{
			Comp->DestroyComponent();
		}
	}
	CandleFlameComponents.Reset();
	Super::EndPlay(Reason);
}

void ACandleHuskMonster::SetupCandleFlames()
{
	if (GetNetMode() == NM_DedicatedServer || !GetMesh() || !CandleFlameComponents.IsEmpty())
	{
		return;
	}

	UNiagaraSystem* FlameSystem = LoadObject<UNiagaraSystem>(nullptr, ApprovedCandleFlamePath);
	if (!FlameSystem)
	{
		return;
	}

	CandleFlameComponents.Reserve(NumCandelabraWicks);
	for (int32 i = 0; i < NumCandelabraWicks; ++i)
	{
		const FName SockName(CandleWickSocketNames[i]);
		if (!GetMesh()->DoesSocketExist(SockName))
		{
			continue;
		}
		if (UNiagaraComponent* FX = UNiagaraFunctionLibrary::SpawnSystemAttached(
			FlameSystem,
			GetMesh(),
			SockName,
			FVector::ZeroVector,
			FRotator::ZeroRotator,
			FVector(CandleWickFlameScales[i]),
			EAttachLocation::SnapToTarget,
			false,
			ENCPoolMethod::None,
			true,
			true))
		{
			FX->SetUsingAbsoluteRotation(true);
			FX->SetWorldRotation(FRotator::ZeroRotator);
			FX->SetCastShadow(false);
			FX->bReceivesDecals = false;
			FX->SetAllowScalability(true);
			CandleFlameComponents.Add(FX);
		}
	}
	bCandleFlamesWanted = !CandleFlameComponents.IsEmpty();
	bCandleFlamesExtinguished = false;
}

void ACandleHuskMonster::SetCandleFlamesActive(bool bActive)
{
	for (TObjectPtr<UNiagaraComponent>& Comp : CandleFlameComponents)
	{
		if (!IsValid(Comp)) continue;
		if (bActive)
		{
			if (!Comp->IsVisible()) Comp->SetVisibility(true);
			if (!Comp->IsActive()) Comp->Activate(false);
		}
		else
		{
			if (Comp->IsActive()) Comp->DeactivateImmediate();
			if (Comp->IsVisible()) Comp->SetVisibility(false);
		}
	}
}

bool ACandleHuskMonster::UseCorpsePresentation()
{
	RestoreChargeWalkSpeed();
	bCandleFlamesExtinguished = true;
	bCandleFlamesWanted = false;
	SetCandleFlamesActive(false);
	if (CandelabraGlowLight)
	{
		CandelabraGlowLight->SetIntensity(0.f);
		CandelabraGlowLight->SetVisibility(false);
	}
	const bool bSwapped = Super::UseCorpsePresentation();

	// Snap standalone SM_CandleHusk_Candelabra onto unarmed SK_CandleHusk_CorpseFollow's exact weapon_r anchor
	// so the 180 cm candelabra stays visually welded during pre-ragdoll stagger and detaches cleanly at handoff!
	if (bSwapped && GetNetMode() != NM_DedicatedServer && !DroppedCandelabraMesh && GetMesh())
	{
		UStaticMesh* PropMesh = DroppedCandelabraAsset
			? DroppedCandelabraAsset.Get()
			: LoadObject<UStaticMesh>(nullptr, CandleHuskWeaponPropPath);
		if (PropMesh)
		{
			DroppedCandelabraAsset = PropMesh;
			UStaticMeshComponent* DropComp = NewObject<UStaticMeshComponent>(this, TEXT("DroppedCandelabraMesh"));
			AddInstanceComponent(DropComp);
			DropComp->SetStaticMesh(PropMesh);
			DropComp->SetMobility(EComponentMobility::Movable);
			DropComp->BodyInstance.bAutoWeld = false;
			DropComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			DropComp->SetGenerateOverlapEvents(false);
			DropComp->SetCanEverAffectNavigation(false);
			DropComp->SetCastShadow(true);
			DropComp->bReceivesDecals = false;
			DropComp->bVisibleInRayTracing = false;
			DropComp->bAffectDistanceFieldLighting = false;
			DropComp->SetCullDistance(4800.f);
			DropComp->SetVisibility(true, true);
			const FName AnchorName = GetMesh()->DoesSocketExist(TEXT("candelabra_drop_anchor"))
				? FName(TEXT("candelabra_drop_anchor"))
				: FName(TEXT("weapon_r"));
			DropComp->AttachToComponent(
				GetMesh(),
				FAttachmentTransformRules::SnapToTargetNotIncludingScale,
				AnchorName);
			DropComp->RegisterComponent();
			DropComp->AttachToComponent(
				GetMesh(),
				FAttachmentTransformRules::SnapToTargetNotIncludingScale,
				AnchorName);
			DropComp->UpdateComponentToWorld();
			DroppedCandelabraMesh = DropComp;
		}
	}
	return bSwapped;
}

void ACandleHuskMonster::ReleaseWeaponsOnDeath(const FVector& HandoffLinearVelocity)
{
	if (bCandelabraDropped || GetNetMode() == NM_DedicatedServer || !IsValid(DroppedCandelabraMesh))
	{
		return;
	}
	bCandelabraDropped = true;

	// Sample exact final handoff socket transform from the refreshed pre-ragdoll pose
	FTransform ReleaseTransform = DroppedCandelabraMesh->GetComponentTransform();
	if (USkeletalMeshComponent* BodyMesh = GetMesh())
	{
		const FName AnchorName = BodyMesh->DoesSocketExist(TEXT("candelabra_drop_anchor"))
			? FName(TEXT("candelabra_drop_anchor"))
			: FName(TEXT("weapon_r"));
		if (BodyMesh->DoesSocketExist(AnchorName))
		{
			ReleaseTransform = BodyMesh->GetSocketTransform(AnchorName, RTS_World);
			ReleaseTransform.SetScale3D(FVector::OneVector);
		}
	}

	// Floor clearance guard for the 180 cm polearm (butt=-78.5cm, 5-candle crown=+100.8cm along local +Z)
	// so neither end starts embedded inside the floor box when Chaos rigid-body physics turns on!
	if (UWorld* World = GetWorld())
	{
		const FVector ButtW = ReleaseTransform.TransformPosition(FVector(0.f, 0.f, -78.5f));
		const FVector CrownW = ReleaseTransform.TransformPosition(FVector(0.f, 0.f, 100.8f));
		const double MinEndZ = FMath::Min(ButtW.Z, CrownW.Z);
		FHitResult FloorHit;
		FCollisionObjectQueryParams Objects;
		Objects.AddObjectTypesToQuery(ECC_WorldStatic);
		Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
		FCollisionQueryParams Query(SCENE_QUERY_STAT(CandleHuskDropFloor), false, this);
		const FVector Probe = ReleaseTransform.GetLocation();
		if (World->LineTraceSingleByObjectType(FloorHit, Probe + FVector(0.f, 0.f, 80.f), Probe - FVector(0.f, 0.f, 240.f), Objects, Query))
		{
			if (FloorHit.ImpactNormal.Z >= 0.55f && MinEndZ < FloorHit.ImpactPoint.Z + 4.0)
			{
				const double LiftZ = FMath::Clamp((FloorHit.ImpactPoint.Z + 4.0) - MinEndZ, 0.0, 60.0);
				ReleaseTransform.AddToTranslation(FVector(0.0, 0.0, LiftZ));
			}
		}
	}

	DroppedCandelabraMesh->BodyInstance.bAutoWeld = false;
	DroppedCandelabraMesh->SetMobility(EComponentMobility::Movable);
	DroppedCandelabraMesh->SetUsingAbsoluteRotation(false);
	DroppedCandelabraMesh->DetachFromComponent(FDetachmentTransformRules::KeepWorldTransform);
	DroppedCandelabraMesh->SetWorldTransform(ReleaseTransform, false, nullptr, ETeleportType::TeleportPhysics);
	DroppedCandelabraMesh->SetCollisionProfileName(TEXT("PhysicsActor"));
	DroppedCandelabraMesh->SetCollisionResponseToAllChannels(ECR_Ignore);
	DroppedCandelabraMesh->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
	DroppedCandelabraMesh->SetCollisionResponseToChannel(ECC_WorldDynamic, ECR_Block);
	DroppedCandelabraMesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	if (UPhysicalMaterial* DeadMat = MonsterRagdollPhysics::GetDeadWeightPhysicalMaterial())
	{
		DroppedCandelabraMesh->SetPhysMaterialOverride(DeadMat);
	}
	DroppedCandelabraMesh->SetMassOverrideInKg(NAME_None, 4.8f, true);
	DroppedCandelabraMesh->SetLinearDamping(0.55f);
	DroppedCandelabraMesh->SetAngularDamping(1.45f);
	DroppedCandelabraMesh->BodyInstance.SetUseCCD(true);
	DroppedCandelabraMesh->BodyInstance.SetMaxDepenetrationVelocity(80.f);
	DroppedCandelabraMesh->SetEnableGravity(true);
	// The candelabra is client-side Chaos. Play once at its first blocking contact, never on release.
	if (HuskAudio)
	{
		DroppedCandelabraMesh->OnComponentHit.AddUniqueDynamic(this, &ACandleHuskMonster::OnCandelabraHit);
		DroppedCandelabraMesh->SetNotifyRigidBodyCollision(true);
	}
	DroppedCandelabraMesh->SetSimulatePhysics(true);

	const FVector DropVel = (HandoffLinearVelocity * 0.55f + GetActorRightVector() * 48.f + FVector(0.f, 0.f, 18.f)).GetClampedToMaxSize(260.f);
	DroppedCandelabraMesh->SetPhysicsLinearVelocity(DropVel, false);
	DroppedCandelabraMesh->SetPhysicsAngularVelocityInRadians(
		FVector(FMath::FRandRange(-1.1f, 1.1f), FMath::FRandRange(-1.3f, 1.3f), FMath::FRandRange(-0.9f, 0.9f)), false);
	DroppedCandelabraMesh->WakeAllRigidBodies();

	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().SetTimer(CandelabraSleepTimer, this, &ACandleHuskMonster::SleepDroppedCandelabra, 2.6f, false);
	}
}

void ACandleHuskMonster::SleepDroppedCandelabra()
{
	if (!IsValid(DroppedCandelabraMesh)) return;
	DroppedCandelabraMesh->OnComponentHit.RemoveDynamic(this, &ACandleHuskMonster::OnCandelabraHit);
	DroppedCandelabraMesh->SetNotifyRigidBodyCollision(false);
	DroppedCandelabraMesh->PutAllRigidBodiesToSleep();
	DroppedCandelabraMesh->SetSimulatePhysics(false);
	DroppedCandelabraMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	DroppedCandelabraMesh->SetComponentTickEnabled(false);
}

void ACandleHuskMonster::UpdateLanternGlowVisuals(float DeltaSeconds)
{
	Super::UpdateLanternGlowVisuals(DeltaSeconds);

	if (GetNetMode() == NM_DedicatedServer)
	{
		return;
	}

	if (IsMonsterDead() || bCandleFlamesExtinguished)
	{
		if (bCandleFlamesWanted)
		{
			bCandleFlamesWanted = false;
			SetCandleFlamesActive(false);
		}
		if (CandelabraGlowLight && CandelabraGlowLight->IsVisible())
		{
			CandelabraGlowLight->SetIntensity(0.f);
			CandelabraGlowLight->SetVisibility(false);
		}
		return;
	}

	// Distance-gated Niagara tick + subtle 13.3 Hz warm beeswax candlelight flicker using local multiplayer viewer (zero cost beyond 32 m!)
	FVector ViewerLoc = FVector::ZeroVector;
	const bool bHasViewer = GetLocalViewerLocation(ViewerLoc);
	const bool bPrevWanted = bCandleFlamesWanted;
	if (!bHasViewer)
	{
		bCandleFlamesWanted = false;
	}
	else
	{
		const double DistSq = FVector::DistSquared(ViewerLoc, GetActorLocation());
		if (DistSq <= CandleFlameOnDistSq)
		{
			bCandleFlamesWanted = true;
		}
		else if (DistSq >= CandleFlameOffDistSq)
		{
			bCandleFlamesWanted = false;
		}
	}
	if (bCandleFlamesWanted != bPrevWanted)
	{
		SetCandleFlamesActive(bCandleFlamesWanted);
	}

	if (!CandelabraGlowLight)
	{
		return;
	}
	if (!bCandleFlamesWanted)
	{
		if (CandelabraGlowLight->IsVisible())
		{
			CandelabraGlowLight->SetVisibility(false);
		}
		return;
	}
	if (!CandelabraGlowLight->IsVisible())
	{
		CandelabraGlowLight->SetVisibility(true);
	}

	// 13.3 Hz throttled flicker update (avoids redundant per-frame light proxy churn)
	CandleFlickerClock += DeltaSeconds;
	CandleFlickerAccumulator += DeltaSeconds;
	if (CandleFlickerAccumulator >= 0.075f)
	{
		CandleFlickerAccumulator = 0.f;
		const float Wave =
			0.92f
			+ 0.08f * FMath::Sin(CandleFlickerClock * 7.3f)
			+ 0.05f * FMath::Sin(CandleFlickerClock * 13.7f + 1.1f);
		CandelabraGlowLight->SetIntensity(CandelabraBaseIntensity * Wave);
	}
}

float ACandleHuskMonster::GetMinerStandardBaseReachCM() const
{
	return MonsterCombatTuning::AttackDistance(MonsterCombatTuning::LongMeleeRange);
}

float ACandleHuskMonster::GetMinerStandardEffectiveReachCM() const
{
	return GetMinerStandardBaseReachCM() + StandardMeleeReachGraceCM;
}

float ACandleHuskMonster::GetTargetBodyRadius(const AActor* Actor) const
{
	if (!IsValid(Actor)) return 0.f;
	const APawn* AsPawn = Cast<APawn>(Actor);
	if (!AsPawn) return 0.f;
	const APawn* Body = MonsterTargeting::ContactBody(AsPawn);
	if (!IsValid(Body)) Body = AsPawn;
	if (const ACharacter* CharBody = Cast<ACharacter>(Body))
	{
		if (const UCapsuleComponent* Cap = CharBody->GetCapsuleComponent())
		{
			return FMath::Max(0.f, Cap->GetScaledCapsuleRadius());
		}
	}
	return FMath::Max(0.f, Body->GetSimpleCollisionRadius());
}

float ACandleHuskMonster::GetSurfaceDist2D(const AActor* Actor) const
{
	if (!IsValid(Actor)) return FLT_MAX;
	const FVector MyLoc = GetActorLocation();
	const FVector Aim = VillageDefenseCombat::Aim(Actor, MyLoc);
	const float RawDist2D = FVector::Dist2D(Aim, MyLoc);
	// VillageDefenseCombat::Aim already returns surface point for non-pawn barricades; subtract capsule radius for pawns.
	const float Radius = Cast<APawn>(Actor) ? GetTargetBodyRadius(Actor) : 0.f;
	return FMath::Max(0.f, RawDist2D - Radius);
}

bool ACandleHuskMonster::HasPolearmMeleeSight(const AActor* Actor) const
{
	if (!IsValid(Actor) || !GetWorld()) return false;
	const double Now = GetWorld()->GetTimeSeconds();
	const FVector MyLoc = GetActorLocation();
	const FVector TargetLoc = Actor->GetActorLocation();
	if (CachedSightTarget.Get() == Actor && (Now - CachedSightAt) >= 0.0 && (Now - CachedSightAt) < 0.06
		&& FVector::DistSquared(MyLoc, CachedSightMyLoc) < 16.f
		&& FVector::DistSquared(TargetLoc, CachedSightTargetLoc) < 16.f)
	{
		return bCachedSightResult;
	}

	FCollisionQueryParams Params(SCENE_QUERY_STAT(CandleHuskMeleeSight), false, this);
	Params.AddIgnoredActor(Actor);
	if (const APawn* Body = MonsterTargeting::ContactBody(Cast<APawn>(Actor)))
	{
		Params.AddIgnoredActor(Body);
	}
	Actor->ForEachAttachedActors([&Params](AActor* Child)
	{
		if (Child) Params.AddIgnoredActor(Child);
		return true;
	});

	const FVector Aim = VillageDefenseCombat::Aim(Actor, MyLoc);
	auto RayClear = [&](const FVector& Start) -> bool
	{
		FHitResult Hit;
		if (!GetWorld()->LineTraceSingleByChannel(Hit, Start, Aim, ECC_Visibility, Params)) return true;
		const AActor* Blocker = Hit.GetActor();
		if (!Blocker) return false;
		if (Blocker == Actor || Blocker->GetOwner() == Actor || Blocker->GetAttachParentActor() == Actor) return true;
		if (const APawn* BlockerPawn = Cast<APawn>(Blocker); BlockerPawn && !BlockerPawn->IsPlayerControlled() && BlockerPawn->FindComponentByClass<UMonsterCombatComponent>())
		{
			return true;
		}
		if (Blocker->GetClass()->GetFName() == FName(TEXT("DungeonRandomEventNode")))
		{
			return true;
		}
		return false;
	};

	// Miner-standard dual-ray check: chest height (+48 cm) with eye-height (+76 cm) fallback
	const bool bClear = RayClear(MyLoc + FVector(0.f, 0.f, 48.f))
		|| RayClear(MyLoc + FVector(0.f, 0.f, 76.f));

	CachedSightTarget = Actor;
	CachedSightAt = Now;
	CachedSightMyLoc = MyLoc;
	CachedSightTargetLoc = TargetLoc;
	bCachedSightResult = bClear;
	return bClear;
}

float ACandleHuskMonster::GetMonsterStopRange() const
{
	// Match AMinerZombie::MinerCombatStoppingRange(): 245 cm (Base 285 - 40), tightening to 95 cm around corners when sight is occluded!
	if (const APawn* CurTarget = GetMonsterTarget(); IsValid(CurTarget) && !HasPolearmMeleeSight(CurTarget))
	{
		return 120.f;
	}
	return FMath::Max(160.f, GetMinerStandardBaseReachCM() - 40.f);
}

bool ACandleHuskMonster::CanStartGroundThrustCharge() const
{
	const UCharacterMovementComponent* Move = GetCharacterMovement();
	if (!Move || !Move->IsMovingOnGround()) return false;
	if (const UCombatStatusFormula* Status = Combat ? Combat->ResolveStatusComponent() : FindComponentByClass<UCombatStatusFormula>())
	{
		if (Status->BlocksMovement()) return false;
	}
	return true;
}

void ACandleHuskMonster::RestoreChargeWalkSpeed()
{
	if (bChargeSpeedOverrideActive)
	{
		bChargeSpeedOverrideActive = false;
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			Move->MaxWalkSpeed = ChaseMoveSpeed;
			Move->bOrientRotationToMovement = true;
			// Damp residual charge inertia cleanly so recovery never ice-skates past the target
			Move->Velocity.X *= 0.25f;
			Move->Velocity.Y *= 0.25f;
		}
	}
}

void ACandleHuskMonster::OnAttackStarted(ELanternHuskAttackKind Kind, double Now)
{
	Super::OnAttackStarted(Kind, Now);
	ChargeThrustHitMask = 0;
	bDoubleThrustHit2Reset = false;
	ChargeSteerMemory.Reset();
	RestoreChargeWalkSpeed();

	switch (Kind)
	{
	case ELanternHuskAttackKind::CandleChargeThrustC3:
	case ELanternHuskAttackKind::CandleChargeThrustC4:
		NextChargeThrustAt = Now + ChargeThrustCooldown;
		break;

	case ELanternHuskAttackKind::CandleBurstDoubleThrust:
		NextDoubleThrustAt = Now + DoubleThrustCooldown;
		break;

	default:
		break;
	}
}

void ACandleHuskMonster::OnAttackEndedOrInterrupted()
{
	RestoreChargeWalkSpeed();
	ChargeThrustHitMask = 0;
	bDoubleThrustHit2Reset = false;
	Super::OnAttackEndedOrInterrupted();
}

UAnimSequence* ACandleHuskMonster::GetClipFor(ELanternHuskAttackKind Kind) const
{
	switch (Kind)
	{
	case ELanternHuskAttackKind::CandleChargeThrustC3:
		return ChargeThrustC3Clip ? ChargeThrustC3Clip.Get() : AttackRightHookClip.Get();
	case ELanternHuskAttackKind::CandleChargeThrustC4:
		return ChargeThrustC4Clip ? ChargeThrustC4Clip.Get() : (ChargeThrustC3Clip ? ChargeThrustC3Clip.Get() : AttackRightHookClip.Get());
	case ELanternHuskAttackKind::CandleBurstDoubleThrust:
		return BurstDoubleThrustClip ? BurstDoubleThrustClip.Get() : AttackRightHookClip.Get();
	default:
		return Super::GetClipFor(Kind);
	}
}

float ACandleHuskMonster::GetDurationFor(ELanternHuskAttackKind Kind) const
{
	if (const UAnimSequence* Clip = GetClipFor(Kind))
	{
		const float Len = Clip->GetPlayLength();
		if (Len > 0.1f) return Len;
	}
	switch (Kind)
	{
	case ELanternHuskAttackKind::CandleChargeThrustC3:
	case ELanternHuskAttackKind::CandleChargeThrustC4:
		return 2.25f;
	case ELanternHuskAttackKind::CandleBurstDoubleThrust:
		return 1.75f;
	case ELanternHuskAttackKind::RightHookSlash:
		return 1.15f;
	default:
		return Super::GetDurationFor(Kind);
	}
}

bool ACandleHuskMonster::SelectAttackFor(APawn* Candidate, ELanternHuskAttackKind& OutKind) const
{
	if (!IsValid(Candidate) || IsMonsterDead() || IsMonsterBusy() || IsMonsterControlled()) return false;
	const double Now = ServerClock();
	if (Now < NextAnyAttackAt) return false;

	const FVector Aim = VillageDefenseCombat::Aim(Candidate, GetActorLocation());
	const float AbsDZ = FMath::Abs(Aim.Z - GetActorLocation().Z);
	if (AbsDZ > 220.f) return false;

	const float SurfaceDist2D = GetSurfaceDist2D(Candidate);
	const bool bInVertical = (AbsDZ <= PolearmVerticalToleranceCM);
	const bool bHasMeleeSight = bInVertical && HasPolearmMeleeSight(Candidate);

	// Allow proactive melee breaking of player IceWalls or VillageDefense barricades blocking our polearm path
	// (matches AMinerZombie::CanMinerAttackTarget so Husk never stalls behind an IceWall!)
	const bool bIceWallInDoubleRange = (IceWallCombat::BlockingWall(this, Candidate, DoubleThrustTriggerRange) != nullptr);
	const bool bIceWallInSweepRange  = (IceWallCombat::BlockingWall(this, Candidate, RightHookTriggerRange) != nullptr);
	const AVillageDefenseSection* BlockingBarricade = VillageDefenseCombat::Blocking(this, Candidate);
	const float BarricadeDist2D = BlockingBarricade ? GetSurfaceDist2D(BlockingBarricade) : FLT_MAX;
	const bool bBarricadeInDoubleRange = (BlockingBarricade && BarricadeDist2D <= DoubleThrustTriggerRange);
	const bool bBarricadeInSweepRange  = (BlockingBarricade && BarricadeDist2D <= RightHookTriggerRange);

	const bool bCanDoubleThrust = (
		((bHasMeleeSight && SurfaceDist2D <= DoubleThrustTriggerRange) || bIceWallInDoubleRange || bBarricadeInDoubleRange)
		&& Now >= NextDoubleThrustAt);
	const bool bCanRightSweep = (
		((bHasMeleeSight && SurfaceDist2D <= RightHookTriggerRange) || bIceWallInSweepRange || bBarricadeInSweepRange)
		&& Now >= NextRightHookAt);
	const bool bCanChargeThrust = (
		bHasMeleeSight
		&& SurfaceDist2D >= ChargeThrustMinRange
		&& SurfaceDist2D <= ChargeThrustMaxRange
		&& Now >= NextChargeThrustAt
		&& CanStartGroundThrustCharge());
	const bool bCanOrb = (
		SurfaceDist2D >= OrbMinRange
		&& SurfaceDist2D <= OrbMaxRange
		&& Now >= NextOrbAt
		&& HasOrbLineOfSight(Candidate));

	// 1. Close range (<= 275 cm Miner standard): prioritize B4 2-hit burst double thrust (65%) + fast candelabra sweep (35%)
	if (bCanDoubleThrust && bCanRightSweep)
	{
		OutKind = (FMath::FRand() < 0.65f)
			? ELanternHuskAttackKind::CandleBurstDoubleThrust
			: ELanternHuskAttackKind::RightHookSlash;
		return true;
	}
	if (bCanDoubleThrust)
	{
		OutKind = ELanternHuskAttackKind::CandleBurstDoubleThrust;
		return true;
	}
	if (bCanRightSweep)
	{
		OutKind = ELanternHuskAttackKind::RightHookSlash;
		return true;
	}

	// 2. Mid-range (240..880 cm): signature 2-handed horizontal 5-hit charge thrust, 50/50 random C3 / C4!
	if (bCanChargeThrust)
	{
		OutKind = (FMath::FRand() < 0.5f)
			? ELanternHuskAttackKind::CandleChargeThrustC3
			: ELanternHuskAttackKind::CandleChargeThrustC4;
		return true;
	}

	// 3. Long range (360..1500 cm): head cold-blue arcane orb (5s slow)
	if (bCanOrb)
	{
		OutKind = ELanternHuskAttackKind::HeadArcaneOrb;
		return true;
	}
	return false;
}

void ACandleHuskMonster::StepGroundSteeredThrust(float PeakSpeedCM, float EnvAlpha, float YawInterpSpeed, float DeltaSeconds)
{
	if (!HasAuthority() || !GetWorld()) return;
	UCharacterMovementComponent* Move = GetCharacterMovement();
	if (!Move || !Move->IsMovingOnGround() || EnvAlpha <= 0.01f)
	{
		RestoreChargeWalkSpeed();
		return;
	}
	if (const UCombatStatusFormula* Status = Combat ? Combat->ResolveStatusComponent() : FindComponentByClass<UCombatStatusFormula>())
	{
		if (Status->BlocksMovement())
		{
			RestoreChargeWalkSpeed();
			return;
		}
	}

	APawn* Victim = GetMonsterTarget();
	FVector DesiredDir = GetActorForwardVector().GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
	float CloseBrakeAlpha = 1.f;
	if (IsValid(Victim))
	{
		const FVector Aim = VillageDefenseCombat::Aim(Victim, GetActorLocation());
		const FVector ToTarget = Aim - GetActorLocation();
		if (ToTarget.SizeSquared2D() > 64.f)
		{
			DesiredDir = ToTarget.GetSafeNormal2D(UE_SMALL_NUMBER, DesiredDir);
		}
		// Smoothly brake forward surge inside close contact range so CandleHusk never grinds/moonwalks against target's capsule!
		const float SurfaceDist2D = GetSurfaceDist2D(Victim);
		CloseBrakeAlpha = FMath::Clamp((SurfaceDist2D - CloseChargeBrakeCM) / 38.f, 0.f, 1.f);
	}

	const double Now = GetWorld()->GetTimeSeconds();
	const FVector SteerDir = MonsterContextSteering::ComputeGroundSteeringDir(
		this,
		DesiredDir,
		Victim,
		ChargeSteerMemory,
		Now,
		175.f,
		/*bCheckCliffs=*/true,
		/*bApplyCrowdSeparation=*/true);

	if (SteerDir.IsNearlyZero() || CloseBrakeAlpha <= 0.02f)
	{
		RestoreChargeWalkSpeed();
		return;
	}

	bChargeSpeedOverrideActive = true;
	// Disable auto-orient during steered thrust so Move->bOrientRotationToMovement NEVER fights SetActorRotation
	// or twists the lance corridor sideways when grazing allies/pillars! Restored cleanly in RestoreChargeWalkSpeed().
	Move->bOrientRotationToMovement = false;
	Move->MaxWalkSpeed = FMath::Max(60.f, PeakSpeedCM * EnvAlpha * CloseBrakeAlpha);
	UMonsterCharacterMovementComponent::GuardTravel(this, .16f);
	AddMovementInput(SteerDir, 1.f);

	if (YawInterpSpeed > 0.f)
	{
		// Aim lance smoothly toward DesiredDir (target) rather than sideways detour vector so spear & hitbox stay 1:1!
		const FRotator NextRot = FMath::RInterpTo(GetActorRotation(), FRotator(0.f, DesiredDir.Rotation().Yaw, 0.f), DeltaSeconds, YawInterpSpeed);
		SetActorRotation(NextRot);
	}
}

void ACandleHuskMonster::EvaluatePolearmCorridorHit(
	float EffectiveReachCM,
	float HalfWidthCM,
	float DamageMultiplier,
	float KnockbackSpeed,
	float KnockbackLift,
	bool bResetHitSet)
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World) return;

	TSet<TWeakObjectPtr<AActor>>& HitActors = GetMeleeHitActors();
	if (bResetHitSet)
	{
		HitActors.Reset();
		bContactSoundSent = false;
	}

	const FVector Origin = GetActorLocation();
	const FVector Forward2D = GetActorForwardVector().GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
	const FVector Right2D(-Forward2D.Y, Forward2D.X, 0.f);
	const float RawDmg = MonsterDamageBalance::Limit(PhysicalAttack * DamageMultiplier, 88.f);

	// 1. Intercept player IceWall blocking our polearm thrust corridor (Miner-standard IceWallCombat contract)
	APawn* PrimaryTarget = GetMonsterTarget();
	if (AFPSIceWall* Wall = IceWallCombat::BlockingWall(this, PrimaryTarget, EffectiveReachCM, 0.42f))
	{
		if (!HitActors.Contains(Wall))
		{
			HitActors.Add(Wall);
			IceWallCombat::ApplyMelee(this, PrimaryTarget, EffectiveReachCM, RawDmg * 1.2f, 0.42f);
		}
	}

	// 2. Intercept VillageDefense barricade blocking direct contact
	if (IsValid(PrimaryTarget))
	{
		if (AVillageDefenseSection* Barricade = VillageDefenseCombat::Blocking(this, PrimaryTarget))
		{
			if (!HitActors.Contains(Barricade) && GetSurfaceDist2D(Barricade) <= EffectiveReachCM)
			{
				HitActors.Add(Barricade);
				const FVector Aim = VillageDefenseCombat::Aim(Barricade, Origin);
				const FVector Dir2D = (Aim - Origin).GetSafeNormal2D(UE_SMALL_NUMBER, Forward2D);
				FHitResult Hit(Barricade, Cast<UPrimitiveComponent>(Barricade->GetRootComponent()), Aim, -Dir2D);
				Hit.TraceStart = Origin + FVector(0.f, 0.f, 60.f);
				Hit.TraceEnd = Aim;
				UGameplayStatics::ApplyPointDamage(Barricade, RawDmg, Dir2D, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());
				if (GetMonsterState() != ELanternHuskState::Attack || IsMonsterDead()) return;
			}
		}
	}

	// 3. Gather & evaluate every living opponent inside the 180 cm candelabra lance corridor
	TArray<APawn*> Candidates;
	MonsterTargeting::GatherAreaOpponents(World, Origin, EffectiveReachCM + 85.f, Candidates);

	for (APawn* Victim : Candidates)
	{
		if (!IsValid(Victim) || MonsterTargeting::IsDownedArtisan(Victim) || HitActors.Contains(Victim)) continue;

		const FVector Aim = VillageDefenseCombat::Aim(Victim, Origin);
		const FVector Delta = Aim - Origin;
		if (FMath::Abs(Delta.Z) > PolearmVerticalToleranceCM) continue;

		const FVector Delta2D(Delta.X, Delta.Y, 0.f);
		const float BodyRadius = GetTargetBodyRadius(Victim);
		const float ProjFwd = FVector::DotProduct(Delta2D, Forward2D);
		const float ProjRight = FMath::Abs(FVector::DotProduct(Delta2D, Right2D));

		// Corridor check with capsule surface subtraction (Miner-standard reach + candelabra 5-wick crown width!)
		if (ProjFwd < -22.f || (ProjFwd - BodyRadius) > EffectiveReachCM) continue;
		if (ProjRight > (HalfWidthCM + BodyRadius)) continue;
		if (!HasPolearmMeleeSight(Victim)) continue;

		HitActors.Add(Victim);

		const FVector Dir2D = Delta2D.GetSafeNormal(UE_SMALL_NUMBER, Forward2D);
		const UFPSCombatHealthComponent* Vitals = Victim->FindComponentByClass<UFPSCombatHealthComponent>();
		const float HealthBefore = Vitals ? Vitals->Health : 0.f;
		const FVector ContactPt = Aim - Dir2D * FMath::Min(18.f, BodyRadius * 0.5f);
		FHitResult Hit(Victim, Cast<UPrimitiveComponent>(Victim->GetRootComponent()), ContactPt, -Dir2D);
		Hit.TraceStart = Origin + FVector(0.f, 0.f, 65.f);
		Hit.TraceEnd = ContactPt;

		const float Applied = UGameplayStatics::ApplyPointDamage(
			Victim, RawDmg, Dir2D, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());

		// Player parry synchronously invokes InterruptMonsterAttack -> abort remaining ticks cleanly!
		if (GetMonsterState() != ELanternHuskState::Attack || IsMonsterDead()) return;

		if (Vitals ? Vitals->Health < HealthBefore : Applied > 0.f)
		{
			SoundMeleeContact(ContactPt, bResetHitSet
				? (ChargeThrustHitMask & (1u << (NumChargeThrustHits - 1))) != 0
				: bDoubleThrustHit2Reset);
		}
		const bool bConnected = Vitals ? (!Vitals->IsDead() && Vitals->Health < HealthBefore) : (Applied > 0.f);
		if (IsValid(Victim) && bConnected && KnockbackSpeed > 1.f)
		{
			if (ACharacter* VictimChar = Cast<ACharacter>(Victim))
			{
				VictimChar->LaunchCharacter(Dir2D * KnockbackSpeed + FVector(0.f, 0.f, KnockbackLift), false, false);
			}
		}
	}
}

void ACandleHuskMonster::EvaluatePolearmArcHit(
	float EffectiveReachCM,
	float HalfArcDeg,
	float DamageMultiplier,
	float KnockbackSpeed,
	float KnockbackLift)
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World) return;

	TSet<TWeakObjectPtr<AActor>>& HitActors = GetMeleeHitActors();
	const FVector Origin = GetActorLocation();
	const FVector Forward2D = GetActorForwardVector().GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
	const float CosLimit = FMath::Cos(FMath::DegreesToRadians(HalfArcDeg));
	const float RawDmg = MonsterDamageBalance::Limit(PhysicalAttack * DamageMultiplier, 88.f);

	APawn* PrimaryTarget = GetMonsterTarget();
	if (AFPSIceWall* Wall = IceWallCombat::BlockingWall(this, PrimaryTarget, EffectiveReachCM, 0.38f))
	{
		if (!HitActors.Contains(Wall))
		{
			HitActors.Add(Wall);
			IceWallCombat::ApplyMelee(this, PrimaryTarget, EffectiveReachCM, RawDmg * 1.2f, 0.38f);
		}
	}

	if (IsValid(PrimaryTarget))
	{
		if (AVillageDefenseSection* Barricade = VillageDefenseCombat::Blocking(this, PrimaryTarget))
		{
			if (!HitActors.Contains(Barricade) && GetSurfaceDist2D(Barricade) <= EffectiveReachCM)
			{
				HitActors.Add(Barricade);
				const FVector Aim = VillageDefenseCombat::Aim(Barricade, Origin);
				const FVector Dir2D = (Aim - Origin).GetSafeNormal2D(UE_SMALL_NUMBER, Forward2D);
				FHitResult Hit(Barricade, Cast<UPrimitiveComponent>(Barricade->GetRootComponent()), Aim, -Dir2D);
				Hit.TraceStart = Origin + FVector(0.f, 0.f, 65.f);
				Hit.TraceEnd = Aim;
				UGameplayStatics::ApplyPointDamage(Barricade, RawDmg, Dir2D, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());
				if (GetMonsterState() != ELanternHuskState::Attack || IsMonsterDead()) return;
			}
		}
	}

	TArray<APawn*> Candidates;
	MonsterTargeting::GatherAreaOpponents(World, Origin, EffectiveReachCM + 85.f, Candidates);

	for (APawn* Victim : Candidates)
	{
		if (!IsValid(Victim) || MonsterTargeting::IsDownedArtisan(Victim) || HitActors.Contains(Victim)) continue;

		const FVector Aim = VillageDefenseCombat::Aim(Victim, Origin);
		const FVector Delta = Aim - Origin;
		if (FMath::Abs(Delta.Z) > PolearmVerticalToleranceCM) continue;

		const float SurfaceDist2D = GetSurfaceDist2D(Victim);
		float EnvelopeGap = SurfaceDist2D;
		float EffectiveSweepReach = EffectiveReachCM;
		if (const auto* ContactSub = World->GetSubsystem<UEntityContactSubsystem>())
		{
			float MonsterExt = 0.f, TargetR = 0.f;
			EnvelopeGap = ContactSub->ComputeEnvelopeSurfaceGap(this, Victim, &MonsterExt, &TargetR);
			EffectiveSweepReach = FMath::Max(EffectiveReachCM, MonsterExt + 135.f);
		}
		if (SurfaceDist2D > EffectiveSweepReach) continue;

		const FVector Dir2D = Delta.GetSafeNormal2D(UE_SMALL_NUMBER, Forward2D);
		if (EnvelopeGap > 55.f && FVector::DotProduct(Forward2D, Dir2D) < CosLimit) continue;
		if (!HasPolearmMeleeSight(Victim)) continue;

		HitActors.Add(Victim);

		const UFPSCombatHealthComponent* Vitals = Victim->FindComponentByClass<UFPSCombatHealthComponent>();
		const float HealthBefore = Vitals ? Vitals->Health : 0.f;
		const float BodyRadius = GetTargetBodyRadius(Victim);
		const FVector ContactPt = Aim - Dir2D * FMath::Min(18.f, BodyRadius * 0.5f);
		FHitResult Hit(Victim, Cast<UPrimitiveComponent>(Victim->GetRootComponent()), ContactPt, -Dir2D);
		Hit.TraceStart = Origin + FVector(0.f, 0.f, 65.f);
		Hit.TraceEnd = ContactPt;

		const float Applied = UGameplayStatics::ApplyPointDamage(
			Victim, RawDmg, Dir2D, Hit, GetController(), this, UEnemyMeleeDamage::StaticClass());

		if (GetMonsterState() != ELanternHuskState::Attack || IsMonsterDead()) return;

		if (Vitals ? Vitals->Health < HealthBefore : Applied > 0.f)
		{
			SoundMeleeContact(ContactPt, true);
		}
		const bool bConnected = Vitals ? (!Vitals->IsDead() && Vitals->Health < HealthBefore) : (Applied > 0.f);
		if (IsValid(Victim) && bConnected && KnockbackSpeed > 1.f)
		{
			if (ACharacter* VictimChar = Cast<ACharacter>(Victim))
			{
				VictimChar->LaunchCharacter(Dir2D * KnockbackSpeed + FVector(0.f, 0.f, KnockbackLift), false, false);
			}
		}
	}
}

void ACandleHuskMonster::StepActiveAttack(float PrevTime, float CurTime, float DeltaSeconds)
{
	const ELanternHuskAttackKind Kind = GetActiveAttackKind();

	// ── 1. C3 / C4 Random 5-Hit Continuous Horizontal Charge Thrust ───────
	if (Kind == ELanternHuskAttackKind::CandleChargeThrustC3 || Kind == ELanternHuskAttackKind::CandleChargeThrustC4)
	{
		if (HasAuthority())
		{
			// Early windup alignment before committing lance line
			if (CurTime <= 0.36f && IsValid(GetMonsterTarget()))
			{
				FaceMonsterCombatTarget(GetMonsterTarget(), DeltaSeconds);
			}

			// Authority-driven context-steered ground charge (0.20s..1.66s) matching 60fps foot stride
			constexpr float ChargeStart = 0.20f;
			constexpr float RampInEnd   = 0.34f;
			constexpr float BrakeStart  = 1.46f;
			constexpr float ChargeEnd   = 1.66f;
			if (CurTime >= ChargeStart && CurTime <= ChargeEnd)
			{
				float EnvAlpha = 1.f;
				if (CurTime < RampInEnd)
				{
					EnvAlpha = FMath::SmoothStep(ChargeStart, RampInEnd, CurTime);
				}
				else if (CurTime > BrakeStart)
				{
					EnvAlpha = 1.f - FMath::SmoothStep(BrakeStart, ChargeEnd, CurTime);
				}
				const float YawRate = (CurTime <= 0.42f) ? 6.5f : 3.2f;
				StepGroundSteeredThrust(ChargeThrustSpeedCM, EnvAlpha, YawRate, DeltaSeconds);
			}
			else
			{
				RestoreChargeWalkSpeed();
			}

			// 5 continuous independent physical hit ticks across the charging thrust motion!
			const float EffectiveReach = GetMinerStandardEffectiveReachCM();
			for (int32 i = 0; i < NumChargeThrustHits; ++i)
			{
				const uint8 Bit = uint8(1u << i);
				if ((ChargeThrustHitMask & Bit) == 0 && CurTime >= ChargeThrustHitTimes[i])
				{
					ChargeThrustHitMask |= Bit;
					const bool bFinisher = (i == NumChargeThrustHits - 1);
					const float Mult = bFinisher ? ChargeThrustFinisherDamageMultiplier : ChargeThrustTickDamageMultiplier;
					const float KB   = bFinisher ? 560.f : 270.f;
					const float Lift = bFinisher ? 165.f : 110.f;
					EvaluatePolearmCorridorHit(EffectiveReach, ChargeThrustCorridorHalfWidthCM, Mult, KB, Lift, /*bResetHitSet=*/true);
					if (GetMonsterState() != ELanternHuskState::Attack || IsMonsterDead())
					{
						return;
					}
				}
			}
		}

		if (UFatZombieAnimInstance* Anim = GetLanternAnimInstance())
		{
			Anim->SetCombatTime(CurTime);
		}
		if (HasAuthority() && CurTime >= GetDurationFor(Kind))
		{
			SetState(IsValid(GetMonsterTarget()) ? ELanternHuskState::Chase : ELanternHuskState::Idle);
		}
		return;
	}

	// ── 2. V3.5 Fast Heavy-Impact Escalating 2-Hit Burst Double Thrust (1.75s) ──
	if (Kind == ELanternHuskAttackKind::CandleBurstDoubleThrust)
	{
		if (HasAuthority())
		{
			// Aim during crisp initial coil (<= 0.25s) AND re-aim cleanly during snappy mid-combo chamber (0.46s..0.68s)!
			const bool bCanAim = (CurTime <= 0.25f) || (CurTime >= 0.46f && CurTime <= 0.68f);
			if (bCanAim && IsValid(GetMonsterTarget()))
			{
				FaceMonsterCombatTarget(GetMonsterTarget(), DeltaSeconds);
			}

			// Two explosive ground-steered lunge pulses synchronized with deeper Hit 1 (+62cm) & Finisher Hit 2 (+79cm) whip-stabs
			if (CurTime >= 0.23f && CurTime <= 0.39f)
			{
				const float Alpha = 1.f - FMath::Abs((CurTime - 0.31f) / 0.08f);
				StepGroundSteeredThrust(315.f, FMath::Clamp(Alpha, 0.30f, 1.f), 3.0f, DeltaSeconds);
			}
			else if (CurTime >= 0.66f && CurTime <= 0.83f)
			{
				const float Alpha = 1.f - FMath::Abs((CurTime - 0.745f) / 0.085f);
				StepGroundSteeredThrust(405.f, FMath::Clamp(Alpha, 0.30f, 1.f), 3.0f, DeltaSeconds);
			}
			else
			{
				RestoreChargeWalkSpeed();
			}

			const float EffectiveReach = GetMinerStandardEffectiveReachCM();

			// Hit 1 fast whip-stab window (0.30s..0.43s)
			MonsterMeleeSpacing::Beat(this, GetMonsterTarget(), PrevTime, CurTime, DoubleThrustHit1Start, MonsterMeleeSpacing::EStep::Assist);
			MonsterMeleeSpacing::Beat(this, GetMonsterTarget(), PrevTime, CurTime, DoubleThrustHit2Start, MonsterMeleeSpacing::EStep::Assist, DoubleThrustHit1End);
			if (CurTime >= DoubleThrustHit1Start && PrevTime <= DoubleThrustHit1End)
			{
				EvaluatePolearmCorridorHit(
					EffectiveReach + 8.f,
					DoubleThrustCorridorHalfWidthCM,
					DoubleThrustHit1Multiplier,
					260.f,
					95.f,
					/*bResetHitSet=*/false);
				if (GetMonsterState() != ELanternHuskState::Attack || IsMonsterDead()) return;
			}

			// Reset hit set once during deep re-chamber pullback so Hit 2 is a 100% independent physical hit!
			if (!bDoubleThrustHit2Reset && CurTime >= DoubleThrustHit2Reset)
			{
				bDoubleThrustHit2Reset = true;
				bContactSoundSent = false;
				GetMeleeHitActors().Reset();
			}

			// Hit 2 deeper explosive finisher window (0.72s..0.89s)
			if (CurTime >= DoubleThrustHit2Start && PrevTime <= DoubleThrustHit2End)
			{
				EvaluatePolearmCorridorHit(
					EffectiveReach + 22.f,
					DoubleThrustCorridorHalfWidthCM + 6.f,
					DoubleThrustHit2Multiplier,
					520.f,
					160.f,
					/*bResetHitSet=*/false);
				if (GetMonsterState() != ELanternHuskState::Attack || IsMonsterDead()) return;
			}
		}

		if (UFatZombieAnimInstance* Anim = GetLanternAnimInstance())
		{
			Anim->SetCombatTime(CurTime);
		}
		if (HasAuthority() && CurTime >= GetDurationFor(Kind))
		{
			SetState(IsValid(GetMonsterTarget()) ? ELanternHuskState::Chase : ELanternHuskState::Idle);
		}
		return;
	}

	// ── 3. V3.5 Fast 2-Handed Wide Horizontal Polearm Whip-Sweep (1.15s, 0.12s 163° Cleave) ──
	if (Kind == ELanternHuskAttackKind::RightHookSlash)
	{
		if (HasAuthority())
		{
			if (CurTime <= 0.26f && IsValid(GetMonsterTarget()))
			{
				FaceMonsterCombatTarget(GetMonsterTarget(), DeltaSeconds);
			}
			// Crisp forward lunge commitment into the explosive 0.29..0.41s whip-cleave!
			if (CurTime >= 0.22f && CurTime <= 0.40f)
			{
				const float Alpha = 1.f - FMath::Abs((CurTime - 0.31f) / 0.09f);
				StepGroundSteeredThrust(195.f, FMath::Clamp(Alpha, 0.25f, 1.f), 2.5f, DeltaSeconds);
			}
			else
			{
				RestoreChargeWalkSpeed();
			}
			MonsterMeleeSpacing::Beat(this, GetMonsterTarget(), PrevTime, CurTime, RightHookHitStart, MonsterMeleeSpacing::EStep::Assist);
			if (CurTime >= RightHookHitStart && PrevTime <= RightHookHitEnd)
			{
				const float EffectiveReach = FMath::Max(RightHookHitRange, GetMinerStandardEffectiveReachCM());
				EvaluatePolearmArcHit(EffectiveReach, RightHookHalfArcDeg, RightHookDamageMultiplier, 400.f, 130.f);
				if (GetMonsterState() != ELanternHuskState::Attack || IsMonsterDead()) return;
			}
		}

		if (UFatZombieAnimInstance* Anim = GetLanternAnimInstance())
		{
			Anim->SetCombatTime(CurTime);
		}
		if (HasAuthority() && CurTime >= GetDurationFor(Kind))
		{
			SetState(IsValid(GetMonsterTarget()) ? ELanternHuskState::Chase : ELanternHuskState::Idle);
		}
		return;
	}

	// ── 4. HeadArcaneOrb (or any base fallback) ───────────────────────────
	Super::StepActiveAttack(PrevTime, CurTime, DeltaSeconds);
}
