#include "SteleCantorLord.h"

#include "DrownedNunWater.h"
#include "FatZombieAnimInstance.h"
#include "MonsterAIController.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterCorpseMeshComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterCombatTuning.h"
#include "MonsterCorpseRagdollComponent.h"
#include "MonsterRagdollPhysics.h"
#include "MonsterTargeting.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Movement/EntityBodyContact.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/DamageEvents.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StreamableManager.h"
#include "GameFramework/GameStateBase.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"

namespace
{
	bool IsSteleDedicatedServer(const AActor* Actor)
	{
		if (IsRunningDedicatedServer()) return true;
		if (!Actor) return false;
		if (Actor->GetNetMode() == NM_DedicatedServer) return true;
		if (const UWorld* World = Actor->GetWorld())
		{
			if (const UGameInstance* GI = World->GetGameInstance(); GI && GI->IsDedicatedServerInstance())
			{
				return true;
			}
		}
		return false;
	}
}

namespace SCAssets
{
	constexpr const TCHAR* Mesh       = TEXT("/Game/Monsters/SteleCantor/SK_SteleCantor.SK_SteleCantor");
	constexpr const TCHAR* WaterCache = TEXT("/Game/Monsters/SteleCantor/Water/DA_SC_AbyssFlow.DA_SC_AbyssFlow");
	constexpr const TCHAR* WaterMat   = TEXT("/Game/Monsters/SteleCantor/Materials/M_SC_AbyssFluid.M_SC_AbyssFluid");

	// Indexed 1:1 with clip slots loaded into ASteleCantorLord::Clips
	enum EClipSlot : int32
	{
		Clip_IdleClosed = 0,
		Clip_Walk,
		Clip_Chase,
		Clip_HitReact,
		Clip_StunLoop,
		Clip_Knockdown,
		Clip_GetUp,
		Clip_Death,
		Clip_WideCombo,
		Clip_WideSweepR,
		Clip_WideSweepL,
		Clip_AbyssSpraySweep,
		Clip_PounceWindup,
		Clip_PounceFlight,
		Clip_PouncePinSpray,
		Clip_PounceBackstep,
		Clip_Count
	};

	constexpr const TCHAR* ClipNames[Clip_Count] = {
		TEXT("A_SC_Idle_Closed"),
		TEXT("A_SC_Walk"),
		TEXT("A_SC_Chase"),
		TEXT("A_SC_HitReact"),
		TEXT("A_SC_Stun_Loop"),
		TEXT("A_SC_Knockdown"),
		TEXT("A_SC_GetUp"),
		TEXT("A_SC_Death"),
		TEXT("A_SC_Attack_WideSweep_Combo"),
		TEXT("A_SC_Attack_WideSweep"),
		TEXT("A_SC_Attack_WideSweep_L"),
		TEXT("A_SC_Attack_AbyssSpraySweep"),
		TEXT("A_SC_Pounce_Windup"),
		TEXT("A_SC_Pounce_Flight"),
		TEXT("A_SC_Pounce_PinSpray"),
		TEXT("A_SC_Pounce_Backstep"),
	};

	FSoftObjectPath ClipPath(int32 Slot)
	{
		const TCHAR* Name = ClipNames[Slot];
		return FSoftObjectPath(FString::Printf(TEXT("/Game/Monsters/SteleCantor/Animations/%s.%s"), Name, Name));
	}
}

