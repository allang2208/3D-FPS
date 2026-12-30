#include "BelltailSerpentLord.h"
#include "BelltailDrum.h"
#include "FatZombieAnimInstance.h"
#include "MonsterAIController.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterCorpseRagdollComponent.h"
#include "MonsterRagdollPhysics.h"
#include "../Combat/CombatFormulaRuntime.h"
#include "../Combat/CombatStatusFormula.h"
#include "../Development/DevelopmentTuningSubsystem.h"
#include "../Movement/EntityBodyContact.h"
#include "../Multiplayer/FPSStatusReplicationComponent.h"
#include "../Skills/ColdSteelSkillRules.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/DamageEvents.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StreamableManager.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "Net/UnrealNetwork.h"

namespace Belltail
{
	constexpr TCHAR Body[] = TEXT("/Game/Monsters/BelltailSerpent/SK_BelltailSerpent.SK_BelltailSerpent");
	FSoftObjectPath ClipPath(int32 Index)
	{
		// One replicated move clock covers the hammer and both follow-up bites.
		const FString Name = Index == int32(EBelltailMove::TailGroundSlam)
			? FString(TEXT("A_Belltail_TailSlamDoubleBite"))
			: TEXT("A_Belltail_") + StaticEnum<EBelltailMove>()->GetNameStringByValue(Index);
		return FSoftObjectPath(FString::Printf(TEXT("/Game/Monsters/BelltailSerpent/Animations/%s.%s"), *Name, *Name));
	}

	bool Loop(EBelltailMove Move)
	{
		return Move == EBelltailMove::Idle || Move == EBelltailMove::Slither ||
			Move == EBelltailMove::Stun || Move == EBelltailMove::ResonanceCharge;
	}
}

ABelltailSerpentLord::ABelltailSerpentLord(const FObjectInitializer& Init)
	: Super(Init.SetDefaultSubobjectClass<UMonsterCharacterMovementComponent>(ACharacter::CharacterMovementComponentName))
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(true);
	SetNetCullDistanceSquared(11000.f * 11000.f);
	AIControllerClass = AMonsterAIController::StaticClass();
	AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;
	Combat = CreateDefaultSubobject<UMonsterCombatComponent>(TEXT("CombatExecution"));
	CreateDefaultSubobject<UFPSStatusReplicationComponent>(TEXT("NetworkCombatStatus"));
	Corpse = CreateDefaultSubobject<UMonsterCorpseRagdollComponent>(TEXT("Corpse"));
	Corpse->bAllowClientPresentation = true;
	GetCapsuleComponent()->InitCapsuleSize(46.f, 102.f);
	GetCapsuleComponent()->CanCharacterStepUpOn = ECB_No;
	GetMesh()->SetRelativeLocationAndRotation(FVector(0,0,-102), FRotator(0,-90,0));
	GetMesh()->ComponentTags.Add(TEXT("SoftCorpse.PawnBlockingWorld"));
	GetMesh()->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	GetMesh()->SetCollisionObjectType(ECC_Pawn);
	GetMesh()->SetCollisionResponseToAllChannels(ECR_Ignore);
	GetMesh()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	GetMesh()->SetGenerateOverlapEvents(false);
	GetMesh()->SetCanEverAffectNavigation(false);
	GetMesh()->SetAnimInstanceClass(UFatZombieAnimInstance::StaticClass());
	GetMesh()->bReceivesDecals = false;
	GetMesh()->bAffectDistanceFieldLighting = false;
	GetMesh()->bVisibleInRayTracing = false;
	BaseEyeHeight = 58.f;
	bUseControllerRotationYaw = false;
	auto* Move = GetCharacterMovement();
	Move->bOrientRotationToMovement = true;
	Move->RotationRate = FRotator(0,390,0);
	Move->MaxWalkSpeed = 420.f;
	Move->MaxAcceleration = 2850.f;
	Move->BrakingDecelerationWalking = 3100.f;
	Move->bCanWalkOffLedges = false;
	Move->MaxStepHeight = 40.f;
	Move->bEnablePhysicsInteraction = false;
	Move->SetUpdateNavAgentWithOwnersCollisions(false);
	Move->NavAgentProps.AgentRadius = 62.f;
	Move->NavAgentProps.AgentHeight = 204.f;
	Tags.Append({TEXT("Enemy"), TEXT("Lord"), TEXT("BelltailSerpent"), TEXT("Trait.Beast"), TEXT("Trait.LargeBody")});
}

