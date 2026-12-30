#include "BelltailSerpentLord.h"
#include "BelltailDrum.h"
#include "FatZombieAnimInstance.h"
#include "MonsterAIController.h"
#include "MonsterCharacterMovementComponent.h"
#include "MonsterCombatComponent.h"
#include "MonsterCorpseMeshComponent.h"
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
	constexpr TCHAR PursuitPath[] = TEXT("/Game/Monsters/BelltailSerpent/Animations/V5/A_BT5_Pursuit.A_BT5_Pursuit");
	FSoftObjectPath ClipPath(int32 Index)
	{
		using M = EBelltailMove;
		const M Key = M(Index);
		const bool bImpact = Key==M::FangBite || IsHeavyStrike(Key) || Key==M::SonicShriek || Key==M::TailDrum;
		const bool bReaction = Key==M::HitReact || Key==M::Pushback || Key==M::IdleToStun ||
			Key==M::Stun || Key==M::Stun_WeakpointOpen || Key==M::StunToIdle || Key==M::Death;
		if (Key==M::Awaken || Key==M::Idle || Key==M::Slither || Key==M::IdleToSlither ||
			Key==M::SlitherToIdle || bImpact || bReaction)
		{
			const FString Suffix = Key==M::TailGroundSlam ? FString(TEXT("TailSlamDoubleBite"))
				: StaticEnum<M>()->GetNameStringByValue(Index);
			const FString Asset = (bImpact ? TEXT("A_BT51_") : TEXT("A_BT5_")) + Suffix;
			return FSoftObjectPath(FString::Printf(TEXT("/Game/Monsters/BelltailSerpent/Animations/V5/%s.%s"),
				*Asset, *Asset));
		}
		const FString Name = TEXT("A_Belltail_") + StaticEnum<M>()->GetNameStringByValue(Index);
		return FSoftObjectPath(FString::Printf(TEXT("/Game/Monsters/BelltailSerpent/Animations/%s.%s"), *Name, *Name));
	}

	bool Loop(EBelltailMove Move)
	{
		return Move == EBelltailMove::Idle || Move == EBelltailMove::Slither ||
			Move == EBelltailMove::Stun;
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
	Out.AddUnique(FSoftObjectPath(Belltail::PursuitPath));
	for (int32 I = 0; I < int32(EMove::Count); ++I)
		if (StaticEnum<EBelltailMove>()->IsValidEnumValue(I)) Out.AddUnique(Belltail::ClipPath(I));
	if (bIncludeVisuals)
	{
		GatherShriekPaths(Out);
		GatherDrumPaths(Out);
		GatherSerpentSounds(Out);
	}
}

void ABelltailSerpentLord::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ABelltailSerpentLord, Health);
	DOREPLIFETIME(ABelltailSerpentLord, MaxHealth);
	DOREPLIFETIME(ABelltailSerpentLord, Motion);
	DOREPLIFETIME(ABelltailSerpentLord, Drum);
	DOREPLIFETIME(ABelltailSerpentLord, Roar);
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
	PursuitClip = Cast<UAnimSequence>(FSoftObjectPath(Belltail::PursuitPath).ResolveObject());
	Clips.SetNum(int32(EMove::Count));
	for (int32 I = 0; I < Clips.Num(); ++I)
	{
		if (!StaticEnum<EBelltailMove>()->IsValidEnumValue(I)) continue;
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
		PrepareSerpentAudio();
	}
	// Resolve the bone shields on the existing entry now that the async mesh is ready.
	// Preserve its body shields and any active passthrough leases.
	if (!IsMonsterDead() && ContactProfile.bEnabled && UEntityContactSubsystem::GetContactGovernanceScope() > 0)
		if (auto* Contacts = GetWorld()->GetSubsystem<UEntityContactSubsystem>())
			Contacts->RegisterEntity(this, ContactProfile);
	bReady = true;
	if (HasAuthority() && Motion.Move == EMove::Awaken) Enter(EMove::Awaken);
	Present();
	Loading.Reset();
}