ASteleCantorLord::ASteleCantorLord(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer.SetDefaultSubobjectClass<UMonsterCharacterMovementComponent>(ACharacter::CharacterMovementComponentName)
        .SetDefaultSubobjectClass<UMonsterCorpseMeshComponent>(ACharacter::MeshComponentName))
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(true);
	SetNetCullDistanceSquared(11000.f * 11000.f);

	// Standard anti-stuck AI contract: auto-possess by AMonsterAIController (auto-loads BT_Monster!)
	AIControllerClass = AMonsterAIController::StaticClass();
	AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;

	Combat = CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("CombatExecution"));
	CreateDefaultSubobject<UFPSStatusReplicationComponent>(TEXT("NetworkCombatStatus"));

	// Slim NavMesh-friendly root capsule (46x124 cm) decoupled from the 340 cm tall Immovable body envelope
	// registered in UEntityContactSubsystem -> passes all HedgeMaze arches & stele corridors with zero stuck!
	GetCapsuleComponent()->InitCapsuleSize(46.f, 124.f);
	GetCapsuleComponent()->CanCharacterStepUpOn = ECB_No;

	USkeletalMeshComponent* MeshComp = GetMesh();
	MeshComp->SetRelativeLocation(FVector(0.f, 0.f, -124.f));
	MeshComp->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
	MeshComp->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	MeshComp->SetCollisionObjectType(ECC_Pawn);
	MeshComp->SetCollisionResponseToAllChannels(ECR_Ignore);
	MeshComp->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	MeshComp->SetAnimInstanceClass(UFatZombieAnimInstance::StaticClass());
	MeshComp->bReceivesDecals = false;
	MeshComp->bAffectDistanceFieldLighting = false;
	MeshComp->bVisibleInRayTracing = false;
	MeshComp->bEnableUpdateRateOptimizations = true;
	MeshComp->SetBoundsScale(1.65f);

	BaseEyeHeight = 148.f;
	bUseControllerRotationYaw = false;

	// Powered Ragdoll V3 corpse physics component (Humanoid articulated rig + decaying SLERP muscle tone + hit-zone trauma!)
	Corpse = CreateDefaultSubobject<UMonsterCorpseRagdollComponent>(TEXT("Corpse"));
	Corpse->Rig = EMonsterCorpseRig::Humanoid;
	Corpse->OverrideMassKg = 165.f;
	Corpse->bAllowClientPresentation = true;
	Corpse->bEnableMuscleDecay = true;
	Corpse->MinimumPhysicsSeconds = 0.85f;
	Corpse->StableSeconds = 0.40f;

	// Explicit Boss NavAgentProps matching HandBrain (62x204) NavMesh profile so pathfinding works seamlessly in
	// BOTH DayNight_Lighting and HedgeMaze without shrinking or breaking corridors!
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->bOrientRotationToMovement = true;
		Move->MaxWalkSpeed = PatrolWalkSpeed;
		Move->RotationRate = FRotator(0.f, 320.f, 0.f);
		Move->bCanWalkOffLedges = false;
		Move->MaxStepHeight = 45.f;
		Move->bEnablePhysicsInteraction = false;
		Move->NavAgentProps.AgentRadius = 56.f;
		Move->NavAgentProps.AgentHeight = 204.f;
		Move->SetUpdateNavAgentWithOwnersCollisions(false);
	}

	// Approved FPSGAME Monster Water Surface (UDNWaterSurface + DNW2 20B/vert cache + Beer-Lambert HLSL shader)
	AbyssWater = CreateDefaultSubobject<UDNWaterSurface>(TEXT("AbyssFluidSurface"));
	AbyssWater->SetupAttachment(GetRootComponent());
	AbyssWater->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	AbyssWater->SetCanEverAffectNavigation(false);
	AbyssWater->SetCastShadow(false);
	AbyssWater->SetVisibility(false);
	AbyssWater->bVisibleInRayTracing = false;
	AbyssWater->bAffectDistanceFieldLighting = false;
	AbyssWater->bReceivesDecals = false;
	AbyssWater->SetCullDistance(5600.f);
	AbyssWater->bUseCustomLocalBounds = true;
	AbyssWater->CustomLocalBounds = FBox(FVector(-220.f, -860.f, -140.f), FVector(960.f, 860.f, 440.f));

	for (const FName Tag : {
		FName(TEXT("Enemy")),
		FName(TEXT("Lord")),
		FName(TEXT("SteleCantor")),
		FName(TEXT("Trait.Humanoid")),
		FName(TEXT("Trait.LargeBody")) })
	{
		Tags.AddUnique(Tag);
	}
}

void ASteleCantorLord::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	Out.AddUnique(FSoftObjectPath(SCAssets::Mesh));
	for (int32 i = 0; i < SCAssets::Clip_Count; ++i)
	{
		Out.AddUnique(SCAssets::ClipPath(i));
	}
	if (!bIncludeVisuals)
	{
		return;
	}
	Out.AddUnique(FSoftObjectPath(SCAssets::WaterCache));
	Out.AddUnique(FSoftObjectPath(SCAssets::WaterMat));
	GatherCantorAudio(Out);
}

void ASteleCantorLord::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ASteleCantorLord, Health);
	DOREPLIFETIME(ASteleCantorLord, MaxHealth);
	DOREPLIFETIME(ASteleCantorLord, Motion);
	DOREPLIFETIME(ASteleCantorLord, ReplicatedDeathHitZone);
	DOREPLIFETIME(ASteleCantorLord, ReplicatedDeathImpulseDir);
}

FVector ASteleCantorLord::GetPawnViewLocation() const
{
	return GetActorLocation() + FVector(0.f, 0.f, BaseEyeHeight);
}

bool ASteleCantorLord::IsWeakpointHit(const FHitResult& Hit) const
{
	const FName Bone = Hit.BoneName;
	if (Bone.IsNone()) return false;
	return Bone == TEXT("head")
		|| Bone == TEXT("head_split_l")
		|| Bone == TEXT("head_split_r")
		|| Bone == TEXT("neck_01")
		|| Bone == TEXT("chasm_core");
}

float ASteleCantorLord::ApplyArenaMistHeal(float Amount)
{
	if (!HasAuthority() || IsMonsterDead() || !FMath::IsFinite(Amount) || Amount <= 0.f || Health >= MaxHealth)
	{
		return 0.f;
	}
	const float Before = Health;
	Health = FMath::Min(MaxHealth, Health + Amount);
	const float Healed = FMath::Max(0.f, Health - Before);
	if (Healed > 0.f)
	{
		ForceNetUpdate();
	}
	return Healed;
}

double ASteleCantorLord::Clock() const
{
	const UWorld* World = GetWorld();
	if (!World) return 0.0;
	const double LocalTime = World->GetTimeSeconds();
	const AGameStateBase* GS = World->GetGameState();
	const double Global = GS ? GS->GetServerWorldTimeSeconds() : LocalTime;
	if (HasAuthority() || SampleAt < 0.0) return Global;
	const double Snap = Motion.Start + Motion.ElapsedMs * 0.001 + FMath::Max(0.0, LocalTime - SampleAt);
	return FMath::Clamp(Global, Snap, Snap + 0.135);
}