void ABelltailSerpentLord::GatherAssetPaths(TArray<FSoftObjectPath>& Out, bool bIncludeVisuals)
{
	// Authority also needs the evaluated skeleton for shot and melee queries.
	Out.AddUnique(FSoftObjectPath(Belltail::Body));
	for (int32 I = 0; I < int32(EMove::Count); ++I) Out.AddUnique(Belltail::ClipPath(I));
	if (bIncludeVisuals)
	{
		GatherShriekPaths(Out);
		GatherDrumPaths(Out);
	}
}

void ABelltailSerpentLord::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ABelltailSerpentLord, Health);
	DOREPLIFETIME(ABelltailSerpentLord, MaxHealth);
	DOREPLIFETIME(ABelltailSerpentLord, Motion);
	DOREPLIFETIME(ABelltailSerpentLord, Drum);
}

bool ABelltailSerpentLord::ConfigureCorpseLODs(USkeletalMesh* InMesh)
{
#if WITH_EDITOR
	// Keep the far collapsed body lighter than the 105,937-vertex bound LOD0.
	// Distant corpses also enter UHumanoidRagdollBudget's frozen-LOD list.
	if (!InMesh || InMesh->GetOutermost()->GetName() != TEXT("/Game/Monsters/BelltailSerpent/SoftCorpseG/SK_Belltail_CorpseG")) return false;
	const FSkeletalMeshLODInfo* Base = InMesh->GetLODInfo(0);
	if (!Base || Base->bHasBeenSimplified || InMesh->GetLODNum() > 3) return false;
	const FSkeletalMeshBuildSettings Build = Base->BuildSettings;
	InMesh->Modify();
	while (InMesh->GetLODNum() < 3) InMesh->AddLODInfo();
	for (int32 LOD = 1; LOD < 3; ++LOD)
	{
		auto& Info = *InMesh->GetLODInfo(LOD);
		Info.BuildSettings = Build;
		Info.ScreenSize.Default = LOD == 1 ? .42f : .17f;
		Info.LODHysteresis = .012f;
		auto& Reduction = Info.ReductionSettings;
		Reduction.BaseLOD = 0;
		Reduction.TerminationCriterion = SMTC_NumOfTriangles;
		Reduction.NumOfTrianglesPercentage = LOD == 1 ? .429f : .161f;
		Reduction.MaxBonesPerVertex = 8;
		Reduction.bRecalcNormals = false;
		Reduction.bEnforceBoneBoundaries = true;
		Reduction.bLockEdges = false;
		Reduction.bLockColorBounaries = true;
		Info.bHasBeenSimplified = true;
	}
	InMesh->MarkPackageDirty();
	return true;
#else
	return false;
#endif
}

void ABelltailSerpentLord::BeginPlay()
{
	Home = GetActorLocation();
	if (HasAuthority())
	{
		Health = MaxHealth = FMath::Max(1.f, MaxHealth * float(MonsterCoreStats::HealthMultiplier()));
		Motion.Start = Clock();
		NextShriek = Motion.Start + 4.;
		NextDrum = Motion.Start + 14.;
	}
	Super::BeginPlay();
	RegisterBody(true);
	GetMesh()->AddTickPrerequisiteActor(this);
	TArray<FSoftObjectPath> Paths;
	GatherAssetPaths(Paths, GetNetMode() != NM_DedicatedServer);
	#if WITH_EDITOR
	// The standalone combat commandlet has no engine frame loop for deferred streamable delegates.
	if (IsRunningCommandlet() && FParse::Param(FCommandLine::Get(),TEXT("LiveMelee")))
	{
	    Loading=UAssetManager::GetStreamableManager().RequestSyncLoad(Paths);
	    AssetsReady();
	    return;
	}
	#endif
	Loading = UAssetManager::GetStreamableManager().RequestAsyncLoad(Paths,
		FStreamableDelegate::CreateUObject(this, &ABelltailSerpentLord::AssetsReady));
}