void ABelltailSerpentLord::EndPlay(const EEndPlayReason::Type Reason)
{
	HideShriek();
	HideDrum();
	StopSerpentAudio();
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
	const bool bResumeWave = Move==EMove::Slither && Motion.Move==EMove::SlitherToIdle;
	Motion.Move = Move;
	Motion.Start = Clock();
	++Motion.Serial;
	Motion.Contacts.Reset();
	Motion.HurtVoice = 0;
	Motion.bBellBreak = Move==EMove::Stun_WeakpointOpen && Drum.BrokenAt>=0. &&
		FMath::Abs(Motion.Start-Drum.BrokenAt)<.01;
	Motion.ExposureFrames = Move==EMove::Stun_WeakpointOpen ?
		uint16(FMath::Clamp(FMath::RoundToInt((ControlEnd-Motion.Start)*60.),Motion.bBellBreak?360:216,65535)) : 0;
	Motion.WaveTick = Motion.WavePhase = 0;
	if (bResumeWave && LastWaveAt >= 0. && Motion.Start - LastWaveAt < .42)
		Motion.WavePhase = uint8(FMath::Clamp(Wave * 256.f, 0.f, 255.f));
	bDriveStopped = false;
	DriveDistance = 0.f;
	NextBodyUpdate = 0.;
	LastFrame = -1.f;
	SoundedContacts = 0;
	HitSet.Reset();
	if (!IsAttack()) AttackTarget.Reset();
	if (Move == EMove::HitReact && Motion.Start>=NextHurtVoice)
	{
		NextHurtVoice = Motion.Start+.23;
		Motion.HurtVoice = uint8(1+(HurtAlternator++ & 1));
	}
	if (Move == EMove::Death)
	{
		StopTravel();
		Target.Reset();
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
	const EMove Move = Motion.Move;
	const bool bStart = !bPresented || Motion.Serial != PresentedSerial;
	// Share one monotonic cursor with the bell cue, hammer, voice and wavefront.
	const float Age = FMath::Max(bStart ? 0.f : VisualAge, float(Clock() - Motion.Start));
	VisualAge = Age;
	if (DrumFront && (Motion.Move == EMove::TailDrum || bShowingDrum ||
		(Drum.BrokenAt >= 0. && Motion.Move == EMove::Stun_WeakpointOpen && Age < 1.f)))
		PresentDrum();
	if (bShowingRoar && (Motion.Move != EMove::SonicShriek || IsMonsterDead())) HideShriek();
	if (!ShriekViews.IsEmpty()) UpdateShriekViews(IsMonsterDead());
	if (!bReady || Corpse->HasSoftDeath()) return;
	if (bStart && Move == EMove::Death)
	{
		if (GetNetMode() == NM_DedicatedServer)
		{
			GetMesh()->SetComponentTickEnabled(false);
			SetActorTickEnabled(false);
			return;
		}
		// Play the shared collapse first. Starting the solver here would
		// disable the actor tick before the first frame of the death sequence.
		bPendingCorpse = bPresented && Age<2.f;
		if (bPresented) BeginDeathAudio();
		// Ground the authored collapse and the late-join terminal pose.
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
	// Keep the fast strike, reversal and the beginning of every blend fully sampled on proxies.
	if (!HasAuthority())
		GetMesh()->bEnableUpdateRateOptimizations = Age > .68f &&
			(Move == EMove::Idle || Move == EMove::Stun);
	const float Length = FMath::Max(.001f, Clip->GetPlayLength());
	const bool bLoop = Belltail::Loop(Move);
	float Time = Move == EMove::Slither ? TravelTime(Age, Length, bStart)
		: bLoop ? FMath::Fmod(Age, Length) : FMath::Min(ClipSeconds(Age), Length);
	if (Move == EMove::Stun_WeakpointOpen)
	{
		// Reserve the same collapse and 37-frame wake-up for every length.
		// The longer bell break stretches the breaths, never the two impacts.
		constexpr float In = 27.f / 60.f, Out = 179.f / 60.f;
		const float Extra = FMath::Max(0.f, Motion.ExposureFrames / 60.f - Length);
		const float Mapped = Age - Extra * FMath::Clamp((Age-In)/(Out-In+Extra), 0.f, 1.f);
		ExposureCursor = FMath::Clamp(Mapped,bStart ? 0.f : ExposureCursor,Length);
		Time = ExposureCursor;
	}
	if (bStart)
	{
		FMonsterClipTransition Transition;
		Transition.StartTime = Time;
		// FBelltailTrail blends local poses, then applies the live course and ground
		// constraints once. A second snapshot would flatten the outgoing velocity.
		Player->TransitionTo(Clip, bLoop, true, 0.f, Transition);
		bPresented = true;
		PresentedSerial = Motion.Serial;
	}
	Player->SetCombatTime(Time);
	if (SerpentAudio) PresentSerpentAudio(Age, Time);
	if (Move == EMove::SonicShriek && ShriekSurface) PresentShriek(Time * 60.f);
	if (Move == EMove::Death && bPendingCorpse && Age>=120.f/60.f)
	{
		// Sample this frame even when the mesh was culled. Transfer only once,
		// after both authored contacts. Budget fallback keeps playing to F168.
		bPendingCorpse = false;
		GetMesh()->TickAnimation(0.f,false);
		GetMesh()->RefreshBoneTransforms();
		if (Corpse->TryStartSoftDeath(GetMesh()))
		{
			// The solver creates a separate display component. Keep the
			// living body's render exclusions after handing off to XPBD.
			if (auto* Display=FindComponentByClass<UMonsterCorpsePoseableMeshComponent>())
			{
				Display->SetVisibleInRayTracing(false);
				Display->SetAffectDistanceFieldLighting(false);
			}
			ListenForCorpseImpacts();
			return;
		}
	}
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
	return !bReady || IsMonsterDead() || Motion.Move == EMove::Awaken ||
		IsAttack() || IsMonsterControlled();
}

void ABelltailSerpentLord::StopTravel()
{
	BrakeAfter = -1.;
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
	if (IsAttack()) Enter(EMove::Idle);
}

void ABelltailSerpentLord::InterruptMonsterAttack(float Seconds)
{
	if (!HasAuthority() || IsMonsterDead()) return;
	CancelMonsterAttack();
	StopTravel();
	ControlEnd = FMath::Max(ControlEnd, Clock() + FMath::Max(.2f, Seconds));
	if (Motion.Move == EMove::Stun_WeakpointOpen)
	{
		const int32 Frames = FMath::Clamp(FMath::RoundToInt((ControlEnd-Motion.Start)*60.),216,65535);
		if (Frames>Motion.ExposureFrames)
		{
			Motion.ExposureFrames = uint16(Frames);
			ForceNetUpdate();
		}
		return;
	}
	if (Motion.Move == EMove::Stun || Motion.Move == EMove::IdleToStun) return;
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
	if (Move == EMove::IdleToStun && bDone)
	{
		// A short stun can end while the body is still folding. Do not
		// start a one-tick loop and its audio on the way back up.
		Enter(HasHardControl() || Now<ControlEnd ? EMove::Stun : EMove::StunToIdle);
		return;
	}
	if (Move == EMove::StunToIdle) { if (bDone) Enter(EMove::Idle); return; }
	if (IsMonsterControlled())
	{
		if (Move == EMove::Pushback)
		{
			// Integrate the server's deceleration, including a hitch that
			// straddles the brake. The animation carries no root translation.
			auto Slide = [](float T)
			{
				T=FMath::Clamp(T,0.f,.62f);
				return T-.5f*T*T/.62f;
			};
			const float Step=Slide(Age)-Slide(LastFrame/60.f);
			LastFrame=Frame;
			if (Step>0.f) AddActorWorldOffset(PushVelocity*Step,true);
		}
		FinishMonsterHitReaction();
		return;
	}
	if ((Move == EMove::Slither || Move == EMove::IdleToSlither) && BrakeAfter >= 0. && Now >= BrakeAfter)
	{
		SetTravel(false, false);
		return;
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
	else
	{
		Combat->ReceiveHit(Applied, Attacker ? Attacker->GetPawn().Get() : Cast<APawn>(Causer), MonsterToughness::FormOf(Event.DamageTypeClass));
		if (Applied > 0.f && !IsMonsterDead()) EmitHurt();
	}
	return Applied;
}