bool ASteleCantorLord::IsAttackAction(ESteleCantorAction A) const
{
	return A >= ESteleCantorAction::WideCombo;
}

void ASteleCantorLord::BeginPlay()
{
	HomeLocation = GetActorLocation();
	if (HasAuthority())
	{
		Health = MaxHealth = FMath::Max(1.f, MaxHealth * float(MonsterCoreStats::HealthMultiplier()));
		Motion.Start = Clock();
		// Mild initial grace before opening with long-range specials so player sees the closed statue awaken!
		const double Now = Clock();
		NextWideSprayAt = Now + 2.5;
		NextPounceAt = Now + 5.5;
	}
	Super::BeginPlay();

	// Apply Layer 1 capsule discipline & register explicit Immovable body envelope + client-only HeadCamShield
	UEntityContactSubsystem::ApplyLayer1CapsuleDiscipline(this);
	if (UWorld* World = GetWorld())
	{
		if (UEntityContactSubsystem* Contacts = World->GetSubsystem<UEntityContactSubsystem>())
		{
			const FEntityBodyProfile Profile = UEntityContactSubsystem::BuildDefaultProfile(this);
			if (Profile.bEnabled)
			{
				Contacts->RegisterEntity(this, Profile);
			}
		}
	}

	GetMesh()->AddTickPrerequisiteActor(this);
	TArray<FSoftObjectPath> Paths;
	const bool bLoadVisuals = !IsSteleDedicatedServer(this);
	GatherAssetPaths(Paths, bLoadVisuals);
	const bool bAllResident = !Paths.ContainsByPredicate([](const FSoftObjectPath& P)
	{
		const UObject* Obj = P.ResolveObject();
		return !Obj || Obj->HasAnyFlags(RF_NeedLoad | RF_NeedPostLoad);
	});
	if (bAllResident)
	{
		AssetsReady();
	}
	else
	{
		#if WITH_EDITOR
		// The standalone combat commandlet has no engine frame loop for deferred streamable delegates.
		if (IsRunningCommandlet() && FParse::Param(FCommandLine::Get(),TEXT("LiveMelee")))
		{
		    Loading=UAssetManager::GetStreamableManager().RequestSyncLoad(Paths);
		    AssetsReady();
		    return;
		}
		#endif
		Loading = UAssetManager::GetStreamableManager().RequestAsyncLoad(
			Paths, FStreamableDelegate::CreateUObject(this, &ASteleCantorLord::AssetsReady));
	}
}

void ASteleCantorLord::EndPlay(const EEndPlayReason::Type Reason)
{
	StopCantorAudio();
	CancelPounceState(true);
	if (AbyssWater) AbyssWater->ClearSurface();
	if (UWorld* World = GetWorld())
	{
		if (UEntityContactSubsystem* Contacts = World->GetSubsystem<UEntityContactSubsystem>())
		{
			Contacts->UnregisterEntity(this);
		}
	}
	if (Loading) Loading->CancelHandle();
	Loading.Reset();
	Super::EndPlay(Reason);
}

void ASteleCantorLord::AssetsReady()
{
	if (IsActorBeingDestroyed()) return;
	USkeletalMesh* Skin = Cast<USkeletalMesh>(FSoftObjectPath(SCAssets::Mesh).ResolveObject());
	if (!Skin)
	{
		UE_LOG(LogTemp, Error, TEXT("SteleCantor: missing %s"), SCAssets::Mesh);
		return;
	}

	Clips.SetNum(SCAssets::Clip_Count);
	for (int32 i = 0; i < SCAssets::Clip_Count; ++i)
	{
		Clips[i] = Cast<UAnimSequence>(SCAssets::ClipPath(i).ResolveObject());
	}

	const bool bDedicated = IsSteleDedicatedServer(this);
	if (!bDedicated && AbyssWater)
	{
		AbyssWater->Cache = Cast<UDNWaterData>(FSoftObjectPath(SCAssets::WaterCache).ResolveObject());
		AbyssWater->CustomSampleRateHz = 60.f;
		if (UMaterialInterface* FluidMat = Cast<UMaterialInterface>(FSoftObjectPath(SCAssets::WaterMat).ResolveObject()))
		{
			AbyssWater->SetMaterial(0, FluidMat);
		}
	}

	// Derive exact facing automatically from imported foot->ball vector (immune to FBX axis conversion!)
	const FReferenceSkeleton& Ref = Skin->GetRefSkeleton();
	TArray<FTransform> Rest = Ref.GetRefBonePose();
	for (int32 i = 0; i < Rest.Num(); ++i)
	{
		if (Ref.GetParentIndex(i) >= 0) Rest[i] *= Rest[Ref.GetParentIndex(i)];
	}
	FVector Forward = FVector::ZeroVector;
	for (const TCHAR* Suffix : { TEXT("_l"), TEXT("_r") })
	{
		const int32 Foot = Ref.FindBoneIndex(FName(*(FString(TEXT("foot")) + Suffix)));
		const int32 Ball = Ref.FindBoneIndex(FName(*(FString(TEXT("ball")) + Suffix)));
		if (Foot != INDEX_NONE && Ball != INDEX_NONE)
		{
			Forward += (Rest[Ball].GetLocation() - Rest[Foot].GetLocation());
		}
	}
	if (!Forward.IsNearlyZero())
	{
		GetMesh()->SetRelativeRotation(FRotator(0.f, -Forward.Rotation().Yaw, 0.f));
	}
	CacheInitialMeshOffset(GetMesh()->GetRelativeLocation(), GetMesh()->GetRelativeRotation());
	GetMesh()->SetSkeletalMesh(Skin);
	GetMesh()->SetAnimInstanceClass(UFatZombieAnimInstance::StaticClass());
	GetMesh()->VisibilityBasedAnimTickOption = HasAuthority()
		? EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones
		: EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;

	if (!IsMonsterDead())
	{
		GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
	}
	if (Combat)
	{
		Combat->HitClip = Clips[SCAssets::Clip_HitReact];
		Combat->DizzyClip = Clips[SCAssets::Clip_StunLoop];
	}

	if (!bDedicated) BindCantorAudio();
	bLoaded = true;
	Loading.Reset();

	// Re-register with UEntityContactSubsystem now that SkeletalMesh bones exist so client-only HeadCamShield attaches!
	if (UWorld* World = GetWorld(); World && !IsMonsterDead())
	{
		if (UEntityContactSubsystem* Contacts = World->GetSubsystem<UEntityContactSubsystem>())
		{
			const FEntityBodyProfile Profile = UEntityContactSubsystem::BuildDefaultProfile(this);
			if (Profile.bEnabled)
			{
				Contacts->RegisterEntity(this, Profile);
			}
		}
	}

	Present(0.f);
}