void ABelltailSerpentLord::AssetsReady()
{
	if (IsActorBeingDestroyed()) return;
	auto* Skin = Cast<USkeletalMesh>(FSoftObjectPath(Belltail::Body).ResolveObject());
	Clips.SetNum(int32(EMove::Count));
	for (int32 I = 0; I < Clips.Num(); ++I)
	{
		Clips[I] = Cast<UAnimSequence>(Belltail::ClipPath(I).ResolveObject());
		if (!Skin || !Clips[I])
		{
			UE_LOG(LogTemp, Error, TEXT("Belltail: failed to load %s"), Skin ? *Belltail::ClipPath(I).ToString() : Belltail::Body);
			if (HasAuthority()) Destroy();
			return;
		}
	}
	GetMesh()->SetSkeletalMesh(Skin);
	GetMesh()->SetAnimInstanceClass(UFatZombieAnimInstance::StaticClass());
	GetMesh()->VisibilityBasedAnimTickOption = HasAuthority() ? EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones
		: EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	GetMesh()->bEnableUpdateRateOptimizations = !HasAuthority();
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
	Combat->HitClip = Clips[int32(EMove::HitReact)];
	Combat->DizzyClip = Clips[int32(EMove::Stun)];
	if (GetNetMode() != NM_DedicatedServer && !IsMonsterDead())
	{
		PrepareShriek();
		PrepareDrum();
	}
	if (GetNetMode() != NM_DedicatedServer && UEntityContactSubsystem::GetContactGovernanceScope() > 0 && !IsMonsterDead())
	{
		auto GuardCamera = [this](FName Name, FName Bone, float Radius)
		{
			auto* Shield = NewObject<USphereComponent>(this, Name, RF_Transient);
			Shield->InitSphereRadius(Radius);
			Shield->SetGenerateOverlapEvents(false);
			Shield->SetCanEverAffectNavigation(false);
			Shield->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
			Shield->SetCollisionResponseToAllChannels(ECR_Ignore);
			Shield->SetCollisionResponseToChannel(ECC_Camera, ECR_Block);
			Shield->SetupAttachment(GetMesh(), Bone);
			Shield->RegisterComponent();
		};
		GuardCamera(TEXT("HeadCamShield"), TEXT("throat_core"), 36.f);
		GuardCamera(TEXT("NeckCamShield"), TEXT("neck_collar"), 33.f);
	}
	bReady = true;
	if (HasAuthority() && Motion.Move == EMove::Awaken) Enter(EMove::Awaken);
	Present();
	Loading.Reset();
}

void ABelltailSerpentLord::EndPlay(const EEndPlayReason::Type Reason)
{
	if (HasAuthority() && Motion.Move == EMove::TailDrum) EndDrum();
	UpdateShriekViews(true);
	if (Loading) Loading->CancelHandle();
	Loading.Reset();
	Super::EndPlay(Reason);
}

double ABelltailSerpentLord::Clock() const
{
	const auto* GS = GetWorld()->GetGameState();
	return GS ? GS->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds();
}

void ABelltailSerpentLord::Enter(EMove Move)
{
	if (!HasAuthority() || Motion.Move == EMove::Death) return;
	if (Motion.Move == EMove::TailDrum) EndDrum();
	Motion.Move = Move;
	Motion.Start = Clock();
	++Motion.Serial;
	Motion.WaveTick = Motion.WavePhase = 0;
	bDriveStopped = false;
	DriveDistance = 0.f;
	NextBodyUpdate = 0.;
	LastFrame = -1.f;
	HitSet.Reset();
	if (!IsAttack()) AttackTarget.Reset();
	if (Move == EMove::Death)
	{
		StopTravel();
		Target.Reset();
		bApproaching = false;
		OnRep_Motion();
		if (auto* AI = Cast<AMonsterAIController>(GetController())) AI->UpdateKnowledge();
		SetLifeSpan(24.f);
	}
	ForceNetUpdate();
}

void ABelltailSerpentLord::OnRep_Motion()
{
	if (Motion.Serial != PresentedSerial) NextBodyUpdate = 0.;
	if (Motion.Move != EMove::Death) return;
	if (auto* Contacts = GetWorld()->GetSubsystem<UEntityContactSubsystem>()) Contacts->UnregisterEntity(this);
	GetCharacterMovement()->DisableMovement();
	SetActorEnableCollision(false);
}

void ABelltailSerpentLord::Present()
{
	if (DrumFront && (Motion.Move == EMove::TailDrum || DrumFront->IsVisible() ||
		DrumCue->IsVisible() || (Drum.BrokenAt >= 0. && Motion.Move == EMove::Stun_WeakpointOpen)))
		PresentDrum();
	if (Motion.Move != EMove::SonicShriek && ShriekSurface && ShriekSurface->IsVisible())
		ShriekSurface->SetVisibility(false);
	if (!ShriekViews.IsEmpty()) UpdateShriekViews(IsMonsterDead());
	if (!bReady || Corpse->HasSoftDeath()) return;
	const EMove Move = Motion.Move;
	const bool bStart = !bPresented || Motion.Serial != PresentedSerial;
	if (bStart && Move == EMove::Death)
	{
		if (GetNetMode() == NM_DedicatedServer)
		{
			GetMesh()->SetComponentTickEnabled(false);
			SetActorTickEnabled(false);
			return;
		}
		if (bPresented && Corpse->TryStartSoftDeath(GetMesh())) return;
		// Late arrival or no free solver slot. The authored death's final
		// belly is at mesh Z=0.2 cm. Ground its origin without enabling collision.
		FHitResult Floor;
		const FVector Here = GetActorLocation();
		if (MonsterRagdollPhysics::TraceBlockingFloor(GetWorld(), Here, Here - FVector(0,0,750), this, Floor, .5f))
		{
			const double Gap = GetMesh()->GetComponentLocation().Z - Floor.ImpactPoint.Z;
			if (Gap > 0.) GetMesh()->AddWorldOffset(FVector(0,0,-Gap));
		}
	}
	auto* Player = Cast<UFatZombieAnimInstance>(GetMesh()->GetAnimInstance());
	if (!Player) return;
	auto* Clip = Clips[int32(Move)].Get();
	const float Age = FMath::Max(0.f, float(Clock() - Motion.Start));
	const float Length = FMath::Max(.001f, Clip->GetPlayLength());
	const bool bLoop = Belltail::Loop(Move);
	float Time = Move == EMove::Slither ? TravelTime(Age, Length, bStart)
		: bLoop ? FMath::Fmod(Age, Length) : FMath::Min(ClipSeconds(Age), Length);
	if (Move == EMove::Stun_WeakpointOpen && Drum.BrokenAt >= 0. &&
		FMath::Abs(Motion.Start - Drum.BrokenAt) < .01)
	{
		// Preserve the sudden collapse and recovery. Stretch only the V3
		// exposed breathing section (F27..179) to fill the six-second stun.
		constexpr float In = 27.f / 60.f, Out = 179.f / 60.f;
		const float Extra = FMath::Max(0.f, BelltailDrum::BreakSeconds - Length);
		Time = FMath::Min(Length, Age - Extra * FMath::Clamp((Age-In)/(Out-In+Extra), 0.f, 1.f));
	}
	if (bStart)
	{
		FMonsterClipTransition Transition;
		Transition.StartTime = Time;
		const float Fade = Move == EMove::Slither ? .24f : Move == EMove::HitReact ? .075f : .16f;
		Player->TransitionTo(Clip, bLoop, true, bPresented ? Fade : 0.f, Transition);
		bPresented = true;
		PresentedSerial = Motion.Serial;
	}
	Player->SetCombatTime(Time);
	if (Move == EMove::SonicShriek && ShriekWave) PresentShriek(Time * 60.f);
	if (Move == EMove::Death && Age >= Length) SetActorTickEnabled(false);
}

bool ABelltailSerpentLord::GetMonsterVitals(float& HP, float& MaxHP, FText& Name) const
{
	HP = Health;
	MaxHP = MaxHealth;
	Name = DisplayName;
	return true;
}

bool ABelltailSerpentLord::HasHardControl() const
{
	const auto* Status = Combat->ResolveStatusComponent();
	return Combat->StunSecondsRemaining() > 0.f ||
		(Status && (Status->IsStunned() || Status->IsFrozen() || Status->IsPetrified()));
}