bool ASteleCantorLord::IsMonsterControlled() const
{
	const UCombatStatusFormula* S = Combat ? Combat->ResolveStatusComponent() : nullptr;
	return Motion.Action == ESteleCantorAction::HitReact
		|| Motion.Action == ESteleCantorAction::Stun
		|| IsMonsterKnockedDown()
		|| (Combat && Combat->StunSecondsRemaining() > 0.f)
		|| (S && (S->IsFrozen() || S->IsPetrified() || S->IsStunned()));
}

bool ASteleCantorLord::IsMonsterBusy() const
{
	return !bLoaded || IsMonsterDead() || IsAttackAction(Motion.Action) || IsMonsterControlled();
}

bool ASteleCantorLord::GetMonsterVitals(float& OutHealth, float& OutMaxHealth, FText& OutName) const
{
	OutHealth = Health;
	OutMaxHealth = MaxHealth;
	OutName = DisplayName;
	return true;
}

void ASteleCantorLord::SetMonsterLocomotion(bool bMoving, bool bReturning)
{
	if (!HasAuthority() || IsMonsterBusy()) return;
	const bool bChasing = bMoving && !bReturning && Target.IsValid();
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->MaxWalkSpeed = bChasing ? ChaseRunSpeed : PatrolWalkSpeed;
	}
	const ESteleCantorAction Next = !bMoving
		? ESteleCantorAction::Idle
		: (bChasing ? ESteleCantorAction::Chase : ESteleCantorAction::Walk);
	if (Next != Motion.Action)
	{
		Enter(Next);
	}
}

void ASteleCantorLord::OnMonsterReachedHome()
{
	if (!HasAuthority() || IsMonsterDead()) return;
	Health = MaxHealth;
	if (Combat) Combat->ResetToughnessOnReturnHome();
	Target.Reset();
	AttackTarget.Reset();
	CancelPounceState(true);
	NextMeleeAt = 0.0;
	NextWideSprayAt = 0.0;
	NextPounceAt = 0.0;
	ForceNetUpdate();
	if (!IsMonsterControlled())
	{
		Enter(ESteleCantorAction::Idle);
	}
}

bool ASteleCantorLord::TryStartMonsterKnockdown(APawn* Attacker, const FVector& LaunchVelocity, float DownSeconds)
{
	if (!HasAuthority() || IsMonsterDead() || Motion.Action == ESteleCantorAction::PouncePinSpray)
	{
		return false;
	}
	CancelPounceState(true);
	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		Move->StopMovementImmediately();
		const FVector Bounded = LaunchVelocity.GetClampedToMaxSize(520.f);
		if (!Bounded.IsNearlyZero())
		{
			LaunchCharacter(FVector(Bounded.X, Bounded.Y, FMath::Clamp(Bounded.Z, 80.f, 260.f)), true, true);
		}
	}
	const float KdClipDur = Clips.IsValidIndex(SCAssets::Clip_Knockdown) && Clips[SCAssets::Clip_Knockdown]
		? Clips[SCAssets::Clip_Knockdown]->GetPlayLength() : 1.35f;
	DownEndsAt = Clock() + KdClipDur + FMath::Clamp(DownSeconds, 0.55f, 2.60f);
	Enter(ESteleCantorAction::Knockdown);
	return true;
}

void ASteleCantorLord::ExtendMonsterKnockdownControl(float Seconds)
{
	if (HasAuthority() && IsMonsterKnockedDown())
	{
		DownEndsAt = FMath::Max(DownEndsAt, Clock() + FMath::Max(0.2f, Seconds));
	}
}