bool ABelltailSerpentLord::IsMonsterControlled() const
{
	return Motion.Move == EMove::HitReact || Motion.Move == EMove::Pushback || Motion.Move == EMove::Stun_WeakpointOpen ||
		Motion.Move == EMove::IdleToStun || Motion.Move == EMove::Stun || Motion.Move == EMove::StunToIdle || HasHardControl();
}

bool ABelltailSerpentLord::IsMonsterBusy() const
{
	return !bReady || IsMonsterDead() || bApproaching || IsBellAction() || Motion.Move == EMove::Awaken ||
		IsAttack() || IsMonsterControlled();
}

void ABelltailSerpentLord::StopTravel()
{
	if (auto* AI = Cast<AMonsterAIController>(GetController())) AI->StopMovement();
	GetCharacterMovement()->StopMovementImmediately();
	bWalking = false;
}

void ABelltailSerpentLord::SetMonsterLocomotion(bool bMoving, bool bReturning)
{
	if (HasAuthority() && !IsMonsterBusy()) SetTravel(bMoving, !bReturning && Target.IsValid());
}

void ABelltailSerpentLord::OnMonsterReachedHome()
{
	if (HasAuthority() && !IsMonsterDead() && !Arena.IsValid) Health = MaxHealth;
}

void ABelltailSerpentLord::CancelMonsterAttack()
{
	if (!HasAuthority() || IsMonsterDead()) return;
	if (IsBellAction() || bApproaching) AbortBell();
	else if (IsAttack()) Enter(EMove::Idle);
}

void ABelltailSerpentLord::InterruptMonsterAttack(float Seconds)
{
	if (!HasAuthority() || IsMonsterDead()) return;
	CancelMonsterAttack();
	StopTravel();
	ControlEnd = FMath::Max(ControlEnd, Clock() + FMath::Max(.2f, Seconds));
	if (Motion.Move == EMove::Stun || Motion.Move == EMove::IdleToStun || Motion.Move == EMove::Stun_WeakpointOpen) return;
	Enter(HasHardControl() ? (Seconds >= 3.6f ? EMove::Stun_WeakpointOpen : EMove::IdleToStun) : EMove::HitReact);
}

bool ABelltailSerpentLord::TryStartMonsterKnockdown(APawn*, const FVector& Velocity, float Seconds)
{
	if (!HasAuthority() || IsMonsterDead() || Velocity.ContainsNaN()) return false;
	// Absorb the launch vertically. Slide the grounded capsule with world sweeps during the brake.
	CancelMonsterAttack();
	StopTravel();
	ControlEnd = FMath::Max(ControlEnd, Clock() + FMath::Clamp(Seconds, .62f, 1.1f));
	PushVelocity = Velocity.GetSafeNormal2D() * FMath::Min(420., Velocity.Size2D());
	Enter(EMove::Pushback);
	return true;
}

void ABelltailSerpentLord::FinishMonsterHitReaction()
{
	if (!HasAuthority() || IsMonsterDead() || HasHardControl() || Clock() < ControlEnd) return;
	if (Motion.Move == EMove::Stun || Motion.Move == EMove::IdleToStun) Enter(EMove::StunToIdle);
	else if (Motion.Move == EMove::HitReact || Motion.Move == EMove::Pushback || Motion.Move == EMove::Stun_WeakpointOpen)
		Enter(EMove::Idle);
}

void ABelltailSerpentLord::Tick(float Dt)
{
	Super::Tick(Dt);
	if (!bReady) return;
	if (HasAuthority() && !IsMonsterDead()) UpdateAuthority(Dt);
	if (!IsMonsterDead() && GetWorld()->GetTimeSeconds() >= NextBodyUpdate)
	{
		NextBodyUpdate = GetWorld()->GetTimeSeconds() + .05;
		RegisterBody(false);
	}
	Present();
}