void ASteleCantorLord::CancelMonsterAttack()
{
	if (!HasAuthority() || IsMonsterDead()) return;
	if (IsAttackAction(Motion.Action))
	{
		CancelPounceState(true);
		Enter(ESteleCantorAction::Idle);
	}
}

void ASteleCantorLord::InterruptMonsterAttack(float Seconds)
{
	if (!HasAuthority() || IsMonsterDead()) return;
	CancelPounceState(true);
	const UCombatStatusFormula* S = Combat ? Combat->ResolveStatusComponent() : nullptr;
	const bool bStun = (Combat && Combat->StunSecondsRemaining() > 0.f) || (S && S->IsStunned());
	UnlockAt = FMath::Max(UnlockAt, Clock() + FMath::Max(0.20f, Seconds));
	if (bStun && Motion.Action == ESteleCantorAction::Stun) return;
	Enter(bStun ? ESteleCantorAction::Stun : ESteleCantorAction::HitReact);
}

void ASteleCantorLord::FinishMonsterHitReaction()
{
	if (!HasAuthority() || IsMonsterDead()) return;
	if (Clock() >= UnlockAt && (Motion.Action == ESteleCantorAction::HitReact || Motion.Action == ESteleCantorAction::Stun))
	{
		Enter(ESteleCantorAction::Idle);
	}
}

void ASteleCantorLord::FaceMonsterCombatTarget(APawn* Candidate, float DeltaSeconds)
{
	if (!HasAuthority() || !IsValid(Candidate) || IsMonsterDead() || IsMonsterControlled() || IsAttackAction(Motion.Action))
	{
		return;
	}
	const FVector Delta = Candidate->GetActorLocation() - GetActorLocation();
	if (Delta.SizeSquared2D() > 1.0)
	{
		SetActorRotation(FRotator(0.f, FMath::FixedTurn(GetActorRotation().Yaw, Delta.Rotation().Yaw, 320.f * DeltaSeconds), 0.f));
	}
}

void ASteleCantorLord::Enter(ESteleCantorAction Next, int8 InBackstepSide)
{
	if (!HasAuthority() || Motion.Action == ESteleCantorAction::Death) return;

	MeleeHitSet.Reset();
	SprayLastTickByVictim.Reset();
	LastActionAge = 0.f;
	bHit1Consumed = false;
	bHit2Consumed = false;

	if (!IsAttackAction(Next))
	{
		AttackTarget.Reset();
	}

	const ESteleCantorAction PrevAction = Motion.Action;
	const bool bWasDownOrAirborne = (PrevAction == ESteleCantorAction::Knockdown
		|| PrevAction == ESteleCantorAction::DownLoop
		|| PrevAction == ESteleCantorAction::PounceFlight
		|| (GetCharacterMovement() && GetCharacterMovement()->IsFalling()));

	Motion.Action = Next;
	Motion.Start = Clock();
	Motion.ElapsedMs = 0;
	++Motion.Serial;
	Motion.Yaw = GetActorRotation().Yaw;
	const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 124.f;
	Motion.Origin = GetActorLocation() - FVector(0.f, 0.f, HalfH);
	Motion.Limits.Reset();
	Motion.BackstepSideSign = (InBackstepSide < 0) ? -1 : 1;
	Motion.FlightSeconds = FMath::Clamp(ActivePounceFlightSeconds, 0.35f, 1.25f);
	Motion.bImmediateRagdoll = (Next == ESteleCantorAction::Death) && bWasDownOrAirborne;
	if (Next == ESteleCantorAction::PounceFlight) bAwaitPounceLanding = true;
	else if (Next == ESteleCantorAction::PouncePinSpray || Next == ESteleCantorAction::Death)
		bAwaitPounceLanding = false;

	if (UCharacterMovementComponent* Move = GetCharacterMovement())
	{
		const bool bLoco = (Next <= ESteleCantorAction::Chase);
		Move->bOrientRotationToMovement = bLoco;
		if (Next >= ESteleCantorAction::HitReact && Next != ESteleCantorAction::PounceFlight && Next != ESteleCantorAction::Knockdown)
		{
			if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
			{
				AI->StopMovement();
			}
			if (Move->IsMovingOnGround())
			{
				Move->StopMovementImmediately();
			}
		}
	}

	if (Next == ESteleCantorAction::AbyssSpraySweep)
	{
		CaptureWideSprayLimits();
	}

	if (Next == ESteleCantorAction::Death)
	{
		CancelPounceState(true);
		Target.Reset();
		AttackTarget.Reset();
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			Move->StopMovementImmediately();
			Move->DisableMovement();
		}
		GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		if (IsSteleDedicatedServer(this))
		{
			GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
		else
		{
			// Keep QueryOnly body instances intact for Corpse->PrepareDeath/RecordDeathPose while ignoring traces during death lead.
			GetMesh()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
		}
		if (AMonsterAIController* AI = Cast<AMonsterAIController>(GetController()))
		{
			AI->StopMovement();
			AI->UpdateKnowledge();
		}
		SetLifeSpan(FMath::Max(6.f, CorpseSeconds));
	}

	ForceNetUpdate();
	OnRep_Motion();
	if (Next == ESteleCantorAction::HitReact) NotifyCantorHurt();
}

void ASteleCantorLord::OnRep_Motion()
{
	if (!HasAuthority() && GetWorld())
	{
		SampleAt = GetWorld()->GetTimeSeconds();
	}
	if (Motion.Action == ESteleCantorAction::Death)
	{
		if (AbyssWater) AbyssWater->ClearSurface();
		if (UWorld* World = GetWorld())
		{
			if (UEntityContactSubsystem* Contacts = World->GetSubsystem<UEntityContactSubsystem>())
			{
				Contacts->UnregisterEntity(this);
			}
		}
		if (UCharacterMovementComponent* Move = GetCharacterMovement())
		{
			Move->DisableMovement();
		}
		GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		// CRITICAL: Replicated Motion.ElapsedMs fires OnRep_Motion every 220ms after death!
		// NEVER strip mesh collision or re-enter Present() once ragdoll/frozen corpse owns the mesh,
		// or simulating Chaos bodies lose floor collision and plunge straight into the ground on clients!
		if (Corpse && (Corpse->WasAttempted() || Corpse->IsFrozen()))
		{
			return;
		}
		if (IsSteleDedicatedServer(this))
		{
			GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
		else
		{
			GetMesh()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
		}
	}
	if (bLoaded)
	{
		Present(0.f);
	}
}

UAnimSequence* ASteleCantorLord::ClipForAction(ESteleCantorAction A) const
{
	if (Clips.Num() < SCAssets::Clip_Count) return nullptr;
	switch (A)
	{
	case ESteleCantorAction::Idle:            return Clips[SCAssets::Clip_IdleClosed];
	case ESteleCantorAction::Walk:            return Clips[SCAssets::Clip_Walk];
	case ESteleCantorAction::Chase:           return Clips[SCAssets::Clip_Chase];
	case ESteleCantorAction::HitReact:        return Clips[SCAssets::Clip_HitReact];
	case ESteleCantorAction::Stun:            return Clips[SCAssets::Clip_StunLoop];
	case ESteleCantorAction::Knockdown:       return Clips[SCAssets::Clip_Knockdown];
	case ESteleCantorAction::DownLoop:        return Clips[SCAssets::Clip_Knockdown];
	case ESteleCantorAction::GetUp:           return Clips[SCAssets::Clip_GetUp];
	case ESteleCantorAction::Death:           return Clips[SCAssets::Clip_Death];
	case ESteleCantorAction::WideCombo:       return Clips[SCAssets::Clip_WideCombo];
	case ESteleCantorAction::WideSweepR:      return Clips[SCAssets::Clip_WideSweepR];
	case ESteleCantorAction::WideSweepL:      return Clips[SCAssets::Clip_WideSweepL];
	case ESteleCantorAction::AbyssSpraySweep: return Clips[SCAssets::Clip_AbyssSpraySweep];
	case ESteleCantorAction::PounceWindup:    return Clips[SCAssets::Clip_PounceWindup];
	case ESteleCantorAction::PounceFlight:    return Clips[SCAssets::Clip_PounceFlight];
	case ESteleCantorAction::PouncePinSpray:  return Clips[SCAssets::Clip_PouncePinSpray];
	case ESteleCantorAction::PounceBackstep:  return Clips[SCAssets::Clip_PounceBackstep];
	case ESteleCantorAction::PounceWhiff:     return Clips[SCAssets::Clip_IdleClosed];
	default:                                  return Clips[SCAssets::Clip_IdleClosed];
	}
}

void ASteleCantorLord::Present(float DeltaSeconds)
{
	USkeletalMeshComponent* MeshComp = GetMesh();
	UFatZombieAnimInstance* Player = MeshComp ? Cast<UFatZombieAnimInstance>(MeshComp->GetAnimInstance()) : nullptr;
	const ESteleCantorAction A = Motion.Action;
	UAnimSequence* Clip = ClipForAction(A);
	if (!Player || !Clip) return;

	const bool bDedicated = IsSteleDedicatedServer(this);
	const bool bStart = (!bPresented || PresentedSerial != Motion.Serial);
	const bool bLoop = (A <= ESteleCantorAction::Chase || A == ESteleCantorAction::Stun || A == ESteleCantorAction::PounceWhiff);
	const float Length = FMath::Max(0.01f, Clip->GetPlayLength());
	const float Age = FMath::Max(0.f, float(Clock() - Motion.Start));

	float SampleAge = Age;
	if (A == ESteleCantorAction::Walk)
	{
		SampleAge = Age * FMath::Clamp(PatrolWalkSpeed / 155.f, 0.7f, 1.5f);
	}
	else if (A == ESteleCantorAction::Chase)
	{
		SampleAge = Age * FMath::Clamp(ChaseRunSpeed / 390.f, 0.8f, 1.6f);
	}
	else if (A == ESteleCantorAction::PounceFlight)
	{
		const float FlightDur = FMath::Max(0.35f, Motion.FlightSeconds);
		SampleAge = FMath::Clamp(Age / FlightDur, 0.f, 1.f) * Length;
	}
	else if (A == ESteleCantorAction::DownLoop)
	{
		SampleAge = Length;
	}

	if (bStart)
	{
		if (AbyssWater) AbyssWater->ClearSurface();
		PresentedAge = SampleAge;
		PresentedSerial = Motion.Serial;
		bPresented = true;

		FMonsterClipTransition Settings;
		// Late-join onto an already-dead corpse (Age >= Length) must land at final collapsed pose Length, not 44% mid-collapse!
		const float InitDeathStart = (A == ESteleCantorAction::Death && Motion.bImmediateRagdoll && Age < Length)
			? (Length * FMath::Min(0.44f, MonsterCombatTuning::DeathAnimationFraction))
			: FMath::Min(Length, SampleAge);
		Settings.StartTime = bLoop ? FMath::Fmod(SampleAge, Length) : InitDeathStart;
		Settings.bContinueOutgoingLoop = bLoop;
		Settings.bGroundLowerBody = (A == ESteleCantorAction::PouncePinSpray);
		const float BlendSec = (A == ESteleCantorAction::PounceBackstep || A == ESteleCantorAction::PounceFlight) ? 0.05f
			: (bLoop ? 0.14f : 0.08f);
		Player->TransitionTo(Clip, bLoop, /*bCombatClock=*/true, BlendSec, Settings);

		if (A == ESteleCantorAction::Death && !bDedicated && Corpse)
		{
			Corpse->SetDeathHitZone(static_cast<EMonsterRagdollHitZone>(ReplicatedDeathHitZone));
			Corpse->PrepareDeath(MeshComp);
		}
	}

	PresentedAge = (A == ESteleCantorAction::DownLoop) ? Length : FMath::Max(PresentedAge, SampleAge);
	const float ClipT = bLoop ? FMath::Fmod(PresentedAge, Length) : FMath::Min(Length, PresentedAge);
	Player->SetCombatTime(ClipT);

	if (bDedicated) return;
	PresentCantorAudio(Age, PresentedAge, Length);

	// Approved UDNWaterSurface 60 Hz DNW2 Fluid Presentation (Slot 0 = PinSpray 217f, Slot 1 = WideSpraySweep 211f)
	if (AbyssWater)
	{
		const bool bShowPinFluid  = (A == ESteleCantorAction::PouncePinSpray  && Age >= 1.08f && Age <= 3.45f);
		const bool bShowWideFluid = (A == ESteleCantorAction::AbyssSpraySweep && Age >= 0.88f && Age <= 3.42f);
		if (bShowPinFluid || bShowWideFluid)
		{
			const float HalfH = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 124.f;
			const FTransform FluidX = bShowWideFluid
				? FTransform(FRotator(0.f, Motion.Yaw, 0.f), FVector(Motion.Origin))
				: FTransform(FRotator(0.f, GetActorRotation().Yaw, 0.f), GetActorLocation() - FVector(0.f, 0.f, HalfH));
			AbyssWater->SetWorldTransform(FluidX);
			static const TArray<uint16> EmptyLimits;
			static const TArray<int16> EmptyBed;
			AbyssWater->Show(bShowWideFluid ? 1 : 0, Age, bShowWideFluid ? Motion.Limits : EmptyLimits, EmptyBed);
		}
		else
		{
			AbyssWater->ClearSurface();
		}
	}

	// Powered Ragdoll V3 Death Handoff (44% of refined A_SC_Death V2 = left knee drop -> heavy monolith collapse!)
	if (A == ESteleCantorAction::Death && Corpse)
	{
		if (!Corpse->WasAttempted() && Age < Length)
		{
			if (!Motion.bImmediateRagdoll)
			{
				Corpse->RecordDeathPose(MeshComp, DeltaSeconds);
			}
			const float HandoffFrac = FMath::Min(0.44f, MonsterCombatTuning::DeathAnimationFraction);
			if (Motion.bImmediateRagdoll || Age >= Length * HandoffFrac)
			{
				// Never push a 340 cm heavy marble monolith vertically downward into floor slabs!
				FVector ImpulseDir = FVector(ReplicatedDeathImpulseDir);
				ImpulseDir.Z = FMath::Max(0.f, ImpulseDir.Z);
				const FVector Impulse = ImpulseDir.GetSafeNormal() * 145.f;
				if (Corpse->Start(MeshComp, Impulse, /*bKeepCurrentPose=*/true))
				{
					WatchRingContact(true);
					if (AbyssWater) AbyssWater->ClearSurface();
					SetActorTickEnabled(false);
					return;
				}
			}
		}
		if (Age >= Length)
		{
			if (AbyssWater) AbyssWater->ClearSurface();
			Corpse->FreezeAnimatedPose(MeshComp);
			SetActorTickEnabled(false);
		}
	}
}

void ASteleCantorLord::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!bLoaded) return;

	const double Now = Clock();
	const float Age = FMath::Max(0.f, float(Now - Motion.Start));

	if (HasAuthority() && GetNetMode() != NM_Standalone && Age * 1000.f >= Motion.ElapsedMs + 220.f
		&& (!IsMonsterDead() || Motion.ElapsedMs < 3200u))
	{
		Motion.ElapsedMs = uint32(Age * 1000.f);
	}

	// Dedicated server zero-physics corpse retirement after late replicas catch up
	if (IsMonsterDead() && IsSteleDedicatedServer(this) && Age >= 3.0f)
	{
		Motion.ElapsedMs = 3200u;
		ForceNetUpdate();
		GetMesh()->SetComponentTickEnabled(false);
		SetActorTickEnabled(false);
		return;
	}

	if (HasAuthority() && !IsMonsterDead())
	{
		UpdateCantorAlert(Now);
		const UCombatStatusFormula* S = Combat ? Combat->ResolveStatusComponent() : nullptr;
		const bool bFrozen = S && (S->IsFrozen() || S->IsPetrified());
		const bool bStun = (Combat && Combat->StunSecondsRemaining() > 0.f) || (S && S->IsStunned());

		if (IsAttackAction(Motion.Action))
		{
			if (bFrozen || (bStun && Motion.Action != ESteleCantorAction::PouncePinSpray))
			{
				InterruptMonsterAttack(0.25f);
			}
			else
			{
				const uint16 BeforeSerial = Motion.Serial;
				StepActiveAttack(LastActionAge, Age, DeltaSeconds);
				if (Motion.Serial == BeforeSerial)
				{
					LastActionAge = Age;
				}
			}
		}
		else if (Motion.Action == ESteleCantorAction::Knockdown)
		{
			const float KdDur = Clips.IsValidIndex(SCAssets::Clip_Knockdown) && Clips[SCAssets::Clip_Knockdown]
				? Clips[SCAssets::Clip_Knockdown]->GetPlayLength() : 1.35f;
			if (Age >= KdDur)
			{
				Enter(ESteleCantorAction::DownLoop);
			}
		}
		else if (Motion.Action == ESteleCantorAction::DownLoop)
		{
			if (!bFrozen && !bStun && Now >= DownEndsAt)
			{
				Enter(ESteleCantorAction::GetUp);
			}
		}
		else if (Motion.Action == ESteleCantorAction::GetUp)
		{
			const float GetUpDur = Clips.IsValidIndex(SCAssets::Clip_GetUp) && Clips[SCAssets::Clip_GetUp]
				? Clips[SCAssets::Clip_GetUp]->GetPlayLength() : 2.40f;
			if (Age >= GetUpDur)
			{
				if (Combat) Combat->FinishReaction();
				Enter(ESteleCantorAction::Idle);
			}
		}
		else if (bStun && Motion.Action != ESteleCantorAction::Stun)
		{
			InterruptMonsterAttack(0.15f);
		}
		else if ((Motion.Action == ESteleCantorAction::HitReact || Motion.Action == ESteleCantorAction::Stun)
			&& !bFrozen && !bStun && Now >= UnlockAt)
		{
			if (Combat) Combat->FinishReaction();
			FinishMonsterHitReaction();
		}
	}

	Present(DeltaSeconds);
}