void ABelltailSerpentLord::UpdateAuthority(float Dt)
{
	const double Now = Clock();
	const EMove Move = Motion.Move;
	const float Age = ClipSeconds(float(Now - Motion.Start));
	const float Frame = Age * 60.f;
	const bool bDone = Age >= Clips[int32(Move)]->GetPlayLength();
	if (HasHardControl() && Move != EMove::IdleToStun && Move != EMove::Stun && Move != EMove::Stun_WeakpointOpen)
	{
		InterruptMonsterAttack(Combat->StunSecondsRemaining());
		return;
	}
	if (Move == EMove::IdleToStun && bDone) { Enter(EMove::Stun); return; }
	if (Move == EMove::StunToIdle) { if (bDone) Enter(EMove::Idle); return; }
	if (IsMonsterControlled())
	{
		if (Move == EMove::Pushback && Age < .62f)
			AddActorWorldOffset(PushVelocity * (Dt * (1.f - Age / .62f)), true);
		FinishMonsterHitReaction();
		return;
	}
	if (bApproaching) UpdateApproach(Dt);
	else if (IsBellAction())
	{
		if (!Bell.IsValid()) { AbortBell(); return; }
		if (Move == EMove::BellStrike_Whip && LastFrame < 53.f && Frame >= 53.f) StrikeBell();
		if (bDone)
		{
			if (Move == EMove::IdleToResonanceCharge) Enter(EMove::ResonanceCharge);
			else if (Move == EMove::ResonanceCharge) Enter(EMove::ResonanceChargeToIdle);
			else if (Move == EMove::ResonanceChargeToIdle) Enter(EMove::BellStrike_Whip);
			else Enter(EMove::Idle);
			return;
		}
	}
	else if (Move == EMove::TailDrum)
	{
		AdvanceDrum(Now - Motion.Start);
		return;
	}
	else if (IsAttack())
	{
		const uint16 Serial = Motion.Serial;
		ResolveAttack(Frame);
		if (Serial != Motion.Serial) return;
		if (bDone)
		{
			NextAttack = Now + (Move == EMove::TailGroundSlam ? .24 : .14);
			Enter(EMove::Idle);
			return;
		}
	}
	else if (Move == EMove::Awaken)
	{
		if (bDone) Enter(EMove::Idle);
		return;
	}
	else if (Now >= NextBell && Bell.IsValid() && BeginApproach()) return;
	if (Motion.Move != Move) return;
	if (bDone && Move == EMove::IdleToSlither) Enter(EMove::Slither);
	else if (bDone && Move == EMove::SlitherToIdle) Enter(EMove::Idle);
	else LastFrame = Frame;
}

bool ABelltailSerpentLord::IsWeakpointHit(const FHitResult& Hit) const
{
	if (IsMonsterDead()) return false;
	if (Hit.BoneName == TEXT("throat_core") || Hit.BoneName == TEXT("head") || Hit.BoneName == TEXT("jaw")) return true;
	return Hit.BoneName.IsNone() && !Hit.GetComponent() && bReady &&
		FVector::DistSquared(GetMesh()->GetSocketLocation(TEXT("throat_core")), Hit.ImpactPoint) <= FMath::Square(42.);
}

float ABelltailSerpentLord::TakeDamage(float Damage, const FDamageEvent& Event, AController* Attacker, AActor* Causer)
{
	if (!HasAuthority() || !bReady || IsMonsterDead() || !CanBeDamaged() || !FMath::IsFinite(Damage) || Damage <= 0.f) return 0.f;
	if (UDevelopmentTuningSubsystem::ShouldOneHitKill(this, Attacker, Causer)) Damage = Health;
	else
	{
		Damage = CombatFormulaRuntime::MitigateMonster(this, Damage,
			Event.DamageTypeClass ? Event.DamageTypeClass->GetDefaultObject<UDamageType>() : nullptr, Causer);
		if (Motion.Move == EMove::TailDrum && Clock() < Motion.Start + BelltailDrum::Duration)
			Damage *= .5f;
	}
	if (Damage <= 0.f) return 0.f;
	const float Applied = FMath::Min(Damage, Health);
	Health -= Applied;
	Super::TakeDamage(Applied, Event, Attacker, Causer);
	if (Health <= 0.f)
	{
		if (Motion.Move != EMove::Death)
		{
			Enter(EMove::Death);
			ColdSteelSkills::NotifyKillByOwner(GetGameInstance(), Attacker, this);
			ColdSteelSkills::AwardKillByOwner(GetGameInstance(), Attacker, this, ExperienceReward);
		}
	}
	else Combat->ReceiveHit(Applied, Attacker ? Attacker->GetPawn().Get() : Cast<APawn>(Causer), MonsterToughness::FormOf(Event.DamageTypeClass));
	return Applied;
}