float ASteleCantorLord::TakeDamage(float Damage, const FDamageEvent& Event, AController* EventInstigator, AActor* Causer)
{
	if (!HasAuthority() || IsMonsterDead() || Damage <= 0.f || !CanBeDamaged()) return 0.f;

	const bool bOneHit = UDevelopmentTuningSubsystem::ShouldOneHitKill(this, EventInstigator, Causer);
	if (bOneHit)
	{
		Damage = Health;
	}
	else
	{
		Damage = CombatFormulaRuntime::MitigateMonster(
			this,
			Damage,
			Event.DamageTypeClass ? Event.DamageTypeClass->GetDefaultObject<UDamageType>() : nullptr,
			Causer);
	}
	if (Damage <= 0.f) return 0.f;

	// Track anatomical hit zone & shot impulse for Powered Ragdoll V3 death trauma!
	if (Event.IsOfType(FPointDamageEvent::ClassID))
	{
		const FPointDamageEvent& Pt = static_cast<const FPointDamageEvent&>(Event);
		ReplicatedDeathHitZone = static_cast<uint8>(MonsterRagdollPhysics::ClassifyHitZone(Pt.HitInfo.BoneName));
		if (!Pt.ShotDirection.IsNearlyZero())
		{
			ReplicatedDeathImpulseDir = Pt.ShotDirection.GetSafeNormal();
		}
	}
	else if (AActor* Src = EventInstigator && EventInstigator->GetPawn() ? static_cast<AActor*>(EventInstigator->GetPawn()) : Causer)
	{
		const FVector Away = (GetActorLocation() - Src->GetActorLocation()).GetSafeNormal2D();
		if (!Away.IsNearlyZero()) ReplicatedDeathImpulseDir = Away;
	}

	const float Applied = FMath::Min(Health, Damage);
	Health -= Applied;
	Super::TakeDamage(Applied, Event, EventInstigator, Causer);

	if (Health <= 0.f)
	{
		if (Motion.Action != ESteleCantorAction::Death)
		{
			Enter(ESteleCantorAction::Death);
			ColdSteelSkills::NotifyKillByOwner(GetGameInstance(), EventInstigator, this);
			ColdSteelSkills::AwardKillByOwner(GetGameInstance(), EventInstigator, this, ExperienceReward);
		}
	}
	else if (Combat)
	{
		APawn* Attacker = EventInstigator ? EventInstigator->GetPawn().Get() : Cast<APawn>(Causer);
		if (IsValid(Attacker) && !Target.IsValid()) Target = Attacker;
		Combat->ReceiveHit(Applied, Attacker, MonsterToughness::FormOf(Event.DamageTypeClass));
	}
	if (Applied > 0.f && !IsMonsterDead()) NotifyCantorHurt();
	return Applied;
}
